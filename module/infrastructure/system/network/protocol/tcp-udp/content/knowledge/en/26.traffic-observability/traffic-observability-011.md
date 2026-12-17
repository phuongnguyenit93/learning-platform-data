# Anonymizing and Storing PCAP Files for Analysis

PCAP/PCAPNG files record packets at a network observation point. They can contain IP addresses, MAC addresses, ports, domain names, communication timestamps, TLS metadata, and application payloads. Consequently, captures are valuable for TCP/UDP troubleshooting yet can also hold personal data, internal details, cookies, tokens, or business data.

A sound workflow minimizes collected data upfront, secures original captures, generates sanitized/anonymized derivatives for sharing, and verifies processed files before release. Simply rewriting IP addresses in packets is not enough to guarantee privacy: payloads, DNS, timestamps, interface names, PCAPNG metadata, and TLS key logs can also leak information.

## 1. What Do PCAP and PCAPNG Store?

PCAP is a widely supported packet capture format typically storing timestamps, packet lengths, and captured bytes. PCAPNG is a newer capture format supporting multiple interfaces in a single file and adding metadata per section, interface, and packet.

| Format | Characteristics | Privacy considerations |
| --- | --- | --- |
| PCAP | Simple format supported by many tools; typically tied to a single link-layer type per file | Packet bytes and timestamps can still contain sensitive data |
| PCAPNG | Contains section/interface blocks, metadata, comments, name-resolution info, and optionally Decryption Secrets Blocks | Extra metadata can expose interfaces, hostnames, capture context, or TLS secrets |

Neither PCAP nor PCAPNG encrypts data automatically. Anyone with read access can analyze stored packets. For PCAPNG, also inspect metadata and secrets blocks; a capture file can contain TLS key logs if secrets were intentionally embedded.

## 2. Sensitive Data That Can Appear in Captures

Even when payloads are encrypted, packet captures can still reveal substantial information:

- **Network addresses:** source/destination IPs, MACs, VLAN IDs, subnets, and internal network layout.
- **Ports and protocols:** running services, application types, connection patterns, and management ports.
- **Names and metadata:** DNS queries/responses, hostnames, TLS certificate metadata, SNI where observable, DHCP options, SSIDs, or interface names.
- **Unencrypted payloads:** HTTP headers/bodies, cookies, Authorization headers, internal DNS, credentials, or business data.
- **Timing patterns:** working hours, access frequency, session durations, and relationships between systems.
- **Decryption material:** TLS key logs or secrets embedded inside PCAPNG can enable decrypting corresponding traffic.

Header-only captures can still be sensitive. For instance, internal IP lists and connection timestamps can expose topology, server roles, or individual user activity.

## 3. Minimizing Data Before Capturing

The most effective anonymization starts by not collecting unnecessary data. Before capturing, define the diagnostic question and collect only the needed scope:

1. Select the right interface and traffic direction.
2. Use a capture filter to limit relevant hosts, subnets, protocols, or ports.
3. Capture only for the required timeframe.
4. Choose an appropriate snap length; if only headers are needed, avoid storing full payloads.
5. Avoid capturing interfaces carrying multi-tenant or unrelated user traffic if a narrower capture point exists.
6. Collect TLS secrets or full payloads only with explicit approval and a concrete investigative need.

Example capturing TCP 443 with a capped snap length:

```bash
sudo tcpdump -i eth0 -nn -s 128 -C 100 -W 10 \
  -w /var/lib/pcap/edge.pcap 'tcp port 443'
```

In this example:

- `-i eth0` selects the interface.
- `-nn` skips resolving addresses and ports to names, making output easier to correlate and avoiding extra lookups.
- `-s 128` stores at most the first 128 bytes of each packet; this is an example of payload reduction, not suitable for every analysis.
- `-C 100` rotates files around ~100 MB.
- `-W 10` bounds the file ring; with size-based rotation, older files can be overwritten once the ring wraps.
- `'tcp port 443'` is a BPF capture filter limiting which packets are written to disk.

A small snap length can truncate payload fields needed for analysis, and does not guarantee all secrets are excluded: sensitive values can appear in the very first bytes. Capture filters must also be chosen carefully; overly broad filters gather unrelated data, while overly narrow filters miss needed packets.

## 4. Capture Filters Differ from Display Filters

This distinction is critical for data protection:

| Filter type | When applied? | Removes packets from the saved file? |
| --- | --- | --- |
| Capture filter (BPF) | Before or during capture | Yes; non-matching packets are not written to the capture |
| Wireshark display filter | When opening and viewing the file | No; it only hides packets in the UI while data remains in the file |

For instance, `tcp port 443` used as a capture filter limits which packets are written. By contrast, display filter `tcp.port == 443` in Wireshark only changes what is shown on screen; sending that file to someone else still delivers all originally captured packets.

Never use a display filter as an anonymization tool. To exclude packets from a shared derivative, generate a new file using a capture-extraction/editing tool or sanitization pipeline, then verify the output file.

## 5. Anonymizing IP Addresses

IP addresses are usually the first fields addressed before sharing captures. Several strategies exist depending on analytical needs:

| Method | Benefit | Risks/limitations |
| --- | --- | --- |
| Replace with fixed dummy addresses via mapping | Preserves per-host relationships across packets | Mapping table must be protected; rules may be guessed if patterns leak |
| Keyed pseudonymization | Same address always maps to same token under the key, preserving flow correlation | Does not automatically preserve subnet structure; requires key protection and collision checks |
| Prefix-preserving anonymization | Preserves prefix/subnet relationships for topology analysis | Still exposes partial network structure; not absolute anonymity |
| Per-packet random replacement | Masks addresses directly | Breaks flow correlation, TCP handshakes, NAT mappings, and bidirectional analysis |
| Zeroing fields or dropping packets | Significantly reduces sensitive data | Can strip context or render packets undecodable |

If TCP streams must remain analyzable, apply consistent mapping for each IP across the entire capture and both directions. Randomizing addresses per packet makes one connection look like many unrelated endpoints, destroying flow correlation.

Do not use plain unkeyed hashes on IPs when protection against reversal is required. The IPv4 space is small enough for dictionary attacks. Use keyed pseudonymization or a controlled mapping; store keys/mappings separately from captures and restrict reversal access strictly.

## 6. Anonymizing MACs, Ports, and Network Identifiers

MAC addresses reveal hardware vendors via OUIs and identify specific devices. VLAN IDs, DHCP client identifiers, hostnames, SSIDs, interface names, and internal protocol identifiers can also expose topology.

Handling options:

- Replace MAC addresses with a consistent per-capture mapping if tracking a device across packets is required.
- Strip or map hostnames, DHCP identifiers, SSIDs, and interface descriptions.
- Retain VLANs/subnets only when needed for path troubleshooting; otherwise generalize or pseudonymize.
- Evaluate ports: retain well-known service ports if protocol identification is required, while mapping ephemeral ports to reduce session/user linkability.
- When source/destination port relationships matter, apply consistent mapping across the file rather than per-packet changes.

Keeping partial metadata for analytical utility is always a trade-off. Keeping OUIs helps identify hardware vendors yet discloses device types; keeping VLAN IDs helps trace routing issues yet reveals network segmentation.

## 7. Handling Payloads and Application Data

Payloads can expose sensitive data even after headers are anonymized. Examples include:

- Plaintext HTTP: cookies, tokens, auth headers, query strings, and form bodies.
- DNS: internal domains, hostnames, service names, and user queries.
- Management protocols: usernames, configs, commands, or device info.
- SMB/file transfer: filenames, metadata, and file contents.
- Custom protocols: request IDs, emails, account IDs, or business records.

Controls:

1. Do not capture payloads if headers suffice to answer the diagnostic question.
2. Use an appropriate snap length to cap stored payload bytes, while checking whether early bytes still leak sensitive values.
3. If payloads must be shared, use protocol-aware parsers to scrub or replace sensitive fields; avoid arbitrary byte edits in binary packets.
4. If payloads are encrypted, exclude key logs and secrets from shared files unless separately approved.
5. Verify the sanitized file by searching for known sensitive patterns and testing that parsers/flows still decode properly.

You cannot anonymize encrypted payloads by overwriting a few ciphertext bytes. Doing so typically breaks authentication tags or integrity checks. If decrypted content must be sanitized, process it at the application layer in a controlled environment and produce an appropriate shareable artifact.

## 8. Timestamps and Linkable Data

Timestamps enable RTT, retransmission, ordering, and multi-capture correlation. Yet exact wall-clock times can reveal work schedules, user activity, or sensitive incident timing.

Risk-reduction options:

- Shift all timestamps by a constant offset to preserve relative intervals while hiding absolute date/time.
- Reduce timestamp precision if only second- or minute-level resolution is needed.
- Strip absolute timestamps from reports and retain only computed latencies.
- Do not add arbitrary independent jitter when RTT or packet ordering matters; it distorts timing relationships.

When correlating multiple captures, apply the exact same offset or time-shift rule across related files. Document the rule in the manifest so analysts understand how timestamps were transformed.

## 9. Anonymization Must Preserve Packet Consistency

Modifying packet headers can invalidate checksums. For instance, TCP/UDP checksums cover an IP pseudo-header, so rewriting IP addresses requires recalculating transport checksums. For IPv4, changing addresses also affects the IPv4 header checksum.

When processing captures, keep in mind:

- Recompute IPv4 header checksums after rewriting IPv4 addresses.
- Recompute TCP/UDP checksums when relevant addresses or ports change.
- Update length fields if payloads or packet structures change.
- Keep endpoint mappings consistent in both directions.
- Verify TCP sequence/acknowledgment numbers and protocol framing if payload lengths are modified.
- Do not edit TLS ciphertext as if it were plaintext; data will fail integrity checks.

Specialized tools like `tcprewrite` support rewriting addresses/fields and repairing checksums as designed. `editcap` is useful for operations like extracting ranges, splitting files, or adjusting snap length, though you should not assume a packet filter alone fully anonymizes all metadata or payloads. Choose tools suited to the fields being scrubbed and verify outputs.

## 10. Workflow for Creating an Anonymized Capture

A repeatable workflow:

1. **Preserve the original:** store the raw capture in an access-restricted area; never edit the original in place.
2. **Create a working copy:** copy to an isolated processing area with restricted read/write permissions.
3. **Define required fields:** decide which IPs, ports, timestamps, payloads, VLANs, or metadata are truly needed for the diagnostic question.
4. **Apply mappings:** consistently pseudonymize IPs/MACs/ports/identifiers; scrub payloads with appropriate parsers if needed.
5. **Remove secrets and sensitive metadata:** inspect TLS key logs, comments, interface names, name-resolution records, and PCAPNG blocks.
6. **Verify structure:** open the derivative in Wireshark/`tshark`; inspect packet counts, protocol decoding, checksums, flow directions, and TCP streams.
7. **Check for leaks:** search for known IPs, hostnames, tokens, cookies, emails, or sensitive strings, including out-of-packet metadata.
8. **Write a manifest:** document capture point, filter, snaplen, timeframe, tool/version, and transformations applied.
9. **Compute hashes:** calculate SHA-256 separately for the original and derivative; store hashes in the manifest or evidence system.
10. **Share the derivative:** deliver only to authorized recipients over approved secure channels.

Anonymization is not always strictly irreversible. If mappings must be retained to correlate future captures, treat mapping tables/keys as sensitive material, store them separately, and enforce strict access controls.

## 11. Storing Original Captures Securely

Original captures should be managed like sensitive data or technical evidence:

- Store in directories or object storage with least-privilege access permissions.
- Encrypt at rest using organizational or storage-platform key management.
- Transfer files only over TLS/SSH or approved secure channels.
- Enable audit logging for reads, downloads, permission changes, and deletions.
- Keep originals read-only or immutable when forensics/incident workflows require evidence preservation.
- Separate TLS key logs, mapping keys, and secret material from PCAPs; if embedded in PCAPNG, classify and protect the file at the corresponding sensitivity level.
- Never upload captures containing real data to public analysis services or share broadly via unapproved chat/email.

SHA-256 hashes verify whether a file changed after hashing. Hashing does not encrypt a file, does not prove its contents were anonymized, and does not replace access control.

## 12. Retention, Rotation, and Secure Deletion

Captures can grow rapidly. Define retention periods by purpose:

| Capture category | Reference policy |
| --- | --- |
| Short routine debug capture | Retain briefly only as long as needed to confirm and close the ticket |
| Incident investigation capture | Retain per organizational incident/evidence procedures and legal requirements |
| Anonymized capture for research | Retain per approved purpose, after checking re-identification risk |
| Capture holding secrets or sensitive payloads | Strictly minimize access and retention; delete via controlled procedures |

Ring buffers cap disk consumption by overwriting older files once the ring fills. They fit continuous monitoring with a defined retention window, but are unsuitable as the sole evidence store if files might be overwritten before preservation.

When retention expires, delete files per storage-system procedures. Across SSDs, snapshots, backups, and object-storage versioning, deleting a single file path may leave physical or hidden copies behind. Apply platform retention lifecycles and appropriate crypto-erasure or secure deletion, and verify backup retention as well.

## 13. Example Capture with Rotation and Restricted Permissions

Linux example creating a root-only directory and capturing TCP 443 with file rotation:

```bash
sudo install -d -m 0700 /var/lib/pcap/restricted

sudo tcpdump -i eth0 -nn -s 128 -C 100 -W 10 \
  -w /var/lib/pcap/restricted/edge.pcap 'tcp port 443'
```

Notes:

- Mode `0700` restricts directory access to the owner; manage capture user/service accounts and operational access per policy.
- `-C 100 -W 10` creates a size-bounded file ring; older files can be overwritten when the ring wraps.
- `-s 128` is an illustrative snap length; adjust based on goals and required data.
- Capture filters limit recorded traffic, but do not anonymize remaining IPs, metadata, or payloads.

With `dumpcap`, you can use a time-based ring buffer:

```bash
sudo dumpcap -i eth0 -f 'tcp port 443' -s 128 \
  -b duration:300 -b files:12 \
  -w /var/lib/pcap/restricted/edge.pcapng
```

This example rotates files by interval and max file count. Check `dumpcap --help` for your version and verify directory permissions, disk capacity, and overwrite behavior before running in production.

## 14. Inspecting Files and Generating a Manifest

`capinfos` displays summary details about a capture such as start/end times, packet count, and file size:

```bash
capinfos -a -e -c -s edge.pcapng
```

Compute hash:

```bash
sha256sum edge.pcapng
```

On Windows PowerShell:

```powershell
Get-FileHash .\edge.pcapng -Algorithm SHA256
```

A manifest should record:

| Field | Example content |
| --- | --- |
| Capture ID | Incident ID or task ID |
| Capture point | Edge router, server interface, or mirror port |
| Interface/link type | Interface name and link-layer type |
| Capture filter | BPF filter used |
| Snap length | Maximum bytes saved per packet |
| Start/end time | Timestamps with timezone and shift rule if anonymized |
| Tool/version | tcpdump, dumpcap, Wireshark, and versions |
| Packet/drop counters | Packets recorded and capture-engine drops if reported |
| Transformations | Applied IP/MAC/port/payload/time mappings |
| Hash | SHA-256 of original and derivative |
| Retention/classification | Sensitivity level, owner, and expiration date |

Hashes for original and derivative files must be stored separately. If an anonymized file is edited again, generate a new hash and update the manifest rather than overwriting prior artifact hashes.

## 15. Verifying an Anonymized File Before Sharing

Before sending the file to anyone else, check at least:

1. Open the file in Wireshark or `tshark` to confirm it parses cleanly.
2. Verify packet count, timestamps, and protocol decoding suit the analytical goal.
3. Confirm identical IP/MAC/ports map consistently in both directions.
4. Check IPv4/TCP/UDP checksums after rewriting; remember checksum offload can make host captures show uncomputed checksums.
5. Check TCP streams, sequence/ACK numbers, and payload framing remain analyzable.
6. Search for known sensitive addresses, hostnames, cookies, tokens, emails, or strings.
7. Inspect PCAPNG comments, interface names, name-resolution blocks, and Decryption Secrets Blocks.
8. Confirm timestamps follow the documented rule and the manifest describes them accurately.
9. Compute the hash of the final derivative file.
10. Re-open the exact file being shared, not just an intermediate file prior to the final step.

Verification cannot prove with absolute certainty that zero sensitive data remains. Combine data minimization, parser-aware sanitization, metadata review, and formal approval before sharing.

## 16. Common Mistakes

| Mistake | Risk | Mitigation |
| --- | --- | --- |
| Using only a display filter then sharing the file | Hidden packets remain intact in the capture | Generate a derivative via capture/extract filters or file-editing tools |
| Rewriting IPs while keeping payloads untouched | Tokens, hostnames, cookies, or personal data still leak | Scrub payloads with protocol-aware parsers and drop sensitive fields |
| Inconsistent IP rewriting | Breaks bidirectional correlation and flows | Use stable mapping across the whole capture |
| Rewriting IPs/ports without fixing checksums | Broken packet decoding or transport analysis | Use tools supporting checksum repair and verify output |
| Using unkeyed IP hashes | Reversible via address dictionary attacks | Use keyed pseudonymization or protected mappings |
| Keeping absolute timestamps | Exposes operational schedules and event times | Shift timestamps or reduce precision when appropriate |
| Leaving TLS key logs in PCAPNG | Recipients can decrypt traffic | Strip secrets from shared files and protect separately |
| Capping snaplen alone and assuming anonymization | Secrets may sit in the initial bytes | Inspect actual payloads and apply parser-aware sanitization |
| Ring buffer overwriting evidence | Loses needed investigation captures | Preserve critical files before ring rotation overwrites them |
| Missing hashes/manifest | Hard to verify file integrity or understand context | Record capture metadata and hash every artifact |

## 17. Key Points to Remember

- PCAP/PCAPNG files can hold sensitive IPs, MACs, ports, DNS, payloads, timestamps, and metadata; the formats do not encrypt files automatically.
- PCAPNG supports metadata and secrets blocks, so inspect comments, interface details, and TLS key logs.
- Minimize data at capture time using narrow interfaces, filters, snaplen, and minimal duration.
- Capture filters exclude packets from the file; display filters only hide packets during viewing.
- Anonymizing IP/MAC/ports requires consistent mapping to preserve flow analysis.
- Payloads and timestamps can still identify users even after addresses are rewritten.
- Header rewrites must update checksums/lengths appropriately; re-verify TCP streams and protocol decoding.
- Keep original captures access-restricted; share only verified derivatives.
- Encryption at rest/in transit, access control, audit logs, and retention lifecycles protect captures end-to-end.
- SHA-256 verifies integrity, not anonymization or encryption.
- Ring buffers can overwrite older files; preserve evidence before the retention window rolls over.
- Before sharing, verify packets, metadata, secrets, identifying strings, and the hash of the final artifact itself.
