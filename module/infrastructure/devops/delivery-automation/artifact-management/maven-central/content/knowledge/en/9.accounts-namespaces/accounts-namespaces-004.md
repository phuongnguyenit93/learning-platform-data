# Verifying a Namespace Tied to a Code Hosting Account Using Supported Methods

## 1. What does a namespace prove?

Before publishing a JVM library to Maven Central, a publisher must have permission to publish under a verified **namespace**. In Maven coordinates, the namespace is typically the root part of `groupId`, such as `com.example` or `io.github.myusername`. Artifacts sharing a namespace form a group of libraries with a recognizable origin.

Namespaces help consumers distinguish official libraries from artifacts published by another account claiming to represent an organization or project. If anyone could publish under `org.apache` or `com.google`, users would struggle to tell which artifacts genuinely belong to the intended publisher. Therefore, the Central Portal requires publishers to prove control over the corresponding domain or code hosting account before granting permissions for a namespace.

In this lesson, learners focus on namespace verification tied to accounts on source code hosting services (code hosting). Sonatype Central Portal's current workflow supports personal namespaces tied to GitHub, GitLab, Gitee, and Bitbucket. Some GitHub accounts may also be automatically provisioned a personal namespace when registering with GitHub.

After this lesson, learners can:

1. Distinguish Central Portal login account, namespace, `groupId`, and publish permissions.
2. Choose the right personal namespace per supported code hosting service.
3. Create a temporary public repository named identically to the Verification Key to prove account control.
4. Monitor verification status and handle cases that cannot be verified automatically.
5. Understand the limits of namespace verification and how to manage publish permissions after verification.

## 2. Separating account, namespace, and publishing permissions

These concepts are related yet not synonymous:

| Concept | Meaning | Example |
| --- | --- | --- |
| Central Portal account | Identity used to sign in and manage publishing activity on the Portal | Account created with email/password or social login |
| Code hosting account | Identity on a source code hosting service, used as evidence to prove control of a personal namespace | GitHub, GitLab, Gitee, or Bitbucket username |
| Namespace | Publisher-identifying prefix in Maven Central | `io.github.myusername` |
| `groupId` | GAV component starting with an authorized namespace | `io.github.myusername.tools` |
| `artifactId` | Name of an artifact within the namespace | `report-core` |
| `version` | Version of the artifact | `1.4.0` |
| Publisher permission | Permission to publish artifacts under the corresponding namespace | Account granted publisher permission in an organization |

Coordinates `io.github.myusername:report-core:1.4.0` have three GAV components. Namespace `io.github.myusername` defines the publisher scope; `report-core` identifies the artifact; `1.4.0` identifies the version. One namespace can contain multiple artifacts and child `groupId`s, depending on the scope granted by the Portal.

**Being able to sign in to the Central Portal does not automatically mean having permission to publish every `groupId`.** Conversely, a GitHub account can be the basis for namespace verification yet does not replace a Central Portal account, publishing token, signing key, or CI/CD access rights.

## 3. Choosing a namespace by code hosting account

Central Portal has guidelines for personal namespaces based on account names on the following services:

| Service | Personal namespace | Sample verification repository |
| --- | --- | --- |
| GitHub | `io.github.myusername` | `github.com/myusername/VERIFICATION_KEY` |
| GitLab | `io.gitlab.myusername` | `gitlab.com/myusername/VERIFICATION_KEY` |
| Gitee | `io.gitee.myusername` | `gitee.com/myusername/VERIFICATION_KEY` |
| Bitbucket | `io.bitbucket.myusername` | `bitbucket.org/myusername/VERIFICATION_KEY` |

In the table, `myusername` is the real account name on the corresponding service; `VERIFICATION_KEY` is the exact value the Central Portal issues for the namespace request. Do not create a repository with the literal string `VERIFICATION_KEY`.

### 3.1. Personal namespace vs. organizational namespace

The temporary repository verification workflow described above fits a **personal groupId** tied to a personal account name. For example, GitHub account `myusername` can use namespace `io.github.myusername`.

For GitHub, Sonatype may automatically grant the `io.github.<username>` namespace when a user registers on the Central Portal with that exact GitHub account. This automation applies only to the username used to sign in; you should not infer that `io.github.<organization>` is also automatically granted. If you need to publish under an organizational namespace or custom domain, use the verification method specified by the Portal, usually domain verification via DNS or an appropriate organization/claim namespace process.

If the project belongs to an organization, agree from the start on who owns the namespace and who is granted publish permissions. Do not pick one maintainer's personal namespace when the project actually belongs to a company or community needing long-term ownership.

### 3.2. When should a domain-based namespace be used?

If an organization controls a domain, a reverse-domain namespace can be used instead of a personal namespace. For example, control over `example.com` can serve as the basis for namespace `com.example` and sub-namespaces like `com.example.platform`.

During DNS verification, Central Portal checks the **exact domain corresponding to the namespace**. For `com.example`, the system checks domain `example.com`; not `com.example.com`, `maven-central.example.com`, or another variant. If a domain is the organization's ownership basis, prefer letting the namespace reflect the domain the organization genuinely controls.

DNS verification is an important alternative when a project does not fit a personal code hosting namespace, such as needing a brand or company namespace.

## 4. Verifying a namespace with a public repository

### 4.1. Preparation before creating a request

Before starting, the person executing the process needs to:

- Have a Central Portal account and access to the registered email if account support is needed.
- Be able to sign in to the code hosting account intended as the verification basis.
- Control permissions to create a public repository under that exact username.
- Choose the right namespace per service and username.
- Check whether the namespace belongs to an organization, domain, or has already been registered previously.

The verification repository must be **public** so the verification system can access it. A private repository or a repository under a different account does not prove control of the required username.

### 4.2. Creating a namespace request in the Central Portal

General workflow:

1. Open `https://central.sonatype.com` and sign in with your Central Portal account.
2. Open the account menu or namespace management area per the current UI.
3. Select **Add Namespace**.
4. Enter the exact personal namespace, e.g. `io.gitlab.myusername`.
5. Submit the request and open the details of the newly created namespace.
6. Check the verification method displayed by the Portal and copy the **Verification Key**.

New requests usually start in the **Unverified** state. Creating a request does not mean the namespace has already been granted publish permissions.

### 4.3. Creating a repository with the exact Verification Key

When the Portal provides code hosting verification:

1. Sign in to the exact code hosting account matching the namespace.
2. Create a new **public** repository under that account.
3. Name the repository identically to the Verification Key issued by the Portal, preserving exact characters, hyphens, and letter casing if any.
4. The repository may be left empty; its purpose is to prove the requester has permission to create public content under that account.
5. Open the repository's public URL in a logged-out browser window to confirm outsiders can view it.
6. Return to the Central Portal and select the **Verify Namespace** action per on-screen instructions.

Illustrative example: Portal issues key `central-verify-7f3a9c`. GitHub user `myusername` creates a public repository at:

`https://github.com/myusername/central-verify-7f3a9c`

This is only a hypothetical key to illustrate naming. When doing it for real, use the value issued by the Portal for the request being verified; do not invent keys or reuse keys from other namespaces.

Once verification succeeds and the namespace is registered, the temporary repository can be deleted if it has no further purpose. If you want to keep it as operational evidence, make sure it does not cause confusion with the main source code repository.

### 4.4. Statuses to monitor

| Status | Meaning | Action needed |
| --- | --- | --- |
| Unverified | Namespace request created yet ownership proof step not completed | Check the method provided by the Portal, create a public repository with the exact key, or configure DNS TXT |
| Verification Pending | User confirmed starting verification | Wait for system verification; recheck key, URL, and public accessibility if errors occur |
| Verified | Namespace verified | Check publish permissions and proceed to prepare artifacts per the Central Portal workflow |

Status names may change across UI versions. Rely on the statuses and instructions currently shown on the Central Portal at execution time.

## 5. Distinguishing code hosting verification from DNS verification

Both methods prove control over a namespace, yet use different evidence:

| Criterion | Code hosting verification | DNS verification |
| --- | --- | --- |
| Evidence | Public repository under the account with matching username, named after the Verification Key | DNS TXT record containing the Verification Key |
| Typical scope | Personal namespaces on GitHub, GitLab, Gitee, Bitbucket | Reverse-domain namespaces under a domain controlled by an individual/organization |
| Where operated | Source code hosting service | DNS registrar or DNS/hosting provider |
| Key checks | Right account, right repository name, public, accessible | Right root domain checked by Portal, exact TXT value, DNS updated |
| After verification | Temporary repository can be deleted | TXT record can be kept or removed per instructions and organizational policy |

With DNS, do not click verify before the TXT record has been added and is queryable. Sonatype warns that NXDOMAIN responses can be cached, slowing verification even after the user updates DNS. With code hosting, the same principle applies: do not request Portal verification before the public repository exists and is accessible.

Do not substitute one method for another if the Central Portal does not offer that option for the namespace request. If the UI shows a DNS key, creating a repository with the key does not satisfy the DNS requirement; if the Portal specifies code hosting, creating a TXT record on a domain does not prove control of the right code hosting account.

## 6. From a Verified namespace to publish permissions

Namespace verification answers **who has the basis to control the namespace**, yet publishers still need to complete other tasks:

1. Ensure the Central Portal account has publisher permission for the namespace.
2. If the namespace belongs to an organization, have the organization admin manage members and namespace access rights.
3. Generate publishing tokens or credentials per Central Portal guidance when configuring CI/CD.
4. Prepare GAV, POM, source/Javadoc artifacts, signatures, and required metadata.
5. Verify the release candidate before submitting a release via a compatible publishing tool/plugin.

In an organizational model, namespaces can be attached to an organization. Admins can invite members and manage namespace permissions via Portal-supported features. Members should only be granted permissions needed for release work; do not share personal passwords or private keys in place of permission management.

**A Verified namespace does not mean artifacts are approved for quality or safety.** Nor does it generate publishing tokens, sign JARs, verify dependencies, or guarantee a valid POM. It is a naming-rights control step in the release chain.

### Do not confuse Verification Key with credentials

A Verification Key is a value used in the namespace control verification step. It is not:

- A Central Portal login password.
- A publishing token used in CI/CD.
- A PGP/OpenPGP private key for signing artifacts.
- A password for a GitHub/GitLab/Gitee/Bitbucket account.

Do not put passwords, publishing tokens, or private signing keys into public repositories, including temporary verification repositories. Sonatype's support documentation also states support does not ask users to send these secrets to prove identity.

## 7. Common scenarios and troubleshooting

| Scenario | Possible cause | Resolution |
| --- | --- | --- |
| Namespace request created yet stays Unverified | Repository not created, repository is private, or name does not match key | Check key character-by-character, verify public URL and exact username |
| Portal cannot find verification repository | Repository is under another account or wrong service | Create repository under the exact account tied to the namespace |
| Repository created yet verification fails | Not public, repository unreachable, or request uses another namespace | Open URL while logged out, recheck namespace and Verification Key |
| Signed in with GitHub yet automatic namespace missing | Central Portal account was not created/signed in with matching GitHub or provisioning did not occur | Check login method and username; contact Central Support if still missing |
| Want to use `io.github.organization` | Automatic mechanism supports only the GitHub username used to sign in | Use an appropriate domain/namespace or ask Central Support about organization options |
| Domain namespace rejected | TXT placed on wrong domain, wrong key, or DNS not updated yet | Cross-check the root domain Portal checks and wait for DNS update |
| Namespace already exists or collides with old namespace | Namespace may belong to another publisher or legacy OSSRH workflow | Verify right account; check existing namespaces and contact Central Support |
| Namespace Verified yet CI cannot publish | Missing publisher permission, wrong token, wrong server config, or artifact fails requirements | Check organization access, publishing credentials, and publishing tool logs |

If you followed official instructions yet status does not change or the request errors out, record the namespace, status, public repository URL, and reproduction steps to send to Central Support. Do not send passwords, publishing tokens, or private keys in support tickets.

## 8. End-to-end example: GitLab maintainer verifying a personal namespace

Suppose a maintainer has GitLab account `minh-dev` and wants to release library `client-core`.

**Step 1 — Choose coordinates:** the maintainer picks personal namespace `io.gitlab.minh-dev`; intended GAV may be `io.gitlab.minh-dev:client-core:1.0.0`.

**Step 2 — Create request:** the maintainer signs in to Central Portal, adds namespace `io.gitlab.minh-dev`, and receives Verification Key `central-verify-ab12cd` (hypothetical value).

**Step 3 — Prove account control:** the maintainer creates public repository `https://gitlab.com/minh-dev/central-verify-ab12cd`. The repository may remain empty.

**Step 4 — Request verification:** the maintainer reopens the namespace request in the Portal, checks the key, and clicks Verify Namespace per instructions.

**Step 5 — Check result:** once status transitions to Verified, the maintainer confirms the account's publish permissions and proceeds to prepare POM, sign artifacts, and configure publishing tools.

**Step 6 — Clean up temporary repository:** after the namespace is verified and registered, the maintainer can delete the repository used solely for proving ownership.

In this example, the verification repository is not where `client-core` source code is stored, and a Verified namespace does not automatically release GAV `io.gitlab.minh-dev:client-core:1.0.0`. Build, test, signing, and publishing steps still need to be executed separately.

## 9. Practice exercises and self-check questions

### Exercise 1 — choosing an appropriate namespace

A maintainer has the following options:

- Personal project on GitHub with username `dev-lan`.
- Personal project on GitLab with username `lan-team`.
- Project belonging to a company with domain `example.org`.
- Project belonging to a GitHub organization.

Propose an appropriate namespace for each case, specifying which cases can use a personal groupId by code hosting and which require domain verification or organizational permission confirmation. Explain why `io.github.<organization>` should not be assumed to be granted automatically.

### Exercise 2 — simulating verification

Suppose Central Portal creates namespace request `io.gitee.demo-user` and issues Verification Key `central-verify-123xyz`.

1. Write the public repository URL to create under Gitee account `demo-user`.
2. State three things to check before clicking Verify Namespace.
3. Explain why a private repository or a repository placed under another account is insufficient proof.
4. State when the temporary repository can be deleted.

### Exercise 3 — diagnosing an unverified namespace

A team signs in to Central Portal with email/password, creates namespace `io.github.acme-team`, and creates repository `github.com/acme-team/verification-key`. The Portal cannot verify it.

Identify the possible wrong assumptions: the namespace uses an organization name instead of a personal username; the repository name may not match the issued Verification Key; the Central Portal account and GitHub are not automatically linked as when registering via GitHub. Propose how to switch to a suitable namespace or domain verification method supported by the Portal.

### Self-assessment questions

1. How does a namespace differ from `artifactId` and `version`?
2. What right does namespace verification via code hosting prove?
3. Which four code hosting services does Sonatype list for personal namespaces?
4. Where must the Verification Key be placed in the verification repository?
5. Why can `io.github.<username>` be automatically granted while an organization namespace cannot be inferred the same way?
6. Does a Verified namespace mean the account already has a publishing token and signing key?
7. When verifying via DNS, why must the exact root domain corresponding to the namespace be used?

## 10. Official references

- [Sonatype Central Portal — Register a Namespace](https://central.sonatype.org/register/namespace/): namespace selection rules, personal namespaces by GitHub/GitLab/Gitee/Bitbucket, verification via public repository and DNS TXT.
- [Sonatype — Register to Publish via the Central Portal](https://central.sonatype.org/register/central-portal/): creating a Portal account and starting namespace registration.
- [Sonatype — Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/): managing members, admin/member roles, and namespace access rights in an organization.
- [Sonatype — Why are namespaces tied to DNS or repository hosts?](https://central.sonatype.org/faq/namespaces-and-dns/): why namespace control is tied to domains or repository hosting accounts.
- [Sonatype — Support](https://central.sonatype.org/pages/support/): how to request help when verification or publish permission management encounters errors.

Central Portal UI and workflows may be updated. When performing a real operation, follow the method shown for your specific namespace request and current Sonatype documentation.
