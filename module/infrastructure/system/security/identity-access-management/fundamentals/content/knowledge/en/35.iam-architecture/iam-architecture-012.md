# IdP Availability

## 1. What does it mean for an IdP to be available?

An **Identity Provider — IdP** is the component providing authentication and identity information to applications according to the chosen federation architecture. When an IdP fails, users may be unable to sign in, applications may fail to exchange codes for tokens, or sessions may fail to renew.

**IdP availability** is the ability to complete required identity functions within defined time limits and conditions. An endpoint returning HTTP success is insufficient to prove the login journey is working.

For example, the login page loads yet the directory does not respond. Or the user completes MFA yet the token service cannot issue a result. From the application's perspective, both are login failures even though basic health checks stay green.

Therefore, ask specifically: which function is being measured, who uses it, in which region, and within what duration must the transaction finish?

## 2. Separating capabilities instead of a single "IdP up" label

IdP functions have different dependencies and impacts:

| Function | Impact when unavailable | What to monitor |
|---|---|---|
| Login initiation | Users cannot enter the authentication flow | Endpoints, routing, client configs, and transactions |
| Identity verification | Cannot verify credentials | Directory, account store, verifiers |
| MFA or step-up | Cannot complete required assurance level | Adapters, providers, challenge state |
| Token issuance | Applications do not receive info needed to proceed | Token service, signing keys, transaction store |
| Renewal | App sessions may stop when new tokens are needed | Refresh flow and related state |
| Metadata and verification keys | New or cache-missing components cannot establish trust | Metadata and public key distribution endpoints |
| Online status checks | APIs relying on this check may be unable to decide access | Endpoints, caches, and freshness policies |
| Logout or revocation | Access state changes do not finish | Session store, notification channels, recipients |
| Account admin and provisioning | Account or permission changes lag | Control plane, queues, synchronization |

Not every IdP implements all functions in the table. The table helps identify separate contracts rather than collapsing all components into one generic availability metric.

An admin UI outage does not necessarily invalidate already-issued tokens. Conversely, a broken token-signing service can block new logins while administration still works. This separation helps bound real impact.

## 3. Dependencies of an authentication journey

An illustrative processing path might include:

```mermaid
flowchart LR
    U[Users and applications] --> N[DNS and ingress]
    N --> I[IdP]
    I --> D[Directory or account store]
    I --> S[Transaction and session store]
    I --> M[MFA component]
    I --> K[Signing key service]
    I --> T[Token issuance]
```

This is a responsibility diagram, not a requirement that every node be a separate service. Notice that adding IdP process replicas does not automatically make shared dependencies more highly available.

If every instance shares a single database without proper recovery plans, the database can still disrupt the entire flow. Similarly, a shared session store, DNS system, expired certificate, or MFA service can cause impact beyond individual instances.

Dependencies do not always participate in every transaction. A flow with still-valid MFA evidence might not issue a new challenge; an API verifying tokens locally might not call the IdP on every request. Map per execution path rather than assuming every request shares the same dependency chain.

## 4. New sign-in differs from access with existing sessions

An unavailable IdP does not mean all business requests fail immediately. Impact depends on how applications maintain sessions and verify permissions.

| Condition | What can happen | Boundaries to preserve |
|---|---|---|
| New login needs IdP | Users cannot start or complete the transaction | Do not skip auth to let users into the app |
| App session remains valid | App can keep serving per session design | Still check expiration and session conditions |
| Self-contained token verified at API | API can use existing verification keys if still appropriate | Still check signature, issuer, audience, lifetime, and related policy |
| API requires online status | Requests may fail when status cannot be queried | Handle per defined freshness and error contract |
| New refresh or step-up needed | Transactions may be blocked upon hitting that point | Do not arbitrarily extend lifetime or lower assurance level |

A token whose signature verifies might not satisfy all current policies, especially when needing to know revoked permissions or latest account status. Continuity of service and permission revocation requirements must be designed together.

Do not accept expired tokens just because the IdP is failing. Do not treat inability to call the IdP as a reason to skip audience checks or authentication assurance levels.

## 5. Defining SLIs and SLOs by transaction

An **SLI** is a measurement of actual service level. An **SLO** is the agreed target for a specific scope and measurement window.

For a token issuance flow, a technical SLI could be defined as:

```text
In-deadline valid processing rate
  = number of in-scope transactions handled per contract within deadline
    / total number of observed in-scope transactions
```

Define beforehand which transactions belong in the denominator and which outcomes count as contract-compliant. For example, a proper rejection response due to invalid credentials can be a normally handled technical outcome, yet is not a successful user login.

Therefore, separate perspectives:

- Technical handling ability of an endpoint or flow.
- Login success ability for transactions meeting defined valid conditions.
- Completion latency and timeout rate.
- Ratio of expected denials versus dependency or system errors.

Do not replace every system error with a denial response and claim that improves availability. Classification must reflect root cause and behavioral correctness, not merely HTTP status codes.

### Request-based error budget example

Suppose an illustrative SLO requires 99.9% of 100,000 eligible transactions to process properly within deadline. The failing-transaction budget is:

```text
100,000 × (1 − 0.999) = 100 transactions
```

This is a transaction-count budget, not automatically equivalent to a number of downtime minutes. A brief outage during peak hours can consume more request budget than a longer outage during low traffic.

Real SLO levels must be based on impact and architectural capability; numbers in this example are not universal targets for every IdP.

## 6. Measuring from outside and from each dependency

Process health checks reveal part of the state. To know whether a journey works, also observe from the application's viewpoint or a controlled test transaction.

A synthetic check can use a dedicated test account with least privilege and managed required data to run through appropriate authentication steps. It should not use admin accounts or real employee accounts for periodic probes.

Know what the check covers. A probe that merely opens the login page does not prove directory, MFA, and token issuance all work. Conversely, an automated probe skipping human interactions cannot fully represent real user experience either.

Combining these sources aids correlation:

| Observation source | Value provided |
|---|---|
| Synthetic transactions | Detects failures along a specific login path from outside |
| Application telemetry | Sees callback failures, token exchange failures, and session impact |
| IdP metrics | Traffic, latency, errors, and queues per flow |
| Dependency metrics | Directory, database, MFA, session store, key service |
| Bounded logs and traces | Connects steps to pinpoint where failure occurred |

All observability data must avoid recording passwords, tokens, session cookies, or OTP codes. Correlation IDs and controlled outcome codes are generally more useful than logging raw requests to investigate availability.

## 7. Instance availability and state correctness

Multiple instances reduce single-process failure impact and support load balancing. However, IAM flows also carry state that must be shared or routed properly:

- In-progress login transactions and callback correlation data.
- MFA challenges and consumed results.
- Authorization codes or single-use values per implementation mechanism.
- Sessions, refresh tokens, and related revocation states.
- Client configs, policies, and key versions.

If a request starts on instance A yet the callback arrives at B, B needs sufficient valid state to proceed. Relying on state solely in A's memory can break logins when A goes down.

Sticky sessions can help some designs yet do not replace state recovery when the pinned instance dies. Also test losing an instance mid-transaction.

State synchronization must preserve security invariants too. A single-use value must not become reusable because two instances or two regions process concurrently without proper coordination. Adding replicas while weakening replay checks is not genuine availability improvement.

## 8. Multi-region, RTO, and RPO

Multi-region deployments reduce single-region outage impact, yet complicate managing state, keys, and configuration. Active-active should not be treated as automatically superior for every flow.

| Model | Advantage | What must be designed |
|---|---|---|
| Multiple instances in one fault scope | Replaces processes and balances load | Shared dependencies and whole-scope outages |
| Primary and standby region | Relatively clear failover flow | Standby capacity, data, and cutover time |
| Multi-region active serving | Distributes traffic and lowers single-region reliance | Consistency, transaction routing, single-use state, and key access |

**RTO** describes the target time to restore function within a defined scope. **RPO** describes the target bound of data that might not be recovered at a recovery point. Set them per state type, not a single number for the whole system.

For example, losing a few minor config changes versus resurrecting a just-revoked permission have different consequences. Recovered data involving locked accounts, revoked tokens, or admin privileges must be reconciled per the system's security policy.

Failover plans must preserve the exact issuer, client configuration, allowed endpoints, and protocol checks applications rely on. Do not switch to any surviving IdP if applications have not established proper trust relationships with it.

If data residency constraints apply, standby regions must also lie within approved scopes. Failover is not just switching network addresses; it can alter where profiles, sessions, and logs are processed.

## 9. Signing keys and verification when the IdP is unresponsive

Applications verifying self-contained tokens need valid verification keys from trusted sources. Caching known keys reduces reliance on fetching keys per request, yet cache mechanisms must uphold lifetimes and trust policies.

Upon receiving a token with an unknown key, applications must not skip signature checks to keep serving. Key updates must follow configured, controlled sources; never let arbitrary data in a token dictate where to fetch keys.

Avoid letting every request with an unfamiliar key ID trigger unbounded independent fetches. Coalescing refresh requests, rate limits, and proper caching protect key distribution paths from unnecessary load while still handling valid rotations.

With planned rotations, timing of publishing new keys, starting signing, and retaining old verification keys must align with token lifetimes and recipients' caches. How long to retain old keys is a scoped decision, not indefinite retention.

Key compromise incidents differ from normal rotations: remediation plans may require changing trust and invalidating affected tokens. Do not use availability goals to justify continuing to trust a key removed under incident policy.

## 10. Timeouts, retries, and overload control

When the IdP slows down, clients may retry, adding load onto an already overloaded component. If many applications retry simultaneously, an outage can persist even after the initial cause subsides.

Design needs to coordinate:

- Timeouts aligned with transaction time budgets.
- Bounded retry counts and proper backoff, avoiding synchronized retry storms.
- Recognizing which errors are retryable per the operation's contract.
- Concurrency limits, connection pools, and queues.
- Protecting critical functions from being starved by one traffic class.

Do not automatically retry every authentication failure. Wrong credentials or policy denials generally require different handling from transient connection errors. Retries must also not bypass anti-abuse rate limits.

Operations carrying single-use state or whose server-side effect completed while the response was lost need special handling. Clients cannot assume every retry is a safe new operation. Respect protocol semantics and implementation deduplication mechanisms.

Circuit breakers can stop piling traffic onto failing dependencies. They do not produce valid authentication results; when open, flows must return errors or use pre-designed fallbacks with explicit limits.

## 11. Controlled degradation and boundaries that must not be skipped

Some functions can continue using state still valid under policy. For example, applications keep serving existing sessions; APIs keep checking valid tokens with known keys; low-urgency admin changes queue for later processing.

Such behaviors differ from opening access when a dependency is unavailable.

| Designable fallback option | Boundaries to uphold |
|---|---|
| Continue existing sessions | Do not auto-extend lifetimes or drop mandatory checks |
| Reuse still-appropriate MFA evidence | Only under defined policy conditions; never silently turn off MFA |
| Use cached policies or data | Preserve staleness limits and permitted action scope |
| Queue provisioning tasks | Track progress, reconcile, and do not report done prematurely |
| Approved emergency access | Explicit identity, permissions, duration, and audit |

Never create a weaker "backup login" path anyone can trigger when the IdP fails. Emergency accounts, if any, must be managed as special privileges with dedicated controls and verification plans.

Account recovery and authenticator reset flows must also be included in incident models. They must not become automatic ways to downgrade verification requirements when MFA components have trouble.

## 12. Rehearsing recovery along realistic journeys

Recovery capability must be verified with scoped scenarios under safe conditions. Simply restarting a process successfully does not prove IAM transactions recovered properly.

| Verification scenario | What to observe |
|---|---|
| Lose an instance mid-login | Does callback resume cleanly or terminate explicitly? |
| Directory slow or failing | Are timeouts bounded, causes classified, and excess retries avoided? |
| MFA fails to issue challenge | Are assurance requirements upheld and user impact visible? |
| Key service unavailable | How are new token issuance and existing token verification affected differently? |
| Fail over to standby region | Are client configs, state, and permission data appropriately consistent? |
| Restore snapshot | Are previously disabled permissions or accounts prevented from reappearing? |
| Sudden login traffic spike | Are queues, pools, and dependencies protected? |
| Observability path lost | Is missing telemetry distinguished from a healthy IdP? |

After rehearsals, record time to detect, time to restore function, affected transactions, and verified security invariants. Results serve as evidence for the tested scope, not a guarantee every future scenario is covered.

## 13. Common misconceptions

| Misconception | More accurate understanding |
|---|---|
| Having multiple instances means HA | Dependencies, state, and failure scopes still need design |
| Green health endpoint means login works | Actual authentication and result-issuance paths must be checked |
| IdP failure means all old tokens must be dropped | Impact depends on verification method and remaining validity |
| IdP failure allows accepting expired tokens | Outages do not alter authentication contracts |
| More retries recover faster | Retries can amplify load and break operation semantics |
| Restoring database finishes recovery | Sessions, keys, configs, and related permission changes must be reconciled |

IdP availability must be evaluated at the level of functions users and applications actually consume. A good design clarifies impact per flow, minimizes unnecessary dependencies, and recovers verifiably while preserving authentication and authorization conditions required by those flows.
