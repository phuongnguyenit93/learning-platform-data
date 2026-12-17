# Inspecting Handshakes with openssl s_client and curl

When an HTTPS or mTLS connection fails, you must pinpoint which step failed: name resolution, TCP connection, TLS negotiation, certificate selection, chain and identity verification, client authentication, or post-handshake HTTP handling. Two useful command-line tools for this are `openssl s_client` and `curl`.

`openssl s_client` lets you directly observe details of the TLS handshake, certificates sent by the server, verification details, and negotiated parameters. `curl` tests the connection from a practical HTTP client's perspective, including TLS, hostname verification, client certificates if provided, and HTTP responses. Combining both tools narrows down faults without relaxing security policies to force connections to succeed.

This lesson falls under certificate authentication and TLS security in general, independent of programming language or deployment platform.

## 1. Preparation Before Testing

First, identify the exact connection target and expected conditions:

- DNS name or IP address of the service.
- TCP port, typically `443` for HTTPS.
- Server name to send in SNI.
- DNS name or IP to verify in the certificate.
- Permitted TLS versions.
- Root CA or internal CA to trust, if not using the default trust store.
- Whether the connection requires a client certificate (mTLS).
- Whether ALPN, such as HTTP/2 (`h2`), is required.
- Which network the client runs in, and whether a proxy or TLS-inspecting appliance sits in between.

Check tool versions and TLS backends before comparing outputs across machines:

```sh
openssl version -a
curl -V
```

`curl -V` shows the curl version, underlying TLS library/backend, and compiled features. Two machines running the same curl version with different TLS backends may differ in trust stores, supported algorithms, and error reporting.

Ensure the system clock is accurate. Wrong time can cause certificates to be evaluated as not yet valid or expired, and skew freshness evaluation of revocation status data.

## 2. Basic Handshake Inspection with openssl s_client

Basic command:

```sh
openssl s_client \
  -connect service.example:443 \
  -servername service.example \
  -showcerts \
  -verify_return_error \
  -verify_hostname service.example
```

Option meanings:

- `-connect`: target address and TCP port.
- `-servername`: SNI name sent in ClientHello. Essential when a server hosts multiple domains on the same IP address.
- `-showcerts`: prints the certificates sent by the server during the handshake.
- `-verify_return_error`: instructs s_client to abort upon certificate verification errors instead of printing an error and continuing.
- `-verify_hostname`: verifies the expected DNS name against the server certificate.

When testing an IP address, use the matching IP verification option, e.g., `-verify_ip 192.0.2.10`, and ensure the certificate carries an appropriate IP SAN. Never substitute Common Name string matching for IP verification.

If using a custom CA, supply the verified CA bundle path:

```sh
openssl s_client \
  -connect service.example:443 \
  -servername service.example \
  -CAfile /path/to/approved-ca-bundle.pem \
  -verify_return_error \
  -verify_hostname service.example
```

Use CA bundles only from trusted administrative sources. Never add an unknown CA to a trust store just to make a test command pass.

### Reading Key Output

Depending on the OpenSSL version, output may contain fields similar to:

```text
Protocol  : TLSv1.3
Ciphersuite: TLS_AES_256_GCM_SHA384
Peer certificate: ...
Verification: OK
Verify return code: 0 (ok)
```

This is an illustrative example; field names and layout vary by version. Check:

- Negotiated TLS version.
- Selected cipher suite.
- Peer certificate and sent chain.
- Path and hostname verification results.
- Handshake alerts or errors.
- Selected ALPN, if any.

`Verify return code: 0 (ok)` indicates the verification performed by that command succeeded under the current trust configuration. It does not prove the application has authorization to access resources, nor does it replace inspecting configurations and policies on other components.

## 3. Understanding the -showcerts Option

`-showcerts` displays the list of certificates sent by the peer during the handshake. This helps check whether the server sends the leaf certificate and required intermediate CAs.

However, the sent list is not synonymous with the final trust path constructed by OpenSSL. Trust anchors normally come from the local trust store and are typically not sent by the server. Therefore:

- Seeing an intermediate certificate in the output does not prove it is trusted.
- Not seeing a root CA in the server-sent list is not necessarily an error; servers normally do not need to send the root CA.
- A chain might be built using intermediates already present in the trust store or another source.
- Read verification results alongside the certificate list; never draw conclusions purely from the number of printed certificates.

If the chain is invalid, inspect issuer/subject, signatures, validity, Basic Constraints, Key Usage, Name Constraints, and trust anchor. For internal CAs, confirm the used CA bundle is the right version and from an approved channel.

## 4. Testing SNI and Server Identity

One IP address can serve multiple virtual hosts. SNI lets the client signal the desired service name in ClientHello so the server picks the right certificate.

For example, when testing `service.example` at a specific IP, still pass the service name as SNI:

```sh
openssl s_client \
  -connect 203.0.113.10:443 \
  -servername service.example \
  -verify_return_error \
  -verify_hostname service.example
```

If `-servername` is omitted, the server may return the listener's default certificate. That default certificate may not match the service name even when the server holds the proper certificate for that virtual host.

Check the following:

1. Does the SNI sent by the client match the expected hostname?
2. Does the returned server certificate carry a DNS SAN matching the target name or a valid wildcard?
3. If connecting by IP, does the certificate carry a matching IP SAN?
4. Is the listener or virtual host configured with the right certificate?
5. Does any proxy or gateway alter SNI or terminate TLS in between?

SNI only helps the server select a certificate; it does not replace client verification of the target name. Clients must still verify the certificate represents the expected hostname or IP.

## 5. Restricting Tests by TLS Version

You can force s_client to test a specific version to isolate compatibility:

```sh
openssl s_client -connect service.example:443 -servername service.example -tls1_2 -verify_return_error -verify_hostname service.example
openssl s_client -connect service.example:443 -servername service.example -tls1_3 -verify_return_error -verify_hostname service.example
```

If one version succeeds and the other fails, compare policies and capabilities on both sides. Never conclude the succeeding version should be used if it falls below the security baseline required by your organization.

Parameter groups to test individually:

- Permitted cipher suites.
- Supported signature schemes for handshake signatures.
- Signing algorithms on certificates in the chain.
- Supported groups and curves.
- Certificate key type, key size, and parameters.
- Policies of providers or key protection devices.

In TLS 1.3, cipher suites do not determine the certificate key type or signature scheme. Do not change cipher suites alone when the actual failure lies in signature schemes or selected certificates.

## 6. Testing ALPN

ALPN (Application-Layer Protocol Negotiation) allows peers to agree on an application protocol over the TLS channel, such as HTTP/2 or HTTP/1.1.

Instruct s_client to propose protocols:

```sh
openssl s_client \
  -connect service.example:443 \
  -servername service.example \
  -alpn h2,http/1.1 \
  -verify_return_error \
  -verify_hostname service.example
```

Output may show the selected ALPN protocol. If the TLS handshake succeeds without a common application protocol, errors may surface in post-handshake protocol handling or the client may behave unexpectedly. Distinguish ALPN mismatches from certificate verification errors.

## 7. Requesting and Inspecting OCSP Stapling

The `-status` option requests the server to send a stapled OCSP response if supported:

```sh
openssl s_client \
  -connect service.example:443 \
  -servername service.example \
  -status \
  -verify_return_error \
  -verify_hostname service.example
```

Observe whether the server sends an OCSP response and whether it parses cleanly. "No OCSP response" does not automatically prove the certificate is revoked; the server might not enable stapling or the deployment path might not supply one. If policy mandates stapling, test that requirement explicitly.

A stapled OCSP response must also be verified for signature, responder, target certificate, and `thisUpdate`/`nextUpdate` timestamps. Stapling does not replace verifying certificate chain, identity, or validity.

## 8. Testing Client Authentication (mTLS)

When the server requires a client certificate, supply the matching certificate and key to s_client:

```sh
openssl s_client \
  -connect mtls.example:443 \
  -servername mtls.example \
  -cert /path/to/client-cert.pem \
  -key /path/to/client-key.pem \
  -CAfile /path/to/approved-server-ca.pem \
  -verify_return_error \
  -verify_hostname mtls.example
```

Items to confirm:

- Client certificate is selected and sent during the handshake.
- Certificate chains to a trust anchor accepted by the server.
- EKU fits client authentication per profile, typically `clientAuth` if required.
- KU permits the actual cryptographic operation; signature-based authentication typically requires `digitalSignature` when KU is present and policy applies.
- Matching private key is accessible and produces the CertificateVerify signature.
- Server verifies client identity and maps it to the right principal.
- Application authorization policy permits the attempted action.

If the private key is encrypted, OpenSSL may prompt interactively for a passphrase. Never place passphrases on command lines, in scripts, logs, or shell history. Never copy production private keys onto diagnostic hosts solely to test connections; prefer test keys or securely managed signing mechanisms.

## 9. Testing HTTPS with curl

Basic command:

```sh
curl -v --connect-timeout 5 --max-time 20 https://service.example/
```

`-v` prints verbose connection and TLS details. `--connect-timeout` bounds connection establishment time and `--max-time` bounds total operation time.

Observe:

- IP address curl connects to.
- SNI or hostname derived from the URL.
- TLS backend and certificate verification outcome.
- TLS version, cipher, and ALPN if surfaced by the backend.
- HTTP response after TLS finishes.

A curl command can fail prior to TLS due to DNS or TCP; it can also complete the TLS handshake yet receive HTTP 401, 403, or 404. These are distinct failure layers.

### Using an Approved Internal CA

```sh
curl -v --cacert /path/to/approved-ca-bundle.pem https://service.internal.example/
```

`--cacert` specifies the CA bundle used to verify the peer. Confirm the CA file comes from the right source and scope. If curl uses a TLS backend with its own trust store, results may differ from other tools or applications.

### Testing a Specific IP While Preserving Hostname

```sh
curl -v --resolve service.example:443:203.0.113.10 https://service.example/
```

`--resolve` maps a hostname and port to a specified IP for that invocation. The URL keeps the hostname, so curl sends SNI and verifies identity against that hostname. This is useful for testing a specific node or address without altering DNS configs.

Do not replace the hostname in the URL with an IP address if the goal is testing hostname-based certificate verification, unless intentionally testing IP SANs.

## 10. Testing mTLS with curl

If the service requires a client certificate:

```sh
curl -v \
  --cert /path/to/client-cert.pem \
  --key /path/to/client-key.pem \
  --cacert /path/to/approved-server-ca.pem \
  https://mtls.example/
```

If certificate and key are packaged in a format supported by curl, you may need to specify the corresponding certificate type. Check `curl -V` and the TLS backend documentation for supported formats.

Distinguish failures:

- Omitting client certificate when server requires it: server may reject the handshake.
- Certificate untrusted by server's CA: server-side verification fails.
- Certificate with wrong EKU/KU or wrong identity: server rejects per policy.
- Unreadable or mismatched private key: curl may report a local client certificate error before or during handshake.
- Certificate accepted yet principal lacks permission: TLS succeeds, then the application returns an authorization error.

Never share private key files or passphrases in bug reports. For reproduction, use narrow-scope test certificates and keys.

## 11. Restricting TLS Versions with curl

Restrict TLS versions to compare:

```sh
curl -v --tlsv1.2 --tls-max 1.2 https://service.example/
curl -v --tlsv1.3 --tls-max 1.3 https://service.example/
```

Depending on curl version and TLS backend, flag support varies. `--tlsv1.2` sets the minimum to TLS 1.2 in many curl builds; combine with `--tls-max 1.2` to cap at TLS 1.2 when testing that exact version. Do the same for TLS 1.3 if supported by your curl/backend.

If only one version fails, check peer policies and compatibility. Never re-enable deprecated TLS versions or algorithms just to make a test pass.

## 12. Checking OCSP Stapling Status with curl

Some curl backends support `--cert-status` to request and verify OCSP stapling:

```sh
curl -v --cert-status https://service.example/
```

Depending on backend, the command may error if the server omits a stapled response or sends an invalid one. If unsupported, curl may report the option unavailable or fail to check as expected. Always check `curl -V` and backend docs before interpreting results.

`--cert-status` checks OCSP stapling; it does not mean curl queried every CRL/OCSP source per internal policy. Missing stapling also does not prove revocation; distinguish "no data", "cannot verify", and "revoked".

## 13. Distinguishing TLS Errors from HTTP Errors

curl returns an exit code for transport or TLS errors, while printing HTTP status codes if a response is received. An HTTP status code is not curl's exit code.

| Observed Result | Likely Layer | Inspection Direction |
| --- | --- | --- |
| Cannot resolve hostname | DNS | Check name, resolver, and network config |
| Cannot open TCP connection | Network, firewall, or listener | Check IP, port, routes, and service status |
| Certificate verification error, often curl error 60 | Trust chain, validity, or hostname | Check CA bundle, chain, and SAN |
| SSL/TLS connection error, often curl error 35 | TLS negotiation or handshake | Check version, ciphers, signature schemes, and logs on both ends |
| Local client certificate error, possibly error 58 | Cert/key file or client cert config | Check format, read permissions, key pair, and passphrase |
| HTTP 401 | Application authentication | Check token, identity, or login requirement post-TLS |
| HTTP 403 | Application authorization | Check principal, roles, and resource policy |
| HTTP 404 | Routing or resource | Check path, host, and app config |
| HTTP 5xx | Server or upstream processing error | Check app logs and dependencies |

Exact error codes vary by curl version and backend. Use full messages alongside server logs rather than relying on a single number.

## 14. Comparing openssl s_client and curl Outputs

Both tools have different goals, so results need not look identical:

| Aspect | openssl s_client | curl |
| --- | --- | --- |
| Primary goal | Observe and test TLS handshake | Execute real HTTP/HTTPS requests |
| SNI | Set explicitly via `-servername` | Typically taken from URL hostname; `--resolve` can pin specific IP |
| Hostname verification | Uses `-verify_hostname` or `-verify_ip` | Uses URL and default verification config |
| Trust store | Can specify `-CAfile` | Uses backend trust store or `--cacert` |
| Client certificate | `-cert` and `-key` | `--cert` and `--key` |
| HTTP | Not a full HTTP client; post-handshake data requires manual input | Sends HTTP and displays response |
| ALPN | Can propose via `-alpn` | Backend and URL determine HTTP/2, HTTP/1.1, or other protocols |
| OCSP stapling | `-status` requests and displays response | `--cert-status` verifies if backend supports it |

If s_client succeeds while curl fails, check differences in trust stores, TLS backends, proxies, ALPN, client certificates, and hostname verification. If curl succeeds while s_client fails, s_client might be using a different CA bundle or verification flags than curl.

Ensure both tests use identical hostname, IP, SNI, CA, TLS version, and certificate requirements before comparing.

## 15. Common Diagnostic Mistakes

| Mistake | Why It Misleads | Right Practice |
| --- | --- | --- |
| Omitting `-servername` on multi-vhost servers | Server may return a different default certificate | Send exact SNI matching target hostname |
| Using `-showcerts` and assuming chain is trusted | That is the server-sent list, not the final trust path | Read verify result and inspect trust store |
| Omitting `-verify_return_error` | s_client may keep running after printing verify errors | Enable this flag for strict verification tests |
| Using curl `-k`/`--insecure` to claim connection security | That option disables peer verification | Keep verification on; use only in isolated diagnostics to test a hypothesis and never treat as security pass |
| Checking cipher suites only | Misses signature schemes, groups, key types, or chain algorithms | Check every parameter group and TLS version |
| Putting IP in URL when testing hostname | Changes SNI and identity verification | Keep hostname in URL and use `--resolve` to pin IP |
| Assuming HTTP 403 is a TLS error | TLS may have succeeded; application denied access | Check principal and authorization policies |
| Assuming curl exit code 0 means HTTP succeeded | curl can receive HTTP 4xx/5xx without transport error | Inspect HTTP status; use proper flags if HTTP errors must fail |
| Passing passphrase on command line | Exposed via shell history or process listings | Use interactive prompt or secure secret management |
| Sharing verbose logs unreviewed | May leak internal URLs, headers, cookies, or sensitive data | Sanitize sensitive data before sharing |

## 16. Step-by-Step Practical Workflow

A reference diagnostic workflow:

1. Record hostname, IP, port, timestamp, and source network.
2. Run `openssl s_client` with SNI, `-showcerts`, `-verify_return_error`, and hostname verification.
3. Inspect TLS version, cipher suite, sent chain, verify result, and alerts.
4. If needed, repeat with an approved CA bundle or forced TLS version to isolate.
5. If using mTLS, add test client certificate and key; check EKU/KU and key control.
6. Run curl against the same hostname with default verification, then `--cacert` if using an internal CA.
7. If targeting a specific node, use `--resolve` to preserve hostname and SNI.
8. Compare TLS handshake against HTTP response; classify errors as network, TLS, app auth, or app authorization.
9. Cross-check server logs by timestamp and correlation ID if available.
10. Change only one identified variable at a time; re-run both positive and negative tests.
11. Record outcomes, tool versions, TLS backend, executed commands, and rationale; strip secrets before saving or sharing logs.

## 17. Practical Exercises

Run tests only against test services you are authorized to inspect. Never scan or probe authentication against unauthorized systems.

### Exercise A: Inspecting Server Certificate

- Use s_client to connect to a hostname with SNI and hostname verification.
- Record TLS version, cipher suite, issuer, serial, and verify result.
- Check whether the certificate's SAN contains the expected hostname.
- Use curl to send an HTTPS request to the same hostname and compare outcomes.

Expected outcome: distinguish a successful TLS handshake from a successful HTTP response; explain whether the certificate verified the exact identity.

### Exercise B: Testing Hostname Mismatch

- Connect to a test endpoint whose certificate lacks the requested hostname.
- Run s_client with `-verify_hostname` and observe the error.
- Run curl with default verification and observe the corresponding error.
- Explain why hostname verification must never be disabled to "fix" the error.

Expected outcome: isolate identity errors independently of a potentially valid CA chain.

### Exercise C: Testing Internal CA

- Attempt connecting using the default trust store.
- If the service uses an internal CA, repeat using the CA bundle provided and source-verified by the administrator.
- Compare outcomes and explain the difference.

Expected outcome: understand the difference between an unconfigured trusted CA and an invalid certificate; never arbitrarily add unknown CAs.

### Exercise D: Testing mTLS

- Use a client certificate and key dedicated to the test environment.
- Connect to the mTLS endpoint with s_client and curl.
- Test omitting the certificate to confirm the server rejects under mandatory policy.
- Test a wrong-purpose certificate in the test environment to observe rejection.

Expected outcome: distinguish missing-certificate errors, certificate verification errors, and post-TLS authorization errors.

## 18. Recommended Test Matrix

| Scenario | Suggested Tool | Result to Confirm |
| --- | --- | --- |
| Valid cert, trusted chain, matching hostname | s_client and curl | Verification succeeds |
| Internal CA missing from trust store | Both | Verification fails; succeeds once approved CA bundle is used |
| Hostname mismatches SAN | Both | Identity verification rejects |
| Omitting SNI against multi-vhost server | s_client | May receive default cert; confirm difference from proper SNI |
| No common TLS version | s_client and curl | Handshake fails at version negotiation |
| No common signature scheme | s_client and curl | Handshake or cert selection fails with corresponding cause |
| Client cert missing or wrong EKU | s_client and curl | Server rejects client authentication per policy |
| Client private key inaccessible | Both | Client-side failure using cert/key |
| OCSP stapling missing or stale | s_client `-status`, curl `--cert-status` if supported | Distinguish missing response from revoked status |
| TLS succeeds yet HTTP 403 | curl | TLS auth succeeded; app authorization denied |
| One node serves unexpected cert | curl `--resolve`, s_client `-connect` + `-servername` | Pinpoint node, SNI, and actual certificate |
| Proxy vs. backend TLS differences | Both | Detect backend, trust store, or TLS termination mismatches |

## 19. Safety When Collecting and Sharing Results

Verbose output may contain internal names, IP addresses, issuers, serials, SANs, proxy details, and HTTP headers. Deep debug or trace options in curl can log request/response bodies. Before sharing logs:

- Strip or redact cookies, Authorization headers, tokens, and personal data.
- Never log or transmit private keys, passphrases, PSKs, TLS traffic secrets, or session tickets.
- Do not enable session secret logging for debugging in production.
- Replace internal hostnames, IPs, and identifiers with placeholders if real values are unnecessary for investigation.
- Preserve error messages, TLS versions, algorithms, and reason codes needed for others to analyze.
- Store logs in access-controlled systems with proper retention limits.

Never use `-k` or `--insecure` to prove a service is secure. Those options bypass peer certificate verification. If forced to use them in an isolated test solely to isolate connectivity issues, explicitly document that verification was bypassed and re-run final verification with full validation enabled.

## Key Takeaways

- `openssl s_client` inspects TLS handshake details; `curl` tests TLS alongside real HTTP behavior.
- Always send the right SNI and verify hostname/IP; reaching the right IP does not prove service identity was verified.
- `-showcerts` prints peer-sent certificates; it does not prove the trust path is valid.
- Use `-verify_return_error` when s_client must stop on verification errors; use CA bundles only from approved sources.
- When testing mTLS, distinguish certificate omitted, certificate rejected, and authenticated principal lacking permission.
- TLS 1.3 requires checking signature schemes and supported groups separately; do not look at cipher suites alone.
- Distinguish network errors, TLS errors, application authentication, and HTTP status codes.
- Never disable verification with `-k`/`--insecure` to conclude a connection is secure, and never expose keys or secrets in logs.
