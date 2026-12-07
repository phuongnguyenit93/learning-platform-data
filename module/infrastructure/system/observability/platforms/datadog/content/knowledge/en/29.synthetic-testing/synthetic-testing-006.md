# Choosing managed locations or private locations

A Synthetic test only reflects what is observed from where it executes. The same URL may be reachable on the corporate network yet fail over the internet; an API that is fast from the same VPC may still be slow for users in another region. Choosing a location means choosing the network path and evidence scope of the measurement.

Datadog supports running checks such as HTTP and browser tests from managed locations or private locations. Managed locations provide execution points managed by Datadog; private locations use workers deployed by you in an appropriate network/location. [HTTP test locations](https://docs.datadoghq.com/synthetics/api_tests/http_tests/), [Private locations](https://docs.datadoghq.com/synthetics/platform/private_locations/).

This lesson guides how to decide which type to use, when to combine both, and what to verify so results are useful for operations.

## 1. Distinguish site, location, and target

Three concepts are easily confused:

| Concept | What it determines | Illustrative example |
|---|---|---|
| Datadog site | The Datadog account and endpoints the configuration uses | The site the organization logs into |
| Execution location | Where the worker executes the request or browser journey | A managed region or a private runner in the corporate network |
| Test target | The system and URL the test accesses | Public website, internal API, staging page |

The `site` setting of a private worker tells it where to fetch test configurations and send results. It is not a region choice for the target and does not replace placing the worker in the right network. [Private location site configuration](https://docs.datadoghq.com/synthetics/platform/private_locations/configuration/#datadog-site-configuration).

Selecting a Datadog site does not automatically prove tests run close to users. Conversely, changing the execution location does not mean switching the organization's site. When documenting a measurement, record site/account, location, and target separately.

Region names alone also do not fully describe the experience. DNS resolvers, NAT, proxies, CDN/WAF, routing, and browser devices can create differences even when two checks are in the same city or geographic area.

## 2. Compare by responsibility and perspective

| Criterion | Managed location | Private location |
|---|---|---|
| Execution venue | Execution points provided by Datadog | Workers in an environment you choose and operate |
| Typical fit | Public websites/APIs from user regions | Internal endpoints or custom network perspectives |
| Path to target | Depends on reachability from managed points | Depends on worker routing, DNS, proxy, and policies |
| Compute operations | Datadog manages the managed execution platform | You manage runtime, resources, versions, and availability |
| Network environment control | Per test and managed location capabilities | Can be intentionally placed in subnets, offices, or internal environments |
| Investigating missing/slow results | Check test, location, and related service telemetry | Also check dead workers, lack of capacity, or inability to reach Datadog |
| Evidence value | Perspective from the selected managed point | Perspective from the actual network of the selected worker |

This table is a decision framework. Neither location type is universally faster, more accurate, or cheaper for every system.

A public target may still need a private location—for instance, to know whether employees in an office can reach a public SaaS app through a corporate proxy. Conversely, a public target with source IP access controls may fit a managed location if the access path and target policy allow it.

For a public e-commerce site, adding a private test close to the backend helps distinguish application incidents from public edge issues. Two checks add complementary perspectives; a private pass does not replace verifying the public customer flow.

## 3. Gather requirements before choosing

Record at least the following details:

```text
Operational question to answer:
URLs/protocols and all hosts the journey depends on:
Users/network groups/geographic regions to represent:
Public DNS or private/split-horizon DNS:
Routing, VPN, peering, NAT, and proxies involved:
Authentication, SSO/IdP, and certificates:
Test type: API, multistep API, or browser:
Test data and artifacts that may be generated:
Frequency, duration, retries, and CI/on-demand bursts:
Application owner and test-runner owner:
```

For browser tests, do not check only the Starting URL. A page may load HTML yet fail because JavaScript, APIs, images, CDN, or IdP are unreachable from that location. A passing HTTP health check does not prove all hosts in the journey are reachable.

If the requirement is simply "is the internal API alive?", a short API test may suffice. If the requirement is "can employees log in via corporate SSO and download reports?", inspect the full journey and all dependencies within the same network context.

### Initial decision flow

```mermaid
flowchart TD
    Q[Operational question and target] --> R{Are target and dependencies reachable from managed locations?}
    R -->|No| P[Evaluate private location with suitable network path]
    R -->|Yes| V{Need perspective from private network or custom site?}
    V -->|No| M[Prefer managed location matching user region]
    V -->|Yes| C[Use private location for that perspective]
    P --> O[Check owner, egress, data, and capacity]
    C --> O
    M --> B{Need to compare inside and outside network?}
    O --> B
    B -->|Yes| D[Combine both sides with clearly documented scope]
    B -->|No| T[Run baseline and verify evidence]
    D --> T
```

This is a design process, not an automatic location-selection algorithm in Datadog. If no owner or network path exists yet for a private worker, record that as a prerequisite to solve; do not assume creating a location in the UI is enough to run tests.

## 4. When to prefer managed locations

Managed locations are a convenient starting point when the target is public and the question concerns availability or journeys from user regions. Pick locations relevant to product traffic and risk; check the actual list in your active Datadog site instead of copying a static list of regions into long-term procedures.

For example, a website serving mostly Southeast Asian users can start with a location matching that region, then add another region for comparison. Decisions to add locations should answer a new question, not merely put more lines on a dashboard chart.

### Source IP allowlisting differs from routing

Datadog publishes Synthetic IP ranges by managed location to help identify traffic. When a target requires a source allowlist, obtain the current ranges for the exact site/location and establish a process to update them; never copy a single IP seen in one run and treat it as the complete list. [Identify Synthetic bots](https://docs.datadoghq.com/synthetics/guide/identify_synthetics_bots/#ip-addresses).

Adding a source IP to an allowlist does not create a route to a private address with no network path. First confirm the target is reachable from managed runners, then handle access control at the firewall/WAF/application.

Also distinguish source IP ranges of managed Synthetic traffic from endpoints private workers use to send data to Datadog. The IP ranges doc separates `synthetics` and `synthetics-private-locations`; mixing up the two groups can prevent firewall rules from solving the right flow. [Datadog IP ranges](https://docs.datadoghq.com/api/latest/ip-ranges/list-ip-ranges/).

### Managed perspective does not represent every user network

Managed regions give consistent measurements from those points, but do not replace RUM across real ISPs, devices, and access networks. If Synthetic passes while RUM shows a user cohort is slow, investigate that network/device cohort rather than dismissing reports because tests are green.

If a WAF rule lets Synthetic follow a special bypass path, document this difference. The measurement still holds value within its known scope, but must not be interpreted as proof that every rule applied to real users works.

## 5. When to pick a private location and where to place workers

A private location uses workers deployed in an environment you manage, such as containers, Kubernetes, or Windows services per platform guides. Once the worker is running and the location is assigned to a test, it executes assigned tests. [Private location setup](https://docs.datadoghq.com/synthetics/platform/private_locations/).

Place workers according to the path to measure:

| Worker placement | Question it can answer |
|---|---|
| Inside the application subnet | Does the service function from that network zone? |
| On an office network behind a proxy | Can employees traverse proxy/DNS/SSO to reach the app? |
| In a preproduction network | Can release candidates be verified before public exposure? |
| In another connected region/cloud | How is the access path between those regions/networks? |

Do not place all private workers in the same failure domain as the service and expect signals when the whole cluster goes down. If a cluster hosting both the app and workers suffers an outage, results may go missing instead of reporting a clear HTTP failure. Separate observation perspectives and monitoring sources per availability goals.

A private location is a logical object; one or more workers can serve it. Two workers sharing one location ID improve that location's capacity/availability, but do not create two independent execution locations for evaluating a "two locations failed" rule. Design location count and worker count as separate decisions.

## 6. Private workers have two connectivity paths to verify

```mermaid
flowchart LR
    D[Datadog of the right site] <-->|Worker fetches config and sends results over HTTPS| W[Private worker]
    W -->|Requests or browser journey| A[Application under test]
    W --> N[Runtime DNS, proxy, and routing]
    A -.-> X[API, IdP, CDN, and journey dependencies]
```

The path to Datadog and the path to the target serve two different purposes. A worker might open the app yet fail to submit results; it might also report healthy to Datadog yet fail to resolve the app's internal hostname.

A private location is not an offline mode completely disconnected from Datadog. The worker must communicate to pull test configurations and submit corresponding results/artifacts. Verify endpoints and ports for your exact site, deployment type, and current docs. [Private location connectivity](https://docs.datadoghq.com/synthetics/platform/private_locations/#datadog-private-locations-endpoints).

### DNS must match the real runtime

A hostname can use split-horizon DNS: returning a public edge from the internet and a private load balancer from a private network. Two tests using the exact same URL string can still hit two different destinations. Record the hostname, resolved IP, and expected route when comparing.

For private workers, API test DNS options and how browsers resolve names are not completely identical. Documentation distinguishes DNS settings for API tests from browsers typically using host/container DNS. Do not change a `dnsServer` option and assume you changed every resolution path in browsers. [Private location DNS configuration](https://docs.datadoghq.com/synthetics/platform/private_locations/configuration/#dns-configuration).

A container/pod also does not automatically share the resolver or routes of a laptop running a VPN. Check from the exact runtime network namespace with authorized operational tools rather than merely opening the URL on a personal machine.

### Proxy to Datadog and proxy to the application are separate settings

`proxyDatadog` serves connections from the worker to Datadog; `proxyTestRequests` serves test requests to targets. Configure the side that needs a proxy, along with bypass rules if applicable. [Private location proxy configuration](https://docs.datadoghq.com/synthetics/platform/private_locations/configuration/#proxy-configuration).

For example, a corporate network requires a proxy for internet egress while internal APIs connect directly. Applying the same proxy path to all targets can cause internal app requests to fail or traverse a path no longer representing target users.

Document where proxies sit, which hosts bypass them, and who manages credentials. Never place proxy URLs containing real usernames/passwords into public runbooks or widely shared debug logs.

### TLS and authentication remain independent requirements

Having a private worker inside the network does not mean the app permits access. You may still need test account credentials, mTLS, an internal trust chain, or SSO. If the app uses an internal CA, configure matching runtime trust rather than disabling certificate checks by default.

Datadog provides guidance for loading custom root certificates into private locations by platform. Pick the right container/Windows path and verify handshakes in the actual deployment environment. [Private location root certificates](https://docs.datadoghq.com/synthetics/platform/private_locations/#root-certificates).

Keep validation aligned with the check's goal. A test skipping certificate validation no longer proves users can connect under normal TLS policies.

## 7. Test permissions and network restrictions must go together

Anyone who can assign a test to a private location can leverage that worker's network reachability. Therefore, choosing where to place workers is also a scope decision on which endpoints can be tested; avoid giving runners broader network reach than the application requires.

Private locations have options like `enableDefaultBlockedIpRanges`, `allowedIPRanges`, and domain allow/block lists. Defaults and inherited behaviors can vary across versions; explicitly declare the intended policy rather than assuming "the newer version probably blocks it." [Private location network security](https://docs.datadoghq.com/synthetics/platform/private_locations/network_security/).

Illustrative fragment for a lab API using a fixed internal address:

```json
{
  "enableDefaultBlockedIpRanges": true,
  "allowedIPRanges": {
    "4": ["10.20.30.15/32"]
  }
}
```

This is only a policy fragment to merge into the valid config generated by Datadog, not a complete worker file. Replace the address with an actual authorized lab endpoint. You do not need to run deployment commands to understand the choices in this lesson.

Keep the semantics straight: permitting a narrow exception among blocked ranges does not mean only that single destination is allowed across the entire network. Public addresses remain governed by other worker and underlying network policies.

Docs note `allowedDomainNames` can bypass IP checks for permitted hostnames. Thus, only list domains properly controlled by the organization; do not assume an allowed domain will still be blocked by a worker-side IP blocklist. [Allow/block precedence](https://docs.datadoghq.com/synthetics/platform/private_locations/network_security/#restrict-egress-with-allow-and-block-lists).

Firewall/network policies, location usage permissions, and test-edit permissions complement worker configs. An exception allowing a lab app to run needs a defined scope, owner, and review path instead of disabling all network restrictions to clear errors.

### Worker configuration contains secrets

When creating a private location, Datadog generates a config containing auth data and keys for handling configs/results. Store the issued file in an organization-managed secret/backup mechanism for reuse when adding workers; never commit that file to repositories or paste it into tickets. [Create a private location](https://docs.datadoghq.com/getting_started/synthetics/private_location/).

A private location also does not keep all artifacts strictly inside the private network. Results and configured artifacts can be sent to Datadog; choose test accounts, obfuscated variables, and privacy options matching collected content. [Synthetic Monitoring data security](https://docs.datadoghq.com/data_security/synthetics/).

## 8. Size private locations so measurements are not skewed

Managed locations offload compute operations from your team. Private locations need sufficient CPU, memory, disk, and slots to execute scheduled tests. When capacity runs short, runs may start late, data develops gaps, or browsers contend for resources, obscuring result analysis.

Concurrency caps parallel test executions, not guaranteed CPU or throughput. Raising that number without adding resources does not make a location healthier.

For an initial estimate, use arrival rate and average runtime:

```text
Average concurrent work ≈ attempts per second × average runtime
```

Hypothetical example: a suite produces 12 attempts per minute, each averaging 45 seconds:

```text
12 / 60 × 45 = 9 average concurrent attempts
```

This is a steady-state approximation, not a Datadog auto-calculated setting. Nine slots do not prove sufficient capacity: reserve headroom for simultaneous schedule bursts, tail latency, retries, heavy browsers, and CI/on-demand runs. Then measure real behavior instead of treating an average formula as a scheduling guarantee.

### Split workloads by test type and failure domain

A browser test loading many assets and running many steps consumes more resources than a short HTTP check. Dimensioning docs provide guidance per test type and how to allocate resources across workers; size for your actual workload rather than treating minimum install specs as capacity for every matrix. [Dimensioning private locations](https://docs.datadoghq.com/synthetics/platform/private_locations/dimensioning/).

With multiple workers in one location, allocate concurrency/resources per worker and monitor total usable capacity. Losing one worker can leave a location alive without enough slots for the same schedule; process availability and workload capacity are two distinct criteria.

You can split locations by environment or network path needs when doing so limits permissions and blast radius. Avoid creating dozens of locations just to shard load if multiple workers in one location suffice; every added location expands alert-policy and operational overhead.

### Schedule latency and target latency

Track at least three distinct intervals separately:

| Interval | Meaning |
|---|---|
| Schedule wait before worker pickup | Location's ability to poll and start work |
| Request/journey execution time | Test result under runtime worker/network conditions |
| Time until result appears | May include transport and data ingestion |

A test starting 2 minutes late and calling an API in 100 ms does not mean API response time is 2 minutes. Yet that delay still degrades incident detection speed. Conversely, a slow browser running while worker CPU is saturated is insufficient to blame a frontend release for a regression.

## 9. Monitor both tests and where tests run

Private locations need dedicated worker-health signals. Useful metrics include:

| Metric | Used to observe |
|---|---|
| `synthetics.pl.worker.running` | Workers reporting active |
| `synthetics.pl.worker.remaining_slots` | Remaining available slots |
| `synthetics.pl.awaiting_tests` | Tests waiting for worker pickup |
| `synthetics.pl.time_to_poll` | Delay from schedule time to worker poll |
| `synthetics.pl.worker.outdated` | Workers needing version review |

Check exact metric names and types in docs when building dashboards. [Synthetic private location metrics](https://docs.datadoghq.com/synthetics/platform/metrics/#private-locations).

Datadog provides health panels and default monitors for private locations. Verify whether they have appropriate recipients configured; a monitor existing does not mean operations gets notified. [Private location monitoring](https://docs.datadoghq.com/synthetics/platform/private_locations/monitoring/).

Supplement with CPU, memory, disk, restart counts, and runtime errors via appropriate host/container monitoring. The Datadog Agent can help collect runner infrastructure telemetry; the Agent and Synthetic private worker are separate components with distinct roles, neither replacing operations of the other.

For supported deployments, configure liveness/readiness probes per guidance so the runtime detects worker state. Healthy probes are one layer of evidence, not proof the target app is reachable or business assertions will pass. [Private location probes](https://docs.datadoghq.com/synthetics/platform/private_locations/#set-up-liveness-and-readiness-probes).

Assign owners for worker down, target fail, and escalation when the two are not yet distinguished. If every alert says "application down," on-call may investigate the wrong system when runners stopped polling.

## 10. Combine both sides while keeping results meaningful

Suppose a website has a public edge and an internal backend. Operations wants to know if customers complete the journey while keeping an internal check to aid isolation. Two perspectives can be used:

```text
External perspective:
  Managed location → public DNS/CDN/WAF → frontend/API

Internal perspective:
  Private location → private DNS/route → internal frontend/API
```

These two paths are intentionally different. Document them as two clear contracts rather than merging results and claiming "website uptime" without knowing which path was measured.

To compare the same public path from two places, the private test must also use the public hostname/route properly. Check split-horizon DNS, proxy bypasses, and Host/SNI; identical URL strings do not guarantee equivalent paths.

### Read the results table as hypotheses

| External result | Internal result | Reasonable investigation direction |
|---|---|---|
| Pass | Pass | Contracts pass at measured points; check RUM if users still report errors |
| Fail | Pass | Public edge, DNS, WAF, internet routing, or auth/config differences; do not rule out cohort-specific app bugs |
| Pass | Fail | Internal path, resolver/proxy, private worker, or different internal target; do not conclude public app is down |
| Fail | Fail | Possible shared dependency or two independent errors; compare requests, timings, and traces |
| Has results | No data | Inspect schedule, worker, polling, and ingestion before inferring target assertion failures |

The table guides hypotheses, not automatic diagnosis rules. Claiming WAF caused a block requires evidence like response/block events; claiming the backend is slow requires related resources/traces.

Compare identical test versions, data, authentication, timestamps, and expectations. If one calls `/health` while the other checks out via browser, duration differences cannot be blamed solely on location.

### Alert policies must fit each perspective

Mixing managed and private locations in one test with an "any 2 locations" rule may fail to alert when the sole office network breaks. That may fit global policy yet fail office-employee monitoring needs.

When two perspectives have different owners, impacts, or alert criteria, organize tests/monitors appropriately to keep policies understandable. Never treat a private run as "low priority" just because many managed regions pass.

`NO DATA` is not equivalent to the target returning an error. Missing data can come from schedules/paused states, overloaded private workers, non-reporting workers, or ingestion delays. Check configuration and health before blaming the application. [Synthetic monitor status](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/#monitor-status-reference).

## 11. Common selection scenarios

### Public website serving multiple regions

Start with managed locations representing key user regions. Use behavior/outcome assertions rather than status codes alone if the goal is UI journeys. Expand regions only after understanding baselines and run-count impacts.

To distinguish edge from origin, add an intentional private test along the internal path. Never replace a public test with a private one just because private latency is lower and report that customer experience improved.

### Internal API with private DNS only

Prefer a private location with matching resolver and routing. Verify worker policy allows the specific endpoint, trust chains, and test authentication. Worker health "OK" is only a prerequisite to start testing, not an API outcome.

Managed source allowlisting does not solve private DNS/routing. If the target has no reachable path from managed locations, change access architecture within approved scope or pick a different execution location rather than just adding IP rules.

### Public SaaS app accessed over a corporate network

Place a private location in the network context representing observed users: meaningful proxy, resolver, and access policies. You can run a managed test from outside for comparison, but do not treat both checks as having identical conditions.

A worker placed in a cloud VPC separate from the office does not automatically replicate the full corporate proxy path. Describe accurately what was measured instead of naming a location after an office whose context the runner does not share.

### Staging or preproduction

Private locations fit non-public environments where CI needs API/browser verification before release. Size for concurrent bursts; steady monitoring schedules and CI bursts have different profiles.

Pick separate test accounts and fixtures so monitoring does not pollute pipeline tests or vice versa. Sharing network access does not mean two workloads should share all permissions, data, and capacity.

### Required data cannot leave the network

Evaluate clearly which configs, results, and artifacts are generated and transmitted. Private workers let you choose where execution happens, without turning the product into an exclusively on-premises data store. If data rules are incompatible, document the unmet requirement and adjust check scope or monitoring approach per organizational policy.

Do not treat the label "private" as proof that all data residency or sharing rules are satisfied.

## 12. Practice exercise: choose locations with evidence

This practice uses authorized lab endpoints, test accounts, and synthetic data. The goal is clarifying perspectives without creating real transactions or opening overly broad network paths.

### A. Draft two contracts

Choose one public lab URL and one internal lab URL, or use the same app across two documented access paths. Illustrative names:

```text
Public lab:   https://shop.lab.example/health
Internal lab: https://api.internal.example/health
```

`.example` domains are placeholders and must be replaced with real lab targets. For each target, document protocol/port, DNS, expected status/body, and auth. For browser journeys, also list APIs, IdPs, CDNs, and other hosts actually loaded.

Propose locations and answer:

1. Why does that location have network reachability to the target and dependencies?
2. Which user group/access path does the measurement represent?
3. Who is responsible if the location stops running?
4. Which data and artifacts will be generated?
5. Which metrics indicate results are impacted by the worker?

If no properly placed private location exists yet, complete the design and note the unverified portion clearly. A box on a diagram is not a running worker.

### B. Establish baselines from ready locations

For managed locations, verify public access and source policies if any. For private locations, confirm worker reporting, version, capacity, and both connectivity paths. Create a short API test for the baseline before adding complex browser journeys.

Keep expected results consistent with the contract; run and record result ID, timestamp, test version, and execution location. Check resolved target/path if comparisons involve split-horizon DNS or proxies.

For private baselines, observe `time_to_poll`, slots, and resources in the same timeframe. If the location lacks capacity, fix measurement conditions before using numbers to judge application latency.

### C. Compare one public path from two perspectives

If both locations have access to the same public URL, align method, assertions, credentials, and test config appropriately. Compare several runs in the same time window rather than picking the single fastest sample to claim one location is always better.

If private is faster, check whether it bypasses CDN, uses different DNS, different caches, or different proxies. If private is slower, check worker contention and corporate paths. Document hypotheses with evidence; do not subtract two durations and call the difference internet latency while other conditions differ.

### D. Verify measurement-venue failures

In a lab with worker verification procedures, operators can test a scenario where one worker becomes unavailable and observe location health/capacity. Use only scope arranged for this purpose; never stop workers serving other tests just to illustrate.

Answer: does the location still have capacity, are new results arriving, whom does the health monitor notify, and is `NO DATA` mistaken for a target failure? If this test is not performed, record it as a drill to execute rather than marking it passed.

## 13. Document decisions and maintain after deployment

A sound decision can change as networks, users, or workloads evolve. Record why locations were chosen so maintainers know when to revisit them.

```text
Operational question:
Target and all dependencies:
Datadog site/account:
Location type (managed/private) and actual ID:
Network/user perspective to represent:
DNS, routing, proxy, and TLS/auth:
Location permissions and egress policy:
Target owner / worker owner:
Frequency, retries, browser/device matrix:
Capacity, health metrics, and notification route:
Data sent to Datadog and privacy options:
Baseline results / evidence limitations:
Triggers to review this decision:
```

For private locations, include a plan to upgrade workers/runtimes/browsers per supported versions, back up secret configs, and recover workers. When upgrading versions, verify network config changes and run baselines before scaling out; never rely on old file defaults to infer new policies.

Manage costs across both execution counts and operational effort: compute, networking, spare capacity, upgrades, monitoring, and incident handling. Running private locations on your infrastructure does not mean all Synthetic usage is free; check current usage/plan terms and organizational infrastructure costs before choosing by budget.

This practice succeeds when learners can explain why they chose managed, private, or both; trace the measured network path; separate target errors from execution-venue errors; and have owners plus baseline evidence. With that foundation, Synthetic results connect meaningfully with logs, metrics, traces, and real user experience during system investigations.
