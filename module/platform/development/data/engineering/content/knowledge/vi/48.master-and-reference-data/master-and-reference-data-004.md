# Ghi nhận cặp hồ sơ chưa đủ bằng chứng vào hàng chờ xác minh

## Mục tiêu

Sau bài học, bạn có thể phân biệt “có vẻ là cùng người” với “đủ bằng chứng để ghép”, thiết kế hàng chờ xác minh có đường truy ngược về nguồn và giữ các giao dịch chưa rõ chủ sở hữu trong số liệu đối soát. Trong một luồng Data Engineering, hàng chờ không phải nơi bỏ qua lỗi: đó là đầu ra được quản lý của bước phân giải danh tính trước khi dữ liệu đi vào kho dữ liệu hoặc lakehouse.

Phạm vi bài tập là hồ sơ khách hàng giả lập. Không suy luận danh tính thật từ tên hoặc số liên lạc. Quy tắc của tình huống chỉ cho phép tự động ghép bằng mã xác minh đã có.

## 1. Vì sao không ghép mọi hồ sơ có chung liên lạc?

Một giá trị liên lạc có thể được nhiều thành viên gia đình dùng chung. Nếu coi nó là khóa định danh duy nhất, hệ thống có thể gán đơn của người này cho người khác. Lỗi đó tiếp tục lan sang phân khúc khách hàng, doanh thu theo khách hàng và các bảng tổng hợp phụ thuộc.

Cần tách ba khái niệm:

| Khái niệm | Vai trò | Có làm thay đổi chủ sở hữu đơn không? |
| --- | --- | --- |
| Cặp ứng viên | Hai hồ sơ có tín hiệu cần so sánh | Không |
| Hồ sơ chờ xác minh | Trường hợp thiếu bằng chứng để quyết định liên kết | Không |
| Ánh xạ đã được chấp nhận | Liên kết hồ sơ nguồn với khách hàng chủ | Có, sau khi cập nhật và tính lại dữ liệu phụ thuộc |

**Tạo ứng viên không phải là chấp nhận ghép.** Tên gần giống hoặc liên lạc giống nhau có thể giúp người xử lý tìm ứng viên, nhưng không được biến thành khóa nối mặc định.

Hàng chờ phải trả lời được: hồ sơ nào đang chờ, đang được so với ai, tín hiệu nào có sẵn, bằng chứng nào còn thiếu, ai có quyền xử lý và khi nào cần xem lại.

## 2. Tình huống: B9 chưa đủ bằng chứng

### Dữ liệu hồ sơ

Khóa hồ sơ nguồn là cặp `(source, local_id)`. Không dùng riêng `local_id`, vì hai hệ thống có thể cấp cùng một mã cục bộ.

| source | local_id | verified_id | contact | display_name | updated_on |
| --- | --- | --- | --- | --- | --- |
| CRM | A1 | V1 | P7 | An | 2026-01-03 |
| SHOP | B8 | V1 | P7 | An Nguyen | 2026-01-10 |
| CRM | A2 | V2 | P7 | Binh | 2026-01-04 |
| SHOP | B9 | trống | P7 | Binh Tran | 2026-01-11 |

Trước khi sửa, CRM/A1, SHOP/B8 và CRM/A2 đều thuộc C1; SHOP/B9 chưa gán. V1 và V2 khác nhau là bằng chứng rằng lần ghép cũ đã gom sai hai danh tính. Liên lạc P7 không khắc phục được mâu thuẫn đó.

Quyết định đã được cho phép:

- Giữ các hồ sơ V1 ở C1.
- Chuyển hồ sơ V2 sang C2.
- Để SHOP/B9 chờ đến khi có thêm bằng chứng.
- Ưu tiên tên từ CRM; chỉ dùng độ mới khi các dòng có cùng mức tin cậy. Vì vậy C1 có tên An, C2 có tên Binh.

B9 giống tên Binh và cùng liên lạc P7, nhưng không có mã xác minh. Không được tự điền V2 cho B9 từ hai tín hiệu này. “Chưa xác minh” cũng không có nghĩa là “chắc chắn là người mới”.

### Đơn hàng liên quan

| order_id | source | local_id | day | region_code gốc | amount |
| --- | --- | --- | --- | --- | ---: |
| O1 | CRM | A1 | 2026-01-09 | N | 80 |
| O2 | SHOP | B8 | 2026-01-10 | N | 20 |
| O3 | CRM | A2 | 2026-01-11 | N | 50 |
| O4 | SHOP | B9 | 2026-01-11 | N | 10 |

Đơn vị tiền không được quy định; dùng nguyên các giá trị số trong đề. Không thêm giả định về tiền tệ.

## 3. Thiết kế hàng chờ: một trường hợp, nhiều ứng viên

Một thiết kế dễ vận hành gồm ba lớp:

1. **Trường hợp xác minh:** một hồ sơ nguồn đang cần giải quyết.
2. **Ứng viên:** những khách hàng chủ có liên quan đến trường hợp đó.
3. **Lịch sử bằng chứng và quyết định:** lưu các phiên bản đã được xem xét, không ghi đè dấu vết cũ.

Trong bài này, tạo một trường hợp cho SHOP/B9, có hai ứng viên C1 và C2 do cùng liên lạc P7. B9 có thể được so với CRM/A1 đại diện C1 và CRM/A2 đại diện C2; các khóa nguồn đại diện phải được giữ cùng phiên bản ánh xạ đã dùng.

C2 có thêm tín hiệu tên gần giống. Đây vẫn chỉ là tín hiệu tìm ứng viên. Không đủ bằng chứng để chọn C2 hay để loại C1 một cách tự động.

### Các trường tối thiểu

| Trường | Ý nghĩa |
| --- | --- |
| `case_id` | Mã trường hợp ổn định, chẳng hạn Q-B9 |
| `source, local_id` | Khóa nguồn đang chờ, ở đây SHOP/B9 |
| `case_type` | Loại việc, ví dụ IDENTITY_REVIEW |
| `reason_code` | Lý do máy đọc được, ví dụ MISSING_VERIFIED_ID_SHARED_CONTACT |
| `evidence_rev` | Phiên bản bằng chứng; thay đổi khi đầu vào có ý nghĩa thay đổi |
| `evidence_ref` | Tham chiếu đến ảnh chụp/bản ghi bằng chứng được quản lý |
| `mapping_version` | Phiên bản ánh xạ dùng khi sinh trường hợp và ứng viên |
| `status` | PENDING, IN_REVIEW, RESOLVED_LINKED hoặc RESOLVED_UNLINKED |
| `created_at, last_seen_at` | Lần phát hiện đầu tiên và lần còn quan sát thấy |
| `assigned_to` | Người hoặc nhóm chịu trách nhiệm, có thể chưa được gán |
| `decision_id, decided_at` | Tham chiếu quyết định và thời điểm chốt, nếu đã chốt |

Bảng ứng viên lưu `case_id`, `candidate_customer_id`, hồ sơ nguồn đại diện và lý do đưa vào danh sách. Khóa duy nhất trên `(case_id, candidate_customer_id)` ngăn lặp cùng ứng viên.

Không nối trực tiếp bảng đơn với bảng ứng viên để tính doanh thu. Một đơn có hai ứng viên sẽ bị nhân thành hai dòng. Chỉ nối đơn với bảng ánh xạ đã được chấp nhận; bảng hàng chờ dùng cho giám sát và xử lý.

### Hàng chờ kỳ vọng

| case_id | Hồ sơ chờ | Ứng viên | Lý do | Bằng chứng còn thiếu | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| Q-B9 | SHOP/B9 | C1, C2 | Thiếu mã xác minh; P7 được dùng chung | Mã xác minh hoặc bằng chứng được quy trình có thẩm quyền chấp nhận | PENDING |

Trong tình huống hiện tại, chưa có bằng chứng bổ sung. Vì thế không được đóng trường hợp với kết quả đã liên kết. Một người xử lý cũng không được bỏ qua quy tắc chỉ vì “tên khá giống”.

## 4. Luồng xử lý an toàn và chạy lại được

### Từ nạp dữ liệu đến xử lý thủ công

1. Nạp hồ sơ nguồn, giữ khóa nguồn và thời điểm cập nhật.
2. Chuẩn hóa giá trị thiếu của `verified_id` thành NULL; vẫn giữ dữ liệu nguồn ban đầu để truy ngược.
3. Kiểm tra mã xác minh theo quy tắc đã được chấp nhận.
4. Với mã hợp lệ đã có, tìm đúng khách hàng chủ trong sổ đăng ký mã xác minh.
5. Với hồ sơ chưa đủ bằng chứng, giữ ánh xạ chưa gán và ghi nhận trường hợp chờ.
6. Tạo ứng viên, lưu căn cứ, nhưng không xuất liên kết ứng viên thành liên kết chính thức.
7. Tính lại bảng đơn đã làm giàu và các tổng hợp; kiểm tra số dòng, khóa và tổng tiền.
8. Khi có bằng chứng mới, phát hành quyết định có phiên bản rồi mới cập nhật ánh xạ và các bảng phụ thuộc.

Nếu phát hiện hai mã xác minh khác nhau trong một cụm đang ghép, đó là xung đột cần sửa cụm; không chọn một mã để ghi đè mã còn lại. Việc tách V2 khỏi C1 không tự động giải quyết B9.

### Khóa chống tạo trùng

Với mô hình một trường hợp hiện hành cho mỗi hồ sơ, đặt ràng buộc duy nhất trên:

```text
(case_type, source, local_id)
```

Chạy lại cùng dữ liệu chỉ cập nhật `last_seen_at`, không tạo thêm Q-B9, không thêm ứng viên trùng và không tăng `evidence_rev`.

Khi bằng chứng thực sự đổi, tăng phiên bản và lưu sự kiện thay đổi. Nếu một trường hợp đã đóng cần được mở lại, phải có sự kiện mở lại rõ ràng; không để tác vụ nạp định kỳ âm thầm ghi trạng thái trở về PENDING.

Chống tạo khách hàng trùng là một ràng buộc riêng. Sổ đăng ký mã xác minh phải bảo đảm một mã chỉ thuộc một khách hàng chủ. Cùng quyết định tách V2 phải tìm lại C2, không cấp C3 ở lần chạy sau. Không tạo khách hàng mới cho B9 chỉ để làm hết hàng chờ.

### Không quyết định dựa trên bằng chứng cũ

Giả sử người xử lý đang xem phiên bản 1 nhưng nguồn đã cập nhật sang phiên bản 2. Quyết định trên phiên bản 1 phải bị từ chối để người đó đọc lại dữ liệu.

Mẫu cập nhật có điều kiện, dùng tham số của ứng dụng:

```sql
UPDATE identity_review_case
SET status = 'IN_REVIEW',
    assigned_to = :reviewer
WHERE case_id = :case_id
  AND status = 'PENDING'
  AND evidence_rev = :observed_evidence_rev
RETURNING case_id, evidence_rev;
```

Không có dòng trả về nghĩa là chưa giành được quyền xử lý: trạng thái hoặc bằng chứng có thể đã đổi. Đây mới là bước nhận việc, không phải phê duyệt liên kết. Bước chốt cần kiểm tra lại phiên bản, ghi người duyệt, bằng chứng, kết quả và cập nhật ánh xạ trong giao dịch phù hợp.

## 5. Ví dụ SQL ghi nhận B9 mà không gán chủ

Ví dụ dưới dùng cú pháp PostgreSQL và dữ liệu giả của bài. Đây là phần tối thiểu minh họa hàng chờ, không thay thế thiết kế lịch sử bằng chứng của hệ thống thật.

```sql
CREATE TEMP TABLE identity_review_case (
    case_id text PRIMARY KEY,
    case_type text NOT NULL,
    source text NOT NULL,
    local_id text NOT NULL,
    reason_code text NOT NULL,
    evidence_rev integer NOT NULL CHECK (evidence_rev > 0),
    status text NOT NULL,
    assigned_to text,
    last_seen_at timestamptz NOT NULL,
    UNIQUE (case_type, source, local_id)
);

CREATE TEMP TABLE identity_review_candidate (
    case_id text NOT NULL REFERENCES identity_review_case(case_id),
    candidate_customer_id text NOT NULL,
    representative_source text NOT NULL,
    representative_local_id text NOT NULL,
    candidate_reason text NOT NULL,
    PRIMARY KEY (case_id, candidate_customer_id)
);
```

Ghi nhận trường hợp trong cùng một giao dịch với danh sách ứng viên:

```sql
BEGIN;

INSERT INTO identity_review_case (
    case_id, case_type, source, local_id, reason_code,
    evidence_rev, status, last_seen_at
)
VALUES (
    'Q-B9', 'IDENTITY_REVIEW', 'SHOP', 'B9',
    'MISSING_VERIFIED_ID_SHARED_CONTACT',
    1, 'PENDING', CURRENT_TIMESTAMP
)
ON CONFLICT (case_type, source, local_id)
DO UPDATE SET last_seen_at = EXCLUDED.last_seen_at;

INSERT INTO identity_review_candidate (
    case_id, candidate_customer_id,
    representative_source, representative_local_id,
    candidate_reason
)
VALUES
    ('Q-B9', 'C1', 'CRM', 'A1', 'SHARED_CONTACT'),
    ('Q-B9', 'C2', 'CRM', 'A2', 'SHARED_CONTACT_AND_SIMILAR_NAME')
ON CONFLICT (case_id, candidate_customer_id) DO NOTHING;

COMMIT;
```

Ở ví dụ có mã trường hợp cố định Q-B9, chạy lại hai câu INSERT không tạo bản sao. Trong hệ thống cấp mã tự động, sau thao tác upsert phải lấy `case_id` thực đang tồn tại qua `RETURNING` rồi dùng nó khi ghi ứng viên, thay vì giả định mã vừa sinh là mã được lưu.

Câu lệnh trên cố ý không sửa `status`, `evidence_rev` hay quyết định hiện có khi gặp trường hợp trùng. Nó phù hợp khi phát lại cùng bằng chứng. Nhánh tiếp nhận bằng chứng mới cần cơ chế riêng để so phiên bản, lưu lịch sử và làm mới danh sách ứng viên.

Kiểm tra sau hai lần chạy:

```sql
SELECT case_id, source, local_id, status, evidence_rev
FROM identity_review_case;

SELECT case_id, COUNT(*) AS candidate_count
FROM identity_review_candidate
GROUP BY case_id;
```

Kỳ vọng có đúng một trường hợp Q-B9, trạng thái PENDING, phiên bản 1 và hai ứng viên. Không có câu lệnh nào trong ví dụ gán B9 vào C1 hoặc C2.

## 6. Giữ hàng chờ trong đối soát dữ liệu

### Ánh xạ trước và sau

Đây là bảng tự đối chiếu sau quyết định tách đã được cho phép:

| Khóa nguồn | Trước sửa | Sau sửa | Trạng thái sau | Căn cứ |
| --- | --- | --- | --- | --- |
| CRM/A1 | C1 | C1 | Đã liên kết | V1 |
| SHOP/B8 | C1 | C1 | Đã liên kết | V1 |
| CRM/A2 | C1 | C2 | Đã liên kết | V2 khác V1 |
| SHOP/B9 | NULL | NULL | Chờ xác minh | Thiếu mã; P7 không duy nhất |

NULL ở đây có nghĩa chưa biết chủ sở hữu được xác nhận, không phải một khách hàng chủ mới. Khi trình bày báo cáo có thể dùng nhãn “Chờ xác minh”, nhưng không ghi nhãn đó thành mã khách hàng thật.

Trước sửa, C1 có 150 và phần chưa gán có 10. Sau sửa, C1 có 100, C2 có 50, chờ xác minh có 10. Tổng vẫn là 160. Không được loại đơn O4 khỏi báo cáo chỉ vì chủ sở hữu chưa rõ.

### Truy vấn tìm đơn đổi chủ sở hữu

Giả sử `mapping_before` và `mapping_after` là hai ảnh chụp, mỗi bảng có đúng một dòng trên `(source, local_id)`, kể cả dòng có `customer_id` NULL. `orders` chứa bốn đơn gốc của tình huống.

```sql
SELECT
    o.order_id,
    o.source,
    o.local_id,
    b.customer_id AS owner_before,
    a.customer_id AS owner_after,
    o.amount
FROM orders AS o
JOIN mapping_before AS b
  ON b.source = o.source AND b.local_id = o.local_id
JOIN mapping_after AS a
  ON a.source = o.source AND a.local_id = o.local_id
WHERE b.customer_id IS DISTINCT FROM a.customer_id
ORDER BY o.order_id;
```

`IS DISTINCT FROM` so sánh cả trường hợp có NULL. Không dùng `<>` đơn thuần nếu cần phát hiện việc từ chưa gán sang đã gán hoặc ngược lại.

Kết quả hiện tại chỉ có O3: C1 → C2, số tiền 50. O4 vẫn NULL → NULL nên không phải đơn đổi chủ; nó phải xuất hiện trong danh sách đơn chờ xác minh. Trước khi chạy truy vấn, kiểm tra ảnh chụp không thiếu khóa nguồn; phép nối trong không tự phát hiện một dòng ánh xạ bị mất.

Để đối soát doanh thu, dùng phép nối trái từ toàn bộ đơn sang ánh xạ sau sửa:

```sql
SELECT
    m.customer_id,
    SUM(o.amount) AS total_amount,
    COUNT(*) AS order_count
FROM orders AS o
LEFT JOIN mapping_after AS m
  ON m.source = o.source AND m.local_id = o.local_id
GROUP BY m.customer_id
ORDER BY m.customer_id NULLS LAST;
```

Kết quả: C1 có 100 và 2 đơn; C2 có 50 và 1 đơn; NULL có 10 và 1 đơn. Cần kiểm tra thêm khóa duy nhất trên bảng ánh xạ và danh sách đơn thiếu dòng ánh xạ: NULL do “chưa gán có chủ đích” khác với NULL do “mất bản ghi ánh xạ”.

### Độc lập với chuẩn hóa vùng

B9 chưa có chủ được xác nhận không có nghĩa O4 chưa thể chuẩn hóa vùng. Với ngày đơn của tình huống, mã nguồn N đổi thành R1 trước ngày 10/01/2026 và thành R2 từ đầu ngày 10/01/2026. Giữ riêng `region_code` gốc trên từng đơn.

- O1 ngày 09/01 có vùng chuẩn R1 và số tiền 80.
- O2 ngày 10/01 có vùng chuẩn R2 và số tiền 20.
- O3 và O4 thuộc R2, thêm 50 và 10.

Vì vậy R1 và R2 mỗi vùng có 80. Biên O1/O2 kiểm tra hiệu lực theo ngày, không phụ thuộc việc B9 còn trong hàng chờ. Không dùng ngày nạp dữ liệu để thay cho ngày đơn.

## 7. Vận hành hàng chờ trong luồng dữ liệu

### Chất lượng và khả năng quan sát

Theo dõi đồng thời:

- Số trường hợp mở và tuổi của chúng, dựa trên thời điểm phát hiện đầu tiên.
- Số hồ sơ thiếu mã xác minh và số trường hợp có mã xung đột.
- Tổng giá trị giao dịch còn chờ xác định chủ sở hữu.
- Số trường hợp đóng, mở lại và quyết định bị từ chối vì bằng chứng đã thay đổi.
- Số đơn bị thay đổi chủ sau mỗi quyết định.

Không dùng tỷ lệ đóng hàng chờ làm mục tiêu duy nhất. Xóa trường hợp hoặc ghép đoán có thể làm chỉ số đẹp hơn nhưng khiến dữ liệu sai. Thời hạn xử lý là cơ chế nhắc việc, không phải giấy phép tự động ghép khi quá hạn.

Với dbt, có thể kiểm tra tính duy nhất của khóa hồ sơ, tính hợp lệ của trạng thái và quan hệ giữa ứng viên với trường hợp. Với Spark hoặc luồng sự kiện, cần một kho trạng thái hay đích ghi có ràng buộc khóa và quy tắc upsert tương đương. Không giả định phát lại sự kiện sẽ tự bảo đảm không trùng.

Bộ điều phối nên công bố cùng phiên bản ánh xạ và dữ liệu phụ thuộc đã vượt qua kiểm tra. Tránh để một báo cáo dùng ánh xạ mới trong khi bảng tổng hợp vẫn tính từ ánh xạ cũ. Ghi lại quyết định tách nào đã dẫn tới lần tính lại nào để có thể lần ngược.

### Quyền truy cập

Chỉ cung cấp dữ liệu cần thiết cho người xử lý. Không chép thông tin liên lạc nhạy cảm vào thông báo hoặc nhật ký rộng quyền. Dùng tham chiếu bằng chứng có kiểm soát truy cập; lưu danh tính người quyết định và lý do thay vì chỉ lưu kết quả cuối.

Tự động tạo hàng chờ không đồng nghĩa được tự động liên hệ khách hàng để xin bằng chứng. Việc thu thập bổ sung phải theo quy trình và thẩm quyền của tổ chức.

## 8. Bài thực hành

Dùng đúng bốn hồ sơ và bốn đơn trong mục 2.

### Yêu cầu nộp

1. Bảng ánh xạ trước/sau kèm lý do tách V2 khỏi C1.
2. Một trường hợp xác minh cho SHOP/B9, danh sách ứng viên và bằng chứng còn thiếu.
3. Truy vấn tìm đơn có chủ sở hữu thay đổi và truy vấn đối soát phần chưa gán.
4. Kết quả chạy lại cùng quyết định tách và cùng thao tác ghi hàng chờ.
5. Các kiểm tra chứng minh không mất đơn, không nhân đôi doanh thu và không tạo khách hàng mới chỉ vì chạy lại.

### Tự đối chiếu

- C1 có tên An, gồm CRM/A1 và SHOP/B8; C2 có tên Binh, gồm CRM/A2.
- B9 chưa có mã xác minh, vẫn chưa gán, có đúng một trường hợp mở và hai ứng viên.
- Chỉ O3 đổi chủ từ C1 sang C2; O4 vẫn chờ, giá trị 10.
- Tổng theo chủ: 100 + 50 + 10 = 160.
- Tổng theo vùng: 80 + 80 = 160; mã N gốc vẫn được giữ.
- Có đúng bốn `order_id` duy nhất.
- Chạy lại không tạo C3, không thêm Q-B9 thứ hai và không nhân bản ứng viên.
- Không có dòng nào lấy ứng viên C2 làm chủ sở hữu B9 trước khi có bằng chứng phù hợp.

## Kết luận

Hàng chờ xác minh bảo vệ hệ thống khỏi việc biến một phỏng đoán thành dữ liệu chủ. Thiết kế tốt giữ riêng ứng viên, bằng chứng và liên kết đã được chấp nhận; dùng khóa nguồn để truy ngược; hỗ trợ chạy lại không trùng; và vẫn đưa giao dịch chưa rõ chủ vào đối soát. Trong tình huống này, sửa được C1/C2 nhưng tiếp tục giữ B9 chờ là kết quả đúng, không phải xử lý dang dở.
