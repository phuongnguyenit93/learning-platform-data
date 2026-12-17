# Theo dõi consumer và hiệu năng sau khi chuyển đổi

## 1. Vì sao sao chép xong chưa phải di chuyển xong?

Một đợt di chuyển dữ liệu chỉ thực sự thành công khi các hệ thống sử dụng dữ liệu vẫn nhận đúng dữ liệu, vào đúng thời điểm và với hiệu năng chấp nhận được. Bảng đích có đủ số dòng không bảo đảm dashboard mở nhanh, API trả đúng kết quả hay mô hình máy học nhận đủ đặc trưng.

Trong bài này, **consumer** là bất kỳ đối tượng nào đọc hoặc phụ thuộc vào dữ liệu: người dùng BI, dashboard, API, tác vụ dbt, ứng dụng Spark, luồng streaming, tệp xuất cho đối tác hoặc pipeline tạo đặc trưng. Consumer có thể đọc trực tiếp bảng vừa chuyển, hoặc đọc gián tiếp qua view, mô hình trung gian và cache.

Theo dõi sau chuyển đổi có ba câu hỏi riêng biệt:

1. **Consumer có hoạt động không?** Kết nối, quyền truy cập, lịch chạy, lỗi và kết quả trả về.
2. **Dữ liệu có phục vụ đúng nhu cầu không?** Độ mới, tính đầy đủ, ngữ nghĩa và tính nhất quán của đầu ra.
3. **Chi phí phục vụ có hợp lý không?** Độ trễ, thông lượng, hàng đợi, tài nguyên và chi phí trên mỗi đơn vị công việc.

Chỉ nhìn CPU hoặc thời gian chạy pipeline sẽ bỏ sót hai câu hỏi đầu. Chỉ kiểm tra dữ liệu sẽ bỏ sót một truy vấn đang quét toàn bộ lakehouse thay vì đúng một phân vùng.

### Mục tiêu học tập

Sau bài học, người học có thể:

- Lập danh mục consumer và truy vết phụ thuộc để không bỏ quên hệ thống đọc dữ liệu cũ.
- Xây dựng đường cơ sở, chỉ số mức dịch vụ và ngưỡng giám sát theo từng loại consumer.
- Phân biệt lỗi kết nối, lỗi dữ liệu, hồi quy truy vấn và thiếu năng lực phục vụ.
- Thiết kế dashboard, cảnh báo và giai đoạn giám sát tăng cường sau chuyển đổi.
- Đưa ra quyết định tiếp tục, tạm dừng mở rộng hoặc quay về dựa trên bằng chứng.

## 2. Mô hình quan sát: từ nguồn đến trải nghiệm sử dụng

```mermaid
flowchart LR
    A[Nguồn và nhật ký thay đổi] --> B[Thu thập batch hoặc CDC]
    B --> C[Kho dữ liệu hoặc lakehouse mới]
    C --> D[Mô hình dbt và tác vụ Spark]
    D --> E[View và lớp phục vụ]
    E --> F[BI, API, export, ML]
    G[Chỉ số, log, truy vết và lineage] -. quan sát .-> B
    G -. quan sát .-> C
    G -. quan sát .-> D
    G -. quan sát .-> F
```

CDC là cơ chế thu nhận thay đổi dữ liệu từ nguồn. Lineage mô tả dữ liệu đi qua những bảng, mô hình và tác vụ nào trước khi đến consumer. Cả hai giúp xác định sự cố phát sinh ở đâu, nhưng không thay thế việc đo trực tiếp đầu ra mà consumer nhận được.

Ví dụ, độ trễ CDC là 5 giây không có nghĩa dashboard mới sau 5 giây. Tác vụ tổng hợp chạy mỗi giờ và cache BI tồn tại thêm 30 phút có thể chi phối trải nghiệm thực tế. Vì vậy cần phân biệt:

- Độ trễ thu thập vào lớp thô.
- Độ trễ biến đổi và công bố dữ liệu đã sẵn sàng đọc.
- Độ trễ cache hoặc refresh của consumer.
- Độ trễ đầu cuối từ thay đổi ở nguồn đến khi consumer thực sự đọc được kết quả.

Không cộng các giá trị p95 của từng chặng để suy ra p95 đầu cuối. Các phân vị không có tính cộng; muốn biết phân vị đầu cuối cần đo các khoảng thời gian đầu cuối trên cùng các sự kiện hoặc yêu cầu.

## 3. Bắt đầu bằng danh mục consumer

### 3.1. Một consumer cần những thông tin nào?

| Nhóm thông tin | Nội dung cần ghi |
|---|---|
| Định danh và trách nhiệm | Mã consumer ổn định, đội sở hữu, người trực, mức quan trọng |
| Hợp đồng dữ liệu | Bảng hoặc view đọc, khóa, schema, múi giờ, đơn vị tiền tệ, cách hiểu dữ liệu xóa |
| Đường truy cập | Endpoint cũ và mới, connector, tài khoản dịch vụ, quyền tối thiểu |
| Kiểu sử dụng | Truy vấn tương tác, API đồng bộ, batch theo lịch, streaming |
| Yêu cầu phục vụ | Độ trễ, tỷ lệ lỗi, độ mới, hạn hoàn thành, thông lượng |
| Phụ thuộc | Mô hình dbt, tác vụ Spark, cache, scheduler, bảng trung gian |
| Trạng thái chuyển đổi | Chưa chuyển, chạy đối chiếu, canary, đã chuyển, chờ xác nhận |
| Bằng chứng xác nhận | Kết quả kiểm tra, thời điểm đọc thành công, người duyệt kết thúc theo dõi |

Không dùng chỉ tên người dùng cơ sở dữ liệu làm mã consumer: nhiều dashboard có thể dùng chung một tài khoản. Có thể gắn mã qua nhãn truy vấn, tên ứng dụng hoặc metadata tác vụ. Cần chuẩn hóa nhãn giữa hệ thống cũ và mới để so sánh đúng đối tượng.

### 3.2. Tìm consumer ẩn

Kết hợp nhiều nguồn bằng chứng thay vì chỉ hỏi danh sách do các đội tự khai:

- Nhật ký truy vấn và kết nối trong một khoảng đủ bao phủ chu kỳ kinh doanh.
- Metadata của BI, scheduler và tác vụ xuất dữ liệu.
- Lineage khai báo và lineage quan sát từ các lần chạy thực tế.
- Cấu hình kết nối, biến môi trường và secret reference đã được phép kiểm kê.
- Bằng chứng truy cập còn phát sinh trên hệ thống cũ sau thời điểm chuyển đổi.

Không có truy vấn hôm nay chưa chứng minh consumer đã ngừng dùng. Một báo cáo cuối tháng hoặc tệp xuất hàng tuần có thể chưa đến lịch. Đánh dấu rõ “chưa quan sát thấy”, không tự chuyển thành “không còn sử dụng”.

Quyền truy cập trên hệ thống mới cũng cần kiểm tra theo đúng vai trò consumer. Truy vấn thành công bằng tài khoản quản trị không chứng minh tài khoản dịch vụ có quyền đọc hoặc chính sách lọc hàng vẫn đúng.

## 4. Xây dựng đường cơ sở có thể so sánh

**Đường cơ sở** là tập số đo trước chuyển đổi dùng để hiểu hành vi bình thường. Không nên chỉ lấy một lần chạy nhanh nhất hoặc một trung bình toàn hệ thống.

### 4.1. Giữ các điều kiện so sánh rõ ràng

Đối với mỗi nhóm tải, ghi ít nhất:

- Consumer và phiên bản truy vấn hoặc pipeline.
- Khoảng thời gian, ngày trong tuần, lịch nguồn và quy mô dữ liệu.
- Số yêu cầu, mức đồng thời, tỷ lệ cache hit và số lần retry.
- Cấu hình tài nguyên, giới hạn workload, phiên bản connector và mã triển khai.
- Thời điểm dữ liệu sẵn sàng và những thay đổi nghiệp vụ cùng xảy ra.

Một cửa sổ sau chuyển đổi có ít người dùng hơn không thể chứng minh hệ thống nhanh hơn. Ngược lại, dữ liệu tăng gấp đôi có thể giải thích một phần độ chậm nhưng không tự miễn trừ vi phạm cam kết dịch vụ.

Tách hai mục đích đo:

1. **Kiểm tra trải nghiệm thực:** tính toàn bộ thời gian consumer phải chờ, kể cả hàng đợi và cache theo cách ứng dụng thực sự sử dụng.
2. **Chẩn đoán nguyên nhân:** so sánh các nhóm điều kiện tương đương, chẳng hạn cache lạnh với cache lạnh, cùng kiểu truy vấn và cùng mức đồng thời.

Không loại bỏ truy vấn lỗi hoặc chậm khỏi dashboard trải nghiệm chỉ vì muốn phép so sánh đẹp hơn. Nếu tách chúng cho phân tích, vẫn phải công bố tỷ lệ lỗi và timeout riêng.

### 4.2. Dùng phân vị và phân nhóm

- **p50:** mức điển hình của thời gian đáp ứng.
- **p95, p99:** phần đuôi chậm ảnh hưởng đến một nhóm người dùng hoặc yêu cầu.
- **Tỷ lệ lỗi:** số yêu cầu kết thúc lỗi chia tổng số yêu cầu trong cùng phạm vi đo.
- **Thông lượng:** số công việc hoàn thành trên một đơn vị thời gian.

Phải định nghĩa yêu cầu được đếm ở tầng nào. Một yêu cầu API được thử lại ba lần vẫn có thể là một yêu cầu nghiệp vụ nhưng tạo ra ba lần thực thi SQL. Giữ cả số liệu yêu cầu nghiệp vụ và số lần thực thi giúp phát hiện retry đang che khuất lỗi.

Không lấy trung bình các p95 theo phút để tính p95 trong ngày. Hãy tính lại từ mẫu gốc hoặc hợp nhất cấu trúc phân phối mà công cụ đo hỗ trợ. Một consumer có rất ít yêu cầu cần thêm kiểm tra chức năng và xem từng lần chạy, thay vì diễn giải quá mức một phân vị thiếu mẫu.

## 5. Chọn chỉ số theo hợp đồng phục vụ

SLI là chỉ số đo mức dịch vụ thực tế; SLO là mục tiêu mà chỉ số đó cần đáp ứng. Ngưỡng dưới đây chỉ là **ví dụ học tập**, không phải mặc định áp dụng cho mọi hệ thống.

| Loại consumer | SLI ưu tiên | Ví dụ SLO | Chỉ số chẩn đoán |
|---|---|---|---|
| Dashboard tương tác | Thời gian tải ở phía BI, lỗi refresh | p95 ≤ 3 giây trong cửa sổ tải đại diện | Hàng đợi, thời gian SQL, cache hit, số byte quét |
| API đọc dữ liệu | Độ trễ đầu cuối, tỷ lệ lỗi nghiệp vụ | p95 ≤ 250 ms; lỗi ≤ 0,1% theo cửa sổ đã thống nhất | Kết nối, timeout, retry, độ trễ lớp dữ liệu |
| Báo cáo theo lô | Thời điểm đầu ra sẵn sàng và đúng | Hoàn tất trước 06:30 mỗi ngày | Thời gian từng tác vụ, critical path, số phân vùng thiếu |
| Luồng sự kiện | Độ trễ đầu cuối, thiếu hoặc trùng sự kiện | p99 ≤ 60 giây trong cửa sổ tải đại diện | Lag theo partition, backlog, tốc độ xử lý |
| Pipeline đặc trưng | Độ mới và tính đầy đủ của đặc trưng | Đáp ứng hạn công bố theo hợp đồng | Null bất thường, khóa thiếu, lệch phân phối |

Đối với chỉ số lỗi, cần ghi rõ mẫu số và loại lỗi. “0 lỗi SQL” không bao gồm trường hợp truy vấn thành công nhưng trả rỗng do sai quyền lọc dữ liệu. Đối với batch, thành công kỹ thuật của tác vụ cuối cùng cũng chưa bảo đảm tệp xuất đã xuất hiện và consumer có thể mở được.

### 5.1. Độ mới không chỉ là MAX(event_time)

Có thể dùng khoảng cách từ hiện tại đến dấu mốc mới nhất như một tín hiệu, nhưng phải hiểu dấu mốc đó:

- `event_time`: thời gian sự kiện nghiệp vụ xảy ra.
- `source_commit_time`: thời gian thay đổi được ghi nhận ở nguồn, nếu nguồn cung cấp.
- `ingested_at`: thời gian hệ thống thu thập nhận thay đổi.
- `published_at`: thời gian phiên bản dữ liệu được công bố cho consumer.
- `observed_at`: thời gian consumer quan sát được phiên bản đó.

Một bản ghi có thời gian nằm trong tương lai có thể làm `MAX(event_time)` trông rất mới dù nhiều phân vùng đang thiếu. Một bảng không phát sinh dữ liệu vào ban đêm có thể bị báo cũ giả nếu bỏ qua lịch hoạt động.

Với batch, theo dõi phiên dữ liệu hoặc phân vùng **dự kiến phải có**, trạng thái đầy đủ và hạn công bố. Với streaming, theo dõi vị trí đã xử lý của từng partition và đo sự kiện đầu cuối có định danh khi phù hợp. Phải xử lý sai lệch đồng hồ và định nghĩa rõ watermark: watermark là ước lượng tiến độ thời gian sự kiện, không phải bằng chứng tuyệt đối rằng không còn dữ liệu đến muộn.

### 5.2. Hiệu năng đi cùng chất lượng và chi phí

Một thay đổi làm dashboard nhanh hơn bằng cách bỏ mất một nửa dữ liệu không phải tối ưu thành công. Nên đặt các hàng rào đồng thời:

- Đúng schema, kiểu dữ liệu và quyền truy cập.
- Đủ khóa hoặc phân vùng theo kỳ, không trùng ngoài quy tắc cho phép.
- Tổng hợp nghiệp vụ khớp trong sai số đã giải thích.
- Hiệu năng đáp ứng SLO.
- Chi phí trên mỗi truy vấn, mỗi lần refresh hoặc mỗi triệu sự kiện trong giới hạn.

Khi đối chiếu hệ thống cũ và mới, dùng cùng lát cắt dữ liệu hoặc cùng điểm chốt thay đổi. Nếu hai bên đọc ở hai thời điểm khác nhau, chênh lệch có thể đến từ cập nhật đang diễn ra chứ chưa chắc do lỗi di chuyển. Sai số phải được định nghĩa theo nghiệp vụ, không tự đặt tỷ lệ nới lỏng để cho qua dữ liệu tài chính hoặc số đếm yêu cầu chính xác.

## 6. Thiết kế thu thập tín hiệu

### 6.1. Ba lớp bằng chứng

| Lớp | Ví dụ dữ liệu quan sát | Câu hỏi trả lời |
|---|---|---|
| Consumer | Lần mở dashboard, yêu cầu API, lần nhận tệp | Người dùng thực sự có được phục vụ không? |
| Truy vấn và tác vụ | Query ID, run ID, model, thời gian chờ và thực thi | Công việc chậm hoặc lỗi ở bước nào? |
| Nền tảng | CPU, bộ nhớ, spill, I/O, số file, backlog | Vì sao bước đó bị ảnh hưởng? |

Mỗi lần chạy nên liên kết được `consumer_id`, `request_id` hoặc `run_id`, đích cũ/mới, phiên bản triển khai và phiên dữ liệu. Đánh dấu thời điểm canary, cutover, thay cấu hình, backfill và rollback trên biểu đồ để tránh gán mọi biến động cho riêng việc di chuyển.

Không đưa toàn bộ SQL, giá trị tham số hoặc dữ liệu khách hàng vào log một cách mặc định. Dùng mã mẫu truy vấn hoặc fingerprint đã loại bỏ literal theo khả năng của hệ thống. Fingerprint vẫn có thể lộ tên bảng hoặc cấu trúc nghiệp vụ, nên cần phân quyền, thời hạn lưu và quy trình che thông tin nhạy cảm.

Tránh nhãn chỉ số có quá nhiều giá trị như `request_id` hoặc câu SQL đầy đủ. Các giá trị này phù hợp hơn trong log hoặc trace có kiểm soát; chỉ số tổng hợp nên dùng tập nhãn hữu hạn như consumer, nhóm truy vấn và đích phục vụ.

### 6.2. Mẫu bản ghi đo truy vấn

Ví dụ dưới đây giả định hệ thống quan sát đã xuất các lần thực thi thành công và thất bại vào bảng `migration_query_observations`. Đây là bảng đo minh họa, không phải bảng có sẵn của mọi kho dữ liệu.

| Cột | Ý nghĩa |
|---|---|
| `completed_at` | Mốc kết thúc lần thực thi, kiểu timestamp có múi giờ |
| `consumer_id` | Consumer đã chuẩn hóa |
| `query_family` | Nhóm truy vấn có cùng mục đích |
| `target` | `old` hoặc `new` |
| `terminal_status` | `success`, `error`, `timeout` hoặc `cancelled` |
| `elapsed_ms` | Thời gian từ gửi yêu cầu đến kết thúc, gồm thời gian chờ |
| `queue_ms` | Phần thời gian chờ, nếu đo được |
| `bytes_scanned` | Lượng dữ liệu quét, nếu công cụ cung cấp |

Cần thu thập cả lần timeout, hủy và lỗi. Các công việc đang chạy chưa nằm trong bảng kết thúc phải được quan sát riêng để phát hiện tác vụ treo. Đảm bảo thời gian không âm và không thay giá trị không biết bằng số 0.

Ví dụ SQL theo cú pháp PostgreSQL, dùng để tổng hợp log đo đã thu thập:

```sql
WITH scoped AS (
    SELECT
        consumer_id,
        query_family,
        target,
        terminal_status,
        elapsed_ms,
        queue_ms,
        bytes_scanned
    FROM migration_query_observations
    WHERE completed_at >= TIMESTAMPTZ '2026-01-15 00:00:00+00'
      AND completed_at <  TIMESTAMPTZ '2026-01-16 00:00:00+00'
      AND target IN ('old', 'new')
)
SELECT
    consumer_id,
    query_family,
    target,
    COUNT(*) AS executions,
    COUNT(*) FILTER (
        WHERE terminal_status IN ('error', 'timeout')
    ) AS failed_executions,
    COUNT(*) FILTER (
        WHERE terminal_status = 'cancelled'
    ) AS cancelled_executions,
    100.0 * COUNT(*) FILTER (
        WHERE terminal_status IN ('error', 'timeout')
    ) / NULLIF(COUNT(*), 0) AS failure_pct,
    COUNT(*) FILTER (
        WHERE terminal_status = 'success' AND elapsed_ms IS NOT NULL
    ) AS latency_samples,
    percentile_cont(0.95) WITHIN GROUP (ORDER BY elapsed_ms)
        FILTER (WHERE terminal_status = 'success') AS success_p95_ms,
    AVG(queue_ms) AS mean_queue_ms,
    SUM(bytes_scanned) AS total_bytes_scanned
FROM scoped
GROUP BY consumer_id, query_family, target
ORDER BY consumer_id, query_family, target;
```

Cửa sổ trên là ví dụ cố định, dùng khoảng nửa mở `[bắt đầu, kết thúc)` để không đếm lặp ở ranh giới. Truy vấn đo p95 **chỉ của lần thành công**, vì vậy không được trình bày riêng con số này như độ trễ của toàn bộ yêu cầu. `failure_pct` cũng chưa phải SLI lỗi API: nó đếm lần thực thi và tách hủy thành nhóm riêng. Cần ánh xạ kết quả sang hợp đồng consumer và phân biệt người dùng chủ động hủy với hệ thống hủy vì quá tải.

Đối với thời gian chờ và byte quét, kiểm tra tỷ lệ bản ghi thiếu số đo. `AVG` và `SUM` bỏ qua `NULL`; thiếu telemetry không đồng nghĩa không có chi phí. Log trùng hoặc mất cũng làm sai mẫu số, nên pipeline quan sát phải có kiểm tra chất lượng riêng.

Truy vấn cũ và mới trong cùng ngày có thể là canary với tỷ trọng tải khác nhau. Chỉ so sánh sau khi xác nhận hai nhóm đủ tương đồng. Với baseline ở ngày khác, chạy cùng phép tổng hợp trên cửa sổ baseline rồi ghép theo consumer, nhóm truy vấn và điều kiện tải, không ghép chỉ bằng tên bảng.

## 7. Từ chỉ số đến chẩn đoán hiệu năng

### 7.1. Phân rã thời gian trước khi tối ưu

Thời gian consumer chờ thường gồm kết nối, hàng đợi, thực thi, truyền kết quả và xử lý ở ứng dụng. Chọn lớp gây chậm trước khi tăng tài nguyên.

| Dấu hiệu | Giả thuyết cần kiểm tra | Bằng chứng nên lấy |
|---|---|---|
| Queue tăng, thực thi tương đối ổn | Thiếu slot hoặc bị workload khác tranh tài nguyên | Đồng thời, giới hạn workload, lịch backfill |
| Byte quét tăng rõ | Mất lọc phân vùng, đổi kiểu predicate, khác layout | Kế hoạch thực thi, phân vùng và file được đọc |
| Join chậm, một số tác vụ rất dài | Lệch phân phối khóa hoặc thay đổi kế hoạch join | Phân bố kích thước partition, thống kê khóa, task duration |
| Spill và I/O tăng | Bộ nhớ không đủ hoặc intermediate lớn | Spill bytes, kích thước join, bộ nhớ mỗi tác vụ |
| SQL nhanh nhưng dashboard chậm | Cache, connector hoặc tải kết quả | Trace BI, thời gian truyền, số dòng trả về |
| Tác vụ không lỗi nhưng đầu ra cũ | Lịch chạy, phụ thuộc hoặc cache chưa đổi | Phiên dữ liệu đã công bố và mốc refresh |

Đổi một yếu tố có kiểm soát, đo lại cùng nhóm tải và giữ bằng chứng trước/sau. Không vừa thay layout, tăng tài nguyên, đổi truy vấn và thay connector rồi kết luận một thay đổi duy nhất đã sửa lỗi.

### 7.2. Các điểm thường gặp trong kho dữ liệu và lakehouse

- **Thống kê và kế hoạch truy vấn:** sau nạp dữ liệu lớn, kiểm tra thống kê và kế hoạch theo khả năng của engine; không mặc định mọi engine dùng cùng lệnh cập nhật thống kê.
- **Partition pruning:** xác nhận điều kiện lọc thực sự giúp bỏ qua phân vùng. Ép kiểu hoặc biến đổi cột lọc có thể ảnh hưởng khả năng tối ưu tùy engine.
- **Nhiều file nhỏ:** chi phí lập kế hoạch và mở file có thể tăng dù tổng dữ liệu không đổi. Đo số file, kích thước và thời gian lập kế hoạch trước khi chọn chiến lược hợp nhất.
- **Phân phối dữ liệu và join:** bố trí vật lý mới có thể làm tăng trao đổi dữ liệu hoặc làm lộ khóa bị lệch.
- **Tài nguyên dùng chung:** backfill, tác vụ bảo trì và truy vấn người dùng có thể tranh tài nguyên; kiểm tra workload isolation thay vì chỉ tăng toàn cụm.
- **Cache và kết nối:** endpoint đã đổi nhưng một số worker giữ connection pool hoặc cache cũ, tạo ra đường phục vụ hỗn hợp.

Với Spark, phân tích riêng thời gian chờ khởi tạo, thời gian job, stage và task. Một vài task kéo dài hơn nhiều so với phần còn lại gợi ý cần kiểm tra skew hoặc partition lớn, không phải bằng chứng tự động rằng phải tăng số executor. Với dbt, theo dõi cả kết quả test và thời gian từng model; chạy thành công không chứng minh materialization mới có cùng đặc tính hiệu năng hoặc dữ liệu mới đúng hạn.

Các thao tác thay layout, bảo trì bảng hoặc tăng tài nguyên có thể gây tải và phát sinh chi phí. Bài học chỉ mô tả cách ra quyết định; mọi thay đổi vận hành phải theo quy trình đã phê duyệt, có phạm vi, cửa sổ thực hiện và cách quay lui.

## 8. Cảnh báo phải dẫn đến hành động

### 8.1. Tách cảnh báo triệu chứng và tín hiệu chẩn đoán

Ưu tiên đánh thức người trực vì ảnh hưởng consumer: API vượt SLO, báo cáo quá hạn, dữ liệu chưa công bố hoặc kiểm tra nghiệp vụ nghiêm trọng thất bại. CPU cao hoặc số file tăng thường là thông tin hỗ trợ; mức khẩn cấp phụ thuộc quan hệ với ảnh hưởng thực tế.

Một cấu hình cảnh báo cần trả lời:

1. Đo consumer và phạm vi nào?
2. Cửa sổ đánh giá bao lâu, cần bao nhiêu mẫu?
3. Ngưỡng cảnh báo và ngưỡng khẩn cấp là gì?
4. Ai nhận, cần làm gì trước, khi nào chuyển cấp?
5. Điều kiện nào kết thúc cảnh báo?

Ví dụ mô tả chính sách cho dashboard quan trọng:

```text
Điều kiện mục tiêu: p95 thời gian tải <= 3.000 ms.
Cảnh báo: p95 > 3.000 ms ở hai cửa sổ 15 phút liên tiếp,
          mỗi cửa sổ có ít nhất 100 lần tải hợp lệ.
Song song: cảnh báo riêng cho timeout, lỗi và dữ liệu quá hạn.
Thiếu mẫu: không kết luận đạt; dùng kiểm tra tổng hợp và xem lần tải thực.
Thông báo: đội sở hữu BI, kèm consumer_id và phiên triển khai.
Xử lý: xem hàng đợi, SQL chiếm chi phí và phiên dữ liệu; không tự tăng tài nguyên.
Hết cảnh báo: hai cửa sổ đủ mẫu liên tiếp trở về trong mục tiêu.
```

Đây không phải cú pháp cấu hình cho một sản phẩm cụ thể. Cửa sổ, số mẫu và mức ưu tiên phải được thống nhất theo rủi ro. API có lượng tải lớn và yêu cầu khắt khe có thể cần phát hiện nhanh hơn; báo cáo chạy một lần mỗi ngày cần cảnh báo theo hạn chứ không dùng phân vị theo phút.

Đối với luồng dữ liệu, ghép lag với tốc độ phát sinh và xử lý. Backlog giảm trong lúc nguồn tạm ngừng phát sinh không chứng minh hệ thống chịu được tải bình thường. Với counter, tính tốc độ theo công cụ có xử lý reset và không lấy chênh lệch âm sau khi tiến trình khởi động lại làm thông lượng âm.

### 8.2. Tránh mất tín hiệu trong giai đoạn chuyển đổi

Gắn nhãn đường cũ và mới để so sánh, nhưng không nhân đôi mọi cảnh báo đến mức gây nhiễu. Các lần chạy shadow không phục vụ người dùng cần tách khỏi SLI production. Đồng thời vẫn giữ cảnh báo cho shadow nếu mục đích của nó là phát hiện lệch dữ liệu.

Nếu tạm giảm nhiễu trong cửa sổ bảo trì, phải có người chịu trách nhiệm, thời hạn tự khôi phục và tín hiệu bảo vệ consumer quan trọng. Không tắt toàn bộ giám sát chỉ vì dự kiến có biến động lúc cutover.

## 9. Kịch bản minh họa và cách đọc kết quả

Một nhóm chuyển lớp phục vụ phân tích đơn hàng sang lakehouse mới. Các số liệu sau là **giả định độc lập cho bài học**, được đo trên các cửa sổ tải đại diện đã phân nhóm theo cùng điều kiện sử dụng.

| Consumer | Trước chuyển đổi | Sau chuyển đổi | Yêu cầu |
|---|---|---|---|
| Dashboard vận hành | p95 2,1 giây | p95 3,7 giây | p95 ≤ 3 giây |
| API tra cứu đơn | p95 190 ms, lỗi 0,04% | p95 215 ms, lỗi 0,06% | p95 ≤ 250 ms, lỗi ≤ 0,1% |
| Báo cáo hằng ngày | Sẵn sàng 06:12 | Sẵn sàng 06:24 | Trước 06:30, cùng múi giờ nghiệp vụ |
| Luồng cập nhật trạng thái | p99 đầu cuối 35 giây | p99 đầu cuối 92 giây | p99 ≤ 60 giây |

Tỷ lệ hồi quy độ trễ dashboard:

```text
(3,7 - 2,1) / 2,1 × 100% ≈ 76,2%
```

Dashboard vừa chậm hơn baseline vừa vi phạm SLO. API chậm hơn nhưng còn trong mục tiêu; vẫn cần theo dõi dung lượng dự phòng và xu hướng lỗi. Báo cáo chưa trễ hạn, nhưng phần dự phòng giảm từ 18 phút xuống 6 phút. Luồng trạng thái vi phạm mục tiêu đầu cuối, dù bộ thu CDC có thể vẫn báo lag thấp.

Không nên lấy trung bình bốn consumer để kết luận toàn bộ quá trình “đạt”. Consumer quan trọng bị ảnh hưởng cần được xử lý độc lập. Hướng điều tra đầu tiên:

1. Với dashboard, tách thời gian BI khỏi SQL, kiểm tra hàng đợi và lượng dữ liệu quét theo nhóm truy vấn.
2. Với luồng trạng thái, xác định chặng tạo ra khoảng chờ bằng cùng mã sự kiện; kiểm tra cả biến đổi, công bố và cache.
3. Với báo cáo, xem đường tác vụ quyết định thời điểm hoàn thành, không chỉ tổng thời gian CPU.
4. Với API, kiểm tra tải cao điểm, timeout và retry để bảo đảm số liệu đang phản ánh yêu cầu người dùng.

Giả sử dashboard quét nhiều dữ liệu hơn sau khi một điều kiện lọc ngày bị thay bằng phép biến đổi trên cột, còn luồng trạng thái phải chờ tác vụ công bố theo lịch. Đây là hai giả thuyết có thể kiểm chứng bằng kế hoạch truy vấn và mốc công bố, không phải kết luận chỉ từ bảng số liệu. Sửa từng nguyên nhân, đo lại và chạy kiểm tra dữ liệu trước khi tăng tỷ lệ consumer dùng đường mới.

## 10. Tổ chức giai đoạn theo dõi tăng cường

### 10.1. Trước và ngay sau cutover

**Trước cutover:**

- Chốt danh mục consumer, SLO và người có quyền quyết định dừng hoặc quay về.
- Kiểm tra dashboard quan sát, đường gửi cảnh báo và runbook bằng thử nghiệm phù hợp.
- Ghi baseline, phiên cấu hình, điểm chốt dữ liệu và giới hạn an toàn cho canary.
- Xác định cách giữ dữ liệu và điểm tiếp tục nếu cần đổi lại đường đọc.

**Trong những cửa sổ phục vụ đầu tiên:**

- Chạy kiểm tra kết nối và truy vấn nghiệp vụ bằng vai trò consumer thật hoặc vai trò kiểm thử tương đương.
- Xác minh phiên dữ liệu đã sẵn sàng, không chỉ endpoint trả thành công.
- Theo dõi consumer canary, so sánh chất lượng và hiệu năng trước khi mở rộng.
- Kiểm tra lượng truy cập còn lại trên hệ thống cũ và giải thích từng nhóm.

**Qua các chu kỳ tiếp theo:**

- Quan sát giờ cao điểm, các lịch batch, retry, bảo trì và báo cáo ít chạy.
- Xác nhận tải backfill hoặc bảo trì không làm suy giảm consumer production.
- Ghi nhận thay đổi chi phí cùng khối lượng công việc, không chỉ tổng hóa đơn.
- Yêu cầu chủ consumer xác nhận kết quả nghiệp vụ cho nhóm quan trọng.

Không có thời lượng theo dõi cố định phù hợp mọi hệ thống. Một ngày đủ tải không thay thế được việc kiểm tra báo cáo cuối tuần hoặc cuối tháng. Nếu chưa thể đợi chu kỳ hiếm, cần kiểm thử đại diện đã thỏa thuận và ghi rõ phần chưa được quan sát thực tế.

### 10.2. Quyết định tạm dừng hoặc quay về

Nên tạm dừng mở rộng khi có consumer quan trọng vi phạm SLO chưa rõ nguyên nhân, dữ liệu sai hoặc thiếu, mất khả năng quan sát hay chi phí vượt hàng rào đã thống nhất.

Quay lại đường đọc cũ không phải lúc nào cũng an toàn. Trước quyết định, xác minh:

- Hệ thống cũ còn được cập nhật đến đâu và có đủ dữ liệu để phục vụ không?
- Có thay đổi schema, ghi mới hoặc dữ liệu chỉ tồn tại ở hệ thống mới không?
- Consumer có cần làm mới cache, kết nối hoặc checkpoint không?
- Đổi đường đọc có gây xử lý lặp, mất sự kiện hoặc tái gửi đầu ra không?
- Ai điều phối, thông báo và xác nhận phục hồi?

Runbook phải mô tả cách bảo toàn dữ liệu và đối soát sau phục hồi. Không chỉ ghi “đổi connection string về bản cũ”. Nếu hệ thống cũ đã ngừng đồng bộ, quay về có thể phục vụ dữ liệu cũ hơn và làm sự cố nặng thêm.

### 10.3. Tiêu chí kết thúc

Chỉ đề nghị kết thúc theo dõi tăng cường khi:

- Consumer trong phạm vi đã được xác nhận, các trường hợp chưa quan sát có kế hoạch rõ ràng.
- SLO và kiểm tra chất lượng đạt qua các chu kỳ đại diện đã thống nhất.
- Những lần đọc còn lại trên hệ thống cũ đã được xử lý hoặc có ngoại lệ có chủ sở hữu.
- Chi phí và dung lượng dự phòng nằm trong giới hạn được chấp nhận.
- Cảnh báo, lineage, quyền truy cập và tài liệu vận hành đã cập nhật.
- Chủ consumer và đội vận hành biết nơi xem tín hiệu, cách xử lý và trách nhiệm của mình.

Kết thúc theo dõi tăng cường không đồng nghĩa tắt giám sát thường xuyên hoặc xóa hệ thống cũ ngay. Việc ngừng hệ thống cũ cần kế hoạch riêng về lưu trữ, tuân thủ, khả năng phục hồi và phê duyệt.

## 11. Bài tập tự kiểm tra

### Đề bài

Dùng kịch bản tại mục 9 và các dữ kiện bổ sung sau:

- Dashboard có đủ mẫu; lỗi tải vẫn được ghi ở chỉ số riêng.
- Tỷ lệ lỗi API được đo ở tầng yêu cầu nghiệp vụ, gồm kết quả cuối sau retry.
- Báo cáo 06:24 đủ phân vùng và đã được consumer đọc thành công.
- Chỉ số CDC thấp nhưng chưa có phân rã độ trễ đầu cuối của luồng trạng thái.
- Kiểm tra dữ liệu trọng yếu hiện đạt trên cùng điểm chốt dữ liệu.

Hãy trả lời:

1. Consumer nào vi phạm SLO đã nêu? Consumer nào cần chú ý dù chưa vi phạm?
2. Nêu ba bằng chứng cần lấy trước khi tăng tài nguyên cho dashboard.
3. Vì sao lag CDC thấp không đủ để đóng sự cố luồng trạng thái?
4. Có thể quyết định ngừng hệ thống cũ chỉ từ dữ kiện này không?
5. Thiết kế một dòng checklist để chủ báo cáo xác nhận hằng ngày.

### Gợi ý tự đối chiếu

1. Dashboard và luồng trạng thái vi phạm. API còn trong mục tiêu nhưng xấu hơn baseline; báo cáo còn đúng hạn với dự phòng chỉ 6 phút.
2. Cần thời gian chờ so với thực thi, kế hoạch và lượng dữ liệu quét, mức đồng thời cùng tải nền. Cũng kiểm tra thời gian xử lý phía BI để tránh tối ưu sai tầng.
3. CDC chỉ bao phủ chặng thu thập. Biến đổi, công bố và cache có thể làm sự kiện đến consumer muộn; phải đo cùng sự kiện đầu cuối.
4. Chưa. Còn hồi quy cần xử lý, thiếu bằng chứng cho các chu kỳ hiếm và chưa biết hệ thống cũ có consumer ẩn hay không. Đúng dữ liệu tại một điểm chốt không thay thế tiêu chí vận hành.
5. Ví dụ: “Ngày nghiệp vụ, phiên dữ liệu dự kiến, đủ phân vùng, thời điểm công bố, thời điểm đọc thành công, kiểm tra tổng nghiệp vụ, người xác nhận, liên kết lần chạy”.

## 12. Ghi nhớ

Theo dõi sau di chuyển là chứng minh rằng **consumer vẫn nhận đúng dữ liệu, đúng hạn, với hiệu năng và chi phí phù hợp**. Bắt đầu từ danh mục consumer và hợp đồng phục vụ, đo trải nghiệm đầu cuối, rồi dùng log truy vấn, lineage và chỉ số nền tảng để giải thích nguyên nhân. Chỉ tăng phạm vi chuyển đổi hoặc kết thúc theo dõi khi có bằng chứng, không dựa vào việc pipeline đã báo màu xanh.
