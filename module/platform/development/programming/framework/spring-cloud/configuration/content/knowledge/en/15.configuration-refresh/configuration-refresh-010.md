# Distinguishing Temporary Updates via Actuator env from Persistent Source Changes

Spring Boot Actuator provides the `env` endpoint allowing operators to inspect an application's property sources. In Spring Cloud Context, this endpoint can also accept POST requests to add a value to the running Environment. This update method is useful when you need to quickly test a value or handle an emergency on a single instance.

However, updating via `/actuator/env` only modifies the Environment inside the running process. It does not edit files in Git, does not update the Config Server, and does not automatically distribute the change to other replicas. To make a configuration change reviewable, reproducible, and durable over the long term, you must update the authoritative source such as the Git repository or corresponding configuration backend.

## 1. Two Types of Changes with Different Lifecycles

Distinguish two ways of changing a property `checkout.timeout`:

| Change method | Where recorded | Scope | Lifecycle |
|---|---|---|---|
| POST `/actuator/env` | Environment of a single running process | The instance receiving the request | Temporary; not saved to Git or Config Server and lost when the process restarts |
| Edit Git then distribute via Config Server | Versioned configuration repository with history | Clients requesting the matching application/profile/label | Persistent per source version; has review, audit, and rollback |

Actuator `env` suits controlled experiments or emergency actions on a single instance. Git/Config Server suits formal changes that must stay synchronized across instances and environments.

Do not treat a successful POST as completing a system-wide configuration change. If the value must survive the next restart or apply to the entire service, update the authoritative source and deploy according to process.

## 2. What Does POST `/actuator/env` Do?

In Spring Cloud Context, a POST operation on the Environment endpoint can place a property override into the running application's Environment. The endpoint accepts the property name and new value, then publishes an `EnvironmentChangeEvent` so supported components can react.

For example, to change timeout from `2s` to `5s` on an instance:

```bash
curl --fail --silent --show-error \
  --request POST \
  --header 'Content-Type: application/json' \
  --data '{"name":"checkout.timeout","value":"5s"}' \
  http://localhost:8080/actuator/env
```

This example illustrates a local call in a controlled environment. In real deployments, the endpoint requires authentication, authorization, and network restrictions. Do not send this request from a personal machine to a production instance without an approved operational procedure.

The endpoint path may vary if the application customizes `management.endpoints.web.base-path` or the endpoint path. Verify the actual path against the application's Actuator configuration.

### Enabling the POST Operation

For Spring Boot/Spring Cloud versions supporting this write operation, explicitly enable POST on the `env` endpoint and expose the endpoint over the web:

```yaml
management:
  endpoint:
    env:
      post:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health,info,env
```

Expose the `env` endpoint only when genuinely needed. Syntax and write capability depend on the Spring Boot, Spring Cloud Context, and Actuator configuration in use; consult the documentation for your exact release train before deploying. Exposing the endpoint does not grant access control automatically: Spring Security or an equivalent protection layer is still required.

## 3. What Happens After the POST?

Conceptually, the lifecycle of a temporary update is as follows:

```mermaid
flowchart TD
    A[Operator sends POST /actuator/env] --> B[EnvironmentManager sets property override]
    B --> C[EnvironmentChangeEvent]
    C --> D[Supported ConfigurationProperties may rebind]
    C --> E[Logging system may update log levels]
    F[Process Environment] --> G[Application continues running]
```

The value is placed into the running Environment and becomes visible to components looking up the property. `@ConfigurationProperties` beans supported by Spring Cloud Context can be rebound upon receiving the event. Certain built-in components, such as the logging system, may also react to corresponding changes.

However, not every property injection approach updates automatically:

- A regular singleton that injected `@Value` into a field at initialization usually keeps its old value.
- `@ConfigurationProperties` beans update only when registered and supported for rebinding in the version in use.
- `@RefreshScope` beans have a mechanism to refresh targets via refresh scope; do not assume POST `/env` is equivalent to the entire `/refresh` operation.
- Components holding connections, pools, or internal state may require separate recreation or a restart.

Therefore, after a POST, verify both the value in the Environment and the behavior of the bean actually consuming it. HTTP 200 only indicates the endpoint processed the request; it does not prove every component in the application changed its behavior.

## 4. Property Overrides and Precedence Order

The POST operation creates a process-managed override value. In Spring Cloud Context versions implementing this mechanism, the override is added to the Environment with high precedence so it can override properties of the same name from regular configuration sources.

For example, suppose an application has these values:

| Source | `checkout.timeout` |
|---|---:|
| Git `application.yml` | `2s` |
| Git `order-service-production.yml` | `3s` |
| POST `/actuator/env` on instance A | `5s` |

On instance A, the runtime override value can win over values from Git. Instance B, which never received the POST, continues using the value provided by standard configuration sources.

Final precedence also depends on the version, other property sources, and the application's configuration setup. When confirmation is needed, inspect that specific instance's Environment using a secured endpoint or a safe diagnostic check. Do not assume all other sources are overridden in every configuration.

## 5. Temporary Updates Affect Only the Receiving Instance

Suppose `order-service` has three replicas:

```mermaid
flowchart TD
    O[Operator] -->|POST /actuator/env| A[order-service replica A]
    A -->|override checkout.timeout=5s| A1[Environment A]
    B[order-service replica B] --> B1[Environment B]
    C[order-service replica C] --> C1[Environment C]
```

After the request, replica A may use `5s`; B and C still use their current configurations. A load balancer may route business requests to any replica, causing inconsistent observed behavior.

To test across multiple replicas, call each instance's exact endpoint through a secure management channel and record the result for every node. Do not assume a request sent through a load balancer will broadcast to all replicas. Nor should you use bulk runtime POSTs as an official release workflow, since values are not stored centrally in an authoritative source.

## 6. Differences from Config Server and Git

With centralized configuration, persistent changes typically follow this flow:

1. The owning team edits configuration files in Git.
2. A pull request is reviewed and automated checks run.
3. The change is merged or tagged with a release tag/commit.
4. The Config Server reads configuration by application, profile, and label.
5. Config Clients refresh their Environments or receive refresh events via Spring Cloud Bus.
6. Beans are rebound or refresh scopes are refreshed if supported.

This flow produces change history, reviewability, promotion, and rollback. POST `/actuator/env` bypasses source governance steps; it only creates a runtime change on the targeted instance.

| Criterion | POST `/actuator/env` | Git + Config Server |
|---|---|---|
| Purpose | Quick runtime adjustment on an instance | Formal configuration distribution |
| Commit/history | No | Yes |
| Review/approval | Not built-in | Enforced via Git workflow |
| Scope | One process receiving the request | Clients using the same source/version per application/profile/label |
| Reproducible after restart | No | Yes, if preserving source version and redeploying |
| Rollback | POST the previous value again or restart per process | Revert commit or select a known-good label then refresh/restart |
| Best suited for | Short-term testing, diagnostics, emergency response | Changes requiring governance and long-term persistence |

## 7. POST `/env` Is Not POST `/refresh`

These two endpoints are often mentioned together, yet they serve different purposes:

| Endpoint | Primary effect |
|---|---|
| `POST /actuator/env` | Places a runtime override value into the current instance's Environment and publishes an environment change event |
| `POST /actuator/refresh` | Reloads configuration from supported sources, updates the Environment, and refreshes refresh-scoped beans per Spring Cloud Context's mechanism |

POST `/env` does not instruct the Config Server to re-read Git. Nor does it mean the client has reloaded all remote property sources. POST `/refresh` is the operation that refreshes supported configuration sources; however, refresh also does not turn a runtime override into a Git commit.

If you used `/env` to test `checkout.timeout=5s` and then called `/refresh`, the final outcome can depend on how the version in use retains and prioritizes override property sources. Do not assume the value will always be kept or always be removed. Inspect the Environment after refresh and test behavior in a test environment before relying on that workflow.

## 8. When Should Temporary Updates via Actuator env Be Used?

Suitable scenarios include:

- Testing a non-sensitive value on a test instance to validate a hypothesis.
- Temporarily adjusting a log level to gather short-term diagnostic data.
- Checking how a bean supporting rebinding reacts before editing formal configuration.
- Approved incident response workflows when a rapid runtime change is needed while preparing a permanent fix.

Do not use it for:

- Changes that must apply consistently across all replicas or multiple environments.
- Configuration that must survive restarts or requires traceability and approval.
- Changes to profiles, `spring.config.import`, Config Data structure, or application wiring.
- Credentials, passwords, tokens, or private keys.
- High-impact changes without a rollback and observability plan.

Specifically, never use `/actuator/env` to distribute secrets. The endpoint puts values into the Environment and exposes them through the process's configuration access paths. Secrets must be issued from Vault or a secret manager based on workload identity, with policies, auditing, and rotation.

## 9. How to Revert After a Temporary Update

Because POSTed values are not written to a persistent source, rollback relies on previously verified values or restoring the process to a clean state.

For example, if the original value was `2s` and you POSTed `5s`, you can POST the old value back:

```bash
curl --fail --silent --show-error \
  --request POST \
  --header 'Content-Type: application/json' \
  --data '{"name":"checkout.timeout","value":"2s"}' \
  http://localhost:8080/actuator/env
```

This is another runtime update, not a history deletion, since there is no Git history to rewrite. If you need to remove the override completely, handling depends on the capabilities of your version and exposed endpoints; in many operational workflows, restarting/redeploying the instance from standard configuration is how you return the process to a reproducible state. Do not assume a DELETE operation exists unless confirmed by the documentation for your version.

After rolling back, verify the Environment, beans, and business behavior. If the temporary change masked a formal configuration issue, fix the Git/Config Server source so subsequent startups do not reintroduce the incident.

## 10. Securing the Environment Endpoint

The `env` endpoint is sensitive in both directions: GET can reveal property source names and configuration details; POST can alter runtime behavior. Therefore:

- Expose the endpoint only when there is a specific operational need.
- Explicitly enable the POST write operation only as supported by your version.
- Enforce authentication and authorization; grant write permissions only to designated operational groups.
- Restrict the endpoint to a management network or through a controlled gateway/service mesh.
- Use HTTPS and verify certificates.
- Apply CSRF protection matching the application's authentication model; do not disable protection globally just to make POST work.
- Audit actor, timestamp, instance, modified key, reason, and ticket ID; avoid logging sensitive values.
- Restrict value visibility through GET `/env` and related Actuator endpoints.
- Never place tokens or passwords in URLs, shell history, or logs.

If an application does not need runtime overrides, keep the POST operation disabled and leave the `env` endpoint unexposed. That is the safer default for most production services.

## 11. Recommended Operational Workflow

If a runtime override must be used during an incident, follow a clear procedure:

1. Record the instance, key, verified current value, and reason for the change.
2. Confirm the key is non-sensitive and the bean can safely accept updates.
3. Approve the change per incident procedures; use a least-privilege identity.
4. Send the POST to the target instance over a management channel.
5. Verify the Environment and application behavior; monitor metrics and logs.
6. Set an expiration window for the override and assign an owner responsible for reverting it.
7. Create a formal Git change if the new value must persist.
8. Deploy the reviewed label, refresh/restart per plan, and verify all replicas.
9. Revert or restart the tested instance to eliminate any lingering runtime drift.
10. Close the incident with evidence of the change, results, and persistent source state.

Never allow a runtime override to become "shadow configuration" living on a single replica unknown to anyone. Such drift is very hard to diagnose when traffic is load-balanced across instances.

## 12. Common Issues

| Symptom | Common cause | Resolution |
|---|---|---|
| POST `/actuator/env` returns 404 | Endpoint absent, wrong base path, or not exposed | Check Actuator mapping and web exposure |
| POST returns 405 or unsupported operation | POST write operation not enabled or unsupported version | Check `management.endpoint.env.post.enabled` and version docs |
| POST returns 401/403 | Missing authentication or lacking write permission | Check security policy and operational identity |
| Environment has new value, yet bean stays old | Singleton `@Value` is not re-injected or bean does not support rebinding | Check bean type, `@ConfigurationProperties`, refresh scope, or restart |
| One replica has a different value from other replicas | POST was sent to only one process | Inspect each instance and update the persistent source if synchronization is needed |
| Temporary value disappears after restart | Runtime override was not saved to configuration source | Commit change to Git or the authoritative backend |
| Value changes after calling `/refresh` | Interaction between runtime override and reloaded property sources | Check actual precedence on your exact version rather than relying on unverified behavior |
| Cannot revert to default value | Old value not recorded or override deletion not supported | POST the verified old value or restart/redeploy from standard configuration |

## 13. Comparing Both Workflows by Example

**Temporary test on a single instance:**

```text
POST /actuator/env
{"name":"checkout.timeout","value":"5s"}
```

Then inspect the Environment and bean behavior on the exact instance that received the request. Other replicas must not be assumed to have changed.

**Persistent change for the entire service:**

```yaml
# order-service-production.yml in Git
checkout:
  timeout: 5s
```

Create a pull request, review, merge, and release a label. The Config Server serves that version; clients using the matching application/profile/label pick up the new configuration on startup or refresh. Use Spring Cloud Bus or a management workflow to notify multiple instances to refresh if the change can be hot-applied.

Both approaches can appear within the same incident workflow: a runtime override to test a hypothesis first, followed by committing the verified value to Git and eliminating temporary drift via a controlled refresh/restart.

## 14. Checklist Before Using POST `/actuator/env`

- [ ] Spring Boot/Spring Cloud version supports the Environment endpoint write operation.
- [ ] POST operation is intentionally enabled and the endpoint is exposed only within the necessary scope.
- [ ] Calling identity has appropriate write permissions; request travels over HTTPS/management channel.
- [ ] Key is not a password, token, private key, or sensitive data.
- [ ] Current value, target instance, reason, and override expiration have been recorded.
- [ ] Bean consuming the property has a compatible update mechanism.
- [ ] Actual behavior has been verified, not just the HTTP status.
- [ ] A way to restore the old value or restart/redeploy the instance is ready.
- [ ] If the change must persist, a change has been created in Git/persistent source.
- [ ] Replicas have been checked to prevent prolonged runtime drift.

## 15. Learning Objectives

After this lesson, learners should be able to:

- Explain how POST `/actuator/env` modifies the runtime Environment of the receiving process.
- Distinguish runtime overrides from Git/Config Server changes that have history and reproducibility.
- Describe `EnvironmentChangeEvent` and which components can react to the event.
- Explain why a POST on one replica does not automatically update other replicas.
- Distinguish `/actuator/env` from `/actuator/refresh`.
- Identify rebindable beans versus cases where singleton `@Value` keeps its old value.
- Secure configuration write endpoints and avoid using them to distribute secrets.
- Plan a rollback and promote a temporary change into a persistent change.

**Self-check:** An operator POSTs `checkout.timeout=5s` to replica A of `order-service`, then restarts replica A and sees timeout revert to `2s`; replica B never changed. Explain why this behavior is expected for a runtime override, how to verify the bean picked up the temporary value, and the steps needed to make `5s` the official configuration for the entire service.
