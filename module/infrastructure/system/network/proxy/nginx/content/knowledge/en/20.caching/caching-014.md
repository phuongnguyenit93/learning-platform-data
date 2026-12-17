# Deleting or Invalidating Cache: Key Rotation, Expiration, and Purge Feature Limitations

## 1. Why Is Cache Invalidation Needed?

In the **NETWORK_PROXY_NGINX** module, Nginx is practiced as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and pre-backend troubleshooting. When content at the origin changes, caches may still hold old copies and keep serving them to clients. Operations must understand when an old cached copy stops being served, when files are removed from disk, and how to handle situations requiring immediate updates.

Common scenarios:

- A product page changed its price, yet Nginx keeps serving the old copy.
- A configuration file or image was replaced at the same URL.
- An API that used to be public now contains private data.
- A new release needs to invalidate all responses belonging to the previous version at once.
- A transient error response was cached and continues appearing after the origin recovered.
- Multiple cache layers such as browsers, CDNs, and Nginx update at different times.

**Cache invalidation** is making a cache entry no longer usable to serve responses for new requests. **Purge** is a proactive invalidation method targeting a cache key. Neither concept equates to immediately deleting every cache file from the filesystem.

This lesson focuses on three groups of methods:

1. Setting reasonable TTLs and lifetimes so responses expire naturally.
2. Changing the cache key or namespace so new requests no longer match old entries.
3. Using purge when supported by the Nginx platform, while understanding version and deployment package limitations.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish expired responses, inactive cache entries, eviction, and purge.
- Explain the roles of Cache-Control, Expires, X-Accel-Expires, and proxy_cache_valid.
- Understand why inactive is not TTL.
- Invalidate cache by changing the cache key or namespace.
- Use content-hashed URLs to safely replace static content.
- Distinguish proxy_cache off, proxy_cache_bypass, and proxy_no_cache.
- Recognize purge feature limitations in Nginx open source.
- Configure key/wildcard purge when using a supported package.
- Secure purge endpoints and prevent accidental cache deletion.
- Handle multi-layer caches and in-flight concurrent requests.
- Test invalidation, TTL, cache status, and cleanup using curl/logs.

## 2. Distinguishing Expiration, Inactivity, Eviction, and Purge

The following terms are often used interchangeably, yet describe distinct events.

| Mechanism | What Happens? | Might Entry Remain on Disk? | Next Request |
| --- | --- | --- | --- |
| Freshness expiration | Entry transitions to stale per TTL/cache headers | Yes | Nginx must fetch a fresh copy or revalidate; stale may be used if policy permits. |
| Inactive cleanup | Entry unaccessed within configured inactive window | May be deleted | Subsequent request must create a new cache entry from upstream. |
| Size-based eviction | Cache manager deletes least-used entries when exceeding max_size or low on space | Selected entries are deleted | Subsequent request must re-fetch the response. |
| Purge | An authorized command renders matching entry unusable in cache | With wildcards, files may remain on disk until cleanup | New requests must not receive purged entries. |
| Cache key rotation | New requests use a different key, so they never look up old entries | Yes | New requests create entries under the new key. |

Diagram:

~~~text
Response cached
       |
       v
  Entry still fresh?
    /          \
  Yes           No
  |              |
Reuse       Revalidate or fetch new
                 |
                 v
         Old entry still retained?
            /          \
          Yes           No
          |              |
 Wait for cleanup/     Cache MISS
 eviction or purge     and fetch from origin
~~~

A stale entry is not necessarily deleted from disk immediately. Likewise, a cache file unaccessed for a long time can be deleted even while the response still has remaining freshness. Choose the right mechanism for your operational goal.

## 3. TTL: The Standard Way for Cache to Expire Automatically

TTL (time to live) defines how long a response is treated as fresh. In Nginx proxy cache, lifetimes can come from:

1. **X-Accel-Expires** sent by upstream.
2. **Cache-Control** or **Expires** in the response.
3. **proxy_cache_valid** acting as a fallback duration by HTTP status when upstream supplies no appropriate freshness policy.

For example, origin sends:

~~~http
Cache-Control: public, max-age=300
~~~

Nginx can reuse the response for 300 seconds while the entry remains fresh. Once expired, the next request must fetch a fresh copy or revalidate per configuration.

A fallback configuration:

~~~nginx
location /catalog/ {
    proxy_cache catalog_cache;

    proxy_cache_valid 200 301 302 5m;
    proxy_cache_valid 404 30s;

    proxy_pass http://catalog_origin;
}
~~~

In this example, 200/301/302 responses have a 5-minute fallback duration and 404 has 30 seconds. If the origin emits an active X-Accel-Expires, Cache-Control, or Expires, check precedence before expecting proxy_cache_valid to apply.

### 3.1. X-Accel-Expires

The origin can control Nginx cache duration using:

~~~http
X-Accel-Expires: 60
~~~

The value is in seconds. A value of 0 instructs Nginx not to cache the response. If the value starts with **@**, Nginx interprets it as an absolute Unix Epoch timestamp in seconds until which the response may be cached. X-Accel-Expires takes higher precedence than other freshness headers and proxy_cache_valid.

Example:

~~~http
X-Accel-Expires: 0
Cache-Control: no-store
~~~

If the origin emits these headers, Nginx should not store the response per the corresponding policy. Do not use X-Accel-Expires to mask an application generating personalized content or emitting wrong Cache-Control headers.

### 3.2. Does changing TTL delete old entries immediately?

No. When changing configuration from:

~~~nginx
proxy_cache_valid 200 1h;
~~~

to:

~~~nginx
proxy_cache_valid 200 30s;
~~~

previously created cache entries do not automatically have their freshness metadata recalculated merely because the config file changed. Existing entries may still obey their stored lifetimes until they go stale, get replaced, get purged, or get cleaned up.

If policy changes must take effect immediately, consider rotating the cache key/namespace or using supported purging. Then verify fresh responses using cache status and origin content.

### 3.3. Expired TTL does not mean immediate file deletion

When TTL expires:

- The entry is no longer fresh.
- Nginx can contact upstream to fetch a fresh copy.
- With revalidation enabled and ETag/Last-Modified present, Nginx can send conditional requests.
- If policy permits stale serving, Nginx can return stale copies in certain scenarios.
- The old cache file may remain on disk until replaced or cleaned up.

Example enabling revalidation:

~~~nginx
location /news/ {
    proxy_cache news_cache;
    proxy_cache_revalidate on;
    proxy_cache_valid 200 5m;

    proxy_pass http://news_origin;
}
~~~

Revalidation verifies an old response remains usable. It is not a purge command and does not guarantee content updates immediately the moment the origin changes.

## 4. inactive and max_size: Cache Cleanup Mechanisms

Two parameters of proxy_cache_path are often confused with TTL:

~~~nginx
proxy_cache_path /var/cache/nginx/catalog
    keys_zone=catalog_cache:50m
    max_size=5g
    inactive=30m;
~~~

### 4.1. inactive

**inactive** specifies how long a cache entry can go unaccessed before being deleted from cache, regardless of whether the entry is fresh or stale.

Example:

~~~nginx
proxy_cache_path /var/cache/nginx/catalog
    keys_zone=catalog_cache:50m
    inactive=30m;
~~~

If an entry goes unaccessed for 30 minutes, Nginx can delete it. The default for inactive is 10 minutes if omitted.

Points to remember:

- inactive measures time unused.
- TTL measures response freshness duration.
- A fresh entry unaccessed long enough can still be deleted.
- A stale entry accessed frequently can stay on disk and be revalidated as needed.

### 4.2. max_size

**max_size** sets a target capacity limit for cache on the filesystem:

~~~nginx
proxy_cache_path /var/cache/nginx/catalog
    keys_zone=catalog_cache:50m
    max_size=5g
    inactive=30m;
~~~

The cache manager monitors capacity and deletes least recently accessed entries when exceeding the limit or short on disk space. Cleanup runs in batches, so usage can temporarily exceed max_size between manager cycles.

max_size is not a freshness policy and does not guarantee a specific entry will be deleted on cue. It is a capacity management mechanism.

### 4.3. keys_zone is not cache file capacity

In configuration:

~~~nginx
proxy_cache_path /var/cache/nginx/catalog
    keys_zone=catalog_cache:50m
    max_size=5g;
~~~

- **keys_zone=50m** is shared memory storing metadata of cache keys.
- **max_size=5g** is the target limit for cached data on disk.

Increasing keys_zone does not increase disk cache file capacity. Increasing max_size does not increase how many metadata keys shared memory can hold.

## 5. Changing the Cache Key to Invalidate an Old Cache Generation

The cache key determines which response is reused. Changing the key stops new requests from looking up entries created under the old key.

Example current key:

~~~nginx
proxy_cache_key "$scheme$host$request_uri";
~~~

A cache version can be prepended:

~~~nginx
proxy_cache_key "catalog-v2|$scheme|$host$request_uri";
~~~

When releasing a new version, switch to:

~~~nginx
proxy_cache_key "catalog-v3|$scheme|$host$request_uri";
~~~

All new requests use the v3 namespace. Entries belonging to v2 are no longer referenced by new keys.

### 5.1. Using a generation variable to rotate versions centrally

You can declare a variable in the http context:

~~~nginx
http {
    map $host $cache_generation {
        default catalog-v3;
    }

    proxy_cache_path /var/cache/nginx/catalog
        keys_zone=catalog_cache:50m
        max_size=5g
        inactive=1h;

    server {
        location / {
            proxy_cache catalog_cache;
            proxy_cache_key "$cache_generation|$scheme|$host$request_uri";
            proxy_pass http://catalog_origin;
        }
    }
}
~~~

When needing to logically invalidate the entire catalog cache area, change the default value to **catalog-v4**, validate config, and reload. New requests use the new key.

### 5.2. Does changing the key delete old files?

No. Changing the key prevents old entries from being found via new keys, yet files on disk may remain. Old files will be cleaned up by inactive, max_size/LRU, or a suitable purge mechanism.

The advantage of key versioning is **fast logical invalidation** without immediately scanning/deleting masses of cache files. The disadvantage is that during the transition, old cache files still occupy disk space.

### 5.3. Synchronizing generations across Nginx instances

If the system has multiple Nginx nodes:

- All nodes must switch to the same generation when cluster-wide invalidation is the goal.
- If one node retains the old key, clients routed to that node can still get old responses.
- For rolling deploys, clearly account for the window where two generations coexist.
- Check upstream CDNs, as CDNs maintain their own cache keys and TTLs.

Do not change the key on one node and conclude the entire system's cache is invalidated.

## 6. Versioned URLs and Content Hashes for Static Assets

For static files such as JavaScript, CSS, images, and fonts, a durable approach is generating a new URL whenever content changes.

Old build example:

~~~text
/assets/app.81f2a0.js
/assets/site.19bd34.css
~~~

New build:

~~~text
/assets/app.c5a9e1.js
/assets/site.4b70d2.css
~~~

Because the new URL produces a new cache key, browsers/CDNs/Nginx fetch the fresh representation without needing to purge old URLs.

Responses can be cached long-term:

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

Use immutable only when the exact same URL will never be overwritten with new content.

### 6.1. Stable URLs require a different strategy

For endpoints keeping fixed URLs such as:

~~~text
/api/catalog
/images/logo.svg
/config/runtime.json
~~~

if content changes at the same URL, you need appropriate TTLs, revalidation, key generations, or purging. Do not configure one-year caching on URLs that can be overwritten without a versioning mechanism.

### 6.2. Query versioning

URLs can be versioned via query:

~~~text
/assets/app.js?v=42
/assets/app.js?v=43
~~~

This works only when cache keys retain the query string. If the cache key uses $uri without query, both requests can share an entry. Check both proxy_cache_key and your CDN's cache key.

## 7. Disabling Caching Does Not Mean Deleting Cache

Three directives serve different purposes:

| Directive | Controls | What It Does Not Do |
| --- | --- | --- |
| proxy_cache off | Disables caching in the current context, overriding inherited caching from parent levels | Does not delete existing cache files on disk. |
| proxy_cache_bypass | Skips reading response from cache when condition is true | Does not prevent upstream responses from being written to cache. |
| proxy_no_cache | Prevents storing upstream response when condition is true | Does not prevent requests from reading an existing entry. |

Example:

~~~nginx
location /dynamic/ {
    proxy_cache off;
    proxy_pass http://application;
}
~~~

This location does not use proxy cache. Old cache files in the zone can remain and are cleaned up per cache management mechanics.

If you only want a request to check origin without using existing entries, use proxy_cache_bypass. If you do not want that request's response stored, add proxy_no_cache. The two directives are commonly paired together.

~~~nginx
map $arg_refresh $refresh_cache {
    default 0;
    1       1;
}

location /catalog/ {
    proxy_cache catalog_cache;

    proxy_cache_bypass $refresh_cache;
    proxy_no_cache $refresh_cache;

    proxy_pass http://catalog_origin;
}
~~~

Requests with query **?refresh=1** skip cache on read and do not save the new response. This is an illustrative example; never leave a public query parameter as an unrestricted refresh mechanism in production.

## 8. Purge: Invalidating Entries by Cache Key

Purge is an active operation instructing Nginx to remove a cache entry matching a cache key.

In Nginx, the relevant directive is:

~~~nginx
proxy_cache_purge $condition;
~~~

When the purge condition evaluates to at least one non-empty, non-0 value, Nginx treats the request as a purge command. Upon success, the response is typically **204 No Content**.

### 8.1. Important limitation: built-in purge requires a commercial subscription

The **proxy_cache_purge** directive and wildcard cache purger parameters are listed in Nginx documentation as features belonging to a **commercial subscription**.

Therefore:

- Do not assume an open source Nginx binary includes the proxy_cache_purge directive by default.
- On unsupported builds, nginx -t will report an unknown directive error.
- NGINX Plus/commercial builds may provide this feature depending on package and version.
- On Nginx open source, use versioned keys/URLs, TTLs, and cleanup; if key-based HTTP PURGE is mandatory, evaluate third-party modules or a cache layer with an invalidation API.

This is a product limitation to verify before writing configs. Do not copy PURGE examples onto an unsupported binary and deploy.

### 8.2. Purge configuration on supported builds

The following example illustrates Nginx's purge directive model:

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/site
        keys_zone=site_cache:50m
        max_size=5g
        inactive=1h;

    map $request_method $purge_method {
        PURGE   1;
        default 0;
    }

    upstream application {
        server 10.20.1.11:8080;
    }

    server {
        listen 443 ssl;
        server_name cache.example.test;

        location / {
            proxy_pass http://application;

            proxy_cache site_cache;
            proxy_cache_key "$scheme$host$request_uri";

            proxy_cache_valid 200 5m;
            proxy_cache_purge $purge_method;
        }
    }
}
~~~

In this example:

- GET requests populate or read cache entries.
- A PURGE request with the same scheme, host, and request URI targets the exact same cache key.
- When the purge condition is true, Nginx removes the corresponding entry.
- The next GET request must fetch content from the origin and populate a new entry.

Do not use this configuration on Nginx open source if the binary lacks the corresponding commercial feature.

### 8.3. Sending a purge command

~~~bash
curl -i -X PURGE https://cache.example.test/catalog/item-42
~~~

If purge succeeds, the result is typically:

~~~http
HTTP/1.1 204 No Content
~~~

Then re-test:

~~~bash
curl -i https://cache.example.test/catalog/item-42
curl -i https://cache.example.test/catalog/item-42
~~~

The first request after purge is typically MISS and fetches fresh content from origin; the subsequent request can be HIT.

Exact results depend on whether the entry existed, the cache key, configuration, and upstream state. Do not treat status 204 as proof that every cache layer on the Internet has been purged.

## 9. Protecting Purge Endpoints

Purging can trigger mass cache misses, spike origin load, or wipe active content. If a PURGE endpoint is publicly exposed, outsiders can continuously force the origin to reprocess requests.

Do not allow arbitrary clients to send PURGE. Restrict by administrative IPs or operations networks, VPN/management networks, authentication or mTLS at the admin layer, dedicated rate limits for purge, and audit logs recording sender, URI, timestamp, and outcome.

Example IP restriction via geo and map:

~~~nginx
http {
    geo $purge_allowed {
        default         0;
        127.0.0.1/32    1;
        10.20.0.0/16    1;
    }

    map "$request_method:$purge_allowed" $purge_enabled {
        default 0;
        "PURGE:1" 1;
    }

    map "$request_method:$purge_allowed" $purge_denied {
        default 0;
        "PURGE:0" 1;
    }

    server {
        location / {
            if ($purge_denied) {
                return 403;
            }

            proxy_cache site_cache;
            proxy_cache_purge $purge_enabled;

            proxy_pass http://application;
        }
    }
}
~~~

Here, `if` is used strictly to return 403 for unauthorized PURGE attempts. Test configuration in your target Nginx version and combine with TLS/authentication properly.

If Nginx sits behind a load balancer, `$remote_addr` may be the proxy address. Configure Real IP with `set_real_ip_from` only for trusted proxies; never trust arbitrary client-sent X-Forwarded-For headers.

### 9.1. Rate-limiting purge commands

A dedicated limit_req zone can throttle administrative endpoint call rates. Separate purge traffic from read traffic so a massive purge campaign does not degrade the entire service.

Do not place purge endpoints on public management paths needlessly. If using a secret header as a condition, that header must still be protected by TLS and access controls; never treat a static header as the sole authentication mechanism.

### 9.2. Do not allow purging arbitrary keys

If clients can send arbitrary wildcards or URIs, they can wipe large portions of cache. Permit only patterns controlled by the application/release pipeline.

You can restrict purges to specific prefixes such as **/catalog/** or **/assets/**, while logging normalized logical keys. Never put unvalidated user input into wildcard keys.

## 10. Wildcard Purge and File Cleanup Limitations

In supported purge implementations, if a purge request's cache key ends with an **asterisk (*)**, Nginx can invalidate cache entries matching the wildcard.

Example:

~~~bash
curl -i -X PURGE 'https://cache.example.test/assets/*'
~~~

This command illustrates purging keys starting with the matching prefix, depending on the configured cache key.

### 10.1. Wildcard purge does not mean files are deleted from disk immediately

Nginx documentation notes that entries matching a wildcard may remain as files on the filesystem until deleted due to inactivity, processed by the cache purger, accessed by a client triggering re-processing, or evicted by size management when needed.

Thus, there is a difference between **no longer usable as a cache hit** and **physical file already deleted**.

### 10.2. purger=on

On supported commercial packages, the cache purger can be enabled in proxy_cache_path:

~~~nginx
proxy_cache_path /var/cache/nginx/site
    keys_zone=site_cache:50m
    max_size=5g
    inactive=1h
    purger=on;
~~~

The purger runs in the background, scanning cache entries and deleting files on disk matching wildcard keys. Additional parameters tune scanned file count, duration per pass, and sleep intervals:

- **purger_files**
- **purger_threshold**
- **purger_sleep**

These parameters also belong to commercial features. They tune scan/cleanup speed without making purges instantaneous across the entire filesystem.

Do not add purger=on to unsupported binaries. Verify your package and version-specific docs before configuring.

## 11. Purge Limitations in Nginx Open Source and Third-Party Modules

If the environment runs Nginx open source without built-in proxy_cache_purge, there are several approaches:

### 11.1. Use versioned cache keys

Rotate namespaces or generations so new requests never find old cache entries. This is usually the simplest, easiest-to-deploy approach for batch invalidation.

Pros:

- No PURGE endpoint needed.
- No immediate full-cache scan needed.
- Deployable via existing proxy_cache_key config.
- Generation can be synchronized across nodes.

Limitations:

- Old files continue consuming space until cleanup.
- Must synchronize all Nginx nodes and other cache layers.
- Inconvenient if constantly purging single URLs individually.

### 11.2. Use content-hashed URLs

For static assets, build new URLs based on file content. Browsers, CDNs, and Nginx all see new URLs, eliminating any need to delete old entries to release new versions.

This is the best approach for JavaScript, CSS, fonts, and images built per release.

### 11.3. Use short TTLs and revalidation

If content changes often and no purge API exists, pick a short TTL aligned with freshness SLAs. Use ETag/Last-Modified and proxy_cache_revalidate on to reduce bandwidth when content is unchanged.

Short TTLs raise origin request counts. Balance freshness, backend load, and cost.

### 11.4. Use third-party modules

Modules such as **ngx_cache_purge** add HTTP PURGE handling to Nginx open source. Such modules are not built-in default Nginx components.

Before adopting one:

- Confirm the module is actively maintained and matches your Nginx version.
- Check build ABI, dynamic module compatibility, and platform.
- Review source, releases, issues, and security update processes.
- Restrict PURGE permissions by IP/authentication.
- Test exact-key and wildcard behavior.
- Verify response/status behavior for your module version.
- Maintain a rollback plan if the module breaks after an Nginx upgrade.

Do not assume every third-party module shares the exact syntax or semantics of Nginx's commercial directives.

## 12. Multi-Layer Invalidation: Browser, CDN, and Nginx

A real-world system often has multiple cache layers:

~~~text
Browser cache
     |
     v
CDN / edge cache
     |
     v
Nginx proxy_cache
     |
     v
Application origin
~~~

Purging at Nginx affects only the targeted Nginx cache zone. It does not automatically clear browser cache, CDN cache, other reverse proxy caches, in-app/Redis caches, or other Nginx nodes not sharing storage/zones.

When content changes, list every cache layer capable of serving that URL.

### 12.1. Browser cache

Browsers can continue using responses fresh per Cache-Control even after Nginx has purged. For static assets, versioned URLs/content hashes solve this cleanly.

For stable URLs needing prompt updates, use short TTLs or appropriate revalidation policies so browsers re-query the origin/intermediate cache.

### 12.2. CDN cache

CDNs typically provide dedicated purge APIs by URL, tag, or surrogate key. Calling Nginx purge does not automatically call CDN APIs.

If origin changes while the CDN still holds a fresh entry, clients can still get old content before requests ever reach Nginx.

### 12.3. Multiple Nginx nodes

If each node has a separate cache path, purging one node does not clear entries on other nodes. Call purge across all nodes, use an invalidation coordinator, share a cluster-wide key generation, or place shared cache at a layer with supported synchronization.

Do not assume shared memory zones across independent processes or hosts sync automatically.

## 13. Race Conditions During Origin Updates and Purges

One scenario to watch for:

1. Request A encounters a cache MISS and starts fetching the old response from origin.
2. Origin gets updated.
3. A purge command is sent.
4. Request A finishes after the purge and writes the old response into cache.
5. Request B can hit that newly written stale entry.

This is a race condition between an in-flight cache-populating request and an invalidation command.

### 13.1. Update ordering

With key-based purging, a better sequence is:

1. Deploy new content to origin.
2. Confirm origin actually returns the new content.
3. Purge old entries across all required Nginx nodes and CDNs.
4. Send a verification request to populate the new cache entry.
5. Inspect content and cache status.
6. Monitor requests in flight during the cutover window.

This sequence reduces the chance of re-caching old content, though it does not eliminate old requests that started before deployment.

### 13.2. Generation keys avoid reusing old entries

When needing release-based invalidation, rotating a generation key is often easier to reason about than purging individual URLs:

~~~nginx
proxy_cache_key "release-2026-12-v4|$scheme|$host$request_uri";
~~~

After rotating the generation, new requests stop using the old key. An in-flight request might still write an entry into the old generation, yet new requests never look up that namespace.

Therefore, generation keys are especially helpful when invalidating a large group of responses while the system remains under live traffic.

## 14. Do Not Delete Cache Files Directly While Nginx Is Running

Nginx manages caching via both filesystem files and shared-memory metadata. Arbitrarily deleting cache files actively used by workers/cache manager can cause inconsistent states, file read errors, or races with in-flight writes.

Do not run commands like:

~~~bash
rm -rf /var/cache/nginx/*
~~~

against an active cache path as a routine purge operation.

If you must clear the entire physical cache during maintenance:

- Verify the exact cache path so you never target the wrong directory.
- Stop or isolate all Nginx processes using that cache per operational procedure.
- Confirm no process is reading/writing cache.
- Execute planned cleanup with rollback readiness.
- Restart and accept a cache cold start.
- Monitor origin load as the cache repopulates.

In most cases, rotating cache key generation or using a supported purge feature is safer than operating directly on the filesystem.

## 15. Example: Generation-Based Invalidation for a Catalog API

The configuration below uses generation keys to invalidate the entire catalog cache upon releasing a new version.

~~~nginx
http {
    map $host $catalog_generation {
        default catalog-v12;
    }

    proxy_cache_path /var/cache/nginx/catalog
        keys_zone=catalog_cache:100m
        max_size=10g
        inactive=2h;

    upstream catalog_origin {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }

    server {
        listen 8080;
        server_name catalog.example.test;

        location / {
            proxy_pass http://catalog_origin;

            proxy_cache catalog_cache;
            proxy_cache_key "$catalog_generation|$scheme|$host$request_uri";

            proxy_cache_valid 200 2m;
            proxy_cache_revalidate on;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
~~~

When the catalog changes:

1. Confirm origin emits new content.
2. Change **catalog-v12** to **catalog-v13**.
3. Run nginx -t.
4. Reload Nginx per procedure.
5. Send a catalog request and confirm cache status is MISS.
6. Resend the request and confirm it can become HIT.
7. Monitor cache capacity as the old generation gets cleaned up via inactive/max_size.

This logically invalidates all keys belonging to the old catalog without purging individual URLs.

## 16. Example: URL-Based Purge on Nginx with Commercial Support

This example applies only to Nginx binaries/packages supporting **proxy_cache_purge**.

~~~nginx
http {
    geo $purge_allowed {
        default         0;
        127.0.0.1/32    1;
        10.20.0.0/16    1;
    }

    map "$request_method:$purge_allowed" $purge_enabled {
        default 0;
        "PURGE:1" 1;
    }

    map "$request_method:$purge_allowed" $purge_denied {
        default 0;
        "PURGE:0" 1;
    }

    proxy_cache_path /var/cache/nginx/content
        keys_zone=content_cache:50m
        max_size=5g
        inactive=1h;

    upstream content_origin {
        server 10.20.2.11:8080;
    }

    server {
        listen 443 ssl;
        server_name cache.example.test;

        location / {
            if ($purge_denied) {
                return 403;
            }

            proxy_pass http://content_origin;

            proxy_cache content_cache;
            proxy_cache_key "$scheme$host$request_uri";
            proxy_cache_valid 200 5m;

            proxy_cache_purge $purge_enabled;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
~~~

Verify configuration with:

~~~bash
sudo nginx -t
sudo nginx -T
~~~

Send purge:

~~~bash
curl -i -X PURGE https://cache.example.test/products/item-42
~~~

Re-test:

~~~bash
curl -i https://cache.example.test/products/item-42
curl -i https://cache.example.test/products/item-42
~~~

PURGE requests must originate from an allowlisted address and reach the exact Nginx instance. If a load balancer sits in front, configure Real IP/trusted proxies properly before relying on $remote_addr.

## 17. Lab A: Comparing TTL, inactive, and Cache Key Rotation

This lab uses a simple origin and Nginx proxy cache. The goal is observing that freshness, cleanup, and key generation are three distinct concepts.

### 17.1. Diagram

~~~text
curl
 |
 v
Nginx :8080
 |
 | cache zone
 |
 +---- MISS ----> Origin :9000
 |
 +---- HIT  <---- cached response
~~~

Prerequisites:

- Test origin at 127.0.0.1:9000.
- Nginx HTTP proxy module.
- Dedicated lab cache path.
- An endpoint returning a versioned body to identify content.

Origin can return:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=10
Content-Type: text/plain
~~~

Initial body:

~~~text
catalog-version=A
~~~

### 17.2. Nginx configuration

~~~nginx
http {
    proxy_cache_path /tmp/nginx-invalidation-lab
        keys_zone=lab_cache:10m
        max_size=100m
        inactive=20s
        use_temp_path=off;

    upstream lab_origin {
        server 127.0.0.1:9000;
    }

    server {
        listen 127.0.0.1:8080;
        server_name localhost;

        location / {
            proxy_pass http://lab_origin;

            proxy_cache lab_cache;
            proxy_cache_key "$scheme$host$request_uri";

            proxy_cache_valid 200 1m;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
~~~

### 17.3. Populate cache entry

~~~bash
curl -i http://127.0.0.1:8080/catalog
curl -i http://127.0.0.1:8080/catalog
~~~

Observe:

- First request is typically MISS.
- Next request can be HIT.
- Origin returns Cache-Control max-age=10, giving roughly 10 seconds of freshness per response header.

### 17.4. Change origin content

Change origin body to:

~~~text
catalog-version=B
~~~

Call Nginx immediately while cache is still fresh:

~~~bash
curl -i http://127.0.0.1:8080/catalog
~~~

Nginx can still return version A because the entry has not expired freshness.

Wait longer than 10 seconds and call again. Nginx must fetch/revalidate content per config; the fresh result should be B.

### 17.5. Observe inactive

Do not call the endpoint for longer than inactive=20s. After that duration, the cache manager can evict the unaccessed entry. The next request must fetch the response from origin.

To observe clearly, enable cache status logging and watch lab directory size. Actual cleanup timing depends on cache manager cycles, not necessarily exactly at second 20.

### 17.6. Rotate generation key

Replace:

~~~nginx
proxy_cache_key "$scheme$host$request_uri";
~~~

with:

~~~nginx
proxy_cache_key "lab-v2|$scheme$host$request_uri";
~~~

Validate and reload:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

The next request uses the new key and is typically MISS, even though old-key entry files may remain on disk. Note the difference between rotating keys and physically cleaning up files.

## 18. Lab B: Controlled PURGE Testing

Perform this lab only if your Nginx build supports the **proxy_cache_purge** directive via a commercial subscription or an installed and verified module.

### 18.1. Preparation

- Use a dedicated cache path.
- Bind lab listeners to loopback only.
- Allow PURGE from loopback.
- Do not connect the lab to production backends.
- Confirm nginx -t recognizes the purge directive.

### 18.2. Create an entry

~~~bash
curl -i http://127.0.0.1:8080/purge-demo
curl -i http://127.0.0.1:8080/purge-demo
~~~

Confirm the second request can be HIT and the body is version A.

### 18.3. Update origin

Change origin body to version B. While the entry remains fresh, GET can continue receiving A.

### 18.4. Send purge

~~~bash
curl -i -X PURGE http://127.0.0.1:8080/purge-demo
~~~

Expected result on successful purge is **204 No Content**.

### 18.5. Verify

~~~bash
curl -i http://127.0.0.1:8080/purge-demo
curl -i http://127.0.0.1:8080/purge-demo
~~~

- First GET after purge must fetch B from origin.
- Next GET can be HIT with B.
- Logs and X-Cache-Status header must match.
- Attempt PURGE from a disallowed address and confirm receiving 403.

If the binary reports unknown directive, stop the lab and verify supported features/packages. Never install modules onto production systems just for an exercise.

## 19. Troubleshooting: Invalidation Has No Effect

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Origin content changed yet Nginx keeps returning old copy | Entry still fresh | Check Cache-Control, Expires, X-Accel-Expires, and proxy_cache_valid. |
| Lowered TTL yet old entries did not change | Freshness metadata of old entries is not rewritten by new config | Rotate generation key or purge entry. |
| Stale entries keep getting served | proxy_cache_use_stale or background update permits stale | Check stale policy and cache status logs. |
| inactive elapsed yet files remain | Cache manager runs periodically; entry may have just been accessed | Check access timestamps, logs, and cache manager. |
| Cache exceeds max_size | Cache manager has not finished cleanup cycle or usage temporarily spiked | Check disk usage, manager, and cache write rates. |
| Changed cache key yet old copy still seen | One node did not update generation or CDN/browser still caches | Check all Nginx nodes, CDN, and browser policies. |
| PURGE returns 405/404/403 | Method unsupported, location mismatch, IP disallowed, or missing module | Check Nginx package, location, map/geo, and access logs. |
| nginx -t reports unknown directive proxy_cache_purge | Binary lacks commercial purge feature or corresponding module | Verify build/package and choose an alternative approach. |
| PURGE returns 204 yet clients still see old copy | Purge affected only one cache layer/node or different key | Check cache key, nodes, CDN, and browser. |
| Wildcard purge does not immediately free disk space | Cache purger disabled or cleanup has not run | Check purger support, inactive, and max_size. |
| PURGE for a URL cannot find entry | Purge cache key differs from GET cache key | Compare scheme, host, URI, query, and proxy_cache_key variables. |
| Old content reappears after purge | In-flight MISS request wrote old response after purge | Use generation keys or coordinate origin updates and in-flight requests. |
| GET still HITs after enabling proxy_cache off | Request matched another location or upstream cache layer answered | Check location matching, CDN, and browser cache. |
| proxy_cache_bypass yet response still stored | Bypass only prevents reading cache | Add proxy_no_cache if write prevention is needed. |
| proxy_no_cache yet old cached copy still returned | No_cache only prevents writing new responses | Add proxy_cache_bypass or disable caching. |
| Manually deleted cache files and Nginx errored | Filesystem modified while workers/cache manager active | Stop manual operations; inspect logs and restore cache per procedure. |
| Only some users see old content | Cache key varies by Host/cookie/query or requests hit different nodes | Log logical cache key, request ID, and serving node. |

### Diagnostic workflow

1. Identify whether the client receives responses from browser, CDN, which Nginx node, or origin.
2. Check cache status and response body/version.
3. Determine the exact full cache key of the GET request.
4. Check stored TTL/freshness and origin headers.
5. Check inactive and max_size as cleanup mechanisms, never using them to infer TTL.
6. If using purge, confirm the binary supports it and PURGE hits the right location.
7. Compare the purge key with the GET key, including scheme, host, URI, query, and generation.
8. Check allowlists, Real IP, authentication, and rate limits.
9. Check all Nginx nodes and CDN/browser caches.
10. Check for in-flight MISS requests racing with purge commands.
11. If keys rotated, confirm every node uses the new generation.
12. Never delete cache files directly while Nginx uses the cache path.

## 20. Checklist for Choosing an Invalidation Method

| Need | Suitable Method | What to Confirm |
| --- | --- | --- |
| Assets changing per release | Content-hashed URLs | HTML references new URLs; browsers/CDNs receive new URLs. |
| Invalidate an entire route's cache | Rotate generation in proxy_cache_key | All Nginx nodes and CDNs have matching strategies. |
| Short-TTL responses | Cache-Control/X-Accel-Expires/proxy_cache_valid | Freshness matches SLA and origin load. |
| Infrequently changing content needing stale checks | ETag/Last-Modified + proxy_cache_revalidate | Origin supports conditional requests. |
| Immediate single-key removal on commercial Nginx | proxy_cache_purge | Commercial build, matching key, and secured endpoint. |
| Bulk key removal by prefix | Supported wildcard purge | Key ends with *; understand disk files may clean up later. |
| Nginx OSS needing per-URL purge | Versioned keys or third-party module | ABI compatibility, maintenance, and module safety. |
| Stop using cache at one location | proxy_cache off | Old entries still need separate cleanup. |
| Disk capacity cleanup | max_size/cache manager | Size can temporarily exceed cap and eviction is LRU. |
| Evict rarely used entries | inactive | Do not confuse with freshness TTL. |

Before deployment:

- Identify public, private, and sensitive content.
- Define freshness SLAs and tolerable origin load.
- Choose URL versioning, key generation, TTL, or purge.
- Confirm purge support in the exact target binary.
- Verify GET and PURGE cache keys match.
- Protect purge endpoints via allowlists, authentication, and rate limits.
- Identify every cache layer and Nginx node needing invalidation.
- Prepare post-invalidation verification and rollback.
- Monitor cache size, HIT/MISS, stale responses, and upstream load.

## 21. Exercises and Self-Check Questions

### Exercise 1. Distinguish TTL and inactive

An entry has Cache-Control max-age=3600 and inactive=10m. Explain two cases:

- The entry is accessed after 20 minutes.
- The entry goes unaccessed for 15 minutes.

State freshness status and cleanup likelihood in each case.

### Exercise 2. Rotating generation keys

A catalog API has hundreds of thousands of URLs. You must invalidate the entire cache after a schema update. Write a proxy_cache_key with generation and describe deployment steps across multiple Nginx nodes.

### Exercise 3. Purging a URL

An Nginx instance with commercial support uses cache key "$scheme$host$request_uri". Write a map accepting HTTP PURGE and a curl command to purge one product. State the expected response status.

### Exercise 4. Restricting purge

A purge endpoint is intended solely for the 10.20.0.0/16 network. Write geo/map rules allowing PURGE only from this network, denying outside PURGEs, and explain why Real IP must be verified behind a load balancer.

### Exercise 5. Wildcard purge

You want to purge all URLs under /images/. Explain how wildcard keys work and why filesystem files might not be deleted immediately. State the role of purger=on.

### Exercise 6. Nginx open source

An open source binary reports unknown directive proxy_cache_purge. Propose three deployable invalidation strategies and explain each strategy's trade-offs.

### Exercise 7. Bypass and no-store

A request with query refresh=1 must fetch content from origin and not write the response to cache. Write the map, proxy_cache_bypass, and proxy_no_cache. Why is bypass alone insufficient?

### Exercise 8. Multi-layer invalidation

A CDN sits in front of Nginx, and browsers sit in front of the CDN. You purge Nginx cache yet users still receive old responses. List layers to check and how to make static asset URLs change version.

### Exercise 9. Race condition

A MISS request is fetching a response from origin when a PURGE command is sent. Explain why old responses can get re-written after purge and how generation keys mitigate the risk.

### Exercise 10. Cache capacity

A cache path has max_size=5g yet actual usage temporarily reaches 5.4g. Explain the cache manager's role, LRU, and why max_size is not a hard real-time limit.

### Self-Check Questions

1. How does a stale cache entry differ from a deleted cache file?
2. Which sources determine TTL freshness?
3. What role does X-Accel-Expires play?
4. In what cases does proxy_cache_valid act as a fallback?
5. Is inactive a TTL?
6. What is the default inactive duration?
7. What does max_size control?
8. How do keys_zone and max_size differ?
9. Does changing proxy_cache_key delete old files from disk?
10. How do generation keys help invalidate cache?
11. What advantage do content-hashed URLs have over purging?
12. How does proxy_cache off differ from proxy_cache_bypass?
13. Does proxy_no_cache block reading or writing cache?
14. Does Nginx open source support proxy_cache_purge by default?
15. Which feature tier does proxy_cache_purge belong to per Nginx documentation?
16. Which HTTP status does a successful purge typically return?
17. Which trailing character in a cache key identifies a wildcard purge?
18. Why might a wildcard purge not free disk space immediately?
19. Is purger=on available in every binary?
20. What should be vetted before deploying a third-party module?
21. Why do PURGE endpoints need allowlists and rate limits?
22. Why doesn't purging one Nginx node purge the whole cluster?
23. Does an Nginx PURGE command clear browser cache?
24. How do ETag/Last-Modified assist revalidation?
25. How can a race condition cause stale cache to reappear?
26. Why shouldn't cache files be deleted directly while Nginx is running?
27. When should short TTLs be used instead of purging?
28. When should generation keys be rotated instead of purging URLs one by one?

## 22. Key Takeaways to Remember

- **TTL/freshness** decides whether a cache entry is considered fresh; expired TTL does not mean immediate file deletion.
- **inactive** deletes entries unaccessed for a period regardless of freshness; default is 10 minutes.
- **max_size** triggers the cache manager to evict least-used entries when exceeding capacity or low on space; cleanup runs periodically.
- **keys_zone** stores metadata in shared memory, not cache file capacity.
- Rotating **proxy_cache_key** or generation prevents new requests from matching old-key entries; old files can persist until cleanup.
- Content-hashed URLs are an effective way to release new static assets without purging old URLs.
- **proxy_cache off** disables caching in context; **proxy_cache_bypass** skips reading; **proxy_no_cache** prevents writing.
- **proxy_cache_purge** is a commercial subscription feature per Nginx documentation; not included by default in open source builds.
- Wildcard purging uses keys ending with **\***; disk files can be cleaned later via inactive, cache purger, or cache manager.
- **purger=on** and purger parameters belong to commercial subscriptions; verify package/version before use.
- Third-party modules can add PURGE to OSS, yet require checking ABI, maintenance, security, and semantics.
- Purge affects only the targeted cache layer/node/key; browsers, CDNs, and other Nginx nodes need separate invalidation.
- Protect PURGE via allowlists, authentication, rate limiting, and audit logs.
- For in-flight cache-populating requests, purge can race; generation keys let new requests bypass old namespaces.
- Never delete cache files directly while Nginx uses the cache path; use invalidation mechanisms or controlled maintenance procedures.

### Official References for Cross-Checking

- Nginx — Proxy module (proxy_cache_key, proxy_cache_path, proxy_cache_purge, purger, proxy_cache_valid): https://nginx.org/en/docs/http/ngx_http_proxy_module.html
- Nginx — Content Caching administration guide: https://docs.nginx.com/nginx/admin-guide/content-cache/content-caching/
- Nginx — Cache purging documentation: https://github.com/nginx/documentation/blob/main/content/nginx/admin-guide/content-cache/content-caching.md
- Nginx — Cache purge directive reference: https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_purge
- Nginx modules — ngx_cache_purge (third-party project): https://github.com/nginx-modules/ngx_cache_purge

Cache paths, hostnames, IPs, generations, and TTLs in examples are illustrative only. Before production, confirm your exact Nginx version/package, actual cache keys, node count, and all cache layers; test invalidation in staging and verify returned content after every operation.
