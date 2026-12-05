# Rolling Back Configuration and Verifying Effective Values on Clients

When a configuration change causes errors after release, operations teams must return the system to a configuration known to work reliably. Selecting an earlier Git revision or reverting a commit only restores the configuration source; Config Server must still read that revision, Config Clients must reload their `Environment`, and running components must actually use the restored values.

Therefore, configuration rollback has three layers to verify: **revision at the source**, **values returned by Config Server**, and **actual effective values and runtime behavior on each Config Client**. This article walks through rolling back with Git, pinning an earlier label, triggering refreshes, inspecting individual instances, and monitoring after restoration. The examples use Spring Cloud Config's Git backend; with Vault, native, or composite backends, you must also restore the corresponding version of each source.

## 1. Distinguishing source rollback from runtime rollback

A system may have restored Git while clients still run old values. Conversely, Config Server may serve old values while certain client beans retain previously bound new configuration.

| Layer | Question to answer | Evidence to verify |
| --- | --- | --- |
| Git/backend | Which revision does the configuration source point to? | Commit SHA, tag, version, or secret version |
| Config Server | Does the server return the expected configuration set? | Environment JSON, `version`, `propertySources` |
| Config Client | Has the client loaded the expected configuration? | `Environment`, property sources, and release ID |
| Runtime component | Which values are beans, pools, or clients using? | Binding, component state, and actual behavior |
| Entire cluster | Have all instances recovered? | Per-instance check results and metrics |

A `git revert` does not automatically refresh applications. A `/actuator/refresh` request also does not guarantee every bean updates at runtime. Complete and verify each layer before declaring rollback successful.

## 2. Preparing rollback capability before release

Rollback is fast when every release is traceable and reproducible. For configuration in Git, use immutable tags or record the full commit SHA of the deployed version.

For example, a configuration file can include a non-sensitive release identifier:

~~~yaml
config:
  release-id: orders-prod-2026.11.03

orders:
  http:
    read-timeout: 8s
  retry:
    max-attempts: 3
~~~

`config.release-id` is metadata defined by the release process. It helps clients report which configuration bundle they are using even when operators lack permission to read the full `Environment`. Never put passwords, tokens, or sensitive data into release metadata.

A release manifest can record:

~~~yaml
release:
  id: orders-prod-2026.11.03
  application: orders-service
  profile: prod
  label: orders-prod-2026.11.03
  git-commit: 4b7f2b6d7b0e9c1a2f3d4e5f60718293a4b5c6d7
~~~

The manifest should be stored in an appropriate release/audit system. It records the deployed label and commit; it does not replace verifying which revision Config Server is actually serving.

Before releasing, record:

- Application, profile, and label being deployed.
- Git commit SHA or version of each backend.
- Critical keys affecting connections, timeouts, retries, pools, feature flags, or security.
- Config Server replicas and Config Client instances in scope.
- Refresh method, restart method if beans do not support refresh, and success verification criteria.
- Previous revision along with how to revert to it.

## 3. Choosing the right rollback strategy

There are two common approaches when using a Git backend.

| Strategy | How it is performed | When appropriate |
| --- | --- | --- |
| Revert commit | Create a new commit reversing the faulty change | Shared branches where review/audit history must be preserved |
| Re-select old label | Clients or deployments request a previously released tag/commit | Need to pin a group of clients back to a known revision |
| Rollback with new tag | Create a rollback tag pointing to the old commit under immutable tag policy | Want an explicit release name for the rollback event |

For shared branches like `main`, `git revert` is generally preferred to create a new commit. This preserves history and avoids rewriting the branch history that Config Servers fetch from. Avoid `git reset --hard` combined with force push on branches used by multiple people or systems; doing so can leave clones and release workflows with inconsistent histories.

If clients pin immutable tags, you can redeploy the previous label. Never move or overwrite an old release tag; if a new name is needed, create a separate rollback tag pointing to the verified commit.

## 4. Rolling back with `git revert`

Suppose the offending commit is `9c8d7e6`. After confirming that commit contains only changes to reverse, create a revert commit:

~~~bash
git checkout main
git pull --ff-only origin main
git revert 9c8d7e6
git push origin main
~~~

If the commit contains mixed changes that cannot be reverted wholesale, create an intentional fix commit and review it as a new change. For merge commits, identify the mainline parent before running `git revert -m`; never guess the parent number.

After pushing:

1. Confirm the revert commit appears on the remote.
2. Record the new commit's SHA.
3. Verify file contents have returned to the desired values.
4. Confirm the webhook or release pipeline triggered Config Server to fetch.
5. Verify each Config Server before refreshing clients.

A revert commit creates a new revision whose configuration content matches the prior state. Config Server's `version` field will be the SHA of the revert commit, not the SHA of the historical commit whose content was restored.

## 5. Rolling back via a previously released label

If Config Client has an explicit label configured, it can request the old tag again:

~~~yaml
spring:
  application:
    name: orders-service
  profiles:
    active: prod
  config:
    import: "configserver:https://config.internal.example"
  cloud:
    config:
      label: orders-prod-2026.10.28
~~~

The label can be supplied via a deployment environment variable:

~~~text
SPRING_CLOUD_CONFIG_LABEL=orders-prod-2026.10.28
~~~

Update the label in the manifest/deployment and restart or redeploy clients according to how Config Data is configured for the application. If the label is provided before Config Data import runs, the client requests that exact revision. Do not assume changing an environment variable inside a running container automatically alters the label used at startup.

Before shifting traffic, query Config Server with the old label to confirm the tag/commit exists and returns the right content. If using tags, protect them from deletion or movement. If using commit SHAs, record the full SHA and verify your Config Server Git backend version supports commit-SHA labels.

## 6. Verifying Config Server reads the rollback revision

Config Server exposes the Environment endpoint by application, profile, and label:

~~~bash
curl --fail --silent --show-error \
  https://config.internal.example/orders-service/prod/orders-prod-2026.10.28
~~~

With a Git backend, the JSON response typically includes a `version` field indicating which Git revision was used. Condensed response example:

~~~json
{
  "name": "orders-service",
  "profiles": ["prod"],
  "label": "orders-prod-2026.10.28",
  "version": "4b7f2b6d7b0e9c1a2f3d4e5f60718293a4b5c6d7",
  "propertySources": [
    {
      "name": "https://git.example.com/platform/config-repo.git/orders-service-prod.yml",
      "source": {
        "config.release-id": "orders-prod-2026.10.28",
        "orders.http.read-timeout": "8s",
        "orders.retry.max-attempts": 3
      }
    }
  ]
}
~~~

This is an illustrative response; actual property source names and values depend on your repository. Verify:

- `name` matches the application.
- `profiles` matches the profile.
- `label` matches the rollback label.
- `version` matches the commit in the manifest.
- `propertySources` contains expected files and keys.
- Non-sensitive values match the known-good baseline.

Do not save the full Environment response if it contains secrets decrypted by Config Server. Extract safe metadata using `jq`:

~~~bash
curl --fail --silent --show-error \
  https://config.internal.example/orders-service/prod/orders-prod-2026.10.28 \
  | jq '{name, profiles, label, version, sources: [.propertySources[].name]}'
~~~

The `version` field is meaningful for the Git backend. For Vault, native, or other backends, inspect their own version identifiers; do not assume all repositories return identical Git metadata.

## 7. Verifying each Config Server replica

If multiple Config Servers sit behind a load balancer, a single request through the shared address does not prove all nodes are synchronized. Query each node directly:

~~~bash
curl --fail --silent --show-error \
  http://config-server-a.internal:8888/orders-service/prod/orders-prod-2026.10.28

curl --fail --silent --show-error \
  http://config-server-b.internal:8888/orders-service/prod/orders-prod-2026.10.28
~~~

Compare `version`, `label`, `profiles`, and the property source list. If node A has fetched the revert commit while node B still returns the old revision, remove node B from the load balancer or mark it unready until its fetch succeeds and parity is confirmed.

If a node still does not see the new commit, inspect Git URI, credentials, network, TLS, `basedir`, fetch logs, and `refresh-rate`. Never manually edit files inside the local clone to force a result. The local clone is working backend state; let the Git remote remain the authoritative source.

## 8. Triggering Config Clients to reload configuration

Once Config Server returns the rollback revision, clients must reload their `Environment`.

There are three common approaches:

| Method | Scope | When to use |
| --- | --- | --- |
| `POST /actuator/refresh` | A single Config Client instance | Testing or manually refreshing one instance |
| `POST /actuator/busrefresh` | Applications participating in Spring Cloud Bus, per version routing rules | Fleet-wide refresh or supported targeted destination |
| Rolling restart/rollout | Instances are redeployed | Beans or components that do not support safe runtime refresh |

Refresh a single instance:

~~~bash
curl --fail --silent --show-error -X POST \
  https://orders-1.internal/actuator/refresh
~~~

Broadcast refresh over the Bus from a Bus-connected application:

~~~bash
curl --fail --silent --show-error -X POST \
  https://orders-1.internal/actuator/busrefresh
~~~

Endpoints must be exposed, authenticated, and authorized before calling. Never leave them publicly accessible. If the system uses `/monitor` webhooks, the webhook may emit a refresh event after the revert commit; verify whether the event was already received before sending an extra bus refresh to avoid unnecessary duplicate refreshes.

Refresh updates `Environment` and refreshes beans that support rebinding or refresh scope. It is not an atomic transaction across all beans. If a property is captured at startup inside a non-refreshable singleton, or a component requires a restart to take effect, roll out the instance again.

## 9. Verifying effective values inside Config Client

Config Server returning the right revision does not mean the client has applied it. On each client instance, inspect `Environment` via Actuator:

~~~bash
curl --fail --silent --show-error \
  https://orders-1.internal/actuator/env/orders.http.read-timeout
~~~

The `/actuator/env/{property}` endpoint can reveal the value and the property source providing the key, depending on Spring Boot version and sanitization configuration. Check:

- Current effective value.
- Winning property source.
- Origin or declaration source if available.
- Whether an environment variable, system property, or command-line argument overrides it.

If the value differs from Config Server, inspect the property source list and higher-precedence sources. For example, `ORDERS_HTTP_READTIMEOUT` can override the remote value depending on configured override policy. Do not conclude a client has rolled back merely because Config Server returns the right response.

Actuator `env` can expose key names, internal paths, or sensitive data. Expose it only on an administrative network, enforce authentication/authorization, and keep sanitization enabled. Never disable sanitization to view passwords; verify secret presence or connectivity through a safe operational check.

## 10. Verifying beans bound the rollback values

If the application uses `@ConfigurationProperties`, verify that beans received the expected values. Actuator `configprops` can display binding details:

~~~bash
curl --fail --silent --show-error \
  https://orders-1.internal/actuator/configprops
~~~

Bean example:

~~~java
@ConfigurationProperties(prefix = "orders.http")
public record OrdersHttpProperties(
        Duration connectTimeout,
        Duration readTimeout) {
}
~~~

For `@RefreshScope` beans, the old target is invalidated when refresh scope clears; a new target is created the next time the proxy is invoked. For standard singleton beans, do not assume fields captured from `Environment` update automatically.

You can check a non-sensitive property via a secured internal endpoint or a metric tagged with the release ID. Avoid creating endpoints that dump entire configuration beans or secrets. The goal is confirming effective values, not copying secrets out.

## 11. Verifying actual application behavior

Values in `Environment` and bean binding are two important pieces of evidence, but for operationally impactful changes, verify runtime behavior as well.

Examples:

| Rolled-back config type | Behavioral check |
| --- | --- |
| HTTP timeout | Call a test dependency and verify timeout/latency stays within safe bounds |
| Retry count | Observe attempt count in a controlled failure scenario |
| Feature flag | Invoke the corresponding flow and confirm the legacy path works |
| Connection pool | Inspect pool metrics and open new connections |
| Database credentials | Confirm new connections succeed without logging sensitive usernames/passwords |
| Log level | Read `/actuator/loggers/{logger-name}` and confirm effective level |
| Rate limit | Send test requests with a test client and verify thresholds/HTTP 429 |

Do not generate heavy load or intentionally induce outages in production to test. Use canaries, synthetic checks, or bounded test traffic. For secrets, verify success via authentication operations without logging values.

## 12. Checking every Config Client instance

In multi-replica systems, verify each individual instance rather than calling only through a load balancer. One instance might have missed the Bus event, been offline during refresh, or still hold old beans.

You can include a safe release ID in configuration:

~~~yaml
config:
  release-id: orders-prod-2026.10.28
~~~

Each instance can expose its release ID through a metric or secured diagnostic endpoint. Compare results against the target revision:

| Instance | Config release ID | Environment | Runtime behavior | Status |
| --- | --- | --- | --- | --- |
| orders-1 | orders-prod-2026.10.28 | Correct | Correct | Verified |
| orders-2 | orders-prod-2026.10.28 | Correct | Correct | Verified |
| orders-3 | orders-prod-2026.11.03 | Old | Unverified | Needs action |

If an instance is unresponsive or cannot be verified, do not count it as rolled back. Remove the instance from the load balancer, restart/refresh per procedure, and re-verify before returning it to service.

## 13. Troubleshooting when Config Server is right but clients are still wrong

If the Config Server endpoint returns the right revision yet a client still uses the new value, check in order:

1. Is the client actually connecting to the right Config Server cluster?
2. Is the client requesting the right application, profile, and label?
3. Did the client receive the refresh event or receive a refresh call?
4. Does the client's `Environment` contain the updated remote property source?
5. Is an environment variable, JVM property, command-line argument, or local file overriding it?
6. Does the bean support rebinding/refresh?
7. Do stateful components such as `DataSource`, HTTP clients, caches, or executors need recreation?
8. Is the client receiving requests from another instance that has not rolled back yet?

If a bean cannot refresh safely, use a rolling restart so new processes initialize cleanly from the rollback revision. Before restarting, confirm the Config Server cluster already serves the right revision so new instances do not reload the faulty configuration.

## 14. Rolling back with Vault, native, and composite repositories

`git revert` restores only configuration stored in Git. If `Environment` is composed from multiple backends, restore each source.

| Backend | Rollback method |
| --- | --- |
| Git | Revert commit, use immutable tag, or pin old commit SHA |
| Native classpath | Redeploy image/JAR containing the prior configuration |
| Native filesystem | Switch mount to prior version snapshot/directory |
| Vault KV v2 | Select/rewrite the approved secret version per procedure |
| Composite Git + Vault | Restore both the Git revision and Vault secret version |

A Git label does not pin a Vault KV version. A Config Server can return an old Git revision while still reading a new secret from Vault. The release manifest must record each backend's version so the entire `Environment` can be rolled back accurately.

For dynamic Vault secrets with leases, do not try to restore an expired lease by checking out an old Git commit. Issue or renew credentials according to Vault's lifecycle, then update beans/clients using the secret. Configuration rollback and credential rollback are coordinated yet independent procedures.

## 15. Post-rollback monitoring

After instances receive the old configuration, monitor long enough to catch delayed errors:

- HTTP error rates and exceptions.
- Latency, timeouts, and retry rates.
- Database connections, pool utilization, and authentication errors.
- Rate-limited request rates.
- Log volume after restoring log levels.
- Revision/release ID across every Config Server and Config Client.
- Count of instances that have not confirmed refresh or are offline.

Keep both the offending commit and the revert commit in history for analysis. Record incident start time, rollback time, when each instance switched revisions, and user impact. Never delete logs or audit trails just to tidy up incident history.

Once stable, open a separate change to fix the root cause and re-release through the review process. Do not rush to re-apply the faulty configuration merely because rollback succeeded.

## 16. Standard rollback workflow

A concise playbook for use during an incident:

1. Identify the offending application, profile, label, key, and revision.
2. Pause new configuration changes within the affected scope.
3. Select the previous known-good revision from the release manifest.
4. Revert the commit or update deployment to the previous immutable label.
5. Confirm the Git remote and every Config Server node return the right revision.
6. Ensure all Config Server replicas achieve parity before serving clients.
7. Refresh one canary instance or redeploy the canary.
8. Verify `Environment`, bean binding, and actual runtime behavior on the canary.
9. Refresh via Bus or rolling-restart the remainder.
10. Check every Config Client instance and drain drifted instances from the load balancer.
11. Monitor metrics/logs and confirm system stability.
12. Record outcome, revision, and rollback completion timestamp.

If the canary check fails, halt rollout expansion and re-evaluate the revision or rollback scope. Never treat an HTTP 200 from `/actuator/refresh` or `/actuator/busrefresh` as final proof.

## 17. Operational principles

- Record the full commit SHA, label, and release ID for every release.
- Use Git revert or immutable tags to restore; avoid force-pushing shared branches.
- Confirm Config Server returns the right revision before refreshing clients.
- Inspect every Config Server replica individually, not only via load balancer.
- Refresh or restart Config Clients based on beans' actual update capabilities.
- Verify `Environment`, property sources, and bound values.
- Verify runtime behavior for timeouts, retries, feature flags, pools, and secrets.
- Track each client instance until all reach the target revision.
- With composite backends, roll back each source's version.
- Never leave Actuator endpoints or responses containing secrets exposed during diagnostics.
- Close an incident only after verifying actual values and stable behavior across the required instance scope.

Configuration rollback is complete when the source returns to the chosen revision, Config Server serves the right content, Config Clients receive those values, and runtime components genuinely operate under the intended configuration. Recording revisions, checking individual nodes, and verifying behavior keep teams from confusing "reverted Git" with "the whole system has recovered."
