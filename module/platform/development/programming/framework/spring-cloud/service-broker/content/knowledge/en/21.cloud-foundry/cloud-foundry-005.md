# Publishing Plans and Managing Access with `cf enable-service-access`

## Having a Service Plan in the Catalog Does Not Mean Every Org Can Use It

When integrating a service broker with Cloud Foundry, Cloud Controller fetches the catalog from the broker and stores the service offerings and service plans to display in the Marketplace. However, the presence of a plan in the catalog does not automatically mean every organization (org) is allowed to see or provision that plan.

With a **standard service broker**, Cloud Foundry creates service plans as private by default. Administrators must proactively grant access to the entire deployment or a specific set of orgs using `cf enable-service-access`. This mechanism enables operators to control which plans are offered to which customer groups—for example, allowing only the `payments` org to use a plan with advanced encryption or allowing only the `development` org to use a trial plan.

In the `SPRING_CLOUD_SERVICE_BROKER` module, the broker publishes its catalog according to the Open Service Broker API (OSB API) and Spring Cloud Open Service Broker. Cloud Foundry uses that catalog to know which services and plans exist; Cloud Controller manages plan visibility and usage permissions. These two layers work together yet have distinct responsibilities: changing the catalog modifies the service directory, whereas `cf enable-service-access` changes the scope of orgs permitted to use a plan.

## Standard Broker vs. Space-Scoped Broker

Cloud Foundry distinguishes two types of service brokers:

| Broker Type | Plan Publication Scope | Visibility Management |
|---|---|---|
| Standard broker | Can offer plans to all orgs or restrict to specific orgs. | Admins manage service plan access separately via `cf enable-service-access` and `cf disable-service-access`. New plans default to private. |
| Space-scoped broker | Offers plans only to users in the space where the broker is registered. | Visibility is not managed separately via service access; users in that space can access the broker's plans. |

This lesson focuses on standard brokers and service plan access. For space-scoped brokers, access is bound to the space scope; do not mechanically apply the visibility-enabling procedure intended for standard brokers.

Registering the broker is a separate step. When a standard broker is registered, Cloud Controller calls the broker's catalog endpoint, authenticates, and saves the catalog. Only then does the admin grant permission to use plans. If a service or plan has not been published by the broker in its catalog, `cf enable-service-access` cannot create that service or plan on its own.

## Service Plan Access Has Three States

Cloud Foundry represents access permissions with three states:

| `access` Value | Meaning | Who Can Use the Plan? |
|---|---|---|
| `all` | Public plan. | Users in all orgs. |
| `limited` | Plan restricted by org. | Users belonging to the listed orgs. |
| `none` | Private plan. | No org has been granted access to use the plan. |

A new plan from a standard broker starts in state `none` until an admin grants access. Once an org has access to a plan, users in that org see the plan in `cf marketplace`; users with the Space Developer role in the corresponding space can provision a service instance from that plan.

Plan access does not replace application or service instance management permissions. Users still need the appropriate Cloud Foundry role in the space to create and manage instances. Conversely, having the Space Developer role does not allow them to provision a plan that is private or not granted to their org.

## Prerequisites for Using `cf enable-service-access`

Commands that manage service plan access in Cloud Foundry require logging in with **admin** privileges. A regular Space Developer or Org Manager cannot open a plan for an org with these commands.

Before enabling access, the admin must verify:

1. The service broker is registered in the right Cloud Foundry foundation.
2. Cloud Controller has successfully fetched the catalog and the target service offering/plan appears.
3. The service, broker, and plan names are identified accurately.
4. The target org exists and matches the intended distribution scope.
5. Commercial, quota, data, and operational policies permit that org to use the plan.

Log in and verify the target:

```bash
cf login -a https://api.example.cf.example
cf target
```

The commands below must run against the right foundation. When modifying access, Cloud Foundry requires admin rights; targeting an org/space for access management commands does not substitute for admin privileges.

## `cf enable-service-access` Syntax

Cloud Foundry CLI syntax:

```bash
cf enable-service-access SERVICE [-b BROKER] [-p PLAN] [-o ORG]
```

| Parameter | Meaning |
|---|---|
| `SERVICE` | Service offering name in the catalog. |
| `-b BROKER` | Specifies the broker providing the service when service names collide across multiple brokers. |
| `-p PLAN` | Specifies a single service plan to grant access to. |
| `-o ORG` | Specifies the org granted access. |

`-p` and `-o` control the access scope. Omitting both grants access for all plans of the service to all orgs. This is a broad-scope operation; admins must check carefully before running it.

### Enable All Plans for All Orgs

```bash
cf enable-service-access acme-postgresql
```

This command makes all plans of the `acme-postgresql` service available to all orgs in the foundation. The resulting access state is `all`.

### Enable One Plan for All Orgs

```bash
cf enable-service-access acme-postgresql -p standard
```

Only the `standard` plan is enabled for all orgs. Other plans of the service are not automatically enabled by this command.

### Enable All Plans for One Org

```bash
cf enable-service-access acme-postgresql -o payments
```

All plans of the service are granted to users in the `payments` org; other orgs do not automatically receive this access. The plan access state becomes `limited`.

### Enable One Plan for One Org

```bash
cf enable-service-access acme-postgresql -p enterprise -o payments
```

Only the `payments` org can use the `enterprise` plan. This is appropriate when distributing plans per contract or customer group.

### Handling Duplicate Service Names

If multiple brokers publish a service named `postgresql`, specify the broker:

```bash
cf enable-service-access postgresql -b acme-database-broker -p enterprise -o payments
```

The `-b` option helps Cloud Foundry pinpoint the exact service offering. If service names are unique, `-b` may be omitted. Be sure to use the exact broker name registered in the foundation.

## Checking Permissions with `cf service-access`

After making changes, admins should check the actual state rather than relying solely on the command's `OK` message.

Syntax:

```bash
cf service-access [-b BROKER] [-e SERVICE] [-o ORG]
```

Example viewing all service plan permissions:

```bash
cf service-access
```

Filter by broker:

```bash
cf service-access -b acme-database-broker
```

Filter by service:

```bash
cf service-access -e acme-postgresql
```

Filter plans that an org is permitted to use:

```bash
cf service-access -o payments
```

Output typically includes columns for broker, service, plan, access, and orgs. Illustrative example:

```text
broker                 service          plan        access    orgs
acme-database-broker   acme-postgresql  standard    all
acme-database-broker   acme-postgresql  enterprise  limited   payments
acme-database-broker   acme-postgresql  trial       none
```

Interpret the output as follows:

- `standard` has `access=all`: every org can see and use the plan.
- `enterprise` has `access=limited` and org `payments`: only users in that org are granted access.
- `trial` has `access=none`: the plan is not yet open to any org.

## Verifying from an Org User's Perspective

`cf service-access` shows the admin the overall policy. To confirm users actually see the plan, test with an account belonging to the target org.

```bash
cf login -a https://api.example.cf.example
cf target -o payments -s development
cf marketplace
```

The marketplace lists the services and plans available in the currently targeted org. You can compare with an unpermitted org to verify the restricted plan is not exposed outside its scope.

If you need to test provisioning capability, use a test service instance in a suitable environment:

```bash
cf create-service acme-postgresql enterprise test-db
cf service test-db
```

Provisioning creates real resources and can incur costs. Run this test only when you have a test environment, quota, and appropriate permissions; checking the Marketplace is usually sufficient to verify initial visibility.

## Revoking Access with `cf disable-service-access`

Admins can revoke access with the corresponding command:

```bash
cf disable-service-access SERVICE [-b BROKER] [-p PLAN] [-o ORG]
```

Example revoking one plan from one org:

```bash
cf disable-service-access acme-postgresql -p enterprise -o payments
```

Revoking all plans of a service from one org:

```bash
cf disable-service-access acme-postgresql -o payments
```

Revoking one plan from all orgs:

```bash
cf disable-service-access acme-postgresql -p enterprise
```

Revoking all plans of a service from all orgs:

```bash
cf disable-service-access acme-postgresql
```

Running without `-p` or `-o` has the broadest scope for the specified service. Before running in production, inspect `cf service-access` and confirm the blast radius.

### Limitation When Switching from Public to Limited

Cloud Foundry has an important limitation: you cannot selectively revoke a single org's access to a plan that is currently enabled for all orgs (`access=all`). To switch a plan from public to only certain orgs, you must:

1. Disable access for the plan across all orgs.
2. Re-enable access individually for each allowed org.
3. Verify the result with `cf service-access`.

Example switching the `enterprise` plan from public to only the `payments` and `finance` orgs:

```bash
cf disable-service-access acme-postgresql -p enterprise
cf enable-service-access acme-postgresql -p enterprise -o payments
cf enable-service-access acme-postgresql -p enterprise -o finance
cf service-access -e acme-postgresql
```

Perform this change during an agreed operational window because between the disable step and the re-enable steps, the plan is temporarily unavailable to all orgs. You cannot use a per-org `disable` command to exclude a single org from a public plan.

## What Does Service Access Affect?

Service access determines which orgs can see and provision plans in the Marketplace. It is a plan distribution policy in Cloud Controller, not an operation directly acting on provider resources.

| Action | Impact |
|---|---|
| `cf enable-service-access` | Enables visibility and provisioning of a plan within the granted scope. |
| `cf disable-service-access` | Prevents the corresponding org from continuing to use the plan per access policy. |
| Changing broker catalog | Adds, updates, or removes service/plan metadata published by the broker. |
| `cf delete-service-broker` | Removes the broker and its service/plan catalog from the Marketplace; may be blocked if service instances remain. |
| `cf delete-service` | Requests deprovisioning a specific service instance according to the OSB lifecycle. |

Disabling service access is not a deprovision operation. Do not use `cf disable-service-access` to delete databases or reclaim existing instances; managing provisioned resource lifecycles must still go through appropriate service instance operations. Similarly, deleting a broker is not the normal way to revoke plan access and can break management of remaining instances.

## Distinguishing Service Plan Access from Org/Space Permissions

Cloud Foundry enforces several distinct permission layers:

1. **Broker registration:** admin registers the broker so Cloud Controller calls the catalog and OSB endpoints.
2. **Service plan access:** admin uses `cf enable-service-access` to grant an org permission to use a plan.
3. **Org/space role:** user needs an appropriate role, such as Space Developer, to provision instances in a space.
4. **Instance/binding permissions:** permissions to operate on instances and bindings after resources are created.

A user may be a Space Developer yet fail to see a plan because the org has not been granted service access. Conversely, the org may have access, yet a user without the Space Developer role in the space still cannot provision instances there.

Service access also differs from service instance sharing. If you want to share an existing instance across spaces or orgs, use dedicated sharing capabilities and procedures; merely enabling service access for a plan does not share an existing instance.

## Role of Spring Cloud Open Service Broker

Spring Cloud Open Service Broker helps applications implement OSB endpoints such as catalog, provision, update, bind, and deprovision. In Cloud Foundry integration:

- The broker publishes service offerings and plans in its catalog.
- Cloud Controller registers the broker, fetches the catalog, and stores service/plan metadata.
- Cloud Foundry admins decide which plans are public, private, or limited by org.
- Users in authorized orgs see plans via `cf marketplace` and can provision if they hold the appropriate role.

A Spring application should not confuse `cf enable-service-access` with a broker endpoint. It is a Cloud Foundry CLI administrative command acting on access control managed by Cloud Controller. The broker can manage metadata and plan capabilities, but it cannot automatically grant org access in Cloud Foundry simply by returning an arbitrary field in the OSB catalog.

When adding a new plan to a standard broker's catalog, expect that plan to remain private until an admin enables access. When renaming a service or plan, confirm Cloud Controller has synchronized the catalog and use the exact name displayed in the CLI. If multiple brokers provide the same service name, always specify `-b` to avoid modifying the wrong offering.

## Recommended Operational Procedure

A workflow you can follow when releasing a new plan:

1. Finalize service/plan metadata in the broker and test the catalog endpoint.
2. Register or update the standard broker in Cloud Foundry so Cloud Controller fetches the catalog.
3. With an admin account, run `cf service-access` to confirm the new plan starts in private state.
4. Determine which orgs are permitted to use the plan based on product policy, cost, and quotas.
5. Run `cf enable-service-access SERVICE -p PLAN -o ORG` for each org to authorize.
6. Run `cf service-access` to verify access became `limited` and the org list is accurate.
7. Log in as a user belonging to a target org and check `cf marketplace`.
8. If needed, provision a test instance and monitor the operation via `cf service`.
9. Record the approver, broker, service, plan, org, timestamp, and outcome.
10. Periodically audit access and revoke unneeded permissions with `cf disable-service-access`.

For plans made public to all orgs, obtain explicit approval because a command without `-o` opens the service's plans across the entire foundation. For limited plans, maintain the list of authorized orgs and re-verify after renaming orgs, services, or brokers.

## Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Service does not appear in Marketplace | Broker not registered, catalog error, or service not yet fetched by Cloud Controller. | Check registration and catalog before enabling access. |
| Service exists but plan does not appear | Standard broker plan is private or org has not been granted access. | Run `cf service-access`, then enable the right plan/org. |
| `cf enable-service-access` rejected | Caller lacks admin privileges. | Use an authorized admin account. |
| Command reports ambiguous service | Multiple brokers provide the same service name. | Add `-b BROKER`. |
| Target org still does not see plan | Wrong org, plan, or foundation enabled; user targeting a different org. | Check `cf target`, `cf service-access -o ORG`, and log in with a user in the target org. |
| Cannot disable plan for one org | Plan currently has `all` access. | Disable across all orgs, then re-enable for allowed orgs. |
| User sees plan but cannot create instance | Missing Space Developer role, quota, or other org/space precondition. | Check role, quota, and specific provision error. |
| Disabled service access but instances remain | Access control is not deprovisioning. | Manage existing instances via proper lifecycle operations. |

## Pre-Enablement Checklist for Plan Access

1. Confirmed whether the broker is standard or space-scoped.
2. Service and plan already appear in Cloud Foundry's catalog.
3. Operator running the command has admin privileges.
4. Verified exact foundation, broker, service, plan, and org.
5. Understood default scope when omitting `-p` or `-o`.
6. Used `-b` if the service name collides across multiple brokers.
7. Inspected current state with `cf service-access`.
8. Granted access for the right `all` or `limited` scope.
9. Verified from a user account in the target org via `cf marketplace`.
10. Distinguished service access from org/space roles and service instance sharing.
11. Planned revocation and understood the limitation of switching from public to limited.
12. Stored an audit record for the access change.

## Conclusion

Cloud Foundry separates publishing service plans from granting permission to use those plans. Spring Cloud Open Service Broker provides the catalog; Cloud Controller stores the catalog and enforces service access policies. With standard brokers, admins use `cf enable-service-access` to open plans for all orgs, a specific org, or a specific plan; `cf service-access` checks `all`, `limited`, and `none` states. Understanding the scope of `-p`, `-o`, `-b`, admin privileges, and limitations when revoking access helps operators distribute plans to the right organizations without confusing access control with creating or deleting service instances.

## References

- [Cloud Foundry Docs – Managing access to Service Plans](https://docs.cloudfoundry.org/services/access-control.html): access states, admin permissions, enabling/disabling by plan and org, and the limitation when a plan is public.
- [Cloud Foundry CLI Reference – enable-service-access](https://cli.cloudfoundry.org/en-US/v7/enable-service-access.html): syntax for `SERVICE`, `-b`, `-p`, `-o`.
- [Cloud Foundry CLI Reference – service-access](https://cli.cloudfoundry.org/en-US/v7/service-access.html): syntax and filters for service access state.
- [Cloud Foundry Docs – Managing Service Brokers](https://docs.cloudfoundry.org/services/managing-service-brokers.html): registering brokers, standard brokers, and space-scoped brokers.
- [Cloud Foundry Docs – Managing service instances with the cf CLI](https://docs.cloudfoundry.org/devguide/services/managing-services.html): Marketplace and service instance provisioning operations.
