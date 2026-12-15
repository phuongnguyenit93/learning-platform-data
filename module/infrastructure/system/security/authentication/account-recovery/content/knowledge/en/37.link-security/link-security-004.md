# Link leakage in logs — Leaking recovery links through logs

## 1. Why can a log line grant account recovery privilege?

In an account recovery flow, a link sent by email may contain a token that allows resetting a password or continuing a verification step. In a bearer-token-based design, whoever holds a valid token can exercise the privilege the token represents. Therefore, a URL containing a token is secret data, even when it looks like an ordinary web address.

The following example uses only a dummy value, not an active token:

```text
https://accounts.example.invalid/recovery/start?token=DEMO_SECRET_NOT_VALID
```

If this URL appears intact in access logs, read access to logs can become a path to obtain recovery credentials. Log viewers do not need access to the token database or the user's mailbox. They only need to read the secret before it expires or is used.

In the account recovery module, the impact depends on the token's scope: resetting a password, continuing MFA recovery, or allowing re-registration of authentication methods. An email verification token should not automatically have permission to delete MFA or register a new passkey. Log design must go hand in hand with properly scoping recovery privileges.

## 2. The URL's path and unintended copies

A request typically passes through multiple components before reaching a controller. Each component may create copies of data for operations.

```mermaid
flowchart LR
    U[Browser opens recovery link] --> E[CDN or WAF]
    E --> P[Gateway or reverse proxy]
    P --> A[Recovery application]
    E --> L[Logs and storage]
    P --> L
    A --> T[Traces and error reports]
    T --> L
    L --> X[Exports or support tickets]
```

The diagram is an illustrative model. Not every system stores URLs at all of the points above; risk arises wherever configuration actually collects that data.

| Collection point | Data prone to carrying tokens | Design remediation |
| --- | --- | --- |
| CDN, WAF, gateway | Request target, query string, blocked request records | Strip secrets before writing or exporting logs |
| Reverse proxy | Request line, original URI, headers | Choose safe fields for recovery routes |
| HTTP request logger | Query, body, cookies | Use an allowlist of loggable fields |
| Controller and service | Parameters, DTOs, token objects | Log only business outcomes and internal IDs |
| APM and distributed tracing | Full URL, span attributes, baggage | Normalize routes, do not put tokens into telemetry |
| Error tracker | Exceptions, breadcrumbs, request context | Scrub sensitive data before the SDK sends it |
| Email sending service | Message content, payloads, diagnostic responses | Do not log full messages or reset URLs |
| Pipelines and log stores | Raw events, dead-letter messages, backups | Limit collection and access rights for each copy |

Fixing the logger in Java does not fix access logs that the gateway already created earlier. Similarly, a filter at the central log store does not protect raw log files still sitting on servers or in ingestion queues.

## 3. Forms of leakage easily overlooked

### Query string, path, and request body

The parameter name is not always `token`. The secret can reside in `code`, `recoveryKey`, a URL nested inside a `redirect` field, or a path segment like `/recovery/DEMO_SECRET_NOT_VALID`.

Moving the token from query to path still leaves the secret in the request target. Switching to POST reduces appearance in URLs, but the body can still be logged by middleware, WAFs, or debug modes. Every change must evaluate the actual data each component collects.

In NGINX, `$request_uri` contains the original URI along with arguments. Therefore, an access log format using this variable can save tokens in the query. A path stripped of its query is also only suitable when the path itself does not contain a secret. [NGINX HTTP variables documentation](https://nginx.org/en/docs/http/ngx_http_core_module.html#variables).

### Exceptions and serialized objects

Statements that look purely diagnostic can still expose tokens:

```text
Unsafe:
  log("Recovery request: " + request)
  log("Invalid recovery URL: " + fullUrl)
  log("Email provider payload: " + messageBody)
  throw Error("Token expired: " + rawToken)
```

A DTO with a token field can end up in logs via `toString()`, a JSON serializer, or a method-parameter logging interceptor. A DEBUG-level log is still a credential store if it contains a real token; the log level does not change the sensitivity of the data.

### Headers and URLs logged in subsequent requests

A page containing a token can trigger requests to load images, call APIs, or navigate. Depending on the referrer policy and origin relationship, the `Referer` header may carry the source URL and be logged by the receiving server. A `no-referrer` policy instructs omitting this header; a policy that only shortens URLs cross-origin can still send the full URL for same-origin requests. [Referrer Policy specification](https://www.w3.org/TR/referrer-policy/).

Browser-side SDKs can also read the URL directly to create page-views or breadcrumbs. Blocking `Referer` does not stop an SDK from actively sending `location.href`.

## 4. Designing investigative events without credentials

The question to answer is: which request occurred, at which step, with what result? To answer it, the system usually does not need to store the presented secret itself.

OWASP lists access tokens, passwords, and session identifiers among data to avoid logging directly. For recovery links carrying access privilege, this principle leads to excluding tokens and tokenized URLs from operational events. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

The example schema below is a design choice for an account recovery service:

```json
{
  "event": "recovery_link_checked",
  "recovery_request_id": "f7ba3410-33c6-4a3c-8626-0378dac1790f",
  "route": "/recovery/start",
  "outcome": "EXPIRED",
  "trace_id": "server-generated-correlation-id"
}
```

`recovery_request_id` is generated independently on the server and used only for business correlation. It is not accepted by APIs as a substitute token. `route` is a known route, not the user-submitted URL. `outcome` belongs to a fixed set of values such as `ACCEPTED`, `INVALID`, `EXPIRED`, `REPLAYED`, containing no client-supplied error descriptions.

Logging detailed outcomes internally does not mean the public endpoint must return the same details. User-facing responses must consider the risk of disclosing account or token state.

### Java example: constraining data right at the audit interface

```java
import java.util.UUID;

public final class RecoveryAudit {
    private static final System.Logger LOGGER =
            System.getLogger(RecoveryAudit.class.getName());

    public enum Outcome {
        ACCEPTED, INVALID, EXPIRED, REPLAYED
    }

    private RecoveryAudit() {
    }

    public static void recordLinkCheck(
            UUID recoveryRequestId, Outcome outcome) {
        LOGGER.log(
                System.Logger.Level.INFO,
                "event=recovery_link_checked request_id={0} outcome={1}",
                recoveryRequestId,
                outcome);
    }
}
```

This interface accepts neither requests, URLs, nor raw tokens, so callers cannot accidentally introduce those objects into this event itself. This is only an illustrative audit portion; token verification, rate limiting, and session management belong to separate components.

The passed UUID must be an internal ID created for correlation. Do not parse a token into a UUID and rename it `recoveryRequestId`. Any ID usable to continue recovery must be treated as a credential.

When a token is invalid and cannot yet be mapped to a recovery request, the system can use an independent event ID instead of logging the input to search for later. For short codes or OTPs, avoid logging a simple hash and assuming it is safe: a small value space can be exhausted by brute force. An independent correlation ID usually meets investigative needs without storing traces derived from the secret.

## 5. Stripping data before the first storage point

Designing around an allowlist of loggable fields helps limit propagation when requests gain new parameters. For example, a recovery event only allows timestamp, event type, internal correlation ID, fixed route, and outcome. Remaining fields must not be automatically serialized into the event.

For dedicated recovery routes, you can choose to drop the entire query from access logs instead of trying to mask a few key names. If a route has a token in the path, map it to a fixed route name. Requests not matching a route also need a label like `UNMATCHED_RECOVERY_ROUTE` instead of defaulting to logging the entire incoming path.

One option for a gateway is to log normalized fields such as:

```text
method=GET
route=/recovery/start
status=200
duration_ms=18
request_id=server-generated-id
```

This is an illustrative schema, not a complete proxy configuration. Do not copy the original URI into another field like `original_url` or `debug_request` after stripping the query from the main field.

Pattern-based filters remain useful as a supplementary layer, but they have limits:

- Masking only `token=` misses other key names, paths, and nested JSON.
- Masking a single value can miss queries containing repeated keys.
- URL encoding or a nested URL inside a payload can alter representation.
- Truncating a few leading or trailing characters still reveals part of the secret and may be unnecessary.
- Masking in a dashboard only changes display if the raw record underneath remains intact.

If a recovery data processing path cannot parse the input, the safe logging choice is to drop that sensitive field and retain a categorized error code. Do not use the full raw data as a fallback log.

## 6. Reducing how long privileged URLs appear in the browser

Recovery pages should restrict tracking scripts, support widgets, and third-party resources. Related responses can use:

```http
Referrer-Policy: no-referrer
Cache-Control: no-store
```

`no-store` controls storage in HTTP caches; it does not instruct access loggers to stop recording requests. `no-referrer` controls source information in subsequent requests; it does not erase the URL from the initial request that already reached the gateway.

A design can exchange the token for a recovery session with narrow privileges, then redirect the user to a clean URL. However, the replacement session credential must also be excluded from logs, including cookies and headers. The session's privileges cover only the verified recovery step, not automatically becoming a full login session.

Do not reset passwords, delete MFA, or register passkeys merely on a GET to the link. Email scanners can open links before the user; opening the page must be distinguished from an intentional confirmation action. Token exchange and consumption designs must account for this case specifically.

Redirects or clearing queries with JavaScript help reduce future appearance but do not retract already-created log records. They supplement infrastructure data collection policies.

## 7. How far do token expiration and single-use limit damage?

OWASP recommends reset tokens have suitable randomness, limited lifetime, and be invalidated after use. These properties reduce the exploitation window when a token leaks. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

They do not prevent a log reader from racing to use the token before the account owner. The "single-use" condition must be enforced atomically: two concurrent requests must not both pass the check and both create recovery privileges.

Token expiration also does not mean a log incident is over. If the token was already exchanged for a still-valid recovery session, revoking only the token may not revoke that session. If recovery has already completed, passwords, authentication methods, and sessions created or changed within the relevant timeframe must be reviewed.

## 8. Scenario: the application masked tokens, yet the system still leaked

Suppose the development team only logged `recovery_request_id` in the Java service. However, the gateway still logged the full URI and an observability agent still sent the raw URL to traces. A support ticket later attached a log export containing the recovery link.

In this hypothetical scenario, fixing the service does not address the leak source. The design needs a unified data contract across gateway, APM, and support tools: what fields each receives, what fields each strips before saving, where data resides, and who may read it.

When a token is discovered in logs, a response sequence can include:

1. Stop new collection at record-creation points, including debug and trace modes.
2. Identify the timeframe, log sources, copies, and scope of affected recovery requests using internal IDs.
3. Invalidate still-valid tokens and related recovery sessions according to the system's mapping capabilities.
4. Review recovery actions and resulting sessions to decide on appropriate account recovery measures.
5. Restrict read, export, and sharing access on records containing secrets; handle copies per incident response and evidence-preservation procedures.

Do not paste real tokens into tickets to prove the incident. Evidence uses event IDs, timestamps, and masked patterns. Deleting all logs immediately may destroy evidence, while masking only the dashboard may leave credentials intact in storage.

## 9. Decisions to understand clearly

| Claim | Practical limitation |
| --- | --- |
| HTTPS already protects the link | Components terminating TLS still see the request and can log it |
| Only internal staff can read logs | Operational read access can still reach credentials |
| Logs are retained for only one day | A token still valid during part of that day can still be abused |
| Query has been removed | The token can be in the path, body, headers, or nested URLs |
| Only sampling a fraction of requests | Sampling reduces record volume; it does not make individual records safe |
| Log store is encrypted | Those authorized to decrypt or query can still read tokens |
| Original token has been revoked | Recovery sessions or resulting login sessions may require separate handling |

The goal of the design is to keep enough events to explain an account recovery attempt while preventing credentials from entering observability systems. Independent correlation IDs, normalized routes, and categorized outcomes achieve that goal without storing reusable links.