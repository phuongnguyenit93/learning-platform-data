# Just-in-time access

**Just-in-time access (JIT access)** is a model for granting access permissions for a short duration, narrow scope, and exact purpose when a user or workload genuinely needs to perform an operation. Once the work finishes or the granted duration expires, the temporary permissions are revoked or automatically cease to be valid.

In cryptographic key management, JIT access reduces standing privileges for sensitive operations such as decryption, signing, key creation, policy modification, or HSM/KMS administration. An operations engineer does not need daily permission to decrypt production data; when resolving an approved incident, they request decryption permission for a specific key, for a short period, with auditing.

JIT access controls **who is allowed to request which operation, on which key, under what conditions, and for how long**. It does not make the key itself expire, does not replace protecting key material, and does not guarantee an in-flight operation stops immediately when permission expires. JIT must be combined with strong identity, least privilege, approval controls, KMS/HSM enforcement, and auditing.

## 1. Why is Just-in-time access needed?

Standing access leaves an identity holding permissions even during long periods when they are not needed. If an account is compromised, a token is exposed, or a workstation is taken over, an attacker can exploit those permissions until detected and revoked.

Risk is especially high for key permissions:

- Decryption permissions can expose protected data.
- Signing permissions can produce signatures trusted by other systems.
- Key creation or import permissions can introduce uncontrolled key material into the system.
- Policy modification permissions can grant additional permissions to another identity.
- Key deletion or disabling permissions can disrupt services or render data undecryptable.

JIT reduces the timeframe during which sensitive permissions exist. Instead of granting long-lived KMS administrative permissions, the system issues a short-lived grant after verifying identity, justification, target resource, and approval conditions.

JIT does not automatically prevent all attacks. If an attacker hijacks an active session holding JIT permissions, they can use those permissions within the validity window. Therefore, restrict operations, key scope, TTL, usage count if supported by the platform, and monitor behavior throughout the session.

## 2. How JIT access differs from standing access and just-enough access

These three concepts relate to one another while addressing different dimensions:

| Model | Question addressed | Characteristics |
|---|---|---|
| Standing access | Who holds permanent permissions? | Permissions remain continuously active, even when unneeded |
| Just-in-time access | When are permissions granted and expired? | Permissions are granted on demand, for a limited duration |
| Just-enough access (JEA) | How broad are the granted permissions? | Grants only the exact operations and resources required |

JIT and JEA should be combined. A grant with a 15-minute TTL that allows administering every key across the entire organization is still far too broad. A sound grant simultaneously restricts duration, identity, key ID, operation, environment, and context.

Example:

- Standing access: operations team can decrypt using all production keys.
- JIT only: operations team members can decrypt all keys for 30 minutes after requesting.
- JIT combined with JEA: an engineer is approved to call decrypt on one specific key, for one specific ticket, for 15 minutes.

The third option narrows both duration and blast radius.

## 3. Which layers does JIT apply to?

JIT can be applied across multiple layers in a key management architecture:

1. **Identity:** activating a privileged role or issuing a short-lived administrative login session.
2. **Credential:** issuing a temporary access token or credential to a workload or operator.
3. **Policy/grant:** adding temporary permission for a specific key, operation, and principal.
4. **HSM/KMS session:** opening a session or permitting cryptographic API calls within the granted timeframe.
5. **Business operation:** requiring additional approval before sensitive actions such as bulk decryption, release signing, or key deletion.

These layers do not necessarily share a single TTL. For example, a login token might remain valid for 30 minutes, while the key grant allows signing for only 5 minutes. When designing, identify which layer actually enforces the final decision and how revocation works at each layer.

JIT can apply to both humans and workloads. Operators typically require tickets, MFA, and approval; workloads typically require workload identity, environment-based policies, and automated short-lived credentials.

## 4. Components of a JIT workflow

A JIT workflow typically includes these components:

- **Requester:** user or workload requesting permissions.
- **Identity provider:** authenticates identity and supplies information on groups, roles, devices, or workloads.
- **Policy engine:** evaluates requested permissions, context, and conditions.
- **Approval workflow:** requires authorized personnel to approve when mandated by policy.
- **Access broker:** issues temporary credentials or grants.
- **KMS/HSM:** executes key operations per granted permissions.
- **Audit system:** logs requests, decisions, operations, and outcomes.

The policy engine must check at minimum identity, authentication status, key identifier, operation, environment, justification, and requested duration. Device posture, network location, risk level, tickets, or maintenance windows can also be included.

The access broker should never decide based on a field arbitrarily submitted by the requester. It must verify data from trusted sources and confirm the approval binds to the exact principal, key, operation, and duration.

## 5. JIT permission provisioning workflow

A typical flow includes these steps:

1. **Identify need:** user or workload specifies the key, operation, justification, ticket, and needed duration.
2. **Strong authentication:** verify identity via SSO, MFA, or appropriate workload identity.
3. **Evaluate policy:** check whether the principal may request this permission, whether the operation is valid for key usage, and whether scope exceeds limits.
4. **Approve:** require an independent approver when required by the operation or risk level.
5. **Issue grant:** issue temporary permission or credential with clear TTL, scope, and conditions.
6. **Execute:** call the KMS/HSM using the issued grant. Prefer operations inside the KMS/HSM; do not export raw keys to the application.
7. **Monitor:** log operations, results, errors, and anomalous behavior.
8. **Terminate:** revoke the grant upon completion or let it expire; close sessions and clear temporary credentials from memory.

JIT requests should carry enough information for traceability and evaluation. A vague reason like “need admin access” is insufficient to approve production decryption permissions.

## 6. Restricting grant scope

A JIT grant should be scoped as narrowly as possible:

| Attribute | Example constraint |
|---|---|
| Principal | A specific user or workload identity |
| Key | A single key ID or clearly defined key group |
| Operation | Sign, decrypt, or generate data key |
| Environment | Production or a specific tenant |
| Resource context | A specific application, service, or resource |
| Duration | 5–30 minutes depending on risk level |
| Request context | Ticket, reason, incident, or change request |
| Usage limit | Call count or quota if supported by platform |

Do not grant key policy administration permissions just because the requester needs to decrypt one record. Do not grant key export permissions if the goal is only to sign data. Do not reuse a single broad role across diverse purposes.

Distinguish key-level permissions from data-level permissions. For example, a decrypt permission on a key may allow decrypting many ciphertexts encrypted under that key. If the application needs to decrypt only a specific dataset, additional restrictions may be needed at the service layer or policy context rather than relying solely on key permissions.

## 7. JIT with KMS and HSM

A KMS typically provides policies or grants to control which principals can invoke operations on keys. JIT can be implemented by:

- Issuing short-lived credentials to workloads or operators.
- Creating temporary grants for approved keys and operations.
- Using role sessions with bounded TTLs.
- Requiring a broker to check policy and invoke KMS on the requester's behalf.
- Revoking grants or credentials once work finishes.

HSMs typically have their own user, role, partition, session, or operation permission models depending on the device. JIT can activate administrative permissions or issue operation sessions for a bounded duration. Verify the HSM's actual semantics: whether session expiration closes all sessions, whether in-progress commands complete, and whether credentials are revoked on the device or only in an external management layer.

Not every KMS or HSM has built-in JIT grants. Some environments require an external access broker or workflow to grant temporary permissions. Never assume setting a TTL on a login token automatically restricts permissions across all keys; KMS/HSM policies must still check principal and operation.

## 8. Separation of duties and independent approval

Sensitive operations should not be requested, approved, and executed by the same person when policy requires dual control.

**Separation of duties** can divide roles as follows:

- Requester describes the task and resources needing access.
- Approver confirms the need and scope.
- System automatically issues the grant once policy and approval are valid.
- Operator or workload executes the operation.
- Monitoring team inspects audits and handles exceptions.

Approvers should not simply click approve based on a ticket title. The approval interface must display principal, key ID, operation, environment, TTL, reason, and potential impact.

For high-risk operations such as deleting root keys, modifying administrative policies, or exporting keys, two independent approvers, MFA, and a dedicated change management process may be required. JIT does not eliminate dual-control requirements.

## 9. TTL, expiration, and permission revocation

TTL defines how long a temporary grant or credential remains valid. TTL must be long enough for the task, yet no longer than necessary.

Principles:

- Set short TTLs aligned with risk level and operation duration.
- Do not let requesters set a TTL exceeding the maximum TTL.
- Do not auto-renew indefinitely.
- Issue a new grant if work takes longer and policy still permits it.
- Revoke early when work finishes, the requester loses eligibility, or compromise is suspected.
- Test target system behavior when a grant expires or is revoked.

Expiring an access token does not guarantee closing a previously opened KMS session. Revoking a grant also does not necessarily stop a cryptographic operation already accepted and executing. Therefore, know exactly when the system checks permissions: at session establishment, on every request, or continuously during execution.

For long or batch operations, design checkpoints and record-count limits. If permission is revoked mid-way, the system must stop safely, record completed work, and avoid leaving data in an inconsistent state.

## 10. JIT for different key operations

Not all operations carry the same risk:

| Operation | Risk | Appropriate JIT controls |
|---|---|---|
| Describe metadata | Usually lower, though can reveal system architecture | Narrow read scope, audit |
| Encrypt or generate data key | Can create new data dependent on the key | Restrict workload, key, and quota |
| Decrypt | Can expose plaintext data | Data scope, approval when sensitive, volume monitoring |
| Sign | Can create signatures trusted by other systems | Bind key, purpose, caller, and payload context if supported |
| Rotate | Can affect many consumers and data | Change approval, rollout, and rollback plan |
| Change policy or grant | Can expand permissions to other principals | Independent approval, diff inspection, and audit |
| Disable or delete | Can cause outage or loss of data access | Dual control, dependency check, and recovery plan |
| Export key material | Can break KMS/HSM protection boundary | Prohibit by default or require special controls |

JIT grants permission only to perform operations permitted by the key policy. If a key was created with usage permitting only `verify`, a JIT grant cannot turn it into a signing key. Access permissions and cryptographic key attributes must be checked together.

## 11. Example JIT access design in Java

Java applications normally do not manage low-level IAM policies or HSM permissions directly. Place an abstraction before the KMS adapter or access broker. The broker authenticates the request, checks approvals, and returns a short-lived grant. The KMS adapter uses the grant to invoke operations via a key reference; the private key is never returned to the application.

The example below describes an application-level contract without tying to a specific KMS provider:

~~~java
import java.time.Instant;

public final class JitKeyAccess {
    private JitKeyAccess() {
    }

    public enum KeyOperation {
        SIGN,
        DECRYPT,
        GENERATE_DATA_KEY
    }

    public static final class AccessRequest {
        private final String keyId;
        private final KeyOperation operation;
        private final String reason;
        private final String ticketId;

        public AccessRequest(
                String keyId,
                KeyOperation operation,
                String reason,
                String ticketId) {
            this.keyId = keyId;
            this.operation = operation;
            this.reason = reason;
            this.ticketId = ticketId;
        }

        public String keyId() {
            return keyId;
        }

        public KeyOperation operation() {
            return operation;
        }

        public String reason() {
            return reason;
        }

        public String ticketId() {
            return ticketId;
        }

    }

    public interface AccessBroker {
        AccessGrant request(AccessRequest request) throws Exception;

        void revoke(String grantId) throws Exception;
    }

    public interface KeyService {
        byte[] sign(String keyId, byte[] message, AccessGrant grant)
                throws Exception;
    }

    public static final class AccessGrant implements AutoCloseable {
        private final String grantId;
        private final String keyId;
        private final KeyOperation operation;
        private final Instant expiresAt;
        private final AccessBroker broker;
        private boolean closed;

        AccessGrant(
                String grantId,
                String keyId,
                KeyOperation operation,
                Instant expiresAt,
                AccessBroker broker) {
            this.grantId = grantId;
            this.keyId = keyId;
            this.operation = operation;
            this.expiresAt = expiresAt;
            this.broker = broker;
        }

        public void require(
                String requestedKeyId,
                KeyOperation requestedOperation) {
            if (closed || !Instant.now().isBefore(expiresAt)) {
                throw new IllegalStateException("JIT grant is no longer valid");
            }
            if (!keyId.equals(requestedKeyId)
                    || operation != requestedOperation) {
                throw new SecurityException("Grant scope does not match operation");
            }
        }

        public String grantId() {
            return grantId;
        }

        @Override
        public void close() throws Exception {
            if (!closed) {
                broker.revoke(grantId);
                closed = true;
            }
        }
    }
}
~~~

Example using a grant for a signing operation:

~~~java
public final class SigningJob {
    private SigningJob() {
    }

    public static byte[] sign(
            JitKeyAccess.AccessBroker broker,
            JitKeyAccess.KeyService keyService,
            byte[] payload) throws Exception {

        JitKeyAccess.AccessRequest request =
            new JitKeyAccess.AccessRequest(
                "prod/orders-signing-key",
                JitKeyAccess.KeyOperation.SIGN,
                "Sign release manifest",
                "CHANGE-4821"
            );

        try (JitKeyAccess.AccessGrant grant = broker.request(request)) {
            grant.require(
                "prod/orders-signing-key",
                JitKeyAccess.KeyOperation.SIGN
            );

            return keyService.sign(
                "prod/orders-signing-key",
                payload,
                grant
            );
        }
    }
}
~~~

The example demonstrates three boundaries:

- The request specifies key, operation, reason, and ticket.
- The grant restricts key, operation, and expiration time.
- `KeyService` signs via key reference inside KMS/HSM; the application receives only the signature.

In real implementations, never trust Java-layer checks alone. The KMS/HSM or access broker must validate the grant server-side on every request. A grant ID is not proof of permission unless validated by the backend. Application clocks only support early checks; final expiration decisions must be enforced by the issuing system or target service.

This code is an illustrative contract. Handle failures if `revoke` fails inside `close()`, avoid masking the primary exception, and maintain server-side revocation when processes crash. Do not store long-lived access tokens inside `AccessGrant` when provider-managed handles can be used.

## 12. JIT for operators and workloads

JIT for operators and JIT for workloads share principles but differ in provisioning flows.

**For operators:**

- Authenticate with SSO and MFA.
- Requests include justification, ticket, or incident.
- Independent approval from the requester when required by policy.
- Grant roles or grants with short TTLs.
- Record audits tied to individual identity.
- Auto-revoke and review after the session.

**For workloads:**

- Authenticate via workload identity or federation.
- Grant permissions based on service account, environment, and workload attributes.
- Use short-lived credentials or dedicated grants per key/operation.
- Never embed long-lived access keys in images or static configuration variables.
- Restrict permissions per instance, service, or tenant.
- Revoke when workloads are deleted, replaced, or lose trust posture.

Do not use a shared service account for both engineering teams and applications. Doing so destroys accountability and makes JIT permissions hard to constrain by actual principal.

## 13. Break-glass and emergency situations

There are situations where normal approval systems are down, yet special permissions are needed to recover services. **Break-glass access** is a controlled emergency access provisioning workflow.

Break-glass is not a daily admin account. It requires:

- Separately protected credentials or activation mechanisms.
- Strongly verified individual identity.
- Clear emergency justification and operation scope.
- Very short TTL and immediate alerts upon use.
- Independent auditing that does not fully depend on the failing system.
- Mandatory post-incident review, operation evaluation, and credential revocation after the event.

If the primary approval system fails, two individuals holding independent roles may be required to activate emergency permissions. Never skip auditing or leave break-glass permissions permanently open for operational convenience.

## 14. Auditing and monitoring JIT

A JIT system must record both grant-issuance decisions and actual operations. Useful fields include:

- Requesting principal and authenticating identity provider.
- Key ID, operation, environment, and scope.
- Justification, ticket, approval, and approver.
- Request timestamp, grant issuance timestamp, operation start time, and expiration.
- Protected grant ID or correlation ID.
- Grant issuance, renewal, revocation, and KMS/HSM operation outcomes.
- Policy errors, denied operations, and unexpected activity.

Do not write private keys, secret values, sensitive plaintext, tokens, or decrypted data contents into audit logs. Logs must be protected from modification, time-synchronized, and shipped to an independent monitoring system.

Alerts should include:

- Anomalous JIT requests by principal, key, or time.
- Consecutive denied requests.
- Grants with TTL or scope exceeding policy.
- Decryption or signing operations exceeding normal volume.
- Grants not revoked when workloads terminate.
- Administrative permissions or policies modified during a JIT session.

Audits must allow linking the initial request to the grant, API calls, and outcomes so the entire event chain can be investigated.

## 15. Common mistakes and prevention

| Mistake | Consequence | Prevention |
|---|---|---|
| Granting overly broad JIT roles | Temporary permissions still carry a large blast radius | Combine JIT with JEA and key scope |
| TTL too long | Elevated permissions persist longer than needed | Enforce maximum TTL per operation |
| Expiring token without revoking grant | KMS/HSM permissions may remain active | Check and revoke at the exact permission-granting layer |
| Trusting requester-asserted data | Tickets, keys, or reasons can be forged | Verify against identity, ticket, and policy sources |
| Requester self-approving | Loses separation of duties | Independent approval for risky operations |
| One role for all operations | Signing, decryption, and admin permissions get mixed | Separate roles by key usage and operation |
| Assuming revoke stops running commands | Accepted operations may still complete | Understand backend semantics and design checkpoints |
| Not auditing denied decisions | Loses signals for permission probing | Log both allow and deny |
| Shared identity for human and workload JIT | Cannot trace the acting subject | Dedicated identities and per-principal policies |
| Lacking controlled break-glass | Hard to recover when approval system fails | Design emergency workflows and post-reviews |

## 16. Secure implementation principles

- Eliminate unnecessary standing privileges for high-risk key operations.
- Combine JIT with least privilege, key scope, and operation-specific policies.
- Strongly authenticate requesters using MFA or workload identity.
- Require tickets, justification, and independent approvals proportional to risk.
- Issue grants with short TTLs, maximum TTLs, and operation limits.
- Verify permissions at the KMS/HSM or access broker on every request.
- Revoke early when tasks finish; monitor both grant expiration and failed revocations.
- Do not export key material if operations can run directly inside KMS/HSM.
- Separate signing, decryption, rotation, and policy administration permissions.
- Audit completely from request to outcome while protecting logs from modification.
- Maintain independent break-glass workflows and post-incident reviews.
- Test expired tokens, revoked grants, workload crashes, cancelled approvals, and in-flight operations.

JIT access narrows the duration and scope of key usage permissions by granting access only when a specific need exists. Its effectiveness depends on trustworthy identities, sufficiently narrow policies, independent approvals when needed, proper expiration and revocation mechanisms at the KMS/HSM, and verifiable auditing. When combined with JEA and key lifecycle management, the system reduces standing privileges and limits impact when an identity or session is compromised.
