# Securing an Operation with WS-Security and Service-Layer Authorization

## Objectives and Context

This lab belongs to the **Integrated Practice** chapter of the **SPRING_WEB_SERVICES** module. We build a **contract-first** SOAP service with Spring Web Services: defining messages with XSD, mapping with JAXB, implementing an `@Endpoint`, and securing a business operation using **WS-Security** and **service-layer Spring Security**. This represents an enterprise integration pattern where **authenticating the calling system's identity** must be clearly separated from **authorizing a specific business operation**.

After this lesson, you will be able to:

1. Require incoming SOAP requests to carry `wsse:UsernameToken` and `wsu:Timestamp`, validating them before the endpoint executes.
2. Populate the authenticated identity into `SecurityContextHolder` and use `@PreAuthorize` to block unauthorized commands.
3. Return appropriate SOAP Faults for rejected requests; test both the happy path and failure paths.
4. Explain the limitations of UsernameToken, replay protection, and when to use message signing, X.509 certificates, or mTLS.

**Scenario:** a partner system sends an `ApproveOrder` command to approve an order. There are two service accounts: `soap-approver` (holding authority `ORDER_APPROVE`) and `soap-reader` (lacking that authority). Both can authenticate successfully, yet only `soap-approver` is allowed to approve a pending order.

| Control Layer | Question Answered | Component |
| --- | --- | --- |
| TLS/HTTPS | Is the transport channel encrypted and the server verified? | TLS, web server/gateway configuration |
| Message authentication | Who is sending the SOAP request? Are the token and timestamp valid? | `Wss4jSecurityInterceptor`, `UserDetailsService` |
| Business authorization | Does this identity have permission to approve orders? | `@EnableMethodSecurity`, `@PreAuthorize` |
| Domain rules | Does this order exist, remain pending, and qualify for approval? | `OrderApprovalService`, transaction/DB |

~~~mermaid
sequenceDiagram
    participant C as SOAP client
    participant H as HTTPS + SecurityFilterChain
    participant W as Wss4jSecurityInterceptor
    participant E as @Endpoint
    participant S as Service + @PreAuthorize
    C->>H: SOAP Envelope + WS-Security
    H->>W: Forward to Spring-WS
    W->>W: Validate Timestamp, UsernameToken, replay
    alt Invalid token
        W-->>C: SOAP Fault - authentication failed
    else Valid token
        W->>E: Set Authentication in SecurityContext
        E->>S: approveOrder(orderId)
        alt Missing ORDER_APPROVE
            S-->>C: SOAP Fault - access denied
        else Authorized and valid business state
            S-->>C: ApproveOrderResponse
        end
    end
~~~

## 1. Creating the SOAP Contract First

Place the XSD at `src/main/resources/xsd/orders.xsd`. The example uses a fixed namespace, clear request/response elements, and JAXB-friendly types:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
           targetNamespace="urn:demo:orders:v1"
           xmlns:tns="urn:demo:orders:v1"
           elementFormDefault="qualified">

    <xs:element name="ApproveOrderRequest">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>

    <xs:element name="ApproveOrderResponse">
        <xs:complexType>
            <xs:sequence>
                <xs:element name="orderId" type="xs:string"/>
                <xs:element name="status" type="xs:string"/>
            </xs:sequence>
        </xs:complexType>
    </xs:element>
</xs:schema>
~~~

Use XJC/JAXB tooling compatible with **Jakarta XML Binding** (Spring Boot 3+/Spring-WS 4+) to generate `ApproveOrderRequest` and `ApproveOrderResponse` in package `com.example.orders.contract`. Configure `DefaultWsdl11Definition` pointing to the XSD if you want to expose the WSDL at `/ws/orders.wsdl`. The examples below assume the project has already configured Spring Web Services to accept SOAP at `/ws`; **never include permissions, passwords, or secrets in the XSD/WSDL**.

A contract-valid SOAP Body looks like:

~~~xml
<ord:ApproveOrderRequest xmlns:ord="urn:demo:orders:v1">
    <ord:orderId>ORD-1001</ord:orderId>
</ord:ApproveOrderRequest>
~~~

At this stage, anyone can craft a valid Body; therefore, XSD validation alone is insufficient to protect the approval command.

## 2. Preparing Dependencies and the HTTP Security Boundary

With Spring Boot 3.x, Spring Security 6.x, and Spring-WS 4.x, rely on the Spring Boot BOM to manage compatible versions rather than manually mixing WSS4J versions. Core Maven dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web-services</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.ws</groupId>
        <artifactId>spring-ws-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>

    <!-- For Spring-WS tests -->
    <dependency>
        <groupId>org.springframework.ws</groupId>
        <artifactId>spring-ws-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

In the sample application's `application.yml`, you can declare:

~~~yaml
spring:
  webservices:
    path: /ws
~~~

**Common pitfall:** `SecurityFilterChain` HTTP checks execute before Spring-WS reads `wsse:Security` from the SOAP Header. If every HTTP request is required to carry Basic/Bearer authentication, valid WS-Security requests may get blocked at the HTTP gate. We permit requests under `/ws/**` to reach the SOAP interceptor; actual access control is **enforced** at WS-Security and the service layer. For REST or other resources, configure separate rules.

## 3. WS-Security Authentication and Spring Security Integration

`Wss4jSecurityInterceptor` runs on incoming SOAP requests and validates security actions in the Header. `SpringSecurityPasswordValidationCallbackHandler` looks up user credentials via `UserDetailsService`; upon successful authentication, it populates an `Authentication` object for the service layer.

The Java example below shows a lab configuration. The two secrets are read from environment variables `WS_APPROVER_SECRET` and `WS_READER_SECRET`; **never hardcode real passwords in source code**.

~~~java
package com.example.orders;

import java.util.Objects;
import org.apache.wss4j.common.cache.MemoryReplayCache;
import org.apache.wss4j.common.cache.ReplayCache;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.userdetails.InMemoryUserDetailsManager;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;
import org.springframework.ws.soap.security.wss4j2.callback.SpringSecurityPasswordValidationCallbackHandler;

@Configuration
@EnableMethodSecurity
public class SoapSecurityBeans {

    @Bean
    UserDetailsService soapUsers() {
        String approverSecret = Objects.requireNonNull(
            System.getenv("WS_APPROVER_SECRET"), "Missing WS_APPROVER_SECRET");
        String readerSecret = Objects.requireNonNull(
            System.getenv("WS_READER_SECRET"), "Missing WS_READER_SECRET");

        return new InMemoryUserDetailsManager(
            User.withUsername("soap-approver")
                .password(approverSecret)
                .authorities("ORDER_APPROVE")
                .build(),
            User.withUsername("soap-reader")
                .password(readerSecret)
                .authorities("ORDER_READ")
                .build()
        );
    }

    @Bean
    SpringSecurityPasswordValidationCallbackHandler soapPasswordCallback(
            UserDetailsService soapUsers) {
        var handler = new SpringSecurityPasswordValidationCallbackHandler();
        handler.setUserDetailsService(soapUsers);
        return handler;
    }

    @Bean
    ReplayCache soapReplayCache() {
        return new MemoryReplayCache();
    }

    @Bean
    Wss4jSecurityInterceptor wsSecurityInterceptor(
            SpringSecurityPasswordValidationCallbackHandler soapPasswordCallback,
            ReplayCache soapReplayCache) {
        var interceptor = new Wss4jSecurityInterceptor();
        // Action order must be compatible with the order emitted by the client.
        interceptor.setValidationActions("Timestamp UsernameToken");
        interceptor.setValidationCallbackHandler(soapPasswordCallback);
        interceptor.setTimestampStrict(true);
        interceptor.setValidationTimeToLive(300);
        interceptor.setFutureTimeToLive(60);
        interceptor.setValidationReplayCache(soapReplayCache);
        interceptor.setSecureResponse(false); // Lab: responses travel over HTTPS.
        return interceptor;
    }

    @Bean
    SecurityFilterChain httpSecurity(HttpSecurity http) throws Exception {
        return http
            .csrf(csrf -> csrf.ignoringRequestMatchers("/ws/**"))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/ws/**").permitAll()
                .anyRequest().denyAll())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .httpBasic(basic -> basic.disable())
            .formLogin(form -> form.disable())
            .build();
    }
}
~~~

Register the interceptor across all SOAP endpoints in the application. This configuration lives in a separate class so Spring initializes beans in the proper dependency order:

~~~java
package com.example.orders;

import java.util.List;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.config.annotation.EnableWs;
import org.springframework.ws.config.annotation.WsConfigurer;
import org.springframework.ws.server.EndpointInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

@Configuration
@EnableWs
public class SoapEndpointConfiguration implements WsConfigurer {
    private final Wss4jSecurityInterceptor wsSecurity;

    public SoapEndpointConfiguration(Wss4jSecurityInterceptor wsSecurity) {
        this.wsSecurity = wsSecurity;
    }

    @Override
    public void addInterceptors(List<EndpointInterceptor> interceptors) {
        interceptors.add(wsSecurity);
    }
}
~~~

**Why must the authentication and authorization layers be bridged?** If you use `SimplePasswordValidationCallbackHandler` only to verify passwords without populating `SecurityContextHolder`, `@PreAuthorize` may not see a valid `Authentication`. The Spring Security-backed callback above bridges exactly that gap. Spring Security also requires `@EnableMethodSecurity` to activate annotation checks on service beans.

**Important limitation of the lab code:** WS-Security `PasswordDigest` requires the verifier to have a compatible secret to compute and compare the digest. The `InMemoryUserDetailsManager` example above holds secrets directly in usable form in memory; do not apply it as-is as a production password storage solution alongside BCrypt/Argon2. In real integrations, consider X.509 signature authentication, mTLS paired with identity mapping, or an authentication mechanism designed for hashed credential stores and enterprise security policies. Never simply prefix a secret with `{bcrypt}` and assume UsernameToken PasswordDigest will work with it.

`MemoryReplayCache` detects previously seen nonces **within a single JVM**. When deploying multiple instances, use a shared/synchronized replay cache across instances or an equivalent replay-prevention mechanism; checking timestamps alone is not enough. Hosts must synchronize clocks and pick a sufficiently tight time window.

## 4. Enforcing Authorization Inside the Business Service

The endpoint's sole job is receiving and returning XML. Approval authorization belongs in the service so that other callers (such as internal jobs or other endpoints) obey the same policy. `@PreAuthorize` checks permissions **before the method body executes**.

~~~java
package com.example.orders;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderApprovalService {
    // Lab stub data; production uses a repository and transactions.
    private final Map<String, String> stateById =
        new ConcurrentHashMap<>(Map.of("ORD-1001", "PENDING"));

    @PreAuthorize("hasAuthority('ORDER_APPROVE')")
    public String approveOrder(String orderId) {
        return stateById.compute(orderId, (id, previous) -> {
            if (previous == null) {
                throw new IllegalArgumentException("Order does not exist");
            }
            if (!"PENDING".equals(previous)) {
                throw new IllegalStateException("Order already processed");
            }
            return "APPROVED";
        });
    }
}
~~~

~~~java
package com.example.orders;

import com.example.orders.contract.ApproveOrderRequest;
import com.example.orders.contract.ApproveOrderResponse;
import org.springframework.ws.server.endpoint.annotation.Endpoint;
import org.springframework.ws.server.endpoint.annotation.PayloadRoot;
import org.springframework.ws.server.endpoint.annotation.RequestPayload;
import org.springframework.ws.server.endpoint.annotation.ResponsePayload;

@Endpoint
public class OrderEndpoint {
    private static final String NS = "urn:demo:orders:v1";
    private final OrderApprovalService service;

    public OrderEndpoint(OrderApprovalService service) {
        this.service = service;
    }

    @PayloadRoot(namespace = NS, localPart = "ApproveOrderRequest")
    @ResponsePayload
    public ApproveOrderResponse approve(@RequestPayload ApproveOrderRequest request) {
        String newStatus = service.approveOrder(request.getOrderId());
        var response = new ApproveOrderResponse();
        response.setOrderId(request.getOrderId());
        response.setStatus(newStatus);
        return response;
    }
}
~~~

Invoke the service **through the Spring-injected bean** as shown above. If one method inside `OrderApprovalService` calls another `@PreAuthorize` method on `this` directly (self-invocation), the Spring AOP proxy may not enforce the check on that internal call. In a real application, also enforce data scope (tenant/owner), order state, and atomicity via transactions, locks, or optimistic locking. The `ORDER_APPROVE` authority is a prerequisite, not a substitute for domain rules.

## 5. SOAP Request with WS-Security

The message below is **structurally illustrative**. Timestamps, nonces, and digests must be generated by the client at send time; the placeholder values below are not live credentials.

~~~xml
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd"
    xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"
    xmlns:ord="urn:demo:orders:v1">
  <soapenv:Header>
    <wsse:Security soapenv:mustUnderstand="1">
      <wsu:Timestamp wsu:Id="TS-1">
        <wsu:Created>2026-11-27T04:07:00Z</wsu:Created>
        <wsu:Expires>2026-11-27T04:12:00Z</wsu:Expires>
      </wsu:Timestamp>
      <wsse:UsernameToken wsu:Id="UT-1">
        <wsse:Username>soap-approver</wsse:Username>
        <wsse:Password Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordDigest">BASE64_DIGEST</wsse:Password>
        <wsse:Nonce EncodingType="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary">BASE64_NONCE</wsse:Nonce>
        <wsu:Created>2026-11-27T04:07:00Z</wsu:Created>
      </wsse:UsernameToken>
    </wsse:Security>
  </soapenv:Header>
  <soapenv:Body>
    <ord:ApproveOrderRequest>
      <ord:orderId>ORD-1001</ord:orderId>
    </ord:ApproveOrderRequest>
  </soapenv:Body>
</soapenv:Envelope>
~~~

With `PasswordDigest` UsernameToken, the digest is computed from the decoded nonce, creation timestamp, and secret per the UsernameToken profile. Combining nonce + timestamp with a replay cache mitigates replay risks; **PasswordDigest does not sign or protect the integrity of the SOAP Body**. An attacker able to tamper with payloads in transit remains a threat unless HTTPS or XML message signing is used.

On a Spring-WS client, `Wss4jSecurityInterceptor` can also attach UsernameToken and Timestamp automatically:

~~~java
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.client.support.interceptor.ClientInterceptor;
import org.springframework.ws.soap.security.wss4j2.Wss4jSecurityInterceptor;

// Create a dedicated client interceptor; never reuse the server validation bean.
var clientSecurity = new Wss4jSecurityInterceptor();
clientSecurity.setSecurementActions("Timestamp UsernameToken");
clientSecurity.setSecurementUsername("soap-approver");
clientSecurity.setSecurementPassword(System.getenv("WS_APPROVER_SECRET"));
clientSecurity.setSecurementPasswordType("PasswordDigest");
clientSecurity.setValidateResponse(false);

// Assume template is configured with a JAXB marshaller/unmarshaller.
WebServiceTemplate template = new WebServiceTemplate();
template.setInterceptors(new ClientInterceptor[] { clientSecurity });
// template.setMarshaller(marshaller);
// template.setUnmarshaller(marshaller);
// template.marshalSendAndReceive("https://host.example/ws", request);
~~~

The `Timestamp UsernameToken` order must align with `validationActions` on the server; Spring-WS can enforce security header order. `setValidateResponse(false)` is appropriate only in a lab setup where the server does not sign responses and transport already uses HTTPS. If the partner requires WS-Security Signature/Encryption on responses, configure response validation and verification on the client as well.

## 6. Distinguishing Authentication, Authorization, and Business Errors

A request missing the `wsse:Security` header, having a wrong password, an expired timestamp, or a replayed nonce must be rejected by WSS4J **before the endpoint calls the service**. A request with a valid UsernameToken lacking `ORDER_APPROVE` is blocked by `@PreAuthorize`. By default, authorization exceptions raised inside the service flow through the SOAP exception-handling chain; map them explicitly to a stable SOAP Fault.

~~~java
package com.example.orders;

import java.util.Properties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ws.soap.server.endpoint.SoapFaultMappingExceptionResolver;

@Configuration
public class SoapFaultConfiguration {
    @Bean
    SoapFaultMappingExceptionResolver soapFaultResolver() {
        var resolver = new SoapFaultMappingExceptionResolver();
        var mappings = new Properties();
        mappings.setProperty(
            "org.springframework.security.access.AccessDeniedException",
            "CLIENT,Operation is not permitted");
        resolver.setExceptionMappings(mappings);
        resolver.setOrder(1);
        return resolver;
    }
}
~~~

In SOAP 1.1, an authorization denial response looks like:

~~~xml
<soap:Fault xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <faultcode>soap:Client</faultcode>
    <faultstring>Operation is not permitted</faultstring>
</soap:Fault>
~~~

Fault code names differ in SOAP 1.2 (for example `Sender`). **A SOAP Fault is not equivalent to HTTP 403**: many SOAP 1.1 services return HTTP 500 with a Fault per SOAP/WS-I conventions. Clients must inspect the Fault inside the Envelope rather than relying solely on HTTP status codes. Never include stack traces, passwords, token contents, or sensitive authorization details in `faultstring`. Domain errors such as "already approved" should also map to consistent contract-defined business faults rather than leaking raw Java exceptions.

## 7. Required Test Suite

Configure both valid credential pairs in the lab environment (via environment variables) and send live SOAP requests to `/ws` using Spring-WS `WebServiceTemplate`, SoapUI, or a compatible SOAP client. Each case should start with an order in `PENDING` state, checking state afterward to confirm rejected commands **produce no side effects**.

| Scenario | Expected Outcome | What to Verify |
| --- | --- | --- |
| `soap-approver`, valid token and timestamp | `ApproveOrderResponse` returns `APPROVED` | Approval runs exactly once |
| Missing `wsse:Security` | SOAP Fault from WS-Security layer | Service body never entered |
| Wrong password/digest or unknown username | Authentication SOAP Fault | Order state unchanged |
| Expired or out-of-window timestamp | Authentication SOAP Fault | Time window is enforced |
| Replaying an already accepted UsernameToken nonce | Replay-protection SOAP Fault | Cache operates across the deployment scope |
| `soap-reader` with valid token | Authorization SOAP Fault | `@PreAuthorize` actually ran |
| `soap-approver` approving an already APPROVED order | Business fault | Not approved a second time |
| Body with wrong namespace or invalid XSD | Matching routing/validation error | Business logic not executed |

Hint for testing method security (without sending SOAP): invoke the **Spring-managed bean** directly while placing an `Authentication` with and without `ORDER_APPROVE` in `SecurityContextHolder`. Missing authority must raise `AccessDeniedException`. That test verifies only service-layer authorization; WS-Security tests must pass through the interceptor and SOAP envelope to verify the entire pipeline.

Deeper verification exercise: temporarily omit `@EnableMethodSecurity` or misregister the interceptor on a test branch to observe how annotations or passwords alone can leave security gaps. Restore the standard configuration immediately after testing.

## 8. Hardening for Enterprise Integration

- **Authentication and identity:** issue separate accounts per partner, follow least privilege, and disable accounts immediately upon revocation; never share `ORDER_APPROVE` across all partners. When using X.509, validate certificate chains, validity windows, algorithms, and revocation policies, and map certificates to identities/authorities in Spring Security.
- **Secrets and transport:** enforce HTTPS/TLS; fetch secrets from a secret manager with rotation and access auditing; avoid logging SOAP Headers containing tokens. UsernameToken PasswordDigest **does not replace** TLS or XML Signatures. When end-to-end tamper resistance across intermediaries is needed, apply XML Signature to the SOAP Body and relevant Header parts and verify what was actually signed.
- **Replay and reliability:** validate Timestamps, Nonces, and replay caches; across multi-node clusters use a consistent shared replay cache; synchronize clocks; and enforce rate limits along with XML size, depth, and payload bounds. Prevent parsers from fetching DTDs/external entities from untrusted sources.
- **Authorization:** separate `Authentication` (who) from `GrantedAuthority` (what is allowed), and verify tenant/ownership and business state in the service/repository. Production approval flows require database transactions and idempotency keys to avoid duplicate processing when clients retry lost responses.
- **Interoperability:** align SOAP 1.1/1.2, namespaces, actions, WS-Security ordering, Timestamp requirements, certificates, and WS-SecurityPolicy/WSDL with partners. Test with at least one non-Java client tool to catch canonicalization, signature, and fault representation differences.
- **Observability:** record audit logs with `correlationId`, authenticated principal, operation name, order ID, and outcome, while completely redacting passwords, digests, nonces, and private keys. Separate authentication, authorization, contract, and business failures in metrics.

**Extension exercise:** migrate from `UsernameToken` to X.509 SOAP signatures for an enterprise client; validate the signature and verify the Body was signed; map a trusted subject/certificate thumbprint to an `Authentication` carrying `ORDER_APPROVE`. Keep `@PreAuthorize` on the service so that any authentication mechanism flows through the exact same authorization policy.

## Self-Assessment Questions

1. Why is a valid `UsernameToken` insufficient on its own to authorize `ApproveOrder`?
2. If `@PreAuthorize` is present on a method but `@EnableMethodSecurity` is missing, what happens?
3. Why does checking timestamps without nonces and a replay cache fail to block all replay attacks?
4. If the service runs three nodes behind a load balancer, what must change in the replay-protection mechanism?
5. When is mTLS enough for an integration, and when should XML/WS-Security signatures be added?
6. If the same order is approved concurrently twice, does authorization solve that race condition? What additional mechanism is required?

### Reference Documentation

- [Spring Web Services Reference — Securing Your Web Services](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/)
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring-WS `Wss4jSecurityInterceptor` Javadoc](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/soap/security/wss4j2/Wss4jSecurityInterceptor.html)
- [Apache WSS4J User Guide — replay cache, UsernameToken, and signatures](https://ws.apache.org/wss4j/user_guide.html)
