# FIPS 140 Boundary

The FIPS 140 boundary defines which components belong to a cryptographic module evaluated and validated under the FIPS 140 standard. This boundary indicates which hardware, firmware, software, interfaces, cryptographic services, and protection mechanisms fall inside module scope, while clarifying which components lie outside and interact with the module only through defined interfaces.

Within module SECURITY_KEY_MANAGEMENT_FUNDAMENTALS, understanding the FIPS 140 boundary helps evaluate where key material is generated, stored, used, and protected. An application calling a KMS or HSM does not automatically place the entire application, data, or every cryptographic operation within FIPS validation scope. Scope is defined by the certificate and Security Policy of the exact cryptographic module, version, and operating configuration.

## 1. What is the FIPS 140 Boundary?

FIPS 140 is the set of security requirements for cryptographic modules used in systems protecting sensitive information. FIPS 140-3 is based on the requirements of ISO/IEC 19790 and associated test methods in ISO/IEC 24759, alongside CMVP program guidance documents.

A cryptographic module is the set of hardware, software, firmware, or combination thereof that implements cryptographic functions and protects related security parameters. The boundary is the defined perimeter precisely delimiting that set.

The boundary answers:

- Which components count as part of the cryptographic module?
- Where are key material and security parameters protected?
- Through which interfaces do data inputs and outputs pass?
- Who is permitted to invoke each cryptographic service?
- Which algorithms and services are permitted in approved mode?
- Which hardware, firmware, software configurations, and operating environments were evaluated?

The boundary is not merely a border on an architecture diagram. It defines the exact scope to which the certificate and Security Policy apply. When a component lies outside the boundary, module validation cannot be assumed to cover that external component.

## 2. Physical Boundary and Logical Boundary

Boundaries are represented differently depending on module type:

| Boundary Type | Description | Example |
|---|---|---|
| Physical boundary | Physical perimeter enclosing cryptographic hardware | Enclosure of an HSM appliance or dedicated cryptographic device |
| Logical boundary | Logical perimeter defining software/firmware components belonging to the module | Cryptographic library, executable, firmware image, or component set described in the Security Policy |
| Hybrid boundary | Combination of hardware and software/firmware components per module design | Device whose firmware executes algorithms while hardware protects key storage |

For a hardware module, the physical boundary may enclose circuit boards, processors, memory, and physical protection elements described in validation documentation. Network ports or host servers connecting to the HSM usually lie outside the boundary unless specified otherwise in the Security Policy.

For a software module, the logical boundary may encompass a specific library or binary set running on a defined operating environment. The operating system, JVM, calling application, and administrative software may reside outside the boundary. Never infer that an entire process or server belongs to the module merely because it loads a validated library.

## 3. Components Inside and Outside the Boundary

A module may include components such as:

- Cryptographic algorithms and implementations for signing, encryption, decryption, hashing, or derivation.
- Mechanisms for generating, storing, using, zeroizing, and managing key material.
- Interfaces receiving data, returning results, accepting control commands, and reporting status.
- User or operator authentication mechanisms and service authorization.
- Self-tests, error states, and secure error-handling mechanisms.
- Hardware, firmware, software, and configurations listed in the Security Policy.

Components typically outside the boundary, depending on the specific module, include:

- Business applications calling cryptographic APIs.
- API gateways, load balancers, service meshes, or network routing.
- IAM/control planes managing identities and service-level policies.
- Audit, SIEM, monitoring, and ticketing systems.
- Databases storing application-managed ciphertexts or metadata.
- Operating systems, JVMs, container runtimes, or hosts if excluded from module scope.

No universal list applies to every product. The specific certificate's Security Policy is the authoritative source defining internal and external components.

~~~mermaid
flowchart LR
    A[Business application] --> B[API / Provider adapter]
    B --> C
    subgraph C[Cryptographic module boundary]
        D[Crypto services]
        E[Key management]
        F[Self-tests and status]
        G[Protected key storage]
    end
    C --> H[Ciphertext / output]
    I[Audit and SIEM] -. receives events via integration .-> B
~~~

This diagram illustrates a common architecture. An adapter may sit outside or inside the boundary depending on how the module was validated. Always cross-reference diagrams against the exact module's Security Policy rather than substituting conceptual diagrams for certification documents.

## 4. The Security Policy Defines the Boundary

Every validated cryptographic module has a corresponding Security Policy. It is the primary document when evaluating a product or designing a system with FIPS 140 requirements.

A Security Policy typically describes:

- Module name, vendor, version, and module type.
- Certificate number, security level, and applicable caveats/conditions.
- Physical/logical boundary diagrams and included components.
- Validated operational environments, including relevant hardware/software configurations.
- Interfaces, roles, services, and access rights.
- Approved algorithms, key sizes, parameters, and services.
- How to enter, verify, and exit approved mode if the module supports multiple modes.
- How Critical Security Parameters (CSPs), zeroization, and self-tests are managed.
- How to install, configure, update, and operate the module.

When reviewing a product advertised as FIPS validated, locate the exact certificate and Security Policy for the deployed version. A matching commercial name is insufficient: different software, firmware, hardware versions, or operating environments may fall outside the validated configuration.

## 5. Boundary and the Scope of FIPS Validation

FIPS validation applies to the cryptographic module defined in the certificate under its described configuration and conditions. It does not automatically validate an entire product, application, or system using the module.

Examples:

- An HSM contains a CMVP-validated cryptographic module. Application servers connecting to the HSM generally sit outside the boundary.
- A validated cryptographic library may constitute a module, yet a Java application calling that library does not automatically become a validated module.
- A cloud service may use a validated module on the backend. API endpoints, IAM, logging, storage, and all service components do not automatically share the same boundary.
- An appliance may have multiple firmware releases; a certificate applies strictly to listed versions/configurations.

Consequently, claiming "this system is FIPS validated" is usually overly broad unless specifying which module, which certificate, which version, and which operations execute inside the boundary. Accurate wording separates module validation from system-wide design, configuration, and operation aligned with FIPS requirements.

## 6. Boundary in Java JCA/JCE

Java applications typically invoke cryptography via JCA/JCE. Providers supply implementations for `Cipher`, `Signature`, `MessageDigest`, `KeyStore`, and other services. In an architecture with a FIPS module, a provider may be part of the validated module or an adapter connecting to an external module.

Example PKCS#11 architecture:

~~~mermaid
flowchart LR
    A[Java application] --> B[JCA/JCE API]
    B --> C[Provider / PKCS#11 adapter]
    C --> D
    subgraph D[Validated cryptographic module boundary]
        E[HSM crypto services]
        F[Protected key objects]
    end
~~~

Seeing a provider name or succeeding on `Cipher.getInstance()` does not prove an operation stayed within a FIPS boundary. Check:

1. Do the provider and version match Security Policy requirements?
2. Is the adapter/provider inside the boundary or merely an external connection layer?
3. Where is the key object actually generated and retained?
4. Are cryptographic operations executed by the validated module or another software provider?
5. Are the JDK, OS, native libraries, HSM firmware, and configuration within the validated operational environment?
6. Can the application silently fall back to another provider if the module is unavailable?

If an application must use a specific module, specify the provider/routing per integration documentation and verify the selected runtime provider. Never fall back automatically to software implementations if doing so moves operations outside the required boundary.

## 7. Boundary and Cloud KMS/HSM

A KMS typically exposes APIs to create keys, encrypt, decrypt, sign, or generate data keys. However, the KMS API and the underlying cryptographic module can represent distinct scopes.

A KMS service may comprise:

- API endpoints and request authentication layers.
- IAM, key policy, and authorization engines.
- A control plane managing key metadata, versions, and lifecycle.
- Audit logging and monitoring.
- Cryptographic modules or HSMs executing cryptographic operations.
- Storage and replication for metadata or encrypted key material.

The validated cryptographic module may be just one component of the service. Vendor security documentation must clarify which module/certificate performs operations, how requests enter the module, and regional/endpoint/configuration limits.

An endpoint bearing a "FIPS" label or name does not prove all application cryptographic operations run inside a validated boundary. Also distinguish TLS protecting the endpoint connection from the module performing `Encrypt`/`Decrypt`/`Sign` on application data.

For on-premises HSMs, the boundary typically ties to the appliance or partition per Security Policy. Servers, PKCS#11 clients, networks, and applications are usually external components; the HSM executes operations on key objects inside the module via validated mechanisms.

## 8. Key Material and Critical Security Parameters (CSPs)

The boundary carries special significance for protecting CSPs. CSPs are critical security parameters requiring protection from unauthorized disclosure and modification. Typical examples:

- Symmetric secret keys.
- Asymmetric private keys.
- Key-encryption keys or key derivation secrets.
- Authentication data or secret parameters controlling module access.

FIPS 140-3 also uses Sensitive Security Parameters (SSPs), encompassing both CSPs and public security parameters as defined by the standard. Public keys, certificates, and public parameters may still require integrity/authenticity protection even though they do not require secrecy like private keys.

When inspecting a boundary, determine:

- Are CSPs generated inside the module or imported from outside?
- Are CSPs permitted to be exported, and if so, strictly in what form?
- How are key wrapping or transport protections applied?
- Which memory, storage, or backups hold CSPs?
- Upon end of use or error, how is zeroization performed?
- Can logs, crash dumps, telemetry, or debug interfaces expose CSPs?

Do not assume every key must be non-exportable. Some modules allow exporting CSPs in protected form; some key objects carry non-extractable attributes. Permitted behavior must align with the Security Policy and intended purpose.

## 9. Data Crossing the Boundary

The boundary demarcates where data and key material enter, undergo processing, and exit. Inspect every flow:

| Flow | Control Question |
|---|---|
| Plaintext input | Through which interface does sensitive data enter the module? |
| Ciphertext output | Are results returned strictly per defined services? |
| Key import | Who may import keys, using what format and protection mechanism? |
| Key export | Is export permitted, and is wrapping mandatory? |
| CSP internal storage | Are keys retained inside the module's protected area? |
| Authentication data | How are module authentication credentials protected and rotated? |
| Status/error output | Do errors leak CSPs or sensitive internal state? |

For instance, if a module receives plaintext and returns ciphertext, encryption may occur inside the boundary. If a module only unwraps a DEK and returns the plaintext DEK to the application so the application encrypts data itself, the final data encryption occurs outside the boundary.

Therefore, create data-flow diagrams marking the boundary across every flow. Merely writing "uses KMS/HSM" in an architecture diagram is insufficient to identify where algorithms execute.

## 10. Approved Mode and Permitted Services

A validated module may support operating in an approved mode described by its Security Policy. In this mode, the module provides or permits only approved algorithms, services, parameters, and configurations per applicable requirements.

When evaluating approved mode:

- Identify how to enable or configure the mode per Security Policy.
- Verify mode status using indicators/mechanisms provided by the module.
- Determine which services are allowed and which are disallowed.
- Verify algorithms, key sizes, and parameters appear on approved lists.
- Confirm the module does not switch to another mode or provider upon error.
- Record mode status and configuration in operational evidence.

Not every module uses the same command to enable approved mode or the same status indicator. Never infer mode from algorithm names or provider names. Follow guidance for the exact module and certificate.

An API may still exist in a provider yet be restricted or unapproved in approved mode. Thus, tests should check both algorithms and service indicators/operation status per documentation.

## 11. Self-Tests, Errors, and Zeroization at the Boundary

FIPS 140 specifies requirements for module self-tests and error-state handling. The purpose is detecting critical implementation or operational faults before continuing to supply cryptographic services.

Points to examine:

- Self-tests executed at startup and under operational conditions.
- Known-answer tests or equivalent tests applied to which algorithms.
- What happens when a self-test fails.
- Which error state the module enters and which services are blocked.
- When and by what mechanism CSPs are zeroized.
- What status/error indication operators receive.
- Whether resetting or recovering from errors requires authentication/approval.

Zeroization must be understood within module scope and its documented mechanism. It does not automatically wipe plaintext, key copies, or data exported across the boundary earlier. If an application receives a plaintext DEK, the module cannot guarantee the application erased all copies in heap, dumps, or logs.

## 12. Security Levels and Their Meaning for the Boundary

FIPS 140 defines distinct security levels. Levels establish differing assurance requirements across multiple areas, potentially covering physical security, authentication, CSP management, self-tests, operating environments, and other protections.

Do not interpret a higher level simply as stronger algorithms or lower risk across the board. Security level describes module requirements under the standard; it does not replace system threat models, operational controls, or architectural reviews.

When comparing two modules:

- Review each module's certificate and Security Policy.
- Identify applicable levels and caveats.
- Compare module types, physical/logical boundaries, and operational environments.
- Check permitted algorithms/services and key management capabilities.
- Evaluate whether the module fits the use case and system requirements.

Never select a module solely on a security level number while overlooking boundaries, configurations, services, and integration.

## 13. Distinguishing Module Validation from Algorithm Validation

Algorithm validation and cryptographic module validation are two distinct validations:

| Validation Type | What Does It Evaluate? | What Does It Not Prove Automatically? |
|---|---|---|
| Algorithm validation (e.g., applicable CAVP/ACVP program) | Cryptographic algorithm implementation against test vectors and respective rules | That the entire module, boundary, key management, interfaces, or operational environment are validated |
| Cryptographic module validation (CMVP) | Module against FIPS 140 requirements, including boundary and relevant security areas | That the entire application or integrating system is automatically compliant |

An independently validated algorithm does not mean any library implementing that algorithm is FIPS 140 validated. Likewise, a module holding a certificate does not mean every algorithm or service of the module is allowed in approved mode.

When reviewing documentation, identify the module certificate and associated algorithm certificates, then verify they match deployed versions, configurations, and services in use.

## 14. Example: Envelope Encryption and the Boundary

Suppose a Java application uses KMS/HSM to protect a KEK and generate a DEK:

1. The application sends a `GenerateDataKey` request to KMS.
2. The cryptographic module within validated scope generates a DEK and produces an encrypted DEK via service mechanisms.
3. KMS returns the plaintext DEK and encrypted DEK to the application.
4. The Java application uses the plaintext DEK with AES-GCM to encrypt data.
5. The application stores ciphertext and encrypted DEK.

In this design, DEK generation/wrapping may occur inside the module; however, AES-GCM encryption on business data occurs inside the application if the application invokes a software provider outside the boundary.

This may be a sound key-protection design, yet if requirements mandate that data encryption execute inside a validated cryptographic module, an execution path covered by the Security Policy must be used. Evaluate where DEKs are generated, where AES-GCM executes, how keys are passed, and where plaintext resides.

## 15. How to Evaluate a FIPS Boundary in Practice

When assessing a module or architecture, step through:

1. **Identify the module:** collect name, vendor, model/version, and certificate number.
2. **Read the Security Policy:** determine boundary, diagrams, internal components, and external components.
3. **Verify configuration:** reconcile hardware, firmware, software, JDK, OS, and operational environment against validated settings.
4. **Identify services:** list `Encrypt`, `Decrypt`, `Sign`, `Verify`, `GenerateKey`, `Derive`, `Import/Export`, and key storage in use.
5. **Trace key flows:** locate where CSPs are generated, imported, stored, wrapped, exported, and zeroized.
6. **Check approved mode:** verify mode and permitted algorithms/parameters.
7. **Check integration:** identify where providers, adapters, API gateways, applications, and KMS control planes sit relative to the boundary.
8. **Reconcile evidence:** certificate, Security Policy, deployment configurations, logs, and vendor docs.
9. **Document caveats:** list discrepancies or unproven conditions.

Output should include an annotated boundary diagram, data/key flow table, actual configurations, and a clear conclusion stating which operations run inside the validated module.

## 16. Boundary-Related Testing and Evidence

Implementation teams can test to verify the system uses the intended module and configuration. Useful checks include:

- Comparing module name/version and certificate against inventory.
- Confirming the provider and module actually selected for each service.
- Verifying key objects are generated/stored inside the module per policy.
- Checking export/non-extractability attributes and CSP paths.
- Verifying approved mode and permitted services.
- Simulating provider/HSM unavailability to confirm no unauthorized fallback occurs.
- Checking audit events contain principal, action, key reference, and outcome.
- Verifying self-test/error status per vendor guidance.
- Confirming firmware, provider, JDK, or configuration changes remain within validated scope.

These internal tests verify deployment configuration. They do not replace accredited laboratory testing or CMVP processes and do not grant FIPS validation to a new module.

## 17. Common Risks and Misconceptions

| Misconception/Error | Consequence | Mitigation |
|---|---|---|
| Treating an entire HSM-calling app as inside the boundary | Improperly expands validation scope | Draw boundaries per Security Policy and mark external components |
| Assuming an endpoint labeled FIPS suffices | Confuses endpoint/TLS with the crypto-executing module | Verify backend module, certificate, and service path |
| Assuming a provider-supported algorithm is FIPS approved | May use unapproved services or parameters | Check approved mode and Security Policy |
| Treating algorithm validation as module validation | Overlooks boundary, CSPs, interfaces, and self-tests | Verify the module's CMVP certificate |
| Applying one version's certificate to all versions | Risks deploying outside validated configurations | Match exact version, firmware, OS, and caveats |
| Treating a plaintext DEK returned to app as still in the HSM | Misses key/data exposure outside the boundary | Trace DEK flow and application encryption operations |
| Treating module level as the sole metric | Ignores threat model and integration | Evaluate level alongside boundary, use case, and operations |
| Changing providers or firmware without reassessment | May exit validated configuration | Check certificate, Security Policy, and change guidance |

## 18. FIPS 140 Boundary Assessment Checklist

- [ ] Identify the exact cryptographic module and CMVP certificate.
- [ ] Read the Security Policy and boundary diagram for the deployed version.
- [ ] Distinguish physical boundary, logical boundary, and external components.
- [ ] Reconcile module version, firmware, software, and operational environment.
- [ ] Determine whether JCA/JCE providers or PKCS#11 adapters sit inside or outside the boundary.
- [ ] List actual cryptographic services and operations performed.
- [ ] Trace CSPs/SSPs from generation/import through storage, usage, export, and zeroization.
- [ ] Verify approved mode and permitted algorithms/parameters.
- [ ] Evaluate plaintext, ciphertext, and DEK flows across the boundary.
- [ ] Test fallback behavior when the module is unavailable.
- [ ] Retain certificate, Security Policy, configurations, and audit evidence.
- [ ] Document caveats and system portions outside validation scope.

The FIPS 140 boundary defines the exact perimeter of a validated cryptographic module. Reaching accurate conclusions requires reconciling certificates and Security Policies against actual modules, versions, configurations, and key flows—while clearly separating internal module processing from external applications, services, and infrastructure.
