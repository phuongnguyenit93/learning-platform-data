# Topic authorization — Topic access authorization in messaging and event systems

## Learning objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, an authorization decision is based on **principal, action, resource, and context**; it is necessary to distinguish authentication from authorization, practice RBAC, ABAC, object-level and tenant-level authorization, and enforce on the server. In the **Messaging and events** chapter, resources also include **topics, queues, subscriptions, consumer groups, streams, and broker administrative operations**.

The **Topic authorization** lesson helps learners:

1. Distinguish **publish/write/send**, **read/consume/subscribe**, **describe/list**, and topic administrative operations.
2. Design **deny by default** and least privilege for workload/service principals, scoped by tenant, cluster, environment, and namespace.
3. Identify risks from **wildcards/prefixes, shared topics, group permissions, replay/offset resets, DLQ/retries, and bridges/mirrors**.
4. Explain the boundary between **broker-level authorization** and **message-level/business authorization**; never treat message headers or topic names as proof of permission.
5. Combine broker PEPs, policy/PDP/PIP/PAP, identity, cloud IAM, auditing, encryption, and revocation capability.
6. Apply TypeScript, SQL, diagrams, negative test matrices, and real-world multi-tenant scenarios.

## 1. What is topic authorization?

In an event-driven system, a producer writes messages to a topic; the broker receives and stores/forwards messages; consumers subscribe to read and process them.

~~~mermaid
flowchart LR
  P["Producer"] -->|"Publish"| B["Broker / Topic orders.events"]
  B -->|"Read"| C["Billing consumer"]
  B -->|"Read"| A["Analytics consumer"]
  C -->|"Publish"| O["Topic payments.events"]
~~~

**Topic authorization** answers:

- **Which principal** is allowed to publish to or consume from a specific topic?
- Who may **describe, list, create, delete, or alter** topics or manage ACLs?
- Is permission restricted to a specific **tenant, environment, namespace, cluster, subscription, or consumer group**?
- With wildcards/prefixes, does a grant apply to **topics created in the future**?
- Are there additional conditions on identity, expiration, workload, classification, approval, or policy version?
- Is a business action like **refund.issue** allowed merely because the producer has permission to publish?

**A topic name is an identifier, not proof of PERMIT.** Whether a name is hard or easy to guess does not change permission boundaries.

### 1.1. Multi-tenant example

Suppose a SaaS platform has two tenants **north** and **south**:

~~~text
tenant.north.orders.events
tenant.south.orders.events
tenant.north.payments.events
tenant.south.payments.events
~~~

Workloads:

~~~text
svc-order-north:
  publish tenant.north.orders.events

svc-billing-north:
  consume tenant.north.orders.events
  publish tenant.north.payments.events

svc-analytics-south:
  consume tenant.south.orders.events
~~~

Policies must prevent **svc-order-north** from forging south events, **svc-billing-north** from reading south data, or **svc-analytics-south** from managing north's ACLs/retention/topic deletion.

### 1.2. Topic, queue, and subscription are not synonymous

| Resource | Meaning | Authorization typically evaluated |
| --- | --- | --- |
| **Topic / stream** | Event channel with one name or multiple partitions | Publish/write, consume/read, describe, manage |
| **Queue** | Messages waiting for one or more workers to process | Send, receive, ack/delete, purge, configure |
| **Subscription** | Registration relationship to receive events | Subscribe, manage, receive |
| **Consumer group** | Consumer coordination and offset state | Group join/read, commit/reset/describe depending on broker |
| **Exchange / subject / routing key** | Routing in RabbitMQ/NATS and other systems | Publish/subscribe/bind and patterns |
| **DLQ / retry topic** | Stores failed or retry-queued messages | Write, read, replay, manage |
| **Schema registry / KMS key** | Describes or decrypts payloads | Schema access, separate decrypt |

Different brokers have different action names, resource semantics, and permission models. **Do not copy Kafka ACLs directly onto RabbitMQ, NATS, or SNS/SQS**; read the actual security model of the system in use.

## 2. Authentication is not authorization

A connection can be authenticated using **mTLS workload certificates**, SASL, OAuth/OIDC, IAM/cloud workload identity, or an authorized gateway.

Authentication answers **which workload is connecting**. Authorization answers **what that workload may do on which resource**.

~~~text
Authenticated as svc-order-north
  != PERMIT publish any topic
  != PERMIT read all historic messages
  != PERMIT create/delete topics
  != PERMIT grant new broker permissions
~~~

TLS, VPCs, VPNs, private networks, or firewalls do not replace identity-based authorization. A workload inside an internal network can still be compromised or send to the wrong destination.

### 2.1. Human user actor differs from producer principal

~~~text
User An
  -> API order.create
  -> service identity svc-order-north
  -> publish tenant.north.orders.events
~~~

**Two independent authorization layers** are needed:

1. **API authorization:** Is An allowed to create that order in tenant north?
2. **Broker authorization:** Is svc-order-north allowed to publish to north's orders topic?

A broker PERMIT for publishing **does not prove** An is allowed to perform the business action. The **initiatedByUserId** field in the event must be populated by the server from an authoritative identity, not from caller-supplied headers.

### 2.2. Risks of shared service principals

If multiple apps share **svc-backend-all** with **read/write/manage across all topics**, compromising one app can lead to reading sensitive events, forging payment/role-change events, opening long-lived subscriptions to harvest data, or deleting topics.

Use **per-workload identities and least-privilege topic/permission scopes**, separate credentials per environment, and separate auditing. Never grant ALL just to silence an initial authorization error.

## 3. Action groups that must be separated

The **data plane** transmits/receives messages; the **control plane** creates, configures, and administers the broker.

| Group | Conceptual action | Risk when granted broadly |
| --- | --- | --- |
| Publish | topic.publish / write / send | Forged events, triggering unintended workflows |
| Consume | topic.read / receive | Reading historical events, PII/financial data |
| Subscribe | subscription.create / bind | Opening persistent data streams |
| Describe | topic.describe / metadata | Exposing names, topology, partitions, and volume |
| List | topic.list | Enumerating tenants, systems, data domains |
| Create | topic.create | Squatting namespaces, creating resources with inherited rights |
| Delete / Purge | topic.delete / queue.purge | Data loss and pipeline disruption |
| Alter | topic.alter_config | Changing retention, cleanup, routing, visibility |
| Manage ACL | policy.grant / policy.revoke | Privilege escalation |
| Group operation | consumer_group.join / offsets.manage | Group contention, replay, disrupting progress |
| Transaction | transactional_id.use | Interfering with producer flows per broker semantics |
| Replay / DLQ | message.replay / dlq.read | Re-executing tasks and reading failed data |
| Schema / decrypt | schema.read/alter, kms.decrypt | Decrypting payloads or breaking compatibility |

These action names are a **teaching model**, not the DSL of any specific broker. ACLs must be mapped to real operations in the deployed product/version.

### 3.1. Both read and metadata deserve protection

A consumer with **Read** permission can read data still within retention, including messages from before the service was granted access, if the broker model and offsets allow it. It can also export files/caches and retain data after losing broker permissions.

**Describe/List** permissions can leak tenant names, data types, the existence of a payments topic, usage levels, or infrastructure topology. Consider separate **discovery permissions** when metadata is sensitive.

### 3.2. Publish does not implicitly need consume

A producer dedicated to writing **order.created** should not implicitly get Read/Subscribe. An analytics consumer that only reads events may not need Write/Delete/Alter. When an app reports permission denied, find the **exact missing operation** rather than granting an entire permission group.

## 4. Resource, tenant, and context

An abstract decision:

~~~json
{
  "principal": "service:svc-billing-north",
  "action": "topic.consume",
  "resource": {
    "environment": "production",
    "cluster": "prod-messaging",
    "namespace": "saas",
    "tenantId": "north",
    "topic": "tenant.north.orders.events",
    "classification": "internal"
  },
  "context": {
    "workloadIdentityVerified": true,
    "policyVersion": "v7"
  }
}
~~~

PERMIT only if:

1. **Principal** is authenticated by the broker/gateway, not taken from message headers.
2. **Action** comes from the actual operation, not from the client claiming to be “read-only”.
3. **Resource** has a trustworthy cluster/topic/tenant mapping.
4. **Scope** is verified for environment/tenant/namespace.
5. **Grant** is still valid, ABAC conditions hold, and no mandatory DENY applies.
6. The PDP result is explicitly PERMIT; unknown/INDETERMINATE must not be treated as ALLOW.

### 4.1. Environment isolation

Permission to publish in **staging** does not grant permission to publish in **production**. Separate clusters/namespaces or credentials by policy; never reuse the same service secret with wildcards across environments.

### 4.2. Topic names do not prove the real tenant

A client can send:

~~~json
{
  "topic": "tenant.south.orders.events",
  "tenantId": "north",
  "isAuthorized": true
}
~~~

The broker/gateway must check **trusted resource mapping**, not trust `tenantId` or `isAuthorized` from the payload. The topic name is a locator; in shared topics, the tenant lives inside the event, so **broker topic ACLs may not protect individual tenants**.

### 4.3. Shared topics do not provide tenant isolation

One design:

~~~text
topic: orders.events
headers: x-tenant-id=north
payload: event...
~~~

if the north consumer is granted **Read** by the broker on the shared topic, the consumer typically receives south's messages before the client filters on the tenant header.

**Client-side filtering is not a security boundary.** Alternatives may include:

- Per-tenant topics or subscriptions if the broker can enforce them.
- A trusted router/fan-out reading the shared topic, verifying provenance, and distributing to per-tenant destinations with ACLs.
- Message-level encryption with per-tenant keys as a supplementary layer; metadata and key access still require protection.
- Explicit sharing policies if the business intentionally allows multiple tenants to read the same stream.

## 5. Least privilege for publishers, subscribers, and admins

| Principal | Needed permissions | Unneeded permissions |
| --- | --- | --- |
| svc-orders-north | Publish north orders | Read payments, Alter/Delete, ACL admin |
| svc-billing-north | Consume north orders; Publish north payments | Read south topics, ACL admin |
| svc-analytics-north | Consume filtered analytics topic | Reading all raw payments if unnecessary |
| svc-topic-provisioner | Create/Configure per approved request | Should not implicitly Read/Write business data |
| svc-dlq-reprocessor-north | Consume north DLQ; replay to approved destinations | Replay across any topic or tenant |
| svc-security-audit | View valid audit/metadata | Does not automatically get Read on raw events |

New permissions, unclassified actions, or topics without a policy must **DENY by default**.

### 5.1. Wildcard/prefix risks

An overly broad rule:

~~~text
principal=svc-orders-north
resource=topic:tenant.*
operations=ALL
~~~

can grant access to south, payments, security events, DLQs, or future topics.

A narrower rule:

~~~text
principal=svc-orders-north
resource=topic:tenant.north.orders.events
operation=PUBLISH
~~~

A **prefix grant** may be needed for auto-provisioning, but you must check whether it applies to future topics, sensitive data classes, other tenants, or other environments.

### 5.2. Prefix boundaries and canonicalization

An unsafe example:

~~~typescript
// WRONG: also matches tenant.northwest.orders.events.
if (topic.startsWith("tenant.north")) {
  return "PERMIT";
}
~~~

If prefixes must be used, verify **segment boundaries**, canonicalization, tenant mapping, and naming policies. Do not assume URL encoding, Unicode variants, case sensitivity, or separators behave identically across brokers.

### 5.3. Create permission and namespace squatting

A principal with **Create topic** can create a new topic matching a pattern that another consumer has Read permission on. If the broker enables **auto-create topics**, simply sending a request with a new name can have control-plane impact.

Consider:

- **Who** can create within which namespace/prefix?
- What **default ACL** does a new topic get?
- Can someone choose a name colliding with another tenant/business resource?
- Can a producer exploit auto-create to inject events toward privileged consumers?
- Is there an approval policy for naming, owner, data classification, and retention?

## 6. Broker PEP and application PEP have different roles

~~~mermaid
flowchart TD
    A["Business request"] --> B["Application PEP: user/action/object"]
    B --> C{"Business PERMIT?"}
    C -->|"No"| X["DENY, no business side effect"]
    C -->|"Yes"| D["Authenticated producer workload"]
    D --> E["Broker PEP: publish/topic permissions"]
    E --> F{"Broker PERMIT?"}
    F -->|"No/unknown"| X
    F -->|"Yes"| G["Durable event"]
    G --> H["Consumer: authenticated workload"]
    H --> I["Broker PEP: topic + group permissions"]
    I --> J{"Broker PERMIT?"}
    J -->|"No/unknown"| X
    J -->|"Yes"| K["Validate event provenance/schema/business action"]
    K --> L["Process + audit"]
~~~

| Component | Responsibility |
| --- | --- |
| Broker PEP | Block publish/read/manage based on authenticated principal |
| Broker PDP/ACL evaluator | Compute effective grants across topics, groups, clusters, and operations |
| PIP | Workload identity, topic/tenant mapping, ACL sources, policy context |
| PAP | Administer grants, namespaces, policy versions, and approvals |
| Application PEP/PDP | Verify user business action permissions and resources |
| Consumer handler | Check event provenance, payload integrity, workflow state, and idempotency |
| Audit | Record authorization/enforcement/execution separately |

A broker may implement internal ACLs without calling a networked PDP per message; the **PEP/PDP/PIP** model describes responsibilities, not a mandatory microservice architecture.

### 6.1. Do not turn publish permission into financial authority

An event:

~~~json
{
  "eventType": "payment.refund.requested",
  "tenantId": "north",
  "paymentId": "pay-81",
  "requestedByUserId": "usr-an",
  "amountMinorUnits": 99000
}
~~~

If a consumer sees an event published to a “protected” topic and automatically issues a refund, it can become a **confused deputy**. The broker only knows the publisher had Write permission on the topic; it does not prove **usr-an holds refund.issue**, that payment-81 belongs to north, or that the workflow is valid.

The consumer must verify **producer identity/provenance**, schema, tenant/resource, and business authorization from authoritative sources before creating side effects.

## 7. Kafka: topic ACLs are not the entire security model

**Apache Kafka** is a useful example because operations often involve **multiple resource types**: topic, group, cluster, and transactional ID. Broker-supported operations vary by version, authorizer implementation, and managed Kafka platform.

### 7.1. Producers and consumers often need more than one ACL

A producer wishing to write may need **Write on the topic**, along with dependent permissions for certain modes like idempotent/transactional producers or metadata access. Consumers typically need **Read on the topic** and **Read on the consumer group**, as well as corresponding metadata operations.

**Do not treat this table as universal configuration commands.** Check the permission matrix of the Kafka distribution/version you run; many operations have implicit relationships (e.g., Read/Write may imply Describe in Kafka ACL semantics), and transaction/group operations have specific prerequisites.

| Need | Resources to check | Risk |
| --- | --- | --- |
| Simple produce | Topic and required metadata permissions | Cannot write or accidentally opens Write on wrong topic |
| Transactional produce | Topic and corresponding TransactionalId/cluster permissions | Another producer could impersonate transactional workflows if overly broad |
| Group consume | Topic + Group, sometimes metadata operations | Reads right topic yet joins unauthorized group |
| Describe/list | Topic/cluster metadata per broker | Enumerates sensitive topics |
| Create topic | Topic/cluster control-plane authorization | Self-creates topics in another namespace |
| Alter/Delete | Topic config/lifecycle | Destroys retention or data |
| ACL management | Cluster/topic security administration | Privilege escalation, opens Read on all topics |
| Offset administration | Group/topic operations per specific API | Rewind/replay or alter processing progress |

**Having Topic Read does not necessarily allow joining every Group**; conversely, Group permission does not replace Read on a topic. Verify every resource the actual operation touches.

### 7.2. Consumer groups are a secondary boundary

Example:

~~~text
Topic = tenant.north.orders.events
Group = billing-north-v1
Principal = svc-billing-north
~~~

A consumer may need permissions on **both the topic and the group**, so group administration must be scoped by workload/tenant. Sharing a group across multiple applications can cause:

- Membership/rebalance contention slowing down processing.
- Consumers with improper permissions joining the group.
- Offset commits shifting the processing position of another application.
- Data interference when apps mistakenly share a group.

**Group ID is not a verified tenant ID.** Never use client-chosen group naming conventions as a boundary if broker grants use wildcards.

### 7.3. Replay and offset resets

Kafka retention may still hold many historical events. If a service has both topic Read permission and permission to use a new group/offset, it can re-read **old messages** still retained.

Treat **read from beginning** as a capability with data consequences:

~~~text
Fresh consumer group
  -> choose earliest retained offset
  -> consume events from days ago
  -> may collect data no longer needed for current purpose
~~~

Broker Read permissions do not automatically restrict to “only new messages since grant creation” unless the system builds a corresponding mechanism. If data rules require time bounds, you may need **separate topics, distinct TTL/retention, a trusted replay service, or scoped data sharing**.

Changing offsets or resetting progress is also an **operational action** that can cause duplicates and re-trigger side effects; do not treat it as a harmless read.

### 7.4. Auto-create, wildcard principals, and deny rules

Kafka can be configured to auto-create topics in certain setups. When a producer references a topic that does not exist yet, verify whether it can **create the topic** or trigger provisioning under current permissions.

Risk with overly broad configurations:

~~~text
Principal=*      Topic=*      Operation=ALL
~~~

or a broker having principals designated as super-users bypassing ACLs.

**Absence of an ACL** does not necessarily equal DENY in all broker configurations: check the authorizer default, settings for principals allowed when no ACL exists, and the super-users list in the running environment. The desired system-level contract is **no unintended access without an explicit valid allow**.

### 7.5. Broker authentication and network do not replace each other

A Kafka client using proper SASL or mTLS does not mean topic ACLs are enabled and verified. Conversely, perfect ACLs do not protect transport if credentials or data are sent unencrypted.

During deployment, verify together: **broker listeners, identity mapping, authorization plugin, default policy, cluster separation, permissions, secrets rotation, audit, and testing from an unprivileged principal**.

## 8. Other brokers: common principles, different mechanisms

### 8.1. RabbitMQ

RabbitMQ typically applies permissions per **virtual host**, with **configure, write, and read** categories and regex patterns for resources. Exchanges, queues, routing, and bindings can require additional permissions depending on the operation.

Check:

- Do virtual hosts isolate tenants/environments?
- Are regexes for write/read/configure overly broad?
- Which **exchanges** may a user publish to, and can bindings route events to queues outside intended permissions?
- Can queue/binding creators self-subscribe to sensitive streams?
- Are the Management API and admin roles separated from data-plane permissions?

**Queue or exchange name regexes cannot understand payload tenants.** Topic routing keys do not replace business authorization.

### 8.2. NATS

NATS uses a **subject-pattern publish/subscribe** permission model; JetStream adds streams, consumers, and administrative API subjects requiring control. Wildcards can match multiple subject levels.

Review **subject permissions, request/reply inbox subjects, JetStream API access, message import/export, and account boundaries**, not merely publish permission on a single subject.

A consumer subscribed to an overly broad pattern can receive multi-tenant events. A principal allowed to send JetStream admin commands via API subjects can hold far greater privilege than publishing business events alone.

### 8.3. Amazon SNS/SQS and managed services

SNS topic publish/subscribe and SQS queue send/receive/delete can use **IAM identity policies, resource policies**, and other conditions; cross-account subscriptions require checking resources on **both source and destination sides**.

Check:

- Are principals/roles granted the exact topic/queue ARN rather than account-wide Resource wildcards?
- Does the source policy allow principals outside the account/tenant to subscribe?
- Which queue/Lambda/HTTP endpoint is the subscription target, and could it forward data elsewhere?
- Does the queue policy restrict the SNS service principal to the exact source topic ARN?
- Are DLQ/redrive policies and KMS decrypt properly scoped?
- Which cloud admin roles can edit resource policies, subscriptions, encryption, or data retention?

Never assume a cloud IAM role with Publish also has Read, or that AWS console visibility to list a topic equals permission to subscribe to data.

### 8.4. Summary of similarities

| Aspect | Kafka | RabbitMQ | NATS/JetStream | Managed SNS/SQS |
| --- | --- | --- | --- | --- |
| Authz resources | Topic, Group, Cluster, TransactionalId | vhost, exchange, queue | Account, subject, stream/consumer | Topic, queue, IAM/resource policy |
| Subscribe/read | Topic/Group operations | Read/consume from queue | Subscribe subject/consumer | SQS ReceiveMessage, subscription controls |
| Publish | Topic Write | Exchange publish/write | Publish subject | SNS Publish/SQS SendMessage |
| Wildcards | Literal/prefixed ACL patterns per authorizer | Regex resource permissions | Subject wildcards | IAM ARNs/actions/conditions |
| Admin | Broker ACL/controller/admin ops | Configure/management users | JetStream API/admin | IAM and service control plane |
| Tenant isolation | ACL/namespaces/topics/clusters | vhosts/regex/groups | accounts/subjects | accounts/ARNs/resource policies |

This table only helps **frame review questions**, not serve as complete configuration. Always test with real principals on each broker.

## 9. Topic naming and policy-as-code

Clear naming aids governance, yet **does not create permissions**. Example naming standard:

~~~text
<environment>.<domain>.<tenant>.<resource>.<event-class>
prod.commerce.north.orders.public-events
prod.finance.north.payments.restricted-events
prod.finance.north.payments.dlq
~~~

An organization may order segments differently. What matters is that fields are governed from **trusted metadata** and the policy engine knows the accurate mapping.

### 9.1. Topic manifest declaring owner and classification

~~~yaml
# Illustrative inventory YAML; not tied to a specific broker DSL.
topics:
  - id: prod.commerce.north.orders.public-events
    environment: production
    tenantId: north
    domain: commerce
    classification: internal
    ownerTeam: order-platform
    retentionDays: 7
    canPublish:
      - svc-orders-north
    canConsume:
      - svc-billing-north
      - svc-analytics-north
    canManage:
      - svc-topic-provisioner
    dlq: prod.commerce.north.orders.dlq

  - id: prod.finance.north.payments.restricted-events
    environment: production
    tenantId: north
    classification: restricted
    ownerTeam: finance-platform
    canPublish:
      - svc-billing-north
    canConsume:
      - svc-ledger-north
~~~

This is an inventory model for **generating/reviewing ACLs**. Never treat a YAML file committed to a repository as a security boundary if the broker still allows any principal to Read/Write.

### 9.2. Mapping business actions to broker operations

An application may declare:

~~~text
Business:
  order.create    -> authorized producer emits order.created
  payment.approve -> authorized producer emits payment.approved

Broker:
  svc-order-north may PUBLISH orders.events
  svc-billing-north may CONSUME orders.events
  svc-billing-north may PUBLISH payments.events
~~~

Do not use topic authorization to fully replace RBAC/ABAC/SoD for business actions. If a service publishes `payment.approved` when the actor lacked permission to approve the payment, broker ACLs alone cannot catch it.

## 10. Auditing effective permissions and privilege inheritance

A principal may obtain permissions via:

- Direct topic ACLs.
- Workload roles or groups.
- Combined IAM identity and resource policies.
- Namespace/cluster-level grants.
- Prefix/pattern ACLs.
- Superuser/broker admin bypasses.
- Temporary credentials/role assumption.
- Gateway delegation.

Inspecting a direct ACL table alone can therefore miss **effective rights**.

### 10.1. Evaluation model

~~~text
effectivePermission =
  resolveAuthenticatedPrincipal
  + all direct and inherited grants
  + resource/prefix/namespace patterns
  + policy conditions and explicit denies
  + trusted environment/tenant metadata
  + privileged exceptions if explicitly approved
~~~

**DENY or missing permissions** must be handled according to the actual broker/IAM combining rules. Do not claim a universal deny-overrides algorithm across every broker when superusers, policy ordering, permit-overrides, or resource policy semantics differ in practice.

### 10.2. Auditing publish and read permissions separately

A periodic report can look for:

- Workloads holding **Read** on payment topics without a business reason.
- Producers granted **Write** to security/admin events.
- Roles holding **Read + Write + Delete + Alter** on the same wildcard.
- Overly broad or shared consumer group grants.
- DLQ permissions open to many teams.
- Topics lacking an owner/classification/retention policy.
- Staging credentials used in production.
- Inactive service accounts with unrevoked grants.
- New grants automatically applying to future-created topics.
- Unreviewed changes to superuser principals or managed policies.

Do not automatically strip every permission upon seeing a finding; verify the grant source, impact, and remediation plan per policy to avoid unintended outages.

## 11. DLQs, retries, and replays are topics requiring separate authorization

**Dead-letter topics/queues** hold messages consumers failed to process. They can contain:

- Sensitive payloads the original business consumer had access to view.
- PII or financial data in raw format.
- Error context, stack fragments, or schema metadata.
- Unverified/invalid events potentially holding attacker-controlled input.

Therefore, **DLQs are not a public debugging area for all developers**.

### 11.1. Separating DLQ permissions

| Principal | Needed DLQ permissions | Should not have |
| --- | --- | --- |
| Failing consumer with DLQ mechanism | Write to its tenant's DLQ | Read all tenants' DLQs |
| Approved on-call | Read sanitized diagnostics or scoped DLQ access | Indefinite global Read |
| Replay worker | Read DLQ, Write to destination per approved replay plan | Arbitrary destinations |
| Topic admin | Controlled config/retention management | Default payload viewing |
| Security audit | Metadata and event logs | Automatic KMS decrypt of all payloads |

### 11.2. Replay is not just reading

Someone could read an old message and re-send it to the input topic. The result could be:

~~~text
payment.refund.requested from 3 days ago
  -> replay to current topic
  -> refund handler executes again if idempotency is missing
~~~

Replays must check **message source, destination, action, tenant, duplicate IDs, business state, permissions at replay time**, transactions/idempotency, and audit.

**Permission to read a DLQ does not implicitly include permission to replay.** Sensitive replays should have approval, narrow scope, quotas/rate limits, and post-checks.

### 11.3. Retry queues and poison messages

A repeatedly failing message may pass through multiple retry topics. Each topic needs its own permissions. Do not assume retries are “internal so no ACL needed”; retry workers can usually trigger significant side effects.

Bound retry counts/backoff, detect poison messages, and never log raw confidential payloads. If a pipeline forwards errors to Slack/email, diagnostics must be **sanitized** before leaving the boundary.

## 12. Retention, historical data, and post-revocation access

If the broker retains events for 30 days, granting **Read** today can expose events from last week if the consumer can choose the corresponding offset or subscription.

This means:

- Read permissions must be evaluated against **all data classes present in retention**, not just “upcoming” events.
- Changing a topic's classification may require updating grants and handling old data.
- Revoking Read **does not delete copies** a consumer already fetched or exported.
- Retention, encryption, consumer access, and data lifecycle policies must align.
- Tenant offboarding/merges may require legal/contractual retention without continuing cross-tenant access.

### 12.1. Encryption does not replace authorization

Transport encryption (TLS), at-rest encryption, and message-level encryption are all useful, yet they protect different layers:

| Control | What it helps with | What it cannot replace |
| --- | --- | --- |
| TLS | Protects producer/broker/consumer connections | Topic ACLs and business authorization |
| At-rest encryption | Protects physical storage | Does not block Read by an authorized principal |
| Message-level encryption | Protects payload content from consumers lacking keys | Does not hide all metadata/timing/topic access |
| KMS IAM | Controls key decryption | Does not stop forged event publishing |
| Data minimization | Reduces unnecessary PII in events | Broker principal authorization |
| Retention policy | Limits how long history remains stored | Does not revoke already-read copies |

If payloads are encrypted per tenant, protect **`kms.decrypt`** per tenant/workload, rotation, audit, and data residency; a consumer with broker Read can still observe event metadata and encrypted blobs.

## 13. TypeScript: publish gateway with two-layer authorization

The following example is **contract-illustrative code**, not directly using the Kafka SDK or a specific broker. The system has an API accepting order creation requests, persisting changes transactionally, and emitting events via an outbox.

### 13.1. Data types

~~~typescript
type Decision =
  | "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type VerifiedUser = {
  id: string;
  tenantId: string;
  active: boolean;
};

type VerifiedWorkload = {
  principalId: string;
  environment: "production" | "staging";
  active: boolean;
};

type TopicResource = {
  name: string;
  tenantId: string;
  cluster: string;
  classification: "internal" | "restricted";
};

type CreateOrder = {
  itemIds: readonly string[];
  deliveryAddressId: string;
};

type Order = {
  id: string;
  tenantId: string;
  createdByUserId: string;
  version: number;
};

interface TrustedOrderPDP {
  authorizeBusinessAction(
    user: VerifiedUser,
    action: "order.create",
    tenantId: string
  ): Promise<Decision>;
}

interface TrustedTopicPDP {
  authorizeBrokerAction(
    workload: VerifiedWorkload,
    action: "topic.publish",
    topic: TopicResource
  ): Promise<Decision>;
}

interface TrustedTopicRegistry {
  getOrdersTopicForTenant(
    tenantId: string
  ): Promise<TopicResource | null>;
}

interface OrderTransaction {
  createOrder(args: {
    tenantId: string;
    createdByUserId: string;
    itemIds: readonly string[];
    deliveryAddressId: string;
  }): Promise<Order>;

  addOutboxEvent(event: {
    eventId: string;
    topicName: string;
    tenantId: string;
    orderId: string;
    createdByUserId: string;
    eventType: "order.created";
  }): Promise<void>;
}

interface OrderDatabase {
  transaction<T>(
    fn: (tx: OrderTransaction) => Promise<T>
  ): Promise<T>;
}
~~~

These are **interfaces for trusted dependencies**. A TypeScript type does not guarantee inputs are actually authenticated. Identity/session adapters, topic registries, and PDPs must be properly implemented.

### 13.2. Order creation and event staging command

~~~typescript
async function createOrderAndQueueEvent(
  user: VerifiedUser,
  producerWorkload: VerifiedWorkload,
  payload: CreateOrder,
  businessPdp: TrustedOrderPDP,
  topicPdp: TrustedTopicPDP,
  topics: TrustedTopicRegistry,
  db: OrderDatabase,
  newEventId: () => string
): Promise<
  | { state: "committed"; orderId: string }
  | { state: "denied" }
  | { state: "unavailable" }
> {
  if (!user.active || !producerWorkload.active) {
    return { state: "denied" };
  }

  if (producerWorkload.environment !== "production") {
    return { state: "denied" };
  }

  if (payload.itemIds.length < 1 ||
      payload.itemIds.length > 100 ||
      !payload.deliveryAddressId) {
    return { state: "denied" };
  }

  const businessDecision =
    await businessPdp.authorizeBusinessAction(
      user, "order.create", user.tenantId
    );
  if (businessDecision === "INDETERMINATE") {
    return { state: "unavailable" };
  }
  if (businessDecision !== "PERMIT") {
    return { state: "denied" };
  }

  // Topic mapping comes from a server-side registry,
  // never accepting topicName from the user's request body.
  const topic = await topics.getOrdersTopicForTenant(
    user.tenantId
  );
  if (!topic || topic.tenantId !== user.tenantId
      || topic.cluster !== "prod-messaging") {
    return { state: "denied" };
  }

  const topicDecision = await topicPdp.authorizeBrokerAction(
    producerWorkload, "topic.publish", topic
  );
  if (topicDecision === "INDETERMINATE") {
    return { state: "unavailable" };
  }
  if (topicDecision !== "PERMIT") {
    return { state: "denied" };
  }

  const eventId = newEventId(); // Server-generated, unique.
  const order = await db.transaction(async tx => {
    const created = await tx.createOrder({
      tenantId: user.tenantId,
      createdByUserId: user.id,
      itemIds: payload.itemIds,
      deliveryAddressId: payload.deliveryAddressId
    });

    await tx.addOutboxEvent({
      eventId,
      topicName: topic.name,
      tenantId: created.tenantId,
      orderId: created.id,
      createdByUserId: user.id,
      eventType: "order.created"
    });
    return created;
  });

  return { state: "committed", orderId: order.id };
}
~~~

**Note: the `committed` state in this example means the order + outbox committed in the database, not that the event has been emitted to the broker.** An authenticated relay must read the outbox, publish to the right topic under current IAM/ACLs, and record delivery results afterward.

### 13.3. Why are real broker ACLs still needed?

`topicPdp` in the application is a **pre-check**; it is insufficient to protect the broker if the actual producer credential holds **Write ALL**. The relay/producer connecting to the broker must use a dedicated identity, and the broker itself must **enforce ACLs** on the publish operation.

Conversely, if the broker only knows service principal **svc-orders-north** may publish, it does not know whether user An is allowed to perform **order.create**. Both layers must be kept.

### 13.4. Production constraints and prerequisites

1. **user** and **producerWorkload** must come from authoritative identity layers. Clients must not self-supply principalId/tenantId and be trusted.
2. The **topic registry** must verify tenant, cluster, namespace, and classification, never letting users pick a destination that could route to south.
3. Business authorization in the example checks only the tenant; production needs checks on **itemIds, deliveryAddressId, quotas, order scope, and exact action**.
4. The transaction must ensure atomicity between the **order row and outbox row**; do not claim atomicity with a Kafka transaction when using only a database transaction.
5. If business grants/tenant membership change between pre-check and commit, **authorization freshness/consistency** per SLA is needed; an order DB transaction does not lock IAM.
6. **eventId** must enforce uniqueness/idempotency and schema version; the relay must handle retries/dedup.
7. Broker publish can fail after commit: the outbox relay must retry and never claim the event was sent without a broker acknowledgment per contract.
8. **unavailable** states must map to safe API errors; never fall back to ALLOW or send messages when the PDP cannot verify.
9. **TopicPdp** only checks the logical model; real broker ACLs and credentials protect the Write path.
10. The **outbox relay** must not allow arbitrary `topicName`s in rows written by untrusted actors. Outbox data must be written by the trusted app and checked against destination policies at relay time.
11. Audit actor, action, resource, topic, policy, and commit/outbox/publish outcomes; never log raw sensitive data.
12. For resources in the same tenant with **restricted classification**, business actions may require different fields/consent/step-up; never assume tenant match alone is PERMIT.

## 14. TypeScript: a consumer does not trust event headers alone

A consumer reads **orders.events** using a workload identity permitted **Read** by the broker, then updates an internal ledger.

Events may carry tenantId, orderId, actorUserId. These fields **are not independent authorization sources**, because a producer might be buggy/compromised or schemas could be forged if multiple producers share a topic.

### 14.1. Trusted event envelope

~~~typescript
type EventEnvelope = {
  eventId: string;
  type: string;
  schemaVersion: number;
  tenantId: string;
  aggregateId: string;
  occurredAt: string;
  payload: unknown;
  producerPrincipalId: string;
};

type VerifiedBrokerRecord = {
  topic: string;
  partition: number;
  offset: string;
  // Broker adapter verified topic/connection,
  // but does not implicitly prove the producer inside the payload.
  body: unknown;
};

interface EventSecurity {
  resolveTopic(topic: string): Promise<TopicResource | null>;

  verifyEventEnvelope(
    record: VerifiedBrokerRecord,
    expectedProducer: string
  ): Promise<EventEnvelope | null>;

  authorizeConsumerBusinessAction(
    action: "ledger.apply_order",
    tenantId: string,
    aggregateId: string,
    producerPrincipalId: string
  ): Promise<Decision>;
}

interface LedgerTx {
  eventAlreadyApplied(eventId: string): Promise<boolean>;
  applyAuthorizedOrderEvent(event: EventEnvelope): Promise<void>;
  markEventApplied(eventId: string): Promise<void>;
}

interface LedgerDb {
  transaction<T>(fn: (tx: LedgerTx) => Promise<T>): Promise<T>;
}
~~~

If the broker does not reliably supply per-record producer identity, **verifyEventEnvelope** must rely on an end-to-end mechanism such as **signed envelopes, trusted ingress, topic-per-producer, or integrity/provenance metadata**. Never treat **producerPrincipalId** in JSON as verified merely because it has a valid ID format.

### 14.2. Handler checking source, tenant, and idempotency

~~~typescript
async function processOrderEvent(
  record: VerifiedBrokerRecord,
  expectedTenantId: string,
  security: EventSecurity,
  db: LedgerDb
): Promise<"applied" | "duplicate" | "rejected"> {
  const topic = await security.resolveTopic(record.topic);
  if (!topic || topic.tenantId !== expectedTenantId) {
    return "rejected";
  }

  const event = await security.verifyEventEnvelope(
    record, "svc-orders-" + expectedTenantId
  );
  if (!event) return "rejected";

  if (event.tenantId !== expectedTenantId ||
      event.type !== "order.created" ||
      event.schemaVersion !== 1 ||
      event.producerPrincipalId !==
        "svc-orders-" + expectedTenantId) {
    return "rejected";
  }

  const decision =
    await security.authorizeConsumerBusinessAction(
      "ledger.apply_order",
      event.tenantId,
      event.aggregateId,
      event.producerPrincipalId
    );
  if (decision !== "PERMIT") return "rejected";

  return db.transaction(async tx => {
    if (await tx.eventAlreadyApplied(event.eventId)) {
      return "duplicate";
    }

    // Adapter must verify current aggregate,
    // payload schema, and business invariants.
    await tx.applyAuthorizedOrderEvent(event);
    await tx.markEventApplied(event.eventId);
    return "applied";
  });
}
~~~

### 14.3. What the example does not solve on its own

- **Broker subscription authorization** must be enforced outside the handler; this code cannot undo data the broker already allowed an unauthorized principal to read.
- **verifyEventEnvelope** needs real integrity/provenance; string-comparing a payload producer ID alone is unsafe.
- **eventId** must be unique in the appropriate domain, protecting replay/idempotency per transaction; if attackers control eventId, design keys against collisions.
- **Business resource state** can change after event creation; consumers must check the source of truth, especially for sensitive events like payments/role changes.
- **Schema version** is only a contract marker; validate payloads against schemas, enforce size limits, and reject untrusted fields.
- **Error/retry classification** needs DLQ paths, auditing, and backoff; never drop messages silently if the attempt warrants investigation.
- **User actor provenance**, if used, must come from a verified source at the producer, not self-asserted headers.
- **Out-of-order messages** may require aggregate versions and ordered transition checks; idempotency only prevents duplicates, not out-of-order application.
- **Service privilege** should allow reading the topic and running the handler, not modifying arbitrary ledger rows.
- **PDP outages** must fail closed and retry boundedly for transient errors, avoiding repeated side effects.
- **Ack/offset commits** must align with transaction outcomes; never ack before durable processing when at-least-once semantics are required.
- If broker/read permissions are revoked while a consumer is still processing a fetched batch, define the consistency/revocation SLA and how in-memory data is handled.

## 15. SQL: detecting overly broad grants in an inventory

Suppose the system maintains a snapshot of logical ACLs:

~~~text
topic_inventory(
  topic_id, environment, tenant_id,
  classification, owner_team
)
topic_grants(
  principal_id, environment, action,
  resource_pattern, pattern_kind,
  active, expires_at
)
~~~

These grants tables **are not internal structures of Kafka or AWS IAM**. They represent an organizational inventory/normalized policy; determining effective permissions still requires factoring in group grants, IAM/resource policies, superusers, and real broker conditions.

### 15.1. Finding active direct wildcard grants

~~~sql
SELECT
    principal_id,
    environment,
    action,
    resource_pattern,
    pattern_kind
FROM topic_grants
WHERE active = TRUE
  AND (expires_at IS NULL OR expires_at > CURRENT_TIMESTAMP)
  AND (
    resource_pattern = '*'
    OR pattern_kind = 'prefix'
    OR action IN ('ALL', 'MANAGE_ACL', 'DELETE', 'ALTER_CONFIG')
  )
ORDER BY environment, principal_id, action;
~~~

This is a **report finding**, not proof that every prefix is invalid. A topic provisioner may need prefix creation within an approved scope; a finance publisher principal should not hold ALL across every topic.

### 15.2. Finding static north grants on south topics

If the inventory contains **literal** ACLs:

~~~sql
SELECT
    g.principal_id,
    g.action,
    i.topic_id,
    i.tenant_id
FROM topic_grants AS g
JOIN topic_inventory AS i
  ON g.environment = i.environment
 AND g.pattern_kind = 'literal'
 AND g.resource_pattern = i.topic_id
WHERE g.active = TRUE
  AND g.principal_id LIKE 'svc-%-north'
  AND i.tenant_id <> 'north';
~~~

**This is only a naming heuristic**: having `north` in a principal name is not proof of real tenant ownership. A production detector must join a **workload registry verifying principal–tenant mappings**, cross-tenant sharing policies, and effective grants, never using string suffixes as a security boundary.

### 15.3. SQL does not replace broker enforcement

Even with a clean inventory, a Kafka superuser or an IAM role with wildcards outside the inventory can still receive PERMIT. You must:

- Collect effective permissions from the **real broker/IAM source**.
- Compare policy inventory against live config to detect drift.
- Run **negative tests with unprivileged principals** to verify.
- Monitor cache/propagation lag after revocation.
- Cross-check ACLs across **topics, consumer groups, transactional IDs, and cluster/resource policies** as required by operations.

### 15.4. Separate management queries from private payload access

Security reviewers may need to inspect **ACL metadata** to spot over-grants without reading **payment payloads**. Use separate service principals and RBAC for audit/management; never require READ ALL across business topics just to export a permissions table.

## 16. ACL changes: consistency, caching, and revocation timing

Granted or revoked permissions may not take effect simultaneously across every broker node, gateway, producer connection, or token cache.

Example:

~~~text
t0  svc-analytics-north has READ on north.orders.
t1  Admin revokes the grant.
t2  Stale broker/gateway cache still allows several fetches.
t3  Consumer receives additional data before session expiry/reconnect.
~~~

Define a **revocation SLA** matching the broker and deployment reality. Never assume “removing an ACL immediately revokes all data already buffered.”

Options include:

- Checking policy/ACL epoch versions if supported by the broker/gateway.
- Shortening authorization cache TTLs according to risk level.
- Actively terminating connections/sessions on revocation when necessary and supported.
- Event-driven invalidation, retries, reconciliation, and propagation checks.
- Rotating/revoking workload credentials when a service leaves scope or is compromised.
- Shortening retention or separating sensitive topics if broad historical reads by consumers are unacceptable.

### 16.1. TOCTOU when changing tenant/topic mappings

Suppose a service is allowed to Write to topic north; the resource mapping moves to south after the application pre-check but before the broker publish. Application checks are insufficient if broker ACLs use wildcards.

Ensure **topic registry revisions**, broker enforcement, and permission-change policies during tenant/topic migrations. For cross-cluster mirroring or dual-writes, evaluate destination topics/clusters as well—never carry over PERMIT from the source automatically.

### 16.2. ACL administration cannot be self-authorized from the data plane

A principal with only Publish must not be able to **grant itself ACLs** or alter namespaces/retention to open Read. Control-plane operations require separate approval/audit workflows, potentially enforcing Separation of Duties across **policy authors, reviewers, and publishers**.

## 17. Auditing decisions, broker enforcement, and business outcomes

A broker connection can authenticate successfully yet be DENIED on publish. A producer allowed to Write may still hit a network timeout. A consumer allowed to Read may still be denied by business policy from creating a side effect.

Audits must distinguish:

| Layer | Question |
| --- | --- |
| **Authentication** | Which user/workload connected with verified credentials? |
| **Authorization decision** | Was the principal permitted the operation on topic/group/cluster? |
| **Broker enforcement outcome** | Did the broker block or allow the operation? |
| **Delivery outcome** | Was the message durably acknowledged, fetched, or acked? |
| **Business authorization** | Was the event allowed to trigger a business action? |
| **Business execution outcome** | Did the database transaction commit, roll back, or conflict? |
| **Revocation state** | Which ACL/policy revision was effective at decision time? |

### 17.1. Sample audit: cross-tenant producer blocked

~~~json
{
  "eventId": "audit-topic-771",
  "requestId": "req-417",
  "timestamp": "2026-11-28T10:20:00Z",
  "principalId": "svc-orders-north",
  "operation": "topic.publish",
  "resourceType": "topic",
  "topic": "tenant.south.orders.events",
  "principalTenantId": "north",
  "resourceTenantId": "south",
  "cluster": "prod-messaging",
  "policyVersion": "topic-policy-v7",
  "decision": "DENY",
  "reasonCode": "TENANT_SCOPE_MISMATCH",
  "enforcementOutcome": "blocked",
  "deliveryOutcome": "not_attempted"
}
~~~

Because the audit sample contains topic/tenant metadata, audit read access must be restricted. Normal users should not implicitly learn that a payments topic exists in another tenant.

### 17.2. Auditing outbox state separately from publish state

~~~json
{
  "eventId": "order-event-991",
  "actorUserReference": "usr-an",
  "producerPrincipalId": "svc-orders-north",
  "businessAction": "order.create",
  "businessResourceId": "order-81",
  "topic": "tenant.north.orders.events",
  "tenantId": "north",
  "businessAuthorization": "PERMIT",
  "businessTransaction": "committed",
  "outboxState": "persisted",
  "brokerPublishState": "pending"
}
~~~

**Outbox persisted does not mean the broker accepted/persisted the message.** The relay must log the result after receiving the proper acknowledgment; retries require deduplication/idempotency per the chosen model.

### 17.3. Do not log secrets

Do not write **SASL passwords, OAuth access tokens, private keys, decrypted KMS data keys, or raw payment PII** to logs just to debug permissions. Headers and message bodies may hold sensitive data or log-injection payloads. Prefer structured audits with principal, action, topic/tenant reference, policy version, decision, safe reason code, and outcome.

### 17.4. Monitoring and drift

| Metric | Meaning |
| --- | --- |
| broker_topic_publish_denied_total | Producer blocked from writing |
| broker_topic_read_denied_total | Consumer blocked from reading |
| broker_topic_manage_denied_total | Unauthorized control-plane attempt |
| broker_topic_cross_tenant_denied_total | Cross-tenant access attempt |
| broker_topic_wildcard_grants_total | Wildcard/prefix grants needing review |
| broker_topic_acl_drift_total | Policy inventory differs from broker config |
| broker_topic_unowned_total | Topic missing owner/classification |
| broker_topic_authz_indeterminate_total | Identity/PDP/PIP insufficient to decide |
| broker_acl_propagation_lag_seconds | ACL revocation propagation delay |
| broker_group_access_denied_total | Group join/offset access blocked |
| broker_dlq_replay_denied_total | Out-of-scope replay |
| broker_unexpected_subscription_total | Unexpected subscription |
| consumer_event_provenance_invalid_total | Untrusted event source |
| consumer_business_authz_denied_total | Message Read succeeded but business action DENIED |
| consumer_duplicate_event_total | Duplicate events |
| broker_enforcement_mismatch_total | Decision DENY yet operation succeeded |

Do not put individual `principalId`, `eventId`, or `topicId` values in high-cardinality metric labels. Details belong in strictly access-controlled audits.

## 18. Commonly overlooked paths in topic authorization

### 18.1. Connectors, CDC, and sinks

A Kafka Connect/CDC/bridge can read a database and publish to a topic, or consume a topic and push to object storage, a warehouse, or an HTTP endpoint.

~~~text
Source:
  does the connector have Read/Write on the right topic/source?
Destination:
  does the connector have permission to send to that target cluster,
  tenant, bucket, or endpoint?
~~~

If source topic Read ACLs are tight yet the connector is permitted to export to a public bucket, data can still leak. You need **destination IAM, approved routing, connector config permissions, secret handling, and auditing**, not source ACLs alone.

### 18.2. Mirroring and multi-region

When mirroring from cluster A to B, destination Read permissions may differ. Inspect:

- Identities/permissions of replication workers at both source and destination.
- Mappings of topics, tenants, environments, and classifications.
- ACL/policy propagation or translation—never assume they match automatically.
- Retention, encryption, KMS, data residency, and historical access rules.
- Negative tests at the destination after mirroring.

Proper ACLs on a source broker cannot compensate for wildcard ACLs at the destination.

### 18.3. Schema registry, metadata, and decryption

**Topic Read, `schema.read`, and `kms.decrypt`** are separate permissions. A consumer with broker Read but lacking the key cannot read plaintext, yet it can still see metadata, message sizes, and timestamps. Conversely, having KMS decrypt does not grant Subscribe permission.

Schema registry access can expose sensitive field names or event types. Schema modification permissions can also break compatibility or alter how consumers parse payloads.

### 18.4. Request–reply subjects

In request–reply, callers may supply a **reply-to destination**. If a worker sends sensitive data to any reply topic chosen by the caller, an attacker can subscribe there and receive out-of-scope data.

Verify **reply destination, actor, tenant, correlation ID, allowed subjects/queues, and payload classification**. Never trust reply-to headers from unauthenticated sources.

### 18.5. Bulk publishing and tooling

An admin script using a superuser to replay messages can bypass normal principal ACLs. A batch publisher that checks only the first topic and sends remaining messages to another topic can create cross-tenant publishes.

Each destination/action requires authorization or a fully approved scoped manifest. Enforce quotas, idempotency, approvals, expirations, and audits for production migrations/replays.

### 18.6. Do not trust roles or tenants in event headers

~~~json
{
  "headers": {
    "tenantId": "north",
    "actorRole": "finance_admin",
    "authorized": "true"
  },
  "body": {
    "paymentId": "pay-81",
    "action": "payment.release"
  }
}
~~~

A compromised producer can populate these fields. Consumers must never treat **`authorized=true`** or **`actorRole=finance_admin`** as a PDP result.

If an event carries **authorization evidence**, that evidence must have issuer/integrity, action-resource-tenant scope, expiration, revocability, and clear semantics. For sensitive workflows, the consumer may need to **reauthorize** against current data.

## 19. Handling DENY, broker errors, and safe retries

| State | Meaning | Handling |
| --- | --- | --- |
| Missing valid credentials | Authentication failure | Do not connect/execute |
| Producer lacks Topic Write | Authorization DENY | Do not publish |
| Consumer lacks Topic Read or Group right | Authorization DENY | Do not return payload |
| Topic does not exist | Missing | Do not auto-create without Create permission |
| PIP/identity mapping error | INDETERMINATE | Fail closed |
| Authorization plugin outage | Dependency unavailable | Do not open access; alert |
| Credential expired/revoked | Invalid identity/session | Do not use cached privilege past SLA |
| Topic/tenant mapping mismatch | Scope violation | DENY |
| Event fails schema/provenance | Untrusted input | Do not execute side effects |
| Duplicate event | Already processed | Do not repeat business mutation |
| Publish timeout | Delivery unknown | Retry cautiously, keep event ID |
| Outbox committed, relay pending | Delivery pending | Do not report broker publish succeeded |

**Fail closed does not mean immediately dropping messages from the queue.** Consumers can perform bounded retries, hold offsets/unacked messages, or route to a properly protected DLQ per policy. The goal is to execute zero denied actions and create zero duplicate side effects.

### 19.1. Do not leak topology in error messages

A public error like the following is inappropriate if the caller is not allowed to know about the topic:

~~~text
DENY: payments.restricted exists in tenant south,
owner finance-team, missing role decrypt-supervisor.
~~~

Brokers may use protocol-specific error codes. At gateways/APIs exposed to external callers, use a **sanitized error contract** and `requestId`; keep detailed reasons in protected audits.

### 19.2. A publish timeout does not prove the message was not written

A producer may succeed in writing yet miss the ack due to a network timeout. Retries can create duplicates. Use **producer configuration, eventId, outbox, and idempotent consumers** according to your model; never confuse a broker transaction with guaranteeing exactly-once business side effects across multiple databases.

When an ACL is revoked, never retry using another broader-privileged credential to “push it through” without a valid policy migration/delegation.

## 20. Topic authorization testing matrix

Fixture setup:

- Clusters **prod-messaging** and **staging-messaging**.
- Tenants **north** and **south**, each with dedicated orders, payments, and DLQ topics.
- **svc-orders-north** may only Publish north orders.
- **svc-billing-north** may Read north orders via its assigned group and Publish north payments.
- **svc-analytics-south** may only Read south analytics.
- **svc-topic-provisioner** may only Create/Configure per approved manifests.
- **svc-dlq-reprocessor-north** is allowed to Read north DLQ and replay to approved destinations.
- Includes a test shared topic, connector, broker ACL inventory, access tokens/certs, and audits.

### 20.1. Principals and data-plane permissions

| Case | Expected outcome |
| --- | --- |
| svc-orders-north Publishes to right north orders topic | May PERMIT |
| svc-orders-north Reads orders topic itself without grant | DENY |
| svc-orders-north Publishes north payments without grant | DENY |
| svc-orders-north Publishes south orders | DENY |
| svc-orders-north sets x-tenant-id=north while writing south topic | Does not create permission |
| Client spoofs producerPrincipalId in payload | Does not override broker identity |
| Client authenticates successfully but has no topic grant | DENY |
| Client on internal network with wrong principal | No PERMIT from private network alone |
| Staging credential used in production | DENY by environment |
| Workload inactive while token unexpired | Handle within revocation SLA, no unintended grants |
| Producer writes to existing topic with ACL deny | Broker blocks even if app pre-check passed |
| Consumer has Topic Read but lacks required group permissions | Operation using unauthorized group fails |
| Consumer has Group permission but lacks Topic Read | Returns no payloads |
| Consumer switches group ID to another service's group | Blocked by group ACL |
| Consumer attempts to reset/commit another group's offsets | DENY when caller lacks required operation permission |
| Consumer Reads and creates new group to read from earliest | Disclose retention-replay capability per policy |
| Analytics consumer granted unnecessary Read on raw payments | Security review flags over-grant |
| Consumer has Describe but not Read | Returns no payloads |
| Consumer lacking list/describe tries enumerating sensitive topics | Does not leak out-of-scope metadata |

### 20.2. Tenants, wildcards, and policy lifecycle

| Case | Expected outcome |
| --- | --- |
| North principal holds literal Read grant on south topic | Detect cross-tenant and DENY per policy |
| Prefix `tenant.north` accidentally matches `tenant.northwest` | Negative test catches broken segment boundary |
| Wildcard resource `tenant.*` granted Write ALL | Review finding and block if out of policy |
| Grant covers newly created topics under a prefix | Review inheritance, classification, and scope |
| User creates topic matching another tenant's namespace | DENY via provisioning/naming policy |
| Producer lacks Create while broker auto-create is enabled | Must not self-create out-of-scope topics |
| Workload has Create but not Read | Must not read raw payloads |
| Workload has Configure but not Delete | DENY Delete per broker permissions |
| Admin managing only north ACLs tries granting south Read | DENY |
| Policy lacks explicit ACL yet authorizer configured to allow | Negative test catches default fail-open |
| Principal belongs to group/role with indirect Read | Effective grants computed completely |
| Broker superuser principal bypasses ACLs | Restrict, monitor, and test exceptions |
| Broker live ACL differs from manifest | Detect drift |
| Topic lacks owner/classification in registry | Alert and review |
| Permission revoked while consumer stays connected | Measure effective lag and block access within SLA |
| Topic name uses non-standard characters/separators/case | Do not mis-infer mapping/tenant |
| North consumer Reads shared orders containing south records | Recognize broker topic ACL lacks isolation |
| Client filters out south records after broker delivery | Never treat filtering as a security boundary |
| Trusted router splits shared messages into per-tenant topics | Prevents raw cross-tenant delivery |

### 20.3. Consumer business authorization and DLQ

| Case | Expected outcome |
| --- | --- |
| Event contains fake tenantId in body | Consumer verifies provenance and resource tenant |
| Event contains `authorized=true` in headers | Never treated as PDP PERMIT |
| Event contains forged `requestedByUserId=finance_admin` | Grants no business permission |
| Broker-allowed producer emits unauthorized `payment.release` | Application guard/consumer workflow DENYs |
| Consumer receives event from untrusted producer | Rejects processing, audits |
| Consumer receives unsupported schema version | Does not process unknown payload |
| Duplicate event arrives at consumer twice | No repeated side effects |
| Out-of-order aggregate version events arrive | Never overwrite newer state with older state |
| North DLQ Read consumer tries reading south DLQ | DENY |
| Support debug Reads DLQ containing PII without data grant | DENY or show only sanitized diagnostics |
| Replay worker can Read DLQ but not Write destination | Cannot replay |
| Replay worker can Write but lacks required approval | DENY per workflow |
| Old payment event replayed after state changed | No double payment; validate workflow/idempotency |
| Retry pipeline routes message to wrong-tenant topic | Blocked by destination policy |
| Consumer can Read encrypted topic but lacks `kms.decrypt` | Cannot decrypt payload |
| Principal has `schema.read` but lacks broker Read | Cannot consume events |
| Principal has broker Read without required `schema.read` | Does not escalate schema access |
| DLQ error stack leaks secret in diagnostics | Data sanitization test detects leak |
| Has topic Read but lacks historical replay permission per policy | Use dedicated topics/routers; never claim broker Read enforces time limits |

### 20.4. Multi-broker, connectors, and secondary operations

| Case | Expected outcome |
| --- | --- |
| RabbitMQ regex write matches out-of-scope queue/exchange | Negative test detects |
| NATS subject wildcard subscribes across multiple tenants | Negative test detects |
| NATS request/reply destination set by attacker | Block unauthorized reply target |
| Unapproved SNS cross-account subscription | DENY via IAM/resource policy |
| SQS queue policy allows any SNS source to send | Flag overly broad source restriction |
| Connector Reads north topic and sinks to public bucket | Blocked by sink IAM/config approval |
| Mirroring from protected cluster to wildcard-ACL cluster | Detect and block destination misconfiguration |
| Replication worker credential Writes on another cluster | Allow only approved target resources |
| Mirror violates data residency policy | Block per governance and tenant constraints |
| Batch publish API checks first topic, subsequent topics differ | Negative test detects missing per-resource check |
| Legacy admin script uses superuser to bypass ACLs | Mandatory review, approval, and audit |
| Control-plane API hides Delete button while broker principal has Delete | Negative test detects missing enforcement |
| Principal with topic Write tries Altering retention | DENY |
| Principal with topic Write tries granting itself Read ACL | DENY |
| Topic uses random UUID name while broker ACLs are disabled | Do not treat hard-to-guess ID as permission |

### 20.5. Failures, caching, and auditing

| Case | Expected outcome |
| --- | --- |
| Broker/PDP cannot resolve principal mapping | INDETERMINATE, no PERMIT |
| Authorization plugin times out | Fail closed, no protected Write/Read |
| Broker publish times out after persisting message | Do not report guaranteed failure; idempotent retry |
| Outbox committed, relay not yet published | Pending state, audited retry |
| Broker PERMIT but API business DENY | No business event created |
| App pre-check PERMIT but broker DENY | Broker actually blocks |
| Worker with global broker credential processes user event | Does not bypass business authorization |
| ACL recently revoked yet cache still ALLOWs beyond SLA | Test detects stale permission |
| Audit records DENY while broker Write accepted | Enforcement mismatch, investigate |
| Audit contains raw SASL password or raw PII | Test detects secret leak |
| Unauthorized consumer receives payload and self-filters | Test detects broken broker boundary |
| Event accepted by broker lacking producer provenance | Consumer refuses to blindly trust business action |
| New topic opened via prefix ACL after policy change | Reconcile and run negative tests |

**Test suites must use real workload credentials**, running on both the broker data plane and control plane, and verifying **message delivery, denials, metadata, consumer group state, business side effects, and audits**. Unit tests of a topic-name checker alone are insufficient.

### 20.6. Testing by varying one variable

Hold three variables fixed and vary one:

~~~text
principal = svc-billing-north
action = topic.consume
resource = tenant.north.orders.events
context = prod-messaging

1. Change principal to svc-analytics-south -> DENY.
2. Change action to topic.delete -> DENY.
3. Change resource to tenant.south.orders.events -> DENY.
4. Change cluster to staging or another namespace -> DENY.
5. Keep topic, change group ID to an admin group -> DENY.
~~~

For business events:

~~~text
producer broker identity remains valid,
but actorUserId, target paymentId, or tenant is invalid
  -> business consumer/PEP must still DENY side effects.
~~~

## 21. Case study: reading another tenant's topic via a new consumer

**Context:** A SaaS platform processes orders and payments for tenants **atlas** and **nova**.

- **svc-order-atlas** Publishes to **prod.orders.atlas.events**.
- **svc-billing-atlas** Consumes atlas orders and Publishes atlas payments.
- **svc-analytics-atlas** should only Consume summarized data from **prod.analytics.atlas.events**.
- **svc-order-nova** and **svc-billing-nova** have nova's corresponding topics.
- An admin mistakenly granted Read prefix permission **`prod.orders.*`** to svc-analytics-atlas to fix a consumer error.
- Analytics can create a new consumer group and choose **earliest offset**; the broker retains orders events for 14 days.
- Some events include customer addresses and sensitive order metadata.
- The system also uses a shared topic **prod.orders.all.events**, with a **tenantId** field in message headers.
- The analytics client merely filters **`tenantId == atlas`** after receiving events.
- A DLQ stores copies of failed messages from both tenants; DLQ access is open to all developers.
- A connector mirrors orders events to a test cluster where ACLs have not been reviewed.
- A producer has Write permission on **prod.payments.atlas.events**, yet the business API does not verify whether the actor holds **payment.approve**.
- The payment-events worker trusts **`actorRole=admin`** placed in the payload by the producer.
- The topic manager uses a credential with **ALL on `prod.*` topics**.
- The business wants to improve debugging without halting all processing.

**Questions:**

1. What unintended permissions does Read prefix **`prod.orders.*`** grant to svc-analytics-atlas?
2. If analytics learns nova's topic name, does having an unguessable UUID in the topic name solve it?
3. Why does creating a new consumer group and picking earliest offset increase risk?
4. Does client-side filtering on `tenantId` in headers protect nova's events?
5. What should a trusted fan-out/router verify before publishing to analytics-atlas?
6. Why might analytics Read on raw orders be excessive despite reporting needs?
7. How should permissions be reorganized for a DLQ holding messages from two tenants?
8. What permissions must be checked at source and destination when mirroring to the test cluster?
9. Does the topic manager need ALL to create new topics? Which actions should be separated?
10. Does broker PERMIT on Write payments prove a user has `payment.approve`?
11. Should the consumer trust `actorRole=admin` or `tenantId` from the payload?
12. Once the Read prefix is revoked, can you guarantee the consumer lost all previously received data?
13. Why might removing an ACL fail to block all connections immediately?
14. Which audits and metrics are needed to assess the cross-tenant read incident?
15. Which negative tests prove the fix blocks at the broker, not just in the UI?
16. Should metadata viewing permissions be separated from payload reading permissions?
17. If analytics only needs order counts, should customer PII be included in analytics events?
18. When replaying an already-processed payment event, what constraints prevent another financial impact?

**Suggested solutions:**

1. The prefix can cover **prod.orders.nova.events** and future topics matching the prefix; it grants Read across tenants beyond atlas.
2. **No.** Topic names are locators; knowing a valid topic still requires broker ACLs, and unguessability does not fix a wildcard ACL.
3. Read can expose 14 days of retained events; a new group is not forced to start at grant creation time.
4. **No.** The consumer already received raw messages before filtering, so the data leak occurs at the broker boundary.
5. Verify **producer source, topic/tenant mapping, event schema, and data classification**, then emit a **minimized payload** to an analytics-atlas topic with dedicated ACLs.
6. Analytics only needs event summaries, not addresses/PII or operational fields. Use a projection/sanitization topic.
7. Split DLQs by tenant/classification or use a trusted support service with narrow inspect permissions; replays require approval, destination checks, and auditing.
8. Read/connector permissions at the source, Write/ACL/retention/key at the destination, tenant/region policy, data residency, and negative tests on the test cluster.
9. ALL is not needed by default; **Create/Configure/Read/Write/Delete/Manage ACL** are distinct capabilities needing separate scopes/approvals.
10. **No.** The broker protects service principals and topics; API/consumers must still check user/action/resource/context, SoD, and workflow.
11. **No.** Headers/payloads can be forged; require producer provenance, actor identity, and integrity-protected business authorization evidence.
12. **No.** Revoking an ACL does not retract previously read/exported copies; separate data handling, retention, and incident response are needed.
13. Authorization caches, session/connection reuse, or eventual propagation can introduce lag; measure the SLA and revoke credentials/close connections when needed.
14. Principal, operation, topic, tenant, policy version, Read/Subscribe events, group access, broker enforcement, DLQ, and mirror activity; never log raw PII.
15. Use svc-analytics-atlas credentials to attempt Reading nova and the shared raw topic, creating a new group, using wildcard groups, Subscribing/Replaying DLQs, calling CLI/API directly, and verifying real DENYs.
16. **Potentially yes.** Describe/List still expose topic names and classifications/volumes; metadata auditors should not automatically read payloads.
17. **No, if unnecessary.** Apply data minimization via projections stripping PII before analytics consumers receive events.
18. Check event ID, idempotency, current payment state, actor/workflow authorization, transactions, and replay approval.

## 22. Topic authorization design checklist

- [ ] Inventory all broker topics, queues, subscriptions, groups, DLQs, schemas, and key access.
- [ ] Distinguish producer, consumer, gateway, broker admin, and business actor identities.
- [ ] Broker authenticates workloads and enforces topic ACLs/IAM, not merely trusting internal networks.
- [ ] Data-plane Read/Write/Subscribe and control-plane Create/Alter/Delete/Manage ACL are separated.
- [ ] Never assume consumers need Write or producers need Read.
- [ ] Group, transactional ID, namespace, stream, schema registry, and KMS resources are checked when operations touch them.
- [ ] Topic/tenant/env names are mapped from authoritative sources; never trust `tenantId` from message headers.
- [ ] Broker deny-by-default/authorizer/superuser settings are verified with negative tests.
- [ ] Principal/service identities hold narrow grants scoped by topic, tenant, environment, and expiration.
- [ ] Wildcard/prefix/regex patterns are reviewed for segment boundaries and future-topic rights.
- [ ] Topic create/auto-create and naming are controlled to prevent namespace squatting.
- [ ] Shared topics across tenants do not rely on client-side filtering as a security boundary.
- [ ] Classify event data; separate topics/streams, trusted routers, and projections as needed to protect tenants.
- [ ] Minimize data before analytics/support receive messages, especially PII and financial data.
- [ ] API authorizes user business actions before creating business events.
- [ ] Consumers do not treat `authorized=true`, roles, or self-declared tenants in event headers/payloads as permission proof.
- [ ] Event provenance/integrity, schema, business state, and idempotency are checked before side effects.
- [ ] Outbox/publish/consume/business commit are tracked with separate outcomes.
- [ ] DLQs, retries, and replays have dedicated ACLs, destination scopes, audits, and approval workflows.
- [ ] Replay/offset resets and consumer groups are protected against historical reads or disrupting progress.
- [ ] Connectors, CDC, cross-account subscriptions, mirrors, and sinks are checked on both source and destination.
- [ ] Transport, at-rest, and message-level encryption with least-privilege KMS are applied as needed.
- [ ] Retention and revocation SLAs align with classification; never promise retracting already-received copies.
- [ ] ACL inventory is reconciled against effective broker/IAM permissions, including group grants and superusers.
- [ ] Policy administration requires review/approval; principals cannot self-grant out-of-scope ACLs.
- [ ] DENY/INDETERMINATE/PDP outages never cause publish/read/management fail-open.
- [ ] Audits record principal, action, resource, tenant, policy version, decision, enforcement, and execution outcome.
- [ ] Tests use real workload credentials, probing unauthorized topic Read/Write, groups, DLQs, namespaces, cross-tenant, and stale caches.
- [ ] Rate limiting/monitoring complement authorization without replacing it.

## Key takeaways

**Topic authorization is principal–action–resource–context authorization at the broker or trusted gateway boundary**, not merely checking a clean or hard-to-guess topic name. Producers need exact **publish** permissions, consumers need exact **read/subscribe and dependent-resource** permissions, while **create/delete/alter/ACL management** must be separately restricted. **Wildcards, shared topics, group offsets, DLQs, replays, connectors, and mirroring** can expand read or write access across tenants if policies are incomplete. More importantly, **broker PERMIT does not replace user and resource business authorization**: consumers must verify event origin, tenant, schema, business permissions, and transactions before side effects. Use **deny by default/fail closed, dedicated workload identities, reviewed policy-as-code, data minimization, auditing, and negative testing against real brokers** to protect every messaging and event path.
