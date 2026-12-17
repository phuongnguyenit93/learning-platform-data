# Two-Round Review with Comments, Tasks, and Commit Updates

## Practice Objectives

After completing this lab, learners will be able to:

1. Create a feature branch, commit changes, and open a pull request (PR) on Bitbucket.
2. Prepare a PR so reviewers understand the goal, scope, testing approach, and risks.
3. Conduct the first review round using inline comments, general comments, and tasks.
4. Categorize feedback by impact, reply to each comment, and update code with new commits.
5. Track how new commits are added to an existing PR and how the diff changes between review rounds.
6. Conduct the second review round to verify that every requirement has been addressed.
7. Resolve tasks/comments according to responsibility, verify approvals, build status, and merge checks.
8. Complete the PR and preserve auditable review evidence.

This practice lab belongs to the **Practice** chapter of the **COLLABORATION_BITBUCKET** module. The exercise simulates collaborative development on Bitbucket through Git branches, pull requests, code reviews, tasks, commit updates, and merge checks.

## 1. Context and Requirements

A development team is building an account registration service. Developer A opens a PR to add account creation functionality. Developers B and C are assigned as reviewers. The team requires every PR to undergo two rounds of review:

- **Round 1:** Reviewers read the diff, leave inline comments, create tasks for issues that must be resolved, and align on the scope of fixes.
- **Round 2:** The author pushes fix commits to the same source branch; reviewers inspect the updated diff, verify tasks, and update review status before merging.

The goal is to practice contextual communication and leave a clear change history. A review does not end merely because the author replied to a comment; each requirement must have evidence in code, tests, or a team-approved technical decision.

### Overall Practice Flow

```mermaid
flowchart TD
    A[Author creates branch, commits, and opens PR] --> B[Reviewers read Round 1 diff]
    B --> C[Inline comments and tasks]
    C --> D[Author replies, fixes code, and adds tests]
    D --> E[Push commits to source branch]
    E --> F[Reviewers read updated diff in Round 2]
    F --> G{Acceptance criteria met?}
    G -- Not yet --> C
    G -- Met --> H[Resolve tasks and approve]
    H --> I[Pipeline and merge checks]
    I --> J{All conditions met?}
    J -- Not yet --> D
    J -- Met --> K[Maintainer merges PR]
```

On every return to a fix cycle, reviewers must inspect the current code and new commits. Creating a task or replying does not automatically prove a requirement has been satisfied.

### 1.1. Roles

| Role | Responsibilities |
| --- | --- |
| Author — Developer A | Create branch/PR, describe changes, respond to feedback, push fix commits, and update PR |
| Reviewer 1 — Developer B | Review logic, security, maintainability; create inline comments/tasks |
| Reviewer 2 — Developer C | Review tests, API behavior, and perform independent verification in Round 2 |
| Maintainer | Check merge checks, approvals, pipeline, and merge according to policy |

In a classroom setting, one person may rotate through multiple roles, but who is acting in each step must be clearly recorded. If there are only two learners, one acts as the author and the other as the reviewer; the instructor can act as the maintainer.

### 1.2. Environment Assumptions

- A sandbox Bitbucket repository has already been created.
- Learners have permission to create branches and pull requests.
- Reviewers have permission to read source code and comment on PRs.
- The author has permission to push to the source branch.
- The repository can run a pipeline or has an equivalent build check.
- PR tasks/merge checks can be enabled depending on the Bitbucket version and instance configuration.

Menu names and task/merge check capabilities may differ between Bitbucket Cloud and Data Center, as well as across versions. Use the equivalent feature enabled by the administrator on the sandbox. Do not modify branch permissions or merge policies of a production repository to complete this exercise.

### 1.3. Branch and Commit Conventions

| Item | Convention Used in Lab |
| --- | --- |
| Base branch | **main** |
| Feature branch | **feature/account-registration-review** |
| PR title | **Add account registration service** |
| Initial commit | **feat: add account registration flow** |
| Round 1 fix commit | **fix: address account review feedback** |
| Additional tests commit | **test: cover account registration validation** |

The branch name and commit messages are conventions for this lab. Real teams may use Jira issue keys, ticket IDs, or other naming conventions.

## 2. Preparing the Repository and Changes for Review

### 2.1. Checking the Local Repository

The author opens a terminal in their clone of the sandbox repository:

```bash
git status --short --branch
git remote -v
git fetch origin
git switch main
git pull --ff-only origin main
```

Expected results:

- Working tree is clean before starting.
- Remote origin points to the correct sandbox repository.
- Local main is up to date with origin/main.
- No uncommitted changes remain from previous exercises.

If the working tree is not clean, inspect each file and commit/stash per the instructor's instructions. Do not run `git reset --hard` or `git clean -fd` to discard changes without identifying their owner.

### 2.2. Creating the Feature Branch

```bash
git switch -c feature/account-registration-review
```

Verify the branch:

```bash
git branch --show-current
```

All lab changes are committed on the feature branch. Do not commit directly to main.

### 2.3. Initial PR Code

The instructor provides or the author creates a change equivalent to the following snippet in **src/account-service.js**:

```javascript
export async function registerAccount(input, dependencies) {
  const email = input.email.trim().toLowerCase();
  console.log("Registering account", email, input.password);

  const account = await dependencies.accountRepository.create({
    email,
    password: input.password
  });

  return account;
}
```

This code is intentionally flawed so reviewers can discover several issues. Do not use this snippet in production. The issues planted to create review context are:

- Does not validate `input`, `email`, or `password` before calling `trim()`.
- Writes the password to application logs.
- Passes the raw password straight down to the repository.
- Returns the entire object from the persistence layer, potentially exposing internal fields.
- Lacks unit tests for valid and invalid inputs.

In a real project, password hashing, validation schemas, API responses, and logging must follow the team's approved architecture and libraries. This lab only requires identifying and discussing the risks, without mandating a specific algorithm or framework.

### 2.4. Creating the First Commit

After adding the code:

```bash
git status --short
git diff --check
git diff
git add src/account-service.js
git commit -m "feat: add account registration flow"
git push -u origin feature/account-registration-review
```

Before pushing, the author must inspect the diff and ensure no secrets, `.env`, private keys, local config files, or user data are included in the commit.

### 2.5. Creating the Pull Request

On Bitbucket:

1. Open the sandbox repository.
2. Select **Create pull request**.
3. Source branch: **feature/account-registration-review**.
4. Destination branch: **main**.
5. Set title to **Add account registration service**.
6. Add reviewers Developer B and Developer C.
7. Fill in the PR description using the template in the next section.
8. Create the PR and verify source/destination branches display accurately.

Do not create a PR from `main` to `main`, and do not accidentally pick a branch from another lab exercise.

## 3. Preparing the PR for Effective Review

### 3.1. PR Description Template

The author enters content similar to:

```markdown
## Goal
Add account registration flow using email and password.

## Changes
- Normalize email.
- Call account repository to create the account.
- Return the account creation result to the caller.

## Testing
- [ ] Unit tests
- [ ] Validation tests
- [ ] Verify passwords are not logged
- [ ] Verify response does not expose internal fields

## Risks for Reviewer Attention
- Input validation.
- Handling of passwords and sensitive data.
- Shape of the object returned from the persistence layer.

## Links
- Issue: <ISSUE_KEY>
```

This is an initial description. Because the initial code is intentionally incomplete, the author must not check off tests as run if results do not exist yet.

### 3.2. Pre-Review Checklist

- PR has the correct source and destination branches.
- Title describes the specific change.
- Description states the goal, scope, tests, and risks.
- Diff contains no build files, logs, secrets, or out-of-scope changes.
- Appropriate reviewers are assigned.
- Pipeline/build status is triggered if the repository is configured automatically.
- PR is not yet merged.

### 3.3. Distinguishing Discussion Areas in a PR

| Discussion Area | When to Use | Example |
| --- | --- | --- |
| General PR comment | Discuss overall goal, architecture, or PR-wide scope | "The response contract needs to align with the API layer." |
| Inline comment | Feedback tied to a specific line of code | "Do not log the password on this line." |
| Task | Actionable requirement that must be completed and tracked | "Remove password from logs and add a test ensuring credentials are not logged." |
| Review approval/request changes | Reviewer conclusion under team workflow | Approve or request fixes before merge |

Do not turn every question into a task. A task should represent an item of work that must be executed or a decision that must be finalized. A comment may simply clarify intent and does not necessarily block merging.

## 4. First Review Round — Reviewers Read Diff and Leave Feedback

### 4.1. Reviewer Opens the PR and Reviews Overall

Developer B:

1. Opens PR **Add account registration service**.
2. Checks source branch, destination branch, and commit list.
3. Reads the description to understand the goal.
4. Opens the **Diff** or **Files changed** tab.
5. Reads code following the flow: input → validation → persistence → response.
6. Checks build/pipeline status and test evidence.
7. Notes issues before commenting to avoid fragmented comments.

Reviewers should evaluate:

- Correctness: how does the code handle inputs and errors?
- Security: are credentials/PII logged or returned externally?
- Reliability: how are repository or dependency errors handled?
- Maintainability: does the code follow project conventions?
- Testability: is critical behavior covered by tests?
- Compatibility: does the response/API contract change unexpectedly?

### 4.2. Inline Comment #1 — Do Not Log Passwords

At the line:

```javascript
console.log("Registering account", email, input.password);
```

Reviewer B adds an inline comment:

```text
Blocking / Security:
Do not log passwords or credentials to application logs. Logs may be
forwarded to centralized systems and accessed by many people. Log only
non-sensitive events, such as account registration started or a request ID.
Add a test confirming the password does not appear in log output.
```

If the UI supports creating a task from a comment, the reviewer creates a task:

```text
Task: Remove password from registration logs
Priority: High
Acceptance criteria:
- Passwords and credentials are not logged.
- Logs still retain correlation details via request ID.
- Unit test proves the logger does not receive the password.
```

This task must be tracked until a fix commit and test evidence exist.

If the instance UI does not have separate Priority/assignee fields, include severity, owner, and acceptance criteria directly in the task body. Do not assume all Bitbucket versions share the exact same task metadata fields.

### 4.3. Inline Comment #2 — Passwords Must Not Be Stored in Plaintext

At the line:

```javascript
password: input.password
```

Reviewer B adds an inline comment:

```text
Blocking / Security:
Do not pass raw passwords to the persistence layer. Use the organization-approved
password hashing service and store only the password hash. Do not write a custom
hashing algorithm in this PR.
```

Create a task:

```text
Task: Hash password before persistence
Priority: High
Acceptance criteria:
- Password hasher is injected from dependencies per project pattern.
- Repository receives only the password hash.
- No raw password exists in the persisted object.
- Tests verify the hasher is called and raw passwords are not persisted.
```

The task can be assigned to the PR author. If the organization uses task assignees, assign the responsible person; do not assign a task to the reviewer just to make it disappear from a queue.

### 4.4. Inline Comment #3 — Validate Input

At the line:

```javascript
const email = input.email.trim().toLowerCase();
```

Reviewer C adds a comment:

```text
Medium:
If input or email is missing/null, calling trim() will throw an exception without
context. Validate input before normalizing and return a validation error
consistent with the API contract.
```

Create a task:

```text
Task: Validate registration input
Priority: Medium
Acceptance criteria:
- Reject null/undefined input.
- Reject empty or malformed emails using the project validator.
- Reject passwords that fail the policy.
- Unit tests cover invalid cases.
```

### 4.5. General Comment — Response Contract

Reviewer C adds a general PR comment:

```text
The function currently returns the object directly from accountRepository. Confirm
the API response contract and return only fields permitted for public exposure
(e.g., id, email). Do not leak hashes, internal flags, or persistence metadata.
```

If this is a mandatory API contract requirement, create a separate task. If the contract is defined elsewhere, link the relevant issue/spec so the author can cross-reference it.

### 4.6. Reviewers Conclude Round 1

Reviewers B and C:

- Mark comments as read/submitted according to UI capabilities.
- Create tasks for requirements needing tracking.
- Select **Request changes** or the equivalent status per team workflow.
- Do not approve the PR while blocking issues remain.
- Clearly distinguish which issues are blocking and which are suggestions.

Expected status after Round 1:

| Item | Status |
| --- | --- |
| Password logging | Open task — High |
| Plaintext password persistence | Open task — High |
| Input validation | Open task — Medium |
| Response contract | Needs author confirmation/adjustment |
| Review outcome | Changes requested |
| PR merge | Not permitted yet |

## 5. Author Addresses Feedback After Round 1

### 5.1. Reading and Categorizing All Feedback

Developer A opens the PR and reads:

1. General comments.
2. Inline comments in the diff.
3. Unfinished tasks.
4. Review status from each reviewer.
5. Build/pipeline status.

The author builds a tracking table:

| ID | Feedback | Type | Severity | Planned Action |
| --- | --- | --- | --- | --- |
| R1 | Do not log password | Inline + task | High | Remove credential from logs, use request ID |
| R2 | Hash password before persistence | Inline + task | High | Inject password hasher, persist only hash |
| R3 | Validate email/password | Inline + task | Medium | Add validation and tests |
| R4 | Do not return persistence object directly | General comment | Medium | Map to public response DTO |

If the author disagrees with a comment, they must reply with technical reasoning, tests, or spec links. Never close a task simply by replying "done".

### 5.2. Replying to Reviewers in the PR

Example replies:

```text
R1: Agreed. I removed the password from logs and kept only the request ID.
R2: Agreed. I am using an injected passwordHasher following the service pattern.
R3: Agreed. I added validation and tests for invalid email/password inputs.
R4: Agreed. I now return an AccountResponse containing only id and email.
```

If a request cannot be handled within the PR's scope, the author clearly states:

- Why it is not addressed here.
- Which separate issue or PR will resolve it.
- Which reviewer/maintainer agreed to splitting the scope.

### 5.3. Updating the Code

Example updated code (validator names, error types, and password hasher should match the project's libraries/patterns):

```javascript
export async function registerAccount(input, dependencies) {
  if (!input || typeof input.email !== "string" ||
      typeof input.password !== "string") {
    throw new ValidationError("Email and password are required");
  }

  const email = input.email.trim().toLowerCase();
  if (!dependencies.emailValidator.isValid(email)) {
    throw new ValidationError("Email is invalid");
  }

  if (!dependencies.passwordPolicy.isValid(input.password)) {
    throw new ValidationError("Password does not meet policy");
  }

  const passwordHash = await dependencies.passwordHasher.hash(input.password);
  const stored = await dependencies.accountRepository.create({
    email,
    passwordHash
  });

  dependencies.logger.info("Account registration completed", {
    requestId: input.requestId
  });

  return {
    id: stored.id,
    email: stored.email
  };
}
```

Checkpoints:

- Validator is used per project contract; do not write an overly simplistic custom email regex if a standard library exists.
- Password policy is reused from the identity/authentication module.
- `passwordHasher` is an injected dependency; do not invent cryptographic primitives.
- Repository receives only `passwordHash`.
- Logger receives neither `input.password` nor `passwordHash`.
- Response contains only public fields.
- Error handling follows existing API conventions.

### 5.4. Adding Unit Tests

Minimum test cases:

| Test Case | Expected Result |
| --- | --- |
| Input is null | Validation error |
| Missing email | Validation error |
| Whitespace-only email | Validation error |
| Malformed email | Validation error |
| Password fails policy | Validation error |
| Valid input | Account created |
| Valid password | Hasher called |
| Persistence | Receives only password hash |
| Logging | Does not log raw password or hash |
| Response | Contains only public id and email |
| Repository throws error | Error handled per service convention |

Pseudocode test assertion example:

```javascript
expect(accountRepository.create).toHaveBeenCalledWith(
  expect.objectContaining({
    email: "dev@example.com",
    passwordHash: "hashed-value"
  })
);

expect(logger.info).not.toHaveBeenCalledWith(
  expect.anything(),
  expect.objectContaining({ password: rawPassword })
);

expect(result).toEqual({
  id: "account-123",
  email: "dev@example.com"
});
```

This illustrates the assertion idea. Learners must write tests in the actual framework and verify that the logger spy covers all log levels used in the code.

### 5.5. Running Local Checks

Example:

```bash
npm test -- --runInBand
npm run lint
git diff --check
git status --short
```

Adjust commands to match the repository's package manager and scripts. Never report PASS in the PR description if commands have not succeeded. If tests need auxiliary services, document the environment and how to run them.

### 5.6. Creating the Round 1 Fix Commit

```bash
git add src/account-service.js
git commit -m "fix: address account review feedback"
```

### 5.7. Creating the Tests Commit

```bash
git add test/account-service.test.js
git commit -m "test: cover account registration validation"
```

The test file path is an example; use the actual test structure of the sandbox repository.

### 5.8. Pushing Updates to the Source Branch

```bash
git push origin feature/account-registration-review
```

Push to the exact source branch of the PR. Bitbucket updates the commit list and diff of the existing PR. The author does not need to open a second PR for the same change.

After pushing:

1. Reopen the PR.
2. Confirm the two new commits appear.
3. View the updated diff and inspect changed files.
4. Update the Testing section in the description.
5. Reply to each comment/task with commit or test evidence.
6. Leave tasks open if reviewers have not yet verified them under team workflow.

## 6. Second Review Round — Reviewers Verify New Commits

### 6.1. Reviewers Do Not Rely Only on Author Replies

Developers B and C reopen the PR and:

1. Inspect the new commits on the source branch.
2. View the diff between the destination branch and the current source branch.
3. Use the commit list to identify which changes were added after Round 1.
4. Open each earlier inline comment/task.
5. Compare acceptance criteria against code and tests.
6. Run or check pipeline results.
7. Check whether the new commits accidentally introduced regressions or out-of-scope changes.

Reviewers must remember: the PR diff represents the current state of the source branch relative to the destination branch. A comment may appear at an old position, be marked outdated, or move in the new diff depending on version and how much the file changed. Always read the new code instead of relying solely on old comment anchors.

### 6.2. Verifying Task R1 — Password Logging

Reviewers verify:

- No log argument contains `input.password`.
- No log argument contains `passwordHash`.
- Correlation is still possible via request ID or a safe identifier.
- A test verifying log output was added and passes.

If satisfied, the reviewer resolves the task/comment per instance permissions and workflow. If not satisfied, add a new comment attached to the current code line and keep the task open.

### 6.3. Verifying Task R2 — Password Hashing

Reviewers verify:

- The password hasher is injected from dependencies.
- The raw password exists only within the necessary processing scope and is neither persisted nor logged.
- The repository receives a hash field, not a raw password.
- Tests confirm the password hasher is called.
- No custom hashing algorithm or weak configuration was introduced in the PR.

If the application already has an authentication module, verify the PR reuses it rather than adding a second hashing mechanism.

### 6.4. Verifying Task R3 — Validation

Reviewers verify:

- Null/undefined input is handled.
- Email is trimmed/normalized per convention.
- Empty/malformed emails are rejected.
- Password policy is enforced.
- Tests cover boundary cases.
- Returned errors do not leak sensitive data.

If validation depends on a standard library or shared service, confirm the code uses the right shared component.

### 6.5. Verifying Comment R4 — Response Contract

Reviewers confirm the response returns only public fields allowed by the API contract. Do not return the persistence object directly if it could contain:

- Password hashes.
- Internal statuses/flags.
- Database metadata.
- Audit fields not intended for clients.
- Secrets or unnecessary personal data.

If the API contract requires adding fields, update the spec/tests or reference an issue approved by maintainers.

### 6.6. Round 2 Comments and Resolving Tasks

Example reviewer responses:

```text
R1 — Verified: password and passwordHash do not appear in logs.
Account registration logger test passed.

R2 — Verified: service uses injected passwordHasher and repository receives
passwordHash. No raw password persistence observed.

R3 — Verified: validation cases have unit tests and the test suite passed.

R4 — Verified: response mapping returns only id and email per contract.
```

Once all acceptance criteria are met:

- Reviewers resolve tasks/comments if they hold the permission and responsibility.
- Reviewers update the review outcome per team workflow.
- If another reviewer owns a task, coordinate so that owner verifies/resolves it.
- Never resolve a task merely because the author replied.

### 6.7. Concluding Round 2

Reviewers approve only when:

- Blocking tasks are verified and resolved.
- Actionable comments are resolved or have documented technical decisions.
- Pipeline/build checks pass.
- No new regressions exist in the diff.
- The reviewer has sufficient authority and context to grant approval.

Expected status:

| Item | Round 2 Result |
| --- | --- |
| R1 — No credential logging | Verified, resolved |
| R2 — Password hashing | Verified, resolved |
| R3 — Input validation | Verified, resolved |
| R4 — Public response contract | Verified |
| Unit tests | Passed |
| Pipeline/build | Passed |
| Review outcome | Approved per policy |

## 7. Checking Merge Readiness and Completing the PR

### 7.1. Pre-Merge Checklist

Maintainer verifies:

- PR still points from the feature branch to the correct base branch.
- Source branch contains the reviewed commits.
- Required reviewers have approved per policy.
- No mandatory unresolved tasks remain.
- Required build/Pipeline status succeeded.
- Other merge checks (if any) pass.
- No conflicts exist with the destination branch.
- PR description and issue link are complete.
- No out-of-scope changes or committed secrets exist.

### 7.2. Merge Checks

Depending on the Bitbucket version/configuration, administrators may require:

- Minimum number of approvals.
- Zero unresolved tasks.
- Successful build.
- Zero merge conflicts.
- Custom merge checks from plugins or organization policies.

Do not assume every instance shares identical check names or UI. The maintainer must read the merge check status on the PR and verify the policies active for the repository/branch.

### 7.3. Merging the PR

When all conditions are satisfied:

1. Maintainer confirms the source branch is the reviewed branch.
2. Selects the merge strategy per team policy (merge commit, squash, or fast-forward if supported).
3. Merges the PR.
4. Verifies the PR transitions to merged state.
5. Verifies the commit/merge result appears on the destination branch.
6. Deletes the feature branch if policy permits and no pipelines/releases still depend on it.

Do not delete the branch before verifying the merge is complete. If the PR is ineligible, document which checks are missing and assign an owner to resolve them.

### 7.4. Post-Merge Sync

Author or maintainer:

```bash
git switch main
git pull --ff-only origin main
git branch --show-current
```

If the repository uses squash merge, the commit hash on main may differ from the commits on the feature branch. That does not mean PR history was lost; check the merge result on Bitbucket.

## 8. Tracking Review History and Evidence

### 8.1. Evidence to Preserve

| Evidence | What It Proves |
| --- | --- |
| PR URL/ID | Identifies the exact pull request |
| Source/destination branch | PR reviewed the right scope |
| Round 1 comments | Reviewers identified issues and exact locations |
| Tasks created in Round 1 | Trackable action items existed |
| Author replies | Author addressed each request |
| Commit list | Fix commits followed Round 1 |
| Round 2 review | Reviewers verified the updates |
| Task resolution | Acceptance criteria were met |
| Approvals | Reviewers recorded their decision |
| Pipeline/build status | Change quality was automatically checked |
| Merge result | Changes were integrated according to policy |

Do not capture only a screenshot of an "Approved" badge. Ensure the trail **comment → task → commit → re-review → resolution** can be traced.

### 8.2. Review Log Template

```text
PR_ID:
PR_URL:
AUTHOR:
REVIEWERS:
SOURCE_BRANCH:
DESTINATION_BRANCH:

ROUND_1_STARTED_AT:
ROUND_1_REVIEWERS:
ROUND_1_COMMENTS:
ROUND_1_TASKS:
ROUND_1_OUTCOME:

AUTHOR_RESPONSE_AT:
FIX_COMMITS:
TEST_COMMANDS:
TEST_RESULTS:

ROUND_2_STARTED_AT:
ROUND_2_REVIEWERS:
TASKS_VERIFIED:
TASKS_RESOLVED:
ROUND_2_OUTCOME:

MERGE_CHECKS:
PIPELINE_STATUS:
MERGED_BY:
MERGED_AT:
MERGE_COMMIT:
FOLLOW_UP_ISSUES:
```

Record timestamps in the organization's standard timezone. If saving the log to a ticket/wiki, never include private keys, tokens, or sensitive content.

## 9. Communication Rules in Code Review

### 9.1. Actionable Comments

Good comments:

- Point to a specific location and behavior.
- Explain the impact or risk.
- Offer a remediation direction or acceptance criteria.
- Distinguish mandatory requirements from suggestions.
- Use respectful language focused on the code.

Poor comments:

- "This code is wrong."
- "Fix this."
- "I don't like this style."
- "Do it like the other project" without referencing a pattern or example.

### 9.2. Severity Classification

| Severity | Meaning | Example |
| --- | --- | --- |
| Blocking / High | Security risk, data loss, severe functional bug; must be fixed before merge | Logging passwords, storing plaintext passwords |
| Medium | Likely to cause bugs or hard-to-maintain APIs; needs fixing or approved decision | Missing validation, unclear response contract |
| Low / Suggestion | Improves readability or consistency, does not block merge unless policy requires | Clearer variable naming |
| Question | Needs intent explanation or behavior confirmation | "Is this field nullable per the API spec?" |

Priority names and review states may vary in Bitbucket. Use severity labels matching team conventions and state them clearly in the comment text.

### 9.3. Author Responding to Feedback

The author should:

- Reply to each comment individually rather than bundling unrelated issues into a single generic statement.
- Cite the commit hash or modified file/line when appropriate.
- Provide test evidence.
- Explain technical reasoning and specs if disagreeing.
- Not mark a task complete on their own if workflow requires reviewer verification.
- Request re-review after pushing new commits.

### 9.4. Reviewer Responding in Round 2

The reviewer should:

- Read the current diff rather than just commit messages.
- Inspect changes in the context of surrounding code.
- Verify tests actually ran.
- Reopen or create a new comment if the previous issue persists.
- Resolve tasks when acceptance criteria are met.
- Withdraw approval or request re-review if new commits alter code after approval, depending on team policy.

## 10. Handling Issues During Two-Round Reviews

### 10.1. Author Pushes New Commits but PR Does Not Update

Check:

1. Was the commit created on the correct source branch?
2. Did the push succeed to the right remote?
3. Is the PR tracking the right source branch?
4. Does the commit appear in the remote branch log?
5. Is the PR restricted by permissions or fork relationships?

Diagnostic commands:

```bash
git status --short --branch
git log --oneline --decorate -5
git push -u origin feature/account-registration-review
git ls-remote --heads origin feature/account-registration-review
```

### 10.2. Reviewer Does Not See the Create Task Button

Possible reasons:

- The Bitbucket version does not support tasks in the illustrated manner.
- The task feature is disabled or the UI differs.
- The reviewer lacks required comment/review permissions.
- The comment was created in a location that does not support tasks.

Use regular comments and record action items in the PR description or linked issue if the instance lacks a task feature. Do not create a fake issue just to mimic a task if the team does not use that workflow.

### 10.3. Task Resolved Before Reviewer Verification

Do not rely on a standalone task status. Open the code diff and verify acceptance criteria. If a task was resolved by mistake, the reviewer can reopen it or create a new comment per instance permissions and workflow.

### 10.4. New Commit Alters Previously Approved Code

Approvals may remain valid or be reset depending on merge checks and configuration. The maintainer must verify the current approval status and any "approval reset on source branch update" policy if supported by the instance. If logic changed after approval, request a re-review to ensure reviewers saw the final code.

### 10.5. Pipeline Turns Red After Author Updates

- Open the latest pipeline run.
- Identify whether the error is in code, tests, dependencies, or the runner environment.
- Do not rely on a green pipeline from an earlier commit if the source branch has new commits.
- Fix the issue, push a new commit, and wait for the corresponding pipeline to complete.
- Note the result in the PR and ask reviewers to re-verify when needed.

### 10.6. Merge Conflicts Occur

The author updates the feature branch according to team workflow:

```bash
git fetch origin
git switch feature/account-registration-review
git merge origin/main
```

Resolve conflicts, run tests, commit the merge resolution, and push. If the team uses rebase, follow policy and coordinate with reviewers before force-pushing. Never force-push a shared branch without permission.

## 11. Extended Exercises

### 11.1. Adding a Third Reviewer

Assign a third reviewer to check:

- API compatibility.
- Error response consistency.
- Observability and request correlation.
- Whether PII or internal identifiers are accidentally logged.

The third reviewer must read the current PR and record independent feedback rather than simply copying comments from the first two reviewers.

### 11.2. Simulating Outdated Comments

1. A reviewer comments on a line in Round 1.
2. The author edits or moves that code block in a new commit.
3. The reviewer reopens the old comment.
4. Observe how the UI marks the comment as outdated, relocated, or attached to an older diff.
5. The reviewer verifies the new code and responds with a current comment if needed.

### 11.3. Adding Merge Checks

If an administrator grants permission on the sandbox:

- Require at least one approval.
- Require a successful build/pipeline.
- Require all tasks to be resolved if supported by version/policy.
- Create a test PR failing one check to observe the blocked state.
- Satisfy the missing check and observe the PR becoming mergeable.

Only configure this on an authorized lab repository. If learners lack administrator privileges, document the proposed configuration and ask the instructor to demonstrate.

## 12. Deliverables

Each group submits:

1. A PR that underwent two review rounds on the sandbox repository.
2. PR link and author/reviewer names.
3. At least three contextual inline comments.
4. At least three tasks (if supported by the instance) with acceptance criteria.
5. Author replies for each comment/task.
6. Commit list showing changes after Round 1.
7. Test output or pipeline run corresponding to the latest commit.
8. Evidence that reviewers verified and resolved tasks.
9. Review log following the template in section 8.
10. Merged PR per merge policy, or documentation of missing checks and why it was not merged.

If the instance does not support PR tasks, submit an equivalent comment/action-item log and explicitly note the version/configuration limitation.

## 13. Evaluation Rubric

| Criterion | Points | Success Description |
| --- | ---: | --- |
| PR setup | 10 | Correct branches, title, description, reviewers |
| Round 1 review quality | 20 | Specific inline comments, accurate positions, severity classification |
| Tasks/action items | 15 | Tasks have clear owners, priorities, and acceptance criteria |
| Author response | 10 | Replies to every point, explains decisions, misses no feedback |
| Commit updates | 15 | Clear commit scope, pushed to right source branch, PR diff updated |
| Round 2 review | 15 | Reviewers verify code/tests and resolve tasks per responsibility |
| Merge readiness | 10 | Approvals, pipeline, merge checks, and branch status satisfied |
| Audit evidence | 5 | Review log enables tracing comment → task → commit → resolution |
| **Total** | **100** | |

### Failing Conditions

The lab is not passed if:

- The PR is merged while blocking tasks remain unresolved.
- A reviewer approves without reading the updated diff after Round 1.
- The author only replies "fixed" without commit/test evidence.
- Fix commits are pushed to a branch different from the PR's source branch.
- A green pipeline from an older commit is used as evidence for a newer commit.
- Private keys, tokens, or secrets are committed to the repository.
- A reviewer resolves a task without verifying acceptance criteria.

## 14. Self-Check Questions

**1. Why use a feature branch in this lab?**  
To isolate changes, serve as the PR source branch, and keep the destination branch stable during review.

**2. What does a pull request connect?**  
It proposes integrating changes from a source branch into a destination branch and provides a space for review, discussion, checks, and merge decisions.

**3. How does an inline comment differ from a general comment?**  
An inline comment attaches to a specific line/diff; a general comment discusses the whole PR or topics not tied to a single line.

**4. When should a task be created from a comment?**  
When a comment requires a trackable action item with completion criteria.

**5. Must a clarifying question always be a task?**  
No. Questions can be answered directly if they do not require a trackable change.

**6. What should Round 1 review produce?**  
A list of feedback with clear locations, severities, tasks/acceptance criteria, and a review outcome.

**7. Why should reviewers indicate blocking severity?**  
So the author knows which issues must be fixed before merge and which are suggestions.

**8. Can the author simply reply "fixed" to close a task?**  
No. Code/commit/test evidence and reviewer verification are required per workflow.

**9. When new commits are pushed to the source branch, must a new PR be created?**  
No. The existing PR automatically updates its commit list and diff for the source branch.

**10. Why check the current branch before pushing?**  
To ensure fix commits go into the right PR and do not accidentally update another branch.

**11. How does `git diff --check` help before committing?**  
It detects whitespace errors and basic diff formatting issues.

**12. Why should passwords never be written to logs?**  
Logs may be stored long-term, forwarded, or accessible to many users; credentials in logs increase the risk of account compromise.

**13. Why should passwords never be stored in plaintext?**  
If the database is breached, raw passwords can be used directly; systems must use an approved password hashing service.

**14. Why inject the password hasher?**  
To reuse the system's security implementation/policy, simplify testing, and avoid writing custom cryptographic primitives.

**15. Why validate input before calling `trim()`?**  
Because `input` or `email` could be null or not a string, causing a runtime exception without useful context.

**16. Why not return the repository object directly?**  
Persistence objects may contain hashes, flags, metadata, or internal data not meant to be exposed to clients.

**17. Which test proves credentials are not logged?**  
A test verifying the logger never receives the raw password or password hash in its arguments/log output.

**18. What must Round 2 review verify?**  
New commits, current diff, each task's acceptance criteria, tests, pipeline, and regressions.

**19. Why not rely solely on the author's replies?**  
Replies are explanations; reviewers must inspect actual code changes and testing evidence.

**20. When should a reviewer resolve a task?**  
After verifying that acceptance criteria are satisfied with sufficient evidence.

**21. Who should resolve a task?**  
The person assigned verification responsibility under the team's workflow; do not assume authors and reviewers share identical permissions.

**22. Does a resolved task guarantee the PR is ready to merge?**  
No. Approvals, build status, conflicts, and other merge checks must still be verified.

**23. Why is a green pipeline on an old commit insufficient?**  
Because the source branch has changed; the pipeline result tied to the latest commit must be checked.

**24. Does an approval always stay valid after new commits?**  
Not necessarily. It depends on merge check settings and the instance's approval reset policy.

**25. Can a comment become outdated after new commits?**  
Yes. When the diff changes, comments may be marked outdated or shifted depending on version; reviewers must inspect the current code.

**26. What if PR tasks are unavailable?**  
Use a comment/action-item log or linked issue per team workflow and explicitly note the instance limitation.

**27. What do merge checks commonly inspect?**  
Approvals, unresolved tasks, successful builds, merge conflicts, or custom checks per policy.

**28. Should production branch permissions be modified to complete the lab?**  
No. Use only an authorized sandbox repository.

**29. What if the author disagrees with a comment?**  
Reply with technical reasons, tests/specs, or related issues; escalate to a maintainer for a decision if needed.

**30. Why not arbitrarily force-push a shared branch?**  
Force-pushing can rewrite history that reviewers or teammates rely on; only do so per policy and with coordination.

**31. What can `git ls-remote` serve as evidence for?**  
Verifying the remote contains the expected refs/branches and that Git can read from the remote.

**32. Why keep a review log?**  
To trace who reviewed, what requests were made, which commits fixed them, and when tasks were verified.

**33. What should a PR description state?**  
Goal, changes, test evidence, risks, and related issues.

**34. When may a maintainer merge?**  
When the final source branch has been reviewed, required approvals/builds/merge checks pass, and no blockers remain.

**35. What must be verified after merging?**  
The PR transitions to merged, the merge result appears on the destination branch, and branch cleanup follows policy.

## References

1. [Reviewing a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/reviewing-a-pull-request/) — Viewing diffs, commenting, reviewing, and approvals.
2. [Create a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-pull-request/) — Source/destination branches, reviewers, and PR descriptions.
3. [Add comments to a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/add-comments-to-a-pull-request/) — Inline/general comments and discussions.
4. [Resolve a task in a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/resolve-a-task-in-a-pull-request/) — Tracking and resolving tasks on PRs.
5. [Merge a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/) — Merge conditions and merge operations.
6. [Check merge conditions — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/check-merge-conditions/) — Approvals, build status, and merge conditions.
7. [Using pull requests — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/using-pull-requests-776639954.html) — PR workflow on Data Center.
8. [Review code in a pull request — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/review-code-in-a-pull-request-776640107.html) — Reviews, comments, and approvals on Data Center.
9. [Tasks in pull requests — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/tasks-in-pull-requests-776640108.html) — Task workflow and unresolved task handling.
10. [Git branching and merging — Atlassian Git tutorials](https://www.atlassian.com/git/tutorials/using-branches) — Branches, commits, and integrating changes.

## Summary

**A complete code review cycle connects feedback to code changes and verification evidence.** In Round 1, reviewers read the PR diff, create inline comments and tasks with acceptance criteria, classify blockers, and request changes. The author replies to each item, updates code/tests with new commits, and pushes to the right source branch so the existing PR updates. In Round 2, reviewers inspect the new diff, verify commit/test evidence, validate each task, and resolve it according to responsibility. The maintainer merges only when required approvals, pipeline/build status, tasks, and repository merge checks all pass. PR history should enable tracing **comment → task → commit → re-review → resolution → merge**; merely replying "fixed" or seeing a green pipeline on an old commit never replaces verification.
