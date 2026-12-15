# File Owner and `UserPrincipal` in Java NIO.2

## 1. Why Know the Owner?

A file or directory has more than a name, path, and contents. A file system also manages **attributes** (*metadata*), including **the owner**. The owner is typically a user identity or system account that the operating system / file system associates with the file object for administration and access control.

For example, in a file storage service, an application might want to record who owns a report file, verify metadata after creating a file, or manage ownership handover of resources it administers. However, **being able to read the owner** and **having permission to change the owner** are two completely different things.

Since Java 7, Java NIO.2 provides standard APIs that remain supported today:

~~~java
UserPrincipal owner = Files.getOwner(path);
String ownerName = owner.getName();
~~~

This illustrative snippet requires `Path path` and imports for `java.nio.file.Files` and `java.nio.file.attribute.UserPrincipal`. These two statements query the file's owner identity at call time; they **do not grant permissions** to the program.

Key components:

- `java.nio.file.Files.getOwner(Path, LinkOption...)` — reads the file's owner.
- `java.nio.file.Files.setOwner(Path, UserPrincipal)` — requests updating the owner; succeeds only if the file system and process privileges permit it.
- `java.nio.file.attribute.UserPrincipal` — the owner **identity** object, not merely a string.
- `java.nio.file.attribute.FileOwnerAttributeView` — an *attribute view* supporting reading/changing the owner.
- `java.nio.file.attribute.UserPrincipalLookupService` — resolves account names into `UserPrincipal` objects.
- `PosixFileAttributeView` / `AclFileAttributeView` — owner-related views with different authorization models.

**Lesson objectives:** read the owner, understand `UserPrincipal`, compare with group/permissions/ACL, know how to look up and request controlled owner changes, handle unsupported providers, Windows/Linux differences, and symbolic links, and avoid using owner metadata as an access-permission or security guarantee.

**Version note:** these APIs belong to Java NIO.2 since Java 7 and **remain applicable on modern JDKs**. The complete example compiles and runs on **Java 21**; the lesson does not rely on deprecated APIs or legacy workflows.

## 2. Owner Is a File Attribute, Not File Content

Consider a scenario:

~~~text
project/
  report.txt
    content: "Hello owner"
    metadata: owner = <account identity in the file system>
~~~

The metadata line only illustrates the concept, not file syntax or actual output across operating systems. The exact same `"Hello owner"` bytes can have a different owner after being copied to another file system, created by a different process, or having ownership transferred by an administrator.

Things to distinguish:

1. **`Path`** — the path used to locate a file in a file system. It does not hold an “immutable owner” field inside the `Path` object itself.
2. **`UserPrincipal`** — an identity represented by the file system/provider; it may be an OS account, domain account, or another identity system.
3. **Permissions** — rules deciding whether reading, writing, executing, or administrative operations are allowed. Ownership may be one factor in those rules, **not the entirety**.
4. **Current process principal** — the account under which the process runs; not necessarily the owner of every file the process reads.
5. **Textual account name** — the result of `getName()`, useful for controlled display/logging, but not a substitute for an identity object resolved by the provider.

On many systems, newly created files belong to the creating account, yet Java **does not promise** every provider, mount, and file-creation policy assigns ownership under one uniform rule. Never hardcode the assumption “the file owner is always the currently logged-in user”.

## 3. `UserPrincipal`: An Identity Object, Not a `String`

Interface:

~~~java
import java.nio.file.attribute.UserPrincipal;
~~~

`UserPrincipal` is an interface representing a user identity for file systems that manage owners or access control. It has `getName()` (via the principal contract) to obtain the **implementation-supplied name**.

Example:

~~~java
UserPrincipal owner = Files.getOwner(path);
System.out.println(owner.getName());
~~~

This is an illustrative snippet—output should never be hardcoded to `"alice"`, `"root"`, or `"DOMAIN\\Alice"`, because the name depends on the user, operating system, and provider.

### 3.1. Why Not Use a String Instead of `UserPrincipal`?

The signature of the owner-changing method is:

~~~java
Path updatedPath = Files.setOwner(path, desiredOwner);
~~~

Here `desiredOwner` must be a **`UserPrincipal`**, not a `String`. This lets the file-system provider handle identity resolution and principal validation.

Do not force a name from configuration directly into a custom-written `UserPrincipal` implementation and expect every provider to accept it. Use `UserPrincipalLookupService` from the **target file's file system** when a name needs to be resolved.

### 3.2. An Account Name Is Not a Universal ID

`getName()` can return names formatted under different rules:

- Linux/Unix-like: may show the system user name.
- Windows: may include a domain or other identifying component.
- Specialized file-system providers: may use custom identifiers.

Do not assume:

- Two identical name strings on two different file systems necessarily refer to **the same identity**.
- `System.getProperty("user.name")` necessarily equals `owner.getName()`.
- Changing a display name means changing the file's owner.
- Every owner is necessarily an interactively logged-in human user.

In applications that genuinely need to verify an owner, use principals obtained directly from the target provider and appropriate identity/authorization policies. `UserPrincipal.equals(...)` has implementation-defined semantics; do not turn name comparisons into a cross-platform account verification system.

## 4. Quick Owner Read with `Files.getOwner`

Basic API:

~~~java
UserPrincipal owner = Files.getOwner(file);
~~~

When `file` points to an existing file or directory and the provider supports ownership, Java returns the owner's principal. The method can perform I/O and declares `throws IOException`. It can also throw `UnsupportedOperationException` if the path's file system does not support `FileOwnerAttributeView`; denied access can manifest as an appropriate permission/I/O error.

### 4.1. Symbolic Link Policy

Overload:

~~~java
UserPrincipal targetOwner = Files.getOwner(file);
UserPrincipal entryOwner = Files.getOwner(file, LinkOption.NOFOLLOW_LINKS);
~~~

This illustrative snippet requires importing `java.nio.file.LinkOption`.

- Without `NOFOLLOW_LINKS`: by default **follows symbolic links** if `file` is a symlink, reading the **target**'s owner.
- With `NOFOLLOW_LINKS`: requests reading the owner of **the symlink itself** instead of the target (if supported by the provider).
- For an ordinary non-symlink file, both calls generally read the same owner.
- Some file systems do not support managing symlink ownership in the way you might expect; handle exceptions/provider-specific behavior.
- The result is only metadata at **read time**, and does not keep the link/file immutable for subsequent steps.

**Important:** `Files.setOwner(Path, UserPrincipal)` **has no overload accepting `LinkOption`**. Do not infer that passing `NOFOLLOW_LINKS` to `getOwner` and then calling `setOwner` updates the owner **of the link itself**. If symlink ownership must be changed, check the semantics of `FileOwnerAttributeView` and the provider in use rather than assuming uniform behavior.

### 4.2. Direct Read or Read via View?

Both approaches use the owner attribute mechanism:

~~~java
UserPrincipal one = Files.getOwner(file);

FileOwnerAttributeView view = Files.getFileAttributeView(
        file, FileOwnerAttributeView.class);

if (view != null) {
    UserPrincipal two = view.getOwner();
}
~~~

This is an illustrative snippet requiring the corresponding imports.

`Files.getOwner` is usually concise and readable. `FileOwnerAttributeView` is fitting when code manages multiple attributes in the same group or needs access to the corresponding `setOwner` API on a selected view.

**Must check the view for null:** `Files.getFileAttributeView(file, FileOwnerAttributeView.class)` can return `null` if the provider does not support the requested view type. Never call `view.getOwner()` immediately without checking.

## 5. Complete Java 21 Program: Reading Owner with Three APIs Without Modifying System Permissions

This example **does not change ownership**. It creates an isolated temp file, writes content, checks owner view support, reads the owner via three APIs, and verifies the results **without printing real machine account info**:

- `Files.getOwner(document)`.
- `FileOwnerAttributeView.getOwner()`.
- `Files.getAttribute(document, "owner:owner")`.
- `Files.getOwner(document, NOFOLLOW_LINKS)` on a **regular file**.
- A helper **only illustrating how to change owner if authorized**, checked by the compiler but **not called in `main`**.

Create `src/main/java/demo/OwnerPrincipalExample.java`:

~~~java
package demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.FileOwnerAttributeView;
import java.nio.file.attribute.UserPrincipal;
import java.nio.file.attribute.UserPrincipalLookupService;

public final class OwnerPrincipalExample {
    private OwnerPrincipalExample() {}

    // Use only after the application has verified administrative privilege and policy.
    static void changeOwnerIfAuthorized(Path file, String accountName)
            throws IOException {
        UserPrincipalLookupService lookup =
                file.getFileSystem().getUserPrincipalLookupService();
        UserPrincipal desired = lookup.lookupPrincipalByName(accountName);
        Files.setOwner(file, desired);
    }

    public static void main(String[] args) throws IOException {
        Path directory = Files.createTempDirectory("owner-lesson-");
        Path document = directory.resolve("sample.txt");
        try {
            Files.writeString(document, "Hello owner", StandardCharsets.UTF_8);

            FileOwnerAttributeView view = Files.getFileAttributeView(
                    document, FileOwnerAttributeView.class);
            if (view == null) {
                System.out.println("owner-view=unsupported");
                return;
            }

            UserPrincipal directOwner = Files.getOwner(document);
            UserPrincipal viewOwner = view.getOwner();
            UserPrincipal namedAttribute = (UserPrincipal) Files.getAttribute(
                    document, "owner:owner");

            System.out.println("view-name=" + view.name());
            System.out.println("owner-name-nonempty=" + !directOwner.getName().isBlank());
            System.out.println("files-view-same-owner="
                    + directOwner.equals(viewOwner));
            System.out.println("attribute-same-owner="
                    + directOwner.equals(namedAttribute));
            System.out.println("owner-is-userprincipal="
                    + (directOwner instanceof UserPrincipal));

            UserPrincipal noFollowOwner = Files.getOwner(document, LinkOption.NOFOLLOW_LINKS);
            System.out.println("no-link-same-owner="
                    + directOwner.equals(noFollowOwner));
        } finally {
            Files.deleteIfExists(document);
            Files.deleteIfExists(directory);
        }
    }
}
~~~

From the directory containing `src/`, using JDK 21:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/OwnerPrincipalExample.java
java -cp out demo.OwnerPrincipalExample
~~~

**Exact stdout on the default Windows file system in the tested environment:**

~~~text
view-name=owner
owner-name-nonempty=true
files-view-same-owner=true
attribute-same-owner=true
owner-is-userprincipal=true
no-link-same-owner=true
~~~

If the provider **does not support** `FileOwnerAttributeView`, the program can print a single line:

~~~text
owner-view=unsupported
~~~

That is the **compatibility branch**, not the stdout observed in the tested environment. If the account lacks permission to read metadata, or I/O fails, an `IOException`/access error can still occur; do not turn all those errors into an “unsupported” message.

### 5.1. Line-by-Line Interpretation

- **`view-name=owner`:** the official name of `FileOwnerAttributeView` is `"owner"`.
- **`owner-name-nonempty=true`:** the owner account in the test environment has a non-empty name. The actual name is omitted so output does not depend on user/OS and does not leak system identities into logs.
- **`files-view-same-owner=true`:** `Files.getOwner` and `view.getOwner` return the same identity when the test file does not change and uses the same provider.
- **`attribute-same-owner=true`:** `Files.getAttribute(path, "owner:owner")` returns the value corresponding to the owner principal. The syntax is **`viewName:attributeName`**.
- **`owner-is-userprincipal=true`:** the obtained principal is a `UserPrincipal`. `directOwner` already has static type `UserPrincipal`, so this check primarily reinforces the type concept, not account validation.
- **`no-link-same-owner=true`:** the test resource is a **regular file**, not a symbolic link, so both owner-read modes yield the same result in the test environment.

The most important point is that **reading metadata** differs from **modifying metadata**. The program does not call `changeOwnerIfAuthorized` so no unintended owner change occurs.

### 5.2. Why Does the Code Not Attempt to Change the Temp File's Owner?

`Files.setOwner` is an action that modifies real file ownership. Even when trying to reassign the current principal, the file system/OS may still reject it due to security policy. A tutorial should **not implicitly require administrative privileges** or attempt to transfer a file to another account just to test an attribute-reading API.

Therefore the program:

- Creates an isolated temp file.
- Tests real owner-reading operations.
- Compiles and type-checks the lookup + `setOwner` helper.
- **Does not invoke the ownership-changing helper**.
- Cleans up its own file and directory in `finally`.

This tests understanding of `UserPrincipal` without altering ownership on real files outside the lesson's scope.

## 6. `FileOwnerAttributeView`: Why Does the API Use a View?

`FileOwnerAttributeView` is an interface supporting **reading and updating the owner**. It has:

| Member | Role |
| --- | --- |
| `getOwner()` | Reads the file's `UserPrincipal` |
| `setOwner(UserPrincipal)` | Requests updating the file owner |
| `name()` | Returns the attribute view name: `"owner"` |

Obtaining a view:

~~~java
FileOwnerAttributeView view = Files.getFileAttributeView(
        path, FileOwnerAttributeView.class,
        LinkOption.NOFOLLOW_LINKS);

if (view == null) {
    throw new UnsupportedOperationException("Owner view not supported");
}

UserPrincipal owner = view.getOwner();
~~~

This is an illustrative snippet requiring the matching imports, `IOException` handling, and a defined `Path path`. Passing `NOFOLLOW_LINKS` instructs the view to apply a do-not-follow-symlinks policy as supported by the provider; that **differs** from calling `Files.setOwner` directly (which has no option parameter).

### 6.1. The Attribute Named `"owner:owner"`

To read using attribute-name syntax:

~~~java
UserPrincipal owner = (UserPrincipal) Files.getAttribute(
        path, "owner:owner");
~~~

`"owner"` before `:` is the **view name**, and `"owner"` after `:` is the **attribute name**. The return type is `Object`, so casting to `UserPrincipal` is necessary when retrieving via `Files.getAttribute`.

Do not mistake `"owner:owner"` for an attribute returning an account string. The value provided by the API contract is a **principal**, while the text name is obtained via `owner.getName()`.

Attributes can also be read in bulk via `Files.readAttributes(path, "owner:owner")` under `Files`'s string-based contract, though this lesson skips the map because `Files.getOwner` and the view are clearer.

### 6.2. Related Interfaces

`PosixFileAttributeView` and `AclFileAttributeView` both extend owner access from `FileOwnerAttributeView`, yet their **authorization models** differ:

- POSIX has owner, group, and read/write/execute permission bits.
- ACL has a list of access entries/rules, typically used on file systems supporting ACLs.
- They are not guaranteed to exist on every provider, and supporting `FileOwnerAttributeView` does not mean supporting both POSIX and ACLs.

Hence, if only the owner is needed and you want portable code, prefer the common `FileOwnerAttributeView` interface or `Files.getOwner`, check provider support, and handle exceptions.

## 7. `UserPrincipalLookupService`: Resolving Account Names into Valid Principals

When an owner change is required, an administrator may provide an **account name** from configuration or an authenticated workflow. The appropriate API to resolve that name is:

~~~java
UserPrincipalLookupService lookup =
        path.getFileSystem().getUserPrincipalLookupService();

UserPrincipal desired = lookup.lookupPrincipalByName(accountName);
~~~

These are two illustrative statements with `Path path`, `String accountName`, and imports from `java.nio.file.attribute`.

**Easily missed point:** obtain the lookup service from **`path.getFileSystem()`**, rather than implicitly using the default file system and passing that principal to a path from another provider. File systems can represent and accept principals differently.

### 7.1. When Lookup Fails

- Account name does not exist / cannot be resolved: may throw `UserPrincipalNotFoundException`, a subtype of `IOException`.
- Identity system or I/O error: may throw `IOException`.
- File system does not support lookup service: may throw `UnsupportedOperationException`.
- An environment may enforce permissions, security constraints, or custom identity rules.

**Do not assume** `lookupPrincipalByName("alice")` works on every machine or refers to the same account across domains/providers. Never put hardcoded OS account names into cross-platform tests.

### 7.2. Groups Are `GroupPrincipal`; Not All `UserPrincipal`s Are Alike

`GroupPrincipal` extends `UserPrincipal` but represents **a group**. There is an API:

~~~java
GroupPrincipal group = lookup.lookupPrincipalByGroupName(groupName);
~~~

This is an illustrative snippet requiring imports for `java.nio.file.attribute.GroupPrincipal` and `UserPrincipalLookupService`.

**Do not casually pass a group principal to `Files.setOwner`.** The Javadoc for `FileOwnerAttributeView` explains that whether a group can be used as an owner is **implementation-specific**, and recommends setting file owners only to **non-group user principals** for consistent behavior across systems.

In POSIX environments, **owner** and **group-owner** are two related yet distinct attributes. Changing the group should use the proper POSIX API (`PosixFileAttributeView.setGroup`) when supported by the provider and permitted by policy, not `setOwner` to “change group”.

## 8. Changing Owner: `Files.setOwner` Requires Real Privileges

Signature:

~~~java
Path result = Files.setOwner(path, desiredOwner);
~~~

When successful, the method returns `path` and requests updating the file's owner. However, this is **not** an operation any Java program can perform arbitrarily.

### 8.1. Suitable Workflow in an Administrative Application

1. Clearly identify the **target file** and **file-system provider**.
2. Verify the workflow holds administrative authorization and is permitted to transfer ownership per policy.
3. Resolve the target account via `UserPrincipalLookupService` of the exact file system.
4. Execute `Files.setOwner(path, principal)` inside handling for `IOException`/permission errors and `UnsupportedOperationException`.
5. If business rules require confirmation, read back the owner with `Files.getOwner(path)`.
6. Write an audit log without exposing secret data, and handle cases where the target is replaced or ownership changes again after the read.

Illustrative example **strictly for environments with valid privileges**:

~~~java
static void changeOwnerIfAuthorized(Path file, String accountName)
        throws IOException {
    UserPrincipalLookupService lookup =
            file.getFileSystem().getUserPrincipalLookupService();
    UserPrincipal desired = lookup.lookupPrincipalByName(accountName);
    Files.setOwner(file, desired);
}
~~~

This method appears in the compiled example class in Section 5 but **is not invoked in the test**. It performs no internal business authorization check; the `IfAuthorized` name reminds callers that **the caller must authenticate, authorize, and confine the target file beforehand**. Do not copy this function as a public API exposed to untrusted users.

### 8.2. Rejection Is Normal Behavior

Depending on the OS and policy, changing ownership can require special privileges. An account with permission to edit file contents **does not necessarily** have permission to transfer file ownership to someone else. Even reassigning from the current owner to the same principal can be rejected by a provider.

Failure types to handle:

- `AccessDeniedException` or another `IOException` when lacking permission.
- `UnsupportedOperationException` if attribute view/lookup is unsupported by the provider.
- `UserPrincipalNotFoundException` when the target name cannot be resolved.
- File deleted/swapped between lookup, verification, and `setOwner`.
- Provider rejects a principal belonging to an incompatible identity system.

**Do not use `Files.setOwner` as a general “grant read access” tool.** The API's purpose is changing owner metadata; resulting permissions depend on OS/file-system policies.

### 8.3. Special Privileges Are Not Needed to Learn Reading

Reading the owner with `Files.getOwner` on a file created by the program, in a permitted environment, suffices for most hands-on exercises. Changing ownership of system or shared files should only be tested when explicit admin privileges are granted and the test file is chosen deliberately.

## 9. Owner and Access Permissions: How Do They Differ?

The statement “the file belongs to user `X`” **is not equivalent** to “only user `X` can read the file” or “user `X` can perform every operation”.

The model may include:

- The file's owner.
- The *group owner* on POSIX-style systems.
- Read/write/execute permissions for owner, group, and others.
- ACL entries granting/denying permissions to specific principals.
- Administrative privileges, system policies, mount options, inheritance, and other security controls.

`UserPrincipal` only represents an identity. Never turn `owner.getName()` into a sole **authorization** check.

### 9.1. POSIX: Owner, Group, Permissions

On file systems with `PosixFileAttributeView`, you can read all three together:

~~~java
PosixFileAttributeView posix = Files.getFileAttributeView(
        path, PosixFileAttributeView.class);

if (posix != null) {
    PosixFileAttributes attrs = posix.readAttributes();
    UserPrincipal owner = attrs.owner();
    GroupPrincipal group = attrs.group();
    Set<PosixFilePermission> permissions = attrs.permissions();
}
~~~

This is an **illustrative snippet**, requiring imports for `PosixFileAttributeView`, `PosixFileAttributes`, `GroupPrincipal`, `PosixFilePermission`, `Set`, and `IOException` handling.

- `attrs.owner()` is the owner's principal.
- `attrs.group()` is the group-owner's principal.
- `attrs.permissions()` is the POSIX permissions as a `Set<PosixFilePermission>`.

On the Windows default file system, `PosixFileAttributeView` is typically unsupported. Do not call `Files.getPosixFilePermissions(...)` and treat an exception as a Java bug. Use the actual attribute model supported by the provider.

### 9.2. ACL: Owner and Fine-Grained Permissions

`AclFileAttributeView` provides `getAcl()` and `setAcl(...)` on providers supporting ACLs. It extends `FileOwnerAttributeView`, so it also provides `getOwner()` / `setOwner(...)`.

However, **changing the owner** and **changing the ACL** are two distinct operations. ACLs can allow or deny permissions for multiple principals; changing the owner does not necessarily reset the entire ACL to a policy you assume.

If the question is “can user `A` read this file?”, knowing only the owner is not enough. `Files.isReadable(path)` is a best-effort check at call time, while the final arbiter remains attempting the actual open/read under the current process's privileges and system policies.

## 10. Support Rules by File-System Provider

This is a very practical difference across developer machines, service hosts, and virtual providers like ZIP file systems.

| API / View | Portability and Errors to Consider |
| --- | --- |
| `Files.getOwner(path)` | Requires provider support for owner view; may throw `UnsupportedOperationException` or `IOException` |
| `Files.getFileAttributeView(path, FileOwnerAttributeView.class)` | May return `null` when unsupported |
| `view.getOwner()` | May throw `IOException` or access-permission error |
| `UserPrincipalLookupService.lookupPrincipalByName(...)` | Name/lookup capability depends on file system; may throw `UserPrincipalNotFoundException` |
| `Files.setOwner(path, owner)` | Requires owner-write support and sufficient privilege; not guaranteed to succeed on every OS/provider |
| `PosixFileAttributeView` | Only suitable on file systems supporting the POSIX model |
| `AclFileAttributeView` | Only suitable on providers with corresponding ACLs |

### 10.1. Still Handle Errors After Checking Support

Example:

~~~java
FileOwnerAttributeView view = Files.getFileAttributeView(
        path, FileOwnerAttributeView.class);

if (view == null) {
    // Provider does not support this view type.
} else {
    UserPrincipal owner = view.getOwner();
    // getOwner may still fail due to I/O or permissions.
}
~~~

**Checking `view != null` does not guarantee reading the owner will succeed.** The file may be deleted, permissions changed, or the provider fail between the two steps.

You can also query `Files.getFileStore(path).supportsFileAttributeView("owner")`. Still, file-system metadata and file state can change; do not replace error handling at the actual operation.

### 10.2. Do Not Print Real Account Names in Every Log

Owner names can contain personal identities, enterprise accounts, or domains. During debugging, you can log **success/failure status**, exception type, and controlled path info rather than printing every principal name publicly by default.

If business rules require accurately auditing who changed ownership, logs should follow data/retention policies and authenticate the actor independently of `owner.getName()`, rather than relying on a single display name.

## 11. Symbolic Links, Races, and the Actual File Object

Suppose:

~~~text
workspace/
  item.txt -> /shared/report.txt
~~~

This is a symlink diagram. For `item.txt`:

~~~java
UserPrincipal targetOwner = Files.getOwner(linkPath);
UserPrincipal linkOwner = Files.getOwner(
        linkPath, LinkOption.NOFOLLOW_LINKS);
~~~

This illustrative snippet requires `Path linkPath`.

The two principals **can differ** because the link object and target file are two distinct metadata objects. Whether the system supports reading the link's own owner, however, is decided by the provider.

### 11.1. Ownership at Check Time Is Not a Guarantee for the Next Open

A workflow vulnerable to TOCTOU:

~~~java
UserPrincipal checked = Files.getOwner(path);
if (checked.equals(allowedOwner)) {
    String content = Files.readString(path, StandardCharsets.UTF_8);
}
~~~

This is a **counterexample** if code assumes the owner check ensures the file remains the same object for the read. If an actor can swap the path/symlink between `getOwner` and `readString`, the content opened afterward may not belong to the checked file.

**Do not use `getOwner` + `equals` as a sandbox against unauthorized access.** When strong security controls are needed, use file-system permissions, handle-based access, policy checks, and TOCTOU defenses suited to the environment.

### 11.2. A File's Owner Can Change While Running

A `Path` object does not store a metadata snapshot. A second `Files.getOwner(path)` call can return a different result if the file is replaced by a new file, ownership is changed by an administrator, or a link target changes.

If business logic requires auditing or operations tied to a fixed owner, record the **observation instant**, file object identity, and concurrency policy rather than asserting that a single metadata read holds forever.

## 12. When to Use Owner, When Not To

| Need | Should Use | Should Not Assume |
| --- | --- | --- |
| Display a file's owner | `Files.getOwner(path).getName()` when permitted | Name format is identical across all OSes |
| Compare two ways of reading owner metadata for one file | `Files.getOwner` and `FileOwnerAttributeView.getOwner` | Result stays the same if the file changes later |
| Deliberately change owner of a managed file | Look up principal on the exact file system, then `Files.setOwner` with valid privilege | Every caller has privilege to change it |
| Read POSIX group and permissions | `PosixFileAttributeView` if provider supports it | POSIX is always present on Windows |
| Work with complex ACLs | `AclFileAttributeView` if provider supports it | Owner and ACL are the same thing |
| Check current read permission | Respect OS ACLs/permissions, attempt real operation and handle errors | Owner matching process user guarantees readability |
| Ensure a path does not escape allowed directory | Path/handle/permission design resisting TOCTOU | Comparing owner suffices against traversal |
| Write operational logs | Status, failure reason, needed principal per policy | Principal names are always public information |
| Manage newly created files | Create files with ownership/perms per OS/provider | Java defaults to identical owner/perms on every file system |

## 13. Common Mistakes and Fixes

**Mistake 1: Treating owner as a simple account string.**  
`UserPrincipal` is an identity object. `getName()` is a provider-supplied name, not a global ID for constructing principals yourself.

**Mistake 2: Failing to check whether the owner view is supported.**  
`Files.getFileAttributeView(...)` can return `null`. `Files.getOwner(...)` can throw `UnsupportedOperationException`; handle per contract.

**Mistake 3: Thinking a program that can read the owner can surely change the owner.**  
Reading metadata and transferring ownership require different privileges. `setOwner` can be denied.

**Mistake 4: Using `System.getProperty("user.name")` as the guaranteed file owner.**  
The process user is not necessarily the owner. Read from the file system when file metadata is actually needed.

**Mistake 5: Turning arbitrary user strings into principals without lookup.**  
Names must be resolved by `UserPrincipalLookupService` of the relevant file system.

**Mistake 6: Assuming `Files.setOwner` has a `NOFOLLOW_LINKS` overload.**  
It does not. Link semantics through views/providers must be investigated separately.

**Mistake 7: Using `GroupPrincipal` to set owner by default.**  
The Javadoc states whether a group is accepted is implementation-specific. Use a proper user principal for that purpose.

**Mistake 8: Treating `FileOwnerAttributeView`, `PosixFileAttributeView`, and `AclFileAttributeView` as equivalent.**  
Owner view is a general concept; POSIX and ACL add distinct permission models.

**Mistake 9: Comparing principal names then opening the file, treating it as a security guarantee.**  
Paths/files/symlinks can change between check and use. Address TOCTOU and file-system protections.

**Mistake 10: Catching every `IOException` and assuming the file has no owner.**  
This can hide permission errors, device errors, or vanished files; classify accurately instead of conflating them.

**Mistake 11: Overwriting system file owners to test a tutorial.**  
Do not do this. Practicing reading metadata on temp files is enough; test `setOwner` only when authorized and with a clear goal.

**Mistake 12: Treating one owner as equivalent to a single ACL.**  
ACLs can grant/deny access to many principals. Ownership is only one part of access control.

## 14. Practice Exercises with Answers

**Exercise 1.** Does `Files.getOwner(path)` return `String` or `UserPrincipal`?

**Answer:** Returns `UserPrincipal`. To get the display name, call `owner.getName()`.

**Exercise 2.** Can you call `Files.setOwner(path, "alice")` directly?

**Answer:** No. The API expects `UserPrincipal`, not a string. You must look up the name via `UserPrincipalLookupService` if the application is authorized to change owners.

**Exercise 3.** Obtaining `FileOwnerAttributeView` via `Files.getFileAttributeView` returns `null`. What does that mean?

**Answer:** The file-system provider does not support the requested attribute view for that path. Do not call `getOwner()` on `null`; handle lack of support.

**Exercise 4.** How does `Files.getOwner(path, LinkOption.NOFOLLOW_LINKS)` differ from the default when `path` is a symbolic link?

**Answer:** Default follows the link to read the target's owner. With `NOFOLLOW_LINKS`, it requests reading the link's own owner if supported by the provider.

**Exercise 5.** A file belongs to account `A`. Can you conclude every process running under `A` has full access?

**Answer:** No. Actual access depends on permissions, ACLs, OS security policies, privileges, and the specific operation.

**Exercise 6.** Is `GroupPrincipal` a `UserPrincipal`? Should it be used as an owner by default?

**Answer:** `GroupPrincipal` extends `UserPrincipal`. However, using a group as a file owner is implementation-specific; do not do so by default.

**Exercise 7.** An application running on Windows does not support `PosixFileAttributeView`. Does that necessarily mean it cannot read the owner?

**Answer:** No. A provider can support `FileOwnerAttributeView` or `AclFileAttributeView` without supporting POSIX permissions. Check the specific view you need.

**Exercise 8.** What type does `Files.getAttribute(file, "owner:owner")` return and why is there a colon?

**Answer:** Returns `Object` containing a `UserPrincipal` per contract. The `view:attribute` syntax is `"owner:owner"`.

**Exercise 9.** Why was `changeOwnerIfAuthorized` not called in the demo program?

**Answer:** Changing ownership is a metadata operation requiring real privileges. Depending on the OS, it may be denied or cause unwanted changes; the demo only needs to demonstrate reading the owner.

**Exercise 10.** If a file is swapped via a symlink after reading the owner, can you use the old owner result to authorize opening the new file?

**Answer:** No. That is TOCTOU; the object opened later may differ from the object checked. Security design must rely on appropriate OS/file handles/permission policies.

**Exercise 11.** Why shouldn't account names `"root"` or `"Administrator"` be used as expected output in a cross-platform Java tutorial?

**Answer:** Those names depend on OS and configuration. Programs should test stable semantics rather than assuming a specific account.

## 15. Checklist and Official Documentation

- [ ] Use `Files.getOwner(path)` when reading owner per provider.
- [ ] Understand `UserPrincipal` is an **identity**, and `getName()` is only an implementation-supplied name.
- [ ] For views, check `Files.getFileAttributeView(path, FileOwnerAttributeView.class) != null`.
- [ ] Distinguish `Files.getOwner`, `view.getOwner`, and `Files.getAttribute(path, "owner:owner")`.
- [ ] Remember the default policy follows symbolic links; use `LinkOption.NOFOLLOW_LINKS` intentionally when supported.
- [ ] Do not equate reading the owner with having permission to change the owner.
- [ ] When ownership really must be transferred, look up the principal with the exact file system's service and require valid administrative privileges.
- [ ] Do not assign a group principal as file owner by default.
- [ ] Use `PosixFileAttributeView` for POSIX owner/group/permissions when supported; use `AclFileAttributeView` for ACLs when supported.
- [ ] Handle `IOException`, `UnsupportedOperationException`, missing principals, and permission errors.
- [ ] Do not log user/domain names when unnecessary or disallowed by policy.
- [ ] Do not treat owner/permission check results as immutable snapshots against TOCTOU.
- [ ] Do not rely on legacy APIs; use NIO.2 APIs still supported on modern JDKs.
- [ ] Test on the real deployment file systems because Windows/POSIX/providers differ.

**Official Java SE 21 Documentation:**

- [Files.getOwner / setOwner](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html): both methods for getting/setting owner and support limits.
- [FileOwnerAttributeView](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/FileOwnerAttributeView.html): `getOwner`, `setOwner`, view name `"owner"`.
- [UserPrincipal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/UserPrincipal.html): identity interface.
- [UserPrincipalLookupService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/UserPrincipalLookupService.html): resolving accounts/groups to principals.
- [UserPrincipalNotFoundException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/UserPrincipalNotFoundException.html): when a principal cannot be found by name.
- [PosixFileAttributeView](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/PosixFileAttributeView.html) and [PosixFileAttributes](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/PosixFileAttributes.html): owner, group, and POSIX permissions.
- [AclFileAttributeView](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/AclFileAttributeView.html): ACLs and owner-related capabilities.
- [LinkOption](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/LinkOption.html): `NOFOLLOW_LINKS` when accessing attributes through symlinks.

**Conclusion:** A file's owner is **an identity managed by the file system**, represented in Java by `UserPrincipal`. `Files.getOwner` and `FileOwnerAttributeView` let you read that metadata; `UserPrincipalLookupService` resolves names when changing the owner with `Files.setOwner` is genuinely required. Yet ownership **is not the entirety of access permissions**, and changing ownership requires proper authorization, provider checking, error handling, and accounting for file-system mutability. These principles remain fully valid on modern Java.