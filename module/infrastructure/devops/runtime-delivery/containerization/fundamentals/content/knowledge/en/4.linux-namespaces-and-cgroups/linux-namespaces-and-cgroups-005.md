# UTS Namespaces and the Scope of Container Hostnames

In the **Isolation Mechanisms Using Linux Namespaces and Cgroups** chapter, a UTS namespace is a Linux kernel mechanism used to isolate certain system identification information between groups of processes. Within the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to understand how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, while also practicing building, distributing, and running images, and managing networking, storage, resources, security, and deployment lifecycles.

When a container has its own hostname, that does not mean the container owns a separate kernel or physical server. The runtime places the container processes inside a UTS namespace. Processes in that namespace see the hostname and NIS domain name assigned to the namespace; processes in other namespaces can see different values.

After this lesson, learners can:

- Explain which system identification information a UTS namespace isolates.
- Distinguish between hostname, NIS domain name, DNS name, and IP address.
- Describe how Docker creates a UTS namespace and configures the hostname when launching a container.
- Inspect the hostname and UTS namespace both from the host and inside the container.
- Recognize the impact when a container shares the UTS namespace with the host.

## 1. What Is a UTS Namespace?

A **UTS namespace** is a type of Linux namespace that isolates two pieces of system identification information:

- **Hostname**, corresponding to the **nodename** field in the information structure provided by the **uname()** system call.
- **NIS domain name**, often shortened to domain name in legacy Linux tools, corresponding to the **domainname** field.

UTS stands for the **utsname** structure used to provide system identification details. When a process invokes tools such as **hostname** or **uname -n**, the kernel returns the value belonging to the UTS namespace the process participates in.

For example, suppose the host has hostname **build-node-01**. A container can have hostname **catalog-api**. When a process inside the container reads the hostname, it sees **catalog-api**; processes on the host still see **build-node-01**.

UTS namespaces do not create separate kernels. Processes in different UTS namespaces still run on the same host Linux kernel. Details such as kernel version and machine architecture are not virtualized by the UTS namespace the way the hostname is.

## 2. Hostname, NIS Domain Name, and DNS Are Different Concepts

These terms often appear together in network configurations, yet serve different roles.

| Concept | Meaning | Example |
|---|---|---|
| Hostname | System name returned by the kernel via UTS information | **catalog-api** |
| NIS domain name | Domain name used in the traditional Network Information Service (NIS) system | **engineering** |
| DNS name | Name within the Domain Name System (DNS) resolution hierarchy | **catalog.internal.example** |
| IP address | Network address used for routing and data transmission | **172.20.0.5** |

A hostname is identification metadata of the system environment. DNS is a system that resolves names into IP addresses or other DNS records. Setting the hostname to **catalog-api** does not automatically create a DNS record allowing other machines to resolve that name.

An NIS domain name is also not a DNS suffix. The **domainname** command on Linux typically displays or modifies the UTS namespace's NIS domain name. Do not infer that **domainname** configures a DNS suffix, DNS search domain, or a DNS zone managed by a server.

Name resolution inside a container also depends on network configuration, **/etc/hosts**, **/etc/resolv.conf**, DNS servers, and the container platform's DNS mechanism. Docker can populate hostname mappings in a container's **/etc/hosts**, yet name resolution across containers still depends on the network and built-in DNS.

Therefore, distinguish between two questions:

- **What hostname does the container identify itself with?** Check the UTS namespace using **hostname** or **uname -n**.
- **Can the container resolve a name to an IP address?** Check DNS configuration, **/etc/hosts**, networking, and name resolution services.

## 3. How Do UTS Namespaces Work?

The Linux kernel associates every process with a set of namespaces. When a process is created in a new UTS namespace, that namespace's hostname and NIS domain name are independent of other namespaces.

Relevant namespace operations include:

- **clone()** can create a new process in a new namespace using the **CLONE_NEWUTS** flag.
- **unshare()** allows a process to detach from its current UTS namespace and join a new one.
- **setns()** allows a sufficiently privileged process to join an existing namespace.
- **sethostname()** and **setdomainname()** modify the hostname or NIS domain name of the UTS namespace the process belongs to, provided the process has the necessary privileges.

Conceptual diagram:

~~~mermaid
flowchart TB
    K["Shared Linux kernel"]
    subgraph U1["UTS namespace A"]
        A1["Host process"]
        A2["Hostname: build-node-01"]
    end
    subgraph U2["UTS namespace B"]
        B1["Container A process"]
        B2["Hostname: catalog-api"]
    end
    subgraph U3["UTS namespace C"]
        C1["Container B process"]
        C2["Hostname: worker"]
    end
    K --- U1
    K --- U2
    K --- U3
~~~

The namespaces in the diagram have separate hostnames yet share the same Linux kernel. A UTS namespace only adjusts the view of UTS identification attributes; it does not isolate PIDs, networking, mounts, users, or IPC. Those scopes are handled by their respective namespace types.

### Hostname Scope Is Namespace-Scoped

A hostname is tied to a UTS namespace, not rigidly tied to a single container by kernel definition. Container runtimes normally create a dedicated UTS namespace per container, though Linux allows multiple processes to share one UTS namespace. If multiple processes share a namespace, they all see the same hostname and NIS domain name of that namespace.

This explains why a process changing the hostname inside a UTS namespace affects other processes sharing that same namespace. Changing the hostname does not impact only the individual process running the command.

## 4. How Docker Sets the Hostname for a Container

When running a Linux container with default settings, Docker creates a dedicated UTS namespace for the container. Docker sets the namespace's hostname upon container creation. If the user does not specify a hostname, Docker normally defaults to using the container ID as the hostname.

You can set the hostname with **--hostname** or its shorthand **-h**:

~~~bash
docker run --rm --hostname catalog-api alpine:3.20 hostname
~~~

Expected output:

~~~text
catalog-api
~~~

The **docker run** command creates a temporary container from the Alpine image, sets the container's hostname to **catalog-api**, runs the **hostname** command, and deletes the container when the command finishes.

You can inspect the hostname in multiple ways:

~~~bash
docker run --rm --hostname catalog-api alpine:3.20 uname -n
docker run --rm --hostname catalog-api alpine:3.20 hostname
~~~

Both commands read the UTS namespace's hostname. **uname -n** displays the nodename from UTS information; **hostname** is a dedicated utility for reading the hostname.

Docker also supports the **--domainname** option to set the container's NIS domain name:

~~~bash
docker run --rm --hostname catalog-api --domainname lab.example alpine:3.20 sh -c 'hostname; domainname'
~~~

In this example, **lab.example** is the NIS domain name configured in the UTS namespace. This does not create a DNS record or configure a DNS search domain.

### Checking Configuration via Docker Inspect

For an existing container, you can view the hostname stored in the container configuration:

~~~bash
docker run -d --name uts-demo --hostname catalog-api alpine:3.20 sleep 3600
docker inspect --format '{{.Config.Hostname}}' uts-demo
docker exec uts-demo hostname
~~~

**docker inspect** displays the hostname configuration stored by Docker for the container. **docker exec** runs a command inside the container to read the hostname value seen by processes at inspection time.

Both sources should match under normal circumstances. If the hostname is modified inside the UTS namespace after the container starts, the runtime value may differ from the initial hostname saved in Docker's configuration. When investigating, distinguish between the configuration at creation time and the current state of the namespace.

## 5. Default UTS Namespace vs. Host-Shared Mode

By default, a container gets its own UTS namespace. Changing the hostname inside that namespace does not alter the host's hostname.

Docker provides the **--uts=host** option so a container uses the Docker Engine host's UTS namespace:

~~~bash
docker run --rm --uts=host alpine:3.20 hostname
~~~

The container in this example sees the hostname of the environment running the Docker Engine. Because the container shares the UTS namespace, the hostname is no longer isolated for that container.

What **host** means depends on where Docker Engine actually runs:

- With Docker Engine installed directly on Linux, the host UTS namespace is that Linux machine's namespace.
- With Docker Desktop on macOS or Windows, the Linux Engine typically runs inside a VM or Linux backend. Consequently, **--uts=host** references the UTS namespace of the Linux environment used by Docker Engine, not the hostname of the macOS or Windows host.

Sharing the UTS namespace is useful in cases where container processes need to see the engine environment's hostname. However, it reduces isolation of system identification metadata. Do not use this mode merely to solve DNS or service-naming issues; configure networking and DNS properly for that purpose.

### Comparing the Two Modes

| Criterion | Dedicated UTS Namespace (Default) | **--uts=host** |
|---|---|---|
| Visible hostname | Container's own hostname | Hostname of the Docker Engine environment |
| Modifying hostname | Affects only the dedicated namespace | Affects the shared host namespace if permitted |
| UTS isolation | Yes | No |
| Custom **--hostname** | Can be set at container creation | Cannot have an independent hostname separate from the host namespace |
| Use case | Most containerized applications | Special cases requiring UTS information shared with the host |

## 6. Permissions to Change Hostname Inside a Container

Reading the hostname normally requires no administrative privileges. Changing the hostname via the **sethostname()** system call requires the **CAP_SYS_ADMIN** capability within the user namespace owning that UTS namespace.

Docker normally sets the hostname when creating the container, so regular applications only need to read the hostname. A container's default capability set does not grant **CAP_SYS_ADMIN**; therefore, attempting to change the hostname from inside the container can fail with **Operation not permitted**.

Example reading the hostname:

~~~bash
docker run --rm --hostname api-dev alpine:3.20 hostname
~~~

If attempting to modify the hostname from inside a container lacking sufficient privileges:

~~~bash
docker run --rm --hostname api-dev alpine:3.20 sh -c 'hostname changed-name'
~~~

The command can be rejected because the container lacks the required capability. This is privilege enforcement working as designed, not evidence that the UTS namespace is malfunctioning.

Do not grant **--privileged** or add **CAP_SYS_ADMIN** just to change the hostname. That capability is very broad and can significantly weaken security boundaries. Set the hostname via **--hostname** or the orchestrator's equivalent setting when creating the container.

## 7. Observing UTS Namespaces on Linux

Linux exposes namespace information via **/proc**. The link **/proc/<pid>/ns/uts** points to the UTS namespace a process participates in. The displayed value usually takes the form **uts:[402653xxxx]**; the number inside is the kernel inode identifying the namespace.

On a Linux host, check the current shell's namespace:

~~~bash
readlink /proc/self/ns/uts
hostname
uname -n
~~~

Run a container with its own UTS namespace and inspect its namespace:

~~~bash
docker run --rm alpine:3.20 sh -c 'readlink /proc/self/ns/uts; hostname; uname -n'
~~~

If the container uses its own UTS namespace, the namespace identifier will typically differ from the host shell's UTS namespace. Do not rely solely on inode numbers across restarts, as namespaces can be freed and inodes reused.

For a running container:

~~~bash
docker run -d --name uts-observe --hostname observe-node alpine:3.20 sleep 3600
docker exec uts-observe readlink /proc/self/ns/uts
docker exec uts-observe hostname
docker rm -f uts-observe
~~~

The **docker exec** command runs within the container's namespace environment. When the container is removed, its process and dedicated UTS namespace are freed once no processes reference them.

### Creating a Test UTS Namespace with unshare

On Linux, the **unshare** tool from the util-linux package can create a new UTS namespace to observe the kernel mechanism directly:

~~~bash
sudo unshare --uts --fork sh -c 'hostname uts-lab; hostname; uname -n'
hostname
~~~

The first command runs a shell in a new UTS namespace, sets the hostname to **uts-lab**, and reads it back. The second command runs after the test shell exits and shows the original namespace's hostname. The original hostname remains unchanged.

Creating namespaces and changing the hostname require appropriate privileges. On systems restricting user namespaces or enforcing stricter security policies, the command may not be permitted.

## 8. UTS Namespaces Do Not Replace Network Namespaces or DNS

UTS namespaces and network namespaces solve two different problems:

- A UTS namespace isolates the hostname and NIS domain name.
- A network namespace isolates the network view such as network devices, IP addresses, routing tables, sockets, and other network resources.

A container can have hostname **catalog-api** yet still be unresolvable by another container if DNS or network settings do not provide a corresponding record.

In Docker, a user-defined bridge network provides built-in DNS so containers on the same network can find one another by container name or configured alias. This is a network-layer discovery feature provided by Docker; it is not an automatic function of the UTS namespace.

Example creating a network and two containers:

~~~bash
docker network create app-net
docker run -d --name catalog --hostname catalog-api --network app-net nginx:alpine
docker run --rm --network app-net busybox:1.36 nslookup catalog
~~~

In this example, **catalog-api** is the hostname inside container **catalog**. The name **catalog** is used by Docker as the container name on the user-defined network so built-in DNS can resolve it. Both names can match if the operator chooses, yet they play two distinct roles.

If services need a stable name to reach each other, configure an appropriate service name or network alias. Do not simply change the hostname and assume external DNS will update automatically.

## 9. UTS Namespaces in the Container Lifecycle

The UTS namespace is configured when the runtime creates a container. The hostname is part of the runtime environment's identification config and should be managed alongside other deployment settings.

A typical lifecycle:

1. The operator or orchestrator chooses the desired hostname.
2. Docker receives the setting via **--hostname** or an equivalent configuration.
3. The runtime creates a dedicated UTS namespace and sets the hostname for that namespace.
4. Processes inside the container read the hostname via **hostname**, **uname -n**, or system APIs.
5. When the container is removed, the dedicated UTS namespace is reclaimed once no processes use it.
6. A newly created container may receive a new hostname even if the application image matches the previous version.

Hostnames typically support logging, diagnostics, and internal process identification. In multi-replica deployments, do not treat the hostname as a durable application identifier. Containers can be replaced, hostnames can change, and IP addresses can be reassigned.

If a stable service identity is needed, use service discovery, internal DNS, orchestrator service names, or a separately managed application identifier.

## 10. Practice: Comparing Host and Container Hostnames

The goal is to observe the host's hostname, a container's dedicated hostname, and the hostname when sharing the UTS namespace.

### Step 1: View the Hostname on the Host

On Linux:

~~~bash
hostname
uname -n
readlink /proc/self/ns/uts
~~~

Record the hostname and UTS namespace identifier of your current shell.

### Step 2: Create Two Containers with Different Hostnames

~~~bash
docker run -d --name uts-a --hostname api-a alpine:3.20 sleep 3600
docker run -d --name uts-b --hostname worker-b alpine:3.20 sleep 3600
~~~

Read the hostnames and namespaces:

~~~bash
docker exec uts-a hostname
docker exec uts-b hostname
docker exec uts-a readlink /proc/self/ns/uts
docker exec uts-b readlink /proc/self/ns/uts
~~~

The two containers have different hostnames and normally have separate UTS namespaces. Sharing the same Alpine image does not make the hostname a shared value, because the hostname belongs to runtime configuration and the UTS namespace.

### Step 3: Run a Container Sharing the Host UTS Namespace

On Linux Docker Engine:

~~~bash
docker run --rm --uts=host alpine:3.20 hostname
~~~

Compare the result with the host's hostname from Step 1. If using Docker Desktop, the observed hostname is that of the Linux VM/backend environment running Docker Engine.

### Step 4: Clean Up

~~~bash
docker rm -f uts-a uts-b
~~~

This removes both test containers. There is no need to delete the Alpine image if it is still needed for other exercises.

## 11. Common Misconceptions

**"Each container has its own kernel because it has its own hostname."** A separate hostname only shows that processes see a different UTS namespace. Linux containers still share the engine environment's common Linux kernel.

**"Hostname is the same as DNS name."** A hostname is an identifier within the UTS namespace. DNS names are resolved by the DNS system and network configuration; changing a hostname does not automatically create a DNS record.

**"NIS domain name is the DNS domain suffix."** The NIS domain name is a separate attribute belonging to the UTS namespace and does not equate to a DNS search domain or DNS domain name.

**"Changing the hostname inside a container changes the host's hostname."** With the default dedicated UTS namespace, changes apply only to the container's namespace. With **--uts=host**, the container shares the host namespace and that boundary is removed.

**"UTS namespaces isolate all operating system information."** A UTS namespace isolates the hostname and NIS domain name. Kernel release, kernel version, and machine architecture still reflect the shared kernel.

**"A container's hostname determines its IP address."** IP addresses are managed by network namespaces and network configuration. A hostname does not allocate or change an IP address.

**"Granting privileged mode is the right way to change the hostname."** Docker lets you configure the hostname when creating a container. Granting broad special privileges just to change an identifier is unnecessary.

## 12. Check Your Understanding

Explain or work through the following scenarios:

1. A host has hostname **node-01**, container A has hostname **api-a**, and container B has hostname **worker-b**. Why can three processes see three different hostname values even while using the same Linux kernel?
2. Two containers share a single UTS namespace. If one process changes the hostname to **batch-node**, what value will the remaining processes in the namespace see?
3. A container has hostname **catalog-api** yet cannot resolve the name **catalog-db**. Which components beyond the UTS namespace need to be checked?
4. Why can **uname -n** inside a container differ from the host's hostname while **uname -r** still displays the same kernel release?
5. When running **docker run --uts=host**, what environment can the word **host** refer to on Docker Desktop?
6. Why does Docker configure the hostname at container creation time by default rather than requiring applications to change the hostname themselves at startup?
7. Describe how to inspect a UTS namespace using **/proc/self/ns/uts** and explain why the inode number is not a permanent identifier across all runs.

## 13. Key Takeaways

- A UTS namespace is a Linux mechanism that isolates the hostname and NIS domain name between groups of processes.
- Hostname belongs to the UTS namespace; it is not a DNS name and does not determine IP addresses.
- Docker normally creates a dedicated UTS namespace for Linux containers and allows configuring the hostname via **--hostname** or the NIS domain name via **--domainname**.
- **--uts=host** causes a container to share the Docker Engine environment's UTS namespace. On Docker Desktop, that environment is typically the Linux VM/backend.
- Modifying the hostname requires the **CAP_SYS_ADMIN** capability in the user namespace owning the UTS namespace. Default container capability sets do not normally grant this capability.
- UTS namespaces handle only system identification metadata. Network namespaces, DNS, PIDs, mounts, and cgroups handle other isolation scopes.
