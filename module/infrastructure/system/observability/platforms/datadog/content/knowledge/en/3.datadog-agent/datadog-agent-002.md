# Installing the Agent on Linux, Windows, and macOS

Installing the Datadog Agent involves three required outcomes: the software is installed for the right platform, the Agent service is running, and telemetry appears in the right organization. A successful installation message only confirms part of this journey.

This lesson guides you through installing the Agent directly on Linux, Windows, and macOS hosts, then verifying from the machine to Datadog. The management commands below are for host-based installations and do not apply verbatim to Agents running in Docker or Kubernetes.

## 1. Pre-Installation Preparation

Record a small deployment table:

| Item | Example | Purpose |
|---|---|---|
| Assigned host | team practice machine | Identify the exact installation target |
| OS and version | actual Linux, Windows, or macOS version | Select a compatible package |
| CPU architecture | x86-64 or ARM64 per machine | Avoid picking the wrong installer |
| Receiving organization | practice organization | Avoid sending to the wrong scope |
| Site | site used by the organization | Choose the correct intake destination |
| Environment | staging or learning environment | Distinguish from production |
| Owner | relevant operations team | Establish accountability |
| Intended Agent version | selected version | Enable reproducibility and upgrade management |

Check the current support matrix rather than assuming all versions of the three operating systems run the same Agent build. Support also depends on CPU architecture and Agent version. [Supported Platforms](https://docs.datadoghq.com/agent/supported_platforms/)

Before installing on a managed machine, verify whether the machine already has an Agent and who maintains the current configuration. Do not introduce a second management method that causes manual configuration to be overwritten by automation tools.

## 2. Identifying the API Key and Site

The Agent uses an API key to associate data with an organization. Connection configuration also requires the appropriate site. Datadog provides an installation flow in Fleet Automation to generate platform-specific instructions. [Getting Started with the Agent](https://docs.datadoghq.com/getting_started/agent/)

Prepare the API key through a secret mechanism approved by your organization. In documentation and notes, use a secret reference instead of writing the actual value.

Distinguish between:

- Service names and environment tags describe the data.
- Site and credentials determine the destination and intake scope.
- Selecting an organization in the browser does not automatically update an Agent already installed on a machine.

A machine sending data successfully but to a different organization still fails deployment requirements.

## 3. General Workflow Across All Three Operating Systems

Recommended practice workflow:

1. Open the right site and organization in Datadog.
2. Go to the Agent installation flow and choose the right OS and host model.
3. Select features matching the scope of your lab exercise.
4. Verify the destination, how secrets are provided, and permission requirements.
5. Run the installer or generated command on the assigned machine.
6. Check the service and internal Agent status.
7. Confirm new data in Datadog.
8. Record installation evidence and handover configuration.

For a first installation, keep the scope clear enough to verify. For example, complete host metrics first, then configure additional log sources or application instrumentation as the next step.

Do not treat selecting every extra feature as a mandatory part of basic Agent installation. Each feature may require separate configuration, permissions, and resources.

## 4. Installing on Linux

### 4.1. Choosing the Method by Distribution

In Fleet Automation, select Linux and follow the generated script for your environment. On Linux using systemd, you can check and restart with:

```bash
sudo systemctl status datadog-agent
sudo datadog-agent status

# After editing configuration, when reapplying is needed:
sudo systemctl restart datadog-agent
```

Do not use `systemctl` on systems without systemd; choose the service management command appropriate for that platform. [Datadog Agent on Linux](https://docs.datadoghq.com/agent/supported_platforms/linux/)

### 4.2. Execution Steps on a Practice Machine

1. Log in to the right target machine.
2. Check the OS and CPU architecture.
3. Prepare package installation and service management permissions per machine procedure.
4. Retrieve installation instructions from the target organization.
5. Review commands before running, especially destination and credentials.
6. Perform installation and retain output without secrets.
7. Check service status.
8. Check Agent status before moving to the Datadog UI.

Do not use installation commands intended for one distribution family just because the name “Linux” is the same. If managing via a repository or configuration tool, complete the prerequisites for that method; a single package install command does not automatically create the entire connection configuration.

### 4.3. Distinguishing Two Status Layers

A running service indicates that the process is managed by the OS and has not stopped at the time of inspection. Agent status shows internal components, running checks, and related errors.

A process can be running yet fail to send data. Therefore, do not stop verification at the service status.

## 5. Installing on Windows

Fleet Automation provides an installation flow for Windows. You can use the official MSI, run the installer as Administrator, enter the requested information, and complete setup. The default program directory is `%ProgramFiles%\Datadog\Datadog Agent`. The Agent typically runs under `ddagentuser`.

Open PowerShell as Administrator to view status:

```powershell
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" status
```

You can check the `DatadogAgent` service in Services. If a valid `datadog.yaml` already exists, that configuration takes precedence over installer command-line options. [Datadog Agent on Windows](https://docs.datadoghq.com/agent/supported_platforms/windows/)

### 5.1. Verification Workflow on Windows

1. Record the chosen installer and target machine.
2. Complete the installer using the assigned method.
3. Verify whether the service is active.
4. Run the status command using the actual installation path.
5. Cross-check organization, site, and tags in the managed configuration.
6. Confirm the host and new data in Datadog.

If choosing a non-default directory, adjust command paths to match where it is actually installed. An error saying “agent.exe not found” does not prove the software is not installed; it may just be a path mismatch.

### 5.2. Notes on Reinstalling or Repairing

Read the configuration currently in use before deciding to reinstall. If old connection settings are preserved, re-running the installer may not produce the new configuration as expected.

Distinguish between:

- Installer errors.
- Service errors.
- Data source read permission errors.
- Connectivity or authentication errors.
- Filtering errors when viewing data.

Each group has different evidence and remedies; reinstalling is not a universal diagnostic test for all of them.

## 6. Installing on macOS

Select macOS in Fleet Automation and run the generated script. The Agent is installed under `/opt/datadog-agent`; the `_dd-agent` account needs read permissions for any additional sources you want to monitor.

Service lifecycle is managed with `launchctl`:

```bash
sudo launchctl print system/com.datadoghq.agent
sudo datadog-agent status

# When restarting is needed after changes:
sudo launchctl kickstart -k system/com.datadoghq.agent
```

Do not substitute Linux `systemctl` commands for `launchctl`. [Datadog Agent on macOS](https://docs.datadoghq.com/agent/supported_platforms/osx/)

### 6.1. Choosing the Right Architecture

Macs can use different CPU architectures. Select the supported installer for the actual machine rather than inferring from the OS name.

For development machines, note that sleep mode or network disconnections can make data sending intermittent. Data gaps must be evaluated against machine state rather than defaulting to blaming a SaaS outage.

### 6.2. Verifying Additional Source Permissions

When starting to collect logs or monitor a source outside the basic installation scope, verify whether the account running the Agent can read that source.

The fact that a logged-in user can open a file does not prove the Agent has the same permissions. Verification must follow the identity and mechanism actually used by the service.

## 7. Key Configuration Locations

| Platform | Main Configuration | Integration Directory |
|---|---|---|
| Linux | `/etc/datadog-agent/datadog.yaml` | `/etc/datadog-agent/conf.d/` |
| Windows | `%ProgramData%\Datadog\datadog.yaml` | `%ProgramData%\Datadog\conf.d` |
| macOS | `/opt/datadog-agent/etc/datadog.yaml` | `/opt/datadog-agent/etc/conf.d/` |

The main configuration handles host-level settings. Each integration has its own configuration in its corresponding directory, often accompanied by an example file for reference. [Agent Configuration Files](https://docs.datadoghq.com/agent/configuration/agent-configuration-files/)

### 7.1. Configuration Example for Reading Comprehension

The snippet below illustrates the structure usually needed:

```yaml
api_key: "<API_KEY_PROVIDED_BY_SECRET_MECHANISM>"
site: "<ORGANIZATION_SITE>"
tags:
  - env:staging
  - team:learning-platform
```

This is a sample for reading comprehension containing placeholders, so it will not run as-is. Refer to the platform's current configuration format before applying; do not add a duplicate key to a file that already has configuration.

Chosen tags should help identify environment and ownership. Do not put passwords, tokens, personal addresses, or high-cardinality identifiers into host tags.

### 7.2. Managing Changes

Before editing configuration:

1. Identify the actual source of configuration management.
2. Record the intended change.
3. Modify only the necessary options.
4. Validate formatting and apply using the platform mechanism.
5. Verify the running configuration and output data.

If a configuration tool manages the machine, make changes in the assigned management source. Editing directly on the host may only last until the next sync.

## 8. End-to-End Installation Verification

Three layers of evidence are needed:

```mermaid
flowchart LR
    A[Package or program installed] --> B[Service and Agent active]
    B --> C[New data reaches right Datadog]
    C --> D[Host, tags, and scope correct]
```

### 8.1. Verification on the Machine

The CLI has commands like `status`, `version`, and `hostname`. The `status` command provides Agent information and checks; read the error section instead of just confirming the command prints text. More commands can be viewed via `--help`. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/)

Record the version and host identity that the Agent uses. This helps avoid searching for the wrong machine name in Datadog.

Do not assume a user-guessed hostname will match the final identity reported by the Agent.

### 8.2. Verification in Datadog

In the right site and organization:

1. Select a recent time window.
2. Find the host by its confirmed identity.
3. Check for new data, not just historical data.
4. Check environment and team tags.
5. Open a resource view to confirm meaningful signals.

A host appearing in the list without recent data points is not enough to confirm the current sending path works.

### 8.3. Distinguishing Agent Installation from Application Observability

After this step, you have only confirmed that a host collection path works. Logs and traces still require corresponding sources and configuration.

For example:

- To get application logs, you need to identify the log source and collection path.
- To get traces, you need application-appropriate instrumentation and a data export path.
- To get signals from a specific service, you need to configure the corresponding integration.

Do not conclude the entire application is observable just because the CPU chart has data.

## 9. Network Connectivity and Limited Internet Environments

Downloading and installing packages is one connection path; sending telemetry after installation is another. A machine may be able to download the installer yet fail to send data.

Official documentation for limited Internet environments lists repository targets and signing keys for installation, along with proxy options where appropriate. The required list depends on platform and installation method. [Installing on a Server with Limited Internet Connectivity](https://docs.datadoghq.com/agent/guide/installing-the-agent-on-a-server-with-limited-internet-connectivity/)

Recommended diagnostic workflow:

- Identify whether the failure occurs at package download, package installation, startup, or data export.
- Check DNS, proxy, authentication, and network policies at that stage.
- Cross-check required destinations against the actual site and features in use.
- Change only necessary configurations within the assigned network scope.

Do not work around a connectivity error by disabling all network controls or skipping TLS checks without identifying the root cause.

## 10. Common Errors

| Symptom | Hypothesis to Test | Useful Evidence |
|---|---|---|
| Installer fails to complete | Missing permissions, incompatible package, download path blocked | Error messages and installation logs |
| Service does not run | Invalid configuration or startup error | Service status and Agent logs |
| Service runs but no data | Wrong site, authentication, network, or viewing scope | Agent status and destination config |
| Host present but application logs missing | Source unconfigured or missing read permissions | Log pipeline config and read errors |
| Metrics present but no traces | Uninstrumented or missing valid trace export path | Instrumentation config and status |
| Host has wrong environment | Source tags or management config incorrect | Actual values on new data |
| Configuration reverts to old values | Another system manages configuration | Configuration source and sync schedule |
| Agent command not found | Path or installation method differs from expectation | Actual install path and platform docs |

Test one evidence-backed hypothesis at a time. If reinstalling, document the reason for reinstalling and which settings are expected to change to avoid losing track of the original cause.

## 11. Practice on an Assigned Platform

You do not need all three operating systems to complete the practice. Pick your assigned platform; use the other two to compare management approaches.

### Step 1: Record Inputs

Record OS, CPU architecture, intended Agent version, site, organization, environment, and owner. For secrets, record references only.

### Step 2: Install Using the Right Platform Guide

Obtain the command or installer from the official source matching the organization. Read the options before running on the practice machine.

### Step 3: Local Verification

Record service status, version, hostname, and any remaining errors. Do not include secret values or unreviewed full outputs in reports.

### Step 4: Datadog Verification

Confirm new data within a clearly noted time window. Check organization and tags, then save reproducible details.

### Step 5: Evaluate Results

A satisfactory report should include:

| Item | Expected Outcome |
|---|---|
| Software | Installed for the right platform and selected build |
| Service | Running at the time of inspection |
| Agent status | No blocking errors in the basic collection pipeline |
| Destination | Correct site and organization |
| Data | New telemetry from the right host |
| Context | Correct environment and owner |
| Handover | Configuration management source and responsible party documented |
| Limitations | Clearly states which logs, APM, or integrations are not yet deployed |

### Step 6: Document Maintenance Plan

Identify who manages upgrades, key rotation, and decommissioning when a host stops running. If the practice machine will be retired, record how to hand over or terminate collection per assigned procedures.

Do not leave a test installation running indefinitely simply because the lab exercise has ended.

## 12. Knowledge Self-Check

1. What three pieces of evidence are needed to confirm a successful Agent installation?
2. Why check both the operating system and CPU architecture?
3. What roles do the API key and site serve in configuration?
4. How does service status differ from internal Agent status?
5. How do Linux systemd and macOS service management mechanisms differ?
6. If Windows uses a non-default install path, what action needs adjustment?
7. Why does historical data not prove the current source is sending successfully?
8. Does installing the Agent automatically ensure application logs and APM are working?
9. When configuration gets overwritten, what must you identify before editing again?
10. What evidence should an installation report include, and what information should it avoid?

The outcome of this lesson is a host with a verified telemetry path, along with an understanding of how to manage the Agent on each platform. From that foundation, you can add integrations, logs, and traces according to subsequent observability goals.