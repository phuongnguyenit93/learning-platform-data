# Ngăn lộ dữ liệu trong log, tệp tạm và môi trường phát triển

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện những đường dữ liệu nhạy cảm có thể rò rỉ ngoài bảng đích chính thức: **log**, stack trace, sự kiện theo dõi, tệp tạm, bộ nhớ đệm, artifact xây dựng, notebook và môi trường phát triển.
2. Thiết kế chiến lược **ghi log an toàn theo danh sách cho phép (allowlist)**, vẫn đủ quan sát pipeline mà không ghi nội dung bản ghi hoặc bí mật xác thực.
3. Quản lý vòng đời dữ liệu tạm trong luồng ETL/ELT, batch, streaming, Spark và lakehouse: nơi lưu, quyền truy cập, mã hóa, thời gian tồn tại và dọn dẹp.
4. Phân biệt dữ liệu tổng hợp, dữ liệu đã che, dữ liệu giả lập và dữ liệu đã ẩn danh; chọn cách đưa dữ liệu vào môi trường phát triển theo mức độ rủi ro.
5. Thiết lập kiểm tra trước khi triển khai và quy trình xử lý khi phát hiện dữ liệu bị lộ qua một bề mặt phụ trợ.

Bài học thuộc chương **Bảo mật dữ liệu** của module **DATA_ENGINEERING**. Khi thiết kế kho dữ liệu/lakehouse, luồng thu thập và biến đổi batch hoặc thời gian thực, các công cụ dbt, Spark, hệ điều phối, catalog và DataOps tạo ra nhiều dữ liệu **ngoài kết quả nghiệp vụ**. Bảo vệ dữ liệu nguồn và bảng đích là cần thiết, nhưng chưa đủ nếu một bản ghi nhạy cảm vô tình nằm trong log executor hoặc notebook của môi trường thử nghiệm.

## 1. Xác định phạm vi dữ liệu và đường rò rỉ

### 1.1. Dữ liệu nào cần bảo vệ?

Giả sử pipeline `customer_orders` thu thập dữ liệu đơn hàng và tạo bảng tổng hợp doanh thu. Nguồn đầu vào gồm:

| Trường | Ví dụ minh họa | Tính chất | Nguyên tắc xử lý |
| --- | --- | --- | --- |
| `order_id` | `ORD-1001` | Định danh giao dịch; có thể liên kết với cá nhân | Ghi log có kiểm soát theo mục đích, ưu tiên ID run/batch |
| `customer_id` | `C-0721` | Định danh khách hàng, có thể truy ngược danh tính | Hạn chế log; không dùng làm nhãn metric có độ phân mảnh cao |
| `email` | `customer@example.invalid` | Thông tin liên hệ cá nhân | Không đưa vào log hoặc kết quả notebook công khai |
| `delivery_address` | `Địa chỉ giao hàng giả định` | Thông tin cá nhân có tính nhạy cảm | Không in ra stack trace, lỗi kiểm thử, bản dump |
| `payment_token` | `tok_demo_only` | Bí mật hoặc token có khả năng truy cập hệ thống thanh toán | Không log; bảo vệ và xoay vòng nếu lộ, tùy loại token |
| `amount_vnd` | `250000` | Dữ liệu giao dịch; có thể nhạy cảm tùy ngữ cảnh | Chỉ xuất thống kê cần thiết, tránh chi tiết từng đơn |
| `order_status` | `PAID` | Dữ liệu nghiệp vụ | Có thể tổng hợp theo trạng thái nếu không tiết lộ cá nhân |

Các giá trị trong bảng đều là **ví dụ giả lập**, không phải dữ liệu thật. Việc phân loại chính thức phụ thuộc hợp đồng dữ liệu, chính sách nội bộ và quy định áp dụng. Một ID trông có vẻ vô hại vẫn có thể trở thành dữ liệu cá nhân khi kết hợp với nguồn khác.

Đừng chỉ phân loại từng cột riêng lẻ: số liệu tổng hợp của nhóm chỉ có một hoặc hai người cũng có thể bộc lộ thông tin. Cần xem cả **khả năng liên kết** dữ liệu, quy mô tập bản ghi, quyền người nhận và mục đích sử dụng.

### 1.2. Dữ liệu đi ra khỏi tuyến chính thức như thế nào?

~~~mermaid
flowchart LR
    SRC["Nguồn: đơn hàng<br/>email, địa chỉ, tiền"] --> JOB["Spark / dbt / ETL<br/>biến đổi dữ liệu"]
    JOB --> OUT["Bảng đích<br/>đã kiểm soát truy cập"]
    JOB -. "Thông điệp lỗi, debug" .-> LOG["Log / trace<br/>scheduler, driver, executor"]
    JOB -. "Spill, shuffle, checkpoint" .-> TMP["Tệp tạm / cache<br/>node, volume, object storage"]
    JOB -. "Bản trích, kết quả truy vấn" .-> ART["Artifact / notebook<br/>CI, BI, môi trường dev"]
    LOG --> OBS["Hệ quan sát<br/>và lưu trữ log"]
    ART --> SH["Chia sẻ / tải xuống"]
~~~

Bảng đích có thể bị giới hạn truy cập, trong khi log, tệp tạm hoặc artifact bị đọc bởi **nhóm rộng hơn**, có **thời hạn lưu giữ khác**, hoặc bị **sao chép sang dịch vụ bên ngoài**. Vì vậy cần xác định các bề mặt chứa dữ liệu nhạy cảm ở **toàn bộ vòng đời pipeline**:

1. **Thu thập:** request/response HTTP, connector diagnostics, thông báo lỗi parse, bản ghi bị từ chối, dead-letter queue (DLQ).
2. **Xử lý:** `print`, `show`, `collect`, lỗi SQL, dataframe debug, Spark spill/shuffle, checkpoint, state store và cache.
3. **Điều phối:** stdout/stderr task, retry logs, tham số lệnh, template render, biến môi trường, dữ liệu trao đổi giữa các task.
4. **Kiểm thử và triển khai:** output CI, test fixture, artifact dbt, file báo cáo, notebook output, ảnh chụp màn hình, tệp export.
5. **Vận hành:** tracing, alert gửi qua chat/email, metric labels, log aggregation, query history và công cụ hỗ trợ sự cố.

**Nguyên tắc cốt lõi:** dữ liệu không trở nên an toàn chỉ vì nó “chỉ có trong log” hoặc “chỉ nằm trong thư mục tạm”. Mọi bản sao cần có mục đích, chủ sở hữu, quyền truy cập và chính sách vòng đời rõ ràng.

## 2. Ghi log hữu ích mà không ghi lộ dữ liệu

### 2.1. Ghi metadata thay cho payload

Trong pipeline, log phục vụ kiểm soát tiến độ, truy lỗi và đo độ tin cậy. Phần lớn sự cố có thể điều tra qua **mã sự kiện, job, run, stage, loại lỗi, số lượng và tham chiếu an toàn** mà không cần toàn bộ bản ghi.

| Không nên ghi | Nên ghi |
| --- | --- |
| Toàn bộ JSON request chứa `email`, `address`, `payment_token` | `event_code=INGEST_RECEIVED`, `run_id`, tên schema và số bản ghi |
| `print(df.show())` trên dataframe khách hàng | Schema đã rà soát, row count, tỷ lệ null đã tổng hợp |
| Giá trị bí mật trong thông báo “Connected with token=…” | Tên connection ID không nhạy cảm và trạng thái kết nối |
| `logger.exception(...)` tùy tiện với lỗi chứa payload | Mã lỗi đã phân loại; stack trace đưa vào kênh kiểm soát sau khi rà soát |
| Câu SQL chứa literal email/số thẻ trong query log | Tham chiếu `query_id` và SQL có tham số phù hợp |
| Nhãn metric `customer_id`/`email` | `pipeline`, `stage`, `status` thuộc tập nhãn hữu hạn |

**Allowlist mạnh hơn chỉ dựa vào che giấu chuỗi.** Với allowlist, ứng dụng chủ động quyết định những trường nào được ghi. Cơ chế redact dạng regex vẫn nên là lớp hỗ trợ ở nơi thu thập log, vì nó có thể bỏ sót định dạng mới, dữ liệu mã hóa/base64, URL query parameter, nested JSON hoặc giá trị trong stack trace.

Ví dụ Python sau dùng các trường log đã được lựa chọn trước. `run_id` phải là ID vận hành không được tạo từ email/token hoặc dữ liệu cá nhân:

~~~python
import logging

logger = logging.getLogger("data_engineering.orders")

def report_batch_success(run_id: str, rows_processed: int) -> None:
    # Chỉ dùng metadata đã được phân loại cho phép ghi log.
    logger.info(
        "event=orders_batch_completed run_id=%s rows_processed=%d",
        run_id,
        rows_processed,
    )

def report_batch_failure(run_id: str, error_code: str) -> None:
    # error_code lấy từ danh mục lỗi nội bộ cố định; không phải str(exception).
    logger.error(
        "event=orders_batch_failed run_id=%s error_code=%s",
        run_id,
        error_code,
    )
~~~

Trong ví dụ, `error_code` là một giá trị cố định như `SCHEMA_INVALID` hoặc `INPUT_UNAVAILABLE`, không chứa nội dung lỗi gốc. Khi framework tự ghi exception hoặc trace, cần kiểm tra **formatter, handler và middleware** để bảo đảm thông tin nhạy cảm không bị lộ ở tầng khác.

### 2.2. Những lỗi phổ biến khi xử lý ngoại lệ

Xem đoạn mã không an toàn:

~~~python
# KHÔNG DÙNG với dữ liệu thật:
print("Invalid order:", raw_order)
logger.error("Rejected payload: %r", payload)
logger.exception("Failed to process customer record")
~~~

Hai dòng đầu trực tiếp ghi bản ghi nguồn. Dòng thứ ba có thể đính kèm thông điệp exception và stack trace do thư viện tạo; nếu exception chứa SQL có literal, URL có token hoặc một đoạn payload thì log vẫn có nguy cơ lộ.

Cách tiếp cận an toàn là **phân loại lỗi trước khi log** và tách việc gỡ lỗi chuyên sâu khỏi luồng log thông thường:

~~~python
SAFE_ERROR_CODES = {
    "SCHEMA_INVALID",
    "MISSING_REFERENCE_RATE",
    "SOURCE_UNAVAILABLE",
}

def safe_error_code(candidate: str) -> str:
    return candidate if candidate in SAFE_ERROR_CODES else "UNCLASSIFIED"

def log_rejected_batch(run_id: str, code: str, rejected_count: int) -> None:
    logger.warning(
        "event=batch_rejected run_id=%s code=%s rejected_count=%d",
        run_id,
        safe_error_code(code),
        rejected_count,
    )
~~~

Dữ liệu đầu vào không hợp lệ vẫn có thể cần lưu phục vụ phân tích, nhưng phải ở **kho cách ly có ACL, mã hóa và thời hạn tồn tại phù hợp**, không nằm trong log mà nhiều người có thể xem. Khi quyết định giữ mẫu lỗi, cần xác định người được xem, mức dữ liệu cần thiết và quy trình xóa.

### 2.3. Truy vấn SQL, telemetry và tracing cũng là log

- Một câu SQL dạng `WHERE email = 'somebody@...'` có thể xuất hiện nguyên văn trong **query history** của warehouse, hệ thống giám sát hoặc log truy vấn; parameterization giúp tránh nhúng giá trị trực tiếp vào văn bản SQL, nhưng cần xác minh driver/provider xử lý và ghi tham số như thế nào.
- URL, header và body của HTTP request có thể bị framework tracing tự động thu thập. Không đặt access token trong query string; giới hạn và lọc trường request/response được phép ghi trace.
- Metric với nhãn `email`, `order_id` tạo số lượng chuỗi thời gian rất lớn và đồng thời tiết lộ định danh. Chỉ dùng nhãn có tập giá trị nhỏ, đã được duyệt.
- Log do thư viện bên thứ ba, Kubernetes sidecar, database connector, scheduler hoặc CLI sinh ra có thể khác policy của ứng dụng. Kiểm tra cấu hình log level và thử nghiệm đầu-cuối, không chỉ rà soát dòng `logger.info` trong code.
- `DEBUG` không phải một ngoại lệ của chính sách bảo vệ. Khi cần tăng mức ghi log, nên giới hạn thời gian, nơi lưu và quyền truy cập, đồng thời bảo đảm vẫn không xuất dữ liệu nhạy cảm.

### 2.4. Quyền truy cập và thời hạn lưu log

Ngay cả log đã được tối thiểu hóa vẫn cần:

1. **Phân quyền** theo vai trò và môi trường; log production chỉ có người cần thiết mới được truy cập.
2. **Mã hóa khi truyền và khi lưu** theo năng lực của nền tảng; bảo vệ khóa, kết nối và hệ thống thu thập.
3. **Thời hạn lưu giữ cụ thể**, có quy trình xóa/giảm thời gian lưu phù hợp; xét cả bản sao và lưu trữ dự phòng.
4. **Kiểm toán truy cập** log và khả năng phát hiện truy vấn/tải xuống bất thường.
5. **Kiểm soát xuất log** tới nền tảng bên ngoài, ticket, email/chat và các vùng lưu trữ của nhà cung cấp.

Mã hóa log không thay thế việc giảm thông tin nhạy cảm được ghi ngay từ đầu. Một người có quyền đọc hệ thống log vẫn có thể nhìn thấy dữ liệu ở dạng giải mã.

## 3. Kiểm soát tệp tạm, spill, checkpoint và dữ liệu trung gian

### 3.1. Các loại bản sao tạm dễ bị bỏ quên

Trong Data Engineering, “tệp tạm” không chỉ là `/tmp`:

| Bề mặt | Nguồn tạo | Rủi ro | Biện pháp chính |
| --- | --- | --- | --- |
| Thư mục tạm cục bộ | Script Python, Spark executor/driver, job ETL | Quyền đọc rộng, dữ liệu còn sau crash | Volume chuyên biệt, ACL, mã hóa, dọn theo vòng đời |
| Spill/shuffle | Spark hoặc engine xử lý phân tán | Dòng dữ liệu bị ghi ra đĩa máy worker ngoài ý muốn | Cấu hình và kiểm tra local storage của cluster, bảo vệ ổ đĩa/nút |
| Checkpoint/state | Spark Structured Streaming và job có trạng thái | Có thể chứa dữ liệu hoặc trạng thái suy ra dữ liệu gốc | Kho checkpoint riêng, ACL theo job, encryption, lifecycle đúng thiết kế |
| Staging/object-store prefix | Nạp bảng, xuất Parquet/CSV, batch upload | Object tạm bị public hoặc tồn tại dài | Bucket/prefix private, chính sách vòng đời, commit/cleanup |
| DLQ/quarantine | Message lỗi, bản ghi bị từ chối | Giữ lại payload nhạy cảm trong thời gian dài | Kho cách ly, quyền hạn chế, giới hạn retention, dữ liệu tối thiểu |
| Cache, snapshot, backup | Pipeline tối ưu hiệu năng hoặc sao lưu | Nhiều bản sao ngoài bảng chính thức | Catalog kiểm kê, bảo vệ tương đương nguồn, hạn lưu |
| Artifact CI/điều phối | Test result, archive workspace, compiled SQL | Được tải xuống hoặc chia sẻ vượt quyền | Lọc artifact, secret scan, quyền và thời hạn lưu |

**Cần phân biệt dữ liệu tạm có thể xóa ngay với checkpoint thiết yếu để khôi phục stream.** Tự ý xóa checkpoint đang được dùng có thể khiến pipeline mất trạng thái, phải replay hoặc tạo kết quả trùng. Quy tắc dọn dẹp phải xét quan hệ với run, chính sách phục hồi và retention của nguồn.

### 3.2. Dùng thư mục tạm trong vùng đã bảo vệ

Ví dụ Python sau minh họa quản lý vòng đời bằng context manager. `secure_tmp_root` phải là thư mục **được chuẩn bị trước** với quyền truy cập và lớp mã hóa đáp ứng phân loại dữ liệu; ví dụ không tự cấu hình các biện pháp đó:

~~~python
from pathlib import Path
from tempfile import TemporaryDirectory

def process_batch(secure_tmp_root: str) -> None:
    with TemporaryDirectory(prefix="orders-", dir=secure_tmp_root) as workdir:
        path = Path(workdir) / "intermediate.parquet"

        # Các hàm chỉ minh họa luồng xử lý, không phải API thư viện cụ thể.
        write_validated_parquet(path)
        publish_atomic_from(path)

    # Context manager cố gắng dọn khi thoát bình thường.
    # Cần cơ chế thu gom riêng khi process/node bị chấm dứt bất thường.
~~~

Trên POSIX, `TemporaryDirectory` thường tạo thư mục riêng với quyền hạn chế; trên Windows hoặc một số mount, quyền truy cập còn phụ thuộc ACL và cấu hình hệ thống. Không coi ví dụ mã này là bảo đảm đầy đủ về quyền truy cập hay xóa an toàn mọi bản sao.

Nếu dữ liệu có mức bảo vệ cao và nền tảng cho phép, ưu tiên pipeline tránh ghi dữ liệu thô ra ổ cục bộ ngoài kiểm soát. Trong Spark, shuffle/spill có thể tự xảy ra dù code không gọi `write`; cần kiểm tra đường dẫn lưu cục bộ do **cluster manager thực sự cấp**, encryption tại rest, phân vùng vùng chứa, vòng đời nút và chính sách cleanup. Không chỉ đổi một cấu hình `spark.local.dir` rồi mặc định rằng mọi executor đã ghi vào đúng nơi, vì môi trường triển khai có thể ghi đè.

### 3.3. Xóa file không có nghĩa mọi bản sao đã biến mất

Một lệnh dọn tệp sau thành công có thể để sót:

- Bản sao trong log/artifact đã upload trước đó.
- Phiên bản object cũ khi bucket bật versioning; bản sao/replica; snapshot/backup.
- Cache, checkpoint, spill ở các worker khác.
- Dữ liệu đã được truy cập hoặc tải xuống trước khi xóa.
- Khối dữ liệu ở lớp lưu trữ không bảo đảm xóa vật lý tức thì.

Vì vậy kiểm soát theo **vòng đời và kiến trúc lưu trữ**: hạn chế tạo bản sao từ đầu, mã hóa, quyền truy cập, expiration/retention được kiểm chứng, theo dõi cleanup, xem xét lưu trữ phiên bản và cách quản lý khóa. Khi có yêu cầu xóa dữ liệu, xác định phạm vi bản sao và khả năng xóa thực tế; không khẳng định “đã xóa vĩnh viễn” chỉ vì path không còn xuất hiện.

### 3.4. Commit và rollback

Với batch hoặc lakehouse, tránh xuất bản bảng đích từ file tạm chưa kiểm tra. Thay vào đó:

1. Ghi kết quả vào vùng staging được kiểm soát và ghi nhận run/batch ID.
2. Chạy quality checks, kiểm tra schema, row count và quyền truy cập.
3. Commit/publish qua cơ chế giao dịch hoặc thao tác có tính nguyên tử của nền tảng.
4. Chỉ thu dọn staging sau khi xác định không còn cần để rollback; ghi nhận trạng thái dọn.
5. Nếu fail, cô lập dữ liệu lỗi và giữ lại tối thiểu theo chính sách xử lý sự cố; tránh dump trực tiếp ra log.

Tính nguyên tử phụ thuộc engine/storage và chiến lược ghi. Đặt tên file `final.parquet` không làm thao tác publish trở thành atomic.

## 4. Bảo vệ môi trường phát triển, kiểm thử và notebook

### 4.1. Ưu tiên dữ liệu tổng hợp hoặc giả lập

Một quy trình phát triển thường **không cần toàn bộ dữ liệu production** để kiểm tra logic. Thứ tự cân nhắc:

1. **Synthetic data:** tạo dữ liệu giả có hình dạng schema, distribution và edge case phù hợp; không chứa thông tin cá nhân của người thật. Phải xác minh generator không sao chép dữ liệu thật hoặc vô tình phát lại mẫu nhạy cảm.
2. **Dataset đã giảm thiểu/biến đổi:** chỉ giữ trường cần thiết, loại bỏ dữ liệu định danh, làm tròn hoặc tổng hợp đúng mức độ; đánh giá nguy cơ tái nhận diện khi kết hợp nhiều trường.
3. **Pseudonymization/tokenization:** thay định danh bằng mã đại diện có thể liên kết, khi thực sự cần tính nhất quán giữa các bảng; bảo vệ khóa/bảng ánh xạ và vẫn coi dữ liệu có thể nhạy cảm.
4. **Dữ liệu production có kiểm soát:** chỉ khi có lý do hợp lệ, cơ chế phê duyệt và giới hạn dữ liệu/quyền truy cập; không sao chép tự do vào laptop hoặc notebook cá nhân.

**Hash email đơn thuần không tự động ẩn danh.** Email có không gian giá trị có thể đoán và so khớp; hash không khóa có thể bị tấn công bằng từ điển. Kể cả HMAC/tokenization có khóa, dữ liệu liên kết và bảng ánh xạ vẫn cần được bảo vệ. Một bộ dữ liệu chỉ “đã mask” chưa chắc đủ an toàn để phát tán công khai.

### 4.2. Tách biệt môi trường và quyền truy cập

- Tách identity, quyền truy cập, storage, network, secrets và dữ liệu giữa `dev`, `test`, `staging`, `prod`. Môi trường thử nghiệm không được mặc nhiên kế thừa quyền đọc production.
- Dùng **least privilege** cho service account và người phát triển; cấp quyền tạm thời, có kiểm toán khi thực sự cần đọc dữ liệu thật.
- Dùng secret manager hoặc cơ chế quản lý thông tin bí mật của nền tảng; không commit `.env`, connection string, token hoặc credential vào repo.
- Không truyền secret qua tham số dòng lệnh nếu môi trường có thể ghi lại command; không in toàn bộ biến môi trường vào log CI; giới hạn quyền xem cấu hình runtime.
- Không đổ dữ liệu production vào hệ thống AI/tooling, dịch vụ chia sẻ hoặc ticket khi chưa được phép theo chính sách của tổ chức.
- Định nghĩa cách làm sạch notebook trước khi commit: output cell, checkpoint, attachment, plot, file cache và export.

Khi cần dùng mẫu dữ liệu thật để tái hiện một bug khó, tạo bản **thu hẹp tối thiểu**, có xác nhận quyền truy cập và hạn dùng, rồi chuyển vào môi trường có kiểm soát. Không gửi bản CSV qua chat hoặc email chỉ vì thao tác nhanh hơn.

### 4.3. Notebook là một nguồn rò rỉ phổ biến

Ví dụ lệnh không nên chạy với dữ liệu production nhạy cảm:

~~~python
# KHÔNG DÙNG để kiểm tra dữ liệu khách hàng thật:
df.select("email", "delivery_address", "payment_token").show()
display(df.limit(100))
df.toPandas().to_csv("debug_orders.csv", index=False)
~~~

Ngay cả khi notebook sau đó được sửa code, **output cell đã lưu**, autosave/checkpoint, version history, file CSV trên máy hoặc artifact đã đồng bộ vẫn có thể còn dữ liệu. Cần cấm hoặc kiểm soát hiển thị bản ghi thật, thiết lập output-cleaning trong quy trình review, giới hạn quyền của workspace và rà soát file phụ trợ.

Thay bằng các kiểm tra an toàn hơn:

~~~python
# Minh họa PySpark; không in nội dung bản ghi.
from pyspark.sql import functions as F

row_count = df.count()
null_count = df.filter(F.col("order_id").isNull()).count()

# Chỉ ghi số lượng nếu nhóm đủ lớn theo chính sách công bố thống kê.
report_batch_success(run_id, row_count)
assert null_count == 0, "ORDER_ID_NULL_CHECK_FAILED"
~~~

Dù ví dụ chỉ thu thập số lượng, thống kê trên một nhóm nhỏ vẫn có thể tiết lộ thông tin; chọn metric và mức chi tiết theo phân loại dữ liệu. `df.count()` trên dữ liệu lớn cũng có chi phí thực thi, vì vậy áp dụng ở vị trí kiểm tra phù hợp và tránh gọi nhiều lần không cần thiết.

## 5. Các điểm cần kiểm tra với Spark, dbt và hệ điều phối

| Công cụ/lớp | Bề mặt thường bị quên | Thực hành cần rà soát |
| --- | --- | --- |
| **Spark driver/executor** | stdout/stderr, log4j, `show()`, exception, Spark UI, spill/shuffle, event log | Không in row; log level và quyền Spark UI; kiểm soát local disks, event-log store và lịch sử job |
| **Spark streaming** | checkpoint, state store, DLQ, message decode lỗi | ACL riêng cho checkpoint/DLQ; retention phù hợp; không log payload lỗi; ghi offset/partition thay cho raw message |
| **dbt** | `target/`, `logs/`, compiled SQL, `manifest.json`, `run_results.json`, test failure output | Kiểm tra artifact có literal/metadata nhạy cảm; bảo vệ `profiles`/credentials; giới hạn lưu và quyền xem CI artifact |
| **Airflow / scheduler tương đương** | Task stdout, rendered templates, parameters, XCom, connection diagnostics | Truyền ID/tham chiếu thay vì bản ghi; dùng secrets backend; không bật debug tùy tiện; hạn quyền Web UI và log |
| **Warehouse/query engine** | Query history, audit log, query result cache, temporary tables, unload/export | Parameterize khi có thể; hạn chế literal nhạy cảm; TTL/ACL cho bảng tạm, export; kiểm soát lịch sử truy vấn |
| **CI/CD** | Console output, build/test artifacts, cache, debug bundle | Dùng dữ liệu giả; che secrets trong output; rà soát artifact và thời hạn lưu; không upload dump ngoài ý muốn |
| **Monitoring/alerting** | Trace spans, incident tickets, chat alerts, metric labels | Chỉ gửi event ID, mã lỗi, mức độ và liên kết tới nơi được phân quyền |

Một vài điểm đặc thù:

- Với **dbt**, một macro có thể sinh SQL chứa literal nhạy cảm; đã “không print data” trong Python vẫn không bảo đảm compiled SQL hoặc query history an toàn. Kiểm tra nội dung artifact sau build, đặc biệt các bản được lưu lâu hoặc chuyển qua CI.
- Với **Airflow**, thông tin chuyển giữa task qua XCom không phù hợp để chứa payload khách hàng lớn hoặc secret; XCom có thể được lưu và xem theo cấu hình backend. Truyền tham chiếu tới object được bảo vệ và kiểm soát quyền/lifecycle của object đó.
- Với **Spark**, `cache()` chủ yếu giữ dữ liệu phục vụ tái sử dụng, nhưng tùy cấu hình có thể có thành phần lưu trên đĩa. Thêm `unpersist()` khi hết cần là cách quản lý tài nguyên hữu ích, song không thay thế kiểm soát những bản sao đã tạo ngoài cache.
- Với **tracing**, sampling không đủ để bảo đảm an toàn: dù chỉ lấy 1% request, một request được chọn vẫn có thể chứa token hoặc thông tin cá nhân. Bắt đầu từ lọc trường cần ghi, rồi mới xác định sampling.

## 6. Thiết kế kiểm soát theo vòng đời dữ liệu

Nên quản trị mọi bề mặt phụ trợ bằng cùng một tập câu hỏi:

| Bề mặt | Cần kiểm tra trước khi đưa vào production | Bằng chứng kiểm tra |
| --- | --- | --- |
| Log/trace/metric | Trường allowlist, xử lý exception, secret redaction, log level, ACL và retention | Log mẫu từ ca kiểm thử; config sink; quyền xem |
| Tệp tạm/staging | Nơi lưu, mã hóa, ACL, vòng đời, commit và cleanup khi job lỗi | Cấu hình cluster/bucket; inventory file; báo cáo cleanup |
| Streaming state/DLQ | Loại payload, offset, thời hạn cần replay, quyền truy cập | Chính sách checkpoint/DLQ và thử nghiệm phục hồi |
| dbt/CI artifact | Có chứa compiled SQL/credential/đầu ra test nhạy cảm không? | Danh sách artifact publish; bản quét; kiểm soát tải xuống |
| Môi trường dev | Dataset nguồn, mức che/giả lập, owner và quyền truy cập | Quyết định cấp quyền; danh sách dataset; review notebook |
| Sao lưu/replica | Bản sao nào nằm ngoài vùng chính, lưu bao lâu? | Inventory backup, retention, cơ chế xóa được xác minh |

### 6.1. Bốn lớp phòng vệ cần phối hợp

~~~mermaid
flowchart TD
    A["1. Giảm thiểu dữ liệu được ghi"] --> B["2. Bảo vệ nơi lưu và luồng truyền"]
    B --> C["3. Giới hạn vòng đời và bản sao"]
    C --> D["4. Kiểm tra, cảnh báo và xử lý sự cố"]
    D -. "Phản hồi cải tiến" .-> A
~~~

1. **Ngăn ngay tại nguồn:** không ghi payload, không truyền secrets qua log/CLI, dùng dữ liệu giả cho thử nghiệm.
2. **Giới hạn quyền và mã hóa:** kiểm soát người dùng/sink, kết nối, volume, object store, khóa và service identity.
3. **Kiểm soát vòng đời:** retention, job cleanup, vòng đời snapshot/checkpoint/backups, hạn quyền truy cập tạm.
4. **Phát hiện và khắc phục:** quét canary/secret giả, quan sát việc thu gom tệp, review cấu hình, báo động và xử lý nếu rò rỉ.

Không một biện pháp đơn lẻ nào thay thế các lớp còn lại. Ví dụ việc “mask log” không bảo vệ một file staging public; mã hóa ổ đĩa không ngăn một notebook có quyền hợp lệ hiển thị email thật.

### 6.2. Phát hiện dữ liệu nhạy cảm trong kết quả chạy thử

Có thể tạo bộ dữ liệu kiểm thử chứa **sentinel giả** dễ nhận diện, như email `sentinel@example.invalid` và token `tok_test_canary_only` (không phải thông tin thật). Cho pipeline đi qua các nhánh thành công, dữ liệu lỗi, retry và thất bại. Sau đó kiểm tra:

- Log ứng dụng, driver, executor, scheduler, CI và hệ thống aggregation.
- Trace, alert, metric labels, exception output và database/query history nếu có.
- Thư mục tạm, staging, DLQ, object version và artifact được phép kiểm tra.
- Notebook output, báo cáo kiểm thử, bản build và file export.

Một test nhỏ kiểm tra log **đã thu thập** với dữ liệu giả:

~~~python
SENTINELS = (
    "sentinel@example.invalid",
    "tok_test_canary_only",
)

def assert_no_canary_leak(collected_logs: str) -> None:
    for secret_like_value in SENTINELS:
        assert secret_like_value not in collected_logs, (
            "CANARY_FOUND_IN_LOG_OUTPUT"
        )
~~~

Test này **không chứng minh mọi dữ liệu đều an toàn**: nó chỉ phát hiện những sentinel đã chọn trong phạm vi log được thu thập. Không đưa dữ liệu thật vào test hoặc log để “xem có lộ không”. Bổ sung secret scanning, kiểm tra quyền, configuration review và các ca kiểm thử lỗi có chủ đích.

## 7. Khi phát hiện dữ liệu đã lộ

Ví dụ một job Spark bị lỗi, connector in toàn bộ thông báo JSON vào log executor. Log đã được đẩy lên nền tảng giám sát có nhiều người được phép xem.

Quy trình ứng phó có thể tổ chức như sau:

1. **Ngăn phát tán tiếp:** tắt hoặc sửa đường ghi payload, ngừng export thông tin nhạy cảm, giảm quyền xem/cấm chia sẻ log liên quan nếu cần. Không xóa chứng cứ phục vụ điều tra một cách tùy tiện.
2. **Phân loại và xác định phạm vi:** dữ liệu gì bị lộ, bao nhiêu bản ghi, môi trường nào, run nào, thời điểm nào, ai hoặc hệ thống nào có khả năng truy cập; kiểm tra log sink, backup và artifact liên quan.
3. **Xử lý bí mật có hiệu lực:** nếu lộ API key, password, token có giá trị, vô hiệu hóa/thu hồi và xoay vòng theo quy trình; rà soát dấu hiệu lạm dụng. Việc xóa dòng log không làm token cũ tự mất hiệu lực.
4. **Kiểm soát và xử lý bản sao:** cô lập nơi lưu, hạn chế tải xuống, áp dụng quy trình xóa/retention phù hợp cùng bảo quản bằng chứng cần thiết. Một số bản sao đã phân tán hoặc backup có thể chưa xóa ngay được.
5. **Thông báo và ghi nhận:** kích hoạt quy trình incident nội bộ, các đầu mối an ninh/bảo mật và yêu cầu thông báo nếu có theo chính sách, hợp đồng hoặc pháp luật áp dụng; không tự đưa ra kết luận pháp lý chỉ từ một log.
6. **Khắc phục gốc rễ:** sửa formatter/middleware/connector, bổ sung kiểm thử canary và quyền truy cập, kiểm tra lại luồng end-to-end trước khi mở rộng mức log.
7. **Rút kinh nghiệm:** cập nhật inventory bề mặt phụ trợ, runbook vận hành, tiêu chí review và kiểm soát để tránh lặp lại.

Lineage và run metadata giúp khoanh vùng **pipeline, phiên chạy, dataset, nơi xuất log và các bản sao trung gian** cần kiểm tra. Tuy nhiên, chỉ có đồ thị lineage không thể chứng minh ai đã xem file log; cần kết hợp nhật ký truy cập của hệ thống lưu trữ, phân quyền và bằng chứng vận hành.

## 8. Bài thực hành tự kiểm tra

### Tình huống

Pipeline `orders_daily` chạy mỗi giờ với Spark, ghi tổng doanh thu vào lakehouse. Nguồn đầu vào có `order_id`, `email`, `address`, `payment_token` và `amount_vnd`. Đội phát triển dùng Airflow điều phối, dbt biến đổi các bảng đã chuẩn hóa và notebook để phân tích lỗi.

Trong một lần chạy lỗi:

- Một executor ghi `row.asDict()` vào log để gỡ lỗi.
- Job ghi bản trung gian CSV vào một thư mục staging chung, không có quy trình cleanup sau thất bại.
- Airflow XCom chuyển 100 bản ghi khách hàng cho task tiếp theo.
- Một notebook dev đọc trực tiếp bảng production và lưu output cell.
- Dashboard giám sát chỉ cần `job`, `run_id`, số bản ghi xử lý và `error_code`.

**Yêu cầu:**

1. Chỉ ra ít nhất **bốn bề mặt rò rỉ** trong tình huống.
2. Đề xuất thông tin tối thiểu cần log để điều tra lỗi mà không ghi nội dung đơn hàng.
3. Thiết kế lại bước staging và XCom để bảo vệ dữ liệu và vẫn hỗ trợ retry.
4. Đề xuất phương án dữ liệu phát triển để tái hiện lỗi schema mà không sao chép toàn bộ production.
5. Nêu ít nhất ba thử nghiệm/bằng chứng cần có trước khi coi luồng đã được khắc phục.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Log executor chứa `row.asDict()`; CSV staging chung; payload trong XCom; notebook output và khả năng các artifact/log tiếp nhận dữ liệu. Nếu pipeline có DLQ hoặc Spark spill thì cũng cần kiểm tra, nhưng tình huống chưa khẳng định chúng bị lộ.
2. `job=orders_daily`, `run_id`, `stage`, `error_code`, số bản ghi nhận/xử lý/lỗi theo mức độ tổng hợp cho phép, và tham chiếu đến dữ liệu bị từ chối nằm trong kho được bảo vệ. Không log `email`, `address` hoặc `payment_token`.
3. Dùng staging private có ACL và mã hóa, khóa liên kết run, chính sách retention/cleanup cả khi retry hoặc fail; theo dõi commit. Trong XCom chỉ chuyển run/batch ID và tham chiếu object có quyền kiểm soát thay vì 100 payload.
4. Dùng dữ liệu giả có cùng schema, nullability, độ dài, định dạng và các edge case gây lỗi; nếu cần mẫu thật, phải áp dụng giảm thiểu/masking và phê duyệt theo quy trình. Không lưu notebook output chứa bản ghi thật.
5. Dùng sentinel giả và xác minh không xuất hiện trong executor/scheduler logs, traces, XCom hoặc artifact; kiểm tra staging permission và job cleanup ở cả success/fail; rà soát notebook outputs và CI artifact; chạy lại quality/regression tests; kiểm tra quyền xem log/trace.

</details>

## 9. Checklist sẵn sàng vận hành

| Câu hỏi kiểm tra | Dấu hiệu đạt |
| --- | --- |
| Đã phân loại dữ liệu nguồn và mọi đầu ra phụ trợ? | Có inventory log, staging, cache, artifact, dev |
| Log có allowlist, không ghi payload/secret? | Có review và ca thử lỗi |
| Thông điệp exception và query history đã được rà soát? | Có bài test ở tầng framework/connector |
| Log, traces và metric labels có quyền truy cập và hạn lưu? | Có cấu hình và bằng chứng kiểm tra |
| Tệp tạm/spill/checkpoint có vùng lưu bảo vệ? | Có ACL, encryption và quản lý vòng đời |
| Có cleanup kiểm chứng sau success, retry, fail? | Có theo dõi, nhưng không xóa checkpoint đang được dùng |
| DLQ và dữ liệu lỗi có giới hạn quyền và retention? | Có |
| Dev/test ưu tiên dữ liệu giả hoặc tối thiểu hóa? | Có chính sách và kiểm tra mẫu |
| Notebook, dbt, CI và scheduler artifacts đã được rà soát? | Có, không chia sẻ output nhạy cảm |
| Có cơ chế quét canary giả, review secrets và runbook sự cố? | Có |
| Biết đường truy vết bằng run ID và lineage khi cần điều tra? | Có, đủ đối chiếu các bản sao liên quan |

**Ghi nhớ:** Khi xây kho dữ liệu và pipeline, dữ liệu có thể rò rỉ ở **log, trace, tệp tạm, checkpoint, artifact và môi trường dev** ngay cả khi bảng chính được bảo vệ. Hãy **giảm thông tin ngay tại nguồn**, quản lý quyền và vòng đời của mọi bản sao, dùng dữ liệu giả cho phát triển, kiểm tra những nhánh lỗi/retry, và giữ bằng chứng để xử lý sự cố khi cần. Bảo mật dữ liệu là một thuộc tính của **toàn bộ luồng xử lý**, không chỉ của bảng đầu ra.

