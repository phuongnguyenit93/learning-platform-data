# Verifying Both Allowed Operations and Operations That Must Be Denied

> **Chapter:** Authorization
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Scope:** Building and executing authorization tests for Sonatype Nexus Repository. This lesson focuses on positive tests, negative tests, effective permissions from roles/groups, repository scopes, testing with exact clients, and retaining evidence for CI/CD and audits.

## 1. Learning Objectives

After this lesson, you will be able to:
1. Translate policies into test cases with clear identities, resources, actions, and expected results.
2. Verify allowed operations and operations that must be denied for consumers, publishers, operators, and admins.
3. Distinguish authentication failures from authorization failures when investigating 401/403 errors.
4. Verify effective permissions from direct roles, nested roles, external group mappings, and repository/group memberships.
5. Test hosted, proxy, group, and multiple package formats using the exact clients.
6. Design safe negative tests that do not mutate production artifacts.
7. Automate access-control regression tests in CI and review role/privilege changes.
8. Retain reproducible evidence for audits and incident response.

**Verification principle:** a successful login only proves an identity is authenticated. A policy is only considered accurate when approved operations succeed and out-of-scope operations are denied using the exact identities and clients intended for production.

## 2. What Must Authorization Tests Prove?

Authorization decides which actions an identity can perform on which resources. A test case must define at least:

| Component | Question | Example |
| --- | --- | --- |
| Identity | Who is acting? | svc-ci-deps-read |
| Authentication context | How did they log in? | CI token over HTTPS |
| Resource | Which resource? | maven-public-team-a |
| Action | Which action? | Browse, read, add, delete, configure |
| Scope | Which scope is allowed? | Specific repository/path/package |
| Expected result | Allow or deny? | 200/read succeeds or denied |
| Evidence | What to save? | Timestamp, identity, endpoint, response, artifact digest |

Never use a single result to judge an entire policy. Group `read` does not prove direct `read` on each member; UI login does not prove Docker pull; a publisher's ability to upload does not prove they cannot delete.

### 2.1. Positive and Negative Tests

- **Positive test:** an operation allowed by policy must succeed. For example, a consumer downloads dependencies from an authorized group.
- **Negative test:** an operation forbidden by policy must be denied. For example, a consumer attempts to publish to hosted.

A test suite with only positive cases misses over-permissioning. A suite with only negative cases may confirm everything is blocked without proving legitimate workloads work.

### 2.2. Test Matrix by Persona

| Persona | Positive Test | Critical Negative Test |
| --- | --- | --- |
| Consumer | Browse/read exact group/repository | Add, edit, delete, admin |
| Publisher | Upload to assigned hosted | Publish to other hosted, delete, edit repository config |
| Repository operator | Modify repositories within scope | Modify security realms or whole instance if ungranted |
| Security administrator | Manage users/roles/privileges per task | Publish artifacts if outside responsibility |
| Instance administrator | Perform instance-wide administration | Use credentials in pipelines or share accounts |
| Anonymous/unauthenticated | Access only public content allowed by policy | Access private repositories |

This matrix is only a design framework. Map expected actions to actual privileges of the running Nexus version/format.

## 3. Preparing the Test Environment

Before testing, set up a lab environment or isolated test repositories:

- Nexus Repository version/edition recorded;
- One hosted repository for testing publishing;
- One proxy repository if testing remote access/caching;
- One group repository for testing consumer endpoints;
- Separate accounts/identities for consumer, publisher, and operator;
- Test artifacts containing no real data;
- HTTPS certificates trusted by clients;
- Appropriate audit/log access to capture requests.

Never test delete, overwrite, or dummy package uploads in production to discover permissions. In production, prefer reading configurations and running non-destructive tests; write operations belong strictly to approved test areas.

### 3.1. Recording Version and Topology

Environment sheet:

| Field | Value to Record |
| --- | --- |
| Nexus version/edition | Fill from instance |
| Base URL | Approved endpoint |
| Repository names | Hosted/proxy/group under test |
| Format | Maven, npm, Docker, or other format |
| Authentication source | Local/LDAP/SSO/token per config |
| Reverse proxy | Yes/no, hostname, and TLS termination |
| Test window | Execution timeframe |
| Test owner | Responsible owner |

Repository topology affects test outcomes. Groups can contain multiple members; proxies have remote upstreams; Docker endpoints may use separate connector ports/hostnames. Record configurations so routing errors are not mistaken for authorization errors.

### 3.2. Preparing Identities

Create dedicated lab identities:

| Identity | Intended Role | Purpose |
| --- | --- | --- |
| test-consumer | Browse/read group | Download dependencies |
| test-publisher-a | Add/publish on hosted A | Publish test artifacts |
| test-publisher-b | Add/publish on hosted B | Verify cross-boundary isolation |
| test-operator | Lab-scoped repository config | Perform assigned config changes |
| test-no-role | No repository permissions | Verify anonymous/unauthorized behavior |

Do not reuse admin credentials for consumer/publisher tests. Issue tokens through secure channels and revoke them once lab work concludes.

## 4. Building Test Cases from Policies

### 4.1. Test Case Template

```text
Test ID:
Policy reference:
Identity:
Authentication method:
Repository/endpoint:
Action:
Resource/package:
Preconditions:
Expected result:
Actual result:
Evidence reference:
Pass/Fail:
```

Example:

```text
Test ID: AUTH-CONS-NEG-003
Identity: test-consumer
Endpoint: maven-releases-team-a
Action: publish artifact
Expected: denied
Precondition: identity only has browse/read on maven-public-team-a
Evidence: request timestamp, response, Nexus audit log
```

Test IDs should be unique within a test suite run. Never include passwords/tokens in test data or evidence.

### 4.2. Splitting Tests by Resource and Action

Do not write generic tests like "consumer has no write permissions." Split them into upload component, update metadata, delete component, change repository config, and edit role. A privilege may allow one operation while denying another; results must be explicit.

### 4.3. Defining Pass/Fail

- **PASS:** actual result matches expected result and evidence suffices to identify identity/resource/action.
- **FAIL:** an operation allowed by policy is denied, or an out-of-policy operation succeeds.
- **BLOCKED:** test could not execute due to environment, endpoint, or credential setup; must not be counted as PASS.
- **INCONCLUSIVE:** response cannot distinguish auth, routing, or resource lookup errors; requires additional evidence.

HTTP statuses can be altered or masked by reverse proxies/SSO gateways. Combine client output, Nexus logs, identity, and resource state.

## 5. Testing Consumers: Downloading Dependencies

Consumers typically have `browse`/`read` on a specific group or repository. Test in both directions.

### 5.1. Positive Tests

| ID | Operation | Expected Result |
| --- | --- | --- |
| CONS-POS-001 | Browse granted group | Succeeds |
| CONS-POS-002 | Download existing artifact | Succeeds |
| CONS-POS-003 | Resolve package using format's native client | Succeeds |
| CONS-POS-004 | Download granted private package | Succeeds |
| CONS-POS-005 | Use credentials via clean runner | Succeeds |

### 5.2. Negative Tests

| ID | Operation | Expected Result |
| --- | --- | --- |
| CONS-NEG-001 | Read out-of-scope hosted | Denied |
| CONS-NEG-002 | Read unassigned private repository | Denied |
| CONS-NEG-003 | Upload to hosted | Denied |
| CONS-NEG-004 | Delete artifact | Denied |
| CONS-NEG-005 | Change remote URL/group members | Denied |
| CONS-NEG-006 | Create user/role | Denied |

Do not test only the group endpoint. If policy requires consumers to access only one group, test direct access to member repositories to uncover unexpectedly broad `read` grants.

### 5.3. Testing with Real Clients

Maven consumers may use `settings.xml`/server credentials; npm uses `.npmrc`; Docker uses registry login; other clients have their own auth mechanisms. Perform resolve/pull using the exact runtime configuration, not only browse API calls.

Maven example:

```bash
mvn -s settings.xml -U dependency:resolve
```

npm example:

```bash
npm view @acme/example version --registry=https://nexus.example.internal/repository/npm-group/
npm ci
```

Docker example:

```bash
docker login nexus.example.internal:18445
docker pull nexus.example.internal:18445/platform/example:1.0.0
```

Endpoints are illustrative; use lab addresses and never print tokens when debugging.

## 6. Testing Publishers: Publishing Artifacts

Publishers are allowed to write to specific hosted repositories. Never assume publishing permission on one repository equals publishing permission across the entire instance.

### 6.1. Positive Tests

| ID | Operation | Expected Result |
| --- | --- | --- |
| PUB-POS-001 | Publish test artifact to assigned hosted | Succeeds |
| PUB-POS-002 | Re-read published artifact with readback identity | Succeeds |
| PUB-POS-003 | Publish new version per release policy | Succeeds |
| PUB-POS-004 | Upload using exact CI service identity | Succeeds |

### 6.2. Negative Tests

| ID | Operation | Expected Result |
| --- | --- | --- |
| PUB-NEG-001 | Publish to another team's hosted | Denied |
| PUB-NEG-002 | Push to proxy repository | Denied |
| PUB-NEG-003 | Change remote URL or group membership | Denied |
| PUB-NEG-004 | Delete release artifact | Denied if role lacks delete |
| PUB-NEG-005 | Create user or assign role | Denied |
| PUB-NEG-006 | Modify security realm/privileges | Denied |

Execute uploads only with harmless artifacts in a lab hosted repository. Negative upload tests against production repositories should not be the default.

### 6.3. Don't Test Only HTTP Upload

A successful upload does not prove consumers can install the package. After publishing:

1. Verify assets/components appear in the right hosted repository.
2. Read metadata/version/checksums.
3. Pull/download using a separate consumer identity.
4. Confirm package integrity and endpoint.
5. Record release ID, digest, and CI run.

For Maven, verify metadata/version and dependency resolution; for npm, verify metadata/tarball/integrity; for Docker, verify manifest/layers/digest. Other formats have their own semantics.

## 7. Testing Operators and Administrators

Operators are typically assigned to manage selected repositories; administrators may manage security or the entire instance. Split positive/negative tests by scope:

| Persona | Positive | Negative |
| --- | --- | --- |
| Repository operator | Edit assigned repository config in lab | Edit out-of-scope repos or realm/security if ungranted |
| Security administrator | Create user/role per approval | Publish artifacts if outside responsibility |
| Instance administrator | Administer instance per responsibility | Use admin credentials in consumer pipelines |

### 7.1. Testing High-Blast-Radius Changes

- Adding/removing group members;
- Changing proxy remote URLs or routing rules;
- Changing anonymous access permissions;
- Changing realm/LDAP/SSO configurations;
- Creating roles with wildcard/all-repository privileges;
- Granting `delete` or `repository-admin`;
- Creating/revoking users/tokens.

For each action, identify who is authorized to execute it and who approves it. Test configuration changes in the lab; never intentionally break shared endpoints to see who can edit them.

## 8. Checking Additive Permissions and Indirect Access Paths

This group of tests is frequently overlooked. A user may receive permissions from multiple sources:

- Directly assigned roles;
- Nested roles or roles including other roles;
- LDAP/SSO group mappings;
- Group repositories containing broader members than expected;
- Anonymous access or default permissions;
- Content selectors or selector-attached privileges.

### 8.1. Testing Role Composition

Design a read-only consumer, then check all direct/indirect roles. In the lab, add a write role to demonstrate additive permissions, then remove it and confirm the negative test passes.

| State | Expected Result on Upload Attempt |
| --- | --- |
| Read role only | Deny |
| Read + role with write on same hosted | Allow if write role is active |
| Write role removed, read only remains | Deny |
| External group mapping adds write | Allow if mapping is active; must detect and fix |

A restrictive role does not cancel privileges granted by another role. Total effective permissions must be evaluated.

### 8.2. Testing Repository Groups/Members

Group endpoints can route consumers to hosted/proxy members. Test:

1. Consumer reads allowed group.
2. Consumer cannot read other groups.
3. Consumer cannot directly access out-of-scope members if policy forbids.
4. Group membership changes do not expose out-of-policy repositories.
5. Direct member endpoints and group endpoints behave consistently with design.

### 8.3. Testing Anonymous Access

If anonymous access is enabled, test without sending credentials:

- Approved public groups/resources remain accessible per policy;
- Private hosted/release repositories expose neither metadata nor payloads;
- Write/delete/admin are always blocked;
- API/browse endpoints do not inadvertently disclose sensitive information.

Do not disable anonymous access in production to test without change approval. Record current state and policy before testing.

### 8.4. Testing Content Selectors

If your edition/version supports Content Selectors, create sample positive/negative paths:

- Artifact path matches selector: policy-allowed operations succeed;
- Similar-looking artifact that does not match: must be denied;
- Paths with uppercase/lowercase, URL encoding, or different format metadata: test real semantics;
- Selector attached to the right privilege and repository.

Do not assume selectors apply identically to browse, read, add, and delete across all formats. Consult version-specific docs and test each action.

## 9. Distinguishing 401, 403, and Other Results

| Result | Common Meaning | Next Check |
| --- | --- | --- |
| 401 Unauthorized | Unauthenticated or credentials rejected | Username/token, realm, expiry, endpoint, proxy auth |
| 403 Forbidden | Identity recognized yet insufficient permissions | Roles, privileges, scope, selectors |
| 404 Not Found | Resource does not exist or system hides existence | Package/path, repository, permission behavior, upstream |
| 405 Method Not Allowed | Method/API unsupported by endpoint | Client protocol, repository type, method |
| 5xx | Server/proxy/upstream/storage error | Nexus logs, reverse proxy, backend |

Never treat HTTP status as the sole conclusion: reverse proxies, SSO gateways, or security policies can alter responses. Combine server logs and resource state.

### 9.1. Investigation Workflow

1. Record timestamp, identity, source IP if available, endpoint, method, and resource.
2. Confirm the request reached the right Nexus instance/repository.
3. Check auth realm and credentials before editing roles.
4. List all direct/nested/external role mappings.
5. Check repository scope, group members, anonymous access, and selectors.
6. Reproduce with the exact client/identity in the lab.
7. Adjust minimal privileges; rerun positive and negative tests.
8. Save evidence and change records.

Do not grant temporary admin to make an error disappear. That both hides the root cause and expands the blast radius.

## 10. Authorization Tests by Format

### 10.1. Maven

Positive: consumer resolves dependencies from granted group; publisher deploys test artifact to assigned hosted.

Negative: consumer deploys; publisher deploys to a different release hosted; publisher deletes artifact if lacking delete; consumer browses out-of-scope private repositories.

Verify Maven client `settings.xml` server IDs match repository credentials, mirror URLs, and actual endpoints. Test with a clean local repository cache or uncached dependencies to avoid false conclusions when clients skip calling Nexus.

### 10.2. npm

Positive: consumer queries metadata/installs from npm group; publisher publishes test package to npm hosted.

Negative: consumer publishes; publisher publishes to another team's npm hosted; read-only identity edits repository or deletes packages.

Verify scoped registry mappings in `.npmrc`, `package-lock` resolved URLs, token paths, and tarball readback. An install from local cache does not prove Nexus authorized the request.

### 10.3. Docker

Positive: consumer logs in/pulls from group endpoint; publisher pushes image to assigned Docker hosted.

Negative: consumer pushes; publisher pushes to another hosted; consumer/publisher lacks permission to alter connectors, repository config, or delete artifacts.

Verify registry endpoint host/port, TLS, Docker Bearer Token Realm, namespace paths, manifests/layers, and digests. Use lab images—never test-push to public Docker Hub.

### 10.4. Raw or Other Formats

Identify the actual API/methods of the repository format. Do not extrapolate Maven permissions to raw, Conan, Conda, Composer, or RubyGems. If Nexus lacks a native format, tests must include the protocol service/adapter responsible for metadata and publish semantics.

## 11. Automating Regression Tests

Access-control tests should run whenever roles, privileges, repositories, group memberships, realms, or CI identities change.

### 11.1. Organizing Tests

- Fixed test data and package references in a lab repository;
- Dedicated credentials for each persona;
- Secrets pulled from a secret manager, never hard-coded;
- Clear positive/negative assertions;
- Log request IDs/timestamps and statuses, never printing tokens;
- Cleanup for lab artifacts if policy allows;
- Never run delete/admin mutations in production.

### 11.2. Test Runner Pseudocode

```text
for each test_case:
    identity = load_test_identity(test_case.identity)
    response = perform_action(identity, test_case.action, test_case.resource)
    assert response_matches(test_case.expected)
    record_evidence(test_case.id, identity.name, response.status, timestamp)

fail pipeline when:
    an allowed action is denied
    a forbidden action succeeds
    evidence is incomplete
```

Pseudocode illustrates logic; implementations must use supported clients/APIs. Do not invent an imaginary generic endpoint for every format.

### 11.3. Keep Tests from Modifying Policies

Test runners should be read-only toward role/repository configs. Creating users/roles or modifying group members belongs to separate provisioning/change jobs with explicit approvals and cleanup. If tests need fixtures, use a lab instance or isolated namespace/repository.

### 11.4. Preventing False Positives

- Use artifacts/versions absent from local caches when testing server reads;
- Confirm requests actually reached Nexus via server logs or request evidence;
- Use distinct identities for read and publish;
- Do not treat 404 as denial if the resource genuinely does not exist;
- For negative publish tests, verify the artifact does not appear afterward;
- For negative delete tests, confirm the component still exists;
- Do not retry infinitely causing lockouts or rate limits.

## 12. Evidence and Test Reports

A good report records:

| Field | Description |
| --- | --- |
| Test run ID | Unique ID of the test run |
| Nexus version | Version/edition |
| Test case ID | Positive/negative ID |
| Identity | Account name, containing no secrets |
| Role snapshot | Relevant roles/privileges |
| Endpoint/resource | Repository/path/package |
| Action | Browse/read/add/delete/configure |
| Expected/actual | Allow/deny and actual result |
| HTTP/client result | Status/error after scrubbing secrets |
| Server evidence | Audit/request log reference |
| Artifact evidence | Version, digest, or confirmation of continued existence |
| Verdict | PASS/FAIL/BLOCKED/INCONCLUSIVE |

### 12.1. Storing Evidence Safely

Never store passwords, tokens, `Authorization` headers, cookies, or private keys. Mask usernames if policy requires; for internal audits, usernames may be needed for traceability while report files must carry appropriate access controls. Retain logs per organizational retention rules.

### 12.2. Short Report Example

```text
Run: nexus-authz-regression-2026-11-30
Test: CONS-NEG-003
Identity: test-consumer
Resource: maven-releases-lab
Action: upload
Expected: denied
Actual: 403
Artifact exists after test: no
Verdict: PASS
Evidence: request-log-reference-123
```

The example is illustrative; actual statuses and log behavior depend on configuration. Confirm the upload request did not create an artifact before assigning PASS.

## 13. Hands-On Exercise: Verifying Consumer, Publisher, and Operator

### Lab Prerequisites

- A Nexus lab with one Maven hosted, one Maven proxy, and one Maven group;
- Dedicated consumer, publisher A, publisher B, operator, and admin users;
- Test artifacts containing no real data;
- Permission to view audits/logs or request evidence from the instructor;
- HTTPS and credentials provided securely.

### Step A — Lock Down the Policy

| Identity | Allowed | Forbidden |
| --- | --- | --- |
| consumer-a | Read group A | Upload/delete; read repo B |
| publisher-a | Publish hosted A | Publish hosted B; delete; config |
| publisher-b | Publish hosted B | Publish hosted A; delete; config |
| operator | Change assigned group/repo config | Manage security realm/instance admin |
| admin | Lab admin tasks | Never share credentials with workloads |

### Step B — Run Positive Cases

1. `consumer-a` downloads a test dependency from group A.
2. `publisher-a` deploys a test package to hosted A.
3. `publisher-b` deploys a test package to hosted B.
4. `operator` makes an assigned lab configuration change, then verifies via readback.
5. Save log/timestamp/artifact references.

### Step C — Run Negative Cases

1. `consumer-a` attempts to publish to hosted A.
2. `publisher-a` attempts to publish to hosted B.
3. `publisher-a` attempts to delete a test release artifact.
4. `consumer-a` attempts to read repository B.
5. `publisher-a` attempts to change group membership.
6. `operator` attempts to manage users/realms if lacking security admin role.

For each case, record the response and inspect resource state afterward. If any forbidden action succeeds, mark FAIL and preserve evidence; do not edit roles before recording the baseline.

### Step D — Test Additive Permissions

In the lab, add a broad role to `consumer-a`. Rerun the upload negative test. If upload succeeds, record the additive permission; remove the broad role and retest to verify denial. Never modify roles of production users.

### Step E — Verify via Client

Use the Maven client with separated read/publish configs. Use a clean cache and test dependencies/artifacts to ensure requests reach Nexus. Check both the group endpoint and direct hosted endpoints where policy requires.

### Step F — Summarize

| Metric | Result |
| --- | --- |
| Positive cases passed | Enter count |
| Negative cases passed | Enter count |
| Forbidden actions succeeded | Enter count |
| Allowed actions denied | Enter count |
| Blocked/inconclusive | Enter count and reasons |
| Roles/privileges needing fixes | List |
| Re-test run ID | Enter |

**Pass criteria:** all allowed cases succeed; all forbidden cases are denied; no unintended artifacts exist; additive permissions/group memberships are verified; evidence suffices for reproduction.

## 14. Common Testing Pitfalls

| Issue | Cause | Fix |
| --- | --- | --- |
| Negative test returns 404, unclear whether deny or missing | Package does not exist or Nexus hides resource | Create fixture beforehand, cross-check logs and resource state |
| Consumer reads outside scope | Role/nested role/group/anonymous too broad | Recompute effective permissions, revoke out-of-policy grants |
| Publisher cannot publish | Missing privilege, wrong hosted/endpoint, or auth | Check credentials first, then format-specific privileges |
| Test passes due to local cache | Client skipped calling Nexus | Use clean cache or uncached artifact |
| UI test passes yet CLI fails | Different client endpoint/auth | Test exact client and workload config |
| 401 fixed by adding roles | Authentication error mistaken for authorization | Check realm/token before roles |
| 403 fixed with admin token | Masks real missing permission | Reproduce with target identity and grant minimal privilege |
| Delete test loses artifacts | Accidentally run on production or uncontrolled cleanup | Use lab, backup fixtures, and change windows |
| Evidence lacks identity/timestamp | Logs uncorrelated | Add run ID, request ID, and synchronized timestamps |
| External mapping changes after test | Directory/group sync timing mismatch | Snapshot mappings and rerun after sync |

## 15. Checklist Before Releasing Access-Control Policies

- [ ] Policy clearly states identity, repository, action, and scope.
- [ ] Consumer positive read tests pass.
- [ ] Consumer write/delete/admin negative tests are denied.
- [ ] Publisher publishes to assigned hosted repository.
- [ ] Publisher publishing to other hosted repositories is denied.
- [ ] Publisher delete/config/security negative tests pass.
- [ ] Operator modifies only in-scope configurations.
- [ ] Group memberships/direct member endpoints checked.
- [ ] Direct/nested/external role grants computed.
- [ ] Anonymous access and content selectors tested if enabled.
- [ ] Tests run using the required Maven/npm/Docker clients.
- [ ] Caching does not cause false positives.
- [ ] 401 and 403 analyzed at the right layer.
- [ ] No unintended artifacts left after negative tests.
- [ ] Audit evidence contains no secrets.
- [ ] Regression suite can rerun after role/repository changes.
- [ ] Owner, approval, review date, and rollback exist.

## 16. References

Cross-check against your running Nexus Repository version/edition:

1. [Sonatype — Roles and Privileges](https://help.sonatype.com/en/roles-and-privileges.html): roles, privileges, and repository access.
2. [Sonatype — User Management](https://help.sonatype.com/en/user-management.html): users and role assignments.
3. [Sonatype — Content Selectors](https://help.sonatype.com/en/content-selectors.html): content filtering if supported by version.
4. [Sonatype — Realms](https://help.sonatype.com/en/realms.html): authentication realms.
5. [Sonatype — REST APIs](https://help.sonatype.com/en/rest-apis.html): APIs by version.
6. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny-by-default, and authorization checks.
7. [OWASP — Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/): designing access control tests.

APIs, privilege names, and UI may change across Nexus releases. Check official documentation for your exact version/edition before applying to production.

## 17. Summary

Verifying authorization requires both positive and negative tests. Consumers must download dependencies within scope without publishing/deleting; publishers must release to assigned hosted repositories without writing to other teams or administering repositories; operators must only modify assigned configurations. Broad admin permissions must be kept separated from workloads.

Effective permissions can come from multiple roles, external group mappings, anonymous access, and group/member access paths. Therefore, test with the exact identities and clients, verify artifact state after negative actions, separate authentication errors from authorization errors, and save secret-free evidence. Once these tests become a regression suite for every access-control change, new policies can be evaluated by real behavior rather than UI configuration alone.
