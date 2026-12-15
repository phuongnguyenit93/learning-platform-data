# Virtual HSM

> **Chapter:** Key storage  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — Cryptographic Key Management Fundamentals

## 1. What Is a Virtual HSM?

**Virtual HSM** is a term referring to an **environment or service that provides HSM-style key management and usage interfaces abstracted into a logical unit**, such as a partition, tenant, instance, or service provisioned atop shared infrastructure. The word "virtual" describes **how resources are allocated, presented, or operated**; **it does not by itself prove key material is protected by dedicated hardware**.

Two systems may both be marketed as a "virtual HSM" yet carry vastly different security boundaries:

1. A **logical HSM partition** on a **physical HSM**: multiple apps/tenants get isolated key spaces, while physical and cryptographic controls are provided by the underlying hardware.
2. A **software HSM** running inside a VM/container: software emulates interfaces such as PKCS#11 and stores key material in OS memory/disk. It **does not become a physically tamper-resistant appliance** simply by having "HSM" in its name.

There are also **managed HSM services** and hybrid architectures combining physical HSMs, logical partitioning, network services, management software, and KMS. Some vendors even use "virtual HSM" as a proprietary product name. Thus, when evaluating any solution, ask: **what is the real deployment model, within what security boundary does key material live, who can extract it, and what enforces that restriction?**

### Opening Example

A payments platform has three tenants requiring separate **private signing keys**. Rather than dedicating one physical HSM appliance per tenant, operations creates three **logical partitions** on an HSM cluster supporting proper isolation. Each tenant sees its own key store and permissions; applications sign via an API or PKCS#11. However, **a misconfigured cross-partition permission, overly broad infrastructure admin access, or a firmware bug** can still affect the entire system. Logical isolation must be **verified against the threat model and vendor assurances**, not trusted merely by counting partitions.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish **virtual HSM, HSM partition, software HSM/emulator, remote HSM, managed HSM, and KMS**.
- Identify **hardware security boundaries**, hypervisor/OS risks, tenant isolation, and administrative privileges.
- Design storage for **DEKs/KEKs, private signing keys, HMACs/PSKs**, key generation, non-extractability, and key lifecycles.
- Understand **PKCS#11, JCA/JCE, KMIP, and REST/KMS APIs**, plus a **Java 17 example using a PKCS#11 provider**.
- Evaluate **HA, backups, disaster recovery, latency, auditing, access control, quorum approvals**, and incidents.
- Explain why **identical `Sign` or `Unwrap` functionality does not imply identical security assurance**.

## 2. How Do Physical HSMs and Virtual HSMs Differ?

An **HSM (Hardware Security Module)** is a cryptographic device/module designed to protect key material and execute selected operations inside a **defined security boundary**. HSMs can include hardware controls, tamper detection, operator role separation, and extraction restrictions, depending on device and configuration.

**Virtualization** creates one or more logical consumption units over underlying infrastructure. It can apply at different layers:

| Model | What Is Being "Virtualized"? | Where Does Key Material Reside? | What Cannot Be Inferred from the Name Alone |
| --- | --- | --- | --- |
| **Dedicated physical HSM** | Not necessarily multi-tenant | Inside the device/HSM boundary per config | That every key is non-exportable or every API is secure |
| **Partition / virtual HSM on physical HSM** | Logical slots, partitions, domains, tenants, or crypto services | May reside inside a shared physical HSM with stated isolation | Independent physical isolation per tenant |
| **Managed HSM service** | Service layer, operations, APIs, and/or partitions | Depends on architecture and specific service assurances | That the customer owns a dedicated physical device |
| **Remote/network HSM** | API access from other hosts | Inside the remote HSM if genuinely backed by hardware | That the network channel, client IAM, and signers cannot be abused |
| **Software HSM / emulator** | Interfaces and key objects emulated in software | RAM/disk of VM/container/host, possibly encrypted at rest | Physical tamper resistance or HSM-grade non-extractability |
| **HSM-backed KMS** | High-level managed key access APIs | Depends on key type and provider; may use HSM for root/wrapping | That every data-encryption call executes inside the HSM |

**Do not equate "virtual HSM" with "SoftHSM."** Software tokens like SoftHSM are useful for learning, development, or testing PKCS#11, yet **cannot provide extraction resistance when the host is compromised** comparable to an evaluated hardware boundary.

### 2.1. First Verification Questions to Ask

1. Does the vendor use "virtual" for a **hardware partition**, a **VM running software**, or a **managed service API**?
2. Does private/secret key material ever appear in the **application host, hypervisor, disk snapshots, or backups**?
3. Which **module enforces** the `non-extractable` attribute, and are there wrapped/backup export exceptions?
4. What actions can a host admin, cloud control-plane admin, KMS admin, or HSM security officer take?
5. By which **technical mechanisms and evidence** is tenant isolation enforced?
6. Which exact **hardware, firmware, software, configurations, partitions, and operations** are covered by published certifications/assurances?

If these questions cannot be answered, mark those properties as **unverified**—never assume the product equals "physical-HSM security."

## 3. What Need Does a Virtual HSM Address?

A physical HSM infrastructure need not be permanently locked to a single application. A virtual HSM or partition helps **allocate cryptographic resources** across multiple teams/tenants while presenting familiar key-management APIs.

### Potential Benefits

- **Namespace/key-store separation:** tenant A cannot see tenant B's key handles when policies/isolation hold.
- **Per-service authorization:** payments team gets `Sign` only; storage team gets `Wrap`/`Unwrap` only on assigned keys.
- **Infrastructure reuse:** one physical HSM cluster can serve multiple logical environments up to hardware limits.
- **Provisioning automation:** create partitions/tokens, issue key references, policies, audits, and rotation via APIs where supported.
- **Operational scale:** HA clusters, managed regions/zones, centralized backups, and monitoring.
- **Simpler integration:** apps use JCA/JCE, PKCS#11, or KMS clients rather than managing raw keys in config files.

### What Are the Trade-Offs?

- **Shared infrastructure risk:** firmware bugs, misconfigurations, or shared-admin errors can affect multiple tenants.
- **Control-plane dependency:** identity, provisioners, brokers, API gateways, and HSM admins become critical control points.
- **Per-partition mechanism limits:** supported attributes, key types, and operations differ across vendors.
- **Performance and availability:** crypto operations traverse networks/providers, facing contention, rate limits, or quotas.
- **Verification cost:** requires evaluating trust boundaries, recovery workflows, and compliance evidence rather than merely comparing APIs.

**The design goal is not "virtualize as much as possible," but protecting key material and operations commensurate with data risk.**

## 4. Reference Architecture of a Virtual HSM

~~~mermaid
flowchart TD
    ServiceA[Application A / Tenant A] --> Identity[Identity + IAM / approval]
    ServiceB[Application B / Tenant B] --> Identity
    Identity --> Broker[HSM client / API gateway / PKCS#11 library]
    Broker --> Transport[mTLS / authenticated channel]
    Transport --> VHA[Virtual partition A]
    Transport --> VHB[Virtual partition B]
    subgraph TrustBoundary["HSM physical/security boundary if architecture supports"]
        VHA --> KeysA[Private/secret key objects A]
        VHB --> KeysB[Private/secret key objects B]
    end
    Broker --> Audit[Audit and monitoring]
    VHA --> Audit
    VHB --> Audit
    Control[Control plane / security officers] --> VHA
    Control --> VHB
~~~

This diagram depicts **an architecture with hardware-protected logical partitions**; never apply this diagram to a VM running only a software token. In software models, the boundary containing `KeysA`/`KeysB` is the **host/VM/container**, where the OS and hypervisor can observe material.

### 4.1. Control Plane vs. Data Plane

**Control plane** manages provisioning, tenants/partitions, key policies, roles, backups, audit configs, firmware versions, rotation, and lifecycle states. It requires high administrative rights yet **should not automatically hold permission to sign or decrypt business data**.

**Data plane** executes `GenerateKey`, `Sign`, `Verify`, `Encrypt`, `Decrypt`, `Wrap`, `Unwrap`, or provider-supported operations. Successfully calling an API **does not prove execution occurred inside the HSM**; verify provider selection and actual key objects.

### 4.2. Protocol Security Termination Points

When calling a remote HSM over the network, check **where TLS/mTLS terminates**. If TLS terminates at a gateway outside the hardware boundary, that gateway can observe **request metadata and submitted payloads**, depending on the protocol. For signing, signable content may pass through the gateway; for decryption, plaintext may return to the application.

**Never claim "plaintext never exists outside the HSM"** if the architecture returns plaintext to clients. Classify **key material**, **cryptographic inputs/outputs**, and **audit metadata** separately.

## 5. Security Boundaries and Assurances

Evaluating a virtual HSM should begin with a **threat model**, not a feature checklist.

| Adversary / Scenario | Security Question | Relevant Controls |
| --- | --- | --- |
| Host VM compromised | Can attacker read raw keys/keystores/snapshots? | Genuine hardware-backed boundary, export restrictions, hardening |
| HSM API credential stolen | Can attacker invoke unauthorized `Sign`/`Unwrap`? | IAM, business authorization, quotas, auditing |
| Control-plane admin abuse | Can they alter policies, create partitions, grant access? | Separation of duties, quorum, approvals, independent logs |
| Tenant A attacks tenant B | Are key handles, sessions, or quotas mis-shared? | Partition isolation, access tests, vendor evidence |
| Network sniffing/MITM | Can credentials be stolen or requests altered? | Authenticated transport, mTLS, identity binding |
| Key export/backup leaked | Are secret copies decryptable? | Wrapped backups, root protection, custody, restore tests |
| Firmware/provider flaw | Can weak keys be created or leaked via operations? | Patching, version control, assurance, incident playbooks |
| Zone/cluster outage | Do keys stay available when an HSM node fails? | Supported replication/HA, DR rehearsals |
| Software HSM on host stolen | Can raw keys be pulled from RAM/disk? | Limit software tokens to dev/test or suitable threat models |

### 5.1. Non-Extractability Is an Enforced Attribute

A key can carry a **non-extractable policy**. In PKCS#11, relevant attributes include:

- `CKA_PRIVATE`: private object, generally requiring proper login to access.
- `CKA_SENSITIVE`: restricts reading the key's secret value via APIs.
- `CKA_EXTRACTABLE`: governs whether material can be extracted/wrapped per token semantics and policy.
- `CKA_NEVER_EXTRACTABLE`, `CKA_ALWAYS_SENSITIVE`: historical/attribute flags tracked by the token.
- `CKA_TOKEN`: object persists on the token rather than session-only.

**Never infer tamper-resistant hardware solely from PKCS#11 attributes**: a software-emulated token can report the same flags while a privileged host still controls the memory/files holding keys. Strong assurance requires the real boundary, implementation, and configuration.

**Never attempt to export a sensitive production key just to test whether it is exportable.** Run negative tests with dedicated test keys and approved APIs; inspect vendor attestations and attributes.

### 5.2. FIPS 140-2/140-3 and Evaluation Scope

**FIPS 140** standards govern requirements/assurances for **cryptographic modules** within an evaluated perimeter. Not every part of a cloud service, gateway, VM, or workflow lies inside that perimeter.

Compliance claims must verify:

1. Exact **module, version, and configuration** inside scope.
2. **Operating mode**, firmware/software, and permitted cryptographic mechanisms.
3. Paths taken by key generation, storage, usage, and backups.
4. Whether tenant partitions lie inside the published **security boundary/assurance**.
5. Whether non-FIPS organizational controls (IAM, recovery, auditing, data authorization) are also satisfied.

**An evaluated HSM does not automatically certify the whole application.** Likewise, a software HSM linking an evaluated crypto library does not turn a VM into a hardware HSM.

## 6. Types of Tenant Separation and Limits of Virtualization

"Tenant isolation" spans multiple distinct protections:

| Isolation Type | What Must Be Separated | Risk If Misconfigured |
| --- | --- | --- |
| **Namespace** | Key names, aliases, object handles | Tenant A enumerates Tenant B's keys |
| **Authorization** | Roles, operations, key usages | Principal A calls `Sign` on Key B |
| **Crypto object boundary** | Session/token objects, persistence | Key handles or contexts cross partitions |
| **Backup/recovery** | Material copies and restore credentials | Tenant A backup restored into domain B |
| **Auditing** | Per-tenant logs, metadata read permissions | Leaks Tenant B key IDs, actors, or transaction patterns |
| **Quotas/performance** | Throughput, session counts, resource usage | Tenant A causes DoS against Tenant B |
| **Control plane** | Partition admin, policy, provisioning privileges | One tenant's admin modifies another's policy |

### 6.1. Logical Isolation Is Not Hardware Isolation

Multiple partitions may share **silicon, firmware, networks, control planes, and roots of trust**. That does not mean partitions are insecure; it means **understanding the shared scope and failure domain**. Very high-risk systems may require dedicated physical HSMs, separate regions, or distinct custody models.

### 6.2. Side Channels and Noisy Neighbors

Resource sharing can introduce variations in **latency, throughput, quotas, and observability**, depending on HSM architecture. Vendor mitigations reduce side-channel risk, yet **never assume partitions are immune to all side channels**.

Measure and monitor:

- Load and error rates per partition/tenant.
- Sign/unwrap latencies, session counts, and rate limiting.
- Cross-tenant availability interference.
- Fairness, throttling, and capacity reservation rules.
- Firmware updates or node failovers affecting all partitions together.

## 7. Key Storage: Key Objects, Slots, Tokens, and Key Versions

In many PKCS#11 implementations:

- **Slot** represents a library-exposed interface/point where a token appears; not always a 1-to-1 physical appliance.
- **Token** is the logical entity holding cryptographic objects, metadata, and login enforcement.
- **Session** is a client's connection context to a token.
- **Key object/handle** references key material or an operation-capable object; handles may **not remain stable across sessions/restarts**, depending on provider.
- **Key ID/label** identifies objects inside a token, requiring conventions to prevent collisions.

**Never treat a session handle as a durable key ID.** Inventory should track **logical key ID + version + provider/partition reference + a provider-guaranteed stable object identifier**, with reconciliation workflows.

### 7.1. Token Keys Differ from Session Keys

Some APIs generate **session-only keys** versus **persistent token keys**. Storage, backup, and lifecycle policies differ drastically:

- **Ephemeral/session keys:** need not outlive the session; created and discarded by protocols.
- **Persistent token keys:** require inventory, owners, activation, cryptoperiods, rotation, and backup policies.
- **Imported keys:** may have existed outside the token previously; provenance differs from internally generated keys.
- **Derived keys:** produced from KDFs/keying material; require key separation and distinct policies.

Never assume `KeyGenerator.generateKey()` through a PKCS#11 provider always yields a **persistent token key**; persistence and attributes depend on provider/token config and key templates.

### 7.2. Rules for Storing Raw Keys

For **private signing keys or long-lived KEKs**, when policy mandates non-extractability, generate inside the approved security boundary and block exports per HSM capabilities. For **DEKs handling bulk encryption**, some systems use the HSM/KMS to produce **temporary plaintext DEKs in trusted workloads** alongside wrapped DEKs for storage; in that case, raw DEKs **exist outside the HSM by design**, requiring memory/trace/dump protections and short lifetimes.

**A non-exportable private key does not keep `Decrypt` plaintext inside the HSM.** If APIs return plaintext to workloads, protecting business assets and transport remains mandatory.

## 8. Interfaces and APIs: PKCS#11, JCA/JCE, KMIP, and KMS APIs

Applications access virtual HSMs through different layers. Distinguish the **interface** from the **execution assurance**.

| Interface | What It Targets | Checks Needed |
| --- | --- | --- |
| **PKCS#11** | Tokens, key objects, sessions, crypto mechanisms | Provider module, slot/token selection, permissions, persistence, mechanism support |
| **JCA/JCE** | Java `KeyStore`, `Signature`, `Cipher`, `KeyGenerator` abstractions | Exact provider selected; no silent fallback outside HSM |
| **KMIP** | Key object/operation management protocol in some infrastructures | Actual profile/implementation, authentication, and semantics |
| **REST/gRPC KMS API** | Managed keys, IAM, audits, wrap/encrypt/sign per vendor | Key types, states, grants, key versions, whether API returns raw DEKs |
| **Vendor SDK/CLI** | Specialized operations: partition admin, backup, firmware | CLI privileges, auditing, environments, versions |

### 8.1. Why Calling `Signature.getInstance(...)` Alone Is Not Enough

In Java, omitting the provider lets JCA pick a software provider by priority order. When a key lives in a token, some providers require keeping the key object inside that provider, whereas certain operations might **fall back outside the HSM** or fail incompatibly.

To **avoid false confidence**, whenever HSM execution is mandatory:

1. Select the **specific PKCS#11/HSM provider** per approved config.
2. Retrieve key objects via that provider's `KeyStore`/API.
3. Verify `Sign`/`Decrypt` mechanisms supported by the token.
4. Check **operations in HSM audits**, not merely Java's `Signature` class name.
5. Never call `getEncoded()` to grab private keys as "proof" of token connection.

### 8.2. Sessions, Logins, and PINs

Tokens requiring login use **PINs or vendor-specific authentication**. A PIN is a **sensitive credential**—supply it over secure channels, never hardcode it in repositories, readable env vars, or logs.

HSMs may define **Security Officer, Crypto Officer, Crypto User**, or custom roles. **Token administration roles should not be equated with private-key signing rights**, and logging in with a credential should not automatically unlock every key object.

## 9. Java 17: Accessing a Virtual HSM via PKCS#11

The following code shows how a Java 17 app **configures the `SunPKCS11` provider**, opens a `PKCS11` `KeyStore`, obtains a **private key handle** from the token, and asks the token to sign a demo message. It **does not generate or export private keys**.

**Prerequisites:** a vendor PKCS#11 library, configured/authenticated token/partition, an **RSA private key pre-provisioned with the matching alias**, and HSM support for the RSA signing mechanism. This code can run against a software token in dev, which **does not prove hardware isolation**. Tokens differ in key aliases, PINs, logins, and provider-specific configs; adapt to product documentation.

### 9.1. Illustrative Provider Configuration

~~~text
# pkcs11-demo.cfg — illustrative example, not a file present in the project
name = ExampleVirtualToken
library = /opt/vendor/libpkcs11.so
slotListIndex = 0
~~~

Library path and slot index are **placeholders**; do not copy verbatim. `slotListIndex=0` is the **library's enumerated slot index**, not necessarily partition 0 or the first tenant on every device. Production requires stable token selection, token serial/identity checks, and safeguards against pointing at the wrong partition on topology changes.

### 9.2. Java 17 Example

~~~java
import java.io.Console;
import java.nio.charset.StandardCharsets;
import java.security.Key;
import java.security.KeyStore;
import java.security.PrivateKey;
import java.security.Provider;
import java.security.Security;
import java.security.Signature;
import java.util.Arrays;

public final class VirtualHsmPkcs11Demo {
    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: java VirtualHsmPkcs11Demo <configPath> <keyAlias>");
        }
        String configPath = args[0];
        String keyAlias = args[1];

        // Module jdk.crypto.cryptoki / SunPKCS11 provider must be available.
        Provider base = Security.getProvider("SunPKCS11");
        if (base == null) {
            throw new IllegalStateException("SunPKCS11 unavailable");
        }
        Provider tokenProvider = base.configure(configPath);
        Security.addProvider(tokenProvider);

        Console console = System.console();
        if (console == null) {
            throw new IllegalStateException("Run from a secure terminal");
        }
        char[] pin = console.readPassword("Token PIN: ");
        if (pin == null) {
            throw new IllegalStateException("PIN required");
        }

        try {
            if (pin.length == 0) {
                throw new IllegalStateException("PIN required");
            }
            KeyStore token = KeyStore.getInstance("PKCS11", tokenProvider);
            token.load(null, pin);

            // Token-specific: many providers take null after login;
            // some require different key/credential retrieval.
            Key object = token.getKey(keyAlias, null);
            if (!(object instanceof PrivateKey privateKey)) {
                throw new IllegalStateException(
                        "Alias must refer to an authorized private key");
            }

            // Specify provider explicitly to avoid silent software fallback.
            // SHA256withRSA is a compatibility demo; for new systems,
            // consider RSA-PSS or other algorithms per policy/HSM support.
            Signature signer = Signature.getInstance(
                    "SHA256withRSA", tokenProvider);
            signer.initSign(privateKey);

            byte[] message = "Authorized demo message"
                    .getBytes(StandardCharsets.UTF_8);
            signer.update(message);
            byte[] signature = signer.sign();

            // Signature is public output; print only minimal metadata.
            System.out.println("Signed via provider: "
                    + tokenProvider.getName());
            System.out.println("Signature bytes: " + signature.length);
            // Never print PIN, raw private key, key.getEncoded(), or tokens.
        } finally {
            Arrays.fill(pin, '\0');
        }
    }
}
~~~

### 9.3. Reading the Code Accurately

1. **`Security.getProvider("SunPKCS11")` and `configure(...)`:** requires the corresponding JDK module/provider and installed token library. Some environments require module flags or native library paths.
2. **`KeyStore.getInstance("PKCS11", tokenProvider)`:** reads key objects exposed by the provider/token; **does not mean every alias belongs to the current tenant**—authorization and token selection must still hold.
3. **`Signature.getInstance(..., tokenProvider)`:** binds the operation to the specified provider, avoiding accidental software provider selection. Still verify the active provider and HSM audits.
4. **`token.getKey(keyAlias, null)`:** an **illustrative retrieval** that varies by vendor; some HSMs require different mechanisms, logins, or alias mappings.
5. **`SHA256withRSA`:** chosen for compatibility demonstration, not recommended by default for all new deployments. For RSA-PSS/Ed25519/ECDSA, choose mechanisms, hashes, and parameters per approved profiles and hardware support.
6. **`pin` as `char[]`:** enables clearing the application's copy after use; copies in runtime/native providers and console input buffers are not guaranteed fully wiped. Never hold PINs in `String` long-term.
7. **No key export:** calling `Sign` **does not prove the private key cannot be extracted under other privileges**; verify key attributes, IAM, provider assurance, and negative tests.

### 9.4. Important Limitation: Runnable Code ≠ Using a Real HSM

Swapping the PKCS#11 library for a **software HSM/emulator** lets the exact same program run. This sample teaches **provider integration and operations**, not hardware certification. Production use demands **key ceremonies, approved generation, non-extractability, access governance, auditing, HA, and boundary evidence**.

**Never use demo signing code to authorize real transactions:** signing services must verify user/tenant identity, canonicalized content, business approvals, and replay protection **before** invoking HSM `Sign`. The HSM only performs signing permitted by IAM/key attributes; it does not understand the financial intent of a payload.

## 10. Generating and Storing Private Keys: Import vs. Generate

Two architectural choices carry very different consequences:

| Key Creation Approach | Storage Model | Primary Risks |
| --- | --- | --- |
| **Generate within hardware-backed HSM partition** | Key material created inside security boundary per assurance | Misconfigured permissions, firmware, partition selection, API misuse |
| **Generate in app then import** | Raw private key existed in JVM/host memory | Copies in RAM/logs/backups prior to import; weaker origin assurance |
| **Import from source HSM via wrapped transfer** | Transfer protected by vendor mechanisms | Trust in source HSM, wrapping protocol, copies, import policy |
| **Generate inside software HSM on VM** | Key stored under host/VM software controls | Privileged host, filesystem/snapshot/memory extraction |
| **Derive from master key or agreement** | Child key derived via approved KDF/key schedule | Key separation, source entropy, context traceability, cryptoperiod |

If key generation policy mandates **"private signing keys are generated inside the HSM and non-exportable,"** you cannot run `KeyPairGenerator` in the JVM, import afterward, and label metadata `HSM_GENERATED`. **Creation origin is part of provenance, not merely current storage state.**

### 10.1. Attributes to Lock Down Before Generation

- Key type/algorithm/curve/size (e.g., AES-256, RSA-PSS profile, ECDSA P-256, Ed25519).
- `SIGN`, `VERIFY`, `ENCRYPT`, `DECRYPT`, `WRAP`, `UNWRAP`, and permitted purpose.
- Persistent token key vs. session-only object.
- Extractability and permitted backup/restore mechanisms.
- Owner, tenant, partition, environment, key ID/version, cryptoperiod.
- Admin/provisioner roles, key-usage principals, and approval/quorum rules if needed.
- Auditing and provider-issued generation provenance evidence.

**Not every virtual HSM supports every algorithm or attribute.** If a token lacks AES-GCM, Ed25519, or RSA-PSS with required parameters, fail closed or switch to an approved architecture/profile—never fall back silently to a software provider.

## 11. Virtual HSMs in the Key Lifecycle

**Key lifecycle** spans generation, provisioning, activation, usage, rotation, retirement, revocation, and destruction. A virtual HSM implements only part of this engine; an **`ACTIVE`** state in inventory and an **`Enabled`** state in the provider need not match directly.

~~~mermaid
flowchart TD
    Need[Key owner defines purpose / risk] --> Gen[Generate or Import per policy]
    Gen --> Register[Register key ID/version + provider reference]
    Register --> Pre[PRE_ACTIVE: approval / IAM / activationAt]
    Pre --> Active[ACTIVE: proper usage / cryptoperiod]
    Active --> Rotate[Rotation: create new material]
    Active --> Suspend[Suspend / Revoke upon incident]
    Rotate --> Retire[Retired: no new protection]
    Retire --> Dep[Check ciphertexts, backups, certificates]
    Suspend --> Incident[Incident response + impact assessment]
    Incident --> Dep
    Dep --> Destroy[Destroy per retention / crypto-erasure]
    Active --> Audit[Operation audit / quotas]
    Destroy --> Audit
~~~

### 11.1. States and Cryptoperiods

Inventory typically requires:

- `createdAt`: creation timestamp or provider confirmation time.
- `activationAt`: earliest policy-approved usage time.
- `newUseUntil`: end of window for **creating new protections**.
- `oldUseUntil`: end of window for processing historical data when policy allows.
- `suspendedAt`/`revokedAt`: incident or privilege withdrawal timestamps.
- `destroyedAt`: destruction evidence per provider semantics.

**Virtual HSMs do not enforce one uniform state machine across platforms.** Many providers expose `Enabled`/`Disabled`/`PendingDeletion`, while appliances carry their own key flags and token states. Disabling a key in an HSM may block **all APIs** rather than offering a "decrypt-only" mode. Design legacy-data handling around actual supported provider features.

### 11.2. Rotation and Aliases

A logical key `invoice-signing` may span versions `v4` and `v5`. When rotating:

1. Generate `v5` with an approved generator/provider.
2. Register the key object reference and policy; place `v5` in pre-active if needed.
3. Distribute public keys/certificates ahead of cutover if verifiers require preparation.
4. Activate `v5` and switch `primary for sign new`.
5. Stop new signing under `v4`; keep **public keys/certificates** for historical verification per policy.
6. Evaluate archiving and destruction criteria for the old private key.

**Never treat renaming an alias/label as generating new key material.** If the old key leaked, generate fresh material and run incident response; renaming does not deprive adversaries of their copy.

## 12. DEK, KEK, and Envelope Encryption with Virtual HSMs

Applications often encrypt large data volumes. Sending all plaintext through an HSM block-by-block is often unsuitable for **throughput, latency, and API design**.

A common pattern is **envelope encryption**:

1. Generate a high-entropy **DEK (Data Encryption Key)** in a policy-approved boundary.
2. Use the DEK with an AEAD like **AES-GCM/ChaCha20-Poly1305** to encrypt data inside an authorized workload.
3. Use a **KEK (Key Encryption Key)** in KMS/HSM to **wrap/protect the DEK**.
4. Persist `ciphertext`, authentication tag, nonce/AAD context, `wrapped DEK`, and key reference/version.
5. On read, verify tenant/resource authorization before unwrapping the exact version and decrypting/verifying AEAD.

~~~mermaid
sequenceDiagram
    participant App as Data service
    participant Policy as IAM / tenant authorization
    participant VHSM as Virtual HSM / KEK
    participant DB as Storage
    App->>Policy: Request encrypt for tenant A record
    Policy-->>App: Approved for resource and purpose
    App->>VHSM: Generate/Wrap DEK per key-v2
    VHSM-->>App: Wrapped DEK + DEK per API/profile
    App->>App: AEAD encrypt with DEK and safe nonce
    App->>DB: Store ciphertext + tag + nonce + wrapped DEK + key version
    DB-->>App: Old record and key version
    App->>Policy: Check record read authorization
    Policy-->>App: Approved
    App->>VHSM: Unwrap using stored KEK version
    VHSM-->>App: DEK if operation authorized
    App->>App: Verify AEAD before decrypting
~~~

The diagram depicts **an architecture where temporary plaintext DEKs appear in the workload**. Real APIs vary: some platforms support only token wrap/unwrap, some offer `GenerateDataKey`, and some keep DEKs inside the HSM and process data there. **Never assume every virtual HSM returns plaintext DEKs.**

### 12.1. Difference Between Rewrap and Re-encrypt

| Scenario | Operation to Consider | Why? |
| --- | --- | --- |
| Scheduled KEK rotation, no sign of DEK leak | **Rewrap DEK** under new KEK | Avoids re-encrypting all bulk data |
| DEK exposed | **New DEK + re-encrypt data** | Rewrapping does not alter the exposed DEK bytes |
| Both KEK and old wrapped DEKs stolen | Evaluate **new DEKs and re-encryption**, beyond rewrap | Adversary can still recover DEKs from old copies |
| Old key deleted while backups still hold wrapped DEKs | Risk of restore failure | Check dependencies before destruction |

### 12.2. Nonce Uniqueness

An HSM-generated strong AES key does not keep AES-GCM safe if the application reuses the **same `(key, nonce)` pair**. Nonces need not be secret, yet **must never repeat** per key for AES-GCM and ChaCha20-Poly1305. Key owners and app teams must govern nonce strategies, usage limits, counters/namespaces, and rotation—especially across multiple nodes or VM snapshot rollbacks.

### 12.3. Key Usage Permission Differs from Data Read Permission

Even when an app holds `Unwrap` permission in an HSM, it must verify **tenant, owner, resource, and purpose** before returning plaintext. A virtual HSM cannot enforce all business rules. Never allow clients to send arbitrary `keyId` values and turn the HSM into a **decrypt oracle** for unauthorized data.

## 13. Virtual HSMs for Digital Signatures and PKI

Applications frequently keep **signing private keys** inside an HSM while serving **public keys/certificates** to verifiers. Architecture:

~~~mermaid
flowchart LR
    Business[Business authorization: who may sign this document?] --> Signer[Signing service]
    Signer --> IAM[HSM operation IAM / policy]
    IAM --> VHSM[Virtual HSM holding private signing key]
    VHSM --> Sig[Signature output]
    Public[Public key / certificate registry] --> Verify[Verifier]
    Sig --> Verify
    Message[Exact message bytes] --> Verify
    PKI[CA / trust chain / revocation] --> Verify
    Audit[Audit key version + request approval] --> Signer
    Audit --> VHSM
~~~

**Non-exportable** private keys lower material-copy risks, yet attackers permitted to call HSM `Sign` can still **create forged signatures**. Thus, signers must:

- Authenticate both workload and caller.
- Verify **business authorization, signable object, and transaction approval**.
- Canonicalize message/contract bytes prior to signing ("what you see is what you sign").
- Restrict key usage by algorithm, tenant, service, and cryptoperiod.
- Enforce anti-replay/duplicate-sign controls per risk model and log sufficient audit trails.
- Distribute public keys/certificates via clear **trust bindings**.

### 13.1. Public-Key Verification Has Its Own Lifecycle

Post-rotation, private key `v4` may stop new signing, while its public key or certificate remains needed to **verify historical signatures**. Mathematical verification `Signature.verify() == true` **does not prove a transaction was authorized** or created prior to key compromise.

Account for **certificate chains, key usage/EKU, CRL/OCSP revocation status, trusted timestamps**, and historical verification rules. An **HSM key alias now pointing to v5** does not mean historical signatures must validate under public key v5.

### 13.2. When a Private Signing Key Is Suspected Compromised

1. Block new `Sign` calls on affected keys/versions and isolate principals.
2. Determine **raw key extraction** vs. **API misuse** (different impact scopes).
3. Update certificate/public-key trust or revocation as needed.
4. Generate new keys inside an approved boundary and publish new trust.
5. Audit signatures issued during the incident window; never rely solely on `Verify`.

**Disabling a key in an HSM does not automatically update JWKS or CRLs for verifiers.**

## 14. Key Owners, Custodians, IAM, and Quorum Approvals

Virtual HSMs change how resources are provisioned, **not organizational accountability**.

| Role | Responsibilities | Should Not Have by Default |
| --- | --- | --- |
| **Key owner** | Purpose, cryptoperiod, policies, rotation/revocation, risk acceptance | Raw private keys, unbounded `Sign`/`Decrypt` |
| **HSM custodian/operator** | Partitions, firmware, backups, key generation per approval | Rights to sign transactions or read business plaintext |
| **Security administrator** | IAM baselines, separation of duties, incident response, controls | Ability to alter all audits and grant self-permissions |
| **Application key user** | `Sign`/`Wrap`/`Unwrap` on authorized operations and resources | `DeleteKey`, `ExportKey`, altering partition policies |
| **Data owner** | Data classification, read authorization, retention | Direct custody of private signing keys |
| **Auditor** | Inspect metadata, evidence, and control tests | Export secrets or perform `Decrypt` |

### 14.1. Separation of Duties

Someone able to **create partitions**, **edit IAM**, **generate root keys**, **export backups**, and **delete audit logs** can bypass multiple control layers. Separate roles under **least privilege**.

Sensitive operations—such as **root KEK export/import, enabling export policies, restoring key backups, or permanent destruction**—may require **M-of-N quorum approval** spanning Security, Key Owner, and Data Governance by risk tier. However, **quorum workflows must be enforced on the real API path**; two UI "Approve" buttons do not block an admin holding direct API credentials.

### 14.2. Break-Glass During Incidents

If a service is actively forging signatures, **emergency containment** may require immediately disabling/revoking `Sign` per runbook without waiting on a quorum meant for **permanent key destruction**. Emergency access requires **narrow scope, TTL, auditing, post-incident review, and clear ownership**. Never use emergencies as an excuse to export private keys or delete KEKs while backups depend on them.

### 14.3. Identity Mapping

A service account may access a partition via client certificates or token credentials. If that service account is compromised, physical keys might stay unextracted while the attacker abuses APIs. Verify **actual identities, mTLS bindings, token PIN/IAM scopes, key usages, and transaction authorization**, while monitoring anomalies in audit logs.

## 15. High Availability, Backups, and Disaster Recovery

HSMs typically support critical continuous workflows, so "keeping keys non-exportable" must coexist with **recoverability and availability**.

### 15.1. HA and Replication

An HSM cluster may involve:

- Multiple nodes serving signing/wrapping requests.
- Key-object synchronization or backup/restore mechanisms per vendor.
- Dedicated connectivity, load balancing, health checks, and failover.
- State/role/token synchronization and compatible firmware versions.

**Never assume key objects automatically appear on another node** simply because both share a partition name. Verify **replication, supported import/restore, and consistency policies** match design expectations.

### 15.2. Backing Up Key Material

Backups are exceptionally sensitive:

- **Hardware-backed HSMs:** may provide vendor-wrapped/protected backups, domain keys, or HSM-to-HSM secure migration. Use **vetted official mechanisms**.
- **Software HSMs:** may store at-rest encrypted databases/files, yet host/snapshots and file-unlocking keys must be evaluated; cloning a VM image clones sensitive data.
- **Non-extractable keys:** disallow raw export, yet **backup/migration** can follow separate semantics. Never equate "no raw export" with "unrecoverable within the cluster."
- **Root/recovery keys:** may involve **dual control, split knowledge, or threshold recovery** as required; never mistake 2-of-3 approvals for 2-of-3 cryptographic secret shares.

### 15.3. Testing DR Without Exposing Secrets

Do not simply confirm backup files exist. Run **restore rehearsals** in approved environments verifying:

1. Exact key IDs/versions and owners/partitions.
2. Key flags, object attributes, and permissions post-restore.
3. Ability to **unwrap old DEKs** or **verify old signatures** per policy.
4. Zero unintended key copies outside authorized regions.
5. Alignment between audits, key inventory, and restored state.
6. Ability to meet agreed RTO/RPO targets.

**Deleting a KEK or partition before checking backups can render vast amounts of ciphertext unreadable.** Conversely, backups holding unprotected root secrets become dangerous key-exfiltration targets.

## 16. Performance, Latency, and Operating Virtual HSM Clusters

Software, networks, and HSMs carry distinct cost profiles:

- **Local JCA AES-GCM** on CPU processes bulk data at low latency.
- **Network HSMs/KMS** incur round trips, authentication overhead, and potential rate limits/quotas.
- **RSA/ECDSA/Ed25519 signing** in HSMs fits many non-extractable key needs, with throughput governed by model, algorithm, and partition.
- **Bulk encryption** often favors envelope encryption: HSM wraps/unwraps DEKs while applications encrypt data via AEAD in trusted memory.

### 16.1. Operational Metrics

| Metric | What to Watch |
| --- | --- |
| `signLatencyP95`/`P99` | Does transaction signing meet SLAs? |
| `unwrapLatency` | Are HSM-dependent data reads bottlenecked? |
| `sessionsInUse` | Is the session pool nearing saturation? |
| `operationRate` | Approaching quota or capacity limits? |
| `authFailureRate` | Misconfigured PINs/credentials or brute-force attempts? |
| `partitionIsolationAlerts` | Cross-tenant access attempts or quota abuse? |
| `replicationLag` | Have new key versions propagated to all nodes? |
| `keyStateMismatch` | Inventory shows `ACTIVE` while HSM shows disabled? |
| `backupRestoreResult` | Actual recoverability status? |

Never quote one **fixed TPS or latency number** for "virtual HSMs in general"; benchmark your exact **hardware/virtualization mode, region, algorithms, key sizes, concurrent sessions, provider, and network topology**.

### 16.2. Avoid Security-Downgrading Fallbacks

If the HSM times out, **never silently fail over to signing with a PEM private key inside the JVM** just to maintain throughput. Policies must define fail-closed behavior, retries/idempotency, timeouts, circuit breakers, and approved DR routes.

For high-impact signing/payment flows, uncontrolled fallbacks completely defeat holding keys inside an HSM.

## 17. Key Inventory and Provenance Evidence for Virtual HSMs

A sound key inventory answers **which partition holds the key, who owns it, its version, where it was generated, when it is usable, and who may invoke it**.

### 17.1. Sample Metadata

~~~json
{
  "keyId": "invoice-signing",
  "keyVersion": "v5",
  "keyClass": "ASYMMETRIC_PRIVATE",
  "algorithm": "RSA-PSS",
  "purpose": ["SIGN"],
  "ownerTeam": "invoice-security",
  "tenantScope": "production/tenant-a",
  "storageType": "HARDWARE_BACKED_PARTITION",
  "providerRef": "hsm://example/partition-a/keys/invoice-v5",
  "partitionRef": "partition-a",
  "generationMethod": "GENERATED_WITHIN_PROVIDER",
  "exportPolicy": "NON_EXTRACTABLE",
  "providerEvidenceRef": "provider-key-generation-731",
  "lifecycleState": "PRE_ACTIVE",
  "createdAt": "2026-11-28T02:00:00Z",
  "activationAt": "2026-12-01T00:00:00Z",
  "newUseUntil": "2027-06-01T00:00:00Z",
  "policyRevision": 12,
  "approvalRef": "KEY-CHANGE-205",
  "auditRef": "hsm-key-activity-00142"
}
~~~

This is an **illustrative schema**, not a universal product API format. Values like `HARDWARE_BACKED_PARTITION`, `NON_EXTRACTABLE`, and `GENERATED_WITHIN_PROVIDER` **may be recorded as verified claims only when backed by appropriate provider/assurance evidence**.

### 17.2. Relationship Between Logical Keys and Provider Objects

Never rely on `alias=current` as proof of key version. Aliases shift during rotation, whereas historical ciphertexts/signatures require exact key IDs/versions. Provider object handles can also shift across sessions/restarts. Inventory requires **governed, auditable mapping rules**.

### 17.3. Audits Must Not Contain Raw Keys

Audits should record `principal`, `tenant`, `operation`, `keyId`/`version`, `partition`, `policyRevision`, `result`, timestamp, and correlation ID—**never private keys/DEKs/KEKs, PINs, PSKs, plaintext, or bearer tokens**. Metadata itself also needs protection since it can reveal system topology, customer activity, or tenant privileges.

## 18. Auditing, Compliance, and Practical Verification

A product sheet claiming "HSM-backed" does not close a security review. Combine **vendor documentation/evidence**, deployment configurations, API tests, and runtime audits.

### 18.1. Audit Questions

| Area | Question / Check |
| --- | --- |
| **Security boundary** | Within which exact boundary are private keys generated and stored? |
| **Certification** | Are the module, version, mode, and key types within the published assurance scope? |
| **Isolation** | Can another tenant view key metadata/objects or invoke operations? |
| **IAM** | Are principals restricted to permitted key usages, purposes, and environments? |
| **Admin separation** | Who can create partitions, run backups, import/export, alter policies, and delete keys? |
| **Auditing** | Are operations and state transitions traceable, tamper-resistant, and privilege-separated? |
| **Rotation** | Does rotation create fresh material, update versions, and preserve legacy reads? |
| **Recovery** | Are restores tested and do attributes/permissions remain intact? |
| **Incidents** | Can you revoke quickly, catch stale tokens/caches, and detect anomalies? |
| **Fallbacks** | Does an HSM outage fall back to an unapproved software key? |

### 18.2. Negative Tests

Run checks using **test keys and least-privilege accounts**, never raw production keys:

- Tenant A cannot list or access Tenant B's keys.
- Key users cannot export private keys or alter permissions.
- Key operators cannot sign business documents if lacking `Sign` rights.
- Signing fails when keys are pre-active, revoked, or past signing periods.
- Clients cannot target another partition simply by changing key labels.
- Unauthorized `Sign`/`Unwrap` fails at the HSM/API, not just in the UI.
- HSM unavailability never triggers software private-key file fallbacks.
- Restored keys do not silently activate without valid approvals/inventory.
- Audits log **actual provider object/key versions**, not merely requested aliases.

**A test showing `getEncoded() == null` does not prove hardware extraction resistance.** Evaluate attributes and key assurances against the real provider security boundary.

## 19. Practical Scenario: Migrating a Signing Key from a PEM File to a Virtual HSM

Suppose an organization signs invoices with a **PEM file private key** on a server. The goal is moving to a **hardware-backed virtual HSM partition** to curb private-key copying and separate operational duties.

### Phase A — Design and Classification

The **key owner** defines `SIGN` requirements, algorithms, cryptoperiods, certificate chains, issuers, verifiers, and invoice retention periods. **Security** models threats: compromised hosts, abused signing services, privileged operators, and cluster outages.

Verify that the virtual HSM genuinely provides a **hardware-backed boundary**, non-extractability, and approved signature algorithms. If it is merely a **software HSM in a VM**, never claim host-level key copying risks are mitigated like hardware.

### Phase B — Generate New Keys Inside the Boundary

The preferred path for keys requiring non-extractability is **generating inside the approved HSM partition** and recording provider key references and versions in inventory. **Never import the old PEM private key** and label it "generated inside HSM"; copies previously existed outside the boundary. If import is necessary for compatibility, log accurate provenance and a sunset date.

### Phase C — Update Signing Application

The signing service uses JCA/PKCS#11 or vendor SDKs per capabilities. Before every `Sign`, verify **business permissions, tenant, canonicalized content, and key state**. Audits log **actual key ID/version** and outcome, never private keys.

### Phase D — Transition Trust

Distribute new public keys/certificates through trusted channels. With JWT/JWKS, verifiers track `kid`/issuer/key versions and cache policies. Never drop old public keys prematurely while valid historical signatures/tokens remain verifiable. For PKI signing, handle **CA chains, certificate validity, CRL/OCSP, and trusted timestamps**.

### Phase E — Rotation, Incidents, and Recovery

Once the old signing key finishes its signing window, promote the virtual HSM key to primary. Test **signing continuity, verifier acceptance, backups, HA failover, and incident response**. If the old PEM risked exposure, evaluate **revocation and potentially forged historical signatures** rather than merely swapping keys.

### Common Migration Mistakes

**Mistake 1 — Wrong provider:** Java silently runs `Signature` on a software provider because provider/token wasn't specified, defeating the architecture. Verify HSM audits and provider selection.

**Mistake 2 — Wrong partition:** client uses a default slot index after a topology shift, signing with another tenant's key or failing. Enforce stable identity/token selection and access controls.

**Mistake 3 — Overly broad `Sign`:** private key stays in the HSM, yet the service signs any payload submitted. Attackers compromising the API still mint valid signatures. Enforce business authorization.

**Mistake 4 — Missing DR:** primary HSM cluster fails and backups were never restore-tested; signing halts. Run capacity/recovery rehearsals and evaluate vendor key replication.

## 20. Common Mistakes

| Mistake | Consequence | Proper Practice |
| --- | --- | --- |
| Calling a VM running SoftHSM a physical HSM | Overstates extraction resistance | Verify hardware boundary and provider assurances |
| Treating a logical partition as dedicated hardware | Ignores shared failure domains | Document tenant isolation and shared infrastructure |
| Relying on `CKA_EXTRACTABLE=false` in an emulator | Misses host-level keystore reading | Threat-model host/hypervisor and key origin evidence |
| Generating keys in JVM, importing, marking HSM-generated | False provenance; host copies may linger | Generate in HSM when policy requires; log true origin |
| Dropping `Sign` IAM because the key is non-exportable | Attackers abuse API to forge signatures | Enforce business authorization and operation audits |
| Calling JCA without specifying the provider | Software provider may be selected | Specify explicit provider and verify HSM execution |
| Hardcoding PINs in source/config | Leaks HSM credentials | Secure input/credential delivery, role separation |
| Using arbitrary slot indexes per tenant | Targets wrong token/partition | Stable token selection and negative tests |
| Storing session key handles as permanent IDs | Mappings break after reconnects | Logical keys/versions and stable provider references |
| Confusing token vs. session keys | Keys vanish after restart or mis-backup | Persistent object attributes and lifecycles |
| Falling back to PEM files on HSM timeouts | Downgrades security boundary | Fail closed or use approved DR routes |
| Deleting KEK while backups still hold wrapped DEKs | Renders data undecryptable | Dependency inventory, rewrap/restore before destruction |
| Rewrapping an exposed DEK and calling it safe | Adversary still holds old DEK | New DEK and data re-encryption as needed |
| Ignoring nonce policies under AES-GCM | Risk of `(key, nonce)` reuse | Nonce uniqueness and usage bounds |
| Sharing admin privileges across all tenants in one partition | Cross-tenant misuse | SoD and IAM/tenant isolation |
| Failing to audit provider state/versions | Cannot trace incidents accurately | Provider logs + immutable inventory events |
| Applying HSM's FIPS scope to all apps/gateways | Inaccurate compliance claims | Verify exact boundary, operations, and modes |
| Using VM/software-token backups like HSM backups | Creates uncontrolled secret copies | Vendor backup/escrow and DR controls |
| Skipping restore/failover tests | Service outages on node failures | Rehearsals, RTO/RPO, quorum where needed |
| Removing old public keys right after signer rotation | Breaks historical signature verification | Retention/trust policies with timestamp evidence |

## 21. Virtual HSM Deployment Checklist

- [ ] Determined whether the **virtual HSM is a hardware partition, managed service, or software emulator**?
- [ ] Obtained clear evidence of **security boundary, key origin, exportability, and assurance/certification scope**?
- [ ] Threat-modeled **host/hypervisor, control plane, HSM API principals, tenant isolation, backups, and networks**?
- [ ] Non-extractable private signing keys/KEKs **generated inside approved boundaries**, without treating imports as equivalent?
- [ ] Tested **algorithms, mechanisms, key types, key sizes/curves**, and PKCS#11 token capabilities?
- [ ] Separated **Security Officer, HSM operator, key owner, key user, data owner, and auditor**?
- [ ] IAM/HSM policies enforce **least privilege** and block unauthorized `Sign`/`Unwrap`/`Export`/`Delete` at execution points?
- [ ] High-risk changes (root/trust/export/delete) enforce **quorum approval/separation of duties** by risk tier?
- [ ] Protected **credentials/PINs, mTLS channels, token selection, and session lifecycles**?
- [ ] JCA/JCE apps explicitly select the right provider and never fall back to unapproved software keys?
- [ ] Key inventory records **logical key ID/version, partition/provider ref, owner, usage, origin, state, cryptoperiod, and audit evidence**?
- [ ] Distinguished persistent token keys, session keys, imported keys, and derived keys?
- [ ] DEK/KEK design includes **envelope encryption, wrapped DEKs, key references, tenant/AAD, and nonce strategies**?
- [ ] Digital signing covers **business authorization, public key/certificate distribution, rotation, and historical verification**?
- [ ] Established **HA, replication, backups, restore tests, RTO/RPO**, plus cluster-outage plans?
- [ ] During incidents, can **block operations promptly** and distinguish API abuse from raw key compromise?
- [ ] HSM and application audits log **actual key versions, principals, operations, tenants, and outcomes** without raw secrets?
- [ ] Executed **negative tests for cross-tenant, export-denied, permission-denied, revoked/pre-active, and no-fallback**?
- [ ] Benchmarked **latency, throughput, sessions, noisy-neighbor contention**, and quotas under realistic loads?
- [ ] Verified compliance attributes against actual **modules/modes/versions**, not brochures?
- [ ] Migration/rotation plans account for **backups and dependent data**, never deleting old keys prematurely?

## 22. Self-Check Questions

**1. Is a virtual HSM always a hardware HSM?**  
No. The term can refer to a logical hardware partition, a managed service, or a software emulator. Verify the actual protection boundary.

**2. Does SoftHSM supporting PKCS#11 guarantee non-extractability against a host administrator?**  
Not on its own. It emulates token attributes and APIs, yet key material in software/host environments carries a different risk profile from physically tamper-resistant hardware.

**3. Why can a non-exportable private signing key still be abused?**  
An attacker holding valid credentials and `Sign` privileges can ask the HSM to sign unauthorized payloads without ever seeing the private key bytes.

**4. Does the PKCS#11 interface prove operations run inside a physical HSM?**  
No. Both software tokens and hardware-backed providers implement the same interface; verify key origin and boundary assurances.

**5. Why is calling `Signature.getInstance("SHA256withRSA")` without specifying a provider risky?**  
JCA picks providers by priority order. When hardware execution is mandatory, specify the exact provider and verify actual execution.

**6. Should PKCS#11 session key handles be stored as permanent key IDs?**  
No. Handles/sessions can change; inventory requires logical key IDs/versions and stable provider object references.

**7. When rotating a KEK, is switching the alias to the new key enough to finish rotation?**  
No. Generate fresh material, migrate new writes, rewrap DEKs/backups, and verify dependencies; aliases are merely pointers.

**8. When a DEK leaks, is rewrapping it under a virtual HSM KEK sufficient remediation?**  
No. The old DEK remains exposed; evaluate generating a new DEK, re-encrypting data, and reviewing already-captured ciphertexts.

**9. Why must backups and restores be tested even when an HSM supports HA?**  
HA nodes do not guarantee valid backups, accurate versions/permissions, or recoverability after catastrophic logical or administrative failures.

**10. Does an HSM's FIPS validation automatically cover all gateways, apps, and workflows?**  
No. Validation applies only to the specified module, configuration, and operations; IAM, backups, auditing, and app authorization must still be verified.

**11. In a shared virtual HSM, how do you curb the risk of Tenant A accessing Key B?**  
Enforce partition/namespace isolation, IAM and operation-level access controls, validated token selection, negative tests, auditing, and strict governance of shared admins.

**12. If an HSM becomes unavailable, should the app fall back to a file-stored private key to keep signing?**  
Never do so automatically if policy mandates HSM custody. Follow an approved availability/DR strategy or fail closed per risk tier.

## Key Takeaways

**A virtual HSM abstracts and allocates key-management services/access into logical units; "virtual" alone does not specify hardware or software custody.** It may be a **hardware-backed partition**, a **managed HSM service**, or a **software token/emulator**, each with distinct risks. Sound design proves **security boundaries, key origins, non-extractability, tenant isolation, and execution-point HSM/KMS permissions**—not merely product labels or runnable PKCS#11 calls. Throughout the key lifecycle, integrate **key owners, IAM/quorums, key inventory, cryptoperiods, activation, rotation, revocation, backup/DR, and auditing**, while distinguishing **DEK/KEK envelope encryption, private signing keys/PKI, HMAC/PSKs, and session keys**. The real value of a virtual HSM is **delivering a verifiable, operable protection boundary suited to critical keys**—never replacing a secret file with a safer-sounding name.
