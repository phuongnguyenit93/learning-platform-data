# Phân biệt bảng sự kiện giao dịch, ảnh chụp định kỳ và ảnh chụp tích lũy

## 1. Ba loại bảng fact giải quyết ba loại câu hỏi khác nhau

Khi xây hệ thống báo cáo phục vụ quyết định kinh doanh, một câu hỏi quan trọng hơn việc chọn biểu đồ là: **mỗi dòng dữ liệu trong bảng fact đại diện cho điều gì?** Nếu mô hình hóa sai đơn vị quan sát (*grain*), cùng một giao dịch có thể bị đếm nhiều lần, số đơn đang xử lý bị cộng dồn qua nhiều ngày, hoặc thời gian hoàn tất quy trình bị tính sai.

Trong mô hình dữ liệu phân tích của Business Intelligence (BI), ba dạng bảng fact phổ biến là:

| Loại fact | Một dòng đại diện cho | Câu hỏi điển hình | Cách dữ liệu thay đổi |
|---|---|---|---|
| **Bảng sự kiện giao dịch (transaction fact)** | Một sự kiện nghiệp vụ phát sinh tại một thời điểm, theo grain đã công bố | Hôm nay có bao nhiêu đơn mới, thanh toán, hoàn tiền hoặc lượt giao hàng? | Thường thêm sự kiện mới; có quy tắc khử trùng và xử lý điều chỉnh |
| **Ảnh chụp định kỳ (periodic snapshot fact)** | Trạng thái hoặc tổng hợp của một đối tượng/phân nhóm trong một kỳ chụp | Cuối mỗi ngày còn bao nhiêu đơn chưa giao, tồn kho là bao nhiêu? | Tạo một ảnh chụp cho mỗi kỳ; có thể tái lập phiên bản khi dữ liệu đến muộn |
| **Ảnh chụp tích lũy (accumulating snapshot fact)** | Một quy trình/case tồn tại qua nhiều bước, giữ các mốc đã đạt | Một đơn đi từ tạo đến thanh toán, xuất kho, giao hàng trong bao lâu? | Cập nhật cùng dòng khi quy trình tiến triển; cần lịch sử nếu muốn xem trạng thái tại quá khứ |

**Hai chữ “ảnh chụp” không có nghĩa giống nhau:** ảnh chụp định kỳ có nhiều dòng cho các thời điểm khác nhau; ảnh chụp tích lũy thường có **một dòng cho mỗi vòng đời quy trình**, rồi điền dần các mốc trong chính dòng đó.

Bài này thuộc chương **Mô hình dữ liệu**. Mục tiêu là lựa chọn đúng hạt dữ liệu và cấu trúc fact để chuẩn hóa chỉ số, kiểm tra số liệu, và thiết kế bảng điều khiển nhất quán trên Excel, Power BI, Tableau hoặc Looker.

## 2. Bắt đầu từ quy trình kinh doanh và grain

Giả sử một doanh nghiệp bán hàng trực tuyến có quy trình:

~~~mermaid
flowchart LR
    A["Tạo đơn"] --> B["Thanh toán"]
    B --> C["Xuất/gửi hàng"]
    C --> D["Giao thành công"]
    A -. "Có thể" .-> X["Hủy đơn"]
    B -. "Có thể" .-> Y["Hoàn tiền"]
~~~

Từ quy trình này có ít nhất ba nhóm câu hỏi:

1. **Dòng sự kiện (flow):** số đơn được tạo hoặc giao thành công trong ngày; số tiền thu theo ngày thanh toán.
2. **Tồn tại một thời điểm (stock):** số đơn chưa hoàn thành tại cuối ngày; tổng giá trị các đơn còn đang xử lý.
3. **Tiến độ vòng đời (lifecycle):** đơn nào đang kẹt ở bước nào, thời gian từ tạo đến thanh toán và từ thanh toán đến giao là bao lâu.

Lựa chọn fact phụ thuộc câu hỏi. Trước khi thiết kế, hãy ghi rõ:

- **Quy trình và sự kiện:** “tạo đơn”, “thu tiền”, “giao thành công” phải có quy tắc nghiệp vụ, không suy từ tên cột.
- **Grain cụ thể:** một đơn, một dòng sản phẩm, một lần thu tiền, một sự kiện thay đổi trạng thái hay một đơn tại một ngày? Hai grain khác nhau không nên trộn trong cùng một phép đếm.
- **Các chiều phân tích (dimensions):** ngày, kênh, cửa hàng, khách hàng, sản phẩm; chiều nào hợp lệ đối với fact nào?
- **Mốc thời gian:** ngày phát sinh, ngày ảnh chụp, các ngày chuyển bước; múi giờ và quy tắc chốt kỳ.
- **Phép đo (measure):** đếm sự kiện, số tiền phát sinh, số đang tồn, thời gian chờ; measure có cộng được theo chiều thời gian hay không?

Nếu mỗi đơn gồm nhiều sản phẩm, fact theo **dòng sản phẩm trong đơn** có thể phù hợp cho phân tích doanh thu theo hàng hóa, nhưng không nên dùng COUNT(*) trên bảng đó để báo “số đơn”. Nếu một đơn thanh toán thành hai đợt, fact **khoản thanh toán** lại khác grain với fact **đơn hàng**.

## 3. Transaction fact: ghi nhận từng sự kiện phát sinh

Một **transaction fact** lưu các hoạt động đã xảy ra ở grain xác định. Transaction ở đây nghĩa rộng: có thể là một lần nhấp, một dòng bán hàng, một lần thanh toán hoặc một thay đổi trạng thái. Nó không bắt buộc chỉ là giao dịch tiền tệ.

Ví dụ một fact sự kiện vòng đời đơn hàng có grain **một event_id duy nhất cho một sự kiện nghiệp vụ**:

| Trường | Ý nghĩa |
|---|---|
| event_id | Khóa duy nhất của sự kiện; chống xử lý lặp khi nguồn gửi lại. |
| order_id | Đơn mà sự kiện thuộc về; nhiều sự kiện có thể cùng order_id. |
| event_type | CREATED, PAID, SHIPPED, DELIVERED, CANCELED... theo danh mục chuẩn. |
| event_at_utc | Thời điểm sự kiện thực sự phát sinh, chuẩn hóa UTC. |
| business_date_key | Ngày kinh doanh đã xác định theo timezone và chính sách. |
| store_key, channel_key | Khóa các chiều áp dụng được với thời điểm/sự kiện. |
| payment_amount_vnd | Chỉ có ý nghĩa với sự kiện thanh toán nếu nghiệp vụ quy định như vậy. |
| ingested_at_utc, source_version | Thông tin phục vụ kiểm soát dữ liệu đến muộn và thay đổi. |

Ở grain này, **mỗi đơn thường có nhiều hàng**; vì vậy COUNT(*) trên cả bảng là **số sự kiện**, không phải số đơn. Muốn báo số đơn mới theo ngày, lọc event_type = CREATED và chỉ đếm một lần mỗi order_id theo hợp đồng dữ liệu. Muốn báo số tiền thu, chỉ tổng hợp giá trị **thực thu từ sự kiện thu tiền**, có quy tắc riêng cho hoàn/đảo giao dịch; không cộng giá trị đơn hàng lặp lại trên từng mốc CREATED, PAID, SHIPPED, DELIVERED.

**Ưu điểm:** giữ trình tự chi tiết, linh hoạt phân tích các biến cố, có thể tái dựng trạng thái quá khứ nếu nhật ký sự kiện đủ và tin cậy. **Hạn chế:** để trả lời “cuối ngày còn bao nhiêu đơn mở?” phải dựng lại trạng thái của từng đơn từ nhiều sự kiện; với dữ liệu lớn, phép dựng này tốn chi phí và phải giải quyết sự kiện đến muộn, gửi trùng, sửa/hủy.

### Điều chỉnh và idempotency

“Append-only” thường là định hướng hữu ích cho nhật ký sự kiện, nhưng không mặc nhiên đúng với mọi hệ thống nguồn. Nếu nguồn phát hành một sự kiện điều chỉnh, cần lưu quan hệ tới sự kiện gốc hoặc quy tắc trạng thái hiệu lực; nếu nguồn CDC gửi lại phiên bản cùng khóa, phải nhận diện đó là **bản gửi lặp** hay **thay đổi hợp lệ**. Sử dụng khóa sự kiện và version/checkpoint để pipeline có thể xử lý lại mà không làm tăng số tiền hay số lượng.

## 4. Periodic snapshot fact: chụp trạng thái tại các kỳ đều đặn

Một **periodic snapshot** chụp giá trị một chỉ số tại các mốc xác định, chẳng hạn cuối mỗi ngày, cuối tuần hoặc cuối tháng. Grain có thể là **một ngày × một cửa hàng** hoặc chi tiết hơn là **một ngày × một đơn**; hai thiết kế phục vụ các mức truy vấn khác nhau.

Ví dụ fact tồn đọng có grain **mỗi ngày kinh doanh × mỗi cửa hàng**, sau khi kết thúc ngày:

| Trường | Ý nghĩa |
|---|---|
| snapshot_date_key | Ngày kinh doanh mà trạng thái cuối ngày đại diện. |
| store_key | Cửa hàng hoặc đơn vị được chụp. |
| open_orders | Số đơn đã tạo nhưng chưa hoàn tất/hủy theo định nghĩa. |
| open_order_value_vnd | Tổng giá trị đơn còn mở tại mốc chụp; không đồng nghĩa tiền thu trong ngày. |
| outstanding_paid_orders | Số đơn đã thu tiền nhưng chưa giao; chỉ số tồn theo một điều kiện khác. |
| cutoff_at_utc, snapshot_version | Mốc dữ liệu và phiên bản chụp để kiểm toán. |

**Ưu điểm:** báo cáo tồn đọng, xu hướng dư nợ, số lượng đang xử lý rất nhanh; dễ tạo đường xu hướng theo ngày. **Hạn chế:** phải quản lý đầy đủ lịch chụp, chính sách ngày chưa có bản ghi, dữ liệu đến trễ và việc tính lại các kỳ đã khóa.

Khi thiếu một hàng ở ngày không có giao dịch, không được tự hiểu bằng 0 nếu điều đó chưa được hợp đồng dữ liệu quy định. Một snapshot trạng thái có thể vẫn phải ghi **0 đơn mở** vào ngày không còn tồn; thiếu snapshot cũng có thể là lỗi pipeline. Cần xác định quy tắc **dense snapshot** (mỗi kỳ có hàng kể cả 0) hoặc **sparse snapshot** (chỉ ghi khi có đối tượng) rồi áp dụng nhất quán.

### Vì sao snapshot không thể cộng số dư qua ngày?

Nếu 01/06 cuối ngày còn 2 đơn, 02/06 còn 3 đơn thì **2 + 3 = 5 không phải “5 đơn chưa giao trong hai ngày”**: có thể cùng một đơn xuất hiện trong cả hai ảnh. Tổng 5 ở đây mang nghĩa **5 đơn-ngày (order-days)** nếu việc tính đơn-ngày phù hợp mục tiêu phân tích. Để báo số còn tồn ở 02/06, chỉ lấy **3**; để báo bình quân tồn đọng trong hai ngày, dùng **(2 + 3) / 2 = 2,5 đơn** với giả định mỗi mốc ngày có trọng số như nhau.

Do đó, các số dư/tồn kho là **semi-additive measure**: thường cộng được qua các cửa hàng không trùng đối tượng **tại cùng một thời điểm**, nhưng không cộng đơn giản qua chiều ngày. Ngược lại, số đơn được tạo trong ngày là flow và thường có thể cộng theo các ngày không chồng lặp.

## 5. Accumulating snapshot fact: theo dõi tiến độ một vòng đời

Một **accumulating snapshot** lưu một hàng cho mỗi **case/process instance**, ví dụ một đơn, một hồ sơ vay, một yêu cầu tuyển dụng, hoặc một lần xử lý yêu cầu hỗ trợ. Hàng được tạo từ lúc bắt đầu quy trình và cập nhật khi các mốc kế tiếp xảy ra.

Với grain **một order_id cho một vòng đời đặt hàng**, bảng có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| order_id | Khóa grain của quy trình; nếu đơn có thể mở lại thành vòng đời khác, cần process_instance_id riêng. |
| created_at_utc | Mốc tạo đơn; thường không rỗng. |
| paid_at_utc | Mốc đạt bước thanh toán; NULL nếu chưa xảy ra hoặc không áp dụng. |
| shipped_at_utc | Mốc xuất/gửi hàng; có thể chưa có. |
| delivered_at_utc | Mốc hoàn tất giao; có thể chưa có. |
| canceled_at_utc | Mốc hủy; có thể là nhánh thay thế cho giao thành công. |
| current_stage | Trạng thái mới nhất theo thứ tự và quy tắc chuyển trạng thái. |
| order_net_value_vnd | Giá trị đơn theo định nghĩa đã chuẩn hóa; có thể cập nhật nếu giá trị đơn thay đổi. |
| last_updated_at_utc | Mốc cập nhật dữ liệu quy trình, không thay thế các mốc nghiệp vụ. |

Ví dụ, khi O202 mới tạo, các trường paid_at, shipped_at, delivered_at còn NULL. Sau khi thu tiền, hệ thống điền paid_at; sau khi gửi hàng, điền shipped_at. Một dòng có thể trả lời “đơn đã thanh toán nhưng chưa giao” nếu trạng thái được cập nhật chính xác, hay “từ thanh toán đến gửi hàng mất bao lâu” khi cả hai mốc tồn tại.

**Ưu điểm:** phân tích thời gian giữa các bước và số quy trình đang ở một trạng thái rất thuận tiện, ít phải tự nối các sự kiện. **Hạn chế quan trọng:** một bảng chỉ chứa **dòng hiện tại** không tái hiện được chính xác bức ảnh quá khứ sau khi trạng thái đã thay đổi. Nếu ngày 04/06 đơn đã giao, không thể lấy current_stage ngày 04/06 để kết luận rằng đơn đã giao ngay từ ngày 02/06.

Để phân tích **as-of quá khứ**, dùng transaction fact đủ lịch sử, snapshot định kỳ, hoặc lịch sử phiên bản của accumulating snapshot theo thời gian hiệu lực/hệ thống (SCD/history hoặc bảng phiên bản thích hợp). Một cột updated_at duy nhất **không tự tạo ra lịch sử**. Nếu có các bước lặp (giao thất bại rồi giao lại nhiều lần), cần chốt quy tắc lưu **lần đầu/lần cuối**, hoặc thiết kế bảng riêng cho các lần thử giao: không tự ghi đè một mốc rồi mất thông tin quan trọng.

## 6. Ví dụ xuyên suốt: ba đơn đi qua bốn ngày

Xét ba đơn hàng giả định của **một cửa hàng**, giá trị đơn cố định, không hủy, không hoàn tiền, không giao một phần và mỗi đơn chỉ có một vòng đời. Múi giờ báo cáo là **Asia/Ho_Chi_Minh**, ngày kinh doanh đổi lúc 00:00. Các ngày dưới đây là ngày sự kiện theo múi giờ đó; giả định dữ liệu đã được đối soát và đủ để chốt các ảnh cuối ngày.

| Đơn | Giá trị đơn (VND) | Tạo | Thanh toán | Gửi hàng | Giao thành công |
|---|---:|---|---|---|---|
| O201 | 400.000 | 01/06/2026 | 01/06 | 02/06 | 03/06 |
| O202 | 600.000 | 01/06/2026 | 02/06 | 04/06 | Chưa giao tính đến hết 04/06 |
| O203 | 200.000 | 02/06/2026 | 02/06 | 03/06 | 04/06 |

### 6.1. Biểu diễn bằng transaction fact

Mỗi mốc sinh một sự kiện riêng. Ví dụ bảng ghi **11 sự kiện** trong phạm vi 01–04/06:

| Ngày sự kiện | CREATED | PAID | SHIPPED | DELIVERED |
|---|---:|---:|---:|---:|
| 01/06 | 2 | 1 | 0 | 0 |
| 02/06 | 1 | 2 | 1 | 0 |
| 03/06 | 0 | 0 | 1 | 1 |
| 04/06 | 0 | 0 | 1 | 1 |
| **Tổng** | **3** | **3** | **3** | **2** |

**Tổng số sự kiện = 3 + 3 + 3 + 2 = 11**, nhưng chỉ có **3 đơn**. Muốn tính **số đơn tạo trong kỳ**, lọc CREATED rồi đếm theo order_id; muốn tính số giao thành công, dùng DELIVERED. Các loại sự kiện là **những mốc khác nhau của cùng đối tượng**, không phải 11 đơn khác nhau.

Trong ví dụ, số đơn đang mở cuối ngày (không hủy và chưa giao) có thể suy từ **dòng biến động**:

~~~text
OpenOrders(t)
  = OpenOrders(t-1)
  + CreatedOrders(t)
  - DeliveredOrders(t)
  - CanceledOrders(t)
~~~

Công thức chỉ đúng với quy tắc mở/đóng đã nêu và **không có mở lại, tái giao hoặc trạng thái đặc biệt**. Nếu thay đổi chính sách khi đơn được coi là “đóng”, cần sửa cách xác định dòng vào/ra tương ứng.

### 6.2. Biểu diễn bằng periodic snapshot fact

Chụp **cuối từng ngày**, chỉ số open_orders là đơn đã tạo nhưng chưa giao/hủy; open_order_value_vnd là tổng **giá trị đơn hiện còn mở**, không phải doanh thu thực thu:

| snapshot_date | open_orders | open_order_value_vnd | Những đơn đang mở |
|---|---:|---:|---|
| 01/06 | 2 | 1.000.000 | O201, O202 |
| 02/06 | 3 | 1.200.000 | O201, O202, O203 |
| 03/06 | 2 | 800.000 | O202, O203 |
| 04/06 | 1 | 600.000 | O202 |

Ví dụ, O201 được giao ngày 03/06 nên không còn trong snapshot cuối 03/06. Kết quả cần đọc đúng:

- **Tồn cuối ngày 04/06:** 1 đơn, giá trị 600.000 VND.
- **Tồn bình quân cuối ngày của bốn ngày:** (2 + 3 + 2 + 1) / 4 = **2 đơn**.
- **Tổng bốn ảnh chụp:** 2 + 3 + 2 + 1 = **8 đơn-ngày**, không phải 8 đơn khác nhau.
- **Tổng giá trị của bốn ảnh chụp:** 3.600.000 VND-ngày, **không phải doanh thu 3.600.000 VND**.

Nếu báo cáo muốn tính “số đơn từng xuất hiện trong backlog của bốn ngày”, phải lấy **distinct order_id** trên ảnh chi tiết hoặc lịch sử sự kiện; bảng snapshot đã tổng hợp theo cửa hàng **không đủ thông tin** để tính số đối tượng duy nhất.

### 6.3. Biểu diễn bằng accumulating snapshot fact

Tại thời điểm kết thúc **04/06**, mỗi đơn có một dòng chứa mốc đã đạt:

| order_id | created_date | paid_date | shipped_date | delivered_date | current_stage |
|---|---|---|---|---|---|
| O201 | 01/06 | 01/06 | 02/06 | 03/06 | DELIVERED |
| O202 | 01/06 | 02/06 | 04/06 | NULL | SHIPPED |
| O203 | 02/06 | 02/06 | 03/06 | 04/06 | DELIVERED |

Số đơn **đã giao tính đến cuối 04/06** là 2; đơn **đang chờ giao** là O202. Nếu xét thời gian theo **chênh lệch ngày lịch** (đơn vị ngày, chỉ để minh họa):

| Đơn | Tạo → thanh toán | Thanh toán → gửi hàng | Gửi hàng → giao |
|---|---:|---:|---:|
| O201 | 0 ngày | 1 ngày | 1 ngày |
| O202 | 1 ngày | 2 ngày | Chưa xác định vì chưa giao |
| O203 | 0 ngày | 1 ngày | 1 ngày |

Đối với SLA giao hàng thật, cần dùng **timestamp đầy đủ**, chọn rõ đơn vị giờ/ngày làm việc, lịch nghỉ và quy tắc ngoại lệ. Không được tính NULL “chưa giao” thành 0 giờ rồi đưa vào trung bình của những đơn đã giao; việc loại các đơn chưa hoàn tất khỏi chỉ số thời gian cũng cần nêu rõ để tránh **thiên lệch chỉ số**.

**Bài học quan trọng:** nếu truy vấn current_stage ở bảng accumulating snapshot vào ngày 04/06, sẽ có 2 đơn DELIVERED. Con số này **không phải** số đơn đã giao tại cuối ngày 02/06 (khi đó chưa có đơn nào giao). Muốn vẽ đúng đường backlog 01–04/06, dùng periodic snapshot hoặc sự kiện lịch sử được diễn giải theo thời điểm.

## 7. Chọn fact theo câu hỏi, measure và chiều thời gian

| Nhu cầu báo cáo | Loại fact ưu tiên | Measure đúng | Lưu ý |
|---|---|---|---|
| Số đơn mới theo từng ngày | Transaction fact CREATED hoặc fact ở grain một đơn với ngày tạo | COUNT DISTINCT order_id theo ngày tạo | Tránh đếm dòng hàng như đơn. |
| Tiền thực thu theo ngày thanh toán | Transaction fact ở grain một khoản thu | SUM tiền thu theo sự kiện/điều chỉnh hợp lệ | Không cộng lại giá trị đơn ở mọi trạng thái. |
| Backlog cuối mỗi ngày | Periodic snapshot | open_orders tại snapshot_date | Không SUM qua các ngày. |
| Backlog bình quân tháng | Periodic snapshot theo ngày nhất quán | AVG số dư ngày hoặc bình quân có trọng số phù hợp | Nêu chính sách ngày thiếu snapshot và trọng số. |
| Tồn theo cửa hàng tại một ngày | Periodic snapshot | SUM tồn giữa các cửa hàng không chồng lặp | Kiểm tra đơn được gán một cửa hàng duy nhất. |
| Thời gian giữa hai mốc vòng đời | Accumulating snapshot | DATEDIFF giữa các timestamp hợp lệ | Tách đơn chưa hoàn tất; nêu cách xử lý các lần thử lại. |
| Tỷ lệ giao đúng hạn theo ngày tạo | Accumulating snapshot + cohort ngày tạo, có dữ liệu đủ tuổi | Số đơn giao đúng hạn / số đơn đủ điều kiện | Cohort mới có thể chưa đủ thời gian để kết luận. |
| Trạng thái “as-of” một ngày quá khứ | Periodic snapshot hoặc lịch sử sự kiện/phiên bản | Trạng thái tại mốc chốt quá khứ | Không suy từ current_stage hiện tại. |

**Mức cộng được (additivity)** phải xác định cho từng measure:

- **Additive:** tiền thu theo các khoản thu không chồng lặp; số đơn mới theo các kỳ riêng biệt và phân khúc độc quyền.
- **Semi-additive:** dư nợ, tồn kho, backlog; có thể cộng qua chi nhánh tại **cùng ngày**, không SUM qua chiều thời gian.
- **Non-additive:** tỷ lệ chuyển đổi, tỷ lệ giao đúng hạn, thời gian trung bình, phần trăm lợi nhuận; phải tính lại từ tử số và mẫu số hoặc theo phương pháp phân vị/trọng số phù hợp.

Với tỷ lệ và giá trị trung bình, lưu **tử số, mẫu số hoặc các quan sát cơ sở** để tổng hợp chính xác. Trung bình của trung bình ngày không nhất thiết bằng trung bình trên tất cả đơn khi mỗi ngày có số lượng đơn khác nhau.

## 8. Lược đồ dữ liệu và cách kết nối an toàn

Một thiết kế gợi ý có thể gồm ba fact cùng dùng dimension Date, Store và các chiều nghiệp vụ, nhưng **quan hệ và grain khác nhau**:

~~~mermaid
flowchart TD
    D["DimDate"] --> E["FactOrderEvent\n1 dòng / event_id"]
    D --> P["FactDailyBacklog\n1 dòng / store + snapshot_date"]
    D -. "Các vai trò ngày" .-> A["FactOrderLifecycle\n1 dòng / order_id"]
    S["DimStore"] --> E
    S --> P
    S --> A
    O["DimOrder hoặc khóa suy biến order_id"] --> E
    O --> A
~~~

Trong bảng tích lũy, các ngày created_date, paid_date, shipped_date, delivered_date đóng vai trò **nhiều khóa ngày khác nhau**. Trong Power BI, một quan hệ ngày có thể là active còn các vai trò khác được kích hoạt bằng measure thích hợp (ví dụ USERELATIONSHIP khi mô hình yêu cầu). Trong Tableau/Looker, nên đặt tên rõ từng dimension ngày và dùng semantic layer tránh nhầm ngày lọc. Không nối trực tiếp các fact với nhau chỉ vì chúng cùng chứa store_key hoặc date_key: phép nối nhiều-nhiều có thể **nhân số hàng và số tiền**.

Lưu ý một số chiều có thể đổi thuộc tính theo thời gian, như cửa hàng đổi vùng hoặc sản phẩm đổi nhóm. Khi cần báo cáo theo phân loại **tại thời điểm giao dịch**, dùng khóa dimension có phiên bản/hiệu lực phù hợp (ví dụ SCD Type 2); nếu phân tích theo phân loại **hiện tại**, đó là một yêu cầu riêng và phải ghi rõ trên báo cáo. Snapshot ngày cũ không nên bị âm thầm “viết lại” theo một thuộc tính mới nếu báo cáo lịch sử yêu cầu giữ cách nhìn cũ.

### Ba lược đồ fact tối giản (minh họa)

~~~sql
-- Gợi ý cấu trúc PostgreSQL, chưa gồm toàn bộ dimension / constraint nghiệp vụ.
CREATE TABLE fact_order_event (
    event_id          text PRIMARY KEY,
    order_id          text NOT NULL,
    event_type        text NOT NULL,
    event_at_utc      timestamptz NOT NULL,
    business_date     date NOT NULL,
    store_key         bigint NOT NULL,
    payment_amount_vnd numeric(18,2),
    ingested_at_utc   timestamptz NOT NULL
);

CREATE TABLE fact_daily_backlog (
    snapshot_date        date NOT NULL,
    store_key            bigint NOT NULL,
    open_orders          bigint NOT NULL,
    open_order_value_vnd numeric(18,2) NOT NULL,
    cutoff_at_utc        timestamptz NOT NULL,
    snapshot_version     integer NOT NULL,
    PRIMARY KEY (snapshot_date, store_key, snapshot_version)
);

CREATE TABLE fact_order_lifecycle (
    order_id            text PRIMARY KEY,
    store_key           bigint NOT NULL,
    created_at_utc      timestamptz NOT NULL,
    paid_at_utc         timestamptz,
    shipped_at_utc      timestamptz,
    delivered_at_utc    timestamptz,
    canceled_at_utc     timestamptz,
    current_stage       text NOT NULL,
    order_net_value_vnd numeric(18,2),
    last_updated_at_utc timestamptz NOT NULL
);
~~~

Đây là thiết kế học tập. Khi đưa vào sản xuất, cần thêm kiểm tra khóa, bộ lọc nguồn, chuẩn timezone, quy tắc đơn nhiều lần thu/hoàn, chính sách lưu version, truy vết sự kiện và xác định store_key tại thời điểm phù hợp. Khóa chính của periodic snapshot chứa snapshot_version để **giữ nhiều bản chụp nếu có restatement**; khi báo cáo “bản mới nhất”, phải chọn **đúng một phiên bản đã duyệt** cho mỗi snapshot_date × store_key, tránh SUM qua tất cả phiên bản.

### Ví dụ SQL: dòng sự kiện và tồn cuối ngày

~~~sql
-- Số lần tạo đơn và giao thành công theo ngày sự kiện:
SELECT
    business_date,
    COUNT(*) FILTER (WHERE event_type = 'CREATED') AS orders_created,
    COUNT(*) FILTER (WHERE event_type = 'DELIVERED') AS orders_delivered
FROM fact_order_event
WHERE business_date >= DATE '2026-06-01'
  AND business_date < DATE '2026-06-05'
GROUP BY business_date
ORDER BY business_date;

-- Số tồn cuối ngày, mỗi cửa hàng chỉ lấy bản đã chọn để công bố:
-- Giả định snapshot_version = 1 là bản công bố trong ví dụ học tập.
SELECT
    snapshot_date,
    SUM(open_orders) AS open_orders_eod
FROM fact_daily_backlog
WHERE snapshot_date >= DATE '2026-06-01'
  AND snapshot_date < DATE '2026-06-05'
  AND snapshot_version = 1
GROUP BY snapshot_date
ORDER BY snapshot_date;
~~~

Câu SQL thứ nhất **giả định một sự kiện CREATED và một sự kiện DELIVERED hợp lệ cho mỗi đơn** theo luồng minh họa, đã loại bản gửi trùng. Nếu có nhiều lần thử giao hoặc sự kiện được gửi lại, cần khử trùng theo event_id và/hoặc quy tắc nghiệp vụ trước khi đếm. Câu thứ hai cộng các cửa hàng ở **cùng một ngày**; không lấy SUM trên toàn bộ bốn ngày để diễn giải thành số đơn hiện tại.

Một truy vấn trên accumulating snapshot phục vụ kiểm tra thời gian từ thanh toán đến gửi hàng:

~~~sql
SELECT
    order_id,
    EXTRACT(EPOCH FROM (shipped_at_utc - paid_at_utc)) / 3600.0
        AS paid_to_shipped_hours
FROM fact_order_lifecycle
WHERE paid_at_utc IS NOT NULL
  AND shipped_at_utc IS NOT NULL
  AND shipped_at_utc >= paid_at_utc;
~~~

Đây là **giờ thực trôi qua**, không phải số ngày lịch hoặc giờ làm việc. Cần tách riêng những đơn có mốc thiếu, mốc đảo thứ tự, đơn đang chờ giao và các trường hợp ngoại lệ để báo cáo SLA không bị lệch.

## 9. Nạp dữ liệu, cập nhật và đối soát giữa ba fact

Ba loại fact nên có **một lớp định nghĩa sự kiện và trạng thái được kiểm soát** để số liệu không mâu thuẫn:

1. **Nhận sự kiện:** lưu khóa sự kiện, order_id, event_type, event_at, ingested_at và nguồn gốc; xử lý gửi lặp, bản sửa và các sự kiện đến lệch thứ tự.
2. **Chuẩn hóa quy tắc nghiệp vụ:** khi nào đơn được coi là tạo, đã thu tiền, đang mở, giao xong hoặc hủy; các bước có thể quay lại không; trả hàng có mở lại một vòng đời mới không?
3. **Cập nhật accumulating snapshot:** dựa trên trạng thái/mốc hợp lệ theo khóa case; cập nhật idempotent và giữ lịch sử nếu cần as-of. Không quyết định thứ tự bằng ingested_at khi event_at và version đã cung cấp thứ tự nghiệp vụ khác.
4. **Tạo periodic snapshot:** chụp từ trạng thái nghiệp vụ tại cut-off cuối kỳ, đảm bảo mỗi ngày × đơn vị có đúng dữ liệu theo chính sách; lưu version và as-of cho mỗi lần công bố.
5. **Đối soát:** kiểm tra các đẳng thức flow-stock, số đơn duy nhất, số tiền theo nguồn thanh toán và tuổi dữ liệu; theo dõi sự kiện đến muộn để quyết định giữ bản đã chốt hay phát hành restatement.
6. **Công bố:** bảng điều khiển hiển thị tên chỉ số, ngày nghiệp vụ, as-of, trạng thái tạm tính/đã chốt và phiên bản nếu có thay đổi sau chốt.

### Các kiểm tra tính nhất quán cần có

| Kiểm tra | Kỳ vọng |
|---|---|
| Tính duy nhất event | event_id không trùng trong fact sự kiện theo hợp đồng, không nhân khi retry. |
| Tính duy nhất case | accumulating snapshot có một hàng trên process_instance_id đã định nghĩa. |
| Đúng mốc | delivered_at không trước created_at trừ khi có chứng cứ lỗi đồng hồ/nhập liệu cần xử lý. |
| Khớp tồn đầu/cuối | Tồn cuối = tồn đầu + dòng vào − dòng ra trong phạm vi đóng/mở nhất quán. |
| Tính đầy đủ snapshot | Có các kỳ/đơn vị phải có hàng theo lịch, kể cả số dư bằng 0 nếu áp dụng dense snapshot. |
| Không cộng phiên bản | Với kỳ đã điều chỉnh, dashboard chọn đúng snapshot_version đang có hiệu lực. |
| Khả năng tái hiện | Có thể giải thích tồn của ngày đã chốt bằng sự kiện, quy tắc và as-of của ngày đó. |
| Đối soát tiền | Giá trị đơn đang mở là số tồn; tiền thanh toán trong kỳ là dòng phát sinh; không tự so hai tổng như thể cùng chỉ số. |

**Dữ liệu đến muộn:** giả sử sự kiện DELIVERED xảy ra lúc 23:55 ngày 03/06 nhưng BI chỉ nhận sáng 05/06. Một snapshot 03/06 đã phát hành trước khi sự kiện đến có thể vẫn cho đơn đó là “mở”. Tổ chức phải có chính sách: giữ bản 03/06 đã khóa và ghi điều chỉnh được nhận diện, hoặc tính lại 03/06 thành một **phiên bản mới**. Không được âm thầm thay bảng lịch sử mà không cập nhật nhãn phiên bản, vì người dùng sẽ thấy số thay đổi dù ngày báo cáo không đổi.

Sự kiện và trạng thái cũng không thể thay thế cho **bản ghi kế toán** khi doanh thu được ghi nhận theo chính sách khác ngày thanh toán/giao hàng. Hãy xác định KPI là “tiền thu”, “doanh thu ghi nhận” hay “giá trị đơn” và chọn fact cùng thời điểm ghi nhận phù hợp.

## 10. Triển khai trong Excel, Power BI, Tableau và Looker

| Công cụ | Cách ứng dụng | Điểm cần kiểm tra |
|---|---|---|
| **Excel / Power Query** | Nạp fact theo grain rõ; PivotTable sự kiện theo ngày hoặc snapshot theo ngày; công thức tổng hợp riêng. | Pivot tồn cuối ngày không bật Grand Total theo ngày để diễn giải thành tồn thực tế; chọn đúng phiên bản. |
| **Power BI** | Mô hình sao với dimension dùng chung, measure flow và stock tách biệt; các vai trò ngày rõ ràng. | SUM backlog chỉ trong một mốc ngày; đa quan hệ ngày cho lifecycle không gây lọc nhầm. |
| **Tableau** | Tách trang dòng sự kiện, xu hướng tồn, vòng đời; chọn FIXED/LOD theo grain khi cần. | Tránh nhân fact qua join; bộ lọc và aggregation phù hợp từng measure. |
| **Looker** | Định nghĩa measure và dimension trong mô hình ngữ nghĩa, khai báo khóa chính/join cardinality chuẩn. | Không sinh fanout khi kết hợp sự kiện với snapshot; định nghĩa thời điểm và phiên bản nhất quán. |

Một dashboard quản lý đơn hàng có thể chia thành ba khối: **“Đơn tạo/giao trong ngày”** lấy event fact, **“Tồn cuối ngày”** lấy periodic snapshot, và **“Thời gian đi qua từng bước”** lấy accumulating snapshot. Trong tooltip hoặc tài liệu chỉ số, ghi rõ ba khối dùng hạt dữ liệu và phép đo khác nhau. Nếu đặt ba con số gần nhau, người xem vẫn cần biết chúng **không thể cộng trực tiếp** để ra tổng doanh thu hay tổng đơn.

## 11. Bài tập áp dụng và tự đối chiếu

Một doanh nghiệp theo dõi **đơn đang mở**: đơn được tính mở sau CREATED và đóng khi DELIVERED hoặc CANCELED. Không có đơn mở lại, tất cả sự kiện duy nhất, mỗi đơn chỉ đóng một lần; dữ liệu đã đầy đủ và cùng múi giờ. Cuối ngày **30/06** có **12 đơn mở**.

| Ngày | CREATED | DELIVERED | CANCELED | Giá trị đơn còn mở cuối ngày (VND) |
|---|---:|---:|---:|---:|
| 01/07 | 8 | 5 | 2 | 50.000.000 |
| 02/07 | 4 | 6 | 1 | 45.000.000 |

Một đơn khác, P901, tạo ngày 01/07, thanh toán ngày 01/07, gửi hàng ngày 02/07 và giao thành công ngày 04/07 (các mốc ở đây chỉ ghi ngày; chưa có giờ).

**Yêu cầu:**

1. Chọn loại fact để trả lời (a) số đơn tạo mỗi ngày; (b) tồn cuối ngày; (c) thời gian từ gửi đến giao của P901. Viết grain của mỗi fact.
2. Tính số đơn mở cuối 01/07 và 02/07.
3. Hai snapshot trên cho biết tồn bình quân cuối ngày là bao nhiêu? Vì sao không báo SUM open_orders là số đơn mở?
4. Có thể cộng 50 và 45 triệu thành “doanh thu hai ngày” không? Nêu dữ liệu cần có để xác định **tiền thu trong hai ngày**.
5. Tại cuối 02/07, có thể dùng bản accumulating snapshot **trạng thái hiện tại ngày 04/07** của P901 để kết luận P901 đã giao vào ngày 02/07 không?

### Đáp án tự đối chiếu

1. (a) **transaction fact**, grain một CREATED event hợp lệ hoặc một đơn với ngày tạo; (b) **periodic snapshot**, grain một ngày × đơn vị được báo cáo; (c) **accumulating snapshot**, grain một vòng đời P901, dùng shipped_at và delivered_at.
2. Cuối 01/07: \(12 + 8 - 5 - 2 = \mathbf{13}\) đơn. Cuối 02/07: \(13 + 4 - 6 - 1 = \mathbf{10}\) đơn.
3. Bình quân hai mốc cuối ngày: \((13 + 10)/2 = \mathbf{11{,}5}\) đơn. Tổng \(13+10=23\) là **23 đơn-ngày**, có thể tính lặp một đơn qua hai ngày; không có nghĩa 23 đơn khác nhau.
4. **Không.** 50 triệu và 45 triệu là **giá trị tồn tại các thời điểm chụp**; cộng chúng sẽ lặp giá trị của đơn còn mở qua nhiều ngày. Muốn xác định **tiền thu trong hai ngày**, cần các sự kiện thanh toán/hoàn, thời điểm ghi nhận và quy tắc cộng tiền hợp lệ.
5. **Không.** P901 chỉ giao ngày 04/07. Ngày 02/07 đơn mới đạt mốc gửi hàng; bản dòng hiện tại ngày 04/07 không thay thế trạng thái lịch sử. Theo chênh lệch **ngày lịch**, từ 02/07 tới 04/07 là **2 ngày**; tính SLA chính xác phải có giờ, timezone và lịch làm việc nếu cần.

## 12. Ghi nhớ khi chọn cấu trúc fact

Hãy bắt đầu bằng câu hỏi “**một dòng là gì?**” rồi hỏi “**đây là dòng phát sinh, số tồn tại một mốc, hay tiến độ một vòng đời?**”. Transaction fact phù hợp ghi sự kiện; periodic snapshot giúp đo trạng thái từng kỳ; accumulating snapshot giúp nhìn đường đi của từng case. Khi grain, thời gian, chính sách phiên bản và mức cộng được của measure được định nghĩa nhất quán, mô hình dữ liệu sẽ hỗ trợ báo cáo có thể đối soát và phục vụ quyết định kinh doanh đáng tin cậy.
