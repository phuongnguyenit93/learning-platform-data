# Practicing Failover, Data Recovery, and Result Reconciliation

A Redis system can switch primary successfully yet still miss some writes. An RDB file can load successfully yet contain data only up to an old checkpoint. Therefore, a drill must observe both service availability and data integrity, rather than stopping once PING returns PONG.

This exercise builds a Sentinel lab, writes events with IDs into Redis, and keeps an intent/ack journal on the client side. Then you stop the primary, observe failover, restore an RDB inside an isolated network, and reconcile every event and the total sum.

All fault-injection actions apply only to the dedicated Docker lab project. The exercise does not require changing any shared system. Illustrative code and timeouts serve mechanism learning, not a complete production runbook.

## 1. Objectives and Concepts to Distinguish

| Concept | In This Exercise |
| --- | --- |
| Failover | Replica b is promoted by Sentinel to replace primary a |
| Restore | Loading checkpoint.rdb into an isolated standalone Redis |
| Intent | Client recorded intent to send an event in the journal |
| Ack | Client received a valid APPLIED or DUPLICATE response |
| Unconfirmed | Has intent without ack; the operation may or may not have executed |
| Reconciliation | Comparing IDs, payloads, and total sum between the journal and Redis |
| Observed RTO | Service interruption interval per the described measurement method |
| Observed RPO | Writes/data points missing from the inspected recovery source |

Sentinel provides monitoring and failover for non-Cluster Redis. It does not turn asynchronous replication into a guarantee against losing every acknowledged write. See [High availability with Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/).

Do not conflate two outcomes:

- Fast failover shows the service path switched primary under the test conditions.
- Full event reconciliation shows the data met criteria within the checked set.

One outcome does not automatically imply the other.

## 2. Lab Topology and Fault Scope

~~~mermaid
flowchart LR
    P[PowerShell harness and journal] --> T[tools in HA network]
    T --> S[Sentinel s1 s2 s3]
    S --> A[Redis a: initial primary]
    S --> B[Redis b: initial replica]
    A -->|Replication| B
    A --> RDB[checkpoint.rdb]
    RDB --> R[Redis restore in isolated network]
    RT[restore-tools] --> R
~~~

Containers on the same Docker host simulate only process/container failures. They do not create three independent failure domains. Killing a container with SIGKILL is also not equivalent to a full machine power loss losing all host page cache.

The lab uses `redis:7.4.12-alpine` for containers to align source and target versions. The tag is published in [Redis Docker Official Images catalog](https://raw.githubusercontent.com/docker-library/official-images/master/library/redis). When executing, also record the actual image ID/digest in your report.

Do not publish Redis ports to the host. All `redis-cli` calls run from `tools` inside the same Docker network, so internal addresses returned by Sentinel are reachable from where the client runs.

## 3. Creating the Lab File Set

Docker Compose and PowerShell 7 are required. Prepare a new directory:

~~~text
redis-drill/
  compose.yml
  lab/
    start-data.sh
    start-sentinel.sh
    apply-event.lua
    drill.ps1
    reconcile.ps1
  artifacts/
~~~

Save `.sh` files with LF line endings and UTF-8 without BOM. Config scripts initialize files inside volumes only if not yet present; do not overwrite Sentinel state on every restart.

### compose.yml

~~~yaml
x-data: &data
  image: redis:7.4.12-alpine
  command: ["sh", "/lab/start-data.sh"]
  networks: [ha]

x-sentinel: &sentinel
  image: redis:7.4.12-alpine
  command: ["sh", "/lab/start-sentinel.sh"]
  depends_on: [a, b]
  networks: [ha]

services:
  a:
    <<: *data
    environment:
      REDIS_ROLE: primary
    volumes:
      - ./lab:/lab:ro
      - a-data:/data

  b:
    <<: *data
    environment:
      REDIS_ROLE: replica
    depends_on: [a]
    volumes:
      - ./lab:/lab:ro
      - b-data:/data

  s1:
    <<: *sentinel
    volumes:
      - ./lab:/lab:ro
      - s1-data:/data

  s2:
    <<: *sentinel
    volumes:
      - ./lab:/lab:ro
      - s2-data:/data

  s3:
    <<: *sentinel
    volumes:
      - ./lab:/lab:ro
      - s3-data:/data

  tools:
    image: redis:7.4.12-alpine
    command: ["sh", "-c", "exec tail -f /dev/null"]
    volumes:
      - ./lab:/lab:ro
    networks: [ha]

  restore:
    image: redis:7.4.12-alpine
    profiles: [restore]
    command:
      - redis-server
      - --bind
      - 0.0.0.0
      - --protected-mode
      - "no"
      - --dir
      - /data
      - --dbfilename
      - dump.rdb
      - --appendonly
      - "no"
      - --save
      - ""
    volumes:
      - restore-data:/data
    networks: [restore-net]

  restore-tools:
    image: redis:7.4.12-alpine
    profiles: [restore]
    command: ["sh", "-c", "exec tail -f /dev/null"]
    volumes:
      - ./lab:/lab:ro
    networks: [restore-net]

volumes:
  a-data:
  b-data:
  s1-data:
  s2-data:
  s3-data:
  restore-data:

networks:
  ha:
    internal: true
  restore-net:
    internal: true
~~~

The two networks are disconnected, `restore` is not monitored by Sentinel, and it has no automatic writer. Running without AUTH/TLS is strictly for an isolated lab with no published ports; real deployments must use the environment's security model.

### lab/start-data.sh

~~~sh
#!/bin/sh
set -eu

if [ ! -s /data/redis.conf ]; then
  cat > /data/redis.conf <<'CONF'
bind 0.0.0.0
protected-mode no
port 6379
dir /data
dbfilename dump.rdb
save ""
appendonly yes
appendfsync everysec
logfile ""
CONF

  if [ "$REDIS_ROLE" = "replica" ]; then
    printf '%s\n' 'replicaof a 6379' >> /data/redis.conf
  fi
fi

exec redis-server /data/redis.conf
~~~

### lab/start-sentinel.sh

~~~sh
#!/bin/sh
set -eu

if [ ! -s /data/sentinel.conf ]; then
  cat > /data/sentinel.conf <<'CONF'
bind 0.0.0.0
protected-mode no
port 26379
dir /data
logfile ""
sentinel resolve-hostnames yes
sentinel monitor drill a 6379 2
sentinel down-after-milliseconds drill 1000
sentinel failover-timeout drill 10000
sentinel parallel-syncs drill 1
CONF
fi

exec redis-server /data/sentinel.conf --sentinel
~~~

Sentinel needs a writable configuration file to persist state. Therefore, the active file resides in each Sentinel's `/data` directory rather than running directly from a read-only bind mount. The three Sentinels must have separate volumes, not share a single state file.

The short timeouts help rapid observation in a small lab. Do not copy them as production thresholds without evaluating latency, load, and failure domains.

## 4. Starting and Verifying Before Injecting Faults

In the project directory, create `artifacts` if missing and pick a new project name:

~~~powershell
New-Item -ItemType Directory -Path .\artifacts -Force | Out-Null
$env:COMPOSE_PROJECT_NAME = 'redis-drill-' + [guid]::NewGuid().ToString('N').Substring(0, 10)
$env:COMPOSE_PROJECT_NAME | Set-Content -LiteralPath .\artifacts\project-name.txt -Encoding utf8

docker compose up -d a b s1 s2 s3 tools
docker compose ps
~~~

In another terminal, restore `COMPOSE_PROJECT_NAME` from the file before running commands so you do not target the wrong project:

~~~powershell
$env:COMPOSE_PROJECT_NAME = (Get-Content -LiteralPath .\artifacts\project-name.txt -Raw).Trim()
~~~

Verify:

~~~powershell
docker compose exec -T tools redis-cli -h a ROLE
docker compose exec -T tools redis-cli -h b INFO replication
docker compose exec -T tools redis-cli -h s1 -p 26379 SENTINEL CKQUORUM drill
docker compose exec -T tools redis-cli -h s1 -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME drill
docker compose exec -T tools redis-cli -h s1 -p 26379 SENTINEL REPLICAS drill
~~~

You need to see `a` as master, `b` as replica/slave per protocol field naming, replication link up, and initial sync finished. CKQUORUM must indicate sufficient quorum/majority under the current configuration. It does not check replica data completeness.

Wait for Sentinels to discover each other and the replica before proceeding. If preflight conditions are missing, stop and inspect logs; do not inject faults yet "to see if it comes up".

`INFO replication`, `persistence`, and `server` provide roles, sync status, persistence state, and process identity. Cross-check field definitions via [INFO](https://redis.io/docs/latest/commands/info/).

## 5. Fixture Data: Event ID, Receipt, and Total

Each event has:

~~~text
eventId: e0001, e0002, ...
amount:  1, 2, ...
~~~

Two keys per drill run:

~~~text
drill:{run-id}:events   Hash, eventId -> amount
drill:{run-id}:total    integer String, sum of amounts
~~~

Invariant to check:

~~~text
total = sum of amounts across all events in the Hash
~~~

Use both IDs and payloads to reconcile; key count or total alone is insufficient. Two different sets of events can have the same sum or the same element count.

### lab/apply-event.lua

~~~lua
-- KEYS[1] = events Hash
-- KEYS[2] = total String
-- ARGV[1] = eventId
-- ARGV[2] = amount

if #KEYS ~= 2 or #ARGV ~= 2 then
    return redis.error_reply('BAD_ARGUMENT_COUNT')
end

local id = ARGV[1]
if #id < 1 or #id > 64
   or not string.match(id, '^[a-z0-9_-]+$') then
    return redis.error_reply('BAD_EVENT_ID')
end

if not string.match(ARGV[2], '^%d+$') then
    return redis.error_reply('BAD_AMOUNT')
end

local amount = tonumber(ARGV[2])
if not amount or amount < 1 or amount > 1000000 then
    return redis.error_reply('BAD_AMOUNT')
end
local canonical = string.format('%.0f', amount)

local eventType = redis.call('TYPE', KEYS[1]).ok
local totalType = redis.call('TYPE', KEYS[2]).ok
if eventType ~= 'none' and eventType ~= 'hash' then
    return redis.error_reply('BAD_EVENTS_TYPE')
end
if totalType ~= 'none' and totalType ~= 'string' then
    return redis.error_reply('BAD_TOTAL_TYPE')
end

local current = tonumber(redis.call('GET', KEYS[2]) or '0')
if not current or current < 0
   or current ~= math.floor(current)
   or current > 1000000000000 then
    return redis.error_reply('BAD_TOTAL')
end

local existing = redis.call('HGET', KEYS[1], id)
if existing then
    if existing ~= canonical then
        return redis.error_reply('EVENT_CONFLICT')
    end
    return {'DUPLICATE', string.format('%.0f', current)}
end

if current + amount > 1000000000000 then
    return redis.error_reply('TOTAL_LIMIT')
end

redis.call('INCRBY', KEYS[2], canonical)
redis.call('HSET', KEYS[1], id, canonical)
return {'APPLIED', string.format('%.0f', current + amount)}
~~~

The script prevents interleaving between receipt checking and updating under normal execution. It does not provide rollback for all runtime errors after writes, does not automatically guarantee history across failovers, and does not apply atomically with external systems. See [Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/).

Fixtures have effects only inside Redis. Replaying them does not send emails, transfer money, or perform external business side effects; this is an important condition for the later recovery step.

## 6. Harness Recording the Intent/Ack Journal

Generate a run ID:

~~~powershell
$runId = 'run-' + [guid]::NewGuid().ToString('N')
$runId | Set-Content -LiteralPath .\artifacts\run-id.txt -Encoding utf8
~~~

Save `lab/drill.ps1`:

~~~powershell
$script:RunId = (Get-Content -LiteralPath .\artifacts\run-id.txt -Raw).Trim()
$script:EventsKey = 'drill:{' + $script:RunId + '}:events'
$script:TotalKey = 'drill:{' + $script:RunId + '}:total'
$script:TtlKey = 'drill:{' + $script:RunId + '}:ttl'
$script:JournalPath = '.\artifacts\journal.jsonl'

function Invoke-LabCli {
    param(
        [string]$Target,
        [int]$Port = 6379,
        [string[]]$RedisArguments
    )

    $reply = @(& docker compose exec -T tools redis-cli -e --raw -h $Target -p $Port @RedisArguments 2>&1 |
        ForEach-Object { "$_" })

    if ($LASTEXITCODE -ne 0) {
        throw 'Redis CLI did not complete successfully.'
    }
    return $reply
}

function Get-LabPrimary {
    $address = @(Invoke-LabCli -Target s1 -Port 26379 -RedisArguments @(
        'SENTINEL', 'GET-MASTER-ADDR-BY-NAME', 'drill'
    ))

    if ($address.Count -ne 2 -or $address[1] -notmatch '^\d+$') {
        throw 'Sentinel did not return a primary endpoint.'
    }

    [pscustomobject]@{
        Endpoint = $address[0]
        Port = [int]$address[1]
    }
}

function Write-LabJournal {
    param([hashtable]$Record)
    $Record['utc'] = [DateTimeOffset]::UtcNow.ToString('o')
    ($Record | ConvertTo-Json -Compress) |
        Add-Content -LiteralPath $script:JournalPath -Encoding utf8
}

function Submit-LabEvent {
    param(
        [string]$EventId,
        [long]$Amount,
        [switch]$DropAck
    )

    if ($EventId -notmatch '^[a-z0-9_-]{1,64}$' -or $Amount -lt 1 -or $Amount -gt 1000000) {
        throw 'Invalid fixture event.'
    }

    Write-LabJournal @{ kind = 'intent'; eventId = $EventId; amount = $Amount }

    try {
        $primary = Get-LabPrimary
        $reply = @(Invoke-LabCli -Target $primary.Endpoint -Port $primary.Port -RedisArguments @(
            '--eval', '/lab/apply-event.lua',
            $script:EventsKey, $script:TotalKey, ',',
            $EventId, [string]$Amount
        ))

        if ($reply.Count -ne 2 -or $reply[0] -notin @('APPLIED', 'DUPLICATE') -or $reply[1] -notmatch '^\d+$') {
            throw 'No valid event acknowledgement.'
        }

        if ($DropAck) {
            Write-LabJournal @{ kind = 'unconfirmed'; eventId = $EventId; reason = 'simulated-lost-ack' }
            Write-Host "$EventId UNCONFIRMED (simulated)"
        } else {
            Write-LabJournal @{
                kind = 'ack'; eventId = $EventId; amount = $Amount
                result = $reply[0]; totalSeen = [long]$reply[1]
            }
            Write-Host "$EventId $($reply[0])"
        }
    } catch {
        Write-LabJournal @{ kind = 'unconfirmed'; eventId = $EventId; reason = 'no-valid-ack' }
        Write-Host "$EventId UNCONFIRMED"
    }
}
~~~

Load the functions by dot-sourcing:

~~~powershell
. .\lab\drill.ps1
~~~

Use only a single writer for this journal. This is a lab journal on the client machine, not a production ledger with fsync, replication, and transaction controls.

`redis-cli` uses `-e` to return a non-zero exit code on execution errors, yet the harness still checks response shape and content. `--eval` reads the script from the client tool's file path. See [Redis CLI](https://redis.io/docs/latest/develop/tools/cli/).

Each submission queries Sentinel for the endpoint again so the exercise is easy to observe. A real Java Sentinel client usually has its own discovery/reconnection mechanism; this harness does not benchmark that mechanism's performance.

## 7. Creating a Checkpoint with Known Data Points

Send the first 20 events before injecting faults:

~~~powershell
1..20 | ForEach-Object {
    Submit-LabEvent -EventId ('e{0:D4}' -f $_) -Amount $_
}
~~~

Valid acks must exist for all e0001 through e0020. If any are UNCONFIRMED, reconcile or retry with the exact ID before sealing the checkpoint; do not assume all arrived.

Expected sum:

~~~text
1 + 2 + ... + 20 = 210
~~~

Read from primary `a` and create a TTL fixture:

~~~powershell
Invoke-LabCli -Target a -RedisArguments @('HLEN', $EventsKey)
Invoke-LabCli -Target a -RedisArguments @('GET', $TotalKey)
Invoke-LabCli -Target a -RedisArguments @('SET', $TtlKey, 'checkpoint-fixture', 'PX', '1800000')
Invoke-LabCli -Target a -RedisArguments @('PEXPIRETIME', $TtlKey)
~~~

Pause sending events while sealing the checkpoint. Confirm `a` is still primary, `b` already has the matching data, and replication is not undergoing a full sync.

### Triggering RDB and Waiting for Completion

~~~powershell
docker compose exec -T tools redis-cli -h a BGSAVE
docker compose exec -T tools redis-cli -h a INFO persistence
docker compose exec -T tools redis-cli -h a LASTSAVE
~~~

BGSAVE starts a background save; the "started" response does not mean "file complete". Wait until `rdb_bgsave_in_progress` returns to 0, `rdb_last_bgsave_status` is `ok`, and the timestamp/logs match the requested save. See [BGSAVE](https://redis.io/docs/latest/commands/bgsave/) and [LASTSAVE](https://redis.io/docs/latest/commands/lastsave/).

After completion:

~~~powershell
docker compose cp a:/data/dump.rdb .\artifacts\checkpoint.rdb

$checkpoint = [pscustomobject]@{
    RunId = $RunId
    CreatedUtc = [DateTimeOffset]::UtcNow.ToString('o')
    EventIds = @(1..20 | ForEach-Object { 'e{0:D4}' -f $_ })
    ExpectedTotal = 210
    TtlExpireAtMs = [long](Invoke-LabCli -Target a -RedisArguments @('PEXPIRETIME', $TtlKey))
    RdbSha256 = (Get-FileHash -LiteralPath .\artifacts\checkpoint.rdb -Algorithm SHA256).Hash
    RedisImage = 'redis:7.4.12-alpine'
}
$checkpoint | ConvertTo-Json -Depth 4 |
    Set-Content -LiteralPath .\artifacts\checkpoint.json -Encoding utf8
~~~

RDB is a point-in-time snapshot. The lab pauses the writer to map the checkpoint to a clear event set; continuous production workloads need a suitable checkpoint/manifest procedure.

Redis writes a complete RDB and renames the file, so a completed RDB can be copied while the server keeps running. Do not copy a temporary file being written and call it a backup. See [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).

## 8. Creating More Data and Injecting a Primary Fault

Send e0021 through e0040:

~~~powershell
21..40 | ForEach-Object {
    Submit-LabEvent -EventId ('e{0:D4}' -f $_) -Amount $_
}
~~~

These events happen after the checkpoint. If all data is present, total up to e0040 is 820. An older backup missing them reflects the recovery point interval, not automatically a corrupt backup.

### Writer Terminal

Continue using the same project and run ID:

~~~powershell
41..80 | ForEach-Object {
    Submit-LabEvent -EventId ('e{0:D4}' -f $_) -Amount $_
    Start-Sleep -Milliseconds 100
}
~~~

### Fault-Injection Terminal

After the writer starts, record the timestamp and kill **only service `a` of the lab project**:

~~~powershell
[DateTimeOffset]::UtcNow.ToString('o') |
    Set-Content -LiteralPath .\artifacts\fault-utc.txt -Encoding utf8

docker compose kill -s SIGKILL a
~~~

This is a fault-injection step, not a read-only check. Do not substitute `a` with a container name from another system. Do not stop `tools`, the replica, or all three Sentinels in this test.

Observe:

~~~powershell
docker compose logs --since 2m s1 s2 s3 b
docker compose exec -T tools redis-cli -h s1 -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME drill
docker compose exec -T tools redis-cli -h b ROLE
~~~

Record timestamps for failure detection, primary switch, and the first acked event after disruption. Do not treat Sentinel's address-change timestamp as when every application function has recovered.

If the CLI hangs beyond the test budget, stop issuing more events and leave that event unconfirmed. The lab tool has Docker exec overhead and polling; results do not represent millisecond-precision RTO of a production Java client.

## 9. Classifying Results After Failover

Wait for the writer to finish or stop intentionally. Add one event with simulated lost ack:

~~~powershell
Submit-LabEvent -EventId 'e0081' -Amount 81 -DropAck
~~~

`DropAck` intentionally skips recording the ack even though the harness received a valid response. This simulates the journal boundary to create a deterministic reconciliation case, not proof of reproducing production-like network faults.

Stop the writer before exporting data:

~~~powershell
$current = Get-LabPrimary

docker compose exec -T tools redis-cli -e -2 --json -h $current.Endpoint -p $current.Port HGETALL $EventsKey |
    Set-Content -LiteralPath .\artifacts\live-events.json -Encoding utf8

docker compose exec -T tools redis-cli -e --raw -h $current.Endpoint -p $current.Port GET $TotalKey |
    Set-Content -LiteralPath .\artifacts\live-total.txt -Encoding utf8

docker compose logs --since 15m a b s1 s2 s3 |
    Set-Content -LiteralPath .\artifacts\failover.log -Encoding utf8
~~~

`-2 --json` keeps HGETALL in RESP2 JSON field/value pair array format so the reconciliation script below has a deterministic format. Because the writer has stopped, separate HGETALL and GET calls are not interleaved by new events in the lab.

Asynchronous Redis replication can lose writes during failover if writes had not reached the promoted replica. A single run with zero lost writes does not prove zero loss probability. See [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).

## 10. Reconciling by ID Set and Payload

Let:

~~~text
I = IDs with intent
A = IDs with valid ack
U = I \ A
R = IDs present in the inspected Redis
~~~

Groups to report:

| Group | Meaning |
| --- | --- |
| A \ R | Acked writes missing from inspected data |
| U ∩ R | Unacked yet present in Redis |
| U \ R | Unacked and not found in Redis |
| R \ I | Events absent from this lab run's intent journal |
| Same ID, different amount | Data/payload conflict |
| total differs from sum of amounts in R | Invariant between receipts and effects violated |

Having an intent does not mean Redis received the request. Having an ack is client-side evidence at that moment, not a durability certificate across all failures.

### lab/reconcile.ps1

~~~powershell
param(
    [Parameter(Mandatory = $true)][string]$EventsFile,
    [Parameter(Mandatory = $true)][string]$TotalFile
)

$journal = @(Get-Content -LiteralPath .\artifacts\journal.jsonl |
    Where-Object { $_.Trim().Length -gt 0 } |
    ForEach-Object { $_ | ConvertFrom-Json })

$expected = @{}
$acked = [System.Collections.Generic.HashSet[string]]::new(
    [System.StringComparer]::Ordinal)

foreach ($row in $journal) {
    if ($row.kind -eq 'intent') {
        $id = [string]$row.eventId
        $amount = [long]$row.amount
        if ($expected.ContainsKey($id) -and $expected[$id] -ne $amount) {
            throw "Journal has conflicting payload: $id"
        }
        $expected[$id] = $amount
    }
    if ($row.kind -eq 'ack') {
        [void]$acked.Add([string]$row.eventId)
    }
}

$pairs = @((Get-Content -LiteralPath $EventsFile -Raw) | ConvertFrom-Json)
if ($pairs.Count % 2 -ne 0) {
    throw 'HGETALL does not have RESP2 JSON pair array format.'
}

$present = @{}
for ($i = 0; $i -lt $pairs.Count; $i += 2) {
    $present[[string]$pairs[$i]] = [long]$pairs[$i + 1]
}

$totalText = (Get-Content -LiteralPath $TotalFile -Raw).Trim()
if ($totalText -notmatch '^\d+$') {
    throw 'Could not read valid total; do not default errors to 0.'
}
$actualTotal = [long]$totalText

$missingAcked = @($acked | Where-Object { -not $present.ContainsKey($_) })
$uncertain = @($expected.Keys | Where-Object { -not $acked.Contains($_) })
$uncertainPresent = @($uncertain | Where-Object { $present.ContainsKey($_) })
$uncertainMissing = @($uncertain | Where-Object { -not $present.ContainsKey($_) })
$unexpected = @($present.Keys | Where-Object { -not $expected.ContainsKey($_) })
$mismatch = @($present.Keys | Where-Object {
    $expected.ContainsKey($_) -and $present[$_] -ne $expected[$_]
})

$receiptSum = 0L
foreach ($value in $present.Values) {
    $receiptSum += [long]$value
}

[pscustomobject]@{
    IntentIds = $expected.Count
    AckedIds = $acked.Count
    PresentIds = $present.Count
    MissingAcked = $missingAcked
    UncertainPresent = $uncertainPresent
    UncertainMissing = $uncertainMissing
    Unexpected = $unexpected
    PayloadMismatch = $mismatch
    ActualTotal = $actualTotal
    SumOfReceipts = $receiptSum
    InternalInvariant = ($actualTotal -eq $receiptSum)
} | ConvertTo-Json -Depth 5

if ($unexpected.Count -gt 0 -or $mismatch.Count -gt 0 -or $actualTotal -ne $receiptSum) {
    throw 'Data has conflicts or internal invariant failed.'
}
~~~

Run:

~~~powershell
.\lab\reconcile.ps1 -EventsFile .\artifacts\live-events.json -TotalFile .\artifacts\live-total.txt
~~~

`MissingAcked` is not hidden even when the internal invariant holds. Conversely, having zero `MissingAcked` is insufficient if payloads are wrong or totals mismatch.

For `e0081`, if applied as expected, it appears in `UncertainPresent`. The result demonstrates why you should not resend with a new ID when unsure whether the previous attempt ran.

## 11. Bringing Back the Old Primary and Checking Redundancy

Before starting `a` again, you can preserve its post-crash data directory as evidence:

~~~powershell
docker compose cp a:/data .\artifacts\a-after-crash
docker compose start a
docker compose exec -T tools redis-cli -h a INFO replication
docker compose exec -T tools redis-cli -h b INFO replication
~~~

Sentinel should reconfigure `a` to the proper role matching the new primary. Do not manually force `a` back as primary just because it was the initial primary.

Inspect current primary, connected replicas, link state, and sync status. Service may recover before full redundancy is restored; record these two milestones separately.

Do not use REPLICAOF or force roles manually just to make the diagram look neat before understanding the topology. Resyncing the old primary can replace its data with the chosen history; preserve evidence beforehand if deep reconciliation is needed.

## 12. Restoring the RDB into an Isolated Network

The restore test intentionally uses the checkpoint containing only e0001–e0020. It differs from live data after failover.

Verify hash:

~~~powershell
$manifest = Get-Content -LiteralPath .\artifacts\checkpoint.json -Raw | ConvertFrom-Json
$actualHash = (Get-FileHash -LiteralPath .\artifacts\checkpoint.rdb -Algorithm SHA256).Hash

if ($actualHash -ne $manifest.RdbSha256) {
    throw 'RDB does not match manifest; aborting restore.'
}
~~~

The project name is new and `restore-data` has not been used in this lab run. If prior restore data already exists, create a new lab project or inspect state first; do not overwrite an unpreserved recovery source.

Create the container/volume without starting target Redis yet, copy the file, then start:

~~~powershell
docker compose --profile restore create restore restore-tools
docker compose cp .\artifacts\checkpoint.rdb restore:/data/dump.rdb
docker compose --profile restore up -d restore restore-tools

docker compose exec -T restore-tools redis-cli -h restore INFO persistence
docker compose exec -T restore-tools redis-cli -h restore PING
docker compose exec -T restore-tools redis-cli -h restore HLEN $EventsKey
docker compose exec -T restore-tools redis-cli -h restore GET $TotalKey
~~~

You should see loading complete, 20 events, and total 210 if the checkpoint was created properly. Check keys with the run ID from the manifest; if using a different terminal, load `drill.ps1` to set the right variables.

The restore target disables AOF so this test loads only the selected RDB. If both AOF and RDB exist with AOF enabled, Redis can load AOF on startup; copying an RDB there and seeing different data does not prove the RDB is wrong.

Do not attach `restore` to Sentinel or live writers while inspecting. An old restored snapshot is not yet an accepted service replacement.

## 13. Reconciling the Restore and Checking TTL

Export with no writers hitting `restore`:

~~~powershell
docker compose exec -T restore-tools redis-cli -e -2 --json -h restore HGETALL $EventsKey |
    Set-Content -LiteralPath .\artifacts\restore-events.json -Encoding utf8

docker compose exec -T restore-tools redis-cli -e --raw -h restore GET $TotalKey |
    Set-Content -LiteralPath .\artifacts\restore-total.txt -Encoding utf8

.\lab\reconcile.ps1 -EventsFile .\artifacts\restore-events.json -TotalFile .\artifacts\restore-total.txt
~~~

Expectations:

- Events in the checkpoint match the manifest, amounts are right, and total is 210.
- Acks after the checkpoint may appear in `MissingAcked` when compared against the full journal.
- That gap reflects the recovery point of the old backup, not automatically a file-read error.
- Unexpected events outside intents or differing amounts remain anomalies to investigate.

### TTL Must Not Restart from Restore Time

~~~powershell
docker compose exec -T restore-tools redis-cli -h restore PEXPIRETIME $TtlKey
docker compose exec -T restore-tools redis-cli -h restore PTTL $TtlKey
~~~

If the fixture has not expired yet, PEXPIRETIME must match the absolute timestamp in the manifest; PTTL has decreased by elapsed time. If past the deadline, the key not existing is a valid outcome.

PEXPIRETIME has been available since Redis 7.0 and returns the Unix millisecond expiration timestamp. It helps distinguish "keeping the old deadline" from "resetting TTL from now". See [PEXPIRETIME](https://redis.io/docs/latest/commands/pexpiretime/).

Do not reset TTLs merely so post-restore key counts match the initial snapshot. That can extend sessions, locks, or temporary data beyond the contract.

## 14. Controlled Replay to Complete the Restore

Perform this only when the internal invariant holds, there are no payload mismatches/unexpected events, and the intent journal is treated as a valid fixture source. The exercise has no side effects outside Redis so intents can be replayed; real products must separately check permissions to re-execute business operations.

Do not modify the original ack journal. Replay outcomes are evidence of recovery, not proof that the client received acks the first time.

~~~powershell
$intents = @(Get-Content -LiteralPath .\artifacts\journal.jsonl |
    ForEach-Object { $_ | ConvertFrom-Json } |
    Where-Object { $_.kind -eq 'intent' } |
    Group-Object -Property eventId |
    ForEach-Object { $_.Group[0] })

foreach ($event in $intents) {
    docker compose exec -T restore-tools redis-cli -e --raw -h restore --eval /lab/apply-event.lua $EventsKey $TotalKey , $event.eventId ([string]$event.amount)
    if ($LASTEXITCODE -ne 0) {
        throw 'Replay did not complete; preserve artifacts for investigation.'
    }
}
~~~

Existing events return DUPLICATE; missing events return APPLIED. Afterward, export `restore` again using the commands in the previous section into new filenames, then run reconciliation.

If exactly one intent was created per ID e0001–e0081, the target total after replay is:

~~~text
1 + 2 + ... + 81 = 3321
~~~

However, compute from the actual intent set and verified amounts rather than hardcoding 3321 and hiding events skipped during the run. Some unacked intents may never have reached live Redis yet still get applied on the restore target per the exercise's replay decision.

Try replaying the same set a second time: the ID set and total must stay unchanged. If the total increases, inspect the write path or receipts before treating the restore as passing.

## 15. Measuring RTO/RPO Without Overclaiming Scope

A useful timeline:

~~~text
tFault:              fault injected on a
tDetected:           Sentinel records failure per logs
tPrimaryChanged:     Sentinel returns new primary endpoint
tFirstAckAfter:      writer receives first ack after disruption
tServiceStable:      fixture function operates steadily per criteria
tRedundancyRestored: a returns and replication stabilizes
~~~

Report service recovery intervals along with sampling method. Docker exec, writer schedule, and manual actions make this exercise's resolution fairly coarse; do not report an overly precise SLA.

For data, report counts/IDs/values of `MissingAcked` and `Uncertain` groups, along with related ack timestamps. Do not use a highest acked ID to assume all prior IDs survived; gaps can appear inside the set.

Distinguish three data points:

| Data Point | Meaning |
| --- | --- |
| Live after failover | What the new primary actually serves |
| Restore checkpoint | What the backup at the older point in time can rebuild |
| Restore after replay | Result supplemented by the accepted journal |

If restore after replay contains all intents, you must not say the original backup itself had zero RPO. The supplemental event source is part of the recovery mechanism.

WAIT can be used in a variant to wait for replicas to acknowledge prior writes on the same connection, yet it does not create strong consistency guarantees or prevent all data loss. Do not run WAIT from a new `redis-cli` session and treat it as acknowledging earlier writes from old connections. See [WAIT](https://redis.io/docs/latest/commands/wait/).

## 16. Connecting to Real Java Applications

A Java Sentinel client needs the Sentinel list and logical primary name, then connects to the right data node. Sentinel credentials/TLS may differ from Redis data nodes. Discovered addresses must be reachable from the JVM network, not just from an admin machine.

During failover, note:

- A timeout after writing is an indeterminate outcome, not guaranteed unexecuted.
- Retries must keep the same event ID and payload; do not generate a new ID in a catch block.
- Storing receipts in Redis reduces double-counting while state remains intact, and does not solve receipts lost in failover.
- The Java client must refresh/reconnect via supported mechanisms; do not hardcode the old primary.
- Do not create/close an entire client per event just to force primary discovery; that demo harness shortcut does not belong in production.
- Consumers or external tasks must have their own deduplication/reconciliation contracts.

The lab journal should be replaced by an event source/ledger with suitable durability and access controls if requirements demand it. An un-fsynced local file or one lost if the client host fails cannot be complete evidence for all scenarios.

## 17. Failures to Recognize in the Drill

| Symptom | Where to Check |
| --- | --- |
| Sentinel fails to start | Is the active config writable and does each Sentinel have its own file? |
| Replica not ready when injecting fault | Initial sync/link/role and fixture data before fault |
| Sentinel has new primary yet client cannot write | Is discovered endpoint reachable from client network, role, and convergence time |
| No lost writes observed in one run | Do not conclude replication can never lose writes |
| Restore has newer data than checkpoint | Was another AOF accidentally loaded or an old volume reused? |
| Restore missing TTL key | Did deadline pass or was there another data error? |
| HLEN right yet total wrong | Compare payloads by ID, check partial effects and fixture source |
| Second replay increases total | Did IDs change, receipts get lost, or writes bypass the script? |
| Old primary returns and its data changes | Observe Sentinel reconfiguration and chosen history |
| Reporting zero RPO after replay | Separate backup capability from the supplemental event source |

A drill that uncovers a data loss gap is still valuable. The goal is knowing limits and reconciliation procedures before a real incident hits, not turning every report line green.

## 18. Deliverables, Lab Cleanup, and Passing Criteria

Preserve:

1. Topology and image ID/digest.
2. Preflight: roles, replica, Sentinel quorum, and checkpoint data.
3. `journal.jsonl` and explanation of intent/ack/unconfirmed.
4. `checkpoint.rdb`, checksum, and manifest.
5. Timeline of fault/failover/redundancy restoration.
6. Reconciliation reports for live, old restore, and post-replay restore.
7. TTL check and second-replay results.
8. Known data-loss windows, indeterminate items, and test limitations.
9. Proposed adjustments for the application's target RTO/RPO.

Stop the project after artifacts are finalized:

~~~powershell
docker compose --profile restore down
~~~

This stops/removes the project's containers and networks while keeping named volumes by default. Do not add options to delete volumes before saving and verifying required evidence. The `artifacts` directory and lab files remain the record of the drill.

Passing criteria mean you can explain the source of every event in the recovery target, any gaps, and the rationale for each replay step. Do not treat PONG, matching key counts, or Sentinel switching primary as the sole criteria.

Self-check questions:

- Which execution states can an unacked intent belong to?
- Why must payloads be compared by ID in addition to count and total?
- How does a successful failover differ from a successful restore?
- Why can an RDB with only 20 events still be a valid backup?
- Why must AOF be disabled on the target when verifying a specific RDB alone?
- Should TTLs after restore be recalculated or keep their absolute deadlines?
- How does replaying the fixture in this exercise differ from replaying a money-transfer command?
- Having complete data after replay allows what conclusion about the original backup's RPO?
- Why does WAIT on a different connection not prove prior writes from an old client?
- Which failure modes are left untested by running three Sentinels on the same host?

A complete drill requires three parallel pieces of evidence: the service switched serving path, post-fault data was reconciled, and the recovery source was verified independently. By separating these three, you can honestly describe both recovery capability and the remaining data that still needs handling.