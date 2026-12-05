# Testing for Missing, Duplicate, or Modified Entries Between LDAP Pages

A directory browsing feature might fetch the first page of 50 employees and then continue to the second and third pages using LDAP Paged Results. If someone **adds, deletes, renames, or moves entries** in the meantime, will the entire traversal still return every person exactly once?

The answer is **you cannot assume that by default**. **RFC 2696** notes that a paged result sequence can experience **duplicated entries or omitted entries when the result set changes** between requests. Paging cookies let the server resume where it left off, but they **do not guarantee an immutable snapshot**. When combined with Server-Side Sorting, modifying sort attributes or using non-unique sort keys complicates things further.

This lesson belongs to the **Pagination and Sorting** chapter of **SPRING_LDAP**. We will design tests to detect **missing entries, duplicate entries, and modified entries during traversal**, implement a collector with `LdapTemplate`, hold the same connection for cookies, create controlled race conditions, distinguish pure Java unit tests from LDAP server integration tests, and select appropriate handling mechanisms based on the consistency level the application requires.

## 1. Context: A Single LDAP Scan Spans Multiple Requests

Suppose an LDAP server has this directory tree:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   ├── uid=binh
│   ├── uid=chi
│   ├── uid=dung
│   ├── uid=ha
│   ├── uid=lan
│   └── ... thousands of entries
├── ou=groups
└── ou=services
~~~

Each employee has `objectClass=inetOrgPerson`, `uid`, `cn`, and an application-controlled internal identifier such as `employeeNumber`.

The application wants to list all employees under `ou=people,dc=example,dc=org`. With 6 entries and a page size of 3, an ideal run when data **does not change** looks like:

~~~text
Stable dataset, sorted by a verified key:
[An, Binh, Chi, Dung, Ha, Lan]

Page 1: [An, Binh, Chi]       cookie C1
Page 2: [Dung, Ha, Lan]       empty cookie
Combined result: 6 entries, no duplicates, none missing
~~~

For a scan to be technically sound, "the API returned a list" is not enough:

| Component | What to Verify |
| --- | --- |
| Search base | Correct `ou=people` branch relative to `ContextSource.base` |
| Search scope | `SUBTREE_SCOPE` or `ONELEVEL_SCOPE` as required |
| Filter | Selects the right set, e.g., `(objectClass=inetOrgPerson)` |
| Projection | Requested **ID for duplicate detection** and needed attributes |
| Sort | Server supports sort control, appropriate rule, and key |
| Cookie | Uses exact latest cookie for the same request chain |
| Connection | Paging chain uses the same underlying connection as required by client/server |
| Data | Whether the entry set changed during traversal |
| Test assertions | Check duplicate IDs, missing IDs, mutated values, and control errors |

A page returning a full 3 entries **does not** prove the overall scan has no duplicates or omissions.

## 2. What Does RFC 2696 LDAP Paging Guarantee?

**Simple Paged Results Control**, OID `1.2.840.113556.1.4.319`, allows a client to ask the server to return search results in smaller chunks.

~~~mermaid
sequenceDiagram
    participant App as Spring LDAP service
    participant LDAP as LDAP server
    App->>LDAP: Search + PagedResults(pageSize=3, cookie="")
    LDAP-->>App: An, Binh, Chi + cookie C1
    App->>LDAP: Same search + cookie C1
    LDAP-->>App: Dung, Ha, Lan + empty cookie
    App->>App: End of pages; audit IDs and aggregate
~~~

Core RFC 2696 rules:

1. The first request uses an **empty cookie** and the chosen page size.
2. The server returns a page plus an opaque cookie while more results remain; an **empty cookie** when none remain.
3. Subsequent requests must keep search parameters identical to the first request, except message ID, cookie, and page size if changes are permitted.
4. The client must send the **cookie from the latest response**, never reusing stale cookies arbitrarily.
5. Once the sequence ends, the cookie has no further validity; it cannot be reused to "go back to the previous page".
6. The total size returned by the server may be only an **estimate** or `0` if unknown.
7. **When the result set changes after the sequence starts**, the client may receive **an entry multiple times or miss entries**.

That last rule is crucial: it is behavior acknowledged by the protocol, **not evidence that Spring LDAP implemented paging incorrectly**.

### "Paging" Does Not Mean "Snapshot"

| Mechanism | Provides | Does Not Provide by Default |
| --- | --- | --- |
| RFC 2696 paging | Incremental delivery, continuation cookie | Immutable transactional snapshot, random access |
| Server-Side Sort (RFC 2891) | Server sorts results by requested keys | Stable order when entries mutate or keys tie |
| VLV | Positional window over a sorted list if supported by server | Immutability, RFC 2696 sequential paging |
| `LdapTemplate.search(...)` | Calls LDAP and maps results | Directory-wide locking across requests |
| Deduplication by ID | Avoids processing the same ID twice at the app layer | Recovering entries that **were skipped** |

**Never infer from a valid server cookie that the server locked the dataset.** Some servers may offer special state-retention mechanisms, but rely on them only if confirmed by vendor documentation and verified by tests.

## 3. Three Distinct Issues to Separate When Writing Tests

| Issue | Symptom | Data to Observe |
| --- | --- | --- |
| **Duplicate entry across pages** | Same entry appears on both page 1 and page 2 | Stable ID and the list of page numbers where that ID appeared |
| **Missing entry** | Entry belongs to expected set but never appears on any page | **Expected ID set** from an independent fixture/snapshot |
| **Modified entry** | Same ID, but `cn`, `uid`, OU, or status changed | Immutable ID, before/after values, mutation timestamp |

### Choosing the Right Identity Key

In LDAP, **a DN is not necessarily immutable**: a rename/move changes the DN. A `uid` can also be renamed or may not be unique across the entire DIT if the application does not enforce uniqueness.

Therefore:

- For tests **without rename/move**, DN can serve as a temporary key to detect duplicates.
- For tests **with rename/move**, use a more stable ID: `entryUUID` (if supported/readable), `objectGUID` on applicable systems, or an **immutable business ID** provisioned with enforced uniqueness.
- `objectGUID` values may be binary; never cast them directly with `(String) attrs.get("objectGUID").get()`.
- In these examples, `employeeNumber` is treated as a stable ID **only** when the fixture or system enforces uniqueness/immutability; an attribute name alone provides no guarantee.

If a test uses `uid` as the ID and renames `uid` between pages, it may report "old entry lost, new entry appeared" even though it is still **one LDAP object**. That is a flawed identity check, not proof that the server duplicated an entry.

## 4. How Duplicates or Omissions Happen When Data Mutates

The examples below use a **positional slicing model** to explain the risk—not a claim that every server implements RFC 2696 using this exact offset algorithm. Servers maintain their own cursors/state, and exact behavior under mutations requires integration testing.

### Scenario A — Adding an Entry Before the Page Boundary

Initially, the sorted list is:

~~~text
[An, Chi, Dung, Ha, Lan, Minh]
Page 1 (3): [An, Chi, Dung]
~~~

Between page fetches, `Binh` is inserted:

~~~text
Current set: [An, Binh, Chi, Dung, Ha, Lan, Minh]
If the server resumes by position in the updated set:
Page 2: [Dung, Ha, Lan]
         ^^^^
Dung already appeared on page 1 → DUPLICATE
~~~

Actual results depend on server/cursor mechanics; this example shows **why dynamic sort order cannot be treated as an immutable snapshot**.

### Scenario B — Deleting an Entry Before the Boundary

Initially:

~~~text
[An, Binh, Chi, Dung, Ha, Lan]
Page 1 (3): [An, Binh, Chi]
~~~

Another actor deletes `Binh` before page 2 is fetched:

~~~text
Current set: [An, Chi, Dung, Ha, Lan]
If resuming from position 4 of the new list:
Page 2: [Ha, Lan]
         ^^^
Dung can be SKIPPED
~~~

If the test uses the **initial expected set**, `Binh` was still seen on page 1 even though it was deleted afterward. Document explicitly "expected as of which point in time"; otherwise a test could contradictorily report both missing deleted entries and unexpected seen entries.

### Scenario C — Changing the Sort Attribute

Initially:

~~~text
Sorted by cn:
[An, Binh, Chi, Dung, Ha, Lan]
Page 1: [An, Binh, Chi]
~~~

Between pages, `Lan`'s `cn` is updated to `Bao`. That entry moves **ahead of** the first page boundary; if the server resumes based on the updated list, the entry may **never appear on the remaining pages**.

Conversely, changing an already-seen entry's `cn` from `An` to `Zan` can cause it to appear a second time on a later page.

**Therefore:** tests that mutate sort keys must record an **immutable ID** alongside both before and after `cn` values.

### Scenario D — Moving or Renaming an Entry

An entry moves:

~~~text
Old DN: uid=chi,ou=people,dc=example,dc=org
New DN: uid=chi,ou=contractors,dc=example,dc=org
~~~

If the search base is `ou=people`, this entry leaves the **filter/scope result set**. If the search base is `dc=example,dc=org` with `SUBTREE_SCOPE`, the entry may stay in the set while its DN changes.

Never compare DNs alone to claim two entries are different people. Also, do not assume keeping the old RDN attribute value during a rename keeps the old DN addressable.

## 5. Sorting: Lacking a Stable Key Causes Drift Even Without Writes

In a people-directory application, sorting by `cn` often fails to produce a unique order:

~~~ldif
dn: uid=an1,ou=people,dc=example,dc=org
cn: Nguyen Van An
uid: an1

dn: uid=an2,ou=people,dc=example,dc=org
cn: Nguyen Van An
uid: an2
~~~

Both entries share the **same sort key**. If the server does not enforce a deterministic tie-breaker, their relative positions are not guaranteed across searches. Tests should therefore cover:

- Multiple entries with the **same `cn`**.
- Mixed case or Unicode names under the server's actual matching rule.
- Entries missing the sort attribute (if schema/ACLs permit).
- Multi-valued sort attributes, if supported by the server and rules are non-obvious.
- Cases where the server rejects the sort request or omits a valid sort response.

### Server-Side Sorting Is Not `Collections.sort(...)`

LDAP Server-Side Sort uses request OID `1.2.840.113556.1.4.473` and response OID `1.2.840.113556.1.4.474`, defined in **RFC 2891**.

If code fetches each page and sorts in Java, it **does not sort the whole result set prior to pagination**. Consequently, an entry on a later page can have a smaller sort key than one on an earlier page.

~~~text
Wrong: fetch P1 then sort P1; fetch P2 then sort P2
Goal:  LDAP server sorts the full set, then slices pages
~~~

Yet the Sort control **does not freeze the entire directory** either. Even when the server confirms sorting succeeded, a mutating result set can still keep subsequent pages from reflecting the same point in time.

If the API/server supports multiple sort keys, include a stable, policy-unique secondary key. If the processor only supports a single key, document that limitation rather than assuming sorting by `cn` guarantees a deterministic total order.

## 6. Cookies and Connections: Conditions to Test Explicitly

RFC 2696 requires clients to treat cookies as **opaque**. They may encode server-managed state; clients must never parse, modify, guess their layout, or reuse cookies from stale responses.

In Spring LDAP, modern `PagedResultsDirContextProcessor`/paging docs emphasize a critical runtime condition: **requests belonging to the same paging sequence must share the same underlying LDAP connection**. `LdapTemplate` normally closes the context after every search call; if an application inadvertently switches connections, cookie continuation can fail.

Spring LDAP provides **`SingleContextSource.doWithSingleContext(...)`** as well as `TransactionAwareContextSourceProxy`/`ContextSourceTransactionManager` to preserve context within an appropriate scope.

| Mistake | Consequence |
| --- | --- |
| Creating a different context/connection per page | Cookie may become invalid |
| Using page 1's cookie to jump back to page 3 | Paging sequence is not guaranteed |
| Changing filter/sort/base between pages | Query chain is no longer compatible |
| Switching bind identity mid-traversal | Permissions and result set may differ |
| Reusing an old cookie after pages are exhausted | Invalid for continuation |
| Sharing a cookie across different requests | Cross-session/data leakage risk |
| Pool routes next request to a different backend | May fail to continue with the old cookie |

**Never use a paging cookie as an HTTP access token.** If a web UI needs pagination across HTTP requests, explicitly design server-side session state bound to user, query, permissions, and connection lifecycle. Do not assume storing a cookie lets you reproduce the same snapshot indefinitely.

### Root DSE and Capabilities

You can inspect `supportedControl` on the Root DSE at the **server's empty DN**:

~~~bash
ldapsearch -x -H "ldaps://ldap.example.org:636" \
  -s base -b "" supportedControl
~~~

OIDs to check:

| Mechanism | OID |
| --- | --- |
| Simple Paged Results | `1.2.840.113556.1.4.319` |
| Server-Side Sort request | `1.2.840.113556.1.4.473` |
| Virtual List View request (for comparison) | `2.16.840.1.113730.3.4.9` |

The Root DSE is not the `dc=example,dc=org` entry. Seeing an advertised OID indicates capability, **not proof** that a specific query will succeed across all sort keys, indexes, ACLs, and server limits.

## 7. Spring LDAP: Scanning Pages on the Same Connection

The example below uses **`PagedResultsControlExchangeDirContextProcessor`** from newer Spring LDAP versions (introduced in 4.1) to demonstrate sharing the same connection. Projects on Spring LDAP 3.x/4.0 can use **`PagedResultsDirContextProcessor`** with `hasMore()` and `getCookie()`; note the older class is deprecated in newer APIs.

The lab fixture designates `employeeNumber` as the **unique/immutable ID**; the example reads only authorized attributes.

~~~java
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

import javax.naming.directory.SearchControls;

import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.support.LdapOperationsCallback;
import org.springframework.ldap.core.support.SingleContextSource;

record EmployeeRow(String id, String dn, String commonName) {}

record ScanSummary(
        int pages,
        int received,
        Set<String> uniqueIds,
        List<String> duplicateIds) {}

public class PagingAuditService {

    private final ContextSource contextSource;

    public PagingAuditService(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public ScanSummary scanLabPeople() {
        final int pageSize = 25;
        final int maxPages = 200;  // Guardrail for test environment.
        final int maxRows = 5000;

        return SingleContextSource.doWithSingleContext(
                contextSource,
                (LdapOperationsCallback<ScanSummary>) operations -> {

            SearchControls controls = new SearchControls();
            controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
            controls.setReturningAttributes(
                    new String[]{"employeeNumber", "cn"});
            controls.setTimeLimit(3000);

            PagedResultsControlExchangeDirContextProcessor paging =
                    new PagedResultsControlExchangeDirContextProcessor(
                            pageSize);

            Set<String> seen = new LinkedHashSet<>();
            List<String> duplicates = new ArrayList<>();
            int received = 0;
            int pages = 0;

            do {
                if (pages >= maxPages) {
                    throw new IllegalStateException("Too many pages");
                }

                List<EmployeeRow> page = operations.search(
                        "ou=people",
                        "(objectClass=inetOrgPerson)",
                        controls,
                        (ContextMapper<EmployeeRow>) context -> {
                            DirContextOperations entry =
                                    (DirContextOperations) context;
                            return new EmployeeRow(
                                    entry.getStringAttribute("employeeNumber"),
                                    entry.getDn().toString(),
                                    entry.getStringAttribute("cn"));
                        },
                        paging);

                pages++;
                received += page.size();

                if (received > maxRows) {
                    throw new IllegalStateException("Too many rows");
                }

                for (EmployeeRow row : page) {
                    if (row.id() == null || row.id().isBlank()) {
                        throw new IllegalStateException(
                                "Missing stable identity in LDAP result");
                    }
                    if (!seen.add(row.id())) {
                        duplicates.add(row.id());
                    }
                }
            } while (paging.hasMore());

            return new ScanSummary(
                    pages,
                    received,
                    Set.copyOf(seen),
                    List.copyOf(duplicates));
        });
    }
}
~~~

### Why Does This Code Use `SingleContextSource`?

The entire `do/while` loop runs inside one callback on **the same underlying connection**; Spring LDAP closes the wrapped context when the callback finishes. Instantiating one paging processor per scan and reusing it across pages preserves the latest server-issued cookie.

**Never turn a mutable processor or context into a singleton shared across threads.** Each scan needs isolated state and bounded connection hold time.

### What Does the Code Above Verify — and What Does It Not?

It verifies **the IDs read from pages**, page count, row count, and any ID seen more than once. It does **not** prove by itself that no entries are missing: detecting omissions requires knowing the **expected ID set**, which cannot be inferred solely from the returned pages.

Furthermore, the example attaches no Sort control, so it cannot claim pages are **sorted by `cn`**. When sorting is required, add a **Server-Side Sort request** using your Spring LDAP version's API and verify sort confirmation; never treat `seen` as a sort check.

**Version note:** `PagedResultsControlExchangeDirContextProcessor` was introduced in Spring LDAP 4.1. In Spring LDAP 3.x/4.0, use `PagedResultsDirContextProcessor` or the equivalent API; check your project dependencies rather than copying imports into a version lacking that class.

## 8. Testing for No Duplicates Is Necessary but Insufficient

Suppose a scan yields:

~~~text
Page 1: [A, B, C]
Page 2: [E, F]
Seen IDs = {A, B, C, E, F}
Duplicates = {}
~~~

If a test checks only `duplicates.isEmpty()`, it **PASSES**. Yet if the set ought to be `{A, B, C, D, E, F}`, entry **D was skipped**.

To detect both **missing** and **unexpected** entries, compare two sets:

~~~text
expected = ID set from an independent fixture/snapshot
actual   = ID set observed across all pages

missing    = expected - actual
unexpected = actual - expected
duplicates = IDs observed > 1 time
~~~

| Outcome | Interpretation |
| --- | --- |
| `missing = {}`, `unexpected = {}`, `duplicates = {}` | Exact match against the given expected set |
| `duplicates != {}` | At least one ID was returned multiple times |
| `missing != {}` | An expected ID was never seen |
| `unexpected != {}` | An ID outside the expected set appeared, e.g., from concurrent inserts or dirty fixture |
| `received != unique.size()` | Duplicate IDs occurred or stable-ID assumption was violated |
| Unreadable immutable ID | Cannot reliably track identity across renames |

In a **static** test, `expected` comes from the fixture loaded by the test before starting the scan. In a **mutating** test, record explicit T0/T1 snapshots or an event log; otherwise `expected` does not represent a well-defined state of the data.

### Why Is Comparing Totals Not Enough?

~~~text
expected.size() = 6
received = 6

Page 1: [A, B, C]
Page 2: [C, E, F]

6 results received, yet C is duplicated and D is missing.
~~~

Checking `6 == 6` gives a false **PASS**. You must compare **ID sets** and count **per-ID occurrences**.

## 9. Defining Consistency Targets by Application Type

| Application | Appropriate Goal | Strategy |
| --- | --- | --- |
| Directory "Next" UI | Near-current data; minor drift acceptable | Paging + verified sorting, deduplicate if needed |
| Admin page with positional jumping | Sorted window with valid metadata | VLV + Server-Side Sort if supported by server |
| Syncing employees to external systems | Do not miss critical changes | Combine paging with server-appropriate change tracking/changelog |
| Audit data export | Point-in-time deterministic dataset | Server/infrastructure-supported snapshot/export or dedicated consistency mechanism |
| Per-entry batch update | Never process the same ID twice unintentionally | Deduplication, idempotency, checkpoints, and version checks |
| Lookup one person by UID | No full directory scan needed | Narrow equality filter with appropriate search base |

**Do not inflate a standard UI requirement into a transactional snapshot if the infrastructure does not support it.** Conversely, for sync problems requiring every change, Java-side deduplication alone is **not enough**.

## 10. A Comparator You Can Unit-Test Independently of LDAP

Before inducing failures on a real server, write an evaluator taking only **the list of page ID lists** and **the expected ID set**. Because it has no LDAP dependency, it easily reproduces duplicates, omissions, and unexpected IDs.

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

record PageAudit(
        int received,
        Set<String> actual,
        Set<String> missing,
        Set<String> unexpected,
        List<String> duplicateIds) {

    boolean isExactMatch() {
        return missing.isEmpty()
                && unexpected.isEmpty()
                && duplicateIds.isEmpty();
    }
}

public final class PageAuditCalculator {

    private PageAuditCalculator() {}

    public static PageAudit compare(
            Set<String> expected,
            List<List<String>> pages) {

        Set<String> seen = new LinkedHashSet<>();
        List<String> duplicates = new ArrayList<>();
        int received = 0;

        for (List<String> page : pages) {
            for (String id : page) {
                if (id == null || id.isBlank()) {
                    throw new IllegalArgumentException("Invalid row ID");
                }
                received++;
                if (!seen.add(id)) {
                    duplicates.add(id);
                }
            }
        }

        Set<String> missing = new HashSet<>(expected);
        missing.removeAll(seen);

        Set<String> unexpected = new HashSet<>(seen);
        unexpected.removeAll(expected);

        return new PageAudit(
                received,
                Set.copyOf(seen),
                Set.copyOf(missing),
                Set.copyOf(unexpected),
                List.copyOf(duplicates));
    }
}
~~~

Here, `duplicateIds` may list an ID multiple times if it appeared three or more times. If reporting needs each duplicated ID listed once, convert the list to a separate set in the presentation layer. Never use deduplication to **silently** turn an incomplete scan into a PASS.

### JUnit 5: Stable Scan

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;

class PageAuditCalculatorTest {

    private static final Set<String> EXPECTED =
            Set.of("A", "B", "C", "D", "E", "F");

    @Test
    void stablePagesContainEveryIdExactlyOnce() {
        PageAudit result = PageAuditCalculator.compare(
                EXPECTED,
                List.of(
                        List.of("A", "B", "C"),
                        List.of("D", "E", "F")));

        assertTrue(result.isExactMatch());
        assertEquals(6, result.received());
        assertEquals(Set.of(), result.missing());
        assertEquals(List.of(), result.duplicateIds());
    }

    @Test
    void duplicateCanHideMissingWhenCountsLookCorrect() {
        PageAudit result = PageAuditCalculator.compare(
                EXPECTED,
                List.of(
                        List.of("A", "B", "C"),
                        List.of("C", "E", "F")));

        assertEquals(6, result.received()); // Count still matches!
        assertEquals(Set.of("D"), result.missing());
        assertEquals(List.of("C"), result.duplicateIds());
        assertFalse(result.isExactMatch());
    }

    @Test
    void detectsUnexpectedInsertion() {
        PageAudit result = PageAuditCalculator.compare(
                EXPECTED,
                List.of(
                        List.of("A", "B", "C"),
                        List.of("D", "E", "F", "G")));

        assertEquals(Set.of("G"), result.unexpected());
        assertFalse(result.isExactMatch());
    }

    @Test
    void missingEntryWithoutDuplicatesStillFails() {
        PageAudit result = PageAuditCalculator.compare(
                EXPECTED,
                List.of(
                        List.of("A", "B", "C"),
                        List.of("E", "F")));

        assertEquals(Set.of("D"), result.missing());
        assertTrue(result.duplicateIds().isEmpty());
    }
}
~~~

These tests are **always deterministic** because the pages are synthetic data. They prove the **detector** works, not that a real LDAP server will exhibit the exact same missing/duplicate pattern after a given mutation.

## 11. Testing Page Sequences with Mutations Injected Between Fetches

Another unit test simulates a page source by injecting a "mutation" **after fetching page 1 and before fetching page 2**. The goal is to verify how application logic reacts when underlying data shifts.

~~~java
import java.util.List;
import java.util.Set;

public final class ScriptedPagingScenario {

    public static PageAudit simulateDuplicateAtBoundary() {
        Set<String> expectedAtStart =
                Set.of("An", "Chi", "Dung", "Ha", "Lan", "Minh");

        // First page before Binh was inserted into the sorted set.
        List<String> first = List.of("An", "Chi", "Dung");

        // Simulating an algorithm continuing by position in the new set:
        // [An, Binh, Chi, Dung, Ha, Lan, Minh]
        List<String> second = List.of("Dung", "Ha", "Lan");
        List<String> third = List.of("Minh");

        return PageAuditCalculator.compare(
                expectedAtStart,
                List.of(first, second, third));
    }
}
~~~

Expected audit output:

- `duplicateIds` contains `Dung`.
- `unexpected` is empty because we compared only against T0 IDs and did not include `Binh` in the simulated pages.
- If compared against T1, `Binh` would be reported missing. This demonstrates why you must pick the **expected snapshot time** before declaring omissions.

### T0/T1 Timestamps Must Be Explicit

A mutating-data test scenario needs at least two known states:

~~~text
T0: Fixture before the scan begins
T1: After the writer performs the mutation
T2: After all pages have been returned
~~~

When `expectedAtT0` differs from `expectedAtT1`, the two comparisons answer different questions:

| Compared Against | Question Answered |
| --- | --- |
| `expectedAtT0` | Did the scan capture all entries existing when it began? |
| `expectedAtT1` | Did the scan capture all entries present at the update point? |
| Server-guaranteed snapshot | Did the scan read a single consistent version? |
| No independent snapshot/fixture | **Cannot determine exactly which IDs were missed** from received data alone |

Because LDAP typically lacks a default multi-page snapshot transaction, "exact state at T0" is a **business goal requiring extra mechanisms**, not a promise of Simple Paged Results.

## 12. Integration Test Scenario on a Real LDAP Server

Use a lab LDAP server where you are permitted to create, modify, rename, and delete **test entries only**. Never run against a production directory.

### Preparing a Fixture with Stable IDs

For example, create a dedicated OU `ou=paging-lab,dc=lab,dc=example,dc=org` with at least 12 entries carrying immutable IDs:

~~~ldif
dn: uid=lab-001,ou=paging-lab,dc=lab,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lab-001
cn: Employee 001
sn: Employee
employeeNumber: TEST-001
~~~

Create similar entries for `employeeNumber: TEST-002` through `TEST-012` using dummy data only. IDs must be unique per fixture convention. With `pageSize=3` and no mutations, a scan returns four pages.

Set `ContextSource.base=dc=lab,dc=example,dc=org` and relative search base `ou=paging-lab` with `SUBTREE_SCOPE`. Ensure the server grants read access to `employeeNumber`, `cn`, and your desired sort attribute.

### Synchronized Integration Test Sequence

~~~mermaid
sequenceDiagram
    participant Test as Test runner
    participant Reader as Reader (connection A)
    participant Writer as Writer (connection B)
    participant LDAP as LDAP server
    Test->>Reader: Start scan with pageSize=3
    Reader->>LDAP: Search page 1 + empty cookie
    LDAP-->>Reader: Page 1 IDs + cookie C1
    Reader-->>Test: Page 1 done, pause
    Test->>Writer: Add/delete/edit cn/rename an entry in lab OU
    Writer->>LDAP: Modify/Add/Delete/ModifyDN
    LDAP-->>Writer: Success or expected error
    Writer-->>Test: Mutation complete
    Test->>Reader: Continue with same search and cookie C1
    Reader->>LDAP: Search page 2
    LDAP-->>Reader: Page 2 + new cookie
    Reader-->>Test: Remaining pages and report IDs
    Test->>Test: Compare T0/T1, duplicates, missing, values
~~~

**Key connection rule:** the reader must keep the same LDAP connection across the paging sequence, while the writer must use **a separate connection** to introduce concurrent mutations. Never share a mutable `DirContext` across two threads without a verified thread-safety contract.

For deterministic tests, use an explicit synchronization signal like `CountDownLatch` or an "after first page" callback rather than `Thread.sleep(1000)` to guess when page 1 finished. Only let the reader fetch page 2 after the writer receives success.

### Do Not Hardcode One Server's Missing/Duplicate Behavior

LDAP servers use different cursors, paging state, sort indexes, or snapshot designs. Given a specific mutation, a server may:

- Return duplicate or skipped entries.
- Return the complete old list despite recent mutations.
- Return a cookie/constraint error or refuse continuation.
- Exhibit vendor-documented custom behavior.

**Integration tests should record what was observed**, verifying the API never mishandles errors or reports false success. Never assert "inserting Binh must always duplicate Dung" across every server; that describes one conceptual model, not a protocol mandate.

## 13. Test Matrix to Execute

| Test | Mid-Page Intervention | Key Observation | Verification |
| --- | --- | --- | --- |
| **S0 — Unchanged** | No writes | Completeness and uniqueness | `missing=unexpected=duplicates=∅` |
| **S1 — Insert before boundary** | Add entry with smaller sort key | Duplicates, skips, count shifts | Compare T0/T1 sets and IDs |
| **S2 — Insert after boundary** | Add entry with larger sort key | Whether new entry appears | Document expected timestamp |
| **S3 — Delete already-read entry** | Delete after page 1 | Duplicates/skips if cursor shifts | Compare T0/T1 sets |
| **S4 — Delete unread entry** | Delete before its page arrives | Whether entry still appears | Do not treat missing deleted entry as an automatic bug |
| **S5 — Update `cn` toward front** | Modify sort key before boundary | Entry dropped from later pages | Stable ID, before/after CN |
| **S6 — Update `cn` toward end** | Modify sort key of already-read entry | Same ID may repeat | Dedupe and audit |
| **S7 — Rename/move within scope** | DN changes while staying in set | Dedupe by DN fails | Immutable ID and before/after DN |
| **S8 — Move out of scope** | Entry leaves search base | Expected set changes | Clear T0/T1 comparison |
| **S9 — Equal sort keys** | Multiple entries share `cn` | Order across pages | Sort response and tie-breaker key if any |
| **S10 — Filter membership changes** | Change attribute determining filter match | Entry enters/leaves set | Record filter and state |
| **S11 — Wrong cookie** | Supply another query's or expired cookie | Error and recovery | Never continue silently |
| **S12 — Connection switches** | Open new context between pages | Cookie may invalidate | Check connection management |
| **S13 — ACL changes** | Read access to entry/attribute changes | IDs missing due to ACL | Classify access/missing data errors |
| **S14 — Backend changes** | Next request hits different replica | Different state/capabilities | Log endpoint; never reuse cookies blindly |
| **S15 — Missing paging control** | Server does not advertise RFC 2696 | Client handles unsupported state | Never load entire DIT into RAM |

For **S0**, the fixture must be frozen: no sync jobs or other writers touching the lab OU. Without a controlled environment, `S0` cannot serve as evidence of stability.

### Dedicated Sorting Tests

A sorting test should check all of the following:

1. The server advertises and **successfully executes** the Sort control (not merely accepting the request).
2. Value ordering follows the attribute's actual matching/ordering rule.
3. Ordering holds across **page boundaries**, not just within individual pages.
4. Behavior when sort keys tie, are missing, or mutate.
5. Results after adding indexes or changing server schema/config.

Never compare results directly against Java `String.compareTo` and claim the server sorted incorrectly if the server uses a different matching rule or collation—especially for Vietnamese and Unicode text.

## 14. Combining Server-Side Sort with Paging in Spring LDAP

In Spring LDAP 3.x/4.0, you can combine `SortControlDirContextProcessor` with `PagedResultsDirContextProcessor` via `AggregateDirContextProcessor`:

~~~java
import org.springframework.ldap.control.PagedResultsDirContextProcessor;
import org.springframework.ldap.control.SortControlDirContextProcessor;
import org.springframework.ldap.core.support.AggregateDirContextProcessor;

// One processor bundle per scan sequence.
PagedResultsDirContextProcessor paging =
        new PagedResultsDirContextProcessor(25);

SortControlDirContextProcessor sort =
        new SortControlDirContextProcessor("cn");

AggregateDirContextProcessor processors =
        new AggregateDirContextProcessor();

processors.addDirContextProcessor(sort);
processors.addDirContextProcessor(paging);

// Pass 'processors' to the search overload accepting DirContextProcessor:
// operations.search(base, filter, controls, mapper, processors);
// Loop pages on the same connection and rely on paging.hasMore().
// Check sort.isSorted() / sort.getResultCode() after search.
~~~

This snippet illustrates only **combining controls**, not a standalone Java method. You still need `SearchControls`, a mapper, `SingleContextSource`, and full paging lifecycle management as shown earlier.

In newer Spring LDAP APIs, `PagedResultsDirContextProcessor` and `SortControlDirContextProcessor` may be deprecated in favor of **`ControlExchangeDirContextProcessor`** and their corresponding exchange classes. Check your **project's version** before choosing an API. Regardless of version, what matters is that both paging and sorting are **accepted by the server** on the same search, and the sort response is explicitly verified.

### Common Pitfalls in Sorting Code

- A sort control **did not necessarily succeed** just because the search returned a list.
- Some servers refuse sorting on attributes lacking an appropriate ordering rule.
- User-selected sort keys must come from an **allowlist**; never let HTTP requests supply arbitrary attribute names.
- You cannot fix "unstable sorting" by sorting each page in Java.
- Multi-key sorting may require specific APIs; a single-`String` constructor does not automatically parse multiple keys.
- If changing the sort key between pages, start **a new paging sequence** rather than continuing with the old cookie.

## 15. Distinguishing Anomaly Detection from Anomaly Remediation

Detecting duplicates does not make results complete. Separate three strategies:

### A. Deduplication for UI or Idempotent Jobs

When the same ID appears twice, the application may display it once or skip the second occurrence—while still recording the duplicate in audit logs.

~~~java
Set<String> processedIds = new java.util.HashSet<>();

for (EmployeeRow row : page) {
    if (!processedIds.add(row.id())) {
        // Duplicate ID: record it and skip reprocessing.
        continue;
    }
    // Idempotent, permission-checked processing.
}
~~~

This prevents processing the same ID twice **within one running process**, yet:

- It does not recover IDs the server never returned.
- `processedIds` can grow very large on big datasets; consider checkpoint/dedup storage.
- If the process crashes without durable checkpoints, jobs may still reprocess entries on restart.
- Records with the same ID but a newer version may need update handling rather than blind skipping.

### B. Post-Scan Reconciliation

For critical data, after a scan you can:

1. Compare observed IDs against an authoritative source or supported snapshot.
2. Without snapshots, use a server/business-appropriate change-tracking mechanism (LDAP changelog/DirSync/syncrepl) to capture changes since the scan started.
3. Apply events and reconcile IDs/versions idempotently.
4. Advance checkpoints only after data is processed and durably persisted.
5. When completeness cannot be verified, **report an uncertain status** rather than claiming a complete sync.

A second search pass can also suffer concurrent writes; **scanning twice does not create an atomic snapshot**. Reconciliation is an engineered process grounded in change evidence and source consistency.

### C. Choosing Another Mechanism When Snapshots Are Required

For "exact as of time T" exports, use snapshot/export capabilities guaranteed by the directory or infrastructure. For continuous sync, consider true server-side change tracking. Never promise transactionally consistent results using RFC 2696 + SSS alone.

## 16. Handling Errors and Uncertain Result States

| Symptom | Possible Cause | Appropriate Response |
| --- | --- | --- |
| No cookie remaining | End of pages | Finish scan and reconcile IDs |
| Invalid cookie | Expired, connection switched, backend or query changed | Close session and restart cleanly |
| `unavailableCriticalExtension (12)` | Server does not support critical control | Use approved fallback or report unsupported |
| `timeLimitExceeded (3)` | Query/sort too expensive | Narrow base/filter, add indexes, tune timeout |
| `sizeLimitExceeded (4)` or `adminLimitExceeded (11)` | Hit server cap | Reduce scope or change strategy; never ignore truncation |
| `noSuchObject (32)` | Base no longer exists | Check OU and `ContextSource.base` |
| `insufficientAccessRights (50)` | Lacks permissions or ACL changed | Never escalate privileges unconditionally |
| Sort response failed | Sort key/rule/server limit | Do not treat page as properly sorted |
| Multiple entries share ID | Same entry returned twice, or non-unique business ID | Distinguish **scan error** from **ID design flaw** |
| Fewer entries than page size with non-empty cookie | Server returned partial batch due to limits/processing | Follow cookie; **do not stop just because page is short** |
| Missing stable ID | Projection, schema, or ACLs | Do not run dedup tests using a missing key |
| Connection lost mid-page | Scan incomplete | Do not report complete; handle restart/checkpoint |
| Entry content changed | Concurrent update | Compare version/timestamp if supported by server |

**Never use `result.size() < pageSize` as your sole termination condition.** Per RFC 2696, the termination signal is an **empty cookie** in the response; servers may enforce their own paging behaviors and caps. Never rely solely on row count when using paging.

### When Failure Strikes Mid-Scan

If 10 pages succeeded and page 11 failed, the application status must not be `COMPLETED`. A sound strategy:

- Log scan ID, base/filter/scope/sort parameters, checkpoint, and error in accordance with security policy.
- Never log raw LDAP cookies or assume they work indefinitely after reconnect.
- If the job can rerun, design **idempotent processing** keyed by ID and version.
- Choose between restarting from scratch, resuming via a server-supported mechanism, or reconciling.
- Never mutate multiple entries' state without appropriate business authorization.

## 17. Operational Observability and Security

When testing against an LDAP server, record a technical report such as:

~~~text
scanId: lab-scan-042
base: ou=paging-lab
scope: SUBTREE
filter: (objectClass=inetOrgPerson)
sortKey: cn
pageSize: 3
pagesReceived: 4
rowsReceived: 12
uniqueStableIds: 12
duplicateStableIds: 0
missingAgainstFixture: 0
unexpectedAgainstFixture: 0
mutationType: NONE
result: PASS
~~~

This is **synthetic sample data**, not a live execution report. For intentional mutation tests, also record write timestamp, mutation type, test entry ID, and controlled T0/T1 data versions.

Useful metrics to collect:

| Metric | Purpose |
| --- | --- |
| Per-page and full-scan latency | Detect slow queries and missing sort/filter indexes |
| Page count and result entry count | Spot anomalous behavior |
| Duplicate rate by ID | Track repeated entries during scans |
| Missing rate (only with reliable fixture/snapshot) | Avoid false conclusions from estimates |
| Sort control result | Avoid mistaking unsorted pages for sorted ones |
| Cookie resets/restarts | Detect session/connection failures |
| LDAP endpoint/replica | Investigate backend discrepancies |
| ACL/TLS/timeout errors | Diagnose access and operational failures |

**Security:** use LDAPS or StartTLS with verified certificates/hostnames, read-only bind accounts for scanning, write permissions restricted solely to the lab OU for mutation tests, and no production personal data. Never log passwords, raw cookies, full DNs, or sensitive attributes unnecessarily.

A paging cookie is **not proof of access rights**; even while holding a cookie, the server enforces the bind identity's policies. If a frontend holds a cursor, bind the session/cursor to the caller and query conditions, and never allow tampering with cookie bytes.

## 18. Practice Exercise: Choosing the Right Assertions

Suppose a test fixture at T0 has six IDs:

~~~text
expectedAtT0 = {A, B, C, D, E, F}
pageSize = 3
~~~

### Part A — Unchanged

Server returns:

~~~text
P1 = [A, B, C]
P2 = [D, E, F]
cookie after P2 = empty
~~~

Compute `received`, `unique`, `missing`, `duplicates`, and determine PASS/FAIL.

### Part B — Both Duplicate and Missing

Mock server returns:

~~~text
P1 = [A, B, C]
P2 = [C, E, F]
cookie after P2 = empty
~~~

Both pages still total 6 rows. Why is asserting `received == expected.size()` alone wrong?

### Part C — New Entry Inserted

Between pages, someone inserts G, causing responses:

~~~text
P1 = [A, B, C]
P2 = [D, E, F]
P3 = [G]
~~~

Relative to T0, what is G? If the goal is "exact data as of T0", is G acceptable? If the goal is "near-real-time updates", what else is required?

### Part D — Rename

An entry with immutable ID `E104` changes:

~~~text
Old DN: uid=an,ou=people,dc=example,dc=org
New DN: uid=an2,ou=people,dc=example,dc=org
Stable ID: E104 (unchanged)
~~~

If using DN as the dedup key, what can happen? What happens if using E104?

### Part E — Cookie

A worker reuses page 1's cookie after another request changes the filter from `(departmentNumber=DEV)` to `(departmentNumber=HR)`. Can it continue with that cookie? Why?

### Answer Key

| Part | Answer |
| --- | --- |
| A | `received=6`, `unique=6`, `missing=∅`, `duplicates=∅`, PASS for unchanged fixture |
| B | `received=6` yet `unique=5`, `missing={D}`, `duplicates={C}`; row count alone is insufficient |
| C | G is `unexpected` relative to T0; not part of the T0 snapshot. For near-real-time goals, define a consistency policy and compare against T1/versioned state |
| D | DN changes can count one entry as two IDs; ID E104 recognizes the same entry across renames |
| E | No. RFC 2696 requires continuation requests to preserve compatible search parameters; a new filter requires starting a new sequence |

### Self-Assessment Questions

1. Can you conclude "no missing entries" simply by checking there are no duplicate IDs?
2. Why does `PagedResultsCookie` not guarantee an immutable snapshot?
3. Why must paging requests in Spring LDAP maintain the same connection?
4. Does sorting by `cn` always produce a unique order?
5. How should an entry deleted after appearing on page 1 be interpreted relative to the T0 snapshot?
6. When a strictly complete scan is required, what additional component is needed beyond paging?

**Short answers:** (1) No; (2) the result set can change; (3) server cookie/context state may be bound to the connection; (4) no; (5) document the expected point-in-time reference clearly; (6) guaranteed snapshots/versions or change tracking/reconciliation.

## 19. Checklist for Testing Missing, Duplicate, and Mutated Entries

- [ ] Clearly defined consistency goal: near-current UI, idempotent batch, sync, or audit snapshot.
- [ ] `ContextSource.base`, search base, scope, filter, and projection are correct; readable stable ID is permitted.
- [ ] Server advertises Simple Paged Results; if sorting, SSS capability and actual sort responses are verified.
- [ ] Latest cookie is preserved in the same chain, on the same connection, and never reused once exhausted.
- [ ] Base/filter/scope/sort/identity never change between pages.
- [ ] Loop never stops solely because a page has fewer rows than page size; stops on empty cookie or error handling.
- [ ] Static-fixture tests compare **complete ID sets**, not merely total counts.
- [ ] Mutation tests define explicit T0/T1 states, immutable IDs, and synchronize after page 1 before page 2.
- [ ] Tests cover inserts, deletes, sort-key edits, filter changes, renames/moves, and duplicate sort keys.
- [ ] Tests do not hardcode that every server must drop/duplicate entries on a mutation.
- [ ] Distinguish server/page duplicates from **business ID** collisions caused by non-unique data.
- [ ] When a scan fails or a cookie expires, never report completion; provide clear restart/reconciliation.
- [ ] Never treat deduplication as proof that no entries were skipped.
- [ ] Use a lab directory, least privilege, TLS, page/resource limits, and safe test-entry cleanup.

## 20. Key Takeaways

- **RFC 2696 Simple Paged Results** divides LDAP results into pages via cookies, yet **when the result set changes, clients can receive duplicate or missing entries**.
- **Audit using stable IDs**, not mutable DNs/UIDs or total row counts alone.
- **Duplicates** can be detected from returned data; **no omissions** requires an independent expected ID set or proper snapshot/change-tracking mechanisms.
- **Server-Side Sorting** orders the result set, yet non-unique keys and sort-key updates can still cause page-boundary drift.
- **Spring LDAP must preserve the same underlying connection across a paging sequence**; use `SingleContextSource` or an equivalent framework mechanism.
- **Page-simulating unit tests** verify detection logic; **synchronized mutation integration tests** verify your actual server/provider behavior without assuming one duplicate/skip pattern fits all LDAP servers.
- **Deduplication is not a snapshot.** When business requirements demand accurate completeness, design reconciliation or change tracking with idempotent checkpoints.
- **Security and resource limits** remain essential: LDAPS/StartTLS, least-privilege ACLs, safe filters, sort-key allowlists, and never logging cookies or secrets.

### References

- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696)
- [RFC 2891 — LDAP Control Extension for Server Side Sorting of Search Results](https://www.rfc-editor.org/rfc/rfc2891)
- [Spring LDAP — Processing the DirContext, Paged Search Results](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html)
- [Spring LDAP — PagedResultsControlExchangeDirContextProcessor](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchangeDirContextProcessor.html)
- [Spring LDAP — PagedResultsDirContextProcessor (legacy API)](https://docs.spring.io/spring-ldap/docs/3.3.x/api/org/springframework/ldap/control/PagedResultsDirContextProcessor.html)
- [Spring LDAP — SingleContextSource](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/SingleContextSource.html)
- [Spring LDAP — AggregateDirContextProcessor](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AggregateDirContextProcessor.html)
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512)
