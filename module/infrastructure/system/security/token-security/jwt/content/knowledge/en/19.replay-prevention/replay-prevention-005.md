# Limitations of Binding by IP or Device Fingerprint

## 1. Why Are IP and Device Fingerprints Often Used to Prevent Replay?

When a bearer token is stolen, an attacker can replay the token from another machine or network. Therefore, systems sometimes try to bind a token or login session to an IP address, browser details, or a device fingerprint. If a subsequent request has a different IP or fingerprint than the original request, the system may suspect the token was copied.

This idea is useful as a **risk signal**, but it has major limitations:

- IPs can change during a legitimate session or be shared by many users.
- Fingerprints can change after software updates and can be spoofed.
- Attackers can use the same VPN, proxy, corporate network, or browser environment as the victim.
- Collecting fingerprints can affect privacy and create user-tracking capabilities.

Consequently, IP addresses and device fingerprints do not cryptographically prove that a request came from the exact device that received the token. They are not equivalent to sender-constrained tokens, where the client must prove possession of a private key or certificate bound to the token.

With JWTs, a claim containing an IP or fingerprint does not automatically create a secure anti-replay mechanism either. If a system decides to use these signals, it must clearly define that they only serve anomaly detection, when rejection is permitted, and how legitimate data changes are handled.

This content belongs to the Security - JSON Web Token (JWT) module, Replay Prevention chapter. The scope is general token security, independent of Java, Spring Security, or any specific platform.

## 2. Distinguishing Three Concepts: Signal, Binding, and Proof-of-Possession

Mechanisms often grouped under "device binding" offer very different levels of assurance:

| Mechanism | Inspected Data | Assurance Level |
| --- | --- | --- |
| IP reputation / IP consistency | IP address, ASN, network region, or access history | Risk signal; does not uniquely identify a user or device |
| Device/browser fingerprint | Set of hardware, OS, browser, and environment attributes | Probabilistic signal; can change or be spoofed |
| Stored session context | Session details recorded server-side | Can detect context shifts; still depends on signal quality and stored state |
| Cryptographic sender constraint | Proof signature via private key or client certificate | Evidence that the request is authorized to use the corresponding key, if verified properly |

**Binding based on IP/fingerprint** is usually a comparison of observed metadata. **Proof-of-possession** is a cryptographic check proving the sender holds the corresponding private key.

A system can combine mechanisms: use IP/fingerprint to evaluate risk while using DPoP or mTLS to bind the token to a key. Do not elevate a probabilistic signal into strong authentication proof.

## 3. Limitations of Binding by IP Address

### 3.1. Many Users Can Share One IP

A public IP address typically represents a network egress point, not a single user or device. Many people can appear behind the same IP:

- Office or campus networks using NAT.
- Many mobile subscribers routed through carrier-grade NAT (CGNAT).
- Households or public spaces sharing a router.
- Users of a VPN or proxy exiting through one egress IP.
- Multiple cloud workloads sharing a NAT gateway.

If a system treats an IP as a unique identifier, legitimate requests from multiple people may be merged into one device. Conversely, an attacker can be on the same network or same VPN as the victim, causing the IP comparison to still match.

### 3.2. IPs Can Change During a Legitimate Session

A legitimate user can change IP without changing device or session:

- Phones switching between Wi-Fi and cellular networks.
- Devices moving between cellular towers.
- ISPs assigning dynamic addresses.
- VPNs automatically switching servers or exit regions.
- IPv4 and IPv6 connections being selected differently across requests.
- Corporate networks rerouting or failing over to a different egress.

Strict binding to an exact IP address can cause valid tokens to be rejected mid-session. This creates false positives and leads to an unstable login experience.

### 3.3. IP Addresses Do Not Prove Exact Geographic Location

IP geolocation usually only estimates country, region, city, or network provider. Data can be inaccurate or outdated. IPs from VPNs, proxies, clouds, and mobile networks may appear far from the user's actual location.

Do not infer that a request certainly came from a specific city or country based solely on IP. "Impossible travel" or a country change within a short time can serve as an investigative signal, but may also stem from VPNs, routing, or inaccurate geolocation data.

### 3.4. Prefix Binding Also Has Trade-offs

Some systems match subnets or prefixes instead of exact IPs—for example, comparing only the IPv4 network portion or an IPv6 prefix. This reduces some false positives when addresses shift within the same network, yet:

- Many users still share the prefix.
- Legitimate users can still switch to another prefix.
- Attackers can be on the same network or egress range.
- Too broad a prefix weakens differentiation; too narrow a prefix causes false rejections.

No single prefix length fits every ISP, organization, and deployment model. If prefixes are used, base them on operational telemetry and risk assessment, and never treat them as a standalone authentication mechanism.

## 4. Proxies, VPNs, and Untrusted IP Sources

### 4.1. Forwarding Headers Are Not Automatically the Real IP

Applications commonly run behind reverse proxies, load balancers, CDNs, or API gateways. In that setup, the direct connection address the application sees may be the proxy. Some infrastructure forwards the client address via headers like `Forwarded` or `X-Forwarded-For`.

These headers can be self-sent or spoofed by clients if the proxy does not strip and overwrite them properly. If an application takes the first element of `X-Forwarded-For` without identifying a trusted proxy chain, an attacker can assert an arbitrary IP.

Safe rules:

1. Trust IP forwarding headers only from explicitly configured trusted proxies/gateways.
2. Edge proxies must strip client-supplied values and rewrite the header per standard rules.
3. Explicitly define the order and hop count of the proxy chain.
4. Extract the client address only after walking the chain from trusted proxies.
5. Never use forwarding headers as authentication proof; they are strictly a normalized network signal source.

### 4.2. VPNs, Proxies, and Tor

A VPN or proxy can make multiple devices appear under one IP, or make one device appear under multiple IPs. An attacker can deliberately pick a VPN/proxy near the victim's network to minimize differences.

Detecting an IP belonging to a VPN, hosting provider, or Tor can be a risk signal, but it is not enough to conclude the user is malicious. Many legitimate users require VPNs for work, privacy, or network policies.

Do not automatically lock accounts solely because a VPN/proxy is detected. Combine this signal with other anomalies and require step-up authentication.

## 5. Limitations of Device Fingerprinting

A device fingerprint is a collection of attributes observed from the client device or environment. In browsers, attributes may include:

- User-Agent or Client Hints.
- Operating system and browser version.
- Screen dimensions, resolution, or display capabilities.
- Language, timezone, and locale settings.
- Font lists, graphics capabilities, or canvas/WebGL characteristics.
- API capabilities, codecs, input devices, or runtime traits.
- Certain network signals and interaction behaviors.

Combining multiple attributes can yield a relatively distinctive signature at a moment in time. However, it is not a secret key and carries no proof that only the original device could produce that attribute set.

### 5.1. Fingerprints Change Over Time

A fingerprint can change when:

- The browser or operating system updates.
- The user installs extensions or alters settings.
- Screen resolution, language, or timezone changes.
- The user enables private mode or anti-fingerprinting features.
- The device switches between monitors, GPUs, or display environments.
- Browser vendors reduce granularity or standardize APIs.

Therefore, the exact same device can generate different fingerprints between two visits. Requiring an exact fingerprint match can force legitimate users to re-authenticate or trigger false lockouts.

### 5.2. Fingerprints Can Be Spoofed

An attacker can:

- Copy User-Agent, language, timezone, and easily controlled attributes.
- Use the same common OS, browser, or configuration.
- Run browser automation or virtual environments with tuned attributes.
- Use fingerprint modification or normalization tools.
- Compromise the legitimate device itself, where the fingerprint may match completely.

A fingerprint with more attributes does not mean higher cryptographic assurance. Even a highly distinctive set of attributes can be copied or replayed without a private key and challenge-response.

### 5.3. A Fingerprint Is Not a Device Identity

A fingerprint is a measurement of observed traits. A device identity can be grounded in a cryptographic key generated and held inside secure hardware or a platform keystore.

| Attribute | Fingerprint | Device Key |
| --- | --- | --- |
| Has a private secret? | No | Has a private key |
| Can prove possession via signature? | No | Yes |
| Can change after updates? | Often yes | Can be more stable, though still has its own lifecycle |
| Can attributes be copied? | Usually yes | Private key can be protected against extraction |
| Appropriate purpose | Risk signal and probabilistic recognition | Sender constraint or device authentication |

Even device keys require lifecycle management, registration, revocation, and protection against malware or compromise. However, a private-key proof provides an entirely different class of evidence than fingerprint comparison.

## 6. Privacy and Tracking Risks

Fingerprinting can create persistent identifiers even when users clear cookies or switch to private browsing mode. Combining multiple attributes to identify users can increase cross-session or cross-service tracking capabilities.

When designing such a mechanism, consider:

- Is the collection purpose specific and necessary?
- Can the goal be achieved with less invasive signals?
- Is storing the full fingerprint necessary, or only the risk outcome?
- Is retention duration bounded?
- Is data shared across services or third parties?
- Are users informed and given control rights under applicable regulations?
- Are access, deletion, or data-handling mechanisms aligned with privacy policy?

IP addresses and fingerprints may qualify as personal data or identifiable data under applicable laws. Hashing a fingerprint does not automatically make data anonymous; a stable hash can still link activities.

Apply the data minimization principle: collect only necessary signals, restrict purpose and retention period, control access, and avoid sharing raw fingerprints unnecessarily.

## 7. Why Should Raw IPs or Fingerprints Not Be Embedded in JWTs?

Standard JWS JWTs only protect integrity; they do not hide payload contents. Any party holding the token can decode its header and payload. Embedding IP addresses, fingerprints, hardware details, or identifying data inside a JWT risks exposing those values if the token is stored, transmitted, or logged improperly.

Embedding a value in a JWT also fails to solve the problem that it changes:

- If the IP changes, the token may be rejected even for a legitimate user.
- If the fingerprint changes, the token may be rejected after an update.
- If an attacker copies both the token and replicates similar signals, the binding is still bypassed.
- If binding needs updating or revoking, an already-issued JWT cannot be modified while keeping its original signature.

A generally better design keeps risk signals and session context server-side, tied to a session or token family. If binding claims must go into a token under a specific profile, explicitly define semantics, privacy, audience, and verification rules; never treat custom claims as a standard anti-replay mechanism.

## 8. Using IP and Fingerprints as Risk Signals

IPs and device fingerprints can help spot anomalous changes when combined with other context:

- Sudden IP or ASN changes compared to session history.
- A single token appearing across multiple network regions in an implausible timeframe.
- The same refresh token being used from different environments.
- Fingerprint changes coinciding with unusual user agent, session, or behavioral shifts.
- Multiple sensitive requests originating from a new environment.
- Request rates or frequencies diverging sharply from normal behavior.

These signals only raise or lower risk scores. They are not sufficient to prove a token was stolen. A single IP change may be mobile roaming; a new fingerprint may be a browser update.

### 8.1. Example Risk-Based Policy

~~~yaml
sessionRiskPolicy:
  ipChange:
    weight: low
    action: record_signal
  newNetworkAsn:
    weight: medium
    action: combine_with_other_signals
  deviceFingerprintDrift:
    weight: low
    action: record_signal
  impossibleTravel:
    weight: medium
    action: step_up_if_confirmed
  cryptographicProofFailure:
    weight: critical
    action: reject_request
  confirmedRefreshTokenReuse:
    weight: critical
    action: revoke_token_family
~~~

This is merely an illustrative action taxonomy, not a standard scoring rubric. Do not sum scores mechanically without evaluating correlation between signals. A new IP and a new ASN may both stem from one VPN switch, not necessarily two independent pieces of evidence.

### 8.2. Response Actions by Risk Level

| Level | Example Response |
| --- | --- |
| Low | Record signal, allow request, and monitor |
| Medium | Require step-up authentication or device confirmation |
| High | Rate-limit, require re-authentication, or block sensitive operations |
| Very high, with corroborating evidence | Reject request, revoke session/token family, and raise alert |

Do not automatically revoke an entire session simply because an IP or fingerprint changed. Before taking strong action, weigh operation sensitivity, independent signals, false-positive likelihood, and legitimate account recovery paths.

## 9. Comparison with Sender-Constrained Tokens

If the goal is to reduce the usability of tokens stolen from another client, sender constraint mechanisms provide stronger evidence than IP/fingerprints.

### 9.1. DPoP

DPoP (RFC 9449) binds an Access Token to a client's public key. The client generates a JWT proof and signs it with the corresponding private key for the request. The Resource Server checks the proof signature, verifies the public key thumbprint matches the Access Token's `cnf` claim, and checks HTTP method, URI, timestamp, `jti`, and other profile conditions.

If an attacker only copies the Access Token without the private key, they cannot create a valid proof for a new request. DPoP still requires proof replay protection, nonce checks when applicable, and protection of the client's private key.

### 9.2. Mutual-TLS Certificate-Bound Tokens

OAuth mutual-TLS (RFC 8705) can bind an Access Token to a client certificate. The Resource Server verifies the TLS client certificate and matches its thumbprint against the `cnf` claim inside the token.

An attacker with only the bearer token and without the certificate's private key cannot establish a matching TLS connection. Proper TLS termination and proxy trust must be deployed so certificates are genuinely verified.

### 9.3. Device Keys and WebAuthn/Passkeys

An application can register a device public key or use WebAuthn/passkeys to require a signature over a challenge. The server verifies the signature using the registered public key. This is proof of key possession, unlike guessing a device from a fingerprint.

WebAuthn is primarily used for user authentication or challenge-based step-up; it does not automatically turn every JWT into a sender-constrained token. Binding individual API requests to a key requires an appropriate token binding/PoP protocol.

## 10. Choosing Mechanisms by Objective

| Objective | Mechanisms to Consider | Role of IP/Fingerprint |
| --- | --- | --- |
| Detect login from a new network | Risk engine, IP/ASN reputation, session history | Secondary signal |
| Detect token used across multiple environments | Session telemetry, replay store, anomaly detection | Secondary signal |
| Prevent bearer token use by a client without the key | DPoP or mTLS | Does not replace proofs |
| Protect public client refresh tokens | Rotation/reuse detection or sender constraint per RFC 9700 | Does not replace those two mechanisms |
| Re-authenticate sensitive operations | WebAuthn/passkeys or step-up authentication | Can supplement risk context |
| Detect session hijacking | Combined telemetry, session state, proof-of-possession, and behavior | One among several signals |

No single mechanism fits every system. Start from the objective: anomaly detection, replay prevention, client binding, or user re-authentication. Then choose the corresponding evidence.

## 11. Pseudocode for Evaluating IP/Fingerprint Without Turning Them into Authentication Proof

~~~text
function evaluateRequestRisk(request, session, verifiedTokenContext):
    require verifiedTokenContext exists

    signals = []

    clientIp = resolveClientIpFromTrustedProxyChain(request)
    if clientIp is unknown:
        signals.add("ip_unavailable")
    else if networkContextChanged(clientIp, session.previousNetwork):
        signals.add("network_changed")

    fingerprint = collectPermittedDeviceSignals(request)
    if fingerprint is available:
        if fingerprintDriftIsSignificant(fingerprint, session.deviceProfile):
            signals.add("device_profile_changed")

    if unusualTravelPattern(signals, session.history):
        signals.add("travel_anomaly")

    if senderConstraintIsRequired(verifiedTokenContext.policy):
        require cryptographicProofIsValid(request, verifiedTokenContext)

    risk = evaluateSignalsWithCalibratedPolicy(signals, session.history)

    if risk is LOW:
        return ALLOW_WITH_MONITORING
    if risk is MEDIUM:
        return REQUIRE_STEP_UP
    if risk is HIGH:
        return RESTRICT_SENSITIVE_ACTIONS
    return REJECT_AND_INVESTIGATE
~~~

This is high-level pseudocode. The evaluation function must use lawfully collected, bounded signals calibrated against operational data. Risk results must never override the verification results of signatures, claims, or proof-of-possession.

## 12. Common Implementation Mistakes

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Treating IP as a device identifier | Multiple users merged; legitimate users locked out | Use IP strictly as a network signal |
| Hard-binding to exact IP | Roaming, NAT, or VPN causes legitimate requests to fail | Risk-based policy and step-up |
| Treating same IP as proof of same user | Attackers on the same VPN/NAT still match | Use cryptographic proofs when sender constraint is needed |
| Trusting client-sent `X-Forwarded-For` | Attackers spoof source addresses | Trust only configured proxies and overwrite headers |
| Treating geolocation as exact location | Wrongful lockouts from inaccurate geo data | Use as a probabilistic signal |
| Using fingerprints as secrets | Fingerprints can be copied or spoofed | Use device keys and challenge-response |
| Overly detailed, long-retained fingerprints | Increases tracking risk and privacy violations | Data minimization and retention limits |
| Embedding raw fingerprint/IP into JWT | Data leakage and difficult binding updates | Keep minimal context server-side |
| Revoking sessions solely on fingerprint drift | False positives and locking out valid users | Combine signals, step-up, and recovery flows |
| Using fingerprints instead of DPoP/mTLS | No proof of private key possession | Use sender-constrained tokens |
| Ignoring NAT and mobile networks | High false rejection rates | Test across diverse network types |

## 13. Testing Matrix

| Category | Scenario | Expected Result |
| --- | --- | --- |
| Stable IP | Consecutive requests from same IP | Do not infer identity automatically; treat only as consistency signal |
| NAT/CGNAT | Multiple users sharing public IP | Do not merge into a single principal |
| Roaming | Phone switches Wi-Fi to 4G/5G | Do not automatically reject legitimate session |
| Dynamic IP | ISP changes address mid-session | Apply risk policy, do not hard-lock |
| VPN | Legitimate user switches VPN endpoint | Record signal and evaluate in context |
| Proxy spoofing | Client sends spoofed `X-Forwarded-For` | Edge proxy strips/overwrites; application ignores spoofed value |
| IPv4/IPv6 | Requests alternate between stacks | Do not treat address mismatch as proof of token theft |
| Fingerprint drift | Browser update or display change | Allow reasonable drift or step-up |
| Fingerprint spoofing | Attacker emulates User-Agent and attributes | Do not treat matching fingerprint as proof |
| Privacy mode | Browser reduces/standardizes fingerprint | Do not generate severe false positives |
| Token theft | Attacker has token without DPoP private key | Proof rejected |
| Token theft + same VPN | Attacker shares victim's egress IP | Matching IP must not suffice for acceptance |
| mTLS | Certificate-bound token but client uses another cert | Rejected |
| Risk engine | A single weak signal changes | Do not automatically revoke entire session |
| Privacy | Fingerprint retained past deadline | Retention policy deletes or reduces data |

Test both false positives and false negatives. A system that only measures attacker detections without measuring legitimate users blocked will misjudge the control's effectiveness.

## 14. Design Checklist

1. [ ] IP is treated as a network signal, not a user or device identifier.
2. [ ] Exact IP hard-binding is avoided for general sessions unless specifically justified.
3. [ ] NAT, CGNAT, mobile networks, VPNs, proxies, IPv4/IPv6, and dynamic IPs are accounted for.
4. [ ] Client addresses are trusted only from configured proxy chains; client-sent headers are stripped/overwritten.
5. [ ] Geolocation and ASN are strictly probabilistic signals.
6. [ ] Fingerprints are never treated as secrets or proof of device possession.
7. [ ] Collection, purpose, retention, access, and sharing of fingerprints/IPs are bounded.
8. [ ] Raw IP/fingerprint data is not embedded in JWTs without clear necessity and profile.
9. [ ] Server-side session context is used when tracking signal shifts.
10. [ ] A single weak signal never triggers automatic revocation or account lockout.
11. [ ] Step-up authentication exists for elevated risk cases.
12. [ ] When strong anti-theft/anti-replay is needed, DPoP, mTLS, or device keys are used instead of fingerprints.
13. [ ] Public client refresh tokens are protected by rotation/reuse detection or sender constraints per RFC 9700.
14. [ ] False positives/false negatives are tested across diverse networks and devices.

## 15. Related Standard Documents

- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** refresh token protection and sender-constrained tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** binding Access Tokens to client keys and per-request proofs.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** binding tokens to client certificates.
- **RFC 7519 — JSON Web Token (JWT):** JWT structure and claims; does not define IP/device fingerprints as a universal anti-replay mechanism.
- **W3C Web Authentication (WebAuthn):** authentication based on public-key credentials and challenges.
- **W3C Privacy Principles:** data minimization principles and limiting user identification/tracking.

**Principle to remember:** IP addresses and device fingerprints only indicate whether a request resembles an environment seen before; they do not prove who holds the token. Use them as bounded risk signals, handle legitimate changes via adaptive policies, and use DPoP, mTLS, or device keys when cryptographic proof of credential possession is required.
