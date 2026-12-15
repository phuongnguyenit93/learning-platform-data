# Compromised Identity Provider or LDAP

## 1. Why Does an Incident at an Identity Source Affect Keycloak?

Keycloak can rely on an external Identity Provider (IdP) to authenticate users via OIDC or SAML, or use LDAP as a source of users and attributes. When that source is compromised, data normally trusted can become attacker-controlled input.

An attacker may not need to break Keycloak directly. They can modify directory memberships, alter attributes used for permission mapping, take over an IdP account, or forge assertions/tokens if the IdP's signing key is exposed.

The situation to handle is not merely “the login source is having an issue.” The entire chain must be assessed:

```text
Compromised identity source
        ↓
Authentication / sync / account linking
        ↓
Accounts, attributes, groups, or roles in Keycloak
        ↓
Issued sessions and tokens
        ↓
Permissions at applications, APIs, and business data
```

This lesson guides containment, inspecting derived permissions, and re-establishing trust relationships. The content applies to general IAM administration, independent of programming language or framework.

## 2. Distinguishing IdP Brokering and LDAP Federation

| Aspect | Identity Brokering via OIDC/SAML | User Federation via LDAP |
|---|---|---|
| Primary auth evidence | Token/assertion or protocol flow result from the IdP | Authentication and data from the directory per provider configuration |
| Ingested data | Subject, attributes, authentication level, and mapped claims | Accounts, attributes, groups, and mapped directory information |
| Critical trust | Issuer/entity ID, keys, metadata, endpoints, and account linking rules | Directory server, TLS, bind credential, search scope, and mappers |
| Characteristic risks | Impersonation via IdP, mis-linked accounts, malicious claims | Altered memberships/attributes, rogue accounts, corrupt data sync |
| Traces to check | Broker transactions, account links, and IdP configuration | Sync runs, directory changes, mappers, and federated accounts |

In both models, local accounts or sessions may already have been created in Keycloak. Disconnecting the source does not necessarily delete those states.

An organization may use both simultaneously—for example, LDAP supplies groups while an external IdP handles login. In that case, inventory both trust paths and how they merge identities.

## 3. Determining What Was Compromised

Do not treat every identity-source incident as having the same scope. Distinguish at minimum:

- A single user account at the source was compromised.
- An IdP or directory admin account was compromised.
- The IdP's signing key was exposed.
- The bind credential Keycloak uses to query LDAP was exposed.
- The IdP/LDAP server or management infrastructure was compromised.
- Directory data, metadata, or mapping configurations were altered.
- The deployment channel or Keycloak server itself may also have been affected.

These cases lead to different actions. A read-limited bind account does not automatically allow writing to the entire directory, yet the data it could read must still be evaluated. A directory admin account can permit altering the very data used to grant permissions.

If an IdP signing key is exposed, the attacker can craft evidence outside legitimate login flows. IdP login logs may not reflect forged evidence accepted by Keycloak or other parties.

Clearly record evidence, assumptions, and gaps. Do not expand a conclusion from “one user was compromised” to “all keys were exposed” without basis, nor restrict an incident to a single account when source administrative privileges were compromised.

## 4. Organizing the Response and Preserving Independent Governance

Coordinate teams responsible for Keycloak, the identity source, applications/APIs, infrastructure, and investigation. Choose a communication channel that someone controlling the compromised source cannot use to read new secrets or alter recovery decisions.

Verify the organization's approved emergency administrative path. This account needs an authentication source and protection controls independent of the suspected source, restricted to authorized operators and audited.

Do not respond by disabling MFA or opening uncontrolled local logins for all accounts. Operational continuity must be scoped rather than creating a bypass around authentication policy.

Preserve minimal evidence before or during containment: timestamps, configurations, versions, suspicious changes, and related state. Do not copy passwords, tokens, cookies, or sensitive directory contents into ordinary tickets/chats.

## 5. Containing the Compromised Source

The first goal is stopping an untrusted source from continuing to mint new privileges.

### 5.1. For External IdPs

Depending on capability and scope, you may pause login through the affected provider, restrict which clients/realms use it, or block relevant flows per operational plans.

Inspect all ways a flow can start, not just the UI login button. A provider may be invoked via default selection, routing parameters, automated flows, or client configurations.

Do not treat hiding the login button as complete trust removal. Check all supported protocol paths and actual server behavior.

If the IdP was compromised at the admin or signing-key level, logging out one user while leaving trust intact can allow new sessions to be created immediately afterward.

### 5.2. For LDAP

It may be necessary to stop periodic syncs, restrict ingestion of changes, and pause affected authentication/data paths. Exact options depend on how federation operates in the deployed version and configuration.

Do not delete the provider or bulk-delete user data to “sever the link” before understanding the consequences. Doing so can destroy links, investigative data, or admin permissions needed for recovery.

Read-only provider mode does not make the source trustworthy. It may stop Keycloak from writing back to the directory, yet Keycloak can still read data altered by the attacker.

TLS protects the connection to the server; it does not prove the server or the data inside it is uncompromised.

### 5.3. Prevent Fallback Paths from Weakening Policy

When a source is paused, check fallbacks: are users routed to a weaker flow, password reset, or unverified account linking?

Maintain only access paths verified as safe. For groups lacking a trustworthy authentication method, temporary denial may be more appropriate than provisioning an uncontrolled new login path.

## 6. Determining Scope Already Propagated into Keycloak

Tabulate trust relationships and derived data:

| Object | Questions to Answer |
|---|---|
| Realms and clients | Which parties use the compromised source? |
| Accounts | Who logged in, was imported, or was created during the suspected window? |
| Broker links | Which external accounts were linked to which local accounts? |
| Groups and roles | Which permissions originate from claims, mappers, or LDAP groups? |
| Sessions | Which sessions were created or continued using that source? |
| Refresh/offline tokens | Is there capability to maintain access outside interactive sessions? |
| Admin configuration | Were providers, mappers, flows, clients, or admin permissions altered? |
| Applications/APIs | Which data and operations could have been accessed? |

Use the earliest possible compromise timestamp rather than only the alert discovery time. If a timestamp cannot be pinned down, document how a conservative scope was chosen.

A pre-existing account can still be affected if its memberships or attributes were altered during compromise. Looking only for newly created accounts misses this form of privilege escalation.

## 7. Claims, Mappers, and Derived Permissions

External sources can supply information for Keycloak to assign roles/groups or for applications to evaluate permissions directly. Review all mappings, especially those capable of producing elevated privileges.

Example:

```text
LDAP group "Operations"
        ↓ mapper or sync process
Keycloak group /operations
        ↓ inherited roles
Operational privileges in application
```

If an attacker adds an account to an LDAP group, permissions may have been derived even though Keycloak's own configuration was untouched.

Check:

- Directly assigned roles and permissions inherited from groups/composite roles.
- Whether mappers update at login, during sync, or via another mechanism.
- Whether imported data persists after disconnecting the source.
- Whether applications store their own permission copies or create local roles.
- Whether temporary privileges were converted into durable privileges.

Do not delete every role from every user without distinguishing permission sources. One person may simultaneously hold legitimate permissions from another system. Fix erroneous permissions with justification and preserve provenance or reconciliation methods.

If affected permissions cannot be safely determined yet, apply corresponding containment during investigation rather than treating current data as valid by default.

## 8. Account Linking and Account Takeover Risk

A compromised IdP can assert arbitrary emails, names, or claims. If account linking automatically merges accounts based on those attributes without independent verification, an attacker's account can be linked to a privileged local account.

Inspect links created or modified during the suspected window:

- Are the issuer/provider context and external subject legitimate?
- Is the target local account appropriate?
- Is there evidence the user was genuinely authorized to link?
- Were first-login or linking rules modified?
- What decisions relied on email addresses or “verified” status from the compromised source?

An `email_verified` claim supplied by an already-controlled source is not independent proof of link validity.

During recovery, do not re-link accounts solely by username or email. Use stable identifiers within the correct namespace and a verified reconciliation process. With LDAP, how external IDs are determined depends on schema/provider; inspect the actual link being used to avoid creating duplicates or mis-linking users.

## 9. Issued Sessions and Tokens Still Need Handling

Pausing an IdP or LDAP does not automatically rewrite access tokens, clear application sessions, or revoke all granted privileges.

Identify the relevant state layers:

```mermaid
flowchart LR
    U[IdP session or directory account] --> K[Keycloak session]
    K --> R[Refresh and offline sessions if present]
    K --> T[Issued access tokens]
    T --> A[Session or permissions at app/API]
    R --> T
```

Depending on incident scope and deployment capability, you may need to terminate Keycloak sessions, revoke refresh/offline capabilities, handle application sessions, and require re-authentication from the restored source.

An API validating JWTs locally may continue accepting issued tokens until token conditions expire or supplementary measures intervene. Logout does not guarantee immediate rejection across all APIs.

Similarly, stopping trust in an external IdP does not mean tokens previously issued by Keycloak lose their valid signatures. Downstream derived permissions must be handled.

Do not force users to re-authenticate through the still-insecure source and call that recovery. Re-authentication is meaningful only once the authentication path has been trustworthily re-established.

## 10. When an IdP Signing Key Is Exposed

This scenario requires cryptographic trust remediation, not just account-data cleanup.

Confirm:

- Which key was exposed and whether it was used for OIDC, SAML, or another purpose.
- Whether Keycloak or other recipients trust that key via JWKS, metadata, or static config.
- Which caches may continue retaining the key.
- Whether the new key provisioning workflow is independent of the compromised infrastructure.

Switching the active key at the IdP is insufficient if the old key remains trusted. Remove the compromised trust via supported mechanisms and verify at recipients.

Do not fetch a new key from a metadata endpoint still controlled by the attacker and immediately trust it. The source and verification channel for the new key must be recovered or independently verified.

Evaluate Keycloak sessions created from suspected evidence. IdP logs may miss forged tokens/assertions created outside the service, so cross-check broker, application, and API logs.

## 11. When LDAP Data Is Altered or Credentials Exposed

### 11.1. Altered Directory Data

Reconcile accounts, groups, memberships, attributes, and related policies against a confirmed authoritative source. Old snapshots are useful only when known to come from a trustworthy time and state.

A full sync after source compromise can spread corrupted data more widely. Restart syncing only after verifying the source and understanding how mappers update/delete target data.

If the directory uses replication, ensure related nodes and admin paths have been remediated. Reconnecting a still-controlled node can reintroduce malicious changes.

### 11.2. Exposed Bind Credential

Check the bind account's actual permissions: read scope, write capability, access to sensitive data, and whether the credential is reused elsewhere.

Generate a new credential in a trusted environment, update legitimate consumers, and disable the old credential. Verify all relevant Keycloak instances/jobs have updated.

If the bind account held broader write permissions than necessary, narrow permissions in the recovery plan. Do not change the password while leaving overly broad scope unassessed.

### 11.3. Affected User Passwords or Authentication Servers

Evaluate the likelihood that an attacker read, altered, or used authentication secrets. Credential reset workflows and re-login requirements must reflect that scope and organizational policy.

Do not assume changing the bind password automatically changes user passwords. Likewise, do not assume an LDAP provider always stores a password copy in Keycloak; authentication and storage behavior depend on configuration.

## 12. Recovering the Source Before Reopening Trust

Recovery conditions must span infrastructure, credentials, and data:

1. The exploited access vector is remediated.
2. Administrators and management channels are confirmed secure.
3. Compromised credentials/keys are no longer valid.
4. Servers, replication, or related services are restored from a trustworthy state.
5. Identity data and permissions are reconciled and corrected.
6. Metadata, endpoints, issuer/entity IDs, and links are re-verified.
7. Log collection mechanisms do not continue exposing new secrets.

If Keycloak's own management environment was also compromised, recovering the external source alone is insufficient. Address Keycloak admin accounts, configurations, extensions, and infrastructure within investigation scope.

Do not use “test login succeeded” as the sole criterion. A compromised system can still allow legitimate accounts to log in normally.

## 13. Scoped Reopening and Negative Verification

Start with an appropriate test environment or group when architecture allows restriction. Confirm both permitted flows and flows that must be rejected.

| Check | Required Outcome |
|---|---|
| Legitimate users from recovered source | Log in and receive accurate permissions |
| Removed malicious accounts or links | Cannot generate unintended permissions |
| Unauthorized modified memberships | No longer derive permissions in Keycloak/applications |
| Old keys or bind credentials | Rejected within the removal scope |
| Handled suspicious tokens/sessions | Results match revocation mechanism and documented residual window |
| Tenants A and B | Do not receive each other's permissions after sync/recovery |
| Multiple Keycloak nodes and external sources | Configuration, data, and trust are consistent |
| Fallback/account linking flows | Do not bypass auth policy or mis-link accounts |
| Background jobs and offline access | Proceed only under verified permissions and credentials |

If the old key is removed at the source while a recipient still accepts it, trust cannot yet be declared fully restored. If the mapper is fixed while old roles persist, permissions cannot yet be declared cleaned up.

## 14. Tenant Isolation and Blast Radius

One provider may be used by multiple realms, clients, or tenants. Conversely, one tenant may use multiple identity sources.

Map dependencies to avoid two mistakes:

- Containing too narrowly, missing other places trusting the compromised source.
- Recovering too broadly, altering tenants without the same configuration or requirements.

Within a shared realm, inspect tenant claims/groups and derived permissions. Across multiple realms, inspect individual configuration relationships and shared APIs. Realm separation does not automatically keep data copies inside applications safe.

Accounts connected to multiple sources require careful review. Disabling one provider does not guarantee all other login paths for that account are safe, nor does it mean all legitimate permissions from independent sources must be deleted.

## 15. Observation During and After Recovery

Monitor signals tied to hypotheses and scope:

- Logins or broker requests targeting the restricted provider.
- Unusual new accounts, links, or memberships.
- Changes to mappers, clients, auth flows, or admin permissions.
- Sync errors, identifier conflicts, and duplicate user creation.
- Use of old credentials or material signed with removed keys.
- Tokens and API accesses carrying permissions beyond confirmed profiles.
- Background jobs continuing to use unupdated sources or credentials.

Logs need structure, correlation IDs, and minimal data. Do not record LDAP passwords, bind secrets, tokens/assertions, or full user profiles in incident logs.

Do not monitor only failures. A series of successful logins or successful admin role assignments during the compromise window can be stronger evidence than a connection error.

## 16. Decision Record and Closure Criteria

Every measure must record scope, effective timestamp, and evidence:

```text
Affected source:
Capabilities attacker obtained:
Related realms/clients/tenants:
Derived data and permissions:
Containment measures:
Credentials/trust replaced or removed:
Sessions/tokens handled:
Verified parties:
Residual risks and owners:
```

An incident can be closed once the source and admin paths have trust re-established, unauthorized privilege-creation paths are blocked, affected data/permissions are remediated, and relevant parties are verified within scope.

If an API still accepts old tokens within an evaluated window, document the conditions and compensating controls. If unverified sources or partners remain, do not describe the entire system as fully recovered.

## 17. Applied Scenario

An LDAP directory shared across two tenants suffers an admin account compromise. The attacker adds an account to a group capable of deriving operational privileges. Keycloak synced the group before discovery. Operations then rotates the bind password and stops the sync schedule, yet the account still holds a Keycloak session and tokens are accepted by APIs.

Answer:

1. Why did rotating the bind password fail to remove already-derived permissions?
2. Which groups, roles, and permission copies must be reconciled?
3. At which layers must sessions and tokens be handled?
4. What conditions are required before re-enabling full sync?
5. Why does read-only LDAP mode fail to prevent this scenario?
6. How do you confirm the other tenant was not similarly affected?
7. What negative tests are needed before reopening access?

An appropriate plan continues containing the source, verifies and fixes directory data, removes unauthorized derived permissions based on evidence, handles sessions/refresh capability, and verifies APIs. Sync is re-enabled only from a confirmed-safe source, with mappers and links inspected.

## 18. Key Principles to Remember

When an IdP or LDAP is compromised, the trust boundary with that source has changed. Disconnecting the source is part of containment, not automatic cleanup of already-created accounts, links, permissions, and tokens.

Address both identity inputs and downstream state, recover the source and admin channels before reopening trust, and verify from the application/API side. Evidence of successful logins must be paired with evidence that invalid identities and permissions are rejected.
