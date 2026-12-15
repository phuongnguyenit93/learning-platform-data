# Risks from Logs and Debugging

In an authentication system, **password hashing** reduces the impact if a database storing password hashes is stolen. However, this mechanism **cannot protect passwords in places where the application inadvertently records them before hashing or during verification**. Logs, traces, debugging tools, and error reports can create copies of authentication data outside the accounts database, with completely different access permissions and retention periods.

This lesson belongs to the **Threat Model** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The focus is on identifying leak paths through observability and debugging, determining their consequences for offline guessing resistance, and designing logs sufficient for operations while still protecting login, password reset, and hash upgrade flows.

## 1. Why Are Logs and Debugging in the Threat Model?

Consider a service using Argon2id, generating random salts, and storing only hash strings in the `users` table. While handling a login request, a developer adds a debug line:

```python
# UNSAFE example — solely for identifying a design flaw.
logger.debug("Login payload: %s", request.json)
```

If the request body contains `{"email": "a@example.test", "password": "SecretPassword!"}`, the plaintext password now appears in the logging system. Even though the database hash is strong, anyone reading that log record can use the password immediately without needing to attack Argon2id. If logs are shipped to an external monitoring service, stored in backups, or downloaded for investigation, the number of places requiring protection grows even further.

**Assets to protect** are not limited to the hash table, but include: plaintext passwords during processing, stored hashes and salts, peppers if used, password reset tokens, session cookies, bearer tokens, OTP codes, and data linking authentication activity to an individual. Trust boundaries appear whenever data moves from the login business flow to a logging framework, log-collection agent, centralized observability system, customer support tool, or an investigator's machine.

```mermaid
flowchart LR
    A[Browser / app] -->|Password over TLS| B[Login API]
    B -->|Verify| C[Password hashing library]
    C <-->|Read hash and salt| D[(Database)]
    B -.->|Operational events| E[Logger / tracing / APM]
    E --> F[(Centralized log store)]
    F --> G[Dashboard / alerts / exports]
```

The dashed line represents the **observability channel**: this channel should receive **curated events**, never copies of passwords, request payloads, or hashes. A security incident can happen right at this boundary, even when TLS connections, hashing algorithms, and the database are all well configured.

## 2. What Data Must Never Enter Logs?

| Data | What happens if it leaks into logs? | Handling principle |
| --- | --- | --- |
| **Plaintext passwords**, old/new passwords, secret recovery answers | Can be used directly to log in, and compromise accounts on other services if reused | Never log at any level, even in test environments using real data |
| **Password reset tokens**, reset links with tokens, OTP codes, magic links | Log readers can take over password resets or bypass verification while valid | Never log tokens or full URLs containing tokens; log issuance/usage events as metadata only |
| **Session cookies, bearer tokens, `Authorization` headers, API keys** | Allows session hijacking without knowing the password | Never log raw headers/cookie sets; configure stripping in middleware, proxies, and APM |
| **Pepper, secret keys, authentication config keys** | Breaks the additional defensive layer; can affect many accounts simultaneously | Retrieve only from secret management; never put into logs or debug snapshots |
| **Password hashes, even when salted** | Can be copied to another machine for offline guessing; exposes format and parameters | Treat hash strings as sensitive data; never log before/after rehash values or full account records |
| **Email, username, IP, user-agent, and device identifiers** | Can expose personal data, enable activity correlation and account enumeration | Log only fields genuinely needed; use internal reference IDs and appropriate retention policies |
| **Tracebacks, local variables, heap dumps, SQL queries with bound parameters** | Can inadvertently contain all of the data above | Disable sensitive data capture; control error reports and dump access permissions |

**Salts are not secret**: password hashing algorithms typically store the salt inside the hash string. Yet that does not permit putting **the entire hash** into logs. Per-record salts curb precomputed lookup tables, while anyone holding both hash and salt can still test passwords offline by running Argon2id, bcrypt, scrypt, or PBKDF2 with the matching parameters. Moreover, logs containing hashes multiply the copies needing protection and may preserve old hashes after an account changes its password.

Key distinction: **leaked passwords or tokens** allow direct use; **leaked hashes** create an offline guessing opportunity; **leaked peppers** break the assumption that the supplemental secret is isolated from hash data. Incident response must match the type of exposed data.

## 3. Common Leak Paths

### 3.1. Middleware Logging Full Requests and Responses

Some request loggers automatically record URLs, query strings, headers, bodies, or responses on HTTP errors. For `/login`, `/change-password`, `/reset-password`, or `/token` endpoints, these fields can carry passwords, access tokens, refresh tokens, or recovery tokens. Neither `POST` nor HTTPS prevents the **server** from logging request contents after TLS termination.

Risk also appears in reverse proxies, API gateways, WAFs, service meshes, or HTTP traffic capture tools. For example, a reset token placed in a query string may be recorded in access logs, browser history, web analytics, or `Referer` headers when a page loads external resources. Therefore, proactively decide where tokens are passed and how they are excluded from telemetry, rather than configuring only the application logger.

### 3.2. Debug Mode and Verbose Error Reporting

Developers may turn on `DEBUG`, log an entire `user` object, print a `password` variable while debugging verification failures, or let exceptions display arguments passed into functions. Some error-reporting systems also automatically capture **local variables**, HTTP requests, environment variables, breadcrumbs, and memory snapshots. Incidents often happen when development debug settings are pushed to staging or production, or when operators turn them on temporarily and forget to turn them off.

Verification failures caused by malformed hashes, legacy algorithms, or database errors can be diagnosed via **internal error codes**, error class names, and correlation IDs. There is no need to print the submitted password, the stored hash, or the full user record. Internal error logs may carry more operational detail than client responses, yet still must filter out secrets.

### 3.3. ORMs, SQL Queries, and Hash Upgrade Events

When SQL debugging or pre-save object logging is enabled, statements and parameters may include `password_hash` or profile update payloads. In particular, the **rehash** step after a valid login produces two hash strings: old and new. Logging `before/after` leaves an extra copy of sensitive data in logs even after the database update succeeds.

Appropriate logging records an event like `auth.password_hash_upgraded`, an account reference ID, old/new algorithm or policy version when genuinely needed for tracking, and the execution outcome. **Never** record the hash value, salt, pepper, or the password used to compute the hash.

### 3.4. Tracing, APM, Analytics, Customer Support, and CI/CD

Distributed tracing can attach span attributes from headers, query strings, or error messages. APM and error-reporting agents may automatically extract request bodies; analytics tools may receive form-submit events. UI screenshots, session replay, and support systems sometimes capture input fields. CI/CD pipelines can print environment variables, integration commands containing secrets, or test data pulled from staging.

These are **independent storage locations**, potentially operated by third-party vendors, with different retention and access policies than the primary application. Deleting data in the application database does not automatically remove content already copied into logs, dashboards, alert emails, tickets, exports, or their backups.

### 3.5. Log Injection and Tampering with Investigations

If user-controlled data such as usernames or headers is logged directly, an attacker can inject newlines, strings mimicking system records, or structures that confuse dashboards. This can pollute alerts, conceal password-guessing bursts, or mislead investigators. Structured logging, proper string escaping, validating correlation ID formats, and never concatenating raw input into log lines reduce this risk.

## 4. Scenario Analysis Under the Threat Model

For each flow, ask: **Who controls the input? Which boundaries does data cross? Who can read the output? How long until records are deleted? If logs are exposed, what can an attacker do?**

| Scenario | Attacker capability | Assets potentially exposed | Typical consequence |
| --- | --- | --- | --- |
| Centralized logs read via compromised support account | Query and export authentication records | Passwords/OTPs/tokens if logged | Direct account takeover, possibly without breaking any hash |
| Read access obtained to bucket holding log exports or backups | Download historical data | Hashes, account info, old sessions | Offline guessing on recorded hashes; widens incident scope |
| Sending error-inducing requests to auth endpoints | Controls headers, body, or input parameters | Data captured into exception/debug dumps by framework | Causes the app itself to log secrets, flood logs, or tamper with traces |
| Access to third-party observability dashboard | Search events and traces | Reset URLs, session tokens, PII | Crosses application trust boundary, further shared via exports |
| Viewing algorithm/hash upgrade logs | Read debug output from password pipeline | Old and new hashes, parameters | Offline guessing even after DB records were upgraded |

Not every scenario carries equal severity. Risk depends on **what data actually appears**, read-permission scope, retention period, number of affected users, how the logging service is secured, and whether exposed data can be used before invalidation. Still, never treat the logging system as an unconditionally trusted zone: operations accounts, integration tokens, analysis machines, and vendors can all be compromised.

## 5. Designing Safe Logs for Authentication Flows

The operational goal remains knowing how many logins succeeded/failed, verification latency, rate-limit status, hash library errors, and hash migration progress. This visibility **does not require** logging secrets. Define an explicit allowlist of events and permitted fields up front.

### 5.1. Allowlist Logging Instead of Object Dumping

The minimal Python example below illustrates the difference between dumping an entire request and constructing an authentication event with fixed fields:

```python
import json
import logging

logger = logging.getLogger("security.auth")


# UNSAFE: request_body may contain password, OTP, token...
def bad_login_logging(request_body: dict) -> None:
    logger.debug("Login request: %r", request_body)


# APPROPRIATE APPROACH: accept only server-controlled metadata.
def audit_login(
    *,
    request_id: str,
    account_ref: str | None,
    success: bool,
) -> None:
    record = {
        "event": "auth.login",
        "result": "success" if success else "denied",
        "request_id": request_id,
        "account_ref": account_ref,
    }
    logger.info("%s", json.dumps(record, ensure_ascii=False))


# Example call site:
# success = password_hasher.verify(stored_hash, supplied_password)
# audit_login(request_id=server_request_id,
#             account_ref=internal_account_id, success=success)
```

In the example, `request_id` should be **server-generated or format-validated**, `account_ref` is a **minimally disclosing internal reference**, and `success` is the outcome determined by the authentication flow. The logging function constructs a new object from exactly three permitted values; it never receives `request_body`, `supplied_password`, `stored_hash`, exceptions carrying local variables, or the request object. JSON escaping prevents newlines inside valid strings from forging log structure; in production systems, use a structured logger and a unified event schema.

The example illustrates only the **logging channel**; it does not implement full password verification or error handling. With Argon2id, bcrypt, scrypt, or PBKDF2, verification must use the library's API, while logging receives only post-processing outcomes. Never take raw exception messages to populate event fields without controlling their contents.

### 5.2. Rules per Component Group

1. **APIs and middleware:** exclude bodies of login/password-reset endpoints, authorization headers, cookies, secrets in query strings, and token-bearing responses. Even on other endpoints, enable body logging only with clear data classification and approved justification.
2. **Hashing libraries and database layer:** never log `password` parameters, `password_hash` strings, salt/pepper values, or SQL statements with bind values containing them. Log error codes, aggregated processing times, `rehash_needed`, or policy versions if needed.
3. **Tracing/APM/error reporting:** configure sensitive data scrubbing **at collection time**, including local variables, breadcrumbs, headers, form fields, snapshots, and session replay. Verify filters on each SDK and proxy; never assume they all share one configuration.
4. **Environments and configuration:** disable interactive debugging and verbose request details by default in production; temporary debug logging requires proper authorization, an expiration window, and change history. Use synthetic data when reproducing bugs.
5. **Log storage and access rights:** enforce need-to-know permissions, strong authentication, encryption in transit and at rest, bounded retention, audit logs for search/export actions, and backup management. Some systems require protections against altering or deleting audit trails.

**Redaction/masking is a supplemental defense**, not the primary control. Filters matching only the keyword `password` easily miss `pwd`, `newPassword`, nested arrays, headers, encoded URLs, binary payloads, or secrets inside exception messages. With allowlist logging, unspecified fields never appear in the first place; output filters remain helpful to catch mistakes at other layers.

### 5.3. Events That Can Be Logged Usefully

| Event | Appropriate operational info | Information to avoid |
| --- | --- | --- |
| `auth.login` | Overall outcome, request ID, account reference where appropriate, applied rate-limit policy | Passwords, authorization headers, session tokens, request body |
| `auth.password_reset_requested` | Event code, timestamp, generic notification delivery status | Reset tokens, full URLs, verification codes, raw contact addresses if unnecessary |
| `auth.password_changed` | Event code, account reference, password-change outcome | Old/new passwords, old/new hashes |
| `auth.password_hash_upgraded` | Before/after policy version, update status, aggregate counts | Salt, hash, pepper, password used for rehashing |
| `auth.hash_verify_error` | Standardized error code, controlled error category, request ID | Stack traces with local variables, function arguments, corrupted hash strings, or passwords |

Logging too little blinds detection of password guessing; logging too much creates another data leak source. Therefore, events should support **detecting bulk login failures, blocking online guessing, monitoring latency, and tracking hash migration progress**, while avoiding collection of unnecessary secrets and personal data.

## 6. Prevention, Detection, and Response When a Leak Occurs

### Before Deployment

- Trace data paths across login forms, APIs, middleware, error handlers, tracing, databases, queues, and telemetry providers. Find everywhere that might automatically capture bodies, headers, exceptions, or local variables.
- Use **synthetic accounts and dummy passwords** to trigger success, failure, malformed hash, password change, reset, and rehash branches. Verify dummy passwords/tokens **never appear** in application logs, proxies, APM, or dashboards; avoid running tests with real user data.
- Review log-level settings, debug mode, session replay, sampling, retention, export capabilities, and access permissions. For staging environments holding real data, apply production-equivalent protections.
- Establish automated checks using predefined dummy sentinel values. Test results should report only the field type and leak location, never printing the discovered value back into reports.

### When Signs of Data Exposure Are Detected

1. **Stop new leaks:** turn off or fix the source recording sensitive data and check logs at related layers; preserve necessary evidence in restricted-access storage.
2. **Determine scope:** type of data exposed, affected accounts, time window, downstream systems receiving copies, and who accessed or exported them. Never copy secrets into tickets or chat channels during investigation.
3. **Act by secret type:** session or reset tokens may require revocation/invalidation; plaintext passwords may require forced resets and reuse risk assessment; exposed hashes must be treated as an offline-guessing incident; exposed peppers require rotation per a safe plan. You cannot simply change salts to render already-leaked hashes harmless.
4. **Reduce and purge copies:** locate raw logs, search indexes, caches, exports, backups, alerts, traces, and third-party services. Delete or restrict per incident procedures and evidence-retention obligations; confirm retention and remediation across every location.
5. **Long-term remediation:** add regression tests for the condition that caused the leak, restrict log view/export permissions, harden SDK defaults, and standardize safe event schemas.

Even after deleting logs containing hashes, you cannot assume all downloaded copies have disappeared. Argon2id with per-record salts and proper cost slows guessing, **yet does not guarantee weak passwords will not be found**. Incident assessment must therefore combine hash policy, password strength, and potential exposure of supplemental data; in severe cases, require resets and invalidate sessions.

## 7. Case Exercise and Verification Criteria

**Scenario.** A service already uses Argon2id. When an account fails to log in, middleware logs `request.body` at DEBUG level; APM sends exception reports with local variables; SQL debugging was enabled while troubleshooting a hash-upgrade bug. Logs are retained for 30 days, with read access granted to a support team and a monitoring vendor.

Analyze in sequence:

1. **Identify leak points:** middleware can record plaintext passwords; APM can retain `password` and `stored_hash` variables; SQL debugging can log old/new hashes or query parameters. The `users` table is not the sole risk surface.
2. **Map consequences:** passwords in request logs allow immediate use; hashes in SQL/APM can be guessed offline; tokens/sessions in headers, if logged alongside, can be used directly. Read permissions held by support and the vendor become part of the threat model.
3. **Propose fixes:** replace body logging with allowlisted login events; disable APM sensitive variable capture; drop bind values on queries carrying hashes; audit proxy/gateway logs and set appropriate retention and access controls.
4. **Verify:** run synthetic requests with a sentinel password and sentinel token, deliberately trigger errors, and inspect all collection channels without printing the sentinels into test reports. Ensure sufficient events remain to measure errors and detect bulk password guessing.

A design meets its goals when it can answer the following questions:

- Does any channel automatically store request bodies, headers, token-bearing URLs, error details, local variables, or hash strings?
- Are login logs built from an allowlist of fields, with controlled values and explicit retention limits?
- Can anyone with log read or export permissions obtain passwords, tokens, peppers, or hashes for offline guessing?
- Can debug mode or observability tools be enabled in production while bypassing data filtering policies?
- Do safe log tests using synthetic data and an incident response plan tailored by **exposed data type** exist?

**Core message:** secure password storage means protecting the **entire lifecycle** of authentication data, from the moment a user enters it through verification and hash upgrades. Password hashing defends against exploitation of stored hash data; logging and debugging systems must be designed not to create a side door exposing plaintext passwords, tokens, or unintended hash copies.
