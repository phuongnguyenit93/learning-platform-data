# Inspecting Secrets Without Writing Sensitive Values to Logs

## Scope and Real-World Scenario

In the SPRING_CLOUD_KUBERNETES module, a Spring application integrates with Kubernetes via DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher. When diagnosing Secrets, operators need to know whether data has been provisioned properly, while developers need to know whether the properties are consumed by the application. Both can be verified using status indicators and selective metadata.

Suppose `orders-service` uses Secret `payment-credentials` in the `training` namespace. The Secret has two keys, `username` and `password`, mapped to `payment.username` and `payment.password`. This lesson shows how to verify that path without putting the username, password, or a recoverable representation of them into logs.

The Java examples assume a running Spring Boot project that already has a mechanism for receiving Secrets. Actuator configuration uses Spring Boot 3.5.x syntax; Spring Cloud Kubernetes's own sanitization settings are cross-checked against the 3.3.x branch. When a project uses another version, check the corresponding documentation before applying.

## 1. Define Exactly What Needs to Be Proven

A message saying “Secret works” often conflates several different things:

| Check Layer | Question to Answer | Evidence Safe to Record |
| --- | --- | --- |
| Kubernetes | Right resource, right namespace? | Resource name and namespace permitted for disclosure |
| Data structure | Do the required keys exist? | `REQUIRED_KEYS_NON_EMPTY` or missing status |
| Pod delivery | Does the Pod reference the right Secret and keys? | Configured reference name, variable name, or path |
| Spring | Does the property resolve to a contract-compliant value? | `PRESENT`, `MISSING`, `BLANK`, `RESOLUTION_FAILED` |
| Target system | Are the credentials accepted? | `AUTH_ACCEPTED`, `AUTH_REJECTED`, `REMOTE_UNAVAILABLE` |

You do not need to print a password to prove a key exists. Conversely, a key having data does not prove Spring bound it correctly or that the target system accepts the credentials.

```mermaid
flowchart LR
    S["Secret in Kubernetes"] --> P["Pod data delivery mechanism"]
    P --> E["Spring Environment"]
    E --> B["Bean or client"]
    B --> R["Target system"]
    S -.-> M["Name, namespace, key status"]
    E -.-> C["Property resolution state"]
    R -.-> A["Normalized auth result"]
    M --> L["Fixed-schema log"]
    C --> L
    A --> L
```

The diagram also helps isolate failures: `PRESENT` in Spring yet `AUTH_REJECTED` at the payment system is a different situation from a missing Secret in Kubernetes.

## 2. Select Allowed Log Data Upfront

Design logging around an allowlist of fields. For this example, a diagnostic event needs only:

```text
event=secret_config_check
component=payment-client
property=payment.password
state=PRESENT
```

`component` and `property` are fixed names in code or controlled diagnostic configuration. `state` belongs to a finite set of values.

| Usable When Policy Permits | Do Not Put in Diagnostic Events |
| --- | --- |
| Fixed key names or property names | Values of username, password, or token |
| Selected Secret namespace and name | Entire Secret object or `data` map |
| Result codes from an enum | `Authorization` headers, cookies, session tokens |
| Normalized internal error codes | Unreviewed request/response bodies |
| Configuration version not derived from credentials | Hashes, Base64, prefixes, or suffixes of credentials |

Usernames can be sensitive information; do not assume they are safe just because they are not passwords. Key names, labels, and annotations must also be designed not to contain credentials.

Base64 is a decodable representation. Hashes of weak passwords can assist offline guessing. Truncating a few characters or logging length reveals extra information that presence checks normally do not need. When two values must be compared, perform the comparison in-process and output only `MATCH` or `MISMATCH` as required by the specific diagnostic case.

OWASP lists passwords, access tokens, and credentials among data that must be excluded from logs. See [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

## 3. Inspecting Resources with `kubectl` Using Restricted Output

The commands below use PowerShell. Assume the identity running `kubectl` has appropriate permissions in the practice namespace. Commands are structured so output contains no Secret values; do not enable extra HTTP tracing or a wrapper that logs full API responses.

### Retrieve Only the Needed Columns

```powershell
kubectl get secret payment-credentials -n training -o 'custom-columns=NAME:.metadata.name,NAMESPACE:.metadata.namespace,TYPE:.type,VERSION:.metadata.resourceVersion'
```

Illustrative output:

```text
NAME                  NAMESPACE   TYPE     VERSION
payment-credentials   training    Opaque   31245
```

`resourceVersion` records the observed resource version. It does not prove Spring beans are using that version's credentials.

Do not output all of `metadata` simply because it is named “metadata.” An annotation created by tooling or a deployment pipeline may hold raw configuration. Select only explicit fields as shown above.

### List Only Key Names

If key names are allowed to be disclosed:

```powershell
kubectl get secret payment-credentials -n training -o 'go-template={{range $key, $value := .data}}{{println $key}}{{end}}'
```

Expected output:

```text
password
username
```

The template prints only `$key`. The `$value` variable is used to iterate over the map and is never emitted. Display order is not part of the verification contract.

If you only need to know whether both keys are present, use an aggregated result:

```powershell
kubectl get secret payment-credentials -n training -o 'go-template={{if and .data.username .data.password}}REQUIRED_KEYS_NON_EMPTY{{else}}REQUIRED_KEYS_MISSING_OR_EMPTY{{end}}'
```

This command checks that the stored data fields are present and non-empty. It does not validate string contracts such as “not whitespace-only,” does not perform binding, and does not authenticate against the payment system.

Kubernetes supports choosing output formats for `kubectl`; see [the command-line tool documentation](https://kubernetes.io/docs/reference/kubectl/).

### Limits of Output Filtering

`kubectl get secret` can still receive the full Secret object in client memory before applying the template. Filtering columns restricts only what gets printed; it does not turn `get Secret` permission into metadata-only read permission.

Kubernetes documentation notes that default `get` and `describe` output avoids displaying Secret data contents. Even so, consider annotations and auxiliary fields before sending output into a shared channel. See [Managing Secrets using kubectl](https://kubernetes.io/docs/tasks/configmap-secret/managing-secret-using-kubectl/).

In this workflow, there is no need to use `-o yaml`, `-o json`, print `.data`, Base64-decode, run `printenv`, or read Secret file contents with `cat`. Masking output after data has entered logs does not revoke previously stored copies.

## 4. Check Permissions Matching the Secret Delivery Path

If the application reads the Kubernetes API directly, verify permissions for the actual identity and request types. For example, with the identity currently running `kubectl`:

```powershell
kubectl auth can-i get secret/payment-credentials -n training
```

A `yes` result describes the identity running the command, not automatically the Pod's ServiceAccount. To check the Pod's identity, operators must use authorized impersonation or a diagnostic environment matching that identity.

If the application receives Secrets via `secretKeyRef` or a volume, it does not need to call the API itself just to receive those values. Do not grant new API permissions to a ServiceAccount just to add a diagnostic log line.

For a client using `list` or `watch`, name-scoped `get` permission is insufficient. Listing Secrets can permit reading many sensitive values in the namespace. Choose permissions matching actual access patterns instead of widening permissions until errors disappear. See [Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

## 5. Check References Before Checking Values

A container configuration fragment:

```yaml
env:
  - name: PAYMENT_USERNAME
    valueFrom:
      secretKeyRef:
        name: payment-credentials
        key: username
  - name: PAYMENT_PASSWORD
    valueFrom:
      secretKeyRef:
        name: payment-credentials
        key: password
```

With this fragment, a contract verification record might be:

```text
Secret: training/payment-credentials
Key: password
Target variable: PAYMENT_PASSWORD
Target property: payment.password
```

This is a mapping description with no credential data. When using files or Secret PropertySource, record the configured import path or prefix instead of the environment variable name.

Avoid dumping the entire Deployment to find those two references if the Deployment has inline environment variables, commands, or annotations containing sensitive data. Read only the needed reference fields in internal tools or inspect a deployment configuration copy stripped of sensitive data.

After confirming references, check Pod status and related events. `CreateContainerConfigError` can point to a missing Secret/key; `FailedMount` can point to a volume error. These are localization leads, not final conclusions. Portions of error messages should also be reviewed before pasting into tickets.

## 6. Checking Spring `Environment` with Fixed States

The following code reads exactly two properties and logs only property names and states. Place the class in a package scanned by the Spring Boot application.

```java
package example.orders;

import java.util.List;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration(proxyBeanMethods = false)
public class SecretDiagnosticsConfiguration {

    private static final Logger log =
            LoggerFactory.getLogger(SecretDiagnosticsConfiguration.class);

    private static final List<String> REQUIRED_PROPERTIES = List.of(
            "payment.username",
            "payment.password");

    private enum ProbeState {
        MISSING,
        BLANK,
        PRESENT,
        RESOLUTION_FAILED
    }

    @Bean
    ApplicationRunner verifySecretConfiguration(Environment environment) {
        return args -> {
            boolean usable = true;

            for (String property : REQUIRED_PROPERTIES) {
                ProbeState state = inspect(environment, property);

                log.info(
                        "event=secret_config_check component=payment-client "
                                + "property={} state={}",
                        property,
                        state);

                usable = usable && state == ProbeState.PRESENT;
            }

            if (!usable) {
                throw new IllegalStateException(
                        "Required payment configuration is unavailable");
            }
        };
    }

    private static ProbeState inspect(
            Environment environment,
            String property) {

        try {
            String value = environment.getProperty(property);

            if (value == null) {
                return ProbeState.MISSING;
            }

            return value.isBlank()
                    ? ProbeState.BLANK
                    : ProbeState.PRESENT;
        } catch (RuntimeException ignored) {
            return ProbeState.RESOLUTION_FAILED;
        }
    }
}
```

Key points to understand:

- A fixed list of property names prevents diagnostics from becoming an arbitrary dump of the entire `Environment`.
- Values are inspected only in memory and never become log parameters.
- `RESOLUTION_FAILED` indicates the property could not be resolved, such as an invalid placeholder. The code does not append the exception message to logs.
- When required configuration is unusable, the runner throws an exception with a fixed message, without attaching a cause that might contain values.
- The `isBlank()` rule is this example's contract: credentials must not be missing or whitespace-only. This is not a rule for every Secret type, such as binary data.

The example protects log points produced by this class itself. Failures occurring before the runner, such as PropertySource loading errors or binding of another bean, must still be inspected at their origin.

Spring Boot provides property reading via `Environment` and binding via `@ConfigurationProperties`. See [Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

### `PRESENT` Does Not Confirm Data Origin

If an old environment variable overrides imported data, the runner can still report `PRESENT`. It confirms the property resolves, not which source won or which Secret version is active.

When source verification is needed, log an application-defined source code such as `ENVIRONMENT`, `MOUNTED_FILE`, or `KUBERNETES_API` based on the chosen configuration mode. Do not treat that mode code as automatic proof of the winning source in every case. To confirm precedence, inspect the actual source set in a controlled diagnostic environment while still avoiding printing values.

## 7. Controlling Indirect Log Paths

Even without writing `log.info(password)`, data can enter logs through:

| Origin | Control Measure |
| --- | --- |
| Logging Secret objects or config maps | Log only fields in an approved schema |
| `toString()` of DTOs/records containing credentials | Override to return a fixed description; do not serialize the object into logs |
| Validation/binding errors | Do not log `rejectedValue`; test failure messages using dummy data |
| Exceptions from HTTP clients | Normalize error codes; inspect before attaching throwables or messages |
| HTTP wire logging | Do not enable logging headers/bodies containing credentials during verification |
| CI scripts, shell tracing, transcripts | Avoid putting values into commands or output before filtering |
| Structured logging/MDC/tracing/metric tags | Do not put credentials into extra fields or tags |

Examples to avoid:

```java
log.info("Loaded secret: {}", secretObject);
log.info("Payment properties: {}", paymentProperties);
log.error("Payment failed: {}", exception.getMessage());
```

The line using `getMessage()` is not safe by default: an exception may contain URLs, headers, bodies, or rejected values.

A better event format when code calling the target system has classified the outcome:

```text
event=payment_auth_check component=payment-client outcome=AUTH_REJECTED
```

Classify authentication errors, timeouts, DNS errors, and connection errors separately. A timeout does not prove a password is wrong. Do not log the entire target system response just to explain a `401` code.

Overriding `toString()` also does not stop getters, JSON serializers, or debuggers from reading the value. It handles only one specific output path.

## 8. Keeping Actuator in Non-Value-Displaying Mode

For projects with Spring Boot Actuator, you can declare explicitly:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health"
    jmx:
      exposure:
        exclude: "*"
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
    health:
      show-details: never
      show-components: never
```

`show-values: never` keeps values masked when the corresponding endpoints are accessed. `exposure` determines which endpoints are published over that channel; it does not replace authentication or network access controls.

The example publishes only health over HTTP. If inspecting `env`/`configprops` is required during a protected diagnostic session, keep `show-values: never` and open only the needed endpoint per operational procedures. Do not switch to `always` just for convenience in viewing a password.

Spring Boot distinguishes `never`, `when-authorized`, and `always` modes for sanitizable values. See [Spring Boot 3.5 Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

For Secret PropertySource in Spring Cloud Kubernetes 3.3.x, there is an additional setting:

```yaml
spring:
  cloud:
    kubernetes:
      sanitize:
        secrets: true
```

This setting assists sanitization for Secret data in relevant endpoints. It does not filter arbitrary logger statements, does not protect an HTTP client logging bodies, and does not guarantee every value from environment variables/files is recognized as Secret-sourced. See [Secrets PropertySource 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/secrets-propertysource.html).

An endpoint that masks values also does not make its responses public data: property names, source structures, and application details may still require access restrictions.

## 9. Verifying Credential Validity Without Displaying Credentials

Once all properties are `PRESENT`, to verify authentication use an operation supported by the target system without causing unnecessary side effects—for example, an identity-verification API or a connection-check query agreed upon by the system owners.

The application sends credentials over the normal protocol while emitting only normalized results:

| Result | Interpretation |
| --- | --- |
| `AUTH_ACCEPTED` | Target system accepted the authentication check just performed |
| `AUTH_REJECTED` | Credentials or authentication policy rejected |
| `REMOTE_UNAVAILABLE` | Cannot conclude on credentials because target system is unavailable |
| `CHECK_NOT_RUN` | Configuration checked only; authentication not yet executed |

Results are tied to the timestamp and operation tested. They do not guarantee credentials will remain valid after revocation or permission changes.

Do not put credentials into query strings, request logs, or metric labels. If the target system returns identities/tokens, map the result solely to the required status code rather than logging the response.

Health probes must stay aligned with their purpose. A payment system outage should not automatically cause liveness probes to restart Pods continuously. If tracking via readiness or a dedicated health component, define the policy clearly and emit only necessary status.

## 10. Checking After Updating a Secret

Configuration Watcher or a rolling restart can trigger a cycle that picks up new configuration. When that happens, re-check the layers outlined above rather than declaring success just upon seeing a Secret change event.

You can record:

```text
event=secret_resource_observed component=payment-client state=OBSERVED
event=secret_config_check component=payment-client property=payment.password state=PRESENT
event=payment_auth_check component=payment-client outcome=AUTH_ACCEPTED
```

Log only events that were actually observed. Do not emit `AUTH_ACCEPTED` from a key-existence check.

With environment variables, a running process does not pick up new values merely because the Secret changed. Updated volume files also do not prove beans have rebound or clients have been recreated. These update characteristics are described in [Kubernetes Secrets documentation](https://kubernetes.io/docs/concepts/configuration/secret/).

When tracking a deployment wave, use a deployment ID or a configuration version not derived from credentials. Do not use a password hash as a correlation ID.

## 11. Practicing Log Verification with Dummy Data

Use a practice namespace and dummy credentials; never use real credentials to test whether the system leaks them. The verification procedure should cover both success and failure paths:

1. Supply an easily recognizable dummy string as the credential, such as `LAB_SECRET_CANARY_012`. Never use this string in any real system.
2. Start the application with all keys present. Expect only `PRESENT` status in configuration checks.
3. Test missing keys, empty strings, and unresolvable placeholders. Expect fixed failure states or messages.
4. If a mock target system is available, test authentication success, rejection, and timeout.
5. Collect logs from the application, sidecar/proxy, and practice pipeline for inspection. When the application restarts, also inspect logs from the previous container.
6. Verify Actuator responses per configuration; the original value must not appear.

Assuming practice logs were saved to `app-lab.log`, the following PowerShell snippet outputs only the conclusion:

```powershell
$canary = 'LAB_SECRET_CANARY_012'
$encodedCanary = [Convert]::ToBase64String(
    [System.Text.Encoding]::UTF8.GetBytes($canary))
$patterns = @($canary, $encodedCanary)

foreach ($pattern in $patterns) {
    $leaked = Select-String -LiteralPath '.\app-lab.log' -Pattern $pattern -SimpleMatch -Quiet

    if ($leaked) {
        throw 'SECRET_LOG_LEAK_DETECTED'
    }
}

Write-Output 'CANARY_NOT_FOUND_IN_CAPTURED_LOG'
```

`-Quiet` returns a check result instead of log lines containing data. The snippet searches for the literal canary and its Base64 form; it does not prove every transformation, channel, or failure path has been covered. Expand test scenarios according to actual formatters and libraries while still outputting only fixed results.

Do not use line-printing options to check for real credentials. A “leak-finding” tool can itself create additional copies of sensitive data if it prints full matching lines.

## 12. A Diagnostic Record Sufficient for Handoff

A record may include:

```text
Application: orders-service
Namespace: training
Referenced Secret: payment-credentials
Required keys: username, password
Resource check: FOUND
Key check: REQUIRED_KEYS_NON_EMPTY
payment.username: PRESENT
payment.password: PRESENT
Target system auth: CHECK_NOT_RUN
Limitation: has not proven the payment system accepts the credentials
Credential values: not collected in record
```

If only the steps above were completed, the conclusion must stop at configuration being present and resolvable. If authentication was executed, replace `CHECK_NOT_RUN` with the actual outcome and record the check timestamp.

When a credential is discovered in logs, stop the leaking log path, notify the credential owner to revoke or rotate it, and restrict access to those log records per system procedures. Do not paste that value into a ticket to describe the incident.

A good diagnostic workflow leaves enough evidence to pinpoint the failing layer: resource, key structure, mapping, binding, or authentication. Each layer emits only the events necessary for the handoff recipient to continue remediation.
