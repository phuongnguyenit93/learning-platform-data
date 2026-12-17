# Exposure Frequency

## 1. What Is Exposure Frequency?

**Exposure frequency** describes how often or for how long an asset, system, or process has the opportunity to come into contact with a threat source or condition that could lead to a risk scenario. In likelihood assessment, this information helps answer the question: within a defined period, how many opportunities exist for the situation to initiate?

For example, an administration portal exposed continuously to the Internet has a permanent exposure surface. A vendor account enabled only during approved maintenance windows has a more limited exposure duration. An employee who regularly receives external emails may encounter more opportunities for phishing contact than someone handling only internal mail.

Exposure frequency is an input to assessing likelihood. It does not by itself confirm that an incident will definitely occur, nor does it indicate how successful a harmful action will be. An asset may frequently come into contact with threats yet have strong controls; conversely, a rare exposure can still lead to severe consequences if protective conditions are weak.

In the **SECURITY_GOVERNANCE_RISK** module, exposure frequency helps the assessment team link asset usage context to scenario likelihood, thereby reviewing risk appetite, selecting controls, assigning ownership, and retaining evidence for decision-making and audits.

## 2. Understanding the Right Unit of Exposure

To assess frequency meaningfully, you must first define **what one exposure is** for the scenario under review. This unit can be:

- One login or one access session.
- One transaction, API request, or external connection.
- One email or file received from an untrusted source.
- One data-sharing event with a partner.
- One vendor remote support session.
- One transport of a device or backup medium outside a controlled area.
- One duration during which a service is reachable from a public network.

The unit must align with the scenario’s occurrence mechanism. When assessing account compromise via phishing emails, the count of external emails or user interactions with suspicious content may be more useful than how often employees open an internal app. When assessing exploitation of an Internet-facing service, how long the service is reachable and how many attack requests are observed are two distinct data points and must be recorded separately.

There is no single universal exposure unit for all risk types. The organization must describe the unit, counting method, asset scope, and measurement period so others can understand and repeat the assessment.

## 3. Distinguishing Exposure Frequency from Related Concepts

The following concepts are related, but not synonymous:

| Concept | Meaning | Example |
|---|---|---|
| Exposure frequency | How often or how long an asset is in a condition with opportunity to contact a threat source | Admin portal is reachable from the Internet all day; remote support sessions occur 4 times per month |
| Threat event frequency | The frequency at which threat events actually occur or are initiated as defined by the methodology | 300 scans or unauthorized login attempts occur in one month |
| Vulnerability | A condition allowing a threat to cause impact or worsen impact | Lack of MFA, unpatched software, overly broad access permissions |
| Probability of success | The likelihood that a harmful action succeeds during a single contact or attempt | A single attempt can compromise an account if the password is weak and MFA is absent |
| Incident frequency | The frequency of actual confirmed incidents occurring within a time period | 2 confirmed unauthorized access incidents occurred during the year |
| Likelihood | An overall judgment of how likely the risk scenario is to occur within the assessment horizon | Likelihood of data exposure is rated High over 12 months |

In some quantitative methodologies, terminology and model structures may differ. Some methods treat the number of threat-actor contacts with an asset as part of threat event frequency; others separate exposure opportunity, actor action, and probability of success into distinct variables. Therefore, use definitions approved by the organization and avoid adding or multiplying quantities with overlapping meanings.

### 3.1. Exposure Does Not Equal Incident

A server may be exposed to the Internet for 365 days, yet that does not mean it suffered 365 incidents or was certainly compromised. Reachable duration describes the contact condition; malicious request counts describe threat-source activity; successful exploitation counts describe outcomes. These three pieces of information support different parts of the assessment.

Similarly, an employee receiving 100 external emails does not mean there were 100 phishing emails. Distinguish total contacts from contacts carrying characteristics relevant to the scenario, such as spoofed emails, suspicious attachments, or malicious links.

### 3.2. Exposure Does Not Inherently Indicate Vulnerability Level

High frequency does not necessarily mean weak controls. A service portal may receive millions of legitimate requests while remaining well protected. A rarely accessed server can still be easily exploited if a privileged account is exposed. Assessments must evaluate frequency alongside vulnerabilities, controls, actor capability, and consequences.

## 4. Common Forms of Exposure in Information Security

### 4.1. Exposure via Network Reachability

Assets can come into contact with threat sources via the Internet, partner networks, internal networks, VPNs, administrative connections, or API interfaces. Consider:

- Where the service can be accessed from and during what times.
- How many addresses, ports, APIs, or administrative interfaces are exposed.
- Whether access is open permanently or only during operational windows.
- Whether the service is segmented and restricted by identity, device, or network address.
- Whether temporary configuration changes have expanded the exposure surface.

Example: A public online booking API available 24/7 has continuous exposure duration. Rate limiting, authentication, traffic filtering, and monitoring reduce the chance of successful exploitation, but do not change the fact that the API remains reachable from the Internet.

### 4.2. Exposure via Users and Messages

Users can be exposed to emails, messages, phone calls, documents, USB devices, or support requests from external sources. Frequency can be estimated through the number of messages received, interactions, file downloads, or requests requiring verification.

Example: The finance department receives many invoices and payment requests daily. The volume of external messages creates numerous opportunities for a fraudulent request to enter the workflow. Controls for payee verification, confirming bank account changes through an independent channel, and email filtering affect the likelihood that a single exposure leads to an erroneous payment.

### 4.3. Exposure via Third Parties

Vendors, partners, and support teams can access organizational data or systems on maintenance schedules, support requests, or integration connections. Record session counts, duration, permission scope, access timing, and approval conditions.

Example: A software vendor has remote support access four times a month, each session lasting two hours. These are the session counts and durations to track. If the support account remains enabled permanently and can log in at any time, actual exposure duration is broader than the sessions actually used.

### 4.4. Exposure via Data and Sharing Activities

Data can be shared via links, APIs, email, mobile devices, repositories, or backups. Frequency can be measured by number of shares, recipients, exports, or link validity duration. Be careful to distinguish the number of sharing actions from the number of people able to access the same dataset.

### 4.5. Physical and Environmental Exposure

Equipment, paper records, storage media, or server rooms can be exposed to theft, damage, physical access, or environmental events. Units may include the number of shipments, visitor entries into restricted zones, maintenance visits, or hours equipment spends outside controlled areas.

## 5. Factors That Alter Exposure Frequency

Exposure frequency is influenced by how the organization operates its assets and how threat sources can reach them. Common factors to consider include:

1. **Public visibility:** Internet-facing services typically have different reachability conditions than systems connected only via private networks.
2. **Activity volume:** Transaction counts, users, emails, connection sessions, or shares can increase the number of opportunities.
3. **Operating hours:** Systems running 24/7, in shifts, or only during maintenance windows have different exposure durations.
4. **Number of touchpoints:** More APIs, accounts, vendors, or sharing channels can expand the contact surface.
5. **Seasonality:** Sales campaigns, financial close periods, recruitment, or peak seasons can drive up activity volume.
6. **Architecture and configuration changes:** New deployments, temporarily opened ports, partner integrations, or permission changes can cause sudden spikes in exposure.
7. **Access control rigor:** Authentication, network restrictions, session approvals, and segmentation can narrow the effective number of contact opportunities for a specific threat source.
8. **Actor behavior and capability:** Some threat sources actively scan for targets continuously; others appear only under specific circumstances.

Not every factor changes exposure counts in the same way. For example, MFA typically reduces the likelihood of unauthorized login once a contact opportunity occurs, but does not necessarily reduce how often the service receives Internet requests. When documenting an assessment, state clearly whether a factor affects frequency, probability of success, or impact severity.

## 6. How to Measure and Estimate Exposure Frequency

### Step 1. Identify the Scenario and Asset

Start with a specific scenario. Identify the asset, threat source, occurrence path, and consequences. A single asset may have multiple exposure types; measure per scenario under review rather than assigning one generic frequency to the entire asset.

### Step 2. Choose the Exposure Unit

Select a unit reflecting meaningful contact opportunity: login session, suspicious email, remote support session, API request, sharing event, or hours the service is reachable. Clearly specify the counting method so one team does not count by session while another counts by day.

### Step 3. Define Scope and Measurement Period

State the system, environment, user group, location, and timeframe clearly. For example, “number of remote support sessions in the production environment per month” is more specific than “vendor accesses frequently.”

If data is collected over 30 days but needs to assess 12 months, consider seasonality, load changes, downtime, and representativeness of the observation window. Do not simply multiply one month’s figures by twelve if activity has seasonal patterns or changing trends.

### Step 4. Collect Data

Data sources may include:

- Authentication, VPN, firewall, proxy, API gateway, and identity management logs.
- SIEM, intrusion detection systems, WAF, and traffic monitoring platforms.
- Email logs, mail gateways, anti-phishing systems, and user reports.
- Service management systems, maintenance schedules, vendor support logs, and access approvals.
- File-sharing logs, DLP, collaboration platforms, and data management systems.
- Physical zone entry/exit records, equipment shipping logs, and physical asset inventories.

Assess data quality: log scope, retention period, time zones, duplicate events, service accounts, automated traffic, logging outage gaps, and ability to distinguish legitimate from suspicious activity.

### Step 5. Calculate Frequency in the Chosen Unit

For discrete events, you can calculate:

\[
\text{Exposure frequency} = \frac{\text{Number of exposures in period}}{\text{Length of observation period}}
\]

Example: With 48 remote support sessions over 12 months, the observed frequency is 4 sessions per month. If each session averages 90 minutes, total access session duration is 72 hours per year. Record both session count and duration because they reflect two different dimensions.

For continuous exposure states, you can record the proportion of time the asset is in a reachable state:

\[
\text{Exposure time ratio} = \frac{\text{Time in exposed state}}{\text{Total time in period}} \times 100\%
\]

Example: A service reachable from the Internet for 8,400 hours out of an 8,760-hour year has an exposure time ratio of approximately 95.9%. This metric describes reachability over time; it does not mean there were 8,400 independent attacks.

### Step 6. Analyze Trends and Outliers

Compare by day, week, month, season, environment, and asset group. Look for abnormal spikes, new accounts or vendors, extended access windows, and configuration changes. If metrics shift sharply, determine whether it reflects an actual operational change, a collection error, or a risk indicator.

### Step 7. Interpret Alongside Other Factors

Place frequency next to vulnerabilities, actor probability of success, controls, and impact. Clearly record which factors drive likelihood up or down. Do not use exposure frequency alone to conclude the overall risk level.

## 7. Qualitative Classification Scale for Exposure Frequency

When data is insufficient for detailed metrics or when communicating across multiple teams, an organization can use a qualitative scale. The table below illustrates discrete exposure event frequency per month; adjust according to asset type and measurement unit.

| Level | Label | Illustrative Description |
|---|---|---|
| 1 | Very Low | None recorded or only one rare exposure opportunity during the period; requires special conditions to appear |
| 2 | Low | A few exposure opportunities during the period; activity does not occur regularly |
| 3 | Medium | Exposure opportunities occur periodically or weekly; predictable based on operations |
| 4 | High | Exposure opportunities occur most days or multiple times per day |
| 5 | Very High | Continuous exposure or very many opportunities every day for most of the time |

These descriptions are not universal thresholds. One administrative access session to a critical system may matter more than thousands of public requests blocked by a WAF. Therefore, frequency scales should accompany the criticality of the exposure unit and the specific scenario.

For continuous exposure, organizations should use a duration or time-ratio scale rather than trying to convert every minute into an event count. For example, “continuously reachable” is a time state; “unauthorized login attempts per day” is the frequency of threat-source activity. These two metrics must be reported separately.

## 8. Combining Exposure Frequency with Likelihood

Exposure frequency helps describe the number of opportunities, but how likely an opportunity is to lead to a harmful event also depends on other conditions:

- Does the threat source actually appear during that opportunity?
- Does the actor have the appropriate motive, capability, and access?
- Does a vulnerability exist and can it be exploited?
- Do preventive controls block the action?
- Do detective and response controls limit how far consequences develop?

For example, a public API may receive millions of legitimate requests per month. A large number does not automatically prove there are millions of successful exploitation opportunities. Separate normal traffic, suspicious requests, attack attempts, exploitable vulnerabilities, and confirmed incidents.

### 8.1. Illustrative Model with Discrete Opportunities

If a scenario has \(n\) similar exposure opportunities in a period, and the probability of a harmful event occurring per opportunity is \(p\), the likelihood of at least one event occurring can be illustrated as:

\[
P(\text{at least one event}) = 1 - (1-p)^n
\]

For example, assuming 20 access sessions in a period and a 1% probability that a session leads to a harmful event, the likelihood of at least one event under an independence model is:

\[
1-(1-0{,}01)^{20} \approx 18{,}2\%
\]

This is a mathematical illustration only. The formula assumes opportunities are independent, share the same probability, and are consistently defined. In practice, sessions may depend on one another, share a common vulnerability, or have probabilities that shift over time. If no data exists to estimate \(p\), do not invent a number and treat the output as real probability. You can use this relationship to understand that more opportunities can increase cumulative likelihood, and still assign a qualitative level based on evidence.

### 8.2. Continuous Exposure and Frequency Models

For always-reachable assets, do not divide time into thousands of artificial units and treat each unit as an independent opportunity. You can separately describe exposure duration, how often threat sources contact or attempt actions, and control success rates. Quantitative event-rate models should only be used when statistical assumptions and data are suitable.

## 9. Real-World Examples

### 9.1. Vendor Remote Support Sessions

**Context:** A software vendor is granted remote support access to an order-processing system. Each session requires a ticket, internal approval, and an account with MFA. However, the support account remains enabled outside maintenance hours.

**Scenario:** If the support account is compromised or misused, an unauthorized person could access servers, view data, or disrupt the service.

**Observed data over 6 months:**

| Metric | Illustrative Value |
|---|---:|
| Recorded support sessions | 30 sessions |
| Average sessions per month | 5 sessions |
| Average duration per session | 2 hours |
| Total session duration | 60 hours |
| Support account can log in outside sessions | Yes |

Support usage frequency is 5 sessions per month, but actual exposure time is broader because the account can still log in outside approved sessions. The assessment team needs to inspect account enable/disable status, login logs, permission validity windows, connection sources, and revocation workflows. Appropriate measures may include just-in-time access, per-session approval, recording or logging privileged activity, and alerts for out-of-window logins.

### 9.2. Phishing Emails Targeting the Finance Department

**Context:** The finance department receives an average of 1,200 external emails per month, of which filtering flagged 36 with phishing indicators. Users reported 8 emails and clicked links in 2 instances, though no erroneous payments were recorded.

For the scenario “an employee is tricked into providing credentials via a phishing email,” external email count is the broad contact opportunity; 36 suspicious emails are the more directly relevant group; 2 link clicks are interactive behaviors requiring investigation. Do not use 1,200 emails as the attack count or treat 2 clicks as 2 account-compromise incidents.

The team should examine authentication logs, URL analysis results, credential entry checks, MFA effectiveness, reporting workflows, and email handling. High exposure frequency can be controlled through mail filtering, independent-channel transaction verification, MFA, training, and rapid reporting mechanisms.

### 9.3. Public API of a Booking Service

**Context:** An online booking service API is continuously available over the Internet. In 30 days, the system recorded 9 million legitimate requests, 45,000 requests blocked by WAF, and 600 attempts to access administrative endpoints from unauthorized sources.

These three metrics describe three different types of activity. The 9 million legitimate requests reflect usage volume; 45,000 blocked requests reflect activity rejected by filters; 600 unauthorized administrative endpoint attempts are a signal more directly relevant to an unauthorized access scenario. Analyze sources, timing, accounts, automation signs, control bypass possibilities, and application logs to assess likelihood.

A public API has a nearly 100% exposure time ratio if operating continuously. This ratio does not replace measuring attack attempts or exploitation success probability.

## 10. Controls That Can Affect Exposure

Controls can reduce the number of contact opportunities, narrow exposure duration, or reduce the likelihood that an opportunity leads to an event. Distinguish the objective of each measure:

| Control Group | Potential Effect | Evidence to Examine |
|---|---|---|
| Network access restrictions, allowlists, VPN, and segmentation | Narrows sources that can reach the asset | Firewall rules, network diagrams, connectivity test results across zones |
| Just-in-time access | Reduces time an account or session holds access | Grant/revoke logs, approval expiry, session logs |
| MFA and strong authentication | Reduces compromise likelihood when a login opportunity occurs | MFA policy, coverage reports, authentication logs, and exceptions |
| WAF, rate limiting, and traffic filtering | Blocks or reduces some malicious requests; can throttle exposure rate | Configurations, block logs, alerts, and test results |
| Payee and payment request verification procedures | Reduces likelihood that a spoofed email leads to harmful action | Approval records, verification calls, transaction logs |
| Sharing limits and link expiration | Reduces who can access and how long data remains exposed | Sharing settings, link lists, access logs, and reviews |
| Monitoring and alerting | Increases detection capability; does not necessarily reduce initial opportunities | Alert rules, handling times, event records |

A detective control may not reduce exposure frequency, but can reduce how long an attacker operates or limit consequences. During re-assessment, identify which variable the control impacts and ensure evidence demonstrates effectiveness.

## 11. Monitoring Changes and Warning Metrics

Exposure frequency can shift as the organization expands services, adds users, connects new partners, or modifies configurations. Track metrics suited to the scenario, for example:

- Third-party access sessions per month and percentage of unscheduled sessions.
- Number of privileged accounts able to log in permanently.
- Number of critical APIs or services exposed on the Internet.
- Proportion of time critical services are reachable from public networks.
- Number of suspicious emails and user interactions with suspicious content.
- Number of active data-sharing links and average link lifespan.
- Number of equipment or backup transports outside controlled zones.

Each metric needs a definition, owner, data source, update frequency, scope, and alert threshold. Thresholds must be based on baselines, criticality, and risk appetite; a single generic number should not be applied to all systems.

When a metric crosses a threshold, investigate the cause and decide on action. For instance, increased support sessions may stem from an approved upgrade or from anomalous vendor access. Raw counts alone do not explain context.

## 12. Roles and Responsibilities

- **Risk owner:** Defines the scenario, scope, and appropriate exposure unit; reviews results and decides treatment within authority.
- **Asset or service owner:** Provides information on asset usage, operating hours, access channels, and criticality.
- **Operations and platform administration team:** Provides logs, configurations, access metrics, and change information.
- **Information security team:** Analyzes threat sources, suspicious activity, vulnerabilities, and control effectiveness.
- **Vendor or process owner:** Provides support schedules, approval records, contracts, and third-party access conditions.
- **Control owner:** Confirms measures are implemented, operating, and backed by evidence.
- **Risk governance team:** Maintains definitions, measurement guidance, classification scales, and aggregation methods.

The risk owner is accountable for risk conclusions; operations or control owners are responsible for the accuracy of data and controls under their management. Record data providers and verifiers when results inform major decisions.

## 13. Recording Exposure Frequency in the Risk Register

A record should store enough detail for others to understand how frequency was measured, within what scope, and with what limitations. The following illustrative structure can be used:

```yaml
risk_id: RSK-THIRD-PARTY-ACCESS-01
scenario: Unauthorized access via vendor remote support account
asset: Order processing server
exposure_source: Vendor remote support connection
exposure_unit: Support session opened or able to be opened
observation_period: 6 months
observed_exposures:
  approved_sessions: 30
  average_sessions_per_month: 5
  average_session_duration_hours: 2
  total_session_duration_hours: 60
continuous_access_condition: Support account remains enabled outside approved sessions
data_sources:
  - VPN logs
  - Privileged access management system logs
  - Support request tickets
exposure_frequency_rating: Medium
rating_basis: 5 support sessions per month; time account can log in must be assessed separately
related_factors:
  - Support account has MFA
  - Access sessions require approval
  - Access does not automatically expire outside sessions
data_quality: Medium
assumptions:
  - VPN logs cover all support connections
  - Duplicate sessions have been removed
limitations:
  - Duration when account can log in outside sessions not yet fully determined
risk_owner: Order processing service owner
control_owners:
  - Privileged access management team
  - Vendor management contact
review_trigger:
  - Change in remote support permissions
  - Spike in session count
  - Detection of logins outside approved windows
```

The “Medium” rating in this example illustrates recording format only, not a conclusion for every service. In practice, organizations must apply approved scales, actual data, and verified log scope.

## 14. Common Mistakes When Assessing Exposure Frequency

| Mistake | Why It Distorts Results | How to Fix |
|---|---|---|
| Failing to define the exposure unit | Teams end up counting different things | Define one exposure and its counting rule per scenario |
| Confusing legitimate traffic with attack attempts | Overestimates or mischaracterizes threat opportunities | Classify legitimate, suspicious, blocked, and confirmed requests |
| Treating always-open services as continuous incidents | Confuses exposure conditions with risk events | Record reachable duration separately from attempt and incident counts |
| Using short-term metrics to represent a full year | Ignores seasonality and operational changes | Check representativeness and document extrapolation assumptions |
| Treating approved sessions as total reachable time | Ignores accounts or permissions active outside sessions | Measure both actual sessions and how long permissions remain usable |
| Using exposure count in place of success probability | Equates opportunity with outcome | Assess vulnerabilities, controls, and probability of success separately |
| Failing to deduplicate events | Counts one event multiple times across multiple log sources | Standardize event IDs, timestamps, and consolidation rules |
| Ignoring log gaps | Concludes low frequency because the system failed to log | Document coverage, retention, and data confidence |
| Failing to update after changes | Uses old frequency for new architectures or processes | Review when adding assets, access channels, vendors, or changing configs |

## 15. Practice Exercise

An e-commerce company uses an external vendor to operate its customer care platform. Over the past three months:

- The vendor support team opened 18 approved remote access sessions.
- Each session lasted an average of 90 minutes.
- The support account can still log in outside approved sessions.
- VPN logs recorded 4 additional unscheduled login attempts, of which 2 were denied and 2 require further investigation.
- The account has MFA, but access permissions do not automatically expire.

Complete the following tasks:

1. Identify the risk scenario and an appropriate exposure unit.
2. Calculate the average monthly sessions and total access session duration over three months.
3. Explain why approved session counts do not fully reflect exposure duration.
4. Distinguish the 4 unscheduled login attempts from confirmed unauthorized access incidents.
5. Propose additional data needed to assess frequency and confidence.
6. Propose controls, accountable owners, and warning metrics to monitor.

**Analysis hints:** There are an average of 6 approved sessions per month. Total session duration is 18 × 1.5 = 27 hours over three months. However, since the account can log in outside sessions, measure how long permissions persist, authentication logs, and denied or unclear connections. Four unscheduled logins are four authentication events to analyze; two denied attempts are not successful accesses. The remaining two require investigation before concluding. Controls can include just-in-time access, automatic post-session revocation, on-demand approval, out-of-schedule login monitoring, and periodic permission reviews. The risk owner is the service owner; control owners can be the privileged access management team and vendor management contact.

## 16. Pre-Use Checklist for Exposure Metrics

- [ ] Risk scenario and related assets have been identified.
- [ ] Exposure unit is meaningful for the scenario’s occurrence mechanism.
- [ ] Measurement scope and period are clearly documented.
- [ ] Opportunity counts, exposure duration, actor attempts, and actual incidents are distinguished.
- [ ] Data sources, coverage, and log gaps have been checked.
- [ ] Duplicate events and irrelevant traffic have been handled.
- [ ] Seasonality and operational changes have been considered.
- [ ] Frequency is interpreted alongside vulnerabilities, controls, and probability of success.
- [ ] Assumptions, limitations, and confidence are recorded.
- [ ] Risk owner and control owner have confirmed information within their responsibility.
- [ ] Monitoring thresholds and re-assessment triggers exist when exposure changes.

## 17. Conclusion

Exposure frequency describes how often or for how long an asset is in a condition with the opportunity to contact a threat source. To use it properly, an organization must define the scenario, exposure unit, scope, and measurement timeframe; collect verifiable data; distinguish contact opportunities from attack attempts and incidents; and then interpret it alongside vulnerabilities, controls, and probability of success. When frequency is recorded consistently with clear ownership and supporting evidence, the results provide a firmer basis for assessing likelihood, identifying response measures, and tracking changes in the risk governance register.
