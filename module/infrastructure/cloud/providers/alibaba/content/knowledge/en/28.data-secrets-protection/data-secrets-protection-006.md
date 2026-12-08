# Certificate Management and Renewal Automation on Alibaba Cloud

## 1. Why Are Certificates Part of Security Operations?

Applications using HTTPS require a valid TLS certificate that matches the hostname and is issued by a trust chain accepted by clients. If a certificate expires, has a domain mismatch, or is deployed without its intermediate CA chain, browsers and HTTP libraries may reject connections. If a private key is compromised, attackers may impersonate the endpoint under certain conditions, forcing operations teams to revoke, re-key, and redeploy.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud spanning account management, RAM, VPC, ECS, OSS, databases, ACK, serverless, and event integration. This lesson belongs to the **Data and Secrets Protection** chapter and focuses on certificate lifecycle management for TLS endpoints across **ECS, ALB/SLB, CDN, WAF, API Gateway, and ACK**, supported by **Certificate Management Service** where available.

HTTPS certificates can be rotated without changing application source code, yet issuing new certs, proving domain ownership, updating certs across every termination point, and confirming clients actually receive the right cert must be operated as one unified workflow.

**Learning outcomes:**

1. Distinguish certificates, private keys, CSRs, CAs, trust chains, SANs, and where TLS actually terminates.
2. Design an inventory and expiry monitoring across multiple domains and Alibaba Cloud services.
3. Distinguish **subscription renewal**, **certificate re-issuance**, and **automated deployment** in Certificate Management Service.
4. Select appropriate solutions for ALB/CDN/WAF/ECS and ACK; identify common points where automation breaks.
5. Build runbooks for testing, rollover, rollback, key revocation, and pre-expiry alerting.

## 2. TLS Foundations and Certificate Components

### 2.1. Certificates, Private Keys, CAs, and CSRs

| Component | Role | How to Protect |
| --- | --- | --- |
| **Private key** | Proves server identity during TLS per protocol authentication mechanisms | Never place in Git, logs, screenshots, or unmanaged laptops; restrict read permissions |
| **Public key** | Public counterpart matching the private key | Can be embedded in the certificate |
| **Certificate (X.509)** | Binds public key to domain/subject, validity period, and issuer | Track issuer, serial, fingerprint, SAN, and expiration date |
| **CSR** | Certificate signing request holding public key and subject info, signed by matching private key | Contains no private key, yet CSR generation must protect the private key |
| **CA** | Authority issuing and signing certificates after verification | Trust only CAs suited to each environment |
| **Intermediate certificate** | Link between the server certificate and root CA | Deploy the complete intermediate chain as required |
| **Root CA** | Trust root typically bundled in client truststores | Manage truststores and lifecycles separately |

Example of a common validation flow:

~~~mermaid
flowchart LR
    K["Generate key pair"] --> C["Create CSR"]
    C --> V["CA verifies domain / organization"]
    V --> I["CA issues certificate"]
    I --> D["Deploy certificate + private key\nand intermediate chain"]
    D --> T["Client performs TLS handshake"]
    T --> S["Check SAN, trust chain,\nvalidity, and TLS policy"]
~~~

In modern TLS, the server certificate **authenticates identity**, while session encryption keys are negotiated during the handshake. Do not assume all HTTPS payload data is always encrypted directly with the certificate's private key.

### 2.2. Critical Fields to Inspect

- **Subject Alternative Name (SAN):** hostnames covered by the certificate; modern clients rely on SAN for hostname verification.
- **Not Before / Not After:** certificate validity window; verify system clocks and clock skew.
- **Issuer and chain:** issuing CA and trust chain; self-signed certificates are not automatically trusted by public clients.
- **Extended Key Usage / Key Usage:** permitted certificate roles, such as TLS server authentication.
- **Serial number and fingerprint:** aid inventory tracking, confirming live served certs, and investigations.
- **Key/signature algorithms:** must match supported clients and active security policies.

**Read-only** OpenSSL command to inspect a PEM certificate file:

~~~bash
openssl x509 -in server.crt -noout \
  -subject -issuer -dates -serial -fingerprint -sha256 \
  -ext subjectAltName
~~~

This command does not read the private key. With PEM files, confirm the file actually contains a certificate in an OpenSSL-supported format.

### 2.3. Public, Internal, and Wildcard Certificates

| Type | Suitable For | Notes |
| --- | --- | --- |
| Public TLS certificate | Domains serving browsers/mobile/partners over the Internet | Requires domain ownership validation, CA compliance, and adherence to validity limits |
| Private CA certificate | mTLS, internal services, or managed-truststore devices | Clients must receive and trust the internal root/intermediate CA |
| Wildcard (e.g., `*.example.com`) | Multiple single-level subdomains | Does not cover apex `example.com` or multi-level subdomains |
| Multi-domain SAN | One termination point serving multiple listed hostnames | Increases blast radius if private key leaks; track every SAN |

For wildcards, **DNS-01** is the common ACME validation method; standard ACME HTTP-01 does not support wildcards. Choose certificate types based on actual hostnames and deployment topology rather than using wildcards everywhere just to reduce certificate counts.

## 3. Where Does TLS Terminate in Alibaba Cloud Architectures?

An application may have multiple TLS termination points, each requiring an appropriate certificate.

~~~mermaid
flowchart LR
    U["Browser / API client"] -->|HTTPS 1| CDN["CDN or WAF"]
    CDN -->|HTTPS 2| ALB["ALB / HTTPS listener"]
    ALB -->|HTTPS 3 if configured| APP["ECS / ACK App"]
    APP --> DB["Internal services"]
    CMS["Certificate Management Service"] -. "Issue and manage certs" .-> CDN
    CMS -. "Issue and manage certs" .-> ALB
    CMS -. "Issue / distribute per mechanism" .-> APP
~~~

In practice, not every architecture includes CDN, WAF, and ALB; the diagram shows a multi-tier path. When every hop uses HTTPS, **each hop has its own TLS termination point**, requiring checks on each cert/CA and client config. Updating the browser-facing cert on CDN does not automatically update the cert between CDN and origin.

| TLS Termination Point | Where Certificates Are Managed | What to Confirm |
| --- | --- | --- |
| CDN / WAF | Certificate bound to domain or HTTPS listener | Domain, origin config, edge cert, SNI, and origin HTTPS mode |
| ALB / SLB | HTTPS listener and referenced certificate resource | Which cert listener uses, default vs. SNI certificates |
| API Gateway | Custom domain and product HTTPS config | API domain cert and supported quotas/features |
| Self-managed ECS | Nginx/Apache/Tomcat or local reverse proxy | File paths, private key permissions, reload config, TLS chain |
| ACK | Ingress controller, ALB Ingress, gateway, or Pod | Whether TLS terminates at ALB or inside Pod; which controller/Secret owns config |
| OSS custom domain / other services | Per service HTTPS features | Certificate deployed at the exact public HTTPS handler |

Alibaba Cloud provides certificate deployment methods to several cloud products (including CDN, WAF, ALB, API Gateway, and supported ACK scenarios). **Do not assume one action applies to every region, version, and product**; check supported lists, task types, and limits before configuring. Some deployment mechanisms only update an existing certificate rather than provisioning or enabling HTTPS for the first time.

## 4. Three Distinct Lifecycles: Subscription, Certificate, and Deployment

This is the most critical distinction when automating on Alibaba Cloud.

| Lifecycle | Events to Manage | Right Outcome | Risk If Conflated |
| --- | --- | --- | --- |
| **Subscription / service entitlement** | Purchase, term renewal, billing | Continued entitlement to request certificates under the plan | Subscription active while live served certificate has expired |
| **CA-issued certificate** | Domain validation, re-issuance, key rotation, replacing cert before Not After | Fresh valid certificate matching domain | Subscription renewed yet no new certificate exists |
| **Endpoint deployment** | Binding new cert to CDN/WAF/ALB/ECS/ACK, reload/sync | Clients connect and receive the new certificate | Console shows newly issued while website still serves old cert |

Per **Alibaba Cloud SSL Certificate Management V2.0** documentation updated in 2026:

- **Subscription auto-renewal** automatically pays/extends the **service term** when conditions are met; it **does not extend the Not After date of an already-issued certificate**.
- **Automatic hosting / auto-managed certificates** can automatically submit requests for the next certificate ahead of expiry and deploy it to linked Alibaba Cloud services **when conditions are satisfied**.
- DV certificates can validate automatically when domain/DNS is managed appropriately or delegated; for OV/EV, CA organizational verification may require human steps.
- **Externally uploaded certificates** may have hosting limitations; manage their lifecycle at the original issuer or migrate to a service-supported method.
- Legacy certificate management and V2.0 differ in features. Track hosting state, active certificate validity, subscription, and deployment using distinct fields.

**Enabling "Auto-Renewal" once never means you can forget certificates.** Even with automated hosting and deployment, monitor re-issuance, DNS changes, CA validation prompts, deployment errors, and the real certificate served to users.

### 4.1. Certificate Validity Need Not Equal Subscription Term

A subscription may span months or years while each CA-issued certificate has a shorter validity window under industry rules and product types. At the time of writing, industry validity rules and milestones are evolving; never hardcode an assumption that every certificate always lasts 365 or 90 days.

Hypothetical example:

~~~text
Service subscription: 01/01/2027 ---------- 01/01/2028
Certificate A:        01/01/2027 -- 01/07/2027
Certificate B:                     20/06/2027 -- 20/12/2027
Certificate C:                                   10/12/2027 -- ...
~~~

Exact dates, overlap, and limits are illustrative only. Always keep an **overlap window** to deploy the new certificate and roll back if errors occur before the old certificate expires.

## 5. Certificate Issuance and Domain Ownership Validation

### 5.1. Selecting Certificates and Domains

Build an inventory by hostname or SAN, then choose:

- **DV** when proving domain control suffices.
- **OV/EV** when organizational vetting is required by enterprise policy, accounting for longer verification timelines.
- **Single-domain, wildcard, or SAN certificates** depending on usage scope and blast-radius isolation.
- **Keys and algorithms** compatible with clients (e.g., RSA/ECDSA per service and device constraints), with a key-pair rotation plan.
- **CA / Certificate Management Service** matching budget, SLA, and automation needs.

Audit every hostname accessed by clients, including HTTP-to-HTTPS redirects, with/without `www` subdomains, OSS/API custom domains, and CDN/WAF domains.

### 5.2. Domain Validation: DNS-01 and HTTP-01

Two common methods in ACME flows:

| Method | Mechanism | Best For | Limitations |
| --- | --- | --- | --- |
| DNS-01 | Proves domain control via challenge TXT record | Wildcards, non-public internal services, automated DNS APIs | Needs DNS write access; DNS propagation and delegation can fail |
| HTTP-01 | CA fetches HTTP challenge at a specified hostname path | Public web/APIs with proper HTTP routing | Incompatible with ACME wildcards; proxies/WAFs/redirects can block access |

Validation in **Certificate Management Service** may use different names and UI steps than raw ACME, such as entering TXT records instructed by the CA or automatic verification via Alibaba Cloud DNS. Do not assume all commercial certificates support the same ACME protocol or validation methods.

Example command verifying an ACME DNS-01 TXT record:

~~~bash
dig TXT _acme-challenge.api.example.com +short
~~~

The TXT value is only a CA challenge token, not a private key. Replace the example domain with a real one; depending on the service, you may need CNAME records or console-provided values instead of direct TXT records.

### 5.3. Scoping DNS Permissions for Automation

DNS modification is sensitive: anyone able to add validation records may be able to request certificates for certain hostnames if other conditions pass. Apply:

1. Dedicated RAM role or authorization for certificate workflows following least privilege.
2. Scope permissions only to the required DNS zone/records where narrow scoping is supported.
3. Never hardcode AccessKeys in manifests, scripts, or repositories; prefer short-lived credentials and supported workload identities.
4. Maintain audit logs for DNS edits, certificate requests, and permission changes.
5. Never arbitrarily delete challenge/delegation records serving automated renewal.

For domains on third-party DNS, verify automated certificate product support: automatic record creation may be unavailable or require delegation/coordination. Never migrate production DNS solely to test a lab scenario.

## 6. Organizing Lifecycle via Certificate Management Service

### 6.1. Centralized Inventory

In the Certificate Management Service console, identify which management version holds each certificate. For every certificate, record at minimum:

| Field | Example | Meaning |
| --- | --- | --- |
| Domain/SAN | `api.example.com` | Covered identity scope |
| Certificate fingerprint/serial | Measured live value | Distinguishes issuances |
| Type/issuer | DV / specific CA | Validation workflow, trust |
| Not Before, Not After | UTC timestamps | Tracks current cert expiry |
| Subscription expiry | Term end date | Tracks service issuance/renewal entitlement |
| Auto-hosting status | Enabled / Disabled | Whether new certs are auto-requested |
| Auto-renewal status | Enabled / Disabled | Whether service subscription auto-renews/bills |
| Deployment targets | WAF domain, ALB listener, ECS host | Where certificates must be updated |
| Owner / on-call | Responsible team | Who handles issuance or deployment failures |
| Last verified at | External verification timestamp | Proof of what cert is actually served |

Do not rely solely on console inventory if certificates are also issued by external CAs or Kubernetes cert-manager. A live domain may serve a certificate that no longer matches what is shown in a single console view.

### 6.2. Workflow Steps for Commercial Certificates

Per Certificate Management Service V2.0 guidance, a typical lifecycle includes:

1. **Purchase/create subscription** by certificate type and term.
2. **Apply** with domain/SAN info and appropriate CSR/key strategy.
3. **Domain validation** and organizational vetting where applicable.
4. **Issued:** valid certificate issued by the CA.
5. **Deploy:** attach certificate to exact TLS termination points.
6. **Verify:** probe live via HTTPS/SNI from clients, confirming fingerprint/expiry/chain.
7. **Monitor and rotate:** ahead of expiry, issue a new certificate, deploy, validate, then retire the old cert after transition.

A successful purchase **does not mean the certificate is issued**, and **Issued does not mean the public service is serving the new certificate**.

### 6.3. Prerequisites for Hosting and Automated Deployment

For end-to-end automation, answer every question:

- **Who detects expiry?** Certificate Management Service, cert-manager, or a custom scheduled job?
- **Who requests re-issuance?** Managed hosting, ACME client, or enterprise CA workflow?
- **Who validates the domain?** DNS API, HTTP challenge, or human operator?
- **Who holds the private key?** Cloud service, software on ECS, ACK Secret, or HSM/KMS?
- **Who deploys to TLS endpoints?** Cloud product deployment task, controller, agent, or CI/CD pipeline?
- **Who verifies cutover?** Health checks and client TLS handshakes against the real hostname.
- **Who responds when automation fails?** On-call responders, alerts, and runbooks.

In V2.0, enabling auto-hosting on eligible certificates is **a step that must be verified**. In some scenarios, auto-deployment to linked cloud services occurs upon issuance; self-managed ECS servers may require a deployment task/agent or separate script. Never treat "hosting enabled" as proof ECS/Nginx is serving the new certificate.

### 6.4. Selecting Deployment Methods by Target

| Target | Appropriate Method | Verification Step |
| --- | --- | --- |
| CDN/WAF/ALB/CLB and supported services | Deploy via Certificate Management Service or product console config | Probe live HTTPS domain and listener/SNI |
| ECS running Nginx/Apache | Supported server deployment mechanism, agent, or secure internal script | Inspect files, reload, and test client TLS handshake |
| ACK using ALB Ingress | Can combine cert-manager with ALB Ingress controller in supported versions/scenarios | Certificate/Secret/Ingress/ALB listener all match new cert |
| ACK terminating TLS in Pod | cert-manager or controlled Secret push pipeline | Pod mounts/reads new cert and reloads cleanly |
| Apps using internal CAs | Private CA + dedicated issuance/trust-chain push mechanism | Client and server trust the exact CA and cert is valid |

Alibaba Cloud provides deployment tasks to cloud products and servers, yet some tasks **only support updating existing certificates**, or have OS, web-server version, and instance-type restrictions. Always verify compatibility before automating or replacing files in production.

## 7. Verifying the Live Served Certificate

### 7.1. Checking Certificates Externally on Endpoints

This is the most important post-deployment check: which certificate do browsers or clients actually receive?

~~~bash
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -showcerts </dev/null
~~~

The **-servername** flag sends SNI to select the right certificate on multi-domain servers. Inspect the certificate chain and verification section in the output. In multi-origin/multi-region setups, test every entrypoint from multiple valid client locations.

Quickly extract expiration details of the leaf certificate returned by the server:

~~~bash
openssl s_client -connect api.example.com:443 \
  -servername api.example.com </dev/null 2>/dev/null \
  | openssl x509 -noout -dates -subject -issuer -fingerprint -sha256
~~~

This command **reads and prints the leaf certificate**; it does not replace full hostname, trust-chain, and client TLS policy validation. If the TLS handshake fails, the pipeline gets no certificate to parse; always check exit codes and output rather than assuming success.

### 7.2. What Must Match?

| Check Point | Expected Result | Common Errors |
| --- | --- | --- |
| DNS | Domain resolves to the right entrypoint | Resolver caching stale records |
| SNI / SAN | Certificate covers the requested hostname | Wrong domain/default listener cert attached |
| Trust chain | Valid chain against client truststore | Missing intermediate, untrusted CA |
| Not Before / Not After | Certificate within validity window | Service still using old cert or clock skew |
| Serial/fingerprint | Matches new issuance per rollout plan | One edge/region/replica not updated yet |
| Protocol/TLS | TLS policy compatible with supported clients | Enabled only protocols/ciphers legacy clients lack |
| Redirects | HTTP→HTTPS targets the right domain | Redirect loop or target hostname missing from SAN |

**Never test just once in one browser:** CDN edges are distributed, ALB has multiple listeners, ACK has multiple ingresses, or some Pods may not have reloaded. If clients in different regions see different certificates, inspect deployment status per point.

## 8. Automating for ECS and Nginx

### 8.1. Principles for Zero-Disruption Deployment

For self-managed servers, a safe certificate deployment workflow includes:

1. Fetch the new certificate from an authorized CA/system.
2. Verify the private key matches the certificate, SAN, chain, and validity window before touching the web server.
3. Write to a new staging path with minimal file permissions; avoid overwriting files actively read by Nginx whenever possible.
4. Test Nginx config against the new file set.
5. Atomically update references or symlinks as supported, then run **graceful reload**.
6. Probe live HTTPS against the hostname/port with SNI.
7. On failure, revert to the previous certificate reference **while it remains valid**, reload, alert, and investigate.

Conceptual Nginx configuration:

~~~nginx
server {
    listen 443 ssl;
    server_name api.example.com;

    ssl_certificate     /etc/nginx/tls/live/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/live/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
~~~

Once new files are deployed and permissions verified:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

If the config test fails, **do not reload**; these two commands are gated sequential steps. Production scripts must check exit codes, capture error logs, and reload only on successful validation. Never run the example directly if paths/files do not exist.

### 8.2. Private Key Management

Private keys are critical secrets. Principles:

- Generate private keys in trusted environments, preferring non-exportable keys where HSM/services support them.
- Never send private keys over chat, email, logs, tickets, or Git commits; never Base64-encode them and call them encrypted.
- Restrict file permissions and OS accounts to only processes genuinely needing read access.
- Keep encrypted backups if policy requires; document recovery procedures.
- Rotate key pairs upon certificate re-issuance per policy, and unconditionally after suspected key compromise.
- If using agents or deployment systems, grant least privilege, monitor audit logs, and avoid long-lived AccessKeys.

Issuing a new certificate with the same private key may be valid in some workflows, but prolongs exposure if the key was compromised. Prefer generating fresh keys on re-issuance with a safe cutover plan.

## 9. Automating in Kubernetes ACK with cert-manager

### 9.1. Role of cert-manager

**cert-manager** is a Kubernetes controller managing certificate resources. Integrated with a compatible **ACME issuer**, it issues and renews certificates ahead of expiry. The controller updates a Kubernetes **Secret of type `kubernetes.io/tls`** holding `tls.crt` and `tls.key`. Ingresses or apps reference that Secret.

Alibaba Cloud provides guidance for **cert-manager with ALB Ingress**: cert-manager handles ACME DNS-01/HTTP-01 challenges; the ALB Ingress controller reads the certificate from the Secret, syncs it to Certificate Management Service, and updates the HTTPS listener via supported mechanisms. Verify ACK version, ALB Ingress controller version, and exact TLS termination paths before adopting.

~~~mermaid
flowchart TD
    CERT["Certificate CRD"] --> CM["cert-manager controller"]
    ISS["Issuer / ClusterIssuer"] --> CM
    CM --> ACME["ACME challenge + CA"]
    ACME --> CM
    CM --> SECRET["Kubernetes TLS Secret"]
    SECRET --> INGRESS["Ingress / Gateway / ALB controller"]
    INGRESS --> CLIENT["TLS endpoint for clients"]
    CLIENT -. "Test leaf cert and chain" .-> VERIFY["Monitoring / alert"]
~~~

### 9.2. Sample Certificate Resource

Suppose the cluster already has cert-manager and a **ClusterIssuer** named **public-acme-production** properly configured with an ACME CA and DNS/HTTP solver:

~~~yaml
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: api-example-com
  namespace: demo
spec:
  secretName: api-example-com-tls
  dnsNames:
    - api.example.com
  issuerRef:
    name: public-acme-production
    kind: ClusterIssuer
~~~

This manifest **does not work on its own** without a configured ClusterIssuer, solver, DNS/Ingress permissions, and real domain. It is a template only and creates no production CA account. In real deployments, configure issuers/solvers separately and verify every step from challenge to Secret.

Inspection commands without printing the private key:

~~~bash
kubectl -n demo get certificate
kubectl -n demo describe certificate api-example-com
kubectl -n demo get certificaterequests
kubectl -n demo get orders
kubectl -n demo get challenges
kubectl -n demo get secret api-example-com-tls \
  -o jsonpath='{.type}'
~~~

Depending on state and CRD version, transient resources like Order/Challenge may disappear once issuance completes. Never dump full YAML/JSON of TLS Secrets to logs because **tls.key** is merely Base64-encoded and trivially decoded.

### 9.3. Avoiding Conflicts Between Multiple Management Controllers

If cert-manager owns the TLS Secret, let that controller update the Secret. If using **Certificate Management Service deployment tasks** for ACK, follow the product-supported resource update model. **Never let two controllers/agents write to the same Secret or listener** without coordination; reconciliation loops can revert certificates back to old versions.

Examples:

- **Model A:** cert-manager owns the Certificate/Secret; ALB Ingress controller syncs content to the ALB listener.
- **Model B:** Certificate Management Service owns the certificate and its deployment task updates supported resources; do not also run cert-manager overwriting them.
- **Model C:** Pod-level TLS termination; containers/reverse proxies must watch and reload new files/Secrets. Updating a Secret does not guarantee the app process reloads automatically.

With HTTP-01, ensure ingress/WAF/CDN do not break challenge paths; with DNS-01, ensure trusted DNS permissions and propagation checks. For wildcards, prefer DNS-01 where CA-supported.

## 10. Expiry Tracking and Automated Checks

### 10.1. Measuring Remaining Time

Given a certificate's **Not After** timestamp, days remaining at check time are:

~~~text
days_until_expiry = (not_after_utc - now_utc) / 86400
~~~

Handle timezones and clocks consistently rather than converting to local calendar dates and dropping hours. Never confuse **subscription end date** with **certificate Not After**.

Some tools export metrics like **ssl_cert_not_after** or **probe_ssl_earliest_cert_expiry**, though exact names depend on the exporter. With Prometheus/Blackbox Exporter, check exact metric names/labels before writing PromQL. With Unix timestamps in seconds, an alert concept might be:

~~~promql
(probe_ssl_earliest_cert_expiry - time()) / 86400 < 14
~~~

This expression works only when the exporter emits that metric and targets are configured completely. Add a separate alert when a target **is not being probed**, rather than misinterpreting missing metrics as valid certificates.

### 10.2. Policy-Driven Alert Thresholds

Illustrative internal policy example:

| Time Left Until Not After | Severity | Action |
| --- | --- | --- |
| 30 days | Early notice | Verify CA, DNS permissions, hosting status, and deployment targets |
| 14 days | Action needed | Inspect renewal request, domain/OV/EV validation, and test deployment |
| 7 days | Urgent | Escalate to on-call and owner; prepare manual re-issuance fallback |
| 3 days | Critical incident | Prioritize cert replacement, monitor every endpoint, prepare for disruption |
| Expired | Incident | Restore valid HTTPS, verify end-to-end, conduct postmortem |

Thresholds are not mandatory Alibaba Cloud defaults. For short-lived certs or CAs with lengthy organizational vetting, adjust thresholds earlier. Never wait until 1–2 days before expiry to start renewal.

### 10.3. Two Complementary Observability Sources

**Control-plane:** Certificate Management Service or cert-manager status, Orders/Challenges, deployment tasks, billing/validation notices.

**Data-plane:** the certificate clients receive over DNS/SNI on real domains, validity/chain, TLS latency, handshake errors, and app responses post-cutover.

Control-plane monitoring alone misses cases where a new cert was issued yet an ALB listener or CDN edge still serves the old cert. Data-plane monitoring alone misses why the next issuance is stuck.

## 11. Designing Fault-Tolerant Automated Renewal Workflows

### 11.1. Proposed State Machine

~~~mermaid
stateDiagram-v2
    [*] --> Discovered
    Discovered --> Healthy: Certificate valid
    Healthy --> RenewalDue: Renewal threshold reached
    RenewalDue --> Validating: Request issuance + domain validation
    Validating --> Issued: CA issues new cert
    Validating --> Failed: DNS/CA/authorization error
    Issued --> Deploying: Start target updates
    Deploying --> Verifying: Deployment succeeded
    Deploying --> Failed: Task/agent/controller error
    Verifying --> Healthy: Live TLS endpoint verified
    Verifying --> Failed: Wrong SAN/chain/fingerprint
    Failed --> RenewalDue: Fix root cause and bounded retry
~~~

In production operations, persist state, retry timestamps, request IDs, deployment versions, and certificate fingerprints to distinguish fresh runs from retries.

### 11.2. Criteria to Mark a Certificate Rotation Successful

A workflow reports **SUCCESS** only when:

1. CA issued a new valid certificate with the right SANs.
2. Private key matches the certificate and is securely managed.
3. Certificate/chain is deployed to every mandatory endpoint.
4. Client HTTPS/SNI checks from public or internal paths observe the right certificate.
5. Applications return expected responses without notable spikes in handshake errors/5xx.
6. Alerts and monitoring confirm no endpoint still serves the expiring certificate.

Only then retire/revoke old resources per policy and overlap window. **Never delete old keys/certificates prematurely** while the new certificate might need rollback; conversely, never retain old private keys indefinitely without reason.

### 11.3. Retries and Rollback

- Retry transient errors (DNS propagation, CA timeouts, API throttling) with exponential backoff and retry caps.
- Do not retry endlessly on bad domain validation or missing IAM/RAM permissions; raise an actionable incident.
- Maintain a strict list of mandatory deployment targets: avoid partial deployments reporting SUCCESS.
- Stamp every certificate update with fingerprint/serial to identify which version is live.
- Rollback is safe only if the previous certificate **is still unexpired, unrevoked, and not suspected of key compromise**.
- If a private key is compromised, never revert to the old cert using that key; generate a fresh key, re-issue, and revoke per CA procedures.

### 11.4. Responsibility Matrix

| Role | Responsibility |
| --- | --- |
| Domain owner | DNS, domain administration, ownership verification |
| Security/PKI team | CAs, key policies, algorithms, revocation, exceptions |
| Platform/cloud team | Certificate Management Service, RAM, ALB/CDN/WAF, automation |
| Application team | HTTPS endpoints, readiness, reload, and functional testing |
| Operations/on-call | Alerts, incidents, rollback, cross-endpoint status tracking |

When one certificate serves multiple services, assign **one coordinating owner** so team A does not update CDN while team B forgets API Gateway or origin.

## 12. Runbooks for Certificate Incidents

### 12.1. Certificate Issued, Yet Browsers Report Expired

Check in sequence:

1. Which CDN/WAF/ALB or ECS IP do domain and DNS currently resolve to?
2. Where does TLS terminate, and are there multiple listeners, regions, or edges?
3. Use OpenSSL with SNI to read live **Not After**, SAN, and fingerprint.
4. Compare with the new certificate in Certificate Management Service or cert-manager.
5. Look for failed deployment tasks, un-updated listeners, un-reloaded Nginx, or Pods missing Secret updates.
6. Redeploy to missing targets; verify every path, then flush caches/edges if needed.

**Never conclude from console status saying "Issued".** Only a client handshake confirms what is actually served.

### 12.2. Renewal Fails During Domain Validation

Inspect:

- Whether TXT/CNAME/HTTP challenge exists with the exact CA-issued value.
- Whether DNS NS delegation, propagation, split-horizon DNS, proxy/CDN records, or redirects interfere with challenges.
- Whether domain CAA records permit that Certificate Authority to issue.
- Whether the account/role has permission to update records or approve manually.
- Whether domain registration, ownership, and organizational vetting remain valid.
- Exact CA error message and whether issuance rate limits were hit.

Do not hammer re-issuance requests before fixing the root cause; you risk hitting CA rate limits.

### 12.3. Wrong Hostname or Missing Intermediate Chain

Compare requested hostname against actual SANs; check SNI and default listener certificates. For missing chains, deploy the CA-provided fullchain at the TLS termination point; never work around by disabling client TLS verification. For private CAs, distribute trusted root/intermediate CAs to authorized clients.

### 12.4. Suspected Certificate or Private Key Compromise

This is a security incident, not merely an expiry issue:

1. Identify secret scope, environments, and all endpoints sharing the key.
2. Generate a fresh key pair in a trusted environment.
3. Issue a new certificate and deploy across all required TLS endpoints.
4. Request revocation of the affected certificate per CA procedures; confirm client revocation-checking policies.
5. Invalidate related leaked credentials/permissions (if any) and review audit logs.
6. Verify every endpoint post-rotation, investigate root cause of the leak, and harden key protections.

Never paste private key contents into incident reports; reference certs by fingerprint/serial.

### 12.5. Less Obvious Failure Modes

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| Only one subset of clients errors | Different truststore/cipher policies | Client OS, chain, algorithms, TLS version |
| Only one region/edge serves old cert | Incomplete deployment sync | Fingerprint per entrypoint/location |
| ACK Secret has new cert but ALB still old | Controller not reconciled or ownership conflict | Ingress/ALB controller status and cert binding |
| Nginx serves old file post-deploy | Not reloaded or wrong symlink/file path | Nginx config and live handshake cert |
| Auto-renewal stops unexpectedly | Expired subscription, payment failure, missing DNS permissions, or changed CA rules | Subscription, hosting, and validation statuses |
| Unexpired cert still breaks HTTPS | Wrong SAN, chain, SNI, key pair, or TLS policy | Inspect full TLS handshake |

## 13. Costs, Access Permissions, and Governance

### 13.1. Costs to Track

Costs may include: commercial certificate subscriptions, managed/hosting service tiers, deployment task quotas, Private CA fees, domain/expiry monitoring, KMS/HSM usage, logging, and underlying infrastructure (ALB/CDN/WAF/SLB). Using cert-manager with ACME CAs can reduce certificate fees while still incurring controller, DNS API, ingress, and monitoring operational costs.

Never treat placeholder assumptions as official Alibaba Cloud pricing. Prices, free tiers, quotas, supported certificate types, and deployment fees vary by product, region, and time; check the console and current billing docs before finalizing budgets.

### 13.2. Least Privilege and Auditing

- Separate permissions for **requesting issuance**, **managing DNS**, **accessing private keys**, **deploying**, and **reading logs**.
- Prefer RAM roles or workload identities where environment-supported; minimize long-lived AccessKeys.
- Never print private keys in CI logs, echoed environment variables, or public build artifacts.
- Log all changes to domain validation, certificates, deployment tasks, listeners, and Secrets as permitted.
- Restrict operational account access and maintain offboarding/role-change recovery procedures.
- Define secret backup/retention policies and audit who reuses one private key across multiple services.

Never grant account-wide Alibaba Cloud admin permissions to a job that only updates a DNS challenge record or a single TLS listener.

## 14. Hands-on Lab: Rotating Web/API Certificates

### 14.1. Environment

Assume you have an authorized lab environment on Alibaba Cloud with:

- Test domain **api.example.com** (replace with a real domain you control).
- An HTTPS endpoint via **ALB or Nginx on ECS**; **ACK ALB Ingress** may be used if focusing on Kubernetes.
- Permissions for DNS management and Certificate Management Service or cert-manager.
- Client access to test HTTPS with OpenSSL/curl.
- Never place real private keys into Git, lab submissions, or screenshots.

### 14.2. Steps

**Step 1 — Inventory:** record hostname/SAN, TLS termination point, owner, issuer, fingerprint, Not After, subscription expiry, and current deployment mechanism.

**Step 2 — Measure baseline:** from a client, retrieve the live hostname's certificate, recording Not After, issuer, SAN, fingerprint, chain status, and HTTPS response. Check differences across layers if CDN/WAF/ALB exist.

**Step 3 — Design issuance/renewal:** select DV/OV/EV, domain validation method, and CA. If using Certificate Management Service V2.0, check hosting and auto-renewal separately; if using cert-manager, verify Issuer and solver work.

**Step 4 — Issue a new lab certificate:** complete domain validation; confirm the new cert, key pair, and chain are valid. Never tamper with production data just to simulate near-expiry.

**Step 5 — Deploy:** run deployment appropriate to ALB/CDN/WAF/ECS or ACK controller within an approved scope. Keep the old valid cert available for rollback if policy permits.

**Step 6 — Verify:** probe with SNI against the real hostname for the new fingerprint, confirm error-free HTTPS, valid app responses, and no TLS failure spikes in logs/monitoring.

**Step 7 — Safe failure simulation:** in the lab, test a configuration missing DNS update permissions or pointing to a non-existent deployment target; observe workflow failure reporting and alerting. Restore valid settings and re-verify.

**Step 8 — Finalize runbook:** lock in alert thresholds, on-call owners, validation fixes, retry logic, fingerprint checks, and rollback criteria.

### 14.3. Acceptance Table

| Criterion | Required Evidence |
| --- | --- |
| Inventory | Complete list of hostnames, endpoints, owners, and Not After dates |
| Domain ownership | Successful domain validation without leaking DNS credentials |
| Issuance | New certificate has appropriate SAN/issuer/chain |
| Automation | Explicitly documents subscription, hosting, issuance, and deployment states separately |
| Deployment | New cert attached to the right listener/ingress/web server |
| Data-plane | Client OpenSSL/curl returns the new valid certificate |
| Monitoring | Expiry and renewal/deployment failure alerts tested |
| Security | No private keys in repos/logs; execution permissions scoped |
| Recovery | Rollback or emergency procedure documented and lab-tested |

### 14.4. Self-Check Questions

1. Why can a certificate subscription still be active while browsers warn the certificate is expired?
2. A new certificate shows Issued status, yet the website still serves the old certificate: which layers must be checked?
3. In a CDN → WAF → ALB → ECS path, how many TLS termination points can exist depending on configuration, and how must they be monitored?
4. When using cert-manager on ACK, why shouldn't another controller simultaneously edit the TLS Secret?
5. Why do wildcards usually require DNS-01 in ACME, and why must DNS permissions be restricted?
6. When a private key is suspected compromised, should you roll back to the old certificate sharing that key?

## 15. Production Readiness Checklist

- [ ] Inventory tracks hostname/SAN, owner, Not After, subscription expiry, issuer, endpoint, and fingerprint.
- [ ] Actual TLS termination points verified across CDN/WAF/ALB/ECS/ACK/API Gateway.
- [ ] Certificate, private key, and full chain validated; private key access tightly restricted.
- [ ] Subscription auto-renewal distinguished from auto-hosting/re-issuance and automated deployment.
- [ ] DNS validation works; DNS update account/role follows least privilege.
- [ ] On ACK, one clear controller/source owns each Secret/listener to prevent reconciliation conflicts.
- [ ] On ECS, config validation gates reloads, and rollback applies only if the old cert remains safe and valid.
- [ ] Post-deployment checks verified hostname/SNI, SAN, chain, and fingerprint from real clients.
- [ ] Alerts configured for approaching expiry, issuance failures, deployment failures, and unprobed endpoints.
- [ ] Periodic review scheduled for CA policies, certificate limits, subscriptions, billing, and product changes.
- [ ] Tested recovery workflows for failed DNS challenges or partially deployed certificates.
- [ ] Zero private keys or DNS/Alibaba Cloud tokens in Git, logs, tickets, or lab submissions.

Reliable certificate management is managing **a chain of states from domain → CA → certificate → TLS termination point → client**. Combining Certificate Management Service, RAM permissions, DNS, edge/load balancer products, ECS, and ACK with expiry monitoring reduces HTTPS outage risk and limits private key exposure.

## Official References

- Alibaba Cloud, [SSL Certificate renewal and expiration](https://www.alibabacloud.com/help/en/ssl-certificate/ssl-official-certificate-renewal): distinguishing subscription renewal from certificate issuance/deployment.
- Alibaba Cloud, [Enable certificate hosting](https://www.alibabacloud.com/help/en/ssl-certificate/enable-certificate-hosting): automated hosting and auto-renewal.
- Alibaba Cloud, [SSL Certificates Service V2.0](https://www.alibabacloud.com/help/en/ssl-certificate/ssl-certificate-management-v2-operation-guide): purchasing, issuing, domain validation, and deployment.
- Alibaba Cloud, [Overview of SSL certificate deployment methods](https://www.alibabacloud.com/help/en/ssl-certificate/ssl-certificate-deployment-scheme-selection): choosing certificate deployment targets.
- Alibaba Cloud, [Deploy SSL certificates to cloud services](https://www.alibabacloud.com/help/en/ssl-certificate/deploy-ssl-certificates-to-alibaba-cloud-services): supported products and deployment tasks.
- Alibaba Cloud ACK, [Use cert-manager with ALB Ingress to automate TLS certificates](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-cert-manager-with-alb-ingress-to-automate-tls-certificates): ACME flow, Secrets, and ALB Ingress.

> **Update notice:** Service documentation and CA policies may change by version, region, and time. Before applying to production resources, verify documentation dates and live features in your account console.
