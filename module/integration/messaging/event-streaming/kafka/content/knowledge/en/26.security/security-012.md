# Protecting Sensitive Data in Payloads, Headers, and Error Records

Kafka stores and distributes records by topic-partition. A record has more than just a value; it also carries a key, headers, timestamps, and metadata added during retries, deserialization, or routing to a Dead Letter Topic (DLT). Sensitive data can appear in any of those places: an email inside a JSON payload, an access token in a header, a phone number in a Kafka key, or personal information leaked inside exception messages and stack traces.

Protecting data in Kafka requires governing the entire record lifecycle: which data may be emitted, which fields need tokenization or encryption, who may read topics, which headers survive retries, how long DLTs are retained, and which logs may record payloads. TLS, SASL, and ACLs protect connections and access rights; they do not hide an individual sensitive field from consumers already permitted to read the topic.

This lesson builds an order flow containing sensitive customer emails, walking through data minimization, field-level encryption with AES-GCM, protecting Kafka headers, configuring TLS/SASL and ACLs, handling `ErrorHandlingDeserializer`, sanitizing DLT headers, restricting logs, and managing retention. Examples use Java/Spring Kafka; the same principles apply across Kafka Producers, Consumers, Connect, and Streams.

## 1. Identify Data Requiring Protection

Before selecting algorithms or broker settings, build a data inventory. Not every field shares the same sensitivity or access requirements.

| Data category | Examples | Recommended handling |
|---|---|---|
| Public identifiers | `eventType`, `schemaVersion` | Can stay plaintext if it reveals no internal secrets |
| Business identifiers | `orderId`, `customerId` | Use internal IDs or stable tokens; avoid email/phone as keys |
| Personal data | Full name, email, phone number, address | Emit only if consumers genuinely need it; tokenize or field-encrypt |
| Financial data | Accounts, payment details, card numbers | Omit sensitive card data from events if unnecessary; use payment-provider tokens or end-to-end encryption |
| Authentication secrets | Passwords, API keys, bearer tokens, cookies, private keys | Never put into payloads, keys, headers, exceptions, or logs |
| Operational metadata | Trace ID, tenant ID, source topic, partition, offset | Use values free of PII; restrict metadata read permissions |
| Error data | Raw bytes, exception messages, stack traces | Treat as high-sensitivity data; restrict access and retention |

A field that is not secret on its own may still enable identity correlation. For instance, `orderId` combined with timestamp and `tenantId` can pinpoint a customer in smaller systems. Evaluate both individual fields and combinations of fields.

## 2. Threat Model: Where Does Data Flow?

Records can be copied across multiple layers:

~~~mermaid
flowchart TD
    A[Application source] --> B[Producer payload / key / headers]
    B --> C[TLS network]
    C --> D[Kafka broker and replicas]
    D --> E[Consumer application]
    E --> F[Retry topic]
    E --> G[DLT / quarantine]
    E --> H[Application logs / tracing]
    D --> I[Disk / snapshots / backups]
    G --> H
~~~

Inspect at least these points:

- Producers logging payloads before sending.
- Kafka keys containing emails, phone numbers, or direct identifiers.
- Headers carrying `Authorization`, cookies, tokens, or personal data.
- Broker logs, request logs, JMX, and audit logs.
- Consumers logging full `ConsumerRecord` instances or exceptions.
- Retry topics and DLTs copying original payloads/headers.
- Connectors, mirrors, stream processors, backups, and data lakes creating extra copies.

TLS encryption only protects transit between clients and brokers. Brokers still receive plaintext after TLS termination. Kafka does not automatically encrypt log segments, indexes, and snapshots on disk; disk data requires filesystem/block encryption or message-level encryption. If broker operators are also outside your trust boundary, encrypt payloads in the producer before sending and decrypt only in authorized consumers. [Apache Kafka Security Model](https://kafka.apache.org/44/security/security-model/)

## 3. Data Minimization: Do Not Emit Unnecessary Data

Often the strongest protection is keeping sensitive data out of events altogether. Events should contain only what consumers need to do their job, not full copies of database rows.

Example of what NOT to emit:

~~~json
{
  "eventId": "evt-1001",
  "orderId": "ord-1001",
  "customer": {
    "fullName": "Nguyen Van A",
    "email": "customer@example.test",
    "phone": "+84901234567",
    "address": "12 Example Street",
    "password": "plaintext-password",
    "accessToken": "eyJhbGciOi..."
  },
  "payment": {
    "cardNumber": "4111111111111111",
    "cvv": "123"
  }
}
~~~

More minimal event:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "orderId": "ord-1001",
  "customerRef": "cus-token-8f21",
  "paymentRef": "pay-token-3b10",
  "amount": 125000,
  "currency": "VND"
}
~~~

A consumer that needs to display an email can call the customer service using `customerRef` after authentication and authorization. A consumer that only aggregates revenue never needs email, phone, or address.

Design principles:

1. Each event carries only fields downstream needs to complete its task.
2. Never put passwords, API keys, bearer tokens, cookies, or private keys into events.
3. Use random IDs or tokens instead of emails/phone numbers as Kafka keys.
4. Separate business events from customer profile data.
5. Assign a schema owner and data owner to each sensitive field.
6. Maintain a schema change process when a field is reclassified to higher sensitivity.

## 4. Tokenization, Hashing, and Encryption

These techniques solve different problems:

| Technique | Result | Recoverable? | Notes |
|---|---|---|---|
| Tokenization | Replaces value with a random token mapped in a separate system | Yes, via a protected token vault/service | Suited when linking is needed without emitting PII |
| Hash | Produces a one-way digest | Not directly | Emails/phones have small value spaces; unkeyed hashes are vulnerable to dictionary lookup |
| HMAC | Produces a keyed digest with a secret key | Not directly | Used for stable matching without exposing raw data; must protect and rotate the HMAC key |
| Encryption | Transforms plaintext into ciphertext with a key | Yes, given the right key | Requires key management, nonces, decryption access control, and rotation |

Never use plain SHA-256 to "hide" emails or phone numbers. Attackers can hash lists of common emails/phones and match them. When deterministic matching is required, use HMAC with a key stored outside Kafka and limit which services may compute the HMAC.

Tokenization is not encryption. A token vault requires its own ACLs, audits, rate limits, and mapping policies. If multiple consumers only need a consistent customer reference, issue tokens scoped per tenant or use case to reduce cross-domain linkability.

## 5. Encrypting Sensitive Fields in Payloads

Kafka does not provide field-level encryption at the broker tier. Applications can encrypt sensitive fields before calling `producer.send()`. Fields needed for filtering, routing, or aggregation can stay plaintext if classified safe; PII fields are stored as ciphertext.

An encryption envelope typically contains:

| Field | Purpose |
|---|---|
| `algorithm` | Algorithm version, e.g., `AES-256-GCM` |
| `keyId` | Reference ID to the key in KMS |
| `nonce` | Unique random nonce for this encryption operation |
| `ciphertext` | Encrypted data, including authentication tag |
| `encryptionVersion` | Format version to support rotation/migration |

Never store raw encryption keys or data-encryption keys (DEKs) inside Kafka records. Store only `keyId` and, if using envelope encryption, the wrapped DEK; the KMS/key vault holds the key-encryption key and controls unwrap permissions.

### 5.1. AES-GCM in Java

The example below uses a `SecretKey` supplied by a KMS or secret manager. Never hardcode static keys in source code or log keys.

~~~java
package com.example.orders.crypto;

import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Base64;

public final class FieldEncryptor {
    private static final String TRANSFORMATION = "AES/GCM/NoPadding";
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    private final SecureRandom secureRandom = new SecureRandom();

    public EncryptedField encrypt(
            String plaintext,
            SecretKey dataKey,
            String keyId,
            String eventId,
            String fieldName) throws Exception {

        byte[] nonce = new byte[NONCE_BYTES];
        secureRandom.nextBytes(nonce);

        byte[] aad = associatedData(eventId, fieldName);
        Cipher cipher = Cipher.getInstance(TRANSFORMATION);
        cipher.init(Cipher.ENCRYPT_MODE, dataKey,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);

        byte[] ciphertext = cipher.doFinal(
                plaintext.getBytes(StandardCharsets.UTF_8));

        return new EncryptedField(
                "AES-256-GCM",
                keyId,
                Base64.getEncoder().encodeToString(nonce),
                Base64.getEncoder().encodeToString(ciphertext));
    }

    public String decrypt(
            EncryptedField encrypted,
            SecretKey dataKey,
            String eventId,
            String fieldName) throws Exception {

        byte[] nonce = Base64.getDecoder().decode(encrypted.nonce());
        byte[] ciphertext = Base64.getDecoder().decode(encrypted.ciphertext());

        Cipher cipher = Cipher.getInstance(TRANSFORMATION);
        cipher.init(Cipher.DECRYPT_MODE, dataKey,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(associatedData(eventId, fieldName));

        byte[] plaintext = cipher.doFinal(ciphertext);
        return new String(plaintext, StandardCharsets.UTF_8);
    }

    private byte[] associatedData(String eventId, String fieldName) {
        return ("orders-v1|" + eventId + "|" + fieldName)
                .getBytes(StandardCharsets.UTF_8);
    }

    public record EncryptedField(
            String algorithm,
            String keyId,
            String nonce,
            String ciphertext) {
    }
}
~~~

AES-GCM provides confidentiality and integrity. If the nonce, ciphertext, or AAD is modified, decryption fails tag verification. Under any given key, nonces must never be reused; use `SecureRandom` and plan key rotation aligned with volume. AAD binds the ciphertext to `eventId`/`fieldName` without itself being secret.

In the example, algorithm label `AES-256-GCM` assumes `dataKey` is 256 bits long. Validate key length when receiving keys from KMS; never truncate or pad keys to force length. With AES-GCM, a 96-bit nonce is the standard recommendation and must never repeat under the same key. At very high volumes, plan nonce/key rotation within GCM invocation limits.

Example record:

~~~java
public record OrderPlacedEvent(
        String eventId,
        String orderId,
        String customerRef,
        FieldEncryptor.EncryptedField customerEmail,
        long amount,
        String currency
) {
}
~~~

An aggregation consumer can read `orderId`, `amount`, and `currency` without decrypting `customerEmail`. Only the notification service receives KMS permission to retrieve the DEK and decrypt the email field.

### 5.2. Envelope Encryption and Key Management

In production, a single master key is generally not used directly across every record. A common pattern:

1. KMS generates or issues a DEK per tenant/dataset/rotation window.
2. The producer uses the DEK to encrypt fields with AES-GCM.
3. KMS wraps the DEK with a key-encryption key (KEK).
4. The record stores `keyId`, the wrapped DEK, nonce, and ciphertext.
5. Authorized consumers call KMS to unwrap the DEK per policy.
6. DEKs may be cached briefly in memory if policy allows; never write them casually to logs or disk.
7. Upon rotation, issue a new `keyId` while keeping decryption capability for older records across the retention window.

Define clearly who can encrypt, decrypt, rotate, disable, and destroy keys. Destroying a key too early renders records still sitting in Kafka, retry topics, DLTs, or backups undecryptable. Retaining a key indefinitely lets data past retention remain recoverable from old copies.

## 6. Encryption at Rest vs. Encryption in Transit

These two layers serve different goals:

| Layer | What does it protect? | What does it NOT protect? |
|---|---|---|
| TLS | Data on client-broker and broker-broker connections | Plaintext already decoded on brokers, disks, backups, authorized consumers |
| Filesystem/block encryption | Stolen disks, volumes, or storage media | Users authorized to log into the broker and read files |
| Message-level encryption | Payloads/fields encrypted before sending to Kafka | Unencrypted metadata/headers unless encrypted by the app |
| ACLs | Who can read/write topics, groups, and resources | Does not restrict individual fields inside a record |

Apache Kafka does not encrypt log segments, indexes, or snapshots on disk. When disk protection is required, enable encryption at the filesystem/block device layer as well as for backups/volume snapshots. If broker operators must be prevented from reading plaintext, producers must encrypt messages before sending; this also prevents Kafka Streams/Connect from inspecting ciphertext fields without decryption access. [Kafka Security Model – Encryption at Rest](https://kafka.apache.org/44/security/security-model/)

## 7. TLS, SASL, and Client Authentication

Kafka listeners commonly use four protocols:

| Protocol | Authentication | Encryption |
|---|---|---|
| `PLAINTEXT` | No | No |
| `SSL` | Can use mutual TLS | TLS |
| `SASL_PLAINTEXT` | SASL | No |
| `SASL_SSL` | SASL, optionally combined with mTLS | TLS |

Production should use TLS for all connections outside an isolated trust boundary. You can use SASL/SCRAM or OAuth/OIDC per your identity infrastructure; mTLS is useful for broker-to-broker and controller-to-broker traffic. Never use `SASL/PLAIN` over `SASL_PLAINTEXT`, as usernames/passwords travel unencrypted.

Example client properties with `SASL_SSL` and SCRAM:

~~~properties
bootstrap.servers=kafka-1.example.internal:9093,kafka-2.example.internal:9093
security.protocol=SASL_SSL
sasl.mechanism=SCRAM-SHA-512
sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required username="orders-producer" password="INJECT_FROM_SECRET_PROVIDER";
ssl.truststore.location=/run/secrets/kafka-client.truststore.jks
ssl.truststore.password=INJECT_FROM_SECRET_PROVIDER
ssl.endpoint.identification.algorithm=https
~~~

This is a configuration template, not real credentials. Inject secrets via a secret manager, `ConfigProvider`, or platform secret injection. Never commit passwords into Git, Docker images, public Helm values, logs, or exceptions.

TLS must be configured individually per listener. Controller and inter-broker connections belong on internal listeners; never expose the controller listener to clients. `advertised.listeners` is also part of the network boundary because clients connect to broker addresses advertised after metadata fetch.

## 8. Authorization with ACLs and Least Privilege

Authentication establishes the principal; authorization determines what that principal may do. KRaft provides `StandardAuthorizer`. ACLs apply to `Topic`, `Group`, `Cluster`, `TransactionalId`, and other resources.

Example permissions:

| Principal | Resource | Minimal permissions by use case |
|---|---|---|
| `orders-producer` | `orders.events` | `WRITE`, `DESCRIBE` |
| `orders-consumer` | `orders.events` | `READ`, `DESCRIBE` |
| `orders-consumer` | group `orders-service` | `READ` |
| `orders-recovery` | `orders.events-dlt` | `READ` |
| `orders-recoverer` | `orders.events-dlt` | `WRITE`, `DESCRIBE` |
| `kafka-admin` | Cluster and admin resources | Granted only to authorized operators |

Example creating producer ACLs:

~~~bash
kafka-acls.sh --bootstrap-server kafka-1.example.internal:9093 \
  --command-config admin-client.properties \
  --add --allow-principal User:orders-producer \
  --operation Write --operation Describe \
  --topic orders.events
~~~

Example creating consumer ACLs:

~~~bash
kafka-acls.sh --bootstrap-server kafka-1.example.internal:9093 \
  --command-config admin-client.properties \
  --add --allow-principal User:orders-consumer \
  --operation Read --operation Describe \
  --topic orders.events

kafka-acls.sh --bootstrap-server kafka-1.example.internal:9093 \
  --command-config admin-client.properties \
  --add --allow-principal User:orders-consumer \
  --operation Read --group orders-service
~~~

ACLs control access at the topic/group level. A consumer with `READ` on `orders.events` can generally read the entire payload and headers of records in that topic. If one consumer group should see `amount` but not `email`, encrypt `email` at the producer or separate data into distinct topics/services; ACLs are not field-level security.

Do not place ordinary service accounts in `super.users`. Avoid granting cluster-wide wildcard `READ` and avoid leaving `allow.everyone.if.no.acl.found=true` as a permanent operational state. Authentication without an authorizer establishes no data-access boundary between principals. [Apache Kafka Security Model – Authorization](https://kafka.apache.org/44/security/security-model/)

## 9. Protecting Kafka Headers

Headers are often treated as harmless metadata, yet they can carry:

- `Authorization` bearer tokens, API keys, or session cookies.
- Emails, phone numbers, customer names.
- Tenant IDs linkable to specific customers.
- SQL queries, URLs with query parameters, exception details.
- Internal class or package names added automatically by serializers.

Never use headers to transport secrets. Headers remain part of the Kafka record and are readable by any consumer with `READ` access. TLS does not hide headers from brokers or authorized consumers.

Example of headers you should NOT emit:

~~~java
import java.nio.charset.StandardCharsets;
import org.apache.kafka.common.header.Headers;

void addUnsafeHeaders(
        Headers headers,
        String bearerToken,
        String email,
        String sessionCookie) {
    headers.add("Authorization",
            bearerToken.getBytes(StandardCharsets.UTF_8));
    headers.add("customer-email",
            email.getBytes(StandardCharsets.UTF_8));
    headers.add("session-cookie",
            sessionCookie.getBytes(StandardCharsets.UTF_8));
}
~~~

Replace with minimal metadata:

~~~java
import java.nio.charset.StandardCharsets;
import org.apache.kafka.common.header.Headers;

void addSafeHeaders(
        Headers headers,
        String eventId,
        String traceParent) {
    headers.add("event-id", eventId.getBytes(StandardCharsets.UTF_8));
    headers.add("traceparent", traceParent.getBytes(StandardCharsets.UTF_8));
    headers.add("content-type",
            "application/json".getBytes(StandardCharsets.UTF_8));
    headers.add("schema-version", "1".getBytes(StandardCharsets.UTF_8));
}
~~~

Correlation IDs and trace IDs should be random values, never embedding emails/phones or identifying data. If a tenant ID is sensitive, use a tenant token or encrypt the header under a governed convention.

Spring Kafka `JsonSerializer` can add type information into headers by default. If class/package names expose internal structure, disable type headers and use stable schema/version mappings:

~~~properties
spring.kafka.producer.properties.spring.json.add.type.headers=false
~~~

Do not rely on consumers stripping type headers during deserialization to consider that data protected; the header is already persisted in Kafka and readable by other consumers.

## 10. Keep Payloads Out of Application Logs

Patterns that easily leak data:

~~~java
log.info("Received record: {}", record);
log.error("Failed to process payload={}", event, exception);
log.debug("Headers: {}", record.headers());
~~~

Never log entire records, payloads, or headers in production. Substitute approved metadata:

~~~java
log.info(
        "Order event received eventId={} topic={} partition={} offset={}",
        safeEventId,
        record.topic(),
        record.partition(),
        record.offset());
~~~

When logging failures, record a failure code and exception class; include messages only after ensuring they contain no input data or secrets:

~~~java
log.warn(
        "Order processing failed eventId={} failureCode={} exceptionType={}",
        safeEventId,
        "CUSTOMER_LOOKUP_TIMEOUT",
        exception.getClass().getSimpleName());
~~~

Do not write full stack traces into broadly accessible logging systems if exceptions can contain payloads, SQL, URLs, tokens, or personal data. When forensic detail is needed, send it to a restricted-access log store with short retention and access auditing.

## 11. `ErrorHandlingDeserializer` and Error Data

Deserialization happens before the listener receives the record. If the deserializer throws an exception, the listener has no object to handle. Spring Kafka provides `ErrorHandlingDeserializer` to catch deserialization errors and place error details along with raw bytes into headers of the failed record.

This lets error handlers process malformed records, but those raw bytes can contain the entire original sensitive payload. Never log those headers and never forward them to a broadly accessible DLT.

Example Spring Boot configuration:

~~~yaml
spring:
  kafka:
    consumer:
      key-deserializer: org.springframework.kafka.support.serializer.ErrorHandlingDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.ErrorHandlingDeserializer
      properties:
        spring.deserializer.key.delegate.class: org.apache.kafka.common.serialization.StringDeserializer
        spring.deserializer.value.delegate.class: org.springframework.kafka.support.serializer.JsonDeserializer
        spring.json.value.default.type: com.example.orders.OrderEvent
        spring.json.trusted.packages: com.example.orders
    producer:
      value-serializer: org.springframework.kafka.support.serializer.JsonSerializer
      properties:
        spring.json.add.type.headers: false
~~~

`trusted.packages` should be restricted to exact required packages; never use wildcards just to avoid deserialization errors. `ErrorHandlingDeserializer` can store raw bytes inside `DeserializationException` headers. When `DeadLetterPublishingRecoverer` works with `ErrorHandlingDeserializer`, the framework can restore the original raw key/value to publish to the DLT. Therefore, the DLT can still hold the original malformed payload even though the listener never deserialized it into an object. [Spring Kafka – Serialization and Deserialization](https://docs.spring.io/spring-kafka/docs/3.3.x/reference/kafka/serdes.html)

The DLT producer must be able to serialize both deserialized objects and raw `byte[]` from deserialization errors. You can use `DelegatingByTypeSerializer` or separate `KafkaTemplate` beans per type. If a template only has `JsonSerializer` for `OrderEvent`, do not assume it handles raw `byte[]` from `ErrorHandlingDeserializer` cleanly.

## 12. DLTs Can Be More Sensitive Than Source Topics

`DeadLetterPublishingRecoverer` defaults to sending records to a topic suffixed with `-dlt` on the same partition as the original record. Consequently, the DLT needs at least as many partitions as the source topic when using the default resolver.

Spring Kafka preserves original headers and adds diagnostic headers such as:

| DLT header | Data risk |
|---|---|
| `DLT_EXCEPTION_FQCN` | Exposes internal class/package names |
| `DLT_EXCEPTION_CAUSE_FQCN` | Exposes internal error hierarchy |
| `DLT_EXCEPTION_MESSAGE` | May contain input data, SQL, URLs, or secrets |
| `DLT_EXCEPTION_STACKTRACE` | May contain payloads, queries, tokens, and internal paths |
| `DLT_ORIGINAL_TOPIC` | Exposes business stream names |
| `DLT_ORIGINAL_PARTITION`/`OFFSET` | Metadata for tracing records |
| `DLT_ORIGINAL_TIMESTAMP` | Origination timestamp |
| `DLT_ORIGINAL_CONSUMER_GROUP` | Exposes application/consumer group names |

If the record originally carried `Authorization` or `customer-email` headers, the default DLT preserves them. Multiple retries and replays can also grow header history; repeated stack traces can push records over size limits. A DLT is not a less sensitive storage tier; it often holds the most sensitive payloads and technical details. [Spring Kafka – Handling Exceptions](https://docs.spring.io/spring-kafka/reference/kafka/annotation-error-handling.html)

## 13. Sanitizing DLT Headers with an Allowlist

Adding a header function in Spring Kafka only appends headers; it does not remove original headers. When you need to strip or modify copied headers, subclass `DeadLetterPublishingRecoverer` and override `createProducerRecord()`.

The example below keeps only the event ID, trace context, content type, and source metadata needed for investigation. Exception message/stack trace headers and non-allowlisted original headers are removed:

~~~java
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.header.Header;
import org.apache.kafka.common.header.Headers;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.listener.DeadLetterPublishingRecoverer;
import org.springframework.kafka.support.KafkaHeaders;

import java.util.Set;

public final class SanitizingDeadLetterRecoverer
        extends DeadLetterPublishingRecoverer {

    private static final Set<String> ALLOWED_HEADERS = Set.of(
            "event-id",
            "traceparent",
            "tracestate",
            "content-type",
            KafkaHeaders.DLT_ORIGINAL_TOPIC,
            KafkaHeaders.DLT_ORIGINAL_PARTITION,
            KafkaHeaders.DLT_ORIGINAL_OFFSET,
            KafkaHeaders.DLT_ORIGINAL_TIMESTAMP,
            KafkaHeaders.DLT_ORIGINAL_CONSUMER_GROUP);

    public SanitizingDeadLetterRecoverer(KafkaTemplate<Object, Object> template) {
        super(template);
    }

    @Override
    protected ProducerRecord<Object, Object> createProducerRecord(
            ConsumerRecord<?, ?> record,
            TopicPartition topicPartition,
            Headers headers,
            byte[] key,
            byte[] value) {

        for (Header header : headers.toArray()) {
            if (!ALLOWED_HEADERS.contains(header.key())) {
                headers.remove(header.key());
            }
        }

        return super.createProducerRecord(
                record, topicPartition, headers, key, value);
    }
}
~~~

Register the recoverer with the container error handler:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.listener.DeadLetterPublishingRecoverer;
import org.springframework.kafka.listener.DefaultErrorHandler;
import org.springframework.util.backoff.FixedBackOff;

@Configuration
public class KafkaErrorHandlingConfiguration {
    @Bean
    DeadLetterPublishingRecoverer deadLetterPublishingRecoverer(
            KafkaTemplate<Object, Object> dltTemplate) {
        return new SanitizingDeadLetterRecoverer(dltTemplate);
    }

    @Bean
    DefaultErrorHandler kafkaErrorHandler(
            DeadLetterPublishingRecoverer recoverer) {
        return new DefaultErrorHandler(
                recoverer,
                new FixedBackOff(1000L, 2L));
    }
}
~~~

In Spring Boot, declaring a `CommonErrorHandler`/`DefaultErrorHandler` bean lets Boot attach it to the auto-configured listener container factory; if you define your own factory, call `setCommonErrorHandler()` on it. The DLT template needs serializers compatible with both regular payloads and raw `byte[]` if handling deserialization failures.

Tailor the allowlist to real investigative needs. Never add a header merely for convenience; each header needs an owner, purpose, and sensitivity classification. This example only filters headers; it does not encrypt or mask payloads/keys. If raw DLT values contain PII, protect payloads at the producer or isolate the DLT with ACLs, disk encryption, short retention, and dedicated access procedures.

If failure details are needed, create a fixed set of `failureCode` values such as `INVALID_SCHEMA`, `CUSTOMER_LOOKUP_TIMEOUT`, or `PAYMENT_DECLINED`. Avoid storing `exception.getMessage()` directly; exception messages can include user input.

## 14. Retry Topics Also Require Data Policies

Retry topics hold records for deferred retry. They typically keep the original record's key/value and a subset of headers. Consequently, retry topics need the same data classification and protection as source topics:

- Same TLS, ACL, and encryption-at-rest requirements.
- Retention long enough for the retry window, never longer than business requirements.
- No broad consumer groups allowed to read retry topics.
- Never log raw payloads when inspecting retry backlogs.
- Restrict who can replay or copy records from retry topics.
- Control which headers survive each retry hop.

When using Spring Kafka non-blocking retries, monitor header history and stack trace headers. `DeadLetterPublishingRecoverer` offers options such as `appendOriginalHeaders` and `stripPreviousExceptionHeaders`; configuring them appropriately keeps headers from bloating as records traverse multiple retry topics.

## 15. Retention, Compaction, and Data Deletion

Kafka retention is not instant secure erasure. An expired record can remain in segments not yet physically deleted, replicas, snapshots, backups, tiered storage, retry topics, or DLTs.

When designing retention:

1. Determine durations needed for processing, retries, replay, and investigation.
2. Set distinct retentions for main, retry, DLT, and quarantine topics.
3. Inventory copies in Connect sinks, data lakes, mirror clusters, and backups.
4. Establish workflows to process deletion/anonymization requests in downstream systems.
5. Define encryption key retention; destroying a key makes ciphertext undecryptable without deleting the record bytes.
6. Check compacted topics: tombstones and compaction do not guarantee immediate deletion of every copy on disk/backups.

Never treat log compaction or tombstones as a guarantee of immediate personal-data erasure. If the business has erasure requirements, design data ownership and deletion workflows spanning every system.

## 16. Securing Logs, Audits, and Operational Access

Kafka authorizers can log ACL decisions. Audit logs should ship to durable, append-only storage with restricted access. Detailed request logs can help forensics, yet they are verbose and can expose metadata; enable only when needed with explicit retention.

Separation of duties:

| Role | Appropriate permissions |
|---|---|
| Application producer | Write only to assigned topics |
| Application consumer | Read only assigned topics and groups |
| DLT operator | Read DLT, not necessarily source topics |
| Security operator | Manage ACLs, certificates, and key policies |
| Platform operator | Administer brokers/clusters via break-glass procedures |
| Auditor | Read controlled audit metadata, not payloads by default |

JMX, Admin APIs, and broker/controller listeners are distinct surfaces. Securing producer/consumer traffic does not automatically secure JMX or admin tools. Never expose unauthenticated JMX to user networks.

## 17. Producer and Consumer Configuration in Spring Boot

Example producer sending JSON, using TLS/SASL via externalized config, and disabling type headers:

~~~yaml
spring:
  kafka:
    bootstrap-servers: kafka-1.example.internal:9093
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.springframework.kafka.support.serializer.JsonSerializer
      properties:
        spring.json.add.type.headers: false
    properties:
      security.protocol: SASL_SSL
      sasl.mechanism: SCRAM-SHA-512
      ssl.endpoint.identification.algorithm: https
~~~

JAAS credentials and truststore passwords are injected from a secret provider/environment per your deployment platform. Never commit secret values in `application.yml`. When using a `ConfigProvider`, restrict allowed paths strictly to approved secret directories.

Consumers can use `ErrorHandlingDeserializer` as shown earlier. Producers and consumers have different permissions; do not share a single service principal allowed to read and write every topic unless necessary.

## 18. Lab: Safely Emitting Events and Handling DLTs

Goal: produce an event containing only `customerRef`, encrypt email at the producer, enforce a header allowlist, and route failed records to a header-sanitized DLT.

### Step 1: Design the Payload

~~~json
{
  "eventId": "evt-2001",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "orderId": "ord-2001",
  "customerRef": "cus-token-71a2",
  "customerEmail": {
    "algorithm": "AES-256-GCM",
    "keyId": "orders-pii-2026-01",
    "nonce": "BASE64_NONCE",
    "ciphertext": "BASE64_CIPHERTEXT"
  },
  "amount": 250000,
  "currency": "VND"
}
~~~

Email here is ciphertext; the producer keeps only `customerRef` for routing and lookup. Omit passwords, API tokens, and card data.

### Step 2: Check Headers

Emit only `event-id`, `traceparent`, `content-type`, and `schema-version`. Test adding an `Authorization` header in the lab and verify the sanitizing recoverer strips it from the DLT.

### Step 3: Configure Broker/Client Security

Enable a `SASL_SSL` listener, configure SCRAM credentials and truststores. Grant producer ACLs only to `WRITE` the input topic; consumer ACLs only to `READ` required topics and groups. Confirm the principal cannot read the DLT without explicit permission.

### Step 4: Trigger a Listener Failure

Have the listener throw an exception containing a simulated string like an email or token. Inspect the DLT to confirm only allowed failure codes/metadata remain; stack traces and exception messages must not appear in DLT headers.

### Step 5: Test Deserialization Failures

Send malformed JSON. Confirm `ErrorHandlingDeserializer` routes the failure to the error handling path. Inspect DLT payload/raw bytes and verify only the quarantine role can read it. Never print raw bytes to the console or test reports.

### Step 6: Inspect Logs and Retention

Search application logs, broker logs, DLTs, retry topics, and test outputs to confirm no plaintext emails/tokens appear. Verify retention and deletion procedures across main, retry, DLT, and sink targets.

## 19. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| DLT contains `Authorization` or email headers | Recoverer preserves all original headers | Enforce an allowlist by overriding `createProducerRecord` |
| DLT carries huge stack traces | Default recoverer appends exception stacktrace headers | Strip stacktrace headers or emit safe `failureCode` values |
| DLT holds raw malformed payloads | `ErrorHandlingDeserializer` retains raw bytes for recovery | Treat DLT as sensitive data; restrict ACLs/retention and never log raw bytes |
| Plaintext readable on broker disk | Kafka does not encrypt log segments at rest | Enable filesystem/block encryption or message-level encryption |
| Consumer reads fields outside its role | ACLs govern topics, not fields | Tokenize/encrypt fields or split topics by audience |
| TLS enabled yet brokers still see data | TLS terminates at the broker | Use message-level encryption if broker operators sit outside the trust boundary |
| JSON type header exposes class names | `JsonSerializer` adds type info headers | Disable `add.type.headers` or use token/schema mappings |
| Logs expose PII in exceptions | Exception messages/stack traces include inputs | Log failure codes, sanitize logs, and restrict forensic logs |
| Secrets appear in Git/configs | Credentials hardcoded in properties | Use a secret manager/`ConfigProvider` and rotate credentials |
| Records persist past retention | Replicas, segment deletion, backups, DLTs, or sinks still hold copies | Inventory full data lifecycle and deletion workflows |

## 20. Data Protection Checklist

- Classify data across payloads, keys, headers, DLTs, and logs.
- Producers emit only fields consumers genuinely need.
- Never put passwords, API keys, bearer tokens, cookies, or private keys into records.
- Never use raw PII as Kafka keys, trace IDs, or correlation IDs.
- Select tokenization/HMAC/encryption appropriately for each purpose.
- Use unique nonces with AES-GCM and manage keys outside Kafka.
- Secure all relevant listeners with TLS; keep controller listeners non-public.
- Configure authentication and authorization separately.
- Enforce least-privilege ACLs on topics, groups, and DLTs.
- Enforce header allowlists; exclude secrets and PII.
- Control Spring `JsonSerializer` type headers.
- Treat `ErrorHandlingDeserializer` raw bytes as sensitive payloads.
- Strip exception messages/stack traces and sensitive headers from DLTs unless needed.
- Give retry topics and DLTs dedicated ACLs, encryption, retention, and monitoring.
- Keep payloads, keys, headers, and sensitive exception details out of application logs.
- Include backups, snapshots, Connect sinks, Streams state, and mirror clusters in the data inventory.
- Audit DLT reads, decryptions, KMS access, and ACL changes.
- Maintain tested retention/deletion and key rotation workflows.

## 21. Key Takeaways

| Protection layer | Role |
|---|---|
| Data minimization | Never emit unneeded data |
| Tokenization | Replaces PII with managed references |
| HMAC | Deterministic matching without emitting plaintext |
| Field-level encryption | Protects sensitive fields even where brokers store records |
| TLS | Protects data in transit |
| Filesystem encryption | Protects disks/volumes/backups |
| ACLs | Restricts which principals read/write resources |
| Header allowlist | Prevents metadata/secrets from copying into retries and DLTs |
| DLT sanitization | Prevents leakage via exceptions, stack traces, and raw headers |
| Log redaction | Keeps payloads and secrets out of logs |
| Retention/deletion | Governs lifespan across all data copies |

Protecting sensitive data in Kafka is a pipeline-wide responsibility. Minimize data right at the producer, encrypt fields needing protection, use TLS and ACLs to control access, filter headers, sanitize DLTs, and keep payloads out of logs. Above all, always treat retry topics, raw deserialization bytes, and error records as carrying the exact same sensitivity as the original records.

## 22. References

- Apache Kafka – [Security Model](https://kafka.apache.org/44/security/security-model/)
- Apache Kafka – [Encryption and Authentication using SSL](https://kafka.apache.org/44/security/encryption-and-authentication-using-ssl/)
- Apache Kafka – [Authentication using SASL](https://kafka.apache.org/44/security/authentication-using-sasl/)
- Apache Kafka – [Authorization and ACLs](https://kafka.apache.org/44/security/authorization-and-acls/)
- Spring Kafka – [Handling Exceptions and Dead Letter Topics](https://docs.spring.io/spring-kafka/reference/kafka/annotation-error-handling.html)
- Spring Kafka 3.3 – [Serialization, Deserialization and ErrorHandlingDeserializer](https://docs.spring.io/spring-kafka/docs/3.3.x/reference/kafka/serdes.html)
