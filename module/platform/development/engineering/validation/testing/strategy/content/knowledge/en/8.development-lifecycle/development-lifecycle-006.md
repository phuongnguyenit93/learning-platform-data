# Choosing When to Evaluate Security, Performance, and Reliability

Security, performance, and reliability must be evaluated throughout the development lifecycle. If checked only right before release, teams may discover issues when architecture and code are already hard to change, test data is no longer representative, or insufficient time remains to fix them. Conversely, evaluating too early without repeating checks after changes does not ensure the current product still meets requirements.

An effective strategy chooses evaluation timing based on risk, product maturity, and the type of evidence needed. Some questions can be answered right during requirements analysis or design; others can only be verified once code, integrated environments, or near-production systems are ready. After release, operational data continues supplying evidence to update assessments.

## 1. Three Quality Attributes Requiring Early Attention

**Security** is the ability to protect the confidentiality, integrity, and availability of information and functionality against unauthorized or intentional actions. Security evaluation must examine assets to protect, threat actors, trust boundaries, access permissions, sensitive data, and how the system detects and responds to incidents.

**Performance efficiency** describes how well the system meets response time, throughput, and resource usage requirements under defined load conditions. Performance evaluation must tie to realistic usage models: concurrent users, request distribution, data volume, peak load windows, and infrastructure limits.

**Reliability** is the ability of the system to perform functions accurately and maintain or restore service under defined conditions, including when failures occur. Reliability evaluation covers availability, fault tolerance, recoverability, data consistency, and stable operation over time.

These three attributes are interconnected. An attack can exhaust resources and degrade performance; high load can increase timeouts and errors; weak security controls can compromise integrity; misconfigured controls or logging can destabilize a service. Therefore, test plans should specify both individual goals and key interactions among them.

## 2. Principles for Choosing Evaluation Timing

Not every evaluation activity needs to wait until the full system runs. Choose timing according to five principles:

1. **Evaluate as soon as enough information exists to answer the question:** security requirements can be reviewed before code exists; load limits can be estimated from usage models and architecture.
2. **Send feedback to where it can be acted upon effectively:** design defects should be caught in design reviews; implementation bugs should be caught in code reviews or CI; integration defects need integrated environments.
3. **Repeat after impactful changes:** past results remain valid only if version, configuration, data, and conditions still match.
4. **Use environments and data representative of the question:** performance tests need target-like load and infrastructure; security tests need appropriate configs, identities, and trust boundaries; recovery tests need to simulate the actual failure types under evaluation.
5. **Combine pre-release and post-release testing:** pre-release testing reduces known risks; production monitoring and incident feedback catch risks test environments cannot fully replicate.

Evaluation timing also depends on impact severity and repair cost. Flows handling personal data, payments, or authentication need earlier and deeper scrutiny than low-risk content pages. Systems with volatile load need a load model established before finalizing architecture.

## 3. Evaluation Across Development Stages

### Requirements and Inception Stage

This is the moment to translate needs into evaluable quality requirements. Product, architecture, development, testing, security, and operations should collaborate to define goals, risks, and acceptance criteria.

**Security:** identify assets, sensitive data, user groups, roles, authentication and authorization requirements, data protection obligations, data flows, and abuse scenarios. Record requirements such as access restrictions, data retention periods, encryption, or auditing where applicable. Clarify disallowed behaviors, not just valid usage flows.

**Performance:** identify critical transaction types, expected normal and peak loads, desired response times, throughput, data sizes, and resource limits. Distinguish end-user requirements from background processing or batch jobs.

**Reliability:** define target availability, acceptable downtime, maximum data loss, recovery time, behavior when dependencies are unavailable, and operational procedures. Targets such as RTO (Recovery Time Objective) and RPO (Recovery Point Objective) must be agreed upon when incident recovery requirements exist.

Outputs should be verifiable non-functional requirements, risk scenarios, and preliminary acceptance criteria. If baseline data is missing, explicitly record assumptions and how initial data will be collected.

### Architecture and Design Stage

At this stage, teams can evaluate many risks before implementation. Architecture reviews and modeling surface structural issues that black-box testing later struggles to pinpoint.

**Security:** perform threat modeling for critical assets, trust boundaries, data flows, and integration points. Examine authentication, authorization, secrets management, encryption, network segmentation, least privilege, and error handling. Verify whether the design creates unauthorized access paths or stores data beyond need.

**Performance:** evaluate potential bottlenecks such as database queries, synchronous service calls, shared locks, queues, file processing, and network communication. Estimate capacity, scalability, caching strategies, and connection limits. Identify assumptions needing verification via prototypes or load experiments.

**Reliability:** examine single points of failure, external dependencies, timeout/retry/circuit breaker strategies, idempotency, queues, backups, failover, and recovery. Define which data must remain consistent and which states require reconciliation when a step fails.

Design reviews should produce decisions and owned actions. If an assumption about load, providers, or recovery mechanisms lacks evidence, add it to the verification list for the next stage.

### Implementation and Code Review Stage

Once code is written, teams can check frequently at low cost using reviews, static analysis, and automated testing.

**Security:** run risk-based code reviews; use SAST to find common code weakness patterns; scan libraries and dependencies (SCA); detect secrets committed to repositories; check secure configurations and permissions. Tools can produce false positives or miss issues, so critical findings must be verified.

**Performance:** use profiling, component benchmarks, or microbenchmarks for code risking high CPU, memory, or I/O usage. Inspect queries, algorithms, memory allocation, and large-data processing. Microbenchmarks compare isolated code under controlled conditions; they do not replace full-system load testing.

**Reliability:** write unit tests for error handling, state transitions, timeouts, retries, safe idempotency, and data invariants. Code reviews must check resource cleanup, transactions, exception handling, concurrency, and error exit paths.

These checks should integrate into commit or pull request workflows where suitable for early detection. Establish rules for handling critical alerts and documenting accepted exceptions.

### Integration and System Testing Stage

When components connect, many assumptions can only be checked via real interactions or near-realistic simulation. This stage is vital for assessing risks at boundaries across services, databases, queues, and providers.

**Security:** test API authentication and authorization, inter-service access controls, TLS configurations, token handling, CORS if web UIs exist, session management, and sensitive data flows. DAST can test running applications; scoped API security testing and penetration testing evaluate critical attack paths.

**Performance:** run load tests with representative request patterns, data, configurations, and concurrent users. Measure percentile response times, throughput, error rates, and CPU, memory, network, and database connection usage. Check dependencies and pinpoint bottlenecks.

**Reliability:** simulate timeouts, dropped connections, dependency failures, queue backlogs, process stops, restarts, and partial failures. Verify the system preserves data invariants, responds appropriately, retries with bounds, and recovers. Integration tests must validate interactions that mocks cannot prove.

At this stage, explicitly record which components are real versus mocked, service versions, configurations, and environment limits. A passing sandbox test does not automatically prove identical production behavior.

### Pre-Release and Operational Readiness Stage

Before release, the team consolidates evidence and checks the configuration of the version to be deployed. Never rely solely on test results while ignoring differences between test and production environments.

**Security:** review deployment configurations, permissions, secrets, certificates, network rules, logging, and open alerts. Conduct penetration testing or independent assessments for high-risk systems, broad scopes, or major changes. Confirm critical vulnerabilities are resolved or have properly authorized risk-acceptance decisions.

**Performance:** verify load, endurance, and scalability test results under near-production configurations. Check capacity, resource limits, autoscaling, caches, connections, and peak-load handling. Set alert thresholds and prepare plans for threshold breaches.

**Reliability:** rehearse failover, backup restoration, data recovery, rollback, and incident response procedures where appropriate. Verify health checks, readiness, liveness, monitoring, alerts, runbooks, and on-call operational access. Ensure operators know how to recognize and handle inconsistent states.

Release decisions must reflect remaining risks, available evidence, untested scope, and detection/recovery capability. If a critical test was blocked, reports must explicitly mark it as an evidence gap.

### Deployment and Operations Stage

Some risks only emerge at real-world scale, data volumes, or user behavior. Post-release, evaluation continues via monitoring, alerts, feedback, and incident response workflows.

**Security:** monitor alerts, anomalous access patterns, newly disclosed dependency vulnerabilities, certificate status, and data-related events. Maintain patching processes, configuration management, periodic permission reviews, and incident response. Do not log sensitive data unnecessarily.

**Performance:** track latency, throughput, error rates, resource utilization, and business-flow metrics. Compare actual traffic against modeled expectations, spot growth trends, and adjust capacity before overload occurs.

**Reliability:** track SLIs (Service Level Indicators) and SLOs (Service Level Objectives), errors, downtime, latency, queue depth, and recovery outcomes. Analyze incidents, run periodic recovery drills, and verify backups genuinely restore. Use incident lessons to update risks and regression tests.

Production monitoring adds evidence alongside pre-release testing; it does not replace controlled testing. When failure or load experiments in production are needed, ensure clear scope, limits, monitoring, stop controls, and operational coordination.

## 4. Evaluation Timing Matrix by Attribute

The table below suggests activities typically suited to each stage. Depth and frequency should be tuned to product architecture, risks, and requirements.

| Stage | Security | Performance | Reliability |
|---|---|---|---|
| Requirements | Data classification, authn/authz requirements, abuse scenarios, and protection obligations | Load models, response times, throughput, and resource limits | Availability targets, RTO/RPO, recovery needs, and critical dependencies |
| Architecture and design | Threat modeling, trust-boundary and data-flow reviews | Bottleneck analysis, capacity, and scalability planning | Single-point-of-failure analysis, timeouts, retries, backups, and failover |
| Implementation and code review | Security reviews, SAST, SCA, secret and config scanning | Profiling, component benchmarks, query and algorithm reviews | Unit tests for errors, states, transactions, and resources |
| Integration and system | API testing, DAST, authn/authz checks, and scoped penetration testing | Load, stress, spike, soak testing, and resource analysis | Simulating dependency failures, restarts, retries, recovery, and consistency |
| Pre-release | Reviewing configs, open vulnerabilities, permissions, and secrets | Confirming capacity, performance thresholds, and autoscaling | Rehearsing failover, backup/restore, rollback, and runbooks |
| Operations | Event monitoring, patching, access reviews, and incident response | Monitoring SLIs, load trends, and real-world latency | Monitoring SLOs, incidents, alerts, and verifying recovery capability |

The matrix does not mean every project must execute every activity at every stage. It helps teams check whether any attribute is only examined too late or lacks an owner.

## 5. Choosing the Right Test Type for the Right Moment

Evaluation timing should match the question to answer and the kind of evidence obtainable.

### Security

- **Requirements review and threat modeling:** suitable once requirements, data flows, and architecture are clear enough to identify assets, actors, and trust boundaries.
- **Code review, SAST, SCA, and secret scanning:** performed continuously as code or dependencies change; catches issues detectable from code and configuration early.
- **API security testing and DAST:** performed when services or apps can run in a test environment with defined configuration.
- **Penetration testing:** scheduled based on risk, architectural changes, attack surface, and compliance requirements; may require independent assessment before major releases or periodically.
- **Vulnerability monitoring and management:** sustained post-release because threats, libraries, and configurations continue evolving.

### Performance

- **Estimation and load modeling:** done during requirements definition and architecture design to avoid selecting solutions unable to meet demand.
- **Benchmarking and profiling:** used during development to measure cost of specific algorithms, queries, or components.
- **Load testing:** executed once the system is integrated enough to generate representative flows in a measurable environment.
- **Stress testing:** pushes load beyond expected levels to find limits and observe degradation or recovery behavior.
- **Spike testing:** applies sudden load shifts to evaluate responses to traffic surges or drops.
- **Soak (endurance) testing:** sustains load over extended periods to uncover memory leaks, resource exhaustion, rising latency, or degradation over time.
- **Production monitoring:** verifies whether modeled loads and assumed thresholds match real behavior.

### Reliability

- **Design and failure-mode analysis:** performed pre-implementation to identify failure points and impacts.
- **Component- and integration-level failure testing:** run when timeouts, dependency errors, transaction failures, or invalid states can be simulated.
- **Recovery and failover testing:** run when infrastructure, configs, and recovery procedures are sufficiently representative.
- **Backup/restore and disaster recovery testing:** rehearsed before major releases and repeated on schedule to confirm procedures still work.
- **Fault-injection or chaos engineering:** conducted only with clear hypotheses, blast-radius limits, monitoring, and kill-switches; expand scope gradually as operational capability matures.
- **SLI/SLO and incident tracking:** continuous in operations to detect trends and update assumptions.

## 6. Example: Choosing Evaluation Timing for a Payment System

Suppose a team develops a new online payment system. It processes user information, calls payment providers, and must serve traffic spikes at certain times.

At the requirements stage, the team mandates that card data must not be stored without approved need and controls; access must be role-restricted; p95 latency of the payment initiation API must meet agreed thresholds at expected load; and transactions must be reconcilable after timeouts.

During architecture review, the team diagrams data flows and trust boundaries, reviews secret storage, sets connection limits to providers, and designs idempotency and retry strategies. It also estimates peak load and spots potential bottlenecks in the database or payment gateway.

During development, CI runs SAST, SCA, secret scans, and unit tests for authorization rules, pricing calculations, transaction states, and error handling. Component benchmarks guide optimization of expensive calculations or queries.

At integration, the team runs API tests and DAST in a test environment, provider contract tests, load tests with representative data, and simulations of timeouts, duplicate requests, connection drops, and service restarts. Results are evaluated against established security, performance, and reliability criteria.

Before release, the team reviews production configs and permissions, verifies critical vulnerabilities, checks capacity, rehearses backup/restore, and verifies rollback steps. If the provider's sandbox cannot simulate production load or certain behaviors, that gap is logged alongside monitoring controls and response plans.

After release, the team tracks security events, latency, timeout rates, unreconciled transactions, and SLOs. If real traffic exceeds models or undetermined transaction states appear, the team updates risk assessments and adds tests for the next release.

This example shows each stage contributes a distinct type of evidence. Design reviews cannot confirm actual response times; load tests cannot prove resilience against all attacks; one successful backup test does not replace periodic recovery verification.

## 7. Re-Evaluating Upon Changes or New Signals

Teams must re-evaluate security, performance, or reliability whenever changes affect initial assumptions. Common triggers include:

- Adding new sensitive data types, authentication flows, user roles, or API surfaces.
- Changing architecture, service boundaries, protocols, libraries, platform versions, or providers.
- Changing algorithms, queries, caches, data structures, or concurrency flows.
- Projected traffic growth, market expansion, new devices, or shifting usage patterns.
- Changing network configs, permissions, certificates, infrastructure, deployment regions, or autoscaling settings.
- Discovering new vulnerabilities, security advisories, severe bugs, or production incidents.
- Blocked, unstable, or non-representative test results relative to target environments.
- Changing service objectives, customer commitments, regulations, or recovery requirements.

When changes occur, determine which prior evidence stays valid, which tests must re-run, and which new risks emerge. Re-running the entire test suite is unnecessary when impact is well analyzed; base regression scope on dependencies and risk.

## 8. Defining Criteria and Evaluation Conditions

For results to inform decisions, each activity needs agreed goals, conditions, and criteria before execution.

| Attribute | Conditions to Define | Example Criteria or Evidence |
|---|---|---|
| Security | Assets, roles, test scope, environment, version, finding triage rules | No unresolved critical findings within assessed scope; exceptions have owners and approvals |
| Performance | Load model, data, duration, config, measurement points, percentiles, resources | p95 below threshold at specified load, error rate within limit, and adequate resource headroom |
| Reliability | Simulated failure types, initial state, data, recovery plan, observation window | Service recovers within RTO, data loss stays within RPO, and transaction states remain reconcilable |

Sample criteria are not universal thresholds across all systems. Specific targets must come from requirements, risks, baselines, service commitments, and operational capacity.

For security tests, "no findings" only holds meaning within the tools and techniques used; inspect scan scope, manual verification, and excluded areas. For performance tests, report both load conditions and error rates rather than response times alone. For reliability, verify recovery outcomes and data integrity, not merely service uptime restoration.

## 9. Coordinating Responsibilities and Feedback Loops

Quality evaluation is a shared responsibility. Roles vary across organizations, yet it must be clear who defines requirements, who runs evaluations, who fixes findings, and who accepts risks.

- **Product owner and business:** define needs, impact severity, and quality priorities.
- **Architects and developers:** design controls, build testability, and fix issues in code or architecture.
- **Test engineers:** design strategies, choose techniques, run tests, preserve evidence, and report limitations.
- **Security specialists:** support threat modeling, weakness assessments, specialized testing, and remediation guidance.
- **Operations / SRE:** define reliability targets, monitoring, capacity, incident response, and recovery.
- **Release or risk authorities:** review evidence and make decisions per organizational policy.

Findings must turn into trackable actions: issue description, impact scope, severity, evidence, owner, due date, and re-verification criteria. After fixing, run targeted confirmation and regression tests; update risk assessments if outcomes alter prior assumptions.

## 10. Common Pitfalls When Choosing Timing

- **Waiting until project end to evaluate:** architectural or requirement issues may already be costly to fix.
- **Relying solely on automated tools:** tools catch specific classes of issues but do not replace reviews, threat modeling, result analysis, and context-aware testing.
- **Evaluating once and considering it done:** changes in code, data, load, dependencies, and config can invalidate old evidence.
- **Using non-representative environments:** developer-machine performance numbers or tiny-dataset recovery tests may not reflect production.
- **Measuring only averages:** can hide very slow request groups or errors concentrated in a single flow.
- **Checking only whether the service stays up:** reliability also encompasses correctness, data integrity, and recoverability.
- **Evaluating security via vulnerability scans alone:** must also examine permissions, data flows, configurations, business logic, and abuse cases.
- **Running uncontrolled fault or load tests in production:** can harm users and data; require clear hypotheses, scope, monitoring, and stop mechanisms.
- **Omitting limitations:** reports failing to disclose mocks, sandboxes, data, configs, or skipped scopes mislead readers into overestimating evidence.

## 11. Evaluation Scheduling Checklist

Before locking a plan for a release, the team can review:

- [ ] Security, performance, and reliability requirements are defined with verifiable criteria.
- [ ] Major risks are reviewed starting at requirements and design stages.
- [ ] Appropriate code reviews, static analysis, and component checks occur during development.
- [ ] Integration and system test plans exist using representative data, configs, and dependencies.
- [ ] Load models and performance criteria are agreed upon before executing tests.
- [ ] Critical failure, recovery, backup/restore, and failover scenarios are tested.
- [ ] Security configs, permissions, secrets, and open vulnerabilities are reviewed pre-release.
- [ ] Post-release monitoring, alerts, SLIs/SLOs, runbooks, and owners are in place.
- [ ] Significant changes have triggers for re-evaluation and regression testing.
- [ ] Reports clearly document evidence, versions, environments, scope, limitations, and remaining risks.

## 12. Key Takeaways

- Security, performance, and reliability require evaluation across the entire lifecycle, from requirements through operations.
- Early evaluation catches requirement and design risks; code, integration, and system tests provide implementation evidence; production monitoring provides real-world data.
- Select timing based on the question to answer, risk level, system maturity, and environmental representativeness.
- Re-evaluate whenever code, architecture, dependencies, data, load, or configs change, or when new incidents and vulnerabilities emerge.
- No single tool or test run proves a system is unconditionally secure, fast, and reliable under all conditions.
- Conclusions must state scope, conditions, evidence, limitations, and remaining risks to support release and operational decisions.

## Self-Check Questions

1. Why must security, performance, and reliability requirements be examined before starting source code implementation?
2. Give an example of a security risk detectable during architecture review and one that can only be tested while the application is running.
3. Distinguish load, stress, spike, and soak testing. Which question does each answer and when should each run?
4. Why is one successful backup test insufficient to confirm long-term recovery capability?
5. How does a provider API change affect evaluation plans for security, performance, and reliability?
6. Design an evaluation schedule for a new feature across requirements, design, implementation, integration, pre-release, and operations.
7. When an environment blocks an essential test, how should reports and release decisions reflect that limitation?
