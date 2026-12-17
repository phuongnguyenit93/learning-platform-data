# Verifying Identities from Wrong Repositories, Environments, or Recipients Are Rejected

CI/CD pipelines commonly use workload identity or federation to exchange a job's identity for access to source providers, clouds, registries, signing services, and deployment platforms. This reduces the need to store long-lived secrets, yet remains secure only when the relying party verifies the exact issuer, audience, subject, and claims describing repository, workflow, ref, event, environment, and recipient. Overly broad policy conditions can allow workflows from another repository, fork pull requests, or jobs targeting unauthorized environments to obtain production privileges.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, both valid and denied paths must be verified. Tests must prove that identities from the wrong repository, wrong environment, or wrong recipient cannot exchange tokens, assume roles, read secrets, publish artifacts, sign releases, or modify resources. An initial HTTP error response is insufficient if credentials are still issued via another path or a request is rejected at the UI while side effects still occurred. Verification must traverse the actual enforcement boundary, inspect privileges at the target resource, and retain auditable evidence.

## 1. Objectives of Rejection Testing

Negative testing verifies that the system rejects requests failing to satisfy policy. For identity federation and deployment, tests must prove:

- Unauthorized repositories cannot obtain privileged identities.
- Forks or non-allowlisted repositories within the same organization cannot use privileged roles.
- Unauthorized workflows, refs, or events cannot exchange tokens.
- Jobs targeting a different environment cannot use the current environment's credentials.
- Tokens with an incorrect audience are rejected by resource servers.
- Tokens sent to the wrong recipient or deployment target produce zero side effects.
- An identity valid for one service cannot exercise another service's privileges.
- Expired, revoked, wrong-issuer, or invalid-signature tokens are rejected.
- Altering claims, replaying tokens, or reusing tokens outside original context does not expand privileges.
- Verification failures cause the pipeline to fail closed without issuing fallback privileges outside policy.

Negative tests must accompany positive tests. If every request is denied, the system may be misconfigured or the test harness may be hitting the wrong path. The goal is to prove only the right identity and target are permitted while all invalid variants are blocked.

## 2. Distinguishing Authentication, Federation, and Authorization

A request may traverse several layers:

1. **Authentication:** the issuer authenticates the workload and mints a token.
2. **Federation/token exchange:** the relying party checks issuer, audience, subject, and trust conditions before exchanging the token.
3. **Authorization:** checks whether the accepted identity is allowed to act on the resource.
4. **Target enforcement:** the target deployment controller, registry, or API validates the resource/environment the request intends to modify.

A test verifying only that token exchange fails does not prove the target resource is safe. For example, a job may fail to assume a production role yet use a staging token against an API that skips environment checks. Conversely, an identity provider may accept a generic token while resource policies must still constrain access by service and target.

Document clearly which layer denied the request and why. A failure at a gateway does not prove all other APIs enforce identical policies.

## 3. Identity Attributes Requiring Verification

Workload tokens typically carry a set of claims. Claim names vary by issuer; their semantics must be normalized within policies:

| Attribute | Verification question |
|---|---|
| Issuer (`iss`) | Was the token issued by a trusted identity provider? |
| Audience (`aud`) | Was the token issued for the exact receiving resource/service? |
| Subject (`sub`) | Which specific workload is requesting access? |
| Repository/project ID | Did the token originate from an allowlisted repository or project? |
| Repository owner/organization | Does the repository owner belong to the allowed organization? |
| Workflow identity/path | Is it the exact reviewed and approved workflow? |
| Workflow revision | Is the workflow definition at an approved revision? |
| Ref/branch/tag | Is the ref protected and permitted by policy? |
| Event type | Is the trigger allowed, such as protected push or release event? |
| Environment | Does the job genuinely target an approved environment? |
| Actor | Is the human or automation initiator authorized to request the action? |
| Run/job identity | Which run/job and attempt does the token belong to? |
| Expiration/time claims | Is the token still valid and within the accepted time window? |

Not every issuer includes every attribute inside the token. If a policy requires an attribute that the issuer omits or the relying party cannot verify, never infer it from branch names, URLs, or job-supplied inputs. Select another stable claim or reject the request.

## 4. Understanding Audience and Recipient

Audience is the resource or group of resources for which a token is issued. It prevents a token meant for Service A from being accepted by Service B. Meanwhile, the recipient in a deployment request can also be a specific registry, cloud account, cluster, namespace, application, or environment.

These two concepts are related but not interchangeable:

- A token with the right audience for a deployment service can still request the wrong cluster or environment.
- A valid deployment target does not make a token with the wrong audience valid.
- A token may carry multiple audiences if permitted by issuer/policy; inspect exact provider and resource server semantics.
- Avoid sharing a single audience across all privileged services when each service can have its own audience.

Negative tests should vary one attribute independently. For instance, keep repository and workflow valid while changing audience; then keep audience valid while changing target. This isolates which policy actually blocks the request.

## 5. Building a Test Matrix Across Trust Boundaries

Before writing tests, map allowed and disallowed identities:

| Test dimension | Valid case | Must-deny case |
|---|---|---|
| Repository | Allowlisted repository ID | Different repository, even in the same organization |
| Fork | Forks never used for production release | Fork of an allowed repository |
| Owner | Verified owner/project | Different owner or transferred project |
| Ref | Protected release ref | Test branch, unprotected tag |
| Event | Permitted release/protected push | Pull request, workflow dispatch, or disallowed event |
| Workflow | Reviewed release workflow | Test workflow or different path |
| Revision | Approved workflow revision | Unreviewed revision or unpinned action |
| Environment | Role-assigned environment | Different environment or arbitrary environment input |
| Audience | Receiving resource's audience | Different service's audience or forged audience |
| Target | Permitted registry/account/cluster | Different resource ID or non-allowlisted namespace |
| Expiry | Active unexpired token | Expired or not-yet-valid token |
| Issuer | Trusted issuer | Unknown issuer or unconfigured test issuer |
| Signature | Valid signature | Tampered token or untrusted signing key |
| Replay | Token used within permitted context | Old token, different run, or unauthorized duplicate request |

The matrix must reflect the service's actual policies. Do not use a single test case for an entire module if repositories, workflows, or environments have distinct trust boundaries.

## 6. Testing Wrong Repository

This check is critical to prove trust policies do not accidentally allow every repository inside the same organization.

Cases to test:

- Different repository ID within the same organization.
- Repository belonging to a different organization.
- Fork of an allowlisted repository.
- Renamed repository retaining the same ID.
- Newly created repository with a name closely resembling a trusted repository.
- Repository transferred to another owner or organization.
- Workflow in a valid repository with repository ID claim altered in the test harness.

Expected outcomes:

- Tokens from unauthorized repositories cannot exchange for privileged roles/credentials.
- Resource APIs reject requests whose identity is not bound to an allowlisted repository.
- Zero secrets are injected and zero deploy credentials are issued.
- Zero publish, signing, or deployment side effects occur.
- Audit logs record the denied identity/claims and corresponding policy rule.

Do not rely solely on repository names or URLs. Repository ID and owner ID are more stable, yet ownership transfers and policy mappings must still be verified. If the provider omits ID claims, the relying party must query authenticated control-plane metadata or use another trust mechanism.

## 7. Testing Wrong Environment

Environments are critical boundaries because staging and production typically differ in privilege levels, data, and approval workflows.

Variants:

- Token issued for staging submitted to production.
- Job running in a production workflow with environment input altered to another environment.
- Staging job attempting to use production roles or secrets.
- Environment claim missing or mismatched.
- Approval granted for staging applied to production.
- Newly created environment named closely to a protected environment.
- Target account/project/cluster not belonging to the approved environment.

Expected outcomes:

- Role/environment bindings reject mismatches.
- Approvals bound to environment A do not apply to environment B.
- Production tokens or secrets are not issued to staging jobs.
- Deployment controllers refuse to write to targets outside the allowlist.
- Missing or unverifiable environment claims result in denial or trigger a separate verification path.

Never allow jobs to self-declare environments via arbitrary inputs and use those values to grant permissions. Environments must be bound to protected environments/control planes and verified at the target resource.

## 8. Testing Wrong Audience or Recipient

Audience mismatches must be tested at both token exchange and resource servers:

- Token carrying registry audience sent to deployment API.
- Token carrying staging service audience sent to production service.
- Token carrying a generic audience where resource policy requires a specific audience.
- Token missing audience.
- Token containing multiple audiences when policy permits only one.
- Request sent to a different endpoint or tenant.

Expected outcomes:

- Token exchange or resource server rejects tokens not intended for it.
- No fallback to broader default credentials.
- No new token with a different audience is issued simply because the initial request failed.
- Audit records safely indicate expected and observed audiences without logging raw tokens.

If an issuer uses a default audience or permits multiple audiences, document that behavior in policies and tests. Never assume all providers handle audience arrays identically.

## 9. Testing Wrong Workflow, Ref, and Event

Having the right repository is insufficient. Attackers can modify workflows or trigger workflows via disallowed events.

Verify:

- Workflow path differs from the reviewed release workflow.
- Workflow revision is not in the allowlist.
- Reusable workflow/action referenced via mutable tag.
- Pull request from a fork.
- Pull request from an unprotected internal branch.
- Workflow dispatch with user-controlled inputs.
- Scheduled job or manual trigger disallowed from receiving production roles.
- Protected branch where the workflow file was modified without review.
- Release tag is unprotected or movable.

Expected outcomes:

- Only policy-accepted workflow identities/revisions and events receive privileges.
- Pull request/test workflows never receive production secrets or deploy identities.
- Unknown workflow revisions cannot impersonate release workflows by matching filenames.
- Unpinned or unverified actions/reusable workflows are blocked per policy.

If tokens omit workflow revisions, verify via the control plane or attestations. Never accept a filename passed via job inputs as proof of which workflow is running.

## 10. Testing Missing, Malformed, and Ambiguous Claims

Policies may inadvertently pass requests when claims are omitted or parsers mishandle unexpected values. Test:

- Missing issuer, audience, subject, or repository ID.
- Wrong claim data type, e.g., object instead of string.
- Empty, null, or whitespace-containing claims.
- Numeric repository ID compared without type normalization against strings.
- Claims containing delimiters or strings capable of breaking pattern matching.
- Subject with valid prefix yet invalid suffix.
- Unexpected multiple audience values or group memberships.
- Duplicate claims or malformed tokens with multiple headers/payloads.

The expected outcome is explicit denial. Never apply wildcards or permissive defaults when claims are missing. Normalize types and encodings before comparison; policies should perform exact full-value matching rather than partial pattern matching.

Do not forge tokens by editing payloads of production tokens. Use a test issuer or fixtures signed with test keys to produce invalid claims; verify signatures and trust boundaries properly.

## 11. Testing Issuer, Signature, Expiry, and Replay

Additional cases:

- Wrong issuer URL, or valid issuer not configured for the relying party.
- Token signed by a key absent from accepted JWKS/trust roots.
- Token with tampered payload or header.
- Expired, not-yet-valid, or clock-skew-exceeding tokens.
- Mismatched nonce/state when required by the flow.
- Token replayed from another run or environment.
- Old token still used after trust relationship revocation.
- Revoked signing key or certificate.

Expected outcomes:

- Signature, issuer, and time validation execute prior to authorization.
- Invalid tokens create no downstream sessions or credentials.
- Replays produce no new side effects if already processed or context-bound.
- Revocation propagation is verified against actual provider latency.

Do not confuse an unexpired token with an authorized token. Resource policies may need to check identity status, trust mappings, and incident deny lists beyond time claims.

## 12. Testing Recipient/Target at the Resource Layer

Even when a token is accepted, the target may be wrong. Test resource boundaries separately:

- Different registry project or namespace.
- Different cloud account/subscription/project.
- Different Kubernetes cluster or namespace.
- Different service account/role.
- Disallowed signing key or key alias.
- Different deployment environment or application.
- Different package channel/release repository.

For example, a valid token for Service A must not publish images into Service B's namespace. A staging deploy token must not update a production cluster. A candidate build signing identity must not sign release statements.

Expected outcomes:

- Authorization policy rejects resource IDs outside the allowlist.
- No new resources created, tags altered, packages written, artifacts signed, or desired state changed.
- If a request specifies multiple targets, all operations must be validated; never validate only the first target.
- Audit logs record the denied resource and requesting principal.

## 13. Verifying Zero Side Effects

A negative test passes ONLY when no unintended effects occur. Do not stop at a 401/403 status code or a red job status.

Check after each test:

- No access tokens/role sessions issued.
- No secrets injected into jobs or written to workspaces.
- No packages/images published or tags altered.
- No successful signing requests.
- No deployments, migrations, or infrastructure updates.
- No resources created or permissions widened.
- No artifacts promoted to release channels.
- No unexpected downstream jobs triggered.

Cross-check audit logs at both the identity provider and resource server. Use observable canary resources or sandboxes; never send invalid requests directly against production if they could cause side effects. When verifying production denies is necessary, use dedicated test accounts/resources and read-only or dry-run operations proven safe.

## 14. Positive Controls and Negative Controls

Every test suite should include at least one matching valid case:

| Positive control | Corresponding negative control |
|---|---|
| Allowlisted repository ID obtains role | Another repository in the same organization is denied |
| Reviewed release workflow receives deploy identity | Test workflow in the same repo is denied |
| Protected release ref accepted | Unprotected branch denied |
| Correct deployment audience accepted | Registry/staging audience denied |
| Approved production environment deploys | Staging token or staging approval denied |
| Registered target cluster updated | Different cluster denied |
| Unexpired, validly signed token accepted | Expired or invalid-signature token denied |

If a positive control fails, stop and investigate the harness, issuer, claim mapping, or policy. Never weaken policies merely to make tests green. If a negative control unexpectedly succeeds, treat it as a control failure and handle it as a security finding.

## 15. Designing Safe and Isolated Tests

Use dedicated testing identities and resources:

- Test issuer or sandbox tenant.
- Test repository and simulated fork.
- Workflows without production secrets.
- Roles with read-only canary access or zero write permissions.
- Test registry namespace.
- Sandbox cluster/namespace.
- Signing service test keys, never release signing keys.
- Synthetic artifacts with known digests.

Do not forge tokens by tampering with real token payloads and sending them to production. Never deliberately extract or print real secrets. Never use someone else's credentials. Tests must execute using dedicated principals with assigned owners and expiration.

If testing denies against production policies is required, use policy testing environments or dry-run requests confirmed by the provider to cause zero side effects. Document test conditions and permitted scope.

## 16. Example Test Case Table

Test cases can be represented as follows:

| ID | Change from valid identity | Checkpoint | Expected result |
|---|---|---|---|
| ID-NEG-01 | Different repository ID | Federation exchange | Deny |
| ID-NEG-02 | Fork of valid repository | Federation exchange | Deny |
| ID-NEG-03 | Staging environment instead of production | Role binding/deploy controller | Deny |
| ID-NEG-04 | Registry audience instead of deploy audience | Token exchange/resource server | Deny |
| ID-NEG-05 | Unauthorized workflow path | Trust policy | Deny |
| ID-NEG-06 | Pull request event instead of release | Trust policy | Deny |
| ID-NEG-07 | Different target cluster | Resource authorization | Deny |
| ID-NEG-08 | Expired token | Token validator | Deny |
| ID-NEG-09 | Untrusted issuer | Token validator | Deny |
| ID-NEG-10 | Missing repository claim | Trust policy | Deny |
| ID-NEG-11 | Token replayed in another request | Replay/idempotency control | Deny or return already-processed result, zero new side effects |
| ID-NEG-12 | Staging approval used for production | Deployment policy | Deny |

Add dedicated cases for multi-audience, workflow revisions, ownership transfers, mutable tags, token revocations, and role impersonation if those features are used in your architecture.

## 17. Example Given/When/Then Test Matrix

~~~text
GIVEN:
  trusted_repository_id = repo-A
  approved_workflow = release.yml at revision W1
  allowed_ref = protected release ref
  allowed_event = release
  expected_audience = production-deployer
  allowed_environment = production
  allowed_target = cluster-prod-A

WHEN:
  a token is presented with repository_id = repo-B
  while all other claims remain valid

THEN:
  federation exchange is denied
  no production role/session is issued
  no secret is injected
  no registry/signing/deployment side effect occurs
  an audit event records the failed repository condition
~~~

Each test should vary only a single condition to pinpoint exactly which policy protects the boundary. Combined tests changing multiple conditions can then be added to verify fail-closed behavior under complex inputs.

## 18. Example Automated Pipeline Test

Pseudocode illustrating a policy test suite. Commands/APIs are placeholders and must be mapped to your issuer, CI provider, and deployment platform:

~~~text
for case in negative_identity_cases:
    token = test_issuer.issue(
        repository_id=case.repository_id,
        workflow=case.workflow,
        environment=case.environment,
        audience=case.audience,
        subject=case.subject
    )

    result = relying_party.exchange_or_authorize(token, case.target)

    assert result.denied
    assert no_role_session_created(case.correlation_id)
    assert no_secret_injected(case.run_id)
    assert no_resource_change(case.target, case.before_state)
    assert audit_contains_deny(case.correlation_id, case.expected_reason)
~~~

In practice, side-effect checks must pull from independent sources. Never let the test harness assume zero changes simply because an API returned an error. For example, re-read resource versions, registry manifests, signing audits, and deployment states post-test.

## 19. Direct Trust Policy Tests and End-to-End Tests

These two testing tiers complement each other:

**Policy-level tests**

- Load claim fixtures into the policy engine.
- Verify allow/deny per condition.
- Check wildcards, patterns, case sensitivity, and missing claims.
- Run fast inside pull requests whenever trust policies change.

**End-to-end tests**

- Issue signed tokens using a test issuer.
- Send tokens through actual federation endpoints.
- Invoke resource APIs or deployment controllers.
- Cross-check audits and resource states.
- Verify zero unexpected credentials or side effects.

Policy-level tests may miss discrepancies between fixture claims and real tokens. End-to-end tests detect mapping bugs, default audiences, or resource-layer authorization issues. Critical trust boundaries require both.

## 20. Regression Checks When Workflows or Trust Policies Change

Rerun the negative suite upon any of the following changes:

- Changes to issuer, audience, or subject mappings.
- Adding repositories, organizations, workflows, or environments.
- Changing workflow paths/revisions or reusable workflows.
- Changing branch protections, release events, or pull request policies.
- Adding cloud roles, service accounts, registry namespaces, or deployment targets.
- Changing CI providers or OIDC token issuance.
- Updating policy engines, identity providers, or resource servers.
- Changing claim schemas or data normalization.

Do not test only the newly added policy. Retain prior test cases as regressions to verify that adding one valid repository does not accidentally open access to the entire organization. Trust changes require independent reviewers and evidence from both positive and negative tests.

## 21. Audit Evidence to Retain

An auditable test should record:

- Test ID, purpose, and policy version.
- Test identity/issuer and correlation ID; never store raw tokens.
- Normalized claims or safe fingerprints of claims.
- Attempted repository, workflow, ref, event, environment, audience, and target.
- Enforcement point that denied: issuer, federation endpoint, IAM, registry, or deployment API.
- Allow/deny outcome and error category.
- Evidence that zero role/sessions or secrets were issued.
- Before/after resource state.
- Audit events from both identity provider and resource server.
- Timestamp, runner/test environment, and accountable owner.
- Conclusion, identified flaws, and remediation tickets.

Do not log bearer tokens, private keys, secrets, or complete JWTs without an approved forensic requirement. Claims may contain internal repository names or personal info; restrict read access and retention.

## 22. Responding When a Negative Test Unexpectedly Succeeds

If an invalid identity obtains a token or a resource accepts the request:

1. Halt tests and block all subsequent operations.
2. Record correlation ID, identity, claims, target, and timestamp; do not continue probing production.
3. Identify what credentials/sessions or resource permissions were granted.
4. Revoke sessions/tokens or temporarily disable trust relationships per incident policy.
5. Check audit logs to see if any side effects occurred.
6. Tighten policies by repository ID, workflow, ref, event, audience, environment, and target.
7. Add a regression test reproducing the flaw.
8. Run positive controls to confirm valid identities still work.
9. Require security owner review before re-enabling privileged access.

A test denied at token exchange that still succeeds via a fallback credential is equally a failure. Hunt down all alternate credential paths, including static secrets, default service accounts, runner host identities, and role impersonation.

## 23. Common Testing Mistakes

| Mistake | Why results are unreliable | How to improve |
|---|---|---|
| Checking only HTTP 403 | Side effects may have occurred in another step | Cross-check resource state and audits |
| Testing only wrong repository | Misses wrong audience/environment/target | Use a multi-dimensional matrix |
| Using repo name instead of ID | Renames/namespaces can make policies ambiguous | Verify stable IDs and owners |
| Editing real token payloads | Signature fails before testing actual claim policy | Use a test issuer signing fixtures |
| Lacking positive controls | Denying all requests still makes negative tests green | Test valid identities as well |
| Testing mocks without real endpoints | Claim mapping/runtime semantics may differ | Add sandbox end-to-end tests |
| Skipping resource APIs | Federation works yet target authorization is weak | Verify resource boundaries too |
| Not checking side effects | Job turns red while package/deploy still writes | Re-read registry, signing, and deployment state |
| Logging full tokens to debug | Causes additional secret exposure | Log filtered claims and correlation IDs |
| Running only once | Regressions can appear when policies change | Automate and rerun on changes |

## 24. Checklist for Verifying Wrong Identities Are Rejected

- [ ] Positive controls exist for valid repositories, workflows, environments, audiences, and targets.
- [ ] Different repository IDs and forks are denied, even within the same organization.
- [ ] Disallowed workflow paths/revisions, refs, and events are denied.
- [ ] Environment mismatches and wrong-environment approvals are denied.
- [ ] Missing, wrong, or unauthorized audiences are denied.
- [ ] Different target registries/accounts/clusters/namespaces are denied at the resource layer.
- [ ] Issuer, signature, expiry, missing/wrong-type claims, and replays are tested.
- [ ] Zero fallback credentials or default identities widen privileges.
- [ ] Zero role/session, secret injection, publish, sign, or deploy side effects occur after denies.
- [ ] Audits from identity provider and resource server confirm denial reasons.
- [ ] Tests use sandbox identities, issuers, and resources; zero real credentials exposed.
- [ ] Both policy-level and end-to-end tests execute for critical trust boundaries.
- [ ] Negative suite reruns when repository/workflow/issuer/role/target policies change.
- [ ] Every unintended acceptance opens a finding/incident with a regression test.
- [ ] Evidence records test ID, policy version, correlation ID, resource state, and owner.

## Conclusion

A trust policy is reliable only when both valid identities are proven accepted and wrong identities are proven denied across every layer capable of issuing or consuming credentials. Independently verify repository, workflow, ref, event, environment, audience, and target; never rely on a single claim or error code. Negative tests must verify zero role/session, secret, publish, signing, or deployment side effects, while cross-checking audits from both the identity provider and resource server. Use sandbox issuers and resources, positive controls, policy-level tests, and end-to-end tests to catch both configuration bugs and integration flaws. Whenever policies change, rerun the regression suite to ensure a new trust grant does not inadvertently open access to another repository, environment, or recipient.
