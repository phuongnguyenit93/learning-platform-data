# Managing Patch Schedules and Running Version Evidence

## 1. Objectives and Operational Problem

In the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module, learners operate Apache Tomcat as a servlet container for Java web applications: connectors, servlet lifecycle, classloaders, WAR deployment, sessions, JNDI, TLS, logging, monitoring, performance, and production troubleshooting. This lesson, in the **Upgrades and Maintenance** chapter, explains how to organize patch schedules and prove that every individual node is actually running the approved Tomcat/Java version.

A system may have downloaded a new Tomcat onto disk while the process still runs from an old directory. One node may be patched successfully while the load balancer keeps sending traffic to another unpatched node. Running `java -version` in a terminal may print a different JDK than the JVM used by the Tomcat service. If a report states only "Tomcat upgraded" without PID, instance, runtime version, artifact, and verification timestamp, operations cannot prove the patch took effect.

After this lesson, you will be able to:

- Build an advisory tracking and patch window schedule for Tomcat, Java, and application libraries.
- Distinguish security patches, bug-fix patches, and upgrades with compatibility changes.
- Prioritize patches by severity, exploitability, and exposure scope.
- Collect Tomcat and Java evidence directly from the running processes, containers, and serving nodes.
- Verify artifact provenance, signatures, checksums, and versions.
- Organize canary/rolling deployment, testing, rollback, and audit trail retention.

## 2. Patch Scope: Tomcat, Java, and Dependencies

An application running on Tomcat depends on multiple software layers. Do not lump everything under a single "Tomcat patch" line:

| Layer | Examples | Sources to Track |
| --- | --- | --- |
| Servlet container | Apache Tomcat 9.0.x, 10.1.x, 11.0.x | Tomcat security page, release notes, download page |
| Java runtime | Oracle JDK, Eclipse Temurin, Amazon Corretto, Microsoft Build of OpenJDK, Azul Zulu | Security advisories and update schedules of the exact vendor |
| Native components | Tomcat Native, APR, OpenSSL, native connectors | Advisories and release notes of each component |
| Framework | Spring Framework/Spring Boot, Jakarta libraries | Vendor security advisories and compatibility matrices |
| Application dependencies | JDBC drivers, logging, JSON, XML, authentication, compression | SBOM, dependency scanners, project advisories |
| OS and images | Linux distributions, Windows Server, container base images | OS/image vendor security channels |
| Infrastructure | Reverse proxy, load balancer, TLS termination, monitoring agents | Vendor advisories and maintenance schedules |

A CVE may directly affect Tomcat, the Java runtime, a library packaged inside the WAR, or a native library. Patching Tomcat does not patch the JDK or application dependencies. Conversely, updating the JDK does not upgrade Tomcat. Each layer needs its own owner, current version, target version, support source, and evidence.

Distinguish:

- **Security patch:** fixes a publicly disclosed or internally identified security vulnerability.
- **Bug-fix patch:** fixes operational bugs, crashes, leaks, protocol errors, or incorrect behavior.
- **Maintenance update:** updates within the same branch delivering cumulative fixes and compatibility improvements.
- **Major upgrade:** moves to a new major branch that may alter minimum Java, Servlet API, namespaces, or configuration.

A single release can include multiple fix types simultaneously. Read the changelog/release notes and security advisories rather than judging only by patch numbers.

## 3. Tracking Official Information Sources

### 3.1. Apache Tomcat

Apache publishes fixed vulnerabilities by supported Tomcat branch. When assessing a CVE, check:

1. Is our Tomcat branch affected?
2. Which versions are listed as affected?
3. Which version contains the fix?
4. Are the exploitation conditions present in our system configuration?
5. Is there an official workaround while we cannot yet upgrade?
6. Is the current branch still supported?

Apache notes that, with rare exceptions, the project does not distribute standalone binary patches for individual vulnerabilities. To get a fix, users generally must upgrade to a Tomcat release containing the fix. Therefore, your process must track **fixed releases** rather than waiting for a drop-in patch file for a running binary.

Tracking sources:

- [Apache Tomcat Security](https://tomcat.apache.org/security.html)
- [Apache Tomcat Downloads](https://tomcat.apache.org/download-11.cgi) — substitute the download page of the branch you run.
- [Apache Tomcat Changelog](https://tomcat.apache.org/tomcat-11.0-doc/changelog.html) — check the changelog for your exact branch.
- [Apache Tomcat Migration Guide](https://tomcat.apache.org/migration) — when minor/major changes impact configuration or APIs.

Do not assume every CVE with "Tomcat" in the title impacts every configuration. Read the conditions and impact scope in the advisory. At the same time, do not dismiss a CVE just because a related feature is disabled without verifying actual configuration, access paths, and shared components.

### 3.2. Java Runtime

Java release schedules depend on vendor and distribution type. An organization might use Oracle JDK on some nodes, Temurin in CI, and a Linux-vendor-packaged OpenJDK in production. Track the exact vendor, major version, update/build, architecture, and support policy for each distribution.

Concrete example: Oracle publishes quarterly Critical Patch Updates (CPU), typically on the Tuesday of the third week of January, April, July, and October. Oracle has also introduced monthly Critical Security Patch Updates (CSPU) for certain products starting in 2026. Per the announcement updated November 24, 2026, Oracle plans 2027 CSPUs on February 16, May 18, June 15, August 17, November 16, and December 14, alongside CPUs on January 19, April 20, July 20, and October 19. This is Oracle's schedule; do not apply it blindly to every Java vendor.

Refer to [Oracle — Transitioning Java to more frequent security updates](https://blogs.oracle.com/java/transitioning-java-to-more-frequent-security-updates) and [Oracle Security Fixing Policies](https://www.oracle.com/corporate/security-practices/assurance/vulnerability/security-fixing/). For Temurin, Corretto, Zulu, or OS-provided JDKs, follow the advisories, release notes, and support policies of the exact vendor.

### 3.3. Do Not Rely on a Single Fixed Schedule

A quarterly cadence helps reserve maintenance windows, but cannot replace continuous advisory monitoring. Actively exploited vulnerabilities or emergency patches can emerge between regular windows. Conversely, not every patch release needs immediate push to production without testing.

Operational rules should be:

- Monitor advisories continuously or automatically, with an assigned reviewer.
- Maintain recurring maintenance windows per organizational policy.
- Trigger an emergency track for critical vulnerabilities, active exploits, or security mandates.
- Do not skip cumulative updates on supported branches.
- Record reasons for deferrals, compensating controls, and revised remediation deadlines.

## 4. Building a Prioritized Patch Schedule and SLA

A patch schedule is a work schedule with owners, deadlines, statuses, and evidence. The example below is an **internal policy template for teams to tailor**, not a mandatory Apache or Oracle SLA:

| Priority | Example Conditions | Sample Action | Required Evidence |
| --- | --- | --- | --- |
| Emergency | Active exploitation, directly affects Internet-facing services, or high data risk | Assess immediately; apply workaround/access restrictions and deploy fix within 24–72 hours if feasible | Advisory, incident decision, approval, canary results |
| High | High CVSS, exposed component, credible PoC, or easily exploitable config | Assess within business day; deploy in short window, e.g., within 7 days | CVE mapping, test report, rollout status |
| Medium | Impactful but requires constrained exploit conditions or has compensating controls | Bundle into next maintenance window, e.g., within 30 days | Risk assessment, change ticket, smoke test |
| Low | Bug does not affect active configs/flows or maintenance improvements | Schedule cyclically, track with cumulative updates | Release notes, inventory, maintenance calendar |

Day counts in this table are illustrative. Organizations must define SLAs based on legal/contractual obligations, data classification, exposure, and deployment capacity. When patching cannot meet a deadline, record the risk acceptor, justification, compensating controls, exception expiration date, and re-evaluation date.

### 4.1. Context-Based Risk Scoring

Do not sort strictly by CVSS. A high-scoring flaw affecting a disabled feature may carry different priority than a lower-scoring flaw on a public endpoint with an active exploit. Evaluate at minimum:

- **Technical severity:** CVSS, impact type (RCE, auth bypass, DoS, information disclosure).
- **Exploitability:** public exploit, signs of active exploitation, prerequisites.
- **Exposure:** Internet-facing, internal, localhost-only, behind WAF/VPN.
- **Configuration:** whether the affected connector/feature is enabled; whether the app uses the affected API.
- **Business impact:** data sensitivity, availability, customers, regulatory requirements.
- **Mitigations:** firewall, reverse proxy, disabling features, access restrictions, detection rules.
- **Fixability:** patch availability, need for major upgrade, framework upgrade, or namespace migration.

Workarounds are temporary measures only. Document conditions and verification methods; never treat adding a WAF rule as a permanent substitute for an upstream fix.

### 4.2. Sample Operating Cadence

A reference cycle:

| Cadence | Activity | Owner |
| --- | --- | --- |
| Weekly | Review Tomcat/JDK/framework/OS advisories; reconcile with inventory and CVEs | Platform/Security |
| Upon new advisory | Analyze impact, priority, workarounds, and deadlines | Security + service owner |
| Monthly | Lock patch backlog, select target versions, prepare tests and windows | Platform + QA |
| Pre-maintenance | Verify artifacts, back up configs, test rollback, send ops notices | Release owner |
| Maintenance window | Canary/rolling deployment, smoke/regression tests, monitor metrics and logs | SRE/Operations |
| Post-maintenance | Collect runtime evidence, update inventory/SBOM, close change record | Service owner |
| Quarterly | Audit EOL status, exceptions, patch lag, and inventory accuracy | Architecture/Security |

Do not wait for the weekly meeting to handle an emergency advisory. Emergency channels must activate immediately per incident policy.

## 5. Managing Inventory to Know What Needs Patching

### 5.1. Inventory by Instance, Not Only by Application

One application can run across many nodes, container images, environments, and Java runtimes. Each record should represent an independently patchable and verifiable instance.

Recommended inventory fields:

| Field | Example Content |
| --- | --- |
| Service/application | `orders-api` |
| Environment | `production`, `staging` |
| Node identity | hostname, VM ID, Kubernetes cluster/namespace/pod |
| Runtime instance | Tomcat instance name, service unit, container ID |
| Tomcat | major/minor/patch, source package or image |
| Java | vendor, major, update/build, `java.home` |
| `CATALINA_HOME` | Tomcat binary path |
| `CATALINA_BASE` | Instance config and data path |
| Artifact | WAR version, checksum, build ID |
| Image | Immutable image digest, not only tag |
| Support status | Supported/EOL/unknown |
| Last verified | UTC timestamp and evidence source |
| Patch state | Current, pending, failed, exception |
| Owner | Team/service owner and executor |

A record saying "Orders app uses Tomcat 10.1" is insufficient if one node still runs an older 10.1 patch. Inventory must allow filtering by individual node, instance, PID, or image digest.

### 5.2. Combining SBOM and CVE Inventory

An SBOM describes software components inside an artifact, such as application JARs, logging libraries, JDBC drivers, and frameworks. An SBOM alone does not prove which components are loaded into the running JVM; it must be tied to checksums/release IDs and reconciled against deployed artifacts.

For Tomcat, store binary/container image details, JARs in `lib`, native components, and related configurations. For Java, record runtime vendor and build. For the application, scan direct and transitive dependencies and cross-reference advisories. Avoid generic package names when multiple distributions share a name yet have different support policies.

## 6. Verifying the Actual Running Tomcat Version

This is the most critical piece of post-patch evidence: identifying the exact process serving traffic.

### 6.1. Reading Startup Information from the Exact Instance

When Tomcat boots, logs typically record information such as:

~~~text
Server version name: Apache Tomcat/10.1.x
Server built:        ...
Server number:       ...
OS Name:             ...
OS Version:          ...
Architecture:        ...
Java Home:           ...
JVM Version:         ...
JVM Vendor:          ...
CATALINA_HOME:       ...
CATALINA_BASE:       ...
~~~

Locate these lines in the latest startup log and correlate them with node, PID, timestamp, and service/container. Log locations depend on `CATALINA_BASE`, systemd, Windows service wrappers, or container setup.

### 6.2. Using Version Scripts to Check Installations

On Linux/Unix:

~~~bash
# Run in the environment of the exact instance.
$CATALINA_HOME/bin/version.sh
~~~

On Windows:

~~~powershell
& "$env:CATALINA_HOME\bin\version.bat"
~~~

These scripts display information for the installation according to the environment passed to the command. They are useful for inspecting an artifact before startup, but if executed from a shell with a different `CATALINA_HOME`, output does not prove the production PID uses that directory. Record the path and command environment.

### 6.3. Gathering Information from the Running JVM PID

If JDK tools are available and permissions allow, find Tomcat's PID and run `jcmd`:

~~~bash
# List JVMs visible to the current user.
jcmd -l

# Replace PID with the PID of the exact Tomcat process.
jcmd <PID_TOMCAT> VM.version
jcmd <PID_TOMCAT> VM.system_properties
~~~

Useful fields in `VM.system_properties` output typically include `java.version`, `java.runtime.version`, `java.vendor`, `java.home`, `os.arch`, `catalina.home`, and `catalina.base` if set in the JVM. Do not paste full system properties into public tickets or chats because they may expose sensitive information. Extract only needed fields and redact sensitive paths/values per policy.

`jcmd` verifies the JVM selected by PID. It does not by itself verify the Tomcat patch if the Tomcat version resides only in loaded JARs; combine it with startup logs, Tomcat Manager/JMX, or corresponding runtime sources. If JARs on disk were replaced without restarting, the old PID may still hold classes loaded from the prior version.

### 6.4. Checking the Service and Command Line

On Linux:

~~~bash
systemctl status tomcat --no-pager
systemctl show tomcat -p MainPID -p ExecStart
ps -fp <PID_TOMCAT>
readlink -f /proc/<PID_TOMCAT>/exe
~~~

Unit names may vary. Some service wrappers fork processes, so `MainPID` may not be the final JVM; verify using `ps`, process trees, or service manager tools. `/proc/<PID>/exe` reveals the actual Java executable but does not directly show the Tomcat version.

On Windows, use Services/Process Explorer or PowerShell to inspect the Java process, command line, executable path, and service wrapper. If multiple Tomcat services run on one host, record port, service name, PID, and corresponding `CATALINA_BASE`; do not record hostname alone.

### 6.5. Verifying via Tomcat Manager/JMX

If Tomcat Manager or JMX is enabled on a protected management network, you can check context status, connectors, and relevant MBeans. Manager helps confirm a context is running; JMX provides runtime details depending on version and configuration.

Never expose Manager/JMX publicly just to gather evidence. Grant least-privilege read access and keep credentials out of shell history. Manager reporting a context running does not replace PID-based version checks or calling health endpoints.

## 7. Verifying Tomcat's Actual Java Version

### 7.1. Do Not Rely Solely on `java -version`

Running:

~~~bash
java -version
~~~

executes whichever `java` binary is found on the shell's `PATH`. A service may specify `JAVA_HOME`, `JRE_HOME`, an explicit executable path, or Java inside a container. Output in an admin shell can differ from the JVM running Tomcat.

Prefer PID-based evidence:

~~~bash
jcmd <PID_TOMCAT> VM.version
jcmd <PID_TOMCAT> VM.system_properties
~~~

Cross-check at minimum:

- `java.version` — Java version reported by the runtime.
- `java.runtime.version` — full runtime version/build when available.
- `java.vendor` — vendor.
- `java.home` — runtime directory.
- `os.arch` — process architecture.
- Startup time/PID — ties the result to the post-patch restart.

If JDK tools are absent from production images, use startup logs, secured JMX, runtime metadata collected by trusted agents, or platform inventory tooling. Do not install a full JDK in production just to run `jcmd` if that violates image standards.

### 7.2. Container/Kubernetes Environments

With containers, a tag like `tomcat:10.1` can point to different images over time. Record immutable image digest, pod UID, container ID, node, deployment revision, and start timestamp. During rolling updates, verify **all replicas** run the new digest; do not check only the Deployment spec or a single pod.

If JDK tools exist in the container, inspect the JVM PID inside the container (often PID 1, though never assume):

~~~bash
kubectl get pods -n production -o wide
kubectl describe pod orders-xxxxx -n production
kubectl exec -n production orders-xxxxx -- jcmd -l
~~~

After identifying the PID:

~~~bash
kubectl exec -n production orders-xxxxx -- \
  jcmd <PID_TOMCAT> VM.version
~~~

Namespace, pod, and container names above are examples. For multi-container pods, specify the container holding Tomcat. If PID namespaces are shared or the process is not PID 1, verify from the process list inside the exact container.

Never treat an image tag or manifest as sole runtime evidence. Manifests describe desired state; process/JVM, image digests, and startup logs prove what is actually running. While old pods remain during rollout, inventory must retain their status until they are drained from traffic.

## 8. Verifying Artifact Provenance and Integrity

### 8.1. Checking Checksums and Signatures

Official Apache releases include OpenPGP signatures and checksums. SHA-256/SHA-512 detects corrupted or altered downloads; digital signatures verify the file was signed by a trusted release key. A checksum fetched from the exact same compromised source does not establish provenance if that source was tampered with.

Example SHA-512 check on Linux:

~~~bash
sha512sum apache-tomcat-10.1.x.tar.gz
~~~

On Windows:

~~~powershell
Get-FileHash .\apache-tomcat-10.1.x.zip -Algorithm SHA512
~~~

Compare output against the checksum published on the official distribution page. For PGP verification, download the `.asc` file and `KEYS` from the official Apache source, validate the release manager's key per organizational guidelines, and run:

~~~bash
gpg --verify apache-tomcat-10.1.x.tar.gz.asc apache-tomcat-10.1.x.tar.gz
~~~

Example filenames are illustrative. Use the exact file, signature, and `KEYS` of the release being deployed. Official guide: [Verifying Apache Software Foundation Releases](https://www.apache.org/info/verification.html).

### 8.2. Recording Deployed Artifact Evidence

Every release should have a minimal manifest:

~~~text
release_id: orders-2026.11.28.3
tomcat_distribution: apache-tomcat-10.1.x
tomcat_sha512: <sha512>
java_vendor: <vendor>
java_runtime: <runtime-version>
application_artifact: orders.war
application_sha256: <sha256>
container_image_digest: <sha256 digest or N/A>
build_id: <CI build identifier>
deployed_at_utc: <timestamp>
target_nodes: <node list>
change_ticket: <change identifier>
~~~

Do not leave placeholders in real manifests; populate data from the pipeline and runtime. If deploying via an OS package manager, record package name, repository, version, package signature, and transaction ID. If using containers, record image digest and provenance; mutable tags cannot reproduce a release.

A WAR hash on the build machine does not prove that WAR is being served. Compare checksums of artifacts placed on each node or image digests, then verify the process restarted from that version. For mounted or in-place replaced files, record the exact mount and restart timestamps.

## 9. Patching Workflow from Advisory to Production

~~~mermaid
flowchart TD
  A["Receive advisory / new release"] --> B["Reconcile with inventory, CVEs, and exposure"]
  B --> C{"Suitable fix or workaround available?"}
  C -- No --> D["Assess risk, compensating controls, monitor"]
  C -- Yes --> E["Select target version and verify integrity"]
  E --> F["Build image/artifact, test in staging"]
  F --> G{"Smoke + regression + security tests pass?"}
  G -- No --> H["Halt rollout, analyze, fix, or roll back"]
  G -- Yes --> I["Canary / rolling per node"]
  I --> J["Collect runtime evidence, health, logs, metrics"]
  J --> K{"All nodes pass?"}
  K -- No --> H
  K -- Yes --> L["Update inventory, change record, patch schedule"]
~~~

### Step 1 — Record the Advisory

Record the CVE/advisory ID, publication date, affected components, affected versions, fixed versions, exploitation prerequisites, CVSS if available, exploit status, and official source. Link the advisory to the asset inventory to locate every impacted node, image, WAR, or dependency.

### Step 2 — Assess Impact and Deadlines

Determine whether the service uses the affected component/feature, its access path and exposure level, potentially affected data, and mitigations. Assign priority per SLA policy. If no fix exists yet, document workarounds and a review date.

### Step 3 — Select a Fixed Target

Read the security page, changelog, and migration notes. Select a version containing the fix that remains supported and compatible with Java/Servlet/frameworks. For Tomcat, security fixes normally ship in a new branch release; do not wait for a standalone binary patch if the project does not issue one.

### Step 4 — Download and Verify Artifacts

Download from official sources or verified internal mirrors. Verify signatures/checksums, scan images and dependencies, and confirm build ID, SBOM, configuration, and package provenance. Never introduce an unverified binary into production just because its filename has the expected version number.

### Step 5 — Test in Staging

Use non-sensitive data and production-like configuration. Verify startup, WAR deployment, health/readiness, authentication, sessions, JNDI/JDBC, TLS, proxy, logging, metrics, shutdown, load, and core business flows. Include tests for features/connectors changed in the release notes.

### Step 6 — Canary or Rolling Deployment

Deploy one node/canary first. Verify requests sent directly to that node and through the load balancer. Expand only when logs, metrics, and responses meet criteria. During rolling updates, drain each node before stopping it and confirm it returns healthy before moving to the next node.

### Step 7 — Verify and Close the Change

Collect Tomcat/Java evidence from the new PID, checksums/image digests, startup timestamp, contexts, health endpoints, logs, and metrics. Cross-check against the planned node list. Update inventory, SBOM/CVE status, change ticket, remaining exceptions, and next patch date.

## 10. Planning Rollback While Avoiding Returning to Vulnerable Versions

Rollback is part of patching, but you should avoid blindly reverting to the vulnerable Tomcat/JDK just patched. If the new release causes an error, evaluate:

- Can you roll back the **application WAR** while keeping the patched Tomcat/Java?
- Can the issue be addressed through compatibility configuration or a feature flag?
- Can traffic shift to verified nodes?
- If forced to run the vulnerable version again, can you isolate the network, disable the affected feature, restrict source access, and enforce a very short time limit?
- Who has authority to accept the risk and decide when temporary controls are removed?

Save before-and-after images/packages/artifacts, config snapshots, schema compatibility notes, session impacts, drain times, and tested rollback commands. For major upgrades altering configuration or data, test rollback before production. If a data migration is irreversible, rollback may require restoring a snapshot or deploying an application release compatible with the new schema.

Do not delete the old version before verification ends, yet enforce controls so EOL binaries are never accidentally put back into traffic. When a security rollback becomes unavoidable, the change record must capture rationale, compensating controls, approver, and removal deadline.

## 11. Post-Patch Version Evidence Bundle

A completed record should answer **which node, which process, running which binary, started when, and having passed which checks**.

| Evidence Group | Minimum Content | Source |
| --- | --- | --- |
| Node identity | Host/VM, cluster, namespace, pod, container ID | CMDB/orchestrator |
| Process identity | PID, parent/service, start time | systemd/Windows/container process |
| Tomcat | Server version, build, home/base, startup log | Catalina log, Manager/JMX, process config |
| Java | version, runtime version, vendor, `java.home`, architecture | `jcmd` PID or JVM startup log |
| Artifact | Tomcat package/image digest, WAR checksum, build ID | Package manager, registry, CI, node |
| Integrity | PGP verification result, SHA-512/SHA-256 | Release pipeline |
| Functional | Smoke/readiness, key endpoints, TLS, auth | Test reports/monitors |
| Operational | Error rate, latency, restarts, heap/GC, pools | APM/metrics/logs |
| Audit | Advisory/CVE, change ticket, executor/approver, UTC timestamp | Change management |

You do not need to save full `VM.system_properties` or process environment dumps. Extract only required fields, redact sensitive values, and preserve source, timestamp, node, and PID for traceability.

### 11.1. Sample Verification Record

~~~text
service: orders-api
environment: production
node: app-node-03
runtime_instance: tomcat-orders
process_pid: 18422
process_started_at_utc: 2026-11-28T14:05:11Z
tomcat_version: Apache Tomcat/10.1.x
catalina_home: /opt/tomcat-10.1
catalina_base: /srv/tomcat/orders
java_vendor: <vendor from running JVM>
java_runtime_version: <runtime version from PID>
java_home: <runtime path>
application_release: orders-2026.11.28.3
war_sha256: <verified hash>
container_digest: N/A
security_advisory: <CVE or release reference>
change_id: CHG-2026-1128
direct_health: PASS
load_balancer_health: PASS
startup_log: PASS
rollback_artifact: <approved release id>
verified_at_utc: 2026-11-28T14:12:00Z
~~~

Replace `<...>` values with real data; never leave placeholders in change-closure evidence. The example omits a concrete patch number because it depends on the organization's real release. Every node needs its own record or a report listing every node and its per-node result.

## 12. Patch Schedule and Evidence Acceptance Criteria

| Code | Check | Passing Criterion |
| --- | --- | --- |
| P01 | Inventory | Complete per node/instance and owner, not a single service-level entry. |
| P02 | Advisory | Includes source, CVE/release, affected versions, and fixed version. |
| P03 | Prioritization | Includes risk rationale, SLA, workarounds, and exceptions if needed. |
| P04 | Artifact integrity | Checksums match and signatures verified per procedure. |
| P05 | Runtime Tomcat | Version captured from the exact instance/process after restart. |
| P06 | Runtime Java | Vendor/version/home captured from the exact PID or startup evidence. |
| P07 | Rollout | Every node updated or covered by an explicit exception. |
| P08 | Functional | Smoke/readiness and critical regression checks pass. |
| P09 | Operations | Logs, error rate, latency, and resources stay stable during observation. |
| P10 | Audit | Change ID, executor, approver, timestamp, and traceable evidence recorded. |

A change can be closed only when you know which nodes remain unpatched, which failed, and who owns follow-up actions. "Deployment succeeded" in CI does not replace runtime verification in production.

## 13. Hands-On Exercises

### Exercise A — Finding a Node Still Running an Old Version

A service has three Tomcat nodes after a rolling update. The pipeline reports success and the Deployment image tag changed. Design how to collect:

1. Replica/pod list and actual image digests.
2. JVM PID inside each container.
3. Tomcat version from startup/runtime evidence.
4. Java vendor, runtime version, and `java.home` from PID.
5. Startup timestamp and readiness status.
6. Direct requests to each pod and requests through the load balancer.

Explain why inspecting the Deployment manifest or running `java -version` on an admin host is insufficient to conclude all three nodes are patched.

### Exercise B — Handling an Advisory Between Regular Windows

Tomcat is running an older patch. Apache publishes a new advisory; one exploitation condition appears to match an enabled connector. Draft a handling ticket including: affected assets, CVE, fixed release, exposure, priority, workaround, required tests, canary, rollback, and SLA. If patching cannot occur immediately, specify the risk acceptor and re-evaluation deadline.

### Exercise C — Collecting Evidence to Close a Change

Produce a report for a staging node after upgrading Tomcat and Java. It must include PID, startup time, Tomcat version, Java runtime/vendor, `CATALINA_HOME`/`CATALINA_BASE`, WAR checksum, image digest if applicable, smoke test results, and change ID. Compare against the release manifest; record and explain any discrepancies.

**Completion criteria:** learners can establish a prioritized patch schedule with owners, monitor exact vendor advisories, prove running Tomcat/Java versions per node, verify artifact integrity, and close a change with auditable evidence.

## 14. Official References

1. [Apache Tomcat Security](https://tomcat.apache.org/security.html) — vulnerability list and fixed Tomcat versions.
2. [Apache Tomcat Downloads](https://tomcat.apache.org/download-11.cgi) — release downloads; substitute your deployed branch.
3. [Apache Software Foundation — Verifying Releases](https://www.apache.org/info/verification.html) — verifying checksums and PGP signatures.
4. [Oracle — Transitioning Java to more frequent security updates](https://blogs.oracle.com/java/transitioning-java-to-more-frequent-security-updates) — Oracle's CPU/CSPU schedule and Java update plan.
5. [Oracle Security Fixing Policies](https://www.oracle.com/corporate/security-practices/assurance/vulnerability/security-fixing/) — Oracle security update policies.
6. [Apache Tomcat Migration Guide](https://tomcat.apache.org/migration) — changes and requirements when upgrading Tomcat.

*Release schedules, advisories, and latest versions change over time. Record the access date and check exact vendor official documentation before every patching decision.*
