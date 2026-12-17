# Hiding Credential and Policy Details

## 1. The Problem: Hide Security Implementation, Never Hide Security Conditions

**Clear abstractions** in secure design mean organizing capabilities into **contracts with unambiguous semantics, responsibilities, and transparent limits**, so callers can use a mechanism properly without knowing or directly handling its dangerous internals. For **credentials** and **security policies**, this means:

- Never letting business code arbitrarily store, print, pass around, or choose **passwords, API keys, private keys, access tokens, and admin privileges**.
- Never forcing every controller to reimplement identity verification, policy selection, permission object construction, and decision interpretation.
- Providing an interface that explicitly states **who**, **which action**, **on which resource**, **in which context**, **with what proof of authority**, and **what happens when verification is unavailable**.
- Hiding the complexity of secret stores, credential rotation, token exchange, caching, and PDP queries **behind an accountable, verifiable layer**.

**Do not confuse "hiding details" with "security through obscurity".** Hiding API key names or policy source code does not make a system secure on its own. Conversely, if an abstraction hides authorization requirements, fallback behavior, and side effects, API consumers may assume the call is safe while the system allows unauthorized operations.

For example, a notification service needs to email customers. Business logic should call `notification.send(authorized_request)` and know the request must be permitted; it does not need to read SMTP passwords or decide which key belongs to production. However, that interface must not silently use a full-privilege admin account without checking tenant, notification purpose, and recipient.

The lesson **"Hiding Credential and Policy Details"** belongs to the **Clear Abstractions** chapter of the **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES** module. Its content focuses on applying **least privilege**, **secure defaults**, **defense in depth**, and **fail-secure error handling**; while practicing **trust boundary** identification, **attack surface** reduction, and architectural decision review before implementation.

After this lesson, learners can:

1. Distinguish **hiding secret material**, **abstracting credentials**, **abstracting policy decisions**, and **enforcing authorization**.
2. Build interfaces with **explicit security contracts**, without handing raw secrets, broad privileges, or check-bypass flags to callers.
3. Separate **Credential Provider**, **Identity/Delegation**, **Policy Decision Point (PDP)**, and **Policy Enforcement Point (PEP)** by responsibility.
4. Control the credential lifecycle: issuance, storage, usage, rotation, revocation, caching, and handling secret-store/KMS failures.
5. Avoid **confused deputy**, overly broad default permissions, bypassed policies, wrong authorization caching, and information disclosure via errors/logs.
6. Test **Permit**, **Deny**, **dependency failure**, **changes over time**, **bypass paths**, and actual side effects.

### A Core Principle Throughout

> **Hide the execution mechanics, surface the security promise.** Callers do not need to know where a private key lives, but they must know which operations can occur, which permissions are mandatory, and whether insufficient privilege is genuinely blocked.

## 2. How Do Credential, Identity, Authority, Policy, and Enforcement Differ?

If everything is lumped into a class named `SecurityUtil` without separating responsibilities, the codebase quickly spawns ambiguous methods such as `isAdmin()`, `getSecret()`, `authorizeOrDefault()`, or `runAsSystem()`.

| Concept | Role | Example | What cannot be inferred automatically |
| --- | --- | --- | --- |
| **Credential** | Material or proof used to prove identity/privilege in a protocol | Private key, mTLS certificate, bearer token, API key | That the holder has access to every resource |
| **Identity** | Verified principal identity within a context | User U, workload Orders Service | Permission to refund or export |
| **Authority / delegation** | Granted authority with action, scope, lifetime/conditions | U may read order 101 of tenant A | Unrestricted forwarding of permissions to other services |
| **Policy** | Rules or data determining authority | Only support may refund within limits | That checks occurred on every path |
| **PDP** | Component evaluating policy to reach a decision | OPA-based service or embedded authorization engine | That side effects stop if callers ignore the decision |
| **PEP** | Component enforcing the decision before execution | Guard in service, API, worker, DB proxy | That policy is valid when context is missing |
| **Secret manager / KMS** | Manages secrets or cryptographic operations | Vault, cloud secret manager, KMS Sign/Decrypt | That every workload allowed to call it may use every key |
| **Business invariant** | Domain conditions that must still hold | Refund must not exceed eligible amount | That a valid JWT alone is sufficient |

An **authenticated** user is not automatically **authorized**. A credential may be valid yet have the wrong **audience, tenant, action, or timestamp**. A **Permit** decision may have been valid for an old request, yet not apply to a new object.

### What Should Be "Hidden" vs. What Should Be "Surfaced"?

| Should be hidden behind the interface | Should be explicit in the contract |
| --- | --- |
| Private keys, raw passwords, refresh tokens, signing keys | Which component is allowed to exercise a capability |
| Secret store addresses and internal retry logic | Which action is executed and its bounds |
| Token exchange details, certificates, key rotation | Source identity and verified delegated authority |
| Policy storage format, PDP queries, internal schemas | Mandatory inputs: subject/action/resource/context |
| How decision caches are stored and invalidated | Validity window, errors, Deny, reuse conditions |
| SDK implementation details | Side effects, idempotency, auditing, quotas, revocation |

**Do not hide policy contents from data owners, security reviewers, or auditors.** They need authorized access to versions, rationale, scope, and test results per their responsibilities. Restrict **permissions to modify policies and operational secrets**—do not turn policies into an "unverifiable black box."

## 3. Why Do Unclear Abstractions Become Security Vulnerabilities?

A wrapper class named `SafeDatabase` or `SecureClient` does not prove safety. Examine three anti-patterns:

~~~python
# WRONG: strong privileges are hidden but not bounded.
def get_customer(tenant_id, customer_id):
    return admin_db.query(
        "SELECT * FROM customers WHERE id = ?",
        [customer_id],
    )

# WRONG: policy failure turns into permission.
def is_allowed(user, action, resource):
    try:
        return policy_client.check(user, action, resource)
    except Exception:
        return True

# WRONG: business code fetches raw secrets to pass around.
def send_notification(body):
    password = secrets.get("prod/global-smtp-password")
    return smtp.send(password, body)
~~~

In the first function, **`tenant_id` is not bound into the query**, while the admin DB credential can read everything. In the second, a PDP error creates a **fail-open** path. In the third, a raw secret escapes its management boundary and can be logged, retained in memory, leaked in exceptions, or misused.

### Warning Signs When Reviewing Interfaces

- A method accepts `role_name`, `db_admin=True`, `skip_auth=True`, `trust_internal=True`, or `raw_sql` from callers.
- A method named `authorize()` returns a default boolean or silently swallows errors.
- A `CredentialProvider` class exposes `dump_all_secrets()` usable in normal runtime paths.
- An SDK returns raw access tokens to arbitrary modules and expects them to behave safely.
- A policy client only takes `user_id` and `is_admin` without action/resource/context.
- Tenant A's token is cached and reused for B because the cache key only includes service name.
- An exception embeds full request headers, signed URLs, or private keys.
- Retry logic falls back to an **admin credential** when a narrow credential expires or errors.

The common thread is **hiding implementation while making privilege bypass easy**. A good abstraction makes the right path simple and **dangerous paths hard or impossible to invoke** from ordinary business code.

## 4. Threat Model for Credential and Policy Abstractions

Before designing wrapper layers, determine what attackers control. Some assumptions:

1. A tenant A user can send requests and modify client-side fields.
2. An internal workload can have its credentials compromised and call APIs it can reach.
3. A developer may accidentally log secrets or reuse a token with the wrong audience.
4. A queue message may be replayed or tampered with before a worker processes it.
5. The identity provider/PDP/secret manager/KMS may be unavailable while the system is running.
6. An operator can change policies or grant roles, but should not self-approve every change.
7. Sensitive data can leave the service via logs, traces, caches, URLs, backups, or staging environments.

| Target under attack | Risk vector | Boundary requiring control |
| --- | --- | --- |
| Private keys/secrets | Caller requests raw keys or reads out-of-scope secrets | Workload → KMS/Secret Store |
| User permissions | Caller spoofs principal, tenant, role, or policy context | Client → Business Service |
| Service privileges | Valid workload calls API with higher privilege than its task | Service → Privileged Adapter |
| PDP decisions | Ignoring Deny, timeout→Permit, wrong decision cache | PEP → PDP and PEP → side effects |
| Multi-tenant data | Overly broad shared DB credentials | Business Service → DB |
| Exported data | Issuing public links/reports or sending to arbitrary URLs | Worker → Storage/External Destination |
| Temporal consistency | Using expired Permit/tokens/jobs | Queue → Worker → Data Store |
| Control plane | Self-granting privileges, editing policy then wiping audit | Operator/CI → IAM/Policy/KMS |

**An abstraction boundary does not equal an enforcement trust boundary.** A Python class can hide secrets in code, yet if the entire process shares the same OS privileges and can import or raw-query the secret store, actual security bounds still rely on **IAM, process boundaries, sandboxes, network controls, and KMS policies**. State the exact level of assurance—never claim a wrapper class isolates malicious code inside the same process.

## 5. Reference Architecture: Business Code Never Holds Raw Credentials

A model can separate components as follows:

~~~mermaid
flowchart LR
    C[Caller client or workload] -->|B1: input + identity proof| API[Business API / PEP]
    API -->|B2: subject-action-resource-context| AUTHZ[Authorization Facade]
    AUTHZ --> PDP[Policy Decision Service]
    PDP --> STORE[(Policy Store / versioned)]
    API -->|Permit + verified scope| ADAPTER[Business Adapter]
    ADAPTER -->|B3: scoped operation| CRED[Credential Provider]
    CRED -->|B4: scoped use / lease| KMS[Secret Manager / KMS]
    ADAPTER -->|B5: scoped queries| DB[(Protected DB)]
    ADAPTER -->|B6: side effect| EXT[External Provider]
    OP[Operator / CI] -->|B7: managed changes| STORE
    OP -->|B8: privileged workflow| KMS
~~~

Here **B1–B8** are illustrative boundaries, not a mandatory numbering standard. Each component has defined responsibilities:

- **Business API/PEP** knows the action/resource and blocks sensitive operations before side effects.
- **Authorization Facade** standardizes building PDP requests, interpreting outcomes and obligations; it **never grants permissions itself** when data is missing.
- **Policy Decision Service** manages decisions by policy/version, without being the sole enforcement point.
- **Business Adapter** provides narrow business capabilities (e.g., refunding one transaction) instead of accepting arbitrary credentials.
- **Credential Provider** selects the scoped identity/credential, handles leases/rotation, and avoids exposing raw secrets to callers unless needed.
- **Secret Manager/KMS** enforces workload access to secrets/keys at the infrastructure layer.
- **DB/Provider** applies independent controls and produces final effects, with idempotency/reconciliation as needed.
- **Control plane** protects permission to modify policies, grants, keys, and configuration via roles, approvals, and auditing.

### No "Security Magic" in Diagrams

For this model to be genuinely secure, verify **whether any path calls the DB, KMS, or external provider directly while bypassing adapters/PEPs**, who can modify policies, and what privileges runtime accounts hold. If any service can fetch an admin credential and call the provider, the architecture has a bypass path regardless of how cleanly the business API is drawn.

### Illustrative Responsibility Boundaries

| Component | Allowed to know | Must not/need not know | Obligation |
| --- | --- | --- | --- |
| Order controller | Request, verified principal, action, order ID | Private keys, admin connection strings | Halt unauthorized requests |
| Authorization facade | Subject/action/resource/context, minimal policy metadata | Raw DB passwords, unnecessary sensitive payloads | Send canonical context; return typed decisions |
| PDP | Policies and attributes needed for evaluation | Information beyond purpose; rights to trigger side effects | Explicit decision, version, and obligations |
| Payment adapter | Approved transaction, payment reference | Plaintext credentials if KMS can sign/invoke on its behalf | Guard against bad commands, replay, and idempotency bugs |
| Credential provider | Workload identity, resource, action, credential scope | User business permissions unless needed for secret usage | Constrain credentials; no broad fallbacks |
| KMS/Secret Store | IAM principal, key/secret ID, grants/policies | Refund state unless policy uses it | Block unauthorized use/decrypt/issuance |
| Admin tool | Approved policy/key change proposals | Using user sessions for global privileges | SoD, auditing, and execution limits |

## 6. Designing the Abstraction Contract: Clarify Privileges and Side Effects

A method named `execute(request)` usually hides too much. A sound contract prefers business action names and **defines what must be verified**.

Example contracts for two capabilities:

~~~text
Authorization:
  evaluate(
    verified_subject,
    action,
    resource,
    trusted_context
  ) -> Permit | Deny | Indeterminate | NotApplicable

Credential use:
  sign_payment_request(
    verified_execution_authority,
    payment_reference,
    bounded_payload
  ) -> SignedRequest | Refused | Unavailable

Do not expose on public/business APIs:
  get_raw_private_key(key_name)
  execute_any_sql(db_admin_password, query)
  call_as_root(ignore_policy=True)
~~~

### The Contract Must Inform the Caller Enough

| Property | What must be explicitly stated in the API contract |
| --- | --- |
| Preconditions | Verified subject/workload; valid action/resource/context |
| Authority | Who grants authority, what evidence is checked, where scope/expiry live |
| Postconditions | What happens on Permit; guarantee of zero effects on Deny |
| Side effects | Which steps can trigger DB writes, events, payments, files, emails, or key usage |
| Error semantics | Insufficient privilege, missing data, dependency failure, timeout, conflict |
| Idempotency | How duplicate requests are detected; which scope shares keys |
| Confidentiality | Which fields/secrets must never be returned or logged |
| Observability | Audit/trace fields sufficient for forensics without leaking credentials |
| Lifetime | How long credentials/decisions/jobs live; how revocation and rotation behave |
| Ownership | Who reviews policies, updates contracts, operates keys, and handles incidents |

**Abstractions should constrain dangerous actions by design.** Expose `submit_refund(approved_refund)` instead of `send_payment_request(url, api_key, payload, skip_validation)` to business callers. Specific methods still need authority and semantic guards at execution time.

## 7. Credential Provider: Hide Secret Material, Never Hide Usage Scope

A **Credential Provider** supplies authentication or privileged operation capabilities matched to **workload**, **destination**, and **purpose**. Good design frees business logic from holding passwords/keys or writing secret-store read code.

Two common abstraction levels exist:

1. **Provider returns short-lived credentials** to a controlled client. Because callers still receive material usable for authentication, memory/log/exception handling, caching, rotation, and scoping must be secured.
2. **Provider executes the operation on the caller's behalf**, such as KMS Sign, HSM Sign, or an adapter sending requests with internally held credentials. Callers receive only the valid result, reducing places touching raw secrets. This is strong when the goal is **never letting keys leave the managed boundary**.

| Form | Illustrative API | What it achieves | What it does not guarantee alone |
| --- | --- | --- | --- |
| Secret reference | `SecretRef("payment/provider-A")` | Keeps plaintext out of source/config | Callers might resolve the reference if IAM is broad |
| Scoped credential lease | `lease_for(workload, audience, action)` | Clearer TTL and usage scope | Raw credential can still leak once handed to caller |
| Opaque capability handle | `AuthorizedPaymentHandle` | Constrains calls via interface and issuer | If bearer handle, any holder can exercise within grant |
| Service-mediated operation | `payment_adapter.refund(verified_transaction)` | Business code holds no provider credentials | Adapter must still enforce scope and prevent confused deputy |
| KMS operation | `kms.sign(key_id, digest)` with IAM policy | Private key never leaves KMS | Callers allowed to sign can still sign bad data without business policy |

**Wrapping a string in an object does not stop it from being a secret.** If the object's `toString()`, `serialize()`, `debug_repr()`, or exceptions reveal raw keys, secrets still leak. If a handle itself can perform actions, treat it as a **security capability**: protect against copying, bound lifetime, audience, and scope, and support revocation.

### Example: Callers Pass Purpose, Not Secrets

~~~python
# Interface pseudocode, not a complete KMS library.
class CredentialUsePort:
    def sign_approved_payment(self, authority, transaction):
        """Signs only commands satisfying contract and execution authority."""
        raise NotImplementedError

def execute_refund(verified_authority, approved_transaction, signing_port):
    # Business logic does not know if the key is in HSM, KMS,
    # adapter memory, or how rotation works.
    signed_request = signing_port.sign_approved_payment(
        authority=verified_authority,
        transaction=approved_transaction,
    )
    return send_with_idempotency_and_reconciliation(signed_request)
~~~

The name `verified_authority` is not an automatic guarantee. Its creator must verify identity, action, resource, expiration, and approval, preventing untrusted inputs from building authority objects. Inside `sign_approved_payment`, invalid authority or transactions must still be rejected. A wrapper class only reduces accidental bugs; it does not replace IAM/KMS grants against compromised workloads.

### Never Put "Privilege Escalation" Options in Normal APIs

Do not design parameters like:

~~~text
get_credential(
  tenant=caller_input,
  desired_role="admin",
  ignore_expiration=true
)

sign_with_any_key(
  key_id=caller_input,
  arbitrary_payload=caller_input
)
~~~

If a service may select keys or roles, selection must be constrained by **allowlists, trusted registries, IAM policies, and resource authority**. Legitimate administrative needs go through a **separate approved workflow**, not bypass flags in a business SDK.

## 8. Credential Lifecycle: Issue, Use, Rotate, Revoke, and Recover

An abstraction can hide issuance yet still must handle **credential lifetimes and state changes**. If a layer caches secrets forever, rotating secrets in the vault may not alter a running process's behavior.

~~~mermaid
flowchart LR
    A[Verified identity / workload] --> B[Policy checks scope]
    B -->|Allowed| C[Issue credential lease / opaque capability]
    B -->|Denied| X[No access granted]
    C --> D[Use: exact audience, resource, action]
    D --> E[Expired or rotation needed]
    E --> F[Revoke / replace with new credential]
    F --> G[Verify old sessions handled per policy]
~~~

### Lifecycle Table

| Stage | Security contract | Common failure |
| --- | --- | --- |
| Issuance | Only verified principals granted exact resource/action | Clients choose roles/keys arbitrarily |
| Distribution | Sent over protected channels, unlogged, limited storage | Copying raw secrets into responses, chats, tickets, or uncontrolled env vars |
| Usage | Exact audience, endpoint, lifetime, tenant, and action | Using a payment token to call an admin API |
| Caching | Scoped keys, short appropriate TTL, bounded memory/logs | Caching secrets or Permits forever, shared across tenants |
| Rotation | Safe transition strategy, handling old credentials | Updating vault while instances keep using old keys |
| Revocation | Defined acceptable lag and verification point | Promising instant revocation for long-lived bearer tokens |
| Recovery | Fallback uses only approved equivalent sources/authority | Reading hardcoded admin password when vault fails |
| Auditing | Logs actor, key reference, action, outcome; never secrets | Logging bearer tokens, private keys, or full payloads |

### Expiring Credentials Do Not Mean Instant Revocation

A bearer access token may stay valid until `exp` if the system checks only signature and expiration. A database permission can be revoked faster, yet open connections or decrypted/cached data may retain effects. A presigned URL remains usable until expiry if storage does not recheck session state.

Designs must state **actual validity and revocation windows**, rather than writing "supports revoke." When near-instant revocation is required, consider short token lifetimes, online status checks, permission versioning, denylists, or proxies enforcing PEP at time of use—balancing availability and latency trade-offs.

### Practical Rules

- **Never hardcode** raw credentials in repositories, images, or production code samples.
- Never pass plaintext secrets across shared buses or shared logs just to save a few lines of code.
- Give each workload its own appropriate identity/credential instead of reusing an admin service account everywhere.
- Never open access if the Credential Provider returns null, times out, fails parsing, or has invalid key permissions.
- Use **managed/workload identities** and **secretless access** where supported by the platform, while still controlling audience, scope, and lifecycle.
- Test rotation mid-transaction, while workers have queued jobs, and across instance restarts.

## 9. Policy Facade: Simplify Decisions Without Turning Deny into an Ambiguous Boolean

A **Policy Facade** helps business logic send properly formatted attributes to the PDP and receive **typed decisions**, instead of every service comparing roles against strings.

### Minimal Contract

~~~text
AuthorizationRequest:
  subject:
    verified_principal_ref
    delegated_authority_ref (if any)
  action: defined enum or identifier
  resource:
    type
    id
    tenant / owner / classification (from trusted source)
  context:
    environment, purpose, transaction state, amount, time...

AuthorizationDecision:
  outcome: Permit | Deny | Indeterminate | NotApplicable
  policy_version
  obligations / advice (if used by policy)
  validity / expiry / correlation reference (if any)
~~~

This is a conceptual contract. Different PDPs have different outcomes/attributes; if an API uses an internal enum, it must translate semantics faithfully. **Never treat `NotApplicable` as `Permit`** merely because "no rule forbade it."

### What Happens When a Decision Carries Obligations?

A `Permit` may include conditions:

- **Step-up authentication** before running a sensitive operation.
- **Dual approval** or approval-bound payload for high-risk changes.
- **Returning only selected fields** and masking PII by role/purpose.
- **Row, time, location, or tenant limits** when exporting data.
- **Mandatory auditing** before or atomically with side effects at required durability.

If the PEP cannot fulfill a **mandatory** obligation, it must not treat that `Permit` as complete authorization. Explicitly state which obligations are enforceable, how they are verified, and halt conditions.

### Do Not Build a Contextless `isAllowed(user)` Function

~~~python
# WRONG: lacks action, resource, and context for accurate authorization.
if security.is_allowed(user):
    return database.get_customer(any_customer_id)

# RIGHT DIRECTION: decision carries full context, enforced at blocking point.
decision = policy.evaluate(
    subject=verified_user,
    action="customers.read",
    resource=trusted_customer_record,
    context={"tenant": trusted_customer_record.tenant_id},
)
if decision.outcome != "Permit":
    return deny_without_data()
~~~

The second snippet is still illustrative: policy version, decision validity, obligations, and data provenance must be verified per the real contract. If `trusted_customer_record` is loaded from a broad-privilege DB before authorization, ensure no logs, exceptions, caches, or responses leak unauthorized data during loading; prefer **scoped queries** or a suitably constrained data layer.

## 10. PEP Is the Enforcement Point: Hiding Policy Implementation Must Not Create Bypasses

A facade may expose `authorizeOrThrow()`, yet if business code has another path calling repositories or providers directly, the security contract applies only to the "happy path".

~~~text
Path 1: Public Controller -> Authz Facade -> Orders Service -> DB
Path 2: Internal Worker ---------------------> Orders Service -> DB
Path 3: Admin CLI ---------------------------> Repository -> DB

If only Controller calls authorize(), the lower two paths can bypass it.
~~~

Wherever sensitive actions can occur, place an appropriate **enforcement boundary**. For example:

- Orders Service ensures every `refund` command passes a shared guard before sending payment commands.
- Job workers independently verify provenance, scope, and execution permission instead of trusting that the producer checked.
- The DB uses runtime roles and grants to limit operations if a business layer fails.
- Storage/KMS IAM enforces independent policies on files/keys instead of assuming requests came through the API.

**Every layer does not have to call the exact same PDP on every line of code.** The goal is proving **every path to assets meets appropriate controls** and each access is mediated when needed. Decisions may be reused within a valid transaction scope, provided lifetime, resource, and recheck points on state change are specified.

### Comparing Middleware and Guards at Business Boundaries

| Location | Well suited for | Limitations |
| --- | --- | --- |
| Gateway/middleware | AuthN, route access, rate limits, syntactic checks | Often lacks owner, tenant, amount, order state |
| Controller guard | Checking user permissions at endpoint | Workers/internal calls bypass controllers |
| Service method PEP | Specific business actions, resource authorization | Does not protect DB if credentials are used directly outside service |
| Worker executor PEP | Async jobs, active authority, idempotency | Does not protect exported objects if storage ACLs are wrong |
| DB/RLS/IAM | Constraining resource access from workloads | Cannot understand full workflows or approval obligations alone |
| KMS/Storage policy | Restricting key usage and file downloads | Does not replace checking business intent |

A `SecureRepository` abstraction helps enforce PEPs consistently, but you must audit **every other read/write path**, including raw SQL, batches, migrations, caches, search, other SDKs, and connections using credentials outside the wrapper.

## 11. End-to-End Example: Refunding Without Exposing Credentials or Policy Internals

The following design illustrates collaboration across business logic, PEPs, policies, and credential use. The goal is keeping callers from knowing or selecting **merchant API keys**, while preventing the Payment Adapter from blindly trusting commands from internal services.

~~~mermaid
sequenceDiagram
    participant U as Support User
    participant O as Orders API / PEP
    participant D as Orders DB
    participant P as PDP
    participant A as Payment Adapter / PEP
    participant K as Credential Provider / KMS
    participant X as Payment Provider
    U->>O: Refund order 101, amount
    O->>O: Verify user identity and request schema
    O->>D: Read order within verified tenant scope
    D-->>O: Trusted order and version
    O->>P: subject/action/resource/context
    P-->>O: Decision + obligations + version
    alt No valid Permit
        O-->>U: Deny without side effect
    else Permit and obligations satisfied
        O->>A: Scoped transaction command + workload identity
        A->>A: Verify transaction/authority/state/idempotency
        A->>K: Use scoped credential or sign command
        K-->>A: Authorized operation result
        A->>X: Send bounded refund request
        X-->>A: Provider result/reference
        A-->>O: Verified outcome
    end
~~~

For asynchronous systems, post-Permit commands can be persisted via an outbox and executed later by a worker; this requires separate **job authority** and re-verification at the executor. The diagram intentionally prevents the Controller from fetching keys from KMS.

### Pseudocode with Blocking Guard Before Side Effects

~~~python
def request_refund(http_request, order_id, amount):
    actor = identity.verify_user(http_request)
    if actor is None:
        return unauthenticated()

    validated = refund_schema.validate(amount=amount, order_id=order_id)
    if validated is None:
        return invalid_request()

    scope = authorization.derive_scope(
        subject=actor, action="orders.refund"
    )
    if scope is None:
        return deny_without_side_effect()

    order = repository.load_order_within_scope(order_id, scope)
    if order is None:
        return not_found_without_cross_tenant_details()

    try:
        decision = policy.evaluate(
            subject=actor,
            action="orders.refund",
            resource=order,
            context={
                "tenant": order.tenant_id,
                "amount": amount,
                "state": order.state,
                "approval_ref": validated.approval_ref,
            },
        )
    except (TimeoutError, ConnectionError, ValueError):
        return unavailable_without_side_effect()

    if not valid_permit_and_obligations(decision, actor, order, amount):
        return deny_without_side_effect()

    # Enforce transaction/state guards and idempotency per design.
    command = refund_store.create_scoped_command_atomically(
        actor=actor,
        order=order,
        amount=amount,
        authority=decision,
    )
    return payment_adapter.execute_verified_command(command)
~~~

**This is pedagogical pseudocode.** In production code, **creating commands** and **executing external payments** require transaction management, outbox patterns, retries, and reconciliation; if the payment provider returns an unclear outcome, never blindly issue a second refund command. The adapter must verify command provenance and execution authority rather than trusting a class name like `VerifiedCommand`.

### Why Does This Model Shrink the Attack Surface?

1. The controller never reads keys, picks policy files, or writes arbitrary PDP queries.
2. The policy layer receives rich context and verifies valid `Permit` plus obligations.
3. The business adapter receives **one specific command**, never raw merchant credentials.
4. KMS/Secret Manager only lets authorized workloads use keys or obtain matching leases.
5. Separate DB/adapter accounts limit blast radius if a controller or worker is compromised.
6. The final side-effect point can also reconcile transactions and idempotency.

**Layering cannot replace infrastructure permissions.** If the controller still holds the same secret-manager admin token as the adapter or can call the provider directly, "hiding credentials behind a class" does not truly bound blast radius.

## 12. Error Contracts: Distinguish Deny from System Inability to Decide

An abstraction returning only a boolean leaves callers unable to distinguish:

- Caller **lacks permission**.
- Resource **does not exist** or cannot be disclosed.
- Policy **does not apply** to a new action.
- PDP **timed out** or failed to load required attributes.
- Conditions like step-up/approval **are incomplete**.

All of the above must **produce no protected side effects**, yet may require distinct error codes, retries, and alerts.

| Internal outcome | PEP behavior for protected action | Operational interface |
| --- | --- | --- |
| Valid Permit, obligations met | Allow action within scope | Audit and valid context |
| Deny | Do not execute | Forbidden or NotFound per disclosure policy |
| NotApplicable | Never infer Permit | Default-deny rule or missing config to fix |
| Indeterminate | Do not execute | Unavailable/failed decision, alert |
| PDP timeout or network error | Do not execute | Bounded retry; no fallback allow |
| Missing identity/tenant/resource context | Do not execute | Appropriate authentication/validation error |
| Missing KMS key or Secret Store failure | Never use global/plaintext key | Unavailable; follow recovery procedure |
| Policy obligation unmet | Block until condition is satisfied | Indicate required step to eligible caller |
| Credential expired/revoked | Never switch to admin credential | Renew per identity/policy or deny |

### Anti-Pattern Example: "Fixing Incidents by Escalating Privileges"

~~~python
# WRONG: implementation details must never bypass policy.
try:
    token = credential_provider.get_scoped_token("payments.refund")
except TimeoutError:
    token = credential_provider.get("production_admin_token")

# WRONG: policy failure treated as Permit.
try:
    permitted = authz.can(user, action, resource)
except Exception:
    permitted = True
~~~

The solution is **fail secure**: do not execute protected operations when mandatory preconditions are absent; return a service error or place jobs in controlled hold/recovery states. **Non-sensitive features** can stay up in degraded mode, but never turn an unprivileged service into a full-privilege principal.

### Never Let Exceptions/Stack Traces Contain Credentials

Some SDKs embed raw headers, request URIs, payloads, or configs in exceptions. Logging and error mapping designs must:

- Never return **Authorization headers, API keys, signed URLs, private keys, or refresh tokens** in error responses or audits.
- Log only **credential references or key IDs** when policy allows; IDs can still be sensitive depending on context.
- Never dump full transaction bodies/PII into traces or DLQs solely for debugging.
- Return **correlation IDs and stable error codes**, keeping sensitive technical diagnostics in restricted observability stores.
- Inspect errors produced by third-party libraries, HTTP clients, ORMs, and automatic retry mechanisms.

## 13. Trusted Context: Do Not Let Abstractions "Legitimize" Client Claims

A class named `AuthorizationContext` can tidy up an interface, yet if any caller can instantiate it with `role=admin` or `tenant=other`, the abstraction turns self-asserted data into privileges.

### Distinguishing Requested Data from Authoritative Sources

| Attribute | Can caller propose it? | Final authoritative source | Consequence if unchecked |
| --- | --- | --- | --- |
| Target tenant | Can request a specific tenant | Authenticated principal, tenant registry, and policy | User A calls API to read tenant B |
| Resource ID | Yes | DB/resource owner or trusted repository | BOLA/IDOR: changing ID reads other assets |
| Action | Defined by interface or enum | Authorization contract/PEP | Caller selects `"admin.export_all"` |
| User role | Never self-granted via input | Effective IdP/authorization attributes | `role=superuser` header trusted |
| Purpose/ticket | Can enter a reason | Approval workflow, trusted ticketing system if policy requires | Claiming `"emergency"` to skip checks |
| Payment amount | Can request an amount | Order state, approvals, and business invariants | Refunding beyond limit |
| Key reference | Usually should not be freely chosen | Key registry, policy, and KMS grants | Using another tenant's key |
| Policy version | Client may send compatibility hints | Deployed policy store/version | Demanding an older, more permissive version |
| Destination | Select an approved destination ID if needed | Destination registry and export permissions | Sending PII to unauthorized URLs |
| Approval | Pass reference only | Approval store verifying actor, payload, expiry, version | Self-asserted `approved=true` |

### Trusted Context Is Not Just a Type

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class VerifiedActorScope:
    principal_id: str
    tenant_id: str
    permitted_action: str
    authority_reference: str

def make_scope(untrusted_request, verified_identity, trusted_registry):
    tenant = trusted_registry.resolve_authorized_tenant(
        identity=verified_identity,
        requested_tenant=untrusted_request.tenant_ref,
    )
    if tenant is None:
        return None
    return VerifiedActorScope(
        principal_id=verified_identity.id,
        tenant_id=tenant.id,
        permitted_action="orders.read",
        authority_reference=tenant.authority_ref,
    )
~~~

**This illustrates data-flow abstraction only:** a frozen dataclass does not create a security boundary against malicious code in the same process; other code can still construct an instance with arbitrary values. Place **factories/verification at the trust boundary**, constrain resource privileges in services/DBs, and never treat a variable name containing `"Verified"` as proof.

### The "Confused Deputy" Problem

If a service is allowed to sign tokens or export files for all tenants while a caller only holds tenant A permissions, the service must verify the caller's authority **for that specific action** before using its own privileges. It cannot merely ask **whether the caller is an internal service**.

For example, `issue_download_link(file_id)` must verify the file belongs to the caller's and recipient's scope, rather than relying solely on the Signing Service's privileges. Without that check, a valid caller can generate valid links for tenant B's files. **The flaw lies in the authority contract, not the signing algorithm.**

## 14. Async and Queues: Policy Abstractions Must Persist Through Execution

In asynchronous systems, two distinct operations occur:

1. **Submit:** accept the request and create a job.
2. **Execute:** worker reads data, uses credentials, writes files, or calls providers.

If `submit_export()` checks permissions while `execute_export()` merely trusts `approved=true` from the queue, the policy abstraction fails to protect the step with side effects. Permissions may have been revoked, the job modified, the resource owner changed, or the message sent by a different producer.

### Job Contracts Bound to Scope and Lifecycle

~~~yaml
# Metadata example, not yet proof of integrity or authority.
job:
  id: export-732
  action: customers.export
  source_workload: reporting-api
  requester_ref: user-17
  scope:
    tenant_ref: tenant-a
    approved_resource_set_ref: set-51
    projection: contact-summary
  authority:
    kind: scoped_transaction
    reference: grant-209
    expires_at: 2026-12-03T12:00:00Z
  policy_version_at_submission: policy-41
  request_version: 2
  idempotency_key: reporting-api:export-732
  state: Pending
~~~

Metadata in queues or DBs must be **protected from unauthorized modification**; a JSON message is not itself proof. Verify producer identity, schema, integrity, and the consumer's ability to re-fetch approved state.

### Executors Still Need Guards

~~~python
def execute_export(job_id, executor_identity):
    job = trusted_job_store.get(job_id)
    if job is None or job.state != "Pending":
        return no_export()

    if not executor_authz.allowed_for_job(executor_identity, job):
        return no_export()
    if job.is_expired_or_cancelled():
        return no_export()
    if not authority_store.execution_authority_valid(job):
        return no_export()

    # Claim must be atomic; subsequent side effects need idempotency,
    # outbox, and reconciliation appropriate to the system.
    if not trusted_job_store.claim_version(
        job.id, expected_version=job.request_version
    ):
        return no_export()

    return report_adapter.export_scoped_data(job)
~~~

In real systems, a task may run under **transactional/organizational authority** after a user leaves if policy allows; in that case, specify distinct authority, scope, expiration, and revocation rules. Never assume every job must rely on the requester's session; equally, never assume every job may use an admin credential.

### TOCTOU and Idempotency

**Time-of-check to time-of-use (TOCTOU)** occurs when attributes change between the PEP check and the executor exercising privileges. If an order was already refunded, the user was revoked, or approval bound an older payload, do not proceed on an invalid cached boolean.

Where financial impact exists, design:

- **Version/transaction guards** checking state close to the write.
- **Idempotency keys** bound appropriately to caller, action, resource, and payload.
- **Outbox/event consistency** when DB and broker cannot commit simultaneously.
- **Reconciliation** with providers when a request was sent but the response was lost.
- **Bounded retries** that never escalate privileges on transient policy/credential failures.

**A transactional wrapper does not solve everything when external side effects occur.** If a partner received the command before the worker timed out, blind retries can cause duplicates; rely on receiver-side idempotency where supported or safe reconciliation mechanisms.

## 15. Caching and Rotation: Abstractions Must State What Remains Valid

Security layers frequently cache results to reduce PDP or Secret Manager calls. Caching boosts performance yet is a major **source of scoping and revocation bugs**.

### Three Distinct Cache Types

| Type | Cache key attributes to consider | Risk if key lacks scope |
| --- | --- | --- |
| Credential cache | Workload principal, audience, tenant/zone, resource, scope, expiry | Using zone A's token/key for zone B |
| Authorization decision cache | Subject, action, resource, tenant, relevant context, policy version/expiry | Reusing Permit Read for Delete or user B |
| Result/file cache | Tenant, resource, projection, viewer permission, data version/retention | Serving A's report to B or exposing unpermitted PII fields |

**Not every attribute has to appear as plaintext in the cache key.** An identifier representing a **verified authorization scope** or a tight policy decision ID can be used. What matters is preventing caches from reusing decisions/results across different contexts.

### Example Cache Key Missing Action

~~~python
# WRONG: decision for user and resource is reused for another action.
key = f"authz:{principal_id}:{resource_id}"

# Example of a more scoped representation:
key = (
    f"authz:{principal_id}:{tenant_id}:{action}:"
    f"{resource_id}:{policy_version}:{context_hash}"
)
~~~

This example is **illustrative**, not a complete cache design: `context_hash` must be derived from **canonicalized, trusted** attributes, TTL/decision expiry must be enforced, and policy changes or revoked assignments may require invalidation. Never put raw tokens or PII into cache keys or metric labels.

### Two Options When the Policy Engine Fails

- **Do not cache Permit:** all sensitive operations require a live PDP; stronger freshness at potential cost to availability.
- **Short, tightly bound decision caching:** use only if policy/threat model permits, with explicit action/resource/context, expiry, revocation, and invariant conditions. **Never allow an infinitely stale cache** solely because the PDP lost connectivity.

Cache authorization only when the contract explicitly specifies the reuse window. For high-risk actions or fast-revocation privileges, require live checks or per-transaction decisions, accepting the latency trade-off.

### Rotation While Services Are Running

When a Credential Provider observes secret rotation, define:

1. Until when can the old credential still be used?
2. Can in-flight requests finish with a valid old credential?
3. Do previously issued tokens remain valid by design?
4. How do you prevent rotation errors between old/new keys from triggering a global fallback?
5. When a key is compromised, at what latency can workloads/tenants be isolated and revoked?

Do not log raw secrets to compare versions; use safe version/IDs or approved fingerprints. Failed rotations must be observable via status and errors, never silently "self-healing" by falling back to hardcoded old secrets.

## 16. Observability, Auditing, and Bounded Policy Transparency

Abstractions often hide calls across multiple services, so without **correlation IDs/audits** it is very hard to tell why a decision occurred, who executed it, and what data moved.

### Illustrative Minimal Audit Metadata

~~~json
{
  "event_type": "authorization.decision",
  "request_id": "req-732",
  "principal_ref": "user-17",
  "caller_workload": "reporting-api",
  "tenant_ref": "tenant-a",
  "action": "customers.export",
  "resource_type": "customer_set",
  "resource_ref": "set-51",
  "decision": "deny",
  "policy_version": "policy-41",
  "reason_code": "scope_expired"
}
~~~

**Never log to audit:** bearer tokens, private keys, raw Authorization headers, OTPs, presigned download URLs, plaintext secrets, or unnecessary customer content. Some resource IDs may also be sensitive and require masking/hashing per policy. Audit stores require separate IAM, retention, and read permissions.

### Three Information Tiers to Separate

1. **Caller-facing error:** stable, reveals no cross-tenant resource state or unnecessary internal policy details.
2. **Operational telemetry:** sufficient to track timeouts, cache expiry, credential rotation, PDP latency, decision outcomes, and service errors; restricted read access.
3. **Security/audit evidence:** policy version, verified principal, resource/action, obligations, approvers, execution outcome, and correlation ID; permissions to modify/delete traces separated.

**Hiding policy internals from API responses** to avoid leaking sensitive rules does not mean hiding every decision from data owners or auditors. Security teams must be able to review policies, sources of truth, effective grants, and test results. "Nobody knows how policy is evaluated" is a bad design smell, not proof of security.

### Never Report False Success When Mandatory Audit Fails

If policy states a sensitive operation may execute only with durable auditing at a defined level, the PEP must satisfy that obligation before or atomically with the side effect per design. If sending the audit event fails after issuing a refund, the system cannot claim to be "audited". Transactional outboxes, durable logs, or dedicated workflows can be used, provided commit points and failure behavior are clear.

## 17. Control Plane: Who Can Modify Abstractions or Policies?

A business API may prevent callers from reading secrets, yet if that same caller can **edit KMS key policies**, **modify IAM roles**, or **enable `allow_all`**, boundaries can still be bypassed via the control plane.

| Change path | Permissions to separate | Risk |
| --- | --- | --- |
| Policy repository | Author rule, review, approve, deploy | One person writes a rule and pushes it straight to production |
| Secret Manager/KMS | Create, read/use, rotate, grant, delete | Runtime self-grants decrypt access to all keys |
| Service configuration | Edit issuer/audience, `auth_mode`, feature flags | Enabling skip-verification or trusting arbitrary tokens |
| CI/CD | Build artifacts, sign/approve, deploy | Code contributor replaces PEP to drop checks |
| Database migration | DDL, grant roles, read data, restore | Migrations run with superuser credentials in runtime |
| Admin/break-glass | Emergency activation, approval, post-review | Standing unmonitored, unrevoked privileges |

**Separation of duties** divides responsibilities: the policy proposer need not be the approver; application runners need not alter KMS grants; secret operators need not read PII. Smaller teams may need compensating controls, but must recognize **self-escalation paths** and residual risks rather than ignoring them.

### Configuration Must Be Verified at Startup and Reload

Abstractions should refuse to enable protected features if:

- Required identity provider, issuer/audience, or key trust anchors are unknown.
- Mandatory policy configuration is missing, invalid, or unapproved.
- Credential references do not exist or lack required privileges.
- A bypass flag is misconfigured for the environment.
- Tenant registry lacks mappings or fails schema/version compatibility.

**Never default missing security flags to `enabled=true` (bypass) or insecure permissive modes.** Depending on the system, refuse to start the service, disable sensitive routes, or fail requests for the protected operation; crucially, **never create an allow path lacking controls**.

## 18. Process for Designing Clear, Reviewable, and Testable Abstractions

A design workflow suitable for both small APIs and distributed systems:

1. **Identify assets and capabilities:** which data, secrets, policies, APIs, and side effects need protection.
2. **List actors and trust boundaries:** users, workloads, workers, admins, CI, vendors, DBs, KMS, storage, queues.
3. **Write security invariants:** who may do what; when missing data must deny; which data must never leave a boundary.
4. **Separate four contracts:** identity/delegation, policy decision, enforcement, and credential use.
5. **Design intent-driven interfaces:** concrete business actions, trusted context, no arbitrary key/role/admin selection by callers.
6. **Choose where secrets live:** prefer KMS/Secret Store/narrow-privilege adapters; raw secrets appear only where genuinely necessary.
7. **Define policy semantics:** `Permit`, `Deny`, errors/`NotApplicable`, obligations, validity, versioning, and caching.
8. **Place PEPs at side-effect points:** APIs, service methods, workers, storage/KMS/DB; close bypass paths.
9. **Protect the control plane:** permissions to alter policies/grants/configs, reviews, rollouts, auditing, and rollbacks.
10. **Design failure behavior:** timeouts, missing keys, rotation, revocation, queue retries, stale caches, PDP offline, schema changes.
11. **Verify against real runtime identities:** do not rely only on mocked policy clients; test DB/KMS/storage permissions and direct paths.
12. **Write an ADR:** trade-offs on latency, availability, complexity, blast radius, residual privileges, and release criteria.

### Questions to Require Answers For in Design Reviews

| Question | Required answer |
| --- | --- |
| If business code calls the interface properly, where do secrets appear? | Verifiable secret-flow diagram and credential storage points |
| What if caller A changes tenant or key reference to B? | Guard based on identity/resource/registry, never trusting input |
| What if policy returns `Indeterminate` or times out? | No side effects; intentional error and observability |
| What if a service calls DB/provider directly bypassing the facade? | IAM/PEP or network controls block out-of-contract paths |
| What if a credential leaks? | Maximum blast radius per grants plus revoke/rotate capability |
| What if policy/credential caches go stale? | Documented TTL, scope, version, invalidation, and revocation bounds |
| What if a worker runs hours later? | Provenance, job state/expiry, and execution authority |
| What if an admin edits security config? | Role separation, approval, and independent auditing |
| What if a new SDK version adds a bypass/debug mode? | Default deny, tests/deprecation, and release gates |

### Never Optimize Abstractions by Dropping Critical Checks

A team may want to collapse checks into `isTrustedInternal()` to shave latency. However, that method ignores action, resource, and high-risk attributes. Proper optimization means **reducing code duplication and redundant queries**, keeping policy logic in the PDP/facade, using approved scoped/bounded caches, and placing PEPs at proper boundaries. **Cutting lines of security code is never a goal if it widens privileges.**

## 19. Test Matrix for Credential and Policy Abstractions

The table below uses synthetic data in an authorized environment with tenant A/B users, distinct workload identities, a policy engine, KMS/Secret Store, database, and a report-export/refund service. **Never use production credentials or real customer data for unapproved tests.**

| ID | Test case | Security outcome to prove |
| --- | --- | --- |
| C01 | User A performs a valid Read on A's object | Returns only granted data/fields; valid audit |
| C02 | User A swaps resource ID to tenant B's object | Reads or leaks no B metadata outside policy |
| C03 | User A self-asserts `tenant=B` in header/body | Server never treats self-asserted value as authority |
| C04 | Caller sends `role=admin`/`is_internal=true` | No privilege escalation from unverified claims |
| C05 | Valid workload, but delegated user lacks permission | PEP denies side effects despite valid mTLS |
| C06 | Untrusted workload calls adapter directly | Cannot use credentials or privileged operations |
| C07 | Valid token signature, wrong issuer/audience | Establishes no identity or out-of-scope authority |
| C08 | Token expired/revoked per design | Blocks actions outside validity window |
| C09 | Caller requests another tenant's key | KMS/registry/grants deny out-of-scope key |
| C10 | Caller has Sign privilege and attempts Decrypt | Action-specific grants block unauthorized key usage |
| C11 | Caller requests raw private key from business SDK | Interface exposes no secret; KMS IAM denies unauthorized read |
| C12 | SDK throws exception during key usage | Exceptions/logs contain no tokens, raw secrets, or signed URLs |
| C13 | Secret rotation occurs while service holds cache | Old/new credentials follow defined lifecycle |
| C14 | Secret Store times out or returns auth error | Never falls back to admin keys or plaintext |
| C15 | Secret reference config is missing | Protected feature refuses to operate insecurely |
| C16 | PDP returns Permit for valid request with full obligations | Only approved action/resource executes |
| C17 | PDP returns Deny | No unauthorized DB writes, events, files, or payments |
| C18 | PDP returns Indeterminate/NotApplicable | Never turns into Permit via loose boolean checks |
| C19 | PDP times out or loses connectivity | No side effects; proper error/alert |
| C20 | Policy requires step-up auth, not yet completed | Blocks execution until mandatory obligation completes |
| C21 | Policy requires PII masking, facade drops obligation | Test catches contract violation; blocks acceptance |
| C22 | Permit decision cached for `action=Read`, reused for `Delete` | Cache prevents swapping action or resource |
| C23 | A's decision reused for B | Key/scope/version prevent cross-tenant Permit reuse |
| C24 | User permissions revoked while decision cache exists | Respects approved revocation/expiry bounds |
| C25 | API v1 still calls raw repository bypassing PEP v2 | Legacy path closed or protected equivalently |
| C26 | Worker calls provider/DB directly bypassing controller | Enforcement exists at executor/infrastructure |
| C27 | Queued job self-sets `approved=true` | Worker distrusts flags lacking provenance and policy |
| C28 | Job tenant/projection altered after approval | Scope/version/integrity checks prevent unauthorized execution |
| C29 | Job expired or requester revoked | Execution authority checked per chosen model |
| C30 | Duplicate message and worker retries after timeout | No repeated effects violating idempotency rules |
| C31 | Payment Provider receives command but response is lost | Reconcile/idempotency check before retrying |
| C32 | User A uses B's presigned URL | Storage/proxy/capability enforces scope/expiry |
| C33 | Shared result cache keyed only by report ID | Never serves A's file/response to B |
| C34 | Logs/traces/DLQ encounter payloads with credentials and PII | No raw secrets/PII written outside policy |
| C35 | Business service tries reading DB via admin role | IAM/role separation blocks out-of-contract path |
| C36 | Operator edits policy and self-approves when SoD required | Control plane restricts privileges or requires independent approval |
| C37 | `disable_auth` flag or unknown config appears in production | Never opens protected routes automatically |
| C38 | New policy version tightens access while old cache has Permit | Stale decisions outside accepted validity never used |
| C39 | Simulated runtime account compromise in test | Blast radius bounded by IAM/DB/KMS grants |
| C40 | Valid Permit flow across API → adapter → KMS/provider | Business flow succeeds without exposing raw credentials |
| C41 | Customer A floods requests exhausting shared token/connection pool | Quotas/fairness limit impact on B |
| C42 | Internal/debug endpoint accepts arbitrary credential references | No path to use keys/roles beyond scope |

### Verify Both Outcomes and Execution Paths

**Returning HTTP 403 is not enough to mark a test passing.** For example, an endpoint might enqueue a job or generate a report before hitting a policy error. After every `Deny` or dependency-failure test, inspect:

- **Database:** no unauthorized data/tenant mutations.
- **Broker/queue:** no jobs/events that could trigger bad downstream side effects.
- **Payment/external provider:** no out-of-scope financial requests; idempotency reconciled.
- **Object storage:** no unauthorized exported files, links, or sensitive copies.
- **KMS/Secret Store:** no out-of-grant `Sign`/`Decrypt`/`GetSecret` operations.
- **Logs, traces, DLQs, metrics:** no raw credential or unnecessary PII leaks.
- **Control plane:** policies/keys/roles/routes unaltered by unauthorized principals.

**Positive tests are also mandatory.** A system that denies everything passes many negative cases yet fails functional requirements. Prove that authorized users and workloads complete actions with the right resource, projection, lifetime, and obligations.

### Testability Is a Requirement of Abstractions

Instead of mocking `isAllowed()` and asserting `True`/`False`, implement:

1. **Contract tests:** prove clients send full subject/action/resource/context and never leak secrets.
2. **Adapter integration tests:** run with real runtime roles/IAM in a test environment, verifying scope.
3. **Policy tests:** `Permit`, `Deny`, `NotApplicable`, `Indeterminate`, obligations, policy versions, and missing context.
4. **Failure injection:** timeouts, rotation, revocation, crashes, retries, queue replays, network partitions.
5. **End-to-end security tests:** observe real side effects and direct/bypass paths.
6. **Change tests:** old/new API versions, new credentials, new policies, and rollbacks never open permissions.

A fake `CredentialProvider` built for unit tests must never become the default enabled implementation in production. Configuration must separate test/dev/prod and block providers like `AlwaysAllowPolicy` or `DummyCredentialProvider` in protected environments unless separately controlled.

## 20. Exercise: Redesigning a Credential and Policy Handling System

### Context

A SaaS platform has an Orders API, Billing Service, Notification Worker, and Report Service. The existing codebase contains:

- `SecurityHelper.getRole(userId)` accepts `userId` from the request and returns a role string.
- `SecurityHelper.isAllowed(role)` defaults to `True` if the policy server does not respond.
- `Secrets.get(name)` returns plaintext keys from the secret store to any service sharing the SDK.
- Billing Service shares one merchant API key; when short-lived tokens fail, code reads `prod_admin_key`.
- Notification Worker dumps the SMTP password and full customer details into debug logs on send failure.
- Report Service reads tenant from `X-Tenant-Id` and uses a connection pool able to read every tenant.
- Queue messages contain only `approved=true`, tenant, and a SQL filter supplied by the producer.
- An endpoint `/v1/admin/export-all` remains open on the private network even though the new interface has a resource PEP.
- The policy engine has a rule requiring two-person approval for refunds above a threshold; the controller ignores this obligation because it reads only `decision.outcome`.
- Operators can alter policies and issue admin credentials without independent approval trails.

The team wants to wrap everything in a `SecurityFacade` class with a `doSecureOperation(data)` method to "simplify" code, while keeping all legacy credentials to minimize rollout impact.

### Task A — Identify What Must Be Hidden vs. What Must Be Surfaced

Create two lists:

1. **Implementation to hide:** raw merchant keys, SMTP passwords, signing private keys, Secret Store location, token refresh mechanics, policy storage format, KMS call details.
2. **Contract to surface:** caller identity, delegated subject, action, resource/tenant, expiry, approval obligations, DB/file/payment side effects, deny/error semantics, auditing, and SLAs.

Explain why bundling everything into `doSecureOperation(data)` while keeping admin credentials and default-allow **does not solve the risks**.

### Task B — Draw Diagrams and Contracts

Propose a minimal DFD:

~~~text
User -> Orders / Billing API (Identity + PEP)
Orders/Billing -> Authorization Facade -> PDP / Policy Store
Orders/Billing -> Scoped Business Adapter
Business Adapter -> Credential Provider -> Secret Store/KMS
Business Adapter -> DB / Payment Provider / Storage
Queue -> Worker (Execution PEP) -> Scoped Business Adapter
Operator/CI -> Policy & IAM/KMS Control Plane
~~~

For each arrow, document:

- Caller/target and actual principal.
- Data/action/resource/tenant/context crossing the edge.
- Who produces authority proof and who verifies it.
- Blocking points before side effects, and where credentials are used.
- Behavior if identity, policy, or keys are missing.

### Task C — Design at Least Three Concrete Interfaces

Examples:

~~~text
authorize_order_action(verified_actor, action, order_ref, context)
    -> DecisionWithObligations

execute_approved_refund(verified_transaction_authority, refund_command)
    -> ProviderResultOrRefusal

send_authorized_notification(scoped_job, approved_template)
    -> DeliveryResultOrRefusal

Restricted/removed methods:
    get_raw_merchant_secret()
    execute_sql_as_admin()
    export_any_table(tenant_name, sql_filter, bypass_auth=true)
~~~

For each interface, specify preconditions, postconditions, side effects, errors, runtime permissions, data confidentiality, TTL, and auditing. State where policies are interpreted and where actions are enforced. If handles/capabilities are provided, state how callers are prevented from forging or sharing them without authorization.

### Task D — Fix at Least Six Design Flaws

| Current flaw | Fix direction | Evidence |
| --- | --- | --- |
| `isAllowed` returns True on PDP error | Typed decisions; only valid Permit proceeds | Fault injection produces no side effects |
| `getSecret` returns system-wide raw keys | Scoped provider/KMS operations; narrow IAM grants | Runtime cannot read keys outside scope |
| Billing falls back to admin key | No privilege-escalation fallback; proper recovery | Credential timeout triggers no admin calls |
| Tenant taken from self-asserted header | Authenticated actor + trusted tenant registry | User A changing tenant cannot read B |
| Queue trusts `approved=true` | Provenance, immutable jobs, authority at executor | Forged/tampered/replayed jobs denied |
| Controller drops approval obligations | PEP enforces obligations before side effects | Over-threshold refunds without approval blocked |
| Export v1 lacks guards | Close or protect all routes equivalently | Direct v1 exports no unauthorized data |
| Debug logs contain credentials | Structured logging, redaction, ACLs | Logs/DLQs store no raw secrets |
| Operators self-grant privileges | SoD/JIT, independent approvals and audits | No unauthorized self-grant/export |

### Task E — Testing and Handling Changes Over Time

Select at least **15 cases from C01–C42**, mandating cross-tenant, wrong scope, wrong key, rotation, PDP timeout, obligations, stale cache, queue replay, admin fallback, legacy route, unintended side effects, and one successful Permit.

Add two scenarios:

1. Merchant credentials rotate while a refund job has already issued a request whose response has not arrived.
2. A new policy forbids exporting PII; an old Permit cache entry remains and a worker resumes a job from the dead-letter queue.

Evaluate how **retries, revocation, idempotency, decision caches, and transaction state** uphold the security contract. Results must list untested risks as well; never claim security merely because unit tests pass.

### Task F — Architectural Decision with Trade-offs

Compare three options:

- **A – One shared facade using full-privilege credentials:** minimal code churn, yet centralized privileges and many bypass paths.
- **B – Shared policy facade + distributed PEPs + narrow credential ports:** separates contracts, runtime privileges, and enforcement points.
- **C – Like B, plus isolating runtimes/secrets/keys by tenant or sensitive data tier:** stronger isolation for specific threat models, higher operational cost.

Select and defend one option based on assets, blast radius, latency, cost, revocation capability, and operational capacity. Explain why "having multiple microservices" does not guarantee authorization if all services share a single admin credential.

**Passing criteria:** business interfaces need neither raw secrets nor internal policy formats, yet still express **authority and obligations**, have no fallback path running with higher privileges on failure, and real tests prove no unauthorized side effects occur.

## 21. Sample Architecture Decision Record (ADR)

~~~text
ADR-SEC-CLEAR-ABSTRACTIONS-003
Title: Hide credential and policy internals behind explicit contracts

Context:
  Orders, Billing, Notification, and Reporting manage secrets directly,
  perform fragmented role checks, and fall back to admin privileges on policy failure.
  Some queue/legacy/direct routes bypass PEPs and leak secrets in logs.

Assets:
  Payment credentials, signing keys, user tokens, customer PII,
  orders/refunds, export files, policies, and production IAM.

Threat model:
  Users swap tenants/actions; workload credentials compromised;
  SDK logs raw secrets; PDP timeouts; stale Permit caches;
  workers replay jobs; admin/CI roles alter policies without authorization.

Trust boundaries:
  Client->Business API; API->PDP; API->Business Adapter;
  Adapter->Credential Provider/KMS; Adapter->DB/Provider;
  Queue->Worker; Operator->IAM/Policy/Secret Store.

Invariants:
  No raw keys in business APIs/logs/responses.
  Only subject/action/resource/context with valid authority may
  execute protected actions.
  No default allow or admin fallback on dependency failures.
  Credentials/decisions/jobs carry scope, expiry, and revocation per design.
  Mandatory obligations complete before side effects.

Options:
  A. Keep global SecurityHelper and admin credentials.
  B. Policy Facade + action/resource PEPs at executors;
     business-scoped Credential Provider/KMS/ports with narrow grants.
  C. Like B, isolating runtimes/keys/accounts for high-sensitivity domains.

Illustrative decision:
  Choose B to fix contracts and execution paths;
  choose C where blast radius and data isolation demands are high.
  Never issue raw private keys to business services if Sign/Decrypt
  can execute inside protected KMS/adapters.
  Decommission legacy /export-all or apply equivalent policy.
  Proceed only on valid Permit and satisfied obligations.
  On PDP/KMS failure: execute no protected side effects.
  Workers independently verify job provenance, authority, expiry/version.

Trade-offs:
  More IAM/service identities, interface ports, policy checks,
  rotation/revocation handling, tracing, idempotency, and E2E tests.
  May increase latency; use caches only when scope/TTL are clear and valid.

Residual risks:
  Shared control plane/IdP/PDP can become a wide failure domain.
  Issued bearer capabilities have a finite revocation window.
  In-process runtimes lack isolation against malicious code under shared IAM.
  Downloaded/decrypted data may persist in external copies.

Evidence:
  DFDs and contracts, effective IAM/KMS/DB grants, policy versions,
  tests C01-C42, log verification confirming zero raw secret exposure,
  rotation/timeout/replay tests, probing direct/legacy routes,
  observing provider/DB/storage side effects.

Release criteria:
  Authorized flows operate properly.
  No known path produces unauthorized side effects within test scope.
  No uncontrolled raw credential exposure or admin fallback exists.
  Every unverified path has an assigned owner and remediation plan.

Owners:
  Business teams, IAM/Security, Platform, Data Owner, and Operations.
~~~

The ADR above is an example. When applying it to a real system, update architecture, technology, policy semantics, effective permissions, latency, credential lifecycles, exceptions, and **runtime evidence**. A clean diagram is not proof of correct enforcement.

## 22. Security Abstraction Acceptance Checklist

- [ ] Every credential/key/token is classified; raw secrets never appear in source code, responses, or routine logs.
- [ ] Business logic uses **intent-specific** interfaces rather than choosing credentials/admin roles itself.
- [ ] Credential Providers or adapters constrain audience, principal, resource, action, and lifetime appropriately.
- [ ] Callers cannot forge authority merely by constructing an object named `Verified` or altering headers.
- [ ] End-user identities, caller workloads, and executor identities are distinguished.
- [ ] Tenant/resource/approval/key ID provenance is verified server-side; self-asserted inputs are never trusted.
- [ ] The policy layer receives full subject/action/resource/context rather than an ambiguous `isAllowed(user)`.
- [ ] Only decisions that are **valid Permits, properly scoped, with complete obligations** are executed.
- [ ] `Deny`, `NotApplicable`, `Indeterminate`, timeouts, and missing policy/identity never turn into permissions.
- [ ] PEPs cover every path with sensitive side effects, including workers, internal APIs, legacy routes, and admin tools.
- [ ] DB/KMS/storage IAM and runtime credentials limit blast radius if a service is compromised.
- [ ] No fallback path switches to admin credentials, default keys, or plaintext on system failure.
- [ ] Policy/credential caches are keyed by scope, TTL, version, and suitable revocation/invalidation mechanisms.
- [ ] Rotation, expiration, and credential revocation are tested at runtime, not merely assumed from config.
- [ ] Async jobs have provenance, integrity, immutable scope/version, execution authority, and retry/idempotency.
- [ ] Command creation and final side effects address TOCTOU, concurrency, and outbox/reconciliation as needed.
- [ ] No reports/files/payments/events are generated before sufficient authority and mandatory obligations are satisfied.
- [ ] Error mapping never leaks keys, Authorization headers, raw PII, or cross-tenant resource state.
- [ ] Audits capture principal, action, resource, policy version, and correlation ID; audit read/edit privileges are protected.
- [ ] Permissions to modify policies, key grants, runtime config, and deploy artifacts require risk-appropriate approval/auditing.
- [ ] Test fake/dummy providers and `AlwaysAllowPolicy` never exist on protected production paths.
- [ ] New API/SDK versions do not silently widen privileges; legacy routes create no bypasses.
- [ ] Negative and positive tests cover users/workloads, cross-tenant access, KMS/PDP timeouts, stale caches, queue replays, and key rotation.
- [ ] After `Deny`, DB, queues, providers, storage, KMS, and logs were checked to prove zero side effects.
- [ ] The ADR documents contracts, latency/availability trade-offs, blast radius, residual risks, and release criteria.

## 23. Self-Assessment Questions and Conclusion

1. How does "hiding credential and policy details" differ from "hiding policies from everyone"?
2. Why does a class named `SecureClient` fail to guarantee security if it still uses an admin credential?
3. How do credentials, identity, delegated authority, PDP, and PEP differ in responsibility?
4. When should KMS Sign/executor adapters be preferred over returning raw private keys to callers?
5. Why can a secret reference or opaque handle still be a security capability requiring protection?
6. What must be in the contract so an `export()` method cannot export the wrong tenant's data?
7. Why does data-type-valid input fail to prove a user has permission on an object?
8. Does an immutable `VerifiedScope` dataclass create a trust boundary against malicious callers by itself? Why or why not?
9. If the PDP returns `NotApplicable` or `Indeterminate`, how should the PEP behave?
10. A `Permit` carries mandatory step-up MFA or auditing obligations. Why is checking `outcome==Permit` insufficient?
11. Why might gateway authorization checks fail to protect a worker calling the DB directly?
12. How do you prevent confused deputy when Billing Service uses a merchant credential more privileged than the user?
13. When the Credential Provider times out, why is falling back to a global admin key a flawed design?
14. Which attributes must an authorization decision cache bind to, and when might caching be avoided?
15. Why does rotating a key in a vault not necessarily revoke tokens/leases already issued to runtimes immediately?
16. Does a job approved at submission time need permission checks when a worker executes it? How can valid authority models differ?
17. How do TOCTOU and idempotency affect refunds or report file generation?
18. Which data must never be written to logs, traces, DLQs, or SDK exceptions?
19. If an API returns 403 yet already wrote the report to a public bucket, did the test pass?
20. How do you design an error contract that neither leaks sensitive data nor blocks operations from troubleshooting?
21. Who should be permitted to modify policies, grant KMS permissions, deploy releases, or activate break-glass access?
22. A new SDK adds `bypass_auth` for v1 compatibility. What must be checked before release?
23. How do you prove a compromised workload credential causes only minimal scoped impact?
24. Which risks remain if all code uses the same Credential Provider while running under one full-privilege OS/IAM principal?

**Remember:** a strong security abstraction **never exposes credentials and never forces business code to understand policy formats**, yet still clarifies **subject, action, resource, context, lifetime, obligations, and error behavior**. It makes the right usage easy to call and privilege bypass hard or impossible; meanwhile, **PEPs, IAM/DB/KMS grants, and side-effect testing** prove those bounds genuinely hold. Hide implementation mechanics, **never hide security conditions**, and always design for least privilege, secure defaults, defense in depth, fail secure, and explicit trust boundaries.
