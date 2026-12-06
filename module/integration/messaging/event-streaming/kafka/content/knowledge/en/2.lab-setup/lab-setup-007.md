# Producing and Consuming Your First Records with Console Producer and Console Consumer

In the **KAFKA** module, learners build event-streaming systems with Apache Kafka—covering topics, partitions, offsets, producers, and consumer groups through replication, KRaft, Java/Spring Kafka, retries, ordering, transactions, Kafka Connect/Streams, and cluster operations. This lab helps you send and read your first records using the command-line tools included in Apache Kafka. It is a fast way to verify broker connectivity and observe data flow before writing a Java application.

You will create a topic, start a consumer, send several records with a producer, replay the data with another consumer group, and inspect keys, partitions, and offsets.

## 1. Lab Objectives

After this lesson, you will be able to:

- Verify whether a Kafka broker is reachable from the machine running the commands.
- Create and inspect a topic using the Kafka CLI.
- Use the console producer to send records to a topic.
- Use the console consumer to read records from a topic.
- Explain why starting the consumer before sending records is helpful on a first test.
- Use a new consumer group to re-read retained records.
- Inspect record keys, partitions, and offsets.
- Recognize common errors when connecting and testing with the Kafka CLI.

## 2. Environment Preparation

This lab assumes you already have a running Kafka cluster and the Apache Kafka command-line toolset on the current machine. If you just completed environment setup, use the bootstrap server address configured in that step.

Examples in this lesson use:

- Bootstrap server: **localhost:9092**
- Topic: **first-events**
- Consumer group: **first-events-reader**
- One partition so record ordering is easy to observe.
- Replication factor of 1, suitable for a single-broker Kafka cluster in a practice environment.

If your broker uses another address or port, replace **localhost:9092** in the commands with the actual bootstrap server address. When running Kafka in Docker, the address used from the host machine may differ from the address used by containers; choose the listener advertised for the exact place where you run the CLI.

### 2.1. Locating the Kafka CLI Directory

The commands in this lesson live in the **bin** directory of the Kafka distribution.

On Linux or macOS, use the **.sh** scripts:

- **bin/kafka-topics.sh**
- **bin/kafka-console-producer.sh**
- **bin/kafka-console-consumer.sh**
- **bin/kafka-broker-api-versions.sh**

On Windows PowerShell, use the **.bat** files in **bin\windows**:

- **.\bin\windows\kafka-topics.bat**
- **.\bin\windows\kafka-console-producer.bat**
- **.\bin\windows\kafka-console-consumer.bat**
- **.\bin\windows\kafka-broker-api-versions.bat**

Open a terminal in the root directory of the extracted Kafka distribution to run these paths. If you added the scripts directory to PATH, you can invoke the command names directly.

### 2.2. Checking the Broker

On Linux or macOS:

~~~bash
bin/kafka-broker-api-versions.sh --bootstrap-server localhost:9092
~~~

On Windows PowerShell:

~~~powershell
.\bin\windows\kafka-broker-api-versions.bat --bootstrap-server localhost:9092
~~~

If the connection succeeds, the CLI displays the API versions supported by the broker. Exact output depends on the Kafka version and cluster configuration.

This command is a quick connectivity check from the CLI to the broker. If it cannot connect, verify that the broker is running, the bootstrap server is correct, and the listener is reachable from the current terminal. On clusters with TLS or SASL enabled, the client also requires appropriate security configuration.

## 3. Data Flow in This Lab

The console tools act as an independent producer and consumer. The producer writes records to the topic; the broker stores records in the partition; the consumer reads records according to the consumer group's progress.

~~~mermaid
flowchart LR
    P[Console Producer] -->|Send record| T[(Topic: first-events)]
    T --> B[Partition 0]
    B --> C[Console Consumer]
    C --> G[Consumer group: first-events-reader]
~~~

In this lesson, the topic has one partition so all records are written to the same log. That makes it easy to observe write and read order. In real systems with multiple partitions, ordering is guaranteed within each partition; there is no default total order across all partitions.

## 4. Creating Your First Topic

A topic is a logical name representing a stream of records. Before sending data, create the **first-events** topic.

### 4.1. Creating the Topic on Linux or macOS

~~~bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 --create --topic first-events --partitions 1 --replication-factor 1
~~~

### 4.2. Creating the Topic on Windows PowerShell

~~~powershell
.\bin\windows\kafka-topics.bat --bootstrap-server localhost:9092 --create --topic first-events --partitions 1 --replication-factor 1
~~~

In the command above:

| Parameter | Meaning |
|---|---|
| **--bootstrap-server** | Address the CLI uses to discover and connect to the Kafka cluster. |
| **--create** | Requests topic creation. |
| **--topic** | Name of the topic to create. |
| **--partitions 1** | Creates one partition. |
| **--replication-factor 1** | Stores one copy of the partition. |

A replication factor of 1 fits a cluster with only one broker. If your cluster has multiple brokers, you can choose a higher replication factor, though it must not exceed the number of brokers capable of storing replicas. Production environments usually require replication factors and ISR settings aligned with availability requirements; this lab focuses purely on sending and reading records.

If the command reports that the topic already exists, there is no need to recreate it. Use the describe command in the next section to inspect the current configuration.

### 4.3. Listing and Describing the Topic

List topics:

~~~bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 --list
~~~

Describe the newly created topic:

~~~bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic first-events
~~~

On Windows, replace **bin/kafka-topics.sh** with **.\bin\windows\kafka-topics.bat**.

The describe output shows how many partitions the topic has and its replication factor. With this lab's configuration, you will see one partition with ID **0**. The **Leader**, **Replicas**, and **Isr** fields show which broker holds the replica and the in-sync replica state. Broker IDs and certain fields may vary across environments.

## 5. Starting the Console Consumer to Read Records

A consumer is an application that reads records from a topic. Open the **first terminal** and start the consumer before sending data.

Linux or macOS:

~~~bash
bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic first-events --group first-events-reader
~~~

Windows PowerShell:

~~~powershell
.\bin\windows\kafka-console-consumer.bat --bootstrap-server localhost:9092 --topic first-events --group first-events-reader
~~~

The terminal waits for new records. When no data has been sent yet, seeing no output lines is normal.

We pass **--group first-events-reader** so the consumer joins a clearly named consumer group. Kafka tracks read progress per group and partition. If you stop and restart the consumer with the same group, it resumes from the group's committed offset according to the consumer configuration.

Keep this terminal open. We will send records from a second terminal.

## 6. Sending Records with the Console Producer

Open a **second terminal**, inside the Kafka directory, and start the producer.

Linux or macOS:

~~~bash
bin/kafka-console-producer.sh --bootstrap-server localhost:9092 --topic first-events
~~~

Windows PowerShell:

~~~powershell
.\bin\windows\kafka-console-producer.bat --bootstrap-server localhost:9092 --topic first-events
~~~

Once the producer is ready, enter each of the following lines and press Enter after each line:

~~~text
OrderCreated orderId=ORD-1001
PaymentAuthorized orderId=ORD-1001
OrderCreated orderId=ORD-1002
~~~

Each line sent is one record. By default, the console producer uses the entered line text as a string value; at this step, the record has no key because key parsing has not been enabled.

Return to the consumer terminal. You will see the sent values appear in sequence:

~~~text
OrderCreated orderId=ORD-1001
PaymentAuthorized orderId=ORD-1001
OrderCreated orderId=ORD-1002
~~~

When the consumer is running and the topic has one partition, you can observe the records in the order they were written to that partition. Once finished sending, press **Ctrl+C** in the producer terminal to exit the producer. The consumer continues waiting for new records; press **Ctrl+C** in the consumer terminal when you want to stop it.

**Key point to remember:** pressing Enter in the console producer sends one record. A single producer session can send many records consecutively. Do not enter blank lines unless you intend to send a record with an empty value.

## 7. Re-reading Sent Records

Kafka retains records according to the topic's retention policy. A consumer group can read retained records even after the producer has exited.

To replay from the beginning predictably, use a **new consumer group** and add **--from-beginning**.

Linux or macOS:

~~~bash
bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic first-events --group first-events-replay --from-beginning
~~~

Windows PowerShell:

~~~powershell
.\bin\windows\kafka-console-consumer.bat --bootstrap-server localhost:9092 --topic first-events --group first-events-replay --from-beginning
~~~

The consumer group **first-events-replay** has no committed offset yet, so it can start reading from the earliest record still retained in the topic. You will see the three sent records again.

Important note: **--from-beginning** sets the behavior when a group has no valid committed offset. If the group already has a committed offset, the consumer resumes from the saved progress; adding this option does not automatically rewind an active group to the beginning of the topic. Using a fresh group ID for replay in this lab avoids confusion with the previous group's progress.

This is a key difference between Kafka and traditional queue models that typically delete a message once a consumer acknowledges it. In Kafka, consumer groups manage their own offsets while records remain stored according to retention or log compaction.

## 8. Observing Keys, Partitions, and Offsets

In the earlier steps, the producer sent only values. In practice, records usually have both a key and a value. Keys can be used to route records to partitions—for example, events for the same order use **orderId** as the key.

### 8.1. Sending Records with Keys

Start the producer with two properties:

- **parse.key=true**: tells the producer to parse a key from the input line.
- **key.separator=:**: uses a colon to separate the key and value.

Linux or macOS:

~~~bash
bin/kafka-console-producer.sh --bootstrap-server localhost:9092 --topic first-events --property parse.key=true --property key.separator=:
~~~

Windows PowerShell:

~~~powershell
.\bin\windows\kafka-console-producer.bat --bootstrap-server localhost:9092 --topic first-events --property parse.key=true --property key.separator=:
~~~

Enter these lines:

~~~text
ORD-1001:OrderShipped
ORD-1002:OrderCreated
ORD-1001:DeliveryUpdated
~~~

With this format, the part before **:** is the key and the part after **:** is the value. For example, the first record has key **ORD-1001** and value **OrderShipped**.

### 8.2. Printing Keys and Metadata When Consuming

Use a new consumer group to read from the beginning and display the key, partition, offset, and timestamp:

Linux or macOS:

~~~bash
bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic first-events --group first-events-inspector --from-beginning --property print.key=true --property print.partition=true --property print.offset=true --property print.timestamp=true
~~~

Windows PowerShell:

~~~powershell
.\bin\windows\kafka-console-consumer.bat --bootstrap-server localhost:9092 --topic first-events --group first-events-inspector --from-beginning --property print.key=true --property print.partition=true --property print.offset=true --property print.timestamp=true
~~~

The output will include metadata. Exact formatting depends on the Kafka version, though you can identify:

- **Key:** value the producer uses to identify or route the record.
- **Value:** event payload sent.
- **Partition:** partition holding the record.
- **Offset:** position of the record within that partition.
- **Timestamp:** timestamp attached to the record per producer/topic configuration.

In this lesson, the topic has only one partition, so all records belong to partition **0** and offsets increase in write order. Offsets start from the log's current position; if the topic already had data or was used previously, the values you observe may differ from the examples.

A key is not a unique record ID and Kafka does not enforce key uniqueness. Multiple records can share the same key. When using the default partitioner with a non-null key, records with the same key are typically routed to the same partition. Therefore, choosing **orderId** as the key helps keep events for a single order ordered within the same partition.

## 9. Testing Independent Consumer Groups

A topic can be read independently by multiple consumer groups. To observe this, open two terminals and run two consumers with different group IDs, each using **--from-beginning**:

~~~bash
bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic first-events --group inventory-lab --from-beginning
~~~

~~~bash
bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 --topic first-events --group analytics-lab --from-beginning
~~~

Both consumer groups can receive the records still retained in the topic. When you send another record from the producer, both groups can read that record at their own pace.

This differs from running two consumers in the same group. Consumers in the same group divide partitions among themselves to share load; different groups maintain independent offsets and each group can read the same stream for its own purpose.

## 10. Common Errors and How to Check

| Symptom | Possible Cause | How to Check |
|---|---|---|
| **Connection to node -1 could not be established** | Broker not running, wrong bootstrap server address, or listener unreachable from the current machine. | Check the broker process, ports, and listener address; rerun **kafka-broker-api-versions**. |
| **TopicExistsException** | Topic already exists. | Use **kafka-topics --describe** to inspect the existing topic rather than recreating it. |
| **InvalidReplicationFactorException** | Replication factor is greater than the number of brokers that can store replicas. | On a single-broker cluster, use **--replication-factor 1**. |
| Consumer prints no records | Consumer is waiting for new records, wrong topic/broker, or the group already has an offset at the end of the log. | Verify the topic, send a new record while the consumer is running, or use a new group with **--from-beginning**. |
| Cannot authenticate or permission denied | Cluster enables SASL/TLS/ACL, but the CLI lacks proper config or the principal lacks permissions. | Use a client config matching the cluster and verify read/write permissions on the topic. |
| Producer succeeds but consumer cannot read | Consumer is using a group at a different offset, wrong topic, or lacks read permission. | Verify bootstrap server, topic, group ID, and consumer ACL permissions. |

Checklist in order when the CLI does not work:

1. Broker is started and cluster state is healthy.
2. Bootstrap server address matches the environment running the CLI.
3. Topic exists and has partition leaders.
4. Producer has write permission on the topic.
5. Consumer has read permission on the topic and access to the consumer group.
6. Consumer is reading from the expected offset or needs a new group to replay data.

If Kafka runs in Docker, distinguish the address inside the Docker network from the address published to the host machine. A broker may accept the initial connection and then return an advertised listener address that the client cannot reach. In that case, check the listener/advertised listener configuration in cluster setup.

## 11. Reinforcement Exercise

Repeat the workflow with the topic **orders-lab**:

1. Create a topic with one partition and a replication factor suitable for the number of brokers in your environment.
2. Start consumer group **orders-reader** before sending data.
3. Send at least three records, including two records with the same key **ORD-2001**.
4. Use a new consumer group **orders-replay** to read again from the beginning.
5. Enable **print.key**, **print.partition**, and **print.offset** to inspect metadata.
6. Start another consumer group **orders-analytics** and confirm it also reads the records.
7. Record the results: how many partitions the topic has, each record's key/value, and their offsets.

Self-check questions:

1. Why should you start the consumer before sending records on a first test?
2. How many records correspond to one line entered in the console producer?
3. Does **--from-beginning** always rewind an already-active consumer group to the start of the topic?
4. Why can two different consumer groups read the same record?
5. If two records share the same key, does the key ensure they are placed in the same partition?
6. Are offsets scoped to a topic or to a partition?
7. If a topic has only one partition, what is the parallelism limit of a single consumer group?
8. Why is a replication factor of 1 suitable only for a single-broker lab and not for broker fault tolerance?

## 12. Expected Outcomes

You have completed the lab when you can confirm the following:

- The Kafka CLI connects to the bootstrap server.
- Topic **first-events** exists with the configured partitions.
- The console producer sends multiple records.
- The console consumer receives record values.
- A new consumer group can re-read retained records using **--from-beginning**.
- You observed keys, partitions, and offsets using metadata printing properties.
- You can explain offset independence between consumer groups.

Console producer and console consumer are quick tools for verifying data flows, very helpful when learning Kafka or diagnosing connections. In real applications, producers and consumers are implemented with client libraries such as the Java Kafka Client or Spring Kafka. Serializers, schemas, retries, offset commits, idempotency, ordering, and transactions are covered in subsequent lessons of the KAFKA module.
