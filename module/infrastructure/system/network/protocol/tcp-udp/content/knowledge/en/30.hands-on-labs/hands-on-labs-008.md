# Testing Retries and Deduplication for UDP Messages

UDP sends independent datagrams and does not automatically confirm whether the peer received or processed a message. If a client sends a request and gets no response, the client cannot tell for sure whether the request was lost on the wire, the server never processed it, or the server finished processing it but the response was lost.

Therefore, UDP retries must be designed at the application layer. A client can resend a request after a timeout, but resending can cause the server to execute the same operation multiple times. To prevent duplicate side effects, each logical operation needs a **stable request ID**; the server caches the result by ID and returns the cached result when receiving a retry.

This hands-on lab creates a UDP client/server running on loopback. The server increments a counter when receiving a command, stores the result by request ID, and intentionally drops the first response. The client times out and resends the exact same message. The server recognizes the duplicate and returns the cached response without incrementing the counter a second time.

## 1. What Can Happen When Sending UDP?

Suppose a client sends an `increment counter` request to a server. Several outcomes are possible:

| Scenario | What the Client Observes | What the Server May Have Done |
|---|---|---|
| Request lost | No ACK received | Never received and never processed |
| Request arrived, server processed, ACK lost | No ACK received | Already executed the operation |
| Request delayed | Timeout before request arrives | May process after client timeout |
| ACK delayed | Client already retried or moved on | Server may have processed earlier request |
| Request retried and arrives multiple times | May receive multiple responses | Risk of executing operation multiple times without deduplication |

UDP provides no transport-layer ACKs, sequence numbers, or retransmissions. Applications must define these fields if business logic requires them.

The hardest part is that **a timeout does not prove the operation failed**. If the server already committed but the ACK was lost, the client must retry with the same ID or query the operation's status; it must not generate a new ID for the same logical action.

## 2. Distinguishing Retry, Duplicate Detection, and Idempotency

These three concepts are related but distinct:

- **Retry:** resending a request when no response arrives within a timeout.
- **Duplicate detection:** recognizing that a request has already been processed, typically via request ID or sequence number.
- **Idempotency:** ensuring that sending the same logical operation multiple times produces no additional side effects after the first execution; subsequent attempts return the recorded result.

For example, setting a target temperature to 22°C can be idempotent if applying the same command multiple times leaves the system in the same state. Adding 1 to a counter is not naturally idempotent: executing it twice yields a different result. Combining a request ID with a result store lets the server execute the operation once per logical action.

| Approach | When Request Is Retried | Outcome |
|---|---|---|
| No request ID | Server cannot recognize the resend | May execute twice |
| Generate new ID per retry | Each send looks like a new operation | Deduplication fails completely |
| Keep same ID, server only stores ID | Can skip duplicates | Still need to store result to reply |
| Keep same ID, store ID + fingerprint + result | Duplicate recognized and cached result returned | Appropriate for operations with side effects |

The request ID must be generated once per logical operation, before the first send attempt. All retries of that operation must reuse the same ID and business payload.

## 3. Application Protocol for the Lab

This lab uses small JSON payloads inside a single UDP datagram. The client sends:

~~~json
{
  "client_id": "sensor-A",
  "request_id": "a-unique-operation-id",
  "operation": "increment_counter",
  "payload": {
    "value": 1
  }
}
~~~

The server replies:

~~~json
{
  "client_id": "sensor-A",
  "request_id": "a-unique-operation-id",
  "status": "committed",
  "result": {
    "counter": 1
  }
}
~~~

Field roles:

| Field | Purpose |
|---|---|
| `client_id` | Partitions request IDs by client or principal |
| `request_id` | Unique identifier for the logical operation |
| `operation` | Type of operation requested of the server |
| `payload` | Business parameters |
| `status` | Application-defined processing status |
| `result` | Result to return on retries |

The server also computes a fingerprint over the canonicalized request. If the same `(client_id, request_id)` arrives with a different fingerprint, the server rejects it because one ID must not represent two different payloads.

In a real system, `client_id` must be bound to an authenticated identity. Never trust a client ID field sent over the network without proper authentication.

## 4. UDP Server: Caching Results and Skipping Duplicate Side Effects

Save the following as `udp_server.py`. The server binds to loopback port `9100`. To demonstrate a lost ACK, the server intentionally skips sending the response for the first valid operation after storing the result. When the client retries with the same request ID, the server returns the stored result without incrementing the counter again.

~~~python
import hashlib
import json
import socket

HOST = "127.0.0.1"
PORT = 9100
MAX_DATAGRAM = 1200

# Demo only: in-memory state is lost when the process restarts.
dedupe_store = {}
counter = 0
drop_first_ack = True


def encode_json(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def make_error(client_id, request_id, message):
    return {
        "client_id": client_id,
        "request_id": request_id,
        "status": "rejected",
        "error": message,
    }


def main():
    global counter, drop_first_ack

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((HOST, PORT))
        print(f"UDP server listening on {HOST}:{PORT}")

        while True:
            raw, peer = sock.recvfrom(MAX_DATAGRAM + 1)

            if len(raw) > MAX_DATAGRAM:
                print("Dropped oversized datagram from", peer)
                continue

            try:
                request = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                sock.sendto(encode_json(make_error("", "", "invalid JSON")), peer)
                continue

            if not isinstance(request, dict):
                sock.sendto(encode_json(make_error("", "", "request must be an object")), peer)
                continue

            client_id = request.get("client_id")
            request_id = request.get("request_id")

            if not isinstance(client_id, str) or not client_id or len(client_id) > 64:
                sock.sendto(encode_json(make_error("", "", "invalid client_id")), peer)
                continue

            if not isinstance(request_id, str) or not request_id or len(request_id) > 64:
                sock.sendto(encode_json(make_error(client_id, "", "invalid request_id")), peer)
                continue

            # Canonical serialization makes the fingerprint independent
            # of JSON whitespace and object-key order.
            fingerprint = hashlib.sha256(encode_json(request)).hexdigest()
            dedupe_key = (client_id, request_id)

            if dedupe_key in dedupe_store:
                saved_fingerprint, saved_response = dedupe_store[dedupe_key]

                if fingerprint != saved_fingerprint:
                    response = make_error(
                        client_id,
                        request_id,
                        "request_id reused with different content",
                    )
                    sock.sendto(encode_json(response), peer)
                    print("Rejected reused ID with changed payload:", dedupe_key)
                    continue

                # Duplicate: return the previous result without re-running
                # the operation or changing the counter.
                print("Duplicate request; returning cached result:", dedupe_key)
                sock.sendto(encode_json(saved_response), peer)
                continue

            operation = request.get("operation")
            payload = request.get("payload", {})

            if operation != "increment_counter" or not isinstance(payload, dict):
                response = make_error(client_id, request_id, "unsupported operation")
                sock.sendto(encode_json(response), peer)
                continue

            value = payload.get("value")
            if not isinstance(value, int) or isinstance(value, bool):
                response = make_error(client_id, request_id, "value must be an integer")
                sock.sendto(encode_json(response), peer)
                continue

            # Apply the side effect once for this key in this running demo.
            counter += value
            response = {
                "client_id": client_id,
                "request_id": request_id,
                "status": "committed",
                "result": {"counter": counter},
            }

            # Save fingerprint and result before sending the ACK.
            dedupe_store[dedupe_key] = (fingerprint, response)
            print(f"Applied operation once. counter={counter}, key={dedupe_key}")

            if drop_first_ack:
                drop_first_ack = False
                print("DEMO: intentionally dropping the first ACK")
                continue

            sock.sendto(encode_json(response), peer)


if __name__ == "__main__":
    main()
~~~

A critical detail is that the server stores the fingerprint and response **before** sending the ACK. If the ACK is lost, the retry finds the stored key and receives the cached response. In this demo code, the dedupe store and counter live in RAM only; restarting the server clears them.

## 5. UDP Client: Timeout and Retry with the Same Request ID

Save the following as `udp_client.py`. The client generates the request ID once, serializes the request once, and resends those exact bytes on timeout. Because the server intentionally drops the first ACK, the first send times out and the subsequent retry receives the stored response.

~~~python
import json
import socket
import uuid

SERVER = ("127.0.0.1", 9100)
CLIENT_ID = "sensor-A"
ACK_TIMEOUT_SECONDS = 1.0
MAX_ATTEMPTS = 4


def main():
    request_id = str(uuid.uuid4())

    request = {
        "client_id": CLIENT_ID,
        "request_id": request_id,
        "operation": "increment_counter",
        "payload": {"value": 1},
    }
    packet = json.dumps(
        request, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")

    print("Operation request_id:", request_id)

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(ACK_TIMEOUT_SECONDS)

        for attempt in range(1, MAX_ATTEMPTS + 1):
            print(f"Attempt {attempt}/{MAX_ATTEMPTS}: sending same request ID")
            sock.sendto(packet, SERVER)

            try:
                raw_response, peer = sock.recvfrom(2048)
            except socket.timeout:
                print("ACK timeout; the operation result is unknown")
                continue

            if peer != SERVER:
                print("Ignoring response from unexpected peer:", peer)
                continue

            try:
                response = json.loads(raw_response.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                print("Ignoring malformed response")
                continue

            if response.get("request_id") != request_id:
                print("Ignoring response for another request")
                continue

            if response.get("client_id") != CLIENT_ID:
                print("Ignoring response for another client")
                continue

            if response.get("status") == "committed":
                print("Operation committed:", response["result"])
            else:
                print("Operation rejected:", response.get("error"))
            break
        else:
            print(
                "No valid ACK after all attempts. "
                "The final operation status is unknown; query by request_id."
            )


if __name__ == "__main__":
    main()
~~~

Every retry uses the exact same `request_id` and `packet`. Do not generate a new UUID inside the retry loop. Generating a new ID per attempt causes the server to treat each retry as a distinct operation and increment the counter multiple times.

## 6. Running the Lab and Observing a Lost ACK

Open two terminals in the same directory.

Terminal 1 — run server:

~~~bash
python udp_server.py
~~~

Initial output:

~~~text
UDP server listening on 127.0.0.1:9100
~~~

Terminal 2 — run client:

~~~bash
python udp_client.py
~~~

The client sends the initial request, waits for an ACK, and times out. The server has incremented the counter, saved the result, and intentionally dropped the ACK. The client resends the same request ID; the server detects the duplicate and returns the cached response.

Expected client output:

~~~text
Operation request_id: <generated-id>
Attempt 1/4: sending same request ID
ACK timeout; the operation result is unknown
Attempt 2/4: sending same request ID
Operation committed: {'counter': 1}
~~~

Expected server output:

~~~text
Applied operation once. counter=1, key=('sensor-A', '<generated-id>')
DEMO: intentionally dropping the first ACK
Duplicate request; returning cached result: ('sensor-A', '<generated-id>')
~~~

The counter remains `1`. The server did not re-execute the operation on the retry.

Running a new client generates a new request ID and executes a new operation, so the counter increments to `2`. That is the right behavior: two different IDs represent two different logical operations.

## 7. Testing Failure Scenarios

### Test A — ACK Lost After Server Processing

This is the default simulated scenario. The server stores the result, drops the first ACK, and returns the cached result when the client retries. Expectation: the counter increments only once.

### Test B — Multiple Client Retries

You can lower the client timeout to `0.1` seconds or increase load to observe multiple sends. All retries must preserve the request ID. The server may receive one or more duplicates; every valid duplicate receives the same cached result.

### Test C — Same ID with Different Payload

Keep the `client_id` and `request_id` of a previously processed request, but change `payload.value` from `1` to `5`. The server computes a different fingerprint and returns `rejected`. It must not execute a second operation.

A request ID represents only one logical payload. Reusing an ID for different content is a protocol violation or sign of a client bug.

### Test D — Server Not Running

Stop the server and run the client. The client times out across all attempts. The operation result remains unconfirmed. Once the server restarts, the client can retry with the same request ID if the operation has not expired and policy allows it.

In this demo, restarting the server wipes the counter and dedupe store. Real systems must persist state durably if recovery across restarts is required.

### Test E — Retrying with a New Request ID

Modify the client to generate a new UUID for each retry. The server treats every packet as a new operation and increments the counter multiple times. This is a common mistake when retrying operations with side effects.

## 8. Observing UDP Packets with Wireshark or tcpdump

Start capturing on loopback before running the client.

Linux:

~~~bash
# Watch UDP port 9100
sudo tcpdump -ni lo -nn -tttt 'udp port 9100'

# Save packets to open in Wireshark
sudo tcpdump -ni lo -s 0 -w udp-retry-lab.pcap 'udp port 9100'
~~~

Windows: select Npcap Loopback Adapter in Wireshark, then apply the display filter:

~~~text
udp.port == 9100
~~~

In the capture, you will see the client send the request datagram, the server send no first response, the client resend the request, and the server send the response. Because the payload is unencrypted, Wireshark can display the JSON. Inspect `request_id` in each datagram to verify that the transmissions belong to the same operation.

UDP has no sequence number in its header. Request ID in the payload is an application-defined field; Wireshark does not inherently understand its idempotency semantics without a custom dissector.

## 9. Designing Timeouts and Backoff

Do not retry continuously in an unbounded loop. Retrying too fast can amplify load when the server or network is already overloaded.

A baseline policy:

1. Set the ACK timeout according to expected RTT and processing time.
2. On timeout, resend the exact same request ID and content.
3. Increase wait intervals via exponential backoff.
4. Add random jitter so multiple clients do not retry in lockstep.
5. Bound the retry count or total deadline.
6. After exhausting retries, mark the status as **unknown/pending**, do not assume the operation failed.
7. Query status by request ID or wait for a reconciliation mechanism.

Illustrative backoff schedule with a 0.5-second initial timeout, multiplier of 2, and 4-second cap:

| Attempt | ACK Wait Before Next Attempt |
|---:|---:|
| 1 | 0.5 seconds |
| 2 | 1 second |
| 3 | 2 seconds |
| 4 | 4 seconds |
| After limit | Stop or switch to status lookup |

This is only an example, not a universal default. Choose timeouts based on RTT, processing duration, business deadlines, and network characteristics. Full jitter can be used: pick a random delay between `0` and the current backoff cap.

## 10. How Do Request ID, Sequence Number, and ACK Differ?

| Field | Purpose | Scope |
|---|---|---|
| Request ID | Identifies one logical operation across retries | Per business request |
| Sequence number | Indicates order within a stream or session | Per client/session/stream |
| ACK ID | Indicates which request was received or processed | Response to a specific request |
| Timestamp | Records creation/send time for latency measurement or deadlines | Observability and policy |
| Idempotency key | Key for the server to look up the result of an executed operation | Business side effects |

A request ID does not automatically order datagrams. If an application requires ordering, it must add a sequence number and rules for handling out-of-order arrivals. One request may arrive after a subsequent request; the server must decide whether to buffer, reject, or process independently.

ACKs also require clear semantics:

- `received`: server received and parsed the request.
- `accepted`: server accepted responsibility or queued the request.
- `committed`: business side effect has been durably persisted per application guarantees.
- `completed`: all asynchronous work is finished.
- `rejected`: request was refused or invalid.

Never return `committed` before business state is actually committed. If the server processes asynchronously, it can return `accepted` with a job ID and provide a query/status API for the client to track the final outcome.

## 11. Deduplication in Real Systems

An in-memory dedupe store is sufficient only for a lab. Production needs to decide:

- Is the dedupe key scoped by tenant, client, account, or operation type?
- How long are request IDs retained?
- Is the response payload stored to return on retries?
- If the same ID arrives with a different payload, which error does the system return?
- If two workers receive the same request concurrently, which lock or transaction prevents both from executing?
- If the server crashes mid-operation, how does the next retry recover?
- Once an ID expires, can a stale client still retry?

An idempotency table in a database might look conceptually like:

~~~sql
CREATE TABLE idempotency_records (
    principal_id   VARCHAR(128) NOT NULL,
    request_id     VARCHAR(128) NOT NULL,
    request_hash   CHAR(64) NOT NULL,
    status         VARCHAR(32) NOT NULL,
    response_json  TEXT,
    created_at     TIMESTAMP NOT NULL,
    expires_at     TIMESTAMP,
    PRIMARY KEY (principal_id, request_id)
);
~~~

When processing a request, the server should persist the idempotency record and business side effect in the same transaction when they share the same database:

1. Authenticate the principal and validate the request.
2. Begin a transaction.
3. Insert or lock the `(principal_id, request_id)` record.
4. If the record is complete and the hash matches, read the saved response.
5. If the record exists with a different hash, roll back and reject.
6. If it is a new request, apply the business state change.
7. Store the response and `committed` status.
8. Commit the transaction.
9. Send the `committed` ACK only after commit.

A unique constraint resolves races between two nearly simultaneous retries. The application must handle unique-key conflicts by reading the record created by the other worker rather than applying the side effect a second time.

If the side effect is external to the database—such as calling a payment service or controlling hardware—a single database transaction cannot cover the external call. You need an idempotency key supported by the downstream service, a transactional outbox, a stateful workflow, or reconciliation.

## 12. Why Can't UDP Retries Alone Promise "Exactly Once"?

The network can drop requests, drop ACKs, duplicate datagrams, or reorder them. A client may retry because it does not know whether the server processed the request. There is no way for the client to deduce certainty solely from an absent ACK.

A practical design typically achieves:

- **At-least-once delivery attempt:** the client retries until receiving a response or hitting a deadline; the server may receive multiple copies.
- **At-most-once side effect within the idempotency store's scope:** the server uses a unique key and caches results so committed operations are not reapplied.
- **Queryable outcomes:** the client queries status by request ID when ACKs fail to arrive.

Business-level "exactly once" can only be modeled when deduplication state and side effects are durably coordinated and every downstream dependency supports idempotency or reconciliation. Adding ACKs and retries to UDP alone does not create an exactly-once guarantee.

## 13. Protecting Retries from Overload and Abuse

Retries increase traffic. When a server is slow or the network drops packets, many clients retrying together can cause a retry storm.

Essential safeguards include:

- Exponential backoff and jitter.
- Bounded retry counts and overall deadlines.
- Per-client/principal rate limits.
- Bounds on datagram size and pending request counts.
- Bounds on stored dedupe IDs and retention time.
- Monitoring timeout, retry, duplicate, and rejection rates.
- Never sending large ACK responses to unauthenticated small requests; prevent traffic amplification.
- Authenticating messages with DTLS or appropriate cryptography when needed.
- Replay protection based on principal, request ID, deadline, and business policy.

Never use the UDP checksum as an authentication mechanism. Checksums detect certain data corruption errors; they do not prove sender identity or prevent spoofing.

## 14. Measuring and Diagnosing Retry Behavior

Log with request IDs to correlate sends and processing:

| Metric/Log | Question Answered |
|---|---|
| `requests_received_total` | How many datagrams did the server receive? |
| `requests_committed_total` | How many new operations committed? |
| `duplicate_requests_total` | How many retries/duplicates were detected? |
| `ack_timeout_total` | How many times did the client time out? |
| `retry_attempts_total` | How many send attempts did each request need? |
| `request_processing_seconds` | How long did server processing take? |
| `idempotency_conflict_total` | Were any IDs reused with different payloads? |
| `pending_unknown_total` | How many requests exhausted retries with unknown status? |

One request ID showing multiple receives but only one commit indicates deduplication is working. If receives and commits rise together with retry attempts, inspect the idempotency key, transaction, and how the client generates IDs.

Packet captures via tcpdump/Wireshark show whether datagrams were sent/received at the observation point. Application logs show whether requests were parsed, committed, or rejected. Combining both separates packet loss from ACK loss and processing errors.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Generating a new request ID per retry | Server treats each attempt as a new operation | Generate the ID once before the retry loop |
| Server applies side effect before saving idempotency record | Crash can let a retry repeat the side effect | Write record and side effect in the same transaction when possible |
| Storing only request ID without response | Server detects duplicate but cannot return the exact prior result | Store fingerprint, status, and response |
| Same ID with different payload | One key represents two meanings | Compare fingerprints and reject conflicts |
| ACK means "received" but client assumes "committed" | Client reports success prematurely | Define clear ACK states |
| Retrying continuously without backoff | Causes retry storms and worsens congestion | Backoff, jitter, rate limits, and deadlines |
| Dedupe cache expires too early | Stale retries can re-execute | Size retention to cover retry window and business risk |
| Storing dedupe state only in RAM | Restarts wipe history | Use durable storage for critical side effects |
| Trusting self-declared `client_id` in packet | Client spoofing or namespace collisions | Bind idempotency keys to an authenticated principal |
| Calling retries "exactly-once" | Ignores crash windows and external dependencies | Accurately describe delivery attempts, idempotent effects, and reconciliation |

## 16. UDP Retry Design Checklist

- [ ] Every logical operation has a unique request ID.
- [ ] The client creates the ID once and keeps it unchanged across all retries.
- [ ] Retries resend the exact same content or fingerprint.
- [ ] The server persists the fingerprint and response of processed operations.
- [ ] Duplicates receive the cached response without repeating side effects.
- [ ] Same ID with different content is rejected.
- [ ] Deduplication and side effects are committed consistently.
- [ ] ACKs distinguish `received`, `accepted`, `committed`, and `completed`.
- [ ] Timeouts, backoff, jitter, retry limits, and deadlines are defined.
- [ ] The client has a way to query status when the outcome is unknown.
- [ ] Dedupe records have retention aligned with the retry window.
- [ ] Authentication, rate limits, and datagram size limits are enforced.
- [ ] Metrics track retries, duplicates, commits, and conflicts.

## 17. Self-Check

1. **Client times out after sending a UDP request.** You cannot conclude the server did not process it; either the request or the ACK may have been lost.
2. **Client retries with the same request ID and payload.** The server detects the duplicate and returns the stored result.
3. **Client generates a new ID for the same operation after a timeout.** The server may execute the side effect a second time.
4. **Same request ID with a different payload.** The server should reject it because the ID is already bound to different content.
5. **Server sends ACK `received`.** The client only knows the server received it; it cannot conclude business state committed.
6. **Server sends ACK `committed` before committing the transaction.** The ACK may be wrong if the server crashes or the transaction rolls back.
7. **Server stores the dedupe record after applying the side effect and crashes in between.** A retry may repeat the side effect; use a transaction or downstream idempotency.
8. **Many clients retry simultaneously.** Backoff, jitter, and rate limits help mitigate retry storms.
9. **Dedupe record expires while the client is still retrying.** The side effect may execute again; retention must cover the retry window and business risk.
10. **Server receives three identical copies and commits only once.** This is the expected behavior of deduplication/idempotency.

UDP does not guarantee delivery or deduplication. Retries help clients recover when replies do not arrive, yet can also retransmit operations the server already executed. Generate a request ID once per operation, preserve the ID and payload across retries, store the fingerprint alongside the result on the server, and send a `committed` ACK only after business state is durably saved. When retries expire without a response, treat the status as unknown and query by request ID instead of starting a new operation.
