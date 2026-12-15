# Positive security tests: verifying valid security behavior

## 1. What is a positive security test?

In this lesson, a positive security test is a test case that confirms the system executes the required security behavior properly when inputs, identity, permissions, and state are all valid according to policy.

For example: a person who has completed authentication per policy, has permission to view invoices of organization A, and uses a valid session must be able to read the exact invoice granted. The test case also checks that the system preserves the right identity, limits data fields, and creates audit evidence when required.

The goal does not stop at "the feature works." A successful response that uses the wrong identity, returns too much data, or bypasses a mandatory mechanism still fails the security requirement.

In the Requirements Testing chapter of the Security Requirements module, positive security tests connect specifications to evidence on a concrete implementation. They help detect both overly strict security controls that prevent legitimate users from doing their work and successful flows operating with wrong security properties.

After this lesson, learners can:

- Select valid scenarios from requirements and acceptance criteria.
- Design the minimum data, identities, and permissions needed for each case.
- Write checks for authentication, authorization, data, logging, and recovery.
- Distinguish business outcomes from control-effectiveness evidence.
- Report results and scope limitations without over-extrapolating.

The requirement IDs, APIs, thresholds, and data in this lesson are design examples. They must be replaced by the system's actual policies and criteria; they are not universal thresholds mandated by a standard.

## 2. Distinguishing from easily confused concepts

| Concept | What it describes | Example |
| --- | --- | --- |
| Positive security test | Expected behavior under valid conditions | Authorized user reads the exact granted resource |
| Negative security test | Behavior under invalid conditions or prohibited actions | User A cannot read B's invoice |
| PASS or FAIL | Result of comparing observations against a case's expectations | A positive test FAILS because a valid user is denied |
| Positive finding | How a tool or report labels a discovery | Tool reports a weakness requiring verification |
| False positive | Finding reports an issue, but evaluation confirms it does not actually exist within the assessed scope | Erroneous alert about a configuration |

A negative test denied per policy can PASS. A positive test receiving HTTP 200 can still FAIL if it returns the wrong data. The test category name does not determine the outcome.

Security test cases need to cover both allowed and prohibited conditions. OWASP WSTG addresses verifying positive and negative requirements across control groups such as identity, authentication, access, cryptography, and audit during development activities. [Source: OWASP WSTG v4.2 — Introduction](https://wstg.owasp.org/v4.2/2-Introduction/).

### Valid flows must also have security conditions

Compare two ways of checking:

~~~text
Overly narrow business check:
  Call the invoice read API and confirm HTTP 200 is received.

Positive security test:
  Use a valid identity and session with the exact right permissions.
  Call the invoice read API within the granted scope.
  Confirm the right resource, right data fields, and right processing identity.
  Check the audit event per the requirement.
  Record the policy version and evaluated implementation.
~~~

The second approach yields clearer evidence, yet still does not prove all unauthorized access is blocked. That part requires counterpart cases and supplementary assessment methods.

## 3. From requirement to valid test case

Start with four questions:

1. Which behavior must the system allow?
2. Which conditions make that behavior valid?
3. Which security properties must still hold when the behavior succeeds?
4. Which evidence allows a conclusion?

Example:

| Component | Illustrative content |
| --- | --- |
| Objective | Isolate invoice data between organizations |
| Risk | Incorrect identity or permission mapping returns out-of-scope data |
| Requirement | SEC-AUTHZ-21: users only read invoices belonging to the granted organization and permissions |
| Acceptance criterion | User with permission reading a valid invoice receives the right resource and allowed field set |
| Positive test | POS-AUTHZ-01: A-reader reads invoice INV-A-01 of A |
| Evidence | Test identity, effective permissions, response, correlation ID, audit if required |

If a requirement merely says "authorize properly" without a way to determine valid permissions, clarify the specification. Do not use the application's current state as the definition of what is right.

### Selecting classes of valid conditions

"Valid user" is not a single value. Consider different groups that may take separate logic paths:

- Individual users, administrators, and machine identities.
- Read-only roles, editors, and approvers.
- Direct grants and group-based grants, if supported by the system.
- Resources with different owners that are all legitimately granted.
- API paths, UIs, and background jobs within the requirement's scope.
- New sessions and valid sessions across states permitted by policy.

Select representatives based on risk and architecture. You do not need to multiply every variable into all combinations, but you must know which combinations remain unverified.

## 4. Designing fixtures and environments

A fixture is a controllable set of initial state: accounts, permissions, sessions, resources, and configuration needed for the test case.

With the invoice example:

| Object | State |
| --- | --- |
| Organization A | Has synthetic invoice INV-A-01 |
| Organization B | Has synthetic invoice INV-B-01 with clearly distinguishable data |
| A-reader | Individual account, active, read-only permission at A |
| B-reader | Individual account, active, read-only permission at B |
| Policy | Approved authentication and authorization version for the environment |
| Audit | Event source and evidence retrieval location configured |
| Run ID | Unique value to distinguish data and events across cases |

### Using the right permissions for the behavior to prove

A privileged account may be needed to create fixtures, but the action under test must use the exact identity being evaluated. If an admin is used to prove a read-only user can access an invoice, the result does not answer the read-only role's requirement.

Separate the data-preparation identity from the action-execution identity. Likewise, post-case cleanup permissions must not accidentally ride along with the client under test.

If running multiple accounts, use separate sessions and cookie jars. A client still holding an admin session from setup can make all business assertions pass while the executing identity is already wrong.

### Checking preconditions against an authoritative source

Before executing, confirm:

- Accounts and resources belong to the right scope.
- Least-privilege grants are effective.
- The session was created via a flow matching the case's objective.
- Expected data is known from an independent fixture.
- Required dependencies are ready and configuration matches the evaluated deployment.

If preconditions cannot be established, the result should be a setup error or BLOCKED per team convention. Do not mark PASS because "there was no response contradicting the requirement."

The environment need not mirror production in every detail, but mechanisms relevant to the conclusion must be representative. If security filters are disabled or all permission decisions are replaced by an allow-all mock, conclusions apply only within the layer under test.

## 5. Complete test case: read-only user views own invoice

### 5.1. Verification contract

**ID:** POS-AUTHZ-01.

**Related requirements:**

- SEC-AUTHZ-21: read data matching identity, permissions, and organization.
- SEC-DATA-08: return only the allowed field set for the read role.
- SEC-AUDIT-05: in-scope read operations must have an audit event within at most 60 seconds under normal operating conditions.

**Preconditions:** A-reader has a valid session, permission to read INV-A-01, and no administrative privileges. INV-A-01 is created from a synthetic fixture with known expected values.

**Action:** use A-reader's session to request reading INV-A-01 via the in-scope API.

~~~http
GET /api/invoices/INV-A-01 HTTP/1.1
Host: billing.test
Authorization: Bearer <session-token-of-A-reader>
X-Correlation-ID: <run-id>
Accept: application/json
~~~

Paths, domains, and tokens here are illustrative placeholders only.

Expected response under the hypothetical contract:

~~~json
{
  "id": "INV-A-01",
  "organizationId": "A",
  "number": "TEST-A-001",
  "total": 1250000,
  "currency": "VND"
}
~~~

### 5.2. Required assertions

| Property | Check |
| --- | --- |
| Contract success | Status and content type match the API contract |
| Right resource | Invoice ID, organization, and values match the independent fixture |
| Right field set | Returned key set matches the allowed list for the role, with no out-of-contract internal fields |
| Right identity | Processing context and audit correlate back to A-reader |
| Right action | Audit reflects invoice read, right object, and success outcome |
| Right timeliness | Action event is retrievable within the defined 60-second window |
| Evidence data minimization | Report contains no live tokens or data outside test purpose |

Do not capture the entire actual response and save it as the new expected result on every run. Doing so can legitimize an API starting to return an extra sensitive field.

If the API has allowed dynamic fields, specify checking rules for each field. For example, response timestamps must be valid within the case's window, rather than skipping all metadata checks because "it changes often."

### 5.3. Pseudocode for Arrange–Act–Assert

The snippet below illustrates the concept, not a runnable test suite. Helpers must be implemented according to the actual architecture and framework.

~~~text
runId = newTestRunId()
fixture = provisioner.createInvoiceReaderFixture(runId)

try:
    session = identity.signInByApprovedFlow(fixture.reader)
    requireFixture(session.principalId == fixture.reader.id)
    requireFixture(effectiveRights(fixture.reader) == fixture.expectedRights)

    startedAt = monotonicClock.now()
    response = invoiceApi.read(
        id = fixture.invoice.id,
        session = session,
        correlationId = runId
    )

    assert response.status == 200
    assert response.contentType matches agreedJsonContract
    assert response.body.keys == fixture.allowedResponseFields
    assert response.body.id == fixture.invoice.id
    assert response.body.organizationId == fixture.organization.id
    assert response.body.number == fixture.invoice.number
    assert response.body.total == fixture.invoice.total
    assert response.body.currency == fixture.invoice.currency

    event = awaitMatchingAudit(
        correlationId = runId,
        action = "INVOICE_READ",
        resourceId = fixture.invoice.id,
        deadline = startedAt + 60 seconds
    )

    assert event.actorId == fixture.reader.id
    assert event.organizationId == fixture.organization.id
    assert event.result == "SUCCESS"

    recordEvidenceWithoutCredentials(runId, response, event)
finally:
    provisioner.cleanupOwnedFixture(runId)
~~~

Status code 200, event names, and fields belong to the example's hypothetical contract. When implementing, use the product's actual contract.

Waiting for audit is bounded by a fixed deadline measured from the chosen milestone. Each poll must not reset the 60 seconds; otherwise, the case could wait much longer and still report passing. You may stop early once a matching event arrives, but you must check event contents rather than merely checking "a log exists."

If an error occurs during cleanup, record it separately without masking the original assertion failure. Cleanup must also be scoped to data created by the run, avoiding altering another case's fixtures.

### 5.4. Appropriately scoped conclusions

If all assertions pass, you can conclude A-reader read the exact INV-A-01 through the tested API path and related properties passed per evidence.

You cannot yet conclude the API has no authorization flaws, all organizations are isolated, or unauthorized users are always blocked. A system that skips permission checks entirely can still return the right data for this valid request; counterpart cases and supplementary evaluations are needed to distinguish that.

## 6. Positive tests for authentication and sessions

### Valid authentication flow

A case may set the objective: an active user completes the approved authentication mechanism and receives a session representing the right identity.

Key steps:

1. Create a test account with the appropriate status and authentication method.
2. Execute the actual login flow within scope.
3. Complete additional factors or steps required by policy.
4. Receive the session and use it to call a granted feature.
5. Verify the subject, required session attributes, and audit from trusted sources.

Assertions may include:

- The established identity matches the test account.
- Permissions and scope are no broader than the approved fixture.
- Session attributes meet the versioned policy.
- Secret information is not placed into responses or logs outside the contract.
- The granted feature works properly when using the newly created session.

If you only decode a token's payload without verifying its source and validity, visible fields are not enough as authentication evidence. Verification must match the real mechanism, such as signature verification sources or authoritative session state.

### Checking transport channels in valid flows

You can observe the login and session usage flow to confirm credentials are transmitted over the prescribed protected channel. OWASP WSTG guides checking credential transport during login and session use while noting that having encryption does not by itself prove all security properties are met. [Source: OWASP WSTG v4.2 — Credentials Transported over an Encrypted Channel](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/04-Authentication_Testing/01-Testing_for_Credentials_Transported_over_an_Encrypted_Channel/).

If the architecture terminates TLS at the gateway, client–gateway observations support conclusions only for that segment. Other segments within the requirement need corresponding evidence.

### Limits of a successful login case

Completing MFA successfully does not prove MFA is enforced on every access path. A user receiving a valid session also does not prove forged, expired, or revoked sessions will be denied. Those scenarios need separate cases.

In a positive test, an assertion like "the response does not contain a password" is still appropriate. The positive classification here rests on the valid condition and behavior being tested, not on whether an assertion is phrased affirmatively or negatively.

## 7. Positive tests for authorization

Instead of using one admin case for every feature, build a matrix of behaviors actually granted.

| Identity | Valid condition | Allowed action | Properties to preserve |
| --- | --- | --- | --- |
| Read-only user A | Has read permission on resource in A | View granted invoice | Right data, right fields, no transition to edit |
| Processing staff | Assigned and invoice is in editable state | Edit granted fields | Only allowed fields change, right actor |
| Approver | Has permission, satisfies separation-of-duties policy | Approve valid invoice | Right state, right person, audited |
| Worker identity | Has permission to execute the right job type | Process valid assigned job | Right data scope, no unnecessary admin privileges |
| User granted via group | Effective group membership | Perform feature permitted to group | Accurate permission and organization mapping |

Each row can lead to multiple concrete cases. The matrix helps detect overly restrictive configuration, wrong group mapping, or an integration path failing to propagate user context properly.

For instance, newly granted and effective authorization must allow the grantee to perform the corresponding behavior. To test properly, define the effective-time milestone and synchronization limit permitted by the requirement; do not add unlimited retries to wait until the system eventually accepts.

For separation-of-duties workflows, select a valid approver different from the creator. If the fixture uses the creator themselves, the case no longer represents a permitted condition under that policy.

## 8. Positive tests for data protection

### Exporting data according to purpose and permission

A user with export permission is allowed to generate and download an export. The case must confirm:

- Filters and scope match the granted permissions.
- Record set, data fields, and format match the contract.
- Recipients or delivery destinations are the chosen right targets.
- Storage and download flows meet specified protection conditions.
- Background jobs, if any, retain the right permission context at required timestamps.

An export containing all needed data yet accompanied by an extra internal field is still a failure. Checking expected field sets or approved schemas is usually more valuable than searching only for a few known forbidden fields.

### Writing and reading data through encryption mechanisms

An integration case can use an authorized service identity to write synthetic data and read it back via a permitted application flow. It checks valid data usability and business integrity through the protection mechanism.

To conclude that an encryption requirement passes, appropriate supplementary evidence is needed regarding active configuration, key mechanisms, and storage scope. Reading back the right data does not prove the data is encrypted; failing to find plaintext strings in one file is also insufficient to prove an appropriate encryption mechanism.

Do not use storage-store admin permissions in place of application permissions and conclude the application flow is right. The objective is to test the exact identity and mechanism specified by the requirement.

## 9. Positive tests for logging and audit

A valid case such as updating an invoice can simultaneously check audit requirements, provided criteria are clearly linked.

Example POS-AUDIT-02:

1. An authorized editor modifies a granted field on a synthetic invoice.
2. Confirm the business change takes effect exactly once per the operation contract.
3. Find the event by the run's correlation ID and resource ID.
4. Check actor, action, outcome, timestamp, and required context.
5. Check that data prohibited by the audit policy is not logged.

If the event infrastructure delivers at least once with retries, distinguish duplicate deliveries from one logical event. Do not assume "exactly one log line" unless the contract truly requires it and the implementation guarantees it.

Evidence must match the current case's action. An old event with the same action name does not prove the new run was recorded. Correlation IDs should combine with object, identity, and appropriate timing rather than relying solely on a client-supplied string.

When audit arrives late, checks must maintain the agreed time limit. If over the limit, the latency criterion fails even if the event appears later. If the evidence source cannot be accessed, explicitly record that the audit property could not be verified instead of inferring a pass from the business response.

## 10. Positive tests for recovery

Within this lesson's scope, a positive test for recovery means successfully executing a supported recovery procedure with backups and access permissions meeting preconditions. Testing corrupted backups, lost keys, or failed dependencies belongs to other supplementary scenarios.

A case may include:

- Preparing synthetic data with a defined consistency point.
- Creating a backup via a supported procedure.
- Executing recovery in a designated verification environment.
- Accessing the service with a valid identity and performing a representative function.
- Checking data, permissions, and security configuration post-recovery.
- Measuring elapsed time and data loss interval per requirements.

If a drill starts with a simulated incident, the recovery flow is still the behavior the system was designed to support in that scenario. Clarify the classification so readers do not confuse "positive" with the system always being in normal state.

For RTO and RPO, define the start milestone, business-readiness milestone, and recoverable-data milestone before running. Successfully restoring a database while admin permissions revert to default config or users cannot perform business functions does not satisfy the full secure-recovery requirement.

## 11. Choosing the appropriate test level

Positive security tests can exist at multiple levels; each level answers a different part.

| Level | What it can verify | Common limitations |
| --- | --- | --- |
| Unit | Function or policy returns right result for valid conditions | Does not prove real access paths call the right function |
| Component / integration | Application connects properly to IdP, decision point, data store, or audit | May not cover gateway, clients, and every deployment path |
| End-to-end | Valid identity performs business operation across the in-scope component chain | Time-consuming, harder to diagnose, still covers only selected scenarios |
| Operational verification | Configuration and observability stay right in the target environment | Requires controlling data and impact of verification actions |

There is no mandatory universal ratio across levels. Choose based on where controls are enforced, risk, and maintenance cost.

For example, with an MFA requirement: a unit test of the session-attribute mapping function does not prove the real application configured the IdP properly and did not bypass security filters. At least integration or end-to-end coverage suited to the desired conclusion is needed.

Conversely, cramming every data variant into end-to-end tests makes suites slow and hard to analyze. Many variants can be tested at lower levels while keeping representative end-to-end flows for critical boundaries.

The OWASP Developer Guide notes that checks must be selected and tailored to the application and organizational requirements. Referencing a guide does not mean every case fits or an entire checklist must be applied verbatim. [Source: OWASP Developer Guide — WSTG](https://devguide.owasp.org/en/06-verification/01-guides/01-wstg/).

## 12. Ensuring test cases can detect deviations

### 12.1. The oracle must be independent of potential flaws

A test oracle is the basis for determining the right result. For POS-AUTHZ-01, the oracle consists of fixture data, granted permissions, and the response contract.

If the system takes the organization from a client header and the test also uses that same header as the expected result, both sides can be wrong together. Use a fixture source where it is already known where the user is truly authorized.

Similarly, do not take an identity self-reported in the response as sole proof that authentication ran. Cross-check against the session-creation flow and appropriate trusted observation sources.

### 12.2. Inspecting the cause of a PASS

A valid case can PASS even when a control is disabled. Common causes:

- The test account has more permissions than intended.
- The actual request used another account's token or cookie.
- A mock always returns an allow decision.
- Test configuration bypasses the security mechanism.
- The tested path is a public endpoint different from the endpoint requiring protection.
- Cache or leftover fixtures return data matching the expected result.

Remedies are confirming preconditions, isolating clients and data, retaining configuration version info, choosing boundary-appropriate assertions, and having suitable counterpart cases.

For example, with the same invoice read operation, a separate case using an unauthorized user must be denied per contract. That case belongs to prohibited-condition testing; it checks the ability to distinguish allowed from disallowed. There is no need to turn a positive test into a chain testing every attack in one function.

### 12.3. Using data that distinguishes errors

If all invoices share the same value and all organizations share one test account, returning the wrong resource may not make the test FAIL.

Use identifiers and values distinguishable across organizations, resources, and runs. Compare record sets or fields against defined criteria rather than merely checking "list is non-empty."

For time measurements, use an appropriate measurement source. Monotonic clocks help measure intervals within a test process; cross-system events also require clear timestamp conventions, clock skew handling, and correlation.

### 12.4. Retries must not hide failures

Polling to wait for an asynchronous result within an agreed limit is acceptable. However:

- Do not automatically sign in as admin when the test user is denied.
- Do not skip security assertions after a number of failures.
- Do not alter data or permissions to force an operation to succeed.
- Do not delete failed runs from reports just because a rerun passed.
- Do not extend the deadline after every poll.

If a rerun is needed due to infrastructure errors, keep the trace of the first run and its cause. Repeated instability must be analyzed rather than dismissed as default noise.

## 13. Tracing results through the development lifecycle

A case should maintain the link chain:

~~~text
Risk / protection objective
  -> versioned requirement
  -> acceptance criteria
  -> positive test and fixture
  -> component, policy, deployed build
  -> evidence and result
  -> finding, remediation, and re-verification
~~~

Reports can use a template:

~~~text
Test: POS-AUTHZ-01
Requirement: SEC-AUTHZ-21 v2
Acceptance criterion: AC-AUTHZ-21-01
Scope: Invoice detail read API, read-only role in organization A
Environment / build / policy: identifiers stored alongside evidence
Identity and fixture: safe references, without credentials
Expected: right resource, field set, identity, and audit per contract
Observed: actual results and access-restricted evidence links
Result: PASS / FAIL / BLOCKED
Limitations: no conclusion yet for out-of-scope roles or access paths
Related finding: finding ID if any
~~~

A failing positive test must be classified: product denied a legitimate user, wrong identity mapping, wrong data returned, audit failed, or incorrect fixture. Do not label every failure a vulnerability, yet do not ignore usability failures of security controls either.

In a pipeline, fast cases can check every change; integration or end-to-end cases run at appropriate milestones. Release gates must tie to agreed risks and criteria.

When adding a worker, changing an IdP, altering a cache, opening an endpoint, or changing permission policies, assess whether existing cases remain representative. Old results do not automatically prove new components or access paths.

A metric like "100% positive tests PASS" must be accompanied by case count, scope, and criteria set. It does not prove 100% of security requirements are verified, much less prove no vulnerabilities exist.

## 14. Common design mistakes

| Mistake | Consequence | Adjustment |
| --- | --- | --- |
| Checking only HTTP 200 | Misses wrong identity, wrong data, and audit | Check properties linked to the requirement |
| Using admin for all cases | Does not prove least-privilege roles work properly | Use minimum permissions for the action under test |
| Reusing a client holding an old session | Action is not performed by the intended identity | Separate sessions and verify actual identity |
| Identical data for A and B | Returning the wrong resource can still PASS | Use distinguishable synthetic data |
| Mocking all security decisions | Proves only that the system works when always allowed | Bound conclusions and add suitable integration checks |
| Checking only a few forbidden fields | Misses newly exposed sensitive fields | Validate against approved schema or allowed field set |
| Matching audit on action name alone | May mistake old events | Correlate identity, resource, run, and time |
| Infinite waits or retries | Masks threshold breaches and hangs tests | Keep fixed deadlines, record full outcomes |
| Enabling security features without using real flows | Has configuration without enforcement evidence | Test across the exact boundaries being evaluated |
| Interpreting PASS as absence of vulnerabilities | Concludes beyond the evidence | State scope clearly and combine supplementary methods |

## 15. Practice: designing a positive security test suite

For the invoice export feature, build at least the following valid cases:

1. An authorized user completes the authentication flow and receives a session with the right identity.
2. A read-only user views the exact granted resource and field set.
3. A user with export permission creates and downloads an export within scope.
4. A worker identity processes a valid job using granted permissions.
5. A valid operation generates an audit event with the right content and timeliness.
6. A supported recovery procedure returns data and functionality to a state satisfying requirements.

For each case, record requirement ID, criterion, preconditions, fixture, action, assertions, evidence, and conclusion limits. Point out the counterpart cases or other evaluations needed to detect bypassed controls; do not attribute those conclusions to positive tests without evidence.

Positive security tests are valuable when proving that legitimate users and components perform the right work, with the right permissions, on the right data, under defined protections. They are one part of verifying security requirements and must sit alongside prohibited scenarios, error conditions, and design reviews to form a fuller conclusion.
