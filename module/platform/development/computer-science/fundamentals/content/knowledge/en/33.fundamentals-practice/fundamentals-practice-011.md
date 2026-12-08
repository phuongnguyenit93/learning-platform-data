# Building a Client–Server Application with Input and Network Error Handling

> **Chapter:** Fundamentals Practice  
> **Course:** COMPUTER_SCIENCE_FUNDAMENTALS  
> **Focus:** Combining data representation, conditional validation logic, processing algorithms, and network communication to build an application that operates reliably when inputs are invalid or connections fail.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the roles of **client**, **server**, HTTP protocol, and TCP connections.
2. Define an API contract covering paths, methods, JSON structure, data constraints, and HTTP status codes.
3. Implement a server that receives requests, validates inputs, computes statistics, and returns structured responses.
4. Implement a client that sends requests, configures timeouts, separates data errors from network errors, and handles unexpected responses.
5. Apply payload size limits, safe error messages, boundary tests, and offline-server checks.
6. Explain how timeouts, retries, state persistence, and idempotency impact distributed application reliability.

**Deliverable:** a Python application comprising two independent programs: an HTTP server accepting a list of scores and computing statistics, and a CLI client sending scores and displaying results or clear errors. Uses **only the Python 3.10+ standard library**.

## 1. Practical Scenario and Problem Decomposition

A classroom needs a small utility: the user enters scores, and the program returns the count, total, minimum, maximum, and average. Rather than computing locally in the UI, we place computation on the server; the client collects input and displays results or errors.

**CLI example:**

```text
> python client.py 80 90 100
Số lượng: 3
Tổng: 270
Thấp nhất: 80
Cao nhất: 100
Trung bình: 90.0
```

New issues emerge immediately once two programs talk over a network:

- If a user enters `120` or `"ten"`, who validates it?
- If a client sends malformed JSON or invalid structure, what does the server do?
- If the server is down, the port is wrong, or the connection drops mid-transfer, what does the client report?
- If a request times out, does the client know whether the server processed it?
- If a request carries hundreds of megabytes, should the server read it all into RAM?
- If the server returns HTML, garbled text, or an HTTP error, may the client assume it is valid data?

This is a practice exercise in **data contracts, validation at trust boundaries, and error handling**, not merely issuing an HTTP request.

### 1.1. Communication Diagram

```mermaid
sequenceDiagram
    participant U as User
    participant C as Python Client
    participant S as HTTP Server

    U->>C: Enter scores 80 90 100
    C->>C: Validate count and range
    C->>S: POST /v1/analyze + JSON
    S->>S: Validate HTTP, JSON, and score rules
    S->>S: Compute count, total, min, max, average
    S-->>C: HTTP 200 + JSON result
    C->>C: Validate response
    C-->>U: Display output
```

On success, a request traverses these logical layers:

```text
Keyboard input
    ↓
Client-side validation
    ↓
Python object → JSON string → UTF-8 bytes
    ↓
HTTP request over TCP to 127.0.0.1:8000
    ↓
Server reads bytes → decodes JSON → validates payload
    ↓
Statistics algorithm → JSON response
    ↓
Client receives, validates, and displays
```

On the same machine, `127.0.0.1` is the **loopback** address. Client and server remain two separate processes communicating via network protocols even without Internet access.

### 1.2. Distinguishing Transport Layer and Application Contract

| Layer / Element | Role | Example in This Lesson |
|---|---|---|
| TCP | Reliable, ordered byte stream while connection is up | Connecting to port 8000 |
| HTTP | Defines method, path, headers, status code, and body | `POST /v1/analyze` |
| UTF-8 | Encodes text strings into bytes | JSON body |
| JSON | Represents structured exchange data | `{"scores":[80,90,100]}` |
| Business rules | Defines valid inputs and expected results | Scores are integers from 0 to 100 |
| Error handling | Separates sender errors, network failures, and server errors | `422`, timeout, `500` |

**TCP assigns no meaning to bytes.** That is why both sides must agree on HTTP and JSON. Conversely, syntactically valid JSON is not necessarily **business-valid data**.

## 2. Specifying the API Contract Before Coding

Version 1 has no user accounts, no database storage, and no multi-device sync. The server simply receives input, computes statistics, and returns output. Narrow scope keeps the focus on communication and error handling.

### 2.1. Analysis Request Specification

| Attribute | Value |
|---|---|
| Method | `POST` |
| Path | `/v1/analyze` |
| Headers | `Content-Type: application/json`; `Content-Length` required |
| Body encoding | UTF-8 JSON |
| Structure | Object containing exactly one key `scores` |
| `scores` value | Array of **1 to 1,000 integers** |
| Each score | Integer from 0 to 100, inclusive |
| Body size limit | Maximum **16 KiB** in bytes |
| Output | Count, total, minimum, maximum, and average |

Abbreviated HTTP example:

```http
POST /v1/analyze HTTP/1.1
Host: 127.0.0.1:8000
Content-Type: application/json
Content-Length: 22

{"scores":[80,90,100]}
```

`Content-Length` counts **body bytes**, not Unicode characters. Client HTTP libraries typically compute this header automatically; the example illustrates the wire format.

**Success response:**

```json
{
  "ok": true,
  "data": {
    "count": 3,
    "total": 270,
    "minimum": 80,
    "maximum": 100,
    "average": 90.0
  }
}
```

For `scores=[0]`, output is `count=1`, `total=0`, `minimum=0`, `maximum=0`, and `average=0.0`. Empty arrays are rejected so division by zero never occurs.

### 2.2. API Error Rules

The server returns a consistent JSON error structure for handled errors:

```json
{
  "ok": false,
  "error": {
    "code": "INVALID_SCORES",
    "message": "scores must be an array of 1..1000 integers from 0 to 100"
  }
}
```

| HTTP Code | When Used Here | Illustrative Error Code |
|---|---|---|
| `200 OK` | Valid input, computation finished | No error |
| `400 Bad Request` | Invalid `Content-Length` or body not valid UTF-8 JSON | `BAD_REQUEST`, `INVALID_JSON` |
| `404 Not Found` | Unknown path | `NOT_FOUND` |
| `408 Request Timeout` | Timed out reading request body | `READ_TIMEOUT` |
| `411 Length Required` | Missing `Content-Length` | `LENGTH_REQUIRED` |
| `413 Content Too Large` | Body exceeds 16 KiB | `BODY_TOO_LARGE` |
| `415 Unsupported Media Type` | `Content-Type` is not `application/json` | `UNSUPPORTED_MEDIA_TYPE` |
| `422 Unprocessable Content` | Valid JSON syntax violating schema or score rules | `INVALID_SCORES` |
| `500 Internal Server Error` | Unexpected server processing failure | `INTERNAL_ERROR` |

HTTP `4xx` usually indicates the request violated the contract; `5xx` indicates the server failed to fulfill a request. **Client connection or timeout errors may come with no HTTP code at all** because no complete HTTP response arrived.

### 2.3. Invariants and Acceptance Criteria

In this illustrative solution, every `200` response must satisfy:

\[
\text{count}=\lvert scores\rvert,\quad
\text{total}=\sum scores,
\]

\[
\text{minimum}\le \text{average}\le\text{maximum},
\qquad 0\le \text{minimum}\le\text{maximum}\le100.
\]

Every accepted input contains 1 to 1,000 valid integer scores; `total` ranges from 0 to 100,000. Because of these bounds, the `O(n)` algorithm and input memory have clear upper limits.

When input is invalid, the server **must not compute partial results** and return `200`; it returns an error stating the violated constraint. This lets the client know when results can be trusted.

## 3. Implementing the HTTP Server

Create `server.py` in a dedicated practice directory when running the example. All code below runs on Python 3.10+ using only the standard library.

```python
# server.py
import json
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = "127.0.0.1"
PORT = 8000
MAX_BODY = 16 * 1024       # 16 KiB in bytes
MAX_SCORES = 1000
READ_TIMEOUT = 5.0         # seconds


def analyze(payload: object) -> dict:
    """Validate business data and compute statistics."""
    if not isinstance(payload, dict) or set(payload) != {"scores"}:
        raise ValueError("Request must be an object with exact key scores")

    scores = payload["scores"]
    if not isinstance(scores, list) or not (1 <= len(scores) <= MAX_SCORES):
        raise ValueError("scores must contain 1 to 1000 elements")

    for index, value in enumerate(scores):
        # bool is a subclass of int in Python, so check exact type.
        if type(value) is not int or not (0 <= value <= 100):
            raise ValueError(
                f"scores[{index}] must be an integer from 0 to 100"
            )

    total = sum(scores)
    return {
        "count": len(scores),
        "total": total,
        "minimum": min(scores),
        "maximum": max(scores),
        "average": total / len(scores),
    }


class Handler(BaseHTTPRequestHandler):
    # HTTP/1.0 closes the connection after each response in this example.
    protocol_version = "HTTP/1.0"

    def send_json(self, status: int, payload: dict) -> None:
        raw = json.dumps(
            payload, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")

        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def send_problem(
        self, status: int, code: str, message: str
    ) -> None:
        self.send_json(
            status,
            {"ok": False, "error": {"code": code, "message": message}},
        )

    def do_GET(self) -> None:
        if self.path == "/health":
            self.send_json(200, {"ok": True})
        else:
            self.send_problem(404, "NOT_FOUND", "Endpoint not found")

    def do_POST(self) -> None:
        try:
            self.handle_analyze()
        except (BrokenPipeError, ConnectionResetError):
            # Client may close connection before receiving response.
            self.log_message("Client disconnected")
        except Exception:
            # Never expose internal details or tracebacks in JSON.
            self.log_error("Unexpected error while handling request")
            try:
                self.send_problem(
                    500, "INTERNAL_ERROR", "Unable to process request"
                )
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass

    def handle_analyze(self) -> None:
        if self.path != "/v1/analyze":
            self.send_problem(404, "NOT_FOUND", "Endpoint not found")
            return

        media_type = (
            self.headers.get("Content-Type", "")
            .split(";", 1)[0].strip().lower()
        )
        if media_type != "application/json":
            self.send_problem(
                415, "UNSUPPORTED_MEDIA_TYPE",
                "Only application/json is accepted",
            )
            return

        header = self.headers.get("Content-Length")
        if header is None:
            self.send_problem(
                411, "LENGTH_REQUIRED", "Missing Content-Length"
            )
            return

        try:
            length = int(header)
        except ValueError:
            self.send_problem(
                400, "BAD_REQUEST", "Invalid Content-Length"
            )
            return

        if length < 0:
            self.send_problem(
                400, "BAD_REQUEST", "Invalid Content-Length"
            )
            return
        if length > MAX_BODY:
            self.send_problem(
                413, "BODY_TOO_LARGE", "Body exceeds 16 KiB"
            )
            return

        self.connection.settimeout(READ_TIMEOUT)
        try:
            raw = self.rfile.read(length)
        except socket.timeout:
            self.send_problem(
                408, "READ_TIMEOUT", "Request body read timed out"
            )
            return

        if len(raw) != length:
            self.send_problem(
                400, "BAD_REQUEST", "Incomplete request body received"
            )
            return

        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.send_problem(
                400, "INVALID_JSON", "Body must be valid UTF-8 JSON"
            )
            return

        try:
            result = analyze(payload)
        except ValueError as exc:
            self.send_problem(422, "INVALID_SCORES", str(exc))
            return

        self.send_json(200, {"ok": True, "data": result})


if __name__ == "__main__":
    with ThreadingHTTPServer((HOST, PORT), Handler) as server:
        print(f"Server listening at http://{HOST}:{PORT}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nServer stopped.")
```

### 3.1. Why Must the Server Validate Inputs?

A client could be another program, a buggy version, or an HTTP tool hitting the API directly. Hence UI validation is **not a trust boundary**. The server must always verify:

- Do path and method match the published API?
- Is the content type JSON and request size within limits?
- Does the JSON match `{"scores":[...]}`?
- Is every value genuinely an integer in the allowed range?

In Python, `isinstance(True, int)` is `True`, so `type(value) is int` prevents JSON `true` from being treated as score 1. Similarly, JSON `90.0` is a float and is rejected under this contract even though its numerical value is 90.

### 3.2. Why Cap Body Size?

Calling unbounded `read()` lets an oversized request exhaust memory and processing time. Here, the server:

1. Requires `Content-Length`.
2. Rejects payloads above 16 KiB immediately.
3. Reads only the declared byte count.
4. Enforces a timeout to avoid waiting forever if a sender stalls mid-body.
5. Validates element count and business value bounds next.

**Scope note:** `http.server` suits learning and local experiments; it does not provide full authentication, TLS, monitoring, or operational hardening needed by public services. The example listens only on `127.0.0.1`, never exposing the server to the Internet.

### 3.3. Why Send `Content-Length` in Responses?

HTTP transmits **bytes**, not "Python objects". To parse an HTTP response, the client needs body boundaries. Here, the server sets `Content-Length` to the exact UTF-8-encoded JSON byte length. Counting bytes avoids mismatches when error messages contain accented Vietnamese characters.

### 3.4. Why Separate Expected Errors from Internal Errors?

Errors like `scores[2]=120` stem from sender data, so `422` identifies the bad field. An unexpected server exception falls under `500`. Never return tracebacks or internal details to clients. Detecting errors and returning structured codes lets senders decide whether to fix data, wait, or report an incident.

## 4. Implementing a Client with Error Handling

Create `client.py` in the same directory. It accepts CLI scores, validates locally, sends JSON over HTTP, enforces a timeout, and classifies responses.

```python
# client.py
import argparse
import json
import sys
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

DEFAULT_URL = "http://127.0.0.1:8000/v1/analyze"
MAX_RESPONSE = 64 * 1024
TIMEOUT = 3.0


def read_json_limited(response):
    raw = response.read(MAX_RESPONSE + 1)
    if len(raw) > MAX_RESPONSE:
        raise ValueError("Response exceeds size limit")
    return json.loads(raw.decode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Send scores to the statistics service"
    )
    parser.add_argument(
        "scores", type=int, nargs="+",
        help="List of integer scores from 0 to 100",
    )
    parser.add_argument("--url", default=DEFAULT_URL)
    args = parser.parse_args()

    if len(args.scores) > 1000 or any(
        not 0 <= score <= 100 for score in args.scores
    ):
        parser.error("Provide 1..1000 integer scores in range 0..100")

    body = json.dumps({"scores": args.scores}).encode("utf-8")
    request = Request(
        args.url,
        data=body,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=TIMEOUT) as response:
            payload = read_json_limited(response)
    except HTTPError as exc:
        # HTTPError subclasses URLError, so catch it first.
        try:
            error_payload = read_json_limited(exc)
            if not isinstance(error_payload, dict):
                error_payload = {}
            details = error_payload.get("error", {})
            if not isinstance(details, dict):
                details = {}
            message = details.get("message", "Server rejected request")
            code = details.get("code", "HTTP_ERROR")
        except (ValueError, UnicodeDecodeError, OSError):
            code = "HTTP_ERROR"
            message = "Unable to read error details from server"

        print(
            f"HTTP Error {exc.code} ({code}): {message}",
            file=sys.stderr,
        )
        return 2
    except (URLError, TimeoutError, ConnectionError, HTTPException) as exc:
        print(f"Network or timeout error: {exc}", file=sys.stderr)
        return 3
    except (ValueError, UnicodeDecodeError) as exc:
        print(f"Invalid server response: {exc}", file=sys.stderr)
        return 4

    if (
        not isinstance(payload, dict)
        or payload.get("ok") is not True
        or not isinstance(payload.get("data"), dict)
    ):
        print("Malformed success response structure", file=sys.stderr)
        return 4

    data = payload["data"]
    required = {"count", "total", "minimum", "maximum", "average"}
    if not required.issubset(data):
        print("Response missing statistics fields", file=sys.stderr)
        return 4

    print(f"Số lượng: {data['count']}")
    print(f"Tổng: {data['total']}")
    print(f"Thấp nhất: {data['minimum']}")
    print(f"Cao nhất: {data['maximum']}")
    print(f"Trung bình: {data['average']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

The client uses exit codes to distinguish outcomes:

| Exit Code | Meaning |
|---:|---|
| 0 | Result received and displayed successfully |
| 2 | Server returned HTTP error; `argparse` also uses exit code 2 for CLI argument errors |
| 3 | Could not connect, connection dropped, or timed out |
| 4 | 2xx response contained broken JSON, exceeded limit, or lacked required structure |

When CLI arguments are not integers, `argparse` prints an error and exits before making any network call. When scores lie outside `0..100`, local validation rejects them immediately. **Yet the server still validates completely** because network inputs cannot be trusted based on client checks alone.

### 4.1. Distinguishing Error Categories on Request

**Input errors:** such as `"abc"` or `101`, fixable by the user before sending.

**HTTP error responses:** the client connected and received `400`, `422`, or `500`. `urllib.request` raises `HTTPError` with the status code. The client parses the JSON error message if available.

**Network errors:** server offline, nothing listening on the port, connection dropped, bad address, or DNS failure. Typically surfaced as `URLError`, `TimeoutError`, `ConnectionError`, or protocol `HTTPException` (e.g., truncated response). The client may **receive no complete HTTP response at all**.

**Malformed responses:** the request went through, yet the server or an intermediary returned off-contract data. The client must not read JSON keys without verifying minimal existence and expected types.

The sample client checks required statistics keys before printing. Production apps can go further: verify exact numeric types, ranges, relationships between metrics, and response `Content-Type` to guard against corrupt upstream responses.

## 5. Running the Application Step by Step

### 5.1. Preparation

You need Python 3.10+ on a machine supporting two terminal windows. Create `server.py` and `client.py` from Sections 3 and 4. No third-party Python packages are required.

**Terminal A — start server:**

```bash
python server.py
```

Expected line:

```text
Server listening at http://127.0.0.1:8000
```

**Terminal B — send request:**

```bash
python client.py 80 90 100
```

Expected output:

```text
Số lượng: 3
Tổng: 270
Thấp nhất: 80
Cao nhất: 100
Trung bình: 90.0
```

Check the health endpoint in a browser at `http://127.0.0.1:8000/health`. Expected JSON is `{"ok":true}`.

### 5.2. Testing from the Client Side

**Out-of-range score:**

```bash
python client.py 80 105
```

The client rejects 105 locally as an argument error without sending a network request.

**Wrong port to simulate unreachable server:**

```bash
python client.py --url http://127.0.0.1:9999/v1/analyze 80 90
```

If nothing listens on port 9999, the client reports a connection error and exits with code 3. This is a **conditional scenario**, not guaranteed if port 9999 happens to be open on your machine.

**Simulating server shutdown:** stop Terminal A with `Ctrl+C`, then rerun the client against the default URL. The client must report a network error and never pretend totals were computed.

### 5.3. Testing the API Directly

To test the server independently of `client.py`, use an HTTP tool such as `curl` or an API client.

Example in Bash:

```bash
curl -i -X POST http://127.0.0.1:8000/v1/analyze \
  -H 'Content-Type: application/json' \
  --data '{"scores":[80,90,100]}'
```

It prints `200` and the statistics JSON. In Windows PowerShell, quoting syntax and `curl.exe` invocation differ; adjust quotes for your shell.

Sending `{"scores":[80,true]}` or `{"scores":[101]}` with a valid JSON header must return `422`. Non-JSON text must return `400`. Sending `Content-Type: text/plain` must return `415`. These verify that **server-side validation** enforces rules even when bypassing the sample client.

## 6. Designing Purposeful Test Suites

### 6.1. Contract Test Matrix

| ID | Scenario | Expected |
|---|---|---|
| T01 | `{"scores":[80,90,100]}` | `200`; total 270, average 90.0 |
| T02 | `{"scores":[0]}` | `200`; all metrics 0, count=1 |
| T03 | `{"scores":[100,100]}` | `200`; min=max=average=100 |
| T04 | `{"scores":[]}` | `422 INVALID_SCORES` |
| T05 | `{"scores":[101]}` | `422 INVALID_SCORES` |
| T06 | `{"scores":[-1]}` | `422 INVALID_SCORES` |
| T07 | `{"scores":[true]}` | `422 INVALID_SCORES`; Boolean is not a score |
| T08 | `{"scores":[90.0]}` | `422 INVALID_SCORES`; integer required |
| T09 | `{"scores":"90"}` | `422 INVALID_SCORES`; wrong type |
| T10 | `{"scores":[70],"other":1}` | `422 INVALID_SCORES`; invalid structure |
| T11 | Body `{"scores":[` | `400 INVALID_JSON` |
| T12 | `Content-Type: text/plain` | `415 UNSUPPORTED_MEDIA_TYPE` |
| T13 | Body > 16 KiB per `Content-Length` | `413 BODY_TOO_LARGE` |
| T14 | Missing `Content-Length` on POST | `411 LENGTH_REQUIRED` |
| T15 | `POST /v1/unknown` | `404 NOT_FOUND` |
| T16 | `GET /health` | `200`; `{"ok":true}` |
| T17 | Server down, no listener at target | Client reports network error, exit code 3 |
| T18 | Server accepts connection but sends no reply within 3s | Client reports timeout, exit code 3 |
| T19 | Test server returns malformed JSON with `200` | Client reports invalid response, exit code 4 |
| T20 | Test server returns JSON missing `average` with `200` | Client reports missing fields, exit code 4 |

Cases T18–T20 require **a test server or response mock**. You cannot reliably trigger them solely with the normal lesson server.

### 6.2. Invariants to Verify on Success Outputs

For every accepted score array:

\[
1\le count\le1000,\quad
0\le total\le100\cdot count,
\]

\[
minimum\le average\le maximum,\quad
average=\frac{total}{count}.
\]

Compare statistics against direct Python calculations on small inputs:

```python
def reference(scores: list[int]) -> dict:
    return {
        "count": len(scores),
        "total": sum(scores),
        "minimum": min(scores),
        "maximum": max(scores),
        "average": sum(scores) / len(scores),
    }
```

This reference function is called only after confirming non-empty valid data. Tests should compare every response field against it. For floating-point averages in complex systems, define rounding rules or tolerance; here both sides compute the exact same Python expression.

### 6.3. Network Testing Differs from Algorithm Testing

Accurate statistics do not prove the system handles network failures properly. Test suites must distinguish:

- **Data correctness:** exact calculations on valid inputs.
- **Contract compliance:** status codes, headers, and JSON shapes match documentation.
- **Failure correctness:** no fabricated outputs, no treating broken replies as success, no infinite hangs.
- **Resource bounds:** oversized bodies rejected prior to business processing.
- **Compatibility:** client and server share the `/v1` contract version.

Automated test libraries can be used in real projects, while maintaining standalone tests for **each side** plus integration tests spanning both programs.

## 7. Understanding Network Failures and Retry Policies

### 7.1. A Timeout Does Not Tell Whether the Server Processed the Request

Suppose the client sends a request, the server finishes computing, and the connection drops before the reply arrives. The client observes a timeout; it **cannot deduce** the request was never executed.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: POST request
    S->>S: Processing complete
    S--xC: Response lost / connection dropped
    Note over C: Timeout: server outcome is unknown
```

For a **stateless** statistics endpoint, resending the same data yields the same result without duplicating a write. However, if extended to "save score", "create invoice", or "transfer money", retrying after a timeout can create duplicate side effects.

**Idempotency** means executing the same request multiple times produces the same state effect as executing it once. This property depends on **operation semantics**, not merely the HTTP verb.

The sample client **does not retry automatically**, allowing learners to observe network errors directly. When adding retries later, define which requests are safe to retry, cap retry counts, apply backoff delays, and avoid overloading the server.

### 7.2. Choosing a Timeout

- Too short causes valid requests on slow networks to fail prematurely.
- Too long forces users to wait excessively when a service is unresponsive.
- Base timeouts on real latency, payload sizes, UX expectations, and service SLAs.

The sample uses client `TIMEOUT=3.0` seconds and server `READ_TIMEOUT=5.0` seconds for reading request bodies. These are **illustrative parameters**, not universal optimal values.

Note: `urlopen`'s `timeout` guards individual socket waits, not necessarily a **single end-to-end deadline** covering connection setup through full response read. If strict total latency bounds are required, use an explicit deadline mechanism.

### 7.3. Not Every Error Should Be Retried

| Outcome | Usually Sensible Handling |
|---|---|
| `422`: score out of range | Fix data; resending unchanged will never succeed |
| `400`: malformed JSON | Fix formatting; do not loop uselessly |
| `401/403` if auth is added later | Check credentials/permissions; do not retry indefinitely |
| `429` if server rate-limits | Respect wait window / `Retry-After` if provided |
| `500/503` | Bounded retries may help if operation is safe and permitted |
| Timeout / disconnect | Assess whether the operation may already have executed before retrying |

Distinguishing **data errors**, **server errors**, and **network errors** guides the next step. Collapsing all failures into "Something went wrong" leaves both users and operators blind.

## 8. Limitations of the Demo App and Upgrade Paths

This practice uses local HTTP and stateless computation. It clarifies boundaries between two processes, though it is not a full production service platform.

| Aspect | Practice Version | Real Service Upgrade |
|---|---|---|
| Network | Plain HTTP over loopback | HTTPS/TLS, proper bind host and port configuration |
| Authentication | None | Authentication and authorization for sensitive data |
| Storage | No persistence | Database, transactions, and backup policies |
| Scale | 1,000 scores per request limit | Queues, pagination/batching, load shedding |
| Concurrency | `ThreadingHTTPServer` for multiple connections | Connection limits, resource caps, worker pools |
| Errors | HTTP codes + simple JSON | Logs with trace IDs, metrics, and alerting |
| Contract | `/v1/analyze` | API versioning, specs, compatibility tests |
| Input safety | Body size cap and score rules | Reverse-proxy limits, rate limiting, abuse controls |

Real deployments must handle HTTP/1.1 keep-alive, chunked transfer encoding, concurrent requests, slowloris clients, and graceful server shutdown. The code intentionally uses HTTP/1.0, requires `Content-Length`, and binds only loopback to highlight data contracts and common errors.

**Data structures and complexity connection:** `analyze` passes over the list via `sum`, `min`, and `max`; total time remains `O(n)` in score count `n`, with `O(1)` auxiliary space for computing metrics beyond the parsed JSON list. Parsing JSON requires `O(n)` memory bounded by `MAX_BODY`. For huge streams, sum, extrema, and count can be updated in a **single pass**, provided framing and resource caps are well defined.

## 9. Hands-On Practice

### Exercise A — Adding a Metric and Input Validation

Add `passing_count` counting scores **greater than or equal to 50**. Update:

1. Success response contract.
2. `analyze` function and output invariants.
3. Client-side checks if needed.
4. At least five test cases, including `0`, `49`, `50`, and `100`.

**Invariant hint:** `0 ≤ passing_count ≤ count`. For `scores=[49,50,100]`, `passing_count=2`.

### Exercise B — Testing Invalid Inputs Directly

Use an HTTP tool to test the server with these JSON payloads:

```json
{"scores":[90,"80"]}
```

```json
{"scores":[true,75]}
```

```json
{"scores":[80],"note":"hello"}
```

Record the HTTP code, JSON error code, and reason. Explain why input validation cannot live solely in the client.

### Exercise C — Network Errors and Bounded Retries

Modify the client for a new requirement: on **transient connection errors or timeouts**, retry up to two times after the initial attempt. Wait briefly between attempts and log the attempt count. Never retry `400` or `422`.

Before coding, answer:

- Why is retrying relatively safe for the current statistics endpoint?
- If the same endpoint saved scores to a database, what must be added to avoid duplicate writes?
- How do you guarantee the user does not wait forever?
- How would you test the scenario where the server finished processing yet the response was dropped?

### Exercise D — Designing a Stateful Feature

Suppose we switch to `POST /v1/submissions` to **save a score submission**. Propose a record schema, identifier, save confirmation mechanism, and duplicate-handling strategy after timeouts. Clearly distinguish:

- An in-memory record vs. a durably persisted record;
- A client timeout vs. a completed server save;
- A user intentionally submitting again vs. a client retrying the same request after a network drop.

This marks the shift from a **stateless** service to a stateful one requiring databases, transactions, and consistency guarantees.

### Self-Assessment Criteria

| Criterion | Met When |
|---|---|
| API Contract | Clear method, path, JSON schema, bounds, and error codes |
| Server | Untrusted inputs validated for types and counts; structured errors returned for expected failures |
| Client | Validates inputs, sets timeouts, separates HTTP errors from network errors |
| Correctness | Tests min, max, total, average, and boundary conditions |
| Resource limits | Caps request and response bodies to prevent unbounded reads |
| Reliability | Explains timeout ambiguity and side-effect risks on retries |
| Integration | Runs two separate processes and tests offline-server behavior |

## 10. Common Thinking Errors

- **Assuming a TCP connection means valid data.** TCP delivers bytes; JSON and business contracts must be validated separately.
- **Validating only on the client.** Any caller can send requests directly to the API.
- **Catching only JSON syntax errors.** `{"scores":[true]}` is syntactically valid JSON that violates score rules.
- **Forgetting size limits.** Huge payloads can exhaust memory or CPU time.
- **Omitting timeouts.** Clients can hang indefinitely when the peer stops responding.
- **Equating timeout with "server did nothing".** The request may have executed and the reply was lost.
- **Retrying every request automatically.** State-mutating actions can execute multiple times without deduplication.
- **Confusing character count with byte count.** `Content-Length` counts transmitted bytes, critical for UTF-8.
- **Returning raw internal errors to users.** Tracebacks leak unnecessary internals; public error codes should be stable and actionable.

## Practice Conclusion

A quality client–server application needs more than accurate arithmetic: both sides must share a data contract, validate across network boundaries, represent errors cleanly, and recognize what **may or may not have happened** when connections fail. This lab brought together byte/JSON representation, TCP/HTTP protocols, validation logic, linear algorithms, resource limits, and real failure modes in a single working program.

From this foundation, you can advance to multi-user applications backed by databases with stricter reliability demands, where idempotency, transactions, state management, and concurrency become central design concerns.
