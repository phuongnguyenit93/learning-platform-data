# Collecting HTTP, MQTT, Kafka, and Device Data with Plugins

> **Chapter:** Collection with Telegraf  
> **Scope:** Choosing and configuring Telegraf input plugins to collect metrics from HTTP APIs/webhooks, MQTT brokers, Apache Kafka, and industrial/network devices such as Modbus PLCs, OPC UA, and SNMP. The focus is on receiving payloads, choosing parsers, mapping metrics, preserving timestamps, handling connections, and validating inputs before forwarding data to InfluxDB.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish HTTP polling (`inputs.http`) from HTTP listener (`inputs.http_listener_v2`), MQTT subscription, and Kafka consumer group.
2. Select the right plugin according to how the source emits data: poll, push, publish/subscribe, event stream, register, or OID.
3. Choose parsers matching payload formats: Influx line protocol, JSON, JSON v2, XPath JSON, CSV, Prometheus, and other formats.
4. Map measurements, tags, fields, and timestamps; avoid type loss, wrong units, wrong event time, and unstable schemas.
5. Configure Modbus, OPC UA, and SNMP with accurate addresses, data types, byte order, namespaces, security, and collection intervals.
6. Understand MQTT QoS, Kafka consumer groups/offsets, and Telegraf metric tracking; design suitable duplicate/replay handling.
7. Test inputs, handle connection/parse errors, monitor latency, and secure endpoints/credentials.

**Role of Telegraf:** Input plugins retrieve bytes/messages/registers; parsers convert payloads into metrics; processors can normalize/filter; output plugins forward metrics to InfluxDB or other systems. Telegraf is not a message broker and does not keep copies of raw payloads as long-term storage. If raw payload auditing is needed, store it in a broker, object storage, or log platform.

## 2. Choosing Plugins by How Data Is Emitted

~~~mermaid
flowchart LR
    A["HTTP API"] --> P["Telegraf input"]
    B["Webhook / HTTP push"] --> P
    C["MQTT broker"] --> P
    D["Kafka topic"] --> P
    E["PLC / Modbus / OPC UA"] --> P
    F["Router / switch / SNMP"] --> P
    P --> Q["Parser"]
    Q --> M["Metric: measurement + tags + fields + time"]
    M --> R["Processors / filters"]
    R --> O["Output plugin"]
    O --> I["InfluxDB"]
~~~

| Source | Plugin | Operation Mode | When Appropriate |
|---|---|---|---|
| REST API, metrics endpoint | `inputs.http` | Polling | Telegraf actively reads state on a schedule |
| Webhook, application push | `inputs.http_listener_v2` | Service listener | Source sends events when changes occur |
| MQTT broker | `inputs.mqtt_consumer` | Service subscriber | IoT telemetry, sensors, topic-based messages |
| Apache Kafka | `inputs.kafka_consumer` | Service consumer group | Event streams with backlog retention and partitions |
| PLC/power meter | `inputs.modbus` | Polling | Reading coils and registers over TCP/serial |
| OPC UA server | `inputs.opcua` | Client subscription/reader | Industrial data with node IDs and timestamps |
| Router, switch, UPS | `inputs.snmp` | Polling | Reading individual OIDs or interface/system tables |

### 2.1. Polling Inputs and Service Inputs

| Group | Examples | Role of `interval` |
|---|---|---|
| Polling | HTTP, Modbus, SNMP | Usually governs gather cadence; plugins can specify per-plugin intervals |
| Service input | HTTP listener, MQTT consumer, Kafka consumer | Does not control incoming message rate; service runs continuously |
| Subscription | OPC UA | Server pushes notifications per subscription/publishing settings |

Do not set a 1-second interval on MQTT/Kafka expecting the broker to send messages every second. Message rate is governed by publishers/brokers; Telegraf exposes dedicated settings for reconnects, keepalive, queues, and undelivered message limits.

## 3. Parsers and Metric Mapping

A Telegraf metric has four components:

~~~text
measurement + tags + fields + timestamp
~~~

Example:

~~~text
factory_sensor,site=hcm,device_id=s17 temperature_c=28.6,humidity_pct=61.5,online=true 1735689600000000000
~~~

| Component | Example | Role |
|---|---|---|
| Measurement | `factory_sensor` | Groups observations sharing structure |
| Tags | `site`, `device_id` | Dimensions for identification/filtering/grouping |
| Fields | `temperature_c`, `humidity_pct`, `online` | Measured values and states |
| Timestamp | Epoch nanoseconds | Observation time |

Input plugins usually accept a `data_format` option; the parser decides which keys become tags, which become fields, and where the timestamp originates. If no timestamp is configured in the parser, Telegraf typically assigns the **payload read/receive time**. For data delayed in transit through a broker, receive time is not necessarily when the sensor measured it.

### 3.1. Choosing a Parser

| Parser | Source / Fit | Notes |
|---|---|---|
| `influx` | Payload already in Influx line protocol | Preserves measurement/tags/fields/time explicitly |
| `json` | Flat JSON | Numeric values become floats; strings/booleans are dropped unless configured via `tag_keys` or `json_string_fields` |
| `json_v2` | JSON needing explicit path selection and type casting | GJSON paths; supports field/tag/object blocks |
| `xpath_json` | Nested JSON, arrays | XPath 1.0; current documentation recommends this for new configs, especially arrays |
| `csv` | Tabular data | Requires declaring columns, types, tags, and timestamp |
| `prometheus` | Prometheus exposition | Preserves metric/label/counter semantics |
| `value` | Single scalar value | Requires selecting data type and measurement |
| `grok`, `logfmt`, `avro`, `protobuf`, `xml` | Logs/messages/binary | Pick parser matching source encoding |

### 3.2. Mapping Rules

- Tags are stable dimensions like `site`, `device_id`, `line`, `interface`; fields are measurements/states like `temperature_c`, `voltage_v`, `error_count`.
- Include units in field keys; do not write `temperature` as Celsius sometimes and Fahrenheit other times.
- Keep field types consistent. Parsers should cast types explicitly if sources mix numbers and strings.
- If a payload contains multiple sensors in an array, emit one metric per element and keep sensor identity as a tag.
- Avoid storing entire JSON blobs as a single string field if aggregation is needed; also avoid turning every measurement into a tag.
- Preserve source timestamps if they represent event time needed for analysis; never overwrite them with Telegraf receive time when replaying historical data.

### 3.3. Timestamps and Precision

Telegraf can parse timestamps from payloads or use gather time. For Unix timestamps, specify `unix`, `unix_ms`, `unix_us`, or `unix_ns` accurately. For instance, `1709572232123` is milliseconds; parsing it as seconds lands points at the wrong time. Unix epochs are UTC; local time strings without offsets require explicit timezone/layout settings.

## 4. HTTP Polling — Reading REST APIs

`inputs.http` actively queries one or more URLs and parses responses. Use it for gateways, apps, or devices exposing metrics endpoints.

Example payload:

~~~json
{
  "gateway": {"name": "gw-hcm-01", "site": "hcm"},
  "timestamp": 1735689600,
  "sensors": [
    {"id": "s17", "temp": 28.6, "humidity": 61.5, "active": true},
    {"id": "s18", "temp": 29.1, "humidity": 60.8, "active": true}
  ]
}
~~~

`xpath_json` configuration producing one metric per sensor:

~~~toml
[[inputs.http]]
  urls = ["https://gateway.example.internal/api/v1/sensors"]
  method = "GET"
  timeout = "5s"
  token = "INJECT_API_TOKEN_FROM_SECRET_STORE"
  data_format = "xpath_json"

  [[inputs.http.xpath]]
    metric_selection = "/sensors/*"
    metric_name = "string('factory_sensor')"
    timestamp = "/timestamp"
    timestamp_format = "unix"

    [inputs.http.xpath.tags]
      device_id = "id"
      site = "/gateway/site"

    [inputs.http.xpath.fields]
      temperature_c = "number(temp)"
      humidity_pct = "number(humidity)"
      online = "active = 'true'"
~~~

Expected output:

~~~text
factory_sensor,device_id=s17,site=hcm humidity_pct=61.5,online=true,temperature_c=28.6 1735689600000000000
factory_sensor,device_id=s18,site=hcm humidity_pct=60.8,online=true,temperature_c=29.1 1735689600000000000
~~~

`metric_selection = "/sensors/*"` selects each array element. Selecting `/sensors` picks the container node, causing relative queries like `id` and `temp` to return nothing.

### 4.1. HTTP Polling: Timeouts, Auth, and Rate Limits

- Choose intervals based on data change frequency and API limits; do not poll every second if the source updates once per minute.
- Set `timeout` within the gather budget; many URLs/endpoints can push gather time past `interval`.
- Use bearer tokens, Basic Auth, OAuth2, or cookie auth as supported by the source; Telegraf's HTTP input supports secret stores for credentials.
- Configure TLS CA/client certificates when needed; never disable TLS verification to work around certificate errors.
- Handle HTTP 429, 5xx, timeouts, and schema-invalid responses; monitor request errors.
- If an API paginates, design how to fetch all pages; do not assume the plugin understands arbitrary pagination conventions.

## 5. HTTP Listener — Receiving Webhooks and Push Data

`inputs.http_listener_v2` exposes an HTTP service so external apps can POST payloads actively. Use when sources emit events only on change or when continuous polling is undesirable.

### 5.1. Receiving Line Protocol

~~~toml
[[inputs.http_listener_v2]]
  service_address = "tcp://127.0.0.1:8080"
  paths = ["/telegraf"]
  methods = ["POST"]
  http_success_code = 204
  read_timeout = "10s"
  write_timeout = "10s"
  data_format = "influx"
~~~

Test request:

~~~bash
curl --include --request POST \
  'http://127.0.0.1:8080/telegraf' \
  --header 'Content-Type: text/plain' \
  --data-binary 'factory_sensor,site=hcm,device_id=s17 temperature_c=28.6,online=true'
~~~

HTTP 204 here is an acknowledgment from the **Telegraf listener**, not an ACK from the InfluxDB output nor proof of durable storage. If the downstream output fails later, you cannot assume the request was durably written to InfluxDB.

### 5.2. Receiving JSON and Securing the Listener

You can switch `data_format` to `json_v2` or `xpath_json` based on payload structure. Flat JSON example:

~~~toml
[[inputs.http_listener_v2]]
  service_address = "tcp://127.0.0.1:8080"
  paths = ["/webhook"]
  methods = ["POST"]
  basic_username = "INJECT_WEBHOOK_USER"
  basic_password = "INJECT_WEBHOOK_PASSWORD"
  data_format = "json_v2"

  [[inputs.http_listener_v2.json_v2]]
    measurement_name = "machine_event"
    [[inputs.http_listener_v2.json_v2.tag]]
      path = "site"
    [[inputs.http_listener_v2.json_v2.tag]]
      path = "device_id"
    [[inputs.http_listener_v2.json_v2.field]]
      path = "severity"
      type = "int"
    [[inputs.http_listener_v2.json_v2.field]]
      path = "temperature_c"
      type = "float"
~~~

The listener is a service input; `interval` does not dictate when webhooks arrive. If exposed on a network, configure TLS or place it behind a reverse proxy/API gateway, restrict allowed network sources, authenticate clients, and bound body size. Never expose unauthenticated endpoints to the Internet.

If Telegraf needs to act as a proxy/relay compatible with InfluxDB v1/v2 write APIs, documentation recommends dedicated `influxdb_listener` or `influxdb_v2_listener` plugins; do not treat the generic HTTP listener as an automatic reverse proxy.

## 6. MQTT Consumer — Receiving Telemetry from a Broker

`inputs.mqtt_consumer` subscribes to topics on an MQTT broker and parses messages according to `data_format`. This is a continuous service input.

Example topics:

~~~text
sensors/hcm/s17/telemetry
sensors/hcm/s18/telemetry
sensors/hn/s21/telemetry
~~~

Payload:

~~~json
{
  "temperature_c": 28.6,
  "humidity_pct": 61.5,
  "online": true,
  "event_time": 1735689600
}
~~~

### 6.1. MQTT + JSON v2 Configuration

~~~toml
[[inputs.mqtt_consumer]]
  servers = ["ssl://mqtt.example.internal:8883"]
  topics = ["sensors/+/+/telemetry"]
  client_id = "telegraf-factory-sensors"
  qos = 1
  persistent_session = true
  topic_tag = "mqtt_topic"
  max_reconnect_interval = "30s"
  max_undelivered_messages = 1000
  tls_ca = "/etc/telegraf/certs/mqtt-ca.pem"
  username = "INJECT_MQTT_USER"
  password = "INJECT_MQTT_PASSWORD"
  data_format = "json_v2"

  [[inputs.mqtt_consumer.json_v2]]
    measurement_name = "factory_sensor"
    timestamp_path = "event_time"
    timestamp_format = "unix"
    [[inputs.mqtt_consumer.json_v2.field]]
      path = "temperature_c"
      type = "float"
    [[inputs.mqtt_consumer.json_v2.field]]
      path = "humidity_pct"
      type = "float"
    [[inputs.mqtt_consumer.json_v2.field]]
      path = "online"
      type = "bool"
~~~

`mqtt_topic` stores the full topic as a tag. To extract site/device from the topic, configure `topic_parsing` instead of forcing dashboards to parse strings:

~~~toml
[[inputs.mqtt_consumer]]
  servers = ["ssl://mqtt.example.internal:8883"]
  topics = ["sensors/+/+/telemetry"]
  client_id = "telegraf-factory-sensors"
  qos = 1
  persistent_session = true
  data_format = "influx"

  [[inputs.mqtt_consumer.topic_parsing]]
    topic = "sensors/+/+/telemetry"
    measurement = "_/_/_/_"
    tags = "_/site/device_id/_"
~~~

This `topic_parsing` example assumes an **Influx line protocol** payload. `_` ignores a segment; `+` is a single-level wildcard and `#` is a multi-level wildcard in MQTT subscriptions. If topics gain extra segments, update the pattern and mapping accordingly.

### 6.2. QoS and Persistent Sessions

| MQTT QoS | Protocol Semantics | Trade-offs |
|---|---|---|
| 0 | At most once | Minimal overhead; messages can be lost on link failure |
| 1 | At least once | Duplicate deliveries possible; consumers must handle duplicates |
| 2 | Exactly once in MQTT protocol exchange | More handshakes; does not guarantee exactly-once from publisher through Telegraf to InfluxDB |

To keep receiving messages queued while Telegraf is offline, use a stable `client_id`, enable `persistent_session = true`, use QoS 1 or 2 on both publisher and subscriber, and size `max_undelivered_messages` to align with output batches. Persistent sessions preserve initial subscriptions; changing topics may require a planned new session/client ID.

The plugin supports metric tracking: messages are only ACKed to the broker once their metrics are delivered to internal outputs. This lowers message loss risk if Telegraf stops mid-flight, though redeliveries/duplicates can happen if an output writes successfully before the ACK completes. InfluxDB does not participate in two-phase exactly-once transactions with MQTT brokers.

## 7. Kafka Consumer — Reading Event Streams via Consumer Groups

`inputs.kafka_consumer` consumes messages from Kafka topics in a consumer group. Multiple Telegraf instances sharing a group split partitions; separate groups read the same topic independently.

~~~text
Kafka topic: factory.telemetry
  partition 0 ──> Telegraf A
  partition 1 ──> Telegraf B
  partition 2 ──> Telegraf A
  partition 3 ──> Telegraf B
~~~

With 8 partitions and 12 Telegraf instances in the same group, at most 8 consumers receive partitions at once; surplus instances remain idle without partitions. Parallel scaling is bounded by partition count and processing speed.

### 7.1. Kafka + JSON v2 Configuration

Message:

~~~json
{
  "device": "press-04",
  "line": "assembly-2",
  "temperature_c": 76.2,
  "vibration": 0.41,
  "event_time": 1735689600
}
~~~

Configuration:

~~~toml
[[inputs.kafka_consumer]]
  brokers = ["kafka-1.example.internal:9093", "kafka-2.example.internal:9093"]
  topics = ["factory.telemetry"]
  consumer_group = "telegraf-influx-sensors"
  offset = "oldest"
  topic_tag = "kafka_topic"
  max_message_len = 1000000
  max_undelivered_messages = 1000
  enable_tls = true
  tls_ca = "/etc/telegraf/certs/kafka-ca.pem"
  sasl_username = "INJECT_KAFKA_USER"
  sasl_password = "INJECT_KAFKA_PASSWORD"
  sasl_mechanism = "SCRAM-SHA-512"
  data_format = "json_v2"

  [[inputs.kafka_consumer.json_v2]]
    measurement_name = "factory_event"
    timestamp_path = "event_time"
    timestamp_format = "unix"
    [[inputs.kafka_consumer.json_v2.tag]]
      path = "device"
    [[inputs.kafka_consumer.json_v2.tag]]
      path = "line"
    [[inputs.kafka_consumer.json_v2.field]]
      path = "temperature_c"
      type = "float"
    [[inputs.kafka_consumer.json_v2.field]]
      path = "vibration"
      type = "float"
~~~

`offset = "oldest"` applies only when the consumer group has **no committed offset yet**; once committed, Kafka resumes from the stored offset. `newest` skips existing backlog when no offset exists and starts from new records.

### 7.2. Tracking and Backlog

The Kafka input supports metric tracking. Telegraf can wait for metrics to reach outputs before committing/ACKing messages to the broker, letting incomplete messages be re-read after an agent stop. `max_undelivered_messages` caps messages read but not yet confirmed by outputs.

Tune this alongside `metric_batch_size`, `flush_interval`, output latency, retries, and rebalance intervals. Setting it too large raises buffer memory and write pressure; setting it too low can prevent batches from filling efficiently.

Tracking does not provide end-to-end exactly-once semantics. If InfluxDB accepted the data but Telegraf stopped before ACK/offset commit completed, Kafka can redeliver the message. Keep event timestamps deterministic, include source IDs/sequences, and reconcile duplicates if required by business logic.

## 8. Industrial Device Collection: Modbus

`inputs.modbus` reads registers from PLCs, power meters, or VFDs via Modbus TCP, RTU over TCP, ASCII over TCP, or serial RTU/ASCII.

### 8.1. Modbus TCP Configuration

~~~toml
[[inputs.modbus]]
  name = "power_meter"
  controller = "tcp://192.0.2.10:502"
  transmission_mode = "TCP"
  slave_id = 1
  timeout = "1s"
  configuration_type = "register"

  holding_registers = [
    { name = "voltage_v", byte_order = "AB", data_type = "FIXED", scale = 0.1, address = [0] },
    { name = "energy_kwh", byte_order = "ABCD", data_type = "FIXED", scale = 0.001, address = [5, 6] },
  ]

  input_registers = [
    { name = "current_a", byte_order = "ABCD", data_type = "FIXED", scale = 0.001, address = [1, 2] },
  ]
~~~

Register addresses, slave ID, byte order, data type, and scale **must come from the exact device manual**. Some vendors use 1-based addressing while configs use 0-based; being off by one register reads the wrong quantity without raising a connection error.

| Parameter | Meaning | Common Errors |
|---|---|---|
| `controller` | TCP endpoint or serial device | Wrong IP/port, COM/tty path, serial access permissions |
| `slave_id` | Device bus address | Reading wrong slave or non-existent ID |
| `register`/`address` | Coil, discrete, holding, or input register | Mixing up register regions or offsets |
| `data_type` | `INT16`/`UINT16`/`INT32`/`FLOAT32`/`FIXED`... | Misinterpreting bit patterns |
| `byte_order` | Byte/word order such as `AB`, `ABCD`, `DCBA` | Wildly large or nonsensical negative values |
| `scale` | Converts raw integer to engineering units | Recording `2300` instead of `230.0` V |
| `timeout`/retries | Timeout limit and retry count | Gather exceeding `interval` |

The Modbus plugin supports multiple `configuration_type` modes such as `register`, `request`, and `metric`; **do not mix configuration styles** within the same instance. If you need multiple slave IDs or grouped requests, pick the config mode supported by your release.

## 9. Industrial Device Collection: OPC UA

`inputs.opcua` connects to an OPC UA server and subscribes to declared nodes. Unlike Modbus register polling, OPC UA provides namespaces/node IDs, sessions, security policies/modes, certificates, and server/source timestamps.

~~~toml
[[inputs.opcua]]
  endpoint = "opc.tcp://plc01.example.internal:4840"
  name = "plc_telemetry"
  connect_timeout = "5s"
  request_timeout = "10s"
  session_timeout = "20m"
  security_policy = "Basic256Sha256"
  security_mode = "SignAndEncrypt"
  auth_method = "Certificate"
  certificate = "/etc/telegraf/certs/telegraf-client.pem"
  private_key = "/etc/telegraf/certs/telegraf-client-key.pem"
  remote_certificate = "/etc/telegraf/certs/plc-server.pem"
  timestamp = "source"

  [[inputs.opcua.nodes]]
    name = "temperature_c"
    id = "ns=2;s=Line1.Temperature"
    default_tags = {site = "hcm", device_id = "plc01"}

  [[inputs.opcua.nodes]]
    name = "motor_speed_rpm"
    id = "ns=2;s=Line1.MotorSpeed"
    default_tags = {site = "hcm", device_id = "plc01"}
~~~

`id` must be taken from an OPC UA browser/server, not guessed from display names. You can combine `namespace_uri` with identifier for more stable references when namespace indices shift between server instances.

The plugin supports `gather` (Telegraf receive time), `server` (server-supplied), and `source` (source-supplied) timestamps. For historical data or events requiring exact measurement time, validate timestamps first and then select `server`/`source`. If no certificate/key is configured, Telegraf may generate a temporary self-signed certificate on every startup; fine for lab, unsuitable for production because the server might have to re-trust the client after restarts.

## 10. Network Device Collection: SNMP

`inputs.snmp` polls SNMP agents for scalar OIDs or SNMP tables. Used for routers, switches, firewalls, UPS units, printers, and infrastructure gear.

~~~toml
[[inputs.snmp]]
  agents = ["udp://192.0.2.20:161"]
  version = 3
  sec_name = "INJECT_SNMP_USER"
  auth_protocol = "SHA256"
  auth_password = "INJECT_SNMP_AUTH_SECRET"
  sec_level = "authPriv"
  priv_protocol = "AES"
  priv_password = "INJECT_SNMP_PRIV_SECRET"
  agent_host_tag = "source"
  timeout = "5s"
  retries = 3

  [[inputs.snmp.field]]
    oid = "RFC1213-MIB::sysUpTime.0"
    name = "sys_uptime"
    conversion = "float(2)"

  [[inputs.snmp.field]]
    oid = "RFC1213-MIB::sysName.0"
    name = "sys_name"
    is_tag = true

  [[inputs.snmp.table]]
    oid = "IF-MIB::ifTable"
    name = "interface"
~~~

SNMPv3 supports authentication and privacy encryption; avoid default `public` communities or SNMPv1/v2c on untrusted networks. `auth_protocol`, `priv_protocol`, user, and security level must match the device.

An SNMP table can emit one metric per row. Indices often make useful tags; byte/packet counters remain fields. To select specific columns, nest `[[inputs.snmp.table.field]]` with `is_tag = true` on identifying columns. Polling thousands of OIDs/tables every second imposes heavy load; tune GETBULK, `max_repetitions`, timeouts, retries, and intervals deliberately.

## 11. Combining Multiple Inputs in One Telegraf Agent

One agent can run multiple input plugins simultaneously. Condensed example:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "5s"

[[inputs.http]]
  urls = ["http://app01:8080/metrics"]
  data_format = "prometheus"

[[inputs.mqtt_consumer]]
  servers = ["ssl://mqtt.example.internal:8883"]
  topics = ["sensors/+/+/telemetry"]
  client_id = "telegraf-plant"
  qos = 1
  persistent_session = true
  data_format = "influx"

[[inputs.kafka_consumer]]
  brokers = ["kafka-1:9093", "kafka-2:9093"]
  topics = ["factory.events"]
  consumer_group = "telegraf-factory"
  offset = "oldest"
  data_format = "influx"

[[inputs.modbus]]
  name = "power_meter"
  controller = "tcp://192.0.2.10:502"
  slave_id = 1
  configuration_type = "register"
  holding_registers = [
    {name = "voltage_v", byte_order = "AB", data_type = "FIXED", scale = 0.1, address = [0]},
  ]
~~~

This combined config is illustrative; add TLS/credentials for MQTT/Kafka, parsers matching real payloads, and verify connectivity before running. Do not enable duplicate inputs reading the same source without a deduplication plan.

Each plugin can emit different measurements; keep measurements organized by data type and standardize shared tags like `site`, `device_id`, and `source`. If multiple inputs share a measurement, ensure field keys and types never conflict.

## 12. Testing Input Plugins and Live Data

### 12.1. Polling Inputs

For HTTP, Modbus, and SNMP, you can usually run a single gather test:

~~~bash
telegraf --config ./telegraf.conf --test
~~~

Test mode output displays line protocol metrics after parsers/processors; **it does not write to InfluxDB** since test mode skips outputs. Verify measurements, tags, field types, and timestamps before enabling outputs.

### 12.2. Service Inputs

MQTT, Kafka, and HTTP listeners wait for incoming messages. Use `--test-wait` so Telegraf stays alive long enough to receive messages:

~~~bash
telegraf --config ./telegraf.conf --test --test-wait 10
~~~

During that window, publish an MQTT message, produce a Kafka record, or POST to the HTTP listener. If no message arrives, the test may exit without printing metrics; that alone does not mean the plugin is misconfigured.

### 12.3. Testing the Full Pipeline

`--test` checks only inputs/parsers/processors; to test outputs in a lab environment, use `--once` when appropriate, or run the agent normally and query the database. For service inputs, messages must arrive while the agent is running.

Checklist per source:

1. Verify connectivity and authentication with the broker/API/device.
2. Send a payload with known values.
3. Inspect printed line protocol metrics.
4. Confirm tags/fields/timestamp match the source.
5. Run the real output against a test database and query back.
6. Send malformed payloads or simulate controlled disconnects to observe logs, retries, and reconnects.
7. Reconcile source message count against metrics accepted by the output.

## 13. Error Handling and Protecting the Pipeline

| Symptom | Common Causes | How to Check |
|---|---|---|
| HTTP 401/403 | Expired token, missing scope, wrong header | Check auth policy/secret ref; never log tokens |
| HTTP 429/5xx | API rate limit or busy server | Lower polling rate; set sensible timeouts/retries |
| JSON parse error | Upstream schema changed, wrong path, nested arrays | Capture sample payload, run `--test --debug`, pick right parser |
| Continuous MQTT reconnects | Wrong broker URI/TLS/client ID/auth, keepalive | Check CA, credentials, broker ACL, and client session |
| Duplicate MQTT messages | QoS 1/2 redelivery or Telegraf restart before ACK | Check event ID/sequence, keep timestamps stable, handle dedup |
| Growing Kafka lag | Slow output, batch/undelivered limit, too few partitions | Check consumer lag, partition assignment, output latency |
| Kafka messages not re-read from beginning | Consumer group already has committed offsets | Check group ID and offsets; change group only with a replay plan |
| Abnormal Modbus values | Wrong register address, byte order, scale, data type | Check register map/manual, test one known-good register |
| OPC UA fails to subscribe | Wrong node ID/namespace, untrusted session/cert | Use OPC UA browser, verify server cert and security mode |
| SNMP table missing columns | OID/MIB/index mapping or SNMPv3 permissions | Test with `snmpget`/`snmptable`, check MIB and security level |
| Missing fields | JSON parser drops strings/booleans or path mismatch | Declare `json_string_fields`, tag/field paths, or another parser |
| Wrong timestamp | Using gather time, wrong unix precision, or timezone | Check source timestamp and `timestamp_format` |

### 13.1. Security

- Allow Telegraf access only to intended APIs/brokers/devices; enforce network ACLs and firewalls.
- Enable TLS for HTTP/MQTT/Kafka/OPC UA when supported; verify CA and hostnames.
- Use MQTT ACLs to scope subscribed topics, Kafka ACLs for topics/groups, and SNMPv3 `authPriv`.
- Store credentials via environment/secret stores; never commit passwords, tokens, community strings, or private keys.
- For HTTP listeners, bind to internal interfaces, cap body sizes, authenticate clients, and front with an API gateway/reverse proxy when needed.
- Run Telegraf with least OS privilege; grant access only to necessary serial/COM/USB devices.
- Do not leave trace/payload debug logging enabled long-term in production; logs can expose sensitive data and grow rapidly.

## 14. Designing Collection Cadence, Timestamps, and Schemas

### 14.1. Polling Interval Is Not Every Source's Cadence

If a Modbus poll takes 1.2 seconds while `interval` is 1 second, gathers can overrun depending on plugin/runtime; configure timeouts, pauses, and intervals so PLCs are not overloaded. On HTTP APIs, overly short intervals can hit rate limits. On MQTT/Kafka, message rate comes from publishers/brokers, so regulate via queues, batches, and consumer concurrency.

### 14.2. Never Lose Measurement Time

| Source | Preferred Timestamp | If Source Lacks Timestamp |
|---|---|---|
| Historical HTTP API | Timestamp in response with explicit format | Telegraf gather time only suits current state |
| MQTT telemetry | Event timestamp in payload | Telegraf receive time; note data may be delayed |
| Kafka event | Payload timestamp or message timestamp per producer contract | Use Kafka timestamp appropriately; never stamp `now` on old records |
| OPC UA | `source` or `server` when measurement time is needed | `gather` is Telegraf receive time |
| Modbus/SNMP poll | Gather/poll time | Devices usually return current state with no historical event time |

If a source sends epoch milliseconds while the parser expects seconds, points land far in the future. Always test a sample with a known timestamp and inspect line protocol output before ingesting at scale.

### 14.3. Keeping Schemas Stable Across Multiple Sources

- Use the same field key and type for the same meaning; `temperature_c` is always numeric °C, never alternating between string and Fahrenheit.
- Standardize tag names `site`, `device_id`, `line`, `source`; do not let MQTT use `device`, Kafka use `deviceName`, and Modbus use `slave` for the same concept without reason.
- Store firmware version or event category in tags when needed for filtering/grouping; keep measured values as fields.
- If a source emits multiple payload schemas, use parser/object mappings to produce structured measurements or filter/route before output.
- For large event logs, keep full payloads in a log store; send only queryable metrics and key event attributes to InfluxDB.

## 15. Practice Exercises and Self-Assessment Questions

### Exercise 1 — HTTP Pull or HTTP Push?

A power meter exposes `GET /api/status` updating every 30 seconds. Another alerting system pushes webhooks only when alarms fire. Which plugins should you pick?

**Answer:** Use `inputs.http` polling for meter status (suitable interval, e.g., 30–60s) and `inputs.http_listener_v2` for alarm webhooks. Do not use a listener to poll an API, nor poll a webhook.

### Exercise 2 — MQTT Topic to Tags

The topic is `sensors/hcm/s17/telemetry`. Identify appropriate tags.

**Answer:** `site=hcm`, `device_id=s17`; `telemetry` is the message/measurement type if distinction is needed. Do not dump the whole topic into a string field if filtering by site/device is required.

### Exercise 3 — Kafka Consumer Group

There are 8 Kafka partitions and 12 Telegraf instances running in the same consumer group. What happens?

**Answer:** At most 8 consumers are assigned partitions at any time; surplus instances sit idle without partitions. To scale consumer throughput, examine partition counts, message processing time, and output capacity. Using a different group causes an independent pipeline to re-read the entire stream.

### Exercise 4 — Modbus Register

A power meter returns raw voltage `2301` in an INT16 register with scale `0.1`. The target field is `voltage_v`. What value should be recorded?

**Answer:** `230.1` V if the register map confirms raw values are in 0.1 V units. Verify byte order/address before applying scaling; do not guess from a single sample.

### Exercise 5 — OPC UA Timestamp

A node has a source timestamp and Telegraf is using `timestamp = "gather"`. Why is the dashboard 5 minutes behind the PLC?

**Answer:** Points carry Telegraf's receive time rather than the source measurement time. Check PLC/Telegraf clocks and switch to `source` or `server` if the server supplies valid timestamps.

### Exercise 6 — JSON Parser

An HTTP API returns JSON with numeric `temperature`, string `device_id`, and boolean `online`. Using `data_format = "json"` only shows `temperature`. Why?

**Answer:** The simple JSON parser converts numbers to fields by default; strings/booleans are dropped unless `tag_keys` or `json_string_fields` are configured. Alternatively, switch to `json_v2` or `xpath_json` for explicit mapping.

## 16. Official References

1. [Telegraf — Collect data with input plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/).
2. [Telegraf — Parse incoming data, tags/fields and timestamp](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/parse-data/).
3. [Telegraf — Input data formats](https://docs.influxdata.com/telegraf/v1/data_formats/input/).
4. [HTTP Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/http/).
5. [HTTP Listener v2 Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/http_listener_v2/).
6. [MQTT Consumer Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/mqtt_consumer/).
7. [Apache Kafka Consumer Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/kafka_consumer/).
8. [Collect data from Kafka — worked example](https://docs.influxdata.com/telegraf/v1/examples/collect-kafka/).
9. [Modbus Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/modbus/).
10. [OPC UA Client Reader Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/opcua/).
11. [SNMP Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/snmp/).
12. [Telegraf JSON v2 input data format](https://docs.influxdata.com/telegraf/v1/data_formats/input/json_v2/).
13. [Telegraf XPath JSON input data format](https://docs.influxdata.com/telegraf/v1/data_formats/input/xpath_json/).

**Key takeaway:** Choose input plugins by **how the source emits data**: HTTP polling, webhook push, MQTT subscribe, Kafka consume, Modbus register read, OPC UA subscribe, or SNMP poll. Then pick a parser matching the payload structure, map tags/fields/timestamps deliberately, and verify outputs with live data. A Telegraf config is trustworthy only when you know where it reads from, where data can be lost on source disruptions, and that generated metrics preserve business semantics.
