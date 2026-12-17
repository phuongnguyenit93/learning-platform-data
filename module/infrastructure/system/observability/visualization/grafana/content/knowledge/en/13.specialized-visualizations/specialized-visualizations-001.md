# Use Geomap when data has coordinates or location identifiers in Grafana

## 1. Why must you have location data before choosing Geomap?

**Geomap** is a Grafana visualization type used to place data on a **geographic map**. It fits when an operational question contains a **“where?”** element: which region has high latency, which Point of Presence (PoP) lost connectivity, which data center is near resource capacity, or which regions errors are concentrated in.

A Time series chart can show that the error ratio of `checkout` spiked at 10:05; a Table can show that `region=ap-southeast` currently has a 3% error ratio; and Geomap can help pinpoint the corresponding **region or observation point** on a map **when the system has reliable geographic data**.

In the **Specialized Visualizations** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module, learners design dashboards that query metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Geomap is part of the toolkit spanning Explore, panels, variables, transformations, signal linking, permissions, and provisioning for investigating system incidents.

After this lesson, learners can:

1. Identify situations where Geomap **should/should not** be used.
2. Distinguish **latitude/longitude coordinates**, **geohash**, **lookup-supported geographic codes**, and **internal identifiers that require mapping**.
3. Prepare a data frame with **location + measured value + context**, and choose the appropriate point/heatmap/region layer.
4. Link location data from Prometheus, Loki, or compatible tabular sources without misinterpreting metric/log/trace semantics.
5. Handle coordinate errors, missing data, overlapping markers, cardinality, map resolution, and privacy.
6. Build a Geomap with drilldown paths to Time series, Logs, and Tempo Trace view to verify anomalies.

> **Decision rule:** Choose Geomap when **location is an important explanatory variable** and each record/metric has **coordinates or an identifier that can be mapped to a location**. If you only have service names or error states with no geographic relationship, Bar chart, Table, and Time series are usually more appropriate.

## 2. What questions can Geomap answer?

| Operational question | Is Geomap useful? | Data condition |
|---|---|---|
| “Which PoP is failing, and where is it located?” | **Yes** | List of PoPs with coordinates or mappable location codes |
| “Which area has concentrated timeout rates?” | **Yes**, if regions are defined and aggregated properly | Region/country code or coordinates attached to a **valid measurement point** |
| “Which cluster has the highest CPU usage?” | **Depends** | Only if physical cluster location helps; otherwise Bar gauge/Table is clearer |
| “When did checkout p95 latency start increasing?” | **Not the primary tool** | Time series is better for viewing progression over time |
| “What are the latest ERROR log lines?” | **Not the primary tool** | Logs/Table to read individual events |
| “Which span is slow in this trace?” | **Not the primary tool** | Tempo Trace view to see the waterfall |
| “Customers in which country experience more errors?” | **Conditionally** | Country code/geo-IP and **request denominator** with the same scope |
| “Where are data centers with the same configuration located on the map?” | **Yes** | Managed static location inventory |

Do not use a map as dashboard decoration just because the system has a `region` field. A cloud region named `us-east-1` is a **deployment identifier**, not automatically the exact point of customers, gateways, or every availability zone. You must clearly describe **what the point placed on the map represents**.

### 2.1. A point placed on a map is not always the origin of an incident

Within the same dashboard, there can be at least three types of locations:

- **Infrastructure location:** data center, edge node, gateway, or PoP managed by the system.
- **Inferred client location:** country/city estimated from IP, often inaccurate and affected by VPN/NAT.
- **Business location:** warehouse, store, station, or sensor device with registered coordinates.

For example, `error_ratio=0.08` attached to the **Hanoi PoP** means “this PoP measured 8% errors across its request set”; it does **not** mean 8% of users in Hanoi experienced errors. A map does not tell which geographic relationship was used unless the source/measurement point description is documented.

## 3. Four common ways to represent location

### 3.1. Latitude and longitude coordinates (common, easy to verify)

A simple approach is having two numeric fields:

- **Latitude:** within the range `-90..90`, increasing northward.
- **Longitude:** usually within the range `-180..180`, increasing eastward.

In common web map data, these coordinates are typically represented in **WGS84, decimal degrees**. Example coordinates **approximating city centers for learning purposes**:

| site_id | site_name | latitude | longitude |
|---|---|---:|---:|
| hanoi-edge | Hanoi (illustrative) | 21.0278 | 105.8342 |
| danang-edge | Da Nang (illustrative) | 16.0544 | 108.2022 |
| hcm-edge | Ho Chi Minh City (illustrative) | 10.8231 | 106.6297 |

These are **not real infrastructure coordinates** and should not be used to publish actual data center or device locations. A real location needs coordinates from an inventory/GIS source with an owner and validation checks.

If you swap `latitude=10.8231` and `longitude=106.6297`, latitude exceeds 90 and the data is invalid. Some swapped points still fall within valid ranges, yet the marker appears in the wrong place; therefore, you must verify against known sample locations rather than checking bounds alone.

### 3.2. Geohash: a string encoding a geographic region

A **Geohash** represents a location/grid cell as a character string; string length corresponds to the precision of the geographic cell. If a data source returns `geohash`, Geomap may provide a mode to locate points by a geohash field, depending on the version/plugin.

Note: geohash is **not a country code**, and a point placed on the map may represent a grid cell rather than the exact event coordinate. Increasing geohash precision without sufficient raw data does **not** make the measured location more accurate.

### 3.3. Location codes supported by a lookup mechanism

Some datasets have a **country code, region code, or standard place name** instead of lat/lon. Geomap may provide a **Lookup** mode or location lookup based on the set of codes built into that version.

Example table:

| country_code | request_count | error_ratio |
|---|---:|---:|
| VN | 120000 | 0.018 |
| SG | 42000 | 0.007 |
| JP | 68000 | 0.011 |

Here `VN`, `SG`, and `JP` are **ISO 3166-1 alpha-2 country codes**. To use lookup, you must check **which code types** Geomap's lookup mode supports and configure the exact field. Do not assume every city name, cloud region code, or address is automatically geocoded by Grafana.

A marker placed at a **country's representative point** does not mean all requests originated at that exact point. You must annotate the aggregation level (**country-level**) and, when needed, choose a **region-based** representation instead of marking a point that looks overly precise.

### 3.4. Internal identifiers that must be mapped via a location table

A system might only store `site_id=hcm-edge` or `cluster_id=prod-b`. These are **business identifiers**, not geographic coordinates, and are usually incompatible with built-in lookup.

To render Geomap, you need a managed **location dimension table**:

| site_id | latitude | longitude | location_precision |
|---|---:|---:|---|
| hanoi-edge | 21.0278 | 105.8342 | city_approx |
| danang-edge | 16.0544 | 108.2022 | city_approx |
| hcm-edge | 10.8231 | 106.6297 | city_approx |

Then **JOIN** the observation data by `site_id` with the dimension table to obtain lat/lon. The table should have a unique key, an owner, time validity when locations change, and explicitly stated precision. Do not rely on site names to guess coordinates using ad-hoc string rules.

## 4. Suitable data frame shape for Geomap

One row typically represents **one geographic object at one point in time/window**. For example:

| site_id | latitude | longitude | requests_per_second | error_ratio | observed_at |
|---|---:|---:|---:|---:|---|
| hanoi-edge | 21.0278 | 105.8342 | 120 | 0.012 | 10:05 |
| danang-edge | 16.0544 | 108.2022 | 64 | 0.034 | 10:05 |
| hcm-edge | 10.8231 | 106.6297 | 155 | 0.008 | 10:05 |

In this data frame:

- `latitude` and `longitude` determine the **marker placement**.
- `site_id` or `site_name` is the **display name/label**.
- `requests_per_second` is the **size** or tooltip info if a suitable scaling rule is configured.
- `error_ratio` can determine **color** via thresholds, provided you understand this is a **0–1 ratio**, not a 0–100 percentage.
- `observed_at` indicates **measurement freshness**, helping spot markers displaying stale data.

This is a hypothetical example table; numeric values do not come from a production dashboard. The map uses location fields for geometry, while metric values are **attributes attached to the location**. Without lat/lon or a supported code, Geomap cannot automatically know where to place `site_id`.

### 4.1. Why should a site have one row for a snapshot?

If a query returns 60 timestamps per site and the user chooses a marker layer, there may be **60 overlapping points at the same location** for the same site depending on how the frame/layer handles them. They stack on top of each other, increase cost, and easily make colors/tooltips confusing.

For a **current state** map, prepare **one representative row per site**: choose an Instant query or intentionally use Reduce/Last. For an **events over time** map, you can keep multiple rows, but you must choose an appropriate layer, set the time range, and understand that co-located events can overlap. Do not use `Last not null` to pretend old values are current when scraping/ingestion has stopped.

### 4.2. Static location data differs from changing measured values

For a fixed PoP:

- An inventory table provides `site_id → latitude, longitude`.
- Metrics in Prometheus provide `site_id → request_rate, error_ratio` over time.
- When combining them, you must **join on a reliable site key**, within the same environment, and avoid multiplying rows if the dimension has multiple records/versions.

Coordinates do not need to appear as labels on every metric. For moving devices, location can **change over time**; you need to retrieve the location corresponding to the measurement timestamp rather than joining all historical samples with the latest coordinates.

```mermaid
flowchart LR
    I[Location inventory<br/>site_id → lat/lon]
    P[Metrics / Logs<br/>site_id → measured value]
    J[JOIN or Transform<br/>by key and time window]
    F[Data frame<br/>site, lat, lon, value, time]
    G[Geomap layer<br/>marker or heatmap]
    E[Explore / Time series / Logs / Traces]
    I --> J
    P --> J --> F --> G --> E
```

## 5. Layers and value encoding

Geomap has the concepts of a **basemap** and **data layers**. Layer types and options may vary by Grafana version; inspect the UI of the plugin in use instead of assuming all deployments share the exact same feature set.

| Component | Data/condition | Appropriate purpose | What to verify |
|---|---|---|---|
| **Basemap** | Map background, usually with provider/tile config | Place data in geographic context | Network policy, tile provider, licensing/usage terms |
| **Markers layer** | Lat/lon, geohash, or supported lookup | Display PoP/site/device points | What a point represents, size/color scale |
| **Heatmap layer** (if supported) | Set of points with density/weight | Detect areas with concentrated events | Density may reflect observation traffic, not automatically error rate |
| **GeoJSON layer** (if supported) | GeoJSON polygons/lines, properties joined with data | Shade regions/geographic geometry | Region keys match data; valid file and copyright |
| **Additional layers** | Depends on version/plugin | Represent routes, networks, or specialized layers | Do not assume features without checking |

### 5.1. Marker: size, color, and tooltip measure different things

For example, to place markers for each PoP:

- **Location:** taken from `latitude` and `longitude`.
- **Label:** `site_id` or PoP name.
- **Size:** mapped to `requests_per_second` to suggest **traffic scale**, using a reasonable scale/bounds.
- **Color:** mapped to `error_ratio` with separate thresholds, such as 1% and 3%, though colors are only accurate when the query and units are right.
- **Tooltip:** displays requests/s, error ratio, sample timestamp, and measurement source.

Do not set **size to 5xx count** and **color to error ratio** and claim “a bigger marker means a more dangerous location” when size reflects **volume** and color reflects **rate**. A large PoP can have many absolute errors at a low ratio; a small PoP can have a high ratio on a small sample.

### 5.2. A heatmap is not a map of “exact failure points”

A heatmap typically highlights areas with **many observation points or high total weight**. If logs are sampled unevenly, some regions stop sending data, or PoPs in denser areas emit more logs, the heatmap may primarily reflect **collection intensity**, not failure risk/probability.

To map **error ratio**, you need both **numerator and denominator** over the same geographic scope, measurement point, and time range. A heatmap of ERROR log line counts does **not automatically** represent the HTTP 5xx ratio.

### 5.3. Multi-layer Geomaps and overlapping objects

You can design a marker layer for PoPs and another layer for logical regions when the plugin supports it. However, avoid placing two markers at the exact same coordinates for the same object where users might think there are two separate incidents. If multiple sites share **city-level** coordinates, they can overlap: the solution is to **aggregate by city with a clear definition**, group clearly in tooltips, or design interactions for overlapping data; **do not invent fake coordinates to spread points apart**, as that distorts the nature of the data.

## 6. Designing queries when the source is Prometheus

Prometheus specializes in storing **numeric time series** with labels; a metric having `site_id` or `region` does not mean Prometheus automatically stores the site's latitude/longitude. An example PromQL query:

```promql
sum by (site_id) (
  rate(
    http_requests_total{service="checkout", environment="prod"}
    [$__rate_interval]
  )
)
```

Assuming `http_requests_total` is a counter, `site_id` is a real label, and each request is measured once at the considered observation point, the query returns **requests/s per site**. It is **not enough for Geomap** if you only have the `site_id` series name/label.

### 6.1. Mapping Prometheus metrics to coordinates

A feasible workflow:

1. In Explore, verify that `site_id` actually exists and has **bounded/stable cardinality**.
2. Use an **Instant** query if you want one aggregated value per site over the rate window at a single evaluation time.
3. Normalize the result into a `site_id, requests_per_second` table.
4. JOIN with the `site_id → latitude, longitude` dimension via the data source, pipeline, or Grafana transformation **when there is a shared key and compatible field types**.
5. Verify there is exactly one row per site after joining; use Geomap markers with coordinates as the location mode.

With **Mixed data source** and transformations, join capability depends on data frame shape and Grafana version. Do not rely on a `region` label and expect the map to know AWS/GCP cluster locations automatically. For static coordinate data, it is better to manage it in an inventory/GIS or an owned tabular source.

### 6.2. Error ratio by site: a denominator is required

Assuming the `status` label holds HTTP status codes, the 5xx ratio by site is:

```promql
sum by (site_id) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (site_id) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[$__rate_interval]
  )
)
```

The result is a **0–1 ratio** when data is valid, not 0–100. Set color thresholds to match the raw values, e.g., `0.01` and `0.03` if a hypothetical policy alerts at 1% and 3%. You must check `site_id` label compatibility between numerator and denominator, behavior when the denominator is 0, and sites with missing series. **No data does not mean 0% errors**.

Do not take the arithmetic average of site error ratios and call it the country's error rate. If sites have different request volumes, the aggregated rate must be based on **total 5xx / total requests** over the same set; grouping by coordinates alone does not ensure the right formula.

## 7. PostgreSQL example: JOINing site identifiers to coordinates

Suppose there are two tables:

- `site_locations(site_id, latitude, longitude, display_name)`: trusted location catalog; each `site_id` has one valid row.
- `site_health(site_id, observed_at, requests_per_second, error_ratio)`: periodic measurement data, where each site may have multiple timestamps.

A **PostgreSQL query in Grafana** to retrieve the **latest record within the query range** for each site:

```sql
WITH latest AS (
  SELECT DISTINCT ON (site_id)
    site_id,
    observed_at,
    requests_per_second,
    error_ratio
  FROM site_health
  WHERE $__timeFilter(observed_at)
  ORDER BY site_id, observed_at DESC
)
SELECT
  l.site_id,
  l.display_name,
  l.latitude,
  l.longitude,
  h.observed_at AS "time",
  h.requests_per_second,
  h.error_ratio
FROM latest AS h
JOIN site_locations AS l USING (site_id)
ORDER BY l.site_id;
```

This example only works once two matching tables/fields exist. `$__timeFilter` is a Grafana PostgreSQL plugin macro; `DISTINCT ON` is PostgreSQL syntax, **not standard SQL** across all backends. Use a database account with minimal read-only privileges.

**Important:** “latest in range” **does not automatically mean data is fresh**. If a site stopped updating hours ago while the dashboard is set to Last 24 hours, the query can still return old values. You can add a freshness check against the range's reference timestamp and data policy, or display `observed_at` clearly in the tooltip. Do not fill 0 for sites with missing rows.

### 7.1. When locations have time-bounded validity

If a `site_id` changes coordinates or a device moves, joining with the current location can plot **historical data at the new location**. In that case, the dimension must have validity intervals (`valid_from`/`valid_to`) or a timestamped location source; the query needs to join the location valid **at the time the measurement occurred**. This is critical for logistics, IoT, or mobile telemetry.

## 8. Loki and Tempo data: geography may be an attribute, not ready-made coordinates

### 8.1. Loki: from JSON logs to a point table or regional metric

A log can contain `site_id`, `country_code`, or coordinate fields depending on the application schema:

```json
{
  "level": "error",
  "service": "checkout",
  "site_id": "danang-edge",
  "country_code": "VN",
  "message": "upstream timeout",
  "trace_id": "4f2c8ab40ff14708a68237b613bad4d1"
}
```

Example LogQL to explore structured logs:

```logql
{service="checkout", environment="prod"} | json
```

The initial result is **log records**, not necessarily a numeric table with `latitude/longitude` ready for Geomap. You can extract fields, convert to numbers, and JOIN with the inventory on `site_id` using appropriate pipelines/transformations. Do not put sensitive values like personal IPs or exact street addresses into markers/tooltips without authorization.

To compute the **ERROR log line count in a 5-minute window per site**:

```logql
sum by (site_id) (
  count_over_time(
    {service="checkout", environment="prod"}
      | json
      | level="error"
    [5m]
  )
)
```

This query is meaningful only if `site_id` already exists as a stream label or is properly extracted from JSON logs, and the list of sites has reasonable cardinality. The result is **log lines per 5-minute window**, not HTTP 5xx requests, and does not automatically contain coordinates; location mapping is still required. When logs are sampled/dropped or one request emits multiple lines, log counts do not represent the request error rate.

### 8.2. Tempo: traces do not automatically become Geomap points

Tempo stores spans with attributes, timing, and service relationships. Example TraceQL:

```traceql
{ resource.service.name = "checkout" }
```

This query finds traces associated with the service; it **does not produce location markers** unless telemetry carries appropriate geographic attributes and goes through a data processing step. Even if a trace contains `geo.country` or `site_id`, you must know whether that location belongs to the **client**, **edge**, or **server**, while accounting for sampling and retention before calculating regional rates.

For investigating slow requests, **Trace view/waterfall** remains more suitable than placing individual spans on a map. Geomap can serve as the drilldown entry point: select a PoP with a high error ratio → open Time series and Loki logs for the same site/time range → find `trace_id` to open Tempo.

## 9. Step-by-step Geomap panel configuration

Depending on the Grafana version and data source/plugin, field names or layer types may differ. The workflow below highlights what to verify:

1. **Explore first:** select the right data source/tenant, test the query and location concept. Determine whether the metric is a counter, gauge, or pre-aggregated data.
2. **Normalize the table:** ensure there are at least numeric `latitude` and `longitude`, or a supported geohash/lookup code, along with the value field to display.
3. **Create a panel and choose Geomap.** Pick a basemap/tile provider that works within Grafana's network and complies with operational policies.
4. **Add/select a data layer**, such as **Markers**. Select the appropriate location mode (coordinates/geohash/lookup) and bind the exact query fields.
5. **Select the value field** for size or color according to your goal: request count/rate, error ratio, latency, or device count. Do not mix units.
6. **Configure thresholds/scale:** if `error_ratio` returns 0–1, a 3% raw threshold in Absolute mode is `0.03`, not `3`. Note whether higher/lower is good or bad.
7. **Configure tooltip and legend:** `site_id`, location, measurement point, unit, timestamp, numerator/denominator of ratios, and location precision.
8. **Check zoom/center:** open the map around the region containing data; avoid zooming in too closely and creating an illusion of exact coordinates.
9. **Check for missing and overlapping data:** sites without locations, duplicate coordinates, swapped lat/lon fields, out-of-range values, stale values, unscraped sites.
10. **Add data links/drilldown:** from a marker to a dashboard or Explore filtered by `site_id`, with the same environment and time range. When logs have a trace ID, link to Tempo.
11. **Test variables:** for `environment`, `service`, and `region`, check exact label names in each source; variables do not replace backend/tenant permissions.
12. **Save and manage:** document location source, precision, aggregation method, thresholds, and limitations. If using dashboard provisioning, update the source via the review process.

### 9.1. Visual settings to understand

| Setting | Purpose | Pitfall |
|---|---|---|
| **Location mode** | Resolve coordinates from the right field | Confusing internal site codes with lookup-supported country codes |
| **Marker size** | Represent magnitude of a numeric quantity | Markers too small/invisible if scale is misconfigured or value is 0 |
| **Marker color** | Represent state/group/threshold | Coloring by error ratio while legend states requests/s |
| **Tooltip** | Show exact numbers and context | Omitting timestamp or location precision causes misinterpretation |
| **Initial view/zoom** | Let viewers see sufficient scope | Zooming in too tightly implies false precision |
| **Layer ordering/visibility** | Combine multiple layers | Layers obscuring each other or points rendered twice |
| **Refresh and time range** | Update data over time | Snapshot maps using Last not null can retain stale data |
| **Basemap** | Geographic background | May depend on external tile services/terms of use |

## 10. How to read a map without drawing wrong conclusions

### 10.1. Counts and rates are different

Suppose:

| Site | Requests in 5m | HTTP 5xx | 5xx ratio |
|---|---:|---:|---:|
| hanoi-edge | 10000 | 100 | **1%** |
| danang-edge | 200 | 20 | **10%** |
| hcm-edge | 30000 | 150 | **0.5%** |

If marker size uses **5xx count**, HCM appears larger than Da Nang because 150 errors > 20 errors. If color uses **5xx ratio**, Da Nang appears redder because 10% is higher. Both encodings are valid **if clearly defined and labeled**, yet they lead to different insights: how many users/requests may be impacted versus how anomalous each site's request set is.

Do not compute the “overall error rate” by averaging `(1% + 10% + 0.5%) / 3`, because the three sites have different traffic volumes. With this dataset, the total ratio is:

\[
\frac{100+20+150}{10000+200+30000}=\frac{270}{40200}\approx 0.00672 = 0.672\%
\]

### 10.2. Geo-IP is an estimate, not the user's exact location

If the backend assigns country/city by IP, remember that **VPNs, NAT, mobile networks, proxies, CDNs, and routing** can skew the region. A marker placed at a country's centroid represents only an **aggregated region**, not a user's street address or exact coordinates. Do not build maps of personal addresses or combine granular data that easily re-identifies individuals without proper basis, authorization, and purpose.

### 10.3. Point density does not equal error density

An area with many points on a map may simply have more devices, more requests, more logs, or denser sampling. To know which region has a **high error ratio**, you must calculate over a consistent population, denominator, and time range. If a site loses telemetry, **seeing no marker** does not mean the site is healthy; track inventory and data-ingestion health separately.

### 10.4. Coordinates are not geographic boundaries

A marker placed at a province/country centroid **does not describe the area or boundary of that region**. If the question requires regional analysis, a polygon/GeoJSON layer or a table by region code may be more appropriate, using boundary data from a trusted source. Do not enlarge markers to implicitly represent an entire territory without a defined radius.

## 11. Troubleshooting when Geomap does not display as expected

| Symptom | What to check | Resolution |
|---|---|---|
| No markers even though query returns numbers | Missing location fields or wrong location mode selected | Inspect raw data frame and lat/lon/geohash/lookup fields |
| Coordinates in the middle of the ocean | Swapped lat/lon, wrong unit, wrong sign, or wrong CRS | Verify each field against known sample points, convert to WGS84 decimal degrees |
| All markers stacked in one spot | Shared city/region coordinates, wrong join, or multiple rows/site | Check dimension keys, aggregation, and location precision |
| Internal site missing from lookup | `site_id` is not a supported lookup code | JOIN with a lat/lon inventory table; do not treat every code as geocodable |
| Markers too large/small | Size field has wrong unit, scale, or outliers | Check raw values and use a justified scale |
| Red color despite small error ratio | Query returns 0–1 while threshold uses 3 instead of 0.03 | Align query units with field thresholds |
| Map shows old markers after scrape loss | Reduce Last not null or picking last sample in a wide window | Display `observed_at`, bound sample age, check `up`/pipeline |
| A site in the region is missing | Filter/tenant/retention, missing join row, or null location | Compare inventory against sites with data; do not insert 0s |
| Multiple overlapping markers | Multiple timestamps/site, or multiple sites sharing representative coordinates | Pick a snapshot, aggregate on real keys, state precision clearly |
| Blank basemap while markers have data | Tile server, network, proxy, policy, or background config | Check basemap provider and tile loading |
| Heatmap darkest in high-traffic areas | Visualizing count/density instead of ratio | Separate “error count” questions from “error ratio” questions |
| Marker link opens Explore with `No data` | Missing time range, wrong label name, insufficient permissions/tenant, expired retention | Pass full context, verify query, permissions, and data |

### 11.1. Checking from source to geometry

```mermaid
flowchart TD
    A[Geomap not displaying properly]
    B{Does query return numeric data?}
    C[Check data source,<br/>time range, auth, ingest]
    D{Are locations valid?}
    E[Check lat/lon, geohash,<br/>lookup, or site mapping]
    F{One row/site and<br/>join on right key?}
    G[Reduce over time,<br/>fix dimension/join]
    H{Are size, color, tooltip<br/>units accurate?}
    I[Check scale, threshold,<br/>freshness, and legend]
    J[Verify with Table,<br/>Explore, and sample site]
    A --> B
    B -->|No| C
    B -->|Yes| D
    D -->|No| E
    D -->|Yes| F
    F -->|No| G
    F -->|Yes| H
    H -->|No| I
    H -->|Yes| J
```

## 12. Hands-on scenario: PoP dashboard by location

**Hypothetical context:** An SRE team operates three edge PoPs in Hanoi, Da Nang, and Ho Chi Minh City. Each PoP has a `site_id`, inventory coordinates, and HTTP metrics in Prometheus; Loki holds logs with `site_id`, and Tempo stores traces. The team wants to quickly answer: **“Which site has errors concentrated, where is it, and what data should we open to investigate?”**

### Step A — Prepare locations and metrics

1. In Explore, verify that `http_requests_total` is a counter with labels `site_id`, `service`, `environment`, and `status` (or substitute actual labels). Confirm each request is measured once at the right point.
2. Prepare an inventory table with `site_id`, `latitude`, and `longitude`; verify whether coordinates are **approximate** or approved PoP locations.
3. Run PromQL for requests/s by site and 5xx ratio by site from Section 6. Check sites with missing data, sample age, and 0/No data values.
4. JOIN the data by `site_id`, ensuring each site has **one row** and valid numeric field values. If the join multiplies rows, fix it before plotting.

### Step B — Design the Geomap

5. Create a panel named **PoP health map**. Choose Geomap, **Markers** layer, location from `latitude`/`longitude`.
6. Configure label = `site_id`, size = `requests_per_second`, color = `error_ratio` with hypothetical thresholds of 1%/3% (raw `0.01`/`0.03`). Clearly note that size and color carry different meanings.
7. Include in the tooltip: site name, requests/s, 5xx ratio, `observed_at`, and a location precision note.
8. Set initial zoom/center to cover all three points; verify positions against a Table and known sample locations.
9. Test removing coordinates for one site and creating two rows with the same `site_id`. Observe how the map reacts and apply proper cleanup instead of placing fake markers.

### Step C — Verify and drill down

10. Suppose Da Nang has 20 errors/200 requests (**10%**), Hanoi 100/10,000 (**1%**), and Ho Chi Minh City 150/30,000 (**0.5%**). Identify which site has the **most absolute errors** and which has the **highest error rate**.
11. Select Da Nang, open the error ratio/throughput Time series for that site around the error timestamp. Then open Loki filtered by `site_id` and the same time range to find timeout logs.
12. If logs yield a `trace_id`, open the corresponding trace in Tempo to inspect spans and dependencies. Explain why a single trace is insufficient to prove site-wide p95.
13. Simulate a site losing scrapes for 15 minutes. Do not treat a missing marker or stale color as a healthy site; add freshness and data coverage checks.
14. Save the dashboard with descriptions: what locations represent, how accurate the coordinates are, how units/thresholds were chosen, data sources, viewer permissions, and the provisioning process.

### Completion criteria

| Criterion | Evidence to present |
|---|---|
| Geomap decision | Explain why the “where” factor helps investigation |
| Location fields | Valid lat/lon system, or identifier with a clear mapping |
| Data frame | One appropriate record/point, site ID, metrics, timestamps |
| Formulas | Requests/s distinct from error ratio; ratio has the right denominator |
| Marker encoding | Size, color, label, and tooltip have distinct units/meanings |
| Missing data | Can detect sites without coordinates, No data, and stale values |
| Drilldown | Navigate from site → Time series → Loki → Tempo with matching time range |
| Operations and privacy | Use only publishable coordinates, appropriate permissions/tenants and retention |

## 13. Knowledge check

1. A table only has `site_id="hcm-edge"` and `request_rate` without lat/lon. Can you plot a Geomap immediately? What additional data is needed?
2. Distinguish **lat/lon coordinates**, **geohash**, **lookup-supported country code**, and **internal site identifier**.
3. Does a marker at a country's centroid prove users are located at that exact coordinate?
4. Why can't you compare three sites by simply averaging their three `error_ratio` values to infer the system-wide error rate?
5. A query returns 60 timestamps/site, but the map needs a single current state. What aggregation rule should you specify?
6. If a marker disappears after switching `environment`, what do you check before declaring the site down?
7. If a log contains `trace_id` but no location, can you use the trace ID as lat/lon?
8. Why isn't a heatmap of ERROR log counts automatically a heatmap of HTTP 5xx probability?

**Hints:** (1) needs mapping from `site_id` to location; (2) only lat/lon and geohash carry geometry, lookup depends on supported standard catalogs, site ID needs a dimension table; (3) no; (4) denominators differ; (5) controlled Instant/Reduce with freshness awareness; (6) labels, permissions, time range, ingest, join; (7) no; (8) one request can emit multiple logs, and total requests in the same region are required.

## 14. Takeaways

**Geomap should only be used when geographic location is a meaningful part of the operational question and the data can be verifiably mapped to locations.** You can use WGS84 coordinates, geohash, lookup-supported geographic codes, or internal identifiers joined with a location table. A marker is a representative point for a site, region, or client according to the **data definition**, not proof of the exact coordinates of every request. To read a map accurately, keep **units, denominators, time range, precision, freshness, sampling rate, and privacy** explicit. Combining Geomap with Time series, Table, Explore, Logs, and Tempo Trace view helps move from “where is the anomaly?” to “when did it happen, who is affected, and which signals explain it?” without mistaking displayed location for incident root cause.
