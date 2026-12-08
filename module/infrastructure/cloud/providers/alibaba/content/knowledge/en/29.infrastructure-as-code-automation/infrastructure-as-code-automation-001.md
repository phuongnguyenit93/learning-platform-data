# Alibaba Cloud CLI and Execution Profile Selection

## 1. Context and Objectives

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud spanning accounts, RAM, VPC, ECS, OSS, and RDS through containers, serverless, and event-driven services. When infrastructure is deployed across multiple accounts, regions, and **dev/staging/production** environments, manual operations through the console are hard to repeat and prone to scope mistakes. **Alibaba Cloud CLI** provides the `aliyun` program to invoke APIs from the terminal and integrate them into scripts, CI/CD pipelines, and infrastructure inspection tasks.

This lesson belongs to the **IaC and Automation** chapter and focuses on a critical operational decision: **which identity is running the command, in which account/region, and by what mechanism is the profile selected?** A syntactically valid command executed with the wrong profile can return unexpected data or modify the wrong resources.

After completing this lesson, learners will be able to:

- Distinguish **CLI, credential, profile, principal, region, endpoint**, and RAM permissions.
- Check the CLI version, legacy OpenAPI command syntax, and new CLI plugin syntax.
- Create, view, edit, switch, and delete profiles using the `aliyun configure` command group.
- Explain the profile selection precedence: **`--profile` → `ALIBABA_CLOUD_PROFILE` → active profile**.
- Choose an authentication method—OAuth, CloudSSO, EcsRamRole, OIDC/RRSA, RamRoleArn, or STS—based on the execution environment.
- Verify `AccountId`, `Arn`, and region before performing operations; write fail-safe scripts for multi-environment setups.
- Connect the CLI to IaC/automation workflows and troubleshoot common errors without exposing credentials.

## 2. Operating Model of Alibaba Cloud CLI

The CLI calls Alibaba Cloud OpenAPI over HTTPS after obtaining credentials, signing the request, and routing it to the appropriate endpoint. A **profile** only packages configuration and how credentials are retrieved; it does not grant permissions on its own. Effective permissions are determined by the RAM identity, RAM policies/trust policies, and other service-level conditions.

| Term | Role | Example | Risk if confused |
| --- | --- | --- | --- |
| CLI | Terminal tool for managing cloud resources | `aliyun` | Assuming the CLI tracks state like declarative IaC |
| Credential | Information used to authenticate API requests | OAuth token, STS, AccessKey | Storing long-lived keys in source code |
| Profile | Named configuration set including mode and default region | `dev-readonly`, `prod-deploy` | A profile named `prod` actually logs into a test account |
| Principal | Identity authenticated on the Alibaba Cloud side | RAM user, assumed RAM role | Checking only the profile name and ignoring the ARN |
| RAM policy | Permissions of the principal for actions/resources | `ecs:DescribeInstances` | STS succeeds, but ECS API reports no permission |
| Region | Zone for deploying and querying resources | `cn-hangzhou`, `ap-southeast-1` | Empty query results due to a mismatched region |
| Endpoint | API host or private endpoint depending on service capability | Regional ECS endpoint | Current network cannot reach a VPC endpoint |

~~~mermaid
flowchart LR
  A["Engineer / CI runner"] -->|"command + flags"| B["Alibaba Cloud CLI"]
  B --> C["Select profile"]
  C --> D["Obtain credential<br/>OAuth / RAM / STS / OIDC"]
  D --> E["Sign request and call API endpoint"]
  E --> F["Alibaba Cloud<br/>authenticate + check permissions"]
  F --> G["JSON output or error"]
  G --> B
~~~

Three key takeaways stand out from this diagram. First, **profile does not equal account**: multiple profiles can share the same account, and a single profile can assume a role with permissions at a different scope. Second, **the region can be overridden per command**. Third, a profile name is not an authorization mechanism; only roles/RAM policies and resource permissions decide which APIs may be called.

## 3. Preparing the CLI and Recognizing Syntax

### 3.1. Installation and Version Check

Alibaba Cloud CLI supports Linux, macOS, and Windows, and comes pre-installed in Alibaba Cloud Shell. According to official documentation updated in 2026, **versions below 3.3.0 have reached end of maintenance**, so you should use a supported release and pin the version in automation environments when repeatability is required.

| Environment | Installation method | Notes |
| --- | --- | --- |
| Windows | Official installer package / PowerShell installer | Ensure `aliyun.exe` is in `PATH` |
| macOS | Homebrew or Alibaba Cloud installer package | Verify matching CPU architecture |
| Linux | Binary package or official install script after reviewing the source | Control version and execution permissions |
| Cloud Shell | Pre-installed CLI with temporary credentials tied to the login identity | No need to create a new AccessKey just for practice |

~~~bash
# Inspect the tool without accessing cloud resources.
aliyun version
aliyun --help
aliyun configure --help
~~~

Modern CLI versions use **per-service plugins**. Some commands download plugins on first invocation depending on the build and configuration; CI runners should pre-stage plugins/versions rather than relying on dynamic downloads during deployment.

### 3.2. Distinguishing Legacy OpenAPI Syntax from Plugin Syntax

Alibaba Cloud CLI can use **PascalCase API names** or **kebab-case plugin names**. Parameter names differ as well; do not mix them:

~~~bash
# Traditional command: OpenAPI operation and parameter names.
aliyun ecs DescribeInstances --RegionId cn-hangzhou --help

# New plugin command: kebab-case operation and parameter names.
aliyun ecs describe-instances --help
~~~

Two examples that only **read the ECS instance list**, with their corresponding region flags:

~~~bash
# Traditional API:
aliyun ecs DescribeInstances \
  --RegionId cn-hangzhou \
  --profile dev-readonly

# New CLI plugin:
aliyun ecs describe-instances \
  --biz-region-id cn-hangzhou \
  --profile dev-readonly
~~~

The commands above are examples for CLI builds that support the corresponding operations; if your installed build does not recognize a flag, check `--help` for **that exact operation**. Do not assume from one command that all services share the same parameter names.

## 4. Choosing an Authentication Method for a Profile

The CLI supports multiple **credential modes**. Which mode to use depends on where the CLI runs and how your organization manages identities:

| Execution environment | Typically suitable mode | Authentication mechanism | What to verify |
| --- | --- | --- | --- |
| Laptop/workstation with browser | **OAuth** | Browser-based login, with optional MFA support | Organization has configured OAuth for RAM users; least-privilege RAM permissions |
| Enterprise using SSO and Resource Directory | **CloudSSO** | Select account and access configuration after SSO login | Granted account, role, and access configuration |
| ECS or ECI instance | **EcsRamRole** | CLI fetches temporary credentials via Instance Metadata Service (IMDS) | Role attached to instance, correct role permissions, IMDS protected |
| ACK/ACS Pod with RRSA | **OIDC** | Service account token → STS AssumeRoleWithOIDC | OIDC provider, trust policy, token file, role ARN |
| Host with a source identity allowed to assume a role | **RamRoleArn** | STS AssumeRole to obtain target role permissions | AssumeRole permission, trust policy, source credentials |
| Chaining through a source role | **ChainableRamRoleArn** | Assume role from a source profile | Trust/permission chain, session, and TTL |
| System with manually issued STS tokens | **StsToken** | Temporary AccessKey + security token | Expired tokens must be rotated |
| Custom credential broker | **External** / **CredentialsURI** | Dynamically load credentials from a program/URI | Prevent leakage; control issuer and timeouts |
| Legacy compatibility when no alternative exists | **AK** | Long-lived AccessKey ID and Secret | Restrict usage; never store in Git or CI YAML |

**Principle:** prefer short-lived identities and mechanisms suited to the workload; never create AccessKeys for the root account. A profile only holds the configuration to **obtain** an identity, while execution permissions depend on roles and policies.

### 4.1. Developer Workstation: OAuth

~~~bash
# Interactive setup; complete authentication in the browser.
aliyun configure --mode OAuth --profile dev-readonly
~~~

The CLI prompts sequentially for the login portal, browser authentication, and defaults such as region and language. For RAM users, an administrator may need to create/authorize an OAuth application beforehand. After successful setup, the newly configured profile usually becomes **active**.

~~~bash
aliyun configure list
aliyun configure get --profile dev-readonly profile mode region
aliyun sts get-caller-identity --profile dev-readonly
~~~

### 4.2. ECS/ECI: Instance-Attached RAM Role

Before configuring, an administrator attaches a RAM role with least-privilege policies to the ECS/ECI instance. On **that instance itself**, run:

~~~bash
aliyun configure --mode EcsRamRole --profile ecs-ops-readonly
aliyun sts get-caller-identity --profile ecs-ops-readonly
~~~

Non-interactive setup can be used during provisioning:

~~~bash
aliyun configure set \
  --profile ecs-ops-readonly \
  --mode EcsRamRole \
  --ram-role-name ECSOpsReadOnly \
  --region cn-hangzhou
~~~

EcsRamRole automatically retrieves and refreshes STS credentials from IMDS according to current behavior, eliminating the need to enter long-lived AccessKeys. **Do not use this mode on a laptop**, because laptops lack ECS metadata service/roles. Ensure untrusted workloads cannot access overly broad instance role permissions.

### 4.3. Assume-Role Tasks and OIDC Workloads

~~~bash
# Interactive configuration when a source identity and authorized target role exist.
aliyun configure --mode RamRoleArn --profile staging-deploy
~~~

**RamRoleArn** relies on a source identity permitted to call STS AssumeRole and on the target role's trust policy. If this mode uses a source AccessKey, that AccessKey remains a long-lived secret that must be protected; do not assume that role assumption eliminates the source credential. **ChainableRamRoleArn** allows using a source profile in a role chain when appropriate.

In ACK with **RRSA**, Pods can receive the environment variables `ALIBABA_CLOUD_OIDC_PROVIDER_ARN`, `ALIBABA_CLOUD_OIDC_TOKEN_FILE`, and `ALIBABA_CLOUD_ROLE_ARN`. Select **OIDC** mode once the provider, service account, webhook, and trust policy are configured; never copy tokens or AccessKeys into container images.

## 5. Creating, Viewing, Editing, Switching, and Deleting Profiles

### 5.1. The `aliyun configure` Command Suite

| Command | Effect | Changes active profile? |
| --- | --- | --- |
| `aliyun configure --mode OAuth --profile dev` | Create a profile via wizard | Yes, after configuration |
| `aliyun configure list` | View profiles, modes, and `*` marking active | No |
| `aliyun configure get --profile dev profile mode region` | View non-sensitive fields | No |
| `aliyun configure switch --profile dev` | Switch the default profile for subsequent commands | **Yes** |
| `aliyun configure set --profile dev --region cn-shanghai` | Modify default region | **Yes**: the modified profile becomes active |
| `aliyun configure delete --profile dev` | Delete local profile | May change active if deleting the active profile |

Example on a machine with three configured profiles:

~~~bash
aliyun configure list
aliyun configure get --profile dev-readonly profile mode region
aliyun configure get --profile staging-deploy profile mode region
aliyun configure get --profile prod-readonly profile mode region

# Switch active profile during interactive operations.
aliyun configure switch --profile dev-readonly
aliyun configure list

# Update region; this command also switches active back to dev-readonly.
aliyun configure set --profile dev-readonly --region cn-hangzhou
~~~

**Caution:** do not run `aliyun configure get --profile <name>` without a field list and share the output. That command can print credentials/tokens. Retrieve only `profile mode region` when diagnosing issues, and handle sensitive data according to internal policy.

### 5.2. Where Is Configuration Stored?

| Operating System | Common Path |
| --- | --- |
| Linux/macOS | `~/.aliyun/config.json` |
| Windows | `C:\Users\<USER_NAME>\.aliyun\config.json` |

The configuration file may contain AccessKeys, STS tokens, or refresh tokens depending on the mode. Enforce strict filesystem permissions, never commit this file to Git, never send it as documentation, and do not share it across users. `configure delete` only removes the local profile; it **does not revoke** credentials/roles in the cloud. If key exposure is suspected, revoke or rotate credentials in RAM/the issuing source.

### 5.3. What Does the `*` Marker Indicate?

~~~text
Profile          | Credential          | Valid | Region       | Language
---------------- | ------------------- | ----- | ------------ | --------
dev-readonly *   | OAuth:...           | Valid | cn-hangzhou  | en
staging-deploy   | RamRoleArn:...      | Valid | cn-shanghai  | en
prod-readonly    | CloudSSO:...       | Valid | ap-southeast-1 | en
~~~

The table above is **illustrative only**. The `*` indicates the **active profile**. Commands with `--profile` or `ALIBABA_CLOUD_PROFILE` set can use a profile other than the starred one; production scripts should not rely on the `*` marker.

## 6. Execution Profile Selection Precedence

Official documentation defines profile selection precedence from highest to lowest:

1. **`--profile <name>`** on the CLI command itself: highest priority, scoped to that invocation only.
2. **`ALIBABA_CLOUD_PROFILE`** in the process environment: used when `--profile` is absent.
3. **Active profile**, marked with `*` in `aliyun configure list`: used when neither override above is present.

~~~mermaid
flowchart TD
  S["Run aliyun command"] --> A{"--profile provided?"}
  A -->|"Yes"| P["Use profile from command flag"]
  A -->|"No"| B{"ALIBABA_CLOUD_PROFILE set?"}
  B -->|"Yes"| E["Use profile from environment"]
  B -->|"No"| C["Use active profile (*)"]
  P --> X["Fetch credential, resolve identity/region"]
  E --> X
  C --> X
  X --> V["Verify AccountId, ARN, and permissions"]
~~~

### 6.1. Precedence Test in Bash

Assuming `dev-readonly`, `staging-deploy`, and `prod-readonly` exist:

~~~bash
# Set active = dev.
aliyun configure switch --profile dev-readonly

# Uses active dev when no override is set.
aliyun sts get-caller-identity

# Set override for this Bash terminal session.
export ALIBABA_CLOUD_PROFILE=staging-deploy

# Uses staging (environment overrides active).
aliyun sts get-caller-identity

# Uses prod (--profile overrides environment).
aliyun sts get-caller-identity --profile prod-readonly

# Clear override: falls back to active dev.
unset ALIBABA_CLOUD_PROFILE
aliyun sts get-caller-identity
~~~

**PowerShell on Windows** uses different environment variable syntax:

~~~powershell
$env:ALIBABA_CLOUD_PROFILE = "staging-deploy"
aliyun sts get-caller-identity
aliyun sts get-caller-identity --profile prod-readonly

# Clear the variable in the current PowerShell session.
Remove-Item Env:ALIBABA_CLOUD_PROFILE
~~~

Do not overwrite `HOME` or global system variables as examples. If a job should rely solely on CI-provided environment credentials and **ignore** the configuration file, `ALIBABA_CLOUD_IGNORE_PROFILE=TRUE` (exact uppercase as documented) can be used, but you must verify how the job loads credentials; this mode prevents file-based profiles from being used.

### 6.2. Profile Decision Table

Assuming active is `dev-readonly` and `ALIBABA_CLOUD_PROFILE=staging-deploy`:

| Command / situation | Effective profile | Reason |
| --- | --- | --- |
| `aliyun sts get-caller-identity` | `staging-deploy` | Environment variable overrides active |
| `aliyun sts get-caller-identity --profile dev-readonly` | `dev-readonly` | Command flag overrides environment variable |
| `aliyun ecs DescribeInstances --RegionId cn-hangzhou --profile prod-readonly` | `prod-readonly` | Explicit `--profile` |
| Unset environment variable and call without `--profile` | `dev-readonly` | Falls back to active |
| `aliyun configure set --profile prod-readonly --region ap-southeast-1` | Active becomes `prod-readonly` | `configure set` has a side effect |

### 6.3. Regions and Endpoints Separate from Profile

`--profile` determines credentials/profile; **`--region`** can override the profile's default region. Operations also have business parameters such as `--RegionId` in traditional OpenAPI or `--biz-region-id` in plugins. Check help to pass the right region for the request:

~~~bash
aliyun ecs DescribeInstances \
  --RegionId cn-hangzhou \
  --profile dev-readonly

aliyun ecs describe-instances \
  --biz-region-id cn-hangzhou \
  --profile dev-readonly
~~~

**`--endpoint`** lets you pick a specific endpoint; **`--endpoint-type vpc`** is only suitable when the network has routing to the supported VPC endpoint. Wrong endpoints/regions can cause requests to fail or hide resources. Do not assume all multi-region APIs behave identically.

## 7. Verifying Real Identity Before Operating

A profile name does not prove the account or permissions. Use STS to verify the **actual principal**:

~~~bash
aliyun sts get-caller-identity --profile prod-readonly
~~~

Conceptual output:

~~~json
{
  "AccountId": "1234567890123456",
  "Arn": "acs:ram::1234567890123456:assumed-role/ProdReadOnly/example-session",
  "IdentityType": "AssumedRoleUser"
}
~~~

Compare **AccountId + ARN/role** against the administrator-provided allowlist. A successful STS call **only proves authentication works**, not that the principal is authorized to query ECS or delete OSS objects.

Only after confirming the identity is correct should you run a read query:

~~~bash
aliyun ecs DescribeInstances \
  --RegionId ap-southeast-1 \
  --profile prod-readonly
~~~

If you receive `AccessDenied`, inspect action/resource permissions, trust policies, and relevant conditions. Do not switch to an admin profile just to make the command succeed.

### 7.1. Multi-Environment Profile Conventions

| Illustrative profile | Intended permissions | Example region | Purpose |
| --- | --- | --- | --- |
| `dev-readonly` | Read-only, dev account | `cn-hangzhou` | Inventory and learning CLI |
| `dev-deploy` | Deployment role, dev account | `cn-hangzhou` | Test deployments |
| `staging-deploy` | Deployment role, staging | `cn-shanghai` | Pre-production testing |
| `prod-readonly` | Read-only, prod account | `ap-southeast-1` | Auditing and monitoring |
| `prod-deploy` | Approved prod deployment role | `ap-southeast-1` | Controlled releases |

Account names/regions in this table are **hypothetical examples**, not real accounts. A profile named `readonly` can still carry broad permissions if a RAM policy is misconfigured; always verify on the cloud side.

### 7.2. Account-Based Fail-Closed Bash Script

This example performs only a **read-only** query, uses `jq` to parse JSON, and requires variables to be pre-configured. Never print tokens/secrets to logs:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Example: pass variables from a controlled environment.
# PROFILE_NAME=dev-readonly
# REGION_ID=cn-hangzhou
# EXPECTED_ACCOUNT_ID=1234567890123456

if [[ -z "${PROFILE_NAME:-}" || -z "${REGION_ID:-}" || -z "${EXPECTED_ACCOUNT_ID:-}" ]]; then
  echo "Missing profile, region, or expected account parameter" >&2
  exit 1
fi

identity_json="$(aliyun sts get-caller-identity --profile "$PROFILE_NAME")"
actual_account_id="$(printf '%s' "$identity_json" | jq -r '.AccountId // empty')"
actual_arn="$(printf '%s' "$identity_json" | jq -r '.Arn // empty')"

if [[ "$actual_account_id" != "$EXPECTED_ACCOUNT_ID" ]]; then
  echo "Account mismatch: query denied" >&2
  exit 1
fi

# Sample role constraint; replace with the actual approved ARN list.
case "$actual_arn" in
  *":assumed-role/DevReadOnly/"*|*":assumed-role/ProdReadOnly/"*)
    ;;
  *)
    echo "Role mismatch: query denied" >&2
    exit 1
    ;;
esac

echo "Identity and account validated; starting ECS query" >&2
aliyun ecs DescribeInstances \
  --RegionId "$REGION_ID" \
  --profile "$PROFILE_NAME"
~~~

In production, match against a **full ARN allowlist** rather than a `case` pattern and validate trusted inputs. This script demonstrates failing closed when verification fails; it is not a complete authorization system. If a principal has multiple role sessions or an API changes ARN formatting, update the check according to the authorized identities.

## 8. Profiles in CI/CD and Connection to Infrastructure as Code

### 8.1. Choosing Credentials for Pipelines

CI runners should use **short-lived roles or tokens** and avoid copying `~/.aliyun/config.json` containing AccessKeys into container images. Depending on where they run:

- **Runner on ECS:** prefer `EcsRamRole` with a properly scoped RAM role.
- **Runner in ACK with RRSA:** use OIDC/STS bound to the workload's dedicated service account and role.
- **Runner outside Alibaba Cloud:** consider OIDC federation or a credential broker to obtain temporary credentials.
- **Pipelines in organizations using CloudSSO:** verify non-interactive support for your product/runner; browser-based CloudSSO login is unsuitable for indefinite headless jobs.

Pipelines must verify `AccountId`, role, and region immediately before acting, ensuring dev/staging/prod use the **right permissions**. If dynamic credentials are injected via environment variables, understand `ALIBABA_CLOUD_IGNORE_PROFILE` and precedence rules so conflicting secret sources are never combined.

### 8.2. How Do CLI and IaC Differ?

| Need | Alibaba Cloud CLI | ROS / Terraform |
| --- | --- | --- |
| Quick resource queries | Ideal; returns API output | Possible via data sources/templates, but more steps |
| Calling a specific operation | Imperative commands | Depends on resource/provider support |
| Declaring desired infrastructure state | Requires manual checks and script maintenance | Has templates/state, plans/change sets per tool |
| Multiple accounts/regions | Explicit `--profile` and region per command | Explicit providers, credentials, and regions |
| Pre-deploy controls | STS preflight, policies, and command review | Preflight + plan/change set + approval |

The CLI helps verify prerequisites before running ROS/Terraform or operating provisioned resources. **A CLI profile is not automatically Terraform's or ROS's profile**: other tools have their own credential selection mechanisms and must be configured and tested separately.

### 8.3. Guarding Operations That Modify or Delete Resources

According to modern CLI documentation, **client-side safety policies** can enforce `allow`, `deny`, or `confirm` rules (available in supporting releases, documented as v3.3.14+). This is an additional operational safeguard and **does not replace RAM IAM**. For production, workflows need least privilege, peer review/approval, identity verification, change preview, and a rollback plan. Never pass `--yes` or a global confirmation-bypass variable just to force a pipeline past all warnings.

## 9. Troubleshooting Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `unknown profile dev` | Profile not created, deleted, or misspelled | Run `aliyun configure list`, create/fix the exact name |
| `unknown profile default` | No valid profile configuration remains | Check CLI config and reinitialize per documentation |
| STS returns unexpected account | `--profile`/env var overrides active, or wrong credentials | Check `ALIBABA_CLOUD_PROFILE` and `sts get-caller-identity --profile ...` |
| `Forbidden.NoPermission`, `AccessDenied` | RAM policy/trust policy or resource scope disallows action | Verify actual ARN first, then compare policies and resource conditions |
| StsToken expired | Manual token was not refreshed | Obtain a fresh token or switch to an auto-refresh mode |
| EcsRamRole fails on laptop | Not running on an ECS/ECI instance with IMDS | Use OAuth or CloudSSO on laptops |
| OIDC fails inside Pod | RRSA/token file/role trust not configured | Inspect service account, provider, ARN, and STS |
| Empty ECS query | Wrong account/region, filters, or no instances exist | Verify AccountId, region, and query parameters |
| `unknown flag --RegionId` | Calling a plugin command with a legacy parameter | Run `--help` for that operation; use `--biz-region-id` where applicable |
| Cannot connect to endpoint | Wrong host/region or using a VPC endpoint from the Internet | Remove unnecessary overrides; check routing/endpoint |
| Command works in dev but denied in prod | Different role/policy; not a profile selection bug | Use the right profile and request proper permissions instead of switching to admin |

Diagnostic sequence from lowest risk to more detail:

~~~bash
# 1. CLI and viewable configuration.
aliyun version
aliyun configure list
aliyun configure get --profile dev-readonly profile mode region

# 2. Authentication, role, and actual account.
aliyun sts get-caller-identity --profile dev-readonly

# 3. Help for the corresponding operation.
aliyun ecs DescribeInstances --help
aliyun ecs describe-instances --help

# 4. Read-only query with explicit region and profile.
aliyun ecs DescribeInstances \
  --RegionId cn-hangzhou \
  --profile dev-readonly
~~~

Do not paste full `configure get` output, raw `config.json`, or tokens into tickets, chat, or logs. When debugging environment variables, check `ALIBABA_CLOUD_PROFILE` using `printenv ALIBABA_CLOUD_PROFILE` in Bash or `$env:ALIBABA_CLOUD_PROFILE` in PowerShell.

## 10. Lab: Selecting the Right Profile for Three Environments

**Context:** a Java/Spring Boot application runs on ECS/ACK using OSS and RDS; the team has dev in `cn-hangzhou`, staging in `cn-shanghai`, and prod in `ap-southeast-1`. You have read-only access to inventory ECS and must prove every query executes under the right principal.

### Step 1 — Prepare Profiles and Baseline Information

Check `aliyun version`. Create or receive from your administrator three profiles—`dev-readonly`, `staging-readonly`, and `prod-readonly`—using appropriate modes. Obtain the **expected account ID/role ARN** through an authorized internal source. Never guess an account from a profile name.

### Step 2 — Verify Profiles and Identities

~~~bash
aliyun configure list
aliyun configure get --profile dev-readonly profile mode region
aliyun configure get --profile staging-readonly profile mode region
aliyun configure get --profile prod-readonly profile mode region

aliyun sts get-caller-identity --profile dev-readonly
aliyun sts get-caller-identity --profile staging-readonly
aliyun sts get-caller-identity --profile prod-readonly
~~~

Record `AccountId`, `Arn`, and region; **do not record secrets**.

### Step 3 — Test Selection Precedence

Switch active to dev using `configure switch`. Call STS without `--profile` and record `AccountId`. Set `ALIBABA_CLOUD_PROFILE=staging-readonly`, call again, and record the result. While the variable still points to staging, pass `--profile prod-readonly` to prove the CLI selects prod. Finally, unset the environment variable and confirm active is still dev.

### Step 4 — Read-Only ECS Queries

~~~bash
aliyun ecs DescribeInstances \
  --RegionId cn-hangzhou \
  --profile dev-readonly

aliyun ecs DescribeInstances \
  --RegionId cn-shanghai \
  --profile staging-readonly

aliyun ecs DescribeInstances \
  --RegionId ap-southeast-1 \
  --profile prod-readonly
~~~

Execute only after verifying principal and region; an empty list is not automatically an error, and `AccessDenied` must be investigated via RAM policies rather than switching to an admin role.

### Step 5 — Safe Error Testing and Reporting

Pass `--profile unknown-lab` to a **read-only STS** command to observe how the CLI rejects invalid names. Test overriding the environment variable with `--profile`. Fill out a summary table:

| Item | Dev | Staging | Prod |
| --- | --- | --- | --- |
| Profile | `dev-readonly` | `staging-readonly` | `prod-readonly` |
| Credential mode | Actual value | Actual value | Actual value |
| Expected region | `cn-hangzhou` | `cn-shanghai` | `ap-southeast-1` |
| Expected/actual Account ID | Match check | Match check | Match check |
| Actual ARN/role | Verified | Verified | Verified |
| ECS query | Result or analyzed error | Same | Same |
| Conclusion | Correct/wrong environment and reason | Correct/wrong and reason | Correct/wrong and reason |

**Pass criteria:** accurately explain profile selection precedence; prove identity and region before querying; distinguish credential, permission, and parameter errors; expose no AccessKeys/tokens.

## 11. Self-Check Questions and Common Pitfalls

1. Active is `dev`, the environment variable is `staging`, and the command passes `--profile prod`. Which profile is used? Which profile will the next command without `--profile` choose?
2. Why can `aliyun configure set --profile prod --region cn-shanghai` affect subsequent commands in the terminal?
3. If STS succeeds but ECS returns `AccessDenied`, which layers should you inspect?
4. Does a profile named `prod-readonly` guarantee read-only permissions? Distinguish **profile name** from **actual RAM policy**.
5. Why does `EcsRamRole` not work on a laptop? Which mode should ACK with RRSA use?
6. Between traditional OpenAPI commands and plugin commands, how can region parameters differ?
7. Why cannot `~/.aliyun/config.json` be treated as an ordinary config file to commit to Git?
8. What verification step does running the CLI before Terraform/ROS provide, and why do IaC providers still need separate credential configuration?

A mindset trap to avoid is **“I switched to dev, so every command will always run in dev”**; an environment variable or `--profile` can alter execution selection. Likewise, changing region does not change account, and STS success does not imply permission to operate on resources.

## 12. Official References

Use the Alibaba Cloud documentation below to cross-check actual CLI behavior at deployment time:

1. [Alibaba Cloud CLI — Product Overview](https://www.alibabacloud.com/help/en/cli/what-is-alibaba-cloud-cli).
2. [Install, Update, and Uninstall CLI](https://www.alibabacloud.com/help/en/cli/install-update-alibaba-cloud-cli).
3. [Quickly Start Using Alibaba Cloud CLI](https://www.alibabacloud.com/help/en/cli/quickly-start-using-alibaba-cloud-cli).
4. [Configure and Manage Credentials/Profiles](https://www.alibabacloud.com/help/en/cli/configure-credentials).
5. [Alibaba Cloud CLI Environment Variables](https://www.alibabacloud.com/help/en/cli/environment-variables).
6. [CLI Global Command-Line Options](https://www.alibabacloud.com/help/en/cli/command-line-options).
7. [Operation Parameters and `--help` Usage](https://www.alibabacloud.com/help/en/cli/understanding-command-line-parameters).
8. [EcsRamRole Mode for ECS/ECI](https://www.alibabacloud.com/help/en/cli/ecs-ram-role).
9. [RamRoleArn and ChainableRamRoleArn](https://www.alibabacloud.com/help/en/cli/ram-role-credentials).
10. [OIDC, CloudSSO, and Advanced Credentials](https://www.alibabacloud.com/help/en/cli/other-credentials-oidc-cloudsso-external-credentialsuri-bearertoken).
11. [Safety Policy for Alibaba Cloud CLI](https://www.alibabacloud.com/help/en/cli/safety-policy).

In reliable automation workflows, every command needs a verified **profile, real identity, account ID, region, and permissions**. Explicit profile selection makes scripts repeatable; server-side controls and preflight checks reduce the risk of operating on the wrong environment across dev, staging, and production.
