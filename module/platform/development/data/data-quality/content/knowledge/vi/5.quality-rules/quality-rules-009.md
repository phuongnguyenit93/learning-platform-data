# Phát hiện quy tắc trùng lặp, mâu thuẫn và không còn phù hợp

Trong hệ thống **DATA_QUALITY**, quy tắc chất lượng dữ liệu (*data quality rule*) thường tăng dần theo số nguồn, phòng ban, phiên bản phần mềm và thay đổi nghiệp vụ. Một quy tắc có thể được tạo nhiều lần dưới những tên khác nhau; hai quy tắc có thể yêu cầu những điều **không thể cùng đúng**; hoặc một quy tắc cũ tiếp tục gây lỗi dù chính sách đã thay đổi.

Ví dụ: với cùng các đơn hàng đã thanh toán bằng VND, quy tắc A yêu cầu **amount_vnd >= 0**, quy tắc B viết **0 <= amount_vnd**, còn quy tắc C lại yêu cầu **amount_vnd < 0**. A và B có cùng ý nghĩa trên giá trị số đã xác định; C mâu thuẫn với chúng nếu tất cả cùng là điều kiện bắt buộc để một dòng được chấp nhận. Trước khi gỡ bỏ hoặc sửa quy tắc, cần xác minh **phạm vi áp dụng, thời gian hiệu lực, mục đích và người sở hữu**.

Bài thuộc chương **Quy tắc chất lượng** hướng dẫn nhận diện ba vấn đề: **trùng lặp (duplicate/redundant rules)**, **mâu thuẫn (conflicting rules)** và **không còn phù hợp (obsolete/stale rules)**. Người học sử dụng hồ sơ quy tắc, đối chiếu logic, SQL và Java để phát hiện ứng viên cần rà soát, xác nhận tác động lên các chỉ số **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, rồi quản lý thay đổi có thể truy vết.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **quy tắc trùng nội dung**, **trùng về ngữ nghĩa**, **bị bao hàm**, **mâu thuẫn** và **hết phù hợp với nghiệp vụ**.
2. So sánh quy tắc bằng **đối tượng, trường, tập bản ghi áp dụng, thời gian hiệu lực, kết quả kỳ vọng và mức cưỡng chế** trước khi kết luận.
3. Phát hiện ứng viên trùng/mâu thuẫn bằng truy vấn PostgreSQL và mã Java 17 với trường hợp biên được nêu rõ.
4. Nhận diện quy tắc cũ bằng **bằng chứng chính sách, phiên bản và thời điểm hiệu lực**, không dựa duy nhất vào việc ít có bản ghi FAIL.
5. Thiết kế quy trình rà soát, thay thế, đo tác động, lưu kết quả quá khứ và triển khai an toàn vào pipeline.

## 2. Định nghĩa: ba vấn đề khác nhau

| Loại vấn đề | Dấu hiệu | Kết luận cần thận trọng | Hướng xử lý |
|---|---|---|---|
| **Trùng lặp** (*duplicate*) | Hai rule kiểm tra cùng điều kiện trên cùng tập và mốc hiệu lực | Có thể là trùng chính xác, tương đương logic, hoặc chỉ trùng một phần phạm vi | Chọn rule chuẩn, xem phụ thuộc rồi hợp nhất/loại rule dư |
| **Bao hàm/dư thừa** (*subsumption/redundancy*) | Đạt rule chặt hơn thì luôn đạt rule yếu hơn trên cùng dữ liệu | Không đồng nghĩa hai rule tương đương; rule yếu có thể còn dùng để phân loại mức độ | Rà soát mục tiêu và giữ lại các ngưỡng cần thiết |
| **Mâu thuẫn** (*conflict*) | Không tồn tại giá trị nào đồng thời thỏa các điều kiện bắt buộc trong miền đã định | Chỉ là mâu thuẫn thực sự khi các điều kiện **cùng áp dụng**, cùng kiểu diễn giải, cùng thời điểm | Xác định chủ sở hữu, chính sách đúng và phiên bản ưu tiên |
| **Không còn phù hợp** (*obsolete/stale*) | Rule dựa trên giả định/quy trình đã bị thay thế, nguồn tham chiếu cũ, schema cũ | Ít lỗi hoặc hết ngày hiệu lực chưa đủ chứng minh rule vô dụng | Xác thực bằng chứng, chuyển trạng thái có kiểm soát, giữ lịch sử |

**Phải phân biệt trùng quy tắc với trùng dữ liệu.** Hai bản ghi cùng order_id là dấu hiệu liên quan **tính duy nhất của dữ liệu**; hai định nghĩa cùng kiểm tra order_id duy nhất là dấu hiệu **trùng quy tắc**. Cả hai đều cần theo dõi nhưng không dùng chung mẫu số hoặc cơ chế xử lý.

## 3. Vì sao các quy tắc thường chồng chéo?

Một hệ thống lớn thường có các nhóm tự quản lý quy tắc:

- Data ingestion kiểm tra cấu trúc payload, dạng số và NULL.
- Kho dữ liệu kiểm tra tính toàn vẹn của bảng và quan hệ khóa.
- Đội tài chính kiểm tra giá trị tiền, đối soát và chính xác với chứng từ.
- Đội vận hành kiểm tra dữ liệu đến muộn, số lượng sự kiện và SLA.
- Nền tảng giám sát tính lại các chỉ số lỗi và phát hiện bất thường.

Nếu thiếu **catalog có phiên bản**, cùng điều kiện có thể được triển khai tại nhiều nơi với tên, cú pháp hoặc tập dữ liệu hơi khác nhau. Ngược lại, một nhóm thay đổi quy tắc nhưng nhóm khác không cập nhật, tạo ra mâu thuẫn.

**Ví dụ:** nhà cung cấp chuyển phương thức nhận hàng từ giao tận nhà sang nhận tại quầy. Quy tắc “mọi đơn phải có địa chỉ giao” tiếp tục báo lỗi trên đơn nhận tại quầy, mặc dù trường đó không còn bắt buộc trong ngữ cảnh này. Đây là ứng viên **không còn phù hợp hoặc áp sai tập bản ghi**, chưa chắc dữ liệu đầu vào bị thiếu.

## 4. Muốn so sánh, phải mô tả đầy đủ mỗi quy tắc

Đừng chỉ lưu một đoạn SQL như “amount_vnd >= 0”. Cần một **rule contract** có thể so sánh:

| Thuộc tính | Ví dụ | Vì sao cần? |
|---|---|---|
| **rule_id / rule_version** | AMOUNT_NON_NEGATIVE / v3 | Định danh bất biến và lịch sử thay đổi |
| **rule_name / description** | Số tiền đơn PAID không âm | Hiểu mục đích nghiệp vụ |
| **entity / grain** | orders / một dòng đơn | Không so nhầm dòng sự kiện với đối tượng đơn |
| **field / type / unit** | amount_vnd / numeric / VND | Tránh so sánh giá trị khác kiểu hoặc đơn vị |
| **population / predicate** | status = PAID, country = VN | Xác định đúng tập áp dụng |
| **check expression / normalized predicate** | amount_vnd >= 0 | So sánh logic thay vì chỉ chuỗi văn bản |
| **null policy** | NULL = UNKNOWN; completeness đo riêng | Tránh coi SQL NULL như boolean FALSE |
| **valid_from / valid_to** | [01/12, chưa kết thúc) | Xác định khi nào rule có hiệu lực |
| **severity / enforcement** | BLOCK / WARN / MONITOR | Xác định rule có là điều kiện bắt buộc không |
| **owner / evidence / reference** | Finance / policy FIN-2026-04 | Biết ai xác nhận tính đúng của quy tắc |
| **lifecycle / replacement_id** | ACTIVE / thay bằng AMOUNT_V4 | Kiểm soát thay thế và lưu lịch sử |
| **metric_id / downstream consumers** | dq.amount_validity.v3 | Tránh xóa rule làm hỏng báo cáo/alert |

Nên lưu thêm **source schema version**, nguồn dữ liệu đối chiếu, timezone/cửa sổ đo, thời điểm tạo/cập nhật và lý do thay đổi. Khi cùng một quy tắc xuất hiện ở lớp producer và ở lớp warehouse như **hai tuyến phòng vệ có chủ đích**, có thể giữ cả hai nhưng định danh rõ vai trò. “Giống biểu thức” không tự động có nghĩa nên xóa một bản.

### 4.1. Phạm vi áp dụng là điều kiện bắt buộc khi so sánh

Giả sử:

- A: amount_vnd >= 0 **với đơn PAID tại Việt Nam**.
- B: amount_vnd < 0 **với đơn PENDING tại Việt Nam**.
- C: amount_usd >= 0 **với đơn PAID ở Mỹ**.

A và B **không mâu thuẫn ở cấp bản ghi** nếu PAID và PENDING là trạng thái loại trừ nhau tại cùng snapshot. A và C cũng không phải cùng kiểm tra vì **đơn vị, trường và quần thể** khác nhau.

Cần đối chiếu tối thiểu: **entity/grain, nhóm bản ghi, trường/đơn vị, thời gian hiệu lực, NULL policy và mức cưỡng chế**. Nếu hai tập chỉ **giao nhau một phần**, có thể chỉ có mâu thuẫn hoặc trùng lặp **trong vùng giao nhau**.

## 5. Phát hiện trùng lặp: từ giống chữ đến giống nghĩa

### 5.1. Trùng định nghĩa hoàn toàn

Hai rule dùng cùng biểu thức chuẩn hóa, cùng phạm vi, cùng khoảng hiệu lực và cùng cách chấm:

- R01: amount_vnd >= 0.
- R02: amount_vnd >= 0.

Nếu cả hai chạy trên đúng một tập và cùng được cưỡng chế, đó là **ứng viên trùng hoàn toàn**. Vẫn cần xem có khác **owner, thời điểm triển khai, trách nhiệm và nơi tiêu thụ kết quả** không trước khi hợp nhất.

### 5.2. Trùng về ngữ nghĩa nhưng khác cú pháp

Ví dụ, trên các giá trị số không NULL:

- amount_vnd >= 0.
- 0 <= amount_vnd.
- NOT (amount_vnd < 0).

Ba điều kiện có cùng kết quả PASS/FAIL trên số hữu hạn và cùng miền so sánh. Tuy nhiên, khi NULL hoặc NaN có thể xuất hiện, hoặc hệ thống biểu diễn giá trị thiếu khác nhau, phải xác nhận cách xử lý **UNKNOWN** và semantics của engine. Không nên dựa vào **so sánh chuỗi SQL** để tuyên bố tương đương.

Một chiến lược là **chuẩn hóa có cấu trúc**: chuyển phép so sánh sang dạng (field, operator, constant), sắp thứ tự điều kiện AND khi phép biến đổi hợp lệ, và lưu kiểu dữ liệu, NULL policy cùng phiên bản quy tắc. Chuẩn hóa là **công cụ tạo ứng viên**, không phải chứng minh mọi công thức đều tương đương.

### 5.3. Trùng trong một phần phạm vi hoặc thời gian

- R01: amount_vnd >= 0 cho đơn PAID từ 01/12.
- R06: amount_vnd >= 0 cho đơn PAID từ 05/12 đến trước 20/12.

Hai rule trùng phép kiểm tra **trong khoảng [05/12, 20/12)**, nhưng R01 áp dụng rộng hơn về thời gian. Nếu cùng được áp dụng khi chạy dữ liệu ngày 10/12, hệ thống có thể ghi hai lỗi/alert cho cùng một bản ghi. Đây là **trùng một phần**, cần kiểm tra điều kiện áp dụng và mục đích.

### 5.4. Bao hàm: chặt hơn không có nghĩa tương đương

Trên các giá trị số, **amount_vnd > 0** suy ra **amount_vnd >= 0**, nhưng chiều ngược lại sai vì **0** đạt điều kiện thứ hai mà không đạt điều kiện thứ nhất.

Nếu cả hai là điều kiện **BLOCK** trên đúng một quần thể, kiểm tra >= 0 không làm thay đổi tập bản ghi được chấp nhận khi đã cưỡng chế > 0. Nhưng rule >= 0 vẫn có thể hữu ích để phân biệt **âm** và **bằng 0** trong điều tra, hoặc để tương thích với hợp đồng cũ. Nên gắn nhãn **IMPLICATION_REVIEW**, không tự động xóa.

## 6. Phát hiện mâu thuẫn: kiểm tra tính thỏa mãn

Hai quy tắc **mâu thuẫn về điều kiện chấp nhận** nếu trên **cùng dữ liệu đủ điều kiện** không có giá trị nào làm cả hai điều kiện bắt buộc cùng PASS.

Ví dụ:

\[
x \ge 0 \quad\land\quad x < 0
\]

Không có số thực hữu hạn nào thỏa hai bất đẳng thức này. Nếu cả hai là quy tắc **BLOCK** với cùng phạm vi và thời gian hiệu lực, pipeline không thể chấp nhận bất kỳ bản ghi nào có x hợp lệ.

| Cặp quy tắc cùng phạm vi | Kết luận | Ghi chú |
|---|---|---|
| x >= 0 và x < 0 | **Mâu thuẫn** | Không có số nào đồng thời thỏa |
| x > 0 và x <= 0 | **Mâu thuẫn** | Không có số nào đồng thời thỏa |
| x >= 0 và x <= 0 | **Không mâu thuẫn** | x = 0 thỏa cả hai |
| x > 0 và x >= 0 | **Bao hàm** | Rule > 0 chặt hơn |
| status = PAID và status = FAILED | **Mâu thuẫn nếu** cùng bản ghi, cùng snapshot và cả hai bắt buộc | Nếu hai mốc trạng thái khác nhau thì có thể hợp lý |
| event_at <= cutoff và ingested_at > cutoff | **Không thể kết luận từ biểu thức** | Hai biến khác nhau; sự kiện đến muộn có thể thỏa cả hai |

**Trạng thái UNKNOWN không phải lối thoát mâu thuẫn:** nếu dữ liệu chưa đủ điều kiện chấm, cần quản lý riêng lỗi thiếu/không xác minh. Không coi bản ghi NULL là PASS của hai điều kiện trái nhau chỉ vì SQL dùng logic ba giá trị.

Khi biểu thức phức tạp, quy tắc có ngoại lệ, OR lồng nhau, lookup bảng tham chiếu hay hàm do người dùng viết, so sánh theo mẫu cú pháp là **chưa đủ**. Có thể cần kiểm tra bằng tập dữ liệu phản ví dụ, suy luận logic/SMT, hoặc người sở hữu nghiệp vụ xác nhận. Công cụ tự động nên trả **“ứng viên mâu thuẫn”** với bằng chứng và mức tin cậy, không tuyên bố đã chứng minh cho mọi dạng rule.

### 6.1. Khác hành động không nhất thiết là mâu thuẫn

Rule A có thể cảnh báo (**WARN**) khi tỷ lệ thiếu > 0,5% và rule B chỉ chặn (**BLOCK**) khi > 2%. Hai điều kiện phục vụ **mức nghiêm trọng khác nhau**: 1% kích hoạt WARN, 3% kích hoạt cả hai. Đây không phải mâu thuẫn.

Ngược lại, nếu một policy yêu cầu “luôn chấp nhận” và policy khác “luôn từ chối” cùng một giao dịch trong cùng hoàn cảnh, cần rà soát **logic hành động/ưu tiên**, ngay cả khi biểu thức điều kiện giống nhau. Vì vậy catalog phải lưu cả **predicate** và **decision/action semantics**.

## 7. Phát hiện quy tắc không còn phù hợp: cần bằng chứng

Một rule có thể **không còn phù hợp với hiện tại** khi nghiệp vụ, schema, nguồn tham chiếu, phương thức nhập hoặc mục tiêu SLA đã đổi. Nhưng ba hiện tượng dưới đây khác nhau:

- **Rule hết khoảng hiệu lực:** không áp dụng cho sự kiện mới sau valid_to; vẫn có thể phải áp dụng đúng quy tắc cũ khi **backfill dữ liệu lịch sử**.
- **Rule không còn được thực thi:** có thể do pipeline bỏ quên hoặc lỗi triển khai; chưa chứng minh nghiệp vụ không cần.
- **Rule không còn có giá trị nghiệp vụ:** chủ dữ liệu đã xác nhận nó được thay thế, không còn đối tượng áp dụng hoặc không còn đo đúng yêu cầu.

Ví dụ có bằng chứng:

**Trước 05/12/2026:** đơn PAID gửi thông báo qua SMS và bắt buộc có số điện thoại. **Từ 05/12/2026:** nhóm nghiệp vụ chuyển sang thông báo qua email; sau khi chính sách mới được xác nhận, số điện thoại **không còn bắt buộc cho đơn mới**, thay bằng email. Rule cũ cần kết thúc hiệu lực cho dữ liệu mới, đồng thời giữ khả năng kiểm tra đúng dữ liệu phát sinh **trước ngày chuyển đổi**.

Dấu hiệu nên đưa vào **hàng chờ rà soát**, không tự kết luận stale:

| Tín hiệu | Giả thuyết cần kiểm chứng |
|---|---|
| Không có bản ghi thuộc tập áp dụng suốt nhiều kỳ | Nguồn ngừng phát, filter sai, schema đổi hay nghiệp vụ thật sự dừng? |
| Rule có kết quả PASS 100% trong thời gian dài | Dữ liệu tốt, rule đã được producer bảo đảm hay rule không còn tác dụng? |
| Trường mục tiêu bị đổi tên/xóa ở schema mới | Có mapping/version migration chưa cập nhật? |
| Nguồn tham chiếu không cập nhật từ lâu | Nguồn ngừng vận hành hay dữ liệu vốn ít thay đổi? |
| Rule trỏ đến policy hết hiệu lực | Đã có policy thay thế chính thức và ngày áp dụng chưa? |
| Tỷ lệ UNKNOWN/SKIPPED tăng đột ngột | Đứt kết nối, thiếu nguồn đối chiếu hay điều kiện không còn áp dụng? |

**Không tự ngừng rule chỉ vì không còn tạo lỗi.** Rule kiểm tra số tiền không âm có thể rất quan trọng ngay cả khi nhiều năm không có bản ghi âm.

## 8. Ví dụ một catalog và các cặp cần rà soát

Giả sử quy tắc kiểm tra **amount_vnd** trên tập đơn **PAID tại Việt Nam**. Các khoảng thời gian được hiểu theo dạng **[valid_from, valid_to)**; để trống valid_to nghĩa là chưa có mốc kết thúc.

| Rule | Tập áp dụng | Điều kiện | Thời gian hiệu lực | Trạng thái | Nhận xét |
|---|---|---|---|---|---|
| **Q01** | PAID:VN | amount_vnd >= 0 | Từ 01/12/2026 | ACTIVE | Quy tắc nền |
| **Q02** | PAID:VN | amount_vnd >= 0 | Từ 01/12/2026 | ACTIVE | Ứng viên trùng Q01 |
| **Q03** | PAID:VN | amount_vnd < 0 | Từ 01/12/2026 | ACTIVE | Mâu thuẫn Q01/Q02 nếu cùng BLOCK |
| **Q04** | PENDING:VN | amount_vnd >= 0 | Từ 01/12/2026 | ACTIVE | Khác tập áp dụng |
| **Q05** | PAID:VN | amount_vnd > 0 | Từ 01/12/2026 | ACTIVE | Chặt hơn Q01; cần xem chính sách với giá trị 0 |
| **Q06** | PAID:VN | amount_vnd >= 0 | 05/12 → trước 20/12/2026 | ACTIVE | Trùng Q01 trong một phần thời gian |
| **Q07** | PAID:VN | customer_phone bắt buộc | Đến trước 05/12/2026 | RETIRED | Đã có biên bản chuyển sang email; vẫn phục vụ lịch sử |

Các ví dụ quan trọng:

- **Q01 và Q02:** trùng toàn bộ điều kiện/phạm vi/thời gian.
- **Q01 và Q03:** điều kiện không thể đồng thời thỏa; cần xác minh cả hai có cùng mức **BLOCK** không.
- **Q01 và Q04:** cùng kiểm tra tiền không âm nhưng khác nhóm đơn; không đánh dấu trùng chỉ vì biểu thức giống nhau.
- **Q01 và Q05:** quan hệ bao hàm, chưa chứng minh có thể bỏ Q01.
- **Q01 và Q06:** trùng trong khoảng thời gian giao nhau.
- **Q07:** đã ngừng hiệu lực theo chính sách hiện tại; khi backfill đơn cũ vẫn cần phiên bản lịch sử để đánh giá đúng.

Một quy tắc có thể xuất hiện trong **nhiều cặp ứng viên**. Không cộng số cặp xung đột để báo “số rule lỗi”: cần phân biệt **cặp phát hiện**, **rule bị ảnh hưởng** và **đơn vị nghiệp vụ thực sự chịu tác động**.

## 9. Thực hành PostgreSQL: tìm cặp trùng và mâu thuẫn cơ bản

Đoạn SQL PostgreSQL sau tự tạo Q01–Q07 và tìm cặp ứng viên trong **ngày đánh giá 10/12/2026**. Để minh họa có thể đối chiếu tự động, các rule số đã được chuẩn hóa thành **trường, toán tử và ngưỡng**; phép chuẩn hóa từ biểu thức SQL thực tế là một bước riêng phải được kiểm chứng.

~~~sql
WITH rules (
    rule_id, entity_name, cohort, field_name, op, boundary,
    valid_from, valid_to, lifecycle_status
) AS (
    VALUES
        ('Q01', 'orders', 'PAID:VN', 'amount_vnd', '>=', 0::numeric,
         DATE '2026-12-01', NULL::date, 'ACTIVE'),
        ('Q02', 'orders', 'PAID:VN', 'amount_vnd', '>=', 0::numeric,
         DATE '2026-12-01', NULL::date, 'ACTIVE'),
        ('Q03', 'orders', 'PAID:VN', 'amount_vnd', '<', 0::numeric,
         DATE '2026-12-01', NULL::date, 'ACTIVE'),
        ('Q04', 'orders', 'PENDING:VN', 'amount_vnd', '>=', 0::numeric,
         DATE '2026-12-01', NULL::date, 'ACTIVE'),
        ('Q05', 'orders', 'PAID:VN', 'amount_vnd', '>', 0::numeric,
         DATE '2026-12-01', NULL::date, 'ACTIVE'),
        ('Q06', 'orders', 'PAID:VN', 'amount_vnd', '>=', 0::numeric,
         DATE '2026-12-05', DATE '2026-12-20', 'ACTIVE'),
        ('Q07', 'orders', 'PAID:VN', 'customer_phone', 'IS_NOT_NULL',
         NULL::numeric, DATE '2026-01-01',
         DATE '2026-12-05', 'RETIRED')
),
applicable AS (
    SELECT *
    FROM rules
    WHERE lifecycle_status = 'ACTIVE'
      AND daterange(valid_from, valid_to, '[)')
          @> DATE '2026-12-10'
),
pairs AS (
    SELECT
        a.rule_id AS rule_a,
        b.rule_id AS rule_b,
        a.op AS op_a,
        b.op AS op_b,
        a.boundary AS value_a,
        b.boundary AS value_b,
        a.valid_from AS from_a,
        b.valid_from AS from_b,
        a.valid_to AS to_a,
        b.valid_to AS to_b
    FROM applicable AS a
    JOIN applicable AS b
      ON a.rule_id < b.rule_id
     AND a.entity_name = b.entity_name
     AND a.cohort = b.cohort
     AND a.field_name = b.field_name
     AND a.boundary IS NOT DISTINCT FROM b.boundary
     AND daterange(a.valid_from, a.valid_to, '[)')
         && daterange(b.valid_from, b.valid_to, '[)')
),
classified AS (
    SELECT
        rule_a, rule_b,
        CASE
            WHEN op_a = op_b
             AND from_a = from_b
             AND to_a IS NOT DISTINCT FROM to_b
                THEN 'EXACT_DUPLICATE'
            WHEN op_a = op_b
                THEN 'OVERLAP_DUPLICATE'
            WHEN (
                op_a IN ('>', '>=')
                AND op_b IN ('<', '<=')
                AND (op_a = '>' OR op_b = '<')
            ) OR (
                op_b IN ('>', '>=')
                AND op_a IN ('<', '<=')
                AND (op_b = '>' OR op_a = '<')
            )
                THEN 'CONTRADICTION_CANDIDATE'
            WHEN (op_a = '>' AND op_b = '>=')
              OR (op_a = '>=' AND op_b = '>')
              OR (op_a = '<' AND op_b = '<=')
              OR (op_a = '<=' AND op_b = '<')
                THEN 'IMPLICATION_REVIEW'
            ELSE 'NONE'
        END AS finding
    FROM pairs
)
SELECT rule_a, rule_b, finding
FROM classified
WHERE finding <> 'NONE'
ORDER BY finding, rule_a, rule_b;
~~~

Khi áp dụng catalog mẫu, số **cặp ứng viên** sẽ gồm:

| Loại phát hiện | Số cặp | Ví dụ |
|---|---:|---|
| EXACT_DUPLICATE | **1** | Q01–Q02 |
| OVERLAP_DUPLICATE | **2** | Q01–Q06, Q02–Q06 |
| CONTRADICTION_CANDIDATE | **4** | Q01–Q03, Q02–Q03, Q03–Q05, Q03–Q06 |
| IMPLICATION_REVIEW | **3** | Q01–Q05, Q02–Q05, Q05–Q06 |

**Q04 không xuất hiện** vì phạm vi PENDING:VN khác PAID:VN. **Q07 không xuất hiện** vì đã RETIRED và không áp dụng ngày 10/12/2026. Các cặp chỉ là **ứng viên theo hình thức số học**; muốn quyết định thật sự có xung đột chặn dữ liệu, cần xác nhận rule đều là **điều kiện cưỡng chế**, cùng NULL policy và các ngoại lệ có hiệu lực.

### 9.1. Giới hạn của bộ dò SQL mẫu

Truy vấn trên chỉ kiểm tra điều kiện **so sánh với cùng một hằng số** trong catalog đã chuẩn hóa. Nó không:

- Chứng minh tương đương giữa hai biểu thức SQL tùy ý, các nhánh OR, hàm UDF hoặc phép đối chiếu với bảng tham chiếu.
- Xác định hai cohort khác tên có giao nhau hay không; **PAID:VN** chỉ là mã phạm vi đã được quản trị chuẩn.
- Xử lý điều kiện có **ngưỡng khác nhau** (ví dụ x > 10 và x < 5), dữ liệu không phải số, NULL semantics hoặc ngoại lệ.
- Thay thế đánh giá mức độ nghiêm trọng và quyết định giữ/xóa rule.

Vì vậy, output nên được đưa vào **hàng chờ review** với người sở hữu và bằng chứng liên quan; không dùng truy vấn để xóa rule tự động.

## 10. Thực hành Java 17: mô hình hóa và kiểm tra các cặp đơn giản

Ví dụ Java dưới đây dùng kiểu dữ liệu rõ ràng, kiểm tra **giao nhau của khoảng [from, to)** và phân loại một số dạng số học. Cùng một phương pháp phát hiện được dùng trong quy trình rà soát catalog; không cố diễn giải mọi biểu thức SQL bằng regex.

~~~java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Objects;

public final class RuleCatalogReview {
    enum Op { GE, GT, LE, LT }
    enum Finding {
        NONE, EXACT_DUPLICATE, OVERLAP_DUPLICATE,
        CONTRADICTION_CANDIDATE, IMPLICATION_REVIEW
    }

    record Rule(
        String id, String entity, String cohort, String field,
        Op op, BigDecimal bound,
        LocalDate from, LocalDate to, boolean active
    ) {}

    // null ở to nghĩa là không có ngày kết thúc.
    static boolean overlaps(Rule a, Rule b) {
        return (a.to() == null || b.from().isBefore(a.to()))
            && (b.to() == null || a.from().isBefore(b.to()));
    }

    static boolean lower(Op op) {
        return op == Op.GE || op == Op.GT;
    }

    static boolean upper(Op op) {
        return op == Op.LE || op == Op.LT;
    }

    static Finding review(Rule a, Rule b) {
        if (!a.active() || !b.active()
                || !Objects.equals(a.entity(), b.entity())
                || !Objects.equals(a.cohort(), b.cohort())
                || !Objects.equals(a.field(), b.field())
                || !overlaps(a, b)
                || a.bound().compareTo(b.bound()) != 0) {
            return Finding.NONE;
        }

        if (a.op() == b.op()) {
            boolean samePeriod =
                a.from().equals(b.from())
                && Objects.equals(a.to(), b.to());
            return samePeriod
                ? Finding.EXACT_DUPLICATE
                : Finding.OVERLAP_DUPLICATE;
        }

        boolean noSharedNumericValue =
            (lower(a.op()) && upper(b.op())
                && (a.op() == Op.GT || b.op() == Op.LT))
            || (lower(b.op()) && upper(a.op())
                && (b.op() == Op.GT || a.op() == Op.LT));

        if (noSharedNumericValue) {
            return Finding.CONTRADICTION_CANDIDATE;
        }

        boolean implication =
            (a.op() == Op.GE && b.op() == Op.GT)
            || (a.op() == Op.GT && b.op() == Op.GE)
            || (a.op() == Op.LE && b.op() == Op.LT)
            || (a.op() == Op.LT && b.op() == Op.LE);

        return implication
            ? Finding.IMPLICATION_REVIEW
            : Finding.NONE;
    }

    static Rule create(
        String id, String cohort, Op op,
        String from, String to
    ) {
        return new Rule(
            id, "orders", cohort, "amount_vnd",
            op, BigDecimal.ZERO,
            LocalDate.parse(from),
            to == null ? null : LocalDate.parse(to), true
        );
    }

    public static void main(String[] args) {
        Rule q01 = create(
            "Q01", "PAID:VN", Op.GE, "2026-12-01", null);
        Rule q02 = create(
            "Q02", "PAID:VN", Op.GE, "2026-12-01", null);
        Rule q03 = create(
            "Q03", "PAID:VN", Op.LT, "2026-12-01", null);
        Rule q04 = create(
            "Q04", "PENDING:VN", Op.GE, "2026-12-01", null);
        Rule q05 = create(
            "Q05", "PAID:VN", Op.GT, "2026-12-01", null);
        Rule q06 = create(
            "Q06", "PAID:VN", Op.GE, "2026-12-05", "2026-12-20");

        List<Rule> samples = List.of(
            q01, q02, q03, q04, q05, q06);

        for (int i = 0; i < samples.size(); i++) {
            for (int j = i + 1; j < samples.size(); j++) {
                Rule a = samples.get(i);
                Rule b = samples.get(j);
                Finding finding = review(a, b);
                if (finding != Finding.NONE) {
                    System.out.println(
                        a.id() + " / " + b.id() + ": " + finding);
                }
            }
        }
    }
}
~~~

Một phần kết quả:

~~~text
Q01 / Q02: EXACT_DUPLICATE
Q01 / Q03: CONTRADICTION_CANDIDATE
Q01 / Q05: IMPLICATION_REVIEW
Q01 / Q06: OVERLAP_DUPLICATE
~~~

Mã Java minh họa **phân loại rule theo cấu trúc**, không đánh giá dữ liệu của một đơn hàng cụ thể. Với catalog thật, nên:

1. Lọc theo **thời điểm đánh giá** và trạng thái rule trước khi so sánh.
2. Xác thực **from < to** khi có to, cùng đơn vị, kiểu dữ liệu và chính sách NULL.
3. Mở rộng phép phân tích cho ngưỡng khác nhau, tập giá trị, cây biểu thức và tập áp dụng giao nhau.
4. Ghi **finding_id, rule_a_version, rule_b_version, detector_version, evidence** và trạng thái review.

Nếu catalog có hàng chục nghìn rule, tránh so sánh tất cả cặp O(n²) không điều kiện. Trước tiên tạo nhóm **entity/field/cohort/type**, dùng chỉ mục theo thời gian và chỉ so sánh trong nhóm có khả năng liên quan.

## 11. Phát hiện rule đã hết phạm vi nhưng chưa được nghỉ hưu

Một truy vấn có thể tìm **ứng viên cần xem xét** khi rule vẫn đánh dấu ACTIVE dù ngày hiệu lực đã kết thúc:

~~~sql
WITH catalog (
    rule_id, lifecycle_status, valid_to,
    replacement_id, retirement_approved
) AS (
    VALUES
        ('Q07', 'RETIRED', DATE '2026-12-05',
         'Q08', TRUE),
        ('Q08', 'ACTIVE', NULL::date,
         NULL::text, FALSE),
        ('Q09', 'ACTIVE', DATE '2026-11-30',
         NULL::text, FALSE)
)
SELECT
    rule_id,
    CASE
        WHEN lifecycle_status = 'RETIRED'
             AND retirement_approved THEN 'RETIRED_CONFIRMED'
        WHEN lifecycle_status = 'ACTIVE'
             AND valid_to <= DATE '2026-12-10'
            THEN 'REVIEW_EXPIRED_SCOPE'
        ELSE 'NO_FINDING'
    END AS review_state
FROM catalog
ORDER BY rule_id;
~~~

Kết quả: **Q07 = RETIRED_CONFIRMED**, **Q08 = NO_FINDING**, **Q09 = REVIEW_EXPIRED_SCOPE**. Q09 **chưa thể tự động kết luận là quy tắc lỗi thời**: có thể nó được giữ để kiểm tra sự kiện lịch sử, hoặc metadata thời gian/trạng thái chưa được cập nhật.

Một hồ sơ xác nhận nghỉ hưu nên có: **quy định mới, owner phê duyệt, ngày áp dụng, rule thay thế, các pipeline phụ thuộc, kế hoạch backfill, phiên bản chỉ số và quy trình rollback**. Việc đánh dấu RETIRED không đồng nghĩa xóa định nghĩa lịch sử. Rule cũ phải được phép giải thích các báo cáo quá khứ theo đúng phiên bản trước đây.

## 12. Đo tác động trước khi hợp nhất hoặc ngừng rule

Trước khi sửa catalog, nên **đánh giá song song** rule hiện tại và phiên bản đề xuất trên **cùng snapshot**. Ví dụ có 1.000 đơn PAID, trong đó:

- 20 đơn có amount_vnd < 0;
- 10 đơn có amount_vnd = 0;
- 970 đơn có amount_vnd > 0.

Nếu áp cả Q01 (>= 0) và Q05 (> 0):

| Loại bản ghi | Số dòng | Q01 (>= 0) | Q05 (> 0) |
|---|---:|---|---|
| Âm | 20 | FAIL | FAIL |
| Bằng 0 | 10 | PASS | FAIL |
| Dương | 970 | PASS | PASS |

Q01 đạt **980/1.000 = 98%**; Q05 đạt **970/1.000 = 97%**. Nếu bỏ Q05 và chỉ giữ Q01, **10 dòng bằng 0 được chấp nhận thêm**. Vì vậy dù Q05 bao hàm Q01, việc bỏ **rule chặt hơn** làm thay đổi hành vi nghiệp vụ. Nếu cả hai là BLOCK, bỏ Q01 nhưng giữ Q05 không đổi tập được chấp nhận, nhưng có thể mất **một loại mã lỗi** hoặc dashboard dùng riêng Q01.

Đối với rule trùng chính xác, có thể mất kết quả đo ở **một tầng phòng vệ** ngay cả khi tập bản ghi không đổi. Cần kiểm tra **alert, SLA, báo cáo, kiểm toán, downstream rule dependencies và danh sách owner**.

Với quy tắc có nguy cơ mâu thuẫn, nên kiểm tra:

- **Tần suất bản ghi thuộc vùng giao nhau:** mâu thuẫn logic có thể chưa quan sát được vì tập áp dụng đang rỗng.
- **Ảnh hưởng của chính sách FAIL/WARN:** hai rule đối nhau đều WARN không tự làm dữ liệu không thể đi qua pipeline.
- **Trạng thái trong quá khứ:** số lỗi do thay rule, số lỗi do dữ liệu thật và số dòng UNKNOWN.
- **Độ phủ:** số đơn vị có thể chấm, có tham chiếu và kết quả ở các mốc thời gian tương đương.

Khi thay đổi định nghĩa pass rate hoặc tập áp dụng, phát hành **metric_version** mới hoặc chú thích rõ kỳ không còn so sánh trực tiếp.

## 13. Quy trình rà soát và xử lý một phát hiện

Một luồng quản trị rõ ràng:

~~~mermaid
flowchart TD
    A["Thu thập rule catalog có phiên bản"] --> B["Lọc đúng entity, phạm vi, hiệu lực, NULL policy"]
    B --> C["Chuẩn hóa biểu thức / tìm cặp ứng viên"]
    C --> D["Phân loại: trùng, bao hàm, mâu thuẫn, stale"]
    D --> E["Thu chứng cứ: policy, dữ liệu mẫu, kết quả shadow"]
    E --> F{"Owner xác nhận kết luận?"}
    F -- "Chưa" --> G["Giữ trạng thái REVIEW, bổ sung bằng chứng"]
    G --> E
    F -- "Có" --> H["Quyết định giữ, hợp nhất, sửa, ngừng hoặc thay thế"]
    H --> I["Đánh giá tác động, phiên bản, triển khai, rollback"]
    I --> J["Giám sát kết quả và lưu audit lịch sử"]
~~~

Các bước thực hiện cụ thể:

1. **Tiếp nhận finding:** lưu cặp rule, phiên bản, phạm vi giao nhau và lý do nghi ngờ.
2. **Làm rõ ngữ nghĩa:** đọc hợp đồng dữ liệu, xử lý NULL, timezone, điều kiện áp dụng và mức cưỡng chế.
3. **Xác nhận bằng chứng:** dùng ví dụ phản chứng, snapshot và tài liệu nghiệp vụ; với quy tắc tham chiếu, kiểm tra ngày hiệu lực và nguồn chuẩn.
4. **Đo tác động:** chạy hai phiên bản song song trên cùng dữ liệu, đo sự khác biệt PASS/FAIL/UNKNOWN theo nguồn và theo mức nghiêm trọng.
5. **Quyết định có phê duyệt:** chọn rule chuẩn; ghi rule nào được thay thế, từ khi nào, vì sao và ai chịu trách nhiệm.
6. **Triển khai theo phiên bản:** có kế hoạch chuyển tiếp cho nguồn cũ, backfill, dashboard, downstream và cơ chế rollback.
7. **Theo dõi sau thay đổi:** xem số lỗi, độ phủ và cảnh báo. Nếu phát sinh sai khác ngoài dự kiến, dùng lịch sử để phục hồi.

Không xóa ngay rule đã nghỉ hưu nếu hệ thống cần tái lập báo cáo, điều tra sự cố hay đối soát dữ liệu cũ. Nên **bất biến hóa phiên bản đã công bố**, rồi bổ sung lifecycle/replacement rõ ràng.

## 14. Theo dõi sức khỏe của bộ quy tắc

Ngoài tỷ lệ dữ liệu đạt kiểm tra, DATA_QUALITY nên có chỉ số về **chất lượng chính bộ quy tắc**:

| Chỉ số | Định nghĩa gợi ý | Cách đọc |
|---|---|---|
| **Duplicate candidate count** | Số cặp ứng viên trùng trong cùng snapshot catalog | Dùng để tạo việc rà soát, không phải số rule sai chắc chắn |
| **Conflict candidate count** | Số cặp có phạm vi giao nhau và điều kiện bất khả đồng thời theo bộ dò | Cần chủ sở hữu xác minh |
| **Unreviewed finding age** | Thời gian finding ở trạng thái REVIEW | Đo tồn đọng quản trị |
| **Stale review coverage** | Số rule được rà soát theo chính sách / số rule đến hạn rà soát | Đo tiến độ bảo trì rule |
| **Rule ownership coverage** | Số rule có owner hợp lệ / tổng rule thuộc phạm vi | Hỗ trợ điều phối xử lý |
| **Unknown outcome rate** | Kiểm tra trả UNKNOWN / kiểm tra áp dụng nhưng cần thêm chứng cứ | Phát hiện thiếu nguồn và điều kiện phụ thuộc |
| **Rule version churn** | Số lần thay rule trong kỳ | Phát hiện thay đổi nhiều, cần điều tra nguyên nhân |

**Mẫu số phải được nêu rõ.** Số cặp ứng viên có thể tăng mạnh chỉ vì số rule tăng; nên theo dõi cả tổng số rule và số cặp được rà soát. Không biến “không còn alert” thành chỉ số thành công duy nhất: một rule bị vô hiệu hóa có thể làm số alert giảm mà chất lượng dữ liệu không cải thiện.

Giám sát cũng nên theo **source, chương trình nghiệp vụ, chiều chất lượng và mức nghiêm trọng**. Ví dụ, hai rule kiểm tra tính đầy đủ của customer_id có thể tương đương trong một nguồn nhưng khác hẳn khi áp dụng điều kiện “bắt buộc chỉ với đơn giao tận nhà”.

## 15. Lỗi thường gặp

| Nhận định vội | Vì sao có thể sai? | Cách làm |
|---|---|---|
| “Hai SQL giống nhau nên bỏ một rule” | Phạm vi, owner hoặc tầng phòng vệ khác nhau | So sánh contract và downstream |
| “Tên rule khác nên không trùng” | Biểu thức có thể tương đương về logic | Chuẩn hóa cấu trúc và kiểm tra semantics |
| “Một rule > 0, một rule >= 0 nên trùng hẳn” | Giá trị 0 phân biệt hai rule | Ghi quan hệ bao hàm, đo tác động |
| “Một rule >= 0, một rule < 0 nên lúc nào cũng mâu thuẫn” | Có thể áp dụng cho hai nhóm hoặc thời kỳ khác nhau | Kiểm tra giao nhau của phạm vi và thời gian |
| “Rule không còn FAIL nghĩa là lỗi thời” | Có thể chính rule đang ngăn lỗi xuất hiện | Đòi hỏi bằng chứng nghiệp vụ |
| “Rule hết hạn có thể xóa hoàn toàn” | Backfill lịch sử cần quy tắc cũ | Giữ phiên bản và thời điểm hiệu lực |
| “UNKNOWN là PASS” | Làm tăng giả tỷ lệ đạt | Đo kết quả chưa thể kết luận riêng |
| “Hợp nhất quy tắc không ảnh hưởng chỉ số” | Mẫu số, mã lỗi, alert hoặc giới hạn có thể đổi | Shadow-run và version metric |
| “Trùng dữ liệu và trùng rule là một” | Khác đơn vị đánh giá và nguyên nhân | Đo hai vấn đề riêng |
| “Bộ dò tự động đủ để phán quyết” | Logic phức tạp cần ngữ nghĩa nghiệp vụ | Xem finding như ứng viên để owner duyệt |

## 16. Bài tập thực hành

Một đơn vị logistics có các quy tắc sau, cùng kiểm tra sự kiện kiện hàng đã chuẩn hóa. Cửa sổ đánh giá là **ngày 10/12/2026**, đơn vị cân nặng là kg:

| Mã | Tập áp dụng | Điều kiện | Hiệu lực |
|---|---|---|---|
| L01 | Đơn đã bàn giao tại VN | weight_kg > 0 | Từ 01/12 |
| L02 | Đơn đã bàn giao tại VN | 0 < weight_kg | Từ 01/12 |
| L03 | Đơn đã bàn giao tại VN | weight_kg >= 0 | Từ 01/12 |
| L04 | Đơn đã bàn giao tại VN | weight_kg <= 0 | Từ 01/12 |
| L05 | Đơn đang chuẩn bị tại VN | weight_kg <= 0 | Từ 01/12 |
| L06 | Đơn đã bàn giao tại VN | weight_kg > 0 | Từ 01/11 đến trước 01/12 |
| L07 | Đơn đã bàn giao tại VN | carrier_code thuộc tập A/B | Đến 05/12; policy mới bổ sung C từ 05/12 |

Giả định L01–L05 đều là **BLOCK**, cùng NULL policy, và đã parse được dữ liệu số.

**Yêu cầu**

1. Cặp nào là ứng viên **trùng về ngữ nghĩa** dù biểu thức khác cú pháp?
2. Cặp nào có quan hệ **bao hàm**? Nếu chỉ được chọn một trong L01 và L03 để kiểm tra cân nặng dương, giữ cái nào khi nghiệp vụ cấm cả cân nặng bằng 0?
3. L01 và L04 có mâu thuẫn không? L03 và L04 thì sao?
4. Có nên báo mâu thuẫn giữa L01 và L05 không?
5. L06 có trùng L01 **trong ngày 10/12/2026** không? Có nên xóa định nghĩa L06 khỏi mọi bản ghi lịch sử?
6. Tại sao L07 là **ứng viên stale**? Cần thêm bằng chứng và thao tác gì để xử lý?
7. Nếu thử nghiệm trên 100 kiện đã bàn giao gồm 5 kiện cân nặng âm, 3 kiện bằng 0 và 92 kiện dương, hãy tính tỷ lệ PASS của L01 và L03.
8. Nêu ít nhất **sáu metadata** bắt buộc để công cụ dò rule có thể đưa kết luận đáng tin cậy.

### Đáp án gợi ý

1. **L01 và L02**, trên dữ liệu số cùng miền, có cùng ý nghĩa. Cần kiểm tra NULL/kiểu dữ liệu và phạm vi nếu đưa vào hệ thống thật.
2. **L01 chặt hơn L03**: weight > 0 suy ra weight >= 0. Nếu 0 bị cấm, **giữ L01** để kiểm tra quyết định; L03 có thể vẫn tồn tại như một rule thống kê khác nếu có lý do.
3. **L01 và L04 mâu thuẫn** vì x > 0 và x <= 0 không có giá trị thỏa cả hai. **L03 và L04 không mâu thuẫn** vì x = 0 thỏa cả hai.
4. **Không tự kết luận mâu thuẫn** nếu “đã bàn giao” và “đang chuẩn bị” là hai nhóm loại trừ nhau tại cùng thời điểm.
5. **Không**: L06 đã hết khoảng hiệu lực trước 10/12. Vẫn giữ phiên bản L06 cho đánh giá dữ liệu tháng 11 khi cần.
6. Cần kiểm tra **policy bổ sung carrier C**, ai phê duyệt, thời điểm áp dụng, trạng thái L07, rule thay thế, tập dữ liệu lịch sử và hệ thống tiêu thụ; sau đó chuyển đổi có phiên bản và giữ khả năng backfill.
7. **L01: 92/100 = 92%**; **L03: 95/100 = 95%**. Chênh lệch đúng bằng 3 kiện có weight = 0.
8. Ví dụ: **rule_id, version, entity, grain, population, field/type/unit, normalized predicate, null policy, valid_from/to, severity, enforcement, owner, lifecycle, policy reference, replacement_id**.

## 17. Ghi nhớ

- **Trùng lặp** cần so cả **ngữ nghĩa, phạm vi và hiệu lực**, không chỉ so tên hoặc chuỗi SQL.
- **Bao hàm** là quan hệ một chiều; rule chặt hơn và yếu hơn có thể phục vụ hai mục đích khác nhau.
- **Mâu thuẫn** phải xét điều kiện **cùng áp dụng** và **không thể đồng thời PASS** trong một ngữ cảnh đã xác định.
- **Không còn phù hợp** là kết luận quản trị cần **bằng chứng nghiệp vụ, owner, phiên bản và thời gian**, không phải suy luận từ việc thiếu lỗi.
- SQL/Java hỗ trợ tạo **ứng viên phát hiện**, còn việc hợp nhất, thay thế và nghỉ hưu quy tắc cần đánh giá tác động, lưu lịch sử và phê duyệt có truy vết.

Trong DATA_QUALITY, chất lượng **bộ quy tắc** quyết định khả năng đánh giá đúng sáu chiều chất lượng dữ liệu. Một catalog có phiên bản, cơ chế dò ứng viên, quy trình review và dữ liệu đối chiếu đáng tin cậy sẽ giúp pipeline tránh cảnh báo lặp, ngăn điều kiện mâu thuẫn và giữ các phép đo phù hợp với nghiệp vụ đang vận hành.
