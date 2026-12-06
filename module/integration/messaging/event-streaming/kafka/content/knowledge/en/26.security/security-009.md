# Internal Listeners, External Listeners, and Network Segmentation

A Kafka broker can serve multiple client groups across different networks: applications running in the same private network, services in Kubernetes, partner systems over a VPN, or clients from external networks. To control connection paths, Kafka supports multiple listeners on the same broker. Each listener can use its own address, port, and security protocol.

The easiest point to confuse is the **address the broker listens on** versus the **address the broker advertises to clients**. A client only needs a bootstrap endpoint to start, but once it receives metadata, it connects directly to the brokers advertised in metadata. Therefore, `listeners` and `advertised.listeners` must align with each network zone. Reaching the bootstrap endpoint alone does not prove clients can use the cluster.

## 1. How Do `listeners` and `advertised.listeners` Differ?

The two settings serve different roles:

| Setting | Role | Example |
|---|---|---|
| `listeners` | Address and port the broker binds a socket on to accept connections | `INTERNAL://0.0.0.0:9092` |
| `advertised.listeners` | Address and port the broker publishes in metadata for clients to connect | `INTERNAL://broker-1.kafka.svc:9092` |

`listeners` determines where the broker opens its socket. You can bind to a specific IP or `0.0.0.0` to listen on all appropriate interfaces. `advertised.listeners` must be an address actually reachable by clients in the target network; never use `0.0.0.0` as an advertised address.

Kafka connection flow proceeds as follows:

1. The client connects to an address in `bootstrap.servers`.
2. The bootstrap broker returns cluster metadata, including broker IDs and endpoints matching the listener the client is using.
3. The client connects directly to the broker indicated in metadata to send/read data or reach a partition leader.
4. When leadership changes, updated metadata may direct the client to a different broker.

```mermaid
sequenceDiagram
    participant C as Kafka client
    participant B1 as Bootstrap broker
    participant B2 as Partition leader
    C->>B1: Connect bootstrap endpoint
    B1-->>C: Metadata + advertised broker endpoints
    C->>B2: Connect leader endpoint
    B2-->>C: Produce / Fetch response
```

If the client can reach the bootstrap broker but cannot reach the advertised endpoint for the leader broker, produce/consume requests will still fail. This is a common cause of timeouts right after bootstrap.

## 2. Why Separate Internal and External Listeners?

A cluster can serve clients across multiple network zones:

- **Internal listener:** for services within the same VPC, private subnet, Kubernetes cluster, or datacenter network.
- **External listener:** for clients outside the broker network, such as partner apps over VPN, clients in another VPC, or systems connecting through private endpoints.
- **Inter-broker listener:** broker-to-broker communication path, normally placed in a private network.
- **Controller listener:** communication path between brokers and KRaft controllers, as well as among controllers in the quorum.

"External" does not necessarily mean the public Internet. It simply means an endpoint for a network zone outside the internal broker zone. In production, external access should typically traverse a VPN, VPC peering, PrivateLink, or a controlled private network. If Internet exposure is unavoidable, enforce strict source restrictions, TLS, and strong authentication.

For example, internal applications use `broker-1.kafka.svc:9092`, while partner systems use `broker-1.kafka.example.net:19094`. Both endpoints can terminate on the same broker yet pass through different listeners, firewall rules, and security policies.

## 3. Configuring Multiple Listeners on a KRaft Broker

The example below illustrates a node running both broker and controller roles in a small environment. Production clusters should generally separate broker and controller into dedicated roles when resource and security boundary isolation is needed.

```properties
process.roles=broker,controller
node.id=1

controller.quorum.voters=1@broker-1.internal:9093,2@broker-2.internal:9093,3@broker-3.internal:9093

listeners=INTERNAL://0.0.0.0:9092,EXTERNAL://0.0.0.0:9094,CONTROLLER://0.0.0.0:9093
advertised.listeners=INTERNAL://broker-1.kafka.svc:9092,EXTERNAL://broker-1.kafka.example.net:19094

listener.security.protocol.map=INTERNAL:SASL_SSL,EXTERNAL:SASL_SSL,CONTROLLER:SSL
inter.broker.listener.name=INTERNAL
controller.listener.names=CONTROLLER
```

Key points to understand:

- `INTERNAL` and `EXTERNAL` are administrator-defined listener names; names do not have to be `PLAINTEXT`, `SSL`, or `SASL_SSL`.
- `listener.security.protocol.map` maps each listener name to a Kafka-supported protocol.
- `inter.broker.listener.name=INTERNAL` selects the path brokers use to communicate with one another.
- `controller.listener.names=CONTROLLER` specifies the listener used for KRaft controller traffic.
- `CONTROLLER` does not appear in `advertised.listeners`, because it is not an endpoint for application producers/consumers.
- `broker-1.kafka.example.net:19094` is the external endpoint clients must be able to reach. For instance, a TCP load balancer on port 19094 can forward to the broker's port 9094 listener.

Each broker must advertise its own dedicated address. Broker 2 must advertise Broker 2's DNS/port, and Broker 3 must advertise Broker 3's DNS/port. Do not copy the same `advertised.listeners` host across all brokers unless that endpoint routes accurately to each corresponding node.

`listeners` and `advertised.listeners` must be designed in sync with DNS, NAT/load balancers, and firewalls. If the public port changes, metadata must return the public port clients can reach, even if a load balancer forwards to a different internal port.

## 4. Listeners in KRaft Clusters with Separated Roles

KRaft has two distinct communication planes: broker traffic and controller quorum traffic. Do not treat the controller listener as a third client listener.

### Broker-Only Node

A broker-only node accepts client connections and communicates with peer brokers. It must know the controller listener to reach the quorum, without binding the controller listener as a client endpoint:

```properties
process.roles=broker
node.id=101

listeners=INTERNAL://0.0.0.0:9092,EXTERNAL://0.0.0.0:9094
advertised.listeners=INTERNAL://broker-1.kafka.svc:9092,EXTERNAL://broker-1.kafka.example.net:19094

listener.security.protocol.map=INTERNAL:SASL_SSL,EXTERNAL:SASL_SSL,CONTROLLER:SSL
inter.broker.listener.name=INTERNAL
controller.listener.names=CONTROLLER
controller.quorum.voters=1@controller-1.internal:9093,2@controller-2.internal:9093,3@controller-3.internal:9093
```

### Controller-Only Node

A controller-only node serves quorum traffic. Do not configure application listeners or advertise controller endpoints to producers/consumers:

```properties
process.roles=controller
node.id=1

listeners=CONTROLLER://0.0.0.0:9093
controller.listener.names=CONTROLLER
controller.quorum.voters=1@controller-1.internal:9093,2@controller-2.internal:9093,3@controller-3.internal:9093

listener.security.protocol.map=CONTROLLER:SSL
```

These snippets illustrate static quorum setups. When using a dynamic controller quorum or other deployment layouts, apply the exact quorum configuration for your Kafka version. All nodes must agree on the controller listener name and protocol mapping needed to communicate.

The controller listener should only be open among brokers/controllers belonging to the cluster. Block producers, consumers, and external systems from accessing this port at the firewall/security group. Never place controller addresses into `bootstrap.servers` of business applications.

## 5. Designing Endpoints for Each Network Zone

A deployment topology can be divided into zones:

```mermaid
flowchart TB
    subgraph EXT[External zone / partner network]
        APPX[Partner application]
    end
    subgraph EDGE[Network edge]
        LB[Private TCP load balancers / VPN]
    end
    subgraph BROKER[Kafka broker private network]
        B1[Broker 1\nInternal 9092 / External 9094]
        B2[Broker 2\nInternal 9092 / External 9094]
        B3[Broker 3\nInternal 9092 / External 9094]
    end
    subgraph CTRL[KRaft controller network]
        C1[Controller 1]
        C2[Controller 2]
        C3[Controller 3]
    end
    subgraph INT[Internal application network]
        APPI[Internal services]
    end
    APPX --> LB
    LB --> B1
    LB --> B2
    LB --> B3
    APPI --> B1
    APPI --> B2
    APPI --> B3
    B1 <--> B2
    B2 <--> B3
    B1 <--> C1
    B2 <--> C2
    B3 <--> C3
    C1 <--> C2
    C2 <--> C3
```

The diagram shows logical zones. In real deployments, controller quorum traffic may traverse a dedicated network interface; broker-to-broker and broker-to-controller traffic may also share a private subnet while maintaining clear firewall rules and policies.

### Minimal Connectivity Matrix

| Source | Destination | Port/listener | Rules |
|---|---|---|---|
| Internal application | Broker | Internal listener | Open only from subnets/services requiring Kafka |
| External/partner application | Broker via VPN/private edge | External listener | CIDR allowlist or private endpoint; dedicated authentication |
| Broker | Broker | Inter-broker listener | Allow only Kafka nodes within the cluster |
| Broker | Controller | Controller listener | Only brokers/controllers in the cluster |
| Controller | Controller | Controller listener | Only controller voters |
| Admin/jump host | Broker | Appropriate management listener | Via controlled management network; Kafka permissions still restricted |
| Monitoring | Broker/JMX/metrics endpoint | Dedicated metrics port | Allow only authorized monitoring systems |

Do not open all broker ports to an entire VPC or the Internet just to avoid connectivity errors. Rules should restrict by specific source, destination, port, and purpose. If a broker has multiple interfaces, verify which interface each listener binds to and which firewall rules govern each interface.

## 6. Load Balancers and NAT for Kafka External Listeners

Kafka does not behave like an HTTP service behind a simple round-robin load balancer. A bootstrap broker returns metadata containing the endpoint of every individual broker. Afterward, the client must connect to the exact broker leading a partition or designated for the operation.

Therefore, an external listener generally needs a stable per-broker endpoint:

| Broker | Advertised public/private edge endpoint | Backend |
|---|---|---|
| Broker 1 | `broker-1.kafka.example.net:19094` | Broker 1 `:9094` |
| Broker 2 | `broker-2.kafka.example.net:19094` | Broker 2 `:9094` |
| Broker 3 | `broker-3.kafka.example.net:19094` | Broker 3 `:9094` |

A separate bootstrap DNS name can point to one or more broker endpoints, yet post-bootstrap metadata must still provide individual broker endpoints and all of them must be reachable from the client network. Never configure all brokers to advertise a single round-robin load balancer that could route a connection meant for Broker ID 1 to Broker ID 2; clients will encounter node mismatches, metadata errors, or timeouts.

Some platforms provide one bootstrap service alongside multiple per-broker services. Check your operator or managed Kafka service behavior to ensure returned metadata hostnames/ports can be resolved and reached by clients.

### DNS and Certificates

`advertised.listeners` addresses must resolve from the client's network. If using split-horizon DNS, confirm each zone receives the proper records. With TLS, each broker certificate must have a SAN matching the hostname clients use in the advertised endpoint.

For example, if a broker advertises `broker-2.kafka.example.net`, its certificate must include the corresponding DNS SAN. If the certificate only includes `broker-2.kafka.svc`, external clients may establish TCP yet fail TLS hostname verification.

## 7. Securing Each Listener with TLS and SASL

Listeners only define endpoints and security protocols. Protecting data requires combining encryption, authentication, and authorization:

- **TLS/SSL:** encrypts traffic between clients and brokers and verifies broker identity via certificates. Mutual TLS can also authenticate clients via certificates.
- **SASL:** authenticates clients via a cluster-supported mechanism such as SCRAM or OAUTHBEARER. With `SASL_SSL`, SASL runs authentication inside the TLS-encrypted connection.
- **ACLs/authorizer:** restricts which principals may read/write topics, use consumer groups, create/delete topics, or perform other operations.
- **Network policies/firewalls:** restricts which sources may open TCP connections to a listener.

Network segmentation does not replace authentication or ACLs. A client inside a private subnet must still authenticate and receive only workload-scoped permissions. Conversely, SASL/ACLs do not replace firewalls: listeners should not be exposed to zones that do not need access.

Example listener mapping:

```properties
listener.security.protocol.map=INTERNAL:SASL_SSL,EXTERNAL:SASL_SSL,CONTROLLER:SSL
inter.broker.listener.name=INTERNAL
controller.listener.names=CONTROLLER
```

Brokers need suitable keystores/truststores for TLS. For SASL, configure mechanisms and credentials/JAAS per listener according to authentication policy. Internal and external listeners can share the same protocol while using distinct credentials, principals, and ACLs. Never hardcode passwords in committed files; use a secret manager or deployment platform secrets.

Just because both internal and external listeners use `SASL_SSL` does not require the two client groups to share principals. Create separate principals for each service/partner and grant least-privilege ACLs. For the controller listener, use authentication/encryption aligned with the cluster's KRaft model and never share controller credentials with business applications.

## 8. Listener-Specific Configuration

Kafka supports overriding certain properties per listener using the `listener.name.<listener-name>` prefix. The listener name in the property key is typically lowercase. Conceptual example:

```properties
listener.name.internal.ssl.client.auth=required
listener.name.external.ssl.client.auth=none

listener.name.internal.sasl.enabled.mechanisms=SCRAM-SHA-512
listener.name.external.sasl.enabled.mechanisms=SCRAM-SHA-512
```

This example illustrates setting separate policies, not a complete production configuration. `ssl.client.auth=required` forces internal clients to present certificates if the TLS listener uses mutual TLS; the external listener in this example does not require client certificates while still requiring SASL authentication. Appropriate truststores, keystores, SASL JAAS, and ACLs must be configured.

Not every Kafka property supports per-listener overrides. Check the configuration documentation for your running version before using listener-specific prefixes. If a property does not support overrides, listener-prefixed settings may be ignored or fail validation.

## 9. Rules for Choosing Inter-Broker and Controller Listeners

`inter.broker.listener.name` specifies the listener brokers use to connect to one another. Every broker must be able to resolve and reach the internal endpoints advertised for this listener. Do not route inter-broker traffic through an external listener without a clear architectural reason; internal replication and metadata traffic should remain on a private network.

In KRaft, `controller.listener.names` defines the listener reserved for controller communication. The controller quorum requires stable, low-latency connectivity. Only brokers/controllers belonging to the cluster should be allowed to connect to this port.

On combined `broker,controller` nodes, `listeners` can include all three endpoint types. On broker-only nodes, `listeners` contains broker endpoints while the controller listener is used to reach the controller quorum. On controller-only nodes, bind only the controller listener. In all cases, never put the controller listener in `advertised.listeners` intended for application clients.

## 10. Testing Connectivity from Every Network Zone

Do not test solely from the broker host. Test from the actual client runtime environment, because DNS, routing, firewalls, and certificates can differ across zones.

### Step 1: Test DNS and TCP

From an internal client:

```bash
nc -vz broker-1.kafka.svc 9092
```

From an external client:

```bash
nc -vz broker-1.kafka.example.net 19094
```

On Windows, you can use `Test-NetConnection -ComputerName broker-1.kafka.example.net -Port 19094`. Test every individual broker endpoint, not just the bootstrap endpoint.

### Step 2: Test TLS

```bash
openssl s_client -connect broker-1.kafka.example.net:19094 \
  -servername broker-1.kafka.example.net
```

Verify the certificate chain, hostname/SAN, certificate expiration, and CA trust. If using mTLS, the client must also supply its certificate/key.

### Step 3: Inspect Kafka Metadata

```bash
kcat -b broker-1.kafka.example.net:19094 -L \
  -X security.protocol=SASL_SSL \
  -X sasl.mechanism=SCRAM-SHA-512 \
  -X sasl.username=external-client \
  -X sasl.password="$KAFKA_PASSWORD"
```

Inspect the returned broker list. Every hostname and port in metadata must be reachable from the external client. If metadata contains `broker-1.kafka.svc:9092` or a private hostname unresolvable externally, fix `advertised.listeners` on the external listener.

### Step 4: Test Authentication and Authorization

Once metadata and TLS succeed, use `kafka-topics.sh`, `kafka-console-producer.sh`, or a test application with `--command-config`/client properties to verify the principal holds the right permissions on topics and groups. Distinguish authentication failures (SASL/TLS) from authorization failures (ACL) and network errors (timeout/refused).

## 11. Common Symptoms

| Symptom | Possible cause | What to check |
|---|---|---|
| Bootstrap succeeds but produce/fetch times out | Broker advertises an endpoint unreachable from client zone | Run `kcat -L`, inspect each `advertised.listeners` endpoint |
| `UnknownHostException` | Advertised DNS hostname fails to resolve | Check DNS from the exact client container/host |
| Connection refused | Wrong port, listener not bound, or firewall/LB backend closed | Check `listeners`, routing, and backend mapping |
| TLS hostname verification failed | SAN does not match advertised DNS | Check certificate for that exact broker and endpoint |
| SSL handshake failure | CA/truststore, protocol/cipher, or mTLS mismatch | Check TLS configs on both sides and certificate chain |
| SASL authentication failed | Wrong mechanism, credentials, or JAAS config | Check principal, mechanism, and injected secret |
| Topic/group authorization failed | ACL missing operation or resource | Check principal and ACLs on topic/group/cluster |
| Broker-to-broker timeout | Inter-broker listener advertises wrong private endpoint or firewall blocks | Check `inter.broker.listener.name` and internal path |
| KRaft quorum loses connectivity | Wrong controller listener, quorum endpoint, or firewall | Check controller DNS/ports and restrict to cluster nodes only |

A timeout does not automatically mean the broker is down. The broker may be completely healthy while the endpoint returned in metadata is unreachable from the client. Always diagnose in order: DNS → TCP → TLS → SASL → metadata → ACL.

## 12. Safe Rollout Procedure for Adding a New Listener

When adding an external listener to a live cluster, roll out step by step:

1. Define client groups, network zones, ports, DNS, and security policies required.
2. Create dedicated endpoints per broker; prepare private/public DNS or per-broker load balancers.
3. Issue certificates with SANs matching advertised hostnames and prepare trust chains.
4. Open firewalls by allowlist from the client zone to the external listener; never open the controller port.
5. Configure the listener, protocol mapping, and `advertised.listeners` individually on each broker per your Kafka version's rollout procedure.
6. Confirm broker-to-broker traffic continues using the internal listener and KRaft quorum remains healthy.
7. From the external network, test TCP, TLS, metadata, and test produce/consume using a restricted-privilege principal.
8. Migrate clients gradually to the external bootstrap endpoint; monitor connection errors, authentication failures, and request latency.
9. Decommission the old listener only after confirming no clients still use it.

Do not change `advertised.listeners` across all brokers simultaneously before DNS, firewalls, and load balancers are ready. One broker advertising a broken endpoint can cause intermittent failures whenever partition leaders reside on that broker.

## 13. Kafka Network Segmentation Checklist

- Clearly separate internal, external, inter-broker, and controller listeners.
- Use `listeners` to bind sockets and `advertised.listeners` to publish client-reachable endpoints.
- Ensure every broker has its own endpoint matching each network zone.
- Never advertise `0.0.0.0` or the controller listener to applications.
- Use private networks for inter-broker and KRaft controller traffic.
- Open firewalls with minimal source/destination/port rules; never expose all broker ports to the Internet.
- Use TLS and SASL/mTLS for clients as appropriate; grant ACLs by principal and topic/group.
- Ensure TLS SANs match advertised hostnames.
- Use per-broker L4 routing; never put a single round-robin load balancer as the advertised address for all broker IDs.
- Verify metadata from every network zone, not just bootstrap TCP.
- Monitor DNS, TLS, SASL, ACLs, broker connections, and KRaft quorum health.
- Test new listeners before migrating clients and remove old listeners only after migration completes.

Internal and external listeners enable one Kafka cluster to serve multiple network zones with distinct endpoints and security policies. `listeners` defines where the broker receives connections; `advertised.listeners` defines the addresses clients use after fetching metadata. In KRaft, the controller listener is a separate control plane that must stay isolated. Combined with per-broker routing, accurate DNS/certificates, firewall allowlists, TLS/SASL, and least-privilege ACLs, a cluster can provide both internal and external connectivity while maintaining clear network boundaries.
