# Choosing the Address with `-b` or `--bind-address` and Distinguishing IPv4 from IPv6 Loopback

## 1. Bind Address of Simple Web Server

Starting from **Java 18**, the JDK provides the **Simple Web Server** command-line tool via `jwebserver` to serve static resources during development, testing, and debugging. This feature continues to be supported on modern JDKs, including JDK 27.

When starting the server, in addition to the TCP port and served directory, you can choose **the network address the server listens on** using the option:

- `-b`: short form of `--bind-address`.
- `--bind-address`: long form, clearly describing its purpose.

Example:

```sh
jwebserver -b 127.0.0.1 -p 8080
```

Equivalent:

```sh
jwebserver --bind-address 127.0.0.1 --port 8080
```

Here, the server listens on the IPv4 loopback address and TCP port `8080`. The bind address determines **the local interface/address of the machine on which the server accepts connections**. It is distinct from the address a client types into the browser and distinct from the resource directory selected with `-d`.

According to the Java SE 27 documentation, the default for `jwebserver` is the **loopback** address, which can be `127.0.0.1` or `::1` depending on the environment. That restricts access to the machine running the server itself.

> **Scope:** Simple Web Server serves static files over HTTP/1.1, suitable for development, testing, and debugging. The tool does not provide HTTPS, HTTP/2, authentication, or dynamic web business logic processing; do not use it as a production server.

## 2. Distinguishing IPv4 and IPv6 Addresses

IPv4 and IPv6 are two versions of the IP addressing protocol. A machine can have addresses belonging to both families, depending on OS and network configuration.

| Characteristic | IPv4 | IPv6 |
| --- | --- | --- |
| Loopback address | `127.0.0.1` (most commonly used) | `::1` |
| Wildcard address | `0.0.0.0` | `::` |
| Example LAN address | `192.168.1.25` | `2001:db8::25` (example address from the documentation range) |
| URL format | `http://127.0.0.1:8080/` | `http://[::1]:8080/` |

**Loopback** is an address used by an application to connect back to the same machine it is running on. Connections to `127.0.0.1` or `::1` do not go to other machines on the LAN.

**Wildcard** is an address that does not designate a single specific interface. When used as a bind address, `0.0.0.0` represents all IPv4 interfaces; `::` is the unspecified address in IPv6, typically used to listen on IPv6 interfaces. Dual-stack behavior of IPv6 sockets can depend on the OS and configuration; **do not assume that binding `::` definitely accepts IPv4 connections too**. Test separately with IPv4 and IPv6 clients if both need to be supported.

### 2.1. IPv4 loopback: 127.0.0.1

To accept only IPv4 connections from the local machine:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public
```

Access via:

```text
http://127.0.0.1:8080/
```

Other machines cannot use the address `127.0.0.1` to reach the server on this machine, because a client's loopback points to the client machine itself.

### 2.2. IPv6 loopback: ::1

To accept only IPv6 connections from the local machine:

```sh
jwebserver -b ::1 -p 8080 -d ./public
```

IPv6 URLs must place the address inside **square brackets**:

```text
http://[::1]:8080/
```

Square brackets separate the IPv6 address—which contains multiple colons—from the colon used to delimit the port. Do not write `http://::1:8080/`.

### 2.3. Why does localhost sometimes cause confusion?

`localhost` is a hostname, typically resolved to an IPv4 loopback address, an IPv6 loopback address, or both. The result depends on the system's name resolution configuration and the address order chosen by the client.

For example, if the server binds only to `127.0.0.1`, but the client tries connecting to `::1`, the connection can fail. The reverse situation can also occur when the server binds only to IPv6 loopback.

When diagnosing, use a literal IP address in the same address family as the bind address:

```sh
# Test IPv4 loopback:
curl -4 -i http://127.0.0.1:8080/

# Test IPv6 loopback:
curl -6 -i "http://[::1]:8080/"
```

On Windows PowerShell 5.1, invoke `curl.exe` if `curl` is aliased to `Invoke-WebRequest`.

## 3. Selecting a Specific Address with -b or --bind-address

Relevant syntax:

```text
jwebserver [-b bind-address] [-p port] [-d directory]
jwebserver [--bind-address bind-address] [other options]
```

The value following `-b`/`--bind-address` is **the local address the server should bind to**. Literal IP addresses can be used to avoid confusion caused by name resolution.

| Command | Expected listening scope | Verification URL from the same machine |
| --- | --- | --- |
| `jwebserver -b 127.0.0.1 -p 8080` | IPv4 loopback | `http://127.0.0.1:8080/` |
| `jwebserver -b ::1 -p 8080` | IPv6 loopback | `http://[::1]:8080/` |
| `jwebserver -b 192.168.1.25 -p 8080` | Specific IPv4 assigned to the machine | `http://192.168.1.25:8080/` |
| `jwebserver -b 0.0.0.0 -p 8080` | All IPv4 interfaces | Use an appropriate IPv4 address of the machine |
| `jwebserver -b :: -p 8080` | IPv6 wildcard; dual-stack depends on the system | Test `curl -6` and if needed also `curl -4` |

### 3.1. Binding to a specific IPv4 address of the machine

Suppose the machine has the LAN IPv4 address `192.168.1.25`. If this address is actually assigned to an active interface, you can run:

```sh
jwebserver -b 192.168.1.25 -p 8080 -d ./public
```

Devices on the same network can access it using:

```text
http://192.168.1.25:8080/
```

The address `192.168.1.25` is just an example. Replace it with the real address of the machine running the server. If you bind to an address not assigned to the machine, the OS may reject the bind operation, for example reporting `Cannot assign requested address`.

Binding to a specific interface address limits the server to that interface, which is preferable to opening all interfaces when you know the exact network needed. However, a firewall may still block incoming connections.

### 3.2. Binding to all IPv4 interfaces

```sh
jwebserver -b 0.0.0.0 -p 8080 -d ./public
```

`0.0.0.0` is the IPv4 wildcard address. It instructs the OS to listen on all eligible IPv4 interfaces, which may include loopback, Ethernet, Wi-Fi, and virtual interfaces.

Remote clients must use **the real IPv4 address of the machine running the server**, not `0.0.0.0` as the target URL. Because the access scope is broader, check your document root and firewall before running.

### 3.3. IPv6 wildcard bind

```sh
jwebserver -b :: -p 8080 -d ./public
```

`::` is the IPv6 unspecified/wildcard address. It is not the same as `::1`: the former is for wildcard binding, while the latter is loopback.

Some operating systems may configure an IPv6 wildcard socket in dual-stack mode and accept IPv4-mapped connections as well; other systems or configurations may accept IPv6 only. This behavior should not be inferred from the command line alone. If support for both families is required, test them separately:

```sh
curl -4 -i http://127.0.0.1:8080/
curl -6 -i "http://[::1]:8080/"
```

If one address family fails to connect, inspect the actual listener and consider running the server with an explicit bind address suited to each case.

## 4. Determining IP Addresses Available on the Machine

Before binding to a specific address, verify that the address is actually assigned to the machine.

### 4.1. Windows PowerShell

```powershell
# List IPv4 addresses:
Get-NetIPAddress -AddressFamily IPv4 |
  Format-Table IPAddress, InterfaceAlias, PrefixLength

# List IPv6 addresses:
Get-NetIPAddress -AddressFamily IPv6 |
  Format-Table IPAddress, InterfaceAlias, PrefixLength
```

You can use `ipconfig` for a quick view of interface configurations:

```powershell
ipconfig
```

Be careful to choose the address of the desired interface, such as Wi-Fi or Ethernet. Do not pick a loopback address if the goal is for another device to connect over the LAN.

### 4.2. Linux

```sh
ip -br address
```

The command displays interfaces and their assigned addresses. To view more details:

```sh
ip address show
```

### 4.3. macOS

```sh
ifconfig
```

Find the active interface and its IPv4/IPv6 addresses. Interface names vary across machines; do not assume every machine uses the same name.

### 4.4. Distinguishing local, loopback, and client addresses

| Address type | Example | Used for |
| --- | --- | --- |
| IPv4 loopback | `127.0.0.1` | Clients on the same machine connecting to a server bound to IPv4 loopback. |
| IPv6 loopback | `::1` | Clients on the same machine connecting to a server bound to IPv6 loopback. |
| LAN IPv4 address | `192.168.1.25` | Another device on the LAN connecting to that IPv4 interface, if firewall/network allows. |
| IPv4 wildcard | `0.0.0.0` | Bind address to listen on IPv4 interfaces; not used as the host in a URL. |
| IPv6 wildcard | `::` | IPv6 unspecified bind address; not used as the target host in a URL. |

## 5. Practice: Testing IPv4 and IPv6 Loopback

### 5.1. Prepare a static directory

Create the structure:

```text
demo/
└── public/
    └── index.html
```

File `demo/public/index.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Test Bind Address</title>
</head>
<body>
  <h1>jwebserver is serving a static page</h1>
  <p>Check the IPv4 and IPv6 addresses according to the server configuration.</p>
</body>
</html>
```

### 5.2. Run with IPv4 loopback

Stand in the `demo` directory:

```sh
jwebserver -b 127.0.0.1 -p 8080 -d ./public -o info
```

In a second terminal:

```sh
curl -4 -i http://127.0.0.1:8080/
```

Expect `200 OK` along with the HTML content. Test IPv6:

```sh
curl -6 -i "http://[::1]:8080/"
```

If the server binds only IPv4, the IPv6 request cannot connect. This is an address-family difference, not an HTML content error.

Stop the server with Ctrl+C before switching configurations.

### 5.3. Run with IPv6 loopback

```sh
jwebserver -b ::1 -p 8080 -d ./public -o info
```

Verify:

```sh
curl -6 -i "http://[::1]:8080/"
```

Then try:

```sh
curl -4 -i http://127.0.0.1:8080/
```

With a configuration bound only to IPv6 loopback, do not assume IPv4 requests will work. Use a URL matching the server's address family.

### 5.4. Comparing results

| Server configuration | IPv4 loopback test | IPv6 loopback test |
| --- | --- | --- |
| `-b 127.0.0.1` | Expected to connect successfully | Not expected to connect unless a separate IPv6 listener exists |
| `-b ::1` | Not expected to connect unless a separate IPv4 listener exists | Expected to connect successfully |
| `-b 0.0.0.0` | Expected to listen on IPv4 loopback and IPv4 interfaces | Do not assume an IPv6 listener exists |
| `-b ::` | Depends on OS/socket dual-stack mode | Expected to listen on IPv6 per wildcard configuration |

The table illustrates expected bind behavior; actual results must be verified on your operating system and network configuration.

## 6. Verifying the Listening Address and Port

After starting the server, you can check the LISTEN socket on port `8080`.

### Windows PowerShell

```powershell
Get-NetTCPConnection -State Listen -LocalPort 8080 |
  Select-Object LocalAddress, LocalPort, OwningProcess
```

`LocalAddress` indicates the local address. For example, `127.0.0.1` indicates an IPv4 loopback listener; `::1` indicates an IPv6 loopback listener; wildcards may appear as `0.0.0.0` or `::`.

### Linux

```sh
ss -ltnp 'sport = :8080'
```

Observe the Local Address:Port column. The `-l` option filters for listening sockets, `-t` selects TCP, `-n` keeps addresses/ports numeric, and `-p` displays the process if permissions allow.

### macOS

```sh
lsof -nP -iTCP:8080 -sTCP:LISTEN
```

The command shows the process and the listening TCP address/port. If process information is hidden due to permissions, use an account with appropriate viewing privileges.

Checking the listener helps distinguish two situations: the server failed to bind the desired address, or the server bound properly but the client is using the wrong address family/URL.

## 7. Common Errors When Selecting a Bind Address

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `Cannot assign requested address` | The bind address is not assigned to the machine or the corresponding interface is no longer active. | Check addresses using `ipconfig`, `ip address`, or `ifconfig`; pick an existing local address. |
| `Address already in use` | Another process is already listening on the address/port. | Check listeners with `Get-NetTCPConnection`, `ss`, or `lsof`; pick another port or stop the right process that you manage. |
| Server binds IPv4 but accessing `localhost` fails | Client may try IPv6 `::1` while server only binds IPv4. | Use `127.0.0.1` or configure a separate IPv6 bind. |
| Server binds IPv6 but IPv4 access fails | IPv6 listener does not necessarily accept IPv4; dual-stack depends on the OS. | Use `[::1]` or configure/check a separate IPv4 listener. |
| Cannot access from another machine | Server only binds loopback, firewall blocks it, or wrong server address used. | Bind to an appropriate LAN address; check firewall and use the server machine's IP. |
| IPv6 URL fails to parse | Missing square brackets around the IPv6 address. | Use the format `http://[::1]:8080/`. |
| Server runs but returns `404` | Wrong document root or resource path. | Check `-d`, working directory, and URL. This is not a bind error. |

### 7.1. Binding to an address not belonging to the machine

For example, the machine only has `192.168.1.25`, yet you run:

```sh
jwebserver -b 192.168.1.99 -p 8080
```

If `192.168.1.99` is not assigned to the machine, the bind operation may fail. You cannot use `-b` to make the server claim an arbitrary IP address on the network; a specific address must belong to a local interface or be a valid wildcard address.

### 7.2. Wildcard binding broadens access scope

Example:

```sh
jwebserver -b 0.0.0.0 -p 8080 -d ./public
```

This command not only accepts IPv4 loopback connections, it can also accept connections to the machine's other IPv4 addresses. If the machine has Wi-Fi, Ethernet, or VPN interfaces, understand that eligible interfaces may fall within the listening scope.

Do not use wildcard binding just to "fix a localhost error" without identifying the root cause. For local testing, loopback is narrower and easier to control.

## 8. Security Notes When Exposing the Server to a Network

When binding to a LAN or wildcard address, others can access resources under the document root if routing and firewalls permit. Before doing so:

- Choose a directory containing only the files to share; do not serve the project root if it contains configs, keys, personal data, or backups.
- Prefer binding to a specific interface address rather than wildcard when only one network is needed.
- Check firewalls and restrict network access.
- Stop the server immediately after finishing testing.
- Do not transmit sensitive data over unencrypted HTTP.

Simple Web Server has no user authentication mechanism or HTTPS. Therefore, binding to the network should only be used in a trusted test environment and for the necessary duration.

## 9. Self-Check Exercises

1. Run `jwebserver -b 127.0.0.1 -p 8080`. Use `curl -4` to test IPv4 loopback and explain why loopback cannot be accessed from another machine.
2. Run again with `jwebserver -b ::1 -p 8080`. Use the URL `http://[::1]:8080/` and `curl -6` to test.
3. Explain the differences between `127.0.0.1`, `::1`, `0.0.0.0`, and `::`.
4. List the machine's IP addresses using an OS tool, pick a real LAN address, and test binding to it.
5. Bind to a non-existent address and observe the error; explain why an arbitrary IP address cannot be used as a local address.
6. Run `jwebserver -b ::`, test IPv4 and IPv6 connections separately. Record the results on your OS and explain why you cannot assume all platforms share the same dual-stack behavior.
7. Inspect the LISTEN socket and match the local address/port with the arguments passed.

**Completion criteria:** you can select a bind address using `-b`/`--bind-address`, distinguish IPv4/IPv6 loopback and wildcard addresses, write valid bracketed IPv6 URLs, verify available local addresses, and check actual listeners before exposing the server to a network.

## 10. References

- [Oracle Java SE 27 — The jwebserver Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jwebserver.html): `-b`/`--bind-address` option, default loopback, and wildcard bind examples.
- [Oracle Java SE 27 — Module jdk.httpserver](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/module-summary.html): module providing Simple Web Server in the JDK.
- [Java SE 27 API — InetAddress](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetAddress.html): concepts of IP addresses, loopback, and wildcard addresses.
- [OpenJDK JEP 408 — Simple Web Server](https://openjdk.org/jeps/408): origin of the feature introduced in Java 18.
