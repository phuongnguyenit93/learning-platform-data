# Secure default

## 1. What is secure default?

**Secure default** is the design principle ensuring a system's default state protects identities, permissions, and data without requiring operators to discover and manually enable every essential safeguard.

In IAM, this shows up in choices such as:

- New accounts do not automatically hold administrative privileges.
- New resources do not automatically become public.
- Requests not matching an appropriate allow rule cannot access protected resources.
- Missing critical authentication configuration does not switch the application into auth-bypass mode.
- Unapproved identity connections do not automatically create memberships.
- Tokens and credentials do not default to system-wide scope or indefinite validity.

For example, a team creates a new tenant on a document management platform. If they have not configured external sharing, the tenant's documents must stay within protected boundaries. They should not have to hunt down a "disable public access" toggle after data has already been uploaded.

Secure default does not mean every feature is permanently locked down. It makes widening permissions or sharing data an explicit, authorized, scoped action rather than a side effect of leaving a field blank or skipping configuration docs.

## 2. Distinguishing from related principles

| Principle | Core idea | Example |
|---|---|---|
| Secure default | Initial state and pre-selected values protect the system | New documents start in private state |
| Default deny | Deny when no appropriate authorization basis exists | Unmapped routes do not open automatically |
| Fail secure | Failures do not drop protective boundaries | Authorization timeout does not become ALLOW |
| Least privilege | Granted permissions do not exceed legitimate need | Reporting workload lacks member-management rights |
| Secure configuration | Running configuration meets protection requirements | Identity sources, policies, and credentials configured properly |

These principles support rather than replace each other. A system with default deny can still over-grant via default roles. An application securely configured in the current environment can still ship dangerous defaults for the next deployment.

Likewise, "secure by default" is a property of design and configuration ergonomics, not a guarantee that every deployment is secure. Operations may intentionally override a default; those overrides still require bounds and monitoring.

## 3. Secure defaults in authorization decisions

An access decision needs a basis covering subject, action, resource, and relevant conditions. If mandatory conditions have not been proven, never guess a value biased toward granting access.

For example:

```text
No membership            -> do not infer ACTIVE member.
No administrative role   -> do not infer ADMIN.
Unable to resolve tenant -> do not pick the first tenant in a list.
No policy found          -> do not open endpoint to everyone.
Missing required attr    -> do not treat condition as met.
```

The key point is distinguishing "no data", "invalid data", and "data confirming permission". All three must never be lumped into the same `ALLOW` branch.

A conceptual pattern:

```text
authorize(request):
    identity = verifyIdentityWhenRequired(request)
    target = resolveTargetFromTrustedSources(request)

    if target is invalid:
        rejectWithoutProtectedData()

    inputs = collectRequiredPolicyInputs(identity, target)

    if requiredInputsAreMissingOrInvalid(inputs):
        rejectOrReportEvaluationFailure()

    decision = evaluatePolicy(inputs)

    if decision is not a valid ALLOW:
        rejectOrReportEvaluationFailure()

    if requiredRestrictionsCannotBeEnforced(decision):
        rejectWithoutProtectedData()

    executeOnlyTheAuthorizedOperation(target, decision)
```

This is pseudocode about responsibilities. It does not mandate a single HTTP error code or require every public resource to have a user account. Public access must also be explicitly defined by policy for the exact action and resource, rather than arising from a missing check branch.

## 4. Accounts, memberships, and default roles

### 4.1. New accounts

Creating an account only establishes an identity or profile in the system. It does not implicitly prove the registrant belongs to a company or holds tenant administration rights.

A design must clearly define:

- Conditions to activate an account.
- Which baseline permissions serve that account itself.
- Conditions to join a tenant.
- Who holds authority to grant roles.
- Which actions require additional verification.

If users can edit their own profiles, mutable fields must not include administrative roles merely because roles sit on the same entity.

### 4.2. New memberships

An unaccepted invitation should not automatically grant full access. Depending on the model, invitations may exist separately or memberships remain pending until conditions are met.

When a user lacks membership in a requested tenant, never assign a default tenant role just to "help them enter the app".

If the product supports self-service tenant creation, the tenant creator's permissions can be a legitimate part of the workflow. Yet those permissions must be granted intentionally after verifying creation conditions, bound to that exact tenant, and never become platform-wide admin rights.

### 4.3. Groups and inheritance

A large group's default role can become a source of very broad permissions. Evaluate direct permissions, inherited roles, and mappings from external sources.

Never automatically map a group named "Administrators" across every identity source to a platform admin role. Mappings must be configured by an authorized party, bound to the right connection and right tenant.

States such as `null`, empty strings, or unknown enum values must be handled explicitly. Never turn them into stronger roles or `ACTIVE` status for compatibility.

## 5. Secure defaults for resources and data sharing

Secure defaults must apply to newly created resources, not only system settings pages.

| Object | Appropriate illustrative default | Action requiring explicit authorization |
|---|---|---|
| New document | Private or per verified inherited scope | Sharing outside initial scope |
| Exported report | Downloadable only by authorized parties | Creating share links for others |
| New tenant | Isolated from other tenants | Granting scoped support or integration permissions |
| New API key | Explicitly chosen minimal scope | Adding actions or resources |
| New service account | No grants outside authorization workflow | Assigning appropriate operational roles |
| New endpoint | Covered by default protection mechanism | Publishing per specific policy |

Private does not mean "anyone signed in can read". Clearly define which subjects or groups hold permissions within that scope.

If a resource inherits permissions from a project or folder, the application must verify creation within that container and understand the exact inherited permission set. An option named "default visibility" does not by itself guarantee narrow effective permissions.

Expanding sharing should clarify who gets access, which actions are allowed, and expiration limits if any. Never default to "anyone with the link" merely because the client omitted a visibility field.

Sensitive data should also not appear by default in logs, error messages, debug pages, or responses serialized directly from entities. Explicitly select which information may be disclosed per purpose.

## 6. Missing or invalid configuration

### 6.1. Missing config does not mean disabling protection

A dangerous pattern:

```text
if authentication configuration not found:
    skip authentication
```

If a file is unmounted, an environment variable is misnamed, or a secret is unprovisioned, the application can accidentally expose data externally.

For configuration essential to protecting resources, it may be necessary to refuse starting protected features or hold them not-ready until configuration is valid. Operational health checks, if any, need separate scope and must not expose data or secrets.

Never let a service accept business requests during a gap before required policies and authentication components finish loading.

### 6.2. Type and value validation

Configuration must distinguish:

- Missing key.
- Empty value.
- Wrong type.
- Value outside supported set.
- Valid value chosen intentionally.

Never rely on ambiguous type coercion to toggle authentication on or off. For instance, a string containing `"false"` must not be loosely interpreted as a security flag; schemas must define types and parsers must validate them.

An empty allowlist of accepted identity sources must not automatically mean "accept all sources". The meaning of empty must be clearly defined and verified in target environments.

### 6.3. Effective configuration is what must be evaluated

Values in sample files can be overridden by environment variables, runtime config, or another distribution source. Know the precedence order and final effective values.

Secret-free security states—such as enforcement mode, policy version, or configured source list—can be displayed to authorized operators. Never print full credentials just to prove configuration was loaded.

### 6.4. Reloading configuration

When updating policies, avoid a window where the system deleted the old version before validating the new one.

Validate the new configuration first and swap atomically. If retaining a prior valid version upon update failure, enforce policies on validity, freshness, and revocation handling; never treat "last known good" as an eternal grant.

## 7. Authentication, tokens, and session defaults

Secure defaults at the authentication layer may include:

- No administrative accounts with well-known shared default passwords.
- Individually issued credentials with lifecycle management.
- Accepting only configured identity sources and credential types.
- Validating integrity, validity, and intended audience properly.
- No automatic downgrade to weaker mechanisms when primary flows fail.
- Bounded session or credential lifetimes by design.
- Account recovery workflows protected commensurately with impact.

An access token should not default to carrying all scopes or being accepted by all APIs. A token valid in signature must still match purpose and usage scope.

In web applications, session cookies need protective attributes aligned with browser architecture and deployment setup. Never let test-environment conveniences become production configuration, such as transmitting sessions over unprotected channels or unnecessarily widening cookie scope.

Session length and token lifetime should reflect the risk model, revocation capability, and usage needs. No single default number suits all users, workloads, and actions.

### Initializing the first administrator

Systems may need a high-privilege bootstrap step. Secure design must clarify:

- Who is permitted to perform setup.
- Through which channel bootstrap evidence or credentials are delivered.
- Scope and lifetime of bootstrap capability.
- How to prevent two racing requests from creating unintended administrators.
- How to close the setup flow once completed.
- How to record results without exposing secrets.

Never make the first public registrant an administrator merely because the user table is empty. Determining "uninitialized" must tie to an authoritative process, not just a row-count check.

## 8. Identity connections, SSO, and provisioning

An external connection can authenticate users or supply attributes, yet the system must still decide which source is authoritative for tenants and roles.

Defaults to avoid:

| Dangerous default | Proper handling |
|---|---|
| Unknown issuer accepted when no allowlist exists | Accept only configured and verified sources |
| Email matching company domain automatically creates ADMIN | Onboarding and role grants via approved workflow |
| Successful SSO automatically creates memberships in all tenants | Bind to exact connection and tenant policy |
| Matching email string automatically merges accounts | Link identities via defined evidence and rules |
| Unmapped groups receive a strong default role | Grant no privileges without a valid mapping |
| SSO failure falls back to a shared local admin account | Maintain dedicated recovery process, no automatic downgrade |
| Provisioning reactivates previously removed memberships | Define re-grant authority and blocked states |

Just-in-time provisioning can be a valid choice, provided enabling it pairs with onboarding conditions, tenant scope, and initial roles. Never treat JIT as accepting every identity returned by an external provider.

A locked or offboarding tenant must not be resurrected merely because sync receives updated attributes. Lifecycle states must remain enforced conditions across authorization flows.

## 9. Runtime errors do not create new permissions

Fail secure is crucial so secure defaults do not vanish on error.

A pattern to avoid:

```text
try:
    return policy.evaluate(request)
catch:
    return ALLOW
```

If the PDP times out, membership cannot be fetched, or resources fail to resolve, the system must handle errors while keeping data boundaries intact.

Distinguish a valid `DENY` result from an unevaluable error. Responses and monitoring may differ, yet neither grants permission for protected operations.

Examples:

| Failure | Protective behavior to preserve |
|---|---|
| Unable to verify credential | Do not create authenticated identity context |
| Unable to look up membership | Do not guess ACTIVE for actions needing membership |
| Policy has no matching rule | Do not automatically allow |
| PDP returns restriction PEP does not understand | Do not skip mandatory restriction and execute |
| Tenant unresolved | Do not pick an arbitrary default tenant |
| Cache expired | Do not retain ALLOW indefinitely |
| Revocation system failing | Do not declare permissions invalidated without evidence |

Systems can design degraded operating modes, such as evaluating against a verified local policy within a bounded time window. That mode requires explicit scope and conditions. It is not a convenient branch opening every request whenever a dependent service fails.

The operational objective is ensuring authorized functions stay available via resilient architecture, rather than dropping permission controls for uptime.

## 10. Illustrative configuration example

The following YAML is a hypothetical schema describing design choices. It is not a configuration for a specific framework or product to apply directly.

```yaml
authentication:
  required_for_protected_routes: true
  accepted_identity_sources:
    - approved-company-login

authorization:
  unmatched_request: DENY
  evaluation_failure: REJECT_PROTECTED_OPERATION
  unknown_required_restriction: REJECT_PROTECTED_OPERATION

membership:
  self_registration_grants_tenant_access: false
  initial_status_for_approval_workflow: PENDING

resources:
  initial_visibility: PRIVATE
  external_sharing_requires_permission: true

credentials:
  unrestricted_scope_by_default: false
  explicit_lifetime_required: true

audit:
  include_credentials: false

runtime:
  allow_insecure_development_overrides_in_production: false
```

The key takeaway lies not in key names, but in actual behavior:

- Parsers must validate schema and types.
- Unsupported keys must not be silently ignored if doing so tricks operators into thinking controls are active.
- Services must actually enforce these choices in decisions and enforcement.
- Override sources must not inadvertently strip production constraints.
- Behavioral tests are required, rather than merely reading a seemingly safe config file.

The `PENDING` state in the example belongs to an approval-based workflow. A product with a different onboarding workflow may pick another representation, yet must still substantiate its authorization basis. Never copy an enum value while ignoring the business model.

## 11. Exceptions, test environments, and changing defaults

### 11.1. Exceptions must be scoped decisions

If opening a public resource or granting temporary permission is necessary, clarify:

- Which object and action are opened.
- Who approved it.
- Reason and expiration.
- Conditions that must still apply.
- How to revoke and verify outcome evidence.

An exception for one document should not become a `skipAuthorization` flag applied to the entire tenant or whole application.

Anyone permitted to modify exceptions effectively alters access boundaries. That permission needs corresponding protection and auditing.

### 11.2. Development must not automatically become production

Development environments may use mock identity sources or sample data. Those capabilities must be clearly separated and never activated simply because production lacks a setting.

Never include logic like "if secret missing, use sample credential". For protected features, missing critical secrets must surface as a setup error state, not a more accessible deployment.

Example docs and templates also shape real defaults because they are frequently copied. Never ship templates creating `ADMIN` en masse or recommending wildcards merely to get demos running fast.

### 11.3. Changing defaults on existing systems

A new version switching defaults from public to private can affect existing data and workflows. Distinguish between:

- Values applying to newly created resources.
- Existing values chosen intentionally by authorized personnel.
- Old fields missing because prior schemas lacked them.
- Invalid data.

Do not assume every missing value in legacy data carries the same meaning. Plan migrations, verification scope, and exception handling. Safety goals are not a reason to silently alter already-approved decisions without impact assessment.

When deploying new configuration, check whether service versions share the same schema and default semantics. An older PEP ignoring a new field can make a control look enabled while remaining unenforced.

## 12. Scenarios requiring verification

A secure default design must be tested both when operators supply no extra settings and when the system encounters abnormal data or failures.

| Scenario | Expected result |
|---|---|
| Creating a new user | No automatic privileges outside allowed workflow |
| Creating a document without sending visibility | Defined default protective scope applies |
| Creating a new endpoint without allow policy | Protected resource is not automatically exposed |
| Missing production authentication config | Does not fall back to skipping authentication |
| Empty identity-source allowlist | Does not automatically accept all sources |
| Sending unknown role or status | Does not elevate permissions via fallback |
| PDP timeout | Does not automatically produce ALLOW |
| Membership revoked while token remains unexpired | Follows designed validity and revocation mechanism |
| Loading invalid new policy | Does not create an enforcement gap |
| Client requests cross-tenant sharing | Requires appropriate permission and scope |
| Development override present in production | Blocked or detected per designed control mechanism |
| Provisioning sends data into a locked tenant | Does not automatically reactivate permissions |
| Bootstrap already completed | Setup flow no longer grants administration |
| Error log contains input credentials | Credentials are never written to logs |

Useful operational indicators include overrides that weaken protection, public resources, overly broad default grants, endpoints missing policies, and config-load errors. Observability must suffice to detect drift without exposing secrets.

Secure default keeps protective boundaries intact from the moment accounts, resources, or deployments are created. The value of this principle lies in runtime behavior: missing config does not open permissions, errors do not drop protection, and widening access is always an explicit, scoped decision.
