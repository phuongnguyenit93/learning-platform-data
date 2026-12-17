# Inspecting Networks, Endpoints, and Connectivity Configuration with Docker Tools

Two containers are running normally, `docker ps` reports both as `Up`, yet the application in container `web` cannot connect to `api:8080`. One engineer sees `api` has IP `172.20.0.5` in `docker inspect` and concludes DNS is broken; another sees Docker published port `8080` and concludes the host firewall must be blocking it. **Both assessments skip identifying which network each container is attached to, which names resolve on that network, and whether the service is actually listening on the target address/port.**

This lesson belongs to the **Docker and Containers** chapter of the **NETWORK_TROUBLESHOOTING** service. It focuses on **reading** Docker Engine information to isolate connectivity failures before changing configuration: distinguishing networks from endpoints; checking drivers, scopes, IPAM, gateways, aliases, internal DNS, published ports, routes, and sockets; and using logs, packet captures, and scoped probes to find the root cause rather than deleting/recreating networks or opening ports by guesswork.

> **Scope:** The names `web`, `api`, `app-net`, `project_default`, address range `172.20.0.0/16`, and ports in this lesson are simulated. `192.0.2.10`, `198.51.100.20`, and `2001:db8::/32` are documentation address ranges. Actual outputs depend on Docker Engine/version, Linux vs. Docker Desktop, rootless/rootful, Compose/Swarm, drivers, and host firewall. Inspect only authorized systems; `docker inspect` output can contain environment variables, internal IPs, mount paths, and sensitive data. Do not share full inspect output without redacting protected fields.

## 1. Learning Objectives and Mental Model

After finishing, you will be able to:

1. Identify a Docker **network object**, a **container's endpoint on a network**, the Docker network driver, and the role of IPAM/subnet/gateway.
2. Use `docker network ls`, `docker network inspect`, `docker container inspect`, `docker ps`, and `docker port` to determine accurately which container is attached to which network and which addresses/ports are involved.
3. Distinguish **container listening port**, **EXPOSE in an image**, **published host port**, **service DNS name/alias**, and the path to the actual service.
4. Interpret `NetworkSettings.Networks` fields including `NetworkID`, `EndpointID`, `IPAddress`, `IPPrefixLen`, `Gateway`, `GlobalIPv6Address`, and `Aliases` accurately.
5. Recognize differences across **default bridge, user-defined bridge, host, none, overlay, macvlan/ipvlan**, Compose, Docker Desktop, and rootless.
6. Trace container→container, host→container, and external→published-port paths, verifying DNS, routes, listening sockets, and TCP/TLS/HTTP.
7. Explain why a normal `inspect` output **does not prove application connectivity succeeds**, and produce an incident report containing facts, hypotheses, probes, and results.

### Distinguish Five Objects from the Start

| Object | Example | Nature |
| --- | --- | --- |
| **Docker network** | `app-net` | Network object managed by Docker: driver, scope, IPAM, options, endpoint memberships |
| **Docker container** | `api` | Container runtime object, which may attach to **multiple networks** |
| **Network endpoint** | `api`'s endpoint in `app-net` | Binds **one container** to **one Docker network**; holds EndpointID, IP/MAC/aliases |
| **Socket/listener** | `0.0.0.0:8080` inside `api`'s namespace | Process actually accepting TCP/UDP; `docker inspect` **does not prove a listener exists** |
| **Published port** | `127.0.0.1:18080 → container:8080` | How Docker allows host/external access via publishing; **not the same as the container port** |

~~~mermaid
flowchart LR
    H["Host / client outside Docker"] --> PUB["Host publish\n127.0.0.1:18080"]
    PUB --> W["Container web\nnetwork endpoint app-net"]
    W --> NET["Docker network app-net\nbridge/IPAM/DNS"]
    NET --> A["Container api\n172.20.0.5:8080"]
    A --> L["API Listener\nTCP 0.0.0.0:8080"]
    NET -. "name/alias api" .-> W
~~~

This diagram shows a hypothetical architecture. A container may use host networking, overlay/Swarm, or a proxy instead of a bridge path; in those cases, the legs change. Before inspecting firewalls or DNS, **pin down the actual connectivity model running on that specific Docker host**.

## 2. Preflight: Make Sure You Are Querying the Right Docker Daemon

Docker CLI is a **client**; `docker network ls/inspect` commands reflect **the Docker daemon the CLI currently connects to**. On a laptop with Docker Desktop, machines with multiple/rootless daemons, SSH Docker contexts, or staging/production, a command can succeed while reading **the wrong environment**.

~~~bash
# Check which Docker context the CLI selects:
docker context show

# Read Docker client/server versions:
docker version

# Basic daemon name and info; may contain sensitive details:
docker info --format 'Name={{.Name}} ServerVersion={{.ServerVersion}}'

# Read-only list of running containers on the current daemon:
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}'
~~~

**Record:** host/daemon name, context, Engine version, rootless vs. Docker Desktop if applicable, timestamp, and operator. `docker info`/`docker inspect` must not be shared verbatim if they contain secrets/sensitive labels. `DOCKER_HOST`, `DOCKER_CONTEXT`, or `--context` flags can change the target daemon; **never assume results come from the machine where your terminal is open**.

### Limitations of This Step

- `docker ps` by default shows only running containers. Use `docker ps -a` when looking for exited, restarted, or recreated containers; check the exact incident timestamp.
- The `PORTS` column of `docker ps` is a summary; it **does not confirm the process inside the container is listening or the app is ready**.
- `docker version` shows client/server versions and reachability; it **does not** prove bridge forwarding, DNS, or TCP works.
- `docker inspect` captures a **point-in-time snapshot of the object**, which can change on container restart, network reconnect, or Compose recreate.
- Docker CLI may lack socket permissions. Adding a user to the `docker` group usually grants extensive host control; **do not change security permissions just to read inspect** without approval.

## 3. Listing Docker Networks and Reading Driver/Scope

Start from the network objects known to the daemon:

~~~bash
docker network ls
docker network ls --filter driver=bridge
docker network ls --filter driver=overlay
docker network ls --format 'table {{.ID}}\t{{.Name}}\t{{.Driver}}\t{{.Scope}}'
~~~

Illustrative example:

~~~text
NETWORK ID     NAME             DRIVER    SCOPE
a11111111111   bridge           bridge    local
b22222222222   host             host      local
c33333333333   none             null      local
d44444444444   project_default  bridge    local
e55555555555   shared-backend   bridge    local
~~~

| Column | Meaning | Watch out for |
| --- | --- | --- |
| `NETWORK ID` | ID of the network object on the daemon | Not an IP subnet or TCP connection ID |
| `NAME` | Network name on the Docker daemon | Matching names on **different daemons** do not mean the same network |
| `DRIVER` | Driver implementing the network (`bridge`, `host`, `null`, `overlay`, etc.) | Driver does not prove endpoints are automatically reachable |
| `SCOPE` | Object scope per Docker, usually `local` or `swarm` | `local` does not mean "loopback-only"; `swarm` does not mean every node sees every local endpoint |

**A network object differs from a container endpoint.** `docker network ls` shows that `app-net` exists, **not** that `web` and `api` are both attached to it. To verify membership, use both `network inspect` and `container inspect` in both directions.

### Notes on Default Docker Names

`bridge` is the traditional rootful Linux Docker Engine default bridge network; it lacks all the DNS/alias capabilities of a user-defined bridge. `host` and `none` are special network modes; do not expect them to have bridge IPAM/gateway and endpoint IPs like a user-defined bridge. A network named `project_default` was likely created by Docker Compose, yet verifying the project/service requires reading **labels/metadata**, not guessing from the name.

## 4. docker network inspect: Which Fields to Read?

~~~bash
# Full inspect (can be long and contain sensitive IPs/names):
docker network inspect app-net

# Select fields using Docker Go templates to reduce unnecessary metadata exposure:
docker network inspect --format '{{.Name}} {{.Id}} {{.Driver}} {{.Scope}}' app-net
docker network inspect --format '{{json .IPAM.Config}}' app-net
docker network inspect --format '{{json .Options}}' app-net
docker network inspect --format '{{json .Containers}}' app-net
~~~

The `{{...}}` strings are **Docker CLI Go templates**; `json` is a useful formatting function to print objects. Single quotes in examples fit POSIX shells/PowerShell; quoting syntax may differ in Windows `cmd.exe`. If a template errors due to a missing field or a different object/driver, inspect the actual structure of that object first.

Intentionally **abbreviated** JSON example, not an invariant fixed schema:

~~~json
{
  "Name": "app-net",
  "Id": "d444444444440000",
  "Created": "2026-12-01T08:00:00Z",
  "Scope": "local",
  "Driver": "bridge",
  "EnableIPv6": false,
  "Internal": false,
  "Attachable": false,
  "IPAM": {
    "Driver": "default",
    "Config": [
      {
        "Subnet": "172.20.0.0/16",
        "Gateway": "172.20.0.1"
      }
    ]
  },
  "Containers": {
    "aabbcc112233": {
      "Name": "api",
      "EndpointID": "endpoint-api-illustrative",
      "MacAddress": "02:42:ac:14:00:05",
      "IPv4Address": "172.20.0.5/16",
      "IPv6Address": ""
    }
  },
  "Options": {
    "com.docker.network.bridge.name": "br-example"
  }
}
~~~

**This is a simulated snippet:** ID/EndpointID/Options have been substituted for illustration; real output contains Docker-formatted IDs and driver-dependent fields. Do not rely on JSON key ordering.

| Network inspect field | Operational meaning | Must NOT be inferred |
| --- | --- | --- |
| **`Name` / `Id`** | Network object name and ID on the daemon | Same name on two daemons means shared L2 |
| **`Driver`** | Network implementation type | Permission to reach every other network |
| **`Scope`** | Docker object's local/swarm scope | Healthy routing/overlay between hosts |
| **`IPAM.Driver`** | Address allocation mechanism per driver/IPAM | Physical network DHCP is necessarily used |
| **`IPAM.Config[].Subnet`** | Prefix range assigned by IPAM to the network | Every address in the subnet is assigned or reachable |
| **`IPAM.Config[].Gateway`** | Configured gateway for the IPAM subnet | Gateway responds on the wire or has valid egress NAT |
| **`EnableIPv6`** | Network IPv6 support flag per config/driver | Container has usable IPv6 or end-to-end v6 route |
| **`Internal`** | Marks network internal per Docker driver semantics | All egress is blocked identically across all plugins |
| **`Attachable`** | Whether network allows manual attachment, especially some overlays | Current container is already attached |
| **`Containers`** | Map of endpoints reported on the network by this daemon (driver/node-dependent) | Global list of all tasks across all Swarm nodes |
| **`Options`** | Driver settings, such as custom bridge name | Host OS bridge is literally named after Docker network name |

### Multiple IPAM Configs and Limitations

`IPAM.Config` can have multiple entries (for example IPv4 + IPv6). A network lacking `Gateway` in inspect is not necessarily broken: special drivers/modes may not use a bridge-style gateway. With overlay, macvlan, or external plugin configs, IP assignment and packet paths must be interpreted according to the **actual driver**.

If two networks have overlapping ranges, do not jump to blaming Linux routes: check which networks the container attached to, routing tables/policy rules inside the exact namespace, and **which network is selected for the destination**. Docker may prevent certain subnet conflicts at creation time, yet overlaps with VPNs/remote networks outside Docker can still happen.

## 5. docker container inspect: Reading NetworkSettings.Networks and Endpoints

A container can join **multiple Docker networks simultaneously**, and **each network attachment has its own IP, gateway, endpoint ID, and aliases**. Do not rely on the top-level `NetworkSettings.IPAddress` as a single source of truth, especially on user-defined networks.

~~~bash
# Select only needed fields instead of printing container environment variables:
docker container inspect --format '{{.Name}}' api
docker container inspect --format '{{.HostConfig.NetworkMode}}' api
docker container inspect --format '{{json .NetworkSettings.Networks}}' api

# Read network IDs/endpoint details across multiple attachments:
docker container inspect --format '{{range $n, $v := .NetworkSettings.Networks}}{{printf "%s: network=%s endpoint=%s ipv4=%s/%d gateway=%s\n" $n $v.NetworkID $v.EndpointID $v.IPAddress $v.IPPrefixLen $v.Gateway}}{{end}}' api
~~~

Go template `range` iterates over a map, so **fixed ordering of networks is not guaranteed**. Fields may be empty on `host`/`none`, overlay, rootless Docker, or depending on Engine version. To inspect JSON keys reliably, use `{{json .NetworkSettings.Networks}}` and verify the exact present keys.

Example for container `api`:

~~~json
{
  "app-net": {
    "IPAMConfig": null,
    "Links": null,
    "Aliases": ["api", "backend"],
    "NetworkID": "d444444444440000",
    "EndpointID": "endpoint-api-illustrative",
    "Gateway": "172.20.0.1",
    "IPAddress": "172.20.0.5",
    "IPPrefixLen": 16,
    "IPv6Gateway": "",
    "GlobalIPv6Address": "",
    "GlobalIPv6PrefixLen": 0,
    "MacAddress": "02:42:ac:14:00:05"
  },
  "metrics-net": {
    "IPAMConfig": null,
    "Aliases": ["api-metrics"],
    "NetworkID": "f666666666660000",
    "EndpointID": "endpoint-metrics-illustrative",
    "Gateway": "172.21.0.1",
    "IPAddress": "172.21.0.9",
    "IPPrefixLen": 16,
    "IPv6Gateway": "",
    "GlobalIPv6Address": "",
    "GlobalIPv6PrefixLen": 0,
    "MacAddress": "02:42:ac:15:00:09"
  }
}
~~~

This structure is **illustrative**. Fields such as `DNSNames`, `DriverOpts`, or others may appear on newer Engine versions; do not require every Docker release to share the exact same key set.

| Network attachment field | Proper interpretation | Common trap |
| --- | --- | --- |
| **Key `app-net`** | Network the container joins | Network name is not a DNS FQDN |
| **`NetworkID`** | ID of the Docker **network object** | Not EndpointID and not a socket connection ID |
| **`EndpointID`** | Attachment/endpoint ID on that network | Not a TCP 5-tuple and not immutable after reconnect |
| **`IPAddress` / `IPPrefixLen`** | Assigned IPv4 and prefix length | Does not guarantee listener/route/DNS works |
| **`Gateway`** | Attachment gateway as reported by Docker | Not automatically the default gateway chosen for every destination |
| **`IPv6Gateway` / `GlobalIPv6Address`** | IPv6 settings per version/mode | Empty does not prove the Docker host lacks IPv6 on all networks |
| **`MacAddress`** | Endpoint MAC per driver semantics | Not the host physical NIC MAC or external server MAC |
| **`Aliases` / `DNSNames`** | Discovery names reported for attachment on suitable networks | Does not guarantee names resolve on **other networks** |
| **`IPAMConfig`** | Static address/IPAM link request if set | `null` does not prove IP assignment failed |
| **`Links`** | Metadata for legacy links if present | Do not use legacy links by default for modern service discovery |

### Cross-Check in Both Directions

To verify `web` and `api` share `app-net`:

~~~bash
# From each container's perspective:
docker container inspect --format '{{json .NetworkSettings.Networks}}' web
docker container inspect --format '{{json .NetworkSettings.Networks}}' api

# From the network's perspective:
docker network inspect --format '{{json .Containers}}' app-net
~~~

**What you want to see:** both have an `app-net` entry with matching `NetworkID` corresponding to the identified network on **the same daemon**. If `web` attaches only to `frontend-net` while `api` attaches only to `backend-net`, trying to resolve `api` via `frontend-net` DNS is normally against the design (unless a proxy/gateway/other service discovery bridges them).

### Distinguish Network, Endpoint, and Sandbox

On Linux Docker Engine, a container has a network namespace/sandbox matching its mode and endpoints. **One container attached to two networks does not mean the two networks are bridged together so every other container can communicate across them.** A multi-homed container can reach services on each network per its routes/policies, yet Docker network isolation/host firewall and service bindings still govern traffic. A container does not automatically act as a forwarding router between networks merely because it holds two IPs.

**`EndpointID` is not a request ID.** If an application reports `ECONNREFUSED`, `EndpointID` only identifies the attachment; it does not show which port the server listens on, whether TCP SYN went to the right place, or how a firewall rejected it.

## 6. Addresses and Routes Seen from the Container Differ from the Host

With typical bridge networking, a container has **its own network namespace** and its own IP on an interface like `eth0`, while the host holds the veth peer, Linux bridge, and designed routing/NAT. Therefore:

- `ip addr` on the **host** does not directly show every container address as if it lived on a host interface.
- `docker container inspect` displays the IP Docker reports for an attachment, yet does not prove **the process uses that source IP for a given destination**.
- `docker exec` runs commands **inside the container namespace**, letting you check actual `ip address/route/neigh`.
- Interface names inside the container are usually `eth0`, `eth1`..., and **do not** match host `veth...` names; a container can have multiple endpoints/links.

### Conditional Observation Commands

~~~bash
# Check network attachments via Docker Engine metadata:
docker container inspect --format '{{json .NetworkSettings.Networks}}' api

# Only when container is running, you have permission, and image includes iproute2:
docker exec api ip -br address show
docker exec api ip route show
docker exec api ip route get 198.51.100.20
docker exec api ip neigh show

# IPv6 if network/host supports it and container has tools:
docker exec api ip -6 address show
docker exec api ip -6 route show
~~~

**`docker exec` requires a running container**, existing binaries inside the image, and daemon/user authorization. Distroless/minimal images may **lack `sh`, `ip`, `ping`, or `curl`**: an `executable file not found` error **is not a network error**. Do not install packages or modify production images just to run probes without a formal procedure; consider app telemetry or an authorized dedicated debug container.

### Gateway IP Alone Cannot Confirm Egress

Suppose `api` has gateway `172.20.0.1` on `app-net` and gateway `172.21.0.1` on `metrics-net`. When calling `198.51.100.20`, the kernel picks **one route/source IP**; you cannot look at two `Gateway` lines in `inspect` and guess the default route. Use `ip route get` **inside the exact container namespace**, plus sockets/captures, to verify.

If the host runs a VPN overlapping Docker subnet `172.20.0.0/16`, routes from containers/host to VPN targets can be disrupted by prefix overlap. Compare **host routing, container routing, Docker IPAM, NAT, and VPN policy**; never change the entire Docker address pool without evidence and a plan covering every affected container.

### Static or Dynamic Addresses?

Docker can assign IPv4 addresses dynamically from IPAM or statically per network config. Even if `api=172.20.0.5` today, **a container's IP can change on recreate/reconnect**. Use **service/container/alias names on the same user-defined network** when supported by the architecture instead of hardcoding ephemeral IPs; if fixed IPs are mandatory, document ownership, IPAM, allocation rules, and lifecycle behavior.

## 7. Expose, Publish, and Listener: Three Things Commonly Confused

A container image can declare `EXPOSE 8080` (via Dockerfile/metadata), yet **EXPOSE does not open a port on the host and does not prove a process is listening**. `-p`/`--publish` creates a mapping from the host side to the container port when supported by the network config/engine.

~~~bash
# The PORTS column is only a summary:
docker ps --format 'table {{.Names}}\t{{.Ports}}'

# Published mappings for a specific container:
docker port api

# Different config/state fields; no need to print full inspect:
docker container inspect --format '{{json .Config.ExposedPorts}}' api
docker container inspect --format '{{json .HostConfig.PortBindings}}' api
docker container inspect --format '{{json .NetworkSettings.Ports}}' api
~~~

Example corresponding to publishing `127.0.0.1:18080:8080/tcp`:

~~~text
Config.ExposedPorts:
  {"8080/tcp":{}}

HostConfig.PortBindings:
  {"8080/tcp":[{"HostIp":"127.0.0.1","HostPort":"18080"}]}

NetworkSettings.Ports:
  {"8080/tcp":[{"HostIp":"127.0.0.1","HostPort":"18080"}]}

docker port api:
  8080/tcp -> 127.0.0.1:18080
~~~

| Evidence | Proves | Does NOT prove |
| --- | --- | --- |
| `Config.ExposedPorts` has `8080/tcp` | Image/container declares exposed port | Host publishes the port or app is listening |
| `HostConfig.PortBindings` has `127.0.0.1:18080` | Configured publish binding on container | TCP requests from host/Internet will succeed |
| `NetworkSettings.Ports` has actual binding | Engine reports active published port mapping | App ready, TLS hostname right, host firewall allows |
| `docker port api` prints mapping | Docker sees a published mapping | Client from Internet can reach that IP/port |
| `docker ps` status `Up` | Main container process/PID is running | Inner service is healthy or port is listening |
| `docker inspect State.Health.Status` is `healthy` | Container healthcheck passes per its definition | Every API endpoint, database, and external path works |

### Three Connection Paths to Distinguish

~~~text
A. Another container on the same user-defined bridge:
   web -> api:8080     (does not necessarily go through host published port)

B. Process on the Docker host:
   host -> 127.0.0.1:18080 -> Docker publish/NAT/proxy -> api:8080

C. Internet client to host public IP:
   Internet -> host-public-ip:18080 -> ... -> api:8080
   (if mapping binds 127.0.0.1, usually DOES NOT follow path C)
~~~

With a mapping bound to **host `127.0.0.1`**, the usual goal is host-only access; **do not infer from `docker ps` that the port is public on the Internet**. Actual isolation still depends on Docker version, host networking/firewall, and routing (older versions had behavioral quirks); verify from a real authorized source rather than relying solely on descriptions.

**Docker Desktop note:** Docker Engine typically runs inside a Linux VM, so the bridge interface/container IP is not necessarily directly reachable from a Windows/macOS host; published ports go through Desktop's forwarding mechanism. Do not assume `curl 172.20.0.5:8080` from a laptop is always a valid test. With rootless, port forwarding can use user-space networking, not matching rootful host DNAT.

### If Host Publish Exists Yet Fails to Connect

Check in order: **right host IP/host port/protocol?** → **mapping belongs to the current container?** → **container listener binds `0.0.0.0`/endpoint address rather than only `127.0.0.1` inside the container?** → **TCP path host/Docker forwarding/firewall?** → **TLS/HTTP readiness?**. Calling `http://127.0.0.1:18080` **inside the container** hits **container loopback**, not host loopback.

## 8. Internal DNS and Aliases on Docker Networks

On **user-defined bridge networks**, Docker typically provides **embedded DNS** so containers on the same network can reach each other by container/service/alias names registered by Docker for that network. In many Linux container setups, `/etc/resolv.conf` contains `nameserver 127.0.0.11`. That address is the **resolver inside the container namespace/Docker networking**, **not** a default DNS server on the host.

~~~bash
# Alias metadata per network:
docker container inspect --format '{{json .NetworkSettings.Networks}}' web
docker container inspect --format '{{json .NetworkSettings.Networks}}' api

# Only if image and permissions allow reading resolver config:
docker exec web cat /etc/resolv.conf

# If image has getent (common on glibc-based images):
docker exec web getent hosts api

# If curl exists, test the service directly via name and port:
docker exec web curl -v --connect-timeout 3 --max-time 10 http://api:8080/health
~~~

**Probe commands are illustrative**: binaries may be absent from the image; `/health` may not exist. For TLS, use HTTPS and verify hostname/certificate against the real URL—**never add `-k`** just to mask a bad certificate. A successful `getent` proves the container resolver returned an address at that instant; it **does not** prove the TCP/HTTP path works.

### Differences Between Default Bridge and User-Defined Bridge

| Network type | Internal names/aliases | Key takeaways |
| --- | --- | --- |
| **Default `bridge`** | Does not automatically provide container-name resolution the way user-defined bridge does; legacy `--link` behaves differently | Do not expect `ping api` just because both sit on default bridge |
| **User-defined `bridge`** | Embedded DNS/names/aliases for endpoints on the matching network | Requires shared network and right alias; duplicate names cause ambiguity |
| **Overlay/Swarm** | Docker Swarm service discovery, VIP or DNSRR depending on endpoint mode | Service DNS does not necessarily return individual container endpoint IPs directly |
| **`host`** | Container uses host networking semantics; no normal bridge endpoint | Do not assume `127.0.0.11`/bridge DNS by default |
| **`none`** | No network beyond loopback per network mode | No bridge service discovery in this mode |

### Aliases Are Per-Attachment, Not Global Names

For instance, `api` has alias `backend` on `app-net` but lacks that alias on `metrics-net`. A container attached only to `metrics-net` **cannot automatically resolve `backend`**. When multiple endpoints register the same name on a network, DNS can return multiple addresses/candidates; **do not rely on a single DNS answer as proof the same backend is always chosen**.

### DNS Succeeds Yet TCP Still Fails

~~~text
getent hosts api
  172.20.0.5 api

curl http://api:8080/health
  Connection refused
~~~

If real output looks like this, DNS resolved an IP, yet the connection was rejected by an endpoint or device sending RST/reject. Check **server bind/listener**, container health, the address/port the request actually targeted, and Docker network isolation. `ECONNREFUSED` differs from `Could not resolve host` (name lookup) and from `connect timeout` (drops, return path, listener, or other causes).

### External DNS Differs from Container-to-Container DNS

A container reaching `api.example.test` may depend on an upstream resolver forwarded by Docker or custom daemon/container configuration. **Embedded Docker DNS resolving names on user-defined networks** does not mean public DNS works. Compare internal names against external FQDNs, `/etc/resolv.conf`, daemon policy, VPN/split DNS, and appropriate DNS tools if present. Environments using `network_mode: host`, proxies, or custom DNS behave differently; do not force the `127.0.0.11` rule onto every container.

## 9. Reading Drivers and Network Modes to Match Each Architecture

Docker offers multiple networking types. **Different drivers/modes create different endpoint models**; do not expect every container to have a `172.x` address, `docker0`, gateway, and DNS like a user-defined bridge.

| Driver/mode | Common model | Inspect with Docker and supporting tools |
| --- | --- | --- |
| **User-defined `bridge`** | Container endpoints on a local bridge, usually with DNS aliases | `docker network inspect`, `container inspect`, routes/listeners in container, bridge/veth on Linux host if applicable |
| **Default `bridge`** | Default bridge, less convenient name resolution | `docker network inspect bridge`, IP/port, do not assume container-name DNS |
| **`host` networking** | Container uses host network namespace where supported; no separate bridge IP | `HostConfig.NetworkMode`, listeners/ports on host, no bridge publish |
| **`none`** | Container has loopback but no Docker-attached egress network | `NetworkMode=none`; verify offline design, do not treat as default bug |
| **`overlay`** | Network spanning multiple Docker daemons in Swarm per driver/service | Swarm scope, service/task attachment, overlay reachability, node-to-node connectivity |
| **`macvlan`** | Container gets L2-level address/MAC more directly on the physical network | Parent interface, switch port/VLAN, L2 ACL, IPAM, host-to-container limits |
| **`ipvlan`** | Container IP networking via ipvlan L2/L3 modes | Parent, L2/L3 mode, gateway and host routes, VLAN/prefix |
| **Custom/plugin driver** | Network managed by a third-party driver | Plugin-specific options, IPAM, daemon logs, driver docs |

### 9.1. Host Network: Why Can `docker port` Be Empty?

If a container uses `network_mode: host`/`--network host` on a supported platform, the process shares the host networking stack/port namespace appropriately, with **no bridge-style publish layer**. Consequently, Docker `-p` flags are normally ignored or trigger warnings in host mode; inspect host listeners with `ss -lntup` when authorized. On Docker Desktop, host networking depends on version/settings and has limitations; do not equate it with traditional rootful Linux behavior.

~~~bash
docker container inspect --format '{{.HostConfig.NetworkMode}}' api
docker container inspect --format '{{json .NetworkSettings.Ports}}' api

# Only on the right Linux host/namespace with permission:
ss -lnt
~~~

**Do not conclude container `api` has no service just because `docker port api` prints no mapping** when it runs in host network mode. Likewise, a listening host port does not necessarily belong to the container: verify process ownership, service logs, and container PID mapping.

### 9.2. None Network

With `none` network mode, Docker provides no ordinary network path outside loopback. `ip route` having no default route and `docker network inspect none` showing minimal info can be **completely by design**, especially for offline batch jobs. Before “fixing,” check architectural requirements; attaching a new bridge **changes the attack surface** and requires approval.

### 9.3. Macvlan/Ipvlan Differ from Bridge

With macvlan/ipvlan, container IPs can sit directly inside the physical infrastructure LAN/prefix; host↔parent-interface communication has **specific restrictions** in many macvlan configs and requires an appropriate host-side interface or route design. Switch MAC filtering, 802.1Q trunks, port-security, VLAN parent, and IPAM govern reachability. Do not conclude a container has the wrong IP just because it cannot reach the host parent IP; understand the driver and designed L2/L3 path.

### 9.4. Overlay and Swarm Service Discovery

An overlay network can span multiple nodes, whereas `docker network inspect` run on a single node **does not always show all remote endpoints**. Swarm services can use **VIP** or **DNSRR** discovery depending on endpoint mode, plus ingress/routing mesh for published service ports.

~~~bash
# These commands apply only if the daemon is part of a suitable Swarm:
docker network ls --filter driver=overlay
docker network inspect <overlay-network-name>

# If authorized to view Swarm services:
docker service ls
docker service inspect --format '{{json .Endpoint}}' <service-name>
docker service ps <service-name>
~~~

In this lesson, `<overlay-network-name>` and `<service-name>` are **placeholders that must be replaced**, never run literally. For overlay, check **service/task placement, endpoint mode, overlay data/control plane, firewall ports, and node reachability** against the real design. `docker network inspect` only reports object/membership records; it does not prove VXLAN encapsulation or real packets flow between nodes.

## 10. Docker Compose: Service Name, Network Name, and Container Name

In Docker Compose, services are often placed onto a **default Compose project network**, usually a Compose-managed bridge network with a project prefix (for example `shop_default`). Services are normally accessed by **service name** on the networks they share. If the configuration declares multiple networks or `network_mode`, these conditions change.

**Illustrative** config example—not a file to create in an assignment:

~~~yaml
services:
  web:
    image: example/web:1.0
    networks:
      - frontend
  api:
    image: example/api:1.0
    networks:
      - frontend
      - backend
  db:
    image: example/db:1.0
    networks:
      - backend

networks:
  frontend:
    driver: bridge
  backend:
    driver: bridge
    internal: true
~~~

In this example, `web` and `api` share `frontend`, so `web` can use service name `api` on that network if DNS/runtime are configured properly. `web` and `db` share no network; `web` cannot automatically resolve/reach `db` via Docker service discovery. `api` has two attachments, yet **does not automatically forward `web`'s packets to `db`**; the `api` application initiates its own connection to `db`.

### Commands to Verify Compose Objects When Needed

~~~bash
# Only if inside the right Compose project/workdir or specifying project explicitly:
docker compose ps

# Verify Docker network labels without printing full inspect:
docker network inspect --format '{{json .Labels}}' shop_frontend

# Read service/project labels from container if authorized:
docker container inspect --format '{{json .Config.Labels}}' web

# View actual network attachments of each container:
docker container inspect --format '{{json .NetworkSettings.Networks}}' web
docker container inspect --format '{{json .NetworkSettings.Networks}}' api
~~~

**Note:** `web`/`api` in the Compose file are **service names**, while actual container names may look like `shop-web-1` and `shop-api-1`, varying by version/project/scale. In practice, pass **the actual container ID/name from `docker ps` on the target daemon** to inspect commands. Compose networks carry labels like `com.docker.compose.project` and `com.docker.compose.network` depending on version; read labels to confirm scope rather than **inferring unconditionally from name prefixes**.

### External Networks and Project Names

If Compose sets `external: true` on a network, Compose expects to reuse an existing network. Two stacks sharing an external network can see each other's service names/aliases as configured, risking name collisions or isolation leaks if unmanaged. Conversely, two stacks using default networks of **different projects** do not connect automatically even if service names match.

**Do not casually attach a container to an external/shared network to “fix DNS”**: doing so opens L3/L4 communication across service groups and can alter security boundaries. Verify intended topology and obtain approval first.

## 11. Multiple Network Attachments: Gateways, Routes, and Source IPs

A multi-homed container might have:

~~~text
Network frontend:
  IP 172.20.0.5/16, gateway 172.20.0.1, alias api

Network backend:
  IP 172.21.0.9/16, gateway 172.21.0.1, alias api-db-client

Service calls:
  web -> api:8080            (over frontend)
  api -> db:5432             (over backend)
  api -> api.example.test    (requires actual egress/default route)
~~~

In `docker inspect`, both gateways appear, yet the kernel must select a route for **a specific destination**. The choice can depend on route metrics, gateway priority per Docker/Engine/Compose version, attach/detach order, policy routing, and whether the application binds a source address.

~~~bash
docker container inspect --format '{{json .NetworkSettings.Networks}}' api

# Only if container has iproute2 and is running:
docker exec api ip -4 route show
docker exec api ip -4 route get 198.51.100.20
docker exec api ip -6 route show

# Check exact resolver file inside the container, not on the Docker host:
docker exec api cat /etc/resolv.conf
~~~

**Do not use JSON key order or `docker network ls` order to guess the default gateway.** If an application binds a source IP, the shell's default `route get` may differ from the actual socket. Cross-check `ss` inside the exact container (if available), local IP logged by the client, and packet captures.

### An Internal Network Does Not Mean Complete Container Isolation

`Internal: true` is used by Docker to restrict external connectivity from that network per driver semantics. However, a container with **two interfaces**—one on an internal network and one on a normal network—can make outbound connections via the other interface if routing/firewall permit. Do not treat `Internal=true` as an absolute security guarantee across all paths, and do not ignore host/overlay/plugin policies.

### Subnet Overlap with VPN, Host LAN, or Corporate Networks

If a user-defined network uses `172.20.0.0/16` while the host/VPN also routes to `172.20.10.20` outside Docker, container/host route lookups can send packets out the wrong interface, or break NAT/return paths. Common symptoms:

- DNS resolves the hostname to the intended IP, yet TCP SYN never reaches the remote system.
- `ip route get` inside the container picks a direct Docker bridge subnet route instead of going via the VPN.
- `curl` from the host works while `curl` from the container fails, or vice versa.
- A subnet works in staging yet conflicts with a production/VPN range.

**Do not jump to fixing the IPAM pool by deleting a running network.** Measure routes, src/dst, tunnels, network IDs, and prefix owners, evaluate which network is allowed to change, and roll out with a change and rollback plan.

## 12. Docker Desktop, Rootless, and Remote Daemon: Avoid Assuming the Rootful Linux Model

### 12.1. Docker Desktop on macOS/Windows

Docker Engine usually runs inside a **Linux VM**; Docker bridge interfaces and container IPs reside inside the VM, not on the host OS like rootful Linux. Container-to-container still has bridge networking and DNS as appropriate, yet **host→container** normally relies on Desktop published ports/port forwarding rather than the host directly routing to bridge IPs.

**Scenario:** `docker inspect api` shows `172.20.0.5`, yet `curl http://172.20.0.5:8080` from a Windows host fails while `curl http://127.0.0.1:18080` to the published port succeeds. This **can be normal Desktop architectural behavior**, not proof of a broken Docker network.

### 12.2. Rootless Docker

In rootless mode, the daemon and networking run without host root privileges using supported mechanisms—such as **RootlessKit, slirp4netns, or pasta** depending on config/version. Assumptions about `docker0`/`iptables nat` on the root host, direct IP reachability, and port publishing mechanics may not hold.

Read the exact daemon context and mode, check published bindings/port forwarding via Docker metadata, then measure from host/client. **Do not edit rootful iptables/firewall to fix a rootless daemon** before confirming the actual datapath.

### 12.3. Remote Docker Context

If `docker context show` points to a daemon over SSH/TCP, `docker ps`/`inspect` report container state **on the remote machine**. `127.0.0.1:18080` in publish info is the **Docker daemon host's loopback per those semantics**, not automatically the CLI laptop's loopback. To test, choose the right observation point and an authorized access path; SSH port forwarding or a proxy creates a separate connection path.

### 12.4. Potential Differences Across Versions

Docker networking evolves across Engine, Docker Desktop, Compose, and drivers: field names/behaviors for host networking, IPv6 bindings, gateway priority, DNS names, or port forwarding can vary. This lesson focuses on **principles of reading and verification**, not treating one CLI output example as an immutable contract. Record exact versions in reports, especially when comparing two environments where one fails and the other works.

## 13. Read-Only Docker Commands Structured Around Three Specific Questions

Do not run a long list of commands hoping the answer jumps out. Structure probes around: **where is the container?**, **how is the endpoint configured?**, **which layer is actually failing to connect?**

### 13.1. Does the Container Exist and What State Is It In?

~~~bash
docker ps -a --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}\t{{.Ports}}'

# Selective info for the target container:
docker container inspect --format '{{.Id}} {{.Name}} {{.State.Status}}' api
docker container inspect --format '{{json .State.Health}}' api
docker container inspect --format '{{.RestartCount}}' api

# Network mode name and attachments:
docker container inspect --format '{{.HostConfig.NetworkMode}}' api
docker container inspect --format '{{json .NetworkSettings.Networks}}' api
~~~

Reading `State.Health` is meaningful only when the container defines a healthcheck; passing healthcheck **does not guarantee all access paths/endpoints work**. `RestartCount` and `State.Status` reveal recent restarts, yet require timestamps/logs to correlate with the incident. When Compose recreates a container, **its ID and endpoint can change** while the service name stays the same: never pair a pcap from an old instance with `inspect` from a new instance.

### 13.2. Does the Network Exist and How Are Endpoints Connected?

~~~bash
docker network ls --format 'table {{.Name}}\t{{.Driver}}\t{{.Scope}}'
docker network inspect --format '{{.Id}} {{.Driver}} {{.Internal}}' app-net
docker network inspect --format '{{json .IPAM.Config}}' app-net
docker network inspect --format '{{json .Containers}}' app-net

# Check which networks attach to client and server:
docker container inspect --format '{{json .NetworkSettings.Networks}}' web
docker container inspect --format '{{json .NetworkSettings.Networks}}' api
~~~

Run `docker network inspect app-net` only against the **daemon confirmed in preflight**. An empty `Containers` field can happen due to no attachments, a different network mode, node-local overlay visibility, or a just-replaced instance; **do not draw a single conclusion from one JSON map** in multi-node/multi-daemon systems.

### 13.3. Ports, Listeners, and Service Status

~~~bash
docker port api
docker container inspect --format '{{json .Config.ExposedPorts}}' api
docker container inspect --format '{{json .HostConfig.PortBindings}}' api
docker container inspect --format '{{json .NetworkSettings.Ports}}' api

# Only when container has ss and process observation is authorized:
docker exec api ss -lnt

# Only if container has getent/curl tools:
docker exec web getent hosts api
docker exec web curl -v --connect-timeout 3 --max-time 10 http://api:8080/health
~~~

**Diagnostic order:** if name resolution fails, check name/network DNS; if resolved yet `Connection refused`, check listener/port and TCP RST; if timed out, check routes, policies, overlay/NAT/return path; if TCP succeeds yet HTTP fails, check TLS/HTTP/server logs. `docker exec` launches a process inside an **authorized** container, yet is not strictly read-only for arbitrary commands; run only identified observation tools without touching secrets or altering the system.

### 13.4. Are Logs and Docker Events Applicable?

~~~bash
# Read container logs in a narrow window with timestamps:
docker logs --timestamps --since '2026-12-08T10:00:00+07:00' \
  --until '2026-12-08T10:05:00+07:00' api

# Read network events in the window (if daemon still retains them):
docker events \
  --since '2026-12-08T10:00:00+07:00' \
  --until '2026-12-08T10:05:00+07:00' \
  --filter type=network
~~~

Dates are **examples** and must be replaced with the incident window. Docker events **are not an infinite audit log**; history retention depends on the daemon, event buffer, and restarts/lifecycle. `docker logs` captures stdout/stderr per the log driver/config, may miss application access logs or be truncated by rotation, and can contain tokens/PII. If events/logs are absent, record **“insufficient telemetry”** rather than concluding no network disconnect occurred.

### 13.5. Network Metrics and Container Stats

~~~bash
# Read CPU, memory, and aggregate container NET I/O in a snapshot:
docker stats --no-stream web api
~~~

`NET I/O` in `docker stats` is an aggregate value per Docker/runtime definitions; it **does not** isolate TCP/8080 or destination `api`, and totals can vary with network mode/container lifecycle. Rising container network I/O does not mean the app received an HTTP response; use per-flow packet captures or app instrumentation when needed.

## 14. From Docker Metadata to Real Packets: Layer-by-Layer Verification

A solid investigation moves from **Docker control-plane metadata** to the **real data plane**. A container attached to a network with an IP is management state; TCP/UDP delivery still depends on kernel bridge/tunnel/host firewall, sockets, and the application.

### 14.1. Place Observation Points Correctly

~~~mermaid
flowchart LR
    C["Client container\ngetent + route + socket"] --> V["Container eth0/veth\nendpoint IP/MAC"]
    V --> B["Linux bridge / overlay\nnetwork driver"]
    B --> H["Host firewall/NAT\npublished mapping if used"]
    H --> S["Server container eth0\nTCP/UDP listener"]
    S --> A["Application\nTLS/HTTP/gRPC/logs"]
~~~

This is a general illustrative path; **container-to-container on the same bridge does not necessarily traverse host published ports/NAT**. Place captures where packets are visible at each leg, rather than using a guessed veth name from prior container recreations.

### 14.2. Checks Inside the Container (Only When Tools Exist)

~~~bash
# Client container: check resolver and routes:
docker exec web cat /etc/resolv.conf
docker exec web ip -br address show
docker exec web ip route get 172.20.0.5

# Server: check IP and listener:
docker exec api ip -br address show
docker exec api ss -lnt

# If client has curl, test TCP/HTTP with Docker hostname:
docker exec web curl -v --connect-timeout 3 --max-time 10 http://api:8080/health
~~~

**Limitation:** distroless images may lack `ip`/`curl`/`ss`; missing tools differ completely from TCP failures. Use **application logs/metrics, approved ephemeral debug containers, or authorized host namespace inspection**; never assume permission to run privileged containers, mount the host network namespace, or install packages into production.

### 14.3. Rootful Linux Host: Inspecting Bridge/veth/NAT When Relevant

On a rootful Linux Engine with permission:

~~~bash
# View interfaces and bridge membership:
ip -br link show
ip -d link show
bridge link

# Host paths/routes:
ip route show

# Check only the firewall table matching the active framework:
sudo nft list ruleset

# Or legacy systems using iptables; inspect without editing:
sudo iptables -t nat -S

# Bounded capture on a verified interface; placeholder name:
sudo tcpdump -ni br-example -s 160 -c 120 'tcp port 8080'
~~~

Reading `nft list ruleset`/iptables can print **extensive sensitive security configuration**; run only when authorized and needed, and limit sharing. Docker can use iptables/nftables/port-forwarding depending on version; **not seeing a DNAT rule in one command does not prove publishing failed**, especially with rootless/Desktop/plugins. Capture locations must be verified via `docker network inspect`, host link metadata, and topology; do not assume the bridge is always `docker0` or `br-example`.

### 14.4. What Do TCP Flags Tell Us?

| Measurement | Observation | Investigation direction |
| --- | --- | --- |
| `getent hosts api` | No IP / nonexistent name | Which network client is on, registered aliases, Docker DNS/config |
| DNS returns `172.20.0.5` | A record returned | Listener/port unknown yet; test TCP connection |
| TCP SYN does not leave client | App/proxy/source route, namespace, local firewall | Check route, socket, and capture at client |
| SYN leaves client, never reaches server | Bridge/overlay/tunnel/host firewall/route | Capture at both ends of leg, counters, and driver |
| Server receives SYN, returns RST | No listener, reject policy, or socket not accepting | Check right port/bind/restart, TCP sequence, and logs |
| Server sends SYN-ACK, client never receives | Return path/NAT/conntrack/overlay | Compare return-direction capture and firewall state |
| TCP connected, TLS verification fails | Cert/SNI/hostname/CA/endpoint | Do not blame Docker DNS when TCP hits right IP yet identity mismatches |
| TCP/TLS connected, HTTP `503` | Server/LB/proxy/app readiness | Check HTTP request ID, handler/upstream, and health |

**Do not run `curl -k`/`--insecure` to hide TLS errors**, and do not propose disabling firewalls or putting every container on one bridge as a diagnostic step. If a service returns HTTP `200` via a host-published port while container-to-container fails, those may be **two different data paths**; measure both from their respective sources.

### 14.5. Packet Captures and TCP Ports Can Mislead

- **TSO/GRO/checksum offload** on the host makes pcap packet lengths/checksums differ from wire frames; do not assume the NIC is sending corrupted packets.
- NAT changes tuples; correlate pre/post source/destination/ports via connection/session mappings.
- Reverse proxies/service meshes maintain **two separate TCP/TLS connections**; do not match `tcp.stream` index numbers across two pcaps.
- Docker bridges carry ARP/ICMPv6, UDP DNS, and TCP; capturing only TCP/8080 will **miss DNS resolution failures occurring before the connection**.
- `docker network inspect` is a **snapshot when called**, whereas a packet capture may belong to a container before restart/recreate. Record timestamps, container ID, and `EndpointID` to correlate.

## 15. Isolation Checklist Along a Connection Path

| Step | Question | Required evidence |
| --- | --- | --- |
| **1. Context** | Querying the right daemon/context at the right failure time? | `docker context show`, `docker version`, container ID |
| **2. Client/target** | Which name calls which service, port, and protocol? | URL/hostname, logs, HTTP/gRPC request ID |
| **3. Network membership** | Do client and server share a suitable network? | Both `NetworkSettings.Networks` and `docker network inspect` |
| **4. Endpoint config** | Are NetworkID/IP/prefix/aliases suitable? | `NetworkID`, `EndpointID`, `IPAM`, aliases |
| **5. Name resolution** | Does `api` resolve in the client namespace? | `getent`/resolver logs, `/etc/resolv.conf` |
| **6. Route/source** | Which IP and interface will the client send from? | `ip route get` in exact container, socket/capture |
| **7. Port/listener** | Does the app listen on `0.0.0.0`/endpoint or loopback only? | `ss -lnt`, app log/listen config |
| **8. Publish** | Testing via host published port or internal path? | `docker port`, `NetworkSettings.Ports`, host bind IP |
| **9. Packet path** | How far do SYN/SYN-ACK/UDP queries travel? | Captures at both ends of leg, bridge/overlay/ACL logs |
| **10. L7** | Once TCP succeeds, do TLS/HTTP/gRPC succeed? | Cert/SNI, HTTP status, app/proxy logs |
| **11. Lifecycle** | Did container/network/endpoint just change? | IDs, `docker events`, restart/create timestamps |
| **12. Conclusion** | Which layer is proven to fail? | Fact vs. hypothesis, counter-evidence, next test |

### Decision Tree for “web Cannot Call api”

~~~mermaid
flowchart TD
    A["web cannot call api:8080"] --> B["Verify right Docker daemon,\nweb/api container IDs"]
    B --> C{"Do NetworkSettings.Networks share a network?"}
    C -- "No" --> D["Check intended topology/Compose,\ndo not auto-connect networks"]
    C -- "Yes" --> E["Check aliases and DNS from web"]
    E --> F{"Does api resolve to the right IP?"}
    F -- "No" --> G["Docker DNS, alias, network scope,\nconflicts, and resolver"]
    F -- "Yes" --> H["Check route and TCP to IP:8080"]
    H --> I{"TCP established?"}
    I -- "Refused" --> J["Listener/bind/port;\nRST or reject"]
    I -- "Timeout" --> K["Packet capture, bridge/overlay,\nfirewall, and return path"]
    I -- "Yes" --> L["TLS/HTTP/gRPC and health/app logs"]
    D --> M["Record evidence and apply approved change"]
    G --> M
    J --> M
    K --> M
    L --> M
~~~

**Never say “Docker networking is broken” solely because of an HTTP 500 from the application.** Conversely, a `docker inspect` showing valid IPs and network membership **does not confirm the data plane**. A conclusion needs **the transaction flow, real IP/port, packet/log at the failing point, and excluded hypotheses**.

## 16. Eight Diagnostic Scenarios from Docker Metadata to Root Cause

### Case A — Both Containers Up, Yet Not Sharing a Docker Network

**Simulated symptom:** container `web` calls `http://api:8080/health` and gets `Could not resolve host: api`. `docker ps` shows both `web` and `api` are `Up`.

**Facts:**

~~~text
docker inspect web, NetworkSettings.Networks:
  frontend-net: IP 172.20.0.3

docker inspect api, NetworkSettings.Networks:
  backend-net:  IP 172.21.0.5

docker network inspect frontend-net:
  Containers: web

docker network inspect backend-net:
  Containers: api
~~~

**Explanation:** both endpoints **do not share a Docker network with suitable name discovery**. There is insufficient evidence to call daemon DNS broken: `api` is registered only on `backend-net` in this model. If architecture intends `web` to call `api`, verify whether the design calls for a shared network or gateway/proxy rather than attaching `web` to a network containing sensitive databases.

**Next checks:** review Compose service networks, Docker network labels, and expected isolation/ACL; after decision/approval, re-verify network membership and resolver from `web`. **Do not run `docker network connect` to test on production.**

### Case B — IP Resolves, Yet API Listens Only on Container Loopback

**Symptom:** `docker exec web getent hosts api` returns `172.20.0.5`, yet `docker exec web curl http://api:8080` gets `Connection refused`. Meanwhile `docker exec api curl http://127.0.0.1:8080` succeeds.

**Additional facts:**

~~~text
docker exec api ss -lnt:
  LISTEN ... 127.0.0.1:8080

docker inspect api NetworkSettings.Networks:
  app-net: 172.20.0.5/16
~~~

**Explanation:** DNS and endpoint IP look valid, yet the service binds **`127.0.0.1` inside `api`'s namespace**, rejecting connections on `172.20.0.5`. Each container's loopback is separate. This is a **listen/bind configuration** issue, not necessarily Docker DNS/bridge.

**Next checks:** confirm whether the service should listen on `0.0.0.0:8080`/endpoint address per design, check process/system logs and healthcheck. Changing the bind widens the access surface, so evaluate network policy rather than opening all interfaces out of habit.

### Case C — Port Published, Yet External Clients Cannot Reach It

**Symptom:** `docker port api` shows `8080/tcp -> 127.0.0.1:18080`. Calls from the Docker host to `127.0.0.1:18080` succeed, yet a LAN client calling `198.51.100.20:18080` times out.

**Explanation:** the mapping binds **host loopback**, typically intended as host-only. This may be intentional protective design rather than Docker randomly dropping packets; also check host firewall/routing and engine version without assuming LAN access is permitted.

**Next checks:** confirm whether **public exposure is genuinely required** or clients should go through a reverse proxy/TLS ingress. Never change `127.0.0.1` to `0.0.0.0` to fix a timeout: that can expose the API on every host interface.

### Case D — Compose Recreate Changes IP/EndpointID While App Hardcodes Old IP

**Symptom:** after a deploy, service `api` is `healthy`, yet `web` keeps trying old `172.20.0.5` and timing out. Current inspect:

~~~text
new api container ID: abc-new
new api EndpointID: endpoint-new
new api app-net IP: 172.20.0.9

web app config:
  UPSTREAM_IP=172.20.0.5  (old hardcoded value)
~~~

**Explanation:** container/network endpoints have **mutable lifecycles**. Docker can assign a new IP upon recreate/reattach; DNS/service aliases are designed to avoid depending on volatile IPs.

**Next checks:** review container creation/restart/events, aliases, application logs, and what DNS name `api` actually resolves to. The proper fix is normally **service-name discovery or managed config**, not manually pasting a new static IP across files.

### Case E — Network IPAM Overlaps VPN Subnet, Sending Routes the Wrong Way

**Symptom:** `web` calling a VPN API `172.20.10.20:443` from the container times out, while the host succeeds. Docker network `app-net` has `IPAM.Subnet=172.20.0.0/16`. The client container has a direct attached route to `172.20.0.0/16`.

**Evidence:** `docker exec web ip route get 172.20.10.20` picks `eth0` local bridge instead of the intended VPN/gateway; packets never reach the remote endpoint. `docker network inspect` confirms the subnet overlap. DNS may be completely accurate.

**Explanation:** **route overlap / destination interpreted as on-link**, not a firewall randomly blocking the API. Check prefix ownership, other networks, VPN routing, host NAT/return path, and app source bind. **Do not delete running networks or change default address pools immediately** without evaluating all containers and service dependencies.

### Case F — Container on Docker Desktop Has a Bridge IP, Yet Host Cannot Ping/Curl Directly

**Symptom:** on Docker Desktop/macOS, `api=172.20.0.5`, yet calling that IP directly from the host fails with no route. Meanwhile, published port `localhost:18080` succeeds.

**Explanation:** bridge networking resides inside the Linux VM and Desktop forwarding provides access via published ports; this can be **normal platform behavior**. `docker network inspect` reports the container endpoint IP, which does not mean the host OS has a direct L3 route into the Docker subnet.

**Next checks:** test from a container on the same Docker network, test the host-published port, and record Docker Desktop version/config. Do not add static routes to the VM bridge by guesswork or blame the service when HTTP succeeds over the intended path.

### Case G — Overlay Network Exists, Yet Service on Another Node Times Out

**Symptom:** `docker network ls` shows overlay `backend-overlay`, and service `api` has tasks across multiple Swarm nodes. One task calls service name `api`, yet requests to a remote task time out.

**Explanation:** the presence of the Swarm network object/scope and service discovery **does not prove the overlay data plane is healthy**. Depending on VIP/DNSRR, the client may target a service VIP or task IP; packets still depend on overlay encapsulation, routing, node-to-node firewall/MTU, and placement.

**Next checks:** verify service endpoint mode, task/node placement, and local vs. remote tasks; check DNS/VIP mapping, overlay connectivity, and packet captures on both nodes. Do not use `Containers` in a single-node `docker network inspect` to claim remote tasks do not exist.

### Case H — Docker DNS Returns the Right Name, Yet TLS Hostname Fails Validation

**Symptom:** container `web` resolves `api` to `172.20.0.5` and TCP/8443 connects, yet `curl https://api:8443` reports certificate name mismatch. Calling by the internal hostname covered by the certificate succeeds with TLS.

**Explanation:** Docker DNS/network attachment may be fine; the failure is **in TLS identity**. The cert SAN must match the **URL hostname** being verified, SNI/termination must align, and the CA chain must be valid. Calling an IP literal instead of a hostname can trigger a mismatch even when TCP works.

**Next checks:** inspect the exact hostname the client calls, certificate SAN, SNI, proxy/ingress virtual host, TLS logs, and IPv4/IPv6 routes if relevant. **Never use `curl -k` or disable verification** and call the incident resolved.

## 17. Controlled Practice Exercise: Read Without Modifying the Docker Network

Suppose a lab environment already provides two containers `web` and `api` on a valid Docker daemon. You **do not need to create, delete, connect/disconnect networks, or restart containers** to complete the exercise. If the containers do not exist, use the article's JSON examples to answer theoretical questions; do not create objects in unauthorized workspaces/contexts.

### Phase 1 — Identify Daemon and Network Objects

~~~bash
date -Is
docker context show
docker version
docker ps -a --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}\t{{.Ports}}'
docker network ls --format 'table {{.ID}}\t{{.Name}}\t{{.Driver}}\t{{.Scope}}'
~~~

Record **timestamp, Docker Engine context, and container IDs**. If `web`/`api` are absent, do not assume they are on another daemon or switch to a production context.

### Phase 2 — Read Network and Endpoints in Both Directions

~~~bash
# Replace app-net with the actual name read from the right daemon:
docker network inspect --format '{{.Name}} {{.Driver}} {{.Scope}}' app-net
docker network inspect --format '{{json .IPAM.Config}}' app-net
docker network inspect --format '{{json .Containers}}' app-net

docker container inspect --format '{{.HostConfig.NetworkMode}}' web
docker container inspect --format '{{json .NetworkSettings.Networks}}' web
docker container inspect --format '{{json .NetworkSettings.Networks}}' api
~~~

Record **network IDs, EndpointIDs, IP/prefix, gateway, aliases, network driver, and scope**. Check which network both client and server **share**, rather than matching a subnet merely because it shares a prefix with the host.

### Phase 3 — Distinguish Published Ports from Listeners

~~~bash
docker port api
docker container inspect --format '{{json .Config.ExposedPorts}}' api
docker container inspect --format '{{json .HostConfig.PortBindings}}' api
docker container inspect --format '{{json .NetworkSettings.Ports}}' api

# When container has ss and observation permission:
docker exec api ss -lnt
~~~

Compare **container port**, **host binding**, and **socket Local Address**. If the server listens on `127.0.0.1:8080`, another container calling the endpoint IP gets a different result from the container calling its own loopback.

### Phase 4 — Name, Route, and Connection Result from the Right Vantage

~~~bash
# Only if image has the required tools and you have permission:
docker exec web cat /etc/resolv.conf
docker exec web getent hosts api
docker exec web ip route show
docker exec web curl -v --connect-timeout 3 --max-time 10 http://api:8080/health
~~~

Distinguish outcomes: name resolution failure, TCP refused, connect timeout, TLS error, and HTTP error. Each outcome narrows **a different set of hypotheses**. If the image lacks tools, document that and use authorized logs/telemetry; do not treat missing `curl` as a broken network.

### Phase 5 — Record Evidence and What Remains Untested

Every result line must include **timestamp, container ID, network ID, command, abbreviated output, and bounded assessment**. Without a pcap/tcpdump, conclusions stop at the control plane / what probes confirmed; never claim you proved packet drops at the bridge based solely on `docker inspect`.

## 18. Self-Assessment Exercises with Answers

| Fact / question | Evidence-based answer |
| --- | --- |
| `docker network ls` shows `app-net` | Does this prove `web` is on this network? **Not yet**; check endpoint membership |
| `docker network inspect` shows `Driver=bridge` | Is the container service guaranteed reachable? **No**; DNS/route/listener not checked yet |
| Are `NetworkID` and `EndpointID` the same? | **No**: network object ID differs from network attachment ID |
| Container has two entries in `NetworkSettings.Networks` | It has **two attachments**; does not mean the container auto-routes between them |
| Docker IPAM has `Subnet=172.20.0.0/16` | Are all IPs in the subnet assigned? **No**; that is the IPAM range |
| `IPAM.Config[].Gateway=172.20.0.1` | Does this prove Internet access? **No**; gateway metadata does not prove egress |
| `Aliases` has `backend` on `app-net` | Can that name be used on another network? **No**; aliases are per-attachment/network |
| `docker ps` shows `Up` | Is the API guaranteed ready? **No**; need health/listener/request evidence |
| Image has `EXPOSE 8080` | Has the host opened port 8080? **No**; EXPOSE is metadata |
| `docker port api` prints no mapping | Is the app definitely not listening? **No**; service may use internal network or host network only |
| Bind `127.0.0.1:18080` on host | Can Internet clients definitely connect? **No**; normally host loopback only |
| Container `api` listens on `127.0.0.1:8080` | Will `web` calling `172.20.0.5:8080` succeed? **No**; `api` loopback differs from endpoint IP |
| Internal container does not publish port | Can containers on the same user-defined bridge call each other? **Yes**, if routing/policy and listener allow; no host publish needed |
| `getent hosts api` returns `172.20.0.5` | Does this prove the HTTP endpoint is healthy? **No**; only name lookup succeeded |
| `curl` reports `Connection refused` | Is DNS definitely broken? **Not necessarily**; check bind/socket/RST/reject |
| `curl` reports `Could not resolve host` | Priority area to inspect? **Name/alias/DNS/network membership** in client namespace |
| Default `bridge` container fails to resolve `api` | Always a bug? **No**; default bridge lacks automatic DNS discovery like user-defined bridge |
| `127.0.0.11` inside container | Physical host DNS server? **No**; usually Docker embedded resolver inside the namespace |
| Container has `HostConfig.NetworkMode=host` | Can you inspect container bridge IP as in bridge mode? **No**; different mechanism |
| Container has `NetworkMode=none` | Is missing default route definitely an error? **No**; may be intentional offline design |
| `Scope=swarm` | Does `docker network inspect` on one node list every remote task? **Not necessarily** |
| Swarm service uses VIP | Is the VIP the real container IP? **No**; distinguish service VIP from task endpoint |
| Desktop host cannot route to `172.20.0.5` | Is Docker bridge definitely broken? **No**; Engine may run inside a Linux VM |
| Rootless Docker lacks rootful DNAT rules on host | Is the published port definitely broken? **No**; may use RootlessKit/user-space path |
| Container was just recreated by Compose | Can IP/EndpointID change? **Yes**, so never hardcode ephemeral IPs |
| Docker network subnet overlaps VPN prefix | Can the wrong route be selected? **Yes**; verify with `ip route get` in the exact namespace |
| `Internal=true` on one attachment | Can a multi-homed container definitely not egress via another network? **No**; other routes/interfaces exist |
| Full `docker inspect` | Can it contain secrets/sensitive metadata? **Yes**; format only needed fields |
| Docker context points to a remote daemon | Is `127.0.0.1` in publish info always the CLI laptop? **No**; it is loopback in the host/daemon context |
| `docker inspect` and pcap have widely different timestamps | Could the instance have been recreated? **Possibly**; correlate container ID, endpoint, lifecycle, and clocks |

### Exercise A — Matching NetworkID and EndpointID

**Prompt:** Docker network `app-net` has ID `N1`. Container `web` has:

~~~text
NetworkSettings.Networks:
  frontend-net: NetworkID=N2, EndpointID=E2, IP=172.20.0.3
~~~

Container `api` has:

~~~text
NetworkSettings.Networks:
  app-net: NetworkID=N1, EndpointID=E1, IP=172.21.0.5
~~~

Can you conclude both containers share `app-net`? Why does `EndpointID=E1` not mean Docker network `N1`?

**Answer:** **No**; `web` is reported attached only to `frontend-net` (N2) and `api` to `app-net` (N1) in the given facts. `NetworkID` is the network object's ID, while `EndpointID` is the container's attachment ID on that network, so they are distinct. For `web` to call `api`, you need an intended topology/route/proxy and proper name discovery; you cannot infer shared L2 just because both have IPv4 addresses.

### Exercise B — EXPOSE and Host Publish

**Prompt:** Inspecting `api` yields:

~~~text
Config.ExposedPorts        8080/tcp
HostConfig.PortBindings    127.0.0.1:18080 -> 8080/tcp
NetworkSettings.Ports      127.0.0.1:18080 -> 8080/tcp
ss inside api              127.0.0.1:8080 LISTEN
~~~

Why might `web` on the same network calling `http://api:8080` be refused, and why might an Internet client calling `host-public-ip:18080` fail to reach it?

**Answer:** The `api` listener binds **loopback inside the container**, not `api`'s bridge endpoint IP. The host-published port binds **host loopback**, which normally does not serve Internet clients. The two causes involve **two different loopback locations**, not `EXPOSE` creating a firewall rule. Remediation requires reviewing listen address and public exposure against security requirements, with approval.

### Exercise C — DNS Right Yet TCP Timeout

**Prompt:** `web` runs `getent hosts api` returning `172.20.0.5`, and `docker inspect` confirms both are on `app-net`. Yet `curl http://api:8080` times out on connect. An engineer wants to fix upstream DNS. Do the current facts prove DNS is wrong?

**Answer:** **No**. DNS returned an address at probe time; check whether it matches the active endpoint, `ip route get` inside `web`, `api`'s listener, firewall/bridge policy, TCP SYN/SYN-ACK, and return path. If the IP is stale after a recreate, check lifecycle; if the IP is right yet packets drop, DNS is not the primary failing layer.

### Exercise D — Service Alias Scoped to a Network

**Prompt:** `api` joins `frontend-net` with alias `backend` and `metrics-net` without that alias; `monitor` joins only `metrics-net`. `monitor` cannot resolve `backend`. Is Docker DNS broken daemon-wide?

**Answer:** **No**. Docker aliases/service discovery depend on **network attachment**. Check actual aliases, DNS server inside `monitor`, and the proper name on `metrics-net`. Do not attach `monitor` to `frontend-net` if security boundaries forbid it.

### Exercise E — IPAM and VPN Route Overlap

**Prompt:** Docker bridge has subnet `172.20.0.0/16`; an API over VPN has IP `172.20.10.20`. Inside the container:

~~~text
ip route get 172.20.10.20:
  172.20.10.20 dev eth0 src 172.20.0.3
~~~

Where does the primary fault likely lie?

**Answer:** The output shows the kernel treats the target as **on-link on the Docker subnet** and picks `eth0`, not the intended VPN direction. Prioritize verifying **CIDR overlap and route selection**, then host VPN/return path, DNS, and packet capture. Do not start with TLS/certificates or destroy production networks to change the subnet immediately.

### Exercise F — Port Publish on Docker Desktop

**Prompt:** On macOS Docker Desktop, the host cannot connect to `172.20.0.5:8080`, yet `localhost:18080` works. `docker port` reports `8080/tcp -> 127.0.0.1:18080`. Should this be treated as a Docker bridge routing bug?

**Answer:** **Insufficient evidence**. The bridge may reside inside the Linux VM and Desktop forwards only published host ports. Test from a container on the same network, check Docker Desktop version/mode, and check the listener. The host not routing directly to the container IP is not automatically an incident.

### Exercise G — Overlay Failure on Only One Swarm Node

**Prompt:** An overlay network has `Scope=swarm`. Requests to tasks on node A succeed, while node B often times out. `docker network inspect` on node A does not list endpoints for tasks on node B. Does this prove task B isn't attached to the network?

**Answer:** **Not yet**. Visibility can be node-local; check `docker service ps`, task/node metadata, `service inspect` VIP/DNSRR, `network inspect` on node B if authorized, packet captures/node firewall/overlay reachability. Do not treat a single inspect on node A as a complete global list.

### Exercise H — Failure After Recreate with Missing Docker Events

**Prompt:** Application logs show target `172.20.0.5`, current inspect shows `api=172.20.0.9`, `RestartCount=0`. `docker events --since` has no reconnect entries. Can you conclude the IP never changed?

**Answer:** **No**. Compose can **recreate a new container** with `RestartCount=0` and a different ID/EndpointID from the old instance; the event buffer may no longer retain historical records. Compare deployment logs, container `Created`/ID, Docker events if present, resolver output, and application config. Absence of events is not proof an event never happened.

## 19. Docker Connectivity Incident Report Template

The report should let someone else repeat the checks **without needing to read all secrets in container inspect**.

~~~text
Incident ID / verifier / timestamp and timezone:
Verbatim symptom (DNS error / connection refused / timeout / TLS / HTTP):
Endpoint, URL/FQDN, protocol, port, request ID or trace ID:
Host/OS, Docker Engine/CLI/Compose version, Docker context/daemon:
Docker Desktop/rootless/rootful/remote daemon/Swarm (if any):
CLIENT container: ID, name, image version, State, Created, RestartCount:
SERVER container: ID, name, image version, State, Health:
Network mode of each container:
Each network: Name, NetworkID, Driver, Scope, Internal, IPAM Subnet/Gateway:
Client attachment: network, EndpointID, IP/prefix, aliases:
Server attachment: network, EndpointID, IP/prefix, aliases:
Do they share an appropriate Docker network / name-discovery domain?
DNS at client: resolv.conf/resolver, queried name, query result, returned IP:
Route/source IP at client in exact namespace:
Server listener: bind IP, TCP/UDP port, health/result:
EXPOSE metadata, HostConfig.PortBindings, NetworkSettings.Ports:
Host published bind IP/port; which path is the client actually calling?
Relevant gateway/bridge/overlay/VLAN/VPN/host firewall:
Packet capture client/host/server: SYN, SYN-ACK, RST, ICMP, return path:
Application/proxy/TLS/HTTP logs, request ID, and timestamps:
Docker events / deployment/recreate/reconnect timestamps:
What was verified (commands + redacted outputs):
Unexcluded hypotheses and key counter-evidence:
Measurement limitations (image missing tools, no capture, clock skew, driver mode):
Next authorized probe, owner, and impact:
Approved change, rollback, and post-change verification points:
Post-remediation results: DNS, TCP, TLS, HTTP/gRPC, latency, and errors:
~~~

### Connectivity Event Table to Attach

| Timestamp (simulated) | Observation point | Fact | Bounded conclusion |
| --- | --- | --- | --- |
| **10:00:00.000** | Docker daemon | `api` ID `C1`, NetworkID `N1`, EndpointID `E1`, IP `172.20.0.5` | Docker reported attachment at inspect time |
| **10:00:00.050** | Container `web` | DNS `api → 172.20.0.5` | Name resolved in client namespace |
| **10:00:00.090** | Container `web` | TCP SYN to `172.20.0.5:8080` | Client attempted connection |
| **10:00:00.095** | Container `api` | Listener only `127.0.0.1:8080` | Service not listening on endpoint IP |
| **10:00:00.110** | Client `web` | `Connection refused` | Connection rejected; inspect RST/host policy to attribute source |
| **10:00:01.000** | Application log | Internal loopback health route returned 200 | Loopback works; **does not** prove bridge endpoint reachable |

Never subtract timestamps from two different machines to compute millisecond deltas without verifying **clock offset/drift**. The table only illustrates how to cite evidence sources; proving root cause requires **listener binding + TCP reset/packet behavior or equivalent evidence**, rather than guessing a packet RST solely from an app message.

### Standard for a Verifiable Conclusion

A good report separates levels:

1. **Observed fact:** “`web` and `api` shared `NetworkID=N1` in the 10:00 snapshot; client resolved `api` to `172.20.0.5`.”
2. **Connection test result:** “TCP from `web` to `api:8080` received `Connection refused`; `ss` inside `api` reported only listener `127.0.0.1:8080`.”
3. **Strongest hypothesis:** “Application binds loopback inside the container, not serving the Docker endpoint IP”; seek disconfirming evidence via captures/logs if needed.
4. **Action decision:** “Verify intended bind scope and network security; update listen configuration via change process, then re-measure from the right client source.”
5. **Verification:** “DNS still resolves properly, TCP establishes, TLS/HTTP health passes, and no host ports are exposed beyond design.”

Statements **unqualified** to write: “Docker network is broken” just because `docker ps` shows `Up` while requests time out, “DNS is wrong” just because an endpoint IP changed after recreate, or “Firewall blocked it” without packet/drop evidence.

## 20. Takeaways

**`docker network ls` lists network objects; `docker network inspect` shows driver, scope, IPAM, gateway, and endpoints reported by the daemon; `docker container inspect .NetworkSettings.Networks` shows attachments, NetworkID, EndpointID, IP/prefix, and aliases per network.** Those facts build the **connectivity model**, yet do not prove DNS, TCP, TLS, or HTTP actually succeed.

**Container port differs from EXPOSE metadata, published host port, and listener.** A container publishing no ports can still be called directly by other containers on a suitable network. Conversely, `-p 127.0.0.1:18080:8080` does not grant Internet access, and `EXPOSE 8080` does not force an app to listen. Verify **exact network mode**, exact source namespace, routes, aliases, port/protocol, and service socket.

The bridge model cannot be applied unchanged to **host/none, overlay/Swarm, macvlan/ipvlan, Docker Desktop, rootless, or remote Docker daemons**. For multi-network containers, never guess the default gateway from JSON order; for Compose, never hardcode endpoint addresses that can change on recreate; for overlay, never treat a node-local inspect as the entire Swarm picture.

A reliable diagnostic workflow is: **confirm daemon → confirm container IDs and network membership → read IPAM/endpoints/aliases → resolve names inside the exact container → check route/source and listener → distinguish host publish vs. internal path → observe TCP/UDP/TLS/HTTP with logs → find the first point where progress stops → modify configs only per evidence and approval**. When data is missing, state clearly what could not be verified; **never delete networks, disable firewalls, open all ports, or skip TLS verification by guesswork**.
