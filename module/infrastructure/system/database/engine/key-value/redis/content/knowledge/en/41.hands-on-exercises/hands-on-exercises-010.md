# Diễn tập failover, khôi phục dữ liệu và đối soát kết quả

Một hệ thống Redis có thể chuyển primary thành công nhưng vẫn thiếu một số ghi. Một bản RDB có thể nạp thành công nhưng chỉ chứa dữ liệu tới checkpoint cũ. Vì vậy, bài diễn tập cần quan sát cả dịch vụ và dữ liệu, thay vì kết thúc khi PING trả PONG.

Bài này xây một lab Sentinel, ghi các event có ID vào Redis và giữ nhật ký intent/ack ở phía client. Sau đó bạn dừng primary, quan sát failover, khôi phục một RDB trong mạng cách ly và đối soát từng event cùng tổng giá trị.

Mọi thao tác tạo lỗi chỉ áp dụng cho project Docker lab riêng. Bài không yêu cầu thay đổi hệ thống đang dùng chung. Mã và thời gian chờ minh họa phục vụ học cơ chế, không phải runbook production hoàn chỉnh.

## 1. Mục tiêu và những điều cần phân biệt

| Khái niệm | Trong bài |
| --- | --- |
| Failover | Replica b được Sentinel chọn thay primary a |
| Restore | Nạp checkpoint.rdb vào Redis độc lập cách ly |
| Intent | Client đã ghi ý định gửi event vào nhật ký |
| Ack | Client đã nhận phản hồi APPLIED hoặc DUPLICATE hợp lệ |
| Unconfirmed | Có intent nhưng chưa có ack; kết quả có thể đã thực hiện hoặc chưa |
| Reconciliation | So ID, payload và tổng giá trị giữa nhật ký và Redis |
| RTO quan sát | Khoảng gián đoạn phục vụ theo phép đo được mô tả |
| RPO quan sát | Phần ghi/điểm dữ liệu không có trong nguồn phục hồi được kiểm tra |

Sentinel cung cấp cơ chế giám sát và failover cho Redis không phân mảnh Cluster. Nó không biến replication bất đồng bộ thành bảo đảm không mất mọi ghi đã được xác nhận. Xem [High availability with Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/).

Đừng trộn hai kết quả:

- Failover nhanh cho biết đường dịch vụ đã đổi primary trong hoàn cảnh thử.
- Đối soát đủ event cho biết dữ liệu đáp ứng tiêu chí trong tập đã kiểm tra.

Một kết quả không tự suy ra kết quả kia.

## 2. Topology lab và phạm vi lỗi

~~~mermaid
flowchart LR
    P[PowerShell harness và nhật ký] --> T[tools trong mạng HA]
    T --> S[Sentinel s1 s2 s3]
    S --> A[Redis a: primary ban đầu]
    S --> B[Redis b: replica ban đầu]
    A -->|Replication| B
    A --> RDB[checkpoint.rdb]
    RDB --> R[Redis restore ở mạng riêng]
    RT[restore-tools] --> R
~~~

Các container cùng một Docker host chỉ mô phỏng lỗi tiến trình/container. Chúng không tạo ba failure domain độc lập. Dừng container bằng SIGKILL cũng không tương đương mất điện cả máy và mất mọi page cache của host.

Lab dùng Redis 7.4.12-alpine cho các container để thống nhất phiên bản nguồn và đích. Tag được công bố trong [danh mục Docker Official Images của Redis](https://raw.githubusercontent.com/docker-library/official-images/master/library/redis). Khi thực hiện, ghi thêm image ID/digest thực tế vào báo cáo.

Không publish cổng Redis ra host. Mọi redis-cli chạy từ tools trong cùng mạng Docker, nên địa chỉ nội bộ Sentinel trả về có thể truy cập được từ nơi client chạy.

## 3. Tạo bộ file lab

Cần Docker Compose và PowerShell 7. Chuẩn bị một thư mục mới:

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

Lưu các file .sh với xuống dòng LF, UTF-8 không BOM. Các script cấu hình chỉ khởi tạo file trong volume khi chưa có; không ghi đè trạng thái Sentinel mỗi lần restart.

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

Hai mạng không nối với nhau, restore không được Sentinel giám sát và không có writer tự động. Cấu hình không có AUTH/TLS chỉ dành cho lab tách biệt không publish port; triển khai thật phải dùng mô hình bảo vệ của môi trường.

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

Sentinel cần file cấu hình có thể ghi để lưu trạng thái. Do đó file hiệu lực nằm trong /data của từng Sentinel, không chạy trực tiếp từ bind mount chỉ đọc. Ba Sentinel phải có volume riêng, không dùng chung một file trạng thái.

Các timeout ngắn nhằm giúp quan sát trong lab nhỏ. Không sao chép chúng thành ngưỡng production mà chưa đánh giá độ trễ, tải và failure domain.

## 4. Khởi động và xác minh trước khi tạo lỗi

Trong thư mục project, tạo artifacts nếu chưa có và chọn project name mới:

~~~powershell
New-Item -ItemType Directory -Path .\artifacts -Force | Out-Null
$env:COMPOSE_PROJECT_NAME = 'redis-drill-' + [guid]::NewGuid().ToString('N').Substring(0, 10)
$env:COMPOSE_PROJECT_NAME | Set-Content -LiteralPath .\artifacts\project-name.txt -Encoding utf8

docker compose up -d a b s1 s2 s3 tools
docker compose ps
~~~

Ở terminal khác, đặt lại COMPOSE_PROJECT_NAME từ file trước khi chạy lệnh để không điều khiển nhầm project:

~~~powershell
$env:COMPOSE_PROJECT_NAME = (Get-Content -LiteralPath .\artifacts\project-name.txt -Raw).Trim()
~~~

Xác minh:

~~~powershell
docker compose exec -T tools redis-cli -h a ROLE
docker compose exec -T tools redis-cli -h b INFO replication
docker compose exec -T tools redis-cli -h s1 -p 26379 SENTINEL CKQUORUM drill
docker compose exec -T tools redis-cli -h s1 -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME drill
docker compose exec -T tools redis-cli -h s1 -p 26379 SENTINEL REPLICAS drill
~~~

Cần thấy a là master, b là replica/slave theo tên trường giao thức, replication link up và không còn initial sync. CKQUORUM cần cho biết đủ điều kiện quorum/majority theo cấu hình hiện tại. Nó không kiểm tra đầy đủ dữ liệu của replica.

Chờ các Sentinel nhận biết nhau và replica trước khi tiếp tục. Nếu thiếu điều kiện, dừng ở preflight và xem log; chưa tạo lỗi để “thử xem có lên không”.

INFO replication, persistence và server cung cấp role, trạng thái sync, persistence và danh tính tiến trình. Đối chiếu định nghĩa trường theo [INFO](https://redis.io/docs/latest/commands/info/).

## 5. Dữ liệu fixture: event ID, receipt và tổng

Mỗi event có:

~~~text
eventId: e0001, e0002, ...
amount:  1, 2, ...
~~~

Hai key của một lần diễn tập:

~~~text
drill:{run-id}:events   Hash, eventId -> amount
drill:{run-id}:total    String số nguyên, tổng amount
~~~

Invariant cần kiểm tra:

~~~text
total = tổng amount của mọi event trong Hash
~~~

Dùng ID và payload để đối soát; số key hoặc tổng đơn lẻ đều không đủ. Hai tập event khác nhau có thể có cùng tổng hoặc cùng số phần tử.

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

Script ngăn xen kẽ giữa kiểm tra receipt và cập nhật trong điều kiện thực thi bình thường. Nó không cung cấp rollback cho mọi lỗi runtime sau ghi, không tự bảo đảm lịch sử qua failover và không áp dụng nguyên tử với hệ thống bên ngoài. Xem [Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/).

Fixture chỉ có tác dụng trong Redis. Việc replay nó không gửi email, chuyển tiền hay thực hiện tác dụng nghiệp vụ ngoài hệ thống; đây là điều kiện quan trọng cho bước khôi phục sau.

## 6. Harness ghi nhật ký intent/ack

Tạo một run ID:

~~~powershell
$runId = 'run-' + [guid]::NewGuid().ToString('N')
$runId | Set-Content -LiteralPath .\artifacts\run-id.txt -Encoding utf8
~~~

Lưu lab/drill.ps1:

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

Nạp hàm bằng dot-source:

~~~powershell
. .\lab\drill.ps1
~~~

Chỉ dùng một writer cho journal này. Đây là nhật ký lab trên máy client, không phải một ledger production đã có cơ chế fsync, replication và kiểm soát giao dịch.

redis-cli dùng -e để trả exit code khi thực thi lỗi, nhưng harness vẫn kiểm tra hình dạng và nội dung phản hồi. --eval đọc script từ file phía công cụ client. Xem [Redis CLI](https://redis.io/docs/latest/develop/tools/cli/).

Mỗi lần gửi lấy lại endpoint từ Sentinel để bài dễ quan sát. Một Java client Sentinel thực tế thường có cơ chế khám phá/reconnect riêng; harness này không đo hiệu năng của cơ chế đó.

## 7. Tạo checkpoint có điểm dữ liệu đã biết

Gửi 20 event đầu, chưa tạo lỗi:

~~~powershell
1..20 | ForEach-Object {
    Submit-LabEvent -EventId ('e{0:D4}' -f $_) -Amount $_
}
~~~

Cần có ack hợp lệ cho đủ e0001 đến e0020. Nếu có UNCONFIRMED, đối soát hoặc retry đúng ID trước khi chốt checkpoint, không mặc định tất cả đã vào.

Tổng kỳ vọng:

~~~text
1 + 2 + ... + 20 = 210
~~~

Đọc từ primary a và tạo fixture TTL:

~~~powershell
Invoke-LabCli -Target a -RedisArguments @('HLEN', $EventsKey)
Invoke-LabCli -Target a -RedisArguments @('GET', $TotalKey)
Invoke-LabCli -Target a -RedisArguments @('SET', $TtlKey, 'checkpoint-fixture', 'PX', '1800000')
Invoke-LabCli -Target a -RedisArguments @('PEXPIRETIME', $TtlKey)
~~~

Dừng phát event trong giai đoạn chốt checkpoint. Xác nhận a vẫn là primary, b đã có dữ liệu tương ứng và replication không đang full sync.

### Tạo RDB rồi đợi hoàn tất

~~~powershell
docker compose exec -T tools redis-cli -h a BGSAVE
docker compose exec -T tools redis-cli -h a INFO persistence
docker compose exec -T tools redis-cli -h a LASTSAVE
~~~

BGSAVE khởi động lưu nền; phản hồi “đã bắt đầu” chưa phải “file hoàn tất”. Chờ rdb_bgsave_in_progress về 0, rdb_last_bgsave_status là ok và thời điểm/log khớp lần lưu vừa yêu cầu. Xem [BGSAVE](https://redis.io/docs/latest/commands/bgsave/) và [LASTSAVE](https://redis.io/docs/latest/commands/lastsave/).

Sau khi hoàn tất:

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

RDB là snapshot tại một thời điểm. Lab tạm dừng writer để ánh xạ checkpoint tới tập event rõ ràng; workload production liên tục cần quy trình checkpoint/manifest phù hợp hơn.

Redis tạo RDB hoàn chỉnh rồi đổi tên file, nên có thể sao chép bản RDB hoàn tất trong khi server tiếp tục chạy. Không sao chép file tạm đang được ghi rồi gọi đó là backup. Xem [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).

## 8. Tạo thêm dữ liệu rồi gây lỗi primary

Gửi e0021 đến e0040:

~~~powershell
21..40 | ForEach-Object {
    Submit-LabEvent -EventId ('e{0:D4}' -f $_) -Amount $_
}
~~~

Các event này diễn ra sau checkpoint. Nếu đủ dữ liệu, tổng tới e0040 là 820. Việc backup cũ không có chúng là khoảng thời gian phục hồi, không phải mặc định backup hỏng.

### Terminal writer

Tiếp tục dùng cùng project và run ID:

~~~powershell
41..80 | ForEach-Object {
    Submit-LabEvent -EventId ('e{0:D4}' -f $_) -Amount $_
    Start-Sleep -Milliseconds 100
}
~~~

### Terminal tạo lỗi

Sau khi writer đã bắt đầu, ghi thời điểm rồi dừng **đúng service a của project lab**:

~~~powershell
[DateTimeOffset]::UtcNow.ToString('o') |
    Set-Content -LiteralPath .\artifacts\fault-utc.txt -Encoding utf8

docker compose kill -s SIGKILL a
~~~

Đây là thao tác tạo lỗi, không phải kiểm tra read-only. Không thay a bằng tên container của hệ thống khác. Không dừng tools, replica hoặc cả ba Sentinel trong phép thử này.

Theo dõi:

~~~powershell
docker compose logs --since 2m s1 s2 s3 b
docker compose exec -T tools redis-cli -h s1 -p 26379 SENTINEL GET-MASTER-ADDR-BY-NAME drill
docker compose exec -T tools redis-cli -h b ROLE
~~~

Ghi các mốc phát hiện lỗi, đổi primary và lần event đầu tiên được ack sau gián đoạn. Đừng coi thời điểm đổi địa chỉ Sentinel là thời điểm mọi chức năng ứng dụng đã phục hồi.

Nếu CLI treo vượt ngân sách thử nghiệm, dừng phát thêm và giữ event đó là chưa xác nhận. Công cụ lab có overhead Docker exec và vòng thăm dò; kết quả không đại diện RTO ở độ chính xác mili giây của Java client production.

## 9. Phân loại kết quả sau failover

Đợi writer hoàn tất hoặc được dừng có chủ đích. Thêm một event có mô phỏng mất ack:

~~~powershell
Submit-LabEvent -EventId 'e0081' -Amount 81 -DropAck
~~~

DropAck cố ý không ghi ack dù harness đã nhận phản hồi hợp lệ. Đây là mô phỏng ở ranh giới nhật ký để có một trường hợp đối soát xác định, không phải bằng chứng đã tạo được lỗi mạng giống production.

Dừng writer trước khi export dữ liệu:

~~~powershell
$current = Get-LabPrimary

docker compose exec -T tools redis-cli -e -2 --json -h $current.Endpoint -p $current.Port HGETALL $EventsKey |
    Set-Content -LiteralPath .\artifacts\live-events.json -Encoding utf8

docker compose exec -T tools redis-cli -e --raw -h $current.Endpoint -p $current.Port GET $TotalKey |
    Set-Content -LiteralPath .\artifacts\live-total.txt -Encoding utf8

docker compose logs --since 15m a b s1 s2 s3 |
    Set-Content -LiteralPath .\artifacts\failover.log -Encoding utf8
~~~

-2 --json giữ HGETALL ở dạng JSON array cặp field/value của RESP2 để script đối soát bên dưới có định dạng xác định. Vì writer đã dừng, HGETALL và GET riêng không bị event mới chen giữa trong lab.

Redis replication bất đồng bộ có thể làm mất ghi khi failover nếu ghi chưa tới bản sao được chọn. Một lần chạy không mất ghi không chứng minh xác suất mất bằng không. Xem [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).

## 10. Đối soát theo tập ID và payload

Đặt:

~~~text
I = các ID có intent
A = các ID có ack hợp lệ
U = I \ A
R = các ID đang có trong Redis được kiểm tra
~~~

Các nhóm cần báo cáo:

| Nhóm | Ý nghĩa |
| --- | --- |
| A \ R | Ghi đã ack nhưng không thấy trong dữ liệu đang kiểm tra |
| U ∩ R | Chưa có ack nhưng Redis có event |
| U \ R | Chưa có ack và chưa thấy trong Redis |
| R \ I | Event không có trong nhật ký intent của lần lab |
| Cùng ID, khác amount | Xung đột dữ liệu/payload |
| total khác tổng amount trong R | Invariant giữa receipt và tác dụng bị vi phạm |

Có intent chưa đồng nghĩa Redis đã nhận request. Có ack là bằng chứng phía client tại thời điểm đó, chưa phải chứng nhận bền vững qua mọi lỗi.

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
            throw "Journal có payload xung đột: $id"
        }
        $expected[$id] = $amount
    }
    if ($row.kind -eq 'ack') {
        [void]$acked.Add([string]$row.eventId)
    }
}

$pairs = @((Get-Content -LiteralPath $EventsFile -Raw) | ConvertFrom-Json)
if ($pairs.Count % 2 -ne 0) {
    throw 'HGETALL không có định dạng RESP2 JSON pair array.'
}

$present = @{}
for ($i = 0; $i -lt $pairs.Count; $i += 2) {
    $present[[string]$pairs[$i]] = [long]$pairs[$i + 1]
}

$totalText = (Get-Content -LiteralPath $TotalFile -Raw).Trim()
if ($totalText -notmatch '^\d+$') {
    throw 'Không đọc được total hợp lệ; không tự thay lỗi bằng 0.'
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
    throw 'Dữ liệu có xung đột hoặc invariant nội bộ không đạt.'
}
~~~

Chạy:

~~~powershell
.\lab\reconcile.ps1 -EventsFile .\artifacts\live-events.json -TotalFile .\artifacts\live-total.txt
~~~

MissingAcked không bị giấu đi dù invariant nội bộ còn đúng. Ngược lại, không có MissingAcked chưa đủ nếu có payload sai hoặc tổng không khớp.

Với e0081, nếu được áp dụng như dự kiến, nó xuất hiện trong UncertainPresent. Kết quả chứng minh vì sao không nên gửi lại bằng ID mới khi chưa biết lần trước đã thực hiện chưa.

## 11. Đưa primary cũ trở lại và kiểm tra dự phòng

Trước khi khởi động lại a, có thể giữ bản dữ liệu sau crash để làm bằng chứng:

~~~powershell
docker compose cp a:/data .\artifacts\a-after-crash
docker compose start a
docker compose exec -T tools redis-cli -h a INFO replication
docker compose exec -T tools redis-cli -h b INFO replication
~~~

Sentinel cần đưa a về vai trò phù hợp với primary mới. Không tự ép a trở lại primary chỉ vì nó là primary ban đầu.

Kiểm tra primary hiện tại, replica liên quan, trạng thái link và sync. Dịch vụ có thể đã phục hồi trước khi đủ dự phòng; ghi riêng hai mốc này.

Không dùng REPLICAOF/ép vai trò thủ công để làm đẹp sơ đồ trong lúc chưa hiểu topology. Việc đồng bộ lại primary cũ có thể thay dữ liệu của nó theo lịch sử được chọn; vì vậy giữ bằng chứng trước nếu cần đối soát sâu.

## 12. Restore RDB vào mạng cách ly

Phép thử restore cố ý dùng checkpoint chỉ có e0001–e0020. Nó khác dữ liệu live sau failover.

Kiểm tra hash:

~~~powershell
$manifest = Get-Content -LiteralPath .\artifacts\checkpoint.json -Raw | ConvertFrom-Json
$actualHash = (Get-FileHash -LiteralPath .\artifacts\checkpoint.rdb -Algorithm SHA256).Hash

if ($actualHash -ne $manifest.RdbSha256) {
    throw 'RDB không khớp manifest; dừng restore.'
}
~~~

Project name là mới và restore-data chưa được dùng trong lần lab này. Nếu đã có dữ liệu restore trước, tạo project lab mới hoặc kiểm tra trạng thái trước; không ghi đè một nguồn khôi phục chưa được bảo toàn.

Tạo container/volume nhưng chưa khởi động Redis đích, chép file rồi chạy:

~~~powershell
docker compose --profile restore create restore restore-tools
docker compose cp .\artifacts\checkpoint.rdb restore:/data/dump.rdb
docker compose --profile restore up -d restore restore-tools

docker compose exec -T restore-tools redis-cli -h restore INFO persistence
docker compose exec -T restore-tools redis-cli -h restore PING
docker compose exec -T restore-tools redis-cli -h restore HLEN $EventsKey
docker compose exec -T restore-tools redis-cli -h restore GET $TotalKey
~~~

Cần thấy hết loading, 20 event và total 210 nếu checkpoint đã được tạo đúng. Kiểm tra key theo run ID trong manifest; nếu đang dùng terminal khác, nạp drill.ps1 để có biến đúng.

Restore đích tắt AOF để phép thử này chỉ nạp RDB đã chọn. Nếu vừa có AOF vừa có RDB và bật AOF, Redis có thể dùng AOF khi khởi động; sao chép RDB vào đó rồi thấy dữ liệu khác chưa chứng minh RDB sai.

Không nối restore vào Sentinel hoặc writer live trong lúc kiểm tra. Bản restore cũ chưa phải nguồn thay thế được chấp nhận cho dịch vụ.

## 13. Đối soát bản restore và kiểm tra TTL

Export khi không có writer vào restore:

~~~powershell
docker compose exec -T restore-tools redis-cli -e -2 --json -h restore HGETALL $EventsKey |
    Set-Content -LiteralPath .\artifacts\restore-events.json -Encoding utf8

docker compose exec -T restore-tools redis-cli -e --raw -h restore GET $TotalKey |
    Set-Content -LiteralPath .\artifacts\restore-total.txt -Encoding utf8

.\lab\reconcile.ps1 -EventsFile .\artifacts\restore-events.json -TotalFile .\artifacts\restore-total.txt
~~~

Kỳ vọng:

- Tập event trong checkpoint khớp manifest, amount đúng và total 210.
- Những ack sau checkpoint có thể nằm trong MissingAcked khi so với toàn nhật ký.
- Khoảng thiếu đó phản ánh điểm phục hồi của backup cũ, không tự là lỗi đọc file.
- Event ngoài intent hoặc amount khác vẫn là bất thường cần điều tra.

### TTL không được bắt đầu lại từ lúc restore

~~~powershell
docker compose exec -T restore-tools redis-cli -h restore PEXPIRETIME $TtlKey
docker compose exec -T restore-tools redis-cli -h restore PTTL $TtlKey
~~~

Nếu fixture chưa hết hạn, PEXPIRETIME cần khớp mốc tuyệt đối trong manifest; PTTL đã giảm theo thời gian trôi qua. Nếu quá deadline, key không tồn tại là kết quả hợp lệ.

PEXPIRETIME có từ Redis 7.0, trả thời điểm hết hạn Unix mili giây. Nó giúp phân biệt “giữ deadline cũ” với “đặt lại TTL từ bây giờ”. Xem [PEXPIRETIME](https://redis.io/docs/latest/commands/pexpiretime/).

Không reset TTL chỉ để số key sau restore giống snapshot ban đầu. Điều đó có thể kéo dài session, khóa hoặc dữ liệu tạm ngoài hợp đồng.

## 14. Replay có kiểm soát để hoàn thiện bản restore

Chỉ thực hiện khi invariant nội bộ đạt, không có payload mismatch/unexpected và nhật ký intent được coi là nguồn hợp lệ của fixture. Bài không có tác dụng bên ngoài Redis nên có thể replay các intent; sản phẩm thật cần kiểm tra riêng quyền tái thực hiện nghiệp vụ.

Không sửa nhật ký ack gốc. Kết quả replay là bằng chứng của lần khôi phục, không phải bằng chứng client đã nhận ack trong lần đầu.

~~~powershell
$intents = @(Get-Content -LiteralPath .\artifacts\journal.jsonl |
    ForEach-Object { $_ | ConvertFrom-Json } |
    Where-Object { $_.kind -eq 'intent' } |
    Group-Object -Property eventId |
    ForEach-Object { $_.Group[0] })

foreach ($event in $intents) {
    docker compose exec -T restore-tools redis-cli -e --raw -h restore --eval /lab/apply-event.lua $EventsKey $TotalKey , $event.eventId ([string]$event.amount)
    if ($LASTEXITCODE -ne 0) {
        throw 'Replay chưa hoàn tất; giữ nguyên artifact để điều tra.'
    }
}
~~~

Event đã có trả DUPLICATE; event thiếu trả APPLIED. Sau đó export restore một lần nữa bằng các lệnh ở phần trước vào tên file mới, rồi chạy đối soát.

Nếu đã tạo đúng một intent cho mỗi ID e0001–e0081, tổng mục tiêu sau replay là:

~~~text
1 + 2 + ... + 81 = 3321
~~~

Tuy nhiên, hãy tính từ tập intent thực tế và amount đã xác minh, không hardcode 3321 để che các event bị bỏ qua trong quá trình chạy. Một số intent chưa ack có thể chưa từng tới Redis live nhưng vẫn được áp dụng ở đích restore theo quyết định replay của bài.

Thử replay cùng tập lần hai: tập ID và total phải giữ nguyên. Nếu total tăng, cần kiểm tra đường ghi hoặc receipt trước khi coi bản restore đã đạt.

## 15. Đo RTO/RPO mà không suy quá phạm vi

Một timeline có ích:

~~~text
tFault:              tạo lỗi a
tDetected:           Sentinel ghi nhận lỗi theo log
tPrimaryChanged:     Sentinel trả endpoint primary mới
tFirstAckAfter:      writer nhận ack đầu sau gián đoạn
tServiceStable:      chức năng fixture hoạt động ổn định theo tiêu chí
tRedundancyRestored: a đã trở lại và replication ổn định
~~~

Báo khoảng phục hồi dịch vụ cùng cách lấy mẫu. Docker exec, lịch writer và thao tác con người làm độ phân giải của bài khá thô; không báo một SLA quá chính xác.

Về dữ liệu, báo số ID/giá trị MissingAcked và nhóm Uncertain, kèm thời điểm ack liên quan. Đừng dùng một ID lớn nhất để mặc định mọi ID trước đó đều còn; sự thiếu có thể thành các lỗ trong tập.

Phân biệt ba điểm:

| Điểm dữ liệu | Ý nghĩa |
| --- | --- |
| Live sau failover | Những gì primary mới thực sự phục vụ |
| Restore checkpoint | Những gì backup tại thời điểm cũ có thể tái dựng |
| Restore sau replay | Kết quả đã bù bằng nhật ký được chấp nhận |

Nếu restore sau replay đủ intent, không được nói backup gốc tự có RPO bằng không. Nguồn event bổ sung là một phần của cơ chế phục hồi.

WAIT có thể dùng trong một biến thể để chờ replica xác nhận các ghi trước trên cùng connection, nhưng không tạo bảo đảm nhất quán mạnh hay chống mọi mất dữ liệu. Không gọi WAIT bằng một redis-cli mới rồi coi nó xác nhận các ghi của những connection cũ. Xem [WAIT](https://redis.io/docs/latest/commands/wait/).

## 16. Liên hệ với ứng dụng Java thực tế

Một Java client Sentinel cần biết danh sách Sentinel và tên primary logic, rồi kết nối đúng node dữ liệu. Credentials/TLS của Sentinel có thể khác node Redis. Địa chỉ được phát hiện phải tới được từ mạng JVM, không chỉ từ máy quản trị.

Khi failover, chú ý:

- Timeout sau ghi là kết quả chưa rõ, không phải chắc chắn chưa thực thi.
- Retry phải giữ event ID và payload; không phát sinh ID mới trong catch block.
- Lưu receipt trong Redis giảm cộng trùng khi trạng thái còn nguyên, không tự giải quyết receipt mất theo failover.
- Java client cần refresh/reconnect theo cơ chế được hỗ trợ; không hardcode primary cũ.
- Không tạo/đóng cả client cho mỗi event để ép phát hiện primary; đó không phải cách harness demo nên được đưa vào production.
- Consumer hoặc tác vụ ngoài Redis phải có hợp đồng chống trùng/đối soát riêng.

Journal lab nên được thay bằng nguồn event/ledger có độ bền và quyền truy cập phù hợp nếu bài toán yêu cầu. Một file local chưa được fsync hoặc máy client cũng mất không thể là bằng chứng đầy đủ cho mọi tình huống.

## 17. Những lỗi cần nhận ra trong diễn tập

| Biểu hiện | Hướng kiểm tra |
| --- | --- |
| Sentinel không khởi động | File hiệu lực có ghi được và mỗi Sentinel có file riêng không? |
| Replica chưa sẵn sàng khi tạo lỗi | Initial sync/link/role và dữ liệu fixture trước fault |
| Sentinel có primary mới nhưng client không ghi được | Endpoint phát hiện có tới được từ mạng client, role và thời điểm hội tụ |
| Không thấy ghi mất trong một run | Không kết luận replication không thể mất ghi |
| Restore có dữ liệu mới hơn checkpoint | Có vô tình nạp AOF khác hoặc dùng volume cũ không? |
| Restore thiếu key TTL | Deadline đã qua hay có lỗi dữ liệu khác? |
| HLEN đúng nhưng total sai | So payload theo ID, kiểm tra partial effect và nguồn fixture |
| Replay làm total tăng lần hai | Có đổi ID, mất receipt hoặc đường ghi bỏ qua script không? |
| Primary cũ lên rồi dữ liệu thay đổi | Theo dõi Sentinel reconfiguration và lịch sử được chọn |
| Báo RPO bằng không sau replay | Tách khả năng backup với nguồn event dùng bù dữ liệu |

Một diễn tập có phát hiện khoảng thiếu dữ liệu vẫn có giá trị. Mục tiêu là biết giới hạn và cách đối soát trước khi gặp sự cố thật, không phải làm mọi dòng báo cáo luôn xanh.

## 18. Đầu ra, dọn lab và tiêu chí đạt

Cần lưu:

1. Topology và image ID/digest.
2. Preflight: role, replica, Sentinel quorum và dữ liệu checkpoint.
3. journal.jsonl cùng cách hiểu intent/ack/unconfirmed.
4. checkpoint.rdb, checksum và manifest.
5. Timeline fault/failover/khôi phục dự phòng.
6. Báo cáo đối soát live, restore cũ và restore sau replay.
7. Kết quả TTL và replay lần hai.
8. Khoảng mất dữ liệu đã biết, phần chưa xác định và giới hạn phép thử.
9. Điều chỉnh đề xuất cho RTO/RPO mục tiêu của ứng dụng.

Dừng project sau khi đã chốt artifact:

~~~powershell
docker compose --profile restore down
~~~

Lệnh này dừng/xóa container và network của project, giữ named volume theo mặc định. Không thêm tùy chọn xóa volume trước khi đã lưu và kiểm tra bằng chứng cần giữ. Thư mục artifacts và file lab vẫn là hồ sơ của lần diễn tập.

Tiêu chí đạt là bạn giải thích được nguồn của mọi event trong đích phục hồi, các khoảng thiếu và lý do của từng bước replay. Không coi PONG, đủ số key hoặc Sentinel đổi primary là tiêu chí duy nhất.

Các câu hỏi tự kiểm tra:

- Một intent chưa ack có thể thuộc những trạng thái thực thi nào?
- Vì sao cần so payload theo ID ngoài số lượng và tổng?
- Failover thành công khác restore thành công ở đâu?
- Tại sao bản RDB chỉ có 20 event nhưng vẫn có thể là backup đúng?
- Vì sao phải tắt AOF ở đích khi muốn kiểm chứng riêng RDB đã chọn?
- TTL sau restore nên tính lại hay giữ deadline tuyệt đối?
- Replay fixture trong bài khác replay một lệnh chuyển tiền ở điểm nào?
- Có đủ dữ liệu sau replay cho phép kết luận gì về RPO của backup gốc?
- Vì sao WAIT trên connection khác không chứng minh những ghi trước của client cũ?
- Ba Sentinel trên cùng host chưa kiểm chứng được loại lỗi nào?

Diễn tập hoàn chỉnh cần ba bằng chứng song song: dịch vụ đã đổi đường phục vụ, dữ liệu sau lỗi đã được đối soát và nguồn khôi phục đã được kiểm chứng độc lập. Khi tách ba việc này, bạn có thể mô tả trung thực cả khả năng phục hồi lẫn phần dữ liệu còn cần xử lý.
