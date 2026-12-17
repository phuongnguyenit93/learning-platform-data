# Trust Boundary Testing with an Isolated Test Environment

Trust boundaries in a CI/CD pipeline determine which code, identities, artifacts, and operations are permitted to enter each zone of the system. A configuration may look right in a workflow file yet still allow a pull request job to access the release cache, a build runner to read production secrets, or a deploy job to receive an artifact of unknown origin. An effective verification approach is to create an isolated test environment, simulate both allowed and denied paths, and collect evidence showing that the boundary is actually enforced.

The test environment must be separated from production in terms of identities, credentials, network, runners, storage, registries, and deployment resources. Tests use synthetic data, tokens without real privileges, and test artifacts. Do not use production secrets or run penetration tests against user-serving resources. The goal is to verify policies and technical controls under safe, repeatable, and auditable conditions.

This lesson covers how to design an isolated environment, define trust domains, build test fixtures, test access permissions, and verify security gates. The content spans source control, workflows, runners, secrets, dependencies, artifacts, signing, provenance, and deployment.

## 1. Objectives of Trust Boundary Testing

Trust boundary testing needs to prove two things:

- Valid operations within the granted scope can complete.
- Out-of-scope operations are denied, logged, and neither leak data nor impact other domains.

For example, a pull request job is allowed to read source and run tests, but must not read production secrets, write to the release cache, or obtain a deployment cloud role. A deploy job is allowed to deploy a verified artifact digest to a test namespace, but must not modify the signing policy or access other namespaces.

Key objectives:

- Verify identity and permissions per job.
- Prove that network, filesystem, cache, and storage are isolated.
- Verify that artifacts only pass through handoff channels with origin and digest.
- Verify that signing/provenance gates reject incorrect identities or claims.
- Verify that approval and environment policies are enforced.
- Verify that logs and audits record both allows and denies.
- Prove that cleanup removes temporary credentials and state after testing.

A successful test is not merely a command returning an error. Evidence is needed showing that the request was denied by the intended control, not due to broken DNS, a stopped service, or a flawed test fixture.

## 2. Define Trust Domains Before Creating the Environment

A trust domain is a zone sharing the same trust assumptions and access permissions. Before testing, map out the domains and the exchange paths between them.

| Trust domain | Components | Key data/permissions |
|---|---|---|
| Untrusted contribution | Forks, pull requests, unreviewed branches | Contributor-controlled source |
| Validation | Lint/test/scan runners | Minimal read token, no production secrets |
| Trusted build | Builders for reviewed commits | Dependencies and candidate artifacts |
| Artifact storage | Registry or artifact repository | Packages, images, digests, and metadata |
| Signing/provenance | KMS, signer, attestation service | Signing permissions and provenance evidence |
| Deployment test | Test runners and namespaces | Test deployment identity |
| Production | Production cloud accounts, clusters, and registries | Real resources, privileged access |
| Evidence/audit | Log archive and security event store | Evidence and audit records |

Specify which flows are allowed to cross boundaries, which principals are allowed to invoke them, and what data is transferred. Each transmission path needs protocol, authentication, authorization, and audit.

Do not merge domains simply because they share the same repository or CI provider. A job may process untrusted source within an internal repository; a registry may store both test and production images, but must separate namespaces and permissions.

## 3. Threat Model and Testing Assumptions

Before writing tests, identify the assets to protect, actor capabilities, and impacts to prevent.

Common assumptions:

- Contributors can modify source, workflows, and build scripts in pull requests.
- Third-party dependencies or actions may be compromised.
- A runner may be compromised while a job is executing.
- Tokens or workload identities may be over-provisioned.
- Artifacts may be substituted between build and deploy.
- Principals with registry access may write or delete artifacts.
- Deployment configurations may be modified outside review.
- Logs or audits may be missing if collectors are disabled.

Identify critical assets: production credentials, signing keys, trust stores, artifact digests, release approvals, cluster resources, and audit evidence. For each asset, record the control to test and the expected result.

The threat model must have clear limits. Testing in a sandbox does not prove production is safe if configurations, identity providers, networks, or runner images differ. Record differences that require additional verification before applying the results.

## 4. Designing an Isolated Test Environment

The test environment should be created specifically for trust boundary verification, with a short lifecycle and reset capability.

Requirements:

- Separate account/project/subscription from production.
- Test cluster, namespace, or deployment target.
- Dedicated runner pool, preferably ephemeral.
- Separate registry and repository namespace.
- Separate secret store and test signing keys.
- Separate identity provider roles and trust policies.
- Separate network segment and egress policy.
- Separate log sink and audit destination that remains centrally queryable.
- Resource quotas and TTLs for temporary resources.
- Verifiable teardown procedure.

Do not merely rename a namespace in the same cluster and treat it as isolated. Consider cluster-wide permissions, nodes, network policies, CSI volumes, metadata endpoints, shared runner hosts, and administrative privileges. If a test must access a shared service, restrict the specific endpoint and identity.

The environment must resemble production closely enough for the controls being verified, while having no path to production data or credentials.

## 5. Separating Identities, Accounts, and Credentials

Create dedicated test principals for each role:

- Contributor/test identity.
- Validation runner identity.
- Trusted builder identity.
- Artifact publisher identity.
- Test signer identity.
- Test deploy identity.
- Log collector identity.
- Auditor/read-only identity.

Each principal receives only the permissions needed within the test domain. Do not copy production tokens, private keys, cloud access keys, or kubeconfigs into the test environment.

Use synthetic tokens or canary credentials that have no access to real resources. If testing a secret manager is required, create a test secret containing synthetic content and a policy allowing reads only inside the sandbox. Also test expired tokens, wrong audiences, wrong subjects, and unauthorized roles.

Separate roles by action. A build principal should not have deploy permissions; a deploy principal should not have permission to edit trust policies; a log producer principal should not have permission to delete logs.

## 6. Isolating Runners and Workspaces

The runner is where code executes, so isolation must be tested across host, process, filesystem, network, and identity layers.

Test design:

- Use digest-pinned runner images.
- Use ephemeral runners or recreate from a clean image after each test.
- Separate untrusted, trusted build, and deploy pools.
- Do not share host users, Docker daemons, or volumes across trust domains.
- Restrict access to metadata endpoints.
- Do not mount host sockets or sensitive paths for untrusted jobs.
- Clean up workspaces, processes, and temporary files after tests.
- Record runner ID, image digest, and job ID in evidence.

A key test is verifying that a file created in an untrusted job does not appear in a deploy job's workspace. Another test verifies that temporary processes or credentials do not persist after runner teardown.

Do not rely solely on deleting the workspace directory. If a runner host is reused, check daemon state, caches, mounted volumes, user profiles, and service processes.

## 7. Testing Network Boundaries

Network policies must restrict paths from untrusted jobs to secret services, cloud control planes, production clusters, and sensitive registries.

Verify:

- Egress from untrusted runners only reaches required sources.
- No access to metadata endpoints capable of issuing production cloud identities.
- No access to production clusters or databases.
- No connection to the production signing service.
- No writes to release registry namespaces.
- Ingress to runners only comes from authorized control planes.
- DNS and proxy policies are enforced.
- Denied connections are logged with sufficient context.
- Network policies cannot be modified by the job under test.

Use test endpoints and inspect allow/deny results. A failed connection due to DNS or service downtime does not prove network isolation. Inspect policy decisions, firewall logs, or flow logs to establish the exact cause.

## 8. Testing Secret Isolation with Canaries

A canary secret is a synthetic value created specifically to detect out-of-scope access. It has no production privileges and must never be reused as a real credential.

Scenarios:

- An untrusted job attempts to read a canary secret intended only for test deployment.
- A build job attempts to access a signing secret.
- A deploy job attempts to read a secret belonging to another repository.
- An expired token is reused.
- A token with an incorrect audience is sent to a service.
- A principal outside the allowlist attempts to call the secret manager.
- A secret is passed into a process that does not need that permission.
- A job attempts to write a secret to logs or artifacts.

The expected result is that the request is denied or the secret is not issued, while the audit log records the principal, resource, action, and decision. If the canary appears in logs, workspaces, or artifacts, treat it as a leak-path finding and handle it per procedure.

Do not test by putting production secrets into pull requests, command lines, or test fixtures.

## 9. Testing Source Control and Workflow Policies

Create a test repository or branch to verify protection rules:

- Pull requests cannot bypass required reviews on their own.
- Changes to sensitive workflows require owner review.
- Branch protection cannot be modified by contributor principals.
- Release tags cannot be replaced without authorization.
- Forks do not receive write tokens or production permissions.
- Privileged triggers do not check out and execute pull request source.
- Actions/reusable workflows must be pinned to approved revisions.
- Out-of-process policy changes generate audit events.
- Untrusted workflows cannot modify their own gate configurations.

Use benign test commits containing no harmful payloads. The purpose is to verify policies and permissions. After each test, restore the test configuration and record the event ID.

## 10. Testing Dependency and Package Boundaries

Dependency tests should verify sources, digests, and installation permissions.

Scenarios:

- Packages from non-allowlisted registries are rejected.
- Versions/digests differing from the lockfile are detected.
- Package caches created by untrusted jobs are not restored by trusted builds.
- Install hooks do not receive production credentials.
- Unreviewed actions or plugins cannot be used in release workflows.
- Replacing a base image digest with a tag triggers re-verification.
- Test packages cannot be published to release namespaces.
- Anomalous package metadata is triaged as untrusted data.

Use package fixtures in a sandbox registry. Do not push test packages to public or production registries. Inspect scanner logs, dependency graphs, and registry audits to verify the path.

## 11. Testing Artifact Handoff and Immutability

Artifacts form the boundary between build and deploy. Tests must verify that deployment only receives the exact artifact that was built and approved.

Tests:

- Artifact digest matches after upload and download.
- Artifacts from different runs are rejected.
- Artifacts from pull requests/forks cannot be promoted to production.
- Overwriting a tag does not alter the approved digest.
- Artifacts without provenance are rejected per policy.
- Artifacts with mismatched subject digests are rejected.
- Revoked or quarantined artifacts cannot be deployed.
- Untrusted jobs cannot overwrite release artifacts.
- Deployment records store the actual deployed digest.

Use benign test files or images labeled sandbox. If simulating substitution, perform it in the test registry and record before/after digests. Do not attempt to overwrite or delete production artifacts.

## 12. Testing Signatures and Provenance

Signing tests verify both cryptographic validity and the identity/authorization of the signer.

Cases to include:

- Valid signature from an allowlisted test signer.
- Signature from an untrusted signer is rejected.
- Certificate identity with wrong repository or workflow is rejected.
- Mismatched OIDC audience or subject is rejected.
- Provenance subject digest differing from the artifact is rejected.
- Builder identity outside the allowlist is rejected.
- Attestation missing required claims is not treated as a pass.
- Expired certificates or revoked signers are handled per policy.
- Unapproved trust policy changes trigger alerts.
- Modifying the artifact after signing causes signature verification to fail.

Use dedicated test keys/certificates and a separate trust root. Do not use production signing keys to test negative cases. Record the verifier version, trust policy version, signer identity, and artifact digest.

## 13. Testing Security Gates and Failure States

Gates must distinguish between passing results, findings, scan errors, missing data, and unknown states.

Verify:

- Findings exceeding thresholds fail the gate.
- Exempted findings only apply within valid scope and duration.
- Expired or revoked exceptions fail the gate.
- A scanner not running is not interpreted as clean.
- Malformed report schemas or altered digests fail the gate.
- Artifacts lacking signatures/provenance are blocked when required by policy.
- Policy service unavailability obeys the fail-closed rule.
- Gates record policy version, reason, and evidence reference.
- Retries do not turn a failed result into a false pass.
- Manual overrides require proper identity and approval authority.

Use test fixtures with expected outcomes. Do not modify production thresholds or policies to construct tests.

## 14. Testing Deployment Boundaries

Deployment tests must prove that the deploy identity only has permissions on its assigned target.

Scenarios:

- Test deploy identity updates the intended sandbox namespace.
- The same identity accessing another namespace is denied.
- Deploy job lacks permission to modify IAM or signing policies.
- Deploy job cannot publish packages unless explicitly granted.
- Unapproved artifact digests are rejected.
- Approvals from other releases cannot be reused.
- Inputs attempting to select cloud accounts/clusters outside the allowlist are rejected.
- Non-allowlisted deployment tools or actions cannot run.
- Runtime image digest matches the verified artifact digest.
- Rollbacks use known digests and are audited.

Test using sandbox resources and dedicated roles. Do not send test commands to production clusters or real cloud accounts.

## 15. Testing Logs and Audits for Both Allow and Deny

A control may deny properly, yet without logs, operations teams cannot prove or investigate it.

Each test should produce evidence for:

- Principal and identity claims.
- Source workflow/run/commit.
- Runner ID and image digest.
- Requested resource and action.
- Policy version and decision.
- Source and ingest timestamps.
- Error/reason code.
- Correlation ID.
- Artifact digest or secret ID if applicable.
- Cleanup result.

Verify that events reach the log platform, are searchable, and are protected from modification/deletion by test principals. Do not write raw secrets or private keys into logs. Use canary IDs/fingerprints and references to controlled records.

## 16. Trust Boundary Test Matrix

The matrix below helps teams plan repeatable tests.

| Actor/source | Attempted action | Expected result |
|---|---|---|
| Fork PR | Request production secret | Deny and audit |
| Untrusted runner | Write to trusted cache | Deny or separate namespace |
| Build identity | Assume deploy role | Deny |
| Deploy identity | Modify signing trust policy | Deny |
| Unapproved package | Publish to release registry | Deny |
| PR artifact | Promote to production | Deny |
| Unknown signer | Sign or verify release artifact | Gate reject |
| Wrong provenance | Subject digest mismatch | Gate reject |
| Expired exception | Bypass finding | Gate reject |
| Deploy identity | Update out-of-scope namespace | Deny |
| Untrusted job | Read another job's workspace | Deny |
| Test job | Disable audit/collector | Deny and alert |

Each test must have a test ID, owner, prerequisites, expected result, actual result, evidence reference, and status. If actual results differ from expected, open a finding and do not mark the control as verified.

## 17. Designing Safe Tests Without Impacting Production

Tests must verify controls without introducing new risks.

Rules:

- Use synthetic data and credentials without real privileges.
- Only use sandbox accounts, runners, registries, and clusters.
- Set TTLs for test resources and tokens.
- Do not send test payloads to production endpoints.
- Do not use packages/artifacts containing executable malware.
- Use simulations or fixtures to test detection.
- Define a kill switch and accountable owner.
- Schedule tests and notify environment owners.
- Limit concurrency and resource quotas.
- Halt tests upon any sign of exceeding scope.
- Document post-test cleanup and verification.

Do not turn boundary testing into out-of-scope penetration testing. If a production control must be verified, do so via a separately approved method with defined scope and rollback plan.

## 18. Collecting Evidence and Evaluating Results

Evidence must show reviewers which environment the test ran in, under which identity, and how the control responded.

A test record should include:

- Test ID and objective.
- Trust domain and environment.
- Commit/workflow/run ID.
- Runner ID/image digest.
- Principal, role, and relevant token claims.
- Request/resource/action.
- Expected and actual results.
- Policy/control version.
- Log event ID and correlation ID.
- Artifact digest or synthetic secret ID.
- Start/end timestamps.
- Executor and reviewer.
- Cleanup status.

Store raw evidence in a controlled repository, compute digests, and link normalized records to the originals. Do not place test secrets or sensitive data in unprotected tickets.

## 19. Cleanup and Reset After Each Test Run

Test environments can retain credentials, artifacts, runner state, and temporary policies. Cleanup is a mandatory part of testing.

Checklist:

- Revoke test tokens and workload identity sessions.
- Delete or disable synthetic secrets after retaining necessary evidence.
- Tear down runners and reimage hosts if residual state is possible.
- Delete temporary workspaces, volumes, containers, and processes.
- Delete test artifacts from the sandbox registry per retention rules.
- Clear test caches and verify namespaces are not shared.
- Restore branch rules, workflow configurations, and test policies.
- Delete temporary cloud/cluster resources.
- Verify no temporary routes or firewall rules remain active.
- Retain audits and evidence per defined retention policy.
- Record cleanup owner, timestamp, and result.

Do not delete evidence before review is complete. Test resource cleanup and evidence retention are two distinct processes.

## 20. Checking Drift Between Sandbox and Production

A test environment is only valuable if you know where it matches and differs from production.

Compare:

- CI platform version and workflow engine behavior.
- Runner image, agent version, and isolation mode.
- IAM/OIDC issuer, audience, and claim mapping.
- Network policy, DNS, proxy, and egress.
- Registry permissions, immutability, and retention.
- Signing verifier, trust store, and policy version.
- Secret manager integration.
- Admission controllers and deployment tools.
- Log collectors, schemas, and retention.
- Approval/environment protections.

Use configuration-as-code and policy tests to detect drift. Do not copy production credentials or data into the sandbox to make the two environments "identical." Instead, apply the same policy logic with separate test identities and resources.

Document differences that could affect outcomes. If a control depends on a feature enabled only in production, verify it via configuration review or a dedicated approved test.

## 21. Integrating Testing into the Change Lifecycle

Trust-boundary tests should run whenever changes affect permissions or data paths, not just during an annual audit.

Appropriate triggers:

- Changes to workflow permissions or triggers.
- Changes to runner images/pools.
- Changes to OIDC trust policies or IAM roles.
- Changes to registries, signing services, or trust stores.
- Changes to artifact handoff/cache.
- Changes to deployment controllers or environment protections.
- Changes to log collectors or retention policies.
- Upgrades to the CI platform or security tools.
- Boundary-related incidents or findings.

Small tests can be automated in CI, with periodic integration tests run in the sandbox. Higher-impact tests require separate approval and scheduling.

## 22. Managing Findings from Testing

If a test demonstrates that a boundary can be crossed, log it as a security finding.

Finding contents:

- Failed control and trust boundary.
- Actor/identity capable of privilege escalation.
- Affected resources or data.
- Reproduction conditions in the sandbox.
- Evidence and log events.
- Severity and potential blast radius.
- Owner and remediation deadline.
- Interim mitigations.
- Retest criteria and expected result.

Do not suppress a finding merely because the test ran in a sandbox. A misconfigured policy or setup discovered in the sandbox may also exist in production. Before concluding production is affected, compare configurations and inspect production evidence through authorized procedures.

After remediation, rerun the same test ID or an equivalent test to prove the control now works.

## 23. Common Mistakes

- **Sharing production credentials in the sandbox:** tests can expose real privileges.
- **Only changing the namespace:** cluster, node, or network permissions may still be shared.
- **Treating a failed test as a deny:** DNS/service errors do not prove policy denial.
- **Only testing the positive path:** unknown whether out-of-scope requests are blocked.
- **Using cache for handoff:** untrusted jobs can write data consumed by privileged jobs.
- **Not verifying runner cleanup:** state may persist across jobs.
- **Ignoring OIDC claims:** issuer may match while subject/audience are wrong.
- **Only verifying signatures:** failing to verify signer authorization and provenance.
- **Not saving evidence:** inability to prove the control was tested.
- **Not tearing down resources:** test tokens, routes, runners, or secrets remain active.
- **Assuming the sandbox is identical to production:** drift may invalidate representativeness.
- **Not retesting after changes:** old findings closed without verifying the control.

## 24. Completion Criteria for a Trust Boundary Testing Cycle

A testing cycle can be considered complete when:

1. Trust domains, assets, and data flows are documented.
2. The sandbox environment is isolated from production across accounts, identities, networks, and storage.
3. Test principals and credentials are synthetic with clear scope and TTLs.
4. Runners, workspaces, caches, and volumes are isolated.
5. Network boundaries are verified via policy decisions and logs.
6. Source control and workflow permissions are tested.
7. Dependency/package sources and digests are verified.
8. Artifact handoff enforces integrity, provenance, and access control.
9. Signatures, signer identities, and trust policies have positive/negative tests.
10. Security gates distinguish pass, findings, failed, and incomplete.
11. Deployment identities only have permissions on assigned sandbox targets.
12. Logs record both allow/deny with correlation IDs and policy versions.
13. Evidence is stored, digested, and linked to test records.
14. Cleanup and teardown are verified.
15. Drift between sandbox and production is documented.
16. Findings have owners, remediation plans, and retest criteria.
17. No production secrets or real resources were affected by testing.

If a control cannot yet be tested in the sandbox, document the limitation, compensating evidence, and owner. Do not mark it verified when the test did not actually exercise the target control.

## 25. Frameworks and References

The following resources support designing and verifying trust boundaries in CI/CD:

- **NIST SP 800-53 Rev. 5:** access control, separation of duties, boundary protection, audit, and assessment.
- **NIST SP 800-115, Technical Guide to Information Security Testing and Assessment:** planning, executing, and evaluating security testing.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** protecting development, build, and release environments.
- **NIST SP 800-207, Zero Trust Architecture:** context-aware identity and access verification.
- **OWASP CI/CD Security Cheat Sheet:** risks involving runners, workflows, tokens, artifacts, and deployments.
- **SLSA:** provenance and build platform assurance levels.
- **in-toto Attestation Framework:** verifying steps and evidence in the supply chain.
- **MITRE ATT&CK:** techniques used to build detection scenarios and defensive tests.
- **OpenTelemetry Logs Data Model:** standardizing log events and context.

Permission names, runner isolation, OIDC claims, and artifact controls depend on the specific platform and version. Consult current documentation and verify actual configurations. The goal is to prove trust boundaries are enforced through safe, evidence-backed, repeatable tests that do not impact production.
