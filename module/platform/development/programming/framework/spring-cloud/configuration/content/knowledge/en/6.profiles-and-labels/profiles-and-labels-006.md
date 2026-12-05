# Handling Labels Containing Slashes in the Config Server API

In Spring Cloud Config, the label parameter typically represents a Git branch, tag, or commit used to select a configuration version. Config Server's environment endpoint has the form /{application}/{profile}/{label}. If a branch or tag name contains a slash /, such as feature/checkout, placing that name directly into the URL creates an extra path segment. Spring MVC and upstream proxies can interpret that slash as a delimiter between URL parameters, preventing Config Server from receiving the intended label.

With the default Git backend, Spring Cloud Config defines a safe representation: replace each / in the label with the special sequence (_). Thus, the Git ref feature/checkout is called via the API as feature(_)checkout. Config Server converts this marker back into a slash when looking up the Git ref.

This lesson explains why that convention is needed, how to call the endpoint directly, how to configure Config Client, and how to diagnose cases where the API cannot find a branch. This applies to Spring Cloud Config's default Git backend; other backends may define label semantics differently.

After this lesson, you will be able to:

- Explain the conflict between `/` in Git refs and the path structure of HTTP endpoints.
- Convert labels with one or more slashes to `(_)` form when calling the API directly.
- Distinguish how labels are passed to the REST API versus configuring spring.cloud.config.label on Config Client.
- Inspect requests, responses, and Git refs to trace the cause of failures.
- Design tests to prevent failures when branches or tags have hierarchical names.

## 1. Config Server Endpoint and the Role of Label

Config Server serves configuration based on three primary parameters:

| Parameter | Meaning | Example |
|---|---|---|
| application | Name of the application requesting configuration | order-service |
| profile | Profile or list of profiles | prod |
| label | Configuration version in the Git backend | main, release-2026-11, feature/checkout |

The JSON environment endpoint typically has the structure:

~~~text
GET /{application}/{profile}/{label}
~~~

Example with a simple branch:

~~~text
GET http://localhost:8888/order-service/prod/main
~~~

Here, main contains no slashes so it fits cleanly inside a single path segment.

Label is a routing parameter for the configuration version. It is neither a profile nor a configuration filename. A profile selects the property set suited to an environment or runtime purpose; a label selects the revision of the Git repository that Config Server reads. For example, prod is a profile, while release-2026-11 can be a Git tag.

## 2. Why Do Slashes Cause Errors?

Git allows branch and tag names with slashes to group branches by convention. For example:

~~~text
feature/checkout
feature/payment-v2
release/2026/11
hotfix/order-timeout
~~~

Meanwhile, URLs use `/` to separate path segments. If you place the raw branch feature/checkout into the endpoint, the request becomes:

~~~text
GET http://localhost:8888/order-service/prod/feature/checkout
~~~

This URL has an extra checkout segment. The environment endpoint expects three parameters—application, profile, and label; the slash in the Git ref changed the path structure. Depending on the version of Spring MVC, servlet container, reverse proxy, or API gateway, the request may fail to match a route, be rejected, or be interpreted as a different path.

Do not rely on encoding slashes as %2F. Some proxies or containers decode that character before routing, some configurations block encoded slashes, and behavior can differ across environments. Spring Cloud Config provides its own token to represent slashes in the path.

## 3. Rule for Replacing Slashes with the (_) Token

With the default Git backend, every `/` in a branch or tag must be replaced by the string (_) when placing the label into an HTTP URL.

| Actual Git label | Label placed in HTTP path |
|---|---|
| feature/checkout | feature(_)checkout |
| feature/payment-v2 | feature(_)payment-v2 |
| release/2026/11 | release(_)2026(_)11 |
| hotfix/order/timeout | hotfix(_)order(_)timeout |
| main | main |

For example, the Git ref feature/checkout is called as follows:

~~~text
GET /order-service/prod/feature(_)checkout
~~~

For labels with multiple slashes, replace every single slash. Do not replace only the first or last one.

`(_)` is a marker solely for Config Server path representation. It does not rename the branch in Git. The repository still holds the real branch feature/checkout; Git administrators still check out, merge, and delete the branch using that real name.

## 4. Calling the REST API Directly

When testing Config Server from a browser, curl, or a custom HTTP client, use the label with slashes replaced by (_).

Example with branch feature/checkout:

~~~bash
curl --fail --show-error 'http://localhost:8888/order-service/prod/feature(_)checkout'
~~~

Example with branch release/2026/11:

~~~bash
curl --fail --show-error 'http://localhost:8888/order-service/prod/release(_)2026(_)11'
~~~

Wrap the entire URL in single quotes when using the command line. Parentheses in the token can be interpreted by shells as special syntax; quoting the URL preserves the exact string sent. Spring Cloud Config documentation also notes that the token needs escaping when invoked from command-line tools like curl.

When the request succeeds, the JSON response represents an Environment with application name, profiles, label, version/state, and a list of property sources. Inspect these fields to confirm Config Server returned the expected application, profile, and Git ref. Do not share the full response if it could contain sensitive configuration details.

## 5. Configuring the Label in Spring Cloud Config Client

Config Client can also request a specific label via spring.cloud.config.label. For example:

~~~yaml
spring:
  application:
    name: order-service
  config:
    import: "configserver:http://localhost:8888"
  cloud:
    config:
      label: feature/checkout
~~~

Distinguish two cases:

- **Config Client configuration:** the spring.cloud.config.label property describes the Git label the application wants to fetch. In current Config Client implementations, the loader converts labels containing slashes into path-safe form before building the request to Config Server. Therefore, you can declare the real Git ref feature/checkout in client configuration.
- **Calling the REST API directly:** the caller constructs the URL manually and therefore must replace slashes with (_), such as feature(_)checkout.

If you are using an older Config Client version, legacy bootstrap mode, or a custom HTTP client, check the actual outgoing request and the exact documentation for that version before deciding which format to configure. A custom client might not perform this conversion step. Do not guess by replacing slashes with %2F and do not double-encode the token.

For example, with a client using label release/2026/11, the safe request path the server should receive corresponds to:

~~~text
/order-service/prod/release(_)2026(_)11
~~~

In client logs, you can inspect the request URL and response status. Do not enable logging that prints credentials, tokens, or full configuration contents in production just to verify a label.

## 6. The Token Can Also Be Used for Application

Spring Cloud Config's Git backend documentation notes that the (_) marker can also be applied to the application parameter if that parameter value contains slashes. This can be useful in certain application naming or organization/repository layouts.

For example, when the application parameter is represented as team-a/order-service, the path-safe form is:

~~~text
team-a(_)order-service
~~~

This is a rule for Config Server path parameters. Do not arbitrarily apply the token to profiles or other configuration values unless endpoint documentation calls for it.

## 7. Checklist When the API Cannot Find a Label

When a request returns an error or Config Server returns the wrong configuration, check in order:

1. **Verify the Git ref exists:** check the exact branch or tag in the remote repository. Pay attention to letter casing, hyphens, and the full name.
2. **Check the URL path:** if the Git ref contains slashes, replace all slashes with (_) in direct requests.
3. **Check shell and proxy:** quote the URL when using curl; check whether a gateway rewrites, decodes, or blocks paths.
4. **Confirm application and profile:** check spring.application.name, profiles, and the profile order sent by the client.
5. **Confirm Config Server reads the right repository:** check Git URI, access permissions, fetched labels, and backend refresh/cache settings.
6. **Inspect the response:** verify status code, application name, profiles, label, and property sources. Even a successful response should be checked to ensure the right revision.
7. **Compare with Config Client's request:** if direct calls succeed while the client fails, inspect the client version and the exact path the client sends.

Common symptoms:

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Request has extra path segments after label and returns 404 | Slashes in label were not replaced | Use (_) for every slash |
| Request is rejected by proxy | Proxy blocks encoded slashes or path characters | Use the (_) token per Config Server convention and check gateway rules |
| API returns branch not found error | Wrong Git ref, not yet fetched, or wrong label sent | Check branch/tag on remote and Git backend |
| API returns configuration from another branch | Wrong label, fallback, or unexpected client configuration | Compare label in request and response |
| Direct API call works but Config Client fails | Version difference or custom URL builder does not convert slashes | Inspect the URL sent by the client and how that version handles labels |
| Branch with multiple slashes still fails | Only one slash was replaced | Replace every slash with (_) |

## 8. Automated Testing for Labels with Slashes

Have integration tests covering at least one branch or tag containing slashes. The goal is to verify that both direct API calls and Config Client select the right revision.

Example manual check in a test environment:

~~~bash
# Actual Git ref: feature/checkout
curl --fail --show-error 'http://localhost:8888/order-service/test/feature(_)checkout'
~~~

If you can create a Git fixture for testing, place an easily recognizable value in each label:

~~~yaml
config:
  revision-marker: feature-checkout
~~~

Then verify the response contains config.revision-marker=feature-checkout. Create another label with a different marker to catch cases where the server accidentally returns configuration from the default branch.

With Config Client, start a test context with spring.cloud.config.label=feature/checkout, then verify the expected value is loaded. Tests should run with the same Spring Cloud Config Client and Server versions deployed in production; do not infer the behavior of one version solely from results on another version.

## 9. Operational Conventions for Git Labels

To reduce errors when developing across multiple configuration branches, the team can standardize on:

- Use clearly structured branch names such as feature/..., release/..., or hotfix/....
- Record the real Git ref in deployment docs and pull requests.
- When calling the Config Server REST API directly, always convert slashes to (_).
- When using Config Client, configure the Git label in the way supported by the client version; test requests when upgrading or changing bootstrap mode.
- Avoid creating Git refs containing the literal special sequence (_), as it is used as the path slash-replacement marker and can cause ambiguity during mapping.
- Record the actual label and commit SHA on deployment to enable reproduction or rollback.
- Protect Config Server endpoints with authentication, authorization, and TLS; do not leave configuration endpoints publicly open without controls.

## 10. Self-Check

1. Why shouldn't the feature/checkout branch be placed raw into the label segment of the URL /{application}/{profile}/{label}?
2. For Git label release/2026/11, what string must be used in the URL path?
3. Does the (_) token rename the branch in Git or only change its HTTP path representation?
4. When do you need to replace slashes with (_) manually, and when can Config Client perform that conversion?
5. If a request uses the right token yet still cannot find the branch, which components should you inspect?
6. Why shouldn't you default to using %2F instead of the (_) convention?

Create a test branch named feature/config-label-demo, add an identifying property to the configuration, and call Config Server using a URL containing feature(_)config-label-demo. Then start Config Client with the corresponding label, verify the received value, and compare label/version in the response to confirm both paths point to the same Git ref.

## References

- [Spring Cloud Config — Git Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html)
- [Spring Cloud Config — Client: Locating Remote Configuration Resources](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [ConfigServerConfigDataLoader.java — Spring Cloud Config source](https://github.com/spring-cloud/spring-cloud-config/blob/main/spring-cloud-config-client/src/main/java/org/springframework/cloud/config/client/ConfigServerConfigDataLoader.java)
