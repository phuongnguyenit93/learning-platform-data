# Controlling I/O When Supported by Driver, Device, and Cgroup Controller

Containers can generate heavy read and write operations on shared host storage. A workload writing logs, running batch jobs, or querying a database can consume most of the disk bandwidth and increase latency for other applications. On Linux, cgroups can limit or relatively apportion block I/O for a process group when supported by the kernel, controller, device, and driver. Docker provides options to set limits by bytes per second (BPS), operations per second (IOPS), or relative weight. It is important to understand the scope of these mechanisms because not every filesystem, storage backend, or device supports them identically.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and the deployment lifecycle. This lesson focuses on block I/O control: distinguishing bandwidth limits from IOPS limits, distinguishing hard limits from weights, reading cgroup v1/v2 configurations, mapping Docker options to actual storage devices, and testing impacts on workloads.

## 1. Where Does Container I/O Go?

Containers do not have dedicated physical disks. Processes inside a container read/write files through the filesystem visible to the container; data may ultimately reside in the writable layer, a named volume, a bind mount, or external storage. For local filesystems on Linux, block I/O operations eventually pass through the block layer and underlying storage device.

Conceptual model:

~~~text
Application in container
          |
          v
Filesystem in mount namespace
          |
          +---- writable layer / overlay filesystem
          |
          +---- named volume / bind mount
          |
          v
Filesystem on host
          |
          v
Linux block layer
          |
          v
Block device and driver
          |
          v
SSD / HDD / virtual disk / storage backend
~~~

The cgroup I/O controller enforces policies at the block I/O layer. It is not a universal limiter for every application read/write call. For example:

- Requests served from page cache may not generate corresponding block I/O at the time the application reads.
- Buffered writes may be coalesced by the kernel and written back to the device later.
- Network filesystems, object storage, FUSE, or storage plugins have their own processing paths and may not be governed by the same block I/O mechanism.
- A container's writable layer typically uses an overlay filesystem; generated block I/O may go to the device holding Docker's data root rather than a container-dedicated device.

Therefore, identify the filesystem and backing device before configuring limits.

## 2. What Is Block I/O Control?

Block I/O control is the kernel mechanism that throttles or schedules read/write activity at the block device layer for a cgroup. Policies typically fall into two groups:

1. **Absolute limits (throttling):** set an upper ceiling for read/write speed in bytes per second or operations per second.
2. **Relative weight (weight):** apportion service ratios among cgroups contending for the same device.

Policies can be configured separately for reads and writes. Where supported by device or controller, they can be applied per device major:minor.

Not every Docker host supports every policy. Results depend on:

- Linux kernel and cgroup version.
- The blkio controller in cgroup v1 or the io controller in cgroup v2.
- Cgroup driver and how Docker Engine organizes the hierarchy.
- Block device, driver, and I/O scheduler.
- Filesystem or storage backend type holding the data.
- Docker Engine version and how the engine maps options to cgroups.

If any layer lacks support, Docker may reject the configuration, ignore the limit, or enforce it only partially. Always verify in cgroups and measure on real workloads.

## 3. BPS and IOPS Measure Two Different Aspects

**BPS (bytes per second)** limits the number of bytes read or written in one second. It controls data bandwidth.

**IOPS (I/O operations per second)** limits the number of I/O requests in one second. It controls operation rate.

Examples:

| Limit | Meaning |
|---|---|
| Read BPS = 10 MiB/s | Total data read from the device is capped at roughly 10 MiB per second |
| Write BPS = 5 MiB/s | Total data written to the device is capped at roughly 5 MiB per second |
| Read IOPS = 500 | Up to roughly 500 read operations per second |
| Write IOPS = 200 | Up to roughly 200 write operations per second |

BPS and IOPS do not substitute for each other. With small requests, an IOPS limit may be hit before a BPS limit. With large requests, a BPS limit may be hit first.

For example, if a workload reads 4 KiB blocks at 1,000 IOPS, theoretical throughput is around 4,000 KiB per second. If a workload reads 1 MiB blocks at the same 1,000 IOPS, theoretical data volume is vastly larger. Request size, queue depth, and device latency determine actual throughput.

## 4. Reads and Writes Have Separate Limits

The kernel and Docker allow configuring read and write limits independently when supported by the corresponding mechanism:

- Read BPS: limits bytes read per second.
- Write BPS: limits bytes written per second.
- Read IOPS: limits read requests per second.
- Write IOPS: limits write requests per second.

One workload may need fast reads and slow writes, such as an application querying large datasets while writing only small logs. Another workload may generate many small writes, such as a database or queue.

If both BPS and IOPS are set for the same direction, requests can be throttled upon hitting whichever active limit is reached first. When evaluating, observe byte rate, operation rate, latency, and queue depth together.

## 5. How Does a Hard Limit Differ from Weight?

A hard limit sets a maximum ceiling. When a cgroup exhausts its allowed budget within a throttling interval, I/O can be delayed until new budget is available.

Weight sets relative priority among groups contending for the same device. Weight does not guarantee an absolute throughput and does not restrict a workload when the device is idle.

| Criterion | BPS/IOPS Limit | I/O Weight |
|---|---|---|
| Policy type | Hard cap | Relative proportion |
| Purpose | Prevent a workload from exceeding a defined I/O rate | Share the device under contention |
| When device is idle | Workload remains capped by the cap | Workload can use remaining idle capacity |
| Unit | Bytes/s or operations/s | Weight value |
| Result | Approximate speed ceiling is predictable | Depends on competing workloads and contention |

Both mechanisms can be combined: use weight to prioritize critical workloads and hard limits to stop background workloads from consuming excessive bandwidth. Check ordering and how policies interact on your specific kernel/driver.

## 6. Limiting I/O with the Docker CLI

Docker provides the following block I/O options on Linux when supported by the backend:

| Option | Function |
|---|---|
| **--device-read-bps** | Limits bytes read per second on a device |
| **--device-write-bps** | Limits bytes written per second on a device |
| **--device-read-iops** | Limits read operations per second on a device |
| **--device-write-iops** | Limits write operations per second on a device |
| **--blkio-weight** | Sets relative I/O weight for the container |
| **--blkio-weight-device** | Sets weight specifically for one device |

Example limiting read and write bandwidth:

~~~bash
docker run -d --name batch-worker \
  --device-read-bps /dev/sda:10mb \
  --device-write-bps /dev/sda:5mb \
  example/worker:1.0
~~~

Example limiting by IOPS:

~~~bash
docker run -d --name image-processor \
  --device-read-iops /dev/sda:500 \
  --device-write-iops /dev/sda:200 \
  example/processor:1.0
~~~

Rate units accepted by the Docker CLI follow the option's format, such as 10mb; check the parser rules for your active Docker version. IOPS is an integer count of operations per second.

These parameters take a block device path and a limit. The path must represent a device that the kernel/controller can throttle. Do not pass a mount point path such as /var/lib/app/data instead of a block device.

## 7. Setting I/O Weight with Docker

Docker provides an overall weight for a container:

~~~bash
docker run -d --name api \
  --blkio-weight 700 \
  example/api:1.0
~~~

CLI weights typically range from 10 to 1000; the default is typically 500. A higher value expresses higher relative priority under contention, not a guaranteed fixed percentage of device bandwidth in all scenarios.

Weight can be set per device:

~~~bash
docker run -d --name database \
  --blkio-weight-device /dev/sda:800 \
  example/database:1.0
~~~

Weight enforcement depends on the controller and I/O scheduler. On some kernel configurations, traditional cgroup v1 weight policies depend on a scheduler supporting proportional I/O; on cgroup v2, the io controller and device must also support weight distribution. If the device does not support this policy, changing weight may not produce expected results.

You cannot convert --blkio-weight=700 into 70% of device bandwidth. Weight only has relative meaning compared to competing cgroups on the same device under the same conditions.

## 8. Identifying the Device Holding Container Data

Before setting limits, identify which device holds the data.

On Linux, view block devices and major:minor numbers:

~~~bash
lsblk -o NAME,MAJ:MIN,TYPE,SIZE,FSTYPE,MOUNTPOINTS
~~~

Identify the filesystem containing the Docker data root:

~~~bash
docker info
findmnt -T /var/lib/docker
~~~

The Docker data root may be configured in another location. Use docker info to inspect Docker Root Dir, then check the actual filesystem containing that path.

Identify the filesystem of a data directory:

~~~bash
findmnt -T /srv/app-data
df -T /srv/app-data
~~~

These commands locate the filesystem and source device. If the filesystem sits on LVM, device-mapper, RAID, multipath, or a virtual disk, trace down to the underlying block devices to understand where throttling applies.

Do not assume every volume resides on /dev/sda. Named volumes are normally stored under Docker's data root, bind mounts live on the source path's filesystem, and volume plugins can use separate storage backends.

## 9. Major:minor and Device Identity

The cgroup I/O controller typically identifies block devices by a **major:minor** pair, such as 8:0. This is the kernel's device identifier, not a mount point name.

On cgroup v2, io.max and io.weight use major:minor to apply per-device policies. The Docker CLI usually accepts a device path, and the engine/kernel maps it to the corresponding device identity.

Check:

~~~bash
lsblk -o NAME,MAJ:MIN,TYPE,MOUNTPOINTS
ls -l /dev/sda
~~~

Devices can appear under different names after a reboot, storage reconfiguration, or on another host. In deployment scripts, avoid hardcoding /dev/sda if the environment does not guarantee stable naming. Verify devices on each host or use a storage management layer with stable identifiers.

## 10. Cgroup v1: blkio Controller

On cgroup v1, the block I/O controller is named **blkio**. Depending on policy and kernel, common files include:

| File | Role |
|---|---|
| blkio.weight | Overall I/O weight of the cgroup |
| blkio.weight_device | Per-device weight |
| blkio.throttle.read_bps_device | Bytes read per second limit per device |
| blkio.throttle.write_bps_device | Bytes written per second limit per device |
| blkio.throttle.read_iops_device | Read operations per second limit |
| blkio.throttle.write_iops_device | Write operations per second limit |
| blkio.throttle.io_service_bytes | I/O bytes serviced by device and operation type |
| blkio.throttle.io_serviced | I/O operations serviced |

Example format for a per-device limit file:

~~~text
8:0 10485760
~~~

The example value specifies a bytes/s rate for major:minor device 8:0. Weight or statistics files may use different formats; read the controller documentation rather than applying one syntax across all files.

In cgroup v1, weight and throttle policies have different support histories. Weight depends on a scheduler/block layer supporting proportional weight; BPS/IOPS throttle interfaces also depend on the device and kernel. Do not assume the presence of the blkio directory means every policy takes effect.

## 11. Cgroup v2: io Controller

On cgroup v2, the block I/O controller is named **io**. Key files:

| File | Role |
|---|---|
| io.max | Sets BPS and IOPS limits per device |
| io.weight | Sets relative I/O weight |
| io.stat | Byte and operation statistics per device |
| io.pressure | I/O pressure information (PSI) when supported by kernel |
| io.latency | Latency control mechanism on supporting configs/kernels |

io.max uses one line per device:

~~~text
MAJOR:MINOR rbps=VALUE wbps=VALUE riops=VALUE wiops=VALUE
~~~

Example:

~~~text
8:0 rbps=10485760 wbps=5242880 riops=500 wiops=200
~~~

Meaning:

- rbps: read bytes per second limit.
- wbps: write bytes per second limit.
- riops: read operations per second limit.
- wiops: write operations per second limit.

Fields can be set to max to leave that direction unlimited, for example:

~~~text
8:0 rbps=max wbps=5242880 riops=max wiops=200
~~~

io.weight uses a default value and per-device overrides. On cgroup v2, the kernel's weight range differs from the --blkio-weight range exposed by the Docker CLI; Docker Engine is responsible for mapping configurations appropriately for the version. Do not copy weight numbers directly from cgroup v1 to v2 without checking semantics and mapping.

## 12. Checking Whether the io Controller Is Enabled

On cgroup v2, controllers may not be enabled at every level of the hierarchy. Check these files:

~~~bash
cat /sys/fs/cgroup/cgroup.controllers
cat /sys/fs/cgroup/cgroup.subtree_control
~~~

If io does not appear among available controllers or is not enabled in the relevant hierarchy, I/O files and policies may be absent in the container's cgroup.

Do not manually write to cgroup.subtree_control on production hosts. Controller delegation and hierarchy are normally managed by systemd or the container runtime. Editing the wrong level can affect other workloads or conflict with the service manager.

Check Docker:

~~~bash
docker info
~~~

Verify Cgroup Driver and Cgroup Version, then find the container's cgroup path via /proc/self/cgroup or appropriate runtime info. Exact paths depend on the cgroup driver and systemd; avoid assuming a fixed directory.

## 13. Devices and Drivers May Not Support Controls Equally

Whether I/O control takes effect depends on where I/O originates and the request path:

- Physical block devices like SSDs/HDDs can typically participate in block I/O control if kernel and driver support it.
- Virtual disks inside VMs can be throttled at the guest, host, or both layers; a limit at one layer does not guarantee final throughput.
- Device-mapper, LVM, RAID, and multipath can create stacked block devices; identify which layer receives requests and which layer enforces policies.
- Network filesystems, FUSE, and object storage do not necessarily traverse local block devices as the controller expects.
- I/O served from cache does not reach the device at access time, so it does not fully reflect application activity.

On multi-queue devices, schedulers and drivers can affect how weight is enforced. Cgroup policies can still operate at the block layer, yet not all schedulers provide the same control or fairness.

If the driver/backend lacks support, adding Docker flags cannot force cgroups to enforce an exact hard cap. Check kernel documentation, controller state, and empirical measurements.

## 14. Which Limits Apply to Writable Layer, Volumes, and Bind Mounts?

A container can write data to multiple locations:

| Data Location | Device That May Incur I/O |
|---|---|
| Writable layer | Device holding Docker data root or overlay backing filesystem |
| Local named volume | Device holding volume data root, unless using another driver |
| Bind mount | Device holding the source path on the host |
| Volume plugin | Backend and device managed by the plugin/storage system |
| tmpfs | Memory; not a regular storage block device |

If the writable layer and a named volume sit on the same block device, a per-device limit can affect both data paths. If a volume sits on a different device, a limit placed on Docker's data root device may not control that volume.

A bind mount pointing to /srv/data does not mean /srv/data is a device. Locate its filesystem with findmnt -T, then identify the backing block device if one exists.

With Docker Desktop, Docker Engine runs inside a virtualized Linux environment. Devices seen by cgroups inside the VM can be virtual disks, not the physical SSD of the Windows/macOS machine. Limits inside the guest do not equate directly to limits on the host's physical devices.

## 15. Configuring I/O in Docker Compose

Compose supports the **blkio_config** group on supporting platforms and engines. Example:

~~~yaml
services:
  batch:
    image: example/batch:1.0
    blkio_config:
      weight: 300
      weight_device:
        - path: /dev/sda
          weight: 400
      device_read_bps:
        - path: /dev/sda
          rate: "10mb"
      device_write_bps:
        - path: /dev/sda
          rate: "5mb"
      device_read_iops:
        - path: /dev/sda
          rate: 500
      device_write_iops:
        - path: /dev/sda
          rate: 200
~~~

In the example:

- weight sets the overall weight.
- weight_device sets weight for a specific device.
- device_read_bps and device_write_bps set bytes/s limits.
- device_read_iops and device_write_iops set operations/s limits.

Fields and data types must be verified against the Compose Specification and your Docker Compose version. Valid YAML alone does not prove Docker Engine can enforce the policy on that device.

Check rendered config:

~~~bash
docker compose config
~~~

After deployment, inspect the actual container and cgroup. If an attribute is unsupported on the current platform, Compose/Engine may warn, reject, or not apply it as intended.

## 16. Viewing Received Docker Configuration

Inspect the container to view values submitted via the Docker API:

~~~bash
docker inspect --format \
  'weight={{.HostConfig.BlkioWeight}} readBps={{json .HostConfig.BlkioDeviceReadBps}} writeBps={{json .HostConfig.BlkioDeviceWriteBps}} readIops={{json .HostConfig.BlkioDeviceReadIOps}} writeIops={{json .HostConfig.BlkioDeviceWriteIOps}}' \
  batch
~~~

Field names in Go templates depend on Docker API/Engine version. If the template rejects a field or returns empty values, inspect the safely filtered HostConfig or check the API schema for your running version.

Inspect confirms the container configuration stored by Docker, yet does not prove the kernel enforced the limit on the real device. Next, read the appropriate cgroup files and measure I/O.

## 17. Observing I/O Statistics in Cgroups

On cgroup v2, the io.stat file typically looks like:

~~~text
8:0 rbytes=104857600 wbytes=52428800 rios=12000 wios=6000
~~~

Common fields:

- rbytes: bytes read.
- wbytes: bytes written.
- rios: read operations.
- wios: write operations.
- dbytes and dios: discard bytes/operations if provided by the device and kernel.

These are cumulative counters, not instantaneous rates. To compute average rate, take the difference between two counter readings divided by the time elapsed between samples.

On cgroup v1, files such as blkio.io_service_bytes, blkio.io_serviced, or blkio.throttle.* variants provide statistics per device and operation type. Available fields depend on kernel and policy.

io.pressure on cgroup v2 provides Pressure Stall Information for I/O when supported. PSI helps observe time processes stall due to I/O pressure; it does not replace bytes/operations counters and does not on its own tell whether the cause is a cgroup limit or an overloaded device.

## 18. Host-Level Observation Tools

Useful tools include:

~~~bash
iostat -xz 1
~~~

iostat displays utilization, throughput, IOPS, queues, and latency per device. This tool observes devices at host level and does not automatically separate consumption by individual container.

~~~bash
pidstat -d 1
~~~

pidstat -d displays per-process I/O activity when the kernel and sysstat provide the data.

~~~bash
iotop
~~~

iotop helps spot processes generating I/O. Permissions and accuracy depend on kernel, cgroups, access rights, and system setup.

docker stats mainly displays cumulative total BLOCK I/O read/written for a container as reported by Docker. It is not a full throttling chart and does not prove a hard limit is active.

When evaluating, combine cgroup counters, device metrics, application latency, and queues. A container can be slow because the device is overloaded even without hitting its quota; conversely, the device may be idle while the container is throttled by its own limit.

## 19. Testing Limits in a Lab Environment

Test on a lab device or dedicated filesystem; do not run heavy benchmarks on production volumes. First identify the device backing the test directory:

~~~bash
mkdir -p /srv/io-lab
findmnt -T /srv/io-lab
lsblk -o NAME,MAJ:MIN,TYPE,MOUNTPOINTS
~~~

If /srv/io-lab resides on /dev/sdb, you can test a container writing a file with a BPS limit:

~~~bash
docker run --rm --name io-test \
  --device-write-bps /dev/sdb:5mb \
  --mount type=bind,source=/srv/io-lab,target=/data \
  alpine:3.20 \
  sh -c 'dd if=/dev/zero of=/data/test.bin bs=1M count=100 conv=fdatasync'
~~~

The dd command generates test data and flushes writes at the end. Completion time depends on cache, filesystem, device, limits, and other actors. A single run is insufficient to prove a hard limit; run multiple times and inspect cgroup/device counters.

Test read limit:

~~~bash
docker run --rm --name io-read-test \
  --device-read-bps /dev/sdb:5mb \
  --mount type=bind,source=/srv/io-lab,target=/data,readonly \
  alpine:3.20 \
  sh -c 'dd if=/data/test.bin of=/dev/null bs=1M'
~~~

Reading from page cache can make observed speed differ from block device speed. For genuine I/O benchmarking, use an appropriate tool such as fio with well-understood cache/direct I/O settings, and run only on test data.

## 20. Why Can Measured Results Differ from Set Limits?

A hard limit does not necessarily produce a flat line on every chart at the configured value:

- Page cache can serve reads without generating device I/O.
- Buffered writes may be flushed to the device later than when the application called write.
- The kernel can coalesce multiple requests into larger requests or merge I/O.
- Devices have varying latency and throughput depending on queues, firmware, caches, and workloads.
- Multiple cgroups share a device and are bounded together by the physical device.
- I/O may traverse multiple layers of device-mapper, RAID, virtual disks, or network storage.
- Counters can measure at different layers; process, cgroup, and device metrics do not necessarily match.

When comparing BPS/IOPS, verify the same measurement layer, sampling interval, and workload type. Do not conclude the controller is inactive from the docker stats BLOCK I/O column alone.

## 21. Choosing BPS, IOPS, and Weight by Workload

| Workload | Policy to Consider | Reason |
|---|---|---|
| Large-file batch writer | Write BPS limit | Caps write bandwidth to reduce impact on other workloads |
| Small-file heavy workload | Read/write IOPS limit | Controls the volume of small requests generated |
| Latency-sensitive database | Relative weight and cautious limits after measuring | Prioritizes database under contention; avoids over-throttling latency |
| Logging or background processing | Lower BPS/IOPS cap than interactive workloads | Prevents background workloads from monopolizing storage |
| Workloads needing fair sharing | Weight | Apportions relatively when multiple cgroups load the device |

No single weight or BPS/IOPS level is optimal for every host. Measure baselines, identify peaks, and set policies based on SLAs, latency, and throughput.

For databases, overly aggressive I/O throttling can lengthen flushes, checkpoints, WAL writes, and query latency. Set limits based on benchmarks representing real request sizes, concurrency, and read/write patterns.

## 22. Changing Limits on a Running Container

Docker supports updating certain container resources with docker update, though specific I/O update support depends on Engine version and backend.

Example updating weight:

~~~bash
docker update --blkio-weight 600 batch
~~~

Not all per-device BPS/IOPS options can be updated live in every version. Check docker update --help for your current Engine and verify settings afterward. If live updates are unsupported, recreate the container from updated declarative config.

After changing, check:

~~~bash
docker inspect batch
~~~

Cross-check cgroup files and I/O metrics. Record desired settings in Compose or the deployment system so the next recreate preserves the policy.

## 23. Limitations and Risks When Applying

Key notes:

- The I/O controller limits block I/O, not all network I/O or filesystem operations.
- Device paths must point to actual block devices managed by the controller.
- Volume plugins, NFS, FUSE, and object storage may not follow the same mechanism.
- Weight only has relative effect under contention and when supported by the device/scheduler.
- Caching and writeback make application numbers differ from block device numbers.
- Setting hard limits too low can increase latency, queues, and timeouts.
- Per-device limits can affect multiple containers sharing that device if policies apply at different levels.
- Parent cgroups can impose additional policies, making total budget lower than a container's own limit.
- Docker Desktop/VMs may see only virtual disks rather than controlling host physical devices directly.
- Exposing a device node with --device is a separate setting; you do not need to grant the app device-node access merely to set an I/O limit.

Do not rely on I/O throttling as the sole measure for data isolation or integrity protection. Combine with filesystem permissions, volume isolation, space quotas, backups, and appropriate access controls.

## 24. Common Mistakes When Configuring I/O Control

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Docker rejects --device-read-bps | Invalid device path or unsupported backend | Verify block device, kernel, and Engine version |
| Flag accepted but throughput unchanged | I/O goes to another device or controller does not enforce | Check backing device, cgroup files, and measure at the same layer |
| Weight changed with no visible difference | No contention or scheduler/device lacks weight support | Create competing load in a lab and verify scheduler |
| Container slow even though device is idle | Container's own hard limit was hit | Check BPS/IOPS quota and throttling |
| IOPS is low and BPS is also low | Small requests or IOPS cap reached first | Inspect I/O size and adjust the right limit type |
| Set limit on /dev/sda but volume unaffected | Volume sits on another device or separate storage backend | Use findmnt, lsblk, and trace the data path |
| io.max missing | Cgroup v2 io controller not enabled or not delegated | Check cgroup.controllers and hierarchy |
| blkio files missing | Host uses cgroup v2 or controller not mounted | Check docker info and cgroup version |
| docker stats does not show throttling | BLOCK I/O is not a detailed throttling metric | Read io.stat/blkio stats and measure latency |
| Limits lost after recreate | Edited runtime only, not declarative config | Update Compose/deployment source |
| Reads very fast despite low read BPS | Data served from page cache | Measure real block I/O and control cache in lab |

## 25. Checklist Before Enabling I/O Control

Before applying on an operational host, confirm:

- Identified whether data resides in writable layer, named volume, bind mount, or external backend.
- Located the backing block device and corresponding major:minor.
- Confirmed whether Docker Engine uses cgroup v1 or v2.
- The blkio or io controller is available and enabled in the relevant hierarchy.
- Kernel, driver, scheduler, and device support the desired policy type.
- Distinguished BPS, IOPS, hard limits, and relative weights.
- Chosen read/write limits per workload and SLA.
- Verified Docker CLI/Compose version supports the declared attributes.
- Inspected container config after deployment.
- Read corresponding cgroup files and verified device identity.
- Measured throughput, IOPS, latency, and queues in a test environment.
- Accounted for page cache, buffered writes, and multi-layer storage.
- Monitored impact on other workloads sharing the same device.
- Saved desired config in deployment source with a rollback plan.

## Conclusion

Cgroup I/O control can limit block I/O by BPS or IOPS and apportion relatively via weight when supported by the kernel, controller, driver, and device. Docker provides --device-read-bps, --device-write-bps, --device-read-iops, --device-write-iops, --blkio-weight, and --blkio-weight-device; Compose provides blkio_config. Cgroup v1 uses the blkio controller with blkio.throttle.* and weight files; cgroup v2 uses the io controller with io.max, io.weight, io.stat, and pressure metrics where supported. Before setting limits, identify the exact backing device, confirm the controller is actually enabled, and verify results using cgroup statistics and device metrics. Weight is not a hard cap, and BPS/IOPS limits do not apply uniformly across all filesystems or storage backends.
