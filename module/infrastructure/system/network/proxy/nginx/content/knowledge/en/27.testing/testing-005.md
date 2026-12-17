# Testing Slashes, Query Strings, and Encoded Characters in URIs

## 1. Why Must URIs Be Tested in Multiple Forms?

Nginx routes requests based on a parsed and normalized URI. A client can request the same resource in different ways: with or without a trailing slash, multiple consecutive slashes, query parameters in different orders, percent-encoded characters, or path segments containing dots. These forms may hit different locations, be rewritten differently, or reach the backend in a form different from what Nginx used for matching.

A configuration that works for a simple request like `/api/users` is not guaranteed to handle these cases properly:
- `/api/users/` with a trailing slash.
- `/api//users` with two consecutive slashes.
- `/api/users?id=10&sort=desc` with a query string.
- `/api/a%2Fb` with an encoded slash.
- `/api/%2e%2e/admin` with an encoded dot segment.
- `/api/caf%C3%A9` with an encoded UTF-8 character.
- `/api/search?q=a+b` with a plus sign in the query.
- `/api/search?q=a%2Bb` with a plus sign encoded as data.

Differences between the original URI, the normalized URI, and the URI sent to the upstream can create functional bugs or access control vulnerabilities. For instance, Nginx might match an ACL on a decoded URI while the backend decodes a second time or interprets separators under different rules.

This lesson belongs to the **Testing** chapter of the `NETWORK_PROXY_NGINX` module. The module practices Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; extending to caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing errors before backends.

**Learning Objectives:**

- Distinguish request target, path, query string, and fragment.
- Understand how Nginx normalizes URIs before selecting a location.
- Test slashes, trailing slashes, dot segments, and percent-encoding.
- Distinguish `$request_uri`, `$uri`, `$args`, and `$request`.
- Understand the impact of rewrites, internal redirects, and `proxy_pass`.
- Use curl to send requests preserving the exact path form under test.
- Build a test matrix and regression tests for URIs.
- Detect canonicalization discrepancies across Nginx, intermediate proxies, and backends.

## 2. Anatomy of a URI in an HTTP Request

### 2.1. Path, Query String, and Fragment

A URL has the general form:

~~~text
https://app.example.test/api/items/42?view=full&lang=vi#details
\____/   \________________/ \________/ \______________/ \______/
 scheme         authority       path       query string  fragment
~~~

Each part has a distinct meaning:

| Component | Example | Sent in HTTP request target? |
|---|---|---|
| Scheme | https | No; used to establish connection and TLS |
| Authority | app.example.test:443 | Not in common origin-form; host is sent via Host header |
| Path | /api/items/42 | Yes |
| Query string | view=full&lang=vi | Yes, after the question mark |
| Fragment | details | No; fragments are handled by the client, not sent to the server |

For normal requests to an origin server, HTTP/1.1 uses origin-form:

~~~http
GET /api/items/42?view=full&lang=vi HTTP/1.1
Host: app.example.test
~~~

Nginx receives the request target containing the path and query string. Fragments such as `#details` never reach Nginx. Thus you cannot write a location to match a fragment; when a client opens a URL with a fragment, the server sees only the path and query.

### 2.2. Query Strings Do Not Participate in Location Matching

Nginx selects a location based on the normalized URI path. The query string is not used to select a location.

For example, two requests:

~~~text
/api/items?id=10
/api/items?id=20
~~~

are both handled by the same path location, such as:

~~~nginx
location = /api/items {
    proxy_pass http://app_backend;
}
~~~

The downstream application reads query parameters to decide what data to return. Do not create separate locations per query value assuming Nginx matches queries directly inside `location`.

If policy must depend on a query, use intentional mechanisms like `map`/variables or handle it at the application layer; carefully check encoding, duplicate parameters, and parameter order. Query strings are not trusted identities: clients can modify them at will.

### 2.3. Key Nginx URI Variables

| Variable | Meaning |
|---|---|
| `$request` | Original request line, e.g., `GET /api/a?x=1 HTTP/1.1` |
| `$request_uri` | Original request URI received, including query string; unchanged across internal redirects |
| `$uri` | Current normalized URI path, excluding query string; can change via rewrites/internal redirects |
| `$args` | Current query string, excluding the question mark; can be altered by rewrites |
| `$query_string` | Alias for `$args` |
| `$is_args` | Question mark string if args are present, otherwise empty string |
| `$arg_name` | Value of the request argument with the corresponding name |

Example request:

~~~text
/api/a%2Fb?tag=blue&tag=green
~~~

In logs or a backend echo, you may observe:
- `$request_uri` retains the initial URI form sent by the client, including query.
- `$uri` reflects the normalized path used by Nginx for routing.
- `$args` reflects the current query.
- `$request` shows the initial request line.

If a rewrite changes the URI or query string, `$uri` and `$args` can change while `$request_uri` retains the original value. This is a key tool for pinpointing at which stage a request changed.

Do not confuse `$request_uri` with a full URL containing scheme and hostname. This variable does not include scheme/authority.

## 3. How Does Nginx Normalize URIs?

### 3.1. Normalization Before Location Selection

Nginx normalizes the URI path before searching for a location. This process includes:
- Decoding `%XX`-encoded characters.
- Resolving `.` and `..` segments in the path.
- Optionally merging consecutive slashes depending on `merge_slashes`.
- Stripping the query string from the path part used for location matching.

Examples of paths that may normalize similarly:

| Request path | Typical normalized path form |
|---|---|
| /a/./b | /a/b |
| /a/x/../b | /a/b |
| /a//b with merge_slashes on | /a/b |
| /a%2Fb | /a/b after percent-decoding |
| /a/%2e%2e/b | /b after decoding and dot-segment resolution |

This is why two different path strings can enter the same location. Never judge location matching purely by the URL string displayed in an address bar.

### 3.2. merge_slashes

The `merge_slashes` directive controls merging consecutive slashes in a URI:

~~~nginx
http {
    merge_slashes on;

    server {
        listen 8080;
        server_name test.example.test;

        location /api/ {
            return 200 "api-prefix\n";
        }

        location / {
            return 200 "root\n";
        }
    }
}
~~~

The default is `on`. With `merge_slashes on`, `/api//users` is merged into `/api/users` before location matching.

If set to:

~~~nginx
merge_slashes off;
~~~

consecutive slashes are preserved as distinct parts of the URI during location lookup. This can route requests into a different location, so disable it only when the application specifically requires it and all proxies/backends have been tested with the same interpretation.

Do not use `merge_slashes off` as a quick workaround for an application mishandling paths. Identify which layer needs to preserve double slashes and ensure ACLs, cache keys, and backend routers agree.

### 3.3. Dot Segments and Path Traversal

`.` and `..` segments represent the current directory and parent directory per URI path normalization rules. They can appear literally or percent-encoded:
- `/public/../admin`
- `/public/%2e%2e/admin`
- `/public/.%2e/admin`
- `/public/%2E./admin`

Nginx normalizes the URI before location matching, so a location protecting `/admin/` can apply after the path is normalized. However, backends, frameworks, application routers, or another proxy might re-normalize using different rules.

Testing must verify:
1. Which location/ACL is selected at Nginx.
2. Which URI is forwarded to the upstream.
3. How the backend ultimately interprets the path.
4. No secondary encoding form bypasses access controls.

Do not check status codes alone. A request returning 404 may still have reached the upstream or touched an unintended route. Use staging and dummy data when testing path traversal.

### 3.4. Percent-Encoding and UTF-8 Bytes

Percent-encoding represents a byte with a percent sign followed by two hex digits. Examples:
- Space: `%20`.
- Slash: `%2F`.
- Literal percent: `%25`.
- Question mark: `%3F`.
- Hash: `%23`.
- UTF-8 for `é`: `%C3%A9`.

Nginx treats URIs as byte strings per its parser/normalization rules. Downstream applications may convert bytes into Unicode using their own encoding logic. Test both encoded and decoded forms along the path from client to backend.

Notes:
- `%2F` may be decoded into a slash before location matching.
- `%252F` decodes once into the string `%2F`; the backend might decode a second time.
- `%2e` and `%2E` both represent the dot byte.
- Hex digits are case-insensitive in percent-encoding.
- Malformed UTF-8 sequences or invalid percent escapes may be rejected by the parser/client; verify the actual response and error log on the target version.

Do not assume Nginx and the backend decode the same number of times. The goal is a single canonical representation from the access-control layer through to the application router.

### 3.5. Plus Signs and Spaces

The plus sign has different meanings depending on position:
- In paths, `+` is a literal plus sign; Nginx does not automatically treat it as a space.
- In query strings following `application/x-www-form-urlencoded` conventions, many frameworks interpret `+` as a space.
- `%2B` represents a literal plus sign as data.
- `%20` represents an encoded space.

Examples:

~~~text
/search?q=a+b
/search?q=a%20b
/search?q=a%2Bb
~~~

These three requests can be interpreted differently by an application framework. Nginx generally forwards the query string to the upstream; the application or query-parsing library decides the semantics of `+`. Test against the actual running framework rather than inferring from Nginx logs.

### 3.6. Separators and Unusual Forms

Also test:
- `%3F`: encoded question mark inside path data after decoding, which applications may handle differently.
- `%23`: encoded hash, unlike `#` fragments which browsers do not send.
- `%5C`: encoded backslash; backends on different platforms or frameworks may interpret it as a separator.
- `;`: some frameworks use semicolons as path parameters or matrix parameters.
- `%00`: encoded NUL byte; many parsers/backends reject or truncate the string.
- `%`, `%2`, `%GG`: malformed percent escapes should be tested against parser/client behavior.

Not every character has to be accepted. What matters is that valid requests are handled consistently, invalid requests are rejected at the right layer, and no ACL/cache/router bypass exists.

## 4. Testing Slashes and Trailing Slashes

### 4.1. Trailing Slashes Can Change Routing

The two URIs `/api` and `/api/` are distinct paths. If a location is the prefix `/api/`, a request to `/api` does not automatically behave like `/api/`.

Example:

~~~nginx
server {
    listen 8080;
    server_name test.example.test;

    location = /api {
        return 200 "exact-api\n";
    }

    location /api/ {
        return 200 "api-prefix\n";
    }
}
~~~

In this configuration:
- `/api` matches the exact location.
- `/api/` matches the prefix location.
- `/api/users` matches the prefix location.
- `/apix` does not match prefix `/api/`.

Without exact location `= /api`, if a prefix location ending with a slash contains `proxy_pass`/`fastcgi_pass` or certain similar upstream directives, Nginx can automatically return a 301 redirect for a request lacking the trailing slash to the URI with the slash. This behavior must be tested because clients might follow redirects, change methods in some cases, or generate extra requests.

### 4.2. Choosing a Canonical URL per Endpoint

For collection endpoints, standardize on one form:
- Use `/api/items` only; or
- Use `/api/items/` only.

If supporting both, define the canonical form and use an explicit redirect. Verify status, `Location` header, whether query strings are preserved, and method/body behavior after redirecting.

Example redirect preserving query:

~~~nginx
location = /api/items/ {
    return 301 /api/items$is_args$args;
}
~~~

This example redirects the trailing slash to the non-slash form while keeping the current query string. For APIs using POST/PUT, weigh the semantics of 301/302 and client behavior; if method/body must be preserved, test 307/308 and the API contract. Do not change redirect statuses based solely on one browser test.

### 4.3. Double Slashes and Mid-Path Slashes

With `merge_slashes on`, `/api//items` is usually normalized to `/api/items` before location matching. However, applications may receive a different raw URI depending on `proxy_pass` configuration and may have custom logic for double slashes.

Test at minimum:
- `/api/items`.
- `/api/items/`.
- `/api//items`.
- `//api/items`.
- `/api///items`.
- `/api/%2Fitems`.

Record the selected location, status, redirects, and URI received by the backend. Do not just verify a page returns 200; you must know the request reached the exact intended handler.

## 5. Testing Query Strings

### 5.1. Query Strings Separated from Path

For instance, these requests share the same path:
- `/search?q=nginx`.
- `/search?q=nginx&sort=recent`.
- `/search?sort=recent&q=nginx`.
- `/search?q=nginx&q=proxy`.

Nginx chooses the location based on `/search`. Query parameters are passed to the application for parsing. Order, duplicate keys, and empty values can matter to backends, cache keys, signatures, or business logic.

### 5.2. Query Cases Required in the Test Matrix

| Case | Example | What to verify |
|---|---|---|
| No query | /search | Backend receives empty args |
| Single parameter | /search?q=nginx | Value parsed properly |
| Multiple parameters | /search?q=nginx&page=2 | No parameters lost |
| Reordered parameters | /search?page=2&q=nginx | Application handles by key, if contract allows |
| Duplicate keys | /search?tag=a&tag=b | Whether framework keeps list, takes first/last, or rejects |
| Empty value | /search?q= | Distinguish missing key vs. empty key |
| Key without value | /search?debug | Verify backend parser behavior |
| Plus sign | /search?q=a+b | How framework interprets plus sign |
| Encoded plus | /search?q=a%2Bb | Value contains literal plus sign |
| Encoded space | /search?q=a%20b | Value contains space |
| Percent in query | /search?q=%252F | Number of decodes in application |
| Semicolon separator | /search?a=1;b=2 | Whether framework treats semicolon as separator |

Do not arbitrarily normalize or sort query parameters if request signatures, cache keys, or the backend depend on order. Some signing schemes sign over the canonical query; a proxy changing order or encoding can invalidate signatures.

### 5.3. Rewrites Can Alter Query Strings

Nginx `rewrite` can preserve or alter queries depending on the replacement:
- If the replacement contains a new query, Nginx by default appends the old query after the new query.
- If the replacement specifies no new query, Nginx preserves the current query.
- If the replacement ends with a question mark, Nginx drops the old query string.
- Use `$args` when intentionally recombining queries.

Example:

~~~nginx
location /old-search {
    rewrite ^ /search last;
}
~~~

Request `/old-search?q=nginx` is internally redirected to URI `/search?q=nginx` in this case.

Example replacement with a new query:

~~~nginx
location /legacy {
    rewrite ^/legacy$ /search?source=legacy last;
}
~~~

Test with requests both with and without queries to verify final args. Pay special attention to duplicate parameters and values containing `%26` or `%3D`, as improper decoding can turn data into new delimiters.

### 5.4. Fragments Are Not Query Strings

The URL `/search?q=nginx#results` sends only `/search?q=nginx` to Nginx. Fragments do not appear in `$request_uri` or `$args`. If the application needs state after the hash sign, the browser handles it client-side; the server cannot route based on fragments.

## 6. Testing Percent-Encoding and Canonicalization

### 6.1. Encoded Slashes

`%2F` represents a slash byte. Nginx decodes the URI before location matching, so a path like `/api/a%2Fb` may match as a path with an extra separator. Yet the form sent upstream also depends on `proxy_pass` and rewrite steps.

Inspect three viewpoints:
1. Raw request URI from the client.
2. Normalized URI Nginx uses for matching.
3. Path the application router receives and parses.

If an ACL allows `/api/a` but forbids `/api/a/b`, you must test encoded slashes and uppercase/lowercase hex variants. Do not assume an encoded slash always stays data within a single segment.

### 6.2. Double Encoding

`%252F` decodes once into the string `%2F`. If the backend decodes a second time, it can become a slash. Similarly:
- `%252e%252e` can become `%2e%2e` after one decode and `..` after the next.
- `%2525` can become `%25` and then a literal percent sign.
- Multiple proxy/application layers can inadvertently decode at each hop.

A safe policy unifies canonicalization and decoding count. If Nginx evaluates an ACL on the normalized form while the backend decodes further, the same request can mean something different by the time it reaches the application.

### 6.3. UTF-8 and Unicode Normalization

For paths with non-ASCII characters, test:
- Rendered Unicode form.
- Percent-encoded UTF-8 form.
- Visually similar characters with different code points.
- NFC/NFD if the application or filesystem normalizes.
- Case folding if the router/framework is case-insensitive.

Nginx does not replace the application's Unicode normalization policy. If a filesystem, object store, or backend router treats two strings as the same resource while an ACL/cache treats them as distinct, bypasses or cache inconsistencies can occur.

### 6.4. Malformed Encoding

Test malformed percent escapes such as `%`, `%2`, `%GG` in staging. The client may reject them before sending; if sent, Nginx's parser may return 400. Record:
- Whether the client actually sent the request.
- What status Nginx returned.
- Whether the error log recorded an invalid request URI.
- Whether the backend received the request.

Do not send malformed requests in production load tests without a protection plan. The goal is confirming bad requests are rejected early and never reach unintended handlers.

## 7. Location Matching and Internal Redirects

### 7.1. Location Selection Order

Nginx location matching uses the normalized URI path. Core rules:
1. Exact location `location = /path` takes priority and stops searching when matched.
2. Nginx finds the longest matching prefix location.
3. If the longest prefix has `^~`, Nginx skips regex checks.
4. Without `^~`, Nginx evaluates regex locations in order of declaration; the first match wins.
5. If no regex matches, the longest prefix location is used.

Query strings do not participate in these steps.

### 7.2. Configuration to Observe the Selected Location

In staging, you can return distinct responses to observe which location handled the request:

~~~nginx
server {
    listen 8080;
    server_name uri-test.example.test;

    location = /api {
        default_type text/plain;
        return 200 "location=exact-api\n";
    }

    location ^~ /api/ {
        default_type text/plain;
        return 200 "location=api-prefix\n";
    }

    location ~* \.(css|js)$ {
        default_type text/plain;
        return 200 "location=asset-regex\n";
    }

    location / {
        default_type text/plain;
        return 200 "location=root\n";
    }
}
~~~

Send requests `/api`, `/api/`, `/api/users`, `/api/users.js`, `/assets/app.css`, and `/apix`. Observe the response body to identify the location. Then try double slashes and percent-encoded slashes to test normalization prior to matching.

### 7.3. Rewrite last and break

`rewrite ... last` changes the URI and restarts location lookup. `rewrite ... break` stops rewrite processing in the current location and continues processing there.

Example using `last`:

~~~nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /api/$1 last;
}

location /api/ {
    proxy_pass http://app_backend;
}
~~~

Request `/legacy/users?id=7` is internally redirected to URI `/api/users?id=7` and Nginx searches for a matching location again.

Example using `break`:

~~~nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /internal/$1 break;
    proxy_pass http://app_backend;
}
~~~

The request continues processing inside the current location. The URI has changed; when using `proxy_pass`, read the URI replacement rules carefully and test the actual upstream path.

### 7.4. try_files and Internal Redirects

`try_files` can check files and then internally redirect to a fallback URI. When an internal redirect occurs, Nginx can select a new location based on the new URI. Thus a request initially matching a static location can end up at a front controller or application route.

Test:
- Existing file.
- Non-existent file falling back to `/index.php`.
- Existing query string.
- Path with trailing slash.
- Path with percent-encoded characters.
- Fallback not creating an internal redirect loop.
Log both `$request_uri` and `$uri` to see the original URI and current URI after internal redirects.

## 8. Testing proxy_pass and URI Sent Upstream

### 8.1. proxy_pass Without a URI Component

Example:

~~~nginx
location /api/ {
    proxy_pass http://app_backend;
}
~~~

When `proxy_pass` has no URI component after the upstream name, Nginx forwards the request URI to the upstream in the form sent by the client when initially processed. If the URI was modified during processing, Nginx forwards the current normalized URI.

Therefore, for `/api/a%2Fb?x=1`, record both `$request_uri` and the actual URI received by the backend. Do not infer solely from `$uri`.

### 8.2. proxy_pass With a URI Component

Example:

~~~nginx
location /api/ {
    proxy_pass http://app_backend/;
}
~~~

The URI portion matching the location prefix is replaced by the URI declared in `proxy_pass`. With the config above, request:

~~~text
/api/users/42?view=full
~~~

becomes upstream URI:

~~~text
/users/42?view=full
~~~

Example using another prefix:

~~~nginx
location /api/ {
    proxy_pass http://app_backend/v1/;
}
~~~

Request `/api/users/42?view=full` is forwarded to `/v1/users/42?view=full`.

Comparison table:

| Location | proxy_pass | Request | Expected URI to upstream |
|---|---|---|---|
| `/api/` | `http://app_backend` | `/api/users?id=1` | `/api/users?id=1` |
| `/api/` | `http://app_backend/` | `/api/users?id=1` | `/users?id=1` |
| `/api/` | `http://app_backend/v1/` | `/api/users?id=1` | `/v1/users?id=1` |

This is a critical difference when adding or removing a trailing slash after the upstream in `proxy_pass`. A single-character change can make the backend receive a completely different route.

### 8.3. URI Replacement and Rewrites

If a rewrite modifies the URI inside a location using `proxy_pass`, how the URI is forwarded depends on the rewrite flag and whether `proxy_pass` has a URI component. With `rewrite ... break` in the same location, the URI is changed and continues in that location; any URI specified in `proxy_pass` may be ignored and the modified URI is sent upstream.

With regex locations or named locations, Nginx cannot determine a fixed prefix to replace. In those cases, `proxy_pass` should be declared without a URI component or use an explicitly designed routing pattern.

If `proxy_pass` contains variables, URI handling rules differ from static upstreams. Check the documentation and test the actual configuration rather than mechanically applying the prefix replacement table.

### 8.4. Cases to Verify on the Backend

Build a staging-only echo endpoint to record:
- Request target received by the HTTP server.
- Path after framework parsing.
- Query string and list of duplicate parameters.
- Host and forwarded headers.
- Selected route/controller.

Compare these requests:
- `/api/users`
- `/api/users/`
- `/api//users`
- `/api/a%2Fb`
- `/api/a%252Fb`
- `/api/users?id=1&id=2`
- `/api/users?name=a+b`
- `/api/users?name=a%2Bb`

Do not expose echo endpoints publicly or return raw headers/queries that could contain tokens. Remove or restrict the endpoint after completing the lab.

## 9. Using curl to Send Exact URIs for Testing

### 9.1. Preserving Dot Segments with --path-as-is

curl may normalize dot segments before sending requests. Use `--path-as-is` to instruct curl to keep the path as entered:

~~~bash
curl --http1.1 --path-as-is \
  --resolve app.example.test:443:127.0.0.1 \
  --connect-timeout 2 --max-time 5 \
  -sS -D - \
  'https://app.example.test/api/a/../admin?from=test'
~~~

Do not use `-L` on the first run if you want to observe the initial redirect. Afterward you can re-run with `-L` to inspect the redirect chain and final URI.

### 9.2. Sending an Exact Request Target with --request-target

To send a specific request target while keeping the URL for hostname/SNI:

~~~bash
curl --http1.1 \
  --resolve app.example.test:443:127.0.0.1 \
  --request-target '/api/a%2Fb?tag=blue&tag=green' \
  --connect-timeout 2 --max-time 5 \
  -sS -D - \
  'https://app.example.test/'
~~~

You can use this to test encoded slashes, encoded dot segments, or malformed percent escapes. Run this only in staging because unusual requests may be rejected by curl, TLS terminators, WAFs, or Nginx's parser before reaching the application.

Example testing double encoding:

~~~bash
curl --http1.1 \
  --resolve app.example.test:443:127.0.0.1 \
  --request-target '/api/%252e%252e/admin?case=double' \
  -sS -D - \
  'https://app.example.test/'
~~~

### 9.3. Constructing Encoded Query Strings

Use `--get` with `--data-urlencode` to have curl construct query strings:

~~~bash
curl --get \
  --data-urlencode 'q=a b' \
  --data-urlencode 'tag=one' \
  --data-urlencode 'tag=two' \
  'https://app.example.test/search'
~~~

This is useful for testing spaces and duplicate keys. If you need to test a literal plus sign, send raw request targets like `/search?q=a+b` and compare with `/search?q=a%2Bb`.

### 9.4. Checking Redirects and Location Headers

Inspect the first response:

~~~bash
curl --path-as-is -sS -D - -o /dev/null \
  'https://app.example.test/api/items/'
~~~

Then follow redirects:

~~~bash
curl --path-as-is -L -sS -D - \
  'https://app.example.test/api/items/'
~~~

Verify:
- Status 301/302/307/308.
- Whether `Location` preserves the query.
- Whether redirects loop.
- Whether method/body are preserved per expected semantics.
- Whether redirects change hostname or scheme.

### 9.5. Do Not Let the Client Distort Test Results

Some clients/browsers automatically normalize URLs, encode characters, or strip fragments. Record the exact tool and flags used in each test case. When you need proof of the exact request target, use verbose traces or packet capture in an authorized environment; do not infer from the URL shown in an address bar.

`curl --path-as-is` controls curl's handling of dot segments. `--request-target` lets you specify the exact request target. These two options serve different purposes; pick the right one for the URI form under test.

## 10. Logging to Observe URIs Before and After Processing

### 10.1. Logging URI and Upstream Variables

In staging, you can define a dedicated log format:

~~~nginx
http {
    log_format uri_test
        'time=$time_iso8601 '
        'request="$request" '
        'request_uri="$request_uri" '
        'uri="$uri" '
        'args="$args" '
        'status=$status '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time '
        'upstream_time="$upstream_response_time"';

    server {
        listen 8080;
        server_name uri-test.example.test;

        access_log /var/log/nginx/uri-test.log uri_test;
    }
}
~~~

These fields help answer:
- Which request line did the client send?
- Was the original URI encoded or decoded?
- What is the current URI after rewrites/internal redirects?
- Did the current query string change?
- Did the request reach an upstream?
- Which upstream was chosen and what status did it return?
- How long did the request take?

If multiple upstream attempts occurred, upstream variables may hold multiple values in order. Read them alongside error logs to see which attempt succeeded or failed.

### 10.2. Logs Must Not Leak Data

Query strings can contain tokens, emails, reset codes, or personal data. Do not enable raw `args` logging in production without a privacy review. You can use an isolated staging access log, route templates, or redacted mapped values.

Do not log `Authorization`, `Cookie`, or request bodies just to debug URIs. Set short retention on test logs, restrict access permissions, and delete them per policy afterward.

### 10.3. Distinguishing Access Logs from Error Logs

Access logs record processed requests and variable values at logging time. Error logs help identify malformed request URIs, invalid client data, upstream connect failures, or rewrite/internal redirect errors.

If a request is rejected at the parser before forming a valid HTTP request, the access log might lack a corresponding entry. When testing malformed URIs, inspect both error logs and client output.

## 11. URI Testing Matrix

### 11.1. Defining Expected Results Before Running

Each test case must clearly specify:
- Exact request target.
- Host header and TLS SNI.
- Expected Nginx location.
- Current URI inside Nginx.
- Expected URI/path received by backend.
- Expected status and response marker.
- Parsed query parameters.
- Whether a redirect or internal redirect occurs.

Do not record only "200/404". A test can return 200 yet hit the wrong location or send the wrong URI upstream.

### 11.2. Sample Matrix

| Group | Request target | What to verify |
|---|---|---|
| Exact path | `/api` | Exact location or redirect policy |
| Trailing slash | `/api/` | Prefix location and canonical URL |
| Child path | `/api/users/1` | Prefix route and upstream mapping |
| Near-match prefix | `/apix` | Must not accidentally match `/api/` |
| Double slash | `/api//users` | `merge_slashes` and backend path |
| Triple slash | `/api///users` | Consistent normalization |
| Dot segment | `/api/a/../admin` | Curl preserves raw path, Nginx normalizes |
| Encoded dot | `/api/%2e%2e/admin` | Location/ACL after decode |
| Encoded slash | `/api/a%2Fb` | Segment boundary at Nginx and backend |
| Double-encoded slash | `/api/a%252Fb` | No unexpected extra decode |
| Lowercase hex | `/api/a%2fb` | Same result as uppercase hex |
| Query only | `/api/users?id=1` | Same location as request without query |
| Query order | `/search?a=1&b=2` and `/search?b=2&a=1` | Signature/cache/application semantics |
| Duplicate args | `/search?tag=a&tag=b` | Framework duplicate handling |
| Plus | `/search?q=a+b` | Space vs. literal plus per parser |
| Encoded plus | `/search?q=a%2Bb` | Literal plus sign |
| UTF-8 | `/files/caf%C3%A9.txt` | Backend decodes properly |
| Encoded question mark | `/api/a%3Fb` | Not mistakenly split as query |
| Encoded hash | `/api/a%23b` | Not treated as fragment |
| Malformed escape | `/api/%GG` | Client/parser rejects at right layer |
| Rewrite | `/legacy/users?id=1` | New URI, new location, and args |
| Proxy URI | `/api/users?id=1` | Upstream path per `proxy_pass` |
| Internal redirect | `/assets/missing.js` | `try_files` fallback and loops |

Add application-specific tests: dots in filenames, semicolon path parameters, visually equivalent Unicode characters, case sensitivity, encoded NUL, and long paths near config limits.

### 11.3. Testing Layer by Layer, Not Just End-to-End

Split tests into:
1. **Client serialization:** did the client send the right request target?
2. **Nginx parsing/matching:** which URI matched and which location ran?
3. **Proxy forwarding:** which request target/path/query did the upstream receive?
4. **Application parsing:** which route and arguments did the framework produce?
5. **Business behavior:** does the output match the application contract?

If an end-to-end test fails, use logs or backend echo to isolate the first layer diverging from expectations.

## 12. Automating Regression Tests

### 12.1. Checking Status and Response Markers

For staging routes with deterministic response markers, Bash can check statuses:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

BASE_URL="https://app.example.test"
RESOLVE="app.example.test:443:127.0.0.1"

expect_status() {
    expected="$1"
    target="$2"

    actual="$(curl --http1.1 --path-as-is \
        --resolve "$RESOLVE" \
        --connect-timeout 2 --max-time 5 \
        -sS -o /dev/null -w '%{http_code}' \
        "$BASE_URL$target")"

    if [ "$actual" != "$expected" ]; then
        printf 'FAIL target=%s expected=%s actual=%s\n' \
            "$target" "$expected" "$actual"
        return 1
    fi

    printf 'PASS target=%s status=%s\n' "$target" "$actual"
}

expect_status 200 '/health/nginx'
expect_status 200 '/api/users'
expect_status 200 '/api/users/'
~~~

Statuses in the example reflect a staging contract. Substitute the statuses defined for your application. For redirects, check status and `Location` header separately; do not follow redirects automatically in the initial test.

### 12.2. Testing Raw Request Targets

To test encoded slashes and duplicate queries more accurately, write a dedicated helper:

~~~bash
expect_target_status() {
    expected="$1"
    target="$2"

    actual="$(curl --http1.1 \
        --resolve "$RESOLVE" \
        --request-target "$target" \
        --connect-timeout 2 --max-time 5 \
        -sS -o /dev/null -w '%{http_code}' \
        "$BASE_URL/")"

    if [ "$actual" != "$expected" ]; then
        printf 'FAIL target=%s expected=%s actual=%s\n' \
            "$target" "$expected" "$actual"
        return 1
    fi

    printf 'PASS target=%s status=%s\n' "$target" "$actual"
}

expect_target_status 200 '/api/a%2Fb?tag=one&tag=two'
expect_target_status 200 '/search?q=a+b'
expect_target_status 200 '/search?q=a%2Bb'
~~~

Do not assume encoded requests must return 200. Set expected status per policy: valid routes assert expected status/response; forbidden or malformed requests assert rejection at the defined layer.

### 12.3. Checking Response Body and Upstream Path

A status code is insufficient to prove the right location ran. You can:
- Use a staging echo endpoint returning a route marker.
- Read access logs containing `$request_uri`, `$uri`, `$args`, `$upstream_addr`, and `$upstream_status`.
- Read backend logs to verify the received path/query.
- Compare body markers or JSON fields against the expected route.

Never let a test pass purely on status 200 if a fallback route might return a 200 HTML page for a wrong API request.

### 12.4. Running Tests After Relevant Changes

Run the regression suite whenever changing:
- `location`, `rewrite`, `try_files`.
- `proxy_pass` or upstream protocol.
- `merge_slashes`.
- Redirects/canonical URLs.
- Cache keys or cache bypasses.
- ACL/WAF rules.
- Nginx version, backend framework/router, or middleware.
- Fronting CDNs/load balancers.

Keep test fixtures and expected results under version control. When semantics intentionally change, update expected results through code review instead of silently deleting failing tests.

## 13. Security and Consistency Risks

### 13.1. ACL Bypasses Due to Canonicalization Differences

One layer may inspect paths before decoding while another inspects after decoding. If Nginx, WAF, CDN, and backend do not agree on decoding and normalization, the same request can be evaluated differently.

Variants to include in the security regression suite:
- Encoded slashes and backslashes.
- Encoded dot segments.
- Double encoding.
- Mixed case in hex escapes.
- Multiple consecutive slashes.
- Duplicate query parameters.
- Differing Unicode normalization.

Access control must run on the appropriate canonical representation, and backends must still enforce authorization at the application layer. Never rely on location matching as the sole protection for sensitive data.

### 13.2. Cache Keys and URI Variants

URIs differing in encoding or query order can produce different cache keys even when the application returns identical content. Conversely, if a cache key ignores a query parameter that affects content, the cache can serve another request's data.

Check:
- Does the cache key include the required path and query?
- Which query parameters are safe to ignore?
- Do `%2F` and literal slashes create two cache objects?
- Do duplicate/reordered queries affect representation?
- Are auth/cookies/tenants incorporated into the cache policy properly?
- Are cache-bypassed requests consistent with ACLs and upstream routing?

Never strip a query parameter from a cache key solely to boost hit ratio if that parameter affects content or access rights.

### 13.3. Request Signatures and Query Canonicalization

API signing typically generates signatures over method, path, query, and selected headers. If the client signs one query form while the proxy/backend canonicalizes another, valid requests can be rejected. If two layers canonicalize differently, an attacker may find a request form that passes one layer's signature/check while executing differently on another.

Align the canonicalization algorithm with the API contract:
- Percent-decoding rules.
- Re-encoding rules.
- Query parameter order.
- Handling duplicate keys and empty values.
- Trailing slashes and dot segments.
- Unicode normalization.

Nginx does not automatically guarantee application signatures remain valid after rewrites or URI replacements. Test signing across the production-like path.

### 13.4. Do Not Log Sensitive Data in Queries

Tokens, reset codes, emails, and personal data can reside in query strings. Use route/parameter redaction and do not log raw queries in production unnecessarily. When temporary debugging is needed, restrict source, duration, retention, and read access.

### 13.5. Request Limits and Parsers

Nginx limits request line/header lengths and may reject malformed requests before processing locations. When testing long URIs, unusual encodings, or many query parameters, distinguish:
- Requests rejected by the client.
- Requests rejected by proxy/CDN/WAF.
- Nginx returning 400/414.
- Backend returning errors after receiving the request.

Do not loosen global parser limits just to make a single test case pass. Verify legitimate requirements and memory/resource impacts before changing limits.

## 14. Lab: Testing URIs Through Nginx and Upstream

### 14.1. Objectives and Topology

Set up a staging Nginx in front of an echo backend. The test backend must log the request target, framework-parsed path/query, and debug headers forwarded by Nginx.

~~~text
curl / test client
       |
       v
Nginx :443
  |-- /health/nginx  -> Nginx response
  |-- /__uri_debug   -> echo backend
  |-- /api/*         -> echo backend with replaced URI prefix
  |-- /legacy/*      -> internal rewrite then re-select location
~~~

Goals are to prove:
- Query strings do not change location matching.
- Trailing slashes and double slashes can affect routing.
- Nginx normalizes paths before selecting locations.
- `proxy_pass` with a URI component replaces the path prefix.
- Rewrites can change the current URI while preserving the original request URI.
- Logs and backend echoes show the different URI forms.

Use only staging hostnames, certificates, backends, and test data. Never send path-traversal payloads to production.

### 14.2. Nginx Configuration for the Lab

Example:

~~~nginx
http {
    log_format uri_lab
        'request="$request" request_uri="$request_uri" '
        'uri="$uri" args="$args" status=$status '
        'upstream="$upstream_addr" upstream_status="$upstream_status"';

    upstream uri_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 443 ssl;
        server_name uri-test.example.test;

        ssl_certificate     /etc/nginx/tls/uri-test.crt;
        ssl_certificate_key /etc/nginx/tls/uri-test.key;

        access_log /var/log/nginx/uri-lab.log uri_lab;

        location = /__uri_debug {
            proxy_set_header X-Original-Request-URI $request_uri;
            proxy_set_header X-Normalized-URI $uri;
            proxy_set_header X-Current-Args $args;
            proxy_pass http://uri_backend;
        }

        location = /api {
            return 308 /api/;
        }

        location /api/ {
            proxy_set_header X-Original-Request-URI $request_uri;
            proxy_set_header X-Normalized-URI $uri;
            proxy_set_header X-Current-Args $args;
            proxy_pass http://uri_backend/v1/;
        }

        location /legacy/ {
            rewrite ^/legacy/(.*)$ /api/$1 last;
        }

        location / {
            return 404;
        }
    }
}
~~~

The echo backend should display the `X-Original-Request-URI`, `X-Normalized-URI`, `X-Current-Args` headers and the request target it receives. If the test backend does not print the raw request target, enable appropriate backend access logging or use a fixture capable of logging the request line.

The configuration uses illustrative certificates and backends; adjust paths and file permissions for your lab environment. Debug endpoints must never be publicly exposed in production.

### 14.3. Checking Syntax and Testing Each URI Form

Run:

~~~bash
nginx -t
~~~

Send requests with proper Host/SNI:

~~~bash
curl --resolve uri-test.example.test:443:127.0.0.1 \
  --path-as-is -sS -D - \
  'https://uri-test.example.test/api/users?id=1'
~~~

Test in sequence:
- `/api` and `/api/` to observe 308.
- `/api/users` and `/api/users/`.
- `/api//users` with `merge_slashes on`.
- `/api/a%2Fb` and `/api/a%252Fb`.
- `/api/users?id=1&tag=a&tag=b`.
- `/legacy/users?id=1` to test `rewrite ... last`.
- `/__uri_debug?x=1` to inspect debug headers.

### 14.4. Reading the Results

For `/api/users?id=1`, location `/api/` uses `proxy_pass http://uri_backend/v1/`, so the backend is expected to receive path `/v1/users` with query string `id=1`.

For `/legacy/users?id=1`, the rewrite internally changes the URI to `/api/users?id=1` and Nginx selects the new location. `$request_uri` still shows the client sent `/legacy/users?id=1`; `$uri` in the post-rewrite location reflects the current URI.

For encoded slashes and double encoding, compare:
- Original request URI in the access log.
- Normalized URI header.
- Request target/path recorded by the backend.
- Actual route/controller invoked.

If the three layers disagree, document the exact point of divergence before changing policy.

### 14.5. Lab Completion Criteria

The lab succeeds when:
1. Trailing slash tests return the expected status/redirect per contract.
2. Query strings do not alter location matching.
3. Double slashes follow the chosen `merge_slashes` setting.
4. Encoded slashes and double encoding do not bypass ACLs or route policies.
5. The backend receives the expected URI prefix after `proxy_pass`.
6. Rewrites produce the expected new URI while the original request URI remains traceable.
7. Access logs and backend logs contain enough data to explain outcomes.
8. Debug endpoints are restricted or removed after the lab.

## 15. Practice Exercises with Suggested Answers

### Exercise 1 — Do Query Strings Create Separate Locations?

Which locations do `/search?q=nginx` and `/search?q=proxy` enter?

**Hint:** Same path `/search`, so location matching is identical. The application parses the query to determine content.

### Exercise 2 — Trailing Slash Returns Redirect

The config has `location /api/` and `proxy_pass`. A request to `/api` receives 301/308.

**Hint:** Check the automatic slash redirect rule for prefix locations ending with a slash alongside upstream directives. Use an exact location if you need custom behavior.

### Exercise 3 — Two Consecutive Slashes

When does `/api//users` match location `/api/users`?

**Hint:** With default `merge_slashes on`, Nginx merges consecutive slashes before location matching. If disabled, re-test routing and backend behavior.

### Exercise 4 — Encoded Slash Crossing Segment Boundaries

An ACL protects `/api/private/` yet a client sends `/api%2Fprivate/data`.

**Hint:** Percent-decoding occurs before location matching. Test the actual location, upstream URI, and backend route; authorization must still be enforced at the application layer.

### Exercise 5 — Double Encoding

Nginx receives `/api/%252e%252e/admin` while the backend sees a path containing `..`.

**Hint:** The backend may be decoding an extra time. Align decoding counts and canonicalization across layers; do not let the backend interpret paths differently from the ACL.

### Exercise 6 — proxy_pass Replacing Path

Location `/api/` uses `proxy_pass http://backend/v1/`. What path does `/api/users` become at the backend?

**Hint:** The matched location prefix is replaced by the URI component, so the backend receives `/v1/users`.

### Exercise 7 — Duplicate Queries

A request is `/search?tag=a&tag=b`, yet the application uses only one tag.

**Hint:** This is query parser/framework semantics. Determine whether it takes first, last, list, or rejects, and test cache keys and signatures with those same semantics.

### Exercise 8 — Rewrite last

Request `/legacy/users?id=1` is rewritten to `/api/users?id=1` with the `last` flag.

**Hint:** Nginx performs an internal redirect and searches locations again. `$request_uri` keeps the original URI; `$uri` reflects the current URI after the rewrite.

### Exercise 9 — Curl and Dot Segments

You test `/api/a/../admin`, yet logs only show `/api/admin`.

**Hint:** The client may have normalized the path before sending. Use `curl --path-as-is` or `--request-target` to ensure the exact request target is sent.

### Exercise 10 — Status 200 Yet Wrong Backend Route

An encoded request returns 200, yet backend echo shows a different controller.

**Hint:** Status is insufficient. Compare request URI, normalized URI, `proxy_pass` mapping, and backend route; add response marker/route assertions.

### Exercise 11 — Query String Containing Tokens

Access logs record entire query strings in production.

**Hint:** Strip tokens and sensitive data from logs using redaction or route templates; limit retention and access permissions.

### Exercise 12 — Cache Has Two Objects for the Same Content

`/items/1?sort=asc` and `/items/1?sort=asc&trace=1` create separate cache entries even though `trace` does not affect content.

**Hint:** Review the cache key and list of ignorable parameters. Only exclude a parameter once proven it affects neither content, authorization, nor tenant isolation.

## 16. Checklist Before Changing URI Routing

- **Request target:** Have path, query, and fragment semantics been documented?
- **Normalization:** Have percent-decoding, dot segments, and `merge_slashes` been tested?
- **Slashes:** Have exact paths, trailing slashes, double slashes, and near-match prefixes been tested?
- **Queries:** Have duplicate keys, ordering, empty values, plus signs, and percent-encoding been tested?
- **Locations:** Have exact/prefix/`^~`/regex matching precedence been confirmed?
- **Rewrites:** Have `last`, `break`, `try_files`, and internal redirects been tested?
- **proxy_pass:** Have URI components and slash replacement been confirmed?
- **Backend:** Have request targets, parsed paths, and actual routes been logged?
- **Encoding:** Have encoded slashes, double encoding, UTF-8, and malformed escapes been tested?
- **Security:** Do ACLs, WAF, and backend authorization share consistent canonicalization?
- **Cache:** Does the cache key reflect only paths/queries that actually affect representations?
- **Signatures:** Do client, proxy, and backend share canonical query/path signing rules?
- **Client tools:** Were `curl --path-as-is` or `--request-target` used where needed?
- **Logs:** Are `request_uri`, `uri`, `args`, and upstream status/timing captured without leaking secrets?
- **Regression:** Has the test suite run on the exact Nginx version and backend framework?
- **Environment:** Were unusual/malformed tests confined to controlled staging/lab environments?

## 17. Summary

1. **Nginx matches locations on normalized URI paths.** Query strings and fragments do not participate in location matching.
2. **Trailing slashes and double slashes can alter routing.** Check exact locations, prefix locations, `merge_slashes`, and automatic slash redirects.
3. **Percent-encoding affects segment boundaries.** Encoded slashes, dot segments, and double encoding must be tested across all layers.
4. **URI variables describe different processing stages.** `$request_uri` preserves the original URI; `$uri` is the current normalized URI; `$args` can change via rewrites.
5. **proxy_pass with or without a URI component behaves differently.** A slash after the upstream can change the path the backend receives.
6. **Rewrites and internal redirects can select new locations.** Use `last`, `break`, and `try_files` intentionally and check the final URI.
7. **curl can skew tests if it auto-normalizes paths.** Use `--path-as-is` and `--request-target` to send the exact test request.
8. **Status codes alone do not prove right routing.** Cross-check location markers, upstream logs, and application routes.
9. **Canonicalization is a cross-layer security concern.** Nginx, WAF, cache, signature validators, and backends must agree on URI interpretation.
10. **Regression tests must run after routing changes.** Keep request targets and expected behavior in version control.

URI testing must trace the entire path from the client's request target to the route executed by the backend. By simultaneously inspecting the original URI, normalized URI, proxied URI, and parsed query, operations teams can catch routing, caching, and authorization discrepancies before they become production incidents.

**Official References:**

- [Nginx — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
- [Nginx Core module — merge_slashes and URI variables](https://nginx.org/en/docs/ngx_core_module.html)
- [Nginx — Location matching](https://nginx.org/en/docs/http/ngx_http_core_module.html#location)
- [Nginx Proxy module — proxy_pass URI processing](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)
- [Nginx Rewrite module — rewrite and internal redirect](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html)
- [Nginx Variables — request URI and arguments](https://nginx.org/en/docs/http/ngx_http_core_module.html#variables)
- [curl manual — --path-as-is and --request-target](https://curl.se/docs/manpage.html)
