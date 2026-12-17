# Đồng bộ CDC từ snapshot ban đầu đến cập nhật và xóa dữ liệu

## 1. Mục tiêu của bài thực hành tổng hợp

Một pipeline Change Data Capture (CDC) không hoàn thành khi đọc được vài sự kiện cập nhật. Nó phải đưa dữ liệu từ một ảnh chụp ban đầu đến trạng thái hiện tại mà không bỏ sót thay đổi ở điểm chuyển giao, không đếm trùng khi chạy lại và không làm bản ghi đã xóa xuất hiện trở lại.

Trong phạm vi DATA_ENGINEERING, bài này kết nối thiết kế kho dữ liệu hoặc lakehouse với thu thập gần thời gian thực, biến đổi, điều phối và vận hành DataOps. Bạn sẽ thiết kế một luồng đồng bộ bảng khách hàng, mô phỏng dữ liệu nguồn bằng SQL cục bộ và xác định bằng chứng cần có trước khi đưa thiết kế vào vận hành.

Sau bài học, bạn cần giải thích và thực hiện được:

- Chọn ranh giới nhất quán giữa snapshot và luồng thay đổi.
- Chuẩn hóa sự kiện tạo, cập nhật, xóa và đọc snapshot.
- Áp dụng sự kiện có tính lũy đẳng, kể cả khi nhận trùng hoặc sai thứ tự.
- Lưu dấu xóa để chống hồi sinh dữ liệu do replay.
- Phục hồi sau lỗi giữa ghi dữ liệu và lưu checkpoint.
- Đối chiếu nguồn với đích tại cùng một mốc và công bố dữ liệu có điều kiện.
- Phân chia trách nhiệm giữa tầng raw, xử lý Spark hoặc SQL, mô hình dbt và bộ điều phối.

**Phạm vi:** bài thực hành chỉ dùng dữ liệu giả lập. SQL bên dưới tạo bảng tạm trong một phiên PostgreSQL thử nghiệm, không kết nối nguồn CDC, không tạo tài nguyên đám mây và không sửa dữ liệu sản xuất. Ví dụ minh họa đích là trạng thái hiện tại, không phải bảng lịch sử SCD Type 2.

## 2. Bối cảnh và hợp đồng dữ liệu

Một hệ thống bán hàng lưu bảng customers. Nhóm phân tích cần bảng khách hàng hiện hành trong kho dữ liệu để nối với đơn hàng. Nguồn tiếp tục phát sinh giao dịch trong lúc snapshot diễn ra.

Các trường nghiệp vụ:

| Trường | Ý nghĩa | Quy tắc |
|---|---|---|
| customer_id | Khóa khách hàng | Không rỗng, duy nhất trong phạm vi nguồn |
| customer_name | Tên trong dữ liệu giả lập | Có giá trị với bản ghi còn tồn tại |
| city | Thành phố | Được phép NULL; NULL là một giá trị cập nhật hợp lệ |
| tier | Hạng khách hàng | silver hoặc gold |
| is_deleted | Trạng thái kỹ thuật tại đích | Không phải cột bắt buộc có ở nguồn |

Bản ghi đích còn lưu vị trí thay đổi cuối cùng để quyết định một sự kiện có mới hơn trạng thái đã áp dụng hay không.

### 2.1. Envelope CDC tối thiểu

Một envelope là phần metadata bao quanh dữ liệu nghiệp vụ:

~~~json
{
  "source_id": "sales-demo",
  "source_epoch": "run-01",
  "table": "customers",
  "event_id": "e104-2",
  "operation": "u",
  "key": {"customer_id": 104},
  "commit_seq": 104,
  "event_order": 2,
  "transaction_id": "tx-104",
  "schema_version": 1,
  "after": {
    "customer_name": "Dung",
    "city": "Can Tho",
    "tier": "gold"
  }
}
~~~

Quy ước operation:

- r: bản ghi đọc từ snapshot.
- c: tạo mới.
- u: cập nhật.
- d: xóa; vẫn bắt buộc có khóa dù không có after.

Trong bài này, after của c và u là **toàn bộ trạng thái sau thay đổi**, không phải bản vá chỉ chứa các cột thay đổi. Điều này cho phép lấy sự kiện mới nhất của một khóa để xây dựng trạng thái hiện hành.

Nếu connector thực tế phát bản vá, bạn phải dựng lại đầy đủ trạng thái theo thứ tự, hoặc chuyển bản vá thành một ảnh sau thay đổi đầy đủ trước bước rút gọn. Không được lấy bản vá cuối rồi bỏ các bản vá trước.

### 2.2. Thứ tự nguồn, không phải thời gian máy

Đề bài giả lập cấp một commit_seq tăng theo thứ tự commit và một event_order tăng trong mỗi giao dịch. Phiên bản của một sự kiện là cặp:

~~~text
version = (commit_seq, event_order)
~~~

So sánh theo thứ tự từ trái sang phải. Ví dụ (104, 2) mới hơn (104, 1), và (105, 1) mới hơn mọi sự kiện thuộc commit 104.

Đây là một hợp đồng của dữ liệu mô phỏng, không phải khẳng định mọi nguồn đều có sẵn một cột số như vậy. Khi triển khai thật, phải ánh xạ vị trí log và thứ tự sự kiện của connector theo ngữ nghĩa được nguồn bảo đảm. Không chuyển tùy tiện vị trí log thành số, cũng không thay bằng event_time hay thời điểm nhận tại broker.

Bài này giới hạn trong một nguồn, một source_epoch và một bảng. Nhiều nguồn độc lập không tự nhiên có một thứ tự commit toàn cục. Khi nguồn được khôi phục hoặc thay dòng lịch sử log, cần nhận diện epoch mới và tái khởi tạo có kiểm soát, thay vì so các số thứ tự thuộc hai lịch sử khác nhau.

## 3. Ranh giới giữa snapshot và luồng thay đổi

### 3.1. Tại sao “chụp xong rồi bật CDC” có thể mất dữ liệu?

Giả sử bạn đọc dòng khách hàng 101 lúc bắt đầu snapshot. Sau đó nguồn cập nhật dòng này, nhưng đến cuối snapshot bạn mới bắt đầu đọc log từ vị trí hiện tại. Cập nhật nằm giữa hai thời điểm có thể không xuất hiện trong snapshot cũng không có trong đoạn log bạn đọc.

Tình huống ngược lại là đọc được cùng một thay đổi trong cả snapshot lẫn stream. Trùng lặp có thể xử lý bằng quy tắc phiên bản; một thay đổi đã mất thường khó khôi phục hơn.

Mục tiêu vì vậy là **không có khoảng trống**, chứ không phải buộc đường truyền không bao giờ có bản sao.

### 3.2. Giao thức nhất quán dùng trong bài

Giả sử nguồn hỗ trợ một giao thức phối hợp snapshot và log với ranh giới B = 100:

1. Thiết lập cơ chế giữ hoặc đọc log để thay đổi sau B không bị mất trong thời gian snapshot.
2. Tạo snapshot nhất quán phản ánh trạng thái sau toàn bộ giao dịch đến B và trước các giao dịch sau B.
3. Ghi các dòng snapshot vào khu vực khởi tạo. Trong mô phỏng, gắn phiên bản tổng hợp (100, 0).
4. Ghi bền vững các sự kiện đã commit sau B vào raw, kể cả khi snapshot chưa đọc xong.
5. Xác minh snapshot đã đủ, rồi áp dụng các sự kiện sau B theo hợp đồng xử lý.
6. Chỉ công bố đích khi snapshot hoàn tất, stream đã bắt kịp một mốc H xác định và đối chiếu tại H đạt yêu cầu.

B = 100 là điểm cắt logic của bài, không phải thao tác “lấy offset hiện tại” có thể dùng tùy ý với mọi cơ sở dữ liệu. Việc tạo ảnh nhất quán và nối đúng log cần giao thức được nguồn hoặc connector hỗ trợ.

Các chiến lược snapshot tăng dần theo từng đoạn có thể dùng watermark và xử lý chồng lấn khác với mô hình trên. Không áp trực tiếp nhãn (100, 0) cho một lần quét bảng tùy ý khi dữ liệu đang thay đổi.

~~~mermaid
flowchart LR
    A[Nguồn giao dịch] --> B[Snapshot nhất quán tại B]
    A --> C[Log đã commit sau B]
    B --> D[Vùng khởi tạo]
    C --> E[Raw CDC bền vững]
    D --> F[Áp dụng phiên bản và dấu xóa]
    E --> F
    F --> G[Đối chiếu tại mốc H]
    G --> H[Bảng khách hàng hiện hành]
~~~

### 3.3. Khi nào snapshot được coi là hoàn tất?

Một dòng “job succeeded” chưa đủ. Manifest khởi tạo cần ghi ít nhất:

- Nguồn, bảng, epoch, snapshot_id và phiên bản schema.
- Ranh giới B, danh sách phần dữ liệu dự kiến và phần đã ghi thành công.
- Số dòng hoặc bằng chứng đối chiếu tương đương.
- Trạng thái hoàn tất chỉ được đặt sau khi mọi phần đã bền vững.
- Vị trí đọc log và điều kiện retention còn đủ để tiếp tục.

Nếu mất một phần snapshot hoặc log đã bị dọn trước khi đọc được, không tự coi dữ liệu là đầy đủ. Chặn công bố, xác định phần có thể phục hồi hoặc thực hiện lại quy trình khởi tạo.

## 4. Dữ kiện thực hành

### 4.1. Snapshot tại B = 100

| customer_id | customer_name | city | tier | Phiên bản mô phỏng |
|---:|---|---|---|---|
| 101 | An | Ha Noi | silver | (100, 0) |
| 102 | Binh | Da Nang | silver | (100, 0) |
| 103 | Chi | Ho Chi Minh | silver | (100, 0) |

Mọi tên và địa điểm trong bộ dữ liệu này là dữ liệu bài tập.

### 4.2. Sáu thay đổi duy nhất sau B

| event_id | Phiên bản | Thao tác | Khóa | Toàn bộ after hoặc ý nghĩa |
|---|---|---|---:|---|
| e101-1 | (101, 1) | u | 101 | An, Ha Noi, gold |
| e102-1 | (102, 1) | c | 104 | Dung, Can Tho, silver |
| e103-1 | (103, 1) | d | 103 | Xóa khách hàng 103 |
| e104-1 | (104, 1) | u | 102 | Binh, Hai Phong, gold |
| e104-2 | (104, 2) | u | 104 | Dung, Can Tho, gold |
| e105-1 | (105, 1) | u | 101 | An, NULL, gold |

Hai sự kiện ở commit 104 thuộc cùng một giao dịch nguồn. Ví dụ có thể biểu diễn chúng bằng hai event_order; event_order phải ổn định khi replay.

Luồng đến hệ thống xử lý không bảo đảm cùng thứ tự với bảng trên:

~~~text
e101-1
e102-1
e104-2
e103-1
e104-1
e104-2       bản sao giống hệt
e105-1
e101-1       replay sự kiện cũ
~~~

Có 8 lượt giao stream nhưng chỉ 6 sự kiện stream duy nhất. Cộng 3 sự kiện snapshot, tầng inbox chuẩn hóa có 9 sự kiện duy nhất.

### 4.3. Nhiệm vụ trước khi xem phần tự đối chiếu

1. Thiết kế raw, inbox và bảng trạng thái hiện hành.
2. Chọn khóa chống trùng và quy tắc phân xử sự kiện cũ.
3. Nạp snapshot, áp dụng stream, xử lý cập nhật city thành NULL.
4. Giữ bằng chứng xóa khách hàng 103 nhưng loại khách hàng này khỏi bảng dùng cho phân tích hiện hành.
5. Replay toàn bộ đầu vào mà không thay đổi kết quả.
6. Giả lập một snapshot cũ của 103 đến muộn; chứng minh nó không làm 103 sống lại.
7. Mô tả phục hồi khi dữ liệu đã commit nhưng checkpoint chưa lưu.
8. Đề xuất kiểm tra chất lượng, lineage, cảnh báo và điều kiện công bố.

Không dùng thời gian tiếp nhận để chọn “bản mới nhất”. Không dùng tổng số lượt giao làm tổng số thay đổi nghiệp vụ.

## 5. Thiết kế ba lớp dữ liệu

### 5.1. Raw: giữ bằng chứng tiếp nhận

Raw lưu envelope và metadata tiếp nhận, chẳng hạn ingestion_batch_id, thời điểm nhận, vị trí nguồn, topic/partition/offset nếu có, snapshot_id và phiên bản schema.

Một lượt giao trùng có thể vẫn tồn tại trong raw. Nó có ích cho điều tra replay và đo tỷ lệ nhận trùng. Không dùng raw trực tiếp để đếm số khách hàng hiện tại.

Raw cũng chứa dữ liệu có khả năng nhạy cảm. Cần chính sách quyền truy cập, mã hóa và thời hạn lưu. “Bất biến” về mặt pipeline không có nghĩa được giữ thông tin cá nhân vô thời hạn.

### 5.2. Inbox: chuẩn hóa và chống trùng sự kiện

Khóa nhận diện một sự kiện phải ổn định giữa các lần giao. Trong bài, event_id đã được đề bài cung cấp. Trong hệ thống thật, nó có thể được tạo từ định danh nguồn, epoch, bảng và vị trí sự kiện đủ chi tiết.

Không chỉ dùng transaction_id vì một giao dịch có thể chứa nhiều thay đổi. Không chỉ dùng offset tại đích vì cùng một thay đổi nguồn có thể được đưa vào một đường truyền khác khi replay.

Quy tắc bắt buộc:

- Cùng event_id, cùng nội dung: bản sao hợp lệ, chỉ áp dụng một lần.
- Cùng event_id, nội dung khác: vi phạm hợp đồng; giữ bằng chứng và chặn hoặc cách ly.
- Cùng khóa và phiên bản nhưng after hoặc thao tác khác: mâu thuẫn phiên bản; không tự chọn dòng đến sau.
- Thiếu khóa, thiếu thứ tự nguồn hoặc thao tác không được hỗ trợ: không âm thầm bỏ qua.

### 5.3. Trạng thái hiện hành: một dòng kỹ thuật cho mỗi khóa

Bảng customer_state giữ cả bản ghi còn tồn tại và dấu xóa. View phục vụ phân tích chỉ lấy is_deleted = false.

| Thành phần | Vai trò |
|---|---|
| customer_id | Khóa duy nhất tại đích |
| customer_name, city, tier | Giá trị nghiệp vụ gần nhất, hoặc NULL khi đã xóa |
| is_deleted | Đánh dấu không còn tồn tại |
| last_commit_seq, last_event_order | Phiên bản cuối đã chấp nhận |
| last_event_id | Liên kết về sự kiện đã tạo trạng thái |

Không xóa vật lý cả dòng trạng thái mà không giữ phiên bản xóa ở nơi khác. Nếu mất dấu xóa, một sự kiện cũ có thể bị hiểu là bản ghi mới.

## 6. Quy tắc áp dụng và tính lũy đẳng

Với mỗi khóa, so phiên bản incoming với phiên bản đã lưu:

| Điều kiện | Hành động |
|---|---|
| Chưa có trạng thái | Tạo trạng thái, kể cả khi sự kiện đầu tiên là delete |
| incoming mới hơn | Thay trạng thái bằng after, hoặc tạo dấu xóa |
| incoming cũ hơn | Không thay đổi trạng thái |
| Cùng phiên bản, cùng nội dung | Không thay đổi trạng thái |
| Cùng phiên bản, khác nội dung | Báo vi phạm hợp đồng |

Dạng rút gọn:

~~~text
nếu khóa chưa có hoặc incoming.version > stored.version:
    nếu operation là delete:
        lưu is_deleted = true và phiên bản xóa
        làm rỗng các trường nghiệp vụ trong bảng trạng thái
    ngược lại:
        thay toàn bộ trường nghiệp vụ bằng after
        lưu is_deleted = false
        lưu phiên bản mới
ngược lại:
    giữ nguyên trạng thái, nhưng vẫn phân biệt bản sao với mâu thuẫn
~~~

Tính lũy đẳng nghĩa là áp dụng lại cùng tập sự kiện không đổi kết quả cuối. Nó không có nghĩa mọi tác động phụ cũng tự động an toàn. Gửi thông báo, cộng dồn doanh thu hay gọi dịch vụ bên ngoài cần khóa chống trùng và cơ chế riêng.

Đối với đích trạng thái hiện hành có full after, có thể rút mỗi micro-batch về sự kiện mới nhất cho từng khóa trước khi upsert. Không dùng cách rút gọn này cho bảng audit, thống kê số lần thay đổi hoặc xử lý phụ thuộc từng bước chuyển trạng thái.

## 7. Mô phỏng SQL trong một phiên thử nghiệm

Ví dụ dùng bảng tạm và dữ liệu giả lập. Chạy các khối theo thứ tự trong cùng một phiên PostgreSQL. Các bảng tạm dùng tên riêng cho bài tập; nếu chạy lại toàn bộ script, mở phiên thử nghiệm mới.

### 7.1. Lưu các lượt giao

~~~sql
CREATE TEMP TABLE cdc_delivery (
    delivery_no bigint PRIMARY KEY,
    event_id text NOT NULL,
    customer_id bigint NOT NULL,
    op text NOT NULL CHECK (op IN ('r', 'c', 'u', 'd')),
    commit_seq bigint NOT NULL,
    event_order integer NOT NULL,
    customer_name text,
    city text,
    tier text,
    CHECK (
        (op = 'r' AND commit_seq = 100 AND event_order = 0)
        OR
        (op IN ('c', 'u', 'd') AND commit_seq > 100 AND event_order > 0)
    ),
    CHECK (
        (op = 'd'
            AND customer_name IS NULL
            AND city IS NULL
            AND tier IS NULL)
        OR
        (op <> 'd'
            AND customer_name IS NOT NULL
            AND tier IS NOT NULL
            AND tier IN ('silver', 'gold'))
    )
);

INSERT INTO cdc_delivery VALUES
(1,  's100-101', 101, 'r', 100, 0, 'An',   'Ha Noi',      'silver'),
(2,  's100-102', 102, 'r', 100, 0, 'Binh', 'Da Nang',     'silver'),
(3,  's100-103', 103, 'r', 100, 0, 'Chi',  'Ho Chi Minh', 'silver'),
(4,  'e101-1',   101, 'u', 101, 1, 'An',   'Ha Noi',      'gold'),
(5,  'e102-1',   104, 'c', 102, 1, 'Dung', 'Can Tho',     'silver'),
(6,  'e104-2',   104, 'u', 104, 2, 'Dung', 'Can Tho',     'gold'),
(7,  'e103-1',   103, 'd', 103, 1, NULL,   NULL,          NULL),
(8,  'e104-1',   102, 'u', 104, 1, 'Binh', 'Hai Phong',   'gold'),
(9,  'e104-2',   104, 'u', 104, 2, 'Dung', 'Can Tho',     'gold'),
(10, 'e105-1',   101, 'u', 105, 1, 'An',   NULL,          'gold'),
(11, 'e101-1',   101, 'u', 101, 1, 'An',   'Ha Noi',      'gold');
~~~

Ràng buộc commit_seq = 100 cho snapshot chỉ là ràng buộc của bộ đề. Khi tổng quát hóa, B phải là metadata của lần khởi tạo chứ không phải hằng số gắn vào mọi pipeline.

### 7.2. Phát hiện mâu thuẫn trước khi chống trùng

Hai truy vấn dưới đây phải trả về 0 dòng:

~~~sql
-- Một event_id không được đại diện cho hai nội dung khác nhau.
SELECT event_id
FROM cdc_delivery
GROUP BY event_id
HAVING COUNT(DISTINCT (
    customer_id, op, commit_seq, event_order,
    customer_name, city, tier
)) > 1;

-- Một phiên bản của cùng khóa không được có hai trạng thái khác nhau.
SELECT customer_id, commit_seq, event_order
FROM cdc_delivery
GROUP BY customer_id, commit_seq, event_order
HAVING COUNT(DISTINCT (
    op, customer_name, city, tier
)) > 1;
~~~

Nếu có kết quả, dừng nhánh áp dụng và xử lý mâu thuẫn trước. Trong bài, đây là cổng kiểm tra thủ công. Trong pipeline vận hành, cổng này phải được tự động hóa để bước ghi đích không thể chạy khi kiểm tra thất bại.

Khi nạp nhiều batch, kiểm tra còn phải so sự kiện mới với inbox và trạng thái đã lưu. Chỉ kiểm tra mâu thuẫn nội bộ batch không phát hiện được việc một event_id cũ bị tái sử dụng với nội dung mới.

### 7.3. Tạo inbox và bảng trạng thái

~~~sql
CREATE TEMP TABLE cdc_inbox (
    event_id text PRIMARY KEY,
    customer_id bigint NOT NULL,
    op text NOT NULL,
    commit_seq bigint NOT NULL,
    event_order integer NOT NULL,
    customer_name text,
    city text,
    tier text
);

INSERT INTO cdc_inbox
SELECT DISTINCT
    event_id, customer_id, op, commit_seq, event_order,
    customer_name, city, tier
FROM cdc_delivery
WHERE true
ON CONFLICT (event_id) DO NOTHING;

CREATE TEMP TABLE customer_state (
    customer_id bigint PRIMARY KEY,
    customer_name text,
    city text,
    tier text,
    is_deleted boolean NOT NULL,
    last_commit_seq bigint NOT NULL,
    last_event_order integer NOT NULL,
    last_event_id text NOT NULL
);
~~~

ON CONFLICT DO NOTHING ở đây chỉ an toàn sau cổng kiểm tra mâu thuẫn. Nó không phải một cách sửa dữ liệu có cùng event_id nhưng khác nội dung.

### 7.4. Áp dụng trạng thái mới nhất

~~~sql
WITH latest AS (
    SELECT DISTINCT ON (customer_id)
        customer_id,
        customer_name,
        city,
        tier,
        op,
        commit_seq,
        event_order,
        event_id
    FROM cdc_inbox
    ORDER BY customer_id, commit_seq DESC, event_order DESC
)
INSERT INTO customer_state AS target (
    customer_id,
    customer_name,
    city,
    tier,
    is_deleted,
    last_commit_seq,
    last_event_order,
    last_event_id
)
SELECT
    customer_id,
    CASE WHEN op = 'd' THEN NULL ELSE customer_name END,
    CASE WHEN op = 'd' THEN NULL ELSE city END,
    CASE WHEN op = 'd' THEN NULL ELSE tier END,
    op = 'd',
    commit_seq,
    event_order,
    event_id
FROM latest
WHERE true
ON CONFLICT (customer_id) DO UPDATE SET
    customer_name = EXCLUDED.customer_name,
    city = EXCLUDED.city,
    tier = EXCLUDED.tier,
    is_deleted = EXCLUDED.is_deleted,
    last_commit_seq = EXCLUDED.last_commit_seq,
    last_event_order = EXCLUDED.last_event_order,
    last_event_id = EXCLUDED.last_event_id
WHERE
    (EXCLUDED.last_commit_seq, EXCLUDED.last_event_order)
    >
    (target.last_commit_seq, target.last_event_order);
~~~

Khối này quét toàn bộ inbox nhỏ để người học dễ chạy lại. Trong một pipeline lớn, xác định các sự kiện thuộc batch đang xử lý rồi rút gọn trong phạm vi batch, thay vì quét lại toàn bộ lịch sử mỗi lần.

Ràng buộc khóa chính chống hai dòng cùng khóa; điều kiện phiên bản chống sự kiện cũ ghi đè trạng thái mới. Cả hai đều cần thiết.

Phép gán city = EXCLUDED.city cố ý cho phép NULL ghi đè giá trị trước. Dùng COALESCE(EXCLUDED.city, target.city) tại đây sẽ làm sai hợp đồng vì không phân biệt “không gửi trường” với “chủ động đặt trường thành NULL”.

### 7.5. Tạo góc nhìn phân tích và kiểm tra nhanh

~~~sql
CREATE TEMP VIEW customer_current AS
SELECT customer_id, customer_name, city, tier
FROM customer_state
WHERE is_deleted = false;

SELECT * FROM customer_state ORDER BY customer_id;
SELECT * FROM customer_current ORDER BY customer_id;

SELECT COUNT(*) AS delivery_count FROM cdc_delivery;
SELECT COUNT(*) AS unique_event_count FROM cdc_inbox;
SELECT
    COUNT(*) AS tracked_keys,
    COUNT(*) FILTER (WHERE NOT is_deleted) AS active_keys,
    COUNT(*) FILTER (WHERE is_deleted) AS deleted_keys
FROM customer_state;
~~~

Đây là mô phỏng logic áp dụng, không phải triển khai hoàn chỉnh của connector, lưu checkpoint, giao dịch xuyên hệ thống hay quy trình snapshot thực tế.

## 8. Bài kiểm thử cần thực hiện

### 8.1. Replay không thay đổi kết quả

Chạy lại bước nạp inbox và bước upsert, không chạy lại CREATE TABLE.

Yêu cầu:

- Inbox vẫn có cùng số sự kiện duy nhất.
- Bảng trạng thái không thêm dòng.
- Các giá trị nghiệp vụ và phiên bản cuối không đổi.
- Không phát sinh bản ghi còn tồn tại cho khóa đã xóa.

Ở bài này, có thể đối chiếu trực tiếp từng dòng. Ở quy mô lớn, có thể dùng checksum theo vùng khóa kết hợp đối chiếu sâu những vùng sai lệch, thay vì chỉ nhìn tổng số dòng.

### 8.2. Snapshot cũ không hồi sinh bản ghi đã xóa

Sau khi đã áp dụng delete của 103, thử đưa dòng snapshot cũ đến đích bằng cùng quy tắc upsert:

~~~sql
INSERT INTO customer_state AS target VALUES (
    103, 'Chi', 'Ho Chi Minh', 'silver',
    false, 100, 0, 's100-103'
)
ON CONFLICT (customer_id) DO UPDATE SET
    customer_name = EXCLUDED.customer_name,
    city = EXCLUDED.city,
    tier = EXCLUDED.tier,
    is_deleted = EXCLUDED.is_deleted,
    last_commit_seq = EXCLUDED.last_commit_seq,
    last_event_order = EXCLUDED.last_event_order,
    last_event_id = EXCLUDED.last_event_id
WHERE
    (EXCLUDED.last_commit_seq, EXCLUDED.last_event_order)
    >
    (target.last_commit_seq, target.last_event_order);

SELECT customer_id, is_deleted, last_commit_seq, last_event_order
FROM customer_state
WHERE customer_id = 103;
~~~

Đây là kiểm thử phòng vệ cho logic đích. Nó không thay thế giao thức chuyển giao snapshot. Một snapshot không nhất quán vẫn có thể sai dù đích đã có điều kiện chống phiên bản cũ.

### 8.3. Sự kiện lỗi và khoảng trống

Thử thiết kế cách xử lý ba trường hợp, không cần tạo dữ liệu sản xuất:

- Delete thiếu customer_id: không biết phải xóa khóa nào, phải chặn hoặc cách ly có cảnh báo.
- Có sự kiện mang cùng event_id với e105-1 nhưng city khác: phải báo mâu thuẫn, không lặng lẽ bỏ qua.
- Log cần đọc đã hết retention: không đoán trạng thái từ phần log còn lại; phải tái đồng bộ hoặc phục hồi bằng một nguồn đầy đủ khác.

Bản ghi bị cách ly không tự động có nghĩa dữ liệu sau đó đủ điều kiện công bố. Nếu thiếu sự kiện làm trạng thái không còn đáng tin, giữ cửa công bố đóng hoặc ghi rõ phạm vi dữ liệu bị ảnh hưởng.

## 9. Tự đối chiếu kết quả

Chỉ xem phần này sau khi đã tự dự đoán trạng thái cuối.

### 9.1. Bảng trạng thái kỹ thuật

| customer_id | customer_name | city | tier | is_deleted | Phiên bản cuối | last_event_id |
|---:|---|---|---|---|---|---|
| 101 | An | NULL | gold | false | (105, 1) | e105-1 |
| 102 | Binh | Hai Phong | gold | false | (104, 1) | e104-1 |
| 103 | NULL | NULL | NULL | true | (103, 1) | e103-1 |
| 104 | Dung | Can Tho | gold | false | (104, 2) | e104-2 |

Bảng customer_current chỉ có 101, 102 và 104.

Các con số kiểm tra:

- 11 lượt giao tổng cộng: 3 snapshot và 8 lượt giao stream.
- 9 sự kiện duy nhất: 3 snapshot và 6 thay đổi stream.
- 4 khóa được theo dõi trong customer_state.
- 3 khóa còn tồn tại, 1 khóa đã xóa.
- 4 sự kiện update, 1 create và 1 delete trong 6 thay đổi stream duy nhất.

Không suy số bản ghi còn tồn tại bằng “số lượt giao trừ số delete”. Snapshot, update và bản sao đều làm công thức đó sai.

### 9.2. Giải thích ba điểm dễ sai

**104 lên gold dù sự kiện cập nhật đến trước một số sự kiện khác:** phiên bản (104, 2) mới hơn phiên bản tạo (102, 1). Với full after và đích trạng thái hiện hành, chỉ cần giữ trạng thái mới hơn. Nếu bắt buộc mọi khóa mới phải đi qua create trong quá trình xử lý, cần thêm kiểm tra lịch sử; đó là yêu cầu khác với phép chiếu trạng thái hiện hành.

**101 có city = NULL:** đó là giá trị chính thức sau cập nhật, không phải một lỗi thiếu dữ liệu cần điền lại Ha Noi.

**103 không xuất hiện lại:** dấu xóa vẫn giữ phiên bản (103, 1), cao hơn snapshot (100, 0). Một sự kiện create thật sự mới hơn có thể làm khóa tồn tại lại theo hợp đồng nghiệp vụ. Cần phân biệt tái tạo hợp lệ với replay dữ liệu cũ.

## 10. Checkpoint và phục hồi sau lỗi

### 10.1. Ba vị trí không nên gộp thành một

Một pipeline có thể có:

1. Vị trí nguồn đã đọc.
2. Vị trí đã ghi bền vững vào raw.
3. Vị trí đã áp dụng và commit thành công ở đích.

Đọc được không đồng nghĩa đã ghi được. Ghi raw được cũng không đồng nghĩa bảng phân tích đã được cập nhật.

Với luồng chia partition, checkpoint thường là một tập vị trí theo partition. Không lấy một số lớn nhất từ một partition rồi coi mọi partition đã xử lý đến đó. Cũng không tăng checkpoint qua những bản ghi chưa xử lý trong cùng một partition.

### 10.2. Ghi dữ liệu trước, xác nhận tiến độ sau

Một giao thức xử lý đơn giản:

~~~text
đọc batch từ vị trí đã xác nhận
ghi raw bền vững nếu raw là điểm phục hồi
kiểm tra schema, khóa, phiên bản và mâu thuẫn
bắt đầu giao dịch tại đích
    chống trùng sự kiện
    áp dụng trạng thái theo phiên bản
    lưu batch_id và vị trí đã áp dụng nếu cùng hệ giao dịch
commit giao dịch
xác nhận vị trí cho hệ thống đọc
~~~

Nếu đích và checkpoint không thể commit trong cùng một giao dịch, thiết kế phải chấp nhận replay và bảo đảm ghi đích lũy đẳng, hoặc sử dụng một giao thức phối hợp phù hợp. Không gọi đó là exactly-once xuyên hệ thống chỉ vì broker hỗ trợ một chế độ giao dịch.

| Điểm xảy ra lỗi | Phục hồi mong đợi |
|---|---|
| Trước khi ghi raw bền vững | Đọc lại từ vị trí đã xác nhận trước đó |
| Raw đã ghi, đích chưa commit | Đọc lại raw hoặc nguồn theo thiết kế, áp dụng lại |
| Đích đã commit, chưa xác nhận checkpoint | Replay có thể xảy ra; trạng thái không đổi |
| Checkpoint tiến lên nhưng đích chưa bền vững | Thiết kế sai, có nguy cơ mất thay đổi |
| Batch lỗi giữa chừng trong cùng giao dịch đích | Rollback rồi xử lý lại toàn bộ batch |

Chỉ dùng “đã thấy event_id” để bỏ sự kiện khi bằng chứng đó được commit nhất quán với tác động của sự kiện. Nếu ghi sổ chống trùng thành công rồi lỗi trước khi cập nhật trạng thái, lần chạy lại có thể bỏ mất thay đổi.

### 10.3. Giao dịch nhiều khóa và tính nhất quán đọc

So phiên bản theo từng khóa bảo đảm trạng thái cuối, nhưng chưa bảo đảm người đọc không nhìn thấy nửa giao dịch nguồn.

Trong dữ liệu bài tập, e104-1 và e104-2 thuộc cùng giao dịch. Nếu sản phẩm yêu cầu nhìn thấy cả hai thay đổi cùng lúc, cần bộ đệm theo giao dịch và metadata kết thúc giao dịch, sau đó commit nguyên tử tại đích, hoặc một cơ chế công bố phiên bản dữ liệu tương đương.

Không công bố mốc H = 104 chỉ vì e104-2 đã đến. Phải biết toàn bộ phạm vi sự kiện cần thiết đến H đã được tiếp nhận và áp dụng. “Phiên bản lớn nhất đã thấy” khác với “tiến độ liên tục đã hoàn tất”.

## 11. Xóa dữ liệu: trạng thái, lịch sử và quyền riêng tư

### 11.1. Dấu xóa trong bảng đích

Delete ở nguồn thường chỉ cần khóa để xác định bản ghi. Trong bảng trạng thái bài tập, các trường nghiệp vụ được làm rỗng và is_deleted được đặt true, nhưng vị trí xóa được giữ lại.

Nếu đích bắt buộc xóa vật lý dòng nghiệp vụ, hãy có sổ phiên bản xóa riêng để vẫn chặn được sự kiện cũ. Khi dọn sổ này, cần chứng minh không còn nguồn replay nào có thể mang phiên bản cũ quay lại, hoặc có cơ chế chống hồi sinh tương đương.

Thời hạn giữ dấu xóa không được chọn chỉ theo thời gian người dùng không truy vấn dữ liệu. Nó phải tính đến retention log, raw, bản sao lưu, cửa sổ replay và các đường nạp lại.

### 11.2. Delete CDC và tombstone của hệ thống truyền tải

Không mặc định một thông điệp có payload rỗng luôn là lệnh xóa nghiệp vụ. Một số thiết kế truyền tải có thông điệp tombstone phục vụ cơ chế lưu giữ hoặc compact riêng.

Bộ chuẩn hóa phải hiểu hợp đồng connector: sự kiện nào diễn đạt việc xóa ở nguồn, sự kiện nào là thông điệp điều khiển. Trong bài này, chỉ op = d với khóa hợp lệ là lệnh xóa trạng thái.

### 11.3. Xóa khỏi view chưa đủ để xóa khỏi mọi bản sao

Khách hàng 103 biến mất khỏi customer_current nhưng tên cũ vẫn có trong raw và inbox mô phỏng. Đây là sự khác biệt giữa phép chiếu trạng thái và quy trình xóa thông tin trên toàn hệ thống.

Một quy trình quản trị dữ liệu có thể còn phải xử lý lịch sử, snapshot, bản sao lưu, bảng dẫn xuất, chỉ mục và quyền truy cập. Thiết kế và kiểm chứng theo chính sách áp dụng của tổ chức; không hứa rằng một delete CDC tự động hoàn tất mọi nghĩa vụ xóa dữ liệu.

## 12. Đưa thiết kế vào kho dữ liệu hoặc lakehouse

### 12.1. Tách trách nhiệm công cụ

| Thành phần | Trách nhiệm phù hợp |
|---|---|
| Connector hoặc tầng thu thập | Phối hợp snapshot/log, giữ vị trí nguồn, đọc giao dịch đã commit |
| Raw/bronze | Lưu envelope, metadata nguồn và lần tiếp nhận để replay, điều tra |
| Spark hoặc SQL xử lý | Chuẩn hóa schema, phân xử phiên bản, upsert/delete, lưu trạng thái |
| Silver/current-state | Cung cấp trạng thái khách hàng và metadata phiên bản đáng tin |
| dbt | Xây mô hình phân tích từ dữ liệu đã chuẩn hóa, kiểm tra khóa và quan hệ, ghi tài liệu |
| Bộ điều phối | Chạy các bước, đặt phụ thuộc, retry, chặn công bố khi kiểm tra lỗi |
| DataOps/quan sát | Theo dõi lag, chất lượng, lineage, chi phí và sự cố |

dbt không tự thay thế giao thức đọc log nguồn. Tương tự, một phép MERGE trong Spark không tự giải quyết checkpoint, sự kiện trùng, snapshot nhất quán hay tính nguyên tử trên mọi định dạng lưu trữ.

Khi chuyển SQL mẫu sang lakehouse, phải kiểm tra khả năng cập nhật/xóa và giao dịch của định dạng bảng, cách cô lập ghi đồng thời, và ngữ nghĩa MERGE của engine đang dùng. Rút gọn nguồn về một bản ghi mới nhất cho mỗi khóa trước MERGE nếu đích yêu cầu không có nhiều dòng nguồn cùng khớp.

### 12.2. Chuỗi điều phối đề xuất

~~~text
validate_source_contract
    -> establish_snapshot_boundary
    -> capture_and_persist_snapshot
    -> validate_snapshot_manifest
    -> apply_cdc_until_H
    -> reconcile_at_H
    -> build_analytics_models
    -> run_quality_tests
    -> publish
~~~

CDC có thể tiếp tục thu thập trong lúc snapshot đang được xử lý. Phụ thuộc ở đây là điều kiện công bố và áp dụng có kiểm soát, không bắt buộc mọi tác vụ thu thập phải chạy nối tiếp.

Nếu một bước đối chiếu hoặc kiểm tra chất lượng thất bại, raw vẫn có thể tiếp tục được thu thập nếu an toàn. Tuy nhiên, không đổi nhãn dữ liệu thành “sẵn sàng” chỉ vì luồng thu thập còn chạy.

### 12.3. Thay đổi khóa và schema

- Đổi khóa chính: cần hợp đồng thể hiện việc xóa khóa cũ và tạo khóa mới, hoặc một định danh thực thể ổn định. Chỉ upsert khóa mới có thể để sót khóa cũ.
- Thêm cột nullable: có thể tương thích, nhưng phải kiểm tra đọc lại lịch sử và hành vi default.
- Đổi kiểu hoặc đổi nghĩa cột: cần phiên bản schema, chuyển đổi có kiểm thử và kế hoạch triển khai.
- Xóa cột: phải tìm mô hình downstream và kiểm tra phụ thuộc trước.
- Sự kiện chưa hỗ trợ schema: giữ envelope và báo lỗi rõ ràng; không tự coi cột bị mất là một cập nhật NULL.

## 13. Chất lượng, đối chiếu và quan sát vận hành

### 13.1. Đối chiếu cùng một mốc

Không so đích đã áp dụng đến H với nguồn đang tiếp tục thay đổi mà không có điểm cắt tương ứng. Sai lệch khi đó có thể chỉ do hai bên thuộc hai thời điểm khác nhau.

Một quy trình đối chiếu đáng tin:

1. Chọn H theo tiến độ liên tục đã hoàn tất, không theo sự kiện lớn nhất tình cờ đã đến.
2. Lấy trạng thái nguồn tại H bằng cơ chế nhất quán, hoặc dùng một tập kỳ vọng đã chốt như bộ đề.
3. So số khóa còn tồn tại, tập khóa thiếu/thừa và giá trị theo khóa.
4. Với vùng sai lệch, truy ngược vị trí nguồn, sự kiện và lần ghi đích.
5. Chỉ công bố sau khi các sai lệch được giải thích hoặc xử lý theo tiêu chí đã thống nhất.

Số dòng bằng nhau không chứng minh dữ liệu bằng nhau. Hai bên có thể có một khóa thiếu và một khóa thừa bù nhau.

### 13.2. Các kiểm tra tối thiểu

- customer_id không NULL và duy nhất trong customer_state.
- customer_current không chứa khóa có is_deleted = true.
- last_version của một khóa không đi lùi qua các lần xử lý.
- Sự kiện hợp lệ có event_id, khóa, thao tác và vị trí nguồn.
- Không có cùng event_id nhưng khác nội dung.
- Snapshot có đủ phần dữ liệu theo manifest.
- Bản ghi đã xóa không xuất hiện lại chỉ do replay cũ.
- NULL hợp lệ được bảo toàn theo hợp đồng.
- Quan hệ với bảng đơn hàng được kiểm tra theo quy tắc nghiệp vụ đã chọn, không tự xóa đơn hàng chỉ vì khách hàng bị xóa khỏi nguồn.
- Mốc công bố không vượt tiến độ đã áp dụng đầy đủ.

### 13.3. Chỉ số và cảnh báo

| Chỉ số | Câu hỏi vận hành |
|---|---|
| Thời gian từ commit nguồn đến áp dụng đích | Dữ liệu phục vụ phân tích đang trễ bao lâu? |
| Khoảng cách vị trí nguồn và vị trí đã áp dụng | Backlog có tăng liên tục không? |
| Tuổi của checkpoint tiến triển cuối | Pipeline có treo dù tiến trình vẫn sống không? |
| Khoảng retention còn lại | Có nguy cơ mất log trước khi bắt kịp không? |
| Số bản sao và sự kiện cũ bị chặn | Replay hoặc retry có thay đổi bất thường không? |
| Số mâu thuẫn, lỗi schema, bản ghi cách ly | Độ đầy đủ có đang bị đe dọa không? |
| Sai lệch đối chiếu theo vùng khóa | Lỗi nằm ở phạm vi nào? |
| Chi phí mỗi batch và kích thước trạng thái | Thiết kế có vận hành bền vững không? |

Ngưỡng cảnh báo cần bám SLA, tốc độ phát sinh và retention thực tế. Một pipeline ít sự kiện không có commit mới chưa chắc bị treo; cần heartbeat hoặc bằng chứng tiến độ phù hợp.

### 13.4. Lineage để trả lời “dòng này từ đâu?”

Từ một dòng đích, cần truy được:

~~~text
customer_id
-> last_event_id và phiên bản nguồn
-> raw envelope hoặc tham chiếu được cấp quyền
-> snapshot_id / transaction_id / vị trí log
-> processing_batch_id
-> phiên bản mã biến đổi và schema
-> lần kiểm tra chất lượng, mốc công bố
~~~

Thông tin lineage nên đủ để điều tra nhưng không sao chép vô hạn dữ liệu nhạy cảm vào log hay nhãn metric.

## 14. Kịch bản sự cố và quyết định xử lý

| Tình huống | Quyết định cần có |
|---|---|
| Snapshot kéo dài hơn dự kiến | Theo dõi retention, tăng năng lực hoặc khởi tạo lại có kiểm soát trước khi mất log |
| Sự kiện update đến sau delete nhưng có phiên bản cũ hơn | Chặn ghi đè; giữ dấu xóa |
| Create đến sau delete với phiên bản thực sự mới hơn | Áp dụng theo quy tắc tái tạo khóa của nghiệp vụ |
| Một batch giao lại sau restart | Áp dụng lũy đẳng, không cộng trùng |
| Có một sự kiện mới hơn nhưng thiếu sự kiện trước đó | Không nâng mốc hoàn tất vượt khoảng trống chưa được giải quyết |
| Hai tác vụ đồng thời ghi cùng khóa | Cần cơ chế đồng bộ/transaction được đích bảo đảm; không dựa vào kiểm tra trong bộ nhớ |
| Nguồn reset dòng lịch sử log | Nhận diện epoch mới và tái đồng bộ, không so phiên bản mù quáng |
| Đích không còn dấu xóa nhưng raw còn dữ liệu cũ | Chặn replay không kiểm soát và phục hồi cơ chế chống hồi sinh |
| Cần xây lại từ raw | Dùng cùng hợp đồng phiên bản, schema và xóa; kiểm thử trong đích tách biệt trước khi chuyển công bố |

Backfill lịch sử hoặc snapshot lại nên ghi vào khu vực tách biệt, đối chiếu rồi chuyển đầu đọc có kiểm soát. Đổ thẳng dữ liệu lịch sử vào bảng hiện hành mà không giữ thứ tự nguồn có thể làm dữ liệu lùi về quá khứ.

## 15. Sản phẩm cần bàn giao và tiêu chí hoàn thành

Bộ bàn giao cho capstone gồm:

1. Sơ đồ kiến trúc và giao thức snapshot–stream, nêu rõ B, H và điều kiện đầy đủ.
2. Hợp đồng envelope, khóa sự kiện, phạm vi thứ tự, schema và quy tắc NULL.
3. SQL hoặc mã xử lý trạng thái hiện hành có dấu xóa và điều kiện phiên bản.
4. Kết quả bộ dữ liệu giả lập, replay và kiểm thử snapshot đến muộn.
5. Bảng phục hồi sau lỗi, nêu thứ tự commit/checkpoint.
6. Kiểm tra chất lượng và đối chiếu tại cùng mốc.
7. Metadata lineage, chỉ số quan sát và cách chặn công bố khi có sai lệch.
8. Danh sách giới hạn: giao dịch nhiều khóa, đổi epoch, schema evolution, thời hạn lưu và yêu cầu xóa dữ liệu.

### Checklist nghiệm thu

- [ ] Giải thích được vì sao ranh giới snapshot không có khoảng trống với log.
- [ ] Phân biệt được 11 lượt giao và 9 sự kiện duy nhất của bộ đề.
- [ ] Thu được đúng 3 khách hàng hiện hành và 1 dấu xóa.
- [ ] Cập nhật city của 101 thành NULL đúng nghĩa.
- [ ] Replay không thay đổi trạng thái cuối.
- [ ] Snapshot cũ không làm 103 sống lại.
- [ ] Có cổng xử lý mâu thuẫn, không dùng chống trùng để che lỗi.
- [ ] Không xác nhận checkpoint trước khi dữ liệu tương ứng bền vững.
- [ ] Không nhầm phiên bản lớn nhất đã thấy với tiến độ liên tục đã hoàn tất.
- [ ] Nêu được khi nào phải giữ nguyên tử giao dịch nhiều khóa.
- [ ] Đối chiếu có điểm cắt chung và có cách truy nguyên sai lệch.
- [ ] Không đánh đồng xóa khỏi view với xóa mọi bản sao dữ liệu.

## Kết luận

CDC đáng tin cậy là sự kết hợp của điểm cắt nhất quán, hợp đồng sự kiện, thứ tự nguồn, áp dụng lũy đẳng, dấu xóa và tiến độ phục hồi được kiểm chứng. Công cụ thu thập, Spark, dbt hay bộ điều phối chỉ giải quyết từng phần.

Khi có thể chứng minh rằng snapshot không bỏ sót thay đổi, replay không làm sai trạng thái và delete không bị dữ liệu cũ đảo ngược, bạn mới có nền tảng vững để mở rộng luồng đồng bộ sang nhiều bảng và nhiều sản phẩm dữ liệu.
