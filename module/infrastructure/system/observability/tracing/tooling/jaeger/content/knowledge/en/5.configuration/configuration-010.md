# Organizing Configuration by Environment and Separating Secrets

Jaeger v2 is configured with a YAML file following the OpenTelemetry Collector format. Values that vary across environments—such as storage addresses, bind addresses, TLS certificates, and authentication credentials—should be separated from pipeline structure so the same Jaeger version can be deployed across personal machines, test environments, and production.

An operationally sound approach is to keep configuration structure in the YAML file, supply environment-specific values via environment variables or ConfigMaps, and provide passwords, tokens, and private keys through a secret management mechanism. Configuration files can be stored in Git as long as they contain no secret data; secrets must be managed with separate access controls and lifecycles.

## 1. How Jaeger v2 Loads Configuration

Jaeger v2 uses an explicit YAML configuration file:

~~~bash
jaeger --config /etc/jaeger/config.yaml
~~~

When running in a container, this file is usually mounted from a volume or ConfigMap into the container's filesystem. The configuration describes receivers, processors, connectors, exporters, and extensions; the `service` section enables extensions and wires components into pipelines.

Jaeger v2 does not use the Jaeger v1 style of configuration environment variables. For example, merely setting legacy variables like SPAN_STORAGE_TYPE or ES_SERVER_URLS does not automatically switch Jaeger v2 to an Elasticsearch configuration. Instead, YAML can reference environment variables using OpenTelemetry Collector syntax:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "${env:JAEGER_LISTEN_HOST:-0.0.0.0}:4317"
      http:
        endpoint: "${env:JAEGER_LISTEN_HOST:-0.0.0.0}:4318"
~~~

The expression **${env:JAEGER_LISTEN_HOST:-0.0.0.0}** reads JAEGER_LISTEN_HOST from the Jaeger process's environment. If the variable is unset or empty, the default value 0.0.0.0 is used to accept connections on the container's network interfaces. In a test environment requiring access only from the same machine, the variable can be set to 127.0.0.1 to bind to loopback.

Use **${env:VARIABLE}** when a value must be supplied by the environment. For non-sensitive parameters, the defaulted form **${env:VARIABLE:-default}** can be used. Never provide weak or public defaults for passwords, tokens, and private keys. Add mandatory checks at the deployment or startup layer so missing secrets fail the rollout early; do not rely solely on interpolation expressions to validate that a value is non-empty.

Jaeger v2 also supports the **--set** flag to override certain configuration values. This flag is useful for non-sensitive values such as bind addresses or log levels during testing. Avoid passing passwords via command-line arguments because process arguments can appear in shell history, process lists, or monitoring systems.

## 2. Separating Shared Configuration from Environment-Specific Values

Do not bundle storage addresses, service names, ports, log levels, and credentials into a single immutable file. Categorize configuration as follows:

| Group | Examples | Appropriate Management Location |
| --- | --- | --- |
| Pipeline structure | OTLP receiver, batch processor, storage exporter | Version-controlled and reviewed YAML file |
| Environment values | Elasticsearch endpoint, bind hostname, log level, certificate paths | Environment variables, ConfigMap, or environment-specific config file |
| Secrets | Username/password, token, private key, client certificate | Secret store, Kubernetes Secret, or Docker Compose secret |
| Operational settings | CPU, memory, replicas, probes, Service ports | Environment deployment manifests |

Two common organizational patterns exist:

- **One YAML template with environment value sets:** keep the pipeline identical and swap endpoints, backend names, or certificate paths via environment variables. This reduces structural drift across dev, test, and production.
- **Separate YAML files per environment:** suitable when pipelines, sampling, storage, or protocols genuinely differ. Files should still share component naming conventions and undergo change review like source code.

Example environment matrix:

| Parameter | Development | Test/Staging | Production |
| --- | --- | --- | --- |
| Storage | Memory or dedicated dev Elasticsearch | Shared testing storage | Durable storage cluster with redundancy |
| OTLP receiver | Bind loopback only if running locally | Bind within cluster network | Bind internally, restricted by NetworkPolicy |
| Log level | debug when investigating | info | info or warn per policy |
| Sampling | Keep more traces for testing | Sized for test load | Sized for telemetry budget and operational needs |
| TLS | HTTP acceptable on isolated local machine | TLS matching staging setup | TLS and authentication for applicable connections |
| Secrets | Separate test values | Staging secrets | Managed and rotated production secrets |

Never reuse passwords, tokens, or certificates across environments. If staging needs access to an external service, issue a dedicated least-privilege identity instead of copying production credentials.

## 3. YAML Template Using Environment Variables

The example below illustrates Jaeger all-in-one receiving traces over OTLP, writing to Elasticsearch, and serving Jaeger Query/UI. The backend name **primary** is declared once in jaeger_storage and referenced by both the query extension and storage exporter.

~~~yaml
service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]

extensions:
  jaeger_query:
    storage:
      traces: primary

  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls:
            - "${env:ES_ENDPOINT:-http://elasticsearch:9200}"
          auth:
            basic:
              username: "${env:ES_USERNAME}"
              password: "${env:ES_PASSWORD}"

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "${env:JAEGER_LISTEN_HOST:-0.0.0.0}:4317"
      http:
        endpoint: "${env:JAEGER_LISTEN_HOST:-0.0.0.0}:4318"

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
~~~

In this configuration:

- **ES_ENDPOINT** is the Elasticsearch cluster address. The default value suits only a test network with a service named elasticsearch.
- **ES_USERNAME** and **ES_PASSWORD** are authentication credentials supplied at runtime.
- **JAEGER_LISTEN_HOST** determines the bind address for both OTLP protocols.
- **primary** is the logical backend name; query and exporter both reference this exact name.

This is a sample connecting to Elasticsearch using Basic authentication. Add TLS, CA certificates, timeouts, and backend settings appropriate for the real environment. Never enable certificate-verification bypass options in production to work around TLS errors; install the right CA and ensure hostnames match the issued certificate.

## 4. Distinguishing Compose Variables from Jaeger Variables

When running Jaeger with Docker Compose, two distinct interpolation stages occur:

1. **Docker Compose** reads variables from the shell, default .env file, or file specified via --env-file to substitute expressions inside compose.yaml.
2. **Jaeger v2** reads environment variables passed into the container and expands **${env:NAME}** expressions inside Jaeger's YAML file.

The two syntaxes serve different purposes. Compose normally uses **${ES_ENDPOINT}**; Jaeger's YAML uses **${env:ES_ENDPOINT}**. A Compose .env file does not automatically become the container's environment. For Jaeger to see a value, Compose must pass that value via the service's environment or env_file field.

Example compose.yaml:

~~~yaml
services:
  jaeger:
    image: jaegertracing/jaeger:2.23.0
    command: ["--config", "/etc/jaeger/config.yaml"]
    environment:
      ES_ENDPOINT: "${ES_ENDPOINT:-http://elasticsearch:9200}"
      ES_USERNAME: "${ES_USERNAME:?ES_USERNAME is required}"
      ES_PASSWORD: "${ES_PASSWORD:?ES_PASSWORD is required}"
      JAEGER_LISTEN_HOST: "0.0.0.0"
    volumes:
      - ./config/jaeger.yaml:/etc/jaeger/config.yaml:ro
    ports:
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"
      - "127.0.0.1:16686:16686"
~~~

Create a .env.dev file next to compose.yaml to supply values specific to the developer machine, then run:

~~~bash
docker compose --env-file .env.dev config
docker compose --env-file .env.dev up -d
~~~

The expressions **${ES_USERNAME:?ES_USERNAME is required}** and **${ES_PASSWORD:?ES_PASSWORD is required}** cause Compose to stop if required variables are not supplied. This prevents starting Jaeger with an empty string or an insecure default password.

The .env.dev file should contain only low-privilege test credentials, must be excluded from Git, and must have restricted read permissions on the developer machine. Never use this file as a production secret store. Note that **docker compose config** can print the post-interpolation configuration, including sensitive values; treat its output as confidential data and do not paste it verbatim into tickets, build logs, or chat.

## 5. Separating Secrets from Config with Docker Compose

Docker Compose provides a secrets mechanism to deliver a secret file strictly to declared services. Secrets are mounted inside containers under **/run/secrets/secret_name**. Example:

~~~yaml
services:
  jaeger:
    image: jaegertracing/jaeger:2.23.0
    command: ["--config", "/etc/jaeger/config.yaml"]
    volumes:
      - ./config/jaeger.yaml:/etc/jaeger/config.yaml:ro
    secrets:
      - es_password

secrets:
  es_password:
    file: ./secrets/es_password.txt
~~~

Compose grants the secret file only to the Jaeger service; other containers cannot read the secret unless declared. For Linux containers, the file appears inside the container at **/run/secrets/es_password**. Place source files outside Git-tracked directories and restrict host file permissions.

One caveat when using Jaeger v2: the Elasticsearch storage configuration in the example accepts the password via the string field **password**, while **${env:ES_PASSWORD}** reads an environment variable. Mounting a Compose secret does not automatically create an ES_PASSWORD environment variable. Some images support a **_FILE** variable convention, but that is not universal Jaeger v2 behavior. To consume secret files directly, you need a startup wrapper or secret integration explicitly designed to feed values to the Jaeger process; verify that integration in the image and backend in use. Do not assume declaring `secrets` automatically makes the `password` field read from the file.

When using environment variables to pass secrets in development, understand that values remain in the process environment and can be exposed through diagnostic tools or logs. In production, prefer a secret manager or deployment mechanism with controlled access, lifecycle, and credential rotation.

## 6. Supplying Config and Secrets in Kubernetes

In Kubernetes, ConfigMaps fit non-sensitive configuration files; Secrets hold passwords, tokens, and keys. A Pod can mount a ConfigMap as a YAML file and pull credential values from a Secret via **secretKeyRef**.

Example container configuration inside a Deployment:

~~~yaml
spec:
  containers:
    - name: jaeger
      image: jaegertracing/jaeger:2.23.0
      args:
        - --config
        - /etc/jaeger/config.yaml
      env:
        - name: ES_ENDPOINT
          value: "https://elasticsearch.monitoring.svc:9200"
        - name: ES_USERNAME
          valueFrom:
            secretKeyRef:
              name: jaeger-storage-auth
              key: username
        - name: ES_PASSWORD
          valueFrom:
            secretKeyRef:
              name: jaeger-storage-auth
              key: password
      volumeMounts:
        - name: jaeger-config
          mountPath: /etc/jaeger
          readOnly: true
  volumes:
    - name: jaeger-config
      configMap:
        name: jaeger-config
~~~

This is an excerpt of a Pod template assuming ConfigMap **jaeger-config** contains **config.yaml** and Secret **jaeger-storage-auth** already exists in the same namespace. The YAML file inside the ConfigMap uses **${env:ES_USERNAME}** and **${env:ES_PASSWORD}** as in the previous example. The Secret is injected into the container environment so Jaeger expands those expressions at startup.

If Elasticsearch requires TLS, mount the CA certificate or client certificate into a read-only volume. Paths in Jaeger configuration must match the actual mountPath. Public CA certificates can be managed in a ConfigMap per organizational policy; private keys and client certificates must be protected as secrets.

The example above only illustrates wiring a ConfigMap and Secret. Real manifests must declare appropriate Deployment, Service, readiness/liveness probes, resources, and network policies. Never put real passwords in manifest files committed to a repository. Commands creating Secrets can read from secure files or a secret deployment system; never write secret contents into command history or pipeline logs.

## 7. Protecting Kubernetes Secrets

Kubernetes Secrets hold sensitive data, yet default Base64 encoding in manifests is not cryptographic protection. Additional safeguards are required:

- Enable encryption at rest for Secret data in etcd.
- Restrict RBAC: only workloads and operators that genuinely need them should read Secrets.
- Avoid granting broad `list` or `watch` permissions on Secrets, as those permissions can allow reading multiple secrets across a namespace.
- Isolate namespaces or identities across systems and environments with different trust levels.
- Mount secrets only into containers that need them; use read-only volumes and restrict file permissions where possible.
- Never log environment variables, secret files, interpolated configurations, or authentication credentials.
- Use dedicated credentials for collector/query with least-privilege storage permissions.

Kubernetes supports delivering Secrets via environment variables or volumes. With environment variables, values already loaded into a container do not automatically change inside a running process after the Secret is updated; recreating the Pod is usually required for the process to pick up new values. Secret volumes can be updated via kubelet synchronization, yet the application must still support rereading the file. Do not assume Jaeger automatically reloads all YAML or credentials when files change; perform a controlled rollout after rotating secrets.

## 8. Managing TLS and File Paths

Secrets are not limited to usernames and passwords. Client certificates, private keys, CA certificates, receiver authentication tokens, and inter-component credentials must also be managed.

For backends supporting TLS, Jaeger configuration can reference a CA file mounted inside the container:

~~~yaml
jaeger_storage:
  backends:
    primary:
      elasticsearch:
        server_urls:
          - "https://elasticsearch.monitoring.svc:9200"
        tls:
          ca_file: /etc/jaeger/certs/ca.crt
~~~

If the connection requires mutual TLS, configure client certificate and private key fields supported by the storage component. Mount private keys from a secret volume read-only and restrict which containers have access. Never embed PEM contents directly in YAML or images.

Distinguish paths inside the container from paths on the host machine. For example, if a host file resides at **./certs/ca.crt** and is mounted to **/etc/jaeger/certs/ca.crt**, Jaeger sees only the path inside the container. In Kubernetes, paths depend on the Secret volume's mountPath. Wrong paths or missing files usually cause the storage component to fail at initialization or when opening a TLS connection.

## 9. Verifying Configuration and Rotating Secrets

A deployment procedure should include these steps:

1. Check the YAML file and component/backend names referenced by both query and exporter.
2. Check that required variables are supplied inside the right container or Pod.
3. Verify ConfigMap, Secret, and volume mounts have the right namespace, key names, and paths.
4. Run the configuration in a test environment with the matching Jaeger version and backend.
5. Inspect startup logs, OTLP receiver, storage exporter, and query API; never print secret values.
6. After changing configuration or credentials, roll out Jaeger processes and confirm reconnection succeeds.

Reference operational commands:

~~~bash
docker compose config
docker compose logs --tail=100 jaeger
kubectl get configmap jaeger-config
kubectl get secret jaeger-storage-auth
kubectl rollout restart deployment/jaeger
kubectl rollout status deployment/jaeger
~~~

Never run **kubectl get secret -o yaml** or similar commands to share output containing secret data. Inspect existence and metadata when needed; never decode and paste contents into tickets. With **docker compose config**, remember that interpolated output can contain passwords if variables are passed into Compose.

When rotating an Elasticsearch password:

- Create new least-privilege credentials and update the secret store.
- Supply the new values to Jaeger via the deployment environment.
- Roll out Jaeger Pods or containers so processes read the new values.
- Check connection logs, send a new test trace, and verify query reads the trace.
- Revoke the old credentials once all processes have switched over.

For TLS certificates, track both expiration dates and CA chains. Replacing a certificate file without restarting or reloading the process may leave connections using the old certificate. Schedule rotations and re-verify TLS after every change.

## 10. Common Configuration Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Jaeger ignores Jaeger v1-style environment variables | Using legacy variable names instead of YAML config | Move settings into YAML and use ${env:NAME} interpolation |
| Values in .env do not appear in container | .env only serves Compose interpolation, not passed via environment/env_file | Explicitly declare variables in service or use appropriate env_file |
| Jaeger cannot connect to Elasticsearch | Wrong endpoint variable, missing credentials, or DNS unresolved | Check ES_ENDPOINT, permissions, DNS, and exporter/storage logs |
| Authentication errors after deployment | Secret missing key, wrong namespace, or value not loaded into process | Check secretKeyRef, key name, and Pod rollout |
| TLS or untrusted certificate errors | Wrong CA path, missing mount, or hostname does not match certificate | Check ca_file, volumeMount, and certificate SANs |
| New secret has not taken effect | Container retains old environment or process has not reread file | Roll out Jaeger after updating the secret |
| Credentials appear in logs or output | Printed post-interpolation config, environment, or secret | Scrub sensitive output per policy, restrict log access, and rotate exposed credentials |
| Query misses traces after switching environments | Collector writes and query reads two different backends | Confirm consistent backend names and storage endpoints |

## 11. Hands-on Exercise

Create a YAML file for Jaeger v2 with an OTLP receiver, batch processor, Elasticsearch storage exporter, and query extension. Put the Elasticsearch endpoint and bind address into environment variables; use required variables for username and password. Test running it in Docker Compose with a development value set, then switch endpoint and credentials to a staging set without editing the pipeline structure.

Next, mount the YAML file via a ConfigMap in Kubernetes and supply username/password via a Secret. Confirm Jaeger starts, receives OTLP traces, and queries traces in the UI. Replace the password with new credentials, roll out the Deployment, and verify the exporter reconnects. Finally, audit the repository and logs to ensure no real secret values were recorded.

The expected outcome is that learners can distinguish the Jaeger configuration file from process environment variables, organize values by environment, supply secrets to Compose/Kubernetes, protect TLS certificates, and perform credential rotation without losing configuration control.

## 12. References

- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): YAML files, environment variable interpolation, and storage/query extension settings.
- [Jaeger v2.23 – Deployment](https://www.jaegertracing.io/docs/2.23/deployment/): loading config files, running containers, and operating Jaeger.
- [OpenTelemetry Collector – Configuration](https://opentelemetry.io/docs/collector/configuration/): pipeline structure, environment variable expansion, and config providers.
- [Docker Compose – Environment variables](https://docs.docker.com/compose/how-tos/environment-variables/): interpolation, env_file, and environment variable precedence.
- [Docker Compose – Secrets](https://docs.docker.com/compose/how-tos/use-secrets/): per-service secrets delivery and container file mounts.
- [Kubernetes – Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): using Secrets via volumes or environment variables and protecting data.
- [Kubernetes – Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): encryption at rest, RBAC, and access restrictions.
