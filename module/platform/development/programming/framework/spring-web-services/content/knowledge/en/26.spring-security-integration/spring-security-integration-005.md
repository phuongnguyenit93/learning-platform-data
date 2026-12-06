# Verifying Authentication, SecurityContext, and Identity Propagation

> **Chapter:** Spring Security Integration  
> **Module:** SPRING_WEB_SERVICES — **contract-first** SOAP service development with Spring Web Services (Spring-WS): designing XSD/WSDL, JAXB/OXM mapping, building endpoints and SOAP clients, handling SOAP Faults, interceptors, XML security, WS-Security, and certificates, along with enterprise interoperability testing.

## 1. The Problem: Once Authenticated, Does the Identity Actually Reach Business Logic?

A SOAP integration system can successfully verify an mTLS certificate, a UsernameToken, or a WS-Security signature, yet still suffer a security flaw if **the verified identity fails to reach the authorization check**. For example, a SOAP endpoint invokes an order-cancellation service, but `SecurityContextHolder` lacks an `Authentication`, holds an identity left over from an earlier request via thread reuse, or carries an identity self-declared by the client inside a SOAP Header.

The topic of this lesson is not just "how to log in with Spring Security," but **verifying the entire identity propagation path**:

~~~text
Authenticated identity source
    → Actual validation / authentication
    → Trustworthy Authentication object
    → SecurityContext for the right request and window
    → Method security and business authorization
    → Proper cleanup / propagation across thread boundaries
~~~

If any link breaks, two classes of failures arise: valid requests get denied due to lost context; or worse, invalid requests execute under a **wrong or leftover** identity.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish `Authentication`, `principal`, `credentials`, `authorities`, and `SecurityContext` in Spring Security.
2. Identify when HTTP/mTLS authentication **flows automatically** into `SecurityContextHolder` via the security filter chain, and when WS-Security/WSS4J **does not do so automatically**.
3. Explain how to bind a verified certificate/UsernameToken identity to a partner, tenant, operation, and resource.
4. Design a mechanism that constructs `Authentication` solely from **trusted verification evidence**, never from arbitrary SOAP Body/Header elements.
5. Keep `SecurityContext` properly scoped and clean it up upon request completion, including on errors or thread-pool reuse.
6. Handle identity propagation across `@Async`, executors, and messaging/outbox boundaries without privilege leakage.
7. Distinguish **authentication** from **authorization**, configuring `@EnableMethodSecurity`/`@PreAuthorize` to enforce permissions at the service layer.
8. Test from SOAP/HTTP ingress through business side effects using positive and negative tests, rather than merely checking `isAuthenticated()`.
9. Recognize the limitations of `@WithMockUser` and `MockWebServiceClient` when proving real SOAP signatures/mTLS.
10. Diagnose "null SecurityContext," "anonymous despite signed SOAP," and "request A's identity leaking into request B."

**Core message:** `SecurityContextHolder` is a **context holder**, not a WS-Security authentication engine. It is trustworthy only when creating, setting, using, propagating, and clearing `Authentication` has been verified across every entry path.

## 2. Map of Security Layers in a Spring SOAP Application

A SOAP request can carry multiple "identities" across different layers:

~~~mermaid
flowchart TB
    C["SOAP client"]
    T["HTTPS / mTLS peer"]
    F["Spring Security servlet filter chain"]
    M["Spring-WS MessageDispatcherServlet"]
    W["WSS4J inbound token/signature verification"]
    B["Trusted identity bridge / policy"]
    SC["SecurityContextHolder"]
    E["@Endpoint"]
    S["@PreAuthorize Service"]
    C --> T --> F --> M --> W --> B --> SC
    SC --> E --> S
    S --> D["Database / event / business outcome"]
~~~

This is a **responsibility model**, not a fixed ordering guarantee across every Spring-WS release. In a servlet stack, the Spring Security filter chain typically wraps the Spring-WS servlet. However, WSS4J at the SOAP layer executes after HTTP filters; if WS-Security identity is required for business-layer authorization, an explicit bridge must be designed.

### 2.1. Four Control Systems With Distinct Purposes

| Layer | What Does It Verify? | What Does It Not Guarantee Automatically? |
|---|---|---|
| HTTPS/mTLS | Encrypted channel, server cert; optionally client cert identity | That the SOAP Body was signed or the caller owns the order |
| Spring Security HTTP | HTTP authentication/filter chain, URL-based authorization, `SecurityContext` | That WSS4J verified a Body signature unless configured |
| Spring-WS/WSS4J | WS-Security tokens, Signature/Encryption/Timestamp, required actions | That `SecurityContextHolder` holds the right principal in every setup |
| Business/method authorization | Whether principal may run operation on tenant/resource | That signatures/certificates/HTTP transport were valid initially |

**Do not equate mTLS with a WS-Security X.509 signature.** A certificate presented during the TLS handshake need not match the signer certificate in the SOAP Header. When the two identities differ, enforce a binding policy defining allowed cases (gateway signing on behalf, delegated identity) rather than picking whichever identity happens to be present.

### 2.2. Two Paths for Forming Authentication

**Path A — HTTP authentication:** Spring Security filters verify HTTP Basic, mTLS/X.509, or another configured HTTP mechanism and populate `Authentication` in `SecurityContextHolder`. When the Spring-WS endpoint runs **on that same servlet request thread**, it normally sees that context.

**Path B — SOAP message authentication:** WSS4J processes UsernameTokens/signatures/Timestamps; a verification result at the SOAP layer **does not automatically become a Spring Security `Authentication` in `SecurityContextHolder`**. You must use a version-supported integration or a trusted adapter converting the verified result into a Spring Security principal.

You cannot fix Path B merely by adding `@EnableWebSecurity` or `@EnableMethodSecurity` and expecting WSS4J to populate the context automatically. Conversely, adding a WSS4J interceptor alone does not automatically inform `@PreAuthorize` of the signer's authorities.

## 3. What Is Authentication: Distinguishing Identity, Proof, and Permissions

Spring Security uses `org.springframework.security.core.Authentication` as its abstraction for either an authentication request or an authenticated identity.

### 3.1. Properties to Understand

| API | Meaning | Caution |
|---|---|---|
| `getPrincipal()` | Subject/principal representation; may be a String, `UserDetails`, or custom object | Not automatically a trusted partner ID or tenant |
| `getCredentials()` | Proof such as password/token; often erased after authentication | Never log or use in business logic |
| `getAuthorities()` | Authorities granted by authentication/trust mapping | Never take directly from SOAP input |
| `isAuthenticated()` | Status flag on the implementation | **Does not prove** signatures/credentials were verified |
| `getDetails()` | Arbitrary authentication-mechanism metadata | Grants no permissions or integrity guarantees |
| `getName()` | Subject name per implementation | Does not replace tenant/resource checks |

`Authentication` can represent an **unauthenticated request** prior to validation. Some implementations expose constructors/factories that mark an instance authenticated whenever the caller passes authorities. Therefore, the layer constructing `Authentication` must sit **behind a trusted verifier**, never letting raw-SOAP-input code create authenticated tokens directly.

### 3.2. AnonymousAuthenticationToken Is a Common Trap

In certain Spring Security setups, when no user authenticated, the framework creates an `AnonymousAuthenticationToken`. Note:

- `AnonymousAuthenticationToken#isAuthenticated()` can return `true` per class semantics.
- That **does not prove the caller logged in** or met WS-Security requirements.
- `AuthenticationTrustResolver`, Spring Security's `isAuthenticated()` authorization expression, and modern policies distinguish anonymous tokens; never write security checks using only `auth != null && auth.isAuthenticated()`.

**Counter-example:**

~~~java
Authentication auth =
        SecurityContextHolder.getContext().getAuthentication();

if (auth != null && auth.isAuthenticated()) {
    // WRONG if this is the sole gate; an anonymous token can
    // be marked authenticated at the Authentication level.
    orderService.cancelOrder();
}
~~~

Better approach: configure Spring Security authorization per profile, combine trust resolvers/authorities, principal-to-tenant mapping, and mandatory WS-Security verification. For operations with side effects, method-level authorization should check specific permissions rather than merely "an authentication exists."

### 3.3. Authentication Does Not Replace Business Authorization

Suppose the signer was verified as partner `PARTNER_A`. That alone is not enough to:

- Load `PARTNER_B`'s orders.
- Cancel an order belonging to another tenant.
- Point `ReplyTo` to another partner's callback URL.
- Sign on behalf of or read another user's documents.

An authorization decision requires:

~~~text
Verified identity
+ Partner / tenant mapping from a trusted registry
+ Required SOAP security policy pass
+ Operation authority
+ Ownership/resource policy
+ Request context and business state
= Authorized operation
~~~

Never read `tenantId` from the SOAP Body and treat it as principal/role without checking the signer's tenant assignments. An otherwise valid caller can still submit an `orderId` they do not own.

## 4. SecurityContextHolder: Storage and Lifecycle Boundaries

`org.springframework.security.core.context.SecurityContextHolder` provides access to the current `SecurityContext`. In thread-based servlet apps, the default `SecurityContextHolderStrategy` uses `ThreadLocal`.

### 4.1. Reading Context in a Service

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

public final class SecurityInspector {

    public static Authentication current() {
        return SecurityContextHolder.getContext()
                .getAuthentication();
    }
}
~~~

This code only **reads** the context; it performs no authentication. `Authentication` may be null, anonymous, or lack required permissions. In production, prefer method security and typed principals where appropriate rather than scattering `SecurityContextHolder.getContext()` calls throughout business logic.

### 4.2. Never Mutate a Shared Context Directly

When establishing a new context:

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

SecurityContext next =
        SecurityContextHolder.createEmptyContext();
next.setAuthentication(authenticatedFromTrustedSource);
SecurityContextHolder.setContext(next);
~~~

`authenticatedFromTrustedSource` is assumed to be **created after trusted verification**, not constructed from raw XML input. Creating a fresh `SecurityContext` avoids mutating an existing context instance that might be shared across persistence/session mechanisms.

**Never** do:

~~~java
// Risky when the context instance may be shared or propagated elsewhere.
SecurityContextHolder.getContext()
        .setAuthentication(untrustedAuthentication);
~~~

especially if the token was built from a caller-supplied `Username`/`Role` or mutates an earlier HTTP authentication context.

### 4.3. ThreadLocal Does Not Cross Arbitrary Threads Automatically

~~~mermaid
sequenceDiagram
    participant F as Spring Security Filter
    participant T as HTTP request thread
    participant X as Async executor thread
    F->>T: Establish request SecurityContext
    T->>T: Invoke SOAP endpoint
    T->>X: Submit task
    Note over X: Default ThreadLocal does not follow the task
    X-->>T: Result or completion
    T->>F: Request completes
    F->>F: Context cleanup per filter lifecycle
~~~

If code invokes `CompletableFuture.supplyAsync(...)` or `@Async` without explicit context propagation, the worker thread may **have no identity**. Using a global static field or `MODE_INHERITABLETHREADLOCAL` with a thread pool can cause **stale identities to linger** or leak beyond their intended scope.

### 4.4. Setting a New Context Requires Cleanup

Code that sets a context without restoring/clearing it inside `finally` can leave a reused worker thread carrying the previous request's identity:

~~~java
// COUNTER-EXAMPLE:
SecurityContextHolder.setContext(contextForPartnerA);
performBusiness();
// Missing finally restore / clearContext.
~~~

Pattern for a **synchronous, clearly bounded scope**:

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import java.util.function.Supplier;

public final class ScopedSecurityContext {

    private ScopedSecurityContext() {}

    public static <T> T callAs(
            Authentication trustedAuthentication,
            Supplier<T> action) {

        if (trustedAuthentication == null) {
            throw new SecurityException(
                    "Trusted authentication is required");
        }

        SecurityContext previous =
                SecurityContextHolder.getContext();

        SecurityContext replacement =
                SecurityContextHolder.createEmptyContext();
        replacement.setAuthentication(trustedAuthentication);

        try {
            SecurityContextHolder.setContext(replacement);
            return action.get();
        } finally {
            SecurityContextHolder.setContext(previous);
        }
    }
}
~~~

This is a **context-lifecycle helper**, not a verifier. Only trusted adapter code running after authentication should call it with a trusted `Authentication`. It restores the previous context rather than unconditionally calling `clearContext()` because an enclosing HTTP authentication may already exist for the request. If a scope starts on a background worker with no prior context, restoring an empty context must still be governed by executor lifecycle cleanup.

**Warning:** if `action` launches asynchronous work and returns immediately, the context inside that background task **is not protected** by this helper. Use explicit propagation or separate jobs with their own identity and authorization.

## 5. Identity Sources: HTTP, mTLS, WS-Security, and Gateways

### 5.1. Identity Path From HTTP Filters

In a Spring Boot servlet app, the Spring Security filter chain normally runs **before** `MessageDispatcherServlet`. When HTTP authentication is configured:

~~~text
POST /ws/orders
    → SecurityFilterChain
    → AuthenticationManager / provider
    → SecurityContext for servlet request
    → MessageDispatcherServlet
    → Spring-WS EndpointMapping / Endpoint
    → Method security / business
~~~

This is a high-level view; newer Spring Security releases use `SecurityContextHolderFilter`, repositories, and specific authentication filters. Do not assume the context persists in an HTTP session when the app uses stateless mode. **mTLS client certificate data** can be verified at the HTTP layer and mapped to a principal when configured with a real filter/config, yet merely requiring client certs on the web server does not automatically construct a Spring Security `Authentication`.

### 5.2. Identity Path From WSS4J

~~~text
SOAP Envelope
    → Spring-WS message factory
    → WSS4J validates token/signature/timestamp
    → Verified signer / token identity from trusted result
    → Application-approved partner/tenant/authorities mapping
    → Spring Security Authentication (trusted bridge)
    → SecurityContext for bounded business invocation
    → Method security + business
~~~

Merely having `wsse:Security` present does not create an `Authentication`. You must verify that mandatory actions like Signature, UsernameToken, and Timestamp actually succeeded, the signer certificate is trusted, signed parts cover the right Body, and token/replay policies hold. A library can confirm a cryptographically valid signature while the signer **lacks permission** to invoke the operation.

### 5.3. When Both HTTP and SOAP Carry Identities

Suppose TLS terminates at a gateway authenticated as `GATEWAY_1`, while `wsse:Signature` represents `PARTNER_A`. You cannot automatically dismiss mismatched names as an attack, because this may be an intentional delegation model. Nor can you let a gateway or client swap principals without policy.

Define an explicit binding policy:

| Aspect | Decision Required |
|---|---|
| HTTP identity | Gateway/service principal or direct client certificate? |
| SOAP identity | Signer of Body/required Headers, UsernameToken subject? |
| Identity authority | Who vouches for the business principal? |
| Delegation | Which gateways may act on behalf of which partners/tenants? |
| Mismatch | When to reject vs. when delegation is permitted? |
| Audit | Log both transport principal and business principal **after verification**, never secrets |
| Authorization | Which principal governs ownership/resource checks? |
| Revocation | How do certificate/partner entitlement changes affect sessions/callbacks? |

HTTP header `X-Partner-Id` or SOAP header `<PartnerId>` **is not authentication proof by itself**, unless carried within a mechanism that is protected, verified, and mapped per policy.

### 5.4. Do Not Assume HTTPS Protects the Whole Message Across Intermediaries

TLS protects individual connections and may terminate at a proxy. WS-Security can provide message-level integrity/confidentiality across intermediaries per policy, so a multi-hop system must distinguish **who the trusted transport peer is** from **who the signed message author is**. Spring Security's `Authentication` must represent the **deliberately chosen** identity, not whichever XML field is easiest to grab.

## 6. Configuring SecurityFilterChain for HTTP SOAP Ingress

In servlet apps, the Spring Security filter chain usually handles HTTP authentication **before** `MessageDispatcherServlet`. Example when the contract mandates both mTLS and WS-Security:

~~~java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
@EnableMethodSecurity
public class SoapHttpSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain soapHttpChain(HttpSecurity http)
            throws Exception {

        http.securityMatcher("/ws/**")
            .authorizeHttpRequests(auth ->
                    auth.anyRequest().authenticated())
            .x509(Customizer.withDefaults())
            .sessionManagement(session ->
                    session.sessionCreationPolicy(
                            SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable());

        return http.build();
    }
}
~~~

This is an **HTTP configuration skeleton**, insufficient on its own for production mTLS. You still need:

- HTTPS with client certificates required at the container/TLS termination point.
- Trust chains, certificate revocation policies (if mandated), and TLS SAN/hostname checks.
- An X.509 authentication provider/`UserDetailsService` mapping the verified certificate subject/identity to **server-managed** principals/authorities.
- `securityMatcher("/ws/**")` covering **all real SOAP URLs**, plus safe chains for other routes.
- CSRF disabled strictly on **stateless/machine-to-machine SOAP** paths after analyzing clients/auth models; never disable CSRF for cookie/session web UIs.
- A separate WSS4J interceptor when the SOAP message still requires signatures/Timestamps/UsernameTokens.

`@EnableMethodSecurity` turns on method authorization; it does not verify SOAP signatures or grant authorities. `SessionCreationPolicy.STATELESS` does not mean requests magically receive an `Authentication`, nor does it replace `ThreadLocal` cleanup.

### 6.1. If Using Only WS-Security Without HTTP Authentication

For SOAP services where **only** WSS4J authenticates incoming messages, `anyRequest().authenticated()` in the HTTP filter chain will block requests **before WSS4J runs**. In that setup, HTTP ingress must allow requests to reach the SOAP verifier, while **every protected business operation must still fail closed** on missing/invalid security policies.

An HTTP `permitAll` rule on SOAP ingress **does not secure the service itself**. Apply it only when tests prove that:

1. Every protected operation passes through the mandatory WSS4J gate.
2. Requests missing `wsse:Security` or carrying invalid signatures, expired tokens, or wrong signers are rejected.
3. No `EndpointMapping`, URL alias, or alternate transport bypass exists.
4. Business services still enforce authorization and ownership.
5. HTTP/TLS/gateways enforce limits, XXE protections, and egress rules.

Designs switching between mTLS-only, WS-Security-only, and combined modes need a clear policy matrix. Never "fix HTTP 401" by stripping security filters or disabling WSS4J.

### 6.2. An HTTP Route Is Not a SOAP Operation

Two POSTs to `/ws/orders` can carry `GetOrder` and `CancelOrder`. The HTTP `SecurityFilterChain` matches on URL/HTTP context, whereas `EndpointMapping` selects SOAP handlers by `PayloadRoot`, `SOAPAction`, or WS-Addressing (depending on configuration). Protection therefore still requires:

- Per-operation WS-Security required actions and signed coverage.
- Distinct business authorities such as `ORDER_READ`/`ORDER_WRITE`.
- Resource-level authorization: holding `ORDER_WRITE` still does not permit canceling another tenant's order.

Never treat a caller-supplied `SOAPAction` or element name as justification to skip authentication.

## 7. Bridging Verified WS-Security Results Into Authentication

### 7.1. Bridge Inputs Must Have Trusted Provenance

Suppose WSS4J has verified everything: Signature/Timestamp or UsernameToken, signed references protecting the **exact SOAP Body**, trusted signer/keys, and valid time/replay checks. Only the integration layer **running after verification** may construct the identity object.

~~~java
package com.example.orders.security;

// Internal representation of a verification result, NOT a JAXB DTO.
public record VerifiedSoapIdentity(
        String verifiedSignerId,
        String partnerId,
        String tenantId) {
}
~~~

A public `record` does not prevent spoofing on its own: other code could instantiate it. Production code should restrict constructors/factories/module visibility so only the **trusted WSS4J integration** can issue it; never deserialize `VerifiedSoapIdentity` directly from the SOAP Body/Header. Verification results must bind the signer identity against an authoritative partner/tenant registry.

### 7.2. AuthenticationManager and PreAuthenticatedAuthenticationToken

Once a trusted identity is available, Spring Security offers `PreAuthenticatedAuthenticationToken` to represent credentials already verified by another layer, mapping them to a principal/authorities via a trusted provider:

~~~java
package com.example.orders.security;

import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.authentication.preauth.PreAuthenticatedAuthenticationToken;

public final class VerifiedSoapAuthenticationAdapter {
    private final AuthenticationManager authenticationManager;

    public VerifiedSoapAuthenticationAdapter(
            AuthenticationManager authenticationManager) {
        this.authenticationManager = authenticationManager;
    }

    public Authentication authenticateVerified(
            VerifiedSoapIdentity trustedIdentity) {
        if (trustedIdentity == null) {
            throw new SecurityException(
                    "Verified SOAP identity required");
        }

        // Two-arg token is not yet marked authenticated.
        var request = new PreAuthenticatedAuthenticationToken(
                trustedIdentity, null);

        Authentication authenticated =
                authenticationManager.authenticate(request);

        if (authenticated == null
                || !authenticated.isAuthenticated()) {
            throw new SecurityException(
                    "SOAP authentication failed");
        }

        return authenticated;
    }
}
~~~

This is a **bridge pattern**, not a cryptographic verifier. `AuthenticationManager` must use a provider handling `PreAuthenticatedAuthenticationToken`, validating signer/partner/tenant bindings and granting authorities from the server's registry. Attackers **must have no way** to turn arbitrary input into a `VerifiedSoapIdentity` accepted by this adapter.

### 7.3. Example Pre-Auth Provider Mapping

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.web.authentication.preauth.PreAuthenticatedAuthenticationProvider;

@Configuration
class SoapPreAuthConfig {

    @Bean
    AuthenticationManager soapAuthenticationManager(
            PartnerUserDirectory partnerUserDirectory) {
        var provider = new PreAuthenticatedAuthenticationProvider();

        provider.setPreAuthenticatedUserDetailsService(token -> {
            if (!(token.getPrincipal()
                    instanceof VerifiedSoapIdentity identity)) {
                throw new IllegalArgumentException(
                        "Trusted SOAP identity required");
            }

            return partnerUserDirectory.loadUserForVerifiedSigner(
                    identity.verifiedSignerId(),
                    identity.partnerId(),
                    identity.tenantId());
        });

        return new ProviderManager(List.of(provider));
    }
}
~~~

`PartnerUserDirectory` is an **application-implemented interface** returning `UserDetails` after checking trusted signer, active partner status, tenant assignments, and certificate/key revocation/entitlements. This snippet does not extract the WSS4J result itself; that wiring depends on your **Spring-WS/WSS4J version, token type, and actual security profile**.

When multiple `AuthenticationManager` beans exist, use qualifiers so the HTTP manager and SOAP pre-auth manager are never confused. Never let the provider accept `Username`/`Role`/`tenantId` straight from the Body without mapping.

### 7.4. Establishing Context for a Bounded Business Invocation

Once WSS4J verification completes:

~~~java
Authentication authenticated =
        soapAuthenticationAdapter.authenticateVerified(
                trustedIdentityFromWss4jResult);

SubmitOrderResponse response =
        ScopedSecurityContext.callAs(
                authenticated,
                () -> orderService.submitOrder(request));
~~~

`trustedIdentityFromWss4jResult` must be evidence created by the trusted adapter. `orderService` is a separate Spring bean wrapped in a method-security proxy. `ScopedSecurityContext` from section 4 protects only the **synchronous scope**, restoring the previous context in `finally`; it does not propagate into `@Async` tasks or queues.

### 7.5. When Built-In Spring-WS/Spring Security Integration Exists

Some Spring-WS/WSS4J setups provide built-in callback handlers supporting Spring Security. Avoid building a duplicate bridge when the integration already handles it. Instead, verify that:

- `Authentication` is created **after credential/signature verification**.
- Authorities come from the registry, not self-declared SOAP claims.
- Thread/request cleanup works properly without leaking to the next HTTP request.
- Missing Security Headers and failed signatures block the business service.
- The context seen by the endpoint and service belongs to **the same verified sender**.

Never assume the context is correct simply from a class name containing "Security"; verify behavior end-to-end.

## 8. Method Security and Business Authorization

### 8.1. Enabling Spring Security Method Authorization

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfig {
}
~~~

`@EnableMethodSecurity` operates via Spring AOP proxies. When a method is invoked through a Spring-managed bean, `@PreAuthorize` checks the active `Authentication`. **Self-invocation** (`this.securedMethod(...)`) and calls bypassing the proxy skip advice; test the real dependency wiring.

### 8.2. Operation and Resource Permissions

~~~java
package com.example.orders.service;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final OrderRepository orders;

    public OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @PreAuthorize(
        "hasAuthority('ORDER_WRITE') " +
        "and @orderAccess.canWrite(authentication, #orderId)")
    public SubmitOrderResponse submitOrder(
            @P("orderId") String orderId,
            SubmitOrderRequest request) {

        // Re-check ownership/state inside the transaction if
        // the business operation has side effects and race risks.
        return orders.submit(orderId, request);
    }
}
~~~

`OrderRepository`, `SubmitOrderRequest`, and `SubmitOrderResponse` are **assumed application classes**. `@P("orderId")` ensures SpEL resolves parameters reliably even without compiler parameter-name metadata.

Authorization bean:

~~~java
package com.example.orders.service;

import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

@Component("orderAccess")
public class OrderAccess {

    private final PartnerOrderPolicyRegistry policy;

    public OrderAccess(PartnerOrderPolicyRegistry policy) {
        this.policy = policy;
    }

    public boolean canWrite(
            Authentication authentication, String orderId) {
        if (authentication == null || orderId == null) {
            return false;
        }

        return policy.isOrderWritableBy(
                authentication.getName(), orderId);
    }
}
~~~

`PartnerOrderPolicyRegistry` is an assumed component; it must consult **server-side authoritative principal/tenant-resource bindings**, rather than reading `orderId` from the SOAP request and trusting a caller-declared `tenantId` attribute.

Call after authentication:

~~~java
SubmitOrderResponse result =
    ScopedSecurityContext.callAs(authenticated, () ->
        orderService.submitOrder(request.getOrderId(), request));
~~~

**Note:** `Authentication#getName()` must resolve to a trusted principal ID. For multi-tenant principals, prefer a typed `PartnerPrincipal` and evaluate policies using partner + tenant rather than guessing the tenant from an arbitrary String. Method security does not replace transactional business-state checks (TOCTOU).

### 8.3. Which Check Belongs Where?

| Control | Appropriate Layer |
|---|---|
| HTTPS/mTLS, HTTP auth | Security filter chain / transport |
| WS-Security Signature, Timestamp | WSS4J / WS-Security |
| Mapping signer → partner/tenant/authorities | Trusted authentication adapter / provider |
| `ORDER_WRITE` authority | Spring method authorization |
| Does order belong to tenant/principal? | Authorization service / database |
| Already canceled or processed? | Business state / transaction |
| Retry / idempotency | Domain service / outbox policy |

**Never use `auth.isAuthenticated()` as the sole gate** for side-effecting operations, since anonymous authentication objects can report authenticated. Enforce authoritative principal mapping, roles/authorities, and resource policies.

## 9. SecurityContext Lifecycle: Requests, Exceptions, and Thread Reuse

### 9.1. Context Scope Must Be Clearly Defined

In a servlet stack, Spring Security creates/retrieves the context around the HTTP request and cleans it up via the filter lifecycle. Spring Security 6 uses `SecurityContextHolderFilter` and `SecurityContextRepository` with explicit persistence semantics; do not assume calling `setContext` once saves it into an HTTP session.

When a SOAP identity is bound inside the endpoint, its scope may be narrower than the HTTP request:

~~~mermaid
sequenceDiagram
    participant F as HTTP Security Filter
    participant E as Spring-WS Endpoint
    participant B as Trusted SOAP bridge
    participant S as Secured Service
    F->>E: Transport context
    E->>B: WSS4J verified signer evidence
    B->>B: AuthenticationManager maps identity
    B->>B: Save previous context, set SOAP context
    B->>S: Call @PreAuthorize method
    S-->>B: Response / exception
    B->>B: finally: restore previous context
    B-->>E: End scoped business invocation
    E-->>F: SOAP response/Fault
    F->>F: Request context cleanup
~~~

This diagram illustrates the design, **not an automatic flow** for every WSS4J integration. The bridge must execute after verification and before method security.

### 9.2. try/finally Even on Business Exceptions

~~~java
SecurityContext previous =
        SecurityContextHolder.getContext();

try {
    SecurityContext next =
            SecurityContextHolder.createEmptyContext();
    next.setAuthentication(trustedAuthentication);
    SecurityContextHolder.setContext(next);

    return securedBusinessCall.get();
} finally {
    SecurityContextHolder.setContext(previous);
}
~~~

If the service throws `AccessDeniedException`, `DataAccessException`, or a business error, the context is still restored. With nested HTTP principal + SOAP principal, **restoring `previous`** preserves the transport context; clearing unconditionally could wipe out a valid outer-layer context.

### 9.3. afterCompletion Is Not Enough for Every Failure

`EndpointInterceptor#afterCompletion` may not run for every failure occurring **before dispatch**. Check:

- Malformed XML rejected at the SOAP message factory.
- Failed WSS4J validation.
- Endpoint mapping finding no matching operation.
- Interceptor chain short-circuiting or throwing an exception.
- Business methods returning a SOAP Fault.
- Servlet async dispatch/timeouts and executor thread reuse.

Never rely solely on cleanup inside `afterCompletion`. Use a `finally` block wherever you manually set the context, and rely on the Spring Security filter lifecycle for the HTTP context.

### 9.4. Never Replace ThreadLocal With Global State

~~~java
// COUNTER-EXAMPLE: shared identity across concurrent requests.
public final class UnsafeIdentity {
    public static String currentPartner;
}
~~~

`SecurityContextHolder.MODE_GLOBAL` mixes users across threads. `MODE_INHERITABLETHREADLOCAL` is ill-suited for thread-pool reuse: threads created prior to a task can carry stale contexts. Never use static mutable fields or change the JVM-wide strategy just to patch an `Authentication == null` bug.

## 10. @Async, Executors, and Outbox: Identity Across Thread Boundaries

### 10.1. @Async Does Not Propagate ThreadLocal Automatically

~~~java
import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

public class OrderNotificationService {

    @Async("soapIdentityTaskExecutor")
    public CompletableFuture<String> notifyPartner() {
        Authentication auth =
                SecurityContextHolder.getContext()
                        .getAuthentication();

        return CompletableFuture.completedFuture(
                auth == null ? "NO_CONTEXT" : auth.getName());
    }
}
~~~

This is an illustrative snippet; the class must be a Spring-managed bean with `@EnableAsync` active. Never assume `auth` will be the original request's SOAP signer simply because the method was called from an endpoint.

### 10.2. Executor Wrapper for Short-Lived Tasks

~~~java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.AsyncTaskExecutor;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.security.task.DelegatingSecurityContextAsyncTaskExecutor;

@Configuration
@EnableAsync
public class SoapAsyncConfiguration {

    @Bean
    public AsyncTaskExecutor soapIdentityTaskExecutor() {
        ThreadPoolTaskExecutor delegate =
                new ThreadPoolTaskExecutor();
        delegate.setCorePoolSize(4);
        delegate.setMaxPoolSize(8);
        delegate.setQueueCapacity(100);
        delegate.setThreadNamePrefix("soap-identity-");
        delegate.initialize();

        return new DelegatingSecurityContextAsyncTaskExecutor(
                delegate);
    }
}
~~~

`DelegatingSecurityContextAsyncTaskExecutor` captures and applies the context at task submission and cleans it up after execution. If a task is submitted **before WSS4J verification/bridging**, it may capture the gateway identity or anonymous instead of the SOAP signer. If permissions are revoked between submission and execution, re-check policy at execution time.

**Context-propagating wrappers do not authenticate identities**, protect SOAP Signatures/MTOM/TLS, or grant permissions. For long-running tasks, never treat a captured context snapshot as permanent authorization.

### 10.3. Thread-Leak Test

A regression test should:

1. Submit a task under `PARTNER_A`'s context; assert it sees the right principal.
2. Afterward, verify the idle worker or a subsequent independent task sees no leftover context A.
3. Submit task B for `PARTNER_B` to the same pool; assert it never sees A.
4. Submit a task with no context; assert it inherits neither A nor B.
5. Force task A to throw an exception; assert cleanup still happens.
6. Run concurrent tasks to catch race conditions.

Use futures, barriers, and timeouts in tests—never rely on `Thread.sleep` as the sole guarantee.

### 10.4. Durable Outboxes Should Not Serialize Authentication Objects

~~~text
SOAP request verified
  → persist verifiedPartnerId, tenantId, operationId
  → durable outbox / message queue
  → worker authenticates its own service identity
  → reloads partner entitlement and ownership
  → reauthorizes action / callback destination
  → executes job with idempotency controls
~~~

Never serialize `SecurityContext`, `Authentication`, UsernameTokens, SOAP `SignatureValue`, or private keys into queues for replay hours later. Persist **verified IDs**, policy version, job/correlation ID, and expiry inside an integrity-protected message. The worker must re-check suspension/revocation/tenant ownership and use its own service credentials per policy.

### 10.5. WebFlux/Reactive Is a Different Model

In reactive pipelines, the security context flows via Reactor Context through `ReactiveSecurityContextHolder` rather than servlet `ThreadLocal`. Never copy `SecurityContextHolder.setContext` into WebFlux or use a global principal; use dedicated reactive-context propagation and test across asynchronous boundaries.

## 11. Verifying Authentication Provenance Across Hops

### 11.1. An Authenticated Token From the Wrong Source Is a Security Bypass

~~~java
// COUNTER-EXAMPLE: caller picks identity via SOAP Header.
String username = extractSoapHeader("Username");

Authentication auth =
        UsernamePasswordAuthenticationToken.authenticated(
                username, null,
                List.of(new SimpleGrantedAuthority("ROLE_ADMIN")));

SecurityContextHolder.getContext().setAuthentication(auth);
~~~

This code is **intentionally insecure**. It marks the caller authenticated with admin rights **without** verifying a signature, UsernameToken, mTLS cert, or registry. `Authentication` is just a data structure; constructing it performs no cryptography.

Never build a trusted principal from:

- Unverified `<PartnerId>`, `<tenantId>`, or `<Role>` inside the SOAP Body/Headers.
- A `wsse:UsernameToken` whose password/digest/replay has not been verified by the validator.
- Client-supplied `ds:KeyInfo` without cryptographic/reference validation.
- HTTP `X-Partner-Id`, `X-Forwarded-User`, or `X-Client-Cert` not authenticated and anti-spoof-protected by the proxy.
- `wsa:ReplyTo`, `MessageID`, or `SOAPAction` (routing metadata).
- A caller-supplied JSON/XML flag `authenticated=true`.

### 11.2. Evidence Must Come From the Right Source

| Source | Evidence Required Before Creating a Principal |
|---|---|
| HTTP Basic | `AuthenticationProvider` verifies credential; TLS protects password transport |
| Direct mTLS | TLS client certificate chain verified, client-auth enforced, cert identity mapped to user |
| Gateway mTLS | Gateway genuinely authenticates peer; backend authenticates gateway and trusts headers over an anti-spoof channel |
| WS-Security UsernameToken | WSS4J/token validator verifies password/digest and nonce/timestamp per policy |
| SOAP X.509 Signature | Signature, references, signer cert trust, signed Body/Headers, algorithms, and freshness all pass |
| SAML/Kerberos/other tokens | Issuer/audience/subject/time/signature verification per profile |
| Delegation | Authorized delegating actor, subject + tenant scope, and clear audit trail |
| Outbox worker | Dedicated worker identity plus integrity-protected identity references, reauthorized per policy |

**Authentication succeeding and authorization succeeding are two separate steps.** When `VerifiedSoapIdentity` identifies signer `PARTNER_A`, you still cannot assume partner A may access tenant B's `ORDER_123`.

### 11.3. A Single Request Can Carry Three Distinct Identities

Example:

~~~text
TLS peer / gateway = GATEWAY_1
WS-Security signer = PARTNER_A
SOAP Body.partnerId = PARTNER_B
~~~

Correct behavior:

1. Verify the gateway certificate or HTTP transport principal.
2. Verify the SOAP signer and required signed references.
3. Verify whether `GATEWAY_1` is **authorized to relay** for `PARTNER_A`.
4. Verify whether signer `PARTNER_A` may act on `PARTNER_B`'s resources; default to deny without an explicit delegation contract.
5. Derive the business principal from trusted mapping, not `Body.partnerId`.
6. Reject or audit identity mismatches per policy—**never silently fall back** to whichever identity errors less.
7. Keep transport signer and business signer evidence **separate** in normalized audit metadata.

### 11.4. Trust Boundaries at Gateways and Load Balancers

When TLS terminates at a reverse proxy, the backend app may not see the client certificate directly. If the proxy passes identity via HTTP headers, ensure:

- No direct bypass to the backend from the Internet or untrusted networks.
- The proxy strips all client-supplied identity headers before injecting verified ones.
- Proxy ↔ backend communication uses a protected channel with gateway auth/ACLs.
- Certificate attributes and principal IDs are validated and format-constrained.
- The backend still validates SOAP message signatures if mandated by contract.
- Policy binds gateway identity ↔ SOAP signer ↔ tenant/operation.

Never treat the mere presence of `X-Forwarded-User` as enough to mint a `PreAuthenticatedAuthenticationToken`. It must be produced **by an authenticated system** across a reviewed trust boundary.

### 11.5. When WSS4J Does Not Provide a Principal Automatically

A Spring-WS `Wss4jSecurityInterceptor` may verify a token/signature while `SecurityContextHolder` still lacks the expected principal if no bridge is wired. That is a **missing context** bug, not an excuse to skip method security.

Resolution steps:

1. Confirm `wsse:Security` is valid and WSS4J validation actually runs on the endpoint.
2. Identify the API/result carrier supported by your framework version to read the **validated principal** post-verification.
3. Build an internal adapter accepting only verified results into `AuthenticationManager`.
4. Map the signer/UsernameToken subject to partner/tenant/authorities via an authoritative registry.
5. Scope `SecurityContext` before invoking Spring-managed method-security services.
6. Test valid requests, missing headers, invalid signatures, revoked partners, and cross-tenant attempts.
7. Never parse raw SOAP XML to fabricate a principal as a stopgap.

## 12. SOAP Responses, Faults, and Preserving the Right Identity

### 12.1. Context During Response Signing May Differ From Business Context

Once the business method returns, Spring-WS may perform WS-Security securement on the **response**. If the scoped identity bridge already restored the outer context, the response interceptor cannot expect `SecurityContextHolder` to still hold the SOAP signer.

The solution is **message-scoped trusted metadata**:

- Verified signer ID / business principal from the security stack result.
- Server-managed correlation ID and policy version.
- Key/certificate selection for signing the response using the **server's security identity**, never the client's private key.
- Storage on a bounded request/message-context object.
- Cleanup at the end of the response/Fault path; no static mutable fields.

**Distinction:** the request sender's identity and the response-signing identity are two different roles. Never overwrite the principal solely so a response interceptor sees a convenient String.

### 12.2. Errors Occurring Before Authentication

A malformed XML request or invalid SOAP Signature has no verified business principal yet. Error handlers must not:

- Use `<Username>` from the raw SOAP Header as an authenticated audit principal.
- Mint an `Authentication` with default authorities just to construct a Fault.
- Send SOAP Faults to an unauthorized `wsa:FaultTo` (SSRF / data-leak risk).
- Sign responses with a certificate/key referenced from untrusted `KeyInfo`.
- Fall back to a guest account to continue business processing when a protected operation fails.

Faults should distinguish security denials, transport/parser errors, and modeled business faults without logging raw credentials or Bodies. Some failures occur before `EndpointExceptionResolver`; never assume every error yields a complete SOAP Fault.

### 12.3. Outbound WebServiceTemplate and Identity Delegation

A business service using `WebServiceTemplate` to call a partner SOAP service:

~~~text
Inbound verified SOAP signer: PARTNER_A
    → business authorization
    → outbound SOAP client with service/delegated identity
    → partner HTTPS/mTLS and WS-Security
    → response validation
~~~

Never copy inbound `wsse:UsernameToken`, PasswordDigest, private keys, or SOAP Signatures onto outbound messages. The outbound client must use its own **provisioned credentials and signing keys**, or a valid contract-compliant delegation token.

`WebServiceMessageCallback` helps set SOAPAction/custom Headers, not WSS4J signing. Client interceptors and HTTP message senders must be configured separately for WS-Security, mTLS/TLS, and response validation. When outbound calls run via `@Async`, verify context/metadata propagation per section 10.

### 12.4. Caution With Signed vs. Unsigned SOAP Faults

If the contract mandates signed normal responses and modeled business Faults, the client must verify signatures before trusting details. However, a security Fault generated **before** the server establishes an authenticated recipient or signing context may follow a different profile. Never blindly trust unsigned Faults carrying business data; define explicit policies per fault type and test interoperability.

### 12.5. Observability Must Never Become an Identity Source

Tracing may record `correlationId`, `MessageID`, remote IP, HTTP peer DN, and a verified signer fingerprint hash. These aid investigation, yet never use `traceId` or `X-Request-Id` in place of authentication.

Log only **normalized metadata**, never entire SOAP Headers/Bodies or tokens. When a security check fails, log `DENIED` rather than attributing the call to a caller-claimed name.

## 13. Testing Strategy: From SecurityContext Unit Tests to Real SOAP

A thorough test suite must answer **three independent questions**:

1. **Is `Authentication` created strictly from trusted sources?** There is no way to spoof unverified SOAP data to gain authorities.
2. **Is `SecurityContext` accurate throughout the business invocation?** Never dropped across thread switches or leaked to other requests.
3. **Do business methods enforce granular permissions?** Never relying solely on `isAuthenticated` to allow any resource.

You cannot prove all three with `@WithMockUser` or a Mockito mock of `Authentication`.

### 13.1. Layer-by-Layer Matrix

| Test Type | What It Checks | What It Does Not Prove Alone |
|---|---|---|
| `ScopedSecurityContext` unit test | Scoping, `finally` restoration, nested contexts | WS-Security signature, mTLS |
| `AuthenticationManager`/provider unit test | Mapping trusted identity to user/authorities, denying revoked partners | Certificate verified inside WSS4J |
| `@WithMockUser` method-security test | `@PreAuthorize`, authority/tenant policy once a principal exists | XML Signature, UsernameToken, TLS, provenance |
| `MockWebServiceClient` | Spring-WS endpoint dispatch, SOAP payloads, partial interceptor chain/context | Servlet HTTP filters and real TLS/mTLS handshake |
| MockMvc + Spring Security test support | HTTP filter-chain routing, CSRF/auth rules, and request matchers | Real TLS certificate validation if using mocked post-processors |
| Real Spring Boot server + HTTPS SOAP client | Transport + servlet filters + Spring-WS + WSS4J + business logic | Alternate production topologies if gateways/certs/regions differ |
| End-to-end async/outbox test | Identity propagation, reauthorization, and idempotency | Cryptographic trust unless real signed SOAP enters the pipeline |

### 13.2. Scope Unit Test: Exceptions Still Restore the Prior Context

~~~java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.TestingAuthenticationToken;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

class ScopedSecurityContextTest {

    @Test
    void restoresPreviousContextEvenWhenBusinessThrows() {

        SecurityContext outer =
                SecurityContextHolder.createEmptyContext();
        outer.setAuthentication(
                new TestingAuthenticationToken(
                    "http-gateway", "test-only", "TRANSPORT"));

        SecurityContextHolder.setContext(outer);

        var soapSigner = new TestingAuthenticationToken(
                "partner-a", "test-only", "ORDER_WRITE");

        try {
            assertThrows(IllegalStateException.class,
                () -> ScopedSecurityContext.callAs(
                    soapSigner, () -> {
                        assertEquals(
                            "partner-a",
                            SecurityContextHolder.getContext()
                                .getAuthentication().getName());
                        throw new IllegalStateException("synthetic");
                    }));

            assertSame(
                outer, SecurityContextHolder.getContext());
            assertEquals(
                "http-gateway",
                SecurityContextHolder.getContext()
                    .getAuthentication().getName());
        } finally {
            SecurityContextHolder.clearContext();
        }
    }

    @Test
    void rejectsMissingTrustedAuthentication() {
        try {
            assertThrows(SecurityException.class,
                () -> ScopedSecurityContext.callAs(
                    null, () -> "must-not-run"));
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
~~~

`TestingAuthenticationToken` is strictly for **tests**; this unit test does not pretend to verify certificates or WSS4J. It verifies one exact invariant: when swapping contexts in a synchronous scope, an exception never loses the prior context.

### 13.3. Authentication Provider Unit Tests

Using a test-controlled mock `PartnerUserDirectory`, cover:

- Verified, active signer → expected principal and registry-issued authorities.
- Unknown/revoked/suspended signer → `AuthenticationManager` rejects.
- Valid signer but unauthorized tenant → rejected or tenant authority omitted.
- Principal type other than `VerifiedSoapIdentity` → rejected.
- Authorities sent inside the SOAP Body but absent from the registry → absent from `Authentication`.
- Incomplete identity with missing fields → fail closed.
- No matching provider → never falls back to anonymous.

**Caveat:** unit tests manually instantiating `VerifiedSoapIdentity` do not prove whether an attacker SOAP client could spoof that object in production. That must be verified at the **integration boundary** where WSS4J results feed the adapter.

### 13.4. Testing Method Security With @WithMockUser

Example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.security.test.context.support.WithMockUser;

class OrderAuthorizationTest {

    @Test
    @WithMockUser(
        username = "partner-a",
        authorities = {"ORDER_WRITE"})
    void callerNeedsResourceOwnership() {
        // Invoke real OrderService via Spring proxy.
        // Verify both partner-a's own order
        // and partner-b's order throwing AccessDeniedException.
        // @WithMockUser DOES NOT verify SOAP Signatures.
    }
}
~~~

This test requires a Spring Test context and a real `OrderService` bean (or a test slice enabling method security). Never test by calling methods directly on `new OrderService(...)`, as proxy advice will not execute.

### 13.5. Testing Context Leakage Across Requests

When a thread pool handles requests A and B sequentially:

1. Request A has verified signer `PARTNER_A`, authorized to read order A.
2. Request A completes via both success and exception in separate scenarios.
3. Request B omits security tokens/headers altogether.
4. Request B must be rejected and **must never see** `PARTNER_A`'s `Authentication`.
5. Request C has verified signer `PARTNER_B`, holding only B's authorities.
6. Execute A/C concurrently to expose shared mutable fields or tenant-mapping races.
7. Observe `SecurityContextHolder` inside the service layer, not just at the endpoint.

**Expected invariant:** protected services never execute under an identity not belonging to the current request.

## 14. End-to-End Tests: Truly Verifying HTTP → WSS4J → Business Logic

### 14.1. Why MockWebServiceClient Alone Is Insufficient

`MockWebServiceClient` is convenient for Spring-WS endpoint tests, yet it can bypass the **servlet filter chain and TLS handshake**. A mock test with a pre-assigned `Authentication` fails to prove:

- Whether HTTP mTLS certificates are verified.
- Whether the Spring Security X.509 filter picks the right `SecurityFilterChain`.
- Whether incoming WS-Security Signatures/required actions are verified by WSS4J before the endpoint.
- Whether the verified signer identity reaches `AuthenticationManager` and method-security services.
- Whether a URL alias or gateway path accidentally bypasses security.

Include at least one integration test running a **real HTTP(S) server** with the actual servlet/filters/`MessageDispatcherServlet` and WSS4J configuration.

### 14.2. Testing the Pipeline With Valid SOAP Payloads

A contract-first XSD might define root element:

~~~xml
<ord:CancelOrderRequest xmlns:ord="urn:example:orders:v1">
  <ord:orderId>ORD-1001</ord:orderId>
</ord:CancelOrderRequest>
~~~

To test missing authentication, keep the **Body valid against the XSD** and omit only the WS-Security Header or required client certificate. If the Body is also schema-invalid, the request may fail at XSD/parsing before the authentication gate, so the test **fails to prove** security protected it.

Expectations:

~~~text
Valid SOAP + valid signer + authorized order
    → right authenticated principal
    → required authorities present
    → business call allowed exactly once

Valid SOAP + no Security Header (policy requires WSS4J)
    → security denied
    → business call count = 0

Valid SOAP + signature invalid / signer revoked
    → security denied
    → business call count = 0

Valid SOAP + valid signer A + order owned by B
    → authentication succeeds
    → authorization denied
    → business call count = 0

Request A valid, then B invalid on reused thread
    → B denied
    → no stale principal A
~~~

### 14.3. Testing mTLS and WS-Security Separately

For HTTPS client-auth:

- Use a test server certificate with valid SANs and a matching CA truststore.
- Test **missing client certificate** when the container mandates mTLS → TLS/HTTP denial before SOAP (per handshake policy).
- Test a client certificate with a trusted chain and valid signer mapping.
- Test a client certificate from the wrong CA or missing authorization mapping → rejected.
- Test missing/invalid WS-Security despite valid mTLS → rejected if policy requires both.
- Test valid WS-Security without mTLS → still rejected if HTTP mTLS is required.

A Mockito-faked `X509Certificate`, an `X-Client-Cert` HTTP header, or MockMvc's `x509()` post-processor tests only mocked filter behavior; it **never** replaces a real TLS handshake test.

### 14.4. Testing Real SOAP Signatures

Using WSS4J/WS-Security tooling with **test keys/certificates**, cover:

1. Valid signed SOAP Body + Timestamp.
2. Completely missing Security Header.
3. Empty Security Header or Timestamp only.
4. Signature with wrong digest.
5. Valid signature covering only an optional Header while leaving the mandatory Body unsigned.
6. Signer certificate outside trust policy or revoked.
7. Expired Timestamp or too far in the future.
8. Duplicate IDs / signed-node confusion.
9. SOAP 1.1/1.2 with valid or invalid actor/role.
10. Mandatory signed WS-Addressing Headers altered after signing.

Verify **no `Authentication` is created** when policy fails—or at minimum, execution never reaches protected methods. Use real partner/tenant mappings in the test environment rather than merely asserting WSS4J threw no exception.

### 14.5. Principal and Authorization Matrix

| Transport Identity | SOAP Signer | Resource | Expected Outcome |
|---|---|---|---|
| Trusted gateway | Verified `PARTNER_A` | Authorized Order A | Succeeds per delegation policy |
| Trusted gateway | Verified `PARTNER_A` | Unauthorized Order B | Denied by service authorization |
| Trusted gateway | Missing signer (required) | Order A | Denied before business logic |
| Untrusted gateway | `PARTNER_A` signed SOAP | Order A | Denied if HTTP gateway/mTLS is mandatory |
| Direct Partner A mTLS | `PARTNER_A` signed SOAP | Order A | Succeeds if both policies pass |
| Partner A mTLS | `PARTNER_B` signed SOAP | Order A | Rejected unless explicit delegation exists |
| Valid Partner A | Revoked `PARTNER_A` signer | Order A | Denied |
| Valid Partner A | Signature passes, Body unsigned | Order A | Denied for missing required signed coverage |

Never hard-code those partner IDs or roles into production tests; they are test fixtures. Where a legitimate signed SOAP proxy exists, policy may allow delegated identity mismatches, but it must be explicitly documented and tested rather than using a "pick whichever name" rule.

### 14.6. Pipeline Acceptance Criteria

A complete integration test must assert:

- `Authentication#getName()` or typed principal resolves to the **right verified partner/tenant**.
- Authorities originate from the server registry.
- `SecurityContextHolder` reflects the right identity inside the **method-security service**.
- `@PreAuthorize` and resource ownership block cross-tenant access.
- Business call count equals 0 whenever verification or authorization fails.
- Context is restored/cleared on completion, including on SOAP Faults.
- SOAP responses/Faults never expose authentication secrets.
- Legacy/gateway/async paths are tested for bypasses.
- Tests pass without disabling WS-Security validation or hostname verification.

## 15. Authentication and SecurityContext Troubleshooting Table

| Symptom | Likely Cause | Safe Investigation Step |
|---|---|---|
| `Authentication == null` in endpoint | HTTP filter didn't authenticate or WS-Security result wasn't bridged | Check intended auth source, filter chain, and WSS4J validated result |
| `Authentication` is anonymous | HTTP policy allows anonymous or bridge didn't set context | Inspect trust resolver, token type, and required SOAP policy |
| `isAuthenticated() == true` without real identity | `AnonymousAuthenticationToken` or token marked authenticated improperly | Check provider/provenance + authorities/resource policy |
| WSS4J signature passes, `@PreAuthorize` denies | Signer not mapped to Spring authorities or context absent on service thread | Inspect `AuthenticationManager`/bridge/method proxy |
| mTLS passes, UsernameToken rejected | Two distinct auth layers | Check required WS-Security actions; don't disable validation |
| `SecurityContext` holds gateway identity instead of signer | Missing SOAP principal bridge or scope restored too early | Check transport vs. SOAP identity policy |
| `@PreAuthorize` never runs | Missing `@EnableMethodSecurity`, unproxied bean, or self-invocation | Verify Spring-managed bean, proxy calls, and access-denied tests |
| Request B sees partner A | Static mutable state, ThreadLocal leak, or bad executor propagation | Enforce cleanup/restore, ban `MODE_GLOBAL`, test thread reuse |
| `@Async` has no principal | ThreadLocal didn't cross executor | Use `DelegatingSecurityContext` executor or explicit identity metadata |
| `@Async` sees prior request's principal | `InheritableThreadLocal`/pool reuse or missing cleanup | Use scoped context, executor wrapper, and concurrent tests |
| SOAP Body says tenant B, `Authentication` is A | Body input not authorized | Compare against trusted partner/tenant/resource in registry |
| Legacy URL allows unsigned SOAP | Security filter/WSS4J interceptor misses that mapping | Inventory all entrypoints and run no-header tests |
| `@WithMockUser` test passes, production denies | Test injects mock context instead of testing SOAP/mTLS auth | Write real HTTP/SOAP integration tests |
| Response signing lacks SOAP principal | Scoped bridge restored before response interceptor | Use message-scoped trusted metadata and response policy |
| Client cert lost behind TLS proxy | TLS termination and trusted proxy propagation missing | Establish gateway→backend trust and strip spoofed client headers |
| Partner revoked yet worker sends callbacks | Job kept stale `Authentication`/authority snapshot | Reauthorize inside worker with policy version/TTL |
| Spring Security filter returns HTTP 401 before WSS4J | HTTP chain requires authenticated while only SOAP token is sent | Design HTTP ingress for SOAP verification, keeping business fail-closed |
| SOAP Fault leaks stack trace/UsernameToken | Error handler logs/echoes raw exception/message | Use metadata-only logs and minimal Fault mapping |
| Wrong JWT/token issuer/audience | Provider only parses claims without verifying | Use profile-compliant validator and trust policy |
| Wrong `SecurityFilterChain` selected | Matcher/order mismatches real URL | Inspect chain matchers/order and test every URL |

### 15.1. Layered Fault Localization Flow

~~~mermaid
flowchart TD
    A["SOAP request rejected or wrong principal"] --> B{"Did HTTP layer authenticate per policy?"}
    B -->|No| C["Filter chain, mTLS, token provider, proxy"]
    B -->|Yes| D{"Did WSS4J actions / signed coverage pass?"}
    D -->|No| E["Signature, Timestamp, UsernameToken, trust"]
    D -->|Yes| F{"Was trusted signer identity mapped?"}
    F -->|No| G["Identity bridge, AuthenticationManager, registry"]
    F -->|Yes| H{"Is SecurityContext right on service thread?"}
    H -->|No| I["Scope, filter lifecycle, async/executor"]
    H -->|Yes| J{"Are authorities and ownership valid?"}
    J -->|No| K["@PreAuthorize, tenant/resource policy"]
    J -->|Yes| L["Business operation per transaction/idempotency"]
~~~

Never log full SOAP messages or passwords to "find the principal." Record operation code, route ID, security phase, principal ID **only post-verification**, authorization reason, and a controlled correlation ID.

### 15.2. Rules for Observing Context in Logs

A log entry may look like:

~~~text
transport_auth=MTLS_VERIFIED
message_auth=WS_SIGNATURE_VERIFIED
principal_mapping=PARTNER_A_ACTIVE
context_scope=BUSINESS_INVOCATION
operation=CANCEL_ORDER
authorization=DENIED_RESOURCE_OWNERSHIP
business_invoked=false
~~~

This is **server-populated metadata emitted after verified checks**. Never use raw `UsernameToken`, SOAP Body, certificate private keys, `SignatureValue`, `KeyInfo`, or raw exception text as labels; they leak data or explode cardinality.

## 16. Case Study: Lost Identity When Offloading a SOAP Request to an Async Worker

### 16.1. Context

An integration verifies `wsse:Signature` on `SubmitOrderRequest`. WSS4J verifies `PARTNER_A`'s signature, the bridge creates an `Authentication` with `ORDER_WRITE`, and `@PreAuthorize` permits writing an outbox job. The app then invokes `@Async` to send a confirmation callback to the partner.

In single-threaded tests, everything works. Under high production load:

- Some async callbacks fail with `SecurityContextHolder.getContext().getAuthentication() == null`.
- A developer switches the context strategy to `MODE_INHERITABLETHREADLOCAL` and a few tests start passing.
- Yet under thread-pool reuse, workers occasionally see an identity from a different task, causing cross-tenant errors and corrupted audits.
- If a partner's permissions are revoked after a job enters the queue, tasks still run using stale authorities without re-checking.

This is a classic example of **mistaking a request-local `SecurityContext` for a perpetual identity store**.

### 16.2. Boundary-by-Boundary Analysis

| Boundary | What Must Be Guaranteed |
|---|---|
| Inbound SOAP | WSS4J verifies the exact Body/headers, trusts the signer, and enforces required actions |
| Trusted bridge | Partner/tenant mapped from registry; authorities never read from SOAP input |
| Business invocation | Properly scoped Spring Security context; method security executes |
| Outbox commit | Job and identity references persisted safely and idempotently |
| Async task submit | Explicit understanding of when context is captured, or avoiding context transfer |
| Worker execution | Reauthorize against current partner/tenant/resource state |
| Outbound SOAP | Dedicated service identity/delegated credentials with proper TLS/WS-Security |
| Retry/Fault | Never reuse stale identities or send data to the wrong tenant |

### 16.3. Stable Remediation Approach

1. **Never use** `MODE_GLOBAL` or `MODE_INHERITABLETHREADLOCAL` as a propagation mechanism for thread pools.
2. For short tasks within the same request, use `DelegatingSecurityContextAsyncTaskExecutor` or a tested equivalent wrapper.
3. Submit tasks only after the trusted bridge and method security have enforced their policies.
4. For long-lived jobs, store only **verified identity references**, never serialized `Authentication`/credentials.
5. Have the worker authenticate with its own service principal downstream while reauthorizing the delegated business operation against the live registry.
6. Set TTL/idempotency/revocation controls, especially for callbacks carrying sensitive documents.
7. Test sequential A/B requests on reused worker threads, exception cleanup, and revoked partners.
8. Audit **source identity**, **effective business identity**, and **worker service identity** explicitly.

### 16.4. A Testable Remediation Design

~~~mermaid
flowchart TB
    A["WSS4J verified SOAP request"] --> B["Trusted partner/tenant mapping"]
    B --> C["Scoped Authentication"]
    C --> D["@PreAuthorize business"]
    D --> E["Outbox: partner ID + tenant ID + job ID"]
    E --> F["Worker authenticates as service"]
    F --> G["Reauthorize current partner/resource"]
    G -->|Allowed| H["Send callback with approved credentials"]
    G -->|Denied/revoked| I["Stop / dead-letter / audit"]
~~~

Acceptance requirements:

- Valid requests invoke business logic once; invalid signatures or cross-tenant resources **create zero jobs**.
- Jobs processed after a partner is suspended never fire unauthorized external callbacks.
- Worker context never retains request A once the task finishes, even on exceptions.
- Outbound callbacks match the partner/tenant, TLS/WS-Security profile, and `RelatesTo`/correlation.
- Tests exercise the real runtime/executor configuration rather than calling `@Async` methods synchronously.

### 16.5. If a Legacy Route Still Bypasses WSS4J

This is a **separate** risk that compounds stale contexts. If a legacy SOAP URL bypasses WSS4J, an unauthenticated caller could enter business logic while code picks up an old/pre-existing `Authentication`. Lock down all routes and test every ingress path rather than only fixing the async executor.

## 17. Self-Study Exercises With Answers

### Exercise 1 — Are Authentication and SecurityContext the Same?

A developer says "we enabled `@EnableMethodSecurity`, so Spring automatically authenticates every SOAP request." Is that true?

**Answer:** No. Method security only enforces authorization against an existing context; HTTP/mTLS or WSS4J must authenticate first, and an identity bridge must supply a trusted `Authentication` in the right scope.

### Exercise 2 — WSS4J Verification Succeeds, Authentication Is Null

A SOAP request carries a valid signature, yet the service reads `SecurityContextHolder.getContext().getAuthentication()` as null. Can we remove `@PreAuthorize`?

**Answer:** No. Check whether the WS-Security integration bridges the verified signer into Spring `Authentication`; design a trusted bridge and test through method security. Never read a username from a raw SOAP Header as a workaround.

### Exercise 3 — isAuthenticated Returns True for Anonymous

An `AnonymousAuthenticationToken` returns `isAuthenticated() == true`. Should `CancelOrder` be allowed to run?

**Answer:** No. Never treat that boolean as business authentication proof. Enforce authorization policies distinguishing anonymous tokens, authorities, and resource ownership, alongside required SOAP security actions.

### Exercise 4 — TLS Gateway Differs From SOAP Signer

The TLS peer is gateway G, while the SOAP signer is partner A. Must the two names be identical?

**Answer:** Not if a valid delegation/trust model exists. Still, you must verify the gateway, SOAP signer, delegation authority, and tenant binding—never blindly accept arbitrary identities or skip checks.

### Exercise 5 — Creating PreAuthenticatedAuthenticationToken

Can we create a 3-argument token with Admin role directly from SOAP field `<Role>ADMIN</Role>` and put it into the context?

**Answer:** No. That is identity spoofing. Pre-authentication is valid only once a trusted layer has verified the caller, and authorities must come from server-controlled registries/policies.

### Exercise 6 — @PreAuthorize Does Not Run

Method `submitOrder` has `@PreAuthorize`, yet a test calling `new OrderService(...).submitOrder(...)` executes unimpeded. Why?

**Answer:** The test called a directly instantiated object rather than the Spring-managed proxy. Test via the Spring bean/proxy with `@EnableMethodSecurity` and avoid self-invocation bypasses.

### Exercise 7 — Thread Pool After Request Ends

A worker thread still holds `Authentication` from request A when request B runs on that thread. What is the risk?

**Answer:** Cross-request identity leakage, wrong authorization/auditing, and potential cross-tenant side effects. Use scoped cleanup/restore, executor wrappers, or explicit identity contexts with concurrency tests.

### Exercise 8 — Using InheritableThreadLocal

A developer enables `MODE_INHERITABLETHREADLOCAL` because `@Async` loses context. Is this a general solution?

**Answer:** No. Thread-pool reuse can retain stale identities or fail to capture the right task identity. Prefer `DelegatingSecurityContextAsyncTaskExecutor` for short tasks or identity references + reauthorization for durable jobs.

### Exercise 9 — Response Signer Missing From SecurityContext

After the endpoint returns, the bridge restores the HTTP context and the response interceptor no longer sees the SOAP signer. Should we omit cleanup until the response finishes sending?

**Answer:** Not by default. Use trusted message-scoped metadata for response signing/correlation per policy to avoid thread-local identity leaks. Distinguish the request signer from the server key used to sign responses.

### Exercise 10 — @WithMockUser Passes

A test with `@WithMockUser(username="partner-a", authorities="ORDER_WRITE")` passes. Does that prove SOAP signature verification works?

**Answer:** No. That test injects a mock `Authentication` solely to exercise authorization. You need real HTTP/SOAP integration tests with signed requests, WSS4J, signer trust, Body coverage, and gateway/mTLS if required.

### Exercise 11 — SOAP Payload Specifies Another Tenant

The verified principal is A, yet the Body contains `tenantId=B` and an `orderId` owned by B. What should the server do?

**Answer:** Reject unless explicit delegation/authorization permits it. Never construct an `Authentication` for B from Body fields; check ownership in an authoritative data store and business method security.

### Exercise 12 — Token Revoked After Job Enqueued

A worker uses a serialized `Authentication` saved two hours earlier to send documents for a recently suspended partner. Is that safe?

**Answer:** No. Outboxes should store only verified identity references, expiry, and policy versions; workers authenticate with their own service principals and reauthorize the partner/resource/destination at execution time.

### Exercise 13 — mTLS Passes but WS-Security Header Is Missing

HTTP security authenticated the client, yet the operation requires a Signed Body and Timestamp. Can the server process an unsigned Body?

**Answer:** No. HTTP mTLS and WS-Security protect different layers; required message-level security remains mandatory per contract.

### Exercise 14 — Authentication Inside a SOAP Fault

A request has an invalid signature, yet the Fault handler assigns a principal from UsernameToken for auditing. Is that problematic?

**Answer:** Yes. An unverified UsernameToken is not a trusted principal. Log a server-managed denied reason and correlation ID; never use an untrusted identity for authorization or log it as authenticated.

## 18. Checklist for Verifying Authentication, SecurityContext, and Identity Propagation

### 18.1. Security Contract and Identity Definition

- [ ] Every SOAP operation explicitly specifies its authentication mechanism: HTTP Basic, direct mTLS, gateway mTLS, WS-Security UsernameToken, SOAP X.509 Signature, or a combination.
- [ ] XSD/WSDL/WS-SecurityPolicy clearly define required actions, signed parts, encrypted parts, and timestamp/replay rules.
- [ ] A documented map exists for **transport principal → message signer → effective business principal**.
- [ ] If a gateway signs or relays on behalf of clients, delegation policy is approved and audited.
- [ ] Partner/tenant/resource mappings are resolved from a server-managed registry/DB.
- [ ] Self-declared `SOAPAction`, `MessageID`, `ReplyTo`, or `tenantId` are never used as authentication proof.
- [ ] Separate permissions are defined for read, write, cancel, document download, and callback actions.
- [ ] Partner and key revoked/suspended/expired states are checked per policy.
- [ ] Roles/authorities are never granted from SOAP Headers or unsigned JWT claims.
- [ ] An authenticated principal cannot automatically access another tenant's resources.

### 18.2. HTTP/TLS and Spring Security Filter Chain

- [ ] Exact HTTP paths mapped to `MessageDispatcherServlet` are documented.
- [ ] `SecurityFilterChain` matches all protected paths and aliases accurately.
- [ ] If mTLS is required, the container/gateway **actively enforces client certificates**.
- [ ] Certificate chains and trust/hostname policies are verified; never use trust-all.
- [ ] X.509/HTTP `AuthenticationProvider` maps certificates/tokens to the right principals.
- [ ] If a proxy terminates mTLS, the backend blocks direct bypasses and accepts only protected identity metadata.
- [ ] HTTP `SecurityContext` exists on the request thread when HTTP authentication succeeds.
- [ ] No default `permitAll` accidentally leaves SOAP endpoints open without WSS4J enforcement.
- [ ] If WS-Security-only, HTTP policy passes SOAP through to the verifier without allowing unverified business execution.
- [ ] CSRF/session/`STATELESS` policies are tailored to M2M SOAP rather than disabling security globally.
- [ ] Multi-`SecurityFilterChain` apps have integration tests verifying matcher precedence and coverage.

### 18.3. WS-Security and Trusted Identity Bridge

- [ ] WSS4J interceptor executes on **every protected SOAP operation**.
- [ ] Requests missing `wsse:Security` or required actions are rejected.
- [ ] Signatures cover the **exact SOAP Body and required Headers** consumed by business logic.
- [ ] Signature/reference IDs, signer certificate trust, and Timestamp/nonce/replay checks conform to policy.
- [ ] No bypasses via malformed XML, alternate actor/role, SOAP 1.1/1.2 variants, or alternate endpoint mappings.
- [ ] Verified identity comes strictly from the **security stack result**, never raw XML.
- [ ] The bridge accepts only trusted evidence with verified provenance and exposes no public factory allowing untrusted callers to forge "verified" identities.
- [ ] `AuthenticationManager`/pre-auth provider validates active signer/partner/tenant state.
- [ ] Authorities come from an authoritative registry, never from the SOAP payload.
- [ ] Missing verifiers/Crypto/registries never degrade to guest/fallback—**fail closed**.
- [ ] If using built-in Spring-WS/Spring Security integration, verified it creates the context only after successful verification rather than mere header presence.
- [ ] Two bridges cannot inadvertently overwrite a stronger principal with a weaker one.

### 18.4. SecurityContext and Method Authorization

- [ ] `Authentication#getPrincipal()` / `getName()` represents the exact effective business principal.
- [ ] Never rely on `auth != null && auth.isAuthenticated()` alone; account for anonymous authentication.
- [ ] `SecurityContextHolder` is populated on the right request/thread after verification.
- [ ] Use `SecurityContextHolder.createEmptyContext()` rather than mutating potentially shared contexts.
- [ ] Every custom scoped `setContext` uses `finally` restore/cleanup even on exceptions.
- [ ] Never keep principals in singleton mutable fields or global statics.
- [ ] `@EnableMethodSecurity` is enabled and services are invoked through Spring-managed proxies.
- [ ] No self-invocation bypasses `@PreAuthorize`.
- [ ] Authorities like `ORDER_WRITE` do not substitute for resource ownership/tenant checks.
- [ ] Authorization aligns with transaction/business state for side-effecting operations.
- [ ] Request A never leaves context behind for request B after response or Fault completion.
- [ ] Never use `MODE_GLOBAL` or `MODE_INHERITABLETHREADLOCAL` as thread-pool propagation.

### 18.5. Async, Outbox, and Responses

- [ ] `@Async` tasks are submitted only after bridging/authorization when current identity is required.
- [ ] Executor propagation is configured and tested for cleanup and context isolation.
- [ ] Tasks lacking a security context fail or use a policy-defined dedicated identity—never a stale context.
- [ ] Durable jobs persist identity references/policy version/expiry rather than serializing whole `SecurityContext`/credentials.
- [ ] Workers reauthorize partner, tenant, resource, and callback destination at execution time.
- [ ] Asynchronous side effects enforce idempotency/retry/TTL/dead-letter rules.
- [ ] Outbound SOAP clients use valid service/delegated identities; never copy raw inbound UsernameTokens or signatures.
- [ ] Response signing and Fault handling use properly scoped, trusted message-level metadata.
- [ ] Normal responses and Modeled Faults are verified against WS-SecurityPolicy by clients.
- [ ] Faults for unauthenticated requests never treat an unauthorized `FaultTo` as an outbound URL.
- [ ] Never extract raw SOAP Headers from failed requests to synthesize principals or audit identities.

### 18.6. Minimum Pre-Release Regression Tests

- [ ] Valid SOAP signature/mTLS per policy → correct `Authentication`, business authorized.
- [ ] Schema-valid Body missing `wsse:Security` → denied, **business calls = 0**.
- [ ] Invalid signature, untrusted/revoked signer, expired Timestamp → denied.
- [ ] Valid signature leaving Body unsigned → denied for missing signed coverage.
- [ ] Principal A requesting tenant B's resource → method security denies.
- [ ] HTTP filters select the expected chain across all SOAP URLs/gateway aliases.
- [ ] `@WithMockUser` tests are tracked strictly as method-authorization tests, never as WSS4J proofs.
- [ ] `MockWebServiceClient` tests are never cited as proof of mTLS handshake success.
- [ ] Real HTTPS/SOAP integration tests run using test certificate/key fixtures.
- [ ] A/B context isolation tested under concurrent/reused threads and exceptions.
- [ ] Async executor context propagation and cleanup tested for normal and exceptional completion.
- [ ] Partner revoked while job is queued → no unauthorized callback occurs.
- [ ] Signed SOAP responses/Faults verified by the client before consuming data.
- [ ] Logs, metrics, and SOAP Faults confirmed free of raw tokens, private keys, signatures, and PII.
- [ ] Re-tested when upgrading Spring Security, Spring-WS, WSS4J, servlet containers, JDKs, or changing gateway topology.

### 18.7. Quick Decision Table

| Need | Component or Approach |
|---|---|
| Authenticate HTTP requests | `SecurityFilterChain`, authentication filter/provider |
| Verify TLS client certificates | Servlet container/gateway TLS policy + Spring Security X.509 mapping |
| Verify UsernameToken/SOAP Signature | WSS4J / WS-Security policy |
| Bring verified SOAP signer into Spring Security | Trusted identity bridge + `AuthenticationManager`/provider |
| Access principal inside bounded service call | `SecurityContextHolder` with scoped set/restore |
| Check role/operation permissions | `@EnableMethodSecurity` and `@PreAuthorize` |
| Verify order belongs to tenant | Authorization service/DB, not granted authorities alone |
| Propagate context to short-lived tasks | `DelegatingSecurityContextAsyncTaskExecutor` or equivalent |
| Handle multi-hour background jobs | Identity references + worker authentication + reauthorization |
| Prevent cross-request identity leaks | Thread-local scoping, `finally` cleanup, concurrency tests |
| Prove SOAP security actually executed | Signed-message integration tests + business side-effect assertions |
| Diagnose wrong context | Inspect auth source, verified principal, context scope, thread boundaries |

**Remember:** An `Authentication` is security-meaningful only when built from **verified evidence**, mapped to the **right business principal and authorities**, placed in the **right invocation `SecurityContext`**, and used to enforce **per-resource authorization**. Spring Security HTTP filters, Spring-WS/WSS4J, and business authorization are complementary layers, never mutual substitutes. Identity propagation must be verified across SOAP ingress, thread hops, outbox persistence, outbound callbacks, and SOAP Fault handling—and proven with negative tests showing that **no unverified request can ever act with another request's permissions or data**.
