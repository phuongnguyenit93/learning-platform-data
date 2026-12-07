# Distinguishing integration metrics from Database Monitoring

A dashboard shows a database has 120 connections, a stable cache hit ratio, and rising CPU. That data helps determine the system is under pressure, yet does not answer which query is creating the pressure, why a query is slow, or which application is contributing the most load.

Datadog provides both **integration metrics** and **Database Monitoring**, often abbreviated as **DBM**. The two concepts are related: DBM uses the integration's capabilities and adds data along with deep analysis workflows at the query level. They are neither two completely separate systems nor two names for the same set of charts.

This lesson belongs to the **Databases** section of the Datadog curriculum. You will distinguish the scope of each data layer, choose tools based on the operational question, and combine them with APM traces, logs, and infrastructure metrics to investigate errors or latency.

## 1. Learning objectives

After this lesson, you can:

- Explain what integration metrics tell you about database health.
- Distinguish overall metrics from query metrics, query samples, and explain plans.
- Recognize that installing a database integration does not prove DBM is fully configured.
- Choose among integration metrics, DBM, APM, and logs based on the question to be answered.
- Read query data while accounting for normalization, sampling, and collection scope.
- Design a test to validate each data layer without changing too many configurations simultaneously.

Examples primarily use PostgreSQL to maintain a consistent context. Setup, metrics, and DBM capabilities must be verified separately against your actual engine, version, hosting type, and Agent.

## 2. What are integration metrics?

A database integration is the component that connects to a database or corresponding data source to collect supported measurements.

Groups of data you typically care about include:

| Group | Operational question |
|---|---|
| Connections and sessions | Are connection counts rising or approaching limits? |
| Transactions or overall activity | How are throughput or activity rates changing? |
| Cache, buffers, or internal memory | Has data and cache usage behavior changed? |
| Supported locks, waits, or deadlocks | Are there signs of resource contention? |
| Replication | Is the replica keeping up or lagging? |
| Storage and database status | Is capacity or internal status abnormal? |

Not every integration provides all of the above groups at the same level of detail. Some metrics require additional permissions, configuration, or collection options.

For PostgreSQL, the documentation clearly distinguishes the standard Agent integration and Database Monitoring. The standard integration provides health and performance metrics for use with dashboards and monitors; DBM adds query-analysis capabilities. [Postgres integration](https://docs.datadoghq.com/integrations/postgres/).

### 2.1. Integration metrics are useful for detecting issues

For example, you can build a dashboard to track:

- Connection counts by environment and database instance.
- Transaction rate or system activity.
- Signs of replication lag according to engine capabilities.
- Database health alongside CPU, memory, or disk from infrastructure sources.
- Check status and collection errors.

If connection counts spike after a rollout, integration metrics help detect when the change occurred and which resources are involved.

However, a connection count alone does not tell you which SQL statement each connection is running. An overall lock metric does not necessarily tell you the full relationship of which query is blocking which query either.

### 2.2. Database metrics differ from host metrics and cloud metrics

Three sources can appear together on a dashboard:

```text
Host Agent:
  CPU, memory, disk, network of the host running the Agent

Cloud integration:
  measurements published by the cloud provider

Database integration:
  internal measurements that the database provides to the check
```

For a cloud-managed database, an Agent running on another machine does not directly measure the database server's CPU as if it were installed on that server. System metrics for a managed database require an appropriate source, such as a cloud integration.

Clearly label the source of each chart. A widget titled "Database CPU" that pulls the CPU of the machine running a remote Agent leads to wrong conclusions.

## 3. What does Database Monitoring add?

DBM focuses on database observability at the query and execution-activity level. The overview describes data such as historical query performance, query samples, explain plans, and database context; support depends on the engine and deployment model. [Database Monitoring](https://docs.datadoghq.com/database_monitoring/).

Typical questions include:

- Which query group accounts for the most database time?
- When did a query become slow?
- Did call volume increase or did time per execution increase?
- During an incident, what is the database running or waiting on?
- Is there a plan that needs comparison to explain a performance change?
- With appropriate correlation configured, which application is generating the related workload?

### 3.1. DBM is not just adding a few widgets

An overall metrics dashboard can show that "the database is busier." DBM provides a way to drill into query groups, execution samples, and related information.

For example, at the same point where CPU increases:

| Overall data only | With per-query data |
|---|---|
| Know CPU and database activity increased | Identify which query group increased in call count |
| Know overall latency increased | Check which query group changed in latency |
| Know there are signs of waits or locks | Find activity context and blocking where supported |
| Know the incident started near a rollout | Correlate workload, calling services, and related query patterns |

DBM still needs to be combined with other data to conclude a root cause. A query with high total time may be the result of a valid traffic increase, not necessarily a query that needs fixing.

### 3.2. DBM also uses the integration metrics layer

When DBM is configured, the Agent collects the corresponding integration's metrics along with query performance data. These metrics can be used in dashboards or monitors like other Datadog metrics. [Database Monitoring Data Collected](https://docs.datadoghq.com/database_monitoring/data_collected/).

Therefore, the appropriate mental model is:

```text
Integration metrics:
  database health and activity data layer

DBM:
  uses the integration layer
  + deep per-query data and perspectives
  + database investigation experience
```

You do not need to set up a duplicate integration collector just because DBM is enabled. Review the actual configuration to avoid having two Agents inadvertently collect from the same instance.

## 4. Comparing by the question you need to answer

| Aspect | Integration metrics | Database Monitoring |
|---|---|---|
| Focus | Database health and activity via supported measurements | Query-level performance and activity with database context |
| Typical entities viewed | Instance, database, resource, or tagged group | Instance, normalized query, activity, and query samples |
| Example question | "Are connections increasing?" | "Which query group generates the most execution time?" |
| General trend analysis | Suitable | Can be combined with query data |
| Specific execution samples | Not the primary goal of aggregate metrics | Query samples according to capabilities and collection mechanisms |
| Explain plans | Cannot be inferred merely from having metrics | Capable of collection depending on engine, permissions, and config |
| Configuration requirements | Connectivity, permissions, and standard integration options | Additional DBM requirements by engine/hosting |
| Application request correlation | Requires APM or additional evidence | Can correlate with APM when appropriately configured |
| Completeness | Depends on source and metric collection options | Depends on source statistics, selected scope, and sampling |

This table does not mean a standard integration can never produce a query-related metric. Some integrations or custom queries can pull statistics you specify. The difference lies in the set of DBM capabilities and analysis workflows, not merely whether a metric name contains the word "query."

## 5. Three key data types in DBM

### 5.1. Query metrics: trends of query groups

Query Metrics show performance over time for normalized queries. Columns such as executions, average latency, total time, or percent time help determine the direction of investigation. You can filter by scope and then drill into query details. [Exploring Query Metrics](https://docs.datadoghq.com/database_monitoring/query_metrics/).

This is the right place to ask:

> During the incident window, which query group contributed the most time, and did that contribution change because of call volume or because each run got slower?

Confirm that you have selected the right instance, environment, and time window before comparing queries.

### 5.2. Query samples: snapshots of activity at collection times

Query Samples provide samples of running or recently completed queries according to supported mechanisms. They are not a complete record of every execution. Samples help you inspect the context of a specific activity and compare it against normal behavior. [Exploring Query Samples](https://docs.datadoghq.com/database_monitoring/query_samples/).

A query sample can help you find:

- The related query.
- The timestamp and database scope.
- Supported user or client information.
- Accompanying plan or activity context if available.

Do not count samples and assume that equals the actual number of times the query ran. A fast query may rarely appear in samples even if called frequently.

### 5.3. Explain plans: how the database intended or executed a query per collected data

An explain plan shows the operation structure the engine uses to resolve a query, such as how it accesses data or combines sources.

Not every query has a plan. Query type, permissions, configuration, and engine mechanics can all affect collectability. [Explain plans in Query Metrics](https://docs.datadoghq.com/database_monitoring/query_metrics/#explain-plans).

When reading a plan:

| What to look at | Question |
|---|---|
| Operation type | How is the database scanning, filtering, or joining? |
| Row counts and estimates | Are there notable discrepancies or data volumes? |
| Plan across time | Did the execution structure change? |
| Workload context | Are the dataset and parameters comparable? |

Plan cost is an estimated value for comparison within an engine context, not a number of milliseconds. Do not rank performance across different engines by directly comparing cost values. [Explain plan cost](https://docs.datadoghq.com/database_monitoring/query_samples/#explain-plan-cost).

A scan operation alone does not prove a "missing index." You must check data size, selectivity, query purpose, and actual evidence before proposing changes.

## 6. How normalized queries help reveal trends

Suppose an application executes:

```sql
SELECT total_amount FROM orders WHERE order_id = 4101;
SELECT total_amount FROM orders WHERE order_id = 4102;
SELECT total_amount FROM orders WHERE order_id = 4103;
```

Structurally, the three statements all look up an order by ID. When normalized, they can be represented as one group:

```sql
SELECT total_amount FROM orders WHERE order_id = ?;
```

The `?` here illustrates a replaced parameter, not mandatory direct-execution syntax for every driver.

By default as described in the DBM documentation, query text and plans have parameters obfuscated and normalized in the Agent before sending. Capturing actual parameter values is a separate configurable capability supported in specific scopes, not an assumption for every environment. [Capturing SQL Query Parameter Values](https://docs.datadoghq.com/database_monitoring/guide/parameterized_queries/).

### 6.1. Benefits of grouping

Grouping queries helps compare:

- Call counts for the same query structure.
- Latency changes over time.
- Overall contribution.
- Differences across instances running the same workload.

If every order ID value were treated as a completely different query, recognizing a pattern called thousands of times would be much harder.

### 6.2. Limits to keep in mind when interpreting

A single normalized query can encompass many different behaviors depending on parameters or data distribution. The same SQL structure does not guarantee every run has the same cost.

Therefore, a stable average latency does not rule out a small group of very slow runs. When investigating outliers, check samples and appropriate context while acknowledging the limits of collected data.

Do not assume normalization automatically hides everything. Schema names, table names, or comments may need separate review; database logs can also contain verbatim SQL and parameters. [DBM Data Collected](https://docs.datadoghq.com/database_monitoring/data_collected/#sensitive-information).

In labs, use synthetic names and data. There is no need to put real transaction data into examples to demonstrate understanding of normalization.

## 7. The slowest query does not necessarily generate the largest load

Suppose within the same observation window, you have complete data for three hypothetical query groups:

| Group | Executions | Average time per run | Illustrative cumulative execution time |
|---|---:|---:|---:|
| A | 100 | 200 ms | 20 seconds |
| B | 8,000 | 5 ms | 40 seconds |
| C | 10 | 1,000 ms | 10 seconds |

Group C is slowest per execution, but group B generates the largest cumulative execution time.

The illustrative calculation is:

```text
Cumulative time
  = execution count × average time per run
```

This is a calculation from hypothetical complete data, not an instruction to arbitrarily multiply two metrics that have different aggregation methods in Datadog.

### 7.1. Two different optimization goals

If the goal is to reduce impact on slow users, group C may need priority.

If the goal is to reduce overall workload, group B may be worth investigating because it is called so many times. For example, the application might be looping queries instead of using a more suitable access pattern.

For group A, both call count and per-run duration can be meaningful.

Do not use a single ranking table for every decision. Write down the goal clearly:

- Reduce latency of an endpoint.
- Reduce total database time.
- Reduce lock waits.
- Reduce load from a background job.
- Identify changes after a rollout.

### 7.2. Total time differs from wall-clock time and CPU time

Multiple queries can run concurrently. Therefore, cumulative execution time can exceed the number of seconds in the observation window without being a data error.

At the same time, query time is not always CPU time. A query can be affected by I/O waits, locks, or other factors depending on the engine and metric.

Do not use total time as a direct measurement of CPU cores used.

## 8. Collection limits: DBM is not a full audit log

The mechanism described on the Data Collected page selects per-query metrics for the **top 200 normalized queries by total execution time per host per collection interval**, with the default described as 10 seconds. Because the top set can change, the number of distinct queries seen over a longer interval can exceed 200. Queries outside the top set may be aggregated into Other Queries. [Which queries are tracked](https://docs.datadoghq.com/database_monitoring/data_collected/#which-queries-are-tracked).

Key things to remember:

- A query lacking its own row in Query Metrics does not prove it did not run.
- An appearing sample does not guarantee that query has separate metrics for the entire interval.
- Time range, filters, and instance selection change the result set.
- Specific engines and features must be checked against their own documentation.

### 8.1. Do not over-infer from absence

For example, a very fast job that runs once might not stand out in the selected data. You cannot use "not seen in DBM" as definitive proof that "the job never executed."

If the question is "which account read this record at a specific time," you need a proper audit mechanism. Query samples meant for performance investigation do not automatically become a complete audit system.

### 8.2. Retention differs from sampling

Data not being collected and data having expired past retention are two different causes.

When investigating an older incident, confirm which data types are still retained in your organization: historical metrics do not guarantee samples or plans from the same time are still complete.

Record timestamps as soon as an incident starts and save necessary evidence in your team's investigation workflow.

## 9. Where do integration and DBM configurations differ?

### 9.1. An illustrative standard integration configuration

The PostgreSQL example below shows connection details for an instance:

```yaml
init_config:

instances:
  - host: db-staging.internal
    port: 5432
    username: datadog
    password: 'ENC[db_observer_password]'
    tags:
      - env:staging
      - team:payments
```

This is an illustrative skeleton, not a complete production configuration. The credential reference `ENC[...]` requires a properly configured secret backend; it does not automatically read an environment variable just because they share a name.

Database permissions, network connectivity, TLS, and collection options must be completed for your environment.

### 9.2. Enabling DBM adds an option plus database-side prerequisites

In the PostgreSQL DBM configuration, the `dbm: true` option appears at the instance level:

```yaml
init_config:

instances:
  - dbm: true
    host: db-staging.internal
    port: 5432
    username: datadog
    password: 'ENC[db_observer_password]'
    tags:
      - env:staging
      - team:payments
```

However, adding just this one line does not satisfy all prerequisites. The PostgreSQL DBM guide requires preparing database parameters, permissions, and components such as `pg_stat_statements` per version, then configuring the Agent. Some parameter changes require a restart according to database operational procedures. [Setting Up DBM for Self-Hosted Postgres](https://docs.datadoghq.com/database_monitoring/setup_postgres/selfhosted/).

For managed databases, follow the guide for the exact provider and engine. Do not copy self-hosted steps verbatim to every cloud service.

### 9.3. Check prerequisites by layer

| Layer | Standard integration | Additional DBM verification by engine |
|---|---|---|
| Network | Agent can connect to the endpoint | Endpoint for the exact instance to observe |
| Identity | User can read required statistics | Sufficient permissions for query data and selected features |
| Database | Required views/counters | Settings or extensions per DBM guide |
| Agent | Check properly configured | Appropriate version and DBM options |
| Datadog | Receives metrics with right tags | DBM data and product capability enabled in the org |
| Acceptance | Metrics and check status | Instance, query metrics, samples, and other selected items |

Do not use a database administrator account just to avoid finding out which permissions are missing. Identify the exact requirements of the check or feature you are testing.

### 9.4. A note on endpoints

DBM needs to associate statistics with the right instance. The PostgreSQL guide emphasizes connecting directly to the host to be observed rather than through a proxy, load balancer, or pooler that rotates across hosts; otherwise, statistical delta calculations can be wrong. [PostgreSQL DBM connection requirements](https://docs.datadoghq.com/database_monitoring/setup_postgres/selfhosted/#before-you-begin).

In your design notes, document whether the endpoint represents a writer, a replica, or a connection-distribution layer. An application-friendly endpoint name is not necessarily the right endpoint for per-instance collection.

## 10. Managed databases: cloud integration and DBM are two related paths

For managed databases such as RDS or similar services, the Agent typically runs on a separate host and connects remotely to the database. Cloud integration adds data from the management platform. [DBM Setup Architectures](https://docs.datadoghq.com/database_monitoring/architecture/).

```mermaid
flowchart LR
    D[Managed database] -->|Authorized SQL and statistics| A[Agent in environment with proper connectivity]
    A --> B[Integration metrics and DBM data]

    C[Cloud provider APIs] --> I[Cloud integration]
    I --> M[Cloud metrics and resource context]

    B --> V[Database investigation]
    M --> V
```

This explains two common situations:

- Cloud CPU and storage metrics exist, yet query samples do not.
- Query metrics via the Agent exist, yet cloud metadata or infrastructure metrics are not correlated as intended.

One working path does not prove the other path is working.

In testing, verify the database instance identifier to avoid accidentally merging two instances or creating multiple identifiers for the same instance.

## 11. DBM, APM, and database logs complement each other

### 11.1. APM looks from the application's activity

APM helps answer:

- Which endpoint or job calls the database?
- Which instrumented segment of a request is slow?
- Are there driver or dependency errors?
- Does a single request make many database calls?

DBM helps show workload and behavior on the database side within the collected scope. It can show load from clients without APM if the database provides statistics and the Agent collects that portion.

A database span in APM does not replace all database statistics. Conversely, query metrics do not describe the entire request journey across services.

### 11.2. Correlation requires specific conditions

Datadog can correlate DBM with APM via propagation mechanisms and supported SDKs/drivers. `service` mode identifies contributing services; `full` propagates information to link to specific traces where supported. Whether a trace can be opened also depends on whether trace data is actually collected and retained. [Correlate Database Monitoring and Traces](https://docs.datadoghq.com/database_monitoring/connect_dbm_and_apm/).

You do not need APM to start using DBM. APM becomes a prerequisite when the goal is linking to application requests or services at that level.

Setting `env:production` on both sources does not by itself create a link to individual requests.

### 11.3. Do not mechanically subtract two latencies

Suppose APM shows a database call took 250 ms while DBM displays an average latency of 80 ms for the normalized query.

You cannot conclude that the remaining 170 ms is definitely network latency. It could be that:

- The two measurements are not from the same execution.
- One side is a sample, the other is an average.
- Time windows or instance scopes differ.
- Driver and instrumentation measure different segments.
- There is application-layer waiting that requires separate spans or metrics to prove.

Verify context and measurement boundaries before doing causal arithmetic.

### 11.4. Database logs serve a different role

Logs can contain errors, warnings, diagnostic details, or operational info depending on engine configuration.

Slow query logs are also not synonymous with DBM. They depend on thresholds, source configuration, shipping pipelines, and log processing.

A sound usage model:

| Signal | Role |
|---|---|
| Integration metrics | Detect and track overall state |
| DBM | Isolate workload and analyze queries |
| APM | Place database activity in the application journey |
| Logs | Add messages, errors, and source-level details |
| Host/cloud metrics | Explain underlying resources and execution platform |

## 12. Custom query metrics are not automatic DBM

The PostgreSQL integration has a `custom_queries` option to run queries you define and convert results into metrics. Additional data access permissions must be granted accordingly. [Postgres Custom Metric Collection](https://docs.datadoghq.com/integrations/faq/postgres-custom-metric-collection-explained/).

Example need:

> Track the number of pending jobs in an application table.

You can design a custom metric for that need, but the result does not automatically bring query samples, explain plans, or the full DBM experience.

Distinguish:

```text
Custom query:
  SQL you choose -> result columns -> metric/tags per config

DBM:
  mechanism collecting database performance and activity
  -> supported query data and investigation experience
```

Do not turn every business query into custom query metrics. Evaluate execution cost, permissions, cardinality, and intended use before adding them.

A custom metric whose name contains "query_latency" does not prove it is a DBM metric either. The data source and collection mechanism determine its meaning.

## 13. Cost and overhead must be evaluated separately

### 13.1. Overhead exists in multiple places

Data collection can consume:

- Agent CPU, memory, and network.
- Work to read statistics on the database.
- Resources for additional features or collections.
- Data ingested and stored in Datadog.

Datadog publishes overhead benchmarks for specific test configurations. Those results are references, not a guarantee of a fixed percentage for every workload. Collection frequency and sampling are factors to evaluate per environment. [DBM Agent Integration Overhead](https://docs.datadoghq.com/database_monitoring/agent_integration_overhead/).

In testing, measure before and after under comparable load. Do not conclude collection is optimal just because Agent CPU is low when the database is nearly idle.

### 13.2. Instance identity affects usage management

DBM has its own instance identifier. Documentation states each distinct instance identifier counts as a host for DBM. Therefore, verify how identities are recognized when multiple instances exist on one machine or multiple endpoints represent one system. [Identifying Databases for Database Monitoring](https://docs.datadoghq.com/database_monitoring/guide/database_identifier/).

Do not assume the number of logical databases on a server always equals the number of DBM billing units. Check reported identities, usage sources, and your organization's product terms.

This lesson does not rely on fixed pricing numbers. Deployment decisions should be based on instance scope, investigation needs, data volume, and confirmed actual costs.

## 14. Scenario: slow endpoint after a rollout

Suppose an order-lookup endpoint increases in latency after a release.

### 14.1. First steps with integration and infrastructure

The operations team checks:

- The right database instance or replica.
- Whether connections and overall activity changed.
- Whether host/cloud resources are under pressure.
- Whether there are check errors or data gaps.

They see connection counts are stable, while database activity increased.

The conclusion at this point is only that the database is receiving more activity. It is not enough to say "missing index" or "need a bigger machine."

### 14.2. Drilling down with DBM

In the exact rollout window, the team compares query metrics and finds one normalized query is being called many more times than before, while its average latency per run has not increased significantly.

The investigation question becomes:

> Why is the application calling the same query structure more times for the same request?

The team checks samples and database context to confirm the query and instance involved.

### 14.3. Using APM to find the origin

APM shows the endpoint makes multiple database calls in a loop after an application change.

Additional evidence:

| Source | Observation |
|---|---|
| Integration metrics | Database activity increased; connections did not increase proportionally |
| DBM query metrics | One query pattern sharply increased in call count |
| APM | One request has many related calls |
| Logs or rollout info | Confirms version and timing of the change |

A well-founded hypothesis is that a data-access change increased call counts. Fixes must be verified by workload and application outcomes, not just by a row shrinking in the DBM table.

### 14.4. Another scenario: latency rises while query volume is stable

If call counts remain nearly constant while latency rises, the investigation direction differs:

- Lock waits or blocking.
- I/O or underlying platform resources.
- Plan changes.
- Data changes.
- Application-side dependencies or network.

DBM helps narrow it down, yet does not automatically pick a single root cause from one chart.

## 15. Choosing observability layers by need

| Need | Suitable starting point | Add when needed |
|---|---|---|
| Alert on lost database connectivity or abnormal connection counts | Appropriate integration and check | Host/cloud metrics |
| Track storage or replication | Metrics supported by the source | Logs and platform info |
| Find query patterns generating heavy load | DBM Query Metrics | Samples, APM |
| Investigate an abnormal single execution | DBM samples and context if available | APM, logs |
| Know which endpoint makes database calls | APM | DBM correlation if configured |
| Know engine error messages | Database logs | Metrics and DBM for context |
| Track a business metric from a table | Purpose-built custom metric | Dashboards/monitors as needed |
| Keep complete trails for auditing | An audit mechanism designed for that purpose | Do not assume query sampling suffices |

A small system may still need DBM if finding query bottlenecks regularly matters. A large system still needs integration metrics to detect overall state.

Choose based on the questions and evidence needed, rather than database size alone.

## 16. Lab: demonstrating the two data levels

### Task A: inspect the standard integration

In a prepared lab environment:

1. Record engine, version, and hosting type.
2. Identify the instance and endpoint.
3. Confirm user, network, and check configuration.
4. Find at least two meaningful metrics at the source.
5. Record tags, units, and time window.
6. Write one conclusion supported by the metrics.
7. Write one query-level question they cannot yet answer.

Example valid conclusion:

> During the test window, connection counts increased on staging instance A.

Example unsupported conclusion:

> The order-lookup query is missing an index, causing connections to rise.

### Task B: evaluate or verify DBM

1. Verify support for the engine, hosting, and Agent.
2. List additional DBM prerequisites on the database side.
3. Confirm DBM configuration on the right instance.
4. Use a test workload with synthetic data.
5. Find the related normalized query if present in collected data.
6. Compare call counts, latency, and total time.
7. Locate a sample or plan if available.
8. Clearly note missing data and hypotheses to verify.
9. If APM correlation exists, prove it with an actual link.
10. Measure overhead and verify instance identity.

Do not generate heavy load or modify a production database just to complete the lab. If no suitable environment is available, create a plan and keep the status as "unverified."

### Report template

```text
Engine/version/hosting:
Database instance:
Collection endpoint:
Agent and integration version:
Confirmed standard metrics:
Question standard metrics do not answer:
Confirmed DBM prerequisites:
Verified query pattern:
Time range:
Available query metrics:
Available query samples:
Available explain plan:
Available APM correlation:
Limits and unavailable data:
Observed overhead:
Owner:
```

### Completion criteria

The lab passes when you can:

- Explain the difference using a concrete example from your environment.
- Identify the exact source of integration, host, and cloud metrics.
- Distinguish query metrics, samples, and plans.
- Avoid treating sample counts as complete execution counts.
- Avoid inferring DBM is working solely from a metrics dashboard.
- Point out the additional configuration prerequisites of DBM.
- Document limits, usage impact, and correlation with APM/logs.

With that foundation, you can use metrics to detect issues, DBM to isolate workloads, and application signals to reach evidence-backed conclusions.
