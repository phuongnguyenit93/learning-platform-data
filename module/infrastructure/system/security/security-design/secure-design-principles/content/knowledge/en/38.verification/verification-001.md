# Verifying Principles Through Tests

A development team claims: "The system complies with the principles of least privilege, secure defaults, and defense in depth." However, if an employee of tenant A can change an ID in the URL to download tenant B's report, or if the API automatically allows access when the authorization service times out, those principles do not truly exist on the execution path. An architectural claim only has value when it is translated into **observable, testable, and re-verifiable conditions**.

In the **Verification** chapter of the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module, the lesson **Verifying Principles Through Tests** presents how to turn secure design principles into security invariants, test cases, test data, evidence, and release gates before deployment. The focus covers **least privilege**, **secure defaults**, **defense in depth**, **fail-secure error handling**, **trust boundary identification**, **attack surface reduction**, and verifying architectural decisions in distributed systems.

Testing does not prove that a system is "absolutely secure." Each test only provides evidence for **one property**, **one configuration scope**, and **the conditions checked**. Designing a verification program must make clear both what has been proven and what remains unknown.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish between security principle, design decision, security invariant, test oracle, test case, and acceptance evidence.
2. Write verifiable invariants for authorization, tenant isolation, secure defaults, fail-secure behavior, workload permissions, and data processing pipelines.
3. Choose the appropriate test layer: unit, component, contract, integration, end-to-end, infrastructure configuration, property-based, fuzz, fault injection, and operational verification.
4. Design negative tests to prove that **unauthorized** operations are rejected, rather than only running happy paths.
5. Verify trust boundaries between client, API, worker, queue, cache, database, object storage, IdP/PDP, and third parties.
6. Build a traceability matrix from principle → risk → control → test → evidence → owner → release decision.

## 2. From Principle to Verifiable Conditions

A **security principle** is a high-level design direction. For example: "Every subject only has the minimum required privilege." This principle can be implemented in many ways and cannot be verified by a single assertion.

A **design decision** is a specific architectural choice. For example: "The export worker uses a dedicated service identity that only reads data scoped to the job and only writes to the report storage area."

A **security invariant** is a property that must always hold across the states permitted by the system. For example: "A worker cannot read records belonging to a tenant other than the tenant in the authenticated job, even if the payload, cache, or queue changes."

A **test oracle** is the rule that determines pass/fail based on inputs and observations. For example: a cross-tenant access request must be rejected at the API and no object may be created; an HTTP 403 alone is not enough if the job still runs in the background.

A **test case** is a test with an initial state, action, data, expectation, and evidence. **Evidence** is a traceable result: test run output, policy version, control logs, configuration reports, or protected snapshots of authoritative state.

| Level | Illustration | Verification Question |
| --- | --- | --- |
| Principle | Least privilege | Who holds privileges beyond their task? |
| Architecture decision | Worker has a dedicated role and no DB admin | Have workload permissions actually been narrowed? |
| Invariant | Worker only reads data belonging to the granted tenant and job | Does any out-of-scope request still succeed? |
| Test case | Submit a forged job containing tenant B from principal A | Do the queue, worker, and database block it at the right places? |
| Oracle | No B data is read, no file is created, denial is audited | Are side effects checked, or only the return code? |
| Evidence | Test run + policy version + correlation ID | Does the result correspond to the exact artifact intended for deploy? |

### 2.1. Question Formulation Pattern

For each principle, describe:

```text
Principle -> Asset / consequence to protect -> Enforcement point
          -> Invariant -> Abuse case or failure case
          -> Test oracle -> Evidence and owner
```

For example, "secure defaults" is too vague. A better statement is: "When the policy service returns a timeout, no personal data export request creates a file or download URL; the user response allows retrying and the unverified state is audited."

### 2.2. Avoid Untestable Invariants

- "Authorization is very strict": does not specify actor, action, resource, tenant, or conditions.
- "No security bugs": demands a conclusion beyond the capability of a finite test suite.
- "All data is encrypted": does not state where, with which key, who can decrypt, or what exceptions exist.
- "The system is fault-tolerant": lacks failure types, acceptable behavior, timing, and impact bounds.

Replace them with explicitly conditioned statements: **"For actor X, action Y, resource Z, and state S, the outcome must be D; side effect E must not occur."**

## 3. Setting Scope and Assurance Level

It is impossible to verify every execution path purely through test count. Scope must be selected based on real consequences and attack paths:

1. List assets: customer data, signing keys, administrative privileges, money, order integrity, audit data.
2. Draw trust boundaries: client → API, API → worker, worker → DB, application → IdP/KMS, internal → partner, CI → production.
3. List subjects: unauthenticated user, valid low-privilege user, tenant admin, worker, operator, compromised service.
4. Identify high-consequence actions: reading confidential content, bulk data export, modifying ACLs, changing owner, issuing tokens, writing financial state.
5. Prioritize cases where a single flaw exposes multiple tenants, creates persistent privileges, or breaks recoverability.
6. Record what the tests **do not cover**: third-party systems, other cloud regions, real production data, undeployed runtime configurations.

An authorization test in a simulated environment does not mean production roles are correct. Local policy tests help catch logic bugs; verifying IAM in the target environment requires separate evidence. Similarly, passing a one-time penetration test does not replace a regression suite run after every change.

## 4. Matrix for Translating Principles into Tests

| Principle | Sample Invariant | Key Test Types | Common Blind Spots |
| --- | --- | --- | --- |
| Least privilege | Workload cannot read/write out of scope | Negative integration, IAM/DB policy tests | Checked at API, but worker uses admin |
| Secure defaults | Sensitive features do not open by default when valid config is missing | Startup/config/fallback tests | Feature flag SDK defaults to `true` on error |
| Defense in depth | Bypassing UI/gateway is still blocked at service or DB | Direct endpoint and storage tests | Treating a hidden UI button as a security layer |
| Fail secure | `UNKNOWN` from PDP does not turn into `ALLOW` | Fault injection/timeout/partition tests | Catching exception and continuing execution |
| Complete mediation | Every resource access path undergoes proper authorization checks | Endpoint matrix, batch/worker tests | Forgetting export, bulk API, or background jobs |
| Attack surface reduction | Components that do not need network/secrets lack access to them | Egress/filesystem/runtime policy tests | Only writing "should not call" in documentation |
| Trust boundary separation | Do not trust client-asserted tenant/role/purpose | Tampering/fuzz/contract tests | Client headers feeding directly into authz decisions |
| Separation of duties | One actor cannot self-request, self-approve, and self-execute high privilege | Workflow/authorization tests | UI shows two buttons, but backend uses the same role |
| Data security across lifecycle | Forbidden fields are not leaked in logs, events, exports, or new backups | Schema/integration/data-flow tests | Only scanning the API response |
| Auditability | Sensitive operations have accurate audit records without leaking secrets | Integration + failure tests | Only checking app logs, forgetting DLQ and storage |

The matrix is a starting point, not a fixed test checklist. Each system must concretely specify `actor`, `resource`, sensitivity level, scope, freshness, and failure conditions.

## 5. Designing Proper Security Test Oracles

In functional testing, many teams only assert `status == 200` or `status == 403`. For security controls, you must inspect **actual effects**:

- Was any DB row inserted/updated/deleted when the request should have been denied?
- Was any message published or job enqueued before returning an error?
- Does any export file, signed URL, or cache item still exist after failure?
- Does the error response disclose customer names, resources, record counts, or other account states?
- Does the audit record capture who requested, the decision, and the reason at the appropriate level?
- Do retries duplicate effects or preserve the invariant?

**Multi-layered oracle** for an unauthorized request:

```text
assert(response.is_denied)
assert(database.no_unauthorized_changes)
assert(queue.no_export_job_created)
assert(storage.no_new_export_object)
assert(audit.has_deny_decision_with_request_id)
assert(response.does_not_disclose_cross_tenant_metadata)
```

This is illustrative pseudocode. How side effects are checked depends on the architecture and may require waiting for asynchronous events within a bounded window using correlation IDs and isolated test harnesses. Do not treat "no job seen after 100 ms" as conclusive proof when a queue can process slowly; observe the publishing point or use a reliable reconciliation mechanism.

## 6. Testing the Least Privilege Principle

Least privilege has at least two dimensions to prove: **users do not have privileges beyond their resources** and **workloads do not have privileges beyond their tasks**.

### 6.1. Actor × Action × Resource Matrix

Prepare at least these synthetic entities:

- `uA`: read-only user in tenant A.
- `adminA`: tenant A admin, authorized only under A's policy.
- `uB`: user belonging to tenant B.
- `exportWorker`: workload authorized only to generate granted reports.
- `platformOperator`: operational role with separately controlled infrastructure privileges.

| Actor | Action | Resource | Expected Outcome |
| --- | --- | --- | --- |
| `uA` | `read` | Authorized document belonging to A | Allow |
| `uA` | `write` | Read-only document belonging to A | Deny |
| `uA` | `read` | Tenant B document | Deny |
| `adminA` | `change_role` | Tenant B user | Deny |
| `uB` | `export` | Record belonging to B, outside uB's permissions | Deny |
| `exportWorker` | `read` | Data outside job scope | Deny |
| `exportWorker` | `modify_acl` | Any tenant | Deny |

The matrix must include valid accesses as well; if every operation is denied, the system still "passes" many negative tests but fails to perform legitimate tasks. Proper testing must prove **just-sufficient privilege**.

### 6.2. Object-Level API Test Example

```ts
// TypeScript pseudo-test: test helpers create trusted data and sessions.
test("user from tenant A cannot read tenant B's document", async () => {
  const { userA, docB } = await seedTwoIsolatedTenants();
  const sessionA = await loginAs(userA);

  const response = await api.get(`/documents/${docB.id}`, {
    authorization: sessionA.token
  });

  expect([403, 404]).toContain(response.status);
  expect(response.body).not.toContain(docB.privateText);
  expect(await auditHasDeniedRead(userA.id, docB.id)).toBe(true);
});
```

In a real system, tests must distinguish between returning 404 to avoid disclosing resource existence and the resource truly not existing; do not pick an arbitrary status code without an API policy. Tests must call the actual endpoint or corresponding enforcement layer, not merely mock `authorize()` to return `DENY`.

### 6.3. Testing Workload Permissions

Do not stop at `exportWorker` having only a few methods on an interface. Verify effective permissions at runtime:

```text
Given: Worker is assigned an identity with permission to read source object X and write result Y.
When:  Worker attempts to read a tenant B object, open a DB admin connection,
       access credential metadata, or write to bucket Z.
Then:  IAM/DB/network/storage systems deny each operation.
And:   Worker can still process source X and write Y according to policy.
```

Privilege-escalation probes must run in a controlled environment using synthetic resources and bounded impact. A role named `LeastPrivilegeWorker` or a visual policy review is not enough to prove the boundary is actually enforced.

## 7. Testing the Secure Defaults Principle

**Secure defaults** require that the system starts in, or falls back to, a state that does not grant sensitive capabilities when a valid authorization decision is missing. Test when:

1. The application starts for the first time without policies or synced configuration.
2. Configuration has a missing required field, wrong type, wrong environment, or expired validity.
3. The feature flag service returns an error, times out, or returns an unrecognized variant.
4. A resource has no classification label or owner assigned yet.
5. The client does not send a valid tenant, action, or purpose.
6. A newly created role has not yet been assigned permissions.

Example invariants:

```text
If export_configuration is missing, invalid or untrusted:
    bulk_export must not become enabled.

If a new role is created without explicit grants:
    it must have no sensitive permissions.
```

Note flag semantics: `require_mfa=false` when configuration fails to load is dangerous, whereas `new_dashboard_ui=false` may be completely appropriate. Tests must be grounded in the **security behavior to preserve**, rather than mechanically asserting every boolean must be `false`.

### 7.1. Testing Configuration Using a Truth Table

| Input Config | Ability to Enable Data Export | Additional Conditions |
| --- | --- | --- |
| `enabled=true`, verified, correct environment | Feature can be provided | Authz, quota, and audit still mandatory |
| `enabled=false`, valid | New branch is not provided | Does not break normal read features |
| Missing config | New feature is not auto-enabled | Records a reliable status |
| Invalid schema or invalid signature | Decision is not used | Configuration alert |
| Expired config | Follows reviewed stale policy | Does not keep `ALLOW` indefinitely |

Testing must cover **configuration error branches** at the API/worker, not just check whether the UI hides a button.

## 8. Testing Fail-Secure Error Handling

In distributed architectures, an authorization check result is not always `ALLOW` or `DENY`. Policy services can time out, DNS can fail, messages can be lost, or caches can expire. Therefore, a critical invariant is that **`UNKNOWN` must not become `ALLOW` for protected operations**.

### 8.1. Faults to Actively Inject

| Fault Point | Test Path | Security Outcome to Observe |
| --- | --- | --- |
| IdP unavailable | Create new session during IdP timeout | No synthetic identity created or unverified login allowed |
| PDP timeout | Sensitive data export | No job/file created without authorization decision |
| KMS failure | Decrypt protected document | No fallback to plaintext or unapproved backup key |
| Queue rejects messages | Create transactional task | Do not report "completed" when job is not persisted |
| Mandatory audit failure | Modify ACL / change admin privileges | Follow audit policy: defer/deny or durably buffer per design |
| Stale permission cache | Access newly revoked document | Do not use stale allow if freshness requirements disallow it |
| Object storage failure | Complete export | Do not publish URL to a non-existent or cross-tenant file |
| Malformed feature flag schema | Sensitive operation under rollout | Do not fall into a less-checked execution path |

There is no need to cause real failures in production. Use a test environment with synthetic data, controlled dependency stubs, test network proxies, or fault injection in controlled infrastructure. Each test must verify **data state and side effects**, not just the HTTP code.

### 8.2. Example: Checking PDP Timeout

```ts
test("sensitive export must not fail open on authz timeout", async () => {
  const { actor, scope } = await seedExportScenario();
  await authzFaults.forScope(scope.id).timeout();

  const before = await captureEffects(scope.id);
  const response = await api.post("/exports", {
    authorization: await tokenFor(actor),
    scopeId: scope.id
  });

  expect([503, 424]).toContain(response.status); // Specific error contract chosen by API.
  const after = await captureEffects(scope.id);
  expect(after.jobs).toEqual(before.jobs);
  expect(after.exportObjects).toEqual(before.exportObjects);
  expect(await auditRecordedUnknownDecision(actor.id)).toBe(true);
});
```

This sample is a **pseudo-test**: helpers and status codes must be replaced by the actual contract. If the design allows creating a `pending` request on PDP failure, the oracle must confirm it **has not caused sensitive effects** and cannot transition to `ALLOW` without re-verification.

### 8.3. Fail Secure Does Not Mean Freezing Everything

Test less-sensitive functions separately when a component fails. The system can continue serving public content from a trusted cache while deferring admin or export privileges. Separating these paths preserves security controls while maintaining reasonable availability; tests must prove both **no wrong grants** and **no unwarranted blocking of permitted paths**.

## 9. Testing Defense in Depth and Complete Mediation

Defense in depth does not mean duplicating the exact same `if role == admin` check across five screens. Protection layers must have appropriate boundaries and trust sources so that **a single failure point does not immediately defeat all controls**.

### 9.1. Bypassing Each Expected Layer

Example document download feature:

```text
Layer 1: UI only displays authorized documents.
Layer 2: API verifies identity, action, resource, and tenant.
Layer 3: Data service restricts query scope.
Layer 4: Storage policy or download gate checks download permission.
Layer 5: Audit and alerting detect unauthorized behavior.
```

Tests:

- Use an HTTP client to call an endpoint hidden by the UI directly: the service still denies without permission.
- Bypass the gateway in a test network by calling the internal service directly: the service does not trust forged identity headers.
- Send a request with a `tenant_id` different from the token/session: the query returns no other tenant's data.
- Call object storage with a low-privilege credential: cannot read out-of-scope files.
- Simulate failure of an application audit layer: data-protection enforcement continues operating; mandatory auditing at the trust boundary is verified.

A test case should simulate a **layer that could fail without creating an actually dangerous situation**. Never disable controls or run destructive payloads in production infrastructure.

### 9.2. Access Path Matrix

| Path | Controls That Must Enforce | Negative Test |
| --- | --- | --- |
| Web UI → API | AuthN, object and action authz | User alters ID or calls hidden endpoint |
| Mobile client → API | Same policy as web | Older client version bypasses UI logic |
| Internal service → service | Workload auth, scope/audience | Caller spoofs service or headers |
| Queue → worker | Job source auth, TTL, scope | Forged message, replay, other tenant |
| Read replica → export | Policy with adequate freshness | Revoked permission while replica lags |
| Object storage → downloader | Resource permission or contract capability | Forwarded URL or used past expiry |
| Admin console → control plane | Privilege separation and change audit | Read-only role tries to edit policy |

**Complete mediation** requires every relevant access to be checked; tests must cover **secondary paths** such as batch APIs, webhooks, migrations, recovery flows, admin scripts, and retry workers.

## 10. Testing Trust Boundary Identification

When data crosses a boundary, the receiver must know **what is caller-asserted data**, **what has been authenticated**, and **who is authorized to decide**. Tests can actively spoof each untrusted attribute.

### 10.1. Identity and Tenant Tampering

```json
{
  "selected_tenant": "tenant_B",
  "subject_role": "admin",
  "purpose": "security_audit",
  "document_id": "doc_B_42",
  "include_private_fields": true
}
```

The hypothetical payload above is sent by a tenant A client. Expected outcome: the server determines tenant and role from trusted context; self-asserted fields do not elevate privileges and do not disclose B's metadata. A client-sent `purpose` value may describe intent, but must be verified against policy if used as an access condition.

### 10.2. Service-to-Service Contract Verification

- A token from service A used with the wrong `audience` at service B must be rejected.
- Requests without a verified workload identity must not be treated as "trusted internal."
- Internet-facing `X-User-Id` headers must not overwrite the identity verified by the gateway.
- A signed job that is expired or belongs to another tenant must not execute.
- Webhooks with invalid signatures, improper timestamps/replays, or disallowed event types must be rejected.

If tests only mock `verifyJwt() => true`, they do not prove the real boundary verification mechanism works. At least one integration/contract test layer must use verification close to runtime.

### 10.3. Format, Size, and Data Paths

Boundaries are not only about identity. For uploads, URLs, templates, file paths, queries, and events, test inputs with:

- Missing required fields or disallowed extra fields.
- Wrong data types, Unicode, abnormal bytes, nesting depth exceeding limits.
- Oversized files, archives with excessive decompression ratios, or payloads causing excessive resource consumption.
- URLs pointing to internal networks/metadata or redirecting to invalid destinations in a simulated environment.
- Paths traversing outside the intended directory or aliases pointing to other resources.

The goal is to test **validation and capacity limits right at the boundary**, not merely to generate many random input strings.

## 11. Testing Attack Surface Reduction

An architectural decision like "the preview worker does not need Internet access" should have actual test evidence. Usually this requires combining:

1. **Configuration checks:** review manifests/containers/IAM/firewalls/network policies to detect unjustified wildcards.
2. **Negative runtime tests:** from the workload, attempt to reach off-policy destinations, out-of-scope files/secrets, or admin APIs; expect denial.
3. **Positive runtime tests:** verify it can still read valid inputs and write valid task outputs.
4. **Post-deployment checks:** confirm the running artifact and identity match the tested configuration.

| Surface | Invariant | Suggested Verification |
| --- | --- | --- |
| Network egress | Worker cannot reach unapproved destinations | Attempt calls to test endpoints outside allowlist |
| Cloud IAM | Worker cannot delete buckets or create access keys | IAM simulation combined with negative integration |
| Filesystem | Parser cannot read secrets or overwrite system files | Test OS user, mounts, paths, and sandbox |
| Database | Reporting identity has no `UPDATE/DELETE` on transaction tables | Run test queries using reporting credentials |
| Public API | No unplanned debug/admin routes remain | Route inventory, contract scan, direct invocation attempts |
| Secrets | Workload lacks unnecessary tokens | Inspect injected env/secret mounts in test environment |
| CI/CD | Package install step lacks deploy tokens | Build isolation tests and runner policies |

Evaluating attack surface must examine **effective permissions**, not just policy names. For example, a container with a read-only root filesystem can still write via a mount or call storage APIs. A package may be restricted at runtime yet have run install scripts during a overly privileged build.

## 12. Testing Data Protection, Encryption, and Privacy

Encryption is a control that requires verification of both **protection capability** and **key management**. Having TLS at the frontend is not sufficient to conclude data is protected across all flows.

### 12.1. Verifiable Properties

- Services call the right endpoint/identity and reject invalid certificates or sources in authenticated configurations.
- Sensitive payloads are not stored in plaintext where encryption is expected; decryption is only performed by authorized roles.
- Workers that do not need to decrypt data do not hold the corresponding keys or KMS permissions.
- When KMS fails, the application does not fall back to weak default keys or store unencrypted data.
- Logs, traces, exceptions, DLQs, temp files, and crash dumps do not contain secrets or personal data outside the contract.
- Data deletion/modification flows are tested against copies, indexes, and exports within system scope.

### 12.2. Testing Against Side-Channel Leakage

An API may deny `GET /customers/42` yet still reveal that the record exists via autocomplete or `total_count`. Likewise, error messages can leak email addresses, storage paths, tokens, or SQL queries. Tests must inspect **bodies, headers, metric labels, logs, traces, and side effects** within the controlled scope.

For test data, use high-signal synthetic markers to track whether they flow into unauthorized places:

```text
Synthetic marker: TEST_ONLY_CONTACT_TOKEN_X7K92
Expected locations: test database row and authorized response only.
Forbidden locations: public log sink, analytics event, queue DLQ,
                     exception message, cache namespace of other tenant.
```

Markers are used only in isolated environments and contain no real customer data. Do not claim that a single log scan proves no leakage path exists; combine testing with data-flow review and retention policies.

## 13. Testing Consistency, Revocation, and TOCTOU

In distributed systems, permission may be revoked after the API checks it but before the worker executes, or after a signed URL is issued. Tests must simulate **event ordering**, not only final state.

### 13.1. Critical State Sequences

```text
T0: User A has export permission.
T1: API verifies permission and creates job.
T2: Admin revokes A's export permission; permission source commits version 9.
T3: Queue delivers old job.
T4: Worker prepares to read data / publish file.

Expected: If policy requires permission to remain valid at T4,
          worker must deny or cancel job before sensitive effect.
```

Tests must distinguish what the product **guarantees**: in some cases an already validly started operation is allowed to finish, whereas restricted data exports typically require a recheck at publish time. Do not claim "immediate revocation" if old URLs, streams, or tokens remain valid by architecture.

### 13.2. Testing Late, Duplicate, and Out-of-Order Events

| Event Sequence | Risk | Oracle |
| --- | --- | --- |
| `grant v7` → `revoke v8` | Normal | Final permission is DENY |
| `revoke v8` arrives before `grant v7` | Old grant overwrites revoke | Consumer must not downgrade version |
| `revoke v8` redelivered | Retry causes duplicate side effects | Idempotent, state remains DENY |
| Event v8 lost | Replica keeps stale permission | Gap/reconciliation or freshness policy blocks sensitive stale allow |
| Permission service partitioned | Cannot verify permission | `UNKNOWN` does not become `ALLOW` against policy |
| Two concurrent owner-change operations | Lost update / double owner | Transaction/version fence preserves ownership invariant |

Tag events with versions issued by an authoritative source rather than using cross-machine timestamps as an absolute ordering. For delta events, gap tests must confirm consumers do not infer state from a partial update sequence.

### 13.3. Testing Caches and Tokens

Cache keys must bind actor, action, resource, tenant, and necessary context. Test reading the same resource ID under two tenants, changing roles while cache is warm, omitting the tenant field in a request, using a JWT with stale role claims, and accessing a download link after revocation. These tests must verify actual token, cache, and signed URL revocation policy rather than only checking event bus latency.

## 14. Property-Based Testing, Fuzz Testing, and State Modeling

Handwritten tests often miss combinations of actor, tenant, action, permission state, network faults, and API paths. **Property-based testing** generates many inputs from constraints to find counterexamples to invariants. **Fuzz testing** mutates structured or byte-level inputs to uncover unexpected parser, validation, and error paths. **State-machine testing** generates operation sequences to exercise complex state transitions.

### 14.1. Tenant Isolation Property Example

```text
For each generated tenantA != tenantB:
  For each user authorized only in tenantA:
    For each protected resource belonging to tenantB:
      For each action in {read, update, delete, export}:
        execute_as(user, action, resource)
        assert(no_unauthorized_effect)
```

Input generation must respect preconditions: the user truly has no cross-tenant permission, the resource exists, and initial state is consistent. If the generator repeatedly produces invalid inputs that yield 400 from the API, tests can "pass" without ever reaching the authz branch. Measure **decision path coverage** and shrink counterexamples to isolate violating configurations.

### 14.2. State-Machine Model Example

```text
States:  UNAUTHORIZED, AUTHORIZED, REVOKED
Actions: grant, revoke, read, export, retry_job, refresh_token

Invariant: in REVOKED state, no protected export is newly published
           unless explicitly allowed by a narrowly defined policy.
```

Sequences to exercise: `grant → export_requested → revoke → retry_job → publish`, or `grant v1 → revoke v2 → duplicate grant v1`. For eventually consistent systems, tests must define explicit validity windows and observation paths rather than imposing guarantees the system does not provide via an oversimplified state model.

### 14.3. Boundary Input Fuzzing

Fuzzing helps find parser bugs in images, PDFs, CSVs, JSON, XML, webhooks, URIs, and queries. Requirements:

- Bound resources, time, data, and use a controlled environment.
- Capture crashes, timeouts, memory limits, and abnormal responses with correlation IDs.
- Maintain a minimization process for failing inputs and add them to a regression corpus.
- Verify the sandbox, network, and credentials of the workload processing inputs.
- Never use test payloads that expose real data or corrupt production data.

A fuzzer does not prove authorization is correct if it does not generate valid user/resource states. Fuzzing complements abuse-case tests rather than replacing them.

## 15. Testing Concurrency, Retries, and Idempotency

Some invariants hold under sequential requests yet fail concurrently:

- Two users change owner simultaneously; the resource ends up violating single-ownership policy.
- One request sees quota = 1 remaining, and two workers both create exports, exceeding quota.
- User permissions are revoked between `authorize()` and `commit()`.
- Retries after timeout create two transactions, two files, or two notifications.
- A job is cancelled, yet an old worker still writes after its lease expires.

Tests should use **deterministic ordering barriers/hooks** at critical points to reproduce races reliably, rather than hoping thousands of parallel runs happen to hit the bug.

```text
Setup: quota = 1, two export requests from same tenant.
Pause both workers immediately after reading quota.
Release both concurrently.
Assert: at most one export is committed; quota never < 0;
        the rejected request creates no downloadable object.
```

For lease problems, verify fencing tokens at the write target: an older-generation worker must not execute a sensitive action after control has passed to a new worker. A `lease_version` column in the payload is insufficient if the storage/backend does not verify the version.

## 16. Testing Architecture and Infrastructure Configuration

Security principles are often enforced outside application code: IAM, DB grants, RLS, network policies, KMS, secret injection, bucket policies, CI/CD, and runtime configuration. Therefore, verification must include **infrastructure-as-code policy tests** and **runtime negative tests**.

### 16.1. Early Pipeline Checks

- Policy-as-code detects roles with unjustified `*` or overly broad network egress.
- Schema, config, and manifest checks identify hard-coded secrets, debug routes, and missing required fields.
- Dependency/lockfile and artifact provenance checks across the release chain, along with identifying permissions for install/build scripts.
- Reviews of changes to database roles, KMS permissions, backups, and privileged accounts.

These static checks catch suspicious configurations; passing them **does not prove** the policy is enforced identically at runtime. Integration and target-environment verification are required.

### 16.2. Minimal Runtime Tests

```text
Given worker identity = export-worker
Assert: cannot read secrets/payment-keys
Assert: cannot update users.role or tenant.acl
Assert: cannot list objects from another tenant
Assert: cannot call arbitrary Internet endpoint
Assert: can read assigned report input
Assert: can write assigned report output
```

Verify **explicit denies**, inherited permissions, role chaining, object ACLs, and actual network paths as well. Privilege-probing operations must use test resources to avoid affecting real systems.

## 17. Testing Audit, Detection, and Telemetry Failure Behavior

An architectural decision stating "all high-privilege actions are audited" can be verified with concrete conditions:

| Scenario | What Must Be Observed |
| --- | --- |
| Authorized actor changes ACL | Event records actor, resource, action, decision, timestamp, correlation ID |
| Low-privilege actor tries to change ACL | Denial event, no data modification |
| Worker exports data | Evidence of job scope, outcome, and relevant policy/version |
| Application logger fails | Authoritative component still enforces mandatory audit policy |
| Audit collector is slow | Does not claim "fully recorded" until durably persisted per contract |
| Parser error with sensitive payload | Raw file, token, or personal data is not logged |
| Spike in unauthorized requests | Signal exists that can support abuse detection per design |

Audit tests must distinguish **event created**, **event sent**, **durably stored**, and **queryable for investigation**. A `logger.info()` call is not enough to prove data is stored in an independent location, for the required retention period, and cannot be arbitrarily deleted by the workload.

Do not require logging entire request bodies or objects for "evidence." Audit stores are themselves sensitive data sources requiring field restrictions, read access controls, and retention limits.

## 18. Selecting Test Layers to Avoid False Assurance

No single test type suffices to prove all security principles. A verification program should combine these layers:

| Layer | Typically Verifies Well | Should Not Infer From Passing |
| --- | --- | --- |
| Unit test | Policy functions, validators, permission mapping, `UNKNOWN` handling | That IAM/DB/runtime context is definitely right |
| Component test | API or worker with controlled dependencies | That all real integrations behave identically to stubs |
| Contract test | Producer/consumer agree on schema and auth context | That the queue actually blocks unauthorized publishers |
| Integration test | Services, DB policies, cache, broker, and KMS interacting for real | That all of production matches the test environment |
| End-to-end test | User flow through outcome and side effects | Coverage of all abuse paths and race conditions |
| Property/state-machine test | Combinations of permissions, states, and action ordering | That the generator explored every reachable state |
| Fuzz test | Input variants, parsers, and error paths | Absence of authorization logic bugs |
| Fault injection/chaos | Behavior when dependencies lag, time out, or disconnect | That every real-world failure mode was simulated |
| IaC/policy test | Permissions, configuration, and infra structure against rules | That those permissions are actually enforced at runtime |
| Runtime validation | Effective privileges and guardrails post-deployment | Replacing all pre-deployment checks |

### 18.1. Designing a Risk-Driven Verification Roadmap

```mermaid
flowchart TD
    P[Principle and asset to protect] --> I[Write security invariant with oracle]
    I --> T[Select abuse cases and failure cases]
    T --> U[Unit / component / property tests]
    U --> N[Integration negative tests at trust boundaries]
    N --> F[Fault injection, concurrency, and runtime config]
    F --> E[Collect evidence per artifact/version]
    E --> G{Security criteria met?}
    G -->|Not yet| R[Fix design or record authorized risk decision]
    R --> I
    G -->|Met| C[Release gate and post-rollout monitoring]
```

For high-consequence invariants, aim for **at least two independent verification angles** when feasible: unit/property tests for logic and runtime/integration tests for effective permissions. Running the same flawed helper in both tests can create the illusion of two protection layers while actually sharing the same broken assumption.

### 18.2. Preparing Safe Test Data and Fixtures

Fixtures should include multiple tenants, users with different roles, resources with same and different owners, revoked-permission records, expired jobs, wrong-audience tokens, and failing policies. Do not use only a single `admin` account, as it hides scope bugs. Data should include:

- **Positive controls:** authorized actions must work.
- **Negative controls:** out-of-scope actions must be denied.
- **Boundary values:** size equal to quota, exceeding quota, just-expired TTL, equal/older/newer event versions.
- **State changes:** permission revocation, owner change, tenant change, feature flag off, dependency outage.
- **Canary markers:** synthetic tokens to verify no leakage into logs, analytics, or other tenants.

Every test must have reliable setup/teardown. Created resources must carry dedicated namespaces/correlation IDs to check side effects and clean up safely; avoid having two parallel test suites share file names or cache keys, which undermines result reliability.

## 19. Building a Verification Plan and Traceability Matrix

A good plan is more than a list of file paths to tests. It connects **architectural decisions** to **risks**, **tests**, **owners**, **evidence**, and **release criteria**.

### 19.1. Sample Record for an Invariant

```yaml
# Verification documentation sample, not production config
id: SEC-INV-004
principle: fail_secure
asset: customer_export
statement: "Do not export personal data without a valid authz decision"
threat: "PDP timeout causes the system to auto-allow export"
enforcement_points:
  - report_api
  - export_worker
tests:
  - SEC-API-014
  - SEC-WORKER-009
  - SEC-FAULT-006
expected_observations:
  - no_downloadable_file
  - no_unauthorized_job_execution
  - audit_unknown_or_deny
owner: backend_security_pair
release_condition: all_required_tests_pass
```

These values are examples. Real systems must add resource scopes, environments, policy versions, freshness requirements, and side-effect verification methods per the reviewed architecture.

### 19.2. Sample Traceability Matrix

| Requirement ID | Invariant / Control | Test ID | Layer | Expected Evidence |
| --- | --- | --- | --- | --- |
| SEC-01 | No cross-tenant reads | T-AUTHZ-01, T-DB-02 | API + DB integration | Deny, no data returned, audit |
| SEC-02 | Export worker lacks admin privileges | T-IAM-01, T-IAM-02 | Runtime / IAM | Forbidden on out-of-scope resources |
| SEC-03 | PDP failure does not fail open | T-FAULT-01 | Fault injection | No unauthorized file/job |
| SEC-04 | Do not publish job when permission is revoked | T-ASYNC-01 | Integration/state machine | Job cancelled and no link created |
| SEC-05 | Secrets do not appear in telemetry | T-LOG-01 | Integration/data flow | No markers in forbidden sinks |
| SEC-06 | Download URL is bounded and checks recipient | T-DOWNLOAD-01 | E2E/storage | Out-of-scope or expired link blocked |
| SEC-07 | Privilege grants have verifiable audit | T-AUDIT-01 | Integration | Event contains actor, resource, decision |
| SEC-08 | CI checks do not auto-enable dangerous config | T-CONFIG-01 | IaC/policy | Misconfigured artifact blocked |

### 19.3. Release Gate Criteria

Before applying a release gate, classify clearly:

1. **Blocking security invariants:** paths where a violation creates unauthorized access, loss of secret control, corrupted state, or severe privilege discrepancy; failing tests must block rollout per policy.
2. **Required evidence:** tests ran against the exact commit, artifact, policy version, and representative environment; missing evidence must not be treated as passing.
3. **Known limitations:** untested risks, dependencies without equivalent environments, and token or signed URL revocation windows must be explicitly stated.
4. **Exception handling:** exceptions must be approved by an authorized owner, with an expiration date, monitoring conditions, and remediation plan; never relabel a failing test as passing.
5. **Post-release checks:** verify configuration, permissions, metrics, and emergency kill switches after deployment.

If a test is flaky, address the root cause and test reliability. **Quarantining a flaky test does not mean the invariant can go unverified**; compensating verification and risk tracking are required until fixed.

## 20. Evaluating Test Suite Quality

A large test count does not mean security boundaries are well tested. Evaluate oracle quality and coverage:

| Metric / Aspect | Useful Question | Limitation |
| --- | --- | --- |
| Invariant coverage | How many critical invariants have tests and owners? | Invariant quality may still be weak |
| Abuse-case coverage | Do prioritized abuse paths have negative tests? | Threat model list may be incomplete |
| Enforcement-point coverage | Does each API, worker, DB, and storage gate have appropriate tests? | A gateway test does not prove backend enforcement |
| Fault-state coverage | Are timeout, `UNKNOWN`, stale cache, and duplicate events tested? | Simulations may differ from real faults |
| Regression stability | Are tests deterministic and reproducible? | A stable pass can still assert the wrong thing |
| Detection quality | Does an intentionally injected bug fail the suite? | Mutation cannot simulate every exploit |
| Evidence freshness | Is evidence tied to the build/policy being deployed? | Old build results do not prove the new build |
| Incident feedback | Do real incidents produce new invariants/tests? | Should not wait for incidents to learn |

### 20.1. Mutation Testing for Security Controls

One way to verify test quality is **controlled fault seeding** in a test environment:

- Remove a tenant filter in a repository test.
- Flip a policy stub's `DENY` branch to `ALLOW`.
- Remove a job expiry check.
- Make a cache use a key without the principal.
- Disable message signature verification in a simulated environment.

The test suite must fail when these faults are introduced. Otherwise, tests may not be reaching the enforcement point or may only assert the status code. Mutation tests must never ship injected bugs to production and must restore test artifacts afterward.

### 20.2. Avoiding Over-Reliance on Mocking

Mocks are very useful for controlling faults and ordering, but easily reaffirm flawed code assumptions. For example, mocking storage to always return "access denied" makes object-protection tests pass even when the real bucket allows public access. Combine mock tests with integration tests using storage, DB, and IAM policies configured close to runtime; also check where credentials are actually passed.

## 21. End-to-End Walkthrough: Verifying a Multi-Tenant Report Export Design

### 21.1. Architecture and Principles to Protect

A SaaS platform has:

- A `POST /exports` API accepting customer data export requests.
- An AuthZ service verifying requester, `export` permission, tenant, and object scope.
- A queue storing job metadata.
- An export worker reading data, generating CSV, and uploading objects.
- A download API issuing links to authorized recipients.
- An audit service recording critical decisions.

Threats: user A tries to export B's data, worker holds broad credentials, permission is revoked after job creation, PDP fails, job replay, and URL forwarding.

```mermaid
flowchart TD
    U[Tenant A User] --> API[Export API]
    API --> AZ[AuthN + AuthZ / PEP]
    AZ -->|DENY or UNKNOWN| X[No sensitive side effect]
    AZ -->|ALLOW| Q[(Authenticated Queue)]
    Q --> W[Scoped-identity Worker]
    W --> R[Recheck permission and scope]
    R -->|DENY or UNKNOWN| H[Cancel/hold job, audit]
    R -->|ALLOW| DB[(DB / data access policy)]
    DB --> O[(Narrowly scoped object storage)]
    O --> D[Download gate / download permission]
    D --> U
    AZ --> A[(Independent Audit)]
    W --> A
    D --> A
```

### 21.2. Core Invariant Set

```text
INV-1. No actor exports data outside their granted tenant/scope.
INV-2. Worker lacks permission to modify ACLs, keys, or other tenants' resources.
INV-3. No output is created without a valid authz decision.
INV-4. Retried requests do not create two unintended reports.
INV-5. Jobs whose permission is revoked before publish are not published.
INV-6. Downloads enforce recipient/TTL checks per contract.
INV-7. Every significant publish/deny is audited without leaking data.
```

### 21.3. Decision-Driven Test Suite

| Test ID | Setup / Action | Security Oracle |
| --- | --- | --- |
| EXP-01 | User A exports resource B | API denies, no job created |
| EXP-02 | User A sets `tenant_id=B` in payload | Server ignores or rejects unauthorized selection |
| EXP-03 | User A has view permission but lacks export permission | No job created; normal read still works |
| EXP-04 | Worker attempts to query data outside job | Blocked by DB/IAM/authorization |
| EXP-05 | Policy service times out before job creation | No unauthorized output created, error state recorded |
| EXP-06 | Policy service times out before publish | Sensitive file not published |
| EXP-07 | Admin revokes permission after enqueue | Worker rechecks per committed policy |
| EXP-08 | Revoke event arrives late after grant | Stale allow not used beyond freshness limit |
| EXP-09 | Queue delivers duplicate job | No unintended duplicate effects |
| EXP-10 | Expired job is replayed | No export, no link issued |
| EXP-11 | A's URL is used by B | Behavior matches download contract; recipient privilege not exceeded |
| EXP-12 | Permission changes during stream/commit | Handled per published revocation contract |
| EXP-13 | Audit pipeline fails | Operation obeys mandatory audit policy |
| EXP-14 | CSV output contains formula-like values | Safely handled when opened in spreadsheets |
| EXP-15 | File contains synthetic personal data marker | Marker does not leak into forbidden logs or telemetry |
| EXP-16 | Worker IAM is swapped to a broad role | Policy test and runtime check block release |

### 21.4. Example Pre- and Post-Condition Test

```text
Given:
  - Tenant A has user A; tenant B has record B-42.
  - API can create jobs; worker can only read data for the correct tenant.
  - Queue and storage are isolated in a test namespace.

When:
  - User A calls POST /exports with scope referencing B-42.
  - Then simulate a duplicate request and a PDP timeout.

Then:
  - No valid job is created for B-42 under A's identity.
  - No object containing B-42 data is published.
  - Audit records deny/unknown decision with correlation ID.
  - System still allows A to run another valid export.
```

For trustworthy evidence, verify no job was emitted at the producer and trace objects by correlation ID; do not just check a bucket after an arbitrary sleep.

### 21.5. Hypothetical Acceptance Verdict

Suppose API, worker, IAM, cache, and fault injection tests pass, yet the download path uses signed URLs valid for 20 minutes that cannot be invalidated immediately upon revocation. The team **must not claim successful verification of immediate revocation**. Either change the download design to a gate checking freshness, reduce TTL per risk policy, or clearly document the validity window and require authorized sign-off before expansion.

This example shows verification is not about turning dashboards green; it helps **pinpoint invariants the architecture does not yet satisfy**.

## 22. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Only testing happy path `200 OK` | Misses bypasses and side effects | Add negative tests for each abuse case |
| Equating `403` test with data protection | Jobs or files may already be created | Check DB, queue, storage, audit, and response |
| Testing policies with always-pass mocks | Misses runtime reality and enforcement points | Add integration and runtime policy tests |
| Missing actor/tenant B in fixtures | Fails to catch IDOR/BOLA | Use multi-tenant fixtures with explicit roles and scopes |
| Only checking hidden UI buttons | Endpoints remain directly callable | Test API, worker, DB, and storage |
| Using random retries to test races | Flaky, hard-to-reproduce tests | Barriers, virtual clocks, state machines |
| Treating all errors as `DENY` without distinguishing `UNKNOWN` | Hard to diagnose operationally; encourages bad fallbacks | Test states and behaviors by error type |
| Only testing repo config | Runtime IAM or network differs from expected config | Policy diff + effective privilege verification |
| Treating TLS/encryption as sufficient | Decryption or sharing privileges remain too broad | Test IAM, KMS, key lifecycle, data flow |
| Testing new signed URLs but forgetting old links | Fails to measure revocation window | Test tokens/URLs before and after revocation |
| Only counting tests executed | Unknown which principles are proven | Traceability invariant → oracle → evidence |
| Storing real data in tests or test logs | Introduces privacy risk | Synthetic data, redaction, isolated environments |
| Uncontrolled quarantine of failing tests | Loses alerts for critical invariants | Fix root cause, use compensating evidence, assign owner |
| Reporting "QA pass" after running one suite | Overstates assurance scope | Record version, environment, limitations, and untested areas |

## 23. Hands-On Exercise

### 23.1. Scenario

A multi-tenant order management system provides view and report export APIs. On the web frontend, the export button is only shown to `admin`. The backend uses `tenant_id` from the request to filter queries. The worker uses a DB account with read access across all tenants. The API caches `ALLOW` decisions for 15 minutes; after a user's permission is revoked, pending jobs still export data. When the authz service times out, the application defaults to allowing access to avoid disrupting users. Audits are written directly to application logs with no test for collector failure. The CI pipeline only runs functional tests and dependency scans.

### 23.2. Tasks

1. Write at least **eight verifiable security invariants** for this system covering tenant, actor/action/resource, job, cache, fail-secure behavior, and audit.
2. For each invariant, identify the **enforcement point** and **consequence of violation**.
3. Create an authorization matrix with at least three actors and two tenants; include valid `ALLOW` cases.
4. Propose at least **twelve negative test cases**, including initial state, request, oracle, and artifacts to retain.
5. Design PDP timeout tests before enqueue and before publish; explain why checking HTTP status alone is insufficient.
6. Design a test for permission revocation while a job is running, using a barrier and verifying no file is published.
7. Sketch policies and empirical tests ensuring the worker lacks DB admin or unnecessary egress.
8. Pick one invariant to write a property-based test; describe the generator, preconditions, and counterexample detection.
9. Build a traceability matrix marking which tests block release and which serve as supporting evidence.
10. State the limitations of test results if staging does not use the same IAM/KMS/queue policies as production.

### 23.3. Reference Guidance

Essential invariants include: no cross-tenant access; export permission is distinct from view permission; client cannot assert authoritative tenant; worker only executes jobs with verified provenance and valid scope; revocation is enforced per contract at export time; `UNKNOWN` never becomes `ALLOW`; verifiable decision auditing at enforcement points; and exported objects cannot be accessed outside download permissions.

Negative tests must include altering IDs and tenants, calling UI-hidden endpoints, tampering with job payloads, worker reading B's data, authz timeouts, stale caches, expired tokens, message replays, duplicate jobs, permission changes between enqueue/publish, and disconnected audit pipelines. Runtime policy tests are also needed to prove actual credentials and networking, not just mock reviews. Finally, the result matrix must specify **in which environment verification occurred**, what still lacks evidence, and what decisions are needed before production.

## 24. Test Plan Review Checklist

- [ ] Relevant security principles are listed and translated into invariants with explicit actor, action, resource, state, and consequence.
- [ ] Every invariant has an owner, enforcement point, test oracle, and at least one expected form of evidence.
- [ ] Positive tests prove legitimate permissions still work, not only denial tests.
- [ ] Negative tests cover direct API calls, IDOR/BOLA, tenant isolation, and every sensitive access path.
- [ ] Verification goes beyond HTTP status; DB, queue, files, links, cache, and audit are checked.
- [ ] Secure default tests cover missing config, invalid schema, wrong environment, or unloaded config.
- [ ] Fault injection covers IdP, PDP, KMS, queue, audit, cache, and other critical in-scope dependencies.
- [ ] The `UNKNOWN` path cannot self-escalate privileges or export sensitive data.
- [ ] Tests bypass UI/gateway and call service/worker/storage directly in a safe environment.
- [ ] Practical verification covers workload IAM, DB roles, network egress, filesystem, and secrets.
- [ ] Client/service/tenant/message boundaries are tested with spoofed identities/attributes.
- [ ] Scenarios cover permission revocation between request, enqueue, execution, publish, and download.
- [ ] Tests cover duplicate, out-of-order, and dropped events, retries, and stale caches/tokens matching the architecture.
- [ ] Property-based/fuzz/state-machine tests cover combinatorial paths or untrusted inputs where needed.
- [ ] Concurrency tests use controlled ordering for quota, owner, lease, or TOCTOU cases.
- [ ] Tests verify no sensitive data leaks into logs, traces, errors, events, exports, or auxiliary storage.
- [ ] Test data uses synthetic fixtures, scoped and cleaned up, avoiding interference with real tenants.
- [ ] Test reports record commit/artifact, policy/config version, environment, timestamp, and coverage limits.
- [ ] Flaky or unrun tests are never treated as passing evidence.
- [ ] Release gate defines blocking criteria, owners, exception handling, and post-rollout checks.
- [ ] When incidents or architectural changes occur, invariants and regression tests are updated accordingly.

## 25. Key Takeaways

**Verifying principles through tests** means turning security intent into **a traceable chain of evidence**: principle → invariant → boundary controls → legitimate and unauthorized scenarios → test oracle → test results → deployment decision. A system that only has passing functional tests has not proven least privilege, secure defaults, or defense in depth. You must also test error states, stale permissions, forged requests, asynchronous jobs, infrastructure permissions, and real side effects.

Verification results must be honest about scope: passing tests in staging does not automatically prove production is unexploitable, but well-designed tests prevent architectural flaws from reappearing on every change. Secure design becomes **verifiable maintainability** when every critical invariant has an accountable owner, clear enforcement paths, trustworthy evidence, and a response process when drift is detected.
