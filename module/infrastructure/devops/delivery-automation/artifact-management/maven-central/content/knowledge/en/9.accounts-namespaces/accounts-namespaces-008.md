# Maintaining Project Contact Information and Ownership Evidence

To publish a JVM library to Maven Central, a project needs a **verified namespace**, a publishing account controlled by the right person or organization, and reliable contact information to handle notifications throughout the library's lifecycle. Verifying a namespace on the first release does not end this responsibility: maintainers must preserve ownership evidence, maintain communication with the repository operator, and hand over administrative rights when members or organizations change.

Namespaces are directly tied to an artifact's `groupId:artifactId:version` coordinates. Losing control of a domain, organizational account, or repository containing evidence can cause difficulties when verifying new namespaces, restoring publish rights, or handling incidents in future releases.

This lesson belongs to the **Accounts and Namespaces** section of the JVM library distribution workflow. The content focuses on managing contacts and ownership evidence in an auditable, transferable, and traceable manner.

After this lesson, you can:

- Distinguish publishing accounts, verified namespaces, contact information, and artifact signatures.
- Identify the project's owner, administrator, maintainer, and backup contact points.
- Maintain domain or organization/repository ownership evidence per the method required by the publishing portal.
- Align public metadata in the POM with project information and support channels.
- Document ownership changes, handover procedures, and pre-release checklists.

## 1. Four components to manage separately

When a project publishes artifacts, four components are frequently confused:

| Component | What does it prove or provide? | Example |
|---|---|---|
Publishing account | Who has permission to sign in and perform publish operations on the publishing portal | Maintainer or organizational account |
Namespace | Identifier scope under which the project is permitted to publish artifacts | A namespace matching a verified domain or organization/repository |
Contact information | How repository operators and users contact the responsible team | Team email, project site, issue tracker |
Ownership evidence | Basis for verifying that the person/organization requesting a namespace controls that identifier | DNS record, verification file in repository, or portal-specified method |

These components are related yet **do not substitute for one another**:

- Having a login account does not mean that account has permission to publish every `groupId`.
- Having source code repository admin rights does not automatically prove ownership of every domain used in `groupId`.
- A GPG/PGP signature on an artifact confirms the artifact was signed by the corresponding key; it does not prove the organization owns the namespace.
- Email in the POM is public project metadata; it does not replace account information or namespace verification evidence in the publishing portal.

A resilient release team must know who controls each component, where the evidence resides, and who can take over when the primary maintainer is unavailable.

## 2. How are namespaces tied to publishing identity?

In Maven, an artifact is typically identified by:

```text
groupId:artifactId:version
```

Example:

```text
org.example.platform:date-utils:1.2.0
```

`groupId` identifies the group/namespace; `artifactId` identifies the library; `version` identifies the release. Many projects use a domain controlled by the organization to construct `groupId` in reverse order, such as `com.company.platform`. Some ecosystems or accounts may be granted namespaces under dedicated rules of the publishing service. Therefore, do not assume every `groupId` must be a directly DNS-resolvable domain.

### Namespaces must be verified before publishing

When creating a namespace on the Maven Central publishing portal, the requester must prove they control the corresponding identifier. The publishing portal guides the verification method applicable to the specific namespace. Common methods in namespace management systems include:

- **DNS/domain proof:** add a TXT record or verification details provided by the portal to the domain's DNS.
- **Repository/account proof:** place a challenge file or verification info at a location under the admin control of the portal-specified account/repository.
- **Other portal-supported methods:** follow the exact current instructions displayed for the namespace requiring verification.

Record names, challenge values, file paths, and processing times may vary per provider procedures. **Do not fabricate a verification value by guessing.** Copy the exact content and location requested by the portal, and conclude a namespace is verified only when the portal records a successful status.

### Evidence must be tied to the exact namespace

Suppose the team plans to release:

```text
com.acme.platform:date-utils:1.2.0
com.acme.platform:json-utils:1.0.0
```

Both artifacts share the same `groupId`. Records must specify:

- The exact verified namespace.
- Which organization/domain/repository proves control.
- Which portal account or organization holds administrative rights over the namespace.
- Which artifacts are allowed to be released under that namespace.
- The verification evidence and the person responsible for maintaining that evidence.

Successfully publishing one artifact under a namespace should not be treated as grounds for extending rights to another namespace yourself. When adding a new `groupId`, check separate verification requirements in the portal.

## 3. Maintaining owner, administrator, and contact points

A personal account can initiate a project, yet long-lived namespaces should be managed under team or organizational accountability. Roles must be clearly separated:

| Role | Responsibilities |
|---|---|
Owner | Holds ultimate accountability for the namespace, ownership rights, and handover decisions |
Administrator | Manages members, access rights, organization details, and account configuration |
Release maintainer | Prepares and executes releases following approved workflows |
Backup contact | Receives notifications when the primary contact cannot respond or the account encounters incidents |
Domain/repository maintainer | Maintains DNS, domains, SCM organizations, and corresponding verification evidence |

One person can hold multiple roles in a small team, yet responsibilities should be documented with at least one backup option. Whenever possible, use an organization-controlled group email address instead of an individual employee's personal email. Example mailbox names might be `oss@example.org` or `release@example.org`; these are illustrative addresses only and must be replaced with your organization's real addresses.

### Authorization principles

- Grant permissions by duty: someone who only needs to view status does not need namespace admin rights.
- Limit the number of accounts with owner/admin rights; periodically review members no longer involved in the project.
- Enable multi-factor authentication if supported by the service and store recovery methods per organizational policy.
- Never share passwords, publishing tokens, or recovery codes via chat, public issues, or POMs.
- Use dedicated CI tokens if supported by the publishing portal; scope permissions narrowly and maintain a token revocation/rotation process.
- Record approver and actor when adding/removing members or changing permissions.

**Do not use a single shared account with a password known by multiple people** as a team management method. Individual accounts provide better activity tracking; organization and namespace permissions should be handed over using membership/admin mechanisms provided by the service.

## 4. Contact information in the portal and POM metadata

Contact information exists in multiple places, serving different audiences:

| Storage location | Who uses it? | Information to maintain |
|---|---|---|
Account/publishing portal | Repository operator contacting regarding namespace, account, or publication issues | Registration email, notification email, organization contacts per portal-supported fields |
Published POM | Consumers and dependency management tools | Organization name, website, appropriate developer/contact, SCM, issue tracker, license |
Source code repository | Maintainers and contributors | README, contact page, issues/discussions, contribution and security policies |
CI/CD | Pipeline operators | Pipeline owner, alert channels, procedures for handling tokens and release errors |

Do not assume updating an email in the POM automatically updates the portal account email or vice versa. Update each place according to its purpose and administrative permissions.

### Example metadata in POM

The snippet below illustrates public fields that can be placed in `pom.xml`:

```xml
<name>Acme Date Utilities</name>
<description>Utilities for date and time processing on the JVM.</description>
<url>https://example.org/projects/date-utils</url>

<organization>
    <name>Acme Engineering</name>
    <url>https://example.org</url>
</organization>

<licenses>
    <license>
        <name>Apache License, Version 2.0</name>
        <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
        <distribution>repo</distribution>
    </license>
</licenses>

<developers>
    <developer>
        <id>acme-maintainers</id>
        <name>Acme Platform Maintainers</name>
        <email>oss@example.org</email>
        <organization>Acme Engineering</organization>
        <organizationUrl>https://example.org</organizationUrl>
        <roles>
            <role>maintainer</role>
        </roles>
    </developer>
</developers>

<scm>
    <connection>scm:git:https://github.com/acme/date-utils.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/acme/date-utils.git</developerConnection>
    <url>https://github.com/acme/date-utils</url>
    <tag>v1.2.0</tag>
</scm>

<issueManagement>
    <system>GitHub Issues</system>
    <url>https://github.com/acme/date-utils/issues</url>
</issueManagement>
```

The domains and repositories in the example are **hypothetical**, not real ownership evidence. When publishing, replace them with the website, SCM, and contacts controlled by the project. Do not put personal emails, private phone numbers, or non-public internal details into public metadata unnecessarily.

### Contacts must be responsive

An email address present in the POM that is no longer monitored is not a useful contact. You should:

- Use a monitored mailbox/alias or forwarding mechanism to the maintainer group.
- Designate someone responsible for reading notifications from the publishing portal.
- Periodically check the account's recovery email and alert-receiving email.
- Update website, SCM URL, and issue tracker when the project moves organizations or changes addresses.
- Maintain at least one public contact channel aligned with the project's support policy.

## 5. Storing and maintaining ownership evidence

Ownership evidence must be stored so that another maintainer can determine **which namespace was verified, by what method, who controls it, and what to do when the evidence changes**.

### If the portal requires DNS proof

General workflow:

1. Sign in to the portal using an account authorized to request namespace verification.
2. Select the exact namespace to verify and read the challenge provided by the portal.
3. Identify who has DNS administration rights for the corresponding domain.
4. Add a TXT record or other record matching the exact name/value requested by the portal; do not alter dots, hyphens, or token contents yourself.
5. Wait for DNS to update, then ask the portal to check or use the verification action guided by the portal.
6. Record completion only when the portal shows the namespace as verified.
7. Store reference details: domain, namespace, method, verification date, actor, and internal evidence storage location.

Do not put active verification tokens into public documentation, public tickets, or source repositories. If screenshots need to be saved, store them in an access-controlled internal location and redact unrelated information.

**Do not immediately delete the DNS proof record after verification.** Keep the evidence per the service's instructions and the organization's domain policy. If you want to clean up the record, first confirm with the portal that the proof no longer needs to be retained and have a re-verification plan ready if ownership changes.

### If the portal requires repository or account proof

Some verification flows may require placing a challenge file or verification info in a designated repository/account. In that case:

- Use the exact organization and repository named by the portal.
- Place the file at the exact path, exact filename, and preserve the challenge content verbatim.
- Verify the repository is accessible as required by the portal; do not place proofs in a fork or another personal repository.
- Do not delete, rename, or move the proof repository while it is still used to prove ownership.
- Once the portal confirms, record the commit, URL, or internal reference ID so other maintainers can find it again.

If the portal provides another method, follow the instructions at verification time. The steps above describe principles for preserving evidence, not a substitute for the live challenge.

### Evidence registry

The team can maintain an internal inventory entry per namespace:

| Field | Illustrative example |
|---|---|
Namespace | `com.acme.platform` |
Responsible organization | Acme Engineering |
Owner account | Organizational/owner account designated in the portal |
Primary contact | `oss@example.org` |
Backup contact | `release@example.org` |
Verification method | DNS TXT per portal challenge |
Proof-controlling domain/repository | Domain or repository confirmed by the portal |
Verification date | Date the portal recorded success |
Actor | Assigned maintainer |
Evidence storage location | Access-controlled internal documentation store |
Status | Verified / needs review / in handover |

The emails and namespaces in the table are examples only. This registry **must not contain passwords, publishing tokens, private keys, or secret challenge values**. It is an index to locate evidence and responsible owners, not a credential vault.

## 6. Artifact signatures differ from namespace evidence

The JVM library publishing workflow typically involves both namespace verification and artifact signing, yet the two prove different things:

| Control | Purpose | Question answered |
|---|---|---|
Namespace verification | Confirms control over the namespace/groupId per portal workflow | Who is authorized to release under this identifier? |
Account/publishing token | Authorizes an account or CI to execute publish operations | Who/which process is submitting the publication? |
GPG/PGP signature | Verifies artifacts were signed by the corresponding key | Does the artifact have a signature matching the published/trusted public key? |
Checksum | Detects whether downloaded content changed relative to checksum value | Do downloaded bytes match the verification digest? |

Digital signatures do not replace namespace verification; namespace verification does not prove individual JARs were properly signed. Manage separately:

- Signing keys and private key protection procedures.
- Publishing tokens and token revocation/rotation procedures.
- Owner/admin accounts and recovery methods.
- DNS/domain/repository proof for namespaces.

Do not place private keys or publishing tokens in POMs, READMEs, public repositories, or CI logs. CI should fetch credentials from a controlled secret store and provide them only to authorized release jobs.

## 7. Changing contacts, domains, or ownership

Contact info and ownership evidence can change over time: maintainers leave, organizations rename, domains transfer registrars, repositories move to new organizations, or projects are handed over.

Each change requires its own workflow:

### Changing contacts

1. Identify a new contact that is monitored and authorized to receive notifications.
2. Update email/organization in the portal using provided features.
3. Update POM metadata and public contact channels where appropriate.
4. Test recovery email, notifications, and issue/SCM links.
5. Record the change date, actor, and approver.

### Changing domain or repository proof

1. Inventory all namespaces relying on the domain/repository about to change.
2. Identify the new domain/repository and who holds administrative rights.
3. Read the current transfer/re-verification workflow in the portal.
4. Complete verification or transfer per that workflow before removing old evidence.
5. Verify the namespace remains in valid status and publishing accounts still have required permissions.

Do not assume changing DNS, redirecting a website, changing an SCM URL, or transferring a repository automatically transfers namespace rights. **Namespace ownership must be processed through a mechanism recognized by the publishing service.**

### Maintainer leaving the project

- Identify namespaces, accounts, CI tokens, and evidence managed by that person.
- Add the successor maintainer with least-privilege permissions before revoking old permissions.
- Transfer domain, repository, and mailbox administration per organizational policy.
- Revoke unused sessions/tokens; never ask a departing member to send private keys or passwords over chat.
- Perform a test check of login rights and record access using the successor maintainer.

### Project handover or organization change

If a project changes owners, do not merely change `<organization>` in the POM and consider the handover finished. You must:

- Have a handover decision and a representative from the receiving party.
- Inventory active namespaces and published artifacts.
- Execute the permission transfer or re-verification workflow per portal instructions.
- Hand over website, SCM, domain/DNS, issue tracker, and contacts.
- Verify the new organization's publish rights with an appropriate test workflow before continuing releases.

## 8. Periodic checks and risk management

Establish a review cadence aligned with project activity, such as before every major release and periodically every quarter or half-year:

| Item | Review question | Completion evidence |
|---|---|---|
Owner/admin | Are permission holders still in the team and able to sign in? | Member list and latest review date |
Contact | Are primary/backup emails monitored and responsive? | Mailbox/alias test, assigned owner |
Namespace | Does the namespace still show valid verified status? | Status in the portal |
Domain | Does the organization still control the domain and DNS? | Domain registration details and admin permissions |
Repository proof | Is the proof repository/file still in the right location with right access? | Reference URL/commit |
POM metadata | Are website, SCM, license, and developer/contacts still accurate? | POM reviewed in release |
CI credentials | Are tokens still needed, unexposed, and scoped properly? | Secret/permission audit and rotation schedule |
Signing key | Is the signing key still protected and actively managed? | Key management procedure and public key details |

When a contact becomes unresponsive, use the backup contact point. When control over a domain or repository is lost, pause namespace-related changes and resolve through official support/transfer procedures; do not arbitrarily release under an alternate `groupId` and treat it as the same namespace.

## 9. Common errors and handling

| Symptom | Possible cause | Resolution |
|---|---|---|
Portal reports namespace unverified | Proof has wrong content/location, DNS not updated yet, or challenge placed on wrong domain | Cross-check challenge in portal, inspect DNS/repository, and re-request verification |
Lost access to registration mailbox | Contact tied to departed employee or discontinued alias | Use the service's recovery workflow, update team contact, and add a backup contact |
CI publish rejected | Expired token, wrong permissions, or namespace not linked to publishing account | Check account/token permissions and namespace status; never print tokens to logs |
POM has outdated email/SCM | Metadata not updated after organization change | Update POM, website, SCM, and issue tracker, then review the POM artifact to be published |
Domain nearing expiration or transferring providers | No remaining owner for domain/DNS | Renew or complete transfer before changing proof; confirm DNS rights remain with organization |
New maintainer cannot publish | Owner/admin, namespace, or CI secret permissions not handed over yet | Execute permission transfer via portal, audit tokens, and test release workflow |
Artifact signature valid yet namespace rejected | Confused GPG signature with namespace verification | Handle namespace verification separately; signatures only verify the artifact's signing origin |
Repository moved yet portal does not recognize | Proof resides in old repository or verification flow does not follow redirects | Check current proof method and re-verify new repository per instructions |

## 10. Pre-release namespace record maintenance workflow

1. **Confirm namespace/GAV.** Verify all artifacts about to be published use exact `groupId`s verified by the organization.
2. **Check owners and permissions.** Confirm owner/admin remain active, release maintainers have publish rights, and a backup contact exists.
3. **Check contacts.** Ensure portal email, team mailbox, website, SCM, and issue tracker remain accurate.
4. **Check evidence.** Confirm DNS/repository proofs are still maintained as required and no unprocessed domain or organization changes exist.
5. **Review POM.** Inspect `name`, `description`, `url`, `organization`, `developers`, `licenses`, `scm`, and `issueManagement`.
6. **Check credentials separately.** Confirm publishing tokens and signing keys are securely managed and scoped to authorized people/jobs.
7. **Record results.** Update the internal inventory record with reviewer, timestamp, and any action items.
8. **Proceed with release.** Once namespace, contacts, and access rights are valid, perform signing, upload, and publication verification per the release workflow.

## 11. Self-check exercises

**Exercise 1.** A maintainer verified a namespace using DNS TXT. This person leaves the company and the organization changes its contact email. What does the team need to do?

**Answer:** Hand over owner/admin permissions per portal mechanisms, update contact email to an organization-controlled mailbox, confirm the new DNS administrator has rights to maintain the proof, and verify the namespace remains recognized by the portal. Do not merely change the email in the POM.

**Exercise 2.** An artifact is signed with a valid GPG key yet the portal reports the account lacks permission to publish under the namespace. Can the signature resolve this error?

**Answer:** No. Signatures prove the artifact was signed by the corresponding key; namespace publishing permissions are checked via the account and separate namespace verification process.

**Exercise 3.** A POM contains `<email>old-maintainer@example.org</email>` yet the mailbox has been deactivated. Will publishing necessarily fail?

**Answer:** You cannot conclude solely from the email field. However, contact metadata is stale and should be updated before release so consumers and operators can contact the responsible team. POM contacts also do not automatically update portal account contacts.

**Exercise 4.** A team moves its source code repository to a new organization. Can the proof in the old repository be deleted right after the move?

**Answer:** You should not. First check which repository the portal verifies the namespace against, complete the change or re-verification flow, and only then clean up old evidence per official instructions.

## 12. Long-term maintenance principles

A namespace is an identifying asset of a project and requires accountable ownership throughout the library's lifetime. Maintain **team owners and contacts**, store an ownership evidence index in an access-controlled location, retain control over domains/repositories, keep POMs updated, and handle handovers through mechanisms recognized by the portal. When accounts, namespaces, contacts, proofs, publishing tokens, and artifact signatures are kept cleanly separated, teams can trace accountability clearly and minimize disruption risks in future releases.
