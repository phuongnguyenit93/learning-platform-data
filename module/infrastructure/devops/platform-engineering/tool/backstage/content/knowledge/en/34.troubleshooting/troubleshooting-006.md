# Handling Out-of-Sync Discovery and Expired SCM Credentials

> **Chapter:** Troubleshooting. **Module:** DEVOPS_BACKSTAGE — building a developer portal with Backstage, combining Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience. This lesson focuses on handling repositories not being discovered on schedule, stale Catalog metadata, and expired or unauthorized Source Code Management (SCM) credentials.

## 1. Symptoms and Impact

The Backstage Software Catalog pulls entity descriptors from SCM repositories. Discovery providers locate repositories and descriptors; the Catalog processes locations to create or update entities. When a link in this chain breaks, you may observe:

- A new repository already has `catalog-info.yaml` yet fails to appear in the Catalog.
- An existing entity still displays, yet its description, tags, owner, or annotations remain unchanged after commits.
- The provider schedule runs late, times out, or repeatedly logs errors.
- Backend logs show SCM authentication failures, rate limits, or repository-not-found errors.
- Entities show processing errors, unreachable source locations, or missing owner relations.
- Private repositories disappear from discovery results after credentials change.

Similar symptoms can stem from different root causes. An undiscovered repository is a discovery issue; an existing location with un-updated entities usually involves fetching, Catalog processing, or refresh. Expired credentials can break both discovery and descriptor reads.

Stale metadata can lead developers to contact the wrong owner, open the wrong repository, or rely on outdated documentation. An entity merely still being visible does not prove sync is healthy; inspect the source, last update timestamp, provider health, and processing status.

## 2. Understanding the Sync Stages

~~~mermaid
flowchart TD
    A["GitHub organization / repository"] --> B["GitHub integration credential"]
    B --> C["Discovery provider schedule"]
    C --> D["List and filter repositories"]
    D --> E["Find catalog descriptor"]
    E --> F["Catalog Location"]
    F --> G["Fetch descriptor"]
    G --> H["Validate and process entity"]
    H --> I["Resolve owner / system references"]
    I --> J["Software Catalog"]
    J --> K["Backstage UI and API"]
    L["Commit metadata update"] --> A
    M["Entity/location refresh"] --> G
~~~

| Stage | Component | Completion Signal |
|---|---|---|
| SCM connectivity | GitHub integration and credentials | Backend reads API/repositories |
| Discovery | GitHub discovery provider | Repositories found matching org/filters |
| Descriptor discovery | `catalogPath` and branch | Correct `catalog-info.yaml` found |
| Location registration | Catalog Location | Source location appears |
| Fetch/process | Catalog backend | Descriptor read and validated |
| Reference resolution | Catalog processor | Owner/System relations resolved |
| Entity update | Software Catalog | New metadata displayed |

**Discovery schedule is not the same as entity refresh.** The provider schedule discovers repositories and syncs the list of locations. Catalog processing reads and processes registered locations. Refreshing an entity/location re-reads an existing descriptor, but it cannot fix filters or credentials that prevent a new repository from ever being discovered.

## 3. Classify the Incident Before Changing Config

| Symptom | First Layer to Investigate |
|---|---|
| New repository missing from Catalog | Discovery provider, organization, filter, branch, path |
| Repository exists on GitHub, provider does not list it | SCM credential, org/repository permissions, API rate limit |
| Location does not appear | Provider execution and descriptor discovery |
| Location exists, entity does not | Fetch, YAML/schema, catalog rules, processor |
| Entity exists, metadata is stale | Refresh/processing, source branch/path, cache, and commit time |
| Owner wrong or relations missing | `spec.owner`, Group/User entities, and reference resolution |
| Multiple entities/sources declare one component | Duplicate entity ref and location ownership |
| Provider schedule does not run on time | Scheduler, backend health, timeouts, and provider logs |

Record entity reference, repository URL, branch, descriptor path, provider ID, latest commit, and error timestamp. Do not bulk-delete entities or re-register locations before understanding the cause.

## 4. Checking SCM Credentials and Expiration Modes

Credentials are usually configured in the Backstage backend's GitHub integration. The provider selects the integration matching the host to call the GitHub API. Depending on organizational policy, this may use a Personal Access Token (PAT) or a GitHub App.

### 4.1. Personal Access Token

A PAT can become invalid or unusable when:

- It reaches its expiration date.
- A user revokes the token.
- The token owner is locked/deleted or loses organization membership.
- A fine-grained token has not been approved by the organization.
- The token lacks read permissions on metadata/content or target repositories.
- The organization requires SSO authorization and the token is not SSO-authorized.
- The secret manager still holds an old value after token rotation.

Do not assume every 401 is caused by an expiration date. Wrong tokens, revoked tokens, wrong hosts, or broken secret injection also cause authentication errors.

### 4.2. GitHub App

A GitHub App typically uses a private key and App/installation metadata to mint short-lived installation access tokens. The backend/integration refreshes tokens automatically when configured correctly.

Distinguish:

- App private key: credential authenticating the App; can be rotated or revoked.
- Installation access token: short-lived token issued to an installation.
- App installation permissions: defines which repositories and scopes the App can access.
- Organization approval: organizations may require approving the App or repository access.

When an installation token expires normally, a properly configured integration requests a new one. If token minting fails, inspect the private key, App ID/installation, permissions, and installation status.

### 4.3. Minimum Permissions

Discovery primarily needs to list repositories and read descriptor contents. Grant corresponding read-only access:

- Metadata/repository listing scoped to target organizations.
- Contents read on repositories containing descriptors.
- Organization/repository visibility required to list private repositories.
- For GitHub Apps, install the App on the exact organizations/repositories with minimal permissions.

Exact permission names depend on endpoints and provider versions. Check the integration in use; never grant code write permissions if discovery only reads.

## 5. Interpreting SCM Error Codes

HTTP status codes provide orientation but must be combined with response bodies, GitHub headers, and Backstage logs.

| Code/Status | Common Possibility | Where to Check |
|---|---|---|
| 401 Unauthorized | Invalid, expired, revoked, or unloaded token | Secret source, token status, host, rotation |
| 403 Forbidden | Missing permission, org policy, SSO, or rate limit | Response body, rate-limit headers, SSO, App installation |
| 404 Not Found | Repository/file missing, or credential cannot see private resource | Owner/repo, branch, path, repository access |
| 422 Unprocessable Entity | Invalid request/filter/API input | Endpoint, query, filter, and response message |
| 429 Too Many Requests | Rate limit if returned by endpoint/proxy | `Retry-After` and reduce frequency |
| Timeout / DNS / TLS | Network, proxy, DNS, certificate, or slow API | Outbound connectivity and timeouts |
| 5xx | Temporary SCM/provider/backend dependency error | Retries, upstream service incident, scheduler backlog |

GitHub can return 403 for both permission denied and rate limits. Inspect `X-RateLimit-Remaining`, `X-RateLimit-Reset`, `Retry-After`, and SSO notices if present. Never conclude 403 definitely means missing token scopes.

### 5.1. 404 on Private Repositories

Unauthorized private repositories can return 404 to avoid disclosing resource existence. Cross-check with a credential known to hold access and check App installation before concluding the repository was deleted.

### 5.2. Rate Limits Differ from Expired Tokens

If a token is valid yet its quota is exhausted, requests will be throttled until the reset time. Minting a new token does not necessarily resolve primary rate limits; reduce scan scope, frequency, or duplicate requests instead.

## 6. Collecting Evidence Safely

Before changing tokens, branch filters, or schedules, gather:

- Timestamp and timezone of the last provider run.
- Configured provider ID and organization.
- Expected repository/branch/path.
- Backend logs around the error timestamp.
- Redacted HTTP status and response message.
- Rate-limit/`Retry-After` headers if present.
- Token creation/expiration dates and secret source.
- Entity reference, source location, and processing status.
- Commit SHA holding updated metadata.
- Repository access result using an approved credential.

Never copy raw `Authorization` headers, tokens, private keys, or secret manager values into tickets/chats/logs. Redact credentials and personal data before sharing evidence.

Provider logs show discovery schedules, organization queries, repository filtering, and descriptor discovery. Catalog processing logs show location fetches, YAML parsing, entity validation, and reference resolution. A successful provider run does not prove every entity processed cleanly.

## 7. Inspecting GitHub Integration in Backstage Config

GitHub integration config usually lives in `app-config.yaml` or corresponding environment/secret config layers:

~~~yaml
integrations:
  github:
    - host: github.com
      token: GITHUB_TOKEN_FROM_SECRET
~~~

`GITHUB_TOKEN_FROM_SECRET` is a placeholder, not a real token. In real deployments, reference environment variables or a secret store per Backstage config mechanics, such as the `GITHUB_TOKEN` environment variable. Never commit real tokens to `app-config.yaml`, Docker images, logs, or repositories.

### 7.1. Checking Secret Injection

Verify in the backend's runtime environment:

- Does the secret manager hold the new secret version?
- Does the workload identity/secret mount have permission to read the secret?
- Is the environment variable spelled properly?
- Did the backend process pick up the new value after rotation?
- Are multiple backend replicas running different secret versions?
- Does any config overlay override the value?

Never print environment variable values to the console to verify them. Use secret versions, timestamps, deployment revisions, and API behavior instead of displaying secrets.

### 7.2. Credentials Across Multiple Hosts

If Backstage connects to both `github.com` and GitHub Enterprise, each host needs an appropriate integration entry. Verify the provider accesses the right host with the right credential. Never reuse one token across hosts/organizations unless authorized for them.

## 8. Safely Rotating a PAT

When a PAT nears expiration or has expired, rotate credentials in a controlled process.

1. Identify the owner, host, organization, and repository scope of the old token.
2. Create a new token with minimal required read permissions.
3. Complete organization approval/SSO authorization if required.
4. Store the new token in the secret manager under a new secret version.
5. Update the Backstage backend's reference to the new secret.
6. Roll/restart the backend per deployment strategy so all replicas pick up the new credential.
7. Verify the backend can read the organization and private repositories.
8. Run controlled discovery/refresh and verify entity updates.
9. Monitor authentication/rate-limit errors across at least one provider cycle.
10. Revoke the old token once confirmed no workloads still use it.

If a token was exposed or revoked due to an incident, prioritize immediate revocation and switch to new credentials per incident response procedures; do not keep a compromised token active for overlap.

### 8.1. Multiple Backend Replicas

When running multiple Backstage backend replicas, the rollout must ensure every replica shares the same secret version. A single replica still holding an old token can cause intermittent discovery failures.

Record the secret version, backend deployment revision, replica count, timestamp when the last replica picked up the new secret, and post-rotation provider executions.

### 8.2. Restarts and Config Reloading

Updating a secret in the secret manager does not guarantee running processes read the new value. Reload behavior depends on how secrets and config are deployed. If the integration reads tokens from the environment at startup, restart/roll out the backend to load the new value. Follow deployment procedures and verify all replicas.

Do not restart the entire portal indiscriminately if only the Catalog backend needs credentials. Target the right workload and perform an appropriate rollout.

## 9. Fixing GitHub App Credentials

If using a GitHub App, verify in sequence:

1. Does the App still exist and remain installed on the organization?
2. Does the installation cover the repositories needing discovery?
3. Are the App ID/installation ID accurate?
4. Is the current private key valid and readable by the backend?
5. Was the private key rotated/revoked while the secret store remained un-updated?
6. Do App permissions include metadata/content read and repository listing?
7. Did the organization change policies or require re-approval?
8. Can the backend mint a fresh installation access token?

### 9.1. Rotating the Private Key

When a private key nears expiration or is compromised, generate a new key via GitHub App procedures, store it securely, update secret references, and roll out the backend to consume the new key. Once you verify the App mints installation tokens and the provider reaches repositories, revoke the old key per procedure.

If a key is compromised, handle it as a security incident: revoke it, assess access activity, review audit logs, and confirm no out-of-scope repositories were read.

### 9.2. Expired Installation Access Tokens

Installation tokens are short-lived. If the backend stops minting fresh tokens automatically, check integration config, private key, App/installation permissions, and clock/time synchronization. Never save temporary installation tokens as long-term credentials.

## 10. Inspecting GitHub Discovery Provider Configuration

Example provider configuration for an organization:

~~~yaml
catalog:
  providers:
    github:
      production:
        organization: acme-platform
        catalogPath: /catalog-info.yaml
        filters:
          branch: main
          repository: '.*'
        schedule:
          frequency:
            minutes: 30
          timeout:
            minutes: 3
          initialDelay:
            seconds: 15
~~~

Values are illustrative; adjust to match your provider version and organizational naming conventions.

Check:

- Provider module is registered in the Catalog backend.
- Provider ID `production` matches logs and config.
- `organization` matches the target organization to scan.
- `catalogPath` matches descriptor locations.
- `filters.branch` is the branch containing descriptors.
- `filters.repository` matches target repositories.
- Schedule has sensible `frequency`/`timeout`.
- Integration credential uses the right host.

### 10.1. Overly Narrow Filters

If a new repository is missing, inspect regexes, branches, and paths. A regex matching only `service-*` will skip `orders-api` if its name does not fit the pattern. Do not blindly widen organization-wide filters; verify naming rules first.

### 10.2. Wrong Branch or Path

The provider looks for descriptors on the configured branch. If the file exists only on `develop` while the filter requires `main`, discovery will miss it. Verify the branch exists, credentials can read it, the file path/case is exact, and changes are pushed to remote.

### 10.3. Provider Schedule Timing Out

If repository counts are large or the GitHub API is slow, scans can exceed the timeout. Check repository count, filters, API rate limits, concurrency, and duration logs. Increase the timeout only after confirming the scan genuinely requires more time; do not mask credential errors or unbounded queries.

## 11. Discovery Out of Sync with Catalog Refresh

This is one of the easiest points to confuse.

**Case A — New Repository Has Not Appeared**

- Discovery provider has not run yet or failed to complete.
- Repository does not match filters.
- Credential cannot list the repository.
- Descriptor is absent from the configured branch/path.
- Provider failed before creating the location.

Action: inspect provider schedule/logs, GitHub API access, filters, and descriptor path. Refreshing a non-existent entity cannot replace discovery.

**Case B — Location Exists, Metadata Remains Stale**

- Source descriptor has not been re-fetched.
- Location/entity refresh has not run or is queued.
- Commit landed on a branch different from the one Catalog reads.
- Processing error caused by YAML/schema/references.
- Catalog queue is backlogged.

Action: open the entity/location and use Refresh if permitted and supported by your version; check processing status/logs. Verify the source URL and recent commits.

**Case C — Entity Has Processing Errors**

- Invalid YAML or missing required fields.
- Entity kind disallowed by `catalog.rules`.
- Owner/System reference unresolved.
- Bad annotations or source URLs.
- SCM credential cannot read the descriptor.

Action: fix the metadata source with review, ensure referenced entities exist, and refresh.

### 11.1. Two Sync Latencies

Total time from commit to UI can include waiting for the discovery schedule, provider scan, Catalog location fetch/refresh, parsing/validation/reference resolution, and UI/API caching. Record timestamps for each milestone instead of merely reporting "Catalog is slow."

## 12. Inspecting Entities and Source Locations

For a known Component, check:

- Entity reference and namespace.
- Source location URL and repository.
- Descriptor branch/path.
- Commit SHA or source update timestamp if available.
- Processing errors.
- Owner/System relations.
- Provider ID and location ownership if present in metadata/logs.

Do not delete entities to force discovery to rerun. Deleting can break references, disrupt TechDocs links, or break plugins relying on entity refs.

### 12.1. Stale Entity Despite Accurate Source

If the source URL is right and GitHub has new commits, refresh the location/entity and inspect the processor. If refresh succeeds yet metadata stays stale, verify the branch/path in the source location and check whether the descriptor is being read from the expected commit.

### 12.2. Duplicate Entities

Multiple repositories/locations may declare the same kind/namespace/name. Inspect entity sources and locations before making changes. Pick one clear authoritative owner, migrate references per procedure, and remove duplicate descriptors via reviewed pull requests. Never edit entities directly in the Catalog database.

### 12.3. Stale Owner/System References

If owner metadata changed yet the new Group has not been ingested, the entity may exist while relations fail to resolve. Sync Groups/Users/Systems from the authoritative identity source first, then refresh the Component. Never revert the owner to an old group just to hide processing errors.

## 13. Rate Limits and Sync Schedules

Scanning an entire organization too frequently can exhaust GitHub API quotas, especially across multiple providers/backend replicas.

Investigate repository counts in scan scope, provider run counts, requests per scan, remaining quota/reset times, timeouts/retries, and overlapping providers.

Mitigations:

- Scope organizations/repositories using appropriate filters.
- Choose frequencies aligned with actual update needs.
- Avoid configuring multiple providers scanning overlapping scopes.
- Use GitHub Apps/credentials suited to scale and policy.
- Respect `Retry-After` and reset timestamps.
- Track scan duration and processed repository counts.
- Distinguish quota exhaustion from permission denied.

Do not increase schedule frequency to fix stale metadata if the actual cause is missing provider permissions or broken descriptor processing.

## 14. Observability and Alerting

Catalog operational dashboards should separate discovery health from entity processing health.

| Signal | Meaning |
|---|---|
| Provider last run / duration | Most recent discovery run and elapsed time |
| Provider run failures | Count of failed provider scans |
| Repositories discovered | Repositories matching filters |
| Locations added/removed | Catalog source churn |
| Catalog processing errors | Descriptor fetch/validation/processor errors |
| Entity refresh age | Time since last entity update |
| SCM auth failures | Authentication/authorization errors |
| SCM rate-limit remaining | Remaining API quota |
| Scheduler lag | Delayed provider or processing jobs |
| Unresolved owner references | Entities with unresolved ownership |

Exact metric names depend on Backstage version and instrumentation. If built-in metrics are absent, add log-based metrics or custom instrumentation. Do not assume all signals in the table exist as default metrics.

### 14.1. Useful Log Fields

Log provider ID, organization, repository slug, source location, operation type, result/status, HTTP status, duration, retry count, rate-limit reset timestamp, entity reference, and backend replica/revision. Never log tokens, private keys, `Authorization` headers, or resolved config.

### 14.2. Suggested Alerts

- Provider fails to complete successfully across consecutive cycles.
- Discovered repository count drops abnormally.
- SCM auth failures spike.
- Rate limit nears exhaustion or repeatedly resets.
- Processing errors increase or persist too long.
- Critical entities become stale beyond freshness thresholds.

Alerts need owners, severities, dashboard/log links, and runbooks. Do not alert every time a repository lacks a descriptor if that is expected.

## 15. End-to-End Troubleshooting Workflow

1. **Determine scope:** repository, organization, provider ID, branch, descriptor path, entity ref, and commit time.
2. **Check provider:** last successful run, discovered repository count, and filters.
3. **Check credentials:** classify HTTP status, secret version, host, permissions, PAT expiry, or GitHub App installation/private key.
4. **Check source:** repository still exists, branch/path accurate, descriptor merged/pushed.
5. **Check Catalog Location:** is the location registered? If not, fix discovery; if yes, inspect URL and processing.
6. **Check descriptor/references:** YAML, entity kind, `metadata.name`, owner, System, and annotations.
7. **Restore sync:** rotate credentials or fix filters/paths, roll out backend if needed, wait for provider run, refresh location/entity.
8. **Verify:** compare source commit against entity metadata, owner relations, repository links, processing status, and provider health.

## 16. Credential Rotation and Resync Runbook

~~~text
TRIAGE
  |
  +--> Confirm provider ID / organization / repository
  |
  +--> Classify SCM response: 401 / 403 / 404 / rate limit / network
  |
  v
CREDENTIAL CHECK
  |
  +--> PAT: expiry, revoke, scope, SSO, organization approval
  |
  +--> GitHub App: private key, app/installation, permissions
  |
  v
ROTATE
  |
  +--> Create replacement credential with read-only scope
  +--> Store new secret version
  +--> Roll backend replicas to consume new version
  +--> Verify SCM API access
  |
  v
DISCOVERY
  |
  +--> Run/wait provider schedule
  +--> Verify repository and descriptor location
  |
  v
CATALOG PROCESSING
  |
  +--> Refresh known location/entity if needed
  +--> Check YAML, owner and System references
  |
  v
VERIFY
  |
  +--> Entity metadata matches source commit
  +--> Owner/System relations resolved
  +--> Provider and processing errors cleared
  +--> Revoke old credential after successful rotation
~~~

Do not bulk-delete entities/locations, wipe the Catalog database, or re-register every repository as a first step. If rotation cannot be completed immediately, preserve existing entities, notify owners, and prioritize restoring SCM access. Never fabricate metadata or guess owner values to cover up stale states.

## 17. Practice Lab: Simulating Expired Credentials and Recovering Discovery

### Objectives

- Recognize provider failures caused by SCM credentials.
- Distinguish discovery failures from processing failures.
- Rotate a PAT or GitHub App credential in a lab environment.
- Restore the provider schedule and Catalog processing.
- Prove updated metadata syncs cleanly and owner relations resolve.

### Lab Prerequisites

- Backstage sandbox with Catalog backend and GitHub discovery provider.
- Test GitHub organization/repository containing `catalog-info.yaml`.
- Secret manager or environment secret injection mechanism for the backend.
- Revocable test PAT or test GitHub App installation.
- Access to backend logs and the Catalog UI.
- Existing and new owner Groups already ingested.
- Never revoke production credentials or put real tokens in the lab.

### Lab A — Baseline

1. Record provider ID, organization, branch, `catalogPath`, and schedule.
2. Confirm the repository is discovered.
3. Confirm the entity appears and owner relations resolve.
4. Record commit SHA, entity metadata, and provider last-run timestamp.
5. Commit a description change in the lab repository.
6. Wait for provider/refresh and measure update time.

### Lab B — Simulate Credential Failure

1. Use a revocable test token or an isolated test environment.
2. Revoke the token or replace it with an invalid credential in the lab.
3. Wait for the provider schedule to run.
4. Collect status codes and redacted logs.
5. Identify whether the failure lies in integration, provider discovery, or Catalog processing.
6. Verify the old entity still displays, though data may be stale.
7. Do not delete locations/entities during diagnosis.

### Lab C — Rotate Credential

1. Mint a new PAT or rotate the GitHub App private key in the lab.
2. Grant minimal read permissions for the repository/organization.
3. Store the credential in the secret manager.
4. Update the backend's secret reference.
5. Roll/restart the backend if the secret mechanism does not hot-reload.
6. Verify all backend replicas load the new secret version.
7. Verify SCM API access without printing secrets to logs.

### Lab D — Restore Discovery and Processing

1. Wait for the provider schedule or trigger a supported execution mechanism.
2. Confirm the repository is listed and descriptor is found.
3. Confirm the Catalog Location exists/updates.
4. Refresh the entity/location if needed and permitted.
5. Check processing status and owner/System references.
6. Compare entity description/tags with the new commit.
7. Revoke the old token once rotation is verified.

### Lab E — Test Independent Failures

1. Keep credentials valid, yet change the branch filter to a branch lacking the descriptor.
2. Confirm the provider fails to find the file.
3. Restore the right branch and verify discovery.
4. Edit the YAML owner to a non-existent Group in the lab branch.
5. Confirm the location is fetched, yet the entity reference fails to resolve.
6. Restore the Group reference and refresh to verify processing succeeds.

### Lab Log

| Milestone | Evidence | Outcome |
|---|---|---|
| Baseline | Provider ID, entity ref, commit SHA | Recorded |
| Credential failure | HTTP status, redacted logs | Classified |
| Rotation | Secret version, backend revision | Loaded |
| Discovery | Repository/location count | Discovered |
| Processing | Entity status and relations | Processed |
| Metadata | Description/tags/owner before and after | Matches source |
| Cleanup | Old credential revoked | Completed |

Do not record tokens, private keys, or raw `Authorization` headers in the lab log.

## 18. Incident Closure Checklist

- [ ] Identified exact provider ID, organization, repository, branch, and descriptor path.
- [ ] Distinguished discovery, location registration, and Catalog processing.
- [ ] Accurately classified 401/403/404/rate limit/network.
- [ ] Verified new credential and minimal read permissions.
- [ ] All backend replicas loaded the new secret version.
- [ ] Provider schedule completed cleanly.
- [ ] Repository and descriptor discovered.
- [ ] Catalog Location verified.
- [ ] Entity processing has no remaining related errors.
- [ ] Description, tags, owner, and annotations match source.
- [ ] Owner/System relations resolve accurately.
- [ ] No unintended duplicate entities/locations exist.
- [ ] Old credential revoked after successful rotation.
- [ ] No secrets appear in logs/tickets.
- [ ] Dashboards/alerts and runbook owners updated.

## 19. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Refreshing entity when repository is not yet discovered | Does not create a new location | Restore provider discovery first |
| Waiting for provider schedule to fix entity processing error | Metadata stays stale | Refresh location and inspect processor error |
| Assuming all 403s mean missing scopes | Misses rate limits or SSO | Check response body and rate-limit headers |
| Assuming 404 means repository was deleted | Misses private repo visibility issue | Check repository visibility permissions |
| Updating token without backend loading new secret | Auth errors persist on stale replicas | Check secret version and rollout |
| Using installation token as long-term credential | Repeated failures on expiry | Configure GitHub App to mint fresh tokens |
| Granting write permission for discovery | Enlarges blast radius on leak | Least-privilege read permissions |
| Increasing schedule frequency during rate limit | Exhausts quota faster | Narrow filters and tune schedule |
| Deleting entities/locations to force sync | Breaks links and creates extra errors | Inspect source and perform controlled refresh |
| Editing metadata directly in Catalog DB | Source and Catalog drift apart | Edit descriptor in repository |
| Not checking Group/System references | Owner relations remain broken | Ingest referenced entities first |
| Closing incident just because entity is visible | Misses stale data | Compare source commit against entity metadata |

## 20. Self-Check Questions

1. Which stages are the discovery provider and Catalog processing each responsible for?
2. Why cannot a missing new repository be fixed merely by refreshing an entity?
3. When metadata is stale despite an existing location, what should you inspect?
4. How do HTTP 401 and 403 differ during credential investigations?
5. Why is HTTP 404 insufficient proof that a private repository was deleted?
6. How does an expired PAT differ from a GitHub App installation access token?
7. Why must you verify all backend replicas after rotating a secret?
8. At a high level, what permissions does a discovery provider require?
9. What symptoms do wrong branch/repository/`catalogPath` filters cause?
10. How do you distinguish rate limits from permission denied?
11. When should you run the provider schedule vs. refresh a location/entity?
12. Why should you avoid deleting Catalog entities to fix stale data?
13. What evidence proves credential rotation and metadata sync succeeded?
14. What information must never be written to tickets or backend logs?

**Reference answers:** (1) Provider finds repositories/descriptors and manages locations; Catalog fetches, validates, resolves references, and stores entities. (2) Refreshing an entity cannot create a location for an undiscovered repository. (3) Source URL/branch/path, refresh state, processing errors, commits, and queue. (4) 401 is typically an invalid credential; 403 can be permissions, SSO, organization policy, or rate limits. (5) Unauthorized private resources can return 404. (6) PATs have fixed expiry/revocation; short-lived GitHub App installation tokens are regenerated from App credentials when integration config is valid. (7) Stale replicas can keep using old secrets and cause intermittent failures. (8) Read permissions for repository metadata/contents and listing permissions scoped to the target organization/repositories. (9) Repositories or descriptors cannot be found. (10) Check response body, remaining/reset headers, and `Retry-After`. (11) Provider schedule discovers repositories/locations; refresh reprocesses known locations/entities. (12) Can break sources/references without fixing the root cause. (13) New secret version loaded, provider succeeds, entity metadata/relations match the commit. (14) Tokens, private keys, `Authorization` headers, secret values, and unnecessary PII.

---

**Operational Principle:** remediate at the exact failing layer: credential/SCM access, discovery provider, Catalog Location, or entity processing. Rotate credentials via a secret manager and verify all backend replicas; restore the provider before refreshing known sources; and close the incident only when entities, owner/System relations, and metadata all match the source repository.
