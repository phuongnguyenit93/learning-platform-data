# Selecting Certificates in Browsers, OS Stores, and Command-Line Tools

A device can store multiple certificates for different users, services, and purposes. When connecting to a TLS service, an application must verify the server's certificate using appropriate trust anchors. In an mTLS connection, the application may also need to select a client certificate to prove its own identity. These two operations rely on different certificate stores and selection rules.

Browsers typically select certificates through user prompts or administrative policies. Operating systems provide certificate stores and private-key protection mechanisms shared across many applications. Command-line tools usually require explicitly specifying files, identifiers, or certificate stores. Understanding where certificates and keys live, how applications search for them, and the criteria for selecting a certificate prevents authentication failures and unintended identity exposure.

This lesson explains these mechanisms at a general system security level, independent of programming languages and deployment platforms.

## Objectives

After this lesson, learners can:

- Distinguish trusted CA stores from personal certificate or client identity stores.
- Explain how browsers receive client certificate requests and filter usable certificates.
- Describe the roles of OS certificate stores, application-specific stores, and key-protection hardware.
- Select appropriate certificates for mTLS in browsers and command-line tools.
- Distinguish certificates, intermediate chains, trust anchors, and private keys.
- Diagnose errors where certificates do not appear, are not selected, or are rejected.
- Protect private keys and manage certificate installation within appropriate user or machine scopes.

## 1. Two Distinct Tasks: Verifying the Server and Presenting a Client Certificate

When visiting an HTTPS website, the browser receives the server certificate and verifies that it represents the right website name, has a valid trust chain, is currently valid, and satisfies required checks. To do this, the browser needs a set of trust anchors, typically managed in a trusted CA store.

In mTLS, the server may request that the client present a certificate. The browser or tool must then locate a suitable client certificate, prove control over the corresponding private key, and send the certificate per protocol. Client certificates typically reside in personal identity stores or application stores and may link to private keys protected by the OS, smart cards, TPMs, or HSMs.

| Task | Data to Locate | Purpose |
|---|---|---|
| Verify server certificate | Trusted root CAs and needed intermediate certificates | Determine whether the server has an accepted trust chain |
| Present client certificate | Client certificate plus ability to use the matching private key | Prove client identity when requested by the server |
| Verify client certificate server-side | CAs authorized to issue client certs and verification policy | Decide whether the client is authenticated |

Installing a client certificate into a personal store does not automatically make its issuing CA a trusted CA for verifying servers. Conversely, adding a root CA to the trust store does not automatically create a client identity or private key to present during mTLS.

### Public Certificates and Private Keys

A certificate contains a public key and issuer-signed attributes. The corresponding private key must be protected and never sent to the server. During the handshake, the client uses the private key to generate cryptographic proof per protocol; the server verifies it using the public key in the certificate.

A certificate imported into a store without its matching private key typically cannot complete client authentication. Some UIs may still list that certificate, yet it is not a usable choice for mTLS.

## 2. How Do Browsers Select Client Certificates?

Browsers do not spontaneously send client certificates to every website. The server must request client authentication during the TLS handshake, typically via a certificate request message. Upon receiving the request, the browser determines which certificates qualify and, depending on configuration, may display a selection dialog to the user.

General flow:

~~~text
User opens HTTPS website
          |
          v
Browser and server begin TLS handshake
          |
          v
Does server request a client certificate?
       /             \
     No              Yes
      |                |
      v                v
Do not select     Browser searches for matching
client cert       client certs and private keys
                       |
                       v
              One or more candidates found?
                  /           \
                Yes            No
                |               |
                v               v
        Auto-select per    Report no matching cert /
        policy or prompt   send empty response
        the user           per protocol
                |
                v
        Use private key to create
        proof in handshake
                |
                v
        Server verifies certificate
        and decides authentication
~~~

Dialog names, how browsers filter certificates, and whether a dialog appears depend on the browser, OS, version, configuration, and administrative policies.

### Common Certificate Filtering Criteria

Browsers or TLS components may check several conditions before listing a certificate as a candidate:

- **Private key available:** the application must have permission to use the matching private key, even if the key cannot be exported from a device.
- **Validity period:** the certificate must be valid at the time of use.
- **Extended Key Usage:** if present, client authentication purpose must match the request.
- **Key Usage:** the key must be permitted to perform signature operations required for authentication.
- **Algorithm and key type:** keys and signature algorithms must be compatible with server requirements and TLS version.
- **Acceptable CAs:** if the server sends a list of acceptable CA issuers, the browser may use that list to narrow choices.
- **Application policy:** certificates may be restricted by website, zone, user, or organizational policy.

These are common criteria; not every browser applies the exact same filtering algorithm. A certificate failing to appear in a prompt may result from one of the conditions above or from a store the browser does not read.

### Server-Supplied List of Acceptable CAs

A client certificate request may list CAs the server accepts. This list helps the client choose a certificate with an appropriate chain. It is not a list of CAs the client trusts to verify servers.

When a CA list is sent, the browser may hide certificates whose issuers do not match the request. When the list is empty or omitted, choices may be broader and handling varies by implementation. Therefore, do not immediately assume a missing certificate is an invalid certificate; check both the server's request and client-side stores.

### Choosing the Right Certificate as a User

When a dialog displays multiple certificates, users must pick the certificate matching the right identity and service purpose. Display names may not suffice to distinguish two similar certificates. Inspect subject, issuer, validity period, purpose, managing organization, and provisioned identifying labels.

Picking the wrong certificate can lead to:

- Server rejection because the CA or profile is unacceptable.
- Server authenticating a different identity than the user intended.
- Application mapping the certificate to another principal and applying unintended permissions.

Do not choose a certificate merely because it has the farthest expiration date or a familiar-looking display name.

## 3. Automatic Certificate Selection in Browsers

Some browsers support policies for automatically selecting certificates by website, issuer, certificate type, or administrative criteria. This is helpful in enterprise environments with managed clients and devices, yet must be tightly constrained.

### When Should Auto-Selection Be Used?

- Dedicated devices holding only one client certificate for a defined service.
- Employees using a centrally issued and managed organizational certificate.
- Kiosks or operational devices without regular user interaction.
- Organizations wanting to prevent users from selecting the wrong certificate in standardized environments.

### Constraints on Auto-Selection Policies

Policies should be scoped by website name or service domain, permitted CAs, certificate profiles, and subject types. Auto-selecting solely by a broad issuer name can leak another certificate from the same CA to an unintended website.

Never automatically send the same client certificate to every website. Presenting a certificate can expose user or device identifiers and enable cross-service tracking. Even though certificates lack private keys, presenting them still leaks identifying metadata.

### Change Control

Auto-selection policies require owners, approval processes, and testing. Whenever CAs, certificates, websites, or user groups change, review rules. Stale policies can send wrong certificates after device handovers or user role changes.

## 4. Operating System Certificate Stores

Operating systems typically provide stores or services to hold certificates, trust anchors, and private-key references. Store names and management UIs vary across platforms, yet at least two groups must be distinguished:

- **Trust store:** holds root CAs or certificates configured to verify peers.
- **Personal or machine identity store:** holds certificates representing users, devices, or services, typically linked to private keys.

A store may have multiple storage areas, access rights, and scopes. Certificates installed for the current user are not necessarily accessible to services running under system accounts or other users.

### User Scope vs. Machine Scope

User-scoped stores generally suit personal certificates, as only that account is authorized to use the private key. Machine-scoped stores suit device identities or services that must operate before a user logs in.

Placing a certificate in a machine store can widen the set of processes able to see or use the certificate if private-key permissions are granted broadly. Enforce ACLs or equivalent access controls so only necessary principals can use the key.

### Common Store Areas

| Store Group | Role |
|---|---|
| Personal / My | Personal or identity certificates linkable to private keys |
| Trusted Root Certification Authorities | Trusted root CAs |
| Intermediate Certification Authorities | Intermediate CA certificates supporting path building |
| Trusted People or equivalent | Certain personal certificates directly trusted per policy |
| Other People or equivalent | Public certificates of other subjects used for lookup or exchange |

Exact names and usage vary by OS. Never install a client certificate into the root CA store just to make it appear in a client selection dialog; the two store groups serve distinct purposes.

## 5. Examples of Certificate Stores Across Operating Systems

### Windows

Windows provides certificate stores with scopes such as Current User and Local Machine. Personal certificates typically live in the Personal store (often shown as My), while root and intermediate CAs reside in their respective trust areas.

A client certificate in Personal is usable only if its linked private key is available and the account or process holds permission to use it. Keys may be managed by software cryptographic providers, TPMs, smart cards, or other devices. Seeing a certificate in the management UI does not guarantee the current process has permission to unlock the key.

Administrators can deploy trusted CAs and client certificates via organizational policies. Verify whether certificates are installed for users or machines, which account runs the browser or service, and private-key access permissions.

### macOS

macOS uses Keychain to manage certificates, keys, and trust settings. Keychains such as login and System have distinct scopes. Certificates can be paired with private keys in Keychain or hardware-backed keys.

Key access may prompt the user for confirmation or be controlled per application. A certificate appearing in Keychain does not mean every application can use the private key without authorization.

### Linux and Unix-Like Environments

Linux distributions typically provide system CA stores and trusted certificate update mechanisms. However, there is no single client identity store shared by all applications. An application may read PEM files, NSS databases, PKCS#11 modules, or a dedicated configured store.

Thus, installing a CA into the system store may help certain tools verify servers, yet does not automatically make client certificates with private keys appear in every browser or CLI tool.

### Consistency Considerations

Do not assume every browser on the same OS uses the same certificate store. Some browsers bundle dedicated stores, some use OS CAs or support them via configuration. Accessing client identity stores can also differ from accessing trusted CA stores. Verify against the exact version, configuration, and administrative policies in use.

## 6. Application- and Browser-Specific Certificate Stores

An application may maintain its own certificate store to govern trust anchors, client certificates, or both. For instance, a browser may use its own certificate database, defer to the OS store, or combine sources per configuration.

Consequences:

- Installing a CA in the OS store does not guarantee an application uses it.
- Installing a certificate in an application store does not guarantee other tools see it.
- Updating a dedicated store may require different commands than updating the OS store.
- Enterprise policies may synchronize or restrict specific certificate sources.
- An application may use its own trust store for servers while pulling client identities from the OS store or cryptographic hardware.

When troubleshooting, identify which store the application actually reads for each task. Asking "is the certificate installed on the machine?" is insufficient; ask "where does this application look for client certificates and which private keys can it access?".

## 7. Certificates and Keys in File Formats

Command-line tools often interact with certificates and keys via files or cryptographic stores.

### PEM

PEM is Base64-encoded text framed by start and end headers. A PEM file may contain a certificate, a private key, or a certificate chain. Verify the exact contents rather than relying on file extensions.

### DER

DER is the binary encoding of ASN.1 structures. A DER certificate typically holds a public certificate without a private key unless the file actually encapsulates a separate structure.

### PKCS#12 / PFX

PKCS#12 (commonly `.p12` or `.pfx` extensions) bundles a certificate, private key, and intermediate certificates into a password-protected container. It is commonly used to transfer client identities between stores or devices.

The container password does not replace key protection after import. When importing into an OS or application store, control who may use the key and whether re-export is permitted. Never send a PKCS#12 file and its password over the same unprotected channel.

### Separating Certificates and Private Keys

Some tools accept a certificate and private key via two separate files. Confirm both files belong to the exact same key pair. If the key does not match the certificate, the tool cannot generate valid signature proof for that certificate.

Never copy private keys into shared directories or source repositories. If keys reside in a TPM, HSM, or smart card, applications can reference the key rather than exporting the private key to a file.

## 8. Selecting Certificates in Command-Line Tools

Unlike browsers, command-line tools generally do not display a certificate picker dialog. Operators or automated configs must explicitly specify the certificate, private key, store identifier, or hardware device.

Distinguish three inputs:

1. Trusted CA or bundle used to verify server certificates.
2. Client certificate presented when the server requests mTLS.
3. Private key or reference to the private key used to prove key possession.

### Example with curl

With a curl build supporting TLS via an appropriate backend, trusted CAs and client certificates can be specified separately:

~~~bash
# Verify server certificate using a specified CA bundle
curl --cacert ca-bundle.pem https://api.example.test/

# Present client certificate and matching private key when requested by server
curl --cert client-cert.pem --key client-key.pem https://api.example.test/
~~~

Depending on the TLS backend and curl version, specifying PKCS#12 containers, OS stores, or hardware tokens varies. Consult documentation for the exact curl build in use. Never pass key or container passwords on the command line if they risk exposure in shell history, process lists, or logs.

### Example with OpenSSL s_client

OpenSSL `s_client` can test TLS connections and client certificate presentation:

~~~bash
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -CAfile ca-bundle.pem \
  -cert client-cert.pem \
  -key client-key.pem \
  -verify_return_error
~~~

In this example:

- `-connect` specifies the TCP endpoint.
- `-servername` sends SNI so the server chooses the matching config or certificate.
- `-CAfile` specifies CAs used to verify the server certificate.
- `-cert` and `-key` specify the client identity and private key.
- `-verify_return_error` enforces stricter verification failure handling instead of merely printing warnings and continuing.

Depending on version and setup, additional intermediate certificates, key formats, providers, or cryptographic engines may be needed. Even a successful test command does not replace checking identity mapping, authorization, and application policies at the service.

### Do Not Confuse CA Parameters with Client Parameters

A common mistake is passing a client certificate file as `--cacert`/`-CAfile`, or passing a CA bundle as a client certificate. The two inputs serve distinct roles:

| Parameter or Data | Role |
|---|---|
| CA bundle / trust store | Verify server certificate chain |
| Client certificate | Public identity presented to server |
| Client private key | Generate key-possession proof during handshake |
| Intermediate certificate | Help the receiver build the certification path |

Never place a root CA into client certificate lists trying to force mTLS to work. The server must trust the appropriate CA for client verification, while the client must hold its own personal certificate and private key.

## 9. Selecting Keys from Smart Cards, TPMs, or HSMs

Not all private keys live in readable files. Organizations may retain keys inside hardware protection devices:

- **Smart cards or cryptographic tokens:** users may need to insert the device and enter a PIN to unlock key usage.
- **TPM:** keys can be generated and bound inside device hardware with protection policies.
- **HSM:** keys are managed within hardware security modules, commonly used for services or high-assurance environments.
- **PKCS#11 devices or equivalent providers:** applications access keys through standardized interfaces or cryptographic providers.

In these cases, the certificate may live in an OS or application store while the private key stays inside the device. The browser or CLI tool must support the device interface and hold permission to invoke signing operations.

If the device is disconnected, the PIN is wrong, the provider is unloaded, or the account lacks permission, the certificate may be unusable even though it appears in the store. Do not resolve this by exporting the private key to a file when policy requires non-exportable keys.

## 10. Certificate Chains and Trust Anchors in Application Usage

Client certificates are commonly issued by intermediate CAs. When presenting a certificate, clients may need to send the leaf certificate plus required intermediates so the server can build the path. Root trust anchors are typically configured on the server verifying clients; sending the root CA in every handshake is generally unnecessary.

In the reverse direction, clients need a CA bundle or trust store to verify the server certificate. Sending the client's own certificate does not help the client verify the server. Both verification directions must be configured independently.

### Missing Intermediate Certificates

If a client sends only its leaf certificate and the server lacks the needed intermediate certificate, the server may fail to build a path to a trusted CA. Some servers that already cached the intermediate might succeed, causing failures to appear only in certain environments.

During deployment, inspect the chain presented by clients and how servers perform path building. Never add an arbitrary root CA to trust stores merely to bypass missing-intermediate errors.

### Application Trust Stores

Applications may use bundled CA files, OS CA stores, or dedicated stores. Thus, a browser validating a website successfully does not prove a CLI tool trusts the same CA. Each application may have distinct trust sources and policies.

## 11. Safe Certificate Selection Workflow

Before configuring a browser or tool to use a client certificate, proceed in order:

1. **Identify service and purpose:** confirm the endpoint requires mTLS and which client identity type must be presented.
2. **Identify trust domain:** know which CAs the server accepts and which profiles are allowed.
3. **Select client certificate:** check Subject/SAN, issuer, serial, validity, KU, EKU, and purpose.
4. **Confirm private key:** verify the certificate has an associated private key or hardware device reference capable of signing.
5. **Determine application store:** browsers, OSes, and CLI tools may read different stores.
6. **Install with least scope:** place the certificate into the appropriate user or machine store; restrict key-usage permissions.
7. **Configure selection:** use dialogs, auto-selection policies, aliases, or file paths per tool capabilities.
8. **Verify chains and CAs:** ensure clients send required intermediates and servers hold the right trust anchors.
9. **Test:** confirm the right certificate is presented and the server maps the intended principal.
10. **Record and manage lifecycle:** track expiration, renewal, rekeying, revocation, and device handover.

Do not select certificates solely by display name when multiple similar certificates exist. Use managed subject IDs or labels alongside issuer and purpose to distinguish them.

## 12. Diagnosing Missing or Unusable Certificates

### Browser Does Not Display a Selection Dialog

Check:

- Is the server actually requesting a client certificate?
- Does the connection traverse another proxy or gateway terminating TLS?
- Does the browser have an auto-selection or prompt-suppression policy?
- Is the website configured to request certificates at the actual TLS termination point?
- Does the browser support the mechanism requested by the server under the active TLS version?

An absent dialog is not necessarily a store error; the server may not be requesting client certificates, or a browser policy may have decided automatically.

### Certificate Does Not Appear in the List

Check:

- Is the certificate located in the store the browser actually reads?
- Does the certificate have a linked private key and does the current account have permission to use it?
- Is the certificate unexpired with matching `clientAuth` purpose?
- Does Key Usage allow signing?
- Are key type and algorithm compatible with server requirements?
- Does the server's acceptable CA list exclude the certificate's issuer or path?
- Is the certificate restricted by enterprise policy?

### Certificate Appears Yet Server Rejects It

Check:

- Did the user select the right certificate?
- Did the client prove control of the private key?
- Is the intermediate chain complete and leading to a server-trusted CA?
- Do EKU, KU, validity, revocation status, and constraints pass?
- Did the server map the identifier to the right principal?
- Is the principal active and authorized to access the service?

### Command-Line Tool Fails to Send Certificate

Check certificate and key flags, file formats, key read permissions, the tool's TLS backend, and which endpoint actually terminates TLS. Some tools send certificates only when requested by the server; some configs select certificates by alias or dedicated stores.

### CLI Tool Trusts CA While Browser Does Not, or Vice Versa

Identify the exact trust store each application reads. Check root CAs, intermediates, trust policies, validity, and store updates. Never install a new root CA machine-wide just to fix one application without verifying provenance and trust scope.

## 13. Protecting and Managing Certificates in Shared Environments

Client certificates typically represent a user, device, or service. Installation and distribution must preserve the right subject and scope.

### Do Not Share Private Keys

Never send private keys via email, chat, or shared folders. Never copy one personal key to multiple employees for convenience. When multiple devices require separate identities, issue distinct keys and certificates per device or subject.

### Restrict Key Access Permissions

Only authorized users or processes may use a key. For machine stores, restrict service accounts and ACLs. For hardware keys, manage PINs, device admin rights, and recovery procedures.

### Remove Certificates Upon Subject Changes

When employees leave the organization, devices change owners, or services are decommissioned, revoke certificates when appropriate, disable keys or usage permissions, remove certificates from stores, and handle associated sessions/tokens. Deleting a certificate from the UI alone does not guarantee private keys or backups have been cleared.

### Never Install Arbitrary CAs

Adding a root CA to a trust store causes applications to accept certificates issued by that CA. If the CA is untrustworthy or overly broad, attackers can exploit it to spoof servers. Install CAs only from verified sources, under approval, and within the right user/machine scope.

### Control Automatic Certificate Submission

Scope auto-selection policies to specific websites and trust domains. Avoid sending personally identifying client certificates to unrelated websites, as doing so exposes identity and enables user tracking.

## 14. Summary Table of Storage Locations and Roles

| Location or Mechanism | Typical Contents | Who Can Use It? | Key Considerations |
|---|---|---|---|
| OS trusted CA store | Root CAs and trusted certs | Applications configured to read that store | Adding CAs widens trust scope |
| User Personal/My store | Personal certs and private-key links | User or authorized apps | Check key permissions and purpose |
| Machine certificate store | Device/service identities and linked keys | Machine accounts or authorized processes | Restrict ACLs, avoid broad sharing |
| Browser-specific store | CAs or client identities depending on implementation | That browser and profile | May differ from OS stores |
| PEM/DER files | Certs or chains; PEM may also contain private keys | Tools with file read permission | Protect keys, check format |
| PKCS#12/PFX container | Cert, private key, and optional intermediates | Holders of container and unlock secret | Protect file, password, and exportability |
| Smart card / TPM / HSM | Private key retained inside device; cert or reference | Apps with provider and permission | PIN, provider, signing rights, and compatibility |

## 15. Common Mistakes

- **Confusing CA stores with client certificate stores:** adding a root CA does not create a client identity, and installing a client cert does not make its CA a trust anchor.
- **Assuming all applications share the OS store:** browsers and CLI tools may use dedicated stores or custom configurations.
- **Certificate present without private key:** client cannot prove key control.
- **Choosing certificates by CN or display name:** multiple certificates can share names; check issuer, purpose, and identifier.
- **Using certificates with wrong EKU or Key Usage:** certificates may be filtered out or rejected by servers.
- **Missing intermediates:** servers fail to build paths even when clients hold valid leaf certificates.
- **Installing certificates in the wrong scope:** user-scoped certificates are unavailable to services running under machine accounts.
- **Auto-sending certificates to all websites:** leaks identity and enables tracking.
- **Putting key passwords in shell history:** secrets risk exposure in shell histories or process logs.
- **Installing unverified root CAs:** extends trust to certificates from unapproved CAs.
- **Deleting certificates while leaving keys and permissions active:** old identities may remain usable from copies or existing sessions.

## 16. Self-Check Exercises

1. Distinguish trusted CA stores from Personal/My stores. Why is installing a client certificate into the root CA store incorrect?
2. A browser fails to display a client certificate even though it was imported. List potential causes involving stores, private keys, EKU, Key Usage, and the server's CA list.
3. A server requires mTLS and sends a list of acceptable CAs. Explain how this list affects browser certificate filtering.
4. A command-line tool validates the server certificate yet the server reports no client certificate received. Distinguish which CA bundle, client certificate, and private key settings to inspect.
5. A certificate is stored in the user store while a service runs under a machine account. Why might the service fail to use the key?
6. An organization wants to auto-select client certificates for a group of websites. Define policy constraints to prevent sending certificates to unrelated websites.
7. A private key is held inside a smart card. List the components and permissions needed for a browser or CLI tool to use the key without exporting it to a file.
8. An employee leaves the organization while their certificate remains in stores and an active session ticket exists. Outline the steps to revoke, disable keys, remove certificates, and handle related sessions.

## Conclusion

Certificate selection depends on task, store location, and private-key usage rights. Trusted CA stores support peer verification; personal or machine identity stores supply client certificates and keys for authentication. Browsers typically filter certificates by TLS requirements, issuer, purpose, validity, and key availability; command-line tools typically require explicitly specifying certificate, key, and CA bundle. Application stores may differ from OS stores, while hardware keys may be usable only via authorized providers or interfaces. Identifying the right certificate source, right identity, and right trust scope prevents mis-selection, identity leaks, and faulty mTLS configurations.
