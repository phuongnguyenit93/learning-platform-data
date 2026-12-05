# Validating Agent Reliability Before Deployment

## 1. Why does a Java agent need separate validation?

A Java agent is loaded into the same JVM as the application. A startup agent runs via the -javaagent option and executes premain before the application's main. The agent can register a ClassFileTransformer, observe classes, modify bytecode within the scope of the Instrumentation API, and affect the application's execution flow.

Because an agent runs inside the application's process, it must be treated as an executable code component with very high privileges. An untrusted agent can read data in memory, observe requests, log sensitive information, open network connections, modify bytecode, or destabilize the JVM.

Before deployment, you must be able to answer:

- Who published the agent, and is the code source approved by the organization?
- Is the JAR file the exact artifact that was reviewed and built from an approved source?
- Do the manifest, entry point, dependencies, and capabilities match the intended purpose?
- Is the agent compatible with the JDK, frameworks, and production environment?
- With what permissions does the agent run, what data can it access, and is there a rollback mechanism?

The file name, package name, or the fact that the agent starts successfully does not prove trustworthiness.

## 2. Multi-layered validation model

A sound validation process combines multiple forms of evidence:

| Validation layer | Key question | Evidence |
| --- | --- | --- |
| Source and publisher | Who is responsible for the agent? | Repository, release, reviewers, approval process |
| Artifact provenance | Is the JAR the exact released artifact? | SHA-256 digest, build provenance, release metadata |
| Signature | Was the JAR modified after signing, and who does the signature belong to? | JAR signature, certificate chain, signer fingerprint |
| Contents | Does the agent perform only its stated functions? | Manifest, class list, dependency inventory, code review |
| Runtime | Is the agent suitable for the JDK and application? | Compatibility test, startup test, load test |
| Permissions and operations | Is the agent constrained and able to roll back? | OS permissions, deployment policy, monitoring, rollback plan |

No single check replaces all of the layers above. For example, a matching digest does not prove the author is trustworthy; a valid signature does not prove the agent's logic is safe; a passing test does not prove the production artifact is identical to the tested artifact without checking the digest.

## 3. Verifying source and publisher

Only obtain agents from release sources approved by the organization:

- A repository or package registry with a clear owner.
- A release with a version, changelog, and release date.
- Source code with reviews and traceable change history.
- Builds executed in a controlled pipeline.
- Artifacts with provenance or attestation information if supported by the organization.
- Dependencies with locked versions and an inventory/SBOM for review.

For third-party agents, verify the publishing organization, download channels, and support documentation. Avoid downloading JARs from unknown mirrors, email attachments, or uncontrolled shared folders.

If the agent is internal code, tie the artifact to a reviewed commit/tag and build ID. Do not rebuild uncontrollably on a production machine and assume the result matches the tested artifact.

## 4. Verifying the SHA-256 digest

SHA-256 helps verify whether a file is byte-for-byte identical to the approved artifact. On Windows PowerShell:

~~~powershell
Get-FileHash .\approved-agent.jar -Algorithm SHA256
~~~

On Linux:

~~~bash
sha256sum approved-agent.jar
~~~

On macOS:

~~~bash
shasum -a 256 approved-agent.jar
~~~

Compare the result against the digest obtained from a trusted release channel, such as signed release metadata or an authenticated artifact repository.

A digest only proves two files are identical if the reference value is trustworthy. An attacker can replace both the JAR and a checksum file placed beside it. Therefore, do not download both the JAR and the checksum from the same unauthenticated source and consider a match sufficient.

When deploying, recompute the digest on the exact file located at the path the JVM will load. If the pipeline copies or repackages the artifact, verify the digest after that final step.

## 5. Verifying the JAR signature

JAR signing allows verifying digests of signed entries and identifying the certificate used for signing. You can verify using the JDK tool:

~~~bash
jarsigner -verify -strict -verbose -certs approved-agent.jar
~~~

Inspect the output to determine:

- Do the required entries have valid signatures?
- Are there any unsigned entries or entries with mismatched digests?
- Who is the certificate signer?
- Are there certificate warnings regarding validity period, chain, or algorithm policy?
- Did strict verification succeed?

To inspect the certificate used in the JAR:

~~~bash
keytool -printcert -jarfile approved-agent.jar
~~~

Having a valid JAR signature does not automatically mean the signer is trusted by the organization. You must verify the certificate chain up to an accepted trust anchor or cross-check the signer fingerprint against information confirmed through an independent channel.

Release policies should require still-accepted signature and digest algorithms, certificates belonging to the right publishing organization, and no unexpected executable entries added after signing. If an artifact has unsigned entries, there must be a clear reason and policy; do not ignore warnings just to make the verify command return a convenient result.

## 6. Distinguishing digest, signature, and trust

Three concepts are often confused:

| Concept | What does it prove? | What does it NOT prove? |
| --- | --- | --- |
| SHA-256 digest | The file matches a reference file byte-for-byte | Who created the file or whether the code is safe |
| Valid JAR signature | Contents of signed entries match digests in the signature and correspond to a signer | Whether the signer is trusted by the organization or the agent has no dangerous behavior |
| Trust decision | The organization accepts the signer, source, purpose, and risks of the artifact | That the agent has no bugs or cannot be exploited |

Digital signatures assist with publisher authentication and tampering detection. They are not a sandbox, do not inspect business logic, and do not prevent an agent from using privileges the JVM/process already holds.

A malicious agent signed by a valid certificate is still a malicious agent. A trust decision requires combining signer identity with source code review, release history, dependencies, and testing.

## 7. Reviewing the manifest and entry points

Inspect the manifest before loading:

~~~bash
jar tf approved-agent.jar
~~~

To read the manifest, extract this entry alone into a temporary inspection directory:

~~~bash
jar xf approved-agent.jar META-INF/MANIFEST.MF
~~~

Then open META-INF/MANIFEST.MF with an editor or file reader. Run the extraction in a separate inspection directory to avoid overwriting a file of the same name in the workspace. Confirm:

- Premain-Class points to a reviewed class.
- Class and package names match actual entries in the JAR.
- Capabilities Can-Redefine-Classes, Can-Retransform-Classes, and Can-Set-Native-Method-Prefix are enabled only when there is an approved need.
- There are no unexpected manifest attributes altering loading behavior or dependencies.
- There are no unfamiliar classes, scripts, native libraries, or resources outside the release inventory.

Cross-check agent classes and dependencies against the list in the build artifact. Inspect service provider files, logging configs, native libraries, and resources that might be loaded during premain.

Do not assume a signed manifest is sufficient. The manifest only describes entry points and capabilities; you must verify the JAR's signature and inspect its actual contents.

## 8. Evaluating instrumentation permissions

The agent should request only the capabilities it needs:

| Capability | Impact | Review question |
| --- | --- | --- |
| Redefine classes | Allows replacing definitions of already-loaded classes within JVM limits | Is replacing bytecode of running classes really necessary? |
| Retransform classes | Allows re-running transformers on already-loaded classes when runtime supports it | Is it necessary to affect classes loaded before the agent registered? |
| Native method prefix | Supports instrumentation techniques related to native methods | Is there a specific use case tested on the target runtime? |

Cross-check capabilities in the manifest against Instrumentation API calls in the code. If the agent only observes classes when newly loaded, do not request redefine/retransform capabilities unnecessarily.

Do not grant permissions by turning everything on to avoid compatibility errors. Actual capabilities also depend on the JVM; check `isRedefineClassesSupported()`, `isRetransformClassesSupported()`, and `isNativeMethodPrefixSupported()` in the target runtime.

## 9. Reviewing agent source code and behavior

Code review should focus on behaviors that can affect data or JVM stability:

- Reading files, environment variables, system properties, and secrets.
- Sending data over the network or opening connections to external endpoints.
- Creating threads, executors, timers, or shutdown hooks.
- Logging requests, tokens, credentials, or personal data.
- Using reflection, method handles, class loaders, or native libraries.
- Registering transformers and modifying bytecode.
- Loading additional classes/JARs at runtime.
- Handling agentArgs and external configuration.

Trace data paths: what data the agent reads, where it stores it, whom it transmits it to, and for how long. Identify network endpoints, file paths, instrumented classes/packages, and the types of data that can appear in logs.

For transformers, verify that class filters restrict to the right packages, skip the agent's own classes to avoid recursion, handle different class loaders, and avoid slowing down class loading. If the transformer alters bytecode, test the verifier, stack map frames, and JDK compatibility.

Do not rely solely on class names or marketing descriptions. Review actual behavior from the code and real dependencies.

## 10. Reviewing dependencies and supply chain

Agents often pull in dependent libraries. A dependency can execute code during initialization, provide a service provider, or contain vulnerabilities affecting the process.

Before deployment:

1. List direct and transitive dependencies.
2. Lock versions and source repositories.
3. Generate an SBOM in the format used by the organization.
4. Scan for known vulnerabilities and check licenses per policy.
5. Verify dependencies are packaged inside the JAR or supplied via classpath.
6. Check for overlapping packages or classes that could cause shadowing.
7. Evaluate dynamic dependency loading at runtime; prefer pre-packaged and pre-verified artifacts.

An agent JAR may bundle dependencies internally or rely on the application's classpath. Verify the exact way class loaders see dependencies when premain runs. Do not assume JARs nested inside the agent are automatically found by the system class loader.

## 11. Validating configuration and agent arguments

The agentArgs string is passed into premain as configuration data. The agent must parse and validate it against an allowlist:

- Accept only defined mode names and options.
- Limit string length, option count, and value size.
- Validate paths against allowed directories.
- Do not interpret configuration values as arbitrary shell commands or scripts.
- Do not allow unauthorized users to modify agent configuration.
- Do not place passwords, access tokens, or secrets directly on the command line.

Command lines and process arguments can often be observed by administrative tools or users with host privileges. Secrets should be provided via a secret manager or suitable protection mechanism, with least privilege and never written to logs.

If external configuration can enable class transformers, endpoints, file paths, or debug modes, review those values separately. Even a signed and verified agent can still be operated unsafely through insecure configuration.

## 12. Compatibility with the target JDK and application

Test the agent on the exact expected environment combination:

- Exact JDK vendor and version.
- Bytecode version to which the agent and its dependencies are compiled.
- Instrumentation APIs used by the agent.
- Application frameworks, class loaders, and module layout.
- Other agents loaded into the same JVM and their ordering.
- Container, OS, architecture, and resource limits.

Test at least startup, shutdown, normal class loading, high load, initialization errors, redeploy, and rollback scenarios. If the agent uses redefine/retransform, test both already-loaded classes and newly loaded classes.

Do not conclude compatibility merely because the agent compiles successfully. An agent may depend on JVM or framework details that surface only under production workloads.

## 13. Trial runs and measuring impact

Before production, run the agent in a production-like environment with representative data. Compare a baseline without the agent against running with the agent:

| Metric | What to observe |
| --- | --- |
| Startup time | How much startup time increases |
| Class loading | Class loading latency, transformer errors, and count of transformed classes |
| CPU | Overhead when instrumenting methods or processing events |
| Heap and allocation | Memory growth, retained objects, and leak risk |
| Threads | New threads, blocked time, deadlocks, or unshut-down executors |
| Latency/error rate | Impact on p95/p99 and request error rate |
| Logging/network | Log volume, endpoints, and generated traffic |

Set acceptance thresholds before testing. If the agent exceeds CPU, memory, or latency thresholds, find the root cause and tune filters, sampling, or configuration before release.

Do not enable a debug mode that logs full payloads in production just to verify the agent is working. Observational data must be bounded and protected.

## 14. Security boundaries: an agent is not a sandbox

An agent runs inside the JVM and generally shares the same OS privileges as the application process. JAR signatures, manifest capabilities, and the Instrumentation API do not create a security isolation boundary for the agent.

If an agent is untrusted, do not load it into a JVM containing sensitive data. Risk mitigation measures include:

- Allowing only approved and verified agents.
- Running the application under a least-privilege OS user.
- Restricting file system, network egress, secrets, and resource access at the OS/container level.
- Isolating sensitive workloads into separate processes or services when strong boundaries are needed.
- Protecting agent directories and configurations from unauthorized users who could modify them.
- Monitoring artifact and command-line changes at startup.

Do not rely on Security Manager as a sandbox for agents today. This mechanism has been disabled in modern JDKs; privilege scoping for agents must be designed at the process, OS, container, and deployment architecture levels.

## 15. Protecting artifacts and deployment paths

The JVM loads the agent from the path specified on the command line. Anyone with write access to the file at that path can replace the agent for the next startup.

Therefore:

- Place the agent in a deployment directory managed by a release account.
- Do not use temporary directories or directories writable by untrusted users.
- Restrict write permissions; the application runtime account only needs read access to the agent.
- Use absolute paths and explicit versions.
- Do not use wildcards or symlinks that could be changed outside the release process.
- Verify the digest/signature after the artifact is placed in its final location.
- Record version, signer, digest, and release ID in the deployment record.

When updating an agent, deploy the new artifact using an atomic/immutable process appropriate for the platform. Avoid overwriting a JAR currently used by another release process.

## 16. Rollout, rollback, and incident handling

Startup agents are loaded when the JVM starts. Do not design rollback around the assumption that an agent can be safely and generically detached from a running process.

A controlled rollout process:

1. Deploy first in test/staging environments.
2. Approve digest, signer, and configuration.
3. Canary on a small fraction of instances.
4. Monitor startup, latency, CPU, memory, logs, and application errors.
5. Expand rollout when metrics meet thresholds.
6. If an incident occurs, halt rollout, restore the command line without the agent or revert to a previously verified version, and then restart the JVM as planned.

When rolling back, double-check the command line and artifact path to be sure the new JVM no longer loads the faulty agent. Preserve digests, versions, logs, and thread dumps needed for investigation.

If artifact tampering or signer compromise is suspected, halt distribution, revoke related release approvals, and re-verify all instances that received that artifact.

## 17. Pre-deployment checklist

| Check | Passing criterion |
| --- | --- |
| Release source | Has an owner and an approved release |
| Code review | Agent logic and changes since the prior release have been reviewed |
| SHA-256 | Matches the reference digest obtained from a trusted channel |
| JAR signature | Strict verification succeeds per policy; signer and certificate chain verified |
| Manifest | Premain-Class and capabilities match the intended purpose |
| JAR contents | Classes/dependencies/resources match inventory |
| Dependencies | Have versions, SBOM, and vulnerability review results |
| Configuration | AgentArgs and config files are validated and contain no exposed secrets |
| Compatibility | Tested on the exact JDK/OS/frameworks |
| Performance | Overhead is within acceptable thresholds |
| Runtime permissions | User, file access, network, and secrets have least privilege |
| Deployment path | Artifact cannot be replaced by untrusted users |
| Rollback | Previous version and restart/recovery plan are ready |
| Monitoring | Dashboards/logs/alerts exist for required metrics |

If a mandatory criterion is not met, do not deploy the agent to production. Record the approver, evidence, and exception if the organization has a risk acceptance process.

## 18. Common mistakes

| Mistake | Why it is wrong | Resolution |
| --- | --- | --- |
| Checking only file name or version | File contents could be altered | Compare digests and verify signatures |
| Downloading JAR and checksum from the same untrusted source | An attacker can replace both | Obtain digest from an authenticated release channel |
| Treating a valid signature as safe code | Signatures only support provenance/integrity | Review code, dependencies, and behavior |
| Not verifying signer fingerprint | Certificate may not belong to an approved publisher | Cross-check chain/fingerprint via an independent channel |
| Ignoring unsigned entries | JAR may contain content outside signed entries | Inspect all entries and fail per policy |
| Enabling all Instrumentation capabilities | Unnecessarily expands privileges and impact surface | Request only justified capabilities |
| Letting the agent read unnecessary secrets | Amplifies impact if the agent is compromised | Apply least privilege and secret scoping |
| Allowing arbitrary agentArgs configuration | Can lead to unexpected class loading, command execution, or file access | Parse with allowlists and bound inputs |
| Testing only startup | Bugs may appear under load or during shutdown | Test workloads, failures, shutdown, and rollback |
| Using Security Manager as a sandbox | No longer a viable protection boundary in modern JDKs | Isolate at OS/container/process level |
| Assuming an agent can be safely removed while JVM is running | Transformers and state may already have affected classes/process | Roll back via startup configuration and restart |

## 19. Self-check exercises

### Exercise 1: Digest

What does a SHA-256 digest matching a release file prove?

**Answer:** The file under check matches the reference file byte-for-byte. It does not by itself prove who published the file or whether the code is safe.

### Exercise 2: JAR signature

Does a valid JAR signature mean the agent is permitted to run in production?

**Answer:** No. You must verify whether the signer is trusted, the artifact is approved, code/dependencies are reviewed, and runtime tests pass.

### Exercise 3: Premain-Class

Why should Premain-Class in the manifest be inspected before deployment?

**Answer:** The JVM uses this attribute to locate the startup entry point. A wrong class or unexpected manifest can prevent the agent from starting or run unapproved code.

### Exercise 4: Capability

Does an agent that only observes newly loaded classes need to enable Can-Retransform-Classes?

**Answer:** No if there is no retransform use case. Request only capabilities that are truly needed and tested.

### Exercise 5: Signatures and sandboxing

Does a JAR signature prevent an agent from reading application secrets?

**Answer:** No. The agent runs inside the same process and can access data the process has permission to read. Permissions must be restricted at the architecture and OS levels.

### Exercise 6: Dependencies

Why must an agent's transitive dependencies be reviewed?

**Answer:** Dependencies can also execute code, contain vulnerabilities, or introduce additional classes/service providers into the runtime.

### Exercise 7: Rollback

If a startup agent causes failures after the JVM is running, what is the reliable general rollback approach?

**Answer:** Halt rollout, remove or switch back to a verified agent version in the startup configuration, and then restart the JVM as planned.

### Exercise 8: Security boundary

What should be relied upon to isolate an untrusted agent?

**Answer:** Do not load untrusted agents into a sensitive JVM. Use separate processes/services and enforce OS/container, file system, network, and secret permissions.

## 20. Reference documentation

- [Java SE 25 API — Instrumentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.instrument/java/lang/instrument/Instrumentation.html): agent instrumentation privileges and capabilities.
- [Java SE 25 Tools — jarsigner](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jarsigner.html): signing and verifying JARs.
- [Java SE 25 Tools — keytool](https://docs.oracle.com/en/java/javase/25/docs/specs/man/keytool.html): managing and inspecting certificates.
- [JAR File Specification](https://docs.oracle.com/en/java/javase/25/docs/specs/jar/jar.html): JAR structure and manifest.
- [Java SE 25 Tools — java launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): startup option -javaagent.
- [NIST Secure Software Development Framework (SSDF)](https://csrc.nist.gov/Projects/ssdf): practices for protecting software supply chains and development processes.

**Key takeaway:** Only deploy agents with an approved source and publisher, matching digest, verified signature and signer, reviewed contents/manifest/dependencies, passing runtime tests, and a rollback plan. Signatures do not turn an agent into a sandbox: the agent still runs with the JVM process's privileges, so permissions and isolation must be enforced at the OS or architectural level.
