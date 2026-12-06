# Provisioning Short-Lived or Scoped Credentials for CI

## 1. Problem: Pipelines Need Permissions, Not Indefinite Access

When integrating Ansible into CI/CD, the pipeline needs authentication to read inventories, access managed machines, call cloud APIs, retrieve secrets, and sometimes modify production configuration. A naive approach creates an administrative account and stores its password or SSH private key as a CI secret. However, if a runner, workflow, or dependency is compromised, an attacker can exploit those stolen credentials **even after the job ends**—especially if the credentials have broad privileges and no expiration.

**Short-lived credentials** expire automatically after a brief interval, such as a 15-minute session token or an SSH certificate valid for a few minutes. **Scoped credentials** permit only the exact actions needed—such as listing staging machines or configuring a specific host group—rather than granting access to the entire cloud account or cluster.

These two properties complement each other: a fast-expiring token is still dangerous if it holds `Administrator` privileges for 15 minutes; conversely, a read-only token can still be abused long-term if it never expires. Well-designed CI uses **verifiable workload identities, least privilege, short lifetimes, and environment controls**.

Within the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module, this lesson applies inventories, playbooks, modules, roles, collections, Jinja2, Ansible Vault, and pre-run checks to provision CI access cleanly and operate multiple hosts consistently.

After this lesson, you will be able to:

1. Distinguish **CI identity**, **authentication tokens**, **session credentials**, and **execution permissions**.
2. Explain OIDC federation so CI obtains short-lived credentials without storing long-lived cloud access keys.
3. Design least-privilege permissions for cloud APIs, SSH to managed nodes, `become`, and secret managers per job.
4. Write a sample CI workflow and Ansible playbook using temporary AWS STS credentials for read-only tasks.
5. Understand how SSH certificates and dynamic secrets reduce risk when configuring servers via Ansible.
6. Verify claims, expiration, logs, host scope, and incident response when credentials leak or expire mid-job.

> **Important distinction:** Ansible Vault encrypts values **at rest**; it does not turn SSH passwords or API keys into short-lived credentials. Reducing credential lifetime requires using the issuance, expiration, and revocation mechanisms of the corresponding authentication system.

## 2. Who Authenticates to Whom?

In a pipeline, at least four distinct actors must be separated:

| Actor | Examples | Role |
| --- | --- | --- |
| **CI system / runner** | GitHub Actions, GitLab CI, Jenkins agent | Executes workflows, builds artifacts, and invokes Ansible |
| **Identity provider (IdP)** | CI's OIDC issuer | Attests that the job comes from a specific repo, ref/branch, environment, or workflow |
| **Credential issuer / broker** | AWS STS, cloud workload identity federation, secret manager, SSH certificate authority | Verifies CI identity and issues scoped, time-bounded credentials |
| **Target system** | Cloud API, Linux SSH, Kubernetes API, network devices | Decides whether to accept credentials and allow actions |

Typical OIDC federation flow:

```mermaid
flowchart TD
    A["CI job on runner"] --> B["Request OIDC token from CI issuer"]
    B --> C["JWT containing iss, aud, sub, exp, and claims"]
    C --> D["Credential broker / STS verifies token and trust policy"]
    D --> E{"Identity and claims valid?"}
    E -- No --> X["Deny permission issuance"]
    E -- Yes --> F["Issue short-lived + scoped credentials"]
    F --> G["Ansible inside the authorized job"]
    G --> H["Cloud API / SSH / Kubernetes per granted permissions"]
    H --> I["Audit logs and result verification"]
```

CI typically receives a signed **OIDC ID token** and exchanges it for target-system credentials. An OIDC token proves the job's identity once fully verified by the recipient; it **does not automatically become** an SSH private key or AWS access key. AWS STS exchanges the token for AWS session credentials; an SSH CA/broker verifies the token and signs a public key used to log into hosts.

### Claims to Verify on an OIDC Token

| Claim | Meaning | Required Control |
| --- | --- | --- |
| `iss` (issuer) | Who issued the token | Accept only trusted, registered CI issuers |
| `aud` (audience) | Which service/broker the token is intended for | Must match broker's expected audience to prevent token misuse |
| `sub` (subject) | Job/repo/branch/environment identity per IdP format | Restrict to exact repo and protected ref/environment; avoid broad wildcards |
| `exp`, `nbf`, `iat` | Expiration, not-before, and issued-at timestamps | Enforce token validity windows, clock skew, and TTL |
| Additional claims | Repository, workflow, run, environment, actor (if provided by IdP) | Trust claims only after signature verification and per broker policy |

A JWT that looks like valid JSON is not automatically trustworthy: the broker must verify the signature using the trusted issuer's keys and check `iss`, `aud`, expiration, and identity conditions. **Never parse a JWT payload and blindly trust its fields.** The recipient must also enforce the expected token type for that authentication purpose.

## 3. Comparing CI Credential Provisioning Approaches

| Approach | Lifetime | Typical Scope | Advantages | Limitations |
| --- | --- | --- | --- | --- |
| **OIDC federation → cloud STS** | Per session, typically minutes/hours | Job's IAM role and policy | No long-lived cloud access keys stored in CI | Trust policy must be precise; avoid overly broad roles |
| **OIDC federation → secret broker** | Token/lease with TTL | Policy by path, role, namespace | Dynamic credentials issued/revoked individually | Requires operating broker and lease lifecycles |
| **Short-lived SSH user certificates** | Validity window on certificate | Principal, username, host/domain per SSH CA policy | Eliminates storing one long-lived SSH private key across jobs | Requires SSH CA, host trust setup, and secure signer |
| **Kubernetes ServiceAccount token via TokenRequest** | Bounded by API server | RBAC by namespace/resources/verbs | Enables jobs interacting with Kubernetes API | Token remains a bearer credential; requires protection and rotation handling |
| **Static API token with narrow scope** | Until revoked/expired by provider | Specific resources/actions | Usable when services lack federation support | Longer persistence risk; needs rotation, auditing, and restricted use |
| **Shared high-privilege SSH key/password** | Usually long-lived | Many hosts or admin privileges | Easy to set up initially | High risk, hard to trace, hard to revoke selectively |

Not every system supports dynamic credentials. When forced to use static secrets, enforce **minimal scope, one credential per environment and purpose, appropriate expiration/rotation, controlled secret-store storage, and a clear revocation procedure**.

## 4. Designing Least Privilege Around Job Responsibilities

Before issuing credentials, define precisely **what the job will do**. For example:

| Job Type | Necessary Actions | Permissions to Grant | Permissions to Withhold |
| --- | --- | --- | --- |
| Lint/syntax test | `ansible-lint`, `--syntax-check` on files | Read repository and approved dependencies | Production cloud/SSH credentials |
| Staging cloud inventory check | List instances tagged for staging | Read-only API access in staging account/region | Creating/deleting instances or accessing production |
| Server state check | SSH into staging hosts, run read-only tasks | Read-only SSH job principal; no `become` if unnecessary | SSH to all hosts as root |
| Staging deployment | Manage specific staging app/service | Scoped write permissions for target resource group | Modifying IAM, networking, all accounts/clusters |
| Production deployment | Target approved hosts/namespace only | Dedicated protected-environment permissions with suitable TTL | Reusing staging credentials or shared admin credentials |

**Two independent control layers** must work together:

- **Issuer side:** trust policy decides which job *can receive credentials*. For example, only workflows from a protected branch of the repository can assume the staging role.
- **Consumer side:** IAM/RBAC/sudoers/SSH principals decide what those credentials *are allowed to do*. A tight trust policy paired with an overly broad admin role is still a weak design.

Ansible also has **inventory scoping**. `--limit web_staging` reduces operational blast radius, yet **does not replace** IAM/RBAC/SSH policies; anyone obtaining broad credentials can still target hosts outside the reviewed playbook.

## 5. Complete Example: GitHub Actions OIDC → AWS STS → Read-Only Ansible

This section illustrates a CI job **reading staging EC2 instances** via the `amazon.aws` collection. The job obtains temporary credentials via OIDC without storing long-lived `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY` values in GitHub repository secrets.

> Account IDs, repository names, roles, regions, and resources in this example are **fictitious**. Running it requires an administrator to configure the cloud account, OIDC provider, and IAM role; it will not work as-is against an unconfigured account.

### 5.1. Creating the Role Trust Policy in AWS

Assume the GitHub repo is `example-org/infra-ansible`, and the workflow may assume the role only when running from the `main` branch. The role in example AWS account `111122223333` has this trust policy:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowOnlyApprovedRepositoryMain",
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::111122223333:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:example-org/infra-ansible:ref:refs/heads/main"
        }
      }
    }
  ]
}
```

Key details to understand:

1. `Principal.Federated` requires the `token.actions.githubusercontent.com` OIDC provider to already exist and be trusted in the target AWS account.
2. `aud: sts.amazonaws.com` binds the token for AWS STS exchange.
3. `sub` in the example restricts access to the **exact repository and `main` branch**. Without this constraint, workflows from untrusted repos or branches could obtain permissions.
4. If the workflow uses a **GitHub Environment** (such as `environment: production`), the default `sub` format changes to `repo:example-org/infra-ansible:environment:production`. Update the trust policy accordingly and configure **environment protection rules**; do not assume the branch-based trust policy above still matches.

Avoid using `StringLike` with wildcards like `repo:example-org/*` or `repo:*` “for convenience,” as it widens who can obtain credentials. Separate roles for staging and production, require approvals for production access, and restrict to trusted workflows.

### 5.2. Actual Read-Permission Policy on the Role

The trust policy governs only **who can assume the role**. Permissions once assumed are controlled by the identity policy attached to the role. For listing EC2 instances in `ap-southeast-1`:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DescribeStagingInventoryRegion",
      "Effect": "Allow",
      "Action": "ec2:DescribeInstances",
      "Resource": "*",
      "Condition": {
        "StringEquals": {
          "aws:RequestedRegion": "ap-southeast-1"
        }
      }
    }
  ]
}
```

Certain `Describe` actions, including `ec2:DescribeInstances`, **do not support resource-level ARN restrictions**, so `Resource: "*"` is used for that action. The region condition limits where API calls apply; playbook tag filters **only filter query results** and do not establish an authorization boundary. If strict separation between staging and production data is mandatory, use separate accounts or proper IAM boundaries rather than relying on playbook tag filters.

This role has read-only access and lacks `ec2:TerminateInstances`, `iam:PassRole`, or `iam:*`. Check other attached policies, permission boundaries, and SCPs if your organization uses them; never assume one sample policy describes all effective permissions.

### 5.3. Ansible Playbook Reading Cloud State

Sample file `playbooks/verify-staging-ec2.yml`:

```yaml
---
- name: Verify staging EC2 inventory from CI
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    target_region: ap-southeast-1
    target_environment: staging

  tasks:
    - name: Allow only expected staging query parameters
      ansible.builtin.assert:
        that:
          - target_region == 'ap-southeast-1'
          - target_environment == 'staging'

    - name: Read EC2 instances with environment tag
      amazon.aws.ec2_instance_info:
        region: "{{ target_region }}"
        filters:
          "tag:Environment": "{{ target_environment }}"
      register: ec2_inventory
      no_log: true

    - name: Print count only, without exposing sensitive inventory details
      ansible.builtin.debug:
        msg: "Number of EC2 instances returned: {{ ec2_inventory.instances | length }}"
```

`amazon.aws.ec2_instance_info` runs on the controller and picks up AWS credentials via the AWS SDK/Boto3 default chain. Temporary credentials obtained by the job are present in the task environment after the assume-role step. `no_log: true` prevents Ansible from printing the full response to the console, though it does not stop malicious code inside the workflow from reading credentials present on the runner.

### 5.4. Sample GitHub Actions Workflow

File `.github/workflows/verify-staging-ec2.yml`:

```yaml
name: Verify staging EC2 through Ansible

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  verify-staging:
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    timeout-minutes: 15
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install approved Ansible dependencies
        run: |
          python -m pip install -r ci/requirements-python.txt
          ansible-galaxy collection install -r requirements.yml

      - name: Exchange GitHub OIDC token for AWS session
        uses: aws-actions/configure-aws-credentials@v4
        with:
          aws-region: ap-southeast-1
          role-to-assume: arn:aws:iam::111122223333:role/ansible-ci-staging-read
          role-duration-seconds: 900
          role-session-name: ansible-ci-staging-read

      - name: Verify cloud inventory using Ansible
        run: ansible-playbook -i 'localhost,' playbooks/verify-staging-ec2.yml
```

The workflow uses the manual `workflow_dispatch` trigger, checks the `main` branch, and grants `id-token: write` **only to the job requiring federation**. This permission lets the job request a GitHub OIDC token; it **does not** grant write access across repositories or automatically grant the AWS role. The role is issued only if the AWS trust policy matches.

Two dependency files to prepare in a real repository:

```yaml
# requirements.yml — structure sample, replace version with a tested release
---
collections:
  - name: amazon.aws
    version: "<APPROVED_VERSION>"
```

```text
# ci/requirements-python.txt — illustrative, pin versions in real CI
ansible-core
boto3
botocore
```

**Important:** `<APPROVED_VERSION>` is a placeholder and must be replaced with an **actual collection version tested and approved by the team** before running. Similarly, in production, pin Python libraries, collections, and GitHub Actions using trusted **commit SHAs** to prevent dependencies from changing silently. A passing workflow only proves connectivity worked at test time; it does not imply all cloud roles are properly scoped.

### 5.5. Why Are These Short-Lived Credentials?

`aws-actions/configure-aws-credentials` uses OIDC to call AWS STS `AssumeRoleWithWebIdentity` under the configured trust policy. AWS issues a temporary access key, secret key, and session token for the role; `role-duration-seconds: 900` requests roughly a **15-minute** session, subject to policy and service limits. The session expires automatically, eliminating long-lived access keys in GitHub secrets.

Authorization flow:

```text
GitHub job on main
  -> GitHub OIDC token (only job with id-token: write)
  -> AWS STS validates aud, sub, issuer, expiration
  -> IAM role ansible-ci-staging-read
  -> temporary AWS credentials, ~15-minute TTL
  -> amazon.aws.ec2_instance_info
  -> allowed only to call ec2:DescribeInstances in allowed region
```

If the job is hijacked while credentials remain active, an attacker can still call APIs within the role's scope **until the session expires or permissions are revoked**. Temporary credentials shrink the window of exposure rather than eliminating all risk instantly. Therefore, restrict untrusted code, allowed actions, network egress, logs, and monitor CloudTrail.

## 6. For Ansible SSH to Linux: Short-Lived SSH Certificates

Cloud STS credentials issued above **do not automatically grant SSH access** to EC2 or other Linux hosts. If the pipeline must run configuration playbooks over hosts, design a separate SSH authentication channel.

One option is **OpenSSH user certificates** signed by the organization's SSH CA:

1. The runner generates a **fresh private/public keypair per job**. The private key stays only on the isolated runner and is destroyed when the job finishes.
2. The job sends its OIDC token and public key to an **SSH signing service**. The service validates issuer, audience, repository, environment, requested permissions, and lifetime.
3. The service signs the public key into an SSH certificate with a short `valid_before`, specific `principals`, and suitable critical options.
4. Target Linux hosts trust the **SSH CA public key** and accept only principals mapped to target accounts.
5. Ansible uses the per-job private key alongside the matching public certificate to SSH into allowed hosts.

```mermaid
flowchart LR
    A["CI generates ephemeral SSH keypair"] --> B["Broker verifies OIDC"]
    B --> C["SSH CA signs public key: TTL + principal"]
    C --> D["Runner receives cert, keeps private key"]
    D --> E["Ansible SSH"]
    E --> F["sshd validates cert, trusted CA, and principal"]
    F --> G["Restricted deployment account"]
```

### 6.1. Managed Host Configuration

For example, on a Linux host (configured by infrastructure engineers after proper SSH CA setup), `sshd_config` may contain:

```text
TrustedUserCAKeys /etc/ssh/trusted_ci_user_ca.pub
AuthorizedPrincipalsFile /etc/ssh/auth_principals/%u
```

The `ansible-deploy` account is configured to accept only specific principals, such as `ci-staging-config` inside `/etc/ssh/auth_principals/ansible-deploy`. The CA public key must be distributed securely; **the SSH CA private key must never be placed on CI runners**. Principals must align with host groups and environments.

Operations teams then configure account policies, host access, and `sudo/become` privileges as needed. Holding a valid SSH certificate grants **SSH authentication** only; it does not confer root privileges. When using `sudoers`, constrain commands to approved actions and design modules accordingly—never grant `NOPASSWD: ALL` to every job simply because Ansible configures a service.

### 6.2. Runner-Side Steps

Example commands on a Linux runner using CI's `RUNNER_TEMP` variable and an established broker:

```bash
# Generate a fresh private/public keypair strictly for this job.
ssh-keygen -q -t ed25519 -N '' -f "$RUNNER_TEMP/ansible_ci"
chmod 600 "$RUNNER_TEMP/ansible_ci"

# The authorized SSH signing service validates OIDC and returns the certificate.
# Save the certificate returned by the signing service to:
# "$RUNNER_TEMP/ansible_ci-cert.pub"
# Never sign with a CA private key inside the runner.

# Inspect principals and validity of the public certificate, not the private key.
ssh-keygen -L -f "$RUNNER_TEMP/ansible_ci-cert.pub"

# Ansible uses the ephemeral key and matching certificate sharing the basename.
ANSIBLE_PRIVATE_KEY_FILE="$RUNNER_TEMP/ansible_ci" \
  ansible-playbook -i inventories/staging/hosts.yml site.yml \
  --limit web_staging --syntax-check
```

`--syntax-check` in the final command **does not actually SSH** to devices. To verify login, run a **read-only** playbook against the staging inventory before running mutating tasks. The snippet intentionally omits the broker call because certificate-signing APIs vary by organization; a valid certificate retrieval step must precede Ansible execution.

OpenSSH automatically discovers a certificate named `<private-key>-cert.pub` alongside the private key when properly configured, or `CertificateFile` can be explicitly specified in SSH config. Set lifetimes to minutes or tens of minutes depending on deployment needs; avoid overly short certificates that could disrupt an active deployment when **new SSH connections** are opened.

**Key distinction:** SSH certificate expiration is checked at connection establishment. An already open SSH connection can remain active past certificate expiration depending on session handling and configuration. TTL is not an instant kill switch for existing sessions. Emergency response requires isolating runners, terminating sessions, revoking permissions, or using certificate revocation lists/CA rotation as designed.

## 7. Using a Secret Manager or Vault for Dynamic Credentials

Some environments do not use cloud IAM directly and instead require database passwords, device API tokens, service tokens, or SSH certificates. In those cases, the pipeline can authenticate to a **secret manager** via OIDC/JWT or workload identity, then request **dynamic secrets** with a TTL:

```text
CI workload identity (OIDC)
      |
      v
Secret broker validates issuer/audience/subject
      |
      v
Broker token: policy by path/role + TTL
      |
      v
Request dynamic credential: lease + TTL + revocability
      |
      v
Ansible runs strictly permitted tasks
      |
      v
Job ends: revoke if supported + TTL auto-expires
```

For example, a policy might allow a staging job to **read** only one secret path or obtain a scoped credential for staging databases; production jobs must use separate roles and approvals. The broker must verify the job's true identity and enforce policies server-side. Simply setting `ENVIRONMENT=staging` in the pipeline does not prove staging authorization.

In a playbook, if credentials have been securely supplied by the broker into `scoped_api_token`, they can be used as follows:

```yaml
---
- name: Check API using a narrowly scoped token
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Call status check API with temporary token
      ansible.builtin.uri:
        url: "{{ target_health_api_url }}"
        method: GET
        headers:
          Authorization: "Bearer {{ scoped_api_token }}"
        validate_certs: true
        status_code: [200]
        timeout: 10
      no_log: true
```

In this example, `target_health_api_url` and `scoped_api_token` are supplied by a trusted environment, not hardcoded. `no_log: true` prevents Ansible from logging the token or response; it **does not** stop malicious scripts running on the same runner from reading the token from variables, files, or process memory. You must constrain both the execution environment and permissions of workflow steps.

### How Ansible Vault Differs from Dynamic Credentials

| Property | Ansible Vault | Dynamic Credentials from Issuer/Broker |
| --- | --- | --- |
| Purpose | Encrypts data in files/strings at rest | Issues access rights for a bounded period |
| Expiration | Encrypted files do not auto-expire | Has system-issued TTL, session, or lease |
| Revocation | Rotate or disable underlying secrets, change access permissions | Can revoke session/lease/role or wait for TTL expiry depending on system |
| Post-decryption risk | Values can linger in memory/logs if mishandled | Values can also leak in job; TTL limits abuse window |
| Best fit | Protecting sensitive configuration data stored in Git | CI needing temporary access to cloud/API/SSH |

**Both** can be used together: Vault protects static configuration secrets in storage, while runtime tokens or SSH certificates are issued short-lived for pipeline execution. Never give every PR pipeline the same access scope to Vault decryption keys and production secrets.

## 8. Multi-Stage CI/CD Workflows and Credential Issuance Points

An Ansible pipeline should follow the principle of **issuing credentials only when truly needed**:

```mermaid
flowchart TD
    A["PR or commit"] --> B["Lint + syntax check, no production secrets"]
    B --> C{"Review and policy checks passed?"}
    C -- No --> X["Stop"]
    C -- Yes --> D["Build Ansible environment with pinned dependencies"]
    D --> E["Trusted staging job"]
    E --> F["Obtain short-lived staging credentials"]
    F --> G["--list-hosts, --check, real staging checks"]
    G --> H{"Acceptance tests passed?"}
    H -- No --> Y["Rollback staging / investigate"]
    H -- Yes --> I["Production approval per policy"]
    I --> J["Obtain separate production credentials, suitable TTL"]
    J --> K["Batched rollout + post-change verification"]
    K --> L["Audit, revoke if supported, close session"]
```

### Stage 1 — PRs Without Production Privileges

Run lint, syntax checks, YAML/role/collection validation, and unit tests. For checks that do not require target systems, avoid creating cloud STS sessions or loading SSH credentials. In particular, never run workflows with production write access on untrusted code from fork pull requests.

### Stage 2 — Staging with Dedicated Permissions

Only after code review does the staging job request credentials. Verify inventory and limits:

```bash
ansible-playbook -i inventories/staging/hosts.yml site.yml --list-hosts
ansible-playbook -i inventories/staging/hosts.yml site.yml --syntax-check
ansible-playbook -i inventories/staging/hosts.yml site.yml \
  --check --diff --limit web_staging
```

`--check` and `--diff` reflect only what modules support and may still contact real services to read state. Do not treat them as sandboxes or guarantees of zero side effects across **all** plugins and commands. For sensitive systems, review individual modules, use isolated staging, and disallow arbitrary commands from untrusted PRs.

### Stage 3 — Production After Approval

Use separate roles/service accounts for production; enforce protected environments, approvals, artifact verification, and approved commits before issuing credentials. When SSHing to hosts, verify the target host group and `become` privileges. Use `serial`/`--limit` per deployment plan, verify health after each batch, and keep a rollback plan ready.

In GitHub Actions, carefully evaluate risks of `pull_request_target` or checking out and running code from untrusted sources in jobs capable of requesting OIDC tokens. Only jobs running controlled source code that satisfy broker trust conditions should be issued write-capable credentials.

## 9. How Short Should a TTL Be?

There is no single TTL suitable for every job. Balance **risk window** against **valid operation duration**:

| Workload | TTL Approach | Considerations |
| --- | --- | --- |
| Read-only API check lasting a few minutes | Short session, e.g., 10–15 minutes if issuer allows | Mint right before use; early expiration is easy to re-run |
| Small host group deployment | TTL covering reasonable max batch duration | Account for connects/retries; mid-batch expiry increases incident risk |
| Long rolling deployment | Split into phases/batches or support safe token refresh | Do not use one nearly expired session for an entire campaign |
| SSH certificate | TTL matching window needed to open **new connections**, e.g., ~10–30 minutes in labs | Open connections are not necessarily closed when the cert expires |
| Dynamic database/API credentials | TTL matching broker lease and task | If renewal is needed, handle renew/revoke and connection drops |

**Do not assume** “a 15-minute token means only 15 minutes of impact.” If commands already modified infrastructure before expiration, those changes persist afterward. In systems permitting sessions to persist or renew, enforce session controls, auditing, and the ability to halt rollouts or revoke access.

Measure actual job durations and choose TTLs with reasonable margins per policy. Issue credentials **after** lengthy build/lint steps, as close to actual use as possible. Avoid endless renewals just to mask abnormally slow workflow designs.

## 10. Preventing Credential Leaks in Ansible and Runners

### Common Leak Channels

| Channel | Bad Example | Mitigation |
| --- | --- | --- |
| Task logs | `debug: var=ansible_password`, printing module output with tokens | Set `no_log: true` on sensitive tasks; print only sanitized info |
| Command-line arguments | Passing `-e "api_token=..."` in shell | Never put tokens directly on CLI; use integrations/lookups/secure secret files |
| Environment variables | Running `env` or `printenv` in workflow | Scope env vars to exact steps needing them, avoid logging, isolate jobs |
| Artifacts and caches | Saving kubeconfigs, SSH keys, dynamic secrets in build caches | Never cache credentials; audit artifact uploads and access rights |
| Verbose network logs | Enabling `-vvvv` or persistent connection logging | Limit log verbosity, disable credential logging, restrict debug logs |
| Unisolated runners | Sharing workspaces holding private keys from prior jobs | Use ephemeral/isolated runners, properly purge workspaces and secret files |
| Supply chain | Running unvetted actions or scripts | Pin dependencies/actions by approved version/SHA, review scripts |

Do not rely solely on CI masking: if a secret is transformed (Base64, split strings, encoded, substringed), log redaction may miss it. Seeing a masked value in logs **does not prove** the secret never left the runner.

### Example Handling Secret Parameters in Ansible

```yaml
- name: Query an API using a job-scoped token
  ansible.builtin.uri:
    url: "{{ api_base_url }}/status"
    method: GET
    headers:
      Authorization: "Bearer {{ job_api_token }}"
    validate_certs: true
  register: private_api_response
  no_log: true

- name: Expose only checked status
  ansible.builtin.assert:
    that:
      - private_api_response.status == 200
    fail_msg: "API is not ready"
```

If the response contains sensitive data, do not pass `private_api_response` to `debug` or write it to artifacts. While `no_log` suppresses task output, if a workflow allows untrusted scripts on the same runner, those scripts can still read tokens from the environment. Therefore, **protecting when credentials are issued and isolating jobs** is just as important as Ansible variable hygiene.

### Additional Privileges to Constrain

- **SSH hosts:** dedicated deployment accounts, per-environment principals, login restricted to needed host groups. Grant `become` only to tasks genuinely requiring elevation.
- **Cloud IAM:** separate roles per stage and purpose, minimal actions, constrained by account/region/resource where APIs support it.
- **Kubernetes:** dedicated ServiceAccounts with namespace-scoped `Role/RoleBinding`, constrained resources/verbs; avoid `cluster-admin`.
- **Secret managers:** policies by path and TTL; prevent staging jobs from reading production secrets.
- **CI platforms:** read-only repository permissions by default; OIDC tokens only on jobs requiring them; protected refs, approvals, and audit logs.

## 11. Handling Errors, Expired Credentials, and Security Incidents

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| AWS STS `AccessDenied` on assume role | Trust policy mismatches `aud`/`sub`/issuer, or wrong role ARN | Cross-check repo, ref, environment, audience, and AWS provider config |
| OIDC works on main but fails in environment job | Subject claim changes when a job uses `environment` | Update trust policy for actual claim and configure environment protection rules |
| AWS API returns `AccessDenied` after successful assume | Role assumed, but missing action or blocked by permission boundary/SCP | Separate trust errors from permission errors; grant minimal required actions |
| `ExpiredToken` mid-job | Session TTL too short for job or token minted too early | Reorder steps, mint valid sessions closer to use, consider batching; avoid infinite renewal |
| SSH reports `Permission denied (publickey)` | Expired certificate, untrusted CA, wrong principal, or wrong username | Inspect `ssh-keygen -L`, trusted CA, principals, and sshd logs |
| SSH connects but Ansible `become` fails | SSH auth and sudo policy are separate layers | Grant strictly required sudo rights or adjust task; do not open blanket privileges |
| Secret broker returns 403 | Invalid JWT role, path policy, or audience | Check token trust, claim bindings, and policy paths without logging tokens |
| Syntax check passes but host unreachable | `--syntax-check` does not prove SSH/cloud permissions | Run read-only playbooks scoped to lab/staging |
| Token appears in CI logs | Task/debug/verbose/shell printed secret; masking failed | Halt job, revoke credentials or block permissions, purge logs per policy, investigate impact |
| Pipeline uses wrong production role | Wrong ARN/namespace, overly broad workflow permissions | Separate roles, accounts, protected environments, and validate before issuing permissions |

### When Credential Compromise Is Suspected

1. **Halt the job** and isolate involved runners/workflows while preserving evidence per incident response procedures.
2. **Disable new issuance** by blocking the trust policy, secret broker role, or CI permissions as needed.
3. **Revoke or restrict active sessions** using provider mechanisms. Do not assume updating a trust policy immediately invalidates previously issued sessions.
4. Inspect audit logs across cloud, SSH CA, API gateway, Kubernetes, or secret manager: identities, timestamps, actions, and affected resources.
5. **Rotate long-lived secrets** that may have been exposed, revoke SSH certificates/keys or terminate sessions where supported, and fix permissions/issuance conditions.
6. Restore configurations/resources if unauthorized changes occurred, then fix the pipeline before re-enabling it.

If a job already applied an unintended change, credential expiration **does not automatically roll back** the system. Maintain a recovery plan and verify actual system state.

## 12. Reviewing a CI Credential Design Before Approval

A concise checklist helps reviewers spot overly broad scopes or excessive lifetimes:

| Review Question | Expected Evidence |
| --- | --- |
| **Which job** receives the credential? | Repo/workflow/ref/environment and claims explicitly constrained in trust policy |
| Who verifies the token? | OIDC provider with verified signature, issuer, audience, and subject |
| How long does the credential live? | TTL/session duration aligned with task duration and policy |
| What can the credential do? | IAM/RBAC/sudo/SSH principals scoped to exact hosts/accounts/namespaces/actions |
| Are staging and production separated? | Separate roles, trusts, identities, environments, and approvals |
| Is it traceable? | Token issuance, assume-role, SSH CA issuance, CI run ID, and cloud audit logs |
| Where does it live and can it leak? | Isolated runners, secret stores, `no_log`, and log reviews |
| What if it expires mid-deployment? | Controlled retry/refresh runbook, partial-deploy handling, and rollback |
| How is it revoked? | Lease/session revocation where supported, blocking new issuance, isolating runners |
| Does the task need credentials up front? | Issued only after lint/build/review, right before access is needed |

**Comparison example:** The `verify-staging` workflow runs `--syntax-check` on PRs without obtaining credentials. Only after a commit reaches an approved branch does the cloud-read job request an OIDC token to assume `ansible-ci-staging-read` for 15 minutes. This design reduces both **permission lifetime** and **action breadth**.

## 13. Practice Exercises

### Exercise 1 — Credential Classification

A pipeline uses: a GitHub OIDC ID token, an AWS STS session token, a CA-signed SSH certificate, a per-job SSH private key, and an Ansible Vault-encrypted password. Distinguish which item proves initial identity, which grants target-system access, which has an inherent TTL, and which still requires separate revocation policies.

### Exercise 2 — Reading and Narrowing a Trust Policy

In the AWS example, test changing `sub` to a wildcard covering all repositories and analyze the risk. Restore the condition to `repo:example-org/infra-ansible:ref:refs/heads/main`. Explain why `aud` and `iss` must also be verified and why protected GitHub environments alter the `sub` format.

### Exercise 3 — Running Read-Only CI in a Cloud Sandbox

In an authorized AWS sandbox, create a role with a dedicated trust and read-only policy, and use the illustrative GitHub workflow after replacing placeholders and pinning dependencies. Run the read-only `verify-staging-ec2.yml` playbook, note the session TTL, and inspect the corresponding audit logs. Confirm that intentionally calling `TerminateInstances` is **denied**, without testing against valuable resources.

### Exercise 4 — Designing SSH Certificates for Ansible

Diagram the chain `CI job → OIDC → SSH signing broker → SSH certificate → Linux host`. Specify the staging principal, certificate lifetime, how the CA public key is distributed to targets, and how sudo is constrained. Explain why the CA private key must never reside in GitHub secrets or on runners.

### Exercise 5 — TTL and Long Jobs

A deployment has 8 batches taking up to 6 minutes each, while the STS session lasts only 15 minutes. Propose how to split stages or issue controlled session refreshes between batches. State what must be done if credentials expire after batch 3 has updated part of the fleet.

### Exercise 6 — Auditing Secret Leaks

A workflow runs `set -x`, passes a token via `--extra-vars` on the command line, and uploads the entire workspace as an artifact. Point out every place the secret could leak, propose how to pass credentials via integrations/secret managers, and adjust job permissions.

### Self-Assessment Questions

1. How do an OIDC ID token and AWS STS credentials differ in purpose?
2. Why can an IAM role with a strict trust policy still be dangerous?
3. When using `--limit` in Ansible, does that restrict the credentials themselves to only the `--limit` hosts?
4. Why does `no_log: true` fail to protect a token from a malicious script running in the same job?
5. Does Ansible Vault automatically make an SSH password expire?
6. Why does an expired SSH certificate not guarantee every open connection drops immediately?
7. Why must staging and production credentials remain separate even when both environments share the same playbook?
8. If an AWS session expires mid-rolling deployment, do previously applied changes roll back automatically?

## 14. Operational Takeaways

Provisioning credentials for Ansible CI/CD combines **job identity, lifetime bounds, and privilege limits**. Prefer OIDC federation to exchange for short-lived cloud STS sessions, secret manager leases, or SSH certificates. Separate permissions by environment and purpose; enforce issuer/audience/subject checks alongside IAM/RBAC/sudo/SSH principals. Issue permissions only when the CI step actually requires them, harden runners and logs, verify inventory scope before running, and prepare procedures for expiration, revocation, and rollback. Ansible Vault remains valuable for secrets at rest, but **does not replace** short-lived credential issuance and revocation mechanisms.

### References

- [Ansible: Protecting sensitive data with Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html)
- [Ansible: Logging Ansible output and `no_log`](https://docs.ansible.com/projects/ansible/latest/reference_appendices/logging.html)
- [Ansible: Variables and precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible: `amazon.aws.ec2_instance_info` module](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/ec2_instance_info_module.html)
- [GitHub Docs: Configuring OpenID Connect in Amazon Web Services](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws)
- [GitHub Docs: OpenID Connect reference and subject claims](https://docs.github.com/en/actions/reference/security/oidc)
- [GitHub Docs: Automatic token authentication and `GITHUB_TOKEN` permissions](https://docs.github.com/en/actions/security-for-github-actions/security-guides/automatic-token-authentication)
- [AWS IAM: Creating a role for OpenID Connect federation](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_create_for-idp_oidc.html)
- [AWS STS: AssumeRoleWithWebIdentity](https://docs.aws.amazon.com/STS/latest/APIReference/API_AssumeRoleWithWebIdentity.html)
- [AWS IAM: Session duration and temporary credentials](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_temp.html)
- [OpenSSH: ssh-keygen certificate options](https://man.openbsd.org/ssh-keygen)
- [OpenSSH: sshd_config trusted user certificate authorities](https://man.openbsd.org/sshd_config)
- [HashiCorp Vault: JWT/OIDC authentication](https://developer.hashicorp.com/vault/docs/auth/jwt)
- [HashiCorp Vault: Dynamic secrets and leases](https://developer.hashicorp.com/vault/docs/concepts/lease)
