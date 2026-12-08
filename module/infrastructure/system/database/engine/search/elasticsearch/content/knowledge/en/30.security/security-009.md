# Sensitive Data Masking, Retention, and Compliance Requirements

## 1. Objectives and Scope

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, Elasticsearch can store logs, metrics, events, customer profiles, support contents, and business data. Many documents contain personally identifiable information (PII), financial records, account identifiers, network addresses, or operational secrets. Such data must be collected purposefully, protected by role, retained for an appropriate period, and deleted once a valid need expires.

Three groups of techniques are often confused:

- **Data redaction/removal at ingest**: transforming or deleting sensitive values before a document is indexed. Examples include `redact`, `remove`, or application-layer tokenization.
- **Read access restrictions**: Field-level security (FLS) and document-level security (DLS) limit which fields/documents a role can read.
- **Retention and deletion**: Index Lifecycle Management (ILM), data stream lifecycles, and Snapshot Lifecycle Management (SLM) govern how long indices, data streams, and snapshots are kept.

These layers complement one another. A role unable to read a field does not mean the field was removed from `_source`; deleting an index does not mean every snapshot or export disappeared; a redaction pipeline does not replace access restrictions and data encryption.

This lesson uses a customer support system as an example. Incoming events may contain emails, IPs, and ticket text. The system must keep enough information for incident analysis, while only a small group can read customer identities. Logs are kept for a fixed timeframe, whereas snapshots and audit logs have separate retentions.

After this lesson, learners can:

1. Classify sensitive data and identify which fields truly need to be stored.
2. Distinguish redaction, masking, tokenization, pseudonymization, encryption, and FLS/DLS.
3. Build an ingest pipeline to redact sensitive text fields and remove unnecessary fields.
4. Test pipelines with the Simulate API before attaching them to index templates.
5. Create read-only roles with FLS/DLS and check the risk of broad permissions from multiple roles.
6. Configure retention for indices/data streams using ILM or data stream lifecycles.
7. Manage snapshot retention independently from index retention.
8. Handle deletion requests and verify remaining copies.
9. Protect data with least privilege, TLS, encryption at rest, keystore, and audit logging.
10. Prepare a technical checklist supporting compliance and auditing processes.

## 2. Classifying Data Before Indexing

### 2.1. Identifying Data Categories

Do not start by enabling a processor on every field. First, create a data inventory and define intended uses:

| Category | Examples | Risk | Common Handling |
| --- | --- | --- | --- |
| Direct identifiers | Full name, email, phone number, ID numbers | Identifies an individual | Do not collect if unnecessary; redact, remove, or store in access-restricted indices. |
| Indirect identifiers | IP, device ID, session ID, location | Can be linked to a user or device | Reduce granularity, shorten retention, or pseudonymize. |
| Business data | Ticket ID, order status, error type | Can reveal customer activity | Scope by tenant/group and purpose. |
| Authentication secrets | Passwords, tokens, API keys, session secrets | Can grant system access | Never index; strip from logs and store in secret managers/keystores. |
| Financial/health data | Account numbers, transactions, medical records | Severe impact if leaked | Isolate data zones, encrypt, enforce strict access control and clear retention. |
| Operational data | Stack traces, request bodies, audit events | May accidentally contain PII or secrets | Scrub before indexing; restrict readers and set separate retention. |

A single field can belong to multiple categories. For instance, an IP is both technical data and potentially personal data in specific contexts. Classification must reflect purpose, linkability, and organizational policy.

### 2.2. Data Minimization

Index only data required for queries, operations, or approved evidence:

- Never index passwords, bearer tokens, API keys, cookies, or private keys into documents.
- Avoid storing entire request/response bodies if only status, latency, and route are needed.
- Never duplicate sensitive fields into `message`, `event.original`, `labels`, `metadata`, or debug fields.
- If only customer correlation is needed, consider using `customer_ref` instead of email/phone.
- Separate identifying data from analytics data if two user groups hold different permissions.
- Define data owner, purpose, source, storage location, retention, and deletion process.

Never treat naming a field `private`, `hidden`, or `secret` as a security measure. Elasticsearch does not infer sensitivity from field names.

### 2.3. Designing a Two-Zone Data Layout

A useful pattern separates a tightly restricted raw zone from a sanitized analytics zone:

```mermaid
flowchart LR
    A["Application / Partner API"] --> B["Ingest validation"]
    B --> C["Redact / Remove / Tokenize"]
    C --> D["Sanitized data stream"]
    B -. "Only when justified" .-> E["Restricted raw index"]
    D --> F["Analyst role: FLS / DLS"]
    E --> G["Privacy / incident response role"]
    D --> H["Lifecycle retention"]
    E --> I["Shorter, separately approved retention"]
```

If business requirements mandate keeping raw payloads, explicitly define who can read them, why they are needed, how long they are kept, and how they can be deleted by subject/tenant. Never create a raw index merely "in case it might be useful someday."

## 3. Distinguishing Data Masking Techniques

| Technique | Result | Can Original Value Be Recovered? | Role in Elasticsearch |
| --- | --- | --- | --- |
| Redaction | Replaces sensitive parts with placeholders, e.g., `<EMAIL>` | Not from the redacted value | Ingest `redact` processor for string content. |
| Display masking | E.g., showing only the last four card digits | Original value still exists elsewhere | Usually done in applications or pipelines creating display fields. |
| Tokenization | Replaces values with random/stable tokens | Yes, if a protected vault/mapping table exists | Usually done in applications or tokenization services before indexing. |
| Pseudonymization | Replaces identifiers with pseudonyms linkable across events | Can re-link if keys or auxiliary data remain | Creates fields like `customer_ref`; keep keys/mappings outside analytics indices. |
| Anonymization | Transforms data so individuals are no longer reasonably identifiable | Should have no practical re-identification path | Requires assessing re-identification risk; not merely renaming fields. |
| Encryption | Converts values to ciphertext | Yes, with the key | Protects stored/transmitted data; app-level field encryption reduces direct searchability. |
| FLS/DLS | Hides fields/documents from a role during reads | Original data remains in the index | Role-based read access, not data transformation. |

Plain hashing is not automatically anonymization. Email addresses or phone numbers have small value spaces susceptible to dictionary attacks. When stable tokens are needed for joins, prefer HMAC with a secret key managed outside documents; never store keys inside `_source`, public script parameters, or logs. Tokens that link multiple activities may still constitute personal data depending on context.

UI-only masking does not stop users from querying Elasticsearch directly. Conversely, FLS only restricts reads through Elasticsearch permissions and does not erase data from `_source`.

## 4. Redacting Data at Ingest Time

### 4.1. How Does the Redact Processor Work?

The redact processor uses Grok rules to find matching content in a string field and replace matched substrings with placeholders. For instance, an email can become `<EMAILADDRESS>` and an IP `<IP>`. The processor replaces every occurrence matching the configured pattern in the specified field.

Key limitations to understand:

- The processor acts on specified string fields; it does not automatically scan every field in a document.
- Patterns match only described shapes. A regex/Grok pattern cannot guarantee catching every possible formatting of emails, phone numbers, or identifiers.
- Content in other fields, nested objects, attachments, or copies in `event.original` may still contain original values.
- The redact processor is a commercial feature requiring an appropriate license.
- `skip_if_unlicensed: true` makes the processor skip redaction when the license is insufficient. Never use this option if policy mandates redaction before indexing.

For structured data like `customer.email`, removing the field or tokenizing at the application layer is usually preferable. Redact fits unstructured text better, such as `message`, `comment`, or `request_summary`.

### 4.2. Simulating the Pipeline Before Saving

Example ticket containing an email and IP inside message. The pipeline replaces those patterns with placeholders, removes the structured email from the document, and records the applied policy version:

```http
POST /_ingest/pipeline/_simulate?verbose=true
{
  "pipeline": {
    "description": "Redact PII from support events",
    "processors": [
      {
        "redact": {
          "tag": "redact-message-pii",
          "field": "message",
          "patterns": [
            "%{EMAILADDRESS:EMAIL}",
            "%{IP:IP}"
          ],
          "ignore_missing": true,
          "prefix": "<",
          "suffix": ">"
        }
      },
      {
        "remove": {
          "tag": "remove-structured-email",
          "field": "customer.email",
          "ignore_missing": true
        }
      },
      {
        "set": {
          "tag": "mark-redaction-policy",
          "field": "privacy.redaction_policy",
          "value": "support-pii-v1"
        }
      }
    ]
  },
  "docs": [
    {
      "_index": "support-events-lab",
      "_id": "ticket-1001",
      "_source": {
        "ticket_id": "ticket-1001",
        "tenant_id": "tenant-42",
        "customer": {
          "email": "mai@example.com"
        },
        "message": "Please contact mai@example.com from 203.0.113.10 about the failed login."
      }
    }
  ]
}
```

Expected output:

```json
{
  "ticket_id": "ticket-1001",
  "tenant_id": "tenant-42",
  "customer": {},
  "message": "Please contact <EMAIL> from <IP> about the failed login.",
  "privacy": {
    "redaction_policy": "support-pii-v1"
  }
}
```

Placeholder names may vary by pattern and version. Verify your cluster's actual output. The key check is that email/IP disappeared across all fields passed through the pipeline and no raw copy remains in the document.

Because the redact processor requires an appropriate license, check your environment's entitlement before deploying. By default, the processor fails if unlicensed; keep this fail-closed behavior when unredacted data must not be indexed. If unlicensed, perform redaction in the application or a controlled ingestion service with equivalent testing before sending data to Elasticsearch.

### 4.3. Saving the Pipeline and Attaching It to an Index Template

Once simulation meets requirements, save the pipeline:

```http
PUT /_ingest/pipeline/support-pii-redaction-v1
{
  "description": "Redact sensitive support event content before indexing",
  "processors": [
    {
      "redact": {
        "tag": "redact-message-pii",
        "field": "message",
        "patterns": [
          "%{EMAILADDRESS:EMAIL}",
          "%{IP:IP}"
        ],
        "ignore_missing": true,
        "prefix": "<",
        "suffix": ">"
      }
    },
    {
      "remove": {
        "tag": "remove-structured-email",
        "field": "customer.email",
        "ignore_missing": true
      }
    },
    {
      "set": {
        "tag": "mark-redaction-policy",
        "field": "privacy.redaction_policy",
        "value": "support-pii-v1"
      }
    }
  ]
}
```

Attach the pipeline as the data stream's default pipeline via an index template:

```http
PUT /_index_template/support-events-template
{
  "index_patterns": [
    "logs-support-events-*"
  ],
  "priority": 300,
  "data_stream": {},
  "template": {
    "settings": {
      "index.default_pipeline": "support-pii-redaction-v1"
    },
    "mappings": {
      "properties": {
        "ticket_id": {
          "type": "keyword"
        },
        "tenant_id": {
          "type": "keyword"
        },
        "status": {
          "type": "keyword"
        },
        "message": {
          "type": "text"
        },
        "privacy": {
          "properties": {
            "redaction_policy": {
              "type": "keyword"
            }
          }
        },
        "@timestamp": {
          "type": "date"
        }
      }
    }
  }
}
```

Create the new data stream after saving the template:

```http
PUT /_data_stream/logs-support-events-prod
```

Read back the template and pipeline to verify matching reference names. When indexing documents into the data stream, the default pipeline executes before documents are indexed.

### 4.4. Avoiding Data Leakage Paths

Inspect commonly overlooked copies:

- `event.original`, `message`, `error.stack_trace`, or raw request bodies.
- Nested fields such as `customer.email`, `customer.phone`, `user.name`.
- Fields added by enrich or script processors.
- Failure stores, dead-letter indices, and retry queues.
- Audit logs, application logs, APM payloads, and snapshots.
- Older data streams/indices created before the template included the pipeline.

If the pipeline redacts `message` while `event.original` retains the full original message, sensitive data can still leak through the remaining field.

### 4.5. Regression Testing

Create test fixtures for uppercase/lowercase emails, IPv4/IPv6 addresses, multiple occurrences, missing/null fields, Unicode messages, non-matching strings, and structured data in nested objects. Compare `_source` after pipeline execution against expected outputs.

Do not treat one sample pattern as proof that all PII has been stripped. Test realistic data formats and re-check newly added fields whenever upstream schemas change.

## 5. Limiting Read Access with FLS and DLS

### 5.1. Field-Level Security

FLS permits a role to read only granted fields. For instance, analysts can read ticket ID, timestamp, status, and the redacted message, but not email or phone numbers.

```http
POST /_security/role/support_analyst_read
{
  "indices": [
    {
      "names": [
        "logs-support-events-*"
      ],
      "privileges": [
        "read"
      ],
      "field_security": {
        "grant": [
          "@timestamp",
          "ticket_id",
          "tenant_id",
          "message",
          "status",
          "privacy.redaction_policy"
        ]
      }
    }
  ]
}
```

This role allows reading only the listed fields. To exclude specific fields from a broad grant, use `except`:

```json
{
  "field_security": {
    "grant": [
      "*"
    ],
    "except": [
      "customer.email",
      "customer.phone",
      "customer.national_id"
    ]
  }
}
```

To restrict both a field and its multi-fields, exclude both the base field and a wildcard for its multi-fields. For example, exclude `customer.email` and `customer.email.*` if the mapping defines multi-fields. Do not apply FLS to alias fields; protect concrete field names.

### 5.2. Document-Level Security

DLS limits which documents a role can read using a Query DSL filter. For example, staff may view only tickets for tenant `tenant-42`:

```http
POST /_security/role/tenant_42_support_read
{
  "indices": [
    {
      "names": [
        "logs-support-events-*"
      ],
      "privileges": [
        "read"
      ],
      "query": {
        "term": {
          "tenant_id": "tenant-42"
        }
      },
      "field_security": {
        "grant": [
          "@timestamp",
          "ticket_id",
          "tenant_id",
          "message",
          "status",
          "privacy.redaction_policy"
        ]
      }
    }
  ]
}
```

This role combines DLS and FLS: documents must belong to the allowed tenant and only granted fields are returned through document-based read APIs.

### 5.3. Limitations That Must Be Checked

- FLS/DLS is designed for read-only accounts. Never use roles with FLS/DLS to execute write operations.
- If another role grants broad access on the same index without FLS/DLS, combined effective permissions can exceed intended limits.
- Omitting `field_security` allows reading all fields by default; omitting DLS `query` allows reading all documents permitted by index privileges.
- Multiple roles combine additively: FLS is the union of granted fields; DLS is the OR of queries. An unrestricted role can nullify restrictions from another role.
- DLS does not block all inference from aggregations/statistics. Users might learn aggregate details about documents they cannot read directly.
- Multi-fields are stored as independent fields; excluding a parent field does not automatically exclude its multi-fields.
- DLS/FLS is not physical masking. Original values remain in the index and can be read by roles with broader privileges.

For multi-tenant partitioning or data requiring strict isolation, consider separating indices/data streams or clusters along security boundaries rather than relying entirely on DLS/FLS. Review all roles across users, API keys, and service accounts before granting production access.

### 5.4. Testing Permissions per Principal

After creating roles, assign them to a user/service account via your organization's identity management process. Authenticate as that exact principal and verify:

1. Searching documents belonging to the allowed tenant.
2. Searching documents belonging to another tenant returns nothing.
3. GET documents and `_source` omit restricted fields.
4. Aggregations do not leak out-of-scope sensitive counts or terms.
5. The user cannot perform update/bulk writes on FLS/DLS-protected indices.
6. No second role grants broader `read` access that negates restrictions.

Never verify using the `superuser` account, as it does not reflect the analyst's actual permissions.

## 6. Designing Retention for Indices and Data Streams

### 6.1. Defining a Retention Schedule

Retention should stem from purpose, contractual obligations, internal policies, and applicable regulations. No single duration fits every index:

| Data Type | Purpose | Retention Decision Needed |
| --- | --- | --- |
| Security/authentication events | Access and incident investigation | Long enough for detection, investigation, and audits. |
| Application logs | Debugging and reliability | Keep long enough for operations; redact PII before storing. |
| Customer support events | Ticket tracking and service quality | Aligned with ticket/contract lifecycle; separate raw identities if needed. |
| Financial/audit records | Transaction and audit evidence | Per legal/contractual requirements confirmed by relevant teams. |
| Metrics | Trend analysis | Can downsample older data before deletion. |
| Failure stores / dead-letter | Investigate failed ingestion | Separate retention, usually shorter than successfully ingested data. |
| Snapshots | Disaster recovery | Separate retention from indices; account for sensitive data remaining in backups. |

Each policy should document data owner, purpose, retention start point, duration, legal hold exceptions, deletion authority, snapshot policy, and post-deletion verification evidence.

### 6.2. ILM for Indices and Data Streams

Index Lifecycle Management automates rollovers, phase transitions, and deletion of old indices. For data streams, ILM manages backing indices according to the policy attached in the index template.

ILM exists in versioned Elastic Stack, not in Elasticsearch Serverless. On Serverless, use data stream lifecycles or the lifecycle mechanism supported by the deployment.

Example policy retaining security/support events for 365 days after rollover:

```http
PUT /_ilm/policy/support-events-365d
{
  "policy": {
    "phases": {
      "hot": {
        "actions": {
          "rollover": {
            "max_primary_shard_size": "30gb",
            "max_age": "30d"
          }
        }
      },
      "delete": {
        "min_age": "365d",
        "actions": {
          "delete": {}
        }
      }
    }
  }
}
```

In the data stream's index template, include the ILM policy in settings:

```json
{
  "settings": {
    "index.default_pipeline": "support-pii-redaction-v1",
    "index.lifecycle.name": "support-events-365d"
  }
}
```

The snippet above shows the settings section needed in the template created in section 4.3; when updating an index template, resubmit the full template definition including index patterns, data_stream, mappings, and settings. Policy names must match the created policy.

Inspect policy and backing index status:

```http
GET /_ilm/policy/support-events-365d
GET /logs-support-events-prod/_ilm/explain
```

Important notes:

- In policies with rollover, `min_age` of phases after hot is measured from rollover time, not simply index creation time.
- Indices that have not rolled over can have age measured from creation date.
- ILM executes on a background interval; reaching retention age does not mean indices are deleted at that exact second.
- Policies take effect only on indices/data streams attached via index templates or settings.
- Inspect ILM state and action errors; do not assume a policy is active merely because PUT policy succeeded.

### 6.3. Data Stream Lifecycle

Data stream lifecycle is a simpler mechanism for data streams focused on rollover and retention; it does not manage standalone indices. You can configure retention on an existing data stream:

```http
PUT /_data_stream/logs-support-events-prod/_lifecycle
{
  "data_retention": "365d"
}

GET /_data_stream/logs-support-events-prod/_lifecycle
```

Data stream retention represents the minimum time data is retained. Once that duration passes, Elasticsearch is permitted to delete backing indices during a subsequent lifecycle run; it does not guarantee deletion the exact moment retention expires.

If a stream has neither its own data retention nor global default/max retention, data may be retained indefinitely. Data stream lifecycle applies only to data streams, not standalone indices.

Data stream lifecycle can also accept global default/max retention settings:

```http
PUT /_cluster/settings
{
  "persistent": {
    "data_streams.lifecycle.retention.default": "90d",
    "data_streams.lifecycle.retention.max": "365d"
  }
}
```

`default` applies to data streams without explicit retention; `max` caps maximum retention. Check effective retention rather than looking solely at stream-specific settings.

Choose a single primary lifecycle mechanism per backing index. Avoid overlapping ILM and data stream lifecycle configurations without understanding `index.lifecycle.prefer_ilm` and the active lifecycle owner. Feature availability and APIs vary by version/deployment; check documentation for your exact cluster before deploying.

### 6.4. Retention and Actual Deletion Timing

Retention is typically minimum retention, not an exact deletion timestamp:

- ILM must complete actions in prior phases and wait for the next policy execution cycle.
- Data stream lifecycle relies on the generation time of rolled-over backing indices, ensuring data inside those indices has passed the minimum period.
- Indices may be retained longer if policies fail, shard allocation is blocked, or lifecycle execution is paused.
- Late-arriving data needs special consideration because backing index age does not necessarily match the business timestamp of every document.

For per-document age deletion requirements, do not assume ILM's delete phase deletes individual documents by timestamp field. Design time-partitioned indices, controlled delete-by-query workflows, or another suitable data model.

## 7. Deleting Data and Managing Snapshots

### 7.1. Deleting a Group of Documents

When handling a deletion request by customer reference, you can use Delete by Query:

```http
POST /logs-support-events-prod/_delete_by_query?conflicts=proceed&wait_for_completion=true
{
  "query": {
    "term": {
      "customer_ref": "cust-token-7f3a"
    }
  }
}
```

Use only verified identifiers and narrow target data streams/indices. Inspect the response for `deleted`, `version_conflicts`, `failures`, and processed indices. If executed asynchronously, monitor the task until completion.

Delete by Query operates on a snapshot of the index/data stream taken when the request starts. Documents modified between snapshot acquisition and deletion can produce version conflicts. Never treat HTTP 200 as proof every matching document was deleted; check counts, failures, and run verification queries afterward.

### 7.2. Deleting an Entire Index

When retention calls for removing an entire expired index, ILM's delete phase is the right mechanism. The delete index API can be used for manual administrative cleanup, provided exact index names and data owner approval are confirmed:

```http
DELETE /support-events-archive-2024.01
```

Never use broad wildcards like `DELETE /logs-*` in deletion runbooks. Data streams have a current write backing index with special rules; prefer lifecycle mechanisms or data stream APIs over manually deleting active backing indices.

### 7.3. Deleting Indices Does Not Delete Snapshots

Snapshots are independent copies for backup/restore. Deleting an index or document in the cluster does not automatically remove data from previously taken snapshots. Therefore, during erasure workflows, audit:

- Snapshot repositories and snapshots containing that index/document.
- SLM policies and retention rules.
- Snapshots exported to external storage.
- Data lakes, SIEMs, log archives, downstream indices, and exports.
- Failure stores, dead-letter queues, audit logs, and application backups.
- Copies in test/staging environments or DR clusters.

SLM can automate snapshot creation and deletion by policy:

```http
PUT /_slm/policy/support-security-snapshots
{
  "schedule": "0 30 1 * * ?",
  "name": "<support-security-{now/d}>",
  "repository": "secure-repository",
  "config": {
    "indices": [
      "logs-support-events-*"
    ],
    "include_global_state": false
  },
  "retention": {
    "expire_after": "90d",
    "min_count": 7,
    "max_count": 90
  }
}
```

The repository name is a placeholder; replace it with a registered repository. SLM retention rules apply only to snapshots created by that specific policy. Manually created snapshots or snapshots from other policies must be managed separately.

### 7.4. Handling Legal Holds and Exceptions

Elasticsearch does not automatically track whether documents are under legal hold. Organizations must maintain processes recording holds, owners, scope, start/end dates, and approvers.

When a hold applies:

1. Identify the exact indices/data streams, snapshots, and downstream systems in scope.
2. Temporarily suspend lifecycle deletion within hold scope per approved procedures.
3. Restrict read and modification permissions during the hold.
4. Record audit evidence for placing, modifying, and lifting the hold.
5. When the hold ends, re-evaluate retention and execute overdue deletions.

Never delete or alter snapshot repository files manually to manage holds. Use supported Snapshot/SLM APIs and backup procedures.

### 7.5. Post-Deletion Verification

A complete erasure record should include:

- Verified request ID and subject/tenant.
- Query identifying the exact documents/indices to delete.
- Delete API response and list of failures/conflicts.
- Verification query proving no matching data remains online.
- Reconciliation of snapshot/backup retention and downstream systems.
- Exception approval records if data temporarily remains in cyclic backups.

Delete operations in Elasticsearch do not guarantee immediate forensic wiping of every byte on media. Lucene segments, replicas, snapshots, and backups have distinct physical lifecycles. If strict erasure assurances are required, coordinate backup expiration, disk lifecycle, and key management beyond standard delete APIs.

## 8. Protecting Data in Transit and at Rest

### 8.1. TLS for Clients and Node-to-Node

Client applications should connect via HTTPS/TLS to protect data moving between applications and Elasticsearch. Node-to-node transport is a critical communication channel; Elasticsearch uses TLS/mTLS to authenticate and encrypt inter-node traffic in standard current security configurations.

Verify:

- HTTP TLS is enabled on client endpoints and certificates are valid.
- Certificate SANs/hostnames match endpoints clients call.
- Clients trust the proper CA; never disable certificate verification in production.
- Transport TLS/mTLS protects all cluster nodes.
- Certificate rotation has a schedule, owner, and rollback plan.

Never transmit passwords, API keys, or personal data over unencrypted HTTP on untrusted networks.

### 8.2. Encryption at Rest

Encryption at rest depends on the deployment model:

| Deployment | Status |
| --- | --- |
| Elastic Cloud Hosted | Encrypted at rest by default; customer-managed keys available depending on service tier. |
| Elastic Cloud Serverless | Encrypted at rest by default with Elastic-managed security. |
| Self-managed | No built-in disk encryption by default; configure host/storage-level encryption such as dm-crypt or equivalent. |
| ECK/ECE | Not encrypted at rest by default; design encryption at the storage infrastructure layer. |

Encryption at rest protects media against unauthorized physical access, but does not prevent authorized Elasticsearch users from reading data via APIs. Authentication, authorization, TLS, key management, and auditing remain essential.

### 8.3. Keystore and Secret Management

Never place passwords, cloud credentials, API keys, or sensitive tokens inside documents, index templates, script sources, pipeline parameters, or regular configuration files.

The Elasticsearch keystore stores secure settings encrypted at rest. Each self-managed node maintains its own keystore; secure settings must be distributed consistently per deployment guidelines. For application secrets, prefer a secret manager/KMS and least-privilege API keys with explicit expirations and rotation.

Never share a superuser API key across multiple applications. Issue per-workload keys, restrict index/cluster privileges, monitor usage, and revoke when no longer needed.

## 9. Audit Logging and Compliance Evidence

### 9.1. What Does Audit Logging Record?

Audit logging can capture events such as:

- Authentication failures and refused connections.
- Authorization decisions, access denied/granted per configuration.
- Security configuration changes, user/role/API key modifications.
- Events supporting investigation of anomalous activity.

Audit logging is disabled by default and available at certain subscription levels. When enabled, logs are written to dedicated audit files on each node. In orchestrated deployments, forward logs to a monitoring deployment; otherwise, logs may remain local to containers/nodes and be hard to inspect centrally.

### 9.2. Enabling Audit Logging

On Elastic Stack 9.5 and later, Elasticsearch audit logging settings are dynamic:

```http
PUT /_cluster/settings
{
  "persistent": {
    "xpack.security.audit.enabled": true
  }
}
```

On version 9.4 and earlier, set `xpack.security.audit.enabled: true` in `elasticsearch.yml` on every node and perform a rolling restart per version guidance.

Forward audit logs to a dedicated monitoring/security system with separate access controls and retention. Never leave logs solely on a single node, which could be lost in the very incident being investigated.

### 9.3. Protecting Audit Logs Themselves

Audit logs can reveal usernames, IPs, index names, request metadata, and access patterns. Therefore:

- Allow only security/audit teams to read audit indices or log archives.
- Do not log request bodies without assessing PII/secret exposure risks.
- Filter event types by use case; enabling every event can generate massive volumes.
- Correlate request IDs across multiple nodes to trace a single client request.
- Set separate retention and snapshot policies for audit logs.
- Monitor log shipping failures, disk usage, and audit gaps.

Audit logs alone do not prove compliance. They provide technical evidence; the organization still needs policies, access reviews, periodic audits, and incident response processes.

## 10. Mapping Compliance Requirements to Technical Controls

Elasticsearch provides technical mechanisms to support data protection, but does not determine legal bases, processing purposes, mandatory retention periods, or notification obligations. Those requirements depend on jurisdiction, industry, contracts, and the organization's data processing role. Have legal/privacy/security teams confirm applicable obligations.

| Governance Requirement | Data Control | Elasticsearch/Infrastructure Mechanism | Evidence to Retain |
| --- | --- | --- | --- |
| Purpose limitation | Index only fields serving approved purposes | Data minimization, ingest pipelines, schema reviews | Data inventory, field owners, pipeline versions |
| Access control | Only authorized people/apps can read | Native users/roles, API keys, index privileges, FLS/DLS | Role reviews, API key inventory, audit events |
| Confidentiality | Protect in transit and at rest | HTTPS/TLS, transport mTLS, disk encryption, keystore | TLS/certificate inventory, KMS/keystore procedures |
| Retention limitation | Keep no longer than approved duration | ILM, data stream lifecycle, SLM | Policies, effective retention, lifecycle explain, SLM history |
| Erasure | Delete exact subject and scope | Delete by Query, delete index, snapshot expiration, downstream deletion | Request ID, query, delete response, verification evidence |
| Accountability | Trace critical actions | Audit logging, monitoring, incident logs | Audit log archive, retention, access reviews |
| Data residency | Data stays in approved regions/zones | Deployment region, repository location, network policies | Region inventory, repository location, transfer assessments |
| Incident response | Detect and investigate anomalous access | Audit logs, alerting, snapshot/restore, access revocation | Incident timeline, affected indices, remediation records |

### 10.1. Managing Data Residency and Data Flows

Inspect not just the Elasticsearch cluster, but every destination data may reach:

- Cloud region/account hosting the cluster.
- Snapshot repositories and backup regions.
- Monitoring deployments receiving audit/diagnostic logs.
- SIEMs, data lakes, observability platforms, and export systems.
- Cross-cluster search/replication and remote clusters.
- Vendors, subprocessors, and external inference/enrichment services.

A cluster hosted in the right region can still send data elsewhere through snapshot repositories, remote clusters, or log shipping. Build data-flow diagrams and verify destination endpoints.

### 10.2. Periodic Reviews

Organizations should periodically:

1. Review users, roles, API keys, and service accounts.
2. Confirm new fields have not accidentally introduced PII into analyst-accessible indices.
3. Verify pipelines remain attached to new templates/data streams.
4. Inspect ILM/DLM/SLM policies and any stuck indices.
5. Check audit log shipping and read permissions on audit archives.
6. Test snapshot restores and verify post-restore deletion workflows.
7. Review data residency, KMS keys, certificate expirations, and secret rotation.

## 11. Capstone Lab: Protecting Support Events

This lab uses a test cluster and dedicated data stream. Never send real customer data into the examples.

### Step 1 — Create Lifecycle Policy

Create the ILM policy from section 6.2 with 365-day retention after rollover. Ensure the data stream's index template references both the default pipeline and the lifecycle policy.

### Step 2 — Create the Data Stream and Index a Sample Event

```http
PUT /_data_stream/logs-support-events-lab

POST /logs-support-events-lab/_doc
{
  "@timestamp": "2026-11-29T10:00:00Z",
  "ticket_id": "ticket-lab-001",
  "tenant_id": "tenant-42",
  "customer": {
    "email": "demo@example.com"
  },
  "message": "Please contact demo@example.com from 203.0.113.10.",
  "status": "open"
}
```

The template must match the `logs-support-events-*` index pattern. When the template exists before the data stream, the default pipeline redacts message and removes customer.email before indexing. Use GET document to confirm `_source` was sanitized.

### Step 3 — Create Analyst Role

Create a read-only role with FLS/DLS as shown in section 5. Log in as the assigned principal and verify:

- Only documents for the permitted tenant are returned.
- `customer.email` does not appear in `_source`.
- Message no longer contains the original email/IP.
- The role cannot write or update documents.
- No other roles grant broader unintended permissions.

### Step 4 — Verify Lifecycle

```http
GET /_ilm/policy/support-events-365d
GET /logs-support-events-lab/_ilm/explain
GET /_data_stream/logs-support-events-lab
```

Confirm the backing index is actively managed by the lifecycle policy. If using data stream lifecycle instead of ILM, verify effective retention via the corresponding lifecycle API.

### Step 5 — Verify Auditing and Backups

Confirm audit logging is enabled per your cluster's version/license and logs forward to protected storage. Check that the SLM policy creates snapshots in the registered repository and snapshot retention does not exceed approved requirements.

### Step 6 — Simulate a Deletion Request

In the lab, use a dummy customer reference to run Delete by Query:

```http
POST /logs-support-events-lab/_delete_by_query?wait_for_completion=true
{
  "query": {
    "term": {
      "ticket_id": "ticket-lab-001"
    }
  }
}

GET /logs-support-events-lab/_search
{
  "query": {
    "term": {
      "ticket_id": "ticket-lab-001"
    }
  }
}
```

Verify no matching documents remain in the data stream, record the response, and check snapshot retention. If snapshots were taken prior to deletion, data may persist inside snapshots until snapshots expire or are handled per backup policy.

### Step 7 — Record Evidence

Create a test record containing:

- Applied data stream and lifecycle policy.
- Pipeline name/version and simulation output.
- Created roles and test principal.
- Audit events related to role/pipeline changes.
- Delete response and verification query results.
- Snapshot IDs and expiration dates per SLM.

Never include real PII or secrets inside test evidence.

## 12. Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| PII still appears in search results | Pipeline redacts only one field; raw copies remain in `event.original`, nested fields, or older indices | Inspect full `_source`, pipeline order, templates, and backing indices. |
| Redact processor fails when creating pipeline | License does not support it or Grok pattern is invalid | Check license, pattern, and simulation; use app-side redaction if unlicensed. |
| Pipeline runs without redacting field | Field missing/null, wrong field path, or skipped by `if` condition | Check input document, field path, and verbose simulation. |
| Some emails/IPs slip through | Pattern misses real formats or text resides in another field | Expand fixtures, custom patterns, and schema reviews; never assume one pattern catches all PII. |
| Analysts still read sensitive fields | Another role grants broad access, wrong FLS field name, or unexcluded multi-fields | Inspect all roles, field names, aliases, and multi-fields; test with real principals. |
| DLS still returns other tenants' data | Another role lacks DLS or DLS query uses wrong field | Inspect OR role combination, mappings, and query; consider per-tenant indices. |
| Document-restricted users still infer data | Aggregations/statistics reveal aggregate details | Restrict aggregations, use separate indices for stronger boundaries. |
| ILM does not delete indices | Policy not attached to template/index, rollover never occurred, or phase action failed | Inspect `_ilm/explain`, policy, and lifecycle execution. |
| Data stream keeps data longer than expected | Retention is minimum retention; background execution or global settings govern effective retention | Check lifecycle API, effective retention, generation time, and execution status. |
| Deleted documents still exist in backups | Snapshots were captured prior to deletion | Review SLM policy, snapshot repositories, and downstream backups. |
| Delete by Query leaves documents behind | Version conflicts, failures, or query misses some indices | Inspect response/task, refine query, re-run safely, and re-verify. |
| Audit logs have no data | Auditing disabled, unsupported subscription, or logs not shipped | Verify entitlement, per-node settings, and monitoring/log forwarding. |
| Audit logs contain unwanted PII | Request bodies/metadata logged or upstream emits raw data | Review audit event settings, filter events, and apply separate retention/access controls. |
| Snapshot retention ignores manual snapshots | SLM retention applies only to snapshots created by that policy | Manage manual snapshots separately and inspect repository inventories. |
| Secrets appear in config files/logs | Secrets placed in regular settings or debug output | Move to keystore/secret manager, rotate exposed secrets, and audit logs/history. |

### 12.1. Checking the Pipeline Attached to a Data Stream

```http
GET /_ingest/pipeline/support-pii-redaction-v1
GET /_index_template/support-events-template
GET /_data_stream/logs-support-events-lab
```

Confirm the template specifies the right default pipeline, lifecycle policy, and mappings. Backing indices created before template changes do not automatically inherit all new settings; plan appropriate migration/rollover.

### 12.2. Checking ILM Status

```http
GET /_ilm/status
GET /logs-support-events-lab/_ilm/explain
GET /_cluster/settings?flat_settings=true&include_defaults=true
```

Inspect current steps/actions and policy errors. Never manually delete a lifecycle-managed backing index just to bypass a failing action.

### 12.3. Checking Data Stream Retention

```http
GET /_data_stream/logs-support-events-lab/_lifecycle
GET /_cluster/settings?flat_settings=true&include_defaults=true
```

Compare stream-specific data retention against global default/max retention. If the stream is managed by ILM, inspect ILM explain instead of assuming data stream lifecycle is in control.

## 13. Pre-Production Checklist

### Data Inventory and Minimization

1. Have PII, secrets, and sensitive fields been inventoried?
2. Does each field have a clear purpose, owner, and retention duration?
3. Can fields be dropped or reduced in granularity at the source?
4. Do raw payloads remain in message, event.original, failure stores, or downstream systems?
5. Are raw/restricted data separated from analytics data where needed?

### Redaction and Tokenization

1. Has the pipeline been simulated against realistic fixtures?
2. Do patterns cover accepted formats?
3. Have nested fields, null/missing fields, and multi-field copies been checked?
4. Is the redact processor license verified?
5. Is skip_if_unlicensed absent where mandatory controls must not be skipped?
6. Have you verified raw events do not persist in other fields?
7. Are tokenization keys/mappings managed outside documents?

### Access Control

1. Do roles use exact index/data stream patterns and minimal privileges?
2. Have FLS/DLS been tested using real principals?
3. Have combined permissions across all roles/API keys been checked?
4. Do multi-fields, aliases, aggregations, or metadata create unintended access paths?
5. Do FLS/DLS accounts perform read operations only?
6. Do tenant boundaries require separate indices/clusters instead of DLS alone?

### Retention, Deletion, and Backups

1. Is the ILM or data stream lifecycle owner clearly identified?
2. Does effective retention match approved schedules?
3. Have late-arriving data, rollover, and generation times been accounted for?
4. Do failure stores, audit logs, and snapshots have separate retention?
5. Do delete requests capture queries, responses, and verification evidence?
6. Does SLM manage policy snapshots and are manual snapshots handled separately?
7. Do legal holds have placement/removal workflows and approvers?
8. Do restore tests verify retention and deletion obligations?

### Security and Auditing

1. Have HTTP TLS and transport TLS/mTLS been verified?
2. Does encryption at rest match the deployment model?
3. Are secrets in keystores/KMS rather than documents or logs?
4. Do API keys/service accounts follow least privilege and rotation?
5. Is audit logging enabled, shipped, and protected?
6. Do audit logs have separate retention and read access controls?
7. Do regions, snapshot repositories, and downstream destinations meet data residency rules?

## 14. Practice Exercises

1. **Data inventory:** classify 15 fields of a support event into PII, secrets, business data, and operational metadata; state which fields should not be indexed.
2. **Redaction:** build a pipeline redacting emails/IPs in message, removing structured emails, and simulate with at least 8 fixtures.
3. **Pattern coverage:** create test cases for uppercase emails, IPv4/IPv6, Unicode strings, missing fields, and multiple matches; identify cases patterns miss.
4. **Pseudonymization:** design customer_ref using application-layer HMAC; explain why plain SHA-256 of an email is insufficiently secure.
5. **FLS:** create a role reading only ticket_id, timestamp, status, and message; confirm email/phone do not appear.
6. **DLS:** restrict analysts by tenant_id; assign an extra broad role to observe additive merging and explain the risk.
7. **ILM:** create a rollover/delete policy and verify min_age is measured from rollover.
8. **Data stream lifecycle:** configure data_retention, inspect effective_retention, and explain why deletion can occur after the minimum period.
9. **Snapshot retention:** create an SLM policy, take a snapshot before deleting documents, and explain why data remains in backups.
10. **Erasure workflow:** simulate a deletion request for customer_ref, store the delete response, and check downstream and snapshot inventories.
11. **Auditing:** enable audit logging in an appropriately licensed environment, forward logs, and write an investigation query for an access_denied event.
12. **Compliance mapping:** build a matrix of purpose, access, retention, erasure, residency, and auditing for a data stream.

**Completion criteria:** learners can distinguish masking from access control, build tested redaction pipelines, configure FLS/DLS without unintended privilege expansion, configure retention across indices/data streams/snapshots, and describe an evidenced deletion workflow.

## 15. Official References

- [Elastic — Redact processor](https://www.elastic.co/docs/reference/ingest-processor/redact-processor)
- [Elastic — Controlling access at the document and field level](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/controlling-access-at-document-field-level)
- [Elastic — Index lifecycle management](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management)
- [Elastic — Index lifecycle management phases and actions](https://www.elastic.co/docs/manage-data/lifecycle/index-lifecycle-management/index-lifecycle)
- [Elastic — Setting retention for Elasticsearch data streams](https://www.elastic.co/docs/manage-data/lifecycle/data-stream/tutorial-data-stream-retention)
- [Elastic — Data stream lifecycle settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/data-stream-lifecycle-settings)
- [Elastic — Delete documents API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-delete-by-query)
- [Elastic — Create, monitor and delete snapshots](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/create-snapshots)
- [Elastic — Encrypt your deployment data](https://www.elastic.co/docs/deploy-manage/security/data-security)
- [Elastic — Secure your settings](https://www.elastic.co/docs/deploy-manage/security/secure-settings)
- [Elastic — Enable audit logging](https://www.elastic.co/docs/deploy-manage/monitor/stack-audit-logging/enabling-audit-logs)
- [Elastic — Elasticsearch audit events](https://www.elastic.co/docs/reference/elasticsearch/elasticsearch-audit-events)

Mechanisms and APIs in this lesson depend on version, deployment type, and subscription. Legal regulations also vary by jurisdiction and industry. Confirm version-accurate documentation, organizational policies, and obligations approved by legal/privacy teams before applying retention or deletion to real data.
