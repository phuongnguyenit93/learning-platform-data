# Kiểm thử khôi phục từ RDB, AOF và bản sao lưu

## 1. Có file lưu bền chưa đồng nghĩa phục hồi được dịch vụ

Một thư mục chứa `dump.rdb` hoặc một tập AOF chứng minh Redis đã tạo ra một loại artifact nào đó. Nó chưa chứng minh artifact đủ mới, đầy đủ, không bị hỏng, có thể chuyển sang máy khác và được ứng dụng đọc đúng sau khi nạp.

Bài kiểm thử khôi phục cần trả lời ít nhất bốn câu hỏi:

1. Redis có nạp đúng bộ dữ liệu dự kiến không?
2. Những ghi nào được giữ, mất hoặc chưa xác định theo chính sách?
3. Mất bao lâu để ứng dụng dùng được dữ liệu, thay vì chỉ thấy process Redis chạy?
4. Quy trình có còn thực hiện được khi không dùng máy/volume nguồn không?

RDB, AOF và backup có vai trò khác nhau:

| Cơ chế | Vai trò chính trong bài |
| --- | --- |
| RDB | Biểu diễn dữ liệu tại một điểm chụp |
| AOF | Tái tạo trạng thái từ tập dữ liệu nền và các thay đổi được lưu theo định dạng tương ứng |
| Bản sao lưu | Một artifact/bộ artifact được giữ độc lập để có thể phục hồi sau mất/hỏng nguồn |
| Replication | Duy trì bản sao đang hoạt động theo giao thức replication, không tự là lịch sử backup |

Một lệnh xóa nhầm có thể được phản ánh vào AOF và replica. Vì vậy, “có persistence” và “có một bản trước khi xóa nhầm để khôi phục” là hai yêu cầu khác nhau.

## 2. Phân biệt ba bài thử thường bị gọi chung là restart

| Bài thử | Cách gây tình huống | Nó kiểm chứng điều gì? |
| --- | --- | --- |
| Shutdown sạch rồi bật lại | Redis có cơ hội thực hiện thủ tục dừng | Đường shutdown/startup và dữ liệu được chốt theo đường đó |
| Process crash rồi bật lại trên storage cũ | Dừng đột ngột process, giữ volume | Khả năng nạp dữ liệu đã lưu khi không có shutdown sạch |
| Restore từ backup sang nơi mới | Dùng artifact đã sao lưu, storage đích sạch | Khả năng phục hồi khi không phụ thuộc storage/process nguồn |

Không dùng một lần shutdown sạch để kết luận khả năng chịu crash. Redis có thể flush hoặc tạo snapshot ở đường dừng; nếu test vô tình cho nó thêm cơ hội ghi, kết quả không còn phản ánh lỗi đột ngột. Các lựa chọn dừng được mô tả tại [SHUTDOWN](https://redis.io/docs/latest/commands/shutdown/).

Cũng không gọi khởi động lại cùng container/volume là disaster recovery hoàn chỉnh. Máy nguồn còn nguyên không kiểm tra đường tải backup, quyền đọc, khóa giải mã, provisioning và dữ liệu đích độc lập.

## 3. RPO và RTO phải có cách đo cụ thể

**RPO** mô tả mức mất dữ liệu chấp nhận được. **RTO** mô tả khoảng thời gian khôi phục dịch vụ theo định nghĩa vận hành.

Với một workload đơn luồng có thứ tự, có thể ghi lại:

```text
last acknowledged write:   seq 120
last verified durable cut: seq 100
recovered complete prefix: seq 117
```

Các số đo khác nhau:

- Số ghi đã được xác nhận nhưng không có sau phục hồi: ở ví dụ là 3 nếu seq 118–120 thực sự thiếu.
- Checkpoint đã được kiểm chứng bền: seq 100, dùng làm mức tối thiểu theo bài thử.
- Khoảng thời gian từ sự cố tới ghi cuối cùng được phục hồi nhất quán: một cách biểu diễn RPO theo thời gian cho workload đó.

Không chỉ lấy ID lớn nhất còn tồn tại làm số liệu nếu có lỗ hổng trước nó. Phải kiểm tra tập ID/bản ghi và tính nhất quán của prefix hoặc của các transaction nghiệp vụ.

Với RTO:

```text
phát hiện sự cố
  → chọn đúng backup
  → cấp môi trường đích
  → tải/giải mã/kiểm tra artifact
  → Redis nạp dữ liệu
  → ứng dụng xác minh và chuyển phục vụ
```

Có thể đo riêng `load_duration` của Redis, nhưng không gọi nó là RTO toàn dịch vụ nếu các bước khác chưa được tính. Chốt điểm bắt đầu/kết thúc, đơn vị và workload trước khi chạy.

## 4. Dùng oracle ngoài Redis nguồn

**Oracle** là dữ liệu kỳ vọng độc lập để quyết định khôi phục đúng hay sai. Nếu sau crash chỉ hỏi Redis nguồn cũ để biết lẽ ra phải có gì, bài thử có thể đã mất cả thước đo lẫn dữ liệu.

Một manifest của bài thử có thể chứa:

```json
{
  "runId": "recovery-2026-11-29-a",
  "redisImage": "redis:7.4.12-alpine",
  "persistenceMode": "rdb-only",
  "checkpointSeq": 100,
  "acknowledgedSeq": 120,
  "expectedProfile": "Nguyễn An",
  "longLivedExpireAtMs": 1795971600000,
  "shortLivedExpireAtMs": 1795968005000,
  "artifactFiles": [
    {"path": "dump.rdb", "sha256": "<checksum của artifact>"}
  ]
}
```

Các timestamp và checksum trong khối là minh họa cần được harness ghi từ lần chạy thật. Manifest của bài thử nằm ngoài instance/volume có thể bị phá; không tự lưu oracle duy nhất vào cùng Redis rồi xóa volume đó.

Không ghi “đã ACK” trước khi thực sự nhận response. Lệnh đang bay lúc process chết có thể có kết quả chưa biết. Phân tách `acknowledged`, `notSent` và `unknown` giúp tránh kết luận sai về mất dữ liệu hoặc thực hiện lặp.

## 5. Dataset phải kiểm tra được nội dung, kiểu và vòng đời

Một fixture nhỏ nhưng đủ ý nghĩa:

```redis
SET recovery:run-id recovery-2026-11-29-a
SET recovery:profile:42 "Nguyễn An"
HSET recovery:order:731 status PAID amountMinor 125000 currency VND
SADD recovery:tags redis java
ZADD recovery:ranking 100 user-a 200 user-b
XADD recovery:events 1-0 type ORDER_CREATED orderId 731
XGROUP CREATE recovery:events workers 0
XREADGROUP GROUP workers consumer-a COUNT 1 STREAMS recovery:events >
SET recovery:deleted expected-to-be-deleted
DEL recovery:deleted
```

Các tên chỉ dùng trong môi trường thử nghiệm riêng. Stream ID `1-0` được chọn để có oracle xác định; nếu dùng ID tự sinh, lưu ID thật trong oracle.

Fixture còn cần những key sau theo timestamp do harness tính:

- Key không TTL, phải còn sau khôi phục đúng checkpoint.
- Key có deadline xa hơn thời gian test, phải giữ deadline hợp lệ.
- Key có deadline ngắn, chắc chắn đã qua trước lúc kiểm tra, phải thiếu.
- Một chuỗi key theo seq 1..N để đo cut được giữ.
- Một xóa đã xảy ra trước checkpoint để xác nhận không làm sống lại dữ liệu không mong muốn.

Với Streams, payload được phục hồi chưa đủ chứng minh trạng thái consumer group đúng. Có thể kiểm tra group, pending entry, consumer và hành vi recovery theo hợp đồng. Không tự ACK pending chỉ vì vừa restore; tác dụng nghiệp vụ ngoài Redis có thể đã xảy ra trước sự cố.

## 6. Tách fixture RDB-only và AOF-only

Các đoạn sau là cấu hình cho **instance thử nghiệm**, không phải yêu cầu thay cấu hình production.

RDB-only có checkpoint do test chủ động tạo:

```text
port 6379
dir /data
dbfilename dump.rdb
save ""
appendonly no
rdbchecksum yes
```

Tắt lịch save tự động trong fixture giúp bài thử không bị một snapshot ngoài dự kiến thay checkpoint đã chọn. Test vẫn gọi BGSAVE chủ động; không phải tắt hoàn toàn khả năng tạo RDB.

AOF-only để kiểm tra chính sách định kỳ:

```text
port 6379
dir /data
save ""
appendonly yes
appendfsync everysec
appenddirname appendonlydir
appendfilename appendonly.aof
aof-use-rdb-preamble yes
auto-aof-rewrite-percentage 0
no-appendfsync-on-rewrite no
aof-load-truncated yes
```

Tắt auto rewrite trong một fixture cơ bản giúp giữ thí nghiệm đơn giản; bài thử rewrite cần một fixture/kịch bản riêng. Ghi lại cả `aof-load-truncated` vì nó thay đổi cách xử lý đuôi AOF không hoàn chỉnh.

Với container, `/data` phải nằm trên storage có vòng đời phù hợp. Giữ volume khi thử crash/restart; tạo volume/thư mục sạch khác khi thử restore. Một container mới không mount artifact sẽ khởi động Redis rỗng, không phải chứng minh khôi phục thành công.

Tên/cách hiểu các tùy chọn cần khớp phiên bản; có thể đối chiếu [redis.conf của nhánh Redis 7.4](https://raw.githubusercontent.com/redis/redis/7.4/redis.conf).

## 7. Bài thử RDB: tạo checkpoint, ghi thêm rồi crash

Một kịch bản có thể tái lập:

| Bước | Hành động | Oracle |
| --- | --- | --- |
| 1 | Khởi động RDB-only trên storage sạch | Chưa có artifact cũ |
| 2 | Ghi fixture và seq 1..100; tạm dừng writer | Checkpoint kỳ vọng là 100 |
| 3 | Gọi BGSAVE và chờ lần save này thành công | Có artifact đã hoàn tất |
| 4 | Sao lưu artifact, checksum và manifest ra nơi độc lập | Backup cut là 100 |
| 5 | Ghi seq 101..120 và nhận ACK | Dữ liệu chỉ có trong RAM ở fixture này |
| 6 | Dừng process đột ngột, không shutdown sạch | Giữ storage nguồn |
| 7 | Bật lại từ RDB hoặc restore backup vào nơi mới | Seq 1..100 còn, 101..120 không thuộc cut |

BGSAVE trả việc lưu nền đã bắt đầu hoặc được xử lý theo điều kiện lệnh; response đó không có nghĩa file mới đã lưu xong. Xem [BGSAVE](https://redis.io/docs/latest/commands/bgsave/).

Dừng writer ở bước chụp tạo một cut rõ ràng để test cơ bản dễ xác định. Khi viết liên tục trong BGSAVE, snapshot phản ánh điểm chụp theo cơ chế của Redis, không tự là trạng thái tại thời điểm nhận thông báo hoàn tất. Bài thử đồng thời cần oracle có điểm cắt tương ứng.

Không dùng `docker stop` rồi coi đó là crash đột ngột; nó thường cho process cơ hội xử lý tín hiệu dừng. Một fault injector cho fixture có thể dùng dừng cưỡng bức process/container, chẳng hạn `docker kill --signal=KILL <container-thử-nghiệm>`. Lệnh này chỉ thuộc kịch bản trên tài nguyên do bài thử sở hữu, không chạy vào môi trường đang phục vụ.

## 8. Chờ BGSAVE đúng lần bằng điều kiện có deadline

Các field thường dùng gồm `rdb_bgsave_in_progress`, `rdb_last_bgsave_status` và `rdb_saves` trên phiên bản có cung cấp chúng. Chỉ thấy `in_progress=0` chưa đủ: một lần save mới chưa bắt đầu hoặc đã lỗi cũng có thể trả 0. Các field được mô tả trong [INFO persistence](https://redis.io/docs/latest/commands/info/).

Ví dụ helper Java 17 với Lettuce và Awaitility, trong fixture không có tác vụ save khác:

```java
import io.lettuce.core.api.sync.RedisCommands;
import java.time.Duration;
import java.util.HashMap;
import java.util.Map;

import static org.awaitility.Awaitility.await;

static Map<String, String> parseInfo(String text) {
    Map<String, String> fields = new HashMap<>();
    for (String line : text.split("\\r?\\n")) {
        int separator = line.indexOf(':');
        if (separator > 0 && !line.startsWith("#")) {
            fields.put(line.substring(0, separator), line.substring(separator + 1));
        }
    }
    return fields;
}

static void createVerifiedRdb(RedisCommands<String, String> redis) {
    Map<String, String> before = parseInfo(redis.info("persistence"));
    long previousSaves = Long.parseLong(before.get("rdb_saves"));
    redis.bgsave();

    await().pollInterval(Duration.ofMillis(100))
        .atMost(Duration.ofSeconds(30))
        .until(() -> {
            Map<String, String> now = parseInfo(redis.info("persistence"));
            return "0".equals(now.get("rdb_bgsave_in_progress"))
                && "ok".equals(now.get("rdb_last_bgsave_status"))
                && Long.parseLong(now.get("rdb_saves")) > previousSaves;
        });
}
```

Nếu server không có field của phiên bản fixture, test cần báo không tương thích thay vì mặc định field thiếu bằng trạng thái thành công. Nếu có save khác chạy cạnh tranh, bộ đếm tăng không tự xác định đúng lần BGSAVE mà test đang chờ; phải quản lý fixture hoặc thêm cơ chế liên kết bằng chứng.

`LASTSAVE` trả timestamp giây của lần save thành công cuối, có thể hữu ích cho quan sát nhưng không phải ID duy nhất cho từng lần snapshot. Hai lần hoàn tất trong cùng độ phân giải thời gian có thể khó phân biệt chỉ bằng một phép so sánh timestamp. Xem [LASTSAVE](https://redis.io/docs/latest/commands/lastsave/).

Sau điều kiện save, vẫn cần kiểm tra file dự kiến tồn tại, kích thước/checksum và cuối cùng là nạp artifact rồi xác minh dataset. Bộ đếm trạng thái không thay thế restore test.

## 9. RDB backup và restore độc lập

Quy trình cơ bản:

1. Xác nhận snapshot hoàn tất và file được công bố theo cấu hình `dir`/`dbfilename`.
2. Sao chép artifact đã hoàn tất ra kho backup của bài thử.
3. Tính checksum, ghi run ID/checkpoint/version và metadata cần thiết.
4. Tạo storage đích sạch, đặt RDB vào vị trí mà cấu hình restore sẽ nạp.
5. Khởi động Redis tương thích với `appendonly no` cho bài thử RDB-only.
6. Chờ hết loading, kết nối bằng client mới và kiểm tra oracle.

Redis ghi snapshot tạm rồi đổi sang tên hoàn chỉnh; RDB đã được tạo không bị sửa tại chỗ theo đường snapshot thông thường. Do đó artifact công bố có thể được sao chép khi server còn chạy, nhưng vẫn phải chọn đúng cut và kiểm tra kết quả sao chép. Cơ chế này được giải thích trong [Redis persistence và backup](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).

Không để một bộ AOF cũ tồn tại trong đích khiến server nạp từ nguồn khác với artifact RDB muốn thử. Đích sạch và cấu hình persistence rõ ràng tránh test PASS nhờ dữ liệu còn sót từ lần chạy trước.

Restore vào đích mới phải thành công ngay cả khi client không còn truy cập nguồn. Đây là cách bắt lỗi phụ thuộc một đường file hoặc volume chỉ tồn tại trên máy nguồn.

## 10. Bài thử AOF phải xét chính sách fsync

Ba chính sách có mục tiêu khác nhau:

| Chính sách | Điều test cần xem |
| --- | --- |
| `always` | Đường ghi có fsync theo chính sách trước phản hồi tương ứng |
| `everysec` | Có cửa sổ ghi chưa được fsync; đo phần được giữ và checkpoint đã xác nhận |
| `no` | Phụ thuộc việc hệ điều hành/storage đưa buffer xuống thiết bị |

Không hứa một SLA mất dữ liệu tuyệt đối chỉ từ tên `everysec`. Kết quả phụ thuộc cả lỗi được tạo, cấu hình rewrite/fsync, hệ điều hành và storage. Đặc biệt, **giết process Redis không xóa page cache của hệ điều hành**. Một bài SIGKILL có thể giữ toàn bộ ghi mới dù chúng chưa được bảo đảm tồn tại qua mất nguồn máy.

Vì vậy:

- Không yêu cầu test everysec bắt buộc phải mất một giây dữ liệu để PASS.
- Không thấy mất dữ liệu qua nhiều lần SIGKILL chưa chứng minh an toàn trước power loss.
- Test mất máy/VM/storage là một nhóm thực nghiệm khác, cần hạ tầng phù hợp.
- Báo cáo loại lỗi và mức bảo đảm thực sự được kiểm tra.

Có thể đọc cách tổ chức và xử lý AOF theo phiên bản trong [mã nguồn AOF Redis 7.4](https://raw.githubusercontent.com/redis/redis/7.4/src/aof.c).

### 10.1. Tạo một durable cut có thể xác minh

Với Redis 7.2 trở lên và AOF được bật, `WAITAOF` có thể chờ các ghi trước đó trên **cùng connection** được fsync theo yêu cầu:

```redis
SET recovery:seq:000100 value-100
WAITAOF 1 0 5000
```

Ví dụ yêu cầu xác nhận local, không yêu cầu replica. Cần kiểm tra response có đạt số lượng yêu cầu; timeout không được coi là checkpoint thành công. Nếu harness mở một redis-cli connection mới cho WAITAOF sau khi writer dùng connection khác, không tự gán semantics “mọi ghi của writer đó đã bền” cho lần gọi mới.

`WAITAOF` không có ở mọi phiên bản và không tạo giao dịch nguyên tử xuyên hệ thống hay bảo đảm chống mọi lỗi storage. Nó cung cấp một bằng chứng cụ thể để đặt checkpoint cho bài thử. Xem [WAITAOF](https://redis.io/docs/latest/commands/waitaof/).

### 10.2. Oracle cho bài everysec

Một kịch bản:

```text
Ghi seq 1..100 → xác minh durable cut 100
Ghi seq 101..120 → ghi nhận response ACK/unknown thật
Gây crash đã định nghĩa → khởi động lại
```

PASS khi dữ liệu trước cut được bảo vệ theo giả định fixture, dataset phục hồi nhất quán và phần sau cut được báo cáo đúng. Các seq 101..120 có thể được giữ; không coi việc còn nhiều hơn checkpoint là lỗi. Nếu một seq sớm thiếu nhưng seq muộn vẫn có, phải điều tra lỗ hổng hoặc oracle, không chỉ ghi “mất một vài bản ghi cuối”.

## 11. Redis 7 trở lên: AOF là một bộ nhiều file

Định dạng AOF nhiều phần có thể gồm:

```text
appendonlydir/
  appendonly.aof.manifest
  appendonly.aof.<n>.base.rdb       hoặc base ở định dạng tương ứng
  appendonly.aof.<m>.incr.aof
  ... các phần incremental còn được manifest tham chiếu
```

Tên/chỉ số cụ thể lấy từ artifact thật, không hardcode giả định luôn có đúng một base và một incremental. Manifest mô tả các phần cần nạp và thứ tự. Base có thể có phần mở rộng `.rdb` do RDB preamble dù đây là một bộ AOF.

Chỉ sao chép một file tên `appendonly.aof` theo hướng dẫn cũ có thể không đủ. Test cần kiểm tra toàn bộ tập tham chiếu và không trộn manifest của một generation với base/incremental của generation khác.

Một backup AOF đơn giản có thể làm khi nguồn đã dừng sạch/quiesce theo quy trình, sao chép cả bộ hoàn chỉnh rồi restore vào storage sạch. Đây kiểm tra khả năng restore bộ backup; không dùng đường dừng sạch đó để thay thế bài thử crash/fsync.

Với backup online trên phiên bản chưa có cơ chế snapshot artifact riêng, phải phối hợp việc rewrite và sao chép theo hướng dẫn đúng phiên bản. Bài thực hành có thể tắt auto rewrite, chờ rewrite hiện tại kết thúc, ngăn manual rewrite trong cửa sổ sao chép và khôi phục chính sách sau khi xong. Chỉ quan sát một lần `aof_rewrite_in_progress=0` rồi để tác vụ khác có thể bắt đầu rewrite ngay không tạo được ranh giới an toàn.

## 12. Test rewrite: đừng để backup trộn các thế hệ file

Rewrite giảm/đổi biểu diễn AOF để tái tạo trạng thái, không phải xóa khả năng persistence. Với workload có ghi trong lúc rewrite, cần test:

1. Có một cut nền biết trước và writer tiếp tục tạo các bản ghi theo seq.
2. Bắt đầu rewrite có kiểm soát.
3. Theo dõi tiến trình/kết quả rewrite bằng INFO và log theo version.
4. Tạo lỗi tại điểm đã chọn: trước khi bộ mới được công bố hoặc sau khi công bố.
5. Restart bằng bộ artifact Redis giữ hợp lệ, kiểm tra cut và các ghi đã xác nhận.
6. Chạy riêng bài backup để xác nhận quy trình không sao chép lẫn file giữa hai generation.

Không assertion số file hoặc số byte sau rewrite luôn nhỏ hơn một ngưỡng cố định mà không xét dataset. Mục tiêu chính là khả năng nạp và trạng thái, không chỉ file giảm kích thước.

Các bài âm tính có ích gồm thiếu incremental được manifest tham chiếu, manifest hỏng, base sai checksum hoặc bản sao bị cắt. Bài thử nên phát hiện rõ và từ chối công bố backup hợp lệ, không tự lặng lẽ khởi động một Redis rỗng rồi báo service đã lên.

## 13. Kiểm tra artifact bằng utility và bằng ứng dụng

Có hai lớp kiểm tra bổ sung cho nhau:

| Lớp | Ví dụ | Điều chưa thay thế được |
| --- | --- | --- |
| Cấu trúc artifact | Checksum và `redis-check-rdb`/`redis-check-aof` theo phiên bản | Không biết đủ dữ liệu nghiệp vụ hay không |
| Load server | Redis nạp thành công, không còn loading | Không biết đã nạp đúng checkpoint/namespace |
| Oracle dữ liệu | Đúng value, kiểu, TTL, seq và trạng thái nghiệp vụ | Không tự chứng minh RTO trên dataset production |
| Đường đọc ứng dụng | Client/serializer/schema thật đọc đúng | Không tự kiểm tra mọi failure mode storage |

Ví dụ utility offline cho một RDB đã sao chép vào vùng kiểm tra:

```text
redis-check-rdb /restore-work/dump.rdb
```

Với AOF nhiều phần, dùng công cụ cùng thế hệ và đầu vào manifest/bộ file theo cách utility hỗ trợ. Không truyền một incremental bất kỳ rồi coi PASS của nó là PASS cho cả backup. Mã utility có thể đối chiếu tại [redis-check-rdb](https://raw.githubusercontent.com/redis/redis/7.4/src/redis-check-rdb.c) và [redis-check-aof](https://raw.githubusercontent.com/redis/redis/7.4/src/redis-check-aof.c).

Giữ artifact gốc bất biến. Nếu bài thử cần sửa/cắt đuôi để đánh giá phương án cứu dữ liệu, làm trên bản làm việc, ghi rõ byte/record bị loại và so oracle sau sửa. Một thao tác `--fix` có thể đánh đổi dữ liệu; kết quả “utility đã sửa được” không tự bằng “không mất dữ liệu”.

## 14. Đuôi AOF bị cắt và dữ liệu hỏng giữa file khác nhau

Khi process chết hoặc ghi thất bại, đuôi AOF có thể chưa hoàn chỉnh. Hành vi load phụ thuộc định dạng, vị trí hỏng và chính sách như `aof-load-truncated`.

Hai bài thử cần tách:

- **Đuôi bị cắt:** tạo bản sao artifact thử nghiệm, cắt ở ranh giới có kiểm soát; xác nhận server/tool xử lý theo policy và phần dữ liệu bị mất được báo cáo.
- **Hỏng giữa lịch sử:** làm sai một vùng đã có; không giả định Redis có thể bỏ qua rồi tiếp tục như chưa có gì xảy ra.

Kiểm tra log/cảnh báo, exit code, mức dữ liệu phục hồi và việc hệ thống có ngăn artifact lỗi được gắn nhãn backup tốt hay không. Không chỉ kiểm tra port mở.

Nếu policy cho phép load một tail bị cắt, bài test có thể PASS về “khôi phục phần nhất quán theo policy” nhưng vẫn phải báo lượng dữ liệu mất. Hai tiêu chí không được gộp vào một từ “OK”.

## 15. TTL tiếp tục trôi trong thời gian offline

Một key có TTL còn 10 phút khi backup không mặc định có thêm 10 phút kể từ lúc restore. Redis lưu mốc hết hạn theo cơ chế thời gian tương ứng; thời gian offline vẫn được tính. Khi restore sau deadline, key có thể hợp lệ là không còn.

Bài thử nên lưu deadline kỳ vọng, không chỉ lưu “TTL ban đầu 600 giây”. Ví dụ:

```text
deadline của key = 12:10
backup lúc       = 12:00
restore xong     = 12:06
TTL dự kiến còn khoảng 4 phút, có dung sai cho thao tác/đồng hồ
```

Nếu restore xong lúc 12:12, mong key còn thêm 10 phút là một assertion sai. Đặc tính thời gian hết hạn được mô tả trong [EXPIRE](https://redis.io/docs/latest/commands/expire/).

Các kiểm tra cần tách:

- Key không TTL vẫn không bị cấp TTL ngoài ý muốn.
- Key dài hạn giữ deadline theo dung sai hợp lý.
- Key đã quá hạn không được làm sống lại bằng một lần SET cấp TTL mới ngoài hợp đồng.
- Lệch đồng hồ giữa nguồn, đích và harness được đo/giới hạn trong fixture.

Nếu ứng dụng cần phục hồi session, presence, lock hoặc idempotency record, không chỉ kiểm tra key còn tồn tại. Deadline và bằng chứng bên ngoài có thể đã hết ý nghĩa: một lock phục hồi từ backup không chứng minh worker cũ còn sở hữu hợp lệ, còn thiếu một dấu chống lặp có thể khiến message được thực hiện lại.

## 16. Verifier Java kiểm tra nội dung sau restore

Một đoạn kiểm tra lõi dùng Lettuce/JUnit, chạy bằng connection **mới tới đích restore**:

```java
import io.lettuce.core.api.sync.RedisCommands;
import java.util.Map;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;

static void verifyCoreDataset(
        RedisCommands<String, String> restored,
        String expectedRunId) {
    assertEquals(expectedRunId, restored.get("recovery:run-id"));
    assertEquals("Nguyễn An", restored.get("recovery:profile:42"));
    assertEquals("string", restored.type("recovery:profile:42"));

    assertEquals(Map.of(
        "status", "PAID",
        "amountMinor", "125000",
        "currency", "VND"
    ), restored.hgetall("recovery:order:731"));
    assertEquals(Set.of("redis", "java"), restored.smembers("recovery:tags"));
    assertEquals(Double.valueOf(200),
        restored.zscore("recovery:ranking", "user-b"));
    assertNull(restored.get("recovery:deleted"));
    assertEquals(1L, restored.xlen("recovery:events").longValue());
}
```

Đây mới là verifier của phần lõi không TTL. Cần thêm seq, Streams group/PEL, deadline và các bất biến ứng dụng theo manifest; không coi sáu assertion này là đủ cho mọi loại backup.

Với chuỗi seq được ghi tuần tự trên một connection, có thể tìm prefix đầy đủ:

```java
static int completePrefix(
        RedisCommands<String, String> restored, int lastAcknowledged) {
    int prefix = 0;
    boolean gapSeen = false;
    for (int seq = 1; seq <= lastAcknowledged; seq++) {
        String key = "recovery:seq:" + String.format("%06d", seq);
        String value = restored.get(key);
        if (value == null) {
            gapSeen = true;
        } else {
            assertEquals("value-" + seq, value);
            assertFalse(gapSeen, "Recovered a later seq after a missing earlier seq");
            prefix = seq;
        }
    }
    return prefix;
}
```

Helper này giả định mỗi seq được ghi một lần, không có xóa/TTL/ghi đồng thời khác trên các key đó. Nếu workload có nhiều luồng hoặc transaction phức tạp, cần oracle tập operation/lịch sử thích hợp thay vì áp một prefix đơn giản.

Đọc bằng từng key phù hợp fixture nhỏ để rõ kết quả. Với dataset lớn, verifier có thể batch/scan và checksum chuẩn hóa theo giới hạn tải, đồng thời giữ khả năng phát hiện sai từng kiểu dữ liệu.

## 17. Khôi phục dịch vụ, không chỉ dữ liệu lõi

Sau khi Redis đã load, kiểm tra qua đường ứng dụng:

- Codec/serializer đọc được dữ liệu theo schema đang triển khai.
- Chỉ mục và liên kết giữa key đáp ứng bất biến cần thiết.
- Script cache được nạp lại khi cần; không giả định EVALSHA luôn có sẵn sau restart.
- Pending message có đường phục hồi đúng, không tạo tác dụng phụ trùng.
- Cache có thể rebuild có giới hạn nếu một số dữ liệu không còn.
- Client bắt đúng endpoint/role mới; không tiếp tục dùng kết nối nguồn cũ.

Một RDB/AOF hợp lệ về cấu trúc có thể chứa dữ liệu mà ứng dụng mới không hiểu. Bài tương thích nên restore bằng version Redis được hỗ trợ và đọc bằng đúng phiên bản ứng dụng/schema cần sử dụng. Nâng Redis mới rồi nạp file vào Redis cũ không có bảo đảm tương thích ngược tự động.

Nếu có module, cấu hình, certificates, ACL hoặc secret để lấy backup, cần kiểm tra đường cấp chúng trong môi trường restore. File dữ liệu không thay thế toàn bộ cấu hình triển khai.

## 18. Những kịch bản dễ tạo PASS giả

| Cách thử | Vì sao có thể sai? |
| --- | --- |
| Chỉ thấy PONG | Redis rỗng cũng có thể PONG |
| Chỉ đếm key | Sai value/kiểu/namespace vẫn có cùng số key |
| Restore vào volume cũ | Dữ liệu có thể đến từ lần chạy trước |
| Có RDB và AOF nhưng không biết nguồn được nạp | Đang kiểm tra artifact khác mục tiêu |
| Shutdown sạch cho bài crash | Đã cho cơ hội ghi thêm |
| Checkpoint chỉ dựa vào sleep | Save/fsync có thể chưa xong hoặc test bị dư thời gian ngẫu nhiên |
| Mất dữ liệu nhưng oracle nằm cùng nguồn | Không còn cơ sở phát hiện phần mất |
| Sao AOF trong lúc rewrite không phối hợp | Có thể thiếu/trộn thế hệ file |
| Không thấy mất ghi qua SIGKILL | Chưa kiểm tra power loss/storage loss |
| Utility PASS rồi bỏ qua ứng dụng | Chưa kiểm tra schema, TTL và bất biến nghiệp vụ |

Với Cluster, backup từng node không tự tạo một snapshot toàn cụm ở cùng một thời điểm nghiệp vụ. Cần xác định yêu cầu cut theo shard, metadata/topology và cách xử lý quan hệ xuyên shard. Bài standalone không đủ để kết luận khả năng restore toàn Cluster.

Các phiên bản Redis mới có thể có cơ chế backup riêng; ví dụ họ lệnh BACKUP xuất hiện ở những phiên bản cao hơn fixture 7.4 của bài. Chỉ dùng khi server hỗ trợ và kiểm tra quy trình seal/copy/restore tương ứng, không đưa lệnh mới vào runbook 7.4 rồi suy nó hoạt động.

## 19. Ma trận lỗi và báo cáo kết quả

Một ma trận nên có ít nhất:

| Nhóm | Kịch bản |
| --- | --- |
| Checkpoint | Save thành công; save lỗi; artifact cũ không được nhận nhầm là backup mới |
| Crash | Trước/sau cut RDB; trước/sau fsync cut AOF |
| Rewrite | Trước/sau công bố bộ mới; writer còn ghi |
| Artifact | Thiếu file, checksum sai, tail cắt, manifest không khớp |
| Storage | Quyền sai, không đủ chỗ, đường mount không đúng trong fixture |
| Restore | Đích sạch, nguồn không truy cập được, tải từ kho backup |
| TTL/schema | Key hết hạn đúng; serializer/version ứng dụng đọc đúng |
| Dịch vụ | Thời gian sẵn sàng, client nối lại, recovery message/idempotency |

Một báo cáo minh họa:

```text
RUN_ID: ...
REDIS_IMAGE / APP_VERSION: ...
CONFIG_FINGERPRINT: ...
FAILURE_MODEL: process-SIGKILL / restore-to-fresh-target / ...
ARTIFACTS + CHECKSUMS: ...
CHECKPOINT_SEQ: ...
ACKNOWLEDGED_SEQ: ...
UNKNOWN_OPERATIONS: ...
RECOVERED_COMPLETE_PREFIX: ...
DATA_VALIDATION: PASS/FAIL, lỗi cụ thể
TTL_VALIDATION: PASS/FAIL, deadline và dung sai
RECOVERY_DURATION: phát hiện/tải/load/xác minh/tổng
ACCEPTANCE: PASS/FAIL theo RPO/RTO đã định nghĩa
LIMITS: những loại lỗi/topology chưa được kiểm tra
```

Không chỉ lưu log “backup thành công”. Giữ bằng chứng restore gần nhất và thời điểm nó chạy; một backup mới tạo hôm nay nhưng chưa từng thử nạp có độ tin cậy khác với một bộ đã được xác minh theo quy trình.

## 20. Bài thực hành và câu hỏi tự kiểm tra

Thực hiện lần lượt trong một môi trường thử nghiệm sở hữu riêng:

1. Tạo fixture RDB-only, checkpoint seq 100, ghi thêm rồi crash; kiểm tra cut sau load.
2. Sao RDB vào kho độc lập và restore sang storage sạch, không dùng volume nguồn.
3. Chạy fixture AOF everysec với durable cut được xác nhận, báo phần sau cut thay vì bắt buộc mất dữ liệu.
4. Thêm bài rewrite và backup nhiều file, xác minh manifest/tập file.
5. Tạo bản sao artifact hỏng để kiểm tra quy trình phát hiện và báo lỗi.
6. Thêm key TTL ngắn/dài và verifier theo deadline.
7. Đo toàn bộ đường restore của một dataset lớn hơn, tách RTO tổng khỏi load time.

Các câu hỏi cần trả lời:

1. Vì sao shutdown sạch không thay thế bài thử process crash?
2. PONG và số lượng key chưa chứng minh những điều gì?
3. BGSAVE trả về có nghĩa file đã lưu xong chưa?
4. Vì sao SIGKILL giữ được mọi ghi chưa chứng minh an toàn trước mất nguồn máy?
5. Trong AOF nhiều phần, manifest và các file được tham chiếu cần được giữ như thế nào?
6. Key có TTL còn 10 phút lúc backup có còn 10 phút kể từ restore không?
7. `redis-check-aof --fix` thành công có đồng nghĩa không mất dữ liệu không?
8. Khi restore message/idempotency record từ một cut cũ, vì sao phải kiểm tra tác dụng nghiệp vụ ngoài Redis?

Một kế hoạch khôi phục có thể tin cậy cần được thực hiện thành công từ artifact độc lập, trên một đích sạch, với oracle và tiêu chí RPO/RTO rõ ràng. RDB và AOF cung cấp cơ chế lưu dữ liệu; bài kiểm thử phải chứng minh cơ chế và quy trình vận hành đó thực sự phục hồi đúng phần dữ liệu, deadline và trách nhiệm mà ứng dụng đã cam kết.