# Using Config, Logger, Discovery, and URL Reader

## Lesson Objectives

After this lesson, you will be able to:

- Explain the role of core services and dependency injection in the New Backend System.
- Declare dependencies on rootConfig, logger, discovery, and urlReader in a backend plugin.
- Read required, optional, and nested configuration values using typed getters.
- Write logs by level and attach metadata to trace plugin activity.
- Resolve internal or external addresses of other backend plugins using the Discovery Service.
- Distinguish service discovery from Catalog entity discovery and the URL Reader.
- Read files, directory trees, and search files in GitHub/GitLab/Bitbucket using the URL Reader.
- Configure integrations, allowlists, and protect the URL Reader against SSRF or content leaks.
- Combine these core services in the Runbooks plugin of DEVOPS_BACKSTAGE.

## 1. Core Services in the New Backend System

The Backstage New Backend System provides foundational services so plugins can share capabilities such as reading configuration, logging, accessing databases, authenticating, scheduling, and reading content from external systems. These are called **core services**.

A plugin does not instantiate its own logger, config loader, or URL reader. The plugin declares the services it needs, and the backend framework injects the appropriate implementations into the initialization function.

For example, the runbooks backend plugin in DEVOPS_BACKSTAGE may need:

- rootConfig to read repository URLs and runbook source limits.
- logger to record document loading progress and sync errors.
- discovery to find internal addresses of Catalog or other plugins.
- urlReader to read index files and documents from GitHub/GitLab with configured integrations.

```mermaid
flowchart TD
    A[Backstage backend] --> B[Dependency injection]
    B --> C[Runbooks backend plugin]
    C --> D[rootConfig]
    C --> E[logger]
    C --> F[discovery]
    C --> G[urlReader]
    D --> H[app-config.yaml]
    E --> I[Backend log pipeline]
    F --> J[Plugin endpoints]
    G --> K[GitHub / GitLab / Bitbucket / URL allowlist]
```

Core service references are exported from the @backstage/backend-plugin-api package under the coreServices namespace. Some services have root scope and are shared across the backend; others have plugin scope and are created per plugin. rootConfig is a root-scoped service; logger, discovery, and urlReader are services that plugins commonly declare as dependencies in init.

### 1.1. Declaring Dependencies in a Backend Plugin

In the New Backend System, plugins are created using createBackendPlugin. The register function declares extensions and registers an initialization function via registerInit. The deps property describes the services required by the plugin:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const runbooksPlugin = createBackendPlugin({
  pluginId: 'runbooks',
  register(env) {
    env.registerInit({
      deps: {
        config: coreServices.rootConfig,
        logger: coreServices.logger,
      },
      async init({ config, logger }) {
        const sourceConfigured = config.has('runbooks.source.url');
        logger.info('Runbooks backend plugin initialized', {
          sourceConfigured,
        });
      },
    });
  },
});
```

The backend guarantees that service dependencies are initialized before calling init. The plugin receives the exact declared interfaces without needing to know where implementations are created or whether the backend runs in a single process or across multiple instances.

### 1.2. Why Use Dependency Injection?

- **Testability:** tests can supply fake implementations for each service.
- **Infrastructure flexibility:** operators can swap service implementations without modifying plugin logic.
- **Plugin boundaries:** a plugin only receives the services it declared.
- **Readability:** the deps list documents which capabilities the plugin requires.

Do not instantiate internal implementations of core services directly or access global singletons. Use the service references provided by the framework.

## 2. Reading Configuration with the Root Config Service

### 2.1. Role of rootConfig

coreServices.rootConfig provides read access to configuration loaded by Backstage from app-config.yaml files and configured backend config sources. It is a root-scoped service, so plugins can read configuration branches supplied to the application.

Each plugin should use a dedicated configuration namespace to avoid key collisions with other plugins. For example:

```yaml
runbooks:
  source:
    url: https://github.com/acme/platform-runbooks/blob/main/index.yaml
    refreshIntervalMinutes: 15
  display:
    includeDrafts: false
    maxItems: 200
```

Here:

- runbooks.source.url specifies the runbooks index file.
- runbooks.source.refreshIntervalMinutes sets the sync interval.
- runbooks.display.includeDrafts controls whether drafts are shown.
- runbooks.display.maxItems limits how many items are processed.

### 2.2. Reading Required and Optional Values

With Config/RootConfigService, use typed getters to enforce data types:

| Method | Return Value | Behavior when key is missing |
| --- | --- | --- |
| getString(key) | string | Throws an error. |
| getNumber(key) | number | Throws an error. |
| getBoolean(key) | boolean | Throws an error. |
| getConfig(key) | Nested Config | Throws an error. |
| getStringArray(key) | string[] | Throws an error. |
| getOptionalString(key) | string or undefined | Returns undefined. |
| getOptionalNumber(key) | number or undefined | Returns undefined. |
| getOptionalBoolean(key) | boolean or undefined | Returns undefined. |
| getOptionalConfig(key) | Config or undefined | Returns undefined. |

Optional methods still validate types. For example, getOptionalNumber throws an error if the key exists but is declared as a string.

Example:

```ts
const runbooksConfig = config.getConfig('runbooks');
const sourceConfig = runbooksConfig.getConfig('source');
const sourceUrl = sourceConfig.getString('url');
const refreshMinutes =
  sourceConfig.getOptionalNumber('refreshIntervalMinutes') ?? 15;

const displayConfig = runbooksConfig.getOptionalConfig('display');
const includeDrafts =
  displayConfig?.getOptionalBoolean('includeDrafts') ?? false;
const maxItems = displayConfig?.getOptionalNumber('maxItems') ?? 200;
```

getConfig is suited for branches that must exist. getOptionalConfig is suited for branches that may be absent and allows the plugin to fall back to defaults. Do not use untyped config.get() merely to grab a quick JSON object when typed getters already cover the need.

### 2.3. Validating Configuration at Initialization

Reading required config during initialization catches configuration errors early:

```ts
const sourceConfig = config.getConfig('runbooks.source');
const sourceUrl = sourceConfig.getString('url');
const refreshMinutes =
  sourceConfig.getOptionalNumber('refreshIntervalMinutes') ?? 15;

if (!Number.isInteger(refreshMinutes) || refreshMinutes < 1) {
  throw new Error(
    'runbooks.source.refreshIntervalMinutes must be a positive integer',
  );
}

const parsedSourceUrl = new URL(sourceUrl);
if (parsedSourceUrl.protocol !== 'https:') {
  throw new Error('Runbook source URL must use HTTPS');
}
```

Validating URLs and business constraints right when reading config avoids scheduling tasks or issuing requests with invalid values. These validations are plugin-level rules; the URL Reader still enforces backend integrations and allowlists when reading URLs.

### 2.4. Supplying Secrets in Configuration

Do not write real tokens into committed config files. Use environment variables or the deployment environment's secret manager:

```yaml
runbooks:
  source:
    url: https://github.com/acme/platform-runbooks/blob/main/index.yaml
    token: ${RUNBOOKS_GITHUB_TOKEN}
```

Environment variables must be provided to the backend process via the environment's secret store. Never expose secret values in frontend config, Catalog entities, API responses, logs, or error messages returned to users.

If the URL Reader uses an existing GitHub/GitLab integration, configure credentials under integrations so the URL Reader automatically selects the reader and authenticates per host. Only define a separate token in the plugin namespace when the source API genuinely requires separate credentials.

### 2.5. Multi-Environment Configuration

You can place shared values in app-config.yaml and override them per environment in environment-specific files:

```yaml
# app-config.yaml
runbooks:
  source:
    refreshIntervalMinutes: 15
  display:
    includeDrafts: false
```

```yaml
# app-config.production.yaml
runbooks:
  source:
    url: https://github.com/acme/platform-runbooks/blob/main/index.yaml
```

```yaml
# app-config.local.yaml
runbooks:
  source:
    url: https://github.com/acme/platform-runbooks/blob/development/index.yaml
```

Keep environment differences in configuration. Never hard-code branches, hostnames, or production endpoints in plugin code.

## 3. Writing Logs with the Logger Service

### 3.1. Plugin Logger and Root Logger

Backstage has two logger services:

- Plugin logger: obtained via coreServices.logger. It attaches the plugin ID to log entry metadata, making it easy to distinguish logs from runbooks, catalog, auth, or other plugins.
- Root logger: obtained via coreServices.rootLogger. This is the underlying logger used by root services and is suitable when implementing or customizing backend-level logging.

In regular backend plugins, prefer coreServices.logger. You do not need to manually prepend the plugin ID to every message because the logger already attaches plugin metadata.

### 3.2. Log Levels

LoggerService provides these methods:

| Level | Purpose | Examples |
| --- | --- | --- |
| debug | Details for troubleshooting. | Selected URL host, page count, cache hit/miss. |
| info | Normal operational events. | Plugin initialized, sync completed, number of runbooks loaded. |
| warn | Abnormal situations where the system can continue. | Source temporarily unavailable, skipping an invalid record. |
| error | Failed operations requiring attention. | Unable to read repository, API returned an error, or sync failed. |

Example:

```ts
logger.debug('Loading runbook source', {
  sourceHost: new URL(sourceUrl).host,
});

logger.info('Runbook index loaded', {
  documentCount: runbooks.length,
});

logger.warn('Runbook has no owner', {
  runbookId: runbook.id,
});

logger.error('Unable to load runbook index', error);
```

The logger supports structured metadata via its second argument. Fields such as sourceHost, documentCount, runbookId, or durationMs allow log systems to filter and aggregate without parsing message strings.

### 3.3. Attaching Contextual Metadata with a Child Logger

When processing a sync batch or request, you can create a child logger to attach shared context:

```ts
const syncLogger = logger.child({
  operation: 'sync-runbooks',
  source: 'platform-runbooks',
});

syncLogger.info('Starting runbook synchronization');
syncLogger.info('Runbook synchronization completed', {
  loaded: 42,
  skipped: 2,
  durationMs: 1830,
});
```

A child logger ensures all logs within an operation carry consistent metadata. In request handlers, you can include a request ID or entity reference as long as those values contain no sensitive data.

### 3.4. Configuring Backend-Wide Log Levels

The root logger is configured in app-config.yaml:

```yaml
backend:
  logger:
    level: info
    meta:
      environment: production
    overrides:
      - matchers:
          plugin: runbooks
        level: debug
```

- level sets the minimum log level written. The default is info.
- meta adds metadata to every log entry.
- overrides allows changing log levels per plugin or matcher.

The LOG_LEVEL environment variable can override the global log level. Levels in decreasing order of verbosity are debug, info, warn, and error.

Enable debug only during controlled investigations, as verbose logging can increase volume and accidentally expose data if a plugin logs excessive context.

### 3.5. Do Not Log Secrets or Sensitive Data

Never log:

- Access tokens, API keys, passwords, private keys, or cookies.
- Authorization headers or URLs whose query strings contain credentials.
- Full file contents when files might contain internal info or personal data.
- Unnecessary request/response payloads.

When logging HTTP client errors, log only status, host, operation, and correlation ID. Never log raw request headers or config secrets.

## 4. Finding Plugin Endpoints with the Discovery Service

### 4.1. What Problem Does the Discovery Service Solve?

Backend plugins may need to call another plugin's API. For example:

- The runbooks plugin needs to query Catalog for Components and owners.
- The deployment plugin needs to call Scaffolder or an internal plugin API.
- The audit plugin needs to send events to the events plugin.

Do not hard-code URLs such as localhost:7007/api/catalog. That address can change when Backstage is deployed behind a reverse proxy, ingress, service mesh, or split across multiple backends.

The Discovery Service provides a plugin's base URL based on plugin ID and deployment topology:

| Method | Returned URL | When to use |
| --- | --- | --- |
| getBaseUrl(pluginId) | Internal base URL, without a trailing slash. | When a backend plugin calls another backend plugin in the same system. |
| getExternalBaseUrl(pluginId) | External base URL reachable from the frontend or external services. | Generating callback URLs or webhook URLs. |

Discovery handles routing only. It does not issue tokens, authenticate requests, or decide whether a user is authorized to access data.

### 4.2. Getting an Internal Base URL

Declare the dependency:

```ts
deps: {
  discovery: coreServices.discovery,
},
```

Then retrieve the target plugin's URL:

```ts
const catalogBaseUrl = await discovery.getBaseUrl('catalog');
const response = await fetch(catalogBaseUrl + '/entities/by-query');
```

The base URL has no trailing slash. You can append the target plugin's API path, ensuring you use the exact endpoints published by that plugin.

### 4.3. Always Resolve the URL Right Before Each Request

Do not fetch the base URL once when initializing an API client and store it forever. Call getBaseUrl immediately before each request. Discovery can return different addresses over time or across deployment topologies, especially when the backend uses dynamic routing.

Example:

```ts
async function fetchCatalogComponents() {
  const baseUrl = await discovery.getBaseUrl('catalog');
  const response = await fetch(
    baseUrl + '/entities/by-query?filter=kind%3DComponent',
  );

  if (!response.ok) {
    throw new Error(
      'Catalog request failed with status ' + response.status,
    );
  }

  return response.json();
}
```

This example focuses on routing. In the New Backend System, backend endpoints require authentication by default. Real requests must attach an appropriate service token as shown next.

### 4.4. Authenticating When Calling Another Plugin

Discovery does not automatically add an Authorization header. For service-to-service requests, use the Auth Service to issue a token for the target plugin:

```ts
const { token } = await auth.getPluginRequestToken({
  onBehalfOf: await auth.getOwnServiceCredentials(),
  targetPluginId: 'catalog',
});
const baseUrl = await discovery.getBaseUrl('catalog');
const response = await fetch(
  baseUrl + '/entities/by-query?filter=kind%3DComponent',
  {
    headers: {
      Authorization: 'Bearer ' + token,
    },
  },
);
```

The example above performs the request using the runbooks plugin's own service identity. If the request originates inside an HTTP handler on behalf of a user, extract credentials from the request using the Http Auth Service and pass them as onBehalfOf. This preserves the initiator's principal and permissions.

Declare the additional dependencies:

```ts
deps: {
  auth: coreServices.auth,
  httpAuth: coreServices.httpAuth,
  discovery: coreServices.discovery,
},
```

Inside an HTTP handler:

```ts
const credentials = await httpAuth.credentials(req);
const { token } = await auth.getPluginRequestToken({
  onBehalfOf: credentials,
  targetPluginId: 'catalog',
});
```

Do not store tokens for long-term reuse. Request a token right before each request since tokens are time-limited and scoped to a target plugin.

### 4.5. Internal URL vs. External URL

Example:

```ts
const internalCatalogUrl = await discovery.getBaseUrl('catalog');
const callbackUrl = await discovery.getExternalBaseUrl('runbooks');
```

Internal URLs are for backend-to-backend traffic. External URLs are for when external systems must call back into Backstage, such as webhooks or callbacks. Do not use external URLs for internal requests when an internal URL is appropriate.

### 4.6. Distinguishing Discovery Service from Catalog Entity Discovery

The word "discovery" appears in multiple contexts:

- Backend Discovery Service resolves backend plugin endpoints by plugin ID.
- Catalog location/provider discovery finds entity descriptors from Git repositories, URLs, or source systems to ingest into the Software Catalog.
- Frontend Discovery API resolves backend plugin base URLs from the frontend app.

These three mechanisms have different purposes and APIs. This lesson focuses on coreServices.discovery for backend plugins.

## 5. Reading External Content with the URL Reader Service

### 5.1. What Is the URL Reader Used For?

The URL Reader Service provides a way to read content from sources with configured integrations or hosts permitted by the backend. Built-in readers support systems such as GitHub, GitLab, Bitbucket, Gitea, Gerrit, and several object stores.

Suitable use cases:

- Reading a YAML index file listing runbooks.
- Reading Markdown or YAML in a repository to build internal documentation.
- Reading a documentation directory to sync into a plugin.
- Searching files by glob, such as all Markdown files in a docs directory.
- Reading content from an internal host permitted by the operator.

The URL Reader is not a tool for discovering Backstage plugin endpoints. Discovery locates service addresses; the URL Reader fetches content from source systems.

### 5.2. Three Core Methods

The current UrlReaderService API exposes three methods:

| Method | Input | Result |
| --- | --- | --- |
| readUrl(url, options?) | URL of a single file | Response with buffer, ETag, and lastModifiedAt if supported by the provider. |
| readTree(url, options?) | URL of a repository or directory | File tree that can be iterated, read, or extracted to a directory. |
| search(url, options?) | URL with a glob pattern | List of matching files and the source tree's ETag. |

Older documentation examples may show a read method. With current backend-plugin-api types, use readUrl for reading a single file and verify types against your workspace release.

### 5.3. Reading a Single File from GitHub

Declare the dependency:

```ts
deps: {
  urlReader: coreServices.urlReader,
},
```

Read a file using a human-friendly URL copied from the Git UI:

```ts
const response = await urlReader.readUrl(
  'https://github.com/acme/platform-runbooks/blob/main/index.yaml',
);

const buffer = await response.buffer();
const content = buffer.toString('utf8');

logger.info('Runbook index downloaded', {
  bytes: buffer.byteLength,
  etag: response.etag,
});
```

The URL Reader selects the matching reader for the host, applies credentials from configured integrations, and translates the friendly URL into provider API calls. For GitHub, use github.com/.../blob/... URLs; do not manually rewrite them to raw.githubusercontent.com when the reader expects standard provider URLs.

### 5.4. Configuring the GitHub Integration

Example GitHub integration config:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

Tokens are supplied to the backend through a secret store or environment variables. The URL Reader uses the matching integration when reading files from that host. GitLab and Bitbucket have their own integration configurations; each host must be declared under the right type with matching credentials.

To read private repositories, the integration's service credentials must have read permission on those repositories. The URL Reader cannot grant permissions that the Git provider has not granted to the token.

### 5.5. Reading a Directory Tree and Listing Files

readTree fetches an entire repository or subdirectory. The response provides a file list and functions to read each file's contents:

```ts
const tree = await urlReader.readTree(
  'https://github.com/acme/platform-runbooks/blob/main/docs',
);

const files = await tree.files();

for (const file of files) {
  logger.debug('Found runbook source file', {
    path: file.path,
  });

  if (file.path.endsWith('.md')) {
    const content = await file.content();
    logger.info('Read runbook Markdown', {
      path: file.path,
      bytes: content.byteLength,
    });
  }
}
```

If you need a physical directory on disk to run a build tool or filesystem-based parser, call tree.dir() to extract the tree and work with the returned path. Always clean up temporary directories afterward; do not let repository contents accumulate indefinitely on the backend host.

### 5.6. Searching Files with Globs

search accepts a URL with a glob pattern and returns matching files:

```ts
const result = await urlReader.search(
  'https://github.com/acme/platform-runbooks/blob/main/**/*.md',
);

logger.info('Runbook Markdown files discovered', {
  fileCount: result.files.length,
  etag: result.etag,
});

for (const file of result.files) {
  logger.debug('Matched runbook file', {
    url: file.url,
  });
}
```

Example patterns:

| Pattern | Meaning |
| --- | --- |
| .../docs/**/*.md | All Markdown files in docs and its subdirectories. |
| .../catalog-info.yaml | Catalog descriptor file at the specified location. |
| .../services/*/runbook.yaml | Runbook file in each first-level service directory. |

Exact glob capabilities depend on the provider's URL reader. Verify behavior for your integration when using multi-level wildcards.

### 5.7. Reusing ETags to Avoid Redownloading Content

The URL Reader supports ETag-based caching. On the first read, save the returned ETag. On subsequent reads, pass that ETag in options:

```ts
import { NotModifiedError } from '@backstage/errors';

const previousEtag = await loadSavedEtag();

try {
  const response = await urlReader.readUrl(sourceUrl, {
    etag: previousEtag,
  });

  const content = await response.buffer();

  if (response.etag) {
    await saveEtag(response.etag);
  }

  await updateRunbookIndex(content);
} catch (error) {
  if (NotModifiedError.is(error)) {
    logger.debug('Runbook source has not changed');
    return;
  }
  throw error;
}
```

loadSavedEtag and saveEtag are plugin helpers that persist the ETag in the Cache Service or database. ETags avoid redownloading and reparsing content when the provider confirms the file has not changed. For sources that do not support ETags, the response may omit this value.

### 5.8. When Do You Need a Custom URL Reader?

If the source system is an already supported Git provider or object store, prefer the built-in reader. Create a custom reader only when an internal source has a proprietary URL format/API or cannot be handled by existing readers.

A custom reader must implement the single-file, tree, and search methods defined by the UrlReaderService contract. Register the reader factory via urlReaderFactoriesServiceRef along with a predicate selecting the reader for matching hosts. When authoring a custom reader, preserve the same authentication, allowlist, timeout, ETag, size limit, and path protection guarantees as the default reader.

## 6. Configuring Allowlists and Protecting the URL Reader

### 6.1. backend.reading.allow

By default, the URL Reader can read from configured integrations. For hosts outside standard integrations, operators can declare allowed hosts and paths under backend.reading.allow:

```yaml
backend:
  reading:
    allow:
      - host: docs.acme.example.com
        paths:
          - /runbooks/
      - host: artifacts.acme.example.com
        paths:
          - /public/catalog/
```

Exact host matches and wildcard subdomains are supported. Paths can further restrict the read scope; if paths is omitted, all paths on that host are allowed.

Never configure overly broad allowlists such as all hosts or entire internal domains when a plugin only needs to read a single directory. Declare only the hosts and paths required for functionality.

### 6.2. SSRF and Redirects

Because the URL Reader fetches resources from the backend, untrusted input URLs can cause the backend to send requests to unintended destinations if allowlists are too broad or redirects are insufficiently checked.

Guidelines:

- Never let users supply arbitrary URLs directly to the URL Reader.
- Validate schemes, hostnames, and paths against business configuration.
- Disallow access to cloud provider metadata endpoints, loopback interfaces, or internal administrative addresses.
- Enforce content size limits, timeouts, file count limits, and processing depth limits.
- Keep Backstage/backend-defaults updated with security patches.

In 2026, Backstage published an SSRF patch for FetchUrlReader because redirects from an allowlisted host could lead to non-allowlisted internal URLs. Patched backend-defaults versions announced include 0.12.2, 0.13.2, 0.14.1, and 0.15.0+ for their respective release lines. Backstage v1.47 also added redirect chain validation against backend.reading.allow. Check your installed release line and apply the appropriate patch; strict allowlists remain essential.

### 6.3. URL Reader Does Not Automatically Enforce User Permissions

The URL Reader operates using the backend's service context and integration credentials—it does not automatically integrate with the Backstage permission system or individual users' permissions on the Git provider. Consequently, a user could read content accessible to the backend token even if their personal Git account lacks permission.

Before returning fetched content to the frontend:

- Determine whether the content is meant to be visible to all Backstage users.
- If the content has access restrictions, enforce permissions in the plugin or restrict sources to authorized audiences.
- Never allow an open endpoint to fetch arbitrary private repositories solely with a service token.
- Consider disabling or replacing resolvers if placeholders or plugins could read private content outside policy.

The URL Reader is a data retrieval mechanism. It does not replace authorization and does not preserve end-user permissions from the source system.

## 7. Combining Core Services in the Runbooks Plugin

Suppose DEVOPS_BACKSTAGE has a repository containing Markdown runbooks and a YAML index file. The runbooks plugin needs to read the index, log sync status, and query Components in Catalog to link runbooks to their corresponding services.

Processing flow:

1. Read the source URL and item limit from rootConfig.
2. Create a child logger for the sync operation.
3. Use the URL Reader to read the index file via the GitHub integration.
4. Parse the content and validate the input data.
5. Use the Discovery Service to look up Catalog's internal URL.
6. Use the Auth Service to issue a plugin request token for Catalog.
7. Call the Catalog API, match entity references, and complete synchronization.

```mermaid
sequenceDiagram
    participant R as Runbooks plugin
    participant C as Root Config
    participant L as Logger
    participant U as URL Reader
    participant D as Discovery
    participant A as Auth Service
    participant K as Catalog plugin
    R->>C: Read source URL and limits
    R->>L: Create log context
    R->>U: readUrl(index.yaml)
    U-->>R: Content and ETag
    R->>D: getBaseUrl(catalog)
    D-->>R: Internal Catalog URL
    R->>A: getPluginRequestToken(catalog)
    A-->>R: Service token
    R->>K: GET entities/by-query
    K-->>R: Catalog entities
    R->>L: Log sync results
```

### 7.1. Reading and Validating the Runbook Index

The following function illustrates using config, logger, and URL Reader together:

```ts
import {
  type LoggerService,
  type RootConfigService,
  type UrlReaderService,
} from '@backstage/backend-plugin-api';

type RunbookIndexDependencies = {
  config: RootConfigService;
  logger: LoggerService;
  urlReader: UrlReaderService;
};

export async function loadRunbookIndex({
  config,
  logger,
  urlReader,
}: RunbookIndexDependencies) {
  const sourceUrl = config.getString('runbooks.source.url');
  const maxItems =
    config.getOptionalNumber('runbooks.display.maxItems') ?? 200;
  const taskLogger = logger.child({
    operation: 'load-runbook-index',
  });

  try {
    const response = await urlReader.readUrl(sourceUrl);
    const buffer = await response.buffer();

    taskLogger.info('Runbook index downloaded', {
      bytes: buffer.byteLength,
      etag: response.etag,
    });

    const entries = parseRunbookIndex(buffer.toString('utf8'));
    const limitedEntries = entries.slice(0, maxItems);

    taskLogger.info('Runbook index parsed', {
      total: entries.length,
      selected: limitedEntries.length,
    });

    return limitedEntries;
  } catch (error) {
    if (error instanceof Error) {
      taskLogger.error('Runbook index synchronization failed', error);
    } else {
      taskLogger.error('Runbook index synchronization failed', {
        error: String(error),
      });
    }
    throw error;
  }
}
```

parseRunbookIndex is the plugin's parser function, which should validate the schema and reject entries missing an ID, title, or location. In real applications, invoke this function from a request handler or scheduled task. Avoid downloading large repositories or waiting on slow external services inside init, as that delays backend startup.

### 7.2. Calling Catalog via Discovery and Auth

The following function illustrates a backend-to-backend request using the runbooks plugin's service identity:

```ts
import {
  type AuthService,
  type DiscoveryService,
  type LoggerService,
} from '@backstage/backend-plugin-api';

type CatalogDependencies = {
  auth: AuthService;
  discovery: DiscoveryService;
  logger: LoggerService;
};

export async function loadCatalogComponents({
  auth,
  discovery,
  logger,
}: CatalogDependencies) {
  const { token } = await auth.getPluginRequestToken({
    onBehalfOf: await auth.getOwnServiceCredentials(),
    targetPluginId: 'catalog',
  });
  const baseUrl = await discovery.getBaseUrl('catalog');

  const response = await fetch(
    baseUrl + '/entities/by-query?filter=kind%3DComponent',
    {
      headers: {
        Authorization: 'Bearer ' + token,
      },
    },
  );

  if (!response.ok) {
    logger.error('Catalog query failed', {
      status: response.status,
    });
    throw new Error('Unable to load Catalog components');
  }

  const result = await response.json();
  logger.info('Catalog components loaded');
  return result;
}
```

When a request originates in an HTTP handler and must preserve the user's permissions, extract credentials from the request using the Http Auth Service and pass those credentials as onBehalfOf. Do not use getOwnServiceCredentials for operations that must run with the user's permissions.

### 7.3. Placing Sync Work in the Right Lifecycle Phase

Plugin init is suitable for:

- Reading required configuration and validating values.
- Instantiating services, routers, and scheduled tasks.
- Logging that the plugin is ready.

Plugin init is not suitable for downloading large datasets or waiting on potentially slow external APIs. For periodic synchronization:

- Register a task with the Scheduler Service.
- Configure timeouts and frequencies suitable for the source.
- Log succeeded/failed item counts and duration.
- Use ETag or lastModifiedAfter if supported by the provider.
- Ensure a failed run does not wipe valid previously indexed data.

## 8. Testing and Operations

### 8.1. Testing Config

- Missing runbooks.source.url must produce a clear configuration error.
- refreshIntervalMinutes must be a positive integer.
- Non-HTTPS URLs must be rejected if policy requires HTTPS.
- Missing optional keys must fall back to sensible defaults.
- Verify production and local configs do not accidentally point to the wrong repository.

### 8.2. Testing Logger

- Verify logs include the plugin ID and operation metadata.
- Verify debug-level logs are filtered out when the global log level is info.
- Verify errors log enough context without leaking tokens or file contents.
- Verify error objects are logged in a traceable format.

### 8.3. Testing Discovery

- Verify the target plugin ID is correct.
- Verify internal URLs in local environments and environments behind an ingress.
- Verify URLs are resolved right before each request.
- Verify requests include a valid token for the target plugin.
- Verify 401/403, 404, and timeout errors are handled cleanly.

### 8.4. Testing URL Reader

- Read files from public and private repositories with configured integrations.
- Read directory trees and process only files with permitted extensions.
- Search files by glob and verify result counts.
- Test both unchanged ETags and updated ETags.
- Verify hosts outside the allowlist are rejected.
- Test invalid URL schemes, invalid paths, and redirects to unpermitted hosts.
- Test oversized files, timeouts, provider 401/403, and 404.
- Verify private content is never returned to unauthorized users.

### 8.5. Inspecting Logs When Running Locally

During local development, you can temporarily enable debug logging for the runbooks plugin:

```yaml
backend:
  logger:
    level: info
    overrides:
      - matchers:
          plugin: runbooks
        level: debug
```

Start the backend, observe logs filtered by plugin ID, and confirm index loading succeeds. Once troubleshooting is finished, restore the log level appropriate for the environment.

## 9. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Plugin fails to start | Missing required config or wrong data type. | Check the config namespace and use appropriate typed getters. |
| getString throws missing key error | Key is not declared in app-config. | Add the required key or use getOptionalString if truly optional. |
| getOptionalNumber still throws | Value exists but is declared as a string. | Change YAML value to a number without quotes. |
| Plugin reads wrong URL per environment | Production/local config values are not properly separated. | Check environment app-config files and merge order. |
| Plugin logs do not appear | Logger dependency not injected or log level filtering them out. | Check coreServices.logger and backend.logger/LOG_LEVEL. |
| Logs missing plugin ID | Using rootLogger instead of plugin logger. | Use coreServices.logger for plugin logging. |
| Logs contain secrets | Accidentally logging config, headers, or URLs with tokens. | Remove secrets from metadata and rotate exposed credentials. |
| discovery.getBaseUrl throws error | Wrong plugin ID or target plugin not installed. | Verify plugin ID and backend feature registration. |
| Plugin-to-plugin request returns 401 | Missing service token or token has wrong targetPluginId. | Use Auth Service to issue a token for the exact target plugin. |
| Plugin-to-plugin request returns 403 | Token is valid but caller lacks permission. | Check auth policy, permission policy, and target endpoint. |
| URL Reader cannot find a reader | Host does not match a configured integration or allowlist. | Configure the matching integration or backend.reading.allow for external hosts. |
| GitHub/GitLab returns 401 | Wrong/expired integration token or missing repository access. | Provide minimal read credentials and check host integration. |
| URL Reader returns 403 | Credentials authenticate but lack access to the resource. | Check repository visibility and service account permissions. |
| URL Reader rejects raw URL | URL is not in the friendly format supported by the provider reader. | Use the Git provider's blob/tree URL format. |
| readTree returns too many files | Reading entire repository instead of subdirectory or missing filter. | Scope the tree URL, filter files, and bound file count/size. |
| search finds no files | Incorrect glob pattern, branch, or path. | Verify URL, branch, path, and provider reader glob support. |
| Unchanged file still redownloaded | ETag not saved or not passed in options. | Store previous ETag and pass it in options. |
| NotModifiedError treated as sync failure | Unchanged ETag case not handled. | Catch NotModifiedError and end the run as no-op. |
| URL Reader reaches unexpected internal host | Overly broad allowlist or unchecked redirects. | Tighten allowlist, update patched backend-defaults, and check redirect chains. |
| Users view private files without Git access | URL Reader uses service credentials without enforcing user permissions. | Add authorization in the plugin or withhold private content from unauthorized users. |

## 10. Hands-on Exercise: Building the Runbooks Backend Plugin

### Problem Statement

DEVOPS_BACKSTAGE needs a backend plugin that reads a runbook catalog from an internal GitHub repository, looks up Components in the Catalog, and logs each sync run. Use rootConfig, logger, discovery, and URL Reader within their proper boundaries.

### Step 1. Declare Configuration

Create the runbooks namespace in app-config:

- source.url pointing to index.yaml in the repository.
- source.refreshIntervalMinutes setting the sync schedule.
- display.maxItems limiting how many runbooks are processed.
- GitHub credentials stored in a secret store or environment variable.

### Step 2. Inject Core Services

In the backend plugin, declare:

- coreServices.rootConfig
- coreServices.logger
- coreServices.discovery
- coreServices.urlReader
- coreServices.auth when calling other plugins.

### Step 3. Read the Runbook Index

- Use typed getters to read the URL and limits.
- Use urlReader.readUrl to read the file.
- Parse the contents and validate the schema.
- Log byte count, ETag, and entry count.

### Step 4. Query Catalog

- Call discovery.getBaseUrl('catalog') right before the request.
- Call auth.getPluginRequestToken with targetPluginId set to catalog.
- Call the Catalog query endpoint.
- Match runbook entity references with Components.

### Step 5. Verify Security

- Allow only the configured source URL.
- Use a GitHub integration with minimal read permissions.
- Check backend.reading.allow if sources sit outside integrations.
- Never log tokens or private content.
- Verify read permissions before returning data to the frontend.

### Step 6. Test Operations

- Test valid and invalid URLs.
- Test private repositories and insufficient token permissions.
- Test unchanged ETags.
- Test Catalog returning 401/403/404.
- Inspect logs and sync run status.

### Completion Criteria

- [ ] The plugin declares all required dependencies.
- [ ] Config uses typed getters and includes validation.
- [ ] Logger logs by level with plugin ID and metadata.
- [ ] Discovery resolves the correct internal endpoint for Catalog.
- [ ] Requests to Catalog carry an appropriate service token.
- [ ] URL Reader reads files via the GitHub integration.
- [ ] ETags are stored and reused.
- [ ] URLs outside integrations are restricted via the allowlist.
- [ ] Secrets are never written to logs or responses.
- [ ] Private content is access-controlled before returning to users.

### Self-Check Questions

**1. Why do plugins declare core services in deps?**

So the backend framework injects implementations, manages lifecycle, and allows swapping services in tests or deployments.

**2. How do getString and getOptionalString differ?**

getString throws an error when the key is missing; getOptionalString returns undefined. Both verify the string type.

**3. Why use coreServices.logger instead of rootLogger inside a plugin?**

The plugin logger automatically tags log entries with the plugin ID, making it easy to filter logs by plugin.

**4. Does the Discovery Service issue service tokens?**

No. Discovery returns base URLs only. The Auth Service creates tokens for plugin-to-plugin requests.

**5. How do getBaseUrl and getExternalBaseUrl differ?**

getBaseUrl returns an internal endpoint for backend-to-backend traffic; getExternalBaseUrl returns an external URL suitable for callbacks or webhooks.

**6. How does the URL Reader differ from calling fetch directly?**

The URL Reader selects readers by integration, handles provider authentication, reads files/trees/search results, and supports ETags. Direct fetch provides none of those out of the box.

**7. Why use blob/tree URLs instead of raw URLs?**

Git provider readers accept user-friendly URLs and translate them into provider API calls; raw URLs may not match the URL formats supported by the reader.

**8. What does backend.reading.allow protect?**

It restricts which hosts and paths the backend may read via FetchUrlReader. Allowlists should be minimal and must never include metadata endpoints or sensitive internal resources.

**9. Why can the URL Reader leak private content?**

The reader uses service credentials and does not automatically enforce individual Backstage users' Git permissions. The plugin must enforce authorization before returning content.

**10. When is a custom URL Reader needed?**

When a data source uses a custom URL or API not supported by built-in readers; a custom reader must uphold the same contract and security requirements.

## References

- [Backstage — Backend Services](https://backstage.io/docs/backend-system/architecture/services/): service references, dependency injection, service scope, and plugin metadata.
- [Backstage — Core Backend Service APIs](https://backstage.io/docs/backend-system/core-services/index/): catalog of core services available in the backend.
- [Backstage — Root Config Service](https://backstage.io/docs/backend-system/core-services/root-config/): reading app-config and configuring the root config service.
- [Backstage — Reading Configuration](https://backstage.io/docs/conf/reading/): typed getters and required/optional configuration.
- [Backstage — Logger Service](https://backstage.io/docs/backend-system/core-services/logger/): plugin logger, root logger, and logging conventions.
- [Backstage — Root Logger Service](https://backstage.io/docs/backend-system/core-services/root-logger/): configuring levels, metadata, and overrides.
- [Backstage — Discovery Service](https://backstage.io/docs/backend-system/core-services/discovery/): internal and external plugin base URLs.
- [Backstage — URL Reader Service](https://backstage.io/docs/backend-system/core-services/url-reader/): readUrl, readTree, search, integrations, and custom readers.
- [Backstage — Service-to-Service Auth](https://backstage.io/docs/auth/service-to-service-auth/): authentication between backend plugins.
- [Backstage — Threat Model](https://backstage.io/docs/overview/threat-model/): URL Reader risks, allowlists, plugin trust, and protecting secrets.
- [Backstage — Release v1.47.0](https://backstage.io/docs/releases/v1.47.0/): redirect chain validation changes in the URL Reader.
- [Backstage — GHSA-q2x5-4xjx-c6p9](https://github.com/backstage/backstage/security/advisories/GHSA-q2x5-4xjx-c6p9): FetchUrlReader SSRF patch and affected backend-defaults versions.

## Conclusion

In the New Backend System, config, logger, discovery, and URL Reader are core services injected through plugin dependencies. rootConfig enables strongly typed config reads and environment separation; logger produces logs tagged with plugin metadata; Discovery Service locates internal or external endpoints without hard-coding URLs; and URL Reader fetches files, directory trees, and search matches from configured integration sources. Combined with the Auth Service for service-to-service requests, tight allowlists, and authorization checks for private content, DEVOPS_BACKSTAGE plugins can integrate operational data consistently, testably, and securely.
