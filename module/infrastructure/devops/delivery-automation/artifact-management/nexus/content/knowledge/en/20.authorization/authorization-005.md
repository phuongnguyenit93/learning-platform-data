# Using Content Selectors to Restrict a Portion of Content

## 1. Objectives and Use Cases

In Sonatype Nexus Repository, standard repository permissions apply across an entire repository. When multiple teams share one repository, an organization sometimes needs to restrict a group to accessing only a subset of content—such as a Maven namespace, an npm package, or a Raw path.

A **content selector** describes a subset of content using a conditional expression, which is then used in an appropriate privilege to limit the actions granted on that content. In Nexus Repository 3, this mechanism is typically configured with a Content Selector and a Repository Content Selector privilege. Selector syntax, attributes, and supported actions depend on Nexus version/edition.

Target examples:
- The Payments team reads only Maven artifacts under the `com/acme/payments` namespace.
- The Mobile team accesses only a designated npm package.
- A publisher operates only on the Raw area assigned to their team.
- An auditor reads a slice of artifacts for release reconciliation.

This lesson guides you through building selectors, attaching them to privileges, mapping privileges via roles, and verifying effective permissions. It belongs to the **Authorization** chapter of the Sonatype Nexus Repository module, covering repositories, artifacts, access control, and release workflows.

> **Scope:** Examples illustrate Nexus Repository 3. Menu locations, selector types, attributes, actions, and behaviors per repository format vary by version/edition. Check documentation for your actual instance and test in a sandbox repository before production.

## 2. Where Do Content Selectors Operate?

A content selector is an expression that filters repository content based on attributes Nexus exposes to the selector engine. A selector is not a user, role, or repository; it defines **which content** a privilege applies to.

```mermaid
flowchart TD
    U["User / CI identity"] --> R["Nexus role(s)"]
    R --> P["Repository Content Selector privilege"]
    P --> S["Content selector expression"]
    S --> C{"Content matches?"}
    C -- Yes --> A["Privilege applies to this content"]
    C -- No --> D["This privilege does not apply"]
    A --> X["Repository content"]
```

| Component | Question | Example |
| --- | --- | --- |
| User/group | Who is accessing? | LDAP group payments-readers |
| Role | What permission set does the user receive? | role-payments-read |
| Repository | Which repository do permissions apply to? | maven-hosted |
| Content selector | Which content is selected? | Paths under the Payments namespace |
| Action | What are they allowed to do? | Browse or read if supported |

Do not confuse a selector with a deny policy. A selector defines the scope to which a specific privilege applies. When the selector does not match, that privilege simply does not grant permission for that content; the user may still have permissions from another role, a broader privilege, or anonymous access.

## 3. When Should Content Selectors Be Used?

| Need | Example Scope | What to Check |
| --- | --- | --- |
| Restrict Maven group | com/acme/payments | Path layout and Maven metadata |
| Restrict Raw folder | payments/releases/ | Path as seen by selector |
| Restrict npm package | A package name/namespace | Supported npm attributes |
| Allow reading only one area | Team's namespace | Browse/read actions |
| Restrict publish/delete | Managed content area | Add/edit/delete semantics |

Do not use selectors as the sole solution when strong data isolation, secret control, separated blob stores/retention/backups, or blocking all API/administrative access beyond selector support is required. If the requirement is a hard trust boundary, consider separate repositories, separate roles, and other isolation controls.

## 4. Understanding Selector Expressions and Attributes

Nexus Content Selectors use CSEL (Content Selector Expression Language) in supported versions. Structure and allowed attributes depend on version. Two common attributes in examples are:
- `format`: repository format, e.g., `maven2` or `raw`.
- `path`: content path evaluated by the selector engine.

Illustrative Maven expression:

```text
format == "maven2" and path =^ "/com/acme/payments/"
```

This expression selects content of format `maven2` whose path starts with the Payments namespace. Verify operators, attributes, and path representation in the CSEL documentation for your actual Nexus version.

### 4.1. Operators

Some common operators in expressions:
- `==`: exact equality.
- `!=`: inequality.
- `=^`: prefix match ("starts with").
- `=$`: suffix match ("ends with").
- `=~`: regular expression match.

Available operators and syntax must be verified in your version's documentation. Prefer simple, easy-to-review expressions; avoid complex regex if a path prefix meets the need.

Raw path example:

```text
format == "raw" and path =^ "/payments/releases/"
```

Combined condition example:

```text
format == "maven2" and path =^ "/com/acme/payments/" and path =$ ".pom"
```

These illustrate filtering logic. Verify whether paths have leading/trailing slashes, how assets/components are represented, and how Nexus evaluates extensions in the corresponding format.

### 4.2. Paths Must Be Tested in Practice

Do not infer paths solely from how packages appear in the UI. An artifact may have component coordinates, asset paths, metadata, checksums, and multiple assets under the same component. Create test artifacts, inspect the paths/attributes the selector engine uses, and test expressions on those samples.

## 5. Designing Safe, Maintainable Selectors

| Selector Name | Purpose |
| --- | --- |
| sel-maven-payments | Payments Maven namespace |
| sel-raw-payments-releases | Payments Raw release path |
| sel-npm-acme-ui | Approved npm package if supported |
| sel-audit-approved-artifacts | Artifact scope for audits |

Principles:
1. Clear scope, including only necessary formats and paths.
2. Avoid overly broad wildcards.
3. Assign an owner to each selector.
4. Avoid duplicate expressions for the same purpose.
5. Record the expression, rationale, owner, and change date in governance processes.
6. Include positive and negative tests, including similar prefix paths.

Do not treat a selector's name as a security control. Enforcement resides in the expression and assigned privileges.

## 6. Creating a Content Selector in Nexus

Menu names may vary by version. In the admin UI, locate the Security/Content Selectors section or equivalent.

Workflow:
1. Log in with an assigned administrator account.
2. Open the Content Selectors feature.
3. Create a selector with a meaningful name.
4. Enter the CSEL expression.
5. Save the selector.
6. Use the preview/test feature if available in your version.
7. Verify the selector matches intended artifacts and excludes out-of-scope artifacts.

Example:

```text
Name: sel-maven-payments
Expression:
format == "maven2" and path =^ "/com/acme/payments/"
```

Raw example:

```text
Name: sel-raw-payments-releases
Expression:
format == "raw" and path =^ "/payments/releases/"
```

Names and expressions are illustrative. Do not attach a selector to a production role before verifying actual paths and negative cases.

### 6.1. Testing Selectors

| Artifact Path | Expected Result |
| --- | --- |
| /com/acme/payments/api/2.1/api-2.1.pom | Match |
| /com/acme/payments/common/2.1/common-2.1.jar | Match |
| /com/acme/mobile/app/2.1/app-2.1.pom | No match |
| /com/acme/payments-old/api/2.1/api.pom | No match if strict boundary needed |
| /com/acme/payments | Check edge case without trailing slash |

The prefix `/com/acme/payments/` helps avoid accidentally matching `/com/acme/payments-old/` in this example. Still verify path representation and normalization in your Nexus version.

## 7. Creating a Repository Content Selector Privilege

Creating a selector does not grant permissions on its own. You must create a privilege using that selector.

Under Security/Privileges, choose the Repository Content Selector type if supported by your version/edition. Configure the required UI fields, typically including:
- Privilege name.
- Repository format.
- Specific repository.
- Content selector.
- Granted actions.

Illustrative example:

```text
Privilege: priv-maven-payments-read
Format: Maven2
Repository: maven-hosted
Selector: sel-maven-payments
Action: browse + read (if provided by UI/version)
```

Specific actions depend on Nexus version and privilege type. Do not assume every format supports the same actions, or that read always includes browse. Read action descriptions in the UI/documentation and verify with a real client.

### 7.1. Browse and Read

In many Nexus configurations, `browse` allows listing/navigating content, while `read` allows retrieving content. A user with only `browse` may see artifacts without being able to download them; a user with only `read` may not browse as expected. Semantics depend on version/format.

If the use case requires both search/browse and download, test:
- Opening the repository/browse page.
- Searching for the component.
- Downloading the POM/JAR or needed file.
- Using Maven/the real client to restore from the repository.

Do not grant repository-wide browse/read just to fix a UI error if that expands scope beyond requirements.

### 7.2. Write and Delete Actions

If the UI allows `add`, `edit`, or `delete` actions on a content selector, grant them only after verifying semantics for your format/version. For publishers, verify the upload privileges the client needs and the potential impact of delete. Even a narrow selector has large impact if the expression is too broad.

## 8. Mapping Privileges to Roles and Users/Groups

After creating the privilege, add it to an appropriate role. Example:

```text
Role: role-payments-reader
Privileges:
  - priv-maven-payments-read

LDAP group:
  - payments-readers
```

A CI publisher may need a separate role with permission to read dependencies from approved sources and upload to the Payments hosted repository. It does not need permissions to manage realms, create repositories, or delete other teams' assets.

Workflow:
1. Create a role with a clear name and owner.
2. Add the exact content selector privileges.
3. Assign the role to a user/group or supported identity mapping.
4. Log in with a test identity.
5. Verify allowed and denied actions.
6. Inspect effective permissions, including other roles the user receives.

Do not attach a selector privilege to a role that already has repository-wide browse/read and then conclude the user is restricted.

## 9. Additive Permissions and Avoiding Unintended Expansion

Nexus can grant permissions from direct user roles, LDAP/SSO group mappings, local roles, built-in roles, and anonymous access.

Example:
- Role A: read only the `com/acme/payments` namespace.
- Role B: read the entire `maven-hosted` repository.
- User receives both A and B.

The user can still read the whole repository via Role B. The selector in Role A does not negate the broad privilege in Role B.

| Permission Source | Question |
| --- | --- |
| Direct user | Are there any directly assigned roles? |
| LDAP/AD group | Are there broad groups or nested groups? |
| Local role | Are there unrevoked legacy roles? |
| Built-in role | Are there broad default/admin permissions? |
| Anonymous | Can unauthenticated requests read? |
| Repository privilege | Is there repository-wide browse/read? |
| Selector privilege | Are the selector and actions properly scoped? |

A content selector is not a deny rule overlaid on top of other permissions. When strong isolation is needed, remove broad privileges and consider separate repositories.

## 10. Testing Permissions from the Client Perspective

### 10.1. Positive Tests

The `payments-reader` account should:
- Access the right repository.
- Browse the Payments namespace if browse is granted.
- Download selected artifacts.
- Restore needed dependencies via Maven/client.
- Require no admin permissions.

### 10.2. Negative Tests

The same identity must be denied for the Mobile namespace, out-of-scope `Payments-Old` namespace, other repositories, upload/delete when read-only, and administrative actions.

Do not test only the web UI. Maven, npm, NuGet, Docker, or HTTP clients call different endpoints. Test the actual protocols users use.

| Identity | Payments Artifacts | Mobile Artifacts | Upload Payments | Admin Repository |
| --- | --- | --- | --- | --- |
| payments-reader | Allow read | Deny | Deny | Deny |
| payments-publisher | Allow read per scope | Deny | Allow per policy | Deny |
| mobile-reader | Deny | Allow read | Deny | Deny |
| nexus-admin | Per admin permissions | Per admin permissions | Per admin permissions | Allow per assignment |

These are desired outcomes; confirm them via tests after assigning all roles/groups.

## 11. Examples by Repository Format

### 11.1. Maven

Maven group paths typically represent `groupId` with dots converted to slashes:

```text
com.acme.payments:payment-api:2.7.1
com/acme/payments/payment-api/2.7.1/payment-api-2.7.1.jar
```

A path prefix selector can isolate the namespace:

```text
format == "maven2" and path =^ "/com/acme/payments/"
```

Check POMs, JARs, sources, javadoc, checksums, and required metadata. A selector matching only one extension can cause Maven resolution to miss assets.

### 11.2. Raw

```text
format == "raw" and path =^ "/payments/releases/"
```

Test binaries, checksums, SBOMs, and manifests in the path; verify the selector does not inadvertently include `payments-dev`.

### 11.3. npm and Other Formats

Package structures and selector attributes vary by format. Do not assume npm names are represented like Maven group paths or Raw paths. Verify supported CSEL attributes for npm/NuGet/Docker in your Nexus version and test on the corresponding repository type.

If an expression cannot accurately describe a package namespace, consider separate repositories instead of complex, hard-to-audit regexes.

## 12. Managing Selector Changes

Selectors are part of your access policy. Changing an expression can expand or narrow the data users can view/modify.

Workflow:
1. Create a ticket stating the need, owner, and repository.
2. Record the current expression and proposed expression.
3. Review positive/negative test cases.
4. Test in staging/sandbox.
5. Check which roles use the selector.
6. Apply through change control.
7. Verify effective permissions.
8. Save audit records and a rollback plan.

Do not modify a shared selector without evaluating dependent roles/privileges; one change can affect multiple teams.

## 13. Diagnosing Content Selector Errors

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| User does not see needed artifacts | Selector too narrow/wrong path | Inspect paths/attributes, test expression |
| User sees out-of-scope items | Another broad privilege or broad expression | Effective roles, anonymous, group mapping |
| Can browse but download returns 403 | Missing read action/privilege | Browse/read actions and request |
| Can download but UI browse fails | Missing browse action | Browse privilege per version |
| Maven missing POM/JAR | Selector does not match all assets | Path extensions, metadata, checksums |
| Invalid expression | Syntax/operator/attribute error | CSEL docs, quotes, parentheses |
| Raw selector works but npm fails | Different format attributes/paths | Format-specific support |
| User still has old permissions | Unupdated session/cache or membership | Re-login, cache/session, role mapping |
| Publisher upload 403 | Missing action/selector or out-of-scope path | Upload action, hosted repo, effective roles |
| User deletes unexpectedly | Another role has broad delete | Effective privileges and memberships |

Runbook:
1. Record principal, repository, request URL/path, method, and HTTP status.
2. Identify which format/repository the artifact belongs to.
3. Inspect the expression and actual paths/attributes.
4. Inspect privilege: repository, format, selector, and actions.
5. Check all roles, groups, direct assignments, and anonymous access.
6. Compare positive/negative tests.
7. Check sessions/caches when group mappings change.
8. Adjust selector/roles in staging.
9. Retest browse/read/write/delete with test identities.
10. Record results and update the runbook/owner.

## 14. Practice Scenarios

**Scenario A.** Team Payments shares a Maven hosted repository and should only read `com.acme.payments`.

**Answer:** Create a selector restricting Maven format and the namespace path; create a Repository Content Selector privilege with the appropriate repository/actions; attach to a reader role; verify Payments POM/JAR are readable and Mobile is denied. Confirm no repository-wide read role remains.

**Scenario B.** A user has the Payments selector yet can still read Mobile.

**Answer:** The user may receive repository-wide browse/read privileges from another role, an LDAP group, or anonymous access. Check effective permissions, not just the selector alone.

**Scenario C.** A user can browse packages, but Maven restore returns 403.

**Answer:** Check the `read` action and requests for POM/JAR/checksums/metadata. Browse and read may be separate actions; test the Maven client for your Nexus version.

**Scenario D.** Prefix `/com/acme/payments` also matches `payments-old`.

**Answer:** Enforce path boundaries with a trailing slash if the representation suits it, e.g., `/com/acme/payments/`; test edge cases as well.

**Scenario E.** A CI publisher uploads outside its namespace.

**Answer:** Check whether the add/upload privilege has the selector on the right repository and whether the identity holds any other broad permissions. Test allowed and forbidden upload paths.

**Scenario F.** Multiple teams lose access after an expression edit.

**Answer:** Identify roles/privileges reusing the selector, compare old/new expressions, roll back per the change record, and test each team.

**Scenario G.** A Maven selector cannot be reused as-is for npm.

**Answer:** Paths/attributes depend on format. Use a selector supported for that format/version or split repositories; do not copy an expression and only swap the format string without testing.

## 15. Acceptance Checklist

- [ ] Nexus version/edition and content selector capabilities identified.
- [ ] Repository format and paths/attributes evaluated by the selector engine identified.
- [ ] Expression has an owner, clear name, and minimal scope.
- [ ] Positive and negative tests exist, including similar prefix paths.
- [ ] Correct Repository Content Selector privilege created.
- [ ] Correct repository, selector, and actions chosen per version.
- [ ] Privilege attached to a dedicated role; no unintended broad permissions granted.
- [ ] LDAP groups, local roles, built-in roles, and anonymous access checked.
- [ ] Effective permissions verified using test identities.
- [ ] Browse/read and upload/delete tested if used.
- [ ] Tested with real package clients/APIs, not just the UI.
- [ ] Selector changes include review, staging tests, audit, and rollback.
- [ ] Runbook exists for 403, missing metadata, and expression mismatches.
- [ ] Separate repositories considered if stronger isolation boundaries are required.

## 16. Conclusion

Content selectors narrow the scope of content to which a Nexus privilege applies, typically using CSEL expressions based on format and supported paths/attributes. To restrict access, create a selector, create a Repository Content Selector privilege with the appropriate repository/actions, and assign that privilege to users/groups via a role.

Selectors do not create permissions on their own and do not negate broad permissions from other roles. Always inspect effective permissions, anonymous access, and group mappings; test both allowed and denied access using real clients. When paths, formats, actions, or versions differ, verify documentation and test in a sandbox. If strong data isolation is required, consider separate repositories rather than relying solely on a selector expression.
