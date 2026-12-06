# Structure of LEASE: time-to-live, request count, and metadata

RSocket provides a LEASE mechanism so one peer can limit the number of new requests the other peer is allowed to initiate over a period of time. This mechanism is useful when a server needs to protect resources, allocate quotas based on current load, or rate-limit interaction openings from clients.

A `LEASE` frame carries three pieces of information to understand clearly: time-to-live (TTL), granted request count, and optional metadata. TTL determines how long the sending permission lasts; request count determines how many interactions can be initiated; metadata adds context by application convention. These three parts play different roles and do not replace backpressure for data inside a stream.

## 1. Where does LEASE fit in the RSocket lifecycle?

When opening a connection, the requester can set the `L` flag in the `SETUP` frame to indicate that it will honor leasing granted by the responder. Once leasing is selected, the requester must wait for a valid lease before initiating requests. The responder can send `LEASE` frames to grant permissions over successive intervals.

```text
Requester / Client                         Responder / Server
       |                                           |
       |---------------- SETUP (L=1) ------------->|
       |                                           |
       |                  check and prepare        |
       |                                           |
       |<--------------- LEASE --------------------|
       |             TTL, request count            |
       |                                           |
       |---- REQUEST_RESPONSE -------------------->|
       |---- REQUEST_FNF -------------------------->|
       |---- REQUEST_STREAM ---------------------->|
       |                                           |
       |       count exhausted or TTL expired      |
       |                                           |
       |<--------------- new LEASE ----------------|
       |---- REQUEST_CHANNEL --------------------->|
```

LEASE is a connection-level frame with a stream ID of `0`. It is not a response to a specific request and carries no confirmation of business processing. It grants permission for the requester to initiate a number of new interactions within the stated duration.

If the requester does not enable leasing in `SETUP`, it is not bound by LEASE quotas under this mechanism and can initiate requests according to connection state and other system limits. Never set the `L` flag and then send requests before receiving a lease: the peer may reject the request or handle the connection according to protocol violation rules.

## 2. LEASE frame structure

A `LEASE` frame has the following primary fields:

| Field | Meaning | Unit / usage |
| --- | --- | --- |
| Stream ID | Identifies this as a connection-level frame | `0` |
| TTL | Duration the lease remains valid | Milliseconds (ms) |
| Request count | Maximum number of new requests allowed to initiate | Number of requests |
| Metadata | Optional supplementary data defined by application convention | Metadata bytes |

The two numeric fields—TTL and request count—are unsigned 32-bit values in the frame under RSocket's binary format. TTL is measured in milliseconds; request count is the integer number of granted interactions. Before encoding, the TTL value after conversion to milliseconds must fit within the unsigned 32-bit range. At the application layer, use a sufficiently wide numeric type so values are not corrupted during conversion. Metadata is optional; if no extra context is needed, the frame can omit metadata.

An illustrative grant example:

```text
LEASE
  streamId     = 0
  ttl          = 5000 ms
  requestCount = 100
  metadata     = (optional) policy information
```

In this example, the requester has permission to initiate at most 100 requests within the lease's 5 seconds. When either condition occurs—all 100 requests are used or the TTL expires—the requester must not continue initiating requests under that grant. It must wait for a new lease.

TTL is not a per-request timeout. A request initiated within the lease validity period may continue running after the TTL expires, governed by that request's own timeout and stream lifecycle. TTL limits the time window for initiating new requests.

## 3. TTL: validity duration of sending permission

TTL (*Time To Live*) indicates how long a grant remains valid. RSocket expresses TTL in milliseconds. Upon receiving a lease, the requester tracks the expiration time and uses the sending permission only while it remains valid.

Examples:

| Granted TTL | Request count | Meaning |
| --- | ---: | --- |
| 1,000 ms | 10 | At most 10 requests within 1 second |
| 5,000 ms | 100 | At most 100 requests within 5 seconds |
| 30,000 ms | 500 | At most 500 requests within 30 seconds |

Suppose the server grants a 5-second TTL and 100 requests:

- Client uses all 100 requests after 2 seconds: the client must wait for the next lease even though 3 seconds of TTL remain.
- Client uses only 20 requests in 5 seconds: the 80 unused credits also expire when the TTL ends.
- Client receives a new lease after the old grant expires: the client uses the allowance from the new grant.

Do not use the device's wall-clock calendar to compute TTL manually because system clocks can be adjusted or skewed across machines. The runtime should track duration using a monotonic clock as implemented by the RSocket library. Applications should not derive deadlines manually using `LocalDateTime.now()`.

A TTL of `0` or an invalid value must be handled according to protocol and implementation rules. Never interpret boundary values as an infinite lease. In application configuration, use a positive TTL long enough to cover network round-trips and expected processing time.

## 4. Request count: allowance counted per interaction

Request count is the number of new requests a requester is allowed to initiate while the lease remains valid. One request is counted when opening an interaction, regardless of whether that interaction returns one or many payloads.

Initiating interactions that consume the allowance include:

- `REQUEST_RESPONSE`: one request-response consumes one credit.
- `REQUEST_FNF`: one fire-and-forget consumes one credit.
- `REQUEST_STREAM`: one request-stream consumes one credit, even if the responder emits many payloads.
- `REQUEST_CHANNEL`: one request-channel consumes one credit, even if both sides exchange many payloads over the channel.

Frames continuing an existing interaction—such as `PAYLOAD`, `REQUEST_N`, `CANCEL`, or `COMPLETE`—are not new requests and do not consume additional lease request count. This is a crucial difference between interaction-initiation quotas and stream backpressure.

For example, a lease with a request count of 3 can be used to open:

```text
1. REQUEST_RESPONSE  -> 2 credits remaining
2. REQUEST_CHANNEL   -> 1 credit remaining
3. REQUEST_FNF       -> 0 credits remaining

PAYLOAD in an active channel does not deduct additional quota.
REQUEST_N to regulate demand also does not deduct additional quota.
```

When request count reaches 0, the requester must stop initiating new requests until it receives the next lease. Already opened interactions continue to follow their own stream, timeout, and cancellation rules.

## 5. How TTL and request count work together

A lease has two independent limits:

- Time-based limit: the grant is no longer valid after TTL.
- Count-based limit: the grant has no permission left to initiate requests after request count is exhausted.

The requester may open a request only when both conditions hold: the lease has not expired and the request count is greater than 0.

```text
                 Receive LEASE
                       |
                       v
              +------------------+
              | TTL still valid? |
              +------------------+
                | Yes       | No
                v           v
        +----------------+  Wait for new LEASE
        | Count > 0 ?    |
        +----------------+
          | Yes      | No
          v          v
      Send request   Wait for new LEASE
      decrement count by 1
          |
          +------ re-check TTL and count
```

For example, the server grants 50 requests for 10 seconds. If the client sends 10 requests per second, the quota runs out after 5 seconds. If the client sends only 2 requests per second, the TTL expires before the quota is exhausted. In either case, whichever limit is reached first determines when the client must stop opening new requests.

## 6. Metadata in the LEASE frame

Metadata is an optional section for the responder to send extra information alongside the grant. It is encoded according to the RSocket connection's metadata convention; if the connection uses composite metadata, the metadata can contain multiple entries with distinct MIME types.

The protocol defines the meaning of TTL and request count. Supplementary metadata content is typically defined by application convention. For example, metadata might describe:

- The name of the quota policy the server is applying, such as `telemetry-standard`.
- The resource group or service scope the grant targets.
- Priority level or hints for the client to adjust its sending schedule.
- Version identifier of the application metadata structure.

An illustrative human-readable metadata example:

```json
{
  "policy": "telemetry-standard",
  "scope": "device-group-7",
  "policyVersion": 2
}
```

This is merely an example of application content; the actual frame contains metadata bytes and decoding depends on the agreed metadata MIME type. Metadata does not alter the TTL or request count encoded in the protocol fields. If metadata states `policy=priority` while request count is only 10, the client still has only 10 credits under that grant.

Do not treat quota metadata as proof of authentication or access rights. The server must still authenticate the requester and enforce limits server-side. Avoid putting tokens, passwords, or secrets into LEASE metadata because metadata can appear in logs or observability tools if not carefully protected.

## 7. Direction of lease grants in a connection

In the RSocket protocol, the responder sends `LEASE` to the requester to limit requests initiated by the requester on that connection. In a typical client-server connection, the server is the responder issuing grants and the client is the requester consuming the quota.

- The server grants leases to the client: the client is allowed to open requests to the server according to TTL and request count.
- The client does not send `LEASE` back to grant quota to the server on the same connection under the standard LEASE mechanism.
- If the server proactively opens requests back to the client, those requests are not limited by the grant the server issued to the client. To limit this direction, the application needs an appropriate business-level rate limit or quota policy.

The `L` flag in `SETUP` signals that the requester will comply with LEASE frames from the responder. When this flag is enabled, the requester must not send requests before receiving a valid grant. The responder issuing leases needs to proactively emit `LEASE` frames according to load and resource policies. If the application does not use leasing, do not enable this flag and assume requests can still be sent freely.

## 8. Leases do not replace backpressure

Leases and backpressure control two different things:

| Mechanism | What does it limit? | Example |
| --- | --- | --- |
| LEASE | Number of new interactions initiated within TTL | At most 100 requests in 5 seconds |
| Reactive Streams demand | Number of payloads emitted in a stream per subscriber demand | Subscriber requests 20 more items |
| Application rate limit | Business rate per user, tenant, or device | At most 10 control commands per second for a device |
| Connection limit | Number of concurrent connections or channels | At most 500 active channels |

For example, a client opens `REQUEST_STREAM` while the lease has credits. This request consumes one request count. Afterward, the server can emit thousands of payloads if the subscriber keeps requesting and stream limits allow. Leases do not limit the number of payloads inside an already opened stream.

Similarly, a `REQUEST_CHANNEL` consumes one credit when opening the channel. The command and result payloads exchanged afterward are regulated by bidirectional demand, without deducting additional LEASE quota for each payload.

Therefore, the server needs to combine interaction-initiation quotas with backpressure, channel limits, business rate limits, and payload size limits to protect overall resources.

## 9. Designing server-side quota policies

The server can grant leases based on load and service tier. A policy can consider:

- Number of active requests and open streams/channels.
- CPU, memory, queue depth, and processing latency.
- Client tenant, device type, or service tier.
- Recent request rate and overload error count.
- Maximum limit per connection and total limit across the server.

Illustrative policy example:

| Server state | TTL | Request count | Intent |
| --- | ---: | ---: | --- |
| Low load | 5 seconds | 100 | Allow clients to create many interactions |
| Medium load | 3 seconds | 30 | Reduce new requests |
| Near overload threshold | 1 second | 5 | Strictly restrict new requests |

The numbers above are only examples to illustrate policy; real systems must benchmark and tune according to the cost of each interaction. A long request-stream can consume far more resources than a short request-response, even though both deduct one unit of request count. Thus request count is not an exact measure of CPU or memory cost.

The server should avoid granting more quota than remaining processing capacity. When granting to multiple clients, manage the global budget so total granted permissions do not exceed resource protection targets. Account for credits that have been granted but not yet consumed and the remaining validity time of active grants.

## 10. Configuration and operation examples with Java/Spring

At the application layer, a lease-granting policy can be modeled with a structure holding TTL, request count, and metadata:

```java
public record LeasePolicy(
        Duration ttl,
        long requestCount,
        byte[] metadata
) {
    public LeasePolicy {
        if (ttl == null || ttl.isZero() || ttl.isNegative()) {
            throw new IllegalArgumentException("TTL must be positive");
        }
        if (requestCount < 0 || requestCount > 0xFFFF_FFFFL) {
            throw new IllegalArgumentException("requestCount must fit an unsigned 32-bit field");
        }
    }
}
```

Example creating a policy:

```java
LeasePolicy policy = new LeasePolicy(
        Duration.ofSeconds(5),
        100,
        "policy=telemetry-standard".getBytes(StandardCharsets.UTF_8)
);
```

`LeasePolicy` is an illustrative domain model, not a standard RSocket class. When integrating, convert the policy into a lease using the API of the RSocket Java version in use and configure the connector/responder sides accordingly. In Spring, you can supply a configured `RSocketConnector` to `RSocketRequester` via its builder; lease emission must be configured on the responder/server side. Specific method names and APIs may differ by library version.

Client-side example creating a requester with a configured connector:

```java
RSocketConnector connector = createConfiguredConnector();

RSocketRequester requester = RSocketRequester.builder()
        .rsocketConnector(connector)
        .tcp("localhost", 7000);
```

`createConfiguredConnector()` represents configuring the connector according to the RSocket Java version in use, including enabling leasing support if the client must honor leases. This is an illustrative integration point; verify the actual version's API rather than copying assumed configuration names.

On the client side, the application usually does not need to deduct quota alongside the library if the RSocket requester already manages leases. If there is a separate application scheduler layer, it can observe quota state to coordinate work, but the final decision must still obey the lease managed by the protocol runtime.

## 11. Testing TTL, request count, and metadata

Testing leasing must verify both sending permission and when that permission expires.

| Case | Outcome to verify |
| --- | --- |
| Valid lease received | Requester can initiate requests |
| No lease received yet when `L=1` | Requester does not send new requests yet |
| Request count exhausted | Requester stops initiating requests even if TTL remains |
| TTL expires before count is exhausted | Remaining credits lose validity |
| New lease received | Requester continues under the new valid grant |
| Metadata present | Metadata is decoded per the agreed MIME type |
| Invalid metadata | Application handles per policy; does not misinterpret TTL/count |
| Long request-stream | Only interaction initiation consumes quota; subsequent payloads follow demand |
| Long request-channel | Opening channel consumes one quota; bidirectional payloads do not deduct new request counts |
| Server grants lease to client | Client honors grant when initiating requests to server; reverse-direction requests initiated by server need a separate limiting policy |

To test TTL without slowing down tests, use a controllable clock if the application policy layer supports it. For protocol integration tests, use short yet stable durations, waiting via signals or deadlines rather than arbitrary `Thread.sleep`.

In addition, test that the server does not grant total quota exceeding budget, requests are rejected when out of permissions, and in-flight interactions still complete per policy when a lease expires. Do not confuse lease expiration with canceling already opened streams.

## 12. Common design mistakes

**Confusing TTL with request timeout.** TTL only limits when new requests can start. Timeouts for an active interaction must be configured separately.

**Confusing request count with payload count.** A request-stream or request-channel consumes only one credit upon initiation; subsequent payloads belong to the same stream.

**Limiting in only one direction.** Leases are granted in the responder-to-requester direction. Bidirectional systems must define policies for each direction.

**Treating metadata as mandatory protocol data.** TTL and request count are the two primary quota fields. Metadata is optional and carries meaning per application contract.

**Adding quotas arbitrarily.** Applications should let the RSocket runtime manage grant lifecycles and use only library-provided APIs. Do not manually add request counts across frames without clearly understanding the implementation's semantics.

**Assuming leases protect the entire system.** Leases limit the number of new interactions, but do not replace backpressure, rate limits, connection limits, payload limits, or cost controls for long streams.

## 13. Implementation checklist

- [ ] Identify which requesters will honor leasing and enable the `L` flag in `SETUP` accordingly.
- [ ] Configure the responder to grant leases based on load and resource budget.
- [ ] Choose a positive TTL matching expected request-scheduling windows.
- [ ] Choose request count based on interaction cost and service tier.
- [ ] Determine whether metadata is needed, which MIME type is used, and the metadata schema/version.
- [ ] Do not send requests when no lease exists, TTL has expired, or request count is exhausted.
- [ ] Do not deduct quota per payload or `REQUEST_N` in an active stream.
- [ ] Remember that standard LEASE is granted by the responder to the requester; limiting reverse-direction requests requires a separate application policy.
- [ ] Combine leases with backpressure, rate limits, channel limits, and load monitoring.
- [ ] Test TTL expiration, count exhaustion, new leases, metadata, and long streams.

LEASE is a mechanism for granting request-initiation permission by time and count. When TTL, request count, and metadata are properly understood, applications can balance load across multiple clients while keeping active streams running. Treat quotas as one part of a resource protection policy and combine them with backpressure and business limits to operate RSocket reliably.
