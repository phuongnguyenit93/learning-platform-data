# Overview of Email and XMPP Transports and Specialized Integration Needs

## 1. Why Does SOAP Need Transports Beyond HTTP?

In the **SPRING_WEB_SERVICES** module, SOAP services are developed **contract-first**: XSD defines data structures, WSDL describes operations and bindings, JAXB/OXM maps XML, and Spring-WS dispatches messages to `@Endpoint`. However, not every partner can call an HTTP endpoint directly. An organization may only permit exchanges via email mailboxes; an internal system may already operate an XMPP network with JID identities to pass messages between actors.

Spring-WS decouples the **SOAP message** from the **transport**. The same `WebServiceMessage` can be sent via multiple senders, handed by a receiver to `MessageDispatcher`, and processed by endpoint mappings, interceptors, and `@Endpoint`. Thus, XSD/WSDL and business endpoints can stay stable when swapping delivery channels, provided payloads/Envelopes and integration conventions are compatible.

In Spring-WS **4.1.4**, documented and API-published transports include:

- **Email:** `MailMessageSender` on the client, `MailMessageReceiver` on the server. Requests are sent via SMTP; responses are retrieved via POP3 or IMAP.
- **XMPP:** `XmppMessageSender` on the client, `XmppMessageReceiver` on the server. Implemented using the Smack library and JID addresses.
- **Shared components:** `WebServiceMessageFactory`, `WebServiceTemplate`, `MessageDispatcher`, endpoint mappings, `EndpointInterceptor`, and JAXB/OXM.

These are real transports in Spring-WS, not merely legacy examples. However, they are not HTTP under another name: response retrieval, timeouts, routing, security, reliability, and operations all differ.

### Learning Objectives

After this lesson in the **Extended Transports** chapter, you will be able to:

1. Distinguish SOAP messages, SOAP bindings, and transports.
2. Describe the roles of `WebServiceMessageSender`, `WebServiceMessageReceiver`, `MessageDispatcher`, and `WebServiceMessageFactory`.
3. Understand email SOAP flows across SMTP, POP3/IMAP, `MailMessageSender`, `MailMessageReceiver`, and `MonitoringStrategy`.
4. Understand XMPP SOAP flows across `XmppMessageSender`, `XmppMessageReceiver`, Smack, and JIDs.
5. Choose appropriate polling, IMAP IDLE, receive timeouts, correlation, and reply routing.
6. Distinguish Spring-WS transports from Spring Integration channel adapters.
7. Design transport/message security, destination allowlists, payload limits, and error handling.
8. Plan testing and operations for email/XMPP integrations.

**Core principle:** XSD/WSDL describes data and operation semantics. Transport decides how messages move and how responses return. Changing transports does not automatically solve retries, duplicates, identity, authorization, or transactions.

## 2. General Model: The Message Is Not the Delivery Channel

### 2.1. Layers to Distinguish

| Layer | Responsibility | Example |
| --- | --- | --- |
| Business contract | Defines requests, responses, Faults, and data rules. | XSD `SubmitInvoiceRequest`, WSDL `SubmitInvoice`. |
| SOAP message | Envelope, Header, Body, Fault, and MIME parts if present. | SOAP 1.1 Envelope carrying XML payload. |
| Message factory | Creates/reads `WebServiceMessage` from transport representations. | `SaajSoapMessageFactory`. |
| Spring-WS dispatcher | Maps messages to endpoints, invokes interceptors and adapters. | `MessageDispatcher`, `PayloadRootAnnotationMethodEndpointMapping`. |
| Transport | Sends/receives messages over external channels. | HTTP, email, XMPP, JMS. |
| Application service | Executes business logic and manages state. | Validates invoice, issues receipt, updates status. |

~~~mermaid
flowchart TD
    A["XSD + WSDL contract"] --> B["JAXB / XML payload"]
    B --> C["SOAP WebServiceMessage"]
    C --> D{"Transport sender"}
    D --> E["HTTP / HTTPS"]
    D --> F["Email: SMTP"]
    D --> G["XMPP: Smack / JID"]
    E --> H["Transport-specific receiver"]
    F --> H
    G --> H
    H --> I["WebServiceMessageFactory"]
    I --> J["MessageDispatcher"]
    J --> K["Endpoint mapping / interceptors"]
    K --> L["@Endpoint"]
    L --> M["Business service"]
    M --> N["SOAP response / Fault"]
~~~

This diagram is conceptual. With email, the server usually runs an independent receiver monitoring a mailbox; with XMPP, the receiver registers message handling on an XMPP connection. Not every transport passes through `MessageDispatcherServlet` or an HTTP servlet.

### 2.2. `WebServiceTemplate` Selects a Sender by URI

On the client side, `WebServiceTemplate` marshals/unmarshals objects and picks the `WebServiceMessageSender` matching the target URI. You can set a `defaultUri` on the template or pass the URI at call time. The template can also be configured with one or multiple message senders.

~~~java
Object response = webServiceTemplate.marshalSendAndReceive(
    "https://partner.example.com/ws",
    request);
~~~

or use a configured `defaultUri`:

~~~java
Object response =
    webServiceTemplate.marshalSendAndReceive(request);
~~~

The URI scheme signals which sender handles the transport. Senders can also check destinations using `DestinationPolicy`. Never interpolate user-supplied URIs into calls without validation/allowlisting.

### 2.3. Endpoints Should Be Independent of SMTP and XMPP

A well-designed endpoint processes business XML semantics without opening mailboxes or logging into XMPP servers itself.

~~~java
@Endpoint
public class InvoiceEndpoint {
    private static final String NS =
        "https://example.com/invoices/v1";

    private final InvoiceApplicationService service;

    public InvoiceEndpoint(InvoiceApplicationService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "SubmitInvoiceRequest")
    @ResponsePayload
    public SubmitInvoiceResponse submit(
            @RequestPayload SubmitInvoiceRequest request) {
        return service.submit(request);
    }
}
~~~

Request/response classes are generated from XSD; the service is an application component. The endpoint handles the same QName and payload whenever a receiver forwards compatible messages to the dispatcher.

**Limitation:** sharing XSD/WSDL does not mean transport behaviors match. HTTP typically returns a response on the same exchange; email sends a separate message; XMPP sends a reply stanza. Timeouts, reply addresses, delivery errors, and retry semantics still differ.

## 3. Comparing HTTP, Email, and XMPP

| Criterion | HTTP/HTTPS | Email transport | XMPP transport |
| --- | --- | --- | --- |
| Address | Service URL/URI. | Mailbox via `mailto` URI. | JID via `xmpp` URI. |
| Primary channel | Request/response over HTTP connection. | SMTP send; POP3/IMAP receive. | XMPP connection, message stanzas via Smack. |
| Client | HTTP message sender. | `MailMessageSender`. | `XmppMessageSender`. |
| Server | HTTP receiver/Servlet. | `MailMessageReceiver` polling mailbox. | `XmppMessageReceiver` using connection. |
| Response | Usually within same HTTP exchange. | Separate email sent back to mailbox. | Separate XMPP message, needs correlation. |
| Receive trigger | When HTTP request arrives. | Polling or IMAP IDLE. | Message events on connection. |
| Latency | Usually low and interactive. | Can be high, depending on queues/polling/mail servers. | Usually near real-time, depending on connection/server. |
| Presence | Not a core feature. | No actor-network presence. | Supports presence. |
| Risks | TLS/proxies/rate limits/HTTP retries. | Spam, mailbox quotas, MIME parsing, duplicate/late mail. | JID routing, connection state, stanza limits, domain policies. |

**Do not choose a transport based on technical preference.** Start from partner capabilities, acceptable latency, response model, load, payload size, security boundaries, and operational costs.

## 4. Email Transport in Spring-WS

### 4.1. SOAP Email Flow

Email transport relies on three components:

- **SMTP:** sends requests or responses.
- **POP3 or IMAP:** accesses mailboxes containing requests/responses.
- **Mailbox:** stores messages, typically in folders like `INBOX`.

Server-side `MailMessageReceiver` monitors a POP3/IMAP folder, converts emails into `WebServiceMessage`, hands them to `MessageDispatcher`, and sends responses via SMTP.

Client-side `MailMessageSender` builds an email from `WebServiceMessage`, sends it via SMTP, and waits for a reply email via POP3/IMAP. Thus the client may block while awaiting the response.

~~~mermaid
sequenceDiagram
    participant C as SOAP client
    participant SMTP as SMTP server
    participant MB as Server mailbox
    participant R as MailMessageReceiver
    participant D as MessageDispatcher
    participant E as @Endpoint
    participant MBR as Client reply mailbox
    C->>SMTP: Send email containing SOAP request
    SMTP->>MB: Deliver to server mailbox
    R->>MB: Poll or IMAP IDLE
    MB-->>R: New email
    R->>D: Pass WebServiceMessage
    D->>E: Dispatch by SOAP payload
    E-->>D: SOAP response or Fault
    D->>SMTP: Send response via SMTP
    SMTP->>MBR: Deliver reply email
    C->>MBR: Poll POP3/IMAP and receive response
~~~

This diagram illustrates a request/response flow. Emails can arrive late, be duplicated, hit spam filters, land in other folders, or be rejected by mail servers. Email delivery does not equate to successful business execution.

### 4.2. `MailMessageReceiver` and `MonitoringStrategy`

`MailMessageReceiver` is a standalone server-side component requiring:

1. `WebServiceMessageFactory` to build SOAP messages;
2. `MessageDispatcher` to route requests to endpoints;
3. `storeUri` to access the inbound request mailbox, usually POP3/IMAP;
4. `transportUri` to send responses, usually SMTP;
5. `MonitoringStrategy` to detect new mail.

| Strategy | How it works | When suitable |
| --- | --- | --- |
| `PollingMonitoringStrategy` | Polls folder periodically. | IMAP server lacks IDLE or simple mechanism desired. |
| `Pop3PollingMonitoringStrategy` | Dedicated strategy for POP3. | POP3 mailboxes; do not use generic `PollingMonitoringStrategy` for POP3. |
| `ImapIdleMonitoringStrategy` | Relies on IMAP IDLE notifications on mailbox changes. | IMAP server supports IDLE and periodic polling should be minimized. |

Spring-WS allows configuring `pollingInterval` and `deleteMessages`. Spring-WS 4.1.4 Javadoc documents `PollingMonitoringStrategy`'s default polling interval as 60 seconds; set the interval explicitly per deployment needs rather than relying on defaults. Monitoring strategies delete processed emails by default; adjust `deleteMessages` if retention policies require otherwise.

**Important distinction:** deleting mail after the handler runs is not in the same transaction as the business database. If the process dies after saving an invoice but before finishing mailbox cleanup, the message may be reprocessed or mailbox state may fail to reflect the business commit. Business-layer idempotency/deduplication is mandatory.

### 4.3. Server-Side Email Transport Configuration Example

~~~xml
<beans>
    <bean id="messageFactory"
          class="org.springframework.ws.soap.saaj.SaajSoapMessageFactory"/>
    <bean id="mailReceiver"
          class="org.springframework.ws.transport.mail.MailMessageReceiver">
        <property name="messageFactory" ref="messageFactory"/>
        <property name="from" value="soap-server@example.com"/>
        <property name="storeUri" value="MAIL_STORE_URI_FROM_SECRET_CONFIG"/>
        <property name="transportUri" value="SMTP_TRANSPORT_URI_FROM_SECRET_CONFIG"/>
        <property name="messageReceiver" ref="messageDispatcher"/>
        <property name="monitoringStrategy">
            <bean class="org.springframework.ws.transport.mail.monitor.PollingMonitoringStrategy">
                <property name="pollingInterval" value="30000"/>
                <property name="deleteMessages" value="true"/>
            </bean>
        </property>
    </bean>
    <bean id="messageDispatcher"
          class="org.springframework.ws.soap.server.SoapMessageDispatcher"/>
</beans>
~~~

This is an **illustrative configuration skeleton**, assuming Jakarta Mail dependencies and endpoint mapping beans are configured appropriately. In a real project, `messageDispatcher` must be wired with endpoint mappings and exception resolvers; this snippet is not a complete application.

Mail URIs must come from a controlled secret/configuration system. Never put real mailbox usernames/passwords into XML checked into Git or logs.

### 4.4. URIs and `MailMessageSender` Configuration

Client `MailMessageSender` uses target URIs such as:

~~~text
mailto:partner@example.com
mailto:partner@example.com?subject=SOAP%20Request
~~~

The URI identifies the receiving mailbox; the sender also needs:

- `transportUri`: mail transport for sending (usually SMTP);
- `storeUri`: mail store for receiving responses (POP3/IMAP);
- `from`: managed sender address;
- receive timeout: how long the client waits for reply mail;
- subject/metadata conventions agreed upon with the partner.

Client example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.transport.mail.MailMessageSender;
import org.springframework.ws.soap.saaj.SaajSoapMessageFactory;

@Configuration
public class EmailSoapClientConfiguration {
    @Bean
    public MailMessageSender mailMessageSender(Environment env) {
        MailMessageSender sender = new MailMessageSender();
        sender.setFrom("soap-client@example.com");
        sender.setTransportUri(
            env.getRequiredProperty("soap.mail.transport-uri"));
        sender.setStoreUri(
            env.getRequiredProperty("soap.mail.store-uri"));
        sender.setReceiveSleepTime(120_000);
        return sender;
    }

    @Bean
    public WebServiceTemplate emailSoapTemplate(
            SaajSoapMessageFactory messageFactory,
            Jaxb2Marshaller marshaller,
            MailMessageSender mailMessageSender) {
        WebServiceTemplate template =
            new WebServiceTemplate(messageFactory);
        template.setMarshaller(marshaller);
        template.setUnmarshaller(marshaller);
        template.setMessageSender(mailMessageSender);
        template.setDefaultUri(
            "mailto:partner@example.com?subject=SOAP%20Request");
        return template;
    }
}
~~~

This is a Spring-WS 4.1.x example with Jakarta Mail. `MailMessageSender` remains in package `org.springframework.ws.transport.mail`. The value `120_000` is illustrative; configure timeouts based on polling intervals, mail server latency, and SLAs. Javadoc requires receive sleep time to be no smaller than the receiver's polling interval in request/response conversations.

In some cases, pass the URI per call rather than using `defaultUri`, especially when one client targets multiple partners. Never interpolate arbitrary email addresses into URIs without validation/allowlisting.

### 4.5. Email Request/Response Is Not Equivalent to an HTTP Round Trip

`MailMessageSender` can wait for a reply email, but that does not turn SMTP into a low-latency synchronous transport. The client invokes a request/response API in Java while underneath separate mail storage, relay, and retrieval processes execute.

Consequences:

- A long timeout does not prove the server failed; the request email may still sit in a queue.
- Retries can send two emails and execute business logic twice.
- Subject lines alone are not sufficient as unique correlation keys.
- A mailbox can receive emails from sources outside the partner list.
- The server may receive emails altered, forwarded, or routed through other gateways.
- SMTP acceptance does not mean the recipient received or processed the message; use application-level receipts/acknowledgements when important.

If the use case tolerates slow processing, design **acknowledgement + correlation ID + operation status** rather than blocking threads waiting for mail indefinitely.

### 4.6. Out-of-Band Replies and Destination Safety

With WS-Addressing `ReplyTo`/`FaultTo`, the server may need to send responses to an address outside the request stream. For mail senders, Spring-WS validates mailboxes and rejects certain local-only mailbox hosts by default. Attach a `DestinationPolicy` if domain allowlists or stricter rules are needed.

This is a critical security boundary: **never let a requester steer the server into sending SOAP Faults to internal mailboxes or cross-tenant addresses**. Enforce:

- Domain/email recipient allowlists tied to authenticated partners;
- Mailbox syntax checks, header injection protection, recipient counts, and length limits;
- Never trusting `ReplyTo` merely because it carries a valid QName;
- Blocking localhost/internal-only addresses and unauthorized destinations;
- Auditing destinations at normalized metadata levels;
- Limiting SMTP relay access, outbound rates, and attachment sizes.

If out-of-band replies are unnecessary, keep responses within pre-agreed mailbox conventions.

## 5. XMPP Transport in Spring-WS

### 5.1. XMPP Is an Identity-Based Messaging Network, Not Real-Time Email

**XMPP (Extensible Messaging and Presence Protocol)**, formerly commonly called Jabber, is an XML-based messaging protocol. In XMPP, actors have **Jabber ID/JID** addresses, can exchange direct messages, and broadcast presence states.

Spring-WS uses the **Smack** library for XMPP integration. Two main components:

- `XmppMessageSender`: implements `WebServiceMessageSender`, used by `WebServiceTemplate`;
- `XmppMessageReceiver`: receives XMPP messages on the server and forwards them to `MessageDispatcher`.

Spring-WS 4.1.4 still publishes these sender/receiver classes in `org.springframework.ws.transport.xmpp`; this is an explicit Spring-WS transport implementation.

### 5.2. JIDs and `xmpp` URIs

A JID typically follows the structure:

~~~text
localpart@domainpart/resource
~~~

Example:

~~~text
invoice-bot@example.org/soap-gateway
~~~

An `xmpp` URI specifies the destination JID:

~~~text
xmpp:invoice-bot@example.org
~~~

The resource can identify a specific connection/client. When designing routing, align on destination JIDs, login accounts, XMPP service domains, and reply handling.

Do not treat a JID as an email string. JIDs have their own normalization/identity rules; a JID's domain also relates to the connection's service domain.

### 5.3. XMPP SOAP Flow

~~~mermaid
sequenceDiagram
    participant C as SOAP client
    participant S as Smack XMPPConnection
    participant X as XMPP server
    participant R as XmppMessageReceiver
    participant D as MessageDispatcher
    participant E as @Endpoint
    C->>S: Create SOAP WebServiceMessage
    S->>X: Send XMPP message to server JID
    X->>R: Message stanza arrives at receiver
    R->>D: Convert to WebServiceMessage
    D->>E: Dispatch by payload QName
    E-->>D: SOAP response / Fault
    D-->>R: Response message
    R->>X: Send reply stanza
    X-->>S: Reply reaches client
~~~

This diagram shows a standard request-response flow. XMPP also has presence, stanza extensions, and multi-actor interactions; however, `XmppMessageSender` still executes a `WebServiceConnection` with a receive call. Do not assume `marshalSendAndReceive` over XMPP means the application is designed as a full asynchronous workflow.

### 5.4. XMPP Connection and Receiver

Server-side `XmppMessageReceiver` requires:

- A connected and authenticated `XMPPConnection`/`XMPPTCPConnection`;
- A `WebServiceMessageFactory`;
- A `MessageReceiver`, usually `MessageDispatcher`.

Illustrative XML configuration:

~~~xml
<beans>
    <bean id="messageFactory"
          class="org.springframework.ws.soap.saaj.SaajSoapMessageFactory"/>
    <bean id="xmppConnection"
          class="org.springframework.ws.transport.xmpp.support.XmppConnectionFactoryBean">
        <property name="host" value="XMPP_HOST_FROM_SECRET_CONFIG"/>
        <property name="username" value="XMPP_USERNAME_FROM_SECRET_CONFIG"/>
        <property name="password" value="XMPP_PASSWORD_FROM_SECRET_CONFIG"/>
    </bean>
    <bean id="xmppReceiver"
          class="org.springframework.ws.transport.xmpp.XmppMessageReceiver">
        <property name="messageFactory" ref="messageFactory"/>
        <property name="connection" ref="xmppConnection"/>
        <property name="messageReceiver" ref="messageDispatcher"/>
    </bean>
    <bean id="messageDispatcher"
          class="org.springframework.ws.soap.server.SoapMessageDispatcher">
        <!-- Configure endpointMappings and exceptionResolvers in a real application. -->
    </bean>
</beans>
~~~

This is a skeleton configuration. Smack dependencies and transport components must match your Spring-WS version; credentials must come from a secret store. Production also requires lifecycle/reconnect management, TLS, certificate verification, stanza limits, and account/domain policies.

### 5.5. Client-Side `XmppMessageSender`

Client `XmppMessageSender` requires an `XMPPConnection` and a URI formatted as `xmpp:<JID>`. It converts `WebServiceMessage` into an XMPP message, sends it, and waits for a reply.

~~~java
import org.jivesoftware.smack.XMPPConnection;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.transport.xmpp.XmppMessageSender;

@Configuration
public class XmppSoapClientConfiguration {
    @Bean
    public XmppMessageSender xmppMessageSender(
            XMPPConnection connection) {
        XmppMessageSender sender = new XmppMessageSender();
        sender.setConnection(connection);
        sender.setMessageEncoding("UTF-8");
        sender.setReceiveTimeout(30_000);
        return sender;
    }

    @Bean
    public WebServiceTemplate xmppSoapTemplate(
            org.springframework.ws.soap.saaj.SaajSoapMessageFactory factory,
            org.springframework.oxm.jaxb.Jaxb2Marshaller marshaller,
            XmppMessageSender sender) {
        WebServiceTemplate template = new WebServiceTemplate(factory);
        template.setMarshaller(marshaller);
        template.setUnmarshaller(marshaller);
        template.setMessageSender(sender);
        template.setDefaultUri("xmpp:invoice-bot@example.org");
        return template;
    }
}
~~~

This snippet assumes the `XMPPConnection` bean is already created, logged in, and lifecycle-managed. `receiveTimeout` here is an illustrative 30 seconds; `XmppMessageSender` defaults to `-1`, meaning blocking receive with no timeout. **Never leave that default active on SLA-bound request threads** without other controls.

### 5.6. JID Domains and `DestinationPolicy`

When using the sender for peer-supplied destinations (such as WS-Addressing `ReplyTo`), Spring-WS checks whether the JID domain matches the configured connection's service domain. You can add a `DestinationPolicy` to:

- Permit only allowlisted domains/tenants;
- Validate JID formats and resources;
- Prevent unintended routing to internal accounts or domains;
- Apply stricter routing policies to destinations received from partner messages.

Default checks differ by `WebServiceMessageSender.UriSource`: application-configured URIs and remote-message URIs do not share the same trust level. Never turn a JID from a SOAP Header into an outbound destination without validation.

### 5.7. Presence Is Not a SOAP Acknowledgment

XMPP supports presence to advertise whether an account/resource is online, unavailable, or in another state. However:

- Presence does not prove a SOAP operation was processed;
- Sending a message stanza does not prove the business endpoint committed;
- Reply messages still need their own correlation/identifiers;
- An account can be online while its service handler is failing;
- An XMPP connection can reconnect while a request is awaiting a response.

Therefore, enforce SOAP/application acknowledgements, receipt IDs, operation status, and deduplication per business contract. Never infer invoice processing status from presence.

## 6. Email and XMPP in Enterprise Integration Architecture

### 6.1. Choosing by Need

| Need | When Email fits | When XMPP fits |
| --- | --- | --- |
| Partner has only an integration mailbox | Operational mailbox, mail policies, and slower turnaround acceptable. | Unsuitable if partner lacks XMPP infrastructure. |
| Event-driven inbound messages | IMAP IDLE available; polling cannot meet latency. | Stable XMPP connection receiving stanzas near real-time. |
| Batches and documents | Can send emails with messages/attachments per policy. | Can carry metadata; file transfers/extensions need explicit standards and implementation. |
| Actor state | Lacks real-time network presence. | Presence is native to XMPP. |
| Operations | Managing mailboxes, quotas, retention, spam, SMTP/IMAP credentials. | Managing XMPP servers, JIDs, connections/reconnects, stanza policies. |
| Responses | Independent reply email with delay. | XMPP reply message requiring correlation. |

### 6.2. Email and XMPP Do Not Replace Message Brokers Everywhere

When requirements include guaranteed persistence/replay, consumer groups, dead-letter queues, delivery guarantees, transaction integration, and high throughput, evaluate dedicated messaging transports like JMS or another broker. Email and XMPP can suit specific partner ecosystems, but never assume they share the delivery semantics of JMS/brokers.

**Spring-WS transports** move `WebServiceMessage` instances into and out of a SOAP dispatcher. **Spring Integration** provides channel adapters, message channels, routers, transformers, and flow orchestration. Spring Integration has its own Mail and XMPP adapters; they are different abstractions from Spring-WS's `MailMessageSender`/`XmppMessageSender`.

~~~mermaid
flowchart LR
    A["Email/XMPP inbound adapter"] --> B["Spring Integration channel"]
    B --> C["Normalize metadata"]
    C --> D["Validate identity and payload"]
    D --> E["Business service"]
    E --> F["Build SOAP response/receipt"]
    F --> G["Email/XMPP outbound adapter"]
~~~

With Spring Integration, messages can traverse multiple channels/queues; explicit error channels and durable persistence/correlation are required. It is no longer a simple `WebServiceTemplate` request-response call.

### 6.3. When Should HTTP Remain the Primary Transport?

HTTP/HTTPS is usually the right choice when:

- Clients need direct request/response and low latency SLAs;
- Partners can call an endpoint URL over TLS;
- Gateways, observability, rate limits, OAuth2/mTLS, and API management are needed;
- Large file transfers or MTOM over tested infrastructure are required;
- A WSDL/public endpoint needs stable publication.

Email/XMPP are extended options when specific integration constraints make HTTP unworkable, or when the organization already runs that messaging infrastructure.

## 7. Contract-First over Email/XMPP: What Data Must Exist?

### 7.1. XSD/WSDL Still Describes the SOAP Body, Not Every Transport Attribute

XSD can define `requestId`, `correlationId`, `partnerId`/tenant, `documentId`, business timestamps, receipts/status, and typed Faults. Yet XSD/WSDL SOAP bindings do not fully specify:

- SMTP From/To, IMAP folders, mail retention;
- Email `Message-ID`, threading, or subject conventions;
- XMPP connection accounts, JIDs, resources, stanza routing, and presence;
- Receive timeouts, polling intervals, or reconnect behavior;
- Duplicate delivery, quarantine, and mailbox cleanup.

These are **transport/integration configurations** and **operational contracts** that must be agreed upon separately.

### 7.2. Correlation IDs and Idempotency

An email request can land in a mailbox twice; a client can time out and resend. An XMPP sender might miss a response even though the server processed it. For side-effecting operations, applications need:

1. A unique `requestId` or idempotency key per partner;
2. A durable uniqueness constraint in the database;
3. States `RECEIVED`, `PROCESSING`, `SUCCEEDED`, `REJECTED`;
4. A receipt ID and operation status for client lookup;
5. Duplicate handling returning the same result or clear rejection rules;
6. Agreed retention/dedup windows;
7. Correlation IDs across logs/metrics containing no secrets.

**Never use email subjects or JID threads alone as idempotency keys** without contract-backed uniqueness and persistence guarantees.

### 7.3. Turning It into an Asynchronous Workflow

~~~mermaid
sequenceDiagram
    participant P as Partner
    participant T as Email/XMPP transport
    participant S as Spring-WS endpoint
    participant DB as Business database
    P->>T: SubmitRequest(requestId)
    T->>S: Deliver SOAP request
    S->>DB: Register requestId (unique)
    S->>DB: Persist operation as RECEIVED
    S-->>T: SOAP acknowledgement / receipt
    T-->>P: Deliver acknowledgement
    Note over S,DB: Process asynchronously
    S->>DB: Update result SUCCEEDED / REJECTED
    P->>T: GetStatus(receiptId)
    T->>S: SOAP status request
    S->>DB: Read durable result
    S-->>T: SOAP status response
    T-->>P: Deliver status
~~~

This is a **recommended application pattern**, not the default behavior of `MailMessageReceiver` or `XmppMessageReceiver`. True asynchronous processing requires persistent state, schedulers/workers/queues, and an operation status contract.

## 8. Transport and Message Security

### 8.1. Email Is Not a Trusted Channel by Default

SMTP/IMAP/POP3 can be configured with TLS, yet that does not guarantee every email hop is encrypted or that emails are not forwarded, logged, or archived elsewhere.

Enforce TLS for SMTP submission and IMAP/POP3 with certificate verification; dedicated service account credentials; least-privilege mailbox permissions; mailbox allowlists; limits on senders/recipients, message counts, message sizes, and MIME parts; MIME `Content-Type`, attachment, and malware checks; quarantining invalid mail; retention/deletion/backup policies; and never logging raw email bodies or SOAP Security Headers to general logs.

TLS on the SMTP hop does not automatically provide end-to-end SOAP confidentiality/integrity. For sensitive data, consider WS-Security Signature/Encryption or an agreed end-to-end encryption scheme.

### 8.2. XMPP Security and Trust

An XMPP deployment needs TLS/STARTTLS with server certificate/domain verification; dedicated account/service credentials; controls over who can send stanzas to a JID; roster/subscription/presence governance; limits on stanza/body/extension sizes, message rates, and connection counts; validation of sender JID/domain/tenant; and management of reconnects, health checks, and alerts.

**An authenticated XMPP account does not prove the sender of each SOAP business request is authorized.** The service must map the sender JID to a trusted principal/partner identity and authorize per operation/resource.

### 8.3. WS-Security Works Across Multiple Transports

WS-Security lives inside the SOAP Header, so it can be preserved when SOAP messages travel over email or XMPP, provided message factories/receivers and clients/servers handle it properly. Mechanisms include `UsernameToken`, `Timestamp`, XML Signature, XML Encryption, and attachment protection.

Never assume HTTP security behaviors automatically apply to SMTP/XMPP. Spring-WS interceptors validate SOAP messages, while email/XMPP TLS and account authentication live at another layer. Test the same security policy across every transport, including Faults and reply routing.

### 8.4. Destination Policies and SSRF

When a SOAP Header includes WS-Addressing `ReplyTo`/`FaultTo`, the server might open an outbound connection to a requester-supplied destination. This creates SSRF/routing abuse risks unless checked:

- Email: permit only allowed mailboxes/domains; reject local-only destinations and header injections.
- XMPP: validate JID/domain; the domain should match the connection's service domain or an allowlist.
- HTTP out-of-band replies: validate URLs, DNS, private/loopback/link-local IPs, and redirects.
- Never accept destinations from unauthenticated requests.
- Enforce outbound response quotas, timeouts, and auditing.

Spring-WS provides `DestinationPolicy` to add allowlists and sender rules. Default checks help, but **do not replace organizational allowlists** or DNS/rebinding threat-model evaluations.

## 9. Attachments and Payload Limits

### 9.1. SOAP MIME Attachments over Email

Email is a MIME message and can hold MIME parts. However, a transport using MIME does not mean every MIME part automatically becomes a contract-compliant SOAP attachment:

- The root SOAP content must be created/parsed by an appropriate message factory;
- `Content-ID`, `Content-Type`, multipart boundaries, and encodings must be valid;
- XSD/JAXB/MTOM or SwA policies must be uniformly supported by client and server;
- Mail gateways may scan, alter, limit, or block files;
- Email size must account for MIME headers, base64 expansion, body, and attachments.

Never use email as unbounded file transfer. Enforce `maxMessageBytes`, `maxAttachmentBytes`, max part counts, file type allowlists, malware scanning, and storage staging.

### 9.2. XMPP Payloads Should Not Carry Arbitrarily Huge Files

XMPP message stanzas are primarily XML message content. XMPP extensions (XEPs) exist for file transfer, but client and server must both support the exact extension. Never embed huge Base64 binaries into stanzas assuming Smack/XMPP servers tolerate arbitrary XML sizes, memory pressure, packet limits, timeouts, and security scans.

For large files, use a token/URL-protected file or object storage endpoint and send metadata/checksums via SOAP/XMPP; this is an agreed supplemental architecture, not a built-in feature of `XmppMessageSender`.

### 9.3. MTOM Is a SOAP Mechanism

MTOM/XOP optimizes binary data inside SOAP messages; it does not replace SMTP/IMAP/XMPP transports. When using MTOM, the message factory must support MIME packaging, JAXB marshallers must enable MTOM if needed, partners must understand XOP/MTOM, and gateways/transports must not corrupt packages. Test actual file bytes/checksums over the real transport, not just successful SOAP Body marshalling.

## 10. SOAP Faults and Transport Errors

### 10.1. Not Every Failure Produces a SOAP Fault

| Scenario | Failure layer | What the client may observe |
| --- | --- | --- |
| Wrong mailbox/password | SMTP/POP3/IMAP auth | Mail transport exception or inaccessible mailbox. |
| SMTP relay rejects recipient | SMTP | Send error before the SOAP server ever sees the request. |
| Mail lands in spam/quarantine | Mail server/gateway | Client receives no response; request may already have been sent. |
| Full mailbox/quota | Mail store/SMTP | Delivery failure or delayed messages. |
| Slow mail polling | Monitoring strategy | Late response or client timeout. |
| XMPP account fails login | Smack/XMPP connection | Connection/authentication error. |
| Invalid JID/domain mismatch | Destination validation | Destination rejection or transport error. |
| XMPP connection drops | Network/server | Send/receive exception; response may be lost. |
| Invalid SOAP XML | Message factory/parser | SOAP parsing/protocol error if a Fault can be constructed. |
| QName fails endpoint mapping | `MessageDispatcher` | Endpoint mapping exception/protocol error. |
| Bad `UsernameToken`/Signature | WS-Security interceptor | SOAP Security Fault if SOAP processing proceeds far enough. |
| Validation/business error | Endpoint/application | SOAP Fault per exception resolver/contract. |

**A timeout does not prove the operation never ran.** An email request may have reached the server while the reply never returned. An XMPP server may have processed the request before the connection reset prior to reply delivery.

### 10.2. Idempotency Before Retries

~~~text
requestId = partnerId + operationId (unique)
payloadHash = hash(canonical business payload)

If requestId is new:
    register and execute
If requestId exists + same payloadHash:
    return previously stored receipt/result
If requestId exists + different payloadHash:
    reject as idempotency conflict
~~~

This is illustrative application logic. Real implementations need unique constraints/transactions, retention, and durable state. Never store idempotency only in an in-memory map or transport thread.

### 10.3. Fault Contracts Are Transport-Independent

WSDL/XSD can define typed SOAP Faults and business error codes. The same business error should carry a **consistent Fault meaning** whether messages travel over HTTP, email, or XMPP. However, HTTP returns Faults on the connection response; email sends a reply email; XMPP sends a stanza/message response. If transport fails before a SOAP Fault is generated or delivered, the client sees only a transport error. Never include mail/XMPP passwords, stack traces, or sensitive document contents in Fault details.

## 11. Differences Between Spring-WS and Spring Integration

### 11.1. Spring-WS Transport

In Spring-WS:

- `WebServiceMessageSender` sends SOAP `WebServiceMessage`;
- `WebServiceMessageReceiver` or specialized receivers feed SOAP messages to the dispatcher;
- `WebServiceTemplate` provides the client request/response API;
- `MessageDispatcher` routes SOAP messages to endpoints;
- `EndpointInterceptor` and WS-Security handle SOAP-level concerns.

Choose this when the primary goal is **calling or exposing a SOAP service over a Spring-WS-supported transport**.

### 11.2. Spring Integration Adapters

Spring Integration also provides Mail inbound/outbound channel adapters, XMPP inbound/outbound channel adapters, message channels, routers, filters, transformers, service activators, and error channels. Choose it when building **integration flows** across multiple systems and protocols. Check Spring Integration artifacts/versions separately; do not assume these adapters live in `spring-ws-core`.

~~~mermaid
flowchart LR
    A["Email/XMPP inbound adapter"] --> B["Spring Integration channel"]
    B --> C["Normalize metadata"]
    C --> D["Validate identity and payload"]
    D --> E["Business service"]
    E --> F["Build SOAP response/receipt"]
    F --> G["Email/XMPP outbound adapter"]
~~~

With Spring Integration, messages can cross many channels/queues; explicit error channels and durable persistence/correlation are required. It is no longer a simple `WebServiceTemplate` request-response call.

### 11.3. When Should HTTP Remain the Primary Transport?

HTTP/HTTPS usually makes sense when clients need direct request/response and low SLAs; partners can call endpoint URLs over TLS; gateways, observability, rate limits, OAuth2/mTLS, and API management are needed; MTOM over tested infrastructure is required; or WSDL/public endpoints need stable publication.

Email/XMPP are extended options when specific integration constraints make HTTP unsuitable, or when the organization already runs those messaging infrastructures.

## 12. Related Spring-WS APIs

| Transport | API | Responsibility |
| --- | --- | --- |
| Email | `org.springframework.ws.transport.mail.MailMessageSender` | Sends request emails, awaits responses from POP3/IMAP. |
| Email | `org.springframework.ws.transport.mail.MailMessageReceiver` | Receives mail requests, dispatches, and sends responses. |
| Email | `org.springframework.ws.transport.mail.monitor.PollingMonitoringStrategy` | Polls IMAP folders. |
| Email | `org.springframework.ws.transport.mail.monitor.Pop3PollingMonitoringStrategy` | Polls POP3 folders. |
| Email | `org.springframework.ws.transport.mail.monitor.ImapIdleMonitoringStrategy` | Receives IMAP IDLE notifications when server supports it. |
| XMPP | `org.springframework.ws.transport.xmpp.XmppMessageSender` | Sends messages and receives responses. |
| XMPP | `org.springframework.ws.transport.xmpp.XmppMessageReceiver` | Receives XMPP messages and dispatches. |
| XMPP | `org.springframework.ws.transport.xmpp.support.XmppConnectionFactoryBean` | Creates connections from configuration. |

Spring-WS 4.x uses the Jakarta generation of mail APIs; Spring-WS classes remain under `org.springframework.ws`. Mail provider and Smack dependencies must match the BOM/version. Never mix old examples using `javax.mail` or another Smack API generation into a Jakarta project without checking.

Email/XMPP senders and receivers still require a `WebServiceMessageFactory` to create and read SOAP messages. The factory handles SOAP representation; the sender/receiver handles transport.

`WebServiceTemplate` can hold multiple senders, though consider separating templates per transport if each has distinct credentials, timeouts, `DestinationPolicy`, observability, retry policies, and message size limits.

## 13. Testing and Operations

### 13.1. Test Layers

| Test type | Verifies |
| --- | --- |
| XSD/JAXB unit | Payload marshal/unmarshal, QNames, constraints. |
| `MockWebServiceServer` | Client `WebServiceTemplate`, callbacks, SOAP message/response logic. |
| `MockWebServiceClient` | Dispatcher, endpoint mappings, interceptors, and SOAP Faults. |
| Email integration test | SMTP/IMAP or POP3 sandbox, folders, polling/IDLE, response mailbox. |
| XMPP integration test | Smack connections, JIDs, stanza delivery, replies, reconnects, and domain policies. |
| End-to-end | Test mail/XMPP servers with partner client fixtures. |
| Failure/load tests | Duplicate/late delivery, mailbox quotas, offline XMPP, timeouts, concurrency, and recovery. |

Mock SOAP tests do not verify SMTP/IMAP/XMPP routing. Conversely, SMTP acceptance tests do not prove the SOAP Body satisfies XSD or WS-Security validation.

### 13.2. Failure Matrix

| Test case | Email | XMPP |
| --- | --- | --- |
| Wrong credentials | SMTP/IMAP authentication failure. | XMPP authentication failure. |
| Invalid destination | Mailbox syntax/domain allowlist. | JID parsing/service-domain policy. |
| Duplicate message sent | Two emails with same request ID. | Same request ID across messages/stanzas. |
| Late response | IMAP mail arrives after receive timeout. | Reply stanza arrives after receive timeout. |
| Server restart | Remaining mail in mailbox rediscovered per strategy. | Connection reconnects and recovers per server semantics. |
| Lost response | Mail sent successfully, client fails to retrieve. | Server sends reply, client drops connection. |
| Oversized payload | Mail size/attachment quotas. | Stanza/server packet limits. |
| Invalid WS-Security | SOAP Fault or processing error inside mail message. | SOAP Fault or processing error inside XMPP message. |
| Malicious reply destination | Internal/non-allowlisted `ReplyTo` mailbox. | JID domain outside service domain. |
| Duplicate business effect | Idempotency keyed by request ID. | Idempotency keyed by request ID. |

### 13.3. Metrics and Logs

~~~text
soap_transport_requests_total{transport, operation, outcome}
soap_transport_failures_total{transport, failure_category}
soap_transport_receive_wait_seconds{transport}
soap_mailbox_messages_pending
soap_mail_poll_duration_seconds
soap_xmpp_connection_state
soap_xmpp_reconnect_total
soap_business_duplicate_requests_total{operation}
soap_transport_payload_bytes{transport, direction}
~~~

These are suggested metrics. Avoid putting email addresses, full JIDs, usernames, `Message-ID`, `requestId`, or arbitrary payload fields into labels, as they cause high cardinality and data leakage. Logs should capture correlation IDs, transport types, operation QNames, outcomes, and error categories; never log passwords, WS-Security tokens, raw SOAP Envelopes, or attachments.

### 13.4. Minimum Runbook

**Email:** verify SMTP relay/auth/TLS; verify mailbox URI/folder and IMAP/POP3 login; check `MonitoringStrategy`, polling interval/IMAP IDLE, and `deleteMessages`; cross-check `Message-ID`/correlation ID, pending/quarantined mail, and duplicates; check receive timeouts; verify the receiver is running and targeting the right response mailbox.

**XMPP:** verify server availability, TLS/certificates, and authentication; check connection lifecycle, service domain, account/JID/resource; verify `XmppMessageReceiver` is active and the sender holds a connection; inspect JID destination/reply policies, stanza delivery, and response timeouts; verify reconnect/offline behavior; cross-check request IDs and business deduplication.

## 14. Case Study: Partner Sends Invoices via Mailbox, Internal System Uses XMPP

### 14.1. Context

An accounting partner cannot call an HTTP endpoint directly due to network policies. They are permitted only to email an integration mailbox. Internally, the invoice processor broadcasts notifications over XMPP to other service actors.

~~~text
Partner mail client
    → SMTP email containing SOAP SubmitInvoiceRequest
    → MailMessageReceiver / IMAP mailbox
    → Spring-WS MessageDispatcher / InvoiceEndpoint
    → InvoiceApplicationService + database
    → Publish internal event to XMPP
    → XmppMessageSender / destination JID
    → Downstream actor
~~~

### 14.2. Decisions

1. XSD defines `SubmitInvoiceRequest` with `requestId`, `partnerId`, invoice data, and attachment rules.
2. WSDL defines operations and typed Faults; email transport conventions are documented separately.
3. The mail receiver polls the mailbox or uses IMAP IDLE if supported by the environment.
4. Requests must pass sender/domain allowlists and WS-Security/authentication policies; email `From` is not sole proof of identity.
5. The endpoint writes `requestId` to the database with a unique constraint before executing side effects.
6. The application emits events via an outbox after committing the business transaction.
7. XMPP consumers receive events and deduplicate by event ID; never rely on presence as an acknowledgement.
8. Partner clients use a receipt/status operation to check outcomes if reply emails arrive late.

### 14.3. Failures and Recovery

| Incident | Required behavior |
| --- | --- |
| Partner sends the same email twice | Same `requestId` creates only one invoice. |
| Mail received, process dies before DB commit | Message recovers/redelivers per mailbox strategy; no partial state. |
| DB commits successfully, reply email send fails | Retry response or look up receipt; never recreate invoice. |
| XMPP server offline after business commit | Outbox keeps event pending and retries delivery. |
| Downstream XMPP consumer receives duplicate | Consumer deduplicates by event ID. |
| Email contains malicious/oversized attachment | Quarantined/rejected before touching business storage. |
| Fault response targeted at disallowed mailbox | `DestinationPolicy`/allowlist rejects routing. |

**Lesson:** transport delivery, business commit, and downstream event delivery are three separate states. Connect them via transactions/outbox, idempotency, receipts, and monitoring; never assume sending one email or XMPP stanza forms an atomic distributed transaction.

## 15. Common Misconceptions

| Misconception | Accurate view |
| --- | --- |
| “Spring-WS only supports HTTP.” | Spring-WS 4.1.4 also includes email, XMPP, and JMS transports in the support module. |
| “Email/XMPP requires rewriting `@Endpoint`.” | Endpoints can stay unchanged if receivers forward compatible messages to the dispatcher. |
| “Email transport only sends mail, never receives responses.” | `MailMessageSender` can wait for POP3/IMAP responses; servers have `MailMessageReceiver`. |
| “SMTP send success means SOAP operation completed.” | SMTP acceptance is only a transport delivery step. |
| “Mailbox polling defaults to exactly one minute in every version.” | Check the version/strategy and configure the interval explicitly. |
| “IMAP IDLE and polling are the same mechanism.” | Polling checks periodically; IMAP IDLE has the server push mailbox change notices. |
| “POP3 can use any IMAP polling strategy.” | Spring-WS provides a dedicated `Pop3PollingMonitoringStrategy`. |
| “XMPP is just real-time email.” | XMPP has connections, JIDs, stanzas, rosters/presence, and its own extension protocols. |
| “A JID is equivalent to an email address.” | A JID is an XMPP identifier with local/domain/resource semantics. |
| “Online presence means the SOAP server can process requests.” | Presence is not a business acknowledgement. |
| “XMPP sender has no timeout.” | `XmppMessageSender` has `setReceiveTimeout`; default `-1` is blocking without timeout. |
| “Both use MIME, so email and MTOM are the same.” | Email MIME and SOAP MTOM/XOP are different layers/structures. |
| “Spring Integration's XMPP adapter is Spring-WS's `XmppMessageSender`.” | One is a channel adapter; the other is a SOAP `WebServiceMessageSender`. |
| “Transport retries are safe for every operation.” | Side-effecting requests require idempotency/receipts. |
| “WS-Addressing `ReplyTo` is always trustworthy.” | Validate destinations and allowlists; beware SSRF/routing abuse. |
| “No HTTP means no need for WS-Security/TLS.” | Email/XMPP transports need their own security, and SOAP messages may need WS-Security. |
| “A SOAP Fault always reaches the client.” | SMTP/IMAP/XMPP can fail before or after a Fault is created or sent. |

## 16. Checklist for Selecting and Deploying Extended Transports

### Contract and Use Case

- [ ] Documented why email/XMPP is needed over HTTP/HTTPS.
- [ ] XSD/WSDL keeps business payloads, operations, and Faults stable.
- [ ] Defined `requestId`, correlation, receipts, status, and idempotency.
- [ ] Agreed on response modes, timeouts, retries, and SLAs with partners.
- [ ] Documented transport conventions separately: mailboxes/JIDs, subjects, folders, destinations, and metadata.

### Email

- [ ] SMTP, POP3/IMAP hosts, TLS, certificates, and credentials securely managed.
- [ ] `MailMessageSender` configured with valid `transportUri`, `storeUri`, `from`, and receive timeout.
- [ ] `MailMessageReceiver` configured with `messageFactory`, dispatcher, store/transport URIs, and monitoring strategy.
- [ ] POP3 uses the dedicated strategy; IMAP polling/IDLE evaluated against server support.
- [ ] Polling intervals, `deleteMessages`, mailbox retention, and duplicate handling explicitly configured.
- [ ] Domain/mailbox allowlists, spam/quarantine, header injection, and outbound SMTP quotas managed.
- [ ] Message/attachment size limits, MIME parts, and malware scanning tested.

### XMPP

- [ ] Smack/XMPP dependencies match versions.
- [ ] Connections established, authenticated, TLS/certificate-verified, and lifecycle/reconnect managed.
- [ ] `XmppMessageSender` configured with a connection and finite receive timeout where needed.
- [ ] `XmppMessageReceiver` configured with connection, message factory, and dispatcher.
- [ ] Clear JID/domain/resource policies, with `DestinationPolicy` allowlisting remote destinations.
- [ ] Presence never substituted for acknowledgements/business status.
- [ ] Stanza sizes, rate limits, connection counts, offline behavior, and server limits tested.

### Security, Reliability, and Operations

- [ ] Transport server TLS and identities verified.
- [ ] WS-Security/Signature/Encryption applied per threat model and tested on the actual transport.
- [ ] `ReplyTo`/`FaultTo` cannot steer outbound messages to unauthorized addresses/domains.
- [ ] Business deduplication/idempotency, transactions/outbox, and recovery do not depend on a single transport thread.
- [ ] Tests cover duplicates, late replies, timeouts, mailbox/XMPP server outages, reconnects, and restarts.
- [ ] Metrics/logs include correlation without passwords, tokens, raw SOAP payloads, or attachments.
- [ ] Runbooks, mailbox monitoring, XMPP connection alerts, and credential rotation plans exist.

## 17. Self-Check Questions

1. Why does Spring-WS separate `WebServiceMessageFactory`, `MessageDispatcher`, and `WebServiceMessageSender`?
2. Which layers of a SOAP contract can be reused when switching from HTTP to email/XMPP?
3. What roles do SMTP and POP3/IMAP play in `MailMessageSender`?
4. How does `MailMessageReceiver` convert an email into a `WebServiceMessage` and dispatch it?
5. What is the difference between `PollingMonitoringStrategy` and `ImapIdleMonitoringStrategy`?
6. Why does POP3 have its own polling strategy?
7. What is the purpose of `deleteMessages`, and what risk arises when deleting mail asynchronously from business transactions?
8. Why should the mail client's `receiveSleepTime` align with the server's polling interval?
9. How does a `mailto` URI differ from `storeUri` and `transportUri`?
10. Why does SMTP acceptance not mean the endpoint processed the business operation?
11. What components make up a JID, and why is it not identical to an email address?
12. How do the roles of `XmppMessageSender` and `XmppMessageReceiver` differ?
13. Why can `XmppMessageSender`'s default infinite receive timeout cause thread exhaustion?
14. What JID domain condition applies when using out-of-band XMPP replies?
15. How does presence differ from an application acknowledgement?
16. Why can sender and receiver share the same `MessageDispatcher` while transport security still differs?
17. How does a Spring Integration XMPP channel adapter differ from Spring-WS's XMPP message sender?
18. Why does an email attachment not automatically equal SOAP MTOM/XOP?
19. How do you prevent SSRF/routing abuse via WS-Addressing `ReplyTo`/`FaultTo`?
20. Why does an email/XMPP timeout not prove the server has not committed business logic?
21. How should idempotency and receipts be designed for safe retries?
22. When should HTTP/JMS or a broker be preferred over email or XMPP?

## 18. Practice Lab

**Context:** A partner sends invoice issuance commands via SOAP over email. The internal system must broadcast status updates via XMPP. Both transports use the same business XSD/WSDL and must recover from server downtime or duplicate messages.

### Part A — Contract

1. Design XSD for `SubmitInvoiceRequest` containing `requestId`, `partnerId`, invoice data, and `SubmitInvoiceResponse` containing `receiptId`, `status`.
2. Publish the WSDL operation and business Faults; define message correlation metadata.
3. Define request/response mailboxes, XMPP JIDs, timeouts, retry windows, and destination allowlists.

### Part B — Email Transport

4. Configure `SaajSoapMessageFactory`, `MailMessageSender`, and `WebServiceTemplate`.
5. Configure server `MailMessageReceiver` with an IMAP mailbox, SMTP replies, and `PollingMonitoringStrategy`.
6. Try switching to `ImapIdleMonitoringStrategy` if supported by the server; measure latency and resource usage.
7. Send an email containing a SOAP request, inspect the response email, and cross-check `requestId`.
8. Test duplicate emails, delayed responses, mailbox quotas, invalid credentials, malformed MIME, and oversized attachments.

### Part C — XMPP Transport

9. Create a Smack connection with `XmppConnectionFactoryBean`, ensuring TLS and credentials from a secret store.
10. Configure `XmppMessageReceiver` with message factory/dispatcher.
11. Configure client `XmppMessageSender` with a target JID and finite timeout.
12. Test request/response, JID domain mismatches, offline XMPP server, reconnects, and replies targeting disallowed destinations.
13. Demonstrate that online presence does not replace receipts/business acknowledgements.

### Part D — Reliability, Security, and Observability

14. Use a database unique constraint to deduplicate by `partner + requestId`.
15. Use an outbox to emit invoice status over XMPP after the invoice transaction commits.
16. Test WS-Security invalid tokens, bad signatures, timestamp/replay failures, and TLS certificate failures.
17. Test Faults on schema/business errors and distinguish them from transport errors.
18. Emit metrics for mailbox pending/poll latency, XMPP reconnects, transport receive timeouts, business duplicates, and operation outcomes.
19. Write runbooks for SMTP failures, broken IMAP folders, lost XMPP connections, and late responses.

**Acceptance criteria:** the same SOAP contract works over email and XMPP; endpoints remain transport-independent; late responses cause no duplicate side effects on retry; reply destinations are secured; data/credentials stay protected; monitoring separates transport delivery from business completion.

## 19. Official References

- [Spring Web Services Reference 4.1.4 — Transports](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/): email transport, XMPP transport, out-of-band replies, and `WebServiceTemplate`.
- [MailMessageSender API 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/mail/MailMessageSender.html): `mailto` URI, SMTP/POP3/IMAP, receive sleep time.
- [MailMessageReceiver API 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.x/api/org/springframework/ws/transport/mail/MailMessageReceiver.html): receiver lifecycle, Jakarta Mail session, monitoring strategy, and transport/store URI.
- [PollingMonitoringStrategy API 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/mail/monitor/PollingMonitoringStrategy.html): polling interval and behavior.
- [XmppMessageSender API 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/xmpp/XmppMessageSender.html): XMPP connection, JID URI, encoding, and receive timeout.
- [XmppMessageReceiver API 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/xmpp/XmppMessageReceiver.html): server-side receiver and lifecycle.
- [Spring Integration XMPP Support](https://docs.spring.io/spring-integration/reference/xmpp.html): inbound/outbound channel adapters, presence, message headers, and XMPP extensions.
- [Spring Integration Mail Support](https://docs.spring.io/spring-integration/reference/mail.html): mail inbound/outbound channel adapters and message-driven integration flows.

The Spring-WS APIs above reference **release 4.1.4**; projects using other versions must consult the matching Javadoc, dependency management, Jakarta Mail/Smack generations, and test on real runtimes.

## 20. Summary

**Email and XMPP are extended transports implemented directly in Spring Web Services.** Email uses `MailMessageSender`/`MailMessageReceiver` with SMTP and POP3/IMAP; XMPP uses `XmppMessageSender`/`XmppMessageReceiver` built on Smack and JID addresses. Both can pass SOAP `WebServiceMessage` instances to `MessageDispatcher` for contract-first endpoint processing, but differ in addressing, connections, receive behavior, reply routing, timeouts, and operations.

In enterprise integrations, keep **XSD/WSDL and business endpoints stable**, while explicitly defining transport conventions, request correlation, receipts, idempotency, security, destination allowlists, attachment limits, error handling, and recovery. Email delivery, XMPP stanza delivery, and business transaction commits are separate states; never treat them as one atomic transaction.

**Takeaway:** choose email when mailbox ecosystems and slower exchanges fit; choose XMPP when the organization already operates actor/JID infrastructure needing messaging/presence; choose HTTP/JMS or brokers when their semantics fit better. Transport is only the delivery path. A reliable SOAP integration still requires stable contracts, proper authentication, compatibility testing, and business-layer recovery mechanisms.
