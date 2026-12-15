# HTTP-Redirect, HTTP-POST, and Supported Bindings

In SAML, knowing the contents of an `AuthnRequest` or `Assertion` is not enough to implement login. Both parties must also agree on the **binding**: how the message is packaged, transported over HTTP, and signed.

An integration can send a login request via HTTP-Redirect and receive the result via HTTP-POST. This is a normal combination, not a conflicting configuration. Conversely, if a receiver decodes a message using the wrong binding, the system can fail before even checking identity.

This lesson explains common bindings, how to read them in metadata and messages, and how to confirm compatibility when Keycloak acts as an IdP or SP. The content applies generally to SAML applications, regardless of language or framework.

## 1. How does binding differ from protocol and profile?

Three layers can be separated to avoid confusion:

| Layer | Question answered | Examples |
|---|---|---|
| Protocol | What does the message say? | `AuthnRequest`, `Response`, `LogoutRequest` |
| Binding | By what mechanism is the message transported? | HTTP-Redirect, HTTP-POST, HTTP-Artifact |
| Profile | How are components combined into a use case? | Web Browser SSO |

A binding does not by itself decide every security requirement. Even with HTTP-POST, a message whose signature, Audience, or validity window has not been verified does not become valid merely because it was POSTed to the right endpoint.

Similarly, the SAML standard defining a binding does not mean every product supports that binding for every message and every role. Keycloak's capabilities must be verified against the actual version, configuration, and partner.

## 2. HTTP-Redirect: transporting messages via URL

The HTTP-Redirect binding is commonly used for `AuthnRequest` and certain logout messages in browser-based flows.

Conceptual example:

```http
HTTP/1.1 302 Found
Location: https://sso.example.org/realms/workforce/protocol/saml?SAMLRequest=ENCODED_MESSAGE&RelayState=OPAQUE_STATE&SigAlg=ENCODED_ALGORITHM&Signature=ENCODED_SIGNATURE
```

The browser receives the redirect and sends a GET to the IdP endpoint. The SAML message resides in the query string, not in a GET request body.

### 2.1. Message packaging chain

With the standard encoding defined for the HTTP-Redirect binding, an `AuthnRequest` goes through the following chain:

```text
Message XML
  → DEFLATE compression in the format specified by the binding
  → Base64
  → URL parameter encoding
  → SAMLRequest parameter
```

A common mistake is assuming this binding's DEFLATE is interchangeable with any format named "zlib" or "gzip." The library must use the exact format required by SAML HTTP-Redirect.

Common parameters:

| Parameter | Role |
|---|---|
| `SAMLRequest` | Carries the encoded request message |
| `SAMLResponse` | Carries the response message if the use case and binding allow |
| `RelayState` | Carries context that needs to be preserved across steps |
| `SigAlg` | Identifies the algorithm when using binding query signatures |
| `Signature` | Signature over the parameter string per binding rules |

Do not infer that because the binding defines both `SAMLRequest` and `SAMLResponse`, every response type in every profile should be sent via Redirect. Follow the profile and both parties' capabilities; in common Web Browser SSO, responses containing assertions are usually transported via POST or another suitable mechanism like Artifact.

### 2.2. Redirect binding signatures

The query signature of the HTTP-Redirect binding differs from an XML signature embedded inside a document.

Conceptually, the signed data consists of the present parameters in the specified order:

```text
SAMLRequest=<encoded value>
&RelayState=<encoded value, if present>
&SigAlg=<encoded value>
```

If the message is a response, the corresponding component uses `SAMLResponse`. The `Signature` value is computed over the string to be signed and placed into the URL per binding rules.

This leads to practical requirements:

- Do not decode and re-encode the query differently before verification.
- Do not change the order or representation of parts participating in the signed string.
- Do not treat an arbitrary XML signature as an automatic substitute for the query signature required by the receiver.
- Verify using the partner's trusted key and an algorithm allowed by policy.

Proxies or intermediate tools that alter the query can invalidate the signature even if the decoded XML content still looks identical.

### 2.3. Operational limits and risks

URLs have practical limits across browsers, proxies, WAFs, and servers. There is no single length limit guaranteed by every component.

Large messages or long `RelayState` values can cause URL-too-long errors, truncated parameters, or blocks. Do not solve this by dropping signatures or skipping partner-identification checks.

Query strings can also appear in access logs, monitoring tools, or browsing history. Avoid logging full SAML parameters and do not place unnecessary sensitive data in `RelayState`.

## 3. HTTP-POST: transporting messages in the form body

The HTTP-POST binding is commonly used to transport the SAML Response from the IdP to the SP's ACS. It can also be used for `AuthnRequest` if both parties support and agree on it.

The IdP typically returns an HTML page with an auto-submitting form:

```html
<form method="post" action="https://expense.example.org/saml/acs">
  <input type="hidden" name="SAMLResponse" value="BASE64_ENCODED_XML">
  <input type="hidden" name="RelayState" value="OPAQUE_STATE">
  <button type="submit">Continue</button>
</form>
```

In real deployments, the form is typically submitted automatically. The button in the example illustrates the mechanism and can serve cases needing interaction; this is not a complete login page.

### 3.1. Message packaging chain

For the standard HTTP-POST binding:

```text
Message XML
  → Base64
  → SAMLRequest or SAMLResponse form field value
  → POSTed to the corresponding endpoint
```

**Do not apply the Redirect binding's DEFLATE step to standard POST binding messages.** If a tool always attempts to decompress every `SAMLResponse`, it can fail on a completely valid POST message.

The body is typically sent as form data. The application must use an appropriate handler to read the form and verify the SAML message, rather than treating it like an arbitrary JSON API.

### 3.2. XML signatures in the POST binding

In common POST deployments, SAML signatures are represented as XML Signatures inside the `Response`, `Assertion`, or corresponding message, per integration policy.

Clearly determine:

- Whether the SP requires signing the `Response`, the `Assertion`, or a specific combination.
- Which element the IdP is signing.
- Whether the SP verifies the exact element it actually uses to authenticate the user.
- Whether keys, algorithms, and acceptance conditions match on both sides.

Merely seeing a `Signature` element in XML is insufficient to conclude it is secure. Use a maintained SAML library configured for proper verification, rather than writing a custom XML verifier or picking an Assertion not bound to the verified signature.

Redirect query fields `SigAlg` and `Signature` are not fields that standard HTTP-POST binding uses in the same way by default. Other similarly named mechanisms or variants like SimpleSign must not be treated as equivalent without explicit agreement and support.

### 3.3. POST does not make the message secret from the browser

A SAML Response passing through the browser can still be observed by the person operating the browser or developer tools. An HTML `hidden` field only hides it from the ordinary UI, not encryption.

HTTPS protects the transport channel. Signatures protect integrity and origin under the trust model. Assertion encryption, if used, serves a different goal. Do not use these concepts interchangeably.

POST also has body size limits, form limits, and WAF controls. Base64 increases size compared to raw binary data, so moving out of the URL does not mean size no longer matters.

## 4. Comparing Redirect and POST

| Aspect | HTTP-Redirect | Standard HTTP-POST |
|---|---|---|
| Where message is carried | URL query string | Form field in body |
| How browser transfers it | Follows redirect and sends GET | Submits POST form |
| Common packaging | DEFLATE, Base64, URL encoding | Base64 XML in form |
| Signature usually inspected | Binding query signature | XML Signature per SAML policy |
| Common usage | `AuthnRequest`, certain logout messages | SAML Response to ACS; can be used for requests |
| Notable limits | URL length and query mutations | Body size, form limits, and endpoint policies |
| Risk of data appearing in logs | Query is easily recorded by access logs | Body may still be logged if configured that way |
| Confidentiality from browser | Not inherently provided | Not inherently provided |

Choosing a binding must be based on profile, metadata, partner capability, and security policy. Do not pick solely on the intuition that GET is "lighter" or POST is "automatically safer."

## 5. Requests and responses can use different bindings

A very common configuration:

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as SP Application
    participant K as Keycloak IdP
    B->>S: Login request
    S-->>B: Redirect containing SAMLRequest
    B->>K: GET to SSO endpoint
    K->>K: Process AuthnRequest and authenticate
    K-->>B: HTML form containing SAMLResponse
    B->>S: POST to ACS
    S->>S: Verify response/assertion
    S-->>B: Application session
```

`AuthnRequest` can request the response binding via the `ProtocolBinding` attribute:

```xml
<samlp:AuthnRequest
    xmlns:samlp="urn:oasis:names:tc:SAML:2.0:protocol"
    xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"
    ID="_binding-example-001"
    Version="2.0"
    IssueInstant="2026-11-30T03:00:00Z"
    Destination="https://sso.example.org/realms/workforce/protocol/saml"
    AssertionConsumerServiceURL="https://expense.example.org/saml/acs"
    ProtocolBinding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST">
  <saml:Issuer>urn:example:expense:prod</saml:Issuer>
</samlp:AuthnRequest>
```

Signature is omitted in the example. If policy requires signing the request, it must be done according to the actual binding used to send it.

`ProtocolBinding` in the example indicates the desired binding for the response. It does not mean this `AuthnRequest` itself must be sent via POST.

The IdP must still validate the ACS and binding choice based on trust configuration. Never accept an arbitrary target destination merely because it appeared in `AuthnRequest`.

## 6. Reading bindings in metadata

Metadata publishes endpoints alongside their corresponding bindings. For example, an IdP publishing two ways to receive requests at the same URL:

```xml
<md:SingleSignOnService
    xmlns:md="urn:oasis:names:tc:SAML:2.0:metadata"
    Binding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect"
    Location="https://sso.example.org/realms/workforce/protocol/saml" />

<md:SingleSignOnService
    xmlns:md="urn:oasis:names:tc:SAML:2.0:metadata"
    Binding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST"
    Location="https://sso.example.org/realms/workforce/protocol/saml" />
```

Having the same URL does not mean having the same HTTP method or the same decoding chain. The handler must distinguish by request and binding.

An SP can publish an ACS accepting POST:

```xml
<md:AssertionConsumerService
    xmlns:md="urn:oasis:names:tc:SAML:2.0:metadata"
    Binding="urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST"
    Location="https://expense.example.org/saml/acs"
    index="0"
    isDefault="true" />
```

When metadata contains multiple endpoints:

- Do not just copy the first endpoint while ignoring the `Binding` attribute.
- Check selection by `index`, defaults, and product configuration.
- Distinguish `SingleSignOnService`, `AssertionConsumerService`, and `SingleLogoutService`.
- Do not take a logout binding as proof that login supports the same combination.

The snippets above are illustrative elements only, not complete metadata documents for import.

## 7. Confirming supported bindings in Keycloak

HTTP-Redirect and HTTP-POST are the foundational bindings commonly seen in Keycloak SAML integrations. However, each message direction and each role must still be verified.

A compatibility matrix should look like:

| Use case | Keycloak role | What must be confirmed |
|---|---|---|
| Application sends AuthnRequest | IdP | Published receiving binding, signature requirement, and endpoint |
| Keycloak returns result to application | IdP | Response binding, valid ACS, signing or encryption policy |
| Keycloak sends request to external IdP | SP in broker | Binding accepted by external IdP and broker request configuration |
| External IdP returns result to Keycloak | SP in broker | Response binding accepted by broker and registered ACS |
| Single Logout | IdP or SP depending on relationship | Separately supported logout binding and endpoint |
| Artifact or special profiles | Depends on relationship | Exact version, role, endpoint, and partner support |

When the deployed version is unknown, this cannot be treated as a certified feature list for a specific server. Use metadata published by the actual system, version-specific documentation, and compatibility tests.

### 7.1. Client configuration when Keycloak is the IdP

In a SAML client, options can relate to bindings, processing URLs, per-binding ACS, and signature policies.

If the UI has an option like **Force POST Binding**, read its exact effect in the version in use. Do not assume that an option forcing POST turns every request, response, and logout message on both sides into POST.

After configuration changes, inspect actual requests and responses. Values shown in the UI are not enough to prove the application side uses the same choice.

### 7.2. Broker configuration when Keycloak is the SP

Keycloak must send requests using a binding supported by the external IdP, while providing an ACS and response binding it can accept in that relationship.

Options for request binding and response binding can be distinct settings. Do not mechanically copy an option from a SAML client to a SAML identity provider because the roles have reversed.

Changing bindings requires coordination on both sides, especially when signature policies or receiving endpoints also change.

## 8. HTTP-Artifact and other mechanisms

### 8.1. Artifact transfers a reference instead of the full assertion through the browser

With HTTP-Artifact, the browser carries a reference value, typically in the `SAMLart` parameter, instead of carrying the entire assertion content as in standard POST.

A simplified model:

```text
IdP creates authentication result and artifact
  → browser passes artifact to SP
  → SP calls artifact resolution service over a server-side channel
  → SP receives and verifies the corresponding SAML message
```

This mechanism introduces an additional server-to-server communication path. The browser being able to open the login page does not prove the SP can reach the Artifact Resolution Service.

Factors to evaluate include:

- Resolution endpoint published in metadata.
- Authentication and protection of resolution messages per policy.
- HTTPS, DNS, and firewalls between servers.
- Expiration, replay protection, and binding artifacts to the right partner.
- Timeouts, retries, and impact when the resolution service is unavailable.

An artifact is still sensitive data that can participate in an authentication flow; do not treat it as harmless just because it is short and contains no human-readable XML.

Support for Artifact in Keycloak must be verified for the specific version and role, alongside partner SP or IdP support. Do not enable a mode solely because the UI has a similar-sounding name without verifying the entire flow.

### 8.2. SOAP and PAOS are not arbitrary replacements for browser bindings

SAML includes bindings or profiles using SOAP, PAOS, and other mechanisms. SOAP can appear in a server-side exchange path like artifact resolution; PAOS applies to specialized client cases.

The presence of a SOAP component in a system does not prove Keycloak supports every SAML operation over SOAP. Likewise, an ordinary web application does not automatically become a client for a specialized profile just by changing a URL.

Check separately:

- Intended profile.
- Role of each party.
- Message type.
- Binding and endpoint supported by the product.
- Authentication, signature, and error-handling mechanisms of that exchange path.

For typical Web Browser SSO integrations, start from combinations published and clearly tested by both parties. Do not extrapolate a list of standard bindings into a list of capabilities of the running Keycloak version.

## 9. RelayState must be managed as flow state

`RelayState` typically helps the SP remember which resource the user wanted to return to or correlate the response with application context.

An appropriate design uses a short, unpredictable reference token tied to securely stored, expiring application-side state. Do not put full user profiles or arbitrary long URLs into this value.

Binding specifications place a limit on `RelayState`; the 80-byte limit should be considered in compatibility designs, even when some real-world products accept longer values.

Important notes:

- With Redirect query signatures, a present `RelayState` must be included in the signed string per binding rules.
- In standard POST, an XML signature does not automatically protect a `RelayState` field outside the XML.
- The application must protect and validate state per design, never trusting arbitrary returned values.
- If `RelayState` influences the post-login URL, allow only targets conforming to policy.
- Do not use `RelayState` to replace request correlation, Audience, or Destination checks.

A response with a matching `RelayState` does not mean the assertion is valid; conversely, a valid assertion does not allow the application to redirect to any target suggested by `RelayState`.

## 10. Networks, proxies, and browsers can alter bindings

### 10.1. For Redirect

Verify whether proxies and WAFs:

- Allow the required query length.
- Preserve parts participating in signature verification verbatim.
- Do not drop parameters during redirects.
- Do not log SAML data unintentionally.

Double encoding, altered whitespace representation, or reconstructed queries are often hard to spot if you only inspect the decoded XML.

### 10.2. For POST

Verify:

- ACS accepts the right HTTP method and form content type.
- Body size limits accommodate measured messages.
- WAF does not block valid SAML content due to ill-suited rules.
- Proxy does not redirect POST to another path in a way that drops the body.
- Application protection mechanisms allow the SAML handler to receive verified messages properly.

Do not disable CSRF or WAF entirely to fix one endpoint. Apply configurations supported by your library and product for the exact SAML flow, with proper scoping.

### 10.3. Cross-site POST does not mean a JavaScript CORS call

A browser can submit a SAML form to another website during navigation. That does not mean a JavaScript script needs to read a cross-origin response.

Therefore, adding CORS arbitrarily usually fails to solve the real cause of a broken SAML form. Inspect the actual request, HTTP status, session cookies, and handler configuration.

Cookie policies, including `SameSite`, can affect state persistence across cross-site flows. How to handle this must match your library and session architecture; do not weaken global cookie policies by default as a blanket fix.

## 11. Decoding for diagnostics is not verifying for login

In test environments, messages can be decoded to cross-check Issuer, Destination, ACS, and bindings. Distinguish two operations:

- **Transport decoding:** turning a query or form field into readable XML.
- **Security verification:** checking signatures, keys, validity windows, partner identities, request correlation, and replay protection.

A tool that displays pretty XML does not prove a message is valid.

Conceptual decoding chain:

```text
Redirect:
  take exact query value
  → handle URL encoding at the appropriate layer, without arbitrary repetition
  → Base64 decode
  → decompress using exact Redirect format
  → read XML with a safe tool

POST:
  read form properly
  → Base64 decode SAMLRequest or SAMLResponse field
  → read XML with a safe tool
```

If an HTTP library has already URL-decoded the form or query, do not URL-decode again without knowing which layer the data is at.

XML readers and decompression tools also need size limits and safe data-processing configurations. Do not put real SAML data onto unapproved public decoding websites; responses can contain personal information and still-valid authentication data.

## 12. Binding compatibility testing workflow

### Step 1: Record environment and versions

Identify whether Keycloak is IdP or SP, the partner product, versions, and profile used. Do not write only "SAML 2.0" because that does not specify the supported binding combination.

### Step 2: Cross-check metadata

Read the bindings of SSO endpoints, ACS, and logout endpoints per needed features. Confirm metadata came from the right environment and a trusted source.

### Step 3: Lock in a clear combination

Example:

```text
Request:
  SP → Keycloak IdP
  HTTP-Redirect
  AuthnRequest must be signed per policy

Response:
  Keycloak IdP → SP ACS
  HTTP-POST
  Sign Response/Assertion per specific agreement
```

Which elements are signed must be stated clearly, rather than writing vaguely "enable SAML signature."

### Step 4: Observe the real flow

Check HTTP method, endpoint, parameters, binding, and messages using test data. Confirm `ProtocolBinding`, metadata, and actual responses do not contradict each other.

### Step 5: Test intentional failures

Test authorized cases in a test environment:

- Request sent to an endpoint not supporting that method.
- Message with incorrect encoding chain.
- Missing or invalid signature per policy.
- ACS outside the permitted list.
- Message exceeding configured size limits.
- Request with query altered by a proxy.

If modifying a signed message, determine whether failure stems from the signature or another condition. Do not treat a single generic rejection as proof that every check was verified independently.

### Step 6: Operational checks

Verify timeouts, body or URL limits, redacted logs, and behavior when nodes or proxies change. If using Artifact, add checks for server-side connectivity and replay protection per design.

## 13. Diagnosing errors by binding

| Symptom | What to inspect |
|---|---|
| `SAMLRequest` fails to decode after Redirect | URL encoding, Base64, and DEFLATE format |
| Decompressing POST `SAMLResponse` fails | Is Redirect decompression mistakenly being applied? |
| Redirect signature invalid yet XML is readable | Signed query string, encoding, parameter order, and proxy modifications |
| POST signature invalid | Signed XML element, trusted key, algorithm, and XML processing |
| URL too long error | Request size, `RelayState`, and intermediary component limits |
| ACS returns 405 or missing form field | Method, binding, endpoint, and middleware |
| SSO request succeeds but response lands in wrong place | `ProtocolBinding`, ACS, and IdP-side endpoint selection |
| Fails only at logout step | Logout binding and endpoint, separate from login settings |
| Artifact arrives but login fails | Server-side resolution channel, endpoint, authentication, and expiration |
| Added CORS yet still loops | Check form navigation, cookies, state, and actual SAML error |

When troubleshooting, fix the exact layer with the error. Do not drop signature, Audience, or Destination checks to compensate for a transport or proxy configuration issue.

## 14. Design exercise

An SP sends `AuthnRequest` via HTTP-Redirect to Keycloak. In the request, `ProtocolBinding` requests HTTP-POST. The ACS only accepts POST forms. The SP's proxy redirects every request from `/saml/acs` to `/saml/acs/`, and a diagnostic tool automatically tries to decompress every `SAMLResponse` field. The system fails after the user authenticates successfully at Keycloak.

Complete the following:

1. Explain why a Redirect request with a POST response is a valid configuration.
2. State the correct decoding chain for each direction.
3. Distinguish the request's query signature from the response/assertion's XML signature.
4. Point out the two issues in the proxy and diagnostic tool that need investigation.
5. List the values to cross-check in metadata and `AuthnRequest`.
6. Design a test verifying that the ACS only accepts responses with the right target, right binding, and right policy.
7. State what additionally must be verified if switching to Artifact.

A sound design must align transport, destination, and verification mechanisms in each direction. The browser passing through the login page proves only part of the flow; the SP may create a session only after the final message has been properly processed and verified.