# Integrating Single Sign-On via OIDC or Dex Based on Deployment Choice

Single Sign-On allows Argo CD to use identities already managed by your organization instead of maintaining a separate set of user accounts for each delivery system. However, a successful login only answers who the user is. What that person is allowed to view or change still requires appropriate RBAC policies.

There are two common options: Argo CD connects directly to an OIDC provider, or Argo CD uses Dex as a bridge to an upstream identity system. The choice affects callbacks, clients registered at the IdP, network paths, secrets, and how groups are translated into claims.

This lesson belongs to the **Authentication and RBAC** chapter of module **DEVOPS_ARGO_CD**, focusing on deployment selection, reviewable configuration, and verifying login along with least-privilege permissions in a lab environment.

## 1. Choose the Identity Path Before Copying Configs

| Option | When typically suitable | Additional components to operate |
|---|---|---|
| Direct OIDC | Organization already has an OIDC provider meeting client/claims needs | OIDC client, secret, issuer, callback, and RBAC mapping |
| Via Dex | Need a connector or bridge to an identity system supported by Dex | Dex, connector, upstream connection, and internal Argo CD–Dex path |

Dex is an identity service that speaks OIDC and provides connectors to other systems. Thus "OIDC or Dex" distinguishes the deployment path in this lesson; the Dex path itself also uses OIDC between corresponding components. [Dex Documentation](https://dexidp.io/docs/).

### Direct OIDC

```mermaid
flowchart LR
    U[User and browser] --> A[Argo CD]
    A --> I[Organization OIDC provider]
    I --> A
    A --> R[Evaluate RBAC by identity/claims]
```

### Via Dex

```mermaid
flowchart LR
    U[User and browser] --> A[Argo CD]
    A --> D[Dex]
    D --> I[Upstream identity system]
    I --> D
    D --> A
    A --> R[Evaluate RBAC]
```

These are responsibility diagrams and do not replace detailed descriptions of every protocol request.

### Decisions should be documented

State which system manages accounts, MFA, membership, and user lifecycles. If choosing Dex, record the connector and why the bridge layer is needed. If choosing direct OIDC, record which provider/client Argo CD trusts.

Do not paste both `oidc.config` and `dex.config` snippets into one change and expect them to act as two independent options with identical behavior. Pick the path you will verify and handle old configs according to your actual deployment method and version.

## 2. Prepare URLs, Clients, and Network Paths

Before configuring, build an information table:

| Item | Example | Role |
|---|---|---|
| Argo CD external URL | https://argocd.example.com | Where users access Argo CD and basis for redirects |
| Upstream OIDC issuer | https://idp.example.com/realms/platform | Provider identity, discovery, and corresponding validation |
| Client ID | argocd-lab-web | Client registered at the IdP |
| Secret reference | argocd-sso-oidc:clientSecret | Where client secret is retrieved via managed mechanism |
| Callback | Depends on option below | Registered destination receiving authentication results |
| Group claim to use | `groups` with agreed values | Authorization input |

Values are examples. Do not use an issuer simply because it is a familiar login page; the issuer must match the exact value per the provider's configuration/discovery.

### Distinguish three connectivity sides

- Browsers must reach Argo CD and the corresponding authentication page.
- The Argo CD server must reach the required OIDC endpoints in the direct option.
- With Dex, Dex must reach upstream, and Argo CD must be able to use its path to Dex per installation setup.

A discovery command succeeding from a laptop does not prove the server/Dex Pods share the same DNS, proxy, routing, or CA trust.

### Ingress, HTTPS, and subpaths

The external URL, ingress/proxy, and callback must agree on scheme, host, port, and actual path. If Argo CD serves under a subpath, check root path/base href settings and corresponding CLI options.

Do not fix redirect loops by randomly changing hostnames or disabling TLS checks. Inspect the real URL flow and proxy configuration for your chosen option. [Ingress Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/ingress/).

## 3. Callbacks Differ by Option

For sample URL `https://argocd.example.com`:

| Integration path | Sample callback to register on upstream client |
|---|---|
| Direct OIDC into Argo CD | https://argocd.example.com/auth/callback |
| Dex connector in Argo CD config | https://argocd.example.com/api/dex/callback |

Sample addresses are described in Argo CD's SSO documentation. [User Management — SSO](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/#sso).

If using a subpath or a standalone Dex architecture outside this lesson's integrated model, obtain the callback from the actual configuration/flow and cross-check IdP registration. Do not reuse a callback from another installation as a substitute.

### Callback is not issuer

Issuer states which provider issues the identity. Callback states where the authentication result is returned. The two values have different roles and usually different hostnames/paths.

A `redirect_uri` error typically requires comparing the requested URI string against the registered URI. Check trailing slashes, HTTPS scheme, and path prefixes before changing the client secret.

### CLI has a separate result-receiving step

A working Web UI does not prove CLI SSO is fully prepared. The CLI opens a browser and listens on a local callback; the provider may require a separate client/callback for that application type.

Direct configuration has a `cliClientID` option for cases where the provider requires a different client. Add it only after finalizing the client and audience design; do not use a random ID to bypass callback errors.

## 4. Option A: Direct OIDC

Excerpt of `argocd-cm` configuration:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
  labels:
    app.kubernetes.io/name: argocd-cm
    app.kubernetes.io/part-of: argocd
data:
  url: https://argocd.example.com
  oidc.config: |
    name: Corporate SSO
    issuer: https://idp.example.com/realms/platform
    clientID: argocd-lab-web
    clientSecret: $argocd-sso-oidc:clientSecret
    requestedScopes: ["openid", "profile", "email"]
    allowedAudiences:
      - argocd-lab-web
    skipAudienceCheckWhenTokenHasNoAudience: false
```

This is a template of relevant fields; preserve other settings of a real installation. Replace issuer/client/URL with lab values and verify which fields are supported by the installed version.

The `oidc.config` structure is shown in [argocd-cm.yaml example](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cm-yaml/).

### Audience and issuer must reflect the real client

OIDC uses checks such as issuer, signature, audience, and expiration to validate ID tokens. Do not treat a decodable JWT as a validly verified token. [OpenID Connect Core — ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation).

In the example, audience is restricted to the lab web client. If adding a CLI client or another audience to the design, update per the provider contract and version behavior; do not broaden audiences without a specific purpose.

### Checking discovery without printing tokens

PowerShell example from an authorized environment:

```powershell
$discovery = Invoke-RestMethod `
    -Uri 'https://idp.example.com/realms/platform/.well-known/openid-configuration'
$discovery | Select-Object issuer, authorization_endpoint, token_endpoint, jwks_uri
```

This is an example for the realm-style issuer mentioned earlier. Use the discovery URL published by your provider. Confirm the issuer matches and required endpoints are reachable by the executing component.

Do not add flags skipping issuer/audience/TLS checks just to make an invalid token pass. Fix the registration, trust configuration, or network path instead.

## 5. Referencing Client Secret via Kubernetes Secret

Structure sample of a dedicated Secret:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: argocd-sso-oidc
  namespace: argocd
  labels:
    app.kubernetes.io/part-of: argocd
type: Opaque
stringData:
  clientSecret: "<VALUE_PROVIDED_BY_SECRET_MANAGEMENT_MECHANISM>"
```

This illustrates object shape, not an instruction to store plaintext client secrets in Git. In real deployments, use the organization's managed secret mechanism to supply the appropriately named key.

Corresponding reference configuration:

```yaml
clientSecret: $argocd-sso-oidc:clientSecret
```

Argo CD supports referencing separate Secrets by key and requires appropriate labels; short references like `$oidc.provider.clientSecret` typically point to keys inside `argocd-secret` as documented. [Sensitive Data and SSO Client Secrets](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/#sensitive-data-and-sso-client-secrets).

### Verifying structure without outputting secret data

```powershell
$ssoSecret = kubectl get secret argocd-sso-oidc -n argocd -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read SSO Secret metadata' }
[PSCustomObject]@{
    Name = $ssoSecret.metadata.name
    Namespace = $ssoSecret.metadata.namespace
    PartOf = $ssoSecret.metadata.labels.'app.kubernetes.io/part-of'
    HasClientSecretKey = ($null -ne $ssoSecret.data.clientSecret)
}
```

Only record metadata/key existence. Do not print `$ssoSecret.data` or decode values into logs to prove configuration.

If using `argocd-secret`, keep the installation's other keys as required by config/documentation; do not replace the entire Secret with a stripped-down example containing only SSO. [argocd-secret.yaml example](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-secret-yaml/).

## 6. Option B: Dex with an Upstream Connector

Example of a GitHub connector using an OAuth app registered for the lab:

```yaml
data:
  url: https://argocd.example.com
  dex.config: |
    connectors:
      - type: github
        id: github-lab
        name: GitHub Lab
        config:
          clientID: LAB_OAUTH_APP_CLIENT_ID
          clientSecret: $argocd-sso-dex:clientSecret
          orgs:
            - name: training-example-org
              teams:
                - argocd-readers
          teamNameField: slug
```

This upstream client uses the Dex branch callback mentioned earlier. Organization/team names and client ID are placeholders. The `argocd-sso-dex` Secret must be provisioned with the right labels/keys per the reference mechanism in the previous section.

The Dex GitHub connector has organization/team conditions and corresponding group claim formats. With slug team names, values passed to RBAC must be cross-checked against actual output, such as the `org:team` structure. [Dex GitHub connector](https://dexidp.io/docs/connectors/github/).

### Allowing login is not granting admin permissions

A connector can restrict the set of authenticated users. It does not automatically grant Argo CD admin permissions to all members. After passing through Dex, users still need properly scoped RBAC.

If the organization requires OAuth app approval or membership read permissions, check that step at the provider. Missing org/team read permissions can make login outcomes or claims differ from expectations; do not resolve this by removing all organization conditions without review.

### Dex must be present per the installation method

Declaring `dex.config` does not guarantee the Dex Deployment/service is deployed and running properly. Verify the Helm/manifests/operator installation method, Dex version, and internal connectivity of the installation.

If using a standalone organization-provided Dex as an existing OIDC provider, the client/callback architecture may differ from the integrated Dex in this example. Document clearly which components are managed by the Argo CD installation.

## 7. When Dex Uses an OIDC Provider as Upstream

Dex also has an OIDC connector. Configuration snippet:

```yaml
data:
  dex.config: |
    connectors:
      - type: oidc
        id: corporate-oidc
        name: Corporate Identity
        config:
          issuer: https://idp.example.com/realms/platform
          clientID: DEX_UPSTREAM_CLIENT_ID
          clientSecret: $argocd-sso-dex:clientSecret
```

Here Argo CD receives identities via Dex, while Dex connects upstream. Do not copy `requestedScopes` verbatim from `oidc.config` straight into the connector and assume both schemas are identical.

### Group claims on the connector need the right configuration

For the OIDC connector, Dex offers options such as scopes, group enablement, and UserInfo fetching depending on provider capabilities. Option names and group refresh limits must be checked against the exact connector version. [Dex OIDC connector](https://dexidp.io/docs/connectors/oidc/).

Connector options like `insecureEnableGroups` have specific purposes and caveats; they are not another name for skipping TLS verification. Do not toggle multiple flags containing the word `insecure` to fix SSO errors.

If there is no need for a connector/bridge, re-evaluate direct OIDC before adding an operational layer. If needed, document claim mapping, Dex operational ownership, and membership verification results.

## 8. Connecting Claims to Least-Privilege RBAC

A successful login screen only proves part of the authentication path. To test permissions, prepare a lab reader group and an account not belonging to that group.

Example strictly for a lab instance, in `argocd-rbac-cm`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-rbac-cm
  namespace: argocd
  labels:
    app.kubernetes.io/name: argocd-rbac-cm
    app.kubernetes.io/part-of: argocd
data:
  policy.default: role:sso-authenticated
  scopes: '[groups]'
  policy.csv: |
    p, role:sso-lab-reader, applications, get, sso-lab/*, allow
    g, platform:argo-readers, role:sso-lab-reader
```

In the example, the default role has no broad policies added; the sample group only grants read access to apps in project `sso-lab`. Do not use this stripped-down version to overwrite the entire RBAC of a shared system.

With the GitHub Dex sample, replace the group with the real value such as `training-example-org:argocd-readers` if that is the verified claim.

### Groups must exist in the data RBAC evaluates

OIDC providers do not always support the `groups` scope. Some require configuring mappers/claims, and some return groups via UserInfo. Simply requesting a scope does not automatically put membership into the ID token.

Start from the provider contract: which groups, which claim name, whether in ID token or UserInfo, and how scope/membership is returned. Then configure direct OIDC or Dex accordingly.

### Effective aggregate permissions still need to be read

Global policies, project roles, and default policies can grant permissions through multiple paths. Do not assume a smaller new group mapping means older broad permissions have been revoked.

RBAC configuration, claim scopes, and default policies are described in [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

## 9. Delivering Configs Through the Proper Deployment Source

If Argo CD is managed by Helm, Kustomize, or an operator, edit the source generating `argocd-cm`, `argocd-rbac-cm`, and Secret references. Review rendered output before applying.

A change record should contain:

```text
Chosen option: direct or via Dex
External URL and registered callback:
Corresponding issuer/client ID/allowed audience:
Secret name/key and provisioning owner:
Group/claim used for authorization:
Config source and version:
Allowed and denied lab test accounts:
Recovery administrative path:
```

Do not record client secret values in the record.

### Do not change every layer at once unnecessarily

Changing ingress hostname, IdP client, connector, and admin policy in one shot makes root cause identification harder. For a controlled rollout, stabilize URL/registration, verify login, and then open permissions per reviewed requirements.

Verify workloads pick up configuration per your version/installation mechanism. If changed parameters require a rollout, follow the corresponding deployment instructions; do not assume every login error requires restarting all of Argo CD.

### Keep a recovery admin path until fully verified

Do not disable or revoke the active administrative login path before confirming an alternative admin identity and verifying config rollback works.

Once SSO and the operational model stabilize, decide the emergency account lifecycle per organizational policy. Successful SSO with a read-only account does not prove the alternative administrative path is ready.

## 10. Lab: Verifying One Path from Login to Read Permissions

Prepare a dedicated lab instance with working HTTPS/hostname, a sample project `sso-lab` with a sample Application, and two test accounts authorized by identity administration.

- Account A belongs to the lab reader group.
- Account B is allowed to authenticate but lacks the group granting lab read access.
- With connectors that filter tightly to one team, an account C outside the connector filter may be needed to test rejection right at the authentication layer.

Do not test with personal accounts outside the prepared scope or add admin groups just to get past a step.

### 10.1. Lock down branch and callback

Select direct OIDC or a Dex connector according to lab infrastructure. Register the right client type and the right callback for the branch. Confirm issuer/discovery or connector config before modifying Argo CD.

Record client name, URL, and callback; do not record the client secret. If the client is managed by the IdP team, use the actual registration details provided.

### 10.2. Provision secret and apply configuration

Provision the Secret via the agreed lab mechanism. Read metadata/key existence using the verification snippet from the earlier section.

Put SSO and lab RBAC configuration into the owning source, review rendered manifests, and apply. If the instance had old SSO settings, treat it as a planned option change rather than keeping two configs around out of uncertainty.

### 10.3. Test web login with Account A

Use a separate browser session to avoid mixing with an existing admin session. Go to the Argo CD URL, select the SSO option, and observe the domain/callback path.

After logging in, verify:

| Check | Evidence |
|---|---|
| Correct identity | Expected name/subject or user info |
| Expected group | Actual claim/group safely displayed by the system |
| Read permission | Can view Applications in project `sso-lab` |
| Mutation permission | Lacks sync/update permissions from the lab reader role |
| Right instance | Hostname, endpoint, and environment in use |

Do not treat a matching avatar or email as proof that group mapping is working.

### 10.4. Test CLI SSO

In a shell session not overridden by another automation token:

```bash
argocd login argocd.example.com --sso --name lab-sso-reader
argocd --argocd-context lab-sso-reader account get-user-info
argocd --argocd-context lab-sso-reader account can-i get applications sso-lab/sso-demo
argocd --argocd-context lab-sso-reader account can-i sync applications sso-lab/sso-demo
```

The CLI has an SSO option that opens a browser and a local callback port depending on version. [argocd login](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_login/).

If a proxy requires gRPC-Web or a subpath, add configuration matching the actual ingress. That is a transport concern distinct from whether the provider accepts the identity.

The expected result for the reader role is `get` allowed and `sync` not granted by that role; if results differ, read effective aggregate permissions. Do not run an actual `sync` command just to test permission denial.

### 10.5. Test Account B and connector conditions

Log out or switch to an independent session and log in as B. Verify B can authenticate per design but does not receive lab read access from A's group.

If B can still read, check default/global/project policies and actual claims. If B is blocked at the IdP or connector, record that as a rejection at the authentication layer; you cannot use that result to conclude application RBAC is right.

For Account C testing connector filtering, verify the error occurs at the right layer and do not widen org/team filters to "fix" an intentional denial.

### 10.6. Save results without credentials

```text
Option and version:
Registered URL/callback/client:
Account A: group, get, sync:
Account B: authentication, read permission:
Connector conditions tested:
CLI/web share matching identity and expected permissions:
Verified recovery path:
Uncovered areas:
```

Do not save access tokens, ID tokens, authorization codes, or client secrets in the report. When capturing error logs/URLs, scrub credential data or sensitive query parameters before sharing.

## 11. Sessions, Membership, and Logout Must Be Operated Separately

SSO does not make all account state synchronize instantaneously across the IdP, Dex, Argo CD, and issued sessions.

When removing someone from a group, test according to real system behavior: where groups update, which tokens/sessions remain valid, and when claims reload. Behavior can vary by provider/connector and version.

### Do not use a single logout as proof of revoking all sessions

Distinguish local CLI/browser logout, session handling in Argo CD, and upstream sessions at the IdP. If a logout URL or server-side revocation mechanism exists, verify it per configuration/version.

When the server is unreachable, a tool may only complete local logout. Therefore, offboarding procedures require appropriate evidence, not just a "logged out" message on one machine.

### Dex and direct OIDC may differ in refresh behavior

Do not copy a refresh option from `oidc.config` and expect it to affect the Dex web flow identically. Token lifetime, refresh, and when groups update must be verified on the chosen path.

The operational goal is knowing when users must re-authenticate, how new permissions take effect, and how active sessions are handled when an account is revoked.

## 12. Investigating Errors by Position in the Flow

| Observation | First check |
|---|---|
| Expected SSO option not visible | Live ConfigMap, loaded config, currently selected option |
| `redirect_uri` mismatch | Requested callback vs. registration, scheme/host/path |
| Failed to load discovery | Issuer, DNS/route/proxy, and TLS trust from executing component |
| `invalid client` or code exchange error | Client ID, secret reference/value, and registered client type |
| Invalid issuer/audience | Registration and which client the token was issued for; do not enable skip flags |
| Web login works but apps not visible | Claims/group, default/global/project RBAC, and object scope |
| Email correct but groups missing | Mapper/scopes/ID token or UserInfo per provider |
| Dex does not return expected team/group | Connector, org/team, membership permissions, and claim format |
| Web works, CLI fails callback | CLI client, local callback, and provider requirements |
| CLI fails transport through proxy | gRPC-Web/subpath/TLS on CLI path |
| Permissions do not change immediately after membership edit | Session/token/claim refresh and connector behavior |
| Live edit reverts | Which Helm/Kustomize/operator/GitOps source owns the config |

### Checking TLS with proper trust chains

If the IdP uses a private CA, configure proper trust, such as the root CA mechanism supported by your provider integration/version. Do not turn disabling certificate verification into a permanent operational configuration to bypass trust errors.

Check both trust to the Argo CD URL accessed by users/CLI and trust from server/Dex to upstream. Those two paths do not necessarily use the same certificate.

### Collecting logs with sufficient context

Record timestamp, component, credential-free endpoint, error type, and flow step. Server and Dex logs must be correlated over the same timeframe when routing through the Dex branch.

Avoid turning up logging and sharing raw token payloads. A callback error is usually explained by URL/path and registration; nobody needs a real bearer token to review it.

## 13. Changing and Recovering SSO Configuration

Three pieces of state must be coordinated:

| Part | Example changes |
|---|---|
| IdP registration | Callback, client type, client secret, claims mapper |
| Argo CD/Dex config | URL, issuer, connector, secret reference, CA trust |
| RBAC | Scopes evaluating claims, group mappings, default/global/project policy |

Reverting an Argo CD commit does not necessarily revert secrets or client registrations changed at the IdP. Clearly note what needs reverting, what remains valid, and who owns each system.

### Client secret rotation

Prepare the new secret per provider capabilities, update the secret provisioning path, verify config reload, and test a fresh login. Only revoke the old secret once provider overlap conditions and your plan are satisfied.

Do not rely on an already-live session as your sole check; that session may not go through the authorization code exchange using the new secret.

### Switching from direct OIDC to Dex or vice versa

This changes the identity trust path. You must verify callbacks/clients, subject/group formats, session lifetimes, CLI flows, and RBAC receiving the new identities.

Someone with the same email across both paths is not automatically the same permission object under all policies. Verify real mappings before retiring the old path and recovery admin path.

## 14. Target Outcomes

You should be able to choose between direct OIDC or Dex based on deployment needs, register the correct callback, supply secrets via references, and read the claims RBAC actually evaluates.

A sound integration requires evidence of login as the right identity, intended permissions working, and out-of-scope permissions denied. When URLs, trust, sessions, and configuration sources all have clear owners, SSO becomes a verifiable part of the GitOps system.