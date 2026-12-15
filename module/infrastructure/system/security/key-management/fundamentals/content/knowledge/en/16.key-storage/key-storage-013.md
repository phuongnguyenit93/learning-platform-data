# Key File Permissions: Protecting Cryptographic Keys with Operating System Access Controls

> **Chapter:** Key storage  
> **Lesson:** Key file permissions  
> **Module:** `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` — learning the cryptographic key lifecycle from generation, provisioning, storage, usage, and rotation to revocation and destruction; connecting symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing to design secure key protection systems.

## 1. Opening Scenario: Even a Properly Chosen Private Key Can Be Stolen

A Java service running on Linux uses an Ed25519 private key to sign events and a PKCS#12 file to establish mTLS:

```text
/opt/billing/keys/signing-private.pem
/opt/billing/keys/identity.p12
```

The development team creates both files and runs:

```bash
chmod 777 /opt/billing/keys/signing-private.pem
chmod -R 777 /opt/billing/keys
```

They did this to silence a `Permission denied` error when the service account could not read the files. The app now starts, yet **every user account on the host can read or overwrite the private keys**, subject to filesystem mechanics and effective rights. If any low-privilege workload is compromised, the attacker can steal the signing key and forge messages.

Even with RSA-3072 or Ed25519, strong cryptography cannot compensate for **exposing key secrets through file permissions**.

A proper fix is not merely:

```bash
chmod 600 signing-private.pem
```

You must also answer:

- Which **UID/GID** owns the file? Under which identity does the Java process run?
- Do **parent directories** allow other accounts to rename, replace files, or traverse the path?
- Are **extended ACLs** present beyond the `rwx` bits?
- Do permissions on **Linux, Windows, containers, Kubernetes, and NFS** carry the same semantics?
- Who can read the file through **backups, image layers, CI artifacts, snapshots, logs, or root/admin privileges**?
- During key rotation, is the new file created **securely upfront**, or is there a window with open permissions?
- When a key is compromised, how do you **revoke permissions, replace keys, and handle dependent sessions/data**?

**Key file permissions** are the OS and storage-system privileges governing which principals may **read, modify, traverse paths to, or manage files holding key material**. They are an essential layer of **key storage**, yet **never replace KMS/HSM custody, encryption at rest, IAM, runtime protection, or lifecycle governance**.

### Learning Objectives

After this lesson, you will be able to:

1. Understand POSIX `rwx` permissions, UID/GID, `chmod`, `chown`, `umask`, ACLs, and the difference between file and directory permissions.
2. Explain when to use `0600`, `0400`, `0640`, `0700`, and `0750`, and why `0777` must never be used for key secrets.
3. Distinguish private keys, public keys, certificates, truststores, PKCS#12/JKS stores, and file-delivered secrets.
4. Design file read permissions scoped to a **service account** without over-granting rights to other users/processes.
5. Understand limitations of Windows NTFS ACLs, Kubernetes Secrets, Docker images, and CI/CD.
6. Read a **Java 17 NIO** example creating demo files with restrictive POSIX permissions atomically at creation, verifying permissions, and failing closed.
7. Prevent symlinks/path traversal, directory replacement, unsafe `umask`, and file-rotation race conditions.
8. Connect file permissions to KMS/HSM, DEK/KEK, key inventory, auditing, incident response, and key destruction.
9. Write checklists and tests to detect overly permissive key files.

---

## 2. Risk Analysis: Who Is Trying to Read or Alter Key Files?

### 2.1. Threat Categories

| Actor | Capability | Significance of File Permissions |
|---|---|---|
| **Other local accounts** | Can try opening files on the same host. | Proper OS permissions/ACLs can block unauthorized reads/writes. |
| **Another app sharing the same UID** | Shares identity with the key-holding process. | `0600` **does not separate** two processes running under the same UID. |
| **Compromised process** | Executes code with the key-owning service's rights. | If the service reads raw private keys, attackers inside it can too. |
| **Root/administrator/host owner** | Elevated privileges or full host control. | `chmod 600` **cannot strictly stop** root/admins or memory/disk capture. |
| **Attacker able to modify parent directory** | Can rename/replace entries or plant symlinks. | Good file permissions fail if the path hierarchy is untrusted. |
| **Attacker holding backups/images** | Accesses copies stored elsewhere. | Original file permissions do not automatically follow artifacts/backups. |
| **Attacker holding KMS/secret-manager grants** | Fetches or invokes keys via granted APIs. | File permissions are just one layer; IAM and API policies remain mandatory. |
| **Attacker reading logs/crash dumps** | Sees raw keys logged or kept in memory. | `0600` on a key file cannot fix leaks in logs or dumps. |

### 2.2. Distinguishing Confidentiality, Integrity, and Availability

File permissions protect more than **confidentiality**:

- **Confidentiality:** unauthorized accounts cannot read private/secret keys.
- **Integrity:** unauthorized accounts cannot alter or swap files to inject rogue keys, alter trust anchors, or corrupt keystores.
- **Availability:** authorized services must read keys reliably without accidental deletion/renaming or permission drift causing outages.

For example, an attacker need not steal a private key if they can **alter an mTLS app's truststore** to add an untrusted root CA. Therefore, files holding **public material** still require **integrity** protection even when read secrecy is unnecessary.

### 2.3. File Permissions Differ from Cryptographic Strength

```text
AES-256 key in file mode 0666:
    Algorithm is strong.
    Key-material confidentiality can be broken at the OS layer.

Ed25519 private key in file mode 0600:
    OS restricts reads by other users.
    Yet the owning user or authorized process can still abuse it.
```

**Security assessment must examine algorithm, generation source, storage boundary, file permissions, IAM, and lifecycle**—never one mode number or `chmod` command alone.

---

## 3. POSIX Permission Model: User, Group, and Others

On Linux/Unix, files typically carry three permission scopes:

```text
owner / group / others
    r      read
    w      write
    x      execute
```

Example:

```text
-rw-------  1 billing-svc billing-svc  1834 signing-private.pem
drwx------  2 billing-svc billing-svc  4096 keys
```

- Leading `-` denotes a regular file; `d` denotes a directory.
- First `rw-` sets owner permissions.
- Next `---` sets group permissions.
- Final `---` sets others' permissions.

### 3.1. Octal Notation (`chmod`)

Each bit has a numeric weight:

| Permission | Octal Value |
|---|---:|
| Read (`r`) | 4 |
| Write (`w`) | 2 |
| Execute (`x`) | 1 |
| None | 0 |

Sum bits within each group:

| Mode | Symbolic Form | Semantics for Regular Files |
|---|---|---|
| `0600` | `rw-------` | Owner read/write; group/others have no access. |
| `0400` | `r--------` | Owner read-only; group/others have no access. |
| `0640` | `rw-r-----` | Owner read/write; group read; others have no access. |
| `0440` | `r--r-----` | Owner and group read-only; nobody has write via mode bits. |
| `0644` | `rw-r--r--` | All users can read; **unsuitable for private keys** on multi-user hosts. |
| `0666` | `rw-rw-rw-` | All users can read/write; highly dangerous for secrets. |
| `0777` | `rwxrwxrwx` | Everyone has read/write/execute; never use to "fix Permission denied" on keys. |

`0600` is commonly written with a leading `0` to denote octal in code/Unix contexts. CLI output may display `600`.

### 3.2. Should Private Key Files Use `0600` or `0400`?

**Common default pattern:**

```bash
chmod 600 /path/to/signing-private.pem
```

Suitable when **one service account** reads the file and updates/writes occur under that same account.

If the file is strictly read-only after provisioning:

```bash
chmod 400 /path/to/signing-private.pem
```

`0400` reduces accidental modification of **file bytes via file permissions** by the owner process. However:

- If the owner holds write access on the parent directory, they can still replace/rename the directory entry.
- Owners or admins can change permissions depending on OS/rights.
- Some tools need temporary writes or rotation; prefer a separate owner from the reader, or workflow-scoped rights.
- **Read-only mode is not WORM or immutable against root.**

Thus `0400` never makes a file absolutely immutable.

### 3.3. Public Keys and Certificates Can Be Readable, Yet Never Arbitrarily Writable

A public certificate file:

```bash
chmod 644 /etc/myapp/certs/server.crt
```

may be acceptable since certificates carry no secrets. Still, govern directories/files so nobody alters certificates without authorization.

**Distinction:** a published public key ≠ a trusted public key. Trust chains, fingerprints, PKI, and source governance remain required.

---

## 4. Directory Permissions Differ from File Permissions

### 4.1. `x` on a Directory Means Traversal

For directories:

- `r`: list entry names inside the directory (with proper traversal rights).
- `w`: create, delete, or rename directory entries (usually paired with `x`).
- `x`: **traverse/search** through the directory to reach child paths.

Therefore:

```text
file = 0600
directory = 0777
```

is unsafe. Another user cannot read file bytes via mode bits, yet a writable directory lets them **replace directory entries, rename files, or disrupt provisioning** in certain setups. Modifying a directory differs from modifying bytes inside a file.

### 4.2. Dedicated Directory Pattern

```bash
chmod 700 /opt/billing/private-keys
chmod 600 /opt/billing/private-keys/signing-private.pem
```

`0700` = `rwx------`: only the owner lists, modifies entries, and traverses into the directory per POSIX bits.

**Verify ownership of both directory and file.** If the service runs as `billing-svc` while the file belongs to `root` with `0600`, the service fails to read. Never fix it with `chmod 777`; fix ownership, groups/ACLs, or provisioning properly.

### 4.3. Parent Directory Permissions

For path:

```text
/opt/billing/private-keys/signing-private.pem
```

also check:

```text
/opt
/opt/billing
/opt/billing/private-keys
```

Parent directories can let other users **swap or replace** the target directory if writable and structured permissively. A `0600` file cannot defend against **path substitution** if the app traverses an attacker-controlled directory.

On Linux, inspect with `namei -l` (where installed) alongside ACL inspection tools. Never assume that command exists on every Unix.

### 4.4. Pattern Allowing a Service to Read Without Modifying Keys

A tighter design:

```text
/opt/billing/keys/
    owner: root or key-provisioner
    group: billing-key-readers
    directory: 0750

signing-private.pem:
    owner: root or key-provisioner
    group: billing-key-readers
    file: 0440 or 0640 per workflow
```

The service joins only the authorized reader group. `0440` inside a **non-group-writable directory** limits the service's ability to tamper with the key.

Still, group membership grants access to **every process in that group**. Audit which accounts share that GID, supplementary groups, and ACLs. Never create an `all-services` group able to read every private key.

### 4.5. The Sticky Bit Does Not Replace Safe Directory Permissions

Directories like `/tmp` use the sticky bit to restrict deleting/renaming others' files inside world-writable directories. **Never store long-lived private keys in `/tmp`** merely because the file is `0600` and `/tmp` has a sticky bit.

Symlinks, predictable paths, automated cleanup jobs, mount options, and metadata leaks add risk. Use provisioner-owned directories with strict permissions.

---

## 5. UID, GID, and Process Identity Determine Actual Access

### 5.1. Access Is Evaluated Against Process Credentials

A Java process does not "own a file" simply because config says:

```text
service.name=billing
```

The kernel checks **UID/GID, supplementary groups, ACLs, capabilities, and mandatory security layers**.

Example:

```text
Java process UID: billing-svc
Key file owner:   root
Key file mode:    0600
```

The service cannot read it; with `0640` and group `billing-key-readers` matching the process's group membership, it reads via group access.

### 5.2. Inspecting on Linux

These illustrative commands **read metadata only**, never raw keys:

```bash
id billing-svc
ls -ld /opt/billing/private-keys
ls -l /opt/billing/private-keys/signing-private.pem
stat -c '%a %U %G %n' /opt/billing/private-keys/signing-private.pem
```

`stat -c` syntax is common on GNU/Linux and differs on macOS/BSD.

To inspect extended permissions:

```bash
getfacl /opt/billing/private-keys/signing-private.pem
getfacl /opt/billing/private-keys
```

`getfacl` is not always pre-installed. Production validation should include **actual access tests** under both denied and authorized principals.

### 5.3. Never Fix Permission Errors by Running Services as Root

Running apps as root just to read keys:

```text
java service -> UID 0
```

inflates blast radius if the process is compromised. Use provisioning/secret delivery creating proper ownership and ACLs, or move cryptographic operations into KMS/HSM.

### 5.4. Sharing One UID Across Services Is Risky

If `orders-service` and `payments-service` share one UID:

```text
UID=1000 for both processes
```

then mode `0600` owned by UID=1000 **does not stop the other process** from reading that file when paths and other controls allow.

**Isolating service identities** is essential. In multi-tenant systems, file permissions are only one layer; separate containers, hosts, namespaces, MAC policies, or dedicated HSM/KMS boundaries may be required.

---

## 6. `umask`: Preventing Overly Broad Permissions at File Creation

### 6.1. `chmod` After Creation Can Be Too Late

Weak workflow:

```bash
write-private-key-to-file
chmod 600 private.key
```

Between those two steps, the file may inherit broader default permissions depending on the app, `umask`, and filesystem. The workflow could also fail before `chmod`, leaving the secret exposed.

**Create files with restrictive permissions atomically at creation time.**

### 6.2. Computing Modes from `umask`

Typical POSIX creation defaults:

```text
New file:      0666 & ~umask
New directory: 0777 & ~umask
```

With:

```bash
umask 077
```

typical result:

```text
regular file -> 0600
directory    -> 0700
```

With `umask 027`:

```text
regular file -> 0640
directory    -> 0750
```

This is the base POSIX model. Default ACLs, filesystems, and creation APIs can alter results; **verify actual permissions after provisioning**.

### 6.3. `umask` Is Process-Scoped

In a provisioning shell:

```bash
umask 077
```

applies to the shell and inheriting child processes per OS semantics; it does not retroactively change existing files and is not a host-wide policy for other services.

In systemd, `UMask=` may exist on unit files depending on the environment; verify actual outcomes rather than assuming all tools honor it identically.

### 6.4. Safe Temporary Files

Create temporary files inside a **dedicated trusted directory** with restrictive permissions upfront. Avoid predictable paths like:

```text
/tmp/private-key-123.pem
```

and avoid passing raw keys on stdout, command arguments, or logs when building files. Dedicated secure-temp utilities often set safer defaults, yet still require verification inside secret-provisioning workflows.

---

## 7. POSIX ACLs: Why `ls -l` Is Not Enough

### 7.1. Extended ACLs Can Grant Rights to Specific Users or Groups

Beyond owner/group/others, filesystems may support ACLs:

```text
user::rw-
user:billing-svc:r--
group::---
mask::r--
other::---
```

Illustrative ACL output. Mode bits from `ls -l` alone may not disclose every principal holding access.

Inspection command:

```bash
getfacl /opt/billing/private-keys/signing-private.pem
```

Never draw conclusions solely from `chmod 600` when filesystems/ACLs or host security policies apply.

### 7.2. ACLs and Effective Permissions

POSIX ACLs include a **mask** capping effective permissions for named user/group entries. Thus a `user:...:r--` entry may still be denied if the mask disallows reading.

When auditing:

1. Read full ACLs.
2. Verify actual owner/group.
3. Check default ACLs on the containing directory.
4. Test with both authorized and denied service accounts.
5. Check mount options, NFS policies, and SELinux where applicable.

### 7.3. When to Use ACLs Instead of Groups?

If one service account needs read access to a single key without joining a group holding many keys, an ACL can grant **principal-specific access**. However, ACLs complicate inventory, migration, backups, and debugging.

Illustrative Linux command once approved:

```bash
setfacl -m u:billing-svc:r-- /opt/billing/private-keys/signing-private.pem
```

**Never apply blindly**: verify masks, directory traversal, and modification rights. Test all ACL changes in staging before production.

### 7.4. Inherited Default ACLs

A directory carrying a default ACL can produce new files with permissions different from `umask` expectations. Never stop at confirming a script ran `umask 077`; **inspect actual file permissions and ACLs** after key delivery or rotation.

---

## 8. Windows: NTFS ACLs Are Not `chmod 600`

### 8.1. Windows Permission Model

On Windows, NTFS uses **Access Control Lists (ACLs)** containing Access Control Entries (ACEs) for users, groups, service identities, and the system.

Verify:

- File **Owner**.
- **DACL**: which principals hold Allow/Deny Read/Write/Modify/Full Control.
- **Inherited permissions** from parent directories.
- **Service identities** such as domain service accounts or service SIDs.
- **Administrative/`SYSTEM` privileges** and elevation paths.
- **EFS/BitLocker/DPAPI** when encryption is layered on.

Never treat `chmod 600` as a primary control on NTFS or assume identical POSIX semantics.

### 8.2. ACL Principles for Private Key Files

Example path:

```text
C:\ProgramData\Billing\Keys\signing-private.p8
```

A policy may require:

- `BillingService` granted **Read** only on its designated key.
- Dedicated key provisioner/administrator permitted to replace files per workflow.
- `SYSTEM` and admin groups handled per system policy.
- No overly broad groups like `Everyone` or `Users` holding unnecessary Read/Modify rights.
- No broad write/ACL-change rights on parent directories.
- Auditing enabled on permission edits and key modifications.

**Exact ACLs depend on services, domains, backup/EDR agents, and host design.** Never strip `SYSTEM` or `Administrators` blindly "for tighter security"—that can break recovery and maintenance.

### 8.3. Inspect Instead of Guessing

PowerShell inspects ACLs:

```powershell
Get-Acl 'C:\ProgramData\Billing\Keys\signing-private.p8' |
    Format-List
```

`icacls` also displays ACLs:

```powershell
icacls 'C:\ProgramData\Billing\Keys\signing-private.p8'
```

These inspect metadata only. When modifying ACLs, apply reviewed templates under proper accounts and **verify the service reads the key while unauthorized accounts are blocked**.

### 8.4. EFS, DPAPI, and BitLocker Do Not Replace ACLs

- **BitLocker** protects data on disks when locked per its threat model.
- **EFS** encrypts files per Windows identity/certificate.
- **DPAPI** protects secrets using platform mechanisms.
- **Windows Certificate Store / CNG KSP** can protect private keys via key-container APIs/ACLs rather than bare PEM files.

These technologies **do not replace** authorization, credential lifecycles, or runtime protection. For critical private keys, a key container/TPM/HSM-backed provider often beats managing raw PEM files.

### 8.5. macOS and BSD

Other Unix systems implement POSIX modes, yet `stat` flags, ACLs, keychains, and sandboxing/mandatory controls differ from Linux. On macOS, **Keychain** or platform key management is often preferable to self-managed private key files.

---

## 9. File Classification: Not Every File Named "Key" Is Secret

| File / Material | Secret? | Typical Target Read Access | Needs Integrity Protection? |
|---|---|---|---|
| PEM/DER/PKCS#8 private key | **Yes** | Target service and provisioner only. | Yes. |
| Raw symmetric AES/HMAC key | **Yes** | Minimal; prefer KMS/HSM/secret manager. | Yes. |
| PKCS#12 with private key | **Yes** | Service/provisioner; pair with keystore password. | Yes. |
| Public certificate `.crt` | Usually no | Broader read permissible. | **Yes**, prevent trust substitution. |
| Public key `.pub` | Contains no private secret | Distributable publicly. | Yes; requires trust mapping. |
| Java truststore | Usually CA/public certs, possible metadata | Readable by app; tightly restrict writes. | **Critical**. |
| Java keystore | Depends on contents; may hold private/secret keys | Match sensitive contents. | Yes. |
| KMS key ID/alias | Not raw key | Match metadata access policy. | Yes; prevent confused deputy/wrong target. |
| Config holding keystore password | **Yes** | Process/provisioner only. | Yes. |
| Wrapped DEK | Encrypted/wrapped, not raw key | Per threat model; still needs metadata/AAD integrity. | Yes. |
| SSH `authorized_keys` | Authorized public login keys | Non-secret, yet tampering grants login access. | **Yes**. |

**Mistake:** saving a private key as `.txt` and skipping protection, or assuming `.p12` is always safe simply because it has a password.

### 9.1. Key Files Can Hold Multiple Objects

A PKCS#12 keystore can bundle private keys, certificate chains, and other entries. Never assume a file holds only public certificates based on the filename `truststore.p12` without safely inspecting contents/semantics.

### 9.2. Metadata Can Also Be Sensitive

A path like:

```text
/keys/tenant-personal-email@example.com/payment-master.pem
```

leaks PII and architecture. Prefer opaque IDs and read-restricted registry metadata. Do not treat filenames or key IDs as secrets, yet protect privacy and integrity.

---

## 10. SSH: File Permissions Directly Gate Authentication

### 10.1. Standard Permission Layout for Private Keys

```bash
chmod 700 ~/.ssh
chmod 600 ~/.ssh/id_ed25519
chmod 644 ~/.ssh/id_ed25519.pub
```

These are typical Unix settings for personal accounts; OpenSSH also enforces strict permission checks on related directories in standard configurations.

**Never place private SSH keys in repositories, container images, or public artifacts.** If an SSH key is committed and removed later, history/artifact copies persist; revoke and rotate.

### 10.2. `authorized_keys` and Integrity

`~/.ssh/authorized_keys` holds **authorized public keys**, not private keys, yet an attacker able to write to it can add their own public key to gain login access per SSH server policy.

Protection for `authorized_keys` centers on **integrity**, directory ownership, and auth policy. `chmod 600` is typical, not the sole safeguard.

### 10.3. SSH Agents Reduce Raw Private Key Copying

An SSH agent can hold private keys/passphrases or perform signing in isolation, keeping apps from reading raw key files everywhere. Still, agent sockets, agent forwarding, and usage rights remain attack surfaces.

Never equate using an agent with HSM backing: agents can hold software private keys or hardware tokens depending on configuration.

### 10.4. Host Keys Differ from Client Identities

- **Server host keys** authenticate SSH servers; leaking private host keys undermines server trust.
- **User/client private keys** authenticate accounts/identities.
- **Public host keys / `known_hosts`** require integrity protection to prevent trusting rogue servers.

Naming, ownership, and rotation must distinguish each key's purpose.

---

## 11. Java TLS/mTLS: Keystores, Truststores, and File Permissions

### 11.1. Keystore Loading Flow

```mermaid
sequenceDiagram
    participant Java as Java service
    participant FS as Filesystem / key mount
    participant KS as KeyStore / TLS provider
    participant Peer as Remote peer
    Java->>FS: Open keystore file as service UID
    FS-->>Java: Bytes only if OS/ACL permits
    Java->>KS: Load keystore + password/key provider
    KS-->>Java: Private key access / key managers
    Java->>Peer: TLS/mTLS handshake
    Note over Java,KS: Key can reside in memory if file-based
```

Proper file permissions **do not guarantee** TLS endpoints trust the right CAs or client certificates. Configure trust chains, hostname verification, protocol versions, cipher suites, and certificate renewals.

### 11.2. PKCS#12 and JKS

Java supports **PKCS#12** and other keystore formats/providers. Keystore passwords offer protection per format/provider capabilities, yet:

- Weak passwords can be brute-forced offline if attackers grab the file.
- Formats/entries vary in integrity and confidentiality semantics.
- Logged or publicly readable config passwords defeat password protection.
- Once opened, processes can hold private keys in memory.
- Password encryption never replaces `0600`/least-privilege ACLs.

**Separate password storage from keystore files** using secret managers/identities or OS APIs. Never pass `-storepass MyPassword` in shell commands or CI logs where process lists or shell history record them.

### 11.3. Read Access Strictly by Service Account

In production services:

```text
Key file owner: provisioner/root
Key file group: tls-client-readers
File mode: 0440 or 0640 per workflow
Directory: 0750, no group-write
Service UID: billing-svc (member of readers per policy)
```

This lets the service read keys for TLS initialization while barring direct modification of files/directories. Key replacement stays restricted to provisioning workflows.

If a service starts only as root, fix UID/GID, container mounts, parent directories, ACLs, or key providers—**never relax to `chmod 777`**.

### 11.4. Modifiable Truststores Are Just as Dangerous

If a low-privilege process can write to a truststore, an attacker can inject a rogue CA, breaking **peer authentication** even without stealing the service's private key.

Truststores may be `0644` or suitably readable, yet **write permissions must be strictly restricted** and file hashes/config drift monitored.

### 11.5. Prefer Key Handles When Non-Exportability Is Required

When signing/TLS private keys must stay non-exportable inside an HSM, Java uses compatible providers or APIs to perform operations without exporting plaintext private keys to disk.

Control focus shifts from:

```text
private-key.pem and chmod
```

to:

```text
HSM key object + key usage attributes + IAM/tokens
+ provider configuration + service account + auditing
```

File permissions still govern **provider configs, tokens/credentials, sockets, and certificates** stored on disk.

---

## 12. Java 17: Creating a Demo File Securely at Creation Time

This code demonstrates **file creation** on a POSIX-supporting filesystem. It **writes no real private key**; contents are a non-secret training string.

Design:

1. Accept only directory paths supplied by **trusted operators**.
2. Create a fresh `0700` directory, rather than reusing a potentially attacker-writable directory.
3. Create a temp file with **POSIX attributes `0600` atomically at creation**.
4. Write demo contents.
5. Move the temp file to its target name in the **same directory** via atomic move if supported.
6. Verify file/directory permissions and ownership afterward.
7. Never silently fall back on non-POSIX filesystems.
8. Never print file contents.

This is a programming exercise, **not a secret manager or production private-key provisioning tool**.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.nio.file.attribute.FileAttribute;
import java.nio.file.attribute.PosixFilePermission;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Set;

public final class SecureKeyFileDemo {
    private static final Set<PosixFilePermission> DIR_PERMISSIONS =
            PosixFilePermissions.fromString("rwx------");

    private static final Set<PosixFilePermission> FILE_PERMISSIONS =
            PosixFilePermissions.fromString("rw-------");

    private SecureKeyFileDemo() {}

    static void requireExactPermissions(
            Path path, Set<PosixFilePermission> expected)
            throws IOException {

        if (Files.isSymbolicLink(path)) {
            throw new IOException("Symbolic link not allowed");
        }

        Set<PosixFilePermission> actual =
                Files.getPosixFilePermissions(
                        path, LinkOption.NOFOLLOW_LINKS);

        if (!actual.equals(expected)) {
            throw new IOException(
                    "Unexpected POSIX permissions: " + actual);
        }
    }

    public static void main(String[] args)
            throws IOException {

        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Pass a NEW, trusted directory path for the demo");
        }

        Path dir = Path.of(args[0]).toAbsolutePath().normalize();

        FileStore store = Files.getFileStore(dir.getParent());
        if (!store.supportsFileAttributeView("posix")) {
            throw new IOException(
                    "POSIX file permissions are not supported");
        }

        // Works only on a fresh path. Never reuse dirs or let
        // attackers write inside any parent directories.
        FileAttribute<Set<PosixFilePermission>> dirAttrs =
                PosixFilePermissions.asFileAttribute(
                        DIR_PERMISSIONS);
        Files.createDirectory(dir, dirAttrs);

        requireExactPermissions(dir, DIR_PERMISSIONS);

        FileAttribute<Set<PosixFilePermission>> fileAttrs =
                PosixFilePermissions.asFileAttribute(
                        FILE_PERMISSIONS);

        Path temp = Files.createTempFile(
                dir, ".demo-stage-", ".tmp", fileAttrs);
        Path target = dir.resolve("example-not-a-real-key.txt");

        try {
            requireExactPermissions(temp, FILE_PERMISSIONS);

            // Write training text only; NEVER a raw secret.
            Files.writeString(
                    temp,
                    "TRAINING DATA ONLY - NOT A CRYPTOGRAPHIC KEY\n",
                    StandardCharsets.UTF_8,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING);

            if (Files.exists(target, LinkOption.NOFOLLOW_LINKS)) {
                throw new IOException("Target already exists");
            }

            try {
                Files.move(
                        temp, target,
                        StandardCopyOption.ATOMIC_MOVE);
            } catch (AtomicMoveNotSupportedException ex) {
                // Never silently fall back to copy + chmod.
                throw new IOException("Atomic move is required", ex);
            }

            requireExactPermissions(target, FILE_PERMISSIONS);

            if (!Files.getOwner(target)
                    .equals(Files.getOwner(dir))) {
                throw new IOException("Unexpected owner mismatch");
            }

            System.out.println("Demo file created with 0600");
            System.out.println("Directory created with 0700");

        } finally {
            // If moved, temp is gone; on error, delete temporary demo
            // file. Do not claim secure erasure of disk bytes.
            Files.deleteIfExists(temp);
        }
    }
}
```

### 12.1. Expected Output

When run on a POSIX filesystem with trusted parent directories and required privileges:

```text
Demo file created with 0600
Directory created with 0700
```

This is **expected output**, not a claim the snippet was compiled/tested across all providers, OSs, and filesystems.

### 12.2. Why Is `Files.createTempFile(..., attrs)` Better Than `write` Then `chmod`?

Creation attributes are requested **atomically with file creation**, narrowing the window where a temporary file might carry overly permissive modes. Java NIO supports `FileAttribute` to pass POSIX permissions upfront.

Still, **effective modes must be re-checked** because filesystems, providers, `umask`, and default ACLs can alter outcomes—hence the post-creation validation.

### 12.3. Why Reject Non-POSIX Filesystems?

On Windows/NTFS, access uses ACLs inexpressible via `PosixFilePermissions`. The demo **fails closed** rather than creating files with unexpectedly broad permissions.

Cross-platform production apps require a **dedicated, tested Windows ACL branch** or OS-native secret managers/key stores.

### 12.4. Critical Limitations of This Demo

- `dir` is trustworthy only when **all parent directories and inputs lie strictly under provisioner control**.
- A `0600` file still leaks if the process sharing its UID is compromised.
- `Files.move` semantics vary when targets exist; the demo creates a fresh directory to avoid collisions, yet is not a complete solution against races across untrusted directory trees.
- `ATOMIC_MOVE` is atomic at the filesystem namespace level; **it does not guarantee power-loss durability or `fsync` persistence**.
- Does not inspect extended/default ACLs, SELinux policies, network filesystem semantics, or Windows permissions.
- Does not generate cryptographic keys, rotate, encrypt payloads, or prevent memory exposure.
- Production durability requires flushing/`fsync`, crash recovery, and versioned publication.
- `deleteIfExists` is not cryptographic erasure; SSDs, filesystem snapshots, and backups retain bytes.

**Educational purpose:** distinguish **creating files with proper permissions** from **managing secrets securely across their entire lifecycle**.

---

## 13. Java 17: Checking File Permissions Before Loading Keys

A service can validate key-file permissions on POSIX before reading:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermission;
import java.util.EnumSet;
import java.util.Set;

public final class KeyFilePermissionGuard {
    private KeyFilePermissionGuard() {}

    static void validatePrivateKeyFile(Path file)
            throws IOException {

        if (Files.isSymbolicLink(file)) {
            throw new IOException("Unexpected key symlink");
        }

        if (!Files.isRegularFile(
                file, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Key path is not a regular file");
        }

        Set<PosixFilePermission> p =
                Files.getPosixFilePermissions(
                        file, LinkOption.NOFOLLOW_LINKS);

        Set<PosixFilePermission> prohibited = EnumSet.of(
                PosixFilePermission.GROUP_READ,
                PosixFilePermission.GROUP_WRITE,
                PosixFilePermission.GROUP_EXECUTE,
                PosixFilePermission.OTHERS_READ,
                PosixFilePermission.OTHERS_WRITE,
                PosixFilePermission.OTHERS_EXECUTE,
                PosixFilePermission.OWNER_EXECUTE
        );

        for (PosixFilePermission bad : prohibited) {
            if (p.contains(bad)) {
                throw new IOException(
                        "Private key file has overly broad mode");
            }
        }

        if (!p.contains(PosixFilePermission.OWNER_READ)) {
            throw new IOException("Owner cannot read key file");
        }
    }

    public static void main(String[] args)
            throws IOException {

        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Pass trusted private key path");
        }

        Path file = Path.of(args[0])
                .toAbsolutePath()
                .normalize();

        validatePrivateKeyFile(file);

        // Only after validation begin loading the key per
        // trusted provider / application policy.
        // Never print raw keys or file contents.
        System.out.println("POSIX mode check passed");
    }
}
```

### 13.1. Why This Check Is Not a Complete Security Guarantee

The method checks only that:

- The final path is a regular file (not a symlink).
- Mode bits grant no group/others permissions.
- The owner can read.

It **does not verify**:

- That the file owner is the exact expected service account.
- That parent directories are protected from attacker modification.
- Absence of TOCTOU between `validate` and `open`.
- That ACLs/mounts/mandatory access controls do not widen effective access.
- That key contents weren't altered.
- That the file isn't a previously exposed key copy.

**Never describe `validatePrivateKeyFile` as a complete security boundary.** Production needs safe file-descriptor handling, trusted directory/file identities, owner/ACL checks, and OS-specific tests—or architectures avoiding PEM files altogether.

### 13.2. Kubernetes Symlinks Are a Crucial Exception

This guard **deliberately rejects symlinks**. Yet Kubernetes Secret projected volumes rely on platform-managed symlinks for atomic updates, so running this guard on a valid Secret volume will fail.

In Kubernetes, design a **projected-volume trust model**: verify mount source, **target file's effective UID/GID/mode**, directory protections, and Pod privileges—never blindly ban all symlinks without understanding platform mechanics.

### 13.3. Avoiding Race Conditions Between Check and Read

The sequence:

```text
check permissions
    -> attacker swaps file/symlink
        -> application opens different file
```

is a **time-of-check/time-of-use (TOCTOU)** race whenever directories/paths are attacker-writable.

Strengthen defenses by:

- Using directories non-writable by attackers.
- Resolving key paths from trusted config, never requests.
- Refusing untrusted symlinks.
- Using platform-safe file-descriptor/handle APIs where needed.
- Checking ownership, inode, file type, ACLs, and source properly.
- Preferring secret mounts or KMS/HSM boundaries over homegrown filesystem security frameworks.

---

## 14. Symlinks, Hard Links, Path Traversal, and File Replacement

### 14.1. Why Symlinks Are Dangerous

If a privileged process writes a key file to an attacker-controlled path:

```text
/tmp/key-output.pem -> /home/victim/important-file
```

a symlink can cause **arbitrary file overwrites** or place secrets in unintended spots if APIs follow symlinks by default.

Conversely, reading `keys/current.pem` through an attacker-modifiable symlink can trick the app into loading **an attacker-chosen key or tampered file**.

### 14.2. Hard Links and Ownership

Hard links create multiple directory entries pointing to one inode, unlike symlinks. Hard-link creation is restricted by OS permissions and sysctls on modern kernels, yet never rely on that to justify storing keys in world-writable directories.

A key file with tight mode bits yet having extra hard links or copies elsewhere still creates exposure and drift during rotation.

### 14.3. Path Traversal from Untrusted Configs

Wrong:

```java
Path keyPath = Path.of("/keys", request.getKeyName());
```

when `keyName` comes directly from unchecked client input. Inputs like `../...` escape the intended directory.

Safer design:

1. Authenticate principal.
2. Determine authorized tenant/purpose server-side.
3. Resolve `logicalKeyName` via a trusted registry.
4. Obtain only **file descriptors/key handles** inside allowlisted trusted root paths.
5. Never let callers specify arbitrary paths, KMS URIs, or private key objects.

**Never rely on filenames to replace IAM or tenant authorization.**

### 14.4. Atomic Replacement and Its Limits

During rotation, create the new file and use atomic rename on the same filesystem to flip pointers. Readers observe **either the complete old version or complete new version**, never partial writes.

Requirements:

- Create the new file with exact permissions and ownership **before cutover**.
- Verify key contents, certificates, and key pairing per policy.
- Retain references/backups to old versions while still needed.
- Keep provisioning directories and symlinks strictly controlled.
- Note that apps holding open file descriptors keep reading the old version.
- Address `fsync`/durability, rollback, caching, and reload signaling.

Running `chmod 600` **after** an atomic move opens a window with wrong permissions. Permissions must be right at creation.

---

## 15. Docker/Containers: Image Layers Are Not Private Key Vaults

### 15.1. Common Build Mistake

Never do:

```dockerfile
COPY private-key.pem /app/private-key.pem
RUN chmod 600 /app/private-key.pem
```

Even though the image file holds `0600`, the raw secret is baked into an image layer readable by anyone pulling/inspecting the image, registry artifacts, build caches, or hosts.

Similarly:

```dockerfile
COPY private-key.pem /tmp/private-key.pem
RUN rm /tmp/private-key.pem
```

does not erase the secret from earlier layers. **Deleting in a new layer never removes bytes from prior history layers.**

### 15.2. Better Key Provisioning Approaches

- Use runtime secret mounts from orchestrators/secret managers.
- Use KMS/HSM via workload identities wherever possible, eliminating private key files.
- When Docker builds genuinely need secrets for dependency fetches, use supported build-secret mounts (e.g., BuildKit secrets)—never `ARG`/`ENV` or image layers.
- Never print raw secrets in build logs.
- Isolate service UIDs, container filesystems, and least privilege.
- Restrict access to image registries, CI caches, and artifact retention.

### 15.3. Root Inside a Container Does Not Imply Safety

A root-running container reads mounted files inside itself; host impact depends on namespaces, capabilities, rootless/userns settings, mounts, and runtime policies.

Never assume:

```text
File mode 0600 inside container -> immune to host compromise
```

Host admins, container runtimes, and privileged workloads can still read secrets depending on architecture. Evaluate container escapes, shared volumes, and runtime secrets.

### 15.4. Read-Only Mounts Protect Only One Direction

Mounting with `readOnly: true` stops the app from modifying mounted files. Yet it **does not stop an authorized process from reading secrets and logging or exfiltrating them**.

Read-only mounts + OS permissions + workload identity + app authorization work together as layers.

---

## 16. Kubernetes Secrets: `defaultMode`, `runAsUser`, `fsGroup`, and Symlinks

### 16.1. Mounting Secrets as Files

Illustrative manifest:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: billing-demo
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
  containers:
    - name: app
      image: example.invalid/billing:demo
      volumeMounts:
        - name: tls-key
          mountPath: /var/run/billing-keys
          readOnly: true
  volumes:
    - name: tls-key
      secret:
        secretName: billing-tls
        defaultMode: 0400
```

**Illustrative manifest only.** If the secret file ends up owned by `root` with mode `0400`, UID `10001` may **fail to read it**. Never copy this snippet assuming it runs identically across all clusters.

Design **UID/GID, volume type, kubelet behavior, and admission/security policies** for your actual Kubernetes distribution and provider.

### 16.2. `defaultMode` Is a Permission Bitmask, Not Key Length

In Kubernetes YAML, `0400` specifies octal owner-read-only mode; in JSON, the same value appears as **decimal `256`**. YAML/JSON parsers and versions handle numeric formats differently.

Therefore, with GitOps/templating:

1. Check YAML parser behavior.
2. Inspect rendered manifests.
3. Verify **actual file modes inside the running Pod**.
4. Verify owner and group.
5. Test actual file reads as the container's UID.

Never mistake `0400` for 400 bits or assume identical behavior across all toolchains.

### 16.3. `fsGroup` Behavior Varies by Volume Type

A Pod may set:

```yaml
securityContext:
  runAsUser: 10001
  fsGroup: 20001
```

Yet actual group ownership/permissions depend on volume plugins, CSI drivers, and Kubernetes policies. Never assume `fsGroup` alters permissions on all Secret volumes uniformly.

If file mode permits only owner reads, adding a group **does not grant group read**. Choose an approved delivery model: vetted sidecar/init containers, drivers supporting owner/mode, or external secret delivery with protected staging directories.

### 16.4. Kubernetes Secret Projection and Symlinks

A projected Secret volume typically structures files as:

```text
tls.key -> ..data/tls.key
..data -> ..2026_.../
```

This supports relatively atomic updates. Therefore:

- `ls -l` on the link prints **symlink permissions**, not necessarily the target's effective mode.
- Inspect the target file's mode properly (e.g., `stat -L` on Linux where suitable).
- Prevent attackers from controlling mount paths or projected volumes.
- Avoid rules rejecting "all symlinks as attacks" where platform-managed symlinks are standard.
- Apps caching key bytes or holding open file descriptors will not pick up rotated secrets automatically.

### 16.5. `subPath` and Secret Updates

In Kubernetes, Secrets mounted with `subPath` generally **do not receive automatic Secret updates** like standard projected volumes. Designs relying on hot reloads must check actual mount mechanics.

If apps read keys at startup into memory, volume updates **do not rotate active in-memory keys**. Use controlled reloads/restarts, key versioning, and mTLS/signature compatibility tests.

### 16.6. Secrets Are Not Encrypted Merely by Base64

Kubernetes `Secret` manifests encode `data` in Base64. **Base64 is not encryption.** Verify:

- RBAC restricting the Secret API.
- Etcd encryption at rest per cluster setup.
- Node/kubelet/mounted-volume privileges.
- Namespace and service-account isolation.
- Admission policies, audits, and backups.
- Cluster-admin/operator privileges and pod exec access.

Mounting a Secret at `0400` **does not solve** API-server or cluster-admin compromises.

---

## 17. CI/CD and Infrastructure-as-Code: Keep Keys Out of Artifacts

### 17.1. Common Private-Key Leak Spots

- Git repositories, including history even after file deletion.
- CI workspaces, caches, and artifact uploads.
- Docker build contexts and image layers.
- Logs running `set -x` or dumping full environments.
- Shell arguments or command history holding keystore passwords or raw secrets.
- Test reports, exception dumps, stack traces.
- Terraform state files or rendered templates holding plaintext secrets.
- Package registries or support-ticket attachments.

Running `chmod 600` on a key file **inside a CI runner** does not retract copies already uploaded elsewhere.

### 17.2. Sound Provisioning Pipeline

```mermaid
flowchart TD
    A["Authenticated CI workload"] --> B["IAM/approved secret manager"]
    B --> C["Fetch key handle / short-lived secret"]
    C --> D["Trusted dedicated directory"]
    D --> E["Create file with restrictive owner/mode"]
    E --> F["Verify permissions + contents metadata"]
    F --> G["Start service as least-privilege UID"]
    G --> H["Audit use + cleanup/rotation"]
```

Whenever possible, eliminate raw private-key files: let services call HSM/KMS via dedicated identities. Where files are mandatory, strictly isolate runners, retention, and access, purging raw secrets after deployment.

### 17.3. `umask 077` and Secret Masking

A provisioning script may set:

```bash
umask 077
```

**Yet CI secret masking is never foolproof.** Transformed, encoded, split, or unusually formatted secrets evade masking. Keep secrets out of logs from the start.

### 17.4. `.gitignore` Does Not Guarantee Secrets Stay Uncommitted

`.gitignore` skips untracked files matching patterns, yet:

- Already-tracked files stay tracked.
- Developers can `git add -f`.
- Secrets still surface in command output, patches, or artifacts.
- Any committed credential must be **revoked/rotated** per risk assessment, not merely deleted from the latest commit.

### 17.5. IaC Must Not Embed Raw Keys

Prefer:

```yaml
keyReference: kms://approved/key/immutable-id
keyPurpose: DIGITAL_SIGNATURE
serviceIdentity: billing-svc
environment: prod
```

Over:

```yaml
privateKeyPem: "-----BEGIN PRIVATE KEY-----..."
```

Inspect state-backend security, plan outputs, secret interpolation, and access logs. Key references are not raw secrets, yet still require ownership/tenant and integrity validation.

---

## 18. File Encryption at Rest and Permissions Are Separate Layers

### 18.1. File Permissions Protect at the OS-Identity Layer

POSIX `0600` blocks other users by mode bits; NTFS ACLs enforce Access Control Entries. Yet root/admin compromises or raw disk/backup reads can bypass OS permissions.

### 18.2. Encrypting Files with Passphrases

Private keys can sit in **encrypted PKCS#8** or password-protected keystores, curbing risk if an attacker steals the file without the passphrase.

However:

- Passphrases may be weak or stored right next to the file.
- Apps must decrypt keys into memory to use them.
- Formats and KDFs must be modern—avoid legacy outdated algorithms.
- Losing the passphrase risks unrecoverable data loss.
- Misconfigured permissions widen exposure and offline-guessing opportunities.

**Never use password protection to excuse lax file permissions.**

### 18.3. Full-Disk Encryption

BitLocker, LUKS/FileVault, and equivalent disk encryption protect against **lost/stolen hardware/disks** per threat model. Once unlocked and running, authorized users/processes read files freely—disk encryption **does not block them**.

### 18.4. Secret Managers and KMS/HSM

For critical long-lived private keys, eliminating raw files matters far more than tuning `chmod`:

```text
Service identity
   -> KMS/HSM API
   -> Sign/Decrypt/Wrap inside approved boundary
   -> Returns ciphertext/signature or secret per API contract
```

If APIs return plaintext DEKs to apps, DEKs enter memory requiring separate controls. If HSM `Sign` returns only signatures while keeping private keys non-exportable, raw-key-file leakage disappears from the design.

### 18.5. No Single Layer Suffices

Defense-in-depth stack:

```text
Strong cryptography
+ Secure key generation
+ Filesystem/ACL least privilege
+ Workload isolation and IAM
+ Encryption at rest or module-backed keys
+ Runtime memory/log hygiene
+ Auditing and incident response
+ Lifecycle/rotation/backups
```

Omitting any critical layer opens attack vectors regardless of algorithm strength.

---

## 19. Rotating Key Files: Replace the Key Properly, Not Just Bytes

### 19.1. Rotation Goals

When replacing private keys or PKCS#12 files:

- New keys come from secure cryptographic sources.
- New files get exact owner/group/mode at creation time.
- Matching certificates/public keys are issued/registered.
- Apps switch to the new key version in a controlled rollout.
- Verifiers receive the right public keys/certificates.
- Historical data/signatures remain handled per retention.
- Old keys face restricted operations, revocation, or destruction per policy.

### 19.2. Cutover Pattern

```mermaid
sequenceDiagram
    participant P as Provisioner
    participant FS as Protected key directory
    participant A as Java service
    participant V as Verifier/Peer
    P->>FS: Create v2 with approved owner/mode
    P->>FS: Validate key+cert, ACLs, and metadata
    P->>V: Publish trusted public key/certificate v2
    P->>FS: Atomic/controlled cutover of active reference
    P->>A: Reload/restart with v2
    A->>V: Sign or mTLS with v2
    V-->>A: Verify via trusted key binding
    P->>FS: Retire v1 after compatibility review
```

Not all apps support hot reload; many need rolling restarts and certificate/key acceptance overlap windows.

### 19.3. New File Permissions Matter Just as Much as Old Ones

Common mistake:

```text
Old file: 0600
New file copied from CI workspace: 0644
Alias/current symlink switched to new file
```

The app keeps running while secrets turn readable to other local users. **Verify target file permissions prior to cutover**, not just alias names.

### 19.4. Never Overwrite an Actively Used File in Place

Overwriting a private key file while processes read it risks half-written reads or key/certificate mismatches. Write a new versioned file, validate consistency, and flip pointers cleanly.

Treat alias/symlink/reload steps as a **state machine** with:

- Version metadata.
- Tested rollback paths.
- Tight directory permissions.
- Multi-instance synchronization.
- Auditing and failure alerting.

### 19.5. Rewrapping DEKs Differs from Replacing DEK Files

If file-stored private keys or KEKs leak, swapping files or changing passwords alone rarely suffices:

- **Exposed DEK:** generate a fresh DEK and re-encrypt data.
- **Exposed KEK:** scope wrapped DEKs/ciphertexts attackers could grab; rewrap or re-encrypt per blast radius.
- **Exposed signing key:** revoke/replace keys, update verifiers, audit historical signatures.
- **Exposed TLS private key:** replace cert/key and evaluate sessions/exposure per protocol config and forward secrecy.

**Running `chmod` after a secret was copied never removes copies already outside control.**

---

## 20. Backups, Snapshots, Logs, and Copies: Boundaries Beyond the Original File

### 20.1. Original Permissions Do Not Travel with Backups

A file:

```text
/opt/billing/keys/signing-private.pem 0600
```

may land in object-storage backups or bundles under entirely different access policies. Verify:

- Backup encryption at rest.
- Download/decryption permissions.
- Retention and lifecycle.
- Operator/DR roles.
- Backup access audits.
- Ability to purge/destroy key copies per policy.
- Copies created by CI, local dev setups, or debugging.

### 20.2. Snapshots Can Retain Old Keys After Rotation

If a private key rotates on day T1 while a T0 snapshot holds the old key, **key rotation failed to eliminate every copy**.

Track:

```text
active key version
retired key versions
backup/snapshot copies
data and certificate dependencies
retention/legal holds
deletion and incident policies
```

Where evidence retention applies, keys cannot always be wiped immediately; restrict historical operations to verify/decrypt only per policy.

### 20.3. Hard Deletes Are Not Cryptographic Erasure

File deletion or overwriting on filesystems/SSDs with wear leveling, snapshots, copy-on-write, and backups never guarantees material vanished. Cryptographic erasure works when data is protected under destroyable keys with zero surviving copies, requiring accurate key hierarchy and recovery tracking.

### 20.4. Logs and Crash Dumps

Apps may inadvertently log:

```text
privateKey.getEncoded()
AES key as Base64
PKCS12 password
```

or stack traces holding secret inputs—all **exposure surfaces outside the key file**. Enforce secure logging/redaction and OS restrictions on core dumps and crash diagnostics.

Tight file modes **cannot prevent** attackers from reading raw DEKs printed into broadly readable logs.

### 20.5. `tmpfs` and Memory

Placing keys in `tmpfs` avoids persistent disk writes in certain configurations, yet never guarantees:

- Freedom from swap or crash dumps.
- Absence of copies in process heaps.
- Immunity from admin or container-escape reads.
- Freedom from needing file permissions/ACLs.
- Absence of backups or snapshots of related state.

Adopt `tmpfs` per threat model, never claiming "100% never touches disk" without verifying kernel and runtime behavior.

---

## 21. Governing File Permissions Across the Key Lifecycle

| Stage | What Permissions / Controls Must Do | Failure Mode |
|---|---|---|
| **Generate** | Generate via CSPRNG/KMS/HSM; if writing files, create with tight mode/ACL upfront. | Creating `0644` file then running `chmod`. |
| **Distribute** | Send strictly to authorized service identity/host; audit delivery. | Sending via email/chat or storing in public artifacts. |
| **Store** | Exact owner/group/ACL/parent directories; encryption at rest as needed. | `0600` file owned by a UID shared across services. |
| **Use** | Process reads keys strictly for intended purpose, tenant, and operation. | Accepting arbitrary client-supplied paths or key IDs. |
| **Rotate** | Create versioned file, verify, atomically publish, reload. | New key lands at `0644` or mismatches certificate. |
| **Revoke** | Block access and usage; invalidate related sessions/grants. | Running `chmod 000` while in-memory/loaded copies survive. |
| **Destroy** | Check backups, dependencies, retention; destroy per vetted mechanism. | Deleting key still needed for historical decrypt/verify. |
| **Audit** | Record who/what/when/where, permission changes, access anomalies. | Logging raw keys or missing permission-change evidence. |

### 21.1. `chmod 000` Does Not Mean Key Revoked

Once an app loads a private key into RAM or an HSM still accepts `Sign`, changing file permissions afterward leaves active key copies and crypto handles working.

Revocation must address **runtime state, key usage permissions, certificate/issuer status, HSM grants, app sessions, and trusted public keys** according to key type.

### 21.2. Deletion Gate

Before deleting a key file or disabling a KMS/HSM key:

```text
Do any data/ciphertexts still depend on it?
Do any wrapped DEKs/backups need opening?
Do historical signatures require verification?
Do any credential/certificate sessions remain active?
Do copies require revocation?
What legal holds and approvals apply?
```

Perfect file permissions mean little if operations delete keys prematurely and cause permanent data loss.

---

## 22. Key Inventory and Policy-as-Code for File Permissions

### 22.1. Metadata to Track

An inventory entry can hold:

| Field | Example | Meaning |
|---|---|---|
| `keyId` | `billing-sign-v4` | Logical/version identifier. |
| `keyPurpose` | `DIGITAL_SIGNATURE` | Prevents mixing up with DEK/KEK. |
| `storageType` | `FILE`, `KMS`, `HSM`, `OS_KEYSTORE` | Where key resides. |
| `pathReference` | `/opt/billing/keys/...` | Governed reference, zero raw keys. |
| `environment` | `prod` | Usage boundary. |
| `tenantScope` | `shared` | Tenant separation model. |
| `ownerPrincipal` | `billing-svc` | Principal owning/reading key. |
| `groupPrincipal` | `billing-key-readers` | Permitted group if any. |
| `expectedFileMode` | `0600` | Expected POSIX rule. |
| `observedFileMode` | `0600` | Last verified metadata. |
| `aclPolicyRef` | `acl-billing-v2` | OS-specific ACL rules. |
| `parentDirectoryPolicy` | `0700` / `0750` | Inspects beyond the file itself. |
| `keyOrigin` | `HSM_GENERATED`, `IMPORTED`, `APP_GENERATED` | Material provenance. |
| `exportPolicy` | `NON_EXPORTABLE`, `APPLICATION_MEMORY` | Whether raw keys enter apps. |
| `lastVerifiedAt` | UTC timestamp | Latest reconciliation. |
| `rotationDueAt` | UTC timestamp | Scheduled replacement. |
| `policyVersion` | `key-storage-2026-v1` | Baseline evaluated against. |

**Note:** storing paths and owners reveals architectural details. Apply proper IAM/retention to inventory without storing raw private keys or passwords.

### 22.2. Sample Policy by Material Type

```yaml
policyId: key-file-storage-baseline
version: 1

rules:
  - materialType: PRIVATE_KEY
    environment: prod
    storagePreference: HSM_OR_OS_KEYSTORE
    ifFileRequired:
      posixModesAllowed: ["0400", "0600"]
      parentDirectoryModesAllowed: ["0700"]
      authorizedReader: service-identity
      prohibitBroadAcl: true
      prohibitUntrustedSymlink: true

  - materialType: PKCS12_WITH_PRIVATE_KEY
    environment: prod
    ifFileRequired:
      posixModesAllowed: ["0400", "0600"]
      requirePasswordProtection: according-to-crypto-policy
      requireSecretPasswordSource: true

  - materialType: PUBLIC_CERTIFICATE
    environment: prod
    integrityProtectionRequired: true
    restrictWriteTo: approved-provisioner
```

This is **illustrative policy-as-code**, not syntax for any specific engine or provider. Containers, Windows, and group-readable volumes require reviewed profiles instead of applying `0600` blindly everywhere.

### 22.3. Inspect Beyond Mode Bits

A production policy guard should verify:

```text
file type / symlink policy
file owner / group
POSIX mode or NTFS DACL/ACE
directory traversal and write permissions
effective access tests
container UID/GID and mount semantics
SELinux/AppArmor/OS sandboxes
key content/provenance where permitted
backup/image/CI copies
rotation/key versions
```

No single `stat -c %a` checks all of these.

### 22.4. Compliance Results Must Support `UNKNOWN`

If an evaluator cannot query ACLs on a file share:

```text
status = UNKNOWN
reason = permission-metadata-unavailable
```

Never report `PASS` merely because a key sits under `/secure/`. Nor assume compromise blindly; investigate and escalate per risk tier.

---

## 23. Monitoring and Auditing Access-Permission Changes

### 23.1. Events Worth Monitoring

- File permissions widening from `0600` to `0644`/`0666`.
- ACLs adding non-allowlisted users/groups.
- Owner/group changes.
- Unexpected write access appearing on parent directories.
- Keys copied to un-inventoried paths.
- Private keys surfacing in images, repositories, logs, or CI artifacts.
- Symlinks or target files altered outside rotation windows.
- Certificate/key-pair mismatches post-deploy.
- Services failing key reads after UID/GID shifts.
- KMS/HSM grant edits, key alias cutovers, or key disables.

### 23.2. Logging Without Secrets

A well-formed event records:

```text
timestamp
host/pod/service
principal/workload identity
keyId/version or hashed path reference
eventType = PERMISSION_DRIFT / KEY_FILE_REPLACED
previousMode / currentMode
owner / group / policyVersion
actor / correlationId
decision / remediationStatus
```

Never place private key contents, keystore passwords, raw DEKs/KEKs, or file dumps inside alerts.

### 23.3. Monitor Effectively, Not Just Configuration

A daily scanner detects `0644` hours late. For production signing keys, detection SLAs may be much tighter.

Combine:

- Pre-deploy admission/CI gates.
- Immediate post-mount/post-provision checks.
- OS-appropriate file-integrity/permission monitoring.
- Real-time events on owner/mode/ACL edits.
- Scheduled reconciliations.
- On-call owners and incident playbooks.

**Alerts without an assigned responder are not an operational control.**

---

## 24. Incident Response: Private Key Found World-Readable

### 24.1. Scenario

A security scanner detects:

```text
/opt/payment/keys/signing.pem mode 0644
```

For 12 hours, other users on the host could read the file. There is no immediate proof of extraction, yet the **confidentiality boundary was breached**.

### 24.2. Risk-Ordered Actions

1. **Scope:** host, filesystem, key ID/version, principals, and window of open permissions.
2. **Stop further exposure:** fix permissions/ownership and directory ACLs per approved runbook without causing unintended service outages.
3. **Preserve evidence:** permission history, EDR/audits, process lists, access logs, file metadata; never copy raw keys into tickets.
4. **Assess access likelihood:** which users/processes could read it, which snapshots/backups captured copies, did it enter logs or images?
5. **Handle key compromise per risk:** for potentially exposed private signing keys, prioritize generating a new key, updating public keys/certificates/trust, and revoking/disabling the old key.
6. **Check dependent systems:** JWT/JWS, TLS/mTLS, stored signatures, CA/trust registries, active sessions, and retention.
7. **Fix root cause:** `umask`, CI file copy, UID/GID, volume permissions, IaC, default ACLs, or rotation scripts.
8. **Re-test:** negative access tests, audits, failover, and rollback scenarios.
9. **Update runbooks/policies:** add guardrails blocking `chmod 777` and secret artifact leaks.

### 24.3. `chmod 600` Alone Is Insufficient

If an attacker already copied the private key, resetting `0600` **does not revoke the key**. By key type:

- Private signing key: revoke/replace; review signature validity.
- TLS key: replace cert/key; evaluate sessions and protocol exposure (e.g., forward secrecy).
- HMAC key: rotate shared key across parties; tighten replay windows and verify messages.
- AES DEK: re-encrypt data under new DEK.
- KEK: assess wrapped DEKs and ciphertext copies; rewrap/re-encrypt per scope.

### 24.4. Do Not Assume Access Definitely Occurred

`0644` proves other principals **could** read via mode bits if paths allowed; it does not prove someone **actually** read it. Pair audits, host forensics, and impact analysis—while recognizing absent logs never prove no copy was made.

---

## 25. Case Study: Protecting a Java Microservice's Signing Key in Kubernetes

### 25.1. Context

A platform runs:

- `Payment Service` in Java 17 signing webhooks and authenticating via mTLS.
- Multiple Kubernetes replicas, separating production and staging.
- One private signing key, one certificate chain, and one truststore.
- Approved KMS/HSM and secret manager.
- CI/CD deploying versioned artifacts.
- Key inventory, central auditing, and backup/DR.

Requirements:

1. No one outside authorized workloads can read the private key.
2. Zero raw private keys in images, repositories, or CI artifacts.
3. Private key rotation causes no key-version confusion across pods.
4. Never open `0777` permissions to bypass mounted Secret errors.
5. Audits/alerts fire on ACL or key-version drift.
6. Support upgrading to non-exportable HSM keys if threat model requires.

### 25.2. Layered Design

**Preferred option when non-exportable signing keys are required:**

```text
Workload identity -> authorized KMS/HSM Sign
                   -> signature
Private key never exists as a PEM file inside the Pod
```

Verify KMS/HSM algorithm support, latency, rate limits, business authorization, auditing, and key availability—not every provider supports all signing modes.

**File-based option when permitted by policy:**

```text
Secret manager / Kubernetes Secret
    -> mount into Pod with verified UID/GID/mode
    -> Java TLS/signing provider loads file
    -> key exists only inside Pod/process per data flow
```

Each Pod mounts only its service/tenant-scoped key; never share one volume holding multiple unrelated private keys.

### 25.3. Container-Level Controls

- `runAsNonRoot` and distinct service UIDs.
- Read-only root filesystem where feasible.
- Read-only Secret volumes.
- Never mount the Docker socket or arbitrary host paths.
- No privileged containers or unnecessary Linux capabilities.
- Network policies and workload identities constraining reachability.
- Never share one UID/group across sensitive services.
- Inspect effective permissions on the target file of projected Secrets.

### 25.4. Post-Deploy Verification

A safe test suite verifies:

```text
Service account can read its own key: PASS
Other app identity can read key: DENIED
Key target effective owner/mode: matches approved policy
Parent/mount path writable by unrelated workload: NO
Secret present in image layers: NO
Secret value appears in logs/artifacts: NO
mTLS/signature succeeds under expected key version: PASS
```

Evidence must come from live runtime checks, not merely reading YAML manifests.

### 25.5. Rotation Model

```mermaid
flowchart TB
    Gen["Generate new key/version"] --> Publish["Publish certificate/public key"]
    Publish --> Secret["Provision secret or HSM key ID"]
    Secret --> Verify["Verify ACL/UID/GID + key metadata"]
    Verify --> Roll["Rolling reload/restart Pods"]
    Roll --> Accept["Confirm active key version in app"]
    Accept --> Audit["Audit + monitor"]
    Audit --> Retire["Retire old key after overlap"]
```

If apps do not hot-reload projected Secrets, perform rolling restarts. Update TLS key/cert pairs atomically. When signing JWT/JWS, verifiers must trust public keys by verified issuer and `kid`—never client-supplied keys.

### 25.6. Common Incidents and Handling

| Incident | Possible Cause | Never Do | Proper Remediation |
|---|---|---|---|
| Pod UID `10001` cannot read `0400` root-owned key | Ownership/mode mismatch | `chmod 777` | Fix delivery/UID/GID or CSI/init workflow safely |
| One replica signs with old key | Secret cache/`subPath`/unreloaded app | Delete old public key immediately | Track active versions and run rolling updates |
| Signing key leaked in image layer | Build `COPY`d key | Merely `RUN rm` | Revoke/rotate; purge pipeline/image artifacts |
| App reads different file post-rotation | Symlink/mapping drift | Ignore key ID/version | Verify target, trusted path, controlled cutover |
| Keystore password in broad ConfigMap | Confused config with secret | Leave as-is because PKCS12 has password | Secret delivery + IAM + rotation |
| Right mode yet process reads other tenant's key | Shared UID/volume or bad authz | Merely rename files | Tenant isolation, identity/volume/key mapping |

### 25.7. Evidence to Preserve

- Manifest/IaC policy versions, Secret references, deployment revisions.
- Effective UID/GID/mode/ACLs (never raw keys).
- Positive and negative principal test results.
- Key version IDs, public certificate serials/fingerprints.
- Rotation, revocation, reload, and audit events.
- Image/artifact scan and DR test results.
- Approved exceptions if specialized permissions were granted.

---

## 26. Common Mistakes and Fixes

| Mistake | Why Dangerous? | Fix |
|---|---|---|
| `chmod 777 private.key` | Broad read/write access; key theft/forgery. | Least-privilege owner/group/ACLs. |
| `chmod 600` while service runs as root | Huge blast radius; no process isolation. | Dedicated UIDs, IAM, privilege separation. |
| `chmod 600` under UID shared by multiple services | All services sharing UID can read it. | Separate identities, container/OS boundaries. |
| Tight file mode inside world-writable parent dir | Allows entry/symlink replacement. | Lock down permissions along entire path. |
| `umask 022` writing secret before `chmod` | File briefly created as `0644`. | Set mode atomically at creation; `umask 077`. |
| Checking `ls -l` while ignoring ACLs | Misses effective access grants. | `getfacl`, NTFS ACLs, access tests. |
| `shared-services` group reads all private keys | Excessive blast radius. | Per-service/purpose groups/ACLs. |
| Running app as root just to read secrets | Privileged app compromise. | Provision proper owner/group. |
| Packing private keys into Docker images | Secrets survive in image layers/caches. | Runtime secret delivery / KMS / HSM. |
| Removing key in Dockerfile layer after `COPY` | Earlier layer retains key bytes. | Keep keys out of build context/layers. |
| Kubernetes `defaultMode: 0400` with non-matching nonroot UID | Pod cannot read file. | Align owner/mode/`fsGroup`/driver. |
| Treating all Kubernetes symlinks as attacks | Projected Secrets rely on symlinks. | Trust platform mount source; verify target effectively. |
| Using Secret `subPath` expecting live updates | Key versions go stale. | Controlled reloads/rollouts; check app behavior. |
| Treating Base64 Kubernetes Secrets as encrypted | Base64 is encoding only. | RBAC, etcd encryption at rest, node controls. |
| Saving PKCS12 password beside broadly readable files | Negates password layer. | Separate secret manager and access controls. |
| Letting any user write truststores | Enables injecting rogue CAs. | Protect integrity and auditing. |
| Running `getPosixFilePermissions` to validate Windows | NTFS ACLs use a different model. | Dedicated Windows ACL validation. |
| Only running `chmod` after key exposure | Fails to revoke stolen copies. | Revoke/rotate and handle dependencies. |
| Renaming files on rotation while forgetting modes | New key ends up broadly readable. | Create securely + verify before cutover. |
| Ignoring active in-memory process key versions | App keeps using stale key in RAM. | Reload/restart and version tracking. |
| Logging raw keys in CI logs/traces | Creates copies outside filesystem policy. | Never log secrets; scan and rotate if leaked. |
| Deleting file thinking key is destroyed | Backups/snapshots/SSDs retain copies. | Key lifecycle/cryptographic erasure per policy. |
| Letting clients supply KMS key IDs from config | Confused deputy / tenant bypass. | Server-side registry and authorization. |
| Treating `0400` files as absolutely immutable | Owners can alter directory entries; root overrides. | Directory integrity, separate provisioner, OS controls. |
| Skipping DR tests | Key loss renders ciphertexts unreadable. | Versioned inventory and restore drills. |

---

## 27. Production Checklist for Key File Permissions

### OS / Filesystem

- [ ] Distinguished **private/secret key files** from public certificates/trust material.
- [ ] Private key files on POSIX created upfront with tight modes (`0600`/`0400` or approved profile).
- [ ] Key directories and all parent paths enforce tight owner/group/ACLs.
- [ ] No unauthorized write permissions on parent directories.
- [ ] Service UID/GID verified; root avoided unless strictly justified.
- [ ] Unrelated services do not share UIDs/groups granting unnecessary secret reads.
- [ ] `umask`, default ACLs, and effective permissions verified post-provisioning.
- [ ] Windows uses dedicated NTFS ACLs; no POSIX assumptions applied.
- [ ] Policies enforce symlink/path-traversal checks and atomic replacement.
- [ ] Negative access tests run under unauthorized principals.

### Secret Storage and Java

- [ ] Zero raw keys in images, Git, CI artifacts, logs, or broadly readable configs.
- [ ] Java/PKCS12 keystores combine password protection with OS access restrictions.
- [ ] Keystore passwords/secrets supplied via protected channels.
- [ ] Public certs/truststores protect **integrity** even when read secrecy is unnecessary.
- [ ] Non-exportable private keys prefer HSM/KMS/OS key stores where appropriate.
- [ ] Key IDs/aliases and tenants resolve from trusted sources, never arbitrary requests.
- [ ] Never call `getEncoded()` to log or inventory raw keys.
- [ ] Policies restrict memory/core dumps where apps must load secrets.

### Containers / Kubernetes

- [ ] Secret volumes mounted read-only wherever possible.
- [ ] Verified `defaultMode`, UID/GID, `runAsUser`, `fsGroup`, and driver behavior **on live Pods**.
- [ ] Accounted for projected Secret symlinks, `subPath`, and update propagation.
- [ ] Zero secrets in image layers or build caches.
- [ ] Kubernetes Secret RBAC and etcd encryption configured per risk policy.
- [ ] No unnecessary privileged pods or host mounts.
- [ ] Reload/restart mechanisms verify active key versions post-rotation.

### Lifecycle / Auditing

- [ ] Key inventory records owner, storage type, path reference, version, policy, and evidence.
- [ ] Rotation creates new files safely, checking key/cert pairing and cutover.
- [ ] File permission/ACL drift triggers alerts with assigned responders.
- [ ] Audits exclude raw private keys, DEKs, passwords, and HMAC secrets.
- [ ] Runbooks exist for world-readable key files or CI/Git copies.
- [ ] Backups/snapshots protected with clear retention and access audits.
- [ ] Dependent ciphertexts and historical signatures checked prior to deletion/revocation.
- [ ] DR drills verify decrypting/verifying historical data.
- [ ] Never treat `chmod 000`, file deletion, or renaming as complete key revocation.

---

## 28. Self-Check Questions

**Question 1.** Why is `chmod 600 private.key` usually better than `chmod 644` on multi-user hosts?

**Hint:** `0600` grants no read rights to group/others via POSIX bits; `0644` lets others read.

**Question 2.** A private key file has mode `0600` inside a group-writable directory. Is risk eliminated?

**Hint:** No. Directory write lets users replace/rename entries under certain conditions; secure the entire path.

**Question 3.** Does `chmod 400` make a key immutable to its owner or root?

**Hint:** No. Directory permissions and admin rights still allow replacing entries or changing modes.

**Question 4.** Does `umask 077` automatically convert existing key files to `0600`?

**Hint:** No. It affects newly created files in that process and remains subject to APIs/ACLs.

**Question 5.** Why can two services running as the same UID still read each other's `0600` file?

**Hint:** The kernel checks UIDs, not application names. Separate service identities.

**Question 6.** Why can `ls -l` be insufficient when a filesystem supports ACLs?

**Hint:** Named user/group entries, ACL masks, and default ACLs alter effective access.

**Question 7.** On Windows, is running `chmod 600` enough to replace NTFS ACLs?

**Hint:** No. Verify DACLs, ACEs, inherited permissions, and service identities.

**Question 8.** A truststore holds only public certificates. Does it need protection?

**Hint:** Yes, integrity protection—attackers with write access can add rogue CAs.

**Question 9.** Once a PKCS#12 file has a password, can the file be left at `0644`?

**Hint:** Not by default. Passwords can be weak/exposed and offline-guessed; enforce least privilege.

**Question 10.** Why does `RUN rm` in a Dockerfile after `COPY` fail to eliminate a private key?

**Hint:** Prior image layers retain the bytes.

**Question 11.** Why does mounting a Kubernetes Secret at `0400` sometimes break reads for `runAsUser: 10001`?

**Hint:** Ownership may be root; group/read policies must match the container's effective UID/GID.

**Question 12.** A projected Secret volume uses symlinks. Should all symlinks always be rejected?

**Hint:** No; understand platform-managed symlinks, trust mount sources, and check target file identities.

**Question 13.** Is a Base64-encoded Kubernetes Secret already encrypted?

**Hint:** No. Base64 is encoding; inspect RBAC, etcd encryption, and node permissions.

**Question 14.** Why can a raw key with strict OS file modes still leak during CI?

**Hint:** Build logs, artifacts, image layers, caches, and command history create independent copies.

**Question 15.** Is fixing file permissions after a key was world-readable enough to close the incident?

**Hint:** No. The key may have been copied; evaluate compromise, rotate/revoke, and address dependent data.

**Question 16.** Does rotating a KEK or rewrapping a DEK make an exposed DEK secret again?

**Hint:** No. If the raw DEK leaked, replace the DEK and re-encrypt data within scope.

**Question 17.** Why can checking permissions before opening a file suffer from TOCTOU?

**Hint:** Attackers can swap paths between check and open if parent directories are untrusted.

**Question 18.** Does a non-exportable HSM private key still involve file permissions?

**Hint:** There is no raw private-key file to `chmod`, yet configs, provider tokens, sockets, and credentials still need OS/IAM protection.

**Question 19.** If a service only needs to read—never replace—a private key, what owner/group layout helps?

**Hint:** File owned by provisioner, narrow reader group, group-read only for service; directory non-group-writable, ACLs verified.

**Question 20.** Why track key IDs/versions in inventory even for file-stored keys?

**Hint:** To trace rotations, certificate/signature/ciphertext dependencies, backups, audits, and incident responses.

---

## 29. Summary: `chmod` Is the Starting Point, Not All of Key Storage

**Key file permissions** restrict who can read, write, and traverse paths holding private/secret keys. On POSIX, secret files typically use `0600` or `0400` inside `0700` directories for single-service-account setups, or `0440` inside non-group-writable `0750` directories for separate reader groups. On Windows, use **NTFS ACLs** and platform-native key protections.

Key points to remember:

1. **Protect both files and parent directories:** directory permissions govern traversal, renaming, and entry replacement.
2. **Create files securely from the start:** `umask`, `FileAttribute`, and safe provisioning eliminate exposed creation windows.
3. **Verify effective access:** inspect UID/GID, ACLs, owners, mounts, container identities, and OS policies.
4. **Never use `chmod 777` to fix key-read errors:** resolve the service account's exact permissions instead.
5. **Keep raw keys out of Git, images, CI, logs, and unprotected backups:** original file permissions never guard external copies.
6. **Distinguish private keys from public certificates and truststores:** confidentiality and integrity carry distinct requirements.
7. **Kubernetes and Windows need dedicated models:** never apply POSIX `0600` blindly across every volume or provider.
8. **Rotation must verify modes, owners, key versions, and reloads:** renaming files does not rotate keys held in process memory.
9. **KMS/HSM reduces reliance on raw key files:** yet IAM, key usage, auditing, and memory exposure remain vital.
10. **File permissions cannot undo key exposure:** execute incident response, revocation/rotation/re-encryption, and historical audits.

Within **cryptographic key lifecycle management**, file permissions are an **OS-layer preventive control** linked to **key generation, secure storage, key inventory, access policies, auditing, rotation, revocation, and disaster recovery**. You need more than an unreadable file; you need a system that knows **who may use which key for which purpose, what evidence proves it, and how to respond when one defense layer fails**.

### Background References

- **NIST SP 800-57 Part 1**, *Recommendation for Key Management* — key protection, cryptoperiods, lifecycles, and usage permissions.
- **NIST SP 800-130**, *A Framework for Designing Key Management Systems* — key management system design and storage controls.
- **FIPS 140-3**, *Security Requirements for Cryptographic Modules* — protecting key material inside cryptographic boundaries.
- **POSIX / IEEE Std 1003.1**, *File Permissions and Access Control* — `rwx` semantics, owners/groups, directories, `umask`.
- **Linux manual pages**, *chmod(1), umask(2), open(2), stat(2), acl(5)* — permissions, ACLs, file operations, and limits.
- **Java SE 17 API**, `java.nio.file.Files`, `PosixFilePermissions`, `PosixFileAttributeView`, `AclFileAttributeView` — filesystem access controls.
- **OpenSSH documentation**, *SSH Key Authentication / ssh_config / sshd_config* — key files, identities, and filesystem permissions.
- **Microsoft Windows documentation**, *Access Control Lists, NTFS File Security, DPAPI/CNG* — file permissions and platform key protection.
- **Kubernetes documentation**, *Secrets, Pod Security Context, Volumes* — secret mounts, `defaultMode`, UID/GID, projected volumes, and rotation.
- **Docker documentation**, *Build Secrets / Security* — keeping raw secrets out of image build layers.
- **OWASP Key Management Cheat Sheet** — managing and protecting key material.
- **OWASP Secrets Management Cheat Sheet** — managing secrets, permissions, logging, and lifecycles.
- **OWASP Cryptographic Storage Cheat Sheet** — DEK/KEK, envelope encryption, and secure storage.
