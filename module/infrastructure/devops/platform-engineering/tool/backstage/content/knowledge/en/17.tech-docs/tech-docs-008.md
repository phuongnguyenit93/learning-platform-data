# Setting Up Edit or Feedback Links Back to the Source

## Lesson objectives

After this lesson, you can:

- Explain how TechDocs creates links to the source repository and Markdown file.
- Configure repo_url and edit_uri in mkdocs.yml.
- Choose the right branch, documentation directory, and file path for GitHub or GitLab.
- Set up edit links and feedback links for self-hosted GitHub/GitLab.
- Distinguish TechDocs source documentation links from Software Catalog metadata edit links.
- Hide the feedback link when the portal does not want to display this feature.
- Verify links from the TechDocs page of the DEVOPS_BACKSTAGE portal.

## 1. Why does TechDocs need links back to the source?

TechDocs follows the docs-like-code philosophy: documentation is written in Markdown, stored alongside software repositories, and built into a website for reading inside Backstage. When reading a documentation page, developers typically need two follow-up actions:

- Edit this page: open the exact Markdown file in the repository to update content and create a commit or pull request per the Git provider's workflow.
- Leave feedback: open the repository's issue creation page pre-filled with a title and link to the TechDocs page being viewed so readers can report errors or suggest improvements.

These two links shorten the path from spotting inaccurate documentation to where it can be fixed or reported. They also keep documentation anchored to a canonical source managed by Git, reviews, and change history.

```mermaid
flowchart TD
    A[User reads TechDocs page] --> B{What action is needed?}
    B -->|Edit content| C[Edit this page]
    B -->|Report bug / suggest change| D[Leave feedback]
    C --> E[Repository and source Markdown file]
    E --> F[Commit or Pull Request]
    D --> G[GitHub Issues or GitLab Issues]
    F --> H[CI builds TechDocs]
    G --> I[Owner team receives feedback]
    H --> J[TechDocs updates in Backstage]
```

TechDocs does not store user edits inside the generated HTML store. The edit button must lead to the source file in the repository. The feedback button leads to the issue tracker of a Git provider recognized by TechDocs.

## 2. Two core settings in mkdocs.yml

TechDocs uses MkDocs to build documentation. Two MkDocs project attributes define the repository and edit path:

- repo_url: URL of the repository containing source code and documentation.
- edit_uri: path from the repository URL to the docs folder, including branch and documentation directory path.

Example configuration for a GitHub repository:

```yaml
site_name: Orders API
repo_url: https://github.com/acme/orders-api/
edit_uri: edit/main/docs/
```

With this configuration, docs/getting-started.md will have an edit link like:

```text
https://github.com/acme/orders-api/edit/main/docs/getting-started.md
```

MkDocs concatenates repo_url + edit_uri + file path inside docs_dir. Therefore, verify the exact branch, docs folder, and actual filenames in the repository.

### 2.1. repo_url

repo_url is the root URL of the repository. MkDocs uses it to create a link to the source repository in the theme; TechDocs also uses the host information to identify the Git provider for feedback links.

Example:

```yaml
repo_url: https://github.com/acme/platform-service/
```

Use the canonical repository URL, not the URL of a built TechDocs page, a raw file URL, or a generated HTML folder URL.

### 2.2. edit_uri

edit_uri specifies the edit path relative to repo_url. This value must match the URL structure of the Git provider:

| Provider | Example edit_uri | File edit URL |
| --- | --- | --- |
| GitHub | edit/main/docs/ | .../edit/main/docs/guide.md |
| GitLab | -/edit/main/docs/ | .../-/edit/main/docs/guide.md |
| Bitbucket | src/main/docs/ | .../src/main/docs/guide.md |

TechDocs supports built-in edit/feedback functionality for GitHub and GitLab. MkDocs can generate repository/edit links for many other hosts, but do not assume TechDocs feedback issue links work with every provider.

MkDocs automatically infers default edit_uri values for GitHub, GitLab, and Bitbucket when only repo_url is set. However, explicitly declare edit_uri in the repository to point to the actual branch in use and real docs directory, rather than relying on defaults like master or default.

### 2.3. Empty edit_uri to disable the edit link

If you do not want to display an edit link, set:

```yaml
repo_url: https://github.com/acme/orders-api/
edit_uri: ''
```

MkDocs uses an empty string to disable automatic edit URI generation. The TechDocs FAQ requires both repo_url and edit_uri to enable integrated edit/feedback buttons. Thus, if you remove the edit URI, also recheck the feedback link on the deployed TechDocs version.

## 3. Configuring for GitHub

Suppose the repository has the structure:

```text
orders-api/
├── catalog-info.yaml
├── mkdocs.yml
└── docs/
    ├── index.md
    ├── getting-started.md
    └── operations/
        └── deploy.md
```

`mkdocs.yml` file:

```yaml
site_name: Orders API
repo_url: https://github.com/acme/orders-api/
edit_uri: edit/main/docs/
```

Example generated URLs:

| Source file | Edit URL |
| --- | --- |
| docs/index.md | https://github.com/acme/orders-api/edit/main/docs/index.md |
| docs/getting-started.md | https://github.com/acme/orders-api/edit/main/docs/getting-started.md |
| docs/operations/deploy.md | https://github.com/acme/orders-api/edit/main/docs/operations/deploy.md |

With a public GitHub repository, readers can view source. To edit and commit, users need to sign in and have appropriate permissions or create a fork/pull request per repository policy.

## 4. Configuring for GitLab

GitLab uses the -/ segment in edit URLs. Example:

```yaml
site_name: Orders API
repo_url: https://gitlab.com/acme/orders-api/
edit_uri: '-/edit/main/docs/'
```

The path for docs/operations/deploy.md will be:

```text
https://gitlab.com/acme/orders-api/-/edit/main/docs/operations/deploy.md
```

For GitLab, confirm the instance has issue tracker enabled if you want to use feedback links. File edit permissions depend on project permissions and user login state.

## 5. How is the feedback link generated?

TechDocs can display a **Leave feedback** button next to the edit link. According to official documentation, this feature is supported for documentation whose source repository is on **GitHub or GitLab**.

When a user selects feedback, TechDocs opens the repository's issue creation page pre-filled with a title and a link to the documentation page being viewed. Users can add an error description, reproduction steps, or suggestions and submit the issue.

There is no separate standard MkDocs property named feedback_uri to set a custom issue URL. TechDocs detects the provider from the host in repo_url and uses edit_uri plus the source page context to support the integrated buttons.

### 5.1. Conditions for the feedback link to appear

Check in order:

1. mkdocs.yml has repo_url pointing to the source repository.
2. mkdocs.yml has edit_uri pointing to the right branch and docs directory.
3. The host is recognized by TechDocs as GitHub or GitLab.
4. If using a self-managed host without github or gitlab in its hostname, configure integrations in app-config.yaml.
5. The repository has its issue tracker enabled and the user has permission to create issues.

The feedback link is a navigation convenience. Creating issues remains subject to GitHub/GitLab access controls and policies; Backstage does not automatically grant write access to repositories.

### 5.2. Do not confuse edit link with feedback link

| Link | Destination | Purpose |
| --- | --- | --- |
| Repository link | Repository root page | View source code and repository structure. |
| Edit this page | Specific Markdown file on specific branch | Edit documentation content. |
| Leave feedback | Repository's issue creation form | Report errors or propose changes. |

The edit link must point to the exact Markdown file. The feedback link must open the issue tracker. These two links are related but do not replace each other.

## 6. GitHub Enterprise and self-hosted GitLab

TechDocs detects GitHub/GitLab by hostname. If the hostname contains the string github or gitlab, the system can recognize the provider directly. For self-hosted servers with custom domains, such as code.acme.internal or git.acme.internal, declare the corresponding integration in app-config.yaml.

Example for GitHub Enterprise and self-managed GitLab:

```yaml
integrations:
  github:
    - host: code.acme.internal
  gitlab:
    - host: git.acme.internal
```

According to the TechDocs FAQ, only the host field in the integration entry is needed for TechDocs to recognize the provider for feedback links. If Backstage already has a full integration entry with tokens, API base URL, or other SCM settings, add the host to the existing entry rather than creating a duplicate config.

Example mkdocs.yml for GitHub Enterprise:

```yaml
site_name: Orders API
repo_url: https://code.acme.internal/platform/orders-api/
edit_uri: edit/main/docs/
```

Example mkdocs.yml for self-managed GitLab:

```yaml
site_name: Orders API
repo_url: https://git.acme.internal/platform/orders-api/
edit_uri: '-/edit/main/docs/'
```

The integration host above handles provider recognition in TechDocs. If a repository is private and the TechDocs backend needs to download source or CI needs to push generated docs, those steps still require credentials and appropriate access permissions. Declaring the host alone does not replace tokens or authentication configuration for Git operations.

## 7. Documentation in a monorepo or subdirectory

Some organizations store multiple Components in a single repository. In that case, the docs path may not sit at docs/ at the repository root.

Example:

```text
platform/
├── services/
│   ├── orders/
│   │   ├── catalog-info.yaml
│   │   ├── mkdocs.yml
│   │   └── docs/
│   │       ├── index.md
│   │       └── operations.md
│   └── payments/
│       ├── catalog-info.yaml
│       ├── mkdocs.yml
│       └── docs/
│           └── index.md
└── shared/
```

For Orders API, the repository URL remains the repository root, while the edit URI must include the service folder path:

```yaml
site_name: Orders API
repo_url: https://github.com/acme/platform/
edit_uri: edit/main/services/orders/docs/
```

The file services/orders/docs/operations.md will be opened via URL:

```text
https://github.com/acme/platform/edit/main/services/orders/docs/operations.md
```

When mkdocs.yml and catalog-info.yaml reside in a subdirectory, ensure the TechDocs source annotation points to the exact configuration location. Example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/team-orders
```

If the Catalog descriptor is at the repository root while TechDocs source is in a subdirectory, use an appropriate relative path such as dir:./services/orders. The TechDocs How-To recommends dir:. in typical setups where catalog-info.yaml, mkdocs.yml, and the docs directory live in the same folder.

If TechDocs uses the external builder, the backstage.io/techdocs-ref annotation should still be present in the entity descriptor so Backstage knows the entity has TechDocs enabled. In that setup, the annotation value is not used to build documentation; edit_uri is still taken from mkdocs.yml in the source repository to generate links back to Markdown files.

Do not confuse backstage.io/techdocs-ref with edit_uri:

- backstage.io/techdocs-ref tells TechDocs where to read source documentation to build or identify the entity's TechDocs.
- edit_uri tells MkDocs how to construct links from built pages back to source Markdown files.

## 8. Distinguishing from Software Catalog's backstage.io/edit-url

Backstage has the backstage.io/edit-url annotation, but this annotation serves **Catalog entity metadata**, not edit links for individual TechDocs pages.

Example of a Catalog descriptor generated from a Jsonnet file in a monorepo:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  annotations:
    backstage.io/view-url: https://github.com/acme/catalog/blob/main/services/orders.jsonnet
    backstage.io/edit-url: https://github.com/acme/catalog/edit/main/services/orders.jsonnet
spec:
  type: service
  lifecycle: production
  owner: group:default/team-orders
```

Meaning:

- backstage.io/view-url points to the canonical source metadata for viewing.
- backstage.io/edit-url points to the source file used to manage entity metadata.
- repo_url and edit_uri in mkdocs.yml generate links to the repository and documentation files.

If Catalog metadata lives in Jsonnet, a YAML template, or a separate repository, backstage.io/edit-url can point to that file. It does not replace the edit URI for TechDocs Markdown.

## 9. Hiding the feedback link in the TechDocs UI

Some portals do not want to provide a feedback button, for instance when the issue tracker is not open to users or the organization uses a different internal feedback process.

With the **New Frontend System**, you can disable the feedback link via extension configuration in app-config.yaml:

```yaml
app:
  extensions:
    - page:techdocs/reader:
        config:
          withoutFeedbackLink: true
    - entity-content:techdocs:
        config:
          withoutFeedbackLink: true
```

The two extensions correspond to:

- page:techdocs/reader: standalone TechDocs reader page.
- entity-content:techdocs: TechDocs tab in the Catalog entity detail page.

Configure both locations for consistent behavior. The withoutFeedbackLink option only hides the feedback link; it does not alter repo_url, edit_uri, or repository access permissions.

This option was introduced in the TechDocs 1.19.0 plugin line. If the application uses an older plugin version or the Old Frontend System, check the API/config for that specific release before applying the New Frontend System snippet.

## 10. Setup workflow for DEVOPS_BACKSTAGE

Suppose DEVOPS_BACKSTAGE has a Component named orders-api, whose source is stored in the GitHub repository acme/orders-api, main branch is main, and documentation is in the docs folder.

### Step 1. Inspect the source repository

- Locate the repository containing catalog-info.yaml and mkdocs.yml.
- Identify the exact branch users are allowed to edit.
- Identify MkDocs's docs_dir and the Markdown paths inside.
- Confirm GitHub/GitLab Issues are enabled if feedback is needed.

### Step 2. Configure MkDocs

```yaml
site_name: Orders API
repo_url: https://github.com/acme/orders-api/
edit_uri: edit/main/docs/
```

### Step 3. Verify TechDocs source annotation

In catalog-info.yaml:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
```

If documentation is in a subdirectory, replace dir:. with the appropriate relative path.

### Step 4. Verify provider configuration

For public GitHub or recognizable GitHub hostnames, extra integration entries are usually unnecessary just for feedback detection. For self-managed GitHub Enterprise/GitLab with custom hostnames, add the host to the corresponding integration in app-config.yaml.

### Step 5. Build and verify

From the directory containing mkdocs.yml, run:

```bash
mkdocs build --strict
```

If the project builds TechDocs with the CLI, run the build process used by the repository/CI, e.g.:

```bash
techdocs-cli generate --no-docker
```

Check build logs and generated HTML. After TechDocs is published and displayed in Backstage:

1. Open the Component's TechDocs page.
2. Select a page in a subdirectory to test file paths.
3. Click **Edit this page** and verify the branch, repository, and file are correct.
4. Click **Leave feedback** and verify the issue form opens in the right repository with a link to the current page.
5. Test with both an authorized account and a read-only account to verify login/permission behavior.

Note: mkdocs build --strict checks the build and MkDocs warnings; it does not verify whether the Git host correctly recognizes feedback links in the Backstage UI. You must verify directly in the TechDocs reader.

## 11. Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| No Edit this page button | Missing repo_url/edit_uri or edit_uri is empty. | Declare repository URL and edit path in mkdocs.yml. |
| Edit button opens wrong branch | edit_uri uses master/default while repository uses main or another branch. | Explicitly specify the actual branch in edit_uri. |
| Edit button returns 404 | Wrong repository URL, docs directory, or file path. | Test concatenating repo_url + edit_uri + source file path. |
| Edit button opens index file instead of current page | Wrong edit URI config or page path mismatches docs_dir. | Check documentation paths and MkDocs config. |
| Edit appears but Leave feedback does not | Host not recognized as GitHub/GitLab or missing repo_url/edit_uri. | Check host and integrations config for self-hosted servers. |
| Feedback link opens wrong host | Integration host or repo_url points to wrong Git server. | Align hostname in repo_url and integrations. |
| Feedback link opens non-existent issue tracker | Repository has Issues disabled or project disallows issue creation. | Enable issue tracker or use a different feedback process. |
| User clicks Edit but is prompted to log in | Repository is private or user lacks permission. | Log into Git host and request access; Backstage does not grant repo permissions. |
| GitHub Enterprise lacks feedback | Custom host not declared under integrations.github. | Add exact host to GitHub integration. |
| Self-managed GitLab lacks feedback | Custom host not declared under integrations.gitlab. | Add exact host to GitLab integration. |
| Edit link points to wrong docs folder in monorepo | edit_uri missing Component folder prefix in repository. | Prepend monorepo path before docs directory. |
| Changed mkdocs.yml yet TechDocs still uses old links | Site not rebuilt/republished or frontend reading stale artifact. | Re-run CI/build, publish site, and check cache. |
| Catalog Edit link opens wrong file | Used backstage.io/edit-url with a Markdown page URL. | Only use that annotation for metadata files; use repo_url/edit_uri for TechDocs. |
| Feedback link still shown despite wanting it off | Did not configure both reader page and entity content page, or plugin too old. | Set withoutFeedbackLink on both extensions and check version. |

## 12. Hands-on lab: configure Edit and Feedback for Orders API

### Prompt

DEVOPS_BACKSTAGE has a Component orders-api. Source documentation resides in GitHub repository acme/orders-api, branch main, directory docs. Readers need to edit pages and submit feedback directly from TechDocs.

### Step 1. Configure MkDocs

Write mkdocs.yml with repo_url and edit_uri pointing to the right repository, branch, and docs directory.

### Step 2. Verify source annotation

Ensure catalog-info.yaml has backstage.io/techdocs-ref: dir:. if MkDocs configuration resides in the same folder as the descriptor.

### Step 3. Build and publish

Run the build following the project's local or CI workflow. Publish the site so the TechDocs backend serves the new documentation version.

### Step 4. Test edit link

Open docs/operations/deploy.md in TechDocs. Select Edit and confirm the URL points to:

```text
https://github.com/acme/orders-api/edit/main/docs/operations/deploy.md
```

### Step 5. Test feedback link

Select Leave feedback. Confirm the issue form opens on repository acme/orders-api, pre-populated with a title and link to the documentation page. Submit a test issue in a sandbox repository if permitted.

### Step 6. Extend for GitHub Enterprise

Change the repository to host code.acme.internal. Add the corresponding host to integrations.github in app-config.yaml, then rebuild/republish and test feedback.

### Completion criteria

- [ ] repo_url points to the right source repository.
- [ ] edit_uri points to the right branch and docs directory.
- [ ] TechDocs source annotation points to the location containing mkdocs.yml.
- [ ] Edit this page opens the right Markdown file.
- [ ] Leave feedback opens the right GitHub/GitLab issue tracker.
- [ ] Self-hosted hosts are declared under integrations.
- [ ] Users understand that links do not grant repository write permissions.
- [ ] Catalog backstage.io/edit-url is distinguished from TechDocs edit links.

### Self-check questions

**1. What is the role of repo_url?**

It specifies the repository containing source and helps MkDocs/TechDocs identify the Git provider.

**2. How is edit_uri combined?**

MkDocs combines repo_url, edit_uri, and the file path inside docs_dir to build the URL opening the source file.

**3. Which providers does the TechDocs feedback link support?**

Built-in support for GitHub and GitLab. For self-managed hosts with custom hostnames, the host must be declared under integrations.

**4. Is a separate feedback_uri setting needed?**

There is no standard MkDocs feedback_uri setting. TechDocs uses repo_url, edit_uri, and provider recognition to construct the feedback link.

**5. Does backstage.io/edit-url replace edit_uri?**

No. backstage.io/edit-url changes the metadata edit link on the Catalog page; edit_uri creates links to Markdown documentation files in TechDocs.

**6. Why might an Edit link open the right file yet the user cannot edit it?**

The link merely navigates to the Git host. Users still need to be signed in and have repository write permissions or create a pull request per organizational policy.

## References

- [Backstage — TechDocs FAQ](https://backstage.io/docs/features/techdocs/faqs/): repo_url/edit_uri requirements, GitHub/GitLab support, and integrations config for self-managed hosts.
- [Backstage — TechDocs How-To Guides](https://backstage.io/docs/features/techdocs/how-to-guides/): configuring TechDocs reader and the withoutFeedbackLink option for reader/entity pages.
- [Backstage — Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/): techdocs-ref, view-url, and edit-url on Catalog entities.
- [MkDocs — Configuration](https://www.mkdocs.org/user-guide/configuration/): repo_url, edit_uri, edit_uri_template, and source URL concatenation.
- [Backstage — TechDocs Getting Started](https://backstage.io/docs/features/techdocs/getting-started/): TechDocs configuration and role of source annotations.

## Conclusion

Edit and feedback links help TechDocs readers return to the exact documentation source to contribute. In mkdocs.yml, repo_url defines the repository and edit_uri defines the branch and Markdown folder; TechDocs uses these values to display Edit and build feedback links for GitHub/GitLab. For self-managed hosts, declare integration hosts for provider recognition. DEVOPS_BACKSTAGE must also distinguish these links from Catalog's backstage.io/edit-url, verify permissions on the Git host, and confirm actual URLs after every build/publish.
