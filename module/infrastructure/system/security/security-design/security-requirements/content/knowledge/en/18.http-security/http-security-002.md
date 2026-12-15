# TLS Version

## 1. Objectives and scope

TLS version is the version of the Transport Layer Security protocol that two connection endpoints use to establish a protected communication channel. For an HTTP service, having HTTPS is not enough to conclude that the TLS version policy is satisfied: the system may still accept prohibited versions, enable the desired version on only some listeners, or terminate TLS at a proxy and use another non-compliant connection behind it.

In security requirements design, the goal "protect data in transit" must be translated into a verifiable contract. That contract must define each connection, the set of allowed versions, how to handle the absence of a common version, and evidence of the version actually negotiated.

After this lesson, learners can:

- Distinguish between supported, enabled, and actually negotiated versions.
- Write TLS version policies per listener and per outbound connection.
- Properly define scope when TLS terminates at a CDN, gateway, load balancer, or service proxy.
- Specify rejection behavior, compatibility exceptions, and fallback boundaries.
- Design acceptance evidence for both allowed cases and prohibited versions.

This lesson focuses on version policy and how to turn it into system requirements. Cipher suites, certificate validation, key management, client authentication, and library lifecycle are related conditions that require separate requirements; selecting a TLS version alone does not fulfill all communication security goals.

## 2. Concepts that must be kept separate

### 2.1. Supported does not mean in use

A library may support multiple versions, while connection configuration enables only a subset of them. Among the versions enabled on both sides, the handshake determines the version used for a specific connection.

| Concept | Question to answer | Example evidence |
| --- | --- | --- |
| Supported | Which versions is the component capable of performing? | Capabilities of the TLS provider or product |
| Enabled | Which versions does current policy permit proposing or accepting? | Effective configuration of the listener or client |
| Negotiated | Which version did a specific connection use? | Handshake result or session info at the TLS termination point |

A screenshot showing that the runtime supports TLS 1.3 does not prove the listener has enabled it. One successful connection using TLS 1.3 also does not prove TLS 1.0 has been disabled.

### 2.2. TLS version is distinct from HTTP version

HTTP and TLS are different layers. An HTTP/1.1 or HTTP/2 number in a tool is not the TLS version of the connection. Verification results must record information for each layer accurately instead of inferring transport protection from the application protocol name.

If the system has multiple HTTP transport mechanisms, how TLS is applied to each must be inventoried. A single test on one listener should not be used to infer that all access paths use the same mechanism.

### 2.3. Choosing a version does not replace peer authentication

A client accepting TLS 1.3 while skipping certificate chain or hostname checks still fails the goal of connecting to the right service. Conversely, a valid certificate does not prove the listener has disabled all prohibited versions.

Requirements need to keep these checks independent: version, cryptographic configuration, certificate trust source, and peer identity must each satisfy their corresponding policies.

### 2.4. TLS rejection happens before HTTP

When both sides share no allowed TLS version, the connection must not complete to exchange protected application data. You should not write a criterion requiring the server to return a specific HTTP status for every client using a prohibited TLS version, because an HTTP request may not have been sent or processed yet.

A nicely formatted error page at the HTTP layer is not substitute evidence for proper handshake rejection.

## 3. Setting policy based on standards and product scope

### 3.1. Do not use deprecated versions

TLS 1.0 and TLS 1.1 have been deprecated by the IETF under RFC 8996. Policies for HTTP services should not retain them just because a legacy client still attempts to connect. [RFC 8996](https://www.rfc-editor.org/rfc/rfc8996.html)

Legacy SSL versions are also outside the allowed set of the sample policy in this lesson. TLS recommendations in RFC 9325 require not negotiating SSL 2.0 and SSL 3.0. [RFC 9325](https://www.rfc-editor.org/rfc/rfc9325.html)

### 3.2. Track updated documents

RFC 9846, published in July 2026, is the TLS 1.3 specification obsoleting RFC 8446. When citing design rationale, document status must be checked instead of assuming a familiar RFC number is still the current version. [RFC 9846](https://www.rfc-editor.org/info/rfc9846/)

RFC 9852 updates RFC 9325 regarding requirements for new protocols using TLS: they must support and require TLS 1.3; TLS 1.2 support may be retained within the document's scope. This is a requirement for new protocols, not a basis for equating every new endpoint of a product with a newly standardized protocol. [RFC 9852](https://www.rfc-editor.org/info/rfc9852/)

### 3.3. Translate references into concrete profiles

A system may choose the following deployment profiles depending on its client set and evaluated risk:

| Illustrative profile | Allowed version set | Applicability conditions |
| --- | --- | --- |
| Connections controlled at both ends | TLS 1.3 | Clients and servers within scope with confirmed compatibility |
| Existing services needing controlled compatibility | TLS 1.3 and TLS 1.2 | Documented need for TLS 1.2 and complete configuration for this version |
| Partner connections during transition | Set approved specifically for that connection | Has owner, scope, expiration, and transition plan |

These are illustrative policy choices, not a statement that every system must enable the same set of versions. Do not arbitrarily expand the allowed set with a choice such as "all versions supported by the runtime".

If TLS 1.2 is retained, do not assume enabling the version number alone is enough. Key exchange and cipher choices must still meet current policy; for instance, RFC 10015 changes requirements for legacy key exchange mechanisms in TLS 1.2. [RFC 10015](https://www.rfc-editor.org/info/rfc10015/)

### 3.4. Document revision is not permission to expand configuration

The publication of a new standard document does not mean the runtime properly supports all changes or that the product is automatically allowed to add versions. Implementation capability, compatibility constraints, and verification results must be evaluated.

Similarly, an RFC being obsoleted does not automatically turn into a decision to block every system deploying the related protocol. Standard references must be read together with updated contents and translated into a clear applicable profile.

## 4. Inventory every connection segment accurately

### 4.1. Where does TLS terminate?

A path may consist of:

```text
Browser
    ── TLS A ──> CDN or gateway
    ── TLS B ──> internal load balancer
    ── TLS C ──> Java application

Java application
    ── TLS D ──> partner service
```

Labels A, B, C, and D denote independent connections, not a single TLS session spanning every component. The version on A does not prove the version on B or C.

If a segment is designed without TLS, that segment must be documented in the threat model along with the corresponding transport protection decision. Do not label the entire path as end-to-end encrypted just because the user side sees HTTPS.

### 4.2. Both inbound and outbound have policies

Inbound consists of the listeners where the system accepts incoming connections. Outbound consists of the system's clients when calling other services, callbacks, webhooks, or partner APIs.

An organization may lock down TLS configuration at the gateway very well yet still have an HTTP client using a custom configuration, an old connection library, or a job calling a partner under an unapproved profile. These paths must be included in scope if they carry data belonging to protection objectives.

### 4.3. Catalog useful for assigning responsibility

| Field | Meaning |
| --- | --- |
| Connection ID | Identifier of the connection segment to verify |
| Client and TLS terminator | The two endpoints actually performing the handshake |
| Hostname, port, SNI, or listener | How to select the exact configuration to inspect |
| Data traversing | Basis for risk assessment and profile selection |
| Allowed version set | Specific policy for the connection segment |
| Configuration owner | Team responsible for enforcement |
| Evidence | Effective configuration and handshake results |

Different hostnames on the same IP may route to different configurations. A direct access path to the backend can also bypass the intended gateway. Therefore, the exact listeners and actually reachable paths must be checked.

### 4.4. Headers do not prove another TLS session

A header reporting client protocol or version forwarded by a proxy is only valid within a defined trust model. An application cannot treat a caller-sent header as evidence that the handshake met policy.

Even a valid header from a proxy describes information the proxy reports about one connection segment. It does not prove on its own that the proxy-to-backend segment uses the same version.

## 5. Writing testable requirements

### 5.1. An incomplete requirement

```text
The system must use new and secure TLS.
```

This sentence fails to define the version set, listener scope, outcome when a client is incompatible, configuration owner, or evidence to collect. The word "new" also fails to create a stable criterion as runtimes or standard documents change.

### 5.2. A concrete specification for a sample profile

```text
REQ-TLS-VER-01 — Version policy for public listener

For the HTTPS listener of api.example.test:443 in the STANDARD profile,
the system must only complete handshakes using TLS 1.3.

Clients unable to propose an allowed version must not establish an
application data channel on that listener. The system must not switch to
an out-of-policy version or a plaintext connection to continue the request.

The requirement applies to all instances and serving paths of the listener,
including default configurations and SNI-selected configurations within
the inventoried scope.
```

The domain name in the example is illustrative only. A TLS 1.3-only set is the policy of the sample profile; if the product approves a different compatibility profile, that profile's version set must be explicitly stated.

### 5.3. Additional requirements

| ID | Requirement content | Acceptance evidence |
| --- | --- | --- |
| REQ-TLS-VER-02 | Each outbound connection must apply an approved profile; the client must not automatically re-enable out-of-profile versions on error | Client configuration and incompatible peer scenarios |
| REQ-TLS-VER-03 | Gateway/backend segment configurations must be defined independently and not inferred from the upstream connection | Connection catalog and per-segment handshake results |
| REQ-TLS-VER-04 | All listeners in scope must reject versions prohibited by the corresponding policy | Negative tests with a valid test source |
| REQ-TLS-VER-05 | Runtimes failing to satisfy the profile must produce a handled configuration or connection error, not silently use a weaker profile | Lack-of-support results or runtime-policy-constrained results |
| REQ-TLS-VER-06 | Certificate validity and peer identity must still be verified per separate requirements when changing versions | Certificate and hostname check results |
| REQ-TLS-VER-07 | Compatibility exceptions must have scope, owner, expiration date, and retirement plan | Exception records and observation of connections under the exception |
| REQ-TLS-VER-08 | Configuration changes must not introduce listeners or clients outside the approved version set | Effective configuration comparison and post-deployment evidence |

The criterion "all connections use TLS 1.3" is only appropriate when the profile actually mandates it. For a profile allowing both TLS 1.2 and TLS 1.3, each allowed version and the prohibited versions must be tested, rather than marking every TLS 1.2 session as out of contract.

## 6. Negotiation, fallback, and easily misread information

### 6.1. Halt if no common version exists

If the client only allows TLS 1.3 while the peer only supports a different set, the handshake must fail per that profile. The system may report an availability or integration error per contract, but must not switch to a non-compliant connection to hide the error.

A compatibility exception must be pre-approved and tied to a specific connection. "Trying every version until connected" is not a controlled version policy.

### 6.2. Do not confuse the legacy field with the chosen version

In TLS 1.3, the `legacy_version` field may carry the value corresponding to TLS 1.2; version negotiation uses the `supported_versions` extension. Consequently, reading only a legacy field from a message is insufficient to conclude that a TLS 1.3 session is actually TLS 1.2. [RFC 9846, sections 4.2–4.3](https://www.rfc-editor.org/info/rfc9846/)

Evidence should come from handshake results or tools that fully understand the version under test. If analyzing packets, you must know whether the tool displays the record version, compatibility field, or negotiation result.

### 6.3. Do not treat every handshake error as a version error

A handshake can fail due to version mismatch, incompatible cryptographic configuration, untrusted certificate, wrong hostname, or another unmet authentication requirement.

When verifying versions, other conditions must be controlled so results are meaningful. A client incapable of sending a prohibited-version handshake cannot provide evidence that the server rejected that version.

### 6.4. TLS 1.3 does not automatically permit every optimization

0-RTT data has weaker replay protection than normal flows and requires a separate application decision. "TLS 1.3 selected" should not be taken as sufficient to enable early data for every business-impacting operation. [RFC 9846, section 8](https://www.rfc-editor.org/info/rfc9846/)

In a profile not needing this feature, disabling 0-RTT may be specified. If usage is desired, allowed messages, duplicate handling, and feature-specific evidence must be specified; this is an additional requirement, not a condition derived from the version number.

## 7. Java example: restricting and observing a TLS connection

### 7.1. Configure on the exact object performing the handshake

JSSE provides `SSLParameters` to set allowed versions for a connection; parameters must be applied to the object actually using them. Creating a parameter set without attaching it to the socket or client does not change connection configuration. [Java SE 21: SSLParameters](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/SSLParameters.html)

The following example illustrates a verification connection allowing only TLS 1.3, with hostname taken from an identified service catalog. It opens a TCP channel with timeout, retains HTTPS identity checking, and sends no HTTP request:

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.List;
import javax.net.ssl.SNIHostName;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;

public final class TlsVersionProbe {

    private TlsVersionProbe() {
    }

    public static String verifyTls13(String host, int port)
            throws IOException, NoSuchAlgorithmException {

        SSLContext context = SSLContext.getDefault();
        SSLSocketFactory factory = context.getSocketFactory();

        try (Socket tcp = new Socket()) {
            tcp.connect(new InetSocketAddress(host, port), 5_000);
            tcp.setSoTimeout(5_000);

            try (SSLSocket tls = (SSLSocket) factory.createSocket(
                    tcp, host, port, true)) {

                boolean supported = Arrays.asList(tls.getSupportedProtocols())
                        .contains("TLSv1.3");

                if (!supported) {
                    throw new IOException("Runtime does not support TLSv1.3");
                }

                SSLParameters parameters = tls.getSSLParameters();
                parameters.setProtocols(new String[] {"TLSv1.3"});
                parameters.setEndpointIdentificationAlgorithm("HTTPS");
                parameters.setServerNames(List.of(new SNIHostName(host)));
                tls.setSSLParameters(parameters);
                tls.setSoTimeout(5_000);

                tls.startHandshake();

                String negotiated = tls.getSession().getProtocol();
                if (!"TLSv1.3".equals(negotiated)) {
                    throw new IOException("Unexpected negotiated protocol");
                }

                return negotiated;
            }
        }
    }
}
```

`startHandshake()` actively performs the handshake; the result of `SSLSession.getProtocol()` indicates the version name used. This differs from the capability list returned earlier by `getSupportedProtocols()`. [Java SE 21: SSLSocket](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/SSLSocket.html), [Java SE 21: SSLSession](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/SSLSession.html)

### 7.2. Assumptions of the example

The host in the example is a DNS hostname suitable for SNI, not an arbitrary address received from a caller. The runtime's certificate trust source must be configured for the target environment. If the service requires a client certificate, the example needs a context with key material matching that requirement.

The code does not install an accept-all trust manager and does not disable hostname checking to make the test succeed. If peer authentication fails, the root cause must be addressed rather than lowering requirements.

Checking `supported` only detects one lack-of-capability case. A version listed as supported may still not be used due to runtime constraints or cryptographic configuration; the handshake result confirms the specific connection.

### 7.3. Evidence limitations of the example

The probe only shows that one hostname, port, and connection path achieved TLS 1.3 under execution conditions. It does not yet prove the server rejects TLS 1.2, has not inventoried every instance, and does not observe segments behind a TLS terminator.

The example also does not configure the product's server or business HTTP client. If the application uses a connection pool or dedicated HTTP library, the profile must be applied in that component's configuration. A passing verification socket cannot be taken as proof that all business requests traverse the right configuration.

## 8. Designing acceptance criteria

### 8.1. Test both the allowed set and the prohibited set

For a TLS 1.3-only profile, a minimal matrix can be:

| Test client | Expectation for listener | Evidence |
| --- | --- | --- |
| Proposes only TLS 1.3 and other conditions are valid | Handshake succeeds with TLS 1.3 | Negotiation result at client or terminator |
| Proposes only TLS 1.2 | Handshake does not complete | Connection result and evidence request did not reach app handling |
| Proposes only TLS 1.1 or TLS 1.0 | Handshake does not complete | Test source capable of sending proposal and result from target |
| Proposes multiple versions including TLS 1.3 | Completes only with a profile-compliant version | Actual selected version |
| No common version | Connection halts, no fallback outside policy | Observation of both first attempt and retry mechanism if any |

This matrix comes from the illustrative profile, not a requirement for every service. For a compatibility profile allowing TLS 1.2, cases where TLS 1.2 succeeds under approved conditions must be added while still retaining tests for prohibited versions.

### 8.2. Confirm the test source actually proposes the version

A modern TLS client may have old versions disabled at the runtime level. If it fails before sending an appropriate handshake, that result does not prove the target blocked the old version.

Verification records need to distinguish local tool errors, network errors, and rejections by the TLS endpoint. A specialized verification tool in an authorized environment may be needed, capable of proposing the exact version under test.

Do not change the application's production policy to test old versions. Test source capability and target configuration are two independent subjects.

### 8.3. Correct hostname, SNI, and serving address

Connecting directly to an IP with a different SNI or without SNI may select a different listener or default certificate. Evidence must record hostname, port, SNI, path, and test environment.

If IPv4, IPv6, multiple regions, multiple load balancers, or distinct internal access paths exist, which paths are in scope must be determined. Do not infer system-wide uniformity from a single random result via DNS.

### 8.4. Verify at each TLS terminator

```text
Given:
  Users connect to the gateway via TLS.
  The gateway opens a separate connection to the Java application.

When:
  Collect the versions of the user/gateway and gateway/application connections.

Then:
  Each version is checked against its own connection segment's profile.
  A passing result on the first segment does not substitute for the next segment.
  No uncatalogued access path bypasses the intended policy.
```

If TLS terminates at a sidecar or another proxy, evidence must be collected from that exact component. The Java application cannot provide session details it did not directly establish or observe through a designed trust mechanism.

### 8.5. Policy after changes and on existing connections

When disabling a version, requirements must specify when it takes effect for new handshakes. How connection pools and existing connections are handled if they continue to be used during transition must be defined separately.

A profile may require rotating old connections or specifying a drain period. Updating a configuration file alone does not prove active sessions have changed, and an established TLS session does not automatically become another version when configuration is edited.

Session resumption or ticket flows must also be verified against post-change effective requirements. Do not let an optimization mechanism keep using out-of-policy conditions without an explicit decision.

## 9. Compatibility, exceptions, and transition planning

### 9.1. Inventory before narrowing the version set

Operational data on negotiated versions helps identify clients or connections still depending on an old profile. It must be collected from the right terminator and over an observation window representative of infrequent tasks, not just regular requests.

Zero traffic in one hour does not prove a month-end job is compatible. Nor should it be assumed that all clients run the same runtime or are updated at the same time.

### 9.2. Exceptions must have boundaries

An exception record for an existing partner may include:

```text
Connection ID: outbound-partner-report.
Owner: partner integration team.
Scope: exact approved hostname and port of the partner.
Temporary profile: version set approved for this connection.
Rationale: confirmed peer capabilities and business need.
Expiration: a specific approved date.
Plan: upgrade peer, verify target profile, and close exception.
Observation: count of connections using temporary profile and related handshake errors.
```

Do not replace a narrow exception by opening every version across the entire service. If data or risk does not permit maintaining compatibility, a compliant integration method must be chosen or the connection halted; availability needs do not automatically grant permission to reduce protection.

### 9.3. Bounded rollout and rollback

Configuration can be rolled out per endpoint group to catch compatibility errors, provided each step still satisfies the approved policy for that group. Monitoring handshake errors needs to separate version errors from certificate, network, or other configuration errors.

The rollback plan must specify the exact configuration scope permitted to be restored. Do not use a blanket rollback that could re-enable prohibited versions or skip-peer-verification mechanisms just to restore connection success rates.

If a policy change halts an integration, sufficient information is needed to remediate at the right peer or right profile. Generic error messages must not hide that a client silently fell back outside policy.

### 9.4. Controlling configuration drift

An old instance, default listener, or dedicated health/management path may retain a different configuration. How configuration drift is detected and fixed must be defined within requirements scope, especially after scaling or recovering from old templates.

Deployment artifacts and infrastructure configs must carry the right profile. A manual change on one machine does not prove new machines will be spawned with the same policy.

## 10. Observability and responsibility assignment

### 10.1. Observe the necessary data

Metrics may include session counts by negotiated version, handshake failures by cause category, listener, and applied profile. The objective is detecting out-of-policy versions and tracking compatibility dependencies.

There is no need to log payloads, session keys, or secrets to know the TLS version. If collecting handshake debug logs for investigation, scope, data volume, and access rights must be controlled per corresponding operational requirements.

Proxy-reported data must have a trusted origin. An aggregate gateway metric does not substitute for verifying application outbound configuration.

### 10.2. Each connection segment has an owner

| Component | Typical responsibility |
| --- | --- |
| Security and architecture team | Approve profiles, rationales, and exception boundaries |
| Edge infrastructure team | Configure public listeners and edge-owned TLS terminators |
| Internal platform team | Configure TLS between proxies, load balancers, and internal services |
| Java application team | Apply profiles to application-owned connectors or TLS clients |
| Integration team | Confirm peer capabilities and manage partner transition plans |
| Verification team | Collect evidence for allowed set, prohibited set, and actual paths |

Assigning ownership by enforcement boundary helps avoid the situation where the application team assumes the gateway already protects every connection, while the infrastructure team assumes outbound client configuration is outside verification scope.

## 11. Conclusions to avoid

### 11.1. "HTTPS exists, so TLS version requirements are met"

HTTPS proves an access path uses TLS when connected properly, but does not indicate the version set the server still accepts or all internal segments. Evidence per profile and connection catalog is required.

### 11.2. "Adding TLS 1.3 makes old versions disappear automatically"

Enabling an additional version does not mean disabling other versions. The enabled list and negative test results answer the deprecation requirement.

### 11.3. "An HTTP header can reject old TLS for the current request"

Application response headers can only reach the client after earlier layers have processed enough to exchange HTTP. They do not alter version configuration at the handshake point. Browser policies at the HTTP layer serve different objectives and do not automatically configure all TLS listeners.

### 11.4. "TLS 1.3 makes every other configuration safe"

Version is one dimension of a profile. Wrong-peer certificates, overly broad trust stores, missing client authentication, or a misused feature still require separate evaluation.

### 11.5. "One passing scan is permanent evidence"

Verification results are tied to a point in time, path, and effective configuration. Changing proxies, runtimes, TLS providers, deployment templates, or client libraries can all alter behavior.

Requirements must define which types of changes trigger re-verification, rather than archiving an initial report and assuming policy remains true forever.

## 12. Sample requirement record

A short record for a system-controlled listener can be written as:

```text
Connection ID: public-api-primary.
Endpoints: supported clients and public gateway.
Target: inventoried hostname, port, and listener set.

Objective:
  Only allow establishing application channels using profile-approved versions.

Illustrative STANDARD profile:
  Allowed set is TLS 1.3.
  No fallback to other versions or plaintext when connection fails.
  Certificate and peer identity checks remain active per separate requirements.

Scope:
  All instances and serving paths belonging to the listener.
  Gateway/backend segments and outbound connections have independent records.

Acceptance:
  Compliant TLS 1.3 clients complete handshake with the exact version.
  Clients proposing only out-of-profile versions fail to establish a channel.
  Test source is capable of performing the test with correct hostname/SNI.
  Observe both effective configuration and handshake results post-deployment.

Lifecycle:
  Exceptions have owners and expiration dates.
  Runtime, terminator, or profile changes require re-verifying affected scope.
```

TLS version requirements achieve their objective when each connection segment negotiates only within the approved set and does not automatically downgrade protection to continue transmitting data. Evidence must connect policy, effective configuration, and handshake results of the exact two connection endpoints, instead of relying solely on the HTTPS label or library capabilities.
