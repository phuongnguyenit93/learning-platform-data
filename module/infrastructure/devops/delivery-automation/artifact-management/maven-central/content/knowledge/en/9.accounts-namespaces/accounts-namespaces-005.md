# Distinguishing Organization Management Permissions from Namespace Publishing Permissions

In the Central Publisher Portal, someone can be a member of an organization yet not necessarily be permitted to release every library of that organization. Conversely, someone granted permission to publish to a namespace can release artifacts within that assigned scope without needing permission to manage members or view audit logs.

To operate a Maven Central publishing team safely, three layers must be distinguished: **user account** identifies who is acting; **organization** manages members and administrative roles; **namespace** defines the groupId scope a user is allowed to publish to. The Portal uses these layers together with a user token to authenticate upload requests and verify publishing permissions.

This lesson belongs to the **Accounts and Namespaces** chapter of the JVM library lifecycle management service. The focus is distinguishing organization management permissions from namespace publishing permissions, from account registration and namespace verification through granting member permissions, configuring CI/CD, and troubleshooting access errors.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish Central Portal account, organization, namespace, groupId, and GAV.
2. Explain why creating an account or being invited to an organization does not automatically permit publishing to every groupId.
3. Compare Admin and Member permissions in Organization Management.
4. Determine publishing scope from granted namespace permissions and parent/child namespace relationships.
5. Describe the namespace verification workflow via DNS TXT or source code hosting services.
6. Grant namespace permissions to the right members and control invitations, role changes, suspensions, and audit logs.
7. Generate Portal user tokens for CI/CD and distinguish authentication tokens from publishing permissions and artifact signing keys.
8. Diagnose errors caused by wrong accounts, missing organization permissions, missing namespace permissions, or invalid tokens.

## 2. Four concepts to separate

| Concept | Question answered | Example |
| --- | --- | --- |
| **User account** | Who signs in to the Central Publisher Portal? | A user signing in with GitHub, Google, or username/password |
| **Organization** | Which team/company manages members and namespaces? | `acme-platform` |
| **Namespace** | Under which groupId prefix can the user publish? | `com.acme.platform` |
| **GAV** | Which specific artifact is declared and downloaded? | `com.acme.platform:telemetry-core:1.4.0` |

One organization can own multiple namespaces. A namespace is the identification and authorization scope for artifacts on Maven Central. GAV consists of `groupId`, `artifactId`, and `version` to identify a specific component. `groupId` usually starts with a namespace that the publisher has been granted permission for.

```mermaid
flowchart TD
    U["User account<br/>Login identity"]
    O["Organization<br/>Member management group"]
    N1["Namespace A<br/>com.acme.platform"]
    N2["Namespace B<br/>com.acme.payments"]
    G["groupId: com.acme.platform.telemetry"]
    GAV["GAV:<br/>com.acme.platform.telemetry:core:1.4.0"]
    U -->|"Admin / Member"| O
    O -->|"owns, manages permissions"| N1
    O -->|"owns, manages permissions"| N2
    N1 -->|"prefix of"| G
    G --> GAV
```

**Key point:** Organization Admin is an organization management role; actual publishing permissions are determined per namespace. Member users can only publish to namespaces they have been granted permission for. An account may sign in successfully yet still be denied publishing if the groupId's namespace has not been verified or granted to that account. [Sonatype — Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/)

In some namespace screens/documentation, namespace-level permission is called **publisher permission**. This is permission to publish within the namespace scope. It is not synonymous with the organization's **Admin** or **Member** role: Admin/Member governs organization administration, whereas publisher permission defines the groupId scope allowed to be published.

## 3. A login account is not a namespace

### 3.1. Creating a Central Publisher Portal account

Publishers start at the [Central Publisher Portal](https://central.sonatype.com/). The Portal supports signing in via Google, GitHub, or username/password. Use a valid email address the user can access to complete registration and receive support when needed.

A login account represents **a user identity**. It does not by itself prove that the person represents every company, project, or domain they want to publish artifacts for. Signing in with GitHub also does not mean having permission to release under every GitHub namespace or GitHub organization the user belongs to.

One person may have multiple accounts across different login providers, such as a Google account and a GitHub account using the same email. When checking permissions, verify the exact account/authentication provider that was invited and granted namespace access. Matching emails should not be treated as proof that all identities share merged permissions.

### 3.2. Creating an organization and linking namespaces

An organization represents a company, project team, or publishing community. It holds:

- The organization's display name.
- Member list and Admin/Member roles.
- Verified namespaces linked to the organization.
- Audit trail recording administrative and namespace activities.

When a user creates a new namespace, the Central Portal maps the namespace to an existing organization of the same name if one exists. If no matching organization exists, the Portal creates a new organization and makes the creator an Admin. If someone does not belong to any namespace yet, they cannot join an organization on their own; an organization Admin must invite them. [Sonatype — Register to Publish via Central Portal](https://central.sonatype.org/register/central-portal/)

### 3.3. A namespace is a publishing scope

A namespace is the top-level identifier of artifacts on Central, usually based on a verified domain or code hosting service account. A namespace governs **who is permitted to publish** within that scope.

For example, the Acme organization owns namespace `com.acme.platform`. An artifact may have GAV:

```text
com.acme.platform:telemetry-core:1.4.0
```

If a member is only granted permission on `com.acme.platform`, they do not automatically have permission to publish to `com.acme.payments` if that namespace is not within the granted scope. Having organization membership does not mean being able to publish to every namespace in the organization.

## 4. Namespace and groupId have a prefix relationship

In Central documentation, namespace and groupId are related yet are not synonyms in every context:

- `groupId` is a field in GAV that Maven uses to locate artifacts.
- Namespace is the publisher permission scope verified and granted on Central.
- Namespace is usually a **prefix** of groupId.

If a publisher is granted permission for namespace `com.acme`, they can publish groupId `com.acme` and child groupIds such as `com.acme.platform`, `com.acme.payments.telemetry`. If a publisher is only granted `com.acme.platform`, they cannot publish to `com.acme` or `com.acme.payments`.

```mermaid
flowchart TD
    P["com.acme<br/>Parent namespace"]
    C1["com.acme.platform<br/>Child namespace"]
    C2["com.acme.payments<br/>Child namespace"]
    G1["com.acme.platform.telemetry"]
    G2["com.acme.payments.billing"]
    P --> C1
    P --> C2
    C1 --> G1
    C2 --> G2
```

Scope rules:

| Granted permission | Can publish | Cannot publish |
| --- | --- | --- |
| `com.acme` | `com.acme` and any groupId starting with `com.acme.` | Namespaces without this prefix, e.g. `org.acme` |
| `com.acme.platform` | `com.acme.platform`, `com.acme.platform.telemetry` | `com.acme`, `com.acme.payments` |
| `com.acme.payments` | `com.acme.payments` and its child namespaces | `com.acme.platform` |

Parent/child namespaces can be organized into a **namespace family** to implement complex permission models. Someone granted permission on a parent namespace has implicit permission on child namespaces. Someone with permission only on a child namespace cannot escalate upward to the parent namespace. Most small teams can use a single namespace; families are useful when subgroups need independent release boundaries. [Sonatype — groupId and namespace](https://central.sonatype.org/faq/namespaces-vs-groupids/)


## 5. Verifying namespace ownership

Before granting publish permissions, Central requires publishers to prove they control the corresponding domain or source code hosting account. This limits someone impersonating an organization to publish artifacts under that organization's name.

### 5.1. Choosing a namespace by domain

If an organization controls domain `example.com`, it can use a namespace starting with `com.example`, such as `com.example.platform` or `com.example.analytics`.

Some examples:

| Controlled domain | Suggested namespace |
| --- | --- |
| `example.com` | `com.example` |
| `platform.example.com` | `com.example.platform` |
| `springframework.org` | `org.springframework` |
| `my-domain.com` | `com.my-domain` |

Reverse the domain accurately into a groupId. Hyphens in domain names can appear in groupIds; groupIds are not required to match Java package names. Do not invent a namespace after a brand name if the organization does not control the corresponding domain or source account.

### 5.2. Verifying with DNS TXT

Basic workflow:

1. Sign in to the Portal and open the namespaces section from the account menu.
2. Select **Add Namespace**, enter the intended namespace.
3. The Portal creates a request in **Unverified** status and issues a Verification Key.
4. Copy the key, add a DNS TXT record on the exact domain required by the Portal.
5. Wait for DNS to update and verify the record is queryable.
6. Only after the record is ready, confirm **Verify Namespace** in the Portal.
7. Monitor the status changing to **Verification Pending**, then **Verified**.

For example, namespace `com.example` is verified on domain `example.com`. The system checks the TXT record on the exact domain `example.com`, not `com.example.com` or an arbitrary subdomain. Placing the record on the wrong domain or clicking Verify before the record exists can delay the process because NXDOMAIN results get cached. [Sonatype — Register a Namespace](https://central.sonatype.org/register/namespace/)

### 5.3. Verifying via source code hosting services

For personal namespaces based on source code hosting services, the Portal supports forms such as:

| Service | Personal namespace |
| --- | --- |
| GitHub | `io.github.myusername` |
| GitLab | `io.gitlab.myusername` |
| Gitee | `io.gitee.myusername` |
| Bitbucket | `io.bitbucket.myusername` |

The Portal issues a Verification Key. The user creates a **public, temporary** repository named identically to the key per instructions, e.g. `gitlab.com/myusername/verification-key`. Once verification completes, this empty repository can be deleted.

For GitHub, if registering on the Portal with that exact GitHub account, Sonatype in many cases automatically verifies and grants permissions for namespace `io.github.<username>`. This automatic mechanism is based on the personal GitHub username used to sign in; do not extrapolate it to a GitHub organization's namespace. [Sonatype — Register a Namespace](https://central.sonatype.org/register/namespace/)

### 5.4. Namespace statuses and handling

| Status | Meaning | Action |
| --- | --- | --- |
| `Unverified` | Request created yet ownership proof not provided | Add TXT record or verification key repository |
| `Verification Pending` | Verification request submitted | Wait for Portal check, view history if delayed |
| `Verified` | Namespace verified | Check organization and member permissions before publishing |
| Request error or namespace already exists | May be wrong domain, wrong account, or namespace already managed by another publisher/legacy flow | Check account, inspect View History, and contact Central Support when needed |

If the DNS record is right yet status does not change after several hours, save the namespace, Verification Key, configured domain, screenshots or DNS lookup logs, and contact Central Support. Do not create multiple similar namespaces to bypass a verification error.

## 6. Organization Admin vs. Member: administrative rights differ from publish rights

Organization Management currently has two main member roles: **Admin** and **Member**. These roles govern organization management; a Member's publish rights remain scoped to granted namespaces.

| Capability | Organization Admin | Organization Member |
| --- | --- | --- |
| View organizations they belong to | Yes | Yes |
| Invite members | Yes | No |
| Promote Member to Admin | Yes, subject to safeguard conditions | No |
| Remove, suspend, or reinstate members | Yes, subject to safeguard conditions | No |
| Manage namespaces and namespace permissions | Yes | No |
| View organization audit log | Yes | No |
| Publish artifacts | Has access to all namespaces in the organization | Only granted namespaces |

Admins automatically have access to all namespaces belonging to the organization, and that access cannot be revoked individually. Members can only publish to namespaces granted by an Admin. This is the central difference between organization management rights and publishing rights. [Sonatype — Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/)

### 6.1. Admin rights

An Admin can:

- Invite, remove, suspend, and reinstate members.
- Change member roles per policy.
- Claim verified namespaces for the organization.
- Grant or revoke namespace permissions for individual Members.
- View the audit log of activities within the organization.

A newly appointed Admin has a **30-day probation**. During this period, the Admin cannot yet remove members, promote another member to Admin, or suspend/reinstate members. They can still invite members, manage namespaces, grant permissions, view audit logs, and initiate namespace claims.

Sensitive administrative actions require entering a reason. An Admin cannot remove, suspend, or modify permissions of another Admin; the last Admin also cannot leave or be removed from the organization. These mechanisms reduce the risk of one person accidentally locking out the entire team. [Sonatype — Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/)

### 6.2. Member rights

Members join an organization to perform assigned release work. Members can publish to granted namespaces yet lack permission to manage members or view audit logs.

A Member might be granted:

- `com.acme.platform` to release platform modules.
- `com.acme.platform.telemetry` if the organization separates a sub-namespace for the telemetry team.
- No permission on `com.acme.payments` if the payments team has not granted it.

Members cannot escalate their own permissions by changing `groupId` in the POM. The Portal checks the artifact's groupId against the namespace access of the authenticated account.

### 6.3. Do not confuse organization Admin with artifact author

The person authoring artifacts in Git or maintaining source code is not automatically an Organization Admin. Conversely, an organization Admin does not necessarily write code. Organization roles separate administrative responsibilities; namespace permissions authorize publishing; code review workflows and repository merge rights are another control layer managed by the organization.


## 7. Granting publish permissions to members per namespace

Suppose organization `acme-platform` has two verified namespaces:

- `com.acme.platform`: core libraries, telemetry, and build tools.
- `com.acme.payments`: payment integration libraries.

There are three members:

| Member | Role | Namespace needed to publish |
| --- | --- | --- |
| Alice | Admin | All namespaces in the organization |
| Binh | Member | `com.acme.platform` |
| Chi | Member | `com.acme.payments` |

Alice has permission to manage the organization. Binh cannot publish to `com.acme.payments`; Chi cannot publish to `com.acme.platform`. If publishing to the other namespace is needed, the Admin grants the specific permission.

### 7.1. Inviting users into the organization

In the Portal, an Admin follows this flow:

1. Open **Publish → Organizations**.
2. Select the organization.
3. Go to the **Members** tab and select **Invite Members**.
4. Enter the invitee's email.
5. Send the invitation and wait for them to accept in their Portal account.

Note: inviting in Organization Management **does not send an email notification**. The invitee needs to open the Organizations tab in their own Portal account to view and accept the invitation. A pending invitation expires after **7 days** if unaccepted; the Admin needs to resend if it expires. [Sonatype — Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/)

### 7.2. Granting namespace permissions to a Member

An Admin has two ways:

- Open the **Namespaces** tab, select a namespace, and **Edit Members** to add or remove multiple people.
- Open the **Members** tab, select an action on a member, then **Edit Namespace Permissions** to grant or revoke one or more namespaces.

After making changes, recheck the namespace's member list. Admins have access to all namespaces in the organization so they do not need individual namespace grants. Members must be assigned specific namespaces to gain publishing permission. [Sonatype — Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/)

### 7.3. Suspending and removing members

When a member leaves the company or no longer holds release responsibilities:

- **Suspend**: temporary suspension. The user cannot access the organization or publish to the organization's namespaces during suspension; can be reinstated.
- **Remove**: permanent removal from the organization. If needed back, an Admin must reinvite.
- **Revoke namespace permission**: revoke publishing permission on a specific namespace when the user still needs to stay in the organization for other work.

Choose the action matching the exact scope to revoke. If only blocking publishing to the payments namespace is needed, revoking namespace permission is narrower than suspending the entire member. Admin actions are recorded in the audit log with reasons. [Sonatype — Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/)

## 8. Generating a Portal user token: authentication does not replace authorization

Once an account has namespace permissions, the publisher needs to authenticate with the Central Publisher Portal to upload artifacts. Central Portal requires a **user token** for the publishing workflow.

Generating a token:

1. Sign in to the Central Publisher Portal using the exact account with publish permissions.
2. Open [User Tokens](https://central.sonatype.com/usertoken).
3. Select **Generate User Token**.
4. Set an identifying name and expiration period.
5. Save the username/password displayed by the Portal at token creation time.
6. Put the token into the CI/CD secret manager or appropriate Maven configuration.

A token cannot be viewed again after closing the creation dialog. If lost, expired, or suspected of exposure, generate a replacement token per the team's credential management workflow. [Sonatype — Generating a Portal Token](https://central.sonatype.org/publish/generate-portal-token/)

### 8.1. Three elements not to confuse

| Element | What does it prove/permit? | Does not replace |
| --- | --- | --- |
| User account | Login identity on the Portal | Does not prove permissions for every namespace |
| Namespace permission | Which namespace scope the account can publish groupIds under | Does not supply credentials for API login |
| Portal user token | Authenticates the user's publish request | Does not automatically grant namespace permissions |
| OpenPGP private key | Signs artifacts so recipients can verify signatures | Does not authenticate the Portal account and does not grant publish permissions |

A valid token belonging to an account without permissions on the groupId can still be rejected. An account with namespace permissions whose pipeline uses a wrong or expired token also cannot upload. An OpenPGP signature is a separate layer of origin proof, not a substitute for a token.

### 8.2. Configuring tokens for CI/CD

With the Maven Central Publishing Maven Plugin, credentials are referenced by server ID in `settings.xml`. Illustrative example:

```xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>PORTAL_TOKEN_USERNAME</username>
      <password>PORTAL_TOKEN_PASSWORD</password>
    </server>
  </servers>
</settings>
```

The POM plugin must reference the exact server ID, e.g. `publishingServerId=central`. In CI, values are injected from secret variables and not committed to the repository. Do not put tokens in POMs, workflow logs, command lines that may be logged, or public documentation.

Least privilege principles:

- Create publishing accounts/identities according to organizational policy.
- Grant only the namespaces that the pipeline needs to release.
- Use separate tokens per pipeline or environment if the workflow supports it.
- Set expiration and maintain a token rotation schedule.
- Revoke namespace permissions when a pipeline is no longer responsible for releasing.
- Do not share personal tokens across multiple members.

## 9. Permission flow from account to release

```mermaid
flowchart TD
    A["Sign in to Portal<br/>User account"] --> B["Create/select namespace"]
    B --> C["Verify ownership<br/>DNS TXT or hosting account"]
    C --> D["Namespace Verified"]
    D --> E["Namespace linked to Organization"]
    E --> F{"Role and permissions?"}
    F -->|"Admin"| G["Manage organization<br/>and access all namespaces"]
    F -->|"Member"| H["Granted specific namespaces by Admin"]
    G --> I["Generate Portal user token"]
    H --> I
    I --> J["CI/CD authenticates and uploads bundle"]
    J --> K["Portal checks groupId permissions"]
    K --> L["Validation"]
    L --> M["Publish"]
```

This is the conceptual flow; a personal GitHub namespace may be automatically verified upon registering with GitHub, and some legacy namespaces may already be migrated. Regardless of which verification path is used, the pipeline still needs a valid token and publish permissions matching the namespace.

## 10. Common error scenarios

| Symptom | Possible cause | Check guidance |
| --- | --- | --- |
| Can sign in yet cannot publish | Namespace not Verified yet or account lacks namespace permission | Check namespace status and Edit Members |
| Token is valid yet Portal rejects groupId | User not granted matching namespace or groupId is outside prefix | Cross-check groupId with namespace access |
| Member joined organization yet still gets 403 | Membership does not grant permission to all namespaces automatically | Admin grants necessary namespace permission |
| Has permission for `com.acme.platform` yet publishing `com.acme.payments` fails | Two namespaces are separate branches | Grant payments permission if part of responsibilities |
| Member does not see Organizations tab | Not invited yet, not accepted yet, or not granted Organization Management access | Check invitation and contact Central Support if tab is absent |
| New Admin cannot remove members | Within 30-day probation or action restricted by safeguards | Check Admin status and safeguard policies |
| Invitation not received | Portal does not send automatic email in this flow or invitation expired | Invitee checks Organizations tab; reinvite after expiration |
| DNS namespace not verified | TXT record on wrong domain or not propagated yet | Check exact domain requested by Portal and DNS lookup |
| GitHub organization namespace not auto-granted | Auto-provisioning supports only personal GitHub username used to sign in | Use a namespace/domain with an appropriate verification process or contact support |
| Legacy OSSRH namespace missing | Signed in to wrong account or namespace not yet visible after migration | Try the exact historical publisher account, check namespaces, and contact Central Support |
| Upload returns 401 | Wrong, expired, or revoked credential/token | Regenerate/check token and secret mapping |
| Upload returns 403 | Authenticated account is not permitted to publish that groupId or deployment rejected by policy | Check namespace prefix, member permission, account status, and Portal message |

Do not diagnose errors solely from HTTP status codes. Read the Portal's detailed error message and determine whether the failure occurred at authentication, authorization, namespace validation, or component validation.

### 10.1. Organization does not appear in the Portal

If the Organizations tab or expected organization is not visible:

1. Check the account and authentication provider in use.
2. Confirm an Admin invited you and you accepted the invitation.
3. Confirm the organization has Organization Management access.
4. If the organization or tab does not appear despite using the right account, contact Central Support for Organization Management access assistance.

Sonatype documentation notes that not every account has Organization Management enabled by default; if the organization/tab is missing, contact Central Support for assistance. [Sonatype — Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/)

### 10.2. Legacy OSSRH namespaces

OSSRH reached end-of-life on 30/06/2025; OSSRH namespaces were migrated to the Central Publisher Portal. If an old namespace is missing, first verify you are signing in with the exact publisher account used previously. Do not register another namespace on the same domain as a replacement. If the namespace is still missing, contact Central Support to inspect historical publish permissions. [Sonatype — OSSRH Sunset](https://central.sonatype.org/publish/publish-manual/)


## 11. Practice exercise: assigning permissions for an organization publishing multiple libraries

**Context:** Company Acme has organization `acme-platform` and three verified namespaces:

- `com.acme.platform`: platform SDK.
- `com.acme.payments`: payments library.
- `com.acme.analytics`: analytics library.

The team has four people:

| User | Work | Intended permissions |
| --- | --- | --- |
| Alice | Administer publishers, invite members, manage namespaces | Organization Admin |
| Binh | Release platform SDK | Member + `com.acme.platform` |
| Chi | Release payments SDK | Member + `com.acme.payments` |
| Dung | Release analytics modules | Member + `com.acme.analytics` |

**Requirements:**

1. Explain why Binh can sign in to the Portal yet cannot publish `com.acme.payments:payment-client:1.0.0`.
2. Binh is granted permission for `com.acme.platform`. Can he publish `com.acme.platform.telemetry:core:1.0.0`? Why?
3. If Binh needs to release a payments module during a support window, how should Alice grant permission and revoke it afterward?
4. If Alice appoints a new Admin, which actions are restricted during the 30-day probation?
5. Binh generates a Portal user token and stores it in a GitHub Actions secret. Does this token automatically grant permission for `com.acme.payments`?
6. If `com.acme.analytics` has a child namespace `com.acme.analytics.export`, can someone granted the parent namespace publish the child groupId?
7. If namespace `com.acme.payments` is not yet Verified, can Alice grant Member permission to publish immediately?
8. If CI returns 403, which layers of information need to be checked before rotating credentials?

**Suggested answers:**

| Question | Analysis |
| --- | --- |
| 1 | Binh is only granted platform permission; the payments groupId does not fall under the platform prefix. |
| 2 | Yes. Parent namespace `com.acme.platform` permits child groupIds starting with that prefix. |
| 3 | Alice temporarily grants payments namespace permission to Binh, then revokes it after the release; if long-term administration is needed, assign an appropriate role. |
| 4 | The new Admin cannot remove members, promote a Member to Admin, or suspend/reinstate members for 30 days; they can still invite people, manage namespaces, and grant permissions. |
| 5 | No. The token only authenticates Binh; namespace permissions still determine which groupIds Binh may publish. |
| 6 | Yes. Permissions on a parent namespace cover child namespaces. |
| 7 | No. The namespace must be verified first; membership does not substitute for ownership verification. |
| 8 | Check the exact account/token, Verified namespace, user's namespace permissions, groupId prefix, Member status, and Portal error message. |

**Extended practice exercise:** Create a permissions matrix for a real project's organization (do not include tokens or secrets in the exercise). Pick one Admin and at least two Members. Assign namespaces by responsibility, predict which GAVs each person can publish, then check in the Portal or simulate with a matrix. Write a permission revocation procedure for when a user leaves the team.

## 12. Checklist before allowing CI/CD to publish

- [ ] Portal account belongs to the exact person/identity responsible for releasing.
- [ ] Namespace is Verified and linked to the right organization.
- [ ] User's organization role is confirmed.
- [ ] Member has been granted the exact namespace permission; no broader permissions than needed.
- [ ] POM's groupId falls within the permitted namespace prefix.
- [ ] Token is created by the right user with publish permissions and is not expired.
- [ ] Token is stored in a secret manager, never committed or printed in logs.
- [ ] OpenPGP private key is managed separately from the Portal token.
- [ ] Pipeline publishes only from controlled branches/tags with an audit trail.
- [ ] Procedures for permission revocation, user suspension, and token rotation are defined.
- [ ] A test upload passed validation before public release.

## 13. Official references

- [Sonatype — Register a Namespace](https://central.sonatype.org/register/namespace/): choosing namespaces, DNS TXT verification, source code hosting services, and GitHub personal namespaces.
- [Sonatype — Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/): Admin/Member roles, inviting members, namespace permissions, audit logs, and admin safeguards.
- [Sonatype — Register to Publish via Central Portal](https://central.sonatype.org/register/central-portal/): creating accounts, creating namespaces, and linking organizations.
- [Sonatype — What is the difference between a groupId and a namespace?](https://central.sonatype.org/faq/namespaces-vs-groupids/): groupId/namespace prefix relationship and parent/child namespace families.
- [Sonatype — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): creating user tokens, naming, and expiration.
- [Sonatype — OSSRH Sunset](https://central.sonatype.org/publish/publish-manual/): transitioning OSSRH accounts/namespaces to Central Publisher Portal.

Interfaces and permissions may vary by Central Publisher Portal version and the account's Organization Management status. In real operations, verify against current Portal screens and Sonatype documentation before granting permissions or changing administrators.
