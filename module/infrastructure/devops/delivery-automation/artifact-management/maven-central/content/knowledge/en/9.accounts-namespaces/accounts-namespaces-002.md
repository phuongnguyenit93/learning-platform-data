# Choosing a Namespace Based on Ownership Rather Than Desired Name

When preparing to release a JVM library to Maven Central, teams often want to choose a short, clean `groupId` that showcases their brand or project name. However, a `groupId` is not merely a label users see in a dependency. It is the publisher-identifying namespace part of Maven coordinates and is tied to artifact publishing permissions.

A domain name, brand, or group name that sounds fitting **does not automatically confer the right to use the corresponding namespace**. Teams must choose a namespace for which they can prove control or obtain authorization from an empowered entity, verify it under the current Maven Central workflow, and maintain that ownership throughout the library's lifecycle.

## 1. What is a namespace in Maven?

A Maven dependency is identified by GAV coordinates:

~~~text
groupId:artifactId:version

Example:
com.acme.platform:date-kit:1.2.0
~~~

Where:

- `groupId` is the namespace of the publisher or product group.
- `artifactId` identifies a specific module within that namespace.
- `version` identifies the release of the module.

By reverse-domain convention, the domain `acme.com` typically leads to the `com.acme` namespace; the team can organize modules under branches such as `com.acme.platform` or `com.acme.security` if that scope is permitted under the publishing system's namespace rules.

A namespace is not:

- A company display name in the admin UI.
- A Java/Kotlin package that must match the `groupId`.
- An artifact name or a Git repository name.
- A string you can pick simply because nobody else appears to be using it.

The package `com.acme.date` can reside in a module with GAV `com.acme.platform:date-kit:1.2.0`. Packages and `groupId` may follow the same naming convention, yet they serve different purposes.

## 2. Why must it be based on ownership?

Maven Central needs to verify that a publisher has authority to use a namespace before allowing publication. This helps users distinguish official artifacts from artifacts published by an unrelated party under a misleading name.

Distinguish three questions:

| Question | Meaning | Required evidence |
| --- | --- | --- |
| Which name does the team want to use? | Preference regarding brand and technical structure | Naming convention proposal |
| Who holds rights to the namespace? | Entity controlling the domain, account, or organization accepted for verification | Actual administrative control and verification proof per Central's workflow |
| Who is allowed to publish? | Account or member granted permission to execute publish | Access rights in the publishing system and valid credentials |

These three concepts are related yet not identical. A developer may be granted permission to publish to a company's namespace without being the domain owner. Conversely, a domain administrator might not have a publishing account or publishing operational permissions.

**Decision rule:** Choose a namespace first based on the entity that can prove control and take responsibility for maintaining it. Only afterward choose the suffix representing the product or technical group.

## 3. Common bases for choosing a namespace

### 3.1. Organization owning a domain name

This is usually the right choice for libraries developed by companies, universities, or organizations:

| Controlled domain name | Reverse-convention namespace | Module example |
| --- | --- | --- |
| `acme.com` | `com.acme` | `com.acme.platform:date-kit:1.2.0` |
| `example.org` | `org.example` | `org.example.tools:json-kit:2.0.0` |
| `dev.acme.vn` | `vn.acme.dev` | `vn.acme.dev.shared:logging:1.0.0` |

The domain names and coordinates above are examples. Only use a corresponding namespace if the organization genuinely controls the domain and Maven Central's verification process accepts that evidence.

Advantages of this naming approach:

- The namespace reflects the organization responsible for the library.
- Multiple modules can be organized by product or department.
- When personnel change, the organization can still retain the domain and namespace governance rights.
- Consumers gain an additional signal to recognize the publishing origin.

Do not infer that having the right to use a brand equals having control over a domain name. A company named Acme that does not administer `acme.com` should not pick `com.acme` just because the name fits its brand.

### 3.2. Individual developer or community project

For individuals without their own domain name, Maven Central may support a namespace tied to developer identity, such as `io.github.<username>` in cases accepted by current policies and verification procedures.

Illustrative example:

~~~text
io.github.devname:date-utils:1.0.0
~~~

Before using it, you must:

1. Check the exact account or organization identity permitted for verification.
2. Read the current Central Portal guidance for that namespace type.
3. Complete the challenge or verification step required by the Portal.
4. Ensure the account can be maintained long term; avoid relying on a personal account about to be deleted or handed over.

Do not assume that every string prefixed with `io.github` is accepted or can be published by just any account. Valid scope must be based on the namespace verified and authorized by the Portal.

### 3.3. Project belonging to another organization

A team may develop a library for a client, partner, or an open-source project owned by another organization. In that case, determine who holds authority to grant the namespace:

- If an organization owns the domain and namespace, explicit authorization from a competent administrator is required.
- If the project belongs to a foundation or community organization, follow that organization's governance rules and release workflow.
- If you are only a contractor or contributor, do not claim a client's domain or organization name as your own namespace.

Code contribution rights, Git repository admin rights, and publishing rights under a namespace are three different kinds of permissions. Having permission to merge pull requests does not inherently grant permission to release official artifacts.

## 4. Choosing a stable namespace scope

After identifying the authorized entity, the team needs to choose a structure broad enough to support current and future modules.

For example, an organization controlling `acme.com` might propose:

~~~text
com.acme
├── com.acme.platform
├── com.acme.security
└── com.acme.data
~~~

Corresponding modules:

~~~text
com.acme.platform:runtime-api:1.0.0
com.acme.security:token-client:2.1.0
com.acme.data:query-core:3.0.0
~~~

This is a guiding structure, not an assertion that every sub-namespace is automatically verified when the root namespace is verified. Before publishing, check the namespace scope recorded by the Portal and the rules applying to sub-namespaces.

Some naming principles:

1. Choose a root namespace tied to a maintainable organization or identity.
2. Only add suffixes for products, platforms, or module groups when there is a clear governance reason.
3. Keep names stable across internal rebrandings; do not use sprint names, temporary project names, or staff names.
4. Avoid creating too many overly similar namespaces for the same organization.
5. Align on capitalization and hierarchy conventions before publishing the first artifact.

A namespace is part of public coordinates. Once users have declared dependencies by GAV, changing the namespace alters the coordinates and requires a migration plan.

## 5. Choices that are easily wrong

| Choice | Why it lacks sufficient basis | How to handle |
| --- | --- | --- |
| Using a well-known company's domain because the library integrates with their product | An integration relationship does not prove domain control or publishing rights | Use a namespace owned by your own organization or obtain valid authorization |
| Using a brand name without owning the domain | Trademark usage rights and DNS control are separate matters | Verify who owns the namespace and clarify usage rights |
| Picking a domain currently for sale but not yet owned | Intent to purchase or an unfinished deal does not prove current control | Proceed only after administrative control is transferred and verified |
| Using a company namespace for a personal library without approval | Can create the impression the artifact is an official company product | Obtain approval or use a valid personal namespace |
| Using an employee's personal GitHub account as the organization's official namespace | The employee may leave the team or lose account control | Prefer organization-maintained namespaces or delegated governance mechanisms |
| Using a namespace closely resembling a famous project | May cause origin confusion or violate usage policies | Choose a distinct, transparent identifier with verifiable rights |
| Creating a new namespace for every module | Fragments publisher identity and increases governance overhead | Use one root namespace and group modules with appropriate suffixes |

In particular, **a name not yet used by others does not mean you have the right to use it**. Checking for duplicates only avoids collisions; it does not replace ownership verification.

## 6. Verifying a namespace in the Maven Central Portal

Maven Central manages namespace verification through the Central Portal publishing system. UI labels and proof methods may change under current policies, so follow the instructions shown inside your account at registration time.

General workflow:

1. **Sign in to the Central Portal** with an account managed by the responsible individual or organization.
2. **Specify the exact namespace** to register, such as `com.acme.platform`. Do not start with a generic display name.
3. **Check requirements and namespace status** in the Portal, including permitted scope and whether the namespace is already verified or owned by another entity.
4. **Choose a supported verification method** for that namespace. The Portal will guide how to prove control, such as via DNS configuration or an accepted account/organization identity.
5. **Execute the challenge verbatim** per the value, location, and timeframe requested by the Portal. Do not modify record contents yourself or reuse evidence from another namespace.
6. **Wait for system verification** and check status. If it fails, check domain name, record, DNS permissions, and namespace scope before retrying.
7. **Record the owner and authorized publishers** in internal governance processes.

You should not copy an old verification guide and apply it blindly to every account. The Central Portal is the authoritative source for valid methods and evidence for a specific namespace.

### If verifying via DNS

When the Portal requires proving DNS control:

- The domain's DNS administrator must be able to create or update records per the exact instructions.
- Use the exact record name, record type, and challenge value provided by the Portal.
- Verify the record is published and externally queryable before requesting re-verification.
- Do not delete the verification record before understanding the Portal's retention requirements or organizational process.

Illustrative example, not a usable real challenge value:

~~~text
Domain: acme.com
Planned namespace: com.acme
Evidence: DNS record per Central Portal's specific instructions
~~~

Adding an arbitrary TXT record does not confer publishing rights. The value used must be the challenge bound to the namespace and account being verified.

### If verifying via account identity

Certain namespace types can be tied to an account or organization on a code hosting platform. In that case, verify:

- The exact account identifier required by the Portal.
- Ownership or organizational admin rights.
- The namespace scope permitted by that evidence.
- Ability to maintain the account and transfer admin rights later.

Do not assume personal account verification automatically permits publishing under another organization's namespace.

## 7. Distinguishing namespace, account, and publishing permissions

In a release workflow, three governance layers usually need separate attention:

| Layer | What does it manage? | Question to check |
| --- | --- | --- |
| Namespace | Identity and groupId scope permitted for publishing | Which organization/individual proves rights to use the namespace? |
| Portal account | Person or organization signing in and managing publishing details | Who owns the account, who has administrative rights? |
| Credentials/publish permissions | Ability to authenticate and submit artifacts to the system | Which permissions are granted to CI or publishers, and how are tokens protected? |

Example: the Acme organization owns the `com.acme` namespace. A maintainer granted permission to operate releases can generate a token for CI per internal procedures. That person does not need to own the domain, yet publish permissions must come from an authorized entity.

### Governance principles for teams

- Maintain at least one organizational entity able to take over namespace administration when personnel change.
- Grant publish permissions by role and need; never share personal passwords or tokens among multiple people.
- Use dedicated credentials for CI, stored in a secret store with limited scope.
- Have a process to revoke tokens when staff, contractors, or CI systems cease to be authorized to publish.
- Document who approved the namespace, who manages DNS/accounts, and who is responsible for releases.

Namespace governance is part of the software supply chain. If ownership depends solely on a non-transferable personal account, the organization risks losing the ability to maintain future releases.

## 8. Impact of choosing the wrong namespace or changing namespaces

Suppose a library initially publishes under:

~~~text
com.acme.platform:date-kit:1.2.0
~~~

Later the team discovers it lacks rights to this namespace and wants to switch to:

~~~text
io.github.acme-team:date-kit:1.2.1
~~~

These are **different coordinates**. Users declaring the old GAV will not automatically receive the new release simply because the source code is the same. Consequences may include:

- Applications must change dependency coordinates.
- BOMs and dependency management must be updated.
- Documentation, examples, pipelines, and SBOMs must reflect the new namespace.
- Already-released applications may still reference the old coordinates.
- Migration announcements and an appropriate support plan are needed.

Maven has a POM relocation mechanism in some cases to advertise new coordinates. This mechanism must be configured and tested carefully; it does not turn two GAVs into a single identifier and does not replace notifying consumers.

Therefore, verify namespace rights **before publishing the first release**. Fixing mistakes after coordinates are already in use incurs costs for both publishers and consumers.

## 9. Context-based decision examples

### Scenario A: Company with its own domain

Acme owns and administers `acme.com` and has a Platform team releasing shared libraries.

Recommendation:

~~~text
Root namespace: com.acme
Module:         com.acme.platform:runtime-api:1.0.0
Managing entity: Acme
~~~

Before use, someone with domain admin rights coordinates verification on the Central Portal. The Platform team publishes only after the namespace is verified and accounts are authorized.

### Scenario B: Individual maintaining an open-source library

A maintainer without their own domain wants to release a utility library.

Recommendation:

~~~text
Planned namespace: io.github.devname
Module:            io.github.devname:date-utils:1.0.0
Managing entity:   account/identity accepted by Central Portal
~~~

The maintainer must check the current verification method and account maintainability. If the project later moves to an organization, evaluate namespace rights and a migration plan before changing coordinates.

### Scenario C: Contractor developing a library for a client

A contractor has commit rights to the client's repository yet does not own the client's domain.

Recommendation:

- Do not register a namespace based on the client's domain yourself.
- Ask the client to verify the namespace and grant publish permissions to authorized people or CI.
- If the client does not want to manage releases, agree on another entity that holds namespace rights and long-term responsibility.

### Scenario D: Community project with multiple maintainers

A team has many contributors and does not want the namespace tied to one individual.

Recommendation:

- Identify the responsible organization or legal/community entity.
- Use a namespace controlled by the organization or an organizational identity mechanism supported by Central.
- Have at least two maintainers authorized to operate governance processes if organization policy permits.
- Use publishing accounts/credentials under a controlled workflow, not tied to a single personal machine.

## 10. Pre-release namespace selection workflow

Teams can use the following workflow during library preparation:

1. **Identify the publishing entity:** company, community organization, or individual responsible for the artifact.
2. **List ownership evidence:** domain name, DNS admin rights, account/organization, or appropriate authorization documents.
3. **Propose namespace by convention:** reverse domain name or use a Central-accepted identity form; do not start from a desired brand name.
4. **Design hierarchy:** choose root namespace and suffixes for modules; verify the actual granted namespace scope.
5. **Verify on Central Portal:** follow the current challenge and instructions, and record verification status.
6. **Assign publish permissions:** determine admin accounts, maintainers, and CI; issue credentials under least privilege.
7. **Configure coordinates in build:** set the corresponding groupId/group in the POM or Gradle publication; inspect the generated POM.
8. **Pre-release check:** verify every module uses the intended namespace and repository path.
9. **Keep records:** log namespace owner, verification evidence, administrators, review date, and handover process.

A simple internal record might include:

| Field | Value to record |
| --- | --- |
| Publishing entity | Responsible organization or maintainer name |
| Verified namespace | groupId string and scope recorded by Central Portal |
| Verification basis | Type of evidence and where managed, without storing secrets/tokens in docs |
| DNS/account owner | Administrative group or role |
| Authorized releasers | Authorized maintainers/CI |
| Review date | Date permissions and contact info were verified |
| Handover plan | How to retain the namespace when staff or organization changes |

## 11. Practice exercises

### Exercise 1: Desired name or controlled domain?

A team wants to publish under `com.acme` because the company name is Acme. However, the company does not administer the `acme.com` domain; that domain belongs to another entity.

**Question:** Should the team pick that namespace?

**Answer:** You should not base it solely on the company name. The team must choose a namespace for which it can prove control or obtain authorization from a competent entity, then verify it via the Central Portal workflow. A brand name does not automatically create rights to a namespace.

### Exercise 2: Distinguishing namespace and package

Source code uses package `com.acme.date`, yet the team verified namespace `org.example.tools`.

**Question:** Is it mandatory to rename packages to match the namespace?

**Answer:** No. Package and groupId are two different concepts. However, teams should choose consistent, clear conventions and avoid confusion about library origin.

### Exercise 3: Contractor rights

A contractor has push access to a client's repository yet does not administer the client's DNS or Central Portal account.

**Question:** Can the contractor independently publish under a namespace derived from the client's domain?

**Answer:** Not solely based on code push rights. The client or authorized entity must verify the namespace and grant appropriate publish permissions. Code contribution rights do not equal namespace ownership.

### Exercise 4: Personal account leaving the organization

An official company library uses a namespace tied to an employee's personal GitHub account. That employee is about to leave the company.

**Question:** What is the main risk and how should it be handled?

**Answer:** The organization may lose the ability to maintain governance or verification of the namespace when account control changes. Review transfer mechanisms supported by Central, establish a responsible organizational entity, and assess the impact if GAV migration is required. Do not assume a personal namespace can change owners without a process.

### Exercise 5: Changing namespace after release

A module is already declared by users under `com.acme.platform:date-kit:1.2.0`. The team wants to switch to `io.github.acme-team:date-kit:1.3.0`.

**Question:** Are the two coordinates treated as the same artifact? What do users need to do?

**Answer:** These are two different coordinates because groupId changed. Users must update their dependencies or follow migration instructions; publishers may consider POM relocation if appropriate, yet must still announce the change and test compatibility.

A suitable namespace is one where the publisher can **prove right of use, maintain governance control, and take long-term responsibility**. Choosing on that basis before releasing keeps GAVs stable, prevents origin confusion, and reduces dependency migration costs once the library is widely adopted.
