# Connecting Jaeger to a Storage Cluster and Verifying Supported Versions

Jaeger v2 receives traces over OTLP, processes spans in the OpenTelemetry Collector pipeline, and writes data to the storage backend declared in the **jaeger_storage** extension. For deployments that require long-term trace retention and searching by service, operation, or tag, Elasticsearch and OpenSearch are the two distributed backends commonly chosen.

A successful connection does not merely mean Jaeger can open a TCP connection to port 9200. Jaeger needs to identify the correct backend type, detect or be configured with the right API version, authenticate the account, trust the TLS certificate, create or use the right index mapping, write spans, and read traces back. This article guides you through checking each of those conditions in turn for Jaeger v2.

## 1. Role of Storage in the Jaeger v2 Architecture

Jaeger v2 is built on the OpenTelemetry Collector framework. A deployment configuration typically includes the following components:

- **OTLP receiver** receives spans from applications or another OpenTelemetry Collector.
- **Batch processor** batches spans before forwarding them to storage.
- **jaeger_storage** declares one or more trace storage backends.
- **jaeger_storage_exporter** selects the target backend to write spans.
- **jaeger_query** selects the backend to read traces and serve the Jaeger UI/Query API.

~~~text
Java / Go / .NET Application
          |
          | OTLP gRPC or HTTP
          v
     Jaeger v2
          |
          +--> OTLP receiver
          |
          +--> Batch processor
          |
          +--> jaeger_storage_exporter
                    |
                    v
              jaeger_storage
                    |
             +------+------+
             |             |
             v             v
       Elasticsearch   OpenSearch
             |             |
             +------+------+
                    |
                    v
               jaeger_query
                    |
                    v
                Jaeger UI
~~~

The backend name must be referenced consistently on both the write and read paths. If the exporter writes to the **primary** backend but **jaeger_query.storage.traces** points to another backend, traces may have been stored yet not appear in the UI.

Jaeger requires durable storage for production data. In-memory storage is suitable for short experiments because data is lost when the process stops and is constrained by memory capacity. Jaeger documentation lists Cassandra, Elasticsearch, and OpenSearch as the primary supported distributed backends; ClickHouse is described as an experimental backend. Jaeger recommends OpenSearch over Cassandra for large-scale production deployments when strong search capabilities are needed. [Storage Backends Documentation](https://www.jaegertracing.io/docs/2.23/storage/).

## 2. Verifying the Backend Version Before Configuring

Do not choose an Elasticsearch or OpenSearch version based solely on whether the server responds over HTTP. A backend may work at the basic REST level while being incompatible with the mapping, query, or API that Jaeger uses to write and search traces.

Matrix published by the Jaeger v2.23 documentation:

| Backend | Versions listed in v2.23 docs | Detection mechanism |
| --- | --- | --- |
| Elasticsearch | 7.x, 8.x | Jaeger reads the version from the root/ping endpoint |
| OpenSearch | 1.x, 2.x, 3.x | Jaeger reads compatibility information from the root/ping endpoint |

With OpenSearch, the compatibility mechanism relies on an API primarily compatible with Elasticsearch 7.10.2. Jaeger uses this information to select the corresponding index mapping and REST API. That does not mean OpenSearch is Elasticsearch or that the backend component name can be swapped arbitrarily. [Elasticsearch](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/) · [OpenSearch](https://www.jaegertracing.io/docs/2.23/storage/opensearch/).

Before deploying:

1. Record the exact version of the Jaeger image/binary, not just v2.
2. Record the version and distribution of the storage cluster.
3. Open the storage documentation page corresponding to the exact Jaeger version you are running.
4. Cross-check the major version against the supported list.
5. If the storage version is not on the list, check the support status of newer releases and test in a staging environment before using it in production.

Do not infer compatibility just because the root endpoint or cluster health endpoint returns HTTP 200. Cross-check the version matrix of the specific Jaeger release and verify the actual write/read path.

## 3. Checking Version and Cluster Health from Endpoints

Jaeger detects the backend version automatically via the root/ping endpoint. You can test manually from a host or container with network access to storage:

~~~bash
# Elasticsearch
curl --fail --silent --show-error \
  --cacert /etc/jaeger/certs/storage-ca.crt \
  -u "$ES_USERNAME:$ES_PASSWORD" \
  https://elasticsearch.example.internal:9200/

# OpenSearch
curl --fail --silent --show-error \
  --cacert /etc/jaeger/certs/storage-ca.crt \
  -u "$OS_USERNAME:$OS_PASSWORD" \
  https://opensearch.example.internal:9200/
~~~

The root response typically includes the `version.number` field and build name/version information. For OpenSearch, the response also helps identify the product and API compatibility layer. Do not use TLS verification-skipping flags in production checks; provide the proper CA to verify the certificate chain and hostname.

Check cluster status:

~~~bash
curl --fail --silent --show-error \
  --cacert /etc/jaeger/certs/storage-ca.crt \
  -u "$ES_USERNAME:$ES_PASSWORD" \
  'https://elasticsearch.example.internal:9200/_cluster/health?wait_for_status=yellow&timeout=30s'
~~~

Substitute the URL and credential variables for OpenSearch when checking that cluster. Status `green` indicates that both primary and replica shards are allocated; `yellow` usually indicates that primary shards are active but some replicas are unassigned. `Red` means at least one primary shard is unavailable and must be resolved before putting Jaeger into service.

Check nodes and indices further once Jaeger starts writing:

~~~bash
curl --fail --silent --show-error \
  --cacert /etc/jaeger/certs/storage-ca.crt \
  -u "$ES_USERNAME:$ES_PASSWORD" \
  'https://elasticsearch.example.internal:9200/_cat/nodes?v'

curl --fail --silent --show-error \
  --cacert /etc/jaeger/certs/storage-ca.crt \
  -u "$ES_USERNAME:$ES_PASSWORD" \
  'https://elasticsearch.example.internal:9200/_cat/indices/jaeger-*?v'
~~~

The `_cat` commands are diagnostic tools for operators. The Jaeger account does not necessarily need access to these administrative endpoints; a separate operator account can be used for inspection.

## 4. Configuring Jaeger v2 with Elasticsearch

In Jaeger v2, declare the Elasticsearch cluster under **extensions.jaeger_storage.backends**. The **server_urls** property accepts a list of full URLs, including scheme and port. Both **jaeger_storage_exporter.trace_storage** and **jaeger_query.storage.traces** must point to the same backend name.

Minimal configuration example:

~~~yaml
service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]

extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls:
            - https://es-01.example.internal:9200
            - https://es-02.example.internal:9200
          auth:
            basic:
              username: ${env:ES_USERNAME}
              password_file: /run/secrets/es_password
          tls:
            ca_file: /etc/jaeger/certs/storage-ca.crt
          indices:
            index_prefix: jaeger

  jaeger_query:
    storage:
      traces: primary

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
~~~

This is an illustrative configuration for basic authentication and TLS. Mount the password file and CA certificate into the proper container, restrict read permissions on the secret file, and supply `ES_USERNAME` through the deployment environment's secret mechanism. Do not commit passwords or private keys into YAML files or repositories.

If the cluster uses an API key or bearer token, Jaeger provides corresponding authentication blocks under `auth`. Configure only one authentication method per backend because basic, bearer token, and API key all use the HTTP `Authorization` header. Jaeger v2.23 security documentation confirms that Elasticsearch supports TLS, mTLS, basic authentication, bearer token, and API key. [Securing Jaeger](https://www.jaegertracing.io/docs/2.23/deployment/security/).

If overriding the backend version is necessary, the `version` setting should only be set when required by the documentation of the exact Jaeger release or when the operator has a clear reason. By default, let Jaeger auto-detect the version from root/ping; an incorrect override can cause Jaeger to select an incompatible mapping/API.

## 5. Configuring Jaeger v2 with OpenSearch

The OpenSearch structure closely resembles Elasticsearch, but the component name must be `opensearch`. Do not place OpenSearch configuration under the `elasticsearch` key merely because OpenSearch maintains API compatibility.

~~~yaml
service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]

extensions:
  jaeger_storage:
    backends:
      primary:
        opensearch:
          server_urls:
            - https://os-01.example.internal:9200
            - https://os-02.example.internal:9200
          auth:
            basic:
              username: ${env:OS_USERNAME}
              password_file: /run/secrets/os_password
          tls:
            ca_file: /etc/jaeger/certs/storage-ca.crt
          indices:
            index_prefix: jaeger

  jaeger_query:
    storage:
      traces: primary

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
~~~

Replace the URLs, secret names, CA, and credentials with values from your actual environment. If OpenSearch uses IAM or a request-signing mechanism at a proxy layer, configure an authenticator suited to that architecture and verify access from the Jaeger process itself.

Jaeger documentation provides separate sample configuration files for Elasticsearch and OpenSearch in the release source. Use the sample configurations pinned to the Jaeger tag being deployed as a reference point when schemas change: [config-elasticsearch.yaml](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-elasticsearch.yaml) and [config-opensearch.yaml](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-opensearch.yaml).

## 6. Networking and DNS from Where Jaeger Runs

A common mistake is testing storage from a laptop successfully while the Jaeger container or Pod cannot reach it. Inside a container, `localhost` refers to that container itself, not the host machine and not the storage Pod.

Before starting Jaeger, check:

- Whether the DNS of the storage hostname resolves inside Jaeger's network namespace.
- Whether the storage HTTP(S) port is permitted by NetworkPolicy, firewall, and security group rules.
- Whether the load balancer or Service points to healthy nodes.
- Whether the certificate SAN matches the hostname used by Jaeger.
- Whether every node to which the client might be routed has an address reachable by Jaeger.

In Kubernetes, URLs typically use internal Service DNS, for example:

~~~yaml
server_urls:
  - https://opensearch-cluster.observability.svc.cluster.local:9200
~~~

The namespace and Service name must match the actual cluster. If storage runs outside Kubernetes, use an internal DNS name or endpoint allowed from the Pod. Do not use the ephemeral IP of a storage Pod as a long-term endpoint.

Jaeger does not enable sniffing by default. Sniffing lets the client discover other nodes from a seed node, but it can fail if the cluster advertises internal addresses that Jaeger cannot reach, which commonly occurs in cloud environments or behind proxies. Only enable `sniffing.enabled` when all discovered node addresses are directly reachable from Jaeger.

## 7. Authentication, Permissions, and TLS

Jaeger's storage account needs sufficient permissions for both the write and read paths. Exact privileges depend on how indices and mappings are managed, but typically include:

- Checking version and connectivity information.
- Creating or updating index templates/mappings if `create_mappings` is enabled.
- Creating indices and writing span/service/dependency/sampling documents.
- Executing search queries and reading traces.
- Using configured aliases or indices if the cluster uses rollover.

Do not grant a superuser account to Jaeger if you can create a role scoped to the required indices and operations. Separate the cluster administration operator account from the Jaeger runtime account. With OpenSearch, use the corresponding role and index permissions; with Elasticsearch, use a role/API key following Elastic policies.

Jaeger v2.23 supports TLS and mTLS for connections from Collector/Ingester/Query to Elasticsearch and OpenSearch. Jaeger's authentication support matrix also lists basic, bearer token, and API key for these two backends. Use HTTPS, a trusted CA, and hostname verification in production. Only use `insecure_skip_verify` in isolated test environments, never to bypass certificate errors in production.

When using Kubernetes Secrets:

~~~yaml
volumes:
  - name: storage-credentials
    secret:
      secretName: jaeger-storage-credentials
  - name: storage-ca
    secret:
      secretName: storage-ca

containers:
  - name: jaeger
    volumeMounts:
      - name: storage-credentials
        mountPath: /run/secrets
        readOnly: true
      - name: storage-ca
        mountPath: /etc/jaeger/certs
        readOnly: true
~~~

The YAML snippet only illustrates how to mount files; merge it into the Pod template of your existing Jaeger workload and ensure the internal filenames match `password_file` and `ca_file`. Do not store plaintext passwords in values files or committed manifests.

## 8. Mapping, Index Templates, and Index Configuration

Jaeger needs appropriate mappings to store spans and search by service, operation, time, and tags. With Elasticsearch/OpenSearch, Jaeger creates index templates on startup if `create_mappings` is enabled (the default in the backend configuration). Therefore, a new cluster usually does not require a manual initialization step beyond installing and running the backend.

Basic index configuration example:

~~~yaml
indices:
  index_prefix: jaeger
  spans:
    shards: 3
    replicas: 1
  services:
    shards: 1
    replicas: 1
  dependencies:
    shards: 1
    replicas: 1
  sampling:
    shards: 1
    replicas: 1
~~~

The shard/replica values are examples for a lab environment. They are determined when an index is created; appropriate counts depend on trace volume, write rate, queries, node count, and HA policy. Do not copy example shard counts to production without sizing calculations. In a single-node cluster, replicas cannot be allocated, so health may stay `yellow`; that differs from a primary shard being down.

If index templates are managed outside Jaeger, set `create_mappings: false` after installing templates with the correct schema. Do not disable mapping creation before ensuring the required templates/indices are provisioned. Incorrect mappings can cause some spans to be rejected due to data type conflicts.

## 9. Rollover and Retention for Elasticsearch

Jaeger supports time-based indices, manual rollover, and Elasticsearch ILM:

| Management approach | How it works | When it fits |
| --- | --- | --- |
| Time-based (default) | Jaeger creates indices per day or hour | Labs and simple deployments |
| Manual rollover | Rollover tool creates indices and aliases; a scheduled job manages rollover/retention | Operators who want direct control |
| Elasticsearch ILM | Elasticsearch manages rollover and index deletion via policy | Deployments needing automated retention |

With ILM, Jaeger requires read/write aliases and templates prepared by the rollover initializer tool; in that setup `create_mappings: false` must be set. ILM is an Elasticsearch feature; do not apply an ILM configuration verbatim to OpenSearch. For OpenSearch, use the index/retention management mechanism supported by your OpenSearch version and the corresponding Jaeger configuration.

Retention must be calculated based on total span count, document size, replication, index overhead, and investigation window requirements. Deleting an index means traces in that time window can no longer be searched. Align trace data retention with incident response, audit, and storage cost requirements.

## 10. End-to-End Trace Write and Read Verification

After configuring storage:

1. Start Jaeger and check the logs to confirm `jaeger_storage`, the backend, and the query extension loaded successfully.
2. Confirm Jaeger can connect, authenticate, and read version information from the backend.
3. Send a test trace over OTLP gRPC 4317 or OTLP HTTP 4318.
4. Record the trace ID from the application or test data.
5. Verify that Jaeger indices appear in Elasticsearch/OpenSearch.
6. Search for the trace by ID in the Jaeger UI or Query API.
7. Search by service and operation to confirm auxiliary indices also work.
8. Send another trace with child spans to confirm complete trace data is written.

Do not only verify HTTP 200 at the OTLP receiver. The receiver may accept spans while the storage exporter fails during writing. Cross-check logs, exporter metrics, indices, and the ability to query back by trace ID.

Elasticsearch/OpenSearch has a delay between writing a document and that document appearing in search. A successful `_bulk` response confirms the backend received/wrote the document under the current durability mode; it does not guarantee the search index has refreshed immediately. With the default refresh interval of around one second, traces may require waiting briefly before appearing in search queries. Do not force a refresh after every write, as doing so reduces throughput.

Jaeger's Elasticsearch writer defaults to `write_mode` `async`: spans are placed into a buffer and the pipeline can proceed before bulk flush completes. Flush errors are logged/metered but are not propagated back to the sender that already received acceptance. `write_mode` `sync` waits for the `_bulk` response and returns an error when spans are not saved, at the cost of higher write latency. Choose the mode based on durability, throughput, and pipeline retry requirements.

## 11. Troubleshooting When Jaeger Cannot Connect to Storage

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Connection refused or timeout | Wrong URL/port, firewall, DNS, or Service not ready | Check from the Jaeger container/Pod, DNS, and NetworkPolicy |
| TLS handshake or x509 error | Untrusted CA, expired certificate, or SAN mismatch with hostname | Check `ca_file`, certificate chain, and URL |
| HTTP 401 | Incorrect username/password, token, or API key | Check secret mount and auth method |
| HTTP 403 | Account authenticates but lacks index/search permissions | Check roles and permissions on indices/templates |
| Backend version unrecognized | Proxy blocks root/ping, endpoint omits metadata, or unsupported backend | Check root endpoint, version, and release compatibility matrix |
| Jaeger starts but writes no spans | Exporter points to wrong backend name or bulk requests are rejected | Check `trace_storage`, exporter logs, and bulk responses |
| Indices exist but traces cannot be found | Query points to another backend, wrong alias/index prefix, or data not yet refreshed | Check `jaeger_query.storage.traces`, prefix, alias, and refresh timing |
| Mapping conflict or rejected documents | Attribute has inconsistent type or stale template | Check per-item errors in bulk responses and mappings |
| HTTP 429 | Backend overloaded or write queue experiencing back-pressure | Check thread pools, indexing pressure, shards, and throughput |
| Jaeger cannot reach nodes after sniffing | Cluster advertises internal node addresses unroutable from Jaeger | Disable sniffing or fix network/address advertisement |
| Search shows only recent data | Retention, time-based indices, or alias lookback does not cover older data | Check lifecycle/cleaner, aliases, and `max_span_age` |

When encountering a mapping conflict, do not delete the index to retry in production. Identify the conflicting field and data type, compare the template against the schema of the exact Jaeger release, and plan a reindex/migration if needed. Deleting indices can cause loss of historical trace data.

## 12. Pre-Production Verification Checklist

- [ ] Jaeger version and Elasticsearch/OpenSearch version are within the release's supported matrix.
- [ ] Jaeger Pod can reach all `server_urls` endpoints.
- [ ] TLS verifies CA, hostname, and certificate validity period.
- [ ] Jaeger account uses secrets and has least-privilege permissions.
- [ ] `jaeger_storage.backends` declares the correct backend type.
- [ ] `jaeger_storage_exporter.trace_storage` points to the correct backend.
- [ ] `jaeger_query.storage.traces` reads from the same backend the exporter writes to.
- [ ] Index prefix, templates, shards, and replicas match expected load.
- [ ] Retention/rollover mechanism is chosen and has an assigned operator/owner.
- [ ] A test trace can be sent and queried back by trace ID.
- [ ] Logs and metrics detect bulk write failures, 401/403, 429, and query failures.
- [ ] Backup/restore plan exists and storage cluster recovery has been tested.

## 13. Hands-On Exercise

Create a test Elasticsearch or OpenSearch cluster, then deploy Jaeger v2 with the corresponding storage backend.

Steps:

1. Record the backend version using the root endpoint and compare it against the Jaeger v2.23 matrix.
2. Check cluster health, nodes, and DNS from the environment where Jaeger will run.
3. Create an account with the required permissions, enable HTTPS, and provide the CA certificate to Jaeger.
4. Configure `jaeger_storage.backends.primary` using `elasticsearch` or `opensearch`.
5. Configure both `jaeger_storage_exporter.trace_storage` and `jaeger_query.storage.traces` to point to `primary`.
6. Start Jaeger and confirm the backend version is recognized.
7. Send an OTLP trace, record the trace ID, and look up the trace in the Jaeger UI.
8. Inspect Jaeger indices, mappings, and query permissions.
9. Test an invalid password, wrong CA, or insufficient permissions in the lab environment; inspect the logs and distinguish 401, 403, TLS, and network errors.
10. If using Elasticsearch, test time-based index mode and draft a rollover/ILM plan matching retention requirements.

Learners succeed when they can explain the role of the storage extension, distinguish Elasticsearch from OpenSearch, read the version matrix, configure a connection with TLS/auth, and verify the full path from OTLP ingest to trace querying in Jaeger.

## 14. References

- [Jaeger v2.23 – Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/): storage backends and storage selection.
- [Jaeger v2.23 – Elasticsearch](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/): supported versions, version auto-detection, configuration, write modes, mappings, rollover, and ILM.
- [Jaeger v2.23 – OpenSearch](https://www.jaegertracing.io/docs/2.23/storage/opensearch/): supported versions and API compatibility.
- [Jaeger v2.23 – Securing Jaeger](https://www.jaegertracing.io/docs/2.23/deployment/security/): TLS, mTLS, and backend authentication methods.
- [Jaeger v2.23 – config-elasticsearch.yaml](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-elasticsearch.yaml): release sample configuration.
- [Jaeger v2.23 – config-opensearch.yaml](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-opensearch.yaml): release sample OpenSearch configuration.
