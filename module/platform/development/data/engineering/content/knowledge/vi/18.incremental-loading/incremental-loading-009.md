# So sánh kết quả tăng dần với full refresh để phát hiện sai lệch

Một pipeline tăng dần có thể chạy thành công, tiến watermark tới cuối nguồn và vẫn giữ sai trạng thái đích. Một cập nhật cũ chưa bị thay, một hàng đã xóa còn đóng góp hoặc một nhóm ngày chưa được tính lại đều có thể tồn tại mà không gây lỗi thực thi.

Full refresh tạo một kết quả bằng cách tính lại toàn phạm vi đã xác định. So sánh nó với kết quả tăng dần giúp phát hiện phần lịch sử mà đường incremental không cập nhật đúng. Phép so sánh chỉ có giá trị khi hai bên cùng phạm vi dữ liệu, cùng định nghĩa đầu ra và có một ranh giới quan sát nhất quán.

Bài học trình bày cách chuẩn bị hai candidate, kiểm tra cấu trúc và grain, đối chiếu theo khóa/nội dung rồi kiểm tra metric phụ thuộc. Dữ kiện và SQL là ví dụ học tập; bài không báo cáo đã chạy full refresh, dbt, Spark hoặc một hệ quản trị cụ thể.

## 1. Đối chiếu full refresh nhằm kiểm tra điều gì?

### 1.1. Hai đường tính, một hợp đồng đầu ra

Với cùng tập đầu vào đã chốt và cùng định nghĩa, đường tăng dần cần hội tụ về kết quả tương đương đường tính lại theo hợp đồng nghiệp vụ. Hai bên không nhất thiết có cùng số attempt, timestamp chạy hoặc bố trí file.

Phép so sánh nên tập trung vào:

```text
cùng tập khóa nghiệp vụ
cùng trạng thái và giá trị có ý nghĩa
cùng version/marker cần cho khôi phục
cùng metric và ranh giới nhóm
cùng phạm vi nguồn đã được xử lý và công bố
```

Operational metadata có thể khác có chủ đích. Cần tách nó khỏi payload nghiệp vụ khi so, nhưng vẫn giữ để truy vết và xác nhận input coverage.

### 1.2. Full refresh không tự là nguồn chân lý tuyệt đối

Hai đường có thể dùng chung một lỗi SQL, cùng mapping sai hoặc cùng nguồn không đầy đủ. Nếu cả hai cùng lọc PAID trước khi chọn trạng thái mới nhất, chúng có thể cho kết quả giống nhau nhưng vẫn sai nghiệp vụ.

Full refresh là một tham chiếu tính toán cần kiểm chứng. Nên kết hợp bất biến độc lập, expected tính tay cho fixture, đối soát nguồn có thẩm quyền và các tình huống mà hai cách thực thi có nguy cơ khác nhau.

Một kết quả khớp chứng minh sự tương đương trong phạm vi đã kiểm tra, không chứng minh mọi dữ liệu tương lai hoặc mọi trường hợp chưa thử đều đúng.

### 1.3. Sai lệch không chỉ là tổng khác nhau

Có thể có:

- Khóa thiếu hoặc thừa ở đường tăng dần.
- Hai hàng cùng khóa tại một đích append.
- Version cũ hoặc trạng thái xóa không còn được giữ.
- Cùng version nhưng payload khác nhau.
- Tổng toàn kỳ bằng nhau nhưng phân bổ theo ngày/khách hàng sai.
- Nội dung nghiệp vụ khớp nhưng watermark hoặc publication chưa được xác nhận.

Do đó, so count và sum là một lớp kiểm tra, không thay phép so tập khóa và nội dung.

## 2. Chốt phạm vi so sánh trước khi chạy

### 2.1. Một bản mô tả chung cho hai candidate

Có thể xác định:

```text
source snapshot hoặc log prefix
tập partition và start/end position theo đúng miền thứ tự
snapshot/reference versions
logic/metric definition version
timezone, đơn vị và quy tắc null
grain và tập cột nghiệp vụ cần so
phạm vi đích/snapshot của từng candidate
```

Nếu full refresh đọc nguồn mới hơn, phần khác biệt có thể chỉ là thay đổi hợp lệ xảy ra sau mốc đường tăng dần đã chốt. Không kết luận incremental sai trước khi căn hai bên về cùng phạm vi.

Nếu nguồn đang chạy, có thể dùng snapshot/version đọc hoặc log prefix hữu hạn đã xác nhận. Hai câu query thực thi gần nhau trên một bảng mutable chưa chắc thấy cùng dữ liệu.

### 2.2. Điểm khởi đầu của full refresh phải đủ

Nếu cần trạng thái hiện tại từ lịch sử thay đổi, full refresh phải có snapshot ban đầu và phần log tiếp theo đủ để tái tạo. Chỉ đọc log còn giữ sau khi các bản tạo đầu tiên đã hết hạn có thể thiếu nhiều thực thể.

Ngược lại, nạp snapshot hiện tại rồi áp lại toàn lịch sử cũ mà không có quy tắc version/ranh giới đúng có thể tạo tác động lặp hoặc sai marker.

Ghi rõ state khởi đầu của đường tính lại. Không gọi một job đang dùng state đích cũ là full refresh sạch nếu đó không phải chủ đích của phép kiểm tra.

### 2.3. Tách tính toán tham chiếu khỏi công bố

Chạy full refresh vào candidate/staging độc lập giúp xem diff trước khi thay dữ liệu người dùng đang sử dụng. Kết quả tham chiếu không nên tự ghi đè production trong lúc vẫn đang kiểm tra nó.

Nếu cần thay thế sau khi xác định lỗi, dùng quy trình công bố có kiểm soát mốc đầu vào, quyền ghi và khả năng chống writer cũ ghi lại. “Full refresh đã chạy xong” không tự là quyền công bố hoặc bằng chứng đầu ra đã đúng.

## 3. Bộ dữ liệu thực hành

Xét log bất biến `checkout` trong snapshot S42, với seq 100–109. Prefix hoàn chỉnh được chốt tại end position 110, theo quy ước vị trí đọc kế tiếp. Đây là bảo đảm của fixture, không suy ra cho mọi sequence tự tăng ở database thật.

State khởi đầu của lượt dựng lại là rỗng. Không có các order khác trong phạm vi bài. Tất cả ngày dùng UTC năm 2026; amount dùng cùng một đơn vị học tập và không chỉ định loại tiền.

Upsert là ảnh giá trị thay thế. Version tăng theo từng order. Delete giữ version trong state kiểm soát và loại order khỏi tập hoạt động.

### 3.1. Mười thay đổi nguồn

| Seq | Order | Version | Op | Created date UTC | Status | Amount |
|---:|---|---:|---|---|---|---:|
| 100 | O1 | 1 | upsert | 2026-05-01 | PAID | 100 |
| 101 | O2 | 1 | upsert | 2026-05-01 | PAID | 80 |
| 102 | O3 | 1 | upsert | 2026-05-02 | PAID | 50 |
| 103 | O4 | 1 | upsert | 2026-05-02 | PAID | 40 |
| 104 | O5 | 1 | upsert | 2026-05-01 | PAID | 60 |
| 105 | O1 | 2 | upsert | 2026-05-01 | PAID | 110 |
| 106 | O1 | 3 | upsert | 2026-05-01 | PAID | 120 |
| 107 | O2 | 2 | upsert | 2026-05-01 | CANCELLED | 80 |
| 108 | O3 | 2 | delete | 2026-05-02 | Đã xóa | — |
| 109 | O5 | 2 | upsert | 2026-05-01 | PAID | 90 |

Dấu `—` không phải amount 0. State delete không có amount hoạt động để tính vào metric.

Bộ dữ liệu không có cùng order/version khác payload hoặc khóa thiếu. Nếu gặp chúng ở nguồn thật, phải xử lý xung đột trước khi dùng một phép rank để dựng tham chiếu.

### 3.2. Kết quả tham chiếu dựng lại

Sau kiểm tra dữ kiện và chọn version có thẩm quyền, candidate full refresh F là:

| Order | Latest version | Deleted? | Status | Created date UTC | Amount hoạt động |
|---|---:|---|---|---|---:|
| O1 | 3 | Không | PAID | 2026-05-01 | 120 |
| O2 | 2 | Không | CANCELLED | 2026-05-01 | 80 |
| O3 | 2 | Có | DELETED | 2026-05-02 | Không có |
| O4 | 1 | Không | PAID | 2026-05-02 | 40 |
| O5 | 2 | Không | PAID | 2026-05-01 | 90 |

Bài giữ marker xóa cùng cấu trúc state để có thể đối chiếu nó. Nếu đích thật dùng bảng hoạt động và kho marker riêng, cần dựng hai projection tương ứng thay vì đòi bảng hoạt động phải có hàng đã xóa.

### 3.3. Kết quả tăng dần có sai lệch để điều tra

Candidate I được báo đã xử lý tới cùng prefix 110, nhưng có nội dung sau:

| Order | Latest version | Deleted? | Status | Created date UTC | Amount hoạt động |
|---|---:|---|---|---|---:|
| O1 | 2 | Không | PAID | 2026-05-01 | 110 |
| O2 | 1 | Không | PAID | 2026-05-01 | 80 |
| O3 | 2 | Có | DELETED | 2026-05-02 | Không có |
| O5 | 2 | Không | PAID | 2026-05-01 | 60 |
| O9 | 1 | Không | CANCELLED | 2026-05-02 | 10 |

Candidate cố ý sai để thực hành phát hiện. Không tự sửa các hàng trong I trước khi ghi nhận diff. Dữ kiện không cung cấp lịch sử thực thi gây ra từng lỗi, nên phần chẩn đoán chỉ nêu giả thuyết và bằng chứng cần tìm, không khẳng định một nguyên nhân chưa được quan sát.

Metric phụ thuộc là count/sum của các order đang PAID, nhóm ngày tạo UTC. Nó là metric trạng thái tại prefix được chốt, không phải tổng tất cả các lần upsert hoặc tiền giao dịch thực thu.

### 3.4. Đề thực hành

Trước khi xem phần đối chiếu, hãy:

1. Kiểm tra grain của hai candidate: một state có thẩm quyền cho mỗi `(source, order_id)`.
2. So tập khóa toàn state và tập order đang hoạt động.
3. Liệt kê từng key thiếu, thừa hoặc khác nội dung; phân biệt version cũ với cùng version nhưng amount sai.
4. Tính count và tổng PAID toàn tập, rồi tính theo từng ngày.
5. Nêu vì sao cùng end position và cùng tổng toàn kỳ chưa đủ cho phép công bố I.

Giữ nguyên snapshot S42 và định nghĩa trong cả hai nhánh. Không thêm nguồn hoặc order ngoài bảng để giải thích sao cho các tổng khác nhau trở thành hợp lệ.

## 4. Chuẩn hóa projection trước khi so

### 4.1. So những cột có cùng ý nghĩa

Hai candidate cần được đưa về cùng schema logic: namespace, order ID, version, trạng thái xóa, status, ngày tạo UTC và amount đúng đơn vị.

Có thể bỏ khỏi phép so nội dung những trường như run ID, attempt time hoặc đường dẫn file khác nhau theo lần thực thi, nhưng vẫn giữ chúng ở metadata kiểm chứng. Không bỏ version hoặc delete marker chỉ vì chúng trông như cột kỹ thuật; chúng quyết định hành vi khi đọc lại.

Nếu một bên có surrogate key tạo ngẫu nhiên còn một bên cấp key khác, cần xác định có yêu cầu giữ cùng key đó không. Có thể so theo natural/business key và ánh xạ tương ứng, nhưng không tùy ý bỏ một trường mà consumer đang dùng như danh tính bền vững.

### 4.2. Chuẩn hóa không được che dữ liệu sai

Kiểu amount nên theo hợp đồng số học, ví dụ DECIMAL với precision/scale phù hợp. Không tự làm tròn mọi sai lệch lớn thành cùng số rồi báo khớp.

Với float, có thể cần tolerance tuyệt đối/tương đối đã công bố theo metric. Với các amount nguyên chính xác của bài, so bằng chính xác; không cần tolerance để che lỗi 30 của O5.

Null khác 0, chuỗi rỗng và trạng thái DELETED khác một order PAID amount 0. Case/whitespace của ID chỉ được chuẩn hóa khi hợp đồng định danh cho phép, không đổi tùy ý để giảm diff.

### 4.3. Cố định thời điểm quan sát đích

Nếu I tiếp tục được cập nhật trong lúc chạy các query diff, kiểm tra count và kiểm tra nội dung có thể nhìn hai snapshot khác nhau. Dùng một snapshot/transaction đọc hoặc bản sao candidate nhất quán theo khả năng nền tảng.

Ghi lại reference của F và I, cùng input coverage và logic version. Kết quả query rỗng chỉ có ý nghĩa đối với các bản đã được quan sát đó, không thay cho bằng chứng trên một bảng có thể đổi sau đó.
## 5. Dựng candidate full refresh có thể giải thích

### 5.1. Chọn trạng thái trước, lọc metric sau

Với fixture là ảnh thay thế có version theo order, có thể dựng current state từ log bằng cách chọn version cao nhất của mỗi khóa sau khi kiểm tra xung đột.

SQL minh họa:

```sql
WITH ranked_states AS (
    SELECT
        source,
        order_id,
        order_version,
        op,
        order_status,
        created_date,
        amount,
        source_seq,
        ROW_NUMBER() OVER (
            PARTITION BY source, order_id
            ORDER BY order_version DESC, source_seq DESC
        ) AS state_rank
    FROM normalized_source_s42
    WHERE source_seq >= 100
      AND source_seq < 110
)
SELECT
    source,
    order_id,
    order_version AS latest_version,
    CASE WHEN op = 'delete' THEN TRUE ELSE FALSE END AS is_deleted,
    CASE WHEN op = 'delete' THEN 'DELETED' ELSE order_status END AS order_status,
    created_date,
    CASE WHEN op = 'delete' THEN NULL ELSE amount END AS amount
FROM ranked_states
WHERE state_rank = 1;
```

Thứ tự seq phụ chỉ dùng để chọn lineage giữa các phiên bản cùng version đã được xác nhận nhất quán. Nó không được dùng để chọn một payload khi cùng order/version khác nội dung. Fixture không có xung đột đó.

Không lọc `order_status = 'PAID'` trước rank. Làm vậy có thể loại CANCELLED version 2 của O2 rồi giữ PAID version 1 như trạng thái hiện tại. Không loại delete khỏi lịch sử trước khi chọn state, vì O3 sẽ có thể bị khôi phục từ upsert cũ.

Mô hình này không áp cho mọi log delta hoặc chuỗi chuyển trạng thái bắt buộc. Nếu mỗi bước cần được áp dụng tuần tự, tham chiếu full refresh phải dùng đúng phép tính đó và đủ state khởi đầu.

### 5.2. Kiểm chứng F bằng dữ kiện độc lập

Có thể kiểm từng order từ mười dòng nguồn:

```text
O1: v1/100 -> v2/110 -> v3/120, cuối PAID/120.
O2: v1 PAID/80 -> v2 CANCELLED/80.
O3: v1 PAID/50 -> v2 delete.
O4: chỉ có v1 PAID/40.
O5: v1 PAID/60 -> v2 PAID/90.
```

Expected tính tay ở mục 3 khớp quy tắc này. Dùng nó kiểm cả F thay vì mặc định mọi output của một job mang tên full refresh là đúng.

Với nguồn lớn, có thể có thêm snapshot trạng thái có thẩm quyền hoặc các invariant độc lập. Dùng chung code tạo F và I giúp thống nhất định nghĩa nhưng có thể tạo lỗi tương quan; bộ kiểm chứng cần những trường hợp độc lập có khả năng phát hiện lỗi chung.

## 6. Kiểm tra grain trước phép so theo khóa

### 6.1. Khóa không thiếu và không trùng

Hai bảng logic `full_candidate` và `incremental_candidate` có cùng các cột chuẩn hóa. Trước tiên kiểm tra khóa bắt buộc:

```sql
SELECT *
FROM incremental_candidate
WHERE source IS NULL OR order_id IS NULL;
```

Chạy kiểm tra tương ứng trên F. Sau đó kiểm tra uniqueness:

```sql
SELECT source, order_id, COUNT(*) AS row_count
FROM incremental_candidate
GROUP BY source, order_id
HAVING COUNT(*) > 1;
```

Với fixture, hai bên đều có key hợp lệ và duy nhất. Điều đó chỉ cho phép chuyển tới bước so key/nội dung, chưa có nghĩa I đúng.

Nếu một bên trùng key, FULL OUTER JOIN có thể tạo nhiều tổ hợp cho cùng key và làm số mismatch khó diễn giải. Cần giữ hồ sơ duplicate và giải quyết hoặc so theo grain có danh tính hàng rõ. Không âm thầm `SELECT DISTINCT` để bỏ mất bằng chứng.

### 6.2. Count toàn bảng là tín hiệu, không là chứng minh

F và I đều có năm hàng state kiểm soát, gồm marker O3. Cả hai đều có bốn order không bị xóa. Hai con số đó khớp nhưng tập khóa khác nhau.

Không chỉ so số hàng mà bỏ qua danh tính. Thiếu O4 và thừa O9 có thể bù nhau về count, trong khi ý nghĩa dữ liệu hoàn toàn khác.

Nếu một bên chỉ cung cấp active view còn một bên gồm marker, cần dựng các projection có cùng grain trước khi so. Không gọi marker của bên F là “hàng thừa” chỉ vì bên I dùng một mô hình lưu trữ khác.

## 7. So tập khóa và payload bằng FULL OUTER JOIN

Sau khi xác nhận key duy nhất, có thể phân loại mỗi key của hợp hai tập vào một nhóm hành động chính.

SQL minh họa dùng `IS DISTINCT FROM` để so null an toàn; dialect không hỗ trợ cần viết biểu thức tương đương, không thay bằng `<>` khi null có ý nghĩa.

```sql
WITH compared AS (
    SELECT
        COALESCE(f.source, i.source) AS source,
        COALESCE(f.order_id, i.order_id) AS order_id,
        f.latest_version AS full_version,
        i.latest_version AS incremental_version,
        f.is_deleted AS full_deleted,
        i.is_deleted AS incremental_deleted,
        f.order_status AS full_status,
        i.order_status AS incremental_status,
        f.created_date AS full_created_date,
        i.created_date AS incremental_created_date,
        f.amount AS full_amount,
        i.amount AS incremental_amount,
        CASE
            WHEN f.order_id IS NULL THEN 'EXTRA_IN_INCREMENTAL'
            WHEN i.order_id IS NULL THEN 'MISSING_IN_INCREMENTAL'
            WHEN f.latest_version IS DISTINCT FROM i.latest_version
              OR f.is_deleted IS DISTINCT FROM i.is_deleted
              OR f.order_status IS DISTINCT FROM i.order_status
              OR f.created_date IS DISTINCT FROM i.created_date
              OR f.amount IS DISTINCT FROM i.amount
            THEN 'CONTENT_MISMATCH'
            ELSE 'MATCH'
        END AS comparison_result
    FROM full_candidate f
    FULL OUTER JOIN incremental_candidate i
        ON f.source = i.source
       AND f.order_id = i.order_id
)
SELECT *
FROM compared
WHERE comparison_result <> 'MATCH'
ORDER BY source, order_id;
```

COALESCE ở key chỉ chọn danh tính của bên hiện diện. Không COALESCE amount null thành 0 để so payload, vì không có amount hoạt động ở delete khác một giá trị số bằng 0.

Phép so áp trên snapshot F/I đã chốt. Nếu cơ sở dữ liệu không hỗ trợ FULL OUTER JOIN, có thể kết hợp join hai phía theo logic tương đương, nhưng vẫn cần tránh tạo trùng nhóm và giữ rõ key chỉ có ở một bên.

### 7.1. Kết quả đối chiếu của fixture

| Order | Phân loại | F mong đợi | I thực tế trong ví dụ | Sai lệch |
|---|---|---|---|---|
| O1 | CONTENT_MISMATCH | v3 PAID/120 | v2 PAID/110 | State còn version cũ, amount thiếu 10 |
| O2 | CONTENT_MISMATCH | v2 CANCELLED/80 | v1 PAID/80 | Thiếu trạng thái mới; metric PAID nhận nhầm order |
| O3 | MATCH | Deleted v2, amount không có | Deleted v2, amount không có | Marker xóa khớp |
| O4 | MISSING_IN_INCREMENTAL | v1 PAID/40 | Không có key | Thiếu một order hợp lệ |
| O5 | CONTENT_MISMATCH | v2 PAID/90 | v2 PAID/60 | Cùng version nhưng amount khác |
| O9 | EXTRA_IN_INCREMENTAL | Không có key trong phạm vi | v1 CANCELLED/10 | Thừa key không có căn cứ trong nguồn đã chốt |

Có sáu key trong hợp hai tập: một khớp, ba khác nội dung, một thiếu và một thừa. Không gọi sáu là số hàng của một candidate; mỗi candidate riêng chỉ có năm hàng.

### 7.2. Version và nội dung phải cùng được so

Nếu chỉ kiểm `latest_version`, O5 sẽ qua vì hai bên đều version 2. Nó giữ amount cũ 60 trong khi version đã lên 2, khác payload nguồn 90.

Nếu chỉ kiểm amount, O2 sẽ qua ở trường đó vì cả hai là 80, nhưng status/version sai làm nó bị tính vào metric PAID. Nếu chỉ kiểm active key, O1/O2/O5 có thể trông như đã có đủ hàng mà nội dung vẫn sai.

Marker O3 khớp là bằng chứng tốt cho riêng khóa này, không chứng minh mọi delete đều được xử lý đúng trong mọi phạm vi. Nên diễn tập thêm tình huống bản cũ quay lại sau delete để kiểm tra việc marker được dùng khi áp dụng.

### 7.3. Nhóm lý do chi tiết có thể chồng lấp

Một key CONTENT_MISMATCH có thể đồng thời khác version và amount. Có thể ghi nhiều cờ chi tiết để chẩn đoán, nhưng không cộng tất cả cờ rồi gọi đó là số key lỗi duy nhất.

Các nhóm chính trong bảng là loại trừ nhau. Nếu cần tổng mismatch rate theo key, dùng số key có phân loại không MATCH trên tập key đã định nghĩa, với mẫu số rõ là hợp key hay tập tham chiếu.

## 8. So metric toàn tập và theo nhóm

### 8.1. Toàn kỳ có thể che các lỗi bù nhau

Trong F, order PAID là O1, O4, O5:

```text
Count = 3
Amount = 120 + 40 + 90 = 250
```

Trong I, order PAID là O1, O2, O5:

```text
Count = 3
Amount = 110 + 80 + 60 = 250
```

Cả count và sum PAID đều khớp. Phần đóng góp sai so với F gồm:

```text
O1: -10
O2: +80 vì đáng lẽ CANCELLED
O4: -40 do thiếu
O5: -30
Tổng chênh lệch: 0
```

O9 CANCELLED không góp vào metric PAID nhưng vẫn là key thừa cần xử lý. Một metric không dùng một hàng không có nghĩa hàng đó được phép tồn tại sai trong state chuẩn.

### 8.2. Theo ngày tạo, sai lệch hiện ra

| Ngày UTC | F count PAID | I count PAID | F amount | I amount | I - F amount |
|---|---:|---:|---:|---:|---:|
| 2026-05-01 | 2 | 3 | 210 | 250 | +40 |
| 2026-05-02 | 1 | 0 | 40 | 0 | -40 |
| Toàn kỳ | 3 | 3 | 250 | 250 | 0 |

Theo hợp đồng GROUP BY chỉ trả nhóm có hàng, ngày 02-05 có thể không xuất hiện trong aggregate I. Giá trị 0 ở bảng so sánh biểu diễn không có đóng góp PAID của I trong nhóm, không có nghĩa một hàng 0 thật sự đã được lưu.

Có thể dùng lịch hoặc hợp tập group key để so đầy đủ, tránh chỉ INNER JOIN những ngày cùng hiện diện rồi bỏ mất ngày thiếu.

### 8.3. SQL đối chiếu aggregate

```sql
WITH f AS (
    SELECT
        created_date,
        COUNT(*) AS paid_count,
        SUM(amount) AS paid_amount
    FROM full_candidate
    WHERE is_deleted = FALSE AND order_status = 'PAID'
    GROUP BY created_date
), i AS (
    SELECT
        created_date,
        COUNT(*) AS paid_count,
        SUM(amount) AS paid_amount
    FROM incremental_candidate
    WHERE is_deleted = FALSE AND order_status = 'PAID'
    GROUP BY created_date
)
SELECT
    COALESCE(f.created_date, i.created_date) AS created_date,
    COALESCE(f.paid_count, 0) AS full_count,
    COALESCE(i.paid_count, 0) AS incremental_count,
    COALESCE(f.paid_amount, 0) AS full_amount,
    COALESCE(i.paid_amount, 0) AS incremental_amount
FROM f
FULL OUTER JOIN i
    ON f.created_date = i.created_date
WHERE COALESCE(f.paid_count, 0) <> COALESCE(i.paid_count, 0)
   OR COALESCE(f.paid_amount, 0) <> COALESCE(i.paid_amount, 0);
```

COALESCE về 0 ở đây có ý nghĩa hẹp: không có đóng góp cho một nhóm metric tổng/count theo định nghĩa. Nó không cho phép thay amount nguồn thiếu hoặc amount delete thành một số hợp lệ trong phép so hàng.

Nếu metric có nhóm rỗng phải hiện diện như một hàng, cần kiểm tra cả sự hiện diện theo contract ngoài count/sum. Nếu có nhiều loại tiền/đơn vị, thêm chúng vào group và điều kiện so, không cộng chéo đơn vị.
## 9. Khoanh vùng nguyên nhân từ diff

Một diff mô tả sai lệch đã quan sát, chưa tự giải thích toàn bộ nguyên nhân. Cần nối từ key về vị trí nguồn, batch, quyết định áp dụng, state commit và publication.

| Dấu hiệu trong fixture | Giả thuyết cần kiểm tra | Bằng chứng cần tìm |
|---|---|---|
| O1 còn version 2 | Bỏ seq 106, bộ lọc thiếu hoặc ghi mới chưa được công bố | Manifest, staging seq 106, log quyết định, commit reference |
| O2 vẫn PAID version 1 | CANCELLED bị lọc trước chọn version hoặc cập nhật chưa áp dụng | SQL/filter, sự hiện diện seq 107, state trước/sau |
| O4 thiếu | Lỗi phân trang/ranh giới, task chưa ghi hoặc candidate thiếu phạm vi | Source position, page/batch, lỗi ghi, tập key staging |
| O5 version 2 nhưng amount 60 | Cập nhật một phần trường, join sai hoặc payload/logic sai | Payload seq 109, mapping cột, transaction và lineage |
| O9 thừa | Dữ liệu ngoài phạm vi, dữ liệu cũ chưa được dọn hoặc sai namespace | Raw lineage, scope nguồn/đích, lịch sử tạo key |
| O3 marker đúng | Delete này đã được giữ đúng trong snapshot đang so | Kiểm tra marker bền vững và hành vi replay riêng |

Các giả thuyết không được dùng thay bằng chứng. Ví dụ version 2/amount 60 của O5 phù hợp với một lỗi cập nhật thiếu trường, nhưng cũng có thể do một biến đổi khác; phải kiểm tra đường đi thực tế.

### 9.1. Tìm lớp bắt đầu khác nhau

Có thể so theo chuỗi:

```text
raw/input phạm vi đã chốt
    -> staging typed và danh tính
    -> tập thay đổi chuẩn
    -> current state theo version
    -> aggregate candidate
    -> snapshot đã công bố
```

Nếu staging incremental đã thiếu seq 103, điều tra trích xuất/phân trang trước khi sửa metric. Nếu state đúng nhưng mart sai ngày 02-05, điều tra phạm vi nhóm được refresh và cách xử lý nhóm thiếu.

Nếu candidate đúng nhưng bản phục vụ sai, cần xem commit/publication, view/cache và writer cũ. Tính lại SQL mãi không giải quyết được một tham chiếu vẫn trỏ vào snapshot cũ.

### 9.2. Cùng mốc nguồn vẫn có thể thiếu tác động

I được báo tới 110 nhưng diff cho thấy nội dung chưa tương ứng. Có thể tiến độ đã được lưu trước tác động bắt buộc, hoặc một lớp trung gian mới xong trong khi mart/state chưa xong.

Cần biết watermark đó là extract completed, raw persisted, state applied hay serving published. Một mốc không rõ trách nhiệm có thể làm hai báo cáo “đã tới 110” diễn giải khác nhau.

Không reset watermark chỉ để một query bắt đầu đọc lại mà chưa xem sink sẽ xử lý version/tác động ra sao. Nếu nguyên nhân thiết kế còn tồn tại, replay có thể lặp cùng lỗi hoặc tạo thêm bản ghi.

### 9.3. Lỗi chỉ xuất hiện sau nhiều batch

Một full refresh thường thấy toàn phạm vi, còn incremental phải phối hợp state và phạm vi bị ảnh hưởng giữa các batch. Những lỗi đặc trưng có thể gồm:

- Dùng `>` ở biên timestamp làm bỏ những hàng bằng mốc.
- Chọn ngày tải thay ngày nghiệp vụ để refresh aggregate.
- Candidate chỉ chứa dữ liệu mới nhưng thay cả nhóm có dữ liệu cũ.
- Hard delete không có tín hiệu hoặc marker bị dọn quá sớm.
- Dữ liệu đến muộn ngoài lookback hoặc một partition không được theo dõi.
- Sink đã ghi một phần nhưng checkpoint/tiến độ không khớp.

Để tái hiện, cần giữ các biên batch và thứ tự thực thi liên quan, không chỉ đầu ra cuối. Một phép thử chỉ đọc toàn fixture trong một batch có thể bỏ qua lỗi ở ranh giới incremental.

## 10. Đối soát trên dữ liệu lớn

### 10.1. Chia phạm vi mà vẫn bao phủ đầy đủ

Full refresh của toàn hệ thống có thể tốn thời gian và storage. Có thể so theo source partition, ngày nghiệp vụ, miền tenant hoặc các bucket key ổn định, miễn là hợp các phạm vi tạo đúng tập cần chứng minh và không mất ngữ cảnh phép tính.

Một partition lịch sử có thể bị sửa bởi dữ liệu mới. Chỉ đối soát partition vừa được tạo có thể bỏ các cập nhật hồi tố. Tập phạm vi cần xét nên dựa trên key/ngày bị ảnh hưởng, chính sách nguồn và lịch kiểm tra rộng hơn.

Nếu metric join nhiều nguồn hoặc lịch sử hiệu lực, phải cung cấp đủ ngữ cảnh trước/sau biên. Chia nhỏ input tùy ý rồi so mỗi phần với full-history có thể tạo diff do phạm vi tính toán không tương đương.

### 10.2. Count/sum/hash dùng để sàng lọc, không thay diff khi cần bằng chứng

Có thể tính thống kê theo bucket để tìm vùng nghi ngờ, rồi chạy so key/nội dung ở vùng đó. Các thống kê cần cùng schema, đơn vị và snapshot.

Một hash hàng cần canonicalization rõ về thứ tự trường, kiểu số, null, timezone và encoding. Hash cả run ID hoặc thời điểm compute sẽ tạo khác biệt không phải nghiệp vụ; bỏ một trường quan trọng lại làm không phát hiện sai trường đó.

Hash toàn tập còn cần xem thứ tự, multiplicity và cơ chế kết hợp. Một phép gộp có thể làm các đóng góp lặp triệt tiêu hoặc bỏ mất số lần xuất hiện nếu thiết kế không đúng. Không coi một checksum tùy ý là bằng chứng chính xác của hai bảng bằng nhau.

Ngay với digest được thiết kế phù hợp, khả năng va chạm và phạm vi trường được bao phủ vẫn cần được hiểu. Khi cần xác định hàng sai hoặc đưa ra kết luận chính xác, giữ đường đối chiếu theo key và payload; hash khớp không tự thay mọi kiểm tra schema/grain.

### 10.3. Lấy mẫu có giới hạn kết luận

Một mẫu ngẫu nhiên có thể giúp phát hiện lỗi phổ biến, nhưng dễ bỏ lỗi hiếm như delete, dữ liệu đến rất muộn hoặc một tenant ít bản ghi.

Có thể bổ sung mẫu phân tầng theo thao tác, version, biên thời gian, nhóm kích thước lớn và lịch sử từng gặp lỗi. Dù vậy, kết quả chỉ chứng minh tập được kiểm tra theo phạm vi đó.

Không ghi “toàn bộ dữ liệu khớp” nếu chỉ so một mẫu. Báo rõ full coverage, coverage theo partition hoặc sampling, cùng số key và phần chưa kiểm tra.

### 10.4. Tolerance phải thuộc hợp đồng, không phải cách làm báo cáo xanh

Với số nguyên/DECIMAL chính xác của fixture, mọi khác biệt amount đều cần được giải thích. Không đặt một tỷ lệ sai số lớn để bỏ qua O5.

Một số metric xấp xỉ hoặc phép tính float có thể cần tolerance. Khi đó xác định trước phạm vi sai số, cả tuyệt đối/tương đối nếu cần, cách xử lý null/0 và các trường vẫn cần bằng nhau chính xác.

Tổng có thể nằm trong tolerance trong khi key bị mất. Không dùng tolerance số học để bỏ kiểm tra danh tính, marker xóa hoặc version. Các loại sai lệch có hậu quả khác nhau.

## 11. Sửa sai lệch mà không tạo một lỗi mới

### 11.1. Giữ bằng chứng trước khi thay dữ liệu

Lưu reference của I/F, diff, manifest và mốc nguồn. Không ghi đè I ngay rồi mất khả năng kiểm tra những gì sai hoặc tìm nguyên nhân.

Một bản sửa nên có phạm vi và expected riêng, nguồn tham chiếu đã xác nhận, phiên bản logic, quyền ghi và điều kiện dừng. Không lấy mọi khác biệt từ một full refresh chưa được kiểm chứng làm lệnh sửa tự động.

Nếu phát hiện phạm vi hai bên không cùng mốc, sửa phép so trước khi sửa dữ liệu. Dữ liệu mới hợp lệ không phải key thừa chỉ vì tham chiếu đang cũ.

### 11.2. Các loại sửa trong fixture cần cách xử lý khác nhau

- O4 cần được đưa vào state nếu dữ liệu nguồn/phạm vi đã xác nhận đủ.
- O1 và O2 cần state có thẩm quyền mới hơn.
- O5 cần sửa payload cùng version theo một quy trình repair có bằng chứng.
- O9 cần xác định và loại khỏi đúng phạm vi chuẩn nếu nó không có căn cứ trong nguồn đầy đủ của bài.
- O3 giữ marker xóa, không bị xóa khỏi kho kiểm soát chỉ vì không hoạt động.

Với dữ liệu thật, không xóa key đích chỉ vì nó vắng mặt trong một batch incremental hoặc một snapshot nguồn không đầy đủ. Fixture mới cho đủ phạm vi để coi O9 là thừa.

### 11.3. Cùng version sai payload không nên bị che bằng MERGE thường

Một sink đúng có thể từ chối cùng version khác payload. Khi đó, phát lại O5 version 2/90 vào state sai version 2/60 có thể báo xung đột thay vì tự sửa.

Không bỏ quy tắc xung đột trên toàn hệ thống hoặc tăng giả version nghiệp vụ để ép dữ liệu qua. Có thể cần một repair được cấp thẩm quyền, giữ expected state trước, payload đúng từ nguồn, điều kiện cập nhật và audit.

Ví dụ, một thao tác sửa có thể kiểm tra target vẫn đúng state sai đã được review trước khi thay bằng state chuẩn. Nếu target đã đổi sau đó, dừng và đánh giá lại thay vì ghi đè mù. Cách hiện thực phải theo cơ chế transaction/conditional write của nền tảng.

### 11.4. Sửa state kéo theo tính lại nhóm phụ thuộc

Sau khi đưa state về F, tính lại metric trên toàn bộ đóng góp của ngày 01-05 và 02-05. Không chỉ cộng chênh lệch amount toàn kỳ bằng 0 rồi tuyên bố không cần sửa aggregate.

Trong fixture, metric ngày 01-05 cần từ 250 về 210; ngày 02-05 từ không có đóng góp về 40. Nếu bảng lưu các nhóm khác, giữ nguyên phần ngoài phạm vi đã xác định.

Candidate thay nhóm phải đầy đủ cho nhóm đó. Nhóm trở thành rỗng cần xóa/ghi 0/thay phạm vi theo hợp đồng, không chỉ upsert các hàng còn xuất hiện.

### 11.5. Điều phối với nguồn và writer đang chạy

Nếu nguồn tiếp tục có thay đổi sau prefix 110, không ghi đè đích hiện tại bằng F tới 110 rồi bỏ mất phần mới. Có thể cần hàng rào ghi, mốc bàn giao và bắt kịp phần đuôi, hoặc một giao thức snapshot/conditional publication phù hợp.

Một attempt incremental cũ cũng có thể ghi lại I sau khi đã sửa. Cần ngăn writer hết quyền và đảm bảo phiên bản/công bố có thẩm quyền được nơi ghi thực thi.

Nếu dùng một snapshot full refresh mới làm bản phục vụ, xác nhận consumer thật sự đọc snapshot đó và state/checkpoint của luồng tiếp theo không kéo kết quả trở lại lịch sử sai. Thay view không tự chuyển state nội bộ của mọi job.

## 12. Đưa đối chiếu vào vòng đời DataOps

### 12.1. Trước khi thay logic incremental

Có thể chạy phiên bản ứng viên trên phạm vi nguồn đã chốt, dựng F độc lập, so với expected và phiên bản đang dùng. Kiểm tra thêm những biên mà logic mới tác động: late update, delete, cùng timestamp hoặc key di chuyển nhóm.

Không chỉ kiểm hai code path dùng cùng một helper chọn sai trạng thái rồi thấy khớp. Bổ sung các expected nhỏ có thể tính độc lập và kiểm tra đầu ra từng lớp.

### 12.2. Trong vận hành định kỳ

Có thể tổ chức đối soát rộng theo lịch, đối soát các phạm vi có nguy cơ và kiểm tra ngay sau sự cố/repair. Lịch và mức bao phủ cần phù hợp yêu cầu dữ liệu, thời hạn nguồn và chi phí thực tế.

Các bước SQL, Spark hoặc model dbt có thể tạo candidate và kiểm tra key/metric. Orchestrator nên giữ manifest, diff và publication status; một dấu job success không thay kết quả quality gate.

Báo cáo cần có số key thiếu/thừa/khác nội dung, nhóm metric sai, coverage và tuổi của lần đối chiếu cuối. Một bảng “tổng đều bằng nhau” không đủ cho việc phát hiện kiểu lỗi bù trừ của fixture.

### 12.3. Phản hồi diff vào thiết kế

Nếu nhiều lần phát hiện thiếu cùng loại cập nhật, sửa hợp đồng cursor hoặc phạm vi xử lý thay vì chỉ chạy full refresh như một biện pháp bù mãi mãi.

Nếu full refresh quá tốn để chạy đủ, cân nhắc cách giữ nguồn có thể tái tạo, snapshot ổn định, index theo key/ngày và phép đối chiếu phân vùng có coverage rõ. Tối ưu chi phí không nên biến một phép so một phần thành cam kết đầy đủ.

Sau repair, chạy lại đúng các kiểm tra có ý nghĩa và lưu kết quả. Chỉ mở rộng kiểm tra khi có thay đổi hoặc nghi ngờ chưa giải quyết; không cần lặp vô hạn những query không cung cấp bằng chứng mới.
## 13. Các tình huống kiểm chứng trước khi tin vào phép đối chiếu

Một cơ chế diff cũng có thể sai. Có thể kiểm chứng nó bằng các candidate nhỏ với sai lệch có chủ đích trong môi trường phát triển:

| Tình huống đưa vào candidate thử | Kết quả cần phát hiện |
|---|---|
| Bỏ một key | MISSING, không mất key do INNER JOIN |
| Thêm một key không có trong tham chiếu | EXTRA trong đúng scope |
| Nhân hai hàng cùng key | Vi phạm grain trước khi so payload |
| Đổi amount nhưng giữ version | CONTENT_MISMATCH như O5 |
| Giữ amount nhưng đổi status/version | CONTENT_MISMATCH như O2 |
| Null và 0 | Phân biệt theo hợp đồng, không bị COALESCE che |
| Hai lỗi bù trừ tổng | Row/group diff vẫn chỉ ra, không chỉ dùng tổng |
| Một nhóm chỉ có ở một bên | Group diff giữ được nhóm qua outer comparison |
| Run/attempt timestamp khác nhưng payload giống | Không báo sai nghiệp vụ nếu metadata đã được loại có chủ đích |
| Hai candidate khác input snapshot | Nhận diện so không cùng phạm vi, không tự kết luận lỗi incremental |

Các mục này là yêu cầu kiểm chứng, không phải các test đã được chạy trong bài. Khi triển khai, cần lưu actual kết quả và phiên bản logic diff, giống cách lưu lineage của phép biến đổi.

Tính đúng của query so sánh phụ thuộc precondition về key, schema và snapshot. Một query chạy thành công không chứng minh những điều kiện đó đã có.

## 14. Bài tập củng cố

Dùng snapshot S42, F và I ở mục 3. Các tình huống tổng quát là độc lập, không thêm hàng vào fixture chính.

### Bài 1: Phạm vi chung

Liệt kê các yếu tố cần chốt trước khi so F với I. Vì sao chỉ ghi “cùng ngày chạy” hoặc “cùng end position” chưa đủ? Nếu F đọc thêm một thay đổi sau seq 109 mà I chưa đọc, cần làm gì trước khi kết luận I sai?

### Bài 2: Kiểm tra grain

Khóa của state là gì? Vì sao cần kiểm key null/trùng trước FULL OUTER JOIN? Nếu một bên chỉ giữ active view còn bên kia gồm marker, cần chuẩn hóa phạm vi so như thế nào?

### Bài 3: Tập khóa và nội dung

Liệt kê key thiếu, key thừa, key khác nội dung và key khớp. Có bao nhiêu key trong hợp hai tập? Nêu riêng sự khác nhau của O1, O2 và O5 để không gộp mọi lỗi thành “bản cũ”.

### Bài 4: Count và sum bù nhau

Tính count/sum PAID toàn tập của F và I. Giải thích số 0 chênh lệch amount bằng các đóng góp sai theo từng order. Vì sao O9 vẫn là lỗi dù nó không tham gia metric PAID?

### Bài 5: Phân nhóm theo ngày

Tính metric PAID cho ngày 01-05 và 02-05 ở hai candidate. Nếu chỉ INNER JOIN hai bảng aggregate theo ngày, sai lệch nào có thể bị bỏ? Phép COALESCE về 0 ở group comparison khác gì thay null amount của state thành 0?

### Bài 6: Dựng tham chiếu

Vì sao phải chọn version mới nhất trước khi lọc PAID? Nếu bỏ các delete khỏi log trước rank, O3 có thể bị dựng thành trạng thái nào? Full refresh dùng chung logic sai với incremental có tự phát hiện được lỗi chung không?

### Bài 7: Sửa cùng version khác payload

O5 ở cả hai bên đều version 2 nhưng I có amount 60. Nếu sink từ chối cùng version khác nội dung, chỉ replay seq 109 có chắc sửa được không? Có nên tăng giả version nghiệp vụ hoặc tắt mọi kiểm tra xung đột để vượt qua không?

### Bài 8: Hash, sample và tolerance

Một digest toàn bảng khớp hoặc một mẫu 1% không thấy diff có đủ để khẳng định mọi key/payload bằng nhau không? Với amount chính xác của bài, có nên dùng tolerance để bỏ lỗi O5? Nêu giới hạn kết luận phù hợp của các kỹ thuật này.

### Bài 9: Công bố bản sửa

State đã được sửa đúng F, nhưng mart cũ vẫn có tổng ngày 01-05 là 250 và ngày 02-05 không có đóng góp. Có thể dùng chênh lệch toàn kỳ bằng 0 để bỏ qua mart không? Nếu nguồn đã có dữ liệu sau prefix 110, cần lưu ý gì khi thay đích bằng F?

### Bài 10: Báo cáo hoàn thành

Nêu những bằng chứng cần lưu sau phép so hoặc repair. Vì sao một query trả rỗng, một job full refresh success hoặc lag bằng 0 riêng lẻ chưa đủ để coi bảng phục vụ đúng?

## 15. Tự đối chiếu

**Bài 1.** Chốt snapshot/prefix, start/end và partition, state khởi đầu, logic/reference version, grain, schema/đơn vị/timezone/null và snapshot F/I được quan sát. Cùng ngày chạy không đảm bảo cùng input; cùng mốc nguồn chưa đảm bảo các đầu ra đã commit đúng hoặc logic giống nhau. Nếu F có dữ liệu sau mốc I, đưa hai bên về cùng scope hoặc phân loại khác biệt theo coverage trước khi gọi là lỗi.

**Bài 2.** Khóa là `(source, order_id)`. Key null làm khó xác định bên thiếu; key trùng làm join nhân tổ hợp và che lỗi grain. Dựng active projection để so active và kiểm marker trong nơi kiểm soát có thẩm quyền riêng, hoặc đưa cả hai về cùng state projection. Không gọi marker hợp lệ là hàng thừa vì mô hình vật lý khác.

**Bài 3.** Thiếu O4; thừa O9; O1/O2/O5 khác nội dung; O3 khớp. Hợp key có sáu phần tử. O1 là version 2/110 thay vì 3/120; O2 là version 1 PAID thay vì version 2 CANCELLED dù amount đều 80; O5 cùng version 2 nhưng amount 60 thay vì 90, nên không chỉ là một version thấp.

**Bài 4.** F và I đều count 3, sum 250. Chênh lệch I-F là O1 -10, O2 +80, O4 -40, O5 -30, cộng bằng 0. O9 không có căn cứ trong tập nguồn đã chốt nên vẫn vi phạm state chuẩn, dù status CANCELLED làm nó không góp vào metric được chọn. Một metric không bao phủ mọi nội dung cần kiểm tra.

**Bài 5.** Ngày 01-05: F count 2/sum 210, I count 3/sum 250. Ngày 02-05: F count 1/sum 40, I không có đóng góp PAID. INNER JOIN các nhóm hiện diện có thể bỏ ngày 02-05. Group comparison dùng 0 để biểu diễn không có đóng góp vào metric theo hợp đồng; row comparison vẫn phải phân biệt null, số 0 và delete state.

**Bài 6.** Nếu lọc PAID trước rank, O2 có thể quay về PAID version 1 khi CANCELLED mới bị loại. Nếu bỏ delete, O3 có thể xuất hiện như PAID version 1/50. Hai đường dùng cùng lỗi có thể cùng cho output sai và vẫn khớp nhau. Cần expected độc lập và các bất biến/tình huống có khả năng phát hiện lỗi chung.

**Bài 7.** Không chắc; sink đúng có thể báo xung đột vì cùng version khác payload. Cần một repair có thẩm quyền, nguồn đúng, expected state trước, điều kiện cập nhật/audit và kiểm tra target chưa đổi ngoài dự kiến. Không tự tăng version nguồn hoặc làm yếu quy tắc xung đột toàn hệ thống để che lỗi đích.

**Bài 8.** Không khẳng định chính xác mọi key/payload chỉ từ một digest có giới hạn hoặc một mẫu. Cần hiểu canonicalization, trường được băm, multiplicity và va chạm; mẫu chỉ chứng minh phạm vi đã kiểm. Amount của bài là chính xác nên lỗi 30 không được bỏ bằng tolerance. Tolerance phù hợp metric xấp xỉ/float phải được định nghĩa trước và không thay kiểm tra key/version.

**Bài 9.** Không bỏ qua, vì phân bổ ngày sai: cần ngày 01-05 về 210 và ngày 02-05 về 40. Tính lại phạm vi từ state chuẩn hoặc dùng repair có định danh phù hợp. Nếu đích đã có dữ liệu sau 110, không ghi đè bằng snapshot cũ mà làm mất phần mới; cần giao thức bàn giao, bắt kịp hoặc conditional publication/quyền writer tương ứng.

**Bài 10.** Lưu input/logic/reference scope, F/I snapshot references, key/grain checks, diff hàng và nhóm, coverage, quyết định repair, publication/commit và kết quả kiểm tra sau sửa. Query rỗng có thể do phạm vi sai hoặc phép so bỏ trường; full refresh có thể dùng cùng lỗi; lag 0 chỉ nói tiến độ theo định nghĩa. Cần nhiều lớp bằng chứng cùng phạm vi để kết luận.

## 16. Mẫu báo cáo có thể review

Một báo cáo đối chiếu có thể gồm:

```text
Phạm vi:
    checkout snapshot S42, log [100,110), state khởi đầu rỗng
    timezone UTC, amount cùng đơn vị học tập

Hai candidate:
    reference/commit của F và I, input coverage, logic/reference versions

Grain:
    một state mỗi source/order; key null/trùng được kiểm tra riêng

Row diff của fixture:
    MATCH: O3
    MISSING: O4
    EXTRA: O9
    CONTENT_MISMATCH: O1, O2, O5

Metric:
    toàn kỳ PAID: count 3 và sum 250 ở cả hai bên
    ngày 01-05: F 2/210, I 3/250
    ngày 02-05: F 1/40, I không có đóng góp

Kết luận:
    I không tương đương F trên phạm vi đã chốt
    tổng toàn kỳ khớp do các lỗi bù nhau

Xử lý tiếp:
    bằng chứng nguyên nhân, phạm vi candidate sửa
    quyền ghi/commit và kiểm chứng sau công bố
```

Đây là kết quả suy từ dữ kiện học tập. Khi thực hiện thật, dùng actual, reference query và snapshot đã quan sát; không sao chép expected rồi coi là một run đã được xác nhận.

So incremental với full refresh có giá trị khi phép so đi từ cùng phạm vi tới grain, tập khóa, nội dung và metric phụ thuộc. Trong fixture, cùng count và tổng PAID 250 che một khóa thiếu, một khóa thừa và ba state sai. Phép so chi tiết vừa phát hiện chúng, vừa cung cấp phạm vi cụ thể để điều tra, sửa và kiểm chứng lại mà không dựa vào một con số tổng duy nhất.