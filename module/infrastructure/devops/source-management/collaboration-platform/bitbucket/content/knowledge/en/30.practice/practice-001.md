# Setting Up a Workspace and Project for a Sample Java Development Team

A Java team needs a unified place to store source code, manage members, assign role-based permissions, and review changes before bringing code into the main branch. In Bitbucket Cloud, the organizational structure typically starts with a **workspace**, inside the workspace is a **project**, and inside the project are **Git repositories**. A project helps group repositories belonging to the same product and apply permissions/branch policies at a shared scope.

This practice lab sets up a sample environment for the **Payments** team: creating or selecting an organization workspace, creating the `PAY` project, adding user groups, creating the Java Maven repository `payments-service`, pushing the initial code to Bitbucket, creating a pull request, reviewing it, and configuring protection for the `main` branch. The final part enables Bitbucket Pipelines to automatically run builds/tests for the Java project.

> **Product scope:** The UI steps and Pipelines configuration in this guide are for **Bitbucket Cloud**. Currently, new Cloud workspaces are created in **Atlassian Administration**; users no longer create workspaces directly from the Bitbucket Cloud UI. If the organization already has a workspace, request access and create the project inside the existing workspace. **Bitbucket Data Center** uses an instance → project → repository structure and does not have a workspace object like Cloud. Data Center also does not include built-in Bitbucket Pipelines; organizations typically integrate with CI/CD tools such as Bamboo or Jenkins. Check admin permissions and the organization's service plan before practicing.

## 1. Expected Outcomes

After completing this lab, learners will be able to:

1. Explain the roles of a workspace, project, and repository in Bitbucket Cloud.
2. Create or access an organization-managed workspace.
3. Create a dedicated project for a Java product and choose an easily recognizable project key.
4. Create role-based member groups and assign appropriate permissions.
5. Create a private Git repository inside a project.
6. Create a runnable Java Maven skeleton with unit tests.
7. Clone the repository, create a feature branch, commit, and push code.
8. Open a pull request, review it, and address feedback.
9. Configure branch restrictions for `main` and understand merge check limitations across Cloud plans.
10. Configure Bitbucket Pipelines to run `mvn verify`.
11. Verify results using an acceptance matrix and record handover information.

## 2. Lab Context

Sample company **Acme** builds a payment processing service. The team has the following roles:

| Role Group | Responsibilities | Expected Permissions |
| --- | --- | --- |
| Workspace administrators | Administer workspace, members, and workspace-level settings | Workspace admin; limited count |
| Payments project admins | Manage project, repositories, and project permissions | Project Admin |
| Payments developers | Develop Java code, create branches, and push changes | Project Write |
| Payments reviewers | Read code, review, and comment on pull requests | Project Read; elevate if the workflow requires it |
| Release managers | Coordinate merges/releases and manage branch policies | Project Write; granted merge permissions under branch policy |
| CI automation | Run builds/tests and report build status | Use Pipelines-managed identities/tokens; grant extra permissions only when a job genuinely needs them |

The environment is set up as follows:

| Component | Sample Value |
| --- | --- |
| Workspace name | Acme Engineering |
| Workspace ID | `acme-engineering` |
| Project name | Payments Platform |
| Project key | `PAY` |
| Repository | `payments-service` |
| Repository visibility | Private |
| Default branch | `main` |
| Java | 21 |
| Build tool | Maven |
| CI | Bitbucket Pipelines |
| Sample feature branch | `feature/PAY-101-java-skeleton` |

The Workspace ID and project key appear in URLs and repository links. Choose stable names consistent with the organization's conventions; avoid changing IDs after clone URLs and integration configs have been shared.

## 3. Understanding the Workspace → Project → Repository Structure

~~~mermaid
flowchart TD
    O["Acme organization"]
    W["Bitbucket Cloud workspace: acme-engineering"]
    G["Workspace groups"]
    P["Project: PAY / Payments Platform"]
    R1["Repository: payments-service"]
    R2["Repository: payments-web (extended)"]
    R3["Repository: payments-contracts (extended)"]
    O --> W
    W --> G
    W --> P
    P --> R1
    P --> R2
    P --> R3
~~~

### 3.1. Workspace

A workspace is the highest-level collaboration area in Bitbucket Cloud. A workspace groups members, groups, projects, and repositories. The Workspace ID is part of web URLs and clone URLs.

A workspace administrator can manage workspace settings and member permissions. Do not grant workspace admin to every developer; designate a small group responsible for administration.

### 3.2. Project

A project groups repositories belonging to the same product or workstream. A project key is a short, unique identifier within the workspace and is used in URLs. Project permissions let you grant consistent access across multiple repositories in a project.

In this lab:
- Project name: `Payments Platform`.
- Project key: `PAY`.
- Description: `Java services and shared components for the Payments platform.`

### 3.3. Repository

A repository stores Git history, branches, tags, source code, README, and build configuration. Each repository can have its own settings and permissions while also inheriting permissions from the project.

In this lab, the `payments-service` repository contains a minimal Maven Java service. As the product grows, `payments-web` or `payments-contracts` can be added in the same project.

### 3.4. Differences from Bitbucket Data Center

Bitbucket Data Center manages projects and repositories within an instance. When designing for Data Center, think in terms of this structure:

~~~text
Bitbucket Data Center instance
  └── Project
        └── Git repositories
~~~

Do not look for workspace settings in Data Center. Concepts like workspace groups, workspace IDs, and Cloud workspace administration belong to Bitbucket Cloud. Project/repository permissions and branch restrictions are still concepts you encounter in both editions, but the UI and administration model differ.

## 4. Creating or Selecting a Workspace

### 4.1. When the Organization Already Has a Workspace

This is the preferred case when the team belongs to an organization that already manages Bitbucket Cloud:

1. Sign in to Bitbucket Cloud with your company Atlassian account.
2. Open your avatar/profile in the navigation bar.
3. Select **All workspaces**.
4. Find the organization's workspace, for example `acme-engineering`.
5. If you do not see the workspace, contact a workspace administrator or organization administrator to be granted access.
6. Verify the workspace ID and membership policies before creating a project.

Do not create a new personal workspace just to bypass the organization's governance process. Company repositories must reside in an organization-controlled workspace.

### 4.2. Creating a New Workspace via Atlassian Administration

Under the current Bitbucket Cloud workflow:

1. Open `https://admin.atlassian.com`.
2. Sign in with an account that has organization administrator privileges.
3. Select **Atlassian apps** in the navigation bar.
4. Select **Add app**.
5. Select **Bitbucket**.
6. Enter the workspace name, for example `Acme Engineering`.
7. Check the Workspace ID generated from the workspace name.
8. Select **Agree and add** to create the workspace in the organization.

Some organizations restrict workspace creation. In that case, the requester must submit a request and wait for an organization administrator to approve or create the workspace on their behalf. The user who creates the workspace is granted workspace admin; add a second administrator according to internal policy to avoid relying on a single account.

### 4.3. Verifying Workspace Information

After gaining access, confirm:

- The workspace name matches the organization.
- The workspace ID is accurate and contains no sensitive information.
- Workspace privacy aligns with policy.
- Workspace admins are limited to responsible individuals.
- Domain/invitation configuration complies with company rules.
- A default group exists to onboard new members.
- Public/private repository policies are clearly understood.

A workspace in Private state does not automatically mean every project and repository inside it is private. Check the access permissions and visibility of each project/repository. If the organization's plan supports privacy enforcement, administrators can use policies to prevent public content as required.

## 5. Creating Groups and Assigning Member Permissions

### 5.1. Creating Role-Based Groups

In a Cloud workspace, open **Workspace settings → User groups** or the users/groups administration area enabled by the organization in Atlassian Administration. Menu names may vary depending on the organization-managed workspace model.

Create or confirm the following groups:

| Group | Example Members | Default Repository Access |
| --- | --- | --- |
| `payments-project-admins` | Product/platform owners | Admin |
| `payments-developers` | Java developers | Write |
| `payments-reviewers` | QA and senior reviewers | Read |
| `payments-release-managers` | Release engineers | Read by default; grant Write/merge per workflow |
| `payments-observers` | Stakeholders who need to view code | Read |

Do not add users to groups based on display job titles. Verify the group owner and membership list against the organization's identity source.

### 5.2. Understanding Workspace Permissions vs. Repository Access

A workspace group can have two different types of access:

- **Workspace/team permissions:** permissions to administer the workspace or create repositories.
- **Default repository access:** default access level for new repositories.

Do not grant **Administer team** or **Create repositories** to developers merely because they need to push code. Project permission `Write` is more appropriate for regular development teams.

### 5.3. Granting Permissions at the Project Level

Project permissions in Bitbucket Cloud have four hierarchical levels:

| Permission | Meaning |
| --- | --- |
| Read | View contents of repositories in the project |
| Write | Read, edit, and create content in repositories in the project |
| Create | Includes Write plus permission to create repositories in the project |
| Admin | Full administrative control over the project and its repositories |

Higher-level permissions include lower-level ones. For example, Admin includes Create, Write, and Read. Therefore, assign the lowest level sufficient to get the job done.

Once the project has been created:
1. Open project `PAY`.
2. Select **More actions (…) → Settings**.
3. Select **Project permissions**.
4. Select **Add users or groups**.
5. Add `payments-project-admins` with Admin permission.
6. Add `payments-developers` with Write permission.
7. Add `payments-reviewers` with Read permission.
8. Add `payments-release-managers` with permissions fitting the workflow, e.g., Write if they need to manage branches/releases.
9. Confirm and capture the permission list as evidence.

Project permissions apply to existing and new repositories in the project. If a repository has its own permissions, check both inherited and direct permissions.

### 5.4. Why Use Groups Instead of Individual Grants?

Groups help to:
- Onboard/offboard personnel from a single management point.
- Prevent permission drift across multiple repositories.
- Easily audit who has Write/Admin access.
- Easily adjust roles when team members rotate.
- Apply a consistent model to new repositories.

Do not create too many groups differing by only one person unless there is a clear separation requirement. Document the owner and purpose of each group.

## 6. Creating the Payments Platform Project

Only a workspace administrator can create a project in a Cloud workspace.

1. Switch to workspace `acme-engineering`.
2. Select **Create → Project**.
3. Enter **Name**: `Payments Platform`.
4. Check or edit **Key**: `PAY`.
5. Enter description: `Java services and shared components for the Payments platform.`.
6. Select **This is a private project** if only authorized members should view the project.
7. Choose an avatar if the organization has branding conventions.
8. Select **Create project**.

The project key must be unique within the workspace. Do not use an overly long key or change it frequently, because the key can appear in URLs, documentation links, and integration workflows.

After creation:
- Verify the project appears in the workspace list.
- Verify private/public visibility.
- Open project settings.
- Grant project permissions as described in section 5.
- Confirm whether branch restrictions will be applied at the project or repository level.

## 7. Creating the Java Repository

### 7.1. Creating the Repository Inside the Project

1. Select **Create → Repository**.
2. Select workspace `acme-engineering`.
3. Select project `PAY / Payments Platform`.
4. Enter repository name: `payments-service`.
5. Set repository access to **Private**.
6. If starting from an empty repository, choose to create a default README. If you already have a local Git repository with its own history, select **No** for README to avoid creating two unrelated initial histories.
7. Select version control system **Git**.
8. Select **Create**.

After creation, Bitbucket provides the clone URL. Use HTTPS or SSH according to company standards. With SSH, each developer must register their public key in their account; the private key must stay on the user's machine and must never be committed to the repository.

### 7.2. Repository Naming and Structure

Repository names should reflect the responsibility of the code:

| Name | Responsibility |
| --- | --- |
| `payments-service` | Java service handling payment business logic |
| `payments-web` | Web application / API gateway if separated |
| `payments-contracts` | Shared DTOs, schemas, or API contracts |

In this lab, only `payments-service` needs to be created.

Final Maven structure:

~~~text
payments-service/
├── .gitignore
├── README.md
├── pom.xml
├── bitbucket-pipelines.yml
└── src/
    ├── main/
    │   └── java/
    │       └── com/
    │           └── acme/
    │               └── payments/
    │                   └── GreetingService.java
    └── test/
        └── java/
            └── com/
                └── acme/
                    └── payments/
                        └── GreetingServiceTest.java
~~~

### 7.3. Choosing the Default Branch

Use `main` as the primary integration branch in this lab. Verify that the repository has an initial commit and `main` is set as the default branch. The branch name must align with the project branching model and CI conventions.

If the repository has no commits yet, the default branch may not appear yet. Create an initial commit first, then check the default branch in repository settings.

## 8. Preparing the Java Environment on the Developer Machine

On the lab machine, install:
- Git.
- JDK 21.
- Apache Maven 3.9 or later, or Maven Wrapper per project standards.
- A Java IDE such as IntelliJ IDEA, Eclipse, or VS Code with Java extensions.

Verify the environment:

~~~bash
git --version
java -version
mvn -version
~~~

Configure commit identity if not already set on the machine:

~~~bash
git config --global user.name "Nguyen Van An"
git config --global user.email "an@example.com"
~~~

Use an organization-approved work name and email so commit history can be attributed to the right contributor. Do not put tokens or passwords into Git commands, remote URLs, or committed configuration files.

## 9. Creating the Java Maven Skeleton

Clone the newly created repository:

~~~bash
git clone https://bitbucket.org/acme-engineering/payments-service.git
cd payments-service
~~~

Replace the sample URL with the actual clone URL provided by Bitbucket. If using SSH, select the SSH URL on the repository page.

### 9.1. Creating pom.xml

Create `pom.xml` at the repository root:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.payments</groupId>
    <artifactId>payments-service</artifactId>
    <version>0.1.0-SNAPSHOT</version>
    <name>Payments Service</name>
    <description>Sample Java service for the Payments platform</description>

    <properties>
        <maven.compiler.release>21</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.11.4</junit.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>21</release>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The versions above establish a reproducible baseline for the lab. In a real project, use the JDK, Maven, JUnit, and plugin versions approved by the platform team; upgrade versions according to the organization's dependency management.

### 9.2. Creating the Java Class

Create `src/main/java/com/acme/payments/GreetingService.java`:

~~~java
package com.acme.payments;

public class GreetingService {

    public String greeting(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }

        return "Hello, " + name;
    }
}
~~~

This class illustrates a small business rule: the recipient name must not be blank.

### 9.3. Creating Unit Tests

Create `src/test/java/com/acme/payments/GreetingServiceTest.java`:

~~~java
package com.acme.payments;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreetingServiceTest {

    private final GreetingService service = new GreetingService();

    @Test
    void returnsGreetingForValidName() {
        assertEquals("Hello, An", service.greeting("An"));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(IllegalArgumentException.class, () -> service.greeting(" "));
    }
}
~~~

The tests cover a valid case and an invalid input case. In a real project, expand tests for null, Unicode, boundary inputs, and Payments business rules.

### 9.4. Creating .gitignore

Create `.gitignore`:

~~~gitignore
# Maven
target/

# IDE
.idea/
*.iml
.classpath
.project
.settings/

# Operating system
.DS_Store
Thumbs.db

# Local environment
.env
.env.*
!.env.example
~~~

Do not ignore sample configuration files needed for the build. Never commit real `.env` files, credentials, private keys, keystores, or environment secrets.

### 9.5. Writing the README

Create or update `README.md` with the following information:
- Service name and purpose.
- JDK/Maven requirements.
- Build/test commands.
- Source layout.
- How to run the application when an entry point exists.
- Branch/PR workflow.
- Team owner or support channel.

Example build section in README:

~~~markdown
# Payments Service

Sample Java service for the Acme Payments platform.

## Requirements

- JDK 21
- Maven 3.9+

## Verify

Run `mvn -B clean verify` from the repository root.

## Source layout

- `src/main/java`: application code
- `src/test/java`: unit tests
~~~

Ensure the real README accurately reflects the repository structure and build commands used by the team.

## 10. Running the Build and Initial Commit

Run in the repository directory:

~~~bash
mvn -B clean verify
git status
~~~

Expected results:
- Maven finishes with `BUILD SUCCESS`.
- Both unit tests pass.
- The `target/` directory is created but not committed.
- Git status shows the source/config files to be placed under version control.

If the build fails:
1. Check `java -version` and `mvn -version`.
2. Confirm Maven is using JDK 21.
3. Verify the package path matches the package declaration.
4. Check dependency downloads and network connectivity.
5. Read the first compiler/test error instead of looking only at the final BUILD FAILURE line.

Commit the skeleton:

~~~bash
git add README.md .gitignore pom.xml src
git commit -m "PAY-101 add Java service skeleton"
~~~

If the repository already had a README commit created from the UI, the new commit will build on top of the cloned history. Do not run `git init` and create a new history alongside an existing remote.

## 11. Creating a Feature Branch and Pushing to Bitbucket

Do not develop directly on `main`. Create a branch tied to the work item:

~~~bash
git switch -c feature/PAY-101-java-skeleton
git add .
git commit -m "PAY-101 add Java service skeleton"
git push -u origin feature/PAY-101-java-skeleton
~~~

If the initial commit was already created on the feature branch, there is no need to create another empty commit. You can verify with:

~~~bash
git branch --show-current
git log --oneline -5
git remote -v
~~~

Suggested branch conventions:

| Type | Prefix | Example |
| --- | --- | --- |
| Feature | `feature/` | `feature/PAY-101-java-skeleton` |
| Bug fix | `bugfix/` | `bugfix/PAY-112-null-name` |
| Release | `release/` | `release/1.0.0` |
| Hotfix | `hotfix/` | `hotfix/PAY-140-payment-timeout` |

Branch names help reviewers understand the purpose and link to the ticket. Do not use names containing sensitive information or hard-to-search content.

## 12. Creating a Pull Request for Review

After pushing the feature branch:

1. Open the `payments-service` repository on Bitbucket.
2. Select **Create pull request** or open the PR creation prompt that appears after pushing.
3. Select source branch `feature/PAY-101-java-skeleton`.
4. Select destination branch `main`.
5. Set the title: `PAY-101 Add Java service skeleton`.
6. Describe the goal, key changes, and how it was tested.
7. Add reviewers from `payments-reviewers` or individuals designated by the project owner.
8. Select **Create pull request**.

Sample PR description:

~~~markdown
## Summary
- Add the initial Maven project structure.
- Add GreetingService with input validation.
- Add JUnit tests for valid and blank names.

## Validation
- [x] mvn -B clean verify
- [ ] Reviewer checked the source and tests

## Risk
Low. This change adds a small sample service skeleton.
~~~

### 12.1. Code Review

Reviewers should check:
- Whether package/class names follow conventions.
- Whether input validation is appropriate.
- Whether tests verify critical behavior.
- Whether any secrets, build output files, or IDE files were accidentally committed.
- Whether the README has enough information for the next person.
- Whether the build status passes on the latest commit.

Reviewers can:
- Comment on specific lines of code.
- Create tasks to request fixes.
- Approve if the changes meet requirements.
- Request changes if modifications are needed.

The author addresses feedback on the same feature branch:

~~~bash
git add .
git commit -m "PAY-101 address review feedback"
git push
~~~

Bitbucket updates the pull request when the source branch receives new commits. Reviewers re-check the updated diff and build status before merging.

### 12.2. Merging the PR

Once the review is complete and checks pass:
1. Confirm the source/destination branches are correct.
2. Confirm the build status belongs to the latest commit.
3. Confirm no unresolved review tasks remain.
4. Select the merge strategy per project convention.
5. Merge the PR.
6. Delete the source branch if policy allows.
7. Verify `main` received the expected commit.

Squash merge often keeps `main` history clean for small features; merge commit preserves branch structure; fast-forward is suitable only when history and policy allow it. The team should agree on a consistent strategy rather than leaving it arbitrary per PR.

## 13. Protecting main with Branch Restrictions and Merge Checks

### 13.1. Project Branching Model

Workspace/project admins can configure a branching model at the project level to standardize branch types and prefixes across repositories.

Suggestions for Payments:

| Branch Type | Name/Prefix | Purpose |
| --- | --- | --- |
| Development | `main` | Integration branch |
| Production | Per release policy | Release preparation branch |
| Feature | `feature/` | Feature development |
| Release | `release/` | Release preparation |
| Bugfix | `bugfix/` | Bug fixes |
| Hotfix | `hotfix/` | Emergency fixes |

Go to **Project → More actions (…) → Settings → Branching model** and choose branch types and prefixes matching the workflow. Only workspace/project admins can change this configuration at the project level.

### 13.2. Adding a Branch Restriction for main

Go to **Project → Settings → Branch restrictions**. Create a restriction for the `main` branch:

- Branch or pattern: `main`.
- Restrict direct write access to `main` per policy.
- Allow merging via pull requests for approved groups.
- Only release managers or responsible individuals may push directly if an approved exception exists.
- Do not create broader `*` wildcard rules without understanding how rules overlap.

Project-level branch restrictions apply across repositories in the project, helping maintain a consistent workflow. If only one repository needs an exception, document the reason clearly and manage it at the repository level per process.

### 13.3. Configuring Merge Checks

Recommended conditions for PRs into `main`:

| Check | Sample Value | Goal |
| --- | --- | --- |
| Minimum approvals | 1 | At least one reviewer approves |
| No unresolved tasks | Required/recommended | No feedback is missed |
| Successful builds for latest commit | 1 | Code has passed CI |
| No failed builds | Enabled | Do not merge commits with failed builds |
| Requested changes | None remaining | Author addressed review feedback |

Merge checks work alongside branch permissions to control the merge workflow. Build checks can use Bitbucket Pipelines, integrated CI tools, or the commit status REST API.

### 13.4. Notes on Bitbucket Cloud Plans

Some basic merge checks may only display warnings to users. **Preventing a merge when merge checks are unresolved** is a Bitbucket Cloud Premium feature. Therefore:
- Check the workspace's current plan.
- Do not claim that a warning blocks merges if the workspace lacks the corresponding enforcement.
- Use branch restrictions to block direct pushes to `main`.
- If mandatory enforcement is required, confirm Premium or a compatible control solution is enabled.

## 14. Enabling Bitbucket Pipelines for Java Maven

Bitbucket Pipelines runs builds inside Docker containers. The repository needs a `bitbucket-pipelines.yml` file at the root, and Pipelines must be enabled in repository settings.

### 14.1. Creating the Pipeline

Create `bitbucket-pipelines.yml`:

~~~yaml
image: maven:3.10-eclipse-temurin-21-noble

pipelines:
  default:
    - step:
        name: Build and test
        caches:
          - maven
        script:
          - mvn -B -ntp clean verify

  pull-requests:
    '**':
      - step:
          name: Validate pull request
          caches:
            - maven
          script:
            - mvn -B -ntp clean verify
~~~

The example image pins Maven 3.10 and Eclipse Temurin JDK 21 on Ubuntu Noble. In production use, inspect image tags, apply patches on schedule, and consider pinning digests for exact image control. Do not use `latest` when reproducible builds are required.

The pipeline runs:
- Default build/test on pushes matching the configured triggers.
- Pull request build/test when a PR is created or updated.

If the organization does not want two duplicate pipelines running for the same commit, adjust `default`, `branches`, and `pull-requests` according to the team's trigger policy.

### 14.2. Enabling and Testing Pipelines

1. Open the `payments-service` repository.
2. Go to **Repository settings → Pipelines → Settings**.
3. Enable Pipelines if not already enabled.
4. Commit `bitbucket-pipelines.yml` to a feature branch.
5. Push the branch to Bitbucket.
6. Open the **Pipelines** tab to watch the run.
7. Confirm the `Build and test` step finishes successfully.
8. Open a PR and confirm the pipeline runs for the PR.
9. Confirm the build status appears on the PR.

If the build fails, inspect the step logs for Maven/JDK/dependency errors. Do not put passwords in YAML. For private Maven repositories, store credentials in secured repository/deployment variables and reference environment variables per Pipelines documentation.

### 14.3. Connecting Build Status to Merge Checks

After the pipeline runs:
- Enable the merge check requiring at least one successful build for the latest commit.
- Verify the PR displays the build status.
- Create a commit with a failing test in a test branch to verify a red build.
- Confirm the merge policy reacts as expected for the service plan and enforcement configuration.
- Restore passing tests before merging.

Do not treat a passing pipeline on an older commit as proof that the latest commit has been verified.

## 15. Verifying Permissions Through Practical Actions

Do not rely solely on reading group names on the Settings screen. Verify permissions using representative accounts:

| Actor | Action | Expected Result |
| --- | --- | --- |
| Workspace admin | Create project | Succeeds |
| Project admin | Modify project permissions | Succeeds |
| Developer | Clone private repository | Succeeds |
| Developer | Push feature branch | Succeeds |
| Developer | Push directly to protected `main` | Blocked by branch restriction |
| Reviewer Read | Clone/read code and review PR | Succeeds according to granted permissions |
| Observer Read | Push code | Rejected |
| User outside workspace | Open private repository | No access |
| Release manager | Merge PR meeting policy | Succeeds |
| CI pipeline | Run Maven verify | Build status is recorded |

If a person inherits permissions from multiple groups, their effective access may be higher than what appears on a single permission line. Check both permissions inherited from the project and direct repository permissions.

## 16. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Cannot see workspace | Not invited or organization has not granted app access | Ask workspace/org admin to grant access |
| Cannot create workspace | Organization restricts workspace creation | Use existing workspace or request org admin approval |
| Cannot create project | Account is not a workspace admin | Ask workspace admin to create project or grant proper role |
| Cannot create repository | Lacks Create/Admin permission on project/workspace | Check project permissions and group membership |
| Repository accidentally public | Wrong visibility chosen during creation | Change repository to Private and re-check access |
| Cannot clone via SSH | Public key not registered or wrong private key used | Check SSH key and clone URL |
| Push rejected | Only Read access or blocked by branch restriction | Check project/repository permissions and branch rules |
| PR does not trigger pipeline | Pipelines disabled or YAML misplaced/invalid syntax | Enable Pipelines, verify file at root and YAML indentation |
| Maven build error | JDK/Maven mismatch or failing test | Check image, Java release, dependencies, and logs |
| PR reports missing build | Pipeline has not run on latest commit or status not integrated | Re-run pipeline and verify commit SHA |
| Merge checks only warn | Workspace lacks Premium enforcement | Verify plan and configuration; do not treat warnings as hard blocks |
| Direct push still reaches main | Missing branch restriction or non-matching rule | Check branch name, write permissions, and rule overlap |
| Reviewer cannot see PR | Lacks Read access or reviewer not added | Grant project/repo Read and add the right reviewer |
| New repository lacks group access | Default repository access or project permissions not configured | Check group defaults and project permissions |

## 17. Extended Exercises

After completing the `payments-service` repository, carry out the following exercises in the lab environment:

### Exercise A — Adding Members

- Add a test developer to `payments-developers`.
- Verify they can clone and push a feature branch.
- Add an observer to `payments-observers`.
- Verify the observer can read the repository but cannot push.
- Remove a user from a group and verify permissions change according to policy.

### Exercise B — Creating a Second Repository

- Create `payments-contracts` inside project `PAY`.
- Verify project permissions automatically apply to the new repository.
- Create a README describing the API contract.
- Verify project branch restrictions apply to the second repository.

### Exercise C — Code Review and Revisions

- Create branch `feature/PAY-102-validate-currency`.
- Add a method validating currency codes.
- Write unit tests for valid and invalid currencies.
- Open a PR to `main`.
- Reviewer creates a task requesting additional tests.
- Developer updates code and pushes a new commit.
- Reviewer confirms the build passes and approves.
- Merge according to policy.

### Exercise D — Testing Pipeline Failure

- Create an intentionally failing test on a test branch.
- Push code and open a PR.
- Verify Pipelines displays a failed build.
- Fix the test or code.
- Push a new commit and verify the pipeline turns green.
- Check that the merge check evaluates the build status of the latest commit.

Do not put intentionally failing tests into `main`.

## 18. Acceptance Matrix

| ID | Check | Expected Result | Evidence |
| --- | --- | --- | --- |
| **T01** | Workspace access | Members in correct workspace | Workspace/member view |
| **T02** | Workspace privacy | Visibility follows policy | Workspace settings |
| **T03** | Project creation | Project `PAY` created | Project details |
| **T04** | Project key | Key `PAY` unique and accurate | Project URL/details |
| **T05** | Group creation | Payments groups exist | User groups view |
| **T06** | Project permissions | Groups receive proper Admin/Write/Read | Project permissions |
| **T07** | Repository creation | `payments-service` inside project PAY | Repository overview |
| **T08** | Repository privacy | Repository is Private | Repository settings |
| **T09** | Git clone | Developer clones successfully | Terminal output |
| **T10** | Maven build | `mvn clean verify` succeeds | Maven output |
| **T11** | Git push | Feature branch appears on remote | Branch list |
| **T12** | Pull request | PR source/target are accurate | PR overview |
| **T13** | Code review | Reviewer can comment/approve | Activity timeline |
| **T14** | Branch restriction | Direct push to main is blocked | Push rejection |
| **T15** | Merge checks | Approval/build conditions displayed | PR checks |
| **T16** | Pipeline | Build/test pipeline passes | Pipelines run |
| **T17** | Failed build | Test failure produces red status | Failed run log |
| **T18** | Fixed build | Fix commit produces green status | Successful run |
| **T19** | Read-only user | Can read, cannot push | Clone/push test |
| **T20** | Repository 2 | Project permissions/rules applied | Repository settings |
| **T21** | Main branch | Receives changes via approved PRs | Commit history |
| **T22** | Documentation | README and project owner are clear | README |

## 19. Handover Checklist for the Java Team

**Workspace and project**
- [ ] Workspace belongs to the company organization.
- [ ] Workspace ID is confirmed.
- [ ] Workspace privacy matches policy.
- [ ] Project `PAY` has a clear key and description.
- [ ] Project owner and administrator are designated.

**Members and permissions**
- [ ] Workspace admins are limited.
- [ ] Developer, reviewer, and release groups have owners.
- [ ] Project permissions follow least privilege.
- [ ] Read-only users cannot push.
- [ ] Direct push to `main` is controlled.

**Repository and Git**
- [ ] Repository `payments-service` is Private.
- [ ] `main` is the default branch.
- [ ] README and `.gitignore` are complete.
- [ ] Maven build runs on developer machines.
- [ ] Feature branch/PR workflow is agreed upon.

**Review and CI**
- [ ] Reviewers are assigned.
- [ ] Branch restrictions match the workflow.
- [ ] Merge checks fit the service plan.
- [ ] Pipelines runs `mvn verify`.
- [ ] Build status appears in PRs.
- [ ] Secrets are stored in secured variables/secret manager.

**Handover**
- [ ] README documents build/test instructions.
- [ ] Project/repository owners are recorded.
- [ ] Team knows how to create branches and pull requests.
- [ ] Someone is responsible for maintaining permissions and CI.
- [ ] No build output files, IDE caches, or secrets remain in Git.

## 20. References

1. [Join or create a workspace — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-your-workspace/) — process for creating a workspace in Atlassian Administration and managing workspace settings.
2. [Grant access to a workspace — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/) — adding members, groups, and repository permissions.
3. [Create a project — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-project/) — creating projects, project keys, and private/public projects.
4. [Create a repository in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-in-bitbucket-cloud/) — creating a repository in a workspace/project and choosing privacy.
5. [Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/) — Admin/Create/Write/Read hierarchy and project permissions.
6. [Configure a project's branching model](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branching-model/) — branch types, prefixes, and project branching models.
7. [Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/) — branch permissions and merge checks at the project level.
8. [Java with Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/java-with-bitbucket-pipelines/) — running Maven/Gradle builds and tests in Pipelines.
9. [Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/) — Read permission can comment on and approve pull requests.
10. [Maven official Docker image tags](https://hub.docker.com/_/maven/tags) — checking Maven/JDK tags used in pipelines.

## 21. Key Takeaways

**An easily administered Bitbucket project starts with the right workspace, a clear project key, private repositories, and intentional group permissions.** For the Payments Java team, the `acme-engineering` workspace contains the `PAY` project, the `payments-service` repository, admin/developer/reviewer groups, and a feature branch → pull request → review → build → merge workflow. Maven makes builds/tests reproducible on developer machines; Bitbucket Pipelines brings the same `mvn verify` command into CI. Protect `main` with branch restrictions and configure merge checks appropriate to the Cloud plan. Before handover, verify permissions with real clone/push actions, check green/red pipeline behavior, and ensure no secrets exist in the repository. **Success is achieved when a new developer can be added to the right group, clone the repository, run tests, open a PR, and contribute code through the agreed review process.**
