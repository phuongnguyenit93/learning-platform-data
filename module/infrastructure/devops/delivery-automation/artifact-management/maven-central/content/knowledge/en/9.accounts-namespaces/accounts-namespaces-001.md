# Registering on Central Publisher Portal and Establishing Publisher Identity

## 1. Why must identity be established before publishing?

Maven Central is a public artifact distribution repository. When a library is published under coordinates such as:

~~~text
com.example.libs:slugify-core:1.2.0
~~~

users need to trust that the component truly comes from the project or organization owning the `com.example` namespace. If anyone could publish under a groupId bearing another organization's name, users could accidentally download spoofed or untrusted-origin libraries.

Sonatype's **Central Publisher Portal** solves this problem by combining publisher accounts, namespace verification, and publishing permissions. Before submitting artifacts, a publisher needs to clarify five layers of identity and permissions:

1. **User account:** personal account used to sign in to the Central Portal.
2. **Namespace:** verified namespace defining the groupId scope a publisher is allowed to publish to.
3. **Organization:** group/company owning one or more namespaces, managing members and access rights.
4. **User token:** credentials for build machines/CI to call the publishing service.
5. **GPG/PGP signing key:** artifact signing key, enabling consumers to verify file signatures.

These layers are related yet do not substitute for one another. Signing in to the Portal does not automatically grant permission to publish to every groupId; having a user token does not prove domain ownership; and a GPG signature does not replace namespace verification.

~~~mermaid
flowchart TD
    PERSON["Publisher"] --> ACCOUNT["Central Portal account"]
    ACCOUNT --> ORG["Organization"]
    ORG --> NAMESPACE["Verified namespace"]
    NAMESPACE --> GROUP["Allowed groupId to publish"]
    ACCOUNT --> TOKEN["User token"]
    TOKEN --> CI["Maven / Gradle / CI"]
    CI --> UPLOAD["Upload bundle"]
    KEY["GPG private key"] --> SIGN["Sign artifacts"]
    SIGN --> UPLOAD
    GROUP --> UPLOAD
    UPLOAD --> CENTRAL["Maven Central"]
~~~

## 2. Distinguish account, organization, namespace, groupId, and token

| Component | Question answered | Role |
| --- | --- | --- |
| Portal account | Who is signing in? | User identity and contact address |
| Organization | Which group manages publishers? | Member administration, namespace permissions, and audit trail |
| Namespace | Which identifier scope has been verified? | Publishing permission boundary and trust signal for consumers |
| groupId | How is the artifact identified in Maven? | The G component of GAV |
| User token | What do build tools use to authenticate uploads? | Credentials used by the publishing API/plugin |
| GPG/PGP key | Who signs artifact contents? | Generates and verifies file signatures |

Example:

~~~text
Verified namespace: com.example
Artifact:
  groupId:    com.example.libs
  artifactId: slugify-core
  version:    1.2.0
GAV:
  com.example.libs:slugify-core:1.2.0
~~~

A namespace is a boundary of publisher permissions. `groupId` is part of an artifact's coordinates. A parent namespace such as `com.example` can cover child namespaces like `com.example.libs`; Sonatype describes namespace families in a parent/child relationship where permissions on a parent namespace include child namespaces.

Therefore, you should not assume every Java package string is an authorized namespace. Package names in source code can differ from the groupId; what matters is the verified namespace and corresponding publishing permissions in the Portal.

## 3. Creating a Central Publisher Portal account

### 3.1. Registering an account

Open the [Central Publisher Portal](https://central.sonatype.com/) and select **Sign In**. The Portal currently supports:

- Sign in with Google.
- Sign in with GitHub.
- Create an account with username and password.

When registering, provide a valid email address you can access. Sonatype needs this address to complete verification and contact you regarding account/publishing support requests.

Notes when choosing an account:

- For personal projects, you can use a personal account linked to GitHub or an email you manage.
- For company libraries, align on who administers the namespace and use an organization to assign publisher permissions.
- Use individual accounts with clear identities for each member rather than sharing one login password across the whole team. Organizations support membership and audit logs to track actions.
- Use an email that can be maintained long term; losing access to the email or account can make recovering publisher access harder.

Per Portal documentation, usernames cannot be changed after creation. If you need to change a username, you must create another account and reconfigure access permissions. Changing full name/email may require contacting Central Support depending on the initial registration method.

### 3.2. Verifying email and preserving access

Complete the verification step required by the Portal. Ensure the email can receive messages long term, rather than using a temporary address of an employee who is about to leave the project.

The account email is also a channel for submitting support requests. If the organization changes personnel or email domains, plan permission transfers within the organization and namespace before the old account loses login access.

### 3.3. Login account differs from the project's GitHub account

Signing in to the Portal with GitHub can help create the personal namespace `io.github.<username>`. This mechanism is based on the GitHub username used to sign in; it **does not automatically create the `io.github.<organization>` namespace** for any GitHub organization.

If the project belongs to an organization, identify the company domain or an organization namespace that is verified and properly governed. Do not infer publishing permission merely because you are a collaborator on a GitHub repository.

## 4. Choosing a namespace suited to the project

### 4.1. DNS domain-based namespace

The common approach for organizations is reversing a domain controlled by the organization.

| Controlled domain | Common namespace |
| --- | --- |
| `example.com` | `com.example` |
| `acme.dev` | `dev.acme` |
| `springframework.org` | `org.springframework` |
| `my-domain.com` | `com.my-domain` |

If a company controls `example.com`, it can choose the `com.example` namespace and organize libraries under child groupIds such as `com.example.platform` or `com.example.security`.

Some rules:

- The domain must be controlled by an authorized individual/organization.
- The namespace reverses the domain in exact order; do not add unrelated subdomains yourself.
- Hyphens in groupIds are accepted, even when they do not fit Java package naming.
- The namespace should reflect the long-term owner of the library, not depend on short-lived product names.
- Before choosing, check whether the namespace is already registered or belongs to another publisher.

Do not pick another brand/organization's namespace just because that name appears available or suitable. A namespace both identifies and establishes trust in the publishing origin.

### 4.2. Namespace based on a personal code hosting account

Sonatype supports certain namespaces tied to usernames on source code hosting services:

| Service | Personal namespace form |
| --- | --- |
| GitHub | `io.github.myusername` |
| GitLab | `io.gitlab.myusername` |
| Gitee | `io.gitee.myusername` |
| Bitbucket | `io.bitbucket.myusername` |

If registering on the Portal with GitHub, in many cases the Portal automatically verifies and grants the `io.github.<github username>` namespace. For GitHub, the automatic mechanism currently applies to personal usernames; it does not apply by default to GitHub organization names.

For personal namespaces on supported code hosting services, the Portal may require proving account control with a temporary public repository named after the issued verification key. Follow the exact instructions displayed for the namespace being registered; after successful verification, the temporary repository can be deleted if no longer needed.

### 4.3. Parent namespace and child namespaces

For example, an organization with parent namespace `com.example` can organize:

~~~text
com.example
├── com.example.platform
├── com.example.logging
├── com.example.security
└── com.example.testing
~~~

Publish permissions on a parent namespace include child namespaces within the namespace family under Sonatype's model. This saves the organization from re-verifying the domain for each subgroup of libraries.

Think carefully before choosing an overly broad parent namespace. Granting permission on a parent namespace can allow publishers to release under the entire child namespace tree; only people and teams who genuinely need this permission should be granted it.

## 5. Registering and verifying a namespace with DNS TXT

### 5.1. Creating a namespace request on the Portal

After signing in:

1. Open the account menu in the top-right corner.
2. Select **View Namespaces**.
3. Select **Add Namespace**.
4. Enter the chosen namespace, e.g. `com.example`.
5. Submit the request.
6. The Portal creates a request in the **Unverified** state and provides a **Verification Key**.
7. Open the verification instructions and copy the key generated by the Portal.

Do not invent your own verification key. The value to use is the key bound to your specific request.

### 5.2. Adding a DNS TXT record

For namespace `com.example`, Sonatype checks the domain `example.com`. The system does not check `com.example.com` or `maven-central.example.com`.

Add a TXT record at the DNS registrar or DNS provider managing the domain:

~~~text
Record type: TXT
Name/Host:   value corresponding to the root domain per DNS provider
Value:       Verification Key issued by Central Portal
TTL:         per organization DNS configuration
~~~

The Name/Host field differs among DNS providers. Some interfaces require `@` for the root domain; others accept the domain name directly. Follow your DNS provider's documentation and confirm the record is published on the right root domain.

You can check DNS after saving:

~~~powershell
Resolve-DnsName -Type TXT example.com
~~~

Or on Linux/macOS:

~~~bash
dig TXT example.com
~~~

The output must contain the TXT value matching the Verification Key. Do not put a real namespace key into public docs, issues, or chat unnecessarily; the key is used only to prove domain control for the request being verified.

### 5.3. Request Verify only after the TXT record is visible

Once the DNS record is published and visible from an appropriate resolver:

1. Return to the namespaces page on the Central Portal.
2. Select **Verify Namespace**.
3. Confirm the request.
4. Monitor the status **Verification Pending** and then **Verified**.
5. Only when the status becomes Verified is the namespace ready as the basis for granting publish permissions.

Do not click verify before the DNS TXT record exists. If verified prematurely, an NXDOMAIN result may be cached; you would have to wait for the cache to expire before retrying. Sonatype notes that verification usually completes within a few minutes if the record is correct; if it takes many hours or errors out, inspect verification history and contact Central Support with evidence.

~~~mermaid
flowchart TD
    A["Sign in to Portal"] --> B["Add Namespace"]
    B --> C["Portal generates Verification Key"]
    C --> D["Add TXT to DNS root domain"]
    D --> E["Verify TXT is public"]
    E --> F{"TXT matches domain and value?"}
    F -->|Not yet| D
    F -->|Yes| G["Confirm Verify Namespace"]
    G --> H["Verification Pending"]
    H --> I{"Portal confirms?"}
    I -->|Yes| J["Verified"]
    I -->|No| K["Check history / fix DNS / contact support"]
~~~

### 5.4. Common DNS mistakes

| Symptom | Cause | How to check |
| --- | --- | --- |
| Portal cannot find TXT | TXT placed on wrong domain or host | For `com.example` you must check `example.com` |
| TXT added yet verify still fails | DNS has not propagated or resolver is caching | Use `dig TXT`/`Resolve-DnsName` across multiple resolvers |
| TXT exists yet value mismatches | Missing characters when copying, extra quotes, or pasted old key | Compare verbatim against the current Verification Key |
| NXDOMAIN after clicking Verify early | DNS did not exist when Portal checked and NXDOMAIN was cached | Wait for cache expiration and retry |
| Domain managed by another provider | Edited records in the wrong DNS zone | Check the domain's authoritative nameservers |
| Namespace already belongs to another publisher | An existing request or legacy namespace owns the domain | Check accounts and contact Central Support |

## 6. Verifying via a code hosting service

If the namespace uses a personal groupId on GitHub, GitLab, Gitee, or Bitbucket, follow the Portal instructions for that exact service.

Typical workflow for code hosting verification:

1. Create the namespace request in the Central Portal.
2. Copy the Verification Key issued by the Portal.
3. Create a **public** repository under the exact code hosting account.
4. Name the repository identically to the Verification Key.
5. Wait for the Portal to verify control of the account/repository.
6. After the namespace transitions to Verified, the temporary repository can be deleted.

Illustrative example for GitLab:

~~~text
Namespace: io.gitlab.myusername
Temporary repository:
https://gitlab.com/myusername/<verification-key>
~~~

With a GitHub login account, the Portal usually provisions the personal namespace `io.github.<username>` automatically. If it does not appear, check the login account and current namespace guidelines; contact Central Support when needed.

Do not use a personal repository to verify a company namespace if the organization does not control that account. The namespace should accurately reflect ownership and long-term publishing responsibility.

## 7. Organization and publisher permissions

### 7.1. Organization is the team governance layer

An organization represents a company, project team, or open-source community owning one or more namespaces. Organizations help:

- Manage members and roles.
- Assign publish permissions per namespace.
- Track actions via audit logs.
- Revoke permissions when members leave the project.
- Manage multiple namespaces under a single entity.

When you create a new namespace, the Portal automatically links the namespace to an existing organization of the same name if one exists. If no matching organization exists, the Portal creates a new organization and makes you administrator.

If you do not belong to any namespace yet, you cannot join an organization on your own. An organization admin must invite you.

### 7.2. Two member roles

Current Organization Management documentation describes two roles:

| Role | Main permissions |
| --- | --- |
| **Admin** | Manage members, invite/remove members, manage namespaces and permissions, view audit logs, suspend/reinstate members |
| **Member** | Publish to granted namespaces; does not manage members or view audit logs |

Admins have access to namespaces in the organization. Members can only publish to granted namespaces. Therefore, you should not grant Admin to everyone simply so they can release a library.

Certain administrative operations have safeguard rules: newly appointed admins have a 30-day probation period during which actions such as removing members, promoting admins, or suspending/reinstating are restricted. An admin cannot remove/suspend another admin; the last admin cannot leave the organization on their own. The Portal also requires reasons for regulated administrative operations.

### 7.3. Inviting members and granting namespace permissions

Admins can invite publishers:

1. Open **Publish → Organizations**.
2. Select the organization.
3. Open the **Members** tab.
4. Select **Invite Members**.
5. Enter the Central Portal account email of the invitee.
6. Send the invitation.

Note: the invite action does not necessarily send a notification email. The invitee needs to sign in to the Portal and accept the invitation under the Organizations tab. Unaccepted invitations expire after 7 days; an admin must resend the invitation if needed.

Once a member joins the organization:

- Open the **Namespaces** tab to select a namespace and **Edit Members**.
- Grant or revoke permissions for each member.
- Or from the **Members** tab, open a member's namespace permissions to assign multiple namespaces at once.
- Recheck the member and namespace list before releasing.

When a member leaves the company or stops participating in the project, an admin needs to revoke corresponding publish permissions. Organizations have an audit log recording time, actor, action, namespace, and affected target.

## 8. User token: identity for build tools and CI

### 8.1. What is a token used for?

Central Publisher Portal requires a **user token** to publish artifacts. Tokens allow the Maven plugin, Gradle integration, or Publisher API to authenticate uploads without using the Portal login password.

A user token differs from:

- Account login password.
- Verification Key used in DNS/repository to prove namespace ownership.
- GPG private key used to sign artifacts.

A user token can only publish within namespaces that the publisher account has been granted permission for. A token does not grant permission for unverified namespaces or namespaces not granted by the organization.

### 8.2. Generating a token

1. Sign in to the Central Portal with an account that has publishing permissions.
2. Open the [User Tokens](https://central.sonatype.com/usertoken) page.
3. Select **Generate User Token**.
4. Set a display name to identify the token, e.g. `ci-release-project-a`.
5. Choose an expiration aligned with policy.
6. Generate the token and store the credentials securely immediately when displayed by the Portal.

The Portal does not allow viewing the token value again after closing the creation window. If a token is lost, generate a replacement token and update the publishing configuration. Choose a short lifespan matching rotation capability; do not create non-expiring tokens if the organization can manage credential lifecycles.

### 8.3. Storing tokens in CI/CD

Store tokens in a secret manager or CI protected variables. Do not:

- Commit tokens into `pom.xml`, `build.gradle.kts`, `settings.xml`, or configuration files in Git.
- Print tokens in logs or debug output.
- Paste tokens into tickets, chat, or emails.
- Share one token across multiple unrelated projects when credentials can be separated.
- Use an account password instead of a user token in pipelines.

Example of referencing environment variables in Maven `settings.xml` configuration (variable names are illustrative):

~~~xml
<settings>
  <servers>
    <server>
      <id>central</id>
      <username>${env.CENTRAL_TOKEN_USERNAME}</username>
      <password>${env.CENTRAL_TOKEN_PASSWORD}</password>
    </server>
  </servers>
</settings>
~~~

Environment variables are supplied by the CI secret store at runtime. Do not put real values into files or documentation. The server ID must match the project's publishing plugin configuration.

If a token expires or is exposed, revoke/replace the token and update the pipeline. After rotating, run an authentication check in a test environment before using it for a release.

## 9. GPG/PGP key is a separate technical identity

A Central Portal user token authenticates **upload permission**. A GPG/PGP key signs artifacts so consumers can verify signatures. These two credentials serve different purposes.

| Credential | Where used | What it proves |
| --- | --- | --- |
| Portal login | Central Portal browser UI | User signs in to account |
| Portal user token | Maven/Gradle/API publishing | Upload request is authenticated against publisher account |
| DNS TXT verification key | Domain DNS | Registrant has control over the domain |
| Code-hosting verification repository | GitHub/GitLab/Gitee/Bitbucket | Registrant controls the corresponding account/repository |
| GPG/PGP private key | Artifact signing step | Produces signatures matching the public key |

Do not send private keys, passphrases, or Portal tokens to colleagues or Central Support. Central Support explicitly states they do not ask for passwords, publishing tokens, or PGP private keys. If anyone asks you to send these secrets to "verify your account," stop and verify via official support channels.

Public keys and fingerprints can be published so consumers can verify signatures; private keys always require protection. When changing administrators or keys, plan trust continuity and update verification documentation.

## 10. Publisher onboarding workflow for a company

Suppose a company owns the domain `example.com` and wants to publish libraries under `com.example`.

| Step | Responsible person | Action required | Completion evidence |
| --- | --- | --- | --- |
| 1. Choose namespace | Project owner / domain admin | Finalize `com.example` and child groupId scope | Approved namespace decision |
| 2. Create Portal account | Individual publisher | Register account, verify email | Able to sign in to Portal |
| 3. Create namespace | Publisher / domain admin | Add Namespace and obtain verification key | Namespace request in Unverified state |
| 4. Verify domain | DNS admin | Add TXT at `example.com` and verify | Portal reports Verified |
| 5. Manage organization | Organization admin | Confirm organization and linked namespace | Namespace displays under right organization |
| 6. Grant permissions | Admin | Invite members, grant namespace permissions | Members have needed publish permissions |
| 7. Generate token | Authorized publisher | Generate named user token with expiration | Credentials saved in secret store |
| 8. Configure CI | Build maintainer | Reference token from secret, set up GPG signing | Pipeline can authenticate during publish step |
| 9. Test release | Release owner | Publish candidate, inspect validation and verify artifacts | Successful release evidence |

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant CP as Central Portal
    participant DNS as DNS Admin
    participant OA as Organization Admin
    participant CI as Build / CI
    P->>CP: Create account and namespace request
    CP-->>P: Verification key
    P->>DNS: Request TXT record
    DNS-->>CP: DNS TXT published
    P->>CP: Verify namespace
    CP-->>P: Namespace Verified
    CP->>OA: Map namespace to organization
    OA->>CP: Invite member and grant namespace
    P->>CP: Generate user token
    P->>CI: Store token in secret manager
    CI->>CP: Authenticate publish request
    CP-->>CI: Accept authorized upload
~~~

An organization should clearly record who owns the domain, who administers the organization, who is allowed to publish, who holds the signing key, and who approves releases. This helps the project continue releasing when an individual leaves or changes roles.

## 11. Individual publisher vs. organizational publisher

| Criterion | Individual publisher | Organizational publisher |
| --- | --- | --- |
| Account | Personal account with maintainable email | Individual accounts for each member |
| Namespace | Commonly uses `io.github.username` or personal domain | Organization domain, e.g. `com.example` |
| Ownership | Individual takes responsibility | Organization and namespace are jointly managed |
| Onboarding | Self-register and verify | Admin coordinates DNS/domain owner and publishers |
| Token | Token of the personal account with publish permission | Token of an authorized member account |
| Personnel changes | Account owner needs to maintain long-term access | Admin can invite, revoke, and adjust permissions |
| Audit | Account/publish history | Organization audit log helps track members and namespaces |

For community-maintained open-source projects, decide whether the namespace represents an individual, a non-profit, or a project with its own domain. Do not use a single contributor's personal namespace if the project needs to transfer long-term maintenance to an organization.

## 12. Handling existing accounts and namespaces or migrating from OSSRH

Some older guides on the Internet still describe OSSRH, Nexus Staging, and opening tickets to register namespaces. **OSSRH reached end-of-life on 30-06-2025**; the new publishing workflow uses the Central Publisher Portal.

If you previously published via OSSRH:

- Sign in to the Central Portal using the old account you used for OSSRH and check whether the namespace was migrated/mapped.
- If the namespace does not appear, confirm you are using the exact account with publisher permissions; a new account or different social login does not automatically inherit old permissions.
- If the namespace is reported as already existing or cannot be re-registered, inspect namespaces/organizations and contact Central Support to determine ownership and permissions.
- Update the build process to Portal tokens and currently supported publishing mechanisms; do not mechanically reuse old endpoints, credentials, or plugins.
- Do not create another namespace just to dodge a conflict if a groupId is already tied to existing releases.

Namespaces linked to public artifacts are tied to immutability and publisher history. Ownership transfers must be handled in a controlled manner; do not try to claim a namespace with another account.

## 13. Common scenarios

| Scenario | Possible cause | Resolution |
| --- | --- | --- |
| Can sign in yet cannot see namespace | Signed in with wrong account/provider; namespace belongs to another or legacy account | Check account, namespace list, ask admin and Central Support |
| Cannot register `com.example` | Namespace already registered by another publisher or tied to legacy OSSRH | Verify domain ownership, check owning organization, contact support |
| TXT record not detected | Wrong domain, wrong verification key, or DNS not propagated yet | For `com.example` check `example.com`, confirm TXT value |
| GitHub account has no automatic namespace | Different account/username or automatic namespace was not provisioned | Check login username and contact support if needed |
| GitHub organization wants to use `io.github.org` | Automatic mechanism applies only to personal GitHub usernames | Choose an organization domain namespace and verify appropriate ownership |
| Member joined organization yet cannot publish | Namespace permission not granted yet or using a different account | Admin checks namespace access and account provider |
| Invitation not found in email | Portal displays pending invite inside recipient's account | Recipient signs in to Portal and accepts under Organizations |
| Invitation expired | Pending invite older than 7 days | Admin resends invitation |
| CI reports unauthorized | Wrong, expired, or rotated token, or account lacks namespace permission | Check secret, token status, and publisher permissions |
| GPG signing passes yet upload rejected | Signatures do not substitute for Portal token/namespace authorization | Check user token and namespace permissions |
| Upload token right yet signature invalid | Portal token and GPG key are two independent mechanisms | Check signing key, public key, and signature file |
| Central Support asks for password/private key | Does not match credential support policy | Do not send secrets; follow only official procedures |

## 14. Final check before granting publish permissions

Before allowing a publisher to run a release, the admin or release owner should confirm:

### Identity

- [ ] Central Portal account is registered and email remains accessible.
- [ ] Confirmed correct login method and username/provider.
- [ ] Account belongs to the intended organization.
- [ ] User understands user token and GPG key are two distinct credentials.

### Namespace

- [ ] Namespace matches a controlled domain or code-hosting account.
- [ ] Intended groupId falls within the verified namespace.
- [ ] DNS TXT or code-hosting verification is complete.
- [ ] Portal displays the namespace in Verified state.
- [ ] No unresolved namespace conflicts or legacy permissions exist.

### Organization and permissions

- [ ] Organization has a responsible admin.
- [ ] Members are granted permissions only to needed namespaces.
- [ ] Invitations have been accepted in the Portal.
- [ ] Departing project members have permissions revoked.
- [ ] Audit log is used to review administrative changes.

### Credentials and CI

- [ ] User token is generated for a publisher with appropriate permissions.
- [ ] Token has a name, expiration, and is stored in a secret manager.
- [ ] Token does not appear in Git, logs, or documentation.
- [ ] GPG private key is managed separately with a backup/rotation plan.
- [ ] Publish pipeline runs only in a protected release context.

## 15. Self-assessment questions

1. Why is signing in to the Central Portal successfully not enough to publish artifacts under `com.example`?
2. How does a namespace differ from a `groupId`? How does a parent namespace affect publish permissions for child namespaces?
3. For namespace `com.example`, on which domain does Sonatype check the TXT record? Why can adding TXT on `com.example.com` fail?
4. Which namespace can GitHub login automatically create? Does that automatically grant `io.github.<organization>`?
5. How do Organization Admin and Member permissions differ? Why should Admin not be granted to all publishers?
6. At which steps are user tokens, DNS verification keys, and GPG private keys used?
7. If a member cannot publish despite having joined the organization, which permissions need to be checked?
8. If a namespace already belongs to an old account or OSSRH, why should you not invent a different groupId to work around the issue?
9. When an employee leaves the company, how should the organization handle accounts, namespace permissions, tokens, and signing keys?

## References

- Sonatype — [Register to Publish Via the Central Portal](https://central.sonatype.org/register/central-portal/): creating accounts, email, namespaces, and organizations.
- Sonatype — [Register a Namespace](https://central.sonatype.org/register/namespace/): choosing a namespace, adding requests, and DNS/code hosting verification.
- Sonatype — [What is the difference between a groupId and a namespace?](https://central.sonatype.org/faq/namespaces-vs-groupids/): distinguishing Maven coordinates and namespace permissions.
- Sonatype — [How to set the TXT record](https://central.sonatype.org/faq/how-to-set-txt-record/): exact domain to check and how to configure TXT.
- Sonatype — [Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/): Admin/Member, namespace permissions, invitations, and audit logs.
- Sonatype — [Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/): creating user tokens and managing expiration.
- Sonatype — [Support and Credential Security](https://central.sonatype.org/pages/support/): support channels and rules against sending credentials.
- Sonatype — [OSSRH Sunset](https://central.sonatype.org/news/20250326_ossrh_sunset/): OSSRH end-of-life date and migration guidance to Central Portal.
