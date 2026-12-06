# Verifying Artifact Sources in a Repository Group

A repository group in Sonatype Nexus Repository lets clients access multiple member repositories through a single URL. When Maven, npm, or Docker fetches an artifact through this URL, Nexus processes the request according to the group configuration and returns content from the matching member repository. Consequently, seeing a group URL in client configuration only identifies the entry point; determining where an artifact actually comes from requires checking member order, verifying the exact asset exists, and inspecting repository fields in search results.

## Verification objectives

After completing this check, operators can:

- Identify the group repository used by a client and its ordered list of members.
- Locate a specific artifact across individual member repositories using exact coordinates or paths.
- Determine the expected member serving an asset when multiple members contain that content.
- Distinguish a member repository inside Nexus from the upstream server of a proxy repository.
- Record evidence including URLs, repository names, paths, checksums, and access results.

## 1. Understand how a request flows through a group

A group repository is an aggregated access point. It does not create an independent copy of every artifact stored in its members. Hosted repositories store internally published artifacts; proxy repositories store or serve content fetched from a remote repository; a group exposes one URL for clients to reach its configured members.

Member order governs asset resolution. For a given asset path, Nexus evaluates members in the order listed in the group configuration and uses the first matching member that holds the requested content. Thus, if the same path exists in both a hosted and a proxy repository, the higher-priority member can determine which version of the content the client receives. Check this order directly on the active group rather than inferring it from repository names.

When investigating, separate three questions:

1. **Which URL does the client call?** Typically the group URL, such as `https://nexus.example/repository/maven-public/`.
2. **Which member inside Nexus provides the asset?** The hosted or proxy repository identified from group configuration and asset search results.
3. **If the member is a proxy, which upstream did the content originate from?** Check the proxy's remote URL configuration. A proxy member's name is not the upstream hostname.

For example, a client downloads through `maven-public`, Nexus finds the JAR in `maven-central-proxy`, and that proxy is configured to fetch from Maven Central. Here, the group is the client's entry point, `maven-central-proxy` is the Nexus member supplying the asset, and Maven Central is the proxy's upstream. These three roles should not be collapsed into a single source label.

## 2. Prepare the artifact identifiers to check

Before opening the UI or calling the API, pin down the exact format and identifiers of the target content. Overly broad queries easily return multiple versions or similarly named assets.

| Format | Details to prepare | Example |
|---|---|---|
| Maven | `groupId`, `artifactId`, `version`, extension, and classifier if any | `com.acme:payment-core:1.4.2`, file `payment-core-1.4.2.jar` |
| npm | Package name, scope if any, and version | `@acme/payment-core@1.4.2` |
| Docker | Image name and tag; prefer digest when identifying immutable content | `acme/payment-api:1.4.2`, `sha256:...` |

For Maven, coordinates `com.acme:payment-core:1.4.2` correspond to the standard path `com/acme/payment-core/1.4.2/payment-core-1.4.2.jar`. If the artifact uses a classifier, a non-JAR extension, or is a snapshot, include those attributes in the query. For Docker, tags can be updated to point to different manifests; digests provide exact verification of downloaded content.

Also record the exact group URL actually configured on the client. Do not assume a repository named `public`, `all`, or `group` is the one in use. If multiple environments exist, distinguish development, staging, and production URLs.

## 3. Check in the Nexus UI

Use an account with permission to view repository configurations and browse content. Deploy permissions are not needed for read verification.

Permission note: permissions granted to a group can apply transitively to requests routed through the group to its members. When calling a member's URL directly or searching inside a member via an API account, that account may need explicit read permissions on the member itself. Therefore, if a request through the group succeeds while a direct query against a member is denied, check permissions before concluding the asset does not exist.

1. Open **Administration → Repository → Repositories** (menu labels may vary slightly across Nexus Repository versions).
2. Find the repository whose URL matches the endpoint the client calls. Open it and confirm its type is **group** and verify its format, such as Maven, npm, or Docker.
3. Under **Members**, record every member in the exact order displayed. Note whether members are hosted, proxy, or nested groups if present.
4. Open the browse or search view. Look up the artifact using the prepared coordinates, package name, image, and version/tag. To pinpoint the source accurately, search each member individually rather than searching only through the group.
5. For each match, record the repository name, asset path, size, and checksum if shown in the UI. Confirm the match is the exact target file, not just a POM, metadata file, manifest, or similarly named version.
6. If the matched member is a proxy, open the proxy configuration and record its remote URL. Also check connection status or upstream errors if content fails to download.

When an asset appears in multiple members, cross-check the group's member order. The first matching member in order is the expected source selected by the group for that asset path. If search results show multiple copies with identical coordinates but different checksums, record both the order and checksums to explain why clients could receive differing content.

## 4. Check via REST API

The REST API is well suited for saving verification evidence, comparing multiple members, or repeating checks in operational runbooks. Use a read-only account and source credentials from environment variables or a secret store. Never hardcode passwords or tokens in committed scripts.

First, list repositories to confirm names, formats, types, and URLs:

```bash
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  "$NEXUS_URL/service/rest/v1/repositories" \
  | jq -r '.[] | [.name, .format, .type, .url] | @tsv'
```

This list confirms existing repositories and distinguishes `group`, `hosted`, and `proxy`. Member order must be obtained from the group's configuration in the admin UI or managed Nexus configuration source; do not treat the ordering of repositories returned by the list API as group member order.

For Maven, search for the asset in each member using the asset search endpoint. Substitute `maven-releases` in turn with each member name in the group:

```bash
curl --fail --silent --show-error --get \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  "$NEXUS_URL/service/rest/v1/search/assets" \
  --data-urlencode "repository=maven-releases" \
  --data-urlencode "maven.groupId=com.acme" \
  --data-urlencode "maven.artifactId=payment-core" \
  --data-urlencode "maven.baseVersion=1.4.2" \
  --data-urlencode "maven.extension=jar" \
  --data-urlencode "maven.classifier=" \
  | jq '.items[] | {repository, path, downloadUrl, checksum}'
```

The `repository` field in each result identifies the repository holding the matched asset; `path` verifies the exact path; `downloadUrl` provides the asset download URL; `checksum` supports content comparison. Checksum field names or extra fields may vary by version and repository type, so retain the raw API response when detailed evidence is needed. If the response includes `continuationToken`, paginate with that token until exhausted; never conclude there is only one match before reading all pages.

You can test the group endpoint by requesting the exact asset path:

```bash
curl --fail --silent --show-error --output /dev/null \
  --user "$NEXUS_USER:$NEXUS_PASSWORD" \
  --write-out 'HTTP %{http_code}\n' \
  "$NEXUS_URL/repository/maven-public/com/acme/payment-core/1.4.2/payment-core-1.4.2.jar"
```

That command confirms the group URL can serve the asset and records the HTTP status code. It does not itself reveal which member supplied the content. To identify the member, combine per-member search results with the member order read from the group configuration. You can download the asset from the group URL and compare its SHA-256 against direct downloads from members when verifying actual bytes:

```bash
sha256sum payment-core-1.4.2.jar
```

For npm or Docker, apply the same method: confirm the group URL used by the client, search for the package/image and version or digest across each member, and cross-check member order. Specific search parameter names depend on the format and Nexus version; consult the REST API documentation hosted on your Nexus server to select the right parameters. Do not treat search results filtered only by package name or tag as sufficient evidence when multiple versions or manifests exist.

## 5. Reconcile results and handle findings

| Observed result | Interpretation and next check |
|---|---|
| Group returns asset; only one member holds the exact path | That member is the candidate source. Confirm the member belongs to the group and matches the format. |
| Multiple members hold the same path | Check member order. The earliest matching member is the expected source for that asset request; record checksums to detect diverging data at identical paths. |
| Asset exists in a member but is unreachable through the group | Check group membership, repository online status, permissions, group path, content selectors, and routing rules. Test with the exact account and URL used by the client. |
| Group returns `401` or `403` | Check credentials, group read permissions, and content access under Nexus security policies. Do not conclude an artifact is missing solely from an authorization error. |
| Group returns `404` and asset is not found in members | Re-verify coordinates, version, extension, classifier, tag, or digest; check whether the group includes the right member and whether proxies can reach upstream. |
| Proxy member found but content fails to download | Check remote URL, upstream status, DNS/TLS, network proxy, routing rules, and proxy cache policies. Separate upstream failures from group permission issues. |
| Search results miss a recently downloaded or published asset | Confirm the transfer completed, test the direct path, and re-query after a short interval to rule out index update lag. |
| Client receives an unexpected version or checksum | Check for duplicate paths across members, member order, format metadata, and whether tags or snapshots changed. |

For Maven, pay attention to `maven-metadata.xml` and snapshot metadata. Metadata can merge version lists across members, so seeing a version in metadata does not prove which member supplied a specific JAR. Inspect the actual asset, including extension and classifier. For Docker, tags are mutable over time; if two pulls yield different results, compare manifest digests rather than tag names alone.

When a member is identified as a proxy, search results in Nexus prove the asset currently resides in the proxy repository. They do not prove upstream still hosts identical content at the moment of inspection. If deeper provenance is needed, check the remote URL, checksums, and cache policy; make claims about upstream only with evidence from the upstream system or corresponding verification workflow.

## 6. Example: determining the source of a Maven artifact

Suppose group `maven-public` configures members in this order:

1. `maven-releases` — hosted repository for internal artifacts.
2. `maven-central-proxy` — proxy repository fetching artifacts from Maven Central.
3. `maven-snapshots` — hosted repository for internal snapshots.

A client requests `com.acme:payment-core:1.4.2` via the `maven-public` URL. The operator searches for the exact file `com/acme/payment-core/1.4.2/payment-core-1.4.2.jar` across all three members.

- If only `maven-releases` contains the file, the match is `maven-releases`.
- If both `maven-releases` and `maven-central-proxy` contain the file, `maven-releases` appears first and is the expected member selected by the group for that asset.
- If only `maven-central-proxy` contains the file, the proxy is the expected member supplying the asset. The operator then inspects its remote URL to confirm the configured upstream.
- If the group returns the file while search queries do not yet show the asset in the proxy, re-check the path and index after the request completes; on a proxy, the first request may have triggered downloading and caching.

Finally, download the file via the group URL, compute SHA-256, and compare it with the file from the identified member. Record the check timestamp, account or role used, HTTP status code, and checksum. If multiple members hold the same path with different checksums, retain evidence from each member to support investigation and decide whether to adjust member order or release policies.

## 7. Result recording template

A verification log should capture the following fields so others can reproduce the check:

| Field | Value to record |
|---|---|
| Check timestamp | Date, time, and timezone executed |
| Format and identifier | Maven coordinates, npm package/version, or Docker image/tag/digest |
| Group repository | Group name and exact URL called by the client |
| Member order | Ordered list of members from configuration |
| Members holding asset | Repository name, hosted/proxy type, and exact path |
| Member selected by group | Earliest matching member per group order |
| Upstream | Remote URL if the selected member is a proxy |
| Access result | Tested URL, HTTP status code, and client/tool used |
| Content fingerprint | SHA-256 or corresponding digest |
| Notes | Duplicate assets, checksum mismatch, upstream errors, permissions, or verification caveats |

Do not include passwords, tokens, or credentials in the record. If results are insufficient to determine the member, document what is missing, such as unverified member order or an unconfirmed exact asset. Never alter group member order mid-verification, as doing so changes resolution for live clients using the group.

## Completion criteria

Verification is complete once you have confirmed the exact group and client URL, recorded member order, searched for the exact asset across relevant members, determined the matching member by group order, and saved path and checksum or digest evidence. If the member is a proxy, clearly document the remote URL and the scope limits of claims about upstream. When any of these pieces of evidence is missing, mark the source as unconfirmed rather than guessing the artifact's origin.
