# Using Evaluate to Test Policies by Identity and Context

## Objectives and Scope

A policy that looks right in the UI does not necessarily produce the right decision for every user, client, and resource. Roles might be filtered out of the token, subgroups might fall outside scope, context conditions might go unread, or multiple policies might be combined with OR when the business needs AND.

The Evaluate feature of Keycloak Authorization Services lets you simulate a permission request, observe the outcome, and trace the conditions leading to a permit or deny. It is a tool for checking the policy model during design and configuration changes; verifying integration at the API remains a separate step.

After this lesson, learners can:

- Prepare an evaluation case with clear identity, client, resource, scope, and context.
- Run Evaluate with one permitted case and counterfactual cases differing by a single condition.
- Read results across the related resource, scope, permission, and policies.
- Distinguish identity attributes from contextual attributes.
- Investigate when Evaluate and live API calls produce different results.

The examples apply to a Keycloak platform managing centralized identity and multi-tenant authorization, independent of language or framework.

## 1. What Question Does Evaluate Check?

The question to evaluate is:

```text
Given identity S, client C, and context X,
do the current policies permit action A on resource R?
```

Example:

```text
S = user Minh
C = finance-portal
X = attributes used by policies
A = export
R = tenant A financial report
```

A permit result is only meaningful for the evaluated inputs and configuration. You cannot infer that Minh is allowed to export every resource, use every client, or retain access after groups and roles change.

According to [Keycloak's Policy Evaluation Tool documentation](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-evaluation-tool-overview.adoc), the Evaluate tab when editing a resource server supports three input groups:

| Input group | Role |
|---|---|
| Identity Information | Select the identity information requesting permission |
| Contextual Information | Add attributes to the evaluation context |
| Permissions | Select the resource and scope to request |

Detailed labels and result layouts may vary across versions. Always use the UI of the exact resource server being tested rather than looking at a similarly named user administration screen.

## 2. Preparing the Model and Expected Outcomes Before Clicking Evaluate

Suppose the `report-api` resource server has:

| Component | Illustrative value |
|---|---|
| Resource | `tenant-a-financial-report` |
| Control resource | `tenant-b-financial-report` |
| Read scope | `view` |
| Export scope | `export` |
| Role required to export | Client role `report-exporter` of `report-api` |
| Permitted group | `/tenants/tenant-a/finance` |
| Permitted client | `finance-portal` |

Requirement for the regular export branch:

```text
ExportTenantA = HasExporterRole
                AND InTenantAFinance
                AND UsesApprovedClient
```

Assume the tenant A report-export permission properly links these policies, and the API protects the corresponding resource. This example describes the model to prepare; the names above are not Keycloak defaults.

Prepare purposeful test identities:

| Test user | Export role | Membership | Purpose |
|---|---|---|---|
| Minh | Yes | Finance tenant A | Baseline case expected to be permitted |
| Lan | No | Finance tenant A | Isolate missing-role condition |
| Binh | Yes | Finance tenant B | Isolate organizational boundary |
| An | Yes | Subgroup of Finance tenant A | Test subgroup scope |

Do not use a heavily privileged admin account as the sole test identity. A privileged account may be granted access through another branch, masking bugs in the branch you intend to test.

Before each case, write down the expected outcome in business terms. If you simply look at the tool's output and call whatever it shows "correct", testing loses its ability to catch miswritten policies.

## 3. Setting Up Identity: User, Client, and Role Cannot Substitute for One Another

### 3.1. Choosing the Right User

The identity to evaluate is the user requesting access, not by default the administrator logged into the Admin Console.

Check the realm, account identifier, and relevant memberships. Identical display names can lead to picking the wrong test user. When using users from federated sources, you also need to know where policy-relevant memberships and roles are sourced from.

If your version provides a field to add or select roles during simulation, explicitly note which roles the tool injected for the test case and which come from the account configuration. Selecting an assumption in Evaluate is not proof that a real user's token will carry that exact assumption.

### 3.2. Choosing the Right Client in the Evaluation Context

The client is a critical input if Client policies or client-scoped roles exist. The resource server holding the policies and the application requesting permission can be two different objects.

In the example:

```text
Resource server holding configuration: report-api
Application requesting permission: finance-portal
```

Do not default to picking `report-api` in every Client field just because you have its configuration open. Check the field's meaning in the running version and the real flow you want to simulate.

For flows involving an intermediate backend, token exchange, or service account, determine which principal and client the evaluation mechanism actually sees. A machine token does not become a user identity just because an Evaluate test case picked a permitted user.

### 3.3. Knowing Where Policies Source Roles From

A Role policy can inspect roles from the token or from the user's role assignments when `Fetch Roles` is enabled; realm roles and client roles are also separate domains. This configuration is described in the [Role policy documentation](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-role-policy.adoc).

Therefore, when a simulation permits but the live API denies, one hypothesis to check is that the real token does not carry the role Evaluate used. Inspect role scope mappings and mappers before widening the policy.

Conversely, if Fetch Roles is intentionally enabled by design, looking only at the token may not fully explain decisions. Verification records must note the permission source used by the policy.

## 4. Setting Up Resource and Scope: Checking the Right Action on the Right Object

Under Permissions, start with one specific resource and one specific scope:

```text
Resource = tenant-a-financial-report
Scope = export
```

After adding that permission request, review the list before evaluating. Picking `view` and drawing conclusions about `export` is a methodological error, since the two scopes can be linked to different permissions.

Some resources may represent a resource type, while others represent an instance. Know which model is in use. A policy for the "report" type does not by itself prove that per-tenant data is properly filtered in the API.

Keycloak documentation notes that adding a request without specifying Resources or Scopes can simulate all protected resources and scopes. Thus, leaving them blank should not be interpreted as "requiring no permissions". For an initial diagnostic case, explicitly selecting the target makes the outcome much easier to explain.

Once you understand one resource/scope pair, expand to:

- Same resource with a different scope.
- Same scope with a resource belonging to a different tenant.
- Multiple resources or scopes in a single evaluation.

When evaluating multiple permissions, read the result for each permission individually. A positive result on one scope does not prove all permissions in the list were granted.

## 5. Setting Up Context: Adding Data Does Not Mean a Policy Will Use It

Contextual Information lets you supply context attributes for a simulation case. However, an attribute affects the result only if a policy reads the exact key, source, and data type.

For example, suppose a system has a policy checking trusted network zones with the contract:

```text
Policy NetworkAllowed reads context attribute request.network_zone.
Value corp is accepted.
Other values or missing attribute are denied.
```

This is an illustrative application policy, not a claim that Keycloak has a built-in key or provider named `NetworkAllowed`. Before running the test case, a policy mechanism supporting reading and evaluating that attribute must be in place.

Context cases could be:

| Case | Key | Value | Expectation of NetworkAllowed |
|---|---|---|---|
| C1 | `request.network_zone` | `corp` | Network condition passes |
| C2 | `request.network_zone` | `external` | Network condition fails |
| C3 | Not provided | None | Denied per contract |
| C4 | `request.networkZone` | `corp` | Must not be confused with the exact key |

If C1 and C2 yield the same outcome, you cannot yet conclude Keycloak ignores context. Check whether the policy ran, whether it read the right source, and whether another branch granted access.

### 5.1. Distinguishing Three Places That Hold Attributes

| Location | Example | Point to check |
|---|---|---|
| Identity | Roles, `department` claim in access token | Claim source, mapper, subject, and client scopes |
| Resource | Tenant, owner, or sensitivity level of registered resource | Resource values and sync mechanism with live data |
| Context | Environmental attributes or supplementary evaluation info | Creation source, trustworthiness, and which policy reads it |

Putting `department=finance` into context does not create an identity claim `department`. Putting `tenant_id=tenant-a` into simulation does not turn a tenant B resource into a tenant A resource.

Evaluation context documentation lists several built-in environment attributes such as `kc.client.network.ip_address`, `kc.client.id`, and `kc.realm.name`, and distinguishes identities built from tokens from execution context. See the [evaluation context documentation](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-evaluation-api.adoc).

Do not assume every provider uses every attribute listed in documentation or allows overriding every value. In particular, entering an arbitrary "time" string is not guaranteed to simulate every Time policy at that timestamp; check what testing options the provider and version support.

### 5.2. Simulated Context Does Not Prove Runtime Trustworthiness

In Evaluate, an administrator actively enters hypothetical values. In production, you must answer who is allowed to produce those values.

With `request.network_zone=corp`, if the frontend can send `corp` on its own and the API immediately trusts it, the policy can permit based on forged data. Real integration needs a verified source, such as a trusted network component determining network zones by design.

Similarly, IP addresses behind a reverse proxy depend on proxy header handling and trusted proxy lists. You cannot infer from simulating an internal IP address that the live path already prevents address spoofing.

## 6. Running a Baseline Case and Reading from Final Decision Down to Conditions

Conceptual workflow in the Admin Console:

1. Select the right realm and client acting as the resource server.
2. Open Authorization, then select Evaluate.
3. Configure the identity and client according to the defined test case.
4. Add context attributes if required by policies.
5. Add the exact resource and scope to the permission request.
6. Double-check inputs and click Evaluate.
7. Expand result details as supported by the UI of the running version.

For the baseline case Minh–finance-portal–tenant A–export, the expectation is permit if conditions and data sources match assumptions.

Read the result in order:

- What is the final permission verdict for the resource/scope pair of interest?
- Which permissions applied to that request?
- Which component policies permitted and which denied?
- How did negative logic and decision strategies combine them?
- Did any other permission simultaneously grant access that was previously overlooked?

Labels such as `PERMIT`, `DENY`, `GRANT`, or detailed tree displays may vary by UI and output mode. The essential part is distinguishing a component policy's result from the final granted permission.

If the UI displays a generated token or permission set, use it only as evidence for the simulation case. Do not put that token into public reports or treat it as a real user login session token.

## 7. Varying One Factor at a Time to Pinpoint Root Causes

After the baseline case, run counterfactual cases:

| Code | Change from baseline | Expectation |
|---|---|---|
| E01 | No change | Permit |
| E02 | Switch to Lan lacking export role | Deny |
| E03 | Switch to Binh in Finance tenant B only | Deny |
| E04 | Use a client not on the approved list | Deny |
| E05 | Request tenant B's resource | Must not infer permission from tenant A case |
| E06 | Switch scope from export to view | Per separately defined view policy |
| E07 | Use Finance tenant A subgroup member | Per intent of Extend to Children |

If adding the `NetworkAllowed` policy to the AND branch, add context cases for `corp`, `external`, and missing key. Include these cases in expectations only after the context-reading policy is implemented and linked to the permission.

A Group policy can rely on group membership or `Groups Claim` depending on configuration and version; subgroup reach depends on `Extend to Children`. These factors should be recorded in case E07, per the [Group policy documentation](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-group-policy.adoc).

Do not change user, resource, client, and context in the same step and then blame a specific role for the difference. When multiple factors change, a different outcome cannot tell you which condition caused the change.

## 8. Using Evaluate to Spot AND/OR Mistakes and Unexpected Grant Branches

Suppose E02, E03, and E04 are all permitted even though each lacks a mandatory condition. One hypothesis is that the aggregate policy is using OR combination.

For aggregated policies, `Unanimous` requires all component policies to be positive; `Affirmative` requires at least one positive; `Consensus` compares positive against negative counts. See the [decision strategy documentation](https://github.com/keycloak/keycloak/blob/main/docs/documentation/authorization_services/topics/policy-aggregated-policy.adoc).

Diagnostic flowchart:

```mermaid
flowchart TD
    S[Test case permits unexpectedly] --> I{Inputs match intended test case?}
    I -->|No| F[Fix inputs and re-run]
    I -->|Yes| P{Did expected permission apply?}
    P -->|No| M[Check resource, scope, and permission links]
    P -->|Yes| C[Inspect each component policy outcome]
    C --> A[Check AND, OR, and Negative logic]
    A --> O[Check other permissions or branches granting access]
    O --> R[Fix model intentionally and re-run all related cases]
```

One denying policy does not guarantee the final permission is denied if the model has another permitting branch. Conversely, one permitting component policy is not enough to conclude final permission is granted.

Do not debug by randomly toggling `Positive`, `Negative`, or changing strategies until a screen turns the desired color. First write out the business expression, then compare the configuration and verify each case.

## 9. When Evaluate Differs from the Live API

A successful Evaluate run proves a decision for simulated inputs. A live call also traverses token validation, context propagation, permission requests, caching, and the API enforcement point.

| Symptom | Hypotheses to investigate |
|---|---|
| Evaluate permits, API denies | Wrong token audience, expired, missing role/claim, different client, missing scope, or different context |
| Evaluate denies, API still returns data | API not enforcing permissions, missed endpoint, fallback branch, or cache keeping access open |
| Same user, two clients get different results | Different role scope mappings, mappers, Client policies, or identity propagation flows |
| Group changed, API decision unchanged | Stale token/claims, membership source, cache, or previously granted permissions |
| Same case differs across environments | Different realm, resource ID, policy, group/role data, time, or provider configuration |

A useful comparison checklist:

1. Record issuer, subject, client, and audience of the real token after verification.
2. Record the resource ID and scope the actual integration requests.
3. Compare identity claims, resource attributes, and context used by policies.
4. Compare configuration versions and evaluation timestamps.
5. Trace the outcome at the API: were permissions checked for the exact resource/action or just "has token"?

An RPT or cached decision can carry permissions evaluated before a configuration change. Therefore, record issuance time and reuse duration. Never label a failed check "Keycloak did not update" without distinguishing a fresh decision from a reused permission.

HTTP status codes do not map one-to-one to a single policy either. `401` can originate from token authentication; `403` can come from gateway or API policies; business errors can occur after authorization has permitted. Correlation IDs and sufficient logs are needed to pinpoint which layer made the decision.

## 10. Saving Verification Cases So Policy Changes Can Be Reviewed

A verification record should capture inputs, expectations, results, and rationale. The example below is an illustrative documentation format, not a Keycloak configuration schema or REST request:

```yaml
caseId: report-export-E03
purpose: Do not grant tenant A export permission to tenant B members
realm: workforce-test
resourceServer: report-api
identity:
  userReference: test-user-binh
  requestingClient: finance-portal
requestedPermission:
  resourceReference: tenant-a-financial-report
  scope: export
context: {}
expectedDecision: DENY
expectedReason: Does not belong to tenant A Finance group
policyRevision: report-export-v3
actualDecision: NOT_RUN
```

In practice, add timestamp, Keycloak version, data sources, and links to reviewed configuration. Never store secrets or full bearer tokens in test suites.

When a policy is reused across multiple permissions, re-run cases on all affected permissions—not just the case you edited. Boundary cases such as missing attributes, subgroups, wrong clients, cross-tenant resources, and timestamps near closing windows are generally more valuable than repeating many similar permitted cases.

You can turn these cases into automated tests at the appropriate integration layer once you accurately understand the inputs and protocol of your deployed version. The goal is preserving business semantics across changes, not merely proving the tool returns a successful response.

Evaluate is effective when every run is tied to a clear hypothesis: which identity, which context, which permission, and why it must permit or deny. From there, the tool explains the policy model; verification at the API confirms that model actually protects data on live traffic.