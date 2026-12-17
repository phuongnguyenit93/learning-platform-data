# Coordinating SSO, Identity Policies, and Organization Management When Supported

A development team using Bitbucket for source code management often simultaneously uses Jira, Confluence, CI/CD services, and numerous contractor accounts. If users must sign in separately to each tool, IT struggles to enforce uniform authentication policies and revoke access promptly when users change teams or leave the company. **Single Sign-On (SSO)**, **organization-level identity management**, **user provisioning**, and **repository access permissions** solve different parts of this problem, and they are **not a single unified feature**.

On **Bitbucket Cloud**, browser sign-in can be orchestrated via **Atlassian organization + Atlassian Guard Standard + identity provider (IdP)**. However, **Git over SSH**, **Git over HTTPS**, **REST APIs**, **Pipelines tokens**, **workspace/repository permissions**, and **deployment secrets** are separate layers that must be managed independently. A successful SSO sign-in **does not automatically grant repository read access**, and removing an account from a repository group **does not automatically mean every out-of-band token or SSH key has been inventoried**.

This lesson belongs to the **Security** chapter of the **COLLABORATION_BITBUCKET** module. It connects identity governance with Bitbucket workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Pipelines, webhooks, runners, and team release security.

> **Core rule (verified 12/2026):** Design around four independent layers: **(1) Who is the user?** — Atlassian account/IdP; **(2) How does that user authenticate?** — SAML SSO/MFA/organization policy; **(3) Which resources can they access?** — app/workspace/project/repository roles; **(4) Which credentials do automation or the Git CLI use?** — SSH keys, API/access tokens, OAuth, CI identities. Do not treat enabling SSO as a substitute for the other three layers. **Only apply features actually available under your workspace's plan and administration model.**

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish between **Atlassian organization**, **Bitbucket workspace**, **repository**, **managed account**, **IdP**, and **authentication policy**.
2. Explain that SAML SSO handles **sign-in**, SCIM handles **account lifecycle**, and Bitbucket permissions govern **authorization**.
3. Identify prerequisites for **Atlassian Guard Standard** versus controls specific to **Bitbucket Cloud Premium**.
4. Outline the sequence: **verify domain → claim managed accounts → IdP directory → SAML → pilot policy → enforce SSO**.
5. Understand the difference between workspaces created inside **Atlassian Administration** and legacy workspaces **linked** to an organization.
6. State the current limitation: **SCIM account provisioning is supported, but it does not automatically sync SCIM groups into Bitbucket repository/workspace groups**.
7. Build test plans covering **MFA, SSO sign-in, external-domain accounts, break-glass accounts, and offboarding**.
8. Distinguish **browser SSO** from Git SSH, HTTPS API tokens, and CI/service credentials.
9. Apply **least privilege**, audit repository groups/permissions, and revoke secrets/keys/tokens during staff changes.
10. Contrast **Cloud** with **Bitbucket Data Center** without blindly copying SAML or user directory configurations across platforms.

## 2. Four-Layer Model: Identity, Authentication, Authorization, Machine Access

~~~mermaid
flowchart TD
    H["HR/IT: personnel and employment status"] --> IDP["Identity provider: Microsoft Entra ID / Okta / approved IdP"]
    IDP -->|"SAML SSO and MFA"| A["Atlassian account / managed account"]
    IDP -->|"SCIM account provisioning (when configured)"| A
    A --> ORG["Atlassian organization: authentication policies"]
    ORG --> BB["Bitbucket Cloud workspace"]
    BB --> REPO["Project/repository permissions"]
    REPO --> PR["Push, PR, review, merge, Pipelines"]
    CI["CI, Git CLI, integrations"] -->|"SSH / token / OAuth: managed separately"| BB
    ORG -. "does not auto-grant repo access" .-> REPO
~~~

**Reading the diagram accurately:** The IdP verifies user identity; the organization applies authentication policies to **managed accounts**; Bitbucket enforces **app access/workspace/repository permissions**. CI accounts and Git credentials must be evaluated independently. The dashed arrow emphasizes that SSO/SCIM **does not automatically make a user a repository admin**.

| Operational Question | Primary Responsible Layer | Example |
| --- | --- | --- |
| Who is a managed employee? | Domain verification, account claim, IdP/HR | `dev@company.example` is a managed account |
| How do they authenticate? | SAML SSO, MFA, authentication policy | All employees sign in via IdP |
| Can the user access Bitbucket? | App/workspace access and admins | Granted access to use the workspace |
| Can they push to a repository? | Repository roles/branch restrictions | Write on `checkout-api`, blocked from direct push to `main` |
| Can they merge a PR? | Repository roles, merge checks, branch permissions | Has permission and checks pass |
| Can a bot call the REST API? | OAuth/scoped API/access token, token owner | Bot holds only `pullrequest:read` or appropriate scope |
| Can a runner deploy to Production? | Deployment permissions, environment secrets, runner/host security | CI runner does not automatically carry prod credentials |

**Authentication** answers "who is requesting?"; **authorization** answers "what are they allowed to do?" **SCIM provisioning** creates/updates/deactivates accounts; it is **not a sign-in protocol** like SAML.

## 3. Organizational Components in Bitbucket Cloud

### 3.1. Atlassian Organization

An **Atlassian organization** is the enterprise-level administrative space at `https://admin.atlassian.com`. Here admins manage verified domains, organization-managed accounts, IdP directories, authentication policies, and supported app/product access.

An **Organization admin** does not implicitly hold full Git permissions inside every private repository. Application-level permission models must still be checked, especially in legacy workspaces with separate groups and admins.

### 3.2. Bitbucket Workspace

A **Workspace** organizes Bitbucket Cloud repositories, projects, and collaboration permissions. A workspace has its own **ID/slug** and may be administered under different models:

- Newer workspaces created from **Atlassian Administration** integrate with the unified app/user administration model.
- Legacy workspaces may still manage users/groups inside the Bitbucket UI, or be eligible to **link** to an organization and transition gradually toward centralized administration.

**Do not assume user-management menus or APIs are identical across all workspaces.** Verify where the specific workspace is administered before writing a runbook.

### 3.3. Repository/Project Permissions

Repository/project permissions determine who holds **Read**, **Write**, or **Admin** under the current Bitbucket model. Branch restrictions, PR approvals, merge checks, and deployment permissions provide finer-grained controls.

Example for an SSO user `dev@company.example`:

~~~text
Atlassian account: ACTIVE / managed
SAML SSO: SUCCESS
Bitbucket workspace access: GRANTED
Repository checkout-api: READ
Repository payment-core: NO ACCESS
Branch main: protected, direct push blocked
Pull request review: permissions per repo/group
~~~

Do not infer Write/Admin access solely from `SAML SSO: SUCCESS`.

### 3.4. Identity Provider (IdP)

An IdP may be **Microsoft Entra ID**, **Okta**, AD FS, or another supported SAML provider. The IdP typically manages passwords, MFA, Conditional Access, and employee directory data. Atlassian acts as the **service provider** in the SAML flow.

The **IdP administrator** and the **Atlassian organization administrator** may be two different teams. Both must coordinate to avoid certificate, metadata, or email/NameID mismatches or company-wide sign-in lockouts.

## 4. Which Features Require Guard, Bitbucket Premium, or Other Conditions?

Do not use the word "Premium" loosely: **Atlassian Guard Standard/Premium** and **Bitbucket Cloud Premium** are **different services/plans**.

| Capability | Where Configured | Requirement per Atlassian Docs | Purpose |
| --- | --- | --- | --- |
| Domain verification/claim managed accounts | Atlassian Administration | Organization/admin and domain ownership | Identify organizational accounts |
| SAML SSO for managed users | Atlassian Administration + IdP | **Atlassian Guard Standard** or equivalent entitlement | Centralized authentication |
| Multi-group authentication policies | Atlassian Administration | **Guard Standard** for multiple policies/SSO | Risk-tiered rollout |
| SCIM 2.0 account provisioning | Atlassian Administration + IdP | **Guard Standard** | Create/update/deactivate accounts |
| Enforce 2SV for non-SSO managed accounts | Authentication policy | Certain basic 2SV controls available across multiple plans | Strengthen sign-in security |
| SSO MFA when SAML enforced | IdP | IdP MFA/Conditional Access | Enforce enterprise auth policy |
| Require 2SV for private workspace content | Bitbucket workspace Access controls | **Bitbucket Cloud Premium** | Control private content access |
| IP allowlisting for private content | Bitbucket workspace Access controls | **Bitbucket Cloud Premium** | Restrict source access networks |
| Bitbucket repository roles/branch restrictions | Bitbucket | Admin rights and plan-specific features | Git authorization |
| Organization-level audit logs | Atlassian Administration | Depends on Guard/plan and event scope | Monitor administrative changes |

**Specifically:** SAML SSO via Guard is not proof that the workspace has purchased **Bitbucket Premium**, nor does Bitbucket Premium **automatically enable SAML SSO** without Guard/organization/IdP configuration.

**The qualifier "when supported" in the title matters:** feature availability can depend on plan, where the workspace is administered, Atlassian account type, user type, IdP, Cloud rollout status, or Bitbucket Data Center version. Establish your organization's **actual capability matrix** before enforcing policies broadly.

## 5. Verifying Domains and Claiming Managed Accounts

### 5.1. Why Verify a Domain?

An organization can only **manage the identities of users carrying domains for which the organization proves ownership**. For example, an organization managing `company.example` must verify ownership of that domain before **claiming** eligible Atlassian accounts.

General workflow:

~~~text
1. Inventory domains used across the company and subsidiaries.
2. Select the exact target Atlassian organization.
3. Verify domain ownership using an Atlassian-provided method.
4. Review existing accounts on that domain and their product access.
5. Choose the claiming approach aligned with policy.
6. Notify users that their accounts will become organization-managed.
7. Monitor managed account status and authentication policies.
~~~

Atlassian supports methods such as **DNS-based verification** per Admin docs; admins must coordinate with DNS owners to avoid misconfigured records. **Do not modify production DNS based solely on an example in this lesson.**

### 5.2. Verifying Is Not Claiming

| Action | Meaning | Common Fallacy |
| --- | --- | --- |
| Verify domain | Prove the organization owns the domain | "All accounts are now managed" |
| Claim accounts | Convert eligible Atlassian accounts into managed accounts | "All accounts now have Bitbucket access" |
| Assign authentication policy | Define how managed users authenticate | "Users now have repo permissions" |
| Grant app/workspace access | Allow access to the Bitbucket workspace | "Users can merge any PR" |
| Grant repository role | Assign specific repo permissions | "MFA/SSO is already enabled" |

Not every account using a domain email can always be claimed; some **accounts may already belong to another organization** or require partial claiming rules per policy.

### 5.3. Pre-Claim Review

Before claiming accounts in bulk:

- Check for duplicate names/emails, former employee accounts, and service accounts.
- Identify any other Atlassian organizations already managing the domain or accounts.
- Determine which teams use Jira/Confluence/Bitbucket outside this organization.
- List admins who must retain access during migration.
- Confirm user notification impacts, email policies, and Guard licensing/billing implications.
- Use a **test cohort** first rather than applying across all accounts immediately.

**Never claim a domain or transfer account ownership just to add a quick SSO test.** This is an enterprise identity boundary change requiring clear ownership and change approval.

## 6. Linking a Bitbucket Workspace to an Atlassian Organization

### 6.1. Workspaces Created from Atlassian Administration

Under the newer administration model, an organization admin can create a Bitbucket workspace at:

~~~text
admin.atlassian.com
  → select the right organization
  → Atlassian apps / Apps
  → Add app
  → Bitbucket
  → workspace name and confirm
~~~

App access and user management can then be centralized in Atlassian Administration depending on the workspace model. Users who need repo access must still be granted actual repository permissions.

### 6.2. Legacy Workspaces and the Link Bitbucket Function

Atlassian documentation describes linking an eligible legacy workspace:

~~~text
Atlassian Administration
  → select organization
  → Apps / Atlassian apps
  → More actions
  → Link Bitbucket
  → select eligible workspace and confirm
~~~

**You must hold required admin privileges in both the organization and the workspace**, and the workspace must be **eligible** for linking. Not all workspaces will always appear in the linkable list.

### 6.3. Three Things That Do Not Happen Automatically After Linking

According to official documentation:

1. **Existing Bitbucket users/groups/repository permissions/admin roles do not automatically change** just because the workspace was linked.
2. **Existing integration credentials, service accounts, Pipelines, and API tokens are not automatically modified.**
3. **Billing is not automatically consolidated or plans switched** solely by linking.

For legacy workspaces, there may be a transition period where users/groups continue to be managed inside Bitbucket even after linking to the organization for audit/Guard. Centralized administration behavior differs between legacy workspaces and workspaces created inside Atlassian Administration.

### 6.4. Linking Is Not Easily Rolled Back

Current Atlassian KB guidance states that **once a workspace is linked, it cannot simply be unlinked or moved to another organization**. Therefore:

- Confirm the exact target organization and legal/billing owner.
- Verify workspace ID, current admins, Jira integrations, and user scope.
- Obtain change approval before performing the link action.
- Prepare a user/group migration plan for centralized governance changes.
- Never click Link Bitbucket on a production workspace as a trial run.

**Organization linking is an architectural/governance decision**, not a temporary SSO toggle that can be undone with one click.

## 7. What Is SSO and Where Does It Apply?

**SAML 2.0 SSO** allows a user to access Bitbucket Cloud and other Atlassian apps using the organization's authentication mechanism. The IdP issues a signed assertion, and Atlassian verifies the assertion/identity before issuing a web session per policy.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Bitbucket Cloud
    participant A as Atlassian identity/SSO
    participant I as Corporate IdP
    U->>B: Open bitbucket.org / private repo
    B->>A: Require authentication
    A->>I: SAML redirect when policy requires
    I->>U: Password/passkey + MFA/Conditional Access
    U->>I: Complete authentication
    I-->>A: Valid SAML assertion
    A-->>B: Atlassian sign-in session
    B->>B: Check app/workspace/repo permissions
    B-->>U: Display only authorized content
~~~

### 7.1. SAML Does Not Automatically Add Users to Repositories

**SSO verifies identity**, but after sign-in Bitbucket still checks permissions:

~~~text
SSO=SUCCESS and repository READ       → view/clone per policy
SSO=SUCCESS and repository NO ACCESS  → still cannot view private repo
SSO=SUCCESS and repository WRITE      → push subject to branch restrictions
SSO=SUCCESS and repo ADMIN            → administer repo within actual permissions
~~~

If a user is not a workspace member or lacks proper app access, completing SAML login **does not prove** they have Bitbucket repository access.

### 7.2. Managed Accounts and Domains

SAML SSO for managed users applies to accounts belonging to **verified domains** linked to the corresponding IdP directory/policy. A contractor using `consultant@vendor.example` who has not been claimed by the organization **is not automatically governed by the same managed-user authentication policy** as `company.example`.

For **external user security**, Atlassian maintains separate policies covering supported applications; **do not assume external-user SSO policies apply completely to Bitbucket**. Check the current supported-apps table and rely on Bitbucket workspace/repository access controls for external-domain collaborators.

### 7.3. Web Sign-In Differs from Git/REST API

An SSO browser cookie is **not** a Git CLI password, SSH key, or REST token. A user who completes MFA on the IdP can still hit `fatal: Authentication failed` on HTTPS `git push` if their Git credential is invalid.

Git and automation credentials are addressed separately in sections 15–16.

## 8. Preparing Organization-Wide SAML SSO

### 8.1. Mandatory Prerequisites

According to Atlassian Guard documentation:

1. An **Atlassian organization admin**.
2. **Atlassian Guard Standard** entitlement (or equivalent granted by Atlassian).
3. Internal user domains properly **verified/claimed**.
4. An **identity provider directory** created and linked to verified domains.
5. A SAML 2.0 IdP configured with accurate **entity ID, assertion consumer URL, certificate, and NameID/email mapping**.
6. HTTPS/TLS transport; IdP system clock synchronized via **NTP**.
7. A **pilot group** and emergency admin access path before full enforcement.

**Never copy SAML Entity IDs, Sign-in URLs, X.509 certificates, or NameID values from Internet examples.** Values must come from your **actual Atlassian organization and IdP configuration**.

### 8.2. Safe Rollout Sequence

~~~mermaid
flowchart TD
    A["Assign owner, change approval, and account inventory"] --> B["Verify domain + claim managed accounts"]
    B --> C["Create IdP directory, link verified domains"]
    C --> D["Configure SAML metadata/certificates on both sides"]
    D --> E["Create pilot authentication policy"]
    E --> F["Add 1-5 test users and test multiple scenarios"]
    F --> G{"Login/MFA/recovery/pass?"}
    G -->|"No"| H["Fix configuration, do not expand policy"]
    H --> F
    G -->|"Yes"| I["Enforce SSO for pilot cohort"]
    I --> J["Monitor failures, verify Bitbucket/Jira access"]
    J --> K["Roll out gradually, keep break-glass and rollback plan"]
~~~

Do not switch all users to the SSO policy just because one admin signed in successfully. Testing should cover **new/unprovisioned users, IdP outage, expired sessions, email changes, contractors, and Git/API automations**.

## 9. Configuring SAML SSO and Authentication Policies

### 9.1. Configuration Location in Atlassian Administration

UI navigation path per documentation:

~~~text
https://admin.atlassian.com
  → select organization
  → Security
  → User security
  → Authentication policies
  → select policy / Add policy
  → Edit
  → Use SAML single sign-on
  → configure IdP if redirected to IdP screen
  → Enforce single sign-on
~~~

In organizations with multiple directories/policies, options may appear under **Identity providers → Directory → Authentication policies**. Follow the live menu names in your tenant rather than treating old documentation screenshots as exact.

### 9.2. Policy Planning Template (Not an Importable YAML API)

~~~yaml
# NOT a configuration file that can be imported into Atlassian.
# This is an architectural policy blueprint for review.
organization: commerce-example
verified_domain: company.example
identity_provider: "Corporate SAML IdP"
pilot_policy:
  members: ["sso-pilot-01", "sso-pilot-02"]
  enforce_saml_sso: true
  mfa_owner: "Identity Provider"
  monitor_login_failures: true
standard_employee_policy:
  members: "managed employees after approved rollout"
  enforce_saml_sso: true
break_glass_policy:
  members: "strictly controlled emergency administrators"
  enforce_saml_sso: false
  require_strong_independent_mfa: true
~~~

**Do not paste this structure into `bitbucket-pipelines.yml`**: it is strictly **architectural documentation**. Atlassian authentication policies are configured in Administration or supported APIs, not repository YAML variables.

### 9.3. Enforce Must Be Enabled After Configuring the IdP

Saving SAML/IdP metadata **does not automatically force managed users onto SSO**. According to Atlassian, you must **enforce single sign-on in the authentication policy** containing the intended members. Skipping this step allows users to keep using other sign-in methods per current settings.

### 9.4. MFA When SAML SSO Is Enforced

When an organization **enforces SAML SSO**, MFA/two-step verification for authentication must be managed **at the IdP**. Do not assume Atlassian's authentication policy 2SV toggle still governs MFA for SAML logins.

Enterprise example:

~~~text
IdP:
  require phishing-resistant MFA where possible
  device compliance/network conditions based on risk
  configure backup/recovery and group policy

Atlassian organization:
  managed user belongs to SAML-enforced authentication policy

Bitbucket:
  app/workspace/repository permissions and branch restrictions
~~~

### 9.5. Avoiding Lockouts

Atlassian recommends testing SSO before broad enforcement and maintaining an admin recovery path. Enforcing SSO on users **not yet provisioned in the IdP** can **lock them out of signing in**. For organization-admin accounts, a separate policy for emergency accounts may be maintained per policy and risk assessment.

**Never treat a break-glass account as a shared password known to everyone.** It requires minimal scope, independent MFA, a designated owner, vault-managed credentials, usage auditing, and periodic drills.

## 10. Authentication Policies: Managing by Cohort

An Atlassian organization has a **default authentication policy** for managed accounts. Newly claimed or provisioned users are typically placed in the default policy. With **Guard Standard**, multiple policies can be created to test tiered security controls before rollout.

### 10.1. Common Settings

| Setting | Purpose | Note When Using SSO |
| --- | --- | --- |
| SAML SSO enforcement | Require login via IdP | Requires Guard Standard and proper membership |
| Two-step verification | Require an extra authentication factor | When SAML is enforced, configure MFA at the IdP |
| Password requirements | Atlassian password strength/age | May no longer be the control point under SAML |
| Session expiration / idle duration | Limit sign-in session lifetime | Depends on entitlement and session type |
| Third-party login controls | Restrict methods outside the IdP | Verify exact tenant behavior |
| User API token settings | Allow/block tokens for managed users | **Important exception for Bitbucket tokens**, see section 15 |
| Passkey settings | Allow/govern passkeys for managed users | Check current support status |

### 10.2. Cohort-Based Rollout Plan

| Cohort | Example | Approach |
| --- | --- | --- |
| **Pilot IT** | 2–5 IT staff | Enforce SAML and test recovery |
| **Developers** | Checkout team | SSO + MFA at IdP, test Git/CI |
| **Admins** | Org/workspace admins | SSO per policy plus valid break-glass path |
| **External collaborators** | Contractors/vendor emails | Determine applicable app policy, manage repo access separately |
| **Service/automation** | CI/CD bots | Do not mechanically apply interactive user MFA models |

### 10.3. Do Not Misconfigure the Default Policy Accidentally

If the **default policy** has SSO enforced, newly claimed or provisioned accounts may inherit it automatically. If a user does not yet exist in the IdP or has an email mapping mismatch, they risk **being unable to sign in**.

Therefore:

1. Check default policy membership.
2. Identify which account types are added automatically.
3. Build a pilot policy first.
4. Test Identity Directory/SCIM sync and recovery.
5. Monitor login failures, support tickets, and break-glass attempts.

## 11. How Does SCIM Provisioning Differ from SSO?

**SCIM 2.0** is a provisioning protocol from the IdP to the Atlassian organization that synchronizes account creation, updates, and deactivation.

| Scenario | SAML SSO | SCIM |
| --- | --- | --- |
| User enters password/passkey at IdP | **Yes**, authentication | No |
| IdP sends assertion so Atlassian issues a session | **Yes** | No |
| Create/sync Atlassian account | Possible via JIT if supported | **Yes**, via provisioning |
| Sync user attributes | Not its primary function | **Yes** |
| Deactivate managed account upon departure | Not a provisioning workflow by itself | **Yes**, if configured |
| Grant Write on `payment-core` | **No** | **Not automatically** |
| Auto-update Bitbucket repo groups | **No** | **Bitbucket group sync not currently supported per docs** |

### 11.1. Lifecycle Flow

~~~mermaid
flowchart TD
    A["HR: employee joins"] --> B["IdP creates user, attributes, and groups"]
    B --> C["SCIM syncs Atlassian managed account"]
    C --> D["Authentication policy: SSO/MFA"]
    D --> E["Separate org/app/workspace access"]
    E --> F["Separate Bitbucket repository/group/branch roles"]
    F --> G["User login + Git/PR/CI"]
    H["HR: move/leave"] --> I["IdP updates/deactivates"]
    I --> J["SCIM updates managed account"]
    J --> K["Audit Bitbucket groups, SSH keys, API tokens, bots"]
    K --> L["Offboarding audit completed"]
~~~

### 11.2. Key Limitation of Group Sync

Atlassian documents that:

- SCIM provisioning **can create/update/deactivate Atlassian accounts**, including accounts using Bitbucket Cloud.
- **Syncing groups from the IdP into Bitbucket groups** does not currently have automated support equivalent to certain Jira/Confluence use cases.
- **Bitbucket workspace groups/repository permissions** must be managed via UI/API or separate processes depending on the workspace model.

Thus, an IdP group such as `bitbucket-developers` **does not mean** Atlassian SCIM will map it to repository Write across projects. Teams need a **mapping table and access grant/revocation workflow** with a clear owner, followed by verification on the target repo.

### 11.3. JIT (Just-In-Time) vs. SCIM

SAML **Just-In-Time provisioning** can create/update an account when the user signs in for the first time if configured. SCIM prepares the account ahead of time and updates it when changes occur in the IdP.

**Do not enable JIT and SCIM in parallel without understanding precedence and attribute mapping**; doing so can create duplicate accounts or inconsistent attributes. Check your specific IdP documentation, domain claims, and test the full user lifecycle before broad rollout.

## 12. Managing App Access, Groups, and Repository Permissions

### 12.1. Account Existence Does Not Imply App Access

The workflow generally requires **at least two decisions**:

1. Should the user have permission to **use the Bitbucket workspace/app**?
2. What permissions should the user have on a **specific project/repository**?

In workspaces centrally administered from Atlassian Administration, app/user access is managed via the supported Administration menus. In legacy workspaces, group membership may still be managed via **Bitbucket Workspace settings → User groups** and the repository UI.

### 12.2. Sample Least-Privilege Matrix

| Role | Checkout Repo | Payment-Core Repo | Workspace Admin | Production Deploy |
| --- | --- | --- | --- | --- |
| Developer Checkout | Write, PR review | No Access | No | No |
| Reviewer Platform | Read/Review | Read/Review | No | No |
| Release Engineer | Read/Write as needed | Read as needed | Not by default | Only per deployment policy |
| Security Auditor | Read and audit (if needed) | Read and audit (if needed) | Not by default | No |
| Workspace Admin | Administer workspace per duties | Do not infer all actions automatically | Yes | Not by default |
| CI Bot | Minimal token scopes | No if unneeded | No | Only approved deploy token/env |

This is an **organizational reference policy table**, not built-in Bitbucket roles. For workspace **Admins**, actual rights and behavior depend on the platform/organization model; never grant Admin just to fix a PR missing Read access.

### 12.3. Branch Restrictions and Reviews Remain Necessary

Even when a developer signs in with SSO + MFA and holds Write:

- The `main` branch should still enforce **branch restrictions** blocking direct pushes per policy.
- PRs need code review, approvals, tests, and appropriate merge checks.
- Code authors should not be able to alter rules to self-merge.
- Production deployments require separate owners/approvals—SSO sign-in does not confer deployment rights.

**SSO verifies the user, not the quality of a commit.** These are two distinct security goals.

## 13. Collaborating with External Domains and Partners

A workspace may invite contractors using non-internal domain emails. Those accounts are **not necessarily owned or managed by your organization**.

### 13.1. What to Verify

1. Which workspace and repositories was the user invited to?
2. Is the account claimed by another organization?
3. Does Guard **external user policy** apply to this product/scope?
4. Does the workspace use Premium 2SV/IP allowlisting?
5. Are there policies restricting branches, forks, pull request access, artifacts, and pipeline secrets?
6. When the contract ends, is there a **revocation and audit workflow**?

**Do not claim external-user SSO policies automatically protect all of Bitbucket Cloud**: external user security docs list supported apps and specific scope limits that must be checked before rollout. For Bitbucket, a more reliable approach is **managing workspace/repository roles, Premium access controls, and token access** based on actual capabilities.

### 13.2. Principles for Partners

~~~text
External contributor:
  repo access      : only repositories needed for collaboration
  permission       : Read or Write when approved
  branch policy    : PR + review, no direct push to main
  CI secrets       : never expose production secrets to untrusted PR jobs
  token / SSH      : individual, audited, and revoked at contract end
  expiration       : review permissions against contract end date
~~~

If you need to share code without exposing an entire repository, consider project/repo structure and authorized packages rather than hoping SSO hides individual files.

## 14. Bitbucket Premium Access Controls: 2SV and IP Allowlisting

According to Bitbucket Cloud documentation, **Premium Access controls** add an extra layer for workspaces and private content:

| Control | Goal | Key Reminder |
| --- | --- | --- |
| **Require two-step verification** | Require users to have 2SV enabled to access private content | Does not replace SAML policy or IdP MFA |
| **IP allowlisting** | Allow access to private content only from approved IPs/CIDRs | Git clone/push/pull are also affected |
| **Repository permissions** | Control which repos users can read/write | Passing 2SV + IP **does not grant Read/Write** |
| **Branch restrictions** | Protect refs and merge workflows | Does not replace network/IP policy |

**Important scope limitation:** Access controls apply to **private repositories/snippets and Git/source data**. Per Atlassian, certain **metadata such as PR titles, comments, and repository names are not necessarily subject to the same restriction**; do not rely on an IP allowlist to claim all Bitbucket information is hidden.

### 14.1. Enabling 2SV/IP at the Workspace Level

General UI path:

~~~text
Bitbucket Cloud
  → select workspace
  → Workspace settings
  → Access controls
  → Require two-step verification / IP allowlisting
~~~

**Only authorized workspace admins** should configure this. Before enabling an IP allowlist:

- Check egress IPs of developer VPNs, CI runners, office proxies, and deployment systems.
- Verify IPv4/IPv6/CIDRs, NAT changes, and remote employees.
- Test clone/push/REST API from approved locations.
- Maintain a support/recovery plan in case multiple developers get locked out.

### 14.2. Do Not Confuse Bitbucket 2SV with SSO MFA

| Question | Answer |
| --- | --- |
| If the IdP requires MFA, is the Bitbucket Premium 2SV setting automatically enabled? | **Not necessarily**; they are two separate layers/configs |
| Does Premium 2SV automatically configure IdP/SAML integration? | **No** |
| With SSO enabled, are Git SSH keys automatically revoked when the IdP account changes? | Do not assume; inspect account/SSH/key lifecycles |
| Can an IP allowlist block self-hosted CI in another IP range? | **Yes**, for private content/Git operations |
| Are public repos protected by IP allowlists like private repos? | **Not under this model** |

## 15. Git Over SSH/HTTPS, API Tokens, and SSO

### 15.1. Browser SSO Is Not Git Authentication

In a browser:

~~~text
Bitbucket Cloud → Atlassian login → corporate IdP → MFA → browser session
~~~

In the Git terminal, separate paths apply:

~~~text
git@bitbucket.org:commerce/checkout-api.git
  → SSH private key matching a registered public key

https://bitbucket.org/commerce/checkout-api.git
  → Git HTTPS credentials, currently using API tokens via supported methods

REST API:
  → OAuth 2.0 / scoped API token / repository/project/workspace access token
     depending on endpoint and permission scope
~~~

Never use an **IdP/SAML password** as a Git HTTPS password. Nor does an SSO browser session allow a `curl` script to access APIs automatically.

### 15.2. Current Bitbucket API Token Policy

According to Bitbucket documentation:

- **API tokens** permanently replace **app passwords** and support scopes.
- Starting **September 9, 2025**, new app passwords could no longer be created; existing app passwords were **disabled on June 9, 2026**.
- Tokens can be restricted by purpose/scopes/workspace depending on type.
- API tokens **cannot be used to sign in to the Bitbucket UI**, nor do they prompt for MFA on every API call.
- API tokens belong to users and must be managed, time-bounded, and revoked individually.

**Critical warning from Bitbucket Cloud API tokens documentation:** Organization settings governing the creation/use of user API tokens in Atlassian Administration **do not fully apply to Bitbucket-specific API tokens**. Therefore, never claim "API tokens are blocked in the Guard policy, so Bitbucket Git/API cannot use tokens." Always **verify the actual token type, scopes, and Bitbucket's own restriction/revocation mechanisms**.

### 15.3. Credential Comparison

| Credential | Used For | Depends on Browser SSO? | Needs Separate Governance? |
| --- | --- | --- | --- |
| SAML session | Atlassian/Bitbucket web sign-in | **Yes**, per policy | Session, IdP, MFA |
| User SSH key | Git SSH clone/fetch/push | **Not a SAML assertion** | Key ownership, passphrase, revocation |
| Atlassian/Bitbucket user API token | Scoped HTTPS Git/API | **Does not re-prompt SSO per API call** | Scopes, expiry, revocation |
| Repository access token | Supported repo-scoped API/Git | Machine credential | Separate permissions/rotation |
| Project/workspace token | Scope- and endpoint-bound API/Git | Machine credential | Scoped access, dedicated owner |
| OAuth 2.0 integration | Authorized app per grants/scopes | Per OAuth flow | Grants, client secrets, refresh tokens |
| Pipelines native token | In-step automation per runtime permissions | Not an employee session | Scope, secrets, logs |
| Runner registration token | Agent connection to scheduler | Not SSO | Protect command/host config |

### 15.4. Never Store Tokens in Git Remote URLs

Examples of remote configurations without embedded passwords:

~~~bash
# Inspect current URL; share output only after verifying tokens are redacted.
git remote -v

# Standard SSH URL format:
git remote set-url origin git@bitbucket.org:commerce/checkout-api.git

# Or HTTPS URL WITHOUT embedded token:
git remote set-url origin https://bitbucket.org/commerce/checkout-api.git
~~~

`git remote set-url` **modifies local Git configuration**. Run it only on authorized personal repositories after choosing a valid credential manager or SSH setup. Never paste `https://user:token@bitbucket.org/...` into scripts, as tokens can leak in logs, history, or error output.

### 15.5. Offboarding Exceptions

Revoking a user's access may affect tokens tied to that account, but you must **never assume** all independent access tokens, SSH keys, service accounts, OAuth apps, deployment keys, and runner credentials disappear automatically. Always **inventory by type and scope** and revoke or rotate affected credentials.

## 16. Service Accounts, Pipelines, Webhooks, Runners, and Git Automation

### 16.1. Users vs. Automation

An employee who signs in with SSO can go on leave or resign. If a production deployment relies on **that person's personal API token**, pipelines can break when the account is disabled or the secret expires; worse, the token may carry overly broad privileges without a clear owner.

Better design:

1. Bind automation to a platform-supported **service/integration identity or scoped access token**.
2. Assign an **owner/team** and document purpose, scopes, expiry, and rotation.
3. Separate CI **read** credentials from release **write/deploy** credentials.
4. Use a secrets manager or deployment variables; never hardcode in YAML.
5. For cloud providers, prefer **OIDC/short-lived credentials** over long-lived static keys.
6. Audit all mutations (pushes, PR merges, package publishes, deployments, webhook actions).

### 16.2. Token Scope Examples

| Job | Reasonable Access | Avoid |
| --- | --- | --- |
| Clone and test | Repo read / Git fetch | Workspace admin token |
| PR report/Code Insights | Read PR + write required report | Repo delete/policy admin |
| PR comment bot | Scope needed for comments | Merge permission if unused |
| Controlled auto-merge | PR write + branch policy | Disabling merge checks to merge |
| Publish Packages | Package write on corresponding repo | User token spanning all repos |
| Deploy Staging | Staging deployment/env access | Production secrets in PR jobs |
| Webhook receiver | Signature verification secret, scoped API token if needed | Giving the webhook an admin token |
| Self-hosted runner | Dedicated runner registration secret | Using runner token as REST API password |

### 16.3. Secure CI Flow Structure

~~~mermaid
flowchart TD
    PR["PR from developer (SSO user)"] --> TEST["CI checks: read-only token, no prod secrets"]
    TEST --> REVIEW["Review + branch/merge policy"]
    REVIEW --> MAIN["Merge to protected main"]
    MAIN --> REL["Release pipeline: scoped publish/deploy identity"]
    REL --> APPROVAL["Manual gate / deployment permissions"]
    APPROVAL --> PROD["Production: short-lived/least-privilege credentials"]
    PROD --> AUDIT["Audit: commit, actor, artifact digest, deployment"]
~~~

SSO guarantees the user's identity source, but **CI scripts can still execute untrusted code** if a PR has not been reviewed. Never inject production secrets into pipelines triggered by untrusted contributors.

## 17. Onboarding: A New User Joins the Development Team

**Scenario:** The company has Atlassian organization `commerce-example`, Bitbucket workspace `commerce`, and new hire `lan@company.example` joining the Checkout team.

### Standard Workflow

1. HR/IT verifies the hire and department assignment.
2. IdP creates the identity, group assignments, and enforces MFA per policy.
3. Domain `company.example` is verified and the account is claimed/provisioned as managed.
4. SCIM updates the Atlassian account per the provisioning contract, if enabled.
5. Authentication policy enforces SAML SSO; the user signs in successfully via browser.
6. Admin grants **Bitbucket app/workspace access** per the actual governance model.
7. Repo owner grants **Read/Write on the specific repository**; does not grant workspace admin.
8. User configures a personal SSH key or narrowly scoped API token for Git CLI access.
9. User tests `git clone`, creates a feature branch, and opens a PR into the protected branch.
10. Reviewers/CI validate the code; the PR remains subject to merge checks and branch restrictions.

### Acceptance Criteria

~~~text
Managed account: ACTIVE
SSO login: PASS
IdP MFA: PASS
Workspace access: authorized
Repo checkout-api: WRITE (if task requires)
Repo payment-core: NO ACCESS
Direct push to main: DENIED by branch policy
Feature branch + PR: ALLOWED
Git auth: working with individual SSH key/token
Production deploy: NOT granted by default
~~~

This template is strictly for **behavioral verification**, not a default script or record generated by Bitbucket.

## 18. Offboarding: Team Transfers, Departures, or Lost Devices

### 18.1. Why Disabling at the IdP Is Not Enough

When an employee leaves, IdP/SCIM can deactivate the managed Atlassian account. However, the organization must also inventory:

- Previous **workspace/repository/group roles**.
- **SSH keys** used by that person.
- **User API tokens**, including Bitbucket-specific tokens exempt from certain Guard policies.
- **Repository/project/workspace access tokens** they created or owned.
- **OAuth integrations, service identities**, and CI/deployment secrets.
- **Runner hosts**, registry credentials, webhook secrets, and cloud IAM grants.
- Pending invites/approval requests, PR ownership, and scheduled automations.

Never assume disabling an account automatically revokes all **independent machine credentials** or deletes Git commits. Git history should be preserved for auditing.

### 18.2. Offboarding Runbook

~~~text
T0: HR/IT receives access termination notice
T1: IdP disables / SCIM deactivates managed account
T2: Atlassian org admin verifies account state and sessions
T3: Bitbucket workspace/repo owner revokes memberships, groups, and permissions
T4: Audit SSH keys, API/access tokens, OAuth app grants, bot owners
T5: Rotate/revoke secrets tied to Pipelines, webhooks, runners, registries
T6: Transfer ownership of repos/projects/CI jobs without disrupting releases
T7: Audit login logs and anomalous mutations
T8: Mark offboarding ticket CLOSED with evidence and reviewer sign-off
~~~

### 18.3. Special Cases to Handle

| Situation | Risk | Action |
| --- | --- | --- |
| Employee held repo Admin | Could have altered branch restrictions/tokens | Revoke admin and inspect audit logs |
| Employee owned a CI API token | Pipeline fails after disable or token stays active | Migrate to service identity and rotate |
| Had SSH key on a lost device | Unauthorized Git access if key exposed | Revoke SSH key, audit sessions/keys |
| Contractor outside managed domain | SCIM does not control the account | Revoke workspace/repo access and tokens |
| Sole workspace admin leaves | Loss of operational and incident-response control | Transfer ownership, maintain backup admins |
| Employee still holds Jira access | Conflating Bitbucket/Atlassian app access | Audit app access independently |
| User held critical approvals | Reviewer/ownership disruption | Review PR/merge approvals per policy |

**Completed offboarding** requires **evidence that access is gone**, not just an email saying "IdP disabled."

## 19. Emergency Accounts (Break-Glass) and SSO Recovery

### 19.1. Why Are They Needed?

If an IdP outage occurs, a SAML signing certificate expires, or metadata is misconfigured, **all managed admins in an SSO-enforced policy may be unable to sign in** to Atlassian Administration to fix it.

Atlassian recommends maintaining a **separate authentication policy** for designated admin/test users as appropriate. Some organizations maintain an **admin account outside the verified domain**, protected by independent MFA, as a recovery channel (subject to policy and actual feature support).

### 19.2. Secure Design

- Only a small number of approved accounts; never used for daily work.
- Phishing-resistant MFA or security key, with backup/recovery codes stored in a vault.
- Admin privileges sufficient to resolve IdP/SAML incidents, without unnecessary Git write access.
- Every use reported to SOC/owner and audited.
- Test **signing in with the backup account periodically** rather than discovering it is broken during an incident.
- Review permissions/policies after every domain, organization, Guard, or IdP change.
- After recovery, reapply the SSO policy/certificate following pilot verification.

**Never tell users to disable MFA, turn off firewalls, or delete entire policies to resolve a lockout.** Recovery must be an approved, narrowly scoped change with rollback capability.

### 19.3. Drill Scenario

~~~text
Cause: SAML signing certificate expired
Impact: managed employees cannot sign in to Bitbucket web
Detection: login failure spike, IdP sign-ins show cert/NameID errors
Actions:
  1. Confirm scope of impact.
  2. Engage authorized emergency admin and IdP admin.
  3. Update SAML metadata/certificate accurately on both sides.
  4. Test 1-2 managed users in the pilot policy.
  5. Re-enable broad SSO rollout, verify Jira/Bitbucket sign-in.
  6. Independently verify Git/API/Pipelines operations.
  7. Document incident/audit and improve certificate expiry alerting.
~~~

## 20. Auditing and Monitoring Identity Changes

### 20.1. Where to Look

| Source | Useful Data | Limitations |
| --- | --- | --- |
| IdP sign-in/security logs | Logins, MFA failures, Conditional Access, SAML | Not Git change history |
| Atlassian Administration audit logs | Domain, policy, managed account, app/security changes | Scope/retention depends on plan; does not cover all Git events |
| Bitbucket workspace audit log | Workspace/project/repo config, user memberships, supported events | Not full line-by-line commit history |
| Bitbucket Git logs/PR activity | Who committed/pushed, reviewed, merged, and branch activity | Commit author may not be the sole authenticated actor |
| Pipelines logs | Runner/job, build/release steps, and errors | May contain secrets if misconfigured |
| API token/activity insights | Token owner, usage timestamps, expiry | Check Bitbucket-specific token coverage separately |
| Registry/deployment audit | Publishes, deploys, artifact digests, actors | Does not prove all user/IdP states |

Atlassian notes that audit logs in **Atlassian Administration** have **plan-dependent retention that changes over time**; current docs cite changes taking effect **October 1, 2026**. Never copy 30/180/365-day numbers from old docs into SLAs without checking **log type, plan, tenant, and export policy**.

### 20.2. Events Worth Alerting On

1. Adding/removing an **organization admin** or workspace admin outside a change window.
2. Unusual domain verification/claiming or SSO policy changes.
3. SAML metadata/certificate/IdP configuration changes.
4. Departed user still showing repo access or token activity.
5. Spike in Git HTTPS/API 401/403 errors after SSO rollout.
6. Multiple users mistakenly assigned to a non-SSO/MFA policy.
7. SSH keys or tokens added to privileged accounts.
8. Unexpected toggling of IP allowlists, branch restrictions, or merge checks.
9. Bot/runner/deploy tokens used off-hours or outside expected scope.
10. Growth in external collaborators lacking expiration dates or owners.

### 20.3. Audits May Be Incomplete

Atlassian notes that Bitbucket audit events are rolled out progressively; not every commit, PR, or repository mutation appears in organization logs. For security investigations, combine **Bitbucket UI/REST API**, Git refs/commit history, IdP logs, and CI logs; never claim Guard audit logs capture every source code change.

## 21. Bitbucket Data Center: SSO and Identity Differ from Cloud

**Bitbucket Data Center** is self-hosted by the organization. Per Atlassian Data Center docs:

- Built-in SSO supports **SAML 2.0** in supported versions, such as Bitbucket Data Center **7.12+**.
- External IdPs and/or **Crowd/LDAP directories** can be used depending on instance configuration.
- SSO **handles authentication only**; repository/project permissions, groups, and access must be configured in the **user directory or Bitbucket Data Center**.
- Product admins must check **Data Center version, reverse proxy, TLS, login fallback, user directory**, and active SSO plugin/mode.

| Topic | Bitbucket Cloud | Bitbucket Data Center |
| --- | --- | --- |
| Account management | Atlassian accounts, organization/Guard | Internal directory/LDAP/Crowd per instance |
| SSO | Guard SAML/Google Workspace per Cloud support | SAML/Crowd per Data Center version features |
| Provisioning | SCIM into Atlassian organization | Per instance directory/config |
| Repo permissions | Cloud workspace/project/repo | Data Center projects/repos and groups |
| Policy admin | `admin.atlassian.com` for Cloud workspaces per model | Data Center admin console |
| Git/API authentication | SSH/HTTPS API tokens/access tokens per Cloud | HTTP tokens/PAT/SSH per DC version |
| Audit | Cloud workspace/org audit | Data Center audit log and internal monitoring |

**Never apply Cloud domain verification or Guard Standard workflows to a Data Center instance as though they were the same product**, and never attempt to use Bitbucket Cloud API tokens on a Data Center server without verifying support.

## 22. Common Misconceptions

| Misconception | Why Is It Wrong? | Correct Understanding |
| --- | --- | --- |
| "Once SSO is enabled, users can access every repo." | SSO is authentication only. | App/workspace/repo roles are separate |
| "With SCIM, Bitbucket groups auto-sync from the IdP." | Bitbucket group sync remains limited. | Manage Bitbucket groups/permissions separately |
| "Verifying a domain means all accounts are claimed." | Verification and claiming are distinct steps. | Audit eligible accounts and claim them |
| "Linking a workspace to an org auto-updates permissions." | Atlassian states existing states remain unchanged. | Requires migration/permission review |
| "Linking the wrong organization can be undone right away." | Not easily supported per current KB. | Obtain change approval beforehand |
| "Bitbucket Premium equals Guard Standard." | They are two separate products/plans. | Build a capability matrix |
| "A Guard API-token block disables all Bitbucket API tokens." | Bitbucket-specific tokens have exceptions. | Control/revoke at the Bitbucket layer |
| "Use your SSO password for `git push`." | Git CLI uses separate SSH/HTTPS credentials. | Use an SSH key or valid API token |
| "Bitbucket Premium 2SV equals IdP MFA." | They are not the same setting. | Check both against policy |
| "An IP allowlist protects all Bitbucket metadata." | Primarily covers private content/source. | Review specific scope limits |
| "Deactivating an employee via SCIM invalidates all CI tokens." | Machine credentials have independent lifecycles. | Inventory and revoke tokens/keys |
| "An account with Read can merge." | Merging requires appropriate permissions and passing checks. | Branch restrictions/PR policy |
| "All external users fall under managed-user policy." | Domain/account not owned by the org. | Review external policies per app and repo roles |
| "Audit logs capture every Git change." | Audit event coverage has limits. | Combine Git/PR/IdP/CI logs |
| "Runner labels act as a security boundary." | Labels route jobs. | Rely on host/network/secrets/permissions |
| "Granting admin is the fastest way to fix an SSO error." | Unnecessary privilege escalation. | Test policies and recover via runbook |

## 23. Pre-Rollout SSO Test Matrix

| Scenario | Input/Subject | Expected Outcome |
| --- | --- | --- |
| Managed user valid in IdP | `dev@company.example` | SSO and MFA succeed |
| Managed user unprovisioned in IdP | Claimed user missing from IdP | Login intentionally blocked; halt broad rollout |
| Wrong SAML NameID/email | IdP sends mismatched email mapping | Pause pilot, fix mapping, do not force other accounts |
| Expired SAML certificate | IdP assertion fails verification | Alert and recover per runbook |
| User with SSO but no repo access | User not granted Read | Cannot access private repo |
| SSO user + Read on repo | Read role | Clone/fetch allowed; push blocked |
| SSO user + Write, protected main | Branch restrictions active | Feature branch push allowed, main push blocked |
| User without 2SV, Premium workspace requires 2SV | Non-compliant account | Private content restricted per policy |
| Developer from unallowlisted IP | Outside VPN/corporate egress | Private Git clone blocked |
| Runner from dedicated IP | Egress outside allowlist | Job clone may fail; align IP policy |
| Git HTTPS user tries SSO password | Invalid credential | Auth fails; use proper API token |
| Creating new app password in 2026 | Legacy method | Disallowed; use scoped API tokens |
| SCIM disables managed user | User offboarded | Account deactivated; audit remaining roles/tokens |
| New IdP group | `bitbucket-checkout-writers` | Do not assume repo roles auto-sync |
| External-domain contractor | `dev@partner.example` | Access follows actual app/repo/external policies |
| Break-glass admin | IdP outage | Approved recovery path with MFA/audit |
| Pipeline uses service token | Bot lacks web SSO session | Still governed by token scopes/permissions |
| Org links legacy workspace | Before/after permission snapshot | Existing groups/roles remain unchanged |
| Insufficient Guard entitlement | Subscription inactive | Do not claim SAML/SCIM enforcement is active |
| No Bitbucket Premium | Standard workspace | Do not assume Premium IP allowlist exists |
| Audit log missing event | Specific Git branch push | Query Git/REST/PR logs additionally |

## 24. Practical Scenario: Commerce Organization Onboards Bitbucket to SSO

**Simulated scenario:** A company has 120 developers across Checkout/Payments/Platform teams, Jira/Confluence on Atlassian Cloud, and two Bitbucket workspaces. HR/IT uses Microsoft Entra ID and wants employees to sign in via SSO, auto-deactivate accounts upon departure, maintain **repository least privilege**, and avoid breaking Git/CI.

### Phase A — Inventory

1. Identify existing **Atlassian organizations**, verified domains, and Guard entitlements.
2. Determine which organization owns each workspace, whether legacy workspaces are eligible for linking, or if user management is already centralized.
3. Inventory **organization admins, workspace admins, repositories, user groups, and external collaborators**.
4. Inspect Git/REST automation for legacy app passwords, API tokens, OAuth, SSH, and runner secrets.
5. Document protected branches, merge checks, and deployment permissions.

**Deliverable:** Trust boundary diagram and owner roster, without altering production.

### Phase B — Policy Design

~~~text
IdP policy:
  employees → SAML SSO + MFA
  admins    → stricter MFA and recovery
  contractors → per vendor/role policy

Atlassian organization:
  verify company.example
  claim managed accounts
  pilot authentication policy (5 users)
  SCIM provisioning for account lifecycle

Bitbucket workspace:
  map repo roles separately
  Premium 2SV/IP allowlist only if entitlement/policy
  PR branch restrictions and merge checks

Automation:
  inventory API/SSH/access tokens
  scope/rotate/revoke by owner, not by browser SSO
~~~

### Phase C — Pilot

1. Use an approved tenant/sandbox or cohort.
2. Verify/claim domain through the domain owner workflow.
3. Create the IdP directory and configure official SAML metadata/certificates.
4. Create a pilot SSO policy for 2–5 managed users, keeping independent admin recovery.
5. Execute the test table from section 23: login, MFA, wrong email, no repo access, Git SSH/HTTPS, CI tokens.
6. Enable SCIM on the target IdP directory and test create/update/deactivate on a sandbox account.
7. Confirm users still require **separate workspace/repo permissions** rather than assuming SCIM group mapping.
8. Verify audit logs do not expose tokens or sensitive secrets.

### Phase D — Rollout

1. Expand cohorts in waves, briefing helpdesk and developers.
2. Guide migration of any remaining legacy Git HTTPS app passwords to API tokens.
3. Confirm deploy bots and Pipelines remain operational; eliminate reliance on personal tokens that can be deactivated.
4. Monitor 401/403 spikes, login failures, repo access denials, and runner errors.
5. Review user roles/branch policies; never widen permissions just to "fix login errors."
6. Only after stability is confirmed, update the default policy or transition remaining users into SSO with approval.

### Phase E — Offboarding and Assessment

1. Simulate an employee transferring from Payments to Checkout.
2. Update IdP group/account status and verify SCIM sync behavior.
3. Audit and update **Bitbucket repository permissions independently**, removing Payments access.
4. Revoke/rotate tokens/SSH keys as required by the role change.
5. Verify outcome: Checkout Write works, Payments shows No Access, all CI service identities remain healthy.
6. Record evidence containing no secrets, along with owner sign-off.

### Proposed Acceptance Record

~~~text
Organization          : commerce-example
Workspaces            : commerce-dev, commerce-platform
Identity provider     : Microsoft Entra ID
Verified domains      : company.example
Managed accounts      : claimed/provisioned per approved scope
SSO pilot policy      : ENABLED (approved test cohort)
IdP MFA               : VERIFIED
SCIM account lifecycle: VERIFIED
Bitbucket group sync  : NOT ASSUMED / MANAGED SEPARATELY
Repository permissions: REVIEWED
Git SSH/HTTPS         : VERIFIED WITH PROPER CREDENTIALS
Automation tokens     : INVENTORIED / OWNERS IDENTIFIED
Emergency access      : TESTED AND AUDITED
Offboarding           : VERIFIED
Production rollout    : APPROVED / NOT APPROVED
~~~

This is an **internal documentation template**; no API automatically generates all of these fields. Never record real account credentials, SAML certificate private keys, recovery codes, or tokens in public reports.

## 25. Self-Check Questions

1. **What does SSO control?** User login authentication via the IdP; it does not auto-grant repository permissions.
2. **What is SCIM used for?** Provisioning/updating/deactivating accounts; it is not a sign-in protocol.
3. **What is needed to enforce SAML SSO for managed users?** Verified/claimed domain, IdP directory, Guard Standard, and the proper authentication policy.
4. **How is a domain verified?** Through Atlassian's domain verification workflow via DNS ownership or another supported method.
5. **Does verifying a domain automatically convert all accounts to managed?** No; eligible accounts must be claimed.
6. **How does an Atlassian organization differ from a Bitbucket workspace?** The organization governs enterprise identity/security; the workspace manages repositories and Git collaboration.
7. **Does linking a legacy workspace to an org auto-change Bitbucket groups?** No.
8. **Can workspace linking always be undone?** Not easily under current Atlassian limits; obtain approval beforehand.
9. **What does enforcing SAML in the organization replace at the IdP?** It does not replace IdP MFA/identity policies; both must be coordinated.
10. **Why use a pilot policy?** To prevent widespread lockouts if IdP or mapping configuration is wrong.
11. **What is a break-glass account?** An independently protected and audited emergency administrative account/workflow.
12. **Does SCIM group sync automatically add users to existing Bitbucket groups?** Not by default; Bitbucket group sync remains limited.
13. **Does an active managed account imply Git Write access?** No; repository roles and branch restrictions are separate.
14. **What are the two main Cloud Premium access controls?** Requiring 2SV and IP allowlisting for private content.
15. **Does Bitbucket Premium automatically include Guard Standard SSO?** No.
16. **Does SAML login provide credentials for `git clone` over SSH?** No; separate SSH keys/credentials are required.
17. **Does Git HTTPS still use app passwords in 2026?** App passwords were disabled in June 2026; use API tokens.
18. **Does a Guard policy blocking API tokens guarantee all Bitbucket API tokens are blocked?** No; Atlassian documents specific exceptions.
19. **Are external contractors governed by managed-user policies?** Not automatically; depends on account/domain and app support.
20. **Where is MFA enforced when SAML is enforced?** At the IdP.
21. **Does a Premium IP allowlist protect public repos like private repos?** No, not under this access controls scope.
22. **When a user leaves, is deactivating them at the IdP enough?** No; audit repo roles, machine credentials, bots, and runners.
23. **Do Guard audit logs contain all Git commits/diffs?** No; combine Git/REST/PR logs.
24. **Does Data Center use Cloud Guard identically?** No; SAML/directory and permissions follow the Data Center instance model.
25. **In a PR pipeline, does an SSO user automatically get production deployment rights?** No; deployment permissions and tokens are separate.

## 26. Identity Coordination Implementation Checklist

**Organization Governance**

- [ ] Identify exact Atlassian organization, domains, and owners.
- [ ] Verify Guard Standard/plan/support for SAML, SCIM, and authentication policies.
- [ ] Review domain verification/claiming and potentially impacted accounts.
- [ ] Confirm workspace model: created in Admin vs. linked legacy workspace.
- [ ] Never link a workspace to another organization without approval.
- [ ] Maintain at least two accountable admins and tested emergency access.

**SSO and Account Lifecycle**

- [ ] IdP directory and SAML metadata/certificates match official configuration.
- [ ] IdP NTP, HTTPS/TLS, MFA/Conditional Access, and recovery are ready.
- [ ] Pilot policy tested on trial users; do not enforce across everyone immediately.
- [ ] Default policy aligns with onboarding/claim/provisioning workflows.
- [ ] SCIM account create/update/deactivate tested.
- [ ] **Do not assume Bitbucket SCIM group sync**: maintain manual mapping/review or safe API automation.
- [ ] External collaborators evaluated against actual app coverage and roles.

**Bitbucket Authorization**

- [ ] Audit workspace/project/repository Read/Write/Admin grants.
- [ ] Never grant Admin to solve SSO or Git token errors.
- [ ] Branch restrictions/PR review/merge checks configured.
- [ ] Premium Access controls 2SV/IP used only when the workspace actually has the entitlement.
- [ ] Permission review workflow exists for team transfers, departures, and contract expirations.

**Git, API, and CI**

- [ ] Git SSH keys, HTTPS API tokens, OAuth, and access tokens inventoried.
- [ ] No reliance on app passwords disabled in 06/2026.
- [ ] Do not rely on Guard API-token settings as a blanket block over all Bitbucket tokens.
- [ ] CI bots/service identities have owners, expiry/rotation, and narrow scopes.
- [ ] Runner registration secrets, webhook secrets, and deployment tokens governed separately.
- [ ] Production secrets excluded from untrusted PR pipelines.

**Monitoring and Incident Response**

- [ ] Logs from IdP, Atlassian org, Bitbucket, and CI retained with proper scope.
- [ ] Alerts configured for admin changes, SAML config edits, auth failures, and unusual SSH/API tokens.
- [ ] IdP outage/SAML certificate expiry and emergency admin access tested.
- [ ] Offboarding runbook revokes accounts, repo permissions, and credentials.
- [ ] Audit evidence protected and free of passwords/tokens/private keys.
- [ ] Owner rollout approval and cohort recovery plans documented.

## 27. Summary and References

**To coordinate SSO, identity policies, and organization governance on Bitbucket, do not simply flip an "Enforce SSO" switch.** A sustainable rollout requires:

1. **Organization and domain:** select the right organization, verify/claim managed accounts.
2. **IdP and authentication:** configure SAML SSO, MFA at the IdP, and authentication policies with pilot/recovery paths.
3. **Lifecycle:** use SCIM where supported to provision/deactivate accounts, without assuming Bitbucket group sync.
4. **Bitbucket permissions:** grant app/workspace/repository roles under least privilege, keeping branch restrictions and merge checks intact.
5. **Git and CI:** protect SSH/API tokens, scoped access credentials, and runner/webhook/deploy identities independently of browser SSO.
6. **Security infrastructure:** if using **Bitbucket Premium**, consider requiring 2SV and IP allowlisting for private content.
7. **Audit/recovery:** maintain emergency admins, offboarding runbooks, and real operational evidence.

**Verified official Atlassian sources:**

1. [Atlassian — Configure SAML single sign-on with an identity provider](https://support.atlassian.com/security-and-access-policies/docs/configure-saml-single-sign-on-with-an-identity-provider/) — prerequisites, verified domains, IdP directory, policies, pilot, and SSO enforcement.
2. [Atlassian — Authentication policy settings for your organizations](https://support.atlassian.com/security-and-access-policies/docs/authentication-policy-settings-for-your-organizations/) — SSO, 2SV, user API tokens, session controls.
3. [Atlassian — Understand authentication policies](https://support.atlassian.com/security-and-access-policies/docs/understand-authentication-policies/) — cohorts, membership, default policy, and limits with SAML.
4. [Atlassian — Verify a domain to manage accounts](https://support.atlassian.com/user-management/docs/verify-a-domain-to-manage-accounts/) — domain verification, claiming accounts, and managed identities.
5. [Atlassian — Understand user provisioning](https://support.atlassian.com/provisioning-users/docs/understand-user-provisioning/) — SCIM 2.0 lifecycle and Bitbucket group sync limitations.
6. [Atlassian — Atlassian Guard app and plan availability](https://support.atlassian.com/security-and-access-policies/docs/atlassian-guard-product-and-plan-availability/) — SAML, SCIM entitlements, and per-app features.
7. [Atlassian — Add an Atlassian app or link Bitbucket workspace to your organization](https://support.atlassian.com/organization-administration/docs/add-a-new-product-to-your-organization/) — create/link workspace and impact on permissions/billing/integrations.
8. [Atlassian — What is a workspace?](https://support.atlassian.com/bitbucket-cloud/docs/what-is-a-workspace/) — legacy workspaces vs. Atlassian Administration model.
9. [Atlassian — Linking a Bitbucket Cloud workspace to an organization](https://support.atlassian.com/bitbucket-cloud/kb/linking-your-bitbucket-cloud-workspace-to-an-atlassian-organization/) — eligibility and admin requirements.
10. [Atlassian — How to remove or unlink a Bitbucket workspace from an organization](https://support.atlassian.com/bitbucket-cloud/kb/how-to-remove-or-unlink-already-linked-bitbucket-workspace-from-an-organization/) — unlink/transfer restrictions.
11. [Atlassian — Bitbucket Cloud and Atlassian Guard feature applicability](https://support.atlassian.com/bitbucket-cloud/kb/what-are-the-features-applicable-to-bitbucket-cloud-with-atlassian-guard-subscription/) — SSO, audit, and group sync notes.
12. [Atlassian — Control access to private content in a workspace](https://support.atlassian.com/bitbucket-cloud/docs/control-access-to-private-content-in-a-workspace/) — Premium 2SV/IP allowlisting and private content scope.
13. [Atlassian — Enable two-step verification](https://support.atlassian.com/bitbucket-cloud/docs/enable-two-step-verification/) — Bitbucket account 2SV.
14. [Atlassian — API tokens for Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/api-tokens/) — HTTPS/API token scopes and **Atlassian Admin policy exceptions for Bitbucket tokens**.
15. [Atlassian — Revoke an app password](https://support.atlassian.com/bitbucket-cloud/docs/revoke-an-app-password/) — app password creation cutoff and disablement dates.
16. [Atlassian — Enforce two-step verification for managed users](https://support.atlassian.com/security-and-access-policies/docs/enforce-two-step-verification/) — 2SV and MFA under SAML SSO.
17. [Atlassian — Organize workspace members into groups](https://support.atlassian.com/bitbucket-cloud/docs/organize-workspace-members-into-groups/) — group permissions and repo access.
18. [Atlassian — Bitbucket Cloud audit log events](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-audit-log-events/) — event coverage and log limitations.
19. [Atlassian — What activities does the audit log include?](https://support.atlassian.com/security-and-access-policies/docs/accessing-audit-log-activities/) — plan-specific organization audit log activity and retention.
20. [Atlassian — Atlassian Cloud external user security](https://support.atlassian.com/security-and-access-policies/docs/what-is-external-user-security/) — supported apps and scope limits of external-user controls.
21. [Atlassian — SAML single sign-on for Atlassian Data Center applications](https://confluence.atlassian.com/enterprise/saml-single-sign-on-for-atlassian-data-center-applications-857050705.html) — Data Center SSO handles authentication only; permissions are separate.
22. [Atlassian — Understand user API tokens](https://support.atlassian.com/security-and-access-policies/docs/understand-user-api-tokens/) — auditing/revoking managed users' tokens.

*Platform and timing note:* This lesson was prepared against Atlassian documentation verified in **December 2026**. Atlassian is actively evolving how Bitbucket Cloud workspaces are managed inside Atlassian Administration; menu names, entitlements, group management, and migration states may vary between tenants. **Do not enable/enforce SSO, claim domains, link workspaces, alter policies, or revoke production tokens solely for exercises**: doing so requires organization/workspace admin authority, change approval, and pilot/recovery plans. This content is a design and operations lesson, not a guarantee that every feature is enabled in your tenant.
