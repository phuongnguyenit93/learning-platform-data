# Admin CLI and Task Automation

## 1. Admin CLI Is an Administrative HTTP Client, Not a Permission Bypass

Keycloak provides the Admin CLI, typically invoked via `kcadm.sh` on POSIX-compatible shells or `kcadm.bat` on Windows. The tool helps authenticate, obtain tokens, and execute administrative operations without writing every HTTP request manually.

The CLI remains subject to Keycloak permission checks. A command executed on the server host does not automatically possess administrative rights if the authenticating identity has not been granted corresponding permissions.

Admin CLI can be used to:

- Read configurations and check status.
- Create or update users, clients, roles, and groups per task.
- Perform repeatable administrative changes.
- Integrate into jobs or pipelines when identity, scope, and error controls are in place.

Good automation is not merely replacing clicks with a sequence of commands. It must know which resources belong to the job's management scope, what the desired state is, and how to handle partial completion.

## 2. Choose the Right Tool and Version

Admin CLI typically resides in the `bin` directory of the Keycloak distribution. Invocation paths:

```text
bin/kcadm.sh
bin\kcadm.bat
```

Use a tool version verified compatible with the server. When upgrading Keycloak, re-verify commands, JSON representations, and behaviors that automation relies on.

Do not assume every flag found in an online example exists in your running version. Check the help output of the exact binary, for example:

```bash
./bin/kcadm.sh help
./bin/kcadm.sh get --help
```

Subsequent examples use Bash-style shell syntax and `kcadm.sh`. On Windows, use `kcadm.bat` with the quoting rules of your actual shell; do not copy quote-escaping rules verbatim across shells.

For complex JSON, passing a validated UTF-8 file is usually clearer than chaining many heavily escaped parameters.

## 3. Separate Authentication Realm from Target Realm

A CLI session involves two contexts to distinguish:

| Context | Meaning |
| --- | --- |
| Authentication realm | Where the administrative identity requests tokens |
| Target realm | Realm that the command reads or modifies |

For example, a service account in the `training` realm may only administer resources inside `training`. An identity in `master` can administer other realms if granted appropriate permissions.

Do not assume logging into `master` automatically grants all permissions, or that every identity in a regular realm is an admin of that realm.

In scripts, specify the target realm explicitly with the appropriate option such as `-r training` on each operation. Do not rely on defaults or leftover context from a prior run.

```text
Server: https://sso.example.com
Authentication realm: training
Target realm: training
Execution identity: realm-automation
```

A production job should verify that both server and realm lie within an allowed target set before writing. Sharing a realm name across two environments does not make them the same system.

## 4. Choosing Identities for Manual Operations and Automation

### Personal Identities for Interactive Work

The CLI can support authenticating with an administrative account according to the tool's mechanisms and realm configuration. Example interactive login syntax:

```bash
./bin/kcadm.sh config credentials \
  --server 'https://sso.example.com' \
  --realm training \
  --client admin-cli \
  --user operator
```

Password entry, additional factors, and actual grants must align with the version and policies. Do not assume the CLI username/password flow is equivalent to every browser login step or works with all combinations of MFA and required actions.

If the mechanism conflicts with policy, choose a supported flow or method. Never disable administrator authentication controls just to make a CLI command run.

### Service Accounts for Machine Tasks

Automation should use a dedicated client and service account for the task with least privilege. Never store a system-wide admin password in pipelines.

Illustrative syntax for a client authenticating with a secret:

```bash
./bin/kcadm.sh config credentials \
  --server 'https://sso.example.com' \
  --realm training \
  --client realm-automation \
  --secret '<injected-client-secret>' \
  --config '/run/keycloak-admin-job/kcadm.config'
```

This illustrates command structure, not guidance to hardcode real secrets into scripts. Values passed via `--secret` can appear in process argument lists or runner logs. Switching a literal to a shell variable does not automatically eliminate this risk.

Use credential-supply mechanisms supported by the tool version and environment alongside isolated runners and proper secret management. If the CLI's credential-passing options do not meet requirements, consider an Admin REST client with better-suited authentication and secret delivery channels.

The service account also needs proper administrative roles and role scope mappings. Obtaining a token does not prove administrative commands will be permitted.

## 5. CLI Configuration Files Contain Sensitive Data

The CLI can persist server, realm, and token data for subsequent commands in a configuration file. Treat that file as authentication material, not a harmless configuration file to commit to a repository.

For automation:

1. Create a working directory with restricted access permissions.
2. Use a separate config file per run or identity as designed.
3. Specify `--config` explicitly to avoid accidentally using someone else's data.
4. Do not share the same file across concurrent jobs that could overwrite each other's tokens.
5. Do not export the file into artifacts or logs.
6. Clean up authentication material on completion per policy and storage type.

Example variables containing no secret values:

```bash
KCADM='./bin/kcadm.sh'
CLI_CONFIG='/run/keycloak-admin-job/kcadm.config'
TARGET_REALM='training'
```

The `/run/keycloak-admin-job` directory in the example must be prepared with appropriate permissions. Do not assume placing a file in a temp path automatically makes it private.

Disable shell tracing and verify how the CI system records command lines, environment variables, standard output, and standard error.

## 6. Reading Resources and Understanding ID Types

Example finding a user by username:

```bash
"$KCADM" get users \
  -r "$TARGET_REALM" \
  -q username=cli-demo-user \
  -q exact=true \
  --fields id,username,enabled \
  --config "$CLI_CONFIG"
```

Do not grab the first element and update immediately. Verify the result contains exactly one object per contract, matches the normalized username, and falls within the job's management scope.

Example finding a client:

```bash
"$KCADM" get clients \
  -r "$TARGET_REALM" \
  -q clientId=sample-web \
  --fields id,clientId \
  --config "$CLI_CONFIG"
```

The `clientId` used by applications and the internal `id` used in many administrative paths are two distinct values.

```text
clientId: sample-web
internal id: an identifier of the client resource
```

Commands operating on `clients/<id>` paths typically require the internal ID. Do not pass `clientId` there merely because both values are strings.

Similarly, username and user ID are not interchangeable. After resolving the right resource, keep the ID explicit in processing context and re-verify when needed.

## 7. Creating Resources with Intentional JSON

A representation for a test user might be:

```json
{
  "username": "cli-demo-user",
  "enabled": true,
  "firstName": "Demo",
  "attributes": {
    "automation-owner": ["identity-sync"]
  }
}
```

Assuming that data is saved in the job's `desired-user.json`, the creation command can be:

```bash
"$KCADM" create users \
  -r "$TARGET_REALM" \
  -f desired-user.json \
  -i \
  --config "$CLI_CONFIG"
```

An option returning the ID provides structured data for automation rather than parsing a success message sentence. Verify the exact behavior of your tool version.

The sample file contains no password. If a task must handle credentials, use a dedicated protected workflow; never stuff real secrets into a JSON file that will be committed or uploaded as an artifact.

The `automation-owner` attribute is just a tagging example. It does not prove ownership if users can edit that attribute themselves. A separate governance registry or protection configuration for that data source may be required.

Never take arbitrary JSON from an untrusted source and pass it straight to the CLI using an administrative identity. Accept only fields, values, and resource types within the job's contract.

## 8. Updates, Role Mappings, and Destructive Operations

Example updating one field of a properly resolved user:

```bash
"$KCADM" update "users/$USER_ID" \
  -r "$TARGET_REALM" \
  -s firstName=Demo \
  --config "$CLI_CONFIG"
```

`USER_ID` must come from a verified resolution step, not arbitrary caller input.

Do not assume the `update` command is an atomic HTTP PATCH changing only the specified field across all endpoints. The CLI may perform a read-and-merge before sending the update depending on command, options, and version. Understand actual requests and overwrite risks when multiple actors manage a resource.

Example assigning a business client role using supported syntax:

```bash
"$KCADM" add-roles \
  -r "$TARGET_REALM" \
  --uusername cli-demo-user \
  --cclientid sample-api \
  --rolename reader \
  --config "$CLI_CONFIG"
```

Distinguish business roles of `sample-api` from Keycloak administrative roles. Inspect effective composites and inherited permissions if the job manages role mappings.

For deletion, disabling, or changing credentials, enforce stricter checks: target realm, ID, job management scope, impact on shared accounts, and current state. Never use fuzzy search results to delete resources.

Never treat a resource's absence from an input file as automatic grounds to delete it. Management authority and the meaning of missing records must be defined beforehand.

## 9. Idempotency: Re-Running Without Creating Unintended Resources or Privileges

A script containing only `create` commands typically fails or produces unpredictable behavior when re-run. Automation should follow a state reconciliation loop:

```text
Read desired state
Read observed state
Identify exact object and job management authority
Compute diff on job-owned fields
Plan changes
Apply necessary changes
Read back and confirm state
```

Example creating a user by username:

- No matching object: create if permitted by contract.
- Exact object within management scope: update only job-owned fields.
- Duplicate-named object where management authority is undetermined: stop and report conflict.
- Multiple results or inconsistent data: do not pick an object at random.

If `create` returns a conflict, read back and identify the cause. Do not automatically delete an existing object and recreate it just to let the script proceed.

Deleting and recreating can change IDs and break external links, memberships, tokens, or configurations in other systems. It is not equivalent to an update.

## 10. Dry Run Is the Automation Layer's Responsibility

Do not assume the Admin CLI has a universal dry-run flag for all operations. If pre-apply review is needed, the automation must provide a planning mode that sends no write commands.

A plan might include:

```text
Target: training / user cli-demo-user
Observed: firstName = Old
Desired:  firstName = Demo
Action:   update job-managed field
```

Do not include tokens, secrets, or credential contents in diffs. For sensitive changes, describe the change type and a secret version reference rather than the actual value.

Dry run also does not guarantee state remains unchanged until apply time. Before writing, re-check required preconditions and detect concurrent modifications.

Keep field ownership boundaries crisp. A profile-sync job should not overwrite roles or configurations managed by another team merely because it read a full representation.

## 11. Pagination and Data Changing During Scans

User or resource lists can be paginated. Do not assume a single response contains all data.

Example:

```bash
"$KCADM" get users \
  -r "$TARGET_REALM" \
  -q first=0 \
  -q max=100 \
  --fields id,username,enabled \
  --config "$CLI_CONFIG"
```

A job scanning multiple pages needs clear termination conditions, load limits, and error handling. Count records using structured data, not JSON text lines.

Offset pagination does not automatically produce a consistent snapshot when users are concurrently created or deleted. Duplicates or skipped items can occur across pages. Depending on requirements, use checkpoints, ID deduplication, re-reconciliation runs, or suitable operational windows.

Do not increase page size indefinitely just to avoid writing a loop. Account for server limits, user federation, and environment load.

In particular, never perform bulk deletions based on an incomplete scan by concluding unseen objects vanished from the source.

## 12. Error Handling by Operation Semantics

| Signal | Handling direction |
| --- | --- |
| Non-zero exit code or invalid output data | Halt dependent steps; do not mark successful |
| `401` or authentication errors | Inspect token, client, and authentication mechanism; recover within limits |
| `403` | Inspect identity permissions and target realm; do not retry by arbitrarily adding broad permissions |
| `404` | Verify ID, realm, and resource lifecycle; do not assume all cases are ignorable |
| `409` | Read back, identify duplicate or concurrent change, and reconcile |
| `429` | Respect rate limits and appropriate guidance; reduce load |
| `5xx` or timeout | May retry within bounds if semantics and state permit |

Do not check only a phrase in standard output. Capture exit codes and parse responses or errors as supported by the tool.

Retries must have maximum attempt counts, total time caps, appropriate backoff, and stop conditions. Definitive configuration errors must never retry indefinitely.

For creation or side-effecting tasks, timeouts can occur after Keycloak has already processed the request. Before resending, reconcile state using reliable business keys and IDs per design. Do not assume POST is idempotent merely because it is invoked via CLI.

If credential recovery is needed, do not implement "re-login on every error", which causes loops and spikes load on the token endpoint.

## 13. Multi-Step Changes Are Not Automatically a Transaction

A task may involve:

```text
Create user
Add to group
Assign role
Send next workflow step
```

If step three fails, the first two steps may already exist. A sequence of CLI commands does not automatically provide atomic rollback.

You must design:

- Per-step state and necessary checkpoints.
- How re-runs resume from observed state.
- Which steps can be safely compensated.
- Which steps must halt for manual intervention.
- How partial outcomes are reported.

Do not delete the user as a default rollback if other systems may have linked to the user or activity occurred after creation. Compensation is itself an operation with permissions and side effects.

Report success only after reading back or verifying the final state per contract. The exit code of the final step does not represent the entire job if earlier steps were skipped or masked errors.

## 14. Testing Automation Before Broad Rollout

| Test case | Expected result |
| --- | --- |
| Run against empty state | Creates exact in-contract resources |
| Second run with identical input | Creates no duplicates or unnecessary changes |
| Duplicate-named object outside management authority | Reports conflict; does not hijack or delete |
| Wrong server or target realm | Stops before any write operation |
| Read-only identity attempts write | Denied with no side effects |
| Invalid secret or token | Clear stop point and explicit error |
| Multi-page dataset | Scans exact scope; does not treat first page as complete |
| Job halts mid-steps | Re-run reconciles partial state accurately |
| Two jobs touch same resource concurrently | Contention detected or handled per design |
| Timeout after create | No duplicate object created by blind retry |
| Role or schema changes after upgrade | Re-tested; compatibility not assumed |
| Config file or logs collected | No authentication data leaked into artifacts |

Use test resources and permission profiles close to production operations. Running all tests as a full-privilege admin hides missing or excessive permissions of the real automation identity.

## 15. Auditing and Single-Run Output

A job report should include:

```text
Run ID
Tool version and automation configuration
Target server and realm
Executing identity (without logging tokens or secrets)
Counts of objects read, created, updated, skipped, and failed
Verified changes
Incomplete steps or items needing follow-up
Correlation ID or timestamps for event matching
```

Admin Events in Keycloak help confirm operations were recorded. However, do not assume all reads carry the same audit coverage. The job should keep its own appropriate trail with minimal data and controlled access.

If automation is requested by a human, recording both the initiating actor and executing service account may be required. Never rely on a self-reported `requestedBy` from an untrusted source as sole proof.

Admin CLI helps standardize administrative operations when paired with a disciplined automation layer: narrow identities, clear targets, structured data, state reconciliation, bounded retries, and outcome verification. The tool's value lies in repeating verified behavior reliably, not simply executing consecutive commands.