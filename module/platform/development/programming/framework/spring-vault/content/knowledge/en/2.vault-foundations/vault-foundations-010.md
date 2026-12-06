# Audit logs and per-request traces in HashiCorp Vault

When a Java application using **Spring Vault** reads a secret, issues Database credentials, or calls Transit encryption, the operational question is not just *whether the request succeeded or failed*. Security teams also need to know **who made the request**, **when**, **through which authentication method**, **which API path was called**, and **what the outcome was**. HashiCorp Vault provides **audit devices** to record request/response events for investigation, compliance auditing, and anomaly detection.

For example, the `catalog-api` service reads KV v2 at `apps/kv/data/catalog/config`. If Vault returns `403 permission denied`, a proper audit record helps determine which workload token made the call, which endpoint was denied, and when it occurred. However, the audit log is **not a place to view secret plaintext**, nor does it automatically replace Java application logs, metrics, or distributed tracing.

This lesson belongs to the **Vault Foundations** chapter of **Spring Vault**. Understanding auditing connects workload authentication, tokens, ACL policies, KV secrets, leases, Transit, PKI, error handling, monitoring, and integration testing.

## 1. Learning objectives

After this lesson, you can:

1. Explain what Vault's audit log is used for and how it differs from **operational logs**, **metrics**, and **application traces**.
2. Recognize how **audit devices**, **request/response** event pairs, and **request IDs** work.
3. Read key fields such as timestamp, operation, API path, auth/entity, namespace, and error status when they appear in records.
4. Understand the role of **HMAC** in protecting sensitive values, HMAC's limitations, and the risks of raw-data logging configurations.
5. Enable and inspect an audit device **in a Vault lab** without exposing tokens, unseal keys, or secret values.
6. Correlate Vault traces with Java application logs/traces and `VaultTemplate` calls to analyze `403`, `404`, token, or lease errors.
7. Design retention, read access controls, alerts, and tests that verify the system's auditability.

## 2. What is an audit log? How does it differ from server logs and traces?

An **audit log** is a security record of interactions with the Vault API that pass through the auditing mechanism. Vault emits events to enabled audit devices, letting authorized personnel review access and administrative activity. A request typically produces a **request** record and, when processed far enough, a **response** record showing the outcome.

Do not lump every observability source under the label “Vault log”:

| Information source | Question it answers | Examples | Limitations |
|---|---|---|---|
| **Vault audit log** | Who/which task called the Vault API, when, and on which path? | KV read request, Kubernetes login, lease renewal request | Not an end-to-end distributed trace; many values are HMAC-hashed |
| **Vault operational/server log** | What is happening inside Vault's process, storage, HA, seal, or plugins? | Raft errors, backend connection errors, KMS errors | Not intended to exhaustively list every secret access |
| **Vault metrics** | How are error rates, latency, load, and operational health changing? | Request counts, latency, status codes | Aggregated data, not per-request records |
| **Java application logs** | Which business operation called Vault and how was it handled? | Catalog startup needing a secret | Cannot directly see Vault's internal policies/state |
| **Distributed tracing** | Which services did a business request traverse? | HTTP → Catalog → Vault → DB | Does not automatically share Vault's audit request ID |

Auditing helps **trace activity**, yet does not prove every event on external systems was recorded in Vault. For example, once Vault issues a Database credential, subsequent SQL queries run by the application appear in the **database's** logs and audit trail, not in Vault's audit log.

```mermaid
flowchart LR
    U["Business client"] --> A["Java application\nApplication logs / trace ID"]
    A -->|"Vault API + token"| V["Vault API"]
    V --> D["Audit devices\nrequest + response records"]
    V --> E["Auth, ACL, and secrets engines"]
    E --> S["KV / Database / Transit / PKI"]
    D --> L["Protected log store\nSIEM / investigation"]
    A --> O["Application metrics / tracing"]
```

## 3. Audit devices and the request-recording flow

An **audit device** is an output target configured in Vault to receive audit records. Depending on version and supported backends, a device can write to a **file**, **syslog**, or other log transports. Verify specific features of your release, OS, and managed environment rather than assuming every device type is available.

General flow:

1. Java uses a Vault token to call an endpoint, such as `GET /v1/apps/kv/data/catalog/config`.
2. Vault creates/references a **request ID** and sends a request event to the audit stream.
3. Vault authenticates the token, evaluates capabilities, and invokes the secrets engine if the request is valid.
4. Vault records the outcome in a response event if the request reaches the auditable response stage.
5. A log collection pipeline ships records to a controlled central store for correlation and analysis.

```mermaid
sequenceDiagram
    participant J as Java / VaultTemplate
    participant V as Vault API
    participant AD as Audit device
    participant KV as KV v2
    J->>V: GET /v1/apps/kv/data/catalog/config
    V->>AD: Audit request (id, operation, path, auth...)
    V->>KV: Check ACL and read secret if allowed
    KV-->>V: Result or error
    V->>AD: Audit response (same request ID if present)
    V-->>J: HTTP response
```

**A request does not always produce both records.** For instance, errors occurring before the request reaches the audit layer, incomplete TLS handshakes, dropped connections, or audit write failures can leave an incomplete trail. Therefore, never treat a missing response record as definitive proof that Vault did not process any part of the request.

### Should multiple audit devices be enabled?

In critical systems, multiple audit devices can improve logging resilience if one destination fails. However, this is an operational change requiring approval, capacity monitoring, and verified connectivity to log receivers. Vault enforces an audit guarantee: **if all enabled audit devices fail to write when an auditable request arrives, Vault may refuse to process or respond to the request**. Audit output failures can therefore impact **availability**, not just dashboards.

Never enable or disable audit devices on a production cluster just to try out a lesson.

## 4. Structure of an audit record

Vault typically writes audit data in **JSON** format. Fields, formatting, and masking vary by version, request type, auth method, device, and configuration. A **mock** example of a KV v2 read request:

```json
{
  "time": "2026-01-15T10:00:00Z",
  "type": "request",
  "auth": {
    "display_name": "kubernetes-catalog-api",
    "policies": ["catalog-read"],
    "entity_id": "EXAMPLE_ENTITY_ID"
  },
  "request": {
    "id": "EXAMPLE_REQUEST_ID_A",
    "operation": "read",
    "path": "apps/kv/data/catalog/config",
    "remote_address": "192.0.2.10",
    "client_token": "hmac-sha256:EXAMPLE_HASHED_TOKEN"
  }
}
```

This is **not output captured from a real Vault server**. The `EXAMPLE_...` values merely illustrate field placement; they are not valid HMACs or real tokens.

A corresponding response record may look like:

```json
{
  "time": "2026-01-15T10:00:00Z",
  "type": "response",
  "request": {
    "id": "EXAMPLE_REQUEST_ID_A",
    "operation": "read",
    "path": "apps/kv/data/catalog/config"
  },
  "response": {
    "data": {
      "data": {
        "username": "hmac-sha256:EXAMPLE_HASHED_VALUE"
      }
    }
  }
}
```

In real audits, response contents may have more or fewer fields, and some values may be HMAC-hashed, omitted, or absent. **Do not expect audit records to mirror the exact JSON structure received by Spring Vault.**

### Fields to know

| Common field | Meaning | Notes |
|---|---|---|
| `time` | Audit event timestamp | Check timezone, precision, and clock synchronization |
| `type` | `request` or `response` | Used to pair phases of a single request |
| `request.id` | Request ID recorded by Vault | Key correlation handle in audit logs |
| `request.operation` | Logical operation such as `read`, `update`, `list` | Do not infer permissions from HTTP method alone |
| `request.path` | API path processed by Vault | Usually excludes the `/v1/` HTTP prefix |
| `request.remote_address` | Network address observed by Vault | May be a proxy/LB rather than the original client IP |
| `auth.display_name` | Session/identity label if present | Never rely on this name alone as a strict security identifier |
| `auth.policies`, `auth.entity_id` | Contextual policy/Identity metadata | Fields may be absent or formatted differently |
| `response`, `error` | Audited result or error | May be masked depending on request type and device |
| Namespace info | Namespace context when supported | Location and representation vary by release/edition |

**`request.id` is neither a token ID nor a lease ID.** A Vault token is for authentication; a lease ID manages a dynamic secret's lifecycle; a request ID identifies **one API call**. If a request is retried three times, it typically generates separate processing attempts and request IDs even though they belong to one application business operation.

## 5. Request ID: the key to stitching traces together

Suppose there is one successful KV read followed by one failed read:

```text
Request ID: req-example-001
  type=request   operation=read  path=apps/kv/data/catalog/config
  type=response  result=success

Request ID: req-example-002
  type=request   operation=read  path=apps/kv/data/billing/config
  type=response  result=permission denied
```

This is a **conceptual** diagram, not a literal audit schema. In real logs, outcomes are inferred from `response`/`error` contents or version-specific fields rather than a fixed field named `result`.

During an investigation:

1. **Find the request ID** in audit records or in the Vault/API response if exposed by the client and endpoint.
2. **Pair events** sharing that ID within the appropriate log source and time window.
3. Identify the operation, path, auth method/identity, namespace, and associated error.
4. Cross-reference with **timestamps, app instance, deployment, job ID, or trace ID** on the Java side.
5. Conclude the root cause from all relevant logs rather than a single audit line.

Vault **does not automatically use Spring Boot's distributed trace ID as the audit request ID**. To correlate a business request with a Vault request, the application must record non-sensitive markers or use a designed, verified mechanism to capture the request ID from the response/client. Never attach an arbitrary custom header and claim Vault is guaranteed to audit it in every version.

### When the request ID is unavailable from Java

Narrow down the window using:

- UTC timestamps with synchronized clocks across systems.
- Service/instance names and deployment environment.
- Normalized operation and API path or safe aliases.
- HTTP error category, auth role, or non-sensitive identity metadata.
- Routing/load-balancer info in multi-hop networks.

Because repeated requests can share identical timing and paths, this is **evidence-based correlation**, not exact 1:1 matching. Never log plaintext tokens just to “identify requests more accurately.”

## 6. HMAC in audit logs: protects values without making logs harmless

Vault applies **HMAC** to many sensitive fields in audit records through the audit device's protection mechanism. This lets investigators observe structure and correlations without exposing tokens or secret values in plaintext.

Illustrative example:

```text
Values received by application:
  username = demo-user
  password = [secret value, not shown]

In audit records, some fields may appear as:
  username = hmac-sha256:...
  password = hmac-sha256:...
```

### HMAC differs from plain hashing

HMAC uses a **secret key** to produce a keyed digest representing the value. Someone holding only the log file cannot trivially reverse an HMAC back into plaintext. However:

- Data with a small value space or values testable through authorized channels requires extra care; HMAC does not replace log access control.
- Each audit device maintains its own HMAC key context; the same plaintext **does not necessarily yield the same HMAC string across devices**.
- Some metadata and path fields may be logged in readable form to aid investigations.
- HMAC exemption/tuning configurations can cause sensitive fields to appear unmasked depending on features and versions.
- Data can still leak via **application logs, proxies, or HTTP client debug logs**, even when Vault's audit device HMACs it.

Therefore, **audit logs remain sensitive data** requiring encryption at rest, least-privilege access, retention policies, and export/import controls.

### Can an HMAC be compared to check for a specific value?

Vault provides tools/APIs to compute HMACs for a given **audit device** when the caller has appropriate privileges, such as the `vault audit hash` CLI command in supported versions. Investigative comparisons must follow approved procedures: never place **real tokens or passwords** directly on the command line, because shell history and process lists can record them. Prefer **non-sensitive test values** when demonstrating the mechanism.

Never attempt to “decrypt” an HMAC from an audit file; HMAC is **not reversible encryption**.

## 7. What audit logs do not prove

An audit record proves that Vault **observed an API call** under the prevailing auditing conditions. Do not overgeneralize:

| Common misconception | More accurate understanding |
|---|---|
| “No event appears, so the request definitely never happened.” | The request may not have reached the audit layer, logs may still be in transit, the device may have failed, or the pipeline dropped data |
| “A KV read record means the user saw plaintext.” | The record shows only the Vault call and audited outcome; what the application did with the data is separate |
| “Audit responses always include exact HTTP statuses and all fields.” | Schemas, fields, and values vary by endpoint, version, and redaction settings |
| “Vault audit logs show every query run with issued DB credentials.” | Database audits/logs are needed to inspect queries executed outside Vault |
| “HMAC means audit files can be shared publicly.” | Logs still contain organizational metadata, paths, identities, and sensitive traces |
| “No audit record for a health check proves the node is dead.” | Health/status or TLS failures may follow other paths; operational metrics and logs are needed |

Auditing is one pillar of investigation, not an absolute guarantee across all network and backend failure modes.

## 8. Enabling an audit device in a Vault lab

**Perform only on a dedicated Vault lab** with a token holding proper audit admin privileges. In production, enabling/disabling devices, selecting output types, rotation, and log shipping require an approved operational change process.

### 8.1. Inspect existing audit devices

```bash
vault audit list
vault audit list -detailed
```

Returned information depends on configuration and may include the audit device mount name, device type, and appropriately exposed options. **An audit device mount name is not a secrets engine mount** and not a KV path.

### 8.2. Enable file auditing for the lab

Example command run from an admin-privileged Vault CLI session:

```bash
# File path is resolved on the machine/container running Vault,
# not a directory on the laptop running the CLI command.
vault audit enable -path=lab-audit file \
  file_path=/var/log/vault/lab-audit.log
```

Notes:

- `lab-audit` is the **audit device's** name/mount path inside Vault.
- `/var/log/vault/lab-audit.log` lives on the **Vault process's** filesystem and must be writable by Vault with appropriate permissions.
- In containers, ensure proper volumes and filesystem permissions; do not assume the file appears on the CLI host.
- Multi-node/HA environments must design consistent storage paths or log pipelines across **all nodes capable of writing audits**, rather than checking only one node.
- When Vault cannot write audit records to required outputs, requests can be impacted; before enabling, ensure disk space, permissions, and collectors are healthy.

After enabling:

```bash
vault audit list -detailed
```

Do not arbitrarily delete or truncate an audit file actively used by Vault; retention and log rotation must follow supported, tested operational procedures.

### 8.3. Disable the device only when finishing the lab

In an isolated lab environment, with the owner's permission:

```bash
# Use only if you genuinely need to disable the lab-audit device you created.
vault audit disable lab-audit
```

**Never perform this step on production or shared environments.** Disabling auditing drops request recording and compromises compliance and investigations. Disabling a device also does not automatically delete existing log files safely.

## 9. Tracing KV v2 and verifying permissions with audits

Suppose the lab has KV v2 mounted at `apps/kv/`, a dummy secret `catalog/config`, and an active audit device. Catalog's token carries the policy:

```hcl
path "apps/kv/data/catalog/config" {
  capabilities = ["read"]
}
```

The application or CLI reads the secret:

```http
GET /v1/apps/kv/data/catalog/config
X-Vault-Token: <VAULT_TOKEN>
```

In the audit log, an investigator looks for:

- **Logical path:** `apps/kv/data/catalog/config`; the `/v1/` HTTP API prefix is normally absent from ACL paths.
- **Operation:** `read`.
- **Identity:** auth method, entity ID, policies, and permissible token metadata.
- **Timestamp and request ID:** to correlate records.
- **Result:** success or `permission denied`, depending on fields present in the record.

If the application tries to read `apps/kv/data/billing/config` without permission, the request returns `403`. The audit log reveals **the actual path called**, helping pinpoint misconfiguration or overreach. Never “fix” a failed request by granting a wildcard like `apps/kv/data/*`; verify the actual business requirement.

### KV v2 has two API layers to distinguish

| Action | Typical path | Capability |
|---|---|---|
| Read data | `apps/kv/data/catalog/config` | `read` |
| Write new version | `apps/kv/data/catalog/config` | `create` or `update` depending on context |
| List key names | `apps/kv/metadata/catalog` | `list` |
| Read key metadata | `apps/kv/metadata/catalog/config` | `read` |

Audit logs help confirm whether the application actually called `data/` or `metadata/`; this is particularly helpful when the Vault CLI succeeds while `VaultTemplate.read(...)` hits the wrong endpoint.

## 10. Tracing login, tokens, leases, Transit, and PKI

Other operations also leave trails by endpoint and operation type. Depending on audit configuration, you can observe flows such as:

| Activity | Example API path (no `/v1/`) | What to investigate? |
|---|---|---|
| Kubernetes login | `auth/k8s/login` | Which auth role was used, login outcome, workload identity |
| AppRole login | `auth/approle/login` | Which AppRole login occurred, whether it was denied |
| Token renewal | `auth/token/renew-self` | Whether token renewal was requested and succeeded or failed |
| KV v2 read | `apps/kv/data/catalog/config` | Which token called it, whether path was right, whether `read` was granted |
| Database credential issuance | `database/creds/reporting` | Which role issued credentials and issuance frequency |
| Lease renewal | `sys/leases/renew` | Whether lease renewal was requested, denied, or capped |
| Lease revocation | `sys/leases/revoke` | Who requested lease revocation and when |
| Transit encrypt | `crypto/encrypt/payment-key` | Encryption calls and `update` permission |
| PKI certificate issuance | `certs/issue/service-client` | Certificate issuance calls per PKI role |
| Policy change | `sys/policies/acl/catalog-read` | Administrative impact on workload permissions |

**Note:** reading `database/creds/reporting` can **create new backend credentials**, even though Vault's operation is `read`. The audit record of this request does not replace the Database's own administrative logs. For PKI, how certificates are issued, used, or revoked outside Vault must also be monitored according to X.509 and PKI configuration.

Auth/login endpoints can carry JWTs, SecretIDs, or sensitive credentials in requests; that is why you must never enable raw request-body logging on gateways or Java HTTP clients just to cross-check against audits.

## 11. Spring Vault: safe application logging for investigations

Spring Vault provides `ClientAuthentication`, the session manager, and `VaultTemplate`. These components help the application obtain a Vault token and call APIs, yet **do not automatically place end-to-end distributed tracing inside Vault's audit logs**. Application observability should log:

- Meaningful operation names, such as `vault.kv.read` or `vault.transit.encrypt`.
- A non-sensitive **business correlation ID or trace ID** for the active request.
- Environment name, service name, and an approved **secret alias** safe for logging.
- Success/failure outcome, classified error category, and latency.
- When the Vault request ID can be captured safely via client/API, store the correlation mapping in a controlled manner.

**Never log** tokens, secret contents, passwords, JWTs, full `VaultResponse` objects, or unsanitized exception bodies. In Spring applications, enabling HTTP client debug logging can accidentally dump headers and payloads; always evaluate your library version's logging behavior before enabling debug flags.

### Java example: recording a tracking ID before calling `VaultTemplate`

```java
import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public class AuditedCatalogSecretReader {

    private static final Logger log =
            LoggerFactory.getLogger(AuditedCatalogSecretReader.class);

    private final VaultKeyValueOperations kv;

    public AuditedCatalogSecretReader(VaultTemplate vaultTemplate) {
        this.kv = vaultTemplate.opsForKeyValue("apps/kv", KeyValueBackend.KV_2);
    }

    public String readUsername() {
        // Use the active business trace ID if tracing is already enabled.
        String operationId = UUID.randomUUID().toString();

        try {
            VaultResponse response = kv.get("catalog/config");
            if (response == null || response.getData() == null) {
                log.warn("vault.kv.read outcome=not_found opId={} secretAlias={}",
                        operationId, "catalog-config");
                throw new IllegalStateException("Catalog configuration is missing");
            }

            Object username = response.getData().get("username");
            if (!(username instanceof String)) {
                log.warn("vault.kv.read outcome=invalid_shape opId={}",
                        operationId);
                throw new IllegalStateException("Missing valid username");
            }

            log.info("vault.kv.read outcome=success opId={} secretAlias={}",
                    operationId, "catalog-config");
            return (String) username;
        } catch (org.springframework.vault.VaultException ex) {
            // Do not log ex.getMessage(), request headers, or response body.
            log.warn("vault.kv.read outcome=vault_error opId={} secretAlias={}",
                    operationId, "catalog-config");
            throw ex;
        }
    }
}
```

Key takeaways:

1. `operationId` is an **application-side ID**, **not** Vault's `request.id`. Never equate the two.
2. `secretAlias=catalog-config` is a stable, non-sensitive name instead of secret plaintext, user credentials, or arbitrary user-supplied paths.
3. When Vault returns `403` or throws an error, the application logs an **event category**, never dumping the full exception body.
4. If the business request already has a trace ID, reuse that trace ID; the UUID here is illustrative when no tracing context exists.
5. Logging should avoid log spam and bound volume during retry loops.

This example addresses only **safe application-layer logging**. Capturing Vault's request ID, measuring latency, classifying detailed status codes, or adding OpenTelemetry tracing requires verified integration tailored to your HTTP client and Spring Vault version.

### Observing `403` errors without exposing secrets

You can correlate as follows:

```text
Application log:
  service=catalog-api
  operation=vault.kv.read
  secretAlias=catalog-config
  outcome=vault_error
  appTraceId=APP-EXAMPLE-001

Vault audit (same time window):
  request.id=EXAMPLE_REQUEST_ID_B
  operation=read
  path=apps/kv/data/catalog/config
  auth.display_name=kubernetes-catalog-api
  error=permission denied
```

This illustrates a **correlation pattern**. Without a verified request-ID mapping, never assert with certainty that two lines belong to the exact same request purely because of matching path and close timestamps.

## 12. Filtering, securing, and centralizing audit logs

Audit files on Vault hosts are only the emission point. Production systems typically require a collection pipeline into a log store/SIEM with access control, integrity verification, and retention rules.

### Protection principles

- **Read/write permissions:** only the Vault process and approved log collectors may access the file; application users must not read audit logs.
- **TLS for log shipping:** encrypt connections from Vault nodes to collectors and from collectors to the analytics store.
- **Encryption at rest:** log storage, snapshots, and backups must use appropriate protection mechanisms.
- **Retention:** define retention periods from legal and operational requirements; delete upon expiration per policy rather than keeping forever by default.
- **Integrity:** detect unauthorized log modification/deletion and control who can alter pipelines and audit device configurations.
- **Time synchronization:** rely on synchronized clocks to correlate Vault, applications, proxies, and databases.
- **Data minimization:** never enable raw logging of sensitive payloads; carefully evaluate HMAC exemptions and access to metadata fields.
- **Overload protection:** monitor disk usage, throughput, queues, and audit sink failures; audit write failures can affect API availability.

In HA clusters, never check a file on just one node and conclude the whole cluster received no requests. Collect from all relevant nodes according to your deployment topology and forwarding behavior.

### Example filtering JSON by request ID in a lab

If an operator **is authorized to read audit files on the Vault host** and the file uses line-delimited JSON, `jq` can extract **only necessary metadata** without printing tokens or response data:

```bash
# Example only: ID and file both belong to a Vault lab.
# Avoid printing full audit record contents to a shared terminal.
RID="EXAMPLE_REQUEST_ID_A"
AUDIT_LOG="/var/log/vault/lab-audit.log"

jq -c --arg rid "$RID" \
  'select(.request.id == $rid) |
   {time, type, request_id: .request.id,
    operation: .request.operation, path: .request.path}' \
  "$AUDIT_LOG"
```

Results may be empty if the file belongs to a different node than the one that handled the request, the request ID does not exist, logs have not shipped yet, or the schema differs. Never “fix” this by enabling raw response dumps. In production, query through a controlled log pipeline rather than logging directly onto Vault hosts to read audit files.

## 13. Monitoring and alerting from audit logs

Useful signals include:

| Signal group | Example | Meaning |
|---|---|---|
| **Auth** | Unusual spike in failed logins at `auth/k8s/login` | Workload binding issues, JWT issues, or unauthorized login attempts |
| **Authorization** | Repeated `403`s on paths outside the service's scope | Wrong policy/path or out-of-scope access attempts |
| **Dynamic secrets** | Sudden jump in `database/creds/reporting` calls | Application issuing credentials too frequently |
| **Token/lease** | Unusual spikes in renewals/revocations | Lifecycle bugs or changed workload behavior |
| **Transit/PKI** | Encrypt/issue counts exceeding baseline | Check load and request origins |
| **Administrative** | Policy, auth role, or audit device changes | Security impact to reconcile with change approvals |
| **Audit pipeline** | Missing logs from a node, full disk, or disconnected collector | Risk of blind spots and availability impact |

Monitoring should use aggregated metrics and **never place token IDs, lease IDs, passwords, or unbounded request IDs into metric labels**, which introduces data leakage and high-cardinality explosions. Tune alert thresholds to each environment, deployment schedule, rotation policy, and normal application behavior.

### Typical investigative questions

1. Why did `billing-api` try to read Catalog's KV secret?
2. How many new Database credentials were requested before the connection pool started failing?
3. When did a workload token suddenly lose permissions, and were any policies/roles modified around that time?
4. Did anyone call `auth/token/renew-self` or `sys/leases/revoke` outside expected flows?
5. Was the audit pipeline interrupted around the same time Vault APIs slowed down or errored?

Audit logs help ask the right questions and cross-check evidence; final answers often also require **Vault server logs, metrics, GitOps/change records, application traces, and external system logs**.

## 14. Diagnosing errors using audits and application telemetry together

| Symptom | Where to check | Notes |
|---|---|---|
| Java reports TLS/PKIX error | TLS trust, SAN, network, and client logs | Handshake failures can happen before Vault emits an audit event |
| Vault health returns `503` sealed | `sys/health`, `vault status`, operational logs | Do not expect normal secret-read audit pairs |
| KV v2 returns `403` | Audit operation/path/auth + ACL policy | Check `<mount>/data/<key>` and workload token |
| KV v2 returns `404` | Mount, key, version, and audited path | Distinguish `data/` from `metadata/` |
| Kubernetes login fails | Audit `auth/k8s/login` + auth role config | Never log raw JWTs in Java logs |
| Token expired, renewal fails | Audit token login/renew + session manager | Token TTL differs from secret leases |
| DB credentials issued nonstop | Audit `database/creds/<role>` and app traces | Each call can create a new credential and lease |
| Unexpected lease revocation | Audit `sys/leases/revoke` and backend logs | Check executing token/context and outcome |
| No audit records visible | Audit device config, pipeline, node, timestamp | Do not immediately assume no request occurred |
| Audit sink failure disrupts Vault | Vault operational logs and audit output health | Configurations lacking healthy audit sinks may block requests |

### Minimal investigative workflow

1. **Establish the UTC time window**, Vault deployment/namespace, and affected service.
2. **Check Vault health:** TLS, seal/HA, storage, audit devices, and log pipeline.
3. **Locate the API trail:** operation, path, request ID, and observable auth/entity details.
4. **Compare permissions and context:** auth role, token policies, and ACLs on the actual endpoint.
5. **Cross-reference application traces and backend logs** when Vault issues dynamic credentials or certificates.
6. **Write conclusions with stated confidence:** separate direct evidence from timing/path inference.
7. **Store sanitized findings** and retain evidence according to security and retention policies.

## 15. Practice in a Vault lab

**Prerequisites:** A dedicated Vault lab, an admin token permitted to enable audit devices, a KV v2 mount `lab/kv/`, and least-privilege test tokens. Use dummy secrets in an environment with controlled logs; never run on production clusters or disable audit devices used by other systems.

### Exercise A — Enable auditing and generate a valid read event

1. Inspect audit devices via `vault audit list -detailed`.
2. In your isolated lab with a server-writable file path, enable file auditing:

```bash
vault audit enable -path=lab-audit file \
  file_path=/var/log/vault/lab-audit.log
```

3. Re-check the device list to verify configuration and file/pipeline permissions.
4. If `lab/kv/` does not exist yet and creation is permitted, run:

```bash
vault secrets enable -path=lab/kv -version=2 kv
```

5. Write and read a **completely dummy value**:

```bash
vault kv put -mount=lab/kv catalog/config username=lab-user
vault kv get -mount=lab/kv catalog/config
```

6. Locate the audit event for `lab/kv/data/catalog/config`, observing request ID, operation, timestamp, and recorded auth fields **without copying raw records if they contain sensitive details**.

### Exercise B — Produce a controlled `403` error

Create a lab policy reading only one key:

```hcl
path "lab/kv/data/catalog/config" {
  capabilities = ["read"]
}
```

With a test token granted **only the required policy** and no unintended extra rights:

1. Read `catalog/config` successfully.
2. Attempt to read another key `billing/config` in the lab; expect denial.
3. Compare the audited paths of the two requests:

```text
lab/kv/data/catalog/config   -> read permitted
lab/kv/data/billing/config   -> read denied unless another policy grants it
```

4. Run `vault token capabilities lab/kv/data/billing/config` with the test token to verify permissions.
5. Do not “fix” it with a root token or wildcard policy; the lesson is **knowing which permission was denied and why**.

### Exercise C — Trace from a Spring Vault application

1. Configure Java `VaultTemplate` to connect to the lab Vault over TLS with an appropriate token/workload auth.
2. Call `opsForKeyValue("lab/kv", KeyValueBackend.KV_2).get("catalog/config")`.
3. Log a **non-sensitive business ID**, secret alias, and outcome; never log `VaultResponse`.
4. Correlate timestamp, auth identity, operation, and API path in the audit log.
5. If a client-version-verified mechanism exists to read Vault's request ID, record the mapping with the application trace ID; otherwise, note explicitly that timestamp matching is approximate correlation.
6. Repeat with an unauthorized token to observe both the application error and the matching audit event.

### Exercise D — Observe audit pipeline resilience

Never fill disks, disable audit devices, or cut collectors on shared systems. In an isolated lab, **describe** the scenario where an audit sink fails to write and its potential impact on Vault requests. Design disk-usage alerts, log-shipping error alerts, and fallback plans. Afterward, disable `lab-audit` only if the lab owner permits it and no other audit work is affected.

**Completion criteria:** learners recognize request/response pairs, understand how `request.id` is used for correlation, distinguish Vault audit IDs from application trace IDs, explain HMAC, and demonstrate investigating a `403` without exposing plaintext secrets.

## 16. Self-check questions

1. **Is the audit log a file containing all plaintext secrets for quick debugging?** No. Auditing is built for security accountability; many sensitive fields are HMAC-hashed, and logs must still be protected.
2. **Is `request.id` a Vault token or lease ID?** No. It identifies a single request passing through Vault.
3. **Java's HTTP client reports `PKIX path building failed` while the audit log shows no event; is that abnormal?** Not necessarily; TLS handshakes can fail before Vault processes or audits the request.
4. **Can `VAULT_TOKEN` be used as a metric label to join logs?** No. Tokens are secret credentials and must never be emitted into telemetry.
5. **Do two audit devices always produce the same HMAC for the same plaintext?** No. Each device's HMAC keying context can differ.
6. **Is reading `database/creds/reporting` always a harmless read-only operation because the operation name is `read`?** No. It can create new dynamic credentials and leases.
7. **Does a request missing a response record prove the client received no data?** You cannot conclude that from the missing record alone.
8. **Does an audit device write failure affect only reporting, never the Vault API?** False. When no required audit output succeeds, Vault may refuse to process requests normally.
9. **Does a Spring trace ID automatically equal Vault's audit request ID?** No. Correlation requires a designed, verified mechanism.

## 17. Key takeaway

**Vault audit logs** create an accountability trail for requests passing through Vault, typically including **request/response** events, **request IDs**, operations, API paths, and appropriate authentication/outcome metadata. **Audit devices** emit the records; **HMAC** protects many sensitive values, yet logs still require confidentiality, access control, retention governance, and availability monitoring.

In **Spring Vault**, `ClientAuthentication` and `VaultTemplate` enable workloads to call Vault, while Vault audits let operators review activity under the **exact token/identity context and actual API path**. Log safe business context in Java, correlate with audit and operational logs without exposing secrets or tokens, and test both successful reads and `403` denials. Strong traceability not only speeds incident investigation—it also helps detect overly broad permissions, abnormal credential issuance, and adherence to **least privilege**.
