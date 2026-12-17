# Quản lý phiên Spark, cấu hình và phụ thuộc ứng dụng

Cùng một đoạn SQL có thể chia ngày khác nhau khi timezone của phiên khác nhau. Một thư viện import được trên driver có thể không tồn tại trên executor. Một lệnh tạo SparkSession có thể dùng lại application đang sống, nên những tham số được viết trong builder không nhất thiết khởi động lại tài nguyên theo ý người viết.

Quản lý phiên Spark là quản lý vòng đời, trạng thái và điểm cấu hình có hiệu lực. Quản lý phụ thuộc là bảo đảm đúng mã và môi trường thực thi có mặt ở đúng tiến trình, với phiên bản có thể truy vết. Hai việc này liên quan trực tiếp đến tính đúng dữ liệu, khả năng tái hiện và cách xử lý lỗi trong pipeline.

Bài học thuộc chương **Kiến trúc Spark** của module **DATA_ENGINEERING**. Nội dung giúp tổ chức ứng dụng biến đổi dữ liệu trong warehouse/lakehouse, vận hành các bước DataOps và giữ bằng chứng khi ứng dụng được điều phối bởi công cụ khác. Một model dbt chạy trên Spark cũng chịu ảnh hưởng cấu hình của runtime/catalog/connector mà nó thực sự sử dụng; tên model không tự xác định toàn bộ môi trường đó.

Sau bài học, người học có thể:

- Phân biệt SparkSession, SparkContext, application và phạm vi trạng thái được chia sẻ.
- Chọn thời điểm cấu hình phù hợp cho tài nguyên triển khai, SQL session và tùy chọn đọc/ghi.
- Tổ chức ứng dụng để chủ sở hữu vòng đời rõ ràng, tránh dừng context dùng chung ngoài ý muốn.
- Phân phối mã Python/JVM và dependency tới driver/executor theo cơ chế thích hợp.
- Kiểm tra cấu hình thực tế, nguồn gốc bộ cài và kết quả dữ liệu thay vì chỉ nhìn lệnh khởi tạo.

> Tất cả code, cấu hình, lệnh, snapshot, kết quả và tên artifact trong bài là ví dụ học tập, chưa được thực thi. Ví dụ chính dùng PySpark cổ điển và tài liệu Spark 3.5.6 để cố định ngữ cảnh, không phải khuyến nghị phiên bản mới nhất. Spark Connect, notebook được quản lý và phiên bản khác có thể có vòng đời/API khác; không áp cơ chế SparkContext cục bộ cho mọi client/server. Không có connector hoặc bộ dependency cụ thể nào được chứng nhận tương thích bằng bài học này.

## 1. Phiên làm việc thuộc phạm vi nào?

### 1.1 SparkSession là điểm vào cho SQL và DataFrame

SparkSession cung cấp những API như đọc dữ liệu, tạo DataFrame, chạy SQL, đăng ký hàm và truy cập catalog. Trong mô hình cổ điển, session dùng SparkContext để đi tới phần thực thi phân tán của application.

SparkContext gắn với tài nguyên và lập lịch của application; executor thực thi task. Tạo một biến Python khác tên `spark_qa` không tự tạo executor mới, identity mới hay vùng dữ liệu độc lập. Cần xem session/context thực tế và cấu hình triển khai, không đoán phạm vi từ tên biến.

```mermaid
flowchart TD
    A["Ứng dụng và chủ sở hữu vòng đời"] --> C["SparkContext: tài nguyên / thực thi application"]
    C --> E["Executor và task"]
    S1["SparkSession A: SQLConf / local temp views / UDF"] --> C
    S2["SparkSession B: SQLConf / local temp views / UDF"] --> C
    S1 --> H["Trạng thái chia sẻ theo mô hình Spark cổ điển"]
    S2 --> H
    H --> K["Table cache và catalog/dữ liệu liên quan"]
```

Sơ đồ mô tả một tình huống nhiều session dùng chung context, không phải yêu cầu mọi ứng dụng luôn có đúng hai session. Catalog ngoài, quyền và dữ liệu bền vững còn do nền tảng quản lý, không được coi là một kho riêng chỉ vì có nhiều ô session trong sơ đồ.

### 1.2 `getOrCreate()` không luôn tạo mới

Ví dụ tối giản, chưa thực thi:

```python
from pyspark.sql import SparkSession

spark = (
    SparkSession.builder
    .appName("orders-session-training")
    .getOrCreate()
)
```

Builder tìm session phù hợp đang có hoặc tạo mới theo cơ chế của API. Nếu dùng lại session, một số cấu hình có thể được áp cho session hiện có theo khả năng hỗ trợ; nó không khởi động lại driver JVM hay tự đổi cấp tài nguyên đã tồn tại. Tài liệu [SparkSession.builder.getOrCreate](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.SparkSession.builder.getOrCreate.html) mô tả ý nghĩa dùng lại này.

Trong notebook, dịch vụ có thể đã cấp biến `spark` trước khi cell đầu chạy. Một cell builder với appName, memory hoặc package mới không chứng minh application mới đã được tạo với các yêu cầu đó. Khi cần đổi cấu hình khởi tạo, có thể phải khởi động một runtime/application mới qua đường dịch vụ hỗ trợ.

Không dùng `.master("local[*]")` cố định trong thư viện dùng chung nếu cùng mã cần chạy trên cluster do orchestrator chọn. Đích triển khai thường thuộc cấu hình khởi chạy của ứng dụng; bài local riêng có thể chỉ định master, nhưng không nên làm một hàm biến đổi dữ liệu âm thầm quyết định môi trường cho mọi caller.

### 1.3 `newSession()` tách một số trạng thái, vẫn chia sẻ context

Trong Spark cổ điển, một session mới từ session hiện tại có SQLConf, local temporary views và các đăng ký UDF riêng, nhưng chia sẻ SparkContext và table cache. Phạm vi đó được nêu trong [SparkSession.newSession](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.SparkSession.newSession.html).

Điều này có ích khi muốn các request có cấu hình SQL và tên temp view riêng. Nó không là một ranh giới bảo mật hay một cách cấp executor, credential và storage riêng cho các bên không tin nhau. Hai session vẫn có thể cùng truy cập bảng bền vững hoặc tranh tài nguyên nếu principal/quyền và kiến trúc cho phép.

Không giả định session con thừa hưởng mọi thay đổi runtime vừa làm trong session cha. Hãy cấu hình và xác minh những giá trị hợp đồng cần thiết trên từng session sử dụng. Trạng thái nào được khởi tạo, sao chép hoặc chia sẻ cần đọc theo đúng phiên bản/API.

### 1.4 Bảng bền vững, local temp view và global temp view khác nhau

| Đối tượng | Phạm vi cần hiểu | Rủi ro nếu nhầm |
|---|---|---|
| DataFrame được giữ trong biến | Đối tượng và kế hoạch gắn với session tạo nó | Truyền sang hàm khác không tự làm nó dùng SQLConf của session khác |
| Local temporary view | Thuộc session đã đăng ký | Session mới không tự có cùng tên view |
| Global temporary view trong mô hình tương ứng | Được chia sẻ trong phạm vi application, thường qua database global temp | Dùng như một bảng bền vững qua mọi application hoặc coi nó riêng cho từng request |
| Persistent table/view | Thuộc catalog và storage theo nền tảng | `newSession()` không tạo bản sao hoặc hạn chế quyền đọc/ghi |
| Cache | Có trạng thái chia sẻ trong nhóm session theo mô hình nêu trên | Xóa cache toàn cục có thể ảnh hưởng request khác |

Đăng ký view là thay đổi metadata/tham chiếu trong một scope, không tự ghi toàn bộ DataFrame thành dữ liệu bền vững. Một view tên `orders` ở session A cũng không chứng minh đó là cùng snapshot với một view cùng tên ở session B.

## 2. Chủ sở hữu vòng đời phải rõ ràng

### 2.1 Ứng dụng tạo, thư viện sử dụng

Một pattern dễ hiểu là entrypoint của batch application tạo/lấy session theo hợp đồng runtime, truyền session vào các hàm nghiệp vụ và chỉ chủ sở hữu application quyết định dừng khi công việc của nó hoàn tất.

```python
# Minh họa cấu trúc, chưa thực thi.

def build_orders(spark, source_path):
    source = spark.read.schema("order_id string, net_amount long").parquet(source_path)
    return source.select("order_id", "net_amount")


def run_owned_batch(source_path):
    spark = SparkSession.builder.appName("owned-orders-batch").getOrCreate()
    try:
        result = build_orders(spark, source_path)
        # Bước ghi/validation thuộc kế hoạch của ứng dụng được đặt tại đây.
        # Chỉ trả DataFrame lazy rồi stop sẽ không tạo một kết quả dùng được về sau.
    finally:
        spark.stop()
```

Mẫu giả định `run_owned_batch` thực sự sở hữu runtime/context nó đang dùng và sẽ thực hiện mọi action cần thiết trước stop. Nó không phù hợp để gọi nguyên trạng trong notebook có context dùng chung do dịch vụ quản lý. Hàm `build_orders` chỉ xây kế hoạch, không tự tạo/stop session hoặc ghi output ngoài ý caller.

Nếu một framework đã inject session, hàm chỉ mượn session đó. Không đặt stop trong `finally` của mọi utility vì “dọn tài nguyên cho chắc”. Quyền sở hữu phải được thiết kế, không suy rằng hàm nào gọi getOrCreate thì hàm đó chắc chắn có một context riêng được phép dừng.

### 2.2 Dừng session có thể dừng context dùng chung

Trong Spark cổ điển, [SparkSession.stop](https://spark.apache.org/docs/3.5.6/api/python/reference/pyspark.sql/api/pyspark.sql.SparkSession.stop.html) dừng SparkContext bên dưới. Vì các session tạo bằng newSession có thể chia sẻ context, gọi stop trên một session đó có thể làm các session khác không còn thực thi được.

Đây không phải thao tác “đóng riêng một tab SQL” như người dùng dễ hình dung. Nếu chỉ cần dọn local temp view, unpersist một DataFrame mình sở hữu hoặc khôi phục cấu hình riêng, dùng đúng thao tác tương ứng trong scope đã quản lý.

Một application dừng không tự xóa output đã commit vào storage, cũng không tự rollback mọi thay đổi dữ liệu trước đó. Vòng đời compute và vòng đời dữ liệu bền vững là hai phần cần quản lý riêng.

### 2.3 Không tạo SparkContext bên trong task

Code chạy trên executor không nên cố tạo/lấy SparkContext rồi khởi động một job phân tán khác theo cách gọi driver API trong một task. Session/context điều phối thuộc phía driver/runtime có thẩm quyền trong mô hình đang xét.

Một UDF nên dùng dữ liệu/thư viện đã được cung cấp và trả kết quả theo hợp đồng. Nếu cần gọi hệ thống ngoài hoặc chạy một công việc khác, đó là thiết kế có tác động riêng về network, retry, resource và idempotence; không che nó trong một hàm gọi SparkSession.builder mỗi dòng.

## 3. Cấu hình cần được chia theo thời điểm có hiệu lực

| Lớp cấu hình | Ví dụ | Thời điểm/cơ chế nên xét |
|---|---|---|
| Triển khai process/tài nguyên | Master, deploy mode, driver/executor memory, classpath khởi động | Submit/runtime trước khi process tương ứng được tạo |
| SparkContext/application | Một số cơ chế scheduler, serializer, môi trường executor | Trước khởi tạo hoặc qua API chuyên biệt nếu có hỗ trợ |
| Static SQL/session initialization | Ví dụ extension hoặc một số cấu hình catalog/warehouse | Trước tạo trạng thái SQL liên quan theo tài liệu phiên bản |
| Runtime SQL của session | Timezone, ANSI, một số tùy chọn lập kế hoạch | Đặt/xác minh trên đúng session trước xây/phân tích query cần dùng |
| Tùy chọn source/sink | Schema, format, parse option, chế độ ghi | Trên reader/writer của thao tác tương ứng |
| Tham số nghiệp vụ | Snapshot, khoảng ngày, đơn vị, đích logical | Hợp đồng input của ứng dụng, không mặc định là Spark property |

Không phải mọi cấu hình bắt đầu bằng `spark.` đều chỉnh được qua `spark.conf.set()` ở mọi lúc. Một setter nhận chuỗi hoặc một khóa xuất hiện trong log không tự chứng minh tác động mong muốn đã diễn ra.

### 3.1 Driver memory phải được cấp trước khi driver đã chạy

Trong client mode, driver JVM đã được khởi động khi chương trình ứng dụng bắt đầu. Đặt `spark.driver.memory` trong một SparkConf muộn không thể làm heap của JVM đó lớn lên như khởi động lại với `--driver-memory`. Tài liệu [Spark Configuration](https://spark.apache.org/docs/3.5.6/configuration.html) phân biệt các nhóm cấu hình và điểm áp dụng phụ thuộc deployment.

Cách tương tự cần xét cho executor memory/instances: runtime và cluster manager quyết định tài nguyên được tạo/cấp thế nào. Nếu dynamic allocation hoạt động, số executor thực tế có thể khác một con số yêu cầu ban đầu. Đổi một key runtime không tương đương một lệnh resize đã được dịch vụ xác nhận.

### 3.2 Cấu hình SQL có thể ảnh hưởng cả ý nghĩa dữ liệu

Timezone đổi cách suy ngày hoặc hiển thị timestamp theo semantics kiểu dữ liệu đang dùng. ANSI và chính sách cast có thể đổi lỗi thành null hoặc ngược lại trong những tình huống được định nghĩa. Các cấu hình về identifier/schema hoặc parser cũng có thể làm cùng mã được giải quyết khác.

Những giá trị đó phải là một phần hợp đồng tính dữ liệu, không chỉ là “tuning”. Đặt chúng trước khi tạo/phân tích các biểu thức cần dùng và giữ ổn định trong đoạn công việc liên quan. Không dựa vào việc thay cấu hình sau đó sẽ diễn giải lại mọi DataFrame đã được tạo hoặc kế hoạch đã phân tích trước.

### 3.3 Tùy chọn reader/writer không tự thành cấu hình toàn application

Ví dụ `.option("header", "true")` của reader CSV nói về thao tác đọc đó. Nó không tự bật header cho mọi nguồn sau này. Một `mode("overwrite")` của writer cũng không là cấu hình session vô hại; nó là lựa chọn tác động dữ liệu của lệnh ghi cụ thể.

Cần truyền schema/options qua một interface có kiểm tra, tách chúng khỏi secret và cấu hình tài nguyên. Không nhận mọi cặp key/value từ người dùng rồi gửi tùy ý cho builder/reader/writer nếu ứng dụng cần một hợp đồng đích/nguồn và phạm vi rõ ràng.
## 4. Thiết kế một hợp đồng cấu hình có thể kiểm tra

### 4.1 Ghi yêu cầu, nguồn cấu hình và giá trị thực tế

Một ứng dụng cần phân biệt:

1. **Yêu cầu:** người triển khai muốn cấu hình gì?
2. **Nguồn:** giá trị được lấy từ job config, properties file, builder hay runtime SQL?
3. **Giá trị resolve:** Spark hoặc session báo đang dùng giá trị nào?
4. **Tác động thực tế:** process, kế hoạch và dữ liệu có hành vi phù hợp không?

Các tầng submit/default/programmatic có thứ tự ưu tiên được tài liệu hóa, nhưng ưu tiên không vượt qua vòng đời. Một giá trị programmatic được ưu tiên không có nghĩa nó có thể thay đổi driver heap đã tạo hoặc một extension đã khởi tạo. Cần xem cả thứ tự resolve lẫn thời điểm thành phần sử dụng giá trị.

Không hard-code một ma trận precedence cho mọi dịch vụ notebook và cluster rồi bỏ qua policy của nhà cung cấp. Có thể có giá trị bị khóa, runtime tự bổ sung hoặc bước khởi tạo trước khi mã người dùng chạy.

### 4.2 Tách cấu hình semantic và operational

Một cấu hình học tập có thể được mô tả như sau:

```yaml
# Hợp đồng do ứng dụng đặt, không phải tệp cấu hình chuẩn tự được Spark đọc.
application:
  revision: R91
  input_snapshot: S91
semantics:
  session_timezone: UTC
  timestamp_type: TIMESTAMP_LTZ
  ansi_enabled: true
execution:
  requested_shuffle_partitions: 4
output:
  publication_mode: training_only
```

Mã ứng dụng phải đọc/kiểm tra/ánh xạ những trường được hỗ trợ; chỉ đặt YAML trong một thư mục không khiến Spark tự áp dụng. `requested_shuffle_partitions` là một yêu cầu kế hoạch, không phải lời hứa query nào cũng có đúng bốn task. `input_snapshot` cũng không tự đóng băng nguồn; pipeline cần cấp đúng snapshot đó.

Cấu hình semantic thuộc định nghĩa dữ liệu nên cần review khi đổi. Cấu hình operational cũng có thể ảnh hưởng khả năng hoàn thành, chi phí và tương tác nền tảng. Cần ghi mọi thay đổi có liên quan, không phân loại một giá trị là “tuning” rồi bỏ khỏi hồ sơ chạy.

### 4.3 Chỉ đọc/ghi các key được ứng dụng cho phép

Một đoạn thiết lập session minh họa, chưa thực thi:

```python
required_sql_conf = {
    "spark.sql.session.timeZone": "UTC",
    "spark.sql.timestampType": "TIMESTAMP_LTZ",
    "spark.sql.ansi.enabled": "true",
    "spark.sql.shuffle.partitions": "4",
}

for key, value in required_sql_conf.items():
    spark.conf.set(key, value)

resolved_sql_conf = {
    key: spark.conf.get(key)
    for key in required_sql_conf
}
```

Đoạn này chỉ phù hợp khi caller sở hữu quyền thay đổi những giá trị đó trên session đang xét và phiên bản hỗ trợ. Nếu set thất bại hoặc runtime trả giá trị không theo hợp đồng, không âm thầm tiếp tục như đã áp dụng thành công. Những cấu hình tĩnh hay triển khai không được đưa vào dictionary này để cố thay đổi sau khởi động.

`RuntimeConfig.isModifiable()` ở runtime có hỗ trợ có thể giúp hỏi một key có thể chỉnh qua lớp SQL runtime hay không. Nó không thay việc hiểu key tác động phần nào, không tự xác thực một key do người dùng gõ sai và không chứng minh mọi DataFrame đã tạo trước đó sẽ được phân tích lại.

Nên log một allowlist giá trị không bí mật theo hợp đồng. Không dump toàn bộ environment, SparkConf, Hadoop configuration hay connection URL vì chúng có thể có token, credential hoặc đường dẫn nhạy cảm.

### 4.4 Kiểm tra fail sớm khi nghĩa dữ liệu không khớp

Ví dụ một hàm nghiệp vụ yêu cầu UTC có thể kiểm tra trước khi xây query:

```python
def require_utc_session(session):
    actual = session.conf.get("spark.sql.session.timeZone")
    if actual != "UTC":
        raise ValueError("Hàm này yêu cầu session timezone UTC theo hợp đồng R91")
```

Đây là lựa chọn interface của ví dụ, không phải mọi ứng dụng đều phải cấm timezone khác. Nếu cùng hàm hỗ trợ nhiều timezone nghiệp vụ, truyền tham số và kiểm thử từng ngữ nghĩa được cho phép thay vì tự đoán timezone từ máy driver.

Các alias timezone tương đương cũng cần một quy tắc so sánh có chủ đích trong hệ thống thực; ví dụ trên cố ý chỉ chấp nhận chuỗi UTC của hợp đồng học tập. Không mở rộng thành allowlist ngẫu nhiên nếu chưa định nghĩa nghĩa thời gian.

## 5. Fixture S91: cùng sự kiện, hai cách nhóm ngày

### 5.1 Dữ liệu đầu vào đầy đủ

Fixture **S91** là một snapshot cố định gồm bốn đơn, mỗi order_id xuất hiện một lần. Thời điểm sự kiện có offset UTC tường minh trong chuỗi. Net dùng **training_amount_unit**, không phải tiền tệ thực; không có thông tin thanh toán, thuế, hoàn tiền hay doanh thu kế toán.

Revision xử lý **R91** giữ mọi đơn trong fact, còn mart chỉ giữ COMPLETED, nhóm theo ngày cục bộ của instant trong session được chỉ định. Bài dùng kiểu timestamp theo ngữ nghĩa **TIMESTAMP_LTZ**, không diễn giải chuỗi thành timestamp không có múi giờ.

| Order | Chuỗi thời điểm UTC | Status | Net |
|---|---|---|---:|
| O1301 | 2026-09-01T00:30:00Z | COMPLETED | 100 |
| O1302 | 2026-09-01T07:30:00Z | COMPLETED | 60 |
| O1303 | 2026-09-02T00:30:00Z | COMPLETED | 80 |
| O1304 | 2026-09-02T08:00:00Z | CANCELLED | 40 |

Fact có 4 đơn, tổng net 280. Tập COMPLETED có 3 đơn, tổng net 240. Không có null hoặc chuỗi timestamp sai trong S91.

### 5.2 Quy ước hai phiên thử nghiệm

Hai session của ví dụ dùng chung application/context cổ điển nhưng được cấu hình riêng:

- **Session U:** timezone UTC, timestampType TIMESTAMP_LTZ, ANSI true.
- **Session L:** timezone America/Los_Angeles, timestampType TIMESTAMP_LTZ, ANSI true.

Với các ngày tháng 9 trong fixture, Los Angeles có offset UTC−07:00 theo quy tắc timezone được dùng cho tình huống. Bài cung cấp rõ các ngày cục bộ mong đợi để người học tự đối chiếu; không suy offset này đúng cho mọi ngày trong năm hoặc mọi timezone khác.

| Order | Ngày trong U | Thời điểm cục bộ trong L | Ngày trong L |
|---|---|---|---|
| O1301 | 2026-09-01 | 2026-08-31 17:30:00 | 2026-08-31 |
| O1302 | 2026-09-01 | 2026-09-01 00:30:00 | 2026-09-01 |
| O1303 | 2026-09-02 | 2026-09-01 17:30:00 | 2026-09-01 |
| O1304 | 2026-09-02 | 2026-09-02 01:00:00 | 2026-09-02 |

Instant nguồn không đổi giữa hai cách hiển thị/nhóm ngày. Chính việc suy date theo session khác làm khóa nhóm đổi. Không trừ thêm bảy giờ một lần nữa vào chuỗi đã có Z rồi gọi đó là parse UTC; thao tác đó sẽ làm sai instant.

### 5.3 Code tạo kế hoạch trong đúng session

Đoạn code giả định `base_spark` là một session cổ điển đã được chủ sở hữu runtime cấp. Nó chỉ minh họa, chưa thực thi:

```python
from pyspark.sql import functions as F

session_u = base_spark.newSession()
session_l = base_spark.newSession()

for session, timezone in [
    (session_u, "UTC"),
    (session_l, "America/Los_Angeles"),
]:
    session.conf.set("spark.sql.session.timeZone", timezone)
    session.conf.set("spark.sql.timestampType", "TIMESTAMP_LTZ")
    session.conf.set("spark.sql.ansi.enabled", "true")

rows_s91 = [
    ("O1301", "2026-09-01T00:30:00Z", "COMPLETED", 100),
    ("O1302", "2026-09-01T07:30:00Z", "COMPLETED", 60),
    ("O1303", "2026-09-02T00:30:00Z", "COMPLETED", 80),
    ("O1304", "2026-09-02T08:00:00Z", "CANCELLED", 40),
]


def make_daily_orders(session, rows):
    raw = session.createDataFrame(
        rows,
        "order_id string, event_at_text string, status string, net_amount long",
    )
    typed = raw.withColumn(
        "event_at",
        F.to_timestamp("event_at_text", "yyyy-MM-dd'T'HH:mm:ssXXX"),
    )
    fact = typed.withColumn("event_day", F.to_date("event_at"))
    mart = (
        fact.where(F.col("status") == F.lit("COMPLETED"))
        .groupBy("event_day")
        .agg(
            F.count(F.lit(1)).alias("completed_order_count"),
            F.sum("net_amount").alias("completed_net_amount"),
        )
    )
    return fact, mart


fact_u, mart_u = make_daily_orders(session_u, rows_s91)
fact_l, mart_l = make_daily_orders(session_l, rows_s91)
```

Mỗi kế hoạch được xây từ DataFrame tạo trong đúng session. Không truyền một DataFrame đã phân tích ở U vào hàm L rồi cho rằng nó tự đổi toàn bộ ngữ nghĩa đã gắn trước. Cấu hình cần được giữ ổn định trong suốt đoạn tạo/thực hiện query; bài không đổi timezone giữa các action.

Pattern `XXX` parse offset trong chuỗi, gồm Z tương ứng UTC trong fixture. Nguồn về các ký hiệu parse nằm ở [Datetime patterns](https://spark.apache.org/docs/3.5.6/sql-ref-datetime-pattern.html). Bài dùng pattern tường minh và schema nguồn rõ để giảm phụ thuộc suy kiểu/default ngoài hợp đồng.

Code chưa có action nên chưa thu kết quả hay ghi bảng. Các bảng kỳ vọng dưới đây là tính tay từ S91. Khi thực hành thật, kiểm tra kiểu dữ liệu và các kết quả theo từng order trước khi so mart, đặc biệt nếu runtime đổi timestamp semantics.

### 5.4 Kỳ vọng mart của hai session

Session U:

| Ngày | Count COMPLETED | Net COMPLETED |
|---|---:|---:|
| 2026-09-01 | 2 | 160 |
| 2026-09-02 | 1 | 80 |

Session L:

| Ngày | Count COMPLETED | Net COMPLETED |
|---|---:|---:|
| 2026-08-31 | 1 | 100 |
| 2026-09-01 | 2 | 140 |

Cả hai cùng tổng count 3 và net 240, nhưng khóa ngày và từng tổng ngày khác nhau. Một phép kiểm tra chỉ tổng toàn mart sẽ không phát hiện việc job đáng lẽ dùng UTC lại dùng Los Angeles.

O1304 giữ net 40 trong fact nhưng không tạo dòng mart ở ngày địa phương của nó vì status CANCELLED. Không có chính sách date spine hoặc tự tạo count 0 trong fixture. Sự vắng dòng mart cho một ngày không tự nghĩa dữ liệu nguồn của ngày đó thiếu.

### 5.5 Đổi timezone là đổi hợp đồng nếu chỉ số yêu cầu UTC

Nếu chỉ số nghiệp vụ được định nghĩa theo ngày UTC, output L không tương đương U dù cùng các instant và tổng tiền. Cần ngăn cấu hình nhầm hoặc dùng một phép suy ngày UTC được thiết kế rõ; không đổi kỳ vọng test theo timezone notebook rồi coi vấn đề đã hết.

Nếu sản phẩm chủ động hỗ trợ ngày cục bộ theo khách hàng/thị trường, đó là một hợp đồng khác cần timezone được truyền và lưu đúng. Một session timezone duy nhất cũng không tự là giải pháp cho mỗi dòng có một timezone nghiệp vụ riêng.

Kiểu TIMESTAMP_NTZ và local wall-clock không có offset mang ngữ nghĩa khác instant LTZ của bài. Không đổi kiểu để “bỏ lỗi timezone” mà chưa xác định sự kiện đang mô tả điều gì. Với dữ liệu lịch sử hoặc thời điểm chuyển DST, cần ca kiểm thử biên phù hợp và runtime timezone data có thể truy vết.

## 6. ANSI, cast và cấu hình làm thay đổi đường lỗi

Xét một ca độc lập với S91: chuỗi `amount_text` nhận các giá trị `"12"`, `"bad"` và null, sau đó được cast sang int. Không thêm các dòng này vào tổng net S91.

Với cấu hình và kiểu cast của Spark 3.5.6 đang xét, bật ANSI làm cast chuỗi không hợp lệ gây lỗi thay vì âm thầm trả null ở đường permissive tương ứng. Null đầu vào vẫn có ngữ nghĩa null của phép cast; nó không tự là chuỗi sai giống `"bad"`. Hành vi ANSI và store assignment là các cấu hình liên quan nhưng riêng biệt, được mô tả trong [ANSI Compliance](https://spark.apache.org/docs/3.5.6/sql-ref-ansi-compliance.html).

Do lazy evaluation, tạo một DataFrame có biểu thức cast chưa chứng minh lỗi dữ liệu đã được đánh giá trên mọi dòng. Cần action dùng tới biểu thức đó trong môi trường kiểm thử để xác nhận đường xử lý. Một action count có thể được tối ưu theo cách không buộc tính mọi cột không cần thiết; không dùng nó như bằng chứng rằng cast của một cột đã được kiểm tra đầy đủ.

Nếu ứng dụng muốn chấp nhận dữ liệu lỗi và cách ly nó, cần quy tắc parse/tolerant function và số đo chất lượng phù hợp. Tắt ANSI chỉ để job xanh có thể làm lỗi đầu vào chuyển thành null rồi bị aggregate bỏ qua. Ngược lại, bật ANSI mà không xét dữ liệu hiện có có thể làm một pipeline cũ bắt đầu fail theo đúng policy mới.

Cần chốt policy, kiểm tra các ca hợp lệ/sai/null/overflow phù hợp và lưu giá trị cấu hình. Không giả định default ANSI giống nhau qua mọi phiên bản hoặc dịch vụ.
## 7. Phụ thuộc phải có mặt ở đúng tiến trình

### 7.1 Driver và executor là các môi trường thực thi khác nhau

Trong PySpark cổ điển, driver có phần Python/JVM liên quan và executor có JVM cùng Python worker khi tác vụ cần chạy mã Python. Máy submit, process driver và các container/node executor có thể không có cùng filesystem, interpreter hoặc thư viện.

Vì vậy `import orders_logic` thành công tại notebook chỉ xác nhận import ở môi trường notebook/driver đang dùng. Nếu một task cần module đó trên Python worker, phải có cơ chế phân phối/cài đặt phù hợp cho phía worker. Một JDBC connector thường cần lớp JVM ở những nơi khởi tạo nguồn/ghi; cài Python package có tên tương tự không tự cung cấp lớp JVM đó.

| Phụ thuộc | Có thể cần ở đâu? | Câu hỏi cần kiểm tra |
|---|---|---|
| Module Python dùng chỉ ở driver | Process Python của driver | Runtime đã tải đúng revision chưa? |
| Module Python được UDF/map task dùng | Driver khi xây/serialize và Python worker khi chạy, theo cách gọi | Worker có module cùng hợp đồng không? |
| Thư viện Python có native code | Các process dùng thư viện, với OS/ABI phù hợp | Artifact có tương thích kiến trúc và interpreter không? |
| Connector/JAR JVM | Classpath driver và/hoặc executor theo connector | Spark/Scala/JDK/transitive dependency có phù hợp không? |
| Tệp cấu hình/lookup nhỏ | Nơi đọc tệp trong code | Tệp đã được phân phối và tìm bằng API đúng chưa? |
| Nguồn dữ liệu/secret | Identity và runtime được phép truy cập | Network/quyền/cơ chế credential có hiệu lực không? |

Không phải mọi thư viện đều cần được cài ở mọi nơi. Cần biết phần mã nào thực sự chạy ở process nào. Nhưng nếu chưa kiểm thử đường executor, không được nâng kết luận import driver thành bằng chứng mọi task có đủ dependency.

### 7.2 Bản mã được serialize không thay mọi môi trường cần thiết

Spark có thể serialize hàm và dữ liệu cần để gửi task. Việc đó không tự đóng gói mọi shared library, JAR, interpreter hoặc resource file mà hàm sẽ import/mở khi chạy. Một closure còn có thể vô tình kéo theo đối tượng không serialize được hoặc trạng thái chỉ hợp lệ tại driver.

Không giữ SparkSession, connection đang mở hoặc một client driver-only trong closure rồi mong task dùng lại như cùng process. Thiết kế hàm task với input/output rõ, khởi tạo tài nguyên ngoài khi thật sự cần theo hợp đồng lifecycle/retry riêng và tránh gửi bí mật qua dữ liệu serialized ngoài cơ chế được quản lý.

Với biểu thức Spark SQL tích hợp sẵn, nhiều phép tính có thể thực hiện trong engine mà không cần một UDF Python cho từng dòng. Chọn native expression khi nó đáp ứng ngữ nghĩa và mục tiêu; không tạo thêm dependency Python chỉ để làm một phép trừ hoặc lọc đơn giản đã có.

## 8. Phân phối mã Python

### 8.1 `--py-files` dành cho các dạng mã được hỗ trợ

Với Spark submit cổ điển, `--py-files` phân phối các artifact Python được hỗ trợ như `.py`, `.zip`, `.egg` cho application. Một gói mã Python thuần có thể được đóng thành zip có cấu trúc import đúng; chỉ đổi đuôi một thư mục không tạo package hợp lệ. Nguồn đối chiếu là [Submitting Applications](https://spark.apache.org/docs/3.5.6/submitting-applications.html).

Ví dụ lệnh POSIX minh họa trên một môi trường YARN giả định, chưa thực thi:

```sh
spark-submit \
  --master yarn \
  --deploy-mode cluster \
  --properties-file conf/qa-r91.properties \
  --py-files dist/orders_logic-r91.zip \
  --files conf/business-r91.json \
  dist/main-r91.py \
  --input-snapshot S91
```

Các đường dẫn chỉ là thành phần của một release ví dụ, chưa được tạo trong bài. Cần kiểm tra quyền truy cập và cơ chế upload/phân phối của deployment thực tế. Cờ Spark đặt trước application script, còn `--input-snapshot` sau script là tham số mà mã `main-r91.py` phải tự parse/kiểm tra; Spark không tự hiểu nó thành một nguồn snapshot.

Lệnh không cung cấp số executor, quyền catalog hoặc nội dung properties; nó không phải một bản triển khai hoàn chỉnh. YARN/cluster chỉ là một ngữ cảnh được nêu rõ để minh họa, không thay thế cấu hình của Kubernetes, standalone hoặc notebook service.

### 8.2 Wheel và native dependency cần cách khác phù hợp

Không mặc định ném một wheel hoặc toàn bộ môi trường native vào `--py-files` sẽ cài và liên kết được nó trên worker. Python Package Management của PySpark nêu các lựa chọn như môi trường đóng gói và những giới hạn của cơ chế phân phối mã thuần. Xem [Python Package Management](https://spark.apache.org/docs/3.5.6/api/python/user_guide/python_packaging.html).

Các cách triển khai có thể gồm image đã cài dependency, cơ chế môi trường của dịch vụ, archive môi trường được chuẩn bị bằng công cụ thích hợp hoặc một dạng artifact Python khác được nền tảng hỗ trợ. Cần chọn theo cluster manager, OS, interpreter và thư viện có native code.

Một archive môi trường không tự là portable qua mọi máy. Venv có thể dựa vào interpreter ở đường dẫn tương ứng; native wheel có ABI/kiến trúc; thư viện hệ thống bên ngoài Python có thể vẫn cần tồn tại. PEX và các dạng bundle cũng có điều kiện riêng. Không gọi một file archive là “môi trường hoàn toàn độc lập” khi chưa kiểm tra các giả định đó.

### 8.3 Interpreter phải được chọn trước khi worker cần nó

Runtime cần biết interpreter Python nào cho driver và worker theo các cấu hình/biến mà phiên bản/deployment hỗ trợ. Đường dẫn có trên máy submit chưa chắc có trong container driver cluster mode; một alias giải nén archive cũng cần được dùng đúng từ working directory thực tế.

Không đặt biến dành cho driver bằng một đường dẫn local laptop rồi mong driver remote có cùng đường dẫn. Cũng không dùng `spark.conf.set()` trong một cell để hứa thay interpreter của những Python worker đã được khởi tạo. Cách thay môi trường đáng tin cậy thường là chuẩn bị bộ mới và khởi chạy đúng runtime mới theo dịch vụ, với kiểm tra trước phát hành.

Yêu cầu phiên bản Python phù hợp giữa các thành phần cần được đối chiếu theo Spark đang dùng. Nếu Spark tự cung cấp PySpark ở runtime, không cài thêm một bản PySpark tùy ý trong môi trường ứng dụng rồi để client/server hoặc Python/JVM lệch giao thức.

### 8.4 Tránh cài động không kiểm soát trong task

Gọi pip install trong mỗi task vừa thêm tải/network vừa có thể làm các worker nhìn các phiên bản khác nhau. Một task retry còn có thể lặp việc cài hoặc dùng một trạng thái chỉ có một phần.

Cài dependency là bước build/provision release theo quy trình phù hợp, không phải một phép biến đổi dữ liệu trên từng partition. Nếu dịch vụ hỗ trợ notebook-scoped package, vẫn cần hiểu phạm vi cài, cách restart, sự tương thích driver/worker và cách chuyển nó thành bộ job production có thể tái hiện.

## 9. Phụ thuộc JVM, connector và table format

### 9.1 `--jars` và `--packages` có vai trò khác nhau

`--jars` chỉ định các JAR để phân phối theo cơ chế submit. `--packages` dùng các tọa độ package/Maven để resolve artifact và dependency theo các repository/cấu hình được chỉ định. Cần hiểu nội dung thực đã tải, không chỉ một chuỗi tọa độ.

Một tọa độ thường có dạng:

```text
group_id:artifact_id:version
```

Nếu artifact có hậu tố Scala binary version, ví dụ `_2.12` hay `_2.13`, nó là phần cần phù hợp với runtime thực tế, không phải tên trang trí. Spark version, Scala binary version, JDK, Hadoop/cloud client và connector/table format là các trục tương thích khác nhau; một dependency resolve thành công chưa chứng minh các API runtime khớp nhau.

Bài không đưa một tọa độ connector giả làm bộ được khuyến nghị. Khi triển khai, chọn artifact được nhà cung cấp/maintainer hỗ trợ cho bộ runtime đã định và kiểm thử các đường đọc/ghi thực sự cần dùng.

### 9.2 `--files` không tự thêm driver class

Phân phối một JAR như một file dữ liệu hoặc cài một Python wheel không tự đặt JVM class đó vào classpath ở nơi cần. Tương tự, phân phối JSON qua files không làm Spark tự đọc và áp mọi key như SparkConf.

Với file đã được Spark phân phối, mã có thể dùng API như `SparkFiles.get` để tìm đường dẫn local theo cơ chế tương ứng. Không hard-code working directory hoặc đường dẫn máy submit vào UDF rồi mong mọi executor truy cập được.

Cũng cần phân biệt một JAR có mặt trên đĩa với một lớp đã được classloader chọn. Hai bản JAR cùng chứa tên lớp có thể làm thứ tự classpath quyết định bản được tải và gây lỗi khó đoán.

### 9.3 Assembly JAR cần xét dependency do runtime cung cấp

Với ứng dụng JVM đóng gói assembly, Spark/Hadoop thường được đánh dấu theo phạm vi provided khi runtime đã cung cấp chúng, theo hướng dẫn build/submit tương ứng. Đóng trùng cả một bộ Spark khác vào artifact có thể làm classpath xung đột.

Những thư viện JVM chung như JSON, HTTP client hoặc cloud SDK có thể được connector kéo bắc cầu. Cần xem dependency tree và version resolved. Shading/exclusion là một kỹ thuật build có mục tiêu cụ thể, không phải cách thêm tùy ý tới khi lỗi biến mất; phải kiểm thử lớp/đường kết nối liên quan sau điều chỉnh.

Lỗi `ClassNotFoundException` thường hướng tới lớp không tìm thấy hoặc không được nạp ở nơi cần. `NoSuchMethodError` có thể gợi ý lớp được tìm thấy nhưng phiên bản/API không phù hợp. Đây là hướng điều tra, chưa là kết luận chắc về một dependency duy nhất khi chưa đọc stack trace/classpath thực tế.

### 9.4 Extension và catalog cần được chuẩn bị đúng thời điểm

Một số table format/connector yêu cầu Spark SQL extension hoặc catalog plugin bên cạnh JAR. Có JAR mà thiếu cấu hình có thể không đủ; có chuỗi cấu hình class mà thiếu JAR cũng có thể lỗi khi khởi tạo hoặc khi query chạm tính năng.

Những cấu hình khởi tạo/static cần được đặt trước session state liên quan. `getOrCreate()` dùng lại phiên đã khởi tạo không tự retrofit mọi extension mới. Sau thay đổi bộ JAR/extension, một application mới có thể cần thiết để có classloader và trạng thái khởi tạo rõ ràng.

Catalog name còn phải resolve tới đúng environment/warehouse/storage/principal. Một session mới không tự tạo catalog QA riêng, và cùng tên bảng không chứng minh cùng namespace qua các session hoặc môi trường.

## 10. Tính tái lập của bộ ứng dụng

### 10.1 Pin phiên bản không chỉ là một con số trực tiếp

Một đơn vị phát hành cần định danh:

- Revision mã chính, module nội bộ và các artifact kèm theo.
- Spark distribution/runtime thực tế, PySpark client nếu có, Python/JDK/Scala liên quan.
- Dependency trực tiếp và bắc cầu với version/source/hash hoặc cơ chế khóa phù hợp.
- Image digest hoặc định danh môi trường bất biến khi áp dụng.
- Cấu hình khởi động, SQL semantic config, catalog và source/sink options không chứa bí mật.
- Snapshot/cutoff và tham số nghiệp vụ của lần chạy.

Tên `orders_logic-r91.zip` không tự bảo đảm nội dung đúng R91 nếu file có thể bị ghi đè. Một tag image mutable cũng không xác định duy nhất môi trường. Cần checksum/digest được gắn với nguồn release tin cậy và hồ sơ build.

Một lock Python không pin JAR Maven; một danh sách JAR không pin thư viện native trong image; properties file không pin snapshot dữ liệu. Cần quản lý từng lớp thuộc ứng dụng, không dùng một loại lock làm bằng chứng cho tất cả.

### 10.2 Tải từ repository phải có đường vận hành rõ

Resolve package lúc submit có thể phụ thuộc network, repository, credential, cache và trạng thái artifact. Nếu production cần chạy khi không có internet, cần mirror/cache/artifact repository hoặc image đã chuẩn bị theo chính sách thực tế.

Không chép credential repository vào tọa độ, script hoặc command log tùy ý. Dùng cơ chế xác thực phù hợp với công cụ và hệ thống secret của runtime. Checksum giúp phát hiện nội dung đổi so với giá trị tin cậy, nhưng checksum do cùng nguồn không tin cậy tự cung cấp không tự tạo tính xác thực.

Tránh dựa vào nhánh Git mutable, URL không version hoặc nhãn latest nếu mục tiêu là triển khai đúng bộ đã kiểm thử. Một release cần được tạo/cố định có chủ đích, không tự đổi các dependency trong lúc job dữ liệu khởi động.

### 10.3 Không hot-swap thư viện đã được nạp rồi coi session sạch

Thêm file hoặc JAR động có thể có API hỗ trợ cho một số trường hợp, nhưng không tự thay mọi module Python đã import trong process/worker tái dùng hoặc mọi JVM class đã được nạp. Session mới vẫn chia sẻ context/runtime nên không là một classloader/interpreter isolation chung.

Nếu cần đổi dependency quan trọng, chuẩn bị application/environment mới có kiểm tra thường dễ giải thích hơn một chuỗi cài lại và reload trong notebook lâu sống. Khi dịch vụ cung cấp cơ chế restart, dùng đúng cơ chế đó và xác minh runtime sau restart; không suy rằng biến tên spark mới đồng nghĩa thư viện mới đã có hiệu lực.

## 11. Kiểm tra dependency trên đường thực thi thật

### 11.1 Import driver là bước đầu

Một kiểm tra driver có thể xác nhận phiên bản thư viện và import path trong môi trường đó. Nó chưa kiểm tra executor import, native symbol, serialization, network identity hoặc quyền đọc nguồn.

Cần một smoke test nhỏ dùng đúng API sẽ dùng trong pipeline: một UDF thật nếu có UDF, một lượt đọc connector bằng credential được cấp, hoặc một ghi/đọc lại trong namespace thử phù hợp khi cần kiểm tra sink. Không chạy full data chỉ để chứng minh import, cũng không dùng `spark.range(1).count()` làm bằng chứng một package chưa hề được gọi đã hoạt động.

### 11.2 Một probe Python worker có phạm vi rõ

Ví dụ dưới đây chỉ phù hợp PySpark cổ điển có SparkContext `sc`, và giả định package học tập `orders_logic` công bố `__version__`. Nó chưa thực thi:

```python
def inspect_worker(iterator):
    import sys
    import orders_logic

    row_count = sum(1 for _ in iterator)
    yield (
        row_count,
        tuple(sys.version_info[:3]),
        orders_logic.__version__,
    )


probe = sc.parallelize(range(4), 4).mapPartitions(inspect_worker).collect()
```

Probe gọi import ở worker của các task thực sự chạy và trả một bản ghi nhỏ cho mỗi partition. Nếu không import được, đường đó sẽ báo lỗi thay vì một số liệu pass giả. Nó không bảo đảm đã chạy trên mọi executor hoặc mọi node: scheduler có thể đặt nhiều task trên cùng executor, số executor có thể đổi và worker được tái dùng.

Muốn chứng nhận toàn bộ fleet hoặc image, cần cơ chế inventory/kiểm tra triển khai tương ứng và bằng chứng phân phối artifact. Probe ứng dụng hỗ trợ một đường thực thi được quan sát, không thay hệ thống quản lý môi trường.

### 11.3 Kiểm tra tính đúng sau khi dependency đã tải

Một package import được nhưng hàm net đổi chính sách null hoặc connector đổi cách đọc timestamp vẫn có thể làm dữ liệu sai. Với S91, cần kiểm tra event instant, event_day, status và tổng ngày đúng theo UTC của hợp đồng, không chỉ version string.

Nếu baseline/candidate so sánh dependency, dùng cùng snapshot/mã và namespace tách biệt. Chạy một lần trên bảng mới không bao quát cập nhật incremental, schema change hoặc snapshot lịch sử. Chọn những đường có trạng thái mà ứng dụng thật dùng và giữ phạm vi kết luận đúng bằng chứng.
## 12. Trạng thái phiên lâu sống và các request dùng chung

### 12.1 Một cell có thể để lại cấu hình cho cell sau

Notebook thường chạy không hoàn toàn theo thứ tự đọc từ trên xuống. Một cell đổi timezone hoặc đăng ký UDF, sau đó người dùng chỉ chạy lại cell tính mart, có thể khiến kết quả phụ thuộc trạng thái phiên trước đó chứ không chỉ nội dung cell hiện tại.

Cần một bước khởi tạo có thể kiểm tra lại, đặt rõ cấu hình semantic và đăng ký đúng phiên bản hàm/view mà công việc cần. Tuy vậy, “chạy lại cell bootstrap” không thay thế restart khi thay classpath, interpreter hoặc cấu hình đã chốt lúc process khởi động.

Một notebook có kết quả đúng sau nhiều thao tác tay cần được chuyển thành một entrypoint có thứ tự khởi tạo, dependency và tham số rõ trước khi dùng như batch job. Không coi trạng thái ẩn của notebook cá nhân là một phần mặc định của môi trường production.

### 12.2 `try/finally` khôi phục cấu hình không phải mutex

Giả sử hai request cùng dùng một session:

```text
A đọc timezone gốc UTC
A đổi timezone thành America/Los_Angeles
B xây query tưởng session vẫn UTC
A khôi phục UTC trong finally
B thực thi query đã được tạo trong trạng thái không như kỳ vọng
```

A đã khôi phục cuối cùng nhưng B vẫn có thể bị tác động. Tình huống còn phụ thuộc thời điểm biểu thức/kế hoạch được phân tích, nên không dùng nó để dự đoán mọi kết quả chính xác; nó chứng minh việc sửa một trạng thái dùng chung cần protocol đồng thời phù hợp.

Hai request có thể dùng session state riêng cho SQLConf/temp view theo phạm vi newSession, cấu hình rõ từng session và tạo kế hoạch trong đúng session. Nếu buộc dùng chung session mutable, cần cơ chế tuần tự hóa đủ phạm vi và không để DataFrame lazy cần trạng thái đó thoát ra ngoài vùng được bảo vệ.

Không mặc định `newSession()` bảo vệ mọi dữ liệu đầu ra: hai session vẫn có thể cùng overwrite một bảng bền vững hoặc cùng gọi clearCache. Phân tách session SQL và điều phối writer/resource là các lớp riêng.

### 12.3 Active/default session cần được dùng có chủ đích

Một số API hoặc thư viện có thể tìm active/default session thay vì nhận một session tường minh. Trong ứng dụng nhiều request/luồng, cần biết chúng lấy session nào và cách truyền ngữ cảnh mà runtime hỗ trợ.

Ưu tiên interface nhận session hoặc DataFrame có scope rõ cho phần nghiệp vụ. Đừng dựa vào một biến global `spark` được thay qua lại để chuyển environment. Một closure dùng biến global cũng không bảo đảm worker sẽ hiểu cùng session driver theo ý người viết.

Với dịch vụ quản lý multi-user, cơ chế session, credential passthrough và isolation có thể do nền tảng bổ sung. Hãy xác minh hợp đồng dịch vụ; không suy từ newSession của PySpark cổ điển rằng mọi user tự có quyền, tài nguyên hoặc classpath riêng.

### 12.4 Dọn đúng tài nguyên mà công việc sở hữu

Một công việc có thể cần drop local temp view riêng, unpersist dữ liệu riêng, dừng streaming query riêng hoặc đóng client ngoài do nó tạo. Không dùng stop application hoặc clear mọi cache như một cách dọn chung nếu còn request khác dựa vào context đó.

Cần biết view/cache/query nào có vòng đời dài hơn request. Với table cache chia sẻ, một thao tác xóa toàn bộ cache có thể làm request khác phải tính lại, ảnh hưởng tải dù dữ liệu bền vững không bị xóa. Với output, cleanup path/schema là một thao tác dữ liệu cần kiểm tra đích và registry ownership phù hợp.

Nếu ứng dụng thật sự sở hữu cả context, nó có thể dừng sau khi action/commit/validation cần thiết hoàn tất và không còn công việc phải tiếp tục. Một DataFrame lazy trả về từ hàm không có nghĩa dữ liệu đã tồn tại để caller dùng sau context stop.

## 13. Cấu hình catalog, filesystem và bí mật

### 13.1 Cùng tên bảng có thể resolve khác nhau

Current catalog/namespace, local temp view và persistent table có thể ảnh hưởng cách một tên không được qualify được giải quyết. Một view tạm vô tình cùng tên bảng có thể khiến query đọc một nguồn khác với ý người viết.

Với những đầu vào/đầu ra quan trọng, dùng tên đã được xác định theo cấp catalog/namespace phù hợp và xác minh relation/location/principal thực tế. Không hard-code tên ba phần của một nền tảng rồi áp như cú pháp chung cho mọi catalog; chọn đúng khả năng runtime.

Một đường dẫn tương đối có thể resolve theo working directory của driver/container khác với máy submit. Một path local của driver cũng không tự được mọi executor nhìn thấy. Dữ liệu dùng chung cần storage hoặc cơ chế phân phối đúng, với quyền/network có hiệu lực ở nơi thao tác chạy.

### 13.2 Session mới không là môi trường QA mới

Nếu session U và L cùng principal/catalog/storage, chúng vẫn có thể thấy cùng bảng và có cùng khả năng ghi theo quyền được cấp. Để thử dependency hoặc cấu hình trong QA, cần namespace/path, credential và compute phù hợp ngoài việc tạo session.

Một identity có quyền rộng vẫn có thể ghi production qua một tên qualify đầy đủ, dù current namespace là dev. Ranh giới dữ liệu cần được thực thi ở nền tảng và đường điều phối, không chỉ một giá trị cấu hình trong phiên.

Với lakehouse, hai catalog entry khác nhau có thể trỏ một location vật lý. Cần xét mapping metadata-storage, table format và quyền truy cập trực tiếp file khi đánh giá mức tách. Tên session/application mới không tự tạo bản sao dữ liệu.

### 13.3 Không đưa secret vào hồ sơ cấu hình công khai

Cấu hình kết nối có thể chứa password/token, URL hoặc thông tin xác thực của storage/repository. Dùng secret manager, identity của workload hoặc cơ chế credential mà nền tảng hỗ trợ theo thiết kế, rồi chỉ log những thuộc tính cần cho truy vết mà không lộ giá trị bí mật.

Cơ chế redaction của Spark/dịch vụ là một lớp giảm lộ trong một số ngữ cảnh, không phải lời bảo đảm rằng mọi print, exception, UDF closure hoặc custom logger đều che đúng. Không tự in toàn bộ dict cấu hình hoặc toàn bộ process environment để tìm một lỗi thiếu key.

Các tệp qua `--files`/archive là artifact được phân phối theo quyền của deployment. Đừng gộp credential sống lâu vào zip mã nguồn rồi coi đó là một file cấu hình vô hại. Bộ release nên chứa tham chiếu/cấu hình không bí mật; secret được cấp tại runtime bằng đường được quản lý.

## 14. Ghi nhận cấu hình đã có hiệu lực

### 14.1 Đọc đúng lớp, không lấy một nguồn thay tất cả

`spark.sparkContext.getConf()` trong mô hình cổ điển giúp quan sát SparkConf của context, còn `spark.conf` là điểm đọc cấu hình SQL/runtime của session. Những thay đổi runtime SQL không nên được tìm chỉ ở một snapshot SparkConf rồi kết luận chúng chưa có.

Environment tab/log khởi động hỗ trợ xác minh cấu hình submit/application theo thông tin runtime lưu; cấu hình SQL của session và tùy chọn source/sink cần được giữ thêm nếu chúng không được biểu diễn đầy đủ ở cùng chỗ. Một key vắng khỏi bản dump không tự đủ kết luận mọi lớp đang dùng giá trị nào.

Với tài nguyên, đối chiếu process/cluster thực tế: driver heap, executor đang được cấp, resource profile và dynamic allocation. Một số lượng yêu cầu trong config chưa chứng minh đã có ngần ấy executor đang active tại thời điểm action chạy.

### 14.2 Một hồ sơ chạy do ứng dụng quản lý

Bản ghi học tập sau chỉ mô tả mục tiêu, không tuyên bố đã chạy:

```yaml
run_id: training-run-91
revision: R91
input_snapshot: S91
runtime_reference: pending_exact_runtime_inventory
application_id: pending_submission
session_contract:
  timezone: UTC
  timestamp_type: TIMESTAMP_LTZ
  ansi_enabled: true
dependency_bundle: pending_verified_artifact_digests
expected_fixture:
  fact_rows: 4
  fact_net: 280
  completed_orders: 3
  completed_net: 240
validation_status: NOT_EXECUTED
```

Đây là một schema do bài tự đặt, không phải file Spark tự đọc hoặc artifact tự sinh. Khi vận hành thật, thay các placeholder bằng dữ liệu quan sát từ đúng attempt, giữ digest/revision/schema/cấu hình đã resolve và các đường bằng chứng tương ứng.

Nếu thay dependency, config hoặc snapshot, đó là một bộ điều kiện mới cần định danh. Không ghi đè bản chạy cũ bằng giá trị cuối cùng rồi mất thông tin về attempt đã fail. Cùng run_id nghiệp vụ có thể có nhiều application/attempt; mapping cần đủ để điều tra.

### 14.3 Gắn kết quả với đúng session contract

Với S91, một báo cáo chỉ ghi total net 240 sẽ không cho biết đã nhóm ngày UTC hay Los Angeles. Cần giữ ít nhất hợp đồng timezone/timestamp và các kiểm tra theo khóa ngày, hoặc lineage tương ứng tới output đã chấp nhận.

Package version string cũng chưa đủ nếu artifact có thể bị thay nội dung hoặc runtime dùng một import path khác. Hồ sơ build/deploy kết hợp với probe đường thực thi giúp thu hẹp vấn đề; không nên tự xem một chuỗi `__version__` là bằng chứng xác thực toàn bộ môi trường.

## 15. Chẩn đoán lỗi theo lớp

| Biểu hiện | Các câu hỏi đầu tiên | Cách xử lý cần tránh |
|---|---|---|
| Builder được gọi nhưng tài nguyên không đổi | Có dùng lại context không, config thuộc deployment hay SQL runtime? | Gọi getOrCreate thêm nhiều lần như một lệnh restart |
| Static config không chỉnh được | Trạng thái SQL/process đã khởi tạo chưa, runtime yêu cầu đặt ở đâu? | Bắt exception rồi tiếp tục như đã áp dụng |
| `ModuleNotFoundError` ở task | Worker có artifact/interpreter đúng không, package cần native dependency không? | Chỉ cài ở notebook rồi kết luận executor đã đủ |
| JAR/class không tìm thấy | Artifact có đúng classpath nơi cần, coordinate và Scala binary phù hợp không? | Phân phối JAR qua files rồi mong nó tự vào classpath |
| API JVM không khớp | Có nhiều bản class/transitive dependency xung đột không? | Chồng thêm nhiều JAR cho đến khi đổi message |
| Tổng tiền bằng nhưng mart theo ngày khác | Timezone/timestamp semantics/schema parse và snapshot có giống không? | Chỉ so grand total rồi gán tương đương |
| Cell chạy riêng lỗi nhưng chạy sau cell khác thì đạt | Có state/session/temp view/UDF/config ẩn không? | Đưa notebook vào production mà không có bootstrap rõ |
| Một request stop làm request khác lỗi | Các session có chia sẻ context và ownership là gì? | Đặt stop trong mọi helper để dọn tài nguyên |
| Job chạy local đạt nhưng cluster lỗi | Code/dependency/path/identity có được phân phối đúng không? | Coi local mode là chứng nhận môi trường phân tán |

Bảng là hướng điều tra. Cần thông báo/stack trace, phiên bản và trạng thái thực tế để kết luận nguyên nhân. Một lỗi driver tổng hợp sau task failure có thể che nguyên nhân worker; đừng chỉ đọc dòng cuối rồi nâng cấp ngẫu nhiên mọi package.

### 15.1 Giữ bằng chứng trước khi restart

Restart có thể là bước phù hợp khi cần process mới, nhưng cũng làm mất một số trạng thái phục vụ điều tra. Trước khi restart, giữ thông tin application/attempt, config không bí mật cần thiết, log và artifact/đường truy vấn liên quan theo quyền.

Đừng giữ một environment hỏng bằng mọi giá; mục tiêu là thu đủ dữ kiện để sửa và tái hiện. Một chuỗi cài lại trong notebook mà không ghi diff sẽ làm khó biết phiên bản nào từng tạo kết quả nào.

### 15.2 Sửa đúng nơi tạo lỗi

Thiếu module ở executor cần đường phân phối/môi trường đúng, không chỉ một try/except đổi kết quả thành null. Lỗi cast theo ANSI cần policy dữ liệu và kiểm tra đầu vào, không tự tắt ANSI toàn application. Static config cần runtime mới phù hợp, không một session có tên khác.

Nếu lỗi là quyền hoặc network, thêm dependency có thể không giúp. Nếu lỗi là ABI/JDK/Scala, đổi timezone không liên quan. Phân loại lớp trước giúp tránh thay nhiều yếu tố rồi không biết vì sao candidate mới có vẻ hoạt động.

## 16. Quy trình chuẩn bị một ứng dụng Spark có thể vận hành

### Bước 1: Xác định ai sở hữu runtime

Ứng dụng tự tạo context hay nhận session do dịch vụ/framework cấp? Ai được phép restart/stop? Có nhiều request/session cùng context không? Ghi quyền và vòng đời trước khi thêm cleanup tự động.

### Bước 2: Lập hợp đồng cấu hình

Tách deployment, static/session initialization, runtime SQL, source/sink options và tham số nghiệp vụ. Chọn giá trị semantic tường minh và kiểm tra runtime hỗ trợ. Ghi nguồn và thời điểm áp dụng, không chỉ một danh sách key/value.

### Bước 3: Chuẩn bị dependency bundle

Pin/định danh mã Python, JAR/connector, native environment, artifact cấu hình và dependency bắc cầu theo công cụ thích hợp. Kiểm tra Spark/Scala/JDK/Python/OS/table format liên quan. Chuẩn bị credential/repository/network qua đường được quản lý.

### Bước 4: Khởi động hoặc lấy đúng session

Nếu application sở hữu việc tạo mới, áp cấu hình khởi tạo trước thời điểm cần. Nếu nhận session có sẵn, xác minh điều kiện thay vì giả định builder sẽ sửa mọi thứ. Với newSession, thiết lập các SQLConf cần dùng trên chính phiên đó và giữ tên view/query rõ scope.

### Bước 5: Kiểm tra giá trị đã resolve và đường executor

Ghi allowlist không bí mật, đối chiếu tài nguyên thực tế và chạy smoke test đúng thư viện/connector sẽ dùng. Biết probe đã quan sát những worker nào và giới hạn bao phủ; không gọi một import driver là chứng nhận phân tán.

### Bước 6: Kiểm tra dữ liệu và hành vi có trạng thái

Dùng fixture có oracle, gồm biên thời gian/null/cast phù hợp. Với S91, kiểm tra mart UTC theo từng ngày, không chỉ tổng. Nếu ứng dụng dùng incremental, snapshot, streaming checkpoint hoặc schema migration, cần kế hoạch tương ứng cho các đường đó.

### Bước 7: Phát hành bộ đã kiểm tra

Runtime production phải dùng đúng artifact/config/dependency đã được chấp nhận, với môi trường/namespace/identity phù hợp. Không chạy resolve latest hoặc cài tay một phiên bản khác ngay lúc deploy rồi coi vẫn là cùng bộ thử nghiệm.

### Bước 8: Quan sát và kết thúc đúng ownership

Theo dõi application, job/query và validation, giữ hồ sơ theo attempt. Chủ sở hữu application dừng context khi không còn công việc cần thiết; borrower chỉ dọn tài nguyên trong scope của mình. Quản lý output, checkpoint và bản giữ theo vòng đời dữ liệu, không suy chúng tự được dọn khi session biến mất.

## 17. Thay đổi runtime và kế hoạch quay lui

Nâng Spark, connector hoặc package cần một environment candidate riêng khi khả thi, cùng dữ liệu/mã để so sánh và output tách biệt. Chú ý thay đổi default, static config, dependency bắc cầu và metadata schema mà hệ thống giám sát đọc.

Nếu candidate đã ghi dữ liệu production, khôi phục image/package cũ không tự khôi phục bảng, schema, checkpoint hoặc lịch sử snapshot. Phải biết thao tác nào đã commit, baseline có đọc/ghi trạng thái mới được không và nguồn/bản giữ nào có thể phục hồi.

Một restart session/application có thể làm sạch lớp runtime cho bộ mới, nhưng không rollback object storage/catalog. Một session mới dùng chung context còn có thể không làm sạch classloader/Python worker theo cách cần cho upgrade. Kế hoạch phải phân biệt khôi phục compute, cấu hình, dependency và dữ liệu.

Với dịch vụ được quản lý, khả năng chọn runtime cũ có thể giới hạn theo sản phẩm/vòng đời. Không hứa rollback về một bản không còn sẵn; kiểm tra đường phục hồi trước phát hành theo phạm vi nhiệm vụ thực tế.

## 18. Bài tập tự thực hành

Các bài dùng S91/R91 và mô hình Spark cổ điển đã nêu, trừ tình huống độc lập được ghi rõ. Không cần khởi động Spark, cài dependency hoặc thực thi Python để trả lời. Những code/lệnh trong bài vẫn là minh họa chưa chạy.

### Bài 1: Session mới có phải application mới?

Một notebook có session A. Người dùng tạo B bằng `A.newSession()`, đổi timezone ở B, rồi gọi `B.stop()` khi xong. Họ cho rằng A chắc chắn không bị ảnh hưởng vì B là session mới.

Hãy phân biệt những trạng thái riêng và chia sẻ của A/B. Có đủ cơ sở gọi B một application hoặc một môi trường bảo mật mới không? Tác động stop cần được hiểu thế nào theo mô hình bài?

### Bài 2: Builder và driver memory

Driver client mode đã chạy với bộ nhớ được cấp lúc submit. Một helper gọi builder, đặt driver memory lớn hơn rồi getOrCreate. Session/context cũ được dùng lại.

Có thể kết luận heap driver đã tăng đúng giá trị helper không? Cần đặt yêu cầu ở đâu và kiểm tra bằng chứng nào? Nếu chỉ muốn đổi timezone cho query mới, câu hỏi đó khác cấu hình driver memory ra sao?

### Bài 3: Tính mart S91

Tính fact row count/net và COMPLETED count/net. Cho biết hai dòng mart ở session U và session L.

Một dashboard chỉ so tổng 240 của hai mart đã đủ xác nhận job dùng UTC đúng hợp đồng chưa? Order nào làm khác biệt xuất hiện ở ngày 2026-08-31 của L?

### Bài 4: ANSI và cột chưa được tính

Một DataFrame có cột cast `amount_text` sang int, dữ liệu gồm `"12"`, `"bad"`, null. Người viết mới tạo kế hoạch rồi chạy một action chỉ đếm dòng, kết quả không báo lỗi. Họ cho rằng ANSI đã kiểm tra mọi phép cast.

Kết luận đó thiếu gì? Theo ca học tập, muốn kiểm tra đường cast phải quan sát hành vi nào? Nếu policy yêu cầu fail dữ liệu sai, có nên tắt ANSI để job xanh rồi không theo dõi null phát sinh không?

### Bài 5: Import trên driver và worker

Notebook import package Python thuần thành công. Một UDF gọi package đó nhưng executor báo không tìm thấy module. Package chưa được đưa vào image hoặc py-files/môi trường worker.

Hai kết quả này có mâu thuẫn không? Nêu cách đóng gói/phân phối phù hợp cho mã Python thuần và lý do wheel/native dependency có thể cần cách khác. Một probe có bốn task đã chứng minh mọi executor/node trong cluster đều được kiểm tra chưa?

### Bài 6: Connector JVM bị đặt sai lớp

Một người đưa JDBC connector JAR qua `--files`, hoặc cài một wheel ở driver, rồi mong JVM class tự được tìm thấy trên mọi executor. Sau đó họ thêm nhiều bản JAR khác nhau mà không xem dependency tree.

Hãy phân biệt files, Python dependency và JAR/classpath. Những trục phiên bản nào cần kiểm tra khi dùng connector có hậu tố Scala binary? Vì sao thêm nhiều bản không phải một kế hoạch tương thích rõ ràng?

### Bài 7: Cấu hình dùng chung giữa request

A/B dùng cùng session. A đổi timezone tạm thời và khôi phục trong finally, trong lúc B tạo query. Không có mutex, session riêng hoặc version kế hoạch để phối hợp.

Finally có chứng minh B không bị ảnh hưởng không? Nêu một hướng tách session state và một hướng tuần tự hóa có điều kiện phù hợp. Vì sao newSession vẫn chưa bảo vệ hai writer cùng overwrite một bảng persistent?

### Bài 8: Bộ release có đủ tái lập không?

Release ghi tên `orders_logic-r91.zip`, một image tag `latest`, một coordinate connector không được lưu dependency resolved và file config có thể đổi sau deploy. Không có digest hoặc snapshot ID đầu vào.

Cần bổ sung những dữ kiện nào để biết bộ thực sự tạo output? Có phải một lock Python tự pin luôn JAR và dữ liệu nguồn không?

### Bài 9: Dọn session mượn từ framework

Một hàm thư viện nhận session của framework, tạo một DataFrame lazy, trả nó cho caller rồi stop session trong finally. Caller mới bắt đầu ghi result sau khi hàm trả về.

Có hai vấn đề vòng đời nào? Cần chia trách nhiệm giữa thư viện và entrypoint thế nào? Dừng session có tự xóa output đã commit hoặc rollback dữ liệu trước đó không?

## 19. Gợi ý tự đối chiếu

### Đáp án 1

A/B có SQLConf, local temp view và UDF registry riêng theo phạm vi API, nhưng chia sẻ SparkContext và table cache trong mô hình cổ điển. B không tự có executor, identity hoặc vùng storage bảo mật độc lập.

Stop ở B dừng context bên dưới, nên A dùng chung context có thể không còn thực thi được. Cần đúng chủ sở hữu vòng đời quyết định stop; dọn trạng thái riêng không đồng nghĩa dừng application. Với dịch vụ/client-server khác, cần đọc cơ chế lifecycle tương ứng thay vì suy nguyên trạng từ mô hình này.

### Đáp án 2

Không. Driver JVM đã chạy, getOrCreate dùng lại runtime không làm heap tự lớn lên. Đặt yêu cầu ở lớp submit/default/runtime trước khi driver khởi động theo deployment hỗ trợ, rồi kiểm tra process/tài nguyên thực tế và cấu hình khởi động.

Timezone thuộc lớp SQL session có thể chỉnh trong phạm vi/runtime được hỗ trợ cho query mới, cần đặt trước khi phân tích các biểu thức liên quan và xác minh trên đúng session. Việc nó chỉnh được không chứng minh driver memory cũng là một runtime SQL key có tác động tương tự.

### Đáp án 3

Fact có 4 dòng/net 280. COMPLETED có 3 đơn/net 240. U có ngày 2026-09-01 count 2/net 160 và ngày 2026-09-02 count 1/net 80. L có 2026-08-31 count 1/net 100 và 2026-09-01 count 2/net 140.

Grand total bằng nhau chưa kiểm tra khóa ngày. O1301 lúc 2026-09-01 00:30 UTC là 2026-08-31 17:30 tại Los Angeles theo tình huống, nên tạo dòng ngày 31/8 của L. Instant không đổi; cách lấy ngày cục bộ đã khác.

### Đáp án 4

Tạo kế hoạch chưa buộc đánh giá cột cast trên mọi dòng. Một count có thể không cần tính biểu thức cột đó theo tối ưu của kế hoạch, nên không đủ bằng chứng parse/cast đã được thử.

Cần action thật sự dùng cột cast và kiểm tra giá trị/lỗi trong môi trường thử của đúng cấu hình. Trong ca ANSI true được nêu, `"bad"` phải đi vào đường lỗi cast, còn `"12"` hợp lệ và null có nghĩa riêng. Không tắt policy để che dữ liệu sai; nếu chọn tolerant parse thì phải định nghĩa cách ly/null và kiểm tra chất lượng theo hợp đồng mới.

### Đáp án 5

Không mâu thuẫn: driver và Python worker là môi trường khác nhau. Mã Python thuần có thể được đóng gói/phân phối qua py-files được hỗ trợ hoặc image/môi trường được quản lý; wheel/native code còn cần cài/giải nén và ABI/interpreter/thư viện hệ thống phù hợp.

Bốn task không bảo đảm bốn executor hay mọi node đều đã chạy probe. Cần mapping thực thi và cơ chế inventory/provision tương ứng nếu mục tiêu là kiểm tra toàn fleet. Probe chỉ chứng minh những đường được quan sát đã thực sự gọi import/logic đó.

### Đáp án 6

Files phân phối tệp để code tìm/đọc; nó không tự đặt JVM class vào classpath. Python dependency phục vụ interpreter Python, còn connector JVM cần artifact/classloader tại driver/executor theo cách sử dụng.

Kiểm tra Spark/runtime, Scala binary, JDK, connector/table format nếu có và dependency bắc cầu liên quan. Nhiều JAR trùng lớp có thể làm bản được nạp phụ thuộc thứ tự classpath và gây API mismatch. Cần bộ dependency được resolve/định danh có chủ đích, không chồng bản tới khi message tạm biến mất.

### Đáp án 7

Không. Finally chỉ hỗ trợ khôi phục trạng thái sau đoạn A; B có thể đã tạo/phân tích query trong lúc cấu hình tạm có hiệu lực. Tạo session state riêng, đặt/xác minh cấu hình từng session và tạo DataFrame đúng session là một hướng.

Nếu dùng chung session, cần tuần tự hóa đủ đoạn tạo/thực hiện query phụ thuộc trạng thái, không để kế hoạch lazy thoát ngoài scope mà còn phụ thuộc điều kiện đó. NewSession vẫn chia sẻ context và có thể cùng quyền trên bảng persistent; writer conflict/publish cần protocol/quyền riêng ở lớp dữ liệu.

### Đáp án 8

Cần revision/checksum/digest của artifact mã và image, phiên bản Spark/Python/JDK/Scala cần thiết, dependency Python/JVM trực tiếp và bắc cầu đã resolve, cấu hình khởi động/session/source/sink không bí mật đã áp dụng, application/attempt và snapshot/cutoff/đích output.

Tên file hoặc latest không xác định nội dung bất biến. Lock Python không tự pin JAR, image native library hoặc snapshot nguồn. Hồ sơ phải nối các lớp đúng phạm vi, kèm bằng chứng cấu hình và kết quả thực tế.

### Đáp án 9

Thư viện đang stop một session/context mà nó chỉ mượn, có thể tác động các công việc khác. Đồng thời nó trả DataFrame lazy trước khi caller thực hiện action, nên dừng context có thể làm caller không thực thi được kế hoạch.

Thư viện dùng session được truyền và chỉ dọn tài nguyên đúng scope mình sở hữu; entrypoint/framework quản lý vòng đời application và bảo đảm action/validation/commit cần thiết hoàn tất trước stop. Stop compute không tự xóa output đã commit hoặc rollback mọi thao tác dữ liệu trước đó.

## 20. Giữ vòng đời, cấu hình và dependency thành một hợp đồng vận hành

Một ứng dụng Spark dễ vận hành khi biết ai tạo/dừng runtime, cấu hình nào phải có hiệu lực ở thời điểm nào và dependency nào cần ở process nào. Các giá trị quan trọng phải được xác minh trên môi trường thực tế, rồi gắn với snapshot và kết quả dữ liệu của đúng lần chạy.

SparkSession cung cấp ngữ cảnh SQL/DataFrame; SparkContext và deployment cung cấp nền thực thi; artifact và môi trường cung cấp mã cùng thư viện. Quản lý rõ các ranh giới đó giúp người vận hành phân biệt lỗi cấu hình, thiếu dependency, khác nghĩa dữ liệu và vấn đề vòng đời thay vì sửa ngẫu nhiên trong một phiên lâu sống.