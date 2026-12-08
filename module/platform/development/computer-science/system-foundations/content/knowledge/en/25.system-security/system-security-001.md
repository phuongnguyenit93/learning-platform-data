# Threat Models, Assets to Protect, and Trust Boundaries

A computer system can hold critical data, run essential services, and connect to many different devices or networks. Every connection, account, process, software component, and storage area can become a point where risk arises. To protect a system effectively, three questions must first be answered: **what needs to be protected, who or what can cause harm, and at what points does the system cross from one domain of control to another?**

These three questions are the core of *threat modeling*. A threat model describes assets, actors, data flows, trust boundaries, potential attack scenarios, and corresponding mitigations. It helps development and operations teams consider security right from design, rather than only looking for bugs after the system has been deployed.

Within the scope of computer system foundations, threat modeling connects many topics: process and kernel privileges, address spaces and memory, network protocols, authentication, storage, virtualization, containers, and distributed systems. A protection boundary may lie between a user and a network service, between a user process and the kernel, between two virtual machines, or between two customers sharing a *multi-tenant* service.

## 1. What Is a Threat Model?

A **threat model** is a structured description of what can be attacked in a system, the conditions that enable an attack to occur, the consequences for assets, and how to mitigate the risk. This model is an analysis to inform engineering decisions; it is not a guarantee that every attack is known or that the system is definitely secure.

A useful threat model typically answers:

- Which systems and functions are within the scope of analysis?
- Which assets are valuable, who owns them, and who is permitted to use them?
- Which actors can interact with the system, and with what capabilities and privileges?
- Which components does data pass through, and where is it processed?
- Which trust boundaries are crossed?
- Which threats can affect confidentiality, integrity, availability, or other security properties?
- Which controls reduce the risk, and is the remaining risk accepted or in need of further treatment?

A threat model can be built at multiple levels. At the architectural level, the team examines services, networks, storage areas, and privilege boundaries. At the component level, the team analyzes a process, library, API, or device. At the operational level, the team examines administrative accounts, software updates, backups, monitoring, and incident response procedures.

The model should be proportionate to the scope and criticality of the system. A locally executed command-line program may only need a diagram of the process, file permissions, and input sources. A distributed platform holding sensitive data needs to also describe service identities, inter-network communication, per-customer access control, secret stores, deployment pipelines, and external dependencies.

### Distinguishing Assets, Threats, Vulnerabilities, and Risks

The following terms often appear together but describe different aspects:

| Concept | Meaning | Example |
|---|---|---|
| Asset | Data, capability, or component of value that needs protection. | Customer database, signing key, authentication service, server. |
| Threat actor | Individual or organization with the capability and goal to affect the system. | External attacker, insider abusing privileges, attacker using a compromised service account. |
| Threat | Situation or action that can adversely affect an asset. | Unauthorized data read, record modification, resource exhaustion. |
| Vulnerability | Flaw or omission that can be exploited. | Missing access control check, weak default configuration, outdated library. |
| Control | Mechanism to prevent, detect, or reduce the impact of a threat. | Access control, encryption, rate limiting, audit logging. |
| Risk | Likelihood and consequence of an adverse event in a specific context. | A compromised account could lead to exposure of multiple customers' data. |

A threat is not synonymous with a vulnerability. For example, unauthorized access to a database is a threat; a service failing to check record ownership is a vulnerability that can allow the threat to materialize. Risk depends on exploitability, exposure, asset value, existing controls, and consequences if an incident occurs.

Similarly, a threat actor does not necessarily have to be a malicious human. Malware, a hijacked device, a leaked account, or a compromised dependency can all produce threatening behavior. Operational errors and environmental incidents can also cause consequences similar to an attack, even without an intentional actor.

## 2. Identifying Assets to Protect

Reasonable protections cannot be designed without knowing what is valuable. Assets are not just data. They also include services, devices, identities, cryptographic keys, configurations, compute capacity, and system recovery capabilities.

### Asset Categories

| Category | Examples | Consequences if Compromised |
|---|---|---|
| Data | Personal records, credentials, source code, backups. | Information disclosure, unauthorized modification, loss of recoverability. |
| Identities and credentials | Passwords, tokens, certificates, private keys, service accounts. | Others impersonate users or system components. |
| Services and functions | Login, payment, DNS, storage, APIs. | Service outage or incorrect results returned. |
| Compute infrastructure | Servers, network devices, virtual machines, processors, endpoints. | Takeover of control, disruption, or unauthorized resource usage. |
| Software and configuration | Operating systems, libraries, container images, deployment pipelines. | Unintended code execution, persistence of insecure configurations. |
| Logs and evidence | Authentication logs, system events, transaction trails. | Inability to detect incidents or conduct reliable investigations. |
| Operational capability | Recovery procedures, administrative privileges, operational knowledge. | Prolonged downtime or damaging misoperations. |

### Assessing Value and Sensitivity

For each asset, it is necessary to determine:

- **Owner:** Who is responsible for the intended use and protection decisions of the asset?
- **Consumers:** Who or which component needs to access the asset to do its work?
- **Classification:** Is the data public, internal, confidential, or in a special protection category?
- **Location:** Does the asset reside in memory, on endpoints, on servers, in caches, in backups, or in external services?
- **Lifecycle:** How is the asset created, transmitted, used, stored, shared, backed up, and destroyed?
- **Consequences:** What happens if the asset is read, modified, deleted, forged, or becomes inaccessible?

Data classification should reflect actual impact. A public record may not need confidentiality, yet still needs integrity if it is used to control a device. A seemingly non-sensitive configuration file may contain internal addresses, service names, or information that helps an attacker understand the system structure. Backups are also critical assets because they often hold large volumes of data and may outlive active data.

### Security Properties

The **CIA** triad is the foundation for describing protection goals:

| Property | Question to Answer | Example Controls |
|---|---|---|
| Confidentiality | Who is allowed to view the data? | Access control, encryption, tenant isolation. |
| Integrity | Who is allowed to modify the data, and how are unauthorized changes detected? | Write permissions, validity checks, signatures or message authentication codes (MAC), logs. |
| Availability | Can legitimate users use the service when needed? | Redundancy, backups, resource limits, overload protection, recovery. |

These three properties do not cover every requirement. A system may also require:

- **Authentication:** verifying the identity of a user, device, or service.
- **Authorization:** deciding what an authenticated identity is allowed to do on which resource.
- **Accountability:** recording sufficient information to attribute an action to a responsible identity or component.
- **Authenticity:** verifying that data or a message comes from the expected source and has not been forged.
- **Privacy:** controlling the collection, use, sharing, and retention of data related to people.

Authentication should not be confused with authorization. A user may log in successfully and still lack permission to read another person's record. Similarly, encrypting data protects its contents when the appropriate key is absent, but does not by itself decide who is allowed to use the application to view the data after the application decrypts it.

## 3. Actors and Adversary Capabilities

A threat model needs to describe actors by their capabilities and access rights, rather than just using a generic label like "hacker." Practical questions include: where can the actor connect from, do they have a valid account, do they have physical access to the device, can they control a dependent component, and how long can they maintain access?

Common actor groups include:

- **External users:** can send requests over public interfaces, APIs, or network protocols.
- **Internal users:** hold valid accounts but may accidentally or intentionally access beyond their job scope.
- **Administrators or operators:** hold high privileges, so mistakes or compromised accounts can have broad impact.
- **Service accounts:** automated processes using credentials to call APIs, read data stores, or deploy software.
- **Compromised devices or hosts:** can send malicious requests from a position that the system inherently trusts.
- **Third-party vendors or dependencies:** their software, libraries, identity services, storage services, or pipelines can become indirect entry paths.

An actor's capabilities can change depending on the situation. Someone without an account may only reach the public interface. If they steal a token, they can act with that account's privileges. If they compromise a running process on a server, they can access the resources that the process is permitted to use. If they gain OS kernel privileges, they can bypass many process-level isolation mechanisms.

Therefore, the model should explicitly state **adversary assumptions**. For example: "The actor can send arbitrary Internet requests without credentials"; or "The actor has compromised a regular user account on a server without administrative privileges." These assumptions bound the analysis and indicate when the model needs to be updated.

## 4. Attack Surface and Data Flows

The **attack surface** is the set of points through which an actor can interact with or affect the system. This surface includes network interfaces, service ports, APIs, input files, peripheral devices, accounts, administrative interfaces, libraries, configurations, and deployment processes.

An entry point does not have to be a network port. Uploaded files, update packages, USB drives, system calls, queue messages, or a restored backup can all introduce untrusted data or state into the system.

### Tracing Data Through the System

When describing data flows, it is necessary to indicate:

1. Where the data or request originates.
2. Which component receives and validates it.
3. At which steps the data is transformed or checked.
4. Which components have permission to read, write, or forward the data.
5. Where the data is stored and how long it is retained.
6. Which components the response or resulting data passes through before reaching the recipient.

A *Data Flow Diagram (DFD)* helps the team see components, data stores, transmission flows, and trust boundaries. A diagram does not need to depict every implementation detail; it needs to be accurate enough to identify where data enters, where privileges change, and where risks can arise.

~~~mermaid
flowchart LR
    subgraph EXT["External domain"]
      U["User / device"]
      IDP["Identity provider"]
    end
    subgraph EDGE["Service edge zone"]
      G["API gateway / load balancer"]
    end
    subgraph APP["Application zone"]
      A["Application service"]
      Q["Job queue"]
      W["Background worker"]
      A --> Q
      Q --> W
    end
    subgraph DATA["Data zone"]
      DB[("Database")]
      OBJ[("Object store")]
      LOG[("Log store")]
    end
    U -->|Sign in| IDP
    IDP -->|Token| U
    U -->|HTTPS + token| G
    G -->|Routed request| A
    A -->|Authorized query| DB
    A -->|Read / write file| OBJ
    W -->|Read file to scan| OBJ
    W -->|Update status| DB
    A -->|Audit events| LOG
    W -->|Processing results| LOG
    style EXT stroke-dasharray: 5 5
    style EDGE stroke-dasharray: 5 5
    style APP stroke-dasharray: 5 5
    style DATA stroke-dasharray: 5 5
~~~

The diagram is only a high-level example. In an actual deployment, each zone may consist of multiple servers, subnets, processes, key management services, and monitoring systems. Connection lines also need to indicate protocol, data type, identity used to connect, and transmission direction if those factors affect security.

## 5. Trust Boundaries

A **trust boundary** is a point where data, requests, or control pass between two domains with different security assumptions. When crossing a boundary, the system needs to re-evaluate identity, privileges, data validity, and how much trust can be placed in the sending source.

A trust boundary is not just a firewall or a border between two networks. It can appear:

- Between a user and an application.
- Between the Internet and an internal network.
- Between a user process and the operating system kernel.
- Between two processes running with different identities or privileges.
- Between a virtual machine and the hypervisor.
- Between a container and the shared host kernel.
- Between two customers in a multi-tenant service.
- Between internal services and external providers.
- Between development, testing, and production environments.

### Privilege Boundaries in the Operating System

The CPU and operating system provide privilege separation mechanisms. In user mode, a process normally cannot directly perform privileged operations or arbitrarily access another process's memory. When system services are needed, the process invokes a system call to transfer control to the kernel through a defined interface.

The user mode/kernel mode boundary is a critical security boundary. The kernel must validate parameters, pointers, access rights, and request state before operating on privileged resources. If the kernel handles input data unsafely or has memory management bugs, an attacker can attempt to bypass process-to-kernel isolation.

Similarly, file access permissions are determined by identity, group, ownership, ACLs, or other OS control mechanisms. A service running with excessive privileges can turn a bug in the service into an incident affecting the entire machine. Running services under dedicated accounts with least privilege helps limit the blast radius.

### Network and Service Boundaries

A connection traversing an internal network is not automatically trustworthy. Internal devices can be compromised, accounts can be stolen, and network configurations can change. Therefore, each service needs to authenticate peer identities and check authorization on each critical operation.

TLS protects the communication channel against eavesdropping and modification in transit when properly configured and with proper certificate verification. However, TLS does not replace user authentication, API authorization, or input validation. An encrypted request can still come from an account that lacks permission to perform that action.

### Virtualization and Container Boundaries

A virtual machine usually has its own guest OS and has virtual hardware resources managed by a hypervisor. The boundary between a virtual machine and the hypervisor is an important isolation layer; bugs in the hypervisor or shared device configurations can weaken this isolation layer.

Containers normally share the host operating system kernel. Namespaces provide isolated views of resources; cgroups limit and manage resource usage. These mechanisms are useful, but are not equivalent to each container having an independent kernel. A kernel bug can affect multiple containers on the same host. Therefore, care is required with privileged containers, mounting sensitive directories, container runtime control sockets, and device access permissions.

### Boundaries Between Tenants

In a multi-tenant system, multiple customers share an application, database, or infrastructure. The trust boundary lies between each tenant's data and privileges. Every query, storage operation, cache, queue, and background job must preserve the proper tenant context.

Checking permissions only in the user interface is insufficient. The server must verify permissions where the operation executes. If an API accepts `tenant_id` from a request without binding it to the authenticated identity, a user can change the identifier to try accessing another tenant's data. Cache keys, storage object names, and queue messages must also avoid mixing data across tenants.

## 6. Common Threats: STRIDE

STRIDE is a threat classification framework commonly used in system modeling. The six categories help the analysis team systematically ask questions at each component and data flow.

| Category | Meaning | Analysis Question | Example |
|---|---|---|---|
| Spoofing | Impersonating another user, device, or service. | How are sender source and identity verified? | An attacker uses a stolen token to impersonate a legitimate account. |
| Tampering | Unauthorized modification of data or code. | Are data integrity and write permissions checked? | Modifying transaction parameters or replacing a deployment image. |
| Repudiation | An action occurs without sufficiently reliable evidence to identify the source. | Do logs record identity, timestamp, and outcome? | A user denies changing configuration, but the system keeps no audit log. |
| Information Disclosure | Data is exposed to an unauthorized party. | Can data be read through APIs, logs, caches, or backups? | An API returns another tenant's records. |
| Denial of Service | Degrading or eliminating service availability. | Can resources be consumed without limit? | Sending expensive requests to exhaust CPU, memory, or connections. |
| Elevation of Privilege | Obtaining higher privileges than granted. | Is there any path to bypass permission checks or isolation boundaries? | A user process exploits a bug to execute code with kernel privileges. |

STRIDE is a prompting framework, not an exhaustive list of every risk. A single threat can span multiple categories. For example, compromising an administrative account may start with spoofing, then lead to information disclosure, configuration tampering, and denial of service.

### Applying STRIDE by Component

For each component in the diagram, consider which STRIDE categories apply:

- **Authentication flow:** identity spoofing, session tampering, token disclosure, denial of service via excessive login requests.
- **API:** request spoofing, parameter tampering, unauthorized data access, resource abuse, privilege escalation via authorization bugs.
- **Database:** unauthorized access, data modification or deletion, backup exposure, missing logs for privileged queries.
- **Update system:** fake update packages, tampering with package contents, repudiation of publisher source, installing malware with high privileges.
- **Host and operating system:** exploiting service bugs, privilege escalation, resource hijacking, tampering with logs or configurations.

For each data flow, check whether the sender can be spoofed, whether the content can be altered, whether the receiver validates the data, and whether the channel is appropriately protected.

## 7. Risk Assessment and Prioritization

Not all threats have the same importance. The team needs to assess likelihood, consequences, and conditions that increase or decrease risk in order to prioritize remediation.

A simple qualitative assessment examines:

- **Likelihood:** can the actor reach the entry point, what capabilities are needed, is the weakness easy to exploit, and what existing controls are in place?
- **Impact severity:** what data is affected, how many users or services are affected, does it cause prolonged outage or legal consequences?
- **Blast radius:** is the incident contained to one process, one host, one tenant, or does it spread across the entire system?
- **Detectability and recoverability:** can the system detect promptly, isolate, and recover data or services?

A likelihood and impact matrix can be used to classify priority levels:

| Likelihood / Impact | Low | Medium | High |
|---|---:|---:|---:|
| Low | Low | Low | Medium |
| Medium | Low | Medium | High |
| High | Medium | High | Critical |

This matrix is a communication and prioritization tool, not a precise measurement. If numeric scores are used, clearly define the meaning of each level and avoid treating multiplication of ordinal scores as mathematical probability. For critical systems, an organization may use a more formal risk analysis method with clear criteria and explicit owners.

### Example of a Risk Entry

| Field | Illustrative Content |
|---|---|
| Asset | Customer records in the database. |
| Threat | A tenant A user reads tenant B's records. |
| Vulnerability | The API reads `tenant_id` from a request parameter without binding it to the authenticated identity. |
| Preconditions | The user has a valid account and can modify request parameters. |
| Impact | Cross-customer data exposure, affecting privacy and service reputation. |
| Controls | Derive tenant from authenticated identity context; enforce permissions at service and query layers; test cross-tenant access; audit sensitive access. |
| Residual risk | Further assessment needed for access paths via caches, background jobs, and admin tools. |

A good model records both planned controls and residual risk. Simply stating "encryption is enabled" or "a firewall is present" is not enough to conclude a risk is handled; it is necessary to specify which asset the control protects, against which threat, and whether it is properly implemented across all relevant access paths.

## 8. Selecting Controls by Boundary

Controls should be tied to specific assets, threats, and transition points. Common design principles include:

### Least Privilege

Every user, process, and service receives only the permissions needed to complete its task. A service account that reads reports should not have permission to change system configuration. A process handling uploaded files should not run with administrative privileges unless specifically required.

Least privilege reduces the blast radius when an account or component is compromised. Temporary privileges, group permissions, directory permissions, time-limited tokens, and permissions granted to processes by deployment tools should all be reviewed.

### Check Every Critical Access

Permissions must be checked at the point where the operation is performed, not only in the UI. Every read, write, delete, or configuration change request must be bound to an identity, a resource, and a permitted action. Checks should not be skipped simply because "the request came from the internal network" or "the user already logged in earlier."

### Default Deny

When no explicit allow rule exists, the system should deny the operation. New configurations should not open broad access by default; administrative endpoints should not be exposed publicly unless needed; authentication or authorization errors should not fail open into granting access.

### Defense in Depth

No single control protects an entire system. Access control, network segmentation, encryption, patching, monitoring, backups, and incident response must support one another. If one layer is bypassed, other layers can still limit impact or help detect the incident.

### Attack Surface Reduction

Disable unused services, remove test endpoints, eliminate default accounts, narrow open network ports, and reduce process privileges. Every added component brings more code, configuration, dependencies, and maintenance points.

### Separation of Duties and Blast Radius

Separate administrative accounts from daily-use accounts; separate development environments from production environments; isolate customer data; and restrict permissions between services. When one component fails or is compromised, separation prevents the incident from spreading.

### Design for Observability and Recovery

Record security events sufficiently for investigation, without putting passwords, tokens, or unnecessary sensitive data into logs. Apply rate limits, resource thresholds, backups, and recovery drills so the system can continue operating or recover after an incident.

## 9. Practical Example: File Upload Service

Suppose a service allows users to sign in, upload files, and share files with members in the same group. Files are stored in an object store; a background worker scans contents and generates previews.

### Step 1: Identify Assets and Goals

- User-uploaded files must remain confidential and intact according to sharing permissions.
- Credentials and tokens must be protected from theft.
- Membership data and sharing configurations must be protected from unauthorized modification.
- The upload service and scanning worker must remain available and not suffer resource exhaustion.
- Logs must be sufficient to determine who uploaded, shared, or deleted a file.

### Step 2: Identify Actors and Assumptions

- Legitimate users can submit files and sharing requests.
- Malicious users can submit invalid, oversized, or crafted files.
- Accounts may be stolen.
- A file parsing library may contain bugs.
- The scanning worker may be exploited if it handles formats unsafely.

Assumption in this example: the service authenticates users, but does not assume all uploaded files are safe. The scanning worker is treated as a component that could fail or be exploited and must have restricted privileges.

### Step 3: Identify Trust Boundaries

Key boundaries include:

1. User browser or device entering the service gateway.
2. Service gateway forwarding requests to the application after authentication and initial checks.
3. Application writing files to the object store and creating jobs in the queue.
4. Background worker reading untrusted files to scan and generate previews.
5. Scan results returned to the service to decide whether the file can be shared.

### Step 4: Enumerate Threats

| Scenario | STRIDE Category | Possible Impact |
|---|---|---|
| A user alters a file identifier to read someone else's file. | Information Disclosure, Elevation of Privilege | Exposure of files outside sharing permissions. |
| A file is crafted to trigger a bug in the scanning library. | Elevation of Privilege, Denial of Service | Scanning worker is compromised or crashes. |
| Repeatedly submitting very large files or expensive preview requests. | Denial of Service | Exhaustion of storage, CPU, memory, or queue capacity. |
| A sharing token is stolen. | Spoofing | Another party accesses with the token holder's privileges. |
| Logs fail to record who created a sharing link. | Repudiation | Difficult to investigate unauthorized sharing. |

### Step 5: Select Controls

- Check ownership and sharing permissions on the server for every read, download, rename, and delete operation.
- Use unpredictable file identifiers only as a supporting layer; do not treat unguessable identifiers as an authorization mechanism.
- Limit file size, file type, processing time, concurrent jobs, and per-user storage quota.
- Place untrusted files in an isolated quarantine storage area; publish only after inspection checks pass.
- Run the scanning worker under a dedicated account with least privilege, resource limits, and access restricted only to the required area.
- Keep file parsing libraries updated; monitor errors and isolate processes when processing fails.
- Protect sharing tokens with appropriate expiration, scoped permissions, and revocation capability.
- Log identity, action, target object, timestamp, and outcome; avoid writing file contents or authentication secrets into logs.
- Back up data and test recoverability.

### Step 6: Verification

The development team needs to test both valid cases and boundary-crossing cases:

- User A cannot read or delete user B's private files.
- Expired or revoked tokens no longer grant access.
- Files exceeding limits are rejected before consuming excessive resources.
- The scanning worker cannot read system directories or other services' data.
- When the scanning worker terminates abnormally, files remain quarantined and are not automatically published.
- Logs allow tracing who shared or revoked access.

This example shows that threat modeling does not stop at listing "what could be attacked." Each scenario should connect to assets, data paths, boundaries, controls, and verification methods.

## 10. Threat Modeling in the System Lifecycle

A threat model needs to be updated when the architecture or environment changes. A model created once and forgotten quickly loses value.

Times to review include:

- When adding new APIs, protocols, data types, or user groups.
- When migrating services to the cloud, changing providers, or connecting third-party systems.
- When introducing new containers, virtual machines, queues, or data stores into the architecture.
- When changing authentication, authorization, key management, or deployment mechanisms.
- When vulnerabilities are discovered, incidents occur, or threat actors change significantly.
- When test results show that initial assumptions no longer hold.

A threat model record should contain scope, architecture diagrams, asset inventory, actor assumptions, trust boundaries, threat list, priorities, controls, residual risks, and owners. Risk acceptance decisions should explicitly record who approved them and when they must be reviewed.

Threat modeling complements other security activities:

| Activity | Core Question | Relationship to Threat Modeling |
|---|---|---|
| Architecture design | How are components and data flows organized? | Provides diagrams and boundaries for analysis. |
| Code review | Are there specific implementation flaws? | Checks for weaknesses along identified paths. |
| Security testing | Do controls work properly? | Verifies threat scenarios and mitigations. |
| Vulnerability management | Which weaknesses should be fixed first? | Links vulnerabilities to assets and impact. |
| Monitoring and response | Are there signs of attack or incident? | Uses critical scenarios and assets to build alerts. |
| Post-incident recovery | How to restore services and data? | Prioritizes assets, dependencies, and blast radius. |

## 11. Common Mistakes in Threat Modeling

- **Only listing vulnerabilities:** Modeling must start from assets, data flows, actors, and protection goals. A disconnected list of flaws does not show which risks matter most.
- **Treating the internal network as absolutely trustworthy:** Internal devices and legitimate accounts can still be compromised. Identity and permissions must be verified at the point of resource use.
- **Confusing authentication with authorization:** Logging in successfully does not mean a user is allowed to access every resource.
- **Ignoring intermediate data states:** Caches, queues, logs, temporary files, and backups can also hold critical data.
- **Drawing only components without flows:** Without data flows, it is hard to see where untrusted data enters or where privileges change.
- **Treating a container as a completely independent virtual machine:** Containers usually share a kernel; privileged configurations and mount permissions can weaken the boundary.
- **Treating a single numeric score as absolute truth:** Risk rankings depend on assumptions and rating scales. The basis of the assessment must be documented.
- **Failing to verify controls:** A policy on paper does not prove that the running configuration enforces that policy.
- **Not updating the model:** Changes in architecture, dependencies, or access rights can create new boundaries and threats.

## 12. Self-Check of Understanding

Try analyzing a service with a public API, a private database, and a background worker:

1. Which assets need to be protected? Name at least one data asset, one identity asset, and one service asset.
2. Distinguish a threat actor, a threat, and a vulnerability in a scenario where a service account is leaked.
3. Why is the boundary between a user process and the OS kernel different from the boundary between two subnets?
4. In what ways can an already-encrypted HTTPS request still violate security?
5. Use STRIDE to state one spoofing scenario, one information disclosure scenario, and one denial-of-service scenario.
6. If two tenants share a cache, what must be checked to prevent one tenant's data from appearing in another tenant's response?
7. Why should a file-processing worker not have machine-wide administrative privileges?
8. How did a control reduce risk, and what needs to be tested to verify it?

If you can answer by clearly identifying assets, actors, data flows, trust boundaries, consequences, and controls, you have the foundation to read and build a basic threat model.

## Conclusion

Threat modeling turns broad security requirements into concrete questions about assets, actors, data flows, trust boundaries, and risks. Assets indicate what needs protection; actors and threats describe what can happen; vulnerabilities explain why incidents can occur; and trust boundaries pinpoint where the system must re-verify identity, privileges, and data.

By connecting these elements to mechanisms in the operating system, networking, memory, virtualization, containers, and distributed systems, designers can select controls suited to each layer. The model needs to be verified and updated throughout the system lifecycle to support safer design, implementation, and operations.
