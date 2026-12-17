# Evidence Timestamp

An evidence timestamp is information recording the point in time at which an event occurred, was observed, collected, received, processed, verified, or stored. In information security governance, timestamps place evidence into proper chronological context, reconstruct event sequences, verify control execution, and prove an action took place within the timeframe under review.

Within the **SECURITY_GOVERNANCE_RISK** module, timestamps are a vital attribute of control evidence. A record with accurate content but unclear timing, time zone, clock source, or collection method can be difficult to use to prove timely control execution. Conversely, a timestamp appearing accurate to the millisecond is still unreliable if the source clock is skewed, the data can be altered, or the recorded time does not reflect the event being proven.

A sound evidence record must clarify **which point in time is recorded, which clock generated it, how accurate and reliable the timestamp is, whether the data was preserved, and how an assessor can verify it**.

## 1. What Role Does a Timestamp Play in Evidence?

Timestamps provide temporal context enabling assessors to understand when an action or state was recorded. They help answer:

- When did the event or control activity occur?
- When was the evidence collected and placed into the repository?
- Does the evidence fall within the proper assessment period?
- Was the action performed before the deadline or after approval?
- Can records from multiple systems be reconciled along a single timeline?
- Was the evidence created, modified, exported, or verified after the declared time?
- Can the event sequence be reconstructed during an investigation or audit?

For example, an organization needs to prove that a terminated employee's access was revoked on time. A report showing only the current account status as `Disabled` does not show when the account was revoked. Logs must show when termination notice was received, when the revocation request was raised, when the system executed it, and when the result was verified.

Timestamps also support verifying control timeliness. A patch deployed past the required deadline can still serve as evidence of corrective action, yet the timestamp shows the control was late and must be evaluated against the corresponding criteria.

## 2. Distinguishing Time Milestones in the Evidence Lifecycle

An event may pass through multiple systems and processing steps. A single generic timestamp field should not represent all milestones.

Common milestones:

| Milestone | Meaning | Example |
|---|---|---|
| Event time | Time the actual event was recorded by the source system | User logged in at 09:15 |
| Observed time | Time a sensor or tool observed the event | EDR detected behavior at 09:15:03 |
| Collected time | Time a person or tool collected the evidence | Staff exported logs at 10:05 |
| Ingested/received time | Time the system received the data | SIEM received the log at 09:15:05 |
| Processed time | Time the data was analyzed or transformed | Correlation rule ran at 09:16 |
| Exported time | Time the export for review was generated | Report exported at 11:30 |
| Verified time | Time the reviewer inspected or verified | Sample check completed at 14:00 |
| Stored time | Time the evidence was saved into the record repository | Record stored at 14:12 |

These milestones may be separated by milliseconds or days. For example, a log is created on a server in the morning yet collected only at the end of the day. Looking solely at collected time could mislead an assessor into thinking the event occurred at collection time.

When designing records, document the meaning of each field. Avoid ambiguous names like `time`, `date`, or `timestamp` without accompanying definitions.

## 3. Event Time and Processing Time

Two concepts often confused are event time and system processing time.

**Event time** is when an event occurred or was recorded by the source. **Processing time** is when a system processes that record. In distributed systems, processing time can lag behind event time due to network delays, queues, disconnections, or batch processing.

Example:

- Server logs login at 08:30:00.
- Agent forwards log at 08:30:02.
- SIEM ingests log at 08:30:04.
- Detection rule analyzes it at 08:31:10.
- SOC analyst opens alert at 08:35:00.

If a report records only when the alert was opened, readers may misjudge detection and response times. Distinct milestones must be kept to measure latency and verify SLAs.

For control evidence, choose the milestone matching the audit question. When checking access review execution, event time may be when the reviewer confirmed; collected time is when the record was gathered; verified time is when the auditor verified the evidence.

## 4. A Timestamp Does Not By Itself Prove an Event is True

A timestamp is merely time data generated or attached by a source. It does not by itself prove event content is accurate, the data source is trustworthy, or the record is unaltered.

A record may have a syntactically valid timestamp yet remain unreliable if:

- The source system's clock is skewed.
- Users or administrators can alter system time.
- Logs can be modified or deleted without leaving a trace.
- The timestamp was assigned upon data ingestion rather than event occurrence.
- Time zones were omitted or misconverted.
- Data was copied from an unknown origin.
- The collection tool did not record extraction time and method.

Therefore, timestamps must be evaluated alongside provenance, integrity, access controls, audit logs, collection methods, and chain of custody.

## 5. UTC, Time Zones, and Time Representation

Systems may run across multiple countries, geographic regions, or cloud environments. For reconciliation, the organization needs clear time representation conventions.

UTC (Coordinated Universal Time) is a common reference time standard for storage and cross-system exchange. When writing UTC timestamps, the trailing `Z` indicates an offset of `00:00`.

Example:

~~~text
2026-12-03T02:15:30Z
~~~

Equivalent time in Vietnam time zone UTC+07:00:

~~~text
2026-12-03T09:15:30+07:00
~~~

Both strings represent the exact same instant. Writing only `09:15:30` without a time zone leaves readers unable to know whether it is Vietnam time, UTC, or server local time.

Conventions to apply:

- Store standardized timestamps in UTC where systems and formats permit.
- Preserve source offset or time zone when original context traceability is needed.
- Display local time to users in a defined time zone.
- Do not strip time zone information when exporting reports or exchanging files.
- Document formats and conversion rules in operational documentation.

For multi-time-zone systems, also store time zone identifiers such as `Asia/Ho_Chi_Minh` if business logic requires interpreting local calendars. A fixed offset indicates the difference at one point in time, whereas a time zone name supports historical or local time-change rules.

## 6. Recommended Timestamp Formats

Formats should be unambiguous, machine-parseable, and avoid confusing notations.

ISO 8601 is a family of standards for representing dates and times. RFC 3339 defines a timestamp profile commonly used in Internet data exchange.

Example UTC timestamp:

~~~text
2026-12-03T02:15:30Z
~~~

Example with offset:

~~~text
2026-12-03T09:15:30+07:00
~~~

Example with fractional seconds:

~~~text
2026-12-03T02:15:30.456Z
~~~

Avoid ambiguous date formats like `03/12/26`, which can be read as December 3 or March 12 depending on convention. Use four-digit years and year-month-day order in exchanged data.

If using Unix epoch, explicitly state the unit:

~~~text
1796264130       # epoch seconds
1796264130456    # epoch milliseconds
~~~

Epoch values do not by themselves indicate which time zone the user is viewing in. Systems must define units, precision, and conversion rules.

## 7. Precision, Accuracy, and Reliability

These three concepts must be distinguished:

- **Precision:** the level of detail a timestamp can represent, e.g., to seconds, milliseconds, or microseconds.
- **Accuracy:** how close the recorded time is to a reliable reference time.
- **Reliability:** the degree to which the timestamp can be relied upon in a specific context, considering clock source, synchronization method, edit permissions, and supporting evidence.

For example, a system logs time to microseconds yet its clock drifts 90 seconds from UTC. The timestamp has high precision but low accuracy. Conversely, a device logging only to the second yet well-synchronized and protected may be sufficiently reliable for proving a review occurred on a given day.

Do not infer accuracy solely from decimal places. When rigorous assessment is needed, record estimated clock offset, time source, and sync verification time.

## 8. Clock Drift, Clock Skew, and Time Discrepancies

Computer and device clocks can deviate over time. Common terms:

- **Clock drift:** the rate at which an actual clock deviates from a reference rate, causing error to accumulate.
- **Clock skew:** the time difference between two clocks at the same point in time.
- **Clock offset:** the deviation of a clock from a reference source at measurement time.
- **Jitter:** the variation in latency or deviation across measurements.

Discrepancies can stem from hardware, configuration, network issues, unstable sync sources, paused virtual machines, offline devices, or manual changes. In cloud and container environments, time may be inherited from host servers, yet actual behavior per workload still needs verification.

Small discrepancies can cause confusion when correlating closely spaced events. Large discrepancies can skew conclusions on whether a control was performed within deadlines.

## 9. Time Synchronization with NTP and PTP

Time synchronization ensures systems use a consistent time reference.

**NTP (Network Time Protocol)** is widely used to synchronize clocks over networks. Systems can configure trusted time sources, backup sources, and offset monitoring. **PTP (Precision Time Protocol)** can be used in environments requiring higher accuracy with supporting infrastructure.

When deploying, define:

- Authoritative time sources and their reliability.
- Primary and backup NTP or PTP servers.
- Scope of devices required to synchronize.
- How servers, VMs, network devices, applications, and security appliances are configured.
- How out-of-sync devices are detected.
- Alert thresholds and responsible handlers.
- How time source changes are logged.

NTS (Network Time Security) can be used to protect NTP exchanges in supported environments. However, protocol security does not by itself guarantee external time sources are correct; the organization must still manage reference sources and monitoring.

## 10. Time Source Governance

Time sources are a critical dependency for evidence. If compromised or inaccurate, multiple systems may simultaneously log unreliable timestamps.

Organizations should:

- Select time sources with clear provenance and management accountability.
- Use appropriate redundant sources to reduce single-server dependency.
- Protect NTP/PTP configurations and modification permissions.
- Restrict which devices are permitted to serve time.
- Monitor offset, jitter, sync status, and active sources.
- Record configuration changes or sync incidents.
- Periodically inspect critical systems.
- Assess impact if time sources are disrupted or skewed.

Do not assume every device on the same network has consistent timestamps. Maintain reports or measurements proving critical devices stay synchronized within defined limits.

## 11. Time Zones, Daylight Saving Time, and Ambiguous Times

Some regions observe Daylight Saving Time (DST) transitions. When local clocks fall back, a time interval occurs twice; when springing forward, a local time interval may not exist.

Storing only local time without an offset or time zone identifier can cause misinterpretation of events. Organizations operating cross-border must preserve time zone details and conversion rules.

Principles:

- Store absolute instants in UTC where appropriate.
- Preserve source time zones when local transaction reconstruction is needed.
- Do not infer time zones from user locations or hostnames.
- Explicitly state in reports whether times are UTC or local time.
- When converting, retain raw data for re-verification.
- Exercise caution with timestamps falling inside DST transition windows.

For Vietnam, current local time is UTC+07:00. Nevertheless, data from vendors or services hosted in other regions may use different time zones; rely on source metadata rather than assumptions.

## 12. Timestamps in Distributed Systems

In distributed systems, machines log events using different clocks. Even well-synchronized clocks have margins of error and network latency. Hence, timestamps are not always sufficient to establish causal ordering between closely spaced events.

For example, Server A logs an event at `10:00:00.100` and Server B logs at `10:00:00.080`. One cannot conclude Event B occurred before A without knowing the clock offset between the two machines.

To reconstruct sequences, combine:

- Timestamps and clock source information.
- Sequence numbers within each stream.
- Correlation IDs and transaction IDs.
- Message send/receive relationships.
- Monotonic clocks for measuring durations within the same process or machine.
- Distributed tracing and causal relationships where supported.

Monotonic clocks are suited for measuring durations because they are not stepped backward or forward like calendar clocks. However, monotonic values from two different machines cannot be directly compared like UTC timestamps.

When evidence originates from multiple sources, document sorting rules and limits of causal ordering inference.

## 13. Timestamps and Evidence Integrity

Timestamps must be protected alongside evidence content. If users can edit logs or metadata, they can also alter timestamps to falsify sequences or conceal actions.

Safeguards supporting preservation:

- Least-privilege access to logs and evidence repositories.
- Segregation of log generation, system administration, and log deletion permissions.
- Centralized log storage where log generators cannot arbitrarily modify records.
- Append-only or immutable storage mechanisms where appropriate.
- Logging every access, export, metadata edit, and deletion.
- Computing hashes to detect content changes.
- Using digital signatures or source authentication mechanisms where appropriate.
- Protecting clock configurations and time sources.
- Preserving originals and creating separate working copies.

A hash can detect content changes if the hash value is independently protected. However, a hash alone does not prove who created the evidence or when it was created. Combine provenance, signatures, trusted timestamps, and chain of custody.

## 14. Trusted Timestamping

Trusted timestamping is a mechanism attaching a timestamp from a trusted timestamping service or authority to data or a hash of the data.

A common process:

1. Compute the hash of the document or evidence file.
2. Send the hash to a timestamping service.
3. The service returns a token containing the hash, time, and authentication details per the applied mechanism.
4. Store the token alongside the original file and related records.
5. Upon verification, recompute the hash and check the token, signature, certificate chain, and relevant status.

RFC 3161 describes the Time-Stamp Protocol (TSP) for timestamping services. In practice, organizations must choose services aligned with legal, contractual, and evidence policies.

Trusted timestamps can help prove a hash value existed at or before the time certified by the service. It does not by itself prove the document content is true, who created it, or that the described event actually occurred. Those require separate evidence and verification.

## 15. Digital Signatures and Timestamps

Digital signatures and timestamps solve related yet distinct problems.

- **Digital signature:** supports verifying signed content and binding the signature to the signer's key via cryptographic mechanisms.
- **Timestamp:** records a point in time from a designated time source.
- **Trusted timestamp token:** binds a point in time to a data hash via a timestamping service mechanism.

A digitally signed document can prove signature validity under verification conditions, yet without a trusted timestamp, signing time may be hard to establish independently. Conversely, a timestamp token does not replace an approver's signature.

For control approval records, an organization may need both timestamps and approver signatures/identities to establish who approved, what content was approved, and at what time.

## 16. Capturing Timestamps When Creating Control Evidence

Collection procedures must record both event timestamps and collection activity timestamps.

For example, when collecting access review evidence:

- Event time: when the system owner completed confirmation.
- Source timestamp: when the workflow application recorded the action.
- Collected time: when the collector exported the report.
- Verified time: when the reviewer reconciled the report with the source.
- Stored time: when the record was saved in the evidence repository.

Also record:

- Source system and record identifier.
- Person or tool performing collection.
- Tool and version used.
- Collection method and scope.
- Time zone and timestamp format.
- Clock source and sync status if available.
- File hash post-collection.
- Storage location and access permissions.
- Any handoff or format conversion steps.

If source timestamps are unreliable, document the limitation and use supporting evidence. Never silently alter raw timestamps to match expected times.

## 17. Chain of Custody and Evidence Handling History

Chain of custody records who collected, received, accessed, copied, transferred, analyzed, or stored evidence and at what times.

A handoff record typically documents:

| Field | Meaning |
|---|---|
| Evidence ID | Evidence identifier |
| Action | Collect, copy, transfer, verify, or store action |
| Actor | Person or service performing the action |
| Action timestamp | Time of action |
| Time zone/source | Time zone and clock source |
| From/to | Handoff source and destination |
| Hash | Pre/post hash values if available |
| Tool/method | Tool and method |
| Reason | Reason and purpose |
| Approval/reference | Related approval or ticket |

Each step must be recorded promptly, remain traceable, and be protected against unauthorized alteration. If format conversion or data filtering occurs, keep the original, record tools and parameters used, and link derivative files to the source.

A complete chain of custody supports integrity assessment and accountability. It does not by itself guarantee evidence content is accurate; source quality and collection methods still require assessment.

## 18. Handling Missing, Incorrect, or Unreliable Timestamps

Not every source supplies complete timestamps. Cases may arise with date-only fields, local time lacking time zones, skewed clocks, or exports from legacy systems.

Handling approach:

1. Preserve original values intact.
2. Explicitly document missing or unreliable timestamp fields.
3. Identify data source and format.
4. Check time zone and clock configuration at the relevant time.
5. Reconcile against independent sources such as log receivers, tickets, or network logs.
6. Estimate a time window if justified, rather than assigning an exact point in time.
7. Record methodology, assumptions, margin of error, and verifier.
8. Evaluate whether limitations affect the control conclusion.

For example, a device logs only the date `03/12/2026` without a time. That record cannot be used to prove an action occurred prior to a 12:00 cutoff on the same day. Supporting sources with more granular timestamps may be needed.

If a reliable time cannot be determined, clearly state the evidence limitation and consider alternative evidence. Never alter raw metadata or present estimates as verified facts.

## 19. Evaluating Timestamp Quality

Timestamps can be assessed against these criteria:

| Criterion | Assessment Question |
|---|---|
| Relevance | Does the timestamp relate to the event or control objective under proof? |
| Source | Which system generated the timestamp, and who manages it? |
| Time zone | Is there an explicit time zone or offset? |
| Accuracy | Is the clock synchronized and within deviation tolerances? |
| Precision | How granular is the timestamp? |
| Consistency | Do related sources use compatible time conventions? |
| Integrity | Can timestamps and records be altered? |
| Traceability | Can provenance, collection method, and processing history be traced? |
| Completeness | Are all necessary milestones present to answer the control question? |
| Timeliness | Was the evidence created and collected within the right period? |

Not every piece of evidence requires millisecond accuracy. Required rigor depends on purpose. Proving a quarterly review may only need clear date and hour; investigating distributed login events may require higher accuracy and offset details.

## 20. Example: Correlating Events Across Multiple Systems

Suppose an organization investigates an anomalous login across three sources:

| Source | Raw Timestamp | Time Zone | Meaning |
|---|---|---|---|
| Identity provider | 09:15:02 | UTC+07 | Records authentication |
| VPN gateway | 02:15:04 | UTC | Records connection |
| SIEM | 02:15:07 | UTC | Ingests logs and raises alert |

After normalization, the three instants are:

- Identity provider: 02:15:02 UTC.
- VPN gateway: 02:15:04 UTC.
- SIEM: 02:15:07 UTC.

It can be seen that the SIEM received data after the sources. However, without verifying clock offsets and the timestamp semantics of each product, causal ordering should not be concluded solely from a few seconds' difference.

Investigators must examine event time, receive time, clock offset, sequence IDs, and correlation IDs. If the identity provider logs event creation time while the VPN gateway logs packet receipt time, the two fields do not necessarily represent the same milestone type.

## 21. Example: Access Review Evidence

An organization needs to prove CRM access permissions were reviewed during the quarter.

Records may include:

| Evidence | Timestamps to Record |
|---|---|
| Extracted account list | Report generation time and data cutoff time |
| Review request sent | Send time and recipients |
| Owner confirms permissions | Confirmation time in workflow |
| Revocation request | Ticket creation time |
| System executes revocation | Event time in IAM/CRM logs |
| Post-revocation verification | Verification time confirming account no longer holds permission |
| Stored evidence package | Storage time, hash, and collector |

If only a screenshot reading "Completed" is stored, an assessor may not know when it was captured, in which time zone, which period the data belonged to, or whether content was altered afterward.

Stronger evidence combines workflow exports, system logs, approver identities, time-zone-aware timestamps, reconciliation results, and stored file hashes.

## 22. Example: Change Control and Approvals

For a system change, the organization needs to prove the change was approved prior to deployment and verified post-completion.

Milestones to distinguish:

1. Requester creates change request.
2. Authorized approver approves.
3. Operations team starts deployment.
4. Change completes.
5. Post-deployment verification.
6. Responsible party closes the request.

If the approval timestamp is later than the deployment timestamp, there may be an indication of unapproved deployment. However, verify clocks, time zones, emergency procedures, and supplemental records before concluding.

For emergency changes, the organization may have a post-approval procedure per policy. In that case, timestamps help determine the actual sequence and assess compliance with emergency procedures.

## 23. Storing, Protecting, and Maintaining Timestamps

Timestamps must be preserved intact alongside evidence throughout the retention period. When transferring data between systems, avoid losing time zones, precision, or field semantics.

Measures:

- Store originals and accompanying metadata.
- Use formats with explicit time zones.
- Record conversions between UTC and local time.
- Protect evidence repositories with least-privilege access.
- Maintain access, export, metadata edit, and deletion logs.
- Use hashes or signatures to check integrity.
- Verify data readability after system migrations.
- Maintain field definitions and schemas across retention periods.
- Apply retention schedules and legal holds as required.

When converting data to another format, do not overwrite original timestamps with conversion time. Preserve both original timestamp and transformation/ingestion timestamp to distinguish event time from data processing time.

## 24. Roles and Responsibilities

| Role | Responsibility |
|---|---|
| Evidence owner | Define required evidence and time milestones to prove |
| Control owner | Ensure control activities generate appropriate temporal records |
| System owner | Manage clocks, time zone configs, and system time sources |
| IT operations | Deploy time sync, monitor offsets, and resolve errors |
| SOC/log management | Maintain log sources, timestamps, and metadata upon ingestion |
| Evidence custodian | Collect, store, protect, and record evidence handoffs |
| Risk/compliance | Define evidence requirements, assessment periods, and acceptance criteria |
| Internal audit | Independently assess sources, reliability, integrity, and traceability |

One person may wear multiple hats in a small organization, yet responsibilities must be delineated and conflicts of interest controlled. The evidence creator should not be the sole party self-confirming completeness and reliability in material cases.

## 25. Timestamp Management Process for Evidence

A practical process may be implemented as follows:

1. Identify the control question to prove and relevant time milestones.
2. Identify the timestamp-generating source and milestone type: event, collected, received, verified, or stored.
3. Verify format, time zone, accuracy, and synchronization status.
4. Collect data with metadata and preserve originals intact.
5. Record collector, tool, method, and collection time.
6. Compute hashes or apply appropriate authentication mechanisms.
7. Reconcile against independent sources when timestamps affect conclusions.
8. Record chain of custody and all transformation steps.
9. Store in an evidence repository with access controls and retention periods.
10. Review quality, limitations, and reliability conclusions.
11. Monitor sync errors and update upon system changes.

~~~mermaid
flowchart TD
    A[Define questions and time milestones] --> B[Select timestamp source]
    B --> C[Check UTC, time zone, and sync]
    C --> D[Collect original and metadata]
    D --> E[Record collected time and actor]
    E --> F[Hash or authenticate data]
    F --> G[Reconcile independent sources]
    G --> H[Record chain of custody]
    H --> I[Store in evidence repository]
    I --> J[Review reliability and limitations]
~~~

Processes must be tailored by evidence type. Automated logs, screenshots, workflow reports, vendor records, and investigation data possess distinct source characteristics and trust levels.

## 26. Common Mistakes

- Recording time without time zone.
- Using collected time instead of event time.
- Collapsing creation, receipt, processing, and verification times into one field.
- Assuming millisecond timestamps are accurate.
- Failing to monitor clock offset.
- Assuming all servers sync to the same time source.
- Converting local time to UTC without saving the raw value.
- Using timestamps to infer causal order in distributed systems without checking error margins.
- Saving only screenshots without provenance or metadata.
- Allowing administrators to edit logs or time without an audit trail.
- Treating hashes as proof of creation time or creator identity.
- Treating trusted timestamps as proof that document content is true.
- Failing to record tools, collectors, and chain of custody.
- Overwriting original timestamps during data export or conversion.
- Failing to state limitations when timestamps are missing or unreliable.

## 27. Evidence Timestamp Self-Review Checklist

| Question | What to Verify |
|---|---|
| Which milestone does the timestamp represent? | Event, observed, collected, received, processed, verified, or stored |
| Is the time-generating source clear? | Recording system, device, service, or person |
| Is the time zone specified? | UTC, offset, or time zone name |
| Is the format clear and consistent? | ISO 8601/RFC 3339 or documented convention |
| Is precision fit for purpose? | Date, seconds, milliseconds, or required granularity |
| Is accuracy substantiated? | Sync source, offset, and estimated margin of error |
| Are clocks monitored? | NTP/PTP, backup sources, and alerts |
| Can records be modified? | Access permissions, immutable storage, hashes, or signatures |
| Are originals and metadata preserved? | Source values, tools, and collection methods |
| Is chain of custody complete? | Actors, timestamps, handoffs, and rationale |
| Are independent sources reconciled when needed? | Other logs, workflows, tickets, or receiving systems |
| Are timestamp limitations stated? | Skew, missing time zone, precision, or estimated range |
| Does the timestamp prove the right control question? | Time milestone aligned with criteria and assessment period |
| Is data preserved within retention periods? | Retention, legal hold, and traceability |

## 28. Self-Check of Learning Outcomes

After completing this lesson, learners should be able to:

1. Explain the role of timestamps in evidence completeness, reliability, and traceability.
2. Distinguish event time, observed time, collected time, received time, processed time, verified time, and stored time.
3. Use UTC, offsets, and unambiguous timestamp formats.
4. Distinguish precision, accuracy, reliability, clock drift, and clock skew.
5. Explain the role of NTP, PTP, and time source governance.
6. Recognize limitations of timestamps in distributed systems.
7. Combine timestamps with hashes, digital signatures, trusted timestamps, and chain of custody.
8. Capture and preserve timestamps when creating control evidence records.
9. Handle missing, erroneous, or unreliable timestamps without altering originals.
10. Assess timestamp quality and document limitations in audit records.

Timestamps place evidence into the right sequence and temporal context, yet hold value only when time sources, time zones, accuracy, and processing history are clearly managed. When an organization distinguishes time milestones, synchronizes clocks, preserves originals, and logs chain of custody, assessors can verify evidence more reliably and reach sound conclusions on when controls were executed.
