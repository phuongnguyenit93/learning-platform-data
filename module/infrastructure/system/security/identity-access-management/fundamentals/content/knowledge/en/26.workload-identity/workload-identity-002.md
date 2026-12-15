# Service identity

**Service identity** is the identity used to identify a software service when it communicates with other systems. This identity represents the machine principal performing the work, not a developer's personal account, a current IP address, or a self-declared name sent by the service in a request.

In IAM, service identity helps answer three questions: which service is calling, how it proves its identity, and which actions it is allowed to perform on which resources. When these questions are addressed separately, the system can enforce least privilege, audit by service, and rotate credentials without changing the entire access policy.

## 1. Example: an order service calling an inventory service

An e-commerce system has `order-api`, `inventory-api`, and `reporting-worker`. When creating an order, `order-api` needs to ask `inventory-api` to reserve inventory. `reporting-worker` only needs to read data for reporting.

```text
order-api
    | verified identity + reservation request
    v
inventory-api
    | identifies caller as order-api
    | checks permission inventory:reserve
    v
Allows reservation within policy scope

reporting-worker
    | reservation request using its own identity
    v
inventory-api -> denies if not granted the corresponding permission
```

If all three services share a single `"backend-admin"` secret, `inventory-api` only knows the caller possesses that secret, making it difficult to tell which application actually performed the action. A compromised reporting service could also carry permissions meant for the order-processing service.

Service identity allows separating principals and permissions. `order-api` has reservation permissions according to business needs; `reporting-worker` has appropriate read permissions; neither service receives administrative permissions just by being on the internal network.

## 2. Distinguishing identity, credential, and permission

These three components are related but not identical:

| Component | Meaning | Example in this lesson |
|---|---|---|
| Identity / Principal | Which subject is being identified | `order-api` in the production environment |
| Credential / Proof | Data and mechanism used to prove identity | A certificate with proof of holding the private key, or a valid token |
| Authorization policy | What the subject may do and under what conditions | Allowed to invoke the reservation operation of `inventory-api` |

A principal name is not a secret. Knowing the identifier `order-api` must not be enough to impersonate the service. A public certificate is also not a private key: when authenticating with a certificate, the caller must prove possession of the corresponding key according to the protocol.

Conversely, a stolen bearer token can be used by whoever holds it while the token remains accepted, if there is no additional sender binding. Therefore, casually calling a token an “identity” in conversation does not remove the obligation to protect the credential.

An identity typically remains stable across many deployments; credentials can be reissued and rotated frequently. When a certificate for `order-api` expires and is replaced by another certificate for the same principal, business permissions do not automatically need to change with the certificate serial number.

## 3. How does service identity differ from other identifiers?

| Identifier or concept | What does it describe? | Why does it not automatically replace service identity? |
|---|---|---|
| User account | A human signing in or performing business tasks | Autonomous services should not depend on personal credentials |
| Host / node identity | A machine or node running software | One node can run multiple services with different permissions |
| Pod / container ID | A specific execution instance | Changes on restart or scaling; not necessarily a long-term policy principal |
| IP or subnet | Network location of the connection | Addresses can change, be shared, or pass through proxies |
| DNS / service endpoint | Where requests are routed to a service | A resolved name does not by itself prove the serving party is a trusted peer |
| Service account | An account object for software within a platform | Still requires credentials, trust mapping, and permissions at the target system |
| Kubernetes Service | A network object for accessing a set of backends | Not synonymous with a ServiceAccount object or authentication evidence |

This separation is especially important when multiple workloads run on the same machine. If every workload inherits the same permissions from the node identity, a service with low privilege needs could inherit permissions belonging to a service with high privilege needs.

Humans still bear responsibility for governing service identities. The owning team must approve permissions, handle incidents, and retire the identity when the service is decommissioned. However, the administrative owner is not the principal the service uses to call APIs.

## 4. Choosing an appropriate identity scope

An identifying convention can include trust domain, environment, namespace, and service. An illustrative example using SPIFFE structure:

```text
Production:
spiffe://prod.example/ns/orders/sa/order-api

Staging:
spiffe://stage.example/ns/orders/sa/order-api
```

[SPIFFE Concepts](https://spiffe.io/docs/latest/spiffe-about/spiffe-concepts/) describes a SPIFFE ID as a URI identifying a workload within a trust domain; an SVID is a cryptographically verifiable document used by a workload to prove its identity. X.509-SVID and JWT-SVID are related evidence formats. A SPIFFE ID and an SVID are not the same object.

The path `ns/orders/sa/order-api` above is a convention for the example. Not every service identity needs SPIFFE, nor does Kubernetes automatically generate this SPIFFE mapping without configuring the corresponding infrastructure.

### 4.1. Separating by service and environment

The identity of `order-api` should not be shared with `reporting-worker` if the two components have different permissions and lifecycles. Staging identities must also not implicitly receive production permissions merely because they share the same service name.

The full trust scope must be checked. Comparing only the trailing segment `order-api` can cause the system to overlook the difference between production and staging trust domains.

### 4.2. Logical identity and multiple replicas

Multiple replicas performing the same role can share the same logical service identity, while each replica receives its own credentials through the issuance mechanism. This keeps policies stable during scaling without forcing the same private key to be copied to every instance.

When an investigation of a specific instance is needed, logs can supplement deployment, pod/instance ID, software version, and a credential identifier. These details aid traceability; they do not automatically confer permissions simply by appearing in logs or headers.

If two groups of instances require different permissions, the principal boundary must be revisited. An overly broad service identity makes it difficult to revoke one subset or limit incident blast radius.

## 5. How does a service receive credentials?

A trust chain must address initial issuance as well, not just subsequent request verification:

```text
Workload starts
    -> platform verifies execution context
    -> matches identity issuance policy
    -> issues credentials for the appropriate principal
    -> workload uses credentials to call target system
    -> target system authenticates and authorizes
```

Self-declared information such as an environment variable `SERVICE_NAME=order-api` is not sufficient evidence. If any container can change that variable to receive `order-api` permissions, the identity issuance mechanism has lost its trust boundary.

An implementation can rely on information provided by a trusted platform, such as an authenticated node, namespace, service account attached to the workload, and process attributes. Who is allowed to modify deployments, choose a ServiceAccount, or change attributes used for identity issuance is also within the security control boundary.

[SPIRE Concepts](https://spiffe.io/docs/latest/spire-about/spire-concepts/) is a concrete example: a registration entry maps a SPIFFE ID to selector conditions; an agent performs workload attestation to match workload attributes against registered conditions. SPIRE is an implementation within the SPIFFE ecosystem, not a generic name for every service identity mechanism.

Attestation does not by itself prove all application code is benign. The strength of the conclusion depends on the source of evidence, the chosen conditions, and permissions to modify those conditions. If only an easily spoofed attribute is checked, the issued identity can be abused even if the credential is properly signed.

Credentials can be delivered directly to the application, via an agent, SDK, sidecar, or platform identity mechanism. The distribution method must restrict which workloads receive the credential and maintain boundaries between workloads on the same host.

## 6. Example with Kubernetes ServiceAccount

Kubernetes has a ServiceAccount object for processes/workloads. This account belongs to a namespace and is distinct from user accounts. A Pod can be assigned a ServiceAccount via `spec.serviceAccountName`; short-lived tokens via TokenRequest/projected volumes support issuing and rotating tokens. `automountServiceAccountToken: false` can be used to disable automatically mounting credentials into a Pod when not needed. [Source: Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/).

An example of identity assignment intent, not a complete deployment manifest:

```text
Namespace:          orders
Workload:           order-api
ServiceAccount:     order-api

Another reporting workload:
Namespace:          reporting
Workload:           reporting-worker
ServiceAccount:     reporting-worker
```

Three points to distinguish when designing:

1. **A ServiceAccount does not automatically grant administrative permissions.** Permissions are granted according to applicable policies/bindings. The problem with sharing an account is difficulty separating permissions and accountability, not that every default account automatically has high privileges.
2. **Kubernetes RBAC and business API permissions are two separate layers.** Permission to read an object via the Kubernetes API does not automatically allow calling `POST /reservations` on `inventory-api`.
3. **Kubernetes tokens are not automatically accepted by every API or cloud service.** The target system needs a trust relationship and proper verification of issuer, subject, audience, and applicable conditions, or a clearly configured credential exchange mechanism.

If a token is intended only for the Kubernetes API, do not arbitrarily reuse it as an access token for another service. If federation exists, precisely restrict which workloads map to the target identity; mapping an entire namespace or all clusters too broadly can create privilege escalation paths.

Do not bake tokens into images or copy one workload's credentials into another workload to fix authentication errors. When using projected credentials, the application or credential-managing component must handle rotation properly rather than reading once at startup and holding the old version indefinitely.

## 7. Two common communication patterns: mTLS and access tokens

### 7.1. Service authentication with mTLS

With mutual TLS, both sides can authenticate each other based on certificates and proof of possessing the private key. In a SPIFFE-based design, the workload identity is extracted from the certificate according to X.509-SVID rules and checked against the appropriate trust bundle.

For `order-api` calling `inventory-api`, both sides must confirm the expected peer. Checking only “certificate signed by a trusted CA” is insufficient for application policy if that CA issues certificates for many different services.

After authenticating the caller as `order-api`, `inventory-api` must still check the reservation permission. A successful mTLS handshake does not automatically allow every action, nor does it indicate which end user initiated the request.

### 7.2. Client authentication and obtaining an access token

A service can authenticate with an Authorization Server to obtain an access token for a target API. The client credentials grant in [RFC 6749, section 4.4](https://www.rfc-editor.org/rfc/rfc6749.html#section-4.4) is intended for confidential clients, with access permissions controlled or arranged in advance. This flow is not proof that an end user just signed in or authorized every operation.

```text
order-api -- client authentication --> Authorization Server
order-api <-- access token ----------- Authorization Server

order-api -- access token -----------> inventory-api
                                       verifies token and permissions
```

`inventory-api` checks the audience intended for itself, a trusted issuer, validity, and permissions according to the accepted token profile. Do not use a token whose audience belongs to another service merely because it shares the same issuer.

According to [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705.html), mTLS client authentication with the Authorization Server and certificate-bound access tokens are distinct mechanisms that can complement each other. Using mTLS at the token endpoint does not by itself prove the API checks token certificate binding. To prevent stolen tokens from being used via this mechanism, both the issuer and the resource server must enforce the corresponding binding.

## 8. Applying least privilege to service identity

A conceptual policy for the example can be written as follows. This is YAML illustrating authorization intent, not syntax for Kubernetes, SPIRE, or a specific policy engine.

```yaml
principal: spiffe://prod.example/ns/orders/sa/order-api
target: inventory-api
allow:
  - inventory:reserve
conditions:
  environment: production
  trustedOrderContextRequired: true
```

The policy must be enforced using verified data, without trusting an `environment` value or order details arbitrarily declared by the caller. The example above does not grant permissions to export all inventory, delete warehouses, or administer users.

When designing RBAC or ABAC for services, you should identify:

- Target services and the genuinely necessary set of actions.
- Data scope such as tenant, region, or resource type.
- Where context conditions come from and who is allowed to change them.
- Permission to request new tokens/credentials and permission to use them downstream.
- Approving parties, review schedules, and revocation conditions.

Do not grant all principals in the same trust domain full permission to call one another. The trust domain defines the basis for verifying identity; policy must still select which identity may perform which action.

### Service identity and end users

When a user places an order, the chain may look like:

```text
User -> order-api -> inventory-api
```

Service identity proves that `order-api` is the direct caller. It does not by itself prove the user is authorized to place an order for any arbitrary tenant. If the operation requires user or delegation context, that context must be passed and verified via an appropriately trusted mechanism, keeping the actor identity and the business subject separate.

Do not trust `X-User-Id`, `X-Service-Name`, or `X-Tenant` from external requests as authentication proof. If a proxy forwards verified identity context, the backend should accept it only over a trusted path and prevent callers from bypassing the proxy or injecting the same headers themselves.

## 9. Lifecycle management and handling compromised credentials

Service identity must be managed as an IAM asset with an owner, not a secret configuration created once and forgotten.

| Stage | Items to define |
|---|---|
| Registration | Service, owner, environment, credential issuance criteria, and purpose |
| Authorization | Required resources/actions, approvers, and data scope |
| Credential issuance | Which workloads qualify and where keys/tokens are protected |
| Operation | Automated credential rotation, expiration monitoring, auditing, and permission reviews |
| Incident | Blocking new issuance, blocking the appropriate credential or principal, and assessing downstream impact |
| Decommissioning | Removing permissions, issuance/federation bindings, and remaining credentials |

Short-lived credentials reduce the time a leaked copy can be used, but they do not eliminate an incident by themselves. If a compromised workload can still continuously request new credentials, merely waiting for the old credential to expire will not stop the attacker.

When stopping a compromised instance, assess whether the individual instance/credential can be blocked or whether the entire principal must be stopped. The impact depends on issuance design, sharing boundaries, and revocation enforcement mechanisms. If tokens are verified locally or authenticated connections remain open for long periods, the remaining acceptance window must be accounted for.

Rotation must also be handled in running processes. Replacing a certificate file while the application still holds the old credential in memory does not guarantee a switch to the new credential. Do not handle expiration errors by disabling certificate verification, accepting any issuer, or using a system-wide fallback secret.

## 10. Proxy, node, and identity platform boundaries

In many systems, a sidecar or gateway performs mTLS on behalf of application code. In such cases, it must be clear where authentication terminates and how identity reaches the authorization decision point.

```text
Caller -> authenticating proxy -> business application
          verified principal
               |
               +-- forwards context over a protected path
```

If the application still exposes a port where external callers can connect directly and self-declare a principal, proxy authentication can be bypassed. If the proxy proves only the gateway's identity, the backend must not implicitly infer the original service's identity without a mechanism to pass trustworthy evidence.

Nodes, identity-issuing agents, and deployment permissions are also part of the trust chain. Someone with permission to assign a privileged ServiceAccount to their workload or modify identity issuance registrations can take over a principal without stealing an existing credential first.

Therefore, permissions to create workloads, modify identity issuance policies, read credentials, and administer the platform must be restricted and audited separately. Service identity does not replace workload isolation, host protection, or software supply chain controls.

## 11. Scenarios to verify

The cases below are test suggestions for a design, not a report executed against a specific system.

| Scenario | Expected result |
|---|---|
| Production `order-api` with valid credential and reservation permission | Allowed to perform the action within permitted data scope |
| `reporting-worker` invokes the reservation operation | Denied if not granted that permission |
| Caller sends only the header `X-Service-Name: order-api` | Not considered authenticated |
| Staging credential used in production | Denied by trust/policy boundaries |
| Valid certificate of another service | Does not automatically receive `order-api` permissions |
| Validly signed token with the wrong audience | Denied at the API that is not the intended recipient |
| Co-located workload on the same node requests `order-api` identity | Denied if issuance conditions are not met |
| Replica is replaced or scaled out | Receives proper identity/permissions via issuance process without manual secret copying |
| Credential rotated while process is running | New connections/requests use valid credentials as designed |
| Disabling a credential issuance path after an incident | No unintended issuance paths remain; old credentials handled within defined window |
| Caller bypasses proxy and calls backend directly | Cannot pass identity and authorization checks |
| Valid service requests resources of another tenant | Allowed only if verified business policy permits it |

Logs should help answer which service called which service, in which environment, performing which action, and which policy version drove the access decision. Instance and credential identifiers can be included for investigation, but private keys or literal tokens must not be logged.

## 12. Self-check questions

**Does the name `order-api` in a request prove the caller is that service?** No. A name is a self-declared identifier unless bound to evidence and a trusted source.

**Is a service identity a certificate?** No. The identity is the principal; a certificate paired with proof of key possession can be one way to prove that principal.

**Does successful mTLS mean every API call is permitted?** No. Peer authentication and action authorization are two distinct responsibilities.

**Does a Kubernetes ServiceAccount automatically grant permissions in business APIs or the cloud?** No. Separate trust relationships, mappings, and policies are required at the target system.

**Can multiple replicas share the same service identity?** Yes, if they share the same role and permission scope. Proper credential management and instance traceability are still needed; this does not imply copying the same private key.

**Are short-lived credentials enough when a workload is actively compromised?** No. New credential issuance must be stopped, permissions addressed, and ways to block still-accepted credentials or active connections determined.
