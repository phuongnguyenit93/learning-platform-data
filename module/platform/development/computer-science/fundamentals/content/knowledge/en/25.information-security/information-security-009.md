# Least Privilege, Isolation, and Blast Radius Reduction

## 1. Why Can a Privilege Granted "for Convenience" Become a Major Incident?

A learning platform can have multiple components: a login API, a lesson delivery service, a grading worker, an email dispatch system, a grades database, a submission repository, and a certificate issuance service. If **every component** shares one common administrator account, a minor flaw in any single component can open a path to the entire dataset.

Suppose the email worker only needs to receive an email address and a notification template. If it simultaneously has permission to:

- Read all grade tables and learner profiles.
- Modify or delete courses.
- Administer database accounts.
- Read the certificate signing key.
- Access system-wide backups.

then an attacker who compromises the email worker may not stop at disrupting email delivery. **Potential damage** expands in proportion to every unnecessary privilege granted to that worker.

The three core ideas of this lesson address complementary dimensions:

1. **Principle of least privilege (PoLP):** a subject receives only the permissions required to perform authorized tasks, within the appropriate scope and timeframe.
2. **Isolation:** establishing technical and organizational boundaries so one subject or component cannot easily interfere with or inspect another component's state outside its contract.
3. **Blast radius reduction / containment:** designing the system so that when a component fails, is compromised, or gets overloaded, the impact does not spread further than necessary.

**These three principles complement—rather than replace—one another.** A worker with tightly restricted DB permissions can still exhaust CPU for the entire machine and cause an outage. A well-isolated container holding decryption keys for all customer data still creates a massive blast radius if that container itself is breached.

This lesson belongs to the **Information Security** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module. It connects computational thinking, logic, and permission representation to how software operates across processes, operating systems, networks, databases, and distributed services.

### 1.1. Learning Objectives

After this lesson, learners can:

- Explain **least privilege**, **deny by default**, separation of duties, and blast radius reduction.
- Distinguish **identity, authentication, authorization, privilege, role, resource, action, scope, and expiration**.
- Read and design an **access control matrix** across multiple services.
- Compare **DAC, MAC, RBAC, ABAC, ReBAC, and capability-based access** at an introductory level.
- Identify **trust boundaries**, dependency chains, and privilege escalation paths.
- Analyze isolation layers: users/processes, filesystems, containers, VMs, networks, DBs, tenants, and KMS.
- Explain why containers, TLS, encryption, and service accounts **do not automatically guarantee** least privilege.
- Design read/write permission patterns for a lesson API, grading worker, and email worker.
- Propose **resource quotas, rate limits, bulkheads, and segmentation** to contain cascading failures.
- Build workflows for temporary elevation, revocation, rotation, auditing, access review, and incident response.
- Verify both **allowed** and **denied** cases through structured testing scenarios.

### 1.2. Scope and Boundaries

The Linux, SQL/PostgreSQL, Kubernetes, and pseudo-code examples in this lesson are **educational and illustrative**, and have not been executed against a specific live environment. Exact behavior depends on the operating system, DBMS version, cloud provider, runtime, configuration, and organizational policy.

This lesson does not cover exploitation techniques, isolation escapes, or privilege takeover tactics. The focus stays on **defensive design, proper authorization, fault isolation, and verification**. No deep academic peer-review cycle has been conducted; that belongs to a separate publishing step.

## 2. Three Axes of Defense: Permissions, Boundaries, and Consequences

~~~text
                         Work Request
                                |
                                v
                      [Verify Identity]
                                |
                                v
                    [Action Permitted?]
                                |
                    +-----------+------------+
                    |                        |
                  DENY                     ALLOW
                                             |
                                             v
                             [Execution Isolation Boundary]
                                             |
                                    +--------+--------+
                                    |                 |
                             Required/permitted    Other resources
                             resources             cannot be touched
                                    |
                                    v
                         [Limits on load, time,
                          data, and blast zone]
~~~

Three distinct design questions:

| Axis | Design Question | Example |
| --- | --- | --- |
| Privilege | **Who may perform which action on which resource?** | Email worker only sends via the email API and reads minimal data needed |
| Isolation | **If code is buggy, what can it touch or affect?** | Process lacks read permission on signing-key directories; container syscalls restricted |
| Blast radius | **If a component is compromised or overloaded, how much data or functionality is affected?** | Each tenant has isolated identity/quotas; email pool cannot starve the progress API |

### 2.1. Same Service Viewed Through All Three Lenses

A grading worker needs to grade **assigned submissions**.

- Under PoLP: reads only assigned submissions and writes scores strictly to the allowed endpoint/DB table.
- Under isolation: runs under a non-root identity, mounts only necessary volumes, and limits network egress to required services.
- Under blast radius: bounds concurrent jobs, bytes read, execution time, and isolates resource pools and locks by scope where appropriate.

### 2.2. Defense in Depth

Any single layer can fail. For example, an API route might forget an authorization check, while a properly configured and tested DB row-level policy still prevents cross-tenant reads. Or a DB credential leaks, yet network segmentation blocks untrusted sources from reaching the DB port.

No layer offers "absolute protection"; prioritize layers that are **independent in mechanism and failure modes** so one bug cannot collapse every line of defense at once.

## 3. Access Control Model: Subject, Object, Action, and Context

An access decision can be modeled as:

\[
Allow(s,o,a,c)\in\{true,false\}.
\]

Where:

- `s` — **subject / principal**: user, service identity, process, workload, or authenticated role.
- `o` — **object / resource**: record, file, API, bucket, KMS key, secret, or admin operation.
- `a` — **action**: read, create, update, delete, list, sign, decrypt, deploy, grant, etc.
- `c` — **context**: tenant, owner, timestamp, session, environment, MFA status, network boundary, and other trustworthy conditions.

In systems with layered policies, this formula is purely a **conceptual model**. Actual evaluation rules (inheritance, explicit deny, precedence, policy ordering, defaults) vary by engine and provider.

### 3.1. Identity Is Not Permission

A request carrying a validly signed JWT or mTLS certificate proves **who is calling**. It does not prove the caller is allowed to change another learner's grade.

- **Authentication (AuthN):** Who is the subject?
- **Authorization (AuthZ):** What is that subject allowed to do on this specific resource, in this context?
- **Accounting / Audit:** What event occurred and how was it recorded?

### 3.2. Resources Must Be Granular Enough

`can_read_grades=true` may be far too broad. The precise question is:

> Is teacher X allowed to read **grades for class L**, inside **tenant T**, during **term H**?

The same `read` action against a different object, tenant, or term can flip the decision.

### 3.3. Permission Scope

Scope can be bounded by:

- A single record: `submission_id=123`.
- A single course: `course_id=CS101`.
- A single tenant: `school_id=A`.
- A specific collection or bucket prefix.
- A time window or session.
- A single service or environment (`staging` rather than `production`).

**The wider the scope, the greater the potential fallout if credentials leak.** Conversely, overly narrow scopes without sensible renewal mechanisms can disrupt workflows; balance operability with risk.

## 4. Least Privilege: Enough to Do the Job, Nothing Extra

The **principle of least privilege (PoLP)** requires every subject to hold **the minimal set of privileges needed to carry out authorized tasks**, scoped appropriately in resources and duration.

### 4.1. Least Privilege Does Not Mean "Zero Privileges"

A worker unable to read submissions cannot grade work. The goal is not blocking all actions, but enabling **strictly the legitimate ones**.

Examples:

| Role | Needed Privileges | Unneeded Privileges |
| --- | --- | --- |
| Learner | View enrolled lessons; read own progress | View others' submissions; alter grades |
| Teacher | View/grade work in assigned classes | Administer DB; change org-wide roles |
| Progress API | Read/write progress per policy | Sign certificates; read user passwords |
| Grading worker | Read assigned submissions and post grading outputs | Delete courses; manage service accounts |
| Notification worker | Fetch prepared notifications and dispatch | `SELECT *` on the entire grades table |
| Certificate signer | Sign policy-approved certificates | Full write access to progress tables; manage unrelated secrets |
| Backup service | Write scheduled backups per retention rules | Arbitrarily mutate live business records |
| Auditor | Read scoped logs/audit trails | Edit or delete audit logs |

### 4.2. Least Privilege Has Multiple Dimensions

A permission can be narrow by action yet broad by data scope. Granting `SELECT` across an entire DB is **read-only**, yet it can still expose every piece of data.

Conversely, `UPDATE` limited to one status column across selected rows may be narrower in data scope yet still carries **side effects** requiring integrity checks.

Never rank every permission by a naive rule like "reads are always safer than writes"; **harm depends on the asset and business impact**.

### 4.3. Grant by Task, Never by Convenience

A common mistake upon hitting `permission denied` is granting `admin` just to make code "work quickly." The right approach:

1. Identify the denied operation.
2. Verify the actual caller identity and target resource.
3. Confirm it is a legitimate business action.
4. Grant the narrowest permission satisfying that operation.
5. Test both allowed cases and cases that must fail.
6. Document rationale, owner, and permission lifecycle.

### 4.4. Shrink Privileges Once Tasks End

If a service needs write permissions only during a one-time data import, do not leave those permissions attached permanently. For humans, production admin access should strongly consider **temporary task-scoped grants** where infrastructure permits.

## 5. Deny by Default, Explicit Checks, and Fail Closed

A strong rule is **deny by default**: unless an explicit rule authorizes an action, the system denies it per policy.

~~~text
request = (subject, resource, action, context)

if subject cannot be authenticated:
    DENY
else if evidence permitting resource + action + context is missing:
    DENY
else:
    ALLOW
~~~

### 5.1. Allowlist vs. Blocklist

- **Allowlist:** permit only actions/resources matching explicitly approved lists or rules.
- **Blocklist:** allow by default and block only listed prohibited items.

At sensitive control points, allowlists are easier to reason about because newly added resources do not accidentally leak to everyone. Always check **how the underlying policy engine combines rules** and actual defaults.

### 5.2. Does Explicit Deny Always Override Allow?

Many IAM engines give explicit deny precedence over allow, yet **no universal rule governs all ACL, RBAC, ABAC, and policy engines**. Always check the documentation of the target engine rather than extrapolating from one cloud vendor to a DBMS or custom app.

### 5.3. Fail Closed Does Not Mean Blind Infinite Errors

If permissions to issue a certificate cannot be verified, signing must be denied or held `PENDING` per contract—never allowed automatically. By contrast, public non-sensitive pages might serve from cache when a secondary dependency degrades.

**Failure behavior must reflect operation risk**, never converting every dependency glitch into "open all permissions" in the name of availability.

### 5.4. Never Rely on UI Hiding to Enforce Denials

Hiding a "Delete Course" button in a learner's UI **is not authorization**. Users can still send HTTP requests directly to the endpoint if it exists. Authorization must be enforced at **trusted server and/or data protection layers**.

## 6. Access Matrix: Turning Prose into Testable Policy

Consider simple roles and resources:

| Subject | `lesson_content` | `submissions` | `grades` | `certificate_key` |
| --- | --- | --- | --- | --- |
| Student | Read per enrollment | Create/read own | Read own | None |
| Teacher | Read per assigned class | Read per assigned class | Write/read per assigned class | None |
| Grading worker | Read content needed to grade | Read assigned job | Write via constrained API/DB role | None |
| Certificate worker | Read verified completion status | None | Read only results needing certification | Sign via KMS per policy |
| Email worker | Read public/prepared templates | None | None | None |
| Platform admin | Administer system per task | No default view of sensitive payloads | No default arbitrary grade edits | No default key export |

### 6.1. Every Cell Needs Scope

"Teacher: Read grades" is underspecified. Include **class/tenant/term** and governing conditions, e.g.:

~~~text
allow teacher.read_grade when
    teacher.active == true
    AND teacher.tenant_id == grade.tenant_id
    AND teacher is assigned_to grade.course_offering
~~~

This is pseudo-policy, not executable syntax for any specific engine.

### 6.2. Permissions Can Depend on Business State

A teacher may update grades during the grading window, yet not after grades are locked; an admin may approve a grade change request without altering grades directly minus an audit entry. Access control may therefore require **resource attributes and workflow state**, not purely static roles.

### 6.3. Right Decision, Right Enforcement Point

Systems commonly involve:

- **PAP (Policy Administration Point):** where policies are authored and managed.
- **PDP (Policy Decision Point):** where access requests are evaluated.
- **PEP (Policy Enforcement Point):** where allow/deny decisions are enforced at the API, gateway, DB, or storage layer.

These are architectural concepts; not every product separates them into three distinct services. What matters is ensuring **no read or write path bypasses the PEP**.

## 7. Access Control Models: DAC, MAC, RBAC, ABAC, ReBAC, and Capabilities

### 7.1. DAC — Discretionary Access Control

Under **DAC**, a resource owner or delegated subject can grant certain permissions over that resource according to OS or application rules.

For instance, a file owner can use filesystem permissions to share a file with a group. DAC is convenient for collaboration, yet risks exposure if a compromised process abuses the owner's rights to share data unexpectedly.

### 7.2. MAC — Mandatory Access Control

**MAC** enforces system-wide policies that subjects generally cannot override at will—such as security labels or mechanisms like SELinux/AppArmor depending on the platform.

This differs from **message authentication code**, also abbreviated MAC in cryptography. Always keep context explicit.

### 7.3. RBAC — Role-Based Access Control

Permissions bind to **roles**, and users/workloads are assigned roles:

~~~text
User A ------> teacher_role -----> grade:read (assigned courses)
User B ------> student_role -----> own_progress:read
Worker X ----> grading_role -----> submission:read, grade:submit
~~~

RBAC simplifies managing many identities by functional group, though overly broad roles such as `platform_admin_everything` undermine least privilege.

### 7.4. ABAC — Attribute-Based Access Control

Decisions evaluate attributes of the subject, resource, action, and context:

~~~text
allow read_grade if
    subject.role == "teacher"
    AND subject.tenant == grade.tenant
    AND subject.assigned_courses contains grade.course_id
    AND grade.published == true
~~~

ABAC fits dynamic conditions well, provided attribute sources are **trustworthy, synchronized accurately, and tamper-proof from clients**.

### 7.5. ReBAC — Relationship-Based Access Control

**ReBAC** evaluates graph relationships: "A teaches class L," "B belongs to organization T," "document D is shared with C." It excels for deep sharing/delegation graphs while requiring care around cycles, inheritance, and relationship revocation.

### 7.6. Capability-Based Access

In capability models, authority is packaged as an **unforgeable capability** (e.g., a handle or token) permitting specific operations on a resource. Whoever holds a valid capability exercises its granted authority subject to constraints.

A scoped, short-lived capability bound to an object and action enables narrow delegation. Yet if a capability works as a stolen bearer token, an attacker can abuse it within its granted scope. Protect tokens, audiences/scopes, expiration, revocation, and context checks.

### 7.7. Choosing a Model

| Model | Fits Well When | Risks / Questions |
| --- | --- | --- |
| DAC | Owners need to share resources directly | Compromised owners can share overly broadly |
| MAC | Mandatory system-enforced boundaries needed | Policy complexity and app compatibility |
| RBAC | Duties and roles stay fairly stable | Role explosion or overly broad roles |
| ABAC | Rules rely heavily on attributes and context | Forged/stale attributes, harder debugging |
| ReBAC | Sharing/delegation follows social/org graphs | Stale edges, graph traversal, revocation |
| Capability | Access scopes tightly to objects/handles/tokens | Token leakage, lifetimes, revocation paths |

Real systems often **combine** RBAC with ABAC, DB RLS, ACLs, and capabilities; avoid forcing every problem into one rigid paradigm.

## 8. Separation of Duties: Keep Any Single Subject from Owning the Full Chain

**Separation of duties (SoD)** prevents one person or service from executing an entire sensitive workflow solo without independent oversight.

Example—grade modification:

~~~text
Teacher proposes grade change
          |
          v
Academic reviewer approves
          |
          v
Grade service records change
          |
          v
Immutable/delete-restricted audit log
~~~

### 8.1. SoD Differs from PoLP Yet Complements It

A teacher legitimately needs permission to **propose** a grade fix, yet must not hold permission to **self-approve** it. PoLP bounds individual permissions; SoD regulates **risky combinations of privileges**.

### 8.2. Conflicting Privileges

If one principal can:

1. Issue a certificate,
2. Approve that certificate,
3. Alter the audit trail, and
4. Export the private signing key,

then compromising that account makes forging the entire attestation chain trivial.

### 8.3. Role Count Is Not a Safety Metric

Creating hundreds of differently named roles that all inherit full admin permissions lowers no risk. Inspect **effective permissions** resolved across inheritance and group memberships—not merely displayed role names.

## 9. Time-Bounded Privilege: Just-in-Time, Temporary Grants, and Revocation

PoLP governs not only **which privileges**, but also **when** they exist.

### 9.1. Standing Privileges

Permanent production admin privileges used once a month leave a **wide exposure window** whenever credentials leak.

### 9.2. Just-in-Time (JIT) Access

One workflow model:

~~~text
Engineer requests maintenance window
                 |
          Approval & checks
                 |
     Scoped privilege granted for 30 min
                 |
           Task executed
                 |
     Expires or revoked early
                 |
           Audit reviewed
~~~

Privileges exist only during the needed window, backed by role verification, identity checks, justification, expiration, and revocation.

### 9.3. Just-Enough Administration (JEA)

A support agent who only needs to **reset a login session** does not need rights to change emails, delete accounts, or export full grade histories. JEA scopes admin capabilities strictly to required administrative commands.

### 9.4. Break-Glass and Emergencies

Emergency access may be vital for recovery, yet should enforce:

- Explicit justification and authorized responders.
- Scoped reach and time limits wherever feasible.
- Mandatory MFA / strong authentication per policy.
- Independent auditing, alerting, and post-incident review.
- Credential revocation/rotation immediately afterward per procedure.

Never leave an unmonitored fallback `root/root` account around and label it "resilience."

### 9.5. Revocation Is Not Always Instantaneous

An active access token may remain cached across services. If a role is removed from the DB while tokens containing old claims remain valid, endpoints may continue trusting them until expiration or until revocation/introspection fires.

When defining revocation SLAs, factor in **token lifetimes, cache TTLs, session invalidation, and how PEPs receive updated policies**.

## 10. Operating System Privileges: Accounts, Processes, Files, and Syscalls

An OS enforces privileges using process identities and security policies. On Linux/Unix, processes carry **UID/GID**, supplementary groups, filesystem permissions, and optional hardening via Linux capabilities, seccomp, namespaces, or MAC policies.

### 10.1. Users and Processes Are Not Just Labels

Running as `grading-worker` differs fundamentally from running as `root`:

- Unprivileged users face restrictions on file access and administrative calls.
- A `root` process—or one with dangerous capabilities—can execute far more operations inside its kernel/namespace scope.
- If an attacker hijacks worker code, the **process's effective OS privileges** become part of what they can wield.

Never run an ordinary service as `root` just to avoid fixing directory ownership or permissions.

### 10.2. POSIX File Permissions

A simple model:

~~~text
-rw-r----- owner group other
           6     4     0

owner: read + write
group: read
other: no permissions
~~~

Illustrative commands (not executed here):

~~~bash
# Illustrative; requires appropriate admin/owner privileges.
chmod 0640 /srv/learning/config.ini

# A file holding a secret key typically needs stricter permissions.
chmod 0600 /srv/learning/private-key.pem
~~~

Notes:

- Numeric modes represent permission bits for owner/group/other.
- ACLs, mount options, MAC policies, process capabilities, and higher privileges can alter effective access.
- `chmod 0600` does not block the file owner or suitably privileged principals from reading the file.
- Key files can still leak via **backups, logs, crash dumps, or compromised application code**.

### 10.3. Why `chmod 777` Is an Anti-Pattern

Mode `777` opens read/write/execute bits (according to bit semantics and object type) broadly to "other." On directories, the execute bit governs path traversal. Slapping `777` on a directory just to silence "permission denied" can allow other processes to tamper with files or plant malicious content.

Identify the rightful owner/group and grant **exact minimal permissions**, never blanket permissive modes.

### 10.4. File Permissions Do Not Replace Application User Authorization

If a web server runs under a single Unix user, the OS sees every incoming API request under the same process identity. Rules like "learner A cannot read learner B's grades" must still be enforced **in the application and database**, never solely via OS file permissions.

### 10.5. Dedicated System Accounts per Service

On a multi-daemon host, assign separate service users:

~~~text
lesson-api        -> reads only lesson config, reaches needed endpoints
grading-worker    -> reads only assigned submissions, submits scores via API
notification      -> reads only notification templates/mail queues
certificate       -> calls signing service strictly per policy
~~~

If all four run under one shared OS account able to read every secret, splitting them into four processes **establishes no real file-level boundary**.

## 11. Linux Capabilities, `seccomp`, and MAC: Restricting Privilege at the Kernel Layer

In Linux, "root vs. non-root" no longer tells the full privilege story. The kernel exposes multiple distinct enforcement mechanisms.

### 11.1. Linux Capabilities

**Capabilities** split traditional superuser powers into finer units—for example, binding privileged network ports when required. The goal is granting only the narrow power required rather than full administrative control.

Keep these distinctions clear:

- A capability does not automatically constrain application-level API data access.
- Broad capabilities like `CAP_SYS_ADMIN` span many sensitive operations and should not be granted merely "to make it run."
- Effective power depends on user namespaces, runtimes, process credentials, and host/container setup.

### 11.2. `seccomp`

**`seccomp`** filters which system calls a process may invoke under policy. A typical web-request worker rarely needs system-administration syscalls.

`seccomp` shrinks the **kernel API attack surface** exposed to compromised code, yet does not decide which learner's records an API may read.

### 11.3. SELinux/AppArmor and Mandatory Controls

SELinux or AppArmor attach mandatory rules keyed by label or profile, constraining processes even where standard Unix permissions appear permissive.

For instance, a process allowed to write logs in a designated directory can still be blocked by MAC policy from opening another file owned by the same user/group.

### 11.4. Do Not Treat These Mechanisms as Equivalent

| Mechanism | Primarily Restricts |
| --- | --- |
| User / group / ACL | Which OS principal accesses a file or OS object |
| Capabilities | Specific privileged kernel operations |
| `seccomp` | Permitted system calls and process call behaviors |
| SELinux / AppArmor | Mandatory profile/label-based access rules |
| Namespaces | Which system objects a process can see |
| `cgroups` | Configured CPU, memory, I/O, and resource consumption |
| App authorization | Which business records/objects a user may act on |

Strong designs layer these mechanisms. **`cgroups` alone do not stop unauthorized file reads**, and `seccomp` does not stop an overly broad SQL `SELECT`.

## 12. Processes, Containers, and Virtual Machines: Distinct Isolation Tiers

### 12.1. Process Isolation

Separate processes normally occupy **distinct virtual address spaces**; process A cannot directly read process B's memory like reading a local variable. The OS enforces isolation via hardware memory protection and system permissions.

Still, processes may share filesystems, sockets, user credentials, the kernel, and host resources. A compromised process retains access to anything its OS identity and policies allow.

### 12.2. Container Isolation

A Linux container leverages **namespaces** (PID, mount, network, user, etc. per config), **`cgroups`**, and runtime sandboxes. It gains an isolated view of processes/filesystems while commonly **sharing the host kernel** in standard deployments.

~~~text
                  Host Linux kernel
                     /       \
           Container A       Container B
         process/fs view   process/fs view
         caps/seccomp      caps/seccomp
         cgroup limits     cgroup limits
~~~

**A container is not automatically equivalent to a VM security boundary.** Running containers with `privileged`, sensitive host filesystem mounts, or mounted container-runtime sockets severely erodes isolation.

### 12.3. Virtual Machines (VMs)

A VM typically runs its own guest OS/kernel atop a hypervisor, providing a different isolation tier from containers sharing a host kernel. Nevertheless, VMs still rely on hypervisor integrity, virtual devices, networking, and cloud IAM governance.

VMs do not erase all risk: misconfigurations, leaked secrets, overly broad IAM, or hypervisor bugs still cause damage.

### 12.4. Matching Boundaries to Trust Levels

| Workload | Isolation Considerations |
| --- | --- |
| Trusted first-party API | Process/container with hardened security context, IAM, network policies |
| Worker executing learner-submitted code | Stronger boundary such as dedicated sandbox / VM / microVM based on risk |
| Multi-tenant data with strict isolation mandates | Partitioned data, keys, and compute aligned to policy |
| Component handling sensitive signing keys | KMS/HSM or dedicated tightly scoped, audited, isolated service |
| Heavy batch analytics | Quotas / `cgroups` / bulkheads to protect real-time APIs |

### 12.5. Running Untrusted Code Is a Special Problem

If learners submit arbitrary code for grading:

- Never run it on hosts holding database credentials.
- Block access to metadata services, host sockets, and sensitive filesystems.
- Cap CPU, RAM, wall time, process count, network egress, and output bytes.
- Run inside a sandbox purpose-built for **untrusted code**, aligned to your threat model.
- Reset or recycle fresh environments per execution to prevent cross-submission leakage.

"It runs in Docker" **is insufficient** without verifying security context, network controls, mounts, kernel exposure, and workload credentials.

## 13. Filesystems, Volumes, and Paths: Visibility Must Be Minimized

Even an unprivileged worker faces higher risk if a host directory full of secrets is mounted into its container.

### 13.1. Mount Only Necessary Data

~~~text
Grading worker
  /app                    -> application image
  /work/submission-123    -> only the assigned submission
  /tmp                    -> bounded scratch space
  /secrets                -> do NOT mount if unneeded
  /host                   -> do NOT mount
~~~

If a worker only needs a problem prompt and posts outputs over an API, never mount full grade tables or certificate signing keys.

### 13.2. Read-Only Root Filesystem

A read-only root filesystem hinders tampering with container binaries or configs, though services may still need scratch space or cache paths. Mount a **quota-bounded scratch volume** rather than dropping read-only protections altogether.

A read-only root filesystem **never** blocks exfiltration over the network or database writes if credentials and connectivity exist.

### 13.3. Shared Volumes Create Shared Fate

Two containers with separated PID and network namespaces that mount the same read/write volume share fate: compromising one lets it tamper with the other's data.

Audit every volume mount for:

- Read-only vs. read-write mode?
- Owner, group, mode, and ACLs?
- Any mounted secrets or admin sockets?
- Multi-tenant data coexistence on one volume?
- Quotas and secure temporary-file cleanup?

### 13.4. Paths and Symlinks

Applications accepting user-supplied filenames must defend against **path traversal**, symlinks, and unexpected resolution hops. Blindly concatenating `"/uploads/" + user_filename` lets attackers escape the target directory.

Use safe filesystem APIs, canonicalize and enforce trust boundaries cleanly, and prevent check-to-use races per OS behavior. **Simple `chroot` or string prefix checks are not a complete sandbox.**

## 14. Network Isolation: Segmentation and No Default Open Paths

A service able to connect anywhere invites **lateral movement**: compromising service A gives an attacker a launchpad to probe or invoke service B, databases, or admin endpoints.

### 14.1. Segment Along Required Traffic Flows

~~~text
Internet
   |
   v
Public Gateway
   |
   +---> Lesson API ---------> Lesson DB
   |
   +---> Grade API ----------> Grade DB
   |
   +---> Notification -------> Mail provider

Grading sandbox
   |
   +---> Result ingress API (single constrained endpoint)
   |
   X blocked from DB, KMS, metadata service
~~~

Sound topologies constrain both **inbound (ingress)** and **outbound (egress)** traffic according to actual service needs.

### 14.2. Network Allowlists

Conceptual policy example:

~~~text
allow: grade-api -> grade-db:5432
allow: notification-worker -> mail-provider:443
deny: notification-worker -> certificate-kms
deny: grading-sandbox -> internal-admin-network
default: deny unless explicitly allowed
~~~

Port `5432` illustrates a common PostgreSQL default here, not a guarantee that every real DB listens on that port.

### 14.3. TLS/mTLS and Network Policies Serve Different Goals

- **Network policy / firewall:** controls which connection paths can open.
- **TLS:** encrypts traffic in transit and authenticates endpoints per config.
- **mTLS:** mutually authenticates both peers at the transport channel layer.
- **Application authorization:** decides which business resources an authenticated peer may modify.

An internal service holding valid mTLS credentials must still be rejected if it lacks `grade:update` permission on that specific class.

### 14.4. Pragmatic Zero Trust

"Zero Trust" does not mean "trust nothing and block all networking." It emphasizes never granting trust purely by **network location**—always verifying identity, policy, and context along architectural access paths.

Combine short-lived service identities, narrow policies, explicit authorization checks, and continuous telemetry. No single product labeled "Zero Trust" solves everything automatically.

### 14.5. SSRF and Network Privileges

If an API fetches user-supplied URLs, address **Server-Side Request Forgery (SSRF)**. Overly broad network egress allows attackers to hit internal admin endpoints or cloud metadata APIs.

Defenses include:

- Strict allowlisting of permitted destinations by rule/logic.
- Platform-aware checks on DNS resolution, redirects, and target IP ranges.
- Blocking network paths to metadata/internal admin endpoints unless strictly needed.
- Enforcing tight timeouts, response byte caps, and content constraints.
- Never attaching privileged credentials to requests aimed at untrusted URLs.

Checking only the initial URL string **fails** if redirects or DNS changes alter where the connection actually lands.

## 15. Workload Identity and Service Accounts: Never Share One Key Across Services

Just as human users hold individual accounts, each service/workload should carry its own **distinct identity** so DBs, brokers, and KMS can tell them apart.

### 15.1. Separate Services, Separate Identities

~~~text
lesson-api identity:
  can read published lessons
  can update own progress according to policy

grading-worker identity:
  can read assigned submissions
  can submit grade results to grade API

notification identity:
  can read notification jobs
  can send email through approved provider
~~~

Sharing one platform-wide admin API key across all three eliminates per-service attribution and makes rotating/revoking one compromised component painful without breaking the rest.

### 15.2. Long-Lived Secrets vs. Short-Lived Credentials

Static secrets sitting around for years risk silent copying, difficult rotation, and untracked sprawl.

Modern platforms provide **workload identity federation and short-lived credentials** so workloads prove identity via platform attestation and obtain short-TTL tokens scoped by audience and permissions. Never bake long-lived cloud access keys into container images.

### 15.3. Service Accounts Do Not Always Need an Orchestrator Token

A Kubernetes pod that never calls the Kubernetes API does not need automatic service-account token mounting. Removing unneeded tokens shrinks what an attacker can steal if the process falls.

Even so, **omitting that token is just one layer**; DB credentials, mounted secrets, and network reachability still govern total privilege.

### 15.4. Token Audience, Issuer, and Expiry

Access tokens are valid strictly for designated resource servers within their declared `audience` and claims. APIs must verify issuer, audience, cryptographic signature, expiration, and contextual rules. Never equate "base64-decoded a JWT successfully" with token verification.

### 15.5. Secret Rotation and Existing Connections

Revoking a password or token does not automatically close already-authenticated connections or clear every cache. Account for:

- Token/session expiration and active revocation.
- Zero-downtime credential rotation workflows.
- Connection pools and in-flight transactions.
- Key-usage logging and auditing.
- Safe rollback if a rotation misfires.

## 16. Database Privileges: Restrict Schemas, Tables, Columns, and Rows

Databases holding sensitive data should assign **dedicated DB roles** per application rather than letting every service log in as superuser.

### 16.1. Read-Only Role vs. Grade-Writing Role

Minimal separation example:

| DB Role | Needed Privileges | Unneeded Privileges |
| --- | --- | --- |
| `lesson_reader` | `SELECT` published lessons via curated tables/views | `DELETE` and DDL |
| `progress_writer` | Read/write progress rows within allowed predicates | Read password hashes or KMS keys |
| `grade_submitter` | Write grades via controlled interface/transactions | `GRANT ROLE`, `DROP TABLE` |
| `analytics_reader` | Read anonymized/aggregated views | Read full personal records |
| `migration_role` | Required DDL strictly inside migration windows | Long-lived runtime credentials |

### 16.2. PostgreSQL `GRANT/REVOKE` Example

Suppose schema `learning` contains a purpose-built table `learning.grade_reports`:

~~~sql
-- Illustrative privilege statements only; do not run verbatim
-- in production without checking permissions, ownership, and role inheritance.
CREATE ROLE grade_report_reader NOLOGIN;

GRANT USAGE ON SCHEMA learning TO grade_report_reader;

GRANT SELECT (tenant_id, student_id, final_score)
ON learning.grade_reports
TO grade_report_reader;
~~~

`grade_report_reader` is a non-login privilege role that can be granted to properly authenticated runtime principals per PostgreSQL policy.

**Critical limitation:** `GRANT SELECT(column...)` controls column visibility where supported; it **does not filter rows by tenant**. Per-row boundaries require RLS, views, policies, or strict API layers. Check role memberships and grants—broad access can leak via inheritance or `PUBLIC`.

### 16.3. Row-Level Security (RLS)

PostgreSQL RLS applies row-filtering predicates by role and expression. **Conceptual** example on a schema containing `tenant_id`:

~~~sql
ALTER TABLE learning.grade_reports ENABLE ROW LEVEL SECURITY;

-- Assumes app.tenant_id is set securely by a trusted application
-- before running queries inside the transaction.
CREATE POLICY grade_read_same_tenant
ON learning.grade_reports
FOR SELECT
TO grade_report_reader
USING (
    tenant_id = NULLIF(
        current_setting('app.tenant_id', true), ''
    )::bigint
);
~~~

**Important warning:** `current_setting('app.tenant_id')` is a **session variable changeable by SQL/code able to run arbitrary statements**. It is **not** a trust anchor against attackers capable of executing arbitrary SQL under that DB role. Using this pattern safely requires verifying tenant from trusted identity, preventing arbitrary SQL execution, resetting session settings cleanly per transaction/connection-pool checkout, parameterizing queries, and enforcing stronger defenses whenever SQL injection lies in scope.

### 16.4. RLS Also Has Bypass Cases

In PostgreSQL, a **table owner** typically bypasses RLS unless `FORCE ROW LEVEL SECURITY` is enabled per DB behavior; superusers and roles with `BYPASSRLS` also skip policies. Views, `SECURITY DEFINER` functions, and inherited roles can likewise alter behavior. Always:

- Avoid running runtime accounts as owners of sensitive tables.
- Never run apps as superuser or `BYPASSRLS`.
- Test policies under **actual runtime identities**, not admin accounts.
- Audit grants and behavior whenever introducing views or `SECURITY DEFINER` routines.

### 16.5. Data Privileges vs. Migration Privileges

An API reading learner progress does not need `ALTER TABLE`. Schema migrations need DDL privileges inside dedicated CI/CD windows—never leave migration credentials embedded in long-running production APIs.

### 16.6. Parameterized Queries Do Not Replace Authorization

Parameter binding mitigates SQL injection, yet a parameterized query still reads another tenant's rows if tenant filtering or RLS is missing. Conversely, RLS never excuses skipping API input validation or object authorization.

## 17. Object-Level Authorization in Apps: IDOR/BOLA and TOCTOU

### 17.1. Changing an ID Must Never Change Permissions

Consider API endpoints:

~~~text
GET /api/students/101/grades
GET /api/students/102/grades
~~~

If learner 101 authenticates and simply swaps `101` for `102` in the URL to read someone else's grades, that is broken object-level authorization, commonly known as **IDOR/BOLA**.

Proper enforcement ensures:

~~~text
authenticate(request)
identify_target_grade(grade_id)
authorize(subject, "grade:read", target_grade)
return only authorized data
~~~

A `grade_id` or `student_id` in the URL never proves the caller owns or may access that object.

### 17.2. Enforce Permissions Close to the Data

If API A checks tenant identity yet service B pulls `student_id` from a queue without trustworthy identity/context metadata, service B might process the wrong tenant's data. Define which claims are trusted, how context propagates, and where the **final enforcement point** sits.

### 17.3. TOCTOU — Checking Before State Changes

**Time-of-check to time-of-use** occurs when permissions or resource state change between validation and execution:

~~~text
t1: API verifies teacher X is assigned to class A.
t2: Admin revokes that assignment.
t3: API uses stale check result to modify class A's grades.
~~~

Where revocation must block writes strictly, design transactions, locks, version checks, or revalidation accordingly; relying solely on long-lived authorization caches falls short.

### 17.4. Business Relationships Change

Teachers switch classes, students drop courses, files change owners, and certificates get revoked. RLS/ABAC/ReBAC must enforce **timely state synchronization** and revocation—not static role assignments alone.

### 17.5. Action-Specific Granularity

"Allowed to read a submission" does not mean:

- Allowed to edit that submission.
- Allowed to assign a grade.
- Allowed to bulk-export submissions.
- Allowed to generate public share links.
- Allowed to decrypt system backups.

Separating concrete actions cuts excess authority and sharpens audit logs.

## 18. Keys and Secrets: Data Isolation Fails If Key Scope Is Too Broad

A system encrypting grades with AEAD yet handing **one decryption key covering all tenants** to every API instance still faces a massive blast radius if one instance falls.

### 18.1. Key Scope

Partition keys thoughtfully:

- Per-tenant data encryption keys.
- Per-object or data-group keys.
- Separate certificate-signing keys from data-encryption keys.
- Distinct keys for production vs. staging/dev.
- Short-lived session keys vs. long-lived data-at-rest keys.

Granularity must fit the threat model and operational burden—not every DB row demands its own independent key.

### 18.2. KMS/HSM: Grant Usage Rights, Not Raw Key Export

A certificate service can be granted **`Sign` permission** against a KMS/HSM key rather than permission to export private key bytes to disk. Verifiers may only hold the public key for **`Verify`**.

Still, if a compromised certificate worker holds broad `Sign` permission, attackers can forge signatures within that scope. Add **business validation, approvals, auditing, quotas, and key-usage policies**.

### 18.3. Envelope Encryption and Unwrap Permissions

Pattern:

~~~text
KMS protects KEK
    |
    v
Wrap / unwrap DEK per policy
    |
    v
App performs AEAD encrypt / decrypt on data
~~~

A service reading public course catalogs needs no `Decrypt` access to learner grade DEKs. A worker dedicated to `school-A` must never hold permission to unwrap DEKs belonging to every school.

### 18.4. Secret Injection Risks

Secrets may arrive via secret managers, mounted volumes, or federated workload identity. Common pitfalls include:

- Secrets printed in logs or error traces.
- Environment variables captured in diagnostic crash dumps or process listings.
- Secret volumes mounted with overly broad file permissions.
- Container backups capturing secrets.
- Same credentials reused across environments.
- Rotations failing to refresh connections holding stale credentials.

Minimize **who can read secrets, how long they live, and where they work**, not merely where they are stored.

### 18.5. Key Compromise Cannot Be "Fixed" by Renaming a Key

Changing a `key_id` metadata label does not revoke leaked secret material. Execute genuine rotation, revoke old access, rewrap/re-encrypt where warranted, audit what data could have been decrypted, and follow incident-response workflows.

## 19. Multi-Tenant Isolation: Prevent One School from Viewing Another School's Data

A single platform can serve multiple **tenants**, where each tenant is a school or organization with its own learners, courses, and staff.

### 19.1. Data Partitioning Models

| Design | Description | Benefits & Trade-Offs |
| --- | --- | --- |
| Shared DB, shared tables | All tenants share tables keyed by `tenant_id` | Resource-efficient; requires rock-solid row policies |
| Shared DB, separate schemas | Dedicated schema per tenant | Clearer namespace separation; still shares DB server |
| Separate databases | Dedicated DB per tenant | Stronger admin/backup isolation in some setups; higher ops load |
| Separate accounts / projects / clusters | Splits compute, IAM, network, and storage | Strongest boundary at higher cost and config complexity |

No single pattern is universally optimal. Weigh data sensitivity, compliance rules, tenant size, cross-tenant reporting needs, scaling, admin access, and fault domains.

### 19.2. Protect Tenant IDs Against Client Tampering

An API receiving JSON:

~~~json
{
  "tenant_id": "school-B",
  "student_id": 101
}
~~~

must never trust a client-supplied `tenant_id` as proof of permission. Derive the caller's authorized tenant from verified identity/context and check target-resource membership. Any tenant ID in the URL/body acts purely as an **object selector**, never proof of ownership.

### 19.3. The "Missing Tenant Filter" Bug

A query:

~~~sql
SELECT student_id, final_score
FROM grade_reports
WHERE course_id = $1;
~~~

can return rows across multiple tenants whenever `course_id` is not globally unique. Enforce a trustworthy tenant predicate:

~~~sql
SELECT student_id, final_score
FROM grade_reports
WHERE tenant_id = $1
  AND course_id = $2;
~~~

`$1` must come from authenticated server context rather than raw client claims; **RLS and scoped DB roles** reinforce this boundary when properly built.

### 19.4. Data Isolation Differs from Resource Isolation

Tenant A might be blocked from reading tenant B's data yet still flood 100,000 requests/sec, draining the shared DB connection pool and locking tenant B out of the service.

Address all of:

- Row, column, and object data isolation.
- CPU, memory, disk, queue, and DB connection quotas.
- Per-tenant rate limiting and fairness.
- Key and secret scoping.
- Per-tenant backups, restores, and data deletion.
- Auditing, logging, and observability without cross-tenant data leakage.

### 19.5. Should Support Staff View Every Tenant?

A support team may assist multiple schools yet rarely needs standing authority to dump all grades. A better workflow:

~~~text
Support agent assigned to specific ticket
        |
        v
Verify associated tenant & resource
        |
        v
Grant read-only JIT access for ticket duration
        |
        v
Audit and auto-revoke
~~~

Separate routine customer support privileges from security-investigation or break-glass recovery roles.

## 20. Cloud IAM: Avoid Wildcards and Overly Broad Resource Scopes

Cloud infrastructure typically enforces Identity and Access Management (IAM) across APIs, resources, projects/accounts, and organizations.

Policies generally specify:

- **Principal:** workload identity or user.
- **Action:** read object, write object, launch VM, edit IAM, etc.
- **Resource:** bucket, object prefix, key, database, or namespace.
- **Condition:** environment, tags, timestamp, or provider-supported context.
- **Effect:** allow or deny per policy evaluation rules.

### 20.1. Wildcards Are a Red Flag Requiring Review

A conceptual policy like:

~~~text
principal = notification-worker
actions = "*"
resources = "*"
~~~

is drastically broader than:

~~~text
principal = notification-worker
actions = ["read-queued-notification", "send-email"]
resources = ["school-notifications/queue", "approved-mail-provider"]
conditions = ["production", "valid-workload-identity"]
~~~

The action and resource identifiers above are **conceptual labels, not official AWS, Azure, or GCP action names**.

### 20.2. Prefix Scoping Has Limits Too

Permitting reads across an entire bucket prefix remains overly broad if multiple tenants store files under that prefix. Align data layout, resource tags, and IAM policies so **effective access** matches business boundaries.

### 20.3. IAM Admin Rights Create Indirect Access Paths

A principal lacking direct DB read rights yet able to **create a service account with DB read access**, **edit IAM policies**, or **deploy code into a DB-privileged workload** effectively possesses indirect DB access.

Always analyze **permission escalation paths**, not just directly attached read/write actions.

### 20.4. Policy Evaluation Order Depends on the Provider

Cloud vendors layer identity policies, resource policies, organization guardrails, permission boundaries, deny policies, role assumptions, and trust conditions.

Never declare "deny always wins" or "one allow suffices" without checking **your specific cloud platform's exact evaluation semantics**.

### 20.5. Credential and Environment Separation

Keys and roles built for `development` must never modify `production`. Experimental CI builds must never read production secrets. Separating accounts, projects, roles, and environment conditions limits the blast radius of bugs or leaked test credentials.

## 21. Kubernetes: Security Contexts and NetworkPolicies Are Only Supporting Layers

Clusters running Kubernetes expose workload- and cluster-level controls.

### 21.1. Security Context Example for a Read-Only API

Illustrative manifest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lesson-reader
  namespace: learning
spec:
  replicas: 2
  selector:
    matchLabels:
      app: lesson-reader
  template:
    metadata:
      labels:
        app: lesson-reader
    spec:
      serviceAccountName: lesson-reader
      automountServiceAccountToken: false
      securityContext:
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: reader
          image: registry.example.edu/lesson-reader:v1.2.3
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
~~~

Explanation:

- `runAsNonRoot` and `runAsUser` require the image and application to run cleanly without root privileges.
- `allowPrivilegeEscalation: false` blocks certain kernel/runtime privilege-escalation mechanisms.
- `readOnlyRootFilesystem` may require an explicit **scratch volume mount** for temporary files.
- `capabilities.drop: [ALL]` strips Linux capabilities, though legitimate special needs might require explicitly adding a single capability back.
- `seccompProfile: RuntimeDefault` applies the container runtime's default syscall filter—**not an absolute guarantee against every dangerous syscall**.
- `requests/limits` guide scheduling and enforce resource ceilings, without substituting for data access controls.
- `automountServiceAccountToken: false` prevents mounting a Kubernetes API token inside a pod that never calls the Kubernetes API.

**Note:** Image tag `v1.2.3` is illustrative only; strict deployments pin image digests and verify provenance. This snippet omits Pod Security Standards, probes, secret mounts, and network policies. Never apply directly to production without verifying compatibility and versions.

### 21.2. Default-Deny `NetworkPolicy`

Restricting all ingress and egress inside namespace `learning` before punching explicit allow rules:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: learning
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

Meaning: selected pods are isolated in both directions under **NetworkPolicy semantics**. Explicit allow rules must follow for DNS, APIs, DBs, metrics, and required flows—deploying deny alone will block legitimate traffic.

### 21.3. Requires CNI Support for Enforcement

Kubernetes `NetworkPolicy` is enforced only when the cluster's CNI plugin supports it, and behaviors vary across traffic types, node networking, `hostNetwork`, and runtime versions. Always **run live connectivity tests** against the actual configuration.

### 21.4. Kubernetes RBAC Differs from Application Authorization

Kubernetes RBAC governs who calls the **Kubernetes API** (reading pods, editing deployments, viewing Secrets). It does not control which learner can view another learner's grades inside your web API.

A pod lacking RBAC permission to read Kubernetes `Secret` objects **can still read** database passwords injected as environment variables or mounted secret volumes. Audit both RBAC and injected credentials/volumes.

### 21.5. Avoid Privileged Containers and Host Mounts Unless Strictly Needed

Scrutinize configurations such as:

- `privileged: true`.
- Mounting `/var/run/docker.sock` or container-runtime admin sockets.
- Writable mounts of sensitive host directories.
- Unneeded `hostPID`, `hostNetwork`, or host device access.
- Running pods under cluster-wide cloud IAM roles.

A policy declaring "worker reads only submitted files" means little if its container mounts a host runtime socket capable of controlling sibling workloads.

## 22. CI/CD and Supply Chain: Build Accounts Must Never Hold Full Production Power

The **build/test/deploy pipeline** poses major risk because it produces and ships code directly into production.

### 22.1. Privileges to Separate

| Component | Typically Needed Privileges | Privileges to Avoid |
| --- | --- | --- |
| Pull-request test job | Read code, run sandboxed tests | Read production secrets, deploy to production |
| Build job | Read source/registry, push verified artifacts | Alter production IAM policies |
| Release / deployment job | Deploy approved artifacts to target environment | Read full learner datasets |
| Migration job | Execute targeted schema DDL in controlled window | Serve as long-lived runtime credentials |
| Signing job | Sign valid artifacts per policy | Export raw signing private keys |
| Runtime service | Call business APIs and DBs | Create cloud roles, edit CI pipelines |

### 22.2. Untrusted Pull Requests

Pipelines executing unapproved pull-request code must never receive production secrets just to run integration checks. Arbitrary PR scripts can read whatever credentials are exposed in job execution.

Separate **untrusted code** flows from high-privilege deployment pipelines; restrict triggers, approvers, environments, and token scopes.

### 22.3. Artifact Provenance

Track and verify:

- Which commit/source produced the build?
- Which job/identity built the artifact?
- Which dependencies and base images were included?
- Was the artifact tampered with post-build?
- Who and what conditions approved deployment?

Use artifact signing, digest pinning, provenance attestations, dependency review, and verification policies. Keep in mind that a **validly signed artifact** proves provenance/integrity within verification scope—not that its code is bug-free.

### 22.4. Deploy Permission Is Powerful Indirect Access

A principal holding only `deploy:update` on the progress API still poses major risk: swapping the container image lets new code wield the **progress API's runtime permissions** (including DB access).

Therefore treat deployment/config edits, runtime secret reads, and release approvals as **privilege escalation paths**.

### 22.5. Separate Fault Domains Between Test and Production

Never let test jobs write to production databases. Isolating environments, DB roles, encryption keys, networks, service identities, and synthetic fixtures ensures test bugs cannot corrupt real customer data.

## 23. Resource Isolation: CPU, RAM, Queues, Connections, and Quotas

Data least privilege alone cannot stop one service from starving shared infrastructure unless resource bounds exist.

### 23.1. One Slow Dependency Can Cascade Cluster-Wide

~~~text
Notification provider slows down
              |
              v
Notification worker holds 100 DB connections
              |
              v
Shared DB connection pool drains empty
              |
              v
Progress API times out
              |
              v
Learners cannot save progress
~~~

Even with zero access to grade tables, the email worker still creates an **availability blast radius** through shared resource exhaustion.

### 23.2. Bounded Queues

Queues should enforce explicit caps on:

- Maximum queued jobs.
- Maximum payload bytes.
- Job TTL / retention limits.
- Maximum retry counts.
- Concurrent consumer/worker counts.
- Dead-letter queue capacity.

Unbounded queues let producers build backlogs exceeding RAM or disk, driving latency up across every task.

### 23.3. Bulkhead Isolation

**Bulkheads** partition capacity across workloads:

~~~text
Global DB limit = 100 connections
   |
   +-- Progress API: 50 (dedicated cap)
   +-- Grading jobs: 25
   +-- Notification: 10
   +-- Headroom / ops / other: 15
~~~

These figures illustrate total budget allocation. Real designs must sum connections across **every instance**, poolers, DB overhead, and burst patterns; static partitions can leave idle capacity, while dynamic fairness adds complexity.

### 23.4. Rate Limits vs. Concurrency Limits

- **Rate limit:** maximum requests accepted per unit time (e.g., 20 req/sec).
- **Concurrency limit:** maximum requests executing simultaneously (e.g., 5 in flight).
- **Queue limit:** maximum buffered requests waiting to run (e.g., 50 jobs).

These three controls protect different dimensions. A rate limit alone cannot bound memory if each accepted task runs for minutes.

### 23.5. `cgroups` and Quotas Do Not Guarantee Latency

A container hitting its memory limit may be killed; hitting CPU limits throttles execution. Quotas protect neighbors from runaway consumption—they are **not performance accelerators** and cannot guarantee tail latency under overload.

### 23.6. Per-Tenant Quotas

If `school-A` sends 100× normal traffic, `school-B` should not lose progress-saving availability by default. Enforce per-tenant quotas, fair queuing, tenant-scoped pools, DB partitioning, and explicit overload policies matching SLAs.

## 24. Blast Radius: Defining Potential Damage Scope

**Blast radius** is the set of objects, data, systems, or functions that can be harmed by **a bug, leaked credential, misdeployment, or unauthorized action**.

### 24.1. Set-Based Representation

Let:

- `R(c)`: the set of resources credential `c` can reach directly or indirectly under policy.
- `D(r)`: the data or capabilities depending on resource `r`.
- `B(c)`: the potential blast radius if `c` is abused within the chosen model.

Intuitively:

\[
B(c)\subseteq\bigcup_{r\in R(c)} D(r)
\]

accounting only for modeled impact paths. In reality, zero-day bugs, unmodeled dependencies, or escalation edges can expand `R` beyond predictions. This formula is **conceptual—never a cryptographic or probabilistic guarantee**.

### 24.2. Example Partitioning 100,000 Records

Consider 10 tenants with 10,000 grade records each:

- A service account authorized across **all tenants** has a direct exposure ceiling of 100,000 records.
- If dedicated per-tenant workers hold read rights to **one tenant** and boundaries hold, direct exposure drops to 10,000 records.

**This reflects a permissions upper bound**, not proof of actual records exposed or immunity against cross-tenant bugs or escalation paths. Separating accounts helps only if identity, KMS, DB, network, and policies truly enforce the split.

### 24.3. Blast Radius Is Not Measured Solely in Bytes

A certificate signing key occupies mere dozens of bytes yet enables **forging unlimited trusted certificates** if exposed. Severity depends on **authority and downstream trust impact**, not byte size alone.

### 24.4. Four Evaluation Dimensions

| Dimension | Core Question | Example |
| --- | --- | --- |
| Data | How many records or tenants are exposed? | All profiles vs. assigned class only |
| Control plane | Whose state, code, or permissions can be altered? | Update one score vs. modify IAM roles |
| Availability | Which capabilities break under fault/overload? | Email worker exhausting shared DB pool |
| Time | How long does exposure or failure persist? | 5-minute token vs. 5-year static key |

### 24.5. Reduce Risk Without Fabricating Probabilities

Adding replicas or shrinking privileges reduces impact in specific scenarios, yet never multiply probabilities as independent events when **common-mode failures** exist.

Sound assessments document **threat scenario, assumed controls, asset impact, and uncertainty**. Never declare "90% risk reduction" solely because one role lists 90% fewer resources.

## 25. Attack Paths and Privilege Escalation: Check Indirect Authority

A naive audit might inspect:

~~~text
notification-worker: NO direct grade_db:SELECT
~~~

and conclude the worker cannot read grades. Yet if that worker can **edit the deployment of `grade-api`**, it can swap in code running under `grade-api`'s DB-privileged identity depending on cluster policies.

### 25.1. Graph-Based Analysis

~~~text
Attacker controls notification-worker
          |
          v
Can modify grade-api CI / deployment?
          |
          v
Modified code executes as grade-api identity
          |
          v
grade-api reads DB/KMS under runtime rights
          |
          v
Sensitive data may be exposed
~~~

This illustrates an **indirect privilege path**: deploy rights, config edits, and role assumptions frequently wield greater effective power than direct read permissions.

### 25.2. Path Classes to Audit

- Authority to grant roles or edit policies for oneself or other workloads.
- Authority to alter code or container images running with high-value secrets.
- Access to secrets leaked via CI logs, diagnostics, or config stores.
- Permission to mount sensitive host sockets or host paths.
- Ability to enqueue work targeting higher-privilege workers without validation.
- Broad KMS `Sign` or `Decrypt` rights lacking business constraints.
- Ability to forge tenant claims trusted blindly by downstream PEPs.
- Permission to disable or tamper with audit logs.
- Ability to mint long-lived keys from short-lived credentials.

### 25.3. Boundaries to Preserve

No single subject should complete the entire chain **"grant privilege → approve → execute → erase audit"** on sensitive operations.

Enforce separation of duties, peer approvals, short-lived credentials, append-only/protected audit trails, policy-as-code tests, and permission boundaries.

### 25.4. Escalation Is Only One Failure Mode

Even with zero escalation paths, compromising a principal holding legitimate privileges still permits **abuse of its granted authority** (e.g., exfiltrating records within scope). That is why PoLP, quotas/rate limits, and monitoring remain indispensable together.

## 26. Defense in Depth: Layers Must Have Independent Assumptions

Layered architecture example:

~~~text
Internet
   |
   v
Gateway / WAF / Rate limit
   |
   v
Authentication and authorization
   |
   v
Workload identity + NetworkPolicy
   |
   v
Container/VM sandbox + OS permissions
   |
   v
DB roles + RLS / constraints
   |
   v
KMS / IAM / key policy + audit
   |
   v
Backups/restore and incident response
~~~

### 26.1. What Still Holds When One Layer Fails?

- API skips tenant check → RLS can still block reads if runtime role and session identity remain trustworthy.
- DB credential leaks → network policies limit which hosts can connect while revocation executes.
- Container is compromised → OS isolation, narrow secret mounts, and KMS IAM constrain damage.
- Email worker stalls → bulkheads and quotas shield the progress API.
- Operator accidentally deletes valid rows → protected backups and audit trails support recovery.

### 26.2. Repeated Checks Are Not Always Independent Layers

If both the API and DB RLS rely blindly on the same client-supplied `tenant_id`, spoofing that field bypasses **both layers simultaneously**. True defense in depth examines **trust anchors and shared failure modes**.

### 26.3. Encryption Does Not Replace Least Privilege

A worker authorized to call KMS decrypt across all rows can read every record in plaintext despite DB encryption at rest. Overbroad privilege merely shifted from column `SELECT` to key decryption.

### 26.4. Never Make Layering Unusable

When nobody can tell which role grants what, debugging breaks down and operators fall back to broad `root`/admin workarounds. Keep policies **inspectable, owned, tested, and cleanly maintainable**. Effective security stays operable for legitimate users.

## 27. Identity Lifecycle: Joiners, Movers, and Leavers

PoLP requires continuous upkeep; privileges justified yesterday often turn excessive today.

### 27.1. Joiner

When onboarding a new staff member or learner:

- Provision a dedicated individual identity.
- Assign minimal default roles aligned to initial duties.
- Require MFA for sensitive actions.
- Grant resources strictly by enrollment or assignment, never "grant everything for convenience."
- Record owner, justification, and provisioning system.

### 27.2. Mover

When a teacher moves from class A to class B:

1. Add scoped access for class B.
2. Revoke class A access if duties ended.
3. Update or expire existing sessions/tokens per revocation SLA.
4. Review prior downloads or explicit share grants.

**Granting new roles while forgetting to revoke old ones** drives steady **privilege creep**.

### 27.3. Leaver

When a user or employee departs:

- Disable the identity promptly per policy.
- Revoke active sessions, tokens, credentials, and personal service keys.
- Reassign ownership of operational resources.
- Preserve audit logs and data per retention requirements.
- Audit indirect access, shared groups, and public share links.

### 27.4. Shared Accounts Destroy Accountability

If multiple operators share one `admin` login, audits cannot attribute actions. Use individual identities, temporary elevation, and centralized auditing; isolate break-glass accounts under strict governance.

### 27.5. Periodic Access Reviews

Audit regularly:

- Which roles remain unused?
- Which stale credentials still work?
- Which principals retain wildcards or broad role assumptions?
- Are any service accounts shared across staging and production?
- Did temporary grants expire properly?
- Did policy updates widen inherited effective permissions?

Audit **effective permissions and usage logs**, not solely role labels.

## 28. Observability: Detect Privilege Abuse Early

Tightly scoped privileges help when breached, yet observability is vital to detect anomalies and respond fast.

### 28.1. Signals Worth Monitoring

| Category | Examples |
| --- | --- |
| AuthN | Repeated login failures, expired tokens, unexpected MFA prompts |
| AuthZ | `DENY` spikes grouped by action, resource, or tenant |
| Data access | Unusual bulk exports or high row-return counts |
| IAM | Role changes, admin grants, newly minted credentials |
| KMS | Unusual unwrap, decrypt, or sign volume per key/workload |
| Network | Services calling endpoints outside baseline allowlists |
| Deployment | Image or config changes outside approved CI pipelines |
| Workload | Privileged containers, new host mounts, raised capabilities |
| Availability | Queue backlog age, DB pool saturation, CPU/memory throttling |
| Audit integrity | Disabled log agents, changed retention, event gaps |

### 28.2. What Should Audit Logs Record?

An authorization decision record might log:

~~~json
{
  "request_id": "req-123",
  "principal_id": "teacher-42",
  "action": "grade:update",
  "resource_type": "course_offering",
  "resource_id": "offering-7",
  "tenant_id": "school-A",
  "decision": "DENY",
  "policy_version": "v9",
  "reason_code": "NOT_ASSIGNED"
}
~~~

**Never log** tokens, passwords, private keys, or full submission payloads unnecessarily. Even identifiers may carry privacy sensitivity, demanding strict log retention and read controls.

### 28.3. Rising Deny Rates Are Not Always Attacks

A bad rollout missing an expected role can generate thousands of `DENY` events just like resource-ID enumeration can. Correlate logs with deployment events, traffic patterns, and caller context before jumping to conclusions.

### 28.4. Audit Rarely Used High-Privilege Grants Too

A role holding an unused `DELETE ALL` grant is not safe simply because zero alerts fired. Access reviews uncover excessive dormant privileges **before** attackers reach them.

### 28.5. Audit Trails Must Resist Tampering by Monitored Subjects

If an admin or worker can alter or delete logs recording its own activity, investigations lose trustworthiness. Isolate audit pipelines, enforce append-only storage policies, and separate administrative ownership.

## 29. Incident Response: Contain, Revoke, Recover, and Reconcile

Consider an incident where the notification worker's credential leaks.

### 29.1. Contain Before Spread

Playbook actions commonly include:

1. Identify the exposed credential/identity and its effective scope.
2. Disable or revoke the affected credential.
3. Isolate the workload or tighten egress controls.
4. Preserve forensic logs and evidence per investigation procedures.
5. Audit which APIs, secrets, and resources the principal accessed.
6. Rotate impacted credentials and restore legitimate traffic safely.

Exact steps depend on severity; never wipe logs or blindly "reboot all servers" before preserving evidence and assessing scope.

### 29.2. Credential Leakage Differs from Running Exploits

A leaked secret can be replayed from external hosts—not solely inside the running pod. Restarting a container **does not invalidate a valid secret** still accepted by DB, KMS, or external APIs.

### 29.3. Base Impact Assessment on Effective Rights and Evidence

Verify:

- Which objects could the credential read or modify?
- Could it grant itself extra roles?
- Which network targets were reachable?
- Do logs show unusual exports or decrypts?
- Was any key shared across tenants?
- Is there evidence of unauthorized reads or writes?

Never assume "only one pod failed, so only one record leaked" if that pod held broad credentials.

### 29.4. Restore Services Without Restoring Overbroad Privileges

After rotating keys and tightening policies, bring services back under **verified scoped identities and permissions**—never restore wildcard admin access merely to speed recovery.

### 29.5. Post-Incident Lessons

Review:

- Why did excess privileges exist?
- Why were lateral movement paths open?
- Which isolation layers failed in practice?
- Could tenant-scoped keys, roles, or quotas further limit blast radius?
- How fast were detection, revocation, and recovery?
- What automated test would have caught this before production?

## 30. Policy as Code: Review, Test, and Govern Changes

**Policy as code** turns permission rules into version-controlled, peer-reviewed, testable configuration rather than ad-hoc console clicks.

### 30.1. Example Workflow

~~~text
Business requirement
        |
        v
Policy draft (peer review)
        |
        v
Positive & negative tests
        |
        v
Approved change
        |
        v
Controlled rollout
        |
        v
Observe DENY/ALLOW & error metrics
        |
        v
Reconcile actual vs. intended permissions
~~~

### 30.2. What Should Be Tested?

- Student A reads own progress → `ALLOW`.
- Student A reads Student B's progress → `DENY`.
- Teacher T reads grades for assigned class → `ALLOW`.
- Teacher T updates grades for unassigned class → `DENY`.
- Email worker calls KMS sign → `DENY`.
- Grading worker runs DDL queries → `DENY`.
- Expired token → `DENY`.
- Principal missing trustworthy tenant context → `DENY`.
- Retired service version → `DENY`.
- Tenant exceeding quota → throttled/rejected per policy without starving peer tenants.

### 30.3. Never Test Only the Happy Path

Many suites verify only that authorized users succeed; **PoLP requires proving unauthorized actions fail**. Negative tests must be mandatory in authorization reviews.

### 30.4. Effective Permissions and Configuration Drift

Clean policy files in Git do not guarantee production matches: manual role grants, stale secrets, resource policies, or group inheritance may introduce drift.

Continuously verify **deployed policies**, role memberships, IAM trust edges, and actual runtime access, turning drift alerts into actionable remediation.

### 30.5. Test Under Runtime Identities, Never Superuser

Running DB integration tests as superuser bypasses RLS and column grants, yielding false greens. Execute tests using **production-matching runtime roles**, alongside explicit verification for table-owner and `BYPASSRLS` edge cases.

### 30.6. Use Telemetry Carefully—Do Not Strip Necessary Safety Roles Blindly

Access logs help highlight unused permissions, yet emergency recovery or backup privileges intentionally run rarely. Verify **business continuity requirements, operational cycles, and emergency procedures** before deleting infrequent grants.

## 31. End-to-End Design Case Study: Multi-Tenant Learning Platform with Grading Workers

Suppose a platform serves two tenants, `school-A` and `school-B`, each with independent learners, teachers, courses, submissions, and grades. Learners submit arbitrary code for automated grading, alongside email notifications and certificate signing.

### 31.1. Security Invariants

1. Learners read/write strictly their own authorized items.
2. Teachers grade and update marks only in assigned classes.
3. Grading workers receive only assigned job inputs and return scores via a narrow API.
4. Learner-submitted code is **untrusted code** and holds zero DB/KMS credentials.
5. Email workers cannot dump full grade tables or sign certificates.
6. Signing workers only sign policy-validated records.
7. `school-A` cannot access `school-B` data.
8. Traffic spikes from one tenant cannot exhaust shared system quotas.
9. Production grade modifications and signing operations require policy-governed audit/approvals.
10. Compromising any single worker yields no cluster-admin control.

### 31.2. Architectural Boundaries

~~~text
                           Internet
                               |
                         [TLS Gateway]
                               |
                         [AuthN / AuthZ]
                               |
                +--------------+--------------+
                |                             |
         [Lesson API]                    [Grade API]
          lesson role                    grade role
                |                             |
          [Lesson DB]                    [Grade DB]
                                            |
                               RLS/constraints/audit
                                            ^
                                            |
                                   [Result Intake API]
                                            ^
                                            |
                                    [Grader Orchestrator]
                                            ^
                                            |
                                    [Sandbox / microVM]
                                     untrusted code
                                     NO DB or KMS secret

        [Notification Worker] ----------> [Mail provider]
        [Certificate Worker] -----------> [KMS signing key]
~~~

This diagram is a conceptual blueprint: actual safety must be verified via policies, runtime isolation, credentials, network enforcement, and testing. Merely labeling a component "sandbox" never makes untrusted code safe.

### 31.3. Separating Runner and Orchestrator

Learners may submit infinite loops, huge temporary files, or unauthorized network probes. Separate responsibilities:

- **Trusted orchestrator:** validates jobs, schedules runs, enforces wall-time limits.
- **Runner:** executes bounded inputs inside threat-model-appropriate isolation with zero sensitive secrets.
- **Result intake:** verifies job ID, schema, output size, and bounds.
- **Grade service:** validates workflow transitions and commits scores transactionally with audit logs.

Give the runner strictly the **assigned submission** and needed test fixtures—never host sockets, DB passwords, cross-tenant data, or open network egress.

### 31.4. Applied Access Matrix

| Principal | Task-Scoped Allowed Actions | Explicitly Disallowed |
| --- | --- | --- |
| Student A | Read/submit own work in `school-A` | Read `school-B`, edit grades |
| Teacher A | Grade assigned classes in `school-A` | Edit unassigned classes |
| Lesson API | Read published tenant content | Read private signing keys |
| Grade API | Update validated grades with audit | Administer IAM policies |
| Grader orchestrator | Dispatch jobs and validate results | Alter platform access policies |
| Runner | Run bounded code in isolated sandbox | DB, KMS, or host socket access |
| Notification | Read mail queue items, call mail provider | Read grade tables |
| Certificate worker | Request valid signatures via KMS | Export private signing key |
| Migration job | Run approved release DDL | Serve as long-lived runtime login |
| Auditor | Read scoped audit records | Edit or delete audit trails |

### 31.5. Lifecycle of One Grading Job

1. Client uploads over TLS; API authenticates learner.
2. API checks authorization, class enrollment, and submission deadline.
3. Submission saves keyed by verified tenant ID and business key.
4. Orchestrator pulls only authorized queued jobs.
5. Runner executes isolated from DB/KMS with solely its assigned working files.
6. CPU, RAM, wall time, processes, output bytes, and network are tightly capped.
7. Result intake never blindly trusts runner fields; verifies job/identity/tenant ownership.
8. Grade API validates state transitions before committing marks.
9. DB roles and RLS constrain rows/columns and record audit entries.
10. Notification receives minimal payload needed for delivery, avoiding excess plaintext.

### 31.6. Scenario: Compromised Runner

Design goals ensure malicious code finds **zero** DB/KMS secrets, sees no sibling tenant volumes, cannot reach internal admin/DB ports, and hits resource ceilings. Reported scores still undergo strict intake validation—infrastructure sandboxing **never proves grading logic accuracy**.

### 31.7. Scenario: Leaked Email Token

If the notification token can solely read the mail queue and invoke the mail provider, impact stays bounded by queue scope, tenant metadata, and rate quotas. Revoke/rotate the token, inspect dispatch logs, and keep unrelated APIs running.

Still investigate which email payloads the worker might have accessed—never claim "zero impact" purely from a narrow role.

### 31.8. Scenario: Tampered Tenant ID in Request

A `school-A` learner calls `GET /schools/school-B/students/101/grades`. The API rejects it as unauthorized. RLS adds backup enforcement using verified server-side tenant context—never client-supplied URL or JSON tenant IDs.

### 31.9. Scenario: Tenant Overload Spike

If one school floods submissions, backlog queues and shared DB/CPU resources risk starvation. Enforce per-tenant quotas, priorities, queue caps, bounded retries, per-service bulkheads, and clear throttling/backoff responses to shield other schools.

### 31.10. Scenario: Emergency Production Grade Fix

Workflow: open ticket detailing record and justification, require two authorized reviewers, grant JIT elevation, execute transactional update via the grade service with full audit logging, and auto-revoke access. Monitor and review every break-glass event afterward.

### 31.11. Metrics

- `authz_denied_total` by action and tenant.
- `privileged_role_grants_total`.
- `kms_sign_calls_total` by workload.
- `sandbox_limit_exceeded_total`.
- `queue_oldest_age_seconds`.
- `tenant_rate_limited_total`.
- `db_pool_wait_seconds`.
- `policy_drift_detected_total`.
- `revocation_propagation_delay_seconds`.

Never place private keys, tokens, submissions, or raw grades into metric labels or logs; telemetry itself can leak data.

### 31.12. Success Criteria

Verification proves blast-radius controls work when **live tests demonstrate**:

- Runner cannot connect to DB or host sockets.
- Email worker cannot query grades or invoke KMS signing keys.
- Cross-tenant API requests fail across every endpoint.
- RLS runs and blocks cleanly under the real runtime DB role without owner/`BYPASSRLS` skips.
- A stalled email worker cannot drain the progress API's DB pool.
- Emergency grants expire promptly with independent audit records.

## 32. Testing Matrix: Access, Isolation, and Partial Failure

### 32.1. Positive and Negative Access Cases

| ID | Scenario | Expected |
| --- | --- | --- |
| A1 | Student A reads own progress | `ALLOW` |
| A2 | Student A edits own grade | `DENY` |
| A3 | Student A reads Student B's progress | `DENY` |
| A4 | Teacher A reads assigned class grades | `ALLOW` |
| A5 | Teacher A edits unassigned class grades | `DENY` |
| A6 | Notification worker reads full `grades` table | `DENY` |
| A7 | Notification worker calls mail provider within quota | `ALLOW` |
| A8 | Certificate signer signs approved payload with scoped key | `ALLOW` |
| A9 | Certificate signer exports private key | `DENY` |
| A10 | Runtime API executes `DROP TABLE` | `DENY` |
| A11 | Migration role executes DDL inside approved window | `ALLOW` |
| A12 | Expired or wrong-audience token | `DENY` |
| A13 | Expired Support JIT grant attempts grade edit | `DENY` |
| A14 | Learner spoofs `tenant_id` of another school | `DENY` |

### 32.2. Isolation and Quota Cases

| ID | Scenario | Expected |
| --- | --- | --- |
| I1 | Runner tries reading unmounted secret | Access denied / absent |
| I2 | Runner attempts unauthorized internal DB connection | Network policy enforces `DENY` |
| I3 | Runner requests dropped capability | Denied by runtime |
| I4 | Runner exceeds memory limit | Capped/killed per policy |
| I5 | Runner generates unbounded output | Output/deadline quotas halt execution |
| I6 | Persistent email queue backlog | Backpressure and queue caps hold |
| I7 | Tenant sustains quota overrun | Other tenants preserve allocated capacity per policy |
| I8 | Secret rotation during live traffic | Old credential revoked within SLA |
| I9 | Policy engine unresponsive | Sensitive actions do not fail open |
| I10 | Audit storage failure | Behavior satisfies audit policy without silent bypass |

### 32.3. Indirect Privilege Paths

Explicitly test paths that **lack direct data reads yet control tools that hold them**:

- Can service A modify deployment specs of higher-privileged service B?
- Can any role assume or assign itself a stronger role?
- Can untrusted PR CI jobs read production secrets?
- Can pods mount container-runtime sockets or host paths?
- Can any principal delete audit records of its own actions?
- Can one actor propose, approve, and execute the same grade override?

### 32.4. Database Verification Steps

1. Connect using the actual runtime role—never superuser—when testing RLS.
2. Query allowed tables and confirm expected rows/columns.
3. Query disallowed tables and verify `DENY`.
4. Test across `school-A` and `school-B`, attempting tenant-ID tampering.
5. Verify session tenant context does not leak across connection-pool reuses.
6. Confirm table owners, `BYPASSRLS`, views, and `SECURITY DEFINER` routines do not defeat policies.
7. Test writes, DDL restrictions, transactions, and parameterized queries.
8. Verify behavior when session context or policy engine values are missing.

### 32.5. Revocation and Fault Injection

- Revoke teacher assignment mid-request; observe consistency guarantees match design.
- Change user role while an old JWT remains alive; test expiry and revocation propagation.
- Simulate leaked credential; rotate and verify stale vs. fresh connections.
- Take KMS offline; verify services never silently fall back to writing unencrypted plaintext.
- Expire TLS certificates; verify clients fail closed instead of skipping verification.
- Inject massive burst from one tenant; confirm DB pools and queues isolate impact.
- Simulate network partition; verify systems do not auto-escalate privileges to "self-heal."
- Execute backup restore; verify keys, permissions, consistency, and audits match procedure.

### 32.6. Interpreting Test Results Accurately

Returning HTTP 403 **proves nothing** if the same sensitive payload leaks into logs or unprotected backups. A `NetworkPolicy` blocking DB ports **fails** if a container mounts a full DB dump volume. Missing direct IAM permissions **means little** if a role can overwrite the image of a DB-privileged workload.

Test **all effective paths to sensitive assets**, not single endpoints or isolated YAML files.

## 33. Practice Exercises with Answers and Explanations

These exercises assume the multi-tenant learning platform described above. Each solution states the **defensive design principle**, not a command meant to run verbatim in production.

### Exercise 1. What Is Least Privilege?

**Prompt:** An email worker only calls the mail-delivery API. Does it need read access to all grade tables and access to the certificate signing key?

**Solution:** **No.** PoLP matches privileges to duties. The worker needs access only to queued notification templates/messages and the mail provider—never the grades DB or KMS signing key. Unneeded rights expand the blast radius if compromised.

### Exercise 2. Does Authentication Replace Authorization?

**Prompt:** Learner A logs in successfully with MFA. Does A automatically gain permission to read everyone's submissions?

**Solution:** **No.** MFA/AuthN proves who A is; **AuthZ** checks whether A may read that specific object. Stronger login authentication never substitutes for resource authorization.

### Exercise 3. Four Elements of an Access Decision

**Prompt:** Identify subject, object, action, and context for "teacher T edits the grade of submission S in class L at `school-A` during the grading window."

**Solution:** Subject = teacher T; object = submission/grade S; action = `grade:update`; context = tenant `school-A`, class L, T's teaching assignment, and open grading-window state. Missing context grants overly broad access.

### Exercise 4. Can Read-Only Permissions Still Cause Severe Harm?

**Prompt:** A role holds `SELECT` across the entire grades DB. Can it be considered safe simply because it cannot modify records?

**Solution:** No. It carries a **huge read blast radius** capable of leaking personal data. Read-only describes the action, not whether the data scope is suitably restricted.

### Exercise 5. Deny by Default

**Prompt:** A new API launches without any explicit rules mentioning role `student`. Under deny by default, what should the API do?

**Solution:** **Deny** requests until an explicit `ALLOW` rule authorizes them, ensuring new resources never open unintentionally due to omitted policies.

### Exercise 6. RBAC

**Prompt:** Thirty teachers share the duty of viewing grades in their assigned classes. How does RBAC help manage this?

**Solution:** Attach baseline permissions to one **`teacher` role** rather than maintaining 30 manual permission sets. Rules must still scope access by **assigned class and tenant** via attributes or relationships so teachers cannot read unrelated classes.

### Exercise 7. ABAC

**Prompt:** An access rule evaluates `teacher.tenant_id == grade.tenant_id`, `is_assigned`, and `grading_open`. Which model does this closely reflect?

**Solution:** **ABAC**, as decisions depend on subject, resource, and context attributes. Attribute sources must be protected so clients cannot forge attribute values.

### Exercise 8. ReBAC

**Prompt:** Reading grades depends on the graph edge "T teaches class L." Which model is this?

**Solution:** **Relationship-Based Access Control (ReBAC)**. Authority derives from explicit relationships; when T leaves class L, relationship updates and revocation must sync cleanly.

### Exercise 9. Capabilities

**Prompt:** An unforgeable token link allows downloading specifically `submission-123` for 5 minutes. What concept does this resemble, and what risk remains?

**Solution:** A scoped, time-bounded **capability**. If that bearer token leaks within those 5 minutes, anyone holding it can exercise its rights; protect delivery channels, expiry, audience, and revocation.

### Exercise 10. DAC vs. MAC

**Prompt:** A file owner shares a file with colleagues at their discretion, while the OS enforces mandatory rules blocking processes from opening sensitive paths. Which part is DAC and which is MAC?

**Solution:** Owner-initiated sharing reflects **DAC**; mandatory system-enforced access restrictions reflect **MAC**. Do not confuse this MAC with cryptographic message authentication codes.

### Exercise 11. Separation of Duties

**Prompt:** A teacher can propose, self-approve, apply grade changes, and delete audit entries. Why is this hazardous?

**Solution:** One actor controls the entire chain: request, approval, execution, and log erasure. Enforce **separation of duties**, protect audit integrity, and require independent approval and attribution.

### Exercise 12. JIT

**Prompt:** An operator needs admin access only 20 minutes a month. Are permanent standing admin rights necessary?

**Solution:** Typically **no**. Grant scoped **Just-in-Time** elevation inside an approved window with automatic expiration, auditing, and post-use review.

### Exercise 13. Role Revocation and Active Tokens

**Prompt:** Teacher T's role is revoked in the DB while a signed JWT remains valid for 1 hour. Will every API immediately reject T?

**Solution:** Not necessarily. Depending on PEPs and token validation, claims inside live tokens may stay trusted until expiry unless revocation lists or introspection run. Define a **revocation SLA**, short TTLs, and cache invalidation.

### Exercise 14. File Mode `0600`

**Prompt:** A key file has POSIX permissions `0600`. Who receives access under owner/group/other bits?

**Solution:** Owner gets **read/write**; group and other get none via mode bits. Remember to account for ACLs, root/capabilities, mounts, backups, and runtime process identities—`0600` alone cannot stop every read path.

### Exercise 15. `chmod 777`

**Prompt:** A service fails with permission denied writing to a directory. Should you set `chmod 777` to resolve it quickly?

**Solution:** No. Diagnose UID/GID, ownership, mounts, and ACLs cleanly. `777` opens read/write/execute broadly to unrelated users/processes, risking tampering or planted files.

### Exercise 16. `cgroups` and `seccomp`

**Prompt:** A container enforces a 256 MiB memory limit. Does that automatically stop it from calling dangerous syscalls?

**Solution:** **No.** `cgroups` constrain resource consumption; **`seccomp`** and security policies filter system calls. They solve distinct problems.

### Exercise 17. Containers vs. VMs

**Prompt:** Do two containers on one Linux host typically share a kernel, and does that affect isolation?

**Solution:** **Yes**, standard Linux containers share the host kernel, whereas VMs typically isolate guest kernels atop a hypervisor. Choose isolation boundaries matching risk—especially when running untrusted code.

### Exercise 18. Untrusted Code Runners

**Prompt:** A grading worker executes learner code. Should it mount the directory containing DB passwords "for convenience"?

**Solution:** No. Keep runners free of DB/KMS credentials; run inside a strong threat-appropriate sandbox with tight input/output contracts, CPU/RAM/time/network/filesystem caps, and a trusted intake service.

### Exercise 19. Read-Only Root Filesystem

**Prompt:** A container sets `readOnlyRootFilesystem: true` while holding a cloud credential able to read every storage bucket. Does this satisfy PoLP?

**Solution:** No. Read-only root storage limits local file tampering yet does nothing to prevent remote data exfiltration using overbroad credentials.

### Exercise 20. Network Egress

**Prompt:** An API only queries one database yet has unrestricted outbound internet and internal network access. Why restrict egress?

**Solution:** Compromised code can reach unauthorized internal admin panels or exfiltrate data externally. **Egress allowlists and segmentation** curb lateral movement and exfiltration paths.

### Exercise 21. TLS and Authorization

**Prompt:** Two services communicate over valid mTLS. Must service A still be checked before reading tenant B's data?

**Solution:** **Yes.** mTLS authenticates transport peers, not object-level rights. Enforce application, IAM, and DB authorization explicitly.

### Exercise 22. Workload Identity

**Prompt:** Three services share one admin API key. If one service gets compromised, what breaks during revocation?

**Solution:** Shared keys defeat isolation: revoking breaks all three services, while keeping it active leaves attackers privileged. Assign **per-service identities**, short-lived tokens, and narrow roles.

### Exercise 23. Token Audience

**Prompt:** An access token minted for the notification API is sent to the grades API. Should the grades API accept it just because its cryptographic signature verifies?

**Solution:** **No.** Check `issuer`, `audience`, scopes, expiry, and domain checks at the grades API. Valid signature alone does not authorize cross-service token replay.

### Exercise 24. PostgreSQL `GRANT`

**Prompt:** Does `GRANT SELECT (student_id, final_score) ON learning.grade_reports TO report_reader` automatically filter rows belonging to `school-A`?

**Solution:** **No.** That controls **column** access; enforcing tenant row boundaries requires RLS, scoped views, or mandatory query predicates.

### Exercise 25. RLS and Table Owners

**Prompt:** You test an RLS policy while logged in as the table owner and observe rows from all tenants. Does that prove RLS fails for runtime roles?

**Solution:** Not automatically. Table owners in PostgreSQL normally bypass RLS unless `FORCE ROW LEVEL SECURITY` is active. Always test **with actual runtime roles**, never superuser or `BYPASSRLS`.

### Exercise 26. RLS Using Arbitrary Session Settings

**Prompt:** An RLS policy reads `current_setting('app.tenant_id')`, while the API executes arbitrary caller-supplied SQL under that connection role. Is this a trustworthy tenant boundary?

**Solution:** **No.** Callers able to execute arbitrary SQL under that role can overwrite the session setting. Keep SQL strictly controlled/parameterized, derive tenant context from verified identities, isolate DB roles, and never use an unprotected GUC as a security anchor.

### Exercise 27. IDOR/BOLA

**Prompt:** Student 101 changes `/students/101/grades` to `/students/102/grades` and reads another student's marks. Name this flaw.

**Solution:** **Broken Object-Level Authorization / IDOR**: the server checks route IDs without verifying subject ownership/authority over the target record. Enforce object, tenant, and relationship checks.

### Exercise 28. TOCTOU

**Prompt:** Teacher T held class access when checked, yet had the assignment revoked before the write committed. Why do transactions and versioning matter?

**Solution:** State shifted between **time of check** and **time of use**. Use transactions, locks, version checks, or revalidation aligned to revocation requirements so stale checks never authorize writes.

### Exercise 29. KMS Permissions

**Prompt:** A certificate worker needs digital signatures without ever reading raw private key bytes. Should it get key-export rights or policy-scoped `Sign` rights?

**Solution:** Grant strictly **`Sign` permission** on the designated KMS/HSM key, paired with payload validation, quotas, auditing, and usage policies so compromised callers cannot abuse signing freely.

### Exercise 30. KEK and DEK

**Prompt:** `school-A`'s DEK leaks, while `school-B` uses a separate DEK unreachable from A. What can be concluded?

**Solution:** Direct decryption exposure under the leaked key stays scoped to data encrypted by `school-A`'s DEK under stated assumptions. Never claim absolute immunity for `school-B` without ruling out escalation, shared KEK compromise, or parallel flaws.

### Exercise 31. Multi-Tenant Filtering

**Prompt:** A shared `grades` table includes `tenant_id`, and the API filters using the `tenant_id` supplied in the client request body. Is this safe?

**Solution:** No. Clients can forge another school's `tenant_id`. Derive tenant context from verified authentication/assignments, verify resource ownership, and reinforce via DB policies.

### Exercise 32. Kubernetes Tokens

**Prompt:** A web pod never calls the Kubernetes API. Why set `automountServiceAccountToken: false`?

**Solution:** Eliminates unnecessary Kubernetes API credentials if the pod is compromised, though you must still secure DB secrets, cloud IAM, networks, and mounts.

### Exercise 33. Kubernetes `NetworkPolicy`

**Prompt:** You apply a default-deny egress `NetworkPolicy`, yet the cluster CNI plugin does not implement `NetworkPolicy`. Is traffic guaranteed blocked?

**Solution:** **No.** Policy enforcement requires a supporting CNI plugin and runtime verification via live traffic tests. YAML alone gives zero runtime assurance without enforcement.

### Exercise 34. CI/CD Privileges

**Prompt:** An unapproved PR triggers unit tests. Should that job access production DB passwords or production deploy credentials?

**Solution:** No. Keep untrusted PR workflows completely isolated from production secrets and deploy privileges, gating builds/deploys behind approvals and strict job scopes.

### Exercise 35. Indirect Privileges

**Prompt:** The notification role lacks DB `SELECT` rights yet can update the container image of the grade API, which holds DB `SELECT` access. Can notification still jeopardize the DB?

**Solution:** Yes. Code/image deployment authority creates an **indirect escalation path**. Audit effective access graphs, not solely direct DB grants.

### Exercise 36. Rate vs. Concurrency Limits

**Prompt:** Does a 30 req/sec rate limit cap simultaneous in-flight requests at 30 when each request takes 10 seconds?

**Solution:** **No.** In 10 seconds at 30 req/sec, up to ~300 concurrent requests accumulate in flight. Enforce explicit concurrency limits, bounded queues, deadlines, and retry controls.

### Exercise 37. Record-Count Blast Radius

**Prompt:** Across 10 tenants of 10,000 records each, credential C reads all tenants while D reads solely `school-A`. Under direct-permission modeling, what is each credential's upper bound?

**Solution:** C: **100,000 records**; D: **10,000 records**. This models direct permission ceilings assuming isolation holds—not actual breach counts or overall percentage risk drop.

### Exercise 38. Auditing

**Prompt:** An administrator can edit grades and delete audit logs of those edits. Which safeguards are broken?

**Solution:** **Separation of duties and audit integrity**. Protect audit trails with append-only permissions, separate ownership/storage, and independent oversight.

### Exercise 39. Incident Response

**Prompt:** A cloud access key leaks, and responders only restart pods without revoking the key. Is containment complete?

**Solution:** No. Attackers can replay active keys externally. Immediately revoke/rotate leaked keys, review usage logs and scope, and redeploy with fresh identities per playbook.

### Exercise 40. Defense in Depth

**Prompt:** An API enforces tenant checks, yet its runtime DB user is superuser and network paths from grading runners to the DB remain wide open. Do you truly have multiple independent boundaries?

**Solution:** No. Only the API enforces isolation; DB and network layers stand wide open. Restrict DB roles, add RLS where fitting, firewall off runner-to-DB paths, sandbox untrusted code, and verify both direct and indirect edges. **Defense in depth needs real enforcement, not diagram boxes.**

## 34. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Successful login grants access to read all records." | Authentication differs from resource/action/context authorization. |
| "MFA makes authorization unnecessary." | MFA secures login identity, not resource permissions. |
| "Hiding the Delete button in the UI stops API deletion." | Servers must enforce permissions at backend enforcement points. |
| "`SELECT`-only access cannot cause serious harm." | Reading sensitive data creates severe confidentiality leaks. |
| "Granting admin temporarily to get things working and revoking later is PoLP." | Excess rights create wide exposure throughout that window. |
| "Creating hundreds of roles automatically improves safety." | Inspect effective permissions, scopes, and inheritance—broad roles stay risky. |
| "RBAC solves tenant scoping automatically." | Combine RBAC with attributes, relationships, or tenant policies. |
| "Role and principal mean the same thing." | Principals are identities; roles bundle assignable privileges. |
| "Without an explicit rule, allow access to protect availability." | Sensitive actions require deny-by-default / fail-closed rules. |
| "Explicit deny overrides allow identically across every tool." | Policy precedence varies by engine; consult exact documentation. |
| "Narrowly scoped tokens never need rechecking." | Tenant, ownership, workflow state, and assignments still change. |
| "Permission checked once stays valid forever." | Account for token expiry, revocation, and TOCTOU. |
| "Holding the `teacher` role lets someone view every class." | Scope access strictly by assigned offerings and tenant. |
| "Claims inside a JWT must be trusted automatically by every API." | Validate signature, issuer, audience, expiry, and local resource policies. |
| "A leaked bearer token is harmless without a password." | Anyone holding a valid bearer token wields its scoped authority. |
| "One shared admin login clarifies auditing." | Shared logins ruin attribution; use individual identities and audited elevation. |
| "JIT elevation needs no audit trail." | JIT shrinks duration yet still demands approvals, logs, and reviews. |
| "Revoking a DB role invalidates cached tokens instantly." | Account for token TTLs, cache invalidation, and revocation SLAs. |
| "`chmod 777` is the standard fix for permission denied." | Fix ownership, groups, and minimal modes cleanly instead of opening everything. |
| "Non-root processes can do nothing dangerous." | Compromised processes still wield granted data, network, and secret access. |
| "`seccomp` acts as a resource rate limit." | `seccomp` filters syscalls; `cgroups`/quotas govern resources. |
| "`cgroups` prevent unauthorized file reads." | `cgroups` meter resources, never filesystem authorization. |
| "Containers equal VMs with zero shared-kernel risk." | Standard Linux containers share the host kernel; configure boundaries accordingly. |
| "`privileged` containers match standard container isolation." | `privileged` mode and host mounts practically dismantle containment. |
| "Read-only root filesystems stop all data exfiltration." | Processes with network/API/DB access can still leak data remotely. |
| "`chroot` or path prefix checks alone create a full sandbox." | Symlinks, races, and OS/VM boundaries still matter. |
| "Tightening inbound ports removes any need for egress filtering." | Unrestricted egress fuels lateral movement and data exfiltration. |
| "Internal-only services need no AuthZ." | Network location is not authorization; internal services get breached too. |
| "mTLS grants access to every record." | mTLS authenticates transport peers, not business objects. |
| "One cluster-wide service account simplifies ops without risk." | Shared identities widen blast radius and block safe rotation/auditing. |
| "Short-lived credentials need no scope bounds." | Broad rights can still do heavy damage within short windows. |
| "Kubernetes RBAC restricts end-user API permissions." | K8s RBAC controls the cluster API, not product-level tenant data. |
| "Applying a `NetworkPolicy` guarantees blocked traffic." | Requires supporting CNI enforcement and live path testing. |
| "`automountServiceAccountToken: false` removes all cloud permissions." | Only skips mounting the K8s token; examine secrets, IAM, and networks too. |
| "Column-level DB `SELECT` grants filter rows by tenant." | Column grants do not provide row-level tenancy. |
| "Passing RLS tests as superuser proves runtime safety." | Superusers, owners, and `BYPASSRLS` skip RLS; test under runtime roles. |
| "RLS reading client-set session variables is tamper-proof." | Arbitrary SQL can alter GUCs; anchor tenant context on trusted state. |
| "Parameterized SQL replaces authorization." | Parameters stop injection yet do not enforce tenant/object ownership. |
| "Secret-looking URL IDs protect grades adequately." | Obscurity is not authorization; always verify object ownership. |
| "Once permissions pass check time, subsequent changes cannot matter." | TOCTOU and revocations break stale authorization assumptions. |
| "Crypto and signing remove the need for IAM." | Keys still demand tight scoping on who may `Sign` or `Decrypt`. |
| "Rewrapping a DEK fixes key compromise completely." | Data encrypted under a leaked DEK remains at risk until re-encrypted. |
| "Using one key across tenants does not affect blast radius." | Single leaked keys expose every tenant sharing them. |
| "DB encryption prevents DB admins from seeing plaintext." | Depending on encryption layer and key rights, admins may still decrypt. |
| "Untrusted PR CI jobs need real prod secrets for accuracy." | Isolate untrusted PR runs completely from production secrets and deploy paths. |
| "Lacking direct DB `SELECT` means zero DB risk." | Rights to redeploy or edit policies of DB-privileged workloads create indirect paths. |
| "An account able to edit its own policies still satisfies PoLP." | Self-escalation breaks direct permission constraints. |
| "Rate limits alone stop overload outages." | Concurrency, queues, bytes, DB pools, and retry storms must be bounded too. |
| "Extra replicas isolate the progress API from email worker bugs." | Shared CPUs, DB pools, queues, networks, and dependencies still couple availability. |
| "Cutting direct scope from 100k to 10k rows means exactly 90% less risk." | It bounds one model's ceiling; likelihood and impact dimensions need separate analysis. |
| "Audit logs modifiable by monitored users stay trustworthy." | Audit integrity requires separate write protection and ownership. |
| "Restarting a pod revokes leaked credentials." | Active secrets remain valid externally until rotated or revoked. |
| "Clean policies in Git guarantee accurate production access." | Audit runtime memberships, inheritance, and configuration drift. |
| "Passing positive `ALLOW` tests suffices for authorization QA." | Negative `DENY` tests across unauthorized objects and tenants are essential. |
| "Layering checks trusting one client-supplied `tenant_id` is good defense in depth." | Shared flawed trust anchors fail across every layer together. |
| "Strong isolation eliminates the need for backups and incident response." | Maintain prevention, detection, containment, recovery, and restore drills. |

## 35. Privilege and Blast-Radius Review Checklist

Use this checklist when reviewing a service, IAM role, or multi-tenant architecture:

1. **Which sensitive assets are in scope?** Data, keys, certificates, compute capacity?
2. **Which exact principals are identified?** Users, processes, services, CI jobs?
3. **Which permissions are genuinely needed for the active task?**
4. **Are actions broken down granularly enough?** Read, write, export, sign, decrypt, grant, deploy?
5. **Is resource scope bounded by tenant, object, prefix, and environment?**
6. **How do context and workflow state constrain decisions?**
7. **Are AuthN/AuthZ enforced server-side rather than solely in the UI?**
8. **Does the system deny by default when rules or context are absent?**
9. **Have actual policy-combining and explicit-deny semantics of the engine been verified?**
10. **Does anyone retain unneeded admin, root, or superuser roles?**
11. **Do inherited roles or group memberships leak unexpected privileges?**
12. **Is separation of duties enforced on sensitive operations?**
13. **Are support/maintenance rights issued JIT with automatic expiration?**
14. **Do break-glass workflows enforce MFA, audit logging, and post-use reviews?**
15. **Can tokens, credentials, and sessions be revoked promptly within SLA?**
16. **Do services and humans have separate identities rather than shared keys?**
17. **Are long-lived secrets kept out of source code, images, and CI logs?**
18. **Do tokens validate issuer, audience, expiry, and scope?**
19. **Do processes run under dedicated non-privileged UID/GID identities?**
20. **Are filesystem and volume permissions, mount modes, and ownership accurate?**
21. **Are unnecessary host mounts, runtime sockets, and privileged containers avoided?**
22. **Are Linux capabilities dropped to match exact task requirements?**
23. **Are `seccomp` and MAC sandboxes applied and tested on the target runtime?**
24. **Are `cgroups`/quotas set sensibly for CPU, RAM, file descriptors, and processes?**
25. **Does untrusted code execute inside isolation matching your threat model?**
26. **Are grading/untrusted runners stripped of DB/KMS secrets and cross-tenant data?**
27. **Is network ingress locked down strictly to required callers?**
28. **Is network egress locked down strictly to required destinations?**
29. **Are CNI, firewall, and `NetworkPolicy` rules verified to enforce at runtime?**
30. **Do internal service calls still verify identity and AuthZ beyond network position?**
31. **Have SSRF, HTTP redirects, DNS resolution, and metadata endpoints been guarded?**
32. **Do DB runtime roles avoid table ownership, superuser, and DDL privileges?**
33. **Are column and table grants scoped tightly?**
34. **Do RLS and tenant filters anchor on trustworthy verified identities?**
35. **Was RLS tested under real runtime roles plus owner/bypass edge cases?**
36. **Are per-object permissions checked to prevent IDOR/BOLA?**
37. **Are TOCTOU shifts handled when roles or assignments change?**
38. **Do APIs accepting client tenant IDs re-verify ownership on the server?**
39. **Do KMS/HSM policies restrict `Sign`/`Decrypt`/`Unwrap` to specific keys and uses?**
40. **Are DEKs and KEKs partitioned cleanly where data encryption applies?**
41. **Are shared cross-tenant keys avoided when blast radius is unacceptable?**
42. **Are key rotation, backup, revocation, and auditing defined operationally?**
43. **Have indirect escalation paths (assume role, IAM edits, code deploys) been checked?**
44. **Are untrusted PR builds isolated from production secrets and deploy permissions?**
45. **Do artifacts carry verified provenance, controlled signing, and approvals?**
46. **Are queues, concurrency, request rates, DB pools, and retries bounded?**
47. **Are per-tenant quotas and fairness rules protecting against noisy neighbors?**
48. **Was blast radius evaluated across data, control plane, availability, and time?**
49. **Have common-mode failure points spanning layers or replicas been identified?**
50. **If one layer fails, does an independent layer genuinely stop propagation?**
51. **Do audit records log subject, action, resource, decision, and policy version?**
52. **Are tokens, passwords, private keys, and sensitive plaintext excluded from logs?**
53. **Are audit logs protected by separate access controls, retention, and integrity?**
54. **Are metrics tracking auth denials, KMS usage, drift, quotas, and latency?**
55. **Do periodic access reviews inspect effective permissions and real usage?**
56. **Does the joiner–mover–leaver process reliably revoke stale permissions?**
57. **Are playbooks ready for leaked credentials or workload compromise?**
58. **Do responders distinguish process restarts from real key revocation/rotation?**
59. **Are tested backup/restore workflows ready for safe data recovery?**
60. **Do negative tests and fault injection confirm denials and isolation actually work?**

## 36. Glossary

| Term | Meaning |
| --- | --- |
| **Principle of Least Privilege (PoLP)** | Each subject receives only the minimum privileges needed for authorized work |
| **Privilege** | Ability to carry out a system-governed operation |
| **Permission** | Specific authorization to perform an action on a defined resource |
| **Principal / Subject** | Authenticated user, process, or service identity evaluated for access |
| **Resource / Object** | Data, file, API, key, bucket, or asset targeted by an operation |
| **Action** | Read, write, delete, execute, sign, decrypt, deploy, etc. |
| **Context** | Tenant, timestamp, owner, relationship, environment, and runtime conditions |
| **Scope** | Bounded set of resources, actions, objects, or time covered by a grant |
| **AuthN / Authentication** | Verifying a subject's identity |
| **AuthZ / Authorization** | Determining what an authenticated subject may do on a resource |
| **Accounting / Audit** | Recording and reconciling access events and policy decisions |
| **Default deny** | Rejecting requests unless explicitly authorized |
| **Fail closed** | Refusing sensitive operations rather than opening access on failure |
| **Effective permissions** | Net permissions resolved across roles, policies, groups, and inheritance |
| **Role** | Named collection of permissions assigned to principals |
| **RBAC** | Role-Based Access Control |
| **ABAC** | Attribute-Based Access Control |
| **ReBAC** | Relationship-Based Access Control |
| **DAC** | Discretionary Access Control: resource owners grant permissions at discretion |
| **MAC (access control)** | Mandatory Access Control: system-enforced non-discretionary policies |
| **Capability** | Unforgeable token/handle authorizing operations on a target object |
| **Bearer token** | Credential usable by whoever possesses it within its valid scope |
| **Policy** | Rules evaluating allow or deny decisions given context |
| **PAP** | Policy Administration Point, where policies are authored and managed |
| **PDP** | Policy Decision Point, where access requests are evaluated |
| **PEP** | Policy Enforcement Point, where allow/deny decisions execute |
| **Separation of Duties (SoD)** | Splitting sensitive tasks/privileges across independent subjects |
| **JIT access** | Just-in-Time temporary privilege granted only during task execution |
| **JEA** | Just-Enough Administration: scoping admin access to specific operations |
| **Standing privilege** | Persistently active granted privilege |
| **Break-glass** | Conditional, tightly audited emergency access procedure |
| **Privilege creep** | Accumulation of stale privileges over time as roles change without revocation |
| **Privilege escalation** | Gaining higher rights via flaws, abuse, or indirect permission chains |
| **Lateral movement** | Pivoting from one breached component to compromise additional systems |
| **Trust boundary** | Perimeter where identity, policy, and authorization must be verified |
| **Attack surface** | Points and behaviors reachable by untrusted actors to cause harm |
| **Attack path** | Chain of rights and dependencies leading to a target asset |
| **Blast radius** | Scope of potential damage from a flaw, incident, or breach |
| **Containment** | Stopping incident spread and shrinking affected scope |
| **Defense in depth** | Layering independent controls so no single point of failure suffices |
| **Isolation** | Separating state, resources, and execution across subjects or workloads |
| **Process** | Execution unit holding separate OS state and virtual address space |
| **UID / GID** | User and group identifiers on Unix-like systems |
| **ACL** | Access Control List specifying subject-level rules |
| **POSIX mode bits** | Owner/group/other file permission bits |
| **Linux capability** | Fine-grained kernel privilege split from legacy root power |
| **`seccomp`** | Linux mechanism filtering system calls permitted to a process |
| **SELinux / AppArmor** | Examples of Linux MAC frameworks |
| **Namespace** | Linux kernel isolation of OS object views per process group |
| **`cgroup`** | Linux control group limiting and accounting resource usage |
| **Container** | Isolated workload environment typically using namespaces, `cgroups`, and runtime sandboxing |
| **Virtual Machine (VM)** | Virtualized guest running its own kernel atop a hypervisor |
| **Sandbox** | Constrained execution environment governed by a threat-model policy |
| **Host mount** | Exposing host filesystem paths or devices inside a workload |
| **Read-only root filesystem** | Preventing writes to a container's base filesystem |
| **Network segmentation** | Partitioning and governing network flows across service zones |
| **Ingress** | Inbound traffic entering a workload or network zone |
| **Egress** | Outbound traffic leaving a workload or network zone |
| **SSRF** | Server-Side Request Forgery abusing servers to reach unintended destinations |
| **Zero Trust** | Security model authenticating/authorizing across boundaries regardless of network location |
| **mTLS** | Mutual TLS authenticating both peers at the transport layer |
| **Service account** | Non-human identity assigned to a service or workload |
| **Workload identity** | Platform mechanism authenticating workloads and issuing scoped credentials |
| **IAM** | Identity and Access Management |
| **Role assumption** | Temporarily taking on permissions of a target role per trust policy |
| **Kubernetes RBAC** | Role/binding authorization governing Kubernetes API access |
| **`SecurityContext`** | Kubernetes settings specifying pod/container OS privilege controls |
| **`NetworkPolicy`** | Kubernetes API defining allowed ingress/egress for matched pods |
| **CNI** | Container Network Interface plugin; `NetworkPolicy` enforcement depends on implementation |
| **RLS** | Row-Level Security restricting visible/editable DB rows by policy |
| **`BYPASSRLS`** | PostgreSQL role attribute permitting RLS policy bypass |
| **IDOR / BOLA** | Broken Object-Level Authorization allowing unauthorized object access via ID changes |
| **TOCTOU** | Time-of-check to time-of-use race where state shifts between check and execution |
| **Multi-tenancy** | Shared platform serving isolated customer/school tenants |
| **Tenant isolation** | Data, privilege, and resource separation across tenants |
| **KMS** | Key Management Service governing cryptographic key access and policies |
| **HSM** | Hardware Security Module safeguarding key operations in hardware |
| **DEK** | Data Encryption Key encrypting application payloads |
| **KEK** | Key Encryption Key wrapping/protecting DEKs |
| **Secret** | Sensitive credential material (token, password, private key) requiring protection |
| **Credential rotation** | Replacing active secrets/keys smoothly per schedule or incident |
| **Credential revocation** | Invalidating compromised or obsolete credentials/grants |
| **CI/CD** | Continuous Integration and Continuous Delivery/Deployment pipelines |
| **Supply-chain security** | Securing source code, dependencies, builds, artifacts, and deployments |
| **Artifact provenance** | Verifiable metadata tracing how and where an artifact was built |
| **Policy as code** | Defining security policies as versioned, reviewable, testable code/config |
| **Configuration drift** | Divergence between declared policies in Git and actual live configuration |
| **Resource quota** | Upper limit on compute/storage resources per workload or tenant |
| **Rate limit** | Cap on request throughput per unit time |
| **Concurrency limit** | Cap on simultaneously active operations |
| **Bounded queue** | Queue enforcing item count, byte size, and retention limits |
| **Backpressure** | Signaling producers to slow down when consumers saturate |
| **Bulkhead isolation** | Partitioning resource pools so failure in one group cannot sink others |
| **Common-mode failure** | Single underlying fault degrading multiple components simultaneously |
| **Audit integrity** | Protecting audit records from unauthorized edits or deletion |
| **Positive test** | Confirming authorized requests yield `ALLOW` |
| **Negative test** | Confirming unauthorized requests yield `DENY` |
| **Fault injection** | Deliberately introducing failures to validate system defenses |
| **Incident response** | Structured workflow to detect, contain, investigate, recover, and improve |

## 37. Summary: Limit Privileges, Enforce Boundaries, Shrink Fallout

Well-secured systems never assume "nobody will find the password." They assume **code has bugs, credentials can leak, workers can be hijacked, and components can overload**.

**Least privilege** ensures every identity holds only the rights required for its task, resource, tenant, and time window. Handing out broad `admin` roles just to silence permission errors multiplies what attackers gain upon breach.

**Isolation** erects boundaries across layers: OS users/processes, filesystems, `seccomp`/capabilities, containers/VMs, networks, DB roles/RLS, workload identities, and key management. Each solves distinct problems: containers do not replace DB authorization, TLS does not replace object checks, and `cgroups` do not replace filesystem permissions.

**Blast radius reduction** evaluates **data, control plane, availability, and time**. An email worker has no business reading certificate signing keys; a code-grading runner needs zero network paths to databases; one school should never read another's marks. When failures hit, narrow scopes, segmentation, quotas, audits, and fast revocation contain and resolve incidents cleanly.

Core operating principles:

- **Deny by default** unless explicit authorization exists.
- Scope rights by **resource and business context**, not role names alone.
- Audit both **direct paths** and **indirect escalation paths**—especially deploy rights, role assumptions, secret access, and policy edits.
- Build **defense in depth** using genuinely independent layers and trust anchors.
- Enforce **JIT, rotation, periodic reviews, audits, and negative testing** to stop permanent privilege creep.
- Pair data permissions with **resource quotas and overload limits**.
- During incidents, **credential revocation and real containment** matter far more than restarting processes.

Four closing questions when designing any component:

1. **What does this component strictly need to do, on which data, and for how long?**
2. **If its code or credentials are compromised, what can an attacker do directly and indirectly?**
3. **Which OS, network, DB, tenant, and KMS boundaries still hold back that damage?**
4. **Once failure occurs, can impact be contained, detected, revoked, and recovered cleanly?**

**Closing principle:** "Grant only required privileges, enforce them inside sound boundaries, and design so a localized failure never escalates into a platform-wide compromise."
