# Secure Defaults

> Chapter: Hardening controls  
> Topic: Secure default

## Learning Objectives

After this lesson, learners can:

- Explain secure defaults and their relationship with fail-safe, deny by default, and least privilege principles.
- Identify risky default values across applications, operating systems, cloud, containers, databases, networks, and devices.
- Design secure configuration baselines for different environments and deployment roles.
- Remove unnecessary accounts, passwords, services, ports, permissions, and features from the initial configuration.
- Manage default configurations using code, version control, policies, and change processes.
- Test default states during fresh installation, upgrades, recovery, and automated resource provisioning.
- Detect configuration drift and handle exceptions with expiration dates, owners, and evidence.

## 1. What Are Secure Defaults?

Secure defaults is a design and operational principle whereby a newly installed, newly created, or uncustomized system starts in a reasonably secure state. Users and administrators do not have to remember to perform a long checklist of basic hardening steps before the system can protect data.

For example, a new service should reject unauthenticated requests, avoid exposing administrative ports publicly, avoid granting administrative privileges to default accounts, and disable debug mode in production. A new storage bucket should be private, have encryption enabled per the baseline, and allow access only to designated principals.

Secure defaults help reduce risks caused by forgotten configurations, rushed deployments, copying legacy templates, or using newly provisioned resources before hardening is complete. This is especially important in cloud environments and automation platforms, where hundreds of resources can be created from the same template.

Secure defaults are not a single configuration suitable for every environment. Default values must reflect the component's purpose, trust boundaries, processed data, and operational capabilities. A configuration that is safe for development may be insufficient for production. When there is a need to open permissions or enable features, changes must be made intentionally, have an owner, and be auditable.

## 2. Foundational Principles

### Deny by default

Deny access unless an explicit allow rule exists. For example, APIs require authentication and authorization for every operation; network policies only open declared flows; IAM does not automatically grant permissions simply because a principal exists.

Deny by default reduces the chance that a configuration missing a rule accidentally opens access. However, explicit exceptions must be designed for health checks, bootstrap, monitoring, and mandatory flows.

### Fail-safe defaults

When a system encounters an error or cannot determine permissions, the default choice must protect the resource. For example, if the authorization service does not respond, sensitive operations should be denied rather than temporarily allowed.

Fail-safe does not mean every error must crash the system. It is necessary to distinguish sensitive operations from safe functions that can continue. For example, if data access permissions cannot be verified, reading data must be denied; however, the system can continue writing non-sensitive metrics to a bounded local buffer.

### Least privilege

Grant only the permissions needed by a principal, service, or user. New accounts should not be granted administrative roles; new services should not be allowed to read the entire secret store or every bucket.

### Secure by design

Security must be built into templates, installers, images, API contracts, and pipelines from the start. Do not rely on a manual final step to fix an insecure default design.

### Minimize attack surface

Disable or omit unnecessary features, services, protocols, ports, and endpoints. Inactive components have fewer exploitable paths and require less maintenance.

### Transparency and usability

Secure configurations need clear documentation, understandable messages, and controlled processes for opening permissions. If secure defaults make legitimate workflows overly difficult, users may seek ways to disable controls or create long-lived exceptions.

## 3. Distinguishing Defaults, Baselines, and Exceptions

| Concept | Meaning | Example |
|---|---|---|
| Default | Initial value upon installation or resource creation | Private bucket, debug off |
| Security baseline | Minimum configuration set approved by the organization | Mandatory MFA, audit logging enabled, storage encryption |
| Hardened profile | Enhanced baseline for a specific environment or workload type | CIS-aligned server profile |
| Exception | Approved deviation with justification, owner, and expiration | Temporarily opening a port for migration |
| Drift | Actual configuration deviating from the baseline or desired state | Security group has a `0.0.0.0/0` rule added |

Defaults are typically the starting point of a product or platform. A baseline is the organizational requirement applied to systems in scope. A good default value may not yet satisfy all baseline requirements; conversely, a baseline may set standards higher than the vendor's.

Do not confuse vendor defaults with configurations verified by the organization. When using cloud services or third-party images, verify the actual behavior of the deployed version.

## 4. Defining Scope and Required Security Level

Before designing defaults, determine:

- Which components are installed or newly created.
- Intended use and mandatory functions.
- Types of data stored, processed, or transmitted.
- Users, services, and systems that can access them.
- Environment: local, development, test, staging, production.
- Trust boundaries and connection paths.
- Availability, recovery, and compatibility requirements.
- Applicable regulations, contracts, or internal baselines.
- Who owns the configuration and who approves exceptions.

A server processing public data may have a different baseline than a server storing account information. Nevertheless, fundamental principles such as no default passwords, no public administrative exposure, and audit logging enabled should still be broadly applied.

For dynamic resources, define defaults where resources are created: Terraform modules, Helm charts, machine images, deployment templates, account vending workflows, or service catalogs. If only individual instances are modified, newly created resources later may revert to weak configurations.

## 5. Default Identity and Authentication

Identity is a critical security boundary. Initial settings must avoid predictable or shared credentials and privileges.

Practices:

- Do not create a shared default password across all installations.
- Do not leave admin accounts without a password or using sample passwords.
- Enforce setting unique credentials during secure bootstrap when an initialization account is required.
- Require MFA for administrative accounts and sensitive operations.
- Use distinct identities for each person and workload.
- Disable or lock demo, guest, anonymous, and unnecessary accounts.
- Do not grant global administrative privileges to new users or services.
- Use workload identities or short-lived credentials instead of long-lived secrets whenever possible.
- Configure session, timeout, and account lockout policies according to risk policy.
- Protect recovery codes and account recovery methods.

If a product requires a bootstrap account, credentials must be generated uniquely per deployment, displayed or delivered only once over a secure channel, have an expiration, and force a change before normal use. Do not embed a shared username/password pair in images or documentation.

Do not use hiding administrative buttons in the UI as an authorization measure. The server must check permissions on every operation.

## 6. Default Authorization and Access Control

New resources should be private or restricted until the owner declares a need to share.

Examples:

- A new project or workspace includes only the owner and designated groups.
- A new repository is not public unless a decision to publish has been made.
- A new bucket or object store blocks anonymous access.
- A new database does not accept connections from all networks.
- A new API requires authentication and authorization.
- A new secret is readable only by specific principals.
- A new service account does not automatically receive cluster or cloud account administrative privileges.

For roles and permissions, prioritize deny-by-default and allowlists by resource and action. Avoid wildcards or unclear inherited permissions. Check default permissions from groups, organizations, folders, namespaces, and platform policies.

Conceptual policy example:

```text
Default decision: DENY
Allow:
  principal: report-worker
  action: object.read
  resource: reports/daily/*
  condition: workload identity verified
Deny:
  anonymous access
  cross-tenant access
  unapproved administrative actions
```

This is an illustrative example, not the policy syntax of a specific provider. Implement using an official policy language and test precedence among explicit deny, allow, inheritance, and conditions.

## 7. Default Network and Services

New systems should not expose all ports publicly or allow all network flows. Only enable required listeners and protocols.

Settings to consider:

- Default-deny inbound firewall; open ports based on inventory and callers.
- Allow egress only to required endpoints when the architecture supports it.
- Do not bind administrative interfaces to public addresses unless required.
- Databases only accept connections from approved services or subnets.
- Disable unnecessary demo, debug, discovery, and legacy protocols/services.
- Use TLS for connections carrying sensitive data or traversing untrusted networks.
- Do not let health/debug endpoints expose internal information.
- Restrict DNS, proxies, and service discovery by trust boundaries.
- Do not use network location as a substitute for authentication and authorization.

Some platforms have default security groups that allow broad outbound traffic. Verify and adjust them according to the baseline without disrupting DNS, time sync, certificate validation, telemetry, or mandatory dependencies.

## 8. Operating System and Host Configuration

Machine images or OS installers should produce hosts in a minimal state that can be centrally managed.

A baseline typically includes:

- Minimal installation of required packages and services.
- Applying security patches before entering live environments.
- Disabling unused accounts, daemons, and protocols.
- Using unprivileged service accounts.
- Protecting SSH/RDP and restricting access sources.
- Enabling logging, auditing, and time synchronization.
- Configuring host firewalls.
- Applying appropriate filesystem permissions.
- Protecting boot, disks, and secrets according to platform capabilities.
- Configuring approved endpoint protection and monitoring.
- Not leaving unnecessary compilers, debug tools, or package managers on dedicated hosts when not needed.

For example, a Linux SSH baseline might require:

```text
PermitRootLogin no
PasswordAuthentication no
PubkeyAuthentication yes
AllowTcpForwarding no
X11Forwarding no
MaxAuthTries 4
LoginGraceTime 30
```

Values must fit the authentication architecture and recovery capabilities. Do not disable password authentication before verifying that SSH keys, bastions, break-glass accounts, and emergency access procedures work. Syntax and effective behavior must be verified against the actual OpenSSH version configuration.

## 9. Default Application and API Settings

New applications must be configured to avoid leaking information and deny unauthorized actions.

Some defaults:

- Debug mode and verbose error pages disabled in production.
- Stack traces, internal paths, and secrets do not appear in responses.
- Authentication required on protected endpoints.
- Authorization enforced on the server and per object.
- CORS does not allow all origins with credentials without justification.
- Session cookies use appropriate attributes such as `Secure`, `HttpOnly`, and `SameSite`.
- CSRF protection enabled for cookie-based authentication flows when needed.
- Request body, upload size, timeouts, and rates are limited.
- Input validation and output encoding are applied according to context.
- Security headers and `Content-Type` are configured properly.
- Admin, metrics, and debug endpoints are not unintentionally public.
- Responses contain only necessary fields.

Framework default configurations can change across versions or templates. Verify runtime behavior rather than relying solely on option names or outdated documentation.

## 10. Default Cloud and Storage Settings

Cloud resources are commonly created via APIs, consoles, IaC, or account vending. Design secure defaults in templates and organization-level policies.

For cloud accounts/projects:

- Enable audit logs and send them to independent storage.
- Enable MFA or identity federation for administrative access.
- Restrict permissions to create principals, access keys, and modify policies.
- Enable policies preventing public exposure outside approved cases.
- Enforce mandatory tagging and owner metadata.
- Configure regions and networks according to organizational requirements.
- Limit service quotas and alert on anomalous resources.

For storage:

- Private by default.
- Block public access per baseline.
- Encryption at rest enabled using appropriately managed keys.
- TLS or secure transport required.
- Versioning and retention when needed.
- Logging and access auditing configured.
- Read/write permissions scoped by principal and prefix.
- Do not store access keys in metadata or images.

Illustrative declarative configuration example:

```hcl
resource "aws_s3_bucket_public_access_block" "reports" {
  bucket                  = aws_s3_bucket.reports.id
  block_public_acls       = true
  ignore_public_acls      = true
  block_public_policy     = true
  restrict_public_buckets = true
}
```

The configuration must be reviewed alongside bucket policies, ACLs, access points, organization policies, and other access paths. Blocking public access does not replace checking internal permissions or cross-account permissions.

## 11. Default Container and Kubernetes Settings

Container images and workload templates must minimize privileges and components by default.

- Use images from trusted registries and pin digests in environments requiring reproducibility.
- Run as a non-root user whenever possible.
- Do not use privileged mode.
- Disable privilege escalation.
- Drop unnecessary Linux capabilities.
- Use a read-only root filesystem if supported by the application.
- Use an appropriate seccomp profile.
- Do not arbitrarily mount `hostPath` or container runtime sockets.
- Do not automatically mount service account tokens if the workload does not need the Kubernetes API.
- Network policies restrict ingress/egress.
- Resource requests/limits and probes are defined.
- Secrets are supplied via secret management mechanisms, not baked into images.

Pod security context example:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sample-api
  namespace: apps
spec:
  automountServiceAccountToken: false
  containers:
    - name: api
      image: registry.example.com/team/api@sha256:REPLACE_WITH_DIGEST
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
        seccompProfile:
          type: RuntimeDefault
```

This is an illustrative baseline. Replace the digest with a real value and add volumes, ports, resource limits, and probes according to the workload. Test temporary file writing, library access, signal handling, and shutdown before broad adoption.

## 12. Databases, Message Brokers, and Middleware

New data services should start in a non-public mode with authentication, least privilege, and appropriate encryption.

Databases:

- Do not use superuser accounts as application accounts.
- Disable anonymous access and sample accounts.
- Create dedicated roles per workload.
- Open ports only to authorized networks.
- Enable TLS for network connections.
- Enable appropriate audit logging.
- Encrypt storage and backups.
- Limit connections, query timeouts, and resources.

Message brokers/caches:

- Require authentication and authorization.
- Disallow guest or anonymous access by default.
- Restrict topics, queues, namespaces, and actions.
- Enable TLS when needed.
- Do not expose management interfaces publicly.
- Limit retention, message size, and consumer access.
- Protect credentials and rotation.

Middleware such as search engines, metrics, dashboards, and admin consoles are frequently exposed due to quick setups. Disable demo endpoints and require authentication right from initialization.

## 13. Default Secrets and Keys

Do not create or store shared secrets in source code, images, templates, or documentation. New systems must have processes to provision unique secrets and restrict read access.

Secure defaults for secrets:

- No sample credentials usable in production.
- Do not log secret values.
- Use a secret manager or identity federation mechanism.
- Generate secrets with appropriate entropy and unique per workload.
- Define expiration or rotation by credential type.
- Restrict read, write, and administrative permissions on secrets.
- Protect backups and audit logs of the secret store.
- Do not return secrets in API responses or error messages.
- Revoke credentials when a service retires or its owner changes.

For encryption keys, separate key usage permissions from key administration permissions. New keys should use organization-approved algorithms and sizes, and have an owner, purpose, rotation, and recovery policy. Do not delete old keys if data or artifacts still require decryption/verification.

## 14. Logging, Monitoring, and Error Handling

A new system should generate an audit trail sufficient for investigation and monitoring. Default logging must record critical security events without logging unnecessary credentials or sensitive data.

Events to consider:

- Successful/failed authentication.
- Changes to permissions, roles, and policies.
- Credential creation, rotation, disabling, and revocation.
- Network, firewall, and public exposure changes.
- Resource creation/deletion and configuration changes.
- Sensitive data access.
- Administrative and break-glass actions.
- Security baseline configuration changes.

Synchronize time using a trusted source and record timezones. Ship logs to independent storage, restrict deletion permissions, and configure retention. Enable alerts for high-risk behaviors.

Error handling should return safe messages without exposing stack traces, secrets, SQL, or internal paths. Detailed information should reside only in protected logs and link via a correlation ID.

## 15. Secure Defaults in Development, Test, and Production

Do not use a weak configuration in development and hope production gets hardened automatically. Each environment needs clear baselines and separate credential/data boundaries.

| Item | Development | Test/Staging | Production |
|---|---|---|---|
| Debug | May be enabled locally, only on developer machines | Disabled or restricted | Disabled |
| Data | Synthetic or de-identified data | Approved test datasets | Access-controlled data |
| Identity | Separate dev identities | Separate staging identities | Workload identities and least privilege |
| Secret | Separate dev secrets | Separate staging secrets | Production secrets in vault |
| Network | Isolated, not arbitrarily open | Mirrors production on key points | Allowlists and segmentation |
| Logging | Sufficient for debugging, no secrets | Audit and test telemetry | Audit, monitoring, and retention |
| Access | Developers per task | Scoped test groups | Task-based roles, MFA for admins |
| Release | Do not automatically use unverified artifacts | Test built artifacts | Policy-checked and approved artifacts |

Development does not mean no security is needed. Developer workstations may hold source code, tokens, and production access. Separate credentials, protect endpoints, and restrict connection paths.

## 16. Managing Defaults with IaC and Configuration as Code

Secure configurations should be defined in reviewed, tested, and versioned source code.

Practices:

- Use approved standard modules/templates.
- Include secure defaults inside modules instead of relying on callers to remember to pass options.
- Use policy-as-code to check public exposure, encryption, IAM, and networking.
- Separate environment variables from secrets.
- Pin module/provider versions and required artifacts.
- Review diffs before applying.
- Store state and audit trails according to policy.
- Check for drift periodically.
- Maintain baseline update and migration procedures.
- Provision new resources through pipelines with dedicated identities and least privilege.

Do not leave critical configuration variables with empty or permissive default values if omitting them can open access. For security parameters, fail validation when deployers do not supply mandatory values.

Terraform validation example:

```hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "test", "staging", "prod"], var.environment)
    error_message = "environment must be an approved value."
  }
}
```

This example validates allowed environment values, not the entire security baseline. Other rules must verify encryption, public access, IAM, logging, and networking.

## 17. Testing Secure Defaults

Testing must verify the actual state upon fresh installation or resource provisioning through standard paths.

Types of tests:

- **Fresh install test:** Perform a clean install and verify default accounts, services, ports, debug settings, and permissions.
- **Provisioning test:** Create resources via IaC/modules and validate policies.
- **Negative access test:** Unauthenticated requests or unauthorized principals must be denied.
- **Configuration test:** Scanners or policy-as-code detect settings deviating from the baseline.
- **Upgrade test:** Version upgrades must not inadvertently re-enable weak defaults or reset policies.
- **Recovery test:** Backup or DR restoration does not reintroduce old credentials or configurations.
- **Drift test:** Manual changes are detected and handled according to policy.
- **Regression test:** Every template change does not degrade the existing baseline.

Example test matrix:

| Check | Expected Result |
|---|---|
| Create a new bucket | Private, public access blocked |
| Create a new user | No default admin privileges |
| Install application with production profile | Debug off, error responses do not leak details |
| Create a new Pod | Non-root, non-privileged, token not auto-mounted if unneeded |
| Create a database | No anonymous access, dedicated roles, restricted network |
| Request without identity | Denied on endpoints requiring authentication |
| Provision resource missing required security variable | Pipeline fails clearly |
| Upgrade system | Baseline preserved or migration reviewed |
| Manual security group modification | Drift detected and alerted |

Use test environments and safe fixtures. Negative tests must verify responses, audit logs, and resource states. A UI page hiding a feature does not prove the backend denied access.

## 18. Configuration Drift and Exception Management

Actual configurations can drift from baselines due to manual changes, hotfixes, vendor changes, or pipeline bugs. Drift must be detected, classified, and remediated.

Process:

1. Collect actual state from APIs, agents, or scanners.
2. Compare against desired state and versioned baselines.
3. Identify the change, actor, timestamp, and resource.
4. Classify the drift: valid change, operational error, or security violation.
5. Restore secure configuration or create an approved exception.
6. Assess impact and verify after remediation.
7. Update IaC to prevent recurring drift.

Exceptions must include an owner, justification, scope, risk, compensating controls, expiration date, and approver. Do not let exceptions become the default configuration for all new resources. Upon expiration, automatically trigger review reminders or restore the baseline as planned.

For emergency changes, record the actor, reason, timestamp, change details, and conduct a post-incident review. Do not delete history to make configuration state look as though it never changed.

## 19. Updating Defaults and Change Management

Vendors may change defaults across versions. An upgrade can alter ports, permissions, TLS policies, cipher suites, default users, or logging behavior.

Before upgrading:

- Read release notes and security advisories.
- Compare old and new defaults.
- Check impacts on compatibility and availability.
- Update baselines and IaC.
- Test fresh install, upgrade, and rollback.
- Verify that security configurations are not reset.
- Notify owners and update operational documentation.

Do not assume upgrades always increase security. Verify changes that might disable controls or add new endpoints. For third-party modules and images, pin versions and manage update schedules.

## 20. Illustrative Scenario: Creating a New API Service

A team deploys a new API on the cloud and Kubernetes. The initial template opens ingress broadly, runs containers as root, enables debug mode, and uses a shared secret with staging.

**Assessment**

- Public ingress is unnecessary for all endpoints.
- Running containers as root increases impact if the application is exploited.
- Debug responses may leak stack traces and environment variables.
- Shared secrets break environment boundaries.
- No policy tests prevent weak configurations from being released.

**Secure Default Design**

- Ingress exposes only required business endpoints via a gateway.
- Authentication and authorization are enabled by default.
- Containers run non-root, drop capabilities, and use a read-only root filesystem when compatible.
- Debug mode is disabled; error responses use stable codes.
- Dedicated workload identities and secrets for production.
- Egress and database access follow allowlists.
- Audit logs and monitoring ship to an independent system.
- CI runs policy-as-code and scans images/manifests before release.

**Verification**

Create a new deployment from the template. Attempt unauthenticated requests, accessing admin endpoints, reading out-of-scope secrets, and inspect the Pod's security context. The pipeline must reject privileged configurations or unapproved ingress. After rollout, compare actual configuration against desired state and store evidence.

When the new template is used by multiple teams, each team receives the same secure baseline. If a service requires special permissions, the change is explicitly declared and reviewed separately rather than altering defaults for the entire module.

## 21. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Keeping default accounts and passwords | Predictable or shared credentials | Generate unique credentials, enforce secure bootstrap |
| Defaulting to allow all access | Endpoints or resources exposed | Deny by default and allowlists |
| Leaving debug enabled in production | Leaks stack traces, config, or data | Debug off in production profile |
| Cloud resources public by default | Data may be accessed unintentionally | Private by default, policy guardrails |
| Containers running privileged/root | Increases escalation risk and host impact | Non-root, drop capabilities, read-only FS |
| Sharing secrets across environments | A single leak can impact multiple environments | Dedicated secrets per workload and environment |
| Modifying configurations only manually | New resources revert to weak settings | Standard IaC/modules and policy-as-code |
| Skipping fresh install tests | Initial weak defaults go undetected | Test clean installs and provisioning |
| Upgrades resetting configurations | Controls degrade after upgrades | Upgrade testing and configuration diffs |
| Non-expiring exceptions | Drift becomes a permanent state | Owner, deadline, and automated review |
| Only hiding buttons on the UI | Backend may still allow requests | Server-side authorization |
| Not monitoring drift | Manual changes go undetected | Continuous compliance and auditing |

## 22. Tracking Metrics

Metrics help evaluate secure default adoption:

- Percentage of newly created resources compliant with the baseline at initial creation.
- Percentage of modules/IaC templates with security tests.
- Number of public resources outside policy.
- Number of remaining default accounts or credentials.
- Percentage of workloads running non-root and non-privileged where appropriate.
- Percentage of production services with debug disabled.
- Percentage of resources with logging, encryption, and owner tags enabled.
- Number of unresolved drift items and drift age.
- Number of overdue exceptions.
- Pass rate for fresh install/upgrade tests.
- Time from detecting a weak default to fixing the baseline/template.

Do not measure compliance only at the end of a period. Measure state right at provisioning and persistence across upgrades, recovery, and operational changes.

## 23. Implementation Checklist

### Designing Defaults

- [ ] Identify purpose, data, trust boundaries, and environment.
- [ ] Apply deny by default for access and networking.
- [ ] No default shared passwords or credentials.
- [ ] Resources private/restricted until approved to open.
- [ ] Disable debug, demo, guest, and unnecessary services.
- [ ] Grant least privilege to users and workloads.

### Hardening Layers

- [ ] OS/hosts have minimal packages and services.
- [ ] APIs enable authentication, authorization, and validation.
- [ ] Cloud enables auditing, encryption, and public access guardrails.
- [ ] Containers run non-root, non-privileged, and with restricted capabilities.
- [ ] Databases/middleware require authentication and network allowlists.
- [ ] Secrets are unique per workload, protected, and lifecycle-managed.
- [ ] Logging and monitoring are sufficient for investigation.

### Verification and Maintenance

- [ ] Fresh install, provisioning, and negative access tests exist.
- [ ] Upgrade, recovery, and regression tests exist.
- [ ] Baselines are managed as code and versioned.
- [ ] Policy-as-code and drift detection are in place.
- [ ] Exceptions have an owner, justification, expiration, and compensating controls.
- [ ] Reviews are conducted when vendors change defaults.
- [ ] Test evidence and actual resource state are recorded.

## 24. Hands-On Exercises

**Exercise 1: Assessing Default Configuration**

Select an application or service in a learning environment. Provision a new instance following default instructions and document accounts, ports, endpoints, debug settings, permissions, TLS, logging, and storage. Flag values that must be changed before production.

**Exercise 2: Designing a Baseline**

Write a baseline for an API running on Kubernetes, covering identity, networking, container security context, secrets, logging, and error handling. Distinguish defaults applied to every workload from individual exceptions.

**Exercise 3: Writing Policy Tests**

Create at least five automated checks for new resources: private bucket, no IAM wildcards, non-root Pod, debug off, and non-public database. Simulate a violating configuration to confirm the pipeline blocks it.

**Exercise 4: Detecting Configuration Drift**

Make a manual change in a test environment, such as opening an additional ingress rule. Collect the actual state, compare it with the desired state, identify the actor, and restore the baseline.

**Exercise 5: Upgrade Testing**

Upgrade an application or configuration module in a test environment. Compare defaults before and after, verify policies were not reset, and record regression test evidence.

**Completion Criteria**

Learners succeed when they design a secure baseline for a component, demonstrate deny-by-default and least privilege, implement defaults as code, test fresh installs/upgrades, detect drift, and manage time-bound exceptions.

## Glossary

- **Secure default:** Safe initial settings when a system is installed or newly created.
- **Deny by default:** Refusing access unless explicit permission has been granted.
- **Fail-safe:** Choosing a protective behavior when safe conditions cannot be verified.
- **Security baseline:** Minimum set of configuration requirements approved by the organization.
- **Hardening:** Reducing the attack surface through secure configurations and components.
- **Configuration drift:** Deviation between actual configuration and the desired state/baseline.
- **Policy-as-code:** Expressing and verifying policies as versionable, automatable code.
- **Exception:** An approved deviation with scope, owner, and expiration date.
- **Bootstrap:** Initial setup phase of a system or identity.
- **Least privilege:** Granting only the permissions required for a task.
- **Guardrail:** A control that prevents resources from exceeding established security boundaries.

Secure defaults help systems start with fewer privileges, fewer services, and fewer access paths. When baselines are defined in templates, tested at provisioning time, and monitored for drift in operations, organizations reduce reliance on manual actions and maintain secure configurations throughout the asset lifecycle.
