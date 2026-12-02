# Verifying a Namespace Using Domain Ownership

Before publishing a library to Maven Central, a publisher must prove they have the right to use the intended namespace (identifier scope). For domain-based namespaces, the Sonatype Central Portal requires creating a DNS **TXT** record containing the verification key issued for the registration request. This step ties publishing rights to domain control, reducing the risk of someone impersonating an organization or project to release artifacts.

In the **Accounts and Namespaces** chapter of the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this lesson covers choosing a namespace, registering in the Central Portal, creating and checking DNS TXT records, confirming status, resolving common errors, and managing team permissions. This is a foundational step in publishing JVM libraries with clear GAV, POM, signatures, and provenance.

## 1. Distinguish namespace and groupId

In Maven, an artifact's coordinates take the form:

~~~text
groupId:artifactId:version
~~~

Example:

~~~text
com.example.platform:vector-core:1.2.0
~~~

- **groupId** identifies the team or organization publishing the artifact and is part of the GAV coordinates Maven/Gradle use to resolve dependencies.
- **Namespace** in Maven Central Portal governs publisher permissions. A namespace is the prefix that groupIds are allowed to use.
- **artifactId** identifies the module/library within the group.
- **version** identifies the release.

Namespace and groupId are closely related yet not completely synonymous. If an account is granted permission for the `com.example` namespace, the account can publish groupIds starting with `com.example`, such as `com.example`, `com.example.platform`, or `com.example.platform.testing`. Having permission only on `com.example.platform` does not automatically expand upward to `com.example`.

| Concept | What is it used for? | Example |
| --- | --- | --- |
| Namespace | Publishing permission scope managed in Central Portal | `com.example` |
| groupId | GAV component identifying a group of artifacts | `com.example.platform` |
| artifactId | Module name | `vector-core` |
| version | Version | `1.2.0` |

A namespace is usually tied to a domain name or an account on a code hosting service. This gives users an added basis for recognizing that artifacts under the same namespace belong to the related project/organization. This mechanism complements PGP signatures and provenance verification; it does not replace them.

## 2. Choosing a namespace from an organization-controlled domain

For the domain `example.com`, the namespace usually uses the reversed form:

~~~text
Domain:    example.com
Namespace: com.example
Subgroups: com.example.platform
           com.example.sdk
           com.example.testing
~~~

Other examples:

| Domain name | Corresponding namespace |
| --- | --- |
| `springframework.org` | `org.springframework` |
| `my-domain.com` | `com.my-domain` |
| `apache.org` | `org.apache` |

Reverse the order of domain labels following the reverse-DNS rule. Hyphens in domain names can be kept in the groupId; there is no need to change a domain name into a different Java package name just because it contains a hyphen.

**Important point when choosing the domain to verify:** Sonatype checks TXT on the domain corresponding to the namespace according to Portal rules. For example, for namespace `com.example`, the system checks `example.com`; it does not check `com.example.com`, `maven-central.example.com`, or an invented variant. Do not infer the TXT host name from the groupId string by appending prefixes. If planning to use a subdomain or special domain structure, confirm the exact domain required by the Portal before creating the request.

Choose a namespace broad enough for the organization to manage related modules, yet do not register a scope broader than actual ownership/authorization. If a team is responsible for only one product, a sub-namespace may fit better than the entire company's namespace. Conversely, if an organization has many libraries and wants centralized management, a parent namespace can reduce the number of registrations.

Before registering, confirm:

- The organization owns or is authorized to administer the domain.
- The team has permission to update DNS at the domain's authoritative DNS provider.
- The namespace is not already granted to another account/unit or tied to a legacy publishing workflow.
- The namespace name matches the planned GAV and subgroup partitioning plan.
- The person executing the process is authorized to act on behalf of the organization for verification and manage the publisher account.

## 3. Why does Sonatype require proof of domain control?

A namespace represents a brand and project scope in the Central Repository. If anyone could register `com.example` without proving association with `example.com`, a third party could publish libraries impersonating the domain-owning organization.

A DNS TXT record is infrastructure-level proof of control: whoever can create the record in the corresponding DNS zone has the ability to make the requested change. This process helps Sonatype reduce the risk of namespace squatting and publisher confusion.

However, understand the limits of this evidence:

- DNS TXT proves control over the DNS zone at verification time; it does not by itself confirm trademark ownership or all legal rights to a project.
- The person with DNS access may not be the source code maintainer or the person authorized by the organization to release. The organization needs internal approval.
- A verified namespace does not prove individual JARs are vulnerability-free or built from the right commit. PGP signatures, provenance, testing, and CI/CD controls are still required.
- Publishing permission is a sensitive privilege: users, credentials, and revocation processes when members leave must be managed.

## 4. Preparing before creating a request

### 4.1. Central Portal account

The person executing the workflow needs an account on the Maven Central Publisher Portal at:

~~~text
https://central.sonatype.com/
~~~

Sign in using a method approved by the organization. After signing in, check the namespaces page to see whether the account already has verified namespaces. Accounts signed in via GitHub may in some cases automatically be provisioned the personal namespace `io.github.<github-username>`; if a verified namespace already appears, check the exact account and scope before creating a new request.

Do not share one personal publisher account across a team if the Portal supports managing an organization and members. Identify the organization admin account, authorized publishers, and a maintainable contact channel.

### 4.2. DNS permissions and domain administrator

Identify where authoritative DNS for the domain is managed. The domain registrar, website hosting provider, and DNS provider may be three different services. TXT changes must be created in the DNS zone actually serving the domain, not merely in a website management page.

If the development team lacks DNS access, send a request to the authorized IT/DNS team including:

- Exact domain to verify, e.g. `example.com`.
- Record type: `TXT`.
- Verification key obtained directly from the Central Portal.
- Record name/host per the DNS provider's UI (usually root/apex, represented as `@` or left blank depending on the provider).
- Instruction to keep the key value exact, without adding spaces or reformatting.

Do not send publish tokens, Portal passwords, PGP private keys, or SCM credentials to the DNS administrator. They only need the details to create the TXT record.

## 5. Registering a namespace in the Central Portal

The Portal UI may evolve over time, yet the general workflow under current documentation consists of:

1. Sign in to `central.sonatype.com`.
2. Open the account menu in the top-right corner.
3. Select **View Namespaces** to open the namespace management page.
4. Select **Add Namespace**.
5. Enter the namespace based on the chosen domain, e.g. `com.example`, then submit the request (**Submit**).
6. The Portal creates the request and shows the namespace in **Unverified** status.
7. Open the request details and copy the issued **Verification Key**.
8. Create the DNS TXT record or use a supported code-hosting account verification method.
9. Only after the evidence is visible on public DNS/repository, click **Verify Namespace** and confirm readiness for verification.

The verification key is specific to the namespace request. Use the copy button in the Portal or view the key in details (the namespace menu has a **View ID** item). Do not invent a key from the domain name, email, GAV, or an old ticket.

**Do not click Verify before the TXT record has been created and successfully queried.** If the DNS lookup receives an NXDOMAIN (record not found) response, the result may be cached; after fixing DNS, you still have to wait for the cache to expire before re-verifying.

## 6. Creating a DNS TXT record

### 6.1. Fields to fill in

In the DNS provider UI, create a new record:

| Field | Value to use |
| --- | --- |
| Type / Record type | `TXT` |
| Name / Host | Root/apex of the domain checked by the Portal; usually `@` or blank depending on provider |
| Value / Content / Text | Verification Key copied from Central Portal |
| TTL | Use default value or value per organization DNS policy |

Hypothetical example:

~~~text
Namespace: com.example
Domain to verify: example.com
Type: TXT
Name: @
Value: <verification-key-issued-by-portal>
~~~

The string in angle brackets is only a placeholder. Do not use that string literally. Paste the exact key issued by the Portal without adding quotes as part of the content, leading/trailing spaces, or line breaks. Some DNS UIs display quotation marks around TXT values when reading them back; that may be presentation only, not characters inside the value.

Multiple TXT records can coexist on the same domain (e.g. SPF, verification for other services, and Sonatype). Add a separate record for the verification key; do not overwrite or delete TXT records serving email, security, or other services.

### 6.2. Querying the right domain

For namespace `com.example`, query domain `example.com`:

**Windows PowerShell**

~~~powershell
Resolve-DnsName example.com -Type TXT
~~~

**Windows CMD**

~~~cmd
nslookup -type=TXT example.com
~~~

**Linux/macOS**

~~~bash
dig TXT example.com +short
~~~

or:

~~~bash
host -t txt example.com
~~~

The output must contain a TXT value with the exact verification key of the request. If it is not visible yet:

1. Check that the record was created in the right DNS zone and right domain.
2. Compare every character of the key against the Portal; watch for spaces and missing characters.
3. Check whether the DNS provider UI has saved/published the change.
4. Query through another public resolver and, if needed, query the authoritative nameserver to determine where the record is published.
5. Wait for DNS propagation/cache per TTL and retry.

Do not move to the Portal verification step simply because the DNS admin UI displays the record as saved. What matters is that public DNS queries return the right value at the right domain name.

## 7. Confirming and monitoring status

Once the TXT record displays properly:

1. Return to the **View Namespaces** page in the Central Portal.
2. Open the namespace request.
3. Select **Verify Namespace**.
4. Confirm when the Portal asks if you are ready for verification.
5. The request transitions to **Verification Pending**.
6. Refresh the namespaces page to view results; upon success, the status changes to **Verified**.

Per Sonatype documentation, DNS verification usually completes within a few minutes if the TXT record is correct. If it stays pending for several hours or errors out, check **View History** in the namespace menu to read the status and validation details. When requesting assistance, provide the namespace, verified domain, timestamp the record was created, DNS command outputs, and relevant screenshots/logs to Central Support.

Common statuses:

| Status | Meaning | Action needed |
| --- | --- | --- |
| `Unverified` | Namespace request created yet verification requirement not completed | Create DNS or code-hosting evidence |
| `Verification Pending` | User confirmed verification request | Wait for Portal check and check View History if prolonged |
| `Verified` | Namespace verified and permission granted per matching scope | Verify namespace in account/organization before configuring publish |

If verification fails, do not repeatedly create multiple namespace requests for the same domain. First read the history to identify whether it is a wrong domain, wrong key, DNS cache, or an ownership/legacy registration issue.

## 8. Verification method via code hosting services

If you do not own a personal domain, the Central Portal supports certain namespaces tied to personal accounts on code-hosting services. Examples per Sonatype documentation:

| Service | Sample personal namespace |
| --- | --- |
| GitHub | `io.github.myusername` |
| GitLab | `io.gitlab.myusername` |
| Gitee | `io.gitee.myusername` |
| Bitbucket | `io.bitbucket.myusername` |

With this method, the Portal requires proving account control by creating a **public and temporary** repository named identically to the issued Verification Key.

Illustrative example with account `myusername`:

~~~text
Namespace: io.gitlab.myusername
Verification Key: <key-issued-by-central-portal>

Public repository to create:
https://gitlab.com/myusername/<key-issued-by-central-portal>
~~~

Steps:

1. Create the namespace matching your username on a supported service.
2. Copy the Verification Key from the Portal.
3. Sign in to the exact code-hosting account.
4. Create a public repository named identically to that key; the repository may be empty.
5. Verify the repository is publicly accessible without signing in.
6. Return to the Portal, click **Verify Namespace**, and confirm.
7. Wait for **Verified** status; once complete, the empty verification-only repository can be deleted.

Do not create a private repository or use a name similar to the key. Do not put secrets in the repository name, README, or public contents. This repository only proves account control per the workflow, not where release source code is stored.

## 9. Specific notes on GitHub namespaces

If a user registers on the Central Portal with a GitHub account, Sonatype may automatically grant permissions for the personal namespace:

~~~text
io.github.<github-username>
~~~

When auto-provisioning succeeds, the account may already have a Verified namespace and not need to repeat the DNS process for that personal namespace. Check the namespaces page to confirm.

There is an important limitation: under current documentation, automatic namespaces are granted based on the **GitHub username used to sign in**, not automatically granted for a GitHub organization name. Therefore, do not assume `io.github.my-company` will be verified merely because you are a member or admin of the GitHub organization `my-company`.

If the project belongs to a GitHub organization:

- Prefer a namespace based on the organization's domain if the organization controls a domain and DNS.
- If wanting to use a namespace tied to a code-hosting organization, check the method supported by the Central Portal for that specific case before picking a groupId.
- Do not use an employee's personal namespace as a long-term company namespace if the organization needs ownership independent of personal accounts.
- When needing to transfer permissions or add users to a verified namespace, use the official organization/support mechanism instead of trying to re-register the same namespace.

## 10. Organization management and publisher permissions

An **Organization** in the Central Portal represents a company, project team, or community owning one or more namespaces. When creating a new namespace, the Portal may automatically map it to an existing organization with the same namespace; if no matching organization exists, the system may create a new organization and assign the creator as admin.

Current Organization Management documentation describes two member roles:

| Role | Main capabilities |
| --- | --- |
| `Admin` | Manage members, namespaces, and permissions; view audit log; manage organization |
| `Member` | Can publish to granted namespaces; does not manage members or view audit log |

Exact permissions shown in the Portal depend on the organization and granted namespaces. Assign roles following least privilege:

- Keep the number of admins appropriate; ensure someone is always accountable for administration.
- Grant publish permissions to the exact members/teams that need to release.
- Use individual accounts with clear identities; never share passwords.
- Revoke permissions when members leave the project or change roles.
- Monitor the audit log if Organization Management is enabled for the organization.
- Separate namespace admin rights from CI execution rights if the system permits; CI tokens only need necessary publish permissions.

If you do not see the Organizations tab or expected organization, check the account/namespace in use and Sonatype's support guidance. Do not create a new organization with a similar name to bypass permission issues.

## 11. Scenarios where the namespace already exists or uses legacy OSSRH

### 11.1. Namespace already verified by someone else

If a namespace is already Verified by another account or organization, adding a TXT record to the domain does not automatically transfer management rights to your account. The namespace may belong to your own company's organization yet be managed by a different publisher.

How to proceed:

1. Identify which organization owns the namespace and which publisher account manages it.
2. Contact the organization admin to be invited or granted appropriate permissions.
3. If you need to claim/transfer rights and have authority, use the claim feature or Central Portal support process.
4. If there is a dispute or the owner cannot be identified, contact Central Support with domain proof and organizational authority.

Do not try to invent a different groupId just to imitate an already-verified namespace. Doing so can confuse users regarding artifact origin and brand.

### 11.2. Namespace registered via OSSRH

Some older projects used the OSSRH workflow. The Central Portal may display namespaces in a dedicated section for OSSRH. Per Sonatype guidance, the same namespace cannot operate simultaneously in both the legacy OSSRH workflow and the new Central Portal, in order to preserve immutability of published artifacts.

If a new namespace request fails even with the right domain:

- Check whether the namespaces page has an **OSSRH Namespaces** section.
- Verify whether the namespace is tied to an old account or another account in the organization.
- Check the documentation for migrating the publishing workflow from OSSRH to Central Portal.
- Contact Central Support if the namespace belongs to an old account that the current team cannot access.

Do not assume a legacy namespace can be newly registered simply by adding a TXT record. Permissions and the corresponding migration process must be handled properly.

## 12. Common errors and diagnostics

| Symptom | Possible cause | Check/fix |
| --- | --- | --- |
| Portal reports TXT not found | Record not published yet or wrong DNS zone | Query authoritative DNS and public resolvers |
| `com.example` verification fails despite TXT on `com.example.com` | TXT placed on wrong domain to check | Place record on `example.com` per guidance for this namespace |
| TXT shows yet key mismatches | Copied wrong key, added spaces, or used another request's key | Recopy key from the exact namespace request |
| Clicked Verify too early, result still fails after DNS fix | Previous NXDOMAIN was cached | Wait for cache expiration, recheck DNS, then retry |
| Record saved in dashboard yet not queryable | Changes not published or updated at wrong provider | Check authoritative nameservers currently used by the domain |
| Account has GitHub namespace yet no organization namespace | Auto-provisioning only grants personal username | Use organization domain or verify appropriate method with Sonatype |
| Cannot register new namespace despite company owning domain | Namespace already verified on another account/organization or tied to OSSRH | Check namespace list, organizations, and legacy accounts |
| `Verification Pending` lasts many hours | DNS not propagated, wrong domain, cache issue, or validation error | Open View History; collect DNS commands and contact Central Support |
| Already Verified yet CI publish rejected | Wrong groupId prefix, token, account, or publication config | Cross-check namespace prefix, publisher permissions, and CI token |

For fast diagnosis, record non-sensitive details: namespace, verified domain, timestamp record was added, record type, DNS output, and Portal status. Do not post verification keys, Portal tokens, passwords, or private keys publicly in tickets, logs, or unsecured chat channels.

## 13. From Verified namespace to first release

Once the namespace transitions to **Verified**, double-check that the groupId the project intends to use falls within the granted prefix.

Example:

| Verified namespace | groupId permitted by prefix |
| --- | --- |
| `com.example` | `com.example` |
| `com.example` | `com.example.platform` |
| `com.example` | `com.example.platform.sdk` |
| `com.example.platform` | `com.example.platform` |
| `com.example.platform` | `com.example.platform.sdk` |

Namespace `com.example.platform` does not grant permission to publish to `com.example` or `com.example.other`. This is a one-way prefix relationship.

Next, the release process still requires separate steps:

1. Prepare a POM with appropriate GAV, project metadata, license, and dependencies.
2. Generate sources/Javadoc and required auxiliary artifacts.
3. Sign artifacts with a securely managed PGP key.
4. Generate a Central Portal publishing token and configure the publishing plugin/tool.
5. Submit deployment, monitor validation, and publish per the Portal workflow.
6. Download published artifacts, verify POM, signatures, and resolution with an independent Maven/Gradle project.

**A Verified namespace only confirms publisher permission for a groupId scope.** It does not automatically generate a POM, sign JARs, issue CI tokens, test artifacts, or release libraries. Do not put the DNS verification key into Maven/Gradle config as a publishing password; the two credentials have different purposes.

## 14. Pre- and post-verification checklist

**Before submitting the request**

- [ ] Chosen groupId/namespace fitting project structure and domain rights.
- [ ] Confirmed organization owns or is authorized to manage the domain.
- [ ] Checked Central Portal account and existing namespaces.
- [ ] Identified authoritative DNS provider and person authorized to create TXT records.
- [ ] Reviewed legacy/OSSRH namespaces or existing organizations.

**Before clicking Verify**

- [ ] Created request for the exact namespace in Central Portal.
- [ ] Copied verification key from the exact request.
- [ ] Created TXT on the exact domain requested by the Portal.
- [ ] Preserved key value verbatim without overwriting other TXT records.
- [ ] Queried public DNS and observed the exact key.
- [ ] Only then confirmed **Verify Namespace**.

**After Verified**

- [ ] Portal status displays `Verified`.
- [ ] Project's groupId falls within the granted namespace prefix.
- [ ] Organization/members have appropriate publish permissions.
- [ ] Account permissions and CI tokens are securely managed.
- [ ] POM, signing, validation, and consumer verification workflows are ready.

## 15. Practice exercises and self-check questions

**Exercise.** A team owns the domain `acme.example` and wants to publish libraries under `example.acme` (hypothetical reverse-DNS namespace). Create a verification and checking plan:

1. Identify the domain the Portal needs to check for the chosen namespace; do not guess from the groupId string.
2. Create the namespace request on Central Portal and copy the verification key.
3. Describe the TXT record including type, host/name, value, and TTL; specify the DNS provider that will create the record.
4. Use `dig` or `Resolve-DnsName` to verify the key exists on the exact domain.
5. Only after the query succeeds, confirm Verify Namespace.
6. Once Verified, build a table of valid groupIds and groupIds outside the prefix.
7. Propose how to manage admins, publisher members, and CI tokens for the organization.

The exercise uses an example domain; do not create real records or register namespaces without domain admin authority.

**Question 1.** Are namespace and groupId always identical?

**Answer:** No. A namespace is a publisher permission scope; groupId is an artifact coordinate. A namespace is a prefix of groupIds permitted for publishing.

**Question 2.** For namespace `com.example`, should TXT be placed on `com.example.com` or `example.com`?

**Answer:** Per Central Portal instructions, the system checks `example.com`. Do not place TXT on `com.example.com` or another arbitrary subdomain.

**Question 3.** Can you click Verify right after adding the record in the DNS dashboard?

**Answer:** You should not. Query DNS to confirm the right key is published on the right domain. Verifying too early can cause NXDOMAIN to be cached and slow the process.

**Question 4.** Having verified namespace `com.example.platform`, can you publish `com.example`?

**Answer:** No. Namespace permissions extend downward to subgroups starting with the verified prefix, not upward to parent namespaces or laterally to sibling branches.

**Question 5.** Does signing in to Central Portal with a GitHub username automatically grant `io.github.<organization>`?

**Answer:** No. Automatic provisioning in supported cases is based on the GitHub username used to sign in; a GitHub organization's namespace is not automatically granted that way.

**Question 6.** Does a Verified namespace replace PGP signatures on artifacts?

**Answer:** No. Namespace governs publisher permissions and provides an added origin signal; PGP signatures verify files against a signing key. Both must be combined along with provenance and artifact content checks.

---

## Official references

- [Sonatype Central Portal — Register a Namespace](https://central.sonatype.org/register/namespace/)
- [Sonatype FAQ — How to set the DNS TXT record](https://central.sonatype.org/faq/how-to-set-txt-record/)
- [Sonatype FAQ — Difference between groupId and namespace](https://central.sonatype.org/faq/namespaces-vs-groupids/)
- [Sonatype — Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/)
- [Sonatype FAQ — Why namespaces are tied to DNS](https://central.sonatype.org/faq/namespaces-and-dns/)

Processes and UI labels may be updated by Sonatype. When performing a real registration, verify against the live instructions in the Central Portal and official documentation at the time of operation.

**Guiding principle:** Choose a namespace based on a domain/account the organization genuinely controls, use the Portal's exact verification key, verify TXT on the right domain before confirming, and manage publisher permissions by organization. This verification step establishes the foundation for publishing artifacts with clear identity and origin; it is one link in the trust chain alongside POMs, signatures, and release verification.
