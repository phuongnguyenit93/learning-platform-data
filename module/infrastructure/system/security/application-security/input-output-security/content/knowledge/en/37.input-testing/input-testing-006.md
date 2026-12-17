# Testing paths, URLs, headers, and multipart

Input testing must confirm that data remains controlled throughout the entire processing pipeline: the client builds the request, the proxy or web server parses the request, the framework decodes values, the application canonicalizes and validates them, and only then uses the data for routing, file access, or calling other services. A unit test calling a validation function directly exercises only a single segment of that path.

Paths, URLs, headers, and multipart payloads each have their own parsing rules. They can be normalized or decoded at multiple layers, so the same data can take different representations before and after reaching the application. A solid test suite must check raw input values, canonicalized representations, and final effects, while clearly identifying which layer is responsible for rejecting invalid data.

## 1. Building tests along the data path

For each input field, document these steps:

1. In what form does the client send the value: path segment, query parameter, header, body, or multipart part?
2. Do the proxy, gateway, web server, and framework decode, merge, strip, or normalize the value?
3. How does the application canonicalize the data, and does validation run before or after that step?
4. Where is the value used: building file paths, redirecting, querying, routing, storing, or calling external services?
5. How is the safe outcome observed: status code, response, DOM, created files, outbound requests, or logs?

Place tests at the right boundary to verify. Unit tests suit pure canonicalization or validation functions. Integration tests must traverse routers, middleware, and frameworks. Ingress or staging tests are necessary when reverse proxies and web servers can modify requests before the application sees them.

A test should not assert only that a request was rejected. Also verify that no files outside permitted directories were read, no URLs outside the allowlist were called, no spoofed headers were trusted, and no partial multipart content remained stored after an upload failure.

## 2. Testing paths and file paths

Paths can appear in URL routes, query parameters, JSON fields, or upload filenames. Distinguish routing paths from filesystem paths. When an application maps a user-supplied value to a file path, it must designate an allowed root directory, canonicalize the path, and verify the final result stays within that boundary.

Value groups to include in the test matrix:

| Group | Example test data | What to verify |
|---|---|---|
| Dot segments | `../private.txt`, `./report.txt` | Cannot escape the root directory or access unauthorized areas. |
| Separators | `/`, `\\`, mixed separators | Consistent handling across supported operating systems and proxy layers. |
| Percent-encoding | `%2e%2e%2f`, `%2f`, `%5c` | No bypass via multi-layer decoding or differing behavior between proxy and app. |
| Double encoding | `%252e%252e%252f` | Value is not decoded again downstream to bypass checks. |
| Absolute paths | `/etc/example`, `C:\\data\\secret`, UNC paths | Absolute paths cannot override the allowed root directory. |
| Unicode | Equivalent characters, combining marks, control characters | Normalization rules are explicit and cannot map two distinct names to the same resource unexpectedly. |
| Special characters | NUL, colons, trailing dots, trailing spaces | Values cause no unexpected divergence across parsers, filesystems, or operating systems. |

If a path is part of a URL, test both encoded requests and how the route receives the value. Some proxies reject or normalize encoded slashes before requests reach the application. In-process HTTP test clients may not replicate that behavior; run integration tests through a real ingress or web server for network-layer-dependent cases.

Example containment check when mapping a relative name under a root directory:

```python
from pathlib import Path


def resolve_under_root(root: Path, supplied_name: str) -> Path:
    root_real = root.resolve()
    candidate = (root_real / supplied_name).resolve()

    if candidate == root_real or root_real not in candidate.parents:
        raise ValueError("path is outside the permitted directory")

    return candidate
```

This illustrates a containment check for a trusted configured directory. The application must still enforce separate policies for accessing the root directory itself, creating new files, filesystem permissions, and race conditions between check and file open. Do not use string prefix checks like `candidate.startswith(root)`, because directory names sharing a prefix do not prove a parent-child relationship. For directories modifiable by others, consider opening files via symlink-safe APIs and maintaining proper permissions.

Tests can use `tmp_path` to create a root directory and a file outside it:

```python
import os
import pytest


def test_path_stays_inside_root(tmp_path):
    root = tmp_path / "uploads"
    root.mkdir()
    (tmp_path / "private.txt").write_text("private", encoding="utf-8")

    with pytest.raises(ValueError):
        resolve_under_root(root, "../private.txt")


@pytest.mark.parametrize(
    "supplied_name",
    ["../private.txt", "/private.txt"],
)
def test_rejects_paths_outside_root(tmp_path, supplied_name):
    root = tmp_path / "uploads"
    root.mkdir()

    with pytest.raises(ValueError):
        resolve_under_root(root, supplied_name)


@pytest.mark.skipif(os.name != "nt", reason="Windows path semantics")
@pytest.mark.parametrize("supplied_name", [r"..\private.txt", r"C:\private.txt"])
def test_rejects_windows_paths_outside_root(tmp_path, supplied_name):
    root = tmp_path / "uploads"
    root.mkdir()

    with pytest.raises(ValueError):
        resolve_under_root(root, supplied_name)
```

Adjust absolute path cases according to the CI operating system. Add symlink tests if the application stores files in directories modifiable by other users; on environments disallowing symlink creation, mark the corresponding test skipped with a clear reason. For endpoints, also check status codes and verify responses never reveal content of unauthorized files.

## 3. Testing URLs and redirect targets

URLs must be parsed with a protocol-compliant parser, followed by validating the normalized components. Do not validate URLs simply by checking whether a string starts with `https://` or contains an expected domain name. Userinfo, spoofed subdomains, non-default ports, trailing hostname dots, IDNs, or relative URLs can cause the final destination to differ from what was intended.

For URLs used in redirects, callbacks, webhooks, or resource fetching, define explicit policies for:

- Allowed schemes, typically only `https` for external targets.
- Allowed hostnames or origins; compare parsed hostnames rather than substring matching.
- Ports, userinfo, IPv4/IPv6, IDNs, and hostnames with trailing dots.
- Relative URLs, protocol-relative URLs, fragments, and duplicate query parameters.
- Redirects returned by target servers; each redirect hop must obey the destination policy.
- DNS and network addresses when the server actively fetches user-supplied URLs.

The test matrix should cover valid URLs, malformed URLs, schemes outside the allowlist, lookalike hosts, unlisted subdomains, unusual ports, embedded credentials, loopback or private IP addresses when disallowed, IPv6, Unicode characters, and percent-encoded forms. When the server initiates outbound requests to URLs, also test resolved IP addresses after DNS resolution and after redirects instead of relying solely on the initial hostname.

Example redirect endpoint test: disable automatic redirect following so `Location` can be inspected before the client navigates.

```python
import pytest


@pytest.mark.parametrize(
    "target",
    [
        "https://trusted.example.test.attacker.test/",
        "javascript:alert(1)",
        "//attacker.test/path",
        "https://user:pass@trusted.example.test/",
    ],
)
def test_redirect_rejects_unapproved_targets(client, target):
    response = client.post(
        "/redirect",
        json={"next": target},
        follow_redirects=False,
    )

    assert response.status_code in (400, 422)
    assert "location" not in response.headers
```

The route name and status codes here reflect an example application contract. For accepted URLs, assert the parsed scheme, hostname, port, and origin of `Location`. If a URL is forwarded to another service, inspect outbound requests using a mock server or network recorder to verify the application contacts the exact intended target. Never allow tests to accidentally make requests to live Internet addresses or real external systems.

## 4. Testing HTTP headers

Header names are case-insensitive, follow value grammar rules, and can appear multiple times. Proxies and frameworks may merge or interpret repeated headers differently. Therefore, tests must clarify which headers may repeat, which must be unique, and which layer is responsible for rejecting invalid values.

Cases to check:

| Header or group | Test case | Expectation |
|---|---|---|
| `Host` | Unlisted host; host with port or alternate notation | Request rejected or routed to the configured virtual host. |
| `X-Forwarded-Host`, `X-Forwarded-Proto`, `Forwarded` | Client sends spoofed values without passing through a trusted proxy | Application does not use them to build redirects, absolute URLs, or security decisions. |
| `Authorization`, `Cookie` | Missing, malformed, repeated, or overly long | Auth clearly rejects; secrets never appear in logs or error responses. |
| `Content-Type` | Unsupported MIME, unusual charset, or body mismatch | Parser accepts only declared formats; invalid requests are rejected. |
| `X-Request-ID` and log headers | Values with control characters or excessive length | Values are validated and cannot forge log lines. |
| Repeated headers | Two values for `Authorization`, `Host`, or business headers | Application enforces uniqueness; proxy and app never pick different values. |

CR/LF testing must be executed at the actual HTTP ingestion layer. Many HTTP clients reject newline characters while constructing requests, so testing with such a client proves only that the client blocks the data, not that the proxy or server enforces a proper policy. Use a low-level test harness in local or staging environments to transmit test requests and verify the parser rejects them before application logic runs. Never run malformed framing tests against production systems.

For repeated headers, use a client supporting header name-value lists to verify server behavior, and test through the proxy if the proxy may merge or strip fields. For `X-Forwarded-*`, test both requests arriving via a trusted proxy and direct requests from clients. Trust forwarded metadata only from configured trusted peers; never treat client-supplied headers as proof of scheme, host, or client IP.

## 5. Testing multipart and file uploads

`Multipart/form-data` is a structured format consisting of boundaries, per-part headers, and content. Each part may include a field name, filename, content type, and binary data. Never trust client-supplied `filename` or `Content-Type`; they are untrusted metadata and do not verify actual file type.

Test groups to include:

- **File names:** empty names, very long names, slashes, backslashes, `..`, control characters, deceptive Unicode, double extensions, and OS-reserved names.
- **Content:** empty files, content mismatching MIME, extension mismatching file signature, truncated data, and unsupported parser formats.
- **Size and count:** exceeding byte limits, too many parts, repeated fields, too many fields, and slow uploads.
- **Multipart structure:** missing boundary, unclosed boundary, malformed part headers, missing `Content-Disposition`, or missing required file fields.
- **Duplicate field names:** multiple parts sharing a name, simultaneous text field and file under the same name, or multiple files in different orders.
- **Lifecycle:** mid-upload failure, validation failure, client cancellation, and temporary file cleanup.

Example upload endpoint test using a multipart-capable HTTP client:

```python
def test_upload_does_not_use_client_filename_as_storage_path(client):
    response = client.post(
        "/uploads",
        files={
            "file": (
                "../../report.txt",
                b"plain text content",
                "image/png",
            )
        },
    )

    assert response.status_code in (200, 201)
    result = response.json()
    assert result["original_filename"] == "report.txt"  # if the product displays a sanitized name
    assert result["storage_id"] != "../../report.txt"
```

This is an example contract; an application may choose to reject filename traversal instead of sanitizing the display name. Regardless of policy, storage names must be server-generated or safely mapped—never use the raw filename as a storage path. Tests must confirm files appear only in the authorized storage area and displayed metadata cannot cause HTML or log injection.

To test MIME spoofing, send identical content with varying `Content-Type` headers and extensions. Verify the server validates formats using parsers or signatures appropriate for allowed file types; client-declared MIME is merely a hint. Also test files with valid headers but corrupted internal payloads. For images, documents, or archives, bound decompressed size and parser resources so small files cannot trigger disproportionate processing.

Multipart test libraries typically generate valid boundaries automatically. They work well for functional and standard validation tests. For invalid boundaries, malformed part headers, or truncated bodies, use raw request fixtures to test the server's parser; run tests in an isolated environment and confirm requests fail safely without leaving temporary files behind.

## 6. Test case table by input surface

A minimal matrix to review scope before writing automated tests:

| Surface | Valid values | Boundary or invalid values | Impact verification |
|---|---|---|---|
| Path | Relative names inside allowed directory | Dot segments, absolute paths, encoded separators, Unicode, symlinks | No read/write outside root; no leakage of other files. |
| URL | HTTPS to configured origins | Disallowed schemes, spoofed hosts, userinfo, internal IPs, redirects | No redirects or outbound requests outside policy. |
| Header | Values conforming to header grammar | CR/LF, repeated headers, overly long values, spoofed forwarded headers | Spoofed data ignored; no log injection or conflicting interpretation. |
| Multipart | Valid parts, allowed file types | Filename traversal, MIME spoofing, oversized files, malformed boundaries, duplicate parts | No files outside target area; bounded resources and full cleanup. |

For each test case, specify which layer is expected to reject it. For example, encoded slashes may be rejected by the proxy before the app runs; unsupported MIME types may return `415` from the application; oversized files may return `413` from the gateway. Do not force every layer to return the exact same status code if the architecture defines clear responsibility boundaries. What matters is that the request causes no out-of-policy impact.

## 7. Verifying logs, responses, and side effects

Input testing is incomplete if it checks only status codes. After each request, verify:

- Responses do not leak stack traces, internal paths, private file contents, or sensitive header values.
- Logs do not record tokens, cookies, full multipart bodies, or unsanitized filenames; control characters cannot forge log lines.
- No temporary files, target files, or object storage objects remain after a failed request.
- No outbound requests outside the allowlist occur when URLs are invalid or redirects are disallowed.
- No partial business records are created when validation fails mid-flight.
- Audit logs contain correlation IDs and outcomes needed for investigation without copying sensitive data.

Use isolated temporary directories and mock services per test. Clean up resources via fixture teardown or equivalent mechanisms, even when assertions fail. Never use real customer data in fixtures; use synthetic values and harmless test files.

## 8. Selecting tools and test execution layers

No single HTTP client can test every layer. Framework test clients are convenient for route and validation logic. HTTP clients hitting staging verify reverse proxies, TLS termination, and web servers. Raw request harnesses are required for malformed headers or multipart requests that high-level libraries automatically fix or block. Browser automation suits upload forms and UI flows, though it does not replace server-side parser testing.

Organize the suite into tiers:

1. **Unit:** path canonicalization, URL policies, header validation, and filename policies.
2. **Integration:** requests flowing through routers, middleware, upload handlers, and storage adapters.
3. **Ingress:** real requests through the proxy/web server to verify normalization, header trust, and body limits.
4. **Browser:** form interaction, uploads, error rendering, and confirming no data leakage in the UI.

Place malformed request and resource-limit tests in an isolated CI job with timeouts and CPU/disk caps. Never allow a large upload or parser-stress test to exhaust shared runner resources. When tests depend on operating system, browser engine, or proxy configuration, tag and run them on matching environments instead of silently skipping them.

## 9. Checklist before completing input testing

- [ ] Traced data flow across client, proxy, web server, framework, and application parsers.
- [ ] Paths tested with dot segments, separators, encodings, absolute paths, Unicode, and symlinks where applicable.
- [ ] URLs tested for schemes, hosts/origins, ports, userinfo, IPs, redirects, and DNS when the server fetches URLs.
- [ ] Headers tested with invalid values, duplicates, spoofed forwarded headers, size limits, and control characters at the real ingestion layer.
- [ ] Multipart tested for filenames, MIME spoofing, boundaries, duplicate parts, size, count, and cleanup.
- [ ] Tests confirm no side effects occur when input is rejected.
- [ ] Responses, logs, and audit trails do not leak payloads, credentials, or internal paths.
- [ ] Ingress-level tests cover behaviors that proxies may normalize before reaching the application.
- [ ] Fixtures use synthetic data, resources are isolated, and cleanup runs even on test failure.

Paths, URLs, headers, and multipart payloads each have distinct parsers and normalization rules. Effective testing verifies post-parse values, policy enforcement at the proper layer, and the final impact of requests. Combining these test tiers exposes discrepancies across clients, proxies, frameworks, and applications before untrusted data reaches sensitive resources.
