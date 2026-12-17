# Choose map layers and how to encode values by location

## 1. Goal: use maps to answer questions with a geographic dimension

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; and use **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze incidents. In the **Specialized Visualizations** chapter, this lesson focuses on **Geomap**: selecting a *map layer* and encoding metrics by location without causing viewers to confuse region, density, volume, and impact.

For example, a checkout system serves multiple regions. When error rates rise, engineers need to know **which region generates the most errors**, **which region has the highest error rate**, and **whether the incident is localized to one region or occurring simultaneously across many**. Maps reveal spatial distribution, but they **do not replace a Time series for the time dimension or a Table for exact ranking**.

After this lesson, you can:

1. Distinguish the **basemap** (geographic background) from **data layers** such as markers, heatmap, or GeoJSON, and select layers based on the operational question.
2. Prepare **latitude/longitude, geohash, location lookup, or GeoJSON geometry** data according to datasource and Grafana version capabilities.
3. Choose the right visual variables—**size, color, intensity/density, tooltip, and legend**—for count, rate, ratio, and latency.
4. Avoid dangerous mistakes: **swapping lat/lon, equating a region centroid with exact locations, coloring ratios without a denominator, reading heatmaps as absolute counts**, or double-counting when joining geographic metadata.
5. Use **Explore, Panel Inspect, and data links** to move from map hotspots to Prometheus metrics, Loki logs, and Tempo traces.
6. Verify **privacy, tile sources, performance, and location stability** before sharing a dashboard.

**Scope:** Grafana Geomap is a visualization; layer names and options depend on version, plugins, datasources, and deployment configuration. The examples below use core map capabilities and explicitly state when an advanced layer is available **only if supported by the environment**. Do not assume every Grafana installation ships with the same layer list, map tile services, or metric-driven polygon coloring.

## 2. When is a map useful, and when should it be avoided?

A map is useful when **location actually explains differences in the data**. “Service A is slower than service B” may only need a table or time series; “requests from one region have higher latency than another” justifies putting it on a map.

| Question | Initial presentation | Reason |
| --- | --- | --- |
| Which region generated the most HTTP 5xx in 15 minutes? | **Markers** by region; size by error count | Easy to locate and compare absolute impact |
| Which region has a high **5xx error rate**? | **Markers** colored by ratio + tooltip with denominator | Color conveys thresholds; avoids equating 10/100 with 1/1 |
| Which areas have concentrated events/users? | **Heatmap** if point data and sample density are suitable | Shows relative density/distribution, not exact counts per point |
| Need to shade a province/country by an aggregated metric? | **GeoJSON/polygon** layer if supported and geometry/join keys are reliable | Shows geographic extent; must control for area bias |
| Want to view a delivery route or regional links? | **Route/Network** if supported by the layer and data represents real routes/links | Endpoints and link values must be real data |
| Which region ranks highest by p95 latency, regardless of geography? | **Table** or Bar chart, optionally paired with Geomap | Exact ranking is clearer in a table |
| At what minute after deploy did error rate increase? | **Time series**, adding a map only for regional breakdown | A static map does not show full temporal progression |

**Decision rule:** if removing location still allows the question to be answered completely, Geomap is unnecessary. A map with many colorful dots may look nice, yet be harder to read than a sorted table with clear denominators and units.

## 3. Geomap architecture: basemap and data layers

A Geomap visualization has two core concepts:

- **Basemap (background layer):** provides coastlines, borders, terrain, place names, and geographic context. The background may use tile-based maps or another configured provider; the specific choice depends on installation, licensing, and network policy.
- **Data layers:** draw your information on top of the background: **markers**, **heatmap** density regions, **GeoJSON** geometries, or route/link types if your Grafana version supports them.

```mermaid
flowchart TD
    A["Datasource: Prometheus / Loki / SQL / Tempo"] --> B["Query metrics with time range and region key"]
    C["Coordinate metadata or geographic geometry table"] --> D["Join on exact location key"]
    B --> D
    D --> E["Grafana data frames"]
    E --> F{"What do you want to show?"}
    F -->|"Points and specific values"| G["Marker layer: location, color, size"]
    F -->|"Event density"| H["Heatmap layer: points, weights if supported"]
    F -->|"Region extent"| I["GeoJSON/polygon layer if supported"]
    G --> J["Geomap + basemap + tooltip + data links"]
    H --> J
    I --> J
    J --> K["Explore/Inspect to verify and drill down"]
```

**The basemap does not compute metrics.** Switching from a light to a dark background or changing the tile provider does not alter the PromQL query. Conversely, switching from a marker layer to a heatmap changes **how the data is perceived**, even when the query stays identical.

### 3.1. Layer features are not always present in every version

**Markers** and **Heatmap** are the two most common types when working with Geomap point data. **GeoJSON**, **Route**, **Network**, **Night/Day**, or specialized map integrations may exist or have different names/settings depending on version, plugins, and features. If a layer does not appear in the editor, **do not install unapproved plugins on production systems**; check your running version's capabilities and use an organization-approved equivalent.

### 3.2. Multiple layers on one map

If your Grafana version supports adding multiple data layers, a clear layout is:

- Light basemap with moderate contrast.
- Markers **sized by request count** and **colored by error rate**.
- A GeoJSON region boundary layer strictly for context (if available), **without obscuring markers**.
- Tooltips showing only fields that aid verification: region name, requests, errors, error rate, time range, and units.

Too many layers with saturated colors or inconsistent legends can cause viewers to misread what a point means. In Grafana, each layer can have its own data selection and configuration; inspect which fields each layer actually consumes.

## 4. Preparing location fields: coordinates, geohash, lookup, and GeoJSON

Grafana needs a way to identify **geographic objects**. Options depend on the layer type and data.

| Positioning method | Illustrative input | When to use | What to verify |
| --- | --- | --- | --- |
| **Latitude + longitude** | `latitude=10.8231`, `longitude=106.6297` | Reliable point or region-centroid coordinates exist | Numeric type, order of the two columns, coordinate system |
| **Geohash** | A valid geohash string produced by the data source | Source already encodes cells/points as geohash | Geohash precision and layer/version support |
| **Location lookup** | Location code in a supported catalog | Only country/region codes compatible with the lookup set exist | Code actually recognized; precision of representative location |
| **GeoJSON** | `Point`, `Polygon`, `MultiPolygon` geometries with properties | Custom boundaries or geometries are needed | Valid GeoJSON, join keys, data loading permissions, and Grafana version support |

For common latitude/longitude pairs, use **WGS 84 / EPSG:4326** when the data source and layer expect geographic coordinates in decimal degrees:

- `latitude` in the range **−90 to +90**.
- `longitude` in the range **−180 to +180**.
- In **GeoJSON** coordinates, the order is **[longitude, latitude]**, **not** `[latitude, longitude]`.
- A `null` or out-of-range value must be flagged as **unlocatable**. Do not assign `(0, 0)` as a fallback for missing locations: that point sits off the coast of West Africa, distorting the distribution.
- Check raw values via **Inspect → Data** rather than assuming a point “near Vietnam” has valid coordinates.

Example of a structurally valid **Point** GeoJSON (illustrative shape only; does not imply Grafana automatically maps every property to color/size):

```json
{
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "properties": {
        "region": "hcm",
        "requests": 30000,
        "errors_5xx": 600,
        "error_pct": 2.0
      },
      "geometry": {
        "type": "Point",
        "coordinates": [106.6297, 10.8231]
      }
    }
  ]
}
```

**Important:** a city/region representative centroid is not the coordinate of individual requests. If a marker is placed in central Ho Chi Minh City because all requests carry `region=hcm`, it represents **a regional aggregation**, not proof that requests originated at that exact coordinate.

## 5. Consistent sample dataset: checkout incident by region

Suppose all checkout response events over **15 minutes**, within environment `prod`, are grouped into four regions. The locations below are **representative coordinates near city centers**, not specific user, data center, or device locations.

| region | latitude | longitude | requests (15m) | errors_5xx (15m) | 5xx rate (%) |
| --- | ---: | ---: | ---: | ---: | ---: |
| hanoi | 21.0285 | 105.8542 | 12.000 | 120 | 1,0 |
| danang | 16.0544 | 108.2022 | 1.000 | 100 | 10,0 |
| hcm | 10.8231 | 106.6297 | 30.000 | 600 | 2,0 |
| singapore | 1.3521 | 103.8198 | 8.000 | 24 | 0,3 |
| **Total** | — | — | **51.000** | **844** | **≈ 1,65** |

The formula per region is:

```text
error_pct(region, 15m)
    = 100 × errors_5xx(region, 15m) / requests(region, 15m)

hcm:    100 × 600 / 30000 = 2,0%
danang: 100 × 100 / 1000  = 10,0%
```

Two investigation goals can lead to two different marker encodings:

- **Absolute impact:** `hcm` has **600 errors** and the highest request volume; a marker **sized by `errors_5xx`** stands out here.
- **Relative risk:** `danang` has **10% errors**, the highest rate; a marker **colored by `error_pct`** makes this region prominent.

If you choose **size by error count** and **color by error rate**, the tooltip must show both **`errors_5xx` and `requests`** so viewers understand why `hcm` is larger while `danang` has a stronger warning color.

**Never display only “10%” while hiding the sample count**: 1 error out of 10 requests is also 10%, yet its operational impact and statistical stability are vastly different.

### 5.1. System-wide error rate must be computed from summed numerators/denominators

With the sample dataset:

```text
total_errors = 120 + 100 + 600 + 24 = 844
total_requests = 12000 + 1000 + 30000 + 8000 = 51000
global_error_pct = 100 × 844 / 51000 ≈ 1,65%
```

**Do not take a simple average** of `1%`, `10%`, `2%`, and `0.3%` to derive the system-wide error rate. The overall rate must be **total errors divided by total requests**. When using a heatmap or choropleth, the denominator principle remains the same.

## 6. Marker layer: location, size, color, and tooltip

With one data row per region, **markers** are usually the clearest starting point.

| Visual channel | Recommended field | Meaning | Notes |
| --- | --- | --- | --- |
| **Location** | `latitude` and `longitude` | Representative region on the map | Do not treat a centroid as the exact location of each event |
| **Size** | `errors_5xx` or `requests` | Absolute magnitude in the same window | Size range must be bounded so large points do not hide others |
| **Color** | `error_pct` or `p95_latency_ms` | Severity via thresholds or continuous scale | Thresholds/units must align with real SLIs |
| **Tooltip** | `region`, `requests`, `errors_5xx`, `error_pct`, time | Allows readers to verify marker contents | State time range, denominator, and representative region |
| **Data link** | `region`/`service`/`environment` | Navigate to detailed dashboard or Explore | Pass exact filters/time range; avoid sensitive IDs |

Practical table example:

- **Marker size = HTTP 5xx count in 15 minutes**; large size suggests high error volume impact, not necessarily a high rate.
- **Marker color = 5xx rate (%)**; you can test illustrative thresholds: `<1%` low, `1–5%` needs review, `≥5%` high. These are **not standard SLOs**; use actual organizational thresholds.
- **Tooltip = “Da Nang — 100 5xx / 1.000 requests (10%), Last 15m”**.

Do not share a single color legend while mixing markers colored by `req/s` with markers colored by `%` in the same group without distinction. If layer overrides are used, verify the field unit of every layer.

### 6.1. Point size is not strictly proportional area

Many renderers map **data values** to **pixel radius or diameter**, potentially using different min/max bounds or scaling algorithms. A circle with twice the diameter does not necessarily represent **twice as many errors**. When exact value comparisons matter, pair tooltips with an accompanying Table.

Additionally, `600 errors` in hcm and `100 errors` in danang are counts over a **15-minute window**, not rates of `600 req/s` or `100 req/s`. Label the size channel **5xx count (15m)**.

### 6.2. Overlapping markers at identical coordinates

If you send one row per `(region, service, status)` sharing the same centroid, Geomap may draw overlapping markers. Viewers see only the topmost marker and assume other services have disappeared.

Ways to handle this:

1. **Aggregate to the right grain in the query**, e.g., one row per region when the goal is overall checkout errors.
2. **Filter service via a dashboard variable**, avoiding stacking everything onto one centroid.
3. Choose a multi-layer or grouped display mode supported by your version if needed.
4. Place a detailed **Table** by service/region alongside Geomap rather than forcing every metric onto a single marker.

Do not apply random coordinate jitter to critical data without documenting it, as it can mislead readers about true locations.

## 7. Heatmap layer: density does not equal individual point counts

A **geographic heatmap** typically depicts **point density or distribution intensity** via color/opacity. It suits datasets with many spatially distributed events, such as telemetry event frequency across small areas within a timeframe.

Differences from markers:

- Markers let you ask **what is the value of a specific region?** (via per-point tooltips).
- Heatmaps help ask **which areas have a higher concentration of events relative to other areas?**
- Hotspot size can depend on **radius/kernel, zoom, weights, and aggregation** settings in the layer. A “hot blob” is not a real geographic boundary.
- If each region only has one centroid with a large `errors_5xx` value, an **unweighted** heatmap may treat every centroid as **one point**, so a `600 errors` region will not appear six times stronger than a `100 errors` region. If your version supports a **weight field**, verify whether it uses `errors_5xx` or simply counts points.

**Misinterpretation example:** a city sending many request logs to Loki may look “hot” on a heatmap simply due to **high traffic**, not a **high error rate**. To map risk by rate, compute `errors / requests` at the same grain and feed it into a supported encoding; a heatmap of log line density is not equivalent to an SLO error rate.

### 7.1. Radius and zoom alter perception

When zoomed out, separate hotspots can merge. When zoomed in, the same data can split into small hotspots. If viewers use a heatmap to compare before and after an incident, keep the **same time range, same point/weight definition, and same layer settings**, then check sensitivity across zoom levels.

A heatmap shows “where things cluster,” but it **cannot clearly convey denominators and exact values**. Include a `region, requests, errors, error_pct` Table whenever decisions depend on thresholds or actual impact.

## 8. GeoJSON and boundary layers: coloring regions instead of just points

If your Grafana version or plugin supports a **GeoJSON layer**, you can supply geometries such as `Polygon`/`MultiPolygon` to represent country borders, provinces, network clusters, or organization-defined zones. Such a layer is helpful when the question is framed **by a specific administrative/coverage unit** rather than point locations.

Coloring regions by metrics (often called a *choropleth*) requires these components:

1. **Approved polygon geometry** with known coordinate system and update timestamp.
2. **Stable region key** in polygon properties, e.g., `region_id`.
3. **Aggregated metrics sharing the same key** and time window, e.g., `errors_5xx` or `error_pct`.
4. **Data-to-geometry join and styling mechanism** supported by the layer/version. Do not assume every GeoJSON layer automatically reads query fields to color polygons by value.
5. **Legend, no-data color, and tooltip** clarifying values, denominators, and geographic scope.

A common bug occurs when one system uses `Ho Chi Minh City`, another uses `HCMC`, and the GeoJSON uses `Thành phố Hồ Chí Minh`. Joining by name drops regions or mismatches them. Use **standardized IDs** and check unmatched regions before rendering the map.

### 8.1. Region area is a misleading “visual variable”

If two regions both have **100 errors** but one covers a vast area on the map, shading them the same color makes the larger region look more severely impacted because it occupies more pixels. Conversely, a tiny metropolitan area with a high error rate may be hard to spot.

To avoid this:

- Use appropriate **normalized rates/values** when asking about relative risk, while **displaying the denominator**.
- Supplement with a **Table or markers** for small critical regions.
- Clarify what the boundaries represent: request origin, server location, customer region, or administrative zone.
- Do not infer user count or request volume from **polygon area** without supporting data.

## 9. Route and Network: only draw lines when data captures real relationships

Some Grafana versions/additional layers support drawing **routes/paths** or **network links** between locations. This helps for shipping routes, inter-region data paths, or explicitly instrumented hops.

Prerequisites:

- Actual **start–end points** or coordinate sequences describing the route/connection.
- Appropriate **direction, time, and value type**: bytes/s on the link, inter-region latency, requests traversing a path.
- Arrow direction, thickness, color, and legend **must not imply actual data flow if the query only shows correlated errors between two regions**.
- A single pair of points can have **two distinct traffic directions**; merging both directions loses semantics.

**Do not infer network routes from a Tempo trace** unless telemetry actually records those geographic locations or links. A trace containing service spans does not prove requests traversed a specific physical route; services can be multi-region and traffic dynamically load-balanced.

If your Grafana instance lacks a suitable layer, a Table/Time series alongside a verified architecture diagram is better than guessed lines.

## 10. Preparing geographic data before it reaches Grafana

Many observability sources **do not carry coordinates natively**:

- **Prometheus** typically exposes labels like `service`, `cluster`, `region`, `zone`; the `region` label is a **region name or code**, not coordinates.
- **Loki** stores log events, timestamps, and stream labels; if logs contain IP addresses or regions, converting to coordinates requires an enrichment pipeline, metadata, and privacy controls.
- **Tempo** stores trace/span attributes; a span with `cloud.region` can group by cloud region, but it is not user GPS.
- **SQL/warehouses** are often convenient for joining a `region → latitude/longitude` dimension table and aggregating events on the same key.

```mermaid
flowchart LR
    A["Metrics or events by region_id"] --> C["Aggregate over same time range"]
    B["Metadata region_id → latitude, longitude"] --> D["One-to-one join on region_id"]
    C --> D
    D --> E["One row per region in query result"]
    E --> F["Geomap markers + detailed Table"]
    F --> G["Data links to Explore, Logs, Traces"]
```

**The grain must match:** if a metrics query groups by `(region, service)` while the location table has **multiple rows per region**, a one-to-many join can multiply counts and distort marker color/size. Conversely, if lookup metadata lacks a newly added region, dropped rows can make the map look “less error-prone” even though raw query data exists.

### 10.1. Explicitly choose what location type is represented

A label `region="hcm"` can have at least three meanings:

1. **Customer serving region** – near the user area.
2. **Infrastructure region** – where clusters/servers process requests.
3. **Operational classification region** – an administrative grouping that may not match physical borders.

Using a point representing the **customer** area to conclude “the datacenter in hcm is failing” is an invalid inference. The dashboard should clearly label **“Regional request origin (aggregated centroid)”** or **“Serving cluster region”** according to the true definition. Exact individual user locations are rarely necessary and may not be permitted for storage.

## 11. SQL example: one row per region, aligned window and denominator

Suppose there are two **illustrative** PostgreSQL tables (not default Grafana schemas):

- `http_request_events(event_time, environment, region_id, status_code, duration_ms)` – one row per **completed HTTP response**, recorded consistently.
- `region_centroids(region_id, latitude, longitude, display_name)` – **exactly one row per `region_id`** with properly governed WGS84 representative coordinates.

Query for **Format: Table**, within the currently selected Grafana time range:

```sql
WITH per_region AS (
  SELECT
    region_id,
    COUNT(*) AS requests,
    COUNT(*) FILTER (
      WHERE status_code BETWEEN 500 AND 599
    ) AS errors_5xx,
    percentile_cont(0.95) WITHIN GROUP (
      ORDER BY duration_ms
    ) AS p95_duration_ms
  FROM http_request_events
  WHERE $__timeFilter(event_time)
    AND environment = 'prod'
  GROUP BY region_id
)
SELECT
  r.region_id AS region,
  l.display_name,
  l.latitude,
  l.longitude,
  r.requests,
  r.errors_5xx,
  ROUND(100.0 * r.errors_5xx / NULLIF(r.requests, 0), 2)
    AS error_pct,
  r.p95_duration_ms
FROM per_region AS r
JOIN region_centroids AS l
  ON l.region_id = r.region_id
ORDER BY r.errors_5xx DESC, r.region_id ASC;
```

**Reading the result accurately:**

- `requests` and `errors_5xx` are **counts over the entire selected time range**, not req/s.
- `error_pct` is the 5xx rate over **total responses in the same region and window**; use the `Percent (0–100)` unit.
- `p95_duration_ms` is the percentile of **raw event durations in the region**, not an average of p95s across multiple services.
- `latitude` and `longitude` come from the **centroid metadata table**, not exact per-request coordinates.
- `JOIN` may drop regions missing from metadata. To check for missing data, compare region counts before/after joining; you can use `LEFT JOIN` in a diagnostic query to spot null coordinate fields and fix metadata.
- The sample dataset in Section 5 is assumed to have gone through a similar aggregation and join process.

If the source data has no rows when traffic is absent, SQL will **not automatically emit a `0 requests` marker** for that region. To detect “regions with no data,” you need a list of expected regions and explicit left-join/`NO_DATA` flagging logic rather than fabricating coordinates or zero values.

### 11.1. Filtering valid coordinates

Before rendering, verify:

- `latitude BETWEEN -90 AND 90` and `longitude BETWEEN -180 AND 180` when non-null.
- No sentinel `0,0` or `999` values used as “unknown” coordinates.
- `region_id` has no duplicates in `region_centroids`.
- Metadata location matches **business meaning**, not just “somewhere near the place name” on the map.
- Metadata update timestamps align when service regions or infrastructure change.

For low-precision data (country codes only), do not invent fake GPS coordinates to display as exact points.

## 12. Prometheus: a region label alone is not enough to draw a map

If Prometheus has a hypothetical counter `http_requests_total` with labels `environment`, `region`, and `status`, you can compute response growth over 15 minutes:

```promql
sum by (region) (
  increase(
    http_requests_total{environment="prod"}[15m]
  )
)
```

And 5xx count:

```promql
sum by (region) (
  increase(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[15m]
  )
)
```

5xx rate (%) over the same region:

```promql
100 *
sum by (region) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum by (region) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
```

**Window warning:** `increase(...[15m])` returns an **estimated count over 15 minutes**; `rate(...[5m])` returns the **rate over the last 5 minutes** when evaluated as Instant. Do not label both as “15-minute error rate.” To map end-of-window aggregated results, **Instant** mode may be more appropriate than a **Range query returning many timestamps** when each marker only needs one value per region.

These queries **lack latitude/longitude**. For Geomap to plot accurately, you must add **location metadata** via a reliable join (at the storage/query layer, through verified transformations) or use built-in **location lookup** if your region codes are genuinely supported. Do not assume a string like `region="ap-southeast-1"` is automatically understood by Grafana as exact AWS region coordinates.

### 12.1. Missing 5xx series and zero traffic

If an exporter only emits 5xx series when errors occur, `sum by(region)` in the numerator may **omit a region** even when total traffic exists. Division then fails to produce 0%. Design instrumentation/missing-numerator rules so “no errors” is never confused with “lost telemetry.”

When traffic is zero, `0/0` is **undefined**. A green 0% marker in a region with no data is a dangerous signal. Use a separate layer/indicator for **data freshness**, time range, and sample count.

## 13. Loki and Tempo: adding location responsibly

### 13.1. Loki: log location is not automatically where users see errors

Example LogQL counting log lines containing `timeout` by `region` label, assuming labels exist:

```logql
sum by (region) (
  count_over_time(
    {service_name="checkout"} |= "timeout" [15m]
  )
)
```

The result is **log line count**, not failed request count. If each retry writes three log lines, a log-count marker can exceed what the request SLI shows. `region` might reflect **where the pod runs**, not where the client is located.

A **GeoIP** enrichment step (if permitted, with valid IP sources and clear security policies) still produces only an **estimated location**, typically near city/region granularity, not a street address or GPS. Proxy, VPN, CDN, or NAT IPs can differ from where the user physically is. Do not assume IP addresses may be published as locations on a public dashboard.

### 13.2. Tempo: traces do not have a geographic map by default

Traces/spans in Tempo can carry `service.name`, `cloud.region`, or instrumentation-provided region metadata. However, **span locations** do not automatically form the geographic route of a request. If the system has regional trace/span metrics and a matching metadata table, you can aggregate **observed traces/spans** onto a map, provided you understand the **sampling** policy.

A hot region among sampled traces **does not automatically correspond** to the region with the highest system-wide request error rate. Use Tempo to **drill down** into a trace ID, inspect dependencies, and spot slow spans, while relying on properly covered metrics sources for overall request error rates and traffic.

## 14. Color, size, units, and legend: avoid “colorful but low-information”

### 14.1. Three metric types require three different readings

| Metric | Value | Unit and meaning | Display guidance |
| --- | --- | --- | --- |
| `requests` | 30.000 | Responses **in 15 minutes** | Marker size or column in tooltip |
| `errors_5xx` | 600 | Error responses **in 15 minutes** | Marker size if prioritizing impact |
| `error_pct` | 2,0 | **% (0–100)** of 5xx / total responses | Color by thresholds with accompanying denominator |
| `p95_duration_ms` | 850 | **Milliseconds** in region | Color/tooltip or separate panel; do not sum p95s |
| `request_rate` | 300 | **Requests/second** over rate window | Size/color usable, but explicitly note it is not a count |
| `sample_age_seconds` | 90 | **Seconds** from latest sample to check time | Separate freshness signal; does not vanish at 0 errors |

Example **illustrative thresholds** for `error_pct`:

- Low: below 1%.
- Needs investigation: from 1% to below 5%.
- High: 5% and above.

These thresholds are **illustrative only**, not SLOs. If the query already multiplies by 100, absolute thresholds are `1` and `5`, not `0.01` and `0.05`. Choose the matching `Percent (0–100)` unit; do not multiply by 100 a second time during display.

### 14.2. Size, color intensity, and area can hide skew

- A large marker does not necessarily have a **high error rate**; it may just have **high traffic**.
- A dark hotspot on a heatmap does not necessarily contain **many affected users**, as heatmaps can reflect point density.
- A wide polygon does not necessarily suffer more impact than a small polygon.
- When setting min/max marker sizes, two very different values can be **clamped** to similar visual sizes; tooltips must show exact numbers.
- If a metric has **outliers**, a continuous color scale can make all normal values look identical. Use well-defined thresholds and a clear legend.

**Do not mix units:** `errors_5xx` (count) and `error_pct` (%) cannot be summed, placed on the same numeric scale, or share an unannotated legend. When using multiple differently styled layers, label each separately.

### 14.3. Missing values must be a visible state

A region with missing coordinates, missing metrics, or a zero denominator is **not equivalent** to a region with a 0% error rate. You should have:

- `NO_LOCATION` flag when reliable coordinates are unavailable.
- `NO_DATA` or `STALE` flag when telemetry is missing or too old.
- `NO_TRAFFIC` flag when evidence confirms 0 requests, distinguishing an undefined ratio.
- A **Table listing expected regions that have no marker**, since they are easily overlooked completely on a map.

These flags are **dashboard data-design conventions**, not default Grafana Geomap state names.

## 15. Time, sparse data, and map movement

Geomap cannot natively answer **“at what minute did the hotspot start?”** if each region only has one snapshot row. Distinguish:

- **Instant query / snapshot**: one result per region at evaluation time; suited for status maps or totals over a defined window.
- **Range query**: multiple timestamps per region; feeding all directly into a marker layer can create overlapping points at the same coordinates.
- **Time picker**: selects the queried time range; does not automatically rewrite calculation windows inside `rate(...[5m])` or `increase(...[15m])`.
- **Auto-refresh**: only re-runs browser queries; it does not make logs/traces ingest faster.

For `requests in last 15m`, the panel title should specify it is a **rolling 15-minute window** whose values can change on every refresh. To investigate “since when,” users should open a **Time series for the same region/time range** as the selected marker.

If logs/traces arrive late, a region's marker may temporarily appear smaller or lighter than reality. Do not treat a snapshot right at `now` as final proof of impact if the pipeline has significant ingestion lag. Consider showing **sample age/ingest lag** or shifting the end of the time range back appropriately when complete counts are required.

## 16. Choosing a basemap: geography, accessibility, and policy

The basemap provides context but depends on **map services, tiles, network access, and licensing**.

When selecting a background, check:

| Criterion | Question to ask | Why it matters |
| --- | --- | --- |
| **Contrast** | Does the background make markers and text hard to read? | Overly dark/busy backgrounds can obscure warning signals |
| **Appropriate detail** | Do you need countries, cities, or network lines? | Too much detail distracts; too coarse fails to orient |
| **Tile source** | Where are tiles loaded from, and is network access allowed? | Air-gapped/private deployments may fail to load external backgrounds |
| **License/attribution** | Are attribution, API keys, or usage limits required? | Avoids violating provider terms |
| **Privacy** | When loading external maps, is any info transmitted outward? | Must check request URLs, coordinates, viewer IPs, and data policies |
| **Reliability** | Does the background work if a datasource fails or Internet drops? | A blank map background must not be mistaken for missing metrics |
| **Consistency** | Are style and zoom fixed when comparing different times? | Changing backgrounds or zoom levels easily causes flawed comparisons |

Many deployments use map backgrounds configured in Grafana (such as public or private tile sources). **Never assume** any provider is always free, reachable, licensed, or pre-installed. Before using external backgrounds, verify organizational policy and actual Geomap configuration.

**Distinguish background errors from data errors:** if tiles fail to load while markers still appear, it may be a **basemap network/API key/CORS or CSP** issue, not necessarily Prometheus/Loki/Tempo failing to return metrics. Conversely, a normal background with no markers points to query/field mapping/coordinate issues.

## 17. Performance, privacy, and location data safety

### 17.1. Cardinality and point density

A map with 50 regional points is usually far easier to understand than one with 500,000 raw request events. When data is too dense:

- **Aggregate by region and time window** cleanly at the datasource.
- Reduce point/series counts intentionally; do not take an unrepresentative sample and call it the true distribution.
- Use heatmaps for density questions, markers/clusters for specific points, and Top N tables for rankings.
- Avoid shipping raw logs/traces to the browser just to plot lots of markers.
- Monitor **query duration, frame size, time range, refresh rate, and render latency**.

### 17.2. Sensitive locations

Exact coordinates can expose **locations of users, employees, devices, deployment sites, or sensitive infrastructure**. A widely shared dashboard should not inadvertently leak those coordinates.

Safe practices:

1. **Use the lowest precision necessary**, such as region/province or approved centroids rather than personal GPS.
2. Enforce **datasource/dashboard permissions** and restrict who can view raw data, Explore, and data link URLs.
3. If an external tile source or plugin sends requests to third parties, assess **what data could leak via requests** before enabling it.
4. Do not place **IPs, trace IDs, user IDs, or API keys** in tooltips or public dashboard URLs unnecessarily.
5. For inferred locations (GeoIP, region lookup), clearly label the **estimation precision**; never present them as exact locations.
6. Respect data retention and processing policies; do not “anonymize” merely by changing marker colors if the underlying coordinates still identify individuals.

## 18. Connecting maps with Explore, logs, and traces for incident investigation

A good map is a **starting point**, not the final destination of an investigation.

```mermaid
flowchart TD
    A["Geomap: region=danang warning color 10% errors"] --> B["Tooltip: 100 errors / 1000 requests, Last 15m"]
    B --> C["Table: compare against hanoi, hcm, singapore"]
    C --> D["Prometheus Time series: error rate, traffic, latency by region"]
    D --> E["Explore Loki: checkout logs for same region and time range"]
    E --> F["Tempo: verified trace ID, inspect spans/dependencies"]
    F --> G["Cross-check data, deploy events, telemetry source, conclude"]
```

A practical analysis flow:

1. **Select region:** the `danang` tooltip shows 10% 5xx in 15 minutes, with 100 errors/1,000 responses.
2. **Check scale:** `hcm` is only 2% yet has 600 errors; decide whether the priority is *rate risk* or *absolute impact*.
3. **Check time:** open a Time series filtered by `region=danang` to see when errors started and whether traffic rose or dropped simultaneously.
4. **Open Explore Loki:** use matching `region` and `service` labels to find logs in the same time range. If logs are absent, check labels/ingestion before concluding there were no errors.
5. **Trace in Tempo:** follow a real trace ID or configured data links/derived fields; inspect spans, durations, and slow dependencies. Do not assume every request has a trace if sampling is active.
6. **Verify:** cross-check the original query, labels, denominator, metadata location, and independent signals; after remediation, verify **error rate, error count, and data freshness**.

When configuring **data links** on a marker or detail table, pass `region`, `service`, `environment`, and time range as supported by your Grafana version. **Test every link live**: not all layers or marker elements support identical click/tooltip behaviors.

## 19. Hands-on in Grafana: from data table to Geomap

This lab can use the hypothetical PostgreSQL setup from Section 11, an existing datasource returning equivalent fields, or the illustrative dataset from Section 5 for conceptual design. You do not need to create new datasources or install plugins if the environment prohibits it.

### Step 1 — Write a specific question

Goal: **“Over the selected 15 minutes, which region has the most 5xx errors and which region has the highest 5xx rate?”** Choose **one marker map** and **one Table** to avoid relying solely on color or size.

### Step 2 — Verify the query in Explore

For SQL, run the query from Section 11 adapted to your actual schema with **Format: Table** if selectable. Verify one row per `region`, valid numeric `latitude`/`longitude`, and accurate units for `requests`, `errors_5xx`, and `error_pct`. For Prometheus, pull a snapshot by `region` and determine how to attach managed coordinate metadata.

### Step 3 — Create the Geomap panel

Create a panel on your lab dashboard or an editable copy. Select **Geomap**. In layer settings, choose **Markers** if supported, set **Location mode = Coordinates** (or equivalent), and map `latitude` and `longitude`. Verify markers sit near the representative locations of Hanoi, Da Nang, Ho Chi Minh City, and Singapore.

### Step 4 — Choose meaningful size and color

Configure **size by `errors_5xx`** and **color by `error_pct`** using the field/style controls supported by your version. Pick illustrative colors/thresholds; ensure `Percent (0–100)` is set for the rate. If the plugin cannot encode two fields directly as expected, use **two separate marker layers/panels** or a companion Table rather than misbinding fields.

### Step 5 — Try Heatmap and note the difference

In the lab copy, try switching to Heatmap. Observe whether hotspots reflect **point density** or **`errors_5xx` weights** (if supported). Note why four centroids are unsuitable for inferring street-level request density; avoid interpreting hotspots as customer GPS.

### Step 6 — Add a verification Table

Add a Table `region | requests | errors_5xx | error_pct`, sorted descending by `errors_5xx`. Compare: **`hcm` leads by error count; `danang` leads by error rate**. Try sorting by `error_pct` in the Table and explain why the row order changes while the map data stays unchanged.

### Step 7 — Test missing data and bad coordinates

Temporarily simulate a missing coordinate case, e.g., a region absent from metadata **in the lab copy**. Open Inspect → Data to see whether it becomes `null` or drops via the join. Fix the metadata/query; **do not default to (0,0)**. Test swapping latitude/longitude on simulated data and observe the wrong placement; restore valid mappings afterward.

### Step 8 — Check basemap, zoom, and security

Test a policy-compliant background and verify labels/markers remain legible on both light and dark themes if applicable. If tiles fail to load, troubleshoot background errors separately from query errors. Review tooltips, coordinates, and data links to ensure no personal IPs, tokens, or sensitive identifiers leak.

### Step 9 — Drill down and save

From the `danang` marker or Table row, test opening a detail dashboard/Explore for the same region and time range. For Loki/Tempo, follow only real configured links. Save the dashboard if authorized; for **provisioned** dashboards, update the config source/Git per workflow or use an allowed copy. Reload and verify layers, mappings, units, legend, positions, and links remain intact.

## 20. Case study: the “reddest” map is not the place with the most errors

A dashboard displays four regional markers. The **Da Nang** marker is colored red for **10% 5xx**, while **Ho Chi Minh City** is colored yellow for only **2% 5xx**. An on-call engineer prepares to prioritize Da Nang immediately because it is the reddest.

Upon checking the tooltip and Table, the team sees:

- Da Nang: **100 errors / 1.000 requests**.
- Ho Chi Minh City: **600 errors / 30.000 requests**.
- Hanoi: **120 errors / 12.000 requests**.
- Singapore: **24 errors / 8.000 requests**.

If the goal is **reducing absolute failed requests**, Ho Chi Minh City deserves attention for its **600 errors**. If the goal is finding the region with an **anomalous error rate**, Da Nang warrants investigation because 10% exceeds other regions. **Both goals are valid**, but the prioritization criterion must be explicit.

The investigation also uncovered that a new region's marker was missing because the SQL query used an `INNER JOIN` while `region_centroids` lacked the new region code. Fewer points on the map did not mean fewer errors in the system.

The team fixed this by:

1. Updating location metadata and checking unmatched regions before rendering.
2. Keeping **color by rate**, **size by absolute errors**, and tooltips showing **denominator and time range**.
3. Using Table and Time series to cross-check counts, freshness, and temporal progression.
4. Checking logs and traces per region while distinguishing serving regions from user geography.
5. Explicitly noting **“Markers represent aggregated regional centroids, not request GPS locations”**.

**Lesson:** maps communicate “where” very powerfully, yet can tempt viewers to conflate **color, area, density, rate, and count**. You must intentionally encode and explain each quantity.

## 21. Common mistakes and fixes

| Mistake or sign | Why it is dangerous | Fix |
| --- | --- | --- |
| Swapping `latitude` and `longitude` | Markers land on the wrong continent or vanish | Check value bounds, order, and Inspect data |
| GeoJSON using `[lat, lon]` coordinates | Points/polygons are misplaced | Use `[longitude, latitude]` |
| Using `(0,0)` for missing locations | Creates a fake hotspot in the ocean | Keep `null`/NO_LOCATION and flag missing data |
| Treating city centroids as per-request GPS | Falsely claims precision | Document representative/aggregated location |
| Large marker = high traffic, described as high error rate | Confuses count with rate | Separate size and color; add denominator to tooltip |
| Heatmap with many log lines called “failed request count” | One request can emit multiple logs | Rename metric to log lines or use request metrics |
| Coloring rates by region without request counts | Low-sample regions can look reddest | Display numerator, denominator, and sample sufficiency flag |
| Averaging regional error% values | Wrong system-wide rate | Total errors / total requests |
| GeoJSON polygons with mismatched region names | Regions lose color or join wrong | Join on standardized codes; check unmatched rows |
| One-to-many metadata join | Multiplies rows and error counts | Ensure one valid centroid per region |
| Trying to draw traces as geographic network routes | Implies an unmeasured path | Only draw routes with real path/endpoint data |
| Treating a region without a marker as “0 errors” | Masks No data/missing coordinates | Keep a Table of expected regions and data status |
| Concluding datasource failure when map tiles fail to load | Confuses tile errors with query failures | Check basemap and data layers separately |
| Sharing one legend for count and % in color/size | Viewers misread units | Give fields, thresholds, and legends clear names |
| Treating IP locations as exact GPS | Geographic inaccuracy and privacy exposure | State GeoIP precision and handle privacy |
| Rapid auto-refresh on a map of raw points | Increases datasource/UI load | Aggregate at the right grain; measure query/render cost |

## 22. Checklist and self-check questions

Before publishing a Geomap panel, confirm:

- [ ] **Location** is genuinely relevant to the question; otherwise Table/Time series was considered.
- [ ] I distinguish the **basemap** from **data layers**.
- [ ] Each layer has a clear purpose: **marker, heatmap, polygon/GeoJSON, or route** when supported.
- [ ] **Latitude/longitude** coordinates have valid order, value bounds, coordinate reference system, and precision.
- [ ] If using **location lookup**, region codes are actually supported by the lookup catalog.
- [ ] Each region has an appropriate data **grain**, without row multiplication from joins.
- [ ] **Size, color, weight, and legend** map cleanly to metrics, units, and time windows.
- [ ] The `errors / requests` ratio uses a **matching denominator** and is not averaged across rates.
- [ ] Regions missing locations, missing data, or having zero traffic are **not presented as 0% errors**.
- [ ] I understand points/circles/heatmaps/polygons are **symbols**, not standalone proof of user counts or impact.
- [ ] Layers are configured conservatively enough for **performance and readability**.
- [ ] Verified **tile sources, attribution, network access, licensing, privacy, and sharing policies**.
- [ ] Data links to Explore/Logs/Traces were tested with accurate time ranges and filters.
- [ ] Dashboard or provisioning was saved and reloaded under proper permissions.

**Exercise 1 — layer selection:** A system has 50 data centers with exact coordinates and `bytes/s` per center. The question is “which site is transmitting the most?” Do you choose markers, heatmap, or polygons? How would you assign size/color, and do you need a companion Table?

**Exercise 2 — denominator:** From the table in Section 5, compute the system-wide 5xx rate. Why can't you average the four regional rates? If region `danang` had only 10 requests and 1 error (still 10%), how must you update the tooltip/sample sufficiency check?

**Exercise 3 — location:** A GeoJSON line has coordinates `[106.6297, 10.8231]`, while a SQL query returns `latitude=10.8231, longitude=106.6297`. Do the two conflict? Explain coordinate order and the harm of using `(0,0)` for regions missing metadata.

**Exercise 4 — Heatmap:** You have one million `timeout` log lines for the checkout service; 60% come from one region. Can you say 60% of failed requests came from that region? What data/calculations are missing?

**Exercise 5 — Incident drilldown:** The Da Nang marker is red at `10%`, while Ho Chi Minh City is the largest due to `600 5xx`. Propose one investigation order aimed at reducing absolute errors, and another aimed at diagnosing an anomalous SLI. Explain how to use Explore with Prometheus, Loki, and Tempo to verify the same region/time range.

**Takeaway:** in Grafana Geomap, **location** only answers “where,” whereas **color, size, density, and region geometry** answer **different** questions. A trustworthy map requires verified locations, metrics with explicit units/denominators, purpose-built display layers, and deep drilldown paths to raw source data.
