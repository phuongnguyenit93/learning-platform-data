# Test key destruction

**Test key destruction** is the process of verifying whether a cryptographic key has been disabled, revoked, or destroyed according to policy, while also confirming the system can no longer use that key outside permitted exceptions. Testing must cover key state, operation permissions, key material copies, replicas, backups, caches, aliases, dependent data, and audit evidence.

Deleting an alias from a KeyStore or marking a key resource deleted is insufficient to prove key material has been destroyed. The key may still persist in an HSM, redundant copies, snapshots, provider caches, or backup systems. For crypto erasure, key deletion is meaningful only when every copy of key material capable of decrypting the data has been handled properly.

Destruction tests generally have irreversible effects. Therefore, use only dedicated test keys in an isolated environment with explicit resource identifiers and controlled cleanup. Never run destructive tests on production keys or keys still protecting retained data.

## 1. Objectives of key destruction testing

A test plan must verify these questions:

- Does the system accurately distinguish disable, revoke, schedule deletion, and destroy?
- Can only authorized principals request or approve key destruction?
- Does the workflow enforce two-person control or independent approval when required by policy?
- Is key material removed via mechanisms committed by the provider/KMS/HSM?
- Are copies, replicas, backups, and caches handled per policy?
- After destruction, are encryption, decryption, signing, or MAC operations using that key rejected?
- Do aliases, key IDs, metadata, and states accurately reflect the outcome?
- Do repeated or concurrent destroy requests leave inconsistent states?
- Does the system record audit events sufficient to prove who requested, who approved, and the outcome?
- Does the workflow preserve evidence without leaking key material in logs?

Tests must distinguish API behavior checks from physical zeroization proof. Unit tests can verify state transitions and permissions; integration tests can verify KMS/HSM no longer permits key usage. Proving every physical bit was wiped from hardware or every backup media was sanitized relies on vendor assurances, operational controls, and specialized validation.

## 2. Distinguishing disable, revoke, schedule deletion, and destroy

These operations are not synonymous and often have differing semantics across KMS, HSM, and providers.

| Operation | Meaning | What to test |
|---|---|---|
| Disable | Temporarily block certain operations using the key | Key is denied for use but can be re-enabled |
| Revoke access/grant | Revoke principal permissions or grants | Principal loses access; key material still exists |
| Schedule deletion | Schedule destruction after a waiting period | Pending deletion state, effective timestamp, and cancel capability |
| Destroy | Destroy key material or render key unusable per provider commitment | Key cannot be recovered or reused per published semantics |
| Delete alias/entry | Remove reference or entry in store | Alias no longer points to key; does not inherently prove key material was destroyed |
| Crypto erase | Destroy keys required to decrypt encrypted data | All copies of decryption keys processed and data cannot be recovered via remaining copies |

A disabled key can be re-enabled; a key with revoked access may still exist and be used by another principal. A key in pending deletion may still be usable or already blocked depending on the service. Therefore, tests must follow the exact state model and documentation of the target backend rather than assuming state names mean the same thing across vendors.

For asymmetric key pairs, destroying the private key does not necessarily mean deleting the public key. Public keys and certificates may need to be retained to verify previously created signatures. For encryption keys, destroying material can render old data undecryptable; inspect dependencies before executing.

## 3. Scope of key material and copies

Before testing key destruction, map everywhere key material or copies might exist:

- Originating HSM, KMS, or key protection device.
- Replicas across other regions, zones, clusters, or partitions.
- Provider-managed backups and organization-managed backups.
- KeyStores, PKCS#12 files, databases, or configuration stores.
- Process memory, object caches, provider sessions, or connection pools.
- Previously exported copies of private keys.
- Encrypted data keys in envelope encryption.
- Snapshots, images, archives, or long-term backups.
- Disaster recovery systems and standby environments.

Not every copy is direct key material. For example, an encrypted DEK wrapped by a KEK can still be decrypted if the KEK remains intact. Deleting a KEK in one region while a KEK replica remains in another region may fail to achieve crypto erasure.

Inventories must track key ID/version, key type, owner, storage locations, exportability, replicas, backups, dependent data, and retention. Test fixtures should establish this metadata when creating test keys so destruction scope can be verified.

## 4. State machine of the destruction process

A destruction workflow may involve these states:

1. **Active:** key is permitted for use.
2. **Disable requested:** request to cease usage has been received.
3. **Disabled:** new operations are blocked per policy.
4. **Pending deletion:** scheduled for destruction, potentially with a waiting window.
5. **Destroyed:** key material has been destroyed per backend semantics.
6. **Tombstoned:** minimal metadata retained for auditing, preventing identifier reuse, or confirming status.

Actual state names and ordering depend on the system. Some KMS platforms require scheduled deletion with a waiting window; some HSMs provide object delete or zeroize commands; some internal key management systems enforce an approval step before issuing the final command.

~~~text
Active
  |
  v
Disable requested -> Disabled
                         |
                         v
                 Pending deletion
                         |
                         v
                     Destroyed
                         |
                         v
                    Tombstoned
~~~

Tests must verify valid state transitions and reject invalid transitions. For instance, a destroyed key cannot return to Active; a pending-deletion key can be canceled only if allowed by backend and policy; repeated destroy requests must have deterministic results without spawning a new key or targeting another version.

## 5. Preparing a safe test environment

Destruction tests require stricter isolation than ordinary key generation tests:

- Use dedicated test projects, accounts, tenants, namespaces, or HSM partitions.
- Create dedicated keys per test run tagged with owner, test ID, and creation timestamp.
- Use synthetic ciphertexts and data containing no real information.
- Verify the key ID belongs to the test fixture before calling disable or destroy.
- Never use shared aliases that could point to production keys.
- Never run parallel tests on the same key or alias without synchronization locks.
- Set quotas and budgets on KMS/HSM resources.
- Implement teardown and handling for aborted test runs.
- Retain audit evidence and resource IDs, never key bytes, in reports.

A destructive test needs an environment verification guard. If the test cannot confirm the key's owner or tag, it must halt rather than destroying an ID received from untrusted configuration.

## 6. Checking permissions and approvals before destruction

Destroy is typically a privileged operation. Tests must verify:

- Unauthorized principals are denied.
- Principals with only disable permission cannot destroy.
- Principals with only key usage permission cannot modify policy or destroy keys.
- Requesters cannot self-approve when separation of duties requires an independent approver.
- Approvals bind to the exact key ID/version, reason, ticket, and validity window.
- Stale approvals cannot be reused for another key or an altered request.
- Expired JIT grants cause subsequent destroy requests to be denied.
- Audits record both allow and deny decisions.

Do not grant destroy permission merely because a user needs to clean up an alias or close a test. Separate delete-reference, disable, schedule-deletion, cancel-deletion, and destroy permissions where supported by the platform.

For high-value keys, workflows may require two approvers or quorum. Tests must verify a single approval cannot execute the final command and approver identities cannot be spoofed via request payloads.

## 7. Testing scheduled deletion and waiting windows

Some KMS providers implement scheduled deletion with a waiting window before material is destroyed. This window helps catch mistaken requests and enables policy-governed cancellation.

Tests must verify:

- The waiting window falls within policy-allowed bounds.
- The key transitions promptly to pending deletion.
- New operations are blocked or allowed strictly per service semantics.
- Canceling deletion succeeds only for authorized principals.
- Canceling after the cutoff is rejected.
- Once the window expires, the backend executes destruction and updates final state.
- State changes are recorded in audit logs.
- Retrying schedule deletion does not unintentionally shift the timestamp or affect another key version.

Do not assume every KMS provides a waiting window or supports cancellation. Test adapters must model the provider's actual behavior and distinguish pending from destroyed states.

## 8. Testing zeroization in HSMs and providers

HSMs may provide object deletion commands, token/partition zeroization, or protected key material destruction mechanisms. Scopes vary widely:

- Deleting one key object differs from zeroizing an entire partition.
- Zeroizing a partition can affect many other keys and credentials.
- Tamper responses can zeroize material per device configuration.
- Providers may cache handles or sessions that must be closed before verifying results.

Do not run full-partition zeroization in routine tests if the partition holds other resources. Test only on dedicated partitions following vendor procedures.

Test evidence can include verifying the object no longer exists, usage operations are rejected, provider metadata confirms deletion, HSM audit events, and device destruction certificates/attestations where supported. Unit tests cannot inspect HSM memory to directly prove every bit was overwritten.

For non-exportable keys, failing to retrieve bytes via API does not by itself prove the key was destroyed. Check object state, operational rejection, and destruction evidence from the provider.

## 9. Crypto erasure and dependent data

**Crypto erasure** is the technique of rendering encrypted data undecryptable by destroying the key material needed to decrypt it, rather than overwriting every data byte across all storage media.

Crypto erasure meets its objective only when:

- Data was encrypted using an appropriate algorithm and workflow.
- All keys required for decryption have been completely identified.
- No copies of key material or derived keys usable for decryption remain.
- Backups, snapshots, replicas, and archives retain no valid key copies.
- Encrypted DEKs cannot be unwrapped by any surviving KEK or KEK copy.
- No plaintext or cleartext copies persist in other systems outside handled scope.

In envelope encryption, a DEK encrypts data and a KEK protects the DEK. Destroying the KEK can prevent encrypted DEKs from being unwrapped, but if the DEK was previously exported and stored elsewhere, data remains decryptable. If multiple KEK versions or wrapped DEK copies exist, handle every decryption path.

Crypto erasure tests must verify the dependency graph and attempt recovery from test copies per defined scenarios. Never conclude data is erased merely because one KMS decrypt request returned an error; copies of keys or plaintext may still exist elsewhere.

## 10. Testing replicas, backups, and restore

A key may be copied or replicated across multiple regions. Destruction tests must verify propagation and semantics of each copy:

- Do replicas receive disable/destroy states within the expected window?
- If a replica temporarily disconnects, does it synchronize the latest state upon recovery?
- Do backups contain key material or only metadata/references?
- What key encrypts and protects HSM/KMS backups?
- Could a restore resurrect a destroyed key?
- Does the restore workflow check tombstones or revocation states?
- Could older backups restore a destroyed credential or key version?

A well-designed system must prevent restoring legacy metadata from reviving a destroyed key. If the backend maintains protected key material backups, understand the retention and destruction policies of those backups.

Run restore tests in a test environment. Never restore production backups into an uncontrolled environment merely to check whether a key reappears.

## 11. Post-destruction verification

After the backend reports destruction succeeded, verify across multiple layers:

1. **State:** metadata transitions to destroyed or equivalent terminal state.
2. **Lookup:** key ID/version no longer resolves as an active key.
3. **Operation:** Encrypt, Decrypt, Sign, Verify, or MAC with the destroyed key is rejected per backend semantics.
4. **Alias:** alias no longer points to the destroyed key; alias may be rebound to a new version if policy permits.
5. **Cache/session:** old handles, sessions, and caches can no longer execute operations.
6. **Replica:** terminal state synchronizes across replicas.
7. **Backup/restore:** no recovery path violates destruction policy.
8. **Audit:** request, approval, outcome, and confirmation evidence exist.
9. **Dependency:** dependent data is handled or covered by an approved retention decision.

Some backends return different errors for missing keys, disabled keys, or unauthorized requests. Tests must verify the final state via metadata and audits, not merely by inspecting exception messages.

Do not continue using real ciphertext to test post-destruction decryption. Use test data generated specifically for the key fixture and ensure it holds no business value.

## 12. Testing caches, handles, and objects in Java

In Java, distinguish destroying an in-memory key object from destroying a persistent key in a KeyStore, KMS, or HSM.

- The **javax.security.auth.Destroyable** interface allows certain objects to support destroy requests and check destroyed state.
- **KeyStore.deleteEntry(alias)** removes an entry from the keystore per provider semantics; it is not independent proof that every physical copy of key material has been zeroized.
- A Key object may only be a handle to an HSM key. Destroying the Java object does not necessarily delete the key object inside the device.
- Provider sessions, caches, or connections must be closed or refreshed per provider guidance.

Example testing an object implementing Destroyable:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import javax.security.auth.DestroyFailedException;
import javax.security.auth.Destroyable;
import org.junit.jupiter.api.Test;

class DestroyableKeyObjectTest {
    @Test
    void destroyableObjectReportsDestroyedState() throws Exception {
        Destroyable keyObject = new TestDestroyableKey();

        assertFalse(keyObject.isDestroyed());

        keyObject.destroy();

        assertTrue(keyObject.isDestroyed());
        assertThrows(
            DestroyFailedException.class,
            keyObject::destroy
        );
    }

    private static final class TestDestroyableKey implements Destroyable {
        private boolean destroyed;

        @Override
        public void destroy() throws DestroyFailedException {
            if (destroyed) {
                throw new DestroyFailedException("Object has already been destroyed");
            }
            destroyed = true;
        }

        @Override
        public boolean isDestroyed() {
            return destroyed;
        }
    }
}
~~~

This tests the contract of an illustrative Java object. It does not test HSM zeroization or entry deletion in a persistent KeyStore. Real implementations may handle repeated destroy calls differently; tests must follow the specific class/provider contract rather than assuming every second call must throw an exception.

## 13. Integration testing destruction through an adapter

Applications should wrap destruction operations in an adapter so state transitions, permissions, and backend outcomes can be tested. The example below illustrates an application-level contract:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class KeyDestructionServiceTest {
    enum State {
        ACTIVE,
        PENDING_DELETION,
        DESTROYED
    }

    interface KeyAdmin {
        State state(String keyId);

        void destroy(String keyId) throws Exception;
    }

    interface KeyUsage {
        byte[] decrypt(String keyId, byte[] ciphertext) throws Exception;
    }

    static class KeyUnavailableException extends Exception {
        KeyUnavailableException(String message) {
            super(message);
        }
    }

    @Test
    void destroyedKeyCannotBeUsed() throws Exception {
        String testKeyId = "test-run-42/key-001";
        KeyAdmin admin = new InMemoryKeyAdmin();
        KeyUsage usage = new InMemoryKeyUsage(admin);

        assertEquals(State.ACTIVE, admin.state(testKeyId));

        admin.destroy(testKeyId);

        assertEquals(State.DESTROYED, admin.state(testKeyId));
        assertThrows(
            KeyUnavailableException.class,
            () -> usage.decrypt(testKeyId, new byte[] {1, 2, 3})
        );
    }

    private static final class InMemoryKeyAdmin implements KeyAdmin {
        private State state = State.ACTIVE;

        @Override
        public State state(String keyId) {
            return state;
        }

        @Override
        public void destroy(String keyId) {
            state = State.DESTROYED;
        }
    }

    private static final class InMemoryKeyUsage implements KeyUsage {
        private final KeyAdmin admin;

        private InMemoryKeyUsage(KeyAdmin admin) {
            this.admin = admin;
        }

        @Override
        public byte[] decrypt(String keyId, byte[] ciphertext)
                throws Exception {
            if (admin.state(keyId) == State.DESTROYED) {
                throw new KeyUnavailableException("Key is destroyed");
            }
            return ciphertext.clone();
        }
    }
}
~~~

This example uses an in-memory fake to test application logic. It does not replace integration tests with KMS/HSM. Real backend tests must create a disposable key in an isolated environment, encrypt synthetic data, destroy the key, and verify lookup and operations are rejected per service contract.

Do not use mocks to claim key material was physically erased. Mocks only prove the application handles the states returned by the adapter as designed.

## 14. Negative tests, idempotency, and concurrency

Destruction is a privileged operation and may be retried. Test these scenarios:

| Scenario | Expected outcome |
|---|---|
| Principal lacks destroy permission | Access denied, key state unchanged |
| Principal has only disable permission | Cannot destroy |
| Missing mandatory approval | Request is not executed |
| Approval bound to different key ID | Request rejected |
| Key already destroyed | Does not recreate key or affect other keys |
| Repeated destroy submitted | Deterministic outcome per contract, no corruption of other state |
| Two concurrent destroy requests | Only one valid state transition, consistent audit |
| Backend times out after receiving request | Query state before retrying |
| Replicas not yet synchronized | Do not prematurely report system-wide completion |
| Backup restore holds old state | Tombstone or control plane prevents key resurrection |

When a request times out, you cannot assume the backend did not execute the operation. Query status and request ID before resending. Blind retries can cause confusion if the API is not idempotent or an alias was pointed to another version.

Concurrency tests must verify two disable/destroy or cancel/destroy operations do not leave indeterminate states. Use dedicated key fixtures per test and avoid running parallel destructive actions on the same resource.

## 15. Auditing, evidence, and destruction reporting

A destruction event should record:

- Processed key ID and version.
- Operation type: disable, revoke, schedule deletion, cancel, or destroy.
- Requesting principal and approving principal.
- Reason, ticket/change record, and timestamp.
- Policy version or approval reference.
- Backend, provider, HSM partition, or KMS resource.
- Request ID, correlation ID, and outcome.
- Before/after state and replica synchronization timestamp.
- Post-destruction operation test results.
- Cleanup results, backup/replica verification, and remaining exceptions.

Do not write key material, private keys, secrets, plaintext, or sensitive data into audit events. Audit logs must be stored in a system with separated access permissions and appropriate tamper resistance.

Test reports should record resource ID, state, timestamps, result codes, provider evidence, and verification steps. Never save key bytes or export keys to "prove" destruction. If the vendor provides destruction attestations or zeroization certificates, link references to that evidence per retention procedures.

## 16. Common mistakes and how to avoid them

| Mistake | Consequence | Prevention |
|---|---|---|
| Treating alias deletion as key material destruction | Key may still exist and be accessed by another ID | Check object state and operational usability |
| Treating disable as destroy | Key can be re-enabled | Check exact state transitions and semantics |
| Testing only one replica | Other replicas may still use the key | Verify propagation and system-wide state |
| Ignoring backups and snapshots | Key or decryption paths may be recoverable | Inventory backups, restores, and retention |
| Treating decrypt failure as proof of zeroization | Could merely be access denied or temporary unavailability | Correlate metadata, audits, and provider evidence |
| Deleting KEK while forgetting DEK copies | Data remains decryptable | Inventory all copies and unwrap paths |
| Running full-partition zeroize for small tests | Destroys unrelated keys and credentials | Use dedicated test partitions |
| Retrying destroy after timeout without checking status | Duplicate requests or unintended target impact | Query state and use request IDs |
| Old backup restore resurrecting key | Violates destruction goal | Use tombstones and control-plane state checks |
| Logging key bytes in test reports | Creates extra secret copies | Store only metadata and evidence references |

## 17. Secure implementation principles

- Explicitly distinguish disable, revoke, schedule deletion, delete reference, and destroy.
- Run destructive tests only on test keys with an owner, tags, and isolated environment.
- Verify permissions, approvals, separation of duties, and JIT grants before destruction commands.
- Check state transitions, waiting windows, cancellation, and terminal states per backend contract.
- Verify HSM zeroization via metadata, operation denial, and provider evidence; never claim to have proven every physical bit.
- Inventory replicas, backups, snapshots, caches, exports, and encrypted DEKs before concluding crypto erasure.
- Verify the key cannot be reused after destruction and backup restores cannot resurrect the key.
- Retain public keys/certificates when historical signature verification is needed, even if the private key is destroyed.
- Design tests for idempotency, timeouts, concurrency, partial failures, and cleanup.
- Record comprehensive audits without logging key material, secrets, or plaintext.
- Distinguish deleting Java objects, deleting KeyStore aliases, and destroying persistent keys in KMS/HSM.
- Retain destruction evidence per policy; never retain key exports as proof.
- Never use unit tests or mocks as proof of physical zeroization or system-wide crypto erasure.

Test key destruction must prove the system executes destruction workflows per provider semantics and leaves no unauthorized key usage paths within the tested scope. A complete evaluation covers permissions, state transitions, copies, replicas, backups, caches, dependent data, and audits. By combining logic tests, integration tests in isolated environments, and KMS/HSM evidence, organizations reduce the risk of accidental key destruction, missed copies, or claiming crypto erasure while decryption paths remain open.
