# OIDC and the Concept of Exchanging Job Identity for Short-Lived Credentials

CI/CD pipelines often need access to clouds, registries, clusters, or signing services to build and release software. The traditional approach is storing long-lived access keys or service account keys in the CI system's secrets and injecting the keys into jobs. This approach creates an additional secret that must be stored, distributed, rotated, and revoked. If untrusted code running in a job can read the key, an attacker can continue using the credential after the job ends.

**OpenID Connect (OIDC)** allows a job to prove its workload identity to a trusted system and exchange a short-lived identity token for temporary credentials on the target system. Instead of storing a long-lived cloud key in CI, an organization configures a trust relationship between the CI's identity provider and the cloud or service to be accessed. The target system grants permissions only when the token meets the exact conditions for issuer, audience, subject, and other claims.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, OIDC is a way to implement the principle of least privilege for pipelines. A build, publish, or deploy job can receive different identities and permissions, constrained by repository, workflow, branch, environment, and lifetime. OIDC reduces the need to store long-lived credentials, but it does not automatically make a workflow secure: an overly broad trust policy, an untrusted job granted permission to request tokens, or a token logged to output can still lead to unauthorized access.

## 1. Concepts to Distinguish

### Workload identity

Workload identity identifies a running automated process. In CI/CD, an identity can be tied to a repository, workflow, job, branch, tag, deployment environment, or reusable workflow. This identity differs from the identity of the user who clicked to trigger the pipeline. A run may be initiated by a human, while credentials are issued to the executing workload.

### OpenID Connect and identity tokens

OIDC is an identity layer built on top of OAuth 2.0. An identity provider issues a JWT-formatted ID token so the relying party can verify assertions about the subject. The token typically contains claims such as:

- `iss` (issuer): the provider that issued the token.
- `sub` (subject): the entity the token represents, typically encoding information about the repository, workflow, branch, or environment according to the platform's rules.
- `aud` (audience): the service or recipient for which the token was issued.
- `iat`, `nbf`, `exp`: issued-at time, not-before time, and expiration time.
- Additional claims: organization, repository, revision, ref, workflow, job, environment, or initiator, depending on the CI provider.

An ID token is time-limited proof of identity. It is usually signed so the recipient can verify the issuer and integrity; you should not assume the JWT payload is encrypted or secret. Anyone possessing the token can use it while it remains valid if the token is not constrained by other conditions. Therefore, do not put secrets or sensitive data in claims and do not log tokens.

### Short-lived access credentials

An access credential is the authentication material issued by the target system after verifying the identity token. Examples include temporary access keys, session tokens, or access tokens with specific permissions. This credential allows the job to perform operations permitted by policy and automatically expires after a period defined by the target system.

An ID token and an access credential are two different things: an ID token proves identity to a trusted party; an access credential is issued to call the target API or access target resources. Do not use an ID token as an access token for another service if that service is not specified in `aud` and lacks an appropriate verification mechanism.

## 2. OIDC Flow from CI to the Target System

A common flow consists of the following steps:

1. **The workflow is triggered.** The CI platform identifies the repository, revision, workflow, job, branch, and execution environment.
2. **The job requests an ID token.** The job is granted permission to obtain a token via the platform's OIDC mechanism. This permission must be enabled at the smallest scope, typically only on jobs that actually need to access the target system.
3. **CI issues the token.** The CI provider generates a signed JWT with a short lifetime and claims describing the workload identity and execution context.
4. **The job sends the token to the trusted service.** The job sends the ID token to the configured token exchange endpoint or security service.
5. **The target system verifies.** The recipient validates the signature, issuer, audience, expiration, and claims against the trust policy. Public key information is typically fetched from the issuer's JWKS endpoint per OIDC metadata.
6. **The target system issues credentials.** If the policy matches, the STS or equivalent mechanism issues temporary credentials bound to the selected role or service account.
7. **The job uses the credentials.** The job accesses the specific registry, bucket, cloud API, or cluster within the granted permission scope.
8. **Credentials expire and are audited.** After the lifetime expires, the credentials are no longer accepted. The system records the identity, role, resource, and action for auditing.

```mermaid
sequenceDiagram
    participant CI as CI platform
    participant Job as Pipeline job
    participant IdP as OIDC issuer
    participant STS as Token exchange / STS
    participant Target as Cloud or registry
    Job->>CI: Request workload identity token
    CI->>IdP: Issue signed ID token with claims
    IdP-->>Job: Short-lived OIDC ID token
    Job->>STS: Exchange ID token for access credential
    STS->>IdP: Validate issuer, signature and keys
    STS->>STS: Check audience, subject and trust policy
    STS-->>Job: Short-lived scoped credential
    Job->>Target: Call API with temporary credential
    Target-->>Job: Authorized response
```

Token issuance and token exchange may be integrated directly into a cloud SDK or CLI. Regardless of the implementation, clearly identify which party issues the ID token, which party verifies it, and which credentials are returned.

## 3. Trust Policy Determines Which Jobs Are Trusted

A trust policy is a set of rules on the target system defining which issuers are trusted, which audience the token must have, and which subjects/claims are allowed to receive credentials. This is the most critical security boundary of identity federation.

A policy should verify at minimum:

- **Exact issuer:** only accept the CI platform's issuer URL configured by the organization. Do not accept arbitrary issuers or rely solely on a display name.
- **Valid signature:** verify the signature using public keys published by the issuer via metadata/JWKS and handle key rotation according to standards.
- **Specific audience:** the token must be issued for the exact exchange service or target resource. Do not use a generic audience if it can be restricted per system.
- **Exact subject:** bind to the permitted repository or project, workflow, branch/tag, or environment. Avoid broad wildcards covering all repositories or branches.
- **Valid lifetime:** reject tokens that are not yet valid, are expired, or have an invalid issued-at time; systems must keep clocks synchronized.
- **Additional claims:** when supported by the platform, check organization, repository ID, workflow reference, reusable workflow, protected environment, or revision.

Do not check only that a token comes from a large CI organization. One organization can contain many repositories, contributors, workflows, and runners with different trust levels. The policy must identify the exact workload permitted to receive permissions on the target system.

### Conceptual trust condition example

The snippet below illustrates the conditions to verify; this is not a policy that can be applied directly to a specific cloud provider:

```json
{
  "issuer": "https://issuer.ci.example.invalid",
  "audience": "artifact-publisher",
  "subject": "org:platform:repo:service-api:ref:refs/heads/main",
  "conditions": {
    "repository": "platform/service-api",
    "workflow": "release.yml",
    "ref": "refs/heads/main",
    "environment": "staging"
  },
  "role": "artifact-publisher-staging"
}
```

In real implementations, claim names, `sub` structure, condition syntax, and multi-claim verification capabilities depend on the platform. Use the actual values issued by the issuer, check the provider's documentation, and test the policy with tokens from both allowed and disallowed contexts.

## 4. Constraining Identity by Repository, Workflow, and Environment

Do not grant the same role to every job in the organization. Separate identities by purpose:

| Job | Allowed context | Typical target permissions |
|---|---|---|
| Pull request check | Defined repository and check workflow; do not accept code from forks with release permissions. | No production credentials needed; usually only code read and access to dedicated test resources. |
| Build on protected branch | Reviewed repository, build workflow, and branch. | Read dependencies, write candidate artifacts to a restricted registry. |
| Artifact signing | Protected release workflow and controlled signing step. | Only use the signing service or signing keys via narrowly scoped API permissions. |
| Staging deployment | Deploy workflow, staging environment, and policy-based approval. | Update only the designated staging cluster/project. |
| Production deployment | Protected release workflow, valid revision/tag, and approved production environment. | Modify only required production resources. |

Conditions should be bound independently. A correct repository with the wrong workflow must still not receive the release role. A correct workflow running from an unprotected branch must also not receive production permissions. If a reusable workflow is used, verify the identities of both the calling workflow and the referenced workflow as supported by the platform.

For production environments, combine the trust policy with environment protection: require approvals, restrict allowed branches/tags, verify artifacts, and separate the requester from the approver when needed. CI approvals do not replace token verification on the cloud side; both layers must be maintained.

## 5. Granting OIDC Permissions at the Minimum Job Level

Permission to request ID tokens must be restricted. If the CI platform supports granting permissions per workflow and job, default to no token permission, then enable it only for jobs that need identity exchange. Conceptual example:

```yaml
permissions:
  repository: read
  id-token: none

jobs:
  validate:
    permissions:
      repository: read
      id-token: none
    steps:
      - run: run-tests

  publish:
    needs: validate
    permissions:
      repository: read
      id-token: request
    steps:
      - run: exchange-oidc-token-and-publish
```

The permission names and syntax in the example are conceptual; many platforms use different field names or values. This example is not a directly runnable configuration. Apply the job-level permission restriction mechanism supported by your platform, and verify that jobs not needing OIDC truly cannot request tokens.

Enabling OIDC permission alone does not automatically grant a job cloud permissions. The target system must still verify the token and policy. Conversely, an overly broad trust policy can allow any job capable of obtaining a valid token to receive credentials. Both token issuance permissions and token acceptance rules must be controlled.

## 6. Short-Lived Credentials and Least Privilege

After a token is accepted, the target system typically maps the identity to a role or service account. This role must have just enough permissions for the task and the shortest lifetime that satisfies the job.

- Separate roles for reading dependencies, writing artifacts, signing artifacts, and deploying.
- Separate permissions across development, staging, and production environments.
- Grant permissions only on the exact repositories, buckets, registries, projects, clusters, or namespaces needed.
- Restrict API actions, resource ARNs/IDs, paths, and additional conditions where supported by the platform.
- Set credential lifetimes appropriate for the job; avoid long lifetimes merely to reduce expiration errors.
- Do not grant organization-wide cloud administrator permissions to routine build or deploy jobs.
- Check inherited permissions from groups, organizations, projects, and service accounts.

Short-lived credentials reduce the exposure window when leaked, but they do not stop an attacker from using the credential while it remains valid. Therefore, protect runners, restrict untrusted processes, avoid logging tokens, and monitor for anomalous access behavior.

## 7. Services Supporting Identity Federation

Many cloud systems and registries support OIDC or workload identity federation models. Naming and configuration differ, but the common goal is to verify a token from a trusted issuer and then issue temporary credentials.

- **AWS:** IAM roles have a trust relationship with an OIDC provider; STS can use `AssumeRoleWithWebIdentity` to issue session credentials according to the role's policy.
- **Microsoft Entra ID / Azure:** federated identity credentials bind issuer, subject, and audience to an application or managed identity; the workload uses the token to obtain an access token for permitted resources.
- **Google Cloud:** Workload Identity Federation maps claims from an external identity provider to principals/attributes; the workload can impersonate a service account when permitted by policy.
- **Registries and other services:** some registries or signing platforms support OIDC directly to verify workflows and grant publish/sign permissions per their own policies.

Do not use a single generic trust policy configuration across all clouds. Each service represents principals, claim mappings, role bindings, audiences, and lifetimes differently. Use the target system's official documentation to configure and verify actual conditions.

## 8. Common Risks When Implementing OIDC

### Overly broad trust policies

Conditions that check only the issuer or organization can allow untrusted repositories to assume a role. Narrow down by repository ID, workflow, branch, environment, and audience; avoid wildcards in permission-deciding claims.

### Jobs from pull requests or forks receiving tokens

Contributed code can modify scripts executed in the job. If a job has permission to request an ID token and the trust policy accepts that context, the code can obtain a token and exchange it for credentials. Do not grant OIDC permissions to jobs handling untrusted code unless there is an evaluated need; separate check workflows from release workflows.

### Unexpected subject or claim changes

A CI platform may change the subject structure when enabling environments, reusable workflows, or new features. A trust policy relying on an old string may reject legitimate jobs or accidentally become overly broad if fixed with a wildcard. Store sanitized sample tokens, inspect claims after every platform change, and update policies through review.

### Shared audience

An overly generic audience can cause a token to be accepted by unintended recipients. Set a specific audience for the exchange service and verify it strictly on the target system.

### Tokens exposed in logs or processes

An ID token is a bearer token. Do not print JWTs, full payloads, environment variables, or authorization headers. Limit debug output, avoid passing tokens via visible command-line arguments, and keep tokens only in memory or secure credential helpers for a short duration.

### Trusting claims controlled by an untrusted party

A claim is trustworthy only when the issuer is verified and the claim is generated by the platform from the actual execution context. Do not create custom claims inside a workflow file and treat them as identity proof. Do not use user-supplied inputs as the sole basis for granting a role.

### Clocks and key rotation

Tokens have `iat`, `nbf`, and `exp`; clock skew can cause tokens to be rejected. The verifier must update JWKS per OIDC metadata and handle key rotation properly, avoiding pinning an old public key without an update mechanism.

## 9. Principle-Based Sample Configuration

A reference design for an artifact publish job:

```yaml
identity_federation:
  provider: ci-platform-oidc
  issuer: exact-configured-issuer
  audience: artifact-registry-publisher
  subject_constraints:
    repository: platform/service-api
    workflow: release.yml
    ref: protected-main
    environment: staging
  credential:
    type: short-lived
    role: artifact-publisher-staging
    permissions:
      - artifact:write
      - artifact:read
    lifetime: job-scoped
  audit:
    record_subject: true
    record_role: true
    record_artifact_digest: true
```

This is a descriptive model, not the schema of a specific service. In real configurations, do not write ID tokens or credentials into files. Store policies, issuers, audiences, and non-secret conditions in a reviewed configuration management system; store any required keys or secrets in the corresponding secret store.

## 10. Testing Trust Policies Before Granting Real Permissions

Before enabling OIDC for production, test both allowed and denied cases:

1. A token from the right issuer, right audience, right repository, workflow, and allowed branch must receive the expected role.
2. A token from a different issuer must be rejected.
3. A token with a different audience must be rejected.
4. A token from a different repository or a fork must be rejected.
5. A token from a different workflow, an unprotected branch, or a different environment must be rejected.
6. An expired token, a token not yet valid, or a token with an invalid signature must be rejected.
7. A job without OIDC permission cannot request an ID token.
8. The granted role cannot read/write resources outside its task scope.

Testing should use sandbox accounts, projects, or registries with non-sensitive data. Check logs on the issuer, STS/identity provider, and target resource sides to confirm the identity is mapped properly. Do not use real production tokens to test unreviewed payloads or policies.

## 11. Auditing and Monitoring

Each token exchange must leave sufficient evidence to answer: which job requested the identity, which subject the token represented, which role was granted, how long the credential was valid, which resources were accessed, and which actions were performed.

Record and correlate:

- Workflow run ID, repository, revision, workflow reference, branch/tag, and environment.
- Issuer, subject, audience, and necessary claims; avoid storing the entire JWT unless necessary.
- Mapped role/service account, credential issuance time, and expiration time.
- Resource, API action, outcome, and source address per logging policy.
- Artifact digest, release ID, approvals, and related deployments.

Monitor for anomalies such as roles used from unexpected repositories, unfamiliar audiences, spikes in exchange frequency, out-of-hours access, or out-of-scope operations. Cloud logs must be linkable to CI logs via run ID, subject, or correlation ID. Protect audit logs from modification/deletion by the very workloads being monitored.

## 12. Handling OIDC-Related Incidents

When suspecting trust policy abuse or token exposure:

1. Identify the involved issuer, subject, audience, workflow run, and role.
2. Pause the affected job or workflow; narrow the trust policy or disable the federation mapping if needed to block new credential issuance.
3. Revoke temporary sessions/credentials if supported by the target system; waiting for expiration does not replace blocking the source of new issuance.
4. Inspect STS/identity provider logs and resource audit logs to determine which APIs, data, and changes occurred.
5. Check changes to workflows, branch rules, environment protections, reusable workflows, and ID token permissions.
6. Rotate additional secrets if the job could have read them; OIDC does not protect other secrets within the same job.
7. Restore the policy after properly restricting subject/audience/issuer, test denied cases, and document the root cause.

If an ID token is discovered in logs, treat the token as compromised for the duration of its validity window. Delete or restrict the logs per procedure, check usage of the token and exchanged credentials, and fix the logging path to prevent recurrence.

## 13. OIDC Implementation Checklist

- [ ] Identified the workloads, repositories, workflows, jobs, and target resources to federate.
- [ ] Issuer is configured accurately and signatures are verified via metadata/JWKS.
- [ ] Audience is set specifically for the token-receiving service.
- [ ] Subject is bound to permitted repositories/workflows/branches or environments.
- [ ] Trust policy rejects other repositories, forks, unapproved workflows, and unprotected branches.
- [ ] Claims are generated by the issuer; user-supplied data is not relied upon as identity proof.
- [ ] Permission to request ID tokens is enabled only on jobs that actually need it.
- [ ] Granted roles have least privilege and appropriately short credential lifetimes.
- [ ] Permissions are separated across build, publish, sign, staging, and production.
- [ ] Additional secrets in the job remain separately managed and are not exposed via logs/processes.
- [ ] Positive/negative tests exist for the trust policy and actual permissions are verified on the target system.
- [ ] Audit logs correlate CI runs, subjects, roles, resources, artifact digests, and deployments.
- [ ] Procedures exist to narrow the trust policy, halt workflows, and investigate upon detecting abuse.

## 14. Records to Retain for Auditing

For each OIDC federation, maintain records including:

1. **Issuer and relying party:** OIDC metadata, audience, STS/identity provider system, and target resources.
2. **Trust policy:** accepted subjects/claims, repositories, workflows, branches, environments, exceptions, and approving owners.
3. **Role mapping:** role/service account, permissions, resource scope, credential lifetime, and responsible owner.
4. **Testing evidence:** sanitized sample token claims, positive/negative test results, and actual permission verification.
5. **Operational evidence:** CI run ID, subject, role, exchange logs, resource actions, artifact digests, and deployment approvals.
6. **Incident procedures:** how to block federation, revoke credentials, preserve logs, and restore policies.

Review again when changing CI platforms, issuers, reusable workflows, claim structures, repositories, release branches, environments, or target roles. OIDC delivers value when job identities are verified under narrow conditions, credentials are short-lived, and every resource access can be traced from the workflow to the target system.
