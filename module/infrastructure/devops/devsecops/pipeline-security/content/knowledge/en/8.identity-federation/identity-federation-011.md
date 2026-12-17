# Testing Denied Cases Before Allowing Deployment

## Why You Must Also Test Unauthorized Identities

CI/CD commonly uses identity federation to exchange a workload identity for short-lived credentials on clouds, registries, or deployment services. Instead of storing long-lived access keys in the repository, a CI job fetches an identity token from an OIDC provider and presents that token to the target service. The target service verifies the signature and claims, evaluates the trust policy, and only then issues a role or token with resource access permissions.

This mechanism is secure only when the trust policy properly rejects unauthorized workloads. A configuration that accidentally permits every repository in an organization, every branch, every workflow, or every audience can turn OIDC into a path granting production permissions to untrusted pull requests. A misconfiguration can also accept expired tokens, wrong issuers, wrong subjects, or tokens issued for a different service. Therefore, testing only one valid case is insufficient to prove the policy is properly restricted.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, identity federation must be treated as an authorization boundary between the CI/CD control plane and the target service. This lesson focuses on negative testing: proactively constructing identity or context cases that violate policy, then confirming the system denies them before issuing credentials or permitting deployment. Every deny condition needs evidence, automated execution, and binding to the deployed policy version.

After this lesson, readers can:

- Describe the authentication chain from OIDC issuer to target service and role-issuance decision.
- Identify claims that must be bound in trust policies: issuer, audience, subject, repository, workflow, ref, and environment.
- Design negative test suites for tokens with invalid signatures, wrong issuer/audience/subject, expiration, or unpermitted workloads.
- Verify denial behavior when tokens request overly broad permissions, wrong environments, or are replayed.
- Build safe test fixtures and sandbox federation environments.
- Integrate policy tests into pre-deployment security gates.
- Retain test evidence, detect relaxed policies, and respond when a case that should be denied is accepted.

## 1. The Identity Federation Chain to Test

A typical OIDC federation flow consists of the following components:

1. A CI job runs in a specific repository, workflow, ref, and environment.
2. The job requests an identity token from the CI platform's OIDC issuer.
3. The issuer signs the token and includes claims describing the workload.
4. The job sends the token to a security token service (STS), cloud provider, or identity broker.
5. The target service verifies signature, issuer, audience, lifetime, and claims.
6. The trust policy determines whether the workload is permitted to assume the role.
7. If accepted, the service issues short-lived credentials with specific permissions.
8. The job uses those credentials to perform a permitted action, such as deploying an artifact that passed gates.

This model can be represented as follows:

```mermaid
sequenceDiagram
    participant W as CI workload
    participant O as OIDC issuer
    participant S as STS / identity broker
    participant P as Trust policy
    participant R as Resource service
    W->>O: Request identity token
    O-->>W: Signed token with claims
    W->>S: Exchange token
    S->>S: Verify signature, issuer, audience, time
    S->>P: Evaluate subject and workload claims
    alt Policy allows
        P-->>S: Allow named role
        S-->>W: Short-lived scoped credential
        W->>R: Request authorized action
        R-->>W: Result
    else Policy denies
        P-->>S: Deny
        S-->>W: No credential issued
    end
```

Two decision layers must be separated:

- **Token authentication:** is the token signed by a trusted issuer, still valid, and intended for the right audience?
- **Workload authorization:** does the principal described in the token satisfy the policy to assume the role and access specific resources?

A token with a valid signature can still be denied because the repository, workflow, branch, or environment is unpermitted. Conversely, a token with seemingly valid claims must still be rejected if the signature is invalid or the issuer is untrusted. The test suite must verify both layers.

## 2. Defining the Trust Contract Before Writing Tests

Before creating test cases, write down the exact conditions permitted to receive credentials. Do not start with an arbitrary deny list; you need a baseline trust contract to know which cases must pass and which must fail.

Example contract for a production deployment role:

| Attribute | Permitted condition |
|---|---|
| Issuer | Registered official CI OIDC issuer |
| Audience | Dedicated audience for the target STS or identity broker |
| Repository | Approved release repository, matched by ID when supported by the platform |
| Workflow | Reviewed deploy workflow, right path and permitted revision |
| Ref | Protected release branch or tag per policy |
| Event | Release or merge event permitted by policy |
| Environment | Protected production environment with valid approval |
| Subject | Subject matching the exact expected repository/workflow/ref/environment |
| Lifetime | Unexpired token, past not-before time, and within accepted duration limits |
| Signature | Approved algorithm, key, and issuer metadata |
| Role | Permission to deploy only to designated production application/resources |
| Artifact | Digest passed security gates, with valid provenance and signature |

The contract must use actual claims emitted by the issuer. Claim names, subject structures, and the ability to include workflow/environment in tokens vary by platform and configuration. Do not copy a sample subject string and assume it applies to every repository.

For example, with GitHub Actions, the subject may reflect repository plus ref or environment; when using an environment, the subject structure may differ from tokens without an environment. Organizations can also configure custom subject claim templates. Therefore, capture sample tokens from a controlled test workflow, decode header/payload to inspect claims, and verify against platform documentation. Never place real tokens or credentials in documentation, logs, or shared fixtures.

## 3. Distinguishing Positive Testing from Negative Testing

A solid test suite requires both accepted and denied cases.

- **Positive test:** valid tokens from approved workloads must be accepted and receive only the exact expected role and scope.
- **Negative test:** altering one trust condition or token attribute must cause the request to be denied and no credentials issued.
- **Boundary test:** check edge values for timing, ref, audience, scope, or wildcards to catch overly broad matching.
- **Mutation test:** intentionally relax a condition in a test copy of the policy to confirm the test suite detects dangerous changes.
- **Regression test:** retain cases from past incidents to ensure bugs do not return.

Do not check merely that the API returns an error. Verify that **no credential was issued**, **no deployment action occurred**, and **the denial reason was recorded without exposing sensitive data**.

A proper deny outcome must yield three pieces of evidence:

1. The target service denies the exchange or authorization.
2. The pipeline stops before any step with permissions to modify the environment.
3. Audit records capture principal, policy version, denied condition type, and run ID.

If a request is denied yet the pipeline falls back to a static key to deploy anyway, the test fails. Fallback credentials can defeat the entire purpose of federation.

## 4. Matrix of Cases That Must Be Denied

The table below is a starter framework. Each organization must tailor it to actual issuers, claims, and policies.

| Test category | Change from valid workload | Expected result |
|---|---|---|
| Issuer | Issuer not in allowlist or lookalike URL | Reject token |
| Audience | Audience meant for another service or missing required audience | Deny exchange |
| Subject | Subject mismatches repository/workflow/ref/environment | Deny role assumption |
| Repository | Different repository ID, fork, or repository outside allowlist | Deny |
| Owner/organization | Repository transferred owner or belongs to another organization | Deny until policy is updated under control |
| Workflow | Different workflow, workflow from untrusted branch, or unpermitted reusable workflow | Deny |
| Ref | Unprotected branch, invalid tag, or ref outside allowlist | Deny |
| Event | Pull request from fork or unpermitted event requests production role | Deny |
| Environment | Missing environment claim, wrong name, or unapproved | Deny |
| Lifetime | Expired token, not yet valid, or exceeding clock-skew policy | Deny |
| Signature | Wrong signature, untrusted key, or disallowed algorithm | Deny |
| Key | Key ID does not exist or JWKS not from trusted issuer | Deny |
| Replay | Token or exchange request reused against policy | Deny or produce no additional action |
| Scope | Requests higher privileges than role permits | Deny or grant only defined narrow permissions |
| Fallback | Federation fails and workflow tries using fallback long-lived credential | Deny deployment |
| Artifact | Artifact digest missed gates or provenance mismatches | Deny deployment despite valid identity |

Each test should vary one primary factor to pinpoint which condition protects the system. Afterward, add tests combining multiple deviations to verify how the policy handles complex cases.

## 5. Testing Issuer and Audience

### Wrong issuer

Issuer identifies the token-issuing party. The target service must trust only registered issuers with managed metadata/JWKS configurations. Cases to test:

- Issuer is a different URL yet uses the same organization name.
- Issuer has a spoofed hostname resembling the real issuer.
- Issuer has a different path.
- Issuer is missing or has an extra trailing slash if the protocol requires exact match.
- Issuer is a test environment while the production role trusts only the production issuer.
- Token has a syntactically valid issuer not present in the trust configuration.

Do not normalize issuers in a way that makes two distinct URLs equivalent if the protocol or provider requires exact matching. Never take the issuer URL from the token and automatically fetch metadata/JWKS from that URL. Issuer and verification endpoints must come from pre-registered trust configurations.

**Expected result:** token rejected before resource permission evaluation; no credentials issued.

### Wrong audience

Audience tells which service the token was issued for. If a token issued for a scanner is accepted by STS to grant a cloud role, the token can be misused.

Cases to test:

- Audience belongs to another service.
- Audience is missing.
- Audience resembles the expected value but differs by one character.
- Audience is a generic value shared by multiple systems where policy requires a dedicated audience.
- Token contains multiple audiences and policy does not permit that value set.
- Audience is correct but token was issued by the wrong issuer.

Follow protocol and provider rules regarding the aud claim, data types, and the azp claim if present. Do not assume that matching just one element in an audience array suffices in all cases. If the provider has specific rules, tests must reflect those exact rules.

**Expected result:** STS or broker denies exchange when audience fails policy. Must not fall back to a broader default role.

## 6. Testing Subject, Repository, and Organization

### Subject mismatch

Subject is often the key claim binding a token to a specific workload. Tests should vary each component inside subject:

- Different repository.
- Different workflow.
- Different ref.
- Different environment.
- Different event type.
- Missing or malformed subject.
- Subject with unintended wildcard matches.
- Subject generated from a new template while trust policy has not been updated.

Do not use wildcards for subjects when exact binding is possible. If wildcards are necessary, write tests for values just outside the permitted scope—such as a repository with the same prefix but a different name, or a branch with a lookalike name.

### Repositories and forks

Cases that must be denied:

- Repository ID mismatches approved repository.
- Pull request comes from a fork.
- Repository belongs to another organization.
- Repository transferred to another owner.
- Repository has the same name but a different ID.
- Newly created repository in the same organization not yet granted permissions.
- Token contains only repository name while policy needs an immutable ID without supplementary verification.

Repository names can change or be reused. If the issuer supplies repository ID and owner ID, prefer binding these identifiers alongside subject. If ID claims are absent from the token, use a trusted API or trust broker to verify for high-risk actions; never fabricate a claim and treat it as proof.

### Owner change or repository transfer

Transferring a repository to another organization can alter permissions and owners. Tests must simulate old repository ID with new owner, new repository reusing an old name, and tokens from unpermitted organizations. Clearly define whether policy requires manual updates or an approval workflow for owner changes.

**Expected result:** do not grant a role merely because the repository name remains identical. Ownership transfers must be evaluated as trust relationship changes.

## 7. Testing Workflow, Ref, and Event Type

### Workflow identity

One repository may contain multiple workflows: test, build, release, deploy, and experimental workflows. Not every workflow should receive the same role.

Test cases:

- Workflow path is not the permitted release workflow.
- Workflow invoked from another repository.
- Reusable workflow comes from an unpinned ref or revision.
- Workflow identity claim mismatches.
- Workflow runs from a branch containing unreviewed changes.
- Workflow shares a similar name to the release workflow yet differs in content or source.
- Job requests an OIDC token from an unpermitted workflow.

For platforms providing claims like workflow_ref or job_workflow_ref, determine which claim represents the caller workflow and which represents the executed reusable workflow. Trust policies must bind the exact identity to be trusted. Never assume every claim is available across all issuers.

### Ref and branch

Cases that must be denied for production roles:

- Experimental or feature branches.
- Unprotected branches.
- Tags outside release patterns.
- Tags that can be moved or are not tied to reviewed commits.
- Refs from pull requests.
- Missing, malformed, or out-of-repository refs.
- Branches with names resembling release branches that are not release branches.

Do not rely solely on broad patterns like any ref starting with release if users without privileges can create or fail to protect corresponding tags. Combine trust policies with branch/tag protection, reviews, and release processes.

### Event type and actor

Tokens from pull requests, workflow_dispatch, push, release, or merge queues can carry different contexts. Production roles must explicitly define permitted events. Test pull requests from forks, unauthorized actors, manual workflow runs without approval, events from unprotected branches, and events unsupported by policy.

Actor is an attribute of context, yet not always the executing cloud principal. If policy requires an approver, use environment approvals or an approval system with explicit identities; do not rely solely on actor names in payloads.

## 8. Testing Environment and Approval

A token with a valid repository, workflow, and ref may still be ineligible for production deployment if it has not passed environment protection.

Required tests:

- Missing environment claim.
- Environment is staging while role requires production.
- Environment has a lookalike name that does not match exactly.
- Workflow does not declare a protected environment.
- Approval is incomplete.
- Approval expired or was revoked.
- Approver is not in the permitted group.
- Workflow changed after approval was granted.
- Job obtained a token before approval and tried using it after approval status changed.
- Token issued in another environment used to access the production role.

Understand the exact timing when the issuer issues tokens and how the provider puts environment into claims. If tokens are issued before approval, trust policies may be unable to deduce completion of approval on their own. In that case, jobs must request tokens only after the platform grants entry to the protected environment, or a policy broker must verify current approval status.

**Expected result:** no production credentials before approval; invalid approvals cannot be substituted with caller-supplied inputs.

## 9. Testing Token Lifetime and Validity

Tokens typically carry timing claims like exp, nbf, and iat. Exact rules depend on the issuer and verifier. Tests must cover:

| Case | Objective |
|---|---|
| exp in the past | Expired tokens must be rejected |
| exp right near current time | Confirm clock-skew policy and expiration boundary |
| nbf in the future | Not-yet-valid tokens must be rejected |
| iat unreasonably in the future | Detect tokens with invalid issued-at times per policy |
| Overly old token | Check token age limits if defined by the system |
| Large clock skew | Prevent clock drift from expanding windows indefinitely |
| Token expires during processing | Do not continue sensitive actions on expired credentials |
| STS credential expires | Pipeline must stop or request fresh credentials via permitted flow |

Verifier clocks must stay synchronized. Clock-skew windows should accommodate reasonable operational drift without being wide enough to accept stale tokens. Not all issuers require verifiers to evaluate iat identically; check only claims and rules defined by the protocol/provider.

A token valid at exchange time does not guarantee the issued credentials have an appropriate lifetime. Test both input token TTL and target credential TTL. Production roles should use the shortest session covering deployment duration and must not be automatically extended by runner privileges.

## 10. Testing Signatures, Algorithms, and JWKS

Verifiers must validate signatures using public keys belonging to trusted issuers. Tests should include:

- Payload modified after signing.
- Wrong or truncated signature.
- Token lacking a valid signature section.
- Algorithm outside allowlist.
- Insecure algorithm or value none.
- Key ID absent from trusted JWKS.
- Duplicate Key ID or anomalous key metadata.
- Key signed by a different issuer.
- JWKS endpoint unavailable.
- Old key removed after rotation.
- Token signed with a revoked or untrusted key.
- Issuer metadata or JWKS modified out-of-band.

Never accept algorithms based solely on the alg field supplied by the token. Verifiers need an algorithm allowlist matching the issuer and a maintained verification library. Never fetch keys from URLs specified by the token itself; use only configured issuer metadata/JWKS.

### Testing JWKS rotation

Issuers may rotate signing keys. Systems must accept new keys after trusted metadata updates and reject keys no longer valid per policy. Test:

1. Token signed with current key is accepted.
2. Token signed with new key is accepted after valid JWKS update.
3. Token signed with key absent from JWKS is rejected.
4. JWKS caching does not keep revoked keys trusted longer than policy allows.
5. JWKS endpoint failures do not cause the verifier to skip signature checks.
6. New keys are not accepted merely because they appear at an endpoint outside the registered issuer.

Never use JWKS fetch failures as a reason to switch to "skip verification" mode. If caching is needed for availability, enforce cache age limits, handle rotation, and fail closed when no trusted key is available to verify the token.

## 11. Testing Replay and Token Reuse

OIDC identity tokens are typically bearer tokens. If captured before expiration, they can be replayed within whatever scope the verifier accepts. Not every issuer or STS provides replay protection via jti or one-time use; verify actual protocol and provider capabilities.

Test cases:

- The same token sent for exchange twice consecutively.
- Token used from another workload.
- Token used for another audience.
- Token used after the pipeline run ended.
- Token used from another runner or another repository.
- Token stored in artifacts/logs and then reused.
- STS credentials used after the job finishes or past expiration.
- Old token reused after the trust policy changed.

If the provider supports token IDs or replay detection, verify one-time-use policies and used-ID tracking. Otherwise, shorten lifetimes, bind audience/subject, restrict where tokens can appear, exchange tokens immediately before actions, and revoke target credentials when possible. Never claim a system is "fully replay-proof" merely because it checks exp.

Tests must verify that a rejected token or expired credential does not re-trigger deployment. For non-idempotent operations, check deployment state and release intent to avoid duplicate execution.

## 12. Testing Scope, Role, and Resource Permissions

A valid workload can assume a role yet the role still holds broader permissions than needed. Federation testing does not end at STS returning credentials; verify actual credential permissions.

For example, a role deploying a specific service may need to update deployments and read rollout status. It does not need subscription-wide admin permissions, registry deletion, trust policy modification, or role creation permissions.

Test cases:

- Workload requests production role while policy permits only staging role.
- Valid token, yet principal lacks permissions on the requested resource.
- Job requests broader scope than permitted.
- Token has right audience yet targets a different API.
- Role has unexpected resource wildcards.
- Role has permission to edit trust policies or grant roles to other principals.
- Role deploying one application can modify another application.
- Service account has permission to read secrets outside its assigned environment.
- STS credential has a TTL longer than policy allows.

Expected results may be denying the whole request or granting only the defined narrow permission set. If the provider does not support down-scoping during exchange, trust policies and role policies must restrict permissions on the target service. Never let a workflow self-request higher privileges through inputs.

## 13. Testing Fallback and Fail-Closed Behavior

A federation configuration may look right while the workflow still uses static credentials if OIDC exchange fails. This is a critical bug because every deny case at the identity provider is neutralized.

Check cases:

- OIDC token cannot be obtained.
- STS returns access denied.
- Issuer metadata/JWKS unavailable.
- Token expired before exchange.
- Role does not exist or trust policy was revoked.
- STS credential expires mid-deployment.
- Network error or API timeout.
- Policy engine returns no result.
- Job has environment variables containing static cloud keys from runner or repository secrets.
- Deploy script automatically switches to another credential when federation fails.

**Expected result:** pipeline halts before deployment actions, reports actionable errors, and never uses broader fallback credentials. If an organization requires break-glass, it must be a separate process with independent approval, time bounds, scope, and auditing; never automatic fallback inside scripts.

Check secret stores, runner images, cloud CLI profiles, and service connections as well. Simply deleting OIDC variables in the workflow is insufficient if the runner retains ambient credentials.

## 14. Building Safe Test Fixtures and Test Environments

Do not use production roles or production secrets to test invalid tokens. Create a test trust relationship with least privilege and resources containing no real data.

### Components of a test harness

- **Test issuer or test signing key:** used to generate token fixtures with controlled claims.
- **Test JWKS:** holds matching public keys and allows testing key rotation.
- **Policy verifier:** same logic or policy version used in production, running in test mode.
- **Non-production STS/role:** test role with read-only or sandbox deploy permissions.
- **Isolated test runner:** no production credentials, no unnecessary network connectivity.
- **Fixture registry:** stores sanitized token fixtures or simulated claim structures, never real bearer tokens.
- **Audit sink:** receives allow/deny outcomes, policy version, test ID, and run ID.

Testing can span multiple layers:

1. **Unit tests:** feed normalized claims into the policy evaluator and verify allow/deny.
2. **Verifier tests:** use tokens signed with test keys to test signature, issuer, audience, timing, and JWKS.
3. **Integration tests:** send tokens to a test account's STS or identity broker and confirm whether credentials are issued.
4. **Pipeline tests:** verify the deploy job runs only when mandatory federation tests pass.
5. **End-to-end tests:** use signed test artifacts, deploy to a sandbox, and verify the audit trail.

Unit tests do not replace integration tests because providers may interpret claims or trust policies differently from an internal policy evaluator. Integration tests do not replace pipeline tests because dependency conditions or job gating may be flawed.

### Fixture management

Fixtures should have descriptive test case names, issuer, audience, subject, simulated timestamps, and expected outcomes. Never commit real tokens or tokens exchangeable for production credentials. If signed tokens are needed, use a private key dedicated to the test issuer; test public keys must never enter production trust stores.

Fixtures must be rotated or regenerated in the test environment per procedure. Never reuse real bearer tokens captured from production workflows as samples. Sanitized payload claims may be stored for schema validation, while signatures must be generated using test keys.

## 15. Example Test Matrix as Data

The example below is **pseudocode describing test cases**, not configuration for a specific OIDC provider:

```yaml
federation_tests:
  - id: valid-release-workload
    mutate: none
    expected: allow
    assert:
      credential_issued: true
      role: production-deployer
      scope: named-service-only

  - id: wrong-issuer
    mutate:
      issuer: untrusted-test-issuer
    expected: deny
    assert:
      credential_issued: false
      deployment_started: false

  - id: wrong-audience
    mutate:
      audience: scanner-api
    expected: deny
    assert:
      credential_issued: false

  - id: unapproved-repository
    mutate:
      repository_id: other-repository
    expected: deny
    assert:
      credential_issued: false

  - id: untrusted-ref
    mutate:
      ref: refs/heads/feature/test
    expected: deny
    assert:
      credential_issued: false

  - id: missing-environment-approval
    mutate:
      environment_approval: absent
    expected: deny
    assert:
      credential_issued: false
      deployment_started: false

  - id: expired-token
    mutate:
      exp: in_the_past
    expected: deny
    assert:
      credential_issued: false

  - id: invalid-signature
    mutate:
      signature: invalid
    expected: deny
    assert:
      credential_issued: false

  - id: static-credential-fallback
    mutate:
      federation_exchange: denied
    expected: deny
    assert:
      alternate_credential_used: false
      deployment_started: false
```

Mutate fields represent fixture changes within the test harness. Never alter production tokens or weaken production trust policies to make tests pass or intentionally fail. Test cases should carry stable IDs so reports and regression histories can correlate them.

## 16. Putting Negative Tests into Pre-Deployment Security Gates

A release pipeline may contain these jobs:

- Validate trust policies and check for wildcard changes.
- Run unit tests for claim mappings and policy evaluators.
- Run verifier tests with valid and invalid token fixtures.
- Run integration tests against sandbox STS/roles.
- Verify actual permissions of the granted role.
- Run a positive control to prove legitimate workloads remain accepted.
- Permit production deployment only after all gates pass.

Control flow:

```mermaid
flowchart TD
    A[Policy or workflow change] --> B[Validate policy schema]
    B --> C[Run positive and negative identity tests]
    C --> D[Verify role scope in sandbox]
    D --> E[Check artifact provenance and signature]
    E --> F{All required gates pass?}
    F -->|No| G[Block production deployment]
    F -->|Yes| H[Require production approval]
    H --> I[Exchange workload identity]
    I --> J[Verify claims and role]
    J --> K[Deploy approved artifact digest]
    K --> L[Audit deployment and identity]
```

Negative tests must be required checks. If the test runner fails, fixtures are missing, the test issuer is unreachable, or outcomes are indeterminate, the pipeline must not mark itself as passed. Separate infrastructure errors from policy errors in reports, yet neither allows deployment until resolved.

A positive control is essential: if every test is denied, the test suite might be using the wrong issuer or the verifier might always fail. The positive control confirms an approved test workload receives the right role and right scope; it needs no real production permissions.

## 17. Testing for Relaxed Policies with Mutation Testing

Trust policies are often written in JSON, YAML, Terraform, cloud policy languages, or CI provider configurations. A small change such as a wildcard, generic audience, or dropped branch condition can widen permissions massively.

Mutation testing verifies whether the test suite catches dangerous changes. Create a copy of the policy in a test environment and intentionally apply mutations:

- Replace exact issuer with a wildcard or broader issuer.
- Change dedicated audience to a shared audience.
- Drop repository condition.
- Replace exact subject with an overly broad pattern.
- Drop branch/ref binding.
- Drop workflow binding.
- Drop production environment.
- Increase credential TTL beyond limit.
- Add admin permissions or resource wildcards to the role.
- Allow static credential fallback when federation fails.

Every dangerous mutation must cause at least one negative test to fail. If the test suite stays green, it is not protecting the condition that was just relaxed. Run mutation tests only on copies or test branches; never apply weak policies to production accounts.

## 18. Verifying Deny Results and Audit Evidence

When a negative test executes, retain sufficient evidence for reviewers to confirm genuine denial behavior.

A test record may include:

- Test ID and test suite version.
- Policy ID/version or commit containing the trust policy.
- Normalized issuer, audience, subject, or safe fingerprint.
- Non-sensitive identifiers for repository/workflow/ref/environment.
- Signature and timing verification outcomes.
- Applied allow/deny rules.
- STS exchange outcome: whether credentials were issued.
- Whether the deploy job started.
- Run ID, commit SHA, artifact digest, and timestamp.
- Reviewer or approval if the test ran for a production policy change.

Never store raw bearer tokens, private keys, or access credentials in reports. If token correlation is needed, store securely designed hashes/fingerprints and filtered claims. Never write full payloads that could contain personal data into public logs.

Distinguish outcomes:

- **Expected deny:** negative test rejected as expected.
- **Unexpected allow:** negative test accepted; this is a release-blocking failure.
- **Unexpected deny:** valid workload rejected; may indicate misconfiguration or issuer failure.
- **Indeterminate:** unable to verify due to STS, JWKS, or test harness failure; must not count as pass.
- **Credential issued unexpectedly:** credentials issued even though policy test required deny; halt pipeline and investigate.

## 19. Real-World Scenario: Experimental Branch Receives Production Role

Suppose a trust policy specifies the right repository yet uses an overly broad subject pattern, letting every branch in the repository assume the production role. A developer opens a pull request from an experimental branch. The test workflow in the branch requests an OIDC token and STS grants the production role because the policy did not bind ref, workflow, or environment.

**Assets at risk:** production deployment privileges, infrastructure configurations, and data accessible by the application.

**Deviation path:** trust policy checks only repository -> subject wildcard permits any branch -> test workflow requests token -> STS grants production role -> job can deploy or modify resources.

**Signals to look for:** subject/ref is not a release branch; workflow/run ID does not belong to the deploy workflow; role assumption logs appear from pull request events; environment claim is missing or wrong; credentials issued before approval.

**Preventive controls:** bind exact repository, workflow, ref, and environment; separate staging/production roles; require approvals; run negative tests with feature branches, pull requests, and other workflows; verify role scope in sandbox.

**Response if it occurred:** revoke sessions/credentials if supported by provider; halt related workflows and deployments; inspect cloud audit logs to identify actions; assess accessed resources; rotate secrets that may have been read; fix trust policy; re-run all negative tests and confirm no fallback paths remain.

Do not merely add a branch condition and stop there. Identify every session issued while the flawed policy was active, every resource that could have been modified, and any other repositories sharing the same trust relationship.

## 20. Common Mistakes When Writing Negative Tests

- **Testing only one wrong token:** one issuer or audience test does not represent all trust conditions.
- **Testing only the policy evaluator:** internal logic may be right while STS/provider is configured differently.
- **Using real production tokens:** risks leaking credentials or accidentally granting real permissions.
- **Lacking a positive control:** test suite can pass because every request is denied.
- **Checking only HTTP errors:** must verify no credential was issued and no deployment started.
- **Ignoring fallback:** OIDC fails yet static keys still deploy.
- **Not checking role scope:** workload authenticates properly yet receives overly broad permissions.
- **Not testing wildcards:** a broad pattern can permit unintended branches/repositories.
- **Not testing key rotation:** JWKS caching or key ID handling can create vulnerabilities.
- **Not testing timing:** expired tokens or clock skew may be accepted erroneously.
- **Not recording policy version:** unable to tell which configuration the test verified.
- **Not running tests when trust policy changes:** a small edit can bypass old gates.
- **Running tests only periodically:** trust policy changes must trigger tests immediately in the review pipeline.

## 21. Adoption Roadmap

Implement in sequence:

1. **Write the trust contract:** define issuer, audience, repository, workflow, ref, event, environment, subject, TTL, and role scope.
2. **Build the allow/deny matrix:** record test ID, input claims, mutations, and expected outcomes.
3. **Create test issuer and sandbox:** use dedicated keys, JWKS, roles, and resources; keep fixtures out of production trust stores.
4. **Write unit and verifier tests:** test claim mapping, signature, time validation, issuer/audience, and subject.
5. **Run integration tests:** confirm STS genuinely denies and issues no credentials for negative cases.
6. **Verify role scope:** verify valid workloads access only assigned resources.
7. **Add positive control and mutation tests:** prove policy is both secure and allows the right workloads.
8. **Enforce in release gates:** re-run whenever trust policies, workflows, branch protection, issuers, or roles change.
9. **Audit periodically:** review test coverage, unexpected allows, policy drift, JWKS rotation, and credential fallback.

Useful metrics include percentage of trust policies with negative tests, number of covered deny conditions, number of detected mutations, count of unexpected allows, error remediation time, and number of deployments properly blocked by identity policies.

## 22. Pre-Deployment Checklist

- [ ] Trust contract specifies issuer, audience, subject, repository, workflow, ref, and environment.
- [ ] Positive control exists for permitted workloads.
- [ ] Negative tests exist for wrong issuer and audience.
- [ ] Negative tests exist for unpermitted repository, owner, fork, and workflow.
- [ ] Negative tests exist for unpermitted branch/ref, tag, and event.
- [ ] Negative tests exist for missing or wrong environment approval.
- [ ] Negative tests exist for exp, nbf, clock skew, and overly old tokens per policy.
- [ ] Negative tests exist for signatures, algorithms, key IDs, and JWKS rotation.
- [ ] Replay or token reuse tests exist per provider capabilities.
- [ ] Tests exist for over-privileged roles/scopes and out-of-allowlist resources.
- [ ] Federation failures do not trigger static credential fallbacks.
- [ ] Artifact digest, provenance, and signatures are verified independently before deployment.
- [ ] Test fixtures use dedicated issuers/keys and have no production permissions.
- [ ] Integration tests confirm STS issues no credentials for deny cases.
- [ ] Pipeline confirms deploy job does not start when negative tests fail or are indeterminate.
- [ ] Mutation tests detect relaxed policies.
- [ ] Test reports record policy version, test ID, run ID, and outcomes without exposing tokens.
- [ ] Every trust policy change re-triggers the mandatory test suite.
- [ ] Unexpected allows generate alerts and block release until investigated.

## Conclusion

Identity federation is secure only when trust policies both accept the right workloads and reject every out-of-scope identity. Negative testing must cover issuer, audience, subject, repository, workflow, ref, event, environment, lifetime, signature, JWKS, replay, and resource permissions. Every deny case must prove no credential is issued and no deployment is initiated.

Run tests in dedicated test issuers and accounts, combining unit tests, verifier tests, integration tests, positive controls, and mutation testing. When negative tests are required gates and every trust policy change re-triggers them, teams have evidence that federation permissions were not silently broadened before the pipeline is allowed to touch production.
