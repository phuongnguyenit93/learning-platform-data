# Connection failures due to bootstrap, DNS, or advertised.listeners

Kafka connection failures typically appear as timeouts, connection refused, UnknownHost, or producers/consumers continuously reconnecting. The first three areas to inspect are client bootstrap configuration, DNS resolution in the application's runtime environment, and the broker addresses published via `advertised.listeners`.

A common source of confusion is when a client connects to a bootstrap broker yet still fails to produce or consume. Kafka uses the initial connection to fetch cluster metadata; afterward, the client connects directly to the broker hosting the partition leader or coordinator. If metadata contains a hostname/port unreachable from the client, bootstrapping can succeed while subsequent requests fail.

This lesson builds a diagnostic workflow starting from the client's exact runtime environment, reading broker addresses from metadata, cross-checking listeners, and fixing configuration according to bare-metal, Docker, or Kubernetes topologies.

## 1. Lesson objectives

After this lesson, learners can:

- Explain the role of `bootstrap.servers` and why the bootstrap list does not need to contain every broker.
- Distinguish `listeners` from `advertised.listeners`.
- Understand listener names, ports, and `listener.security.protocol.map`.
- Identify DNS, TCP, TLS, SASL, and metadata routing errors from client error messages.
- Test hostnames and ports from the exact machine, container, or pod running the application.
- Use `kcat -L` or Kafka CLI to inspect broker endpoints returned by the cluster.
- Configure internal and external listeners for Docker/Kubernetes.
- Establish a runbook for troubleshooting connection errors without opening extra ports or making arbitrary config changes.

## 2. Kafka connection flow

### 2.1. Bootstrap is only the initial entry point

`bootstrap.servers` is the list of host/port pairs a client uses to open an initial connection to the cluster. The client fetches metadata from one reachable broker, then discovers the remaining brokers and partition leaders on its own.

Example:

~~~properties
bootstrap.servers=broker-1.example.net:9092,broker-2.example.net:9092
~~~

This list:

- Should include more than one endpoint so the client can still bootstrap when one broker goes down.
- Does not need to list every broker.
- Must contain hostnames/ports reachable from the client's actual runtime environment.
- Is not a replacement list for broker addresses in metadata.

If one bootstrap endpoint resolves but that broker is down or TCP cannot connect, the client can try another endpoint in the list. Do not rely on this mechanism to skip an invalid bootstrap hostname: in Kafka 4.4, bootstrap DNS is resolved synchronously by default during client creation, and a resolution error can cause client construction to fail. Moreover, if all brokers returned by metadata are unreachable, adding more bootstrap endpoints will not fix the root error.

### 2.2. Clients use metadata to connect to actual brokers

~~~mermaid
sequenceDiagram
    participant App as Producer / Consumer
    participant B1 as Bootstrap broker
    participant B2 as Partition leader
    App->>B1: TCP + Kafka protocol
    B1-->>App: Metadata: broker IDs, hostnames, ports
    App->>B2: Connect to leader endpoint
    B2-->>App: Produce / Fetch response
~~~

Example:

1. The client connects to `bootstrap.servers=localhost:9092` successfully.
2. The broker returns metadata for three brokers: `kafka-1:9092`, `kafka-2:9092`, and `kafka-3:9092`.
3. The client is running on a laptop and cannot resolve the name `kafka-2`.
4. When a partition leader sits on broker 2, the producer/consumer times out even though bootstrap broker 1 remains reachable.

That is why you must inspect metadata after bootstrapping, not just test the bootstrap port.

### 2.3. Three layers to separate

| Layer | Question | Example |
|---|---|---|
| Bootstrap | Which address does the client call first? | `broker-1.example.net:9092` |
| Listener bind | Which address/interface is the broker listening on? | `CLIENT://0.0.0.0:9092` |
| Advertised endpoint | Which address does the broker publish for clients to connect to? | `CLIENT://broker-1.example.net:9092` |

These three values can differ. You must ensure a network path exists from the client to the advertised endpoint, DNS resolves properly, and the corresponding port is open.

## 3. Distinguishing listeners and advertised.listeners

### 3.1. listeners: addresses the broker binds to accept connections

`listeners` defines the endpoints where the broker opens sockets to accept requests. Syntax:

~~~text
LISTENER_NAME://hostname:port
~~~

Example:

~~~properties
listeners=CLIENT://0.0.0.0:9092
~~~

`0.0.0.0` means binding on all IPv4 network interfaces on the machine. This is appropriate when the broker must accept connections across different interfaces or container networks.

If you set the hostname to `localhost`, the broker only binds loopback. Clients on other hosts or containers typically cannot reach that socket.

Some valid configurations:

~~~properties
listeners=PLAINTEXT://myhost:9092,SSL://:9093
~~~

~~~properties
listeners=CLIENT://0.0.0.0:9092,REPLICATION://10.10.0.5:9093
~~~

The listener name is an identifier label. If a listener name does not match a standard security protocol name, you must map it via `listener.security.protocol.map`.

### 3.2. advertised.listeners: addresses the broker publishes to clients

`advertised.listeners` specifies the addresses a broker publishes to clients and other brokers. In cloud/NAT/container environments, the bind address may differ from the address clients need to use.

Example:

~~~properties
listeners=CLIENT://0.0.0.0:9092
advertised.listeners=CLIENT://broker-1.example.net:9092
~~~

The broker binds on all interfaces yet advertises a DNS hostname reachable by clients.

Principles:

- The hostname must resolve from the client environment.
- The port must be routed to the right broker.
- Do not advertise `0.0.0.0`; it is a bind address, not a client connection target.
- If `advertised.listeners` is not configured, Kafka uses the value from `listeners`. Therefore, when `listeners` binds `0.0.0.0`, declare `advertised.listeners` with a specific hostname/IP; do not let a wildcard address become the endpoint clients receive.
- Each broker must advertise an endpoint matching the listener selected by the client.

In KRaft, broker advertised addresses are managed by the controller and retrieved by brokers as needed. Therefore, check the effective broker state/config and the metadata actually returned by the cluster, not just a single container environment variable.

### 3.3. Listener names and security protocols

Example:

~~~properties
listeners=INTERNAL://0.0.0.0:9092,EXTERNAL://0.0.0.0:29092
advertised.listeners=INTERNAL://kafka-1:9092,EXTERNAL://broker-1.example.net:29092
listener.security.protocol.map=INTERNAL:PLAINTEXT,EXTERNAL:SASL_SSL
inter.broker.listener.name=INTERNAL
~~~

Meaning:

- `INTERNAL` is the internal listener using `PLAINTEXT` in this example.
- `EXTERNAL` is the external client listener using `SASL_SSL`.
- `inter.broker.listener.name` selects the listener for inter-broker traffic.
- External clients use the `broker-1.example.net:29092` endpoint with matching TLS/SASL configuration.

Listener names must match across `listeners`, `advertised.listeners`, and `listener.security.protocol.map`.

Do not configure a listener named `EXTERNAL` without a protocol mapping. Otherwise the broker may fail to start or fail to accept connections as intended.

### 3.4. Broker, inter-broker, and controller listeners

In KRaft, communication streams serve distinct purposes:

- Clients connect to a broker listener.
- Brokers use `inter.broker.listener.name` for broker-to-broker communication.
- Controllers use `controller.listener.names` for KRaft quorum communication.

Controller listeners should be isolated from regular client networks. Producer/consumer clients do not use controller listeners to send or read records. If a client is configured to point at a controller port, change the endpoint to the appropriate broker listener.

## 4. Identifying errors from messages

Error messages help narrow down the failing layer. A DNS error differs from TCP refused; a TLS error differs from a SASL error.

| Symptom | Likely failing layer | First check |
|---|---|---|
| `UnknownHostException`, `Name or service not known` | DNS | Bootstrap hostname or advertised hostname |
| `ConfigException: No resolvable bootstrap urls` | Bootstrap/DNS | Syntax and DNS of `bootstrap.servers` |
| `Connection refused` | TCP/listener | Wrong port, broker not listening, or port mapping |
| `Connection timed out` | Network path | Firewall, security group, route, NAT, or packet drop |
| `Node ... disconnected` after bootstrap | Metadata endpoint/TCP | Broker host/port in metadata |
| `SSLHandshakeException` | TLS | Trust chain, protocol, certificate |
| `No subject alternative DNS name matching` | TLS hostname | Certificate SAN does not match advertised hostname |
| `SaslAuthenticationException` | SASL | Mechanism, username/password, JAAS |
| `TopicAuthorizationException` | ACL | Topic permissions, not a DNS/bootstrap error |

Some clients only surface a summary error after multiple retries. Find the first root cause in the logs along with the exact hostname and port being attempted.

## 5. Client-side diagnostic workflow

### Step 1: Identify the exact client runtime environment

Verify where the client runs:

- Developer workstation.
- VM or application server.
- Docker container.
- Kubernetes pod.
- Cloud VM or VPC network.
- CI runner.

DNS and routing depend on the network namespace. `localhost` inside a container is that container's loopback; it does not automatically point to the host or another Kafka container.

Run every check from that exact environment. A test succeeding on a laptop does not prove a production pod can reach the brokers.

### Step 2: Confirm bootstrap.servers

Inspect the effective application configuration, for example:

~~~properties
bootstrap.servers=broker-1.example.net:9092,broker-2.example.net:9092
~~~

With Spring Boot:

~~~yaml
spring:
  kafka:
    bootstrap-servers:
      - broker-1.example.net:9092
      - broker-2.example.net:9092
~~~

Check:

- Are hostnames right for the environment?
- Is a port missing?
- Is an internal port accidentally used from outside?
- Are there stray characters, spaces, or misplaced commas?
- Does DNS resolve inside the process/container?
- Do all endpoints belong to the same listener/security protocol?

Include at least two independent bootstrap endpoints in production configs when topology allows. Never add arbitrary addresses or controller endpoints just to reduce errors.

### Step 3: Test DNS

On Windows PowerShell:

~~~powershell
Resolve-DnsName broker-1.example.net
Resolve-DnsName broker-2.example.net
~~~

On Linux:

~~~bash
getent hosts broker-1.example.net
nslookup broker-1.example.net
dig +short broker-1.example.net
~~~

Test every hostname in `bootstrap.servers` and every hostname returned from metadata.

If DNS returns multiple IPs, check that each IP shares the same route and listener. DNS may return both IPv4 and IPv6; a bad AAAA record or IPv4-only routing can cause intermittent connection failures.

### Step 4: Test TCP connectivity to the port

On Windows:

~~~powershell
Test-NetConnection broker-1.example.net -Port 9092
Test-NetConnection broker-2.example.net -Port 9092
~~~

Focus on `TcpTestSucceeded`.

On Linux:

~~~bash
nc -vz broker-1.example.net 9092
nc -vz broker-2.example.net 9092
~~~

If DNS succeeds but TCP fails, check:

- Is the broker bound to the right interface?
- Is the container port published?
- Does the host firewall allow the port?
- Do cloud security groups/network ACLs permit both inbound and outbound traffic?
- Do Kubernetes Services/Endpoints point to the right pod and `targetPort`?
- Does NAT or a load balancer forward to the right broker?

A successful ping does not prove the Kafka TCP port is open. Conversely, ping may be blocked while TCP works. Always test the exact port.

### Step 5: Fetch metadata and inspect broker endpoints

If `kcat` is available:

~~~bash
kcat -b broker-1.example.net:9092 -L
~~~

For deeper debugging:

~~~bash
kcat -b broker-1.example.net:9092 -L -d broker,metadata
~~~

The metadata output lists the broker IDs, hostnames, and ports received by the client. Record every endpoint and test DNS/TCP to each one.

If the environment uses SASL/TLS, pass matching auth settings to `kcat`; do not conclude `advertised.listeners` is wrong when the metadata command stops earlier due to authentication or TLS failures.

You can also use Kafka CLI:

~~~bash
bin/kafka-broker-api-versions.sh --bootstrap-server broker-1.example.net:9092
~~~

Or:

~~~bash
bin/kafka-topics.sh --bootstrap-server broker-1.example.net:9092 --list
~~~

Commands require proper client properties when the cluster enforces SASL/SSL or ACLs.

### Step 6: Test each advertised endpoint

Once you have metadata:

1. List all broker IDs, hostnames, and ports.
2. Resolve DNS for each hostname from the exact client environment.
3. Test TCP to each hostname/port.
4. Confirm the corresponding listener/security protocol.
5. Retry the producer/consumer.

Do not test only the bootstrap broker. The partition leader or group coordinator may reside on a different broker.

### Step 7: Cross-check broker configuration

Inspect the broker's effective configuration:

~~~properties
listeners=CLIENT://0.0.0.0:9092
advertised.listeners=CLIENT://broker-1.example.net:9092
listener.security.protocol.map=CLIENT:PLAINTEXT
~~~

For each broker, the advertised hostname/port must map to the right broker ID and routed port. When multiple listeners are configured, confirm the client connects to the right listener.

### Step 8: Check TLS/SASL after TCP succeeds

A successful TCP connection only proves the socket is reachable. It does not prove the client and broker share the same security protocol.

If using TLS, inspect the certificate:

~~~bash
openssl s_client -connect broker-1.example.net:9093 -servername broker-1.example.net -showcerts
~~~

Verify:

- The certificate chain is trusted by the client.
- SAN includes the hostname the client connects with.
- The certificate is not expired.
- The listener actually uses `SSL`/`SASL_SSL`.
- Client truststore/keystore paths and passwords are correct.

If using SASL, verify the mechanism and credentials match the listener. Authentication errors should be tackled after confirming basic DNS/TCP/TLS connectivity.

## 6. Diagnosing DNS errors

### 6.1. Non-existent hostname or wrong search domain

For example, a broker advertises:

~~~text
kafka-1:9092
~~~

This name may resolve inside a Docker network or Kubernetes namespace, yet fail to resolve on a laptop.

Remediation:

- Use a DNS FQDN reachable from the client.
- Configure split-horizon DNS if internal and external networks use different hostnames/IPs.
- Check the search domain of the pod/container.
- Do not use internal service names for clients running outside the cluster.
- Do not use private IPs for clients without routing to that VPC.

### 6.2. DNS returns wrong or stale IPs

Common causes:

- An A record points to an old IP after replacing a broker.
- An AAAA record exists while IPv6 routing does not work.
- JVM/OS DNS cache holds a stale address.
- Split-horizon DNS returns different results between host and container.
- DNS load balancing distributes to an endpoint with a mismatched listener config.

Compare DNS resolution from host, container, and pod. If results differ, investigate DNS views, namespaces, or resolvers before changing Kafka config.

### 6.3. Multiple IPs and client.dns.lookup

Kafka clients have the setting:

~~~properties
client.dns.lookup=use_all_dns_ips
~~~

This is the default in Kafka 4.4. The client tries IPs returned by DNS sequentially; once the list is exhausted, it can re-resolve the hostname. This helps when a hostname has multiple IPs, but it does not fix invalid DNS records or unroutable IPs.

Another option:

~~~properties
client.dns.lookup=resolve_canonical_bootstrap_servers_only
~~~

This resolves bootstrap addresses into canonical hostnames before bootstrapping, then behaves like `use_all_dns_ips`.

Do not change DNS lookup mode to mask an invalid advertised hostname. Ensure every returned IP and hostname is valid in the client's network.

### 6.4. bootstrap.resolve.timeout.ms in Kafka 4.4

Kafka 4.4 includes the config:

~~~properties
bootstrap.resolve.timeout.ms=0
~~~

The default of `0` means DNS is resolved synchronously at client creation. If resolution fails, the client receives `ConfigException` and the instance may fail to construct.

Setting a positive value switches DNS resolution to asynchronous and allows retries within the configured window. When time expires, the client may receive an unrecoverable `BootstrapResolutionException`; you must close and recreate the client after fixing DNS or `bootstrap.servers`.

This is an evolving feature in Kafka 4.4, subject to compatibility changes in minor releases. Do not treat it as a cure for bad DNS; use it only when you understand client lifecycle and retry policies.

## 7. Diagnosing advertised.listeners by topology

### 7.1. Bare metal or VM

Suppose three brokers sit on the same internal network:

Broker 1 (`kafka-1`):

~~~properties
listeners=CLIENT://0.0.0.0:9092
advertised.listeners=CLIENT://kafka-1.internal.example:9092
listener.security.protocol.map=CLIENT:PLAINTEXT
inter.broker.listener.name=CLIENT
~~~

Broker 2 (`kafka-2`):

~~~properties
listeners=CLIENT://0.0.0.0:9092
advertised.listeners=CLIENT://kafka-2.internal.example:9092
listener.security.protocol.map=CLIENT:PLAINTEXT
inter.broker.listener.name=CLIENT
~~~

Broker 3 (`kafka-3`):

~~~properties
listeners=CLIENT://0.0.0.0:9092
advertised.listeners=CLIENT://kafka-3.internal.example:9092
listener.security.protocol.map=CLIENT:PLAINTEXT
inter.broker.listener.name=CLIENT
~~~

Each broker binds port 9092 on its interface. DNS for each hostname points to the respective IP. Clients can bootstrap via one or more hostnames in the list.

If the client is on another network, ensure routes/firewalls allow all three brokers. Opening port 9092 to broker 1 but not brokers 2/3 causes errors only for partitions whose leaders reside on those brokers.

### 7.2. Docker: application running in the same Docker network

Suppose a broker has service name `kafka`, and the application and Kafka share a Docker network:

~~~properties
listeners=INTERNAL://0.0.0.0:9092,EXTERNAL://0.0.0.0:29092
advertised.listeners=INTERNAL://kafka:9092,EXTERNAL://localhost:29092
listener.security.protocol.map=INTERNAL:PLAINTEXT,EXTERNAL:PLAINTEXT
inter.broker.listener.name=INTERNAL
~~~

Example port mapping:

~~~yaml
ports:
  - "29092:29092"
~~~

Applications inside the same Docker network use:

~~~properties
bootstrap.servers=kafka:9092
~~~

Applications running directly on the Docker host use:

~~~properties
bootstrap.servers=localhost:29092
~~~

Key points:

- `kafka` is a Docker network service DNS name meaningful only inside that Docker network.
- `localhost` inside an application container points to that application container, not the Kafka container.
- `localhost:29092` works only for clients running on that Docker host.
- Clients on remote machines must use an external hostname/IP resolvable and routable from those machines; never advertise `localhost` to remote clients.

This is a single-broker example. With multiple brokers, each broker needs its own external endpoint routable to that specific broker. A single bootstrap load balancer does not solve the client's need to connect to each broker returned in metadata.

### 7.3. Kubernetes

In Kubernetes, distinguish:

- Bootstrap Service: initial entry point.
- Headless Service or StatefulSet DNS: stable address per broker.
- External Service/LoadBalancer/NodePort: external ingress path.
- Controller listener: internal KRaft quorum traffic.

A common internal pattern:

~~~text
kafka-0.kafka-headless.namespace.svc.cluster.local:9092
kafka-1.kafka-headless.namespace.svc.cluster.local:9092
kafka-2.kafka-headless.namespace.svc.cluster.local:9092
~~~

In-cluster applications can bootstrap via an appropriate Service, yet broker metadata must still return per-broker DNS reachable from the application's namespace.

For clients outside Kubernetes:

- Provide dedicated external endpoints per broker, or a broker-aware routing mechanism.
- Configure external `advertised.listeners` to match the real external endpoints.
- Check NodePort/LoadBalancer, firewalls, ingress, and DNS.
- Verify TLS SANs match external hostnames.
- Never advertise `*.svc.cluster.local` to Internet clients or machines outside the cluster.
- Never use the controller service as bootstrap brokers for producers/consumers.

A shared Service can serve as a bootstrap entry point, but it does not replace the per-broker endpoints required after the client receives metadata.

### 7.4. Cloud, NAT, and load balancers

In cloud environments, brokers may bind private interfaces while clients outside the VPC require public DNS/ports. `advertised.listeners` must publish addresses clients can connect to.

Check:

- Private/public DNS views.
- NAT mappings and port forwarding.
- Security groups and network ACLs.
- Route tables across subnets/VPCs.
- VM host firewalls.
- Load balancer health checks.
- Per-broker endpoints and broker identity in metadata.

Do not configure all brokers to advertise the same load balancer hostname/port unless a proxy design accurately routes Kafka connections to the right broker per metadata. Kafka clients must contact specific broker IDs, not just a generic load-balanced endpoint.

## 8. Distinguishing network errors from TLS/SASL errors

Even after hostnames resolve and TCP ports are open, clients can still fail the Kafka handshake.

### 8.1. Mismatched protocol map

For example, the broker uses:

~~~properties
listeners=EXTERNAL://0.0.0.0:9093
listener.security.protocol.map=EXTERNAL:SASL_SSL
~~~

Clients must use `SASL_SSL` with matching truststore and SASL mechanism. If a client uses `PLAINTEXT` or `SSL` without SASL, the handshake fails even though TCP succeeds.

### 8.2. Certificate hostname mismatch

If the broker advertises `broker-1.example.net` while the certificate only has SAN `kafka-1.internal`, the client can report a hostname verification failure.

Remediation:

- Issue a certificate with a SAN covering the advertised hostname.
- Or change the advertised hostname to one already in the certificate that remains routable from clients.
- Keep hostname verification enabled in production.
- Never disable hostname verification to hide DNS/certificate mismatches.

### 8.3. SASL authentication

When logs report `SaslAuthenticationException`, inspect:

- Client and listener SASL mechanisms.
- Username/password or token.
- JAAS config.
- Credential rotation.
- Broker config listener prefixes.
- Clock skew if using time-bound token authentication.

Authentication failures differ from `UnknownHostException` and `Connection refused`; do not alter DNS to fix credential errors.

## 9. Useful tools

| Tool | Purpose | What to inspect |
|---|---|---|
| `Resolve-DnsName` | DNS on Windows | A/AAAA records, returned IPs |
| `getent hosts` | DNS on Linux | IP from the machine's resolver |
| `dig` / `nslookup` | DNS lookup | Records and resolver |
| `Test-NetConnection` | TCP on Windows | `TcpTestSucceeded` |
| `nc -vz` | TCP on Linux | Connect success/failure |
| `kcat -L` | Fetch Kafka metadata | Broker IDs, hostnames, ports |
| `kafka-broker-api-versions.sh` | Test Kafka protocol endpoint | API versions and broker connectivity |
| `openssl s_client` | Inspect TLS | Certificate chain, SAN, handshake |

### 9.1. Running inside a Docker container

Example testing from an application container:

~~~bash
docker exec -it app-container sh
~~~

Then run:

~~~bash
getent hosts kafka-1
nc -vz kafka-1 9092
kcat -b kafka-1:9092 -L
~~~

If the image lacks `getent`, `nc`, or `kcat`, run a debug container sharing the same network namespace/network policy to test. Never draw conclusions from host-side checks when the actual application runs inside a container.

### 9.2. Running inside a Kubernetes pod

Example:

~~~bash
kubectl exec -it deploy/order-service -- sh
~~~

Inside the pod, test:

~~~bash
getent hosts kafka-0.kafka-headless.messaging.svc.cluster.local
nc -vz kafka-0.kafka-headless.messaging.svc.cluster.local 9092
~~~

If DNS resolves but TCP fails, inspect Service endpoints, NetworkPolicy, port mappings, and listener binds. If TCP succeeds yet Kafka clients still fail, fetch metadata using a client/tool configured with matching authentication.

## 10. Quick decision table

| Observation | Tentative conclusion | Next step |
|---|---|---|
| Cannot resolve bootstrap hostname | Bootstrap DNS error | Fix `bootstrap.servers` or DNS |
| Bootstrap resolves, TCP refused | Wrong port/listener or broker not listening | Check `listeners`, process, and port mapping |
| Bootstrap TCP works, `kcat -L` returns internal hostname | Metadata advertised wrong for client network | Fix `advertised.listeners` |
| Metadata host resolves, TCP times out | Route/firewall/NAT | Open path to every advertised broker |
| TCP works, TLS handshake fails | Security protocol/certificate | Check protocol map, trust chain, SAN |
| TLS works, SASL auth fails | Credentials/mechanism | Check SASL mechanism and JAAS |
| Only some partitions or brokers fail | Inconsistent per-broker endpoints | Compare metadata and connectivity per broker |
| Only app in Docker fails | DNS/namespace/advertised listener | Test from container and internal listener |
| Only clients outside Kubernetes fail | Incorrect external endpoints | Check external advertised listener per broker |

## 11. Controlled remediation workflow

During an incident, follow this order:

1. **Capture the verbatim error:** first exception, hostname, port, client ID, timestamp, and runtime environment.
2. **Capture client config:** `bootstrap.servers`, security protocol, SASL mechanism, and TLS settings.
3. **Test bootstrap DNS:** resolve every hostname from the exact container/pod/host.
4. **Test bootstrap TCP:** test each host/port, recording IPs and outcomes.
5. **Fetch metadata:** use `kcat -L` or Kafka CLI.
6. **Test every advertised endpoint:** DNS and TCP to every broker in metadata.
7. **Cross-check listeners:** verify `listeners`, `advertised.listeners`, protocol map, and inter-broker listener.
8. **Verify security:** only after network paths are sound, validate TLS/SASL.
9. **Fix the right layer:** fix DNS, port routing, or advertised addresses at the source.
10. **Verify after change:** create a fresh client, fetch fresh metadata, and test produce/consume.
11. **Monitor the whole cluster:** check all brokers and partition leaders, not just one node.
12. **Document in runbook:** record correct endpoints per network zone and reproduction checks.

When changing `advertised.listeners`, account for every client using that listener and how brokers are routed from each network zone. Apply changes according to your Kafka version's configuration procedure with controlled rollout; do not bulk-change hostnames/ports without verifying updated metadata.

## 12. Lab: reproducing and fixing advertised.listeners errors

### Objective

Reproduce the scenario where the bootstrap broker is reachable yet metadata returns an unreachable broker address, then fix the listener and verify producer/consumer.

### Step 1: Start the lab cluster

Use a single- or multi-broker cluster and note the address and port reachable by the application. If using Docker, ensure the app and Kafka share an appropriate network.

### Step 2: Intentionally misconfigure advertised hostname

For example, the broker binds port 9092 yet advertises:

~~~properties
listeners=CLIENT://0.0.0.0:9092
advertised.listeners=CLIENT://kafka-internal-only:9092
listener.security.protocol.map=CLIENT:PLAINTEXT
~~~

Run a client from a machine unable to resolve `kafka-internal-only`.

### Step 3: Verify bootstrap

Try:

~~~bash
kcat -b localhost:9092 -L
~~~

If bootstrap succeeds, the output will still list `kafka-internal-only:9092`. Note that hostname.

### Step 4: Test DNS/TCP for the advertised endpoint

On Windows:

~~~powershell
Resolve-DnsName kafka-internal-only
Test-NetConnection kafka-internal-only -Port 9092
~~~

Or Linux:

~~~bash
getent hosts kafka-internal-only
nc -vz kafka-internal-only 9092
~~~

Record the DNS or TCP failure.

### Step 5: Fix advertised.listeners

Update to a hostname reachable by the lab client:

~~~properties
listeners=CLIENT://0.0.0.0:9092
advertised.listeners=CLIENT://localhost:9092
listener.security.protocol.map=CLIENT:PLAINTEXT
~~~

This configuration is only valid when client and broker communicate over the same host/loopback. If the client is in another container, use Docker network service DNS; if on a remote host, use a hostname/IP routable from that host.

### Step 6: Re-fetch metadata

Create a new client connection and re-run:

~~~bash
kcat -b localhost:9092 -L
~~~

Confirm the returned broker endpoint matches the expected hostname/port.

### Step 7: Produce and consume

Create a lab topic, then produce and consume a few records:

~~~bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 --create --topic connectivity-lab --partitions 1 --replication-factor 1
~~~

~~~bash
bin/kafka-console-producer.sh --bootstrap-server localhost:9092 --topic connectivity-lab
~~~

~~~bash
bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic connectivity-lab --from-beginning
~~~

If the cluster uses SASL/SSL, pass matching client properties to each command.

### Step 8: Record results

Document:

- Initial bootstrap endpoint.
- Broker endpoint before and after the fix.
- DNS/TCP test results.
- `kcat -L` output.
- Produce/consume results.
- Final listener config and applicable network zone.

## 13. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Testing only the bootstrap broker | Misses unreachable broker endpoints in metadata | Test all advertised brokers |
| Using `localhost` in Docker for container clients | Client connects to its own loopback | Use service DNS within the same network |
| Advertising `0.0.0.0` | Client lacks a valid target endpoint | Bind `0.0.0.0` but advertise specific hostname/IP |
| Advertising internal hostnames to external clients | DNS/routing missing on client side | Use external listener and routable DNS |
| Opening only the bootstrap port | Client cannot reach leaders/coordinators on other brokers | Open endpoints for every broker |
| Using one listener for all network zones | Cannot separate internal vs external routing | Design `INTERNAL`/`EXTERNAL` listeners |
| All brokers advertising one shared endpoint | Client cannot reach specific brokers per metadata | Provide per-broker endpoints or broker-aware proxy |
| Testing DNS from host while app runs in pod | Results do not reflect app environment | Run checks from exact network namespace |
| Changing `client.dns.lookup` to dodge bad hostnames | Metadata/DNS flaw remains | Fix DNS record or advertised endpoint |
| Disabling TLS hostname verification | Weakens connection security and masks bad certs | Fix SAN/certificate or hostname |
| Using controller listener for producers/consumers | Wrong role connection | Use broker client listener |
| Confusing SASL errors with network errors | Edits wrong config layer | Separate DNS, TCP, TLS, and SASL checks |
| Adding untested bootstrap endpoints | Still fails if metadata endpoints are unroutable | Inspect metadata and every broker |

## 14. Production checklist

- [ ] Documented exact host, container, pod, or VM running the client.
- [ ] Verified `bootstrap.servers` has at least two suitable endpoints.
- [ ] Confirmed all bootstrap hostnames resolve properly.
- [ ] Tested TCP to every bootstrap port.
- [ ] Fetched cluster metadata with `kcat -L` or Kafka CLI.
- [ ] Tested DNS for all broker endpoints in metadata.
- [ ] Tested TCP to all advertised endpoints.
- [ ] Confirmed `listeners` binds on appropriate interfaces.
- [ ] Confirmed `advertised.listeners` publishes routable hostnames/ports.
- [ ] Never advertising `0.0.0.0` or loopback to off-host clients.
- [ ] Confirmed listener names and `listener.security.protocol.map` match.
- [ ] Separated client, inter-broker, and controller listeners.
- [ ] Verified firewalls, routes, NAT, Services, and NetworkPolicies.
- [ ] Verified TLS certificate SAN matches advertised hostname.
- [ ] Verified SASL mechanism and credentials.
- [ ] Tested every broker, not just the bootstrap broker.
- [ ] Verified produce/consume from the exact network zone.
- [ ] Saved endpoint matrix per environment.
- [ ] Monitored reconnect, DNS, and connection failure logs after changes.

## 15. References

- [Apache Kafka 4.4 – Broker Configs](https://kafka.apache.org/44/configuration/broker-configs/)
- [Apache Kafka 4.4 – Consumer and Share Consumer Configs](https://kafka.apache.org/44/configuration/consumer-configs/)
- [Apache Kafka 4.4 – Producer Configs](https://kafka.apache.org/44/configuration/producer-configs/)
- [Apache Kafka 4.4 – Listener Configuration](https://kafka.apache.org/44/security/listener-configuration/)
- [Apache Kafka 4.4 – Security Model](https://kafka.apache.org/44/security/security-model/)

When diagnosing Kafka connection failures, follow the path bootstrap → metadata → broker endpoints. A successful bootstrap only proves the client reached one broker; producers/consumers only work reliably when every broker endpoint advertised in metadata resolves, routes, and speaks the expected security protocol from the client's runtime environment.
