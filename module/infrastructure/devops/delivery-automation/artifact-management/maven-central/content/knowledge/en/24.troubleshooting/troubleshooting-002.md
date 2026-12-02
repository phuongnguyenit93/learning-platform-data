# Distinguishing Namespace Verification Errors from Artifact Metadata Errors

## 1. Two Error Groups Belong to Two Different Layers

When releasing a JVM library to Maven Central, there are two types of requirements that are often confused:

- **Namespace verification:** Sonatype needs to confirm that the publisher has the right to use the namespace corresponding to the groupId. This relies on control over the DNS domain or an account on a source code hosting service, along with user/organization access permissions in the Central Publisher Portal.
- **Artifact metadata:** each deployment must contain the GAV coordinates, POM, artifact, sources/Javadoc, checksums, and signatures meeting requirements. The Portal validates bundle contents after receiving the upload.

Namespace answers the question **who is allowed to publish under this groupId?** Metadata answers the question **is the bundle being released properly structured and complete enough for consumers to use?**

Fixing a DNS TXT record cannot add a developers field to the POM. Conversely, adding licenses or regenerating signatures cannot grant publishing permission to an account not authorized for the namespace.

~~~mermaid
flowchart TD
    A["Prepare release"] --> B{"Namespace Verified<br/>and user authorized?"}
    B -->|No| C["Investigate namespace / domain / account"]
    C --> D["Fix DNS TXT or repository proof<br/>or organization permissions"]
    D --> B
    B -->|Yes| E["Upload deployment bundle"]
    E --> F["Central validation"]
    F --> G{"Artifact metadata valid?"}
    G -->|No| H["Read Validation Results"]
    H --> I["Fix GAV / POM / files / sidecars"]
    I --> E
    G -->|Yes| J["VALIDATED"]
    J --> K["Publish per publishingType"]
    K --> L["PUBLISHED"]
~~~

This lesson focuses on how to recognize both error groups and choose the right place to inspect. Namespace verification is permission control at the publisher level; artifact validation is quality control at the deployment/component level.

## 2. Quick Identification via Error Symptoms

| Observed symptom | Group to check first | Why |
| --- | --- | --- |
| Namespace card displays Unverified or Verification Pending | Namespace verification | Domain/repository ownership proof has not been confirmed or is pending |
| Namespace is not visible in the Portal account | Account/organization/namespace access | Might be logged into the wrong account, namespace not granted, or permissions not assigned |
| Portal does not allow starting a publish under the intended groupId | Namespace authorization | User may lack permission for the namespace or groupId falls outside verified namespaces |
| DNS TXT key does not appear when querying the domain | Namespace verification | TXT record was not created with the right name/value or DNS has not propagated |
| Upload created a deployment but status switched to FAILED | Artifact validation or publishing | Need to read Validation Results or the errors field |
| Validation reports missing name, description, url, licenses, developers, or scm | POM metadata | Required fields are missing in the deployed POM |
| Validation reports missing sources/Javadoc, checksums, or signatures | Artifact files/sidecars | Bundle is missing required files or auxiliary files are invalid |
| GAV in POM differs from archive path | Coordinates/Maven Repository Layout | POM and file path do not describe the same component |
| Namespace is Verified but deployment is rejected because groupId is outside namespace | Namespace/GAV authorization | A verified namespace does not allow publishing arbitrary groupIds |
| POM is valid but Portal still reports no publishing permission | Account/organization permission | Need to verify the logged-in user has publisher permission on the namespace |

**Classification rule:** check status on the Namespaces page first, then inspect the deployment card and Validation Results. Namespace status and deployment status are two independent flows; do not use the status of one flow to conclude the other has passed.

## 3. How Does Namespace Verification Work?

### 3.1. Namespace and groupId Are Related but Not Identical

groupId is the first component in the Maven coordinate groupId:artifactId:version. Namespace is the publishing permission management scope for a publisher in Central.

For the domain example.com, the corresponding DNS namespace is com.example. The publisher can use sub-groupIds starting with this prefix, for example:

~~~text
Verified namespace: com.example

Valid groupIds within namespace:
com.example
com.example.libs
com.example.platform.tools

GroupIds outside namespace:
org.example
com.acme
com.example-other
~~~

Example GAV:

~~~text
com.example.libs:slugify-core:1.2.0
~~~

A Verified namespace does not grant rights for org.example:slugify-core:1.2.0. Coordinates must still belong to a namespace the user/organization is allowed to manage.

For personal namespaces via source code hosting services, Sonatype currently supports patterns such as io.github.username, io.gitlab.username, io.gitee.username, and io.bitbucket.username. A GitHub login may be granted the io.github.<username> namespace automatically in supported cases; GitHub organization namespaces are not automatically granted under the same rule.

### 3.2. Verification via DNS TXT

For domain-based namespaces:

1. Log in to the Central Publisher Portal.
2. Open the account menu and select **View Namespaces**.
3. Add a namespace based on a domain owned by the organization.
4. Copy the **Verification Key** issued by the Portal for that request.
5. Create a DNS TXT record on the exact domain Sonatype checks.
6. Query the TXT record from a terminal to confirm the value is public.
7. Return to the Portal and click **Verify Namespace** after the record is resolvable.
8. Refresh the Namespaces page and check for Verified status.

Example: for namespace com.example, Sonatype checks the TXT record on the domain example.com. The system does not check com.example.com, maven-central.example.com, or another arbitrary variant.

Do not click verify before the TXT record has been configured and queried successfully. Sending a request while DNS returns NXDOMAIN can cause negative results to be cached and delay subsequent checks.

### 3.3. Checking TXT Records on Windows

PowerShell:

~~~powershell
Resolve-DnsName example.com -Type TXT
~~~

Command Prompt:

~~~cmd
nslookup -type=TXT example.com
~~~

Compare the returned value against the Verification Key in the Portal. Another TXT record for SPF, DKIM, or another service does not replace the Verification Key of the namespace request.

### 3.4. Checking TXT Records on Linux/macOS

~~~bash
dig -t txt example.com
~~~

Or:

~~~bash
host -t txt example.com
~~~

If the key is not yet in the result:

- Check that the record was created in the right DNS zone.
- Check the hostname/name field of your DNS provider; some interfaces automatically append the domain suffix.
- Check whether the TXT value has missing or extra characters, or uses a Verification Key from an old request.
- Wait for DNS propagation and query again from another resolver if needed.
- Only click Verify once the record appears accurately.

### 3.5. Verification via Source Code Hosting Service

For personal namespaces based on a code hosting service, the Portal requires proving account ownership using a **temporary public** repository named identically to the issued Verification Key.

Illustrative example for user myusername:

~~~text
Namespace: io.gitlab.myusername
Repository to create:
gitlab.com/myusername/<verification-key>
~~~

Similarly, for supported services, the repository resides under the corresponding account. The repository name must match the Verification Key. Once the namespace is verified and registration completes, the temporary empty repository can be deleted.

Do not use a private repository for the verification step if Portal instructions require a public repository. Do not replace the key name with a custom slug or add prefixes/suffixes.

### 3.6. Reading Verification Status and History

On the Namespaces page, check:

| Status | Operational meaning | What to do |
| --- | --- | --- |
| Unverified | Request created but not yet verified | Check verification method and Verification Key |
| Verification Pending | Portal has received the verification check request | Wait, refresh, and inspect Verification History |
| Verified | Namespace has been verified | Proceed to check user/organization permissions and GAV |

The namespace verification card menu has **View ID** to view the Verification Key and **View History** to view request history and verification errors. If the record is correct but status does not change after a few minutes, check View History. Sonatype recommends contacting Central Support if verification takes more than a few hours or returns an error.

## 4. Namespace Is Verified Yet User Still Cannot Publish

Not every permission error is a DNS error. When the namespace shows Verified yet the user still cannot publish, check account identity and organization permissions.

### 4.1. Check the Logged-in Account

Log out and log back in with the exact account that registered or was granted publisher permissions. For namespaces migrated from OSSRH:

- Use the username/password account previously used for OSSRH to check legacy namespaces.
- Logging in with GitHub/Google social login may put you into a different account and not show OSSRH namespaces.
- A new Portal account does not automatically inherit permissions from an old OSSRH account.
- If the namespace does not appear even with the right account, contact Central Support to reconcile permission history.

### 4.2. Check Organization and Publisher Permissions

A namespace may be attached to an Organization. Check:

- Does the user belong to the right organization?
- Is the namespace claimed/managed by the organization?
- Does the user have publisher permission on the namespace being released?
- Is the operating account using the exact invited email/identity?
- Is the namespace Verified while the user's permission has not been granted or restored after migration?

If the organization does not show the Organizations tab or organization management permissions are missing, use Central Support to request assistance. Do not register a duplicate namespace to work around permission errors.

### 4.3. Legacy Namespaces from OSSRH

OSSRH reached end-of-life on 2025-06-30 and OSSRH namespaces were migrated to the Central Publisher Portal. If a legacy namespace does not appear:

1. Log in using the username/password account used with OSSRH.
2. Check the OSSRH Namespaces section on the Namespaces page.
3. Confirm whether the namespace belongs to another account in the organization.
4. Contact Central Support if the namespace should belong to your account but is not displayed.

Do not register another namespace with the same meaning as a replacement before determining ownership of the legacy namespace. The legacy namespace may be tied to publication history and artifact immutability policies.

## 5. Where Do Artifact Metadata Errors Appear?

Once the namespace and publishing permissions are ready, the publisher submits a deployment bundle. The Portal creates a deployment and runs validation on the uploaded files.

On the **Publishing Settings → Deployments** page:

1. Find the deployment by name or upload timestamp.
2. Click **Refresh** to see the latest status.
3. If the deployment is FAILED, open **Validation Results**.
4. Read the errors attached to the specific component/file.
5. Fix the build or bundle locally.
6. Create a new deployment with the fixed bundle.

Common deployment statuses:

| Status | Meaning |
| --- | --- |
| PENDING | Uploaded, waiting for validation service |
| VALIDATING | Validation service is processing |
| VALIDATED | Bundle passed validation; for USER_MANAGED, waiting for Publish action |
| PUBLISHING | Syncing to Maven Central |
| PUBLISHED | Published successfully |
| FAILED | Validation or publishing failed; API may return an errors field |

If there is no deployment ID and the Portal has not created a deployment, investigate upload/authentication/namespace access first. If a deployment exists and Validation Results explicitly points to an invalid file/POM, investigate artifact metadata.

## 6. Common Metadata Errors

### 6.1. Invalid GAV or Namespace Mismatch

Each component requires exact GAV coordinates:

- groupId: belongs to a verified namespace for which the user is granted permission.
- artifactId: unique name of the component.
- version: release version, not ending in -SNAPSHOT.

Example:

~~~xml
<groupId>com.example.libs</groupId>
<artifactId>slugify-core</artifactId>
<version>1.2.0</version>
~~~

Distinguish two cases:

| Situation | Error group |
| --- | --- |
| groupId is org.other while publisher only holds namespace com.example | Namespace/authorization |
| POM states com.example.libs:slugify-core:1.2.0 but archive places files under com/example/libs/slugify-core/1.1.0/ | Coordinates/Maven Repository Layout |
| Version ends in -SNAPSHOT | Release coordinate/version |
| POM specifies an artifactId different from the deployed filenames | Artifact metadata/layout |

A groupId can be syntactically valid in Maven yet still fall outside the authorized namespace scope. Conversely, a groupId within the right namespace whose files are placed at the wrong path inside the archive is still a bundle error.

### 6.2. Missing Required Metadata in the POM

A published POM must include:

| Field | Requirement |
| --- | --- |
| groupId, artifactId, version | Accurate GAV coordinates |
| packaging | Must be declared if different from default jar |
| name | Human-readable project/component name |
| description | Component description |
| url | Project URL or information page |
| licenses | License used for distribution |
| developers | Developer information |
| scm | connection, developerConnection, and url |

Minimal POM example:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>com.example.libs</groupId>
  <artifactId>slugify-core</artifactId>
  <version>1.2.0</version>
  <packaging>jar</packaging>

  <name>Slugify Core</name>
  <description>Library for generating URL-friendly slugs.</description>
  <url>https://example.com/projects/slugify-core</url>

  <licenses>
    <license>
      <name>Apache License, Version 2.0</name>
      <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
    </license>
  </licenses>

  <developers>
    <developer>
      <name>Example Engineering</name>
      <organization>Example</organization>
      <organizationUrl>https://example.com</organizationUrl>
    </developer>
  </developers>

  <scm>
    <connection>scm:git:https://github.com/example/slugify-core.git</connection>
    <developerConnection>scm:git:ssh://git@github.com/example/slugify-core.git</developerConnection>
    <url>https://github.com/example/slugify-core</url>
  </scm>
</project>
~~~

This is a structural example; replace it with actual project and license information. Do not declare fake licenses or developers just to pass validation. If the build uses a parent POM, inspect the actual packaged POM and metadata received by Central; do not look only at the source POM in the workspace.

In addition to required fields, Sonatype recommends declaring dependencies accurately so consumers resolve transitive dependencies properly.

### 6.3. Missing Sources or Javadoc

For publications with packaging other than pom, each main JAR requires corresponding sources and Javadoc JARs:

~~~text
slugify-core-1.2.0.jar
slugify-core-1.2.0-sources.jar
slugify-core-1.2.0-javadoc.jar
~~~

If the module is a BOM or parent POM with pom packaging, there is no need to generate sources/Javadoc JARs just to mimic a JAR library. If the module publishes a JAR, check that both classifiers and versions match.

The Central Publishing Maven Plugin does not automatically generate all bundle prerequisites. You must configure plugins/tasks to generate sources and Javadoc appropriate to your build tool.

### 6.4. Missing Checksums or Invalid Checksums

Every deployed content file must have valid checksums:

- .md5 and .sha1 are required.
- .sha256 and .sha512 are supported but optional.

Checksums must be computed on the exact final bytes of the file. If the POM or JAR changed after checksum generation, you must regenerate the checksums.

### 6.5. Missing Signatures or Invalid Signatures

Every deployed content file must have a corresponding GPG/PGP .asc signature:

~~~text
slugify-core-1.2.0.pom.asc
slugify-core-1.2.0.jar.asc
slugify-core-1.2.0-sources.jar.asc
slugify-core-1.2.0-javadoc.jar.asc
~~~

Check:

- Was the signature created from the exact final file?
- Has the corresponding public key been published to a keyserver per Sonatype guidelines?
- Has the fingerprint been verified through a trusted channel?
- Does the .asc filename match the content filename?

.asc files do not need checksums; checksum files do not need .asc signatures. Checksums do not replace signatures.

### 6.6. Incorrect Maven Repository Layout

For GAV:

~~~text
com.example.libs:slugify-core:1.2.0
~~~

The path inside the archive must be:

~~~text
com/example/libs/slugify-core/1.2.0/
~~~

Inside it must contain the POM, JAR, and required sidecars. Do not add an extra outer wrapper folder causing the archive to extract as:

~~~text
bundle-root/com/example/libs/slugify-core/1.2.0/
~~~

when the Portal expects the archive root to start directly with com/.

## 7. Error Classification and Remediation Table

| Message/symptom | Classification | First check | Action |
| --- | --- | --- | --- |
| Namespace is not verified | Namespace verification | Namespaces page and Verification History | Complete DNS TXT or code-host proof |
| Unverified after creating namespace | Namespace verification | Verification Key, domain/repository proof | Create accurate proof then Verify |
| DNS query does not show TXT key | Namespace verification | DNS zone and record hostname | Fix record on the domain Sonatype checks |
| Verification Pending too long | Namespace verification | View History, DNS propagation, cached NXDOMAIN | Check record; if prolonged for hours, contact Support |
| Namespace does not appear in Portal | Account/permission | Login account, organization, legacy OSSRH account | Log in with right account or ask Support to restore access |
| groupId falls outside Verified namespace | Namespace authorization | groupId prefix and publisher permission | Use a groupId under granted namespace or request valid permission |
| Missing name/description/url | POM metadata | Actual POM in bundle | Add POM fields |
| Missing licenses/developers/scm | POM metadata | Corresponding POM elements | Add accurate metadata |
| Invalid coordinates | GAV/metadata | POM and filenames/paths | Synchronize groupId, artifactId, version, and Maven layout |
| -SNAPSHOT version | Release coordinate | Version in POM/filename | Choose a release version |
| Missing sources/javadoc | Artifact files | sources/Javadoc classifiers | Configure build to generate and attach JARs |
| Missing checksum or checksum mismatch | Artifact sidecar | .md5, .sha1, and original bytes | Regenerate checksums |
| Missing signature or signature invalid | GPG/PGP | .asc, keyring, fingerprint | Re-sign each file and verify |
| ZIP does not create a deployment | Upload/bundle | Size and extractability | Check archive, Maven layout, and upload limits |
| Deployment FAILED with validation errors | Artifact validation | Validation Results | Fix local bundle and create a new deployment |
| Deployment PUBLISHED but not on Search yet | Search indexing | Direct repository URL | Check artifact directly and wait for indexing |

## 8. Ordered Diagnostic Procedure

### Step 1 — Determine Whether the Error Occurs Before or After Upload

- Cannot create a deployment or cannot select a namespace: start from Namespace, account, and permissions.
- Have a deployment ID: open the deployment card and check status.
- FAILED: read Validation Results or errors; classify each error by file/component.
- VALIDATED or PUBLISHED: namespace and artifact validation of that deployment passed those respective steps; if consumers cannot resolve it, check repository path, version, and cache.

### Step 2 — Verify Namespace and Permissions

- Open the Namespaces page.
- Confirm the namespace is Verified.
- Confirm the release groupId starts with the granted namespace.
- If the namespace is DNS-based, query the TXT record on the exact domain.
- If based on code hosting, check that the public proof repository is named identically to the Verification Key.
- Confirm you are logged in with the right account and have publisher permission.

### Step 3 — Check POM and GAV

- Read the actual POM inside the bundle.
- Compare GAV in the POM with filenames and Maven Repository Layout paths.
- Confirm the version is not -SNAPSHOT.
- Check name, description, url, licenses, developers, and scm.
- Check dependencies and scopes so consumers resolve properly.

### Step 4 — Check Files and Sidecars

- For JAR packaging: have main JAR, sources, and Javadoc.
- For every content file: have .md5 and .sha1 checksums.
- For every content file: have .asc signature.
- Verify signatures and fingerprint.
- Test-extract the archive and check the Maven layout root.

### Step 5 — Create a New Deployment and Monitor Again

After fixing artifact metadata:

1. Rebuild the relevant artifact/POM.
2. Regenerate sources/Javadoc if needed.
3. Re-sign modified files.
4. Regenerate checksums.
5. Package a new bundle.
6. Upload to create a new deployment.
7. Refresh and read Validation Results.
8. Only Publish when the deployment reaches VALIDATED and has been reviewed.

Do not edit files inside an already uploaded deployment and expect the Portal to pick up new content automatically. Uploading a new bundle creates a new deployment.

## 9. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| Namespace is a field in the POM | Namespace is a publisher permission boundary; groupId in the POM must fall within that boundary |
| Having a syntactically valid groupId in the POM is enough | groupId must also belong to a namespace the publisher is authorized to use |
| DNS TXT record goes on com.example.com because groupId is com.example | For namespace com.example, Sonatype checks domain example.com |
| TXT record exists means namespace is Verified | The Portal still needs to run verification and update status |
| Namespace Verified means every user can publish | Users still need the right account and publisher permission |
| Deployment FAILED means the namespace is broken | You must read Validation Results; FAILED can be caused by POM, files, signatures, or publish |
| Maven plugin generates all required files automatically | The plugin does not replace configuring sources/Javadoc generation, GPG, and POM metadata |
| Having checksums means signatures are unnecessary | Checksums and signatures serve different purposes; Central requires both |
| Bad POM metadata can be fixed by creating a TXT record | TXT records only prove domain ownership |
| Wrong namespace can be fixed by adding developers | POM metadata does not grant namespace publishing permission |
| Central Search not showing the artifact yet means validation failed | Search indexing can lag; check deployment status and the repository path directly |

## 10. Pre-Support Verification Checklist

### Namespace and Account

- [ ] Logged into the right Central Publisher Portal account.
- [ ] Namespace matches the owned domain or code-host account.
- [ ] Namespace card is Verified.
- [ ] DNS TXT key is placed on the exact domain and is resolvable.
- [ ] For code hosting, public proof repository is named identically to the Verification Key.
- [ ] Artifact groupId falls under the verified namespace.
- [ ] Organization/user has publisher permission.
- [ ] If legacy namespace from OSSRH, checked the right legacy account.

### Artifact Metadata and Bundle

- [ ] POM has the right groupId, artifactId, version, and packaging.
- [ ] Version does not end in -SNAPSHOT.
- [ ] POM has name, description, URL, licenses, developers, and SCM.
- [ ] Dependency metadata accurately reflects dependencies needed by consumers.
- [ ] JAR has corresponding sources/Javadoc if packaging requires them.
- [ ] Each content file has .md5 and .sha1.
- [ ] Each content file has an .asc signature.
- [ ] Checksums/signatures were created after files were finalized.
- [ ] Archive extracts cleanly and root follows Maven Repository Layout.

### Evidence to Send Support

- [ ] Relevant namespace and account email/username.
- [ ] Verification History or screenshot of namespace status.
- [ ] Domain/repository proof used; do not send unrelated secrets.
- [ ] Deployment ID and Deployment Name if already uploaded.
- [ ] Validation Results or JSON errors.
- [ ] GAV, POM, file list, and upload logs.
- [ ] Steps already tried and reproduction timestamp.

Contact Central Support when namespace verification still fails after confirming accurate proof, when a legacy namespace does not appear despite using the right account, or when a deployment fails in a way not explained by Validation Results. Send complete reproduction details so support can distinguish namespace permissions from bundle errors.

## 11. Practice Exercises

1. Suppose you control the domain example.com. Identify the namespace and three valid sub-groupIds.
2. Create a namespace request in an appropriate environment, copy the Verification Key, and determine the exact domain where the TXT record must be placed.
3. Query the TXT record using Resolve-DnsName or dig. Record the output before and after DNS is updated.
4. Create an example code-hosting namespace io.gitlab.myusername and identify the temporary public repository to create.
5. Observe the Namespaces page in Unverified, Verification Pending, and Verified states; note the differences.
6. Create a POM missing developers and scm, then determine whether this is a namespace error or an artifact metadata error.
7. Use a groupId outside the verified namespace in a test bundle. Classify the error and explain why adding POM metadata will not resolve it.
8. Create a bundle with a valid POM but missing .asc for the sources JAR. Read Validation Results and identify the file that needs to be regenerated.
9. Create a bundle with a valid POM GAV but placed at the wrong Maven Repository Layout path. Explain how it differs from an out-of-namespace groupId error.
10. Write a one-page runbook distinguishing namespace verification, account permissions, and artifact metadata validation based on Portal symptoms.

## 12. Self-Assessment Questions

1. In what purpose do namespace and groupId differ?
2. Why must com.example prove ownership of example.com?
3. For namespace com.example, which domain does Sonatype check the TXT record on?
4. Why should you not click Verify before the DNS TXT record is resolvable?
5. When a namespace is Verified yet a user cannot see it, how should you check the account and organization?
6. What symptoms indicate the error lies in namespace verification rather than artifact metadata?
7. Which POM fields are required per Central requirements?
8. Can a -SNAPSHOT version be used as a release on Central?
9. Which files do sources/Javadoc, checksums, and signatures apply to?
10. How do you distinguish an out-of-namespace groupId from a POM GAV not matching Maven Repository Layout?
11. Why must a FAILED deployment be diagnosed via Validation Results?
12. After fixing a POM or sidecar, why must a new deployment be created?

## References

- Sonatype — [Register a Namespace](https://central.sonatype.org/register/namespace/): choosing a namespace, DNS/code-host verification, verification statuses, and legacy OSSRH namespaces.
- Sonatype — [How do I set the TXT record needed to prove ownership of my Web Domain?](https://central.sonatype.org/faq/how-to-set-txt-record/): exact domain checked and TXT lookup commands on Windows/Linux/macOS.
- Sonatype — [What is the difference between a groupId and a namespace?](https://central.sonatype.org/faq/namespaces-vs-groupids/): distinguishing Maven coordinates from namespace permissions.
- Sonatype — [Why do I need to verify project ownership?](https://central.sonatype.org/faq/verify-ownership/): purpose of verifying project ownership.
- Sonatype — [Central Repository Publishing Requirements](https://central.sonatype.org/publish/requirements/): GAV, POM metadata, sources/Javadoc, checksums, and GPG/PGP signatures.
- Sonatype — [Central Publisher Portal Guide](https://central.sonatype.org/publish/publish-portal-guide/): validation, Refresh, Validation Results, and Publish.
- Sonatype — [Publish Portal API](https://central.sonatype.org/publish/publish-portal-api/): deployment ID, status, and errors field.
- Sonatype — [Central Support](https://central.sonatype.org/pages/support/): service status and how to contact support.
