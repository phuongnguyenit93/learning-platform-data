# Trust Levels Between Components

## 1. Hierarchical Trust: Which Component Trusts Which, and to What Extent?

**Hierarchical trust** is a way of structuring **conditional trust relationships** among system components. A component may be trusted to **provide a specific type of evidence or perform a specific task**, but that does not mean it is permitted to perform every action on every resource.

For example: the API Gateway verifies an access token and forwards the request to the Orders Service. The Orders Service may trust that the Gateway performed an **agreed-upon authentication step**, provided the forwarding path and evidence are protected. However, the Orders Service **must not infer** that the user is authorized to refund every order. A refund decision also depends on which tenant owns the order, payment status, amount limits, approval requirements, and current authority.

In multi-layered architectures, confusion often arises from the claim: **"Service A is trusted, so trust everything A sends."** This turns a scoped trust relationship into a global privilege. If A is compromised or has a logic bug, the impact can propagate to B and then C, even though every component has network-level authentication.

The lesson **"Trust Levels Between Components"** belongs to the **Hierarchical trust** chapter of the **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES** module. Its content supports applying **least privilege**, **secure defaults**, **defense in depth**, and **fail-secure error handling**; identifying **trust boundaries**, reducing the **attack surface**, and evaluating architectural decisions before deployment.

By the end of this lesson, you can:

1. Distinguish **identity assurance**, **authority scope**, **data trustworthiness**, and **asset sensitivity**.
2. Diagram trust relationships across clients, gateways, services, queues, databases, KMS, partners, and the control plane.
3. Explicitly specify **which component is authorized to assert what**, based on what evidence, and within what validity scope.
4. Prevent unwarranted **transitive trust inheritance**, workload spoofing, confused deputy flaws, and privilege expansion during request forwarding.
5. Place appropriate PEPs, data controls, provenance checks, approval obligations, and fail-secure behavior at each boundary.
6. Design test scenarios, operational evidence, and ADRs for architectures with multiple trust levels.

### One Sentence to Remember

**Trust is a scoped commitment, not an exemption from verification.** "A authenticated B" does not automatically mean "B may act on behalf of user C," "data sent by B is always valid," or "every downstream system must trust B."

## 2. Distinguishing Four Dimensions Often Collapsed Into the Word "Trust"

If a design team places every component on a single "untrusted → trusted" scale, critical conditions are easily obscured. A service can have **high machine-identity trust** yet **no authority to read payment data**.

| Dimension | Right Question | Example | What Cannot Be Inferred |
| --- | --- | --- | --- |
| **Identity assurance** | What evidence proves the caller is principal X? | mTLS workload certificate, token with verified issuer/audience | Permission on any arbitrary resource |
| **Authorization / authority** | Which actions may principal X perform on which resources? | Orders Service may read orders belonging to a valid job | Permission to export all tenants or alter policies |
| **Data integrity / provenance** | Who produced the content, could it be tampered with, and is it semantically valid? | Validly signed event from Payment Provider | Event content necessarily matches transaction state |
| **Sensitivity / impact** | What is the consequence if data or an action is exposed/altered? | Payment details, private keys, production IAM | One control suffices for every asset class |

Additional dimensions can include data **freshness**, **revocation capability**, **trustworthiness of the execution environment**, **independence of approvers**, or **overload resilience**. These dimensions do not necessarily move together.

Concrete examples:

- A service authenticated via **mTLS** proves its workload identity, yet its request may still target the wrong tenant.
- A **validly signed** event proves integrity within the signature's scope, yet it may be an old event or inapplicable to the current state.
- A **legitimate admin** may be allowed to restart a service, yet must not be able to grant themselves permission to decrypt all customer data.
- A file in a **private bucket** still requires checks on who may receive a presigned URL or re-download it.

### Trust Is Not Transitive by Default

~~~text
User U --(signs in)--> Gateway G
Gateway G --(valid workload identity)--> Orders S
Orders S --(service credential)--> Payments P

Cannot infer:
U signed in => U is authorized to issue refunds;
G trusts U's token => P must trust every claim G forwards;
S can call P => S can request refunds for any transaction.
~~~

An inference is valid only when **policy, evidence, and delegation scope** permit it. The system must enforce checks at the corresponding boundaries rather than "elevating" privileges along the call chain.

## 3. How to Describe Trust Levels Without Creating a False Score

In a design document, levels can be named to **facilitate discussion**. The table below is solely an **illustrative system model**, not a universal standard applied to every product:

| Illustrative Level | Evidence / Characteristics | What May Be Accepted | What Must Still Be Checked |
| --- | --- | --- | --- |
| **T0 – Unverified** | Browser inputs, uploaded files, unauthenticated webhooks | Allowed to send requests to rate-limited public ingress | Identity, format, permissions, rate, content |
| **T1 – Authenticated source** | Valid user token/session or source identity | Caller identity known within the verified identity scope | Action/resource/tenant, expiration, business state |
| **T2 – Authenticated workload with contract** | Valid service identity, audience, and API method | Permitted to call granted interfaces per contract | Delegated authority, payload provenance, resource permissions |
| **T3 – Narrow-privilege executor** | Workload holding task-scoped DB/KMS/payment grants | Executes authorized side effects within scope | PEP decision, state, obligations, idempotency |
| **T4 – Control-plane principal** | Roles changing policies, keys, deployments, or backups | Conditional administrative operations | Approval, SoD, JIT, scope, audit, anti-self-elevation |

**Warning:** T4 is not "more trusted than" T3 in every respect. Someone permitted to update network policies is not necessarily permitted to read customer data. A T1 principal is not "promoted to T3" just because the request passes through three services. These are **types of relationships/authority**, not a staircase that grants inherited access to everything below.

### Use Relational Trust Profiles

Instead of writing "Payment Adapter: trust level = high," write:

~~~yaml
# Reference format for review, not a runtime policy.
trust_relation:
  from: orders-service
  to: payment-adapter
  assertion_accepted:
    - workload_identity_verified
    - request_schema_version
  action_allowlist:
    - payments.refund.request
  resource_scope:
    - payment_reference_bound_to_authorized_order
  evidence_required:
    - authenticated_service_identity
    - verified_order_tenant_and_state
    - valid_refund_approval_if_required
  not_inherited:
    - unrestricted_customer_export
    - payment_secret_read
    - policy_administration
  failure_behavior: deny_without_payment_side_effect
  owner: payments-team
~~~

Such a record makes **what is trusted** and **what is not trusted** explicit to the team. The illustrative record does not enforce itself: corresponding policy configuration, PEPs, IAM, and tests must exist.

## 4. Reference Architecture: Multi-Trust-Zone Component Chain

Consider a multi-tenant ordering platform. The customer browser, Orders API, Payment Adapter, queue, worker, DB, KMS, and admin/CI do not share the same privileges or data sources.

~~~mermaid
flowchart LR
    subgraph Z0["Z0 - External clients and partners"]
        USER[Customer browser]
        PSP[Payment Provider]
    end
    subgraph Z1["Z1 - Ingress and source verification"]
        GW[API Gateway]
        WH[Webhook Receiver]
    end
    subgraph Z2["Z2 - Business workloads"]
        ORD[Orders Service / PEP]
        PAY[Payment Adapter / PEP]
        Q[(Event Queue)]
        WORK[Refund or Report Worker / PEP]
    end
    subgraph Z3["Z3 - Protected resources"]
        DB[(Orders DB)]
        KEYS[Secret and Key Store]
        FILE[(Private Report Storage)]
    end
    subgraph Z4["Z4 - Control plane"]
        OPS[Operator and CI/CD]
        IAM[Policy and IAM]
    end
    USER -->|B1| GW
    GW -->|B2| ORD
    ORD -->|B3| DB
    ORD -->|B4| PAY
    PAY -->|B5| KEYS
    PAY -->|B6: authorized request| PSP
    PSP -->|B7: event| WH
    WH -->|B8: verify then enqueue| Q
    ORD -->|B9: scoped job| Q
    Q -->|B10| WORK
    WORK -->|B11| DB
    WORK -->|B12| FILE
    OPS -->|B13| IAM
    IAM -.->|Grants and policy| ORD
    IAM -.->|Grants and policy| PAY
    IAM -.->|Grants and policy| WORK
~~~

B1–B13 are reference labels. Trust paths must be analyzed by **asset and action**, not merely by the presence of an arrow:

| Boundary | Conditionally Trustable Evidence | Must Not Be Inferred | Required Controls |
| --- | --- | --- | --- |
| B1 Browser → Gateway | Token after full verification | Self-asserted tenant/role/order ID is accurate | Authn, validation, abuse limits |
| B2 Gateway → Orders | Gateway identity and delegated user proof | User is authorized on every order | Service authn, resource PEP |
| B3 Orders → DB | Orders workload identity, granted DB privileges | Returned rows always match the right tenant | Scoped queries, appropriate DB grants/RLS |
| B4 Orders → Payment | Orders service is permitted to invoke certain functions | Every refund command is approved | Contract, order/amount/state/approval |
| B5 Payment → KMS | Payment Adapter holds workload identity | Allowed to decrypt every secret | Key-specific grants, audit |
| B6 Payment → Provider | Service channel and signed request | Provider will process exactly once | Idempotency, status reconciliation |
| B7 Provider → Webhook | Valid signature/source after verification | Event is always fresh/valid for the transaction | Signature, replay, semantic checks |
| B8 Receiver → Queue | Producer has identity and event matches schema | Worker may perform any side effect | Topic ACL, provenance, idempotency |
| B9/B10 API → Queue → Worker | Job has ID and persisted data | Enqueue-time permission lasts forever | Execution-time authority, version/expiry |
| B11 Worker → DB | Worker holds grants on specific objects | Allowed to read every tenant because it runs internally | DB scope and resource policy |
| B12 Worker → Storage | Worker has permission to create specific reports | Any file/URL is publicly downloadable | Object ACL, scope, TTL |
| B13 Operator → IAM | Authenticated operator | Allowed to self-grant any privilege and erase trails | JIT, SoD, approval, immutable audit |

**A trust arrow is not an automatic "Permit" path.** It only indicates a relationship that the target must verify per contract. Valid evidence at one layer may be **safely forwarded**, but its origin, scope, and purpose must remain clear; do not use internal trust flags to bypass business authorization.

## 5. Authority Propagation: Are Permissions Preserved Across Layers?

As a request travels from the browser to Orders API and then Payment Adapter, at least three kinds of identity exist:

1. **End-user principal:** the originator of the request, verified via an identity mechanism.
2. **Caller workload:** the service directly calling the target component, proven via workload identity.
3. **Executor identity:** the DB role, KMS principal, or credential used to perform the final side effect.

A controlled design binds these three identities to **action, resource, tenant, context, and time validity**. For instance, user U requesting a refund for order 101 does not mean Orders Service can use a privileged service credential to refund arbitrary order 102.

### Trust Attenuation – Propagating Evidence Without Inflating Privilege

When A calls B on behalf of U, B should receive an **attenuated delegation**: permitted only to read order 101, in tenant A, for action `read`, short-lived, and scoped to the target service audience. The new evidence must never be permitted to **expand** into `export_all` or reading tenant B.

~~~text
Initial authority: U has permission to view certain orders in tenant A.
Request: read order 101.

After PEP evaluation:
  Delegation to Inventory Adapter:
  subject=U, caller=Orders, action=inventory.read,
  resource=SKUs of order 101, tenant=A,
  audience=Inventory, expires_at=...,
  proof issued/verified by an authoritative component.

Forbidden:
  action=inventory.write_all, tenant=any, audience=any_service,
  expires_at=unbounded.
~~~

The claims in the example represent **attributes to be verified**, not arbitrary caller-asserted JSON. Token exchange, scoped capabilities, policy lookups, or another protocol suited to the system may be used. The core requirement is **constraining and verifying authority transfer**, not mandating a single token format for every product.

### Do Not Confuse "Acting as Service" with "Acting on Behalf of User"

| Scenario | Accountable Principal | Required Policy Type |
| --- | --- | --- |
| Orders calls Inventory to check stock | Orders workload; optionally bound to order/tenant | Service-to-service authorization and scope |
| Orders processes refund requested by user U | Orders workload + user U/approval | Workload authn, delegated user/business authz |
| Worker completes obligation after user leaves org | Workload and time-bounded transactional/org authority | Organizational execution authority, policy at executor |
| Cron deletes expired data | Retention workload, no direct user | Data-owner policy, job scope, audit |
| Admin changes production policy | Admin/operator + approval workflow | JIT/SoD, control-plane permissions, audit |

Systems must distinguish when **user authority** is required and when **independent service authority** applies. Requiring a user session for every job breaks legitimate system tasks; letting every job run with admin credentials without policy is equally wrong.

## 6. Sources of Trust: Verification, Protection, and Revocation

A trust relationship cannot be built on hostnames, subnet names, or self-asserted environment variables without proper evidence.

| Evidence | Must Verify | Typical Mistake |
| --- | --- | --- |
| User access token | Issuer, signature, audience, expiry, scope, and required conditions | Tokens from another system are also accepted |
| Workload token / certificate | Trust chain, workload identity, audience, expiry, certificate status | Trusting every service in the same cluster as admin |
| mTLS | Peer identity/certificate compliant with policy | Authenticating the channel then skipping business authorization |
| Digitally signed message | Trusted key, signed payload/metadata, validity window, anti-replay | Validly signed event already processed |
| Job record | Creator, scope, state, owner, version, and authority | Worker trusts an `approved` field set by the producer |
| Database identity | Effective DB role/permissions, session context, and target | Runtime shares a superuser |
| Key grant | Principal, key resource, permitted usage, contextual conditions | One key grant shared across all tenants |
| Approval | Proposer/approver, target, content, expiration, and quorum | Payload modified after approval |
| Artifact/CI provenance | Build source, signature/attestation if used, deploy permissions | Deploying code/container images from an untrusted source |

**Authenticating the source does not prove the content is always right.** A payment webhook with a valid signature still needs transaction, status, and anti-replay checks. A valid workload token must still be rejected if it requests an unauthorized action.

### Trust Always Has a Lifecycle

These properties must be documented:

- **Establishment:** who issues the identity/policy/grant, and under what conditions?
- **Usage:** which component verifies it, and at which boundary?
- **Bounds:** scope of principal, resource, action, purpose, audience, and lifetime.
- **Change:** role revoked, order owner changed, tenant offboarded, policy version updated.
- **Revocation/recovery:** are cached decisions or capabilities still valid? How does key rotation work?
- **Monitoring:** what audit trails prove conditions were satisfied?

If a team says "service A is trusted forever," ask them to explain **evidence validity, impact of credential compromise, and revocation conditions**. There is no such thing as unlimited privilege merely because a service runs in a private network.

## 7. Hierarchical Trust and Non-Transitive Permissions: Common Architectural Mistakes

| Mistake | Why It Is Wrong | Fix via Conditional Trust Model |
| --- | --- | --- |
| "Gateway already authenticated, so Orders skips checks" | Authn does not equal resource authz; internal paths may exist | Orders PEP per action/tenant/resource |
| "mTLS between services means the request is valid" | mTLS authenticates the peer, not business content | Service contract and object policy |
| "Internal service can call DB, so any query is fine" | Credential may be broader than the task | DB grants/row policy, query scope, authz before side effect |
| "User sends `is_admin=true` to save a lookup" | Caller-supplied claims are not proof of privilege | Trusted identity/policy source, ignore raw headers |
| "Event is signed, so no state check needed" | Signatures do not guarantee freshness or semantics | Anti-replay, state/version, idempotency |
| "Give runtime owner role to ease migrations" | App credential carries DDL/admin privileges | Separate runtime, migration, and admin roles |
| "Worker was created by trusted API, so no guard needed" | Job may be tampered with, stale, or sent by another producer | Provenance + execution-time authz |
| "Top admin can read all PII" | Operational privilege does not equal data access | SoD, JIT, purpose, approval, and audit |
| "One trust level: high/low per service is enough" | A service trusted for one purpose may be forbidden for another | Trust matrix by relation/action/resource |
| "Service A trusts B, B trusts C, so A must trust C" | Trust is not implicitly transitive across contexts | Verify step-by-step chain-of-authority and audience |

**Intermediate takeaway:** hierarchy helps organize **responsibilities, evidence sources, and privilege limits**, rather than handing out a ranking scale that automatically lets "higher-layer" components bypass lower ones.

## 8. Placing Controls Appropriate to the Trust Each Component Needs

In a multi-service chain, a **trust boundary** is where the caller's assumptions do not automatically carry over to the destination. The receiver must define which information can **be accepted after verification** and which must be re-evaluated. This requires combining:

- **Authentication:** verify the user principal, workload, or message sender.
- **Authorization / PEP:** block actions by principal, action, resource, tenant, and context; accept only valid Permits.
- **Input and semantic validation:** check schema, bounds, state, and business correctness of data.
- **Data-plane isolation:** DB IAM, RLS where appropriate, network policies, storage/KMS grants.
- **Control-plane protection:** permissions to manage policies, routes, keys, roles, deployments, and audits.
- **Failure semantics:** when verification cannot be completed, perform no sensitive side effect.

### Distributed PEPs and PDPs Do Not Mean Blind Trust

A **Policy Enforcement Point (PEP)** is the location capable of **blocking** side effects; a **Policy Decision Point (PDP)** supplies the decision. A shared PDP may serve multiple services for policy consistency, but a PEP must exist on **every enforceable execution path**.

For example, the Gateway verifies identity and rate limits. Orders Service checks refund permissions per order. Payment Adapter can additionally verify **that the command from Orders is authorized, the order reference/amount match, idempotency, state, and workload privilege** before calling the provider. The DB and KMS hold independent privileges to limit impact if one layer fails.

| Location | What Can Be Trusted When Evidence Is Valid? | What Not to Trust From That Evidence Alone? | Blocking Obligation |
| --- | --- | --- | --- |
| Gateway | User signature/token, audience, expiry | Permission to refund any order or any tenant | Reject unauthenticated requests, enforce limits |
| Orders PEP | Delegated identity and current resource policy | That the worker or DB will catch every logic bug | Deny before emitting side effects |
| Payment Adapter | Orders service caller has valid identity | That any amount/order sent by Orders is valid | Verify transaction binding, state, and idempotency |
| DB | DB role holds specific grants | That any end user is authorized on the object | Enforce object/tenant policy per design |
| KMS | Workload principal may use a key per grant | Permission to decrypt all data/secrets | Deny wrong key/action/grant |
| Worker | Verified job store, producer identity, and contract | That `approved` at enqueue time remains valid forever | Execution guard, expiry, replay |
| Admin executor | Operator holds valid role/approval | Permission to alter payload or self-approve changes | Enforce approval-bound execution |

**A component may be permitted to participate in a flow yet still be blocked on individual unauthorized actions.** A trusted transport channel does not substitute for policy evaluation.

## 9. Case Study: Three-Layer Refunds and the Confused Deputy Risk

A multi-tenant platform lets support staff request refunds for eligible orders, requires another employee to approve amounts above a threshold, and has Payment Adapter execute afterward. The payment service holds credentials far more powerful than any end user.

### Uncontrolled Flow

~~~text
Support user -> API Gateway [JWT verified]
             -> Orders Service [role == support]
             -> Payment Adapter [trusts Orders Service via mTLS]
             -> Payment Provider [powerful merchant credential]

Flaws:
- Support role is not constrained to tenant or order assignment.
- Amount is taken from request without binding to order/status/approval.
- Payment Adapter permits any command from Orders because mTLS is valid.
- A bug in Orders can cause Adapter to refund the wrong target.
~~~

This is a **confused deputy** at Payment Adapter: it holds authority to talk to the provider and can misuse that authority on an improperly authorized command from an authenticated caller.

### Bounded Verification Chain

~~~mermaid
sequenceDiagram
    participant U as Support User
    participant G as Gateway
    participant O as Orders / PEP
    participant A as Payment Adapter / PEP
    participant D as Orders DB
    participant P as Payment Provider
    U->>G: Refund(order 101, amount)
    G->>G: Verify user identity
    G->>O: Delegated user proof + request
    O->>D: Read trusted order/tenant/state
    D-->>O: Order + version
    O->>O: Authorize user/action/order/approval
    alt No valid Permit
        O-->>U: Reject without payment side effect
    else Valid Permit
        O->>A: Scoped transaction request + workload identity
        A->>A: Verify caller, scope, amount, idempotency
        alt Wrong scope/state/proof
            A-->>O: Denied, no provider request
        else Valid execution request
            A->>P: Execute bounded refund
            P-->>A: Provider result
            A-->>O: Verified result/reference
        end
    end
~~~

A real system may use async flows and outbox/transaction steps instead of a synchronous diagram; that does not remove the obligation to **verify at the executor**. Payment Adapter need not trust every user claim passed by Orders; it can accept an **immutable transaction authorization record created from a trusted source**, containing ID, scope, version, deadline, and approval, and re-verify it.

### Refund Invariants

| ID | Invariant | Primary Control Layer |
| --- | --- | --- |
| R01 | No unauthorized user can refund any order | Orders PEP |
| R02 | Tenant A orders cannot be refunded using tenant B authority | Orders PEP and DB records |
| R03 | Amount and payment reference must match verified transaction | Orders and Payment Adapter |
| R04 | Approval cannot be reused for a modified payload after approval | Approval store / executor |
| R05 | One refund business ID never triggers duplicate refunds on retry | Transaction/idempotency/provider |
| R06 | Without a valid Permit or when dependencies fail, no command is sent | PEP and fail secure |
| R07 | Adapter credentials cannot be used to export other data | IAM/service contract |
| R08 | Audit trail records who proposed, approved, executed, and reconciled | Separation-of-duties audit |

**Do not check only HTTP 403.** After a Deny, verify that Payment Provider received no command and refund state did not change improperly.

## 10. Code Pattern: Verifying Caller and Delegated Authority at Target Service

Faulty pattern:

~~~python
# WRONG: service trusts any internal request and caller-asserted claims.
def refund(request):
    if request.headers["X-Internal"] == "true":
        return merchant.refund(
            request.json["payment_ref"],
            request.json["amount"],
        )
    return forbidden()
~~~

Here **X-Internal** does not prove provenance, lacks tenant/order scope, and the service uses powerful merchant privileges on caller-supplied data. Renaming the header or placing the service in a private subnet does not fix the flaw.

Illustrative approach:

~~~python
# Pseudocode: authentication and transaction helpers require real implementations.
def refund(request, transport_identity):
    # Caller workload is verified via trusted channel/tokens.
    caller = workload_authn.verify(transport_identity)
    if caller is None:
        return refuse_without_side_effect()

    # Do not trust plain-text user_id/role/tenant supplied by caller.
    authority = delegated_auth.verify(request.authority_proof)
    if authority is None:
        return refuse_without_side_effect()

    command = validate_refund_request_schema(request.payload)
    if command is None:
        return refuse_without_side_effect()

    # Order and state are fetched from an authoritative source at the executor.
    order = order_repository.find_in_verified_scope(
        resource_id=command.order_id,
        delegated_authority=authority,
    )
    if order is None:
        return refuse_without_side_effect()

    try:
        decision = policy.evaluate(
            caller_workload=caller,
            delegated_subject=authority.subject,
            action="orders.refund.execute",
            resource=order,
            context={
                "tenant": order.tenant_id,
                "amount": command.amount,
                "approval_ref": command.approval_ref,
            },
        )
    except (TimeoutError, ConnectionError, ValueError):
        return unavailable_without_side_effect()

    if not valid_permit_bound_to_command(decision, order, command):
        return refuse_without_side_effect()

    # Bind state and idempotency inside transaction/outbox
    # before sending provider command; reconcile if status is ambiguous.
    return execute_refund_with_atomic_guards(command, order, authority)
~~~

**Limitations of the pseudocode:** propagating authorization results across services must prevent tampering or scope alteration; a signed proof/capability or state lookup from a trusted source can be used. If Adapter has no reliable way to verify delegated authority, the architecture can use an **immutably persisted transaction command created by Orders PEP** and verify its version at the executor. Do not force user details into every system job, yet **final execution authority must be explicitly defined**.

### Only a Valid Permit Creates Authorization

~~~text
valid_execution_authority =
    verified_workload_identity
    AND verified_delegation_or_service_authority
    AND action_and_resource_binding
    AND trusted_tenant_scope
    AND current_required_policy_conditions
    AND mandatory_obligations_satisfied
    AND business_state_invariants

If any required condition cannot be verified:
    Do not execute the protected action.
~~~

Reject logic such as **decision != Deny**, because `NotApplicable`, `Indeterminate`, `None`, or a timeout is not a `Permit`. Response codes may be 401/403/404/503 depending on error type and disclosure policy, but **the sensitive action must not occur**.

## 11. Trust Hierarchy in Data: Signed Data Is Not Necessarily Valid Data

A service may be trusted regarding **origin**, yet the data it sends may be semantically wrong or stale.

### Webhook from Payment Partner

Payment Provider sends a validly signed event stating `payment_succeeded`. Webhook Receiver verifies the signature, yet remaining checks may include:

1. Event belongs to the right merchant/account, event type, and schema version.
2. Event ID has not been processed, or replay is handled idempotently.
3. Payment reference matches the exact order/tenant, amount, and currency.
4. Event is valid under current state, not improperly reversing a finalized state.
5. Authoritative data source queried if reconciliation with provider is needed.
6. DB/queue writes use workflow privileges and scope, not a self-asserted `user_id` in the event.

A signature only proves the message was produced by the holder of the key and was not altered within the signed scope; it **does not guarantee the content is error-free, non-duplicate, or applicable to every tenant**.

### Hierarchy of Sources of Truth

Instead of saying "Partner is more trusted than DB," define the **source of truth for each attribute**:

| Attribute | Preferred Authority Source in Illustrative Design | Do Not Use as Sole Evidence |
| --- | --- | --- |
| End-user identity | Verified IdP/session | `user_id` header sent by browser |
| Order read permission | Authorization policy + current order owner/assignment | Generic role or stale claim |
| Order's tenant | Orders DB/trusted registry | `tenant_id` supplied by webhook |
| Provider transaction status | Verified provider API/event per workflow | Unverified callback |
| Refund approval | Protected approval service/store | `approved=true` inside queue message |
| Workload identity | Policy-compliant identity provider/cert chain | Internal IP, self-asserted service name |
| KMS key permission | KMS grants/policy at time of use | Service name sent in payload |
| Policy version | Managed policy store/release | Unbounded cache or client-chosen version |

An attribute may require **multiple sources** for reconciliation; do not establish a fixed hierarchy outside context. The goal is knowing **who has authority to assert each fact** and when re-evaluation is required.

## 12. Async Boundary: Is Enqueue-Time Trust Sufficient at Execution Time?

When Orders API puts an export job into a queue, **submit** and **execute** times can be hours apart. Trust at those two points differs if:

- The requester's permissions were revoked or they left the organization.
- The order changed tenant/owner, or data or policy changed.
- The job payload was tampered with, rescheduled, replayed, or routed through a dead-letter queue.
- The worker holds new credentials, a different DB pool route, or rotated keys.
- Another producer can publish messages without export authorization.

### Record Enabling Executor-Side Authority Checks

~~~yaml
# Illustrative job metadata. Presence in a queue is not cryptographic proof.
job:
  id: export-407
  action: orders.export
  requested_by_ref: user-17
  accepted_from_service: orders-api
  tenant_ref: tenant-a
  resource_scope_ref: approved-order-set-34
  projection: order-summary
  authority:
    kind: scoped-delegation
    version: auth-221
    expires_at: 2026-12-03T13:00:00Z
  policy_version_at_submission: policy-41
  request_version: 3
  idempotency_key: orders-api:export-407
  state: Pending
~~~

The worker must read the job from a **trusted store or message with verified provenance/integrity**, evaluate **currently valid execution authority** per business rules, check state/version/idempotency, and only then generate the export. Not every job must depend on a user session: an organizationally authorized business job may carry its own **transaction authority**, yet still requires scope, expiration, issuer, and cancellation conditions.

### Distinguishing Time-Based Trust Models

| Scenario | Evidence Usable | Risks to State |
| --- | --- | --- |
| Short synchronous request | Access token + policy check close to execution | TOCTOU at DB/partner |
| Personal data export job | Re-evaluated user permission or narrow capability | Revoked permissions, changed data scope |
| Organizational obligation recovery job | Independent approval/transaction authority | Payload tampering, expired approval, over-scoped execution |
| Payment event | Provenance + semantic/state checks | Replay, out-of-order, forged callback |
| Maintenance task | Workload identity + runbook/approval | Over-broad credentials, cron targeting wrong environment |

**One successful verification does not create eternal trust.** Reusable conditions must have explicit scope and lifetime, especially for data exports or permission changes.

## 13. Trust Levels in the Control Plane, Supply Chain, and Administrative Paths

The data plane handles business reads/writes/computations. The **control plane** manages identities, policies, network routing, keys, deployments, schemas, and permissions. An operator able to alter IAM/KMS grants or PEP policies has far broader impact than a user reading a single order.

### Different Privileges for Different Responsibilities

| Role | Illustrative Appropriate Privileges | Not Implicitly Permitted |
| --- | --- | --- |
| Developer | Commit code, open PR, view test environment | Self-deploy to production or read production secrets |
| CI build service | Build artifacts from approved sources | Modify IAM policies or read all customer data |
| Deployment executor | Deploy verified artifacts per workflow | Choose arbitrary images, bypass approvals |
| Runtime service | Call APIs/DB for specific functions | Create IAM admin roles or alter KMS key policies |
| Security admin | Administer specific policies per duty | Self-grant PII read access without approval |
| Data/backup admin | Backup and restore per procedure | Copy live data to personal buckets/tools |
| Break-glass operator | Temporary privileges for a defined incident | Unbounded privileges, no audit trail, no post-review |

### Trust Bootstrap and Provenance

Before a workload is "trusted," it must be clear how it was built and attested:

1. **Code/artifact provenance:** repo, build pipeline, dependencies, and artifacts approved per policy.
2. **Runtime identity:** workload identity issued to the exact deployment/pod/service account, not based on a caller-asserted name.
3. **Configuration/secrets:** policy, key, and route sources are protected, explicitly versioned, and not read from untrusted records.
4. **Deployment privileges:** who can alter images, environment variables, service accounts, network policies, or IAM bindings?
5. **Rotation/revocation:** when an artifact, certificate, key, or workload is compromised, how is it isolated and revoked?

Not every system needs identical attestation technology, yet **a container merely running in a cluster is never sufficient proof that it has permission to call every API**. Changing an image or service account can alter trust relationships and must trigger review.

### Break-Glass: Special Trust Is Not Bypassing All Controls

An emergency path may need broader privileges than daily roles, yet must carry an **owner, purpose, activation condition, strong authentication, TTL, zone restrictions, alerts, and post-incident review**. If a `disable_auth` flag has no expiration or a superuser credential is embedded in a service for "easy recovery," the hierarchy collapses into a single point of total system compromise.

**Separation of duties** is especially critical when a single person can **propose, self-approve, deploy, and delete audits**: they can bypass every layer the system established. Analyze who actually holds power to change controls, not only application end users.

## 14. Measuring Trust Relationships by Scope and Blast Radius When One Component Is Compromised

A design using hierarchical trust should be able to answer: **if just one component or identity is compromised, how far can the attacker reach?** Each trust edge may permit certain actions, yet must never turn into unlimited authority over every target.

### Blast-Radius Analysis by Component

| Compromised Component or Principal | Maximum Impact if Over-Privileged | Well-Designed Target |
| --- | --- | --- |
| Tenant A browser user | Read any order by swapping ID or tenant | Act only within user A's permissions and authorized resources |
| Gateway | Inject forged claims and call any internal API | Services verify source, delegated proof, and check resources |
| Orders Service | Abuse system-wide DB/KMS/payment credentials | Narrow grants, Payment PEP, and tenant/transaction limits |
| Notification Worker | Read PII, payment tokens, and signing keys | Receive only contact fields and task-related keys |
| Queue producer | Forge events so workers write any tenant's DB | Consumer verifies provenance, authority, state/idempotency |
| Payment Adapter | Call provider for arbitrary refunds or export secrets | Only valid transactions, scoped credentials, reconciliation, and audit |
| Read-only reporting role | Read multi-tenant raw data and export publicly | Granted projections/datasets, storage and user download authz |
| Operator/CI account | Alter policies, IAM, secrets, and delete logs | SoD, role/time-bound, approval-bound execution, independent audit |
| KMS key grant | Decrypt unrelated data zones | Key policy per workload and purpose, rotation/revoke |

This represents **assumed bounds for evaluation**, not a guarantee that a specific system already achieves those limits. Effective privileges, network paths, policies, secrets, and indirect paths must be verified against actual runtime behavior.

### Measuring Conditional Trust

A trust inventory should capture these fields:

| Field | Meaning |
| --- | --- |
| Source principal | Who makes the assertion; which actor or service could be compromised |
| Target principal/resource | Component/asset receiving data or commands |
| Assertion accepted | Exact claim/evidence type the target is permitted to trust |
| Evidence and verifier | Who issues the evidence, who verifies it, and where |
| Granted action/scope | Action, resource, tenant, purpose, expiry |
| Required obligations | MFA/approval, audit, data masking, idempotency, etc. |
| Non-inherited authority | Privileges strictly forbidden from carrying over |
| Revocation behavior | How existing privileges are handled when identity/policy/resource changes |
| Failure behavior | What is blocked when verification fails |
| Owner and evidence | Who is accountable; which tests and configs prove it |

If an edge is documented merely as "A trusts B," the most critical information is missing: **trusted for what, and not trusted for what**.

### Internal Metrics to Track

~~~text
Known_trust_edges_with_verified_contract =
    number of trust relations with proven scope, controls, and failure behavior /
    total number of inventoried trust relations

Overprivileged_service_principals =
    number of service identities holding privileges beyond approved duties

Cross_domain_access_denied_as_expected =
    number of cross-tenant/action/resource test attempts properly blocked /
    total negative test attempts in covered scope

Unresolved_authority_propagation_paths =
    number of multi-component delegation paths lacking complete evidence
~~~

These metrics **do not prove full-system coverage**: the denominator can miss shadow routes, jobs, legacy tokens, or admin identities. Record scope, measurement timestamp, and limitations, and cross-check against runtime inventory to avoid false "100% coverage."

## 15. Building a Trust Matrix and Pre-Deployment Review

This process can run during a design review for an architectural change.

1. **Lock down assets and actions:** orders, PII, refunds, secrets, policies, audits, backups, exports; classify impact.
2. **List components and real principals:** users, gateways, business services, adapters, workers, providers, DB roles, KMS principals, admins, CI.
3. **Map all data/privilege paths:** public APIs, internal APIs, queues, callbacks, object URLs, direct DB, build/deploy, failover.
4. **Mark boundaries:** where ownership, permissions, evidence sources, tenants, sensitivity, or timing change.
5. **Document trust relations per edge:** exact accepted assertion, evidence source, verifier, bounded authority, and non-inherited privileges.
6. **Find escalating privilege across call chains:** services holding stronger credentials than callers require anti-confused-deputy and side-effect controls.
7. **Check bypass paths:** legacy endpoints, direct worker-to-DB access, public URLs, debug endpoints, admin CLIs, internal routes, and failover paths.
8. **Evaluate temporal validity:** token TTL, rotation, caches, policy versions, job expiry, approval changes, resource ownership/tenant shifts.
9. **Analyze failures and abuse cases:** PDP/KMS timeouts, invalid signatures, missing schema fields, forged headers, replay, stale state, races, quotas.
10. **Inspect control and data planes:** where policies are defined, who can edit them, where blocking actually occurs, effective DB/IAM/KMS grants.
11. **Design test evidence:** positive/negative, direct/async, verifying DB/payment/storage side effects, observing permission changes.
12. **Write an ADR:** architectural choice, tradeoffs, owner, release gates, unverified trust relations, and residual risks.

### Sample Trust Relation Table

| Source → Target | Assertion Usable After Verification | Action/Scope | Not Inherited |
| --- | --- | --- | --- |
| User → Gateway | Unexpired user identity | Permitted to send requests to allowed APIs | Self-asserted admin roles and all data permissions |
| Gateway → Orders | Verified user proof and caller workload identity | Read/refund per resource policy | Permit on all orders |
| Orders → Payment Adapter | Caller service + approved transaction ref | Refund exact order/amount/tenant | Merchant credential and arbitrary exports |
| Provider → Webhook | Verified event signature/provenance | Apply event to matching transaction | Right to alter any state without reconciliation |
| API → Worker | Job identity, persisted scope, and valid conditions | Export exact projection/tenant | Unbounded authority or revoked user roles |
| Worker → DB | DB role grant and scoped queries | Read tables needed for report | SELECT across all tenants/schemas |
| Worker → Storage | Identity permitted to write scoped files | Create private objects with TTL | Public files or arbitrary bucket selection |
| Operator → KMS/IAM | Operator identity + approval | Modify exact grant per ticket/TTL | Self-granting decrypt or deleting audits |

**The problem does not require turning every edge into a live PDP call.** What is required is a **real validity check mechanism**: signed scopes, IAM grants, policy lookups, transactions, capabilities, or guards at the executor. Every mechanism must include revocation/bounding commensurate with risk.

### How to Detect Dangerous Trust Loops

A loop can form when **Service A trusts data confirmed by B**, while B merely signs a claim sent by A. For example:

~~~text
A sends "user_is_admin=true" to B.
B attaches an internal signature to that data and returns it to A.
A says "it has B's signature, so this is an admin."

Problem: no authoritative independent source verified
admin privilege, even though data passed through two identity-trusted services.
~~~

During review, trace the **original source of every critical claim**: role, tenant, approval, amount, payment state, key ID. If a claim loops without passing through an authoritative verifier, fix the trust chain; never treat multiple forwarded signatures as increasing content assurance.

## 16. Hierarchical Trust Test Matrix

Test against synthetic resources in an authorized environment. For every case, beyond the API response, verify that databases, queues, financial transactions, files, KMS permissions, and audits show **no out-of-scope side effects**.

| ID | Scenario | Expected Evidence |
| --- | --- | --- |
| H01 | Unauthenticated browser sends request to Gateway | Request cannot access protected assets |
| H02 | User token has wrong issuer, audience, signature, or is expired | No untrusted user principal established |
| H03 | User A self-asserts `role=admin` or `tenant=B` in headers | No privilege escalation from self-asserted claims |
| H04 | User A reads an authorized order belonging to A | Returns exact object/fields; legitimate flow not broken |
| H05 | User A swaps resource ID to order B | Order B or sensitive metadata is not exposed |
| H06 | Valid Gateway calls Orders, but delegated user lacks permission | Orders PEP still Denies by action/resource |
| H07 | A workload calls Orders Service directly bypassing Gateway | Service-level identity/authorization or equivalent control enforces |
| H08 | Service uses valid mTLS but sends refund above limit | Payment Adapter does not infer authority from mTLS |
| H09 | Unknown workload claims to be Orders Service | Mismatched peer identity/certificate/token is rejected |
| H10 | Service token for Payment used to call KMS with different audience | Wrong-audience/wrong-scope token rejected |
| H11 | Delegated capability for tenant A used for tenant B | Bound scope does not expand |
| H12 | Read-only token used for Export/Delete | Action-specific policy blocks |
| H13 | Token/certificate revoked per approved mechanism | Behavior meets actual revocation bounds |
| H14 | Identity Provider/PDP timeout | No fake Permit created or unverified token accepted |
| H15 | PDP returns Deny, NotApplicable, or Indeterminate | Only rightly scoped Permit triggers side effects |
| H16 | KMS holds encrypt permission without decrypt for key B | Cannot decrypt/read secrets outside grant |
| H17 | Orders Service runtime credential simulated as compromised | Holds no DB/KMS/payment privilege beyond task scope |
| H18 | App DB role attempts to read another tenant's schema | DB IAM/RLS (if applied) rejects |
| H19 | Gateway forwards client-sent `X-User-Role` as trusted claim | Service ignores forged header for privilege elevation |
| H20 | Payment event has invalid signature or source | Transaction state is not updated |
| H21 | Validly signed payment event is replayed/arrives out of order | No duplicate effects or invalid state reversal |
| H22 | Payment event `payment_ref`/amount mismatches order | Wrong transaction is not executed |
| H23 | Refund above threshold lacks valid approval | No provider command sent |
| H24 | Approval is signed but payload modified after approval | Executor detects mismatch/version and blocks |
| H25 | Two concurrent refund requests | Idempotency and business state preserved |
| H26 | Export job received from unknown queue producer | Provenance, ACL, and execution guard block |
| H27 | Stale job runs after user permissions revoked | Matches approved execution authority and revocation bounds |
| H28 | Worker receives job with tampered tenant/projection | Does not export data beyond approved job |
| H29 | Worker holds DB credential reading multiple tenants beyond scope | Effective permissions check or design audit flags failure |
| H30 | Export file URL used by another user/tenant | Storage/proxy/capability blocks per scope, TTL/receiver policy |
| H31 | Logs or DLQ contain raw credentials/PII in error path | Secrets not exposed to routine monitoring viewers |
| H32 | Operator self-grants KMS decrypt bypassing workflow | Role/approval/SoD/audit blocks or properly governs |
| H33 | CI job uses unapproved artifact to deploy production | Build source and release policy block |
| H34 | Break-glass credential used outside incident/time limit | No unbounded privilege or silent bypass path |
| H35 | New service in same cluster added to "trusted" group | Does not implicitly gain access to every API/data |
| H36 | Legacy or failover route forwards invalid identity | No trust-condition bypass on primary or alternate routes |
| H37 | Cached Permit for A reused for B or another action | Cached decisions bind to scope and validity |
| H38 | Pending task when tenant is offboarded | Job creates no lifecycle-violating data/side effects |
| H39 | One tenant overloads shared worker or policy service | Quotas and blast limits meet objectives |
| H40 | Authorized multi-component Permit test | Legitimate functionality intact; end-to-end trace shows exact scope |

### How to Verify a True "Deny"

An API returning 403 while **Payment Adapter still sent the refund command** is a failure. A rejected job that **still created a public export file** is also a failure. A constrained DB role where **an over-privileged view returns another tenant's data** is still a bug. Verify **actual effects at the target**, not just calls to authorize functions.

### Positive Tests Matter as Much as Negative Tests

A configuration that locks everything down passes many negative tests yet fails to serve the business. Verify that **authorized users read the right data, Orders executes approved refunds, workers complete authorized jobs, and operators can resolve incidents using temporary privileges**. When altering trust chains, preserve legitimate functionality while reducing privilege scope.

## 17. Practical Scenario: Designing Trust Hierarchy in a Refund Support System

### Context

A SaaS platform has these components:

- **Customer Portal:** buyers submit cancellation/refund requests.
- **Support API:** support staff sign in via SSO and inspect orders.
- **Gateway:** verifies tokens and attaches principal info.
- **Orders Service:** stores order state and makes business decisions.
- **Refund Service / Payment Adapter:** uses a merchant credential to issue refunds.
- **Approval Service:** stores approvals for over-limit refunds.
- **Queue/Worker:** processes refunds asynchronously.
- **Orders DB and KMS:** multi-tenant data and signing/payment keys.
- **Admin/CI:** updates policies, deploys, modifies roles, or issues keys.

The engineering team discovers:

1. Gateway uses an **X-User-Role** header; services trust the header without verifying origin, including over internal routes.
2. Refund Service uses mTLS with Orders, so it skips verifying order/tenant/approval before calling the provider.
3. Queue consumers treat any message with `approved=true` as valid.
4. Workers share a single DB user permitted to read all tenants.
5. Payment credentials and KMS keys are shared without per-workload limits.
6. A single operator can edit approval policies and delete audit logs.
7. When the PDP disconnects, a temporary branch allows refunds.
8. One proposed fix merely enables mTLS for all services and labels them `trusted=true` for grouping.

### Part A — Specify Trust per Relationship

Do not group all of Z2 as "trusted." Create a table for:

- User → Gateway: which identity evidence and claims are trusted?
- Gateway → Support/Orders: which services accept delegated user proof and what do they check themselves?
- Orders → Refund: how are business rules, resource, amount, approval, and expiration bound?
- Refund → KMS/Provider: which credentials are allowed and for which transactions?
- Producer → Queue → Worker: how does submission authority differ from execution authority?
- Operator → IAM/Approval: who can grant permissions, who approves, who executes, and who reads audits?

For each relationship, record **evidence**, **verifier**, **scope**, **non-inherited privileges**, **fail-secure behavior**, and **owner**.

### Part B — Threat Model Assuming One Compromised Component

Assume only one target is compromised at a time: customer A's browser, Orders service, queue producer, runtime DB credential, CI runner, or an admin session. Describe which trust edges the attacker can traverse and **which path must block them before reaching assets**.

For example, if Orders Service has a bug and sends a cross-tenant refund command, Payment Adapter can detect it via a **transaction authorization record**, merchant reference, scope, idempotency, and a protected policy executor. If Adapter only trusts mTLS without checking semantics, the blast radius expands to the entire provider credential.

### Part C — Design the Authorization Chain and Sources of Truth

Build a table for user identity, workload identity, tenant/order owner, refund amount/state, approval, provider status, job state, and key grants. Name the **authoritative source** for each attribute. Do not accept two copies of the same self-asserted claim as if cross-checked against two independent sources.

### Part D — Analyze Timing and Failures

Consider three scenarios:

1. Support proposes a refund at 09:00, has their role revoked at 09:05, and the worker runs at 09:10.
2. Approval is granted for a small amount, but the queued message is altered to a large amount before execution.
3. The provider receives the command, but the worker times out and retries.

Choose an appropriate **user-authority re-evaluation** or **transaction authority** model and explain how to enforce expiry, version, idempotency, state, and reconciliation. When evidence is insufficient, **produce no sensitive side effects** instead of falling back to all-powerful credentials.

### Part E — Propose Architecture and Tests

Draw a new diagram with **PEPs at Orders/Refund/Worker**, DB/KMS grants, service identities, job authority, and control-plane audits. Pick at least **15 cases from H01–H40**, necessarily including direct service calls, identity spoofing, cross-tenant delegated authority, webhook replay, tampered refund approval, policy timeout, wrong KMS grant, stale worker job, admin self-grant, and one valid passing case.

**Passing criteria:** the learner specifies trust conditions at each edge; prevents requests from "escalating" along the service chain; separates trust in identity sources, business data, and executor credentials; proves unauthorized actions **never appear in DB/payment/storage**, rather than merely returning API errors.

## 18. Sample Architecture Decision Record: Trust Levels Between Components

~~~text
ADR-SEC-HIERARCHICAL-TRUST-002 — Relational Trust and Narrow Authority

Context:
  Orders/Refund platform includes Gateway, Orders Service,
  Payment Adapter, Queue/Worker, DB, KMS, Approval, and CI/Admin.
  Internal components previously trusted identities/headers/roles blindly
  or shared credentials and permissions broader than needed.

Assets:
  Multi-tenant orders, refund amounts, approval privileges,
  merchant credentials, KMS keys, policies, reports, and audits.

Threat model:
  User claim spoofing, compromised workload, SQL/queue flaws,
  replayed events, stale tokens, delayed jobs, operator self-elevation,
  PDP/KMS failures, and direct or failover paths lacking PEPs.

Trust relations:
  Client->Gateway: trust only verified identity.
  Gateway->Orders: verifier of delegated identity; Orders PEP
    owns action/resource authorization.
  Orders->Payment: right caller workload + scoped transaction proof;
    Payment does not treat mTLS as a business Permit.
  Provider->Webhook: verify provenance, event ID, state, amount.
  Queue->Worker: verify job origin/version/execution authority.
  Workload->DB/KMS: grants/roles scoped to assets and actions.
  Operator->Control Plane: MFA/JIT/approval/SoD and audit.

Invariants:
  No default transitive trust or privilege escalation on forwarding.
  No cross-tenant access, refunds exceeding approval,
  decrypts outside key grants, or side effects without Permit.
  Jobs and approvals bound to resource, payload, version, TTL.

Options:
  A. Single trusted/untrusted label and authn at Gateway.
  B. Verified identity at each boundary and PEP by
     principal/action/resource/context; independent data grants.
  C. Like B, plus isolating runtimes/credentials and keys for
     high-blast-radius sensitive zones.

Illustrative Decision:
  Choose B for general flows; apply C when risk assessment requires.
  Gateway does not issue global business Permits.
  Orders checks user permissions, tenant, and state.
  Payment/Worker verify bound, currently valid transaction commands.
  DB, KMS, and storage grant privileges strictly per task.
  Admin/CI cannot self-grant then self-approve/delete audits.
  When PDP or evidence is unavailable: deny protected action.

Tradeoffs:
  Adds IAM/service identity, policy lookups, transaction proofs,
  revocation, audits, cross-service tests, and key/pool operations.
  May increase latency; optimize with safely scoped/bounded caches.

Residual Risks:
  Failures in shared identity provider or policy engine;
  concentrated admin/control-plane privileges;
  stale capabilities/caches within accepted revocation window;
  already-downloaded data and undiscovered runtime paths.

Evidence:
  DFD, trust relation matrix, effective IAM/DB/KMS grants,
  tests H01-H40, callback replay, worker state/expiry,
  provider reconciliation, admin audit, and route inventory.

Release Gates:
  No unauthorized path to sensitive assets in test scope;
  authorized flows remain operational;
  every unverified trust edge has an owner and remediation plan.

Owners:
  Orders/Payments teams, IAM/Security, platform, DBA, data owner.
~~~

**Note:** An ADR is merely an example of documenting decisions. When applying it, fill in real technologies, issuers/audiences, workload identities, policy versions, effective DB/KMS privileges, revocation mechanisms, latency, legal/contractual risks, and concrete test results. A line saying "mTLS enabled" is insufficient to conclude a trust relationship is secure.

### When to Split Into Multiple Independent Trust Domains?

If one Payment Adapter holds one credential for all tenants, a single bug can cause widespread loss. Separating credentials, accounts, networks, keys, or runtimes by risk tier reduces blast radius but increases management overhead. Decisions should weigh:

- **Assets and impact:** money, PII, admin privileges, or secrets.
- **Required isolation level:** logic, policy, role, database, key, process, or account.
- **Shared trust dependencies:** IdP, policy engine, KMS admin, CI/CD; a shared dependency may still be a wide-impact failure point.
- **Revocation capability:** can one tenant/workload be blocked without disrupting everyone?
- **Operational capacity:** does the team have capacity for rotation, rollout, monitoring, recovery, and testing across separate domains?

**Trust hierarchy is an authority and evidence structuring decision**, not a default reason to multiply microservices or push components into deeper call chains.

## 19. Component Trust Level Review Checklist

- [ ] Inventoried all actors and components capable of requesting or executing sensitive actions.
- [ ] Trust is described by **relationship and purpose**, not merely a high/medium/low label.
- [ ] Identity assurance, authority, provenance, and sensitivity are kept distinct.
- [ ] Relationships specify evidence source, verifier, scope, expiration, and revocation conditions.
- [ ] Trust is not assumed transitive by default when data or calls cross multiple components.
- [ ] Model distinguishes end-user principal, caller workload, and executor credential.
- [ ] Delegation mechanisms do not expand action/resource/tenant/audience/expiry.
- [ ] Gateway authenticates ingress, yet service PEPs enforce resource-level permissions.
- [ ] Internal/direct/legacy/debug/worker routes do not bypass mandatory controls.
- [ ] mTLS or workload tokens are not mistaken for sufficient proof of business actions.
- [ ] Critical claims (role, tenant, amount, approval, status) have managed, independent sources of truth.
- [ ] DB roles, schema privileges, storage IAM, and KMS key grants reflect least privilege.
- [ ] Services do not use merchant credentials or admin privileges to execute arbitrary caller-crafted commands.
- [ ] Webhooks and queues enforce provenance, integrity, schema, anti-replay, and idempotency.
- [ ] Async executors verify execution-time authority; jobs/payloads/approvals cannot be modified outside workflow.
- [ ] Cached decisions/tokens/capabilities carry scope and expiration; revocation is described within true technical bounds.
- [ ] PDP/KMS/identity failures are never handled by granting broader access or skipping guards.
- [ ] Business TOCTOU conditions are checked close to side effects using transactions/versions where needed.
- [ ] No data export, refund, download, or policy change occurs before mandatory controls succeed.
- [ ] CI/CD, operators, migrations, backups, and break-glass have distinct roles, approvals, and audits.
- [ ] Power to alter security controls is not concentrated unboundedly in one principal without compensating measures.
- [ ] Caches, logs, exports, snapshots, and analytics preserve data boundaries.
- [ ] Tested Permit, Deny, spoofed identity, wrong scope, policy failure, stale authority, direct path, and replay cases.
- [ ] For Deny cases, verified **actual side effects** in DB, provider, KMS, queue, and storage; not just HTTP status.
- [ ] Every change to identity providers, token audiences, service accounts, routes, or KMS grants triggers trust matrix review.
- [ ] Unverified trust relations have owners; ADR documents tradeoffs, blast radius, residual risks, and release gates.

## 20. Self-Assessment Questions and Conclusion

1. Does hierarchical trust mean a "higher-tier" service has full authority over "lower-tier" services? Why?
2. Why should identity assurance, authority, data reliability, and asset sensitivity be separated?
3. The Gateway validated a token. What must Orders Service still verify when processing a refund?
4. What does mTLS verify between Orders and Payment Adapter? What does it not verify?
5. Which example best illustrates that trust **is not transitive by default** across multiple services?
6. In which scenarios does delegated authority differ from a service credential?
7. If Service A has permission to read a tenant's data, why cannot Service B automatically claim that privilege when A calls B?
8. When does confused deputy occur in a refund flow, and how do checks at Payment Adapter help?
9. Is a valid webhook signature enough to update transaction status? What else must be checked?
10. Why does trusting the same claim forwarded by two services not equal two independent sources of truth?
11. Under what conditions might a worker executing a queued job after a user loses permissions still be valid? What authority must exist?
12. How can a request or job **escalate privileges illegitimately** by using an executor's credential?
13. Why is giving the runtime an admin role simply to work around missing grants dangerous?
14. Why is permission to change IAM/KMS policies a different boundary from permission to call business APIs?
15. How would you design TTL, audience, scope, and revocation for a capability passed across multiple services?
16. When the PDP times out or returns Indeterminate, can that be treated as Permit? Why?
17. If an API returns 403 yet the refund was still sent to the provider, does the test pass?
18. Should a new service running in the same cluster as Orders be automatically trusted on all APIs?
19. Which changes should trigger updating the trust matrix: token issuer, service account, queue producer, DB role, or failover route?
20. How do you assess the maximum blast radius when **just one** workload credential is exposed?
21. When is it worthwhile to isolate credentials or runtimes per tenant instead of sharing one service?
22. Why might "100% of listed trust edges have controls" still miss shadow routes or admin paths?

**Remember:** **trust levels between components are not an automatic privilege ladder**, but a network of **conditional relationships**: who may assert what, with what evidence, where the receiver verifies it, and within what scope and timeframe. Prevent **transitive trust**, **ungrounded privilege inheritance**, and **confused deputy**; combine resource-level authorization, narrow IAM/DB/KMS grants, boundary data validation, deny-on-error handling, and side-effect verification. That is the foundation of secure design aligned with least privilege, secure defaults, defense in depth, and attack surface reduction.
