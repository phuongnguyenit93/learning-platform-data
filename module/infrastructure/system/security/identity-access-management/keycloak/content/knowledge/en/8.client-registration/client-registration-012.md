# Client Policies for Applying Consistent Security Requirements

When a realm has many clients, manual configuration guidelines are not enough to sustain security requirements. One team may enable PKCE while another forgets; a new client gets an overly broad redirect URI; an update accidentally changes an approved authentication method.

Client Policies in Keycloak provide a mechanism to select matching clients/contexts and apply requirement sets using profiles and executors. The goal is to turn part of configuration standards into enforcement at the identity system, helping detect or reject operations and requests that fail to meet requirements.

This mechanism must be designed around client types and real enforcement points. **An enabled policy does not automatically prove every client is secure, every legacy configuration has been fixed, or every requirement of a standard has been met.**

## 1. Distinguishing Client Policies from Other Control Layers

Client Policies protect certain characteristics of clients and supported protocol interactions. They do not replace the entire governance and authorization model.

| Mechanism | Primary Question |
|---|---|
| Client registration/admin permissions | Who may create, edit, or delete clients? |
| Client Policies | Do clients and requests satisfy requirements applied to them? |
| Client authentication | By which method does the client prove its identity? |
| Roles and scopes | Which permissions are granted to and presented by the subject/client? |
| Verification at API | Is the token valid for this API and action? |
| Operational processes | Who owns, approves, rotates, and handles incidents? |

A client authenticating with a private key yet holding overly broad service account permissions remains a risk. A client satisfying a login profile while the API skips audience checks can still be misused.

Dedicated policy mechanisms for client registration, when provided by the version, must also be distinguished from Client Policies. Permissions to use initial access tokens, registration access tokens, or the Admin REST API are not the same issue as security requirements on registered clients.

## 2. The Condition, Policy, Profile, and Executor Model

The four concepts have distinct roles:

| Component | Responsibility | Meaning Example |
|---|---|---|
| Condition | Determines when a policy applies | Client belongs to public group or matching update context |
| Policy | Connects conditions to profiles and enabled/disabled state | Apply browser profile to selected set of clients |
| Profile | Groups a reusable set of executors | Requirement set for clients using Authorization Code |
| Executor | Performs supported checks or actions at corresponding events | Require PKCE or check redirect URIs |

```mermaid
flowchart LR
    E[Supported registration, update, or request event] --> C[Evaluate conditions]
    C --> P[Enabled and matching policy]
    P --> F[Referenced profile]
    F --> X[Executors supporting that event]
    X --> R[Accept, reject, or configuration action per executor]
```

The diagram does not mean every executor runs on every event. There are executors for registration/updates, executors checking requests, and executors with separate lifecycle behaviors. You must know where a requirement is enforced.

### Policies Select Targets, Profiles Describe Requirements

Separating these two parts enables reuse:

```text
Policy A -> selects browser client group -> Profile browser-code
Policy B -> selects similar group in another scope -> Profile browser-code
```

However, editing a shared profile can affect all policies and clients referencing it. A profile is configuration with blast radius, not merely a template document.

### Multiple Conditions and Multiple Policies

Conditions within a policy are evaluated together per mechanism semantics, typically requiring all to be satisfied for that policy to match. If a condition type supports negation, evaluate that option too when reading configs.

To express distinct target sets sharing the same requirements, multiple policies referencing one profile or a supported condition design may be needed. Do not assume a condition list acts as an arbitrary OR expression.

Multiple policies can apply to the same client/request simultaneously. Do not treat them like firewall rule chains where "more specific wins" or "last allow suffices." Requirements can overlap; conflicts must be resolved in design and verification.

## 3. Identify Enforcement Events Before Writing Requirements

One requirement may require multiple control points:

| Requirement | On Registration/Update | On Request |
|---|---|---|
| Allow redirect URIs only per rules | Validate configuration saved on client | May need usage validation in flow per supported mechanism |
| Require PKCE S256 | Can set/constrain config | Validate corresponding authorization/token flow |
| Require client authentication method | Validate selected method | Verify request proof |
| Permitted signature algorithms | Validate configured algorithm | Validate actual signed data per executor/flow |
| Client secret lifecycle | Control credential-related operations | Usage/expiration behavior per configured mechanism |

The table illustrates requirement analysis, not claiming a single executor always handles both columns.

For each executor, confirm:

```text
which events does it support?
does it validate, auto-configure values, or reject?
which registration/update paths trigger that event?
when are existing objects affected?
what are the returned errors and operational evidence?
```

If you cannot answer these, saying "the policy is enabled" is too vague to serve as control evidence.

## 4. Classify Clients Before Applying Profiles

A blanket requirement for all clients easily breaks valid flows. Classify by security model, not merely by owning team name.

| Client Group | Characteristics | Typical Requirements to Evaluate |
|---|---|---|
| SPA/public client | Cannot keep static secrets safely | Authorization Code, suitable PKCE, strict callbacks/origins |
| User-login backend | Capable of holding server credentials | Client authentication, redirect URIs, code flow protections |
| Machine-to-machine worker | No browser user in main flow | Machine auth method, minimal grants, roles, and scopes |
| Strict security profile client | Has distinct mandatory requirement set | Algorithms, signed requests, token binding, or other profile mandates |
| SAML client | Uses different structure and flows from OIDC | Entity ID, endpoints, signatures, and assertions per protocol |

Do not apply OIDC PKCE requirements to a SAML client. Do not require an SPA to hold a client secret. Also, do not infer all confidential clients are machine-to-machine: a user-login backend and a worker have different needs.

A common baseline can exist, provided it uses requirements truly meaningful for the entire selected set. Additional profiles apply to specialized groups.

## 5. Conditions Are Also a Security Boundary

A wrong condition can cause a policy never to apply or to apply too broadly. This is as serious an error as choosing the wrong executor.

For example, a policy requires `private_key_jwt` only when the client self-declares as belonging to a "sensitive" group. If a registrant can omit that label while still requesting the same API permissions, they can bypass the requirement.

Classification must rely on governed data and processes:

- Who may modify attributes or configs used to select policies?
- Is there a baseline still applying when a client is unclassified?
- If a client changes type or removes a scope, does it escape requirements while keeping permissions?
- Can broad administrators create configurations outside checked paths?
- Do conditions based on the updater apply correctly to later login requests?

A condition meaningful only during registration/update may not carry the same data when processing a token request. Do not reuse it across all events without verification.

Conditions based on client scopes must also be evaluated carefully. Attaching or removing a scope can alter the selected policy set; scopes must not become a self-service off switch for security requirements outside authorized bounds.

## 6. Example Design of Organizational Profiles

The following table is a design specification, not a list of executor IDs or directly importable configuration.

| Internal Profile | Target | Requirements to Implement via Supported Mechanisms |
|---|---|---|
| `org-browser-code` | Browser clients using code flow | PKCE S256 per profile, controlled redirect URIs, no out-of-policy flows |
| `org-server-confidential` | Backends with credentials | Approved client authentication method, appropriate algorithms when signed |
| `org-machine-sensitive` | Workers accessing sensitive business | Machine auth method per profile, grant restrictions, token binding if mandated |

Some requirements have suitable built-in executors; others must be implemented in other configurations, APIs, infrastructure, or authorization workflows. Do not write a sentence in a profile and assume the server enforces it.

For example, the requirement "worker may only read tenant A invoices" needs roles/scopes plus tenant verification at the API. Client Policies do not turn that sentence into a data filtering rule.

### Requirement-to-Control Traceability Table

| Requirement | Where Enforced | Evidence |
|---|---|---|
| Browser client sends valid PKCE | Executor/appropriate flow config | Missing or wrong request rejected |
| Worker uses approved auth method | Authenticator and supporting executor | Other methods rejected |
| No permission to export invoices | Role assignment and role scope mapping | Token/API disallows export |
| No cross-tenant access | Data policy at API | Valid role with wrong tenant rejected |
| Credential rotation | Credential mechanism and consumer operations | New version works, old removed on schedule |

This prevents assigning Client Policies responsibilities outside their capabilities.

## 7. Configuring Profiles and Policies in Keycloak

Item names and executor sets depend on version. The Client Policies/Client Profiles area typically resides in the corresponding realm administration section.

### Step 1: Inventory Deployment Capabilities

Identify the Keycloak version, available executors/conditions, and configuration management mechanisms. If built-in profiles exist for a standard profile, read the live configuration of that profile in your environment before using it.

Built-in profiles may be shared configs or have edit restrictions by version. When customization is needed, use supported realm profile creation rather than assuming directly editing built-in entries is stable.

### Step 2: Create Purpose-Clear Profiles

Name by responsibility, describing scope and owner. Add each necessary executor and set parameters per the agreed profile.

For each executor, document one accepted case and one rejected case. If an executor auto-sets configuration values, verify the resulting state after saving rather than merely predicting that requests will be blocked.

### Step 3: Create Policies and Select Conditions

Create the policy, select conditions identifying the right set of clients/contexts, and reference the profile. Check the policy's enabled/disabled state.

Do not test only clients inside the target set. Test similar clients outside the set, unclassified clients, and clients changing classification.

### Step 4: Check Overlapping Policies

List all policies that can apply to the same target. Check whether executors impose conflicting requirements on methods, algorithms, or configuration values.

Do not let a profile named "baseline" hide a requirement that is stronger than or conflicts with a specialized profile. Every requirement must have clear combined semantics.

### Step 5: Test All Active Management Paths

Test Admin Console, Admin REST API, dynamic client registration, and actual import/deployment paths within the system's scope. Do not assume a Console outcome proves every config-modification path goes through the same hook.

If an import path does not trigger a corresponding check, add checks in pipelines or post-deployment audits. Never use a missing check on one path as a routine way to bypass policies.

## 8. Managing Configuration via API and Source Control

Configurations can be read via corresponding admin resources, such as:

```http
GET /admin/realms/{realm}/client-policies/profiles
Authorization: Bearer <admin-access-token>
```

```http
GET /admin/realms/{realm}/client-policies/policies
Authorization: Bearer <admin-access-token>
```

Check the endpoint contract and schema of the deployed version before automating updates. Do not invent executor IDs, parameter names, or payloads from a business design table.

A configuration management workflow should:

1. Read current state and identify pipeline-owned parts.
2. Compare against approved desired configuration.
3. Verify referenced profiles actually exist.
4. Update per API-supported methods and dependency order.
5. Read back to verify post-write state.
6. Run meaningful verification requests.

Do not send a list containing only new policies and assume the API preserves all other policies. Understand whether updates replace the configuration set or patch partially.

Policy/profile configurations can be stored in source control once sensitive data is removed and review workflows apply. Policy changes alter realm security behavior, so diffs must be clear enough for reviewers to assess blast radius.

Do not let pipelines silently overwrite changes outside their managed scope without detecting drift. If emergency Console edits are allowed, have a process to reconcile those edits back into the authoritative config source.

## 9. Applying to Existing Clients

This is where policy impact is easiest to overestimate.

Enabling a policy does not automatically:

- Scan and fix all existing clients.
- Change credentials at applications.
- Alter already issued token payloads.
- Terminate all sessions not meeting the new profile.
- Update integrator libraries.

Impact depends on events handled by executors. An update-time requirement may only surface when a client is edited. An authorization or token request requirement may cause an old client to be rejected on its next use.

Therefore, separate:

```text
Inventory: do current clients comply?
Block bad changes: are new operations controlled?
Enforce requests: are non-compliant requests rejected?
Remediate: by what workflow are clients and consumers fixed?
```

An old client might still log in today yet fail to update tomorrow because its legacy config violates write-time checks. Test editing an unrelated field to understand full checking behavior, rather than testing only new client creation.

## 10. Controlled Security Hardening Rollout

### Phase 1: Inventory and Classify

List clients, owners, flow types, auth methods, libraries, callbacks, and sensitivity levels. Identify internal administrative clients to avoid a blanket policy breaking operational access.

Do not treat ownerless clients as permanent exceptions. They must be assigned ownership or handled per application lifecycles.

### Phase 2: Test in an Equivalent Environment

Use representative configs and libraries. Test valid and invalid behaviors for each group. If using a cluster, test through real nodes and routing paths.

Config evaluation or comparison tools can help prepare, but do not assume a uniform monitor-only mode exists across all executors. If an executor rejects requests when enabled, treat that as live impact.

### Phase 3: Prepare Consumers

Update libraries, PKCE, auth methods, or credentials in applications before mandatory enforcement breaks legacy flows. For keys/certificates, prepare public key sources, trust, and rotation per profile.

### Phase 4: Apply to a Small Cohort

Choose conditions narrow and trustworthy enough to roll out first. Monitor errors, confirm out-of-scope clients remain unaffected, and keep a concrete rollback plan.

If multiple policies overlap, check the effective combined set rather than looking only at the new policy.

### Phase 5: Expand and Sunset Exceptions

Expand once conditions are proven. Exceptions need justification, owner, scope, expiration, and a remediation plan.

Do not create an exception group that registrants can add themselves to. Policy bypass paths must be protected at least as strictly as the requirement they waive.

## 11. Rotation and Token Binding Still Require External Operations

### Secret Rotation

If using executors tied to client secret lifecycles, understand triggers, timestamps, generation/regeneration behavior, and old secret acceptance in the live config.

Policies do not update secrets across every replica, worker, or application secrets store. Situations can occur where Keycloak switched credentials while consumers haven't reloaded configs.

Evidence must cover both server and consumers, not merely profile status.

### Private Keys and Certificates

A requirement for signed JWTs or X.509 must go alongside managing private keys, public keys/JWKS, trust stores, caches, and expirations. Picking a strong method without being able to operate rotation can cause outages or prolonged security exceptions.

### Sender-Constrained Tokens

If a profile requires certificate-bound tokens or an equivalent mechanism, proper issuance is only half the story. Receiving APIs/gateways must enforce binding against real evidence.

Do not view an executor requiring strong client authentication as proof that all access tokens have become sender-constrained. These two goals must be verified separately.

## 12. Error Monitoring and Root-Cause Investigation

When requests begin failing after a policy change, distinguish:

```text
did the condition match the wrong target?
is the referenced profile wrong or missing?
does the executor not support the expected event?
is the real request actually violating the requirement?
has the consumer not been updated yet?
is another policy also applying?
```

Useful data includes realm, Client ID, timestamp, operation type, request correlation, config version, and related errors. Granular policy/executor observability depends on logging and version mechanisms; do not assume every decision is available under one uniform event schema.

Configure user/admin events and logs fitting investigative needs, while inspecting actually issued data. Retain profile/policy change evidence and before–after configs to link errors to causes.

Do not log client secrets, private keys, client assertions, authorization codes, or full tokens just to "see why the policy rejected." Those values remain sensitive evidence.

### When Rollback Is Needed

Rollback must pinpoint the exact policy/profile and target set to restore. Do not disable all realm controls just because one client wasn't prepared.

After rollback, check new logins, refreshes, and active machine-to-machine paths. If an executor altered configs or credentials, merely disabling the policy may not revert prior changes. Have a recovery plan matching the executor's behavior.

## 13. Limitations to Document in the Design

| Limitation | Practical Consequence |
|---|---|
| Executors handle only supported events | Do not assume all import/update paths undergo identical checks |
| Conditions may rely on mutable data | Protect classification sources and maintain suitable baselines |
| Profiles are reused | One change can affect multiple clients |
| Existing clients are not all auto-remediated | Require inventory and migration plans |
| Old tokens/sessions keep their own lifecycles | Handle revocation via actual mechanisms |
| Security profiles span multiple layers | Client Policies do not replace API authorization and infrastructure |
| Features evolve across versions | Re-verify behavior when upgrading Keycloak |

In multi-tenant realms, conditions and policy edit permissions must also be treated as sensitive admin resources. Someone editing a shared profile can alter requirements for multiple tenants without touching individual clients directly.

## 14. Applied Scenario

An enterprise has 80 OIDC clients. Most use code flow, yet some SPAs do not send required PKCE. The platform team wants to enforce a consistent browser profile.

An unprepared rollout creates a profile requiring PKCE, attaches it to a policy covering all clients, and enables it immediately. The result can be apps breaking login, workers swept into an inappropriate scope, and ops unsure which policy caused errors.

A better design requires:

1. Classifying SPAs, login backends, and machine-to-machine using governed data sources.
2. Confirming executors and enforcement points truly support the requirement.
3. Updating consumers, testing valid/invalid requests and legacy/newly updated clients.
4. Enforcing first on a prepared cohort of clients.
5. Monitoring errors alongside config versions and limiting time-bounded exceptions.
6. Expanding after proving remaining clients comply.

The PKCE requirement is proven by missing or non-compliant requests being rejected per profile while compliant requests continue succeeding. Seeing a profile name in the Console is configuration evidence, not behavioral evidence.

## 15. Verification Matrix

| Case | Result to Confirm |
|---|---|
| Client in target set and compliant | Valid flow succeeds |
| Target client sends violating request | Rejected at defined checkpoint |
| Out-of-scope client with similar name/config | Not matched unexpectedly |
| Client drops label or scope used for classification | Does not bypass sensitive requirements outside allowed rights |
| Two policies apply together | Combined requirements make sense, not relying on "last rule wins" |
| Create and update via Console/API | Behavior verified across each real path |
| Active dynamic registration/import | Know whether checks run or supplemental controls are needed |
| Unmodified legacy client | Know when it starts taking impact and how to remediate |
| Updating unrelated field | No surprise from whole legacy config failing re-validation |
| Shared profile modified | Impacted client set identified |
| Consumer hasn't loaded new credential | Detected and handled within rotation plan |
| Tokens issued before change | Validity assessed separately |
| Policy rollback | Restores desired behavior, accounting for previously written effects |
| Keycloak upgrade | Behavioral test suite confirms profiles remain accurate |

Client Policies turn repetitive requirements into consistent enforcement. A design meets the bar when you know exactly which targets are selected, which events are checked, what executors do, and which control layers must still be implemented externally.