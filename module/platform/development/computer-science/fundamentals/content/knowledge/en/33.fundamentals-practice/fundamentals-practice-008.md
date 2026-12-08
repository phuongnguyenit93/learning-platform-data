# Reading, Saving, Validating, and Recovering Data When Programs Fail

## 1. Problem: Programs Run Correctly, Yet Data Can Still Be Lost

In a simple program, data typically lives in variables, lists, or dictionaries. When the program exits, the operating system reclaims process memory. To continue work on subsequent runs, we must **save state** to a more durable medium such as a file or database. This is called **persistence**.

Imagine a small application managing a study-task checklist. The learner marks lessons completed, clicks "Save", and closes the app. On reopening, they expect the list and completion states to remain intact. What happens if:

- The application is killed mid-write?
- The disk runs out of space or power fails?
- A user edits the file manually, creating malformed JSON?
- A newer version of the program cannot understand an older save format?
- Two processes update the same file concurrently?
- The primary file is corrupted and the backup is also unreadable?

To handle these cases, a program needs a **read → parse → validate → process → save → verify** pipeline along with **controlled error detection and recovery**. This practical topic belongs to the **Fundamentals Practice** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, connecting information representation, conditional logic, algorithms, data structures, operating systems, files, transactions, and complexity.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish in-RAM data from persisted data and list common failure modes.
2. Read and write structured data with selective exception handling, never equating errors with empty files.
3. Formulate **data invariants** validating syntax, types, domains, and cross-field relationships.
4. Explain temporary-file writing with atomic replacement, buffer flushing, backups, and recovery.
5. Write a small Python program capable of saving, validating, and falling back to a backup when the primary file fails.
6. Choose between files and databases, recognizing when transactions and concurrency control are needed.

## 2. Classifying Errors Before Handling Them

Not all errors should lead to the same response. If an app encounters invalid data and silently creates a blank file, original data can be overwritten, destroying any chance of recovery.

| Scenario | Example | Recommended Response |
| --- | --- | --- |
| **File not found** | App launched for the first time, never saved yet | Create default state only when confident this is a fresh initialization |
| **Permission denied** | Read-only directory; OS permission restrictions | Report error, preserve in-progress state, never claim saved |
| **I/O error** | Failing drive, disconnected storage device | Abort write and allow safe retry |
| **Undecodable bytes** | File is not valid UTF-8 as specified | Do not replace with empty content; inspect backup |
| **Syntax error** | Missing bracket in JSON | Report error location and look for a valid version |
| **Structural/semantic error** | Duplicate lesson IDs; negative values; invalid <code>next_id</code> | Reject data or hand off to a controlled repair tool |
| **Version incompatibility** | Program understands version 1 but file is version 3 | Do not force-fit to old format; run an upgrade workflow |
| **Unexpected data modification** | File bytes altered unexpectedly | Verify hash checksum if present, investigate, seek valid copy |
| **Concurrency conflict** | Two processes save based on stale reads | Use locking or transactions, check versions to prevent lost updates |

Three foundational principles:

- **Detect early:** validate data as it crosses the boundary from files or external systems into the program.
- **Fail cleanly:** report clear errors, never swallow critical exceptions, never overwrite suspect data.
- **Preserve evidence:** before recovering, keep damaged files intact when possible for diagnosis or alternative recovery.

## 3. Representing State with Data Structures and JSON

Consider a study-lesson checklist example:

~~~json
{
  "next_id": 4,
  "items": [
    {"id": 1, "title": "Review Boolean logic", "done": true},
    {"id": 2, "title": "Practice stacks", "done": false},
    {"id": 3, "title": "Explore computer networks", "done": false}
  ]
}
~~~

In Python memory, this may be a <code>dict</code> holding an integer and a <code>list</code> of <code>dict</code>s. On save, the program **serializes** to JSON and encodes text into UTF-8 bytes. On load, it performs the reverse pipeline:

~~~mermaid
flowchart LR
    A["Python objects"] --> B["JSON serialization"]
    B --> C["UTF-8 encoding"]
    C --> D["Bytes in file"]
    D --> E["UTF-8 decoding"]
    E --> F["JSON parsing"]
    F --> G["Structure / invariant validation"]
    G --> H["Data cleared for use"]
~~~

Do not confuse these distinct stages:

- **File exists:** proves only that a path or filesystem entry exists.
- **File readable:** proves only that the OS returned bytes.
- **File parseable:** proves only valid JSON syntax.
- **Data valid:** must also satisfy types, bounds, and business rules.
- **Data trustworthy:** may require checking source, permissions, integrity, or signatures.

For example, <code>{"next_id": -2, "items": []}</code> is syntactically valid JSON yet violates ID-issuance rules. JSON containing two lessons with the same <code>id</code> is likewise invalid even though it parses cleanly.

### 3.1. Defining Data Invariants

For the structure above, define these rules:

1. Root object has exactly two fields: <code>next_id</code> and <code>items</code>.
2. <code>next_id</code> is a positive integer greater than every existing <code>id</code>.
3. <code>items</code> is a list; each entry has exactly the fields <code>id</code>, <code>title</code>, and <code>done</code>.
4. <code>id</code> is a positive integer and **unique** in the list.
5. <code>title</code> is a non-empty string up to 200 characters.
6. <code>done</code> is a true Boolean value (<code>true/false</code>).

A validation algorithm returns **pass** or **fail** with a reason. Using a <code>set</code> to detect duplicate <code>id</code>s keeps average time complexity near <code>O(n)</code> in item count instead of pairwise <code>O(n²)</code> comparisons.

### 3.2. Recording a Format Version

As an app evolves, save formats may change. Rather than saving the raw object directly, wrap it in a **data envelope**:

~~~json
{
  "format_version": 1,
  "payload": {
    "next_id": 4,
    "items": [
      {"id": 1, "title": "Review Boolean logic", "done": true},
      {"id": 2, "title": "Practice stacks", "done": false},
      {"id": 3, "title": "Explore computer networks", "done": false}
    ]
  },
  "sha256": "64-hex-character SHA-256 hash computed by the program"
}
~~~

This is a **structural illustration**: the explanatory string in <code>sha256</code> is not a real hash so this snippet would fail checksum validation. Code in the next section computes valid digests.

<code>format_version</code> determines the appropriate reader rules. If an unsupported version is encountered, stop or route through a tested **migration function**. Never silently drop unfamiliar fields and assume compatibility.

## 4. Why Direct Overwriting Can Corrupt Files

Suppose a program executes:

~~~python
# Anti-pattern: opening with "w" truncates old contents immediately.
with open("lessons.json", "w", encoding="utf-8") as output:
    output.write(large_json_text)
~~~

If the process terminates unexpectedly after truncating the file but before finishing writes, only **partial JSON** remains. Subsequent runs fail to read it, while the prior copy has been destroyed.

A safer approach for **a single standalone file** is:

1. Create a temporary file **in the same directory/filesystem** as the target file.
2. Write all new bytes to the temporary file.
3. Call <code>flush()</code> and <code>os.fsync()</code> to request flushing file data down to the storage layer appropriately.
4. Use <code>os.replace()</code> to replace the target file with the temporary file.
5. Clean up the temporary file on error; if strong power-loss durability is required, also consider directory syncing or transactional storage guarantees.

~~~mermaid
flowchart TD
    A["Build new data in RAM"] --> B["Validate invariants"]
    B --> C["Create temp file in same directory"]
    C --> D["Write all bytes; flush/fsync"]
    D --> E["Replace target with os.replace"]
    E --> F["Finish save / check errors"]
~~~

This pattern is commonly called **atomic replace**. Where supported by the filesystem and when temp and target reside on the same filesystem, renaming is atomic at the filename-lookup level: readers observe either **the old version or the new version**, never a half-written file.

**Distinguish two properties:**

- **Atomicity:** readers never observe a half-completed replacement under guaranteed conditions.
- **Durability:** once the program reports success, does data survive power loss or system crashes?

<code>os.replace()</code> and <code>fsync</code> improve safety yet do not provide absolute guarantees across all operating systems, filesystems, storage hardware, or network drives. Specifically, file writes and directory entry updates may need separate sync mechanisms. When strong durability is required, verify platform guarantees or use a transactional database.

## 5. Sample Python Program: Reading, Validating, Saving, and Fallback

The code below targets a **single-process local application** using Python 3.10+ and the standard library. The primary file is <code>lessons.json</code> and the backup is <code>lessons.json.bak</code>. The code demonstrates core operations without assuming concurrent multi-writer access.

### 5.1. State Validation and Encoding

~~~python
from __future__ import annotations

import hashlib
import hmac
import json
import math
import os
import tempfile
from pathlib import Path
from typing import Any

STORE = Path("lessons.json")
FORMAT_VERSION = 1
MAX_FILE_BYTES = 2_000_000


def empty_state() -> dict[str, Any]:
    return {"next_id": 1, "items": []}


def validate_state(state: Any) -> None:
    """Raise ValueError if state violates any invariant."""
    if type(state) is not dict or set(state) != {"next_id", "items"}:
        raise ValueError("Invalid state structure")

    next_id, items = state["next_id"], state["items"]
    if type(next_id) is not int or next_id < 1:
        raise ValueError("next_id must be a positive integer")
    if type(items) is not list:
        raise ValueError("items must be a list")

    seen_ids: set[int] = set()
    for index, item in enumerate(items):
        if type(item) is not dict or set(item) != {"id", "title", "done"}:
            raise ValueError(f"Item {index}: invalid structure")
        item_id = item["id"]
        title = item["title"]
        done = item["done"]
        if type(item_id) is not int or item_id < 1:
            raise ValueError(f"Item {index}: id must be a positive integer")
        if item_id in seen_ids:
            raise ValueError(f"Duplicate ID: {item_id}")
        seen_ids.add(item_id)
        if type(title) is not str or not 1 <= len(title.strip()) <= 200:
            raise ValueError(f"Item {index}: invalid title")
        if type(done) is not bool:
            raise ValueError(f"Item {index}: done must be Boolean")

    if seen_ids and next_id <= max(seen_ids):
        raise ValueError("next_id must exceed every existing id")


def canonical_payload_bytes(payload: dict[str, Any]) -> bytes:
    # Normalize key order and separators for deterministic checksums.
    return json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def encode_store(state: dict[str, Any]) -> bytes:
    validate_state(state)
    digest = hashlib.sha256(canonical_payload_bytes(state)).hexdigest()
    envelope = {
        "format_version": FORMAT_VERSION,
        "payload": state,
        "sha256": digest,
    }
    return (
        json.dumps(envelope, ensure_ascii=False, indent=2, allow_nan=False)
        + "\n"
    ).encode("utf-8")


def decode_store(raw: bytes) -> dict[str, Any]:
    if len(raw) > MAX_FILE_BYTES:
        raise ValueError("File exceeds size limit")
    try:
        envelope = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("File is not valid UTF-8 JSON") from exc

    if type(envelope) is not dict or set(envelope) != {
        "format_version", "payload", "sha256"
    }:
        raise ValueError("Invalid data envelope format")
    if type(envelope["format_version"]) is not int:
        raise ValueError("Format version must be an integer")
    if envelope["format_version"] != FORMAT_VERSION:
        raise ValueError("Unsupported file version")

    state = envelope["payload"]
    validate_state(state)
    stored_digest = envelope["sha256"]
    if type(stored_digest) is not str:
        raise ValueError("Checksum has wrong type")

    expected_digest = hashlib.sha256(canonical_payload_bytes(state)).hexdigest()
    if not hmac.compare_digest(stored_digest, expected_digest):
        raise ValueError("Checksum mismatch")
    return state
~~~

**Design rationale:**

- Using <code>type(x) is int</code> prevents mistaking <code>True</code>/<code>False</code> for integer IDs since <code>bool</code> subclasses <code>int</code> in Python.
- Using a <code>set</code> checks duplicate IDs in roughly <code>O(n)</code> average time and <code>O(n)</code> auxiliary space.
- Capping file size before parsing limits excessive resource consumption. This alone is not a complete resource-limiting system for arbitrary inputs.
- **SHA-256** here detects data changes inconsistent with the stored checksum. Anyone able to modify both <code>payload</code> and checksum could still craft a "valid" file. Standalone SHA-256 **does not authenticate the writer**; tamper resistance requires secret-key MACs, digital signatures, or access controls.
- Data passing <code>validate_state</code> and checksum verification may still be semantically wrong, such as a user-entered title containing factual mistakes.

### 5.2. Temporary-File Writing and Replacement

~~~python
def backup_path(path: Path) -> Path:
    return path.with_name(path.name + ".bak")


def atomic_write(path: Path, content: bytes) -> None:
    """Write a temp file in the same directory, then replace target."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp_path, path)
    finally:
        # After successful replace, temp path no longer exists.
        tmp_path.unlink(missing_ok=True)


def read_verified(path: Path) -> dict[str, Any]:
    """Read and verify a file; do not alter file on read failure."""
    with path.open("rb") as stream:
        raw = stream.read(MAX_FILE_BYTES + 1)
    return decode_store(raw)


def save_state(path: Path, state: dict[str, Any]) -> None:
    """Preserve prior valid copy as backup, then write new state."""
    content = encode_store(state)  # Write nothing if new data is invalid.
    backup = backup_path(path)

    if path.exists():
        # Do not overwrite a broken primary or replace a good backup with bad data.
        read_verified(path)
        old_content = path.read_bytes()
        atomic_write(backup, old_content)
    elif backup.exists():
        # Backup exists without primary: inspect state before overwriting.
        raise RuntimeError("Primary file missing while backup exists")

    atomic_write(path, content)


def load_state(path: Path) -> tuple[dict[str, Any], str]:
    """Prefer primary; fall back to valid backup if primary fails."""
    backup = backup_path(path)

    if not path.exists() and not backup.exists():
        return empty_state(), "NEW"  # Appropriate only for genuine first run.

    errors: list[str] = []
    for candidate in (path, backup):
        try:
            return read_verified(candidate), str(candidate)
        except (OSError, ValueError) as exc:
            errors.append(f"{candidate}: {type(exc).__name__}: {exc}")

    raise RuntimeError(
        "No valid data copy found. "
        "Preserving files for investigation: " + " | ".join(errors)
    )


if __name__ == "__main__":
    state, source = load_state(STORE)
    print("Data source:", source)

    # Illustrate adding a new item and saving.
    state["items"].append({
        "id": state["next_id"],
        "title": "Review search algorithms",
        "done": False,
    })
    state["next_id"] += 1

    # If loaded from backup, perform controlled recovery before saving.
    if source not in ("NEW", str(STORE)):
        print("Loaded from backup; stopping before writing primary file.")
    else:
        save_state(STORE, state)
        print("Saved. Re-verified:", read_verified(STORE))
~~~

### 5.3. Understanding Behavior When Running the Example

**First run:** neither file exists; the program builds state in RAM, appends a new item, and writes <code>lessons.json</code>.

**Subsequent runs:** loads and verifies the saved file. Before replacing the primary file, it saves **the verified prior primary copy** to <code>lessons.json.bak</code>. Thus if the new save encounters trouble, a prior version remains for recovery.

**Primary file corrupted:** <code>load_state</code> attempts to read the backup. If the backup is valid, the program can still surface data from it; the example **deliberately refrains from saving** to avoid overwriting evidence before the user inspects it.

**Both files corrupted:** raises <code>RuntimeError</code> and leaves both files untouched. This situation must be reported clearly and may require human intervention. Never replace both files with empty state.

**Known limitations:** this snippet assumes a single writer process, has no inter-process locks, does not guarantee atomic transactions across **both** primary and backup files together, and cannot guarantee absolute power-loss durability across all filesystems. For concurrent writers, use a database or dedicated synchronization design.

### 5.4. Active Recovery from Backup

**Fallback reading** only loads backup data into memory; it does not repair the primary file. Once the backup is verified and losing edits made after the backup was created is acceptable, a dedicated recovery operation can be run:

~~~python
import shutil
import uuid


def restore_from_backup(path: Path) -> Path | None:
    """
    Restore only after operator/user confirmation.
    Returns path holding the old primary copy, if any.
    """
    backup = backup_path(path)
    read_verified(backup)  # If backup is invalid, abort before touching primary.
    recovered_content = backup.read_bytes()

    damaged_copy = None
    if path.exists():
        damaged_copy = path.with_name(
            f"{path.name}.before-restore.{uuid.uuid4().hex}"
        )
        shutil.copy2(path, damaged_copy)  # Preserve trace of file before restore.

    atomic_write(path, recovered_content)
    read_verified(path)  # Verify restored content.
    return damaged_copy


# Call only after checking recovery source and accepting the backup version:
# old_file = restore_from_backup(STORE)
~~~

Note that in real scenarios you should confirm **the backup is the desired version**, the operator has restore permissions, and any gap between backup and latest edits is acceptable. <code>shutil.copy2</code> preserves a copy of the old file, though this copy step is not an atomic transaction. The restored file is re-verified after writing.

## 6. Appropriate Exception Handling to Prevent Data Loss

Python distinguishes specific exception types:

- <code>FileNotFoundError</code>: target file path does not exist.
- <code>PermissionError</code>: OS denies access rights.
- <code>OSError</code>: other I/O or system errors.
- <code>UnicodeDecodeError</code>: bytes fail decoding under the expected encoding.
- <code>json.JSONDecodeError</code>: content is not valid JSON.
- <code>ValueError</code>: content violates program-defined business validation.

Never write:

~~~python
# Anti-pattern: corrupted data treated as never having existed.
try:
    state = read_verified(STORE)
except Exception:
    state = empty_state()
    save_state(STORE, state)
~~~

The flaw is that <code>except Exception</code> is too broad and swallows errors that risk data loss. Writing immediately after an error can overwrite the primary file or destroy a good backup.

A better design should:

1. Distinguish **fresh initialization** from **unexpected missing file** via operational context.
2. Catch only exceptions that the handler can meaningfully resolve.
3. Show users clear messages while logging appropriate technical details.
4. Never report save success when writing raises an exception.
5. Let users retry, pick a recovery copy, or export in-RAM data when appropriate.

### 6.1. Preserving the Root Cause

~~~python
try:
    state, source = load_state(STORE)
except RuntimeError as exc:
    print("Could not safely open data.")
    print("Diagnostic details:", exc)
    # Halt or enter recovery UI; avoid auto-overwriting.
~~~

In real user-facing applications, logged error details may contain sensitive paths, identifiers, or usernames; sanitize and strip unnecessary internal details before displaying publicly.

## 7. Failure Scenarios by Write Timing

Suppose the primary file currently holds version **A**, and we are saving version **B**. The table examines every point where the process might stop:

| Failure Point | What Typically Remains | Handling Strategy |
| --- | --- | --- |
| Before temp file creation | Primary A intact | Read A, fix error cause, retry |
| During temp file write | A still exists; temp file may be incomplete | Keep A, clean up temp file safely |
| After temp file written, before replace | A remains; temp file may hold B | May choose to retry replace after verifying |
| After replace succeeds | B typically visible at primary path | Read back and verify B; for power-loss guarantees check filesystem commitments |
| During backup creation/update | Backup may be old or new depending on replace timing | Trust only copies passing verification; do not auto-delete suspect files |
| Backup valid but primary corrupted | Prior version available | Present backup, explain potential lost edits, restore with confirmation |
| Both primary and backup invalid | Neither file provides a trusted source | Halt writes, look for snapshots or independent sources |

A **power outage** differs from simple process termination. Data sitting in OS or device buffers may not have reached non-volatile storage yet. Thus verifying power-loss resilience requires understanding exact filesystem and storage hardware behavior.

### 7.1. Desired Guarantees

For a small application, target:

- **Safety:** never use unvalidated data; never publish partially written content as valid.
- **Recoverability:** whenever a valid copy exists, provide a clear recovery path.
- **No silent data loss:** never discard old data without warning.
- **Idempotency where appropriate:** retrying an operation does not create unwanted duplicate effects.

For instance, a user clicks "Add lesson" and the network drops before the response arrives. If the client resends without an operation identifier, the server might insert two identical lessons. An **idempotency key** or business deduplication rule handles retries safely.

## 8. Integrity Checks: Checksums, Versions, and Backups

### 8.1. What Does a Checksum Answer?

A hash like SHA-256 maps arbitrary bytes to a fixed 256-bit digest. If bytes change, the digest almost certainly changes, exposing many forms of corruption. However, a hash stored alongside the file **does not protect against someone able to alter both data and hash**.

| Mechanism | Primary Effect | Limitation |
| --- | --- | --- |
| JSON parsing | Detects syntax errors | Does not catch semantic bugs |
| Schema/invariant checks | Prevents wrong types or business rule violations | Does not prove real-world facts are accurate |
| Checksum/hash | Detects bytes mismatching accompanying digest | Does not authenticate author if digest can also be altered |
| HMAC/digital signature | Verifies integrity tied to a key | Requires key management and protocol design |
| Backup/snapshot | Provides another copy for recovery | May be stale, corrupted, or infrequent |
| Database transactions | Groups changes atomically/consistently per DB design | Still requires durability tuning, backups, and app controls |

Never equate **checksums** with **backups**: checksums **detect**, backups **recover**. Both must be tested periodically.

### 8.2. Good Copies Must Be Sufficiently Independent

If primary and backup sit on the same drive, hardware failure can destroy both. If the backup is overwritten on every save and a save carries syntactically valid yet logically bad data, earlier good versions can be lost.

Depending on criticality, you may need:

- Multiple time-stamped backup generations rather than a single <code>.bak</code> file.
- Copies on independent disks or storage locations with restricted access rights.
- Periodic verification of checksums, integrity, and restore procedures.
- Tracking **RPO** (*Recovery Point Objective*: maximum acceptable time window of lost data) and **RTO** (*Recovery Time Objective*: how quickly service must recover).

For example, backing up once daily means a failure right before the next backup can lose nearly a day's data. Lower RPO requires higher backup frequency or transaction logging.

## 9. When Multiple Processes Write: Locks, Versioning, and Transactions

The sample code applies only when **one process** writes. If processes A and B both read version 5 and save sequentially, the earlier writer's update can vanish:

~~~mermaid
sequenceDiagram
    participant A as Process A
    participant F as File / state
    participant B as Process B
    A->>F: Read version 5
    B->>F: Read version 5
    A->>F: Write A's change (version 6)
    B->>F: Write B's change based on version 5
    Note over F: A's change may be lost
~~~

This is a **lost update**. Atomicity of each file replacement does not resolve conflicts between concurrent writers.

Two common approaches:

1. **Locking:** permit only one process inside the read–modify–write region at a time; locks require clear scope and error handling.
2. **Optimistic concurrency control (version checking):** each record carries a <code>revision</code>; writes succeed only if the current revision still matches the read revision, otherwise reload and reconcile.

The version check and write must occur **atomically**; checking first and writing separately without synchronization still leaves a race window.

### 9.1. Transactional Databases

When data spans multiple tables, multiple users, or multi-step operations that must succeed or fail together, a database is usually a better fit than standalone JSON files.

The **ACID** properties:

| Property | Practical Meaning |
| --- | --- |
| **Atomicity** | A multi-change transaction either commits completely or leaves no partial effects |
| **Consistency** | A transaction moves data between states satisfying declared constraints |
| **Isolation** | Concurrent transactions observe defined isolation guarantees |
| **Durability** | Committed transactions persist per system configuration guarantees |

For example, with Python's <code>sqlite3</code>, one transaction can insert into a tasks table and an audit log together:

~~~python
import sqlite3

connection = sqlite3.connect("learning.db")
try:
    with connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS tasks "
            "(id INTEGER PRIMARY KEY, title TEXT NOT NULL, done INTEGER NOT NULL)"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS audit "
            "(id INTEGER PRIMARY KEY, message TEXT NOT NULL)"
        )

    with connection:
        connection.execute(
            "INSERT INTO tasks (title, done) VALUES (?, ?)",
            ("Review data structures", 0),
        )
        connection.execute(
            "INSERT INTO audit (message) VALUES (?)",
            ("Added a study task",),
        )
finally:
    connection.close()
~~~

The SQL uses <code>?</code> parameter placeholders instead of concatenating user strings. With the <code>with connection</code> block, `sqlite3` commits on clean completion and rolls back on error per the connection's transaction semantics. Real systems must understand transaction modes, constraints, journaling settings, and backup requirements. Never assume switching to SQLite automatically makes data immune to all crashes.

## 10. Designing Read–Edit–Save as a State Machine

A data-management UI can model these states:

~~~mermaid
stateDiagram-v2
    [*] --> LOADING
    LOADING --> READY: Valid primary
    LOADING --> RECOVERY_AVAILABLE: Only backup valid
    LOADING --> NEW_DOCUMENT: No prior data (first run)
    LOADING --> ERROR: No valid data
    NEW_DOCUMENT --> DIRTY: User input
    READY --> DIRTY: User edit
    DIRTY --> SAVING: Save requested
    SAVING --> READY: Write and verify succeeded
    SAVING --> SAVE_FAILED: I/O or validation error
    SAVE_FAILED --> DIRTY: Fix error / retry
    RECOVERY_AVAILABLE --> READY: Confirm and restore
    RECOVERY_AVAILABLE --> ERROR: Decline / restore failed
    ERROR --> [*]
~~~

**DIRTY** means in-RAM data differs from the last persisted version. If saving fails, the app must keep warning "Unsaved changes"; never transition to **READY** merely because a save function was invoked.

If the user closes the app while DIRTY or SAVE_FAILED, the UI should warn of potential lost edits. On serious read errors, opening in **read-only** inspection mode is safer than allowing immediate overwrites.

## 11. Intentional Failure Testing

Testing only successful saves is insufficient. Deliberately construct failure cases **on test data copies**, never on important live documents.

### 11.1. Test Matrix

| Case | Data / Operation | Expected Result |
| --- | --- | --- |
| T01 | Neither primary nor backup exists on fresh launch | Creates default in-RAM state |
| T02 | Valid primary, valid checksum | Loads exact data and reports source |
| T03 | Primary truncated mid-JSON, valid backup | Detects error, loads backup, reports source |
| T04 | Parseable JSON with duplicate ID | Rejects data |
| T05 | <code>done</code> is string <code>"false"</code> | Reports type error |
| T06 | <code>next_id</code> not greater than max ID | Reports invariant violation |
| T07 | Payload edited without updating checksum | Reports checksum mismatch |
| T08 | Unsupported <code>format_version</code> | Rejects or routes to tested migration tool |
| T09 | Both primary and backup invalid | Halts, does not recreate blank file or delete originals |
| T10 | Missing write permission on directory | Does not report saved; keeps unsaved in-RAM edits |
| T11 | Interruption while writing temp file | Old primary remains readable under stated assumptions |
| T12 | Two processes read and write concurrently | Observe conflict; identify need for locks or transactions |
| T13 | Valid backup older than latest edits | Warn about potential loss of updates since backup |

### 11.2. Mutating Data to Trigger Validation Layers

After saving a valid file, make a **test copy** and sequentially introduce:

- Change <code>"done": false</code> to <code>"done": "false"</code>.
- Give two items the same <code>"id": 2</code>.
- Set <code>"next_id"</code> to 0.
- Delete the closing JSON brace.
- Modify a title without updating the checksum.

Each mutation should trigger its corresponding validation layer. Distinguish outcomes: **syntax error**, **schema/invariant error**, and **checksum error**. Avoid writing tests that only check all failures raise one generic error.

### 11.3. Responsible Power-Loss Simulation

Process interruptions can be tested by injecting breakpoints or raising exceptions **before and after temp-file writes, and before replace**. For actual power-loss testing, use isolated test environments and specialized tools; never yank power on a real workstation just to test an exercise.

Good tests also verify **postconditions**: primary remains readable, backup exists when expected, no out-of-scope files were deleted, and the UI does not display "Saved" when persistence failed.

## 12. Choosing Solutions Based on Criticality

| Context | Good Starting Solution | When to Upgrade? |
| --- | --- | --- |
| Personal Python exercise, small data | JSON + validation + atomic replace | Multiple writers, search needs, or data becomes critical |
| Desktop settings utility | Versioned config file, safe write, backup | Settings span coupled structures needing transactions |
| Multi-user learning app | Transactional DB with constraints, backups, permissions | Need scale-out, partitioning, replication, or high availability |
| Large append-only event log | Append-only log with corrupt-record recovery rules | Need indexing, querying, compaction |
| High-compliance critical data | Transactions, access control, verified backups, restore drills | Driven by RPO/RTO, legal, consistency, and operational needs |

The choice depends on **scale**, **data value**, **write frequency**, **concurrent writers**, **acceptable loss**, and **recovery requirements**. No single technique suits every application.

## 13. Practice Exercises

### Exercise 1: Finding Bugs in Code

Consider:

~~~python
def load_items():
    try:
        with open("items.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []
~~~

**Task:** Identify at least four risks in this snippet and propose a step-by-step fix. Distinguish missing file, broken JSON, invalid schema, and lack of read permission.

**Guidance:** Narrow exception branches; return initial state only when confirmed as fresh initialization; validate schema/invariants; prefer valid backup recovery and keep broken files for investigation.

### Exercise 2: Validator Complexity

Suppose there are \(n\) lessons. Method A checks duplicate IDs using nested loops comparing every pair; Method B makes a single pass adding IDs to a <code>set</code>.

**Task:** Estimate average-case time and space for both methods, explaining why Method B is preferred on large datasets.

**Hint:** Method A generally takes \(O(n^2)\) time and \(O(1)\) auxiliary space; Method B takes average \(O(n)\) time and \(O(n)\) auxiliary space, assuming average constant-time set lookups.

### Exercise 3: Designing a Recovery Plan

An application holds 20,000 records with hundreds of updates per hour. A backup runs nightly; the system must recover within two hours of an incident, and operators tolerate at most 15 minutes of data loss.

**Task:** State RPO/RTO; explain why daily backups fail a 15-minute RPO; propose combining transactions, logs, or frequent backups/snapshots with restore drills.

### Exercise 4: Path of Corrupted Data

The primary file has a bad checksum, and the backup has valid JSON containing duplicate IDs. Describe what the program should do from startup until notifying the user, specifying actions **it must never do automatically**.

**Hint:** Neither copy passes verification; preserve both files, log controlled error details, block overwrites, and hand off to external recovery or supervised repair.

### Exercise 5: Preventing Lost Updates

Two users open the lesson list at <code>revision = 7</code>. The first edits a title; the second toggles completion status; both save.

**Task:** Diagram the sequence causing a lost update and propose a version-check rule. Explain why the version check must happen **atomically with the update**.

## 14. Self-Assessment and Summary

Before considering persistence complete, ask yourself:

1. Do I distinguish "no data yet" from "corrupted data"?
2. Is all loaded data validated for syntax, types, ranges, and invariants?
3. Do writes avoid truncating the primary file before a full new copy is ready?
4. Do I keep a valid backup and know which version will be restored?
5. When a write fails, does the program retain in-RAM changes and report accurately?
6. If multiple processes write, have I guarded against lost updates?
7. Have I tested reloading saved files and rehearsed recovery on test data?

**Conclusion:** Reading and saving data is part of **algorithm and system design**, not just two function calls. You must define invariants, possible failures, recovery states, trust boundaries, and OS/filesystem commitments. Programs are far more reliable when they **detect invalid data, limit write risks, preserve valid copies, and report clearly when safety cannot be guaranteed**.

### References

- [Python – json: JSON encoder and decoder](https://docs.python.org/3/library/json.html): parsing/serializing JSON, types, and exceptions.
- [Python – os.replace](https://docs.python.org/3/library/os.html#os.replace): file path replacement operation.
- [Python – tempfile](https://docs.python.org/3/library/tempfile.html): safer temporary file creation and naming.
- [Python – os.fsync](https://docs.python.org/3/library/os.html#os.fsync): requesting file buffer synchronization.
- [Python – sqlite3](https://docs.python.org/3/library/sqlite3.html): interfacing with SQLite and transaction management.
- [SQLite – Atomic Commit in SQLite](https://www.sqlite.org/atomiccommit.html): how SQLite handles atomicity and write crashes.
