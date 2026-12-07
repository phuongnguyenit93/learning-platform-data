# Using the Official SDK and Pinning Versions

## 1. Lesson Goal

An API SDK helps Datadog automation construct requests, use models, and parse responses consistently. When an SDK or dependency changes unexpectedly, the same script may stop behaving as it did yesterday. Therefore, selecting an SDK and managing versions is part of operational reliability.

This lesson in the **API and Terraform** chapter focuses on using the **official API client** and creating a reproducible environment. This is a library for calling Datadog management or query APIs, to be distinguished from APM tracers, Browser RUM SDKs, and DogStatsD clients.

After this lesson, you should be able to:

- Locate the right package and official documentation sources.
- Distinguish SDK version, API v1/v2, and runtime.
- Pin direct dependencies, and understand transitive dependencies and installation artifacts.
- Write a read-only query using models from the right version.
- Prepare for planned testing, upgrades, and rollbacks.
- Document the execution environment without putting credentials in the record.

This lesson uses Python for concrete illustrations. Features were cross-checked on 2026-11-29; examples select release **2.62.0**, which was verified rather than promised to always be the latest when you read this. Commands and programs in this lesson have not been executed on the learner's environment.

## 2. Choosing the Right Type of SDK

Datadog publishes a catalog of API and DogStatsD libraries, distinguishing official libraries from community libraries. Start from the official catalog and repository to confirm the package. [Datadog Libraries](https://docs.datadoghq.com/extend/community/libraries/)

| Library type | Typical purpose | Example task |
| --- | --- | --- |
| API client | Call Datadog APIs | Read logs, manage monitors, fetch resource info |
| Tracer or APM SDK | Instrument applications | Generate traces and runtime context |
| RUM SDK | Client-side user observation | Views, actions, errors, replay per configuration |
| DogStatsD client | Submit metrics via appropriate protocol | Counters, gauges, histograms |
| Terraform provider | Manage resources via configuration | Plan/apply dashboards, monitors, and supported resources |

Installing any package with "Datadog" in its name does not prove you picked the right library type for the job.

In the Python example, the distribution package is `datadog-api-client`, while the import name is `datadog_api_client`. The official repository explains that the client is generated from public OpenAPI specifications. [Python API client](https://github.com/DataDog/datadog-api-client-python)

Before adding a dependency, record:

```text
Task to perform:
Language/runtime:
Package:
Repository:
Release/tag:
Required API operation:
Release documentation:
Authentication method and site:
Automation owner:
```

Do not use a similarly named package just because an online snippet is easy to copy. Cross-check links between documentation, repository, and distribution index.

## 3. Version Axes to Manage Separately

| Axis | Example in lesson | What must not be inferred |
| --- | --- | --- |
| SDK package | datadog-api-client 2.62.0 | Does not mean every endpoint is API v2 |
| API namespace | `v1` or `v2` module | Not the package version to install |
| Runtime | A Python version verified by the project | Does not auto-match between personal machine and CI |
| Transitive dependencies | HTTP library and packages required by the SDK | Not pinned solely by one SDK line |
| Artifact | Specific wheel or source distribution | Version alone does not describe the whole build environment |
| Datadog backend | Live API service | Pinning the client does not freeze server behavior |
| Terraform provider | Project's provider version | Not pinned via Python requirements |

For example, one API client release can contain both `datadog_api_client.v1` and `datadog_api_client.v2`. Choose the module according to the operation being called; do not replace every `v1` with `v2` just because the package has major version 2.

Create a self-authored environment manifest:

```text
Application: checkout-observability-report
SDK: datadog-api-client==2.62.0
Runtime: record exact verified Python version
OS/architecture: record build and run environment
Dependencies: store resolved set per project tooling
Artifact: record digest or build identifier
API operations: list_logs and operations actually used
Site: site of authorized environment
```

A manifest is a reproducibility record and must not contain secrets.

## 4. Verify the Release Before Pinning

Release 2.62.0 exists on the repository and PyPI, published on 2026-10-13. The release metadata and README specify Python 3.10 or higher. [Release 2.62.0](https://github.com/DataDog/datadog-api-client-python/releases/tag/2.62.0), [PyPI package](https://pypi.org/project/datadog-api-client/2.62.0/)

When picking a release for a project, check:

| Item | Question |
| --- | --- |
| Source | Is the package linked from the official repository? |
| Runtime | Is the Python version in use compliant and supported by the team? |
| Operation | Are the needed methods and models present in this release? |
| Changelog | Are there changes to relevant APIs, models, or transport? |
| Dependencies | Are there conflicts with existing packages? |
| Artifact | Which artifact does the deployment environment consume? |
| Project policy | Are there requirements on versions or internal registries? |

"Installs cleanly" only confirms one step. Verify imports, model serialization, and relevant API operations before using it in an operational job.

Documentation on the default branch may differ from the pinned release. When diagnosing a signature or field, open source and examples at the corresponding tag. If consulting newer docs, note the differences rather than patching the package ad hoc.

## 5. Pin Direct Dependencies

Example project requirements file:

```text
datadog-api-client==2.62.0
```

Compare specifiers:

| Specifier | Practical meaning |
| --- | --- |
| `datadog-api-client` | No direct version constraint specified |
| `datadog-api-client>=2.62.0` | Allows any future releases |
| `datadog-api-client>=2.62.0,<3` | Has an allowed range, does not pick a single release |
| `datadog-api-client~=2.62.0` | Allows compatible releases per version specifier rules |
| `datadog-api-client==2.62.0` | Selects a specific release per specifier |

Operator rules are defined in the Python packaging specifications. [Version specifiers](https://packaging.python.org/en/latest/specifications/version-specifiers/)

In a deployed application or job, an exact pin avoids picking a different SDK simply due to a different install time. It does not yet freeze all transitive dependencies or the system environment.

For a reusable library, dependency policy may require compatibility ranges instead of forcing every application onto a single release. Distinguish a library's published constraints from the concrete dependency set deployed by the end application.

Never record `latest` as a reproducible version. A job working on a personal machine today does not tell you CI will resolve the same package set tomorrow.

## 6. Create an Isolated Environment and Record Resolution Results

The commands below are examples for learners in an authorized practice directory and were not executed while authoring this lesson.

Windows example, once appropriate requirements exist:

```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe -m pip freeze --all
```

Using the isolated environment's interpreter avoids installing into one Python and running with another. When multiple runtimes exist, verify the exact interpreter used by CI and the job.

`pip freeze` outputs installed packages; it does not itself compute a lockfile or solver result. `--all` includes bootstrap packages per pip behavior. [pip freeze](https://pip.pypa.io/en/stable/cli/pip_freeze/)

Record resolution output in a clean environment dedicated to that application. If captured from a shared development environment, the list can include extra dependencies that do not belong to the job.

A record should include:

```text
Interpreter and version:
Installer/resolver tool version:
Allowed package source:
Direct dependencies:
Actual resolved dependencies:
OS/architecture and environment markers:
Creation timestamp:
Accompanying test suite:
```

A version list file is useful for investigations, but should only be treated as a deployment input once the team decides how to reproduce and verify it. Avoid renaming a snapshot to "lock" and assuming all reproducibility properties are solved.

## 7. Transitive Dependencies, Hashes, and Artifacts

The SDK depends on other packages, which may also have dependencies. Pinning a single SDK line alone is not enough to uniquely determine the entire dependency tree.

pip describes levels of repeatable installations, including package pinning and artifact management. A resolved dependency set must be reproduced in the target environment, not just by keeping the SDK name. [Repeatable Installs](https://pip.pypa.io/en/stable/topics/repeatable-installs/)

When using hash-checking, pip requires pins and hashes for all requirements and their dependencies, not just the SDK line. Hashes protect the chosen artifacts, not guarantee bug-free code or valid operational configuration. [Secure installs](https://pip.pypa.io/en/stable/topics/secure-installs/)

Model to keep in mind:

```text
Direct dependencies
    → resolved dependency tree
    → allowed artifacts
    → hashes/digests and sources
    → target runtime/OS
    → compatibility tests
    → deployment artifact
```

Practical questions:

| Question | Reason |
| --- | --- |
| Installing wheels or building from source? | May require different build tools and dependencies |
| Multiple OS/architectures? | Artifacts or marker-based dependencies may differ |
| Any extras such as async? | May pull in a different set of dependencies |
| Does CI re-resolve on every build? | Can yield a different environment even if source is unchanged |
| What is in caches? | Caches do not replace verified manifests or locks |
| Are older artifacts still fetchable? | Needed for rebuilds and rollbacks |

If the team already has a lock tool, follow the format and environments it supports. There is no need to add a new tool just to rename a file. What matters is being able to explain and reproduce the verified package set.

A deployment pipeline can build one artifact from the resolved set and promote that exact artifact across stages. That prevents each environment from picking dependencies anew at run time.

## 8. Configure Identity and Site Explicitly

Official examples at tag 2.62.0 support configuring a bearer token for the Logs API. The README also describes API/application keys defaulting from environment variables and changing sites via `server_variables`. [Logs example at tag 2.62.0](https://github.com/DataDog/datadog-api-client-python/blob/2.62.0/examples/v2/logs/ListLogs.py), [README at tag 2.62.0](https://github.com/DataDog/datadog-api-client-python/blob/2.62.0/README.md)

In the following example:

```text
DD_SITE:
  Site domain used by the organization, not the UI URL.

DD_BEARER_TOKEN:
  Valid credential issued to the execution identity,
  with permissions and scopes needed for the read query.

Data:
  A small query using env:lab and absolute timestamps.
```

Variable names are used so the program receives configuration. Never put real secrets into source code or requirements.

The identity can be a user performing individual tasks or a service account for automation per organizational design. The SDK does not grant data permissions simply because import or authentication succeeded.

Pre-query checklist:

| Item | What to know |
| --- | --- |
| Organization | Token belongs to the exact org to read |
| Site | API host constructed properly by the SDK |
| Permissions | Allowed operations and datasets |
| Secret source | Where credentials are issued and managed |
| Logging | Do not print headers or sensitive responses |
| Lifecycle | Who revokes, rotates credentials, and handles expiration |

A wrong site configuration can produce errors hard to distinguish from credential or resource problems. Record the site alongside the environment manifest, while keeping secrets outside the manifest.

## 9. Python Example: Reading One Page of Logs

The self-authored program below uses model and operation names verified at tag 2.62.0. It demonstrates **one page**, not a full log export job. Run only in an authorized environment after preparing suitable credentials and query.

```python
import os
from importlib.metadata import version

from datadog_api_client import ApiClient, Configuration
from datadog_api_client.exceptions import ApiException
from datadog_api_client.v2.api.logs_api import LogsApi
from datadog_api_client.v2.model.logs_list_request import LogsListRequest
from datadog_api_client.v2.model.logs_list_request_page import LogsListRequestPage
from datadog_api_client.v2.model.logs_query_filter import LogsQueryFilter
from datadog_api_client.v2.model.logs_sort import LogsSort


def read_lab_page():
    config = Configuration()
    config.server_variables["site"] = os.environ["DD_SITE"]
    config.access_token = os.environ["DD_BEARER_TOKEN"]

    query = LogsListRequest(
        filter=LogsQueryFilter(
            _from="2026-11-27T09:00:00Z",
            to="2026-11-27T09:05:00Z",
            query="service:checkout-api env:lab",
        ),
        sort=LogsSort.TIMESTAMP_ASCENDING,
        page=LogsListRequestPage(limit=5),
    )

    with ApiClient(config) as transport:
        return LogsApi(transport).list_logs(body=query)


if __name__ == "__main__":
    try:
        page = read_lab_page()
    except ApiException as exc:
        # Include only the status code in the illustrative message.
        raise SystemExit(f"Datadog API failed: status={exc.status}") from None

    print({
        "sdk": version("datadog-api-client"),
        "records_in_this_page": len(page.data or []),
    })
```

The Python attribute name `_from` differs from the JSON field `from`. Class, enum, and operation names must match the pinned release. SDK source confirms `list_logs` calls the corresponding Logs v2 endpoint. [Logs example](https://github.com/DataDog/datadog-api-client-python/blob/2.62.0/examples/v2/logs/ListLogs.py), [LogsApi source](https://github.com/DataDog/datadog-api-client-python/blob/2.62.0/src/datadog_api_client/v2/api/logs_api.py)

The example uses a context manager for transport and prints only the record count and SDK version. Real implementations need timeouts, deadlines, metadata inspection, pagination, and output fitting task requirements.

The record count of one page is not the total logs matching the query. Before using results for reconciliation or completeness reporting, read the endpoint contract and check data status.

## 10. Decouple the SDK from Business Logic

The SDK should sit behind a small boundary inside the application:

```mermaid
flowchart LR
    A["Job: goal and scope"] --> B["Team-managed adapter"]
    B --> C["Pinned SDK version"]
    C --> D["Datadog API"]
    B --> E["Convert response to job outcome"]
```

Self-authored interface example:

```text
read_log_page(query, time_window, cursor)
    → records
    → next_cursor
    → completeness
    → safe_request_reference
```

Reporting logic does not need to depend on every generated SDK class. The adapter can convert responses into a small internal structure tailored to the task.

Benefits when upgrading:

| Change | Where to look |
| --- | --- |
| Import or signature changes | Adapter |
| Request model changes | Request builder |
| Response metadata changes | Completeness and cursor extraction |
| Exception changes | Error classifier |
| Retry/transport changes | Configuration and budgets |
| Wrong business results | Job logic and contract tests |

Do not directly patch generated code inside an installed package as a temporary fix. Such edits are hard to reproduce and vanish when the environment is reinstalled. If a workaround is needed, place it in the team-managed layer and document why and when it can be removed.

Nor should a wrapper duplicate the entire API as a second SDK. Wrap only what is needed to keep the automation's contract and isolate related changes.

## 11. SDK Utilities Still Need Application Policy

The release README documents 429 retries via `enable_retry`, configurable retry counts, and custom retry policies. A custom policy may take precedence over certain standard retry options. Some listing operations have pagination helpers; unstable endpoints require per-operation opt-in. [SDK configuration](https://github.com/DataDog/datadog-api-client-python/blob/2.62.0/README.md)

Do not assume helpers solve every job requirement:

| Utility | What the application still must decide |
| --- | --- |
| Pagination helper | Deadlines, record limits, checkpoints, incomplete data |
| Retry | Which operations are safe to repeat, total budget, other retry layers |
| Generated models | Whether data matches operational meaning |
| Authentication | Identity, scopes, site, and secret lifecycle |
| Async/threading | Concurrency, quota, and cancellation |
| Unstable operations | Accepting change risk and verification plan |
| Debug logging | What info may be logged and who can view it |

For instance, if the SDK retries and CI also retries the entire job, request counts can exceed expectations. Document which layer owns retries and track actual attempts.

Pinning a release that uses an unstable endpoint does not freeze the backend. When using such endpoints, keep regularly tested contracts and a response plan if the backend changes.

Do not turn on broad request debug logging just to verify the version. Reading package metadata and manifests answers that question, while request debugging increases data requiring protection.

## 12. Test Compatibility Instead of Just Testing Imports

A successful import does not prove queries, serialization, and response handling work. Split tests by layer:

| Layer | Meaningful test cases |
| --- | --- |
| Environment | Correct interpreter and package version |
| Dependencies | Resolved set has no conflicts per project tooling |
| Request | Model produces right fields, timestamps, and enums |
| Response | Parses records along with required metadata |
| Errors | Classifies permissions, quota, timeout, and schema |
| Pagination | Preserves query, reads completely, stops properly |
| Resource writes | Reconciles when outcome is unclear |
| Task | Report or resource meets actual goal |

Breakage can appear in models before a request is even sent: wrong field names, unsupported enums, or rejected data types. It can also appear when parsing a response with new fields or values.

Tie environments and fixtures to the release. An overly simple mock returning only records without metadata can hide that an adapter dropped warnings or cursor handling.

Fixtures should use mock data built for contract testing, never credentials or customer logs. When integration tests are needed, use a small read scope and authorized test resources.

For the one-page example in Section 9, verification records should state "read one page per query", never inflated to "job fetched all data".

## 13. Upgrading the SDK as an Evaluable Change

Pinning versions establishes a verified baseline; it is not an excuse to stay on an old version forever. Someone should monitor releases and evaluate relevant changes.

The official changelog records additions and changes per release. When upgrading, read the entire span from the current version to the candidate release, not just the top of the page. [Changelog at tag 2.62.0](https://github.com/DataDog/datadog-api-client-python/blob/2.62.0/CHANGELOG.md)

Suggested process:

1. Record the running baseline: SDK, dependencies, runtime, and artifact.
2. Select a candidate release from the official source.
3. Read changes to relevant operations, models, authentication, and transport.
4. Resolve in a clean environment matching the target environment.
5. Inspect dependency diffs and adapter changes.
6. Run authorized contract and integration checks.
7. Build a clearly identified candidate artifact.
8. Deploy to a narrow scope and monitor real execution.
9. Expand once results meet criteria.
10. Save the new baseline and rollback plan.

Self-authored proposal template:

```text
Baseline:
- SDK 2.62.0 in example
- Verified artifact and dependency set

Candidate:
- Release chosen by team after cross-checking source
- Do not use "latest" instead of a version number

Reason:
- Needed operation, bug fix, or required change

Scope:
- Which jobs, sites, and operations

Verification:
- Request/response contract
- Pagination and errors
- Report or resource results

Recovery:
- Baseline artifact
- Still-compatible credentials/config
- Decision owner and rollback triggers
```

Do not change SDK, runtime, authentication mechanism, and business logic all at once without justification and a plan to separate impacts. When multiple axes change together, record each change individually so faults can be traced.

Do not assume a newer release is always compatible just because it shares the same major number. Read changes and verify the exact operations the automation uses.

## 14. Deploying and Rolling Back

A verified artifact should be identified by a specific version or digest. If every deploy re-installs dependencies from an open range, "rolling back to old source" may not restore the old environment.

Checklist to maintain:

| Component | Condition for meaningful rollback |
| --- | --- |
| Job source | Clear commit or version |
| SDK and dependencies | Verified resolved set available |
| Runtime | Corresponding execution environment still exists |
| Artifact | Selected build can be fetched and deployed |
| Config | Site, feature flags, and retry policy recorded |
| Credentials | Still valid or replaceable appropriately |
| API/backend | Needed contract still supported |
| Remote resources | Know what changed and whether reconciliation is needed |

Pinning an SDK does not roll back resources already created or edited via API. If the candidate build modified a monitor or dashboard, rolling back the package does not restore resource state automatically.

Mock scenario:

```text
Job versions A and B run the same query.
B has a newer SDK or dependency.
B misreads metadata and reports completion prematurely.

Rollback requires:
- Deploying known artifact A.
- Identifying reports generated by B.
- Flagging incomplete data and reprocessing with control.
```

For write operations, also inspect remote resources and job state before re-running. Avoid creating duplicates simply from downgrading the client.

Recovery criteria should tie to behavior: error rate, completion time, completeness, and output accuracy. Seeing the package version change back alone does not confirm the job has recovered.

## 15. Mock Scenario: Same SDK, Different Environments

Suppose a team has a checkout reporting job.

| Environment | Direct SDK | Other factors |
| --- | --- | --- |
| Personal machine | 2.62.0 | Old environment with many shared packages |
| CI | 2.62.0 | Fresh resolution at build time |
| Deployed job | 2.62.0 | Runtime and image differ from CI |

The job fails only in the deployed environment. There is not enough evidence to conclude Datadog API is broken or exact pins have no value.

Investigation plan:

1. Verify which interpreter actually runs.
2. Read installed package versions, not just requirements.
3. Compare dependency sets and extras.
4. Compare runtime, OS, image, and package source.
5. Compare site, identity, proxy, and related configuration.
6. Pinpoint whether failure occurs at import, model creation, network, auth, or response parsing.
7. Rebuild using a known artifact or manifest.
8. Change one factor in a test scope to verify the hypothesis.

Evidence ledger:

```text
Observation:
- All three declare SDK 2.62.0.
- Not yet verified whether actual package sets match.

Hypothesis:
- Transitive dependency, runtime, or config differs.

Evidence needed:
- Installed package metadata.
- Build manifest.
- Exception type and timestamp.
- Authorized request/response contract check.

Current conclusion:
- Insufficient to blame backend or SDK.
```

After resolving, update build inputs and verify the deployed environment rather than patching only the failing machine temporarily.

A job printing the right SDK version is useful evidence, but does not describe the whole environment. Combining version with artifact and manifest lets on-call reproduce the situation.

## 16. Observing the Client and Protecting Diagnostic Data

An SDK reduces boilerplate communication code, yet the automation still needs its own logs and measurements.

Appropriate details to record:

| Information | Purpose |
| --- | --- |
| SDK version | Know which client is running |
| Adapter/job version | Tie to application logic |
| Runtime and artifact ID | Reproduce environment |
| Operation | Know which API is called |
| Non-sensitive site | Catch calls to wrong environment |
| HTTP status and error class | Classify failures |
| Authorized request reference | Correlate with source |
| Attempts, latency, page count | Monitor retries and progress |
| Completeness | Avoid reporting success when data is missing |

Self-authored example:

```json
{
  "job": "checkout-report",
  "sdk_package": "datadog-api-client",
  "sdk_version": "2.62.0",
  "operation": "list_logs",
  "records_in_page": 5,
  "result": "page_received",
  "completeness": "not_yet_evaluated"
}
```

`page_received` and `not_yet_evaluated` are example labels, not Datadog-defined statuses.

Do not log bearer tokens, API/application keys, or full log responses in diagnostics just to check whether the SDK works. If deeper data is needed, collect the minimum within an explicit scope and timeframe.

Alerts should align with goals: job incomplete, missing data, authentication failure, or unclear write outcome. A properly handled exception may not carry the same impact as a job halting and dropping output.

When reporting bugs to SDK maintainers, provide version, runtime, operation, sanitized traceback, and a minimal reproduction example. Avoid putting secrets or customer data into public issues.

## 17. Exercises and Completion Record

### Exercise A: Identify the Right Library

A team wants to build reports from the Logs API but is looking at the Browser RUM SDK. Rewrite the library selection request: task, package, repository, release, and needed operation.

Explain why API namespace v2 is not an instruction to install a package with version 2.

### Exercise B: Assess Pinning Strength

For each declaration, state what is fixed and what can still vary:

| Declaration | Question to answer |
| --- | --- |
| `datadog-api-client` | Which SDK might be picked on the next install? |
| `>=2.62.0,<3` | Is there a single unique release yet? |
| `==2.62.0` | Are all transitive dependencies fixed yet? |
| Resolved dependency set | Are runtime and artifact recorded? |
| Digested artifact | Are config and backend API frozen? |

### Exercise C: Inspect the Read-Only Example

Cross-check the code snippet in Section 9 against the selected tag. Identify:

- Package name and import name.
- API namespace.
- How start time is passed via `_from`.
- Where site and credentials come from.
- What gets printed.
- Why one page does not prove the full query was read.

You do not need to call the API to answer the structural questions. If running an integration exercise, use your assigned account, data, and scope.

### Exercise D: Prepare an Upgrade

Draft a proposal from the baseline to a candidate release you verified yourself. Never fabricate version numbers or release changes. Record relevant changes, dependency diffs, contract checks, rollout criteria, and recovery artifact.

### Suggested Test Cases

| Case | Expected |
| --- | --- |
| Clean environment installs chosen set | Matches SDK and dependencies per manifest |
| Import required models | Succeeds on chosen runtime |
| Build request with valid fields | Serialization matches contract |
| Invalid field or enum | Error classified, not swallowed |
| Response with metadata | Adapter reads completeness and cursor properly |
| Missing credential or wrong site | Clear error, no secret printed |
| Swap in candidate SDK | Relevant contract suite passes or differences explained |
| Deploy old artifact | Job recovers per defined criteria |

These cases are test designs, not tests already run in the lesson.

### Handover Record Template

```text
TASK
Job and API operations actually used

LIBRARY
Package, repository, release/tag, and documentation

ENVIRONMENT
Runtime, OS/architecture, toolchain, and artifact

DEPENDENCIES
Direct pin, resolved/lock set per tool, hashes if applicable

CONFIGURATION
Site, identity type, retry/pagination policy
Do not record secrets

VERIFICATION
Import, models, request/response, errors, and business results

DEPLOYMENT
Scope, monitors/owners, stop triggers

RECOVERY
Baseline artifact and resources/output to reconcile

REMAINING
Limits and accountable owner
```

## 18. Reference Documentation

Official sources for locating SDKs and verifying environment pinning:

- [Datadog Libraries](https://docs.datadoghq.com/extend/community/libraries/): official and community libraries.
- [Python API client repository](https://github.com/DataDog/datadog-api-client-python): client source and links.
- [Release 2.62.0](https://github.com/DataDog/datadog-api-client-python/releases/tag/2.62.0): release used in examples.
- [PyPI 2.62.0](https://pypi.org/project/datadog-api-client/2.62.0/): metadata and distribution artifacts.
- [README at tag 2.62.0](https://github.com/DataDog/datadog-api-client-python/blob/2.62.0/README.md): release-specific config and utilities.
- [Logs example at tag 2.62.0](https://github.com/DataDog/datadog-api-client-python/blob/2.62.0/examples/v2/logs/ListLogs.py): model and operation names.
- [Changelog at tag 2.62.0](https://github.com/DataDog/datadog-api-client-python/blob/2.62.0/CHANGELOG.md): change history.
- [Python version specifiers](https://packaging.python.org/en/latest/specifications/version-specifiers/): constraint semantics.
- [pip Repeatable Installs](https://pip.pypa.io/en/stable/topics/repeatable-installs/): reproducible installations.
- [pip Secure installs](https://pip.pypa.io/en/stable/topics/secure-installs/): hash-checking and dependencies.
- [pip freeze](https://pip.pypa.io/en/stable/cli/pip_freeze/): limitations of recording installed packages.

Save package, release, dependency set, runtime, and artifact alongside verification evidence. Official SDKs reduce API communication boilerplate; managed environments and clear upgrade workflows keep automation running reliably.