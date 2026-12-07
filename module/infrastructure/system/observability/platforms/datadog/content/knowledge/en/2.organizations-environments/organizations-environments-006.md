# Checking product entitlements and availability by site

A guide introduces a very useful analytics feature, yet your account does not have the corresponding screen. One member can open the product page while another member is denied. An integration has sent data yet the expected results have not appeared. These symptoms can involve different layers of conditions and cannot be explained simply by "no permission yet."

When learning and deploying Datadog, distinguish **whether the product or feature is available on the site**, **whether the organization is entitled to use it under its provisioned scope**, **whether the user or program has permission to operate**, and **whether data has been configured properly**.

This lesson provides a verification workflow before relying on a product to build dashboards, alerts, or investigation procedures. It does not provide a list of currently available products or pricing; such details must be verified for the exact site, organization, and deployment time.

## 1. Learning objectives

After this lesson, you can:

- Separate product availability from commercial entitlements and account operational permissions.
- Check the exact site, organization, product, and feature needed.
- Distinguish an empty page due to missing data from an unentitled feature.
- Collect sufficient evidence for an administrator or support person to act on.
- Make grounded deployment decisions and clearly record unverified conditions.
- Identify changes that can affect cost, data, and operational workflows.

You should know that a Datadog site is the deployment matching the organization, while the `env` tag describes the application environment. You do not need admin privileges or real data generation to complete the exercises.

## 2. "Having the product" consists of multiple conditions

A product may be offered by Datadog yet not yet usable in a specific case. Separate verification into the following layers:

| Condition layer | Question to answer | Appropriate evidence |
| --- | --- | --- |
| Availability by site | Are the needed product and feature supported on this site? | Official documentation or official confirmation for the exact site and feature |
| Organization entitlement | Has the organization been provisioned the corresponding usage scope? | Subscription details, contract, trial, or confirmation from the person in charge |
| Operational permission | Does the user or program have permission to perform this action? | Role, effective permissions, scopes, or authorized test results |
| Technical conditions | Are specific versions, configurations, integrations, or instrumentation required? | Effective configuration and feature requirements |
| Data availability | Has matching data arrived and is it within queryable scope? | Sample data, source status, time range, and correct filters |

One satisfied condition does not replace the remaining conditions. For example, a site supporting a product does not mean the organization has been provisioned every capability of that product. An account having view permission does not mean data has been sent to the right organization.

### Distinguish two meanings of "entitlement / permission"

In this lesson:

- **Organization entitlement** refers to the product scope, plan, or agreement that the organization is entitled to use.
- **Operational permission** refers to the actions a user or program is permitted to perform.

A person having administrative permission over some configurations does not automatically make an unprovisioned product available. Conversely, an organization having a product does not mean every member is allowed to edit that product's configurations.

## 3. Identify the exact subject of verification

Before searching documentation or submitting a support request, write one sentence clearly describing the need:

```text
In which organization, on which site,
who needs to perform which action,
on which specific product and feature,
with which type of data?
```

Example:

```text
The operations team needs to view traces of order-api in production
in the e-commerce organization,
on the site used by the organization,
to investigate slow order-creation requests.
```

Saying "need to use APM" can still be too broad if the real need involves an add-on capability, a specific runtime, or a distinct collection method. Identify the exact feature and its technical prerequisites.

### Product, feature, and deployment method are three different dimensions

One product can consist of many capabilities. One feature may require a specific deployment method or version. Therefore, confirming "the product exists on the site" does not necessarily answer every project question.

Examples of phrasing questions more precisely:

- Instead of "do we have logs?", ask "which scope of log data and within which retention window can this user search?".
- Instead of "do we have APM?", ask "does the instrumentation flow for the runtime in use support the investigation action needed?".
- Instead of "do we have alerting?", ask "are the data type and monitor type needed supported and provisioned in this organization?".

These questions are examples of verification methodology, not a guarantee that every capability mentioned above shares the same provisioning scope.

## 4. Check site and organization first

If an account has multiple organizations, confirm which organization is selected. Same site and same service name do not mean same data or same product scope.

Record:

```text
Target organization:
Site:
UI domain currently in use:
Data environment to view:
User or program principal:
Time of verification:
```

When using the API, the endpoint must match the organization's site. A request sent to the wrong site can fail before you can verify product entitlements. If credentials from another organization are used, the result also cannot serve as evidence for the target organization.

Tags like `env:production` do not change the organization, do not change the site, and do not provision products. They are metadata for filtering or grouping data once data has entered the right scope.

### Do not choose a site based on another account's product menu

A sample account or tutorial may use a different site, organization, or entitlement conditions. Do not infer that creating an organization on another site will automatically resolve all differences.

If the need involves changing sites, you must evaluate the target organization, collection pipelines, historical data, configurations, and access permissions. That is a deployment decision with a broader scope than toggling a menu.

## 5. Check availability by site

Verification sources must fit the question and be current for the time of decision. Prioritize official product documentation, site availability details, release notes, or official confirmation applicable to the organization when needed.

When reading, look for:

- Is the specific site within the supported scope?
- Is it referring to the product in general or the exact feature needed?
- Is the feature generally available or subject to separate participation conditions?
- Are specific versions, platforms, runtimes, or collection methods required?
- Are differences across deployment methods described?

Do not use an introductory post or screenshot as sole proof for every site. Introductory content may not fully describe deployment conditions and scope.

### Record the date and scope of evidence

A useful conclusion has the form:

```text
Confirmed feature X for site Y,
per source Z, at time T,
with conditions A and B.
```

If a source does not clearly state the site or feature, record it as unverified rather than filling in "yes" by guesswork. Information about future plans is also not proof that a feature is ready for a system being deployed now.

This lesson does not provide a current availability matrix. Implementers must build a matrix based on current needs and evidence.

## 6. Check organization entitlement

Once you confirm the site supports the need, check what the actual organization has been provisioned. This information may require confirmation from someone with permission to view subscriptions, usage details, or contract owners.

Questions to clarify:

- Has this product or capability been provisioned for the organization?
- Is it in a trial period or experimental program?
- Are there any limits or usage conditions relevant to the need?
- What happens when that period or condition ends?
- Does enabling or expanding usage incur additional cost?

Do not equate "saw a start button" with "approved for use in production." An option in the UI may initiate a usage or commercial change, rather than proving the organization already meets all operational conditions.

### A trial is not a long-term operational commitment

If evaluating via a trial, clearly record duration, scope, and conditions. Dashboards, alerts, or on-call procedures relying on that feature may be affected when usage terms change.

Before placing it into a critical operational path, confirm the post-evaluation usage plan and contingency plan if not continuing. Do not wait until needed data or functionality disappears to determine who is responsible.

## 7. Check user or program permissions

UI access and API access are two streams that must be checked per the corresponding principal.

### UI users

Check the action to be performed, such as viewing data, editing configurations, or managing resources. Someone allowed to view dashboards may not be allowed to edit monitors; someone reading logs may not be allowed to change processing or retention configurations.

If a colleague can do it while you cannot, that is a clue about a difference in permissions or scope. Compare within the same organization, same resource, and same action before concluding.

Do not adopt an over-privileged account as a permanent configuration just to bypass errors. The goal is to identify needed permissions and grant them to the right principal according to work scope.

### Programs calling the API

Check the endpoint's authentication mechanism, the credentials' organization, the relevant principal, and required scopes or permissions. An API key accepted for data ingestion does not automatically grant permission to read or manage all resources.

If the API requires an application key, check both the principal's permissions and the key's scopes. Do not use a client token in place of management API credentials.

### Data permissions can be narrower than opening a page

A page may open while the dataset the user can view does not cover the source being searched. Therefore, check permissions on the relevant action and data scope rather than only checking login access.

Do not ask people to share secrets to compare permissions. Use principal names, role names, credential references, and redacted test outputs.

## 8. Check technical conditions and data

Once site, entitlement, and operational permissions are confirmed, continue checking the pipeline. An available product without data yet can still show an empty screen or integration instructions.

### Data path

```mermaid
flowchart LR
    A[Emission source] --> B[Collection / instrumentation]
    B --> C[Forwarding to right site]
    C --> D[Target organization]
    D --> E[Data processing and storage]
    E --> F[Query with appropriate permissions and filters]
```

Points to check:

- Is the source actually generating the desired data type?
- Do the Agent, SDK, or integration meet requirements?
- Is the effective configuration sending to the right destination?
- Are filters, sampling, or pipelines altering the data?
- Are the search time window, time zone, and tags right?
- Is the data still within the corresponding retention or query window?

For APM, the application needs appropriate instrumentation to generate the operations to observe. For logs, records may need to be collected and parsed in the right structure. For metrics, you need to understand names, units, and grouping. An organization having the product does not replace these tasks.

### A small test must answer a specific question

Choose an authorized sample source or data with an easily identifiable context and small enough to evaluate. Avoid sending sensitive data or expanding collection just to test an unclear assumption.

For example, to verify slow-request investigation capability, prove that you can find data for the right service and time window, inspect the needed operations, and pivot to related data if configured. Merely seeing the product name in the menu is not enough.

Do not treat a successful test send of one data type as proof for every other data type. Pipelines can have their own requirements.

## 9. Classify symptoms instead of guessing causes

| Symptom | Layers to check | Useful next evidence |
| --- | --- | --- |
| Product menu item not visible | Site, entitlement, user permissions, UI context | Organization, specific feature, availability source, and effective permissions |
| See a start or sign-up button | Entitlement and provisioning workflow | Subscription confirmation or evaluation conditions |
| Page opens but an action is denied | Action or resource permissions, API permissions if programmatic | Principal, action, scopes, and redacted error message |
| Page opens but has no data | Pipeline, time range, filters, data permissions | Source status and a sample of data with clear scope |
| Have metrics but no traces | APM prerequisites and trace pipeline | Instrumentation, forwarding hops, and actual trace data |
| Colleague can view it but you cannot | Permission or context difference | Compare same organization, same resource, and same time range |
| Feature exists in sample account but not in project | Different site, organization, entitlement conditions, or version | Cross-check each layer with current evidence |

Each row is a checklist of investigation directions, not a deterministic mapping from symptom to cause. One symptom can involve multiple factors simultaneously.

For example, a user both lacks view permissions and filters the wrong environment. Fixing one factor may not immediately make data appear, so verify after each change.

## 10. Investigation example: seeing metrics but no APM data

The operations team already sees CPU for machines running `order-api`, yet the APM page has no traces for the service. One member concludes that the site does not support APM.

This conclusion goes beyond available evidence. Receiving infrastructure metrics only proves one data stream is working.

### Step 1: precisely define the need

The team needs to see the execution path of `POST /orders` in production, in the identified organization, to find the operation causing latency.

### Step 2: confirm platform-level prerequisites

Check availability of the need on the site and the organization's entitlement. Then check whether investigators have the necessary permissions to view the related data.

If evidence is missing at a layer, clearly record what is missing. Do not skip that layer just because another member has experience with a different organization.

### Step 3: check instrumentation and sending path

Suppose the application does not yet have APM instrumentation integrated. In that case, metrics from the Agent cannot automatically substitute for request traces. Deploy the right instrumentation and forwarding flow before expecting to see request paths.

If instrumentation already exists, continue checking that the application sends to the right receiver, the receiver sends to the right site, and data is tagged with the right environment and service.

### Step 4: confirm practical usability

After appropriate configuration, use an authorized operation to generate sample data, then search by the recorded timestamp and context. Check whether the data has enough detail for the investigation question.

If traces exist yet lack the database operation needed for analysis, the result is "data present, lacking coverage for the need," not "all conditions completed."

This example shows why product entitlement must be separated from telemetry readiness.

## 11. Build a pre-deployment decision matrix

You can use the following table to summarize. Rows are templates to fill with evidence from the real system, not already-confirmed availability information.

| Specific need | Confirmed site | Org entitlement | Principal permissions | Data conditions | Conclusion |
| --- | --- | --- | --- | --- | --- |
| View metrics of service A | Fill source and date | Fill confirmation | Fill needed permissions | Data in right scope? | Ready / Conditional / Unverified |
| Investigate traces of operation B | Fill source and date | Fill confirmation | Fill needed permissions | Sufficient instrumentation? | Ready / Conditional / Unverified |
| Search logs for event C | Fill source and date | Fill confirmation | Fill needed permissions | Data still queryable? | Ready / Conditional / Unverified |

How to interpret conclusions:

- **Ready:** conditions for the specific need have been confirmed with appropriate evidence.
- **Conditional:** what needs to be completed, who is responsible, and how to verify afterward are known.
- **Unverified:** evidence is missing to conclude on at least one important layer.

Do not let blank cells be interpreted by default as "yes." When investment or deployment decisions are needed, clearly state confidence level and open conditions.

### Track evidence alongside conclusions

Each conclusion should record who verified, timestamp, source, and scope. Changes in site, organization, plan, principal, or collection method may invalidate part of older evidence.

You do not need to re-verify everything continuously. Identify which changes trigger a need to re-verify, such as before production deployment or after a significant change in permissions or products.

## 12. Prepare an actionable support request

An effective request should describe the need, symptoms, and what has already been checked:

```text
Organization and site:
Specific product / feature:
Action attempted:
User or program principal:
Related environment / service:
Verification timestamp and time zone:

Actual symptom:
Expected result:
Error type or message with sensitive info redacted:

Site availability confirmed:
Organization entitlement confirmed:
Principal permissions checked:
Pipeline and filters checked:

Appropriate evidence or reference ID:
Next point needing confirmation:
```

Do not send API keys, application keys, tokens, sensitive payloads, or unnecessary user data. If screenshots are needed, redact unrelated information and keep enough context to understand the symptom.

Saying "it doesn't work" does not help distinguish availability, permissions, and pipeline issues. A structured description reduces back-and-forth exchanges and reaches the right recipient.

## 13. Cost and operational changes

Checking information differs from enabling a product, starting a trial, changing retention, or expanding data collection. The latter actions can impact cost, access permissions, and outbound data volume.

Before an actual change, implementers need to know the assigned scope, owner, and verification criteria. Do not use "let's try and see if it works" as a reason to skip impact assessment.

In particular, expanding logs, increasing trace coverage, or adding many metric dimensions can increase data volume. Choose data according to investigation questions, keep appropriate retention, and monitor usage through product mechanisms.

A product that is technically available without a cost plan or operational ownership is not necessarily ready to become a critical system dependency.

## 14. Thinking practice exercise

A team wants to use a new analytics feature to investigate production errors. In one member's sample account, the feature is available. In the project organization, one person does not see the menu; another person can open the page yet sees no data.

Create a verification plan:

1. Rewrite the need using the specific feature name, action, site, and organization.
2. State the evidence needed to confirm availability by site.
3. Point out how to check the organization's usage scope and trial conditions if any.
4. State how to compare two people's permissions within the same scope.
5. List the data hops to check before concluding the feature is not working.
6. Fill one row of the decision matrix, clearly noting which cells are verified and which are missing.
7. Write a short support request containing no secrets.

A satisfactory answer does not treat the sample account as sufficient evidence for the project, does not conflate "menu not visible" with "no data," and specifies the next verification step for each layer.

## 15. Self-check

1. How does site availability differ from organization entitlement?
2. Why does having a product not mean everyone has permission to edit configurations?
3. Why is seeing a menu or start button not enough to confirm production readiness?
4. From which layers of causes can an empty screen originate?
5. When an API rejects an operation, what must be checked besides the API key?
6. Why must availability evidence record date and scope?
7. Should a "ready" conclusion be tied to a product in general or a specific need?
8. Why must enabling extra data to test a feature be evaluated for both cost and privacy?

Answer using the chain of verified conditions. This approach helps pinpoint exactly what is ready, what needs configuration, and what needs further confirmation from someone responsible.
