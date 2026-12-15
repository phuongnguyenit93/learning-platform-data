# Configuration validation

## 1. Objective and scope

Configuration validation is the checking of whether a configuration satisfies specified constraints before the system uses that configuration. In the Configuration security chapter, the security goal is to prevent a configuration change from disabling authentication, expanding access permissions, using the wrong identity source, omitting mandatory logs, or leaving the system unable to recover securely.

A readable YAML file does not prove a configuration is secure. A value like `session.maxLifetimeSeconds: 86400` may be a valid integer yet exceed the session limit accepted by the system. Two individually valid values can also conflict, such as an idle timeout exceeding the maximum session lifetime.

In a security requirements specification, validation must answer:

- Which configurations are permitted to exist in each deployment context?
- Which constraints are machine-checked, and at what point?
- What happens when a configuration is invalid or cannot be verified?
- What evidence shows that the right configuration was validated and activated?

This lesson uses an order-processing service as an example. The numbers and policies below are **illustrative contracts for this service** and must be re-selected based on the threat model and operational needs of the actual system.

## 2. From risks to configuration invariants

Configuration risks often stem from operational mistakes, differing interpretations across tools, uncontrolled override sources, or abuse of configuration modification permissions.

| Scenario | Possible consequence | Invariant to specify |
| --- | --- | --- |
| An environment variable sets `requireAuthentication=false` | Unauthenticated callers invoke protected APIs | Every active configuration of the service must require authentication for protected APIs |
| Changing the token issuer to an editor-chosen address | System trusts tokens outside the intended identity domain | Issuer and audience must belong to the approved set for the deployment environment |
| Increasing session lifetime beyond policy | Stolen sessions remain valid longer than acceptable | Lifetime must be positive and not exceed the approved maximum |
| Disabling audit to troubleshoot an incident | Loss of trail for privileged actions | Mandatory audit events must have a logging route meeting policy |
| Two components interpret duplicate YAML keys differently | Validation and runtime use two different values | Duplicate keys are rejected immediately when parsing each source |
| Only part of the running configuration gets updated | Authentication and authorization use incompatible versions | Activate an entire validated snapshot as a single unit |
| Restoring an old version containing a revoked key | Reverting to an insecure state | Rollback must be evaluated against current policy and revocation status |

A good requirement states conditions, mandatory behavior, and testable evidence. "Configuration must be secure" is insufficient. "The service rejects activating a configuration whose `access.defaultDecision` differs from `deny`; tests must confirm the running version does not change when an update is rejected" is a verifiable requirement.

Validators also have trust boundaries. If the same principal can arbitrarily modify both the candidate configuration and the approval ruleset, they can push dangerous changes past validation. Permissions to modify schemas, policies, allowlists, and validation code must be protected proportionally to their impact.

## 3. Validation layers to distinguish

### 3.1. Syntax and input limits

The parser must detect malformed documents, duplicate keys, and structures exceeding permitted limits. The specification must bound document size, nesting depth, string length, and element counts according to system capacity. If YAML is used, configure the parser not to instantiate arbitrary objects from tags and control alias expansion.

Duplicate key checking must occur **before the parser discards that information**. A schema running on an already-overwritten map cannot reliably detect that the original source contained two keys with the same name.

### 3.2. Structure, types, and value domains

A schema or equivalent constraint set defines:

- Required fields and permitted fields.
- Data types, units of measurement, and representations.
- Enumerated values, valid ranges, and length limits.
- Handling of unknown fields and unsupported schema versions.
- Meaning of absent fields, `null` values, empty strings, and default values.

For example, `audit.enabled` must be a true boolean. If the contract prohibits implicit type coercion, the string `"false"` is rejected, even if some binding tool would convert it to a boolean.

For security-related fields, unknown keys should not be silently ignored. A typo like `requireAuthenticaton` must be clearly reported rather than letting operators assume authentication was configured.

### 3.3. Semantics and cross-field relationships

Data types alone are insufficient to prove:

- `0 < idleTimeoutSeconds <= maxLifetimeSeconds <= 900`.
- `requireAuthentication` must be enabled when the API handles private data.
- `defaultDecision` must be `deny`.
- `audit.enabled=true` must be paired with an approved audit destination route.
- A credential type must be paired with the matching key reference type.

These relationships must be checked on the **effective configuration**, after combining sources and applying permitted defaults.

### 3.4. Deployment context

A configuration valid in one environment is not necessarily valid in another. A test issuer must not automatically become a production issuer.

The context used to select policy must come from a trusted deployment source. Do not rely solely on the `environment` field inside the candidate configuration to relax security requirements. If a config editor can change `production` to `development`, they must not thereby bypass production policy.

### 3.5. References and operational conditions

References to keys, certificates, audit destinations, or identity services must be checked for suitability:

- Do they belong to the approved resource, tenant, and environment?
- Is the resource version still permitted for use?
- Are access permissions sufficient and within the required scope?
- Do keys or certificates meet validity conditions at the time of use?
- Do operational conditions permit providing the protected functionality?

Distinguish two outcomes: **configuration violates policy** and **dependency conditions cannot yet be verified**. A syntactically valid reference whose secret store is temporarily unreachable does not equate to a schema error; nor is it sufficient basis to declare the application ready.

Checking at a single point in time does not guarantee the resource will always remain available or valid. The system still needs runtime checks at time of use, revocation handling, and runtime failure policies.

## 4. Example configuration and service contract

This is an illustrative candidate configuration. References are platform-managed identifiers, not secret values:

```yaml
schemaVersion: 1
environment: production

identity:
  issuer: https://id.example.com/realms/orders
  audience: orders-api

access:
  requireAuthentication: true
  defaultDecision: deny
  adminPublic: false

session:
  maxLifetimeSeconds: 900
  idleTimeoutSeconds: 300

audit:
  enabled: true
  destinationRef: audit-orders-production

credentials:
  signingKeyRef: secrets/orders/production/signing-key
```

In this example:

1. The service is deployed in production per context supplied by the deployment platform.
2. Issuer and audience must match the list approved specifically for that service and environment.
3. All protected APIs require authentication; default authorization decision is deny.
4. The admin interface must not be made public via `adminPublic=true`.
5. Maximum session lifetime is in the range 1–900 seconds; idle timeout is positive and does not exceed maximum lifetime.
6. Audit must be enabled and use an approved destination.
7. Key references must belong to the right service, environment, and currently permitted version.

These fields describe only part of the architecture. For instance, `adminPublic=false` does not replace admin authorization and network limits specified at the deployment layer. The validator checks the relevant inputs, while control design must specify which component actually enforces each invariant.

The 900-second limit is meaningful only when the session management component actually enforces it. If the system also accepts tokens issued by another party, token acceptance conditions, validity periods, and revocation mechanisms must be specified separately; do not assume a session configuration field controls all tokens.

## 5. Writing verifiable security requirements

Each requirement should have an identifier, associated risk, enforcement point, and acceptance criteria. The table below illustrates turning the contract above into concrete requirements.

| ID | Requirement | Acceptance criteria and evidence |
| --- | --- | --- |
| SEC-CFG-01 | Every configuration source must be parsed using uniform syntax rules; reject duplicate keys, unknown fields, and unsupported schemas | Corresponding invalid samples are rejected before activation; errors indicate code and field path |
| SEC-CFG-02 | Environment policy must be selected from trusted deployment context | In production, changing `environment` in the candidate does not allow applying development policy |
| SEC-CFG-03 | Effective configuration must require authentication, use default-deny authorization, and keep admin non-public | Every violating change is rejected; no new request processing uses that configuration |
| SEC-CFG-04 | Session limits must satisfy `0 < idle <= max <= 900` seconds | Cases 0, negative, 901, and `idle > max` fail; valid boundary values pass this check |
| SEC-CFG-05 | Issuer, audience, audit destination, and key reference must belong to the approved set for the current context | Values from another environment or outside the allowlist are rejected, even if well-formed |
| SEC-CFG-06 | Candidates missing required audit conditions or authentication info must not be activated | Tests prove readiness is not published and new versions do not activate when specified conditions are absent |
| SEC-CFG-07 | Activation must use the validated snapshot intact and succeed only while the base version remains valid | Concurrent update tests produce no mixed states; each request uses one consistent snapshot |
| SEC-CFG-08 | When an update is rejected, the running version may be kept only if it still satisfies current policy | Tests distinguish a valid prior version from one that is revoked or expired |
| SEC-CFG-09 | Validation outcomes must be observable without exposing secrets | Includes version, error code, and field path; no tokens, passwords, key contents, or full configs in logs |
| SEC-CFG-10 | Rollbacks must be re-validated against current policy and have proper authority | An old version containing a revoked key cannot be activated even if it previously passed validation |

"Has error logs" is not sufficient criteria for SEC-CFG-09. The contract must state logged fields, destination, read permissions, retention period, and leak testing approach. Likewise, alert thresholds for repeated validation failures must be agreed upon per service operations.

### Example Given/When/Then criteria

```text
Given:
  The production service is using configuration generation 41.
  Policy limits maximum session lifetime to 900 seconds.

When:
  Candidate generation 42 sets maxLifetimeSeconds = 901.

Then:
  The candidate is rejected with code SESSION_MAX_OUT_OF_RANGE.
  Active generation remains 41 if it is still valid.
  No new request observes generation 42 configuration.
  The rejection event contains version and field name, and no secrets.
```

These criteria test both the validation outcome and its impact on the system.

## 6. Validating effective configuration after merging sources

A service may read configuration from a base file, environment file, environment variables, launch arguments, and a centralized configuration system. Checking each source individually can still miss dangerous overrides.

Example:

```text
Base file:
  access.requireAuthentication = true

Override source:
  access.requireAuthentication = false

Effective result actually used by the application:
  access.requireAuthentication = false
```

The pipeline must clearly specify:

1. Which sources are authorized to supply each field group.
2. Precedence order and rules for replacing objects, lists, and empty values.
3. Which default values may be applied, and in which environments.
4. How to distinguish an absent field from an intentional value removal.
5. How to record the provenance of effective values for investigation.
6. The final validation checkpoint before configuration is used.

A default value should be used only when the contract permits a missing field. A provided but invalid value must not be silently replaced with a default. For required fields such as a production key reference, a missing value must result in rejection or unreadiness per defined policy.

Provenance may be recorded as `field -> source-id`, without logging full sensitive values. Authority to supply configuration must also be restricted: if a source is not authorized to set the issuer, an issuer value from that source must be rejected rather than relying solely on precedence order.

Validation layers should use the same normalization rules and the same representation used by runtime. Avoid having CI check strings prior to variable substitution while the application runs a different value after substitution or reading additional sources.

## 7. Java example: semantic validation on typed configuration

This example uses Java 17+ and standard libraries. The snippet illustrates part of validation after the parser has checked syntax, duplicate keys, and unknown fields and a binder has converted data into explicit types.

`Rules` comes from the deployment environment's trusted policy, not from the candidate configuration itself. `Duration` values are created by the binder from seconds per contract.

```java
import java.net.URI;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class SecurityConfigValidator {
    public record Candidate(
            Boolean requireAuthentication,
            String defaultDecision,
            URI issuer,
            String audience,
            Duration maxLifetime,
            Duration idleTimeout,
            Boolean auditEnabled) {
    }

    public record Rules(
            Set<URI> allowedIssuers,
            Set<String> allowedAudiences,
            Duration maximumLifetime) {
        public Rules {
            allowedIssuers = Set.copyOf(allowedIssuers);
            allowedAudiences = Set.copyOf(allowedAudiences);
            if (maximumLifetime == null
                    || maximumLifetime.isZero()
                    || maximumLifetime.isNegative()) {
                throw new IllegalArgumentException("INVALID_LIFETIME_POLICY");
            }
        }
    }

    public record Violation(String field, String code) {
    }

    public static List<Violation> validate(Candidate candidate, Rules rules) {
        Objects.requireNonNull(rules, "rules");
        if (candidate == null) {
            return List.of(new Violation("$", "CONFIG_REQUIRED"));
        }

        List<Violation> errors = new ArrayList<>();

        if (!Boolean.TRUE.equals(candidate.requireAuthentication())) {
            errors.add(new Violation(
                    "access.requireAuthentication", "AUTH_REQUIRED"));
        }

        if (!"deny".equals(candidate.defaultDecision())) {
            errors.add(new Violation(
                    "access.defaultDecision", "DEFAULT_DENY_REQUIRED"));
        }

        URI issuer = candidate.issuer();
        boolean approvedIssuer = issuer != null
                && issuer.isAbsolute()
                && "https".equalsIgnoreCase(issuer.getScheme())
                && issuer.getHost() != null
                && issuer.getUserInfo() == null
                && issuer.getQuery() == null
                && issuer.getFragment() == null
                && rules.allowedIssuers().contains(issuer);

        if (!approvedIssuer) {
            errors.add(new Violation(
                    "identity.issuer", "ISSUER_NOT_APPROVED"));
        }

        if (candidate.audience() == null
                || !rules.allowedAudiences().contains(candidate.audience())) {
            errors.add(new Violation(
                    "identity.audience", "AUDIENCE_NOT_APPROVED"));
        }

        boolean validMax = isPositive(candidate.maxLifetime());
        if (!validMax
                || candidate.maxLifetime().compareTo(
                        rules.maximumLifetime()) > 0) {
            errors.add(new Violation(
                    "session.maxLifetimeSeconds", "SESSION_MAX_OUT_OF_RANGE"));
        }

        boolean validIdle = isPositive(candidate.idleTimeout());
        if (!validIdle) {
            errors.add(new Violation(
                    "session.idleTimeoutSeconds", "SESSION_IDLE_OUT_OF_RANGE"));
        } else if (validMax
                && candidate.idleTimeout().compareTo(
                        candidate.maxLifetime()) > 0) {
            errors.add(new Violation(
                    "session.idleTimeoutSeconds", "SESSION_IDLE_EXCEEDS_MAX"));
        }

        if (!Boolean.TRUE.equals(candidate.auditEnabled())) {
            errors.add(new Violation(
                    "audit.enabled", "AUDIT_REQUIRED"));
        }

        return List.copyOf(errors);
    }

    private static boolean isPositive(Duration value) {
        return value != null && !value.isZero() && !value.isNegative();
    }
}
```

For the production example, the policy initializer supplies issuer `https://id.example.com/realms/orders`, audience `orders-api`, and `Duration.ofSeconds(900)`.

Design points to preserve:

- Issuer validation combines URI structure and the approved value set. Simply checking for `https://` prefix or domain containment is insufficient.
- Issuer representation and comparison must match the authentication component. Do not arbitrarily strip paths, ports, or trailing slashes to "normalize" into a different identifier.
- Errors return only field names and program-defined error codes; do not interpolate raw input values into messages.
- Use `Duration` to make time quantities explicit; the binder must still reject unrepresentable numbers, wrong units, or wrong types.
- `List.copyOf` and immutable fields help keep validation outcomes stable after return.

This is not the complete validator for the earlier YAML configuration. The snippet does not yet check configuration source authority, `adminPublic`, schema version, audit destination, key reference, or dependency state. Those requirements must be implemented in the corresponding pipeline and must not be considered satisfied merely because this function returns an empty list.

## 8. Validation and activation pipeline

A reference pipeline:

```text
Authorized sources + document limits
  -> strict parsing of each source
  -> merge per published precedence rules
  -> produce effective configuration and provenance info
  -> schema validation and conversion to explicit types
  -> semantic and context-aware policy validation
  -> validate references, versions, and operational conditions
  -> build immutable snapshot
  -> activate entire snapshot if version preconditions still hold
  -> record outcome and active version
```

### 8.1. Do not re-read mutable sources after validation

If the validator checks file A and then runtime reopens that path, contents may have changed between the two reads. Activate the exact validated data, or use an immutable versioning mechanism with equivalent guarantees.

Similarly, a key reference meaning "latest" may point to a different version at time of use. When architecture requires consistency, resolve to a specific version and bind the snapshot to that version. Revocation status must still be controlled under current policy.

### 8.2. Concurrent updates

Two candidates may both be validated against generation 41. After the first candidate activates generation 42, the remaining candidate must not automatically overwrite it using validation results based on stale state.

Conditional version checking at commit time can be used. If the base configuration version or policy version has changed, re-evaluate through the pipeline. An `AtomicReference` can assist snapshot swapping within one Java process, but does not by itself solve synchronization across multiple processes, multiple instances, or a distributed system.

Each request should obtain one consistent snapshot at a defined processing boundary. If new configuration is re-read at every step, the same request could authenticate with an old version yet authorize with a new version. For emergency revocation changes, specify separate checkpoints and required enforcement deadlines.

### 8.3. Versioning and traceability

Distinguish:

- `schemaVersion`: data structure understood by the software.
- Configuration generation: sequence or identifier of a configuration revision.
- Policy version: set of rules used for evaluation.
- Referenced resource version: bound key, certificate, or dependent configuration.

A fingerprint can be recorded over a canonical representation of the **publicly permittable portion of configuration** to reconcile the validated version with the active version. Do not hash all secrets and treat the result as public data; low-entropy secrets can still be guessed. Sensitive resource identifiers must also have restricted logging per policy.

Signatures or checksums can support source verification and integrity in an appropriate design. They do not prove configuration satisfies policy, nor do they automatically prevent replaying an older, no-longer-secure version.

## 9. Failure handling at startup and on change

### 9.1. Initial startup

If no valid configuration exists yet:

- Do not declare readiness to serve protected functions.
- Do not automatically enable an access-permitting mode so the application "can run."
- Return structured error output via an authorized operations channel.
- Allow only minimal diagnostic checks under a separate access policy.

A service may terminate the process or keep the process alive waiting for dependency conditions, depending on design. Both approaches must ensure functions whose security requirements are unmet are not served. Process liveness and serving readiness must be distinguished.

### 9.2. Invalid new candidate

While running with a valid version, an invalid candidate must be rejected prior to activation. Retaining the running version is appropriate only when that version still satisfies current policy and related resources have neither expired nor been revoked.

There is no universal safe rule to "just keep the last known good version." If that version's key has been revoked, the system must apply restrictive behavior or halt protected functionality per specified requirements.

### 9.3. Temporarily unavailable dependencies

For example, the audit destination is unreachable. The contract must make an explicit choice whether:

- An approved durable buffer exists with sufficient capacity to meet audit obligations.
- Or operations requiring audit must be rejected when recording cannot be guaranteed.

Do not silently skip audit. If buffering is permitted, specify limits, access permissions, content protection, full-buffer behavior, and conditions for flushing data to the destination. A successful connection check at startup does not replace these requirements.

### 9.4. Rollback

Rollback is a new configuration proposal aiming to reuse old content. It must go through validation against current policy, proper execution authority, and traceability evidence.

Anti-replay mechanisms for old versions must allow authorized rollback procedures by design. Do not use a simplistic version-number rule that forces operators to disable the validator to recover. A version that once worked well must still be rejected if it contains a revoked key or values no longer permitted.

## 10. Designing tests from requirements

Testing must prove both that valid configurations are accepted and that violating configurations cannot become the active state.

| Test group | Data or scenario | Expected outcome |
| --- | --- | --- |
| Valid path | Valid sample config, references, and dependency conditions | Snapshot created and activated; active version identifier recorded |
| Time boundaries | `max=900, idle=900` | Passes the illustrative contract's timing rules |
| Out-of-bounds | `max=901`, or `idle=301, max=300` | Rejected with corresponding error code |
| Missing and mistyped | Missing required field; string boolean | Rejected before use; no silent substitution |
| Unknown keys | Misspelled `requireAuthenticaton` | Unsupported key rejected |
| Duplicate keys | One source contains two different `audit.enabled` keys | Parser rejects before source merging step |
| Override source | Base file enables auth; env var disables auth | Effective configuration is rejected |
| Environment spoofing | Candidate declares development on production deployment | Policy not lowered; mismatch rejected |
| Unapproved issuer | Change host, path, or use another environment's issuer | Rejected even though it is a valid HTTPS URL |
| Invalid reference | Key belonging to another service, expired, or revoked | Candidate is not activated |
| Dependency failure | Key store or audit destination unavailable | Specified unready or restricted state is applied |
| Concurrent updates | Two versions based on the same generation | No unconditional overwrite of version; no mixed snapshots |
| Content changed post-check | Source modified before runtime reads it | Runtime uses only validated snapshot or rejects change |
| Invalidated rollback | Old version uses a revoked key | Rollback rejected |
| Document limits | Exceeds published size, depth, or parser limits | Controlled rejection without exhausting processing resources |
| No secret leakage | Input has sensitive values and intentionally triggers error | Logs, messages, and metrics do not contain those values |

For each negative test, observe both the active version and access behavior. Simply confirming an error message exists does not prove the bad configuration is not being used.

Testing layers can include:

- Pure rule tests to verify value domains and cross-field relationships.
- Parser and binding tests to detect representation discrepancies.
- Integration tests to verify references, readiness state, and activation flow.
- API-level tests to confirm authentication, authorization, and session management actually enforce the contract.
- Operational tests for rollback, revocation, intermittent dependencies, and configuration mismatch detection.

There is no need to repeat every rule at every layer. Each layer should prove a boundary that other layers have not yet proven.

## 11. Linking with architecture and development lifecycle

Example traceability chain:

| Risk | Requirement | Architectural enforcement point | Evidence |
| --- | --- | --- | --- |
| R-01: auth disabled via override source | SEC-CFG-03 | Effective config validator and authentication layer | Override test rejected; protected API denies unauthenticated requests |
| R-02: accepting unintended identity domain | SEC-CFG-05 | Per-environment issuer policy and token verifier | Unapproved issuer config test; unapproved issuer token test |
| R-03: loss of trail for privileged actions | SEC-CFG-06 | Audit route check and destination-loss handling policy | Readiness, buffer, and behavior tests when audit cannot be guaranteed |
| R-04: inconsistent security state on reload | SEC-CFG-07 | Immutable snapshot and conditional activation mechanism | Concurrent update test, per-request version verification |

In design, teams agree on invariants and trusted sources. In implementation, they build schemas, validators, reference sources, and activation mechanisms. CI pre-checks verifiable candidates, while deployment gates evaluate constraints tied to the real environment.

Runtime must still validate the actual inputs it receives, because values can be supplied or overridden after CI. Release evidence must link the application build, configuration version, and policy version commensurate with organizational traceability levels.

When adding or removing a security field, examine compatibility between application versions and schemas. A clearly specified transitional deployment phase may be needed. Silently ignoring a new field on older instances can cause a single release to produce two different security behaviors.

Monitoring out-of-process configuration changes helps detect drift. Validation checks candidate acceptability; change access controls, distribution mechanisms, and drift detection complement it in operations.

## 12. Common pitfalls and how to improve specifications

| Specification or implementation flaw | Improvement |
| --- | --- |
| Merely saying "file must be valid YAML" | Add schema, semantics, context, references, and activation behavior |
| Validating individual files without post-merge validation | Place mandatory validation on the effective configuration |
| Auto-correcting dangerous values to defaults | Reject provided but invalid values; use defaults only per contract |
| Letting candidates determine their own environment and allowlists | Separate trusted context and policy sources from candidate edit permissions |
| Believing CI checks are enough | Validate actual inputs at deployment and usage boundaries |
| Logging the entire configuration on error | Use error codes, field paths, and publicly permittable metadata |
| Rejecting reload yet updating a few components | Activate snapshots per specified unit; never incrementally mutate shared state |
| Assuming previously valid versions can always be rolled back | Re-check current policy, validity, and revocation status |
| Using hashes or signatures instead of policy checks | Separately verify provenance, integrity, freshness, and acceptability |
| Treating the validator as sufficient against any admin principal | Also protect policy change paths, the validator, and enforcement mechanisms |

An adequate specification enables implementers to build the validator, testers to determine expected outcomes, and operators to handle failures. When risks are linked to invariants, enforcement points, and evidence, configuration validation becomes a verifiable part of security design.
