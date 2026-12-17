# Distinguishing Bugs, Security Weaknesses, Vulnerabilities, and Exploitability

In DevSecOps, a dangerous-looking line of code does not automatically create an attackable vulnerability, and a functionally working application can still be insecure. Accurately distinguishing a **bug**, a **security weakness**, a **vulnerability**, and **exploitability** helps development teams correctly interpret results from Semgrep, CodeQL, and ZAP, prioritize fixes, and set sensible CI/CD gates.

## 1. Learning Objectives

After this lesson, you can:

- Explain the four concepts and the relationships between them without equating every code bug with a vulnerability.
- Distinguish **CWE**, **CVE**, severity, and exploitability in a security report.
- Verify a SAST or DAST alert using data flow, deployment location, and attack conditions.
- Classify findings accurately, reduce false positives, and propose fixes, regression tests, and CI/CD controls.

## 2. Four Core Concepts

### 2.1. Programming Bug — *bug*

A programming bug is a deviation between a program's actual behavior and the requirements or behavior intended by the developer. Bugs can occur in algorithms, data processing, input validation, state, or integrations.

Examples: a pagination page shows 19 results instead of 20 due to an off-by-one loop condition; a shipping fee calculation rounds improperly; the system sends duplicate notifications. These are all bugs, yet **there is insufficient basis** to call them security vulnerabilities.

A bug can become a security issue if an untrusted actor can leverage it to cross a trust boundary, gain unauthorized access, corrupt data, or disrupt service. For instance, an out-of-bounds array access in an input-parsing routine can corrupt memory; conversely, formatting a thousands separator incorrectly usually affects only the UI.

### 2.2. Security Weakness — *security weakness*

A security weakness is a characteristic in **design, source code, configuration, or operation** that can degrade a security property such as confidentiality, integrity, or availability. Weakness is a broad concept: it describes **how a system can fail securely**, even before an attack path into a specific system has been proven.

Examples:

- Concatenating input data into an SQL query instead of using parameterized queries.
- Missing permission checks for resources belonging to another user.
- Writing authentication tokens into application logs.
- Configuring a service with broader permissions than necessary.

The **CWE (Common Weakness Enumeration)** catalog names and categorizes *weakness types*. For example, **CWE-89** describes improper neutralization of special elements used in an SQL command (*SQL Injection*); **CWE-862** describes *Missing Authorization*. A CWE ID is **not** an identifier for a single vulnerability in a specific product version.

A SAST tool may detect signs of CWE-89 right in the source code. That result is an **alert requiring verification**: the tool might not yet know whether the code is executed, receives untrusted user input, or already has an effective protective layer elsewhere.

### 2.3. Security Vulnerability — *vulnerability*

A security vulnerability is a weakness in a **specific system, product, version, or configuration** that a threat actor can leverage, when appropriate conditions are met, to cause adverse security consequences. To confirm a vulnerability, you need to understand where the weakness lies, which assets are affected, and what feasible attack path exists.

Example: in a deployed release, the `/orders/:id` API allows User A to read User B's order because the application only verifies that the caller is logged in, without checking who owns the order. This is an access control vulnerability at a specific endpoint. It can exist even if the application has no syntax errors, throws no exceptions, and passes standard functional tests.

**CVE (Common Vulnerabilities and Exposures)** is an identification system for vulnerabilities published or managed under the CVE program. An internal vulnerability may be verified yet **have no CVE**. Conversely, an issue having a CVE does not by itself tell you whether your system runs an affected version or has an exploitable path in the current deployment environment.

### 2.4. Exploitability — *exploitability*

Exploitability describes the extent to which **a vulnerability can be turned into a successful attack under specific conditions**. It depends on factors such as reachability of the flawed function, attacker privileges and knowledge, controllable input data, deployment configuration, defensive mechanisms, and difficulty of the exploit chain.

For example, with the same SQL injection-prone code pattern:

- If the endpoint receives user data directly over the Internet, is executed, and concatenates strings into the query, the exploit path may be clearer.
- If the code lives only in an undeployed maintenance script that receives no attacker input, the alert may not correspond to a vulnerability in the running app.
- If it requires a privileged account or rare configuration conditions, exploitation is harder; that **does not mean** the vulnerability is fixed.

Three further states must be distinguished:

1. **Exploitable**: a feasible attack path exists when preconditions are met.
2. **Proof of Concept (PoC) available**: evidence exists for a specific scenario; not necessarily applicable on every system.
3. **Actively exploited in the wild**: evidence of real-world attack activity exists. You must not infer this state merely from the existence of a CVE or PoC.

## 3. Placing the Four Concepts Side by Side

| Concept | Question to answer | Observed target | Example | Typical evidence |
| --- | --- | --- | --- | --- |
| **Bug** | Does the program behave contrary to requirements? | Behavior, algorithm, source code | Incorrect amount calculated due to rounding | Functional tests, logs, bug reproduction |
| **Security weakness** | Does design, code, or config contain an insecure pattern? | Error patterns, data flow, security controls | SQL string concatenation from untrusted input (CWE-89) | Code analysis, SAST rules, design review |
| **Vulnerability** | Does the weakness create an attack opportunity in a specific system? | Endpoint, version, config, resource | Live endpoint returns another user's data | Handler flow verification, controlled testing, impact evidence |
| **Exploitability** | What conditions are needed to succeed, and how hard is it? | Attack surface, privileges, defenses, preconditions | Public endpoint with easily controlled input | Attack path analysis, safe verification, deployment context |

One way to visualize this:

```text
Programming bug / design decision / insecure configuration
                         │
                         ▼
          Creates a security weakness?
                 │             │
                Yes            No
                 │             └──► Bug or ordinary functional issue
                 ▼
     Weakness present in a specific system
     and has an impact path to protected assets?
                 │
                 ▼
            Vulnerability
                 │
                 ▼
     Evaluate access path, privileges, preconditions,
     defensive mechanisms, and attack difficulty
                 │
                 ▼
           Exploitability
```

The diagram depicts a common reasoning flow, **not a mandatory sequence**: a design weakness can create a vulnerability without originating from a coding bug; a bug can be unrelated to security; a vulnerability may not be exploitable in a particular deployment configuration yet still requires management, tracking, and remediation.

## 4. Practical Scenario: From Source Code to SQL Injection Vulnerability

Consider a Node.js application using the `pg` library to query PostgreSQL. The abbreviated example below assumes `db` is the database connection object:

```js
app.get('/orders/:id', async (req, res) => {
  const sql = "SELECT * FROM orders WHERE id = '" + req.params.id + "'";
  const result = await db.query(sql);
  res.json(result.rows);
});
```

### 4.1. Layer-by-Layer Classification

**From source code:** `req.params.id` flows from an HTTP request into SQL syntax via string concatenation. This is a **potential CWE-89-type weakness**. Semgrep can recognize the suspicious concatenation pattern; a CodeQL data-flow query can analyze the path from the input source to the database call.

**From application behavior:** to confirm an SQL injection vulnerability, you must verify that the route is actually deployed, input can reach the query, the query executes, and no adequate protection blocks dangerous input beforehand. You cannot conclude with certainty solely from seeing string concatenation in code outside the execution path.

**From exploitability:** ask whether the endpoint is externally reachable, requires authentication, how much control the caller has over the parameter, what privileges the DB account holds, and whether protective controls alter the attack path. Impact can vary dramatically between test and production environments.

**From consequences:** if an attack succeeds, the attacker may alter query logic, read unauthorized data, or cause other damage depending on database permissions. Never assume all data is exposed before verifying the scope of impact.

### 4.2. Fixing the Root Cause

Use parameterized queries so input data is not interpreted as part of SQL syntax. At the same time, validate data types and enforce resource access control:

```js
// Illustration: requireAuth middleware ensures req.user.id holds a trusted value.
app.get('/orders/:id', requireAuth, async (req, res) => {
  const orderId = Number(req.params.id);
  if (!Number.isSafeInteger(orderId) || orderId <= 0) {
    return res.sendStatus(400);
  }

  const result = await db.query(
    'SELECT id, user_id, total FROM orders WHERE id = $1 AND user_id = $2',
    [orderId, req.user.id]
  );

  if (result.rows.length === 0) return res.sendStatus(404);
  return res.json(result.rows[0]);
});
```

In this example, `$1` and `$2` are `pg`/PostgreSQL parameter syntax; equivalent syntax may differ in other drivers. The `user_id = $2` condition checks resource ownership for a personal order-access model. If the product has more complex authorization rules, enforce the product's authorization policy rather than just a simple equality check.

**Easy-to-miss point:** replacing string concatenation with parameterized queries resolves **SQL injection**, but does not automatically resolve **access control vulnerabilities**. If you only use `WHERE id = $1` and return someone else's order, the application remains vulnerable to unauthorized resource access (*IDOR/BOLA*). One feature can contain **multiple independent weaknesses** requiring different fixes.

### 4.3. Mapping to SAST and DAST

| Step | SAST: Semgrep, CodeQL | DAST: ZAP |
| --- | --- | --- |
| Observed data | Source code or data-flow model | Requests and responses of the running application |
| Can detect | Queries constructed from untrusted input | Signs of abnormal endpoint responses when probed with controlled input |
| Does not guarantee | Whether the route is actually deployed and exploitable | Which exact line of code caused the flaw, or whether every logic branch was tested |
| Conditions to conclude | Review data path, controls, and deployment placement | Confirm meaningful response; filter out noise from proxy, cache, network, and app errors |
| Best role | Early detection in PRs, root-cause analysis in source code | Testing actual behavior in an authorized test environment |

ZAP offers both passive and active checks. Passive checks primarily observe traffic; active checks send test requests and **should only run against authorized scopes and environments**. A DAST result with behavioral evidence helps corroborate suspected vulnerabilities, but you still need to find the root cause and verify results to avoid false conclusions.

## 5. Distinguishing CWE, CVE, CVSS, and Risk Assessment

These labels serve different purposes:

| Concept | What is it used for? | What does it NOT mean? |
| --- | --- | --- |
| **CWE** | Classifies **weakness types** (e.g., CWE-89, CWE-862) | Does not identify a single product-specific vulnerability |
| **CVE** | Identifies a **documented vulnerability** under the CVE program | Does not prove your running version is affected or immediately exploitable |
| **CVSS** | Describes and scores **technical severity** based on assessment metrics and conditions | Is not the probability the vulnerability will be attacked in your organization |
| **EPSS** | Estimates the probability a **published CVE** will be exploited in the wild within the model's forecast window | Does not replace verifying your system's version, assets, and attack path |

A vulnerability affecting sensitive data with an unauthenticated public endpoint typically requires more urgent attention than a similar flaw reachable only from a restricted admin network. However, **severity**, **real-world exploitability in the environment**, and **organizational risk** are related yet distinct dimensions.

A report should clearly state: weakness type (CWE if applicable), affected system/version/endpoint, verification evidence, exploitation conditions, impact, existing controls, conclusion confidence, and remediation owner. If unverified, label it **suspected/needs verification** rather than definitively stating "exploitable."

## 6. Reading and Verifying Security Scan Results

A useful alert needs to answer **data source → path → sensitive operation → protective conditions → consequence**. For every finding from Semgrep, CodeQL, or ZAP, you can apply the following workflow.

### Step 1. Confirm Scope and Assets

Identify the relevant commit, branch, version, component, endpoint, and environment. Check whether the code is included in the release, whether the route is enabled, and which assets could be affected. Avoid confusing dependency scan results, sample code, or test fixtures with production execution paths.

### Step 2. Verify Data Path and Controls

For SAST, trace the untrusted data *source*, transformations, sensitive *sink*, and validation/sanitization/authorization steps. Evaluate whether the safeguard is effective against the **exact weakness type**; for example, checking that input is an integer helps, but the fundamental defense against SQL injection remains parameterized queries.

For DAST, cross-check requests, responses, login sessions, data state, and result stability. A single HTTP 500 does not prove a data-exfiltrating vulnerability. Distinguish ordinary business errors, WAF responses, caching, rate limits, and evidence of security policy violations.

### Step 3. Verify Safely and Classify

In an authorized test environment, use synthetic accounts, mock data, and repeatable scenarios to verify impact without modifying real data. Then assign one of the following statuses:

| Finding status | When to use | Action |
| --- | --- | --- |
| **Confirmed vulnerability** | Valid attack path and appropriate impact evidence exist | Fix root cause, determine scope, add regression tests |
| **Potential weakness / needs verification** | Code pattern or runtime signal exists, but attack path evidence is missing | Gather more context, inspect data paths and controls |
| **False positive** | Clear evidence shows the alert does not apply, e.g., data is parameter-bound at the sink | Document reason and evidence, tune rules or apply scoped exclusion |
| **Temporarily accepted risk** | Real vulnerability whose handling decision is approved per organizational process | Record owner, mitigations, rationale, and review expiration date |

**False positive** differs from **hard-to-exploit vulnerability**. Code that is genuinely vulnerable to SQL injection but requires high admin privileges is still an issue to evaluate; do not close it as a false positive just because an attack is unlikely. Conversely, a finding that mistakes static parameterized data for dynamic SQL may be a false positive and must be documented with concrete evidence.

### Step 4. Fix, Regression Test, and Re-verify

Prefer fixing at the source: use safe APIs, enforce server-side authorization, manage secrets, apply least privilege, or adjust design. Write tests proving valid behavior still works and unauthorized access scenarios are blocked. Re-run the detecting tool and, when appropriate, test from the complementary side to catch issues a single tool cannot see.

## 7. Integrating SAST and DAST into CI/CD by Role

Combine both techniques because they examine **two different sides** of the application:

```text
Commit / Pull Request
    ├── Semgrep or CodeQL: inspect source code, data flow
    ├── Review new findings: relevance, evidence, priority
    └── Fix code + regression tests
                 │
                 ▼
          Build and deploy staging
                 │
                 ▼
       ZAP: passive / active within authorized scope
                 │
                 ▼
       Cross-check findings, verify, and make release decision
```

Operational principles:

- **Scan early at PR:** use SAST on new code changes; prioritize new alerts with high confidence and impact so developers receive feedback while context is fresh.
- **Test the running app:** use DAST in a staging environment close to release configuration; declare scope, test accounts, and sample data.
- **Set conditional quality gates:** base build-blocking decisions on severity, confidence, reachability, affected assets, and team policy. Never use raw alert counts as the sole criterion.
- **Manage false positives transparently:** every suppression/exception requires a reason, scope, owner, and review date; never disable an entire rule over one exception.
- **Preserve evidence and track outcomes:** link findings to commits, versions, endpoints, remediation tickets, and post-fix verification scans to prevent regressions.

Because SAST may lack deployment context and DAST depends on discovered and tested paths, **no single tool guarantees detecting all vulnerabilities**. Authorization tests, design reviews, and manual assessments remain necessary for sensitive business flows.

## 8. Identification Exercise

Classify each description in the first column before reading the answers. One case may fall into multiple categories once additional evidence is gathered.

| Scenario | Appropriate classification | Why? |
| --- | --- | --- |
| A. Function displays date in wrong timezone, no impact on permissions or sensitive data | **Functional bug** | Incorrect behavior, but no security property appears affected |
| B. Semgrep flags a request-derived string concatenated into SQL; unclear if route is active | **Potential weakness; needs verification** | Notable CWE-89 pattern, but insufficient context to confirm an accessible vulnerability |
| C. On staging, Account A reads B's private profile by changing ID despite lacking permission | **Confirmed access control vulnerability in staging** | Evidence of crossing an authorization boundary in a specific system; check scope across other versions |
| D. Confirmed vulnerability, but endpoint is internal-network only and requires admin role | **Vulnerability with stricter exploitation preconditions** | Environmental protections affect ease of exploitation, not the underlying cause |
| E. ZAP flags suspected SQL injection because one request returned HTTP 500 | **Alert needing verification** | A 500 error alone does not prove input controlled SQL syntax |

### Self-Check Questions

1. Why does a finding tagged with a CWE not automatically mean a CVE exists? **Because CWE classifies weakness types, whereas CVE identifies a specific documented vulnerability.**
2. If a vulnerable service shows no signs of attack, is it safe? **Cannot conclude that:** no evidence of active exploitation does not mean unexploitable; attack paths and impact must be verified.
3. After fixing SQL injection with parameterized queries, can order-viewing permission checks be skipped? **No:** parameterized queries prevent input from being interpreted as SQL; ownership or access policy checks enforce a different security boundary.

## 9. Checklist When Receiving a New Finding

Before marking "confirmed vulnerability" or closing as "false positive," answer:

1. **What is wrong?** Is this a functional bug, what kind of security weakness, or just a tool suspicion?
2. **Where is it?** What are the specific version, commit, endpoint, data flow, and asset?
3. **Who controls what?** What are the inputs, accounts, roles, network access, and preconditions?
4. **What defenses are active?** Are authentication, authorization, parameterization, network segmentation, and least privilege applied in the right places?
5. **How strong is the evidence?** Merely a code pattern, a runtime symptom, a safe verification scenario, or observed real-world attacks?
6. **What is next?** Fix root cause, apply temporary mitigation, expand verification, time-bound risk acceptance, or close as justified false positive?

**Takeaway:** *Bug* describes incorrect behavior; *weakness* describes a potentially insecure pattern; *vulnerability* describes an attack opportunity in a specific system; *exploitability* describes the conditions and difficulty to capitalize on that opportunity. Reading SAST/DAST across these four layers turns tool alerts into evidence-based security decisions.
