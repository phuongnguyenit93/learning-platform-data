# Time-to-Full Disk Exhaustion Forecasting

Disk alerts often start with a percentage threshold such as "free space below 10%." That threshold is useful, but it does not answer a critical operational question: at the current write rate, how long until the filesystem fills up? A volume at 90% may still last for days if data growth is slow; a volume at only 65% used can run out of space in a few hours if logs or data spike.

Time-to-full (TTF) estimates how much time remains before available space hits zero, based on the consumption trend over an observation window. Forecasting helps on-call teams prioritize by urgency, prepare volume expansion, or clean up data following proper procedures. It is an extrapolation from past data, not a guarantee about the future: write rates can change, workloads can be periodic, and a single cleanup can reverse the trend.

After this lesson, you will be able to:

- Distinguish between total, free, available, and used filesystem space.
- Calculate the rate of available space decline and estimate remaining time.
- Use PromQL `deriv()` and `predict_linear()` to build forecast signals.
- Filter filesystems to monitor and avoid alerts from pseudo-filesystems or irrelevant mounts.
- Combine TTF with remaining capacity ratio, inodes, quotas, and telemetry health.
- Choose appropriate observation windows, forecast horizons, and alert thresholds.
- Identify unreliable forecasts when data is missing, traffic is cyclic, or capacity changes.
- Turn alerts into controlled expansion, cleanup, or write-rate reduction actions.

## 1. Why Percentage Capacity Alone Is Not Enough

Suppose two filesystems both have 20% space remaining:

| Filesystem | Total Capacity | Available | Consumption Rate | Estimated Time-to-Full |
|---|---:|---:|---:|---:|
| `/var/lib/app` | 500 GiB | 100 GiB | 1 GiB/hour | 100 hours |
| `/var/log` | 500 GiB | 100 GiB | 20 GiB/hour | 5 hours |

If you only alert when available drops below 10%, neither filesystem triggers an alert yet. However, `/var/log` needs early attention because its growth rate is very high. TTF adds the dimensions of rate and time, helping operations prioritize by remaining time rather than percentage used alone.

Conversely, a filesystem at 2% remaining with a consumption rate near 0 still needs a low-space alert. TTF does not replace absolute or percentage capacity thresholds; combine signals so nothing slips through.

## 2. Understanding Capacity Quantities Correctly

On Linux, filesystems typically expose several different numbers:

- **Size / total:** total capacity reported by the filesystem.
- **Free:** unallocated blocks, which may include space reserved for superusers or system processes.
- **Available:** space still allocatable to unprivileged processes; usually smaller than free due to reserved blocks.
- **Used:** space consumed according to the filesystem's accounting.
- **Inodes:** number of filesystem objects that can still be created, independent of byte capacity.

With `node_exporter`, commonly used metrics include:

| Metric | Meaning | When to Use |
|---|---|---|
| `node_filesystem_size_bytes` | Total filesystem capacity. | Computing ratios or volume size. |
| `node_filesystem_free_bytes` | Free space reported by filesystem. | Investigating reserved blocks or differences from available. |
| `node_filesystem_avail_bytes` | Space available to normal users. | Calculating time remaining before workloads can no longer write under normal permissions. |
| `node_filesystem_files` | Total number of inodes. | Determining file count limits. |
| `node_filesystem_files_free` | Number of free inodes. | Forecasting inode exhaustion. |
| `node_filesystem_readonly` | Whether the filesystem is mounted read-only. | Detecting unwritable mount states. |

For operational application alerting, `node_filesystem_avail_bytes` is usually the right quantity for forecasting because it reflects space still allocatable to unprivileged processes. If an application runs with elevated privileges or separate quota policies, verify whether this metric accurately reflects the limit the application encounters.

Do not derive available space simply as `size - used` if the metric source and filesystem have reserved blocks, metadata overhead, or differing semantics. Use the metric provided by the exporter and verify it per filesystem type.

### Byte Capacity and Inode Capacity Are Separate Limits

A filesystem can have plenty of GiB left yet run out of inodes because millions of small files were created. Conversely, plenty of inodes may remain while a few huge files exhaust byte capacity. Maintain separate alerts for:

- Remaining byte capacity.
- Byte consumption rate and time-to-full.
- Remaining inodes and inode consumption rate.
- Filesystem switching to read-only or mount disappearing.

Byte-based TTF cannot predict when inodes will run out.

## 3. The Time-to-Full Formula

Let:

- `A(t)`: available space at time `t`, in bytes.
- `r`: rate of change of available space, in bytes/second.
- `r < 0`: available space is decreasing.

Assuming a roughly constant rate of decline, the time remaining until available hits 0 is:

\[
\text{TTF} \approx \frac{A(t)}{-r}
\]

The unit of this division is seconds because bytes divided by bytes/second yields seconds.

For example, if a filesystem has 72 GiB remaining and available space decreases by an average of 3 GiB per hour:

\[
\text{TTF} = \frac{72\ \text{GiB}}{3\ \text{GiB/hour}}
= 24\ \text{hours}
\]

If space decreases at 6 GiB per hour:

\[
\text{TTF} = \frac{72}{6} = 12\ \text{hours}
\]

If `r >= 0`, the filesystem does not show a decreasing trend within the measurement window, and a finite TTF cannot be calculated from the current trend. Do not interpret negative or infinite values as accurate predictions; treat them as "no exhaustion trend in this window."

### Computing with Remaining Space and Used Growth Rate

You can equivalently express this using the growth rate of used space:

\[
\text{TTF} \approx
\frac{\text{Available bytes}}
{\text{Growth rate of used bytes}}
\]

Only use this form when used growth rate is measured on the exact same filesystem, scope, and unit. If available and used are affected differently by reserved blocks or metadata, prefer calculating directly from available.

## 4. Estimating Trends with PromQL

Prometheus stores `node_filesystem_avail_bytes` as a gauge: its value can rise after cleanup or resizing and fall as data is written. Therefore, do not use `rate()` or `increase()`, which are meant for counters. For gauges, `deriv()` estimates the linear slope and `predict_linear()` extrapolates future values.

### Using `deriv()` to Calculate Decline Rate

Example:

~~~promql
deriv(node_filesystem_avail_bytes[6h])
~~~

`deriv()` performs linear regression over samples in the 6-hour window and returns the slope in bytes/second. Interpretation:

- Negative result: available space is trending down.
- Positive result: available space is trending up.
- Near 0: no significant change trend observed in the window.

This is the slope of the regression line across samples, not the exact difference between the last two scrapes. A few brief spikes can influence the result; longer windows are generally smoother but react more slowly.

### Calculating Remaining Time Directly

When `deriv()` is negative, TTF equals available bytes divided by the absolute value of the slope:

~~~promql
node_filesystem_avail_bytes
/
(-deriv(node_filesystem_avail_bytes[6h]))
~~~

The result is seconds remaining assuming the linear decline continues. This expression is only meaningful when the slope is negative. If the slope is positive, division produces a negative number and must not be interpreted as remaining time.

An alert condition must check for a negative slope separately:

~~~promql
(
  node_filesystem_avail_bytes
  /
  (-deriv(node_filesystem_avail_bytes[6h]))
) < 4 * 3600
and
deriv(node_filesystem_avail_bytes[6h]) < 0
~~~

This condition detects filesystems with TTF under 4 hours. Both sides must share the same filesystem label set so `and` matches series properly. In production rules, filter filesystems, check the size metric, and add a minimum available threshold to avoid alerting on out-of-scope volumes.

## 5. Using `predict_linear()` to Forecast Threshold Breach

`predict_linear(v range-vector, t)` predicts the value of a gauge `t` seconds from now based on linear regression of samples in the range vector. With available bytes, you can ask: "If the trend over the last 6 hours continues, will available space drop below 0 in 24 hours?"

~~~promql
predict_linear(node_filesystem_avail_bytes[6h], 24 * 3600) < 0
~~~

If the expression is true, the linear model predicts available bytes will become negative within 24 hours. This is a signal to investigate, not a guarantee that the volume will definitely fill up in 24 hours.

### Why Does the Forecast Turn Negative?

Suppose current available space is 40 GiB and the window slope is -2 GiB/hour. After 24 hours, the linear prediction is:

\[
40 - (2 \times 24) = -8\ \text{GiB}
\]

Because the predicted result is negative, the current trend could exhaust the filesystem before 24 hours elapse.

### Combining Forecast with Remaining Ratio

A linear forecast can be sensitive to short-term window trends. Combining it with remaining available ratio helps avoid noisy alerts from shallow slopes, noisy data, or very large volumes:

~~~promql
(
  predict_linear(
    node_filesystem_avail_bytes{
      fstype!~"tmpfs|devtmpfs|overlay|squashfs"
    }[6h],
    24 * 3600
  ) < 0
)
and
(
  node_filesystem_avail_bytes{
    fstype!~"tmpfs|devtmpfs|overlay|squashfs"
  }
  /
  node_filesystem_size_bytes{
    fstype!~"tmpfs|devtmpfs|overlay|squashfs"
  } < 0.15
)
and
(
  deriv(
    node_filesystem_avail_bytes{
      fstype!~"tmpfs|devtmpfs|overlay|squashfs"
    }[6h]
  ) < 0
)
~~~

The example excludes several common pseudo-filesystems. The exclusion list and monitored mountpoints must be tailored to your OS, container runtime, and infrastructure. Do not copy filters verbatim without verifying critical filesystems such as data volumes, log volumes, or persistent volumes.

## 6. Filtering the Right Filesystems Before Forecasting

Node exporter can scrape many mounts that are not data filesystems an operations team should page on:

- `tmpfs`, `devtmpfs`, and various pseudo-filesystems.
- `overlay` or internal container runtime mounts.
- `squashfs`, `nsfs`, or system-internal filesystems.
- Ephemeral mountpoints, runtime sockets, or per-pod volumes.
- Filesystems not belonging to managed services or workloads.

Without filtering, a temporary mount can generate hundreds of unactionable alerts. Conversely, overly broad filtering can miss important data volumes.

### Selecting by `fstype` and `mountpoint`

Example monitoring only the root filesystem and a data mount:

~~~promql
node_filesystem_avail_bytes{
  mountpoint=~"/|/var/lib/data",
  fstype!~"tmpfs|devtmpfs|overlay|squashfs"
}
~~~

Prometheus regexes are anchored to the full label value. Verify actual mountpoint names on hosts. In Kubernetes, mountpoints may contain dynamic paths; prefer standardized labels or metrics from the volume management layer rather than writing overly complex regexes.

### Keeping Enough Labels for Routing

Labels typically needed to identify a filesystem:

- `instance` or `node`.
- `device`.
- `mountpoint`.
- `fstype`.
- `cluster`, `region`, or `environment` if attached via scrape/relabel configs.
- `team` or `service` if a reliable ownership mapping exists.

Do not aggregate all filesystems into a single cluster-wide number. The alert must pinpoint which volume is filling up so the on-call engineer knows where to act. If multiple filesystems belong to the same group, recording rules or dashboards can summarize them, while filesystem-level alerts retain specific identifying labels.

### Beware of Duplicate Devices and Mounts

A single filesystem can be mounted at multiple paths or exposed via bind mounts. Determine whether each series represents an independent filesystem or multiple views of the same storage. Alerting on both can send duplicate notifications to on-call engineers. Standardize by device, mountpoint, and ownership to select a representative series.

## 7. Choosing Observation Window and Forecast Horizon

Two durations must be selected separately:

- **Observation window:** the historical range used to estimate the trend, such as 6 hours or 24 hours.
- **Forecast horizon:** how far into the future to project, such as 4 hours or 24 hours.

An observation window that is too short is easily skewed by write bursts, cleanups, or scrape glitches. One that is too long can blend multiple operating regimes and delay detection of new changes.

A forecast horizon far longer than the observation window makes the linear assumption unreliable. Observing only 30 minutes and predicting 30 days ahead extrapolates a brief trend far into the future.

| Workload Characteristic | Starting Observation Window | Forecast Horizon |
|---|---|---|
| Relatively steady log growth | 6–12 hours | 4–24 hours |
| Database with day/night cycle | 24–72 hours or longer if data is stable | 12–48 hours |
| Batch jobs writing in bursts | Cover at least several job cycles | Before next cycle or operational deadline |
| Caches or temporary data frequently cleaned up | 12–24 hours accounting for cleanup cycles | Short forecasts only; pair with absolute thresholds |
| Volumes growing during migrations/backfills | Track migration period separately | Forecast against migration progress and plan |

These are starting points for experimentation, not universal defaults. Use real historical data to check whether forecasts drift due to periodicity.

### Avoid Assuming Linear Growth Always Holds

Disk usage can:

- Grow rapidly during peak hours and then flatten out.
- Drop after cleanups or log rotation.
- Jump during scheduled batch jobs.
- Change abruptly when volumes are resized.
- Drop quickly during a migration or backfill and then return to normal.
- Be affected by snapshots, copy-on-write, or thin provisioning.

For periodic workloads, compare against the same time on prior days and incorporate job schedules. For sudden spikes, inspect raw time series and change events before trusting the slope.

## 8. Designing Multi-Tier Alerting

Avoid having just a single "disk nearly full" threshold. Combine TTF with available ratio and filesystem criticality.

An illustrative policy:

| Tier | Suggested Condition | Action |
|---|---|---|
| Informational | Available declining steadily, TTF still days away | Monitor on dashboard and capacity trend |
| Ticket / warning | TTF under 72 hours or available under 15% | Create ticket for owner, check growth source and capacity plan |
| Urgent | TTF under 24 hours or available under 10% | Notify owner and prepare expansion/cleanup |
| Page | TTF under 4 hours or available under 5% on critical filesystems | Wake on-call, assess impact, and execute runbook |

These numbers are examples. Adjust them to storage provisioning speed, expansion approval lead time, data growth rate, and impact if the filesystem fills up.

### Example Alert Rule Using `predict_linear()`

~~~yaml
groups:
  - name: filesystem-capacity
    rules:
      - alert: FilesystemPredictedFullWithin24Hours
        expr: |
          (
            predict_linear(
              node_filesystem_avail_bytes{
                fstype!~"tmpfs|devtmpfs|overlay|squashfs"
              }[6h],
              24 * 3600
            ) < 0
          )
          and
          (
            node_filesystem_avail_bytes{
              fstype!~"tmpfs|devtmpfs|overlay|squashfs"
            }
            /
            node_filesystem_size_bytes{
              fstype!~"tmpfs|devtmpfs|overlay|squashfs"
            } < 0.15
          )
          and
          (
            deriv(
              node_filesystem_avail_bytes{
                fstype!~"tmpfs|devtmpfs|overlay|squashfs"
              }[6h]
            ) < 0
          )
        for: 15m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Filesystem predicted full within 24 hours"
          description: "Node {{ $labels.instance }}, mount {{ $labels.mountpoint }} is trending toward exhaustion."
          runbook_url: "https://runbooks.example.internal/platform/filesystem-capacity"
~~~

This illustrative rule assumes `node_exporter` provides matching labels and size metrics. In production configuration:

- Add mountpoint filters to monitor only managed filesystems.
- Ensure numerator and denominator share the same labels for proper vector matching.
- Add `cluster`, `region`, `env`, and `owner` per your organization's schema.
- Verify `for` does not overly delay the alert relative to remaining time.
- Maintain separate rules for absolute low available space and no-data conditions.
- Use a runbook URL with verified access permissions.

### Example Alert Rule for Time-to-Full Under 4 Hours

~~~yaml
groups:
  - name: filesystem-capacity-critical
    rules:
      - alert: FilesystemTimeToFullUnderFourHours
        expr: |
          (
            node_filesystem_avail_bytes{
              fstype!~"tmpfs|devtmpfs|overlay|squashfs"
            }
            /
            (
              -deriv(
                node_filesystem_avail_bytes{
                  fstype!~"tmpfs|devtmpfs|overlay|squashfs"
                }[6h]
              )
            )
          ) < 4 * 3600
          and
          deriv(
            node_filesystem_avail_bytes{
              fstype!~"tmpfs|devtmpfs|overlay|squashfs"
            }[6h]
          ) < 0
        for: 10m
        labels:
          severity: page
          team: platform
        annotations:
          summary: "Filesystem may fill up in under 4 hours"
          description: "Check node {{ $labels.instance }}, device {{ $labels.device }}, mount {{ $labels.mountpoint }}."
          runbook_url: "https://runbooks.example.internal/platform/filesystem-capacity"
~~~

The negative slope condition is mandatory. Otherwise, when available space is increasing, dividing by `-deriv()` produces a negative value that would accidentally satisfy `< 4 * 3600`. Verify vector matching and actual labels before deployment.

## 9. Worked Numerical Example

Suppose a data volume has:

- Size: 500 GiB.
- Current available: 60 GiB.
- 6-hour `deriv()` slope: -2.5 GiB/hour.

Time to exhaustion:

\[
\text{TTF} = \frac{60}{2.5} = 24\ \text{hours}
\]

If the growth rate increases to 5 GiB/hour:

\[
\text{TTF} = \frac{60}{5} = 12\ \text{hours}
\]

If after cleanup the slope changes to +1 GiB/hour, the current trend no longer indicates the filesystem is heading toward exhaustion. Do not display a negative TTF; display a "no declining trend" state and continue monitoring the available ratio.

### Example Reference Table

| Available | Decline Rate | Estimated TTF | Response |
|---:|---:|---:|---|
| 200 GiB | 1 GiB/hour | 200 hours | Monitor, plan capacity |
| 60 GiB | 2.5 GiB/hour | 24 hours | Ticket/urgent depending on filesystem |
| 24 GiB | 4 GiB/hour | 6 hours | Contact owner and prepare action |
| 8 GiB | 4 GiB/hour | 2 hours | Page if filesystem serves critical workloads |
| 5 GiB | 0 GiB/hour | Cannot compute from slope | Rely on absolute threshold, inspect metrics and longer trends |
| 80 GiB | Increasing 1 GiB/hour | No exhaustion trend | Do not emit finite positive TTF; keep monitoring ratio and inodes |

## 10. Inodes, Quotas, and Volume Limits

Filesystem TTF does not represent every write limit.

### Forecasting Inodes

You can apply the same principle to `node_filesystem_files_free`:

~~~promql
predict_linear(node_filesystem_files_free[6h], 24 * 3600) < 0
~~~

This predicts whether free inodes could hit 0 within 24 hours if the downward trend continues. Filter filesystems and check for negative slope just as with byte capacity forecasting.

### Quotas and Other Storage Limits

A process or user can run out of quota even while the filesystem has plenty of space left. Persistent volume claims may be constrained by storage classes or platform quotas. For these cases, pull metrics from the corresponding quota manager, Kubernetes, or storage platform.

Distinguish between:

- Filesystem capacity: limit of the mounted filesystem.
- User/group/project quota: space or inode limit for a specific entity.
- PVC capacity: volume size provisioned to a workload.
- Backend storage capacity: physical capacity of the storage pool or device.
- Thin provisioning: provisioned logical capacity may exceed physical backend capacity.

A filesystem reporting free space does not guarantee the storage backend can still allocate blocks. If the infrastructure uses thin provisioning, monitor pool capacity and overcommit as well.

## 11. Scenarios That Break Forecasts

### Missing Data or Scrape Interruptions

`deriv()` and `predict_linear()` require sufficient samples within the range. When an exporter loses data, target scraping fails, or series disappear, results may drop out. Do not treat absence as stable capacity. Create separate alerts for exporter down, scrape failure, or stale filesystem metrics.

### Recently Resized Volumes

When size jumps abruptly, available space can jump too. Regressing across both before and after a resize can produce a slope that does not represent the new state. Check resize change events and re-evaluate once enough samples accumulate in the new window.

### Cleanups or Log Rotation

Cleanups cause available space to jump suddenly. If the observation window covers both the jump and subsequent decline, the slope may look near 0 even though new writes are growing rapidly. You can use a shorter post-cleanup window or periodic analysis, while ensuring sufficient samples.

### Batch Jobs and Periodic Workloads

A batch job may write heavily for 30 minutes and then stop. Linear forecasting from that interval might predict exhaustion in hours even though the volume is normally stable. Compare multiple cycles and add job/change context before paging.

### Changing Growth Rates Over Time

Write rates can accelerate with user count or partition count. Linear forecasting may underestimate future consumption speed. For load-driven growth, supplement with traffic-based forecasts or dedicated capacity models.

### Already Full or Read-Only Filesystems

When available is near 0 or the filesystem switches to read-only, TTF is no longer an early warning. Alert directly on low available space, read-only status, write errors, and mount failures. Do not wait for a forecast model to react.

## 12. Investigation Runbook for Low TTF

1. **Identify the target:** node, device, mountpoint, filesystem type, and owner.
2. **Check current figures:** size, available, free, used, and inodes.
3. **Inspect trends:** available bytes, used bytes, and slope charts over multiple windows.
4. **Find the growth source:** logs, database files, caches, temp files, snapshots, core dumps, or batch output.
5. **Check change context:** recent deployments, migrations, configs, log levels, retention policies, backups, or resizes.
6. **Assess blast radius:** which services, nodes, and dependencies rely on the volume.
7. **Choose a safe action:** expand the volume, clean up per retention rules, compress/rotate, reduce log verbosity, or throttle workloads.
8. **Verify after action:** available increases, slope changes, applications write successfully, and the filesystem is not read-only.
9. **Update forecast:** wait for enough new samples so TTF reflects the post-change state.
10. **Document root cause:** record the growth source, action taken, and outcome to improve capacity planning.

### Do Not Delete Data Arbitrarily

Never delete open files, database files, WALs, journals, snapshots, or unidentified data just to free space. Follow the service runbook, retention policy, and approval rules. If emergency space recovery is needed, prioritize temporary data or logs past retention per policy and verify the impact.

## 13. Actions by Remaining Time

TTF must be tied to the time required to execute an action. If expanding a volume takes 8 hours of approvals and provisioning, alerting at a 4-hour TTF is already too late. Set thresholds according to real lead time.

| Forecast TTF | Suggested Action |
|---|---|
| Over 7 days | Monitor growth trend, update capacity forecast |
| 3–7 days | Open ticket, identify owner and expansion or cleanup plan |
| 24–72 hours | Prioritize within the day, inspect batch jobs and retention |
| 4–24 hours | Notify on-call/owner, prepare expansion or write-rate reduction |
| Under 4 hours | Page per policy; immediately assess impact and reversible actions |
| Available below critical threshold or write failures | Handle as an incident even if TTF cannot be computed |

These milestones are examples. Count backward from storage team lead time, quota approvals, cloud volume modifications, and filesystem expansion time.

## 14. Example Recording Rule Configuration

If multiple alerts and dashboards need slope or TTF, recording rules can standardize the calculation:

~~~yaml
groups:
  - name: filesystem-capacity-recording
    interval: 1m
    rules:
      - record: node_filesystem:avail_bytes:deriv6h
        expr: |
          deriv(node_filesystem_avail_bytes{
            fstype!~"tmpfs|devtmpfs|overlay|squashfs"
          }[6h])
      - record: node_filesystem:avail_seconds:time_to_full6h
        expr: |
          node_filesystem_avail_bytes{
            fstype!~"tmpfs|devtmpfs|overlay|squashfs"
          }
          /
          (-node_filesystem:avail_bytes:deriv6h)
~~~

The second recording rule must be paired with the negative slope check when alerting:

~~~promql
node_filesystem:avail_seconds:time_to_full6h < 4 * 3600
and
node_filesystem:avail_bytes:deriv6h < 0
~~~

Recording rule names follow the `level:metric:operations` convention as an example. Verify retained labels and ensure both recorded series share identical label sets for proper matching. If slope is zero or positive, division does not yield a valid TTF; the alert must explicitly filter this out.

Recording rules do not make forecasts more accurate. They simply precompute values for reuse and keep rules consistent.

## 15. Pre-Production Checklist for Disk Forecasting

- [ ] Identified the right filesystems, mountpoints, devices, and owners.
- [ ] Using available bytes matching workload write permissions.
- [ ] Separate alerts exist for low absolute available space and low percentage.
- [ ] TTF is computed only when available slope is negative.
- [ ] Observation window matches scrape interval and workload periodicity.
- [ ] Forecast horizon does not exceed reliable extrapolation limits.
- [ ] Combined TTF with available ratio and minimum byte thresholds.
- [ ] Filtered pseudo-filesystems without accidentally excluding critical volumes.
- [ ] Verified vector matching and labels between size and available metrics.
- [ ] Separate alerts exist for inodes, quotas, read-only status, and mount/exporter failures.
- [ ] Evaluated effects of resizes, cleanups, rotations, batch jobs, and migrations.
- [ ] Defined actions and owners corresponding to each TTF tier.
- [ ] Runbook forbids arbitrary data deletion.
- [ ] Tested against historical known exhaustions or simulated data growth.
- [ ] Verified no-data and disappearing series behavior.
- [ ] Tracked forecast error to tune windows and horizons.

## Conclusion

Time-to-full disk exhaustion forecasting compares currently available space against its rate of decline. `deriv()` estimates the gauge slope, while `predict_linear()` projects future space at a given horizon. Trust TTF only when sufficient data exists, the slope is negative, and the right filesystems are selected; combine it with available ratio, byte thresholds, inodes, quotas, and telemetry health. Finally, anchor thresholds to real operational lead times and pair alerts with safe runbooks so on-call teams have enough time to act before filesystems fill up.
