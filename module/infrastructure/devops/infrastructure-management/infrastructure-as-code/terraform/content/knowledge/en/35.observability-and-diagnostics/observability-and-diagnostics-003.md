# Investigating Authentication, Authorization, Account, and Region Errors

## 1. Why separate these error groups?

Terraform often calls multiple systems in a single run: cloud provider APIs, state backend, module registry, secret managers, Kubernetes API, or internal services. A connection or access error can appear during init, plan, refresh, or apply, yet originate in different layers.

When investigating, distinguish at least four questions:

1. **Authentication:** can the system identify who is calling the API?
2. **Authorization:** is that identity allowed to perform the action on the resource?
3. **Account context:** is the request targeting the right account, subscription, project, tenant, or role?
4. **Region and endpoint:** is the request going to the right region, partition, cloud environment, and API endpoint?

A valid credential may still lack permissions. A role with sufficient permissions may be assumed in the wrong account. The right account may still call the wrong region or endpoint. Broadening permissions or rotating tokens immediately upon seeing an error can mask the root cause and expand the blast radius.

Classify the error first, verify the identity and target context, and only then adjust credentials, policies, or provider configuration.

## 2. Distinguishing authentication and authorization

**Authentication** verifies who the caller is. Examples: a valid access key, a trusted OIDC token, a service principal signing in successfully, or a Kubernetes token accepted by the API server.

**Authorization** decides what the caller is allowed to do. Examples: a role having permission to create a volume, a principal allowed to read a resource group, or a Kubernetes RoleBinding allowing updates to a Deployment in a namespace.

| Observation | Likely layer | First question |
|---|---|---|
| Invalid credentials, invalid signature | Authentication | Is the credential source right and still valid? |
| Expired token/session | Authentication/session | Did the token expire or did refresh fail? |
| AccessDenied, Forbidden | Authorization | Which principal and policies are being evaluated? |
| Resource not found in another account | Account context | Is the provider using the right account/project? |
| Endpoint/region unavailable | Region/endpoint | Is the provider calling the right region and partition? |
| DNS timeout or TLS error | Network/endpoint | Can the runner resolve and verify the right endpoint? |

HTTP status codes are not always enough to draw conclusions. Some APIs return 404 to conceal the existence of resources the caller is not permitted to see. Combine the response, provider diagnostic, current identity, and audit logs.

## 3. Mapping the credential chain before changing configuration

A provider can obtain credentials from multiple sources: environment variables, profiles, config files, workload identity, instance roles, managed identities, or credential processes. Precedence depends on the SDK, provider, and runtime environment.

Before making changes, record:

- Which provider alias raised the error.
- Expected credential source.
- Actual credential source on the runner.
- Final identity/role after role assumption or federation.
- Target account/project/subscription.
- Region and endpoint.
- Job or user that triggered Terraform.

Do not print the entire environment or credential files to find keys. Those actions can leak secrets into CI logs. Use cloud CLI identity commands or data sources that expose only non-sensitive identifiers, and control output access.

## 4. Provider credentials and backend credentials are two separate flows

Terraform initializes the backend via `init`. The backend authenticates to read/write state and perform locking. The provider authenticates to call resource management APIs.

These two flows may share a credential chain, but they are not identical by default.

Example configuration using the AWS provider and S3 backend:

~~~hcl
terraform {
  backend "s3" {
    bucket = "company-tf-state"
    key    = "network/production.tfstate"
    region = "ap-southeast-1"
  }
}

provider "aws" {
  region = "ap-southeast-1"
}
~~~

If `init` reports AccessDenied, check backend permissions such as reading/writing objects, accessing the lock mechanism, and KMS keys. If `init` succeeds but `plan` reports AccessDenied when calling EC2, check the provider identity and IAM permissions for the corresponding API.

Provider `assume_role` does not automatically configure permissions for the S3 backend. The backend needs its own credentials and target configuration according to what the backend supports.

## 5. Verifying actual identity before plan/apply

Do not infer identity from a profile name, role name in a variable, or job name. Verify the actual principal recognized by the cloud.

AWS data source example:

~~~hcl
data "aws_caller_identity" "current" {}

data "aws_region" "current" {}

output "execution_identity" {
  value = {
    account_id = data.aws_caller_identity.current.account_id
    arn        = data.aws_caller_identity.current.arn
    region     = data.aws_region.current.name
  }
}
~~~

The output above provides the account ID, ARN, and region to verify context. Do not output access keys, secret keys, session tokens, or credential files.

In CI, a cloud CLI identity command can be run before Terraform, provided both the CLI and Terraform use the same credential source. If the CLI uses profile A while the provider picks up environment credential B, the CLI verification result does not represent the provider.

If multiple provider aliases exist, verify each alias or each target role/account.

## 6. Investigating AWS authentication

The AWS provider can receive credentials through several mechanisms, such as:

- Environment variables.
- Shared credentials/configuration profiles.
- IAM role attached to compute.
- Web identity/OIDC.
- Assume role from a source identity.
- Credential process or SDK chain.

Common errors:

- Invalid or disabled access key ID.
- Secret key mismatch.
- Missing or expired session token.
- OIDC token issuer/audience/subject mismatch with trust policy.
- Runner picking up the wrong profile or environment variables.
- Clock skew on the runner causing invalid request signatures.
- Role assumption denied or session not refreshed.

Do not create new keys immediately upon seeing an error. First verify which credential source Terraform is using, expiration time, final role, and corresponding CloudTrail events.

## 7. AWS AssumeRole and role chains

A pipeline may start from an OIDC role and then assume a deployment role in a target account.

General flow:

~~~text
CI workload
  -> OIDC token
  -> source role
  -> sts:AssumeRole
  -> target role
  -> AWS provider API
~~~

Check both sides:

- Does the source principal have permission to call `AssumeRole` on the target role?
- Does the target role's trust policy trust the source principal?
- Is an External ID or session tag required?
- Does the target role have policies for the required resources/actions?
- Is the session duration within limits?
- Do SCPs, permission boundaries, or session policies narrow permissions?

Provider example:

~~~hcl
provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn     = var.deployment_role_arn
    session_name = "terraform-deploy"
  }
}
~~~

This example only illustrates provider role assumption. Source credentials must still be supplied by an appropriate mechanism; the target role must have a trust policy allowing the source identity.

## 8. Expired tokens and refresh errors

`ExpiredToken` or equivalent messages typically occur when session credentials expire before Terraform completes.

Possible causes include:

- Plan/apply runs longer than the session duration.
- CI issues a token once and does not refresh it.
- The credential process fails or is no longer running.
- Short-lived OIDC token expires while the job waits too long for approval.
- The apply job reuses an artifact without issuing fresh credentials.
- The runner retains a stale credential cache.

A saved plan may be created in the plan job, but the apply job usually needs its own valid credentials at apply time. Do not store session tokens in artifacts for reuse after approval.

Remediation:

1. Check credential issuance and expiration times.
2. Verify whether the provider/SDK supports refresh for that credential source.
3. Issue fresh credentials in the apply job after approval.
4. Choose a session duration aligned with job duration and platform limits.
5. If apply fails midway, check state and resources before re-running.

Do not assume every credential type refreshes automatically. Check the behavior of the SDK/provider and the actual execution environment.

## 9. OIDC federation: checking issuer, audience, and subject

When CI uses OIDC, the cloud identity provider verifies tokens based on claims. Three attributes are usually critical:

- **Issuer (iss):** the system that issued the token.
- **Audience (aud):** the service the token was issued for.
- **Subject (sub):** the workload identity, repository, branch, environment, or workflow per the platform.

If any claim does not match the trust policy, `AssumeRole` or federation may be denied even if the job obtained a token.

Check:

- Issuer URL is correct and registered.
- Audience matches the expected cloud value.
- Subject matches the repository/ref/environment.
- Workflow event falls within the trusted scope.
- Protected branches/environments are configured.
- Token is issued to the right job and not exposed in logs.

Do not loosen trust conditions to broad wildcards just to make a pipeline pass. Determine the exact claims from CI documentation and policies, and restrict to the necessary execution sources.

## 10. Investigating Azure authentication

The Azure provider can authenticate via service principal, managed identity, workload identity federation, or Azure CLI depending on the environment and provider configuration.

Questions to verify:

- Which Tenant ID is being used?
- Which Client/Application ID is authenticating?
- Is the credential or federated identity valid?
- Which Subscription context is selected?
- Does the principal have role assignments at the required scope?
- Is the provider using the right cloud environment?

Sign-in errors typically relate to tenant, client ID, secret/certificate, federated credential, or token audience. Permission errors typically relate to role assignments, scope, or deny assignments.

Do not confuse Tenant ID with Subscription ID. A tenant is the identity boundary; a subscription is a resource and billing scope in Azure.

## 11. Azure provider: verifying tenant and subscription

Provider configuration example:

~~~hcl
provider "azurerm" {
  features {}

  tenant_id       = var.tenant_id
  subscription_id = var.subscription_id
}
~~~

A data source can be used to inspect the context the provider is using:

~~~hcl
data "azurerm_client_config" "current" {}

output "azure_execution_context" {
  value = {
    tenant_id       = data.azurerm_client_config.current.tenant_id
    subscription_id = data.azurerm_client_config.current.subscription_id
    client_id       = data.azurerm_client_config.current.client_id
    object_id       = data.azurerm_client_config.current.object_id
  }
}
~~~

These values are identifiers, not secrets. Even so, expose them only where access is appropriately restricted since account metadata may be internal information.

Compare the actual tenant/subscription against the approved target environment before applying.

## 12. Azure RBAC and scope

Azure role assignments can be scoped at multiple levels:

- Management group.
- Subscription.
- Resource group.
- Specific resource.

A principal with Contributor on resource group A does not automatically have permissions on resource group B. Role assignments can also be restricted by deny assignments, management policies, or higher-level permissions.

When encountering `AuthorizationFailed`, identify:

1. Actual principal object ID.
2. Denied action.
3. Resource ID and scope.
4. Existing role assignments.
5. Relevant deny assignments or policies.
6. When the role assignment was created and propagation time.

Do not grant Owner across an entire subscription just to fix one resource creation error. Identify the missing action and grant the narrowest role/scope that meets the requirement.

## 13. Investigating Google Cloud authentication

The Google provider typically uses Application Default Credentials (ADC), service account impersonation, or Workload Identity Federation.

Verify:

- Which credential source is being selected.
- Final principal after impersonation.
- Target Project ID.
- Organization/folder/project hierarchy.
- Whether required APIs are enabled.
- Whether IAM roles are scoped to the right project/resource.
- Whether the quota project is properly configured if needed.

An authentication error may occur because ADC picked up the wrong local account or an unsuitable credential file for CI. An authorization error may occur because the service account lacks an IAM role, or the principal lacks permission to impersonate the target service account.

Do not put service account private key JSON files into repositories or artifacts. Prefer Workload Identity Federation or short-lived credential mechanisms.

## 14. Google Cloud project and impersonation

Provider configuration example:

~~~hcl
provider "google" {
  project = var.project_id
  region  = var.region
}
~~~

If using service account impersonation, the provider needs the source principal to have permission to impersonate the target service account under the appropriate policy.

Verify these values:

- Project ID, not just the project display name.
- Project number if required by policies or services.
- Service account email being impersonated.
- Source principal.
- Required impersonation role.
- IAM permissions on the target resource.
- API enablement and quota project.

The project selected in the provider may differ from the project used for quota or credentials. Check each context explicitly when the API returns quota or permission errors.

## 15. Distinguishing account context from access permissions

A "resource not found" error can happen because:

- The resource truly does not exist.
- The provider is in a different account/subscription/project.
- The region is incorrect.
- The resource ID or name is wrong.
- The principal is not permitted to see the resource.
- The API endpoint or cloud partition is wrong.

Do not conclude a resource was deleted solely from a 404 message. Verify caller identity, target account, region, resource ID, and audit logs.

For multi-account environments, record the target account/project/subscription explicitly in pipeline metadata and diagnostic outputs. Policies can be used to block apply if the identity or account is not on an allowlist.

## 16. Account guardrails before apply

Preconditions or policy checks can be added to verify the target account. AWS example:

~~~hcl
data "aws_caller_identity" "current" {}

variable "expected_account_id" {
  type = string
}

resource "aws_s3_bucket" "logs" {
  bucket = var.bucket_name

  lifecycle {
    precondition {
      condition     = data.aws_caller_identity.current.account_id == var.expected_account_id
      error_message = "AWS provider is using the wrong account for the selected environment."
    }
  }
}
~~~

A precondition stops a resource operation when the account does not match. In real modules, place guardrails at an appropriate scope or policy layer to avoid excessive logic duplication.

An HCL check does not replace IAM protections, trust policies, or CI environment controls. Anyone with permission to edit the configuration can also edit the expected account. Combine with protected variables, code review, and organization policies.

## 17. Region and endpoint as part of target context

Region is not just a convenience variable. It determines the API endpoint, where resources are created, service availability, and certain limits.

Common errors:

- Provider uses a default region from the environment instead of a module variable.
- Local profile selects a different region than CI.
- Provider alias points to a different region.
- Resource is referenced in the wrong region.
- Service is not available in the selected region.
- Custom endpoint or cloud partition mismatch.
- Incompatible region for a snapshot, volume, or key.

Verify the actual region of each provider alias and compare it with the target environment. Do not look only at input variables; environment variables or profiles can override values depending on the credential/configuration chain.

## 18. AWS region, partition, and endpoint

AWS has multiple partitions, such as commercial, China, and GovCloud. ARNs and endpoints depend on the partition. A role ARN or service endpoint valid in one partition may not work in another.

Provider example:

~~~hcl
provider "aws" {
  region = var.aws_region
}
~~~

When using an endpoint override or private endpoint, check:

- Region.
- Partition.
- Service endpoint.
- DNS resolution.
- TLS certificate.
- Proxy.
- VPC endpoint policy.
- IAM permissions and resource policies.

Do not configure an endpoint override to mask DNS errors or use the wrong region. The endpoint must match the real cloud environment and service.

## 19. Provider aliases for multiple accounts or regions

A root module can manage multiple accounts/regions. Provider aliases make the context explicit:

~~~hcl
provider "aws" {
  alias  = "primary"
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "backup"
  region = "ap-southeast-2"

  assume_role {
    role_arn = var.backup_role_arn
  }
}

resource "aws_s3_bucket" "primary_logs" {
  provider = aws.primary
  bucket   = var.primary_bucket_name
}

resource "aws_s3_bucket" "backup_logs" {
  provider = aws.backup
  bucket   = var.backup_bucket_name
}
~~~

With aliases, verify the identity and region separately for each provider. Do not infer which account a resource belongs to solely from the resource address name.

Child modules need to declare provider requirements and receive appropriate provider configurations via the `providers` meta-argument. If alias mapping is wrong, a module may create resources in an unintended account/region.

## 20. Child modules and provider mapping

Example calling a module with a provider alias:

~~~hcl
module "regional_network" {
  source = "./modules/network"

  providers = {
    aws = aws.primary
  }

  vpc_cidr = var.vpc_cidr
}
~~~

If a module requires multiple aliases, declare `configuration_aliases` in the child module's `required_providers` and pass each alias from the caller under the exact name.

Provider configuration errors often appear when a child module requires an alias that the caller fails to pass, or the module falls back to an unintended default provider.

When investigating, read the provider requirements of the running module and determine the actual mapping. Do not arbitrarily add `provider` blocks inside shared child modules if the architecture requires the caller to control credentials.

## 21. Errors 401, 403, and 404

Common codes:

| Code | Common meaning | Investigation direction |
|---|---|---|
| 401 Unauthorized | Missing, invalid, expired credentials, or unaccepted token | Verify credential source, issuer, audience, expiration |
| 403 Forbidden | Identity recognized but lacks permissions or blocked by policy | Verify principal, action, resource scope, deny policies |
| 404 Not Found | Resource does not exist or API hides resource due to permissions/context | Verify account, region, resource ID, and read permissions |
| 429 Too Many Requests | Rate limit or API quota | Check throttling, retry, and concurrency |
| 5xx | Service or endpoint error | Check service health, endpoint, and controlled retry |

Some providers translate API errors into custom messages. Use full diagnostics with secrets scrubbed; combine with audit events to identify the actual principal, action, and resource.

Do not fix a 401 by adding IAM policies. Do not fix a 403 by creating new keys if authentication already succeeded.

## 22. AccessDenied errors and finding the denying policy

A request can be denied by multiple policy layers:

- Identity policy attached to user/role/service account.
- Resource-based policy.
- Trust policy when assuming a role.
- Permission boundary.
- Session policy.
- Organization policy or service control policy.
- VPC endpoint policy.
- KMS key policy.
- Deny assignment or policy on another platform.

An allow policy at one layer does not guarantee the request is permitted if there is an explicit deny or another control layer blocks it.

Workflow:

1. Record the denied action and resource.
2. Identify the actual principal.
3. Identify the account/project/subscription and scope.
4. Find the corresponding audit event.
5. Inspect the identity policy and resource policy.
6. Inspect boundaries, organization policies, and endpoint policies.
7. Make the narrowest necessary policy change.
8. Re-run `plan` and review the impact.

Do not use temporary administrator permissions as a default diagnostic approach. If break-glass access is required, there must be explicit approval, time bounds, auditing, and revocation.

## 23. Region or resource not found errors

If a resource was created in region A but a data source searches in region B, Terraform may report it not found even though the resource exists.

With multiple provider aliases, check:

- Which alias created the resource.
- Which alias the data source uses.
- Which provider mapping the module receives.
- The region of both the resource and data source.
- The account of both.
- Provider endpoint overrides.

A resource address in Terraform state does not by itself indicate the cloud region if the provider context changed. Do not edit state to resolve a region error before verifying the remote object.

## 24. DNS, proxy, and private endpoints

Authentication errors can be confused with network errors. For example, a runner calls the wrong endpoint or a proxy returns an HTML/401 response instead of the expected API response.

Check layer by layer:

1. Does DNS resolve the hostname properly?
2. Can TCP/TLS connect to the endpoint?
3. Are the certificate chain and hostname valid?
4. Is a proxy modifying requests/headers or blocking the endpoint?
5. Is the private endpoint in the right region/VPC/subnet?
6. Is the token sent to the right audience/service?

Do not disable certificate verification or bypass proxy policies just to "try to make it work". Fix the trust store, DNS, allowlist, or endpoint configuration according to the architecture.

## 25. System time and request signing

Some authentication mechanisms sign requests based on timestamps. If the runner's clock is skewed significantly, signatures can be rejected even when the access key is valid.

Signs:

- `SignatureDoesNotMatch`.
- Request timestamp outside the allowed window.
- Token "not yet valid" or already expired.
- Error occurs only on one runner.

Check host/container time synchronization and NTP configuration per environment. Do not share logs containing `Authorization` headers or signed request URLs because they may contain credentials usable for access.

## 26. Provider configuration and environment variables

Environment variables can affect provider selection, credential sources, regions, or endpoints. A reused runner may still carry variables from a previous job if not isolated properly.

Practices:

- Use ephemeral runners or job isolation where appropriate.
- Declare region/account explicitly.
- Do not dump the entire environment.
- Delete temporary credential files after jobs per policy.
- Do not share the same default profile across multiple environments.
- Avoid letting environment variables silently override configuration.
- Record non-sensitive metadata about identity and target context.

When an error occurs only in CI while local works, compare credential source, provider version, environment variables, runner image, DNS/proxy, and target context. Do not copy full local credentials into CI.

## 27. Diagnosing in Terraform plan/apply

`plan` and `apply` may call different APIs. `plan` typically refreshes resources, queries data sources, and computes changes; `apply` also calls APIs to create, update, or delete.

Therefore:

- A successful `plan` does not prove the apply role has write permissions.
- A 403 during `apply` does not necessarily mean the plan role is wrong.
- A data source may require separate read permissions.
- Refresh may fail before Terraform displays resource diffs.
- Provider aliases may use different roles for different resources.

Record the exact failing step: init, refresh, data source, plan, create, update, delete, or state write. From there, isolate the backend, provider, and action.

Do not enable debug logs containing sensitive requests/responses on public pipelines. If deep diagnostics are needed, use a restricted-access runner, short retention, and scrub tokens/headers before sharing.

## 28. Ordered investigation workflow

A short runbook:

**Step 1 — Scope the issue**

- Workspace, run ID, commit, and root module.
- Failing job and Terraform step.
- Related provider resource/data source.
- Environment and target account.

**Step 2 — Verify identity**

- Expected and actual credential source.
- Final principal/role.
- Token/session validity.
- Trust/federation conditions.

**Step 3 — Verify target context**

- Account/subscription/project.
- Tenant/organization.
- Region/partition/endpoint.
- Provider aliases and child module mappings.

**Step 4 — Classify the error**

- Authentication.
- Authorization.
- Account mismatch.
- Region/endpoint.
- Network/DNS/TLS.
- Quota/rate limit or service error.

**Step 5 — Check policies/audits**

- Denied action and resource.
- Role assignment/identity policy.
- Resource policy, boundaries, and organization policies.
- Audit events.

**Step 6 — Apply minimal fix and verify**

- Adjust the right credentials, context, or permissions.
- Generate a new plan if configuration or identity changed.
- Review the plan.
- Run apply only after appropriate approval.
- Record results and root cause.

## 29. Symptom and remediation table

| Symptom | Possible cause | Check step |
|---|---|---|
| InvalidClientTokenId | Wrong or revoked access key | Check credential source and status |
| ExpiredToken | Session expired | Check expiration and refresh |
| AccessDenied during AssumeRole | Source lacks permission or wrong trust policy | Check both sides of role assumption |
| AccessDenied creating resource | Missing IAM action or resource scope | Find action/resource in audit logs |
| 401 from Azure API | Wrong tenant/client/federation | Verify tenant, client ID, and audience |
| 403 from Azure Resource Manager | RBAC scope or deny assignment | Check principal and role assignments |
| Google ADC picks wrong account | Credential chain prioritizes another source | Verify ADC source and impersonation |
| Google permission denied | Missing IAM role or wrong project | Check project ID and policies |
| Resource not found | Wrong account, region, or ID | Verify identity and target context |
| Endpoint timeout | DNS, route, proxy, or firewall | Check from the runner itself |
| SignatureDoesNotMatch | Credential or clock/request signing | Check credential source and system time |
| Plan works, apply denied | Apply requires separate write permissions | Check apply identity and actions |

## 30. Example checking target account with policy

Beyond HCL preconditions, organizations can use policy-as-code to block plans when the account/project is not in an allowlist.

A policy should check:

- Provider configuration target.
- Resource account/project/subscription.
- Environment tags or workspace mappings.
- Principal/role used for apply if metadata is available.
- Region allowlist.
- Resource types and scope of changes.

Policies can only inspect data provided in their input. Do not assume all credential claims appear in plan JSON. For actual identity, fetch metadata from the runner/cloud audit or a trusted preflight step.

Do not place account allowlists only in variables that untrusted PRs can edit. Use protected environment variables, protected policy repositories, or organization-level guardrails.

## 31. Protecting data during investigation

Diagnostic output can contain sensitive information. Before saving logs or sending them to others, strip out:

- Access keys, secret keys, and session tokens.
- Authorization headers and signed URLs.
- Client secrets, private keys, and certificate private material.
- Credential file contents.
- Raw state or saved plans.
- Secret values from variables/data sources.
- Internal endpoints if policy restricts sharing.

Save run ID, timestamp, principal ARN/object ID, account/project ID, region, action, resource ID, and error code when that metadata is permitted to be shared.

Do not ask developers to paste tokens or passwords into tickets for diagnosis. Use audit logs and identity metadata instead of authentication secrets.

## 32. Fixes that easily make things worse

| Wrong approach | Risk | Appropriate approach |
|---|---|---|
| Granting Administrator/Owner to stop 403 | Blast radius increases sharply | Find missing action and scope |
| Creating new static keys immediately on 401 | Hides credential chain picking wrong source | Verify principal and credential source |
| Disabling MFA or federation conditions | Lowers trust boundary | Fix exact claims or trust mapping |
| Changing region randomly | Resources may be created in wrong place | Verify target environment and provider aliases |
| Disabling endpoint TLS verification | Opens MITM risk | Fix CA trust and endpoint |
| Printing the entire environment | Leaks tokens and secrets | Print non-sensitive allowlisted metadata |
| Editing state so resource "appears" | Breaks mapping and hides root cause | Verify account/region before considering state operations |
| Retrying old apply after credential error | State may have partially changed | Inspect state and generate a new plan |
| Using one role for all accounts | Hard to restrict permissions and audit | Separate roles per environment/account |
| Granting overly broad backend permissions | Exposes state and sensitive data | Scope state access by key/workspace |

## 33. Pre-apply checklist

**Authentication**

- Is the credential source clearly identified?
- Does the actual principal match the workload or user?
- Is the token/session valid for the job duration?
- Do OIDC issuer, audience, and subject match the trust policy?
- Are static keys avoided and secrets kept out of logs?

**Authorization**

- Does the role have the required actions for the resources?
- Is the resource scope narrowly bounded?
- Have trust policies, resource policies, boundaries, and organization policies been checked?
- Does the backend have separate, appropriate state/lock permissions?

**Account and region**

- Do account/subscription/project/tenant match the environment?
- Are provider aliases and child module mappings accurate?
- Are region/partition/endpoint correct?
- Do data sources and resources use the same expected context?
- Is there a guardrail blocking apply to accounts outside the allowlist?

**Operations**

- Are the failing step and specific action/resource known?
- Can audit logs identify the principal and denial reason?
- Was the plan regenerated after context/policy changes?
- Is approval tied to the right plan?
- Is run metadata saved without saving credentials?

## 34. Key takeaways

When Terraform hits authentication, authorization, account, or region errors, check across four distinct layers: whether credentials authenticate, whether the principal is authorized for the action, whether the provider targets the right account/project/subscription, and whether requests reach the right region/endpoint. Provider credentials and backend credentials also need to be investigated separately.

Verify actual identity instead of guessing from profile or role names. Check trust policies during role assumption/federation, policies and resource scopes for 403s, account context for 404s, and region/partition/endpoints when resources are missing or APIs are unavailable. With multiple provider aliases, verify each alias and its mapping into child modules.

Fix the narrowest root cause, protect credentials and diagnostic output, generate a new plan when identity or target context changes, and review before applying. Do not grant broad admin rights, disable TLS/MFA, or edit state to hide errors. A solid diagnostic process restores pipelines while preserving least privilege, environment accuracy, and auditability.
