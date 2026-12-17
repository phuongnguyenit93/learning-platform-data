# Thiết kế lớp dữ liệu thô, chuẩn hóa và dữ liệu nghiệp vụ

Một bản ghi thanh toán vừa được tiếp nhận chưa nên trở thành ngay dòng doanh thu trên báo cáo. Nó có thể là trạng thái chờ xử lý, một phiên bản cũ đến muộn hoặc lần gửi lại của sự kiện đã nhận. Ngược lại, chỉ giữ tổng doanh thu cuối cùng sẽ làm việc tìm lỗi và tính lại theo định nghĩa mới trở nên khó khăn.

Kiến trúc nhiều lớp tạo ra các ranh giới trách nhiệm: giữ được dữ kiện nguồn cần thiết, xây biểu diễn nhất quán để dùng lại và cung cấp đầu ra có ý nghĩa nghiệp vụ. Bài này trình bày cách thiết kế ba lớp đó trong warehouse hoặc lakehouse, cùng cách triển khai biến đổi bằng dbt, Spark và vận hành bằng quy trình DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phát biểu vai trò và hợp đồng của lớp thô, lớp chuẩn hóa và lớp nghiệp vụ.
- Xác định grain, khóa, thời gian và lịch sử ở từng lớp.
- Phân biệt lần tiếp nhận, phiên bản nguồn, trạng thái hiện tại và sự kiện nghiệp vụ.
- Đặt kiểm tra chất lượng, phân quyền và điều kiện công bố tại đúng ranh giới.
- Thiết kế xử lý dữ liệu trùng, muộn, cập nhật, xóa và backfill mà không làm mất dấu vết.
- Tránh các lớp sao chép hình thức không tạo thêm bảo đảm cho người dùng.

## 2. Ba lớp là ba hợp đồng sử dụng

| Lớp | Câu hỏi chính | Nội dung điển hình | Người sử dụng chính |
|---|---|---|---|
| Dữ liệu thô — raw | Nền tảng đã nhận được gì từ nguồn, vào lúc nào? | Payload hoặc cấu trúc nguồn trong phạm vi được phép, metadata tiếp nhận | Pipeline, điều tra lỗi, tái xử lý có kiểm soát |
| Dữ liệu chuẩn hóa — standardized/clean | Có thể hiểu và liên kết dữ liệu theo cấu trúc nhất quán nào? | Kiểu chuẩn, khóa, phiên bản, trạng thái, quy tắc chất lượng cơ bản | Các mô hình dùng chung và nhóm xử lý được cấp quyền |
| Dữ liệu nghiệp vụ — business/serving | Dữ liệu trả lời câu hỏi hoặc hỗ trợ quyết định nào? | Bảng sự kiện, bảng chiều, chỉ tiêu, tổng hợp hoặc tập đặc trưng | Người phân tích, báo cáo, dịch vụ và mô hình |

Các tên bronze/silver/gold cũng thường được dùng để mô tả mức xử lý. Tuy nhiên, ý nghĩa cụ thể cần được định nghĩa trong nền tảng. Tên lớp không tự bảo đảm dữ liệu sạch, đúng, được phép chia sẻ hoặc sẵn sàng sử dụng.

Một lớp có thể gồm nhiều mô hình. Một bảng nghiệp vụ có thể giữ chi tiết từng giao dịch, không bắt buộc chỉ chứa tổng hợp. Một lớp chuẩn hóa có thể gồm cả lịch sử phiên bản và trạng thái hiện tại, với hợp đồng riêng cho mỗi bảng.

## 3. Luồng tổng thể và các ranh giới công bố

```mermaid
flowchart LR
    A[Nguồn nghiệp vụ] --> B[Tiếp nhận]
    B --> R[(Lớp thô có kiểm soát)]
    R --> C[Chuẩn hóa và kiểm tra]
    C --> S[(Lớp chuẩn hóa)]
    C --> Q[(Dữ liệu cách ly và lý do)]
    S --> M[Mô hình nghiệp vụ và đối soát]
    M --> G[(Lớp nghiệp vụ được công bố)]
    G --> U[Báo cáo, ứng dụng hoặc học máy]
    Q --> F[Điều tra và xử lý lại]
    F --> C
```

Không bắt buộc các lớp nằm ở ba sản phẩm hay ba cụm khác nhau. Chúng có thể là schema trong một warehouse, nhóm bảng trong lakehouse hoặc tài nguyên trên các hệ thống khác nhau.

Tách logic nhằm làm rõ trách nhiệm. Việc tách vật lý cần được quyết định thêm theo quyền, chi phí, độ trễ, tải và năng lực nền tảng.

## 4. Thiết kế lớp dữ liệu thô

### 4.1. Mục tiêu là khả năng giải thích và xử lý lại

Lớp thô cần giữ đủ thông tin để giải thích dữ liệu đã đến từ đâu và có thể tái xử lý trong phạm vi yêu cầu. “Đủ” không đồng nghĩa với sao chép vô hạn mọi trường của nguồn.

Nếu một trường không được phép vào nền tảng, việc giữ nó trong lớp raw vẫn vi phạm ranh giới đó. Có thể cần lọc, loại bỏ hoặc thay thế trước khi nạp. Khi đó phải ghi rõ lớp raw là dữ liệu đã tiếp nhận sau những phép xử lý nào, chứ không mô tả là bản sao nguyên vẹn của nguồn.

### 4.2. Metadata tiếp nhận cần phù hợp nguồn

Một cấu trúc tham khảo:

```text
raw_payment_messages
- ingest_id: định danh một lần tiếp nhận theo thiết kế
- source_system: hệ thống nguồn
- source_object: bảng, topic hoặc đối tượng nguồn
- source_record_id: khóa nguồn nếu có
- source_version hoặc source_position: thông tin thứ tự nếu nguồn cung cấp
- operation_type: loại thay đổi nếu có
- event_time: thời điểm nghiệp vụ theo hợp đồng nguồn
- source_commit_time: thời điểm nguồn cam kết nếu có
- ingested_at: thời điểm tiếp nhận
- batch_id hoặc run_id: phạm vi tiếp nhận
- schema_version: phiên bản hợp đồng hoặc cấu trúc đã biết
- payload: nội dung được phép giữ
```

Không phải nguồn nào cũng có mọi trường trên. Đừng tạo một `source_version` giả chỉ để bảng có đủ cột. Cần ghi giới hạn nếu nguồn không cung cấp thứ tự đáng tin cậy.

`ingest_id` không thay thế khóa nghiệp vụ. Một thanh toán có thể có nhiều phiên bản và mỗi phiên bản có thể được gửi lại nhiều lần. Các loại danh tính này cần được giữ tách biệt.

### 4.3. “Append” cần được hiểu ở đúng cấp độ

Có thể chủ động giữ mọi lần nhận ở lớp thô, kể cả lần nguồn gửi lại. Đây là dữ liệu hữu ích cho điều tra độ trễ và phát lại.

Tuy nhiên, khi chính tác vụ tiếp nhận chạy lại cùng tệp, có thể không muốn tạo thêm các bản sao chỉ do cơ chế retry của nền tảng. Khi đó cần một định danh lô hoặc vị trí nguồn ổn định và chính sách nạp phù hợp.

Phải nêu rõ hai trường hợp:

- Nguồn thực sự gửi hai thông điệp: có thể là hai lần nhận hợp lệ ở raw.
- Tác vụ đọc lại cùng vị trí nguồn sau lỗi: cần kiểm soát hiệu ứng theo hợp đồng nạp.

Không có một quy tắc “raw luôn không loại trùng” đúng cho mọi kiểu lớp thô. Điều quan trọng là grain và bảo đảm được mô tả đủ để các lớp sau không hiểu nhầm.

### 4.4. Lưu payload và cấu trúc để truy vấn

Payload linh hoạt giúp giữ hình dạng thông điệp và thay đổi schema, nhưng có thể làm truy vấn, phát hiện kiểu và quản trị trường khó hơn. Bảng có cột định kiểu giúp sử dụng thuận tiện nhưng có thể mất trường chưa được nhận diện hoặc không biểu diễn được giá trị nguồn lỗi.

Có thể kết hợp payload được phép lưu với các cột metadata và một số trường đã tách. Tránh giữ hai bản biểu diễn mà không xác định bản nào dùng để tái xử lý và chúng được đồng bộ ra sao.

### 4.5. Thời hạn lưu và xóa vẫn áp dụng

Lớp thô thường ưu tiên tính nguyên gốc trong phạm vi cho phép, nhưng không đồng nghĩa bất biến vô thời hạn. Yêu cầu về lưu giữ, xóa và bảo vệ dữ liệu vẫn cần được thực thi trên dữ liệu hiện tại, lịch sử và bản sao theo chính sách đã xác định.

Giữ raw lâu hơn làm tăng khả năng xử lý lại, đồng thời tăng chi phí và phạm vi dữ liệu cần quản trị. Thời hạn cần xuất phát từ mục đích và yêu cầu, không chỉ từ việc lưu trữ còn rẻ.

## 5. Thiết kế lớp dữ liệu chuẩn hóa

### 5.1. Chuẩn hóa biểu diễn trước khi dùng lại

Các thao tác thường có ở lớp này:

- Định kiểu ngày giờ, số tiền, cờ và mã trạng thái.
- Chuẩn hóa đơn vị, tiền tệ hoặc quy ước biểu diễn theo hợp đồng rõ ràng.
- Phân biệt giá trị thiếu hợp lệ với dữ liệu lỗi.
- Xử lý bản sao cùng sự kiện hoặc phiên bản.
- Áp dụng thay đổi nguồn theo thứ tự đáng tin cậy.
- Kiểm tra khóa và quan hệ cơ bản.
- Giữ thông tin nguồn để truy vết.

Chuẩn hóa không có nghĩa mọi nguồn phải dùng cùng một schema cho mọi mục đích. Nếu hai hệ thống dùng cùng tên `customer_id` nhưng khác phạm vi định danh, chỉ đổi tên thành một cột chung không làm chúng trở thành cùng khách hàng.

### 5.2. Giữ riêng phiên bản và trạng thái hiện tại khi cần

Ví dụ:

```text
std_payment_versions
grain: một phiên bản hợp lệ của một thanh toán tại một nguồn
key: (source_system, payment_id, source_version)

std_payments_current
grain: một thanh toán tại một nguồn ở trạng thái mới nhất đã áp dụng
key: (source_system, payment_id)
```

Bảng thứ nhất hỗ trợ lịch sử và điều tra. Bảng thứ hai thuận tiện khi người dùng cần trạng thái hiện tại. Không gọi bảng hiện tại là lịch sử đầy đủ nếu các phiên bản cũ đã bị ghi đè.

Nếu cùng khóa phiên bản có hai nội dung nghiệp vụ khác nhau, đó là xung đột cần giải quyết theo hợp đồng nguồn. Dùng `DISTINCT` hoặc tùy ý chọn dòng có timestamp nhận sau không tự tạo ra sự thật đúng.

### 5.3. Dữ liệu đến muộn và thứ tự

`ingested_at` cho biết nền tảng nhận khi nào, không nhất thiết cho biết thứ tự nghiệp vụ. Một phiên bản cũ có thể đến sau phiên bản mới.

Khi xây trạng thái hiện tại, cần dùng thông tin thứ tự nguồn được tin cậy như phiên bản hoặc vị trí thay đổi, với quy tắc xử lý khi trùng hoặc thiếu. Không mặc định timestamp có đủ độ phân giải và đúng trên mọi hệ thống.

Nếu nguồn không có bảo đảm đủ để chọn phiên bản đúng, cần ghi điểm chưa chắc chắn hoặc yêu cầu bổ sung. Không dùng một phép sắp xếp thuận tiện rồi coi vấn đề đã được giải quyết.

### 5.4. Kiểm tra và cách ly

Một bản ghi không đọc được kiểu tiền có thể được đưa vào vùng cách ly cùng mã lỗi, nguồn và định danh để xử lý. Nó không nên âm thầm biến thành 0 để pipeline tiếp tục.

Cách ly không có nghĩa quên bản ghi. Cần theo dõi:

- Bao nhiêu bản ghi và đối tượng nghiệp vụ bị ảnh hưởng.
- Chỉ tiêu hoặc kỳ nào thiếu dữ liệu vì phần bị cách ly.
- Ai xử lý và trong thời gian nào.
- Khi sửa quy tắc, bản ghi được tái xử lý ra sao.
- Vùng cách ly chứa thông tin gì và ai được đọc.

Tùy mức rủi ro, lỗi có thể chặn công bố toàn bộ đầu ra hoặc cho phép công bố một phiên bản tạm có thông báo. Chính sách phải được xác định trước khi lỗi xảy ra.

### 5.5. Quan hệ có thể chưa đầy đủ ngay lúc tiếp nhận

Dữ liệu từ hai nguồn có thể đến khác thời điểm. Một thanh toán có thể được nhận trước bản ghi đơn hàng tương ứng.

Cần phân biệt quan hệ thật sự không hợp lệ với quan hệ tạm thời chưa có do trễ. Có thể trì hoãn, dùng trạng thái chờ đối soát hoặc cách xử lý được quy định khác. Bỏ mọi bản ghi chưa nối được ngay lần đầu có thể làm mất dữ liệu hợp lệ.

## 6. Thiết kế lớp dữ liệu nghiệp vụ

### 6.1. Bắt đầu bằng grain và người sử dụng

Lớp nghiệp vụ phải có định nghĩa đủ để người dùng hiểu mỗi dòng và tính đúng chỉ tiêu. Ví dụ:

```text
fct_cash_event
grain: một sự kiện thu tiền hoặc hoàn tiền thành công được tính theo hợp đồng
key: cash_event_key

agg_cash_daily
grain: một ngày nghiệp vụ và một tiền tệ
key: (business_date, currency)
```

Bảng sự kiện chi tiết giữ khả năng phân tích và đối soát. Bảng tổng hợp tối ưu cách truy cập đã biết. Không nên chỉ giữ bảng tổng hợp nếu yêu cầu cần truy về từng thanh toán.

### 6.2. Định nghĩa chỉ tiêu phải nằm trong hợp đồng

Với “dòng tiền thuần”, cần nói rõ:

- Thanh toán nào được tính: trạng thái, loại và nguồn.
- Hoàn tiền ghi nhận tại ngày hoàn hay điều chỉnh về ngày thu ban đầu.
- Tiền tệ và đơn vị tiền.
- Múi giờ và ranh giới ngày.
- Xử lý phí, thuế, tranh chấp hoặc đảo giao dịch nếu có.
- Dữ liệu đến muộn và chính sách điều chỉnh kỳ.

Một phép `SUM(amount)` không đủ nói lên ý nghĩa. Bảng đúng về SQL có thể sai về nghiệp vụ nếu định nghĩa chưa được thống nhất.

### 6.3. Chiều dùng chung và lịch sử

Nếu báo cáo theo khu vực khách hàng, cần xác định dùng khu vực hiện tại hay khu vực tại thời điểm giao dịch. Câu trả lời ảnh hưởng mô hình bảng chiều và phép nối.

Một bảng chiều chỉ giữ hiện tại phù hợp với một số câu hỏi. Khi cần lịch sử, có thể cần các phiên bản với khoảng hiệu lực hoặc một cơ chế lưu lịch sử khác. Không được gắn nhãn quá khứ bằng thông tin hiện tại mà không nói rõ đó là cách nhìn hiện tại lên dữ liệu quá khứ.

### 6.4. Tập đặc trưng cũng cần hợp đồng nghiệp vụ

Lớp phục vụ học máy có thể gồm đặc trưng, nhãn và khóa thực thể. Ngoài kiểm tra giá trị, cần bảo đảm chỉ sử dụng thông tin có thể biết tại thời điểm dự đoán khi dựng dữ liệu huấn luyện.

Một bảng chuẩn hóa đã đầy đủ sau nhiều ngày không tự phù hợp để tái dựng đầu vào trực tuyến của quá khứ. Có thể cần lịch sử khả dụng, phiên bản đặc trưng và quy tắc nối đúng thời điểm.

## 7. Ví dụ xuyên suốt: từ thông điệp thanh toán đến dòng tiền ngày

Tất cả dữ kiện dưới đây là giả định học tập, dùng **VND nguyên**, không có tỷ giá, thuế hoặc phí. Các timestamp được hiểu trong cùng múi giờ **Asia/Ho_Chi_Minh** và năm **2026**.

### 7.1. Dữ liệu đầu vào

Nguồn thanh toán quy định `source_version` tăng cho cùng `payment_id`. Cùng khóa phiên bản có thể được gửi lại với cùng nội dung. Trong tình huống này không có đảo trạng thái sau thành công.

| ingest_id | payment_id | source_version | status | amount_vnd | event_time | ingested_at | paid_date |
|---|---|---:|---|---:|---|---|---|
| i1 | p1 | 1 | PENDING | 100000 | 01/05 08:55 | 01/05 08:56 | NULL |
| i2 | p1 | 2 | SUCCEEDED | 100000 | 01/05 09:00 | 01/05 09:01 | 01/05 |
| i3 | p2 | 1 | SUCCEEDED | 200000 | 01/05 10:00 | 01/05 10:01 | 01/05 |
| i4 | p2 | 1 | SUCCEEDED | 200000 | 01/05 10:00 | 01/05 10:02 | 01/05 |
| i5 | p3 | 1 | SUCCEEDED | 150000 | 02/05 11:00 | 03/05 08:00 | 02/05 |
| i6 | p4 | 1 | FAILED | 90000 | 02/05 12:00 | 02/05 12:01 | NULL |

Nguồn hoàn tiền có một sự kiện:

| refund_id | payment_id | status | amount_vnd | refund_date | ingested_at |
|---|---|---|---:|---|---|
| r1 | p1 | SUCCEEDED | 20000 | 03/05 | 03/05 10:01 |

Giả sử `refund_id` duy nhất và không có cập nhật hoàn tiền trong bài. Khi triển khai, dùng ngày đầy đủ như `2026-05-01`, timestamp đầy đủ và giá trị `NULL` đúng kiểu, không lưu chữ `NULL` làm một ngày.

### 7.2. Lớp thô giữ điều gì?

Với grain là một lần nhận nguồn, giữ sáu dòng thanh toán với các `ingest_id` khác nhau. i3 và i4 là hai lần nhận nhưng cùng một phiên bản nghiệp vụ của p2.

Lớp thô không được dùng trực tiếp để cộng tiền thành công. Nếu cộng mọi dòng `SUCCEEDED`, p2 bị tính hai lần. Trường `ingested_at` cũng không dùng thay cho ngày thu tiền: p3 đến muộn nhưng thuộc ngày 02/05.

### 7.3. Lớp chuẩn hóa tạo gì?

Sau kiểm tra kiểu, trạng thái, khóa và xung đột:

- `std_payment_versions` có **5 dòng**, vì i3 và i4 đại diện cùng phiên bản p2.
- `std_payments_current` có **4 dòng**, vì mỗi payment_id giữ phiên bản mới nhất.
- Ba thanh toán hiện tại thành công là p1, p2, p3.
- p4 vẫn tồn tại trong bảng trạng thái chuẩn hóa nhưng không được tính là khoản thu thành công.

Nếu cần truy từ phiên bản p2 về cả hai lần nhận, có thể giữ bảng ánh xạ hoặc quan hệ provenance phù hợp. Không nên lưu tùy ý một `ingest_id` rồi làm người đọc tưởng chỉ có một lần nhận.

### 7.4. Lớp nghiệp vụ tạo sổ sự kiện

| cash_event_key | business_date | event_type | signed_amount_vnd | source_key |
|---|---|---|---:|---|
| PAY:p1 | 01/05/2026 | PAYMENT | 100000 | p1 |
| PAY:p2 | 01/05/2026 | PAYMENT | 200000 | p2 |
| PAY:p3 | 02/05/2026 | PAYMENT | 150000 | p3 |
| REF:r1 | 03/05/2026 | REFUND | -20000 | r1 |

Namespace `PAY:` và `REF:` giúp phân biệt loại khóa trong ví dụ. Trong nền tảng đa nguồn, có thể cần thêm phạm vi hệ thống nguồn để khóa thực sự duy nhất.

Quy tắc của bài là thu ghi theo `paid_date`, hoàn ghi theo `refund_date`. Bảng này đo dòng tiền theo các sự kiện được chọn; chưa phải một định nghĩa đầy đủ của doanh thu kế toán hoặc lợi nhuận.

### 7.5. Tổng hợp và đối chiếu

| Ngày | Tiền thu, VND | Tiền hoàn, VND | Dòng tiền thuần, VND |
|---|---:|---:|---:|
| 01/05/2026 | 300000 | 0 | 300000 |
| 02/05/2026 | 150000 | 0 | 150000 |
| 03/05/2026 | 0 | 20000 | -20000 |
| Tổng | 450000 | 20000 | 430000 |

Các con số trên áp dụng sau khi đã nhận đủ bộ dữ liệu. Trước khi p3 đến ngày 03/05, bảng ngày 02/05 chưa có đủ 150000. Nền tảng cần cập nhật lại đúng ngày và thể hiện trạng thái dữ liệu theo hợp đồng.

Một truy vấn tổng hợp minh họa trên bảng sự kiện đã chuẩn hóa:

```sql
SELECT
    business_date,
    SUM(CASE
        WHEN event_type = 'PAYMENT' THEN signed_amount_vnd
        ELSE 0
    END) AS received_amount_vnd,
    -SUM(CASE
        WHEN event_type = 'REFUND' THEN signed_amount_vnd
        ELSE 0
    END) AS refunded_amount_vnd,
    SUM(signed_amount_vnd) AS net_cash_vnd
FROM fct_cash_event
GROUP BY business_date;
```

Dấu trừ trước tổng khoản hoàn làm cột `refunded_amount_vnd` hiển thị số tiền hoàn dương, trong khi `signed_amount_vnd` của sự kiện hoàn vẫn âm. Quy ước này phải được tài liệu hóa để tránh trừ tiền hoàn hai lần ở báo cáo tiếp theo.

## 8. Xử lý tăng dần qua các lớp

### 8.1. Tách phạm vi đọc thay đổi với phạm vi phải tính lại

Có thể đọc thông điệp mới bằng vị trí nguồn hoặc mốc tiếp nhận. Nhưng một thay đổi vừa đến có thể tác động đến một ngày nghiệp vụ cũ.

Ví dụ p3 được tiếp nhận ngày 03/05 nhưng ảnh hưởng bảng tổng hợp ngày 02/05. Nếu chỉ xây lại phân vùng ngày 03/05 theo thời gian chạy, số liệu vẫn sai.

Luồng tăng dần cần xác định:

```text
Thay đổi mới được tiếp nhận
→ các khóa nghiệp vụ bị ảnh hưởng
→ trạng thái hoặc sự kiện cần cập nhật
→ các kỳ nghiệp vụ bị ảnh hưởng
→ tính lại/cập nhật đúng phạm vi và kiểm tra
```

### 8.2. Cập nhật và xóa có thể lan qua nhiều lớp

Nếu nguồn sửa ngày thanh toán từ D sang D-1, cần loại ảnh hưởng cũ ở D và thêm ảnh hưởng mới ở D-1. Chỉ ghi thêm dòng mới ở D-1 sẽ làm tiền bị tính hai lần.

Nếu nguồn xóa, cần hiểu đó là xóa kỹ thuật, kết thúc vòng đời hay một thao tác nghiệp vụ có nghĩa khác. Bảng lịch sử có thể giữ dấu vết theo chính sách; bảng hiện tại và đầu ra phục vụ cần phản ánh quy tắc đã định. Không diễn giải mọi xóa vật lý là một khoản hoàn tiền.

### 8.3. Chạy lại không tạo hiệu ứng ngoài ý muốn

Mỗi bước phải có cơ chế ghi phù hợp, chẳng hạn merge theo khóa và phiên bản, thay thế an toàn một phạm vi đầy đủ hoặc append sự kiện với kiểm soát định danh.

Chỉ dùng merge theo khóa không đủ nếu bản cũ có thể ghi đè bản mới. Chỉ dùng append không đủ nếu retry đọc lại cùng đầu vào. Cần thiết kế cùng checkpoint, điều kiện commit và sự tương tác giữa các lần chạy.

### 8.4. Backfill là đường xử lý được thiết kế trước

Backfill cần phạm vi, phiên bản logic, dữ liệu đầu vào và cách công bố. Không mặc định xóa tất cả bảng rồi chạy lại là phương án phù hợp với người dùng đang sử dụng dữ liệu.

Khi xử lý lại từ raw, phải tôn trọng các yêu cầu xóa hoặc giới hạn sử dụng còn hiệu lực. Việc dữ liệu vẫn nằm trong một bản cũ không tự cho phép đưa nó trở lại bảng phục vụ.

## 9. Kiểm tra tại ranh giới từng lớp

| Ranh giới | Bảo đảm cần hướng đến | Ví dụ kiểm tra |
|---|---|---|
| Nguồn → raw | Tiếp nhận đúng phạm vi được phép và có thể truy vết | Manifest, vị trí nguồn, metadata bắt buộc, schema, trường bị cấm |
| Raw → chuẩn hóa | Dữ liệu được diễn giải nhất quán, lỗi được quản lý | Kiểu, khóa phiên bản, xung đột, tập trạng thái, quan hệ |
| Chuẩn hóa → nghiệp vụ | Grain và định nghĩa đáp ứng mục đích | Khóa sự kiện, phép nối, dấu tiền, ngày nghiệp vụ, đối soát |
| Nghiệp vụ → người dùng | Phiên bản đủ điều kiện có thể truy cập đúng hạn và đúng quyền | Hạn công bố, độ mới, độ bao phủ, quyền truy vấn, cache |

Không có một kiểm tra duy nhất đủ chứng minh mọi điều. Khóa duy nhất không phát hiện ngày nghiệp vụ sai; tổng khớp không phát hiện mọi sai lệch bù nhau; dữ liệu mới nhất không chứng minh đã nhận đủ nguồn.

Các kiểm tra phải gắn với phản ứng: dừng, cách ly, công bố tạm hoặc cảnh báo với phạm vi được chấp nhận. Một cảnh báo không có người xử lý và không ảnh hưởng điều kiện công bố có thể không bảo vệ được đầu ra quan trọng.

## 10. Công bố phiên bản nhất quán

### 10.1. Phân biệt hoàn thành biến đổi với sẵn sàng sử dụng

Một bảng ghi xong chưa chắc sản phẩm dữ liệu đã sẵn sàng. Có thể còn kiểm tra, đối soát, cập nhật view, làm mới dashboard hoặc quyền truy cập.

Người dùng không nên vô tình đọc bảng mới ghi một phần. Tùy nền tảng, có thể dùng giao dịch bảng, bảng thay thế, snapshot hoặc một cơ chế trỏ tới phiên bản đã kiểm tra.

### 10.2. Nhiều bảng cần một hợp đồng phiên bản

Nếu bảng chi tiết đã cập nhật nhưng bảng tổng hợp vẫn thuộc lần chạy cũ, mỗi bảng có thể tự nhất quán nhưng cả sản phẩm chưa đồng bộ.

Có thể dùng metadata công bố để ghi:

```text
product_version
input_scope hoặc source_positions
model_code_version
validation_result
published_at
status: provisional/final theo hợp đồng nếu có
```

Không phải nền tảng nào cũng cần một bảng manifest riêng. Điều cần có là cách biết những đầu ra nào cùng tạo nên một phiên bản dùng được và người đọc truy cập chúng ra sao.

### 10.3. Khi lỗi, giữ hoặc thay đầu ra thế nào?

Với báo cáo ngày, có thể giữ phiên bản trước và hiển thị rõ ngày dữ liệu nếu lần mới thất bại. Với một dịch vụ cần trạng thái hiện tại, dữ liệu cũ có thể gây rủi ro nên phải có cách phản hồi khác.

Chính sách phục vụ khi lỗi phụ thuộc mục đích. Không mặc định luôn công bố một phần cho kịp hạn, cũng không mặc định mọi lỗi nhỏ phải dừng toàn bộ nền tảng.

## 11. Triển khai với dbt, Spark và điều phối

### 11.1. dbt tổ chức biến đổi dựa trên mô hình

Trong môi trường phù hợp, dbt có thể tổ chức các mô hình SQL theo phụ thuộc, kiểm tra và tài liệu. Có thể đặt nhóm mô hình theo trách nhiệm nguồn, chuẩn hóa, trung gian và phục vụ.

Không cần tạo một tầng riêng cho mọi câu lệnh SQL. Một mô hình nên tồn tại vì tạo ra hợp đồng, khả năng dùng lại hoặc ranh giới quản lý có ích. Kiểu vật chất hóa như view, table hay incremental cần được chọn theo tải và khả năng nền tảng.

View giảm một số bản sao vật lý nhưng có thể chuyển chi phí sang lúc truy vấn. Bảng vật chất hóa tăng chi phí lưu và cập nhật nhưng có thể cải thiện thời gian phục vụ. Không chọn chỉ từ tên lớp.

### 11.2. Spark xử lý các biến đổi phù hợp

Spark có thể tiếp nhận, chuẩn hóa hoặc xây dữ liệu nghiệp vụ theo lô hay liên tục. Cần quản lý schema, kiểu số, thời gian, shuffle, phân vùng và cách ghi bảng tương thích.

Khi dùng nhiều engine, kiểm tra tất cả có cùng hiểu schema, giao thức bảng và các tính năng được bật không. Việc cùng đọc được tệp dạng cột không tự cho phép cùng cập nhật bảng an toàn.

### 11.3. Điều phối theo dữ liệu chứ không chỉ theo giờ

Bộ điều phối cần biết phạm vi đầu vào và điều kiện hoàn tất. “Job raw đã thành công” không đủ nếu job đó chỉ nhận một trong ba nguồn bắt buộc hoặc xử lý nhầm kỳ.

Với xử lý liên tục, các lớp không nhất thiết có trạng thái kết thúc theo ngày giống một pipeline batch. Cần quy tắc về tiến độ, dữ liệu muộn, snapshot hoặc kỳ đối soát để biết đầu ra nào đủ điều kiện sử dụng.

### 11.4. DataOps quản lý thay đổi và dấu vết

Giữ phiên bản mô hình, hợp đồng, cấu hình kiểm tra và quyền theo quy trình phù hợp. Khi đổi định nghĩa chỉ tiêu, xác định những kỳ phải xây lại và các đầu ra phụ thuộc.

Lineage nên giúp lần từ bảng nghiệp vụ về mô hình chuẩn hóa, nguồn, phạm vi dữ liệu và phiên bản code. Không nhất thiết giữ một mảng mọi ingest_id trong mỗi dòng tổng hợp; có thể dùng các quan hệ metadata và phạm vi chạy để truy vết ở cấp độ phù hợp.

## 12. Thiết kế vật lý và quyền theo từng lớp

### 12.1. Lớp logic không bắt buộc thành ba bản sao đầy đủ

Một số bước có thể là view, một số là bảng và một số chỉ là biến đổi trung gian. Việc lưu vật lý nên dựa vào:

- Tần suất đọc và chi phí tính lại.
- Nhu cầu lịch sử, tái xử lý và kiểm toán.
- Ranh giới quyền truy cập.
- Độ trễ và thời gian sẵn sàng.
- Khả năng nền tảng và độ phức tạp vận hành.

Giảm bản sao là hữu ích, nhưng không hy sinh khả năng phục hồi hoặc bảo vệ dữ liệu chỉ để có ít bảng hơn.

### 12.2. Phân vùng theo cách truy cập và cập nhật

Raw có thể tổ chức theo thời điểm tiếp nhận để đọc các lô mới. Bảng nghiệp vụ có thể cần cách tổ chức theo ngày nghiệp vụ. Sự khác nhau này là hợp lý nếu được quản lý rõ.

Phân vùng quá chi tiết tạo nhiều tệp nhỏ và metadata. Không phân vùng phù hợp có thể khiến một thay đổi nhỏ phải quét quá nhiều dữ liệu. Cần đo trước khi chọn hoặc điều chỉnh.

### 12.3. Người đọc lớp cuối không tự có quyền lớp đầu

Lớp thô có thể chứa thông tin mà lớp nghiệp vụ đã loại bỏ hoặc che. Quyền phải áp dụng tại nơi lưu và engine truy vấn phù hợp, bao gồm đường đọc tệp trực tiếp nếu có.

Dữ liệu cách ly, log và kết quả kiểm tra cũng cần phân loại. Một bảng “lỗi dữ liệu” chứa đầy đủ số điện thoại không nên được mở rộng quyền chỉ vì nó phục vụ vận hành.

## 13. Các dấu hiệu kiến trúc nhiều lớp đang bị dùng sai

- Mỗi lớp chỉ `SELECT *` từ lớp trước, không có hợp đồng hoặc lợi ích khác.
- Raw bị ghi đè nhưng vẫn được quảng bá là đủ để tái dựng mọi lịch sử.
- Clean tự bỏ bản ghi lỗi mà không đếm hoặc thông báo ảnh hưởng.
- Gold có nhiều định nghĩa doanh thu khác nhau nhưng không ghi chủ sở hữu và phạm vi.
- Mọi người truy vấn raw vì bảng nghiệp vụ chậm, thiếu trường hoặc chưa đáng tin.
- Chỉ đo job thành công, không đo tính đầy đủ và thời gian đầu ra dùng được.
- Backfill chỉ tính theo ngày chạy, không theo kỳ nghiệp vụ bị ảnh hưởng.
- Mỗi engine tự ghi vào cùng thư mục mà không tuân thủ một cơ chế bảng tương thích.

Khi gặp các dấu hiệu này, cần xem lại nhu cầu và hợp đồng. Thêm một lớp mới thường không sửa được việc grain, khóa hoặc trách nhiệm chưa rõ.

## 14. Bài tập tự kiểm tra

### Bài 1: Xác định grain

Một nguồn gửi ba thông điệp cho cùng thanh toán: phiên bản 1, phiên bản 2 và một lần gửi lại phiên bản 2.

Nếu raw giữ mọi lần nhận, bảng phiên bản loại gửi lại và bảng hiện tại giữ phiên bản mới nhất, mỗi bảng có bao nhiêu dòng? Grain và khóa phù hợp của từng bảng là gì?

### Bài 2: Phát hiện lỗi phân vùng

Thanh toán thành công ngày 05/06 được nhận ngày 07/06. Pipeline đọc đúng thông điệp mới nhưng chỉ xây lại bảng tổng hợp của ngày 07/06.

Tại sao logic tăng dần chưa đúng? Cần truyền thông tin phạm vi nào từ lớp chuẩn hóa sang lớp nghiệp vụ?

### Bài 3: Đánh giá lớp “clean”

Một pipeline đổi mọi số tiền không đọc được thành 0 và bỏ mọi bản ghi thiếu đơn hàng ở thời điểm nhận. Bảng kết quả không có `NULL`, không còn lỗi kiểu và được gắn nhãn clean.

Những rủi ro nào bị che đi? Hãy đề xuất cách giữ lỗi, đếm ảnh hưởng và xử lý quan hệ đến muộn.

### Bài 4: Tính đúng chỉ tiêu

Dùng bộ dữ liệu xuyên suốt của bài. Một truy vấn cộng mọi dòng raw có `status = 'SUCCEEDED'`, sau đó trừ khoản hoàn 20000.

Tổng sai là bao nhiêu? Vì sao p1 phiên bản chờ không gây cộng thêm tiền trong truy vấn đó, nhưng p2 lại gây sai? Cần sửa ở lớp nào và kiểm tra gì?

### Bài 5: Công bố nhiều bảng

Bảng sự kiện đã cập nhật từ đầu vào mới nhưng bảng tổng hợp còn ở phiên bản trước. Hai bảng đều đọc được và từng bảng không có khóa trùng.

Có thể tuyên bố sản phẩm dữ liệu đã sẵn sàng chưa? Hãy mô tả một điều kiện hoặc cơ chế công bố giúp người dùng đọc tập đầu ra phù hợp cùng một phiên bản.

## 15. Gợi ý tự đối chiếu

**Bài 1:** Raw có 3 dòng, bảng phiên bản có 2, bảng hiện tại có 1. Raw có grain là lần tiếp nhận và cần ingest_id hoặc khóa tiếp nhận theo thiết kế. Bảng phiên bản có grain là phiên bản nguồn, khóa gồm phạm vi nguồn, payment_id và source_version. Bảng hiện tại có grain là thanh toán, khóa gồm phạm vi nguồn và payment_id. Phải kiểm tra nội dung cùng khóa phiên bản trước khi coi là gửi lại.

**Bài 2:** Phạm vi thay đổi mới được phát hiện theo ngày nhận, nhưng ảnh hưởng nghiệp vụ thuộc ngày 05/06. Cần xác định khóa và ngày nghiệp vụ bị ảnh hưởng để cập nhật hoặc tính lại đúng phân vùng. Nếu thay đổi sửa ngày cũ sang ngày mới, cần xử lý cả phạm vi cũ lẫn mới.

**Bài 3:** Giá trị sai bị biến thành số tiền hợp lệ giả, còn quan hệ đến muộn bị coi như không tồn tại. Cần cách ly hoặc đánh dấu với nguyên nhân, giữ khả năng truy vết và đếm phần thiếu; dùng quy tắc chờ hoặc đối soát lại cho quan hệ chưa đủ. Việc không có `NULL` không chứng minh tính đúng.

**Bài 4:** Raw cộng p1 100000, p2 hai lần tổng 400000 và p3 150000, được 650000; trừ 20000 còn **630000**, cao hơn kết quả đúng 430000 là 200000. p1 phiên bản chờ không qua bộ lọc, p2 bị gửi lại cùng phiên bản thành công nên được cộng hai lần. Cần chuẩn hóa danh tính phiên bản/sự kiện trước khi xây lớp nghiệp vụ, kiểm tra xung đột và khóa, rồi đối soát tiền theo grain đúng.

**Bài 5:** Chưa đủ bằng chứng cả sản phẩm sẵn sàng, vì người dùng có thể nhận chi tiết và tổng hợp không đồng bộ. Có thể chỉ công bố khi cả hai đạt kiểm tra và gắn với cùng phạm vi đầu vào/phiên bản sản phẩm, hoặc dùng cơ chế trỏ đến một tập phiên bản đã xác định. Khóa duy nhất của từng bảng không thay thế hợp đồng nhất quán giữa các bảng.

## 16. Ghi nhớ

Lớp thô giữ dữ kiện tiếp nhận và khả năng giải thích trong phạm vi được phép; lớp chuẩn hóa tạo biểu diễn nhất quán và quản lý chất lượng; lớp nghiệp vụ cung cấp đầu ra đúng mục đích với grain, định nghĩa và điều kiện công bố rõ ràng.

Thiết kế có ích khi mỗi lớp tạo một bảo đảm cụ thể, đồng thời giữ được đường xử lý dữ liệu trùng, muộn, sửa, xóa và backfill. Các bảo đảm đó quyết định cách dùng warehouse hoặc lakehouse, dbt, Spark, điều phối và DataOps; chúng không xuất hiện chỉ từ việc chia thư mục thành raw, clean và business.