# Reading Workspace, Repository Slug, and UUID Identifiers in Bitbucket Cloud REST API

When a team integrates the **Bitbucket Cloud REST API** with change management tools, reporting systems, or CI/CD workflows, the crucial question is not merely "what is the repository named?", but **"are we referencing the right workspace and the right repository?"**. Display names can collide or change; URL paths can change upon renaming; meanwhile, **UUIDs** identify an object more stably.

This lesson belongs to the **REST API** chapter of the **COLLABORATION_BITBUCKET** module. Reading identifiers is foundational for calling workspace, repository, branch, pull request, code review, merge check, Bitbucket Pipelines, webhook, and runner APIs within the right boundary, especially when an organization has multiple workspaces or similarly named repositories.

> **Scope:** This lesson covers **Bitbucket Cloud REST API 2.0** at `https://api.bitbucket.org/2.0`, and does not apply verbatim to Bitbucket Data Center. All UUIDs, workspaces, repositories, projects, and JSON below are **illustrative mock data**. Example commands are strictly **GET/read-only**, and do not create, modify, or delete resources.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **workspace name**, **workspace ID/slug**, **workspace UUID**, **repository name**, **repository slug**, **repository UUID**, and **repository full_name**.
2. Identify the two path segments `{workspace}/{repo_slug}` in Bitbucket web URLs and REST API URLs.
3. Read JSON responses from `GET /workspaces/{workspace}` and `GET /repositories/{workspace}/{repo_slug}`.
4. Extract accurate identifiers from **paginated** workspace/repository lists.
5. Choose **slug for display/navigation** and **UUID for persistent identity tracking**, avoiding mismatches after renames.
6. Understand the curly braces wrapping Bitbucket UUIDs and how to URL-encode them when used in URLs.
7. Read identifier variables provided by Bitbucket Pipelines and cross-check webhooks/APIs during integrations.
8. Catch common mistakes: confusing project key with workspace ID, confusing repo name with slug, missing permissions, or relying on stale data.

## 2. Organizational Structure: workspace → project → repository

In Bitbucket Cloud:

- **Workspace** is the collaboration space containing projects, repositories, and related settings/permissions.
- **Project** groups repositories by product or work domain. A project has a **key** and can have its own **UUID**.
- **Repository** holds Git history, branches, commits, pull requests, and configurations like Pipelines/webhooks.

```mermaid
flowchart TD
    W["Workspace\nname: ACME Development\nslug: acme-dev\nUUID: {workspace-uuid}"]
    W --> P["Project\nkey: ORD\nname: Order Platform"]
    P --> R1["Repository\nname: Orders API\nslug: orders-api\nUUID: {repo-uuid-1}"]
    P --> R2["Repository\nname: Orders Web\nslug: orders-web\nUUID: {repo-uuid-2}"]
    W --> P2["Another project\nkey: OPS"]
    P2 --> R3["Repository\nname: Deploy Scripts\nslug: deploy-scripts"]
```

For example, a repository URL:

```text
https://bitbucket.org/acme-dev/orders-api
                     └──┬───┘ └───┬───┘
                 workspace slug  repository slug
```

**The project key `ORD` is not part of these two path segments.** Do not construct `https://bitbucket.org/ORD/orders-api` just because the repo belongs to project ORD. Similarly, two repositories in two different workspaces can share the slug `orders-api`; hence a slug alone **is not sufficient to identify a repository across all of Bitbucket Cloud**.

## 3. Comparison Table of Key Identifiers

| Field/Concept | Mock example | Where it lives and what it is for | Can it change? |
| --- | --- | --- | --- |
| Workspace **name** | `ACME Development` | Human-readable name shown to members in the UI. | Can change; not used as an API path. |
| Workspace **slug** / **Workspace ID** | `acme-dev` | First segment of a repo URL; typically the `{workspace}` path parameter value. | Can change, affecting URLs. |
| Workspace **UUID** | `{6b4e89a1-52d4-4c87-9b61-d2a5fcae7281}` | Unique workspace identifier, suitable for storing in integrations. | Designed as an immutable object identifier. |
| Repository **name** | `Orders API` | Display name of the repository. | Can change. |
| Repository **slug** | `orders-api` | Last segment of the repository URL, `{repo_slug}` path parameter. | Can change when the repository is renamed. |
| Repository **UUID** | `{82bead2c-85cd-4f92-bc86-4a3abbbde451}` | Unique repository identifier, helpful across renames/moves. | Stable over the lifecycle of the same repository object. |
| Repository **full_name** | `acme-dev/orders-api` | Full name combining workspace slug and repository slug. | Changes when either slug changes. |
| Project **key** | `ORD` | Categorizes repositories within a workspace. | Neither workspace slug nor repo slug. |
| Git **commit hash** | `f2a90bc...` | Identifies a Git commit, not a repository. | Different object from workspace/repository UUID. |

**Quick rule:** `name` for reading, `slug` for building URLs, `full_name` for clearly seeing the workspace/repo pair, `uuid` for storing object identity. For API calls, prefer using `links.*.href` provided by the response instead of guessing addresses.

### What Is Workspace ID?

In the Bitbucket Cloud UI, **Workspace ID** is the familiar term for **workspace slug**. It is **not** the UUID string in JSON. For example, Workspace ID `acme-dev` corresponds to `workspace.slug = "acme-dev"`, while `workspace.uuid` is a different value.

### How Does Repository Slug Differ from Repository Name?

**Slug** is the URL-friendly name Bitbucket generates from the repository name. For example:

```text
Repository name:  Orders API
Repository slug:  orders-api
Repository URL:   https://bitbucket.org/acme-dev/orders-api
```

Names with spaces, uppercase letters, or certain special characters may be transformed when generating the slug. **Do not write your own "lowercase and replace spaces" function to guess slugs:** Unicode cases and naming rules may differ from guesses. Read the slug from the **actual path** or `full_name`/links returned by the API.

## 4. Reading Paths from the Browser and Git Remote

Beginners typically see one of these addresses:

```text
# Web page
https://bitbucket.org/acme-dev/orders-api

# HTTPS Git remote
https://bitbucket.org/acme-dev/orders-api.git

# SSH Git remote
git@bitbucket.org:acme-dev/orders-api.git

# REST API 2.0
https://api.bitbucket.org/2.0/repositories/acme-dev/orders-api
```

In all four examples, the **workspace slug** is `acme-dev` and the **repository slug** is `orders-api`. The prefix `api.bitbucket.org/2.0` is the REST service domain/version, **not a workspace**.

From an authorized Git clone, you can inspect:

```bash
git remote -v
```

The output reveals the remote URL (usually `origin`). However:

- A clone might have `origin` pointing to a **fork**, while `upstream` is the organization's repository.
- Remote URLs can become stale after a rename/move; a Git path **does not suffice to prove** the current object.
- `git config user.name` or `user.email` is commit author metadata, **unrelated** to workspace/repository UUIDs.
- Do not derive UUIDs by transforming slug strings; UUIDs must be retrieved from Bitbucket.

## 5. Reading Workspace Information from the REST API

Basic endpoint:

```http
GET https://api.bitbucket.org/2.0/workspaces/{workspace}
```

For `{workspace}`, pass the **workspace slug** (e.g., `acme-dev`) or an identifier supported by the endpoint. Below is a **mock, abbreviated** response:

```json
{
  "type": "workspace",
  "name": "ACME Development",
  "slug": "acme-dev",
  "uuid": "{6b4e89a1-52d4-4c87-9b61-d2a5fcae7281}",
  "links": {
    "self": {
      "href": "https://api.bitbucket.org/2.0/workspaces/acme-dev"
    },
    "html": {
      "href": "https://bitbucket.org/acme-dev"
    }
  }
}
```

Reading the JSON:

- `name` is the display label `ACME Development`, which may contain spaces.
- `slug` is `acme-dev`, used to construct REST and UI URLs for the workspace.
- `uuid` is a more durable identifier for integration data.
- `links.self.href` points to the API resource; `links.html.href` points to the web UI.

Do not confuse a **workspace's** `links.self.href` with a **repository** API URL. Each resource type has its own URL and identifiers.

### Reading with curl + jq on Bash

If you have been granted an **OAuth 2.0 access token** with required read access and the token is supplied via your environment's secret mechanism, for example:

```bash
# BB_OAUTH_ACCESS_TOKEN is supplied securely from environment/secret manager.
# Never type real token values into documentation or commits.
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_ACCESS_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/workspaces/acme-dev" \
  | jq '{name, slug, uuid, api_url: .links.self.href}'
```

Run only when a real workspace exists and the token is valid and authorized. Example commands are **not executed in this lesson**. `jq` is an optional JSON filter tool; if not installed, inspect the full JSON or use an equivalent parser.

**Authentication:** Bearer above uses an **OAuth 2.0 access token**. Atlassian API tokens can use **HTTP Basic with Atlassian email + token** per specific guidance; do not assume every token works as Bearer. Scopes and private repository visibility must be checked per credential type.

## 6. Reading Repository Slug and UUID from the REST API

Endpoint:

```http
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}
```

Example:

```text
GET https://api.bitbucket.org/2.0/repositories/acme-dev/orders-api
```

**Mock, simplified** response:

```json
{
  "type": "repository",
  "name": "Orders API",
  "uuid": "{82bead2c-85cd-4f92-bc86-4a3abbbde451}",
  "full_name": "acme-dev/orders-api",
  "is_private": true,
  "scm": "git",
  "workspace": {
    "type": "workspace",
    "slug": "acme-dev",
    "uuid": "{6b4e89a1-52d4-4c87-9b61-d2a5fcae7281}"
  },
  "project": {
    "type": "project",
    "key": "ORD"
  },
  "links": {
    "self": {
      "href": "https://api.bitbucket.org/2.0/repositories/acme-dev/orders-api"
    },
    "html": {
      "href": "https://bitbucket.org/acme-dev/orders-api"
    }
  }
}
```

### Which Fields Should You Extract?

| Purpose | Recommended field | Reason |
| --- | --- | --- |
| Display repository name to humans | `name` | Friendly and easy to understand. |
| Uniquely identify repository in integration systems | `uuid` | Independent of display name/slug. |
| Know which workspace owns the repository | `workspace.uuid` and `workspace.slug` if returned | Has both stable identity and readable path. |
| Build current UI link | `links.html.href` | Uses the server-provided link. |
| Make follow-up repo API calls | `links.self.href` | Avoids misconstructing URLs. |
| Display workspace/repository pair | `full_name` | In `workspace-slug/repo-slug` format. |
| Extract repo slug when needed | Part after `/` in `full_name`, or appropriate path/field | Do not infer slug from `name`. |

**Schema note:** Having a `repo_slug` path parameter in REST documentation does not mean the repository response **always includes a top-level `slug` field**. In minimized responses or objects nested inside PRs/webhooks, only `full_name`, `uuid`, `links`, or a subset of fields may appear. If you need full details, call **GET repository resource** and check requested `fields`.

### Filtering Results with jq

```bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_ACCESS_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/acme-dev/orders-api" \
  | jq '{name, full_name, uuid, workspace_uuid: .workspace.uuid, html: .links.html.href}'
```

If you only know the display repository name `Orders API`, the safe approach is to **open the repository in Bitbucket** or list repositories via API and match `name`, `full_name`, and `uuid`; do not simply try guessing `Orders-API` and conclude it does not exist upon getting a 404.

## 7. Listing Workspaces and Repositories

### 7.1. Workspaces Accessible to the Account

Endpoint:

```http
GET https://api.bitbucket.org/2.0/user/workspaces
```

This is a **paginated list**. A partial mock response:

```json
{
  "pagelen": 25,
  "values": [
    {
      "type": "workspace_access",
      "administrator": false,
      "workspace": {
        "type": "workspace",
        "slug": "acme-dev",
        "uuid": "{6b4e89a1-52d4-4c87-9b61-d2a5fcae7281}"
      }
    }
  ],
  "next": "https://api.bitbucket.org/2.0/user/workspaces?page=2"
}
```

**Common pitfall:** On `/user/workspaces`, the identifiers reside inside `values[].workspace.slug` and `values[].workspace.uuid`, **not** top-level `values[].slug`. `administrator` indicates the account's workspace admin status on that result; it does not imply all per-repository permissions.

```bash
# Example with a properly configured OAuth token
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_ACCESS_TOKEN" \
  "https://api.bitbucket.org/2.0/user/workspaces" \
  | jq '.values[] | {slug: .workspace.slug, uuid: .workspace.uuid, administrator}'
```

The command above **reads only the first page**. If `next` is present, the integration must follow that link (with the same authentication) until no next page remains. Do not hard-code that an account has at most 25 workspaces or that page 2 always exists.

### 7.2. Listing Repositories in a Workspace

```http
GET https://api.bitbucket.org/2.0/repositories/{workspace}
```

Example querying `acme-dev`:

```bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_ACCESS_TOKEN" \
  "https://api.bitbucket.org/2.0/repositories/acme-dev" \
  | jq '.values[] | {name, full_name, uuid}'
```

Results may include repositories sharing a **name** with repos in other workspaces, but `uuid` corresponds to the specific object. The list is returned according to **access permissions** and may omit private repositories the token is not permitted to read.

### 7.3. Notes When Processing Lists via API

- List responses typically contain `values`, `pagelen`, `next`, and other metadata; reading only the first page can miss the target repository.
- Use the **API-returned `next` URL**; do not construct `page=2` across every endpoint and do not drop `Authorization` while paginating.
- Monitor rate limits and `429 Too Many Requests` per service guidelines; do not retry infinitely.
- For large JSON payloads, use the `fields=` query parameter to return only needed fields, but understand nested fields before filtering.
- When storing lists in a DB, use UUID as the identity key; store the latest slug/full_name as **updatable attributes**.

## 8. UUIDs in JSON and in URLs

Bitbucket Cloud UUIDs are represented as strings with **curly braces**:

```text
Workspace UUID:  {6b4e89a1-52d4-4c87-9b61-d2a5fcae7281}
Repository UUID: {82bead2c-85cd-4f92-bc86-4a3abbbde451}
```

These are **not** the same value; workspace and repository are two distinct resource types with separate UUIDs. Do not arbitrarily strip curly braces when comparing if your system stores the format returned by Bitbucket; if normalizing, apply one consistent rule across all sources.

### Calling the API by UUID

Bitbucket Cloud REST API documentation describes using UUIDs to reference repositories independently of names. In URLs, `{` and `}` must be encoded as `%7B` and `%7D`.

```text
# Workspace by UUID (supported endpoint)
GET https://api.bitbucket.org/2.0/workspaces/%7B6b4e89a1-52d4-4c87-9b61-d2a5fcae7281%7D

# Repository by UUID in repo_slug position, with current workspace slug
GET https://api.bitbucket.org/2.0/repositories/acme-dev/%7B82bead2c-85cd-4f92-bc86-4a3abbbde451%7D
```

When a workspace slug or repo slug changes, a stable UUID helps the integration relocate the object. **Do not assume every endpoint accepts UUIDs in every path parameter**; read the specific endpoint's docs or prefer `links.self.href` from a full response. The UUID examples above are illustrative strings only and cannot be called in live environments.

### Distinguishing UUIDs of Different Objects

| Value | Object | Do not confuse with |
| --- | --- | --- |
| `workspace.uuid` | Workspace | A user's Account ID, project UUID, repo UUID. |
| `repository.uuid` | Git repository | Commit SHA, repo slug, or pull request ID. |
| `project.uuid` | Project in workspace | `project.key` like `ORD`. |
| `BITBUCKET_PIPELINE_UUID` | One Pipeline run | Repository UUID or commit hash. |
| `BITBUCKET_COMMIT` | Git commit SHA | Repository or Pipeline UUID. |

**Do not use owner names or legacy usernames in place of workspace slugs.** Bitbucket Cloud migrated from legacy team/user endpoints to workspace resources; new integrations should read `workspace` rather than relying on `owner.username` or `/2.0/teams/*`.

## 9. Using Identifiers Correctly in an Integration System

A real integration often stores a mapping "one repository in Bitbucket ↔ one record in an internal system." Storing only `"acme-dev/orders-api"` means renaming the workspace/repo will break old jobs or URLs.

### Recommended Data Model

```json
{
  "provider": "bitbucket-cloud",
  "workspace_uuid": "{6b4e89a1-52d4-4c87-9b61-d2a5fcae7281}",
  "workspace_slug": "acme-dev",
  "repository_uuid": "{82bead2c-85cd-4f92-bc86-4a3abbbde451}",
  "repository_slug": "orders-api",
  "repository_full_name": "acme-dev/orders-api",
  "html_url": "https://bitbucket.org/acme-dev/orders-api"
}
```

**Storage principles:**

1. **Long-term identity key:** use `repository_uuid` (and `workspace_uuid` when workspace-level permissions/routing are needed).
2. **Human-readable info:** keep current `workspace_slug`, `repository_slug`, `full_name`, and URL for display and navigation.
3. **Sync periodically or on event:** when metadata changes, update slug/full_name/links **without creating a new repository record** just for the new name.
4. **Verify permissions:** an API token can lose read access even though the UUID is unchanged. A UUID is not a credential.
5. **Distinguish forks:** a fork is a separate repository with its own UUID even if its name or commits match the upstream repository.

### Simple Identifier-Reading Algorithm

```text
Input: workspaceSlug = "acme-dev", repositorySlug = "orders-api"
1. GET /2.0/repositories/acme-dev/orders-api
2. Verify response.type = "repository".
3. Extract repository.uuid and workspace.uuid (if returned).
4. Extract current full_name and links.self/html.
5. Store uuid as key; store slug/URL as metadata.
6. On subsequent syncs: look up record by uuid first, then update metadata.
7. If endpoint returns an error: check permissions, workspace, and rename status before concluding the repo was deleted.
```

**When a response lacks `workspace.uuid`:** objects nested in PRs, webhooks, or `fields`-restricted responses may contain only a few fields. Call `GET /workspaces/{workspace}` to retrieve additional details rather than generating a UUID from the slug.

## 10. Identifiers in Bitbucket Pipelines and Webhooks

If a tool runs **inside Bitbucket Pipelines**, several environment variables are pre-populated:

| Environment variable | Contents | What is it used for? |
| --- | --- | --- |
| `BITBUCKET_WORKSPACE` | Workspace identifier/name provided by Pipelines. | Identify workspace context; cross-check slug/API when needed. |
| `BITBUCKET_WORKSPACE_UUID` | Workspace UUID. | Stable workspace reference when syncing systems. |
| `BITBUCKET_REPO_SLUG` | URL-friendly repository slug. | Build URLs or identify repository in workspace. |
| `BITBUCKET_REPO_UUID` | Repository UUID. | Identify repository independently of slug. |
| `BITBUCKET_REPO_FULL_NAME` | `workspace/repo-slug`. | Display and navigate the exact pair. |
| `BITBUCKET_COMMIT` | Commit hash triggering the run. | Trace build back to Git commit, **not repo UUID**. |
| `BITBUCKET_PIPELINE_UUID` | UUID of the Pipeline run. | Track the specific job/build; not a repository key. |

Example read-only command inside a Pipeline:

```bash
# Note: do not echo tokens or secret-bearing variables.
printf 'workspace=%s\nrepo_slug=%s\nrepo_uuid=%s\ncommit=%s\n' \
  "$BITBUCKET_WORKSPACE" \
  "$BITBUCKET_REPO_SLUG" \
  "$BITBUCKET_REPO_UUID" \
  "$BITBUCKET_COMMIT"
```

With **webhooks**, event payloads generally include repository fields such as `uuid` or `full_name`, though the object may be abbreviated depending on event type. Do not assume every event carries `workspace.uuid`; verify webhooks using the **HMAC secret**, validate source/event type, and enrich metadata via API if needed.

**A UUID does not prove request authenticity.** Anyone can send JSON containing a plausible-looking UUID; the receiver must authenticate the webhook source before using it to trigger Pipelines, deploy, or update permissions.

## 11. When a Workspace or Repository Is Renamed

Suppose a repository starts as:

```text
Workspace slug: acme-dev
Repository name: Orders API
Repository slug: orders-api
Repository UUID: {82bead2c-85cd-4f92-bc86-4a3abbbde451}
Full name: acme-dev/orders-api
```

After an administrator renames the repository name to `Order Service`, the slug and URL may change:

```text
Repository name: Order Service
Repository slug: order-service
Repository UUID: {82bead2c-85cd-4f92-bc86-4a3abbbde451}
Full name: acme-dev/order-service
```

**The repository UUID stays the same** because it is still the same repository; `full_name` and URLs change. If the workspace ID changes from `acme-dev` to `acme-platform`, the leading URL segment also changes, while the workspace UUID identifies the same workspace.

### Places to Audit After Rename/Move

- Git remote URLs on developer machines and external CI configurations (`git remote -v`).
- Webhook receivers using allowlists based on slug or `full_name`.
- README docs, Jira/Confluence pages, and hardcoded PR/repository links.
- Analytics dashboards using `workspace_slug + repo_slug` as DB keys.
- Pipeline scripts and deployment tools that construct URLs or check repo names.
- Service token/integrated app permissions if the repository moves management scope.

**Do not treat HTTP 404 at an old URL as proof the repository was deleted.** First verify rename, move, access permissions, and current URL. In these situations, previously saved UUIDs or API-provided links help reconcile identity accurately.

### Decision: When to Use Slug, When to Use UUID?

| Need | Preference | Reason |
| --- | --- | --- |
| Display URL in README/PR | Slug or `links.html.href` | Readable and browser-friendly. |
| Human-facing logs | `full_name` **plus** UUID | Easy for humans to locate, exact for machines to match. |
| Primary key in integration database | Repository UUID | Unaffected by renames. |
| Workspace-level configuration | Workspace UUID **plus** current slug | Avoids confusing two similarly named workspaces. |
| Calling endpoints using slug paths | Current slug or `links.self.href` | Matches endpoint; do not assume every path accepts UUIDs. |
| Authorization and authentication | Token + permissions/scopes + repository policies | UUID/slug are identifiers only, not access permissions. |

## 12. Handling Errors When Reading Identifiers via REST API

| Symptom | Possibility | How to diagnose |
| --- | --- | --- |
| `401 Unauthorized` | Missing or invalid credential, expired token. | Check token type, Bearer/Basic usage, and expiry; do not paste tokens in tickets. |
| `403 Forbidden` | Token or account lacks permission/scope for endpoint. | Check workspace/repository Read permissions and matching scopes. |
| `404 Not Found` | Wrong workspace ID, stale repo slug, deleted repo, or hidden under current permissions. | Cross-check Bitbucket URL, previously saved UUID, and permissions. |
| `429 Too Many Requests` | Exceeded API rate limit. | Slow down, read `Retry-After` if present, cache, and paginate properly. |
| `workspace.name` differs from URL value | Confusing display name with slug. | Use `workspace.slug` instead of `name`. |
| No `repository.slug` in JSON | Response schema lacks top-level `slug` field or is abbreviated. | Read `full_name`, links, or GET repo resource. |
| Stored only `orders-api`, fetched wrong repo | Multiple workspaces have repos with the same slug. | Always verify workspace slug/UUID and repo UUID. |
| Parsing `values[].uuid` from `/user/workspaces` returns null | UUID sits inside `values[].workspace.uuid`. | Inspect endpoint JSON structure. |
| UUID comparison fails | Presence/absence of `{` `}`, casing, or stale data. | Normalize in a controlled way; store raw value too if needed. |
| API URL with `{uuid}` fails | Braces not encoded or endpoint does not support UUID. | Encode `%7B`/`%7D`, check endpoint docs and self link. |
| List missing repositories | Only read first page, token lacks permission, or wrong workspace scope. | Follow `next`, verify user and token boundary. |
| Repo UUID differs after fork | Fork creates a new repository. | Compare `uuid`, `parent`/fork links, and Git source via API. |

### Quick Check When Suspecting the Wrong Repo

1. Confirm **workspace slug** in the Bitbucket address bar and via `GET /workspaces/{workspace}`.
2. Open the right repository in that workspace; record URL and **`full_name`**.
3. Call `GET /repositories/{workspace}/{repo_slug}`, obtain **repo UUID**.
4. Compare with the UUID previously stored by the integration.
5. If mismatched, check forks/new repositories; if UUID matches but slug differs, check rename/move history.
6. Record findings along with API source and read timestamp; do not update production config based solely on display names.

## 13. Security and Operations When Reading Identifiers

GET endpoints are **read-only**, yet returned data can still reveal internal product names, projects, and private repositories. Therefore:

- Use only tokens belonging to users or applications **authorized by the organization**; grant least privilege. Official scopes vary by credential type: e.g., API token/Forge uses `read:workspace:bitbucket`, `read:repository:bitbucket`; OAuth uses its corresponding scope set per docs.
- **Never** embed tokens in URLs, commits, READMEs, PR descriptions, or logs. In CI, fetch from secret manager/secured variables and avoid printing `Authorization` headers.
- Do not assume knowing a UUID grants permission to read a private repository. The API still checks the caller.
- Do not expose sensitive repository names in public monitoring systems or dashboards without approval.
- When caching metadata, maintain mechanisms to update slug/full_name/links and clear access when appropriate.
- For webhook integrations, verify HMAC signature before trusting repository IDs; match UUID against an internal allowlist.
- When handling network/API errors, use bounded retry/backoff and provide contextual messages while redacting credentials.

## 14. Hands-On Exercise: Distinguishing Workspace, Repo Slug, and UUID

### Part A — Reading Mock JSON

Given two objects:

```json
{
  "workspace": {
    "name": "ACME Development",
    "slug": "acme-dev",
    "uuid": "{6b4e89a1-52d4-4c87-9b61-d2a5fcae7281}"
  },
  "repository": {
    "name": "Orders API",
    "full_name": "acme-dev/orders-api",
    "uuid": "{82bead2c-85cd-4f92-bc86-4a3abbbde451}",
    "project": { "key": "ORD" }
  }
}
```

Fill in the table:

| Question | Your answer |
| --- | --- |
| What is the Workspace name? | ... |
| What is the Workspace ID/slug? | ... |
| What is the Workspace UUID? | ... |
| What is the Repository name? | ... |
| What is the Repository slug? | ... |
| What is the Repository full_name? | ... |
| What is the Repository UUID? | ... |
| What is the Project key, and can it replace workspace slug? | ... |
| What is the repository web page URL? | ... |
| What is the path for GET repository API? | ... |

### Part B — Sandbox API Practice

Use only **workspaces/repositories you have read permission for**. If you lack credentials or practice resources, write out the URLs and analyze the mock JSON on paper **without calling a live API**.

1. Open a repo in the Bitbucket UI and note the `workspace-slug/repo-slug` pair.
2. Call `GET /workspaces/{workspace}`, record `name`, `slug`, `uuid`.
3. Call `GET /repositories/{workspace}/{repo_slug}`, record `name`, `full_name`, `uuid`, `links.self.href`.
4. Call the list repositories endpoint and check whether `next` appears; do not assume the first page always contains the repo you need.
5. Simulate renaming `orders-api → order-service`: state which fields must be updated and which must be kept to recognize the repo.
6. Simulate `acme-dev/orders-api` and `acme-labs/orders-api`: prove why sharing a repo slug does not mean being the same repository.

### Part C — Self-Check Questions

1. Is the Workspace ID referred to in the Bitbucket Cloud UI a slug or a UUID?
2. Why is `full_name` not yet an immutable identifier?
3. If a repository display name is `Orders API`, should you always use `Orders-API` in URLs? Why?
4. Does `/2.0/user/workspaces` return the workspace UUID at `values[].uuid` or `values[].workspace.uuid`?
5. Can you derive a repository UUID by hashing the string `acme-dev/orders-api`?
6. When a repo is renamed, what should be used as the reconciliation key for integration data?
7. Can you use project key `ORD` instead of `acme-dev` in `/repositories/{workspace}/{repo_slug}`?
8. Why can `BITBUCKET_COMMIT` not replace `BITBUCKET_REPO_UUID`?
9. Why does a webhook payload containing a repo UUID still need authentication?
10. When a GET returns 404, should you definitively conclude the repo was deleted?

**Hints:** (1) Workspace ID is the slug; (2) it can change on rename/move; (3) no, must use exact slug; (4) `values[].workspace.uuid`; (5) no, Bitbucket assigns UUIDs; (6) repository UUID; (7) no; (8) commit SHA identifies a commit, UUID identifies the repo; (9) UUID is not an authentication signature; (10) no, could be a wrong slug or missing permissions.

## 15. Integration Checklist

- [ ] I can distinguish **workspace name, slug, and UUID**.
- [ ] I know repo URLs take the form `workspace-slug/repo-slug`, **never** using project key in place of workspace.
- [ ] I retrieve repo UUIDs via the API instead of generating them from names/slugs.
- [ ] I store UUIDs for internal keys and slug/full_name for display/URLs.
- [ ] I do not assume every response contains the same field set or `repository.slug`.
- [ ] I use `links.self.href` or documented endpoints for follow-up calls.
- [ ] I handle `values` / `next` pagination when listing workspaces/repositories.
- [ ] I distinguish Git commit SHA, Pipeline UUID, and project UUID from repository UUID.
- [ ] I check the impact of renames/moves on Git remotes, webhooks, and CI.
- [ ] I use the right credential type, minimal scopes, and never log secrets.
- [ ] I verify permissions on private repositories before explaining 403/404.
- [ ] I validate identifiers from APIs/webhooks within code-change and team policy contexts.

## 16. Official Reference Documentation

- [Atlassian Developer — Bitbucket Cloud REST API: Workspaces](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-workspaces/): reading workspaces, `slug`, `name`, `uuid` structure, `/user/workspaces` pagination.
- [Atlassian Developer — Bitbucket Cloud REST API: Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/): GET repository, listing repositories, repository object and `full_name`/`uuid`.
- [Atlassian Developer — REST API introduction: UUID, URI, fields](https://developer.atlassian.com/cloud/bitbucket/rest/intro/): braced UUID format, URI encoding, using repository UUIDs, `fields`, and API permissions.
- [Atlassian Developer — Deprecating teams API endpoints](https://developer.atlassian.com/cloud/bitbucket/bitbucket-api-teams-deprecation/): using workspace slug or UUID instead of legacy team/owner identifiers.
- [Atlassian Support — What is a workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/): Workspace ID, display name, and impact of changing Workspace ID.
- [Atlassian Support — What is a repository slug?](https://support.atlassian.com/bitbucket-cloud/kb/what-is-a-repository-slug/): how slugs are derived from repository names.
- [Atlassian Support — Consequences of renaming a repository](https://support.atlassian.com/bitbucket-cloud/kb/consequences-and-considerations-of-renaming-a-repository/): impact on URLs, Git remotes, CI, and webhooks.
- [Atlassian Support — Variables and secrets in Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): workspace/repository slug, UUID, full_name, and commit variables.

## Summary

When reading the Bitbucket Cloud REST API, distinguish **display names** from **URL slugs** and **object UUIDs**. A workspace is identified by `workspace.slug` or `workspace.uuid`; a repository has a `full_name` of `workspace-slug/repo-slug` and its own `repository.uuid`. Slugs help humans locate and open repositories; **UUIDs are better suited for integration data that must remain durable across renames**. Before using identifiers to call APIs, enforce permissions, process webhooks, or correlate Pipelines results, verify the **right workspace, right repository, right credential**, and read the `links` provided by Bitbucket.
