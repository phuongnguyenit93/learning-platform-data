# Connecting from an Application Server to a Docker or Capella Environment

## Lesson Objectives

In a **Spring Data Couchbase** system, a Java application wishing to use **document mapping**, **CouchbaseRepository**, **CouchbaseTemplate**, or **SQL++** queries must first be able to connect to Couchbase Server. Only after establishing connectivity can you verify buckets/scopes/collections, indexes, TTL, CAS, transactions, consistency levels, and reactive APIs. Many cases where "the app starts up, yet repositories time out" are issues of **networking, advertised node addresses, DNS, TLS, or access permissions**, not mapping bugs.

This lesson in the **Environment** chapter guides you through connecting from the **application host** to two environment groups:

1. **Couchbase Server running in Docker**: the application runs on the host machine, in a container on the same network, or on a different machine.
2. **Couchbase Capella**: the application accesses the cluster over a public/TLS endpoint with an IP allowlist, or private connectivity once infrastructure is configured.

After this lesson, you will be able to:

- Choose the right **connection string** for where the application runs, avoiding `localhost` in the wrong context.
- Distinguish between the **bootstrap address** and **node/service addresses** discovered by the SDK after bootstrapping.
- Understand KV, admin, and Query ports; recognize when **alternate addresses** are required due to Docker NAT/port mapping.
- Configure Spring Boot/Spring Data Couchbase using environment variables and a least-privilege account.
- Set up **`couchbases://`, TLS, DNS SRV, IP allowlists, and cluster access credentials** with Capella.
- Run separate **KV** and **SQL++** smoke tests and diagnose errors by layer: network/TLS/authentication/authorization/services.
- Recognize the limits of a single-node lab and design a connection topology suited for production.

> **Safety:** The commands in this lesson are examples for learners to run in environments they manage. Never expose a test Couchbase container's admin/KV/Query ports directly to the Internet, never use admin passwords as runtime secrets, and never disable TLS verification to work around certificate errors. With Capella, copy the exact endpoint from **Connect → SDK** instead of guessing domain names.

## 1. Connection Model: Where Does the Application Run?

```mermaid
flowchart TB
  subgraph LOCAL["Development machine"]
    APP_HOST["Spring Boot on host"]
    DKR["Docker Engine"]
    CB["Couchbase Server container"]
    APP_DKR["Spring Boot container on same Docker network"]
    APP_HOST -->|"couchbase://127.0.0.1"| DKR
    APP_DKR -->|"couchbase://couchbase (service DNS)"| CB
    DKR -->|"publish 8091/8093/11210"| CB
  end
  REMOTE["App on another machine/VM"] -->|"DNS/IP + firewall + advertised nodes"| CB
  CLOUD_APP["Spring Boot on learning machine / cloud runtime"] -->|"couchbases:// + DNS SRV + TLS"| CAPELLA["Couchbase Capella"]
```

**Important:** `127.0.0.1` and `localhost` always point to the **network environment where the application process itself is running**. `localhost` inside a Spring Boot container is not the neighboring Couchbase container. `localhost` on VM A is not VM B either. Never copy a connection string between environments without checking the topology.

### 1.1. Quick Decision Table

| Where Does the App Run? | Where Is Couchbase? | Initial Connection String | Additional Checks Required |
| --- | --- | --- | --- |
| Java/Spring Boot running **directly on the host** | Couchbase container publishing ports to host | `couchbase://127.0.0.1` | Port mappings 8091/11210/8093; whether SDK-discovered node addresses are reachable. |
| Spring Boot container on the same **user-defined Docker network** | Another Couchbase container on that network | `couchbase://couchbase` (Docker service/container name on the network) | Docker DNS, internal ports, and cluster advertised addresses; **do not** use arbitrary host ports. |
| Java/Spring Boot on **another machine** | Docker host or self-managed cluster | `couchbase://cb-host.internal.example` inside a trusted internal network | Firewall, routing, all nodes/services, external/alternate addresses; consider TLS. |
| Java/Spring Boot on a learning machine | Capella public endpoint | `couchbases://cb.<capella-provided-endpoint>` | Public outbound IP in allowlist, DNS SRV, TLS, and cluster credentials. |
| App and Capella in the same cloud/VPC with private connectivity configured | Capella via private endpoint | **Connection string provided by Capella for private mode** | Private DNS, matching routes/VPC peering/PrivateLink, security, and RBAC; do not infer from the public endpoint. |

**The connection string is a seed, not a list of all sockets.** The Java SDK uses the initial address to bootstrap and then receives topology details, locating KV nodes, Query nodes, and their corresponding addresses/ports. Therefore, **opening the Web Console** or **TCP 8091** does not prove the SDK can connect to KV 11210 or Query 8093.

Sources: [Java SDK — Managing Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html) and [Couchbase Server — Connectivity / Alternate Addresses](https://docs.couchbase.com/server/current/learn/clusters-and-availability/connectivity.html).

## 2. Three Layers That Must Work Together

| Layer | What Must Be Right | Example Errors |
| --- | --- | --- |
| **Network connectivity** | DNS/IP, routes, NAT, TCP ports, firewalls, SDK-discovered node addresses | `UnknownHostException`, bootstrap timeout, connection refused. |
| **Security** | `couchbase://` vs. `couchbases://`, trusted CA, certificate hostname match, username/password or supported auth | `SSLHandshakeException`, authentication failure, access denied. |
| **Resources & operations** | Bucket/scope/collection, Data/Query/Index Services, RBAC, online indexes, consistency | `BucketNotFound`, `CollectionNotFound`, `No index available`, query 403. |

`CouchbaseTemplate`, synchronous repositories, and reactive APIs all depend on these same layers. **Reactive does not have a separate connection string**; the programming model changes, yet the SDK must still establish connections and actual operations still need matching services and roles.

### 2.1. Common Ports

| Function | Non-TLS in Lab | TLS (when supported by Server/edition and configured) |
| --- | --- | --- |
| Admin / HTTP bootstrap | **8091** | **18091** |
| KV / Data Service | **11210** | **11207** |
| SQL++ Query Service | **8093** | **18093** |

These are common default ports, **not** the entire set of cluster ports. Service configuration, NAT, published ports, and connection methods can vary. For Capella, follow the **Connect → SDK** instructions and the service's DNS SRV records; **do not** attempt to reach a Web Console on 8091 as if it were a self-managed Docker container.

Source: [Couchbase Server — Required Ports](https://docs.couchbase.com/server/current/install/install-ports.html).

## 3. Case A: Spring Boot Running on Host, Couchbase in Docker

### 3.1. Starting the Local Container

If Couchbase is not already running and you are allowed to set up a lab, for example:

```bash
docker run -d --name cb-connect-lab -p 127.0.0.1:8091:8091 -p 127.0.0.1:8093:8093 -p 127.0.0.1:11210:11210 -v cb-connect-data:/opt/couchbase/var couchbase/server:community-8.0.1
```

- `--name cb-connect-lab` names the container for checking logs and status.
- The three `-p` mappings let the host machine access admin, SQL++, and KV over loopback.
- The named volume `cb-connect-data` preserves data across container stop/start or recreation using the same volume.
- The `community-8.0.1` tag is a **fixed practice example**, not a claim that this version is always the production choice. Verify lifecycle and feature support before deploying.

If another Couchbase container from a previous lesson already occupies these ports, **do not create a second conflicting container**. You can use the running cluster and skip `docker run`.

Verify:

```bash
docker ps --filter name=cb-connect-lab
docker logs --tail 100 cb-connect-lab
docker port cb-connect-lab
```

Once the container starts, open **http://127.0.0.1:8091** to run **Setup New Cluster**, enable **Data + Query + Index**, and create bucket `training`, scope `commerce`, and collection `orders`. Create a dedicated application account; do not use the admin account in Spring Boot.

### 3.2. Connecting from a Java Process on the Host

Initial connection string:

```text
couchbase://127.0.0.1
```

In `application.yml`:

```yaml
spring:
  couchbase:
    connection-string: ${CB_CONNECTION_STRING}
    username: ${CB_USERNAME}
    password: ${CB_PASSWORD}
  data:
    couchbase:
      bucket-name: ${CB_BUCKET_NAME:training}
```

Example **environment variable values on the learning machine**:

```text
CB_CONNECTION_STRING=couchbase://127.0.0.1
CB_USERNAME=training-app
CB_PASSWORD=<assigned app user password; never commit to Git>
CB_BUCKET_NAME=training
```

**Note on secrets:** The block above illustrates variable names, not an `.env` file to commit. Store passwords in a secret manager, unshared IDE run configuration, or terminal environment variables. Avoid echoing passwords in CI logs.

### 3.3. Checking Ports Before Running Spring Boot

On Windows PowerShell:

```powershell
Test-NetConnection -ComputerName 127.0.0.1 -Port 8091
Test-NetConnection -ComputerName 127.0.0.1 -Port 11210
Test-NetConnection -ComputerName 127.0.0.1 -Port 8093
```

On Linux/macOS with `nc`:

```bash
nc -vz 127.0.0.1 8091
nc -vz 127.0.0.1 11210
nc -vz 127.0.0.1 8093
```

A **successful TCP check** only proves that a listener is bound and reachable over the network; it does **not** prove the service is ready or authentication will succeed. Also verify the KV/Query smoke tests in Section 7.

> If Spring Boot connects during bootstrap yet KV/SQL++ operations time out, do not simply increase timeouts. Check the **addresses/ports advertised by the cluster** in its topology. With a container behind NAT, the SDK may see internal IPs unreachable from the host. Section 5 covers alternate addresses.

## 4. Case B: Spring Boot Running in Another Container

### 4.1. Two Containers on the Same Docker Network

The easiest setup to manage places Spring Boot and Couchbase on the same **user-defined bridge network** or the same **Docker Compose** network. The service name `couchbase` is resolved by Docker DNS within that network.

Example **topology description** for a Compose setup (your project's application image must already exist; this is not a runnable command as-is without building the app):

```yaml
name: couchbase-app-lab
services:
  couchbase:
    image: couchbase/server:community-8.0.1
    ports:
      - "127.0.0.1:8091:8091"
      - "127.0.0.1:8093:8093"
      - "127.0.0.1:11210:11210"
    volumes:
      - couchbase-data:/opt/couchbase/var

  app:
    image: my-spring-app:dev
    environment:
      CB_CONNECTION_STRING: couchbase://couchbase
      CB_USERNAME: training-app
      CB_PASSWORD: ${CB_PASSWORD:?Set CB_PASSWORD outside Compose}
      CB_BUCKET_NAME: training
    depends_on:
      - couchbase

volumes:
  couchbase-data:
```

For the **app container**, `couchbase://couchbase` uses the **internal ports** of the `couchbase` service; do not use `127.0.0.1` unless Couchbase shares the same network namespace (which is not the case here). The `127.0.0.1:...` mappings in the example are for the **host** to open the UI; two containers on the same Compose network talk to each other without relying on host-published ports.

**Two things not to confuse:**

1. `depends_on` only orders container startup; it **does not wait for Couchbase cluster Setup New Cluster completion, bucket readiness, or online indexes**. The application needs bounded readiness/retry handling.
2. Docker DNS resolving `couchbase` **does not guarantee** the Server advertises the same hostname to the SDK. With certain node initialization setups, Couchbase advertises another internal name/IP. Inspect the topology received by the Java SDK and the actual connection paths; you may need to configure hostnames/alternate addresses for your deployment.

To test DNS inside the app container (if the image includes the command), you can run `getent hosts couchbase`; for minimal images lacking `getent`, use a diagnostic container on the same network instead of modifying the production image.

### 4.2. If the App Is in a Container and Couchbase Is Published to the Host

In Docker Desktop, the special hostname `host.docker.internal` typically resolves from a container to the host machine. On Linux Docker Engine, it requires support and appropriate host-gateway configuration. **That only reaches the host**, and does not automatically fix addresses advertised by Couchbase after bootstrap.

Prefer a **shared Compose network** when both containers belong to the same project; do not casually use `couchbase://host.docker.internal` just because the host Web Console opens. In multi-node deployments, a cleaner choice is usually providing internal DNS names reachable by **all Couchbase nodes** and app containers alike.

## 5. Case C: App on Another Machine, Couchbase Server Behind Docker/NAT

Suppose Spring Boot runs on a VM with a different address from the Docker host. `couchbase://127.0.0.1` is wrong here because it points to the application VM itself. Use the **DNS/IP assigned to Couchbase** and ensure bidirectional network routing per your infrastructure design.

### 5.1. Do Not Turn Lab Loopback Ports into Internet Ports

The Docker command in Section 3 binds to `127.0.0.1`, so **another machine cannot reach it** via the Docker host's IP. Never change it to `-p 0.0.0.0:8091:8091` and expose every port to the Internet just for a "quick test."

For enterprise environments:

- Use a **VPC/VPN/private network** or an administrator-approved network solution.
- Apply firewalls/ACLs allowing only the **application servers** and only the required service ports.
- Use TLS when traffic crosses networks that are not fully trusted, with a **supporting Server/edition** and valid certificates.
- Every cluster node must have a DNS name/address that the application can resolve and reach; a single bootstrap IP is insufficient if other nodes advertise internal addresses.
- Do not use the Web Console 8091/18091 as a general gateway for all data traffic; the SDK connects directly to KV/Query nodes as needed.

### 5.2. Alternate Addresses and Custom Ports

In Docker/Kubernetes/multi-network clusters, Couchbase Server may advertise an **internal address** (such as a Docker bridge IP) with no route from an external app server. Couchbase Server supports **alternate/external addresses** so a node can publish an additional hostname/ports for external networks.

Each node must be configured to match real routers/NAT according to official guides:

- [Couchbase — Connectivity and Alternate Addresses](https://docs.couchbase.com/server/current/learn/clusters-and-availability/connectivity.html).
- [`couchbase-cli setting-alternate-address`](https://docs.couchbase.com/server/current/cli/cbcli/couchbase-cli-setting-alternate-address.html).
- [Java SDK — Alternate Addresses and Custom Ports](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html).

**There is no single `setting-alternate-address` command that fits every lab.** The external hostname and port numbers must match real networking, DNS, firewalls, and **per-node** mappings. Assigning random IPs or arbitrarily changing advertised node addresses in a shared environment can break other clients.

The Java SDK usually selects `default` or `external` automatically when the cluster publishes both. If auto-detection does not fit and the **Server has alternate addresses properly configured**, you can test a connection string like:

```text
couchbase://cb-public.internal.example?io.networkResolution=external
```

Or for a client inside the cluster's own internal network:

```text
couchbase://cb-node.internal.example?io.networkResolution=default
```

These two options are **troubleshooting examples**, not defaults to apply everywhere. They cannot fix a cluster that has not published external addresses or a firewall blocking traffic. When using custom KV/manager ports, specify the exact port in the connection string matching the Server's advertised mapping.

## 6. Case D: Connecting Spring Boot to Couchbase Capella

Capella is managed Couchbase. The standard connection path differs from a Docker lab because it requires **TLS**, **cluster credentials**, an **IP allowlist**, and **DNS SRV** using the Capella-provided endpoint.

### 6.1. Steps in the Capella Console

1. Open your project's **Capella Operational Cluster** and go to **Connect → SDK**.
2. Copy the exact **Public Connection String** (or private connection string if private connectivity is configured in your infrastructure).
3. Create or select dedicated **Cluster Access Credentials** for the application. This is a data-access user, **distinct** from your Capella console login account. Grant only permissions needed for the buckets/scopes/collections the app uses.
4. Under **Settings → Allowed IP Addresses**, add the **public egress IP** that Capella sees from the **application server** or NAT gateway. You can set an expiration for temporary test IPs.
5. Wait for the IP entry status to become **Active**; newly added IPs may not take effect immediately. Verify firewall/outbound policies for TCP/TLS ports needed by SDK services.
6. Confirm the bucket, scope, and collection exist and the user has permissions. Choose a Java SDK/Spring Data version compatible with Capella per current docs.
7. Do not confuse the **admin browser's public IP** with the **application server's outbound public IP**: cloud setups often route traffic through a NAT gateway, proxy, or multiple hosts with different egress IPs.

**Do not use `0.0.0.0/0` as a permanent configuration.** Capella lets you allow access from any IP, yet the vendor does not recommend it for production. Keep IP ranges as narrow as possible, set expiration when appropriate, and avoid storing credentials in shared places.

Sources: [Capella — Connect to Your Cluster](https://docs.couchbase.com/cloud/get-started/connect.html) and [Configure Allowed IP Addresses](https://docs.couchbase.com/cloud/clusters/allow-ip-address.html).

### 6.2. Connection String and TLS

Format pattern for recognition (the real domain must come from the Capella Console):

```text
couchbases://cb.<actual-endpoint-provided-by-capella>.cloud.couchbase.com
```

The trailing **s** in `couchbases://` enables **TLS** for the client. **Do not replace it with `couchbase://`** or pass a raw IP to work around DNS issues. Capella provides an endpoint with DNS SRV so the SDK discovers nodes/ports; modern Java SDKs support DNS SRV by default when the connection string has **a single hostname without a port**.

Modern Java SDKs **bundle Capella's standard root CAs**, so typically you **do not** have to download a certificate and embed it into your project just for TLS. For special setups, custom CAs, or corporate proxies intercepting/re-signing TLS certificates, address the **actual trust chain**; never disable certificate verification.

See [Java SDK — Managing Connections (TLS, DNS SRV)](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html) and [Capella — Security Certificates](https://docs.couchbase.com/cloud/security/security-certificates.html).

### 6.3. Configuring the Application for Capella Without Changing Source Code

Keep the same `application.yml` with placeholders and set different environment variables per deployment:

```yaml
spring:
  couchbase:
    connection-string: ${CB_CONNECTION_STRING}
    username: ${CB_USERNAME}
    password: ${CB_PASSWORD}
  data:
    couchbase:
      bucket-name: ${CB_BUCKET_NAME}
```

Example values **containing no real secrets**:

```text
CB_CONNECTION_STRING=<exact string from Capella Connect; starts with couchbases://>
CB_USERNAME=<cluster-access-credential-name>
CB_PASSWORD=<secret-issued-by-Capella-and-stored-in-secret-manager>
CB_BUCKET_NAME=<created-bucket>
```

Spring Data Couchbase is auto-configured when the appropriate starter is declared with the Spring Boot BOM. For reactive apps, you can choose `spring-boot-starter-data-couchbase-reactive`; TLS/DNS/RBAC still depend on the same SDK and Server requirements.

**Never hardcode certificates, usernames, or passwords inside Java classes.** For Kubernetes/cloud deployments, use a Secret Manager or Kubernetes Secrets per your organization's security policy, and avoid logging sensitive environment variables.

### 6.4. DNS SRV and Domain Checks

On a machine with `dig`:

```bash
# Replace <capella-host> with the actual hostname, without "couchbases://".
dig SRV _couchbases._tcp.<capella-host>
```

On Windows PowerShell:

```powershell
Resolve-DnsName -Type SRV "_couchbases._tcp.<capella-host>"
```

**Expected:** SRV records pointing to target nodes and TLS ports, along with IPv4 DNS A records resolvable and reachable from the application's network. For current Capella public endpoints, docs require **IPv4** support in the environment; IPv6-only connectivity may not be supported. If a corporate DNS resolver fails to return SRV records properly, the SDK can fall back and then time out; test from the **application server itself**, not only from a laptop.

Do not copy host/port values from a different Capella cluster. Endpoints, nodes, and DNS can change over a cluster's lifecycle; the SDK should use the service-provided connection string.

### 6.5. Public or Private Connectivity?

**Public endpoint + allowlist** works well for small development labs as long as your organization permits it and clients use TLS. For production cloud apps, consider **VPC peering/PrivateLink or private connectivity** supported by Capella and your cloud provider to reduce public internet exposure and latency.

In private mode, the DNS path, routing, and endpoints used by the application must match that private configuration; **do not** take a public connection string expecting it to traverse a private VPC automatically. Deploy the app in a cloud region close to Capella to reduce latency, and verify IP/security policies specific to that connectivity mode.

## 7. Connection Smoke Test with Spring Boot and the Java SDK

### 7.1. Starter Dependency

In `build.gradle`, when the project uses the appropriate Spring Boot plugin/BOM:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
}
```

If business logic requires reactive, use the reactive starter and check the available Spring Boot–Spring Data Couchbase–Java SDK combination. **Choosing the right dependency cannot substitute for DNS, firewall, TLS, or RBAC requirements**.

### 7.2. Testing a KV Read

The complete Java example below runs when Spring Boot starts; the `Cluster` bean is auto-configured by Boot from `spring.couchbase.*`. Place the file in your application's root package so Spring Boot scans it. Assume bucket `training`, scope `commerce`, collection `orders`, and document `order::demo-1001` already exist; if the document does not exist, `exists = false` is **not itself a connection error**.

```java
package com.example.couchbaseconnect;

import com.couchbase.client.java.Cluster;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

import java.time.Duration;

@SpringBootApplication
public class CouchbaseConnectApplication {

    public static void main(String[] args) {
        SpringApplication.run(CouchbaseConnectApplication.class, args);
    }

    @Bean
    CommandLineRunner checkKv(
            Cluster cluster,
            @Value("${spring.data.couchbase.bucket-name}") String bucketName) {
        return args -> {
            var bucket = cluster.bucket(bucketName);
            bucket.waitUntilReady(Duration.ofSeconds(30));
            var orders = bucket.scope("commerce").collection("orders");

            var result = orders.exists("order::demo-1001");
            System.out.println("KV CONNECTION OK; sample exists = " +
                    result.exists());
        };
    }
}
```

**Reading the output properly:**

- Prints `KV CONNECTION OK` and `exists = true`: authenticated, found the bucket/collection, and read metadata for the sample key.
- Prints `KV CONNECTION OK` yet `exists = false`: the KV path is likely healthy, while that key is absent in the collection; verify seed data, ID, and environment.
- Times out at `waitUntilReady` or `exists`: check network/topology/SSL/service health/timeouts.
- `AuthenticationFailureException` or insufficient privileges: check credentials and KV roles before changing the connection string.

**Recommendation:** use the Spring Boot-managed `Cluster`; do not create a new `Cluster.connect(...)` on **every request**. The SDK manages connection pools and I/O resources; repeatedly opening clusters is slow and inflates connection counts. If you ever create a cluster manually outside Spring Boot, `disconnect` it on shutdown.

### 7.3. Independent SQL++ Smoke Test

Once KV passes, run a simple read query **with an account holding Query Select permission** to also verify the Query Service and permissions:

```java
var rows = cluster.query(
    "SELECT META(o).id AS docId, o.status " +
    "FROM `training`.`commerce`.`orders` AS o " +
    "USE KEYS $keys",
    com.couchbase.client.java.query.QueryOptions.queryOptions()
        .parameters(
            com.couchbase.client.java.json.JsonObject.create()
                .put("keys", java.util.List.of("order::demo-1001"))
        )
).rowsAsObject();

System.out.println("SQL++ result rows: " + rows.size());
```

The snippet above runs inside a method that already has `Cluster cluster` (not a standalone Java class). A `USE KEYS` query does not depend on a secondary index; thus it separates the **Query path and RBAC** from missing-index errors. Once it succeeds, run a `WHERE status = "NEW"` query and `EXPLAIN` to verify the **Index Service and matching index**.

**KV success does not prove SQL++ is ready.** KV **Data Reader/Writer** roles do not automatically grant **Query Select**; certain editions (such as Community) also restrict roles. Verify permissions against your actual version/edition and never grant admin to runtime accounts just to make queries work.

### 7.4. Testing Connectivity Without Writing Data

Both `exists` and `SELECT ... USE KEYS` above are **read-only**. They are safer for connection smoke tests than `UPSERT`-ing a fixed document into production.

If you need to test **Data Writer** permissions and CAS, do so separately in staging using random keys, short TTLs, and controlled cleanup. Multi-document transactions require appropriate topology/replicas/SDK and transaction metadata permissions; do not treat these two smoke tests as proof that every feature is ready.

## 8. Verification Workflow from the Application Host

Follow this order to isolate failures. Checks should run **where the application actually executes** (host, container, or VM/cloud runtime), not just on an administrator's laptop.

```mermaid
flowchart TD
  A["1. Identify where app runs + endpoint"]
  B["2. DNS/SRV + TCP to nodes/ports"]
  C["3. TLS, certificates, Capella allowed IP"]
  D["4. Authenticate cluster credentials"]
  E["5. Bucket/collection + KV exists"]
  F["6. Query Service + Query Select"]
  G["7. Index + EXPLAIN + business check"]
  H["READY for test environment"]
  A --> B --> C --> D --> E --> F --> G --> H
```

### 8.1. Network Level

- **Docker host:** `docker ps`, `docker port`, ports 8091/11210/8093, Web Console 8091; for an app container, check service-name DNS and the Docker network.
- **Separate VM:** node DNS, firewall between VM and Docker host, TLS/service ports; check alternate addresses.
- **Capella:** Public/private connection string from the right source, DNS SRV from the app server, IPv4 egress routing, and Active status on the allowed IP.

If TCP 8091 succeeds while SDK KV times out, check **KV 11210/11207 and node addresses** instead of assuming networking is fine. If KV works while SQL++ times out, check Query 8093/18093, services, and separate query permissions.

### 8.2. TLS and Authentication Level

- Wrong scheme (`couchbase://` vs. `couchbases://`) can cause handshake failures or make the client try the wrong ports.
- Capella uses TLS; modern Java SDKs trust Capella's standard CAs automatically. If `SSLHandshakeException` occurs, check DNS hostname, certificate chain, SSL-inspecting proxies, and the JVM trust store first.
- `401`/authentication failure: check username/password and ensure you use **cluster access credentials**; a Capella Console login account is not automatically a data-access user.
- `403`/authorization failure: the user is valid, yet lacks permissions on the bucket/scope/collection or SQL++ statement being executed. This is not a TCP/TLS error.

### 8.3. Resource and Performance Level

- `BucketNotFound`/`CollectionNotFound`: wrong bucket/scope/collection name, creation not yet propagated, or missing permissions.
- KV works, attribute queries fail: Query/Index Services, secondary index, query consistency, or Spring Data's `_class` metadata.
- SQL++ query runs slowly: inspect `EXPLAIN`, indexes, network latency, cluster load, and appropriate timeouts. Do not force `timeout = 5m` on every API without finding the root cause.
- SDK times out when app and Capella sit in distant geographic regions: check RTT latency, network egress/proxies, follow guidance to co-locate the app near the cluster, and tune timeouts **based on measurements**.

## 9. Practical Troubleshooting Table

| Symptom | Common Cause | How to Investigate |
| --- | --- | --- |
| Spring Boot on host connects to Docker fine; same config inside container fails | `localhost` inside the container points to the container itself. | Use the service name on the same Docker network; verify DNS and advertised addresses. |
| 8091 opens, yet `waitUntilReady` times out | KV/Query ports not exposed or SDK receives an unreachable bridge IP. | Check Docker port publishing, SDK topology, and alternate addresses. |
| Docker host ports changed, SDK still hits default ports | Server advertises internal service ports; NAT lacks matching alternate port mappings. | Configure alternate addresses/ports on both Server and client; inspect per node. |
| App on another VM cannot reach Docker lab | Docker ports bound only to `127.0.0.1`, unreachable from other VMs. | Design private networking, firewall + TLS; do not expose admin ports to the Internet. |
| Capella DNS bootstrap fails | Using IP instead of hostname, DNS SRV not returning, or corporate resolver blocking. | Copy hostname from Capella; test `_couchbases._tcp` from the app server. |
| Capella still times out even after creating credentials | Server's egress IP is not in Allowed IP list or entry is Pending/Expired. | Check public NAT egress IP and allowlist status in Capella. |
| Capella `SSLHandshakeException` | Wrong scheme, CA/trust store/MITM proxy, certificate hostname mismatch. | Use `couchbases://`; inspect CA and proxy, never disable validation. |
| SDK reports authentication failure | Wrong credentials or using Console account instead of cluster access user. | Check username, secret, and cluster scope; rotate via secret manager. |
| KV PASS, yet `findByStatus` gets 403 | Missing Query Select, or edition/tier/role unsupported. | Check SQL++ RBAC; never grant Admin to runtime. |
| KV PASS and SQL++ `USE KEYS` PASS, yet `WHERE status` fails | Missing index, Index Service not online, or predicate mismatch. | Inspect indexes, `EXPLAIN`, and actual Spring Data query. |
| Spring Data repository query returns empty while manual query sees documents | Wrong `@Scope`/`@Collection` mapping, `_class` metadata, or consistency. | Save an entity via the repository and inspect both the document and generated SQL++. |
| Reactive API times out under load while single calls succeed | Pool, network RTT, Query service, backpressure, scheduler, or timeouts. | Check metrics/logs and load tests; do not swap Server versions by guesswork. |

**Troubleshooting discipline:** change only one configuration layer at a time, and capture logs with timestamps, SDK version, Server/Capella version, topology, and endpoints without secrets. Never log full connection URIs containing usernames/passwords (secrets should not be in URIs anyway) and never paste Capella credential screenshots into shared docs.

## 10. Deployment and Operations: What to Keep Stable

### 10.1. One Managed Cluster Client, Never Per-Request

Spring Boot auto-configures `Cluster` along with templates and repositories. Reuse the Spring-managed lifecycle; calling `Cluster.connect` inside each controller method or building a new `ClusterEnvironment` per request spikes connection counts and hurts performance. On application shutdown, let Spring/the SDK close resources cleanly through the lifecycle.

### 10.2. Secret Rotation and Configuration

Use `CB_CONNECTION_STRING`, `CB_USERNAME`, `CB_PASSWORD`, and `CB_BUCKET_NAME` or your organization's configuration/secret management solution. Separate configurations across **local Docker**, **staging Capella**, and **production Capella**; never commit passwords or certificate private keys to Git. When rotating secrets, plan rollout/reconnect behavior and verify updated user/role assignments.

### 10.3. Health Checks Are Not a Blanket `ping`

An application health endpoint can verify basic connectivity, yet it **does not need** to insert a document or run a heavy SQL++ query on every health probe. Layer readiness checks:

- **Cluster/bucket connectivity:** `waitUntilReady` or an SDK-appropriate health indicator.
- **KV access:** a lightweight `exists`/`get` read on the expected collection, if permission verification at startup/deploy is genuinely required.
- **SQL++ readiness:** a small query with Query Select and Index Service when the app relies on derived queries.
- **Business readiness:** confirm migrations/indexes are online before taking real traffic.

During an outage, avoid infinite aggressive retries that amplify cluster load. Design bounded retries with backoff and actionable diagnostic logging.

### 10.4. Deployment Placement and Consistency

Place the application and Couchbase/Capella close together in network/cloud region to reduce latency and egress costs. KV CAS, TTL, durability, and transactions are **not automatically guaranteed** solely by a successful connection; verify SDK/Server versions, replicas/quorum, index consistency, and operation-specific permissions.

## 11. Practice Exercises

### Exercise 1 — Wrong `localhost`

A Spring Boot application connects to Docker from the host using `couchbase://127.0.0.1`. When packaged as a container alongside Couchbase in Compose, it gets connection refused. What do you change?

**Suggested answer:** Inside the app container, `127.0.0.1` is the app container itself. If both containers share a user-defined network, switch the seed to the service name `couchbase://couchbase`, and verify Docker DNS, readiness, and cluster advertised addresses. Do not simply swap `127.0.0.1` for an arbitrary host IP.

### Exercise 2 — Capella Has Credentials Yet Fails to Connect

An app on a cloud VM has the right `couchbases://...` string and credentials, yet times out. An engineer adds their **laptop's IP** to the Allowed IP list. Is that sufficient?

**Suggested answer:** No. Capella must allow the **app VM's public egress/NAT IP**; the laptop IP only allows the laptop to connect. Verify the entry is Active, DNS SRV from the app VM, IPv4 outbound networking, and TLS.

### Exercise 3 — Wrong Scheme

An app accesses Capella with `couchbase://...` and hits handshake/protocol errors. Should you disable certificate verification?

**Suggested answer:** No. Use `couchbases://` with the exact hostname from the Capella Console. Modern Java SDKs already trust Capella's standard CAs; if errors persist, inspect trust stores, proxies, or custom CAs rather than disabling TLS validation.

### Exercise 4 — KV Succeeds, Query Fails

`orders.exists("order::demo-1001")` succeeds, while `repository.findByStatus("NEW")` fails with 403. What does this tell you about connectivity?

**Suggested answer:** KV connectivity is likely healthy; missing SQL++ **Query Select** permission is the primary suspect. Check the Query Service, scope/collection-level RBAC, and edition; for a 403, fix permissions rather than upgrading the Java SDK.

### Exercise 5 — Remote App Cannot Reach Second Docker Node

An app reaches the seed node through NAT, yet times out when the SDK needs another node/port returned in cluster topology. Is adding the second seed node to the URI enough?

**Suggested answer:** Not if the second node still advertises an internal IP or unroutable port. You must configure DNS, NAT/firewalls, **per-node alternate addresses/ports**, and verify SDK network resolution. Extra seed hosts do not replace reachability to post-bootstrap node addresses.

### Exercise 6 — SQL++ Query Returns Empty Immediately After Write

A KV `upsert` succeeds, and an indexed SQL++ query immediately afterward does not see the new document. Is connectivity broken?

**Suggested answer:** Insufficient evidence. KV and Query Services may both be healthy while the index updates asynchronously. Check index consistency (e.g., request-plus when appropriate), query predicates, entity type metadata, and keyspace; distinguish this from real network failures.

## 12. Connection Acceptance Checklist

- [ ] Identified whether the app runs on **host**, **container**, **another VM**, or cloud, and understood what `localhost` resolves to there.
- [ ] Docker/Capella connection string uses the right scheme, hostname, port, and network.
- [ ] Verified KV/Query ports and routes **after bootstrap**, not just the Web Console.
- [ ] If Docker NAT/port mapping is involved, verified actual node/service addresses and alternate addresses.
- [ ] If using Capella, copied the endpoint from Connect → SDK and verified DNS SRV/IPv4.
- [ ] The app's actual public egress IP is in Capella's **Allowed IP list** with Active status, or private connectivity is properly configured.
- [ ] TLS is enabled for Capella; certificates/trust chain are verified without bypassing validation.
- [ ] Dedicated cluster access credentials/application account used, with secrets stored securely.
- [ ] Bucket/scope/collection exist, and the user has KV/SQL++ permissions matching the operations.
- [ ] Read-only KV smoke test succeeds using the application's own credentials.
- [ ] Separate SQL++ smoke test succeeds when Query Select is present; indexes verified for attribute queries.
- [ ] Recorded **secret-free** config/logs, SDK/Server versions, topology, and test results before deployment.

### Official Documentation Sources

1. [Couchbase Java SDK — Managing Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html).
2. [Couchbase Java SDK — Troubleshooting Cloud Connections](https://docs.couchbase.com/java-sdk/current/howtos/troubleshooting-cloud-connections.html).
3. [Couchbase Server — Connectivity and Alternate Addresses](https://docs.couchbase.com/server/current/learn/clusters-and-availability/connectivity.html).
4. [Couchbase Server — Setting Alternate Address CLI](https://docs.couchbase.com/server/current/cli/cbcli/couchbase-cli-setting-alternate-address.html).
5. [Couchbase Server — Ports](https://docs.couchbase.com/server/current/install/install-ports.html).
6. [Couchbase Capella — Connect to Your Cluster](https://docs.couchbase.com/cloud/get-started/connect.html).
7. [Couchbase Capella — Allowed IP Addresses](https://docs.couchbase.com/cloud/clusters/allow-ip-address.html).
8. [Couchbase Capella — Security Certificates](https://docs.couchbase.com/cloud/security/security-certificates.html).
9. [Spring Boot — Working with NoSQL/Couchbase](https://docs.spring.io/spring-boot/reference/data/nosql.html).
10. [Couchbase Java SDK — Querying with SQL++](https://docs.couchbase.com/java-sdk/current/concept-docs/n1ql-query.html).

**Target outcome:** you know **which network the app runs in**, configure the right seed/topology, TLS, and credentials for Docker or Capella, and verify KV and SQL++ independently via the Java SDK. Once connectivity and permissions are solid, move on to document mapping, repositories, `CouchbaseTemplate`, indexes, TTL/CAS, transactions, and reactive APIs without mistaking infrastructure issues for application bugs.
