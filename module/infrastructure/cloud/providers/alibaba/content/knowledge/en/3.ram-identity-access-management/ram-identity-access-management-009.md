# Identity federation and identity provider integration on Alibaba Cloud

In an enterprise, engineers may already sign in to a shared corporate identity system, yet still need to access Alibaba Cloud to administer VPC, ECS, OSS, databases, containers, serverless, and event integration services. If every person must manage an additional separate password or AccessKey on the cloud, provisioning permissions, revoking access upon offboarding, and auditing activity become difficult.

**Identity federation** allows Alibaba Cloud to **trust authentication results** from an external identity provider (*Identity Provider — IdP*), then issue access sessions with permissions controlled by Alibaba Cloud. When implemented properly, an organization can manage personnel centrally, enforce MFA/conditional access at the IdP, and use **temporary permissions** instead of issuing long-term AccessKeys.

This lesson belongs to the **RAM Identity and Access Management** chapter, module **CLOUD_PROVIDERS_ALIBABA**. Content focuses on integrating RAM with an enterprise IdP using **SAML 2.0** and **OpenID Connect (OIDC)**, selecting a sign-in model, configuring trust relationships, and troubleshooting. This is a foundational capability for operating Alibaba Cloud systems securely, scalably, and with activity and cost control per account/project.

## 1. Learning objectives

After this lesson, learners can:

1. Explain the roles of **IdP**, **Service Provider (SP)**, **RAM user**, **RAM role**, and **Security Token Service (STS)** in identity federation.
2. Compare **SAML user-based SSO**, **SAML role-based SSO**, and **OIDC role-based federation**.
3. Describe and execute steps to integrate an enterprise IdP such as Microsoft Entra ID, Okta, or a SAML-compatible IdP into RAM.
4. Read and cross-check SAML role claims, SAML metadata, ARNs, trust policies, and permission policies.
5. Recognize when to use **CloudSSO** for centralized management across multiple accounts in a Resource Directory.
6. Test real access, set permission boundaries, and diagnose authentication errors without exposing assertions/tokens.

## 2. Participating components

| Component | Role | Example |
| --- | --- | --- |
| **User or workload** | Entity needing access to Alibaba Cloud resources | Operations engineer, CI/CD pipeline, internal service |
| **IdP (Identity Provider)** | Authenticates identity; issues SAML assertion or OIDC token | Microsoft Entra ID, Okta, Shibboleth, enterprise IdP |
| **SP / Relying Party** | Service trusting the IdP's assertion or token | Alibaba Cloud acts as SP in SAML SSO flows |
| **Alibaba Cloud RAM** | Manages cloud identities, trusted IdPs, roles, and policies | RAM role `OrdersReadOnly` |
| **RAM role trust policy** | Defines **who is allowed to assume the role** and under what conditions | Trusts a SAML IdP ARN, constrains `saml:recipient` |
| **RAM role permission policy** | Defines **what can be done** after assuming the role | View-only resources or read-only OSS objects |
| **STS (Security Token Service)** | Issues **temporary credentials** after valid federated authentication | `AccessKeyId`, `AccessKeySecret`, `SecurityToken`, expiration |
| **CloudSSO** | Centralized identity governance and authorization across multiple accounts in Resource Directory | Connects IdP and manages organizational access |
| **ActionTrail** | Records API activity for traceability and auditing | Looks up events by role session and timestamp |

**Authentication** proves who a person or application is; **authorization** decides which actions are permitted. An IdP can authenticate successfully yet the user still receives `AccessDenied` if the RAM role lacks required permissions. Conversely, a role with extensive permissions cannot be used if the IdP is not trusted or the assertion is invalid.

### RAM user and RAM role in federation

- A **RAM user** is an identity existing inside an Alibaba Cloud account; it can hold sign-in credentials depending on configuration. The **user-based SSO** model maps external users to corresponding RAM users.
- A **RAM role** is an identity **temporarily assumed**. Federated users do not need an individual RAM user in the **role-based SSO** model; they receive the role's permissions for the session duration.
- **Trust policy** and **permission policy** are two independent control gates. Trusting an IdP does not grant permissions on ECS/OSS by itself. Attaching a permission policy to a role does not allow an arbitrary IdP to assume the role.

## 3. Choosing the right SSO model

| Model | Protocol | Target identity | Typical flow | Best suited for |
| --- | --- | --- | --- | --- |
| **RAM role-based SSO (SAML)** | SAML 2.0 | RAM role | Staff open the Alibaba Cloud app from the IdP portal and enter the console | Operators, project admins, role-based access |
| **RAM user-based SSO (SAML)** | SAML 2.0 | Existing RAM user | SAML `NameID` matches a user in the account | Systems already mapping RAM users needing compatibility |
| **RAM role-based federation (OIDC)** | OpenID Connect | RAM role + STS token | App obtains an OIDC token then calls `AssumeRoleWithOIDC` | Web/backend apps or CI/CD with an OIDC IdP |
| **CloudSSO** | Enterprise IdP integration and user management | Authorization across accounts in Resource Directory | Staff enter a centralized portal, authorized across multiple accounts | Organizations using multiple Alibaba Cloud accounts |

Per RAM documentation, **role-based SSO is the flexible choice recommended for new deployments**; user-based SSO requires one-to-one mapping between IdP users and RAM users. Do not confuse **OIDC federation issuing STS credentials for applications** with a direct OIDC login button for the Alibaba Cloud console: in RAM, common console flows use **SAML role-based SSO**.

**Quick selection rule:** staff entering the **console** via IdP → prefer **SAML + RAM role**; applications needing to **call APIs** with an external identity → consider **OIDC + STS**; managing **multiple accounts in a Resource Directory** → evaluate **CloudSSO**. When only an ECS workload needs OSS permissions, an ECS **instance RAM role** can be used without external IdP integration; choices must follow the actual identity source.

## 4. SAML 2.0 flow: staff signing into the console using a RAM role

SAML 2.0 exchanges authentication claims between **IdP** and **SP** as a signed **SAML assertion**. Alibaba Cloud verifies the issuer and assertion conditions, then allows the user to assume a RAM role specified by the IdP.

~~~mermaid
sequenceDiagram
    autonumber
    actor User as Employee
    participant IdP as Enterprise IdP
    participant SP as Alibaba Cloud SAML SP
    participant RAM as RAM + STS
    participant Console as Alibaba Cloud Console
    User->>IdP: Access application portal
    IdP->>User: Enterprise login + MFA
    User->>IdP: Select Alibaba Cloud app
    IdP-->>User: Signed SAML Response (via browser)
    User->>SP: POST SAML Response to ACS
    SP->>SP: Verify signature, issuer, audience, validity window
    SP->>RAM: Match SAML IdP, role, trust policy
    RAM-->>SP: Temporary assume-role session if valid
    SP-->>User: Redirect to console
    User->>Console: Operate within RAM role permission limits
~~~

**Role-based SSO uses an IdP-initiated flow**: users start from the IdP portal. With one authorized role, the user enters the console under that role's permissions; if the assertion permits multiple roles, the UI can let them choose a role. Successful login does not imply access to all resources.

### 4.1 What are Metadata, Entity ID, and ACS?

Both parties exchange metadata to establish trust:

- **IdP metadata XML:** the IdP provides `entityID`, SSO URL, and public certificates used to verify SAML signatures.
- **SP metadata XML:** describes Alibaba Cloud as an SP, including `entityID` and the endpoint receiving assertions (*Assertion Consumer Service — ACS*).
- **Audience:** restricts which SP the assertion is intended for; an assertion issued for another application must not be accepted to log into Alibaba Cloud.
- **Recipient:** the assertion destination required by the SP; SAML role-based trust policies on Alibaba Cloud use condition `saml:recipient`.

For **RAM role-based SSO on Alibaba Cloud International**, SP metadata and key values are published in official documentation:

| Field | Value |
| --- | --- |
| SP metadata URL | `https://signin.alibabacloud.com/saml-role/sp-metadata.xml` |
| Entity ID (audience) | `urn:alibaba:cloudcomputing:international` |
| ACS / SAML role SSO URL | `https://signin.alibabacloud.com/saml-role/sso` |

**Import the SP metadata** into the IdP's SAML application settings so the system populates fields automatically; if entering manually, verify against metadata and current documentation. URLs/Entity IDs for **user-based SSO** can vary by account; never copy role-based settings directly into user-based SSO.

### 4.2 Required SAML claim fields

For role-based SSO, the assertion needs two critical Alibaba Cloud attributes:

| Attribute Name | Meaning | Rules |
| --- | --- | --- |
| `https://www.aliyun.com/SAML-Role/Attributes/Role` | List of assumable roles | Each value has form `<role-arn>,<idp-arn>`, **role ARN first** |
| `https://www.aliyun.com/SAML-Role/Attributes/RoleSessionName` | Session name identifying the actor | Single value, 2–64 characters; should map to a unique employee identifier |
| `https://www.aliyun.com/SAML-Role/Attributes/SessionDuration` | Requested login duration | Optional, in seconds; bounded by the role's maximum duration |

Example **illustrative attribute snippet**, not a complete or signed SAML Response:

~~~xml
<saml:Attribute Name="https://www.aliyun.com/SAML-Role/Attributes/Role">
  <saml:AttributeValue>
    acs:ram::1234567890123456:role/OrdersReadOnly,acs:ram::1234567890123456:saml-provider/CorpIdP
  </saml:AttributeValue>
</saml:Attribute>
<saml:Attribute Name="https://www.aliyun.com/SAML-Role/Attributes/RoleSessionName">
  <saml:AttributeValue>employee-042</saml:AttributeValue>
</saml:Attribute>
~~~

Both ARNs use fictional account ID `1234567890123456`; in real setup, **copy the exact ARNs of the role and SAML IdP from the RAM console**, do not manually concatenate names. `RoleSessionName` should be stable enough to aid ActionTrail investigations without exposing overly sensitive data. Beyond attributes, assertions must satisfy structure, signatures, `AudienceRestriction`, authentication, and validity window per spec.

## 5. Hands-on configuration of SAML role-based SSO with an enterprise IdP

**Scenario:** the Platform team uses Microsoft Entra ID as its IdP and wants members of group `cloud-orders-readers` to enter the Alibaba Cloud console to view infrastructure status for the orders system. The steps also apply in principle to Okta, Shibboleth, or SAML 2.0-capable IdPs.

### Step 1 — Prepare administrative rights and access model

1. Have an Alibaba Cloud practice account and appropriate RAM permissions to create a **SAML IdP**, **RAM role**, attach access policies, and view ActionTrail (if granted).
2. Have SAML application administration rights in the enterprise IdP and a **test user** assigned to the app.
3. Choose the **target account** and **role** in that account: e.g., `OrdersReadOnly`; clarify required permissions on ECS, OSS, VPC, or RDS before attaching policies.
4. Define how to maintain fallback access for authorized admins and the change schedule for SSO settings, especially if the organization already has active logins.

**Never use the Alibaba Cloud root account as a daily identity.** Reserve the root account for essential administrative cases per corporate policy.

### Step 2 — Register Alibaba Cloud as an SP in the IdP

In the IdP, create an **Alibaba Cloud Service (Role-based SSO)** application or compatible SAML app. Import:

~~~text
https://signin.alibabacloud.com/saml-role/sp-metadata.xml
~~~

Cross-check Entity ID and ACS URL against the table in section 4.1. Create a test group and plan mapping that group to `OrdersReadOnly`. Then download the **IdP's Federation Metadata XML**; this document is used on Alibaba Cloud to verify assertions signed by the IdP.

### Step 3 — Create the SAML IdP in RAM

Go to **RAM console → Integrations → SSO → Role-based SSO → SAML → Create IdP**. Name it, e.g., `CorpIdP`, then upload the metadata XML downloaded in Step 2. After saving, copy the **SAML IdP ARN**:

~~~text
acs:ram::<account-id>:saml-provider/<provider-name>
~~~

Example:

~~~text
acs:ram::1234567890123456:saml-provider/CorpIdP
~~~

This ARN identifies the **IdP trusted by RAM**; it is not yet permission to access OSS/ECS. Never put the IdP's private key into RAM; RAM uses the public certificate inside metadata to verify signatures.

### Step 4 — Create a RAM role trusting the SAML IdP

In **RAM → Identities → Roles → Create Role**, select principal **Identity Provider** and the IdP just created. In the trust policy, the structure corresponds to the following example:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "acs:ram::1234567890123456:saml-provider/CorpIdP"
      },
      "Action": "sts:AssumeRole",
      "Condition": {
        "StringEquals": {
          "saml:recipient": "https://signin.alibabacloud.com/saml-role/sso"
        }
      }
    }
  ]
}
~~~

**This is the role's trust policy**, not a resource permission policy. The role still **has no data operation permissions by default** until permissions are attached. For users needing to inspect infrastructure configurations, apply a read-only permission policy restricted to needed services/resources; avoid attaching `AdministratorAccess` or broad permissions for all users just to bypass test errors.

Copy the **RAM role ARN**:

~~~text
acs:ram::1234567890123456:role/OrdersReadOnly
~~~

### Step 5 — Map IdP users/groups to the role ARN

Back in the IdP, declare SAML attribute `Role` with value:

~~~text
acs:ram::1234567890123456:role/OrdersReadOnly,acs:ram::1234567890123456:saml-provider/CorpIdP
~~~

Map `RoleSessionName` to an attribute that always has a value and is sufficiently distinct, such as employee ID or valid UPN. Grant access to the Alibaba Cloud app to the **test group**. Some IdPs support mapping app roles/claims from groups, while others require rules or transforms; exact steps depend on the provider.

### Step 6 — Test using a non-administrative account

1. Log into the IdP portal with the test user, complete MFA, and launch the Alibaba Cloud app.
2. Verify entry into the right account and role `OrdersReadOnly`; if multiple roles exist, confirm the user sees only assigned roles.
3. Perform an **allowed** operation, e.g., viewing the ECS list or OSS objects within policy scope.
4. Attempt a **disallowed** operation in the lab environment, e.g., accessing out-of-scope resources or requesting a write action; the system must deny it.
5. Inspect sign-in logs at the IdP and corresponding activity records in ActionTrail, matching role and `RoleSessionName` without printing raw assertions to logs.

For Microsoft Entra ID, Alibaba Cloud documentation provides an end-to-end sample workflow from creating an *Enterprise application*, configuring SAML, creating the SAML IdP and RAM role, defining app roles, and assigning users to testing login. Prefer verifying UI steps against official documentation because IdP navigation labels may change.

## 6. When to use user-based SSO?

RAM also supports **SAML user-based SSO**. Instead of receiving permissions through a RAM role, the IdP sends a SAML `NameID` corresponding to the **User Principal Name (UPN)** of an existing RAM user in Alibaba Cloud. RAM looks up the user by `NameID`, then applies that user's permissions.

~~~mermaid
flowchart LR
  A[User] --> B[IdP authenticates]
  B --> C[SAML NameID]
  C --> D[Alibaba Cloud user-based SSO]
  D --> E[Corresponding RAM user]
  E --> F[RAM user permissions]
~~~

This model requires maintaining **matching RAM user** accounts for personnel in the IdP. `NameID` must follow the exact `<username>@<logon-suffix>` format, accounting for the account's default/custom logon suffix or auxiliary domain. Do not assume corporate email always matches the UPN RAM expects.

**Note with major operational impact:** when **enabling user-based SSO** in an Alibaba Cloud account, the setting applies **globally to RAM users in the account**. Per RAM documentation, all RAM users must sign in via SSO and RAM user password login is disabled; this **does not alter** root account login or API calls using AccessKeys. A test and recovery plan must be prepared before enabling it on an account with active operators.

For new systems, evaluate **SAML role-based SSO** first since it avoids maintaining one-to-one user mappings; choose user-based SSO only with a clear business rationale and operational plan.

## 7. OIDC federation: obtaining STS tokens for applications or CI/CD

**OpenID Connect (OIDC)** is an identity layer built on OAuth 2.0. An OIDC-compatible IdP issues tokens containing claims such as:

| Claim | Purpose in federation |
| --- | --- |
| `iss` (issuer) | Identifies the token issuer; must match the trusted IdP |
| `aud` (audience) | Identifies the application/client ID issued the token |
| `sub` (subject) | User or workload identity verified by the IdP |
| `exp`, `iat` | Controls token expiration and issuance timestamps |

In RAM OIDC role-based federation, an application obtains a **valid OIDC token** then calls **STS `AssumeRoleWithOIDC`** to retrieve temporary credentials. This avoids storing long-term Alibaba Cloud account AccessKeys inside applications.

~~~mermaid
sequenceDiagram
    autonumber
    participant App as App / CI
    participant IdP as OIDC IdP
    participant STS as Alibaba Cloud STS
    participant OSS as Alibaba Cloud OSS
    App->>IdP: Authenticate / request OIDC token
    IdP-->>App: OIDC token (iss, aud, sub, exp)
    App->>STS: AssumeRoleWithOIDC + RoleArn + OIDCToken
    STS->>STS: Verify issuer, audience, signature, trust policy
    STS-->>App: Temporary AccessKey ID/secret + SecurityToken
    App->>OSS: Call signed API using temporary credentials
    OSS-->>App: Only data within role policy scope
~~~

### 7.1 Register the OIDC IdP

In **RAM console → Integrations → SSO → Role-based SSO → OIDC → Create IdP**, configure:

- **Issuer URL:** HTTPS endpoint provided by the IdP, matching the `iss` claim; no query/fragment.
- **Client ID:** obtained from the app registered in the IdP and matching the token's `aud`.
- **Fingerprint/thumbprint:** CA certificate fingerprint used to verify HTTPS when fetching the IdP's public keys. Match against a value independently verified from a trusted source.
- **IdP Name:** unique name in the account; after creation obtain ARN `acs:ram::<account-id>:oidc-provider/<provider-name>`.
- **Earliest issuance time allowed:** rejects tokens issued too far in the past; configure per security requirements.

### 7.2 Create a role trusting the OIDC IdP

OIDC trust policies typically check `oidc:iss` and `oidc:aud`; `oidc:sub` can also be constrained when only a specific subject/workload should be authorized.

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "acs:ram::1234567890123456:oidc-provider/OrdersOidc"
      },
      "Action": "sts:AssumeRole",
      "Condition": {
        "StringEquals": {
          "oidc:iss": "https://idp.example.org",
          "oidc:aud": "orders-ci-client"
        }
      }
    }
  ]
}
~~~

`https://idp.example.org` and `orders-ci-client` are **fictional values**; in real deployment, take the exact issuer and client ID from your IdP rather than copying the example directly. If locking permissions down to one workload, add an `oidc:sub` condition with the verified real subject.

### 7.3 Exchange token and use credentials

The STS call uses these main parameters:

~~~text
API: AssumeRoleWithOIDC
OIDCProviderArn = <OIDC IdP ARN>
RoleArn         = <RAM role ARN>
OIDCToken       = <Actual OIDC token from IdP>
RoleSessionName = orders-ci-run-042
DurationSeconds = 3600
~~~

A valid response returns temporary account credentials:

~~~json
{
  "Credentials": {
    "AccessKeyId": "<temporary-id>",
    "AccessKeySecret": "<temporary-secret>",
    "SecurityToken": "<sts-security-token>",
    "Expiration": "<expiration-in-utc>"
  }
}
~~~

The response example above **omits other fields** and illustrates structure only; these are not real credentials. When calling OSS/ECS via the SDK, pass **all three components** `AccessKeyId`, `AccessKeySecret`, and `SecurityToken`, handle expiration, and request new tokens. **Never write tokens, assertions, AccessKeySecrets, or SecurityTokens to logs, commits, CI artifacts, or analytics systems.** Per STS documentation, default duration is typically 3,600 seconds and minimum is 900 seconds, though always bounded by role settings and token conditions.

## 8. CloudSSO, SCIM, and the multi-account challenge

If an organization uses **Alibaba Cloud Resource Directory** with multiple accounts separated by product, environment, or department, maintaining separate IdPs, roles, and mappings in each account can become complex. **CloudSSO** provides centralized management of users, groups, and access permissions across multiple accounts in a Resource Directory.

Distinguish two commonly conflated concepts:

- **SSO/federation**: authenticating and passing login authorization between an IdP and Alibaba Cloud.
- **SCIM provisioning**: synchronizing user and group lifecycles from an IdP into the CloudSSO directory; SCIM **does not replace** the SSO authentication mechanism itself.

Example: IT adds an engineer to group `platform-oncall` in the IdP, the system syncs the group to CloudSSO via SCIM, and an access policy links that group to the `prod` account through CloudSSO configuration. When an employee leaves the group or company, offboarding checks must cover the **IdP**, **directory sync**, **cloud authorization**, and **not-yet-expired temporary sessions**.

RAM role-based SSO remains suitable for direct federation cases or narrow permission needs; CloudSSO fits better when an enterprise wants to operate access governance **centrally across Resource Directory**. Deliberately pick one governance model to prevent duplicated permission groups and unclear sources of truth.

## 9. Security and long-term operations

1. **Enforce MFA and access conditions at the IdP.** Additional policies based on device, location, or risk can be added if supported by the IdP. This is where users authenticate before Alibaba Cloud accepts assertions/tokens.
2. **Least privilege.** Separate view-status, operational, and administrative roles. Verify both trust policies and permission policies; consider session policies to further narrow permissions when obtaining STS tokens.
3. **Use short-lived sessions with clear owners.** Set reasonable durations for roles/sessions. Ensure `RoleSessionName` traces back to staff or workloads, avoiding generic names like `admin`.
4. **Manage metadata/certificate changes.** When the IdP rotates its SAML signing certificate, update RAM metadata per the rollover schedule. For OIDC, manage issuer/JWKS/fingerprints and test token exchange before removing old fingerprints.
5. **Never log or distribute tokens.** SAML assertions and OIDC tokens are sensitive authentication proofs; although short-lived, they can still be abused within their validity window.
6. **Capture two-sided audit trails.** Track login/MFA at the IdP and Alibaba Cloud activity via ActionTrail; correlate account, role, `RoleSessionName`, request ID, and UTC timestamp.
7. **Manage personnel lifecycle.** When changing teams, leaving, or revoking access, update mappings/roles, sync groups (if using CloudSSO), disable creation of new sessions, and review still-active sessions.
8. **Document recovery procedures.** Maintain controlled emergency administrative access procedures to handle IdP outages, metadata errors, domain changes, or lost signing keys; test periodically within permitted bounds.

**Threats to remember:** attackers can exploit overly broad role permissions, leaked tokens, wrong group mappings, unconstrained audiences, or stale metadata after IdP certificate rotation. MFA reduces only part of the risk; least privilege, short-lived tokens, and traceability remain essential.

## 10. Common errors and troubleshooting sequence

| Symptom | Check first | Resolution |
| --- | --- | --- |
| Alibaba Cloud app does not appear in IdP portal | Whether user/group has been assigned the app | Fix assignment in IdP; retry with test account |
| SAML reports invalid signature | Signing certificate in IdP metadata, rotation schedule | Download fresh IdP metadata, update in RAM per workflow |
| SAML reports wrong audience or recipient | SP Entity ID, ACS URL, `saml:recipient` | Import right SP metadata, verify right SSO mode |
| `Role attribute error` | Missing `Role` attribute, wrong ARN, reversed role/IdP ARN order | Fix claim `<role-arn>,<idp-arn>`; verify names and account |
| `InvalidParameter.RoleSessionName` | Claim is empty or invalid | Map a valid 2–64 character attribute that is always present |
| SAML login succeeds yet no resources are visible | Role policy lacks permissions, wrong account/region | Check actual role, access policy, scope, and region |
| User-based SSO cannot find RAM user | `NameID`/UPN or logon suffix differs | Check exact mapping, RAM user existence, and suffix |
| `AssumeRoleWithOIDC` fails | `iss`, `aud`, `sub`, fingerprint, token expiry, role trust | Inspect each field and condition with a test token; never share raw tokens |
| API receives 403 after obtaining STS | Role lacks permission or policy grants another resource | Check action/resource in permission policy and session policy |
| After certificate change, some users cannot log in | IdP rotated keys while RAM still holds old metadata/fingerprint | Synchronize configuration on both sides and test during transition |

Effective diagnostic sequence:

~~~text
1. Did the user or workload authenticate successfully at the IdP?
2. Did the IdP issue a SAML assertion / OIDC token for the right application?
3. Are issuer, signature, audience, recipient, and validity window valid?
4. Do the IdP ARN and RAM role exist in the right Alibaba Cloud account?
5. Does the trust policy allow that IdP/token to assume the role?
6. Did STS or SSO create a session successfully?
7. Do the role permission policy and session policy permit the specific API?
8. Are account, region, resource ID, endpoint, and network path right?
~~~

If failure occurs at steps 3–5, do not yet expand permissions on ECS/OSS: the issue still lies in **authentication/trust**. Only when SSO/STS succeeds while the API is denied should you investigate **authorization** and resource context.

## 11. Comprehensive hands-on exercise

**Requirements:** the `platform-oncall` team needs to log into the Alibaba Cloud console to inspect ECS status of the orders system. The project's deployment pipeline needs **read-only access to a set of OSS objects** via STS without storing long-term AccessKeys.

1. **SAML design:** draw the flow IdP → Alibaba Cloud SAML SP → RAM role → ECS; state how to restrict employee groups, session names, and test that users outside the group are denied.
2. **Trust policy design:** draft a RAM role trusting only the enterprise SAML IdP, with the right `saml:recipient` condition; separate the ECS read permission policy.
3. **OIDC design:** identify issuer, client ID, CI workload subject, OIDC provider ARN, and role ARN; explain how to call `AssumeRoleWithOIDC` and use temporary credentials to call OSS.
4. **Denial testing:** prepare two invalid requests: an OIDC token with the wrong `aud` and a SAML user not granted the role. Explain which protection layer denies each and which logs to inspect.
5. **Permission lifecycle:** describe how to revoke permissions when an engineer leaves the team, how to handle unexpired sessions, and how admins respond when the IdP rotates signing keys.
6. **Multi-account governance:** assuming `dev`, `staging`, and `prod` exist in Resource Directory, propose when to migrate to CloudSSO and which groups get access to each account.

**Pass criteria:** learners can distinguish the source identity from cloud-granted permissions, apply SAML/OIDC accurately by scenario, configure controlled IdP trust, avoid long-term credentials, and demonstrate both **permitted** and **denied** outcomes.

## 12. Official reference documentation

- [RAM — What is SSO?](https://www.alibabacloud.com/help/en/ram/sso-overview) — user-based and role-based SSO methods.
- [RAM — Overview of role-based SAML SSO](https://www.alibabacloud.com/help/en/ram/overview-of-role-based-sso) — console/API access flows.
- [RAM — Configure SAML on Alibaba Cloud (as SP)](https://www.alibabacloud.com/help/en/ram/configure-the-saml-settings-of-alibaba-cloud-for-role-based-sso) — registering SAML IdPs.
- [RAM — Configure Alibaba Cloud as a trusted SP](https://www.alibabacloud.com/help/en/ram/configure-alibaba-cloud-as-a-trusted-sp-for-role-based-sso) — SP metadata, Entity ID, ACS.
- [RAM — SAML assertion elements for role-based SSO](https://www.alibabacloud.com/help/en/ram/saml-response-for-role-based-sso) — `Role`, `RoleSessionName`, and `SessionDuration` claims.
- [RAM — Create a RAM role for a trusted identity provider](https://www.alibabacloud.com/help/en/ram/user-guide/create-a-ram-role-for-a-trusted-idp) — SAML/OIDC trust policies.
- [RAM — Quick start: Configure SSO with an enterprise IdP](https://www.alibabacloud.com/help/en/ram/product-overview/quick-start-configure-sso-for-enterprise-idp) — Microsoft Entra ID example.
- [RAM — Overview of user-based SSO](https://www.alibabacloud.com/help/en/ram/overview-of-user-based-sso) and [Configure SAML for user-based SSO](https://www.alibabacloud.com/help/en/ram/configure-alibaba-cloud-saml-settings-for-role-based-sso) — RAM user mapping and configuration scope.
- [RAM — Overview of role-based OIDC SSO](https://www.alibabacloud.com/help/en/ram/overview-of-oidc-based-sso), [Manage OIDC IdPs](https://www.alibabacloud.com/help/en/ram/manage-an-oidc-idp), and [AssumeRoleWithOIDC](https://www.alibabacloud.com/help/en/ram/developer-reference/api-sts-2015-04-01-assumerolewithoidc).
- [RAM — Single sign-on FAQ](https://www.alibabacloud.com/help/en/ram/support/faq-about-sso) — common errors and configuration checks.
- [CloudSSO — What is CloudSSO?](https://www.alibabacloud.com/help/en/cloudsso/product-overview/what-is-cloudsso) — centralized management and SCIM synchronization.
