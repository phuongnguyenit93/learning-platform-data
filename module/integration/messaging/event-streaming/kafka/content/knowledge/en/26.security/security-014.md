# Permission Audits, Admin Activity Logging, and Leak Response

In the **KAFKA** module, learners build an event streaming system with Apache Kafka, understand topics, partitions, offsets, producers, consumer groups, replication, and KRaft; implement Java/Spring Kafka event flows, handle retries, ordering, and transactions; integrate Kafka Connect/Streams; and monitor, optimize, and recover clusters. This lesson focuses on the access permission lifecycle: inspecting active ACLs, reviewing excessive privileges, logging administrative changes, and responding when passwords, tokens, certificates, or credentials are exposed.

A Kafka cluster may already have TLS and SASL enabled yet remain insecure if service accounts are shared, ACLs are overly broad, administrative actions go unaudited, or leaked credentials are never revoked. Operational security must answer three questions: who currently has what permissions, who changed what, and what must happen when an identity is compromised.

## 1. Learning Objectives

After this lesson, you can:

- Explain the relationship between authentication, authorization, and auditing.
- Read ACL structures consisting of principal, resource, operation, permission type, host, and pattern type.
- Inspect ACLs using the `kafka-acls` CLI and Kafka `AdminClient`.
- Evaluate effective permissions across `LITERAL`, `PREFIXED`, and wildcard resource patterns.
- Identify overly broad permissions, ownerless principals, and uncontrolled super users.
- Build a matrix of service accounts, topics, consumer groups, and required permissions.
- Test both permitted and denied access using real workload credentials.
- Audit changes to ACLs, topics, configs, connectors, and schemas.
- Distinguish broker security logs from complete data-activity audit trails.
- Manage the lifecycle of passwords, tokens, certificates, and secrets.
- Respond to leaked credentials for producers, consumers, admins, or Connect workers.
- Preserve evidence, scope impact, revoke permissions, and verify recovery.
- Design periodic access reviews and controlled break-glass procedures.

## 2. Authentication, Authorization, and Auditing

These three mechanisms answer three different questions:

| Mechanism | Question | Example |
|---|---|---|
| Authentication | Who is connecting? | User `orders-api` authenticates via SCRAM or client certificate |
| Authorization | What may that identity do? | `orders-api` is permitted `Write` on topic `orders` |
| Audit | Who did what, when, and with what outcome? | Admin A added `Write` ACL for principal `orders-api` at 09:15 |

Successful authentication does not mean a client may read or write every topic. Accurate ACLs do not aid investigations unless you record who granted them. Good auditing does not replace authorization: detecting an unauthorized action after it occurred may already be too late.

~~~mermaid
flowchart TD
    A[Client request] --> B[Authenticate identity]
    B --> C{Identity valid?}
    C -->|No| D[Reject and record auth failure]
    C -->|Yes| E[Resolve Kafka principal]
    E --> F[Authorize resource and operation]
    F --> G{Allowed?}
    G -->|No| H[Reject and record denial]
    G -->|Yes| I[Execute request]
    I --> J[Record audit event where required]
    D --> K[Central security monitoring]
    H --> K
    J --> K
~~~

Audit events should indicate where the request originated, which principal was used, which resource was targeted, and the result. For administrative operations, store before/after snapshots or hashes with secrets redacted.

## 3. Reading Kafka ACL Structures

An ACL (Access Control List) describes which principal may perform an operation on a resource from which host and under which permission type.

An ACL consists of:

| Component | Meaning | Examples |
|---|---|---|
| Principal | Authenticated Kafka identity | `User:orders-api` |
| Host | Source address applied | `*` or IP address |
| Operation | Controlled action | `Read`, `Write`, `Describe`, `Create`, `Delete` |
| Permission type | Allow or Deny | `ALLOW` |
| Resource type | Resource category | `TOPIC`, `GROUP`, `CLUSTER`, `TRANSACTIONAL_ID` |
| Resource name | Resource name | `orders` |
| Pattern type | How resource names match | `LITERAL`, `PREFIXED` |

The principal string depends on the authentication mechanism and principal mapping. With SASL/SCRAM, principals typically take the form `User:username`; with mTLS, principals can be derived from certificate identities per broker config.

### 3.1. Common Operations

| Operation | Used for |
|---|---|
| `Read` | Reading topics or using consumer groups depending on resource |
| `Write` | Writing records to topics or transactional ID operations depending on resource |
| `Create` | Creating resources within permitted scope |
| `Delete` | Deleting resources |
| `Alter` | Modifying resources or ACLs depending on resource type |
| `Describe` | Viewing resource metadata |
| `DescribeConfigs` | Reading configurations |
| `AlterConfigs` | Modifying configurations |
| `ClusterAction` | Certain internal operations between brokers |
| `IdempotentWrite` | Permission related to idempotent producers where required |

Valid operations depend on resource type and Kafka version. Do not assume a permission on `TOPIC` automatically grants the same operation on `GROUP` or `CLUSTER`.

### 3.2. Resource Patterns

Kafka supports these primary pattern types:

- **`LITERAL`:** matches the exact resource name.
- **`PREFIXED`:** matches resources whose names begin with the prefix.
- **`MATCH`:** typically used in filters/queries to locate matching patterns; not a standard ACL creation pattern type across operations.

Examples:

~~~text
LITERAL topic orders
  -> applies only to topic orders

PREFIXED topic orders-
  -> applies to topics orders-created, orders-paid, orders-dlq...
~~~

`PREFIXED` is convenient for services owning a group of topics, though it extends permissions to future topics created with that prefix. Use prefixes only when naming conventions and ownership are clear.

### 3.3. Allow, Deny, and Default Permissions

When an ACL matches a request:

- An `ALLOW` ACL permits the operation.
- A `DENY` ACL rejects the operation.
- A matching `DENY` rule takes precedence over any matching `ALLOW` rule.
- If no ACL matches, the outcome depends on `allow.everyone.if.no.acl.found`.
- Super users configured in `super.users` bypass ordinary ACL checks.

In production, typically set `allow.everyone.if.no.acl.found=false` to deny by default when no ACL matches. Verify actual authorizer configuration rather than assuming all clusters share the same default.

An `ALLOW` ACL on a topic does not mean the principal can read every topic. However, `PREFIXED` ACLs, wildcard principals/hosts, or super users can create a broader scope than a single ACL line suggests. Always evaluate effective permissions rather than merely counting ACL entries.

## 4. Building a Per-Service Permission Matrix

Before reviewing ACLs, compile a list of principals and owners. A principal with no owner or no remaining active workload is a candidate for investigation.

Example matrix:

| Principal | Resource | Required permissions | Owner | Notes |
|---|---|---|---|---|
| `User:orders-producer` | `TOPIC orders` | `Write`, `Describe` if needed | Orders API team | Emits order events only |
| `User:orders-consumer` | `TOPIC orders` | `Read`, `Describe` | Order worker team | Reads order events |
| `User:orders-consumer` | `GROUP orders-service` | `Read` | Order worker team | Joins group and commits offsets |
| `User:payments-streams` | `TOPIC payments` | `Read` | Payments team | Topology input |
| `User:payments-streams` | `TOPIC` prefix `payments-enriched-` (`PREFIXED`) | `Write` | Payments team | Output/repartition per policy |
| `User:connect-worker` | Internal Connect topics | Worker-required permissions | Data integration team | Not shared with business apps |
| `User:kafka-admin-automation` | `CLUSTER` and admin resources | Approved admin permissions only | Platform team | Dedicated credentials |

This is a directional example. Kafka Streams and Kafka Connect may need extra permissions for consumer groups, transactional IDs, internal topics, or auto-created topics. Inspect real topologies/configs and test with the exact principal before revoking ACLs.

### 4.1. Separating Identities by Workload

Never share one user across producers, consumers, Connect, and admins. When an identity leaks, its permission scope dictates the incident's blast radius.

Each service account should have:

- A name tied to the service and environment.
- An accountable owner.
- Documented purpose.
- Permitted resources.
- Credentials and rotation mechanism.
- Creation date, review date, and expiration date if applicable.
- A revocation procedure when the service is decommissioned.

Never reuse production credentials in local development, CI tests, or staging.

## 5. Inspecting ACLs with the `kafka-acls` CLI

Use `kafka-acls.sh` to list ACLs. The command must connect using a principal permitted `Describe` ACLs on the cluster.

List all ACLs:

~~~bash
kafka-acls.sh --bootstrap-server broker-1.internal:9093 --command-config admin-client.properties --list
~~~

Filter ACLs related to topic `orders`:

~~~bash
kafka-acls.sh --bootstrap-server broker-1.internal:9093 --command-config admin-client.properties --list --topic orders
~~~

Filter by consumer group:

~~~bash
kafka-acls.sh --bootstrap-server broker-1.internal:9093 --command-config admin-client.properties --list --group orders-service
~~~

`admin-client.properties` must use TLS/SASL and protected admin credentials. Never place real passwords directly on the command line or in shell history.

### 5.1. Reading ACL Output

Illustrative output example:

~~~text
Current ACLs for resource ResourcePattern(resourceType=TOPIC, name=orders, patternType=LITERAL):
  (principal=User:orders-producer, host=*, operation=WRITE, permissionType=ALLOW)
  (principal=User:orders-producer, host=*, operation=DESCRIBE, permissionType=ALLOW)
  (principal=User:orders-consumer, host=*, operation=READ, permissionType=ALLOW)
~~~

Check:

- Does the principal belong to the right workload?
- Is `host` `*` or restricted?
- Do operations match the workload's role?
- Is the resource pattern `LITERAL` or `PREFIXED`?
- Do any `DENY` ACLs apply?
- Are there super users or wildcard principals?
- Does the ACL have an owner and change ticket?

Never conclude effective permissions from a single ACL line. A principal may inherit permissions via multiple patterns or `super.users` privileges.

### 5.2. Checking Credential Metadata

With SCRAM, you can describe user configurations via `kafka-configs.sh`:

~~~bash
kafka-configs.sh --bootstrap-server broker-1.internal:9093 --command-config admin-client.properties --describe --entity-type users --entity-name orders-producer
~~~

This command does not display the original password. It confirms which credential mechanisms are configured; verifying whether a credential still works must be done with a controlled test client.

Never send real passwords in shared commands, screenshots, or logs. If a credential has been exposed, never use `--describe` to conclude it is still safe.

## 6. Inspecting ACLs with Kafka `AdminClient`

Kafka `AdminClient` provides APIs to list and modify ACLs. Internal tooling can use these APIs to generate access review reports or compare live ACLs against desired policy.

Example listing ACLs:

~~~java
import org.apache.kafka.clients.admin.AclBinding;
import org.apache.kafka.clients.admin.AclBindingFilter;
import org.apache.kafka.clients.admin.AdminClient;

import java.util.Collection;
import java.util.Properties;

public class AclInventory {

    public static void main(String[] args) throws Exception {
        Properties properties = new Properties();
        properties.put(
            "bootstrap.servers",
            "broker-1.internal:9093"
        );
        // Add security.protocol, SASL/TLS, and secrets
        // from secure runtime configuration.

        try (AdminClient admin = AdminClient.create(properties)) {
            Collection<AclBinding> bindings =
                admin.describeAcls(AclBindingFilter.ANY)
                    .values()
                    .get();

            for (AclBinding binding : bindings) {
                System.out.printf(
                    "resource=%s principal=%s host=%s operation=%s permission=%s%n",
                    binding.pattern(),
                    binding.entry().principal(),
                    binding.entry().host(),
                    binding.entry().operation(),
                    binding.entry().permissionType()
                );
            }
        }
    }
}
~~~

`describeAcls` requires `Describe` on `CLUSTER`. Returned ACLs depend on the authorizer and request scope. If the API is denied, check the admin principal and cluster-level ACLs.

### 6.1. Creating an ACL with `AdminClient`

Example granting `Write` to principal `orders-producer` on literal topic `orders`:

~~~java
import org.apache.kafka.clients.admin.AclBinding;
import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.common.acl.AccessControlEntry;
import org.apache.kafka.common.acl.AclOperation;
import org.apache.kafka.common.acl.AclPermissionType;
import org.apache.kafka.common.resource.PatternType;
import org.apache.kafka.common.resource.ResourcePattern;
import org.apache.kafka.common.resource.ResourceType;

import java.util.List;

ResourcePattern resource = new ResourcePattern(
    ResourceType.TOPIC,
    "orders",
    PatternType.LITERAL
);

AccessControlEntry entry = new AccessControlEntry(
    "User:orders-producer",
    "*",
    AclOperation.WRITE,
    AclPermissionType.ALLOW
);

AclBinding binding = new AclBinding(resource, entry);

// admin is an AdminClient initialized with appropriate security configuration.
admin.createAcls(List.of(binding)).all().get();
~~~

Creating ACLs requires `Alter` on `CLUSTER`. Real applications must handle existing ACLs, authorization errors, and timeouts; after a timeout, re-read ACLs before retrying to see if the earlier request applied.

### 6.2. Revoking an ACL

Use the CLI to remove a specific ACL:

~~~bash
kafka-acls.sh --bootstrap-server broker-1.internal:9093 --command-config admin-client.properties --remove --allow-principal User:orders-producer --operation Write --topic orders
~~~

Before removing, verify the exact principal, resource pattern, operation, and host. If a principal has multiple ACLs, removing one ACL does not revoke all permissions. Afterward, list ACLs again and test both allowed and denied access.

## 7. Evaluating Effective Permissions and Detecting Over-Privilege

Access reviews do not just look for broken ACLs. They must identify what permissions a principal can actually exercise.

Signals to examine:

- Principal holds ACLs on all topics or overly broad prefixes.
- Host is `*` when the workload runs only from one network zone.
- Overlapping `DENY` and `ALLOW` ACLs causing confusion.
- Principal granted `Create` or `Delete` despite not being an admin workload.
- Consumer holds `Read` on many unrelated topics.
- Producer holds unnecessary `Read` or `Alter` permissions.
- Service account granted `All` on `CLUSTER`.
- Principal listed in `super.users` despite being a business service.
- ACLs lacking an owner, purpose, or review date.
- User credentials still present after a service was decommissioned.
- Prefixed ACLs granting access to unintended newly created topics.
- Connectors or Streams applications sharing identities.

### 7.1. Reviewing Under Least Privilege

For each principal:

1. Identify the owner and active workload.
2. List accessible topics, groups, transactional IDs, and cluster resources.
3. Compare operations against actual responsibilities.
4. Check literal/prefixed patterns and host restrictions.
5. Check administrative and super user privileges.
6. Confirm active credentials and last-used timestamps if telemetry exists.
7. Document recommendations to keep, narrow, transfer ownership, or revoke.
8. Test the new policy on staging or a test principal.
9. Apply changes with auditing and a rollback plan.
10. Retest legitimate workloads after changes.

Do not delete an ACL solely because a principal name looks unfamiliar. First verify owner, dependencies, connectors, and `application.id`; revoking needed permissions can break production pipelines.

### 7.2. Periodic Access Reviews

Organizations may run reviews monthly, quarterly, or by data sensitivity. Run additional reviews after events such as:

- Personnel or operations team changes.
- Service decommissioning.
- New connector/plugin installations.
- Topic or data classification changes.
- Credential compromise.
- Listener, authorizer, or identity provider changes.
- Penetration test or audit findings identifying excessive permissions.

Review records should save the reviewer, approver, retained ACLs, revoked ACLs, and exception expiration dates.

## 8. Logging Administrative Activity

An audit trail provides traceable evidence of administrative actions and permission changes. A single log line reporting `authorization denied` is not a complete audit trail.

Kafka has broker/controller logs and authentication/authorization logs. However, do not assume Kafka automatically provides complete audit records for every individual record read, every external application change, or every operation on Connect REST/Schema Registry. Log coverage and detail depend on version, logger config, authorizer, and integrated services.

### 8.1. Activities to Audit

| Category | Activities to record |
|---|---|
| Identity | Create, disable, rotate, or delete principals/credentials |
| ACL | Add, remove, alter, and list ACLs when used for reviews |
| Topic | Create, delete, alter config, increase partitions |
| Consumer group | Admin offset modifications or resets |
| Transaction | Changes to transactional ID permissions or related configs |
| KRaft/cluster | Changes to security configs, listeners, and super users |
| Kafka Connect | Create, update, pause, resume, restart, delete connectors |
| Schema Registry | Register, update compatibility, delete schemas |
| Secret provider | Read, rotate, or revoke secrets/certificates |
| Admin access | Logins, UI access, break-glass usage, and approvals |

### 8.2. Audit Event Fields

An administrative audit event should include:

| Field | Purpose |
|---|---|
| `event_time` | UTC timestamp |
| `actor` | Initiating person or automation |
| `principal` | Kafka principal or REST API identity |
| `source_ip` / `source_host` | Request origin |
| `action` | `CREATE_ACL`, `DELETE_TOPIC`, `UPDATE_CONNECTOR`... |
| `resource_type` | `TOPIC`, `GROUP`, `CLUSTER`, `CONNECTOR`... |
| `resource_name` | Affected resource name |
| `before` / `after` | Redacted snapshot or diff |
| `result` | `SUCCESS`, `DENIED`, `FAILED` |
| `reason` | Justification or change ticket |
| `request_id` | Correlation ID linking logs |
| `approver` | Approver if the operation required approval |

Never write passwords, SASL JAAS configs, bearer tokens, private keys, or sensitive payloads into audit logs. For configurations containing secrets, log only the secret reference name, version, or a suitable hash.

### 8.3. Auditing Admin Operations Through Automation

A reliable way to log ACL/topic changes is routing operations through a controlled automation layer:

1. Authenticate the requester.
2. Verify permissions and change ticket.
3. Read current state.
4. Compute diff against desired state.
5. Record an audit event prior to applying changes.
6. Invoke `AdminClient` or a CLI wrapper.
7. Re-read post-change state.
8. Record outcome, diff, and request ID.
9. Ship logs to a centralized system.

If administrators run commands directly on broker hosts, use shell auditing or session recording so actions remain logged. Never rely on manual recollections after an incident.

### 8.4. Auditing Data Reads and Writes

Kafka authorization generally controls access at the resource and operation level rather than emitting business-event audit logs for every record read by a consumer or written by a producer.

When business-level proof of data access is required:

- Log audits at application/service boundaries.
- Record principal, topic, business request ID, and access purpose.
- Avoid logging full payloads unless necessary.
- Use trace/correlation IDs to link service logs with Kafka client logs.
- Combine broker metrics, network telemetry, and consumer/producer logs.
- Apply dedicated retention and access controls to audit data.

A consumer holding a `Read` ACL does not prove it read every record; conversely, the absence of a log entry does not prove data was never accessed if auditing was incomplete.

## 9. Protecting Audit Logs and Evidence

Audits are useful only when logs cannot be easily altered or deleted by the subjects under investigation.

Principles:

- Ship logs to a centralized system independent of the protected Kafka cluster.
- Restrict who can read, delete, or change log retention.
- Use immutable storage or retention locks when compliance requires it.
- Synchronize clocks across brokers, controllers, workers, and audit systems.
- Alert on log pipeline disruptions or dropped events.
- Separate Kafka administration privileges from audit deletion privileges.
- Encrypt logs and backups; avoid storing secrets inside logs.
- Verify logs remain queryable across the retention period.
- Store request IDs and change tickets to correlate across systems.

If the audit pipeline stops, raise a separate alert. Never treat the absence of alerts as proof of benign activity while log ingestion is dropping data.

## 10. Managing Credential Lifecycles

Credentials can include SCRAM passwords, OAuth tokens, client certificates, private keys, cloud IAM roles, REST API credentials, or connector secrets.

| Credential type | Where verified | Action when compromised |
|---|---|---|
| SCRAM password | Kafka broker | Change credential or disable user/mechanism, update clients |
| OAuth access token | Identity provider / `SASL/OAUTHBEARER` | Revoke token/session or client, issue new token |
| mTLS certificate | PKI/TLS listener | Revoke via CRL/OCSP if configured or change trust/identity policy |
| Cloud IAM credential | Cloud IAM | Disable key/role session, rotate and review cloud audit |
| Connect REST credential | REST proxy/extension/identity provider | Disable identity, block endpoint, and replace credential |
| Connector secret | Secret provider and external systems | Rotate source/target secrets, update connector, and check egress |
| Admin credential | Kafka admin identity | Use another break-glass identity to revoke privileges and rotate |

### 10.1. Never Just Change the Password in Source Code

If a secret ever appeared in Git, images, CI logs, terminal history, or tickets, treat it as compromised. Removing the secret line from the current branch does not invalidate the old credential. Rotate/revoke first, then clean repository history and copies per organizational policy.

### 10.2. Planned Rotation

A typical rotation workflow:

1. Create a new credential/certificate.
2. Update the secret provider or identity provider.
3. Migrate clients to the new credential.
4. Verify authentication and authorization with real workloads.
5. Monitor connection errors, retries, and throughput.
6. Revoke the old credential once migration is verified.
7. Record an audit entry and update inventory.

For CA certificates, an overlap period trusting both old and new CAs may be needed. For short-lived tokens, verify refresh and caching behavior. Never revoke old admin credentials before confirming a recovery path if doing so could lock out all admin access.

## 11. Responding to Information Leaks

Credential leak response requires both rapid containment and evidence preservation. Exact ordering depends on whether an active attack is ongoing; if data exfiltration is actively occurring, prioritize cutting off the access path immediately after capturing minimal essential evidence.

~~~mermaid
flowchart TD
    A[Detect exposed secret or credential] --> B[Identify identity type and scope]
    B --> C[Collect required logs and snapshots]
    C --> D[Contain: disable, revoke, rotate, or block network]
    D --> E[Inspect ACLs, topics, groups, connectors, and audits]
    E --> F{Signs of unauthorized access?}
    F -->|Yes| G[Assess data and downstream impact]
    F -->|None seen yet| H[Verify old credential is invalidated]
    G --> I[Restore policies and handle affected data]
    H --> J[Issue new credentials and test]
    I --> J
    J --> K[Monitor, notify, and close incident]
~~~

### 11.1. Initial Steps

1. Open an incident and assign an incident coordinator.
2. Record detection timestamp, alert source, and reporter.
3. Identify secret type, owner, environment, and likely exposure window.
4. Identify affected principal, hosts, listeners, topics, groups, and services.
5. Preserve logs, ACL snapshots, connector configs, and request metadata.
6. If unauthorized access is ongoing, disable/revoke the identity or block the network path.
7. Rotate credentials and narrow ACLs as required.
8. Verify the old credential is no longer accepted.
9. Investigate actions and data touched during the exposure window.
10. Document decisions, evidence, and approvers.

Never paste real secrets into incident tickets or chat rooms. Use secret references, fingerprints, or secret manager IDs.

## 12. Playbook: Leaked Producer Credential

A compromised producer credential can allow event spoofing, topic flooding, or injecting invalid data.

### 12.1. Scoping

- Identify the principal and all associated `Write`/`Create`/`Alter` ACLs.
- List literal/prefixed topics the principal can write to.
- Check host restrictions and whether the service account was shared.
- Identify transactional IDs if the producer uses transactions.
- Determine when exposure began and the credential's last known use.

### 12.2. Containment

- Disable or rotate the credential.
- Revoke unnecessary `Write` ACLs.
- Block compromised hosts or network paths if needed.
- Issue dedicated new credentials to legitimate workloads.
- Do not delete topics or records before preserving evidence.

### 12.3. Impact Investigation

Inspect producer/client logs, broker logs, automation audits, event metadata, source IPs, and downstream processing. Search for anomalous records by key, event ID, schema version, timestamp, and volume patterns.

Kafka does not inherently prove the business origin of a record solely from its key/value. If events lack producer identity in payloads or audit correlation, distinguishing legitimate records from forged ones can be difficult. Therefore, include event IDs, source services, and trace IDs in appropriate business metadata, with signatures or additional verification when risk warrants.

## 13. Playbook: Leaked Consumer Credential

A compromised consumer credential can allow unauthorized data reading or topic/group probing.

### 13.1. Scoping

- Identify topics with matching `Read` ACLs.
- Check group ACLs and wildcard/prefixed patterns.
- Check whether the principal was shared across multiple applications.
- Check client hosts, network zones, and unusual consumer groups.
- Check the data classification of accessible topics.

### 13.2. Containment and Investigation

- Revoke/rotate the credential and related `Read` ACLs.
- Block compromised hosts or workloads.
- Inspect broker/security logs, network flows, and consumer application logs.
- Check for new consumer groups, offset changes, or unusual replay activity.
- Assess what data was read or exfiltrated.
- If the principal was shared, split identities per workload and rotate all dependent clients.

Kafka does not automatically generate complete audit records for every record a consumer fetches. Determining which data was accessed requires combining application audits, network telemetry, client logs, and other observability sources. Lack of logs does not imply no exfiltration occurred.

## 14. Playbook: Leaked Admin or Connect REST Credential

Administrative credentials carry high blast radius because they can modify ACLs, topics, configs, or connectors.

### 14.1. Leaked Admin Credential

Inspect:

- Newly added or deleted ACLs.
- Principals added to `super.users` or security configurations.
- Topics created/deleted or retention altered.
- Consumer group offsets reset.
- Connector/schema/config changes.
- Admin UI, bastion, and CI/CD activity.
- Broker/controller logs during the suspected window.

Use a separate tested break-glass identity to revoke the compromised credential. If only one admin identity existed and was compromised, containment may require control-plane actions or pre-planned emergency operational procedures.

### 14.2. Leaked Connect REST Credential

Anyone with connector management permissions can alter data sources or destinations. You should:

1. Block the REST endpoint from untrusted sources.
2. Disable/revoke the identity used for REST.
3. List newly created connectors and connectors with modified configs.
4. Compare connector configs against snapshots/desired state.
5. Check plugin paths and worker image integrity.
6. Inspect egress from workers to databases, APIs, and object storage.
7. Rotate secrets of source/target systems accessible to workers.
8. Restore verified connector configs.
9. Check whether data was read or shipped to unfamiliar destinations.
10. Record audits and monitor post-recovery.

Broker ACLs and Connect REST authorization are separate layers. Revoking broker ACLs does not invalidate REST credentials; locking down the REST API does not revoke database credentials stored inside connectors.

## 15. Revocation by Credential Type

### 15.1. SCRAM

For SCRAM, change the password or remove the compromised user's credential mechanism, update clients, and verify the old password is rejected.

SCRAM credentials can be managed via `kafka-configs.sh` or your organization's identity provisioning system. Exact syntax depends on version and mechanism. Never pass real passwords directly on the command line where shell history, process lists, or logs can capture them. Use secure secret injection and inspect user config afterward.

If a username was shared across multiple workloads, rotation impacts all of them. This is why every service needs its own principal.

### 15.2. OAuth Tokens

- Revoke tokens or sessions through the identity provider if supported.
- Disable the client/service identity if private client credentials leaked.
- Rotate client secrets or signing credentials.
- Check token lifetimes and cache/refresh behavior.
- Confirm old tokens are no longer accepted by brokers.

If an issued token lacks instant revocation, combine disabling the client, shortening lifetimes, and blocking the principal/ACLs until existing tokens expire.

### 15.3. mTLS Certificates

Compromised certificates must be revoked through PKI. Kafka/JVM enforces CRL or OCSP only when configured and supported by trust validation. Without revocation checking, merely deleting a certificate file from a client does not invalidate the leaked certificate at the broker.

Containment measures may include revoking ACLs of the mapped certificate principal, blocking hosts/networks, changing trust/identity policies, or deploying a dedicated CA/intermediate for affected workloads. Afterward, issue new certificates and test authentication.

### 15.4. Connector Secrets

Secrets may live directly in connector configs or resolve via `ConfigProvider`. When exposed:

- Rotate credentials on target databases/APIs first or in a safe rollout sequence.
- Update secret references.
- Restart/reconfigure connectors per procedure.
- Inspect connector logs and destinations.
- Confirm old secrets are rejected by external systems.

Never assume deleting a connector revokes database passwords or tokens on source systems.

## 16. Verification After Containment and Recovery

Containment is incomplete until the old credential is proven invalid and legitimate workloads operate with new identities.

Verification checklist:

1. Old credential is rejected when tested in a safe test setup.
2. New credential authenticates successfully.
3. New principal holds only required ACLs.
4. Compromised principal retains no unnecessary permissions.
5. No unexpected wildcard ACLs or new super users exist.
6. Connectors, topic configs, and consumer groups match desired state.
7. Legitimate producers/consumers operate normally.
8. No egress goes to suspicious destinations.
9. Audit pipeline is receiving logs again.
10. Alerts and metrics accurately reflect post-incident state.
11. Downstream systems have handled or quarantined forged events/affected records.
12. Owner, approver, and incident timeline are documented.

If data was read without authorization, changing ACLs cannot "recall" exfiltrated copies. Evaluate notification duties, data scope, affected individuals, and legal obligations per organizational procedures.

## 17. Designing Access Review and Audit Processes

A periodic workflow can operate as follows:

~~~mermaid
flowchart TD
    A[Collect principals and ACLs] --> B[Map owners and workloads]
    B --> C[Compute effective permissions]
    C --> D[Compare against desired policy]
    D --> E{Excess permissions or ownerless?}
    E -->|No| F[Record review outcome]
    E -->|Yes| G[Assess dependencies and impact]
    G --> H[Owner/approver confirms]
    H --> I[Narrow or revoke permissions]
    I --> J[Test allow and deny]
    J --> K[Record audit and close review]
    F --> K
~~~

Outputs to retain:

- List of principals and owners.
- ACL inventory with resource patterns.
- Effective permissions and exceptions.
- ACLs retained, modified, or revoked.
- Executor and approver.
- Change ticket and effective timestamp.
- Post-change test results.
- Next review date.

Manage ACLs as policy/configuration-as-code whenever possible. Pipelines can diff desired ACLs against cluster state, preview diffs, and require approval before applying. Avoid blindly auto-deleting every ACL absent from a file unless exception handling and externally managed resources are accounted for.

## 18. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| `kafka-acls --list` throws `AuthorizationException` | Admin principal lacks `Describe` on `CLUSTER` | Verify identity and ACL admin permissions |
| `createAcls` is denied | Lacks `Alter` on `CLUSTER` | Use an appropriately authorized admin identity |
| Principal still reads topic after deleting one ACL | Another ACL, prefixed pattern, or super user remains | Recompute all effective permissions |
| New ACL does not behave as expected | Wrong principal mapping, resource pattern, host, or operation | Check effective identity and ACL matching |
| Producer gets `Write` denied | Missing `Write`, wrong topic, or ACL not applied | Check broker response and ACL inventory |
| Consumer fails to join group | Missing `Read` on `GROUP` or topic | Check both topic ACLs and group ACLs |
| `AdminClient` times out modifying ACLs | Request may have succeeded while response was lost | List ACLs before retrying |
| Audits miss administrative events | Commands run outside automation or log pipeline dropped data | Check shell audits, broker/controller logs, and log forwarding |
| Cannot determine who read a record | Lacking application-level data access auditing | Add auditing at consumer/service boundaries |
| New SCRAM password fails | Client has not reloaded secret or mechanism mismatch | Check user config, client config, and restart policy |
| Old certificate still connects | Missing CRL/OCSP or identity/ACL not revoked | Block principal/network and update PKI policy |
| Connect keeps accessing database after connector deletion | Database credential still valid or task not stopped | Rotate external system credential and verify worker/tasks |
| ACL review disrupts services | Revoked permissions before checking dependencies | Perform controlled rollback and run access tests in staging |

## 19. Production Checklist

Before and after every access review or incident, confirm:

1. Every principal has an owner and documented purpose.
2. Service accounts are separated by workload and environment.
3. Literal/prefixed/wildcard ACLs are evaluated.
4. `DENY`, `ALLOW`, and `super.users` are checked together.
5. Producers/consumers have only required permissions on topics and groups.
6. `AdminClient` uses dedicated administrative credentials.
7. `DescribeAcls` and `AlterAcls` permissions are restricted.
8. ACL changes require approval and emit audit events.
9. Audit logs include actor, principal, action, resource, source, result, and request ID.
10. Secrets never appear in audits, logs, Git, or CI artifacts.
11. Audits ship to an independent system with suitable retention.
12. Permitted and denied access tests are run.
13. Rotation/revocation procedures exist for SCRAM, OAuth, mTLS, and connector secrets.
14. Protected and tested break-glass admin identities exist.
15. When credentials leak, affected topics/groups/connectors can be identified.
16. Old credentials can be proven invalidated.
17. Downstream events and accessed data are inspected.
18. Approvers and incident timelines are documented.
19. Access review schedules and exception tracking exist.
20. Credential revocation and workload recovery drills are practiced.

## 20. Hands-On Exercises

### Exercise 1: Inspect Current ACLs

1. Create two lab principals: `orders-producer` and `orders-consumer`.
2. Grant `Write` to the producer and `Read` to the consumer on topic `orders-lab`.
3. Grant `Read` on group `orders-lab-group` to the consumer.
4. Run `kafka-acls.sh --list`.
5. Record principal, host, operation, and resource pattern.
6. Attempt unauthorized access with each principal.
7. Explain why authentication succeeds yet the request is denied.

### Exercise 2: Review Excessive Permissions

1. Create a `PREFIXED` ACL for topic `orders-`.
2. Create a literal ACL for topic `payments-lab`.
3. List ACLs and compute effective permissions per principal.
4. Check whether any super user or wildcard applies.
5. Propose a least-privilege policy for each service.
6. Test the policy in the lab before revoking old ACLs.

### Exercise 3: Inventory ACLs Using `AdminClient`

1. Write a Java program using `AdminClient`.
2. Call `describeAcls(AclBindingFilter.ANY)`.
3. Print resource pattern, principal, host, operation, and permission type.
4. Export a secret-free report.
5. Compare output against the desired ACL list.
6. Handle `AuthorizationException` and timeouts.

### Exercise 4: Audit Administrative Changes

1. Create an ACL through an automation wrapper.
2. Emit audit events before and after the change.
3. Save actor, principal, resource, operation, result, and request ID.
4. Attempt a denied operation.
5. Confirm audits capture both successes and denials.
6. Verify logs contain no passwords or tokens.

### Exercise 5: SCRAM Credential Leak Drill

1. Create a dedicated lab producer principal.
2. Simulate a leaked credential in a test environment.
3. Capture the ACL snapshot and necessary logs.
4. Rotate or disable the credential.
5. Test authenticating with the old credential and confirm denial.
6. Update the producer with the new credential.
7. Confirm the producer still has only `Write` permission on the lab topic.

### Exercise 6: Connect REST Credential Leak Drill

1. Create a lab connector with a mock secret.
2. Save a redacted snapshot of the connector config.
3. Simulate a leaked REST identity.
4. Block the endpoint and disable the identity.
5. Check new/modified connector configs and worker egress.
6. Rotate target system secrets.
7. Restore the connector using a new identity.
8. Verify tasks and data flows operate properly.

## 21. Self-Check Questions

1. How do authentication, authorization, and auditing differ?
2. What components make up a Kafka ACL?
3. How do `LITERAL` and `PREFIXED` resource patterns differ?
4. How are `DENY` and `ALLOW` evaluated?
5. How does `super.users` affect access reviews?
6. Why should producers, consumers, and admins not share one principal?
7. Which operation does a producer need on a topic?
8. What permissions must be checked for a consumer on topics and groups?
9. What is `kafka-acls.sh --list` used for?
10. Which cluster permission does `AdminClient.describeAcls` require?
11. Which administrative permission does `createAcls` require?
12. Why must effective permissions be calculated rather than reading just one ACL?
13. Which fields should an administrative audit trail capture?
14. Does Kafka automatically emit full audits for every record a consumer reads?
15. Why is application-level auditing needed for sensitive data?
16. Why should audit logs be sent to an independent system?
17. When a SCRAM password leaks, what is needed to invalidate the old credential?
18. Why does deleting a certificate file on a client not revoke a leaked certificate?
19. When a Connect REST credential leaks, why must both egress and target system secrets be checked?
20. After containment, what must be proven before closing an incident?

## Conclusion

Auditing permissions is the process of determining which principals can perform operations on topics, groups, clusters, and other resources. Evaluate `LITERAL` and `PREFIXED` ACLs, hosts, `ALLOW`/`DENY`, super users, and permissions inherited across multiple patterns. The `kafka-acls` CLI and `AdminClient` support inventorying, yet access reviews still require owners, desired policies, and testing with real credentials.

Auditing must capture administrative changes, identities, resources, request sources, and outcomes. Kafka broker logs assist authentication/authorization investigations, but should not be treated as a complete audit trail for all record reads/writes or non-broker services. Add auditing at automation layers, Connect REST, Schema Registry, and application boundaries; centralize logs, protect them from tampering/deletion, and never log secrets.

When credentials leak, determine scope, preserve evidence, disable/revoke or rotate identities, narrow ACLs, inspect topics/groups/connectors, and evaluate downstream impact. Afterward, prove old credentials are invalidated, verify legitimate workloads run with new credentials, and confirm audit pipelines have recovered. Periodic access reviews, per-workload identities, and least privilege limit the damage when any component is compromised.

## Key Terms

| Term | Meaning |
|---|---|
| ACL | List of rules allowing or denying a principal from performing an operation on a resource. |
| Principal | Kafka identity produced after authentication and principal mapping. |
| Resource pattern | How an ACL matches resources, e.g., `LITERAL` or `PREFIXED`. |
| `LITERAL` | Pattern matching only the exact resource name. |
| `PREFIXED` | Pattern matching resources whose names begin with a prefix. |
| `ALLOW` | Permission allowing an operation when the ACL matches. |
| `DENY` | Permission rejecting an operation when the ACL matches. |
| `super.users` | List of principals privileged to bypass normal ACL checks. |
| Access review | Process of reviewing permissions by owner, workload, and actual need. |
| Effective access | Actual set of permissions after evaluating all ACLs, patterns, and special privileges. |
| `AdminClient` | Kafka Java administration client, including APIs to read and modify ACLs. |
| Audit trail | Record of actor, action, resource, timestamp, origin, and outcome. |
| Change ticket | Traceable request/approval identifier for a change. |
| Credential rotation | Replacing passwords, tokens, or keys with new credentials. |
| Revocation | Invalidating a compromised or decommissioned credential, certificate, token, or permission. |
| Break-glass identity | Protected emergency administrative identity used only when necessary. |
| Containment | Actions taken to limit continued intrusion or unauthorized access. |
| Evidence preservation | Preserving logs, snapshots, and metadata for investigation. |
| Secret manager | Service for storing, distributing, and managing secret lifecycles. |
| Data access audit | Recording data accesses at the application/business layer when per-read detail is needed. |
