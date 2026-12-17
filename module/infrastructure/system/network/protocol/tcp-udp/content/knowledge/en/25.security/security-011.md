# Protecting Sensitive Data in Logs and Packet Captures

Logs and packet captures help diagnose TCP/UDP issues, yet they can also contain personally identifiable information, authentication tokens, session cookies, internal addresses, service names, and exchanged content. A PCAP taken for just a few minutes can record many requests from numerous users; a seemingly harmless log line can expose emails, URLs with tokens, or IP addresses.

The safe principle is to **collect only the minimum data needed, restrict access and retention time, and share minimized versions**. Never log entire payloads out of convenience. Never treat TLS as an excuse to skip capture protection: captures at endpoints can see data before encryption or after decryption, and a TLS key log file can allow decrypting the corresponding sessions.

After this lesson, you can:

- Recognize PII, credentials, secrets, and sensitive metadata in logs/PCAPs.
- Design allowlist-based structured logging and redact data by context.
- Distinguish masking, redaction, pseudonymization, and anonymization.
- Explain what data remains exposed in TCP/TLS, UDP, and QUIC captures.
- Collect scoped packet captures with filters, snap lengths, and time limits.
- Protect PCAPs, TLS key logs, and application logs across storage, access, retention, and sharing.
- Generate packet summaries containing only fields needed for diagnostics.
- Respond when logs or captures accidentally contain sensitive data.

## 1. Why Can Logs and Packet Captures Be Sensitive?

Logs typically record application events and connection state. Packet captures record packets at a point on the transmission path. Both can contain data reaching far beyond the initial diagnostic goal.

Examples of data that may appear:

| Data Category | Examples | Risk |
|---|---|---|
| Personally Identifiable Information (PII) | Names, emails, phone numbers, IP addresses linked to users | Tracking or identifying individuals |
| Credentials | Passwords, API keys, bearer tokens, session cookies | Account or service takeover |
| Session data | Session IDs, traceable request IDs, refresh tokens | Activity correlation or session hijacking |
| Business content | Messages, files, payment data, customer records | Exposing confidential or protected data |
| Network metadata | IPs, ports, DNS names, timings, sizes, and frequencies | Revealing topology, relationships, and usage behavior |
| Cryptographic secrets | Private keys, TLS key logs, pre-shared keys | Decrypting or impersonating connections |
| Infrastructure data | Internal hostnames, cluster names, subnets, service versions | Assisting system mapping and targeting |

Not all fields carry equal sensitivity in every environment. A test service's public IP may be less sensitive than an internal IP tied to an employee identity; DNS queries can reveal application names or user behavior. Classify data based on actual content and organizational policy.

### Logs Can Contain Payloads Indirectly

Even without logging request bodies, lines like these can still expose secrets:

```text
GET /reset-password?token=eyJ... HTTP/1.1
Authorization: Bearer eyJ...
Cookie: session=abc123...
```

URL query strings, headers, exception messages, SQL parameters, command lines, and filenames can all hold sensitive data. Unselectively logging entire request or exception objects is a common leak source.

## 2. Classifying Data Before Collection

Before enabling debug logging or starting a packet capture, determine what data is needed to answer the technical question.

A practical classification scheme:

| Level | Description | Suggested Handling |
|---|---|---|
| Public | Can be shared broadly without meaningful harm | Can be logged under normal procedures |
| Internal | Operational info not intended for the public | Accessible only to personnel with job need |
| Sensitive | PII, topology, request metadata, or customer data | Minimal collection, restricted access, short retention, controlled sharing |
| Secret/credential | Passwords, tokens, private keys, TLS secrets | Never log; if collection is strictly required for investigation, use special procedures, encryption, and secure destruction |

This is an example classification and does not replace your organization's data classification standards or applicable legal obligations.

### Ask Three Questions Before Capturing

1. What must be determined: packet loss, retransmissions, handshakes, DNS, MTU, latency, or application errors?
2. Which fields suffice to answer it: timestamps, tuples, flags, sequence/ACK, lengths, interfaces, or are payloads required?
3. Who needs to view the file, where will it be stored, and when will it be deleted?

If the goal is solely checking TCP retransmissions or UDP packet rates, capturing full payloads is usually unnecessary. If inspecting an application protocol is needed, restrict by host, port, time window, and authorized test requests.

## 3. Data Minimization Principles

Data minimization means collecting and retaining only the data necessary for a specific objective.

Best practices:

- Log events, timestamps, protocols, minimized endpoints, and outcomes instead of full requests/responses.
- Enable debug logging or packet captures only within defined time windows.
- Scope by interface, host, port, protocol, or a specific flow.
- Use synthetic test data whenever an error can be reproduced.
- Disable captures and debug logging immediately once sufficient evidence is gathered.
- Never collect TLS key logs or secrets unless essential and properly approved.
- Set size quotas, file rotation, and retention up front when starting collection.
- Separate routine operational logs from investigative captures under tighter access controls.

Do not leave system-wide `debug` enabled long-term just waiting for a rare error. Scope by service, endpoint, time window, and trigger conditions.

## 4. Allowlist-Based Structured Logging

Structured logging stores fields with explicit names and types, such as JSON. Instead of serializing entire request objects, pre-select safe fields needed for diagnostics.

A useful network event might log:

```json
{
  "event": "udp_request_received",
  "timestamp": "2026-12-11T10:15:30Z",
  "request_id": "req-7f2a",
  "protocol": "udp",
  "peer_ip_prefix": "192.0.2.0/24",
  "peer_port": 53012,
  "payload_bytes": 128,
  "result": "accepted",
  "duration_ms": 3.4
}
```

Addresses and IDs in this example are illustrative. In production, request IDs must be randomly generated or free of identifying info; IP prefixes can still constitute personal data depending on context.

### Allowlists Beat Denylists

Allowlists record only approved fields. Denylists log everything and attempt to strip known sensitive fields. Denylists easily miss new field names, nested objects, custom headers, or embedded strings.

Example allowlist:

- Event name.
- UTC timestamp.
- Protocol and direction.
- Normalized processing outcome or error code.
- Payload length, queue depth, latency.
- Random request ID or controlled correlation ID.
- Truncated or pseudonymized IP if flow correlation is truly necessary.

Avoid logging:

- Raw payloads or full requests/responses.
- `Authorization`, `Cookie`, `Set-Cookie`, `Proxy-Authorization`.
- Passwords, API keys, access tokens, refresh tokens, private keys.
- Unfiltered URL query strings.
- Chat content, files, or payment data.
- Exceptions that may embed full requests or secrets.

## 5. Masking, Redaction, Pseudonymization, and Anonymization

Data minimization techniques are not interchangeable:

| Technique | Meaning | Example | Limitations |
|---|---|---|---|
| Masking | Obscures part of a value so viewers cannot see the whole | `alice@example.com` becomes `a***@example.com` | Remaining characters may still identify the user |
| Redaction | Removes or replaces sensitive values completely | Token becomes `[REDACTED]` | Can strip useful debugging context if over-applied |
| Pseudonymization | Replaces identifiers with alternate consistent codes | Keyed HMAC of user ID | Still personal data; holders of key or lookup table can re-link |
| Anonymization | Transforms data so individuals cannot reasonably be re-identified in context | Aggregating counts over sufficiently large groups | Hard to guarantee absolutely; auxiliary data may enable re-identification |

Never label masked or hashed data as anonymous by default. Unsalted hashes of IPs/emails can be reversed via dictionary attacks because the value space is small. If correlating events without storing original IDs is needed, a keyed HMAC with managed keys is generally safer than raw hashes, though the output still requires protection.

## 6. Redacting Headers and URLs Properly

Headers frequently carrying credentials or identifiers:

- `Authorization` and `Proxy-Authorization`.
- `Cookie` and `Set-Cookie`.
- Custom API key headers such as `X-Api-Key`.
- Headers containing sessions, reset tokens, or signed URLs.

Do not redact only `Authorization`; secrets can sit in cookies, query parameters, paths, or custom headers. Keep sensitive lists updated to match actual protocols and applications.

Python example using a header allowlist:

```python
SAFE_HEADERS = {
    "content-type",
    "content-length",
    "accept",
    "user-agent",
}


def safe_header_summary(headers: dict[str, str]) -> dict[str, str]:
    """Return only explicitly approved, low-risk header fields."""
    result = {}
    for name, value in headers.items():
        normalized = name.lower()
        if normalized in SAFE_HEADERS:
            # Bound output size; values still need policy review.
            result[normalized] = value[:128]
    return result
```

This example allowlist still requires policy review for `user-agent` and other values. In some environments, user-agent strings carry device details or custom identifiers. Never log raw URLs; if routing info is needed, log the route template like `/users/{id}` instead of the concrete path and drop query strings.

### Why Regex Alone Cannot Sanitize All Logs

Regex can catch certain token or email patterns, yet secrets can be encoded, nested in JSON, formatted differently, or emitted inside exceptions. Use format-aware parsers, field allowlists, and test suites containing fake secrets. Redaction must happen before events leave for sinks, not only in the display dashboard.

## 7. IP Addresses and Flow Identifiers

IP addresses can be sensitive data. Network analysis sometimes needs to group packets belonging to the same endpoint without keeping full IPs.

Options:

- Truncate IPv4 to `/24` prefixes or IPv6 to `/48` prefixes when that granularity suffices.
- Use incident-scoped pseudonyms via HMAC with a dedicated key.
- Replace IPs with labels like `client-A` and `server-B` in shared copies.
- Keep original mappings separately under restricted access when correlation is strictly required.

Prefix truncation removes fine-grained routing detail; pseudonymization enables event correlation while requiring key protection. Never reuse one HMAC secret across all environments or indefinitely when long-term linkage is unnecessary.

Python example truncating addresses:

```python
import ipaddress


def redact_ip(address: str) -> str:
    ip = ipaddress.ip_address(address)
    prefix = 24 if ip.version == 4 else 48
    network = ipaddress.ip_network(f"{ip}/{prefix}", strict=False)
    return str(network)


print(redact_ip("192.0.2.45"))       # 192.0.2.0/24
print(redact_ip("2001:db8:1::25"))   # 2001:db8:1::/48
```

Ranges in this example are reserved for documentation. Prefixes still disclose network regions; use only when that disclosure level is acceptable.

## 8. Never Log Raw Payloads by Default

Raw payloads are the largest leak source. They can contain:

- HTTP bodies, form data, or JSON containing PII.
- Passwords or tokens if mis-transmitted by the app.
- Chat messages, file uploads, or transaction payloads.
- Binary data decodable into user information.
- Custom protocol contents operators do not realize are confidential.

Log metadata instead of payloads:

```python
import logging

logger = logging.getLogger("network.service")


def log_datagram(peer, payload: bytes, request_id: str) -> None:
    logger.info(
        "udp_datagram_received",
        extra={
            "peer_ip_prefix": redact_ip(peer[0]),
            "peer_port": peer[1],
            "payload_bytes": len(payload),
            "request_id": request_id,
        },
    )
```

This snippet assumes `redact_ip()` from above is defined and the logger uses a structured formatter. `request_id` must be random, never containing emails, account numbers, or tokens. If source port is unneeded for investigation, omit it.

When inspecting content is necessary, generate synthetic test data or capture controlled test requests. Never enable payload logging on live user traffic without clear justification, approval, and safeguards.

## 9. TLS Does Not Eliminate All Metadata

TLS encrypts application data once keys are established via handshake, yet packet captures still expose network and protocol metadata.

Captures typically still reveal:

- Source/destination IPs and ports.
- TCP or UDP protocol, packet sizes, and timing.
- TCP flags, sequence/ACK, and retransmissions.
- Portions of TLS handshake metadata depending on version, config, and decryption capability.
- DNS queries if DNS is unencrypted along the observation path.
- Some QUIC initial handshake metadata or Connection IDs.

SNI in TLS ClientHello is commonly visible in conventional TLS connections, whereas Encrypted ClientHello (ECH) can protect the server name inside ClientHello. Never assume SNI is always visible or always hidden; verify TLS version, ECH, capture placement, and decryption tooling.

With TLS 1.3, most post-handshake data is encrypted. Nevertheless, packet sizes, timings, and traffic patterns can still reveal behavior. DNS-over-HTTPS or DNS-over-TLS encrypts DNS queries in transit, though the resolver endpoint still processes queried names.

### Endpoint Captures Can Reveal Plaintext

If packets are captured before the application encrypts or after the TLS stack decrypts, endpoint captures/traces can contain plaintext data. Application debug logs can also record post-decryption plaintext. Therefore, "traffic uses HTTPS" is never grounds to share PCAPs freely.

## 10. QUIC and UDP Captures Also Hold Sensitive Data

QUIC runs over UDP and encrypts most transport/application contents post-handshake. Still, captures can expose:

- Source/destination IPs, UDP ports, packet sizes, and timing.
- Certain QUIC header fields and Connection IDs per packet format.
- Initial handshake details or inferable packet metadata.
- Pre-connection DNS/metadata if discovery protocols are unprotected.

QUIC Initial packets can be dissected per protocol rules; this does not mean full application contents are exposed. Packets protected with session keys cannot have payloads read without the matching keys.

When using a TLS key log to decrypt QUIC/TLS in Wireshark, the key log file becomes confidential material. Anyone holding both the capture and matching key log can decrypt those sessions. Never attach key logs alongside PCAPs in ordinary tickets or chat channels.

## 11. TLS Key Logs and Decryption Secrets

Some TLS libraries and browsers support exporting key logs for debugging. This file can contain traffic secrets for recorded sessions. Combined with a matching PCAP, it enables decrypting payloads that would otherwise be unreadable.

Rules:

- Enable key logging only when truly required for analysis and properly approved.
- Scope tightly to specific processes, test sessions, and time windows.
- Store key logs with strict access controls like credentials.
- Never place key logs into repositories, build artifacts, public tickets, or shared system logs.
- Never send key logs over the same PCAP sharing channel if recipients do not require decryption.
- Delete or destroy per retention/incident policy once complete.
- If a key log leaks, treat corresponding captures as potentially decrypted.

Server private keys, PSKs, session ticket keys, and key logs play distinct roles; all require protection. Never assume possessing the server's private key can always decrypt TLS 1.3 or all modern TLS sessions.

## 12. Collecting Scoped Packet Captures

Before running a capture, define:

- Target interface.
- Relevant hosts/ports/protocols.
- Duration and stop conditions.
- Whether payloads are needed or only headers/metadata.
- Maximum size and storage location.
- Authorized viewers and deletion schedule.

Linux `tcpdump` example scoping host and ports in a lab:

```bash
sudo install -d -m 0700 /var/tmp/pcap-private
sudo tcpdump -i eth0 -nn -s 96 -c 500 \
  -w /var/tmp/pcap-private/incident.pcap \
  'host 192.0.2.20 and (tcp port 443 or udp port 443)'
```

Replace `eth0`, addresses, and ports with approved values. `-c 500` stops after 500 packets; `-s 96` caps retained bytes per packet; `-nn` disables name/port resolution; the BPF filter limits captured flows.

**Important note:** A 96-byte snap length does not guarantee removing all payloads. IPv6 headers, VLAN tags, or TCP options shift header lengths; part of the payload may still be retained. Snap length only reduces captured bytes; it is not a redaction mechanism. If payload capture is prohibited, prefer flow telemetry/metadata or field-selecting capture mechanisms.

### Captures with Rotation and Size Limits

For prolonged incidents, ring buffers can bound file count and total size:

```bash
sudo tcpdump -i eth0 -nn -s 96 -C 10 -W 4 \
  -w /var/tmp/pcap-private/incident.pcap \
  'host 192.0.2.20 and tcp port 443'
```

In this example, `-C 10` rotates files around 10 MB and `-W 4` caps ring files at four. Exact syntax and naming behavior vary by `tcpdump` version; verify output behavior before running in incidents. Rotation bounds storage size but does not sanitize sensitive data.

## 13. Capture Filters vs. Display Filters Differ

Capture filters apply during packet acquisition, typically using BPF/libpcap syntax. Display filters apply when viewing files in Wireshark. Their syntaxes differ.

| Goal | Capture Filter (BPF) | Wireshark Display Filter |
|---|---|---|
| TCP port 443 | `tcp port 443` | `tcp.port == 443` |
| UDP port 50000 | `udp port 50000` | `udp.port == 50000` |
| Specific host | `host 192.0.2.20` | `ip.addr == 192.0.2.20` |
| TCP SYN | `tcp[tcpflags] & tcp-syn != 0` | `tcp.flags.syn == 1` |
| One subnet | `net 192.0.2.0/24` | `ip.addr == 192.0.2.0/24` depending on version/expression support |

Capture filters reduce packets written to disk from the start. Display filters only hide packets on screen; hidden data remains inside the PCAP and can be revealed again. Never treat screen filtering as redaction.

## 14. Choosing Metadata Captures Over Full Payloads

If the question is "does the connection have retransmissions?", sequence numbers, ACKs, flags, timestamps, and tuples usually suffice without HTTP bodies.

If the question is "did the UDP receiver get all datagrams?", timestamps, source/destination, UDP length, and test-payload sequence numbers may suffice. For production traffic, prefer application metrics or minimized packet metadata rather than storing payloads.

Lower-data alternatives:

- Flow telemetry: 5-tuple, packet/byte counts, start/end times, and TCP flags.
- Socket metrics: retransmission counters, RTT, receive/send queues, states.
- Application metrics: pseudonymized request IDs, statuses, durations, bytes, and error codes.
- Header-only captures with snap lengths verified for the specific interface and protocol.
- Synthetic lab traffic reproducing errors with non-sensitive payloads.

Even flow metadata can be sensitive because it reveals who talked to whom, when, and how often. Proper access controls and retention still apply.

## 15. Generating PCAP Summaries with Only Needed Fields

Instead of sending raw PCAPs, export a table of fields needed for the question. Example using `tshark`:

```bash
tshark -r incident.pcap \
  -Y 'tcp.port == 443' \
  -T fields \
  -e frame.time_epoch \
  -e ip.src \
  -e tcp.srcport \
  -e ip.dst \
  -e tcp.dstport \
  -e tcp.flags \
  -e tcp.seq \
  -e tcp.ack \
  -e tcp.len \
  > packet-summary.tsv
```

This exports TCP metadata; for IPv6, add `ipv6.src` and `ipv6.dst`. The table still contains IP addresses and timings, so review before sharing. Endpoints can be pseudonymized to `client-A`/`server-B` in reports if recipients do not need original IPs.

Do not include `-e data` or payload fields without clear justification. `tshark -T fields` merely exports selected fields; it does not edit or sanitize the original PCAP file.

## 16. Protecting Stored Logs and PCAPs

Manage logs and PCAPs like data that may contain secrets.

### Access Controls

- Grant access strictly to investigators or operators with a need.
- Use dedicated groups/file permissions; avoid world-readable temp folders.
- Never store PCAPs in web roots, public directories, or public artifacts.
- Require strong authentication and audit logging when downloading/viewing from centralized log systems.
- Separate read permissions for routine logs from full packet captures and key logs.

### Encryption and Transit

- Encrypt disks or object storage per organizational standards.
- Transfer files only over authenticated, encrypted channels.
- Manage keys separately from protected files.
- Never send secrets or sensitive PCAPs via unapproved chat or tickets.
- When sharing is needed, use access-controlled repositories with per-recipient permissions and expiring links.

### Retention and Deletion

- Set retention deadlines before starting a capture.
- Delete temp files, copies, exports, and key logs once their purpose ends.
- Verify whether backups, snapshots, and centralized log collectors retain copies.
- Honor legal holds or investigative procedures when evidence preservation is required.
- Never delete evidence under active incident/legal hold yourself; follow the lead investigator's direction.

## 17. Sharing Captures Safely

Before sending a PCAP to colleagues, vendors, or support, create a data-minimized working copy.

Checklist:

1. Verify whether recipients actually need a PCAP or only a packet summary.
2. Strip or replace irrelevant payloads; never merely hide them via display filters.
3. Inspect DNS queries, hostnames, internal IPs, cookies, tokens, and application data.
4. Check embedded attachments, comments, custom fields, and PCAPNG metadata.
5. Exclude TLS key logs, private keys, and sensitive config files from the shared bundle.
6. Pseudonymize addresses/IDs when recipients do not need original values.
7. Document capture source, time, interface, filters, and applied transformations.
8. Share via controlled storage with scoped recipients and time-limited access.
9. Keep the original separately protected if needed for investigation; never overwrite the original with modified copies.

A PCAP filtered by host/port can still hold sensitive payloads from that host. A truncated PCAP can still retain leading payload bytes. Label a file "sanitized" only after verifying its actual contents with appropriate tools.

## 18. Preserving Evidence Integrity

During incident investigations, preserving original files may be required for verifiability. In that case:

- Record who collected it, timestamp, host/interface, and exact command/filter.
- Store the original in a read-only or restricted-access location.
- Generate a cryptographic checksum (e.g., SHA-256) to detect file alteration.
- Create a separate working copy for analysis and redaction.
- Document every transformation applied to shared copies.
- Maintain chain of custody per organizational procedures if the file is formal evidence.

File checksums only detect changes relative to the recorded hash; they do not encrypt files, prove collection origin, or replace signatures and chain-of-custody procedures.

Example computing SHA-256 on Linux:

```bash
sha256sum incident.pcap
```

On Windows PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\incident.pcap
```

Never post hashes or file metadata in public channels if they can be linked to a sensitive incident.

## 19. Detecting and Handling Secret Leaks in Logs/PCAPs

If tokens, passwords, or sensitive data are discovered in logs/captures:

1. Restrict access immediately and trace where files were copied.
2. Document data types, timestamps, system scope, and potential viewers.
3. Stop attaching raw files to new tickets or chats.
4. Notify security/incident leads per organizational process.
5. If credentials may have been exposed, evaluate revoking/rotating tokens or keys based on impact.
6. Produce a redacted copy for ongoing troubleshooting if feasible.
7. Identify the logging/capture source: debug logger, middleware, reverse proxy, packet capture, or TLS key logging.
8. Fix configurations/code to prevent recurrence and add tests ensuring secrets do not appear.
9. Apply retention/legal hold rules to decide whether to purge or preserve originals.
10. Check log aggregators, SIEMs, backups, and artifact stores where files may have replicated automatically.

Do not immediately wipe every copy before determining evidence preservation requirements; likewise, do not retain leaked secrets indefinitely. Coordinate with security and data owners to balance containment, evidence, and retention.

## 20. Testing Loggers with Dummy Secrets

A practical check is building test fixtures with fake secret strings, running them through middleware/loggers, and asserting raw values never appear in output.

Simple test example:

```python
def test_sensitive_headers_are_not_logged(caplog):
    headers = {
        "Content-Type": "application/json",
        "Authorization": "Bearer TEST_SECRET_123",
        "Cookie": "session=TEST_SESSION_456",
        "X-Api-Key": "TEST_API_KEY_789",
    }

    safe = safe_header_summary(headers)
    log_headers(safe)

    output = caplog.text
    assert "TEST_SECRET_123" not in output
    assert "TEST_SESSION_456" not in output
    assert "TEST_API_KEY_789" not in output
```

`log_headers()` here represents an application logging helper to implement; the snippet illustrates testing output rather than a built-in library call. Tests should cover nested JSON, exceptions, URL queries, custom headers, and payloads rather than only three sample headers.

### Checking the Log Pipeline

When logs pass through agents or collectors, confirm redaction occurs before data ships to final sinks. If raw events are written to local files or buffers prior to redaction, secrets can still persist elsewhere.

## 21. Common Misconceptions

- **"HTTPS means PCAPs are not sensitive."** No. IPs, ports, timings, sizes, DNS, and handshake metadata still expose info; endpoint captures may hold plaintext.
- **"Hiding packets with a display filter removes the data."** No. Filters only alter the view; data remains inside the file.
- **"A small snap length guarantees no payloads."** No. Header lengths vary across IPv4/IPv6, VLANs, and TCP options; partial payloads may remain.
- **"Hashing emails or IPs is anonymization."** No. Small value spaces can be dictionary-guessed; pseudonymized data still needs protection.
- **"Only the Authorization header holds tokens."** No. Cookies, URLs, custom headers, bodies, and exceptions can also contain secrets.
- **"PCAPs capture only failing packets."** No. Captures usually record all filter-matching traffic during collection, including other users' legitimate data.
- **"TLS key logs are ordinary logs."** No. Combined with captures, they decrypt sessions and must be protected as secrets.
- **"Computing SHA-256 makes a PCAP secure."** No. Hashes support integrity checks only; they do not encrypt or scrub content.
- **"Redacting in the dashboard is enough."** No. Raw logs may already be stored in agents, collectors, queues, backups, or archives.
- **"IP addresses are always public data."** No. IPs can tie to users, devices, or activities and require contextual handling.
- **"You can share a PCAP after deleting a few packets."** No. Remaining packets can still contain credentials, PII, or topology.
- **"Deleting a file from a folder removes every copy."** No. Backups, snapshots, log collectors, and downloads may persist.

## 22. Hands-On Exercises

1. **Classify logs:** Take an authorized sample log. Highlight PII, credentials, session identifiers, topology, and metadata needed for diagnostics.
2. **Design an allowlist:** Write a log schema for a TCP request and a UDP datagram. Keep only event, timestamp, protocol, payload length, latency, outcome, and a pseudonymized request ID.
3. **Test redaction:** Build mock requests containing Authorization, Cookie, API key, and query-string tokens. Verify the logger never emits raw values.
4. **Compare capture vs. display filters:** Capture a lab flow with BPF, open the PCAP, and apply a display filter. Demonstrate that display filters do not delete packets from the file.
5. **Test snap lengths:** Capture test traffic using varying snap lengths. Inspect remaining headers and payload bytes; document why snap length is not guaranteed redaction.
6. **Export metadata:** Use `tshark -T fields` to build a TSV containing only timestamps, tuples, flags, sequence/ACK, and lengths. Check whether exported files still hold sensitive IPs or hostnames.
7. **Secure files:** Create a restricted capture directory in a lab, compute SHA-256, make a working copy, and log every transformation.
8. **Inspect TLS metadata:** Capture a test TLS connection and identify fields visible without a key log. Never capture key logs from real user traffic.
9. **Simulate a token leak:** Inject a dummy token into test logs, trace every sink receiving the event, and draft a rotation/purge plan per lab policy.

Use only synthetic data or traffic in environments you are authorized to test. Never collect real user credentials, user content, or live TLS key logs for exercises.

## 23. Mastery Check

Before wrapping up protecting logs and packet captures, answer for yourself:

- [ ] What categories of sensitive data can logs and PCAPs contain?
- [ ] How does data minimization reduce risk?
- [ ] Why is allowlist structured logging safer than serializing full requests?
- [ ] How do masking, redaction, pseudonymization, and anonymization differ?
- [ ] Why can unsalted hashes of IPs/emails be reversed?
- [ ] Which headers, URLs, and exceptions commonly contain credentials?
- [ ] Why doesn't TLS eliminate all metadata?
- [ ] What can a TLS key log reveal when paired with a PCAP?
- [ ] How do capture filters differ from display filters?
- [ ] Why isn't snap length a guaranteed payload removal mechanism?
- [ ] When should flow metadata be chosen over full packet captures?
- [ ] How must PCAP files be protected in storage, access, sharing, and retention?
- [ ] SHA-256 supports integrity, yet which security properties does it not provide?
- [ ] How should you respond when real tokens are found in logs or captures?

You have mastered this topic when you can gather sufficient evidence to diagnose TCP/UDP while proving logs/captures hold only necessary data with explicit access and retention controls, and can produce minimized copies for sharing.

## Key Terminology

| Term | Meaning |
|---|---|
| PII | Information that can identify or link to an individual |
| Credential | Information used to authenticate, such as passwords, tokens, or API keys |
| Secret | Confidential data requiring protection, including keys, tokens, and TLS traffic secrets |
| Data minimization | Collecting/retaining only data required for a defined purpose |
| Structured logging | Logging following a schema with explicit fields and types |
| Allowlist | List of fields permitted to be logged or shared |
| Masking | Obscuring part of a value |
| Redaction | Removing or replacing sensitive values |
| Pseudonymization | Replacing identifiers with alternate codes that remain linkable under controlled conditions |
| Anonymization | Transforming data to reasonably reduce individual identifiability |
| PCAP/PCAPNG | Packet capture file formats |
| Capture filter | BPF/libpcap filter applied during packet capture |
| Display filter | Wireshark filter altering only displayed packets |
| Snap length | Maximum bytes retained per packet in a capture |
| TLS key log | File containing traffic secrets capable of decrypting corresponding sessions |
| Retention | Duration data is permitted to be kept |
| Chain of custody | Process recording and preserving evidence origin and handling |
| Flow telemetry | Metadata about flows such as tuples, timings, packet/byte counts, and states |
