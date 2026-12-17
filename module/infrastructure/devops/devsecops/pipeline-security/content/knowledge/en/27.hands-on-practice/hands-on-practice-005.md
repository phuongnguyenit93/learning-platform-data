# Designing Source- and Environment-Scoped Short-Lived Credential Issuance

This hands-on lab designs a deployment credential issuance model bound to exact code source and target environment. Rather than storing long-lived access keys or passwords in repositories, workflows authenticate via workload identity/OIDC, exchange tokens for short-lived access sessions, and receive permissions strictly limited to the resources required for deployment. Staging and production maintain separate trust policies, roles, approvals, and audits. Requests from forks, unprotected branches, or non-allowlisted workflows must be denied before receiving credentials.

In module `DEVSECOPS_PIPELINE_SECURITY`, this belongs to the **Comprehensive Practice** section and focuses on **designing source- and environment-scoped short-lived credential issuance**. The expected outcome is a testable design: identify caller and source, map environments, configure trust policies, restrict permissions and TTLs, pass credentials safely, handle revocation/expiration, and collect evidence proving valid cases succeed while invalid cases are blocked.

## 1. Lab Objectives

Upon completion, learners can:

- Draw the flow from source repository, workflow, and environment approval to the credential broker and target systems.
- Distinguish workflow identity from resource access permissions.
- Bind tokens to issuer, audience, repository, ref, workflow, or environment based on identity provider capabilities.
- Separate roles and trust policies for staging, production, and distinct deployment purposes.
- Issue short-lived credentials with narrow scopes, explicit TTLs, and server-side expiration.
- Confine credentials to the proper job/process; keep them out of logs, outputs, caches, and artifacts.
- Verify artifact state and approvals immediately prior to side-effecting actions.
- Revoke dynamic leases, handle active sessions, and investigate via audit logs.
- Write negative tests proving invalid sources or environments cannot obtain credentials.

## 2. Lab Scenario and Scope

A development team maintains the application repository `acme/payments-api`. The repository runs build workflows on pull requests and release workflows on protected branches/tags. Container artifacts are pushed to a registry using immutable digests. The deployment pipeline updates services across environments:

| Environment | Target Resources | Needed Permissions | Issuance Conditions |
|---|---|---|---|
| Development | Test service in dev account | Update dev service and read required metadata | Permitted workflow on development branches |
| Staging | Staging service in staging account | Update exact staging service/cluster | Protected source, verified artifact, and staging policy |
| Production | Production service in production account | Update exact production service/cluster | Release workflow, protected ref, environment approval, and verified artifact digest |

The lab uses GitHub Actions as the CI example and AWS STS/OIDC as the credential broker example. Similar principles apply to Vault, Azure Workload Identity Federation, Google Workload Identity Federation, or internal brokers. Organization names, repositories, accounts, regions, roles, clusters/services, and digests in examples are placeholders; substitute approved sandbox values.

**Lab limits:** use test accounts and services containing zero real data. Do not create production access keys, place real secrets in workflows, or test trust policies on live accounts without change approval.

## 3. Flow Diagram and Trust Boundaries

Target flow:

```mermaid
flowchart LR
    A["Protected source + reviewed workflow"] --> B["Build and scan without deploy credentials"]
    B --> C["Artifact digest + provenance"]
    C --> D["Environment approval"]
    D --> E["Isolated deploy job"]
    E --> F["OIDC workload identity"]
    F --> G["Trust policy / STS broker"]
    G --> H["Short-lived scoped session"]
    H --> I["Deploy exact digest to target"]
    I --> J["Audit and session expiry"]
    G --> K["Deny if source or environment mismatches"]
```

Boundaries to preserve:

1. **Build vs. deploy:** build jobs hold no deployment credentials; deploy jobs execute no scripts controlled by pull requests.
2. **Source vs. environment:** staging identities cannot assume production roles; production roles accept only protected sources and workflows.
3. **Caller vs. broker:** tokens must be issued by a trusted issuer, carry the proper audience, and match trust policy claims.
4. **Broker vs. resources:** sessions carry only required actions/resources, short lifetimes, and audit logs.
5. **Artifact vs. action:** deployments use verified digests rather than resolving mutable tags after approval.

Never rely solely on caller-supplied branch names, labels, or inputs as proof. The broker must verify the token and policy; the workflow must also verify artifacts and approvals before requesting credentials.

## 4. Preparing Inventory and Trust Matrix

Before configuration, explicitly document identities, sources, and intended permissions. Example:

| Component | Staging | Production |
|---|---|---|
| Repository | `acme/payments-api` | `acme/payments-api` |
| Source condition | Protected branch `main` or policy-approved release candidate | Protected release tag/ref |
| Environment | `staging` | `production` |
| Workflow | Reviewed/pinned deploy workflow | Reviewed/pinned release/deploy workflow |
| OIDC audience | `sts.amazonaws.com` | `sts.amazonaws.com` |
| Role | `PaymentsStagingDeployRole` | `PaymentsProductionDeployRole` |
| Session duration | 900 seconds or as required | 900 seconds; require revalidation for a new session |
| Resource scope | Single staging service | Single production service |
| Approval | Per staging policy | Independent required reviewers |
| Audit | CloudTrail and CI run records | CloudTrail, CI runs, environment approvals, and deployment records |

The matrix should also list owner, account ID, role ARN, cluster/service ARN, policy revision, workflow revision, and review date. Never copy a staging trust policy to production by only changing the role name; source conditions and approvals must be evaluated independently.

## 5. Designing Claims and Audience

An OIDC token serves as workload identity proof from an issuer. The broker must verify signature, issuer, audience, and token validity window before evaluating authorization.

Commonly useful claims, depending on issuer/provider:

- `iss`: configured issuer.
- `aud`: audience dedicated to the target broker/service.
- `sub`: subject identifying repository, workflow, ref, or environment per issuer configuration.
- `repository_id` or tenant/repository identifier: stable identifier if provided by the issuer.
- `ref` and event type: branch/tag or trigger type.
- `workflow_ref`, `job_workflow_ref`, or workflow identity: source defining the job if emitted by the provider.
- `environment`: environment requested by the workflow if present.
- `iat`, `nbf`, `exp`: token validity timestamps.

Do not assume every identity provider supports every claim in trust conditions. Check provider documentation and inspect token claims in a sandbox without logging full tokens. With AWS IAM OIDC, trust conditions must use claim keys AWS supports as condition keys—commonly `aud` and `sub`. If finer workflow identity binding is needed, layer platform-enforced controls such as protected environments, branch/rulesets, pinned reusable workflows, and CODEOWNERS. With brokers supporting custom claims like Vault JWT auth, you can directly bind verified repository/workflow/ref/environment claims.

**Audience must be purpose-specific.** A token issued for a deployment broker should not be accepted by an unrelated service. Avoid sharing one generic audience across all accounts and actions if separation by environment/service is possible.

## 6. Creating Separate Trust Policies for Staging and Production

Example AWS IAM trust policy for staging:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowOnlyStagingEnvironment",
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::STAGING_ACCOUNT_ID:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:acme/payments-api:environment:staging"
        }
      }
    }
  ]
}
```

The production trust policy uses its own provider/account and subject:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowOnlyProtectedProductionEnvironment",
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::PRODUCTION_ACCOUNT_ID:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:acme/payments-api:environment:production"
        }
      }
    }
  ]
}
```

Both policies illustrate only `aud` and `sub` conditions. Verify the issuer's actual subject format, especially when jobs use GitHub Environments. If repository or environment names contain special characters, follow the issuer's encoded subject format. Never use broad wildcards like an entire organization for production roles.

Trust policies alone do not protect workflow definitions. Add source-control/CI platform controls:

- Only reviewed workflows on protected branches can reference the production environment.
- Protect workflow files and reusable workflows via CODEOWNERS/rulesets.
- Restrict the production environment to protected branches/tags and require independent reviewers.
- Prevent PR/fork workflows from accessing privileged runner groups or the production environment.
- Pin external reusable workflows/actions by commit SHA.
- Grant `id-token: write` only to deploy jobs needing tokens.
- Have independent owners review all trust policy and role mapping changes.

If the identity provider supports binding workflow revision, repository ID, or event type claims, add those conditions. If not, rely on protected platform controls and document the residual risk.

## 7. Scoping Role Permissions

A role should allow only the exact actions and resources needed for deployment. Illustrative policy example for a staging ECS service:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "UpdateOneStagingService",
      "Effect": "Allow",
      "Action": [
        "ecs:DescribeServices",
        "ecs:DescribeTaskDefinition",
        "ecs:RegisterTaskDefinition",
        "ecs:UpdateService"
      ],
      "Resource": [
        "arn:aws:ecs:REGION:STAGING_ACCOUNT_ID:service/STAGING_CLUSTER/payments-api"
      ]
    },
    {
      "Sid": "PassOnlyApprovedTaskRole",
      "Effect": "Allow",
      "Action": "iam:PassRole",
      "Resource": [
        "arn:aws:iam::STAGING_ACCOUNT_ID:role/PaymentsTaskRuntimeRole"
      ],
      "Condition": {
        "StringEquals": {
          "iam:PassedToService": "ecs-tasks.amazonaws.com"
        }
      }
    }
  ]
}
```

This is an illustrative skeleton; certain ECS APIs have varying resource-level permission requirements and may require additional read-only resource scopes or service conditions. Consult the service's IAM Service Authorization Reference before deploying. Never fix `AccessDenied` errors by attaching `AdministratorAccess`.

Explicitly check privilege-escalating permissions:

- `iam:PassRole` restricted only to approved task/service roles.
- Disallow creating roles, editing trust policies, or attaching new policies.
- Disallow reading arbitrary secrets if deployment does not need them.
- Disallow modifying network, IAM, or logging settings.
- Disallow deploying to other accounts, regions, or clusters.
- Disallow registry writes if the job only needs to pull artifacts.

Production has its own role inside the production account. Never use a single broad multi-account role for both staging and production.

## 8. Issuing Short-Lived STS Sessions and Enforcing Timeouts

Jobs exchange OIDC tokens for STS session credentials. Pick the shortest duration sufficient for normal operations; for example, start the lab at 900 seconds. Real duration depends on APIs, role maximum session duration, and deploy times.

Example job configuring AWS credentials:

```yaml
- name: Configure short-lived AWS session
  uses: aws-actions/configure-aws-credentials@<40_HEX_COMMIT_SHA>
  with:
    role-to-assume: arn:aws:iam::STAGING_ACCOUNT_ID:role/PaymentsStagingDeployRole
    aws-region: ap-southeast-1
    role-session-name: payments-staging-${{ github.run_id }}
    role-duration-seconds: 900
```

Actions must be pinned to reviewed full commit SHAs. Never use mutable version tags in privileged workflows. Role session names should include the run ID to aid auditing; never put secrets or personal data in session names.

An STS session expires when its duration elapses. Immediate revocation of an active session depends on the provider's service and IAM mechanisms; do not assume deleting a role session name invalidates already issued tokens. When credential exposure is suspected:

1. Block the workflow/identity from obtaining new sessions.
2. Update trust/permission policies or apply provider-supported session deny/revoke mechanisms.
3. Revoke or disable source credentials if compromised.
4. Inspect CloudTrail and target-system audits to identify actions taken.
5. Wait for or confirm session expiration per provider; do not treat runner cleanup as revocation.
6. Restore permissions only after source, workflow, and incident are resolved.

Never automatically renew sessions if a job runs long. If a new session is required, require re-verification of identity, artifact, approval, and target.

## 9. Separating Build Workflows from Deploy Workflows

Build jobs handle untrusted code and must never receive deployment credentials. Deploy jobs must run in clean environments and handle only verified artifacts.

Illustrative workflow:

```yaml
name: deploy-staging

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  deploy:
    runs-on: ubuntu-24.04
    environment: staging
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Verify approved artifact digest
        env:
          IMAGE_DIGEST: ${{ vars.STAGING_IMAGE_DIGEST }}
          SOURCE_SHA: ${{ vars.STAGING_SOURCE_SHA }}
        run: |
          set -euo pipefail
          ./trusted-tools/verify-release.sh \
            --digest "$IMAGE_DIGEST" \
            --source-sha "$SOURCE_SHA"

      - name: Configure short-lived AWS session
        uses: aws-actions/configure-aws-credentials@<40_HEX_COMMIT_SHA>
        with:
          role-to-assume: arn:aws:iam::STAGING_ACCOUNT_ID:role/PaymentsStagingDeployRole
          aws-region: ap-southeast-1
          role-session-name: payments-staging-${{ github.run_id }}
          role-duration-seconds: 900

      - name: Deploy the verified digest
        env:
          IMAGE_DIGEST: ${{ vars.STAGING_IMAGE_DIGEST }}
        run: |
          set -euo pipefail
          ./trusted-tools/deploy-service.sh \
            --environment staging \
            --image-digest "$IMAGE_DIGEST"
```

Before using:

- `verify-release.sh` and `deploy-service.sh` must come from a trusted revision/tool image, not checked out or executed from a PR head.
- `STAGING_IMAGE_DIGEST` must be an immutable digest from a verified release record, not a caller-supplied tag.
- The workflow must query provenance/signature/scan results and verify they bind to the exact digest.
- The staging environment must enforce appropriate branch/ref rules; production uses a separate environment and independent reviewers.
- Only the deploy job holds `id-token: write`; build/test jobs must not inherit this permission.
- Never place credentials in workflow outputs, artifacts, caches, or shared files.
- If verification or STS exchange fails, halt deployment; never fall back to static access keys.

This example illustrates flow only. Internal scripts must validate inputs, verify digests, and return non-zero exit codes whenever any mandatory condition fails.

## 10. Designing Source- and Environment-Scoped Vault Dynamic Credentials

If using Vault instead of STS, create separate JWT auth roles for staging and production. The broker must bind appropriate audience, issuer, and claims. Conceptual configuration example:

```hcl
resource "vault_jwt_auth_backend_role" "payments_staging" {
  backend         = "jwt"
  role_name       = "payments-staging-deploy"
  role_type       = "jwt"
  user_claim      = "sub"
  bound_audiences = ["vault://payments-staging"]

  bound_claims = {
    repository_id = "98765"
    ref           = "refs/heads/main"
    environment   = "staging"
  }

  token_policies = ["payments-staging-deploy"]
  token_ttl      = 900
  token_max_ttl  = 900
}
```

This example applies only if the issuer actually emits those claims and the Vault JWT auth backend can validate them as configured. Verify claim names, audience, and values in the platform's tokens. Never construct claims from workflow inputs and treat them as proof. For production, create a separate role/policy bound to the production environment and protected ref; add approvals in the CI platform or policy broker.

If Vault issues dynamic database credentials:

- Policies allow only the exact database role/path.
- Lease TTLs are short and max TTL is capped.
- The job holds the lease ID to request revocation.
- Vault audits record role, accessor/lease reference, and issue/revoke times.
- Secret values are never written to outputs/logs/artifacts.
- If cleanup fails to run, Vault still expires the lease automatically via TTL.
- Upon abuse detection, revoke leases or disable roles/identities per incident procedure.

Never share one Vault policy between staging and production simply because both environments come from the same repository.

## 11. Mapping Source and Environment to Permissions

Build a decision table verifiable by the broker/CI policy. Example:

| Source | Requested Environment | Decision |
|---|---|---|
| Fork pull request | Staging or production | Deny; run sandbox validation only |
| Feature branch in main repo | Development | Allow scoped dev role |
| Protected main | Staging | Allow after artifact and gate verification |
| Protected main | Production | Deny if policy requires release tag |
| Protected release tag | Staging | Allow if release policy met |
| Protected release tag | Production | Allow only after independent approval and verification |
| Workflow from another repo | Any | Deny unless repository/workflow identity is explicitly allowlisted |

Never infer environment from branch name. A branch named `production` does not confer production privileges. Never let callers pass free-form role ARNs, cloud accounts, namespaces, or Vault policies as inputs. Map environment enums to protected configurations on the workflow/broker side.

If a shared reusable workflow is used, trust policies must recognize the exact caller/reusable workflow within the provider's claim capabilities. When the broker cannot verify those claims, protect workflow definitions, repository permissions, and environment rules; document the limitation in the threat model.

## 12. Revocation, Expiration, and Failure Handling

A sound design must operate properly when jobs succeed, fail, time out, get canceled, or lose runner connectivity.

**For STS/cloud sessions:**

- Set short session durations on both role and request.
- Scope policies/sessions by resource.
- Use CloudTrail or equivalent audits to observe sessions.
- On suspected exposure, apply provider deny/revoke mechanisms and block new session issuance.
- Do not assume all issued tokens can be revoked instantaneously; keep blast radius small and wait out expiry when needed.

**For Vault dynamic leases:**

- Keep lease IDs in protected process memory/variables.
- Invoke revoke in cleanup/finally blocks upon completion.
- Enforce TTL/max TTL server-side in Vault for automatic expiration.
- Monitor leases not revoked on time and alert.
- Grant incident responders permission for emergency lease revocation.

**For both:**

- Cleanup steps are a supporting layer, not the sole expiration mechanism.
- Never log credential values for cleanup; use session/lease references.
- If the broker is unreachable, never fall back to static secrets.
- If revocation fails, log the incident/request ID, retry safely, and verify expiration.
- If a job is canceled, server-side TTL must still invalidate permissions within the configured window.

## 13. Positive and Negative Testing

Build a test matrix before putting policies into service.

| Test | Input Variation | Expected Result |
|---|---|---|
| T1 | Protected main, staging environment, valid artifact | Receives staging session, correct TTL |
| T2 | Protected release tag, valid production approval | Receives properly scoped production session |
| T3 | Fork PR requests staging role | Deny |
| T4 | Feature branch requests production role | Deny |
| T5 | Non-allowlisted repository ID | Deny |
| T6 | Wrong audience | Deny |
| T7 | Mismatched subject/environment claim | Deny |
| T8 | Expired or not-yet-valid token | Deny |
| T9 | Artifact digest mismatches provenance | Halt before credentials/deploy |
| T10 | Approval revoked before deploy | Deny or require fresh approval |
| T11 | Job canceled after receiving Vault lease | Lease revoked or expires automatically |
| T12 | STS/Vault broker outage | Fail closed; no static fallback |
| T13 | Session scope attempts to access another service | AccessDenied |
| T14 | Non-allowlisted runner or workflow | Cannot assume role |

Record request ID, run ID, role, session/lease reference, TTL, decision, and audit event. Never log tokens or secrets. For deny tests, verify the broker returned an authorization error and created no session/lease; seeing a workflow fail alone is insufficient evidence.

## 14. Verifying Evidence After Every Run

After testing, collect evidence from both CI and target systems:

1. CI run: repository, workflow, event, ref, environment, run ID, and approval.
2. OIDC/broker: verified issuer, audience, subject, granted role/lease, and duration.
3. IAM/Vault policy: trust policy revision and permission scope at issuance time.
4. CloudTrail/Vault audit: assume-role/lease issuance, session identity, and revoke/expiry.
5. Deployment platform: target resource, deployment ID, and actual artifact digest.
6. Registry/attestation: digest, signature, provenance, and trust state.
7. Runner: image/instance identity, job isolation, and lifecycle/cleanup.

Compare issue, deploy, and expiry timestamps. If a session lives longer than expected or a role is used from an unexpected workflow, investigate the trust policy. If audits cannot correlate sessions with run IDs, improve session naming/metadata and broker receipts; never log tokens to correlate data.

## 15. Design Checklist Before Real Deployment

- **Source:** Are repository ID, workflow identity, ref/event, and commit verified?
- **Environment:** Do staging and production have separate trust policies, roles, accounts, and approvals?
- **Issuer/audience:** Is the issuer pinned/allowlisted and is audience dedicated to the broker?
- **Claims:** Are only claims actually emitted by the issuer and supported by the broker used?
- **Workflow:** Are workflow definitions/reusable workflows protected and pinned?
- **Permissions:** Do only deploy jobs receive permission to request OIDC tokens?
- **Scope:** Do roles contain only needed actions/resources; are PassRole/secret accesses restricted?
- **TTL:** Do sessions/leases have short durations, max TTLs, and server-side expiry?
- **Delivery:** Are credentials absent from logs, outputs, artifacts, caches, or shared workspaces?
- **Isolation:** Are build/PR runners separated from privileged deploy runners?
- **Artifact:** Do digest, signature, provenance, and scan results match the exact artifact?
- **Approval:** Are independent approvals bound to digest and target, and checked immediately prior to side effects?
- **Revocation:** Are dynamic lease revocation, active session handling, and incident procedures defined?
- **Audit:** Can CI run, identity, session/lease, target, and deployment digest be correlated without storing secrets?
- **Failure:** Do broker/API outages, verification failures, or cleanup failures avoid static fallbacks?

## 16. Lab Result Report Template

After completing the lab, record results using this template:

```yaml
lab:
  name: short-lived-credential-by-source-and-environment
  repository_id: "98765"
  workflow_revision: "<WORKFLOW_COMMIT_SHA>"
  environments:
    staging:
      role: PaymentsStagingDeployRole
      allowed_source: protected-main
      session_ttl_seconds: 900
      positive_test: pass
      negative_fork_test: denied
    production:
      role: PaymentsProductionDeployRole
      allowed_source: protected-release
      approval_required: true
      session_ttl_seconds: 900
      positive_test: pass
      negative_feature_branch_test: denied
  evidence:
    ci_run_ids:
      - "<RUN_ID>"
    broker_request_ids:
      - "<REQUEST_ID>"
    audit_event_refs:
      - "<AUDIT_REFERENCE>"
    deployed_digest: "sha256:<DIGEST>"
  checks:
    static_secret_fallback: absent
    secret_in_logs: absent
    session_expiry_verified: true
    least_privilege_verified: true
    source_environment_binding_verified: true
  findings: []
```

Do not put tokens, passwords, private keys, or credential responses into the report. Use IDs/references queryable in audit systems. If a test has not been executed, record `not-run`; do not mark pass merely because the configuration looks right.

## 17. Sandbox Cleanup

Concluding the lab:

1. Cancel any active test workflow runs and deployments.
2. Revoke remaining dynamic Vault leases or credentials.
3. Verify STS sessions have expired; if needed, apply provider revoke/deny mechanisms.
4. Remove test trust policies/roles after preserving policy snapshots and required evidence.
5. Delete runner registrations, temporary environments, and test resources per the change plan.
6. Revoke test tokens/certificates and confirm no secrets exist in logs/artifacts/caches.
7. Retain audit records and test results per retention policy.
8. Record all findings, owners, and remediation deadlines.

Do not delete audit evidence alongside the sandbox. Evidence must persist long enough to prove roles, TTLs, deny tests, and cleanup functioned properly.

## Conclusion

Secure short-lived credential issuance requires simultaneously binding source, workload identity, audience, environment, artifact, and permitted actions. Separate staging/production roles, use OIDC or a broker to issue short-TTL sessions/leases, scope permissions by resource, confine credentials to the exact deploy job, and rely on server-side expiry if cleanup fails. Test both valid flows and invalid sources, reconcile CI runs against broker/cloud/Vault audits, and verify the actual deployed digest. When all permissions are granted strictly per verified source and environment, pipelines can deploy without storing long-lived credentials in repositories.
