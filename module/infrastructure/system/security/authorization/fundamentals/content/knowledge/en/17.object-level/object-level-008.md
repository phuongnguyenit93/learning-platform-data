# Nested Resource Authorization: Authorizing Hierarchical Resources

A project management app has the endpoint:

```http
PATCH /tenants/A/projects/P-10/tasks/T-17/comments/C-99
```

Lan is a member of project P-10 in tenant A, holds the contributor role, and may edit **comments she authored**. However, C-99 actually belongs to task T-99 in P-20, and was written by Minh. If the backend extracts `commentId=C-99` and only checks "Lan has the contributor role," Lan can modify out-of-scope data even though the URL looks like it is under P-10/T-17.

This is a classic **Broken Object Level Authorization (BOLA)** case, commonly encountered as **IDOR**: the caller tampers with an ID or relationship in the request to act on a specific object they are not permitted to access. Long paths, random IDs, and being logged in do not prevent this flaw.

**Nested resource authorization** evaluates permissions on a **child resource** in relation to its **parent resources**, verifying chain integrity, scoped subject permissions, and permission for the **actual action** on the target object. This lesson sits on the foundation of `SECURITY_AUTHORIZATION_FUNDAMENTALS`: authorization must consider **subject–action–resource–context**, combine RBAC, ABAC, object-level grants, and tenant boundaries, and be enforced **on the server**.

## 1. What Are Nested Resources?

A typical data model has a hierarchical structure:

```mermaid
flowchart TD
    T["Tenant A"] --> P["Project P-10"]
    P --> K["Task T-17"]
    K --> C["Comment C-42"]
    K --> F["Attachment F-7"]
    T --> P2["Project P-20"]
    P2 --> O["Task T-99"]
    U["Lan: project contributor"] -. "Membership in P-10" .-> P
    A["Policy: comment.update"] -. "Checks owner and state" .-> C
```

Depending on the product, hierarchies may include:

- `tenant → project → task → comment`;
- `organization → department → document → attachment`;
- `customer → order → line item`;
- `account → invoice → approval record`;
- `workspace → folder → file → file version`;
- `repository → issue → discussion → reaction`.

Child resources typically store a **foreign key to their parent**: `comment.taskId`, `task.projectId`, `project.tenantId`. Therefore, a comment is never fully identified by the path declared by the client; the system must look up the **real relationship of the comment in the database**.

### Distinct Levels of Verification

| Question | What must be verified |
| --- | --- |
| **Identity** | Who is calling the API? Lan, or a worker acting on Lan's behalf? |
| **Action** | `comment.read`, `comment.update`, `comment.delete`, or `comment.create`? |
| **Tenant** | Does project P-10 actually belong to tenant A? Does Lan hold active membership in A? |
| **Parent–child link** | Does T-17 actually belong to P-10? Does C-42 actually belong to T-17? |
| **Parent permission** | Can Lan access task T-17 under project/task policy? |
| **Child permission** | Can Lan **edit C-42**, or only read it? |
| **Context** | Is the comment locked/deleted? Is the task open or closed? Were permissions just revoked? |

These conditions are often combined, yet **the product's policy defines the exact permissions required on the parent**. A directly shared document may be readable even if the recipient cannot list its parent folder. Conversely, if a comment carries private task data, holding permission on a comment ID alone must never bypass task boundaries.

## 2. Do Not Confuse Data Relationships with Access Permissions

Consider three records:

```json
{
  "project": { "id": "P-10", "tenantId": "A" },
  "task": { "id": "T-17", "projectId": "P-10" },
  "comment": {
    "id": "C-42",
    "taskId": "T-17",
    "authorId": "user-binh",
    "visibility": "private"
  }
}
```

Lan belongs to P-10, so the resource chain **may be valid**, yet Lan is not necessarily permitted to read or edit Binh's private comment.

Distinguish three statements:

1. **Valid relationship:** C-42 is in T-17, T-17 is in P-10, P-10 belongs to A.
2. **Parent permission:** Lan may participate in P-10 and view T-17.
3. **Child permission for action:** Lan may read or update **specific C-42** under comment policy.

Step (1) alone is never enough for Permit. Step (2) does not automatically imply (3).

### Do Permissions Inherit from Parent to Child?

Some systems **inherit permissions** from folders or projects. Others allow child objects to hold separate ACLs, direct shares, or restrictive rules.

| Model | Example | What must be specified clearly |
| --- | --- | --- |
| **Full policy-based inheritance** | Viewer of P-10 reads all public tasks and project comments | Are private, restricted, or deleted items excluded? |
| **Conditional inheritance** | Contributor of P-10 can create comments while task is open | Can they edit someone else's comments? |
| **Child-specific restrictions** | C-42 readable only by author and moderator | Parent read access must not override child constraints |
| **Direct child share** | File F-7 granted a standalone read grant | Does the grant respect tenant boundaries and security rules? |
| **Broken inheritance** | Confidential folder stops inheriting workspace-wide read | Require explicit "break inheritance" enforcement |

**There is no universal rule saying "reading the parent grants all children" or "reading the parent is required for every child action."** State the business contract clearly and turn it into testable policy. Even with direct child sharing, tenant boundaries and object relationships must still be evaluated.

## 3. Characteristic BOLA/IDOR Flaws in Nested Resources

### Flaw 1: Using Only the Child ID and Ignoring the Parent Path

```ts
// WRONG: resource ID could belong to another project/task.
router.patch("/projects/:projectId/tasks/:taskId/comments/:commentId",
  requireLogin,
  async (req) => {
    if (req.user.role !== "contributor") return forbidden();
    return db.comments.update({
      where: { id: req.params.commentId },
      set: { text: req.body.text },
    });
  });
```

A request substituting `commentId` from another task performs an unauthorized update. Even if the contributor role is valid in P-10, **that role cannot apply to arbitrary comments**.

### Flaw 2: Trusting Client-Asserted Parents

```json
{
  "commentId": "C-42",
  "taskId": "T-17",
  "projectId": "P-10",
  "tenantId": "A"
}
```

If C-42 actually belongs to T-99/P-20, those body fields do not make it a comment on T-17. Likewise, `/tenants/A/...` in the URL **does not prove** the user holds membership in tenant A.

### Flaw 3: Checking Parent and Skipping Child-Specific Rules

A moderator or project member may view a task without being permitted to **edit comments written by others**. If policy lets authors edit for 15 minutes after creation, the system must verify `comment.authorId` and `comment.createdAtMs` from the database. Checking only `task.read` and allowing `comment.update` skips child authorization.

### Flaw 4: Protecting Only the Detail Endpoint

`GET /comments/C-42` may be safe while `GET /tasks/T-17/comments`, GraphQL nested resolver `task.comments`, `/tasks/:id/export`, or search returns private comments.

**Nested authorization must apply across every path that returns data or causes mutations**, not just one selected route.

### Flaw 5: Using Hard-to-Guess IDs as Authorization

Random UUIDs make IDs harder to guess, yet IDs can still leak through emails, list pages, share links, browser history, or logs. Permissions must be checked **on every access**, never relying on ID unpredictability.

## 4. Decision Model Along the Relationship Chain

An explicit way to specify an action on a comment:

```text
PERMIT when:
  subject is authenticated
  AND subject holds active membership in project's tenant
  AND project.tenantId == subject.tenantId
  AND task.projectId == project.id
  AND comment.taskId == task.id (when operating on an existing comment)
  AND project role allows the requested action
  AND subject has sufficient task access per policy
  AND child-specific comment conditions permit the action
  AND state/time window/sensitivity are satisfied
  AND no mandatory DENY rule applies

If any relationship or authorization ground is missing => do not execute action.
```

**Subject** is the authenticated user/service. **Action** must be determined by the handler from the real operation, never letting clients send `action=comment.read` on a `PATCH`. **Resource** is the specific comment or parent task; **Context** may include project membership, task access, state, server time, and delegation proof.

| Request | Role | Relationship | Outcome under sample policy |
| --- | --- | --- | --- |
| Lan reads public comment in readable task | viewer P-10 | Valid P-10/T-17/C-10 | ALLOW |
| Lan updates comment authored by Binh | contributor P-10 | Valid chain, wrong author | **DENY** |
| Lan updates own comment within 15 minutes | contributor P-10 | Valid chain, open task | ALLOW |
| Lan updates own comment after 15 minutes | contributor P-10 | Valid chain, window expired | **DENY** |
| Lan reads Binh's private comment | contributor P-10 | Task access, no comment access | **DENY** |
| Moderator of P-10 deletes violating comment | moderator P-10 | Valid chain and `comment.delete` | ALLOW |
| Lan accesses C-99 via wrong task URL | contributor P-10 | C-99 actually belongs to T-99/P-20 | **Do not execute** |
| Lan accesses comment in tenant B | contributor tenant A | Cross-tenant | **DENY** |

This illustrative policy allows moderators to read private comments for moderation. In products with stricter privacy rules, moderators may also be restricted and require dedicated audited investigation paths.

## 5. Data Queries Must Constrain the Parent–Child Chain

This example assumes tables:

```text
projects(id, tenant_id, state)
tasks(id, project_id, visibility, state)
comments(id, task_id, author_id, visibility, state, version)
project_memberships(user_id, project_id, role, active)
task_read_grants(user_id, task_id, revoked)
```

A query **using only comment ID**:

```sql
-- INSUFFICIENT: proves only that the comment exists.
SELECT *
FROM comments
WHERE id = :commentId;
```

A query constraining the **true relationship path**:

```sql
-- Load exact comment C belonging to task T, project P, and selected tenant.
-- This validates only the relationship path, NOT full authz yet.
SELECT
  c.id AS comment_id,
  c.task_id,
  c.author_id,
  c.visibility AS comment_visibility,
  c.state AS comment_state,
  c.version AS comment_version,
  t.id AS task_id,
  t.visibility AS task_visibility,
  t.state AS task_state,
  p.id AS project_id,
  p.tenant_id,
  p.state AS project_state
FROM comments AS c
JOIN tasks AS t ON t.id = c.task_id
JOIN projects AS p ON p.id = t.project_id
WHERE c.id = :commentId
  AND c.task_id = :taskId
  AND t.id = :taskId
  AND t.project_id = :projectId
  AND p.id = :projectId
  AND p.tenant_id = :tenantId;
```

If a client tries to pair C-42 with task T-17 while the real relationship differs, the query **returns zero rows**. Yet a match is **still not an ALLOW**: proceed to check principal membership, action permissions on task/comment, state, and business rules.

### Never Relax Boundaries with `OR`

A predicate like:

```sql
-- WRONG: OR branch can bypass the parent path restriction.
WHERE c.id = :commentId
  AND p.tenant_id = :tenantId
  OR c.author_id = :currentUserId;
```

can leak comments outside the tenant because the second `OR` branch is unconstrained. Construct complete predicates with explicit parentheses and test with cross-tenant data. **Comment ownership never replaces tenant isolation.**

### Scoped Query vs. Load-Then-Authorize

Two common implementation styles:

1. **Scoped query:** join/filter in the database to load only resources matching the relationship chain, membership, and SQL-expressible policy parts.
2. **Load then authorize:** load the resource and its ancestors from trusted sources, then evaluate the full chain and permissions in the PDP. Ensure no data is returned or side effects occur **before** the PEP decides.

Systems can combine both: a scoped query eliminates wrong tenant/parent early, and the policy engine evaluates ACLs, roles, state, or complex context. When using database Row-Level Security, DB policies serve as defense in depth and do not automatically ensure every business action, file flow, or worker is safe.

## 6. TypeScript: Framework-Independent Policy for Task-Nested Comments

The example below selects clear business rules:

- `project_viewer` may read comments with `members` visibility inside readable tasks.
- `project_contributor` may read and create comments, and **edit only their own comments within 15 minutes** while the task is open.
- `project_moderator` may read, create, and delete comments in the project, including reading `private` comments for moderation.
- `private` comments may only be read by their author or a moderator; contributors cannot read others' private comments.
- `private` tasks may be acted on only by users with explicit task access or moderators.
- Every action must match the exact chain tenant → project → task → comment; the project must be active.
- Creating a comment targets the **parent task before a comment ID exists**; updating/deleting/reading requires an existing comment belonging to the target task.
- Clients cannot specify membership, roles, authors, creation timestamps, or task access.

### 6.1. Types and Permission Matrix

```ts
type CommentAction =
  | "comment.read"
  | "comment.create"
  | "comment.update"
  | "comment.delete";

type ProjectRole =
  | "project_viewer"
  | "project_contributor"
  | "project_moderator";

type Membership = {
  userId: string;
  tenantId: string;
  projectId: string;
  role: ProjectRole;
  active: boolean;
};

type Project = {
  id: string;
  tenantId: string;
  state: "active" | "archived";
};

type Task = {
  id: string;
  projectId: string;
  visibility: "members" | "private";
  state: "open" | "closed";
};

type Comment = {
  id: string;
  taskId: string;
  authorId: string;
  visibility: "members" | "private";
  state: "active" | "deleted";
  createdAtMs: number;
  version: number;
};

type VerifiedTaskAccess = {
  taskId: string;
  userId: string;
  canReadPrivateTask: boolean;
};

type Decision =
  | { effect: "ALLOW"; reason: "POLICY_MATCHED" }
  | { effect: "DENY"; reason: string };

const ROLE_ACTIONS: Record<ProjectRole, ReadonlySet<CommentAction>> = {
  project_viewer: new Set(["comment.read"]),
  project_contributor: new Set([
    "comment.read", "comment.create", "comment.update",
  ]),
  project_moderator: new Set([
    "comment.read", "comment.create", "comment.delete",
  ]),
};

const EDIT_WINDOW_MS = 15 * 60 * 1000;

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}
```

This is a policy specific to this example. Many products let moderators edit comments, contributors delete their own comments, or ACLs grant access to private comments; any such rules must be **explicitly defined**, never inferred from role names.

### 6.2. Decision Function Across the Full Chain

```ts
function authorizeComment(input: {
  actorId: string;
  membership: Membership | null;
  project: Project | null;
  task: Task | null;
  comment: Comment | null; // null valid solely for create
  taskAccess: VerifiedTaskAccess | null;
  action: CommentAction;
  nowMs: number;
  requestedVisibility?: "members" | "private";
}): Decision {
  const {
    actorId, membership, project, task, comment,
    taskAccess, action, nowMs, requestedVisibility,
  } = input;

  if (!membership || !membership.active || !project || !task) {
    return deny("SCOPE_OR_MEMBERSHIP_UNAVAILABLE");
  }
  if (membership.userId !== actorId ||
      membership.tenantId !== project.tenantId ||
      membership.projectId !== project.id ||
      task.projectId !== project.id) {
    return deny("TENANT_OR_PARENT_RELATION_MISMATCH");
  }

  if (project.state !== "active") {
    return deny("PROJECT_NOT_ACTIVE");
  }
  if (ROLE_ACTIONS[membership.role]?.has(action) !== true) {
    return deny("ACTION_NOT_GRANTED");
  }

  // For private tasks, project membership alone is insufficient.
  if (task.visibility === "private" &&
      membership.role !== "project_moderator") {
    const hasTaskAccess =
      taskAccess?.taskId === task.id &&
      taskAccess.userId === actorId &&
      taskAccess.canReadPrivateTask === true;
    if (!hasTaskAccess) return deny("TASK_ACCESS_DENIED");
  }

  if (!Number.isSafeInteger(nowMs) || nowMs <= 0) {
    return deny("INVALID_TRUSTED_TIME");
  }

  if (action === "comment.create") {
    if (comment !== null) return deny("CREATE_TARGET_MUST_BE_PARENT");
    if (task.state !== "open") return deny("TASK_NOT_OPEN");

    if (requestedVisibility !== "members" &&
        requestedVisibility !== "private") {
      return deny("INVALID_COMMENT_VISIBILITY");
    }
    if (requestedVisibility === "private" &&
        membership.role !== "project_moderator") {
      return deny("PRIVATE_COMMENT_CREATE_DENIED");
    }
    return { effect: "ALLOW", reason: "POLICY_MATCHED" };
  }

  // Every operation on an existing comment must verify its task parent.
  if (!comment || comment.taskId !== task.id) {
    return deny("COMMENT_PARENT_MISMATCH");
  }
  if (comment.state !== "active") {
    return deny("COMMENT_NOT_ACTIVE");
  }

  if (action === "comment.read") {
    if (comment.visibility === "private" &&
        comment.authorId !== actorId &&
        membership.role !== "project_moderator") {
      return deny("COMMENT_VISIBILITY_DENIED");
    }
    return { effect: "ALLOW", reason: "POLICY_MATCHED" };
  }

  if (action === "comment.update") {
    if (task.state !== "open") return deny("TASK_NOT_OPEN");
    if (comment.authorId !== actorId) {
      return deny("NOT_COMMENT_AUTHOR");
    }
    if (!Number.isSafeInteger(comment.createdAtMs) ||
        nowMs < comment.createdAtMs ||
        nowMs - comment.createdAtMs > EDIT_WINDOW_MS) {
      return deny("EDIT_WINDOW_EXPIRED");
    }
    return { effect: "ALLOW", reason: "POLICY_MATCHED" };
  }

  // Only moderator holds "comment.delete" per role matrix.
  if (action === "comment.delete") {
    return { effect: "ALLOW", reason: "POLICY_MATCHED" };
  }

  return deny("UNKNOWN_ACTION"); // Guard against newly added actions.
}
```

**Why check both task and comment?** A user may hold contributor rights in P-10, yet comment C-42 in another task must not be editable. Checking only `comment.authorId` can also be unsafe if a comment moved to another tenant/project or the user was removed from the project.

**Why do private comments have two layers?** Having task access does not grant viewing someone else's private remarks. Policy checks task visibility first and then comment visibility. For public comments inside a private task, the sample policy still requires task access before reading the comment.

**Model limitations:** `taskAccess` must be computed server-side for **the exact actor and task**, never taken from `req.body.canReadPrivateTask`. The `CommentAction` type protects only type-checked callers; runtime inputs still need route-level parsing/mapping. If private task access also depends on expiration, purpose, or clearance, add those ABAC rules here.

## 7. PEP: Endpoints Must Load Parent and Child from Trusted Sources

Example comment update API:

```http
PATCH /tenants/A/projects/P-10/tasks/T-17/comments/C-42
Content-Type: application/json

{ "text": "Updated content" }
```

A safe handler must extract **actor** from the authenticated session, load the **real ancestor–child chain**, evaluate `comment.update`, and update only allowed fields.

```ts
// Framework/ORM-independent TypeScript pseudocode.
async function updateNestedComment(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  // Allow updating only text; disallow changing author/parent/tenant.
  const newText = parseAndValidateCommentText(request.body);
  if (!newText) return badRequest();

  try {
    return await db.transaction(async (tx) => {
      // Query binds comment -> task -> project -> tenant in DB.
      const chain = await tx.comments.loadChainForUpdate({
        commentId: request.params.commentId,
        taskId: request.params.taskId,
        projectId: request.params.projectId,
        tenantId: request.params.tenantId,
      });
      if (!chain) return notFound();

      const membership = await tx.projectMemberships.findActive({
        userId: principal.id,
        tenantId: chain.project.tenantId,
        projectId: chain.project.id,
      });
      if (!membership) return forbidden();

      const taskAccess = await tx.taskAccess.loadVerified({
        userId: principal.id,
        taskId: chain.task.id,
        tenantId: chain.project.tenantId,
      });

      const decision = authorizeComment({
        actorId: principal.id,
        membership,
        project: chain.project,
        task: chain.task,
        comment: chain.comment,
        taskAccess,
        action: "comment.update", // Server fixes the real action.
        nowMs: Date.now(),
      });
      if (decision.effect !== "ALLOW") return forbidden();

      const updatedCount = await tx.comments.updateConditionally({
        id: chain.comment.id,
        taskId: chain.task.id,
        expectedVersion: chain.comment.version,
        expectedState: "active",
        text: newText,
      });
      if (updatedCount !== 1) {
        // Roll back or end transaction without committing changes.
        return conflict();
      }

      await tx.audit.insert({
        actorId: principal.id,
        action: "comment.update",
        tenantId: chain.project.tenantId,
        projectId: chain.project.id,
        taskId: chain.task.id,
        commentId: chain.comment.id,
        result: "SUCCESS",
      });

      return ok({ commentId: chain.comment.id });
    });
  } catch (error) {
    await recordOperationalFailureSafely(error);
    return serviceUnavailable(); // Never turn errors into Permit.
  }
}
```

Helpers `loadChainForUpdate`, `loadVerified`, `updateConditionally`, and `db.transaction` are **pseudocode**, not official APIs of a particular ORM. A real implementation must ensure:

- `loadChainForUpdate` succeeds only when every parent–child key matches, never pairing a URL project with an unrelated comment ID.
- `membership` loads from an authoritative permission store; never accept client-sent roles.
- Edit window, task/comment states, and ACLs are evaluated over consistent data.
- Appropriate transactions/locks/versions prevent permissions or relationships from changing **before commit** when policy requires commit-time validity. Checking only comment `version` does not handle concurrent membership revocation on its own.
- When update returns `0` on conflict, never audit "SUCCESS." Mandatory audit obligations must match the consistency level of the operation.
- Disallow updating `taskId`, `authorId`, `tenantId`, or `visibility` through the text-update endpoint. Changing relationships or privacy needs separate policies.

### Why Not Check Only Project Membership at the Route Start?

Some middlewares check `memberOfProject(projectId)` and let every downstream handler execute. That is **insufficient** for `comment.update`, because membership does not tell you which task the comment belongs to, whether it is private, or who wrote it. Parent middleware is helpful for early rejection, yet **child-action PEPs** must still enforce their specific conditions.

## 8. Handling Create: Comments Without an ID Still Need Authorization

When creating a comment:

```http
POST /tenants/A/projects/P-10/tasks/T-17/comments
```

No comment exists in the database yet. The **target resource for authorization** here is the containing task/collection plus the **intended attributes of the new comment**.

Flow:

1. Authenticate subject; verify membership in tenant/project.
2. Load real task; verify `task.projectId` and `project.tenantId` against URL.
3. Check `comment.create` and write permissions on that specific task.
4. Check task is open, requested visibility is allowed, and content is valid.
5. Inside a transaction, create the comment with `taskId` from the **verified task**, `authorId` from principal, `createdAt` from server, and tenant derived from parent.
6. Write audit/outbox if needed, returning the new ID only after creation succeeds.

```ts
// Never let clients choose parent or author via JSON body.
const draft = {
  taskId: verifiedTask.id,
  authorId: authenticatedPrincipal.id,
  visibility: validatedVisibility,
  text: validatedText,
  createdAtMs: trustedNowMs,
};
```

**Never use** `req.body.taskId` or `req.body.authorId` to set parent/owner, even when the URL also carries `taskId`. If creating private comments is restricted to moderators, `requestedVisibility="private"` must be verified by policy **before insert**.

### Parent Changed or Deleted During Creation

If the task closes or is deleted between check and insert, the application must ensure the operation fails or re-evaluates per contract. Foreign keys guarantee parent existence yet **do not enforce** `task.state=open` or actor permissions. Use transactions, locks, or consistent write preconditions.

## 9. List, Search, Count, and Nested Expansion

A list endpoint can be a broader leak path than a detail endpoint:

```http
GET /tenants/A/projects/P-10/tasks/T-17/comments
```

Even when a user may read the task, you cannot assume they may read **every comment** on the task: there may be private comments, pending moderation items, deleted comments, or sensitive labels.

### Filtering Permissions Directly in the Query

Illustrative SQL per the policy in Section 6:

```sql
-- Assumes caller is already authenticated.
-- :userId is the verified principal; URL IDs still need binding.
SELECT c.id, c.task_id, c.author_id, c.visibility, c.text
FROM comments AS c
JOIN tasks AS t ON t.id = c.task_id
JOIN projects AS p ON p.id = t.project_id
JOIN project_memberships AS m
  ON m.project_id = p.id AND m.user_id = :userId
WHERE p.tenant_id = :verifiedTenantId
  AND p.id = :projectId
  AND p.state = 'active'
  AND t.id = :taskId
  AND t.project_id = p.id
  AND m.active = TRUE
  AND m.role IN ('project_viewer', 'project_contributor',
                 'project_moderator')
  AND c.state = 'active'
  AND (
    t.visibility = 'members'
    OR m.role = 'project_moderator'
    OR EXISTS (
      SELECT 1
      FROM task_read_grants AS g
      WHERE g.user_id = :userId
        AND g.task_id = t.id
        AND g.revoked = FALSE
    )
  )
  AND (
    c.visibility = 'members'
    OR c.author_id = :userId
    OR m.role = 'project_moderator'
  )
ORDER BY c.id
LIMIT :pageSize;
```

This query is **illustrative**, not a replacement for full policy: real systems must check grant expiration, pagination bounds, blocked state, field masking, `comment.read` action, and policy version consistency. If task access involves attributes beyond `task_read_grants`, expand the SQL predicates accordingly.

**Never filter on the frontend.** If the database returns all comments and the browser hides private ones, the data already left the server and leaked.

### Counts, Pagination, and Metadata Are Also Data

Even without returning comment text, the following can leak information:

- Total `COUNT(*)` including private comments;
- Page numbers and cursors revealing hidden record counts;
- Author names, snippets, thumbnails, edit/delete timestamps;
- Error responses confirming a secret comment exists;
- Search/autocomplete hits across unreadable comments;
- Export files, PDFs, notifications, and caches containing private comment contents.

The dataset used for **counting, sorting, and pagination** must match the authorized record set. Masking only the `text` column is insufficient if metadata is sensitive too.

## 10. Nested GraphQL, Resolvers, and Indirect APIs

GraphQL can request multiple nesting levels in a single query:

```graphql
query {
  project(id: "P-10") {
    tasks {
      id
      comments {
        id
        authorId
        text
      }
    }
  }
}
```

Protecting the `project` resolver does not automatically secure `tasks` and `comments` resolvers, especially when:

- Nested resolvers accept different IDs or load batches from cache/DataLoader;
- Comments carry separate ACLs/visibility;
- The `text` field differs in sensitivity from metadata;
- A direct `comment(id: "C-42")` query bypasses the parent path;
- DataLoader is shared across requests/tenants and serves another actor's cached data.

Enforce policy at the retrieval layer or corresponding resolver **for each resource set**; include scope/authorization dimensions in cache keys, or cache only raw server-side data and **always filter permissions before returning**.

REST, GraphQL, RPC, WebSockets, and background jobs must enforce the same authorization boundaries for the real action. Guarding one framework controller does not automatically protect other callers invoking the same data function.

## 11. Attachments, Files, and Signed URLs Are Child Resources

Consider:

```text
Tenant A -> Project P-10 -> Task T-17
                            -> Attachment F-7
```

A file may live in object storage under a random key. If `GET /attachments/F-7/download` issues a signed URL to anyone knowing the file ID, task protections are bypassed.

Required controls:

1. Load the real attachment and `attachment.taskId` relationship.
2. Verify the task/project/tenant to which the attachment belongs.
3. Verify `attachment.download` or `task.attachment.read` per policy (never blindly infer from `task.read` if risk differs).
4. Check file classification/virus-scan status/state, plus URL expiration and audience constraints.
5. Issue the link or stream the file **only after Permit** and mandatory obligations complete.

For issued links, design expiry/revocation and scope; a long-lived download URL can keep working after membership is revoked. If immediate revocation is required, signed URLs alone may be insufficient; enforce checks on the download path or use very short lifetimes and proper revocation flows.

### Attachments in Bulk Exports

Exporting a task may pull in comments and attachments. Holding `task.read` does not automatically permit bundling **every file and private comment** into a CSV/ZIP. The exporter must verify each child resource set and export action for every data type, even in jobs running after the original request finishes.

## 12. Moving, Reparenting, Sharing, and Cascade Deletion

Nested authorization grows harder when **parent–child relationships are allowed to change**.

### Reparent/Move Is a Separate Action

Suppose a user wants to move task T-17 from P-10 to P-20:

```http
POST /tasks/T-17/move
Content-Type: application/json

{ "targetProjectId": "P-20" }
```

Never treat this as a simple `task.update` allowing `projectId` to change in the database. Verify:

- **Source:** does the actor have `task.move_out` on T-17/P-10?
- **Target:** does the actor have `task.move_in` into P-20?
- **Tenant:** are cross-tenant moves permitted at all, or do they need a special workflow?
- **Descendants:** must comments, attachments, ACLs, grants, and classifications update or be revoked?
- **Atomicity:** the moved hierarchy must stay consistent, never leaving part in the old tenant and part in the new tenant.

An old read grant on a comment may cease to be valid once its parent task moves. Permission caches, share links, and audits must reflect the move per policy.

### Parent Deletion and Impact on Children

`project.delete` can cascade to tasks, comments, and attachments. Define whether **parent deletion includes cascading**, whether extra confirmation/approval is needed, and whether any objects must be retained under retention policy. Never let `ON DELETE CASCADE` in the database trigger cascade deletions without business-policy evaluation.

### Sharing a Single Child

Directly sharing file F-7 with a user outside the project need not grant access to the entire task. Yet it must not arbitrarily skip tenant boundaries either. Policy must clearly define **which grant**, which child scope, expiration, downstream permissions, and whether the recipient may see ancestor metadata.

## 13. Concurrency, Transactions, and Deny by Default

A request may experience:

```text
T1: Lan is authorized to update C-42 in T-17/P-10.
T2: Admin moves T-17 to P-20 or revokes Lan's membership.
T3: Request from T1 updates C-42 under stale authorization data.
```

If policy requires permissions to remain valid **at commit time**, checking only upfront and writing unconditionally is insufficient.

Appropriate mechanisms depend on the data store:

- Transactions at suitable isolation levels; lock relationship records needing protection.
- Versions on comments, tasks, projects, or membership/ACL data if they can mutate.
- `UPDATE ... WHERE` statements binding ID, state, and version.
- Re-evaluating authorization within the transaction scope if needed.
- Transactional outboxes so change events and audits commit together.
- Retries using idempotency and fresh authorization re-evaluation after conflict, never reusing stale Permits.

**Deny by default / fail closed:** if ancestors, memberships, or ACLs fail to load, or the policy service errors, never treat missing data as public. Return `404`, `403`, or an operational error like `503` depending on cause, yet **never execute the action**.

### Choosing 403 vs. 404

- `401 Unauthorized` (per HTTP semantics) is used when valid authentication is missing.
- `403 Forbidden` fits when authenticated yet lacking permission.
- `404 Not Found` can apply to nonexistent IDs, broken parent chains, or to avoid disclosing out-of-scope resource existence per API contract.
- `409 Conflict` fits when version/state changed and the request cannot be applied.
- `503 Service Unavailable` or equivalent when authorization data sources are unavailable.

Never use differences between `403` and `404` to create an oracle revealing "the comment exists but you cannot read it" when policy requires concealing existence. On all error codes, responses must leak no unauthorized content, author, or metadata.

## 14. Testing Nested Authorization: Vary One ID at a Time

A strong BOLA test suite needs **two tenants, multiple projects, multiple tasks, and multiple comments**; testing only an admin reading their own data misses nested flaws.

Illustrative fixture:

```text
Tenant A
  P-10: Lan = contributor, Binh = contributor,
        Mai = moderator
    T-17: open, members
      C-41: author Lan, members, just created
      C-42: author Binh, private, just created
      C-43: author Lan, members, created 30 minutes ago
    T-18: private, Lan has no task grant
      C-44: author Binh, members
  P-20: Lan has no membership
    T-99: open, members
      C-99: author Minh, members

Tenant B
  P-30
    T-30
      C-30
```

| Case | Request | Expected |
| --- | --- | --- |
| 1 | Lan reads C-41 via P-10/T-17 | **ALLOW** |
| 2 | Lan edits C-41 within 15 minutes | **ALLOW** while task is open |
| 3 | Lan edits C-43 after 30 minutes | **DENY** due to expired edit window |
| 4 | Lan reads Binh's private C-42 | **DENY** |
| 5 | Mai (moderator P-10) reads private C-42 | **ALLOW** per sample policy |
| 6 | Lan updates C-42 authored by Binh | **DENY** |
| 7 | Lan deletes C-41 despite authoring it (role lacks delete) | **DENY** per role matrix |
| 8 | Mai deletes C-42 in P-10/T-17 | **ALLOW** per moderator policy |
| 9 | Lan edits C-41 but swaps URL `taskId` to T-99 | **No update** due to broken chain |
| 10 | Lan edits C-99/P-20 with P-10 contributor role | **DENY** |
| 11 | Lan reads C-30 in tenant B | **DENY** |
| 12 | Lan reads C-44 in private task without grant | **DENY** |
| 13 | Lan creates new comment in T-17, visibility members | **ALLOW** if input valid |
| 14 | Lan creates new comment in T-17, visibility private | **DENY** if only moderators create private |
| 15 | Viewer in P-10 tries to create comment | **DENY** |
| 16 | Task T-17 closes, then Lan edits/creates | **DENY** |
| 17 | Client sends `authorId=Lan` in body to edit C-42 | **No privilege escalation** |
| 18 | Client sends `tenantId=A` while comment actually lives in B | **DENY** |
| 19 | API lists T-17 comments for Lan | Does not leak Binh's private C-42 |
| 20 | `COUNT(*)` or pagination on T-17 | Leaks no unauthorized private count |
| 21 | GraphQL `task.comments` returning private C-42 to Lan | Filtered or denied |
| 22 | File attachment API on private T-18 | Issues no signed URL without permission |
| 23 | Two concurrent update requests on C-41 with same version | No overwrite violating precondition |
| 24 | Lan's permission revoked before commit | Commits nothing against consistency policy |
| 25 | Task T-17 moves to P-20 while update runs | Does not update under stale scope if no longer valid |
| 26 | PDP/membership DB timeout | Fails closed; no update or data return |
| 27 | Batch delete containing C-41 and C-99 | Does not delete out-of-scope C-99 |
| 28 | Task export worker pulls private comments | Excludes unauthorized comments from file |
| 29 | Soft-deleted resource | Not returned or updated as active |
| 30 | Client probes nonexistent vs. unauthorized IDs | Responses create no existence oracle if policy requires hiding |

### Illustrative API Tests

```ts
test("swapping parent ID in URL does not allow editing out-of-scope child", async () => {
  const response = await api.patch(
    "/tenants/A/projects/P-10/tasks/T-17/comments/C-99",
  ).asUser("user-lan").withBody({ text: "new text" });

  expect(response.status).not.toBe(200);
  expect(await comments.textOf("C-99")).not.toBe("new text");
});

test("cannot edit another user's comment in the same task", async () => {
  const response = await api.patch(
    "/tenants/A/projects/P-10/tasks/T-17/comments/C-42",
  ).asUser("user-lan").withBody({ text: "changed" });

  expect(response.status).toBe(403);
  expect(await comments.textOf("C-42")).not.toBe("changed");
});

test("list does not leak unauthorized private comments", async () => {
  const response = await api.get(
    "/tenants/A/projects/P-10/tasks/T-17/comments",
  ).asUser("user-lan");

  expect(response.status).toBe(200);
  expect(response.body).not.toContain("C-42");
});
```

This is test pseudocode; specific fixtures, helpers, and statuses depend on the API. For denied requests, inspect **database, responses, caches, files, outbox, and audits** to guarantee zero unauthorized side effects.

## 15. Auditing and Detecting Unauthorized Access Across Resource Chains

Audit events should allow investigating **exactly which subject requested which action on a resource along which parent chain**.

```json
{
  "actorId": "user-lan",
  "tenantId": "A",
  "action": "comment.update",
  "resourceType": "comment",
  "resourceId": "C-42",
  "claimedProjectId": "P-10",
  "claimedTaskId": "T-17",
  "verifiedProjectId": "P-10",
  "verifiedTaskId": "T-17",
  "decision": "DENY",
  "reasonCode": "NOT_COMMENT_AUTHOR",
  "policyVersion": "nested-access-v4",
  "correlationId": "req-642"
}
```

Record `verifiedProjectId`/`verifiedTaskId` only once verified from trusted data; if the URL chain did not match, never treat client-sent IDs as verified facts. Also consider **not logging out-of-scope sensitive resource IDs** into broadly readable log channels.

Audits can help detect indicators:

- A subject probing many comment IDs or repeatedly switching `taskId`/`projectId`.
- Spikes in Denies from `TENANT_OR_PARENT_RELATION_MISMATCH`.
- A role repeatedly attempting unauthorized `comment.delete`, `attachment.download`, or `task.move`.
- Records modified without corresponding action audit trails.
- Caches/lists/searches returning out-of-scope items in regression checks.

Logging audits **does not replace the PEP**: logging that data leaked does not undo the leak. Audit logs themselves are sensitive data and need dedicated access and retention policies.

## 16. Case Study Exercise

A customer-support platform has the hierarchy:

```text
tenant -> customer -> ticket -> internal_note
```

Policy:

- Agents in tenant A may read tickets assigned to them.
- `ticket.read` does not automatically grant reading every `internal_note`.
- `public` notes are readable when holding ticket access; `supervisor_only` notes are readable only by supervisors.
- Agents may create `public` notes on open tickets.
- Agents may edit their own notes within 10 minutes; supervisors hold a separate `note.delete` permission.
- No action may cross tenants or mismatch customer/ticket/note links.
- All operations are checked on the server; the system fails closed when authorization data is missing.

Data:

| Object | Relationship |
| --- | --- |
| An | Agent in tenant A, assigned ticket TK-10 |
| Binh | Agent in tenant A, assigned TK-20 |
| Mai | Supervisor in tenant A |
| TK-10 | Customer CU-1, tenant A |
| TK-20 | Customer CU-2, tenant A |
| TK-30 | Customer CU-3, tenant B |
| N-10 | Public note, authored by An, belongs to TK-10 |
| N-11 | `supervisor_only` note, authored by Mai, belongs to TK-10 |
| N-20 | Public note, authored by Binh, belongs to TK-20 |

**Decide each case:**

| Action | Expected outcome |
| --- | --- |
| An reads N-10 via CU-1/TK-10 | **ALLOW** if ticket access is valid |
| An reads N-11 via CU-1/TK-10 | **DENY** because note is `supervisor_only` |
| An updates N-20 via URL falsely pointing to TK-10 | **Do not execute** due to wrong parent–child link |
| An updates N-10 after 20 minutes | **DENY** due to expired edit window |
| An creates public note on open TK-10 | **ALLOW** |
| An creates note on TK-20 assigned to Binh | **DENY** without ticket permission |
| Mai deletes N-11 in tenant A | **ALLOW** if supervisor permission and other preconditions pass |
| Mai accesses note in tenant B using tenant A supervisor role | **DENY** |
| An calls list API for TK-10 | **Must not receive N-11** |
| Worker exports ticket TK-10 with internal notes | Export only permitted notes per export action and policy |
| API cannot verify `note.ticketId` due to DB error | **Do not execute**; handle operational failure safely |

**Follow-up question:** If an administrator moves TK-10 from customer CU-1 to CU-2, should an old link to N-10 continue working?

**Hint:** Reload current relationships and evaluate permissions under **the new parent path**. Old links are not automatically valid simply because they were once permitted. Review grants, caches, audits, and effective timing of the move to avoid stale-scope access.

## Key Takeaways

**Nested resource authorization** requires verifying both **the exact parent–child relationship chain** and **permissions for the specific action and target object**, not merely the child ID or a role on one parent. Multi-level URL paths are not proof of relationship; load project/task/comment (or equivalent structure) from trusted sources and enforce RBAC, ABAC, tenant isolation, ownership/ACLs, and resource state. Paths for **create, read, update, delete, list, search, attachments, exports, GraphQL, workers, and moves** can all suffer from BOLA/IDOR if checks are skipped. Server-side enforcement, deny by default, consistent concurrency handling, multi-ID/scope/tenant testing, and controlled auditing are all essential.
