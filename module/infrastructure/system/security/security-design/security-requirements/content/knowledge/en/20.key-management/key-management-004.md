# Key access control

## 1. Who is allowed to do what with a key?

Key access control is the set of decisions and mechanisms determining which principal may perform which operations on a cryptographic key, within what scope and under what conditions. It covers both permission to use the key to produce cryptographic outputs and permission to manage the factors determining who gets to use that key.

A system may hold keys inside a KMS or HSM yet still grant decryption permissions to too many workloads. The fact that a key cannot be extracted directly does not mean data cannot be read: a principal permitted to invoke decryption can use that function's output within whatever permissions the system grants.

In security requirements design, the goal goes beyond "store keys safely." Describe who is authorized to encrypt, decrypt, sign, generate data keys, modify policies, delegate further access, change states, export, or destroy keys where supported. Each permission category carries distinct consequences and acceptance evidence.

After this lesson, learners can:

- Distinguish metadata read permissions, key usage, retrieving key material, and lifecycle administration.
- Identify workload identities, tenant scopes, and trustworthy context sources.
- Design least privilege and separation of duties without overlooking indirect permissions.
- Analyze interactions among KMS, envelope encryption, caching, and data read authorization.
- Write verifiable requirements for granting, using, revoking, and auditing key permissions.

## 2. Permissions commonly conflated by mistake

### 2.1. Reading metadata is not reading key material

Key ID, alias, algorithm, state, and creation time are metadata. They may require access restrictions per policy, yet they are not the secret bytes of a key.

Knowing a key ID does not create permission to decrypt. Conversely, a principal permitted to use a key does not necessarily need permission to list all keys or view every configuration in the system.

Do not rely on secrecy of aliases as an authorization mechanism. Access paths must be controlled even when callers already know resource identifiers.

### 2.2. Using a key does not mean exporting a key

A KMS or HSM can execute operations inside a protected boundary without returning that key's material. Permission to call `Decrypt` or `Sign` remains highly sensitive, since outputs can expose data or produce messages trusted by other parties.

If a mechanism supports exporting, importing, or transferring key material, those operations require dedicated permissions and workflows. Never treat routine usage permission as justification for permitting any form of key export.

### 2.3. Key administration is not a single permission

| Operation group | Examples | Primary risk |
| --- | --- | --- |
| Read metadata | View status or identifiers | Discloses operational structure beyond need |
| Cryptographic use | Encrypt, decrypt, sign, generate MAC | Reads data or produces trusted outputs outside duty |
| Generate or unwrap data keys | Create DEK, unwrap wrapped DEK | May receive plaintext data key per protocol |
| Manage policy | Edit policy, bindings, or conditions | Grants permissions back to self or others |
| Delegate access | Create grants or attach roles where supported | Opens key usage path through another principal |
| Manage lifecycle | Create, change state, rotate | Impacts availability and recoverability |
| Export, import, or destroy | Per platform capabilities | Expands key-holding scope or causes unrecoverable data loss |

Specific API names and permission boundaries depend on the product. Requirements must map these functional groups to the platform's real mechanisms rather than assuming every KMS shares identical roles or semantics.

### 2.4. Indirect permissions must also be evaluated

Someone lacking `Decrypt` who can attach a role with decryption rights still has a path to obtain that permission. Someone modifying policies or deploying code running under a key-authorized identity can likewise affect data under the chosen control model.

Accordingly, effective permission analysis must examine direct permissions, ability to assume or impersonate identities, configuration modification rights, and rights to alter software using the key. Do not conclude duties are separated solely from two distinct role names.

## 3. Threat model for a learning platform

Suppose learner profiles are encrypted by the application before writing to a data store. The application uses DEKs to encrypt data and a KMS-managed key to protect DEKs. Ciphertext and wrapped DEKs are stored together with required metadata.

Assets include profile data, DEKs, KMS key usage permissions, policies, and audit evidence. Relevant principals may include the profile reading API, data import workers, key administrators, data store administrators, and incident operators.

### 3.1. Privilege abuse scenarios

- The profile reading API holds permission to use every key across all environments.
- A worker needing only to re-encrypt holds permission to unwrap all historical DEKs.
- A development principal can assume production roles or modify production key policies.
- Requests self-assert a tenant, and the application uses that value as decryption context without validation.
- One person can both edit policy and self-grant key usage rights without corresponding governance constraints.
- Permissions are revoked in KMS, yet the application retains plaintext DEKs in cache beyond the design window.
- Auditing can be disabled by a key administrator without detection.

### 3.2. Data encryption model must be stated explicitly

In a model where the application encrypts data itself and the data store holds only ciphertext, separating store read rights from DEK unwrap rights can establish a useful boundary.

If the storage service automatically performs valid decryption and returns plaintext to anyone with data read rights, lacking direct KMS invocation rights does not prove they cannot read the data. The product's actual plaintext retrieval paths must be assessed.

Therefore, "data administrators cannot use keys" is meaningful only when the architecture and every relevant read path genuinely enforce the intended property.

## 4. Building a permission model by principal, operation, and scope

### 4.1. An authorization decision requires complete components

```text
allow(
  verifiedPrincipal,
  keyResource,
  cryptographicOperation,
  verifiedContext,
  operationalConditions
)
```

Where:

- Principal is a verified identity, not a role name self-declared in the request body.
- Key resource is the key and version or resource scope actually supported by the mechanism.
- Operation is the required action, avoiding broad wildcard permissions for convenience.
- Context is tenant, purpose, or attributes with appropriate provenance and bindings.
- Conditions may include environment, authorization lifetime, or calling origin per platform capabilities.

Requirements must also define behavior when any of those factors is missing or cannot be verified. Missing information must never default to allow.

### 4.2. Workload identity

Applications should use managed workload identities suited to the environment rather than sharing long-lived administrative credentials across services. Each identity must bind to a clear duty and lifecycle.

Do not use the same identity for deployment pipelines, runtime data readers, and support tools merely because they belong to the same engineering team. They need different operations and carry different blast radii if compromised.

If using short-lived credentials, still control who can obtain or renew credentials and who can assume roles. Short lifetimes do not fix an overly broad delegation relationship.

### 4.3. Resource and environment scope

Permissions must specify intentionally managed keys or resource groups. Test environment principals must not automatically use production keys. Signing or token keys must not accidentally fall under profile decryption permissions.

Never accept arbitrary key IDs or ARNs from a request and pass them straight into KMS as a general-purpose cryptographic oracle. The application must map business intent to authorized resources and check object permissions per policy.

If using aliases, define who may change an alias target and how the application detects changes. Operational convenience of aliases does not automatically make target changes safe.

### 4.4. Tenant and purpose scope

Context fields such as `tenantId`, `purpose`, or data type can help constrain permissions. Their provenance must be verified from identity, records, or configuration per design.

If any caller can self-assert `tenantId=tenant-17` without identity binding, including a tenant field in the request provides no tenant isolation.

When a workload serves multiple tenants, define protection limits if that workload is compromised. If it holds permission to open every tenant's data, a context field does not turn it into a single-tenant identity. Partitioning identities, keys, or other mechanisms may be needed per the threat model.

## 5. Least privilege and separation of duties

### 5.1. Separate managers from users

A model may distinguish key managers from key users. Google Cloud KMS clearly describes separating lifecycle management from using keys for cryptographic operations. [Google Cloud KMS, separation of duties](https://docs.cloud.google.com/kms/docs/separation-of-duties).

In system design, implement that model through effective permissions, role assumption relationships, policy-modification rights, and data access rights. A role lacking direct decrypt rights that can grant itself that right does not create as strong a boundary as its role name implies.

### 5.2. Illustrative duty matrix

| Principal | Assigned duties | Must not inherit by default |
| --- | --- | --- |
| Profile reading runtime | Unwrap DEKs for data within granted scope | Modify policies, create grants, destroy keys, or open all purposes |
| Data writing worker | Generate or use DEKs to write per protocol | Arbitrarily unwrap unrelated historical DEKs |
| Lifecycle administrator | Assigned management operations | Read business data or self-grant out-of-process rights |
| Permission change approver | Review and approve scope of changes | Deploy arbitrary changes without controls |
| Auditor | View policies and evidence within scope | Use keys or alter evidence |
| Emergency role | Temporary permissions for a defined incident | Standing, unbounded permissions without expiration |

This is an illustrative model, not built-in roles across every platform. All bindings, policies, and indirect permissions must be evaluated to know what a principal can actually do.

### 5.3. Data key creation permission can return plaintext secrets

In AWS KMS, `GenerateDataKey` normally returns both a plaintext DEK and a copy protected under the KMS key. This is not exporting the KMS key's own material, yet it still delivers a data secret to the caller. [AWS KMS GenerateDataKey](https://docs.aws.amazon.com/kms/latest/APIReference/API_GenerateDataKey.html).

Hence, a worker authorized only to create data keys does not imply it never saw plaintext keys or the plaintext data it processes. What can be restricted is its ability to open other DEKs or historical data outside its task.

### 5.4. Policy administration is a sensitive permission

AWS recommends least-privilege permissions and tightly governing permissions to create or attach policies because those rights can change which principals may use a key. [AWS KMS least-privilege permissions](https://docs.aws.amazon.com/kms/latest/developerguide/least-privilege.html).

If a high-level organizational principal can alter identities, policies, and software alike, the system must document that they belong to the trusted set and establish corresponding governance controls. Never promise absolute separation of duties via a local deny rule that the same principal can remove.

## 6. Combining data authorization and key usage rights

### 6.1. Two complementary decisions

A profile read request requires at least two decision layers in the illustrative model:

1. The application verifies the user is authorized to read the profile and relevant fields.
2. KMS verifies the workload identity is authorized to perform the key operation within granted scope.

KMS typically sees the workload and call conditions, not the full business relationship between end users and individual profiles. If the application skips object authorization, a valid KMS role can be abused as a decryption tool outside user rights.

Conversely, application data permissions are insufficient if the workload lacks the required KMS operation. Failures at this layer are no reason for the application to fall back to an unmanaged key.

### 6.2. Intentional read flow

```mermaid
sequenceDiagram
    participant U as Caller
    participant A as Profile API
    participant D as Ciphertext Store
    participant K as KMS
    U->>A: Request to read profile
    A->>A: Authenticate and check functional permission
    A->>D: Fetch metadata and data within processing scope
    A->>A: Verify tenant, object, and readable fields
    A->>K: Unwrap DEK with workload identity and verified context
    K-->>A: Result only if key permission is allowed
    A->>A: Decrypt and verify integrity per protocol
    A-->>U: Return only authorized data
```

The diagram illustrates responsibilities rather than mandating an exact call count in every implementation. If metadata must be read to determine scope, that read step must not expose data or trigger privileged side effects for the caller prior to proper authorization.

### 6.3. Context is not self-asserted data for requesting access

In envelope encryption, metadata may carry tenant, purpose, and data identifiers. The application must verify relationships among metadata, object, and identity before using them in cryptographic calls.

A request changing `tenantId` must not cause the application to try keys of another tenant. Ciphertext moved to another record must not be accepted as valid data merely because it still decrypts under a shared key.

If requirements demand binding ciphertext to an object, design additional authenticated data and context construction per protocol. Context protecting the DEK and context on the data ciphertext must align properly; protecting one layer does not prove the other layer is bound.

### 6.4. Keep decryption point and output within authorized scope

Once a DEK is unwrapped, the application can decrypt the corresponding data. Limit where plaintext DEKs travel, avoiding logs, queues, or out-of-purpose debug APIs.

Responses must be constructed solely from data verified per required mechanisms and permissions. Never return partial plaintext when integrity checks fail, or expose content for error diagnostics before authorization completes.

## 7. Example with AWS KMS

### 7.1. Effective policy does not live in a single file

AWS KMS uses key policies and may combine IAM policies, grants, and related layers. When granting permissions via IAM under that model, the key policy must allow the corresponding IAM delegation mechanism; an IAM allow snippet does not override all other conditions on its own. [AWS KMS key policies](https://docs.aws.amazon.com/kms/latest/developerguide/key-policies.html), [IAM policies with AWS KMS](https://docs.aws.amazon.com/kms/latest/developerguide/iam-policies.html).

The example below is an illustrative identity-based policy for a workload reading profiles of `tenant-17`. It is not a key policy and not a sufficient configuration to deploy directly to an arbitrary account.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadLearnerProfileDataKeysForTenant17",
      "Effect": "Allow",
      "Action": "kms:Decrypt",
      "Resource": "arn:aws:kms:ap-southeast-1:111122223333:key/11111111-2222-3333-4444-555555555555",
      "Condition": {
        "StringEquals": {
          "kms:EncryptionContext:tenantId": "tenant-17",
          "kms:EncryptionContext:purpose": "learner-profile"
        }
      }
    }
  ]
}
```

The ARN and values in the example are for lesson purposes only. They must be replaced by resources and semantics designed for the real environment if deployed.

### 7.2. What does the example restrict?

The statement permits one specific action on one specific key when corresponding context conditions are satisfied. Within this statement itself, it does not grant permission to modify policies, create grants, or manage lifecycle.

However, the absence of those permissions in this illustrative snippet does not prove the principal lacks them from another policy. All permission sources and indirect privilege paths must be evaluated.

Nor does it distinguish individual records within `tenant-17`. Authorization to read a specific profile still lives in the application contract or finer-grained constraints designed separately.

### 7.3. Encryption context serves both cryptographic and policy roles

For appropriate symmetric key operations, AWS KMS cryptographically binds encryption context to ciphertext and requires matching context on decryption. Context may also be used in permission conditions. It is not secret and may appear in CloudTrail, so never place sensitive data inside it. [AWS KMS encryption context](https://docs.aws.amazon.com/kms/latest/developerguide/encrypt_context.html).

The pair `tenantId=tenant-17` in the example is not proof the caller belongs to `tenant-17`. Identity proof comes from authentication mechanisms and workload-bound permissions. Context must be built from application-verified sources.

If ciphertext was created under another context, changing input labels to satisfy policy conditions will not turn it into ciphertext for the new context. Yet if the application grants read access to the wrong object within the same context scope, this mechanism will not fix that application bug either.

### 7.4. Permissions via intermediary services

Some integrations call KMS on an application's behalf. When using conditions on source service, source resource, or account, understand what information is actually present in the context of that invocation pattern.

Do not copy a condition used for service-mediated calls onto a direct client assuming it carries identical semantics. Likewise, do not remove conditions on error without identifying the actual call path.

Permissions to create grants or pass permissions to services must be evaluated as onward delegation paths with clear scope, conditions, and lifecycle.

## 8. Key caching and revocation effectiveness

### 8.1. Revoking at KMS does not erase already-obtained DEKs

In envelope encryption, an application may already hold a plaintext DEK before KMS permissions are revoked. If retained in cache, it can continue decrypting locally without calling KMS during that window.

Therefore, distinguish:

| Control checkpoint | What can be achieved | What cannot be inferred |
| --- | --- | --- |
| Policy change | Blocks new calls after the change takes effect system-wide | Erases DEKs already in application memory |
| Credential revocation or rotation | Restricts an identity path per corresponding mechanism | Recalls data already returned to callers |
| Cache invalidation | Prevents reuse of cached copies per cache design | Deletes every copy ever extracted outside boundary |
| Workload termination | Halts further processing in that operational scope | Recalls plaintext stored elsewhere |

Requirements should not state "revoking a key makes all data immediately unreadable" if the model permits caches or plaintext copies outside KMS.

### 8.2. Scope of caches

Where DEK caching is permitted, specify TTL, usage limits, tenant scope, purpose, and how keys or contexts affecting authorization are distinguished. Cache keys must never allow data from one scope to serve another scope.

Caller business authorization must still be checked on cache hits. A cache hit is not an authorization decision to read.

Any DEK reuse policy must also respect cryptographic limits of the data encryption mechanism. Optimizing KMS call counts must never violate nonce conditions or key usage bounds.

### 8.3. Defining effective time bounds

A requirement may specify a maximum time to block new key calls and a maximum time for workloads to stop using cached revoked keys. These are distinct commitments and may require distinct mechanisms.

Time values must be chosen based on architecture, platform capabilities, and risk. Never treat identity token lifetime as sole proof of key-permission revocation speed; policies, grants, caches, jobs, and identity renewal capabilities can all affect it.

### 8.4. Rotation, disable, revoke, and destroy

Rotation alters how key material is issued or selected per mechanism, yet does not by default block reading old data. Permission revocation alters which principals may use the key. Disabling makes the key unavailable for operations per platform-defined states. Destruction impacts data recoverability.

Do not use these terms synonymously. Requirements must specify which action is permitted, which objects are affected, rollback options if any, and which data or backups still depend on the key.

If the goal is cryptographic erasure, evaluate all copies of key material, DEKs, caches, and plaintext data per model. Deleting a policy or an alias does not accomplish that goal on its own.

## 9. Provisioning permissions, emergency access, and system failures

### 9.1. Permission lifecycle

A permission grant should specify purpose, principal, resource, operation, conditions, duration where applicable, and responsible owner. When a workload retires or changes duties, permissions must be narrowed or removed per process.

Never leave test accounts, temporary jobs, or data migration roles holding long-lived decryption rights after their work finishes.

### 9.2. Policy changes must be reviewed as security changes

A change can impact both confidentiality and availability. Concrete outputs are needed for review: which principal gains permissions, which operations expand, which keys are affected, and whether self-grant paths exist.

Controls may include separation between proposer and implementer or approver, versioning, automated checks, and audit. They must align with organizational risk and governance structure.

### 9.3. Scoped and traceable break-glass access

Emergency permissions need dedicated identities, activation conditions, time limits, scope, and appropriate observability. For human access, stronger authentication and post-incident review may be required per policy.

Never create an all-powerful credential and label it break-glass simply because it is rarely used. Mechanisms are required to revoke access, close sessions, and reconcile changes made during the incident.

### 9.4. Never fall back to unmanaged keys

When KMS is unavailable or access is denied, the application must behave per contract: return an error, defer, or use caches strictly under approved conditions.

Never use a hardcoded fallback key, skip encryption, or return stale plaintext outside policy to keep features running. If a fallback mechanism exists, it requires the same model of identity, authorization, and lifecycle.

### 9.5. Backup and recovery

There must be a plan to restore authorized access to retained data without storing plaintext keys uncontrollably inside the same backup. Recovery identities need dedicated duties and scope.

Restoring backups must not inadvertently restore previously revoked permissions or configurations. Backup key copies, deployment regions, and standby resources must be inventoried by effective permissions rather than assuming they automatically inherit all proper policies from primary resources.

## 10. Auditing key permissions and usage

### 10.1. Monitor both administration and usage

Observe changes that broaden permissions alongside sensitive cryptographic operations. A log recording only key lifecycle without showing who used the key, or recording only decrypts while omitting policy edits, misses critical context.

AWS KMS integrates with CloudTrail for management and cryptographic activity, yet collection configuration and logging rules must be understood accurately. Never assume every error across every boundary appears as the same KMS event type. [AWS KMS and CloudTrail](https://docs.aws.amazon.com/kms/latest/developerguide/logging-using-cloudtrail.html).

Requests blocked at the application or another layer may require evidence at that layer. Absence of KMS logs does not prove no access attempts occurred.

### 10.2. Useful fields

A conceptual observability schema may include:

```text
actorId
actorType
workloadIdentity
operation
keyReference
verifiedScope or authorized loggable scope label
result: ALLOWED / DENIED / ERROR
policyVersion or corresponding configuration trace
correlationId
timestamp
changeReference, if administrative change
```

Never log key material, plaintext DEKs, credentials, or business plaintext. Protocol-non-secret context likewise does not permit including emails, tokens, or personal data outside policy.

### 10.3. Caching makes call counts differ from read counts

One DEK unwrap can serve many local decryptions if caching is allowed. KMS audits do not automatically reflect every user data read.

If record-level data access traceability is required, the application needs appropriate events for data authorization and operations. Do not use decrypt call counts as an accurate proxy for profiles viewed unless the architecture guarantees that relationship.

### 10.4. Protecting evidence

Permission to modify or disable audit collection must be governed as a sensitive privilege. Anyone altering key policies should not be able to erase trails outside the approved governance model.

Alerts should cover policy edits, unneeded grants, long-unused permissions, usage from unexpected identities or environments, and out-of-scope audit outages. Concrete thresholds must reflect system load and risk.

## 11. Translating into verifiable security requirements

### 11.1. Specify principal, operation, and data clearly

Weak requirement:

> Keys may only be accessed by authorized users.

This fails to define whether "access" means viewing metadata, calling decrypt, or modifying policy; nor does it state which key, tenant, or timeframe applies.

Clearer requirement:

> The profile reading runtime may only unwrap DEKs belonging to the key group and purpose defined for its granted scope. The runtime has no permission to administer policies, grant onward access, or destroy keys. Before using a DEK or cached data, the application must verify caller authorization on the target object and fields. All sources of effective permission, including indirect permissions, must be included in acceptance verification.

To be complete, specify real identities, resource sets, context conditions, cache TTLs, and product-specific revocation latency bounds.

### 11.2. Illustrative requirements set

| Code | Requirement | Expected evidence |
| --- | --- | --- |
| KAC-01 | Each key or key group has an owner, purpose, protected data, and principal catalog | Key dossier and usage mapping |
| KAC-02 | Permissions restricted to needed operations and resources; no default full access | Operation matrix and effective policies |
| KAC-03 | Runtime, admin, deployment, and emergency identities have defined scopes | Identity diagram and delegation relationships |
| KAC-04 | Separation of duties evaluates policy edits, grants, role assumption, and code modification | Indirect privilege path analysis |
| KAC-05 | Context used for authorization or cryptography has verified provenance and proper object binding | Tenant, purpose, and metadata spoofing cases |
| KAC-06 | Key permission never substitutes for application data authorization, even on cache hits | Valid KMS role with invalid object permission case |
| KAC-07 | Never export key material or return plaintext DEKs outside approved protocol and scope | Mechanism configuration with output and log checks |
| KAC-08 | Revocation has target time bounds for new calls, caches, and related workloads | Pre- and post-effective-window tests |
| KAC-09 | Policy changes and emergency access have scope, lifecycle, and appropriate trails | Change records and de-provisioning results |
| KAC-10 | KMS errors or denials never trigger hardcoded keys, plaintext, or relaxed permissions | Fault cases and fallback branches |
| KAC-11 | Audits cover administration, usage, and denial layers per requirement | Event evidence and traceability |
| KAC-12 | Backups, replicas, and recovery environments enforce current in-scope permissions | Recovery tests and standby resource permission audits |
| KAC-13 | Permissions for legacy data, rotation, and destruction have distinct explicit semantics | Lifecycle plan and data dependencies |
| KAC-14 | Read/modify rights on audits or sensitive context are controlled | Log schema and evidence protection policies |

Codes are specification organization examples, not standard identifiers. Principal and resource catalogs must be maintained as architecture evolves, not drafted once to close documentation.

### 11.3. Tracing from risk to evidence

```text
Asset: profile data protected by envelope encryption
    ↓
Threat: out-of-duty workload unwraps DEKs or runtime is abused
to return another tenant's data
    ↓
Requirement: restricted key rights + verified context + object authorization
    ↓
Design: duty-scoped identities, constrained resources,
pre-decryption application checks, and scope-isolated caches
    ↓
Evidence: valid operations succeed; wrong principal, key,
tenant, purpose, or object permission never returns plaintext
```

If the threat is an administrator expanding their own privileges, evidence must cover policy modification paths and identity governance, not just an initial denied decrypt test.

## 12. Acceptance criteria

This section describes evidence to collect during implementation; it does not claim tests were executed on a specific system.

### 12.1. Verifying effective permissions

Know the actual request identity, all relevant permission sources, resources, key state, and context conditions. A narrow local policy alone does not prove the principal receives no broad permissions elsewhere.

Policy analysis or simulation tools can assist reviews. Runtime evidence in a controlled environment remains necessary to confirm call paths, grants, workload identities, and conditions actually used.

### 12.2. Test case matrix

| Case | Setup | Outcome to prove |
| --- | --- | --- |
| Valid principal | Correct operation, resource, and context | Executes per protocol, returns only authorized data |
| Unauthorized principal | Same request with different identity | Cannot use the key |
| Wrong environment | Test identity calls production key in controlled test environment | Does not cross environment boundary |
| Wrong key | Runtime uses out-of-catalog resource | Rejected by effective permissions |
| Wrong operation | Read runtime attempts policy management or grant creation | Lacks permissions outside duty |
| Wrong tenant | Context or object belongs to another tenant | Does not unwrap or return out-of-scope data |
| Wrong purpose | Profile key used for ungranted purpose | Disallowed outside contract |
| Tampered metadata | Move or relabel ciphertext, DEK, or context | Rejects wrong object and enforces integrity checks |
| Key permission ok, data permission denied | Request from user unauthorized to read profile | Returns no plaintext; skips no check due to valid KMS role |
| Cache hit | DEK cached, caller lost data permission | Still enforces current permissions per policy |
| Revocation | Active credentials or caches exist | Takes effect within published bounds |
| Indirect permissions | Test role assumption or self-grant paths within test scope | Cannot bypass designed duty separation |
| KMS unavailable | Error or timeout | Never falls back to unmanaged keys |
| Emergency ended | Temporary access expired or removed | Emergency path unusable outside policy |
| Recovery | Data and environment restored from backup | Does not reinstate old permissions violating current policy |
| Audit | Admin, usage, and denied operations | Evidence exists at needed layers without leaking secrets |

Potentially destructive operations must be verified using appropriate test mechanisms and environments, never production keys or real business data solely to prove permission boundaries.

### 12.3. Measuring revocation effectiveness across layers

A revocation acceptance case may include:

1. Confirm principal is initially permitted to perform the operation.
2. Record cache state and credential type in use.
3. Apply the permission change in the test environment per process.
4. Observe new KMS calls and outcomes across in-scope instances.
5. Observe cache usage and separate application data-read permissions.
6. Compare effective timestamps against committed bounds.

Do not conclude revocation is complete solely from one newly rejected request on one instance. Other caches or identities may still remain within scope needing handling.

### 12.4. Verify no unauthorized output or side effects

An error response is insufficient if plaintext was already logged, enqueued, or partially returned beforehand. Observe outputs within the request's scope.

For administrative controls, verify policies, grants, or key states were not altered without authorization. For cryptographic usage, verify no outputs usable to read data or forge actions outside duty are returned.

### 12.5. Insufficient evidence

- Placing a key in an HSM does not prove decrypt or sign permissions are least privilege.
- Lacking export rights at runtime does not prove data cannot be read via cryptographic APIs.
- A role named "admin" or "reader" does not describe effective permissions.
- Two differently named roles do not prove two duties are truly separated.
- One narrow IAM policy snippet does not prove no other policy or grant gives broad access.
- Having `tenant` in context does not prove the tenant was verified.
- One rejected decrypt post-revoke does not prove DEK caches stopped being used.
- Having KMS logs does not prove every plaintext access was audited.

## 13. Operations and incident response

### 13.1. Maintain the permission catalog

When adding workloads, tenants, data purposes, or keys, update permission mappings and evidence. Temporary roles, migration jobs, and partner integrations must have termination conditions.

Unused permissions, unowned resources, and overly broad conditions can be reviewed. A permission's absence from logs does not prove it is safe to remove; examine infrequent flows such as recovery or scheduled tasks.

### 13.2. Detecting permission creep and drift

Monitor changes to policies, grants, role trust, aliases, or configurations affecting which resources are actually usable. Observe holistically rather than diffing only a single policy's text.

A deployment changing workload identity can alter effective permissions even when the key policy is unchanged. Likewise, a grant created outside standard pipelines can open usage paths absent from the initial dossier.

### 13.3. Responding to a compromised principal

Identify the principal's credentials and delegation relationships, keys and data accessed, remaining caches or DEKs, and administrative actions performed.

Measures may include revoking identity paths, narrowing permissions, halting workloads, invalidating caches, and handling keys or data per evidence. Never merely rotate keys and assume all old permissions ceased taking effect.

Data already read or extracted cannot be recalled by modifying policies. Incident scope assessment must consider cryptographic outputs and plaintext data that may have left the boundary.

### 13.4. Controlled restoration of valid permissions

A policy error can prevent a service from reading needed data. Recovery must restore duty-aligned permissions with auditing—never grant full permissions to all principals for a quick fix.

Rollback plans must preserve legitimate administrative rights per the designed model without leaving an uncontrolled standing admin credential. Implementation depends on platform and must be rehearsed within appropriate scope.

## 14. Specification template for profile reading runtime

```text
ID: SEC-KEY-LEARNER-PROFILE-READER

Asset:
DEKs and learner profile data protected via envelope encryption.

Principal:
Verified workload identity of the profile reading runtime within the
designated environment and tenant scope. No shared admin credentials used.

Granted permissions:
Only the DEK unwrap operation required on enumerated key resources,
under purpose and scope conditions per platform model.
No default rights to edit policies, create grants, export, or destroy keys.

Application constraints:
Verify caller, tenant, object, and readable fields before returning
plaintext. Context must never be taken verbatim from caller-asserted data.
Cache hits never replace data authorization decisions.

Effective permissions:
Evaluate all policies, grants, roles, and delegation or deployment paths
capable of altering key usability. Separate duties by effective rights.

Caching and revocation:
Specify TTL, scope, and DEK usage limits. Maintain separate effective bounds
for new key calls and use of cached state per policy.

Failure behavior:
Never use hardcoded keys, skip encryption, or return unauthorized plaintext
when KMS, policies, or identity sources fail conditions.

Audit:
Trace administration and usage at required layers with correlation IDs.
Never log key material, DEKs, credentials, or unnecessary plaintext.

Evidence:
Allow and deny cases by principal, resource, operation, tenant,
purpose, and object authorization; indirect permissions; caching; revocation;
incidents; recovery; and traceability.

Owners:
Security or platform team owns key permission model; application team owns
data authorization and context; operations owns lifecycle and incidents;
audit owns evidence per chosen independence level.
```

Key access control protects cryptographic capability, not merely key storage location. A verifiable requirement must trace the full privilege path—from identity and policies through operations, context, caches, and data output—while specifying who is authorized to alter those boundaries themselves.
