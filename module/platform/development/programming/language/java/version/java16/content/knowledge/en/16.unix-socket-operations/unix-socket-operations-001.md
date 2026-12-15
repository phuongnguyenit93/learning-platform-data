# Socket Directory Access Permissions and Operating System User Separation

**Module:** `JAVA_VERSION_JAVA16`  
**Chapter:** Socket Operations  
**Applies to:** Java 16 and later; file permission examples focus on modern Linux/POSIX.

Java 16 brings Unix-domain sockets into the standard NIO API through `UnixDomainSocketAddress`, `SocketChannel`, and `ServerSocketChannel`. Unix-domain sockets allow processes on the same operating system to communicate via a filesystem path without opening a TCP port.

When deploying this IPC mechanism, filesystem permissions are part of the security boundary. A client process must traverse parent directories to reach the socket; the operating system checks permissions along the path and, depending on the platform, permissions on the socket file itself. Therefore, you must design the socket directory, the socket's owner/group, and the accounts running each process.

A common goal is: a service runs under a dedicated account, only users belonging to an authorized group can connect, and other users cannot read, replace, or delete the socket path.

## 1. Unix-domain sockets use filesystem paths

A Java server can bind a socket to a pathname:

```java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.ServerSocketChannel;
import java.nio.file.Path;

static void runServer() throws IOException {
    Path socketPath = Path.of("/run/myapp/service.sock");

    try (ServerSocketChannel server =
             ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {
        server.bind(UnixDomainSocketAddress.of(socketPath));
        // server.accept() to accept client connections.
    }
}
```

The client connects to the same address:

```java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

static void sendMessage() throws IOException {
    Path socketPath = Path.of("/run/myapp/service.sock");

    try (SocketChannel client =
             SocketChannel.open(StandardProtocolFamily.UNIX)) {
        client.connect(UnixDomainSocketAddress.of(socketPath));
        client.write(StandardCharsets.UTF_8.encode("hello"));
    }
}
```

The address is a pathname, so permissions on every parent directory in the pathname can affect connecting. On Linux, the client needs search/execute permission on each directory in the path and write permission on the socket pathname to connect. Socket file permission check details can vary across operating systems and filesystems; do not assume every Unix-like platform behaves identically to Linux.

## 2. Distinguish directory permissions from socket file permissions

These two permission layers control different operations:

| Location | Permission to consider | Meaning |
| --- | --- | --- |
| Each parent directory | `x` (search/traverse) | Allows traversing the directory to access a child pathname. |
| Directory containing the socket | `w` + `x` | Allows creating, deleting, or renaming entries in the directory. |
| Directory containing the socket | `r` | Allows listing entry names; not required if the client already knows the exact pathname. |
| Socket pathname on Linux | `w` | Required for a client to connect to the socket pathname. |
| Socket pathname | owner/group/mode/ACL | Determines which user or group is allowed access according to the OS/filesystem mechanism. |

A dangerous mistake is setting only the socket file's mode and ignoring the parent directory. If clients have write and execute permissions on the directory containing the socket, they can delete or replace the socket entry in the directory, even if the socket file itself has a restrictive mode. Permission to create or delete entries belongs to the parent directory.

For a service socket, usually only the service account needs directory write permission. Clients only need directory traverse permission and connect permission according to the operating system's policy.

## 3. Use a service account and group to separate users

A common model on Linux:

- The service runs as a dedicated user, such as `appsvc`.
- Clients allowed to connect belong to the `appclients` group.
- The runtime directory is owned by the service, with group `appclients`.
- The client group has directory traverse permission but no permission to write or delete entries.
- The socket file grants access to the owner and group.
- Users outside the group have no permission to traverse or connect.

Example creating the runtime directory:

```sh
sudo install -d -o appsvc -g appclients -m 2710 /run/myapp
```

Mode `2710` means:

- Digit `2`: enables the setgid bit on the directory. On Linux, new entries created in a setgid directory typically inherit the directory's group.
- Owner `appsvc`: `rwx`, can create the socket and manage entries.
- Group `appclients`: `--x`, can traverse a known pathname but cannot list or modify entries.
- Others: no permissions.

Clients in `appclients` need to know the path `/run/myapp/service.sock` in advance. If clients need to list directory contents, you can grant `r` to the group as well, but do not grant `w` if clients do not need to manage the socket path.

Setgid inheritance and permissions on socket pathnames are operating system/filesystem behaviors. This example describes a Linux configuration; verify the actual owner, group, ACL, and mode on your deployment platform.

## 4. Set socket permissions after binding with Java NIO

Java SE provides the POSIX file permission API on POSIX-supporting filesystems. You can set the socket mode after binding:

```java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.ServerSocketChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermissions;

static void runServerWithPermissions() throws IOException {
    Path socketPath = Path.of("/run/myapp/service.sock");
    boolean bound = false;

    try (ServerSocketChannel server =
             ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {
        server.bind(UnixDomainSocketAddress.of(socketPath));
        bound = true;

        Files.setPosixFilePermissions(
            socketPath,
            PosixFilePermissions.fromString("rw-rw----")
        );

        // server.accept() to serve clients.
    } finally {
        if (bound) {
            // Only delete the pathname owned by this process
            // inside the protected runtime directory.
            Files.deleteIfExists(socketPath);
        }
    }
}
```

Mode `rw-rw----` corresponds to `0660`: owner and group have read/write permissions, and other users have no permissions. On Linux, write permission on the socket pathname allows clients in the group to connect. The socket's group must be set appropriately; a setgid directory is a common way for the socket to inherit the directory's group.

This snippet illustrates a server handling the pathname lifecycle. In a real application, the `accept()` logic typically runs in a loop or executor; only clean up the socket path after the server channel has closed and when the process owns that directory/path.

There is a time window between `bind()` and `setPosixFilePermissions()`. Therefore, the parent directory must be created with secure permissions before the server binds. In the example above, the client group does not have directory write permission, so it cannot replace the socket pathname during that window; clients may simply be unable to connect until the socket mode has been set.

`Files.setPosixFilePermissions` only works on filesystems that support POSIX. On unsupported platforms, the method may throw `UnsupportedOperationException`; file operations can also fail with `IOException` or `SecurityException`. Do not assume mode `0660` has the same effect on every OS.

## 5. Do not grant directory write permission to the client group

Consider two configurations:

| Directory configuration | Owner | Group | Risk |
| --- | --- | --- | --- |
| `2710 appsvc:appclients` | `rwx` | `--x` | Clients can traverse a known pathname, cannot modify entries. |
| `2770 appsvc:appclients` | `rwx` | `rwx` | Client group can create, delete, or rename entries in the directory. |

If the client group has `w+x` on the directory, a compromised client can try to delete or replace the socket pathname, disrupting the service or redirecting other clients to a spoofed endpoint. The setgid bit only helps inherit the group; it does not restrict delete/rename operations.

Therefore, separate connect permission from directory management permission:

- Clients get directory traverse permission and connect permission per socket mode/ACL.
- Only the service account or a trusted administrative process gets directory write permission.
- Do not make the client group an owner with directory write permission just so clients can connect.

The sticky bit can restrict deleting another user's entries in certain shared directories, but it does not replace a dedicated runtime directory managed by the service.

## 6. A dedicated directory is safer than a pathname in a shared directory

Do not place sensitive sockets directly in a shared directory where any user can write, such as a temporary directory with broad permissions. The risks include:

- Another user can pre-create the pathname to make the server bind fail.
- Another user can replace or delete the socket entry if directory permissions allow.
- Symlinks or replaced pathnames can lead to unexpected behavior.
- The socket name is easily discoverable if the directory allows listing.

Create a dedicated runtime directory whose permissions are set before binding. On Linux, `/run` is typically suitable for a service's runtime socket if the subdirectory is created with the proper owner/group/mode. The `/run` directory is usually cleaned on reboot; a service manager can create the runtime directory with an appropriate owner/group policy.

When the server starts and the pathname already exists, `bind()` can fail. Do not blindly delete the old pathname: before cleaning up, verify that it is a stale socket belonging to the service, located in a protected directory, and not a file or symlink created by another process. Safe cleanup depends on directory ownership and service management procedures.

## 7. ACLs and group permissions must be inspected together

POSIX `rwx` mode is not always the entire access policy. Filesystems may support ACLs; an ACL entry can grant or restrict permissions for specific users/groups beyond a simple reading of the mode.

On Linux, you can inspect the effective permissions using system tools:

```sh
namei -l /run/myapp/service.sock
stat -c '%A %a %U:%G %n' /run/myapp /run/myapp/service.sock
getfacl /run/myapp /run/myapp/service.sock
```

These commands let you inspect each directory in the path, owner/group/mode, and ACLs. If the system uses containers, mount namespaces, or bind mounts, inspect permissions from the namespace in which the server and client actually run; permissions visible on the host may not represent the container's full view.

When a user's group membership changes, a running process may still retain the old group list. You must restart the session or service according to administrative procedures for the process to pick up the new group membership.

## 8. OS user separation does not replace application-layer authentication

Filesystem permissions answer the question "which user/group can open a connection to the socket path?". That is very useful for limiting the IPC access surface, but it does not automatically provide business roles for individual requests.

For example, if multiple users belong to the `appclients` group, they may all be allowed to connect. If the service needs different authorization per client, you must add an appropriate identification and authorization mechanism:

- Authenticate clients using credentials at the application protocol layer.
- Use the operating system's peer credential mechanism if supported by the platform and runtime, and verify the exact API/version being deployed.
- Bind permissions to the authenticated identity and check authorization for each operation.
- Restrict the group to only users who genuinely need access.

Do not treat a secret pathname or group permissions as a business-level user authentication mechanism. A user with connect permission can still send malformed requests or attempt unauthorized operations if the server does not check.

## 9. Notes on socket lifecycle and pathname cleanup

For pathname Unix-domain sockets, when the server closes the channel, the filesystem entry may remain depending on the platform. Applications typically need to manage the pathname on shutdown and handle stale sockets on startup.

Safe principles:

1. Use a dedicated directory where only the service account has write permission.
2. Only bind a fixed, configured pathname.
3. Do not delete an arbitrary file just because its name matches the expected socket.
4. Verify the file type, owner, and parent directory before cleaning up a stale socket.
5. Only delete the pathname after the server channel has been closed.
6. Keep directory permissions secure throughout the entire lifecycle, including during restarts.

If multiple service instances can run concurrently, design a lock/ownership mechanism or separate pathnames for each instance. Do not let two instances contend for the same pathname and do not let an old instance's cleanup delete a new instance's socket.

## 10. Sample permission matrix for service and client

Example of a Linux configuration with service user `appsvc` and client group `appclients`:

| Target | Owner | Group | Mode | Purpose |
| --- | --- | --- | --- | --- |
| `/run/myapp` | `appsvc` | `appclients` | `2710` | Service manages entries; clients only traverse. |
| `service.sock` | `appsvc` | `appclients` | `0660` | Service and client group can access the socket per Linux pathname permissions. |
| Users outside the group | — | — | No permissions | Cannot traverse the directory or connect via the path. |

This is a starting point, not a universal mode for every application. If clients need to list the directory, the group needs `r` permission; if they only need to connect using a known pathname, `x` permission may suffice. If stricter per-user restrictions are needed, consider ACLs or separate socket paths.

## 11. Common misconceptions to avoid

| Statement | True or false? | Explanation |
| --- | --- | --- |
| Setting only the socket file's mode is enough to protect the pathname. | **False** | Traverse and write permissions on the parent directory also determine access/entry replacement capabilities. |
| Clients need write permission on the directory containing the socket to connect. | **False** | On Linux, clients need directory traverse permission and write permission on the socket path; they do not need write permission on the parent directory. |
| The setgid bit prevents clients from deleting the socket. | **False** | Setgid supports group inheritance, not a mechanism to forbid deleting entries. |
| Java records automatically provide socket permissions. | **False** | Socket access permissions are controlled by the OS/filesystem. |
| `Files.setPosixFilePermissions` works on every filesystem. | **False** | It can only be used when the filesystem supports POSIX permissions. |
| Users in the same group allowed to connect have the same business permissions. | **False** | Groups are only an OS access control layer; the server still needs authorization for requests. |
| A dedicated directory that forbids client writes reduces the risk of pathname replacement. | **True** | Clients do not have permission to create/delete/rename entries in the directory. |

## 12. Deployment checklist

1. Do the target OS and filesystem support Unix-domain sockets and pathname sockets?
2. Does the server run under a dedicated service account without needing root?
3. Is the parent directory created before binding with the proper owner/group/mode?
4. Do clients have `x` permission on every parent directory?
5. Is the client group prevented from having `w` permission on the directory containing the socket?
6. Does the socket file have the right owner/group/mode or ACL after binding?
7. Is group inheritance on the setgid directory verified on the target OS?
8. Are ACLs and effective permissions inspected from the right user/container namespace?
9. Does startup handle stale pathnames safely without blind deletion?
10. Does shutdown close the channel before deleting the pathname?
11. Could multiple instances contend for the same socket path?
12. Does the service authenticate and authorize at the application layer if individual clients need to be identified?

**Key takeaway:** Protect both the socket file and its parent directory. A common Linux setup is a runtime directory owned by the service, setgid to inherit the client group, the group granted only traverse permission, and the socket file mode allowing the group to connect. Use standard Java NIO from Java 16 to bind/connect, verify POSIX permissions and ACLs on the deployment OS, and keep pathname management permissions with the service account. Filesystem permissions limit who can connect; the server must still authorize each request according to business requirements.

## Official documentation

- [JEP 380 — Unix-Domain Socket Channels](https://openjdk.org/jeps/380).
- [Java SE 26 API — `UnixDomainSocketAddress`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/UnixDomainSocketAddress.html).
- [Java SE 26 API — `StandardProtocolFamily.UNIX`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/StandardProtocolFamily.html).
- [Java SE 26 API — `ServerSocketChannel`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/ServerSocketChannel.html).
- [Java SE 26 API — `Files.setPosixFilePermissions`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html#setPosixFilePermissions(java.nio.file.Path,java.util.Set)).
- [Linux man-pages — `unix(7)`, pathname socket permissions](https://man7.org/linux/man-pages/man7/unix.7.html).
- [Linux man-pages — `path_resolution(7)`, directory search permissions](https://man7.org/linux/man-pages/man7/path_resolution.7.html).
