# Quản lý late arriving fact, late arriving dimension và bản ghi chưa biết

Một giao dịch xảy ra hôm thứ Hai nhưng đến kho dữ liệu hôm thứ Năm. Một giao dịch khác đã đến đúng giờ, nhưng thông tin khách hàng tương ứng vẫn chưa được chuyển sang dimension. Nếu bỏ các giao dịch này khỏi báo cáo, tổng tiền bị thiếu. Nếu gắn chúng vào phiên bản khách hiện tại chỉ để có khóa ngoại, báo cáo lịch sử có thể sai.

Dữ liệu đến muộn là tình huống thiết kế bình thường của kho dữ liệu, không chỉ là ngoại lệ cần sửa thủ công. Cần giữ danh tính, thời gian và trạng thái phân giải; quyết định rõ điều gì được công bố tạm; sau đó cập nhật đúng phạm vi mà không nhân giao dịch hay xóa dấu vết.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt fact đến muộn, dimension đến muộn và phiên bản lịch sử của dimension đến muộn.
- Chọn đúng mốc thời gian khi gắn fact với dimension có lịch sử.
- Phân biệt chưa biết hợp lệ, không áp dụng, chờ tham chiếu và dữ liệu sai.
- So sánh giữ chờ, dùng unknown member và tạo inferred member.
- Thiết kế phân giải lại, cập nhật fact và bảng tổng hợp có tính lặp an toàn.
- Đo phần thiếu và phần chưa phân loại, đồng thời kiểm chứng báo cáo sau dữ liệu muộn trong dbt, Spark và quy trình DataOps.

## 2. “Đến muộn” phải được xác định so với điều gì?

Một bản ghi có nhiều mốc thời gian:

| Mốc | Vai trò |
|---|---|
| Thời điểm nghiệp vụ | Giao dịch hoặc sự kiện thực sự được cho là đã xảy ra |
| Thời điểm nguồn công bố | Nguồn cam kết hoặc cho phép đọc thay đổi |
| Thời điểm tiếp nhận | Nền tảng nhận được bản ghi |
| Thời điểm khả dụng | Bản ghi chuẩn hóa hoặc đầu ra đủ điều kiện để sử dụng |
| Kỳ công bố/chốt | Ranh giới mà sản phẩm dữ liệu xem dữ liệu đã đủ hoặc tạm đủ |

Một fact có thể đến sau thời điểm nghiệp vụ nhưng vẫn trong giới hạn nguồn cam kết. Nó cũng có thể đến đúng nguồn nhưng muộn so với hạn báo cáo. Khảo sát cần nêu rõ mốc và mức trễ, thay vì dùng một cờ `is_late` không có định nghĩa.

### 2.1. Late arriving fact

Fact đến muộn là một dữ kiện nghiệp vụ được nhận hoặc đủ điều kiện dùng sau mốc kỳ vọng của pipeline/đầu ra. Ví dụ, dòng bán thuộc ngày 02/05 chỉ được tiếp nhận ngày 05/05.

Ảnh hưởng không chỉ nằm ở ngày tiếp nhận. Fact đó có thể yêu cầu cập nhật phân vùng ngày 02/05, bảng tổng hợp của tháng, chỉ tiêu theo sản phẩm và phiên bản chiều tại ngày bán.

### 2.2. Late arriving dimension

Dimension đến muộn khi fact cần một thành viên hoặc thuộc tính mô tả nhưng dữ liệu đó chưa sẵn sàng trong kho. Fact có thể đã có mã khách nguồn hợp lệ, nhưng `dim_customer` chưa có khách tương ứng.

Không nên gọi khách đó “không tồn tại” chỉ vì pipeline dimension chưa nạp xong. Cần giữ dữ kiện nguồn và trạng thái chờ phân giải.

### 2.3. Phiên bản lịch sử đến muộn

Dimension có khách hiện tại nhưng thiếu phiên bản có hiệu lực tại thời điểm fact. Đây là tình huống khác với việc toàn bộ khách chưa tồn tại.

Ví dụ, khách chuyển từ SOUTH sang NORTH ngày 03/05. Kho đã biết phiên bản NORTH, nhưng một fact ngày 02/05 vừa đến. Gắn fact vào NORTH chỉ vì đó là dòng hiện tại sẽ làm sai báo cáo theo khu vực lúc bán.

Cũng có thể có hiệu chỉnh hồi tố: nguồn xác nhận sau này rằng khoảng hiệu lực trước đó sai. Cần quy trình sửa lịch sử và đánh giá ảnh hưởng, không chỉ thêm một dòng mới vào cuối dimension.

## 3. Gắn fact với dimension theo đúng hợp đồng lịch sử

### 3.1. Dùng thời điểm nghiệp vụ đã chọn

Với dimension kiểu SCD có khoảng hiệu lực, điều kiện thường có dạng:

```sql
fact.customer_id = dimension.customer_id
AND fact.sale_date >= dimension.valid_from
AND (
    fact.sale_date < dimension.valid_to
    OR dimension.valid_to IS NULL
)
```

Đây là khoảng nửa mở `[valid_from, valid_to)`. Thời điểm đúng bằng `valid_to` không thuộc phiên bản cũ.

Công thức chỉ có ý nghĩa khi:

- Khóa khách cùng phạm vi danh tính.
- `sale_date` là mốc mà nghiệp vụ yêu cầu dùng để chọn phiên bản.
- Cấp độ thời gian đủ chính xác. Nếu thuộc tính đổi giữa ngày, có thể cần timestamp thay vì DATE.
- Các khoảng không chồng lấn theo mô hình lịch sử đã chọn.
- Dữ liệu chiều có căn cứ về thời điểm hiệu lực.

Không dùng `ingested_at` thay `sale_date` chỉ vì dễ lọc hơn. Không dùng phiên bản hiện tại làm mặc định khi truy vấn yêu cầu thuộc tính tại lúc giao dịch.

### 3.2. Phải phân biệt không khớp và khớp nhiều

Kết quả phân giải có thể là:

| Số phiên bản phù hợp | Diễn giải |
|---:|---|
| 1 | Có thể gắn nếu các điều kiện khác đã đạt |
| 0 | Thiếu thành viên, thiếu lịch sử, khoảng trống hoặc khóa không đúng |
| Lớn hơn 1 | Lịch sử chồng lấn, ánh xạ không duy nhất hoặc lỗi grain |

Không dùng `ROW_NUMBER` chọn tùy ý một phiên bản trong trường hợp khớp nhiều rồi coi đã xử lý xong. Cần giải quyết nguyên nhân hoặc có quy tắc có thẩm quyền rõ ràng.

### 3.3. “Đúng lịch sử hiện đã biết” khác “đã biết lúc đó”

Khi sửa báo cáo theo dữ kiện mới được xác nhận, có thể cần lịch sử nghiệp vụ đã hiệu chỉnh. Khi tái hiện một quyết định từng phát ra, lại cần biết phiên bản nào thực sự khả dụng hoặc được dùng lúc đó.

Chỉ có `valid_from`/`valid_to` chưa đủ cho câu hỏi thứ hai. Có thể cần lưu phiên bản được dùng trong nhật ký quyết định hoặc một mô hình lịch sử ghi nhận đủ để tái dựng. Không để việc phân giải lại xóa mất bằng chứng đầu vào của một quyết định đã phát ra nếu yêu cầu cần giữ bằng chứng đó.

## 4. Bản ghi chưa biết có nhiều nguyên nhân

| Trạng thái | Ví dụ | Cách xử lý cần cân nhắc |
|---|---|---|
| Chưa xác định hợp lệ | Khách mua ẩn danh, hợp đồng cho phép không có mã khách | Giữ nhóm chưa xác định hợp lệ, không chờ một dimension chắc chắn sẽ đến |
| Không áp dụng | Fact hệ thống không có khái niệm khách | Dùng trạng thái không áp dụng nếu cần; không coi là lỗi khách |
| Chờ thành viên | Có mã khách hợp lệ nhưng thành viên chưa nạp | Giữ mã/phạm vi, đưa vào hàng chờ phân giải hoặc tạo inferred member |
| Chờ phiên bản lịch sử | Có khách nhưng thiếu khoảng hiệu lực cho fact | Chờ hoặc bổ sung lịch sử có căn cứ; không tự gắn bản hiện tại |
| Khóa sai hoặc thiếu bắt buộc | Đơn yêu cầu khách nhưng khóa rỗng/sai định dạng | Báo lỗi/cách ly theo hợp đồng |
| Xung đột | Cùng mã tại mốc có nhiều phiên bản hoặc ánh xạ | Không công bố phân loại như đã xác định; xử lý xung đột |

Có thể biểu diễn một số trạng thái bằng các special member, cờ riêng hoặc metadata phân giải. Điều quan trọng là người vận hành và người dùng không mất khả năng phân biệt nguyên nhân.

Một tỷ lệ khóa ngoại tồn tại 100% không đồng nghĩa dimension đã đầy đủ, nếu mọi fact chưa xử lý đều trỏ vào một dòng `UNKNOWN`.

## 5. Ba chiến lược chính cho dimension đến muộn

### 5.1. Giữ fact ở vùng chờ

Fact được tiếp nhận và kiểm tra nhưng chưa đưa vào đầu ra cần dimension đầy đủ. Hàng chờ giữ khóa nghiệp vụ, mốc chọn phiên bản, lý do, thời gian bắt đầu chờ và số lần thử phù hợp.

Ưu điểm là đầu ra được công bố có thể giữ hợp đồng chặt. Đánh đổi là báo cáo có thể thiếu tổng hoặc trễ nếu không có chính sách tạm và phép đo phần chờ.

Không được xóa fact khỏi lớp nguồn hoặc coi pipeline đã đủ dữ liệu chỉ vì đã chuyển phần lỗi sang vùng khác. Hàng chờ phải có chủ sở hữu, giới hạn tuổi và cách đối soát.

### 5.2. Dùng unknown member chung

Có thể công bố fact với một khóa đặc biệt, ví dụ `-1`, đại diện giá trị chưa biết trong dimension, nếu nền tảng và kiểu khóa cho phép. Dòng đặc biệt giúp giữ fact trong phép join và tổng hợp.

Cần giữ thêm thông tin để phân giải về sau:

```text
fact business key
source_system và customer_id nguồn trong phạm vi được phép
business time dùng để chọn phiên bản
resolution_status và reason
first_unresolved_at
last_resolution_attempt_at
```

Không thể nhìn vào key `-1` rồi suy ra fact thuộc khách nào. Nếu bỏ khóa nguồn và lý do, việc thay `-1` bằng phiên bản đúng có thể không còn khả thi.

Unknown chung cũng không phải một khách thật. Đếm distinct customer_version_key có thể coi toàn bộ nhóm đó là một khách, tạo chỉ tiêu sai. Cần định nghĩa riêng mẫu số và cách hiển thị khách chưa xác định.

### 5.3. Tạo inferred member theo từng danh tính đã biết

Nếu mã khách nguồn đáng tin và đã xác định danh tính, có thể tạo một thành viên suy ra với khóa riêng, nhưng các thuộc tính chưa biết. Cách này thường được gọi là inferred member.

Khác với unknown chung, mỗi danh tính có một bản ghi placeholder riêng, giúp fact liên kết được với đúng đối tượng ngay cả khi thuộc tính đến sau.

Cần kiểm soát:

- Không tạo nhiều inferred member cho cùng một danh tính khi các tác vụ chạy đồng thời.
- Không suy ra tên, khu vực hoặc thời gian hiệu lực chưa có căn cứ.
- Có trạng thái inferred rõ ràng và quy trình hoàn thiện.
- Kiểu lịch sử nào đang dùng và những fact nào phải gán lại khi lịch sử thật đến.

Nếu dữ liệu bổ sung chỉ hoàn thiện cùng một phiên bản đã được xác nhận, có thể cập nhật placeholder theo chính sách. Nếu dữ liệu đến cho thấy nhiều phiên bản lịch sử, phải tạo/sửa các phiên bản đúng và phân giải lại fact theo thời điểm. Không điền khu vực hiện tại vào placeholder rồi tự coi nó đúng cho mọi quá khứ.

### 5.4. Chọn chiến lược theo đầu ra

| Điều kiện | Hướng có thể phù hợp |
|---|---|
| Không được công bố phân tích nếu dimension chưa đủ | Giữ chờ và báo rõ phần thiếu, cùng hạn xử lý |
| Tổng giao dịch vẫn cần có trong báo cáo tạm | Unknown có trạng thái và cơ chế phân giải lại |
| Danh tính thực thể chắc chắn, thiếu thuộc tính | Inferred member có kiểm soát, phù hợp mô hình lịch sử |
| Thiếu phiên bản lịch sử, hiện tại đã có | Chờ phiên bản và giữ fact; không dùng hiện tại làm thay thế ngầm |
| Khóa sai hoặc xung đột | Xử lý chất lượng/định danh, không coi như trễ thông thường |

Có thể dùng nhiều cách cho các sản phẩm khác nhau. Quyết định cần gắn với chất lượng, hạn công bố và cách người dùng sử dụng phần chưa phân loại.

## 6. Tình huống xuyên suốt: bán hàng theo khu vực lịch sử

Đây là dữ liệu học tập giả định. Số tiền là **VND nguyên**. Các ngày dùng năm **2026**, múi giờ **Asia/Ho_Chi_Minh**. Dimension đổi ở đầu ngày, nên DATE đủ cho bài này.

### 6.1. Hợp đồng báo cáo

- Grain fact là một dòng bán, khóa `sale_line_id` duy nhất trong nguồn SHOP_A.
- Số tiền của mọi dòng bán hợp lệ phải được giữ trong tổng tạm, kể cả chưa phân giải khu vực.
- Khu vực phải phản ánh thuộc tính khách tại ngày bán.
- Khách ẩn danh được phép; đó là trạng thái hợp lệ, không phải dữ liệu chờ khách.
- Báo cáo tạm hiển thị số tiền chưa phân loại và trạng thái dữ liệu.
- Chỉ công bố trạng thái hoàn tất phân giải khi mọi fact cần khách đã được gắn đúng phiên bản hoặc được xử lý bằng ngoại lệ đã định nghĩa.

Tổng giao dịch đầy đủ và phân loại khách đầy đủ là hai điều kiện khác nhau. Một báo cáo có thể đạt điều kiện đầu mà chưa đạt điều kiện sau.

### 6.2. Fact nhận được

| sale_line_id | customer_id | sale_date | amount_vnd | received_date |
|---|---|---|---:|---|
| F1 | C1 | 2026-05-02 | 100000 | 2026-05-05 |
| F2 | C2 | 2026-05-04 | 200000 | 2026-05-04 |
| F3 | C1 | 2026-05-04 | 150000 | 2026-05-04 |
| F4 | NULL, khách ẩn danh hợp lệ | 2026-05-05 | 50000 | 2026-05-05 |

Giả sử manifest nguồn xác nhận đây là toàn bộ bốn dòng hợp lệ trong phạm vi bài. Không có gửi lại, cập nhật, hoàn hoặc tiền tệ khác trong bộ chuẩn.

### 6.3. Lịch sử dimension thật sự cần có

| customer_version_key | customer_id | region | valid_from | valid_to | Khả dụng trong kho |
|---:|---|---|---|---|---|
| 101 | C1 | SOUTH | 2026-05-01 | 2026-05-03 | 06/05 lúc 11:00 |
| 102 | C1 | NORTH | 2026-05-03 | NULL | 03/05 lúc 07:00 |
| 201 | C2 | CENTRAL | 2026-05-01 | NULL | 06/05 lúc 10:00 |

Dữ liệu đến ngày 06/05 đã xác nhận các khoảng hiệu lực trên. Không được suy ra mốc 01/05 chỉ từ thời điểm thành viên được nạp ngày 06/05; đó là dữ kiện nguồn bổ sung của bài.

### 6.4. Trạng thái tại cuối ngày 05/05

Lúc này chỉ phiên bản C1 key 102 khả dụng:

| Fact | Trạng thái đúng | Khóa/nhóm công bố tạm theo thiết kế |
|---|---|---|
| F1 | Chờ phiên bản C1 có hiệu lực ngày 02/05 | Unknown với lý do lịch sử thiếu |
| F2 | Chờ thành viên C2 | Unknown với lý do thành viên thiếu |
| F3 | Đã phân giải đúng C1 ngày 04/05 | 102, NORTH |
| F4 | Ẩn danh hợp lệ | Nhóm chưa xác định hợp lệ |

Không gắn F1 vào 102: ngày bán 02/05 nằm trước `valid_from` 03/05. Sự tồn tại của khách hiện tại không giải quyết việc thiếu lịch sử.

Tổng tạm là:

```text
NORTH đã phân giải = 150000
Chờ phân giải = 100000 + 200000 = 300000
Ẩn danh hợp lệ = 50000
Tổng = 500000
```

Nếu giao diện gộp mọi chưa phân loại thành một dòng, nó có thể hiển thị 350000, nhưng metadata và phép đo vẫn phải tách 300000 chờ xử lý với 50000 ẩn danh hợp lệ.

### 6.5. Sau dữ liệu dimension ngày 06/05

Sau 10:00, C2 được phân giải về CENTRAL, giảm phần chờ còn 100000. Sau 11:00, phiên bản C1 lịch sử đến, F1 được phân giải về SOUTH.

Kết quả cuối:

| Nhóm | Số tiền, VND |
|---|---:|
| SOUTH | 100000 |
| NORTH | 150000 |
| CENTRAL | 200000 |
| Ẩn danh hợp lệ | 50000 |
| Tổng | 500000 |

Tổng tiền không đổi trong quá trình phân giải; số theo khu vực thay đổi đúng từ chưa biết sang đã biết. F4 không cần tiếp tục retry như thể C4 sẽ đến, vì không có khách bắt buộc cần phân giải.

Báo cáo theo ngày bán vẫn là 100000 ngày 02/05, 350000 ngày 04/05 và 50000 ngày 05/05. Không chuyển F1 sang ngày nhận 05/05 để làm pipeline dễ chạy hơn.

## 7. SQL minh họa phân giải theo lịch sử

Các truy vấn dùng cấu trúc SQL phổ biến; người học tạo bảng theo schema bài và điều chỉnh cú pháp cho engine thực hành. `sale_staging` chứa fact đã kiểm tra, gồm `source_system`, `sale_line_id`, `customer_id`, `sale_date`, `amount_vnd`. `dim_customer_version` chỉ chứa các phiên bản đã khả dụng tại lần xử lý đang xét.

### 7.1. Đếm số ứng viên trước khi gán khóa

```sql
WITH candidates AS (
    SELECT
        f.source_system,
        f.sale_line_id,
        COUNT(d.customer_version_key) AS candidate_count,
        MIN(d.customer_version_key) AS candidate_key
    FROM sale_staging AS f
    LEFT JOIN dim_customer_version AS d
        ON d.source_system = f.source_system
       AND d.customer_id = f.customer_id
       AND f.sale_date >= d.valid_from
       AND (f.sale_date < d.valid_to OR d.valid_to IS NULL)
    GROUP BY f.source_system, f.sale_line_id
)
SELECT
    f.source_system,
    f.sale_line_id,
    f.customer_id,
    f.sale_date,
    f.amount_vnd,
    CASE
        WHEN f.customer_id IS NULL THEN NULL
        WHEN c.candidate_count = 1 THEN c.candidate_key
        ELSE NULL
    END AS resolved_customer_version_key,
    CASE
        WHEN f.customer_id IS NULL THEN 'ANONYMOUS_ALLOWED'
        WHEN c.candidate_count = 1 THEN 'RESOLVED'
        WHEN c.candidate_count = 0 THEN 'REFERENCE_PENDING'
        ELSE 'REFERENCE_CONFLICT'
    END AS resolution_status
FROM sale_staging AS f
JOIN candidates AS c
    ON c.source_system = f.source_system
   AND c.sale_line_id = f.sale_line_id;
```

`MIN` chỉ lấy khóa sau khi điều kiện `candidate_count = 1` xác nhận có một ứng viên; nó không dùng để chọn tùy ý giữa nhiều phiên bản.

Truy vấn giả định khóa thiếu được phép là khách ẩn danh theo hợp đồng của bộ bài. Trong nền tảng có nhiều loại giao dịch, cần dùng điều kiện cho phép ẩn danh riêng. Không thể áp quy tắc “customer_id NULL luôn hợp lệ” cho mọi nguồn.

`REFERENCE_PENDING` là trạng thái khái quát trong SQL. Triển khai vận hành nên phân biệt thiếu toàn bộ thành viên, thiếu khoảng lịch sử và các nguyên nhân quan trọng khác để giao việc đúng chủ sở hữu.

### 7.2. Khóa nullable nội bộ khác khóa special member công bố

Kết quả phân giải có thể giữ `NULL` nội bộ và trạng thái riêng. Một lớp phục vụ có thể chuyển những trạng thái được phép công bố tạm sang các key đặc biệt đã có trong dimension.

Không tự chuyển `REFERENCE_CONFLICT` thành cùng nhóm unknown rồi che mất lỗi. Không để inner join từ fact nullable làm fact chưa phân giải biến mất khỏi tổng nếu hợp đồng yêu cầu giữ tổng tạm.

Tài nguyên phục vụ cuối cần có phép kiểm tra khóa/quyền phù hợp với cách thiết kế. Không bắt buộc mọi hệ thống phải dùng số âm; kiểu key và quy ước special member có thể khác.

## 8. Thiết kế đường phân giải lại

### 8.1. Hàng chờ cần định danh và thời gian

Một cấu trúc tham khảo:

```text
pending_dimension_resolution
- source_system, fact_business_key
- dimension_name
- source_entity_key
- business_time_for_lookup
- reason_code
- first_pending_at
- last_attempt_at
- resolved_at nếu đã hoàn tất
- resolution_version hoặc metadata phù hợp
```

Có thể hiện thực bằng bảng riêng hoặc cột trạng thái cùng mô hình. Không giữ những mã/thuộc tính nhạy cảm ở đây ngoài phạm vi được phép; nếu cần đối chiếu, phải có quyền và vòng đời phù hợp.

### 8.2. Kích hoạt khi dimension thay đổi và khi đối soát

Khi một khách hoặc khoảng lịch sử được thêm/sửa, tìm những fact liên quan theo danh tính và khoảng hiệu lực. Không nhất thiết quét toàn bộ fact mỗi lần nếu có cách xác định phạm vi đáng tin cậy.

Ngoài kích hoạt theo thay đổi, một đợt đối soát định kỳ giúp phát hiện tác vụ bị bỏ sót, hàng chờ quá tuổi hoặc trạng thái đã phân giải nhưng đầu ra chưa cập nhật.

### 8.3. Cập nhật fact theo khóa ổn định

Phân giải lại nên cập nhật khóa chiều và metadata của cùng fact nghiệp vụ, không append một bản fact mới mà vẫn để bản unknown cũ được tính.

Nếu cần giữ nhiều phiên bản fact để kiểm toán, phải có mô hình phiên bản và cách chọn rõ. Không để hai hàng cùng đại diện một dòng bán hiện hành chỉ vì một hàng là “trước phân giải” và một hàng là “sau phân giải”.

Các lần chạy chồng cần được kiểm soát để không tạo nhiều inferred member hoặc ghi đè một kết quả mới bằng kết quả phân giải cũ.

### 8.4. Lan truyền tới đầu ra phụ thuộc

Khi F1 chuyển từ unknown sang SOUTH, bảng tổng theo khu vực của ngày 02/05 cần thay đổi. Bảng chỉ tổng theo ngày bán có thể giữ nguyên số tiền, nhưng vẫn cần đồng bộ phiên bản/trạng thái nếu hợp đồng có yêu cầu.

Không chỉ sửa dimension rồi mặc định mọi bảng vật chất hóa sẽ tự đúng. View và bảng vật chất hóa có hành vi cập nhật khác nhau; cần biết thành phần nào phải chạy lại.

## 9. Late fact và pipeline tăng dần

### 9.1. Tách mốc đọc mới với kỳ bị ảnh hưởng

```text
Đọc thay đổi theo vị trí nguồn hoặc thời điểm tiếp nhận
→ xác định fact/khóa bị ảnh hưởng
→ phân giải phiên bản dimension theo thời gian nghiệp vụ
→ xác định kỳ và nhóm đầu ra phải cập nhật
→ kiểm tra và công bố
```

Một fact bán cũ đến hôm nay có thể làm đổi tổng tháng trước. Một phiên bản chiều mới nhận hôm nay có thể làm đổi phân loại của fact đã có nhiều ngày.

### 9.2. Cửa sổ nhìn lại không phải bảo đảm đầy đủ

Pipeline có thể đọc lại bảy ngày gần nhất để bắt một phần dữ liệu muộn. Nếu có dữ liệu đến sau mười ngày, nó vẫn bị bỏ sót nếu không có đường đối soát/backfill khác.

Chọn cửa sổ theo phân phối độ trễ và yêu cầu, đồng thời có chính sách cho phần vượt giới hạn. Không chọn một con số rồi mặc định nguồn không bao giờ trễ hơn thế.

Với xử lý luồng, watermark và thời hạn lưu trạng thái cũng là chính sách xử lý theo engine/cấu hình, không tự chứng minh đã nhận đủ mọi fact. Phần đến ngoài giới hạn cần có cách theo dõi và xử lý phù hợp.

### 9.3. Kỳ đã chốt có chính sách riêng

Dữ liệu muộn có thể được ghi nhận như điều chỉnh, mở lại kỳ hoặc công bố bản sửa theo quy trình nghiệp vụ. Quy tắc phụ thuộc chỉ tiêu và tổ chức.

Kỹ sư dữ liệu không nên tự chuyển ngày nghiệp vụ sang kỳ hiện tại chỉ để tránh sửa phân vùng cũ. Cũng không tự cập nhật báo cáo đã chốt mà không có dấu vết nếu người dùng cần giải thích các phiên bản.

## 10. Đo chất lượng và tuổi của phần chờ

| Chỉ số | Ý nghĩa |
|---|---|
| Số fact và số tiền chưa phân giải | Quy mô ảnh hưởng trong đầu ra |
| Tỷ lệ phân giải trên tập cần dimension | Tiến độ xử lý tham chiếu, với mẫu số được định nghĩa |
| Tuổi hàng chờ p95/max và số quá hạn | Trường hợp bị bỏ quên hoặc nguồn không cung cấp |
| Phân bố lý do | Chờ thành viên, chờ lịch sử, khóa sai, xung đột |
| Tỷ lệ late fact theo mốc nguồn/nghiệp vụ | Hình dạng độ trễ và giới hạn cần hỗ trợ |
| Số đầu ra/kỳ bị điều chỉnh | Tác động lên báo cáo và người dùng |
| Kết quả đối soát khóa/tổng | Phát hiện mất hoặc nhân fact khi phân giải |

Trong bộ bài tại cuối 05/05:

- Ba fact có mã khách cần phân giải: F1, F2, F3.
- Một fact đã phân giải: F3; tỷ lệ là `1 / 3`, khoảng 33,33%.
- Hai fact đang chờ có tổng tiền 300000.
- F4 ẩn danh hợp lệ có tiền 50000, không thuộc mẫu số phân giải khách bắt buộc này.

Nếu một dashboard dùng mẫu số toàn bộ bốn fact, tỷ lệ gắn phiên bản là `1 / 4 = 25%`. Đó là chỉ số khác, cần tên khác. Không đổi mẫu số tùy ý giữa các lần báo cáo.

Sau khi dimension đủ ngày 06/05, tỷ lệ phân giải trên tập cần khách là 100%, nhưng tỷ lệ fact có khách được xác định trên mọi fact vẫn chỉ là `3 / 4 = 75%` do F4 hợp lệ là ẩn danh.

## 11. Kiểm tra quan trọng trước và sau phân giải

### 11.1. Bảo toàn fact và số tiền

Trong phạm vi không sửa/xóa dữ kiện bán, phân giải chiều không được làm đổi:

```text
Tập khóa fact hợp lệ
Số fact hiện hành
Tổng số tiền
Ngày nghiệp vụ của từng fact
```

Những nhóm theo thuộc tính chiều có thể đổi đúng như dự kiến. Bất biến này giúp phát hiện fact unknown bị giữ lại song song với fact đã gắn khóa hoặc bị mất do inner join.

### 11.2. Đúng thời điểm và không khớp nhiều

Kiểm tra mỗi fact đã RESOLVED khớp đúng một phiên bản phù hợp ngày nghiệp vụ. Phát hiện các khoảng chiều chồng lấn hoặc mốc không hợp lệ trước khi công bố.

Nếu dùng inferred member, kiểm tra số danh tính placeholder, tuổi và việc hoàn thiện. Một placeholder tồn tại nhiều tháng không nên biến mất khỏi phép đo chỉ vì có key thật về kiểu dữ liệu.

### 11.3. Không tái xuất hiện dữ liệu đã bị xử lý theo vòng đời

Backfill từ raw hoặc phân giải lại có thể vô tình đưa dữ liệu đã bị xóa theo chính sách trở lại fact/mart. Cần tôn trọng các quyết định xóa hoặc giới hạn sử dụng còn hiệu lực.

Lineage phải bao gồm vùng chờ, inferred member và các đầu ra vật chất hóa liên quan. Chỉ xóa trong dimension hiện tại không bảo đảm mọi bản sao hoặc bảng chờ đã được xử lý.

## 12. Triển khai với dbt, Spark và điều phối

### 12.1. dbt incremental cần theo dõi cả hai phía

Fact có thể cần cập nhật vì nguồn fact thay đổi hoặc dimension vừa đủ lịch sử. Một mô hình chỉ chọn fact có `received_at` mới sẽ bỏ qua trường hợp fact cũ đang chờ tham chiếu.

Có thể kết hợp tập fact mới, tập fact pending và phạm vi bị ảnh hưởng bởi dimension thay đổi, rồi phân giải/ghi theo khóa phù hợp. Chiến lược cụ thể phụ thuộc engine và khả năng của materialization; cần kiểm tra cả full refresh lẫn incremental.

Các kiểm tra relationship đơn giản nên được bổ sung bởi kiểm tra trạng thái, khoảng hiệu lực và tỷ lệ unknown. Một foreign key đến dòng special member không chứng minh quan hệ đã được phân giải đúng.

### 12.2. Spark range join cần bảo vệ cardinality

Spark có thể xử lý nối theo khóa và khoảng thời gian ở quy mô phù hợp. Cần kiểm tra số ứng viên, khóa lệch, kích thước dimension và chi phí shuffle.

Không dùng `dropDuplicates` tùy ý sau join để che khoảng lịch sử chồng lấn. Nếu chọn một dòng không theo quy tắc, đầu ra có thể không xác định và khó giải thích giữa các lần chạy.

Khi ghi lakehouse, dùng cơ chế bảng tương thích để cập nhật/merge/công bố. Không sửa tệp dữ liệu trực tiếp ngoài giao thức quản lý bảng.

### 12.3. Điều phối quản lý phụ thuộc nhưng không xóa được độ trễ nguồn

Có thể chạy dimension trước fact nếu nguồn đã sẵn sàng, nhưng thứ tự job không bảo đảm mọi dimension tương lai hay lịch sử muộn đã có.

Cần đường chờ/phân giải lại ngay cả khi lịch chạy bình thường là dimension trước, fact sau. Bộ điều phối nên biết kỳ dữ liệu, điều kiện kiểm tra và thời hạn xử lý; retry vô hạn không giải quyết khóa nguồn sai hoặc lịch sử chưa tồn tại.

### 12.4. DataOps giữ phiên bản và công bố điều chỉnh

Ghi code, schema, quy tắc phân giải, dữ liệu tham chiếu và phạm vi đầu ra trong bằng chứng lần chạy. Khi đổi chính sách unknown hoặc SCD, thử lại các ca dữ liệu muộn và đánh giá các kỳ bị ảnh hưởng.

Một báo cáo sửa sau dữ liệu muộn cần có phiên bản/thời điểm cập nhật phù hợp. Người dùng cần biết số tạm đã được phân loại lại, không chỉ thấy biểu đồ thay đổi mà không có giải thích.

## 13. Bộ tình huống nghiệm thu

| Ca độc lập | Kỳ vọng chính |
|---|---|
| Fact ngày cũ đến muộn | Ghi vào ngày nghiệp vụ đúng và cập nhật các tổng liên quan |
| Thành viên chưa có | Giữ fact theo chính sách, ghi lý do và phân giải khi đủ dữ liệu |
| Chỉ có phiên bản hiện tại | Không gắn fact quá khứ vào phiên bản ngoài hiệu lực |
| Hai khoảng chiều chồng lấn | Phát hiện xung đột, không chọn tùy ý |
| Khách ẩn danh hợp lệ | Không tạo hàng chờ vô hạn hoặc đếm là lỗi bắt buộc |
| Inferred member được hoàn thiện | Không tạo thêm danh tính, xử lý đúng lịch sử |
| Retry sau ghi một phần | Không nhân fact hoặc làm tăng tổng |
| Phân giải lại cùng dữ liệu | Kết quả ổn định theo hợp đồng |
| Backfill sau yêu cầu xóa | Không đưa dữ liệu bị loại theo chính sách trở lại |
| Bảng tổng hợp vật chất hóa | Số theo nhóm được cập nhật và khớp chi tiết sau công bố |

Dùng dữ liệu tổng hợp và danh tính kiểm thử. Mỗi ca cần trạng thái đầu vào, kỳ vọng và cách khởi tạo lại; không cộng các ca lỗi vào bộ chuẩn rồi tiếp tục so tổng 500000.

## 14. Bài tập tự kiểm tra

### Bài 1: Phân loại ba trường hợp

Một fact đến sau ba ngày nhưng dimension lịch sử đã đầy đủ. Fact khác đến đúng giờ, có mã khách nhưng chưa có thành viên. Fact thứ ba có khách hiện tại nhưng không có phiên bản phù hợp ngày nghiệp vụ.

Hãy gọi tên vấn đề và nêu điều cần giữ để giải quyết từng trường hợp. Vì sao cùng gán bản hiện tại cho tất cả không phải giải pháp?

### Bài 2: Tính báo cáo tạm

Dùng bộ bài tại cuối 05/05. Tổng đã phân giải, tổng chờ và tổng ẩn danh hợp lệ là bao nhiêu? Tỷ lệ phân giải trên những fact cần khách là bao nhiêu?

Một kiểm tra chỉ xem khóa fact có trỏ đến một dòng dimension, kể cả unknown chung, có thể che vấn đề gì?

### Bài 3: Dimension đến rồi cần sửa gì?

Lúc 10:00 ngày 06/05, C2 được nạp với phiên bản 201 có hiệu lực từ 01/05. Hãy mô tả fact, hàng chờ và các bảng tổng hợp theo khu vực/ngày cần cập nhật. Những đại lượng nào phải giữ nguyên?

### Bài 4: Chọn inferred member

Một mã khách nguồn được xác nhận danh tính nhưng chưa có tên/khu vực. Nhóm tạo placeholder riêng. Sau đó dữ liệu đến cho biết khách đã có hai khu vực trong hai khoảng thời gian.

Vì sao không chỉ điền khu vực hiện tại vào placeholder và giữ mọi fact trỏ nguyên như cũ? Cần biết những mốc và phạm vi nào để phân giải lại?

### Bài 5: Cửa sổ nhìn lại

Pipeline chỉ đọc lại bảy ngày nhận gần nhất, không có đối soát hoặc hàng chờ riêng. Một fact đã nhận hai tuần trước vẫn chờ phiên bản lịch sử dimension; phiên bản đó đến hôm nay.

Vì sao logic chỉ dựa vào fact mới sẽ bỏ sót? Đề xuất các tập dữ liệu hoặc tín hiệu bổ sung cần cho lần xử lý.

## 15. Gợi ý tự đối chiếu

**Bài 1:** Trường hợp đầu là late fact, cần giữ thời gian nghiệp vụ và chọn phiên bản chiều đúng lịch sử. Trường hợp hai là thành viên chiều đến muộn, cần khóa nguồn/phạm vi, trạng thái và cơ chế chờ hoặc inferred phù hợp. Trường hợp ba là thiếu phiên bản lịch sử, cần căn cứ hiệu lực và phân giải lại. Bản hiện tại có thể ngoài khoảng hiệu lực nên tạo sai phân loại quá khứ.

**Bài 2:** Đã phân giải 150000; chờ 300000; ẩn danh hợp lệ 50000; tổng 500000. Tỷ lệ trên ba fact cần khách là 1/3, khoảng 33,33%. Khóa ngoại đến unknown vẫn có thể hợp lệ về cấu trúc nhưng không chứng minh danh tính/phiên bản đã phân giải hoặc phân loại đầy đủ.

**Bài 3:** F2 được cập nhật key 201 và trạng thái RESOLVED, phần chờ tương ứng được kết thúc. CENTRAL tăng 200000, unknown chờ giảm 200000; các bảng vật chất hóa liên quan ngày bán 04/05 được cập nhật theo hợp đồng. Tổng toàn bộ, tập khóa, số fact, ngày và số tiền F2 không đổi. Không append thêm một F2 mới mà vẫn tính F2 unknown cũ.

**Bài 4:** Placeholder không tự biết lịch sử. Điền hiện tại cho mọi quá khứ có thể sai. Cần danh tính, thời điểm nghiệp vụ của fact, khoảng hiệu lực đã xác nhận của từng phiên bản, cách xử lý sửa hồi tố và phạm vi đầu ra phụ thuộc. Tạo/hoàn thiện phiên bản đúng rồi cập nhật các fact cần thiết, giữ dấu vết theo yêu cầu.

**Bài 5:** Thời điểm nhận fact đã cũ nên không thuộc tập đọc, dù dimension mới đã giải quyết điều kiện của nó. Cần tập pending, thay đổi dimension và khoảng hiệu lực ảnh hưởng, hoặc cơ chế đối soát đủ để tìm lại fact liên quan. Cửa sổ nhìn lại có thể hỗ trợ một phần dữ liệu muộn nhưng không thay đường phân giải lại và backfill.

## 16. Ghi nhớ

Fact đến muộn cần được đặt vào đúng thời gian nghiệp vụ; dimension đến muộn cần giữ danh tính và trạng thái đủ để phân giải lại. Có thành viên hiện tại không đồng nghĩa có phiên bản lịch sử đúng.

Hãy tách chưa biết hợp lệ, không áp dụng, chờ tham chiếu và lỗi; chọn giữ chờ, unknown hoặc inferred theo hợp đồng đầu ra. Bảo toàn fact/tổng tiền, cập nhật đúng các nhóm và kỳ bị ảnh hưởng, rồi công bố có kiểm tra. Những nguyên tắc đó giúp warehouse, lakehouse, dbt, Spark và DataOps xử lý dữ liệu muộn mà vẫn giải thích được số liệu.