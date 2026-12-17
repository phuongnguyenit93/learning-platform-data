# Threat Actor Capability

## Lesson Objectives

After this lesson, learners will be able to:

- Explain threat actor capability and its role when estimating risk likelihood.
- Distinguish capability from motive, intent, opportunity, exposure, and system vulnerabilities.
- Identify capability aspects relevant to a specific information security scenario.
- Gather and evaluate evidence regarding an actor’s skills, tools, resources, access, and persistence.
- Rate capability using qualitative criteria while stating assumptions and confidence levels.
- Combine capability assessments with other factors to form a sound judgment on likelihood.

## 1. What Is Threat Actor Capability?

In information security risk assessment, **threat actor capability** is the ability of an actor to execute an action or generate a threat event within a specific context. Capability can come from knowledge, skills, experience, tools, infrastructure, budget, access rights, staffing, and coordination ability.

An actor can be an individual, group, organization, or someone inside the organization. Depending on the scenario, an actor may intend to cause harm, seek gain, experiment, sabotage, or commit an error. When analyzing a deliberate actor’s capability, examine whether they possess sufficient means and skills to execute the relevant method. For unintentional actors, capability may relate to technical proficiency, adherence to procedures, and working conditions.

Examples:

- A mass spammer may use off-the-shelf toolkits but lack the skills to breach a well-protected system.
- A cybercrime group may possess skills to deploy ransomware, command-and-control infrastructure, and ransom negotiation capabilities.
- An employee with legitimate administrative privileges may lack vulnerability-exploitation skills, yet existing access enables them to download large amounts of data.
- An operations contractor with high expertise and production access may accidentally make a configuration change causing disruption.

Capability must always be evaluated **in relation to the specific scenario and target**. An actor highly capable in email phishing may not be capable of exploiting a complex vulnerability in an industrial system. Do not attach one generic capability label to every activity of an individual or group.

## 2. How Does Capability Differ from Motive, Intent, and Opportunity?

These factors are interrelated but answer different questions:

| Factor | Question | Example |
|---|---|---|
| Capability | What can the actor do and what means do they have? | Possesses application exploitation skills, suitable tools, and ability to maintain access. |
| Motive | What reason or benefit does the actor have to act? | Financial gain, competition, retaliation, or political goals. |
| Intent | Does the actor plan to carry out the action in this context? | Has selected the organization as a target and prepared a campaign. |
| Opportunity | Does the actor have favorable access conditions or timing? | Internet-facing service, leaked credentials, or weak monitoring controls. |
| Vulnerability | What conditions can be exploited or worsen consequences? | Unpatched software, weak authentication, or overly broad permissions. |

An actor may have high capability without motive or intent to target the organization. Conversely, someone with strong motive but lacking skills and access may struggle to execute a complex scenario. Opportunity and system vulnerabilities also affect the likelihood that an attempt succeeds.

Therefore, **threat actor capability cannot serve as a sole proxy for likelihood**. Likelihood is a judgment of whether the entire scenario could occur within the assessment scope and timeframe. Capability is one input factor, especially useful when a scenario depends on an actor’s actions.

## 3. Components Making Up Threat Actor Capability

Depending on the scenario type, the assessment team can examine one or more of the following components.

### Knowledge and Skills

This is the understanding and ability to execute the steps required to create the event. Consider:

- Knowledge of operating systems, networks, applications, protocols, or business environments.
- Skills to develop, modify, or deploy malware and exploit tools.
- Ability to gather, analyze, and use target intelligence.
- Skills in phishing, social engineering, or exploiting human processes.
- Ability to sustain operations, overcome obstacles, and adapt methods when detected.

Do not infer skill merely from labels like “advanced hacker.” Look for evidence of behaviors, techniques, or operational outcomes relevant to the scenario.

### Tools and Infrastructure

Capability can be amplified by software, hardware, and infrastructure used by the actor, such as scanners, exploit kits, malware, command-and-control servers, anonymization services, stolen accounts, or automation platforms.

Some common tools can be used by both low-skill individuals and highly skilled groups. Observing a familiar tool is not enough to conclude the actor has high capability. Examine how the tool is configured, customized, combined, and operated.

### Resources and Coordination

Resources include time, funding, personnel, equipment, access, and ability to hire services. A multi-member group can divide reconnaissance, tool development, intrusion, persistence, and data processing. However, large scale does not automatically prove high capability in a specific technique.

### Access and Initial Position

Legitimate access can sharply reduce the technical requirements of a scenario. An employee with data-read rights can copy data using built-in features; a contractor with configuration-change rights can cause disruption without exploiting a vulnerability.

When assessing, distinguish an actor’s general capability from advantages granted by their position, account, or current access. Access rights are a condition of the scenario; do not lump every condition into a vague claim about capability.

### Adaptability and Persistence

An actor may alter tools, infrastructure, or approaches when defensive measures change. The ability to maintain operations, evade detection, recover after losing access, and coordinate multi-stage campaigns can increase the likelihood of scenario success.

These characteristics typically require evidence from multiple activities over time. One failed attempt is not enough to conclude an actor lacks adaptability; bypassing a control once is not enough to confirm broad high capability.

## 4. Actor Groups and Perspectives on Capability

The groups below are examples to aid analysis, not a fixed taxonomy. Actual capability can vary significantly among individuals within the same group.

| Actor Group | Potential Characteristics | Items to Verify |
|---|---|---|
| Opportunistic or low-skill actors | Use off-the-shelf tools, leaked passwords, or public guides. | Can the scenario be executed with simple tools; is the system directly exposed? |
| Organized cybercrime | May have specialization, infrastructure, role division, and financial motives. | Observed techniques, preparation level, resources, and ability to sustain campaigns. |
| Insiders | Possess process knowledge and legitimate access; may act intentionally or accidentally. | Permission scope, business familiarity, monitoring mechanisms, and data access. |
| Competitors or targeted actors | May focus on intelligence collection or impacting a specific target. | Familiarity with the organization, reachability, resources, and evidence of targeted activity. |
| Well-resourced groups | Can invest long-term, use specialized techniques, and coordinate multiple resources. | Evidence of techniques, operational timeframe, infrastructure, and relevance to the assessed organization. |

Do not assume a well-resourced actor group will target every organization. Assessments must consider objectives, context, industry, assets, and evidence of actor interest in the scope under review.

## 5. Assessing Capability by Scenario

Capability must be assessed for a specific scenario, not an actor’s general reputation. Follow this process:

### Step 1: Describe the Scenario and Required Actions

Write clearly what the actor needs to do, which asset is targeted, from what starting position, and what outcome is sought. Example: “The actor uses stolen credentials to access the admin portal, download customer data, and maintain access after the first login.”

A specific scenario clarifies which capabilities require review. Writing only “cyberattack” prevents the team from knowing whether to assess phishing, application exploitation, physical access, or insider privileges.

### Step 2: Identify Capability Requirements

List the knowledge, skills, tools, resources, and access needed to perform each stage. One scenario may require multiple capabilities: harvesting credentials, bypassing authentication, moving laterally, locating data, and exfiltrating data.

### Step 3: Gather Relevant Evidence

Prioritize evidence directly related to the scenario and assessment scope, such as:

- Logs and alerts of behaviors observed in the organization’s environment.
- Incident investigation reports or technical analysis findings.
- Threat intelligence on actor tactics, techniques, and procedures (TTPs).
- Evidence of tools, malware, infrastructure, or methods used.
- Results from testing, exercises, or defensive capability assessments.
- Information on access rights, accounts, roles, and related dependencies.

External information must be evaluated for reliability, timeliness, scope, and applicability to the organization. Reports on a group in another country or industry can be useful references, but do not prove that group is targeting the organization.

### Step 4: Compare Evidence Against Criteria

Match evidence against identified capability requirements. If the actor needs deep exploitation skills yet evidence only shows use of automated tools, there is insufficient basis to rate capability high for that scenario. If an insider holds existing access and can complete the action via legitimate functions, do not underrate capability simply because the action lacks complex technical steps.

### Step 5: Document Rating and Confidence

Record the capability rating, evidence, assumptions, information gaps, and confidence level. If there are multiple actor types or execution paths, assess each scenario or path separately before aggregating.

## 6. Reference Qualitative Scale for Threat Actor Capability

Organizations can use the following five-level scale to standardize communication. This is an illustrative scale; adapt it to asset types, industry, and scenarios.

| Level | Label | Capability Description in Scenario |
|---:|---|---|
| 1 | Very Limited | Can only perform simple actions with common means; lacks skills or access required for most steps of the scenario. |
| 2 | Limited | Can use off-the-shelf tools or guides; needs favorable conditions and struggles against controls or obstacles. |
| 3 | Moderate | Possesses appropriate skills and tools for main steps; can adjust some actions but faces limits against defenses or complex environments. |
| 4 | High | Possesses significant expertise, resources, or access; able to coordinate multiple steps, adapt methods, and bypass some defenses. |
| 5 | Very High | Possesses deep expertise, abundant resources, or special access advantages; able to execute complex campaigns, persist, and adapt across multiple defense layers. |

When using this scale, note:

- Level 5 does not mean the actor can bypass every safeguard.
- Level 1 does not mean the scenario cannot occur; simple actions can still succeed if opportunities are favorable or systems are exposed.
- Legitimate access can create capability to act without high technical skill.
- Capability levels must tie to specific actions and assets, not permanently to an actor group name.
- If information is lacking, record “insufficient data” or an estimated level with low confidence; do not default automatically to moderate.

## 7. How Threat Actor Capability Affects Likelihood

Likelihood is a judgment of how likely a scenario is to appear within a defined timeframe and context. Threat actor capability can alter the likelihood of completing certain steps, though the outcome also depends on motive, intent, opportunity, exposure, vulnerabilities, controls, and environmental conditions.

```mermaid
flowchart TD
    A[Specific risk scenario] --> B[Assess threat actor]
    B --> C[Capability: skills, tools, resources, access]
    B --> D[Motive and intent]
    A --> E[Opportunity and exposure]
    A --> F[Vulnerabilities and existing controls]
    C --> G[Likelihood judgment]
    D --> G
    E --> G
    F --> G
    G --> H[Map to likelihood criteria and record confidence]
```

For example, a group with high application-exploitation capability may not create high likelihood for an organization if there is no evidence of targeting intent and the application is not exposed. Conversely, a low-skill actor can still cause an incident if a public service has a severe misconfiguration and automated exploit tools are widespread.

In practice, the assessment team does not necessarily have to compute an arithmetic formula from capability, motive, and opportunity. If an internal methodology uses a scoring model, define weights, how missing data is handled, and consistency checks. Do not sum scores arbitrarily and treat the result as real probability.

Capability can also affect success severity once an actor begins acting. When estimating likelihood, specify whether the event being assessed is “attack attempted,” “successful intrusion,” or “data stolen.” These are distinct events and can carry different likelihood levels.

## 8. Practical Example: Actor Deploying Ransomware

An enterprise operates an order management system. Servers have several delayed patches; endpoint protection is active but does not yet cover some legacy servers. Daily backups remain connected to the internal network. The assessment team receives intelligence about ransomware campaigns targeting companies in the same industry.

### Scenario Description

> A cybercrime actor could use stolen credentials or exploit an unpatched server to breach the internal network, deploy ransomware, and encrypt order data along with network-connected backups, disrupting sales operations.

### Capability Assessment

The assessment team reviews the scenario requirements:

- Discover reachable servers and services.
- Use credentials or exploit a weakness to gain entry.
- Move laterally to data servers and backup appliances.
- Deploy malware across multiple systems.
- Disrupt recovery capability or maintain access long enough to cause impact.

Intelligence on industry campaigns shows commonly used tools and methods. However, the team must verify campaign relevance, observed techniques, and the actor’s ability to reach the enterprise’s systems. If evidence shows actors have suitable tools and multi-step coordination ability, capability can be rated Level 4 — High for this scenario. The rating must include intelligence sources and confidence.

### Combining with Other Factors

High capability does not automatically put likelihood at the highest level. The team also needs to examine:

- **Motive and intent:** Are there campaigns targeting the industry, partners, or similar organizations, or signs of direct targeting?
- **Opportunity:** Are servers reachable from the Internet; do leaked accounts or initial entry points exist?
- **Vulnerabilities:** Do delayed patches, under-protected servers, and network-connected backups enable the scenario?
- **Controls:** To what extent can network segmentation, monitoring, privilege restrictions, and recovery capability prevent or reduce success?

Suppose the assessment team has evidence of industry targeting, exposed servers, and incomplete coverage of several controls. Under the internal likelihood scale, the team may rate the scenario Level 4 — Likely within one year. This is an illustrative judgment based on assumptions; the organization must use actual data and criteria to confirm.

### Recording Results

| Field | Illustrative Content |
|---|---|
| Scenario | Ransomware breaches and encrypts order data and backups. |
| Actor capability | Level 4 — High for executing a multi-step campaign. |
| Capability basis | Intelligence on tools and techniques observed in industry campaigns; relevance to organizational environment needs verification. |
| Motive / intent | Campaigns targeting companies in the same industry; no direct evidence of specific targeting yet. |
| Opportunity / vulnerabilities | Servers with delayed patches; some servers lack full protection; backups network-connected. |
| Relevant controls | Endpoint protection, daily backups; coverage scope and recovery ability need verification. |
| Illustrative likelihood | Level 4 — Likely within one year, per assumed criteria. |
| Confidence | Medium; direct evidence of targeting intent is still missing. |

## 9. Evidence and Confidence Levels

Capability assessments often carry uncertainty because organizations cannot observe all actor activities. Evidence may be indirect, dated, or reflect only part of a campaign.

When reviewing evidence, ask:

- Which source did the information come from, and is that source reliable?
- Is the information recent and relevant to the scenario under assessment?
- Does the evidence describe observed behavior, inferred capability, or merely a general opinion?
- Do independent sources corroborate it?
- Has the actor carried out similar actions in environments with comparable characteristics?
- Are there conflicting data or gaps that must be documented?

Three reference confidence levels can be used:

| Confidence Level | Meaning |
|---|---|
| High | Multiple direct, recent, and relevant pieces of evidence exist; key sources are consistent. |
| Medium | Some relevant evidence exists, but assumptions remain or independent corroboration is missing. |
| Low | Information is mainly indirect, outdated, incomplete, or of unclear relevance to the scenario. |

Confidence is not the capability level. An actor may be estimated to have high capability while the confidence of that judgment is low due to scarce evidence. These two items must be recorded separately.

## 10. Common Mistakes When Assessing Threat Actor Capability

- **Judging by reputation:** Assigning high capability merely because an actor is famous or ran one large campaign. Check techniques and actions relevant to the scenario.
- **Equating capability with intent:** An actor having skills does not mean they want to or will target the organization.
- **Overlooking access rights:** Insiders can perform dangerous actions using legitimate rights despite lacking deep exploitation skills.
- **Underestimating common tools:** Low-skill actors can still cause incidents when automated tools exploit easily reachable weaknesses.
- **Assessing general capability instead of scenario-based capability:** Capabilities in phishing, application exploitation, and physical sabotage are different abilities.
- **Using outdated information:** An actor’s skills, tools, infrastructure, and operating methods can change.
- **Omitting confidence:** Presenting speculation as verified fact misleads decision-makers about certainty.
- **Treating capability score as likelihood score:** Capability is only one factor; combine it with opportunity, motive, vulnerabilities, and controls.

## 11. Applied Exercise

An organization provides online payment services. The security team discovers several customer support accounts have permission to query large volumes of transaction records. Support staff use single-factor authentication. Recently, the financial sector recorded phishing campaigns aiming to compromise employee accounts for customer data. There is no evidence yet that the organization is directly targeted.

**Requirements:**

1. Write a clear risk scenario stating asset, actor, action, and consequence.
2. Identify capabilities required to execute the scenario: phishing skills, tools, resources, access, or persistence.
3. Propose a five-level capability scale and rate the actor in this scenario.
4. Distinguish evidence of capability from evidence of motive, intent, and opportunity.
5. Identify information needed to increase assessment confidence.
6. Combine the factors to produce a likelihood level over a defined period; explain conclusion limitations.

**Analysis hints:**

- The actor can use phishing techniques and stolen credentials; broad query rights increase consequences if an account is compromised.
- Actor capability should be evaluated around account takeover and abusing support permissions, not solely system intrusion techniques.
- Industry campaigns indicate active operations and methods, but do not yet prove direct targeting intent against the organization.
- Evidence to review includes authentication status, login logs, permission scope, phishing alerts, threat intelligence reports, and awareness exercise results.
- The team must clearly state the time horizon, assumptions, confidence level, and conditions that could change the likelihood rating.

## Key Takeaways

- Threat actor capability is the ability to perform actions in a specific scenario based on skills, knowledge, tools, resources, and access.
- Capability differs from motive, intent, and opportunity; these factors jointly influence likelihood.
- Capability must be assessed against specific actions and assets based on relevant evidence.
- Rating scales need clear descriptions; capability level and judgment confidence must be recorded separately.
- High capability does not automatically equal high likelihood; low-skill actors can still succeed when opportunities are favorable or weaknesses are severe.
- Results must document evidence sources, assumptions, information gaps, and assessment date.

Assessing threat actor capability clarifies one part of likelihood in risk analysis. Combined with motive, intent, opportunity, vulnerabilities, and control effectiveness, organizations can make better-grounded likelihood judgments and identify priority measures.
