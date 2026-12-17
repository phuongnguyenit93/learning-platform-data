# Location Selection Algorithm and the Impact of Declaration Order

When Nginx receives an HTTP request, it must determine whether to **serve a file, forward to a backend, block access, or apply a policy**. These decisions are normally placed inside **location** blocks. A server block may contain multiple locations matching the same URI, yet Nginx does not simply pick the location declared first, nor does it always choose the block with the longest path.

The core requirement is understanding the **location selection algorithm**: exact locations (**=**) have absolute priority; Nginx remembers the **longest prefix**; the **^~** modifier on the selected prefix can skip the regex search step; otherwise, Nginx tests regex locations (**~**, **~***) in **declaration order**; finally, it falls back to the remembered prefix if no regex matches.

This lesson is part of the **Location** chapter of the **NETWORK_PROXY_NGINX** module. Mastering this algorithm helps you configure virtual hosts, reverse proxies, upstreams, static files, caching, HTTP-layer TLS/HTTPS, access control, rate limits, WebSocket, or gRPC without letting an unintended regex send requests down the wrong processing branch. You will predict outcomes for individual URIs, run experimental configs, inspect responses, and diagnose 404, 403, or 502 errors caused by choosing the wrong location.

## 1. Within What Scope Is a Location Selected?

Before selecting a location, Nginx has already identified the **server block** for the request based on the listening address/port, TLS SNI name when using HTTPS, and the HTTP Host/:authority name. Locations are evaluated only **inside the server block handling the request**. Having a `/api/` location in another server block does not automatically move the request to that virtual host.

~~~mermaid
flowchart TD
    C["HTTP request"] --> V["Select server block by listen and host name"]
    V --> U["Normalize URI used for matching"]
    U --> L["Search for matching location"]
    L --> A{"Directives inside location"}
    A -->|"root / alias / try_files"| F["Static file or internal redirect"]
    A -->|"proxy_pass / grpc_pass"| B["Backend / gRPC service"]
    A -->|"return / deny / limit"| R["Return response or block"]
    B --> E["Response from upstream"]
    F --> E
    R --> E
~~~

For example, two requests with the same URI but different Host headers can be handled by two separate server blocks:

~~~http
GET /api/orders HTTP/1.1
Host: shop.example.test
~~~

~~~http
GET /api/orders HTTP/1.1
Host: admin.example.test
~~~

Inside each server block, **location uses the URI to select a processing branch**. It does not select by domain name, GET/POST method, query string, or Accept header, unless the configuration explicitly combines additional directives. Those factors can still affect behavior **after** the location has been chosen.

## 2. Syntax and Meaning of Each Location Type

Basic syntax:

~~~nginx
location [modifier] uri {
    # Request processing directives
}
~~~

In Nginx, the modifier determines **how matching works** and its **priority**:

| Declaration | Type | Match Condition | Role in the Algorithm |
| --- | --- | --- | --- |
| **location = /health** | Exact | URI must equal /health | Selected immediately if matched; skips prefix/regex checks |
| **location /api/** | Regular prefix | URI starts with /api/ | Candidate; Nginx keeps the longest matching prefix |
| **location ^~ /assets/** | Prefix with ^~ | URI starts with /assets/ | If this is the **longest** prefix, skips regexes and uses this prefix |
| **location ~ \.php$** | Case-sensitive regex | URI matches regular expression | Tested sequentially in declaration order if algorithm reaches regex step |
| **location ~* \.(png\|jpg)$** | Case-insensitive regex | URI matches regex case-insensitively | Same priority tier as ~ |
| **location /** | General prefix | URI starts with / | Usually the fallback when no higher-priority match exists |
| **location @backend** | Named location | Not selectable by client URL | Only used as an internal redirect target such as try_files or error_page |

**Memorable example:**

~~~nginx
location = /health       { return 200 "exact\n"; }
location /api/           { return 200 "api prefix\n"; }
location ^~ /assets/     { return 200 "assets prefix\n"; }
location ~ \.php$        { return 200 "php regex\n"; }
location ~* \.(css|js)$  { return 200 "static regex\n"; }
location /               { return 200 "fallback\n"; }
~~~

The blocks above are examples placed **inside a server block**. They only simulate branch selection with return; in real operation, the body can contain proxy_pass, root, try_files, auth_basic, allow/deny, limit_req, or caching policies.

Three notes:

1. **location = /api** is not equivalent to **location /api/**. The **=** sign requires exact URI equality, whereas prefix **/api/** requires the URI start to include a slash after api.
2. **~** and **~*** are both regexes; **~*** differs only by being case-insensitive, not by creating a new priority tier.
3. **^~** does not mean "always wins over everything"; it only blocks regex evaluation when that **^~** location itself is the longest matching prefix in the prefix search step.

## 3. Step-by-Step Location Selection Algorithm

Assume sibling locations at the same level inside the same server block; when nested locations exist, scope and per-level search rules also apply. For standard non-nested structures, the process is:

1. **Search exact:** If a URI matches a **=** location, select it immediately and end the location search.
2. **Search prefixes:** Compare prefix locations and remember the **longest matching prefix**. Writing a prefix earlier or later in the file does not give it priority over a longer prefix.
3. **Check ^~:** If the longest prefix has the **^~** modifier, use it and **do not test regexes** in that regular search scope.
4. **Test regexes in declaration order:** If the longest prefix does not have ^~, test **~** and **~*** regexes sequentially. Select the **first matching regex**; it does not look for the "longest" or "most specific" regex.
5. **Fall back to prefix:** If no regex matches, select the remembered longest prefix.

~~~mermaid
flowchart TD
    A["Normalized request URI"] --> B{"Exact location = match?"}
    B -->|"Yes"| X["Use exact location"]
    B -->|"No"| P["Find longest matching prefix, remember"]
    P --> C{"Does longest prefix have ^~?"}
    C -->|"Yes"| Y["Use ^~ prefix, skip regex"]
    C -->|"No"| G["Test regex locations in declaration order"]
    G --> D{"Any regex match?"}
    D -->|"Yes"| Z["Use first matching regex"]
    D -->|"No"| W["Use remembered longest prefix"]
~~~

**Common point of confusion:** Nginx does not scan through locations in the file and pick "the first matching block." For prefixes, match length is the criterion. For regexes, **declaration order** is the criterion among matching regexes. Exact wins immediately; ^~ takes effect at the longest-prefix check step.

Example:

~~~nginx
location /               { return 200 "root\n"; }
location /api/           { return 200 "api\n"; }
location /api/internal/  { return 200 "internal\n"; }
~~~

For **/api/internal/users**, Nginx selects prefix **/api/internal/**, regardless of whether it appears before or after /api/ in the file. For **/api/products**, it selects /api/. For **/contact**, it selects /. This is the **longest prefix** rule.

## 4. When Does Declaration Order Matter?

### 4.1. Reordering Prefixes Does Not Change the Outcome

Both layouts below still select **/api/private/** for request **/api/private/orders**, provided they belong to the same server block and the configuration is valid:

~~~nginx
# Layout A
location /api/         { return 200 "public\n"; }
location /api/private/ { return 200 "private\n"; }

# Illustrative Layout B: swapped order in the same server,
# used instead of Layout A rather than placed simultaneously.
location /api/private/ { return 200 "private\n"; }
location /api/         { return 200 "public\n"; }
~~~

The repeated locations in this example are **strictly to compare two alternatives**, not four declarations to paste together into one server block. In a running configuration, keep only **one** version.

### 4.2. Reordering Regexes Can Change the Outcome

Suppose a URI matches both an API path regex and a JSON file regex:

~~~nginx
# Option A — two regexes placed in the same server block.
location ~ \.json$ {
    return 200 "regex-json\n";
}
location ~ ^/api/ {
    return 200 "regex-api\n";
}
~~~

With **/api/orders.json**, regex **\.json$** matches first, so the result is **regex-json**. If swapped:

~~~nginx
# Option B — used instead of Option A.
location ~ ^/api/ {
    return 200 "regex-api\n";
}
location ~ \.json$ {
    return 200 "regex-json\n";
}
~~~

The same request **/api/orders.json** now enters **regex-api**. The regex placed earlier wins when **both match**. There is no automatic rule favoring a "more specific" or longer regex expression.

### 4.3. Regex Can Beat a Regular Prefix Regardless of Before/After Placement

~~~nginx
location /api/ {
    return 200 "prefix-api\n";
}
location ~* \.js$ {
    return 200 "regex-js\n";
}
~~~

For **/api/app.js**, prefix **/api/** matches, but because there is no ^~, Nginx still tries regexes; **\.js$** matches so **regex-js** is chosen. Placing the regex above the prefix does not alter this result. If the goal is for all /api/ URIs to go to the backend, design rules so regexes cannot claim the request, such as using prefix **^~ /api/** in a structure with no longer prefix interfering.

### 4.4. ^~ Only Takes Effect When It Is the Longest Prefix

~~~nginx
location ^~ /assets/ {
    return 200 "assets\n";
}
location /assets/previews/ {
    return 200 "previews\n";
}
location ~* \.js$ {
    return 200 "regex-js\n";
}
~~~

- **/assets/main.js**: longest prefix is **^~ /assets/** so **assets** is used without testing regexes.
- **/assets/previews/photo.jpg**: longest prefix is **/assets/previews/**; regex \.js$ does not match so **previews** is used.
- **/assets/previews/app.js**: longest prefix is **/assets/previews/** **without ^~**, so regex \.js$ is still tested and **regex-js** is chosen.

You cannot conclude that "whenever any ^~ matches, all regexes are skipped." You must find the **longest prefix** first. When using nested locations, per-level regex evaluation rules also apply, so diagram or verify the full configuration rather than mechanically applying flat examples.

## 5. Experimental Example: Predicting the Location for Each URI

The following configuration creates a server listening only on **127.0.0.1:8088**, independent of DNS, certificates, or backends. Each location returns its own name, allowing exact observation of the algorithm. Place the snippet below inside a file included **within the http context** of Nginx on a test machine; do not add a new http block if the file is already included inside http.

~~~nginx
server {
    listen 127.0.0.1:8088 default_server;
    server_name _;
    default_type text/plain;

    location = /health {
        return 200 "match=exact-health\n";
    }

    location ^~ /assets/ {
        return 200 "match=assets-prefix\n";
    }

    location /api/ {
        return 200 "match=api-prefix\n";
    }

    # Regex 1: tested before regex 2 if regex step is reached.
    location ~* \.(css|js)$ {
        return 200 "match=regex-static\n";
    }

    # Regex 2: only selected if regex 1 does not match.
    location ~ ^/api/v[0-9]+/ {
        return 200 "match=regex-api-version\n";
    }

    location / {
        return 200 "match=fallback\n";
    }
}
~~~

After placing the configuration in the test environment, check and reload with the appropriate management tool:

~~~bash
sudo nginx -t
sudo nginx -s reload

curl -sS http://127.0.0.1:8088/health
curl -sS http://127.0.0.1:8088/assets/app.js
curl -sS http://127.0.0.1:8088/api/users
curl -sS http://127.0.0.1:8088/api/v2/users
curl -sS http://127.0.0.1:8088/api/v2/main.js
curl -sS http://127.0.0.1:8088/contact
~~~

If Nginx is managed by systemd and the service unit supports reload, you can use **systemctl reload nginx** instead of sending a signal directly. There is no need to invoke both reload commands for one change. Those URLs only work when the test server block is actually running and port 8088 is free.

| Client Requested URI | Selected Location | Reason |
| --- | --- | --- |
| **/health** | exact-health | Exact **= /health** wins immediately |
| **/health?check=1** | exact-health | Query string does not participate in location matching |
| **/assets/app.js** | assets-prefix | Longest prefix **^~ /assets/** blocks .js regex |
| **/api/users** | api-prefix | Prefix /api/ matches, neither regex matches |
| **/api/v2/users** | regex-api-version | Regex 1 does not match; regex 2 matches |
| **/api/v2/main.js** | regex-static | Both regexes match, regex 1 declared first |
| **/api/health.js** | regex-static | Prefix /api/ overridden by .js regex |
| **/style.css** | regex-static | Regex 1 matches, prefix is only / |
| **/contact** | fallback | No exact/regex or specific prefix |
| **/api** | fallback | Prefix **/api/** does not match **/api** |

These results match the **non-nested** configuration used in the test. If you add rewrite or try_files causing internal redirects, the algorithm may run again with the new URI.

To demonstrate **regex ordering**, swap the positions of the two regex blocks in the lab file, run **nginx -t**, and reload. Request **/api/v2/main.js** again: before swapping it receives **regex-static**, after swapping it receives **regex-api-version**. Requests matching only one regex retain their results.

## 6. Which URI Is Actually Matched?

Nginx selects a location based on the **normalized URI**, not simply the entire URL shown in the browser. During normalization, Nginx may:

- Decode **%XX** sequences in the path.
- Resolve **.** and **..** segments in the path.
- Merge consecutive slashes if **merge_slashes on** (the default); when merge_slashes is off, matching outcomes can differ.

For example, the request **/api/orders?sort=desc&page=2** still matches locations against path **/api/orders**; **?sort=desc&page=2** is the query string. Likewise, URL encoding and dot segments must be understood according to how Nginx normalizes URIs before matching.

| Variable / Concept | Meaning When Debugging |
| --- | --- |
| **$request_uri** | Original request URI including query string; useful to inspect what the client sent |
| **$uri** | Nginx's current normalized URI; can change after rewrite/internal redirect |
| **$args** | Current query string |
| **$request** | HTTP request line (usually contains method, URI, version) |

Do not use **$request_uri** alone to predict prefix/regex matches while ignoring normalization. When testing encoded paths like **%2e**, review security handling at both proxy and backend because the two layers may normalize differently. Avoid putting unusual encoded strings into access control rules without real testing.

### Distinguishing URI, Path, and HTTP Method

Nginx does not select a different location merely because a request is **POST** instead of **GET** when both share the same URI; directives inside the location can treat them differently. Similarly, **Host** chooses the server block, and only then is the location algorithm applied.

In typical Linux environments, prefix locations match paths case-sensitively; **~*** creates case-insensitive regexes. Some platforms differ in prefix matching, so if a configuration depends on case, check the OS and actual Nginx behavior.

## 7. Location and Reverse Proxy: Do Not Let Regex Send Requests to the Wrong Backend

Here is a real-world bug when configuring Nginx as an API reverse proxy:

~~~nginx
upstream api_backend {
    server 127.0.0.1:9000;
}

server {
    listen 127.0.0.1:8089;
    server_name _;

    location /api/ {
        proxy_pass http://api_backend;
    }

    location ~* \.(css|js|json)$ {
        root /srv/www;
        expires 1h;
    }
}
~~~

URIs **/api/orders** and **/api/orders.json** do not necessarily enter the same branch. **/api/orders** goes to the API backend, whereas **/api/orders.json** is claimed by the static file regex, causing Nginx to look up **/srv/www/api/orders.json** and potentially return 404. The bug lies in **location selection**, not necessarily a missing route on the backend.

If the architecture requirement is **all paths starting with /api/ go to the API**, you can fix it:

~~~nginx
location ^~ /api/ {
    proxy_pass http://api_backend;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
}

location ~* \.(css|js|json)$ {
    root /srv/www;
    expires 1h;
}
~~~

In this flat two-location layout, **^~ /api/** is the longest prefix for URI /api/orders.json, so the static regex is not checked. However, if a **longer** prefix like **location /api/special/** is added without ^~, revisit the algorithm: the longer prefix becomes the candidate, and regexes may be tested.

### 7.1. Location Trailing Slash and proxy_pass Are Two Different Things

~~~nginx
location /api/ {
    proxy_pass http://api_backend;
}
# /api/orders -> backend receives /api/orders

location /api/ {
    proxy_pass http://api_backend/;
}
# /api/orders -> backend receives /orders
~~~

These two versions **must be used as alternatives**, not declared as duplicate locations in one server block. In a normal prefix location, when proxy_pass has the URI part **/**, the matched /api/ prefix is replaced with /. When proxy_pass has no URI, Nginx normally forwards the request URI under the no-URI proxy_pass mechanism; rewrites can modify the forwarded URI.

Additionally, Nginx has an **append-slash redirect** behavior when a prefix location ending with **/** is handled by proxy_pass (or certain similar upstream directives) and the client requests the exact prefix **without a slash**. For example, **/api** can be redirected **301** to **/api/**. If you want to handle /api differently, declare a separate exact location:

~~~nginx
location = /api {
    return 301 /api/;
}

location /api/ {
    proxy_pass http://api_backend;
}
~~~

This is behavior tied to location and upstream directives, not a rule saying "prefix /api/ matches /api" in the matching algorithm; **/api/** itself does not prefix-match **/api**.

### 7.2. Regex Location and proxy_pass

In a regex location, Nginx has no fixed prefix to substitute in the URI generally. When using proxy_pass inside a regex location, you normally must use **proxy_pass without a URI part**, for example:

~~~nginx
location ~ ^/api/v[0-9]+/ {
    proxy_pass http://api_backend;
}
~~~

Do not arbitrarily write **proxy_pass http://api_backend/** with a **/** URI inside a regex location: Nginx restricts determining the URI part to replace and may reject the configuration. If path transformation is needed, design explicit rewrites and forwarding rules and verify the actual URI the backend receives.

## 8. try_files, rewrite, and Internal Redirects Can Trigger Location Selection Again

An HTTP request does not necessarily go through **just one** location lookup. Several directives can generate an **internal redirect** to a new URI, causing Nginx to rerun location selection.

### 8.1. try_files and SPA Fallbacks

~~~nginx
server {
    listen 127.0.0.1:8090;
    root /srv/spa;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location ~ \.html$ {
        add_header X-Handler "regex-html" always;
        try_files $uri =404;
    }
}
~~~

With **/dashboard**, if no corresponding file or directory exists, try_files internally redirects to **/index.html**. The new URI ends in **.html**, so Nginx can select **location ~ \.html$** during the internal redirect. If /srv/spa/index.html exists, the response is served, yet the **X-Handler: regex-html** header reveals that the final branch changed.

This explains why a configuration that looks like "requests go to location /" sometimes ends up subject to policies in a regex location afterward. When combining an SPA fallback with caching, auth, or custom headers, check the location chosen after the internal redirect as well.

### 8.2. Named Locations Are Internal Targets

~~~nginx
upstream app_backend {
    server 127.0.0.1:9000;
}

server {
    listen 127.0.0.1:8091;
    root /srv/site;

    location / {
        try_files $uri @app;
    }

    location @app {
        proxy_pass http://app_backend;
    }
}
~~~

A direct request to **/@app** does not select **location @app** on its own. Nginx only jumps to this **named location** from internal processing (here try_files when the file does not exist). Named locations also have their own restrictions on directives allowed inside, such as the URI part of proxy_pass.

### 8.3. rewrite with last and break

For the **rewrite** directive from the rewrite module:

~~~nginx
location /old/ {
    rewrite ^/old/(.*)$ /new/$1 last;
}

location /new/ {
    return 200 "new-location\n";
}
~~~

**last** requests searching for a location again with the rewritten URI, so **/old/product** can be processed in **/new/**. By contrast, **break** stops the current rewrite cycle without **restarting location lookup solely due to that rewrite**; subsequent steps continue in the current context depending on other directives.

**error_page**, **index**, and some other modules can also generate internal redirects. When debugging, ask both **"What was the initial location?"** and **"After rewrite/try_files, was the request transferred to another URI or named location?"** Misconfigured rewrites can cause internal redirect loops; Nginx caps internal redirect counts to prevent infinite loops.

## 9. root, alias, and Security Depend on the Selected Location

Once a location is determined, **root** and **alias** directives govern how the URI maps to the filesystem:

~~~nginx
location /assets/ {
    root /srv/www;
}
# /assets/app.js -> /srv/www/assets/app.js

location /media/ {
    alias /srv/uploads/;
}
# /media/image.jpg -> /srv/uploads/image.jpg
~~~

These are two different location blocks, which can sit in the same server block. With **root**, the URI is appended to the root path; with **alias**, the location prefix is replaced by the alias path. An unexpected location match can cause files to be looked up in the wrong directory; that is why matching errors must be separated from file mapping errors.

### 9.1. A Regex Can Bypass an Access-Control Prefix

Suppose:

~~~nginx
server {
    listen 127.0.0.1:8092;
    root /srv/www;

    location /private/ {
        deny all;
    }

    location ~ \.txt$ {
        try_files $uri =404;
    }
}
~~~

For **/private/notes.txt**, prefix /private/ matches without ^~, so regex **\.txt$** is tested and matches. The request can enter the regex location, which **lacks deny all**. If the file exists and no additional protection policy applies, Nginx may serve unintended content. Simply seeing **deny all** in location /private/ is not enough to prove all child paths are blocked.

A clear fix for the non-nested model:

~~~nginx
location ^~ /private/ {
    deny all;
}

location ~ \.txt$ {
    try_files $uri =404;
}
~~~

Now **^~ /private/** is the longest prefix for **/private/notes.txt**, regexes are skipped, and the deny rule takes effect. If the configuration has longer prefixes, nested locations, or internal redirects, trace the full path to guarantee no branch bypasses the policy. Protecting business resources also requires authentication, backend authorization, and filesystem protection.

### 9.2. Auth, Cache, and Rate Limits Can Be Applied in the Wrong Place

Similarly, if **location /admin/** sets auth_basic while an external regex **~ \.json$** captures **/admin/report.json**, the request can enter an unprotected location. If **location /api/** sets limit_req while a static file regex wins **/api/data.js**, the API can evade the desired rate limit. If a static regex enables caching for personalized data URIs, responses can be stored under an inappropriate policy.

Therefore, **location matching is part of the security and operational boundary**, not just aesthetic routing. Test sensitive URLs with all sorts of suffixes like .js, .json, .txt, uppercase characters, and encoded paths; backend data authorization must still be enforced independently of Nginx.

## 10. How to Diagnose Which Location Is Actually Selected

Nginx **does not have a standard variable named $location** that automatically holds the matched location label. To identify which branch handles a request, the easiest way in a lab is to place distinct **return** responses as in section 5, or add distinct headers per location:

~~~nginx
location ^~ /api/ {
    add_header X-Lab-Location "api-prefix" always;
    proxy_pass http://api_backend;
}

location ~* \.(css|js)$ {
    add_header X-Lab-Location "regex-static" always;
    root /srv/www;
}
~~~

In the test environment, inspect headers:

~~~bash
curl -i http://127.0.0.1:8089/api/orders
curl -i http://127.0.0.1:8089/api/app.js
~~~

Remember that when using **return 200** to test locations, backends, upstreams, and the filesystem are not invoked. When switching to the real configuration, also inspect status, body, headers, and backend logs. Header X-Lab-Location is strictly for diagnostics; remove it in production when you do not want to expose routing structure.

Other verification methods:

1. **nginx -t** to verify syntax and referenced files before applying.
2. **nginx -T** to inspect the entire configuration and regex order after includes; note output may contain sensitive details.
3. **curl -i** to compare URIs with or without slash, query strings, .json/.js suffixes, and paths with uppercase letters.
4. **Access log / error log** to see which upstream received the request, status, and file-open errors; variables like **$uri**, **$request_uri**, **$upstream_addr**, and **$upstream_status** are useful.
5. **Debug-level error log** only when supported by the build and truly necessary, in a controlled environment; debug logs can be huge and contain sensitive data.

Example:

~~~nginx
# Placed in the http context to record additional operational data.
log_format routing '$request request_uri="$request_uri" uri="$uri" '
                   'status=$status upstream="$upstream_addr" '
                   'upstream_status="$upstream_status"';
access_log /var/log/nginx/routing.log routing;
~~~

**$uri** can be the URI after rewrites or internal redirects; **$request_uri** usually reflects the original URI sent by the client. If they differ, investigate internal redirects before concluding a regex or prefix matched the initial request wrongly.

## 11. Common Bugs and Their True Root Causes

| Symptom | Possible Matching Cause | Where to Check |
| --- | --- | --- |
| API returns 404 even though backend has the route | Static regex intercepts /api/*.json before /api/ prefix | Test URI without suffix, mark branch with a header |
| A private path is readable | Another regex bypasses deny/auth prefix | Inspect ^~, regexes, and internal redirects |
| /api goes to fallback while /api/ reaches backend | Prefix /api/ does not match /api; auto redirect may exist with proxy_pass | Check exact location and slash |
| Adding a new regex breaks an old URI | New regex placed before existing regex | Check regex order via nginx -T |
| Moving a prefix in the file does not change result | Longest prefix still wins regardless of file order | Check lengths of matching prefixes |
| Image returns 404 even though file exists | Request enters different location, root/alias mapped wrongly | Compare $uri, root/alias, and disk path |
| An SPA request receives .html location headers | try_files internally redirects to /index.html, re-matching | Check fallback and URI logs |
| One route returns 502 while similar route does not | Request proxied to different upstream due to different location | Check proxy_pass, upstream_addr, and backend logs |
| GET works but POST is blocked | Not necessarily location; could be limit_except, auth, upstream, or app logic | Compare methods and directives in selected location |
| Encoded path behaves differently than expected | Nginx URI is normalized before matching | Check $request_uri, $uri, merge_slashes, and logs |

A practical investigation workflow: identify the **right server block**; record **client-sent URI** and **Nginx current URI**; list candidate exact/prefix/regex locations; trace the algorithm by hand; check **rewrite/internal redirects**; and only then investigate **upstream** or **filesystem**.

## 12. Prediction Exercise Before Running Nginx

Consider sibling locations in a server block:

~~~nginx
location = /api/status      { return 200 "exact\n"; }
location ^~ /admin/         { return 200 "admin\n"; }
location /api/              { return 200 "api\n"; }
location /api/v2/           { return 200 "api-v2\n"; }
location ~* \.(js|css)$     { return 200 "static\n"; }
location ~ ^/api/v[0-9]+/   { return 200 "version-regex\n"; }
location /                  { return 200 "fallback\n"; }
~~~

Predict the following URIs **before looking at the answers**:

| URI | Expected Result | Why? |
| --- | --- | --- |
| /api/status | exact | Exact selected immediately |
| /api/status?verbose=1 | exact | Query string does not change location |
| /api/users | api | Longest prefix /api/; regexes do not match |
| /api/v2/users | version-regex | Longest prefix /api/v2/ lacks ^~; second regex matches |
| /api/v2/app.js | static | First regex matches before version regex |
| /admin/app.js | admin | Longest prefix ^~ /admin/ blocks regexes |
| /api | fallback | /api/ does not match /api in this return-based example |
| /products/main.css | static | CSS regex matches |
| /contact | fallback | Only / prefix matches |

**Try Variation 1:** Change **location /api/v2/** to **location ^~ /api/v2/**. Then both **/api/v2/users** and **/api/v2/app.js** choose **api-v2**, because it is the longest prefix and has ^~.

**Try Variation 2:** Keep the original config, but move regex **~ ^/api/v[0-9]+/** above the static file regex. For **/api/v2/app.js**, the result changes to **version-regex**. Requests to **/admin/app.js** still use **admin** because ^~ skips the entire regex evaluation step.

**Try Variation 3:** Add a regular prefix **location /admin/reports/**. For **/admin/reports/app.js**, the longest prefix is now **/admin/reports/** without ^~, so the static regex can win even though **^~ /admin/** exists.

These exercises highlight three independent rules: **prefix length**, **modifier of the longest prefix**, and **regex order**. Do not collapse all three into "whichever block is written first wins."

## 13. Self-Check Questions

1. How does exact **location = /health** differ from prefix **location /health** when receiving **/healthcheck**?
2. Among prefixes **/**, **/api/**, and **/api/v2/**, which prefix candidate does **/api/v2/orders** choose?
3. Why can **location /api/** be overridden by **location ~ \.json$**?
4. Does **^~** block all regexes if a longer prefix without ^~ also matches?
5. Between two regexes that both match a URI, does Nginx select by expression length or declaration order?
6. How does **~*** differ from **~**?
7. Why does **/health?detail=1** still match exact **/health**?
8. Distinguish **$request_uri** and **$uri** when a request goes through rewrite/try_files.
9. Can **location @backend** be directly selected by a client URL?
10. Why can **proxy_pass http://backend/** send a different path to the backend than **proxy_pass http://backend**?
11. Why can a prefix containing **deny all** still risk being bypassed by another regex?
12. If an SPA route after fallback receives headers from a .html regex, which step caused the location to be selected again?

To design reliable locations, verify the **server block**, **normalized URI**, **exact**, **longest matching prefix**, **^~**, and **regex order** before concluding where a request lands. Then check rewrites/internal redirects and any proxy, cache, auth, rate limit, and logging policies applied at the final location. Mastering this algorithm lets you explain behavior changes from Nginx configuration rather than guessing when an API or static file unexpectedly returns 404, 403, or 502.
