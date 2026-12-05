# Testing Paging, Server Limits, and Referrals

In **SPRING_DATA_LDAP**, Java applications access a directory by DN (*Distinguished Name*), `objectClass`, and schema. A single query can return hundreds or thousands of entries, span multiple naming contexts, or hit limits enforced by the directory server. Therefore, search testing cannot stop at verifying a filter returns a couple of entries.

A reliable test suite must prove that:

- The client receives all pages via cookies without duplicates or missing entries under stable data.
- The application detects search count and time limits.
- Partial results are never mistaken for complete results.
- Referrals are followed per policy or clearly reported as unhandled.
- Differences across OpenLDAP, Active Directory, and other servers are tested on the actual deployed directory type.

After this lesson, you can design integration tests for RFC 2696 Paged Results, verify `sizeLimit`/`timeLimit`/`adminLimitExceeded`, configure `ignore`/`follow`/`throw` referral policies, and validate how Spring LDAP surfaces partial results.

## 1. Choosing the Right Test Layer

Not every paging or referral bug can be caught by unit tests. Separate testing responsibilities:

| Layer | What to verify | Suitable tools |
|---|---|---|
| Unit test | Mappers, page-processing logic, duplicate UID detection, completion state | JUnit, AssertJ, mocks |
| LDAP integration test | Search scope/filter, cookies, page size, limits, response controls | `LdapTemplate`, `LdapContextSource`, LDAP test server |
| Topology test | Referrals to another server, DNS, TLS, credentials, and naming contexts | At least two separate LDAP servers |
| Compatibility test | Real OpenLDAP/AD behavior, hard limits, referrals, paging controls | Directory server matching deployment family/version |
| End-to-end test | App API returning full pages, incomplete states, and operational errors | Spring Boot tests + test directory environment |

An embedded LDAP server helps with CRUD and mapping, yet does not automatically support full RFC 2696, referrals, or production-like administrative limits. If a feature relies on a specific control or server behavior, check your test server's capabilities before writing assertions.

## 2. Preparing a Sufficiently Large, Controlled Fixture

Use data with a known count, unique UIDs, and traceable DNs. Example:

```text
dc=example,dc=org
└── ou=people
    ├── uid=user-0001
    ├── uid=user-0002
    ├── uid=user-0003
    ├── ...
    └── uid=user-0237
```

The fixture should include:

- At least several pages, e.g., 237 entries with a page size of 37.
- A unique identifying attribute such as `uid`.
- Some entries sharing `cn` values so tests do not rely on unstable ordering.
- A dedicated OU for limit and referral tests.
- A dataset free from concurrent writes during baseline pagination tests.

Never use production data or real identifying information. Tests must create and clean up data inside a test-dedicated naming context.

### 2.1. Recording SearchRequest Settings

When inspecting results, document the parameters:

| Component | Example |
|---|---|
| Endpoint | `ldap://localhost:1389` |
| Base DN | `ou=people,dc=example,dc=org` |
| Scope | `SUBTREE` |
| Filter | `(objectClass=inetOrgPerson)` |
| Attributes | `uid`, `cn` |
| Page size | 37 |
| Client count limit | 0 or separately tested value |
| Client time limit | 0 or separately tested value |
| Referral policy | `ignore`, `follow`, or `throw` |

Keep base, scope, filter, requested attributes, and controls unchanged across pages in one sequence. Altering the filter or scope mid-way means the cookie no longer represents the same SearchRequest.

## 3. Testing RFC 2696 Paged Results

The Paged Results control lets a client request a subset of results from the server and continue using a server-issued cookie. The control OID is `1.2.840.113556.1.4.319`.

The client sends a page size and an initially empty cookie. After each page, the server returns a new cookie. The client must:

1. Keep the latest cookie from `SearchResultDone`.
2. Resend the same SearchRequest, except message ID, cookie, and optionally page size.
3. Never decode or modify the cookie itself.
4. Stop when the cookie is empty.
5. Never reuse an old cookie after the paging sequence finishes.

RFC 2696 also allows abandoning a paging sequence by sending a request with page size 0 and the latest cookie. A cookie is not an offset or page number.

### 3.1. Verifying All Pages and Zero Duplicates

With a 237-entry fixture and page size 37, tests expect:

- Total entries received equals 237.
- Every UID appears exactly once when data does not change.
- Seven pages total: six full pages of 37 entries and a final page of 15 entries.
- Cookie terminates on the final page.

Spring LDAP provides `PagedResultsControlExchangeDirContextProcessor` to create request controls, read response controls, and manage cookies. The same underlying LDAP connection must be used across all pages. Spring LDAP illustrates this with `SingleContextSource` or `ContextSourceTransactionManager` paired with `TransactionAwareContextSourceProxy`.

Integration test example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;

import javax.naming.directory.SearchControls;

import org.springframework.beans.factory.annotation.Autowired;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.core.support.LdapOperationsCallback;
import org.springframework.ldap.core.support.SingleContextSource;

class PagedSearchIntegrationTest {

    private static final int PAGE_SIZE = 37;
    private static final int EXPECTED_ENTRIES = 237;

    private final ContextSource contextSource;

    @Autowired
    PagedSearchIntegrationTest(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    @Test
    void retrievesEveryEntryAcrossPages() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[]{"uid"});

        List<Integer> pageSizes = new ArrayList<>();

        List<String> allUids = SingleContextSource.doWithSingleContext(
                contextSource,
                (LdapOperationsCallback<List<String>>) operations -> {
                    List<String> result = new ArrayList<>();
                    PagedResultsControlExchangeDirContextProcessor paging =
                            new PagedResultsControlExchangeDirContextProcessor(
                                    PAGE_SIZE);

                    do {
                        List<String> page = operations.search(
                                "ou=people",
                                "(objectClass=inetOrgPerson)",
                                controls,
                                attrs -> (String) attrs.get("uid").get(),
                                paging);

                        pageSizes.add(page.size());
                        result.addAll(page);
                    } while (paging.hasMore());

                    return result;
                });

        assertThat(allUids).hasSize(EXPECTED_ENTRIES);
        assertThat(allUids).doesNotHaveDuplicates();
        assertThat(pageSizes).containsExactly(37, 37, 37, 37, 37, 37, 15);
    }
}
```

This test verifies paging end-to-end against a directory server. It is not a unit test for cookies: the real processor sends controls and reads response controls from `LdapContext`.

The example assumes Spring TestContext is active (e.g., via `@SpringJUnitConfig`) and provides a `ContextSource` bean for the test directory. The test fixture must configure the server without a page cap smaller than 37.

If the server returns a smaller last page than expected while total entry count stays right, check page size, server policy, and whether data changed mid-test. Avoid asserting exact per-page element counts if fixtures or server policies can vary.

### 3.2. Confirming the Same Connection Is Reused

Paged Results cookies may be bound to search state on the server. Spring LDAP requires using the same underlying connection for subsequent requests. Acquiring a new context per page can fail with invalid-cookie errors or return wrong results.

In tests, wrap the entire `do/while` loop inside one `SingleContextSource.doWithSingleContext(...)` callback. Never create a new `SingleContextSource` per page.

If using a transaction-aware context, verify `ContextSourceTransactionManager` and `TransactionAwareContextSourceProxy` point to the exact `ContextSource` used by `LdapTemplate`.

### 3.3. Testing That Page Size Is Not a Hard Size Limit

Page size is the number of entries a client requests per response batch. It does not replace `SearchRequest.sizeLimit`, nor does it override server administrative limits.

RFC 2696 notes that page size may be smaller than `sizeLimit` in the SearchRequest. If page size is greater than or equal to `sizeLimit`, the server should ignore the paging control because the request fits in one page.

Therefore:

- For basic paging tests, set client count limit to 0 (no client-side limit).
- Choose a page size smaller than the test server's hard size limit.
- Test count limits separately rather than mixing both variables in one assertion.
- Verify the server actually returns the Paged Results response control.

Never infer paging worked simply because the client received a small list of entries.

### 3.4. Cookies and Data Changes Between Pages

RFC 2696 does not provide snapshot transactions. If the result set mutates after the first request, the client may receive an entry multiple times or miss matching entries.

Keep two separate tests:

- **Stable fixture test:** no writes occur during paging; require complete, duplicate-free UIDs.
- **Concurrent mutation test:** add, delete, or modify an entry between pages; observe actual directory behavior rather than asserting snapshot guarantees.

Concurrent mutation tests should document the directory's eventual/operational behavior. If business rules require a consistent snapshot, use an appropriate server-supported snapshot/export mechanism.

## 4. Testing Client Limits and Server Limits

LDAP Search exposes two client-requested, server-enforced limits:

- `sizeLimit`: maximum number of entries the server is asked to return for the Search.
- `timeLimit`: maximum time the server is asked to spend on the Search.

A value of 0 in SearchRequest means the client requests no limit. The server can still enforce its own hard limits.

Additionally, servers can enforce stricter administrative limits and return `adminLimitExceeded (11)`.

### 4.1. Result Codes to Recognize

| LDAP result code | Meaning | What to verify |
|---|---|---|
| `success (0)` | Search finished successfully | Were all pages/cookies consumed? |
| `timeLimitExceeded (3)` | Time limit exceeded | SearchRequest time limit or server hard time limit? |
| `sizeLimitExceeded (4)` | Entry count limit exceeded | Client count limit or server size limit? |
| `referral (10)` | Must continue on another server | Does the client follow referrals? |
| `adminLimitExceeded (11)` | Administrative limit exceeded | Which subtree, filter, page, or resource limit was hit? |
| `unavailableCriticalExtension (12)` | Server does not support a critical control | Is the paging control supported? |

`timeLimitExceeded` and `sizeLimitExceeded` indicate incomplete Search results. A server or provider may have already streamed some entries before reporting the error. Never treat partial data received so far as complete results.

### 4.2. Setting Count Limit and Time Limit on `SearchControls`

`SearchControls.setCountLimit(long)` sets the client-requested maximum entry count. `setTimeLimit(int)` takes milliseconds in JNDI `SearchControls`.

Example:

```java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[]{"uid", "cn"});
controls.setCountLimit(50);
controls.setTimeLimit(2_000);
```

Both values are request-level bounds. They do not force the server to return 50 entries and cannot raise server hard limits. Nor is `timeLimit` an end-to-end HTTP request timeout; the application layer still needs its own overall workflow timeout.

### 4.3. Spring LDAP May Suppress `SizeLimitExceededException`

Current `LdapTemplate` defaults deserve attention:

| Property | Default | Behavior |
|---|---:|---|
| `ignoreNameNotFoundException` | `false` | Missing base DN propagates as an error |
| `ignorePartialResultException` | `false` | Partial results propagate as an error |
| `ignoreSizeLimitExceededException` | `true` | `SizeLimitExceededException` is suppressed and entries received so far may be returned |
| `defaultCountLimit` | `0` | No default count limit set |
| `defaultTimeLimit` | `0` | No default time limit set |

When testing completeness, explicitly set `ignoreSizeLimitExceededException(false)` so a truncated search is never silently turned into an apparently complete list.

```java
import org.springframework.ldap.core.LdapTemplate;

LdapTemplate strictTemplate = new LdapTemplate(contextSource);
strictTemplate.setIgnoreNameNotFoundException(false);
strictTemplate.setIgnorePartialResultException(false);
strictTemplate.setIgnoreSizeLimitExceededException(false);
```

In a separate test, you can set `ignoreSizeLimitExceededException(true)` to verify the app flags results as partial. If an API returns a partial list without an incomplete status, callers easily mistake truncated data for full data.

### 4.4. Testing Size Limit in Both Modes

Assume the fixture contains 20 entries and the test sets count limit to 5:

This snippet assumes Spring TestContext is active (via `SpringJUnitConfig`/`SpringExtension`) and provides a `ContextSource` bean for the test directory.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import javax.naming.directory.SearchControls;

import org.springframework.beans.factory.annotation.Autowired;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.SizeLimitExceededException;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;

class SearchLimitIntegrationTest {

    private final ContextSource contextSource;

    @Autowired
    SearchLimitIntegrationTest(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    @Test
    void strictModeReportsSizeLimit() {
        LdapTemplate template = new LdapTemplate(contextSource);
        template.setIgnoreSizeLimitExceededException(false);

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setCountLimit(5);

        assertThatThrownBy(() -> template.search(
                "ou=people",
                "(objectClass=inetOrgPerson)",
                controls,
                attrs -> attrs.get("uid").get()))
                .isInstanceOf(SizeLimitExceededException.class);
    }

    @Test
    void lenientModeMustBeTreatedAsPartial() {
        LdapTemplate template = new LdapTemplate(contextSource);
        template.setIgnoreSizeLimitExceededException(true);

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setCountLimit(5);

        var returned = template.search(
                "ou=people",
                "(objectClass=inetOrgPerson)",
                controls,
                attrs -> attrs.get("uid").get());

        assertThat(returned).hasSizeLessThanOrEqualTo(5);
        // Test/service must attach PARTIAL or LIMIT_REACHED status.
    }
}
```

Exact outcomes depend on the provider and server. Tests must run against a server configured with more than 5 matching entries; if the fixture has only 5 entries, there is no reason to exceed the limit.

`ignoreSizeLimitExceededException(true)` only changes how Spring LDAP handles the exception. It does not make the server return more data and does not make the result complete.

### 4.5. Testing Time Limits and Admin Limits

Never use `Thread.sleep()` in tests to try forcing timeouts. Outcomes will depend on machine load, schedulers, and directory speed.

To test `timeLimitExceeded (3)`:

1. Use a test directory where Search time limits are configurable.
2. Seed a sufficiently large dataset or a filter with known cost in the fixture.
3. Configure a reproducible time limit in the server/test profile.
4. Send a SearchRequest with `SearchControls.setTimeLimit(...)`.
5. Verify the client observes timeout/partial-result behavior matching the provider.

To test `adminLimitExceeded (11)`, configure a hard administrative limit on the test directory and run a Search exceeding that threshold. Do not assume every server uses the same threshold or result code for every limit type.

In Spring LDAP, `defaultTimeLimit` and `defaultCountLimit` can be set on `LdapTemplate`; both default to 0. Current XML configuration documents `time-limit` in milliseconds and `count-limit` of 0 as unlimited.

### 4.6. Never Use a Partial List as Proof of Working Paging

Paged Results and size limits are two separate mechanisms:

- Page size controls how many entries arrive per response page.
- Count/size limits cap the total entries a Search may return per request/server policy.
- Time limits cap Search execution duration.
- Administrative limits can reject searches under resource policies.

If page 1 succeeds while a later page hits `sizeLimitExceeded`, `timeLimitExceeded`, or `adminLimitExceeded`, the paging sequence is incomplete. The API should return an explicit error/incomplete status instead of returning the accumulated list as a success.

## 5. Testing Referrals and Continuation References

Referrals occur when the queried server cannot or will not process the full operation and points to another server that can continue.

In LDAP Search, distinguish two referral forms:

- **Referral result:** `SearchResultDone` with result code `referral (10)`, typically when the server lacks the local base yet knows where else it can be handled.
- **SearchResultReference:** continuation references interleaved with `SearchResultEntry` items when the server holds the base yet needs another server to complete a subtree search.

Thus, a Search may already return several entries before encountering a referral. Tests checking only the first few entries can miss data residing in another naming context.

### 5.1. JNDI Has Three Referral Policies

`Context.REFERRAL` supports:

| Value | Behavior |
|---|---|
| `ignore` | Ignore referrals |
| `follow` | Automatically follow referrals |
| `throw` | Throw `ReferralException` for the caller to handle |

When unconfigured, JNDI defaults to `ignore`. Spring LDAP allows setting referrals via `AbstractContextSource.setReferral(...)` or the `referral` property on the context source. In ignore mode, providers often ask the server to return referrals as ordinary entries via the Manage Referral control; if the server lacks that support and still sends referrals, JNDI may throw `PartialResultException`.

```java
LdapContextSource contextSource = new LdapContextSource();
contextSource.setUrl("ldap://directory-a.test:1389");
contextSource.setBase("dc=example,dc=org");
contextSource.setUserDn("cn=app-reader,ou=service,dc=example,dc=org");
contextSource.setPassword(System.getenv("LDAP_TEST_PASSWORD"));
contextSource.setReferral("follow");
contextSource.afterPropertiesSet();
```

This example uses `follow` for topology tests. The referral target must be reachable over DNS/network, have matching TLS trust if using LDAPS/StartTLS, and accept the client's authentication identity.

### 5.2. Designing a Topology with at Least Two Servers

To test real referrals, prepare:

```text
Directory A: ldap://directory-a.test:1389
  dc=example,dc=org
  ├── ou=people
  │   └── uid=local-user
  └── ou=remote
      └── referral -> Directory B

Directory B: ldap://directory-b.test:2389
  dc=remote,dc=example,dc=org
  ├── uid=remote-001
  └── uid=remote-002
```

A Search on Directory A with `SUBTREE` scope should encounter:

- Local entries under `ou=people`.
- A referral/continuation reference pointing to Directory B.
- Remote entries if referrals are followed successfully.

Fixtures must create distinct remote data so assertions know precisely which entries came from which server. Topology tests should use the same directory family or actual server product deployed in production.

### 5.3. Testing Follow Referral

With `referral=follow`, tests verify:

1. Searching Directory A returns local entries.
2. The client follows the referral to Directory B.
3. Remote entries appear in results when Bind identity has permissions and the endpoint is reachable.
4. No infinite referral loops occur between two servers.
5. TLS/credentials for referral targets are handled per deployment policy.

Do not assert only total entry count. Assert the expected UID or DN set to catch cases where local entries appear while remote entries are missing.

### 5.4. Testing Ignore Referral

With `referral=ignore`, the client does not chase referenced servers. Results may omit remote entries even though searching the initial server throws no exception.

Tests must confirm the application represents results as scoped to the queried server, or flags results as incomplete when business rules require all naming contexts.

Never leave `ignore` as the default for an API advertised as searching the entire distributed directory unless the application explicitly signals omitted remote data.

### 5.5. Testing Throw Referral

With `referral=throw`, JNDI may yield local entries in the enumeration before throwing `ReferralException` upon hitting a continuation reference. When Spring LDAP translates exceptions via `LdapTemplate`, the exception may be wrapped in Spring LDAP's hierarchy; inspect the root cause and your actual provider.

Tests should run a dedicated request to verify:

- Local entries appear prior to encountering the referral.
- The caller receives the provider-appropriate exception/partial-result indication.
- The application does not return the local list as though the Search completed.

Never assume every provider throws the exact same exception class or at the exact same point. Run integration tests against the real runtime JNDI provider.

## 6. `PartialResultException` and Spring LDAP-Specific Behavior

Spring LDAP's `LdapTemplate` currently defaults `ignorePartialResultException` to `false`. When a directory/provider fails to chase referrals automatically and throws `PartialResultException`, `LdapTemplate` preserves the error.

Some Active Directory servers do not handle referrals automatically the way JNDI expects. Spring LDAP documents that this scenario can trigger `PartialResultException`.

You can configure:

```java
LdapTemplate ldapTemplate = new LdapTemplate(contextSource);
ldapTemplate.setIgnorePartialResultException(true);
```

This is a workaround allowing search to keep returning received results when the provider throws `PartialResultException`. However, Spring LDAP docs warn that enabling this flag ignores all referrals with no direct indication that an exception occurred (beyond logging). `LdapTemplate` currently offers no simple manual hook to intercept each `ReferralException` and dispatch referrals yourself.

Therefore, tests need both configurations:

| Configuration | What to confirm |
|---|---|
| `ignorePartialResultException=false` | Partial results raise an error; caller never treats search as complete |
| `ignorePartialResultException=true` | Method can return entries received; telemetry/logs show referrals were ignored |

Never flip the ignore flag just to make tests pass. If business rules need entries from every naming context, test `follow` against a real topology; ignoring partial results drops remote data.

### 6.1. Testing Broken or Unreachable Referrals

Create a referral pointing to a non-existent host/port in the test directory. With `follow`, tests must verify connection errors or partial results are clearly surfaced rather than turning into silent false success.

Also add scenarios for:

- Referral URL failing DNS resolution.
- Referral target rejecting Bind.
- Untrusted TLS certificate on the referral target.
- Referral cycle A → B → A.
- Referral target missing the indicated base DN.

These scenarios verify real provider behavior, though they should run in an isolated test profile so they never depend on external networks.

### 6.2. Security Checks When Following Referrals

Referral URLs can contain sensitive hostnames, ports, DNs, or routing details. Never log full URLs and credentials. Ensure:

- Referrals are followed only to organization-approved domains/endpoints.
- Each target's TLS certificate is verified.
- Bind identity and permissions are checked on every server.
- Never assume a service account holds identical rights across every naming context.
- Never allow referrals from untrusted data to steer the client toward arbitrary endpoints.

## 7. Combining Paging and Referrals in Tests

This combination exposes bugs readily because paging cookies, continuation references, and underlying connections interact.

Points to check:

- The paging control is sent on every SearchRequest in the page sequence.
- The latest cookie is forwarded strictly per RFC 2696.
- Whether the referral target supports the paged-results control.
- The same connection is held across the page sequence as Spring LDAP requires.
- Whether the client chases continuation references before marking the Search complete.
- No duplicate results occur when servers return local and remote entries across branches.

Never assume a cookie from server A can resume a Search on server B. Cookies are opaque, server-issued state; when chasing referrals, the JNDI provider may manage continuation independently. Test against the exact provider/server combination.

Minimum integration test matrix:

| Paging | Referral | Outcome to verify |
|---|---|---|
| Off | `ignore` | Only entries visible on the initial server |
| Off | `follow` | Local and remote entries per topology |
| Off | `throw` | Partial entries and referral exception |
| On | `ignore` | Cookies/pages work on initial server; remote entries may be missing |
| On | `follow` | Zero lost or duplicated entries across pages and referrals |
| On | `throw` | Paging sequence ends with explicit partial/error status |

If a server or provider does not support combining both features, tests must document the compatibility limit rather than ignoring errors.

## 8. Recommended Pre-Release Test Cases

| ID | Scenario | Expectation |
|---|---|---|
| PAG-01 | Fixture smaller than one page | Single page, cookie ends |
| PAG-02 | Fixture equal to page size | No unexpected extra empty page issues |
| PAG-03 | Fixture spanning multiple pages | All entries received, zero duplicate UIDs |
| PAG-04 | Cookie continued on same context | Search resumes accurately |
| PAG-05 | New context opened for old cookie | Test detects failure/unsupported continuation |
| PAG-06 | Empty cookie on final page | Loop terminates |
| PAG-07 | SearchRequest changes filter mid-paging | Does not continue old sequence |
| PAG-08 | Dataset changes between pages | Documents duplicate/missing behavior per RFC 2696 |
| LIM-01 | Count limit lower than matching entries | Observes size limit/partial behavior |
| LIM-02 | Ignore size limit enabled | Partial list flagged incomplete |
| LIM-03 | Ignore size limit disabled | Error propagates upward |
| LIM-04 | Lower server hard size limit | Client cannot bypass server limit |
| LIM-05 | Server time limit exceeded | Observes timeout/partial behavior |
| LIM-06 | Admin limit exceeded | Administrative error observed and classified |
| REF-01 | Referral ignore | Remote entries not returned |
| REF-02 | Referral follow | Remote entries returned when Bind/TLS valid |
| REF-03 | Referral throw | Caller receives referral/partial exception |
| REF-04 | Referral target unreachable | Connection failure reported |
| REF-05 | Referral target rejects Bind | Authentication error reported |
| REF-06 | Referral loop | Client does not loop infinitely |
| REF-07 | AD `PartialResultException` | Ignore flag behavior verified |
| MIX-01 | Paging + follow referral | All entries present without duplicates |
| MIX-02 | Paging + failing referral | Partial results never returned as complete |

## 9. Recording Test Results and Observing Production

When searches can hit limits or referrals, logs/metrics must distinguish:

- Pages received.
- Entries per page and total entries.
- Whether a continuation cookie remained or ended.
- Search result code.
- `SizeLimitExceededException`, `TimeLimitExceededException`, `PartialResultException`, or referral errors.
- Active referral policy.
- Queried server/endpoint and followed targets (using masked/pseudonymized identifiers).
- Whether the Search completed fully or returned partial data.

Never log passwords, bind tokens, full DNs, or referral URLs that could expose internal structure. Use request IDs, pseudonymized principal IDs, and environment names for correlation.

An API service can model results with explicit completion status:

```java
enum SearchCompletion {
    COMPLETE,
    PARTIAL_LIMIT,
    PARTIAL_REFERRAL,
    FAILED
}

record DirectorySearchResult<T>(
        List<T> entries,
        SearchCompletion completion,
        int pagesRead) {}
```

This type reminds callers that `entries` is not necessarily the entire dataset. Never map `PARTIAL_LIMIT` or `PARTIAL_REFERRAL` to an HTTP success identical to `COMPLETE` when business rules require full results.

## 10. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Testing only the first page | Misses broken cookies or dropped pages | Iterate until cookie is empty |
| Using a fixture smaller than page size | Never tests continuation | Seed multiple pages |
| Opening a new connection per page | Cookies may become invalid | Use `SingleContextSource` |
| Treating page size as server size limit | Tests wrong semantics | Test both limits separately |
| Enabling `ignoreSizeLimitExceededException` and treating list as complete | Silent data truncation | Flag partial or fail |
| Enabling `ignorePartialResultException` to bypass referral errors | Silently drops remote entries | Test `follow` and topology |
| Using an embedded server to conclude AD/OpenLDAP parity | Misses vendor differences | Run server-specific compatibility tests |
| Using `Thread.sleep()` to trigger time limits | Flaky tests | Configure reproducible server limits |
| Skipping referral target testing | Misses DNS/TLS/Bind bugs | Use a two-server topology |
| Asserting only total entry count | Can hide duplicate UIDs paired with missing UIDs | Assert unique UID/DN sets |
| Reusing an old cookie after completion | Undefined behavior | Use only the latest cookie within an active sequence |
| Chasing arbitrary referrals | Risks connecting outside trusted boundaries | Allowlist targets and verify TLS |

## 11. Self-Assessment Questions

1. Why must Spring LDAP Paged Results hold the same underlying connection across a sequence?
2. Is an RFC 2696 cookie an offset or page number?
3. When is a cookie considered exhausted?
4. Why doesn't page size replace SearchRequest `sizeLimit`?
5. How does LDAP distinguish `sizeLimitExceeded`, `timeLimitExceeded`, and `adminLimitExceeded`?
6. Why can `ignoreSizeLimitExceededException=true` cause an application to return a partial list?
7. What unit does `SearchControls.setTimeLimit()` take?
8. How do a referral result and a `SearchResultReference` differ?
9. What do JNDI `ignore`, `follow`, and `throw` policies do?
10. Why can `ignorePartialResultException=true` drop entries from referrals?
11. Why can Active Directory raise `PartialResultException` when chasing referrals?
12. How do you test paging and referrals together?
13. Why do integration tests need at least two LDAP servers to test real referrals?
14. What details should be logged when a Search completes only partially?

**Key takeaway:** paging tests must drain cookies to completion, hold the same connection, and verify completeness without duplicate entries. Limit tests must separate page size, client `sizeLimit`/`timeLimit`, and server hard limits. Referral tests must verify `ignore`/`follow`/`throw`, partial results, and real topology. Whenever Spring LDAP is configured to ignore `SizeLimitExceededException` or `PartialResultException`, the application must explicitly signal that results are only partial.

### References

- IETF [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696): page size, opaque cookies, continuation requests, completion, and abandoning sequences.
- IETF [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): SearchRequest size/time limits, result codes, referrals, and `SearchResultReference`.
- Spring LDAP Reference — [Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html): `DirContextProcessor`, `PagedResultsControlExchangeDirContextProcessor`, cookies, and `SingleContextSource`.
- Spring LDAP Reference — [Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource` referral strategy, `LdapTemplate` count/time limits, and exception-ignore flags.
- Spring LDAP API — [LdapTemplate](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): defaults and handling of `SizeLimitExceededException`, `PartialResultException`, and `NameNotFoundException`.
- Oracle JNDI Tutorial — [Referrals in the JNDI](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/jndi.html): `Context.REFERRAL` with `ignore`, `follow`, `throw`, continuation references, and `PartialResultException`.
