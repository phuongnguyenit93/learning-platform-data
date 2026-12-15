# Service Account Credentials

## 1. What Does a Service Account Use to Prove Identity?

A report-generation service needs to read data from an internal API every night. The API cannot simply trust a self-sent `caller=report-service` string from the caller. It needs proof to establish that the request genuinely comes from a party authorized to represent that service account.

A **service account credential** is the information or proof that software uses during authentication as a service account. A credential may be a password, client secret, access key pair, private key, certificate with a private key, or token. How each component is used and its sensitivity depend on the authentication mechanism.

A service account is an identity serving software operations, not the secret string itself. One account can have multiple credentials, and credentials can be rotated while the identity and permissions bound to the account remain unchanged.

Three layers must be distinguished in IAM:

| Layer | Question | Example |
| --- | --- | --- |
| Identity | Who is the software representing? | Service account `report-reader-prod` |
| Credential | What is the authentication proof? | An access token issued to that service account |
| Permission | What is the identity allowed to do? | Read reports belonging to a specific resource group |

Knowing an account name does not equate to being able to authenticate. Holding a valid credential does not equate to permission to perform all operations. The target service must authenticate the credential and then check permissions for the specific request.

## 2. Common Credential Forms

### 2.1. Service account passwords

Some systems authenticate using an account name and password. For machine accounts, passwords should be randomly generated and managed by software-oriented mechanisms, rather than using a project name or a human-memorable password.

A frequent issue is not merely weak passwords, but passwords copied across many configuration files and environments. When rotation or revocation is needed, the organization no longer knows every place using them.

A service account password should not become a shared password for an entire operations team. Administrators must use personal identities and controlled administrative mechanisms to preserve traceability.

### 2.2. Client secrets

In client authentication mechanisms, an application may have a client identifier and a client secret. The client identifier is typically used to identify the client, while the client secret is the part requiring secrecy. Do not assume every value named `client_id` is secret, or that knowing `client_id` alone is enough to authenticate.

A token-issuing system can accept valid client credentials and issue an access token for the application to call APIs. There are then two different credential usages:

```text
Application -- client credential --> Token issuing system
Application -- access token -----> Resource API
```

A client secret is not automatically a credential accepted by the resource API. Conversely, an access token issued for an API does not automatically allow the application to manage client configuration.

### 2.3. Access keys and secret keys

Some platforms issue a credential set consisting of a key identifier and a corresponding secret. The identifier helps the verifier look up validation info; the secret is used per the system's protocol, such as generating a request signature.

If temporary credentials include an additional session token, the application must manage the entire set as a single unit. Never mix an access key from one issuance with the secret or session token from another issuance.

Identical field names do not guarantee two platforms use the same signing mechanism. Applications should use appropriate authentication libraries rather than assembling strings manually or inventing signature algorithms.

### 2.4. Key pairs and certificates

With asymmetric mechanisms, a private key is used to produce proof of key possession; a public key or certificate helps the verifier check that proof under a trust model.

The private key is the part that must be protected. Public keys and public certificates are not secrets equivalent to private keys, yet modifying them in a trust configuration remains a sensitive operation. An actor with permission to alter trusted public keys can introduce their own key into the system.

In mTLS, the caller presents a certificate and proves possession of the corresponding private key during the handshake. Simply copying a public certificate is not enough to impersonate a service account. Conversely, if a private key is compromised, a long certificate validity period can extend the window of risk.

A credential file containing a private key may simultaneously contain the account name, key ID, and issuing system address. Do not treat the whole file as harmless configuration data simply because it includes many public fields.

### 2.5. Tokens

An access token can be an opaque string or a structured token. With a bearer token, whoever holds the token can present it to request access within the scope where the token is accepted. Some designs bind tokens to keys or channels, but you must not assume every token has this anti-replay/copy-resistance property.

A signed token does not mean its payload is encrypted. Decoding the payload to read claims is not token validation. The receiving party must perform the full verification workflow appropriate to the token type.

| Credential form | Component requiring special protection | Typical risk |
| --- | --- | --- |
| Account name and password | Password | Copied into configuration or shared across multiple systems |
| Client identifier and client secret | Client secret | Used to request additional tokens while the issuance path remains open |
| Access key and secret key | Secret and sensitive session components | Used to sign requests outside the intended workload |
| Certificate and private key | Private key; permission to change trust config | Caller impersonation or injection of unauthorized keys into trust |
| Bearer access token | Token | Replayed while still valid |

## 3. Long-Lived Credentials, Short-Lived Credentials, and Managed Identities

Long-lived credentials typically have extended lifespans and require explicit distribution, rotation, and revocation processes. Short-lived credentials expire much sooner and are usually re-acquired automatically using another identity source.

Lifespan and access permissions are two independent dimensions. A system-wide administrative token valid for a few minutes can still cause major impact. A secret restricted to reading a single resource still needs protection despite its narrow permissions.

In a platform-managed identity model, an application can obtain tokens from a credential provider interface without holding a long-lived private key or client secret itself. Identity federation can also let a workload present proof issued by a trusted platform to receive credentials for a target system.

This does not mean the system operates without authentication or without credentials. It means part of identity management and proof is delegated to the platform or federation mechanism. Source tokens, identity endpoints, agents, and token-request permissions remain components requiring protection.

For example, a container-platform service account and a cloud-system service account may be two different principals. Federation configuration defines which source principal is allowed to receive credentials representing the target principal. You cannot simply give two accounts the same name and treat them as the same identity.

## 4. Usage Flow from Workload to Resource

```mermaid
sequenceDiagram
    participant W as Workload
    participant P as Credential provider
    participant I as Authentication or issuing system
    participant R as Resource API
    W->>P: Request credential for specific context
    P->>I: Authenticate using permitted identity source
    I->>I: Verify permission to obtain credential
    I-->>P: Credential with scope and lifetime
    P-->>W: Usable credential
    W->>R: Business request with credential
    R->>R: Authenticate caller and evaluate permissions
    R-->>W: Result or denial
```

Not every system requires a token exchange step. A service may authenticate directly to a resource using mTLS or another mechanism. The diagram illustrates an issuance-based model to make clear that **permission to obtain a credential** and **permission to use a resource** are two separate control points.

An application must obtain credentials for the right context: account, environment, tenant, audience or target resource, and permission scope. A token for a storage API is not automatically suitable for an administrative API, even if both are called from the same process.

In multi-tenant applications, caching credentials solely by service account name may be insufficient. Cache keys must reflect every attribute that alters the credential's identity or scope. Otherwise, one tenant's request could mistakenly receive a credential intended for another tenant.

## 5. Who Has Permission to Use or Create Credentials?

A service account might only hold data-read permissions, yet anyone with permission to create credentials for that account can act on its behalf. Therefore, controlling the account's own permissions is not enough; credential-related operations must also be controlled.

The following permissions must be evaluated individually according to platform capabilities:

- Reading a stored secret.
- Creating a new key or client secret.
- Requesting a token on behalf of a service account.
- Attaching a service account to a workload.
- Modifying trusted identity sources for federation or impersonation.
- Modifying roles and permissions attached to a service account.

For example, a developer might be unable to read a production secret yet still hold permission to deploy an arbitrary workload running under a production service account. That workload can obtain credentials and exercise the account's permissions. The actual boundary then lies in deployment and identity-attachment permissions, not solely in secret-read permissions.

Similarly, a well-protected secret vault does not solve the issue if too many people hold permission to create additional keys for the same account. IAM assessments must trace every path that enables a party to act as a service account.

## 6. Provisioning and Storing Credentials

### Identity and accountability before creation

Before issuing a credential, determine which workload it serves, which environment it runs in, which resources it must access, and who is accountable for it. The owner is an individual or team capable of deciding on the account lifecycle, not merely an active email address.

Service accounts should be separated along meaningful work and environment boundaries. Sharing a single account across backup jobs, websites, and deployment pipelines expands the impact of a leaked credential and hinders log attribution.

### Choosing storage according to usage mechanism

If long-lived secrets must be stored, a secret management store can provide access control, versioning, auditing, and rotation support. However, the workload still needs an authentication mechanism to read the secret. If another secret in source code is used to unlock the secret store, the system merely shifts the bootstrap problem elsewhere.

Practical guidelines include:

1. Prefer workload identity or appropriate credential provider mechanisms when supported by the system.
2. Distribute credentials only to processes that genuinely need them.
3. Avoid embedding credentials into source code, container images, artifacts, or sample files.
4. When using files, restrict read permissions, mount scope, backup destinations, and retention duration.
5. Where possible, avoid exporting private keys out of managed key stores; allow only controlled signing operations.

Putting a secret in an environment variable does not automatically make it safe. Depending on the environment, secrets can still surface in dumps, support tools, or process inspection data. You must evaluate the entire delivery path and every party able to read that value.

### Avoiding leaks through observability channels

Do not log headers containing tokens, passwords, private keys, entire credential files, or URLs with embedded access permissions. Redacting at the final UI is insufficient if raw logs, traces, or error-collection systems already ingested the secret earlier.

Account identifiers, non-secret credential IDs, or system-generated correlation IDs can be used to aid investigations. Do not arbitrarily pick a substring of a secret as an identifier; use the identifier field provided by the credential mechanism or a specifically designed mapping.

## 7. Rotating Credentials Without Service Disruption

**Rotation** is replacing an active credential with a new one on a schedule or during an incident. Rotation does not automatically alter the service account's identity, nor does it automatically alter the account's permissions.

A workflow with an overlap window may include:

1. Create a new credential via a party with appropriate provisioning permissions.
2. Distribute the new version to intended workloads.
3. Let applications load the new credential via a safe mechanism.
4. Confirm relevant instances and jobs have switched to the new version.
5. Disable the old credential.
6. Monitor authentication errors and complete deletion of the old version when appropriate.

The ability to keep two credentials active simultaneously depends on the platform. If a system permits only one active password, a coordinated update plan or another platform-supported transition mechanism is required. Do not blindly apply an overlap workflow to a system that does not support it.

The overlap window must have a limit. Creating a new key every month without revoking old keys only increases the number of abusable credentials over time.

### Applications must actually pick up the new credential

Updating a secret in a store does not guarantee running processes already use the new value. Some applications read config only at startup; some clients keep credentials cached in memory; connection pools may continue using previously authenticated connections.

Before disabling the old version, verify the application's reload behavior. Use a provider that supports updates, read versions when establishing new connections, or redeploy through a verified workflow. Do not overwrite parts of a credential set piecemeal while other threads are reading; replace the entire credential set atomically.

When short-lived credentials are issued automatically, renewal occurs continuously. Refresh ahead of expiration, jitter timing across instances, and avoid multiple threads simultaneously requesting the same credential. Still distinguish obtaining a new token from rotating the underlying root secret or key used to request tokens.

## 8. Revoking and Handling Compromised Credentials

The actions below are related but not equivalent:

| Action | Outcome to verify |
| --- | --- |
| Remove secret from config file | Copies elsewhere and credentials on the authentication side may still remain valid |
| Disable a key | New requests using that key are rejected per system behavior |
| Block permission to issue new tokens | Already-issued access tokens may remain usable until expiration or revocation |
| Revoke tokens or sessions | Receivers must have an enforcement mechanism and latency to reflect revocation status |
| Disable service account | Impact depends on platform, caches, and resource authentication mechanisms |
| Remove resource permissions | Must consider where permissions are evaluated and whether permissions are embedded in credentials |

Do not assume that "deleting a private key immediately invalidates all old access tokens." The key may only have been used at the token-request step. Already-issued tokens have their own lifecycle and verification checks.

Similarly, credential expiration or account locking does not necessarily terminate all open connections. Database sessions or long-lived connection channels may follow separate policies for re-evaluation and termination.

When credential exposure is detected, identify the exact exposed artifact, stop further usage, and block new issuance via the compromised path. Then review past activity, especially actions creating additional credentials, changing permissions, or transferring data. Rotating credentials while leaving a compromised workload untouched can lead to immediate exposure of the new credentials.

If a secret was ever committed to a repository, removing it from a new commit is not revocation. Clones, history, CI logs, and artifacts may already contain copies. The credential must be handled on the authentication side while also remediating the leak source.

## 9. Service Account Credentials Do Not Implicitly Represent End Users

When an application calls an API using a service account, the API generally sees the identity of the application or service. That does not prove which end user requested the operation.

For example, a web app uses a service account with permission to read data across multiple departments. If a user is only allowed to view Department A's data, the application must still enforce user authorization before calling the API. Simply sending a `userId` field in a request does not establish trustworthy delegation proof.

When business logic needs to act on behalf of a user, a proper delegation mechanism or user permission check must be designed, recording both actor and subject where the model supports it. Do not turn a service account into a bypass around user policies.

Machine accounts typically authenticate automatically without interactive MFA prompts per call. This does not mean account administrative actions can skip strong controls. Permissions to create keys, modify trust, grant permissions, and allow impersonation must be managed separately, potentially including strong administrator authentication and organizational approval.

## 10. Design Example for a Reporting Service

Suppose a system has two environments: staging and production. Each environment uses its own service account. The production service only needs to read reporting datasets; it does not need to create users or modify IAM policies.

Conceptual design:

```text
Workload: report-worker
Environment: production
Service account: report-reader-prod
Initial authentication source: platform-verified workload identity
Credential used with resource: time-limited access token
Target resource: reporting-api
Permissions: read designated reporting datasets
Account credential management permissions: separated from workload runtime permissions
```

The application acquires credentials through a provider rather than passing raw secrets through multiple business layers:

```text
runReport(reportRequest):
    authorizeBusinessRequest(reportRequest)

    credential = provider.getValidCredential(
        identity = "report-reader-prod",
        audience = "reporting-api",
        permissionContext = reportRequest.allowedDataset
    )

    result = reportingClient.readDataset(
        reportRequest.allowedDataset,
        credential
    )

    auditReportResult(result, do not log credential)
    return result
```

This is pseudocode illustrating responsibilities, not an API for a specific SDK. Business checks inside the application do not replace authentication and authorization at the target API. Nor does a `permissionContext` parameter create permissions on its own; the issuer and resource must enforce corresponding policies.

Operators track token issuance and data access using the account identifier and correlation IDs. If staging is compromised, staging credentials must not be accepted to obtain the production identity. Separating accounts and constraining issuance sources keeps this boundary clear.

## 11. Common Design Pitfalls

| Pitfall | Consequence | Appropriate handling |
| --- | --- | --- |
| Using one account for all services and environments | Large blast radius, difficult caller attribution | Separate identities by work boundaries and trust levels |
| Storing secrets in images or source code | Credentials travel with every artifact copy | Separate credentials from artifacts; issue at runtime through managed mechanisms |
| Restricting only secret-store read access | Misses permissions to create keys, request tokens, or attach accounts to workloads | Inventory all paths capable of representing the account |
| Creating new credentials while keeping old ones indefinitely | Number of valid credentials grows over time | Set rotation completion deadlines and confirm revocation of old versions |
| Treating signed tokens as encrypted | Sensitive claims can be read | Minimize data inside tokens and protect the entire token |
| Assuming a new access token revokes old tokens | Stolen tokens can still be used | Design and verify revocation mechanisms independently |
| Automatically falling back to an admin secret when a token expires | Operational errors turn into privilege escalation | Retry within bounds and deny operations when valid credentials are missing |
| Equating a service account with end users | Skips business-level authorization checks | Explicitly define service identity and user delegation mechanisms |

## 12. Criteria for Evaluating a Credential Design

An operable design must clearly answer: which identity the credential belongs to, who may issue or read it, how the workload receives it, which resources accept it, which permissions apply, and what its actual lifetime is.

The lifecycle must also have a clear termination path. You must know how to rotate credentials so applications actually load the new version, how to prevent use of the old version, how to block new issuance when a workload is compromised, and how to identify remaining sessions. Crucial verification checks are that wrong-audience credentials are rejected, the account cannot read out-of-scope resources, old credentials stop working after the designed revocation step, and logs contain no secrets.

Service account credentials should therefore be managed as delegated authority for a machine identity. Protecting secret strings is one part of the job; governing who can represent it, issuance paths, permission scopes, and the entire lifecycle is what determines the system's access boundaries.
