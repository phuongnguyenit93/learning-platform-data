# Updating Registration Information with cf update-service-broker

## 1. Role of Service Broker Registration Information

Cloud Foundry stores registration information for each service broker so Cloud Controller knows how to connect to the broker. This information typically includes the registration name, the broker endpoint URL, and the username and password used for platform-to-broker communication.

When deploying a new broker, an administrator registers it using `cf create-service-broker`. During operations, the URL or credentials may change due to environment migration, domain changes, deploying a new endpoint, password rotation, or security incident response. The `cf update-service-broker` command updates the existing registration without creating another broker registration.

In the `SPRING_CLOUD_SERVICE_BROKER` module, Spring Cloud Open Service Broker exposes the OSB API endpoints; Cloud Foundry stores the address and credentials to call those endpoints. Therefore, updating a registration is an important control-plane operation: if the URL or credentials do not match the broker configuration, the platform may fail to read the catalog or execute subsequent provisioning, binding, and deprovisioning operations.

`cf update-service-broker` changes the connection configuration Cloud Foundry uses for the broker. This command does not modify broker code, does not replace secret configuration inside the application, and does not directly alter resources of existing service instances.

## 2. Command Syntax

Common Cloud Foundry CLI syntax:

```bash
cf update-service-broker SERVICE_BROKER_NAME USERNAME PASSWORD URL
```

| Parameter | Meaning |
|---|---|
| `SERVICE_BROKER_NAME` | Existing broker registration name in Cloud Foundry. |
| `USERNAME` | Username Cloud Controller uses when authenticating with the broker. |
| `PASSWORD` | Password corresponding to the username. |
| `URL` | Base URL of the service broker that Cloud Controller will call. |

Example:

```bash
cf update-service-broker orders-broker broker-client '<new-password>' https://broker.example.com
```

The command above updates the registration named `orders-broker` with the supplied username, password, and URL. Replace illustrative values with accurate environment details. Do not use placeholder strings in production.

The command requires the broker name to already exist. If the name has not been registered, check with `cf service-brokers` and determine whether a new broker needs to be created with `cf create-service-broker`. Do not rename a broker by guessing parameters to the update command; use the proper registration management operations supported by the CLI and platform administrative privileges.

## 3. Preparing Before Updating

Before running the command, verify the Cloud Foundry foundation and organization/space context of your CLI session. Targeting the wrong foundation can mistakenly update a broker registration in another environment.

Verify the target:

```bash
cf api https://api.sys.example.com
cf target
cf service-brokers
```

`cf service-brokers` lists registered service brokers that the current account is permitted to view. Cross-check the broker name against the approved change request or operational documentation.

Prerequisites to prepare:

1. The CLI account has permission to manage service brokers on the target foundation.
2. The new URL is reachable from Cloud Controller, not just from a developer workstation.
3. DNS, routes, ingress, firewalls, and the TLS certificate for the new URL are ready.
4. The broker is running and required OSB API endpoints respond properly.
5. The new username/password is configured in the broker or authentication gateway.
6. A rollback plan to the previous URL/credentials is ready if verification fails.
7. Impact on in-flight operations and platform requests during the transition window has been assessed.

Do not start by updating Cloud Foundry to new credentials while the broker still only accepts the old credentials. Ensure both sides can transition in a safe order.

## 4. Updating the Broker URL

The registration URL is the address Cloud Controller uses to call the broker. The URL typically points to the application's base endpoint, while OSB API routes are served beneath the base path according to framework configuration.

Example of migrating a broker from an old domain to a new domain:

```text
Old URL: https://broker-old.example.com
New URL: https://broker.example.com
```

Command:

```bash
cf update-service-broker orders-broker broker-client '<current-password>' https://broker.example.com
```

When changing the URL, verify:

- DNS for the new domain resolves properly from Cloud Controller's network.
- Ingress or load balancer routes traffic to the right deployment.
- The TLS certificate is valid, matches the hostname, and its certificate chain is trusted.
- OSB API routes work, such as `/v2/catalog` and service instance/binding routes.
- The authentication gateway does not block requests from Cloud Controller.
- Network policies allow traffic from the platform to the broker.

Do not point the URL to an endpoint serving only a dashboard or Actuator. The registered URL must be the service broker endpoint that Cloud Controller can call via the OSB API.

### 4.1. Blue/Green Endpoint Cutover

To minimize disruption, deploy the new endpoint alongside the old endpoint:

1. Deploy the new broker or new ingress with the same catalog and required operational data.
2. Configure the new endpoint to accept current credentials or the prepared new credentials.
3. Test `/v2/catalog` from a network with Cloud Controller-equivalent reachability.
4. Update the URL using `cf update-service-broker`.
5. Monitor requests and operations arriving at the new endpoint.
6. Shut down the old endpoint only after confirming no requests or workers still depend on it.

If the broker uses an internal operation store or database, deployments must share necessary data or have a suitable state-transition mechanism. Switching only the URL without migrating/sharing the operation store can cause the platform to poll `last_operation` on the new deployment while the operation exists only in the old deployment's memory or database.

## 5. Rotating Username and Password

The username/password in the registration is used by Cloud Controller when calling broker endpoints protected by broker authentication. When rotating credentials, synchronize both sides:

- The broker or authentication gateway must accept the new credentials.
- Cloud Foundry must store and use the new credentials after the update command completes.

Example:

```bash
cf update-service-broker orders-broker broker-client-v2 '<rotated-password>' https://broker.example.com
```

Do not change the password on the broker first and then scramble to update Cloud Foundry if doing so immediately rejects the old credentials. In some architectures, you can temporarily allow both old and new credentials during a transition window; once Cloud Foundry has updated and requests succeed with the new credentials, revoke the old credentials.

### 5.1. Safe Rotation Procedure

1. Generate a new username/password via a secret manager or secure credential provisioning mechanism.
2. Configure the broker/gateway to accept the new credentials. If the system supports it, keep the old credentials active during the transition window.
3. Run `cf update-service-broker` with the new username/password and current URL.
4. Verify the command succeeds and Cloud Controller can read the catalog.
5. Monitor authentication logs and OSB API requests to confirm the new credentials are in use.
6. Revoke the old credentials once you have confirmed no valid requests still depend on them.
7. Record an audit entry with rotation time, operator, and secret reference version; never record the raw password.

If the broker supports only a single credential at a time, schedule a coordinated cutover window to avoid periods where Cloud Controller uses the new credentials before the broker accepts them, or the broker drops the old credentials while Cloud Foundry has not yet updated.

### 5.2. Protecting Passwords When Running Commands

Because the password is a CLI argument, it may appear in shell history, terminal session logs, screen recordings, or process lists depending on the environment. Therefore:

- Never put real passwords into documentation, tickets, or example commands.
- Use a controlled terminal/session and follow your organization's secret-handling procedures.
- Avoid sharing transcripts containing commands with filled-in passwords.
- Do not enable shell tracing or command logging that captures secrets.
- After rotation, do not store passwords in unencrypted configuration files.

If your organization provides a wrapper or command execution mechanism integrated with a secret manager, use it according to internal operational guidelines. The basic CLI syntax still expects the password as the third argument after broker name and username.

## 6. Updating URL and Credentials Together

The update command takes username, password, and URL. When changing only one field, re-supply the verified current values for the remaining fields. Do not leave parameters blank assuming the CLI will retain old values if the CLI version's syntax requires all arguments.

Example changing only the password while keeping username and URL:

```bash
cf update-service-broker orders-broker broker-client '<new-password>' https://broker.example.com
```

Example changing the URL while keeping username and password:

```bash
cf update-service-broker orders-broker broker-client '<current-password>' https://broker-v2.example.com
```

If changing all three fields, verify beforehand that the new endpoint already accepts the new credentials and returns a valid catalog. Changing multiple fields simultaneously increases the number of potential failure causes; unless necessary, split into smaller changes that can be verified and rolled back independently.

## 7. How Cloud Foundry Updates Registration and Catalog

Once registration details are updated, Cloud Controller uses the new URL and credentials when communicating with the broker. Updating the broker also involves synchronizing the catalog from `/v2/catalog` according to the behavior of the deployed Cloud Foundry version.

The catalog defines the service offerings, plans, metadata, and capabilities visible to the platform. Therefore, after updating, verify the current catalog rather than relying solely on the CLI reporting success.

Distinctions to keep clear:

- **Broker registration:** connection details including URL and credentials.
- **Catalog synchronization:** service/plan data Cloud Foundry reads from the broker.
- **Service access:** permission allowing organizations or consumers to see and use a service/plan.
- **Service instance:** resource already provisioned by users.

Changing a registration does not mean service access is automatically enabled for all organizations. After catalog changes, administrators must still review service/plan access according to foundation policies.

Common verification commands:

```bash
cf service-brokers
cf marketplace
cf service-access
```

If a service or plan does not appear as expected, check the catalog response, broker logs, and Cloud Controller's synchronization process. Do not use `cf enable-service-access` to fix a URL or password; that command controls visibility/access of a service or plan within supported scopes.

## 8. Distinguishing Broker Update from Other Cloud Foundry Commands

| Command | Purpose | When to Use |
|---|---|---|
| `cf create-service-broker` | Creates a new broker registration. | The broker does not yet exist in the foundation. |
| `cf update-service-broker` | Updates username, password, and URL of an existing broker registration. | Rotating credentials, changing endpoints, or updating connection details. |
| `cf delete-service-broker` | Deletes a broker registration. | Decommissioning a broker per an impact-assessed procedure. |
| `cf enable-service-access` | Grants access to a service/plan within a designated scope. | Enabling visibility and usage of an offering. |
| `cf disable-service-access` | Revokes access to a service/plan. | Stopping new consumers from using a service/plan per policy. |
| `cf update-service` | Changes parameters or plan of a service instance if the broker supports updates. | A user modifies a specific instance. |

`cf update-service-broker` is not `cf update-service`. One updates the connection registration between Cloud Foundry and the broker; the other requests changing the configuration of a provisioned service instance.

Similarly, do not delete and recreate a broker just to change a password when `cf update-service-broker` fits the need. Deleting a registration can affect the catalog, service access, and lifecycle operations of existing instances.

## 9. Impact on Existing Service Instances and In-Flight Operations

Changing the registration URL or credentials does not automatically re-provision, deprovision, or change plans of existing service instances. The broker must still retain mappings for `instance_id`, service ID, plan ID, binding ID, and operations to continue handling lifecycles.

However, new requests from Cloud Controller after the update will go to the new endpoint using the new credentials. Therefore:

- New provisioning can fail if the new endpoint does not serve the catalog or handle create requests.
- Binding/unbinding can fail if the new endpoint does not share binding data or recognize credentials.
- Polling `last_operation` can miss operations if the operation store is not shared.
- Deprovisioning can fail to reclaim resources if the new deployment lacks old provider mappings or secret references.
- In-flight requests on the old endpoint may finish there; keep the old endpoint alive long enough to drain active requests if your architecture requires it.

When migrating a broker between two deployments, ensure the broker database, operation store, secret references, provider credentials, and encryption keys are migrated or shared securely. The new URL is only one part of the transition.

## 10. Post-Command Verification

After the CLI reports the update succeeded, verify across multiple layers.

### 10.1. Verify Registration

```bash
cf service-brokers
```

Confirm the broker name still appears in the list and you did not accidentally create a duplicate registration or target the wrong foundation.

### 10.2. Verify Catalog and Marketplace

```bash
cf marketplace
cf service-access
```

Confirm the expected service offerings and plans appear. Check access state separately because having a service in the catalog does not mean every organization has permission to use it.

### 10.3. Verify Broker Connectivity

From a network matching Cloud Controller's reachability, verify:

- The registered URL points to the right broker.
- TLS handshake and certificate validation succeed.
- Authentication is accepted.
- `GET /v2/catalog` returns valid JSON matching the OSB API version.
- Service instance and binding routes are routed properly.

Do not test by embedding passwords in URLs or sending secrets over unencrypted channels. When direct checks are needed, use organization-approved environments and methods, avoiding recording credentials in shell history.

### 10.4. Check Logs and Telemetry

Watch broker logs, Cloud Controller logs, and ingress/access logs around the update timestamp. Look for signs such as:

- `401 Unauthorized` or `403 Forbidden` when Cloud Controller calls the broker.
- DNS resolution, TLS handshake, or connection timeouts.
- Catalog parsing errors or invalid service/plan IDs.
- Requests still hitting the old URL after cutover.
- Operation polling failing to find an operation ID.

Do not enable logging of the `Authorization` header or passwords to investigate errors. Use request IDs, timestamps, endpoints, status codes, and correlation IDs for cross-referencing.

## 11. Rollback Procedure

If Cloud Controller cannot reach the broker after an update, determine whether the fault lies in the URL, DNS/TLS, credentials, catalog, or deployment state. If the previous endpoint/credentials still work and remain permitted for reuse, you can restore the registration by running the update command with the verified previous values.

Illustrative example:

```bash
cf update-service-broker orders-broker broker-client '<previous-password>' https://broker-old.example.com
```

Execute rollback in a controlled manner:

1. Confirm the old URL and credentials are still valid and have not been revoked for security reasons.
2. Update the registration back to the previous endpoint/credentials.
3. Verify catalog retrieval and authentication from Cloud Controller.
4. Monitor lifecycle requests and in-flight operations.
5. Document the root cause and decide whether to proceed with the transition later.

If the old credentials were rotated due to suspected compromise, never restore them just for a quick rollback. Fix the new endpoint or issue another fresh credential instead. Credential security outweighs restoring a known-insecure configuration.

## 12. Common Troubleshooting

| Symptom | Possible Cause | Remediation |
|---|---|---|
| CLI reports broker not found | Wrong registration name or targeting wrong foundation. | Check `cf api`, `cf target`, `cf service-brokers`. |
| CLI reports insufficient permissions | Account lacks broker management permissions. | Use an authorized identity on the right foundation. |
| Cloud Controller receives `401` | New username/password does not match broker. | Check broker auth configuration and rotation sequence. |
| Cloud Controller receives `403` | Credentials valid but rejected by policy. | Check roles, allowlists, proxies, and authentication gateway. |
| Connection error or timeout | Bad URL, DNS, route, firewall, or broker unavailable. | Check network path from Cloud Controller to the endpoint. |
| TLS handshake failed | Expired certificate, hostname mismatch, or untrusted chain. | Fix certificate/chain and check trust store. |
| Catalog out of sync | `/v2/catalog` errors or invalid response. | Check broker logs, JSON, and OSB API version. |
| Service missing from marketplace | Service access not enabled or catalog missing offering. | Check the catalog and run the appropriate access command. |
| Operation polling not found | New endpoint does not share the operation store. | Restore data or configure shared persistence. |
| Requests still hit old endpoint | Caching, in-flight requests, or components using different URLs. | Monitor Cloud Controller and keep old endpoint during an appropriate transition window. |

Do not diagnose an issue from a single CLI message alone. Correlate the update timestamp, request IDs, and logs across Cloud Controller, ingress, and the broker to pinpoint the exact failing layer.

## 13. Sample Operational Workflow

A credential rotation and endpoint update can follow this sequence:

```mermaid
flowchart TD
    Start[Prepare new endpoint and credentials]
    Broker[Broker accepts new credentials]
    Probe[Verify TLS, route, and catalog]
    Update[cf update-service-broker]
    Verify[Check service-brokers and marketplace]
    Observe[Monitor authentication and OSB requests]
    Revoke[Revoke old credentials]
    Rollback[Roll back or fix endpoint]
    Done[Complete rotation]
    Start --> Broker --> Probe --> Update --> Verify --> Observe
    Observe -->|Stable| Revoke --> Done
    Observe -->|Error| Rollback
```

Example commands in sequence:

```bash
# 1. Confirm foundation and broker registration
cf api https://api.sys.example.com
cf target
cf service-brokers

# 2. Update connection details
cf update-service-broker orders-broker broker-client-v2 '<new-password>' https://broker.example.com

# 3. Verify catalog and access permissions
cf marketplace
cf service-access
```

The example commands do not replace verifying the endpoint from Cloud Controller's network or running lifecycle tests in an appropriate environment. For production, execute within a maintenance/change window with an assigned owner monitoring and a rollback plan ready.

## 14. Pre- and Post-Update Checklist

**Before updating:**

1. Targeted the right Cloud Foundry foundation.
2. Verified the registered service broker name.
3. Confirmed broker administrative permissions.
4. Verified the new URL is reachable from Cloud Controller.
5. Confirmed valid TLS certificate and DNS.
6. Configured the broker to accept the new username/password.
7. Prepared rollback and verified the old endpoint if needed.
8. Assessed impact on catalog, instances, bindings, and in-flight operations.

**After updating:**

1. CLI reports the update succeeded.
2. `cf service-brokers` still lists the right registration.
3. Catalog is synchronized and `cf marketplace` displays expected offerings.
4. Service access remains aligned with foundation policy.
5. Authentication and TLS from Cloud Controller succeed.
6. Broker logs show no unexpected authentication or connectivity errors.
7. Provisioning, binding, unbinding, polling, and deprovisioning are verified in an appropriate environment.
8. Old credentials are revoked only after the cutover is verified.
9. Audit records capture the operator and timestamp without storing passwords.

## 15. Key Principles to Remember

- `cf update-service-broker` updates an existing broker registration: username, password, and URL.
- Syntax requires the exact broker name and all CLI parameters: `SERVICE_BROKER_NAME USERNAME PASSWORD URL`.
- The broker must accept the new credentials before Cloud Foundry switches to them.
- The new URL must be reachable from Cloud Controller, have valid TLS, and serve the OSB API properly.
- After updating, check both catalog and service access; these two concepts differ from registration details.
- Updating a broker does not replace `cf update-service`, does not change broker code, and does not re-provision service instances.
- When switching endpoints, the operation store, instance mappings, and secret references must remain available.
- Keep the old endpoint/credentials for an appropriate transition period; revoke only after verification.
- Never place real passwords in documentation, tickets, or terminal logs.

## References

- [Cloud Foundry CLI – update-service-broker](https://cli.cloudfoundry.org/en-US/v8/update-service-broker.html): syntax and parameters for the service broker update command.
- [Cloud Foundry CLI – service-brokers](https://cli.cloudfoundry.org/en-US/v8/service-brokers.html): checking the list of registered service brokers.
- [Cloud Foundry CLI – marketplace](https://cli.cloudfoundry.org/en-US/v8/marketplace.html): inspecting published service offerings and plans.
- [Cloud Foundry CLI – enable-service-access](https://cli.cloudfoundry.org/en-US/v8/enable-service-access.html): distinguishing registration updates from granting service/plan access.
- [Open Service Broker API v2.17](https://github.com/cloudfoundry/servicebroker/blob/v2.17/spec.md): catalog contract and service broker operations called by Cloud Controller.
