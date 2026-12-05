# Logging Encoded LDAP Filters Without Recording Sensitive Data

When searching with Spring LDAP returns empty or wrong results, developers often want to print the LDAP filter to logs to check parentheses, special characters, and `AND`/`OR` combinations. However, **an encoded filter can still contain the raw username, email, employee number, or identifying data**. Therefore, the goal of debugging is to observe the **structure and status of the query** without putting sensitive values into the logging system.

This lesson applies to LDAP queries via `LdapTemplate`, `LdapClient`, or Spring LDAP repository/ODM classes. The examples focus on filters and logging; the same principles also apply when inspecting `ContextSource` configuration errors, bind identity, TLS, and directory access permissions.

## 1. Filter Encoding Solves Syntax Issues, Not Data Secrecy

An LDAP search filter uses syntax like this:

```ldap
(&(objectClass=inetOrgPerson)(uid=lan))
```

Here `&` is the AND operator; each pair of parentheses is a filter expression. When a value comes from input, special characters must be **escaped according to RFC 4515** so the server treats them as data rather than filter operators.

| Character in value | Escaped representation in LDAP filter |
|---|---|
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| `\` | `\5c` |
| NUL byte | `\00` |

Example with synthetic data, not real user information:

```java
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.Filter;

Filter filter = new EqualsFilter("uid", "an*(qa)");
String encoded = filter.encode();
// (uid=an\2a\28qa\29)
```

The `*` and parentheses in the value are escaped, so they no longer alter the filter structure. However, anyone reading the `encoded` string can still recognize `an` and `qa`. With real emails or identifiers, **encoding is not encryption, anonymization, or data masking**.

Three transformations that are often confused:

| Transformation | Purpose | Can the real value be logged? |
|---|---|---|
| **LDAP filter escaping** (RFC 4515) | Prevent input values from altering filter syntax/logic | **No**; the data remains readable. |
| **DN escaping** (RFC 4514) | Properly represent special characters in a Distinguished Name | **No**; a DN can contain full names or usernames. |
| **URL encoding** | Represent characters in a URL | **No**; does not protect secrets or replace LDAP escaping. |
| **Redaction/masking** | Replace real values with non-sensitive placeholders in diagnostic records | **Yes**, provided all logged fields are controlled. |

**Do not build filters manually** with `"(uid=" + uid + ")"`. Use `LdapQueryBuilder`, `EqualsFilter`, `LikeFilter`, or the corresponding `Filter` types so the library escapes values for the intended purpose. Do not pass user-supplied attribute names, operators, or filter structures into the builder without an allowlist: escaping **values** does not automatically make all dynamic query components safe.

## 2. Data That Must Not Appear in Logs

A log line that easily leaks data is:

```java
// DO NOT use in environments with real data:
log.debug("LDAP query: {}", filter.encode());
log.debug("LDAP query object: {}", query);
log.error("LDAP search failed for uid={}", uid, exception);
```

The first line records an escaped value that still identifies the user. The second line may inadvertently invoke `toString()` on the query object and expose the filter containing input. The third line logs both the identifier and potentially DN, filter, or attribute details from the exception. Parameterized logging with `{}` formats log messages properly; **it does not mask PII automatically**.

| Data field | How to handle when logging |
|---|---|
| Username, email, `uid`, employee ID, phone number, search attribute values | Do not log values; replace with `[REDACTED]` in previews or log only a query type code. |
| Bind password, secret, token, cookie, TLS key, credentials | Never log values, even encoded or truncated versions. |
| User/entry DN, dynamic base DN | May contain PII; use a fixed branch identifier such as `baseId=people` if sufficient for diagnosis. |
| Full encoded filter, `query.toString()`, raw LDAP request/response | Do not log in normal application log streams. |
| Returned entry attributes, full exception message/stack trace | May contain directory data; review and restrict according to logging policy. |
| Operation code, redacted condition shape, scope, outcome, duration, normalized error code | Usually useful, with appropriate access controls and retention periods. |
| Result count | Useful when debugging; consider log read permissions because counts can reveal the existence of accounts/groups. |

**Practical principle:** construct a **separate diagnostic representation** from an allowlisted set of fields; do not take the real filter string and try to strip values with regex. LDAP filters can be nested, contain hex escapes, and use multiple operators, so regex replacement easily misses or truncates the wrong data.

## 3. Spring LDAP Implementation Pattern: Accurate Queries, Safe Logs

Suppose the application looks up display names by `uid`, and `ContextSource` already sets the base to `dc=example,dc=com`. The `ou=people` branch is the **relative base** used by `LdapTemplate`. We want to verify whether the query ran, which scope was selected, and how many entries were returned without putting `uid` into the logs.

The following Java example uses `LdapQueryBuilder` to build a safe filter and logs a **redacted filter shape**. The `filterShape` string is predefined and used **only for diagnostics**, not as the filter sent to the LDAP server:

```java
import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.SearchControls;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public final class DirectoryLookup {
    private static final Logger log =
            LoggerFactory.getLogger(DirectoryLookup.class);

    private static final String FILTER_ID = "person.byUid.v1";
    private static final String FILTER_SHAPE =
            "(&(objectClass=inetOrgPerson)(uid=[REDACTED]))";

    private final LdapTemplate ldapTemplate;

    public DirectoryLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findDisplayNames(String uid) {
        if (uid == null || uid.trim().isEmpty()) {
            throw new IllegalArgumentException("uid is required");
        }

        // The uid value is encoded by LdapQueryBuilder.
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchControls.ONELEVEL_SCOPE)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        long started = System.nanoTime();
        String outcome = "failed";
        int resultCount = -1;

        try {
            List<String> names = ldapTemplate.search(
                    query,
                    (AttributesMapper<String>) attrs -> {
                        Attribute cn = attrs.get("cn");
                        return cn == null ? "" : cn.get().toString();
                    });

            outcome = "ok";
            resultCount = names.size();
            return names;
        } finally {
            // Do not log uid, query, names, bind DN, or exception message.
            long elapsedMs = (System.nanoTime() - started) / 1_000_000L;
            log.debug(
                    "ldap.search filterId={} filterShape={} baseId={} " +
                    "scope={} outcome={} count={} elapsedMs={}",
                    FILTER_ID, FILTER_SHAPE, "people",
                    "ONELEVEL", outcome, resultCount, elapsedMs);
        }
    }
}
```

Key points to read carefully:

1. `LdapQueryBuilder.where(...).is(uid)` builds an equality condition and escapes the `uid` **value**; it does not require manual string concatenation.
2. `filterId=person.byUid.v1` is a fixed identifier for the query type; `FILTER_SHAPE` preserves the AND structure and attribute names while using `[REDACTED]`. This string is a **redacted description**, not the actual query content.
3. `baseId=people` is a logical code that contains no personal DN; `scope=ONELEVEL` helps quickly detect cases where the wrong directory depth is scanned.
4. `outcome` and `elapsedMs` help distinguish a failed query from a query returning 0 results. `count=-1` indicates no result was obtained due to an error, unlike `count=0`.
5. The example intentionally does not log `names`. Strings returned from the mapper serve application logic and can contain PII; being mapped via `LdapTemplate` does not make them public data.

If business requirements call for searching child OUs as well, choose `SearchControls.SUBTREE_SCOPE` according to the actual directory tree and update the scope value logged. If errors need to be interpreted, map exceptions to **normalized error codes** using an allowlist instead of logging raw `exception.getMessage()`. For example, you can use codes such as `LDAP_AUTH_FAILED`, `LDAP_BASE_NOT_FOUND`, `LDAP_TIMEOUT`, and `LDAP_SEARCH_FAILED`; preserve the exception for the appropriate handling layer while strictly controlling what is serialized to logs.

## 4. When You Want an "Encoded Filter" in Logs, Build a Separate Redacted One

In some cases, seeing the exact parentheses, AND/OR structure, and filter escaping is more useful than knowing only `filterId`. In that situation, you can **build a separate template filter with placeholders**, then call `encode()` on that template. Never call `encode()` on real input to pass into the logger.

```java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.Filter;

// Contains only controlled constants; no user data.
Filter safePreview = new AndFilter()
        .and(new EqualsFilter("objectClass", "inetOrgPerson"))
        .and(new EqualsFilter("uid", "[REDACTED]"));

String redactedEncodedPreview = safePreview.encode();
log.debug("ldap.search filterId={} filterPreview={}",
          "person.byUid.v1", redactedEncodedPreview);

// Example log output:
// ldap.search filterId=person.byUid.v1
// filterPreview=(&(objectClass=inetOrgPerson)(uid=[REDACTED]))
```

This is an **encoded and redacted template filter**, not a snapshot of the actual query. The preview helps verify structure, but **does not prove** that a specific input value was escaped properly: to test special characters, use synthetic values in tests instead of recording real data. If the product has multiple optional search conditions, you can log which conditions are **enabled** using fixed labels (for example `hasDepartmentCondition=true`) and a filter shape ID such as `person.byUidAndDepartment.v2`. Only apply the preview when you are certain every part of it is a safe literal; avoid logging even constant values if they represent a tenant ID, sensitive group, or internal security condition.

Recommended data flow model:

```mermaid
flowchart TD
    A[Application input] --> B[LdapQueryBuilder or Filter]
    B --> C[Actual filter is escaped]
    C --> D[LdapTemplate sends to LDAP server]
    A --> E[Select fixed query type ID]
    E --> F[Build filter template with placeholders only]
    F --> G[Log redacted metadata and preview]
    D --> H[Log only outcome, count, duration]
    H --> G
```

The two branches have separate responsibilities: the **query execution branch** must have accurate data and safe syntax; the **logging branch** may contain only allowlisted diagnostic values. Do not send the real filter to both branches.

## 5. Debugging by Symptom Without Exposing Input

| Symptom | Safe fields to monitor | Investigation direction |
|---|---|---|
| `count=0`, `outcome=ok` | `filterId`, `baseId`, `scope` | Check effective base DN, `ONELEVEL`/`SUBTREE` scope, and business condition. |
| `outcome=failed` | Normalized error code, `elapsedMs`, internal request/trace ID | Distinguish timeout, insufficient rights, bad bind, or missing base. |
| Filter has mismatched parentheses | `filterPreview` built from constants using `Filter.encode()` | Compare builder structure and logical operators; do not print strings with real data. |
| Unexpectedly matches multiple entries | `baseId`, `scope`, `count` (if permitted) | Check if scope is too broad, filter is missing a condition, or OR logic is wrong. |
| Logs contain newlines or strange characters | Operation name and allowlisted fields | Audit places that log raw input or exceptions. Filter escaping alone is not enough to prevent log injection. |
| Fails only in production | Non-sensitive environment config ID, timestamp, error code | Check `ContextSource`, TLS, LDAP ACLs, and environment log policies; do not enable request dumps containing PII. |

A safe diagnostic log record might look like this:

```text
ldap.search filterId=person.byUid.v1 baseId=people scope=ONELEVEL
filterShape="(&(objectClass=inetOrgPerson)(uid=[REDACTED]))"
outcome=ok count=0 elapsedMs=18 traceId=4c8e...
```

`traceId` should be system-generated, not an email, session token, username, or arbitrary client-supplied string. During incident analysis, you can correlate log records by trace ID and `filterId` instead of putting user identifiers in logs.

## 6. Security and Operational Pitfalls to Avoid

### Escaping Is Not Masking

`String encoded = filter.encode();` only handles filter syntax. Applying Base64, URL encoding, or a plain hash to email/`uid` is also insufficient to treat the data as anonymized. For values from a small or predictable domain, an unkeyed hash can be reversed by guessing. If correlating the same value across requests is genuinely required, design a dedicated keyed pseudonymization mechanism with restricted purpose, access controls, and retention limits; do not implement it by logging `hashCode()` or SHA-256 directly.

### Logging Raw Exceptions Can Leak DNs

Do not assume `log.error("...", ex)` is safe by default: messages and stack traces from LDAP/JNDI/frameworks may contain DN paths, filters, or connection details. At the request layer, log a normalized error code and trace ID; if stack traces must be retained for incident investigation, use a restricted-access channel and review content under operational policy. In particular, never log bind passwords, secrets in `ContextSource` configuration, or private data from LDAP entries.

### Inspect Actual Output Before Enabling Framework DEBUG

Loggers in the `org.springframework.ldap` and JNDI ecosystem can emit extensive details depending on the version or integration layer. Before enabling DEBUG/TRACE on systems with real data, check which messages are emitted and whether they contain filters, DNs, or personal attributes. A safe application log level does not guarantee lower-level loggers are also safe. Restrict read access, retention period, and searchability of the logging system.

### Post-Log Redaction Is Unreliable

Do not rely on a log processing pipeline to always mask data after the application emits it. Data may persist in console output, sidecars, buffers, exporters, APM tools, or intermediate storage before reaching the filter. **Data minimization at the log emission point** is the most important safeguard.

## 7. Practical Checklist

In a test LDAP server with synthetic data, run three scenarios: a normal `uid`; a `uid` containing `*`, parentheses, or `\`; and a query with no results. For each scenario, verify that search results match expected data and logs contain only allowlisted fields.

- [ ] Filters sent to the server are built using `LdapQueryBuilder`/`Filter`, with values escaped per RFC 4515.
- [ ] Logs contain no `uid`, email, password, bind DN, entry DN, result attributes, or real filter.
- [ ] Filter previews are built from placeholders/constants and are not used to execute queries.
- [ ] Logs distinguish `outcome=ok, count=0` from `outcome=failed`; scope and branch ID match configuration.
- [ ] Input scenarios containing newlines and parentheses do not produce forged log entries or leak input.
- [ ] Framework-level logs, exception handling, MDC, tracing, and exporters are also audited under the same policy.
- [ ] Log read permissions and retention period match the sensitivity of the metadata still recorded.

A safe Spring LDAP query requires **encoding the filter properly when sending to LDAP** and **logging a redacted description** when debugging. Keeping those two representations separate lets you investigate filter, scope, permission, or connection issues without accidentally turning your logging system into a store of sensitive directory data.
