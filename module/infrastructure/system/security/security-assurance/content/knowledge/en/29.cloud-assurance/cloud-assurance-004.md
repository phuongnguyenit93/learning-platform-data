# Cloud Identity: Assuring Identity and Access Permissions in the Cloud

## 1. What Is Cloud Identity and Why Must It Be Assessed?

In a cloud environment, an **identity** is how the platform recognizes a principal requesting access: an employee, administrator, application, workload, CI/CD pipeline, automation service, or external partner. Identities typically carry credentials, attributes, trust relationships, sessions, and permissions allowing actions on resources.

**Cloud identity assurance** is the process of defining security requirements for identities and access permissions; implementing appropriate controls; **collecting verifiable evidence** that controls are effective; detecting deviations; and handling and verifying remediation results throughout development and operations.

In the **SECURITY_SECURITY_ASSURANCE** module, merely seeing that an account has "MFA enabled" or a role is "not administrator" is insufficient to conclude the system is secure. You must be able to answer:

1. Who or which workload can actually access which resources, and under what context?
2. How are identities created, authenticated, authorized, monitored, and revoked?
3. Are there indirect grant paths, trust federations, or temporary permissions that escalate privileges?
4. When policies change, are access events and verification results saved as trustworthy evidence?
5. If inappropriate permissions are found, who is responsible for remediating and retesting?

For example, a pipeline may hold no long-lived access keys yet still deploy to production through **OIDC federation**. If the cloud role's trust relationship accepts tokens from too many repositories or branches, an unintended pipeline can also receive deployment permissions. Assurance must simultaneously check *the token issuer, audience, subject, trust conditions, granted permissions, and logs of actual sessions*.

### Distinguishing Key Concepts

| Concept | Core question | Example |
|---|---|---|
| **Identity** | Who is the principal recognized by the system? | Employee, service account, workload identity |
| **Authentication** | How does the principal prove its identity? | Passkey, MFA, certificate, workload token |
| **Authorization** | What actions can the principal perform on which resources? | Read bucket, create VM, manage keys |
| **Federation** | How does the cloud trust an identity authenticated by another system? | Workforce SSO via OIDC/SAML, workload OIDC |
| **Role / policy / group** | How are permissions modeled and managed? | RBAC role, IAM policy, group assignment |
| **Session / token** | Within what timeframe and context are permissions enforced? | Session obtained from a Security Token Service |
| **Assurance evidence** | Based on what data can we trust the requirement is met? | Effective policy, audit events, negative-test deny results |

Properly authenticating a person **does not mean** that person should receive every permission. Similarly, an identity granted limited permissions in one place can still obtain higher privileges through a *delegation path* or another resource.

## 2. Cloud Context: Shared Responsibility and the Identity Plane

Cloud providers supply IAM services, identity federation, token issuance, logging, and governance tools. However, customers must still configure policies, bind permissions to the right subjects, manage account lifecycles, and verify access decisions under the shared responsibility model.

Components typically involved in an access request:

```mermaid
flowchart LR
    A["User / workload"] --> B["Identity Provider or workload issuer"]
    B --> C["Login / federation / token exchange"]
    C --> D["Cloud identity and temporary session"]
    D --> E["Evaluate policies, trust, conditions, org constraints"]
    E --> F{"Allowed?"}
    F -->|Yes| G["Call API / access resource"]
    F -->|No| H["Deny"]
    G --> I["Audit, detection, evidence"]
    H --> I
```

The diagram illustrates a logical flow, not the exact internal sequence of every cloud. In practice, a decision depends on multiple layers: identity permissions, resource policies, organization/tenant guardrails, session constraints, network context, and permissions enforced by the target service.

**Do not equate an Identity Provider (IdP) with the entire cloud authorization system.** SSO proves identity, whereas cloud IAM/RBAC and resource-level policies decide which actions are permitted.

### Identity Groups to Bring Into Scope

| Group | Example | Characteristic risks |
|---|---|---|
| **Human workforce** | Developer, SRE, DBA, security auditor | Forgotten accounts, weak MFA, overly broad group-based access |
| **Privileged / emergency identity** | Global admin, AWS account root, break-glass identity | Compromise allows altering controls or deleting logs |
| **Workload identity** | VM, pod, function, service account, managed identity | Credential leakage, shared roles, overly broad grants |
| **Automation / CI/CD** | Build runner, release bot, IaC runner | Broad federation trust, wrong-audience token reuse, multi-environment deploy rights |
| **External / guest / vendor** | Support partners, integrated SaaS systems | Trust relationships not revoked when contracts end |
| **Cross-account / cross-project** | Roles assumed from other accounts, service account impersonation | Delegation paths overlooked when reviewing only a single account |

A single service can use multiple identities: a host account, a Kubernetes ServiceAccount, a linked cloud role, an OAuth client application, and a database account. You must map the **identity chain**, not just inspect a single role name.

## 3. Assets, Policies, and Permission Paths to Inventory

To conduct a meaningful assessment, first establish the **denominator** of the assurance program: which identities, resources, and trust relationships are actually in scope.

- **Organizational scope:** tenant/organization, account/subscription/project, region, and dev/test/staging/production environments.
- **Objects:** users, groups, roles, service principals, service accounts, managed identities, workload pools, IAM policies, and external principals.
- **Relationships:** group membership, role assignment, role assumption, policy attachment, service account impersonation, resource trust, and federation with IdPs.
- **Lifecycle:** creation date, owner, justification, HR/IdP source, last-used signals with documented reliability, expiration date, and revocation status.
- **Criticality:** permission to change policies, access sensitive data, disable logging, administer encryption keys, deploy to production, or mint new tokens/credentials.
- **Evidence:** configuration snapshots, effective permission analysis results, access findings, change logs, and exception approvals.

Not seeing a **role listed in the console** does not guarantee no access path exists: a principal can come from another tenant, cross-account trust, federation, a resource-based policy, or a group synced from the IdP.

### Tracing a Permission End-to-End

Suppose user Alice is added to the IdP group `prod-operators`; this group is bound to an operations admin role on the production subscription. To assess this, you must link:

`Human → IdP account → group membership → federation/SSO → cloud role assignment → policy/condition → resource → API event`

If you check only the role assignment while missing that Alice remained in the group after transferring departments, the assurance program misses an account lifecycle defect. If you only have IdP sign-in logs, that is also insufficient to conclude whether Alice was permitted or denied access to specific data.

## 4. Authentication Assurance for Users

### 4.1. Account Verification and Login Methods

Integrate cloud consoles with a centralized identity management system where appropriate; require multi-factor authentication for interactive users, especially privileged roles. Where supported for the subjects and platforms, **phishing-resistant methods** such as passkeys/FIDO2 or equivalents reduce the risk of OTP theft via phishing sites.

Controls must match access scenarios: managed versus unmanaged devices, location/network, action sensitivity, session risk level, and operational exceptions. Never assume "logged in via SSO" implies MFA was used in that exact session or that the session was re-authenticated after privilege changes.

**Appropriate evidence:** mandatory MFA/conditional access policy configurations, list of in-scope identities and groups, login test results under valid and invalid conditions, sign-in records for sample sessions, and policy change history.

### 4.2. Root, Super-Admin, and Break-Glass

Every platform has top-tier privilege levels, though names and capabilities differ. For example, **AWS account root** is not identical to **Global Administrator** in Microsoft Entra ID; each identity type must be described per provider.

Management principles:

1. Minimize use of highest-privilege identities for daily tasks.
2. Protect login mechanisms per provider capabilities; store emergency credentials with control and separation of duties.
3. Define owners, use cases, monitoring methods, and post-incident audits for emergency sessions.
4. Periodically test that emergency procedures work without leaving behind secret accounts that exist indefinitely.
5. Alert on anomalous privileged actions and IAM/logging policy changes.

Avoid mechanically applying the exact same conditional access policy to every break-glass account if doing so blocks access during an IdP outage; a risk-assessed, separately monitored exception mechanism is needed.

## 5. Authorization Assurance: Controlling Effective Permissions

### 5.1. Least Privilege and Separation of Duties

**Least privilege** requires an identity to hold only the actions and resource scopes needed for the required duration. **Separation of duties** (SoD) reduces the chance that one individual or workload can create, approve, and deploy sensitive changes without independent oversight.

For example, an invoice-sending service role may only need to read one secret and write objects into one specific bucket, without needing to create IAM users, edit encryption keys, read all buckets, or delete logs.

Dimensions to evaluate together:

- **Actions:** list of allowed API actions; write/delete operations are generally more sensitive than read-metadata operations.
- **Resources:** specific account, project, subscription, region, bucket/object, secret, or key.
- **Conditions:** duration, identity claims, tags, network context, and cloud-supported conditions.
- **Delegation:** permission to assume roles, impersonate identities, pass roles to services, or mint tokens/policies.
- **Administrative boundaries:** organizational constraints, permission boundaries/session constraints, deny policies, and service-specific controls.
- **Resource permissions:** direct permissions from bucket/key/queue policies or equivalents.

**A role not named "admin" can still be dangerous** if it can launch a workload carrying a stronger role, modify policies, grant permissions to itself, or access data via resource policies. Assessing solely by role name is insufficient.

### 5.2. Permission Models and Platform Differences

| Platform | Components typically requiring inspection | Common mistakes |
|---|---|---|
| **AWS** | IAM identity/resource policies, role trust policies, session policies, permissions boundaries, SCP/RCP where applicable, policy conditions | Seeing an IAM allow and concluding effective access; missing explicit denies or role trust |
| **Azure** | Entra identities, Azure RBAC role assignments and scopes, deny assignments, managed identities, PIM, Conditional Access | Confusing Entra directory permissions with Azure resource management or data-plane permissions |
| **Google Cloud** | IAM allow/deny, principal/group membership, service account impersonation, organization policies, resource hierarchy, and conditions | Missing inherited permissions from organization/folders, or impersonatable service accounts |

This is a **conceptual map** to guide inspection. Specific effective-permission evaluation rules depend on the service, API type, time, and provider version. For example, AWS resource-based policies and cross-account access have specific semantics; an IAM simulator or policy analyzer only proves results for the simulated set of actions, resources, and context.

### 5.3. Evidence-Backed Access Reviews

Periodic access review processes must confirm *whether permissions are still needed*, not merely check a box as read. Results should record: identity owner, resource, role/grant, business justification, independent reviewer where needed, keep/reduce/revoke decision, remediation deadline, execution evidence, and retest results.

For departing employees, team transfers, expired contractors, or decommissioned workloads, reconcile authoritative sources (HR/IdP/repositories/service catalogs) against cloud state. Disabling an account in the IdP does not automatically revoke every active access key, service credential, or cloud session.

## 6. Workload Identity: Service-to-Service Authentication

Machine-to-machine communication usually cannot use human-style MFA; credentials must be bound to the **exact workload identity**, a trusted issuer, a reasonable lifetime, and least-privilege permissions.

### Common Identity Issuance Approaches

| Approach | Characteristics | Assurance controls |
|---|---|---|
| Long-lived access key / client secret | Easy to integrate but hard to rotate and easy to copy | Inventory, secret protection, permission limits, leak alerting, replacement roadmap |
| Managed identity / instance role | Platform issues temporary credentials to compute resources | Bind to exact compute, restrict roles, verify metadata/token exposure protections |
| Workload Identity Federation (OIDC or equivalent) | Exchanges external token for scoped cloud permissions | Inspect issuer, subject, audience, trust, and TTL |
| Service account impersonation | Workload acts on behalf of a target identity via delegated rights | Inspect who can impersonate, scope, and token-issuance logs |

In Kubernetes, a Pod having a Kubernetes ServiceAccount does not automatically grant cloud permissions. Cloud permissions may be linked via provider-specific mechanisms; you must inspect the **Kubernetes service account, workload selector, federation binding, and cloud role**. You must also verify that other Pods cannot use the protected workload's identity or token.

Short-lived tokens reduce the window during which a leaked credential can be used, but **do not guarantee absolute safety**: an attacker can still abuse a token while it remains valid. You must restrict where tokens are issued, where they can be used, audience, permissions, and detection mechanisms.

## 7. Federation: Controlling Trust Between IdP and Cloud

Federation allows the cloud to trust identities authenticated by another source, typically via **SAML** for some workforce SSO flows or **OIDC** for workloads and applications. Assessing federation requires inspecting both sides:

1. **Issuer:** who issues the assertion/token; is it an approved organization or trusted system?
2. **Audience:** which recipient was the token issued for? Can a token for service A be used at service B?
3. **Subject / claims:** does the token represent the exact person, workload, repository, branch, environment, or service account?
4. **Trust mapping:** how are claims mapped to cloud roles/permissions? Are there broad wildcards or namespace mismatches?
5. **Token lifecycle:** validity period, key rotation, signature verification, revocation/disabling, and incident handling.
6. **Effective permissions:** once federation succeeds, what can the target role do; can it chain or escalate privileges?

Not all OIDC systems use the same `sub` or claims format. Values must be based on the **specific issuer and integration documentation**; do not extrapolate from another example.

### 7.1. Example AWS Trust Policy for an OIDC Pipeline

Suppose the GitHub Actions pipeline for repository `example-org/payments` is permitted to assume a deployment role **only from branch `main`**. An **illustrative** trust policy could be designed as follows:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowSpecificGitHubWorkflowIdentity",
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::<ACCOUNT_ID>:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:example-org/payments:ref:refs/heads/main"
        }
      }
    }
  ]
}
```

**This is an illustrative trust policy, not a ready-to-use configuration**: it requires an OIDC provider registered in the AWS account, a real account ID, actual repository/subject values, approved permissions, and an appropriate release process. If using GitHub environments or other subjects, `sub` may change; derive it from actual configurations and tokens per the issuer's documentation.

A trust policy only answers **who can assume the role**. The API permissions that session receives still depend on **permission policies**, boundaries, organization controls, and resource policies. Therefore, the verification suite must check both the trust and the role's permissions, along with logs of assumed sessions.

### 7.2. Positive and Negative Testing

For the example above, controlled testing could require:

| Scenario | Expected outcome |
|---|---|
| Token from approved repository and branch, correct audience | Can obtain session if all other conditions are also met |
| Token from a different repository | Denied |
| Token from a different branch | Denied |
| Token not intended for audience `sts.amazonaws.com` | Denied |
| Valid token, but role lacks write permission on sensitive resource | Write action denied |

Tests should run in authorized environments and scopes; avoid granting production privileges merely to test a denial case. A positive result in one test does not prove every context is secure; record exact test inputs and scope.

## 8. Baseline Configuration for Cloud Identity

Translate security objectives into **evaluable rules**, tied to assets/identities, data sources, evidence, and actions on deviation.

| ID | Requirement | Scope | Assessment method |
|---|---|---|---|
| ID-001 | Human administrative sessions must use strong authentication per policy | Privileged workforce identities | IdP/Conditional Access policy + sign-in evidence |
| ID-002 | Production workloads must not use long-lived credentials where temporary identity mechanisms are supported | Workloads in inventory | Key/secret inventory + runtime credential path |
| ID-003 | Production deployment roles only trust approved workload sources | CI/CD federation roles | Trust claims + negative tests + event logs |
| ID-004 | Access to sensitive data must not exceed approved needs | Human and machine principals | Effective permission analysis + business owner review |
| ID-005 | Unneeded identities must be disabled/revoked within SLA | Leavers, stale service identities | HR/IdP/service catalog reconciliation + revocation evidence |
| ID-006 | Sensitive IAM changes generate audit events protected from unauthorized alteration | In-scope accounts/projects/subscriptions | Event test + log destination/integrity/retention |
| ID-007 | Emergency access is governed with accountability and post-use audit | Break-glass identities | Emergency access tests, approvals, alerts, activity reviews |

Example of a **conceptual** baseline profile (not an official AWS/Azure/Google Cloud configuration):

```yaml
baseline:
  id: CLOUD-ID-PROD
  version: "1.1.0"
  state: approved
  scope:
    environments: [production]
    providers: [aws, azure, gcp]
  owner: Cloud Security
  approvedBy: Security and Cloud Platform
  sourceRevision: "<approved-git-commit>"

rules:
  - id: ID-003
    category: federation-trust
    subject: cicd-production-roles
    expected:
      approvedIssuersOnly: true
      restrictAudience: true
      restrictSubjectToApprovedWorkloads: true
    verify:
      - trust-policy-readback
      - identity-inventory-reconciliation
      - controlled-negative-test
    severity: critical
  - id: ID-005
    category: identity-lifecycle
    subject: inactive-or-deprovisioned-identities
    expected:
      noUnapprovedActiveCredentials: true
    verify:
      - source-of-truth-reconciliation
      - credential-and-session-review
    severity: high
```

Field names like `approvedIssuersOnly`, `restrictAudience`, and `restrictSubjectToApprovedWorkloads` are **illustrative business specifications**. To automate, you must build cloud/provider-specific evaluators and precisely define what constitutes an issuer, subject, credential, exception case, and unobservable state.

## 9. Collecting IAM Evidence and Verifying Actual State

An assurance program should combine multiple sources. Console screenshots alone are insufficient because they do not show full scope, rule evaluation, or changes after capture.

| Evidence source | What it proves | Limitations |
|---|---|---|
| IdP directory and policies | Users/groups, auth factors, sign-ins, conditional access policies | Does not automatically prove actual cloud API permissions |
| Cloud IAM/RBAC API | Roles, bindings, policies, trusts, and config attributes at read time | Can miss effective permissions if only reading one layer |
| Organization/tenant guardrails | Broad restrictions across the hierarchy | Must consider scope, exceptions, and inheritance behavior |
| Resource policies | Permissions granted directly on the resource | Some decisions depend on identity policies and context |
| Access analyzer / policy simulation | Potential access paths or outcomes on specific scenarios | Does not replace real testing and semantic review |
| Audit/sign-in/API logs | Who attempted or performed actions, when, source, and observed result | Does not prove permissions that have never been used |
| Allow/deny tests | Whether an action in a specific context is allowed or blocked | Does not cover every combination of permissions and contexts |
| Tickets/approvals/reviews | Permissions have justification and an accountable owner | Approval decisions do not prove configuration was actually changed |

### 9.1. Read-Only Inspection Example on AWS

For a hypothetical role named `ci-deployer`, inputs can be collected such as:

```bash
# Inspect trust policy and role attributes.
aws iam get-role --role-name ci-deployer

# List managed policies attached directly to the role.
aws iam list-attached-role-policies --role-name ci-deployer

# List inline policies on the role; each policy's contents must be read.
aws iam list-role-policies --role-name ci-deployer
```

These are **read-only** commands requiring appropriate credentials and IAM permissions; raw outputs should not be placed verbatim in public reporting systems. `get-role` does not describe all permitted actions; managed policies require reading the exact **default policy version**, inline policies require reading their contents, and permissions boundaries as well as applicable SCPs/resource policies/session contexts must be evaluated. Results must also be linked to inventory data, baseline version, and observation timestamp.

The example above does not inherently inspect an entire AWS account, and other services such as Microsoft Entra/Azure RBAC or Google Cloud IAM require their own APIs, fields, and interpretations.

### 9.2. Auditable Result Record

```json
{
  "assetId": "aws/production/account-a/role/ci-deployer",
  "identityType": "federated-workload-role",
  "baselineId": "CLOUD-ID-PROD",
  "baselineVersion": "1.1.0",
  "ruleId": "ID-003",
  "observedAt": "2026-11-28T04:00:00Z",
  "result": "FAIL",
  "expected": "Restrict issuer, audience and subject to approved CI workloads",
  "observed": "Subject condition allows an unapproved branch",
  "source": "cloud-iam-api-and-policy-evaluator",
  "findingId": "ID-FINDING-018",
  "evidenceRef": "evidence://cloud-identity/ID-FINDING-018"
}
```

*The account names, values, and timestamps in this record are hypothetical for illustration, not results from inspecting a real system.*

Actual evidence should include **provider/account/tenant/project identifiers**, source revision, evaluator tool version, collection timestamp with timezone, raw data or hash, rule evaluation context, owner, result, and ticket links. Control read access to evidence to avoid exposing internal names, tokens, personal data, or secrets.

### 9.3. Result States

- **PASS:** the rule applies to this identity/resource, tests provide sufficient evidence, and the condition is satisfied.
- **FAIL:** observed configuration/permissions fail to meet the effective baseline.
- **UNKNOWN:** data is missing, API fails, permissions are insufficient, trust relationships are unclear, or effective permissions cannot be evaluated.
- **EXCEPTION:** a deviation has approved risk acceptance with rationale, scope, accountable owner, and expiration date; still tracked separately.

If a production account has not enabled IAM collection or its API is unreachable, **do not report PASS** simply because other accounts pass. Reports must state inventory coverage and `UNKNOWN` cases.

## 10. Detecting Privilege Drift, Identity Drift, and Anomalous Behavior

**Identity drift** is an unexpected change to identities, group memberships, credentials, trust relationships, or identity lifecycles. **Privilege drift** is when effective permissions increase or decrease relative to the approved state, which can result from changes to policies, groups, hierarchy, resource policies, or delegation relationships.

Examples:

1. An employee switches teams yet retains production admin rights via an old group.
2. A pipeline adds a wildcard trust for all branches to fix a deployment issue.
3. A service account creates a long-lived key despite the baseline requiring temporary tokens.
4. A role indirectly gains IAM management rights through a group or resource policy.
5. A vendor's IdP account is revoked, yet a cross-account role trust still allows another vendor identity to assume the role.
6. A log collector loses permissions, rendering a portion of IAM changes unobservable.

Drift does not automatically prove an attack occurred. You must evaluate whether the change was approved, which assets are affected, which sessions used the permissions, and what data could have been accessed.

### Combining Configuration and Behavior

When detecting a broadened trust policy, inspect at least:

- Before/after policies and the person/system that made the change.
- All identities that can be trusted under the new policy, including external principals.
- Assume/impersonation sessions during the exposure window, if log sources are available.
- Whether target permissions can access sensitive resources.
- Approval information, tickets, and exceptions.

The **absence of API events** does not prove no exploitation occurred, and may stem from insufficient log coverage or expired retention. Conclusions must accurately state the limits of the evidence.

## 11. Remediation Workflow and Identity Change Management

A cloud identity assurance program needs coordination across the IAM team, cloud platform, application owners, security, and HR when handling human identities.

### Controlled Finding Handling

1. **Confirm scope and severity:** identity, resources, environment, effective permissions, change source, and applicable baseline.
2. **Assess impact:** sensitive data, ability to grant further permissions, remaining credential/session lifetimes, and dependent systems.
3. **Reduce immediate risk if needed:** disable credentials, block trust, revoke role assignments, or restrict networking; weigh service disruption risk.
4. **Fix through process:** update policies/IdP memberships/IaC, approve, pre-test, and deploy in a controlled manner.
5. **Verify post-fix:** re-read effective permissions, run appropriate negative and positive tests, check new session-issuance logs, and confirm old sessions/credentials are handled per provider capabilities.
6. **Retain evidence:** link policy diff, execution timestamp, ticket, remediation owner, retest results, and root cause.

For severe incidents, follow the organization's incident response process while documenting details without leaking tokens or secrets in tickets.

### Managing Exceptions and Break-Glass

Exceptions must describe the rule, principal, scope, waived permission, rationale, risk owner, compensating controls, expiration date, and plan to return to baseline. Emergency privileges may need rapid activation, but actions must be logged and audited afterward. Having an approved exception **does not turn a violation into PASS**.

When updating policies, avoid editing the baseline merely to "legitimize" the current configuration. A new baseline version requires separate justification, risk assessment, and approvers.

## 12. Scenario: Pipeline Can Receive Unintended Production Permissions

A development team stores a payment application in repository `example-org/payments`. The release pipeline uses OIDC to assume role `ci-deployer` in production cloud. Baseline ID-003 requires only approved workflows on branch `main` to receive permissions. While troubleshooting a CI/CD issue, an administrator broadened the subject condition to accept any branch without approval.

### Assessment and Handling

| Step | Assurance team action | Output evidence |
|---|---|---|
| 1. Detect | Compare actual trust policy against baseline and approved configuration | Policy diff, account/role, timestamp, modifier |
| 2. Scope impact | Analyze branches/workflows able to obtain tokens, role permissions, and accessible resources | Trust path diagram, effective permission review |
| 3. Observe | Check audit events for session issuance and related API calls during exposure window | Event IDs, timestamps, source, log scope |
| 4. Remediate | Restore trust restricting issuer/aud/sub appropriately; fix pipeline via IaC/approval | Change request, commit, and deployment record |
| 5. Retest | Test token from approved branch passes, out-of-scope branch is denied, and sensitive actions are restricted per policy | PASS/FAIL results per scenario |
| 6. Prevent recurrence | Add CI rules and out-of-band IAM change detection | Rule version, test alert, and owner |

**Key point:** even after the trust policy is fixed, check whether previously issued temporary sessions are still valid and take mitigation steps per provider capabilities and risk level. Fixing trust does not automatically terminate every active existing session immediately.

If logs do not fully cover the exposure window, the report must state the **investigation limitations**; never conclude with certainty that "no unauthorized access occurred."

## 13. Integrating Assurance into SDLC and Cloud Operations

| Stage | Controls performed | Evidence to retain |
|---|---|---|
| System design | Identity threat modeling, trust flows, role separation, workload identity design | Identity flow diagrams, baseline, decision records |
| IaC/PR review | Detect wildcard actions/resources, broad trusts, long-lived credentials, dangerous IAM delegation permissions | Policy diffs, rule findings, approvals |
| Pre-deployment | Verify IdP–cloud integration and workload's ability to obtain exact permissions | Integration tests, negative tests, rollback plans |
| Post-deployment | Re-read actual IAM policies, trusts, group memberships, and role assignments | API snapshots, rule evaluations, and observation sources |
| Continuous operation | Reconcile HR/IdP inventory, monitor new permissions, anomalous sessions, and IAM drift | Alerts, findings, access review records |
| Periodic | Review privileged access, external identities, stale keys, and overdue exceptions | Review decisions, revocation evidence, retests |
| Post-incident | Identify access source, impact scope, revoke credentials, and fix root cause | Timelines, logs, recovery verification |

**Pre-deployment** checks help prevent dangerous configurations from entering production; **runtime and post-deployment** checks detect direct console/API changes or synchronization delays. Continuous assurance requires both.

## 14. Measuring Cloud Identity Assurance Quality

| Metric | Interpretation | Risk of misreading |
|---|---|---|
| **Identity coverage** | Inventoried identities with valid assessments / total in-scope identities | Omitting service accounts inflates PASS rates artificially |
| **Privileged access coverage** | Privileged identities with owners, appropriate MFA/guardrails, and valid reviews | Role names do not reflect all privilege escalation paths |
| **Policy compliance** | Identity–control pairs passing / evaluated pairs per convention; list FAIL, UNKNOWN, and EXCEPTION separately | Uncollected items must not be treated as PASS |
| **Long-lived credential exposure** | Number of active long-lived credentials, especially without owner/expiry/rotation | Low count alone does not imply safety |
| **Access revocation latency** | Time from departure/role-change event until permissions and credentials are no longer valid | Disabling in IdP does not guarantee cloud sessions end |
| **Excessive permissions** | Findings of excess privileges, escalation paths, or public trusts | Depends on analyzer scope and capability |
| **Finding remediation time** | Time from detection to re-verified compliant state | Should be segmented by severity and criticality |
| **Exception aging** | Expired exceptions or those lacking re-evaluation | Prolonged exceptions mask ongoing risks |

A useful dashboard must display **coverage level**, **expired evidence**, **open findings**, **accepted risks**, and **unavailable data sources**, rather than just a single aggregate compliance percentage.

## 15. Common Misconceptions and Pitfalls

1. **Looking only at user MFA:** overlooks workloads, service principals, role federation, and access keys.
2. **Judging permissions by role name:** seemingly minor roles can still alter policies, pass roles, or impersonate stronger principals.
3. **Believing SSO solves everything:** the IdP authenticates users, while cloud and resource permissions require separate assessment.
4. **Scanning only identity policies:** misses resource-based policies, deny/organization guardrails, and inherited permissions.
5. **Using long-lived secrets in CI:** increases leak risk and rotation burden when workload federation can be used.
6. **Believing short-lived credentials are immune to theft:** tokens can still be abused during their validity window.
7. **Forgetting external identities:** vendors, SaaS integrations, guests, and unowned cross-account trusts.
8. **Using last-used access as the sole conclusion:** data may be incomplete or have observation limits; unused permissions can still be dangerous.
9. **Equating "no logs" with "no violations":** missing log coverage does not prove activity did not occur.
10. **Closing findings when policies are edited without retesting:** misses still-valid sessions or configurations that failed to apply.

## 16. Questions and Practical Exercises

1. An employee moves from the production team to the support team, yet the old IdP group remains. Describe the control chain from HR/IdP to cloud roles that must be reconciled and the evidence needed to close the finding.
2. An AWS role has a permission policy allowing only bucket reads, yet another bucket's resource policy allows that role to write data. Why can reviewing only identity policies be wrong, and what else must be assessed?
3. A GitHub Actions role checks only the OIDC issuer without checking repository/branch. Identify the risks, trust conditions to tighten, negative test scenarios, and where to store evidence.
4. A service account has no long-lived keys, yet multiple workloads can impersonate it. What additional evidence is needed before declaring the workload identity secure?
5. A cloud account does not return role bindings because the collector lacks API permissions. State the assurance status and how to calculate coverage properly.
6. A break-glass identity must exist when the IdP is unavailable. Propose protections for credentials, activation, alerting, and post-use audit while preserving operational readiness.

**Self-assessment criteria:** For each answer, clearly state *security objective → identity and scope → trust path / effective permissions → verification method → evidence → conclusion → remediation/retest*.

## 17. References for Further Study

- **NIST SP 800-53**, control families **AC (Access Control), IA (Identification and Authentication), AU (Audit and Accountability), CM (Configuration Management)**: defining requirements and how to prove controls.
- **NIST SP 800-63** (Digital Identity Guidelines): reference for identity assurance levels, authentication methods, and federation for digital users; select parts suited to each identity type.
- **NIST SP 800-207** (Zero Trust Architecture): access decisions based on identity, context, and continuous verification principles.
- **Cloud Security Alliance Cloud Controls Matrix (CCM)**: reference for cloud identity, access management, and governance controls.
- **AWS IAM and IAM Identity Center documentation**: policy evaluation, cross-account trust, temporary credentials, permissions boundaries, AWS Organizations controls, and auditing via CloudTrail.
- **Microsoft Entra and Azure RBAC documentation**: SSO/Conditional Access, managed identities, PIM, Azure role assignments, access reviews, and audit/sign-in logs.
- **Google Cloud IAM documentation**: IAM allow/deny policies, service accounts, Workload Identity Federation, impersonation, organization hierarchy, and Cloud Audit Logs.

Provider documentation must be cross-checked against **the exact service, deployment scope, and current version**. A valid baseline for an AWS role cannot be copied verbatim as an equivalent check for Azure or Google Cloud.

Cloud identity assurance is effective when every critical permission and trust relationship has **an owner, grant justification, applicable baseline, actual state, traceable evidence, and deviation-handling process**. Through this, an organization can prove that the right people and workloads perform appropriate actions in the cloud, within approved scopes and timeframes.
