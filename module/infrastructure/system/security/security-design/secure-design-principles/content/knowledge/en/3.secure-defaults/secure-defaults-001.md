# What Is a Secure Default?

## Learning Objectives

After this lesson, you can:

- Explain **secure default** and why a system must be protected as soon as it is created, installed, or activated.
- Distinguish **secure by default**, **default deny**, **secure by design**, and **fail secure** in architectural decisions.
- Identify insecure default values related to access permissions, data, network interfaces, configuration, secrets, and administrative functions.
- Design a secure initial state for a feature and explain how to grant permissions or enable capabilities intentionally.
- Propose tests to verify default configurations and detect changes that weaken protection levels.

## 1. Understanding Secure Defaults Properly

A **secure default** is a value or behavior pre-selected by the system to reduce security risk **when a user, operator, or service has not actively configured anything further**. In secure design, the **secure by default** principle requires a product's initial state and default behavior to protect assets at an appropriate level, even when users are unaware of every security option.

In other words, if a team creates a new project, a customer opens an account, a service starts for the first time, or a resource is provisioned automatically, the system must start from a controlled state. Accessing sensitive data, granting privileges, or opening administrative interfaces requires an **explicit authorization decision** tied to the right subject and usage need.

Examples in a document storage application:

- A new document is **private** until the owner chooses to share it with specific recipients.
- A new account only receives a **basic role**, not automatic administrative privileges.
- A new file bucket is **not public**, even if the creator forgets to configure permissions.
- Logging does not record login tokens, passwords, or sensitive file contents by default.
- APIs only accept defined protocols and authentication methods; failures in the authorization service do not turn into implicit access.

The opposite of a secure default is a design that shifts the burden onto the deployer, such as "make the bucket publicly accessible for convenience, and whoever needs security can turn it off," "make the default account admin for easy testing," or "if permissions are not configured, anyone can access it." Such choices turn a single forgotten step into a system-wide vulnerability.

> **Core idea:** Users do not need to know every security pitfall to have a sensible starting state. However, "secure by default" does not mean forbidding all functionality. The system must still meet core needs through safe and understandable usage paths.

### Secure Default Is an Architectural Decision

Default values can be specified across multiple layers: application configuration, IAM policies, data schemas, resource provisioning APIs, gateways, infrastructure as code, and user interfaces. A "Private" toggle in the UI is not enough if the API lets a client send `visibility=public` without permission checks, or if the underlying bucket still allows anonymous reads.

Therefore, a secure default must be **enforced at the appropriate trust boundaries**. The UI displays choices; the request-handling service is responsible for verifying identity and permissions; and the storage layer should have complementary policies limiting impact if an upper layer fails.

## 2. Distinguishing Related Concepts

| Concept | Question It Addresses | Example |
| --- | --- | --- |
| **Secure default / secure by default** | What state is the system in **before customization**? | A newly created document has `visibility = private`. |
| **Default deny** | When **no matching allow rule exists**, how is a request handled? | If no document read permission is found, return a denial. |
| **Secure by design** | Are the architecture and the entire development lifecycle designed to reduce risk from the start? | Separating services, defining trust boundaries, limiting privileges, and verifying security in the design. |
| **Fail secure / fail closed** | When a security control **fails or cannot reach a conclusion**, how does the system behave? | If the permission check service errors, do not grant file download access. |
| **Least privilege** | How much **permission** is each person or component granted? | A file-scanning worker can only read the quarantine area and cannot delete the entire bucket. |
| **Defense in depth** | What layers of control exist if one layer is bypassed? | Permission checks at the API and restricted access policies on object storage. |

These concepts are closely related but not synonymous. `visibility = private` is a **safe initialization value**; the rule "deny unless explicitly permitted" is the **default authorization behavior**. When the authorization service times out, deciding not to allow access automatically is **secure failure handling**. Separating permissions between the API and the worker is part of a **protective architecture**.

In practice, secure by default is an essential part of secure by design: the design must ensure that the normal usage path leads to a safe state, while error and exception cases are also managed.

## 3. Where Do Secure Defaults Apply?

There is no single `secure = true` flag. Each asset, resource type, and entry point has a set of defaults to decide on.

| Scope | Risky Default | Recommended Secure Default |
| --- | --- | --- |
| **Accounts and roles** | Creating accounts with admin rights; overly broad inherited permissions | Least-privileged role sufficient for initial use cases; elevated privileges granted separately. |
| **Documents and data objects** | New files public; objects without an owner | Private, bound to an explicit owner/tenant, with per-object permission checks. |
| **Network connections** | Services listening on all interfaces; debug ports open to the Internet | Open only required ports and access paths; restrict administration to an appropriate trust domain. |
| **APIs** | New endpoints allow all roles; allow `*` in every case | Declare explicit access policies, authenticate/authorize on the server, and deny when no policy matches. |
| **Storage** | Public buckets; read/write/delete permissions across the entire store | Private store, permissions separated by operation and object scope. |
| **Communication and data in transit** | Allowing unencrypted protocols or skipping certificate verification | Use protected connections and verify the peer according to risk requirements. |
| **Secrets and credentials** | Shared sample passwords; hard-coded tokens; secrets appearing in logs | Do not use shared default secrets; provision unique secrets, store via an appropriate secret system, and mask sensitive values. |
| **Logs and observability data** | Logging all headers, tokens, request bodies; broad log-read permissions | Record enough detail for investigation while stripping sensitive data, restricting read access and retention. |
| **Inputs and file uploads** | No limits on size, duration, or content type | Enforce business-aligned limits, validate data, apply quotas, and isolate untrusted file processing. |
| **Features and integrations** | Auto-enabling webhooks, data exports, or external integrations | Enable only features needed for the default flow; sensitive integrations require active configuration. |
| **Data lifecycle** | Retaining all data indefinitely; allowing uncontrolled bulk exports | Retention policies aligned with purpose, access scope, and applicable requirements; support controlled deletion. |
| **Deployment and operations** | Debug enabled in production; sample accounts left active | Secure production configuration, no public debug exposure, separation of deployment and operational permissions. |

No single set of defaults fits every system. For example, log retention, data-sharing permissions, and upload limits depend on business, security, legal, and operational requirements. What is mandatory is **being able to justify the chosen defaults**, especially when assets are sensitive or have a wide blast radius.

### Attack Surface and Trust Boundaries

An insecure default can automatically expand the **attack surface**. When a new object store defaults to public, external actors on the Internet gain an access path. When an admin port opens automatically, the system gains a high-privilege entry point. When all services share a single broad-permission account, compromising one component enables movement to many more resources.

Conversely, secure defaults reduce exposure right from the initial state. However, **reducing ports** and **reducing privileges** are not the same action: an API may still need to exist, while its access must be restricted by identity, permissions, actions, and target objects. Threat modeling helps determine which defaults to choose by identifying actors, assets, data flows, attack paths, and potential consequences.

## 4. End-to-End Example: Creating a Document Storage Workspace

Suppose a platform lets an organization create a new workspace, add members, upload documents, and share them with others. Compare two initialization states:

| Attribute at Workspace Creation | Risky Default | Recommended Secure Default |
| --- | --- | --- |
| New member role | `admin` | `viewer` or basic role based on need; grant write/admin rights intentionally |
| New document visibility | `public` | `private` |
| Link sharing permission | Every member can enable anonymous links | Only users with sharing permission; feature controlled by organization policy |
| File bucket | Public read allowed | Private, accessible only to service identities with minimal permissions |
| Newly uploaded file state | `downloadable` immediately | `pending_review` or safe processing state until appropriate checks pass |
| Admin interface | Accessible from anywhere | Requires strong authentication and architectural access restrictions |
| Information in logs | Logs share URLs and access tokens | Does not log tokens or secrets; reduces sensitive details in logs |

In this design, a new workspace works out of the box: the owner creates documents, views their own documents, and invites others through an explicit workflow. Yet strangers have no read path to the data, and new members do not receive privileges they do not need.

### Flow for Granting Permissions from a Safe State

```mermaid
flowchart TD
    A["Create document"] --> B["Default: private, not shared"]
    B --> C{"Share requested?"}
    C -->|"No"| B
    C -->|"Yes"| D["Authenticate requester"]
    D --> E{"Authorized to share document?"}
    E -->|"No or cannot verify"| F["Deny, keep private"]
    E -->|"Yes"| G["Specify recipients, scope, expiration"]
    G --> H["Save grant and record appropriate audit"]
    H --> I["Allow access only within granted scope"]
```

The diagram highlights three key points:

1. **The initial state protects the asset:** a newly created document is not shared automatically.
2. **Opening access is an explicit action:** a share request must pass through authentication, authorization, scope definition, and change logging.
3. **Missing information or control errors do not become access:** when the sender's sharing permission cannot be confirmed, the document stays private.

This example also shows that changing `defaultVisibility` on the frontend alone is insufficient. The document creation endpoint, database, permission-checking mechanism, and storage policy must all enforce the same behavior.

## 5. Illustrating How to Enforce Secure Defaults

### 5.1. Setting Defaults on the Server Side

Suppose an API allows creating documents. In the illustrative code below, `owner_id`, `visibility`, and `state` are decided on the **server**; the client cannot supply a different owner to gain unauthorized access. This is Python pseudocode illustrating the rule and does not include full storage or authentication handling.

```python
def create_document(authenticated_user, request, repository):
    if authenticated_user is None or not authenticated_user.active:
        raise Unauthorized()

    # Client only provides permitted business content.
    title = validate_title(request.title)

    document = repository.insert({
        "title": title,
        "owner_id": authenticated_user.id,
        "visibility": "private",      # Default: not shared.
        "state": "pending_review",   # Default: not yet served for download.
    })
    return {"id": document.id, "state": document.state}


def can_download(authenticated_user, document):
    # Unauthenticated or state not approved: deny by default.
    if authenticated_user is None or not authenticated_user.active:
        return False
    if document is None or document.state != "approved":
        return False

    # Sharing permissions, if any, must be checked separately against
    # an explicit and currently valid authorization grant.
    return document.owner_id == authenticated_user.id
```

The core principle is **independence from untrusted client data**: the UI may display the privacy selection, but the server decides the default state and permissions. When implementing sharing, add a flow that checks sharing permission, recipient permission, and grant validity; do not simply change `can_download()` to return `True` for every document with a `shared` flag.

If the system uses a database schema, default constraints and `NOT NULL` also help prevent documents from lacking a defined state. However, a database default of `private` **does not replace** permission checks on every read path.

### 5.2. Default Configuration and Override Capabilities

The hypothetical configuration below shows a service's initialization values:

```yaml
# Illustrative internal policy example, not syntax for a specific product.
defaults:
  new_document_visibility: private
  new_member_role: viewer
  debug_endpoint_enabled: false
  anonymous_sharing_enabled: false
  require_encrypted_transport: true
  public_storage_access: false

upload:
  max_size_mb: 20
  process_untrusted_files_in_isolation: true

authorization:
  behavior_without_matching_permission: deny
  behavior_when_policy_unavailable: deny
```

In a real system, values like `deny` or `private` only take effect if the enforcing component **actually reads and applies** them. Testing must evaluate running behavior rather than stopping at finding the right line in a config file.

Some organizations need to allow deviations from defaults, such as enabling link sharing for external collaboration projects. In such cases, the system should provide an explicit opt-in action defining who may enable it, the scope of the change, appropriate warnings, and an audit trail for later review. Depending on the risk, modification rights may be restricted to administrative roles or require approval.

### 5.3. Infrastructure-Layer Defaults

Placing server-side permission checks on the API is necessary, but insufficient if the file bucket still has an anonymous-read policy. A defense-in-depth design typically combines:

- Data/file stores created in private mode with no public permissions.
- Service identities permitted to perform only required actions on appropriate resources.
- Admin, debug, or database interfaces not exposed to public networks automatically.
- Data exports, webhooks, and outbound connections enabled only via controlled configuration.
- Observability systems detecting unexpected post-deployment configuration changes.

Note: **initialization defaults** can differ from the **state after multiple upgrades**. Control configuration drift, migrations, and resources carried over from older versions.

## 6. Designing Secure Defaults Through Threat Modeling

To choose well-founded safe values, start from assets and risk scenarios rather than habit. This process can be carried out directly during design review:

1. **Identify assets and actors.** Who owns documents, personal data, secrets, administrative rights, and compute resources? Which actors can interact directly or indirectly?
2. **Identify "unconfigured" moments.** During creation, account registration, API calls with missing fields, reinstallation, backup restoration, or IaC provisioning, what does the system choose?
3. **Map access paths.** Point out entry points and trust boundaries, including internal APIs, queues, workers, object storage, external integrations, and admin ports.
4. **Describe scenarios if defaults are wrong.** If a resource becomes public, a role is elevated, a token is logged, or an unscanned file is downloaded, who can exploit it and what is the impact?
5. **Choose low-privilege, low-exposure values.** Permit only what is necessary, and define controlled paths with a clear user experience for elevating privileges or enabling features.
6. **Define failure behavior.** If policies cannot be queried, owner metadata is missing, or state cannot be verified, what state does the system remain in?
7. **Verify with negative cases and deployment tests.** Test unauthorized requests, absent configuration, upgrades, out-of-scope operations, and dependency failures.

Example of mapping threat modeling to defaults:

| Threat Scenario | Asset and Impact | Chosen Default | Verification |
| --- | --- | --- | --- |
| A new workspace member accidentally gets organization-wide delete rights | Data integrity and availability | New member role only has basic permissions | New account cannot delete or change permissions on others' documents. |
| A sensitive document becomes public immediately upon upload | Document confidentiality | New files private; not served until processing completes | Anonymous users and unauthorized members are denied. |
| A debug port containing internal data starts up exposed to the Internet | Data and administrative control | Debug disabled in production environments | Cleanly deployed environment cannot reach the debug port externally. |
| Authorization service error causes API to skip checks | Object access control | If unverifiable, deny sensitive requests | Simulate timeout or dependency failure; ensure no data is returned. |
| Compromised worker has permission to delete all files | All tenants' data | Least-privileged worker identity, scoped resources | Worker attempting out-of-scope deletion must fail. |

If a new design requires a less restrictive default, the team must state **why** it is needed, who is affected, compensating controls, and how it is verified. For example, a public knowledge-sharing platform may intentionally create content as public, yet still distinguish public content from private drafts, confidential documents, and personal data.

## 7. Common Implementation Mistakes

### "Default Private" Exists Only in the UI

A `Private` dropdown selection does not guarantee security when a client can call the API with `public` or change `ownerId`. **Controls must reside on the server and in data access policies**. Tests should bypass the UI and call the API directly.

### Missing Configuration Means Allow

A common mistake is using policies like "if no role is found, skip the check," "if no network allowlist is present, open all addresses," or "if the policy fails to load, temporarily allow access." The design must treat **missing configuration** as a normal test case; for sensitive operations, a valid allow policy must exist before proceeding.

### Labeling It Secure While Leaving System Permissions Overly Broad

An application may check per-document permissions, yet both the API and worker share an account with rights to delete any object. When one process is compromised, the impact extends far beyond the required operation. Secure defaults must accompany least privilege at both machine identity and infrastructure policy layers.

### Secure Defaults That Are Too Hard to Use

If the legitimate workflow is too inconvenient, operators may look for ways to disable controls broadly. Therefore, provide narrow, understandable ways to grant access: select specific recipients, reasonable expiration, clear scope, readable notices, and revocation. **The normal usage path should naturally guide users to safe choices**.

### Checking Fresh Installs Only, Forgetting Upgrades and Legacy Resources

Resources created when the product still defaulted to public may stay public after the initialization value is fixed. Inventory existing resources, assess user-impacting changes, choose an appropriate migration strategy, and notify users when access permissions change. Never assume fixing a default value resolves existing resources.

### Confusing Fail Secure with Always Returning Errors

Fail secure means not granting access or disclosing data when a required control cannot reach a reliable conclusion. It **does not require halting the entire system** on every error. Sensitive operations can be isolated, retries bounded, and public functions that do not depend on the failing control can remain available. Specific decisions must be based on the threat model and availability requirements.

## 8. Testing Secure Defaults as a Design Requirement

Default values can be altered by new releases, admin forms, environment variables, cloud policies, or data restores. Therefore, test both the **actual initial state** and **behavior when configuration is missing**.

| Test Case | Expected Result |
| --- | --- |
| Create a new account without passing `role` | Assigned the basic role per policy, with no admin rights. |
| Create a document via API without passing `visibility` | Document is saved as private; others cannot read it. |
| Send someone else's `ownerId` in the document creation payload | Server does not trust unauthorized values and does not create a document under another subject. |
| Query a document without appropriate permission | Denied, returning no sensitive content or unauthorized data. |
| Temporarily stop the authorization service | Sensitive documents are not served to callers whose permissions cannot be verified. |
| Deploy a new production environment from standard config | No unintended public storage resources; no open debug endpoints. |
| Create a new file and simulate worker processing failure | Unapproved file is not served for download. |
| Upgrade version or run migration | New defaults are correct; legacy resources are handled per a verified migration plan. |

Test at a minimum of three levels:

- **Unit:** resource creation functions set safe values; authorization logic denies when policy or required context is missing.
- **Integration:** API, database, storage, and service identities genuinely block unauthorized access; test omitting configuration options.
- **System/Deployment:** a freshly provisioned environment has proper network permissions, storage permissions, debug settings, secrets, and observability configuration; re-verify after upgrades.

You can also monitor metrics such as unexpected public resources, granted privileged roles, active security exceptions, and policy changes. Metrics help detect loosened configurations, though they cannot replace behavioral verification of the system.

## 9. Practice: Choosing Defaults for a Webhook Service

**Context:** The product team is adding webhooks to send event notifications to customer URLs. When a new organization is created, no webhook configuration exists yet.

Answer the following:

1. If webhooks are enabled automatically and accept any URL, which assets and boundaries are affected?
2. Which default values should be chosen for the new webhook feature?
3. How should the system behave when no secret exists to authenticate messages or when the target URL cannot be verified against policy?
4. Write two negative test cases to verify the defaults and error handling.

**Analysis hints:** A webhook is an **outbound connection from the service to external systems**. If the destination URL is user-controlled, the application risks sending sensitive data to the wrong destination or accessing unintended internal resources (SSRF). Sensible defaults include **keeping webhook delivery disabled**, allowing only administrators or authorized roles to create configurations; limiting event types and payload data; validating URLs and controlling destination connections; issuing a dedicated signing secret per integration; enforcing timeouts, bounded retries, and logs that never leak secrets. When required data is missing or the destination violates policy, configuring or sending must be rejected with clear feedback.

**Two sample negative tests:** (1) a new organization emits no webhook requests before configuration is enabled; (2) attempting to register a URL pointing to an internal address or missing required authentication info causes the configuration to be rejected by policy with no outbound connection made. Destination filters must be enforced at connection time and handle redirects or DNS resolution changes; validating the URL string solely at save time is not enough.

## 10. Secure Defaults Review Checklist

Before approving a design or releasing a new feature, verify:

- [ ] Assets, actors, and initial state when a resource or account is created are explicitly specified.
- [ ] Default access and privileges are restricted to actual needs; no high privileges are granted unconditionally.
- [ ] Sensitive data defaults to private with an explicit owner/tenant scope.
- [ ] Administrative, debug, storage, and outbound entry points do not expand exposure unintentionally.
- [ ] API, database, and infrastructure are consistent with the default choices rather than relying solely on UI values.
- [ ] Safe behavior is defined for missing config fields, unmatched policies, or failing controls.
- [ ] Clear paths exist to grant permissions, enable features, and revoke access; privilege expansion is bounded and auditable.
- [ ] Negative tests cover missing configuration, unauthorized requests, and failing security dependencies.
- [ ] Verification plans cover fresh deployments, upgrades, migrations, and pre-existing resources.
- [ ] Exceptions to secure defaults have a justification, owner, and review schedule.

## Summary

**Secure default** is a design approach ensuring a system is **safe right from its starting state**: resources are not public by default, identities do not automatically carry elevated privileges, sensitive features are not enabled automatically, and under-qualified requests are not implicitly approved. Default values must be enforced across the boundaries that actually handle permissions and data, chosen through threat modeling, verified with testing, and maintained as the system evolves. It is foundational to reducing the attack surface and preventing a single forgotten configuration step from becoming a security incident.