# Khử trùng theo khóa, phiên bản và thời điểm hiệu lực

Một bảng nguồn có thể chứa nhiều lần giao của cùng một thay đổi, nhiều phiên bản sửa nội dung và nhiều trạng thái có hiệu lực ở các thời điểm khác nhau. Nếu chỉ giữ một hàng cho mỗi khóa, pipeline có thể xóa nhầm lịch sử hợp lệ. Nếu chỉ giữ hàng đến cuối, một bản cũ được phát lại có thể ghi đè bản sửa mới hơn.

Khử trùng đúng cần bắt đầu từ đơn vị dữ liệu muốn giữ: một sự kiện, một phiên bản của trạng thái hay một mốc hiệu lực trong lịch sử. Khóa, phiên bản và thời điểm hiệu lực có vai trò khác nhau; chúng cùng quyết định hàng nào là bản sao, hàng nào là bản sửa và hàng nào phải tiếp tục tồn tại trong bảng đích.

Bài học trình bày cách chuẩn hóa, phát hiện xung đột, chọn phiên bản có thẩm quyền và dựng khoảng hiệu lực. Các bảng và SQL là dữ liệu học tập, chưa được chạy trên một hệ quản trị cụ thể. Khi triển khai trong kho dữ liệu, lakehouse, Spark hoặc mô hình dbt, cần điều chỉnh cú pháp và cơ chế công bố theo nền tảng đang dùng.

## 1. Xác định grain trước khi viết câu lệnh khử trùng

Grain là ý nghĩa của một hàng. Cùng một `account_id` có thể có nhiều hàng hợp lệ nếu mỗi hàng mô tả một mốc thay đổi gói dịch vụ. Vì vậy, “trùng account ID” chưa đủ để kết luận có dữ liệu thừa.

| Kiểu bảng | Một hàng có thể đại diện cho | Khóa cần xem xét |
|---|---|---|
| Lần giao gốc | Một lần hệ thống nhận bản ghi | Vị trí nguồn hoặc delivery ID |
| Sự kiện nghiệp vụ | Một sự kiện logic ổn định qua retry | Namespace nguồn và Event ID |
| Lịch sử có hiệu lực | Trạng thái của thực thể từ một mốc hiệu lực | Khóa thực thể và mốc/ID thay đổi hiệu lực |
| Phiên bản của một thay đổi | Một bản sửa có thẩm quyền của cùng thay đổi | Khóa thay đổi và revision theo hợp đồng |
| Trạng thái tại thời điểm truy vấn | Một trạng thái của thực thể có hiệu lực tại mốc đó | Khóa thực thể, sau khi áp quy tắc thời gian |

Một bảng raw có nhiều lần giao không nhất thiết sai. Một bảng chuẩn được cam kết duy nhất theo khóa mà vẫn có hai payload khác nhau cho cùng revision lại là vấn đề phải giải quyết.

### 1.1. Ba quan hệ thường bị gộp thành một

```text
Cùng khóa thay đổi + cùng revision + cùng nội dung:
    các lần giao của cùng một phiên bản, có thể khử tác động lặp.

Cùng khóa thay đổi + revision khác:
    các bản sửa của cùng thay đổi, chọn theo thứ tự có thẩm quyền.

Cùng thực thể + mốc hiệu lực khác:
    có thể là các trạng thái lịch sử hoặc trạng thái đã lên lịch,
    không được xóa chỉ vì chung thực thể.
```

Cùng khóa và cùng revision nhưng khác nội dung là xung đột. Nó không thuộc một trong hai lựa chọn đơn giản “giữ bản đầu” hoặc “giữ bản cuối” nếu nguồn chưa có quy tắc phân giải.

### 1.2. Khóa phải có namespace và biểu diễn nhất quán

Nếu ID chỉ duy nhất trong một tenant hoặc nguồn, cần thêm phần đó vào khóa. Hai hệ cùng dùng ID A1 không tự nói về cùng tài khoản.

Chuẩn hóa ID theo hợp đồng: kiểu dữ liệu, phân biệt hoa thường, khoảng trắng có ý nghĩa và encoding. Không tự xóa ký tự hoặc đổi mọi ID sang chữ thường nếu nguồn xem chúng là các danh tính khác nhau.

Khóa null hoặc thiếu không nên được gộp thành một thực thể giả rồi chạy `ROW_NUMBER()` để giữ một hàng. Cần tách trường hợp không đủ danh tính trước khi chọn phiên bản.

## 2. Phân biệt ba trục thứ tự

### 2.1. Revision: bản sửa có thẩm quyền nào?

Revision chỉ có ý nghĩa khi biết phạm vi tăng. Có nguồn tăng version theo toàn thực thể; có nguồn tăng revision riêng cho từng thay đổi có hiệu lực. Hai mô hình đó cần khóa chọn phiên bản khác nhau.

Không so revision giữa hai miền độc lập. Revision 2 của mốc tháng Một có thể là một bản sửa muộn, trong khi revision 1 của mốc tháng Hai là trạng thái mới hơn về thời gian hiệu lực.

Nếu nguồn chỉ có các revision dạng chuỗi, cần xác định thứ tự thực sự. So chuỗi có thể đặt `"10"` trước `"2"`. Không ép kiểu âm thầm nếu tồn tại giá trị không hợp lệ; đưa lỗi chuyển đổi vào kiểm tra dữ liệu.

### 2.2. Effective time: trạng thái có hiệu lực từ khi nào?

`effective_from` mô tả lúc trạng thái bắt đầu áp dụng theo nghiệp vụ. Nó có thể nằm trong quá khứ hoặc tương lai so với lúc hệ thống nhận dữ liệu.

Một bản sửa nhận trong tháng Hai có thể sửa phí có hiệu lực từ tháng Một. Một thay đổi nhận trong tháng Một có thể chỉ bắt đầu áp dụng từ tháng Hai. Giữ hàng nhận cuối cho mỗi account sẽ làm mất những quan hệ đó.

Một hệ thống có thể dùng khoảng hiệu lực `[valid_from, valid_to)` thay vì chỉ một điểm bắt đầu. Cần biết hai đầu khoảng do nguồn cung cấp hay được suy từ chuỗi thay đổi. Không tự dùng `LEAD()` để thay một ngày kết thúc có ý nghĩa khác đã được nguồn cung cấp.

### 2.3. Observed time: hệ thống phân tích thấy bản ghi khi nào?

`observed_at` phục vụ truy vết thời điểm tiếp nhận của pipeline. Nó không tự quyết định revision nào có thẩm quyền và không nhất thiết bằng thời gian commit tại nguồn.

Một bản cũ được replay có thể có observed time mới nhất. Nếu dùng trường đó để chọn trạng thái nghiệp vụ, dữ liệu cũ có thể thắng bản mới.

Observed time có thể được dùng để tái hiện “hệ thống phân tích đã thấy gì tới một mốc”, nếu metadata gốc được giữ đầy đủ. Điều đó không tự chứng minh nguồn hoặc toàn doanh nghiệp đã biết gì tại mốc ấy. Cần đặt tên và phạm vi câu hỏi chính xác.

## 3. Hợp đồng của bộ dữ liệu thực hành

Xét lịch sử gói dịch vụ của tài khoản. Toàn bộ dữ liệu thuộc một namespace nguồn `billing`; trong phạm vi bảng này, `account_id` định danh tài khoản.

Một thay đổi được nhận diện bởi:

```text
change_key = (account_id, effective_from)
```

Mỗi change key có revision số nguyên tăng riêng. Revision cao hơn sửa nội dung của **chính mốc hiệu lực đó**, không xóa mọi mốc khác của tài khoản.

Các trường `plan` và `monthly_fee` là nội dung thay thế của thay đổi. Cùng change key và revision phải có cùng nội dung nghiệp vụ. Thay giá trị `effective_from` không được mô hình này tự coi là sửa cùng change key; cần giao thức điều chỉnh riêng nếu nguồn muốn di chuyển một mốc.

Mọi `effective_from` trong bảng là đầu ngày lúc 00:00:00 UTC. `observed_at` cũng dùng UTC; tất cả thời điểm thuộc năm 2026. `monthly_fee` dùng một đơn vị phí giả định mỗi tháng, chung cho toàn bộ dữ liệu. Không gán loại tiền hoặc suy ra doanh thu đã thu từ tổng các mức phí.

### 3.1. Các lần giao

| Delivery | Account | Effective from | Revision | Plan | Monthly fee | Observed at UTC |
|---|---|---|---:|---|---:|---|
| r01 | A1 | 01-01 | 1 | BASIC | 100 | 01-02 09:00 |
| r02 | A1 | 01-01 | 1 | BASIC | 100 | 01-02 09:05 |
| r03 | A1 | 01-01 | 2 | BASIC | 90 | 01-04 10:00 |
| r04 | A1 | 02-01 | 1 | PLUS | 150 | 01-20 08:00 |
| r05 | A1 | 01-01 | 1 | BASIC | 100 | 02-05 12:00 |
| r06 | A1 | 02-01 | 2 | PLUS | 140 | 02-06 11:00 |
| r07 | A1 | 03-01 | 1 | PRO | 200 | 02-25 09:00 |
| r08 | A2 | 01-10 | 1 | BASIC | 80 | 01-10 07:00 |
| r09 | A2 | 01-10 | 1 | BASIC | 80 | 01-11 07:00 |
| r10 | A2 | 02-10 | 1 | PLUS | 120 | 02-01 08:00 |

Ví dụ `02-01` trong cột effective là ngày 2026-02-01 UTC, không phải ngày 2 tháng Một. Định dạng ngắn chỉ nhằm làm bảng dễ đọc; khi nạp dữ liệu phải dùng định dạng ngày/timestamp không nhập nhằng.

Chốt tập đầu vào cho phần chính của bài là toàn bộ mười lần giao này, được quan sát trước ngày 2026-02-28 UTC. Không có payload xung đột, khóa thiếu hoặc revision không hợp lệ trong bảng.

### 3.2. Đề bài trước khi xem phần đối chiếu

Hãy tạo ba đầu ra riêng:

1. Một hàng đại diện cho mỗi `(account_id, effective_from, revision)` có nội dung nhất quán.
2. Phiên bản được chấp nhận cao nhất cho mỗi change key.
3. Lịch sử khoảng hiệu lực và trạng thái có hiệu lực tại ngày 2026-02-15 UTC.

Sau đó trả lời: nếu xét trạng thái có hiệu lực ngày 2026-02-05 nhưng chỉ dùng dữ liệu pipeline đã thấy tới hết ngày đó, kết quả khác thế nào so với dùng cả mười lần giao?

Giữ lineage để giải thích hàng nào bị loại vì giao lại, hàng nào là revision cũ và hàng nào vẫn phải giữ vì thuộc một mốc hiệu lực khác. Không xóa raw để chỉ còn bảng đã chọn.

## 4. Pipeline biến đổi theo từng trách nhiệm

```mermaid
flowchart LR
    A[Raw delivery có metadata gốc] --> B[Chuẩn hóa khóa, kiểu và thời gian]
    B --> C[Kiểm tra cùng key và revision có xung đột]
    C -->|Nhất quán| D[Một đại diện cho mỗi revision]
    C -->|Xung đột| E[Giữ bằng chứng và chặn công bố phạm vi ảnh hưởng]
    D --> F[Chọn revision cao nhất theo change key]
    F --> G[Dựng khoảng hiệu lực]
    G --> H[Trạng thái tại mốc và bảng phục vụ]
```

Mỗi lớp có grain và điều kiện duy nhất riêng. Tách các bước giúp tránh việc một `ROW_NUMBER()` dài vừa sửa kiểu dữ liệu, vừa chọn trạng thái, vừa che xung đột mà không còn cách kiểm chứng.

### 4.1. Chuẩn hóa trước khi so nội dung

Kiểm tra khóa, revision số nguyên hợp lệ, timestamp có timezone rõ và monthly fee đúng kiểu số/đơn vị. Payload nghiệp vụ được so sau khi áp quy tắc chuyển đổi đã công bố.

Không tự đổi giá trị lỗi thành 0 hoặc null rồi coi như dữ liệu hợp lệ. Hai payload khác nhau có thể bị ép thành cùng giá trị sai, làm bước khử trùng che mất lỗi nguồn.

Với trường tùy chọn, cần định nghĩa null khác chuỗi rỗng hay không. Metadata delivery, trace và observed time không thuộc nội dung gói/phí trong hợp đồng này.

Nếu dùng fingerprint, ghi rõ các trường, kiểu và cách serialization được đưa vào. Fingerprint giúp so sánh nhưng không thay định nghĩa danh tính và quy tắc giải quyết xung đột.
## 5. Phát hiện xung đột trước khi khử trùng

Giả sử `normalized_input` chứa dữ liệu đã chuẩn hóa đúng kiểu, khóa và các trường nghiệp vụ bắt buộc không null. Cùng `(account_id, effective_from, revision)` chỉ được có một nội dung `(plan, monthly_fee)`.

SQL minh họa:

```sql
WITH payload_variants AS (
    SELECT
        account_id,
        effective_from,
        revision,
        plan,
        monthly_fee
    FROM normalized_input
    GROUP BY
        account_id, effective_from, revision, plan, monthly_fee
)
SELECT
    account_id,
    effective_from,
    revision,
    COUNT(*) AS payload_variant_count
FROM payload_variants
GROUP BY account_id, effective_from, revision
HAVING COUNT(*) > 1;
```

Kết quả mong đợi với mười dòng là không có hàng. Việc r01, r02 và r05 có observed time khác nhau không tạo ba payload nghiệp vụ khác nhau: chúng cùng BASIC/100 cho cùng change key và revision 1.

Tình huống độc lập để hiểu quy tắc: một change key nhận revision 4 với phí 100 và cũng nhận revision 4 với phí 110. Nếu nguồn chưa có trường hay quy tắc khác phân giải, không chọn giá trị nào chỉ bằng thời điểm đến hoặc delivery ID.

### 5.1. Không tự lùi về revision cũ khi revision mới xung đột

Nếu loại hai hàng revision 4 khỏi candidate rồi lấy revision 3, bảng đích có thể trông sạch nhưng đã che việc trạng thái mới có thẩm quyền chưa được xác định.

Một chính sách có thể chặn công bố candidate của phạm vi ảnh hưởng, giữ bản đã công bố trước với trạng thái vấn đề được theo dõi và lưu toàn bộ bằng chứng. Hoặc có thể dừng cả lần biến đổi nếu hợp đồng yêu cầu đầu ra đầy đủ.

Nếu dựng khoảng bằng `LEAD()` mà bỏ riêng một mốc xung đột, khoảng trước đó có thể bị kéo dài qua vùng chưa được giải quyết. Vì vậy, không coi thao tác lọc hàng lỗi là đủ để công bố lịch sử hoàn chỉnh. Cần chặn cả phạm vi lịch sử bị ảnh hưởng hoặc có một biểu diễn thiếu dữ liệu được công bố rõ.

Các SQL chọn phiên bản phía sau chỉ được dùng để tạo candidate sau khi bước kiểm tra xác nhận phạm vi đầu vào không còn xung đột chưa giải quyết. Không có xung đột trong dữ liệu chính nên không cần tự thêm một nhánh lựa chọn cho nó.

### 5.2. Giữ hồ sơ lỗi đủ để phân giải

Hồ sơ nên có khóa thay đổi, revision, các payload khác nhau hoặc tham chiếu raw, nguồn quan sát, phiên bản adapter và quyết định xử lý. Không chỉ lưu `duplicate=true` rồi mất dữ kiện khác nhau.

Trong raw, một lần giao vẫn có thể được giữ nguyên để audit. Bảng chuẩn có thể chặn phát hành cho tới khi nguồn xác định bản sửa đúng. Khử trùng không có nhiệm vụ đoán nội dung nghiệp vụ.

## 6. Chọn một đại diện cho mỗi revision

Sau khi xác nhận nội dung cùng key/revision nhất quán, có thể chọn một lần giao làm đại diện. Trong bài, chọn lần pipeline quan sát đầu tiên; nếu timestamp bằng nhau, dùng delivery ID để kết quả lặp lại xác định.

```sql
WITH ranked_deliveries AS (
    SELECT
        delivery_id,
        account_id,
        effective_from,
        revision,
        plan,
        monthly_fee,
        observed_at,
        ROW_NUMBER() OVER (
            PARTITION BY account_id, effective_from, revision
            ORDER BY observed_at ASC, delivery_id ASC
        ) AS delivery_rank
    FROM normalized_input
)
SELECT
    delivery_id AS representative_delivery_id,
    account_id,
    effective_from,
    revision,
    plan,
    monthly_fee,
    observed_at AS representative_observed_at
FROM ranked_deliveries
WHERE delivery_rank = 1;
```

Delivery ID là định danh kỹ thuật duy nhất của fixture. Quy tắc phụ này chỉ chọn metadata đại diện giữa các payload nghiệp vụ đã được chứng minh giống nhau. Nó không có quyền phân giải hai nội dung khác nhau.

Nếu cần giữ lần đầu, lần cuối và số lần giao, có thể tính các thống kê riêng. Không thay một observed timestamp mới bằng timestamp gốc mà không lưu dấu quá trình, vì câu hỏi “đã thấy tới lúc nào” cần dữ liệu quan sát ban đầu.

### 6.1. Kết quả theo từng revision

Có bảy bộ `(account_id, effective_from, revision)` khác nhau:

| Account | Effective from | Revision | Đại diện | Plan | Phí |
|---|---|---:|---|---|---:|
| A1 | 2026-01-01 | 1 | r01 | BASIC | 100 |
| A1 | 2026-01-01 | 2 | r03 | BASIC | 90 |
| A1 | 2026-02-01 | 1 | r04 | PLUS | 150 |
| A1 | 2026-02-01 | 2 | r06 | PLUS | 140 |
| A1 | 2026-03-01 | 1 | r07 | PRO | 200 |
| A2 | 2026-01-10 | 1 | r08 | BASIC | 80 |
| A2 | 2026-02-10 | 1 | r10 | PLUS | 120 |

Ba lần giao không được chọn đại diện là r02, r05 và r09. Chúng không bị kết luận là dữ liệu hỏng; chúng là giao lại của phiên bản đã có.

Bảy hàng ở lớp này chưa phải năm trạng thái lịch sử chuẩn. Vẫn còn hai revision cho mốc tháng Một của A1 và hai revision cho mốc tháng Hai của A1. Bước tiếp theo chọn bản sửa có thẩm quyền cho từng mốc.

## 7. Chọn revision cao nhất đúng phạm vi

Có thể tiếp tục từ lớp một đại diện mỗi revision, gọi là `one_per_revision`:

```sql
WITH ranked_versions AS (
    SELECT
        account_id,
        effective_from,
        revision,
        plan,
        monthly_fee,
        representative_delivery_id,
        representative_observed_at,
        ROW_NUMBER() OVER (
            PARTITION BY account_id, effective_from
            ORDER BY revision DESC
        ) AS version_rank
    FROM one_per_revision
)
SELECT
    account_id,
    effective_from,
    revision,
    plan,
    monthly_fee,
    representative_delivery_id,
    representative_observed_at
FROM ranked_versions
WHERE version_rank = 1;
```

Tại bước này, mỗi change key/revision đã có đúng một hàng nên thứ tự revision không còn hòa giữa các hàng khác payload. Candidate `canonical_changes` có grain một hàng cho mỗi `(account_id, effective_from)`.

### 7.1. Kết quả chọn bản sửa

| Account | Effective from UTC | Revision được chọn | Plan | Phí | Lineage đại diện |
|---|---|---:|---|---:|---|
| A1 | 2026-01-01 | 2 | BASIC | 90 | r03 |
| A1 | 2026-02-01 | 2 | PLUS | 140 | r06 |
| A1 | 2026-03-01 | 1 | PRO | 200 | r07 |
| A2 | 2026-01-10 | 1 | BASIC | 80 | r08 |
| A2 | 2026-02-10 | 1 | PLUS | 120 | r10 |

Revision 1 của mốc 2026-03-01 vẫn cần giữ dù A1 đã có revision 2 cho mốc trước đó. Revision không phải số phiên bản chung xuyên mọi mốc hiệu lực theo hợp đồng đã nêu.

Phân loại toàn bộ mười lần giao theo vai trò trong candidate:

```text
3 lần giao lặp trong cùng revision: r02, r05, r09
2 đại diện revision đã bị bản sửa mới thay: r01, r04
5 đại diện của các mốc hiệu lực chuẩn: r03, r06, r07, r08, r10
```

Đây là một cách phân loại theo từng bước để giải thích đầu ra. Không cộng năm mốc hiệu lực như năm khoản phí cùng tồn tại tại một thời điểm.

### 7.2. Những cách chọn sai trên cùng dữ liệu

| Cách làm | Sai lệch |
|---|---|
| `DISTINCT` trên mọi cột raw | Delivery ID và observed time khác làm bản giao lại vẫn tồn tại |
| Một hàng cho mỗi account | Làm mất các mốc lịch sử và trạng thái đã lên lịch |
| Revision lớn nhất theo account | Revision của các change key không cùng phạm vi so sánh |
| Observed time lớn nhất theo change key | r05 có thể chọn lại BASIC/100 cũ thay BASIC/90 |
| Effective time lớn nhất mà không xét mốc truy vấn | Chọn trạng thái tương lai trước khi nó có hiệu lực |
| `MAX(plan)` và `MAX(monthly_fee)` riêng | Có thể ghép các trường thành payload chưa từng có |
| `ROW_NUMBER()` thiếu quy tắc và bỏ kiểm tra xung đột | Kết quả có thể phụ thuộc kế hoạch chạy hoặc che lỗi nguồn |

Không chỉ thêm nhiều trường vào `ORDER BY` cho tới khi truy vấn trả một hàng. Trước hết phải biết trường nào thể hiện thẩm quyền nghiệp vụ, trường nào chỉ giúp chọn đại diện kỹ thuật.

## 8. Dựng khoảng hiệu lực từ các mốc đã chuẩn hóa

Hợp đồng của ví dụ là mỗi mốc thay thế gói/phí từ `effective_from` cho tới mốc kế tiếp của cùng account. Khi đó có thể suy `valid_to` bằng `LEAD()` sau khi chọn revision:

```sql
SELECT
    account_id,
    effective_from AS valid_from,
    LEAD(effective_from) OVER (
        PARTITION BY account_id
        ORDER BY effective_from
    ) AS valid_to,
    revision,
    plan,
    monthly_fee
FROM canonical_changes;
```

Khoảng dùng quy ước `[valid_from, valid_to)`. `valid_to IS NULL` nghĩa là chưa có mốc kế tiếp trong candidate, không có nghĩa ta biết tài khoản sẽ giữ mãi gói đó trong mọi dữ liệu tương lai.

| Account | Valid from | Valid to, loại trừ | Revision | Plan | Phí |
|---|---|---|---:|---|---:|
| A1 | 2026-01-01 | 2026-02-01 | 2 | BASIC | 90 |
| A1 | 2026-02-01 | 2026-03-01 | 2 | PLUS | 140 |
| A1 | 2026-03-01 | Chưa có mốc sau | 1 | PRO | 200 |
| A2 | 2026-01-10 | 2026-02-10 | 1 | BASIC | 80 |
| A2 | 2026-02-10 | Chưa có mốc sau | 1 | PLUS | 120 |

Nếu nguồn cung cấp sẵn khoảng có thể chồng lấn, cần quy tắc phát hiện/phân giải khoảng theo hợp đồng đó. `LEAD()` trên các điểm bắt đầu không tự sửa mọi dữ liệu temporal.

### 8.1. Trạng thái tại ngày 2026-02-15

Gọi bảng khoảng là `account_history`. Mốc truy vấn là 2026-02-15 00:00:00 UTC:

```sql
SELECT account_id, revision, plan, monthly_fee
FROM account_history
WHERE valid_from <= :valid_as_of
  AND (valid_to IS NULL OR :valid_as_of < valid_to);
```

`:valid_as_of` là tham số timestamp có kiểu và timezone phù hợp với hệ quản trị. Không so timestamp với một chuỗi ngày phụ thuộc thiết lập locale của máy chạy.

Kết quả là A1 PLUS/140 và A2 PLUS/120. Tổng hai mức phí đang áp dụng tại mốc này là 260 trong đơn vị chung của bài. Đây là tổng mức phí danh nghĩa tại một thời điểm, không phải doanh thu giao dịch trong tháng.

Gói PRO/200 của A1 đã được quan sát trong tập đầu vào nhưng chỉ có hiệu lực từ 2026-03-01. “Mốc cuối cùng” và “đang có hiệu lực tại ngày hỏi” không cùng nghĩa.

### 8.2. Trước mốc đầu tiên không tự có trạng thái

A2 bắt đầu lịch sử được cung cấp từ 2026-01-10. Truy vấn ngày 2026-01-05 không nên tự lấy BASIC/80 rồi kéo lùi về quá khứ.

Nếu nghiệp vụ cần biết tài khoản tồn tại trước mốc đầu, phải có dữ kiện hoặc một quy ước nguồn có thẩm quyền. Không điền khoảng thiếu bằng cách suy đoán chỉ để chuỗi lịch sử trông liên tục.
## 9. Truy vấn hiệu lực khác với truy vấn đã biết tại thời điểm đó

Một báo cáo lịch sử có thể đặt hai câu hỏi:

```text
Theo toàn bộ bản sửa đang có, trạng thái hiệu lực ngày 2026-02-05 là gì?

Theo những lần giao pipeline đã thấy tới hết ngày 2026-02-05,
trạng thái hiệu lực tại ngày đó được hiểu là gì?
```

Câu thứ nhất dùng cả mười lần giao đã chốt. Câu thứ hai chỉ dùng các lần có `observed_at < 2026-02-06 00:00:00 UTC`, rồi thực hiện lại quy tắc chọn revision trong tập nhìn thấy đó.

### 9.1. Lọc phạm vi quan sát trước khi chọn revision

Điểm đặt bộ lọc là quan trọng:

```sql
SELECT *
FROM normalized_input
WHERE observed_at < :knowledge_cutoff;
```

Lấy kết quả này làm đầu vào cho bước kiểm tra xung đột, khử lần giao, chọn revision và dựng lịch sử. Không lấy bảng canonical hiện tại rồi lọc observed time của đại diện mới nhất: revision cũ đã bị loại khỏi bảng đó nên không còn để chọn khi quay lại quá khứ.

Trong ví dụ, r06 sửa phí A1 từ 150 thành 140 cho mốc 2026-02-01 nhưng được quan sát ngày 2026-02-06. Nó không thuộc tập “pipeline đã thấy tới hết ngày 2026-02-05”.

r05 đã được quan sát ngày 2026-02-05 nhưng vẫn chỉ là một lần giao của revision 1 cho mốc tháng Một. Nó không thắng revision 2 mà pipeline đã thấy từ ngày 2026-01-04.

### 9.2. Hai câu hỏi cho hai kết quả có thể giải thích

Cả hai cột dưới đều hỏi trạng thái có hiệu lực lúc 2026-02-05 00:00:00 UTC:

| Account | Dùng toàn bộ mười lần giao | Chỉ dùng những lần đã thấy trước 2026-02-06 UTC |
|---|---|---|
| A1 | PLUS/140, revision 2 của mốc 02-01 | PLUS/150, revision 1 của mốc 02-01 |
| A2 | BASIC/80 | BASIC/80 |
| Tổng mức phí tại mốc | 220 | 230 |

A2 PLUS/120 đã được biết từ 2026-02-01 nhưng chỉ có hiệu lực từ 2026-02-10, nên không được chọn cho ngày 2026-02-05 trong cả hai câu hỏi.

Sự khác nhau 10 giữa hai tổng được giải thích bởi bản sửa r06. Không phải một phép cộng bị lặp hoặc một lỗi chọn ngẫu nhiên.

### 9.3. Lưu đủ dữ liệu để tái hiện lịch sử quan sát

Nếu bảng chuẩn chỉ giữ revision hiện tại và ghi đè mọi revision trước, nó không đủ để trả lời mọi câu hỏi “khi đó pipeline đã biết gì”. Cần raw/nhật ký quan sát hoặc mô hình lịch sử hệ thống có phạm vi được xác định.

Một mô hình hai chiều thời gian có thể lưu cả hiệu lực nghiệp vụ và khoảng hệ thống chấp nhận một phiên bản. Tuy nhiên, chỉ có cột ingestion timestamp chưa tự tạo toàn bộ bảo đảm của một mô hình bitemporal. Phải thiết kế các lần đóng/mở khoảng, nguồn thời gian, giao dịch và cách xử lý dữ liệu đã sửa.

Trong bài, observed time chỉ là thời gian pipeline nhận các lần giao. Không dùng nó để tuyên bố nguồn đã tạo hoặc doanh nghiệp đã phê duyệt trạng thái tại đúng thời điểm đó.

Khi replay, giữ metadata quan sát gốc nếu cần tái hiện câu hỏi này; thêm `replayed_at` riêng. Ghi đè mọi observed time bằng thời gian replay sẽ làm mất khả năng dựng lại tập đã thấy ở mốc cũ.

## 10. Xử lý tăng dần mà không bỏ sửa đổi lịch sử

### 10.1. Lọc chỉ theo effective time có thể bỏ mất bản sửa

Một job đã xử lý tới tháng Hai rồi chỉ đọc hàng có `effective_from` lớn hơn mốc đã xử lý sẽ bỏ qua một revision mới sửa mốc tháng Một.

Cần phân biệt cách tìm thay đổi mới với cách đặt thay đổi vào lịch sử. Tiến độ nguồn/ingestion/change tracking có thể phát hiện dữ liệu mới nhận; effective time cho biết vùng lịch sử bị ảnh hưởng.

Một khoảng đọc chồng gần đây có thể hỗ trợ bắt một số lần đến muộn, nhưng chỉ bảo vệ trong độ dài đã chọn. Nếu nguồn cho phép sửa bất kỳ thời điểm quá khứ nào, lookback hữu hạn không tự bảo đảm đầy đủ; cần nguồn thay đổi hoặc đối soát có phạm vi phù hợp.

### 10.2. Phạm vi cập nhật tối thiểu phụ thuộc thay đổi

Một revision mới chỉ đổi phí của cùng change key có thể không đổi ranh giới khoảng, nhưng vẫn thay nội dung của khoảng đó và các bảng aggregate phụ thuộc.

Một mốc hiệu lực mới chèn vào giữa hai mốc làm đổi ít nhất hai thứ:

```text
Mốc trước phải kết thúc tại điểm bắt đầu mới.
Mốc mới có điểm kết thúc là mốc kế tiếp.
```

Nếu chỉ append hàng mới mà không tính lại `valid_to` của mốc trước, lịch sử có thể chồng lấn. Với dữ liệu nhỏ, tính lại toàn lịch sử của các account bị ảnh hưởng có thể dễ chứng minh hơn một chuỗi cập nhật riêng lẻ.

### 10.3. Di chuyển hoặc hủy một mốc hiệu lực cần hợp đồng riêng

Trong ví dụ, effective_from là một phần change key. Nếu nguồn muốn dời một thay đổi từ ngày 02-01 sang 02-03, chỉ gửi một hàng key mới không tự xóa mốc 02-01 cũ.

Có thể cần một `change_id` ổn định với phiên bản có thể đổi effective time, hoặc sự kiện hủy/thu hồi mốc cũ và tạo mốc mới có liên kết. Mô hình phải xác định đoạn lịch sử nào còn hiệu lực sau điều chỉnh.

Không coi mọi delete là cùng một loại hành động. Xóa tài khoản từ một ngày, hủy một mốc lên lịch và tombstone của log có ngữ nghĩa khác nhau. Nếu hủy một mốc, phải tính lại khoảng lân cận; nếu xóa thực thể, có thể cần marker version để bản cũ không phục hồi trạng thái.

Các tình huống này không xuất hiện trong mười dòng chính. Chúng là điều kiện cần làm rõ trước khi mở rộng hợp đồng của bài sang nguồn có thao tác xóa hoặc chỉnh ranh giới.

### 10.4. Công bố candidate nhất quán

Một lần chạy có thể chuẩn bị candidate theo account hoặc phạm vi lịch sử, kiểm tra khóa và khoảng, rồi công bố bằng snapshot, transaction hoặc cơ chế được nền tảng hỗ trợ.

Nếu hai job cùng ghi candidate theo mốc nguồn khác nhau, bản chạy xong sau chưa chắc có dữ liệu mới hơn. Cần mốc đầu vào, quyền ghi và quy tắc phiên bản để một candidate cũ không thay kết quả mới.

Chỉ dùng `MERGE` theo key không tự chứng minh khóa duy nhất trên mọi hệ hoặc mọi cách ghi cạnh tranh. Candidate phải có đúng một quyết định cho mỗi khóa, và sink cần giao thức commit/isolation phù hợp.

Nếu xóa các khóa không xuất hiện trong candidate, phải chắc candidate đầy đủ cho phạm vi thay thế. Một tập nhỏ chỉ chứa revision mới nhận không phải toàn lịch sử account để thay thế vô điều kiện.

### 10.5. Tính lặp lại của phép biến đổi

Với cùng snapshot đầu vào, cùng hợp đồng và cùng phiên bản logic, chạy lại cần tạo cùng nội dung nghiệp vụ. Điều này đòi hỏi:

- Quy tắc chọn phiên bản không dựa vào thứ tự đọc không được bảo đảm.
- Các trường metadata đại diện có tie-breaker xác định sau khi nội dung đã được kiểm tra.
- Dữ liệu tham chiếu và quy tắc chuyển đổi thời gian/đơn vị có phiên bản nếu ảnh hưởng kết quả.
- Giao thức ghi không cộng lại cùng trạng thái snapshot như một delta mới.

`ROW_NUMBER()` trả một số thứ tự không tự tạo tính lặp lại nếu `ORDER BY` còn hòa giữa các payload có ý nghĩa khác nhau. Dùng một delivery ID chỉ để phá hòa cho xung đột cũng không làm quyết định trở nên đúng về nghiệp vụ.

## 11. Kiểm tra chất lượng theo từng lớp

### 11.1. Điều kiện trước khi chọn hàng

Kiểm tra các trường định danh bắt buộc, revision đúng kiểu/phạm vi, timestamp không nhập nhằng và trường payload đúng đơn vị. Kiểm tra cùng change key/revision có nhiều biến thể nội dung hay không.

Ở phạm vi đã chốt, cần biết số raw delivery, số phiên bản và số change key. Trong bộ dữ liệu, các số lần lượt là 10, 7 và 5. Đây là số kỳ vọng của bài, không phải một ngưỡng cố định để áp cho mọi lần chạy sản xuất.

### 11.2. Điều kiện của bảng canonical

Candidate phải duy nhất theo `(account_id, effective_from)`. Mỗi hàng phải có revision cao nhất trong tập đầu vào hợp lệ, không phải cao nhất trong một cửa sổ ingestion tình cờ bị thiếu dữ liệu cần thiết.

SQL kiểm tra tính duy nhất:

```sql
SELECT account_id, effective_from, COUNT(*) AS row_count
FROM canonical_changes
GROUP BY account_id, effective_from
HAVING COUNT(*) > 1;
```

Kết quả mong đợi là không có hàng. Bảng có unique key nhưng thiếu một mốc vẫn chưa đạt; cần đối chiếu cả tập khóa trong phạm vi dự kiến và lineage của revision được chọn.

### 11.3. Điều kiện của lịch sử hiệu lực

Với hợp đồng dựng từ các mốc, cần xác nhận `valid_from` là duy nhất theo account; nếu `valid_to` có giá trị thì nó lớn hơn `valid_from`; khoảng kế tiếp bắt đầu ở điểm kết thúc của khoảng trước theo quy tắc đã chọn.

Có thể dùng một self-join có kiểm soát để tìm hai khoảng cùng account chồng lấn theo điều kiện nửa mở. Nếu mô hình cho phép các loại trạng thái độc lập cùng thời điểm, phải thêm chiều trạng thái đó vào grain thay vì báo mọi giao nhau là lỗi.

Tại một mốc truy vấn và trong miền đã có dữ liệu, mỗi account của bài có tối đa một trạng thái được chọn. Ngày trước mốc đầu không có hàng không nhất thiết là lỗi; đó là giới hạn lịch sử đã cung cấp.

### 11.4. Các tình huống kiểm chứng có ý nghĩa

Trong môi trường phát triển, có thể dùng các tình huống sau để kiểm chứng hợp đồng:

| Tình huống | Điều cần xác nhận |
|---|---|
| Giao lại cùng key/revision/payload | Không đổi nội dung canonical và không nhân số khoảng |
| Bản cũ có observed time mới hơn | Không ghi đè revision mới có thẩm quyền |
| Cùng revision khác payload | Có xung đột, không chọn tùy ý |
| Thay đổi được gửi trước ngày hiệu lực | Chưa trở thành trạng thái đang áp dụng quá sớm |
| Bản sửa hồi tố | Sửa đúng khoảng quá khứ và giữ các mốc khác |
| Truy vấn đúng ranh giới khoảng | Chọn một trạng thái theo quy tắc nửa mở |
| Chạy lại cùng dữ liệu hoặc đổi thứ tự đọc | Giữ cùng kết quả nghiệp vụ |
| Candidate chỉ có một phần lịch sử | Không thay toàn bộ account làm mất mốc khác |

Các mục này mô tả việc cần kiểm chứng, không phải báo cáo các SQL hoặc job đã được chạy trong bài.

## 12. Quan sát và giải thích kết quả biến đổi

Có thể theo dõi số giao lại, revision bị thay, xung đột chưa giải quyết, mốc hiệu lực mới và bản sửa hồi tố theo nguồn/phiên bản adapter. Các chỉ số giúp phân biệt nguồn gửi lặp với một đợt sửa lịch sử có chủ đích.

Log hoặc bảng lineage nên liên kết canonical change với các revision đầu vào và mốc chốt của lần chạy. Không đưa mọi payload hoặc ID có cardinality vô hạn vào nhãn metric chỉ để tìm bản trùng.

Khi người dùng thấy báo cáo quá khứ đổi, cần trả lời được đó là bản sửa nào, có hiệu lực từ lúc nào và pipeline đã quan sát nó khi nào. Hai mốc này giúp giải thích chênh lệch thay vì gọi mọi thay đổi là “dữ liệu trễ”.

Các mô hình dbt hoặc bước Spark/SQL có thể tách lớp staging chuẩn hóa, lớp chọn version và lớp lịch sử/serving. Điều quan trọng là grain, kiểm tra xung đột và hợp đồng thời gian được giữ qua các lớp; tên công cụ không tự tạo các bảo đảm đó.
## 13. Bài tập củng cố

Sử dụng mười lần giao và hợp đồng revision theo change key ở mục 3. Các tình huống bổ sung là độc lập và không được cộng vào dữ liệu chính.

### Bài 1: Xác định các khóa

Nêu khóa thực thể, change key và khóa nhận diện một revision trong ví dụ. Vì sao `account_id` một mình không đủ làm grain của bảng lịch sử? Khi nào cần thêm namespace nguồn hoặc tenant?

### Bài 2: Phân loại đầu vào

Liệt kê ba lần giao lặp không được chọn đại diện. Tính số revision khác nhau và số change key chuẩn sau chọn bản sửa. Revision cũ và lần giao lặp có phải cùng một loại dữ liệu không?

### Bài 3: Bản cũ đến sau

Nếu chọn observed time lớn nhất cho mốc 2026-01-01 của A1, hàng nào có thể thắng và mức phí nào bị chọn sai? Hãy giải thích quyết định đúng bằng revision, không chỉ bằng ngày quan sát.

### Bài 4: Revision và hiệu lực khác phạm vi

A1 có revision 2 cho mốc tháng Một và tháng Hai, nhưng chỉ revision 1 cho mốc tháng Ba. Có được loại mốc tháng Ba vì revision nhỏ hơn không? Mốc tháng Ba có được dùng làm trạng thái tại ngày 2026-02-15 không?

### Bài 5: Khoảng nửa mở

Với lịch sử chuẩn, truy vấn đúng ngày 2026-02-01 00:00 UTC của A1 chọn gói nào? Nếu hai khoảng đều bao gồm điểm kết thúc/bắt đầu chung, vấn đề gì có thể xảy ra?

### Bài 6: Hai mốc thời gian của câu hỏi

Tính trạng thái A1/A2 có hiệu lực ngày 2026-02-05 khi dùng toàn bộ mười lần giao. Sau đó chỉ dùng dữ liệu quan sát trước 2026-02-06 UTC rồi tính lại. Bộ lọc observed time phải đặt ở lớp nào và vì sao?

### Bài 7: Xung đột cùng revision

Tình huống độc lập: cùng một change key và revision có hai mức phí khác nhau. Vì sao thêm delivery ID vào `ORDER BY` chưa giải quyết đúng dữ liệu? Có được xóa cả hai rồi âm thầm lấy revision thấp hơn để công bố không?

### Bài 8: Tăng dần và bản sửa hồi tố

Một job chỉ nhận những hàng có effective_from sau mốc tháng Hai đã xử lý. Nó có bắt được revision mới cho tháng Một không? Hãy phân biệt trường dùng để tìm dữ liệu mới nhận với trường quyết định khoảng lịch sử chịu ảnh hưởng.

### Bài 9: Chèn hoặc dời mốc

Tình huống độc lập: chèn một mốc hiệu lực vào giữa hai mốc đã công bố. Vì sao chỉ append một khoảng mới có thể sai? Nếu effective_from là một phần khóa nhưng nguồn muốn dời một mốc cũ sang ngày khác, cần làm rõ hợp đồng gì?

### Bài 10: Công bố candidate và số học

Một candidate chỉ chứa revision mới nhất của một mốc. Nó có đủ để thay toàn bộ lịch sử account không? Với dữ liệu chính, tổng phí tại ngày 2026-02-15 là bao nhiêu, và vì sao không gọi số đó là doanh thu đã thu?

## 14. Tự đối chiếu

**Bài 1.** Khóa thực thể là account ID trong namespace billing của bài. Change key là `(account_id, effective_from)`; khóa một revision thêm `revision` vào cặp này. Một account có nhiều mốc lịch sử/tương lai hợp lệ. Nếu ID không duy nhất xuyên nguồn hoặc tenant thì phải thêm namespace tương ứng vào khóa ở các lớp liên quan.

**Bài 2.** r02 và r05 lặp cùng phiên bản với r01; r09 lặp với r08. Có bảy revision khác nhau và năm change key chuẩn. Giao lặp cùng revision không thêm nội dung; revision cũ là một bản sửa khác từng có ý nghĩa và có thể cần giữ cho audit hoặc câu hỏi lịch sử quan sát.

**Bài 3.** r05 được quan sát ngày 2026-02-05, muộn hơn r03 ngày 2026-01-04, nên cách chọn theo observed time có thể đưa phí về 100. Quyết định đúng giữ revision 2 BASIC/90 cho mốc tháng Một. Việc phát lại revision 1 không làm nó mới hơn về thẩm quyền.

**Bài 4.** Không được loại. Revision tăng riêng theo từng change key, nên revision 1 của tháng Ba không thua revision 2 của tháng Hai. Nó vẫn chưa có hiệu lực tại ngày 2026-02-15, nên trạng thái A1 lúc đó là PLUS/140, không phải PRO/200.

**Bài 5.** Chọn PLUS/140 theo tập bản sửa đầy đủ của bài. Khoảng BASIC kết thúc loại trừ lúc 02-01, khoảng PLUS bắt đầu bao gồm mốc đó. Nếu cùng bao gồm ranh giới, một account có thể khớp hai trạng thái trong một truy vấn tại cùng thời điểm.

**Bài 6.** Dùng đầy đủ dữ liệu: A1 PLUS/140, A2 BASIC/80, tổng 220. Chỉ dữ liệu đã thấy trước ngày 02-06: A1 PLUS/150, A2 BASIC/80, tổng 230. Lọc observed time trước kiểm tra/chọn revision và dựng lịch sử. Bảng canonical hiện tại đã loại revision cũ nên lọc nó sau cùng không tự tái hiện được kết quả quá khứ.

**Bài 7.** Delivery ID chỉ tạo một lựa chọn kỹ thuật xác định, không cung cấp thẩm quyền cho payload. Cần giữ bằng chứng và phân giải hoặc chặn công bố phạm vi bị ảnh hưởng. Không lùi ngầm về revision thấp, vì điều đó che trạng thái mới đang xung đột; bỏ mốc còn có thể làm khoảng trước bị kéo dài sai khi tính `LEAD()`.

**Bài 8.** Không bảo đảm bắt được, vì bản sửa có thể giữ effective_from tháng Một nhưng mới được nhận hôm nay. Dùng vị trí nguồn, change tracking hoặc metadata tiếp nhận theo hợp đồng để tìm dữ liệu mới; dùng effective time để xác định lịch sử cần tính lại. Một lookback hữu hạn chỉ bảo vệ phạm vi giới hạn đã chọn.

**Bài 9.** Mốc mới thay điểm kết thúc của khoảng trước và có điểm kết thúc theo mốc sau; append riêng có thể tạo chồng lấn. Dời ngày trong một khóa cấu thành từ ngày không tự xóa khóa cũ. Cần một change ID ổn định có phiên bản hoặc quy trình hủy/thu hồi và tạo mốc mới được liên kết, rồi tính lại vùng lịch sử liên quan.

**Bài 10.** Không, trừ khi đã có thêm dữ liệu/ngữ cảnh làm candidate đầy đủ cho toàn phạm vi thay thế theo hợp đồng. Ngày 02-15 có A1 140 và A2 120, tổng mức phí 260. Nó là trạng thái mức phí danh nghĩa tại một mốc, không phải tập giao dịch hay khoản tiền đã thực sự thu trong kỳ.

## 15. Bản ghi quyết định cho một phép khử trùng

Một mô hình có thể ghi lại quyết định thiết kế như sau:

```text
Nguồn và phạm vi ID:
    billing; account_id duy nhất trong phạm vi bảng thực hành

Grain raw:
    một lần giao, giữ delivery ID và observed time gốc

Grain một revision:
    account_id + effective_from + revision

Payload cần nhất quán:
    plan + monthly_fee trong cùng đơn vị đã công bố

Phạm vi revision:
    tăng riêng theo account_id + effective_from

Xử lý cùng revision khác payload:
    báo xung đột, giữ bằng chứng, không công bố candidate đầy đủ giả tạo

Chọn bản có thẩm quyền:
    revision cao nhất trong cùng change key, trên tập đầu vào đã chốt

Lịch sử:
    [effective_from, mốc kế tiếp) theo account, khi hợp đồng nguồn cho phép

Truy vấn tại mốc:
    chỉ chọn khoảng chứa valid_as_of; không lấy trạng thái tương lai quá sớm

Truy vấn theo quan sát:
    chốt tập raw theo observed cutoff trước khi chọn revision

Công bố:
    candidate có kiểm tra và lineage, quyền ghi/commit được điều phối
```

Khi nguồn thực có mô hình khác, thay hợp đồng trước khi thay câu SQL. Đặc biệt, revision tăng toàn thực thể, revision tăng theo change key và Event ID của giao dịch bất biến không được dùng thay nhau.

Trong bộ dữ liệu, khử ba lần giao lặp chỉ là bước đầu. Việc chọn đúng bản sửa cho từng mốc giữ được năm thay đổi có hiệu lực; dựng khoảng và lọc theo mốc truy vấn mới tạo trạng thái phục vụ. Giữ riêng lịch sử quan sát giúp giải thích vì sao một báo cáo quá khứ được sửa sau khi pipeline nhận thêm dữ liệu có thẩm quyền.