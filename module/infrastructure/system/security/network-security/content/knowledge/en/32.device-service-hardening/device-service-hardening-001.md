# Network Device and Firmware Version Inventory

## 1. Why Is Inventory the First Step of Hardening?

When managing network security, you cannot patch vulnerabilities or verify configurations without knowing **which devices are operating, where they are located, who manages them, and which software/firmware versions they are running**. An overlooked network device may continue running weak management protocols, end-of-support firmware, or configurations that no longer comply with segmentation policies.

A **network device inventory** is a structured, up-to-date, and evidence-backed asset catalog containing identification, location, role, owner, operational status, software configuration, and support lifecycle details. Within the **Network Device and Service Hardening** chapter, inventory serves as the input for vulnerability management, administrative access control, configuration standardization, change management, and incident response.

The scope of this lesson belongs to the **SECURITY_NETWORK_SECURITY** module: devices responsible for routing/switching, segmentation, firewalls, VPNs, IDS/IPS, DNS, Wi-Fi, cloud connectivity, and related control planes. The inventory system must help answer both **security** questions (which devices are potentially affected by an advisory?) and **operational** questions (if this device is upgraded, which network zones or services might be disrupted?).

After this lesson, learners can:

- Define the scope of devices to manage and the minimum required data fields.
- Distinguish between **network OS**, firmware, bootloader, BIOS/UEFI, and module/line card firmware.
- Establish a reliable collection process using passive sources and approved read-only queries.
- Standardize identifiers, enrich data, reconcile disparate sources, and detect unmanaged devices.
- Use inventory to cross-reference security advisories, support lifecycles, and prioritize controlled changes.
- Build mechanisms to measure coverage, freshness, and accuracy so the inventory remains useful after the initial audit.

> **Principle:** An inventory requires **clear assets, actual running versions, verification timestamps, and traceable evidence sources**. A manually entered IP address spreadsheet is not sufficient to be considered a security inventory.

## 2. Defining the Exact Scope of Inventory Targets

### 2.1. Asset Types to Include

| Category | Examples | Key Concerns |
| --- | --- | --- |
| Switching/routing devices | Access/distribution/core switches, edge routers, SD-WAN appliances | NOS version, routing config, stack/member, line cards, management plane |
| Security appliances | Firewalls, IDS/IPS appliances, DDoS appliances, secure gateways | OS and engine versions, signature/database if separately managed, HA state |
| Remote access | VPN concentrators, ZTNA gateways | Software version, patch level, authentication protocols, management interface |
| Wireless networks | Wireless controllers, access points, mesh gateways | Controller/AP firmware, hardware revision, deployed profile version |
| Infrastructure services | DNS/DHCP appliances, NTP appliances, load balancers, ADCs | Network OS or appliance software release, running services, high availability |
| Management and auxiliary connectivity | Out-of-band switches, console servers, related device BMCs, network management systems | Admin accounts, versions, dependencies on recovery paths |
| Virtual/cloud network devices | Virtual routers/firewalls, cloud network appliances, VPC/VNet gateways | Image/build ID, template, patch level, controller or managed-service version when applicable |

It is necessary to distinguish between **logical assets** (clusters, stacks, HA firewall services, VPC gateways) and **physical/virtual components** (individual chassis, members, VM nodes, line cards). An HA firewall may appear under a single service name, yet its two nodes may run different versions during an upgrade window. Therefore, the catalog must support **parent–child** relationships and inventory each component individually.

Vendor-managed systems where the customer **does not directly know or control the firmware** still need to be listed by *service, responsibility, compliance evidence, change notification schedule, and support commitments*. Do not fabricate firmware numbers for a fully managed service.

### 2.2. Distinguishing Between Different Versions

| Concept | Meaning | How to Record in Inventory |
| --- | --- | --- |
| **Network operating system (NOS)** | Software controlling routing, switching, firewalling, and device management | OS name, release, build/patch, running image |
| **Firmware** | Code running close to hardware or in dedicated components | Firmware revision per component, active version and staged/pending version |
| **Bootloader / ROM monitor** | Component supporting boot, recovery, and image verification | Bootloader/ROMMON version, boot protection status if available |
| **BIOS/UEFI / BMC** | Platform firmware and out-of-band management controller on applicable devices | Separate revision, management method, and patching lifecycle |
| **ASIC/FPGA/CPLD/line card firmware** | Firmware tied to the dataplane or hardware modules | Module ID, slot, hardware revision, firmware revision |
| **Signature/rule database** | IDS/IPS detection content set or protection database | Separate version and update timestamp, not to be confused with firmware |
| **Boot image / standby image** | Backup file or partition, which may differ from the running image | Active slot, next-boot image, checksum/signature when supported by source |

A device may have **downloaded a new image without having booted into it yet**. Vulnerability assessment requires knowing the **running version**; change planning requires knowing both the staged pending version and rollback capability. Never conclude a device is patched simply because the update repository reports “download completed”.

## 3. Inventory Data Model

The catalog should have a **stable internal asset identifier** (such as an asset ID/UUID) to link data collected from multiple sources. Management IP addresses, hostnames, and MACs can change or be shared, so they are typically **attributes**, not system-wide unique keys. Serial numbers are useful for identifying physical devices, though they may be missing, unstable in virtual machines, or fail to differentiate modules if vendors use different naming conventions.

### 3.1. Recommended Field Groups

| Group | Key Fields | Reason to Store |
| --- | --- | --- |
| Identification | `asset_id`, `device_type`, `vendor`, `model`, `serial`, `hardware_revision` | Distinguish devices, cross-reference advisories and vendor support |
| Location/role | Site, rack, zone/VRF/VLAN, environment, criticality, business service | Assess exposure level and change impact |
| Ownership | Owner, technical contact, support contract, source of truth | Identify who is responsible for updates and remediation |
| Management connectivity | Management IP/FQDN, management interface, OOB path, controller ID | Security querying and management path control |
| Versions | NOS name/release/build, running image, bootloader, firmware/module revisions | Match accurately against patches and support matrices |
| Lifecycle | First seen, last seen, commissioned, decommissioned, EoS/EoL/EoSS dates | Detect forgotten devices and end-of-support risks |
| Evidence | Source system, observed at, collection method, raw record ID, confidence | Verify and arbitrate conflicting results |
| Controls | Approved baseline, exception ID, vulnerability/advisory status, last review | Connect inventory to hardening and risk governance |

Not every field applies to every device type. Use **explicit unknown/not-applicable values**; do not fill in fake versions or serials just to complete a table. Define mandatory fields per asset type and enforce access control because management IPs, segmentation diagrams, and vulnerability lists are all sensitive data.

### 3.2. Example YAML Record

This is a **fictitious** data sample and does not represent any specific vendor device or advisory:

~~~yaml
asset_id: NET-DC1-FW-001
asset_type: physical_firewall
vendor: Vendor-Example
model: FX-1000
serial_number: EXAMPLE-SN-001
hardware_revision: R2
site: DC-1
security_zone: perimeter
business_criticality: critical
owner_team: Network-Security
management_ip: 192.0.2.10
ha_group: FW-DC1
ha_member: node-a
software:
  os_name: Example-NOS
  running_version: "10.4.2-build7"
  running_image: "example-nos-10.4.2"
  bootloader_version: "2.1"
  standby_image_version: "10.4.3"
  components:
    - component_id: line-card-1
      firmware_version: "3.0"
observation:
  source: authenticated-read-only-collection
  observed_at: "2026-11-28T09:30:00+07:00"
  evidence_id: COLLECT-20261128-001
  confidence: verified
support:
  lifecycle_status: pending_vendor_verification
  advisory_reviewed_at: null
asset_status: active
~~~

**Note:** the address `192.0.2.10` belongs to the range reserved for documentation; the version and device name in the sample are fictitious. Field names are merely schema design suggestions. If storing inventory in a CMDB/IPAM or API, build a validation schema, define allowed value lists, and model parent–child relationships.

## 4. Safe Inventory Collection

Do not start by scanning entire network ranges with high privileges. First, you must know the approved scope, owners, management network, access mechanisms, and device specifics. Legacy infrastructure or OT networks may be sensitive to query traffic; collection schedules and intensity must be agreed upon with operations.

### 4.1. Passive and Existing Management Sources

- **CMDB, IPAM, network diagrams, provisioning records, and contracts:** provide the initial list, location, function, serial, and owner. This is administrative data and may be outdated.
- **NMS/controller/SDN/cloud inventory:** provides registered device lists, topology views, status, and often running versions.
- **Syslog, NETCONF notifications, telemetry, AAA logs:** help identify which devices have been active or changed configurations/versions.
- **LLDP/CDP or neighbor tables collected from managed devices:** discover links and adjacent components; neighbor-advertised details must be verified.
- **DHCP/ARP/ND, DNS, NAC, VPN logs:** help detect new addresses or hosts; you cannot rely solely on these sources to determine model and firmware.
- **Acceptance records, configuration backups, and maintenance lists:** serve as reference data, not a replacement for checking running versions.

An asset appearing in logs but missing from the CMDB is a **candidate for inspection**. Do not automatically assume it is a valid network device; it could be an unmanaged device, a virtual system, a moved IP, a reused address, or a spoofed log.

### 4.2. Authenticated, Least-Privilege Collection

| Interface | Suitable for Collecting | Security Requirements |
| --- | --- | --- |
| **SNMPv3** | sysName, sysDescr, sysObjectID, selected ENTITY-MIB fields | Prefer `authPriv`, read-only user, collector-only ACL, secret management |
| **Read-only SSH CLI** | System info, running image, bootloader, member/slot | Role-restricted account, access logging, no config-modifying commands |
| **NETCONF/RESTCONF** | Operational state, software version, chassis/module metadata | Appropriate TLS/SSH and auth, read-only permissions, rate-limit control |
| **Vendor/controller API** | Per-device inventory, cluster/stack members, firmware and status | Scoped service account, short-lived tokens, and auditing |
| **Cloud API** | Virtual appliance, image/build ID, resource ID, state | Per-resource read permissions, tenant/account isolation, store source and timestamp |
| **Redfish / BMC API** | Firmware of management/hardware components when available | Manage only over trusted OOB network, restrict scope and credentials |

Some SNMP OIDs commonly useful for starting inspections on supported devices:

| Field | Standard OID | Meaning / Limitations |
| --- | --- | --- |
| sysDescr.0 | `1.3.6.1.2.1.1.1.0` | System description; may contain release name but lacks uniform structure |
| sysObjectID.0 | `1.3.6.1.2.1.1.2.0` | Device type identifier per MIB; requires vendor/model mapping |
| sysUpTime.0 | `1.3.6.1.2.1.1.3.0` | Management agent uptime; does not necessarily reflect exact full-device boot time |
| sysName.0 | `1.3.6.1.2.1.1.5.0` | Administrator-configured name, not a guaranteed unique identifier |
| entPhysicalFirmwareRev | `1.3.6.1.2.1.47.1.1.1.1.8` | Firmware revision per **entity index** |
| entPhysicalSoftwareRev | `1.3.6.1.2.1.47.1.1.1.1.10` | Component software revision if provided by the agent |
| entPhysicalSerialNum | `1.3.6.1.2.1.47.1.1.1.1.11` | Serial per index; may be empty or differ from chassis serial |
| entPhysicalModelName | `1.3.6.1.2.1.47.1.1.1.1.13` | Component model; must be correlated with entPhysicalIndex |

The ENTITY-MIB fields above are **table columns**, not scalars ending in `.0` like sysDescr. The collector must query the table, read the corresponding indices, and link chassis, modules, PSUs, and line cards according to the hierarchy exported by the agent. Do not assume all devices implement complete MIBs or update them accurately.

Examples of **read-only** inspection commands on device CLI (syntax varies by vendor):

~~~text
show version
show inventory
show system information
show boot
show chassis hardware
show modules
show high-availability status
~~~

These are **syntax examples**, not a command set that can be run verbatim on every device. Always consult documentation for the exact OS and model and evaluate command impact beforehand, especially on devices under load. Authentication credentials must be fetched from a secret vault and never embedded in scripts, shell history, or inventory files.

### 4.3. Collection and Source Reconciliation Flow

~~~mermaid
flowchart TD
    A["Approved scope and permissions"] --> B["Baseline sources: CMDB / IPAM / controller"]
    B --> C["Additional sources: logs, LLDP, NAC, cloud"]
    C --> D["Read-only collection via SNMPv3 / SSH / API"]
    D --> E["Store raw evidence and timestamp"]
    E --> F["Normalize asset / module / version"]
    F --> G{"Sources conflict?"}
    G -->|"Yes"| H["Flag conflict and verify"]
    G -->|"No"| I["Update verified inventory"]
    H --> I
    I --> J["Cross-check baseline, advisory, lifecycle"]
    J --> K["Review, remediate drift, and re-verify"]
~~~

Do not **overwrite old records with new ones** when data conflicts before knowing which source is more authoritative. For example: CMDB says firmware 7.1, the controller reports 7.2, but `show version` on the HA node shows 7.1 running. This could be an image 7.2 that was downloaded but not activated, or unsynchronized controller data. Store both the evidence, timestamps, and verification conclusion.

## 5. Normalization, Identification, and Confidence

### 5.1. Identification Rules

It is recommended to use an **internal asset ID** as the primary key, while vendor/model/serial and cloud instance ID assist with correlation:

1. **Physical devices:** prioritize an asset ID bound to chassis serial and location; watch for mainboard replacements that change the serial while the device remains the same managed asset.
2. **Stacks/clusters:** represent the stack/cluster as a logical group; maintain each member with its own serial and version.
3. **Virtual appliances:** use resource ID/VM UUID alongside tenant/account and deployment region; IP/hostname are merely mutable attributes.
4. **Line cards/modules:** use the pair of parent asset ID + module identifier/slot, while checking whether modules in a slot can be swapped after maintenance.
5. **Managed services:** inventory by service ID, provider, management responsibility, published version or equivalent status; do not assign unsubstantiated serials.

Sensitive fields such as management IPs, serials, topology, and vulnerability status must be access-controlled according to job need and retention policies.

### 5.2. Choosing Authoritative Sources During Conflicts

Source precedence is not always fixed. For the **running version**, recent operational results collected directly via authenticated read-only API/CLI are generally more trustworthy than stale CMDB entries. For **business ownership**, an approved CMDB or service owner may be more authoritative than a hostname configured on the device. For **physical identity**, a chassis serial verified against physical labels or receiving records may be needed to resolve discrepancies.

Each field needs:

- Normalized value, raw value, and **specific source**.
- Observation timestamp, ingestion timestamp, and **freshness**.
- Confidence level (verified, inferred, unverified, conflict).
- Verification method and responsible person/process.
- Handling rules when data conflicts or the device stops responding.

Do not delete a device just because it missed one poll; distinguish between **temporarily unreachable**, **decommissioned**, and **unknown**. When suspecting an unmanaged device, verify through operations teams and passive sources before taking action on the production network.

## 6. Cross-Referencing Firmware Versions with Security and Lifecycle

An inventory version is only valuable when paired with **model, hardware, enabled features, and release branch**. A firmware that is “lexicographically newer” is not necessarily the right fix or approved for that model. Vendors may use release trains, hotfix suffixes, patch bundles, or version structures that cannot be compared via string sorting.

### 6.1. Advisory Risk Assessment

When a new security advisory is published:

1. Confirm the **vendor, product line, hardware revision, and OS/firmware branch** of each asset.
2. Read the **affected versions, fixed versions, exploitation prerequisites, and feature/configuration conditions** in the official advisory.
3. Compare against the **running version**, not just downloaded images; check all HA nodes, stack members, and modules if the advisory impacts those components.
4. Determine exposure: from where is the management interface reachable, is the affected service enabled, and are there firewall/ACL/MFA protections or compensating controls?
5. Combine vulnerability severity, exploitability, actual exposure, and service criticality to prioritize remediation.
6. Record the advisory ID, check date, evidence, update decision, exceptions, and re-evaluation deadline.

**CVE** is a public vulnerability identifier, not a list of every vulnerability applicable to a device. CPE or product identification data can assist automated matching, but mismatches in product names and release trains can generate false positives/false negatives. Vendor documentation and advisory scope must still be verified before concluding **affected/fixed/not affected**.

**EoS / EoL / EoSS** may be used by vendors with different definitions: end of sale, end of maintenance, end of security updates, or end of support. Inventory should store **the lifecycle milestone name, vendor definition, effective date, source document URL, and verification date**, rather than lumping every milestone under a single “expired” label.

### 6.2. Sample Status Matrix

The vendor names, models, and versions below are **completely fictitious**; the table illustrates how to record decisions and certainty, not upgrade recommendations:

| Asset | Role | Running version | Inspection Result | Action |
| --- | --- | --- | --- | --- |
| NET-EDGE-01 | Edge router | R-8.4.2 | Advisory requires checking feature conditions | Cross-check feature and vendor advisory, update ticket |
| NET-FW-02 | Firewall HA node B | F-10.1.1 | Differs from node A and baseline | Check HA compatibility, plan sync per vendor docs |
| NET-WLC-01 | Wireless controller | W-6.2.0 | Version collected 20 days ago | Re-collect running version; do not conclude risk level yet |
| NET-OOB-03 | Console server | Unknown | No version evidence | Check collection permissions, owner, and management path |
| NET-AP-31 | Access point | A-4.0.5 | Vendor EoSS info requires verification | Verify EoSS date and replacement/compensating control plan |

An **unknown** case must appear in reports as **unknown/pending review**, not automatically classified as “safe”. When an exception exists because an immediate upgrade is not possible, record temporary mitigations, expiration date, approver, and follow-up remediation plan.

### 6.3. Why Do Upgrades Require Preparation?

New firmware/NOS can affect routing, VPNs, firewall policies, drivers, HA, packet-processing features, or controller–access point compatibility. The change plan must check the compatibility matrix, release notes, supported upgrade paths, redundancy and rollback capability, authentic image sources (signature/hash when vendor-supported), configuration backups, and post-change testing methods.

Separate two states: **firmware compliance** against the approved baseline and **security exposure** against current advisories/risks. Matching the baseline does not always mean safe if a new advisory was just published; conversely, differing from the baseline might reflect an approved hotfix that the catalog has not yet updated.

## 7. Inventory Operational Process

### 7.1. Initial Collection

1. **Define scope:** list sites, network zones, device types, cloud tenants, production/test environments, and partner-managed portions.
2. **Build initial list:** merge CMDB, IPAM, diagrams, controller/cloud inventories, and procurement records.
3. **Verify access permissions:** approved scope, read-only accounts, protected management channels, and load/rate limits.
4. **Collect:** use passive sources first, then API/SSH/SNMPv3 where appropriate; retain raw snapshots and timestamps.
5. **Normalize:** separate NOS, bootloader, and component firmware versions; keep raw version strings and platform identifiers.
6. **Reconcile:** find unmanaged assets, duplicate serials, changed IPs, unrecorded HA nodes, or conflicting versions.
7. **Approve baseline:** asset owners verify identification details, roles, criticality, versions, and evidence sources.
8. **Establish feedback loop:** schedule re-collection, post-change checks, and tracking of unknown/stale/conflict items.

### 7.2. Maintaining Inventory After Every Change

Every **upgrade, rollback, module swap, chassis replacement, site move, cluster change, or decommissioning** must update the inventory. Change tickets can be integrated with post-deployment version collection jobs to detect mismatches between “planned version” and “running version”. For controller-based systems, reconcile both controller data and member nodes after a device reboots.

Cadences such as **daily collection, weekly drift review, quarterly owner verification** are only examples. Actual frequency depends on criticality, environmental churn, internal policy, and collector capacity. Critical core/edge systems or those with recent advisories may require earlier verification.

### 7.3. Inventory Evaluation Metrics

| KPI | Formula / Meaning | Interpretation Notes |
| --- | --- | --- |
| **Coverage** | Verified in-scope assets / estimated total in-scope assets | Denominator is hard to pinpoint; cross-check multiple sources to find unknown assets |
| **Firmware completeness** | Assets with verified running version / assets requiring version tracking | Separate not-applicable types from types lacking collection permissions |
| **Freshness** | Percentage of records with evidence newer than policy threshold | Thresholds must vary by device group |
| **Conflict rate** | Assets with unresolved conflicting fields / reviewed assets | Requires source investigation; avoid blind overwriting |
| **Unknown owner rate** | Devices without a responsible person or team / total in-scope assets | Governance and incident response risk |
| **EoSS visibility** | Percentage of devices with cross-referenced support status | Do not confuse “no EoSS seen” with “actively supported” |
| **Post-change verification** | Changes with successful running version readback / total version changes | Verify what actually runs after reboot/failover |

Set measurement targets based on organizational capacity and requirements, and explicitly report groups lacking data. **100% CMDB coverage** can still miss devices outside the CMDB; therefore, independent discovery sources are required.

## 8. Example Status Check from a CSV File

The example below uses **Python 3 with the standard library** to check required fields, unverified versions, and stale records. This is **data review logic**; it does not access devices and does not independently determine whether a device is vulnerable.

Suppose the CSV file contains the columns:

~~~csv
asset_id,owner,device_type,vendor,model,running_version,observed_at
NET-EDGE-01,NetOps,router,Vendor-Example,RX100,R-8.4.2,2026-11-28T09:00:00+07:00
NET-FW-02,SecOps,firewall,Vendor-Example,FX100,F-10.1.1,2026-11-27T10:00:00+07:00
NET-WLC-01,NetOps,wireless_controller,Vendor-Example,WX100,W-6.2.0,2026-11-05T11:30:00+07:00
NET-OOB-03,NetOps,console_server,Vendor-Example,CX100,,2026-11-28T08:00:00+07:00
~~~

Illustrative script:

~~~python
import csv
from datetime import datetime, timezone, timedelta

AS_OF = datetime(2026, 11, 28, tzinfo=timezone.utc)
MAX_AGE = timedelta(days=7)  # Example; replace with actual policy.
REQUIRED = {
    "asset_id", "owner", "device_type", "vendor",
    "model", "running_version", "observed_at"
}

def analyze_inventory(csv_path):
    seen = set()
    with open(csv_path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        missing_columns = REQUIRED - set(reader.fieldnames or [])
        if missing_columns:
            raise ValueError(
                "Missing columns: " + ", ".join(sorted(missing_columns))
            )

        for row in reader:
            asset_id = (row["asset_id"] or "").strip()
            issues = []

            if not asset_id:
                issues.append("missing_asset_id")
            elif asset_id in seen:
                issues.append("duplicate_asset_id")
            else:
                seen.add(asset_id)

            if not (row["owner"] or "").strip():
                issues.append("missing_owner")
            if not (row["running_version"] or "").strip():
                issues.append("unknown_running_version")

            try:
                observed_at = datetime.fromisoformat(row["observed_at"])
                if observed_at.tzinfo is None:
                    raise ValueError("Missing timezone")
                observed_utc = observed_at.astimezone(timezone.utc)
                if observed_utc > AS_OF:
                    issues.append("future_timestamp_check_clock")
                elif AS_OF - observed_utc > MAX_AGE:
                    issues.append("stale_version_evidence")
            except (ValueError, TypeError):
                issues.append("invalid_observed_at")

            if issues:
                print(asset_id or "<missing>", ", ".join(issues))

analyze_inventory("network_inventory.csv")
~~~

Expected output with the **fixed evaluation date 2026-11-28 UTC** is that `NET-WLC-01` needs updated evidence because it is older than 7 days, and `NET-OOB-03` is missing its running version. This check sample **does not compare versions lexicographically**, because patch evaluation requires a vendor/model/release-train matrix, feature conditions, and verified advisories.

In real deployments, add checks for device type, invalid dates, duplicate IDs across multiple systems, links to evidence sources, and exception handling logic. To compare against a baseline, pull the **approved version set per model and branch** from the policy store along with the approval date; if policy is not yet defined, the result must be **pending review**.

## 9. Practical Scenario: Inconsistent Firmware on an HA Firewall

**Context.** The CMDB records that the datacenter firewall group is running version `F-10.1.2`. Controller data shows the same version number, but read-only queries from both nodes reveal:

| Target | Running Info | Source | Observation |
| --- | --- | --- | --- |
| FW-Cluster-01 | F-10.1.2 | CMDB | Entry recorded after maintenance plan |
| FW-Node-A | F-10.1.2 | Node management API | Currently active |
| FW-Node-B | F-10.1.1 | Node management API | Currently standby |
| FW-Node-B | F-10.1.2 | Pending boot image store | Image present but not active |

From this scenario, **do not mark the entire cluster as “patched” just because node A is running the new release**. Node B still must be evaluated by its running version, failover role, and the vendor's upgrade support matrix.

Recommended remediation workflow:

1. Record **two separate node assets** belonging to the cluster; add fields for both running image and standby/next-boot image.
2. Cross-check change ticket history, maintenance outcomes, reboot logs, and HA state; flag the version conflict between sources.
3. Check applicable advisories for the relevant model, branch, and features; do not infer impact solely from version differences.
4. Submit a verification and upgrade-completion plan to the operations/security team under change control, including HA compatibility and rollback checks.
5. After the change, read back the **running version on both nodes**, sync status, connectivity, and firewall rules; update the inventory with timestamp and evidence ID.

The expected output is a catalog reflecting the **actual state of each node**, along with risk decisions, responsible owners, deadlines, and clear evidence.

## 10. Common Mistakes

- **Relying only on IP/hostname tables:** easily misses virtual appliances, cluster members, HA nodes, and modules; requires an asset ID and logical–physical relationships.
- **Equating firmware with network OS:** overlooks bootloaders, line cards, BMCs, or signature engines; requires per-component data.
- **Trusting stale CMDB entries:** planned versions are not necessarily running versions; requires timestamped readback.
- **Assuming a higher version number is safer:** ignores release trains, features, advisories, and compatibility; must use vendor matrices.
- **Using SNMPv2c/community strings or unnecessarily privileged accounts:** increases information disclosure and unintended change risks; prefer authenticated, encrypted channels and read-only accounts.
- **Automatically scanning IP ranges without scope control:** can disrupt sensitive networks and generate monitoring noise; coordinate with owners and assess load beforehand.
- **Deleting devices after a single timeout:** causes temporarily unseen assets to vanish from reports; distinguish unreachable, retired, and unknown.
- **Not storing provenance:** makes it hard to prove which information supported a change decision; keep timestamps, source IDs, raw evidence, and approvers.
- **Not verifying after upgrades or failovers:** inventory appears updated while a node actually still runs an older version; always verify state post-change.

## 11. Self-Assessment Checklist

| Check | Question to Answer |
| --- | --- |
| Scope | Does it include routers, switches, firewalls, VPNs, APs/controllers, network services, OOB, and virtual/cloud appliances? |
| Identification | Are there stable asset IDs, owners, locations, roles, zones, and appropriate serials/resource IDs? |
| Versions | Are NOS, bootloader, component firmware, running, and next-boot images separated? |
| Evidence | Are there specific sources, observation timestamps, raw records, and verification statuses? |
| Collection safety | Are there approved scope, read-only privileges, secure authentication, rate limits, and access logs? |
| Reconciliation | Are discrepancies between CMDB, controller, and actual devices resolved? |
| Vulnerabilities | Are advisories matched by model/feature/branch and vendor support status? |
| Changes | After upgrades/rollbacks/failovers, is there readback and record updating? |
| Coverage | Are there mechanisms to find unmanaged devices and measure freshness/unknown/conflict rates? |
| Handoff | Are there assigned owners, SLAs/priorities, exceptions, and re-evaluation cycles? |

## 12. Self-Check Questions

1. Why should a management IP address or hostname not be the sole unique key to identify a network device?
2. A firewall has a new image on disk but is running an older version. Which version should be used when cross-referencing advisories?
3. What types of inventory information can SNMPv3 provide? Why should you not rely solely on `sysDescr`?
4. When a controller and CLI report two different versions, what principle should guide updating the inventory?
5. A patch is marked “fixed” on one NOS branch. What details must we verify before recommending it across all devices from the same vendor?
6. Why can an inventory achieving 100% coverage of the CMDB list still miss assets?
7. If an HA node has not yet booted into a new image, how must the inventory represent its status and confidence level?

**Answer hints:** (1) Because IPs and hostnames can change, be reused, or represent multiple components; use an asset ID and appropriate identifiers. (2) Use the **running version**, while also recording the staged image and transition plan. (3) It can provide model, serial, description, and per-module revisions; many MIBs/agents are incomplete and sysDescr lacks structure. (4) Store provenance for both, verify the active image, timestamps, and context before arbitrating. (5) Check model, hardware revision, release train, features, affected conditions, and compatibility matrix. (6) The CMDB may omit out-of-process or unregistered devices; reconcile with independent sources. (7) Explicitly record each node's running version, next-boot image, source, timestamp, and review status.

**Key takeaway:** Inventory for hardening is a **verifiable and continuously maintained data source**, not a one-time device list. Every device, cluster, and module must be accurately identified; versions must distinguish *running* from *staged or planned*; and all patching, replacement, and risk mitigation decisions must rely on evidence sources, compatibility, and actual impact scope.
