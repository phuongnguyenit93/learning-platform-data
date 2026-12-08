# Serialization, Format Versioning, and Recovering Structures from Stored Data

An in-memory data structure exists only while its process is running. To reuse it after closing the program, moving machines, or recovering from a crash, we must **serialize** its state into a storable format and **deserialize** it to rebuild the structure in memory.

A saved file should not depend on pointer addresses, process-specific object layouts, or memory allocation order. It needs an explicit contract: what data is stored, how keys and references are represented, the schema version, error checking, and recovery when a file is partially written. When formats evolve over time, programs also need compatibility and migration strategies.

This lesson uses a binary search tree (BST) as an example. We will convert the tree into node records with IDs, store the root ID and child IDs, wrap the payload in an envelope with magic, version, and checksum, and then validate and rebuild nodes in two passes. The same principles apply to graphs, B-trees, heaps, hash tables, and other external-memory structures.

This topic belongs to the **External-Memory Data** chapter of the data structures module. The goal is not just writing a file, but ensuring files can be identified, verified, upgraded, and restored into a structure satisfying its invariants.

## Learning Objectives

After this lesson, you can:

- Distinguish the logical state of a data structure from its physical layout in RAM.
- Explain serialization, deserialization, snapshots, and schemas.
- Design an envelope with magic, version, payload, and checksum.
- Represent links between nodes using stable IDs instead of pointers.
- Build a two-pass recovery workflow: create nodes first, then wire references.
- Validate data types, duplicate IDs, dangling references, cycles, and BST invariants.
- Design migrations with explicit source and target versions.
- Distinguish checksums for corruption detection from signatures/source authentication.
- Write snapshots in ways that reduce the risk of leaving partial files on crashes.
- Combine snapshots with write-ahead logs when data is large or continuously updated.
- Analyze time, space, and common mistakes when saving/restoring.

## 1. Why Serialize Data Structures?

Suppose a program manages millions of keys in a binary search tree. When the process exits, all nodes and pointers in the process heap lose meaning. To restart quickly, we need to save the tree state to disk.

A snapshot can serve many purposes:

- Restarting an application without rebuilding data from scratch.
- Backing up before software upgrades.
- Transferring data to another machine or process.
- Creating a restore point before a risky operation.
- Sharing data across programs written in different languages.
- Supporting auditing or historical queries.

### Serialization and Deserialization

- **Serialization:** converting an in-memory structure into a byte sequence under a defined format.
- **Deserialization:** reading the byte sequence, validating the format, and recreating the structure in memory.
- **Snapshot:** a record of state at a logical point in time.
- **Schema:** description of data fields, types, meanings, and validity rules for a payload.
- **Migration:** converting a payload from an old schema version to a new schema.

Proper serialization must preserve data semantics and required invariants. For instance, a restored BST must still have every key in a left subtree smaller than the node's key, and every key in a right subtree larger than the node's key.

## 2. Save Logical State, Not Memory Addresses

A node in RAM may contain:

- Key value.
- Pointer to the left node.
- Pointer to the right node.
- Counters, colors, metadata, or a parent pointer.

Pointer addresses only have meaning within the current process's address space. Writing those addresses directly to a file and reading them back in another process creates invalid references.

Instead, assign each node an **ID** scoped to the snapshot:

~~~text
In RAM                            In file

node A @ 0x7ff...                 id=10, key=8, left=11, right=12
   /       \                      id=11, key=3, left=null, right=null
node B   node C                   id=12, key=14, left=null, right=null

Pointers are addresses            Links are stable IDs
~~~

IDs can be sequential integers, UUIDs, or page IDs depending on the format. For small BST snapshots, sequential integers are simple enough.

Key point: an ID is a node's name in the file, not a RAM address. During recovery, the program creates new objects and builds an ID-to-node lookup map; only afterward does it wire `left` and `right` fields.

### Logical Format vs. Physical Format

There are two design levels:

- **Logical format:** stores keys, values, parent/child relationships, ordering, configuration, and metadata needed to reconstruct the structure.
- **Physical format:** governs byte layout, page size, offsets, alignment, endianness, per-page checksums, and how indexes are laid out on disk.

JSON suits learning schemas, migrations, and data validation. Large external-memory structures typically use binary page formats to read/write block by block without loading the entire file.

Do not confuse an internal object dump with a durable storage format. Dumps depend on implementation details; durable formats must be designed like contractual protocols.

## 3. Designing Snapshot Schemas and Envelopes

A snapshot file should include an outer wrapper (*envelope*) so readers know which format the file uses and how to interpret the payload.

A minimal envelope may contain:

| Field | Role |
|---|---|
| magic | Identifies the file type |
| version | Schema version |
| payload | Structure data |
| checksum | Detects unexpected payload/envelope modifications |

Example BST payload:

~~~json
{
  "root": 10,
  "nodes": [
    {"id": 10, "key": 8, "left": 11, "right": 12},
    {"id": 11, "key": 3, "left": null, "right": null},
    {"id": 12, "key": 14, "left": null, "right": null}
  ]
}
~~~

In the example:

- `root` is the ID of the root node.
- Each record has a unique ID.
- `left` and `right` are child node IDs or `null`.
- `key` is an integer key.
- Every referenced ID must exist in the `nodes` list.

A version 2 envelope might look like:

~~~json
{
  "magic": "CDS-SNAPSHOT",
  "version": 2,
  "payload": {
    "root": 10,
    "count": 3,
    "nodes": [
      {"id": 10, "key": 8, "left": 11, "right": 12},
      {"id": 11, "key": 3, "left": null, "right": null},
      {"id": 12, "key": 14, "left": null, "right": null}
    ]
  },
  "sha256": "..."
}
~~~

The `count` field is metadata that can be cross-checked against the record count. It helps detect truncated files or malformed schemas. If metadata is duplicated in a file, specify which field is authoritative and verify they match.

### Schema Rules to State Explicitly

- Names and types of all fields.
- Required vs. optional fields.
- Meaning of `null`.
- Valid value domains, e.g., keys must be integers.
- Unique ID and valid reference rules.
- Whether unknown extension fields are allowed.
- How missing fields are handled when reading older versions.
- Limits on file size, node count, string lengths, and depth.

A schema is not just a list of field names. It is also the set of constraints making a payload valid.

## 4. Record Ordering and Reference Linking

A linked structure does not strictly have to store nodes in a specific traversal order. If every link uses an ID, a record can appear before or after the record it references. The decoder simply reads all records, populates the ID map, and then connects links.

### Two-Pass Recovery

**Pass 1 — Create nodes:**

- Read each record.
- Verify no duplicate IDs.
- Create nodes holding basic data.
- Store in an ID-to-node map.

**Pass 2 — Connect links:**

- For each record, look up child IDs in the map.
- Assign `left`/`right` nodes accordingly.
- If a referenced ID does not exist, reject the snapshot.

~~~text
File records
     |
     v
Pass 1: create nodes and ID map
     |
     +--> 10 -> Node(key=8)
     +--> 11 -> Node(key=3)
     +--> 12 -> Node(key=14)
     |
     v
Pass 2: wire references
     |
     +--> node 10.left  = node 11
     +--> node 10.right = node 12
     |
     v
Root = node 10
~~~

This handles cases where child nodes are written before parent nodes. It is also the foundation for storing graphs with cycles: edges are connected once all vertices exist. However, when the target structure is a tree, we must still verify there are no cycles or nodes with multiple parents.

### IDs Should Not Depend on RAM Allocation Order

Do not persist Python's `id(node)`, C/C++ pointer addresses, or object hash codes as durable IDs. Those values can change on subsequent runs. Snapshot IDs should be explicitly generated and managed during serialization.

## 5. Integrity Checking with Checksums

Files can be corrupted by partial writes, disk faults, transmission errors, or accidental edits. Checksums detect when bytes no longer match what was written.

A simple workflow:

1. Convert the protected portion of the envelope into bytes using canonical rules.
2. Compute SHA-256 over those bytes.
3. Write the digest into the `sha256` field.
4. On read, reconstruct the exact canonical bytes and recompute the digest.
5. Compare digests before trusting the payload.

**Canonical encoding** means the same logical data must yield the exact same byte sequence. For JSON, fix UTF-8, sorted keys, separators, and number formatting. The code example below hashes canonical JSON after parsing; changing whitespace or field order while preserving logical data will not alter the digest. If you need to detect any raw byte alteration, hash raw file bytes under a fixed framing rule rather than parsing and canonicalizing.

Checksums cannot repair corrupted files. They only report that data failed validation. Recovery usually involves loading another backup or replaying logs from a valid snapshot.

### Checksums Are Not Source Authentication

SHA-256 uses no secret key to catch accidental corruption or canonical content changes, yet anyone able to modify the file can also recompute SHA-256. If you need source authentication or tamper resistance, use HMAC with a secret key or digital signatures. Never treat a plain checksum as tamper-proofing.

## 6. Format Versioning and Compatibility

Schemas evolve over time. For example:

- Version 1 stores `root` and `nodes`.
- Version 2 adds `count` to verify node count.
- Version 3 might add key-comparator metadata or per-page checksums.

Do not assume old files are automatically compatible with new code. Readers must inspect `version` explicitly and pick the matching decoder.

### Three Compatibility Policies

- **Backward compatibility:** new programs can read old files.
- **Forward compatibility:** old programs ignore extensions in new files, if the schema is designed to permit it.
- **Breaking change:** changes that old readers cannot safely interpret; requires a new version and possibly migration.

For data structures, ignoring unknown fields is safe only when those fields are truly optional metadata. If a new field alters link semantics, ordering, or key comparison, old readers must not ignore it.

### Explicit Migration

A migration takes the form:

\[
migrate_{1\rightarrow2}(payload_1)=payload_2.
\]

For instance, version 1 lacked `count`; migration can compute `count` = number of records in `nodes` and produce a version 2 payload. Do not guess versions from whether `count` happens to appear, because a corrupted file or a file from another schema could share a similar shape.

Readers should:

1. Verify `magic`.
2. Read `version`.
3. Verify checksum under that version's exact rules.
4. Decode the corresponding schema.
5. Run declared migrations to bring the payload to the current internal schema.
6. Verify structural invariants after migration.

Do not overwrite old files on disk with the new version merely because reading succeeded. Upgrading files on disk is a separate operation; create a new file safely and replace only after the new version is verified.

## 7. Recovery Must Validate Structure, Not Just Parse JSON

A payload that parses successfully does not necessarily represent a valid BST. Examples:

- Two records share the same ID.
- `root` points to a nonexistent ID.
- A parent node points to a child node missing from the file.
- Two parent nodes point to the same child node.
- A cycle exists.
- Nodes exist that are unreachable from `root`.
- A key in the left subtree is greater than or equal to the parent's key.
- A key in the right subtree is less than or equal to the parent's key.
- The `key` field is the string `"8"` instead of the integer `8`.

For a BST without duplicate keys, every key in the left subtree must be strictly less than the node's key; every key in the right subtree must be strictly greater than the node's key. Checking only against the immediate parent is insufficient: min/max bounds must be propagated down the entire tree.

### Validation Layers

| Layer | Example checks |
|---|---|
| Syntax | Valid JSON, valid UTF-8 |
| Envelope | Valid magic, supported version, valid checksum |
| Schema | Required fields present, correct types |
| References | Unique IDs, all child IDs exist |
| Topology | No cycles, no multi-parent nodes, all nodes reachable |
| Invariants | BST ordering, node count, consistent metadata |
| Resources | Node count, file size, depth within limits |

Resource limits are vital when reading untrusted files. A syntactically valid JSON file can still hold billions of records or deeply nested structures causing out-of-memory errors or stack overflows.

## 8. Separate Parsing, Validation, and Construction

A reliable loader should split into phases:

1. **Read bytes:** read the file within allowed size limits.
2. **Parse envelope:** parse syntax without allocating application structures yet.
3. **Verify integrity:** check checksum on exact canonical bytes.
4. **Decode schema:** validate fields and version.
5. **Migrate:** convert payload to current schema if needed.
6. **Validate references/invariants:** verify logical structure.
7. **Construct:** instantiate objects and connect references.
8. **Publish root:** expose the root only after all steps succeed.

If objects are constructed and exposed incrementally while reading, a mid-stream error can leave a half-built structure that other code accidentally uses. Build into temporary state, verify everything, and only then activate the root.

### Why Validate Before Linking?

Suppose a record references ID 999 yet the file has no node 999. If links are wired immediately during parsing and errors are ignored, the tree ends up missing a branch. Validating all IDs upfront lets the loader reject the snapshot before publishing any structure.

## 9. Writing Snapshots Safely Against Process Crashes

Overwriting an existing snapshot file directly risks process termination mid-write. In that case, the old file is partly overwritten, the new file is incomplete, and no valid copy remains for startup.

A common pattern is **write temp + atomic replace**:

1. Create a temporary file in the same directory as the destination file.
2. Write all snapshot bytes to the temporary file.
3. Flush application buffers.
4. Call `fsync` on the file to ask the OS to push data to storage.
5. Close the file.
6. Rename/replace the destination file with the temporary file using a filesystem-supported atomic rename/replace.
7. On POSIX systems, if rename durability across power loss is required, also `fsync` the parent directory.

Place the temporary file on the same filesystem as the target so rename can retain atomicity. Exact durability details depend on filesystem, OS, and hardware; atomic visibility does not guarantee every byte survived power loss without proper syncs.

### Two Snapshot Files

You can maintain `snapshot.current` and `snapshot.previous`. Delete the old copy only after the new copy has been written, verified, and swapped in. For critical systems, use a manifest or rule picking the newest committed generation rather than relying solely on filenames.

## 10. Combining Snapshots with a Write-Ahead Log

For continuously mutating structures, rewriting an entire snapshot after every operation is too costly. One solution is:

- Snapshots save state at sequence number s.
- A write-ahead log (WAL) records operations after s.
- Each log record carries a sequence number, operation type, payload, and checksum.
- On startup, load the snapshot and replay log records with sequence numbers greater than s.

WAL rule: a log record describing an update must be durably persisted before that update is considered committed. If structural data is written first without a durable log, recovery after a crash may not know which operations were acknowledged.

### Recovery Flow

~~~text
Snapshot at sequence 100
          |
          v
Restore structure from snapshot
          |
          v
Read WAL by sequence
          |
          +--> 101: insert(key=25)
          +--> 102: delete(key=8)
          +--> 103: update(key=14, value=...)
          |
          v
Replay valid records after 100
          |
          v
Recovered state at sequence 103
~~~

If the WAL is truncated mid-way through the last record, replay only complete records with valid checksums and valid sequence order. Clearly define when a record counts as committed; some systems use commit markers or transaction records.

### Checkpointing

After replaying a sufficiently long log, take a new snapshot at the current sequence. Once the new snapshot is safely written and committed, old WAL segments no longer needed can be truncated or rotated.

Checkpointing bounds recovery time. Without it, each startup might have to replay a very long log history.

## 11. Illustrative Implementation: Versioned and Checksummed BST Snapshot

The example below uses JSON for readability. Format:

- Version 1: payload contains `root` and `nodes`.
- Version 2: payload contains `root`, `nodes`, and `count`.
- Writer always writes version 2.
- Reader accepts versions 1 and 2; version 1 is migrated by adding `count`.
- SHA-256 checksum is computed over canonical JSON of `magic`, `version`, and `payload`.

~~~python
from __future__ import annotations

import hashlib
import hmac
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path


MAGIC = "CDS-SNAPSHOT"
CURRENT_VERSION = 2
MAX_FILE_BYTES = 64 * 1024 * 1024
MAX_NODES = 1_000_000


@dataclass
class Node:
    key: int
    left: "Node | None" = None
    right: "Node | None" = None


def canonical_bytes(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON field: {key}")
        result[key] = value
    return result


def tree_to_payload(root):
    if root is None:
        return {"root": None, "count": 0, "nodes": []}

    ids_by_object = {id(root): 0}
    records = []
    queue = [root]
    index = 0

    def get_id(node):
        if node is None:
            return None
        identity = id(node)
        if identity not in ids_by_object:
            ids_by_object[identity] = len(ids_by_object)
            queue.append(node)
            if len(queue) > MAX_NODES:
                raise ValueError("node limit exceeded")
        return ids_by_object[identity]

    while index < len(queue):
        node = queue[index]
        node_id = ids_by_object[id(node)]
        left_id = get_id(node.left)
        right_id = get_id(node.right)

        if not isinstance(node.key, int) or isinstance(node.key, bool):
            raise TypeError("BST keys must be integers")

        records.append({
            "id": node_id,
            "key": node.key,
            "left": left_id,
            "right": right_id,
        })
        index += 1

    return {"root": 0, "count": len(records), "nodes": records}


def make_envelope(payload, version=CURRENT_VERSION):
    body = {
        "magic": MAGIC,
        "version": version,
        "payload": payload,
    }
    digest = hashlib.sha256(canonical_bytes(body)).hexdigest()
    return {**body, "sha256": digest}


def serialize_tree(root):
    payload = tree_to_payload(root)
    return canonical_bytes(make_envelope(payload)) + b"\n"


def migrate_v1_to_v2(payload):
    if set(payload) != {"root", "nodes"}:
        raise ValueError("invalid version 1 payload")
    if not isinstance(payload["nodes"], list):
        raise ValueError("version 1 nodes must be a list")
    return {
        "root": payload["root"],
        "nodes": payload["nodes"],
        "count": len(payload["nodes"]),
    }


def decode_envelope(data):
    if len(data) > MAX_FILE_BYTES:
        raise ValueError("snapshot exceeds size limit")

    envelope = json.loads(
        data.decode("utf-8"),
        object_pairs_hook=reject_duplicate_keys,
    )

    if not isinstance(envelope, dict):
        raise ValueError("envelope must be an object")
    if set(envelope) != {"magic", "version", "payload", "sha256"}:
        raise ValueError("invalid envelope fields")
    if envelope["magic"] != MAGIC:
        raise ValueError("unknown snapshot format")

    version = envelope["version"]
    if not isinstance(version, int) or isinstance(version, bool):
        raise ValueError("invalid format version")
    if version not in (1, 2):
        raise ValueError(f"unsupported format version: {version}")

    body = {
        "magic": envelope["magic"],
        "version": version,
        "payload": envelope["payload"],
    }
    expected = hashlib.sha256(canonical_bytes(body)).hexdigest()
    if not isinstance(envelope["sha256"], str):
        raise ValueError("invalid checksum field")
    if (
        len(envelope["sha256"]) != 64
        or any(ch not in "0123456789abcdef" for ch in envelope["sha256"])
    ):
        raise ValueError("checksum must be 64 lowercase hexadecimal characters")
    if not hmac.compare_digest(expected, envelope["sha256"]):
        raise ValueError("snapshot checksum mismatch")

    payload = envelope["payload"]
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")

    if version == 1:
        payload = migrate_v1_to_v2(payload)

    return payload


def restore_tree(payload):
    if set(payload) != {"root", "count", "nodes"}:
        raise ValueError("invalid version 2 payload")

    records = payload["nodes"]
    count = payload["count"]
    root_id = payload["root"]

    if not isinstance(records, list) or len(records) > MAX_NODES:
        raise ValueError("invalid node list or node limit exceeded")
    if not isinstance(count, int) or isinstance(count, bool):
        raise ValueError("invalid node count")
    if count != len(records):
        raise ValueError("node count mismatch")

    if not records:
        if root_id is not None or count != 0:
            raise ValueError("invalid empty tree")
        return None

    if not isinstance(root_id, int) or isinstance(root_id, bool):
        raise ValueError("invalid root ID")

    nodes = {}
    links = {}

    # Pass 1: validate records and create detached nodes.
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("node record must be an object")
        if set(record) != {"id", "key", "left", "right"}:
            raise ValueError("invalid node record fields")

        node_id = record["id"]
        key = record["key"]
        left_id = record["left"]
        right_id = record["right"]

        if not isinstance(node_id, int) or isinstance(node_id, bool):
            raise ValueError("invalid node ID")
        if node_id in nodes:
            raise ValueError("duplicate node ID")
        if not isinstance(key, int) or isinstance(key, bool):
            raise ValueError("BST key must be an integer")

        for child_id in (left_id, right_id):
            if child_id is not None and (
                not isinstance(child_id, int) or isinstance(child_id, bool)
            ):
                raise ValueError("child reference must be an integer or null")

        nodes[node_id] = Node(key)
        links[node_id] = (left_id, right_id)

    if root_id not in nodes:
        raise ValueError("root ID does not exist")

    # Validate all references and count parents before linking.
    parent_count = {node_id: 0 for node_id in nodes}
    for left_id, right_id in links.values():
        for child_id in (left_id, right_id):
            if child_id is not None:
                if child_id not in nodes:
                    raise ValueError("dangling child reference")
                parent_count[child_id] += 1
                if parent_count[child_id] > 1:
                    raise ValueError("node has more than one parent")

    if parent_count[root_id] != 0:
        raise ValueError("root must not have a parent")
    if any(
        parents != 1
        for node_id, parents in parent_count.items()
        if node_id != root_id
    ):
        raise ValueError("every non-root node must have one parent")

    # Validate topology and BST ordering before linking.
    visited = set()
    stack = [(root_id, None, None)]
    while stack:
        node_id, lower_bound, upper_bound = stack.pop()
        if node_id in visited:
            raise ValueError("cycle or shared child detected")
        visited.add(node_id)

        key = nodes[node_id].key
        if lower_bound is not None and key <= lower_bound:
            raise ValueError("BST lower-bound invariant violated")
        if upper_bound is not None and key >= upper_bound:
            raise ValueError("BST upper-bound invariant violated")

        left_id, right_id = links[node_id]
        if left_id is not None:
            stack.append((left_id, lower_bound, key))
        if right_id is not None:
            stack.append((right_id, key, upper_bound))

    if len(visited) != len(nodes):
        raise ValueError("snapshot contains unreachable nodes")

    # Pass 2: connect nodes after all references are valid.
    for node_id, (left_id, right_id) in links.items():
        nodes[node_id].left = nodes[left_id] if left_id is not None else None
        nodes[node_id].right = nodes[right_id] if right_id is not None else None

    return nodes[root_id]


def save_snapshot(path, root):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    data = serialize_tree(root)
    if len(data) > MAX_FILE_BYTES:
        raise ValueError("snapshot exceeds size limit")

    fd, temporary_name = tempfile.mkstemp(
        prefix=target.name + ".",
        suffix=".tmp",
        dir=target.parent,
    )
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_name, target)
    except Exception:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise


def load_snapshot(path):
    target = Path(path)
    if target.stat().st_size > MAX_FILE_BYTES:
        raise ValueError("snapshot exceeds size limit")
    data = target.read_bytes()
    payload = decode_envelope(data)
    return restore_tree(payload)


# Sample BST:
#        8
#       / \
#      3   14
root = Node(8, Node(3), Node(14))
encoded = serialize_tree(root)
restored = restore_tree(decode_envelope(encoded))

assert restored.key == 8
assert restored.left.key == 3
assert restored.right.key == 14

# Simulate version 1 file and migration to schema version 2.
payload_v2 = tree_to_payload(root)
payload_v1 = {
    "root": payload_v2["root"],
    "nodes": payload_v2["nodes"],
}
legacy = canonical_bytes(make_envelope(payload_v1, version=1))
migrated = decode_envelope(legacy)
assert migrated["count"] == 3
assert restore_tree(migrated).left.key == 3
~~~

### Reading the Code by Invariants

- `tree_to_payload` assigns fresh IDs in traversal order; `id(node)` is used only transiently inside the process to distinguish objects, never written to the file.
- The example assumes input is a valid BST with unique keys. The loader checks topology and BST ordering; snapshots with cycles, shared nodes, or out-of-order keys are rejected.
- `decode_envelope` checks `magic`, `version`, and checksum before constructing the tree.
- `migrate_v1_to_v2` is an explicit migration, never guessing versions from payload shape.
- `restore_tree` creates detached nodes first, validates references and BST invariants, and only then links nodes.
- `save_snapshot` writes a temp file in the same directory and replaces the target after flush/fsync.
- The example caps byte size and node count. Real systems also need limits on string length, parsing cost, and processing time.

This is an educational example for a unique-integer-key BST. Other structures need their own validators: hash tables must persist hash seeds/policies or rehash; heaps must verify heap order; graphs need rules for parallel edges and cycles; B-trees must check per-page key counts and separator ordering.

## 12. Formats for Large External-Memory Data

JSON is readable yet usually must parse the entire document into RAM. With millions of nodes or multi-gigabyte files, this can cause high peak memory usage and slow startup times.

A page-oriented format usually splits the file into fixed-size or nearly fixed-size blocks:

~~~text
+--------------------+
| File header        |
| magic, version     |
| page size, root ID |
+--------------------+
| Page 0             |
| page ID, type      |
| count, checksum    |
| records...         |
+--------------------+
| Page 1             |
| page ID, type      |
| count, checksum    |
| records...         |
+--------------------+
| Page directory     |
| root/page offsets  |
+--------------------+
~~~

The file header describes how to read the file; page headers describe block contents; directories or indexes tell where to find pages. On recovery, the system can read the root page first and load only required pages rather than reading the entire structure.

### Physical Fields to Specify

- Byte order (endianness): little-endian or big-endian.
- Field widths: 16/32/64-bit, signed or unsigned.
- Page size and alignment.
- How null pointers or nonexistent page IDs are encoded.
- Maximum record count per page.
- Per-page or per-file checksums.
- Header version and record version.
- Page ID reallocation rules and freed-page handling.

Binary formats are faster and denser yet harder to debug, harder to evolve, and prone to offset calculation bugs. Every `offset + length` calculation must check for overflow and verify bounds within the file before reading.

## 13. Crash Recovery from Snapshot and Log

When using snapshot + WAL, the loader must not only rebuild the structure, but also determine the valid commit point.

A WAL record should include at least:

- Sequence number or transaction ID.
- Operation type.
- Record length.
- Payload.
- Checksum.
- Commit marker if required by the protocol.

During replay:

1. Start from the sequence recorded in the snapshot.
2. Read the WAL sequentially.
3. Skip records already covered by the snapshot.
4. Verify length, checksum, and sequence.
5. Apply operations under idempotent or transactional rules.
6. Stop at the last valid record; do not replay partial trailing bytes.
7. Record the last recovered sequence.

### Idempotency and Repeated Replay

If the loader might replay the same record more than once, avoid applying an operation twice. You can:

- Use sequence numbers and store `last_applied_sequence`.
- Record transaction IDs to identify already-applied operations.
- Design idempotent operations, e.g., `set(key, value)` instead of `increment(key)` when possible.
- Publish snapshots/checkpoints only after clearly establishing commit boundaries.

For multi-operation transactions, include begin/commit markers or an equivalent log mechanism so half a transaction is never recovered.

## 14. Complexity and Choosing a Format

Let n be the number of nodes in the structure, B be the snapshot byte size, P be the number of pages to read, and W be the number of WAL records to replay.

| Task | JSON snapshot in example | Page-oriented storage |
|---|---:|---:|
| Serialize whole structure | O(n) | O(pages written) |
| Parse/read file | O(B) | O(P) pages for page-based queries |
| Create nodes and link references | O(n) | O(records in loaded pages) |
| Verify IDs and BST invariants | O(n) | O(validated nodes) |
| Temporary memory during full load | O(B+n) | Can be bounded by cache/page buffers |
| Log replay | Not in pure snapshot | O(W) records after snapshot |

With JSON, decoders usually construct objects for the entire payload, then allocate application nodes and the ID map. Thus peak memory can be much larger than file size. Streaming parsers cut intermediate payload memory, yet require careful handling of record ordering and references; another option is storing nodes by ID in a page store and loading on demand.

### Choosing a Storage Format by Workload

- Small data, easy readability/debugging, infrequent changes: versioned JSON with schema suffices.
- Large data, block-based random access: page-oriented binary format.
- Continuously updated data, fast recovery: snapshot + WAL + checkpoint.
- Cross-language/cross-platform compatibility: use a format explicitly specified for byte order, numeric types, encoding, and version.
- Tamper resistance: add HMAC or digital signatures; plain checksums are not enough.

No single format is optimal for every case. Choose based on data size, access pattern, update frequency, compatibility needs, and acceptable recovery time.

## 15. Common Mistakes

1. **Writing pointer addresses into files:** addresses are invalid across runs.
2. **Omitting magic or version:** readers cannot tell which schema to parse bytes under.
3. **Relying on record order to connect nodes:** records may be emitted in different orders; use explicit IDs.
4. **Parsing JSON and blindly trusting the payload:** valid syntax does not guarantee valid topology or invariants.
5. **Not detecting duplicate IDs:** the ID map can silently overwrite an earlier node.
6. **Ignoring missing references:** the structure restores with missing branches.
7. **Not checking cycles/shared children:** a tree can accidentally become a graph.
8. **Checking BST ordering only against immediate parents:** propagate min/max bounds down the whole tree.
9. **Treating checksums like signatures:** a digest does not prove who created the file.
10. **Changing schemas without bumping versions:** readers can misinterpret fields.
11. **Migrations without clear ordering:** conversions can lose data or become non-reproducible.
12. **Overwriting the active snapshot directly:** a crash can destroy the last good copy.
13. **Treating atomic rename as absolute durability:** durability still depends on `fsync`, filesystem, and hardware.
14. **Not bounding file size or node count:** malicious or oversized inputs can exhaust memory.
15. **Replaying WAL without checking sequence/checksum:** corrupted or duplicate operations can corrupt state.
16. **Using JSON for huge datasets without considering peak memory:** use streaming or page formats instead.
17. **Not validating after migration:** a new schema payload might still violate structural invariants.
18. **Upgrading original files before verifying new versions:** a failure mid-migration can lose the original copy.

## 16. Self-Check Exercises

**Question 1.** Why should node pointer addresses never be written directly into a snapshot?

**Question 2.** What do the two passes of node recovery perform?

**Question 3.** A record has `left=99`, yet there is no node ID 99. How should the loader handle this?

**Question 4.** Why is a successful JSON parse insufficient to accept a BST?

**Question 5.** Distinguish `magic`, `version`, `payload`, and `checksum` in an envelope.

**Question 6.** Version 1 lacks a `count` field while version 2 has one. How can migration compute `count`?

**Question 7.** Why does a SHA-256 checksum fail to stop someone intentionally modifying a file?

**Question 8.** Why write the temporary file in the same directory as the destination before atomic replace?

**Question 9.** In snapshot + WAL, why must the log be durably written before acknowledging an update as committed?

**Question 10.** If a WAL is truncated mid-way through its final record, what is the safe replay rule?

**Question 11.** Why does a page-oriented format suit large external-memory data better than a single JSON document?

**Question 12.** When restoring a BST, how should ordering invariants be checked so deep violations are not missed?

### Answer Hints

1. Pointers are addresses in a process's memory space; future runs may allocate nodes at different addresses.
2. Pass 1 creates nodes and the ID-to-node map; Pass 2 validates and converts ID references into pointers.
3. Reject the snapshot because of the dangling reference; never silently drop the branch.
4. JSON only guarantees syntax. You must verify IDs, topology, reachability from root, and BST ordering.
5. `magic` identifies the format; `version` picks the schema; `payload` holds data; `checksum` detects altered bytes.
6. Compute it as the number of records in `nodes`, then produce a version 2 payload.
7. An attacker editing the file can recompute SHA-256; HMAC or digital signatures are required for source authentication.
8. Sharing the filesystem enables atomic rename/replace; the target switches only after the temp file is completely written.
9. If data is acknowledged before the log is durable, a crash can lose an update already reported as committed.
10. Replay only complete records with valid checksums and valid sequence/commit state; stop at the truncated tail.
11. You can read page by page, load only needed portions, and verify per-block checksums/offsets instead of parsing the whole file into RAM.
12. Run DFS/BFS passing lower/upper bounds down from ancestors; every node must satisfy `lower < key < upper`.

## Key Takeaways

Serialization converts logical state into bytes under a schema; deserialization validates and rebuilds the structure. Never store pointer addresses: assign IDs to nodes, store references as IDs, instantiate all nodes first, and wire references in a second pass.

Durable snapshots need an envelope with magic, version, payload, and checksum. Readers must validate syntax, schema, IDs, references, topology, invariants, and resource bounds. When schemas change, use explicit versioned migrations; never guess formats from data shape. Checksums detect byte corruption but do not authenticate sources.

To reduce snapshot loss on crashes, write a temporary file, flush/`fsync`, and atomically replace as supported by the filesystem. For continuously updated data, pair sequence-numbered snapshots with a WAL, replay complete committed records, and checkpoint periodically. JSON suits small examples; large external-memory datasets typically need page-oriented binary formats and block-based reads/writes.
