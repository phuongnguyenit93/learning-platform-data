# Capability

## 1. What is a capability in access control models?

A **capability** is an unforgeable reference or credential of authority that both designates an object and authorizes performing a set of operations on that object. In a capability-based system, a subject exercises rights through a capability recognized by the enforcement mechanism.

For example, a download service might accept a capability authorizing:

```text
Download the exact report report:acme/R-824/version/7
via download-service
within the granted time window.
```

The user does not merely send a report ID and ask the service to look up broad permissions to process it. They present an authorization credential scoped to that operation.

A capability can be pictured as a scoped key: which door the key opens and what it allows doing must be defined. However, this analogy has limits. A digital token can be copied, a kernel-managed reference may not be exportable as a string, and a capability may additionally require proof of possessing a holder’s key.

The seL4 documentation describes a capability as an unforgeable token for accessing an object, analogous to a pointer paired with access rights. In seL4, the kernel protects and controls how those capabilities are used. [Source: seL4 — Capabilities](https://docs.sel4.systems/Tutorials/capabilities.html).

This article uses “capability” in the sense of an authorization model. It does not treat every API field named “capability”, every login token, or every object ID as a resource-protecting capability.

## 2. Core properties to understand

### 2.1. Designates the object and carries authority

An ID such as:

```text
report:acme/R-824/version/7
```

designates the object. Knowing this ID does not prove permission to download the report.

A capability pairs that object with rights:

```text
object = report:acme/R-824/version/7
operations = { download }
```

The enforcement mechanism must ensure a user cannot swap the object for another report or add a `delete` operation and still have it accepted.

In an object-capability model, a reference can both locate the object and serve as the basis for invoking the provided operations. For tokens sent over a network, the resource server must verify the token and match it against the actual request.

### 2.2. Unforgeable does not mean a random-looking string alone

A capability must be protected by a mechanism that unauthorized parties cannot forge or tamper with to expand rights.

Depending on implementation, that mechanism can be:

- A reference managed by the runtime or kernel.
- A secret handle generated with sufficient unpredictability and looked up in server state.
- A credential carrying a signature or authentication code verified by the resource server.
- A delegation mechanism with derived proofs verified under deterministic rules.

A JSON object with `allow=true` or a Base64 string does not inherently possess this property. Base64 is only a representation encoding; it provides neither integrity nor confidentiality.

### 2.3. Permissions are constrained by interface or conditions

A capability may allow only reading an object, writing a data region, sending messages to an endpoint, or performing a specific business action.

Other constraints may include time, audience, resource version, recipient, or an authorized key. Not every capability supports every constraint; constraints must actually be supported and enforced by the protection mechanism.

A capability for `download` does not automatically allow `edit`, listing all reports, or minting new capabilities. Those actions must be granted separately if business requirements demand them.

### 2.4. Enforcement is part of the model

If a token accurately states “read R-824 only” yet the backend allows using it to read any report, the system is not enforcing capability boundaries.

Similarly, passing a narrow reference to a service does not help if the service discards that reference and uses an administrative credential to operate arbitrarily on a client-supplied ID.

Protection properties do not reside solely in token format. They depend on the entire path of exercising authority.

## 3. Common forms of capabilities

### 3.1. Protected object reference

A component is handed only the read interface of an object:

```text
ReadableReport
    download()
```

The component receiving the reference does not inherently acquire `delete()` or `grantAccess()` operations unless those authorities are provided through another path.

This is the object-capability idea expressed at the interface level. Merely declaring a Java interface does not create a sandbox by itself. If the component can still obtain broad credentials, access a global repository, or reach the full object through another path, interface restriction is insufficient to guarantee isolation.

### 3.2. Opaque handle

The server issues an unpredictable value:

```text
capability_handle = <opaque-secret-value>
```

The server stores the mapping from handle to object, operations, expiration, and state. When the handle is presented, the server looks up the corresponding rights.

The advantage is per-handle inspection and revocation on the server. The tradeoff is needing reliable state access and managing cache or replica freshness.

Opaque does not mean harmless. If it is a bearer handle, anyone obtaining the value can exercise it under the granted conditions.

### 3.3. Verifiable credential

The server can issue a token containing permissions and conditions protected by a signature or MAC. The recipient verifies it before use.

This design can reduce per-token lookups against the issuing store. However, if rapid revocation, replay prevention, or use-count limits are required, the system still typically needs state or an additional coordination mechanism.

Being signed does not mean the content is encrypted. For tokens with readable payloads, do not place sensitive data inside merely assuming users will not inspect it.

### 3.4. Capability-bearing links

A signed URL can authorize an operation on an object for a limited duration. For example, AWS describes S3 presigned URLs as bearer tokens capable of granting access according to the signer’s permissions and URL parameters. [Source: Amazon S3 — Download and upload objects with presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html).

This is a concrete example of a capability-like mechanism. Do not conclude that every URL is a capability, or that every signed URL shares the same revocation and scoping mechanisms.

## 4. How does a capability differ from ACL, RBAC, and ReBAC?

| Approach | Typical basis used in decisions | Example |
|---|---|---|
| ACL | Permission entries attached to a resource and identity | Lan has `read` on report `R-824` |
| RBAC | Roles and permissions within a corresponding scope | Anyone with role `Auditor` may read audit reports |
| ReBAC | Relationships and permitted permission-derivation paths | Members of the Audit group may view project reports |
| Capability | Authority represented by a valid capability | The presenter of the capability may download the exact granted report |

This is a difference in how authority is expressed and enforced, not a requirement that every system pick only one model.

An IAM architecture can use ReBAC to verify whether Lan may request a report export. Once permitted, the system issues a narrow capability for a worker to download one report artifact. The download service verifies the capability rather than giving the worker permission to read all of Lan’s reports.

```text
Relationship or role
    → determines who may request a scoped grant
    → issues capability
    → enforces operation per capability
```

Capabilities also do not eliminate the need for identity authentication. A system may still need to know who requested issuance, who uses it, or require binding the token to a recipient. The distinction is that authority for the operation is represented and passed via the capability under that design.

Do not equate a capability with an arbitrary access token. A token may carry only identity or roles for the server to evaluate policies afterward. Examine what rights the token actually designates and how the resource server uses it.

## 5. Bearer capabilities vs. key-bound authority

### 5.1. Bearer: whoever holds it can use it

With a bearer token, the holder can present the token to exercise rights without proving possession of a separate corresponding cryptographic key. RFC 6750 defines this property for bearer tokens and requires protecting them from disclosure in storage and transit. [Source: RFC 6750 — Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750).

For example, a bearer capability allows downloading `R-824` for five minutes. If Linh obtains the worker’s token, Linh can download within the remaining valid scope unless additional conditions block it.

Adding `recipient=user:worker` to the payload does not create binding by itself. The server must verify trusted evidence that the presenter is actually that recipient.

### 5.2. Proof of possession: proving key custody

A token can be bound to a public key. The presenter must provide valid proof of holding the corresponding private key.

In OAuth, DPoP is an application-level sender-constraining mechanism. It binds tokens to a key and requires protocol-level proofs, helping reduce the usability of a stolen token without the corresponding key. [Source: RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449).

Do not reduce this mechanism to “just send an extra public key”. The server must validate the binding and proof per the protocol, including request bindings and replay protections.

Proof of possession also does not turn a malicious workload into a safe one. If an attacker controls the component authorized to use the key, they can instruct it to generate proofs or act within that scope.

### 5.3. Forbidding further delegation differs from preventing token forwarding

A business flag saying “do not delegate” can stop an API from minting child capabilities. It does not necessarily prevent the holder of a bearer token from copying the token to someone else.

Restricting forwarding requires appropriate mechanisms such as holder binding, keeping capabilities inside a controlled environment, or restricting how references are transmitted. Be explicit about whether the system forbids issuing a new delegated grant or protects against reusing the same secret.

## 6. End-to-end example: downloading an exported report

### 6.1. Business problem

Lan is permitted to generate an export of Acme’s report `R-824`. A worker needs to download export version 7 to feed a processing pipeline.

If the worker is given credentials to read every report in the tenant, it holds far more authority than the current job needs. If the worker fails or is compromised, the blast radius can be large.

We choose an illustrative design:

1. The authorization service verifies Lan may request an export of `R-824`.
2. The system creates or resolves an export artifact with a stable version ID.
3. The service issues a capability scoped solely to downloading that exact version.
4. The worker presents the capability to `download-service`.
5. `download-service` verifies the capability and returns only the corresponding content.

Here, permission to read the report source to generate an export and permission to download the exported file are two distinct actions. The download capability does not automatically permit the worker to request a new export or read source data.

### 6.2. Illustrative payload

Data inside a capability token might be structured as follows:

```json
{
  "capability_id": "cap-r824-v7-01",
  "issuer": "export-authority",
  "audience": "download-service",
  "resource": "report:acme/R-824/version/7",
  "operations": ["download"],
  "not_before": "2026-11-26T02:00:00Z",
  "expires_at": "2026-11-26T02:05:00Z"
}
```

These field names are an illustrative schema, not a token standard defined by this article. This JSON is not yet a trustworthy credential: it must be protected and verified by the chosen issuance mechanism.

Meaningful constraints:

- Only a trusted issuer may grant authority to `download-service`.
- The token is used at the intended audience.
- `resource` encompasses tenant, report, and version.
- Only the `download` operation is included.
- Authority is valid only within the granted time window.

Choosing an immutable version avoids ambiguity between “content authorized at issuance time” and “all future content under the same report ID”. If an application wants to grant access to the current mutable version rather than a fixed version, that is a different policy and must be explained.

### 6.3. Accepted vs. rejected requests

| Request | Outcome in illustrative design | Reason |
|---|---|---|
| Download `R-824` version 7 at the right service, unexpired | May be permitted after all checks pass | Correct object, action, and conditions |
| Download `R-824` version 8 | Denied | Resource version mismatch |
| Download `R-825` | Denied | Different report |
| Delete `R-824` version 7 | Denied | `delete` operation absent |
| Present token at `billing-service` | Denied | Audience mismatch |
| Modify `expires_at` to extend lifetime | Denied | Integrity evidence no longer valid |
| Use after expiration | Denied | Outside granted window |
| Use before `not_before` | Denied | Not yet valid |

The first row is only a conditional outcome. A token may still be denied if it has been revoked or fails another constraint actually implemented by the system.

## 7. Issuing capabilities: where initial authority is established

Capabilities do not originate from a user filling in a resource ID. An issuer must hold authority to mint them and must check who may request issuance according to policy.

Issuance flow pseudocode:

```text
principal = authentication.requireVerifiedPrincipal()
request = parseExportDownloadRequest()

report = reports.resolveCanonicalResource(request.reportId)
authorization.require(principal, "request_export_download", report)

artifact = exports.resolveAuthorizedVersion(report, request.version)

rights = issuancePolicy.limitTo(
    resource = artifact.canonicalResource,
    operations = { "download" },
    audience = "download-service",
    lifetime = allowedLifetime
)

capability = trustedIssuer.issue(rights)
audit.recordIssuance(principal, capability.id, rights)

return capability
```

This describes responsibilities, not cryptographic implementation code.

The issuer must not let the client freely pick arbitrary operations, audiences, or lifetimes without bounds. If the client sends a resource from another tenant, the backend must resolve it against the real object and its policy.

The issuer’s own authority must also be bounded. An issuer dedicated to minting report-download capabilities should not automatically be recognized by a resource server as authorized to grant account-administration rights merely because they use the same token format.

If multiple issuers exist, explicitly configure which issuer is trusted for which resource domain, operations, and token types. “Valid signature under any trusted key” is not a complete authorization criterion.

## 8. Verifying capabilities at the point of use

A verifier must bind the credential to the actual request:

```text
request = parseAndCanonicalizeRequest()
capability = verifier.verifyTrustedCredential(request.presentedCapability)

requireExpectedIssuer(capability)
requireExpectedCredentialType(capability)
requireAudience(capability, thisService)
requireWithinValidityWindow(capability, trustedClock.now())

requireExactResourceMatch(capability.resource, request.resource)
requireOperationAllowed(capability.operations, request.operation)

verifyAdditionalCaveats(capability, request)
verifyHolderBindingIfRequired(capability, request)
verifyRevocationOrUsageStateIfRequired(capability)

performOperationOnTheVerifiedResource()
```

These functions are pseudocode. Specific checks depend on capability type, but declared constraints must not be skipped.

### 8.1. Keep the checked resource and the used resource identical

If the server verifies permission on `R-824` and then reads a different client-supplied file path, the request can escape capability boundaries.

Normalize identifiers and map objects consistently. For object storage, databases, or file systems, the final operation must use the verified target object, not an untrusted value substituted afterward.

### 8.2. A valid signature is not enough

For signed tokens, you must also check token type, issuer, audience, lifetime, and matching rights. A login token must not be accepted as a report-download capability merely because both verify under the same key.

If using JWTs, apply appropriate verification libraries and settings, including algorithm restrictions and claim validation for the intended purpose. RFC 8725 discusses these requirements as well as preventing token confusion across contexts. [Source: RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725).

Do not hand-roll signatures or invent a custom token scheme solely from the JSON example in this article.

### 8.3. Missing conditions or verification errors must be handled explicitly

Inability to verify rights, missing required conditions, or unreachable revocation state should not silently evaluate to allow.

If a system intentionally accepts tokens during a disconnect window, that is a deliberate availability and stale-authority tradeoff that must be designed upfront. It must not emerge accidentally from an exception `catch` block.

## 9. Delegation and attenuation: passing authority without expanding it

### 9.1. Delegation is passing authority onward

A component may need to hand off part of a job to another component. For example, a report-processing worker wants to grant a subprocess permission to download a single file.

Do not hand over administrative credentials or all of a user’s rights just to complete this small step. If the capability mechanism supports delegation, a capability scoped to the delegated work can be created or passed.

Delegation is not a mandatory property of every token. A system may allow only the issuer to mint new rights while forbidding recipients from creating child capabilities.

### 9.2. Attenuation is narrowing authority

Suppose a parent capability permits:

```text
Resource: report:acme/R-824/version/7
Operations: download, read_metadata
Lifetime: up to 10 minutes
Audience: download-service
```

A child capability might be narrowed to:

```text
Resource: same report version
Operations: download
Lifetime: up to 2 minutes and not exceeding parent expiration
Audience: download-service
```

One way to state the safety requirement:

```text
The set of requests valid under the child capability
    must be a subset of
the set of requests valid under the parent authority used to delegate.
```

Dropping a tenant constraint, adding extra operations, extending lifetime, or switching to a service outside the original authority is not valid attenuation.

### 9.3. Integrity of the delegation chain

A recipient must not be able to strip conditions from a child capability to restore parent rights. The system can enforce this by having an issuer re-issue after checks, verifying a delegation chain, or using a cryptographic mechanism designed for appending restrictions.

Simply adding a `parent_id` field to JSON does not prove a child capability is valid. The resource server needs evidence it trusts to verify the root authority and every constraint along the derivation path.

Macaroons is a notable design for credentials supporting delegation and contextual caveats that narrow usage scope. Caveats can restrict context, time, or purpose; how they are structured and verified is integral to the mechanism, not an arbitrary list of notes. [Source: Birgisson et al. — Macaroons, NDSS 2014](https://research.google/pubs/macaroons-cookies-with-contextual-caveats-for-decentralized-authorization-in-the-cloud/).

### 9.4. Holders of parent authority can still exercise parent rights

Handing out a narrowed child capability does not strip rights from the holder of the parent capability. If that subject still holds the parent and is allowed to use it, they can still perform actions within the parent’s scope.

If business rules require exclusive transfer or invalidating old authority, a dedicated transfer and revocation mechanism is required. Creating a narrower copy does not automatically make broader copies disappear.

## 10. Revoking capabilities

### 10.1. Why revocation requires explicit design

An issued capability can remain usable throughout its validity window. If the resource server checks only cryptographic proof and expiration without checking current state, removing a role in IAM may not immediately invalidate that token.

For example:

```text
t1: Lan has permission and the system issues a report-download capability.
t2: Lan’s permission is revoked in the business system.
t3: The worker presents the unexpired capability.
```

The outcome at `t3` depends on the contract: is the token an independent grant until expiration, or must it check a dynamic condition tied to the underlying grant or current identity?

Calling a token a capability does not provide a universal answer.

### 10.2. Common revocation approaches

| Approach | Meaning | Limits to account for |
|---|---|---|
| Short lifetime | Bounds the window during which stale authority can be used | Does not provide immediate revocation before expiration |
| Stateful opaque handle | Server marks the handle invalid | Requires sufficiently fresh state data |
| Checking revocation ID or grant version | Token is valid only while the corresponding state remains active | Requires synchronization and cache handling |
| Indirecting through a disableable intermediate object | Every use passes through that control point | Must ensure no bypass path exists |
| Checking a live condition | For example, source grant is still active | Makes decisions depend on state at time of use |
| Key rotation or untrusting an issuer/key | Causes a set of credentials to stop being accepted | Blast radius can be very broad |

These approaches can be combined. Rotating a signing key should not be treated as a per-token revocation operation if that key also protects many valid tokens.

A self-contained token can also have online revocation checks. “Self-contained” only means the token carries enough data for certain checks; it does not forbid the resource server from checking additional state by design.

### 10.3. Revoking child capabilities as well

If a parent capability is revoked, determine whether child capabilities are revoked too. If so, the resource server must be able to verify that revocation condition or relationship.

Do not assume deleting the parent entry in a local store automatically causes all child copies on other machines to vanish.

Similarly, if a single report has multiple independent capabilities, revoking one ID may not revoke every access path. Clarify whether the goal is revoking a single sharing session, one recipient, a delegation chain, or all download access to the resource.

### 10.4. Limits of revocation

Revoking a capability does not retrieve data that has already been downloaded. Nor does it necessarily halt an already-running operation immediately, depending on how the service executes.

For long-lived connections or running tasks, define re-check points and which actions are allowed to complete after revocation. Do not promise “immediate revocation” if the architecture only blocks new requests arriving after a sync interval.

## 11. Replay and single-use capabilities

### 11.1. Signatures do not prevent reuse

A validly signed token can be presented multiple times if policy allows. A signature protects integrity and origin within the verification mechanism; it does not remember that the token was already used.

In the download example, the system might intentionally permit multiple downloads within five minutes to support retries. In that case, reuse does not violate the contract.

For a capability authorizing an action like approving a payment, reuse can cause unintended side effects. Distinguish side-effecting operations from read operations and define the intended semantics.

### 11.2. A `max_uses` field alone is not enough

The following payload only expresses intent:

```json
{
  "capability_id": "cap-action-01",
  "max_uses": 1
}
```

If the server lacks use-count enforcement, a caller can send two concurrent requests and both may succeed.

A single-use design may require an atomic operation:

```text
If capability is valid and unused:
    mark as claimed for use
    bind to operation ID
    execute or orchestrate operation consistently
Else:
    reject or return the outcome of the established operation
```

This is a requirement about state and concurrency, not just token format.

### 11.3. Distinguish single-use from exactly-once processing

If the token is marked used and the business operation fails, the user may be unable to retry. If it is marked after the operation, another request can interleave.

Design transactions, idempotency, or task state appropriately. A nonce does not solve every network failure, and a capability does not guarantee business logic executes exactly once.

For downloads, also decide whether “once” means one URL issuance, one transfer start, or one completed download. Those definitions behave differently when connections drop.

## 12. Capabilities and the confused deputy problem

### 12.1. A broadly privileged service acting on behalf of a caller

Suppose a Preview service holds credentials to read every Acme report. Its API accepts:

```json
{
  "reportId": "R-824"
}
```

If Preview fails to check the requester’s rights and uses its own credential to read any `reportId`, it becomes an agent exercising broad authority on behalf of an unauthorized caller.

The issue is not whether Preview has a valid identity or whether internal connections are encrypted. It is how the service uses its authority on a request lacking sufficient basis.

### 12.2. Passing narrow authority per task

One design approach requires Preview to receive a capability granting read access solely to the approved report. Preview exercises the authority handed to it for that task instead of picking arbitrary objects from storage using broad ambient credentials.

```mermaid
flowchart LR
    User["Requester"] --> Authority["Authorization and issuance service"]
    Authority --> Cap["Capability to read exact resource"]
    Cap --> Preview["Preview worker"]
    Preview --> Verify["Resource server verification"]
    Verify --> Resource["Exact granted report"]
```

This design works only if the resource server enforces the exact scope and the worker has no alternate path bypassing that limit.

If Preview receives a capability for `R-824` yet still fetches `R-825` using an administrative credential, the problem remains unsolved. Design the component’s real authority boundaries, not merely an extra token parameter in the API.

### 12.3. Ambient authority

Authority is ambient when a component can exercise it by virtue of its general execution environment without being explicitly handed authority for the current operation. Examples include broad credentials in environment variables or a shared administrative client.

Capabilities help express passing only the exact rights needed for a task. However, adding capabilities into a system full of broad privileges does not automatically eliminate ambient authority.

The practical goal is knowing what each component can do, on what basis it is permitted, and through which paths it could obtain additional authority.

## 13. Protecting capabilities in transit and storage

### 13.1. A bearer capability is an authorization secret

Do not log raw tokens into application logs, traces, error messages, or analytics systems. A debugging tool with log-read access should not accidentally gain the ability to download every recorded report.

Use TLS in transit and store tokens appropriately for the client type. Choosing headers, cookies, or URLs depends on the protocol; each option has its own protection concerns.

If a capability appears in a URL, evaluate proxy logs, browser history, referrers, embedded content, and link forwarding. Do not assume URLs are seen only by the application and original recipient.

### 13.2. Do not issue broad permissions to compensate for missing models

A token with resource `*`, operation `*`, and a long lifetime is an administrative credential by another name.

Scope should reflect the actual job: the exact granted resource or domain, exact actions, exact audience, and needed duration. Do not silently grant permission for new actions merely because a future service version adds endpoints.

For instance, a legacy token meaning “all operations” might unintentionally permit `delete` when the service expands. Explicit operation lists and compatibility rules help prevent this unintended expansion.

### 13.3. Bind to the real resource

If a capability permits downloading an object key, understand what content that key might point to while the token remains valid. An overwritten key could allow the recipient to read content different from what was intended at issuance.

Choose object versions or immutable export artifacts when business rules require freezing content scope. For mutable resources, policy must state explicitly whether the capability permits reading subsequent updates.

### 13.4. Control cache impact

Decision caches must distinguish the capability or effective authority, resource, operation, and relevant conditions. Never reuse an allow for a different resource or past its expiration.

If caching data, ensure content is never served publicly simply because a capability-bearing request accessed it earlier. Decision protection and content-delivery protection must be designed together.

## 14. Capabilities in the IAM lifecycle

### 14.1. Initiating identity and consuming party may differ

Lan may request issuance for a worker. Audit trails must distinguish Lan as initiator, the issuer as minter, and the worker as presenter when the system identifies that identity.

With bearer capabilities, issuing a token to a person does not prove every subsequent use was performed by that person. Logs should reflect the limits of the evidence, avoiding attributing actions with certainty to an end user without corresponding verification.

### 14.2. Source permission changes need an effective contract

If Lan’s permissions change, the system must know how already-issued capabilities are affected. They may remain valid until expiration, or require checking that the source grant is still active.

This choice must align with organizational revocation requirements. You cannot simultaneously verify long-lived tokens strictly offline and assume all source permission changes take effect immediately.

If a workload is disabled, capabilities bound to that workload’s key or identity also need corresponding handling. Simply deleting an account while verifiers continue accepting old credentials may fail offboarding goals.

### 14.3. Auditing without leaking authority

An issuance record might include:

```text
capability_id
issuer
requesting user or workload
granted resource and operations
audience
issued_at and expires_at
source grant or parent capability, if any
revocation status
task correlation ID
```

This is illustrative metadata, not a requirement to log entire payloads. Avoid storing secrets or directly usable tokens.

At usage time, logs can record the outcome, verified resource and operation, rejection reason at an appropriate level of detail, and task ID. This data distinguishes audience mismatches, expiration, revocation, and infrastructure failures.

## 15. When is a capability approach useful?

Capabilities are often useful when handing narrow authority for a specific task or passing authority across components with clear boundaries:

- A worker should read only the exact input and write only the exact output of a job.
- A guest downloads a single export for a limited window.
- A component may invoke only the required interface of an object.
- A sub-service needs narrower authority than the orchestrator.

This approach requires additional design for issuance, transmission, verification, revocation, and tracking issued grants.

If the primary need is managing memberships, business roles, and queries like “who has access across all resources”, a centralized relationship or role model can still play a primary role. Systems can combine models instead of forcing all permissions into a long-lived token.

The choice should not rest solely on signature-verification speed. Consider revocation requirements, inter-service trust, delegation needs, token-leakage risk, and operational complexity.

## 16. Misconceptions to avoid

| Misconception | Accurate understanding |
|---|---|
| Knowing a resource ID grants a capability | An ID designates an object; it does not grant authority |
| Any JWT is a safe capability | You must examine the represented rights and how the verifier enforces them |
| A signature prevents replay | Replay depends on protocol and state handling |
| Putting `recipient` in a token binds the user | The server must verify the actual binding |
| Forbidding delegation stops bearer token forwarding | Forbidding child issuance differs from preventing token copying |
| Capabilities never need identity | They can be combined with identity or proof of possession |
| Self-contained tokens cannot have online revocation | Verification can still check live state by design |
| Revoking a source role immediately invalidates all tokens | True only if the verification flow enforces that condition |
| Issuing a child token revokes the parent token | Requires a separate revocation or transfer mechanism |
| A narrow interface alone creates a sandbox | All other paths to acquire authority must also be controlled |
| A child capability only needs to list a parent ID | Must carry delegation proof recognized by the verifier |
| `max_uses=1` guarantees single use | Requires atomic enforcement and matching retry semantics |

A useful question when reviewing a design is: **can the recipient mint additional permissions, apply the authority to another resource, or bypass this limit using another privilege?**

## 17. Self-check scenarios

The scenarios below use the report-download capability example from Section 6. These are reasoning exercises, not test execution results from a real system.

### Scenario A: changing operation `download` to `delete`

If the payload is properly protected, modifying the operation invalidates integrity evidence. If the token is left unmodified and the `delete` endpoint is called, the verifier must reject it because `delete` is not in the granted operations set.

Accepting the request merely because the token signature remains valid misses the action constraint.

### Scenario B: using an `R-824` token to fetch `R-825`

The resource server must match the actually accessed resource against the capability. If it validates `R-824` while the final operation uses a client-supplied path for `R-825`, the object boundary is broken.

### Scenario C: Lan loses permissions one minute after issuance

If the token is verified solely by signature and its five-minute expiration, it may still work. Blocking it immediately requires an implemented revocation mechanism or dynamic check.

Do not conclude a token invalidates itself solely because the original grant source changed.

### Scenario D: bearer token is forwarded

A new holder can use it within the same scope if no additional binding exists. A capability limits blast radius, not who physically possesses an unbound secret.

If the token is properly key-bound, obtaining the token without the ability to produce the corresponding proof is insufficient.

### Scenario E: two requests using a single-use capability arrive simultaneously

The server must ensure checking and claiming usage happen atomically by design. Two independent “unused” checks followed by later updates could both succeed.

In addition, decide whether a retry is rejected or receives the outcome of the prior execution.

### Scenario F: a child capability has a longer lifetime than its parent

That is not a valid narrowing derivation under the stated conditions. The verifier or re-issuing authority must reject it unless another independent authority authorizes minting new rights.

A capability issued under new authority should be treated as a separate grant, not disguised under the label of attenuation.

To evaluate any capability, identify **the object, the operations, the unforgeable basis, the usage conditions, and how authority expires or is revoked**. Those elements define the real authority handed to a component.
