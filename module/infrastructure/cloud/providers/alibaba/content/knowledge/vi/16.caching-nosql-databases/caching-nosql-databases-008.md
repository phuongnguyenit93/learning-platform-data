# Tablestore và thiết kế partition key cho dữ liệu truy cập lớn

## 1. Bài toán: một bảng hàng tỷ bản ghi vẫn có thể bị nghẽn tại một khóa

Một hệ thống thương mại điện tử trên **Alibaba Cloud** lưu lịch sử sự kiện đơn hàng, hoạt động người dùng và dữ liệu cảm biến từ các kho vận. Dữ liệu tăng nhanh; chỉ riêng luồng cập nhật đơn có thể lên tới hàng chục nghìn thao tác mỗi giây trong một đợt khuyến mãi. Đội phát triển muốn dùng **Tablestore** (còn gọi Table Store/OTS) để lưu trữ dữ liệu có khóa rõ ràng, đọc nhanh từng hàng hoặc theo dải khóa, mà không phải tự vận hành cluster NoSQL.

Một thiết kế sơ sài là lưu bảng theo khóa `(timestamp, orderId)`. Vì timestamp liên tục tăng, dữ liệu mới được ghi vào vùng khóa cuối. **Toàn bảng có thể rất lớn nhưng chỉ một vùng partition đang nhận tải nóng**; server tự split không nhất thiết giải quyết hiện tượng khi mọi write đều đổ về phần cuối dải khóa. Một lỗi khác là `(tenantId, eventTime, eventId)`: hầu hết tenant ít tải nhưng một tenant cực lớn có thể làm nóng **một giá trị partition key** không thể chia nhỏ hơn theo partition key đó.

Bài này hướng dẫn giải quyết bằng **thiết kế khóa trước khi tạo bảng**, mô hình truy vấn, phân phối hash/bucket có tính toán, secondary indexes, capacity units, truy cập phân trang và phương án kiểm thử dữ liệu lớn.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, RAM/VPC/ECS/OSS và database tới container/serverless, tích hợp sự kiện, giám sát, bảo mật, mở rộng và kiểm soát chi phí. Nội dung thuộc chương **Cache và cơ sở dữ liệu NoSQL**: phân biệt dịch vụ lưu trữ truy cập theo khóa với cache, và thiết kế NoSQL để chịu tải không đồng đều.

### Mục tiêu

1. Mô tả **Tablestore Wide Column model**, primary key, partition key, attribute columns và phân vùng theo *khoảng giá trị khóa*.
2. Hiểu vì sao **cùng một partition key value không thể tách nhỏ** dù có rất nhiều hàng; phân biệt key-level hot spot với partition-level hot spot.
3. Chọn khóa từ **access patterns**: `GetRow`, `GetRange`, truy vấn index và yêu cầu sắp xếp.
4. Đánh giá các lựa chọn `UserId`, `DeviceId`, `OrderId`, `Timestamp`, `Status`, tenant ID, hash-prefix/salt, time bucket.
5. Thiết kế **high-cardinality, deterministic sharding** và fan-out/merge theo thời gian, có nhận diện tradeoff.
6. Phân biệt **local/global secondary index**, search index, read consistency và chi phí cập nhật index.
7. Tính **read/write Capacity Units (CU)**, reserved/on-demand throughput và rủi ro throttle trên hot key.
8. Dùng **Tablestore Java SDK** để tạo bảng, ghi/đọc một hàng, đọc dải khóa với continuation token.
9. Xử lý burst, batch partial failure, backoff, dữ liệu trùng và thay đổi schema/partition key.
10. Thiết kế test plan, security, monitoring, billing và runbook cho dữ liệu lớn.

**Phạm vi:** tập trung **Wide Column model** của Tablestore, không nhầm với **Time Series model**, **Search Index** hay Redis/Tair. Các số liệu throughput và kịch bản chi phí là ví dụ tính toán, không phải kết quả benchmark hoặc quota được bảo đảm cho một instance thực tế.

## 2. Tablestore là gì và có phù hợp với bài toán này?

**Alibaba Cloud Tablestore** là dịch vụ lưu trữ bảng NoSQL được quản lý, có các kiểu dữ liệu và khả năng truy cập phù hợp cho log nghiệp vụ, lịch sử hoạt động, IoT, hồ sơ thiết bị, dữ liệu đơn hàng và truy xuất khóa ở quy mô lớn. Ở **Wide Column model**, một hàng được nhận diện bởi **primary key gồm 1 đến 4 cột**; ngoài các cột khóa, thuộc tính có thể linh hoạt theo hàng, không cần khai báo tất cả như schema cố định của RDS.

| Dịch vụ | Nhu cầu phù hợp | Điều không nên nhầm |
| --- | --- | --- |
| **Tablestore Wide Column** | Lưu trữ bền vững, `GetRow`/range scan, dữ liệu rất nhiều hàng, keys đã thiết kế | Không có SQL join/transaction đa partition như RDS |
| **Tablestore Time Series model** | Chuỗi thời gian với mô hình và API chuyên biệt | Không phải mặc định mọi bảng telemetry là Wide Column |
| **Tablestore Search Index** | Nhiều điều kiện lọc/tìm kiếm/aggregation | Là chỉ mục bổ sung, có độ trễ, storage/compute phí |
| **ApsaraDB RDS** | Giao dịch quan hệ, join, constraints mạnh, nhiều loại query | Không scale NoSQL partition theo cùng cơ chế |
| **Tair / Redis** | Cache nóng, counters, TTL nhanh, session/rate limit | Cache thường không phải nơi giữ toàn bộ lịch sử bền vững |
| **OSS** | Object/file lớn, archive, ảnh/video | Không được thiết kế để đọc/ghi từng row với composite key |

**Ví dụ:** lưu metadata sự kiện và chỉ số trạng thái vào Tablestore; file JSON nguồn hay ảnh gốc lưu OSS; RDS quản lý đơn hàng có transaction tài chính; Tair lưu leaderboard/cache. Không vì mục tiêu “NoSQL” mà chuyển bảng thanh toán cần multi-row ACID sang Wide Column một cách máy móc.

## 3. Ba cấu trúc phải hiểu: primary key, partition key, partition

Một bảng Wide Column có khóa ví dụ:

~~~text
Tên bảng: device_events

Primary key columns theo đúng thứ tự:
  1. device_id     STRING   ← partition key
  2. event_ts_ms   INTEGER  ← clustering/range key
  3. event_id      STRING   ← tie-breaker để unique

Attribute columns (linh hoạt):
  temperature_c    DOUBLE
  status           STRING
  payload_uri      STRING
~~~

**Cột primary key đầu tiên luôn là partition key** trong Wide Column, không phải một thuộc tính có thể chọn riêng. Tablestore sắp xếp hàng theo thứ tự composite primary key; nếu cùng `device_id`, các hàng tiếp tục sắp theo `event_ts_ms`, rồi `event_id` tăng dần.

| Thuật ngữ | Ý nghĩa thực tế |
| --- | --- |
| **Primary key** | Tổ hợp 1–4 cột, xác định duy nhất hàng. Cần cung cấp đầy đủ khi `GetRow` |
| **Partition key** | **Cột đầu tiên** của primary key, dùng chia dữ liệu thành các khoảng partition |
| **Range/sort columns** | Các cột primary key tiếp theo, xác định thứ tự hàng trong cùng prefix |
| **Partition** | Một khoảng liên tục của giá trị partition key, được Tablestore tự chia/ghép |
| **Partition key value** | Một giá trị cụ thể như `device-17`; các hàng cùng giá trị đó nằm trên **cùng một partition** |
| **Attribute columns** | Giá trị ngoài primary key; không định tuyến đến partition khi ghi theo primary key |

### 3.1. Partition không đồng nghĩa một partition key value

~~~mermaid
flowchart TB
    W["Rows với deviceId, eventTs, eventId"] --> PART{"So giá trị partition key đầu tiên"}
    PART --> A["Partition P1: device-000 ... device-099"]
    PART --> B["Partition P2: device-100 ... device-499"]
    PART --> C["Partition P3: device-500 ... device-999"]
    B --> D["device-217: nhiều rows khác eventTs"]
    B --> E["device-218: nhiều rows khác eventTs"]
~~~

Đường phân vùng và khoảng giá trị **chỉ minh họa**, Tablestore quyết định cách chia thực tế. Một partition có thể chứa nhiều partition key values; **mọi hàng có cùng giá trị partition key phải cùng partition**, nên khi riêng một giá trị như `device-217` cực nóng, split range thông thường không thể chia riêng dữ liệu cùng giá trị đó sang nhiều partition.

### 3.2. Partition tự split không sửa mọi hot spot

Tablestore tự động split/merge để phân bố lưu trữ và tải khi dữ liệu đủ lớn. Nhưng:

- **Hot key:** một giá trị partition key duy nhất nhận phần lớn load → cần chia **logic key** bằng bucket/hash nếu access pattern cho phép.
- **Hot range:** nhiều giá trị partition key tăng liên tục (`timestamp`, `order_number`) ở cuối dải → dùng hash prefix/dãy khóa phân tán.
- **Hot tenant:** ít khách hàng nhưng có một tenant lớn → `tenant_id` làm partition key đơn độc có thể dồn toàn bộ tenant lên một partition.
- **Cold partition:** dải dữ liệu cũ ít query, trong khi nhiều request chạm dữ liệu mới → reserved throughput phân phối không đều theo tải.

Tài liệu Alibaba Cloud khuyến nghị **giữ dữ liệu dưới một giá trị partition key khoảng dưới 10 GB** để tránh oversized/hot key. Đây là **khuyến nghị thiết kế, không phải giới hạn kích thước cứng**. Dù chưa tới 10 GB, một partition key có 20.000 write/giây vẫn có thể thành điểm nóng.

## 4. Ràng buộc schema quan trọng phải quyết định ngay

| Thuộc tính | Giới hạn/ý nghĩa | Tác động thiết kế |
| --- | --- | --- |
| Số primary key columns | **1–4 cột** | Composite key dài hơn cần gộp thông tin vào một cột |
| Partition key | Cột primary key **đầu tiên** | Phải chọn trước khi tạo bảng |
| Primary key data types | `STRING`, `INTEGER` (signed 64-bit), `BINARY` | Không dùng `DOUBLE` hay timestamp schema type trực tiếp làm PK |
| Primary key value | Không được để thiếu các cột khóa | `GetRow` cần đủ khóa trong đúng thứ tự/kiểu |
| Auto-increment PK | Có thể dùng cho **cột PK không phải partition key** | Không dùng một giá trị auto-increment làm partition key |
| Attribute columns | Linh hoạt theo hàng, có versions/TTL | Không giống RDS schema cố định |
| Predefined columns | Định nghĩa kiểu để dùng trong secondary/search indexes | Cần chọn trước hoặc bổ sung theo điều kiện |
| Row order | **Ascending** theo primary key composite | Có thể thiết kế đảo timestamp để đọc mới nhất |
| Primary key schema/order | **Không sửa trực tiếp sau tạo bảng** | Thay đổi partition key thường cần **bảng mới và migration** |

Ví dụ sai: một bảng chứa `PRIMARY KEY (timestamp_ms, device_id)` rồi đổi thứ tự thành `(device_id, timestamp_ms)` chỉ bằng update metadata. **Không thể**; phải tạo bảng mới với schema đúng, backfill, đồng bộ delta và cutover client.

### 4.1. `orderId` đơn lẻ khác `tenantId + orderId`

~~~text
Thiết kế A: [order_id]                    (partition key: order_id)
Thiết kế B: [tenant_id, order_id]         (partition key: tenant_id)
Thiết kế C: [order_bucket, tenant_id, order_id]
                                                (partition key: order_bucket)
~~~

- **A**: `GetRow` theo `orderId` tự nhiên, nhưng ID tăng đều có thể tạo *tail hotspot*.
- **B**: thuận cho truy xuất theo tenant và range trong tenant; nhưng **tenant nóng không chia nhỏ được** bằng Tablestore auto split.
- **C**: phân tán giao dịch một tenant theo bucket; đọc một order cần tính bucket từ ID, còn lấy *toàn bộ tenant* cần fan-out nhiều bucket hoặc index/view khác.

Không có đáp án đúng mọi trường hợp; **mẫu truy vấn và phân bố lưu lượng** mới quyết định.

## 5. Bắt đầu thiết kế từ access patterns, không từ danh sách cột

Với ứng dụng thương mại điện tử và IoT, nên thu thập:

| Truy vấn | Kết quả cần | Tần suất minh họa | Yêu cầu |
| --- | --- | --- | --- |
| Q1: Xem chi tiết sự kiện theo eventId | 1 row | Cao | Tìm khóa hoàn chỉnh hoặc lookup index |
| Q2: Lấy 100 sự kiện mới nhất của một thiết bị | Range theo `deviceId + time` | Rất cao | Đọc cùng prefix, reverse/timestamp mapping |
| Q3: Ghi 30.000 device events/s | PutRow/batch write | Cao | Phân tán keys, retry, capacity CU |
| Q4: Lấy lịch sử của tenant cực lớn trong một giờ | Range hoặc index | Trung bình | Không dồn một tenant vào hot partition |
| Q5: Tra đơn theo trạng thái `PAID`/`FAILED` | Nhiều hàng | Trung bình | Secondary/Search index, **không dùng status làm partition key chính** |
| Q6: Tổng hợp doanh số/đếm sự kiện toàn vùng | Aggregation | Định kỳ | Search Index/analytics pipeline, không quét toàn table liên tục |
| Q7: Xóa data thô sau retention | TTL/archival | Hàng ngày | TTL, backup, index compatibility và compliance |

**Nguyên tắc:** tần suất truy cập cao **và** không chấp nhận fan-out lớn thì nên có key/index/denormalized view phục vụ thẳng pattern đó. Không thiết kế chỉ cho ghi nhanh rồi bắt mọi màn hình dashboard quét toàn bảng.

### 5.1. Bảng quyết định cho partition key

| Ứng viên | Cardinality | Phân phối tải | Điểm yếu |
| --- | --- | --- | --- |
| `userId` | Thường cao | Tốt khi số người dùng đông, phân bố tương đối đều | Một influencer/account có traffic quá lớn vẫn nóng |
| `deviceId` | Cao nếu nhiều thiết bị | Tốt cho truy vấn lịch sử từng thiết bị | Một gateway/thiết bị cực nóng vẫn có thể nóng |
| `tenantId` | Có thể thấp và lệch | Tốt cho multi-tenant nhỏ/vừa nếu tenant tương đối đồng đều | Một tenant doanh nghiệp lớn tạo hot value |
| `status`/`gender` | Rất thấp | Kém | Nhiều rows chung vài giá trị |
| `timestamp` | Cao nhưng tuần tự | **Rất kém** khi mọi write là thời điểm mới nhất | Tail hotspot |
| `orderId` tăng liên tục | Cao nhưng tuần tự | Có nguy cơ tail hotspot | Hash prefix giúp phân tán nhưng mất contiguous scan |
| `hash(orderId)` | Cao, phân tán | Tốt cho point lookup nếu deterministic | Global chronological scans khó hơn |
| `bucket + tenant + time` | Bucket phân tán có kiểm soát | Tốt nếu chọn đủ buckets và tải phân đều | Query tenant cần fan-out nhiều buckets |

**Độ phân biệt cao không tự đảm bảo phân phối tốt** nếu giá trị vẫn **tăng tuần tự** hoặc traffic dồn vào một nhóm giá trị liền kề. Cần đánh giá **phân bố thứ tự khóa** và **phân bố requests**, không chỉ đếm distinct values.

## 6. Quy luật sắp xếp khóa: prefix và range query

Tablestore Wide Column sắp thứ tự hàng **theo thứ tự primary key**. Với `[device_id, event_ts_ms, event_id]`, giả sử:

~~~text
device-017 | 1735500000000 | e001
device-017 | 1735500001000 | e002
device-017 | 1735500002000 | e003
device-018 | 1735500000000 | e004
~~~

Những query có giá trị `device-017` và dải `event_ts_ms` cụ thể đọc liên tục theo prefix; trái lại, query lấy tất cả rows tại thời điểm `1735500001000` của **mọi** thiết bị không khớp prefix đầu và có thể cần nhiều range scans hoặc index.

### 6.1. Lấy 100 events mới nhất

Hai cách:

1. Giữ `event_ts_ms` tăng dần, dùng **`GetRange` reverse** theo giới hạn đầu/cuối và `limit` (SDK hỗ trợ FORWARD/BACKWARD).
2. Dùng **reverse timestamp** làm một phần khóa, ví dụ `Long.MAX_VALUE - eventTsMs`, rồi range theo thứ tự tăng dần. Phải nhất quán cách mã hóa thời gian và tránh overflow/giá trị sai.

Với request cần `eventId` để unique, để `event_id` sau timestamp. Hai event có cùng millisecond vẫn có khóa khác nhau. Nếu `eventId` không unique theo `deviceId`, hãy xác định thuật toán unique/ULID thật; dùng timestamp đơn lẻ dễ overwrite dữ liệu khi hai event đến cùng thời điểm.

### 6.2. GetRange không phải SQL “WHERE tùy ý”

`GetRange` đọc theo **khoảng primary key**, còn filter theo attribute không thay thế một secondary/search index cho truy vấn không tương ứng với khóa. Nếu backend phải đọc 1 triệu rows rồi lọc còn 100, **CU/latency có thể tính theo lượng dữ liệu đã quét**, không chỉ số rows trả về. Chọn prefix/index để giảm dữ liệu quét.

## 7. Bốn kiểu hot spot cần phân biệt

~~~mermaid
flowchart TB
    W["30.000 writes/giây"] --> X{"Khóa phân bố ra sao?"}
    X --> TS["Partition key = timestamp tăng đều"]
    X --> LOW["Partition key = status: 4 giá trị"]
    X --> TEN["Partition key = tenantId: 1 tenant siêu nóng"]
    X --> HASH["Partition key = distributed id/hash"]
    TS --> HOT["Tail hotspot"]
    LOW --> HOT2["Low cardinality hotspot"]
    TEN --> HOT3["Single-value hotspot"]
    HASH --> GOOD["Có thể phân tải khi range splitting"]
    GOOD -. "Cần đo vì skew vẫn có thể xảy ra" .-> HOT3
~~~

| Tình huống | Vì sao split chưa đủ | Hướng thiết kế |
| --- | --- | --- |
| Timestamp tăng đều | Writes đổ về cuối dải khóa | Đưa `deviceId/userId` lên trước hoặc hash-prefix |
| Chỉ 4 statuses | Có 4 values, không tạo đủ nguồn phân tán | Không dùng status làm partition key chính |
| Một tenant có 80% traffic | Toàn bộ rows cùng `tenantId` không được split giữa các partitions | Tách `tenantId` theo `N` buckets theo event/order |
| Một device tạo 5.000 writes/s | `deviceId` riêng đó là một hot value | Salt dựa trên eventId/time nếu cần, fan-out lúc đọc |
| Nhiều hash buckets nhưng batch ghi theo một bucket | Client import vẫn dồn vào một nhóm | Interleave/parallelize writes across buckets |

**Một hot partition không nhất thiết là do table thiếu tổng dung lượng.** RDS tăng CPU instance là một câu chuyện; Tablestore cần ưu tiên kiểm thiết kế partition key/access distribution và per-key bottleneck trước khi tăng reserved throughput.

## 8. Kỹ thuật 1: chọn natural key phân tán và giữ range locality

Với hàng triệu thiết bị có lưu lượng tương đối đồng đều, khóa:

~~~text
PK = (device_id, event_ts_ms, event_id)
~~~

thường tốt cho:

- Ghi telemetry từ nhiều `device_id` độc lập.
- Lấy lịch sử của một thiết bị trong một thời gian.
- Truy vấn 100 sự kiện mới nhất của một thiết bị (range reverse).
- Local transaction trong phạm vi dữ liệu chung partition key nếu bật và API hỗ trợ.

**Nhược điểm:** một `device_id` siêu nóng hoặc có hơn mức dung lượng khuyến nghị (khoảng 10 GB dữ liệu cùng giá trị) sẽ tạo bottleneck riêng. Khi đó chuyển sang kỹ thuật có bucket hoặc chia kỳ lưu trữ theo ngày/tháng, với chi phí fan-out/query rõ ràng.

### 8.1. Device + ngày làm khóa thứ nhất

Nếu lịch sử của một thiết bị tăng không ngừng, có thể ghép:

~~~text
device_day_key = deviceId + "|" + yyyyMMdd
PK = (device_day_key, event_ts_ms, event_id)
~~~

Thiết kế này giới hạn dữ liệu của một device trong mỗi giá trị partition key theo ngày, làm lưu trữ/TTL đơn giản hơn. **Nhưng** nếu một thiết bị nhận cực nhiều writes trong **ngày hiện tại**, cùng `device_day_key` vẫn nóng. Khi đó cần thêm bucket/hash từ eventId hoặc chia giờ tùy workload.

## 9. Kỹ thuật 2: hash prefix cho khóa tuần tự

Giả sử `orderId` tăng `000001`, `000002`, `000003`, ... và cần point lookup. Dùng một **deterministic hash** của `orderId` làm tiền tố:

~~~text
orderId      hash bucket (ví dụ giả định)    partition key
000001       11                              11#000001
000002       03                              03#000002
000003       14                              14#000003
000004       06                              06#000004
~~~

Không cần lưu một mapping bên ngoài để đọc lại một order: `hash(orderId) % N` luôn cho cùng bucket nếu thuật toán/encoding/version cố định.

### 9.1. Một hàm bucket ổn định bằng Java

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public final class OtsShardKey {
    private OtsShardKey() {}

    public static String forOrder(String orderId) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(orderId.getBytes(StandardCharsets.UTF_8));
            int firstByte = digest[0] & 0xFF;
            int bucket = firstByte % 16; // Ví dụ 16 buckets: 00..15
            return String.format("%02d#%s", bucket, orderId);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
~~~

**Lưu ý:** Java `String.hashCode()` cũng deterministic theo String, nhưng cách chia bucket, encoding và thay đổi số buckets cần được thiết kế ổn định. Đây là thuật toán *sharding*, **không** phải hash để bảo vệ mật khẩu.

### 9.2. Chọn N buckets sao cho đúng

**Không tự khẳng định 16 buckets sẽ tạo chính xác 16 physical partitions**: Tablestore phân vùng theo dải khóa và có thể ban đầu chỉ có **một partition**. Hash prefix tạo khả năng có nhiều khoảng khóa để Tablestore split/pre-split; không tự tạo hạ tầng phân vùng độc lập. Cần đo và nếu nhập dữ liệu lớn, phối hợp **pre-splitting theo hỗ trợ**.

Tăng N từ 16 lên 64 sau khi đã ghi dữ liệu sẽ **đổi bucket của nhiều orderId**, làm point lookup cũ sai nếu không version key hoặc migrate. Hãy lưu `shard_version` trong metadata/lookup hay sử dụng **hash prefix có không gian ổn định** từ đầu và chỉ mở rộng theo kế hoạch.

## 10. Kỹ thuật 3: salting một tenant/device quá nóng

Nếu ứng dụng cần truy xuất danh sách sự kiện theo tenant nhưng một tenant chiếm phần lớn tải, dùng:

~~~text
PK = (tenant_bucket, event_ts_ms, event_id)
tenant_bucket = tenantId + "#" + (stableHash(eventId) % 32)
~~~

Với tenant `t-big`, 32 bucket có thể phân bố event writes **theo eventId**. Các rows cùng `tenant_bucket` còn được sắp thứ tự theo timestamp. Cách này giải quyết **hot single tenant value**, khác việc `hash(tenantId)%32` vì hash tenantId vẫn chỉ ra **một bucket cho tenant đó**.

### 10.1. Đổi lại khả năng đọc

Để lấy **20 events mới nhất của `t-big`**, có thể phải:

1. Đọc 20 rows mới nhất từ **mỗi** trong 32 bucket (32 `GetRange` queries).
2. Merge 32 danh sách đã sắp theo `event_ts_ms` ở application.
3. Chọn 20 kết quả toàn cục, dùng tie-break `event_id` để thứ tự quyết định.
4. Giữ cursor **riêng từng bucket** để phân trang tiếp.

**Đánh đổi:** writes có thể phân tán tốt, nhưng reads có **fan-out, phí CU, latency và merge logic**. Nếu đọc tenant timeline cực thường xuyên, cân nhắc lưu thêm **materialized view**, **secondary/search index** hoặc thay access pattern, không tự động salt tất cả dữ liệu.

### 10.2. Random salt khi nào được?

Thêm số random vào partition key giúp phân bố writes khi **không cần point lookup bằng khóa logic**, ví dụ logs append-only. Nếu muốn `GetRow` theo eventId, bạn phải lưu mapping `(eventId → salt)` hoặc làm fan-out. **Salt ngẫu nhiên không thể được suy ra từ eventId sau khi ghi**; deterministic hash tốt hơn cho point lookup.

## 11. Kỹ thuật 4: time bucketing và hot/cold separation

Dữ liệu hoạt động thường nhạy theo thời gian: 24 giờ gần nhất được truy cập liên tục, trong khi lịch sử 2 năm chỉ được đọc khi kiểm toán.

~~~text
Raw recent events:
  table: events_hot
  PK: (device_bucket, event_ts_ms, event_id)
  TTL: ví dụ retention 30 ngày, theo điều kiện index và version

Historical events:
  table: events_archive
  PK: (device_month, event_ts_ms, event_id)
  TTL: theo compliance, có thể -1

Raw payload:
  OSS path: oss://.../date/device/event.json
~~~

**Đây là thiết kế phân lớp, không phải tính năng tự động từ GetRange.** Cần luồng export/stream/ETL, kiểm count/checksum, cơ chế replay và thời điểm xóa để tránh mất dữ liệu. Với lịch sử chỉ phục vụ analytics, OSS/MaxCompute có thể phù hợp hơn giữ toàn bộ rows nóng.

### 11.1. Partition key theo ngày không tự chữa hot current day

`(yyyyMMdd, eventId)` đặt **ngày** làm partition key có cardinality rất thấp khi hàng triệu events hôm nay dùng cùng giá trị. Tốt hơn với workload cần ghi phân tán:

~~~text
PK = (bucket_day, timestamp_ms, event_id)
bucket_day = yyyyMMdd + "#" + hash(event_id) % 64
~~~

Nhưng đọc toàn bộ hôm nay đòi hỏi 64 range scans; trước khi chọn, cân nhắc độ thường xuyên của global timeline. Nếu phần lớn truy vấn theo thiết bị, `(device_id, timestamp)` có thể đơn giản và rẻ hơn nhiều.

### 11.2. TTL và versioning

Tablestore có **TTL** theo thời gian lưu trữ data versions và **maxVersions** cho attribute values. TTL không phải job xóa tức thì đúng giây. Với **secondary indexes**, tài liệu quy định base table `maxVersions=1`; TTL là **`-1` (không hết hạn)**, hoặc nếu TTL khác `-1` thì **Allow Updates = No** theo điều kiện index. Search Index cũng có yêu cầu riêng về TTL/updates.

Trước khi bật TTL cho dữ liệu có thể cập nhật, xác minh index compatibility, backup, compliance và behavior SDK. Không chọn retention chỉ vì giảm phí nếu nghiệp vụ cần tra soát lâu hơn.

## 12. Secondary index khi primary key không phục vụ query

Primary key tối ưu `GetRow` và range theo prefix. Với dashboard cần `status='FAILED' AND tenantId='t01'`, nếu `status` chỉ là attribute, range scan có thể tốn nhiều read CU. **Secondary Index** xây thêm một bảng chỉ mục với key khác.

~~~mermaid
flowchart LR
    MAIN["Base table: PK=(bucket,eventTs,eventId)"] --> IDX1["Local index: same partition key"]
    MAIN --> IDX2["Global index: partition key có thể khác"]
    MAIN --> SEARCH["Search index: nhiều filter, full-text, aggregation"]
    IDX1 --> CONS1["Đồng bộ, strong consistency"]
    IDX2 --> CONS2["Bất đồng bộ, eventual consistency"]
    SEARCH --> CONS3["Index refresh delay và phí"]
~~~

| Loại | Partition key của index | Đồng bộ | Phù hợp |
| --- | --- | --- | --- |
| **Local Secondary Index (LSI)** | **Phải giống cột partition key đầu tiên** của base table | **Đồng bộ**, đọc nhất quán mạnh theo tài liệu | Thêm sort/query dimension bên trong cùng namespace |
| **Global Secondary Index (GSI)** | Có thể lấy một cột primary key hoặc predefined column khác | **Bất đồng bộ**, eventual consistency | Tìm theo thuộc tính khác base key |
| **Search Index** | Không dùng như composite PK thông thường | Đồng bộ chỉ mục theo cơ chế riêng, có độ trễ | Multi-condition, text, geo, aggregation |

Với LSI, vì đầu key phải giữ partition key, nó **không sửa hot tenant** ở base table. Với GSI, **cột đầu index** cũng cần chống hotspot: chọn `status` chỉ bốn giá trị có thể làm **hot index** dù base table phân tán.

### 12.1. GSI cho tra cứu theo event ID

~~~text
events base PK:
  tenant_bucket, event_ts_ms, event_id

GSI PK:
  event_id, tenant_bucket, event_ts_ms
~~~

GSI có thể phục vụ query `event_id` mà không biết bucket/ts; sau đó có thể đọc full row từ base table nếu index không cover đủ thuộc tính. Nhưng GSI cập nhật **asynchronously**, nên query ngay sau PutRow có thể chưa thấy event vừa ghi. Với nghiệp vụ yêu cầu read-after-write ngay, nên dựa vào primary-key path hoặc cơ chế consistency phù hợp.

### 12.2. Filter không tự làm scan rẻ

Một filter `status='FAILED'` chạy sau primary key scan không thay một index. Range query vẫn tiêu thụ read CUs theo dữ liệu phải quét, với chi tiết tính theo API. Nếu query ngoài primary key xảy ra thường xuyên, tạo GSI/Search Index hoặc materialized view.

### 12.3. Không tạo index cho mọi field

Index làm tăng chi phí storage, update và truy vấn index; có thể tăng write amplification và phức tạp schema evolution. Chỉ tạo theo access patterns thật, theo dõi lag, storage, write latency và CU trước/sau.

## 13. Local transaction, secondary index và tính nhất quán

Tablestore Wide Column hỗ trợ **local transactions** với các rows có **cùng partition key**, khi bảng được bật local transaction và SDK/API đáp ứng điều kiện. Nó không thay RDS transaction đa partition.

| Tình huống | Hướng đi |
| --- | --- |
| Cập nhật hai rows cùng `device_id=device-17` | Có thể dùng local transaction sau khi bật và xác minh scope |
| Di chuyển dữ liệu từ tenant-A sang tenant-B | Không kỳ vọng ACID qua nhiều partition keys; saga/idempotency/outbox |
| Payment và inventory nhiều đơn vị | RDS transaction/thiết kế workflow bảo đảm invariant |
| Event bus giao lặp một eventId | Conditional write trên deterministic row key |

**Nếu salt tenant thành nhiều buckets**, events cùng tenant nhưng khác bucket **không còn cùng partition key**; local transaction không bao phủ chúng. Đây là đánh đổi giữa throughput và phạm vi atomicity.

### 13.1. BatchWriteRow không phải transaction

Java SDK `batchWriteRow` xử lý từng row operation **độc lập**; một hàng thất bại không tự rollback hàng khác. Xem `response.isAllSucceed()` và `getFailedRows()`, retry đúng rows lỗi với idempotency. Để atomic update nhiều rows trong cùng key namespace, dùng local transaction nếu phù hợp.

## 14. Capacity Units (CU) và sizing

Tablestore đo read/write throughput bằng **Capacity Units (CUs)**:

- **1 read CU** tương ứng tổng read data tối đa khoảng **4 KB**; lớn hơn được làm tròn theo đơn vị 4 KB.
- **1 write CU** tương ứng write row với primary-key + attribute data tối đa khoảng **4 KB**.
- Cách tính `GetRow`, `GetRange`, `BatchGetRow`, conditional writes có khác biệt; ví dụ một range với tổng scanned data 3,3 KB có thể tiêu thụ 1 read CU theo tài liệu API.
- **CU không tương đương QPS**: một request đọc nhiều rows có thể tốn nhiều CUs; row 7 KB tốn khoảng 2 write CUs.

### 14.1. Ví dụ 30.000 writes/s

Giả định **30.000 events/s**, mỗi row **2 KB** cả key + attributes, tức 1 write CU/row:

\[
30{,}000 \times 1 = 30{,}000 \text{ write CU/s}.
\]

Nếu row trung bình tăng **7 KB**, cần 2 write CUs/row:

\[
30{,}000 \times 2 = 60{,}000 \text{ write CU/s}.
\]

Đây là **ước lượng**, chưa tính index writes, conditional read CUs, retries, duplicated events, variance và per-key/partition restrictions. Tổng reserved CUs của bảng cao **không chữa được** một hot key.

### 14.2. Reserved vs on-demand

| Mode | Ý nghĩa | Đánh đổi |
| --- | --- | --- |
| **Reserved read/write** | Bảo đảm CUs/s của bảng trong **high-performance instance** theo điều kiện | Có phí khi idle; cần sizing |
| **On-demand/metered** | Actual vượt reserved hoặc không đặt reserved | Linh hoạt nhưng đơn giá CU cao hơn theo tài liệu |
| **Capacity instance** | Mode lưu trữ/hiệu năng theo cấu hình riêng | Không hỗ trợ reserved throughput theo tài liệu |
| **High-performance instance** | Read/write tải cao, cấu hình reserved CUs | Tính storage/index/quotas |

Bảng mới có thể bắt đầu với **một partition**; khi tách ra nhiều partitions, reserved CUs được phân bố giữa chúng. Do vậy tăng reserved throughput mà không xử lý skew/hash key chưa chắc nâng khả năng xử lý tại một hot key.

### 14.3. Trường hợp single key quá nóng

Tài liệu Tablestore nêu một partition key tiêu thụ **trên 10.000 CU/s** có thể gặp `OTSCapacityUnitExhausted` do on-demand capacity không ước lượng/dự trữ được cho một khóa. **Đừng coi 10.000 là hạn cố định cho cả bảng hoặc cam kết cấp đủ cho mỗi key**; còn instance mode, partition load và reserved CUs.

## 15. Pre-splitting trước bulk import

Tablestore tự chia partitions khi bảng tăng trưởng, nhưng table **mới** có thể chưa đủ partitions cho nhập dữ liệu lớn bất ngờ. Tài liệu khuyến nghị:

1. Thiết kế partition key phân tán **trước**.
2. Interleave data theo nhiều nhóm key, không ghi toàn bộ theo thứ tự tăng dần.
3. Chia import thành các workers có rate limits, retries/backoff và kiểm partial failures.
4. Với nhu cầu **pre-splitting**, kiểm CreateTable/API và phối hợp Tablestore support theo điều kiện sản phẩm, không giả định số partition tự xuất hiện.
5. Đo CUs, error code, p95/p99, số partition/split points và chi phí.

**Pre-splitting không chia nhỏ một `tenantId=t-big` thành nhiều partitions** khi đó chỉ là một giá trị partition key.

## 16. Java SDK: tạo bảng Wide Column với composite key

Đây là mẫu **Tablestore Java SDK** dành cho instance sandbox. Khởi tạo `SyncClient` bằng endpoint/instance và **credentials từ RAM role + STS** hoặc identity được tổ chức phê duyệt; **không** hardcode AccessKey. Tên SDK classes theo tài liệu Tablestore SDK for Java 2026:

~~~java
import com.alicloud.openservices.tablestore.SyncClient;
import com.alicloud.openservices.tablestore.model.*;

public final class OtsSchemaDemo {
    public static void createEventsTable(SyncClient client) {
        TableMeta meta = new TableMeta("device_events_lab");
        meta.addPrimaryKeyColumn(
                new PrimaryKeySchema("device_id", PrimaryKeyType.STRING));
        meta.addPrimaryKeyColumn(
                new PrimaryKeySchema("event_ts_ms", PrimaryKeyType.INTEGER));
        meta.addPrimaryKeyColumn(
                new PrimaryKeySchema("event_id", PrimaryKeyType.STRING));

        TableOptions options = new TableOptions();
        options.setTimeToLive(-1);   // Không hết hạn trong lab.
        options.setMaxVersions(1);  // Giữ một version mỗi attribute.

        CreateTableRequest req = new CreateTableRequest(meta, options);
        client.createTable(req);
        // Đợi table READY trước khi ghi: OTSTableNotReady có thể xuất hiện.
    }
}
~~~

**Điều kiện trước khi chạy thật:** đã cài SDK Java có version tương thích, endpoint đúng Region, bảng chưa tồn tại và role được phép `CreateTable`. Đoạn code chỉ tạo bảng nếu gọi method; đọc bài không tạo resource. Bảng có chi phí lưu trữ/throughput theo billing.

### 16.1. Thứ tự schema là bất biến

Với `device_events_lab`, cột đầu `device_id` là partition key; hai cột sau là sort keys. Không thể tạo bảng xong đổi thành `(event_ts_ms, device_id, event_id)` bằng `UpdateTable`. Nếu muốn query theo thứ tự khác, thêm index hoặc tạo bảng mới và migration.

### 16.2. MaxVersions và index

Nếu sẽ tạo secondary index, base table cần `maxVersions=1`, TTL theo điều kiện index và predefined columns được khai báo cho các trường cần index. Tránh nhầm thời gian version của attribute với `event_ts_ms` trong primary key: chúng là **hai khái niệm khác nhau**.

## 17. Java SDK: PutRow và GetRow theo đầy đủ khóa

~~~java
import com.alicloud.openservices.tablestore.SyncClient;
import com.alicloud.openservices.tablestore.model.*;

public final class OtsRowDemo {
    private static final String TABLE = "device_events_lab";

    public static PrimaryKey eventKey(String device, long tsMs, String id) {
        PrimaryKeyBuilder b = PrimaryKeyBuilder.createPrimaryKeyBuilder();
        b.addPrimaryKeyColumn("device_id", PrimaryKeyValue.fromString(device));
        b.addPrimaryKeyColumn("event_ts_ms", PrimaryKeyValue.fromLong(tsMs));
        b.addPrimaryKeyColumn("event_id", PrimaryKeyValue.fromString(id));
        return b.build();
    }

    public static void write(SyncClient client) {
        PrimaryKey pk = eventKey("device-017", 1735500000000L, "e001");
        RowPutChange change = new RowPutChange(TABLE, pk);
        change.addColumn("status", ColumnValue.fromString("ok"));
        change.addColumn("temperature_c", ColumnValue.fromDouble(24.5));
        client.putRow(new PutRowRequest(change));
    }

    public static Row read(SyncClient client) {
        PrimaryKey pk = eventKey("device-017", 1735500000000L, "e001");
        SingleRowQueryCriteria q = new SingleRowQueryCriteria(TABLE, pk);
        q.setMaxVersions(1);
        return client.getRow(new GetRowRequest(q)).getRow();
    }
}
~~~

**GetRow cần đủ ba giá trị** primary key theo thứ tự và kiểu. Nếu caller chỉ biết `event_id`, phải dùng index/lookup table hoặc schema khác. Với `PutRow`, cùng một composite key có thể cập nhật/ghi đè attribute versions; nếu event bus giao lại event, dùng **conditional writes và idempotency**, không chỉ đặt tên method là `put`.

### 17.1. Không đưa PII vào primary key

`device-017`, `e001` và timestamp là dữ liệu giả. Trong hệ thống thật, dùng pseudonymous ID phù hợp, định nghĩa epoch milliseconds/timezone, kiểm tra uniqueness và schema version. Khóa xuất hiện trong logs/traces có thể lộ thông tin nếu nhúng email, số điện thoại hoặc số định danh.

## 18. Java SDK: GetRange và nextStartPrimaryKey

Theo tài liệu Java SDK, một `GetRange` trả **tối đa 5.000 rows hoặc 4 MB**, điều kiện nào đến trước thì dừng. Vì thế phải lấy `nextStartPrimaryKey` để phân trang.

~~~java
import com.alicloud.openservices.tablestore.SyncClient;
import com.alicloud.openservices.tablestore.model.*;

public final class OtsRangeDemo {
    public static void readDeviceRange(SyncClient client) {
        RangeRowQueryCriteria q = new RangeRowQueryCriteria("device_events_lab");

        PrimaryKeyBuilder start = PrimaryKeyBuilder.createPrimaryKeyBuilder();
        start.addPrimaryKeyColumn("device_id",
                PrimaryKeyValue.fromString("device-017"));
        start.addPrimaryKeyColumn("event_ts_ms",
                PrimaryKeyValue.fromLong(1735500000000L));
        start.addPrimaryKeyColumn("event_id", PrimaryKeyValue.INF_MIN);

        PrimaryKeyBuilder end = PrimaryKeyBuilder.createPrimaryKeyBuilder();
        end.addPrimaryKeyColumn("device_id",
                PrimaryKeyValue.fromString("device-017"));
        end.addPrimaryKeyColumn("event_ts_ms",
                PrimaryKeyValue.fromLong(1735600000000L));
        end.addPrimaryKeyColumn("event_id", PrimaryKeyValue.INF_MIN);

        q.setInclusiveStartPrimaryKey(start.build());
        q.setExclusiveEndPrimaryKey(end.build());
        q.setMaxVersions(1);
        q.setLimit(100); // 100 rows/page, không phải toàn bộ range.

        int pages = 0;
        while (pages < 10) { // Giới hạn lab để tránh scan vô hạn.
            GetRangeResponse response = client.getRange(new GetRangeRequest(q));
            for (Row row : response.getRows()) {
                System.out.println(row.getPrimaryKey());
            }
            PrimaryKey next = response.getNextStartPrimaryKey();
            if (next == null) break;
            q.setInclusiveStartPrimaryKey(next);
            pages++;
        }
    }
}
~~~

Đây là **range forward** từ `event_ts_ms >= startTs` tới `event_ts_ms` trước endTs, cùng `device_id`, đủ ba cột PK. `event_id = INF_MIN` là ranh giới âm vô cực cho cột thứ ba, **không** phải một giá trị dữ liệu cần ghi. `limit=100` giới hạn mỗi page; số rows thực có thể ít hơn.

**Lấy mới nhất:** `criteria.setDirection(Direction.BACKWARD)` nhưng khi scan đảo chiều, **startPrimaryKey phải lớn hơn endPrimaryKey**. Không chỉ đổi Direction mà giữ start/end forward. Nếu muốn quét nhiều device IDs, thiết kế ranh giới và phân trang phải phù hợp composite order.

### 18.1. Phân trang fan-out 32 buckets

Với tenant sharded thành 32 buckets, phải có **cursor riêng cho từng bucket**, query các bucket, merge theo `(timestamp,eventId)` và ghi lại cursor trong continuation token của API. Với dữ liệu mới đến giữa hai page, cần định nghĩa **snapshot cutoff và xử lý trùng**, vì không có `GetRange` đơn lẻ tạo snapshot toàn cục cho 32 buckets.

## 19. BatchWriteRow, partial failure và idempotency

`BatchWriteRow` giảm overhead khi ghi nhiều rows, nhưng **không là transaction**:

~~~text
Batch request gồm 4 writes:
  row A: SUCCESS
  row B: SUCCESS
  row C: FAILED (temporary/throttle)
  row D: SUCCESS

Đánh giá:
  response.isAllSucceed()
  response.getFailedRows()

Chỉ retry C khi thích hợp, không tự rollback A/B/D.
~~~

Đặt **bounded concurrency**, batch sizes hợp lý, exponential backoff có jitter và retry budget. Event cần có **deterministic key**, condition kiểm row tồn tại nếu là immutable event, và business idempotency để tránh ghi đè khi client mất response rồi retry.

| Error code | Bước xử lý | Có retry ngay? |
| --- | --- | --- |
| `OTSTableNotReady` | Chờ table load sau create | Retry có delay |
| `OTSPartitionUnavailable`, `OTSServerBusy`, `OTSTimeout` | Transient, kiểm server status | Retry giới hạn/backoff |
| `OTSCapacityUnitExhausted` | Kiểm hot key, reserved/on-demand, giảm tải | **Không** giữ nguyên tốc độ retry |
| `OTSFlowControl` | Rate limit, xem traffic pattern/quota | Không flood; cân nhắc support |
| `OTSConditionCheckFail` | Điều kiện ghi không thỏa | Không nếu business conflict |
| `OTSParameterInvalid` | Sai schema/type/boundary/syntax | Không, sửa request |
| `OTSRowOperationConflict` | Concurrent write cùng row | Retry có điều kiện sau version check |

**Đối với batch**, luôn kiểm từng row status; một response API không ném exception vẫn có thể chứa partial failed rows.

### 19.1. Dữ liệu event giao lại

Nếu `PutRow` đã commit nhưng client timeout trước khi nhận response, retry cùng deterministic key có thể ghi vào **cùng row**, thay vì tạo duplicate row. Tuy nhiên nếu code tự sinh UUID mới mỗi lần retry thì tạo ra nhiều rows. Conditional write kiểu “row must not exist” giúp bảo vệ immutable event; condition failure khi retry cần kiểm sự kiện cũ có đúng payload không.

## 20. Bulk import lớn: phân bố khóa trước khi tăng concurrency

Giả sử cần nhập 500 triệu events đang sắp theo timestamp tăng dần:

~~~text
Cách nhập kém:
  worker-1 ghi 00:00 → 01:00
  worker-2 ghi 01:00 → 02:00
  ...
  Mỗi worker có lúc dồn vào hot range.

Cách phân tán hơn:
  chia theo hash(deviceId/eventId) hoặc buckets
  workers interleave nhiều buckets
  max outstanding requests, rate limits, retry/jitter
  đo CU/s, p95, errors theo tiến trình.
~~~

Đừng coi concurrency càng cao càng tốt; nếu một partition nóng, tăng threads chỉ làm throttling, retry amplification và chi phí tăng. Tách **attempted QPS** khỏi **successful QPS**. Với import lớn, cân nhắc **TableStoreWriter hoặc Java asynchronous SDK** và trao đổi pre-splitting với hỗ trợ sản phẩm.

### 20.1. Tính toán checkpoint cho backfill

Mỗi worker cần lưu checkpoint có thể khôi phục: `(source partition, source offset, schema version, last successful key, batch ID)`. Sau crash, replay từ checkpoint phải **idempotent**. Nếu source là Kafka/EventBridge/MNS, không ack/delete message trước khi dữ liệu đã ghi và trạng thái checkpoint bảo đảm logic *at least once*.

## 21. Bảo mật: VPC, RAM, encryption và dữ liệu nhạy cảm

Tablestore không thay thế các lớp kiểm soát truy cập Alibaba Cloud khác. Nên dùng:

| Lớp | Quyết định | Thực hành |
| --- | --- | --- |
| **Region/instance** | Đặt dữ liệu ở vùng phù hợp yêu cầu dữ liệu | Chọn Region cùng ACK/ECS/FC nếu cần latency thấp |
| **Endpoint/network** | Endpoint **VPC** khi client trong VPC; HTTPS/TLS | Không chọn public endpoint chỉ vì tiện debug |
| **RAM roles/STS** | App identity ngắn hạn, Action/Resource scope nhỏ | Không hardcode root AccessKey trong SDK |
| **Table permissions** | App đọc/ghi đúng bảng/operations | Tách reader/writer/admin |
| **SSE/KMS** | Encryption at rest theo khả năng bảng/instance | Kiểm lựa chọn SSE lúc tạo; có cấu hình không đổi sau tạo |
| **Transport security** | HTTPS endpoint và TLS verification | Không disable TLS verification |
| **Application authorization** | Tenant isolation, chặn IDOR | RAM account-level policy không tự xác thực tenantId trong user request |
| **Audit/logging** | Trace request IDs, CloudMonitor/SLS/ActionTrail theo hỗ trợ | Mask PII/secret/row keys nhạy cảm |
| **Backups/retention** | TTL, export OSS, restore test | TTL không đồng nghĩa backup |

### 21.1. Vì sao tenant ID trong khóa không đủ cô lập tenant?

Nếu API nhận `tenant_id` trực tiếp từ HTTP query và dùng để đọc Tablestore mà không kiểm authorization, user-A có thể thử đọc dữ liệu tenant-B. Cột partition key giúp **định tuyến data**, không xác nhận người gọi. Backend phải lấy tenant identity từ session/JWT đã verify, ràng buộc với resource policy và audit.

### 21.2. RAM policy trong ứng dụng

Tài liệu Tablestore RAM nêu system policies như `AliyunOTSFullAccess`, `AliyunOTSReadOnlyAccess` và custom policies. Với worker xử lý event chỉ cần `PutRow/BatchWriteRow` trên bảng đích, không cấp FullAccess toàn instance. Permission model thực tế cần đọc tên `Action`/`Resource` từ tài liệu, tránh tự bịa policy ARN trong bài.

### 21.3. Khóa có dữ liệu nhạy cảm

Không dùng email/phone/identity number trực tiếp làm partition key nếu không cần. Hash/opaque ID chỉ giảm rủi ro lộ key thô; nó **không tự cung cấp encryption**. Phải có secret management, access control, retention và audit đối với payload.

## 22. Quan sát: làm sao nhận ra hotspot trước khi khách báo chậm?

Một hệ thống Tablestore cần giám sát **tầng app, table, index và partition/key distribution**. Nếu console/CloudMonitor chỉ có metric cấp bảng, phải dùng thêm **application-side sampled key bucket metrics** không chứa PII để nhận biết skew.

| Tầng | Metric/câu hỏi | Khi thấy bất thường |
| --- | --- | --- |
| Client SDK | P95/P99 request latency, retries, timeouts | Kiểm retry storm, network, hot key |
| Successful vs attempted QPS | Số request thành công và số lần thử | Attempted tăng nhưng successful đứng yên → throttling |
| Table CU | Read/write CUs/s, reserved vs on-demand | Sai sizing, filter scans hoặc row size tăng |
| Table errors | `OTSCapacityUnitExhausted`, `OTSFlowControl`, 5xx | Xem hot partition và capacity |
| Key distribution | Rows/traffic theo hash bucket, top heavy tenants | Một bucket/tenant áp đảo → skew |
| Indexes | GSI lag, index write volume, search index query latency | Query stale hoặc index bottleneck |
| Range reads | Rows scanned vs returned, response bytes, pages | Quét quá rộng/tốn CU |
| Data lifecycle | Storage bytes, rows, TTL/archival backlog | Tồn kho nóng quá lớn và phí |
| Security | RAM denies, endpoint changes, auth failures | App sai quyền hoặc thay đổi chưa phê duyệt |
| FinOps | Data storage, reserved/on-demand CUs, outbound traffic | Chi phí tăng khác dự báo |

### 22.1. Cảnh báo nên đặt

- P95 read/write vượt SLO trong nhiều cửa sổ liên tiếp, không chỉ một spike.
- Tỷ lệ `OTSCapacityUnitExhausted` hoặc `OTSFlowControl` tăng đột ngột.
- Successful write QPS giảm dù input event rate không giảm.
- Top 1% partition key values hoặc buckets chiếm phần lớn successful writes.
- `GetRange` pages per request và scanned bytes tăng không tương xứng số rows trả.
- GSI lag vượt mức nghiệp vụ chấp nhận, dẫn đến read-after-write thất bại.
- Storage/index/throughput bill tăng vượt budget hoặc thay đổi cấu hình reserved CU bất thường.

**Không mặc định Tablestore console cung cấp metric chi tiết tới từng logical key**. Nếu cần heavy-key heatmap, hãy đo hash bucket/range trên ứng dụng qua metrics labels đã giới hạn cardinality, không gắn mọi `userId` thành metric label vì có thể làm hệ thống Prometheus/SLS quá tải.

## 23. Dự toán chi phí, throughput và row size

Theo tài liệu billing 2026, Tablestore tính phí theo **storage, read/write CUs, reserved throughput khi cấu hình, traffic/đặc tính index theo sử dụng**. **Pay-as-you-go không có trần tổng chi phí tự động**; traffic tăng và retry lỗi có thể làm bill tăng.

~~~text
Chi phí NoSQL data tier ≈
    Storage (base tables, indexes, versions)
  + Reserved read/write CU nếu high-performance
  + On-demand read/write CU
  + Search index capacity/storage nếu dùng
  + Outbound public traffic theo quy tắc
  + OSS export / archive / pipeline
  + Monitoring / SLS / ETL / network phụ trợ
~~~

### 23.1. Ví dụ dự toán 1 ngày

Giả sử **1.000 writes/s trung bình**, mỗi event **2 KB**, không dùng index cho phép tính thô:

\[
1{,}000\times86{,}400=86{,}400{,}000\text{ rows/day}.
\]

Dung lượng raw dữ liệu khoảng:

\[
86{,}400{,}000\times 2\text{ KB}\approx 172.8\text{ GB/day},
\]

nếu dùng KB thập phân, chưa gồm overhead/index/compression/versions. Với **1 write CU/row**, đây là khoảng **86,4 triệu write CUs/day** theo mô hình đơn giản, chưa tính retry. Một hot/cold strategy có thể giảm active storage/index costs nhưng có phí ETL/OSS.

### 23.2. Rộng hàng là một loại chi phí

Tài liệu table design lưu ý giá trị **một attribute column** có giới hạn kích thước (ví dụ 2 MB theo guide) và khuyến nghị **không để mỗi row có quá nhiều attribute columns** (khoảng dưới 10.000 theo best practice). Khi payload lớn, lưu OSS và chỉ giữ metadata/URI trong Tablestore; hạn chế full-row reads khi chỉ cần vài cột.

### 23.3. Không mua reserved CU chỉ vì thấy 429

Phải xem lỗi xuất phát từ **total CU pressure**, **hot logical key**, **table chưa split đủ**, **index/update workload** hay **network/client retries**. Nếu một tenant hot value không thể tách, tăng reserved throughput có thể giúp ít hoặc không giúp. Ưu tiên phân tích key distribution và access pattern trước khi thay billing mode/capacity.

## 24. Hot data cache có thể hỗ trợ nhưng không chữa hot write key

Tair/Redis có thể cache `GetRow` rất nóng hoặc lưu kết quả aggregation:

~~~mermaid
flowchart TB
    API["Spring Boot / Function Compute API"] --> CACHE{"Tair cache hit?"}
    CACHE -->|Hit| RESP["Trả response"]
    CACHE -->|Miss| OTS["Tablestore GetRow / Index Query"]
    OTS --> FILL["Cache value + TTL/jitter"]
    FILL --> RESP
    INGEST["EventBridge / IoT ingest"] --> WRITE["Tablestore PutRow/BatchWriteRow"]
~~~

Điều này **giảm read QPS** tới hot row nhưng **không giảm write hotspot** từ event ingest. Đối với đọc nhất quán mạnh sau write, cần chiến lược invalidation/TTL/versioning để cache không trả dữ liệu cũ. Đừng tạo cache stampede: coalesce concurrent misses hoặc giới hạn refresh concurrency.

## 25. Thiết kế storage/partition key qua nhiều Region và tích hợp sự kiện

Nếu ứng dụng dùng ACK ở một Region, FC/EventBridge tại một Region khác và Tablestore ở Region chính, phải tính latency, throughput, network egress, data residency và khả năng phục hồi. Mặc định không coi mọi instance Tablestore tự sao chép xuyên Region.

- Chọn **Tablestore instance endpoint** đúng Region/network (VPC endpoint khi client thuộc VPC tương ứng) và TLS/RAM authorization.
- Với ingestion từ OSS/EventBridge/MNS, xác định **delivery semantics** của trigger; thiết kế deterministic event key, idempotent writes và dead-letter/replay.
- Nếu cần **cross-region replication**, kiểm tính năng global table/replication được hỗ trợ và giới hạn riêng, hoặc dựng pipeline được quản lý; không tự giả định every table/index đồng bộ qua Region.
- Global table có thể có hạn chế đối với **local/global secondary indexes, TTL, versioning và time-series model** theo product docs. Đừng dựa vào cross-region as instant strong consistency.
- Giữ backup/export và restore tests theo RPO/RTO; replication không thay backup do lỗi xóa hoặc ghi dữ liệu sai cũng có thể lan sang replica.

## 26. Lab 1: chọn partition key từ access patterns

**Mục tiêu:** quyết định giữa `timestamp`, `deviceId` và hash bucket bằng phân tích. Bài này có thể thực hiện **không cần tài khoản Alibaba Cloud**.

### 26.1. Dữ liệu giả

Giả định có **100.000 thiết bị**, mỗi thiết bị trung bình một event/phút; riêng một gateway tổng hợp phát **3.000 events/giây**. Dashboard dùng:

- 70% reads: “100 events mới nhất của deviceId”.
- 20% reads: “Chi tiết một eventId”.
- 10% reads: “Tất cả events trong 5 phút gần đây để tổng hợp”.
- 90% writes là telemetry append-only.

So sánh:

| Phương án | PK | Ưu điểm | Điểm yếu |
| --- | --- | --- | --- |
| A | `(eventTsMs, deviceId, eventId)` | Global time range dễ đọc | Tail hotspot khi ingest hiện tại |
| B | `(deviceId, eventTsMs, eventId)` | Đúng Q1, nhiều deviceIds phân tán | Gateway siêu nóng và một device có dữ liệu quá lớn |
| C | `(deviceBucket, eventTsMs, eventId)` | Dùng hash(eventId)%N để chia gateway | Đọc lịch sử gateway cần fan-out, Q2 cần GSI |
| D | `(bucketDay, eventTsMs, eventId)` | Phân tán write theo ngày và buckets | Q1 phải fan-out hoặc index/materialized view |

**Bài giải định hướng:** dùng **B cho phần lớn thiết bị**, nhưng giải quyết gateway 3.000 events/giây với **bucket theo eventId**, có thể là một bảng/nhánh routing riêng. Mục tiêu này tránh đẩy tất cả 100.000 thiết bị vào thiết kế fan-out phức tạp chỉ để xử lý một outlier.

### 26.2. Câu hỏi bổ sung

1. Nếu chọn `(deviceId, eventTs)` nhưng 2 events cùng millisecond từ một device, có mất row không? **Có nguy cơ overwrite** nếu primary key trùng; thêm eventId.
2. Hash `deviceId` modulo 32 có chia load gateway không? **Không**: một deviceId ra một bucket duy nhất.
3. Muốn đọc eventId khi key không bắt đầu bằng eventId? **GSI/lookup** theo eventId hoặc thiết kế key khác.
4. Muốn lấy tất cả events theo giờ? Có thể dùng **Search Index/analytics** hoặc fan-out range theo buckets; không ép một global timestamp partition key.

## 27. Lab 2: tạo bảng sandbox, ghi và đọc với Java SDK

**Điều kiện:** Alibaba Cloud account sandbox được cấp quyền, instance Tablestore ở Region hỗ trợ, access qua VPC/HTTPS, RAM role/STSes an toàn và budget cho bảng/operations. **Chưa chạy** create/put khi chỉ đọc tài liệu. Không dùng dữ liệu production và không cần cấp FullAccess toàn tài khoản cho app.

### 27.1. Chuẩn bị

1. Tạo/chọn **Tablestore instance sandbox** (capacity hoặc high-performance theo mục đích) ở Region đã chọn.
2. Bảo đảm RAM role chỉ cho phép các hành động cần làm trong bảng lab, có quyền `CreateTable` nếu tự tạo bảng.
3. Trong Java project của người học, thêm **Tablestore SDK for Java** tương thích, cấu hình endpoint/instance name và STS/credentials đúng cơ chế triển khai.
4. Dùng một **SyncClient tái sử dụng** trong lifecycle ứng dụng, không tạo client TCP mới cho mọi row; đóng client khi app shutdown theo SDK.
5. Chạy `OtsSchemaDemo.createEventsTable(client)` **một lần** trên sandbox, chờ bảng Ready.
6. Chạy `OtsRowDemo.write(client)`, sau đó `read(client)`, xác nhận `status=ok` và `temperature_c=24.5`.
7. Chạy `OtsRangeDemo.readDeviceRange(client)` để kiểm tra rows theo prefix và cursor; không full-scan table sản xuất.

### 27.2. Kiểm tra phương thức tạo khóa

| Input | Composite PK | Kỳ vọng |
| --- | --- | --- |
| `device-017`, 1735500000000, `e001` | `(device-017, 1735500000000, e001)` | Ghi và đọc đúng row |
| `device-017`, 1735500000000, `e002` | Timestamp trùng, eventId khác | Hai rows cùng timestamp có thể cùng tồn tại |
| `device-018`, 1735500000000, `e001` | DeviceId khác | Row độc lập thuộc key namespace khác |
| Chỉ `e001` | Không đủ PK | Không GetRow trực tiếp theo schema đã tạo |

**Không bật TTL ngắn** khi chưa chắc sẽ tạo secondary index; kiểm `maxVersions` và index prerequisites trước.

### 27.3. Dọn môi trường

Chỉ sau khi ghi kết quả và xác nhận bảng lab **không chứa dữ liệu của ai khác**, DBA/platform owner có thể xóa **đúng bảng/instance sandbox** được tạo cho bài. Xóa bảng là thao tác **phá hủy dữ liệu**; không tự đưa lệnh DeleteTable vào kịch bản copy/paste không có xác nhận.

## 28. Lab 3: mô phỏng hotspot bằng bảng tính, không gửi tải lớn lên cloud

Mục tiêu là định lượng **traffic skew**, không tạo 30.000 QPS thật và tốn tiền.

Giả định ingest 10.000 writes/giây, 50% dành cho một tenant, 50% phân bố cho nhiều tenant.

### 28.1. Thiết kế A: tenantId là partition key

~~~text
Total workload:         10.000 writes/s
Tenant t-big:            5.000 writes/s (50%)
Other tenants:           5.000 writes/s

PK = (tenantId, ts, eventId)
=> t-big giữ 5.000 writes/s trong cùng 1 partition key value.
~~~

Ngay cả khi Tablestore đã split nhiều partitions cho các tenant khác, **t-big vẫn là một key value**. Với row 2 KB, minh họa cần khoảng 5.000 write CU/giây cho t-big; nếu row tăng 7 KB thì cần khoảng 10.000 write CU/giây cho cùng key trước retries/index writes.

### 28.2. Thiết kế B: salt theo event ID thành 16 buckets

~~~text
PK = (tenantId#hash(eventId)%16, ts, eventId)

Nếu hash phân tán đều:
  Tenant t-big 5.000 writes/s / 16 ≈ 312,5 writes/s/bucket
  Mỗi bucket là một partition key value riêng.
~~~

Đó là **giá trị kỳ vọng**, không phải mỗi bucket chắc chắn đúng 312,5; hash/correlation/retries/physical partitions có thể gây lệch. Tài liệu khuyên xem **physical partition split points** và đo thực tế thay vì coi 16 logical buckets là 16 nodes.

### 28.3. Đánh đổi khi đọc

Giả sử màn hình lịch sử của t-big cần 100 events mới nhất:

- Thiết kế A: một range scan theo tenant prefix (nếu chưa throttle).
- Thiết kế B: tối đa 16 range scans, merge/sort để lấy 100 kết quả; cần 16 cursors cho pagination.

**Bài tập:** tăng số bucket lên 64 trong mô hình, tính expected writes/s/bucket và fan-out cost. Trả lời vì sao tăng bucket không miễn phí và vì sao **N phải có version/plan migration** khi đổi thuật toán.

## 29. Lab 4: đo CU/latency trên một workload nhỏ có giới hạn

**Điều kiện:** bảng sandbox đã có đủ vài nghìn rows giả và budget đã được duyệt. Không cố tình làm cạn CU hay generate `OTSCapacityUnitExhausted` trên tài khoản chung.

1. Tạo dữ liệu giả với 100–1.000 `deviceId`, mỗi device vài chục `eventId` (không cần hàng triệu rows).
2. Viết một lô **rate-limited**, ví dụ tối đa 20 write requests/giây trong 60 giây, ghi successful QPS, response latency và consumed CUs.
3. Gọi `GetRow` cho keys biết trước; đo latency/CU.
4. Gọi `GetRange` **trong một device** với `limit=100` và 1–3 trang; ghi scanned/returned row count.
5. Gọi range rộng hơn (trong sandbox) và so CU theo kích thước dữ liệu quét.
6. Nếu được phê duyệt tạo GSI, thử tra `eventId` qua index và ghi lag/read-after-write behavior; không dùng kết quả một lần làm bảo đảm consistency.
7. Dùng bảng tính ước lượng khi tăng traffic lên 1.000 hoặc 30.000 QPS, **không** thực sự tăng tới mức đó.
8. Quan sát CloudMonitor/instance usage và billing để liên hệ CU với chi phí.

**Kết quả mong đợi:** sinh được bảng số đo giữa `GetRow`, `GetRange` và index; biết rằng filter/scan rộng có thể tốn hơn đọc đúng key và có giới hạn pagination.

## 30. Ma trận kiểm thử partition-key design

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| K01 | Tạo PK `[deviceId,ts,eventId]` | `deviceId` là partition key, thứ tự immutable |
| K02 | Tạo hai events cùng device/timestamp khác eventId | Hai rows không đè nhau |
| K03 | PutRow với thiếu primary key column | Bị từ chối theo schema |
| K04 | GetRow bằng đầy đủ PK | Trả đúng row hoặc null nếu không tồn tại |
| K05 | GetRow chỉ bằng eventId | Không được hỗ trợ trực tiếp bởi base PK |
| K06 | GetRange với device prefix và time boundaries | Rows theo key order, không scan tất cả device |
| K07 | Range > limit/4 MB | Có `nextStartPrimaryKey` để tiếp tục |
| K08 | Reverse GetRange | Đúng Direction và start>end |
| K09 | Partition key là timestamp tăng | Dễ tạo tail hotspot, cần đổi design |
| K10 | Partition key là tenantId có mega tenant | Hot key có thể vẫn nóng sau split |
| K11 | Hash(eventId)%16 trong tenant bucket | Expected writes phân tán, đo physical skew |
| K12 | Hash(tenantId)%16 trong một mega tenant | Không giải quyết single-tenant hot value |
| K13 | Đổi N buckets từ 16 lên 64 không version | Point lookup cũ có thể sai |
| K14 | GSI query ngay sau write | Có thể eventual, không cam kết read-after-write |
| K15 | Local secondary index query | Read consistency theo LSI và same partition key |
| K16 | Secondary index với maxVersions>1 | Không phù hợp prerequisite theo docs |
| K17 | BatchWriteRow một row lỗi | Không rollback các rows thành công |
| K18 | Conditional PutRow khi eventId đã tồn tại | Condition failure đúng business logic |
| K19 | Local transaction trên cùng PK value | Atomic nếu enabled/đúng API |
| K20 | Local transaction trên hai salted bucket khác nhau | Không coi là cross-partition ACID |
| K21 | On-demand hot key vượt capacity | Có thể `OTSCapacityUnitExhausted`, điều tra key skew |
| K22 | Permission không đủ RAM | `AccessDenied`, không sửa bằng tăng CU |
| K23 | Cạn TTL dữ liệu cần audit | Kiểm retention/backup trước khi bật TTL |
| K24 | App scale out 10x | CUs và successful QPS trong SLO/quotas |
| K25 | Failover/5xx transient | Retry có backoff và idempotency |

Kết quả test phải có **timestamp UTC, Region/instance/table, primary key schema, N buckets, number of rows, row sizes, CUs, successful QPS, p95/p99, error codes và billing**. Không tuyên bố “đã đạt 30.000 QPS” chỉ vì tính toán trong bảng.

## 31. Runbook: đọc lỗi Tablestore đúng lớp

### 31.1. Bảng triệu chứng

| Triệu chứng | Khả năng cần kiểm | Bước đầu |
| --- | --- | --- |
| `OTSCapacityUnitExhausted` | Key/partition hot, throughput chưa đủ | Xem key distribution, CU, reserved capacity và retries |
| `OTSFlowControl` | Request rate vượt giới hạn | Giảm tốc độ, kiểm quota/traffic pattern, support nếu kéo dài |
| `OTSPartitionUnavailable` | Partition loading/rebalancing | Bounded retry với backoff và alert |
| `OTSServerBusy`, `OTSTimeout` | Transient server error | Retry có giới hạn, đối chiếu CloudMonitor |
| `OTSTableNotReady` | Table mới tạo còn initializing | Chờ ready, không tạo lại hàng loạt |
| `OTSParameterInvalid` | PK sai tên/kiểu/thứ tự, thiếu boundary hoặc column | Sửa request/schema |
| `OTSConditionCheckFail` | Row exists/condition mismatch | Xem idempotency/business preconditions |
| `OTSRowOperationConflict` | Concurrent writers đụng cùng row | Dùng conditional/serialization, retry có kiểm soát |
| `OTSObjectNotExist` | Sai instance/table/index name | So Region, endpoint, resource name |
| `AccessDenied` hoặc auth failure | RAM action/resource không cho phép, STS hết hạn | Role/session/endpoint, không mở quyền rộng |
| `GetRow` null dù vừa ghi | Query sai composite PK, condition TTL hoặc index eventual | Kiểm toàn bộ PK và nơi query |
| Search Index/GSI chưa có row mới | Index synchronization delay | Kiểm sync status, không dùng eventual làm strong |
| P99 tăng khi một tenant tăng tải | Hot logical key, slow range scan, retry storm | Đếm key QPS, scanned/returned, CU per request |
| Bill tăng dù successful writes thấp | On-demand CU, retry/read scans, storage/index | Thống kê consumed CU, traffic và index footprint |

### 31.2. Trình tự chẩn đoán đề xuất

1. **Thu thập bằng chứng:** UTC, instance/table, request ID, API, error code, SDK version, latency, throughput attempted/success.
2. **Kiểm truy cập:** Region/endpoint VPC và RAM/STS role; nếu lỗi `AccessDenied`, sửa permission chứ không thay partition key.
3. **Kiểm schema:** primary key **đúng thứ tự, type và đầy đủ**, TTL/version/index prerequisites.
4. **Kiểm row size, CU:** đối chiếu data size, read/write CU, reserved/on-demand và row scanner behavior.
5. **Kiểm skew:** lấy mẫu đã ẩn danh key distributions; xác định một tenant/device hay *tail range* gây hầu hết traffic.
6. **Kiểm partition stats/split points** qua DescribeTable và console theo API hỗ trợ; không tự suy 16 buckets là 16 partitions.
7. **Kiểm app retry:** có retry storm hay backoff vô hạn khiến 403/429/503 tăng không?
8. **Kiểm index:** GSI eventual delay, index partition key, update amplification, search index memory/cost.
9. **Giảm tác động:** rate-limit tenant/worker, cache read nóng, giảm batch concurrency, tạm dừng import, không xóa dữ liệu.
10. **Chữa gốc:** đổi key design, thêm salt cho mega-tenant hoặc hash prefix, dùng index/materialized view, migration khi cần.
11. **Xác minh:** successful QPS, p95/p99, error rate, data completeness, bill trước/sau.
12. **Ghi postmortem:** điều kiện kích hoạt, key design, guardrails, test/alert cần thêm.

### 31.3. Vì sao không retry vô hạn?

Ví dụ một partition chỉ xử lý được một phần attempted writes. Nếu mỗi request lỗi được retry ngay **5 lần**, attempted QPS có thể gấp nhiều lần successful QPS và làm hotspot trầm trọng thêm. Giới hạn **concurrency, retry count, backoff + jitter, timeout budget**; với event bus cần DLQ/replay idempotent để không mất dữ liệu.

## 32. Thay partition key trên bảng đã vận hành: migration an toàn

**Primary key schema/order không thể sửa trực tiếp** sau khi tạo Wide Column table. Nếu muốn đổi `(timestamp, deviceId, eventId)` sang `(deviceId, timestamp, eventId)`, hoặc chia tenant bằng 64 buckets, hãy lập kế hoạch migration.

~~~mermaid
flowchart TB
    OLD["Table cũ: hot partition key"] --> NEW["Tạo table mới với key đã duyệt"]
    NEW --> BACK["Backfill lịch sử có checkpoint"]
    BACK --> DUAL["Đồng bộ delta: dual-write hoặc stream/CDC theo hỗ trợ"]
    DUAL --> VERIFY["So count/checksum, query correctness, p95/CU"]
    VERIFY --> CANARY["Canary reads/writes bằng feature flag"]
    CANARY --> CUT["Cutover read/write routes"]
    CUT --> MON["Theo dõi và giữ rollback window"]
    MON --> ARCH["Archive/retire table cũ theo approval"]
~~~

### 32.1. Các bước không được bỏ qua

1. Đo workload hiện tại, **access patterns** và **top heavy keys**; chọn schema mới giải quyết đúng hot spot.
2. Định nghĩa **version của hàm shard/hash**, key encoding, separator và cách lookup dữ liệu cũ.
3. Tạo bảng mới với `maxVersions`, TTL, index definitions, pre-split/reserved CU phù hợp.
4. Backfill lịch sử theo nhiều key ranges, **bounded requests**, checkpoint và idempotent writes.
5. Có **delta capture** hoặc dual-write để không mất các writes diễn ra trong lúc backfill; chú ý thứ tự update/delete, late events và retry.
6. So count/checksum theo tenant/time bucket, xác minh **rows đã bị TTL hoặc tombstone** theo policy.
7. Chạy shadow reads/canary, so kết quả bao gồm pagination/ordering/consistency; kiểm GSI lag nếu dùng.
8. Khi đạt tiêu chí và business approval, cutover traffic bằng feature flag/config theo đợt; duy trì rollback window có bảo vệ dữ liệu.
9. Không xóa bảng cũ trước khi xác nhận **no missing rows**, idempotency và RPO/RTO.
10. Tắt dual-write/archival có kiểm soát và cập nhật billing/monitoring.

### 32.2. Phân biệt dual-write với exactly-once

Ghi cùng event tới hai tables có thể **một thành công một thất bại**. Application phải có outbox/stream/replay, unique event keys và reconcile jobs. `BatchWriteRow` không tạo transaction xuyên hai tables. Nếu bắt buộc strong consistency xuyên bảng/hệ thống, nên xem lại data ownership và transactional boundary thay vì hy vọng dual-write tự atomic.

### 32.3. Đổi từ 16 buckets sang 64 buckets

Nếu code cũ dùng `hash(eventId)%16`, code mới dùng `%64`, một số keys đổi bucket. Dùng `schemaVersion/shardVersion` và lookup order ưu tiên phiên bản đúng, hoặc chuyển toàn bộ dữ liệu sang bảng mới với function mapping nhất quán. **Không** bật thay đổi hash function giữa các Pod khác phiên bản mà không có kế hoạch compatibility.

## 33. Case study: nhật ký logistics quy mô lớn cho doanh nghiệp bán lẻ

**Bối cảnh giả định:** chuỗi logistics có 50.000 thiết bị/đầu đọc, mỗi thiết bị gửi trung bình 1 event/10 giây, cộng burst khi đồng bộ dữ liệu. Một thiết bị gateway đặc biệt gửi 2.000 event/giây; API thường hỏi “100 events mới nhất của một device”, còn vận hành cần tìm các events lỗi theo trạng thái và một số đơn hàng.

### 33.1. Sizing ban đầu

Với 50.000 thiết bị và 0,1 event/giây/thiết bị:

\[
50{,}000\times0.1=5{,}000\text{ events/s bình thường}.
\]

Nếu mỗi row khoảng 2 KB, đây là **5.000 write CU/giây** theo mô hình đơn giản trước indexes/retries. Gateway 2.000 events/giây nằm trong tổng đó hay được cộng thêm phụ thuộc định nghĩa traffic; ở đây giả định **cộng thêm**, tổng khoảng 7.000 events/s. Peak burst cần đo riêng, không coi con số là quota được Tablestore bảo đảm.

### 33.2. Chọn hai bảng truy cập khác nhau khi cần

| Bảng / view | Primary key | Phục vụ | Điều kiện |
| --- | --- | --- | --- |
| `device_events` | `(deviceId, eventTsMs, eventId)` | Phần lớn devices, đọc lịch sử nhanh | Device không quá nóng |
| `gateway_events` | `(gatewayBucket, eventTsMs, eventId)` | Siêu gateway có burst writes | `gatewayBucket=gatewayId#hash(eventId)%32` |
| `events_by_order` | `(orderIdHash, eventId)` hoặc GSI | Tìm events theo đơn | Chọn materialized view hay eventual GSI theo consistency |
| `events_search` | Search index theo `status`, `deviceId`, `orderId`, time | Dashboard điều tra lỗi | Index delay, storage và query fees |
| OSS archive | Object theo time/device | Dữ liệu thô/historical payload | Export/checksum/retention |

Không bắt buộc tách hai bảng nếu một schema salted có thể đáp ứng reads và chi phí. Nhưng bảng riêng giúp tránh **fan-out 32 buckets cho 49.999 thiết bị thông thường**, trong khi xử lý heavy gateway chính xác.

### 33.3. Luồng dữ liệu

~~~mermaid
flowchart TB
    DEV["Devices / gateways"] --> ING["IoT/EventBridge/MNS ingestion"]
    ING --> VALID["Validate + normalize event + idempotency key"]
    VALID --> ROUTE{"Gateway cực nóng?"}
    ROUTE -->|Không| NORMAL["Tablestore device_events"]
    ROUTE -->|Có| SALT["Compute stable event hash bucket"]
    SALT --> HOT["Tablestore gateway_events"]
    NORMAL --> SEARCH["Secondary/Search Index"]
    HOT --> SEARCH
    NORMAL --> ARCH["OSS archive theo retention"]
    HOT --> ARCH
    API["Spring Boot API / ACK"] --> CACHE["Tair cache cho reads nóng"]
    CACHE --> NORMAL
    CACHE --> HOT
    DASH["Operations dashboard"] --> SEARCH
~~~

App logic bảo đảm event ID deterministic giữa retries và routes, track schema version, bảo vệ data privacy và chỉ đồng bộ archive theo pipeline đã có xác nhận thành công.

### 33.4. Nghiệm thu thiết kế

- 99th-percentile write/read latency đạt SLO **trong sandbox benchmark**, không chỉ QPS lý thuyết.
- Hot gateway có traffic chia thành nhiều logical bucket values; phân phối physical partitions được đo.
- Đọc theo device và theo gateway có kết quả đầy đủ, ordered và pagination đúng.
- Index cho `orderId`/`status` có độ trễ phù hợp nghiệp vụ; không đưa eventual index vào lối thanh toán cần read-after-write mạnh.
- Batch partial failures/retries không tạo duplicate events.
- RPS/CU/storage và chi phí phù hợp ngân sách, có alarm khi partitions hoặc CU bão hòa.
- TTL/retention/OSS archive không xóa dữ liệu ngoài quy định.
- Nếu một API consumer hoặc worker retry storm, rate limits không làm ảnh hưởng toàn instance.

## 34. Checklist trước khi triển khai production

- [ ] Mô tả đủ **đọc theo point key, range, multi-condition, aggregation**, và tỷ lệ QPS từng loại.
- [ ] Xác nhận model dùng **Wide Column**, không nhầm Time Series/Search model.
- [ ] Có schema 1–4 PK columns, cột **đầu tiên là partition key**, các columns/kiểu hợp lệ.
- [ ] Phân tích **số distinct values, key growth order và traffic skew**, không chỉ volume.
- [ ] Không dùng timestamp tăng dần, status hoặc giá trị cardinality thấp làm partition key không có mitigation.
- [ ] Có giải pháp cho **single hot tenant/device**, tính đọc fan-out và merge cursors nếu salt.
- [ ] Quy định **hash version, bucket count, encoding, separator** và kế hoạch mở rộng.
- [ ] Kiểm **single-value data size** (khuyến nghị khoảng dưới 10 GB) và per-key CU pressure.
- [ ] `GetRow`/`GetRange` dùng prefix đúng, có pagination, `limit`, version/TTL và read consistency.
- [ ] Chọn LSI/GSI/Search Index theo query và consistency, kiểm maxVersions/TTL prerequisites.
- [ ] Đã phân biệt **BatchWriteRow partial success** với local transactions.
- [ ] Có retry bounded, backoff, idempotency và DLQ cho ingest.
- [ ] Ước tính row sizes, CUs, reserved/on-demand capacity, index storage và traffic costs.
- [ ] Có chiến lược initial import/pre-split hoặc ramp-up, không bulk load tuần tự vào hot range.
- [ ] Dùng VPC endpoint khi cần, RAM/STS least privilege, TLS và encryption/backup theo chính sách.
- [ ] Dashboard có QPS success vs attempted, p95/p99, CU, errors, index lag, key skew và cost.
- [ ] Có staging load test, failover/retry tests, retention và **migration plan** vì schema khóa bất biến.

## 35. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách đúng |
| --- | --- | --- |
| “Tablestore tự split mọi giá trị key nóng” | Một partition key value không thể split tiếp | Salt bucket hoặc đổi schema |
| “Cứ dùng timestamp làm partition key” | Tail hotspot | Natural distributed key/hash prefix |
| “Status FAILED có hàng triệu rows nên cardinality cao” | Status vẫn ít giá trị khác nhau | Dùng status ở index/search dimension |
| “Hash tenantId là đã giải quyết mega tenant” | Một tenant vẫn cho một bucket | Hash eventId/orderId trong tenant |
| “16 buckets là 16 physical partitions” | Bảng có thể chỉ một partition | Đo split points và pre-split |
| “Salting không ảnh hưởng truy vấn” | Fan-out, cursor merge, CU/latency | Benchmark cả reads và writes |
| “Đổi N từ 16 lên 64 không ảnh hưởng dữ liệu cũ” | Lookup key khác | Shard version/migration |
| “GetRow chỉ cần eventId ở cột thứ ba” | Thiếu primary key prefix | GSI/lookup hoặc schema khác |
| “GetRange một call đọc hết table” | Giới hạn 5.000 rows/4 MB | `nextStartPrimaryKey`, limit |
| “Filter sau range là index” | Quét nhiều rows tốn CU | GSI/Search Index |
| “GSI read ngay lập tức luôn thấy row vừa ghi” | GSI eventual consistency | Dùng primary-key path hoặc LSI khi phù hợp |
| “LSI giải quyết hot partition key” | LSI giữ cùng partition key | Chia base logical key |
| “BatchWriteRow là transaction” | Partial success, dữ liệu có thể thiếu | Inspect failed rows, local txn nếu đúng scope |
| “Tăng reserved CU sẽ chữa mọi 403” | Hot single key vẫn giới hạn | Phân tích skew/CU/partition |
| “Retry thật nhanh sẽ vượt qua throttle” | Retry amplification và phí | Rate limit, backoff/jitter |
| “TTL = backup” | TTL xóa bản ghi; không có restore | OSS export/backup/RPO/RTO |
| “Mọi dữ liệu phải lưu hết vào attribute” | Row lớn, đọc chậm, lưu trữ tốn | OSS cho payload lớn |
| “Partition key là quyền truy cập tenant” | Có thể IDOR/tenant data leak | App auth + RAM policies |
| “NoSQL serverless không cần FinOps” | On-demand CUs/index/traffic tăng phí | Quota, alerts, budgets |

## 36. Câu hỏi tự kiểm tra

**1. Cột nào là partition key trong Tablestore Wide Column?** Cột primary key **đầu tiên**.

**2. Một bảng có tối đa bao nhiêu cột primary key?** Từ **1 tới 4**.

**3. Một partition có thể chứa nhiều partition key values không?** Có, vì partition là một khoảng giá trị của cột đầu.

**4. Các hàng có cùng `tenantId` làm partition key có tự chia ra nhiều partition không?** Không, cùng một partition key value là đơn vị nhỏ nhất có thể phân theo cơ chế này.

**5. Tại sao timestamp tăng dần dễ thành hot key/range?** Writes hiện tại tập trung vào phần cuối dải khóa.

**6. Hash tenantId modulo 32 có giải quyết mega tenant không?** Không; mega tenant vẫn gắn một bucket. Phải hash **eventId** hoặc đơn vị nhỏ hơn.

**7. Salt 32 buckets làm đọc lịch sử tenant khác đi thế nào?** Thường cần fan-out 32 range scans, merge order và duy trì cursor riêng từng bucket.

**8. 32 buckets có nghĩa service chạy 32 partitions vật lý không?** Không, Tablestore điều phối và split theo data/load.

**9. Tại sao GetRow cần cả `(deviceId,ts,eventId)`?** Vì composite PK gồm đủ cả ba giá trị.

**10. GSI và LSI khác nhau về đồng bộ?** LSI đồng bộ và giữ partition key của base table; GSI bất đồng bộ và có thể dùng partition key khác.

**11. GSI có phù hợp với luồng yêu cầu read-after-write tức thì không?** Không mặc định; do eventual consistency.

**12. `GetRange` có giới hạn gì?** Tối đa 5.000 rows hoặc 4 MB mỗi call theo Java SDK 2026; dùng `nextStartPrimaryKey`.

**13. BatchWriteRow có atomic cả batch không?** Không; mỗi row độc lập và phải kiểm partial failures.

**14. Local transaction có thể bao phủ hai bucket khác partition keys không?** Không; phạm vi local transaction được giới hạn vào cùng partition key.

**15. Hai KB mỗi row khoảng bao nhiêu write CU?** Khoảng **1 CU/row** theo quy tắc khối 4 KB đơn giản.

**16. Khi 50% writes dồn một tenant, tăng reserved CUs có đủ không?** Chưa chắc; phải phân tích hot key, cần salting/schema phù hợp.

**17. Tại sao đổi thứ tự primary key cần migration?** Vì schema và thứ tự PK không sửa trực tiếp sau tạo table.

**18. Nên dùng Tair làm gì trong kiến trúc?** Cache hot reads, không thay Tablestore lưu trữ lịch sử bền vững và không giải quyết hot writes.

**19. Khi request 503 OTSPartitionUnavailable cần làm gì?** Retry có backoff/giới hạn, kiểm service status và partition loading; không gửi flood.

**20. Những thành phần nào cần giám sát cùng lúc?** Client p95/QPS, key skew, CU, errors, index lag, storage, throughput settings và phí.

## 37. Tài liệu Alibaba Cloud chính thức

Các liên kết dùng để đối chiếu **Tablestore Wide Column** và Java SDK, đa phần cập nhật trong năm **2026**. Trước khi áp dụng production, kiểm tra Region, instance type, SDK/API version, quota và tính năng index/transaction hiện hành:

1. [Tablestore – Function and model overview](https://www.alibabacloud.com/help/en/tablestore/table-store-service/overview-of-tablestore-function) – mô hình serverless table, use cases và dịch vụ.
2. [Tablestore – Wide Column model](https://www.alibabacloud.com/help/en/tablestore/overview-of-widecolumn/) – primary key 1–4 cột, partition key đầu tiên, range sort và attribute columns.
3. [Tablestore – Primary key, partitions, partition key](https://www.alibabacloud.com/help/en/tablestore/table-store-service/support/what-are-primary-key-partition-and-partition-key) – phạm vi partition, cùng key value và local transactions.
4. [Tablestore – Table design best practices](https://www.alibabacloud.com/help/en/tablestore/table-store-service/use-cases/table-design) – hot spot, hash prefix, device key, hot/cold separation, partition pre-splitting.
5. [Tablestore – Table creation considerations](https://www.alibabacloud.com/help/en/tablestore/support/what-do-i-need-to-specify-when-i-create-a-table) – partition key selection, high vs low cardinality, random/calculated suffix.
6. [Tablestore – Table operations](https://www.alibabacloud.com/help/en/tablestore/table-store-service/table-operations) – PK options, auto-increment và cấu hình bảng.
7. [Tablestore – General limits](https://www.alibabacloud.com/help/en/tablestore/table-store-service/product-overview/general-limits-of-tablestore/) – primary key/data size, attribute constraints và quotas.
8. [Tablestore – Basic concepts and CUs](https://www.alibabacloud.com/help/en/tablestore/table-store-service/product-overview/basic-concepts) – endpoints, 4 KB/CU, reserved/on-demand và hot key considerations.
9. [Tablestore – Reserved read/write throughput](https://www.alibabacloud.com/help/en/tablestore/product-overview/what-is-reserved-read-or-write-throughput) – high-performance reserved CUs và chi phí.
10. [Tablestore – Billing overview](https://www.alibabacloud.com/help/en/tablestore/table-store-service/product-overview/billing-overview/) – storage, throughput, traffic và pay-as-you-go.
11. [Tablestore – Secondary index overview](https://www.alibabacloud.com/help/en/tablestore/table-store-service/overview-of-secondary-index/) – LSI vs GSI, consistency/synchronization, prerequisites.
12. [Tablestore – Secondary index usage](https://www.alibabacloud.com/help/en/tablestore/table-store-service/use-secondary-indexes-in-the-tablestore-console) – TTL/maxVersions, predefined/indexed columns.
13. [Tablestore – Choosing indexes](https://www.alibabacloud.com/help/en/tablestore/use-cases/index-selection-best-practices) – secondary vs search index, access patterns, query tradeoffs.
14. [Tablestore Java SDK – CreateTable](https://www.alibabacloud.com/help/en/tablestore/table-store-service/developer-reference/java-create-table) – composite PK, TableOptions, reserved throughput.
15. [Tablestore Java SDK – PutRow](https://www.alibabacloud.com/help/en/tablestore/table-store-service/developer-reference/java-put-row) – RowPutChange và primary key.
16. [Tablestore Java SDK – GetRow](https://www.alibabacloud.com/help/en/tablestore/table-store-service/developer-reference/java-get-row) – complete PK, maxVersions và returned row.
17. [Tablestore Java SDK – GetRange](https://www.alibabacloud.com/help/en/tablestore/table-store-service/developer-reference/java-get-range) – direction, pagination, 5.000 rows/4 MB.
18. [Tablestore Java SDK – BatchWriteRow](https://www.alibabacloud.com/help/en/tablestore/table-store-service/developer-reference/java-batch-write-row) – per-row partial failures.
19. [Tablestore – Error codes](https://www.alibabacloud.com/help/en/tablestore/developer-reference/error-codes) – throttling, transient, schema, conflict và permission categories.
20. [Tablestore – RAM Policy](https://www.alibabacloud.com/help/en/tablestore/tablestore-ram-policy/) – identity permissions và resource policies.

**Tổng kết:** muốn Tablestore chịu được truy cập lớn, phải xem **partition key là lựa chọn kiến trúc**, không phải một cột kỹ thuật có thể đổi tùy ý. **Cột đầu composite primary key** quyết định phân vùng; **một logical key value không tự split**. Hãy ưu tiên key phân tán tự nhiên, nhận diện hot tenant/device, dùng hash-prefix hoặc salting có kiểm soát khi cần, chấp nhận đánh đổi fan-out/index/consistency và thiết kế sẵn migration. Đồng thời đo **successful QPS, CU, per-key skew, latency, partial failures, retry budget và chi phí** để vận hành NoSQL an toàn, thay vì chỉ tăng concurrency hoặc reserved throughput.
