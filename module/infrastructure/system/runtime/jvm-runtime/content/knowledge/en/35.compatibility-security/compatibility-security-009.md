# Protecting JMX, Dump Files, Recordings, and Secret-Bearing Configurations

## 1. Why Must JVM Diagnostic Data Be Protected?

The JVM exposes numerous interfaces and artifacts for operations, monitoring, and incident investigation: JMX, thread dumps, heap dumps, core dumps, Java Flight Recorder (JFR), GC logs, application logs, and configuration files. This data can reveal internal application state and occasionally contain authentication credentials or user data.

Common risks:
- Remote JMX exposed to broad networks, letting unauthorized parties read state or invoke administrative operations.
- Heap/core dumps containing tokens, sessions, passwords, private keys, or in-memory payloads.
- JFR, thread dumps, and logs exposing hostnames, endpoints, SQL, file paths, stacks, and business information.
- JVM command lines, system properties, and environment variables leaking secrets via process listings or diagnostic commands.
- Password files, truststores, keystores, or config files having overly broad read permissions.
- Artifacts copied to personal laptops, tickets, or object storage without retention or auditing.

Protecting diagnostic data is part of JVM operations. Define who may access it, which purposes are allowed, where artifacts are stored, how they are encrypted, how long they are kept, and how access is revoked once an investigation concludes.

## 2. Data Classification and Sensitivity Levels

| Data | Potentially Exposed Contents | Primary Risk |
|---|---|---|
| JMX | Metrics, system properties, MBean operations, runtime configuration | Unauthorized state disclosure or administrative actions |
| Thread dump | Thread names, stacks, locks, classes/methods, occasionally message context | Disclosure of architecture, endpoints, business details |
| Heap dump | Object graphs, Strings, tokens, sessions, payloads, credentials | Bulk exposure of data and secrets resident in the heap |
| Core dump | Nearly all process memory, registers, native buffers | Exposure of secrets, private keys, and in-flight data |
| JFR | Stacks, events, allocation samples, exceptions, I/O metadata, custom events | Disclosure of paths, endpoints, exception text, or payloads depending on events |
| GC log | Heap/GC state, process metadata, file paths, timing, workload patterns | Disclosure of topology/operations and config info |
| Application log | Request metadata, SQL, errors, identifiers | Exposure of PII, tokens, or payloads if logged improperly |
| JVM config | Flags, properties, paths, endpoints, and occasionally credentials | Credential exposure and unauthorized config modification |
| Keystore/truststore | Private keys, certificates, and trust anchors | Service impersonation or broken authentication |

Not all artifacts carry equal sensitivity. Heap and core dumps typically warrant the highest protection. However, never assume thread dumps, JFR, or GC logs are public data: sensitivity depends on enabled events, application logging, and runtime configuration.

## 3. Access Control Model: Who Needs Which Permissions?

### 3.1. Separation of Roles

A baseline model can include:
- Application runtime: read access only to required secrets, write access only to designated log/artifact directories.
- Monitoring agent: read access only to MBeans required for metrics.
- Operator: access to dashboards and operational status; not granted automatic downloads of heap/core dumps.
- Incident responder: time-bound elevated access to capture and analyze relevant artifacts.
- Security/platform administrator: manages certificates, secret stores, network policies, auditing, and retention.
- Artifact custodian: manages dump storage locations and incident-scoped sharing permissions.

Do not share a single read-write JMX account across applications, dashboards, operators, and investigators.

### 3.2. Least Privilege

Grant only necessary access:
- Monitoring reads only required MBeans.
- Operators view dashboards/metrics unless MBean operations are necessary.
- JMX write access is restricted to approved administrative groups.
- Heap/core dumps are restricted to investigators assigned to the incident.
- Keystores/private keys are readable only by the process or secret agent using them.
- Artifact download permissions are time-bounded and audited.

If a tool supports only a single shared credential, constrain network paths, protect the secret, audit access, and consider a proxy/gateway to split permissions.

### 3.3. Individual Identities vs. Service Identities

Prefer dedicated service identities per monitoring system or automation workflow. Never embed shared credentials into shell scripts, images, or repositories.

When personnel or agents depart, revoke corresponding accounts, certificates, and secrets. Dump access permissions should be tied to an incident and expire automatically upon completion.

## 4. How JMX Works and Its Attack Surface

### 4.1. What Is JMX?

Java Management Extensions (JMX) exposes MBeans to monitor and manage the JVM and application. MBeans can expose:
- Heap and non-heap memory usage.
- Garbage collector counts and durations.
- Thread counts and deadlock detection.
- Class loading and compilation metrics.
- Runtime and system properties.
- Application- or framework-registered MBeans.
- Operations capable of mutating state or triggering administrative actions.

JMX is not merely a metrics endpoint. Some MBeans allow changing configurations or invoking operations; therefore, remote JMX must be treated as a high-privilege management interface.

### 4.2. Local Attach vs. Remote JMX

Local monitoring can use an in-process JMX connector or the JDK attach mechanism. Remote JMX opens a network connector, typically over RMI. Remote configurations usually require pinning both the registry port and the RMI server port so firewalls and network policies can govern traffic.

Do not confuse remote JMX with HTTP metrics endpoints. JMX/RMI ports can grant deep runtime access and must be secured like a management plane.

### 4.3. Risks of Unprotected JMX

If remote JMX lacks authentication or proper TLS, an attacker can:
- Read system properties and runtime details.
- Inspect topology, classes, threads, and memory state.
- Invoke MBean operations if write access is available.
- Alter behavior or disrupt the JVM.
- Gather reconnaissance to target other dependencies.

Do not bind JMX connectors to all interfaces merely to simplify dashboard connectivity. Explicitly define allowed source networks and clients.

## 5. Configuring Remote JMX Securely

### 5.1. Explicitly Pin Ports and Interfaces

Example HotSpot remote JMX configuration with explicit ports:

~~~bash
-Dcom.sun.management.jmxremote
-Dcom.sun.management.jmxremote.port=9010
-Dcom.sun.management.jmxremote.rmi.port=9011
-Djava.rmi.server.hostname=jvm-monitor.internal.example
~~~

This only identifies the connector and advertised address. It is insufficient for security without authentication, TLS, and network restrictions.

`java.rmi.server.hostname` must resolve to the hostname/IP that authorized clients connect to. Avoid advertising public addresses or addresses outside the management network.

### 5.2. Enable Authentication and TLS

Commonly used HotSpot properties:

~~~bash
-Dcom.sun.management.jmxremote.authenticate=true
-Dcom.sun.management.jmxremote.ssl=true
-Dcom.sun.management.jmxremote.password.file=/run/secrets/jmxremote.password
-Dcom.sun.management.jmxremote.access.file=/etc/java/jmxremote.access
-Djavax.net.ssl.keyStore=/run/secrets/jmx-keystore.p12
-Djavax.net.ssl.trustStore=/run/secrets/jmx-truststore.p12
~~~

Exact option names, defaults, and setup depend on the JDK/vendor. Consult documentation for your exact runtime. Never place real passwords in command lines or source control; replace placeholders using your platform's secure secret injection. When keystore/truststore passwords are required, supply them via runtime-appropriate secret mechanisms without logging them.

TLS protects confidentiality and integrity in transit; authentication verifies the client. Validate certificate chains, hostnames, and truststores. When using mutual TLS, configure client certificates and matching validation policies.

### 5.3. Password Files and Access Files

JMX password files can store plaintext credentials under HotSpot's configuration mechanism. Therefore:
- Place the file in a secret volume or directory readable only by the service account.
- On Linux, set ownership to the proper user and minimal read permissions, such as mode `600`.
- Never commit the file to Git or bake it into container images.
- Never copy password files into logs, tickets, or artifacts.
- Rotate credentials and revoke immediately if exposure is suspected.

Example Linux permissions:

~~~bash
chown jvm:jvm /run/secrets/jmxremote.password
chmod 600 /run/secrets/jmxremote.password
stat -c '%U %G %a %n' /run/secrets/jmxremote.password
~~~

Access files distinguish `readonly` and `readwrite` roles. Example structure:

~~~text
monitorRole readonly
operatorRole readwrite
~~~

This illustrates role mapping; matching credentials are managed in the password file or secret system. Grant `readwrite` only if users genuinely need state-mutating operations. Never assign `readwrite` to read-only metrics dashboards.

### 5.4. Verify Effective Configuration

After the JVM starts:
- Inspect the process command line and effective runtime flags.
- Check listening ports and bound interfaces.
- Test connecting from an authorized management network.
- Confirm unauthenticated connections are rejected.
- Confirm `readonly` roles cannot invoke write operations.
- Confirm certificate validation works.
- Verify firewalls/security groups allow only intended sources.
- Verify logs do not print passwords or secrets.

Do not rely solely on config files. A launcher or environment override can cause the JVM to apply a different configuration.

## 6. Network Restrictions for JMX/RMI

### 6.1. Expose Only on the Management Plane

Remote JMX should live on a dedicated management network. Restrict sources via firewalls, security groups, Kubernetes `NetworkPolicy`, or equivalents.

Never expose JMX directly to the public Internet. Do not open ports to an entire subnet when only a specific monitoring collector needs access.

### 6.2. Pin the RMI Server Port

RMI can allocate ephemeral ports if unconfigured. This complicates firewall rules and can unintentionally expose additional listeners.

Pin both the registry port and the RMI server port per JDK capabilities, then verify actual listening ports using OS/network tools. Ensure both ports are reachable only from management clients.

### 6.3. VPNs, Bastions, or Proxies

If operators need remote JMX access, route through a VPN, bastion, or authenticated, audited management gateway. Never expose the connector directly to arbitrary workstations.

A gateway does not replace TLS or JMX authorization; it acts as an additional defense layer.

### 6.4. Kubernetes and Containers

In Kubernetes:
- Never publish JMX ports via public Ingresses.
- Use internal Services or controlled port-forwarding when needed.
- Enforce `NetworkPolicy` restricting allowed source pods/namespaces.
- Mount secrets only into containers that require them.
- Never store passwords in ConfigMaps.
- Verify processes run with intended UID/GID and file permissions.
- Audit who holds `exec` and `port-forward` permissions against pods.

Container `exec` permissions can allow reading environment variables, mounted secrets, or attaching to the JVM. Thus, RBAC on `exec`/`port-forward` is part of securing JMX.

## 7. Local JMX Access and the Attach Mechanism

### 7.1. Remote Exposure Is Not the Only Risk

Users with matching OS user privileges can attach to a JVM or inspect process files depending on JDK, OS, and policies. Attach can allow capturing thread dumps, heap dumps, JFR, or querying runtime state.

Protect local access by:
- Running each service under a dedicated OS identity.
- Restricting shell/exec access to hosts and containers.
- Protecting `/proc`, process namespaces, and diagnostic directories.
- Restricting read access to JVM command lines and environments.
- Auditing attach actions and administrative commands where platform-supported.

### 7.2. `DisableAttachMechanism`

HotSpot provides the flag:

~~~bash
-XX:+DisableAttachMechanism
~~~

This flag disables the attach mechanism. However, it can also block legitimate operational tools such as `jcmd` or profiler attach. Enable it only when operations already have tested alternative diagnostic paths.

Do not view this flag as a sole protection. OS accounts, container `exec`, debugger permissions, and file access still require governance.

### 7.3. Local-Only Monitoring

If only local metrics are needed, consider local JMX or an authenticated metrics exporter without opening a remote management connector. Expose only needed metrics—never export system properties or sensitive MBean operations.

## 8. Protecting Heap Dumps and Core Dumps

### 8.1. Why Are Dumps Especially Sensitive?

Heap dumps can contain:
- Tokens, passwords, API keys, cookies, and session objects.
- Private keys or cryptographic material held in heap memory.
- Request/response payloads, emails, phone numbers, and personal data.
- SQL queries, cache entries, and business records.
- Third-party library objects.

Core dumps can contain nearly all process memory, including native buffers and transient data. Treat core dumps as highly sensitive artifacts.

### 8.2. Dedicated Dump Paths

Configure heap dumps to write into a restricted directory:

~~~bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/lib/jvm-dumps
~~~

Create the directory with proper ownership and permissions before starting the JVM. Never point dumps to a web root, shared temp folder, or multi-user workspace.

Core dumps must follow host core limits, coredump handlers, and policies. If using `systemd-coredump` or a container runtime, verify where artifacts actually land and who can retrieve them.

### 8.3. Assessing Size and Impact

Heap and core dumps can be massive and exhaust disk space. Before capturing:
- Check free space and quotas.
- Estimate size from heap/process footprint.
- Use a dedicated volume with sufficient capacity.
- Monitor I/O and latency impact.
- Cap concurrent dumps.
- Configure automated cleanup/retention.

Do not dump the entire process for every incident. Prefer thread dumps, JFR, or metrics first if the question does not require full object or native memory state.

### 8.4. Encryption at Rest and in Transit

Store dumps on encrypted volumes or object storage with encryption-at-rest. When transferring to analysts, use encrypted channels and temporary access grants.

If analysis tools require plaintext files, decrypt only inside a protected investigation workspace; avoid creating uncontrolled extra copies. Keep checksums to detect tampering during transfer.

### 8.5. Controlled Sharing

Before sharing:
- Verify the recipient and purpose.
- Grant incident-scoped, time-bound access.
- Never attach dumps to public issues or tickets.
- Never upload to unapproved external analysis services.
- Log who downloaded, when, and from where.
- Revoke links/tokens once analysis finishes.

Redacting heap or core dumps is not as simple as scrubbing a log line. When sharing is needed, prefer vetted extracts or a controlled analysis environment.

## 9. Protecting Thread Dumps, JFR, and GC Logs

### 9.1. Thread Dumps

Thread dumps are usually smaller than heap dumps but can still expose:
- Thread names and components.
- Class/method names and call paths.
- Hosts, paths, or endpoints appearing in stacks.
- Lock topology and internal activity.
- Messages/context if frameworks embed data into thread names or exceptions.

Store thread dumps in restricted incident storage. Redact sensitive details before pasting excerpts into tickets, while keeping originals in protected storage if needed for investigation.

### 9.2. Java Flight Recorder

JFR can contain stack traces, exception messages, thread names, classes, allocation samples, socket/file I/O metadata, and custom application events. Enabled events and granularity depend on recording settings.

Never enable custom events that record full request payloads or secrets. Use thresholds, durations, and the minimum event set needed to answer the question. Store recordings alongside JDK/settings/timestamp metadata and control download permissions.

Short recording example:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile duration=60s filename=/secure/jfr/incident.jfr
~~~

`profile` settings carry JDK-dependent overhead and coverage. Verify event configurations before using in production.

### 9.3. GC Logs

GC logs generally do not contain object payloads, yet they can reveal:
- Heap sizing and memory layout.
- Collector, JVM version, and flags.
- Traffic and GC cycle timing.
- File paths, hosts, or process metadata if included by logging setups.
- Data useful for inferring load and capacity.

Configure log directories with restricted read/write permissions, rotation, and retention. Avoid writing logs to shared directories or public endpoints.

### 9.4. Application Logs and Exceptions

Never log access tokens, passwords, `Authorization` headers, session cookies, private keys, or full payloads in exceptions or logs. Use structured logging with field allowlists and write-time redaction.

For correlation, use request IDs or pseudonymous identifiers instead of raw secrets. Never assume a logger automatically masks every sensitive field.

## 10. Secrets in JVM Command Lines and System Properties

### 10.1. Avoid Passing Secrets via `-D`

Some applications pass passwords via system properties:

~~~bash
java -Ddb.password=secret-value -jar app.jar
~~~

This can leak secrets via:
- Process listings and command-line inspection.
- JVM diagnostic outputs or system properties.
- Launcher scripts, shell histories, and deployment metadata.
- Crash and diagnostic artifacts.

Never use real secrets in examples or production command lines. Use secret references or protected file paths, having the application read secrets at runtime.

### 10.2. System Properties Remain Observable

Diagnostic commands can print system properties:

~~~bash
jcmd <pid> VM.system_properties
~~~

Therefore, never place passwords, API keys, or tokens in properties merely because they are absent from application logs. Restrict attach permissions and access to process metadata.

### 10.3. Environment Variables Also Require Protection

Environment variables can surface in process metadata, `/proc/<pid>/environ`, crash reports, or diagnostic tools depending on OS and privileges. They are convenient for injection, not an automatic secret store.

If using environment variables:
- Restrict who can inspect processes and containers.
- Never dump environment variables into logs.
- Prefer secret volumes or secret managers when supported by the platform.
- Avoid putting secrets in shell commands, CI logs, or public manifests.
- Rotate secrets and restart/reload per lifecycle needs.

### 10.4. Secret Files and Permissions

When applications read secrets from files:
- Mount from a secret manager or platform secret volume.
- Set proper owner/UID/GID.
- Grant read access only to the process needing it.
- Never copy into image layers or repositories.
- Never use world-readable directories.
- Ensure backups and snapshots are also encrypted.

Example permission checks on Linux:

~~~bash
stat -c '%U %G %a %n' /run/secrets/db-password
namei -l /run/secrets/db-password
~~~

Protect parent directories as well; a tight file mode in a directory allowing file replacement still introduces risk.

## 11. Managing Keystores, Truststores, and Certificates

### 11.1. Keystores Contain Private Keys

Keystores can hold private keys for TLS servers, client authentication, or signing. Protect both the file and its password separately.

Never commit keystores/passwords to Git or bake them into container images. Mount from a secret store, restrict read permissions, and audit retrieval.

### 11.2. Truststores and Trust Anchors

Truststores contain trusted certificates or CAs. Altering a truststore can cause an application to trust an unintended endpoint or reject legitimate ones.

Control:
- Certificate issuing source.
- Fingerprints and validity windows.
- Truststore versioning.
- Rotation and renewal procedures.
- Write and file-replacement permissions.
- Auditing whenever trust anchors change.

### 11.3. Never Disable TLS Verification to Fix Connection Errors

When a TLS handshake fails, investigate the protocol, cipher, certificate chain, hostname, or truststore cause. Never deploy a trust-all manager or disable hostname verification to make errors vanish.

Changes to trust policy must be reviewed and tested with both valid and invalid certificates.

## 12. Secret Injection and Rotation

### 12.1. Secret Sources

Common sources:
- Platform secret managers.
- Kubernetes Secrets with appropriate encryption and RBAC.
- Orchestrator-mounted secret volumes.
- OS credential stores or protected files.
- Short-lived credentials from identity providers.

Select mechanisms matching your threat model and platform. Base64-encoded Kubernetes Secrets are not encrypted by default; verify encryption at rest, RBAC, and API read permissions.

### 12.2. Never Store Secrets in Images or Repositories

Dockerfiles, build arguments, environment manifests, Helm values, CI logs, and source control can retain secrets inside layers, history, or artifacts.

Inject secrets at runtime. Audit image histories, CI logs, rendered manifests, and deployment metadata to verify secrets were not baked into build artifacts.

### 12.3. Rotation

A rotation procedure should include:
1. Creating the new credential/certificate.
2. Granting overlapping validity during transition if supported.
3. Updating the secret source.
4. Reloading or restarting the application safely.
5. Verifying connections succeed with the new credential.
6. Revoking the old credential.
7. Logging audit records and verifying no stale copies remain.

The JVM or libraries may cache secrets/certificates in memory. Verify whether a context reload or full process restart is required for changes to take effect.

### 12.4. Never Log Secrets When Debugging Configuration

When debugging, log only the secret reference name, version, or loaded/expired state—never the value. Never dump full environments, system properties, or rendered configs into startup logs.

## 13. Retention and Artifact Lifecycles

### 13.1. Set Retention by Purpose

Retention depends on:
- Sensitivity level.
- Investigation purpose.
- Legal and compliance requirements.
- Incident review duration.
- Storage capacity.
- Whether the artifact can be regenerated.

Heap and core dumps should have short lifetimes and strict access controls. JFR, thread dumps, and GC logs may be kept longer if contents have been assessed and policy allows.

Do not apply a single blanket retention period across all artifact types.

### 13.2. Incident Manifests

Record:
- Incident ID and service.
- Artifact name, type, and size.
- Host/container/PID and application build.
- JDK vendor, version, and build.
- Timestamp and timezone.
- Collector person/tool.
- SHA-256 checksum.
- Classification and access group.
- Storage location and encryption status.
- Expiry/deletion date.
- Redactions or transformations applied.

Manifests never contain secret values—only metadata required for retrieval and auditing.

### 13.3. Secure Deletion and Backups

Delete artifacts per policy and ensure copies in object versioning, backups, replicas, and local temp directories also expire. Deleting a file on a filesystem does not guarantee data is gone from snapshots or backups.

When storage uses encryption-at-rest, key lifecycles and key deletion are also part of retiring expired data.

## 14. Responding to Exposed JMX Credentials or Artifacts

### 14.1. Exposed JMX Credentials

1. Revoke or rotate the credential/certificate.
2. Block suspicious network sources and verify listener exposure.
3. Inspect authentication/audit logs if available.
4. Check for anomalous MBean operations and runtime modifications.
5. Confirm no unexpected accounts or roles exist.
6. Update the secret store and redeploy/reload.
7. Record the incident timeline and blast radius.

If JMX lacks detailed auditing, document the gap and supplement with OS, network, and application logs.

### 14.2. Improperly Shared Dumps or Recordings

1. Revoke links, tokens, and access grants.
2. Identify all recipients, downloads, and created copies.
3. Quarantine the artifact and assess the data types inside.
4. Rotate any secrets potentially resident in memory.
5. Follow privacy/security incident procedures if personal data is involved.
6. Delete copies per policy and retain required audit evidence.
7. Fix storage permissions, workflows, and retention to prevent recurrence.

Never assume deleting a sharing link revokes files already downloaded. Account for offline copies and extractable secrets.

### 14.3. Secrets Appearing in Logs or Command Lines

Rotate the secret first if it may still be usable. Then:
- Restrict access to log/diagnostic stores.
- Redact or quarantine exposed log records.
- Inspect shell histories, CI logs, and process metadata.
- Fix the injection mechanism.
- Confirm the new secret is not logged.
- Check backups and log aggregation retention.

## 15. Examples of Safe Configuration and Operations

### 15.1. Sample Pre-Enable Checklist for Remote JMX

~~~text
[ ] Enable only with a clear monitoring/management use case.
[ ] Choose fixed registry and RMI ports.
[ ] Bind/advertise a hostname on the management network.
[ ] Enable authentication.
[ ] Enable TLS and verify certificates/hostnames.
[ ] Separate readonly and readwrite roles.
[ ] Store password file in a secret volume with minimal read permissions.
[ ] Allow only required collectors/operators via Firewall/NetworkPolicy.
[ ] Never expose via public Ingress.
[ ] Test that unauthenticated access is rejected.
[ ] Test that readonly role cannot invoke write operations.
[ ] Assign owners for auditing and rotation.
~~~

### 15.2. Sample Artifact Directory Layout

~~~text
/var/lib/jvm-secure/
  incidents/
    INC-2026-0042/
      manifest.txt
      thread/
      jfr/
      gc/
      heap/
      core/
~~~

This is an illustrative layout; each subdirectory requires permissions, ownership, encryption, and retention aligned with its classification. Do not grant all operators read access to every subdirectory simply because they share a root path.

### 15.3. Sample JVM Startup Without Embedded Credentials

~~~bash
java \
  -Dapp.config=/etc/my-service/application.yaml \
  -Dapp.secret.file=/run/secrets/my-service \
  -XX:ErrorFile=/var/log/jvm/hs_err_pid%p.log \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/var/lib/jvm-secure/incidents \
  -jar app.jar
~~~

In this example, the command line passes only paths to config and secret files. Files are mounted with minimal permissions and read by the application at runtime. Never put secret values on command lines or in public config files.

Protect both the paths and output artifacts: if log or dump directories are readable by unrelated users, omitting passwords from the command line is not enough.

## 16. Common Mistakes

| Mistake | Risk | Better Practice |
|---|---|---|
| Binding remote JMX to all interfaces | Exposes management plane | Bind management network and restrict via firewall |
| Enabling TLS without authentication | Clients are not authenticated | Enable authentication and authorization |
| Using one `readwrite` role for monitoring | Dashboards can mutate JVM state | Separate `readonly` and `readwrite` |
| Baking password files into images | Secrets persist in image layers | Mount secrets at runtime with restricted permissions |
| Passing passwords via `-D` | Leaks via process/diagnostic output | Use secret managers or protected files |
| Assuming environment variables are always secret | Readable via process/container metadata | Restrict inspection and use proper secret volumes |
| Storing heap dumps in shared temp | Others can read objects/credentials | Use encrypted restricted storage |
| Attaching core dumps to public tickets | Exposes nearly all process memory | Use audited incident storage |
| Enabling overly detailed JFR events | Records sensitive exceptions/payloads/paths | Select minimal events, durations, and thresholds |
| Setting no retention | Dumps/logs persist indefinitely | Enforce expiry, cleanup, and backup checks |
| Only deleting shared links | Downloaded files remain | Revoke access, track copies, and rotate secrets |
| Disabling TLS validation to make JMX connect | Loses server authentication | Fix certificates and truststores properly |

## 17. Checklist for Protecting JMX, Dumps, Logs, and Secrets

- [ ] Classify data as public, internal, confidential, or restricted.
- [ ] Inventory JMX connectors, MBeans, and clients in use.
- [ ] Disable remote JMX when unnecessary.
- [ ] When remote JMX is needed, enable authentication, TLS, and authorization.
- [ ] Pin RMI ports and restrict to the management network.
- [ ] Separate `readonly` from `readwrite`.
- [ ] Protect local attach, shell/exec, and process metadata.
- [ ] Store heap/core dumps in encrypted, access-restricted storage.
- [ ] Protect JFR, thread dumps, GC logs, and application logs.
- [ ] Never place secrets in command lines, system properties, images, or repositories.
- [ ] Mount secrets with minimal ownership and permissions.
- [ ] Protect keystores, truststores, and private keys.
- [ ] Maintain credential rotation and revocation procedures.
- [ ] Track manifests, checksums, access audits, and expiration dates.
- [ ] Verify backups, replicas, and local copies when deleting artifacts.
- [ ] Maintain incident procedures for leaked credentials or dumps.

## 18. Key Takeaways

JMX is a management interface, not merely a metrics endpoint. Remote JMX requires authentication, TLS, authorization, pinned ports, and network restrictions; monitoring roles should be read-only. Local attach, shell/exec, and process-read permissions also expose runtime access paths.

Heap/core dumps, JFR, thread dumps, and logs can disclose user data, topology, tokens, or private keys. Store them in classified, encrypted, permission-restricted, audited, and retention-bound storage. Dumps must never be sent via tickets or unapproved external services.

Never place secrets in JVM command lines, system properties, source control, images, or logs. Use secret managers/secret volumes, minimal permissions, rotation, and revocation. When credentials or artifacts leak, revoke access and account for downloaded copies, rotate potentially exposed secrets, and preserve audit evidence.

A secure diagnostic workflow ensures responders still obtain necessary evidence while every interface, artifact, and secret is accessed only by authorized identities, for the needed duration, and for a defined purpose.
