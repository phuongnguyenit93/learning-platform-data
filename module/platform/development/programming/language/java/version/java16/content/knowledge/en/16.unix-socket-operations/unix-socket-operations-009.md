# Sharing Sockets Over Volumes and Container Namespace Boundaries

## 1. The problem of sharing Unix-domain sockets between containers

Unix-domain sockets allow processes on the same host to communicate via a local address. In containerized environments, the server and client typically run in two separate containers, each with its own filesystem view and namespaces.

For example, an application has two services:

- `socket-server` opens a Unix-domain socket at `/run/app/orders.sock`.
- `socket-client` connects to that socket to send requests and receive responses.

If the two containers have independent filesystems, the path `/run/app/orders.sock` inside the client container does not automatically point to the socket created by the server. The common approach on Linux is to place the socket pathname in a directory shared via a named volume or bind mount so both containers see the same socket file.

Diagram:

~~~text
                    Docker host
        +--------------------------------------+
        |          Shared volume               |
        |          /run/app/                   |
        |          orders.sock                 |
        +------------------+-------------------+
                           |
              +------------+------------+
              |                         |
      +-------v--------+        +-------v--------+
      | socket-server  |        | socket-client  |
      | mount /run/app |        | mount /run/app |
      | bind()         |        | connect()      |
      +----------------+        +----------------+
~~~

The two processes do not need to share the entire filesystem or the entire network namespace. The core requirement for pathname sockets is that both can access the same socket entry through a filesystem mounted into each container, and access permissions allow connecting.

This lesson focuses on Unix-domain pathname sockets in Linux containers, Java NIO from Java 16 onward, and operational principles that remain applicable in modern Java.

Objectives:

- Distinguish mount namespaces from network namespaces when using Unix-domain sockets.
- Share a socket pathname via a Docker volume.
- Understand why you should mount the directory containing the socket.
- Create a Java server and client using a shared socket path.
- Handle UID/GID, directory permissions, and socket permissions.
- Manage socket lifecycle when containers restart.
- Avoid confusing volume sharing with secure authentication or authorization.

## 2. How do pathname sockets and abstract sockets differ?

On Linux, Unix-domain sockets can use an address bound to a filesystem pathname or an address belonging to the abstract namespace.

| Address type | Named by | Sharing mechanism between containers |
| --- | --- | --- |
| Pathname socket | A path such as `/run/app/orders.sock` | Share the filesystem entry via a volume or bind mount. |
| Abstract socket | An abstract name, not a file in the filesystem | Cannot be shared via volumes; the network namespace determines visibility. |

Java NIO uses `UnixDomainSocketAddress` with `Path`, so the examples in this lesson use pathname sockets:

~~~java
UnixDomainSocketAddress address =
    UnixDomainSocketAddress.of(Path.of("/run/app/orders.sock"));
~~~

This address must be resolved within the calling process's filesystem view. If the client container does not mount the directory containing the socket, the same `/run/app/orders.sock` string may not exist in that container.

Abstract sockets have no file pathname to mount. On Linux, abstract Unix-domain sockets are isolated by network namespace; bind-mounting a directory does not make an abstract name appear in another container. Therefore, when sharing sockets via volumes, use pathname sockets.

## 3. Mount namespaces determine whether a pathname is visible

Containers typically have their own mount namespace. This namespace provides an isolated view of mount points and filesystems. A directory present in the server container does not automatically appear in the client container.

When the same volume is mounted into two containers, both see the contents of that volume at their respective mount points.

~~~text
Host volume:      app-runtime

Container server: /run/app  ----+
                                +---- same volume
Container client: /run/app  ----+
~~~

For AF_UNIX pathnames on Linux:

- The socket is a filesystem object created at the pathname when the server binds.
- The mount namespace determines whether a process can see that pathname.
- Bind mounts or named volumes can expose the same filesystem entry to multiple containers.
- The network namespace is not the mechanism that makes a pathname socket appear in the filesystem view.

Also distinguish:

- Network namespaces isolate network resources such as interfaces, routes, ports, and the abstract Unix-domain socket namespace.
- Mount namespaces isolate the filesystem view, including pathname Unix-domain sockets.
- IPC namespaces primarily isolate System V IPC and POSIX message queues; they are not the mechanism for sharing pathname Unix-domain sockets.

Consequently, merely enabling `--network host` or sharing a network namespace does not replace mounting the socket directory. Conversely, a pathname socket shared via a volume can be used between containers with separate network namespaces, provided the filesystem entry and access permissions are appropriate.

## 4. Sharing a named volume with Docker Compose

A named volume is a convenient way for two services to share a runtime directory:

~~~yaml
services:
  socket-server:
    image: example/java-socket-server:1.0
    volumes:
      - uds-data:/run/app

  socket-client:
    image: example/java-socket-client:1.0
    volumes:
      - uds-data:/run/app

volumes:
  uds-data:
~~~

Both containers mount the same `uds-data` volume at `/run/app`. The server binds the socket at `/run/app/orders.sock`; the client connects to the same pathname in its filesystem view.

Several notes:

- Named volumes are managed by Docker and exist independently of a single container's lifecycle.
- Creating or deleting a container does not imply the volume is deleted.
- `docker compose down -v` can delete Compose-managed named volumes; do not use this flag if runtime data or other data in the volume must be preserved.
- Both services must mount the exact same volume. Two different volumes mounted at the same path do not share contents.
- A volume can be mounted at two different paths, though using the same mount path in both containers reduces confusion.
- `depends_on` only controls configured startup order; it does not guarantee the server has bound the socket and is ready to accept connections.

If using a host bind mount, both services must reference the same host directory:

~~~yaml
services:
  socket-server:
    image: example/java-socket-server:1.0
    volumes:
      - type: bind
        source: /srv/orders/runtime
        target: /run/app

  socket-client:
    image: example/java-socket-client:1.0
    volumes:
      - type: bind
        source: /srv/orders/runtime
        target: /run/app
~~~

Bind mounts are useful when the host or a process outside containers also needs to access the socket. Named volumes are usually easier to manage when the socket only serves internal communication between containers.

## 5. Why mount the directory containing the socket?

Share the parent directory, such as `/run/app`, rather than bind-mounting the individual file `/run/app/orders.sock`.

A socket pathname is a filesystem entry. When the server stops and recreates the socket, the old entry may be unlinked and a new socket object bound at the same pathname. If the client mounted only the old individual socket file, that mount may continue referencing the old object instead of the new entry appearing in the directory.

Sharing the parent directory lets the client look up the current pathname after the server recreates the socket:

~~~text
Recommended:

shared-volume/
    orders.sock       <- server can unlink and rebind this entry

Avoid mounting only the individual socket file:
    orders.sock       <- may keep referencing the old socket object
~~~

Operational rules:

1. Create or mount the runtime directory before the server starts.
2. The server binds the socket inside that directory.
3. The client connects using the pathname inside its mount point.
4. When the server stops, close the channel and clean up the socket pathname per the defined lifecycle.
5. When the server restarts, the client looks up the new entry in the shared directory.

Do not delete a socket pathname currently used by an active server. Unlinking an active entry can prevent new clients from finding the listener at that path, even though established connections may persist.

## 6. Java server creating a socket in the volume directory

Java 16 provides `UnixDomainSocketAddress` and the ability to open `ServerSocketChannel` with `StandardProtocolFamily.UNIX`.

Server example using `/run/app/orders.sock`:

~~~java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.file.Files;
import java.nio.file.Path;

public class OrderSocketServer {
    public static void main(String[] args) throws IOException {
        Path socketDirectory = Path.of("/run/app");
        Path socketPath = socketDirectory.resolve("orders.sock");

        Files.createDirectories(socketDirectory);

        boolean bound = false;

        try (ServerSocketChannel server =
                 ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {

            server.bind(UnixDomainSocketAddress.of(socketPath));
            bound = true;

            System.out.println("Listening on " + socketPath);

            try (SocketChannel client = server.accept()) {
                // Execute read/write protocol with client.
            }
        } finally {
            // Only delete the pathname successfully bound by this run.
            if (bound) {
                Files.deleteIfExists(socketPath);
            }
        }
    }
}
~~~

Explanation:

- `Files.createDirectories` ensures the mount point directory exists.
- `socketPath` is the pathname inside the shared volume.
- `ServerSocketChannel.open(StandardProtocolFamily.UNIX)` opens a server channel for Unix-domain sockets.
- `bind` creates the socket entry at the pathname.
- `accept` waits for a client to connect.
- When the server channel closes, the `finally` block deletes the pathname created by this run.

This example assumes a single server instance holds exclusive ownership of the pathname. If `bind` fails because the pathname already exists, `bound` remains `false` so the `finally` block does not delete an entry another server may be using.

If the server dies abruptly, the pathname may remain. Startup procedures need to handle stale sockets separately after confirming with certainty that no old listener remains. Do not blindly call `Files.deleteIfExists` on an active pathname.

## 7. Java client connecting over the same volume

The client uses the same pathname inside its container:

~~~java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.SocketChannel;
import java.nio.file.Path;

public class OrderSocketClient {
    public static void main(String[] args) throws IOException {
        Path socketPath = Path.of("/run/app/orders.sock");

        UnixDomainSocketAddress address =
            UnixDomainSocketAddress.of(socketPath);

        try (SocketChannel channel =
                 SocketChannel.open(StandardProtocolFamily.UNIX)) {
            channel.connect(address);

            System.out.println("Connected to " + socketPath);

            // Send request and receive response per application protocol.
        }
    }
}
~~~

The two programs do not need to run in the same container. Conditions for a successful connection:

- The server has bound the socket.
- The client sees the same socket entry through the shared volume.
- The path used by the client points to that entry.
- UID/GID and access permissions allow the client to connect.
- The runtime and operating system support Unix-domain sockets.

If the client starts before the server binds, `connect` may fail because the pathname does not exist yet or there is no listener. The client should retry with bounds and backoff, or wait for an application-provided readiness signal. Do not loop connect continuously without delay.

## 8. Directory permissions and socket permissions on Linux

Sharing a volume only makes the filesystem entry visible. It does not automatically grant permission to connect.

On Linux, consider at least:

- `x` permission on each parent directory so the process can traverse the pathname.
- The server needs write and search permissions on the directory to create the socket entry.
- The client needs directory access permission and appropriate permissions on the socket file.
- UID, GID, and supplementary groups of both processes.
- `umask` when the server creates the socket.
- Additional security policies such as SELinux or AppArmor.

Linux has specific rules for pathname socket permissions: connecting to a stream socket pathname requires write permission on the socket object; creating a socket also requires write and search permissions on its containing directory. Unix-domain socket permission details differ across operating systems, so verify on the deployment platform.

Example group-based permission design:

~~~text
/run/app
owner: socket-user
group: app-socket
directory mode: 2770

orders.sock
owner: socket-user
group: app-socket
socket mode: allows group app-socket to connect
~~~

The setgid bit on the directory helps new entries inherit the directory's group in POSIX environments supporting that behavior. The server's `umask` affects the initial socket mode. Real configurations must verify the mode after binding.

Avoid using `chmod 777` on the socket directory. Any process with write permission to the directory can delete or replace the socket entry, causing disruption or endpoint spoofing.

## 9. UID/GID, user namespaces, and volume permissions

Containers can run with different UIDs/GIDs. When using user namespaces or user-namespace remapping, UIDs/GIDs inside the container may map to different IDs on the host.

Thus, two containers both displaying user `app` do not necessarily share the same numeric UID/GID on the volume filesystem. Usernames are merely labels in `/etc/passwd`; the kernel checks numeric credentials and group membership.

Check:

1. Actual UID/GID of the server process inside its container.
2. Actual UID/GID of the client process.
3. Owner/group visible on the shared volume.
4. User namespace mapping if the runtime enables remapping.
5. Supplementary groups granted to the client process.
6. Directory and socket permissions after the server binds.

A Compose configuration can declare users and supplementary groups:

~~~yaml
services:
  socket-server:
    image: example/java-socket-server:1.0
    user: "10001:20000"
    volumes:
      - uds-data:/run/app

  socket-client:
    image: example/java-socket-client:1.0
    user: "10002:20000"
    group_add:
      - "20000"
    volumes:
      - uds-data:/run/app

volumes:
  uds-data:
~~~

This is an illustrative example. The volume must be initialized with an appropriate owner/group; merely setting `user` in Compose does not automatically fix permissions on an existing volume. With user namespace remapping, map the IDs inside the container against the mapped IDs on the host.

## 10. SELinux, AppArmor, and mount policies

Even when Unix permissions allow access, host security policies can block socket access.

With SELinux:

- Host bind mounts may need appropriate labels for containers.
- Docker supports relabel options such as `:z` and `:Z` in supported SELinux environments.
- `:z` is used for content shared across multiple containers.
- `:Z` applies a private label for a single container; do not use it arbitrarily on a directory shared among multiple containers because the label may prevent other containers from accessing it.

With AppArmor or other runtime policies, check audit logs and profiles if connections are denied even though the pathname and mode look correct.

Do not disable the entire host protection mechanism to work around socket errors. Adjust labels or policies to the smallest scope needed.

A read-only mount does not imply guaranteed connect permission across every runtime and filesystem. The server needs a writable mount to create the socket; the client needs permission to access the socket per OS rules and container policy. Test the actual mount configuration instead of inferring from the read-only flag alone.

## 11. Socket lifecycle and handling stale pathnames

A socket pathname has a lifecycle distinct from processes and containers:

- Server bind creates the filesystem entry.
- Clients connect through that entry.
- Closing `ServerSocketChannel` releases the listener.
- On Linux, the pathname can remain after the channel closes if the application does not unlink it.
- If the server dies abnormally, the old entry can remain in the shared volume.
- A new server may fail to bind while the old pathname still exists.

An operational procedure should include:

1. Use one server instance as owner of the pathname in each shared directory.
2. On normal shutdown, close the channel and then delete the pathname owned by the server.
3. On startup, if the pathname already exists, verify the old server is no longer running before cleaning up.
4. Do not delete the socket path just because a client's `connect` fails once.
5. Do not let multiple server instances bind the same pathname unless the protocol and design support a corresponding listener-sharing mechanism.
6. Use separate volumes per application or per instance to avoid name conflicts.

Do not treat the existence of a socket file as proof the server is alive. Likewise, do not treat the absence of a socket file as proof the server is not about to start. Readiness must be determined by an actual connection or appropriate health check.

## 12. Readiness, retries, and ordered startup

The server container may already be running without having created the socket yet. The client container can be started right after the server and still encounter connection errors.

`depends_on` in Compose orders startup, but it does not automatically confirm the server application has bound and is accepting connections. Choose one of these approaches:

- Client retries `connect` with backoff and a deadline.
- Server provides a health check verifying the listener is actually ready.
- An orchestrator starts the client only after verifying a successful connection.
- The application uses a dedicated readiness protocol if version or serving capability must be confirmed.

Retries must have a limit, increasing delays, and shutdown handling. Do not retry infinitely when the error is permission denied or a misconfigured path; such errors should be reported clearly so operators can fix the configuration.

## 13. Which namespaces need to be shared?

This table applies to Linux:

| Namespace/mechanism | Effect on pathname AF_UNIX | Effect on abstract AF_UNIX |
| --- | --- | --- |
| Mount namespace | Determines whether the filesystem pathname is visible. | Does not provide a mechanism to share abstract names. |
| Network namespace | Not the primary mechanism for sharing pathname sockets. | Isolates the abstract socket namespace. |
| IPC namespace | Does not isolate pathname AF_UNIX. | Not the mechanism for managing abstract sockets. |
| User namespace | Affects UID/GID and credentials, which can alter access permissions. | Credentials still affect access control; abstract names are not shared by volumes. |

For pathname sockets, volume sharing is the mechanism needed to provide the filesystem entry. You do not need to share the network namespace just so a client can connect to a pathname socket. If using abstract sockets, volumes do not help; processes must be in an appropriate network namespace to see the same abstract namespace.

Do not confuse `--ipc=host` with sharing pathname sockets. On Linux, AF_UNIX pathnames are governed by the mount namespace; abstract sockets are governed by the network namespace.

## 14. Security when sharing sockets between containers

A Unix-domain socket is often an entry point into server functionality. Any process that can connect and is accepted by the server can invoke the protocol the server exposes.

Principles:

- Mount the volume only into containers that genuinely need to connect.
- Use dedicated groups and minimal directory/socket permissions.
- Do not share runtime directories with untrusted containers.
- Authenticate and authorize requests at the application layer when functionality requires it.
- Cap message sizes, timeouts, and connection counts.
- Log connection errors and requests in a way that does not leak sensitive data.
- Avoid placing unrelated data in the same volume.
- Do not mount the Docker daemon socket into ordinary application containers.

In particular, `/var/run/docker.sock` typically allows clients to control the Docker daemon. A container with access to this socket can create privileged containers or access host resources depending on daemon configuration. Sharing the Docker socket is equivalent to granting massive administrative privileges; do not treat this as a harmless volume-sharing example.

Volume sharing is not a client authentication mechanism. It only makes the pathname visible and allows filesystem permissions to be applied. The server must still validate requests and caller permissions per the application's security model.

## 15. Inspecting and diagnosing when a client cannot connect

When a client cannot connect, check in order:

1. Has the server started and bound successfully?
2. Do the server and client mount the same named volume or same host directory?
3. Does the pathname in the client point to the right mount point?
4. Does the socket entry exist in both filesystem views?
5. Do execute permissions on parent directories allow traversal?
6. Are the UID/GID and groups of both processes compatible?
7. Is SELinux/AppArmor denying the operation?
8. Is the socket path stale or owned by another server instance?
9. Is the client application connecting too early before readiness?
10. Are both sides using the same pathname address type, without confusing abstract namespaces?

On Linux, useful diagnostic commands include:

~~~bash
# View socket pathname and its permissions.
ls -l /srv/orders/runtime
stat /srv/orders/runtime/orders.sock

# View mounts and filesystem view in each container.
findmnt /run/app
mount | grep /run/app

# View which process is listening on the socket (if tools are available).
ss -xl
~~~

Run commands inside the exact host or container being inspected. A pathname existing on the host does not prove the client container sees the same entry; check from inside each container.

If you need to confirm mounts point to the same volume, compare the runtime's mount configuration and inspect the socket file in both containers. Avoid deleting sockets or restarting multiple services simultaneously before collecting diagnostics, as those actions can erase the root-cause trail.

## 16. Common mistakes and fixes

1. **Creating the socket only inside the server container:** the client has a separate filesystem view and cannot see the path; share-mount the socket directory.
2. **Mounting two different volumes at the same path:** identical mount point names do not mean identical data; check the source volume.
3. **Mounting only the individual socket file:** server unlink/rebind can create a new entry while the client still sees the old object; mount the parent directory.
4. **Sharing the network namespace without mounting the directory:** the pathname socket still does not appear in the client's filesystem view.
5. **Using an abstract socket and expecting a volume to share it:** abstract names are not files; on Linux they belong to the network namespace.
6. **Confusing IPC namespace with AF_UNIX pathname:** `--ipc=host` does not mount pathname sockets into containers.
7. **UID/GID mismatch:** reconcile numeric IDs, groups, and user namespace mappings.
8. **Directory lacks traverse or file-creation permissions:** verify `x`, `w`, and socket mode on Linux.
9. **SELinux blocks the mount:** configure an appropriate sharing label; do not disable SELinux entirely.
10. **Server restart leaves a stale socket:** clean up the pathname only after confirming the old listener has stopped.
11. **Client runs before server readiness:** retry with backoff or use a real health check.
12. **Treating the Docker daemon socket like a normal application socket:** recognize the host administrative privileges that socket can grant.

## 17. Hands-on exercises

1. Create two Compose services that both mount the same named volume at `/run/app`.
2. Write a Java 16 server binding a `UnixDomainSocketAddress` at `/run/app/demo.sock`.
3. Write a client in a separate container connecting to the same pathname.
4. Replace the named volume with a host bind mount and compare filesystem views.
5. Try mounting the volume only into the server; observe the error when the client cannot see the pathname.
6. Create a dedicated directory for the socket and configure shared UID/GID via a group.
7. Restart the server normally and verify the old pathname is cleaned up and a new entry is created.
8. Simulate an abnormal server stop; design a procedure to verify and clean up stale sockets safely.
9. Compare pathname sockets and abstract sockets on Linux; explain why volumes only share the pathname type.
10. Use two separate network namespaces while mounting the same pathname socket directory; verify the client can connect when permissions match.
11. Experiment with changing directory and socket permissions; record the permission errors.
12. Explain why sharing `/var/run/docker.sock` carries far greater risk than sharing a socket for a scoped application.

## Key takeaway

To share a Unix-domain pathname socket between containers on Linux, place the socket in a directory mounted from the same named volume or bind mount into the communicating containers. Pathname sockets belong to the filesystem view, so the mount namespace determines visibility; abstract sockets belong to the network namespace and cannot be shared by volumes. Mount the parent directory so clients see the new socket entry when the server restarts. Check UID/GID, user namespace mappings, directory/socket permissions, and SELinux/AppArmor policies. Manage stale pathnames after confirming the old server has stopped, use bounded readiness/retries, and grant volumes only to containers needing connect permissions. Java NIO supports pathname Unix-domain sockets from Java 16 via `UnixDomainSocketAddress`, `ServerSocketChannel`, and `SocketChannel`; this is a stable API still applicable in modern Java.

**Official references:**

- [JEP 380 – Unix-Domain Socket Channels](https://openjdk.org/jeps/380)
- [Java API – UnixDomainSocketAddress](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/net/UnixDomainSocketAddress.html)
- [Java API – ServerSocketChannel](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/ServerSocketChannel.html)
- [Java API – SocketChannel](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/nio/channels/SocketChannel.html)
- [Linux man-pages – unix(7)](https://man7.org/linux/man-pages/man7/unix.7.html)
- [Linux man-pages – mount_namespaces(7)](https://man7.org/linux/man-pages/man7/mount_namespaces.7.html)
- [Linux man-pages – network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html)
- [systemd.exec – AF_UNIX namespace behavior](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html)
