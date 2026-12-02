# Xây rate limiter nguyên tử và đo dưới tải đồng thời

Một rate limiter phải quyết định cho phép hoặc từ chối khi nhiều request đến cùng lúc từ nhiều instance. Nếu ứng dụng đọc counter, tự so sánh rồi ghi lại bằng các lệnh rời, hai request có thể cùng dùng một lượt cuối. Chạy thử tuần tự thường không làm lộ lỗi này.

Bài thực hành xây một limiter dùng cửa sổ thời gian cố định, thực thi quyết định trong Lua và đo bằng chương trình Java nhiều worker. Mục tiêu gồm hai phần độc lập: chứng minh quota được tôn trọng theo hợp đồng, rồi đo độ trễ và tốc độ xử lý của cấu hình thử nghiệm. Throughput cao không thay thế được kiểm chứng tính đúng.

Lab dùng Redis 7.0 trở lên, redis-cli, Java 17 và Maven. Redis tại 127.0.0.1:6379 là môi trường thử riêng; không chạy tải này lên dịch vụ dùng chung khi chưa có phạm vi tải phù hợp.

## 1. Chốt hợp đồng trước khi chọn thuật toán

Trong bài, mỗi subject có một hạn mức L request **được nhận** trong mỗi cửa sổ W mili giây. Subject có thể đại diện một user và một nhóm API đã được xác định ở service.

~~~text
windowId = floor(serverNowMs / W)
window   = [windowId × W, (windowId + 1) × W)
~~~

Đây là cửa sổ gắn với thời gian server, không bắt đầu lại từ request đầu tiên.

| Quy tắc | Hợp đồng lab |
| --- | --- |
| Điểm quyết định | Thời gian và thứ tự thực thi script tại Redis |
| Counter | Đếm lượt được nhận, không đếm mọi lần thử |
| Request khi còn quota | allowed = 1, counter tăng một |
| Request khi hết quota | allowed = 0, counter giữ nguyên |
| Qua cửa sổ mới | Bắt đầu counter của cửa sổ mới |
| Request ở sát ranh giới | Thuộc cửa sổ do Redis trả về |
| Lỗi Redis/timeout | Chưa có quyết định đáng tin; khác với bị từ chối do quota |
| Retry sau timeout | Không tự coi là cùng một lần kiểm tra đã có kết quả |

Ví dụ L = 37, W = 1000. Trong một window ID, tối đa 37 quyết định allowed. Nếu bài đo đi qua hai window, tổng allowed có thể lớn hơn 37 mà vẫn đúng.

Redis là nơi lưu quota dùng chung giúp các instance không có counter tách rời. Lua có thể gom vòng đọc–quyết định–cập nhật vào một thao tác nguyên tử. Xem [Redis rate limiter](https://redis.io/docs/latest/develop/use-cases/rate-limiter/).

### Giới hạn vốn có của fixed window

Fixed window có thể nhận gần L request ở cuối một cửa sổ và gần L request ở đầu cửa sổ sau. Trong một khoảng ngắn bao quanh ranh giới, tổng có thể gần 2L.

Vì vậy, “không quá L trong từng window ID” khác “không quá L trong mọi khoảng trượt dài W”. Nếu sản phẩm yêu cầu điều thứ hai hoặc muốn làm phẳng burst, cần thuật toán khác như sliding window hoặc token bucket.

## 2. Vì sao các cách viết đơn giản có thể sai?

### 2.1. GET rồi SET làm mất cập nhật

Giả sử limit là 1 và key chưa có:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant R as Redis
    participant B as Request B
    A->>R: GET counter
    R-->>A: 0
    B->>R: GET counter
    R-->>B: 0
    A->>R: SET counter = 1
    B->>R: SET counter = 1
    Note over A,B: Cả hai đều cho phép, nhưng counter cuối chỉ bằng 1
~~~

Nếu chỉ kiểm tra counter cuối <= limit, bài kiểm tra vẫn có thể pass sai. Cần đếm các quyết định cho phép thực sự trả về, không chỉ đọc giá trị cuối.

### 2.2. INCR nguyên tử chưa tự giải quyết mọi bước

INCR là một lệnh nguyên tử, dùng 0 làm giá trị khởi đầu nếu key chưa tồn tại. Nhưng nhóm lệnh INCR rồi đặt expiration ở một round trip khác vẫn có khoảng trống nếu client dừng giữa chừng. Xem [INCR và mẫu rate limiter](https://redis.io/docs/latest/commands/incr/).

Cũng cần phân biệt hai thiết kế:

- INCR mọi request rồi cho phép khi giá trị <= L: counter có thể vượt L nhưng số allowed vẫn đúng.
- Chỉ tăng counter khi được nhận: counter không vượt L, nhưng điều kiện và tăng phải cùng đơn vị nguyên tử.

Bài chọn thiết kế thứ hai. Không kết luận một limiter sai chỉ vì counter vượt L nếu hợp đồng của nó là đếm mọi lần thử.

## 3. Thiết kế key và trạng thái

Một subject dùng một Hash:

~~~text
rl:{login_user42}:fixed:v1
~~~

Các field:

| Field | Nội dung |
| --- | --- |
| windowId | ID cửa sổ đang lưu |
| used | Số lượt đã được nhận trong cửa sổ đó |
| limit | Limit được dùng cho trạng thái |
| windowMs | Độ dài cửa sổ được dùng |

Trong bài đo, key có một run ID riêng để tránh trạng thái từ lần chạy trước. TTL kết thúc ở windowEndMs, không ở “W mili giây kể từ lần request cuối”.

Hash tag trong ví dụ giúp namespace rõ ràng khi mở rộng sang nhiều key liên quan. Hiện script chỉ dùng một key, nên không cần phối hợp nhiều slot. Không đặt mọi subject vào cùng một tag như {global} nếu không muốn dồn tải vào một slot.

Subject phải được xác định từ danh tính đáng tin ở tầng ứng dụng. Nếu người dùng tự đổi key qua header tùy ý, limiter đúng về nguyên tử vẫn có thể bị vượt bằng cách tạo danh tính mới.

Giữ cùng một policy cho một key trong cửa sổ. Nếu instance khác gọi cùng key với limit hoặc windowMs khác, script trả POLICY_MISMATCH thay vì âm thầm đổi quota.

## 4. Lua script thực hiện quyết định nguyên tử

Tạo file limiter.lua trong thư mục lab:

~~~lua
-- KEYS[1] = key Hash của subject
-- ARGV[1] = limit
-- ARGV[2] = windowMs
--
-- Trả về:
-- [allowed, limit, remaining, retryAfterMs,
--  windowId, serverNowMs, used, windowEndMs]

if #KEYS ~= 1 or #ARGV ~= 2 then
    return redis.error_reply('BAD_ARGUMENT_COUNT')
end

if not string.match(ARGV[1], '^%d+$')
   or not string.match(ARGV[2], '^%d+$') then
    return redis.error_reply('BAD_POLICY')
end

local limit = tonumber(ARGV[1])
local windowMs = tonumber(ARGV[2])

if not limit or limit < 1 or limit > 1000000
   or limit ~= math.floor(limit) then
    return redis.error_reply('BAD_LIMIT')
end

if not windowMs or windowMs < 100 or windowMs > 86400000
   or windowMs ~= math.floor(windowMs) then
    return redis.error_reply('BAD_WINDOW')
end

local keyType = redis.call('TYPE', KEYS[1]).ok
if keyType ~= 'none' and keyType ~= 'hash' then
    return redis.error_reply('BAD_STATE_TYPE')
end

local t = redis.call('TIME')
local now = tonumber(t[1]) * 1000
          + math.floor(tonumber(t[2]) / 1000)
local windowId = math.floor(now / windowMs)
local windowEnd = (windowId + 1) * windowMs
local used = 0

if keyType == 'hash' then
    local state = redis.call('HMGET', KEYS[1],
        'windowId', 'used', 'limit', 'windowMs')

    local storedWindow = tonumber(state[1])
    local storedUsed = tonumber(state[2])
    local storedLimit = tonumber(state[3])
    local storedWindowMs = tonumber(state[4])

    if not storedWindow or not storedUsed
       or not storedLimit or not storedWindowMs
       or storedWindow ~= math.floor(storedWindow)
       or storedUsed ~= math.floor(storedUsed)
       or storedUsed < 0 or storedUsed > storedLimit then
        return redis.error_reply('BAD_STATE')
    end

    if storedLimit ~= limit or storedWindowMs ~= windowMs then
        return redis.error_reply('POLICY_MISMATCH')
    end

    if redis.call('PTTL', KEYS[1]) < 0 then
        return redis.error_reply('STATE_TTL_MISSING')
    end

    if storedWindow > windowId then
        return redis.error_reply('CLOCK_MOVED_BACKWARD')
    end

    if storedWindow == windowId then
        used = storedUsed
    end
end

if used >= limit then
    return {0, limit, 0, math.max(1, windowEnd - now),
            windowId, now, used, windowEnd}
end

used = used + 1

redis.call('HSET', KEYS[1],
    'windowId', string.format('%.0f', windowId),
    'used', used,
    'limit', limit,
    'windowMs', windowMs)
redis.call('PEXPIREAT', KEYS[1], windowEnd)

return {1, limit, limit - used, 0,
        windowId, now, used, windowEnd}
~~~

### Các điểm cần hiểu trong script

TIME dùng thời gian Redis để các instance Java không tự chia cửa sổ theo đồng hồ khác nhau. Nó trả giây và phần microsecond; script chuyển thành mili giây. Xem [TIME](https://redis.io/docs/latest/commands/time/).

PEXPIREAT dùng mốc Unix mili giây. Việc đặt lại cùng windowEnd không kéo dài cửa sổ theo request; request bị từ chối không ghi lại TTL. Xem [PEXPIREAT](https://redis.io/docs/latest/commands/pexpireat/).

Lua thực thi không bị lệnh khác chen giữa, nên hai request không cùng tiêu một lượt cuối. Nhưng script vẫn chặn các hoạt động khác trong thời gian chạy, vì vậy không đặt sleep, vòng quét keyspace hoặc công việc không giới hạn vào nó. Xem [Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/).

Các kiểm tra dự kiến được thực hiện trước ghi. Tính nguyên tử không đồng nghĩa tự rollback mọi lệnh đã chạy nếu gặp lỗi runtime; vẫn cần phân biệt lỗi tài nguyên với quyết định quota.

## 5. Kiểm tra tuần tự trước khi đo tải

Trong PowerShell:

~~~powershell
$limiterSha = (Get-Content -LiteralPath .\limiter.lua -Raw | redis-cli -h 127.0.0.1 -p 6379 --raw -x SCRIPT LOAD).Trim()

if ($limiterSha -notmatch '^[0-9a-f]{40}$') {
    throw 'Không tải được script; kiểm tra kết nối và quyền.'
}

$probeKey = 'rl:{manual-' + [guid]::NewGuid().ToString() + '}:fixed:v1'

redis-cli -h 127.0.0.1 -p 6379 EVALSHA $limiterSha 1 $probeKey 3 60000
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $limiterSha 1 $probeKey 3 60000
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $limiterSha 1 $probeKey 3 60000
redis-cli -h 127.0.0.1 -p 6379 EVALSHA $limiterSha 1 $probeKey 3 60000
redis-cli -h 127.0.0.1 -p 6379 HGETALL $probeKey
redis-cli -h 127.0.0.1 -p 6379 PTTL $probeKey
~~~

Nếu bốn lời gọi nằm cùng window ID, ba lần đầu allowed = 1 và lần thứ tư allowed = 0. Nếu vô tình đi qua ranh giới phút, đọc window ID rồi giải thích kết quả thay vì sửa kỳ vọng cho khớp.

PTTL cần giảm về cuối cửa sổ; -1 là key không có TTL, -2 là key không còn tồn tại. Key hết hạn sau cửa sổ là hành vi mong đợi. Xem [PTTL](https://redis.io/docs/latest/commands/pttl/).

Thử cùng key với limit khác khi key còn tồn tại: phải nhận POLICY_MISMATCH. Thử limit 0, window âm hoặc key sai kiểu trong namespace fixture riêng: phải nhận lỗi, không coi là quyết định allowed/denied.

## 6. Tạo chương trình Java đo đồng thời

Cấu trúc thư mục:

~~~text
rate-limit-lab/
  pom.xml
  limiter.lua
  src/main/java/RateLimitLoad.java
~~~

pom.xml:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>lab.redis</groupId>
  <artifactId>rate-limit-lab</artifactId>
  <version>1.0-SNAPSHOT</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
  <dependencies>
    <dependency>
      <groupId>io.lettuce</groupId>
      <artifactId>lettuce-core</artifactId>
      <version>7.6.0.RELEASE</version>
    </dependency>
  </dependencies>
  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
      <plugin>
        <groupId>org.codehaus.mojo</groupId>
        <artifactId>exec-maven-plugin</artifactId>
        <version>3.5.0</version>
      </plugin>
    </plugins>
  </build>
</project>
~~~

Đây là phiên bản dependency của lab, không phải yêu cầu dùng cùng phiên bản cho mọi dự án. API script thuộc Lettuce; thông tin phát hành có tại [Lettuce releases](https://github.com/redis/lettuce/releases).

### Mã RateLimitLoad.java

Chương trình dùng nhiều worker nhưng chia sẻ một connection Lettuce thông thường. Nó không dùng lệnh blocking, transaction hoặc thay đổi trạng thái connection giữa các worker.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public final class RateLimitLoad {
    record Sample(long windowId, long allowed,
                  long used, long latencyNs) {}

    static long number(Object value) {
        return ((Number) value).longValue();
    }

    static double percentileMs(long[] sorted, double p) {
        if (sorted.length == 0) return Double.NaN;
        int index = Math.max(0,
                (int) Math.ceil(p * sorted.length) - 1);
        return sorted[index] / 1_000_000.0;
    }

    public static void main(String[] args) throws Exception {
        Path scriptPath = Path.of(
                args.length > 0 ? args[0] : "limiter.lua");
        int requests = args.length > 1
                ? Integer.parseInt(args[1]) : 5000;
        int concurrency = args.length > 2
                ? Integer.parseInt(args[2]) : 32;
        long limit = args.length > 3
                ? Long.parseLong(args[3]) : 37;
        long windowMs = args.length > 4
                ? Long.parseLong(args[4]) : 1000;

        if (requests < 1 || requests > 100_000
                || concurrency < 1 || concurrency > 256
                || limit < 1 || limit > 1_000_000
                || windowMs < 100 || windowMs > 86_400_000) {
            throw new IllegalArgumentException("Invalid lab settings");
        }

        String runId = UUID.randomUUID().toString();
        boolean exclusiveKey = args.length <= 5;
        String key = exclusiveKey
                ? "rl:{lab-" + runId + "}:fixed:v1"
                : args[5];
        if (!key.matches("[A-Za-z0-9_{}:-]{1,200}")) {
            throw new IllegalArgumentException("Invalid lab key");
        }

        String lua = Files.readString(scriptPath);
        RedisURI uri = RedisURI.Builder.redis("127.0.0.1", 6379)
                .withTimeout(Duration.ofSeconds(5))
                .build();
        RedisClient client = RedisClient.create(uri);

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> commands = connection.sync();
            String sha = commands.scriptLoad(lua);

            // Warm-up dùng key khác, không tiêu quota của lần đo.
            String warmKey = "rl:{warm-" + runId + "}:fixed:v1";
            for (int i = 0; i < 50; i++) {
                commands.evalsha(sha, ScriptOutputType.MULTI,
                        new String[]{warmKey},
                        Long.toString(limit), Long.toString(windowMs));
            }

            int workers = Math.min(concurrency, requests);
            ExecutorService pool = Executors.newFixedThreadPool(workers);
            CountDownLatch ready = new CountDownLatch(workers);
            CountDownLatch start = new CountDownLatch(1);
            AtomicBoolean stop = new AtomicBoolean(false);
            AtomicInteger attempted = new AtomicInteger();
            AtomicInteger errors = new AtomicInteger();
            AtomicReference<String> firstError = new AtomicReference<>();
            List<Future<List<Sample>>> futures = new ArrayList<>();

            try {
                for (int w = 0; w < workers; w++) {
                    final int worker = w;
                    futures.add(pool.submit(() -> {
                        List<Sample> local = new ArrayList<>();
                        ready.countDown();
                        start.await();

                        for (int i = worker;
                             i < requests && !stop.get();
                             i += workers) {
                            attempted.incrementAndGet();
                            long before = System.nanoTime();

                            try {
                                List<Object> reply = commands.evalsha(
                                        sha, ScriptOutputType.MULTI,
                                        new String[]{key},
                                        Long.toString(limit),
                                        Long.toString(windowMs));

                                long elapsed = System.nanoTime() - before;
                                if (reply.size() != 8) {
                                    throw new IllegalStateException(
                                            "Unexpected reply shape");
                                }

                                long allowed = number(reply.get(0));
                                long returnedLimit = number(reply.get(1));
                                long used = number(reply.get(6));
                                if ((allowed != 0 && allowed != 1)
                                        || returnedLimit != limit
                                        || used < 0 || used > limit) {
                                    throw new IllegalStateException(
                                            "Invalid decision");
                                }

                                local.add(new Sample(
                                        number(reply.get(4)),
                                        allowed, used, elapsed));
                            } catch (RuntimeException e) {
                                errors.incrementAndGet();
                                firstError.compareAndSet(null,
                                        e.getClass().getSimpleName());
                                // Dừng phát request mới sau lỗi đầu tiên.
                                // Các request đang bay có thể vẫn hoàn tất.
                                stop.set(true);
                            }
                        }
                        return local;
                    }));
                }

                ready.await();
                long began = System.nanoTime();
                start.countDown();

                List<Sample> samples = new ArrayList<>();
                for (Future<List<Sample>> future : futures) {
                    samples.addAll(future.get());
                }
                double seconds =
                        (System.nanoTime() - began) / 1_000_000_000.0;

                Map<Long, List<Sample>> windows = new TreeMap<>();
                long allowedTotal = 0;
                for (Sample sample : samples) {
                    windows.computeIfAbsent(sample.windowId(),
                            ignored -> new ArrayList<>()).add(sample);
                    allowedTotal += sample.allowed();
                }

                boolean violation = false;
                for (Map.Entry<Long, List<Sample>> entry
                        : windows.entrySet()) {
                    long decisions = entry.getValue().size();
                    long admitted = entry.getValue().stream()
                            .mapToLong(Sample::allowed).sum();
                    long expected = Math.min(limit, decisions);

                    boolean ok = admitted <= limit
                            && (!exclusiveKey || admitted == expected);
                    violation |= !ok;

                    System.out.printf(
                            "window=%d decisions=%d allowed=%d expected=%s ok=%s%n",
                            entry.getKey(), decisions, admitted,
                            exclusiveKey ? Long.toString(expected) : "MERGE",
                            ok);
                }

                long[] latencies = samples.stream()
                        .mapToLong(Sample::latencyNs).toArray();
                Arrays.sort(latencies);

                System.out.printf(
                        "requested=%d attempted=%d decisions=%d errors=%d allowed=%d denied=%d%n",
                        requests, attempted.get(), samples.size(),
                        errors.get(), allowedTotal,
                        samples.size() - allowedTotal);
                System.out.printf(
                        "seconds=%.3f attemptedPerSec=%.1f decisionsPerSec=%.1f admittedPerSec=%.1f%n",
                        seconds, attempted.get() / seconds,
                        samples.size() / seconds, allowedTotal / seconds);
                System.out.printf(
                        "decisionLatencyMs p50=%.3f p95=%.3f p99=%.3f%n",
                        percentileMs(latencies, 0.50),
                        percentileMs(latencies, 0.95),
                        percentileMs(latencies, 0.99));

                StringBuilder csv = new StringBuilder(
                        "runId,key,windowId,allowed,used,latencyNs\n");
                for (Sample sample : samples) {
                    csv.append(runId).append(',').append(key).append(',')
                            .append(sample.windowId()).append(',')
                            .append(sample.allowed()).append(',')
                            .append(sample.used()).append(',')
                            .append(sample.latencyNs()).append('\n');
                }
                Path csvPath = Path.of("samples-" + runId + ".csv");
                Files.writeString(csvPath, csv);

                boolean complete = errors.get() == 0
                        && attempted.get() == requests
                        && samples.size() == requests;
                String status = !complete ? "INCONCLUSIVE"
                        : violation ? "FAIL"
                        : exclusiveKey ? "PASS" : "NEEDS_MERGE";

                System.out.println("key=" + key);
                System.out.println("csv=" + csvPath.toAbsolutePath());
                System.out.println("status=" + status);
                if (firstError.get() != null) {
                    System.out.println("firstError=" + firstError.get());
                }

                if (!complete || violation) {
                    throw new IllegalStateException(
                            "Run did not prove the invariant: " + status);
                }
            } finally {
                pool.shutdownNow();
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

Chương trình không tự retry khi có lỗi và dừng phát thêm request sau lỗi đầu. Một timeout có thể để lại quyết định đã thực hiện nhưng không được ghi vào CSV; lần chạy đó phải là INCONCLUSIVE, không được báo quota đúng chỉ vì số allowed quan sát còn thấp.

## 7. Chạy và đọc báo cáo

Từ thư mục project trong PowerShell:

~~~powershell
mvn compile exec:java "-Dexec.mainClass=RateLimitLoad" "-Dexec.args=limiter.lua 5000 32 37 1000"
~~~

Các tham số lần lượt là đường Lua, số lần thử, số worker, limit và windowMs. Lần chạy mặc định sinh key riêng.

Ví dụ một báo cáo giả định:

~~~text
window=...101 decisions=2400 allowed=37 expected=37 ok=true
window=...102 decisions=2600 allowed=37 expected=37 ok=true
requested=5000 attempted=5000 decisions=5000 errors=0 allowed=74 denied=4926
status=PASS
~~~

Đây là dữ liệu minh họa, không phải kết quả benchmark đã đo cho máy của bạn. Hai window ID giải thích vì sao tổng allowed là 74. Tổng allowed vượt 37 không phải lỗi khi quota được định nghĩa theo cửa sổ.

### Điều kiện PASS của một lần chạy độc lập

Với key riêng, không có lỗi và không có request bị mất khỏi mẫu:

~~~text
Với từng window w:
  0 <= allowed(w) <= L
  allowed(w) = min(L, decisions(w))
~~~

Điều kiện thứ hai giúp phát hiện từ chối sai khi chưa hết quota. Nếu key còn được process khác dùng, số decision trong một CSV không đại diện toàn bộ cửa sổ, nên không dùng công thức đó riêng lẻ.

Không dùng giá trị used cuối làm bằng chứng duy nhất. Lỗi GET/SET có thể cho nhiều request vào trong khi counter cuối vẫn nhỏ.

### Ba tốc độ khác nhau

| Chỉ số | Ý nghĩa |
| --- | --- |
| attemptedPerSec | Số lần thử từ harness chia thời gian chạy |
| decisionsPerSec | Số quyết định nhận được và parse hợp lệ mỗi giây |
| admittedPerSec | Số lượt được cho qua mỗi giây |

429/denied là kết quả nghiệp vụ của limiter, không phải lỗi hạ tầng. Một benchmark có hàng nghìn denied vẫn có thể vận hành đúng. Ngược lại, bỏ qua timeout rồi gọi chúng là denied sẽ làm sai cả thống kê lẫn kết luận an toàn.

Percentile trong mã là độ trễ lời gọi client của các decision thành công, đo bằng đồng hồ đơn điệu System.nanoTime. Nó không phải thời gian thực thi Lua thuần phía Redis và không bao gồm mọi thời gian chờ của một HTTP request thực tế.

## 8. Thiết kế ma trận tải có câu hỏi rõ

Giữ số request và policy như nhau, đổi concurrency theo các mức phù hợp lab, ví dụ 1, 8, 32 và 64.

| Run | Request | Worker | Limit/W | Câu hỏi |
| --- | --- | --- | --- | --- |
| A | 5000 | 1 | 37/1000 ms | Baseline tuần tự của đường client |
| B | 5000 | 8 | 37/1000 ms | Invariant có còn đúng khi cạnh tranh? |
| C | 5000 | 32 | 37/1000 ms | p95/p99 và tốc độ decision thay đổi thế nào? |
| D | 5000 | 64 | 37/1000 ms | Tăng worker còn tăng throughput hay chỉ tăng chờ? |

Ghi phiên bản Redis/JDK/Lettuce, máy chạy load và Redis, CPU quota, network path, TLS và số connection. Không so sánh hai run khác môi trường rồi quy hết khác biệt cho Lua.

Mã dùng một connection chung, nên bao gồm giới hạn của client, connection và mạng. Nó không tự đo công suất tối đa của Redis. Muốn so sánh nhiều connection, thay cấu hình có kiểm soát và ghi số connection; không tạo connection mới mỗi request.

### Mô hình closed loop của harness

Mỗi worker chờ phản hồi rồi mới phát request kế tiếp. Khi hệ thống chậm, tốc độ phát tự giảm. Vì vậy đây là closed-loop test, không phải dòng request đến với tốc độ cố định.

Nếu muốn đánh giá latency dưới tốc độ đến độc lập, cần harness có lịch phát và đo cả độ trễ phát so với lịch. Không dùng p99 của bài này để khẳng định SLA ở mọi mức RPS ngoài thực tế.

Warm-up dùng key khác và nằm ngoài khoảng đo, nhưng vẫn ghi nhận môi trường đã có warm-up. Chạy nhiều lần độc lập để quan sát biến động; không chọn riêng run đẹp nhất.

## 9. Đo nhiều process cùng một subject

Mục tiêu của Redis limiter là chia sẻ quota giữa các instance. Để thử, chạy hai process với cùng key trong hai terminal, cùng limit và windowMs:

~~~powershell
mvn compile exec:java "-Dexec.mainClass=RateLimitLoad" "-Dexec.args=limiter.lua 5000 16 37 1000 rl:{shared-run-001}:fixed:v1"
~~~

Mỗi process phải trả NEEDS_MERGE nếu không có lỗi. Đây không phải PASS toàn cục. Thu hai CSV, xác nhận cả hai run không có error và có đủ số mẫu dự kiến, rồi ghép theo **key + windowId**.

Ví dụ PowerShell sau khi thay đúng hai tên CSV:

~~~powershell
$rows = @(Import-Csv -LiteralPath @('.\samples-run-a.csv', '.\samples-run-b.csv'))
$expectedRows = 10000
$labLimit = 37

if ($rows.Count -ne $expectedRows) {
    throw 'Thiếu mẫu; chưa thể kết luận.'
}

$rows | Group-Object -Property key, windowId | ForEach-Object {
    $decisionCount = $_.Group.Count
    $admittedCount = @($_.Group | Where-Object { $_.allowed -eq '1' }).Count
    $expectedAllowed = [Math]::Min($labLimit, $decisionCount)

    [pscustomobject]@{
        Group = $_.Name
        Decisions = $decisionCount
        Allowed = $admittedCount
        Expected = $expectedAllowed
        Pass = ($admittedCount -eq $expectedAllowed)
    }

    if ($admittedCount -ne $expectedAllowed) {
        throw 'Invariant toàn cục không đạt hoặc tập mẫu chưa đầy đủ.'
    }
}
~~~

Dùng key shared mới cho mỗi đợt. Nếu có process thứ ba hoặc probe cùng key nhưng không được đưa vào CSV, kết luận exact expected không còn hợp lệ.

Không cộng quota theo số instance ứng dụng. Hai process cùng subject vẫn chia L, không phải mỗi process L.

## 10. Ranh giới cửa sổ và TTL là hai phép kiểm tra riêng

### 10.1. Qua ranh giới

Dùng limit nhỏ, chẳng hạn 3, và window 1000 ms. Phát đủ request trong một window, tiếp tục qua window kế tiếp và nhóm theo ID server trả về.

Không chỉ sleep đúng 1000 ms từ phía client rồi giả định chắc chắn đã sang cửa sổ cụ thể. Độ trễ, thời điểm bắt đầu và lịch luồng có thể thay đổi; window ID trong response là bằng chứng của quyết định.

### 10.2. Không kéo dài TTL khi bị từ chối

Sau khi hết quota, đọc PTTL theo vài mốc và gửi thêm request bị từ chối. TTL phải hướng về cùng windowEnd, không liên tục trở lại W.

Nếu key hết hạn ngay trước lần đọc PTTL và trả -2, đối chiếu windowEnd thay vì coi là lỗi. Expiration là cơ chế dọn trạng thái; công thức window ID và kiểm tra trong script mới định nghĩa cửa sổ logic.

### 10.3. Ranh giới không đáp ứng sliding-window

Lập một thử nghiệm nhận L lượt sát cuối cửa sổ, rồi L lượt đầu cửa sổ sau. Nếu hai nhóm đều được nhận và không cửa sổ nào vượt L, thuật toán đang làm đúng hợp đồng fixed window.

Đó có thể là kết quả không phù hợp với mục tiêu sản phẩm. Bài cần ghi cả tính đúng theo hợp đồng và việc hợp đồng có bảo vệ được downstream như mong muốn hay không.

## 11. Ánh xạ vào API và xử lý lỗi

Khi allowed = 0 do quota, HTTP 429 là một mã phù hợp; response có thể kèm Retry-After. RFC 6585 định nghĩa ý nghĩa 429 và khả năng gửi Retry-After. Xem [RFC 6585, phần 429](https://www.rfc-editor.org/rfc/rfc6585.html#section-4).

Ví dụ tính giây chờ từ mili giây của script:

~~~java
long retryAfterSeconds = Math.max(
        1L, (retryAfterMs + 999L) / 1000L);
~~~

Đây là thời gian chờ tới cửa sổ kế tiếp tại lúc quyết định, không phải bảo đảm request sau đó chắc chắn được nhận vì subject khác/request khác có thể dùng quota trước.

Tầng API cần phân biệt:

| Kết quả | Hành vi cần quyết định |
| --- | --- |
| allowed | Tiếp tục request nghiệp vụ |
| denied vì quota | Từ chối rõ ràng, không thực hiện tác dụng nghiệp vụ |
| Redis timeout hoặc không kết nối | Theo chính sách phụ thuộc không sẵn sàng; không giả làm quota đã hết |
| POLICY_MISMATCH/BAD_STATE | Cảnh báo cấu hình/dữ liệu, không retry vô hạn |
| NOSCRIPT | Nạp lại theo cơ chế client rồi xử lý trong deadline |

Chọn fail-open hay fail-closed theo mục tiêu chức năng và hậu quả, rồi đo riêng hành vi suy giảm. Nếu cho qua khi Redis lỗi, quota toàn cục không còn được bảo đảm trong thời gian đó. Nếu từ chối khi phụ thuộc lỗi, mã trả về nên thể hiện tình trạng dịch vụ, không đánh đồng mọi lần với 429.

Limiter chỉ đếm quyết định vào cửa. Nếu bước nghiệp vụ sau đó thất bại, bài không hoàn quota. Hoàn quota cần hợp đồng khác vì có thể bị lạm dụng hoặc tạo race giữa hoàn và request mới.

## 12. Những giới hạn cần đưa vào kết quả lab

### Mất trạng thái hoặc eviction

Nếu key bị xóa/evict trong cùng cửa sổ, limiter có thể bắt đầu lại quota. TTL đúng không bảo vệ khỏi mọi kiểu mất dữ liệu. Redis dùng làm quota quan trọng cần bộ nhớ, eviction và mức bảo toàn trạng thái phù hợp.

### Failover và retry

Replication/persistence và failover có thể ảnh hưởng counter còn lại. Lua nguyên tử trên node đang thực thi không tự là bảo đảm quota tuyệt đối qua mọi lỗi hạ tầng.

Một timeout có thể xảy ra sau khi script đã nhận một lượt. Retry sẽ là một lần kiểm tra mới trong thiết kế này, có thể tiêu thêm quota. Bài không cung cấp receipt chống trùng theo request ID; nếu cần, phải bổ sung ranh giới lưu giữ và semantics rõ.

### Thời gian server

TIME giảm lệch đồng hồ giữa các client nhưng vẫn dựa trên thời gian server. Bước nhảy đồng hồ hoặc failover sang node có đồng hồ khác có thể ảnh hưởng cửa sổ.

Script phát hiện một trường hợp storedWindow lớn hơn window hiện tại khi trạng thái còn tồn tại, nhưng không thể nhận ra mọi gián đoạn thời gian sau khi key đã hết hạn. Đồng bộ thời gian và mô hình lỗi vẫn là điều kiện vận hành.

### Đổi policy trong rollout

Cùng key với hai policy bị từ chối để lộ cấu hình không đồng nhất. Đổi version trong tên key sẽ tạo quota mới và có thể cho thêm lượt trong giai đoạn chuyển đổi. Cần kế hoạch rollout policy, không chỉ thêm hậu tố v2 để làm hết lỗi.

### Nhiều quota cùng lúc

Quota user và quota tenant không tự thành một quyết định nguyên tử nếu nằm trên các key/slot khác nhau. Kiểm tra user thành công rồi tenant thất bại còn đặt câu hỏi có hoàn lượt user không.

Đó là bài thiết kế mở rộng riêng. Không ghép nhiều limiter độc lập rồi tuyên bố chúng đã có một transaction toàn cục.

## 13. Lỗi thực hành thường gặp

| Biểu hiện | Điều cần kiểm tra |
| --- | --- |
| Tổng allowed vượt L | Có nhiều window ID hay thật sự vượt trong một window? |
| Counter cuối nhỏ nhưng nhiều request được nhận | Có dùng GET/SET làm mất cập nhật? |
| TTL luôn tăng lại gần W | Có gia hạn theo request thay vì mốc windowEnd? |
| Throughput cao nhưng nhiều timeout | Có đang bỏ lỗi khỏi mẫu hoặc gọi timeout là denied? |
| 32 worker không nhanh hơn 8 | Client/connection/network có trở thành giới hạn? |
| Hai instance mỗi bên đều “pass” | Đã ghép quyết định theo cùng key và window chưa? |
| Mọi request lỗi sau restart | Script cache/NOSCRIPT, cấu hình kết nối và trạng thái cần đối chiếu |
| Config mới gặp POLICY_MISMATCH | Các instance đang gọi cùng key bằng policy khác nhau? |
| Kết quả khác khi qua ranh giới | Hợp đồng fixed window và cách chia nhóm có nhất quán không? |

Không sửa invariant để làm benchmark pass. Trước tiên kiểm tra tập mẫu có đầy đủ, key có riêng và định nghĩa cửa sổ có đúng hay không.

## 14. Đầu ra cần nộp

Báo cáo lab cần có:

1. Hợp đồng quota, subject, cửa sổ, cách đếm và chính sách khi phụ thuộc lỗi.
2. Script và giải thích điểm quyết định nguyên tử.
3. Kết quả tuần tự, TTL, policy mismatch và input không hợp lệ.
4. Ma trận tải với phiên bản, topology và số connection.
5. Số requested/attempted/decision/error/allowed/denied.
6. Kết quả theo từng window ID và CSV của các run.
7. p50/p95/p99 cùng mô tả chính xác phạm vi latency.
8. Một phép đo nhiều process đã ghép mẫu toàn cục.
9. Giải thích burst ở ranh giới và các giới hạn khi mất trạng thái/failover.
10. Kết luận riêng về tính đúng và hiệu năng của cấu hình đã thử.

Tự trả lời:

- Vì sao counter <= L chưa đủ chứng minh rate limiter đúng?
- Tại sao tổng allowed của một lần chạy có thể là 2L mà không có vi phạm?
- Request bị từ chối có được tính vào counter của bài không?
- Vì sao timeout làm lần đo chưa đủ bằng chứng, dù số allowed quan sát thấp?
- Key hết hạn giữa hai request được xử lý thế nào?
- Một connection với nhiều worker khác nhiều connection ở điểm nào khi diễn giải throughput?
- Mô hình closed loop có thể che điều gì khi hệ thống chậm?
- Đổi policy version trong key có thể làm tăng quota tạm thời ra sao?

Một limiter đáng tin cần một hợp đồng có thể kiểm tra, một quyết định nguyên tử và một phép đo không bỏ qua lỗi hoặc ranh giới thời gian. Khi ba phần này khớp nhau, bạn mới có cơ sở đánh giá thuật toán có phù hợp với tải và chức năng đang bảo vệ hay không.
