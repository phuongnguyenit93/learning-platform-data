# Lưu metadata về nguồn, thời điểm và phiên thu thập

Một bảng có đủ cột nghiệp vụ vẫn có thể không trả lời được những câu hỏi vận hành cơ bản: dữ liệu đến từ hệ thống nào, được lấy ở phiên chạy nào, phản ánh trạng thái nguồn tại thời điểm nào và phiên chạy lại có tạo thêm bản ghi hay không. Khi phát hiện số liệu sai, thiếu những thông tin này khiến việc tìm nguồn lỗi và phát lại dữ liệu trở nên khó khăn.

Trong thu thập theo lô, metadata là bằng chứng gắn dữ liệu với nguồn và quá trình tạo ra nó. Metadata được thiết kế tốt giúp điều phối tác vụ, đối soát chất lượng, theo dõi nguồn gốc dữ liệu và vận hành kho dữ liệu hoặc lakehouse. Bài học này tập trung vào cách mô hình hóa, ghi nhận và sử dụng bằng chứng đó.

Sau bài học, bạn có thể:

- Chọn metadata phù hợp ở cấp nguồn, lô, phiên chạy, artifact và bản ghi.
- Phân biệt thời gian nghiệp vụ, thời gian tại nguồn, thời gian thu thập và thời gian công bố.
- Dùng định danh ổn định để liên kết retry, phát lại và kết quả commit.
- Thiết kế manifest cùng bảng điều khiển để đối soát và truy vết.
- Bảo toàn metadata khi xử lý bằng Spark, xây mô hình dbt và vận hành DataOps.

## 1. Metadata phải trả lời được câu hỏi cụ thể

Metadata là dữ liệu mô tả dữ liệu hoặc quá trình xử lý dữ liệu. Trong bài này, nó không chỉ gồm tên cột và kiểu dữ liệu mà còn gồm thông tin về nguồn, phạm vi trích xuất, thời điểm quan sát, phiên thực thi và kết quả công bố.

Có thể bắt đầu từ các câu hỏi cần hỗ trợ:

| Câu hỏi | Metadata cần có |
|---|---|
| Bản ghi này đến từ đâu? | Định danh nguồn, dataset nguồn, artifact hoặc vị trí bản ghi |
| Được thu thập lúc nào? | Mốc thu thập có ngữ nghĩa rõ, timezone và độ chính xác |
| Thuộc lô nào? | `batch_id`, phạm vi đầu vào, manifest nguồn |
| Được ghi bởi lần chạy nào? | `session_id`, phiên bản chương trình và cấu hình |
| Phiên chạy có hoàn tất không? | Trạng thái, thời điểm kết thúc, bằng chứng commit |
| Có thể lấy lại đúng dữ liệu đầu vào không? | URI cùng version/snapshot, checksum và chính sách lưu giữ |
| Vì sao có chênh lệch số lượng? | Số đọc, chấp nhận, cách ly, chống trùng và số công bố |
| Mô hình phân tích nào bị ảnh hưởng? | Liên kết input → job/run → output và phiên bản đích |

Không có một danh sách trường bắt buộc giống nhau cho mọi nguồn. Thu thập từ cơ sở dữ liệu cần thông tin truy vấn và snapshot khác thu thập từ file hoặc API. Tuy nhiên, mỗi trường được lưu phải có định nghĩa để người khác hiểu được nó mà không phải đoán từ tên.

Log hỗ trợ điều tra từng bước, còn metadata có cấu trúc hỗ trợ truy vấn và đối soát lâu dài. Một dòng log “đã tải file” không thay thế được khóa liên kết tới đúng phiên bản file, đúng phiên chạy và đúng kết quả ở đích.

## 2. Phân biệt nguồn, lô và phiên thực thi

Ba khái niệm này dễ bị gộp vào một trường `run_id`, làm việc chạy lại trở nên mơ hồ.

### 2.1. Nguồn là danh tính dữ liệu được thu thập

Một nguồn nên có định danh ổn định, chẳng hạn `erp-prod.sales.orders`, cùng các thuộc tính được quản lý:

- Hệ thống, môi trường và dataset nguồn.
- Đội sở hữu, đầu mối vận hành hoặc quy tắc phân quyền.
- Loại kết nối: cơ sở dữ liệu, object storage, API hay nguồn khác.
- Hợp đồng schema và quy tắc lấy dữ liệu.
- Phạm vi thời gian, khóa tăng dần hoặc snapshot mà connector hỗ trợ.

Không dùng riêng tên file `orders.csv` làm danh tính nguồn. Nhiều hệ thống hoặc môi trường có thể cùng tạo tên đó. Cũng không dùng URI chứa thông tin đăng nhập làm định danh được sao chép vào mọi bảng.

Nguồn logic và vị trí vật lý liên quan nhưng không đồng nhất. Khi chuyển bucket hoặc đổi máy chủ mà dataset nghiệp vụ vẫn là cùng một nguồn, cần lưu lịch sử cấu hình và mapping thích hợp thay vì vô tình biến nó thành một nguồn không liên quan.

### 2.2. Lô là một phạm vi đầu vào đã xác định

`batch_id` định danh một đơn vị dữ liệu logic dự định thu thập. Phạm vi đó có thể được mô tả bằng:

- Khoảng `source_updated_at` nửa mở `[start, end)`.
- Một danh sách object kèm version cụ thể.
- Một snapshot cơ sở dữ liệu hoặc export có định danh.
- Một tập trang API được tạo từ một snapshot/token có ý nghĩa đã biết.

Ngày chạy hoặc ngày phân vùng chưa đủ xác định lô. Hai export khác nhau cho cùng một ngày có thể chứa các bản ghi đã được sửa. Nếu chỉ dùng ngày làm khóa, hệ thống có thể ghi đè lịch sử hoặc coi dữ liệu mới là dữ liệu đã xử lý.

Trong thiết kế minh họa của bài, `batch_id` giữ nguyên khi retry cùng tập đầu vào bất biến và cùng hợp đồng thu thập. Nếu tập nguồn hoặc ngữ nghĩa trích xuất thay đổi, tạo lô mới và ghi quan hệ với lô cũ. Đây là quy ước của mô hình, cần thống nhất trước khi triển khai.

### 2.3. Phiên là một lần thực thi cụ thể

`session_id` định danh một lần thử thực hiện công việc thu thập. Retry tạo phiên mới, dù vẫn xử lý cùng `batch_id`. Mỗi phiên có thời gian bắt đầu/kết thúc, phiên bản code, cấu hình, trạng thái và lỗi riêng.

Một workflow điều phối có thể chứa nhiều task, nhiều lần thử hoặc nhiều job Spark. Vì vậy, lưu thêm `orchestrator_run_ref` để liên kết với hệ điều phối; không mặc định nó có cùng phạm vi với `session_id`.

```text
Nguồn erp-prod.sales.orders
    └── Lô B-20261201-01: tập đầu vào đã chốt
          ├── Phiên S-01: chạy lần 1, thất bại
          └── Phiên S-02: chạy lần 2, thành công
                ├── Artifact đầu vào A-01, A-02
                └── Kết quả công bố C-42
```

Các mã ngắn trong bài giúp dễ đọc. Hệ thống thực tế cần sinh định danh duy nhất theo phạm vi đã chọn, chẳng hạn UUID hoặc cơ chế tương đương; không sinh `session_id` chỉ bằng giờ làm tròn đến phút.

## 3. Chọn đúng cấp lưu metadata

Một thông tin có thể đúng cho toàn bộ lô, chỉ đúng cho một file hoặc thay đổi ở từng bản ghi. Đặt sai cấp sẽ làm tăng chi phí hoặc tạo thông tin sai.

| Cấp | Ví dụ metadata | Nơi lưu thường phù hợp |
|---|---|---|
| Nguồn/dataset | Chủ sở hữu, loại nguồn, định danh logic | Catalog hoặc bảng đăng ký nguồn |
| Lô | Phạm vi, manifest, contract version, commit được công bố | Bảng điều khiển lô |
| Phiên | Bắt đầu/kết thúc, code version, cấu hình, lỗi | Bảng phiên và sự kiện thực thi |
| Artifact | URI, object version, kích thước, checksum, schema fingerprint | Manifest/bảng artifact |
| Bản ghi | Nguồn, lô, phiên, vị trí nguồn, thời điểm ingest | Cột kỹ thuật hoặc bảng provenance liên kết |

Không cần lặp toàn bộ cấu hình kết nối hay thông báo lỗi trên từng hàng dữ liệu. Thông thường, hàng dữ liệu mang các khóa liên kết gọn; thông tin chi tiết nằm ở bảng điều khiển.

Ngược lại, không chỉ lưu ở cấp batch một giá trị thực tế khác nhau theo bản ghi. Chẳng hạn `source_updated_at` của từng đơn hàng không thể được thay bằng thời gian lớn nhất của cả batch. Có thể lưu cả cột gốc trên hàng và thống kê `min/max` ở cấp lô, nhưng chúng phục vụ hai mục đích khác nhau.

Với bản ghi được gộp từ nhiều nguồn, một cột `_source_id` không biểu diễn được mọi quan hệ nguồn gốc. Cần bảng liên kết hoặc lineage ở cấp phù hợp với yêu cầu truy vết; không ép một quan hệ nhiều nguồn thành một tên nguồn tùy chọn.

## 4. Đặt tên thời gian theo sự kiện nó đo

Cột tên `timestamp`, `load_date` hoặc `created_at` thường quá mơ hồ. Trước khi lưu, cần mô tả ai tạo giá trị, nó đo sự kiện gì và độ tin cậy của đồng hồ.

| Trường minh họa | Ý nghĩa | Không được suy ra trực tiếp |
|---|---|---|
| `event_time` | Sự kiện nghiệp vụ xảy ra lúc nào | Dữ liệu đến kho lúc đó |
| `source_updated_at` | Bản ghi được nguồn cập nhật lúc nào | Connector đã nhìn thấy cập nhật đó |
| `source_exported_at` | Nguồn tạo export lúc nào | Mọi sự kiện trong export đều mới |
| `source_last_modified_at` | Thời gian sửa object do nguồn lưu trữ cung cấp | Thời gian nghiệp vụ hoặc thời gian snapshot nhất quán |
| `discovered_at` | Connector phát hiện artifact lúc nào | Artifact đã được đọc hoặc công bố |
| `collection_started_at` | Phiên bắt đầu thu thập | Mọi hàng có cùng thời điểm nhận |
| `collected_at` | Connector quan sát/nhận bản ghi hoặc artifact | Thời điểm sự kiện xảy ra |
| `_ingested_at` | Mốc hàng được ghi vào vùng đích được quy định | Bản ghi đã nhìn thấy được đối với người dùng |
| `committed_at` | Kết quả được công bố theo giao thức commit | Toàn bộ downstream đã xử lý xong |
| `metadata_recorded_at` | Metadata được ghi vào hệ điều khiển | Sự kiện mà metadata mô tả xảy ra đúng lúc đó |

Định nghĩa `_ingested_at` phải nói rõ “đích” là raw, bronze hay một bảng khác. Trong ví dụ của bài, đây là thời điểm hàng được ghi bền vững vào staging của đích thu thập; hàng chỉ được công bố sau commit. Một thiết kế dùng tên khác như `landed_at` cũng được, miễn định nghĩa thống nhất.

Lưu instant theo UTC với offset rõ ràng, chẳng hạn `2026-12-02T02:10:00Z`. Nếu nguồn chỉ cung cấp giờ địa phương, cần lưu timezone/quy tắc diễn giải cùng thông tin gốc khi cần. Nếu không xác định được timezone, đánh dấu chất lượng hoặc để giá trị chuẩn hóa chưa biết; không tự gán UTC để tạo vẻ chính xác.

Không lấy thời gian file trên máy sau khi tải xuống làm `source_updated_at`. Nó thường phản ánh hoạt động sao chép tại máy nhận. Tương tự, không cập nhật `event_time` bằng thời gian retry chỉ vì bản ghi được xử lý lại.

Các độ trễ chỉ có nghĩa khi hai mốc đã được định nghĩa:

```text
Độ trễ phát hiện artifact = discovered_at - source_exported_at
Thời gian thực thi phiên = session_finished_at - session_started_at
Độ trễ cập nhật đến công bố = committed_at - source_updated_at
```

Phép trừ giữa đồng hồ nguồn và đồng hồ collector có thể chịu ảnh hưởng lệch đồng hồ. Cần theo dõi độ tin cậy thời gian và không tự sửa độ trễ âm thành 0. Đối với đo thời lượng nội bộ trong cùng tiến trình, có thể dùng đồng hồ đơn điệu để tránh thay đổi đồng hồ hệ thống; timestamp lịch vẫn cần cho đối chiếu liên hệ thống.

## 5. Tình huống xuyên suốt: một lô, hai phiên

Giả sử cần thu thập các cập nhật của dataset `erp-prod.sales.orders` trong khoảng UTC:

```text
[2026-12-01T00:00:00Z, 2026-12-02T00:00:00Z)
```

Nguồn cung cấp một export đã hoàn tất, gồm hai object bất biến trong thời gian lưu giữ:

| Artifact | Object version | Số bản ghi đầu vào |
|---|---|---:|
| `orders-001.jsonl` | `v17` | 600 |
| `orders-002.jsonl` | `v08` | 400 |
| Tổng | Hai object được liệt kê trong manifest | 1.000 |

Phạm vi lọc theo `source_updated_at`, không phải `event_time`. Nguồn xác nhận export hoàn chỉnh cho phạm vi này; bài không giả định rằng chỉ nhìn `MAX(source_updated_at)` là đủ chứng minh tính đầy đủ.

Các mốc đã biết:

| Sự kiện | Thời điểm UTC |
|---|---|
| Lịch dự kiến | 2026-12-02 02:00 |
| Export nguồn hoàn tất | 2026-12-02 02:01 |
| Connector phát hiện export | 2026-12-02 02:02 |
| Phiên `S-01` bắt đầu | 2026-12-02 02:03 |
| `S-01` lỗi sau khi đọc 600 hàng, chưa commit | 2026-12-02 02:05 |
| Phiên `S-02` bắt đầu, dùng lại đúng hai object/version | 2026-12-02 02:10 |
| `S-02` đọc xong | 2026-12-02 02:12 |
| `S-02` kiểm tra xong | 2026-12-02 02:13 |
| `S-02` commit và kết thúc | 2026-12-02 02:14 |

Phiên `S-02` đọc đủ 1.000 hàng: chấp nhận 997, cách ly 3; không có bước chống trùng hoặc biến đổi tăng/giảm hàng trong ví dụ. Đích công bố 997 hàng được chấp nhận. Giá trị `source_updated_at` lớn nhất trong đầu vào là `2026-12-01T23:58:00Z`.

Cần giữ cả hai lịch sử thực thi, nhưng chỉ liên kết kết quả công bố với `S-02`. Không cộng 600 hàng của phiên lỗi với 1.000 hàng của phiên sau rồi kết luận nguồn có 1.600 bản ghi. Chúng là số lượng quan sát của hai phiên, có phần đầu vào trùng nhau.

Ba con số quan trọng mô tả ba đối tượng khác nhau:

- 1.000 là số bản ghi đầu vào của lô hoàn chỉnh.
- 997 là số bản ghi công bố theo chính sách chấp nhận của ví dụ.
- 1.600 là tổng lượt đọc quan sát được qua hai phiên, hữu ích cho phân tích chi phí nhưng không phải số bản ghi nguồn riêng biệt.

## 6. Bộ trường tối thiểu và quy tắc liên kết

Có thể chia metadata thành phần bắt buộc và phần mở rộng theo nguồn.

### 6.1. Metadata lô và phiên

| Nhóm | Trường cốt lõi | Quy tắc |
|---|---|---|
| Danh tính nguồn | `source_id` | Trỏ tới nguồn logic được quản lý |
| Danh tính lô | `batch_id` | Ổn định qua retry cùng phạm vi đã chốt |
| Phạm vi | `scope_start`, `scope_end`, `scope_type` | Nêu cả cột/khóa làm cơ sở và quy ước biên |
| Tập đầu vào | `source_manifest_ref` | Trỏ tới manifest bất biến hoặc phiên bản manifest |
| Hợp đồng | `contract_version` | Xác định cách đọc/kiểm tra dữ liệu |
| Phiên thực thi | `session_id`, `attempt_no` | Phiên mới cho lần thử mới |
| Khả năng tái hiện | `code_version`, `config_ref`, `parser_version` | Tham chiếu cấu hình phiên bản hóa, không chứa bí mật |
| Kết quả | `status`, `committed_session_id`, `target_commit_ref` | Phân biệt việc đã chạy với kết quả đã công bố |

Nếu việc trích xuất dùng watermark, lưu mốc dự kiến và mốc đã được công nhận sau commit bằng các trường khác nhau. Một giá trị `watermark_end` được đưa vào truy vấn không chứng minh dữ liệu đến mốc đó đã xử lý thành công.

### 6.2. Metadata artifact

Một URI cho biết vị trí, nhưng chưa chắc cho biết nội dung nào đã được đọc. Nếu object có thể bị ghi đè, cần version/generation hoặc cơ chế giữ bản sao bất biến.

Các trường thường hữu ích:

- `artifact_id`, `source_id`, URI không chứa credential.
- Version/generation, snapshot hoặc định danh nội dung tương ứng.
- Kích thước byte; format, compression, encoding nếu cần.
- Checksum với tên thuật toán, cách mã hóa giá trị và phạm vi byte.
- Schema version/fingerprint và tham chiếu schema có thể phân giải.
- Thời điểm nguồn sửa/tạo, phát hiện, bắt đầu đọc và đọc xong.
- Số hàng cùng trạng thái đọc hoàn chỉnh, tách số dự kiến từ nguồn với số thực đo.

Ghi rõ checksum tính trên file nén, nội dung giải nén hay toàn bộ object lưu trữ. Hai checksum ở phạm vi khác nhau không thể đối chiếu trực tiếp. Checksum giống nhau hỗ trợ kiểm tra tính toàn vẹn byte; nó không tự chứng minh rằng dữ liệu nghiệp vụ đúng hoặc đầy đủ.

Không mặc định ETag là MD5 của toàn bộ nội dung. Chẳng hạn, tài liệu S3 chỉ rõ ETag của object multipart không phải MD5 toàn object. Nếu dùng checksum của dịch vụ lưu trữ, phải hiểu loại checksum mà API trả về. [Amazon S3: Checking object integrity for uploads](https://docs.aws.amazon.com/AmazonS3/latest/userguide/checking-object-integrity-upload.html)

### 6.3. Metadata bản ghi

Một tập cột kỹ thuật minh họa:

```text
_source_id
_batch_id
_session_id
_source_artifact_id
_source_record_locator
_ingested_at
```

`_source_record_locator` có thể là khóa nguồn, thứ tự bản ghi hoặc vị trí do định dạng hỗ trợ. Không dùng “số dòng” một cách máy móc: một bản ghi CSV có thể trải qua nhiều dòng vật lý và một file nhị phân không có khái niệm dòng văn bản tương đương.

Các cột kỹ thuật cần namespace hoặc quy tắc tránh trùng cột nghiệp vụ. Nếu nguồn cũng có `_batch_id`, không âm thầm ghi đè. Có thể giữ payload nguồn trong một cấu trúc riêng và đặt metadata ở envelope, hoặc ánh xạ cột theo hợp đồng rõ ràng.

## 7. Ví dụ bảng điều khiển có ràng buộc

Ví dụ sau dùng cú pháp PostgreSQL để minh họa các khóa và điều kiện cơ bản. Nó áp dụng cho nguồn có phạm vi `source_updated_at` dạng khoảng thời gian; không phải schema chung có thể dùng nguyên trạng cho mọi API hoặc cơ sở dữ liệu.

```sql
CREATE TABLE source_registry (
    source_id       text PRIMARY KEY,
    dataset_name    text NOT NULL,
    environment     text NOT NULL,
    owner_team      text NOT NULL
);

CREATE TABLE ingestion_batch (
    batch_id                text PRIMARY KEY,
    source_id               text NOT NULL
                            REFERENCES source_registry(source_id),
    scope_start             timestamptz NOT NULL,
    scope_end               timestamptz NOT NULL,
    source_manifest_ref     text NOT NULL,
    contract_version        text NOT NULL,
    replay_of_batch_id      text REFERENCES ingestion_batch(batch_id),
    status                  text NOT NULL
                            CHECK (status IN (
                                'PLANNED', 'LOADING', 'VALIDATING',
                                'COMMITTED', 'FAILED'
                            )),
    committed_session_id    text,
    committed_at            timestamptz,
    target_commit_ref       text,
    CHECK (scope_start < scope_end),
    CHECK (
        (
            status = 'COMMITTED'
            AND committed_session_id IS NOT NULL
            AND committed_at IS NOT NULL
            AND target_commit_ref IS NOT NULL
        )
        OR
        (
            status <> 'COMMITTED'
            AND committed_session_id IS NULL
            AND committed_at IS NULL
            AND target_commit_ref IS NULL
        )
    )
);

CREATE TABLE ingestion_session (
    session_id             text PRIMARY KEY,
    batch_id               text NOT NULL
                           REFERENCES ingestion_batch(batch_id),
    attempt_no             integer NOT NULL CHECK (attempt_no > 0),
    started_at             timestamptz NOT NULL,
    finished_at            timestamptz,
    outcome                text NOT NULL
                           CHECK (outcome IN (
                               'RUNNING', 'SUCCEEDED', 'FAILED'
                           )),
    code_version           text NOT NULL,
    parser_version         text NOT NULL,
    config_ref             text NOT NULL,
    orchestrator_run_ref   text,
    input_rows             bigint CHECK (input_rows >= 0),
    accepted_rows          bigint CHECK (accepted_rows >= 0),
    rejected_rows          bigint CHECK (rejected_rows >= 0),
    source_updated_at_max  timestamptz,
    error_code             text,
    UNIQUE (batch_id, attempt_no),
    UNIQUE (batch_id, session_id),
    CHECK (finished_at IS NULL OR finished_at >= started_at),
    CHECK (
        (outcome = 'RUNNING' AND finished_at IS NULL)
        OR
        (outcome <> 'RUNNING' AND finished_at IS NOT NULL)
    ),
    CHECK (
        outcome <> 'SUCCEEDED'
        OR (
            input_rows IS NOT NULL
            AND accepted_rows IS NOT NULL
            AND rejected_rows IS NOT NULL
            AND input_rows = accepted_rows + rejected_rows
        )
    )
);

ALTER TABLE ingestion_batch
ADD CONSTRAINT committed_session_belongs_to_batch
FOREIGN KEY (batch_id, committed_session_id)
REFERENCES ingestion_session(batch_id, session_id);
```

Khóa ngoại kép cuối cùng ngăn một lô trỏ nhầm tới phiên thuộc lô khác. Nó chưa tự chứng minh phiên được chọn đã thành công hoặc commit thực sự tồn tại. Những điều kiện liên bảng và điều kiện ở hệ lưu trữ đích cần được kiểm tra bằng giao thức công bố hoặc logic cập nhật có kiểm soát.

Ràng buộc `input_rows = accepted_rows + rejected_rows` chỉ đúng với cách phân loại đầy đủ trong ví dụ. Nếu pipeline còn lọc nghiệp vụ, loại trùng hoặc tách một hàng thành nhiều hàng, cần thêm các đại lượng và phương trình tương ứng. Không sửa số đếm để ép một công thức không còn phù hợp trở thành đúng.

Ở phiên lỗi, một số thống kê có thể chưa biết. Dùng `NULL` cho “chưa xác định” thay vì 0. Ví dụ `S-01` có thể ghi nhận `input_rows=600` là số hàng đã đọc quan sát được, nhưng chưa có kết quả phân loại đầy đủ; các trường còn lại không được tự coi là tổng của lô. Bảng sự kiện hoặc thống kê chi tiết cần chỉ rõ phạm vi và tính hoàn chỉnh của phép đo.

Thiết kế còn cần bảng artifact và liên kết phiên–artifact nếu muốn truy vấn ở cấp file. Có thể quản lý chúng bằng bảng quan hệ hoặc manifest có phiên bản, nhưng các định danh phải liên kết nhất quán với ba bảng cốt lõi trên.

## 8. Manifest chốt tập đầu vào

Manifest là tài liệu có cấu trúc mô tả tập artifact dự định hoặc thực sự được xử lý. Nó khác danh sách file thu được bằng cách liệt kê thư mục tại một thời điểm tùy ý.

Manifest nguồn cho tình huống minh họa có thể có cấu trúc:

```json
{
  "manifest_version": 1,
  "manifest_id": "M-20261201-01",
  "batch_id": "B-20261201-01",
  "source_id": "erp-prod.sales.orders",
  "scope": {
    "basis": "source_updated_at",
    "start_inclusive": "2026-12-01T00:00:00Z",
    "end_exclusive": "2026-12-02T00:00:00Z"
  },
  "source_exported_at": "2026-12-02T02:01:00Z",
  "source_declared_complete": true,
  "artifacts": [
    {
      "artifact_id": "A-01",
      "uri": "s3://example-landing/orders/orders-001.jsonl",
      "object_version": "v17",
      "expected_rows": 600
    },
    {
      "artifact_id": "A-02",
      "uri": "s3://example-landing/orders/orders-002.jsonl",
      "object_version": "v08",
      "expected_rows": 400
    }
  ]
}
```

URI và định danh ở đây là dữ liệu minh họa. Một hệ thống cần kiểm tra tính toàn vẹn byte có thể bổ sung checksum cùng thuật toán, phạm vi và cách mã hóa như đã nêu. Giá trị `expected_rows` trong manifest là cam kết của nguồn trong tình huống này; không thay thế số `observed_rows` mà từng phiên đo được.

Tách ba loại thông tin:

1. **Manifest nguồn:** nguồn dự kiến cung cấp những artifact nào và có xác nhận đầy đủ không.
2. **Quan sát của phiên:** đã đọc artifact/version nào, đọc hoàn tất chưa, số hàng và lỗi thực đo.
3. **Manifest/kết quả công bố:** phiên nào được chọn, output nào được công bố và commit nào xác nhận chúng.

Nếu một phiên chỉ đọc file thứ nhất, nó chưa xử lý đầy đủ manifest dù không có lỗi schema trên 600 hàng đó. Nếu file thứ hai bị thay version giữa hai lần thử, cần phát hiện lệch tập đầu vào; không giữ nguyên định danh lô rồi coi hai lần thử là tương đương.

Manifest không tự tạo snapshot nhất quán cho cơ sở dữ liệu hoặc API đang thay đổi. Muốn tái hiện đúng đầu vào cần cơ chế snapshot, export bất biến, version hoặc bản sao lưu phù hợp của nguồn. Chỉ lưu lại câu SQL và thời gian chạy thường chưa đủ để truy vấn lại đúng trạng thái cũ.

## 9. Ghi metadata theo vòng đời công bố

Một quy trình thu thập có thể thực hiện như sau:

```text
1. Xác định nguồn và chốt phạm vi đầu vào.
2. Đăng ký batch cùng manifest/version.
3. Tạo session mới, ghi code/config và thời điểm bắt đầu.
4. Đọc nguồn; ghi provenance và thống kê quan sát.
5. Ghi dữ liệu vào staging tách biệt theo session.
6. Kiểm tra đầy đủ, schema, số lượng và chính sách chất lượng.
7. Công bố output bằng giao thức commit của hệ lưu trữ.
8. Liên kết batch với session thắng và target_commit_ref.
9. Ghi sự kiện kết thúc; chuyển tiếp checkpoint theo quy tắc.
```

Bản ghi metadata và dữ liệu đích phải được phối hợp. Có hai khoảng lỗi nguy hiểm:

- Metadata báo `COMMITTED` nhưng dữ liệu đích chưa công bố.
- Dữ liệu đích đã công bố nhưng tiến trình lỗi trước khi cập nhật bảng điều khiển.

Nếu dữ liệu và metadata cùng nằm trong một cơ sở dữ liệu có thể dùng chung transaction phù hợp, có thể gom các cập nhật cần thiết vào cùng giao dịch. Nếu chúng nằm ở hai hệ thống khác nhau, một `COMMIT` ở cơ sở dữ liệu metadata không bao trùm được object storage hoặc lakehouse bên ngoài.

Trong trường hợp hai hệ thống, cần một giao thức rõ: ghi staging riêng, công bố bằng commit có định danh, lưu liên kết phục hồi và chạy đối soát với bằng chứng ở đích. Có thể dùng sự kiện bền vững hoặc outbox ở nơi phù hợp để chuyển metadata sang hệ quan sát. Không gán đảm bảo giao dịch phân tán chỉ từ việc gọi hai API liên tiếp.

`target_commit_ref` nên trỏ tới bằng chứng có thể kiểm tra: transaction ID, snapshot/version của bảng hoặc manifest công bố theo thiết kế hệ thống. Một log “write finished” không tương đương bằng chứng đó.

Nếu lỗi xảy ra sau khi đích đã commit nhưng trước khi bảng điều khiển cập nhật, quy trình phục hồi phải tìm được commit đã có và hoàn thiện metadata, hoặc xử lý theo chính sách đã định nghĩa. Không lập tức ghi lại cùng dữ liệu chỉ vì trạng thái điều khiển vẫn là `RUNNING`.

### Trạng thái và lịch sử thay đổi

Một vòng đời minh họa ở cấp batch:

```text
PLANNED → LOADING → VALIDATING → COMMITTED
              └──────────────→ FAILED
                         └───→ FAILED

FAILED → LOADING bằng một session mới khi được retry
```

Trong mô hình này, batch đã `COMMITTED` không bị ghi đè thành một lần chạy khác. Một lần xử lý lại theo code hoặc phạm vi mới tạo batch mới, có `replay_of_batch_id` hoặc liên kết thay thế phù hợp.

Trạng thái hiện tại giúp điều phối nhanh; lịch sử sự kiện giúp giải thích đường đi đến trạng thái đó. Sự kiện nên có mã định danh, batch/session, loại sự kiện, thời điểm sự kiện, thời điểm ghi nhận và thành phần phát ra. Gửi lại cùng sự kiện không được tạo nhiều bản cập nhật logic độc lập nếu hệ thống cần tính lũy đẳng.

Một phiên `RUNNING` quá lâu chỉ là dấu hiệu cần điều tra. Nó có thể còn chạy, đã chết hoặc đã commit nhưng metadata chưa cập nhật. Kết hợp heartbeat, trạng thái hệ điều phối và bằng chứng đích trước khi quyết định chạy lại.

## 10. Retry, phát lại và nguồn thay đổi

Metadata không tự ngăn trùng dữ liệu, nhưng cung cấp danh tính để thực hiện chính sách ngăn trùng.

| Tình huống | Cách nhận diện trong mô hình minh họa |
|---|---|
| Thử lại cùng đầu vào bất biến, chưa commit | Giữ `batch_id`, tạo `session_id` mới |
| Sự kiện kết thúc được gửi lại | Giữ định danh sự kiện/phiên, xử lý lặp an toàn |
| Cùng URI nhưng object version khác | Artifact khác; đánh giá/tạo batch mới theo phạm vi |
| Chạy lại dữ liệu cũ bằng logic mới | Batch mới, liên kết `replay_of_batch_id`, code version mới |
| Backfill một khoảng lịch sử chưa thu thập | Batch mới với scope lịch sử và thời điểm ingest hiện tại |
| Đã commit nhưng bảng điều khiển chưa cập nhật | Đối soát commit trước khi quyết định ghi lại |

Không tạo idempotency key chỉ từ `session_id` nếu mục tiêu là chống ghi lặp cùng lô qua retry, vì retry chủ động đổi session. Cũng không tạo khóa chỉ từ ngày nếu một ngày có thể có nhiều export hoặc bản sửa. Khóa cần phản ánh đơn vị logic mà đích cam kết chỉ công bố một lần.

Trong `S-01` và `S-02`, staging cần tách theo phiên hoặc có cơ chế cô lập tương đương. Phiên thứ hai không được nhặt nhầm output dở của phiên thứ nhất rồi công bố như một tập hoàn chỉnh, trừ khi có giao thức tiếp tục từ checkpoint đã được thiết kế và kiểm tra riêng.

Khi phát lại, giữ được thời gian nghiệp vụ và thời gian nguồn gốc đã biết. Thời điểm ingest mới phản ánh lần đưa dữ liệu vào đích mới; nó không biến sự kiện lịch sử thành sự kiện vừa xảy ra. Nếu cần biết lần tiếp nhận đầu tiên, dùng trường riêng như `first_ingested_at` hoặc quan hệ provenance, không thay đổi định nghĩa tùy từng job.

Một checksum của output hoặc metadata đầy đủ cũng không chứng minh khả năng phát lại vô hạn. Khả năng đó còn phụ thuộc dữ liệu nguồn/bản sao có còn được giữ, schema cũ còn phân giải được và chương trình/cấu hình cần thiết còn khả dụng hay không.

## 11. Truy vấn để truy vết và đối soát

### 11.1. Lấy số liệu của phiên đã công bố

Truy vấn sau dùng các bảng minh họa ở phần 7:

```sql
SELECT
    b.source_id,
    b.batch_id,
    s.session_id,
    s.attempt_no,
    s.input_rows,
    s.accepted_rows,
    s.rejected_rows,
    b.committed_at,
    b.target_commit_ref
FROM ingestion_batch AS b
JOIN ingestion_session AS s
  ON s.batch_id = b.batch_id
 AND s.session_id = b.committed_session_id
WHERE b.status = 'COMMITTED';
```

Với ví dụ, kết quả của lô là `S-02`, `input_rows=1000`, `accepted_rows=997`, `rejected_rows=3`. Thống kê này khác truy vấn cộng tất cả lượt đọc qua mọi session. Muốn đo chi phí retry, có thể thống kê các phiên riêng nhưng phải đặt tên chỉ số đúng phạm vi.

### 11.2. Tính độ trễ có định nghĩa

```sql
SELECT
    b.batch_id,
    s.finished_at - s.started_at AS session_duration,
    b.committed_at - s.source_updated_at_max
        AS lag_from_latest_source_update
FROM ingestion_batch AS b
JOIN ingestion_session AS s
  ON s.batch_id = b.batch_id
 AND s.session_id = b.committed_session_id
WHERE b.status = 'COMMITTED';
```

Với `S-02`, thời gian thực thi là 4 phút. Khoảng từ cập nhật nguồn lớn nhất lúc 23:58 đến commit lúc 02:14 hôm sau là 2 giờ 16 phút. Đây là độ trễ so với cập nhật mới nhất đã thấy trong đầu vào, không phải chứng minh toàn bộ nguồn đã được thu thập đầy đủ.

`MAX(source_updated_at)` cao vẫn có thể đi cùng thiếu file, thiếu partition hoặc thiếu hàng cũ. Cần kiểm tra manifest, phạm vi và đối soát nguồn bên cạnh chỉ số thời gian.

### 11.3. Truy ngược từ hàng dữ liệu

Giả sử bảng đích có `_batch_id`, `_session_id`, `_source_artifact_id` và `_source_record_locator`. Từ một đơn hàng nghi vấn, quy trình điều tra là:

1. Lấy các khóa provenance của hàng.
2. Tìm session đã tạo hàng, code/config và kết quả kiểm tra.
3. Xác nhận session đó thuộc batch nào và có phải phiên được công bố không.
4. Tìm đúng artifact/version cùng locator nguồn.
5. Đối chiếu dữ liệu gốc và các phép biến đổi tiếp theo.

Nếu hệ thống đã aggregate nhiều hàng thành một hàng phân tích, truy vết cần đi qua quan hệ lineage hoặc bảng liên kết phù hợp. Không giả định rằng mỗi hàng báo cáo vẫn ánh xạ về đúng một dòng nguồn.

## 12. Giữ metadata qua Spark, dbt và hệ quan sát

### Spark và xử lý phân tán

Tạo danh tính batch/session ở tầng điều khiển và truyền chúng xuống các tác vụ. Không sinh một `session_id` mới trong từng UDF hoặc executor nếu tất cả đang thuộc cùng một phiên thu thập.

Giữ định danh artifact và vị trí nguồn ngay khi còn xác định được. Sau các bước gộp file, repartition hoặc aggregate, tên file output không thể thay cho tên artifact nguồn. Nếu lấy metadata file từ một API của engine, phải kiểm tra semantics và phiên bản của API đó: nó mô tả input đang đọc, không mặc nhiên mô tả nguồn nghiệp vụ ban đầu.

Các số đếm cần gắn với tập dữ liệu và hành động đã hoàn tất. Một biến đếm được tăng trong tác vụ có thể bị ảnh hưởng bởi cơ chế thực thi lại; không dùng nó làm bằng chứng duy nhất cho số hàng cuối cùng ở đích. Đối chiếu với output được commit và các thống kê có phạm vi rõ.

### dbt và mô hình phân tích

Giữ các cột provenance cần thiết trong staging model, hoặc duy trì liên kết tới bảng metadata. Khi tạo bảng tổng hợp, chọn cách lưu lineage phù hợp thay vì lấy ngẫu nhiên một `_session_id` từ các hàng đóng góp.

Nếu tính freshness từ `_ingested_at`, phải hiểu đó là độ mới theo lần nạp vào đích được định nghĩa. Chạy lại dữ liệu cũ có thể tạo thời gian ingest mới trong khi `event_time` vẫn cũ. Hai chỉ số trả lời hai câu hỏi khác nhau.

dbt cho phép chỉ định trường thời gian hoặc truy vấn phù hợp để tính freshness; cấu hình, lệnh và hỗ trợ metadata của adapter phụ thuộc phiên bản. Cần đối chiếu phiên bản đang triển khai, và chọn trường phản ánh đúng điều muốn theo dõi. [dbt: Freshness configuration](https://docs.getdbt.com/reference/resource-configs/freshness)

### OpenLineage và catalog

Có thể ánh xạ nguồn/đích thành Dataset, công việc thu thập thành Job và phiên thực thi thành Run khi tích hợp hệ lineage. OpenLineage phân biệt các thực thể này và liên kết cập nhật trạng thái của cùng một lần chạy bằng `runId`; lần thực thi mới cần danh tính mới. [OpenLineage: Object Model](https://openlineage.io/docs/spec/object-model/)

Việc ánh xạ cần khai báo rõ `session_id` có tương ứng với một Run hay chỉ liên kết tới Run của task/job con. Có thể giữ batch như metadata mở rộng hoặc quan hệ trong control plane. Không dùng lại một run ID cho nhiều lần retry chỉ để giữ chung batch.

Catalog hoặc lineage backend hỗ trợ khám phá và tác động downstream, nhưng không tự thay thế bằng chứng commit và manifest trong luồng thu thập. Các hệ thống cần tham chiếu lẫn nhau bằng định danh ổn định.

## 13. Chất lượng, bảo mật và vòng đời metadata

Metadata cũng là dữ liệu cần được kiểm soát chất lượng. Một pipeline có thể tải đúng payload nhưng ghi sai `source_id`, làm việc truy vết và phân quyền sai.

Những kiểm tra có giá trị gồm:

- Mọi hàng công bố có batch/session hợp lệ và liên kết đúng nhau.
- Batch công bố trỏ đến một commit có thể kiểm tra ở đích.
- Phiên thắng đọc đủ tập artifact đã chốt theo chính sách.
- `scope_start < scope_end`, với ý nghĩa biên và cơ sở lọc đã xác định.
- Thống kê đầu vào, cách ly và đầu ra khớp phương trình của pipeline.
- Metadata nguồn vắng được biểu diễn là chưa biết, không bị gán giả bằng thời gian thu thập.
- Retry cùng lô không bị tính thành nhiều lô dữ liệu đã công bố.
- Các tham chiếu schema, manifest và config còn phân giải được trong thời gian hỗ trợ phát lại.

Không ghi mật khẩu, access token, chuỗi kết nối có bí mật hoặc URL ký sẵn vào cột được phát tán rộng. Nếu cần truy cập lại nguồn, lưu tham chiếu tới cấu hình/kho bí mật được phân quyền. URI, câu truy vấn, thông báo lỗi và khóa nguồn cũng có thể tiết lộ thông tin nhạy cảm; chỉ lưu chi tiết cần thiết và bảo vệ theo phạm vi sử dụng.

Thời gian giữ metadata cần phối hợp với thời gian giữ dữ liệu. Xóa manifest khi hàng dữ liệu còn được dùng có thể làm mất truy vết. Ngược lại, giữ locator hoặc dữ liệu nhạy cảm trong log vô hạn có thể trái chính sách lưu giữ. Nên xác định thời hạn cho payload, artifact, manifest, thống kê, log chi tiết và lineage theo mục đích.

Khi sửa một metadata sai đã được sử dụng, nên giữ dấu vết chỉnh sửa: giá trị cũ/mới, lý do, người hoặc dịch vụ thực hiện và thời điểm. Không âm thầm đổi nguồn hoặc thời gian gốc để làm chỉ số vận hành đẹp hơn.

## 14. Bài tập thực hành

### Bài 1 — Chọn đúng định danh

Trong tình huống xuyên suốt, `S-01` thất bại và `S-02` đọc lại đúng hai object/version, cùng hợp đồng. Sau đó, nguồn ghi đè `orders-002.jsonl` thành version `v09`.

Hãy xác định khi nào giữ `batch_id`, khi nào tạo `session_id` mới và vì sao chỉ dùng URI hoặc ngày để nhận diện dữ liệu là chưa đủ. Nếu cần xử lý version mới, đề xuất cách liên kết với lô trước.

### Bài 2 — Đọc các chỉ số thời gian

Dùng các mốc ở phần 5 để tính:

1. Khoảng từ export hoàn tất đến phát hiện.
2. Độ trễ bắt đầu của phiên đầu so với lịch dự kiến.
3. Thời gian chờ từ khi phiên đầu lỗi đến khi phiên thứ hai bắt đầu.
4. Thời lượng của phiên thành công.
5. Khoảng từ cập nhật nguồn lớn nhất đến công bố.

Giải thích vì sao thời lượng phiên thành công không bằng độ mới dữ liệu và vì sao khoảng từ lịch đến `S-02` không chỉ là độ trễ của scheduler.

### Bài 3 — Đối soát số lượng

Một dashboard cộng `input_rows` của mọi phiên và báo lô có 1.600 bản ghi. Dashboard khác chỉ đếm 997 hàng ở đích và báo nguồn có 997 bản ghi.

Hãy sửa cách diễn giải của cả hai. Nêu ba chỉ số cần hiển thị cho lô cùng một chỉ số riêng về chi phí thực thi.

### Bài 4 — Tiến trình lỗi sau commit

Đích đã công bố output của `S-02` và trả commit `C-42`. Ngay sau đó, tiến trình bị dừng trước khi cập nhật bảng điều khiển. Bảng phiên còn `RUNNING`, batch chưa `COMMITTED`.

Hãy đề xuất những bằng chứng cần kiểm tra trước khi retry. Có thể kết luận “chưa tải dữ liệu” từ trạng thái bảng điều khiển không? Metadata nào giúp hoàn thiện trạng thái mà không ghi lặp?

### Bài 5 — Freshness sau backfill

Ngày 10/12, nhóm vận hành backfill các đơn hàng có `event_time` từ ngày 01/12. Job ghi `_ingested_at` là ngày 10/12. Một mô hình downstream lại đặt `event_time = _ingested_at` để chuẩn hóa thời gian và dashboard freshness báo dữ liệu mới.

Hãy chỉ ra lỗi ngữ nghĩa, đề xuất các trường cần giữ và nêu hai chỉ số thời gian nên được theo dõi riêng.

## 15. Gợi ý tự đối chiếu

### Bài 1

`S-01` và `S-02` dùng cùng batch vì retry cùng tập đầu vào bất biến và cùng hợp đồng theo quy ước của bài. Mỗi lần thực thi có session riêng. Khi version `v09` xuất hiện, tập đầu vào đã khác; không thay thế âm thầm version `v08` trong manifest của batch cũ.

Tạo batch mới cho tập đầu vào mới, ghi quan hệ bản sửa/thay thế hoặc quan hệ xử lý lại phù hợp. Nếu quan hệ không phải replay cùng đầu vào, đặt tên quan hệ rõ thay vì lạm dụng một trường chỉ có ý nghĩa replay. URI và ngày không phân biệt được nội dung cũ với nội dung mới.

### Bài 2

Các kết quả lần lượt là:

1. 1 phút: 02:02 trừ 02:01.
2. 3 phút: 02:03 trừ lịch 02:00.
3. 5 phút: 02:10 trừ 02:05.
4. 4 phút: 02:14 trừ 02:10.
5. 2 giờ 16 phút: từ 23:58 ngày 01/12 đến 02:14 ngày 02/12.

Bốn phút chỉ đo phiên thành công; nó không bao gồm tuổi của dữ liệu tại nguồn, thời gian chờ export, phiên lỗi và thời gian chờ retry. Khoảng 10 phút từ lịch đến lúc `S-02` bắt đầu bao gồm nhiều giai đoạn: 3 phút trước phiên đầu, 2 phút phiên đầu và 5 phút chờ retry. Không gán toàn bộ 10 phút cho scheduler.

### Bài 3

1.600 là tổng lượt đọc quan sát được qua hai phiên, không phải số bản ghi nguồn riêng biệt. 997 là số hàng được công bố, không phải tổng đầu vào khi còn 3 hàng bị cách ly.

Cho lô hoàn chỉnh, hiển thị 1.000 đầu vào, 997 chấp nhận/công bố và 3 cách ly theo chính sách của ví dụ. Có thể hiển thị riêng 1.600 lượt đọc và số phiên để đo chi phí retry. Truy vấn số liệu lô theo phiên đã commit, không cộng mọi lần thử như dữ liệu mới.

Nếu pipeline có chống trùng hoặc các phép biến đổi khác, còn cần chỉ số riêng cho những bước đó; không áp dụng máy móc phương trình của tình huống này.

### Bài 4

Cần kiểm tra commit `C-42` có tồn tại và thực sự thuộc output, batch, session nào; manifest/output đã công bố có hoàn chỉnh không; có bằng chứng một commit khác đang cạnh tranh không. Đối chiếu thêm trạng thái hệ điều phối và lịch sử sự kiện.

Không thể kết luận chưa tải dữ liệu chỉ từ trạng thái `RUNNING`. Giữ định danh batch/session trong metadata commit hoặc manifest công bố giúp phục hồi liên kết. Khi bằng chứng xác nhận công bố hợp lệ, hoàn thiện bảng điều khiển bằng cơ chế phục hồi có kiểm soát thay vì ghi lại toàn bộ output.

Cách xử lý cụ thể tùy giao thức đích; điểm cốt lõi là phân biệt trạng thái quan sát chưa cập nhật với trạng thái dữ liệu chưa commit.

### Bài 5

Việc thay `event_time` bằng `_ingested_at` đã biến thời gian nghiệp vụ lịch sử thành thời gian nạp hiện tại. Backfill không làm sự kiện ngày 01/12 xảy ra vào ngày 10/12.

Giữ `event_time` gốc, `source_updated_at` nếu có, thời gian ingest mới, batch/session của backfill và tham chiếu nguồn gốc. Theo dõi riêng độ mới theo tiếp nhận dữ liệu và độ mới/độ trễ theo thời gian nghiệp vụ. Một cảnh báo tiếp nhận có thể hết sau backfill, trong khi biểu đồ thời gian sự kiện vẫn phản ánh dữ liệu lịch sử; đó là hai kết quả có ý nghĩa khác nhau.
