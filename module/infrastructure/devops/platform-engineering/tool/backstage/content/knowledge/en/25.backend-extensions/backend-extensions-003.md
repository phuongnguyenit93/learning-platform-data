# Writing a Catalog Entity Provider for an Organization Data Source

## Learning Objectives

After this lesson in the **Backend Extensions** chapter of **DEVOPS_BACKSTAGE**, you will be able to:

1. Explain the role of an Entity Provider in the Software Catalog lifecycle and distinguish providers from processors, static locations, and incremental providers.
2. Choose the right synchronization model when the organization manages Users, Groups, Components, or Resources in an external system.
3. Design a mapping from source data to Backstage entities with stable entity references, metadata, and owner/member relationships.
4. Scaffold a backend module with the Backstage CLI and implement the EntityProvider interface.
5. Register the provider via catalogProcessingExtensionPoint in the new backend system.
6. Configure multiple instances, sync schedules, endpoints, and credentials safely.
7. Choose full mutations or delta mutations based on source characteristics.
8. Handle pagination, API errors, incomplete data, entity conflicts, and organizational changes.
9. Test mapping, synchronization, and entity deletion behavior before deployment.
10. Operate the provider with proper monitoring, least-privilege permissions, and data retention policies.

## 1. When Do You Need to Write an Entity Provider?

The Software Catalog needs to know about software assets, owning teams, and the relationships between them. In many organizations, this data already lives in other systems:

- HR or an Identity Directory manages employees, departments, and groups.
- A CMDB manages services, applications, databases, and resources.
- Cloud inventory manages AWS, Azure, or GCP resources.
- A product management system stores domains, systems, and services.
- An Internal Developer Platform stores information about environments and workloads.

If you keep re-entering that data using catalog-info.yaml files, the organization has to maintain two sources of truth. Data easily drifts when employees change teams, services change owners, or resources are deleted.

An Entity Provider allows the Catalog to synchronize entities directly from an authoritative source. The provider reads the data, transforms it into entities following the Backstage model, and notifies the Catalog of changes.

Example in DEVOPS_BACKSTAGE:

- HR Directory is the authoritative source of Users and Groups.
- Catalog receives Users and Groups from a provider named org-directory.
- Component payments-api in a repository declares owner as group:default/payments.
- Catalog uses the Group entity to establish the ownership relation between the Component and the Payments team.
- When an employee moves to another team in HR, the next sync updates the memberOf relation.

A provider does not need to generate every entity in the organization. Limit it to the kinds that the source system genuinely owns. In this example, HR Directory creates Users and Groups; Components and APIs can still come from each team's repositories.

## 2. Where an Entity Provider Sits in the Catalog Architecture

Catalog has three main stages: ingestion, processing, and stitching.

~~~mermaid
flowchart TD
    SRC["Organization data source<br/>HR / CMDB / Inventory"] --> P["Entity Provider"]
    P --> RAW["Unprocessed entities<br/>Catalog database"]
    RAW --> PROC["Policies and Processors"]
    PROC --> REL["Metadata, errors, and relations"]
    REL --> STITCH["Stitching"]
    STITCH --> FINAL["Processed Catalog entities"]
    FINAL --> API["Catalog API"]
    API --> UI["Backstage Catalog UI"]
~~~

**Ingestion:** The provider reads source data and writes raw entities into the Catalog. Entities do not appear immediately on the Catalog API because they still must go through processing.

**Processing:** Catalog runs policies and processors to validate, enrich metadata, emit relations, or discover related entities.

**Stitching:** Catalog combines processed data into the final entities served by the API and frontend.

The provider is the entry point for feeding raw data into the Catalog. It does not replace processors and does not take on all validation, relation processing, or stitching on its own.

### 2.1. Provider vs. processor

| Criterion | Entity Provider | Catalog Processor |
| --- | --- | --- |
| Role | Feeds raw entities from an external source into Catalog | Processes entities inside the processing loop |
| Execution timing | On a schedule, webhook, event, or custom trigger | When Catalog processes an entity |
| Input | External API, database, directory, or source events | Unprocessed entity and processing context |
| Output | Raw entities via mutations | Enriched/transformed entity, relations, errors, or child entities |
| Use when | Syncing authoritative data from another system | Enriching, validating, or handling custom locations/entities |

For example, if you want to sync all employees and departments from HR, use an Entity Provider. If you want to add metadata to a Component while Catalog processes entities, consider a processor.

### 2.2. Provider vs. static location

If the source already outputs descriptor files in Backstage format and those files are stored in Git, you can use catalog.locations or discovery integrations. Writing a new provider is not always necessary.

Static location example:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/platform-catalog/blob/main/org.yaml
~~~

A provider is appropriate when you need to call APIs, transform structured data, run scheduled syncs, or consume source events.

### 2.3. Standard provider vs. incremental provider

A standard provider has two mutation types:

- full: sends the provider's entire current snapshot.
- delta: sends only added/updated entities and removed entities.

For small or medium sources, full mutations are usually simpler and easier to recover from after missed updates.

For very large sources, a full snapshot can consume significant memory and create heavy processing load. Delta events can miss events while Backstage is down. Backstage provides incremental entity providers tailored to large paginated sources, using bursts, mark-and-sweep, retries, and backoff. Section 13 examines when to adopt that model.

## 3. Designing the Mapping from an Organization Source to Catalog

Before writing code, align on which entities belong to which source and which identifiers are used.

### 3.1. Choosing entity kinds by data ownership

For example, an HR Directory can provide:

| HR Data | Catalog entity | Key fields |
| --- | --- | --- |
| Employee | User | metadata.name, profile.displayName, profile.email |
| Department/team | Group | metadata.name, spec.type, spec.profile |
| Group membership | Relation between User and Group | User.spec.memberOf, Group.spec.members |
| Employee ID | User identifier | metadata.name or source annotation |
| Department code | Group identifier | metadata.name or source annotation |

Do not put HR data onto a Component just because Components have an owner. User and Group are distinct entities, and Component uses an entity reference to point to its owner.

### 3.2. Using stable identifiers

metadata.name is part of the entity reference and should not change when a display name changes.

Examples:

- Employee ID E-1042 can map to user:default/e-1042.
- Department code PAYMENTS can map to group:default/payments.
- Display name "Payments Engineering" can change while the entity name payments stays the same.

Do not use displayName as an ID if employees can change names or departments can change spelling. If the source lacks stable IDs, establish an identifier convention and clear migration process.

ID normalization must also detect collisions. Two distinct source codes could collapse into the same slug after stripping spaces and special characters. The provider should check for duplicate entity references and raise an error rather than silently overwriting.

### 3.3. Linking Users to Groups

A User entity can declare spec.memberOf:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: e-1042
  title: Alex Chen
spec:
  profile:
    displayName: Alex Chen
    email: alex.chen@example.com
  memberOf:
    - payments
~~~

A Group entity can declare spec.members:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
  title: Payments Engineering
spec:
  type: department
  profile:
    displayName: Payments Engineering
  children: []
  members:
    - e-1042
~~~

The example above uses short entity references within the default namespace. In code and multi-namespace systems, normalize and compare full entity references such as user:default/e-1042 and group:default/payments.

Keep both directions consistent if both User and Group declare membership. If the source only stores one direction, the provider can construct the reverse list during mapping.

### 3.4. Linking Components to a Group owner

A Component owned by a team can declare:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
~~~

The HR provider creates the corresponding Group. Catalog processes entity references and emits ownership relations. If the Group has not been synced yet, the Component's owner reference will not resolve properly.

Do not let the HR provider overwrite Components. The repository or CMDB designated as the source of truth for the Component must remain responsible for that entity.

## 4. EntityProvider Interface and Lifecycle

An Entity Provider implements the interface from the @backstage/plugin-catalog-node package.

~~~ts
export interface EntityProvider {
  getProviderName(): string;
  connect(connection: EntityProviderConnection): Promise<void>;
}
~~~

Two main methods:

- getProviderName(): returns a unique, stable name for each provider instance.
- connect(connection): called by Catalog when initializing the provider, supplying the connection to send mutations.

A provider controls its own synchronization timing. A common pattern is creating a scheduled task inside connect and polling an API on a schedule. Another provider might store the connection and listen for webhooks or subscribe to events.

### 4.1. Provider identity

Each provider instance owns a separate entity bucket in Catalog. Catalog uses the name returned by getProviderName to track which entities belong to which provider.

The name must be:

- Unique across active providers.
- Stable across deployments.
- Inclusive of the instance ID if one class serves multiple environments.
- Independent of random UUIDs regenerated on every startup.

Example:

~~~ts
getProviderName(): string {
  return 'org-directory:' + this.id;
}
~~~

With two instances, production and staging, the provider names will be org-directory:production and org-directory:staging.

If you rename a provider after data has already been synced, Catalog may treat the new name as a different provider. Old entities may become orphan provider data and get deleted under the default orphanProviderStrategy. Thus, the provider name is part of the data's identity, not just a log label.

### 4.2. EntityProviderConnection

The provider uses EntityProviderConnection to send updates:

~~~ts
export interface EntityProviderConnection {
  applyMutation(mutation: EntityProviderMutation): Promise<void>;
  refresh(options: EntityProviderRefreshOptions): Promise<void>;
}
~~~

applyMutation accepts a full or delta mutation. refresh asks Catalog to schedule reprocessing for entities matching a refresh key; it does not replace syncing entities from the source.

### 4.3. DeferredEntity

Each entity is submitted to Catalog as a DeferredEntity:

~~~ts
type DeferredEntity = {
  entity: Entity;
  locationKey?: string;
};
~~~

entity is a User, Group, Component, or other valid kind. locationKey is an opaque string distinguishing the entity's source and assisting conflict resolution. For multi-instance providers, locationKey should clearly identify the provider and instance.

## 5. Creating the Backend Module with the Backstage CLI

From the Backstage root directory, run:

~~~bash
yarn new --select catalog-provider-module
~~~

When the CLI prompts for the module ID, enter for example:

~~~text
org-directory-provider
~~~

The template generates a package structure similar to:

~~~text
plugins/
  catalog-backend-module-org-directory-provider/
    config.d.ts
    package.json
    src/
      index.ts
      module.ts
      provider/
        OrgDirectoryProvider.ts
        OrgDirectoryProvider.test.ts
        readProviderConfigs.ts
~~~

The template scaffolds the essential parts:

- A Provider class implementing EntityProvider.
- Multi-instance provider configuration.
- Scheduler task and schedule parsing.
- A backend module to register the provider.
- A test file for the provider.

Keep the scaffolded structure as your baseline. Focus on replacing the API reading and entity mapping logic to match the organization data source contract.

### 5.1. Core packages

A provider typically uses:

~~~text
@backstage/backend-plugin-api
@backstage/config
@backstage/catalog-model
@backstage/plugin-catalog-node
~~~

- backend-plugin-api provides logger, scheduler, and createBackendModule.
- config provides Config for reading app-config.
- catalog-model provides UserEntity, GroupEntity, and annotation constants.
- plugin-catalog-node provides EntityProvider, EntityProviderConnection, and DeferredEntity.

Do not import EntityProvider from frontend or catalog React packages. This is a backend API.

## 6. Implementing a Provider for an HR Directory

This example syncs departments and employees from an internal HR API.

Assume the API returns a complete snapshot:

~~~json
{
  "complete": true,
  "departments": [
    {
      "code": "PAYMENTS",
      "displayName": "Payments Engineering",
      "members": [
        {
          "employeeId": "E-1042",
          "displayName": "Alex Chen",
          "email": "alex.chen@example.com"
        }
      ]
    }
  ]
}
~~~

The complete field indicates the response is a full snapshot. If the API only returns partial data due to pagination errors or timeouts, the provider must not treat it as a complete snapshot.

### 6.1. Declaring source types

~~~ts
export type DirectoryMember = {
  employeeId: string;
  displayName: string;
  email?: string;
  photoUrl?: string;
};

export type DirectoryDepartment = {
  code: string;
  displayName: string;
  members: DirectoryMember[];
};

export type DirectorySnapshot = {
  complete: boolean;
  departments: DirectoryDepartment[];
};
~~~

These types describe the internal API response, not Backstage entities. The provider is responsible for converting between the two models.

### 6.2. Normalizing entity names

~~~ts
export function toEntityName(value: string): string {
  const name = value
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');

  if (!name) {
    throw new Error('Cannot create entity name from an empty identifier');
  }

  return name;
}
~~~

In production, prefer source IDs that are already normalized. The function above is an example converting an employee ID and department code into an entity name. Collisions must be detected after normalization.

### 6.3. Mapping Groups and Users to DeferredEntity

~~~ts
import {
  ANNOTATION_LOCATION,
  ANNOTATION_ORIGIN_LOCATION,
  GroupEntity,
  UserEntity,
} from '@backstage/catalog-model';
import { DeferredEntity } from '@backstage/plugin-catalog-node';

export function mapDirectorySnapshot(
  snapshot: DirectorySnapshot,
  source: string,
  locationKey: string,
): DeferredEntity[] {
  if (snapshot.complete !== true) {
    throw new Error('Directory response is not a complete snapshot');
  }

  if (!Array.isArray(snapshot.departments)) {
    throw new Error('Directory response has no departments array');
  }

  const location = 'hr-directory:' + source;
  const groups: GroupEntity[] = [];
  const users = new Map<
    string,
    { member: DirectoryMember; memberOf: Set<string> }
  >();
  const seenGroups = new Set<string>();

  for (const department of snapshot.departments) {
    const groupName = toEntityName(department.code);
    const groupRef = 'group:default/' + groupName;

    if (seenGroups.has(groupRef)) {
      throw new Error('Duplicate group reference: ' + groupRef);
    }
    seenGroups.add(groupRef);

    if (!Array.isArray(department.members)) {
      throw new Error('Department has invalid members: ' + groupRef);
    }

    const memberRefs: string[] = [];

    for (const member of department.members) {
      const userName = toEntityName(member.employeeId);
      const userRef = 'user:default/' + userName;

      if (!member.displayName) {
        throw new Error('User is missing displayName: ' + userRef);
      }

      memberRefs.push(userRef);

      const existing = users.get(userRef);
      if (existing) {
        if (
          existing.member.displayName !== member.displayName ||
          existing.member.email !== member.email
        ) {
          throw new Error('Conflicting profile data for ' + userRef);
        }
        existing.memberOf.add(groupRef);
      } else {
        users.set(userRef, {
          member,
          memberOf: new Set([groupRef]),
        });
      }
    }

    groups.push({
      apiVersion: 'backstage.io/v1alpha1',
      kind: 'Group',
      metadata: {
        name: groupName,
        title: department.displayName,
        annotations: {
          [ANNOTATION_LOCATION]: location,
          [ANNOTATION_ORIGIN_LOCATION]: location,
        },
      },
      spec: {
        type: 'department',
        profile: {
          displayName: department.displayName,
        },
        children: [],
        members: memberRefs,
      },
    });
  }

  const userEntities: UserEntity[] = Array.from(users.entries()).map(
    ([userRef, value]) => {
      const userName = userRef.replace('user:default/', '');
      const member = value.member;

      return {
        apiVersion: 'backstage.io/v1alpha1',
        kind: 'User',
        metadata: {
          name: userName,
          title: member.displayName,
          annotations: {
            [ANNOTATION_LOCATION]: location,
            [ANNOTATION_ORIGIN_LOCATION]: location,
          },
        },
        spec: {
          profile: {
            displayName: member.displayName,
            ...(member.email ? { email: member.email } : {}),
            ...(member.photoUrl ? { picture: member.photoUrl } : {}),
          },
          memberOf: Array.from(value.memberOf),
        },
      };
    },
  );

  return [...groups, ...userEntities].map(entity => ({
    entity,
    locationKey,
  }));
}
~~~

This mapping performs several tasks:

- Creates a Group from each department.
- Creates a User from a stable employee ID.
- Populates memberOf and members to represent organizational relationships.
- Allows an employee to belong to multiple Groups.
- Detects duplicate Group references and inconsistent profiles for the same User.
- Adds managed-by-location and managed-by-origin-location.
- Attaches locationKey so Catalog identifies the owning source.

If the source allows an employee to appear in multiple departments, the code merges memberships into a single User entity. Do not emit multiple User entities with the same entity reference.

### 6.4. Why are two managed-by annotations required?

Each DeferredEntity submitted by a provider must have two annotations:

- backstage.io/managed-by-location: the direct source managing the entity.
- backstage.io/managed-by-origin-location: the original source that created the entity.

If these annotations are missing, Catalog may fail to display the entity and emit warning logs. Use the ANNOTATION_LOCATION and ANNOTATION_ORIGIN_LOCATION constants to avoid typos in keys.

A location reference usually follows the type:target format, for example hr-directory:https://directory.example.internal/api/v1/organization. This is metadata indicating the data source, not a UI URL to be opened.

### 6.5. Avoid excessive personal data

Sync only the fields needed for the developer portal. Typically, displayName, business email, and avatar picture are sufficient. Avoid syncing date of birth, personal phone numbers, home addresses, salary details, performance reviews, or sensitive HR data.

Determine who is permitted to view User/Group profiles and comply with the organization's data protection policy. If the source does not allow sharing email or picture in Catalog, omit those fields from the mapping.

## 7. Completing OrgDirectoryProvider

The provider uses the Scheduler Service to synchronize snapshots on a schedule. Each run calls applyMutation only after reading and validating all data successfully.

~~~ts
import { randomUUID } from 'node:crypto';
import {
  LoggerService,
  SchedulerService,
  SchedulerServiceTaskRunner,
} from '@backstage/backend-plugin-api';
import { Config } from '@backstage/config';
import {
  DeferredEntity,
  EntityProvider,
  EntityProviderConnection,
} from '@backstage/plugin-catalog-node';
import { readProviderConfigs } from './readProviderConfigs';
import {
  DirectorySnapshot,
  mapDirectorySnapshot,
} from './mapDirectorySnapshot';

type ProviderOptions = {
  id: string;
  target: string;
  token?: string;
  logger: LoggerService;
  taskRunner: SchedulerServiceTaskRunner;
};

export class OrgDirectoryProvider implements EntityProvider {
  readonly #id: string;
  readonly #target: string;
  readonly #token?: string;
  readonly #logger: LoggerService;
  readonly #taskRunner: SchedulerServiceTaskRunner;

  constructor(options: ProviderOptions) {
    this.#id = options.id;
    this.#target = options.target;
    this.#token = options.token;
    this.#logger = options.logger;
    this.#taskRunner = options.taskRunner;
  }

  static fromConfig(
    configRoot: Config,
    options: {
      logger: LoggerService;
      scheduler: SchedulerService;
    },
  ): OrgDirectoryProvider[] {
    return readProviderConfigs(configRoot).map(providerConfig => {
      return new OrgDirectoryProvider({
        id: providerConfig.id,
        target: providerConfig.target,
        token: providerConfig.token,
        logger: options.logger,
        taskRunner: options.scheduler.createScheduledTaskRunner(
          providerConfig.schedule,
        ),
      });
    });
  }

  getProviderName(): string {
    return 'org-directory:' + this.#id;
  }

  async connect(connection: EntityProviderConnection): Promise<void> {
    const taskId = this.getProviderName() + ':refresh';

    await this.#taskRunner.run({
      id: taskId,
      fn: async () => {
        const logger = this.#logger.child({
          taskId,
          taskInstanceId: randomUUID(),
        });

        try {
          const entities = await this.read({ logger });
          logger.info('Read ' + entities.length + ' organization entities');

          await connection.applyMutation({
            type: 'full',
            entities,
          });
        } catch (error) {
          logger.error('Organization directory refresh failed', error);
        }
      },
    });
  }

  private async read(options: {
    logger: LoggerService;
  }): Promise<DeferredEntity[]> {
    const { logger } = options;
    logger.info('Reading organization directory from ' + this.#target);

    const response = await fetch(this.#target, {
      headers: this.#token
        ? { Authorization: 'Bearer ' + this.#token }
        : undefined,
    });

    if (!response.ok) {
      throw new Error(
        'Organization API returned HTTP ' + response.status,
      );
    }

    const snapshot = (await response.json()) as DirectorySnapshot;

    if (snapshot.complete !== true) {
      throw new Error('Organization API returned an incomplete snapshot');
    }

    const entities = mapDirectorySnapshot(
      snapshot,
      this.#target,
      this.getProviderName(),
    );

    return entities;
  }
}
~~~

This is an illustrative structure based on the provider module template. The name and types of readProviderConfigs are generated by the CLI. Keep the template-generated parser and adjust the config schema for the target, token, and schedule fields of the organization source.

### 7.1. Why shouldn't mutations be sent before reading completes?

Suppose an API has 5 pages, and the last page returns 503. If the provider already sent a full mutation with the first 4 pages, Catalog would treat the snapshot as containing only those 4 pages and delete entities belonging to the last page.

For a full snapshot:

1. Read all pages completely.
2. Verify the response is complete.
3. Validate structure and entity references.
4. Only then call applyMutation.
5. If any step fails, do not submit an incomplete snapshot.

For very large sources, use an incremental provider to avoid holding the entire snapshot in memory.

### 7.2. Handling empty snapshots

An API may return HTTP 200 and an empty list due to a query bug, incorrect permissions, or source maintenance. If the provider sends an empty full mutation, all entities in its bucket can be deleted.

Explicitly determine whether an empty snapshot is valid. You can check a complete flag, total record count, minimum expected count, or status flag from the API. If the organization source cannot legitimately be empty, reject empty snapshots and raise an alert.

## 8. Registering the Provider in a Backend Module

The backend module uses Catalog's extension point to add the provider.

File module.ts:

~~~ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { catalogProcessingExtensionPoint } from '@backstage/plugin-catalog-node';
import { OrgDirectoryProvider } from './provider/OrgDirectoryProvider';

export const catalogModuleOrgDirectory = createBackendModule({
  pluginId: 'catalog',
  moduleId: 'org-directory-provider',
  register({ registerInit }) {
    registerInit({
      deps: {
        logger: coreServices.logger,
        config: coreServices.rootConfig,
        scheduler: coreServices.scheduler,
        processing: catalogProcessingExtensionPoint,
      },
      async init({ logger, scheduler, config, processing }) {
        const providers = OrgDirectoryProvider.fromConfig(config, {
          logger,
          scheduler,
        });

        processing.addEntityProvider(providers);
      },
    });
  },
});
~~~

File index.ts:

~~~ts
export { catalogModuleOrgDirectory as default } from './module';
~~~

### 8.1. Catalog's extension point

catalogProcessingExtensionPoint allows modules to extend Catalog processing. Providers are registered via:

~~~ts
processing.addEntityProvider(providers);
~~~

The module has pluginId set to catalog because it extends the Catalog backend. moduleId must be unique within the plugin scope.

The module uses coreServices.logger, rootConfig, and scheduler to instantiate providers from configuration. Do not create your own logger or scheduler if Backstage's built-in services satisfy the requirements.

### 8.2. Adding the module to the backend

Example packages/backend/src/index.ts:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(
  import('./plugins/catalog-backend-module-org-directory-provider'),
);

backend.start();
~~~

The CLI scaffold may automatically update the backend package and registration. Check the paths created in your actual workspace and ensure the module is loaded alongside the Catalog backend.

## 9. Configuring the Provider in app-config.yaml

Example configuring two instances:

~~~yaml
catalog:
  providers:
    orgDirectory:
      production:
        target: https://directory-api.example.internal/v1/organization
        token: ORG_DIRECTORY_PRODUCTION_TOKEN
        schedule:
          frequency:
            minutes: 30
          timeout:
            minutes: 3
      staging:
        target: https://directory-api.staging.example.internal/v1/organization
        token: ORG_DIRECTORY_STAGING_TOKEN
        schedule:
          frequency:
            hours: 1
          timeout:
            minutes: 3
~~~

In actual deployments, tokens must be retrieved from environment variables or a secret manager through Backstage's configuration mechanism. The token strings above are illustrative placeholder names, not real credentials.

### 9.1. Configuring multiple instances

A single provider class can serve multiple sources:

- production: production HR Directory.
- staging: staging HR Directory.
- subsidiary-a: directory of a subsidiary company.
- subsidiary-b: directory of another organization.

Each instance needs its own ID, target, schedule, and provider name. Entity references across instances need namespaces or a naming strategy to prevent collisions.

### 9.2. Schedule and timeout

| Setting | Meaning |
| --- | --- |
| frequency | Interval between sync runs |
| timeout | Maximum duration for a single run |
| initialDelay | Wait time before the first run if supported by the schedule parser |
| target | Data source API endpoint |
| token | Credential for reading the API if required |

The current template defaults to a 30-minute schedule and 3-minute timeout if no schedule is declared. Benchmark the actual API and set a timeout larger than normal sync time yet still bounded.

### 9.3. Temporarily disabling a provider

A provider can be disabled via catalog.providerOptions by provider name:

~~~yaml
catalog:
  providerOptions:
    org-directory:production:
      disabled: true
~~~

In YAML, you can quote the provider key to avoid parsers misinterpreting the colon:

~~~yaml
catalog:
  providerOptions:
    "org-directory:production":
      disabled: true
~~~

The key name must match getProviderName exactly. Disabling a provider is not a mechanism for deleting source data; verify orphan provider behavior and entity retention policies before deploying.

## 10. Full Mutation vs. Delta Mutation

EntityProviderConnection.applyMutation accepts two mutation types.

### 10.1. Full mutation

A full mutation replaces all entities in the provider's bucket with a new snapshot:

~~~ts
await connection.applyMutation({
  type: 'full',
  entities: entities,
});
~~~

Catalog computes the internal delta between the previous snapshot and the new snapshot. This is straightforward when the source can provide complete data.

Pros:

- Recovers state after Backstage downtime.
- Does not require storing a long-lived event cursor.
- Entities removed from the source are purged from the bucket after a successful snapshot.
- Sync logic is easy to test.

Cons:

- Must read the entire source.
- Needs to hold the snapshot in memory when using a standard provider.
- A large sync can generate a high volume of processing work.

### 10.2. Delta mutation

A delta mutation only adds/updates or removes specific entities:

~~~ts
await connection.applyMutation({
  type: 'delta',
  added: [
    {
      entity: updatedUser,
      locationKey: this.getProviderName(),
    },
  ],
  removed: [
    {
      entityRef: 'user:default/e-1042',
      locationKey: this.getProviderName(),
    },
  ],
});
~~~

Use delta when the source emits explicit events such as user-created, user-updated, department-deleted, or repository-registered.

### 10.3. Comparing the two approaches

| Criterion | Full | Delta |
| --- | --- | --- |
| Input data | Complete snapshot | Specific events or changes |
| Deletion handling | Entities absent from snapshot | Explicitly submitted in removed |
| Downtime recovery | Easier when a fresh snapshot can be read | Requires event replay or reconciliation |
| Memory | May need to hold the full entity set | Lower |
| Suitable for | Small/medium HR/CMDB, snapshot APIs | Webhooks/event streams |
| Risk | Incomplete snapshot can accidentally delete many entities | Missed or out-of-order events cause data drift |

### 10.4. Event-driven providers require idempotency

If using webhooks:

- Verify webhook signatures.
- Verify the sender and tenant.
- Use event IDs to prevent duplicate processing.
- Check version/sequence numbers to prevent stale events from overwriting newer ones.
- Use stable entity references.
- Handle retries and out-of-order events.
- Run periodic reconciliation if the source permits.

Do not assume Backstage automatically replays webhooks missed while the backend was offline. The provider must have a recovery strategy from an event log or source snapshot.

## 11. locationKey and Entity Conflicts

locationKey is an opaque string attached to a DeferredEntity. It tells Catalog which provider instance an entity came from and prevents other sources from overwriting entities they do not own.

Example:

~~~ts
const locationKey = this.getProviderName();

const deferredEntity = {
  entity: userEntity,
  locationKey,
};
~~~

Guidelines:

- Use a locationKey that is stable across sync runs.
- Do not generate a new random key on every run.
- Include the provider instance if multiple environments exist.
- Do not share the same key across unrelated sources.
- Do not let two providers emit the same entity reference without an explicit ownership design.

An entity reference is defined by kind, namespace, and name. If two sources both create user:default/e-1042, Catalog must resolve the conflict. locationKey helps enforce source ownership, but does not replace designing a clear source of truth.

### 11.1. Entity ownership and source of truth

A useful convention:

| Entity kind | Authoritative source | Provider/ingestion |
| --- | --- | --- |
| User, Group | HR/Identity Directory | org-directory provider |
| Component | Repository or service registry | GitHub/SCM discovery or descriptor |
| API | Repository holding the contract | Catalog descriptor |
| Resource | CMDB/cloud inventory | CMDB provider |
| System, Domain | Architecture registry or platform governance | Provider or descriptor with clear owner |

Do not let two systems manage the same entity without a defined merge/ownership mechanism. When data needs to be combined, designate one authoritative source and use a processor to enrich from secondary sources.

## 12. Validation, Security, and Data Permissions

An Entity Provider is generally trusted because it runs as backend code and can submit entities directly into the Catalog. Therefore, the provider must validate inputs and control data scope within its implementation.

### 12.1. Emit only permitted kinds

If the HR provider is responsible only for Users and Groups, hardcode mapping to those two kinds. Do not take an arbitrary kind field from an API and pass it straight into Catalog.

Do not rely on catalog.rules as the sole filtering layer for providers that emit entities directly. Catalog configuration rules have specific contexts, particularly for entities read via Location. A provider must have its own allowlist and validation for the data it emits.

### 12.2. Backend credentials

- Use read-only tokens.
- Store tokens in a secret manager or environment config.
- Never log Authorization headers.
- Never place tokens into annotations or metadata.
- Never log responses containing sensitive HR data.
- Restrict hosts and endpoints via controlled configuration.
- Use TLS and verify certificates.
- Configure bounded timeouts and retries.
- Rotate tokens according to organizational policy.

### 12.3. Data minimization

Catalog is searchable by many developers. Do not import every field from HR or a CMDB into an entity simply because the API exposes it.

Maintain a list of allowed fields to sync and their intended purpose. Sensitive data not needed for developer discovery should remain in the source system behind proper access controls.

### 12.4. Catalog rules and provider filters

Catalog rules configure which kinds are allowed to be ingested from a Location. A custom provider must enforce the kinds it emits and validate them before calling applyMutation.

If a provider emits Location entities for descriptor discovery, verify the rules applying to Locations and permitted sources. If a provider directly emits User/Group entities, do not treat the Location allowlist as a substitute for provider-side filtering.

### 12.5. Catalog access does not replace HR permissions

If User/Group entities contain emails, avatars, or internal metadata, explicitly determine who is allowed to view the Catalog. Do not assume all HR data can be exposed to all developers just because Backstage has a User page.

## 13. Large Data Sources and Incremental Providers

Standard providers work well for moderate snapshots that fit into memory. If a source has hundreds of thousands of entities or an API only supports page-by-page reading, evaluate an incremental entity provider.

Backstage provides the package:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-incremental-ingestion
~~~

Backend registration:

~~~ts
backend.add(
  import('@backstage/plugin-catalog-backend-module-incremental-ingestion'),
);
~~~

An incremental provider has its own interface with three methods:

- getProviderName(): stable identifier.
- around(burst): sets up and tears down the client/context for a burst.
- next(context, cursor): reads the next page and returns a cursor.

### 13.1. Burst and mark-and-sweep mechanism

Incremental ingestion breaks a large sync into multiple short bursts:

1. Read one or more pages during a burst.
2. Mark entities encountered during the cycle.
3. Commit entities using delta mutations.
4. Pause briefly so Catalog processing can catch up.
5. Continue with the next cursor.
6. When pages are exhausted, remove stale entities not marked in the cycle.
7. Pause for the rest interval before the next cycle.

This keeps memory steady and reduces pressure on the processing queue.

### 13.2. When to use an incremental provider?

| Source characteristic | Standard provider | Incremental provider |
| --- | --- | --- |
| Hundreds/thousands of entities | Suitable | Likely unnecessary complexity |
| Hundreds of thousands of entities | Can exhaust memory | Better suited |
| Paginated API | Can aggregate all pages if small enough | Reads page by page |
| Needs backoff control | Implemented manually | Built-in configuration options |
| Source loses events | Full snapshot can reconcile | Mark-and-sweep supports reconciliation |
| Needs continuous ingestion with steady pressure | Must design manually | Built-in burst interval |

### 13.3. Key requirements

An incremental provider requires:

- JSON-serializable cursors.
- Stateless API clients, as each iteration may run on a different replica.
- Sufficient Postgres capacity to store ingestion state and marks.
- Backoff aligned with API rate limits.
- rejectRemovalsAbovePercentage to guard against deleting too many entities in one cycle.
- rejectEmptySourceCollections to prevent an empty response from wiping the entire source.

Do not switch to incremental ingestion merely because an API is paginated. If the entity count is modest and full snapshots run reliably, a standard provider is simpler to operate.

## 14. Testing the Provider

The CLI scaffold generates a test file. Extract mapping into a pure function like mapDirectorySnapshot so you can test entity output without booting the entire backend.

### 14.1. Testing the mapping

~~~ts
import { ANNOTATION_LOCATION } from '@backstage/catalog-model';
import { mapDirectorySnapshot } from './mapDirectorySnapshot';

describe('mapDirectorySnapshot', () => {
  it('maps departments and members to Group and User entities', () => {
    const result = mapDirectorySnapshot(
      {
        complete: true,
        departments: [
          {
            code: 'PAYMENTS',
            displayName: 'Payments Engineering',
            members: [
              {
                employeeId: 'E-1042',
                displayName: 'Alex Chen',
                email: 'alex.chen@example.com',
              },
            ],
          },
        ],
      },
      'https://directory.example.internal/v1/organization',
      'org-directory:production',
    );

    const group = result.find(item => item.entity.kind === 'Group');
    const user = result.find(item => item.entity.kind === 'User');

    expect(group?.entity.metadata.name).toBe('payments');
    expect(user?.entity.metadata.name).toBe('e-1042');
    expect(user?.entity.metadata.annotations?.[ANNOTATION_LOCATION]).toBe(
      'hr-directory:https://directory.example.internal/v1/organization',
    );
    expect(user?.locationKey).toBe('org-directory:production');
  });
});
~~~

### 14.2. Cases to test

| Case | Expected outcome |
| --- | --- |
| Valid snapshot | Produces expected Group and User entities |
| One User in multiple Groups | One User entity with multiple memberOf entries |
| Duplicate employee ID with differing profile | Provider throws mapping error |
| Duplicate department code | Provider throws duplicate group error |
| Unnormalizable ID | Provider rejects entity |
| Missing displayName | Provider throws data error |
| Snapshot complete=false | Mutation is not sent |
| API returns 401/403 | Authentication error recorded |
| API returns 429/5xx | Incomplete snapshot not sent; retried on appropriate run |
| API returns unexpected empty snapshot | Bucket protected from accidental deletion |
| User removed from HR | User removed after successful full snapshot |
| User moves Group | Membership updated |
| Department changes display name | Group name stays stable, title/profile updates |
| Provider instance ID changed | Provider identity change caught before deployment |

### 14.3. Testing applyMutation

Use a mock EntityProviderConnection to verify:

- connect registers the scheduled task.
- Task queries the configured target.
- applyMutation receives type full after a valid snapshot.
- applyMutation is not called on API errors or incomplete snapshots.
- locationKey is attached to every entity.
- Delta mutations include the proper removed entity reference on deletion events.

Do not only test that the API returns 200. Verify entity references, owners, memberOf, annotations, and deletion behavior.

## 15. Operations and Error Handling

### 15.1. Logging

Log operationally useful details:

- Provider name and instance ID.
- Start/end timestamps.
- Configured target.
- Number of pages and entities read.
- Counts of added, updated, or removed Users/Groups if tracked.
- API latency and HTTP errors.
- Whether the snapshot was complete.

Never log tokens, bulk emails, full HR payloads, or sensitive data.

### 15.2. Monitoring

Track these metrics:

| Metric | Meaning |
| --- | --- |
| Last successful sync | Most recent successful sync run |
| Sync duration | Time spent reading and mapping data |
| Entity count | Number of Users/Groups supplied |
| Failed sync count | Number of failed API or mapping runs |
| Snapshot completeness | Whether the source returned complete data |
| Processing errors | Errors after entity ingestion |
| Orphan provider entities | Leftover entities when a provider is renamed or stopped |
| API rate limit | Risk of being throttled by the source |

If possible, record the timestamp of the last sync so the Platform team can distinguish stale Catalog data from the source's current state.

### 15.3. Distinguishing ingestion errors from processing errors

A provider may submit an entity successfully, yet the entity still does not appear in the Catalog UI because of a processing or stitching error.

Check in order:

1. Did the provider run?
2. Did the source API return complete data?
3. Was applyMutation called?
4. Do entities have valid apiVersion, kind, and metadata.name?
5. Are both managed-by annotations present?
6. Are there policy/schema errors in processing logs?
7. Do relations point to existing entity references?
8. Does the Catalog API return the final entity?

### 15.4. Handling API errors

- Check response.ok and status code.
- Set timeouts.
- Perform bounded retries on 429/5xx.
- Respect Retry-After if supplied by the API.
- Never retry indefinitely.
- Never turn an error into an empty snapshot.
- Never submit a partial snapshot via a full mutation.
- Log errors with context but without secrets.

If a provider catches errors inside its scheduled task, subsequent runs can still execute on schedule. Alert when consecutive failures exceed a threshold so stale data does not go unnoticed.

## 16. Lifecycle Management and Orphan Data

An Entity Provider manages an entity bucket keyed by its provider name. When a provider submits a mutation removing an entity, Catalog removes the entity and derived auxiliary data.

When a provider is no longer configured, Catalog can automatically remove entities supplied by that provider by default. You can retain them with:

~~~yaml
catalog:
  orphanProviderStrategy: keep
~~~

If you intend to retain entities after decommissioning a provider, clearly determine:

- Who will continue managing those entities?
- Do entities need to move to YAML descriptors or another provider?
- Should old source annotations be preserved?
- Should entities be archived rather than deleted?
- Who is responsible for handling stale entities?

Never change getProviderName merely to update a display name. If a provider identity must change, establish a migration plan to transfer data ownership and avoid accidental entity deletion.

## 17. Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Provider does not run | Module not registered or invalid schedule | Check backend index, module, and scheduler logs |
| Users/Groups missing | Missing managed-by annotations or mapping error | Inspect DeferredEntity output |
| Entities appear without relations | Entity reference has wrong namespace/name | Check spec.memberOf and spec.members |
| Component owner fails to resolve | Group not synced yet or wrong owner ref | Check Group entity and owner reference |
| Bulk entity deletion | Incomplete full snapshot or empty response | Check complete flag and empty snapshot guard |
| Duplicate entities | Unstable source ID or normalization collision | Use immutable IDs and check duplicate refs |
| Provider treated as a new source | getProviderName changed | Restore provider name or run data migration |
| Entities from another provider overwritten | Misconfigured locationKey/ownership | Check provider identity and locationKey |
| API returns 401/403 | Invalid token or missing scope | Check secret and read-only permissions |
| API returns 429 | Sync frequency too high | Reduce frequency, back off, and honor Retry-After |
| Provider timeouts | Large source or slow endpoint | Paginate, adjust timeout, or use incremental provider |
| Stale Catalog data | Scheduled task failing repeatedly | Monitor last successful sync and configure alerts |
| Provider creates Users missing email | API omits email or mapping drops it | Check source contract and data policy |
| Group has incorrect members | Source returns duplicate memberships or mapping bug | Validate membership and stable IDs |
| Processing fails despite successful ingestion | Invalid entity schema/policy | Check Catalog processing errors |
| Removing provider wipes entities | Default orphanProviderStrategy is remove | Restore provider or set keep per retention plan |

### 17.1. Provider does not appear after registering module

Verify:

- Catalog backend is installed.
- Module has pluginId catalog.
- moduleId is unique.
- catalogProcessingExtensionPoint is properly injected.
- processing.addEntityProvider is called.
- Provider name is unique.
- Config parser discovers at least one instance.

### 17.2. Entities do not appear despite API success

Inspect the mapper output before calling applyMutation. Verify kind, apiVersion, metadata.name, namespace, and both managed-by annotations. Then check processing errors and entity references.

### 17.3. A single run deletes too many entities

If the provider uses full mutations, compare the entity count against the most recent successful run. If the count drops sharply, reject the snapshot or require confirmation before committing. Some sources can temporarily return partial data while still returning HTTP 200.

### 17.4. Provider entities orphaned after rename

Check getProviderName before and after deployment. If the name changed, Catalog may treat it as a new provider and handle old data according to orphanProviderStrategy. Restore the old name or execute a planned migration.

## 18. Hands-on Exercise for DEVOPS_BACKSTAGE

Platform Engineering wants to use HR Directory as the authoritative source for Users and Groups.

Implement the provider in a staging environment:

1. Scaffold the module with yarn new --select catalog-provider-module.
2. Declare API response types for departments and members.
3. Use employeeId as the stable User identifier.
4. Use department code as the Group identifier.
5. Construct UserEntity and GroupEntity objects.
6. Construct memberOf and members relations.
7. Attach ANNOTATION_LOCATION and ANNOTATION_ORIGIN_LOCATION.
8. Generate a stable locationKey per provider instance.
9. Implement EntityProvider and the scheduled task.
10. Register via catalogProcessingExtensionPoint.
11. Configure production/staging instances and separate secrets.
12. Run a full snapshot and inspect the entities in Catalog.
13. Move an employee to a different team and verify the relation updates.
14. Delete an employee in the staging source and verify the entity is removed after a successful sync.
15. Test a response with complete=false and verify the provider does not send a full mutation.
16. Test duplicate IDs, missing displayName, API 401/429/500, and empty snapshots.
17. Test disabling the provider with catalog.providerOptions.
18. Evaluate orphanProviderStrategy before removing the module.

**Reference checkpoints:**

- EntityProvider implements getProviderName and connect.
- EntityProviderConnection.applyMutation accepts full or delta.
- getProviderName is unique and stable.
- Each DeferredEntity requires both managed-by annotations.
- locationKey helps Catalog identify the entity source.
- User/Group relations require entity references with accurate namespaces.
- Standard providers suit small and medium snapshots.
- Incremental providers suit very large, paginated sources.
- Never submit a full mutation for an incomplete snapshot.
- Never import unnecessary sensitive HR data into Catalog.

## 19. Production Checklist

- [ ] Data source and source-of-truth owner have been identified.
- [ ] Sync only entity kinds owned by the provider.
- [ ] Entity references use stable IDs.
- [ ] Name normalization produces no collisions.
- [ ] User/Group ownership and membership are mapped accurately.
- [ ] Entities have valid apiVersion, kind, and metadata.name.
- [ ] ANNOTATION_LOCATION and ANNOTATION_ORIGIN_LOCATION are present.
- [ ] getProviderName is unique and stable.
- [ ] locationKey is stable per provider instance.
- [ ] Full mutations run only on complete snapshots.
- [ ] Guards exist for empty snapshots or sudden count drops.
- [ ] Delta events enforce idempotency and handle out-of-order delivery.
- [ ] Pagination and memory usage have been evaluated.
- [ ] Incremental provider considered for large sources.
- [ ] Credentials carry minimal read-only permissions.
- [ ] Tokens are stored in a secret manager/environment.
- [ ] Sensitive data is never logged.
- [ ] Schedule and timeout have been benchmarked.
- [ ] Tests cover mapping, API errors, duplicates, and deletions.
- [ ] Monitoring tracks last successful sync and entity counts.
- [ ] Alerts trigger on consecutive provider failures.
- [ ] orphanProviderStrategy and retention policy are defined.
- [ ] Staging validation completed before production.

## 20. Key Takeaways

- An Entity Provider ingests raw entities from an authoritative system into the Software Catalog.
- Providers differ from processors: providers ingest data; processors process entities within the Catalog loop.
- Use a provider when syncing APIs/CMDBs/HR on a schedule or via events.
- Backstage CLI provides the catalog-provider-module template.
- EntityProvider implements getProviderName and connect.
- EntityProviderConnection.applyMutation supports full and delta.
- getProviderName must be unique and stable.
- DeferredEntity contains entity and locationKey.
- Entities need managed-by-location and managed-by-origin-location annotations.
- Full mutations suit complete snapshots; delta suits discrete events.
- Never send a partial snapshot with a full mutation.
- Use an incremental provider when the source is very large and needs page/burst ingestion.
- Stable entity references prevent broken owner/member relations.
- Do not sync unnecessary personal data.
- Monitor errors, freshness, entity counts, and orphan provider records.

## References

1. [Backstage — Custom Entity Providers](https://backstage.io/docs/features/software-catalog/external-integrations/entity-providers/) — module scaffolding, EntityProvider, scheduler, full/delta mutations, locationKey, and User provider example.
2. [Backstage — External Integrations](https://backstage.io/docs/features/software-catalog/external-integrations/) — choosing between Entity Providers, custom processors, and incremental providers.
3. [Backstage — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/) — ingestion, processing, stitching, provider identity, and lifecycle.
4. [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/) — providerOptions, catalog rules, orphanProviderStrategy, and processing interval.
5. [Backstage — Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/) — managed-by-location and managed-by-origin-location.
6. [Backstage — EntityProvider API](https://backstage.io/api/stable/interfaces/_backstage_plugin-catalog-node.index.EntityProvider.html) — getProviderName and connect interface.
7. [Backstage — EntityProviderConnection API](https://backstage.io/api/stable/interfaces/_backstage_plugin-catalog-node.index.EntityProviderConnection.html) — applyMutation and refresh.
8. [Backstage — DeferredEntity API](https://backstage.io/api/next/types/_backstage_plugin-catalog-node.index.DeferredEntity.html) — entity and locationKey.
9. [Backstage — Incremental Entity Providers](https://backstage.io/docs/features/software-catalog/external-integrations/incremental-entity-providers/) — burst ingestion, mark-and-sweep, cursors, retries, and backoff.
10. [Backstage — Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/) — createBackendModule, extension points, and module registration.
11. [Backstage — Backend Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/) — how modules extend plugins via extension points.
