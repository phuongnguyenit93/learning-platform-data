# ID Tokens and OIDC for Federated Identity with External Services

CI/CD pipelines often need to access registries, secret vaults, cloud accounts, or clusters to build and deploy software. The traditional approach is storing a long-lived access key or token in CI/CD variables and injecting it into jobs. This creates a secret that must be stored, rotated, and protected; if a job or log leaks the value, anyone can use it until the credentials are revoked.

OpenID Connect (OIDC) allows GitLab to prove a job's identity to an external service using a signed ID token. The receiving service can verify that the token came from GitLab, check the allowed project, branch, pipeline, or environment, and then issue short-lived credentials. As a result, pipelines can use workload identity to access resources without storing a long-lived access key in the repository.

This lesson belongs to the hands-on module on designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. In the Secrets and Identity chapter, you will learn how GitLab issues ID tokens, how OIDC federates identity with external services, and how to design trust conditions so only eligible jobs receive permissions.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish OIDC ID tokens from CI/CD variables, `CI_JOB_TOKEN`, and OAuth access tokens.
- Explain the roles of issuer, audience, subject, and claims in a JWT.
- Declare ID tokens using the `id_tokens` keyword in a GitLab CI/CD job.
- Describe how an external service verifies a token's signature, issuer, audience, lifetime, and claims.
- Design trust policies restricted by project, protected ref, and deployment environment.
- Explain how to exchange an ID token for short-lived credentials and protect the token in job logs.

## What Problem Do ID Tokens and OIDC Solve?

Imagine a job that needs to deploy an application to an AWS account. If the team stores a long-lived access key in CI/CD variables, the job receives that key on every run. The team must protect the key, restrict where it is injected, monitor usage, and rotate the key when someone leaves the team or exposure is suspected.

With OIDC, GitLab can issue an ID token to the job. The token contains identifying and contextual information about that run, signed by GitLab. AWS verifies the token and checks trust conditions—for example, that the token comes from the right GitLab instance, is intended for AWS STS, belongs to a specific project, and originates from an allowed release branch. If the conditions pass, AWS issues temporary credentials for the configured role.

General flow:

~~~mermaid
sequenceDiagram
    participant J as GitLab CI job
    participant G as GitLab OIDC issuer
    participant R as External service
    participant P as Target resource
    J->>G: Request ID token per id_tokens
    G-->>J: Signed JWT with issuer and audience
    J->>R: Send ID token
    R->>R: Verify signature and claims
    R-->>J: Issue short-lived credentials
    J->>P: Access using temporary credentials
~~~

An ID token proves the job's identity and context. The token itself does not grant access to any resource. The external service must have its own trust policy and permission policy deciding which tokens are accepted, which credentials they can exchange for, and what those credentials are allowed to do.

## Distinguishing ID Tokens, `CI_JOB_TOKEN`, and Access Tokens

Different token types in GitLab serve different purposes:

| Type | Primary purpose | Usage scope |
|---|---|---|
| OIDC ID token | Prove job/pipeline identity to a relying party | External service verifies the token and can issue short-lived credentials |
| `CI_JOB_TOKEN` | Grant limited access for certain GitLab operations and GitLab-supported resources | APIs, repositories, packages, or artifacts per permitted roles and settings |
| OAuth access token | Represent granted access for a client or user | Call a resource server's API according to the token's scopes and lifetime |
| CI/CD variable containing a secret | Pass configuration values or credentials into a job | Depends on variable source, scope, permissions, and how the job uses it |

OIDC is an identity layer built on top of OAuth 2.0. An ID token is typically formatted as a JWT containing claims about the issuer, audience, and subject. An OAuth access token is used to access APIs; an ID token primarily provides proof of identity and context. A system can receive an ID token, verify it, and then issue its own access token or credentials.

`CI_JOB_TOKEN` does not replace an OIDC ID token. A job token mainly serves integrations with GitLab and GitLab-permitted services; an ID token is designed for an external relying party to verify a job's identity. Neither should an ID token be treated as a static secret stored for long-term reuse.

## What Information Does a JWT Contain?

A JWT typically consists of three Base64URL-encoded parts separated by dots:

1. **Header:** indicates the token type and signing algorithm.
2. **Payload:** contains claims describing the issuer, audience, subject, lifetime, and context.
3. **Signature:** allows the recipient to verify the token was issued by an issuer holding the corresponding signing key and that its contents have not been tampered with.

A signed JWT does not mean the data is encrypted. Anyone holding the token can usually decode the header and payload to read the claims. Therefore, never place passwords, private keys, or confidential data in the payload. The signature protects integrity and provenance; it does not make the content secret.

Important claims include:

| Claim | Meaning | How the relying party uses it |
|---|---|---|
| `iss` | Issuer, the organization or system issuing the token | Accept only the exact configured GitLab instance |
| `aud` | Audience, the service or recipient the token is intended for | Reject tokens not meant for this service |
| `sub` | Subject, the principal represented by the token | Bind project, ref, or subject against a configured pattern |
| `iat` | Issued-at timestamp | Verify the token was created within a valid window |
| `nbf` | Not-before timestamp, if present | Reject tokens used before this time |
| `exp` | Expiration timestamp | Reject expired tokens |
| `jti` | Unique token identifier | Helps identify individual tokens in verification or audit systems |

GitLab ID tokens can also include claims about the project, namespace, pipeline, job, triggering user, ref, and environment, depending on pipeline type, configuration, and GitLab version. Common examples are `project_id`, `namespace_id`, `pipeline_id`, `job_id`, `ref`, `ref_type`, `ref_protected`, `environment`, and `environment_protected`.

Not every claim appears in every token. For example, environment claims are meaningful only when the job is configured with a corresponding environment. Relying parties should depend on claims GitLab actually issues in the given context rather than assuming a field is always present.

## GitLab as an OIDC Issuer

GitLab acts as an OpenID Connect issuer for CI/CD ID tokens. Each GitLab instance has its own issuer URL. For GitLab.com, the issuer is typically:

~~~text
https://gitlab.com
~~~

For GitLab Self-Managed, the issuer is the base URL of the instance, for example:

~~~text
https://gitlab.example.com
~~~

Relying parties typically use the OIDC discovery document at `/.well-known/openid-configuration` to discover issuer metadata, including the endpoint for public keys (JWKS URI). For example, on GitLab.com:

~~~text
https://gitlab.com/.well-known/openid-configuration
~~~

Discovery metadata specifies how to validate tokens and fetch verification keys. External services use the JWKS to verify JWT signatures rather than trusting token contents just because a job sent them. For Self-Managed instances, this endpoint must be securely reachable by the relying party and point to the right instance.

When configuring a trust provider, use the exact issuer URL. Do not use the URL of another GitLab instance or mistake a project URL for the issuer. If the instance changes domains, review the OIDC provider configuration and trust policies in external services.

## Audience Restricts Where a Token Is Accepted

Audience (`aud`) indicates which recipient a token was issued for. When declaring an ID token in GitLab, the job specifies the audience expected by the external service. The service must verify this claim and reject tokens with a mismatched audience.

For example, a job needing to send a token to Vault:

~~~yaml
read_secret:
  stage: deploy
  id_tokens:
    VAULT_ID_TOKEN:
      aud: https://vault.example.com
  script:
    - ./scripts/read-secret-from-vault.sh
~~~

In this example, GitLab provides the token in the `VAULT_ID_TOKEN` environment variable with an audience targeting Vault. Vault must be configured to accept that exact issuer and audience.

If one job needs to access two independent services, declare a separate token for each audience:

~~~yaml
deploy:
  stage: deploy
  id_tokens:
    VAULT_ID_TOKEN:
      aud: https://vault.example.com
    AWS_ID_TOKEN:
      aud: sts.amazonaws.com
  script:
    - ./scripts/deploy-with-vault-and-aws.sh
~~~

Each relying party accepts only the audience it has configured. Avoid sharing a single broad audience across multiple systems if those systems can be separated. Audience does not replace subject or claim verification; it is just one part of the trust policy.

## Subject and Claims Help Scope Permissions

By default, the `sub` claim in a GitLab ID token typically reflects the project path along with the ref type and ref name. Common format:

~~~text
project_path:my-group/my-project:ref_type:branch:ref:main
~~~

This helps relying parties restrict tokens by project and branch. For example, a production deployment role can accept tokens only from `my-group/my-project` on an allowed release branch, while test jobs can run on many branches without deployment privileges.

Additional claims such as `project_id`, `namespace_id`, `ref_protected`, or `environment_protected` enable tighter policies if the external service supports mapping and checking them. Inspect the actual claim structure of your tokens and the condition expression capabilities of the relying party.

A trust policy should constrain at least:

- Exact issuer: the GitLab instance managed by your organization.
- Exact audience: the service verifying the token.
- Exact project or namespace: only authorized repositories.
- Exact ref: protected release branches or tags.
- Exact environment: staging or production deployment jobs with separate permissions.
- Valid lifetime: token has not expired and has reached its valid start time.

Do not grant access based solely on the triggering username or an easily changed claim if your goal is binding workload identity. Identify the resources the job needs and bind identity at the appropriate project, ref, and environment level.

## Declaring ID Tokens with `id_tokens`

GitLab supports the `id_tokens` keyword at the job level. Each entry names the environment variable that receives the JWT and declares the `aud` for that token.

Minimal example:

~~~yaml
request_identity:
  stage: deploy
  id_tokens:
    EXTERNAL_ID_TOKEN:
      aud: https://service.example.com
  script:
    - set +x
    - ./scripts/exchange-identity-token.sh
~~~

In this example:

1. `request_identity` is the job needing an identity to access a service.
2. `id_tokens` instructs GitLab to issue an ID token for the job.
3. `EXTERNAL_ID_TOKEN` is the environment variable holding the token.
4. `aud` specifies the service the token targets.
5. The script uses the token to authenticate with the configured service.

The token is injected only into jobs that declare it. Other jobs do not automatically receive the token simply by being in the same pipeline. When a job requires multiple services, declare separate audiences per token and limit their usage inside scripts.

An ID token is a bearer credential: anyone possessing the token while it is still valid can attempt to use it if the service accepts it. Do not print the token, put it in artifacts or caches, write it to log files, or pass it to untrusted scripts.

## Verifying ID Tokens on External Services

A relying party must not merely decode the payload and trust its claims. It must verify the token following an OIDC/JWT validation flow:

1. **Receive the token over a protected channel:** accept tokens only at endpoints or authentication protocols designed for workloads.
2. **Validate format:** confirm the token has valid JWT structure and uses an allowed signing algorithm.
3. **Verify signature:** fetch public keys from the issuer's JWKS and validate the signature.
4. **Verify issuer:** the `iss` claim must match the configured issuer exactly.
5. **Verify audience:** the `aud` claim must contain the audience expected by the relying party.
6. **Verify lifetime:** check `exp`, `nbf`, and related time claims with reasonable clock-skew handling.
7. **Verify subject and context:** enforce `sub`, project, ref, protected status, or environment constraints per policy.
8. **Apply least privilege:** grant permissions only for the resources and actions the job requires.

Signature verification is mandatory. If an implementation only reads `sub` or `project_id` from the payload without verifying the signature, an attacker can forge a JWT with arbitrary claims.

Relying parties should use a maintained OIDC/JWT library rather than writing custom verification logic. The library must properly fetch and refresh JWKS, select keys by `kid`, and verify algorithm, issuer, audience, and timestamps. Never accept `alg=none` or blindly trust an algorithm proposed by the token without an allowlist.

## Example: Using a GitLab ID Token for Temporary AWS Credentials

AWS STS supports `AssumeRoleWithWebIdentity`. The job sends an ID token to AWS STS; AWS verifies the token via a configured OIDC provider and issues temporary credentials for an IAM role if the trust policy matches.

### Configuring the OIDC provider and trust policy

For GitLab.com, an AWS administrator creates an IAM OIDC identity provider with issuer URL `https://gitlab.com` and audience client ID `sts.amazonaws.com`. For GitLab Self-Managed, use the instance's issuer URL and ensure AWS can reach its discovery/JWKS metadata.

The role's trust policy must constrain the provider, audience, and subject. Illustrative example:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::123456789012:oidc-provider/gitlab.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "gitlab.com:aud": "sts.amazonaws.com",
          "gitlab.com:sub": "project_path:my-group/my-project:ref_type:branch:ref:main"
        }
      }
    }
  ]
}
~~~

The values `123456789012`, `my-group/my-project`, and `main` are placeholders to replace with your real account, project path, and branch. The IAM role also needs its own permission policy restricting which resources the job can access. The trust policy decides who can assume the role; the permission policy decides what the role can do.

With Self-Managed, the condition key prefix in AWS depends on the registered issuer host, so replace `gitlab.com` with the appropriate hostname. If the project changes its path or ref, review and carefully update the `sub` condition.

### Job receiving the token and letting AWS CLI exchange credentials

Set the `AWS_ROLE_ARN` CI/CD variable in project or group settings to the role's ARN. This variable is not a secret access key, though you should still scope it and manage changes. The job declares the token with audience `sts.amazonaws.com`:

~~~yaml
deploy_aws:
  stage: deploy
  image:
    name: amazon/aws-cli:2
    entrypoint: [""]
  id_tokens:
    AWS_ID_TOKEN:
      aud: sts.amazonaws.com
  script:
    - |
      set +x
      if [ -z "$AWS_ROLE_ARN" ] || [ -z "$AWS_ID_TOKEN" ]; then
        printf 'error=missing_oidc_configuration\n' >&2
        exit 1
      fi

      umask 077
      token_file="$(mktemp)"
      trap 'rm -f "$token_file"' EXIT
      printf '%s' "$AWS_ID_TOKEN" > "$token_file"

      export AWS_WEB_IDENTITY_TOKEN_FILE="$token_file"
      export AWS_ROLE_SESSION_NAME="gitlab-$CI_PROJECT_ID-$CI_PIPELINE_ID"

      aws sts get-caller-identity
      ./scripts/deploy-to-aws.sh
~~~

AWS CLI uses `AWS_ROLE_ARN` along with `AWS_WEB_IDENTITY_TOKEN_FILE` to call STS and receive temporary credentials. The token is written to a temporary file with restricted permissions; `trap` removes the file when the shell exits. `set +x` prevents the shell from printing expanded commands and values into logs. Do not enable AWS CLI debug mode in this job without evaluating the risk of exposing tokens or credentials.

This example assumes the Runner supports a Linux shell and the image includes the `aws` CLI and required tools. In a real environment, verify network reachability to STS, role ARN configuration, trust policy, and permission policy. Never write tokens to artifacts or caches.

## Example: Integrating with Vault

HashiCorp Vault can verify GitLab ID tokens via its JWT auth method. An administrator configures Vault to trust GitLab's issuer, fetch verification keys from discovery/JWKS metadata, and create a role with conditions such as:

- `bound_issuer`: the GitLab instance's issuer URL.
- `bound_audiences`: the audience declared by the job in `id_tokens`.
- `bound_claims`: project, ref, protected status, or other claims Vault should enforce.
- `user_claim`: the claim used as the display or audit identity.
- `policies` and TTL: Vault permissions granted and the lifetime of the Vault token after login.

The job declares the audience targeting Vault:

~~~yaml
read_deploy_secret:
  stage: deploy
  id_tokens:
    VAULT_ID_TOKEN:
      aud: https://vault.example.com
  script:
    - set +x
    - ./scripts/login-to-vault-and-read-secret.sh
~~~

The script sends `VAULT_ID_TOKEN` to Vault's JWT login endpoint per the configured protocol, receives a short-lived Vault token, and reads only the secret paths allowed by policy. Do not print the ID token, Vault token, or secret contents to logs. Vault roles must bind specific claims; configuring only issuer and audience without restricting project/ref can allow a broader set of workloads than intended.

## Protecting ID Tokens in Pipelines

ID tokens are short-lived, yet they remain bearer credentials. Anyone who obtains a token while it is valid can try presenting it to the relying party. Therefore, protect the token like a secret throughout its usage:

- Do not use `echo`, `printf`, or debug commands to print the token.
- Disable shell tracing (`set -x`) in sections handling the token.
- Do not include the token in artifacts, caches, test reports, or commits.
- Do not pass the token to scripts from untrusted merge requests if those scripts can send the token outside.
- Declare `id_tokens` only in jobs that genuinely need to federate with an external service.
- Use dedicated audiences and trust policies scoped by project, ref, and environment.
- Avoid keeping the token in files longer than needed; if written to a file, restrict permissions and delete it after use.
- Do not enable debug traces or verbose logging without knowing whether tools print headers or credentials.

Pay special attention to pipelines from forks or unprotected branches. Code in a merge request can modify a job's script; if the job receives a token with cloud or Vault access, malicious code can exfiltrate the token. Never grant ID tokens with sensitive audiences or permissions to untrusted pipelines. Use protected refs, rules, protected environments, and appropriate Runners to control execution paths.

## Designing Trust Policies on Least Privilege

A secure OIDC setup requires constraints on both GitLab and the relying party. Restricting only one side may not be enough.

| Control layer | Question to answer | Example |
|---|---|---|
| CI/CD job | Which job actually needs an ID token? | Only the `deploy_production` job declares the token |
| Audience | Which service is the token for? | `sts.amazonaws.com` or the Vault URL |
| Issuer | Which system is permitted to issue tokens? | GitLab.com or the GitLab Self-Managed URL |
| Subject/project | Which project is trusted? | Only `my-group/my-project` |
| Ref | Which refs are allowed to request access? | Protected branch `main` or protected release tags |
| Environment | Which environment is being deployed? | Only the protected `production` environment |
| Permission policy | What can the exchanged credentials do? | Update only one application's resources |
| Lifetime | How long are tokens and credentials valid? | Only long enough to complete the task |

Trust policies should be stricter for production than for test environments. For example, a production role trusts only the release project, allowed protected branches or tags, and jobs bound to the `production` environment. Test jobs can use a separate role with read or write permissions scoped to test resources.

If a project path may change, consider binding by stable ID claims when supported by the relying party. If policies match paths inside `sub`, review and update trust policies whenever a namespace or project path is renamed. Always verify actual token claims and policies after any identity changes.

## Token Lifetimes and Temporary Credentials

ID tokens include time claims such as `iat`, `nbf` (if present), and `exp`. Relying parties must validate them and reject tokens that are no longer valid. The lifetime of credentials issued after token exchange is governed by the external service's own policy; it may be shorter than or differ from the ID token's lifetime.

Do not assume tokens have a fixed duration across all GitLab instances or configurations. Inspect the `exp` claim during safe testing and cross-check it against your relying party's policy. Avoid relying on hardcoded timing assumptions inside scripts.

Temporary credentials also require least privilege. Having a short-lived OIDC token does not make an overly permissive IAM role safe. If a role can delete all resources or read all data, a job still has a huge blast radius while those credentials remain active.

## Migrating Away from Legacy CI JWT Variables

The `CI_JOB_JWT` and `CI_JOB_JWT_V2` JWT variables were previously used to integrate with external OIDC/JWT services. GitLab removed these legacy variables in GitLab 17.0. For new configurations, use the `id_tokens` keyword to declare tokens and audiences explicitly per job.

When migrating:

1. Identify jobs reading `CI_JOB_JWT` or `CI_JOB_JWT_V2`.
2. Identify the issuer, audience, and claims expected by the relying party.
3. Declare `id_tokens` with the exact audience.
4. Update the external service's trust policy to accept the new token and restrict project/ref accordingly.
5. Test in a low-privilege environment, verify signatures and claims, and then migrate release jobs.
6. Remove legacy configurations and revoke static credentials that are no longer needed.

Do not swap a legacy JWT variable for a new token while skipping audience or trust policy checks. Different services may require different audiences; your `aud` configuration must match the relying party.

## Common Errors and Fixes

### Audience mismatch

The relying party rejects the token if `aud` does not contain the value it expects. Check `aud` under `id_tokens` and the audience configuration on the service. Do not relax audience verification as a quick fix; configure the exact audience intended for each service.

### Wrong GitLab instance issuer

Tokens from GitLab Self-Managed have a different issuer than GitLab.com. Verify the instance's `iss`, discovery URL, and JWKS URI. The relying party must trust the exact issuer and be able to reach the required metadata.

### Signature verification fails

Check that the relying party fetches the correct JWKS, supports the signing algorithm, selects the right key by `kid`, and refreshes keys when the issuer rotates signing keys. Never skip signature verification or blindly accept keys provided by the token itself.

### Subject or claim mismatch

A branch, project path, or ref may not match the trust policy. Inspect the `sub` claim and additional claims in a token from the corresponding job. If a project or namespace was renamed, review path-based conditions.

### Token expired or not yet valid

The relying party must validate `exp` and `nbf` against the system clock. Significant clock skew can cause tokens to be rejected. Do not extend lifetimes or bypass checks just to hide time synchronization issues.

### Job does not receive the ID token

Confirm the job declares `id_tokens` at the right level, the variable name is referenced accurately, and the pipeline is running with the updated configuration. Other jobs do not automatically receive tokens without declaring them.

### Token leaked in logs

If a token appears in logs, treat it as compromised. Revoke or disable associated permissions at the relying party if possible, check audit logs, inspect artifacts/caches, and fix scripts to prevent printing the token. Even for short-lived tokens, determine their validity window and what permissions they could exchange for.

### Token is valid yet authorization is still denied

Successful verification only proves the token was issued by a trusted issuer and passed authentication checks. The relying party may still deny access due to its trust policy or permission policy. Check both role assumption conditions and the permissions attached to the assumed role.

## Steps to Roll Out OIDC for a Job

When integrating a new service, follow this sequence:

1. **Identify resources:** determine which service the job must access, what actions it needs, and in which environment.
2. **Choose the issuer:** confirm GitLab.com or GitLab Self-Managed and the exact issuer URL.
3. **Configure the relying party:** register the issuer, discovery/JWKS, audience, and trust policy.
4. **Scope identity:** bind the appropriate project, subject, protected ref, and environment.
5. **Declare the token:** add `id_tokens` to the job and set the audience expected by the service.
6. **Exchange the token:** use the protocol or SDK supported by the service to obtain short-lived credentials.
7. **Scope permissions:** grant least privilege and appropriate lifetimes to the issued credentials.
8. **Verify security:** check signature, issuer, audience, claims, lifetimes, and logs; test denial cases as well.
9. **Operate:** monitor audit logs, review trust policies, and update them whenever project paths, branches, or environments change.

## Key Takeaways

- A GitLab ID token is a JWT signed by GitLab, used to prove job/pipeline identity to an external relying party.
- OIDC federates identity; an ID token does not grant resource access on its own.
- `iss` identifies the issuer, `aud` identifies the recipient, and `sub` identifies the subject; `exp` and `nbf` bound the valid time window.
- `id_tokens` declares tokens at the job level and injects them via environment variables for the chosen audience.
- Relying parties must verify the signature using JWKS, along with issuer, audience, lifetime, and claims before granting access.
- Use trust policies scoped to projects, protected refs, and environments; permission policies on issued credentials must also follow least privilege.
- ID tokens are bearer credentials: do not print them, store them in artifacts/caches, or issue them to untrusted pipelines.
- Use `id_tokens` instead of the removed `CI_JOB_JWT` and `CI_JOB_JWT_V2` variables.

## Self-Check Questions

1. How does an OIDC ID token differ in purpose from `CI_JOB_TOKEN` and an OAuth access token?
2. Why must a relying party verify the signature, issuer, and audience instead of just decoding the payload?
3. A job declares `aud: sts.amazonaws.com`. Which condition in AWS must match this audience?
4. Why should a trust policy constrain the project and protected ref instead of accepting every token from GitLab?
5. If an ID token is verified successfully yet the job still cannot deploy, which policies should you check next?
