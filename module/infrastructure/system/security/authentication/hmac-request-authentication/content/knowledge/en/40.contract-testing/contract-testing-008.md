# Cross-language fixture: HMAC contract test data across multiple languages

## 1. Why does HMAC need cross-language fixtures?

In HTTP request authentication using **HMAC with a shared secret**, the client signs a **canonical request** and the server reconstructs the exact same byte sequence to verify the signature. One side may be written in Java/Spring Security while the other uses Python, Node.js, Go, or another SDK. Both sides may implement HMAC-SHA256 accurately yet produce different signatures due to subtle discrepancies in URI normalization, headers, body handling, or string encoding.

A **cross-language fixture** is a set of standardized inputs and fixed expected outputs (*golden vectors*) enabling multiple implementations to cross-check one another. It answers the question: **Given the same secret, method, raw request target, headers, body, and canonicalization contract, do all languages produce the exact same byte sequence and signature?**

This lesson belongs to the **Contract testing** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The overarching scope is HTTP request authentication with HMAC, covering method, URI, headers, body, timestamp/nonce anti-replay, key rotation, and proxy/gateway traversal. HMAC proves the integrity of signed data and possession of the secret under the system's trust model; **authorization** remains a separate verification step after authentication.

After this lesson, learners will be able to:

1. Define language-neutral fixtures specifying **input bytes**, **canonical bytes**, body hash, and expected signature.
2. Verify the same golden vector across Java, Python, and Node.js without depending on each runtime's internal string representation.
3. Build positive/negative variants to catch discrepancies in headers, URIs, bodies, timestamps, nonces, and secret/key versions.
4. Combine pure cryptographic tests with end-to-end HTTP tests through gateways and authentication filters.
5. Detect arbitrarily updated fixtures or two implementations sharing the same buggy rule.

## 2. Freezing the signing contract before creating fixtures

**HMAC-SHA256 operates only on bytes; it does not understand HTTP.** Consequently, the HMAC algorithm itself does not dictate how to extract `request URI`, normalize headers, or hash JSON. The following rules form an **illustrative `HMAC-V1` contract for this lesson**, not a universal standard applicable to every API. In real projects, fixtures must reflect the exact contract agreed upon by client and server.

| Component | `HMAC-V1` contract used for the fixture |
|---|---|
| Secret | Decode the `secretBase64` field into bytes; do not use the literal Base64 string as the secret. Test key only, never a production key. |
| Method | `POST`, ASCII uppercase; do not alter casing during signing. |
| Request target | Raw path and raw query string: `/v1/orders?currency=VND&orderId=42`. Preserve query order, `%` signs, and percent-encoding; do not decode and re-encode. |
| Signed headers | Exactly four headers: `content-type`, `x-client-id`, `x-nonce`, `x-timestamp`. Each must appear exactly once. |
| Header names | Compare ASCII case-insensitively; convert to lowercase and sort ascending by name. |
| Header values | Preserve internal case and whitespace; strip only `SP` (`0x20`) and `HTAB` (`0x09`) at **both ends**. Do not use trim functions covering a broader character set than this rule. |
| Invalid headers | Reject invalid header names, CR/LF in values, or missing/duplicate signed headers. Never arbitrarily pick the first or last duplicate value. |
| Body | SHA-256 of **actual body bytes**, output as lowercase hex. Do not parse and re-serialize JSON to compute the hash. |
| Canonical text | UTF-8, joined with LF (`\n`), **no trailing LF after the last line**, no UTF-8 BOM. |
| Signature | `HMAC-SHA256(secretBytes, canonicalBytes)`; output as 64 lowercase hex characters. The HTTP header takes the form `X-Signature: v1=<signatureHex>`. |

The canonical request consists of lines in this order:

```text
HMAC-V1
<HTTP_METHOD>
<RAW_PATH_AND_QUERY>
content-type:<normalized-value>
x-client-id:<normalized-value>
x-nonce:<normalized-value>
x-timestamp:<normalized-value>
body-sha256:<lowercase-hex-sha256-of-body-bytes>
```

`<...>` here are purely explanatory placeholders. **Do not** add a trailing blank line, and do not include `<` or `>` characters in the real canonical request. `X-Signature` is not signed directly; the contract version is bound by the first line `HMAC-V1`. In real systems, additionally define handling for the signed-header list, key identifier, scheme, host, port, method overrides, and any routing or identity fields that affect security.

## 3. Golden fixture with concrete byte data

The fixture below contains a JSON payload with Vietnamese text `cà phê` to catch UTF-8 bugs. `bodyBase64` ensures testing the exact **48 UTF-8 bytes**, even when editors, runtimes, or HTTP clients differ on newline handling. `headers` is stored as an **array of name/value entries**, because this structure can also model duplicate headers or differing casing; a JSON object cannot safely represent those cases.

The content can be copied verbatim into a test resource file per language, e.g., `src/test/resources/contracts/hmac-v1-post-order.json`. This is solely an **example path in an exercise implementation project**; the current Knowledge lesson supplies the fixture inline in Markdown.

```json
{
  "schemaVersion": "cross-language-hmac-fixture-1",
  "id": "post-order-utf8-001",
  "canonicalVersion": "HMAC-V1",
  "algorithm": "HmacSHA256",
  "secretBase64": "dGVzdC1zZWNyZXQtMjAyNi1vbmx5",
  "method": "POST",
  "rawRequestTarget": "/v1/orders?currency=VND&orderId=42",
  "headers": [
    { "name": "Content-Type", "value": "application/json; charset=utf-8" },
    { "name": "X-Client-Id", "value": "client-demo" },
    { "name": "X-Nonce", "value": "nonce-0001" },
    { "name": "X-Timestamp", "value": "1735689600" }
  ],
  "signedHeaders": [
    "content-type",
    "x-client-id",
    "x-nonce",
    "x-timestamp"
  ],
  "bodyBase64": "eyJvcmRlcklkIjo0MiwiaXRlbSI6ImPDoCBwaMOqIiwiYW1vdW50IjoxNTAwMDB9",
  "expected": {
    "bodyLengthBytes": 48,
    "bodySha256Hex": "c1676be6f2118d970438930362965718a9cd0ab79c81a7b7130a0174a310769d",
    "canonicalLengthBytes": 235,
    "canonicalUtf8Base64": "SE1BQy1WMQpQT1NUCi92MS9vcmRlcnM/Y3VycmVuY3k9Vk5EJm9yZGVySWQ9NDIKY29udGVudC10eXBlOmFwcGxpY2F0aW9uL2pzb247IGNoYXJzZXQ9dXRmLTgKeC1jbGllbnQtaWQ6Y2xpZW50LWRlbW8KeC1ub25jZTpub25jZS0wMDAxCngtdGltZXN0YW1wOjE3MzU2ODk2MDAKYm9keS1zaGEyNTY6YzE2NzZiZTZmMjExOGQ5NzA0Mzg5MzAzNjI5NjU3MThhOWNkMGFiNzljODFhN2I3MTMwYTAxNzRhMzEwNzY5ZA==",
    "canonicalSha256Hex": "423321db345da1b5cf70dc9bdb32f8af84abd66e84c7ec4426830cfde9bc25f4",
    "signatureHex": "aa34741a22119dfe8e95109cccc3b2b3b11ca01a1702f6c8c21b561722cccf4a"
  }
}
```

`secretBase64` corresponds to the UTF-8 bytes of the test string `test-secret-2026-only`; this secret is **intentionally public in the fixture** and must never be used for real requests. `X-Timestamp: 1735689600` is **00:00:00 UTC on 2025-01-01**. It is fixed so the signature does not change over time; when testing a verifier that enforces freshness, simulate the server clock at this instant or create a separate dynamic fixture. Never send this fixture verbatim to a production API expecting the timestamp check to succeed.

Decoded canonical bytes of the fixture:

```text
HMAC-V1
POST
/v1/orders?currency=VND&orderId=42
content-type:application/json; charset=utf-8
x-client-id:client-demo
x-nonce:nonce-0001
x-timestamp:1735689600
body-sha256:c1676be6f2118d970438930362965718a9cd0ab79c81a7b7130a0174a310769d
```

The lines above are joined with LF, with no trailing LF. The test invariants to verify are:

```text
bodyBytes       = Base64Decode(bodyBase64)
bodySha256Hex   = lowerHex(SHA256(bodyBytes))
canonicalBytes  = UTF8(join(lines, LF))
canonicalHash   = lowerHex(SHA256(canonicalBytes))
signatureHex    = lowerHex(HMAC_SHA256(Base64Decode(secretBase64), canonicalBytes))
```

Verification should proceed in order: **body bytes → body hash → canonical bytes → canonical hash → HMAC**. Comparing only the final signature makes it hard to tell whether a bug lies in URI, encoding, newlines, headers, or the secret.

## 4. Consumer test in Java (JUnit 5 and Jackson)

The example below reads the JSON fixture from test resources, constructs the canonical request in Java, and compares **step by step** against the golden vector. It uses JDK 17+ (`HexFormat`), JUnit 5, and Jackson; this is an **independent** signer for compatibility testing, not calling the server's signing function under test directly.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HexFormat;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

import static org.junit.jupiter.api.Assertions.*;

class HmacCrossLanguageFixtureTest {
    static String hex(byte[] bytes) {
        return HexFormat.of().formatHex(bytes);
    }

    static String sha256Hex(byte[] bytes) throws Exception {
        return hex(MessageDigest.getInstance("SHA-256").digest(bytes));
    }

    // Contract strips only ASCII SP and HTAB at both ends.
    static String stripOws(String value) {
        int begin = 0, end = value.length();
        while (begin < end && (value.charAt(begin) == ' '
                || value.charAt(begin) == '\t')) begin++;
        while (end > begin && (value.charAt(end - 1) == ' '
                || value.charAt(end - 1) == '\t')) end--;
        return value.substring(begin, end);
    }

    @Test
    void javaMustMatchSharedGoldenVector() throws Exception {
        try (InputStream stream = getClass().getResourceAsStream(
                "/contracts/hmac-v1-post-order.json")) {
            assertNotNull(stream, "Fixture JSON must reside in test resources");
            JsonNode f = new ObjectMapper().readTree(stream);
            JsonNode expected = f.get("expected");

            byte[] key = Base64.getDecoder().decode(f.get("secretBase64").asText());
            byte[] body = Base64.getDecoder().decode(f.get("bodyBase64").asText());
            String bodyHash = sha256Hex(body);
            assertEquals(expected.get("bodyLengthBytes").asInt(), body.length);
            assertEquals(expected.get("bodySha256Hex").asText(), bodyHash);

            Set<String> signed = new TreeSet<>();
            for (JsonNode item : f.get("signedHeaders")) {
                String name = item.asText();
                assertTrue(signed.add(name), "Duplicate signed header name");
            }

            Map<String, String> headerValues = new HashMap<>();
            for (JsonNode header : f.get("headers")) {
                String name = header.get("name").asText()
                        .toLowerCase(Locale.ROOT);
                if (!signed.contains(name)) continue;
                String value = stripOws(header.get("value").asText());
                assertFalse(value.contains("\r") || value.contains("\n"));
                assertNull(headerValues.putIfAbsent(name, value),
                        "Duplicate signed header: " + name);
            }
            assertEquals(signed, headerValues.keySet(),
                    "Missing one or more signed headers");

            var lines = new ArrayList<String>();
            lines.add(f.get("canonicalVersion").asText());
            lines.add(f.get("method").asText());
            lines.add(f.get("rawRequestTarget").asText());
            for (String name : signed) {
                lines.add(name + ":" + headerValues.get(name));
            }
            lines.add("body-sha256:" + bodyHash);
            byte[] canonical = String.join("\n", lines)
                    .getBytes(StandardCharsets.UTF_8);

            assertEquals(expected.get("canonicalLengthBytes").asInt(),
                    canonical.length);
            assertEquals(expected.get("canonicalUtf8Base64").asText(),
                    Base64.getEncoder().encodeToString(canonical));
            assertEquals(expected.get("canonicalSha256Hex").asText(),
                    sha256Hex(canonical));

            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(key, "HmacSHA256"));
            assertEquals(expected.get("signatureHex").asText(),
                    hex(mac.doFinal(canonical)));
        }
    }
}
```

In production code, the parser must validate more strictly: header names must be valid per HTTP, `signedHeaders` must match the allowlist and be lowercase, `method`/request target must obey the contract, and duplicate headers must be forbidden even if an HTTP library already normalized structures. The test above intentionally stays scoped to illustrating comparison against a valid golden vector.

## 5. Consumer test in Python (pytest)

The Python example uses the standard library and `pytest`, reading the exact same JSON fixture. A common pitfall is that `hashlib.sha256()` must receive **Base64-decoded `bytes`**, not the JSON string; `hmac.new()` must likewise receive decoded secret bytes.

```python
import base64
import copy
import hashlib
import hmac
import json
from pathlib import Path


FIXTURE = Path("src/test/resources/contracts/hmac-v1-post-order.json")


def build_canonical(fixture):
    body = base64.b64decode(fixture["bodyBase64"], validate=True)
    body_hash = hashlib.sha256(body).hexdigest()
    signed = sorted(fixture["signedHeaders"])
    values = {}

    for header in fixture["headers"]:
        name = header["name"].lower()  # ASCII header name per HTTP
        if name not in signed:
            continue
        if name in values:
            raise ValueError(f"Duplicate signed header: {name}")
        value = header["value"].strip(" \t")  # SP and HTAB only
        if "\r" in value or "\n" in value:
            raise ValueError("CR/LF in signed header")
        values[name] = value

    if set(values) != set(signed):
        raise ValueError("Missing signed header")

    lines = [
        fixture["canonicalVersion"],
        fixture["method"],
        fixture["rawRequestTarget"],
        *(f"{name}:{values[name]}" for name in signed),
        f"body-sha256:{body_hash}",
    ]
    return body, body_hash, "\n".join(lines).encode("utf-8")


def sign(fixture, canonical):
    key = base64.b64decode(fixture["secretBase64"], validate=True)
    return hmac.new(key, canonical, hashlib.sha256).hexdigest()


def test_python_matches_shared_golden_vector():
    f = json.loads(FIXTURE.read_text(encoding="utf-8"))
    body, body_hash, canonical = build_canonical(f)
    expected = f["expected"]

    assert len(body) == expected["bodyLengthBytes"]
    assert body_hash == expected["bodySha256Hex"]
    assert len(canonical) == expected["canonicalLengthBytes"]
    assert base64.b64encode(canonical).decode("ascii") == \
        expected["canonicalUtf8Base64"]
    assert hashlib.sha256(canonical).hexdigest() == \
        expected["canonicalSha256Hex"]
    assert sign(f, canonical) == expected["signatureHex"]


def test_signed_header_mutation_invalidates_old_signature():
    f = json.loads(FIXTURE.read_text(encoding="utf-8"))
    mutated = copy.deepcopy(f)
    mutated["headers"][0]["value"] = "application/json; charset=UTF-8"

    _, _, changed_canonical = build_canonical(mutated)
    changed_signature = sign(mutated, changed_canonical)
    assert changed_signature == (
        "6081011b5eb7d781354cc2063afb199a134385331f60572799ee900bb58ff39b"
    )
    assert not hmac.compare_digest(
        bytes.fromhex(changed_signature),
        bytes.fromhex(f["expected"]["signatureHex"]),
    )


def test_header_name_case_and_outer_ows_are_equivalent():
    f = json.loads(FIXTURE.read_text(encoding="utf-8"))
    mutated = copy.deepcopy(f)
    mutated["headers"][0]["name"] = "CONTENT-TYPE"
    mutated["headers"][0]["value"] = (
        " \tapplication/json; charset=utf-8\t "
    )
    _, _, canonical = build_canonical(mutated)
    assert sign(mutated, canonical) == f["expected"]["signatureHex"]
```

In the negative test, the **valid signature for the altered request** is `6081011b...58ff39b`, which differs from the published original signature `aa34741a...2cccf4a`. A verifier receiving the altered request carrying the **original signature** must reject it; never re-sign the request when constructing a tampering test case. This test verifies cryptographic divergence; checking HTTP status and side effects requires separate verifier/integration tests.

## 6. Consumer test in Node.js (node:test)

Node.js uses `Buffer` and `node:crypto`; avoid mixing JavaScript strings (UTF-16) with signed bytes. The example below illustrates a third consumer against the same fixture without external HMAC libraries.

```javascript
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash, createHmac } from 'node:crypto';
import { readFileSync } from 'node:fs';

const f = JSON.parse(readFileSync(
  'src/test/resources/contracts/hmac-v1-post-order.json', 'utf8'
));

test('Node matches the same HMAC golden vector', () => {
  const key = Buffer.from(f.secretBase64, 'base64');
  const body = Buffer.from(f.bodyBase64, 'base64');
  const bodyHash = createHash('sha256').update(body).digest('hex');
  const signed = [...f.signedHeaders].sort();
  const values = new Map();

  for (const header of f.headers) {
    const name = header.name.toLowerCase();
    if (!signed.includes(name)) continue;
    if (values.has(name)) throw new Error(`Duplicate signed header: ${name}`);
    const value = header.value.replace(/^[ \t]+|[ \t]+$/g, '');
    if (/[\r\n]/.test(value)) throw new Error('CR/LF in signed header');
    values.set(name, value);
  }
  if (values.size !== signed.length || signed.some(n => !values.has(n))) {
    throw new Error('Missing signed header');
  }

  const lines = [
    f.canonicalVersion,
    f.method,
    f.rawRequestTarget,
    ...signed.map(name => `${name}:${values.get(name)}`),
    `body-sha256:${bodyHash}`,
  ];
  const canonical = Buffer.from(lines.join('\n'), 'utf8');
  const canonicalHash = createHash('sha256').update(canonical).digest('hex');
  const signature = createHmac('sha256', key).update(canonical).digest('hex');

  assert.equal(body.length, f.expected.bodyLengthBytes);
  assert.equal(bodyHash, f.expected.bodySha256Hex);
  assert.equal(canonical.length, f.expected.canonicalLengthBytes);
  assert.equal(canonical.toString('base64'), f.expected.canonicalUtf8Base64);
  assert.equal(canonicalHash, f.expected.canonicalSha256Hex);
  assert.equal(signature, f.expected.signatureHex);
});
```

In real verifier code, avoid comparing secret signatures with `==`/`===`; validate syntax, decode the signature, and use constant-time comparison (`MessageDigest.isEqual` in Java, `hmac.compare_digest` in Python, `timingSafeEqual` on equal-length `Buffer`s in Node.js). `assertEquals`/`assert.equal` here are strictly for comparing **public golden outputs** in contract tests.

## 7. Fixture matrix to share between client and server

A passing vector is only the starting point. A practical fixture suite should include multiple independent cases with `id`, `baseFixtureId`, `mutation`, `expectedCanonicalSha256Hex`/`expectedSignatureHex` where signing output is meaningful, and `expectedVerifierResult`. **Do not** assign expected signatures to requests that must be rejected before canonicalization (e.g., missing mandatory headers).

| Fixture or mutation | Pure cryptographic test expectation | HTTP verifier expectation |
|---|---|---|
| Baseline `post-order-utf8-001` | Body hash, canonical bytes, and HMAC match golden vector. | Accept when key is active, clock is fixed, and nonce is unused. |
| Alter `Content-Type` after signing, keeping original signature | New canonical bytes and HMAC differ from original vector. | Reject due to signature mismatch. |
| Change **header name** casing of `Content-Type` and add outer OWS | Canonical bytes remain identical to original vector per `HMAC-V1`. | Accept if all other conditions are valid. |
| Change `charset=utf-8` to `charset=UTF-8` | Canonical bytes differ because header **values** are case-sensitive strings. | Reject if original signature is kept. |
| Swap order of two query parameters | Raw request target and canonical bytes differ. | Reject if original signature is kept; never auto-sort unless contract permits. |
| Alter bytes of `à` in body, keeping original signature | Body SHA-256 and HMAC change. | Reject; do not execute business logic. |
| Semantically identical JSON with differing whitespace or key order | Body bytes differ even if parsed JSON is equivalent. | Reject unless signature is recomputed. |
| Omit `X-Nonce`, send two `X-Timestamp`, or repeat `Content-Type` with different casing | Missing/ambiguous input; parser test must catch it. | Reject before business execution; error code per API. |
| Stale `X-Timestamp` with **valid HMAC over that stale timestamp** | HMAC can still match. | Reject for exceeding freshness window; do not misclassify as signature mismatch. |
| Reuse nonce and signature of an already accepted request | HMAC can still match. | Reject as replay; test atomic nonce store. |
| Revoked old key or invalid key ID | An HMAC may still verify under historical secret. | Reject per key policy; test key rotation separately. |
| Valid signature, lacking permission to create orders | Cryptographic contract passes. | Authenticated, yet authorization returns `403` or API-defined code. |

For identity headers like `X-Client-Id`, changing the value can cause the server to select a **different secret** or fail to locate the client. The invariant is that **authentication must not succeed**; to prove the exact rejection cause is HMAC mismatch, fixtures must control key lookup and failure branches.

When building a corpus, each fixture should provide at minimum: **case name**, contract version, algorithm, test key or key reference, body bytes, raw target, headers as an array, signed headers list, expected bytes/hash/signature, expected verifier outcome, and environmental preconditions (clock, nonce store, key status). Cases may be grouped into `canonical-v1`, `negative-header`, `negative-payload`, `replay`, `key-rotation`, and `proxy-compatibility` to track coverage cleanly while sharing one contract source.

## 8. Cryptographic tests differ from HTTP and gateway tests

Pure cryptographic fixtures answer only whether **runtimes construct identical canonical bytes and HMACs**. To complete contract testing for HMAC request authentication, tests must also traverse the real execution path:

```mermaid
flowchart LR
    F[Shared golden fixture] --> J[Java client signer]
    F --> P[Python / Node signer]
    J --> C[HTTP request]
    P --> C
    C --> G[Proxy / API gateway]
    G --> V[HMAC verifier]
    V --> A[Authentication result]
    A --> Z[Authorization + controller]
```

**Layer 1 — Golden unit/contract tests.** Java, Python, and Node run the shared fixture, comparing body hash, canonical bytes, canonical hash, and signature. Tests must be deterministic, run offline, and require no server or real clock. This catches differences in `LF`/`CRLF`, UTF-8/BOM, lowercase hex, Base64, OWS, and header ordering.

**Layer 2 — Verifier contract tests.** Construct requests from the fixture, configure the server with the test secret, a **fixed clock** at `1735689600`, a fresh nonce store, and an appropriately scoped identity. Send the baseline request to verify acceptance; for each tamper variant, sign the original data first and then alter **one part of the request without re-signing**. Observe both the rejection reason and zero side effects. If a framework alters media types before reaching the verifier, inspect at the appropriate HTTP layer to confirm what the verifier actually receives.

**Layer 3 — Gateway/proxy compatibility tests.** Send fixtures through an ingress, reverse proxy, and gateway matching production topology. Safely capture **sanitized/redacted** header names and values, raw target, and body hash at the HMAC verifier boundary. If the gateway injects `X-Forwarded-*`, alters `Host`, normalizes queries, or merges duplicate headers, verify whether those fields are signed and who is trusted to supply them. When a gateway modifies signed bytes, verifier rejection conforms to the contract; the fix is aligning boundaries/canonicalization, not ignoring signature mismatches.

In particular, distinguish failure categories that may all return `401`:

| Test category | Test condition | Evidence to verify |
|---|---|---|
| Parsing/canonicalization | Missing header, duplicate, illegal character | Input error code or redacted verifier test trace. |
| Signature | Signed data altered while keeping original signature | HMAC check ran and detected mismatch; endpoint did not execute. |
| Freshness | Old/future timestamp beyond skew with valid signature | Out-of-window timestamp reason. |
| Replay | Nonce and signature previously accepted | Nonce-already-used reason; race prevention at storage layer. |
| Key lifecycle | Non-existent, revoked, or no-longer-accepted key | Credential/key-version policy reason. |
| Authorization | HMAC passes but client lacks scope/role | Authentication succeeded; authorization denied per policy. |

Log only **error codes, stage names, contract version, request correlation ID, and necessary non-reversible fingerprints**. Avoid logging raw shared secrets, full signatures, canonical requests containing personal data, or sensitive bodies. In Spring applications, use internal test spies/metrics to distinguish verifier branches from authorization branches without expanding client-visible error details in ways that aid key enumeration.

## 9. Managing fixtures as part of the public API contract

Golden vectors must be **version-frozen**, stored in source control, and consumed verbatim across client/server/SDK repositories. In CI, every language must test against the same fixture suite; canonicalization changes are permitted only with a versioning decision and coordinated updates across all affected consumers.

Operational principles:

1. **Independent expected oracle:** derive and review golden values from the spec, preferably cross-checked by a second implementation. Never have tests call the production function to record expected values; that hides shared bugs.
2. **Compare bytes before signatures:** when expected canonical bytes mismatch, print byte lengths, the first differing byte offset, and safe hex/escaped diffs in test environments; never leak raw secrets/sensitive bodies into CI logs.
3. **Explicit versioning rules:** changes to header order, normalization, raw query handling, or body handling can alter HMACs, requiring a new contract version or synchronized rollout plan.
4. **Dedicated key rotation scenarios:** fixtures may use multiple test key IDs/versions to verify secret selection during transitions, revocation, and grace-period expiry. Never place production secrets into fixtures.
5. **Controllable clock and nonces:** golden fixtures keep fixed timestamps for algorithm checks; integration tests use fake clocks and isolated nonce stores to verify freshness/replay consistently.
6. **Test HTTP boundaries:** servers, libraries, and proxies can normalize requests before application code sees them. Inspect data at the verification point, especially when signing raw URIs, multi-valued headers, or transfer encodings.

### Exercise completion criteria

A cross-language fixture suite is complete when Java, Python, and Node.js all produce **235 canonical bytes**, body SHA-256 `c1676be6...10769d`, canonical SHA-256 `423321db...bc25f4`, and HMAC hex `aa34741a...2cccf4a` from the **same JSON fixture**. At the same time, at least one signed-header mutation must produce a different signature (e.g., `6081011b...58ff39b`), one valid normalization case must preserve the signature, and replay/freshness/key rotation scenarios must be verified in the verifier with deterministic clocks, nonce stores, and key states.

End-of-lesson exercise: add a new fixture with a Vietnamese body using JSON Unicode escapes (yielding different payload bytes), a raw URI containing `%2F` and duplicate query parameters, plus a case with two headers differing in casing. Clearly explain which cases **require computing a new HMAC**, which **must be rejected before signing**, and which **preserve the canonical bytes** under the contract. Using those results, write an end-to-end test spanning client → gateway → verifier to ensure the HMAC signing contract holds identically across the full path.
