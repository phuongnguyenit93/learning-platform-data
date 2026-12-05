# Binding Created but Application Cannot Connect to the Service

## Distinguishing a Successful Bind from Successful Application Connectivity

In the Open Service Broker API (OSB API), a bind operation asks the broker to create access details for a specific consumer. The broker may create a database role, user, credential, grant, or policy and return connection data in the `credentials` response. The platform receives that response and delivers the details to the application using the platform's own mechanism.

A successfully created binding only proves that the bind step per the broker contract completed. It does not by itself prove that the application can resolve the hostname, open a network connection, complete the TLS handshake, authenticate with the provider, or access the right database/schema. The failure can sit at any link between the provider, broker, platform, and application runtime.

With `SPRING_CLOUD_SERVICE_BROKER`, the broker is built with Spring Cloud Open Service Broker. Upon receiving a bind request, the broker application must create a binding tied to `instance_id` and `binding_id`, persist the required mapping, and return credentials according to the service contract. When the application fails to connect, inspect the entire data and connectivity path instead of assuming a successful bind response means the service is ready for the consumer.

Overview of the data flow:

```mermaid
flowchart LR
    APP["Application"] -->|"Read env/Secret"| CREDS["Binding credentials"]
    CREDS -->|"host, port, database, user, password, TLS"| CLIENT["Client / driver"]
    CLIENT -->|"DNS + TCP + TLS"| NET["Network / firewall / route"]
    NET --> PROVIDER["Service provider"]
    BROKER["Spring OSB broker"] -->|"OSB bind response"| PLATFORM["Cloud Foundry / Kubernetes integration"]
    PLATFORM -->|"VCAP_SERVICES / Secret"| CREDS
    BROKER -->|"Create role / grant"| PROVIDER
```

## Collecting Information Before Changing the Binding

Before restarting, rotating, or unbinding, capture identifying details so you can correlate logs across layers:

| Information | Source | Purpose |
|---|---|---|
| `service_instance_id` | Platform and broker | Identifies the bound service resource. |
| `binding_id` | Platform and broker | Identifies the specific consumer binding. |
| Application ID/GUID | Platform | Identifies the application receiving credentials. |
| Service/plan ID | Catalog and broker | Confirms the right service type and plan. |
| Operation/request ID | Broker logs and provider requests | Links the bind event to the provider. |
| Binding create/update timestamp | Platform, broker, Secret store | Detects stale credentials or unsynchronized rotation. |
| Provider resource/role reference | Broker/provider | Verifies user, role, grants, and resource state. |

Record the exact error message with secrets redacted, timestamp, runtime/namespace/space, application version, and whether the error affects all replicas or only one replica. Never paste passwords, tokens, private keys, full `VCAP_SERVICES`, or Secret contents into tickets, logs, or chat.

Do not rush to delete a failing binding. The binding record may be the only clue to identify the provider role and credential created. Deleting the binding early can destroy the mapping needed for unbinding or rotation.

## Step 1: Confirm Binding State on the Platform

First confirm the platform recorded the binding properly and linked it to the right service instance, application, and namespace/space.

### On Cloud Foundry

Check the service instance and bound applications:

```bash
cf services
cf service orders-db
cf apps
```

If you need to see services attached to an app, inspect the app details in the right org/space. `cf service` shows instance status and related operations; an app having a binding does not prove the app process has picked up the new environment.

### On Kubernetes

If the cluster uses an integration that creates a Kubernetes Secret from an OSB binding, inspect the binding resource and Secret in the right namespace. With historical Kubernetes Service Catalog, you can run:

```bash
kubectl -n payments get servicebindings
kubectl -n payments describe servicebinding orders-api-database
kubectl -n payments get secret orders-database-credentials
```

Service Catalog resources exist only if the corresponding CRD/controller is installed. For other integrations, use the resource/conditions and Secret names defined by that integration. Confirm the Secret resides in the same namespace referenced by the workload; a Secret in another namespace cannot be consumed directly by a Pod via `secretKeyRef`.

**Result to verify:** the binding has a completed status, references the right instance and consumer, and the Secret/environment mapping was created. If the binding has not completed or the controller is still retrying, resolve the operation/binding status before investigating JDBC or networking.

## Step 2: Verify Credentials Were Delivered to the Application

This is a common root cause: the broker returned credentials, yet the runtime has not received them, is using an old binding, or maps the wrong key names.

### Checking the Broker Credentials Contract

The broker defines the schema of the `credentials` object. For example, a broker might return:

```json
{
  "credentials": {
    "host": "postgres.internal.example",
    "port": 5432,
    "database": "orders",
    "username": "orders_api",
    "password": "<redacted>",
    "sslmode": "verify-full"
  }
}
```

The keys in this example belong to the service's own contract, not mandatory generic field names in the OSB API. The application and broker must agree on the exact key names, data types, and meanings. For instance, if the app reads `DB_HOST` while the binding only provides `host`, the app will not infer the mapping automatically.

Check non-sensitive fields first:

- Do hostname and port match the instance's endpoint?
- Does database/schema/service name match the application config?
- Does the username belong to the binding under investigation?
- Does SSL mode match provider policy?
- Are credentials attached to the right application/namespace?

Verify passwords/tokens only through a secret manager or an approved security workflow. Compare version/reference or a controlled fingerprint instead of printing secrets to a terminal.

### Cloud Foundry: Checking `VCAP_SERVICES`

Cloud Foundry injects service binding info into applications via the `VCAP_SERVICES` environment variable. Use:

```bash
cf env orders-api
```

This command can display credentials. View it only in a protected terminal and never copy the full output into issues, logs, or chat. Verify:

- Service label and plan match the intended instance.
- The binding appears under the right service group.
- All keys the application reads are present with the right types.
- Host/port/database do not point to another environment.
- The app process was restarted/restaged after binding or environment changes as required by the platform.

If the app was bound after its last staging, the runtime may not have loaded the new environment yet. Perform a restart/restage according to your Cloud Foundry workflow and app type, then confirm the new process reads the binding. Do not restage repeatedly before verifying which environment variables the app is actually using.

### Kubernetes: Checking Secret and Pod References

Check the Secret name and keys referenced by the Pod:

```bash
kubectl -n payments describe secret orders-database-credentials
kubectl -n payments get deployment orders-api -o yaml
kubectl -n payments get pods -l app=orders-api
```

`describe secret` displays key names and byte sizes without printing secret values. Check `secretKeyRef`/`envFrom.secretRef`, namespace, and key names in the Deployment. If using a volume mount, check `mountPath` and the filename read by the application.

Notes on Secret updates:

- A Secret injected into a container as environment variables does not auto-update inside a running process. New Pods/processes must be created to load updated values.
- A Secret mounted as a volume eventually updates files, yet the application must re-read the file; some mount forms such as `subPath` do not receive updates normally.
- If the application caches credentials or initializes a connection pool once at startup, reload configuration or roll out the workload appropriately.

Do not run `kubectl get secret -o yaml` to paste into a ticketing system; the `data` field is only base64-encoded, not encrypted.

## Step 3: Verify the Endpoint from the Application's Actual Runtime Environment

Testing from a laptop or the broker host is not enough to draw conclusions about the app's network. A Pod/CF app may run in a different subnet, security group, namespace, or egress policy.

Run tests from the exact runtime or an authorized debug container running in the same network context:

1. DNS resolves the hostname.
2. TCP connects to the port.
3. TLS handshake and certificate validation succeed if TLS is used.
4. The protocol/client can authenticate and open a session.

### Checking DNS

```bash
getent hosts postgres.internal.example
```

If `getent` is unavailable, use `nslookup` or `dig` if installed in the image. Check the hostname in credentials, search domains, private DNS zones, and namespace/space DNS policy. Changing IP addresses are not necessarily an error if the provider uses a load balancer; do not hard-code an IP instead of a TLS hostname when certificates are issued for the DNS name.

### Checking TCP

```bash
nc -vz postgres.internal.example 5432
```

If the image lacks `nc`, use an organization-approved network utility or a matching client check. Outcomes:

- `succeeded/open`: TCP handshake succeeded; does not yet prove database authentication works.
- `connection refused`: host replied, but no listener is on that port or a firewall actively rejected it.
- `timed out`: packets may be dropped by a firewall, route, network policy, security group, or an unresponsive provider endpoint.
- `no route to host`: route/network path is unavailable from the runtime.

### Checking TLS

```bash
openssl s_client \
  -connect postgres.internal.example:5432 \
  -servername postgres.internal.example \
  -verify_return_error
```

The command above illustrates a TLS check; for PostgreSQL, TLS negotiation may require the appropriate client mode or using `psql` with `sslmode=verify-full`. Check the CA chain, certificate expiry, SAN hostname, SNI, and trust store inside the image. Never disable certificate verification as a long-term workaround.

If the TLS handshake fails, compare the CA bundle and SSL mode returned by the broker against provider requirements. `require` only encrypts traffic; `verify-ca`/`verify-full` validate certificates to corresponding degrees. Pick the mode according to security policy and the real endpoint.

## Step 4: Check Network Policies and Provider Access Controls

When DNS works yet TCP times out or is refused, inspect the network path:

- Does the Kubernetes `NetworkPolicy` allow egress from the Pod to the provider's namespace/IP/port?
- Does a Cloud Foundry app security group or egress policy block the destination?
- Does the provider's firewall/security group allow the workload's source CIDR/NAT gateway?
- Are private endpoints, VPC peering, VPN, or route tables configured properly?
- Does the provider enforce a source IP allowlist and did egress IPs change after scaling?
- Does a proxy/service mesh intercept traffic or require custom TLS configuration?

In Kubernetes, `NetworkPolicy` takes effect only if the CNI supports and enforces it. Check policies in the namespace:

```bash
kubectl -n payments get networkpolicy
kubectl -n payments describe networkpolicy allow-database-egress
```

Do not open cluster-wide egress just to test. Create a narrow rule scoped by namespace/pod selector, destination, and required port; keep only the minimal policy after verification.

In Cloud Foundry, inspect app security groups and routing/egress policies per your foundation setup. Check the actual source IP seen by the provider, especially when traffic traverses NAT or proxies.

## Step 5: Verify Users, Roles, and Permissions at the Provider

When TCP/TLS succeed yet the database returns `authentication failed`, `permission denied`, or `database does not exist`, the issue typically lies in credentials or provider state.

Check in order:

1. The provider resource/instance still exists and is ready.
2. The binding user/role exists and is neither disabled nor expired.
3. The user is granted access to connect to the right database/schema.
4. The password/token in the platform matches the current credential version at the provider.
5. The role holds required privileges (`CONNECT`, schema usage, table privileges, or equivalents).
6. The provider is not enforcing a per-user/per-plan connection or session limit.
7. The credential was not rotated/revoked by another operation.

Do not grant admin/root privileges to the application "to see if it can connect." Run a minimal check, such as logging in and running a read-only metadata query using the exact binding user. Then verify the specific privileges required by application features.

If the broker created the user successfully yet returned the wrong password or saved the wrong mapping from `binding_id` to provider role, the bug is in the bind implementation. Inspect operation logs and provider request references without logging secrets to compare.

## Step 6: Check Client Configuration and Connection Pool

Once DNS, TCP, TLS, and authentication all succeed, the application can still fail due to driver settings:

- JDBC URL uses the wrong scheme or database name.
- Port/driver version is incompatible.
- SSL mode is overridden by another environment variable.
- Application reads the wrong `VCAP_SERVICES`/Secret key.
- Connection pool holds stale connections after credential rotation.
- Connection timeout, socket timeout, or max lifetime is misconfigured.
- App runs multiple replicas while the provider sets a low total connection limit.
- Long transactions or schema migrations hold connections too long.

Example Spring Boot configuration for PostgreSQL:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://${DB_HOST}:${DB_PORT}/${DB_NAME}?sslmode=verify-full
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      connection-timeout: 3000
      validation-timeout: 1000
      maximum-pool-size: 10
```

This is an illustrative example. Ensure CA certificates and hostname verification are configured appropriately for your driver. Never embed passwords in URLs or source control; pull secrets from the binding environment/Secret store. `maximum-pool-size` must be sized across total application replicas and provider quota, not just a single Pod.

When suspecting the connection pool holds stale credentials, perform a controlled rollout/restart to rebuild pools. If rotation is in progress, ensure the new credential has been provisioned and delivered to all replicas before revoking the old credential.

## Common Symptoms and Causes Table

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| `UnknownHostException` / DNS lookup failed | Wrong host, unconfigured private DNS, or runtime lacks access to DNS zone. | Resolve hostname from inside the exact Pod/CF app. |
| Connection timeout | Egress policy, firewall, route, allowlist, or unresponsive provider. | Run TCP probe from workload; check flow logs/security groups. |
| Connection refused | Wrong port, service not listening, or wrong endpoint. | Check host/port and provider listener. |
| TLS handshake/certificate error | Missing CA, expired cert, hostname/SAN mismatch, or wrong SSL mode. | `openssl s_client`, driver TLS diagnostics, and CA bundle. |
| Authentication failed | Stale password, wrong username, unsynced rotation, or locked user. | Check credential version/reference and provider role status. |
| Database/schema not found | Wrong database/schema name or provider resource not finished provisioning. | Compare credentials against provider metadata. |
| Permission denied | User exists but lacks `CONNECT`/schema/table privileges. | Check grants via provider admin/read-only audit. |
| Too many connections / pool exhausted | Aggregate pool exceeds quota, connection leaks, or unclosed connections. | Provider session count, Hikari active/idle/pending, and max replicas. |
| Only some replicas fail | Divergent Secret/env, incomplete rollout, or differing DNS/caches. | Compare Pod revision, Secret version, and redacted runtime config. |
| App does not see new binding | App not restarted/restaged or Pod still uses old Secret/env. | Check process start time, Deployment revision, and binding metadata. |

## Checking the Broker Side via Operations and the Binding Ledger

If networking and runtime config are sound, return to the broker to inspect binding creation.

The broker should store the following metadata:

```text
service_binding
---------------
binding_id
instance_id
service_id
plan_id
consumer_reference
provider_binding_id
credential_reference
credential_version
binding_state
created_at
updated_at
```

Do not store plaintext passwords in the binding ledger. `credential_reference` points to the secret store; `credential_version` helps detect apps using an older version.

Check:

1. Does the binding ID in the platform match the broker record?
2. Does the binding point to the right instance ID?
3. Do consumer context/app GUID match the right application?
4. Do the provider role/credential ID match the mapping?
5. Did the bind operation reach terminal success and persist its result?
6. Does the `credentials` response contain every key required by the service contract?
7. Did the platform receive the response properly and store/deliver credentials?
8. Was the credential reference rotated/revoked after the bind timestamp?

Spring Cloud Open Service Broker provides the request/response model and binding service interfaces per library version. Mapping provider resources, credential stores, and binding state is the application's responsibility. Do not assume the framework automatically verifies connectivity from applications to providers.

## When Should You Unbind and Re-Bind?

Rebinding can help when a credential was created incorrectly or revoked, but it is not the first step for every connectivity failure. Identify the root cause first:

- For DNS/firewall/route errors, rebinding returns the same endpoint and will not fix networking.
- If the app has not picked up the new Secret/environment, rolling out the app may suffice.
- If the provider user lacks grants, fix the grants or recreate the binding per policy.
- If a credential was exposed or cannot be verified, rotation/rebinding may be necessary.

Safe rotation workflow:

1. Confirm both provider and broker support rotation or parallel binding creation.
2. Create the new credential with least privilege and save the new reference/version.
3. Update the platform binding/Secret/environment using the supported workflow.
4. Roll out the app so every replica uses the new credential.
5. Verify connectivity and check for authentication errors across all replicas.
6. Only after confirming consumers have switched over, revoke the old credential.
7. Write an audit log and update the binding ledger.

Do not revoke the old credential before the app has completely switched over if doing so would cause downtime. If a new binding is created under a new binding ID, track both bindings and clean up the old binding properly via unbind.

## Outside-In Diagnostic Workflow

The sequence below narrows down the problem without mutating resource state prematurely:

1. **Platform binding:** confirm the binding completed for the right instance and consumer.
2. **Credential delivery:** confirm the runtime received the right keys, endpoint, and credential version.
3. **DNS:** hostname resolves from the exact runtime.
4. **TCP:** connection succeeds to the exact port.
5. **TLS:** certificate, hostname, and trust chain are valid.
6. **Authentication:** provider accepts the binding user/token.
7. **Authorization:** role holds privileges on the database/schema/resource.
8. **Client config:** driver, URL, SSL mode, and connection pool are right.
9. **Capacity:** provider quota and total connections across all replicas stay within limits.
10. **Broker consistency:** binding ledger, provider mapping, and credential version align.

Record the outcome and correlation ID after each step. When a step fails, fix that layer and re-test from the appropriate step. Do not change multiple settings simultaneously, as doing so obscures the root cause.

## Example: PostgreSQL Bind Succeeds but Application Reports Timeout

Suppose Cloud Foundry reports service instance `orders-db` is bound to app `orders-api`, yet app logs show `Connection timed out`.

1. `cf service orders-db` shows the instance is provisioned; verify the app binding in the right space.
2. `cf env orders-api` confirms `VCAP_SERVICES` contains the binding; do not copy credentials into a ticket.
3. Resolve the hostname from the binding inside the app runtime; DNS resolves to the expected private IP.
4. Run a TCP probe from the app container to port `5432`; the connection times out.
5. Because TCP is not open yet, there is no need to rotate passwords or edit the JDBC URL.
6. Check the egress security group/NAT IP and provider firewall allowlist; discover that the app space's source CIDR is not allowlisted.
7. Add a narrow rule for the exact source and destination, then re-test TCP.
8. Test TLS/client connection using the binding user; verify authentication and a database query succeed.
9. Monitor app instances to confirm every replica connects.

In this example, the bind succeeded and credentials were valid; the fault lay in the network path. Rebinding would not have fixed the error since endpoint and credentials would remain unchanged.

## Inspecting via Logs, Metrics, and Traces

Broker and application should share end-to-end correlation IDs:

- `instance_id`, `binding_id`, app/consumer reference.
- OSB request ID or trace ID.
- Provider request ID and credential version/reference.
- Timestamps for bind, rotation, app restart, and first connection.
- Standardized error codes: DNS, TCP, TLS, authentication, authorization, quota.

Metrics to monitor:

- Successful and failed binding create/delete/rotate counts.
- Bind operation duration.
- Connection error rate by provider/plan.
- DNS/TCP/TLS/auth failure counts.
- Provider active connections and quota usage.
- Connection pool active/idle/pending counts, timeouts, and leak detection.
- Credential age and number of bindings using older credential versions.

Do not put `binding_id`, username, arbitrary hostnames, or high-cardinality tenant IDs into metric labels unnecessarily. Do not log credential values or full environment dumps. Use controlled logging/tracing with sensitive fields masked.

## Testing to Prevent Recurrence

Integration tests should verify both the bind response and actual credential consumption:

1. Bind returns credentials matching the documented schema.
2. Binding ID maps accurately to the provider role/credential.
3. Platform delivers credentials to the app environment or Secret.
4. App reads the exact key names and endpoint.
5. DNS/TCP/TLS tests run from the corresponding network context.
6. Credentials hold least-privilege permissions and connect successfully.
7. Rotation updates all replicas before revoking the old credential.
8. Unbind revokes only that binding's credential without affecting other bindings.
9. Retrying bind does not create duplicate users/roles.
10. Old Secrets or environment values are no longer used after rollout completes.

In test environments, intentionally simulate faults such as wrong hostname, closed port, untrusted CA, stale password, missing grants, and Secret key mismatch to confirm logs and metrics pinpoint the right layer. Never use production credentials in tests and never commit secrets into fixture repositories.

## Troubleshooting Checklist

1. Record instance ID, binding ID, consumer/app ID, and error timestamp.
2. Confirm binding completed at both platform and broker.
3. Check whether the runtime received the new binding.
4. Compare endpoint, port, database, and credential version without printing secrets.
5. Test DNS from the exact workload.
6. Check TCP and routes/firewalls/network policies.
7. Check TLS CA, certificate, hostname, and SSL mode.
8. Check provider user, role, grants, and credential status.
9. Check driver/JDBC URL and connection pool settings.
10. Check provider connection quota and replica count.
11. Rotate/rebind only after confirming the root cause relates to credentials/bindings.
12. Roll out the app to load new credentials before revoking old credentials.
13. Verify all replicas connect and record the audit outcome.
14. Keep secrets out of logs, tickets, terminal captures, and chat.

## Conclusion

A successfully created binding only confirms the broker completed granting access per the OSB API. For an application to connect, credentials must also be delivered properly by the platform, the runtime must read the right keys, the network must resolve and reach the endpoint, TLS must validate, the provider must accept the user, and the client must be configured accurately. With Spring Cloud Service Broker, diagnose from platform binding through credential delivery, DNS, TCP, TLS, authentication, and authorization down to connection pools and provider quotas. Rotate or rebind only after confirming the fault lies in the binding/credential; fixing the right layer avoids downtime and prevents creating unnecessary credentials or bindings.
