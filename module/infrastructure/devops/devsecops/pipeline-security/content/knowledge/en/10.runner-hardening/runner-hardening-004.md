# Runner Registration, Protecting Registration Tokens, and Controlling Rogue Runners

A runner is the machine or execution environment for CI/CD jobs. With self-hosted runners, the organization is responsible for provisioning machines, registering runners with the CI platform, managing credentials, updating operating systems, and decommissioning runners when no longer needed. The registration process is a critical trust boundary: anyone or any system able to register a runner into a repository or organization can introduce a new execution environment into the system. If a registration token leaks or a rogue runner is accepted, jobs may execute on an attacker-controlled machine, exposing secrets, source code, or artifacts.

Within the **Runner Hardening** section of the `DEVSECOPS_PIPELINE_SECURITY` module, this topic focuses on **runner registration, protecting registration tokens, and controlling rogue runners**. The module's scope covers securing the CI/CD pipeline from code sources and workflow definitions to runners, dependencies, secrets, and release artifacts. Therefore, it is essential to control who can create runners, which tokens are used for registration, which groups runners belong to, which jobs are allowed to use them, and what evidence confirms the executing machine is an authorized provisioned host.

## 1. Runners and the Registration Lifecycle

Runners receive jobs from the CI system, execute steps defined in workflows, and return status and results to the platform. Two models are common:

- **Hosted runners:** the CI platform provisions and manages the execution environment. The organization mainly configures runner types, job permissions, and input data.
- **Self-hosted runners:** the organization provisions and operates the machines or containers running the runner agent. This model is useful for specialized hardware, specific network environments, or internal tools, but increases responsibility for protecting machines and credentials.

A self-hosted runner lifecycle typically consists of:

1. An administrator or authorized provisioning system requests runner registration within a repository, organization, or enterprise scope.
2. The platform issues a registration token or JIT (just-in-time) configuration for the runner.
3. The provisioned machine receives the registration details over a protected provisioning channel.
4. The runner agent registers with the platform and receives its own identity/credential to connect, accept jobs, and report status.
5. The runner is placed into a runner group and assigned labels for eligible workflows to select.
6. The runner executes jobs per policy, and is then retained under control or deregistered and decommissioned.
7. The audit system records the requester, machine, group, jobs, and revocation timestamp.

```mermaid
flowchart TD
    A["Approved provisioning"] --> B["Request token/JIT config"]
    B --> C["Provision clean machine"]
    C --> D["Register runner"]
    D --> E["Assign runner group and labels"]
    E --> F["Receive and run job"]
    F --> G{"Ephemeral?"}
    G -->|Yes| H["Deregister and destroy machine"]
    G -->|No| I["Clean, update, and re-verify"]
    H --> J["Reconcile inventory and audit"]
    I --> J
```

Registration is not an ordinary software installation step. It establishes an execution identity recognized by the platform. Consequently, permission to create runners must be governed like permission to issue a service account or workload credential.

## 2. Distinguishing Registration Tokens and Runner Credentials

At least three types of authentication material must be distinguished:

| Type | Purpose | How to protect |
|---|---|---|
| Admin/API credentials | Allows the provisioning system to request runner tokens or configs | Least-privilege scope, stored in secret manager, issued only to provisioning service |
| Registration token or JIT configuration | Allows a machine to register a runner within a designated scope | Short-lived, single-use or per platform JIT mechanism, passed directly without long-term storage |
| Post-registration runner credential/identity | Allows the runner agent to authenticate to the platform to receive jobs and report status | Stored on the exact machine, read-restricted, never copied to images or other machines, revoked on runner teardown |

With GitHub Actions, self-hosted runner registration tokens are short-lived (one hour) and used for a single registration. Tokens can be generated at repository, organization, or enterprise scope depending on permissions and APIs used. Token scope dictates where the runner can be registered; thus, organization/enterprise tokens require stricter protection than single-repository tokens.

After registration, the runner agent holds its own credential to authenticate with GitHub. This credential differs from the registration token and differs from `GITHUB_TOKEN` issued to jobs. `GITHUB_TOKEN` serves workflow/job operations; it is not a runner registration token. Never conflate these three items in provisioning scripts or operational documentation.

Some platforms provide JIT mechanisms generating a registration configuration for a single-use runner. JIT configurations remain sensitive data: anyone obtaining one can spin up a runner within the allowed scope. Transmit the configuration only to the newly provisioned machine and destroy sensitive data once registration finishes.

## 3. Why Registration Tokens Can Be Abused

A registration token lets a new machine join a runner pool trusted by the platform. If the token is stolen, an attacker can attempt to register a runner they control. If that runner is placed into a group or given labels used by privileged workflows, the platform may dispatch jobs carrying source code, secrets, or internal network access to the rogue machine.

Common risk paths:

- Tokens written to provisioning logs, command output, shell history, or monitoring systems.
- Tokens placed inside VM/container images, startup scripts, cloud-init, or metadata readable by other users.
- Tokens stored in repository secrets shared across multiple workflows or repositories.
- Overly broad admin credentials capable of creating runners being leaked, enabling attackers to mint registration tokens.
- Runner images or provisioning machines being compromised, exposing tokens and post-registration credentials.
- Snapshots or images taken from an already-registered runner containing the prior runner's credentials.
- Tokens issued at organization/enterprise level when jobs only need a single-repository runner.
- Decommissioning procedures that shut down the machine without deregistering the runner, leaving a stale identity in inventory.

Short-lived tokens shrink the window of usability, but do not render tokens harmless. If stolen while valid, a token can still register an unauthorized machine. Controlling where tokens appear and their permission scope matters more than relying on expiration alone.

## 4. Rogue Runners and Unauthorized Runners

A rogue runner is a runner registered or operated outside the organization's approved provisioning, control, and monitoring processes. Rogue runners can emerge from leaked registration tokens, compromised admin accounts, overly broad runner-creation permissions, or legitimate machines replaced by untrusted images/hosts.

Risk is especially severe when runner groups serve deployment or artifact-signing jobs. A rogue runner can:

- Read source code and artifacts downloaded by jobs.
- Harvest secrets, OIDC tokens, or credentials passed to jobs.
- Alter build, test, package, or inspection report outputs.
- Inject code into artifacts before upload.
- Access internal networks or cloud metadata if the machine has matching routes and permissions.
- Retain data or credentials for use across other jobs if the runner is reused.

A runner showing an online/connected status does not prove the machine is safe. Runner names and labels are also not cryptographic proof of machine identity. They are metadata for management and routing. An unapproved machine can be given the same name or labels as a valid runner if registration permissions and configs permit.

## 5. Restricting Who Can Register Runners

Registration permissions must follow the principle of least privilege:

- Only authorized service accounts, GitHub Apps, or administrative groups may mint registration tokens/JIT configurations.
- Prefer repository-scoped tokens or permissions if runners serve only one repository. Use organization/enterprise scope only for defined operational needs.
- Separate runner management permissions from workflow editing and release approval permissions where organizational models allow.
- Never provide admin API credentials to test jobs, pull requests, or workflows that can run untrusted code.
- Protect provisioning workflows with approvals, policies, and audit logs; every runner creation request must tie to a specific workload, repository, and owner.
- Bound the number of runners, runner groups, machine types, and network zones a provisioning service may create.
- Revoke admin rights and provisioning credentials when individuals or systems no longer require them.

With GitHub Actions, self-hosted runner management is governed at repository, organization, or enterprise levels. Administrators must review who can create runners, who can modify runner groups, and which repositories/workflows can use a group. Do not grant maintainers broader permissions than needed merely because they manage workflows.

## 6. Protecting Tokens in the Provisioning Workflow

Registration tokens should be minted immediately before a machine needs to register. A secure workflow typically follows these steps:

1. The provisioning service authenticates with centrally managed credentials scoped strictly to requesting runner registration/JIT configurations.
2. Policy validates the repository or organization, runner group, runner name, machine type, and workload owner.
3. The system requests a short-lived token/configuration.
4. The token is transmitted over a secure direct channel to the new machine, such as an authenticated, access-controlled instance management channel.
5. The registration script never prints the token to stdout/stderr or writes it to logs, shared config files, or images.
6. Upon successful registration, temporary tokens are cleared from environment variables, memory, or temporary files as supported by the platform.
7. Runner credentials are protected on the machine and readable only by the runner service account.
8. When the machine is destroyed, the runner is deregistered and credentials are deleted with the machine; inventory is updated.

Do not pass tokens on command lines if tools or the OS expose arguments in process lists, audits, or logs. Prefer platform-supported secret injection mechanisms, permission-restricted temporary files, or JIT APIs. If environment variables must be used, disable debug tracing and ensure variables are not logged.

Never embed tokens in Dockerfiles, VM images, golden images, shared templates, publicly readable cloud-init, or scripts committed to repositories. Standard images should contain only runner software and non-sensitive configuration. Tokens and runner identities must be generated individually per instance at startup.

## 7. Prefer Ephemeral or JIT Runners

Ephemeral runners are created for a single workload or job, then destroyed or self-deregistered. This reduces the likelihood of credentials, temporary files, and data persisting from one job to the next.

With GitHub Actions, runners can be configured in ephemeral mode to accept a single job and then automatically deregister. JIT runner configurations also support creating single-use runners within a provisioning pipeline. Regardless of mechanism, the organization still must destroy the machine or container after the job finishes; deregistering from GitHub does not automatically delete disks, snapshots, local logs, or attached volumes.

Operational principles:

- Each instance has a unique runner identity; never clone credentials from an already-registered runner.
- Create runners from standard images scanned and signed/identified via an image release process.
- Issue tokens/JIT configurations just in time, bound to one specific runner.
- Destroy the machine after the job; delete volumes and workspaces that may contain source, secrets, or artifacts.
- Do not share caches or filesystems across runners with different trust levels without explicit access boundaries.
- Monitor whether runners self-deregister on time and instances are genuinely destroyed.

If long-lived runners must be used, maintain hardening, patching, credential rotation, workspace cleanup, inventory reconciliation, and periodic verification procedures. Long-lived runners should be pooled by workload type and should not run jobs from untrusted contributors.

## 8. Runner Groups, Labels, and Runner Usage Rights

Runner groups are an access-control layer that restricts which repositories or workflows can use a set of runners. Labels select runner characteristics such as OS, architecture, toolchain, or workload type.

Distinguish clearly:

- **Runner groups** control runner usage scope and can restrict permitted repositories/workflows.
- **Labels** assist in routing jobs to suitable runners; they do not substitute for access control or machine identity verification.
- **Environment protections** control who may deploy and when, whereas runner groups control which machines can accept jobs.
- **Runner identity/inventory** reconciles connected runners against provisioned machines.

Do not place production runners in a group accessible to public repositories or untrusted workflows. For organization-level runners, permit only necessary repositories to access the group. If the platform supports restricting specific workflows, configure an allowlist for reviewed release workflows.

Example GitHub Actions workflow selecting a production runner group and requiring a standardized Linux environment label:

```yaml
name: deploy

on:
  push:
    branches: [main]

permissions:
  contents: read
  id-token: write

jobs:
  deploy:
    runs-on:
      group: production-deployers
      labels: linux-x64-ephemeral
    environment: production
    steps:
      - name: Verify release artifact
        run: ./ci/verify-release.sh

      - name: Deploy
        run: ./ci/deploy.sh
```

This example only illustrates how to select a group and label. It does not make a runner ephemeral by itself, does not secure the runner group, and does not prove the runner is an approved machine. Runner groups must be configured at the admin level, repository/workflow usage restricted, runners provisioned through a trusted pipeline, and labels assigned only to vetted machines. When using OIDC, cloud trust policies must bind the exact repository/ref/environment and the deployment role must have permissions strictly on target resources.

Never rely on a label like `production` as the sole security mechanism. Anyone with runner registration rights can attach arbitrary labels. Trust boundaries must come from runner group access, registration permissions, provisioning controls, and machine identity.

## 9. Hardening Runners After Registration

Runners execute code from repositories and dependencies. Even a properly registered runner can be compromised if the OS, services, or network configuration is weak.

Basic controls:

- Use maintained OS images, apply patches, and scan for vulnerabilities periodically.
- Run the runner agent under a dedicated account; do not use admin accounts for routine jobs.
- Disable unnecessary services and packages; restrict filesystem access.
- Do not mount the Docker socket, host directories, or host credentials into jobs without clear justification.
- Isolate networks; allow outbound connections only to necessary CI, registry, artifact store, and build service endpoints.
- Do not allow untrusted jobs to access cloud metadata, production networks, or runner management systems.
- Apply appropriate firewall/egress and DNS policies; log anomalous connections.
- Protect secrets and runner credentials with filesystem permissions, secret managers, and revocation mechanisms.
- Clean workspaces, temporary directories, and processes after each job.
- Track runner versions and update per the platform's security schedule.

For runners with internal network access, treat the runner as a workload controllable by pipeline code. Place it in an appropriate subnet, restrict routes and credentials, and never grant the runner administrative rights across an entire cluster or cloud account.

## 10. Detecting Rogue Runners and Anomalous Registrations

Maintain an inventory reconcilable between the CI platform and the provisioning system. For each runner, record:

- Runner ID, name, repository/organization/enterprise scope, and runner group.
- Labels, connection status, registration timestamp, and last seen time.
- Instance ID, image version/digest, deployment region, and workload owner.
- Identity or service account that requested the registration token/JIT config.
- Timestamp token was issued, runner registered, and deregistered.
- Job run ID, workflow, repository, ref, and workload type executed.
- Ephemeral status, cleanup result, and instance destruction time.

Indicators requiring investigation:

- A new runner appears without a corresponding provisioning request.
- A runner registers outside deployment windows or from an unusual network zone.
- A runner has non-standard names, labels, or groups; duplicate names or the same identity appearing from a different machine.
- A production runner persists beyond its expected lifetime or fails to deregister after a job.
- Connected runner count far exceeds the autoscaler's desired capacity.
- A runner is added to a group with access to sensitive repositories/workflows without change review.
- Registration tokens are requested at abnormal frequency or scope.
- A runner picks up jobs outside expected repositories, refs, or workflows.

Do not rely on names or labels alone to confirm runner validity. Cross-check runner ID against instance ID and provisioning records. If the platform supports runner attestation or machine identity verification, integrate those results into policy. Without attestation, use authenticated provisioning channels, inventory, and independent logs to reduce risk.

## 11. Responding to Exposed Tokens or Rogue Runners

When indicators show a registration token leaked or an unauthorized runner appeared:

1. **Block new job assignment:** disable or temporarily remove the runner from the relevant group/queue. Do not let suspect runners keep taking sensitive workloads.
2. **Preserve evidence:** record runner ID, name, group, labels, registration time, actor, token request audit, instance ID, job runs, and related logs.
3. **Revoke registration path:** narrow or revoke admin/provisioning credentials that may be exposed; inspect still-valid tokens and runner-creation permissions.
4. **Isolate the machine:** block networking per response procedures, preserving snapshots/logs needed for investigation. Avoid deleting machines immediately before recording evidence.
5. **Destroy runner and credentials:** deregister the runner, delete runner credentials, revoke related access rights, and decommission the instance after evidence preservation.
6. **Assess executed jobs:** identify secrets, source, artifacts, caches, networks, and cloud roles accessed by the runner. Treat all artifacts created by the runner as untrusted until verified.
7. **Rotate secrets and credentials:** revoke tokens, cloud sessions, or secrets that may have appeared in jobs; inspect cloud audit logs and registry activity.
8. **Recover from a clean image:** provision fresh runners from standard images, issue new identities, and re-run build/test/security gates.
9. **Fix root cause:** adjust token scopes, runner groups, workflow allowlists, provisioning permissions, cleanup, and alerting.

If a rogue runner ran release jobs, identify affected artifacts, compare digests/provenance against trusted builds, and consider halting release or rolling back per organizational procedures. Do not implicitly trust test results or attestations generated from a suspect runner when builder identity is no longer trustworthy.

## 12. Runner Registration and Control Checklist

- **Authorization:** Who can request registration tokens/JIT configurations? Are scopes restricted by repository or organization?
- **Tokens:** Are tokens short-lived, properly scoped, and absent from logs, images, repositories, or public metadata?
- **Runner credentials:** Are post-registration credentials bound to a single machine and protected against copying?
- **Provisioning:** Does every runner have an instance ID, owner, image version, and provisioning record?
- **Ephemeral:** Does each runner take exactly one job, then deregister and destroy the machine/volume?
- **Runner groups:** Do only approved repositories and workflows use sensitive groups?
- **Labels:** Are labels treated as routing rather than authentication boundaries?
- **Untrusted code:** Are pull requests/forks prevented from running on runners holding secrets or internal network access?
- **Hardening:** Do runners have patching, network isolation, dedicated accounts, workspace cleanup, and Docker/socket restrictions?
- **Inventory:** Are new runners, duplicates, overdue runners, and unprovisioned runners detected?
- **Auditing:** Can token requests, runner IDs, instance IDs, job runs, artifact digests, and deployment records be linked?
- **Incident response:** Are procedures in place to isolate, preserve evidence, deregister, revoke credentials, and rebuild from clean images?

Security gates or governance policies should block runners lacking valid provisioning records, belonging to unauthorized groups, running unapproved images, or failing inventory machine-identity checks. Release jobs should only run on runners in protected groups with compliant hardening status.

## Conclusion

Runner registration creates a new execution identity in the CI/CD system, so registration tokens and provisioning permissions must be protected like sensitive credentials. Restrict who can create runners, issue short-lived properly scoped tokens, keep tokens out of images and logs, bind post-registration credentials to a single machine, prefer ephemeral/JIT runners, and enforce usage rights through runner groups. Combining independent inventory, audit logs, host hardening, and incident response helps detect rogue runners before they become exfiltration paths out of the pipeline.
