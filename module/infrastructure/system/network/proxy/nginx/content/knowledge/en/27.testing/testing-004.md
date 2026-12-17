# Testing Virtual Hosts and TLS Without Changing Public DNS

## 1. Purpose and Scope of Testing

An Nginx instance can serve multiple domains on the same IP address. When configuring a new virtual host or TLS setup, you must verify that the domain enters the right server block, the certificate is selected by SNI, the HTTP request is routed by the Host header, and the backend returns the expected response.

In a staging environment, before updating public DNS, you can force a test client to connect to Nginx's IP while keeping the real hostname in the URL. This lets you validate configuration on the target machine without modifying the domain's DNS records.

Common scenarios requiring testing:

- One IP serving multiple virtual hosts such as `app.example.test`, `api.example.test`, and `admin.example.test`.
- A new domain has been configured, but public DNS does not yet point to the server.
- A new certificate needs verification for hostname, SAN, validity dates, issuer, and chain.
- A front load balancer or reverse proxy has changed TLS termination or forwarded headers.
- HTTP-to-HTTPS redirects, the default virtual host, and responses for unknown hostnames need verification.
- IPv4/IPv6, HTTP/1.1, HTTP/2, and allowed TLS versions need testing.
- Confirming requests reach the intended Nginx node in a multi-instance cluster.

Core principle: **keep the hostname in the URL, and change only the IP address the client connects to**. With `curl`, the `--resolve` option does this for that single command; it does not write to public DNS and does not modify the operating system's hosts file.

```mermaid
flowchart TD
    A["Choose hostname to test"]
    B["Identify target Nginx / LB IP"]
    C["curl --resolve hostname:port:IP"]
    D["TLS handshake: SNI selects certificate"]
    E["HTTP request: Host selects virtual host"]
    F["Check status, headers, body, and logs"]
    G["Verify certificate, chain, and ALPN"]
    A --> B --> C --> D --> E --> F --> G
```

This lesson belongs to the **Testing** chapter of the **NETWORK_PROXY_NGINX** module. The module practices Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; extending to caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing errors before backends.

**Learning Objectives:**

- Distinguish DNS resolution, TCP destination, TLS SNI, and HTTP Host header.
- Use `curl --resolve` to test a domain at a specific IP without changing public DNS.
- Test multiple virtual hosts sharing a single IP.
- Verify certificate, SAN, hostname, chain, validity period, TLS version, and ALPN.
- Distinguish TLS termination at a load balancer from TLS termination at Nginx.
- Test default servers, HTTP-to-HTTPS redirects, and IPv4/IPv6.
- Collect evidence from responses, access logs, and error logs to confirm results.

## 2. Understanding How Nginx Selects a Virtual Host

Nginx can have multiple `server` blocks listening on the same IP address and port. When a connection arrives at a listener, Nginx determines the server block based on the information available at each stage.

### HTTP: The Host Header Selects the Virtual Host

With unencrypted HTTP, the client sends the request line and the `Host` header. Nginx uses this hostname to find a matching `server_name` among servers listening on the same address/port.

Example:

```nginx
server {
    listen 80;
    server_name app.example.test;

    location / {
        return 200 "app virtual host\n";
    }
}

server {
    listen 80;
    server_name api.example.test;

    location / {
        return 200 "api virtual host\n";
    }
}
```

Two hostnames can share the same IP yet receive different responses. When testing over HTTP, the Host header is the routing factor for the virtual host.

### HTTPS: SNI and Host Operate at Two Different Times

HTTPS starts with a TLS handshake. The client can send the hostname in the **Server Name Indication (SNI)** extension right inside ClientHello. Nginx uses SNI to select the matching TLS configuration and certificate before receiving the HTTP request.

Once the TLS handshake completes, the client sends the HTTP request inside the TLS tunnel; the Host header continues to participate in selecting the virtual host for HTTP.

Therefore:

- **SNI** selects the certificate and TLS settings during the handshake.
- **Host** selects the server/location for the HTTP request after the handshake.
- Both hostnames should match. If SNI and Host differ, Nginx might choose a certificate for one hostname yet route the request to another; the outcome can be confusing or insecure.
- Sending only a `Host` header is not enough to test SNI.

### Role of the Default Server

Nginx has one default server per listener address/port pair. If a hostname matches no `server_name`, the request is handled by the default server for that listener.

`server_name _;` is commonly used as a non-existent name for a catch-all server block, but the underscore itself does not create a default server. It is the `default_server` parameter on `listen` that marks the default server.

Example:

```nginx
server {
    listen 80 default_server;
    server_name _;
    return 444;
}
```

`444` is Nginx's special code to close the connection without sending a normal HTTP response. When testing unknown hostnames, you may observe curl reporting that the connection was closed rather than receiving a standard status code.

For HTTPS, the default server also needs a certificate to complete the TLS handshake before Nginx can process the HTTP request. Example:

```nginx
server {
    listen 443 ssl default_server;
    server_name _;

    ssl_certificate     /etc/nginx/tls/default-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/default-key.pem;

    return 444;
}
```

The default certificate is still sent when clients do not send a matching SNI; hence you must use a certificate matching the listener's policy and avoid overly broad read permissions on the private key.

With an unknown HTTPS hostname, curl may stop right at certificate verification if the default certificate does not cover that hostname. That is a hostname/certificate failure to record; the HTTP request may not even be sent. Inspect the default certificate separately with `openssl s_client -servername unknown.example.test`. If you need to verify whether the server closes the connection via `return 444` after the handshake, you can use `curl -k` for an isolated routing check, but never treat that result as a successful TLS verification.

## 3. Using curl --resolve to Force an IP While Keeping the Hostname

The best method for testing virtual hosts and TLS is `curl --resolve`.

Syntax:

```bash
curl --resolve hostname:port:IP URL
```

Example testing HTTP for a domain whose DNS does not point yet:

```bash
curl -v --noproxy '*' \
  --resolve app.example.test:80:203.0.113.10 \
  http://app.example.test/
```

Testing HTTPS:

```bash
curl -v --noproxy '*' \
  --resolve app.example.test:443:203.0.113.10 \
  https://app.example.test/
```

In the example:

- The URL remains `https://app.example.test/`.
- `curl` connects to `203.0.113.10:443`.
- TLS SNI is `app.example.test`.
- The HTTP Host header is `app.example.test`.
- Curl validates the certificate against the hostname in the URL.
- The mapping applies only to that curl command; it does not update any DNS resolver or public DNS.

On Windows PowerShell, call `curl.exe` to use the curl CLI instead of Windows PowerShell's `curl` alias:

```powershell
curl.exe -v --noproxy "*" --resolve "app.example.test:443:10.0.1.10" "https://app.example.test/"
```

The `203.0.113.0/24` range is reserved for documentation. Replace it with the actual IP of Nginx or the load balancer in your environment.

### Why Add --noproxy '*'?

Some hosts have `HTTP_PROXY`, `HTTPS_PROXY` environment variables, or proxy settings in curl config. In that case, requests might travel through a corporate proxy instead of connecting directly to the target IP. `--noproxy '*'` instructs curl to bypass proxies for this test command. Use it only when network policy allows direct connections.

If the environment forces traffic through a proxy, identify which proxy receives the connection and verify DNS/SNI at the right hop; do not assume `--resolve` tests Nginx directly if traffic is routed through an intermediate proxy.

### Testing Multiple Domains on the Same IP

Run each hostname against the same IP:

```bash
curl -i --resolve app.example.test:443:203.0.113.10 \
  https://app.example.test/

curl -i --resolve api.example.test:443:203.0.113.10 \
  https://api.example.test/

curl -i --resolve admin.example.test:443:203.0.113.10 \
  https://admin.example.test/
```

Compare status codes, response bodies, headers, and certificates. If three domains share an IP yet require distinct certificates, each command sends a different SNI and lets you verify that Nginx chooses the right certificate.

### Testing IPv6

If Nginx has an IPv6 listener, put the IPv6 address in square brackets:

```bash
curl -v --resolve 'app.example.test:443:[2001:db8::10]' \
  https://app.example.test/
```

Use your environment's real IPv6 address instead of the example address. Test IPv4 and IPv6 separately because the two listeners may have different `default_server`, certificate, or firewall settings.

## 4. Distinguishing --resolve from Host Header and --connect-to

These three methods are not interchangeable in every situation.

| Test method | Connection address | Host header | TLS SNI | Suitable for |
| --- | --- | --- | --- | --- |
| `curl --resolve domain:port:IP https://domain/` | Specified IP | From URL domain | From URL domain | Full HTTPS virtual host verification |
| `curl -H 'Host: domain' http://IP/` | IP in URL | Custom Host | No TLS | HTTP virtual host verification |
| `curl -H 'Host: domain' https://IP/` | IP in URL | Custom Host | Does not use Host domain as SNI | Unsuitable for verifying domain TLS |
| `curl --connect-to domain:443:IP:443 https://domain/` | Alternate target IP | From URL domain | From URL domain | Changing connection target while keeping URL hostname |

### Using Host Header for HTTP

Example:

```bash
curl -i -H 'Host: app.example.test' http://203.0.113.10/
```

This is useful for verifying Host-based HTTP routing. It tests neither DNS nor TLS certificates.

### Do Not Use Host Header to Conclude SNI Is Correct

The following example can be misleading:

```bash
curl -vk -H 'Host: app.example.test' https://203.0.113.10/
```

The URL uses an IP, so the client does not perform TLS hostname verification against `app.example.test`; SNI is also not the domain placed in the Host header. `-k` further disables certificate verification. This command can help crudely probe a listener, but does not prove TLS virtual hosting works properly for the domain.

Use `--resolve` with the hostname in the URL to properly test SNI, Host, and hostname verification.

### When to Use --connect-to?

`--connect-to` overrides the address/port curl uses to establish the connection while keeping the hostname in the URL intact. Example:

```bash
curl -v --connect-to app.example.test:443:203.0.113.10:443 \
  https://app.example.test/
```

This is another option when you need to control the connection target without changing the URL hostname. For a single static IP, `--resolve` is usually easier to read and understand.

## 5. Testing HTTP Virtual Hosts and Redirects

Before testing TLS, confirm that the HTTP listener receives the right hostname and expected response.

Example:

```bash
curl -sS -D - -o /dev/null \
  --resolve app.example.test:80:203.0.113.10 \
  http://app.example.test/
```

Fields to observe:

- Status code: 200, 301, 302, 403, 404, or outcome per policy.
- `Location`: redirect target, if the response is 301/302/307/308.
- `Server`, `Content-Type`, and application headers if enabled.
- Access log: `$host`, `$server_name`, `$request`, `$status`, and `$request_id` if configured.
- Error log: file open errors, permissions, upstream, or server block issues.

### Testing HTTP-to-HTTPS Redirects

If the HTTP server block redirects to HTTPS:

```nginx
server {
    listen 80;
    server_name app.example.test;
    return 301 https://$host$request_uri;
}
```

Test:

```bash
curl -sS -D - -o /dev/null \
  --resolve app.example.test:80:203.0.113.10 \
  http://app.example.test/
```

The expected response has a redirect status and `Location: https://app.example.test/...`. If it redirects to a different hostname or loses the path/query, check `$host`, `$request_uri`, canonical hostname, and upstream proxy configuration.

Do not use `-L` initially if the goal is to inspect the first redirect. When following redirects is needed, add `-L` and provide `--resolve` for every hostname/port the redirect chain might hit. Otherwise, the second request may use normal DNS and leave the IP under test.

### Testing the Default Virtual Host

Send a hostname not listed in `server_name`:

```bash
curl -v --resolve unknown.example.test:80:203.0.113.10 \
  http://unknown.example.test/
```

Observe whether the default server returns 404, 444, or a configured response. For HTTPS, use `openssl s_client -servername unknown.example.test` to inspect the default certificate. If the certificate does not cover the test hostname, standard curl verification will stop before the HTTP request; only use `curl -k` separately to test post-handshake routing/connection closure, and clearly note that it is not a certificate verification result.

## 6. Testing HTTPS and Certificates with curl

Basic command:

```bash
curl -v --resolve app.example.test:443:203.0.113.10 \
  https://app.example.test/
```

`-v` shows the connection process, TLS handshake, certificate information, and request/response headers. Curl verifies certificates by default against its trust store and verifies the URL hostname. If the certificate is invalid, the request fails; that is a finding to fix, not ignore.

### Certificates Issued by an Internal CA

If staging uses a private CA, supply the trusted CA certificate:

```bash
curl -v --cacert ./internal-root-ca.pem \
  --resolve app.example.test:443:10.0.1.10 \
  https://app.example.test/
```

`--cacert` adds a trust anchor for the check. Do not arbitrarily use a leaf certificate as a root CA; use the root/intermediate CA per your organization's trust model. If the chain served by the server lacks an intermediate, fix the `ssl_certificate` configuration to serve the proper full chain.

### Why Avoid -k or --insecure?

`-k`/`--insecure` bypasses certificate verification. It can help determine whether the listener completes a handshake and returns a response, but it cannot verify:
- Whether the certificate is signed by a trusted CA.
- Whether the hostname matches a SAN.
- Whether the certificate has expired.
- Whether the chain is complete and valid.

Do not use results from `curl -k` as evidence that TLS is properly configured. If used temporarily to separate handshake failures from trust failures, re-run with standard verification before concluding.

## 7. Checking Certificate, SAN, Validity, and Chain with OpenSSL

`openssl s_client` allows connecting to a specific IP while sending SNI according to the hostname.

Example using the environment's CA bundle:

```bash
openssl s_client \
  -connect 10.0.1.10:443 \
  -servername app.example.test \
  -showcerts \
  -verify 5 \
  -verify_hostname app.example.test \
  -verify_return_error \
  -CAfile ./internal-root-ca.pem \
  -alpn h2,http/1.1
```

Parameters:

- `-connect`: actual IP and port to test.
- `-servername`: hostname sent in TLS SNI.
- `-showcerts`: displays certificates sent by the server during the handshake.
- `-verify 5`: enables chain verification with max depth 5.
- `-verify_hostname`: verifies the hostname against the certificate.
- `-verify_return_error`: exits with error when peer verification fails.
- `-CAfile`: CA bundle used as trust anchor.
- `-alpn`: offers application protocols such as HTTP/2 and HTTP/1.1.

Replace the CA file with the appropriate root CA. For public certificates, use a trusted OS or OpenSSL trust store/CA bundle. If OpenSSL cannot find the default CA store, explicitly specify the CA bundle path.

### Reading Certificate Details

Save the leaf certificate to a file and inspect subject, issuer, validity dates, and SAN:

```bash
openssl s_client -connect 10.0.1.10:443 \
  -servername app.example.test -showcerts </dev/null 2>/dev/null \
  | openssl x509 -out leaf.pem

openssl x509 -in leaf.pem -noout \
  -subject -issuer -dates -ext subjectAltName
```

The pipeline extracts the first certificate (leaf) from the handshake output to inspect its fields. Use the full `s_client -showcerts` command above to see additional certificates the server sends in the chain.

Check the fields:
- `subject`: certificate subject.
- `issuer`: CA that signed the certificate.
- `notBefore` and `notAfter`: certificate validity window.
- `X509v3 Subject Alternative Name`: domains/IPs covered by the certificate.

The hostname being tested must match a SAN according to certificate verification rules. Modern browsers and clients rely on SAN; do not look only at Common Name and conclude the certificate is right.

### Checking Near-Expiration Certificates

Example checking that a certificate remains valid for at least 30 days:

```bash
openssl x509 -in leaf.pem -checkend 2592000 -noout
```

The command returns exit code 0 if the certificate does not expire within the specified window; non-zero if it expires soon or the file cannot be read. Always inspect the certificate the server actually serves, not just files on disk.

### Checking the Chain

`-showcerts` shows the chain sent by the server. If the chain is missing an intermediate, clients may report `unable to get local issuer certificate` or similar verification errors. Cross-check:
- Does the leaf certificate have the right hostname?
- Are required intermediates sent by the server?
- Is the root CA in the client's trust store?
- Does the `ssl_certificate` file contain the leaf and intermediates in the right order?

Nginx commonly uses a full-chain file for `ssl_certificate`; the corresponding private key goes into `ssl_certificate_key`. Never put private keys in logs, tickets, or shared output.

## 8. Checking TLS Version, Ciphers, and ALPN

A TLS handshake can succeed yet client and server may fail to negotiate the desired protocol. Test TLS versions and ALPN separately.

### Using curl

Check curl version and features:

```bash
curl -V
```

If the build supports HTTP/2, try:

```bash
curl -v --http2 \
  --resolve app.example.test:443:10.0.1.10 \
  https://app.example.test/
```

Observe verbose output to determine the actual HTTP version. `--http2` requests HTTP/2 over TLS when supported by build and server; it does not guarantee every request negotiates HTTP/2 if ALPN does not select `h2`.

### Using OpenSSL to Test Individual TLS Versions

Example testing TLS 1.2:

```bash
openssl s_client -connect 10.0.1.10:443 \
  -servername app.example.test -tls1_2 \
  -CAfile ./internal-root-ca.pem \
  -verify 5 -verify_hostname app.example.test \
  -verify_return_error
```

Test TLS 1.3 if the OpenSSL build supports it:

```bash
openssl s_client -connect 10.0.1.10:443 \
  -servername app.example.test -tls1_3 \
  -CAfile ./internal-root-ca.pem \
  -verify 5 -verify_hostname app.example.test \
  -verify_return_error
```

Commands may fail if the client OpenSSL is too old or the server intentionally disables that version. Allow only TLS versions compliant with the system's security baseline; do not re-enable legacy TLS just to let an outdated client connect without assessing the risk.

### ALPN and HTTP/2

ALPN selects the application protocol during the TLS handshake. You can offer `h2` and `http/1.1`:

```bash
openssl s_client -connect 10.0.1.10:443 \
  -servername app.example.test \
  -alpn h2,http/1.1 \
  -CAfile ./internal-root-ca.pem \
  -verify 5 -verify_hostname app.example.test \
  -verify_return_error
```

Look for the `ALPN protocol` line in the output. If no protocol is selected, check HTTP/2 configuration, Nginx build, OpenSSL, client support, and TLS topology. When TLS terminates at a load balancer, the ALPN negotiated by the client happens at the LB; the LB-to-Nginx hop may use another protocol.

## 9. Testing Virtual Hosts and Certificates Behind a Load Balancer

In production or staging environments, hostnames may traverse multiple hops. You must determine whether the endpoint being tested is the LB or an Nginx node.

### TLS Terminated at the Load Balancer

```text
Client -- HTTPS / SNI app.example.test --> LB
LB -- HTTP + Host / forwarded headers --> Nginx
Nginx --> Application
```

If the LB terminates TLS:
- The certificate the client sees is the LB's certificate.
- `curl --resolve app.example.test:443:LB_IP https://app.example.test/` tests the certificate and virtual host at the LB.
- To test the Nginx backend, reach the backend listener on its actual scheme/port while sending the appropriate Host.
- TLS variables on the Nginx backend may have no value because the LB → Nginx hop uses HTTP.
- `X-Forwarded-Proto` is trustworthy only when the LB overwrites the header and the backend accepts traffic solely from the authenticated LB.

### TLS Re-Encryption

```text
Client -- HTTPS --> LB -- HTTPS --> Nginx -- HTTP/HTTPS --> App
```

There are two separate TLS sessions. Test the certificate on the public endpoint and the certificate on the Nginx backend listener in two separate checks. External clients do not see the internal certificate of the LB → Nginx hop.

### TLS Pass-Through

```text
Client -- TLS --> L4 LB (no decryption) --> Nginx TLS listener
```

In pass-through, Nginx selects the certificate based on the client's SNI. Use `curl --resolve` pointing the hostname to the LB's IP to test end-to-end; if you need to test an individual node, point to the node IP while keeping the hostname in the URL.

### Testing Individual Nodes in a Cluster

Run the same test suite against each Nginx IP:

```bash
curl -sS -D - -o /dev/null \
  --resolve app.example.test:443:10.0.1.11 \
  https://app.example.test/

curl -sS -D - -o /dev/null \
  --resolve app.example.test:443:10.0.2.11 \
  https://app.example.test/
```

Compare statuses, response headers, certificate fingerprints, application versions, and logs. If only one node fails, investigate config drift, unsynced certificates, mismatched module versions, firewalls, or different upstreams.

## 10. Local Browser Testing with the hosts File

`curl --resolve` fits command-line testing. If you need to open the domain in a browser to check cookies, redirects, JavaScript, CORS, or mixed content, you can temporarily add mappings to the test machine's hosts file.

- Linux/macOS: `/etc/hosts`.
- Windows: `C:\Windows\System32\drivers\etc\hosts`.

Example mapping:

```text
203.0.113.10 app.example.test
203.0.113.10 api.example.test
```

This mapping affects only the machine whose hosts file was edited; it does not update public DNS. Before adding:
- Back up the original or add clearly identifiable lines.
- Confirm the target IP is right.
- Do not overwrite mappings managed by VPN/MDM.
- Apply only on authorized test machines or staging environments.

After testing:
1. Remove the exact lines added.
2. On Windows, you can run `ipconfig /flushdns`.
3. On Linux, flush the distro's resolver cache (for example, `resolvectl flush-caches` if systemd-resolved is active).
4. Close/reopen the browser or clear the browser DNS cache if needed.
5. Verify the hostname resolves via normal DNS again.

Do not use the hosts file on a shared production machine for ad-hoc testing; a wrong mapping can send other applications on that host to the wrong endpoint.

## 11. Lab: Testing a Staging Domain Before Changing DNS

This lab uses a local or staging Nginx with a test IP. Assume hostname `app.example.test` is declared in `server_name`, but public DNS has not been updated yet.

### Step 1 — Confirm Target IP

Record:
- IP of the Nginx node or LB.
- Listening HTTP/HTTPS ports.
- Hostname to test.
- CA bundle to trust if the certificate is issued by an internal CA.

Do not pull an IP from a stale DNS cache and assume it is the current target IP; confirm from infrastructure inventory or the endpoint owner.

### Step 2 — Check Nginx Configuration

On the Nginx machine:

```bash
sudo nginx -t
sudo nginx -T
```

Check the right server blocks, `listen`, `server_name`, `ssl_certificate`, `ssl_certificate_key`, redirects, and default server. If you just edited the configuration, reload only after checks pass:

```bash
sudo nginx -s reload
```

Or use the reload mechanism of the service manager verified in your environment.

### Step 3 — Check HTTP

From the client machine:

```bash
curl -v --noproxy '*' \
  --resolve app.example.test:80:10.0.1.10 \
  http://app.example.test/
```

Verify the request hits the right node, right server block, and expected response. If the domain must redirect to HTTPS, verify `Location` before following redirects.

### Step 4 — Check HTTPS and Certificate

```bash
curl -v --cacert ./internal-root-ca.pem \
  --resolve app.example.test:443:10.0.1.10 \
  https://app.example.test/
```

If using a public CA, use the appropriate trust store instead of an internal CA file. Verify hostname, validity dates, issuer, SAN, and chain.

### Step 5 — Check SNI with OpenSSL

```bash
openssl s_client -connect 10.0.1.10:443 \
  -servername app.example.test -showcerts \
  -verify 5 -verify_hostname app.example.test \
  -verify_return_error -CAfile ./internal-root-ca.pem
```

Compare the sent certificate against the expected certificate. Without matching SNI, Nginx may return the default server's certificate.

### Step 6 — Check Another Domain and an Unknown Hostname

```bash
curl -v --resolve api.example.test:443:10.0.1.10 \
  https://api.example.test/

curl -v --resolve unknown.example.test:443:10.0.1.10 \
  https://unknown.example.test/
```

Declared domains must receive the right certificate/route. Unknown hostnames must fall into the default server per policy, such as returning 404/444 or closing the connection.

### Step 7 — Verify Logs

On Nginx, cross-check:
- `$host`: hostname from the request.
- `$server_name`: server name of the server block handling the request.
- `$server_addr` and `$server_port`: listener receiving the request.
- `$status`: response status.
- `$ssl_server_name`: received SNI if the variable exists in the build/context.
- `$ssl_protocol` and `$ssl_cipher`: TLS session to Nginx.
- `$request_id`: log correlation ID if configured.

With Nginx behind a TLS-terminating LB, backend logs may lack TLS session details; inspect LB logs to confirm which SNI/certificate the client used.

### Step 8 — Confirm Public DNS Is Unchanged

`curl --resolve` does not write DNS records. If cross-checking is needed, query DNS with tools like `dig` or `nslookup` before and after testing, from the same resolver and for the same record types. Public DNS results must remain unchanged because the lab makes no DNS edits.

Example on Linux/macOS:

```bash
dig +short app.example.test A
dig +short app.example.test AAAA
```

On Windows:

```powershell
nslookup app.example.test
```

### Step 9 — Revert Changes

If you added hosts entries or test configs:
- Remove the added hosts mappings.
- Restore config files if used only for the lab.
- Run `nginx -t` before reloading the restored config.
- Verify the domain is no longer forced to the test IP.
- Save curl/OpenSSL output and request IDs as test evidence.

## 12. Virtual Host and TLS Troubleshooting Table

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Domain returns another site's content | Wrong Host header, wrong `server_name`, or default server received request | Use `curl --resolve` with exact hostname; check `$host` and `$server_name` |
| HTTPS returns another domain's certificate | Wrong SNI, missing TLS server block, or default server selected | Use `openssl s_client -servername`; check `listen 443 ssl` and `server_name` |
| HTTP works but HTTPS fails | Two listeners have different server blocks/certificates | Check ports 80 and 443 separately, plus SNI and default server |
| Curl reports certificate subject/SAN mismatch | Certificate lacks hostname or SNI points elsewhere | Check SAN with `openssl x509`; keep hostname in URL |
| Curl reports certificate expired | Server sends expired certificate or node not updated | Check `notAfter` of actual leaf on each node |
| Curl reports unable to get local issuer | Missing intermediate or CA not in trust store | Check `-showcerts`, full chain, and CA bundle |
| TLS handshake failure | Incompatible protocol/cipher/SNI/ALPN or broken listener | Use `openssl s_client`, `curl -v`, and error log |
| HTTP/2 not negotiated | ALPN did not select h2, curl/OpenSSL lacks support, or LB uses different protocol | Check `curl -V`, `-alpn`, and TLS termination hop |
| `curl --resolve` still hits different endpoint | Proxy environment, wrong port/IP, or different IPv6/IPv4 route | Use `--noproxy '*'`, `-v`, verify resolve entry and socket |
| Redirect goes to unintended domain | `$host`, canonical host, or forwarded proto wrong | Check `Location`, `Host`, `X-Forwarded-Proto`, and TLS topology |
| Only one Nginx node returns errors | Certificate/config drift or node not reloaded | Test each IP directly with `--resolve`; compare revision and logs |
| Unknown domain still serves default app | Default server not declared per listener | Check `listen ... default_server` on exact IP/port |
| Unknown domain closes connection | Default server uses `return 444` | Confirm this is intended policy; use curl verbose to identify close |
| Browser still hits old IP after editing hosts | DNS/browser cache or wrong hosts mapping | Clear resolver/browser cache and inspect hosts file |
| Curl goes through proxy instead of Nginx | Proxy environment variables or curl config | Use `--noproxy '*'` or inspect applied proxy |
| Testing HTTPS with `-H Host` gives wrong results | Host header does not replace SNI in TLS handshake | Put domain in URL and use `--resolve` |

### Isolation Sequence

1. Confirm hostname, port, and target IP from inventory.
2. Use `curl --resolve` to force the IP while keeping the hostname in the URL.
3. Verify Host/server block response via status, headers, and access log.
4. For HTTPS, verify SNI and certificate using `openssl s_client`.
5. Check SAN, validity dates, issuer, and chain of the certificate the server actually sends.
6. Check TLS version, cipher, and ALPN if handshake or HTTP/2 fails.
7. Repeat tests against each Nginx node and the public LB endpoint to find config drift.
8. Cross-check TLS termination, forwarded headers, proxy environment, and network routes.
9. Revert hosts file/test configs and save evidence.

## 13. Self-Check Exercises and Suggested Answers

**Exercise 1.** How do you test `app.example.test` on IP `10.0.1.10` without changing DNS?

*Hint:* Use `curl --resolve app.example.test:443:10.0.1.10 https://app.example.test/`.

**Exercise 2.** Why keep the hostname in the URL when using `--resolve`?

*Hint:* So curl uses that hostname for SNI, Host header, and certificate verification while the connection target is forced to the specified IP.

**Exercise 3.** How do the Host header and SNI differ?

*Hint:* SNI is sent during the TLS handshake to select the certificate; Host is sent after the handshake inside the HTTP request to select the virtual host.

**Exercise 4.** Does `curl -H 'Host: app.example.test' https://10.0.1.10/` properly test the domain's certificate?

*Hint:* No. The Host header does not replace the URL hostname and does not control SNI; use `--resolve`.

**Exercise 5.** Does `server_name _;` automatically make a server the default server?

*Hint:* No. You must declare `default_server` on the exact listen address/port; the underscore is merely a conventional name.

**Exercise 6.** When TLS terminates at a load balancer, whom does the certificate seen by the client belong to?

*Hint:* The LB's certificate. To inspect the Nginx backend's certificate, test the LB-to-Nginx hop separately if that hop uses TLS.

**Exercise 7.** Why is `curl -k` not a complete TLS test?

*Hint:* It skips trust chain and hostname verification, so it can hide certificate errors.

**Exercise 8.** The certificate SAN is right, yet curl reports an issuer error. What must be checked?

*Hint:* The intermediate chain sent by the server and the root CA in the client's trust store.

**Exercise 9.** How do you check whether a certificate remains valid for at least 30 days?

*Hint:* Use `openssl x509 -checkend 2592000 -noout -in leaf.pem`.

**Exercise 10.** What is ALPN used for?

*Hint:* Negotiating application protocols such as `h2` or `http/1.1` during the TLS handshake.

**Exercise 11.** Why is testing individual Nginx IPs important in a multi-node cluster?

*Hint:* It detects nodes that haven't received new certificates/configs or have different versions/modules from the rest.

**Exercise 12.** Does `curl --resolve` change public DNS?

*Hint:* No. It only provides a hostname/IP mapping for the running curl command.

## 14. Testing Checklist and Conclusion

- [ ] Identify hostname, IP, port, and endpoint to test.
- [ ] Keep hostname in URL and use `curl --resolve` to force target IP.
- [ ] Use `--noproxy '*'` when needed to ensure curl connects directly, bypassing environment proxies.
- [ ] Distinguish SNI in TLS handshake from Host header in HTTP.
- [ ] Test HTTP and HTTPS separately, including redirects and default server.
- [ ] Test each domain sharing the IP as well as unknown hostnames.
- [ ] Verify certificate hostname/SAN, issuer, validity period, and chain.
- [ ] Use a trusted CA bundle with `--cacert` or `-CAfile`; do not treat `-k` as validation.
- [ ] Test TLS version, cipher, and ALPN when compatibility requirements apply.
- [ ] Test IPv4 and IPv6 separately.
- [ ] If behind an LB, determine TLS termination, re-encryption, or pass-through before concluding.
- [ ] Test individual Nginx nodes and public endpoints to detect config/certificate drift.
- [ ] Cross-reference `$host`, `$server_name`, SNI, status, and request ID in logs.
- [ ] If using a hosts file, back up and revert mappings after testing.
- [ ] Confirm public DNS is unchanged and save curl/OpenSSL evidence.

**Conclusion:** You can test virtual hosts and TLS before changing public DNS by keeping the hostname in the URL and forcing the client to connect to the test IP with `curl --resolve`. This preserves proper SNI, Host header, and hostname verification. When testing HTTPS, verify certificate/SAN/chain using a trusted store; a Host header alone or `-k` does not prove TLS configuration is sound. If a load balancer is present, test each hop and each Nginx node individually to know which certificate, route, and configuration clients actually use.

### Official References

- [NGINX — Server names](https://nginx.org/en/docs/http/server_names.html): how Nginx selects server blocks and `server_name`.
- [NGINX — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html): TLS, SNI, and certificates.
- [NGINX — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `listen`, `default_server`, and Host routing.
- [curl — Name resolve tricks](https://curl.se/docs/manpage.html#--resolve): forcing hostname/port to a specific IP address.
- [curl — connect-to](https://curl.se/docs/manpage.html#--connect-to): overriding connection target while keeping URL hostname.
- [OpenSSL — s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/): testing TLS handshake, SNI, certificates, and ALPN.
- [OpenSSL — x509](https://docs.openssl.org/3.0/man1/openssl-x509/): reading subject, issuer, SAN, validity, and checking expiry.
