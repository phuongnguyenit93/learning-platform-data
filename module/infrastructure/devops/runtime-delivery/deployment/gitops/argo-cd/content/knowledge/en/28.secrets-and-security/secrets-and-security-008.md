# Verifying Git Source Signatures Within Supported Feature Scope

Git source signature verification lets Argo CD verify that a commit or tag object is signed by a key the system accepts. It is a pre-deployment source control layer that complements Git access permissions, pull request reviews, and `AppProject` restrictions.

To use it properly, determine three things: which declaration syntax your Argo CD version supports, which Git object is actually verified, and which repositories fall within policy scope. A "Verified" badge on a Git provider or an imported key alone is not enough to prove Argo CD is enforcing the intended policy.

This lesson uses Argo CD `v3.5.8` as the reference baseline for the `sourceIntegrity` mechanism and notes legacy syntax separately. For other releases, check corresponding schemas, documentation, and test results before applying.

## 1. What does signature verification solve?

A source can be described by:

~~~text
repository URL
+ selected revision
+ resolved Git object
+ signature
+ trusted public key
+ applied policy
~~~

Verification binds signed data to a key. Deciding whom the organization trusts that key to represent and what scope they may approve is a separate governance decision.

For example:

~~~text
Commit C has a valid signature from key K.
K has been imported into Argo CD.
Policy for repository R permits K.
Application uses exact R and revision C.
~~~

That is the chain of conditions closest to deploying from an approved source.

A signature does not by itself prove:

- Manifests contain no bugs or dangerous behavior.
- The signer reviewed the entire change per organizational process.
- Container images are signed or free of vulnerabilities.
- Secrets in manifests are stored safely.
- Target cluster and Application destination are correct.
- Post-deployment runtime will meet SLOs.

Therefore, source verification must work alongside code review, manifest checks, deployment permissions, and runtime observability.

## 2. Distinguish key and signature types

| Component | Job | Do not confuse with |
|---|---|---|
| Git access SSH key | Authenticates clone/fetch/push transport | OpenPGP commit signature |
| TLS/`known_hosts` | Authenticates endpoint on the network link | Approver of commit contents |
| OpenPGP signing key | Signs commits or annotated tags | Repository read credential |
| Public key in Argo CD | Verification material | Private key used to create signatures |
| `Signed-off-by` trailer | Records process sign-off | Cryptographic signature |
| Image/chart signature | Verifies corresponding artifact | Git source signature |

Git supports multiple signature formats. [Git docs on gpg.format](https://git-scm.com/docs/git-config#Documentation/git-config.txt-gpgformat) distinguish OpenPGP, SSH, and related types. Git client support does not mean Argo CD supports all of those formats in the same policy.

A repository accessed over SSH can still hold OpenPGP-signed commits. Repository transport and signature format are independent choices.

## 3. Limits by Argo CD version

### 3.1. Legacy `signatureKeys` mechanism

Earlier versions use a key list on `AppProject`:

~~~yaml
spec:
  signatureKeys:
    - keyID: "<LONG_GPG_KEY_ID>"
~~~

A non-empty list expresses a signature requirement under the project's legacy mechanism. This is not the place for an SSH public key or an arbitrary fingerprint string untested against your release.

[Documentation at tag v3.4.5](https://github.com/argoproj/argo-cd/blob/v3.4.5/docs/user-guide/gpg-verification.md) describes this model and verifying the selected commit/tag object. It does not offer the full-history verification mode of the newer configuration.

### 3.2. Source Integrity Verification from the 3.5 line

At reference `v3.5.8`, you can declare:

~~~yaml
spec:
  sourceIntegrity:
    git:
      policies:
        - repos:
            - url: "<repository-url-or-pattern>"
          gpg:
            mode: head
            keys:
              - "<LONG_GPG_KEY_ID>"
~~~

This is a fragment. Replace placeholders and place it inside a complete `AppProject`.

[Source Integrity overview at v3.5.8](https://github.com/argoproj/argo-cd/blob/v3.5.8/docs/user-guide/source-integrity.md) describes source policies and blocking sync when conditions fail. The method documented at this milestone is Git GnuPG verification.

Do not infer from the name `sourceIntegrity` that Helm provenance, OCI, Sigstore, or SSH signing are all built in. Capabilities unsupported by your running release require a different verified mechanism.

### 3.3. Do not mix the two declaration styles

When migrating to `sourceIntegrity.git.policies`, remove legacy `signatureKeys` per your migration plan. Do not keep both and expect the two allowlists to automatically merge or the stricter one to win.

In the [AppProject model v3.5.8](https://github.com/argoproj/argo-cd/blob/v3.5.8/pkg/apis/application/v1alpha1/types.go), compatibility logic exists for old configs and when both are present. A clean configuration using only the chosen mechanism is easier to reason about than relying on compatibility branches.

Marking the old GPG guide deprecated does not mean GnuPG verification vanished. Distinguish the legacy declaration style from Git/GPG verification within the new mechanism.

## 4. Which object is actually verified?

A revision can be a branch, commit SHA, lightweight tag, or annotated tag. They do not always lead to the same verified object.

In `head` mode on the reference version:

| `targetRevision` | Primary object checked |
|---|---|
| Branch name, e.g. `main` | Commit the branch resolves to |
| `HEAD` or equivalent ref | Resolved commit |
| Commit SHA | That commit |
| Lightweight tag | Commit the tag points to |
| Annotated tag | Signature on the tag object |

Thus an unsigned annotated tag can fail even when the underlying commit is signed. Conversely, a signed tag in `head` mode does not prove every commit in history is signed.

Git provides separate commands for the two objects:

~~~bash
git verify-commit <commit-sha>

git verify-tag <annotated-tag>
~~~

[git verify-commit](https://git-scm.com/docs/git-verify-commit) and [git verify-tag](https://git-scm.com/docs/git-verify-tag) are useful local diagnostic steps. They still need pairing with Argo CD's actual allowlist and keyring.

### 4.1. Mode `head` is not always branch `HEAD`

The name `head` here refers to the verification depth for the selected revision. If an Application pins an old commit, it does not mean "verify the newest commit on `main`."

Record the actual resolved revision when testing. Do not use a `main`-branch badge to report on an Application tracking a different tag.

### 4.2. Signing a commit and signing a tag are two separate actions

Example using an OpenPGP key issued for the lab:

~~~bash
git -c gpg.format=openpgp \
  -c user.signingkey="$SIGNING_FINGERPRINT" \
  commit -S -m "Update catalog configuration"

git -c gpg.format=openpgp \
  -c user.signingkey="$SIGNING_FINGERPRINT" \
  tag -s catalog-v1.0.0 -m "Approve catalog release"
~~~

`SIGNING_FINGERPRINT` must be the fingerprint of a key the practitioner is authorized to use. The two illustrative commands create two signatures on two different objects and do not substitute for one another.

## 5. Choosing `none`, `head`, or `strict` mode

### 5.1. `none`

`mode: none` configures no verification under that strategy. Do not treat it as an "observe yet still enforce" or "block sync" mode.

If the goal is verifying all production Git sources, a `none` policy or an unmatched source must be treated as an exception requiring review.

### 5.2. `head`

Verifies only the currently selected revision according to the object type noted above. This corresponds closely to legacy behavior.

History example:

~~~text
A signed → B unsigned → C signed
~~~

If the Application selects `C`, `head` can pass when `C` is signed with an accepted key. It does not automatically reject just because `B` is unsigned.

Signing `C` still binds to that commit's snapshot and parent relationship, yet differs from the tool verifying signatures across every ancestor. Do not present the two assurance levels as identical.

### 5.3. `strict`

`strict` mode checks the revision and ancestor history per the supported version's mechanics. For an annotated tag, it verifies both the tag and the corresponding commit history.

History containing unsigned commits or signers no longer accepted can fail verification. Merge graphs with multiple ancestor branches must also be considered, not just the first-parent chain a reviewer views.

`strict` fits when an organization genuinely intends that history rule and has a transition plan for older repositories.

### 5.4. Seal commits are a history-acceptance decision

The reference version supports seal commits to establish a historical review boundary in `strict` mode. This is a signed commit carrying a special trailer.

It does not fix ancestor signatures and does not perform review on behalf of the signer. If an organization uses seals, document who may create them, the history scope reviewed, and the rationale for acceptance.

Do not add trailers just to turn a check green without understanding what history is being bypassed. `--signoff` alone also does not create a cryptographic signature; sign-off and signing a commit remain two different actions.

## 6. Two layers of key configuration: keyring and policy

A setup flow needs both:

~~~text
Public key known to Argo CD
  + source policy permitting the corresponding signer
~~~

Importing public keys is system-level Argo CD configuration. The key list in a policy defines which signers are accepted for repositories in that scope.

### 6.1. Import public keys only

There is no need to place developer or CI private signing keys onto `repo-server` just to verify sources.

Example exporting a public key on the machine managing lab keys:

~~~bash
gpg --armor --export "$SIGNING_FINGERPRINT" > lab-signer.pub.asc

gpg --show-keys --with-fingerprint lab-signer.pub.asc
~~~

Verify the fingerprint against a trusted channel or record before importing. Do not trust solely the name/email inside a public key or a key file submitted inside the very PR being verified.

[GnuPG key management docs](https://www.gnupg.org/documentation/manuals/gnupg/OpenPGP-Key-Management.html) describe public key operations. Confirming key-owner identity is the organization's responsibility.

### 6.2. Importing and viewing the Argo CD keyring

In a lab environment where keyring administration is permitted:

~~~bash
argocd gpg add --from lab-signer.pub.asc

argocd gpg list

argocd gpg get <long-key-id>
~~~

Consult [argocd gpg add](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_gpg_add/) for your exact release CLI.

Public keys are managed via `argocd-gpg-keys-cm` and synced to `repo-server` keyrings. Do not edit keyrings directly inside a Pod as a durable config source; Pods can be recreated.

### 6.3. Fingerprints and key IDs should not be used interchangeably

Full fingerprints verify key identity. Argo CD's key ID field must match the format and signer ID the version uses for checks.

Obtain the long key ID from key info and actual signature outputs, especially when using signing subkeys. Do not assume an arbitrary 8-character ID, fingerprint, or primary-key ID equals the signer ID the policy expects.

In the YAML examples, `<LONG_GPG_KEY_ID>` is a placeholder to replace with a verified real ID. Do not deploy with that literal string.

## 7. Declaring an `AppProject` for a lab repository

Example for the `sourceIntegrity` mechanism in `v3.5.8`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: signed-source-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/lab/signed-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: signed-source-lab
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  sourceIntegrity:
    git:
      policies:
        - repos:
            - url: https://git.example.com/lab/signed-config.git
          gpg:
            mode: head
            keys:
              - "<LONG_GPG_KEY_ID>"
~~~

Target namespace, repository, and key must be prepared separately. The example permits only `ConfigMap` to keep lab scope narrow.

The two lists serve different purposes:

- `sourceRepos` defines which sources the `AppProject` allows.
- `sourceIntegrity.git.policies[].repos` selects which sources are governed by a specific verification policy.

A repository permitted in `sourceRepos` that fails to match an integrity policy may still go unverified by this mechanism. Having an integrity policy in a project does not automatically provide coverage for every source.

### 7.1. URL patterns must match real sources

Consider the repository URL formats in use, such as HTTPS or SSH. Do not assume they automatically match every glob you write.

To avoid gaps, you can design a catch-all Git policy with `url: "*"` inside a project with a narrow `sourceRepos` scope. When multiple signer groups exist, split policies with clear non-overlapping scopes.

Do not infer that a broad pattern restricts Git read access. This remains policy selection, not repository credentials or provider permissions.

### 7.2. Negated patterns are not repository bans

A pattern starting with `!` excludes a repository from that policy's selection set. It does not ban the source from `sourceRepos`.

If the result is that a repository matches no policy, signature verification may not run. Therefore, do not use an exclusion to express "this source must be rejected" without an actual blocking control.

### 7.3. Do not expect first-match on overlapping policies

In the [v3.5.8 policy selector](https://github.com/argoproj/argo-cd/blob/v3.5.8/util/sourceintegrity/source_integrity.go), no matching policy means no check for that source, while multiple matching policies produce an error.

Do not stack a broad wildcard and a specific policy below it expecting the specific policy to win automatically. Design non-overlapping scopes or use verified include/exclude conditions.

## 8. Confirming the mechanism is actually enabled

Schema acceptance of fields and imported public keys is not enough if a runtime feature is disabled or components are not properly upgraded.

An inventory should cover:

~~~text
Argo CD server/controller/repo-server versions:
AppProject CRD schema:
live policy:
Application project/source:
synced keyring:
ARGOCD_GPG_ENABLED config if present:
negative test result:
~~~

The reference version includes runtime config related to `ARGOCD_GPG_ENABLED`. Do not leave an override disabling the feature and claim integrity is enforced just because `AppProject` contains a policy.

Do not prescribe toggling a system-wide flag to "fix signature errors" without understanding impacts on other projects. Diagnosis must isolate the object, key, and policy first.

### 8.1. Checking schema

~~~bash
kubectl explain appproject.spec.sourceIntegrity --recursive

kubectl -n argocd get appproject signed-source-lab -o yaml
~~~

If the schema lacks the field, check controller and CRD versions against your selected release. Do not disable validation to force a new field onto an old system and assume it works.

GitOps environments managing `AppProject` or keyring ConfigMaps must edit at the canonical source. Live edits may be overwritten later.

### 8.2. Checking Application status after a fresh refresh

~~~bash
argocd app get signed-source-lab \
  --app-namespace argocd \
  --hard-refresh
~~~

[app get reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/) distinguishes refresh from hard refresh. In the lab, keep automated sync disabled so requesting a comparison does not trigger an unintended deployment.

Check conditions:

~~~bash
kubectl -n argocd get application signed-source-lab \
  -o jsonpath='{range .status.conditions[*]}{.type}{": "}{.message}{"\n"}{end}'
~~~

When a signature fails, observe comparison or generation errors and verify sync is blocked for that revision. Do not read only the workload's `Healthy` runtime state from a prior deployment.

## 9. Hands-on exercise with signed and unsigned commits

Use a new repository and a dedicated lab project. Do not alter production policies to induce test errors.

Prepare Git, GnuPG, an issued lab OpenPGP key, its public key, and an Argo CD supporting the lesson's config. Do not export private keys into repositories or CI artifacts.

### 9.1. Configure signing only inside the lab repository

In the lab repository:

~~~bash
git config user.name "GitOps Signing Lab"
git config user.email "gitops-signing-lab@example.invalid"
git config gpg.format openpgp
git config user.signingkey "$SIGNING_FINGERPRINT"
git config commit.gpgsign true
~~~

The fingerprint variable must hold the real value of an authorized lab key. Local config avoids changing signing rules for all repositories on the machine.

Create `configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: signed-source-demo
  namespace: signed-source-lab
data:
  RELEASE: "A"
~~~

Create commit A:

~~~bash
git add configmap.yaml
git commit -S -m "Add signed lab release A"
git verify-commit HEAD
git rev-parse HEAD
~~~

Push the commit to the lab repository per your workflow. The full SHA is your evidence anchor; do not print private keys or passphrases.

### 9.2. Application tracking the lab source

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: signed-source-lab
  namespace: argocd
spec:
  project: signed-source-lab
  source:
    repoURL: https://git.example.com/lab/signed-config.git
    targetRevision: main
    path: .
  destination:
    server: https://kubernetes.default.svc
    namespace: signed-source-lab
~~~

Substitute real URL and branch. Leave automated sync unset; manually sync commit A only after verifying the `head` policy and keyring.

### 9.3. Create an unsigned commit B

Change `RELEASE` to `B`, then:

~~~bash
git add configmap.yaml
git -c commit.gpgsign=false commit -m "Unsigned lab release B"
git rev-parse HEAD
~~~

Once the lab source updates, trigger a fresh refresh and test per lab permissions.

Expected outcome:

~~~text
Revision B is rejected by the head policy requiring a valid signer.
Runtime from A may still be running.
B is not deployed through that checked path.
~~~

If B still gets deployed, stop expanding config and check coverage, project, feature flags, resolved revision, and execution path. Do not explain the result away by saying "GPG sometimes only warns."

### 9.4. Create a signed commit C on top of B

Change `RELEASE` to `C`, and create a signed commit:

~~~bash
git add configmap.yaml
git commit -S -m "Signed lab release C"
git verify-commit HEAD
git rev-parse HEAD
~~~

In `head` mode, `C` can be accepted even though `B` is unsigned. Switch the lab policy to `strict` via its managing source and re-test: history containing `B` should be detected per `strict` requirements unless a proper seal mechanism was intentionally applied.

This experiment demonstrates differences in verification scope, not that one mode is universally better than the other for every organization.

## 10. Testing tags and other signers

A complete test suite should add these cases:

| Case | Expectation under reference `head` mode |
|---|---|
| Commit signed by permitted key | Passes if keyring and other conditions match |
| Unsigned commit | Fails |
| Commit signed by unknown key | Fails |
| Commit signed by known key not allowed by policy | Fails |
| Unsigned annotated tag on signed commit | Fails on tag object |
| Appropriately signed annotated tag on unsigned commit | May pass head tag check; does not guarantee history |
| Lightweight tag pointing to unsigned commit | Fails commit check |
| Repository outside policy coverage | Must not be treated as verified |

To test an annotated tag:

~~~bash
git -c gpg.format=openpgp \
  -c user.signingkey="$SIGNING_FINGERPRINT" \
  tag -s signed-lab-tag -m "Signed lab tag"

git verify-tag signed-lab-tag
~~~

To test an unsigned tag, create a dedicated lab tag of the exact type under test and record the object type. Do not move a shared release tag to run tests.

For disallowed keys, use a second lab key and an isolated configuration. Do not import an unverified key into the production keyring just to observe rejection.

## 11. GitHub Verified and merge workflows do not replace Argo CD policies

[GitHub supports multiple signature formats](https://docs.github.com/en/authentication/managing-commit-signature-verification/about-commit-signature-verification), including GPG, SSH, and S/MIME. A `Verified` badge may belong to a format unsupported by your active Git/GPG policy.

Furthermore, a key accepted by GitHub does not automatically appear in Argo CD's keyring or allowlist.

Points to check on PRs:

- How are commits on the author's branch signed?
- Who creates and signs the final merge commit or squash commit?
- Which commit will the Application deploy after merge?
- Which key type do CI/bots use when creating commits?
- Does the Git service sign with a service key or an organization-managed key?

A squash or merge can create a new Git object. Check results on the PR head do not automatically equal the result for the final commit Argo CD reads.

### 11.1. Sign-off does not replace a signature

A trailer:

~~~text
Signed-off-by: GitOps Bot <bot@example.invalid>
~~~

is commit-message data. It does not prove a private key signed the object.

Even when organizational policy requires both sign-off and signature, those are two checks to verify separately.

### 11.2. Image-updating bots must participate in the same signing chain

If Image Updater or a promotion bot writes to Git, bot-created commits must also satisfy source policies.

[Image Updater write-back docs](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-methods/#enabling-commit-signature-signing-using-an-ssh-or-gpg-key) describe bot-side signing options. Pick a format accepted by Argo CD's verifier; a bot signing with SSH does not mean a Git/GPG policy accepts it.

Git push rights, signing rights, and trust-policy edit rights should be governed clearly. Do not place the bot's private signing key onto the verifying `repo-server` merely for sharing convenience.

## 12. Multiple sources and external dependencies

An Application can combine:

~~~text
Git containing values
+ Git containing extra manifests
+ Helm chart from a registry
+ remote bases or plugin dependencies
~~~

Do not conclude all inputs are verified simply because one Git repository has a policy.

Build a coverage table:

| Input | Revision/artifact | Verification mechanism | Proven scope |
|---|---|---|---|
| Git manifests | Commit or tag | Git/GPG policy | Policy-matching source |
| Git values | Commit or tag | Corresponding policy | That values source |
| Helm repository | Chart/version | Appropriate mechanism if present | Not covered by Git/GPG |
| OCI source | Digest/tag | Appropriate mechanism if present | Not covered by Git/GPG |
| Remote base/plugin dependency | Separate input | Pin and verify separately | Does not inherit root source signature |

A validly signed commit can contain a reference to a mutable remote branch. The signature protects the reference in the commit, not what the remote serves at a later time.

Likewise, signing a manifest containing `image: ...:latest` does not sign image contents. If artifact assurance is needed, add pinning, provenance, or artifact policies at the appropriate layer.

### 12.1. ApplicationSet Git generator

Reference-version docs note limitations with the Git generator when the `project` field is templated. Do not treat a child Application belonging to a signature-checked project as proof every generator step is protected the same way.

Choose a fixed project or another verified design for that requirement. Permissions to create/edit `ApplicationSet` and select projects must also be protected.

### 12.2. Local sync

When source integrity is enforced, `argocd app sync --local` is restricted by the feature. Do not use a local operation to replace signed sources and still report the release passed the same verification chain.

Offline CI rendering can still be a useful check, yet render evidence does not replace the verifier of sources deployed by Argo CD.

## 13. Trust policy management and key lifecycle

Public keys are not secret like private keys, yet trust-configuration integrity is critical.

Privileges that can alter source acceptance criteria:

- Importing or deleting GPG keys.
- Editing `AppProject` `sourceIntegrity`/`signatureKeys`.
- Moving an Application to another project.
- Changing source URL or revision outside policy coverage.
- Modifying component runtime flags.
- Modifying pipelines/bots holding private signing keys.

A strict signer list helps little if application authors can add their own keys to the policy without proper review controls.

### 13.1. Phased rotation

A procedure can include:

1. Verify the new key's fingerprint and owner.
2. Import the new public key into the trust-management source.
3. Add the new key ID to the right policies.
4. Switch signers/bots to the new key.
5. Verify new commits/tags through Argo CD.
6. Assess history and rollbacks still needing the old key.
7. Remove acceptance of the old key on schedule.
8. Confirm negative tests and that all `repo-server` instances picked up the config.

Do not delete an old key right before needing to roll back to a revision signed only by that key without an appropriate recovery plan.

### 13.2. Revocation and expiration must be tested against the actual verifier

Do not look only at previously cached badges on providers. A local verifier may have different revocation/expiration data and trust state.

Deliver updated public key info to the verification system, check environment clocks, and test on your exact release. Do not assume Argo CD automatically queries external keyservers or learns immediately when a key is revoked elsewhere.

If a private key is compromised, re-signing a new commit does not make old commits trustworthy. Investigate scope, update trust, and assess affected releases per incident procedure.

## 14. Layer-by-layer failure diagnosis

| Symptom | What to check |
|---|---|
| `sourceIntegrity` field not found | CRD/controller or docs version mismatch |
| Unsigned source still passes | Project, URL coverage, `none` mode, feature flag, resolved revision |
| Signed yet unknown key | Keyring missing or not synced with the right public key |
| Key in keyring yet rejected | Policy key ID, signing subkey, signer outside allowlist |
| Commit signed yet tag fails | Annotated tag needs its own signature per mode |
| `head` passes, `strict` fails | Unsigned/untrusted ancestor or seal boundary |
| Multiple policies match | Overlapping policy scopes |
| Local Git verify passes, Argo CD fails | Different object, keyring, allowlist, format, or history |
| Bot push succeeds yet app fails | Bot's final commit fails verifier |
| Repository fetch error | Credentials/network before reaching signature verification |

### 14.1. Log object IDs alongside errors

A diagnostic record should include:

~~~text
Argo CD version:
Application/project:
source URL:
configured targetRevision:
resolved commit or tag object:
mode:
policy matching result:
expected key ID:
observed signer ID:
keyring source revision:
fresh refresh result:
~~~

No private keys or passphrases belong in the record.

When branches move rapidly, resolve and record the SHA at the exact time of the test. If you checked one SHA on your laptop while Argo CD compared another SHA, the two results do not contradict each other.

### 14.2. Do not bypass checks just to turn status green

Actions like switching mode to `none`, removing integrity policies, or moving an Application to another project alter protection criteria. They do not fix signatures.

If an operational exception is required, specify the approved artifact/revision, scope, expiration, and owner per process. After the exception, verify enforcement config returned to the intended state.

Do not use a signature error as a reason to expand the signer list with every public key found in the repository.

## 15. Completion criteria for a source verification deployment

A setup meets its goal when you can prove:

1. Binaries and CRDs support the exact declaration syntax in use.
2. Every repository requiring protection falls under an unambiguous active policy.
3. Public keys are verified by fingerprint and policies specify exact signer IDs.
4. Mode reflects required assurance: current revision or history per supported mechanics.
5. Unsigned commits/tags or unauthorized signers are blocked in negative tests.
6. Merge workflows and bots produce final objects accepted by the verifier.
7. Helm/OCI, images, and non-Git dependencies are tracked as separate scopes.
8. Trust-policy editors and private signing key holders are properly governed.
9. Rotation, rollback, and exceptions have post-change test evidence.

The target outcome is a traceable release: Argo CD uses the right source, the right object, and the right approved policy. A signature is one concrete piece of evidence in that chain; its value depends on configuring scope properly and verifying that disallowed cases are actually rejected.