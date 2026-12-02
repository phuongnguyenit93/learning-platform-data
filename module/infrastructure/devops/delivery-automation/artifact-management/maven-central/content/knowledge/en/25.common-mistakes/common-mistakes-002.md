# Using an Unauthorized groupId or Confusing It with a Mandatory Package Name

## 1. Understanding GAV, groupId, and namespace

A Maven artifact is identified by three components:

- **groupId:** the group or project scope publishing the artifact.
- **artifactId:** the specific component name within that group.
- **version:** the version of the component.

The three values form the GAV coordinates:

~~~text
com.example.libs:slugify-core:1.2.0
|----------------|------------|---|
     groupId      artifactId version
~~~

In Maven Central, `groupId` is also tied to publishing permissions. A publisher must be granted permission on an appropriate **namespace** before releasing. A namespace is usually verified via domain DNS or an account on a source code hosting service. The namespace serves as the publisher permission control mechanism and typically acts as the prefix for the groupIds a publisher is allowed to use.

These are two different questions:

1. **Is the coordinate name reasonable?** This is a GAV design decision for the project.
2. **Does the account have permission to publish that coordinate?** This is a Central namespace and authorization issue.

A groupId that looks like a company name or Java package does not prove the publisher has permission to use it. Similarly, a Java package existing in source code does not grant permission to publish the corresponding namespace.

~~~mermaid
flowchart TD
    A["Choose GAV coordinates"] --> B["groupId"]
    B --> C{"Managed by publisher namespace?"}
    C -->|No| D["Not allowed to publish this groupId"]
    C -->|Yes| E["Check user / organization permissions"]
    E --> F{"Has publisher permission?"}
    F -->|No| G["Grant permission to the right account / organization"]
    F -->|Yes| H["Verify POM and artifacts"]
    H --> I["Build, sign, and upload"]
    J["Java package in source"] -. "does not grant publish permission" .-> B
~~~

## 2. groupId is not a mandatory Java package name

A common misconception is thinking that if the source code declares the package:

~~~java
package io.acme.slugify;
~~~

then the POM must declare:

~~~xml
<groupId>io.acme.slugify</groupId>
~~~

This is not true. `groupId` is the coordinate of the artifact in the repository; the Java package is the namespace of classes at the source/bytecode level. They can follow the same convention for easy recognition, but Maven does not require them to be identical.

Structurally valid example:

~~~xml
<groupId>com.acme.platform</groupId>
<artifactId>slugify-core</artifactId>
<version>1.2.0</version>
~~~

While the source code may use:

~~~java
package io.acme.text.slug;
~~~

The JAR may contain the class at:

~~~text
io/acme/text/slug/Slugifier.class
~~~

Meanwhile, Maven Central stores the artifact according to its coordinates:

~~~text
com/acme/platform/slugify-core/1.2.0/
  slugify-core-1.2.0.pom
  slugify-core-1.2.0.jar
~~~

These two paths serve different purposes:

| Component | Used to | Example |
| --- | --- | --- |
| groupId | Identify the artifact group and build the repository path | com.acme.platform |
| artifactId | Identify the component within the group | slugify-core |
| version | Select the release | 1.2.0 |
| Java package | Identify classes in source and bytecode | io.acme.text.slug |
| Class path in JAR | Class path after compilation | io/acme/text/slug/Slugifier.class |

There is no rule requiring `groupId` to equal the Java package. You may choose a Java package matching `groupId` for consistency; this is a design choice, not a Maven Central requirement.

### 2.1. Naming conventions do not equal ownership

Apache Maven recommends that `groupId` generally follow a reverse domain name controlled by the organization, for example:

~~~text
example.com       -> com.example
acme.io           -> io.acme
platform.acme.io  -> io.acme.platform
~~~

This convention helps keep `groupId` unique and makes project origin easy to recognize. However, writing a reverse-domain string yourself does not grant publishing permission. The publisher must still verify the corresponding namespace and be granted permission in Central.

Sonatype also notes that `groupId` does not have to match the Java package structure. For domains with hyphens, such as `my-domain.com`, the namespace can be `com.my-domain`; hyphens are accepted in `groupId` and do not force the project to rename Java packages to match the namespace.

## 3. How does a namespace control publishing permissions?

### 3.1. A namespace is a permission scope, not a source package prefix

Suppose an organization controls the domain `example.com` and has verified the namespace:

~~~text
com.example
~~~

A publisher granted permission on this namespace can publish groupIds under that branch, for example:

~~~text
com.example
com.example.libs
com.example.platform
com.example.platform.testing
~~~

However, this namespace does not grant permission for groupIds outside the branch:

~~~text
org.example
com.acme
net.example
~~~

For example, if the source code uses package `io.example.libs`, that does not automatically allow the publisher to publish groupId `io.example.libs`. To use this groupId, the publisher needs a valid namespace and the corresponding permission.

### 3.2. Permissions on parent and child namespaces

Central supports organizing namespaces in a parent/child relationship. A publisher granted permission on a parent namespace is typically allowed to publish child namespaces beneath it. The reverse is not automatically true.

| Granted permission | Publishable groupId | GroupId not inferred from this permission |
| --- | --- | --- |
| com.example | com.example, com.example.libs, com.example.platform.tools | org.example |
| com.example.libs | com.example.libs, com.example.libs.parser | com.example, com.example.platform |
| io.github.myuser | io.github.myuser and child groupIds under that namespace | io.github.otheruser |

Therefore, if an account only has permission on `com.example.libs`, it cannot use that permission to publish `com.example` or `com.example.platform`.

Do not create arbitrary child namespaces just to make `groupId` match a package. Choose a namespace that reflects actual ownership and the project's publisher governance model.

### 3.3. Domain-based namespaces

For domains owned by an organization:

| Controlled domain | Commonly used namespace |
| --- | --- |
| example.com | com.example |
| acme.io | io.acme |
| my-domain.com | com.my-domain |
| www.springframework.org | org.springframework |

Sonatype gives the example of `subdomain.example.com` mapping to `com.example`. Follow the namespace that the Portal allows you to register and verify; do not assume every subdomain can create an independent child namespace.

Sonatype requires proving domain control via a DNS TXT record. The Verification Key issued in the Central Publisher Portal must be placed on the exact domain Sonatype asks to verify.

For example, for the namespace `com.example`, the verified domain is `example.com`. Do not place the TXT record on another domain just because its name looks close to the `groupId`.

### 3.4. Source code hosting service namespaces

For supported code hosting services, individual publishers can use a namespace tied to their username, for example:

~~~text
GitHub:    io.github.myusername
GitLab:    io.gitlab.myusername
Gitee:     io.gitee.myusername
Bitbucket: io.bitbucket.myusername
~~~

This mechanism verifies account/repository control. It does not mean every Java package starting with `io.github.myusername` can automatically be published from any account; the publisher still needs to register and be granted the appropriate namespace in the Portal.

## 4. Common mistakes when choosing a groupId

| Mistake | Example | Why it is wrong | Fix |
| --- | --- | --- | --- |
| Using an uncontrolled domain | Choosing `org.vendor` even though the organization only controls `acme.io` | Cannot prove namespace ownership | Use a namespace from a domain/account the publisher actually controls |
| Thinking the Java package dictates `groupId` | Package `io.acme.parser`, so setting groupId `io.acme.parser` without having the namespace | Package does not grant publish permission | Choose a groupId under a verified namespace; keep the package per source design |
| Reversing the domain in the wrong order | `acme.io` as `acme.io` instead of `io.acme` | Does not follow reverse-domain convention | Use `io.acme` and verify domain `acme.io` |
| Using an overly broad groupId | `com` or `org` | Does not reflect specific ownership, prone to collisions | Use a specific namespace tied to domain/account |
| Using a third-party namespace | `com.google.mytool` without permission from Google | Resembling another organization's name does not grant rights | Use your own namespace or request official permission |
| Confusing `artifactId` with `groupId` | `slugify-core` used as `groupId` | Loses group structure and easily collides | Separate `groupId` and `artifactId` per GAV |
| Using a child groupId outside the permission scope | Only having `com.acme.libs` but publishing `com.acme.platform` | Child namespace does not grant upward permission to parent/sibling branches | Request proper permission or change groupId to match the granted namespace |
| Using the wrong account | Namespace belongs to an old OSSRH account, but logging in with a new social account | Permissions may be attached to another account | Log in with the right account or ask Support to reconcile |
| Changing `groupId` arbitrarily after publishing | 1.2.0 from `com.acme.libs` to `io.acme.libs` | New coordinates are a different dependency for consumers | Plan a migration, publish new coordinates, and guide consumers to migrate |
| Changing packages just to match `groupId` | Moving all packages from `io.acme` to `com.acme` | Creates unnecessary breaking changes | Keep packages if the API does not need to change; `groupId` is independent of packages |

## 5. How to choose the right groupId before creating a project

Follow these steps in order to avoid designing GAVs around a namespace the publisher does not control.

### Step 1 — Identify the actual publisher

Answer these questions:

- Is the artifact published by an individual, a company, or an open-source organization?
- Who controls the domain or code hosting account?
- Who is responsible for maintaining the namespace and granting permissions to publishers?
- Which Central Publisher Portal account will perform the upload?
- Does the namespace need to be split into parent/child namespaces to separate permissions?

Do not use a customer's, vendor's, school's, or employer's domain if the publishing organization is not authorized to control that namespace.

### Step 2 — Choose a namespace based on proof of ownership

Examples:

- Company owns `acme.io`: consider `io.acme`.
- Personal project using GitHub username `myusername`: consider `io.github.myusername`.
- Organization owns `example.com`: consider `com.example`.

Reverse domain naming is a naming convention; proof of ownership and Verified status in the Portal are the basis for publishing permission.

### Step 3 — Check namespace permissions in the Portal

In the Central Publisher Portal:

1. Open **View Namespaces**.
2. Check whether the desired namespace is in the list.
3. Confirm the status is **Verified**.
4. Check that the current account has publisher permission on the namespace.
5. If part of an organization, confirm the user is a member of the right organization and has been granted permission.
6. If the namespace has a parent/child relationship, confirm `groupId` falls within the granted branch.

If the namespace is not Verified, complete DNS TXT or code-host verification before releasing. If the namespace is Verified but the account lacks permission, resolve membership/permission instead of editing the POM.

### Step 4 — Choose groupId for the product and artifactId for the component

An organization can choose `groupId` by product or functional domain:

~~~text
io.acme.platform
io.acme.platform.security
io.acme.platform.observability
~~~

`artifactId` identifies each component:

~~~text
io.acme.platform:core
io.acme.platform:security-client
io.acme.platform:metrics-exporter
~~~

This grouping helps consumers understand that related artifacts belong to the same ecosystem. Do not put class names or full package paths into `artifactId` if they do not help identify the component.

### Step 5 — Verify the final GAV

Example POM:

~~~xml
<groupId>io.acme.platform</groupId>
<artifactId>security-client</artifactId>
<version>2.4.0</version>
~~~

Before publishing, confirm:

- `groupId` belongs to a Verified namespace.
- The user/organization has publish permission on the namespace.
- `artifactId` accurately describes the component and does not collide with another component in the same `groupId`.
- `version` is the intended release version.
- All modules in the same release use consistent GAVs.

## 6. Checking groupId and Java packages in the same project

A project can keep Java packages stable across many versions even if `groupId` is redesigned, or it can use multiple packages in a single artifact. For example:

POM:

~~~xml
<groupId>com.acme.platform</groupId>
<artifactId>text-normalizer</artifactId>
<version>1.0.0</version>
~~~

Source:

~~~java
package io.acme.text;

public final class Normalizer {
    public String normalize(String input) {
        return input.trim();
    }
}
~~~

Another artifact in the same group may contain multiple packages:

~~~text
io/acme/text/Normalizer.class
io/acme/text/unicode/UnicodeRules.class
io/acme/text/internal/Cache.class
~~~

There is no need to create a separate `groupId` for each package. `groupId` and `artifactId` partition published components; packages partition classes and APIs inside a component.

### 6.1. When should groupId and package be aligned?

You can use the same reverse-domain base when:

- The organization wants unified product branding.
- Public packages are newly designed and have no existing compatibility commitments.
- There is no technical or historical reason requiring a different package.

Example:

~~~text
groupId:      com.acme.platform
Java package: com.acme.platform.text
~~~

This is an easy-to-understand convention, but it does not make the package a namespace verification requirement.

### 6.2. When should you NOT change packages?

Do not change packages just to make them look like `groupId` if:

- The library is already published and consumers import the old package.
- Backward API compatibility is a product requirement.
- The package reflects a project name or standard independent of the publishing organization.
- A single artifact bundles classes from multiple packages or source projects.

Changing packages can break consumer compilation or cause binary incompatibility. Changing `groupId` also changes dependency coordinates. The two decisions have different impacts and need to be evaluated separately.

## 7. Diagnostic examples for specific scenarios

### Scenario A — Valid package but unauthorized groupId

Source:

~~~java
package com.acme.billing;
~~~

POM:

~~~xml
<groupId>com.acme.billing</groupId>
<artifactId>invoice-client</artifactId>
<version>1.0.0</version>
~~~

The publisher only owns the `io.acme` namespace.

**Diagnosis:** the Java package does not prove ownership of the `com.acme` namespace. The POM is using a `groupId` outside the granted permission scope.

**Resolution:** choose a `groupId` under the `io.acme` namespace, such as `io.acme.billing`, if that is a namespace the publisher is allowed to use. Keep package `com.acme.billing` if there is no API reason to change it.

### Scenario B — Valid groupId but different package

POM:

~~~xml
<groupId>io.acme</groupId>
<artifactId>json-toolkit</artifactId>
<version>3.1.0</version>
~~~

Source:

~~~java
package org.example.json;
~~~

The publisher has the `io.acme` namespace Verified.

**Diagnosis:** a difference between `groupId` and package does not cause an error on its own. Maven can publish these coordinates if namespace permissions, POM, and other artifact requirements are all valid.

**Resolution:** keep it as is if this is an intentional choice; document the convention in project documentation so maintainers understand.

### Scenario C — Child groupId outside the granted namespace

The publisher only has the `io.acme.platform.libs` namespace but declares:

~~~xml
<groupId>io.acme.platform</groupId>
~~~

**Diagnosis:** permission on a child namespace does not grant upward permission to the parent namespace.

**Resolution:** use a `groupId` starting with `io.acme.platform.libs` or ask the organization to grant broader namespace permissions according to the appropriate governance model.

### Scenario D — Namespace is Verified but the account cannot publish

The POM uses `io.acme.libs` and the namespace shows Verified, but upload is rejected.

**Diagnosis:** check the logged-in account, organization membership, and publisher permissions. Verified only proves the namespace passed verification; it does not mean every user has upload permission.

**Resolution:** verify the right Central account and ask the owner/administrator to grant appropriate permissions. Do not change `groupId` or packages if the current coordinates already match the right namespace.

### Scenario E — Changing package to work around a namespace error

Source uses `org.company.product` but the publisher does not own the `org.company` namespace. The team changes the package to `com.acme.product` while leaving `groupId` as `org.company.product`.

**Diagnosis:** the new package does not change `groupId`. The publish permission error remains.

**Resolution:** change `groupId` to a namespace the publisher has permission for. Only change packages if there is an independent API decision and compatibility assessment.

## 8. Checking with POM and Maven

### 8.1. Viewing effective coordinates

Run:

~~~bash
mvn help:evaluate -Dexpression=project.groupId -q -DforceStdout
mvn help:evaluate -Dexpression=project.artifactId -q -DforceStdout
mvn help:evaluate -Dexpression=project.version -q -DforceStdout
~~~

If `groupId` is inherited from a parent, inspect both the parent POM and effective POM:

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

Do not look only at the child POM file if it does not declare `groupId` directly.

### 8.2. Cross-checking GAV with namespace

Create a pre-release table:

| Field | Value | Verification source |
| --- | --- | --- |
| Namespace | io.acme | Central Publisher Portal |
| Namespace state | Verified | Namespaces page |
| Publisher account | release-bot or granted user | Account/organization settings |
| groupId | io.acme.platform | POM/effective POM |
| artifactId | security-client | POM |
| version | 2.4.0 | Release manifest |
| Java package | org.acme.security | Source code/JAR |
| GAV | io.acme.platform:security-client:2.4.0 | Release coordinates |

The Java package is recorded to understand API structure; it is not the source of proof for namespace ownership.

### 8.3. Checking coordinates in archives and repository paths

With:

~~~text
io.acme.platform:security-client:2.4.0
~~~

The repository path will be based on `groupId`:

~~~text
io/acme/platform/security-client/2.4.0/
~~~

Meanwhile, the class path inside the JAR is based on the Java package. The two structures can differ without being an error.

If the POM has the right `groupId` but the archive or filenames have the wrong GAV, that is a metadata/layout error. If the GAV structure is right but `groupId` does not belong to a granted namespace, that is a publish permission error.

## 9. Handling a wrong groupId after publishing

If an artifact has already been published with an inappropriate `groupId`, editing the POM in the source repository cannot be treated as changing the already public coordinates. Consumers still reference the old GAV.

Before changing:

1. Identify who owns the old namespace and whether the publisher can legitimately request permission.
2. Identify which GAVs current consumers are using.
3. Evaluate whether new coordinates need to be published under the right namespace.
4. Plan migration for dependencies, documentation, examples, and release notes.
5. Maintain availability of the old coordinates if the publisher still has permission and project policy requires support.
6. Do not replace the bytes of an already published release version by re-uploading the same GAV/version.

Migration example:

~~~text
Old coordinates:
org.example:slugify-core:1.2.0

New coordinates:
io.acme:slugify-core:2.0.0
~~~

This is a dependency coordinate change. Consumers must change `groupId` in dependency declarations; keeping the Java package the same can reduce the scope of source changes, but does not eliminate the need to change the GAV.

Do not use another party's namespace just to avoid migration. Publisher permissions must be handled properly.

## 10. Checklist to avoid groupId mistakes

### Namespace permissions

- [ ] Identify the domain or code-host account the publisher actually controls.
- [ ] Namespace is created and its status is Verified.
- [ ] User/organization has publisher permission.
- [ ] `groupId` is within the granted namespace or child namespace.
- [ ] Do not use another organization's `groupId` just because packages/source have a similar name.

### Coordinate design

- [ ] `groupId` is chosen following reverse-domain convention aligned with ownership.
- [ ] `artifactId` describes the component.
- [ ] `version` matches the release.
- [ ] GAV is consistent across parent, child, BOM, and release manifest.
- [ ] Do not confuse `groupId` with the Java package.
- [ ] Do not change packages just to make them match `groupId`.
- [ ] Impact has been assessed if changing the GAV of an already published library.

### Pre-upload checks

- [ ] Effective POM shows the actual `groupId`.
- [ ] Parent POM does not unexpectedly override `groupId`.
- [ ] Every published module uses an allowed namespace.
- [ ] Repository path matches GAV.
- [ ] Namespace/permission is checked before investigating deployment metadata.

## 11. Hands-on exercises

1. A company owns domain `acme.io`. Determine the reverse-domain namespace and three suitable child groupIds for core, security, and observability.
2. Source code has package `org.acme.billing` but the publisher only has namespace `io.acme`. Choose a valid `groupId` without forcing a package rename.
3. A publisher has namespace `com.example.libs` but declares groupId `com.example`. Explain why this is a namespace permission issue.
4. A library has groupId `io.acme.text` but Java package `com.vendor.parser`. Analyze whether this is a Maven error.
5. Create a cross-reference table of GAV, namespace, account, and package for a multi-module project.
6. Read the effective POM of a module inheriting `groupId` from a parent; identify the actual coordinates that will be published.
7. Design parent/child namespaces for an organization with two publisher teams requiring different permissions.
8. Write a runbook for handling a Verified namespace where upload is rejected because the account lacks permission.
9. Plan a migration from an old `groupId` to a new namespace, including new version and consumer dependency changes.
10. Explain why changing Java packages does not fix an out-of-namespace `groupId` error.

## 12. Self-assessment questions

1. What components make up a GAV and what role does each play?
2. How do `groupId` and namespace differ?
3. Why must `groupId` reside in a namespace the publisher has permission for?
4. Must `groupId` match the Java package? Why or why not?
5. When should `groupId` and Java package be aligned closely?
6. How do parent and child namespaces affect publishing permissions?
7. Why is reverse domain naming a good convention that does not by itself grant publish permission?
8. If the Java package is valid but `groupId` is outside the namespace, what issue will Central encounter?
9. If the namespace is Verified but the user lacks publisher permission, what should be checked?
10. Why is changing `groupId` after release a dependency coordinate change?
11. How does the Maven repository path differ from the class path inside a JAR?
12. How do you use effective POM to find the actual `groupId` when a project inherits from a parent?

## References

- Sonatype — [What is the difference between a groupId and a namespace?](https://central.sonatype.org/faq/namespaces-vs-groupids/): role of namespaces in publisher permissions, prefix relationships, and namespace families.
- Sonatype — [Register a Namespace](https://central.sonatype.org/register/namespace/): reverse-domain namespaces, DNS/code-host verification, and groupId hyphens.
- Sonatype — [Why do I need to verify project ownership?](https://central.sonatype.org/faq/verify-ownership/): reasons for verifying namespace ownership before publishing.
- Apache Maven — [Naming Conventions of Maven Coordinates](https://maven.apache.org/guides/mini/guide-naming-conventions.html): conventions for groupId, artifactId, and version.
- Apache Maven — [POM Reference](https://maven.apache.org/pom.html): Maven coordinates and the relationship between groupId and package structure.
- Apache Maven — [Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): GAV and effective POM.
