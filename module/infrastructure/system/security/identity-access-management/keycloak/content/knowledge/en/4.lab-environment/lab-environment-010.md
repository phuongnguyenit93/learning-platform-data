# Cleaning Up the Environment and Handling Test Data

A Keycloak lab exercise can leave behind much more than a single container: test users, client secrets, SSO sessions, accounts at external IdPs, realm exports, emails containing action links, and logs with personal data. Stopping a process only ends server execution; it does not automatically clean up all of these traces.

This lesson belongs to the **Lab Environment** chapter and outlines a clearly scoped cleanup workflow that preserves what is needed for study or reproduction while removing unneeded data. The principles apply to shared identity platforms, independent of the language or framework of integrated applications.

## 1. Expected outcomes

Upon completion, learners will be able to:

- Inventory resources and data generated during a lab run.
- Choose among keeping the environment, selective cleanup, resetting a realm, or tearing down a dedicated lab entirely.
- Distinguish stopping usage, revoking access, and deleting data.
- Verify the right server, realm, container, volume, or namespace before deleting anything.
- Clean up test data via supported UIs and APIs without arbitrarily editing DB tables directly.
- Handle secrets, sessions, logs, exports, and backups according to their distinct lifecycles.
- Verify that out-of-scope resources remain operational and test data does not unexpectedly reappear.

The goal is not to delete the most things or delete fastest. The goal is reaching the chosen end state with a known impact scope.

## 2. Determine the target end state

Before taking action, select a concrete goal:

| Goal | Keep | Clean up or revoke |
|---|---|---|
| Pause to resume studying | Needed realms, data, and configuration | Unneeded sessions, temporary secrets, and clutter |
| Selective cleanup of one run | Shared infrastructure and config | Users/clients/resources belonging to the identified run |
| Reset lab realm | Infrastructure and clean config template | State of the lab realm per the reset plan |
| End a dedicated lab | Minimal secret-free evidence | Unused workloads, data, and dedicated resources |

A decision such as "delete the volume" may be right when ending a dedicated lab, yet wrong when only pausing. Similarly, deleting an entire realm is inappropriate if multiple people share one practice realm.

Name the scope explicitly:

```text
Environment: personal local lab
Keycloak URL: http://localhost:8080
Realm: acme-lab
Practice run: run-2026-11-30-a
Container: keycloak-cleanup-lab
Volume: keycloak-cleanup-lab-data
Shared resources: shared DB or IdP if any
```

Example names do not automatically prove ownership. Cross-check against created configurations and active users.

## 3. What data may still remain?

### 3.1. Inside Keycloak

- Test users, profiles, and custom attributes.
- Credentials such as password hashes, enrolled OTP, or WebAuthn keys.
- Links to identities at external providers.
- Clients, client secrets, service accounts, and role mappings.
- Groups, roles, client scopes, and mappers created for the lab.
- Regular sessions, offline sessions, or related state depending on configuration.
- Login events, admin events, and event collection settings.

Not every resource with "test" in its name is safe to delete. A client named `test-runner` could be shared infrastructure for the whole team.

### 3.2. Outside Keycloak

| Storage location | Remaining artifacts |
|---|---|
| Business applications | Learner profiles, study progress, and local sessions |
| Browsers | Cookies, local storage, or test profile data |
| CLI/HTTP tools | Saved tokens, request history, authentication config files |
| Container runtime | Stopped containers, volumes, environment metadata, and images |
| Kubernetes/cloud | Secrets, PVC/PVs, snapshots, DBs, or out-of-namespace resources |
| External IdPs | Clients registered for brokering, consent, and provider sessions |
| SMTP or lab mailboxes | Verification emails, password resets, or action links |
| Logs and monitoring | Usernames, emails, IPs, and request details |
| Local files | Realm exports, sample responses, screenshots, and HARs |
| Backups | Earlier copies still holding data deleted from the live system |

An action in the Admin Console does not automatically delete data in a learning app or a real account at an external IdP. Conversely, deleting a user in an application does not automatically revoke sessions and credentials in Keycloak.

## 4. Design lab data to be easy to clean from the start

Cleanup is far more accurate when resources carry identifying markers at creation time:

```text
Dedicated realm name: acme-lab
Dedicated user prefix: lab-run-a-user-...
Dedicated client: learning-web-run-a
Marker attribute if supported by config: labRunId=run-2026-11-30-a
Infrastructure label: purpose=keycloak-lab
Owner or responsible team label
Planned end-of-use date
```

Markers help locate candidates for review; they do not by themselves grant deletion authority. A user might be mislabeled with a marker, and a prefix could match unrelated resources.

Prefer synthetic data over copying real employee lists into a lab. If email addresses are needed to test UI flows, use sandbox-designed data and avoid sending emails to unintended real inboxes.

Never reuse production secrets for convenience. A lab may be screenshotted, exported, or recreated frequently; using real credentials multiplies the locations that must be remediated later.

## 5. A verifiable cleanup workflow

```mermaid
flowchart TD
    A[Choose end state] --> I[Inventory and identify scope]
    I --> R[Assess dependencies and data to keep]
    R --> Q[Stop sources generating new data]
    Q --> T[Revoke temporary sessions and credentials]
    T --> D[Clean up resources from specific list]
    D --> O[Handle files, logs, backups, and external systems]
    O --> V[Verify after cleanup]
    V --> C[Record secret-free results]
```

If working in a shared environment, get owner agreement on the impact scope before deleting resources. Holding administrative privileges does not mean every visible resource belongs to your lab exercise.

Every cleanup step should have three facts: exact target object, reason it is in scope, and expected outcome. If those three facts are not established, keep inventorying instead of running broad deletion commands.

## 6. Step 1 — Stop sources that recreate data

Before deleting users or clients, check if anything will recreate them:

- Scheduled seed scripts or CI pipelines.
- Realm import files loaded at startup per configuration.
- Operators, GitOps, or configuration tools enforcing desired state.
- User federation or identity brokers with just-in-time provisioning rules on login.
- Automated tests continuously creating new users or sessions.

For example, a user deleted and then reappearing after an IdP login may be the expected behavior of a provisioning policy, not a failed deletion.

Stop or adjust only the source belonging to your lab run within your authority. Do not disable enterprise-wide synchronization just to clean up a small group of lab users.

If a resource is managed by a controller, edit the declarative source or higher-level resource owned by the controller per procedure. Deleting only child resources can cause the controller to recreate them immediately.

## 7. Step 2 — Inventory and finalize the impact list

### 7.1. Verify the right server and realm

In the Admin Console, confirm hostname, environment, and realm. With an API tool, verify server configuration, realm, and authenticated principal before every cleanup pass.

A review table can include:

| Type | Exact identifier | Lab indicator | Dependencies to preserve | Action |
|---|---|---|---|---|
| User | Internal ID and username | Belongs to recorded run | Related application data | Delete or keep |
| Client | UUID and `client_id` | Registered specifically for lesson | Shared client scopes/groups | Delete or revoke secret |
| Group/role | ID and name | Created specifically by lab | Other users or composites using it | Review before deleting |
| Realm | Realm name | Dedicated lab realm | Other users and external integrations | Keep or reset as planned |

Do not confuse `client_id` with the client UUID in the Admin REST API. Do not confuse username with user ID. When the same name appears across multiple realms, always include the realm in the identifying key.

### 7.2. Search to inventory, never pipe straight into deletion

You can use name filters or markers to find candidates. Then inspect individual records or build a reviewed ID list. If results are paginated, iterate through all pages per the API; the first page does not represent the entire dataset.

Avoid workflows like:

```text
Find all users containing "lab" -> immediately delete every match
```

A verifiable workflow is:

```text
Find candidates -> cross-check realm/ID/marker/owner -> lock list -> delete by ID -> read back
```

Never make an email domain the sole deletion criterion, especially domains with real users.

## 8. Step 3 — Revoke access before removing data

Stopping a container, disabling a user, logging out, and deleting a user are distinct operations.

| Action | Objective | What not to infer |
|---|---|---|
| Stop workload | Halt request-handling process | All data has been deleted |
| Disable user/client | Block certain new activities per policy | All tokens and sessions everywhere disappear immediately |
| Terminate session | Close managed session state | App sessions outside Keycloak are always deleted simultaneously |
| Revoke credential | Prevent further use of that credential | All already-issued token copies vanish automatically |
| Delete resource | Remove object from target system | Copies in logs/backups/external systems were cleaned |

### 8.1. Test users and sessions

During selective cleanup, inspect and terminate sessions for the exact test user using supported capabilities. If the lab used offline tokens, evaluate offline sessions separately per configuration and procedure.

Clients may hold local sessions; external IdPs may also keep their own sessions. Check each party rather than just clearing cookies in one browser tab. Keycloak can notify clients of logout via configured mechanisms, though final effectiveness still depends on client integration. [Keycloak session and logout management](https://www.keycloak.org/docs/latest/server_admin/).

An API verifying JWTs locally may continue accepting still-valid access tokens per policy. Do not use a single logout action to claim already-issued tokens are unusable everywhere.

### 8.2. Lab credentials

Review temporary credentials:

- Bootstrap or recovery users.
- Client secrets of test applications.
- Service accounts used by scripts.
- Broker registration credentials at external IdPs.
- SMTP or API credentials provisioned specifically for the lab.

If a credential ever appeared in logs, screenshots, or repositories, deleting the leaking file is not enough. Revoke or rotate the credential at its authoritative source, then handle copies within the appropriate scope.

Never rotate a shared secret without assessing other applications. If a lab shared credentials from the start, cleanup requires coordinating with dependent parties.

## 9. Step 4 — Clean up data inside Keycloak

### 9.1. Selective cleanup of test users

For small counts, the Admin Console lets operators confirm each user before deletion. For automation, use the supported Admin REST API with a reviewed list of IDs.

Illustrative message to understand the target object, not a bulk-run command:

```http
DELETE /admin/realms/acme-lab/users/<confirmed-user-id> HTTP/1.1
Host: sso-lab.example.com
Authorization: Bearer <appropriately-scoped-admin-token>
```

The API uses the realm name in `{realm}` and the user ID in `{user-id}`. A `204` response indicates success per the endpoint contract, though state should still be re-read and related systems checked. [Keycloak user deletion API](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

Never put real tokens into documentation. Never modify user or credential tables directly with SQL to bypass server-managed relationships.

If a user originated from a federated source, understand account lifecycle ownership and write capabilities of the configuration before deleting. Data might be re-imported or the action might affect the external source depending on design; do not guess from a single user row in the console.

### 9.2. Clients, roles, groups, and mappers

After users, review lab-specific objects. A sensible order is identifying clients and dependent configurations, removing custom associations, and then deleting resources no longer needed.

Do not delete shared roles or groups simply because the exercise assigned them to a test user. Nor delete system-created built-in clients or configurations without understanding their function.

For a client retained for continued study, revoking the old credential and restoring configuration to the defined template may suffice. If a client is deleted and recreated, its UUID or other relationships may change; external tools must be updated accordingly.

### 9.3. Dedicated lab realm

Deleting a realm is a broad operation: accounts, clients, and configurations in that realm are no longer a small set of resources you can selectively preserve at will.

Choose this option only when the realm belongs completely to a finished lab, dependencies have been checked, and data worth keeping has been handled. Never delete `master` or a shared realm just for a "quick cleanup."

If you need to reset to re-learn, prepare a clean configuration template and plan how to generate fresh synthetic data. Recreating a realm with the same name may preserve the issuer URL string, but does not guarantee signing keys, user IDs, and prior state remain identical. Applications and key caches must be accounted for in the reset plan.

## 10. Step 5 — Clean up containers and volumes by scope

### 10.1. Stopping a container differs from deleting data

A container may be stopped while retaining its filesystem and environment configuration. Volumes can survive after the container is removed. If the DB is external, removing the Keycloak container does not remove that DB.

Inventory the exact lab resources, avoiding printing full configs that might contain secrets:

```powershell
docker ps --all --filter name=keycloak-cleanup-lab

docker inspect --format '{{.Name}} {{json .Mounts}}' keycloak-cleanup-lab

docker volume inspect --format '{{.Name}} {{json .Labels}}' keycloak-cleanup-lab-data
```

Name filters can match multiple results. Cross-check exact names, IDs, mounts, and labels against the lab inventory before making changes.

### 10.2. Remove the container only when ending the workload

After confirming the exact container belongs to the lab, is no longer in use, and data to keep has been handled:

```powershell
docker stop keycloak-cleanup-lab
docker rm keycloak-cleanup-lab
```

Never feed the list of all containers on the machine into a removal command. If the runtime reports an error, stop and read the error rather than immediately adding force flags.

### 10.3. Volumes require an explicit decision

Before removing a volume, check whether any containers still reference it:

```powershell
docker ps --all --filter volume=keycloak-cleanup-lab-data
```

Once you have verified the exact volume, confirmed no dependencies remain, and intend to discard this lab's data:

```powershell
docker volume rm keycloak-cleanup-lab-data
```

Docker will not delete a volume currently used by a container. An "in use" message is a reason to inspect dependencies, not a reason to blindly delete unfamiliar containers. [`docker volume rm` reference](https://docs.docker.com/reference/cli/docker/volume/rm/).

Never run `docker system prune --volumes` to clean up a single lesson on a machine with multiple projects. A machine-wide prune has an entirely different scope than the lab resource inventory.

If using bind mounts, the data is a directory on the host. Do not treat it like a Docker named volume or delete unverified host paths. When cleaning host files, verify the absolute path lies inside the exact lab directory; never concatenate path strings from untrusted input and delete recursively.

## 11. Kubernetes: workloads, namespaces, and storage have different lifecycles

Check the exact context before inspecting or modifying resources:

```powershell
kubectl config current-context
kubectl --context=<LAB_CONTEXT> --namespace=iam-lab get deploy,pod,svc,ingress,pvc
kubectl --context=<LAB_CONTEXT> get namespace iam-lab --show-labels
```

Replace `<LAB_CONTEXT>` with the confirmed context. Do not rely on the terminal's current default namespace when a machine has both lab and production clusters.

Points requiring separate decisions:

- Workloads managed by Operators/GitOps must be cleaned up through their managing source.
- Deleting a Pod may cause a controller to create a new Pod; that is not how you tear down the entire lab.
- Namespaces may hold resources belonging to multiple people; never delete shared namespaces.
- DBs outside the cluster or outside the namespace are not automatically deleted with the workload.
- Secrets, PVCs, snapshots, and cloud resources require an explicit disposition list.

A PersistentVolume's reclaim policy partly determines behavior when a PVC is deleted. With `Delete`, underlying storage resources may be deleted as supported; with `Retain`, data and resources may still require manual handling. Check the StorageClass, PV, and provider rather than assuming deleting a namespace always preserves or always deletes data. [Kubernetes persistent volume lifecycle](https://kubernetes.io/docs/concepts/storage/persistent-volumes/).

Do not strip finalizers or force-delete to make a "Terminating" status disappear before understanding what the cleanup process is waiting for. Bypassing safeguards can leave orphaned resources outside the cluster or cause unintended data loss.

## 12. Step 6 — Handle files, logs, exports, and backups

### 12.1. Classify before keeping

| Data type | Handling decision to make |
|---|---|
| Sanitized configuration templates | May be kept to reproduce the lab |
| Synthetic user data | Keep if a clear learning purpose remains; otherwise clean up |
| Exports with credentials or personal info | Inspect contents, restrict access, and handle per policy |
| HARs or request traces | Redact cookies, tokens, and identifying data before saving/sharing |
| Operational logs | Retain per defined purpose and retention period |
| DB backups | Have dedicated owners, retention periods, and access scopes |
| OTP seeds, passwords, or temporary secrets | Revoke/rotate at source if needed and purge obsolete copies |

Do not assume a realm export is harmless merely because it has a `.json` extension. Contents vary by tool, export method, and options; inspect before putting into a repository.

Cleaning up an environment does not mean deleting all event logs to hide audit trails. If logs are required for auditing or investigation, retain them under authorized procedures with appropriate data minimization. Never set arbitrary retention periods across all data types.

### 12.2. Deleted files do not guarantee all copies are gone

A sample response may have been synced to a cloud drive, committed to Git, sent in chat, or captured in snapshots. Deleting a local file only removes one copy.

If a secret was exposed, prioritize invalidating the live value. Deleting files or rewriting shared history does not make a copied secret safe again.

Do not promise "guaranteed absolute erasure" from a standard file deletion command alone. Whether copies persist depends on storage systems, syncing, snapshots, and backups.

### 12.3. Backups containing test data

If test data entered backups, note the backup copies and retention schedules per policy. During a restore, there is a risk that test users or old secrets reappear.

A recovery procedure may need a step cross-checking against a revocation list so accounts or credentials no longer permitted are not accidentally reactivated. Do not merely verify a technically successful restore and put all old data straight back into service.

## 13. Step 7 — Clean up integrated systems

### 13.1. Business applications

Delete or handle test learning data in the systems that own it. Deleting a Keycloak user does not automatically erase submissions, progress records, or linked rows in an application's DB.

If an application links accounts by `(issuer, subject)`, a recreated account may have a new subject. Do not reassign old data to a new user solely based on a matching email while bypassing data-ownership rules.

### 13.2. External IdPs and brokers

If the lab registered a dedicated client at an external IdP, revoke or delete that exact registration when finished. If a shared registration was used, coordinate to clean up only the lab portion without breaking other users.

Review consent grants, provider sessions, and stored external tokens per configuration. Removing a broker link in Keycloak does not mean deleting the user's real account at the provider; nor should deleting real accounts be required to clean up a lesson.

### 13.3. Mailboxes and practice tools

Clean up lab emails containing action links within the sandbox mailbox scope. Clean dedicated browser profiles, request collections, and admin tool token caches if no longer used.

Do not wipe all browser profiles or every CLI credential on the machine when only one environment needs cleanup. Verify the exact profile or configuration file dedicated to the lab.

## 14. Post-cleanup verification

After cleaning up, verify both what disappeared and what must remain.

| Verification | Expected outcome |
|---|---|
| Run-scoped user/client lists | Selected IDs are gone or in their planned retained state |
| Fresh sign-in with revoked accounts | Cannot establish access contrary to cleanup goals |
| App and provider sessions | Handled within committed scope |
| Temporary credentials | No longer permitted at authoritative sources |
| Dedicated containers/workloads | Exact target objects stopped or removed |
| Volumes/DB | Kept or removed per explicit decision, not inferred from container |
| Shared resources | Continue operating normally |
| After restart or next seed cycle | Cleaned data does not reappear unexpectedly |
| Related files and copies | Have clear disposition status and owners |

If an error occurs, report partial state accurately. For instance, "workload stopped, volume retained pending data verification" is more accurate than "cleanup complete" when data has not yet been classified.

Do not rely on a drop in user count as sole proof. You might have deleted the wrong users while leaving the test users behind; verifying by ID and scope catches that mistake.

## 15. Practice exercise: closing out a lab run

Use a dedicated lab and synthetic data authorized for cleanup:

1. Record the goal: preserve environment or tear down completely.
2. List users, clients, sessions, credentials, and infrastructure resources from one run.
3. Check seed/import/controller sources to prevent recreation.
4. Identify data to retain and sanitize any retained artifacts.
5. Revoke test access per policy.
6. Delete Keycloak resources from the concrete list.
7. Clean up workloads, storage, and external integrations per separate decisions.
8. Verify cleaned resources and shared resources that must remain.
9. Document remaining items along with rationale and responsible owner.

Secret-free report template:

```text
Environment and realm:
Practice run:
End-state goal:
Confirmed resource scope:
Retained data and storage location:
Revoked accounts/credentials:
Deleted resources:
Remaining volumes/DB/snapshots:
External integrations handled:
Post-cleanup verification:
Remaining items and responsible owner:
```

## 16. Self-check questions

1. Why does stopping a Keycloak container not mean test data has been deleted?
2. What does a `labRunId` marker help with, and why does it not itself grant authority to delete a resource?
3. Why should you not pipe user search results directly into a bulk delete command?
4. From what sources can a deleted user reappear?
5. How does terminating a Keycloak session differ from clearing an application session and an IdP session?
6. Why must you check the reclaim policy before deleting a PVC or namespace?
7. If a client secret was committed, what else is needed besides deleting the file?
8. Why must backups be considered in cleanup and recovery plans?
9. After recreating a realm with the same name, which identifiers or cryptographic materials should not be assumed to remain identical?

A practice run ends cleanly only when access, data, and resources all have verified states. A solid cleanup workflow lets the next study session start from a well-understood environment while preventing leftover credentials or out-of-scope data.