# Thiết kế mô hình cho dữ liệu sự kiện và dữ liệu tham chiếu

Một đơn hàng có thể được tạo, giao thành công rồi được hoàn tiền ở những thời điểm khác nhau. Mỗi sự kiện cho biết điều gì đã xảy ra. Để hiểu sự kiện, nền tảng còn cần dữ liệu như ý nghĩa mã trạng thái, phân loại dịch vụ và tiêu chuẩn thời gian giao hàng. Những dữ liệu đó đóng vai trò tham chiếu.

Nếu chỉ giữ trạng thái mới nhất, nhiều câu hỏi lịch sử không còn trả lời được. Nếu giữ sự kiện nhưng nối với bảng tham chiếu hiện tại cho mọi thời điểm, báo cáo quá khứ có thể bị thay đổi ngoài ý muốn. Thiết kế cần làm rõ danh tính, thời gian, phiên bản và cách kết hợp hai loại dữ liệu này.

Bài học đặt các quyết định đó trong mô hình warehouse hoặc lakehouse, phục vụ biến đổi theo lô hay liên tục bằng SQL, dbt, Spark và vận hành theo quy trình DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt sự kiện, trạng thái hiện tại, ảnh chụp và dữ liệu tham chiếu.
- Thiết kế khóa và grain cho thông điệp tiếp nhận, sự kiện hợp lệ và bảng trạng thái.
- Phân biệt thời điểm sự kiện, thời điểm tiếp nhận, thời điểm hiệu lực và thời điểm hệ thống biết một giá trị tham chiếu.
- Nối sự kiện với tham chiếu đúng phiên bản, đồng thời phát hiện tham chiếu thiếu hoặc chồng lấn.
- Xử lý gửi lại, dữ liệu muộn, thay đổi quy tắc, sửa sự kiện và backfill có truy vết.
- Kiểm tra số lượng, quan hệ, khoảng hiệu lực và chỉ tiêu nghiệp vụ trước khi công bố.

## 2. Hai loại dữ liệu trả lời hai loại câu hỏi

### 2.1. Sự kiện mô tả một điều đã xảy ra

Ví dụ:

```text
OrderCreated: một đơn đã được tạo
PaymentCaptured: một khoản tiền đã được thu
DeliveryCompleted: một lần giao đã hoàn tất
RefundSucceeded: một khoản hoàn đã thành công
```

Một sự kiện nên có tên và nội dung đủ rõ để người dùng hiểu hành động nghiệp vụ. Một bản ghi thay đổi trong cơ sở dữ liệu cũng có thể là đầu vào quan trọng, nhưng không tự đồng nghĩa với sự kiện nghiệp vụ.

Chẳng hạn, CDC ghi nhận cột `status` được cập nhật. Để diễn giải thành “tiền đã thu”, cần hợp đồng nguồn xác nhận ý nghĩa trạng thái, giao dịch liên quan và các tình huống sửa hoặc đảo. Không nên đặt tên nghiệp vụ mạnh hơn những gì nguồn thực sự bảo đảm.

### 2.2. Tham chiếu giúp diễn giải hoặc áp dụng quy tắc

Dữ liệu tham chiếu thường là các tập giá trị được quản lý như:

- Danh mục mã trạng thái và ý nghĩa của từng mã.
- Mã quốc gia, khu vực, tiền tệ hoặc đơn vị đo.
- Loại dịch vụ và tiêu chuẩn xử lý.
- Ánh xạ mã từ nhiều nguồn sang một nhóm dùng chung.
- Ngưỡng hoặc phân loại nghiệp vụ có phiên bản và chủ sở hữu.

Dữ liệu tham chiếu thường ít thay đổi hơn sự kiện, nhưng không nên giả định nó bất biến. Một mã có thể được thêm, đổi cách phân nhóm, hết hiệu lực hoặc có ý nghĩa khác ở nguồn khác.

### 2.3. Tham chiếu, master data và dimension không hoàn toàn đồng nghĩa

| Khái niệm | Vai trò chính | Ví dụ |
|---|---|---|
| Dữ liệu tham chiếu | Các mã, phân loại, ánh xạ hoặc quy tắc dùng để diễn giải | Mã loại dịch vụ và số giờ cam kết |
| Master data | Danh tính và thuộc tính của thực thể nghiệp vụ quan trọng | Khách hàng, sản phẩm, địa điểm |
| Dimension | Cách tổ chức thuộc tính mô tả phục vụ phân tích | Dimension khách hàng có lịch sử phiên bản |

Một tập tham chiếu có thể được hiện thực như một dimension. Một dimension có thể lấy từ master data. Các khái niệm giao nhau nhưng không nên dùng thay nhau đến mức bỏ qua trách nhiệm quản lý.

## 3. Phân biệt sự kiện với trạng thái và ảnh chụp

Một bảng sự kiện lưu các thay đổi có ý nghĩa theo thời gian. Bảng trạng thái hiện tại thường giữ một dòng cho mỗi thực thể. Bảng ảnh chụp ghi trạng thái tại những mốc quan sát đã định.

```text
Sự kiện của đơn O1:
08:00 CREATED
12:00 DELIVERED

Trạng thái hiện tại:
O1 → DELIVERED

Ảnh chụp lúc 10:00:
O1 → CREATED
```

Ba biểu diễn phục vụ ba kiểu câu hỏi. Không thể nhìn trạng thái `DELIVERED` hiện tại rồi suy ra chắc chắn lúc 10:00 trạng thái đã là gì nếu không có lịch sử thích hợp.

Mặt khác, một tập sự kiện không đầy đủ cũng không tự tái tạo được trạng thái. Cần biết trạng thái ban đầu, tính đầy đủ của chuỗi và quy tắc áp dụng thay đổi. Việc lưu nhiều thông điệp chưa đủ để tuyên bố đã có event sourcing cho hệ thống nghiệp vụ.

## 4. Bốn loại danh tính không nên gộp làm một

### 4.1. Danh tính thực thể

`order_id` định danh đơn hàng. Một đơn có nhiều sự kiện, nên `order_id` không phải khóa duy nhất của bảng sự kiện.

Trong nền tảng đa nguồn, khóa có thể phải gồm `(source_system, order_id)` hoặc một khóa tích hợp có quy tắc rõ. Hai nguồn cùng có đơn `1001` không tự chỉ cùng một đơn.

### 4.2. Danh tính sự kiện

`source_event_id` định danh một sự kiện theo bảo đảm của nguồn. Khóa hợp lệ có thể là `(source_system, source_event_id)` nếu nguồn chỉ bảo đảm duy nhất trong phạm vi hệ thống.

Nguồn gửi lại cùng sự kiện không nên làm chỉ tiêu nghiệp vụ tăng thêm. Nếu cùng event ID xuất hiện với hai nội dung khác nhau, cần coi đó là xung đột theo hợp đồng, không tùy ý chọn bản nhận sau.

### 4.3. Danh tính lần tiếp nhận

`ingest_id` hoặc định danh vị trí nguồn cho biết nền tảng nhận một thông điệp cụ thể. Hai lần nhận có thể cùng trỏ đến một sự kiện.

Giữ lịch sử lần nhận giúp điều tra phát lại và độ trễ. Nhưng nếu cộng trên grain lần nhận thay vì grain sự kiện, kết quả nghiệp vụ có thể bị nhân đôi.

### 4.4. Phiên bản hoặc thứ tự thực thể

Một `entity_version` tăng đáng tin theo đơn có thể xác định thứ tự thay đổi của đơn. Nó khác với event ID và thời điểm nhận.

Không dùng thứ tự từ điển của một UUID hoặc thời điểm tiếp nhận làm thứ tự nghiệp vụ nếu nguồn không bảo đảm. Với nhiều kênh sự kiện hoặc nhiều hệ thống cùng sửa một thực thể, có thể cần quy tắc phối hợp phức tạp hơn một số phiên bản.

## 5. Schema nền tảng cho dữ liệu sự kiện

Một cấu trúc tham khảo:

```text
fct_order_event
- source_system
- source_event_id
- order_id
- entity_version nếu nguồn cung cấp và có ý nghĩa
- event_type hoặc status_code
- event_time
- source_commit_time nếu có
- first_available_at
- schema_version
- payload hoặc các thuộc tính đã chuẩn hóa cần thiết
- source_position hoặc thông tin provenance thích hợp
```

Grain là một sự kiện hợp lệ đã được nhận diện theo hợp đồng. Không phải mọi cột trên đều bắt buộc cho mọi nguồn; những bảo đảm bị thiếu phải được ghi rõ.

### 5.1. Envelope chung và nội dung theo loại sự kiện

Các trường như nguồn, ID, loại và thời gian tạo thành phần bao dùng chung. Nội dung nghiệp vụ có thể khác nhau:

```text
PaymentCaptured → payment_id, order_id, amount, currency
DeliveryCompleted → delivery_id, order_id, delivered_at
RefundSucceeded → refund_id, payment_id, refunded_amount, currency
```

Có thể dùng bảng theo nhóm sự kiện hoặc cấu trúc lồng có schema. Một bảng cực rộng với hàng trăm cột phần lớn rỗng có thể khó kiểm tra; một cột payload hoàn toàn tự do lại đẩy việc hiểu schema sang mọi người dùng. Quyết định cần dựa vào tần suất sử dụng, độ ổn định và khả năng engine.

### 5.2. Sự kiện cần những mốc thời gian nào?

| Mốc | Câu hỏi trả lời |
|---|---|
| `event_time` | Nghiệp vụ được cho là đã xảy ra lúc nào? |
| `source_commit_time` | Nguồn cam kết hoặc công bố thay đổi lúc nào? |
| `ingested_at` | Một lần nhận tại nền tảng diễn ra lúc nào? |
| `first_available_at` | Sự kiện chuẩn hóa lần đầu đủ điều kiện để dùng ở lớp đang xét lúc nào? |

`first_available_at` không tự là lúc người dùng cuối nhìn thấy báo cáo. Bảng phục vụ có thể còn bước kiểm tra và công bố. Muốn tái hiện một quyết định quá khứ, phải chọn mốc khả dụng phù hợp với chính đường phục vụ đó.

Thời gian nên có kiểu, đơn vị và múi giờ rõ. Một chuỗi `2026-05-01 08:00:00` không tự cho biết nó biểu diễn giờ của khu vực nào.

## 6. Mô hình dữ liệu tham chiếu có phiên bản

### 6.1. Khóa tham chiếu cần phạm vi

Một bảng mã có thể dùng:

```text
ref_delivery_status
- source_system
- status_code
- status_label
- status_group
- is_terminal
- owner
```

Mã `C` ở một nguồn có thể là `CREATED`, ở nguồn khác là `CANCELLED`. Cần đưa namespace nguồn vào khóa hoặc có một lớp ánh xạ được quản lý.

Không tái sử dụng một mã cũ cho ý nghĩa mới mà không có phiên bản hoặc thời gian hiệu lực nếu cần đọc đúng lịch sử.

### 6.2. Phiên bản nội dung và khoảng hiệu lực

Một bảng quy tắc theo thời gian có thể là:

```text
ref_service_standard
- reference_version_key: khóa của một phiên bản tham chiếu
- service_code
- valid_from
- valid_to
- max_delivery_hours
- recorded_at
- owner
```

`valid_from`/`valid_to` thể hiện quy tắc có hiệu lực trong nghiệp vụ khi nào. Dùng khoảng nửa mở `[valid_from, valid_to)`: bao gồm đầu và không bao gồm cuối. `valid_to IS NULL` có thể biểu thị chưa có mốc kết thúc theo hợp đồng.

`recorded_at` cho biết lúc phiên bản được ghi nhận ở nền tảng. Nó không tự tạo đủ mô hình hai trục thời gian nếu sau này một hiệu chỉnh ghi đè lịch sử đã biết.

### 6.3. Ba cách sử dụng tham chiếu cần phân biệt

| Cách nhìn | Câu hỏi | Yêu cầu mô hình |
|---|---|---|
| Hiện tại | Dùng phân loại đang áp dụng hôm nay để nhìn dữ liệu? | Bản hiện tại có thẩm quyền và ý nghĩa được công bố |
| Theo hiệu lực nghiệp vụ | Quy tắc nào áp dụng tại thời điểm sự kiện hoặc giao dịch? | Lịch sử khoảng hiệu lực và quy tắc chọn thời điểm |
| Theo thông tin đã biết lúc đó | Tại lúc ra quyết định, hệ thống thật sự có quy tắc nào? | Lịch sử khả dụng/ghi nhận, phiên bản sửa và cách tái hiện phù hợp |

Một báo cáo mô tả quá khứ có thể dùng lịch sử đã hiệu chỉnh đầy đủ. Một đánh giá mô hình hoặc quyết định quá khứ lại có thể cần giới hạn theo những gì đã biết lúc đó. Hai đầu ra không tự phải giống nhau.

### 6.4. Không để khoảng chồng lấn âm thầm nhân sự kiện

Với một `service_code`, nếu có hai phiên bản cùng hiệu lực tại thời điểm được chọn, join khoảng thời gian có thể trả hai dòng cho một sự kiện.

Cần kiểm tra:

- `valid_to > valid_from` khi có mốc kết thúc.
- Không chồng lấn trong phạm vi khóa và kiểu lịch sử đang dùng.
- Có hoặc không được phép có khoảng trống, theo hợp đồng.
- Có tối đa một phiên bản hiện hành theo định nghĩa tương ứng.
- Mã và phiên bản có chủ sở hữu, lý do thay đổi và thời điểm công bố.

Nếu dùng mô hình hai trục thời gian để giữ cả phiên bản đã biết, điều kiện duy nhất phải xét thêm trục hệ thống; không áp dụng kiểm tra chồng lấn của bảng một trục một cách máy móc.

## 7. Chọn thời điểm nào để nối sự kiện với tham chiếu?

Quy tắc thời gian phải xuất phát từ nghiệp vụ. Tiêu chuẩn giao hàng có thể được chốt lúc đơn được tạo; một quy tắc khác có thể được chốt lúc dịch vụ được xác nhận. Không mặc định dùng thời điểm giao thành công chỉ vì đó là dòng cần báo cáo.

Ba cách phổ biến:

1. **Gắn phiên bản tại lúc xử lý:** lưu khóa phiên bản tham chiếu đã dùng cùng kết quả. Cách này hỗ trợ truy vết quyết định đã phát ra.
2. **Nối theo hiệu lực khi tính lại:** chọn phiên bản theo thời điểm nghiệp vụ được quy định. Cần giữ lịch sử đầy đủ và kiểm soát hiệu chỉnh.
3. **Nối bản hiện tại có chủ đích:** phục vụ cách nhìn hiện tại, nhưng phải ghi rõ báo cáo lịch sử có thể đổi phân loại khi tham chiếu đổi.

Có thể cần nhiều đầu ra để phục vụ những câu hỏi khác nhau. Tránh dùng một cột tên mơ hồ như `service_group` cho cả nhóm tại lúc giao dịch và nhóm hiện tại.

## 8. Tình huống xuyên suốt: đánh giá thời gian giao hàng

Đây là tình huống học tập giả định. Mọi timestamp dùng cùng múi giờ **Asia/Ho_Chi_Minh**, năm **2026**. Mỗi đơn có đúng một sự kiện tạo; đơn giao thành công có đúng một sự kiện giao. Không có giao lại, đảo trạng thái hoặc sửa sự kiện trong bộ chuẩn này.

### 8.1. Các lần nhận nguồn

| ingest_id | event_id | order_id | entity_version | status_code | event_time | ingested_at |
|---|---|---|---:|---|---|---|
| I1 | E1 | O1 | 1 | CREATED | 01/05 08:00 | 01/05 08:01 |
| I2 | E2 | O1 | 2 | DELIVERED | 01/05 12:00 | 01/05 12:01 |
| I3 | E2 | O1 | 2 | DELIVERED | 01/05 12:00 | 01/05 12:02 |
| I4 | E3 | O2 | 1 | CREATED | 01/05 09:00 | 01/05 09:01 |
| I5 | E4 | O2 | 2 | DELIVERED | 02/05 10:00 | 03/05 08:00 |
| I6 | E5 | O3 | 1 | CREATED | 02/05 09:00 | 02/05 09:01 |
| I7 | E6 | O3 | 2 | CANCELLED | 02/05 09:10 | 02/05 09:11 |

Giả sử tất cả thuộc nguồn `SHOP_A`, các sự kiện tạo đều mang `service_code = 'FAST'`. I2 và I3 có cùng nội dung nghiệp vụ và event ID, chỉ khác metadata lần nhận.

Trong dữ liệu triển khai, ghi ngày và timestamp đầy đủ. `entity_version` được nguồn bảo đảm tăng theo đơn; không suy ra bảo đảm đó từ các con số mẫu.

### 8.2. Tham chiếu trạng thái

| status_code | status_group | is_terminal |
|---|---|---|
| CREATED | OPEN | false |
| DELIVERED | SUCCESS | true |
| CANCELLED | CANCELLED | true |

Bài này giả định ý nghĩa ba mã ổn định trong phạm vi thời gian xét. `is_terminal` mô tả quy tắc của bài, không có nghĩa mọi quy trình thực tế đều không thể có sự kiện sau giao thành công.

### 8.3. Tham chiếu tiêu chuẩn dịch vụ

| reference_version_key | service_code | valid_from | valid_to | max_delivery_hours | recorded_at |
|---|---|---|---|---:|---|
| R1 | FAST | 01/05 00:00 | 02/05 00:00 | 24 | 30/04 15:00 |
| R2 | FAST | 02/05 00:00 | NULL | 36 | 02/05 06:00 |

R2 có hiệu lực từ đầu ngày 02/05 nhưng chỉ được ghi vào nền tảng lúc 06:00. Trong bộ chuẩn, O3 được tạo lúc 09:00 nên quy tắc này đã có trước lúc tạo.

Hợp đồng chỉ tiêu:

- Mốc bắt đầu là thời điểm `CREATED` của đơn.
- Mốc kết thúc là thời điểm `DELIVERED`.
- Tiêu chuẩn áp dụng theo `service_code` và **thời điểm tạo đơn**.
- Giao đúng hạn nếu thời gian từ tạo đến giao không vượt số giờ của tiêu chuẩn.
- Tỷ lệ đúng hạn của bài được tính trên các đơn đã giao đủ dữ kiện; đơn hủy không thuộc mẫu số này.
- Phải theo dõi riêng số đơn mở hoặc thiếu dữ kiện, không coi chỉ tiêu của tập đã giao là tỷ lệ hoàn thành của toàn bộ đơn.

Nếu một tổ chức đánh giá theo ngày hẹn hoặc thời gian làm việc thay vì giờ liên tục, cần thay hợp đồng và phép tính tương ứng. Bài này dùng giờ liên tục.

### 8.4. Các lớp sau tiếp nhận

| Đầu ra | Grain | Số dòng sau khi đủ bộ dữ liệu |
|---|---|---:|
| Lịch sử lần nhận | Một lần nhận nguồn | 7 |
| Sự kiện hợp lệ duy nhất | Một event ID trong nguồn | 6 |
| Trạng thái hiện tại | Một đơn trong nguồn | 3 |
| Kết quả thời gian giao | Một đơn đã giao đủ dữ kiện | 2 |

Trạng thái hiện tại là O1 `DELIVERED`, O2 `DELIVERED`, O3 `CANCELLED`, sau khi I5 đã được xử lý. Trước khi E4 đến, trạng thái O2 ở nền tảng chưa thể phản ánh sự kiện giao bị trễ.

### 8.5. Kết quả đúng

| Đơn | Tạo | Giao | Giờ thực tế | Phiên bản chuẩn | Giờ cho phép | Đúng hạn? |
|---|---|---|---:|---|---:|---|
| O1 | 01/05 08:00 | 01/05 12:00 | 4 | R1 | 24 | Có |
| O2 | 01/05 09:00 | 02/05 10:00 | 25 | R1 | 24 | Không |

O2 giao vào ngày 02/05 nhưng vẫn dùng R1 vì tiêu chuẩn chốt theo ngày giờ tạo. Nếu nối R2 theo lúc giao, O2 sẽ bị coi đúng hạn với mức 36 giờ, trái hợp đồng.

Có một trong hai đơn đã giao đúng hạn, nên tỷ lệ là **50%**. O3 bị hủy không được cộng vào hai đơn đã giao. Muốn đánh giá tỷ lệ giao trên toàn bộ đơn tạo, cần một chỉ tiêu khác, phạm vi quan sát và quy tắc cho các đơn chưa kết thúc.

## 9. SQL minh họa nối theo khoảng hiệu lực

Các ví dụ dùng cú pháp gần PostgreSQL. Với Spark SQL hoặc engine khác, cần thay cú pháp timestamp/interval thích hợp và kiểm chứng cùng ngữ nghĩa.

Giả sử `order_events` đã chứa sáu sự kiện duy nhất, không có xung đột khóa, theo schema phần trước. `service_code` được lấy từ sự kiện tạo. Bảng `service_standards` có các cột đã mô tả, dùng timestamp đầy đủ.

### 9.1. Tạo mốc ở grain đơn

```sql
WITH order_milestones AS (
    SELECT
        source_system,
        order_id,
        MAX(CASE
            WHEN status_code = 'CREATED' THEN event_time
        END) AS created_at,
        MAX(CASE
            WHEN status_code = 'DELIVERED' THEN event_time
        END) AS delivered_at,
        MAX(CASE
            WHEN status_code = 'CREATED' THEN service_code
        END) AS service_code
    FROM order_events
    GROUP BY source_system, order_id
)
SELECT *
FROM order_milestones
ORDER BY source_system, order_id;
```

`MAX` ở đây chỉ gom giá trị duy nhất đã được bảo đảm cho từng loại mốc trong bài. Nó không giải quyết trường hợp có nhiều lần giao, giao lại hoặc nhiều giá trị service khác nhau.

Cần kiểm tra số sự kiện tạo/giao theo đơn trước khi dùng mô hình. Khi nguồn có nhiều attempt, có thể cần grain một lần giao và quy tắc chọn attempt thành công, thay vì tùy tiện lấy thời điểm lớn nhất.

### 9.2. Chọn tham chiếu và phân loại

```sql
WITH order_milestones AS (
    SELECT
        source_system,
        order_id,
        MAX(CASE
            WHEN status_code = 'CREATED' THEN event_time
        END) AS created_at,
        MAX(CASE
            WHEN status_code = 'DELIVERED' THEN event_time
        END) AS delivered_at,
        MAX(CASE
            WHEN status_code = 'CREATED' THEN service_code
        END) AS service_code
    FROM order_events
    GROUP BY source_system, order_id
),
matched AS (
    SELECT
        m.source_system,
        m.order_id,
        m.created_at,
        m.delivered_at,
        r.reference_version_key,
        r.max_delivery_hours
    FROM order_milestones AS m
    LEFT JOIN service_standards AS r
        ON r.service_code = m.service_code
       AND m.created_at >= r.valid_from
       AND (m.created_at < r.valid_to OR r.valid_to IS NULL)
    WHERE m.created_at IS NOT NULL
      AND m.delivered_at IS NOT NULL
)
SELECT
    source_system,
    order_id,
    created_at,
    delivered_at,
    reference_version_key,
    max_delivery_hours,
    CASE
        WHEN reference_version_key IS NULL THEN 'REFERENCE_MISSING'
        WHEN delivered_at < created_at THEN 'INVALID_TIME_ORDER'
        WHEN delivered_at <= created_at
             + max_delivery_hours * INTERVAL '1 hour'
        THEN 'ON_TIME'
        ELSE 'LATE'
    END AS delivery_result
FROM matched
ORDER BY source_system, order_id;
```

Dùng left join để tham chiếu thiếu còn xuất hiện trong kết quả kiểm tra. Inner join có thể làm đơn thiếu tham chiếu biến mất và khiến tỷ lệ nhìn tốt hơn.

Truy vấn vẫn cần kiểm tra rằng mỗi đơn chỉ khớp một phiên bản. Nếu khoảng tham chiếu chồng lấn, nó có thể tạo nhiều dòng dù phép join viết đúng theo công thức.

Đối với đầu ra công bố, trạng thái thiếu tham chiếu hoặc thứ tự thời gian sai phải được xử lý theo hợp đồng. Không tự gán `LATE` hoặc loại khỏi mẫu số mà không thông báo. Chỉ tiêu 50% của bộ chuẩn dựa trên hai đơn đủ điều kiện và không có lỗi tham chiếu.

## 10. Tham chiếu đến muộn và hiệu chỉnh hồi tố

### 10.1. Sự kiện có thể đến trước mã tham chiếu

Một mã dịch vụ mới xuất hiện ở nguồn nhưng danh mục chưa được chuyển sang nền tảng. Có thể:

- Giữ sự kiện và đánh dấu chưa diễn giải được.
- Cách ly đầu ra phụ thuộc mã đó.
- Dùng một thành viên “chưa biết” cho mục đích phân tích được cho phép, đồng thời giữ mã nguồn và số lượng ảnh hưởng.
- Xử lý lại sau khi tham chiếu có sẵn.

Không tự ánh xạ mã lạ về mã phổ biến nhất hoặc mặc định là thành công. “Chưa biết” là trạng thái dữ liệu, không phải giá trị nghiệp vụ được đoán.

### 10.2. Hiệu lực nghiệp vụ có thể trước lúc ghi nhận

Trong ví dụ, R2 hiệu lực lúc 00:00 nhưng được ghi lúc 06:00. Nếu có một quyết định lúc 02:00, lịch sử hoàn chỉnh sau này và thông tin đã biết lúc 02:00 có thể cho hai bối cảnh khác nhau.

Muốn tái hiện quyết định thực sự, một cách là lưu khóa phiên bản/quy tắc đã dùng cùng nhật ký quyết định. Nếu cần truy vấn linh hoạt toàn bộ lịch sử “hệ thống biết gì tại thời điểm nào”, có thể cần mô hình hai trục thời gian: hiệu lực nghiệp vụ và hiệu lực ghi nhận ở hệ thống.

Chỉ thêm `recorded_at` vào một bảng rồi ghi đè mọi bản cũ không giữ được lịch sử đã biết. Cần thiết kế phiên bản sửa, khoảng thời gian hệ thống hoặc một nhật ký thay đổi đủ để tái dựng.

### 10.3. Đổi quy tắc không đồng nghĩa áp dụng lại cho mọi quá khứ

Một thay đổi có thể là:

- Quy tắc mới áp dụng từ tương lai.
- Sửa mô tả nhưng không đổi phân loại.
- Sửa lỗi tham chiếu có hiệu lực trong quá khứ.
- Thay cách nhìn báo cáo hiện tại lên lịch sử.

Mỗi loại có phạm vi tính lại khác nhau. Cần người sở hữu xác nhận, lưu phiên bản và biết báo cáo nào bị ảnh hưởng. Không cập nhật toàn bộ lịch sử chỉ vì dòng hiện tại trong file danh mục đã đổi.

## 11. Sửa sự kiện và giữ dấu vết

### 11.1. “Sự kiện bất biến” cần một hợp đồng cụ thể

Ở mức mô hình, thường nên tránh âm thầm sửa một sự kiện đã công bố mà không có dấu vết. Nguồn có thể phát sự kiện hiệu chỉnh, phiên bản thay thế hoặc thao tác bù theo quy trình nghiệp vụ.

Ví dụ, hoàn tiền là một sự kiện mới về dòng tiền, không phải lý do xóa dấu vết thanh toán gốc. Ngược lại, một timestamp bị nhập sai có thể cần hiệu chỉnh dữ kiện. Hai trường hợp không nên dùng cùng một quy tắc.

Cần xác định:

- Sự kiện nào thay thế hoặc bù cho sự kiện nào?
- Khóa và phiên bản sửa là gì?
- Đầu ra dùng sự thật hiện đã hiệu chỉnh hay giữ nguyên quyết định từng phát ra?
- Những kỳ nào phải tính lại và công bố điều chỉnh?

### 11.2. Bất biến logic không loại bỏ nghĩa vụ vòng đời

Dữ liệu có thể cần xóa, giảm trường hoặc giới hạn lưu theo chính sách áp dụng. Lịch sử nghiệp vụ không tự cho phép giữ mọi thông tin cá nhân mãi mãi.

Có thể tách định danh hạn chế khỏi dữ kiện cần giữ, tùy mục đích và khả năng liên kết. Những quyết định đó cần được thiết kế cùng bảo mật và quản trị; không tự coi băm một mã là đã ẩn danh đầy đủ.

### 11.3. Backfill phải có phiên bản quy tắc

Khi xây lại chỉ tiêu, ghi đầu vào, phạm vi, code và tham chiếu đã dùng. Backfill theo quy tắc lịch sử khác với tính lại toàn bộ bằng quy tắc hiện tại.

Cũng cần ngăn dữ liệu đã xử lý xóa quay lại từ raw hoặc bản sao cũ. Lineage và thông tin vòng đời là một phần của khả năng tái xử lý, không chỉ là tài liệu đi kèm.

## 12. Tổ chức bảng sự kiện và tham chiếu theo tải

### 12.1. Sự kiện thường lớn, tham chiếu thường nhỏ hơn nhưng không luôn nhỏ

Bảng sự kiện có thể được tổ chức theo thời điểm nghiệp vụ hoặc thời điểm tiếp nhận tùy lớp và cách đọc. Raw thường thuận tiện khi đọc những lần nhận mới; fact nghiệp vụ có thể cần cách tổ chức theo ngày sự kiện.

Một sự kiện đến muộn có thể ảnh hưởng phân vùng nghiệp vụ cũ. Tác vụ chỉ đọc dữ liệu nhận hôm nay vẫn phải biết kỳ đầu ra nào cần cập nhật.

Dữ liệu tham chiếu thường có ít dòng hơn, nhưng lịch sử nhiều phiên bản và nhiều namespace có thể tăng đáng kể. Không bật cơ chế broadcast trong Spark chỉ vì tên bảng bắt đầu bằng `ref_`; cần xét kích thước thực, bộ nhớ và kế hoạch.

### 12.2. Lookup hiện tại và range join có chi phí khác nhau

Nối theo khóa hiện tại đơn giản hơn nối theo khóa và khoảng hiệu lực. Cần thống kê, tổ chức dữ liệu và engine phù hợp, đồng thời bảo vệ tính duy nhất của kết quả.

Có thể gắn `reference_version_key` vào fact hoặc đầu ra dẫn xuất để giảm việc lặp lại range join. Cách này chuyển một phần trách nhiệm sang bước xác định phiên bản và quản lý khi tham chiếu được hiệu chỉnh.

### 12.3. Không nhúng toàn bộ tham chiếu vào mọi sự kiện một cách tự động

Lưu ảnh chụp một số thuộc tính tại lúc ra quyết định có thể cần cho kiểm toán. Nhưng sao chép mọi cột tham chiếu vào hàng tỷ sự kiện làm tăng dung lượng, phạm vi cập nhật và rủi ro lệch.

Chọn có chủ đích giữa khóa phiên bản, thuộc tính lịch sử cần giữ và lookup khi đọc. Các cột sao chép phải nói rõ đó là giá trị lúc quyết định hay giá trị hiện tại.

## 13. Kiểm tra và vận hành

| Phạm vi | Kiểm tra cần xem xét | Lỗi được phát hiện |
|---|---|---|
| Tiếp nhận | Vị trí nguồn, manifest, số lần nhận, schema | Bỏ sót nguồn, phát lại không được theo dõi |
| Danh tính sự kiện | Khóa duy nhất, nội dung cùng event ID | Gửi lại bị tính hai lần, xung đột sự kiện |
| Chuỗi thực thể | Phiên bản, trạng thái, mốc bắt buộc | Bản cũ ghi đè bản mới, thiếu sự kiện tạo |
| Tham chiếu | Khóa, khoảng hiệu lực, chủ sở hữu | Mã lặp, chồng lấn, lịch sử không được giải thích |
| Phép nối | Không khớp, khớp nhiều, số dòng trước/sau | Sự kiện mất khỏi kết quả hoặc bị nhân |
| Nghiệp vụ | Mốc thời gian, mẫu số, quy tắc áp dụng | Giao âm thời gian, chọn sai chuẩn, tỷ lệ gây hiểu nhầm |
| Công bố | Độ mới, độ bao phủ, quyền và phiên bản | Dữ liệu chưa đủ nhưng bị gắn nhãn hoàn tất |
| Phục hồi | Retry, backfill, xóa và khôi phục | Nhân dữ liệu hoặc tái tạo bản đã bị loại theo chính sách |

Với dbt, có thể tổ chức mô hình sự kiện chuẩn hóa, trạng thái và chỉ tiêu theo phụ thuộc, cùng các phép kiểm tra phù hợp. Một danh mục nhỏ ổn định có thể được quản lý như dữ liệu có phiên bản trong quy trình phát triển; danh mục lớn, cập nhật thường xuyên hoặc có quyền hạn chế cần cơ chế quản lý phù hợp hơn. Không đặt thông tin nhạy cảm vào tệp nguồn chỉ vì gọi nó là dữ liệu tham chiếu.

Với Spark, giữ schema, khóa và chính sách dữ liệu muộn rõ ràng. Khi xử lý liên tục, watermark hoặc thời hạn lưu trạng thái không tự chứng minh đã nhận đủ mọi sự kiện. Cần đối soát và chính sách cho phần đến ngoài giới hạn.

Trong DataOps, thay đổi tham chiếu có thể làm đổi kết quả như thay đổi code. Vì vậy cần phiên bản, chủ sở hữu, kiểm tra ảnh hưởng và kế hoạch công bố. Lineage nên liên kết được chỉ tiêu với các sự kiện, phạm vi xử lý và phiên bản tham chiếu có liên quan.

## 14. Bài tập tự kiểm tra

### Bài 1: Đếm đúng grain

Dùng bộ dữ liệu bảy lần nhận của bài. Nếu cộng số sự kiện `DELIVERED` trực tiếp trên bảng lần nhận, có bao nhiêu dòng? Sau xử lý gửi lại, có bao nhiêu sự kiện giao thật? Vì sao không dùng `COUNT(DISTINCT order_id)` để thay cho kiểm soát danh tính sự kiện trong mọi bài toán?

### Bài 2: Chọn đúng tham chiếu

O2 được tạo ngày 01/05 và giao ngày 02/05, thời gian thực tế 25 giờ. Chuẩn R1 là 24 giờ, R2 là 36 giờ. Hợp đồng chọn chuẩn tại lúc tạo.

O2 đúng hạn hay trễ? Nếu join theo lúc giao sẽ sai ở đâu? Khoảng nửa mở xử lý đơn tạo đúng 00:00 ngày 02/05 theo phiên bản nào?

### Bài 3: Tham chiếu thiếu

Một sự kiện có service code mới chưa có trong bảng tham chiếu. Một truy vấn inner join làm dòng đó biến mất khỏi chỉ tiêu.

Cần giữ trạng thái gì và đo phần ảnh hưởng thế nào? Khi tham chiếu đến, những đầu ra nào cần xem xét tính lại?

### Bài 4: Khoảng hiệu lực chồng lấn

Hai phiên bản cùng service code đều bao phủ thời điểm tạo của một đơn. Range join tạo hai dòng và báo cáo đếm hai đơn.

Phép kiểm tra nào nên phát hiện lỗi trước công bố? Có nên dùng `DISTINCT` trên kết quả cuối để chọn tùy ý một chuẩn không?

### Bài 5: Hiệu lực và thời điểm biết

R2 có hiệu lực từ 00:00, được ghi vào nền tảng lúc 06:00. Trong một ca độc lập, có quyết định được phát ra lúc 02:00.

Nếu sau này đánh giá “quy tắc nghiệp vụ có hiệu lực” và “quy tắc thật sự đã dùng lúc 02:00”, cần những bằng chứng nào? Vì sao bảng tham chiếu hiện tại không đủ cho câu hỏi thứ hai?

## 15. Gợi ý tự đối chiếu

**Bài 1:** Có ba dòng giao trong bảng lần nhận: hai dòng E2 và một E4. Sau nhận diện gửi lại có hai sự kiện giao. Đếm distinct đơn có thể phù hợp một chỉ tiêu theo đơn, nhưng sẽ che các lần giao hợp lệ khác nhau nếu mô hình cho phép nhiều attempt. Cần danh tính sự kiện đúng trước, rồi chọn grain của chỉ tiêu.

**Bài 2:** O2 trễ vì 25 lớn hơn 24. Dùng R2 theo thời điểm giao sẽ coi 25 không vượt 36 và làm sai kết luận. Đơn tạo đúng đầu ngày 02/05 thuộc R2 vì R1 loại trừ mốc `valid_to`, R2 bao gồm `valid_from`. Cần thêm điều kiện khả dụng nếu câu hỏi là thông tin có thể dùng tại thời điểm quyết định.

**Bài 3:** Giữ sự kiện cùng mã nguồn và trạng thái chưa có tham chiếu; đo số đối tượng, kỳ và chỉ tiêu bị ảnh hưởng. Có thể chặn công bố hoặc dùng đầu ra tạm theo hợp đồng, không âm thầm loại khỏi mẫu số. Khi tham chiếu đến, tính lại các sự kiện và đầu ra phụ thuộc trong khoảng hiệu lực liên quan, rồi kiểm tra và công bố có dấu vết.

**Bài 4:** Kiểm tra không chồng lấn của tham chiếu trong phạm vi khóa, kiểm tra số lần khớp của từng đơn và grain đầu ra. `DISTINCT` không quyết định chuẩn nào đúng; hai chuẩn còn có thể có giá trị khác nhau nên vẫn tạo hai dòng. Cần sửa dữ liệu/quy tắc có thẩm quyền hoặc xử lý lỗi rõ ràng trước công bố.

**Bài 5:** Cách nhìn theo hiệu lực cần lịch sử quy tắc đã xác nhận và mốc nghiệp vụ. Cách nhìn quyết định thực tế cần phiên bản thật sự được dùng hoặc lịch sử thông tin khả dụng ở đường phục vụ lúc đó. Một bản hiện tại có thể đã được hiệu chỉnh sau 02:00; không thể từ đó suy ra hệ thống từng biết gì. Cần nhật ký quyết định hoặc mô hình lịch sử ghi nhận đủ để tái hiện.

## 16. Ghi nhớ

Sự kiện mô tả điều đã xảy ra; tham chiếu cung cấp mã, phân loại và quy tắc để diễn giải. Thiết kế đáng tin cậy giữ riêng danh tính sự kiện, lần nhận, thực thể và phiên bản, đồng thời phân biệt thời gian nghiệp vụ với thời gian dữ liệu khả dụng.

Khi kết hợp hai loại dữ liệu, hãy chọn mốc áp dụng có chủ sở hữu, bảo vệ tính duy nhất của phép nối và lưu đủ phiên bản để giải thích kết quả. Những quyết định đó tạo cơ sở cho warehouse, lakehouse, dbt, Spark và DataOps xử lý gửi lại, đến muộn, hiệu chỉnh và backfill mà vẫn giữ đúng ý nghĩa đầu ra.