# Using Ownership Relations to Display Accountability

## 1. Lesson Objectives

A developer portal is only useful when users know **what software exists and who is responsible for it**. When a service experiences an incident, has an API change, or needs deployment approval, engineers must be able to find the right team quickly without searching across multiple repositories, staff rosters, or chat channels.

In Backstage, the Software Catalog describes accountability using ownership metadata. An entity such as a Component, API, Resource, or System can declare a `spec.owner` field pointing to a User or Group. The Catalog processes this reference into an `ownedBy` relation; from the owner entity, users can discover the entities owned by that person or team via the `ownerOf` relation.

This lesson belongs to the **Organizations and Identities** chapter of the **DEVOPS_BACKSTAGE** module. It focuses on using ownership relations to display accountability in the Catalog, filtering software by owner, and connecting metadata with organizational identity. After this lesson, you will be able to:

- Explain the role of `spec.owner` in the Catalog model.
- Distinguish User entities, Group entities, and Component owners.
- Declare ownership using entity references with the proper kind, namespace, and name.
- Read `ownedBy` and `ownerOf` relations from both sides.
- Display the owner on entity pages and find components managed by a team.
- Use ownership in Software Templates to generate consistent metadata.
- Distinguish ownership accountability in the Catalog from access and execution permissions.

## 2. Why Display Ownership Accountability?

### 2.1. Common Questions

When an organization has hundreds of services, developers frequently need answers to:

- Which team develops and operates the `payments-api` service?
- Who needs to be notified when an API changes?
- Which Components does the Payments team currently own?
- Who owns a database Resource to coordinate maintenance?
- Which services lack a clear owner?
- Can a template creating a new service require users to pick the right owner right from the start?

If ownership metadata is declared and maintained, the Catalog can display answers on the entity page, provide links to Group/User pages, and support filtering by owner. This reduces the time spent tracking down contacts and establishes clear accountability for onboarding and incident response.

### 2.2. Ownership Is Discoverable Metadata

Ownership in the Catalog indicates **the unit or individual accountable for an entity**. It is governance information attached to software, not an access-granting record.

Examples:

| Entity | Appropriate Owner | Reason |
| --- | --- | --- |
| Component `payments-api` | Group `payments` | Team maintaining the service long-term |
| API `payments-api` | Group `payments` | Team managing the API contract and changes |
| Resource `payments-db` | Group `payments-platform` or DBA team | Unit accountable for the resource |
| Individual's experimental tool | Specific User | Accountability genuinely belongs to one person |
| System `checkout` | Group `checkout` | Team coordinating the overall system |

For production services, a Group is usually a more durable owner than a specific User because personnel can change. A User owner remains useful when an asset is genuinely managed by one individual, such as a prototype or personal utility.

### 2.3. Value in a Developer Portal

```mermaid
flowchart LR
    C["Catalog Component<br/>payments-api"]
    O["Owner: Group payments"]
    G["Group Page<br/>Payments Team"]
    L["List of entities<br/>owned by the Group"]
    A["Related API / Resource / System"]
    C -->|"ownedBy"| O
    O --> G
    G -->|"ownerOf"| L
    C --> A
```

From a Component page, users can locate the owner. From a Group page, users can discover all entities the team is responsible for. Combined with System, API, and Resource relations, owner information creates a clear path from a service to its point of contact and related components.

## 3. User, Group, and Owner Model

### 3.1. User Entity

A User represents a person in the organization. Its descriptor can contain display name, email, avatar, and Groups the person is a member of.

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: linh
  description: Payments service developer
spec:
  profile:
    displayName: Linh Nguyen
    email: linh@example.com
  memberOf:
    - payments
```

In the example, the User has entity reference:

```text
user:default/linh
```

`memberOf` declares the Groups the User belongs to. The corresponding Group must also be ingested so the Catalog can process the membership relation. Profile fields help the UI display point-of-contact details; only include personal data the organization permits publishing in the portal.

### 3.2. Group Entity

A Group represents a group, team, or unit within the organization. Example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
  description: Payments service development and operations team
spec:
  type: team
  profile:
    displayName: Payments Team
    email: payments@example.com
  parent: engineering
  children: []
  members:
    - linh
```

The Group's entity reference is:

```text
group:default/payments
```

A Group can contain Users and child Groups. `parent`, `children`, and `members` help describe organizational structure. This example uses short references within the same default namespace; when a model spans multiple namespaces, use full references to avoid ambiguity.

### 3.3. Owner on Software Entities

The `spec.owner` field references the responsible User or Group. Example Component:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: Payment processing API
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
```

In the example, the owner is Group `payments`. The entity reference `group:default/payments` must point to a Group entity recognized by the Catalog. If the Group has not been ingested or the reference is wrong, the UI may fail to navigate to the owner page and the relation will not resolve as expected.

`spec.owner` is not a free-form display name string. Use an entity reference with an explicit kind and namespace so the Catalog knows which User or Group is the owner.

### 3.4. Group Ownership vs. User Ownership

| Criterion | Group Owner | User Owner |
| --- | --- | --- |
| Long-term accountability | Suitable for production services and assets | May break when individuals transfer teams or leave |
| Work coordination | Represents the entire team | Points to a single individual contact |
| On-call and operations | Usually tied to an on-call team | Suitable when responsibility is truly individual |
| Personnel changes | Update Group members | May require changing owner on many entities |
| Recommendation | Default choice for team-managed software | Use only when there is a clear reason |

Do not pick an owner merely because the repository creator was the first person to appear in the system. The owner must reflect the team or individual with actual lifecycle accountability for the entity.

## 4. Ownership Relations in the Catalog Graph

### 4.1. `ownedBy` and `ownerOf`

When a Component declares:

```yaml
spec:
  owner: group:default/payments
```

The Catalog can represent the relation:

```text
component:default/payments-api
    -- ownedBy -->
group:default/payments
```

From the Group's perspective, the reciprocal relation is:

```text
group:default/payments
    -- ownerOf -->
component:default/payments-api
```

These two relations are two perspectives of the same ownership relationship:

| Viewed Entity | Relation | Target |
| --- | --- | --- |
| Component `payments-api` | `ownedBy` | Group `payments` |
| Group `payments` | `ownerOf` | Component `payments-api` |

Normally, the author only needs to set `spec.owner` on the source entity. The Catalog processes it and builds the corresponding relations; do not add a custom `ownerOf` field to a Group to simulate the reverse direction.

### 4.2. Ownership Alongside Other Relations

An entity can simultaneously have an owner, belong to a System, provide an API, and depend on a Resource:

```mermaid
flowchart TB
    G["Group: payments"]
    S["System: checkout"]
    C["Component: payments-api"]
    A["API: payments-api"]
    R["Resource: payments-db"]

    C -->|"ownedBy"| G
    C -->|"partOf"| S
    C -->|"providesApi"| A
    C -->|"dependsOn"| R
```

These relations answer different questions:

- `ownedBy`: who is accountable?
- `partOf`: which System does the Component belong to?
- `providesApi`: which API does the Component provide?
- `dependsOn`: which Resource or entity does the Component depend on?

Do not use the `partOf` relation as a substitute for ownership. A Component can be part of a System while the Component's owner and the System's owner are different.

### 4.3. Conditions for Ownership Relations to Resolve

For ownership to work properly:

1. The source entity has a valid `spec.owner`.
2. The reference has the correct kind, namespace, and name.
3. The target User/Group entity has been ingested into the Catalog.
4. The User/Group data source syncs and processes successfully.
5. The source entity is refreshed after metadata changes.

If the target Group or User is missing, a reference will not automatically create the entity. Check both descriptors and the Catalog API before concluding an issue is a UI bug.

## 5. Displaying the Owner in the Catalog UI

### 5.1. Component Details Page

When an entity has a valid owner, the Catalog details page can display the Owner field alongside metadata like description, lifecycle, Component type, tags, and links. In common Catalog UI configurations, this information typically resides in the About/Overview area.

Users can:

1. Open the **Catalog**.
2. Search for Component `payments-api`.
3. Open the entity details page.
4. Observe the **Owner** field.
5. Click the owner link to open the Group `payments` page.
6. From the Group page, view entities owned by the Group if the entity page and corresponding relation cards are configured.

Exact card placement, names, and layout depend on the frontend version and the app's entity page configuration. If the portal uses custom entity pages, the development team must ensure the About/ownership section remains included in the layout.

### 5.2. Display on the Group Page

The Group page helps users understand who the team is and which software they are responsible for. A Group page can present:

- Display name and group description.
- Organization-approved contact email or links.
- Member list.
- Parent/child Groups.
- List of entities with the `ownerOf` relation.
- Links to related Systems, Components, APIs, or Resources.

When a team owns many Components, the Group page serves as the entry point to inspect the team's scope of responsibility. If an entity is missing from the list, check the `ownerOf` relation from the Group and `ownedBy` from the Component.

### 5.3. Customizing Entity Pages

Backstage lets apps compose cards and tabs for entity pages. In the traditional Catalog frontend plugin, an About card can be placed in Overview to show general metadata including Owner. Illustrative example in entity page configuration:

```tsx
import { EntityAboutCard } from '@backstage/plugin-catalog';
import Grid from '@material-ui/core/Grid';

const overviewContent = (
  <Grid container spacing={3} alignItems="stretch">
    <Grid item xs={12} md={6}>
      <EntityAboutCard variant="gridItem" />
    </Grid>
  </Grid>
);
```

This illustrates page organization using the corresponding frontend plugin API; imports, route composition, and extension APIs can differ across frontend system generations. If the project uses the new frontend system, attach the equivalent extension/card for your version. The UI goal is to display the owner from entity metadata and let users navigate to the owner entity.

Do not hard-code team names like `Payments Team` in React components. Reading the owner from the Catalog entity keeps displayed information consistent when ownership changes.

## 6. Searching and Filtering Software by Owner

### 6.1. Filtering in the Catalog UI

The Catalog page typically provides an owner filter allowing users to narrow down the Component list. Users can select Group `payments` to view entities under that team's responsibility.

Workflow:

1. Open Catalog.
2. Select the entity kind to view, e.g., Component.
3. Open the Owner filter.
4. Select Group `payments`.
5. Inspect the results list and open a Component to verify its owner.

Filter names and placement depend on the UI version and Catalog page configuration. What matters is that the filter relies on ingested ownership metadata rather than hard-coded team name strings.

### 6.2. Querying with the Catalog API

Entities can be filtered by the `spec.owner` field. Example:

```http
GET /api/catalog/entities?filter=kind=component&filter=spec.owner=group:default/payments
```

Example against a local backend:

```bash
curl -s "http://localhost:7007/api/catalog/entities?filter=kind=component&filter=spec.owner=group:default/payments"
```

The query returns entities matching the kind and owner filter. If you need to verify that ownership was processed into a relation by the Catalog, also check `relations` in the entity response; filtering by `spec.owner` and checking relations are complementary verification steps.

### 6.3. Querying a Group and Its Owned Entities

Fetch a Group by identifier:

```bash
curl -s http://localhost:7007/api/catalog/entities/by-name/group/default/payments
```

In the response, inspect `relations` to verify whether `ownerOf` relations point to the expected Components. Then fetch a specific Component and confirm its `ownedBy` relation points back to the Group.

Simplified relation structure example:

```json
{
  "type": "ownerOf",
  "targetRef": "component:default/payments-api"
}
```

This response is illustrative; actual entity counts and relations depend on ingested metadata.

## 7. Connecting Ownership to User Identity

### 7.1. Catalog User vs. Signed-In User

Distinguish two concepts:

- **User entity:** metadata record in the Software Catalog, e.g., `user:default/linh`.
- **Signed-in identity:** identity determined by Backstage from the authentication provider and resolver.

Both concepts must be mapped properly so the portal knows which User entity corresponds to the current user and which Groups they belong to. If the User in the Catalog has a different name from the entity reference returned by the sign-in resolver, features depending on ownership/identity may not work as expected.

### 7.2. Linking Users to Groups

A Group can declare its members:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
spec:
  type: team
  children: []
  members:
    - user:default/linh
```

Or a User can declare the groups they belong to:

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: linh
spec:
  profile:
    displayName: Linh Nguyen
  memberOf:
    - payments
```

Choose a single authoritative data source and configure appropriate providers/processors to avoid conflicting declarations across multiple places. Groups/Users from an organizational system or identity provider should normally be synced into the Catalog rather than updated manually in individual repositories.

### 7.3. Ownership and Access Permissions

`spec.owner` does not automatically grant read, write, deploy, or sensitive-data access permissions. It is accountability metadata. Backstage authentication establishes identity; the permission framework/policies and permissions in target systems decide what a user is allowed to do.

For example:

- Group `payments` owns `payments-api`.
- Group members can be linked to User entities in the Catalog.
- A member is not implicitly granted production permissions just for belonging to the Group.
- Permissions to run templates, view secrets, or deploy must still be enforced by backend permission policies and CI/CD/cloud tools.

Do not use `members` lists or `spec.owner` as a substitute authorization mechanism. Configure dedicated permissions for sensitive actions.

## 8. Using Software Templates to Capture the Right Owner from the Start

A common reason the Catalog lacks owners is that repository-creation templates do not require users to pick a responsible team. Software Templates can require an owner when scaffolding a Component.

Example Scaffolder template fragment:

```yaml
parameters:
  - title: Service information
    required:
      - name
      - owner
    properties:
      name:
        title: Service name
        type: string
      owner:
        title: Owning team
        type: string
        ui:field: OwnerPicker
        ui:options:
          allowedKinds:
            - Group
```

`OwnerPicker` lets users pick an owner from the Catalog instead of typing a string manually. In the full template, this parameter is passed into the generated descriptor:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ parameters.name }}
spec:
  type: service
  lifecycle: experimental
  owner: ${{ parameters.owner }}
```

This example only illustrates the schema and descriptor portions; a real template must declare full `apiVersion`, `kind`, `metadata`, `spec`, steps to create the repository, and entity registration. After the Scaffolder creates the repository, the Catalog must ingest `catalog-info.yaml` for the Component to appear with the selected owner.

Benefits:

- Reduces typos in entity references.
- Ensures new services have an owner from day one.
- Standardizes how owners are specified across repositories.
- Supports onboarding by team and System.
- Establishes a foundation for ownership dashboards and operational workflows.

## 9. Maintaining Ownership Quality

### 9.1. Metadata Conventions

The organization should define easily verifiable conventions:

- Production Components must have an owner.
- Owners must reference a valid User or Group.
- Prefer Groups for team-managed services.
- Groups must have a display name and approved contact channel.
- Group members must be synced from an authoritative source.
- Owner changes must go through metadata review.
- Repositories or services changing teams must update `spec.owner`.
- Decommissioned entities must transfer or remove ownership per the decommissioning process.

### 9.2. Detecting Entities Missing an Owner

You can use the Catalog API to find Component entities missing an owner field, then assign remediation to the platform team or data-source owner. Example filtering Component entities:

```http
GET /api/catalog/entities?filter=kind=component
```

A client or audit job can iterate over the returned list, identify entities with an empty or missing `spec.owner`, and produce a report. Do not automatically assign all ownerless entities to a default Group, as that distorts accountability.

Additional checks to include:

- Does the owner reference have the right kind and namespace?
- Does the owner entity exist in the Catalog?
- If the owner is a Group, does it have contact info and members?
- Does an entity have an owner while the Group lacks the expected `ownerOf` relation?
- Has a repository changed teams while its metadata still lists the old owner?

### 9.3. Ownership Transfer Process

When a service moves from Group `payments` to Group `checkout`:

1. Confirm the new team accepts accountability.
2. Ensure Group `checkout` exists in the Catalog.
3. Update `spec.owner` in the authoritative metadata source.
4. Review and merge the change.
5. Wait for Catalog refresh/processing.
6. Verify the Component has `ownedBy` pointing to the new Group.
7. Verify the old Group no longer has `ownerOf` for that Component.
8. Update runbooks, on-call rotations, and external system permissions per organizational procedures.

The Catalog reflects ownership metadata after synchronization; authorization, CI/CD, and on-call systems may require separate update procedures.

## 10. Troubleshooting Ownership

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Owner blank on Component page | Missing `spec.owner` or entity not yet refreshed | Check descriptor and Catalog API |
| Owner displays but Group page cannot be opened | Group not ingested or wrong reference | Query `group:namespace/name` |
| Component does not appear when filtering by Group | Owner filter differs from actual metadata | Check `spec.owner` and namespace |
| Group does not list Component | `ownerOf` relation not yet processed or Group/source not updated | Check relations on both entities |
| User logs in but does not link to the right User entity | Resolver and Catalog User reference mismatch | Check sign-in resolver and entity reference |
| User does not appear in Group | Group/User membership metadata out of sync | Check `members`, `memberOf`, and provider |
| User assumes owner grants deploy rights | Confusing ownership with authorization | Check permission policies and CI/CD rights |
| Service changed teams but still shows old owner | Repository metadata not updated or Catalog not refreshed | Check authoritative source and last sync time |
| Template generates invalid owner | Manual text entry or `OwnerPicker` unrestricted | Check template parameters and `allowedKinds` |

Investigation should start from source metadata, then check User/Group entities, Catalog relations, API responses, and finally the UI. If the API returns the right owner but the UI does not show it, inspect the entity page configuration and frontend components.

## 11. Practice Lab: Displaying Payments Team Accountability

### Context

The platform team wants the Catalog page to clearly display who is responsible for payment services. Group `payments` manages Component `payments-api` and API `payments-api`; User `linh` is a member of the Group.

### Steps

1. Create or sync User entity `user:default/linh`.
2. Create or sync Group entity `group:default/payments` and add User `linh` as a member.
3. Create Component `payments-api` with `spec.owner: group:default/payments`.
4. Bring the descriptors into the Catalog via an appropriate location/provider.
5. Open the Component in the Catalog UI and confirm Owner displays as Payments Team.
6. Click the Owner link to open the Group page.
7. Verify the Group page shows team info, members, and owned entities.
8. Call the Catalog API for the Component; verify the `ownedBy` relation.
9. Call the Catalog API for the Group; verify the `ownerOf` relation.
10. Filter Components by owner Group `payments`.
11. Create a Software Template fragment with `OwnerPicker`, restricted to Group, generating `spec.owner`.
12. Change the owner to another Group via a review workflow, then verify the UI updates after refresh.

### Completion Criteria

- User and Group entities have valid entity references.
- Component has `spec.owner` pointing to the right Group.
- Component page clearly shows the owner and navigates to the Group.
- Group page lets users discover entities owned by the team.
- Catalog API returns `ownedBy` and `ownerOf` relations pointing to the right targets.
- Components can be filtered by owner.
- Template collects the owner from the Catalog and generates matching metadata.
- Learners distinguish ownership metadata from actual access permissions.

### Self-Check Questions

1. Why should production services normally have a Group owner?
2. What kind of value must `spec.owner` contain?
3. From which perspective do `ownedBy` and `ownerOf` differ?
4. Why must the owner Group exist in the Catalog?
5. How can you find Components managed by a Group?
6. Why does `spec.owner` not automatically grant deployment permission?
7. How does `OwnerPicker` improve metadata quality?

## 12. Principles for Displaying Accountability in Backstage

- Declare `spec.owner` on entities according to actual accountability.
- Prefer Groups for team-operated services and assets; use Users when accountability genuinely belongs to an individual.
- Sync Users/Groups from an authoritative identity source.
- Ensure owner references resolve and the Catalog builds proper relations.
- Display owners on entity pages, link to Groups/Users, and support filtering by owner.
- Use Software Templates to collect owners at repository initialization.
- Verify ownership on both the Component and Group via the Catalog API.
- Maintain metadata when changing teams or decommissioning services.
- Use authentication, permission policies, and target system permissions to control access; do not use ownership as a permission-granting mechanism.

## References

- [Backstage — Software Catalog System Model](https://backstage.io/docs/features/software-catalog/system-model/): entity model, Users, Groups, ownership, and relations.
- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/): declaring entities and the owner field.
- [Backstage — Catalog Concepts](https://backstage.io/docs/features/software-catalog/): how the Catalog processes and displays entities.
- [Backstage — Authentication](https://backstage.io/docs/auth/): authentication and linking user identities.
- [Backstage — Scaffolder](https://backstage.io/docs/features/software-templates/): scaffolding projects and collecting metadata via templates.
