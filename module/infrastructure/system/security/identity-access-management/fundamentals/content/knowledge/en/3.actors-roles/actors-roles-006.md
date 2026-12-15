# Device

## Lesson objectives

In IAM, a device can be where a user logs in, a vessel holding an authenticator, or a subject calling APIs on its own. An employee’s laptop, a POS terminal, and an IoT sensor all relate to access, yet do not necessarily authenticate and authorize the same way.

A **device** is a physical device or device environment managed by the system under its model. When participating in an IAM flow, a device can have its own identity, management state, and permissions restricted by intended use.

After this lesson, you will be able to:

- Distinguish a device from a user, workload, and authenticator.
- Identify when a device is a subject, context, or administered resource.
- Explain why a device ID and “registered” status do not prove access rights.
- Describe the lifecycle of registering, issuing credentials, operating, revoking, and decommissioning a device.
- Combine device identity with user permissions and security posture under least-privilege policy.

## 1. What role does a device play in a request?

A device can appear in several positions within the same system:

| Role of device | Meaning | Example |
|---|---|---|
| Access subject | Device uses its own credentials to request an action | Sensor sends telemetry measurements to an API |
| User context | Device state is an input to a user’s access decision | Employee opens a document from a managed laptop |
| Authenticator container | Device holds or operates an authentication means | Phone containing an OTP app or passkey |
| Administered resource | Another subject requests to configure, lock, or wipe device data | Administrator revokes permissions of a lost laptop |

You should not infer that every request from a phone is a request authorized for the phone’s principal. When a user acts inside an application, the system typically needs the user’s identity, possibly accompanied by device evidence or status.

Conversely, a sensor sending measurements automatically can be authorized as a machine subject, with no interactive user at that time.

### A device principal is a system representation

A **principal** is the subject representation used to evaluate permissions. A device principal can be bound to a registration record, a tenant, an owner, and valid credentials.

The relationship between a physical device and a principal must be clearly defined. One physical machine can contain multiple isolated environments or applications. Reinstalling the operating system, transferring ownership, or replacing hardware components may require re-registration per policy. Do not assume one software record always uniquely proves one physical object under all circumstances.

## 2. How do device, user, workload, and authenticator differ?

| Concept | What does it represent? | Core question |
|---|---|---|
| User identity | Person using the system | Who is acting and what are they permitted to do? |
| Device identity | Device or device registration object | Which device is participating, and which record are credentials bound to? |
| Workload identity | Software service, process, or task | Which software component is calling and what permissions does it have? |
| Authenticator | Means of generating authentication evidence | Which evidence is used to authenticate a subject? |

A laptop can run multiple workloads belonging to different teams. Authenticating the laptop does not mean every process on it receives the permissions of every workload.

A phone holding a passkey is also not necessarily managed by the application as a device with its own permissions. Logging in with a passkey authenticates the account under that mechanism; it does not by itself prove the phone is enrolled in the company’s device management system. Some credentials can sync across devices, so you must understand the exact properties of the mechanism in use.

Similarly, requiring a user to log in from a specific device does not by itself constitute MFA. Authentication factors and how evidence is bound must be evaluated by actual mechanism—not merely by counting “user” and “device” fields in a request.

## 3. A device identifier is not authentication evidence

Devices typically have multiple identifiers: serial number, MAC address, hostname, management system ID, or application-generated ID. These values are useful for locating records, yet carry different levels of trust.

| Fact | What can it support? | What it does not prove on its own |
|---|---|---|
| Serial or asset tag | Matching the device in an asset inventory | Request sender controls the registered device |
| MAC address, IP | Network operations and connection observation | Trusted identity across all networks or sessions |
| User-Agent, hostname | Display or contextual analysis | Device is managed or still secure |
| `deviceId` in body | Indicating which record the client wishes to reference | Client has authority to act as that device |
| Certificate with protocol proof of key possession | Authentication under configured trust relationships | Device is malware-free or permitted to access all data |
| Properly verified attestation | Provides evidence of properties confirmed by the attestation mechanism | All subsequent components and behaviors are safe |

A client can send:

```json
{
  "deviceId": "device-42",
  "managed": true,
  "compliant": true
}
```

If values are self-declared by the client, the server must not treat them as authoritative evidence. It must authenticate the appropriate credential, map to the registered device, and obtain required status from an accepted source.

### Credentials must be bound to the device

A mechanism may use a key pair and certificate. In an mTLS connection, the verifier must check the certificate against an appropriate trust profile, validity period, expected identity, and protocol proof of key possession. Revocation checking must also be configured per design; do not assume every library automatically checks it thoroughly.

A private key must not be sent to the server as a field in the request. The public certificate may be presented, while proof of key usage is produced via the protocol.

If the same secret key is copied across an entire fleet of devices, the system struggles to distinguish individual devices and revoke a single compromised device. Hardware-backed keys can reduce extractability, yet attackers using the key through an already-compromised device must still be considered.

## 4. Registered, managed, and compliant are different states

A device appearing in a list does not mean it is actively managed or meets current security policy.

| Attribute or status | How to understand it |
|---|---|
| Registered | Has a record and identification relationship per system workflow |
| Managed | Has a management relationship with a platform such as MDM or corresponding governance mechanism |
| Compliant | Defined checks passed at evaluation time |
| Attested | Certain properties were confirmed via a specific mechanism, source, and time |
| Active | Lifecycle status allowing the device to participate per policy |

These attributes are not an automatic upgrade chain. A managed device can still be non-compliant with policy; a device compliant yesterday may fail today. An attestation result is also meaningful only within the scope of what it actually verifies.

**Device posture** is a set of facts about device state used in policy, such as software version, encryption status, or security assessment results. Each fact requires a source, observation timestamp, and appropriate freshness limit.

```text
posture:
  device_id = device-42
  source = accepted evaluation source
  observed_at = observation timestamp
  valid_until = usage limit per policy
  result = specific check outcomes
```

Do not rely on a request-declared timestamp to conclude data is fresh. Both the source supplying posture and how the fact is bound to the exact device must be verified.

If an operation requires valid posture and the system cannot obtain the data or the data is too stale, do not default the state to “safe”. Policy may deny, restrict functionality, or require refreshing the assessment depending on access type. Given signs of device compromise, merely requiring an extra OTP does not restore trust in the device.

## 5. Device identity lifecycle

```mermaid
flowchart TD
    A[Define purpose and owner] --> B[Authorize device registration]
    B --> C[Enrollment and credential binding]
    C --> D[Establish principal, tenant, and permissions]
    D --> E[Operate and evaluate posture]
    E --> F[Rotate credentials or update policy]
    F --> E
    E --> G{Lost, compromised, or decommissioned?}
    G -->|Yes| H[Block access and revoke related artifacts]
    H --> I[Handle handover, data wipe, or disposal]
```

### 5.1. Authorizing registration

Before enrollment, determine who may register devices, what purpose the device serves, and which tenant or environment is permitted to receive it.

If an activation code or bootstrap credential is used, it needs appropriate scope, lifetime, and anti-reuse mechanisms. A code used to initiate registration should not become a long-lived shared credential across all devices.

Do not let a client pick an arbitrary tenant and receive that tenant’s permissions merely by sending an organization name in the request. Tenant association must be confirmed through an authoritative provisioning workflow.

### 5.2. Enrollment and credential issuance

Enrollment establishes the link between the device record and evidence accepted by the system. Depending on the environment, the process may rely on an administrator, asset management system, initial credential, or attestation.

It is necessary to record the relationship:

```text
Verified credential
  -> device principal
  -> tenant or environment scope
  -> accountable owner
  -> granted permissions and intended purpose
```

Certificate IDs or credential fingerprints can change upon rotation. Therefore, the stable device record should be separated from the credentials attached to it over time.

### 5.3. Operation and rotation

Devices need status, permission, and credential updates over their lifecycle. If an overlap window between old and new credentials is supported, that duration must be bounded and both credentials remain tied to the same subject.

Issuing a new credential does not automatically disable the old credential unless the mechanism is implemented to do so. You must determine which state is actually checked by APIs, brokers, or access gateways.

### 5.4. Handover or decommissioning

When a device changes user, tenant, or purpose, existing memberships, credentials, data, and permissions must be reviewed. Re-registration or creating a new principal may be needed per system model.

Do not let a device transferred to a new customer retain permissions of the old customer. Audit history must preserve the accurate relationship at the time of each event, rather than being rewritten to the current owner.

## 6. Device and user jointly participating in access decisions

In an employee application, a request may carry both user identity and device context:

```text
user = principal-user-81
device = device-laptop-42
action = document:export
resource = document belonging to tenant A
context = verified session and device facts
```

An illustrative policy may require:

```text
Allow exporting document when:
  user has export permission on the document
  AND belongs to the right tenant scope
  AND session meets required authentication level
  AND device meets conditions applying to export operations.
```

User permissions must not be replaced by device permissions, and device status must not be replaced by user roles. A compliant laptop does not make an employee a document approver. A user with approval permissions can also be restricted from a specific operation if the device does not meet that operation’s requirements.

The user–device relationship can be many-to-many: one user with many devices; one shared device serving many people. Do not infer who is acting solely from an “owner” field in an asset inventory.

### Personal devices and shared devices

BYOD is the model where users use personal devices. Asset ownership does not determine the entire trust level: the system must define which functions are permitted, which device facts actually need collection, and which conditions apply.

With shared kiosks or POS terminals, device permissions for operating the machine do not replace the identity of the employee performing business actions. If individual accountability for transactions is required, an appropriate mechanism to identify the operator is needed rather than attributing every action to a shared machine account.

## 7. Example: sensor permitted only to send its own data

A building management platform has two tenants. Sensor `device-42` belongs to tenant A and is granted permission to send temperature for zone Z-1. It does not have permission to read employee records, send data for other sensors, or control actuators.

Authoritative system information:

```text
device_id = device-42
tenant_id = tenant-A
purpose = temperature-sensor
status = ACTIVE
permission = telemetry:publish for device-42 itself
```

Client sends:

```json
{
  "deviceId": "device-42",
  "tenantId": "tenant-A",
  "temperature": 26.5
}
```

The server does not trust `deviceId` and `tenantId` merely because they match expected formatting. It authenticates the credential and then resolves the corresponding device from an authoritative source.

Processing pseudocode:

```text
function publishTelemetry(request):
    credentialIdentity = authenticateDeviceConnection(request.connection)
    device = resolveRegisteredDevice(credentialIdentity)

    requireDeviceActive(device)
    requireCredentialAllowedForDevice(credentialIdentity, device)

    payload = validateTelemetry(request.body)
    requireEqual(payload.deviceId, device.id)
    requireEqual(payload.tenantId, device.tenantId)

    requireDevicePolicyConditions(device, request.trustedContext)
    requirePermission(device.principalId, "telemetry:publish", device)

    persistTelemetry(device.tenantId, device.id, payload.temperature)
    recordDeviceAccessDecision(device, "telemetry:publish", "PERMIT")
```

Authentication and condition-checking functions represent mechanisms implemented per environment. `trustedContext` must be established server-side from verified sources, not a special field the client can populate itself. If posture is needed, the check function must confirm its source, link to the device, and freshness per policy.

If the client changes `deviceId` to `device-99` or tenant to B, the server must deny it. Another design might omit those fields from the client input and attach them from the authenticated device, thereby reducing redundant inputs.

The example demonstrates both RBAC and attribute-based limits: the sensor role provides telemetry publishing permission, while device, tenant, and purpose conditions narrow the scope. Individual sensors do not need platform-wide administrative permissions.

### Authenticating a sensor does not guarantee accurate measurements

A valid credential indicates the request meets the accepted authentication mechanism. It does not prove the sensor is unbroken, untampered, or that measurements reflect the physical world accurately. Data validation, anomaly detection, and measurement quality assurance are additional responsibilities.

If the platform sends commands down to the device, the command-receiving path also needs to authenticate command origin and verify permitted actions. Permission to publish telemetry does not automatically mean permission to issue control commands.

## 8. SSO, OAuth/OIDC, and device status

SSO helps users reach applications within an appropriate trust relationship. It does not prove every device a user uses is managed or meets policy.

If the system uses device claims inside a token, it must know whether the issuer has authority to supply those facts, what the claims mean, and whether they are fresh enough. A valid signature protects source and integrity under the verified mechanism; it does not make stale posture info current.

Do not assume every OIDC token has the same device claims or semantics. The application must verify tokens according to protocol and context, then apply its own policy.

The **OAuth device authorization grant** supports scenarios where a user authorizes an application on a device with constrained input. That flow itself does not prove device hardware is trustworthy, does not replace enrollment, and does not create managed or compliant status.

## 9. Lost, compromised, or disconnected devices

When a laptop or sensor is lost, changing only the user’s password may be insufficient. The device may still hold its own credentials, open sessions, or valid tokens.

Remediation scope may include:

- Disabling the device principal or blocking sensitive actions.
- Revoking related credentials, tokens, and sessions according to system capabilities.
- Updating status sources, caches, and enforcement points such as APIs or brokers.
- Evaluating credentials or other data previously present on the device.
- Restoring or re-registering after the device is processed per procedure.

Revocation latency depends on verification mechanisms and components using stale data. Unexpired certificates or tokens may continue being accepted if recipients do not check revocation status per design. Marking “disabled” in an admin portal must be verified against actual behavior on access paths.

Devices operating offline need dedicated policies for locally stored data, usable permission lifetimes, and synchronization upon reconnecting. An offline device cannot be assumed to have immediately received and executed a lock command from the server. When receiving data after an outage, the system must also handle event timestamps and credential status per defined policy.

## 10. Administration, auditing, and privacy

Permissions to enroll, change tenant, issue credentials, and clear blocked statuses are all sensitive permissions. Someone allowed to view the device list is not implicitly allowed to create new credentials or restore a disabled device.

For privileged devices such as operations workstations or deployment machines, administrative rights must be restricted by purpose and recovery procedures protected. Do not skip checks merely because the device sits on the internal network.

An access event may need to record:

- Stable device ID and appropriate credential reference, without logging secrets.
- User principal if a user participates.
- Workload identity if directly calling software components need to be distinguished.
- Tenant, action, resource, outcome, and correlation ID.
- Relevant posture evaluation source or version when needed to explain decisions.

Do not log private keys, tokens, OTPs, or session cookies. Device information can enable tracking individual activity, especially with BYOD; collection, access rights, and retention periods must be limited to system purposes.

## 11. Scenarios to analyze yourself

| Scenario | What to identify |
|---|---|
| Client sends `managed=true` and gets access to sensitive documents | Self-declared data is treated as authoritative state |
| Valid certificate allows a sensor to read all tenants | Device authentication is confused with broad access permissions |
| Employees share a POS machine, yet every transaction logs only the machine ID | Missing acting-person identity when business needs individual accountability |
| One shared key is issued to all sensors | Hard to distinguish devices and revoke individually during an incident |
| Device is registered, yet security evaluation is too stale | Registered does not substitute for current posture |
| User is locked, yet device continues calling APIs with its own credentials | User and device lifecycles were not handled per access path |
| Device changes tenant while retaining old permissions | Handover process did not fully revoke relationships and credentials |
| Logging in with a passkey is interpreted as the company laptop being compliant | Authenticator is confused with device management relationship and status |

When bringing devices into an IAM model, determine whether the device is a subject or context, what evidence identifies it, and which source is responsible for its status. Then constrain permissions by purpose, tenant, and lifecycle, while keeping user and workload identities clear when they participate together in a request.
