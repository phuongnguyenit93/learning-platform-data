# Thống nhất định nghĩa, chất lượng và chính sách công bố

## 1. Mục tiêu của việc thống nhất

Một bảng chạy đúng SQL chưa chắc là một sản phẩm dữ liệu đáng tin. Nhóm tài chính có thể hiểu “doanh thu” theo ngày thanh toán, nhóm vận hành lại hiểu theo ngày giao hàng. Pipeline có thể hoàn thành đúng giờ nhưng thiếu một nguồn. Một bảng đã được làm sạch vẫn có thể chứa thông tin không được phép chia sẻ.

Trong Data Engineering, ba lớp phải được thống nhất trước khi đưa dữ liệu vào sử dụng:

1. **Định nghĩa:** mỗi bản ghi, trường và chỉ tiêu có nghĩa gì.
2. **Chất lượng:** bằng chứng nào cho thấy dữ liệu đủ phù hợp với mục đích sử dụng.
3. **Chính sách công bố:** ai được dùng, dùng theo cách nào, và trong trạng thái nào dữ liệu được phát hành.

Đây là phần cốt lõi của chương **Sản phẩm và quản trị**. Một data product không chỉ là bảng trong warehouse hoặc lakehouse, mà còn gồm giao diện truy cập, chủ sở hữu, hợp đồng, cam kết dịch vụ và cơ chế thay đổi.

Sau bài học, bạn có thể:

- Viết một định nghĩa đủ rõ để các nhóm tính ra cùng kết quả.
- Chuyển kỳ vọng chất lượng thành phép đo và cổng kiểm soát.
- Thiết kế quy trình công bố theo đối tượng, mức độ nhạy cảm và trạng thái dữ liệu.
- Gắn các quyết định đó vào pipeline theo lô hoặc thời gian thực bằng dbt, Spark và công cụ DataOps.
- Xử lý thay đổi, ngoại lệ và sự cố mà không đánh tráo ý nghĩa hoặc che giấu chất lượng.

## 2. Một tình huống xuyên suốt

Doanh nghiệp có luồng sự kiện thanh toán và hoàn tiền. Các nhóm đang dùng ba cách tính khác nhau:

- Nhóm tăng trưởng cộng giá trị đơn được tạo.
- Nhóm vận hành cộng giá trị đơn đã giao.
- Nhóm tài chính đối chiếu tiền đã thu và đã hoàn.

Không nên giải quyết bằng cách chọn ngẫu nhiên một truy vấn làm “chuẩn”. Ba cách tính có thể đều phục vụ nhu cầu hợp lý, nhưng phải có tên khác nhau và phạm vi rõ ràng.

Bài học chọn sản phẩm giả định:

`commerce.net_merchandise_payments_daily`

Tên hiển thị: **Giá trị thanh toán hàng hóa thuần theo ngày**.

Đây là chỉ tiêu dòng thanh toán, **không tự động tương đương doanh thu kế toán**. Người dùng cần chỉ tiêu kế toán phải có định nghĩa và quy trình xác nhận riêng.

### 2.1. Định nghĩa đã thống nhất

| Thành phần | Quyết định |
|---|---|
| Mục đích | Theo dõi tiền hàng đã thu trừ tiền hàng đã hoàn theo ngày phát sinh sự kiện |
| Phạm vi | Chỉ phần giá trị hàng hóa; không gồm thuế, phí vận chuyển hoặc phí dịch vụ |
| Loại sự kiện | `CAPTURE`: thu tiền thành công; `REFUND`: hoàn tiền thành công |
| Trường tiền | `merchandise_amount_vnd`, số nguyên dương, đơn vị đồng VND |
| Dấu tính toán | Thu tiền mang dấu cộng; hoàn tiền mang dấu trừ |
| Mốc thời gian | `occurred_at`: thời điểm nghiệp vụ của sự kiện, được lưu theo UTC |
| Ngày nghiệp vụ | Ngày của `occurred_at` sau khi chuyển sang `Asia/Ho_Chi_Minh` |
| Mức hạt đầu ra | Một hàng cho mỗi `business_date + merchant_id + currency` |
| Khóa sự kiện | `event_id` ổn định, duy nhất trong nguồn sự kiện đã chuẩn hóa |
| Tiền tệ | Chỉ VND; không cộng nhiều đồng tiền trong một tổng |
| Giao diện | Bảng tổng hợp và view phục vụ BI; không cấp bảng sự kiện thô cho mọi người |

Công thức:

```text
net_merchandise_payments_vnd
  = SUM(merchandise_amount_vnd của CAPTURE)
  - SUM(merchandise_amount_vnd của REFUND)
```

Một khoản hoàn có thể phát sinh vào ngày khác ngày thu tiền. Theo định nghĩa này, khoản hoàn được ghi vào **ngày hoàn**, không quay lại ngày đơn hàng. Nếu cần báo cáo theo nhóm đơn của ngày bán ban đầu, phải thiết kế một chỉ tiêu khác.

### 2.2. Ví dụ tránh hiểu nhầm về thời gian

Tất cả sự kiện dưới đây thuộc cùng cửa hàng và chỉ chứa tiền hàng:

| Sự kiện | Loại | Tiền hàng | Thời điểm UTC | Ngày nghiệp vụ tại Việt Nam |
|---|---|---:|---|---|
| e01 | CAPTURE | 200.000 | 2026-04-01 16:30:00Z | 2026-04-01 |
| e02 | CAPTURE | 300.000 | 2026-04-01 17:10:00Z | 2026-04-02 |
| e03 | REFUND | 50.000 | 2026-04-02 02:00:00Z | 2026-04-02 |

Kết quả:

- Ngày 01/04: 200.000 VND.
- Ngày 02/04: 300.000 − 50.000 = 250.000 VND.

Tổng cả hai ngày là 450.000 VND. Tổng toàn kỳ đúng không có nghĩa từng ngày đúng: nếu nhóm UTC trực tiếp, e02 sẽ bị đưa nhầm vào ngày 01/04.

Ngày có tổng thuần âm là hợp lệ nếu số tiền hoàn lớn hơn tiền thu trong ngày. Quy tắc “doanh thu phải không âm” sẽ sai với chỉ tiêu này.

## 3. Thống nhất ngôn ngữ trước khi thống nhất công cụ

### 3.1. Từ tên gọi đến định nghĩa có thể kiểm chứng

Một mục trong business glossary, tức bảng thuật ngữ nghiệp vụ, nên trả lời:

- **Tên và mã:** tên hiển thị, tên kỹ thuật và định danh ổn định.
- **Mục đích:** quyết định nào sử dụng chỉ tiêu này.
- **Mức hạt:** một hàng đại diện cho điều gì.
- **Phạm vi:** đối tượng nào được tính và bị loại.
- **Đơn vị:** đồng, nghìn đồng, phần trăm hay số lượng.
- **Thời gian:** múi giờ, ngày sự kiện hay ngày hệ thống nhận được.
- **Công thức:** dấu, phép tổng hợp, xử lý giá trị thiếu và làm tròn.
- **Nguồn:** hệ thống gốc và trường được coi là có thẩm quyền.
- **Ngoại lệ:** đơn hủy, hoàn một phần, sự kiện đến muộn, dữ liệu sửa.
- **Trách nhiệm:** ai xác nhận ý nghĩa, ai triển khai và ai hỗ trợ.
- **Hiệu lực:** phiên bản, ngày áp dụng và quan hệ với định nghĩa cũ.

“Khách hàng hoạt động” hoặc “doanh thu sạch” chỉ là nhãn, chưa phải định nghĩa. Một định nghĩa tốt phải giúp hai kỹ sư độc lập viết truy vấn cho cùng kết quả trên cùng tập đầu vào.

### 3.2. Không ép các mục đích khác nhau vào một chỉ tiêu

Một nhóm có thể cần “giá trị đơn đã đặt”, nhóm khác cần “tiền đã thu”. Đặt tên cụ thể cho hai chỉ tiêu thường tốt hơn tranh luận xem nhóm nào được sở hữu từ “doanh thu”.

Khi có xung đột:

1. Ghi lại mục đích ra quyết định của từng bên.
2. So sánh mức hạt, thời gian, phạm vi và nguồn.
3. Dùng bộ dữ liệu nhỏ để chỉ ra chính xác chỗ kết quả khác nhau.
4. Chỉ hợp nhất nếu ý nghĩa thực sự giống nhau.
5. Nếu không, giữ các định nghĩa riêng và chỉ rõ khi nào dùng mỗi định nghĩa.

Không dùng một bộ lọc bí mật trong dashboard để “sửa” chỉ tiêu chuẩn. Logic đó phải được đưa vào định nghĩa hoặc được đặt thành chỉ tiêu dẫn xuất có tên rõ ràng.

### 3.3. Phân vai để quyết định không bị treo

| Vai trò | Trách nhiệm chính trong tình huống |
|---|---|
| Chủ sở hữu sản phẩm dữ liệu | Chịu trách nhiệm về phạm vi sản phẩm, ưu tiên và cam kết với người dùng |
| Đại diện nghiệp vụ | Xác nhận ý nghĩa của tiền thu, tiền hoàn và cách phân bổ ngày |
| Data steward | Duy trì thuật ngữ, phân loại và tính nhất quán của metadata |
| Data engineer | Hiện thực hóa định nghĩa, kiểm tra, điều phối và khả năng khôi phục |
| Nhóm nền tảng | Cung cấp thực thi quyền truy cập, lưu trữ, nhật ký và công cụ vận hành |
| Bộ phận bảo mật hoặc phụ trách dữ liệu | Xác nhận chính sách áp dụng cho nội dung nhạy cảm |
| Người tiêu thụ đại diện | Kiểm tra khả năng sử dụng và tác động tới báo cáo hiện có |

Một người có thể kiêm nhiều vai trò, nhưng mỗi quyết định cần có người chịu trách nhiệm cuối cùng. Không yêu cầu mọi người phê duyệt mọi lần chạy. Phê duyệt thiết kế và chính sách trước, rồi tự động thực thi những lần chạy thường lệ.

## 4. Chuyển định nghĩa thành hợp đồng dữ liệu

**Hợp đồng dữ liệu** mô tả kỳ vọng giữa bên cung cấp và bên sử dụng. Nó không chỉ là schema.

Ba lớp quan trọng:

- **Cấu trúc:** tên trường, kiểu, khóa và trường bắt buộc.
- **Ngữ nghĩa:** ý nghĩa, đơn vị, phạm vi, quy tắc thời gian.
- **Vận hành:** thời điểm có dữ liệu, chất lượng, thay đổi và hỗ trợ.

Ví dụ sau là YAML minh họa của một hợp đồng nội bộ, không phải cấu hình chạy trực tiếp cho một công cụ cụ thể:

```yaml
product_id: commerce.net_merchandise_payments_daily
contract_version: 1
owner_role: commerce_data_product_owner
purpose: theo_doi_dong_thanh_toan_hang_hoa
grain:
  - business_date
  - merchant_id
  - currency
semantics:
  currency: VND
  amount_unit: dong
  timezone: Asia/Ho_Chi_Minh
  event_time_field: occurred_at
  capture_sign: 1
  refund_sign: -1
  excludes:
    - tax
    - shipping_fee
    - service_fee
delivery:
  schedule: daily
  target_local_time: "07:00"
  data_for: previous_business_date
  correction_window_days: 7
access:
  classification: internal_commercial
  interface: approved_aggregate_view
quality:
  critical_rule_failure_action: hold_candidate
  reconciliation_tolerance_vnd: 0
```

Cửa sổ sửa bảy ngày và giờ 07:00 là **giả định của tình huống**, không phải chuẩn chung cho mọi doanh nghiệp.

Hợp đồng có thể tham chiếu glossary thay vì chép lại tất cả diễn giải, nhưng liên kết phải trỏ tới phiên bản cụ thể. Nếu glossary đổi mà hợp đồng không đổi, cần đánh giá tác động như một thay đổi ngữ nghĩa.

### 4.1. Phân biệt hợp đồng và kiểm tra thực thi

Câu “`event_id` phải duy nhất” nằm trong hợp đồng. Truy vấn phát hiện khóa trùng là một cách kiểm tra hợp đồng. Cơ chế chặn công bố khi có trùng là phần thực thi.

Cả ba cần gắn với nhau:

```text
Quy tắc có mã ổn định
    → kiểm tra có kết quả
    → chính sách quyết định
    → hành động thực thi
    → bằng chứng lưu lại
```

Nếu tài liệu ghi bắt buộc nhưng pipeline vẫn công bố khi kiểm tra thất bại, đó chỉ là lời hứa trên giấy.

## 5. Thiết kế chất lượng theo mục đích sử dụng

Không có một điểm chất lượng tổng hợp phù hợp cho mọi sản phẩm. Một bảng BI thử nghiệm và một bảng đối chiếu dòng tiền có thể cần mức kiểm soát khác nhau.

### 5.1. Các chiều chất lượng và giới hạn của chúng

| Chiều | Câu hỏi | Kiểm tra phù hợp với tình huống |
|---|---|---|
| Đầy đủ | Có thiếu sự kiện hoặc trường cần thiết không? | Đối chiếu số sự kiện theo nguồn, ngày và loại |
| Duy nhất | Một sự kiện có bị tính nhiều lần không? | Kiểm tra `event_id` ở lớp sự kiện chuẩn hóa |
| Hợp lệ | Giá trị có đúng miền quy định không? | Loại sự kiện hợp lệ, tiền dương, currency là VND |
| Nhất quán | Các biểu diễn có thống nhất không? | Tổng đầu ra bằng tổng có dấu của sự kiện chuẩn |
| Kịp thời | Dữ liệu có sẵn khi người dùng cần không? | Phân vùng ngày D được công bố trước 07:00 ngày D+1 |
| Chính xác | Giá trị phản ánh đúng nghiệp vụ không? | Đối chiếu với sổ thanh toán nguồn có thẩm quyền |

Kiểm tra `NOT NULL` không chứng minh dữ liệu chính xác. Hai bảng có cùng số dòng cũng chưa chứng minh chứa cùng sự kiện. Đối chiếu tổng tiền vẫn có thể bỏ sót hai sai lệch bù trừ nhau. Vì vậy, cần phối hợp kiểm tra số lượng, tập khóa và tổng theo các lát cắt phù hợp.

### 5.2. Mỗi quy tắc cần có mẫu số và phạm vi

Ví dụ:

```text
null_merchant_rate
  = số sự kiện có merchant_id rỗng
    / tổng số sự kiện trong phân vùng sự kiện chuẩn của ngày D
```

Quy tắc này cần nêu thêm:

- Đo trước hay sau bước loại trùng.
- Ngày nào và nguồn nào được tính.
- Sự kiện lỗi được tính vào đâu.
- Nếu mẫu số bằng 0 thì kết quả là gì.
- Ngưỡng nào chặn công bố.
- Ai xử lý khi thất bại.

Với phân vùng rỗng, không tự kết luận “100% hợp lệ”. Trạng thái nên là “không có quan sát” cho phép đo tỷ lệ; việc có được công bố hay không phụ thuộc bằng chứng nguồn thật sự không phát sinh giao dịch và các quy tắc khác.

### 5.3. Ma trận cổng chất lượng của tình huống

| Mã | Quy tắc | Ngưỡng | Hành động |
|---|---|---|---|
| Q01 | Trường khóa, loại, tiền, thời điểm nghiệp vụ bắt buộc | Không có giá trị thiếu hoặc không phân tích được | Chặn |
| Q02 | Khóa sự kiện chuẩn duy nhất | Không có khóa trùng | Chặn |
| Q03 | Loại sự kiện, tiền tệ, số tiền đúng hợp đồng | Không có vi phạm | Chặn |
| Q04 | Đối chiếu sự kiện với nguồn theo ngày và loại | Khớp số lượng, tập khóa và tổng tiền | Chặn |
| Q05 | Tổng hợp đầu ra khớp lớp sự kiện chuẩn | Chênh lệch bằng 0 VND | Chặn |
| Q06 | Dữ liệu ngày D được công bố trước 07:00 D+1 | Theo dõi mỗi ngày | Ghi nhận vi phạm SLO và báo người phụ trách nếu trễ |
| Q07 | Tổng tiền thay đổi mạnh so với mẫu lịch sử phù hợp | Ngưỡng cảnh báo được hiệu chỉnh | Cảnh báo, điều tra theo quy trình |

Các ngưỡng bằng 0 phù hợp ở đây vì tiền được lưu theo đồng nguyên và nguồn đối chiếu có cùng phạm vi. Nếu nguồn dùng quy tắc làm tròn hoặc phạm vi khác, phải thống nhất lại trước; không tự tăng sai số cho đến khi kiểm tra hết đỏ.

Q06 đo cam kết thời gian. Trễ giờ không phải lý do tiếp tục giữ dữ liệu đã qua mọi cổng nội dung: có thể công bố muộn, đánh dấu vi phạm và xử lý sự cố. Ngược lại, đúng giờ không bù được lỗi tiền hoặc thiếu sự kiện.

Q07 thường là cảnh báo vì ngày khuyến mãi có thể tăng đột biến hợp lệ. Một mô hình phát hiện bất thường không được tự thay thế quyết định về tính đúng của nghiệp vụ.

### 5.4. SLI, SLO và ngân sách sai lỗi

- **SLI** là phép đo: tỷ lệ ngày được công bố đúng hạn.
- **SLO** là mục tiêu: ví dụ ít nhất 99% ngày đủ điều kiện được công bố trước 07:00 trong cửa sổ 100 ngày.
- **SLA** là thỏa thuận dịch vụ có cam kết và hệ quả cụ thể giữa các bên, nếu tổ chức có thiết lập.

Với đúng 100 ngày trong mẫu số, 99 ngày đúng hạn là 99%. Ngân sách sai lỗi là một ngày trễ. Cần định nghĩa trước việc bảo trì hoặc ngày không phát sinh giao dịch có nằm trong mẫu số hay không; không loại ngày xấu khỏi báo cáo sau khi sự cố đã xảy ra.

Một SLO cho phép có ngày trễ không có nghĩa cho phép công bố tiền sai trong ngày đó. Tính kịp thời và tính đúng phải được quản lý riêng.

## 6. Từ chất lượng đến chính sách công bố

**Công bố** ở đây là làm một phiên bản dữ liệu sẵn sàng cho một nhóm sử dụng, không có nghĩa đưa lên Internet.

Một chính sách công bố phải trả lời:

1. Ai được tiếp cận sản phẩm, ở cấp hàng hoặc cột nào?
2. Mục đích sử dụng nào được chấp thuận?
3. Có cho phép xuất file, chia sẻ tiếp hoặc dùng làm nguồn cho sản phẩm khác không?
4. Dữ liệu được giữ bao lâu và xử lý thế nào khi hết thời hạn?
5. Những kiểm tra nào bắt buộc phải qua?
6. Ai có thể chấp thuận ngoại lệ và ngoại lệ hết hạn lúc nào?
7. Khi thu hồi hoặc sửa dữ liệu, người tiêu thụ được thông báo ra sao?

### 6.1. Không đồng nhất “đã kiểm tra” với “được phép chia sẻ”

Một bảng có thể vượt tất cả kiểm tra số liệu nhưng vẫn bị chặn vì chứa email khách hàng. Ngược lại, một bảng đã che thông tin nhạy cảm vẫn có thể không dùng được vì thiếu sự kiện.

Có thể diễn đạt quyết định bằng phép hội:

```text
publish_allowed =
    definition_approved
    AND contract_compatible
    AND critical_quality_rules_passed
    AND classification_reviewed
    AND access_policy_enforced
    AND release_evidence_complete
```

Mỗi điều kiện phải có bằng chứng. Một giá trị `unknown` không được coi là `true` đối với điều kiện bắt buộc.

### 6.2. Giao diện và đối tượng sử dụng

| Đối tượng | Giao diện dự kiến | Giới hạn |
|---|---|---|
| Pipeline chuyển đổi | Bảng sự kiện chuẩn hóa | Tài khoản dịch vụ, quyền tối thiểu, không dùng tài khoản cá nhân |
| Nhóm phân tích nội bộ được duyệt | View tổng hợp theo ngày, cửa hàng | Không có tên, email hoặc định danh khách hàng |
| Một đối tác cửa hàng | Giao diện chỉ chứa dữ liệu cửa hàng của họ | Lọc hàng được thực thi ở hệ thống, không chỉ ở giao diện BI |
| Bên ngoài tổ chức | Không có quyền mặc định | Cần quy trình công bố riêng theo phạm vi được phê duyệt |

Ẩn một cột trong dashboard không thay thế kiểm soát quyền ở nguồn. Tương tự, gắn nhãn “nội bộ” trong catalog chỉ mô tả chính sách; warehouse, công cụ truy vấn và cơ chế xuất dữ liệu mới là nơi cần thực thi.

Dữ liệu tổng hợp không mặc nhiên vô danh. Nhóm quá nhỏ, định danh cửa hàng hoặc kết hợp với nguồn khác vẫn có thể tạo rủi ro. Khi mở rộng đối tượng, phải đánh giá lại phạm vi công bố chứ không chỉ sao chép quyền hiện có.

### 6.3. Lưu giữ và lineage

Thời hạn lưu giữ phải gắn với mục đích và chính sách được tổ chức xác nhận. Không có một số ngày áp dụng chung cho mọi dữ liệu.

Phạm vi thực thi cần xét tới:

- Bảng hiện hành, bản sao và bảng tạm.
- Lịch sử phiên bản hoặc khả năng time travel của nền tảng.
- Bản xuất, bộ nhớ đệm, báo cáo đã trích xuất.
- Nhật ký kiểm thử và bản sao lưu trong phạm vi chính sách tương ứng.
- Các sản phẩm hạ nguồn được nhận dữ liệu.

**Lineage** ghi quan hệ nguồn → chuyển đổi → đầu ra → người sử dụng đã biết. Nó giúp tìm đối tượng chịu tác động khi định nghĩa đổi hoặc cần sửa, thu hồi dữ liệu. Lineage hữu ích nhưng không tự bảo đảm đã phát hiện mọi bản xuất thủ công.

## 7. Đưa các thỏa thuận vào pipeline

### 7.1. Tách tạo dữ liệu khỏi công bố dữ liệu

Một luồng an toàn thường có hai giai đoạn:

```mermaid
flowchart LR
    A[Nguồn sự kiện] --> B[Thu thập và lưu vết]
    B --> C[Sự kiện chuẩn hóa]
    C --> D[Phiên bản ứng viên]
    D --> E[Kiểm tra và đối chiếu]
    E --> F{Cổng công bố}
    F -->|Đạt| G[Giao diện đã công bố]
    F -->|Không đạt| H[Giữ ứng viên và điều tra]
    G --> I[BI và người dùng được cấp quyền]
```

Ở luồng warehouse, ứng viên có thể là bảng hoặc schema tạm được quản lý. Ở lakehouse, ứng viên có thể gắn với một snapshot hoặc phiên bản bảng. Cách hiện thực cụ thể tùy nền tảng, nhưng nguyên tắc là:

- Người dùng không nhìn thấy dữ liệu đang ghi dở.
- Bằng chứng kiểm tra gắn với đúng phiên bản được phát hành.
- Đổi giao diện sang phiên bản mới theo cơ chế nhất quán của nền tảng.
- Bản đã kiểm tra không bị sửa âm thầm trước khi công bố.

Với nhiều bảng, tính nguyên tử ở từng bảng không tự bảo đảm tính nhất quán của cả sản phẩm. Có thể cần một manifest phát hành chỉ rõ tập phiên bản tương thích hoặc một cơ chế điều phối tương đương.

### 7.2. Ví dụ chuyển đổi và kiểm tra bằng SQL

SQL dưới đây minh họa logic sau khi dữ liệu đã được chuẩn hóa và kiểm tra trường bắt buộc. `business_date` phải được tính từ thời gian có múi giờ theo đúng hàm của hệ quản trị đang dùng.

```sql
-- Đầu vào: canonical_payment_events đã vượt các kiểm tra bắt buộc.
SELECT
    business_date,
    merchant_id,
    currency,
    SUM(
        CASE event_type
            WHEN 'CAPTURE' THEN merchandise_amount_vnd
            WHEN 'REFUND'  THEN -merchandise_amount_vnd
        END
    ) AS net_merchandise_payments_vnd,
    COUNT(*) AS event_count
FROM canonical_payment_events
GROUP BY business_date, merchant_id, currency;
```

Không thêm `ELSE 0` để biến một loại sự kiện chưa biết thành giao dịch không có giá trị. Chính sách của bài yêu cầu chặn loại sự kiện không hợp lệ trước khi tổng hợp.

Ví dụ kiểm tra trả ra các bản ghi vi phạm:

```sql
SELECT event_id
FROM canonical_payment_events
WHERE event_id IS NULL
   OR merchant_id IS NULL
   OR occurred_at IS NULL
   OR event_type IS NULL
   OR event_type NOT IN ('CAPTURE', 'REFUND')
   OR currency IS NULL
   OR currency <> 'VND'
   OR merchandise_amount_vnd IS NULL
   OR merchandise_amount_vnd <= 0;

SELECT event_id, COUNT(*) AS occurrences
FROM canonical_payment_events
GROUP BY event_id
HAVING COUNT(*) > 1;
```

Kiểm tra số tiền là số nguyên, kiểu thời gian và lỗi phân tích phải diễn ra trong lớp kiểm soát schema hoặc chuẩn hóa tương ứng. Dùng kiểu số nguyên hoặc decimal đủ miền, không dùng số thực dấu phẩy động để lưu tiền. Khi tổng hợp, kiểm tra nguy cơ vượt miền của kiểu kết quả.

Trong dbt, có thể triển khai những kỳ vọng này bằng kiểm tra dữ liệu, mô hình chuyển đổi và kiểm tra SQL tùy chỉnh. Trong Spark, có thể dùng biểu thức và phép tổng hợp để tạo số đo, tách bản ghi lỗi và xuất bằng chứng. Dù dùng công cụ nào, công việc điều phối phải đọc kết quả và thực sự ngăn bước công bố khi quy tắc bắt buộc thất bại.

### 7.3. Trùng khi thu thập không giống trùng trong sản phẩm

Một luồng giao nhận có thể gửi lại cùng sự kiện. Điều cần bảo đảm là sự kiện không bị tính hai lần trong lớp chuẩn hóa.

- Cùng `event_id`, cùng nội dung: xử lý idempotent theo hợp đồng nguồn.
- Cùng `event_id`, khác nội dung: không tùy tiện giữ bản đầu hoặc bản cuối; cần quy tắc phiên bản hoặc điều tra xung đột.
- Nguồn cho phép sửa sự kiện: hợp đồng phải có phiên bản, thứ tự hoặc cơ chế thay thế rõ ràng.

Không dùng `DISTINCT` trên toàn bộ hàng làm giải pháp chung. Hai bản ghi khác nhau ở thời điểm thu thập có thể vẫn là cùng một sự kiện nghiệp vụ.

### 7.4. Dữ liệu lỗi và bằng chứng

Khi có bản ghi lỗi, lưu trong khu vực hạn chế truy cập cùng mã quy tắc, lô và nguồn. Không ghi toàn bộ dữ liệu cá nhân vào nhật ký hoặc thông báo cảnh báo.

Trong tình huống này, tách bản ghi lỗi **không đồng nghĩa** được công bố phần còn lại. Nếu lỗi làm thiếu số tiền hoặc sự kiện bắt buộc, ứng viên bị giữ đến khi xử lý đúng chính sách.

Bằng chứng phát hành tối thiểu nên gồm:

```text
release_id
product_id
contract_version
code_revision
source_batch_or_offset_range
candidate_snapshot_or_table_version
quality_rule_results
reconciliation_results
access_policy_version
decision
decided_at
published_at
approver_or_automation_identity
```

Bằng chứng phải chỉ đúng dữ liệu đã kiểm tra. “Các kiểm tra hôm qua đều xanh” không đủ cho phiên bản hôm nay.

## 8. Theo lô, thời gian thực và dữ liệu đến muộn

### 8.1. Công bố theo lô

Theo giả định của bài:

- Ngày D theo múi giờ Việt Nam được tổng hợp và dự kiến công bố trước 07:00 ngày D+1.
- Pipeline kiểm tra tín hiệu nguồn đã sẵn sàng và đối chiếu với nguồn cho cùng khoảng thời gian, cùng phạm vi.
- Không có tín hiệu hoặc không đối chiếu được thì không tự coi nguồn đã đầy đủ.
- Bản đã công bố có thể được sửa trong cửa sổ bảy ngày với revision mới và bằng chứng tương ứng.

Tín hiệu “nguồn đã sẵn sàng” là một cam kết vận hành cần hiểu rõ. Nó không phải bằng chứng tuyệt đối rằng không bao giờ có sự kiện bổ sung.

Nếu ứng viên hôm nay bị giữ, có thể tiếp tục phục vụ phiên bản tốt trước đó nhưng phải hiển thị rõ `data_as_of`, ngày còn thiếu và trạng thái trễ. Không gắn nhãn “hôm nay” cho dữ liệu hôm qua.

### 8.2. Công bố thời gian thực

Một sản phẩm cập nhật liên tục cần phân biệt:

- **Thời gian sự kiện:** khi nghiệp vụ xảy ra.
- **Thời gian xử lý:** khi hệ thống nhận và xử lý.
- **Watermark:** mốc tiến triển theo giả định của hệ xử lý để quản lý dữ liệu đến muộn và trạng thái.
- **Thời điểm công bố:** khi phiên bản hoặc kết quả trở nên sẵn sàng.

Watermark không chứng minh mọi sự kiện trước mốc đó đã đến. Sự kiện muộn hơn ngưỡng vẫn có thể tồn tại và cần có chính sách sửa hoặc xử lý riêng.

Một thiết kế phù hợp có thể phát hành:

- View **tạm thời** cho vận hành, nêu rõ độ trễ dự kiến và khả năng sửa.
- Bản tổng hợp **đã đối chiếu** cho báo cáo cuối ngày.

Không chuyển nhãn “tạm thời” thành “đã đối chiếu” chỉ vì thời gian đã trôi qua. Cần chạy các điều kiện tương ứng.

### 8.3. Sửa số liệu đã công bố

Phân biệt hai trường hợp:

1. **Dữ liệu đến muộn hoặc sửa nguồn:** cùng định nghĩa, đầu vào thay đổi.
2. **Thay đổi định nghĩa:** đầu vào có thể không đổi nhưng quy tắc tính đổi.

Với trường hợp thứ nhất, tạo revision của dữ liệu, nêu thời điểm cập nhật và phạm vi bị ảnh hưởng. Nếu dữ liệu ngoài cửa sổ bảy ngày vẫn có sai lệch quan trọng, chuyển sang quy trình điều chỉnh có phê duyệt, không âm thầm bỏ qua vì “đã hết cửa sổ”.

Với trường hợp thứ hai, cần quản lý phiên bản hợp đồng và đánh giá tương thích, không chỉ chạy lại pipeline.

## 9. Quản lý thay đổi và ngoại lệ

### 9.1. Cấu trúc tương thích chưa chắc ý nghĩa tương thích

| Thay đổi | Rủi ro cần đánh giá |
|---|---|
| Thêm một cột tùy chọn | Có thể ảnh hưởng người dùng đọc toàn bộ cột hoặc ràng buộc schema |
| Đổi kiểu số hoặc đơn vị từ đồng sang nghìn đồng | Làm thay đổi cách diễn giải và kết quả |
| Chuyển từ ngày sự kiện sang ngày đơn hàng | Phá vỡ ngữ nghĩa dù giữ nguyên schema |
| Tính thêm phí vận chuyển | Đổi phạm vi chỉ tiêu |
| Đổi ngưỡng kiểm tra bắt buộc | Đổi mức bảo đảm chất lượng |
| Mở quyền cho nhóm mới | Đổi đối tượng và rủi ro công bố |

Thay đổi phá vỡ hợp đồng thường cần phiên bản mới, thời gian chuyển đổi, hướng dẫn ánh xạ và thời điểm ngừng phiên bản cũ. Chạy song song hai phiên bản trong một khoảng thời gian giúp người dùng đối chiếu trước khi chuyển.

Backfill lịch sử cũng là một thay đổi cần quản lý: xác định ngày nào được tính lại, báo cáo nào đổi, cách phân biệt số cũ và số mới, chi phí chạy lại và kế hoạch khôi phục.

### 9.2. Ngoại lệ có giới hạn

Một ngoại lệ hợp lệ cần ghi:

- Quy tắc nào được miễn tạm thời và lý do.
- Phân vùng, phiên bản và người tiêu thụ nằm trong phạm vi.
- Rủi ro đã biết và biện pháp giảm thiểu.
- Người có thẩm quyền chấp thuận.
- Thời điểm hết hạn.
- Cách gắn nhãn, theo dõi và xử lý dứt điểm.

Không cho người vận hành sửa trực tiếp kết quả kiểm tra từ thất bại thành đạt. Ngoại lệ phải là một quyết định riêng, có dấu vết và được hệ thống nhận biết.

Không dùng ngoại lệ chất lượng để bỏ qua yêu cầu truy cập hoặc giới hạn chia sẻ. Quyền chấp thuận phải phù hợp với chính sách được miễn; phê duyệt của một chủ dashboard không tự cho phép công bố dữ liệu nhạy cảm.

## 10. Khi công bố sai: ứng phó theo sản phẩm

Một quy trình sự cố thực tế:

1. **Khoanh vùng:** xác định release, ngày, trường và nhóm người dùng bị ảnh hưởng.
2. **Chặn lan truyền:** dừng công bố tiếp; hạn chế hoặc thu hồi giao diện bị lỗi nếu cần.
3. **Chọn trạng thái phục vụ:** quay về phiên bản tốt, hoặc thông báo tạm ngừng nếu bản cũ cũng không phù hợp.
4. **Thông báo có ích:** nói rõ chỉ tiêu nào chưa đáng tin, khoảng thời gian nào và người dùng nên làm gì.
5. **Khắc phục:** sửa nguồn hoặc logic, chạy lại kiểm tra, đối chiếu và phát hành revision.
6. **Theo dõi hạ nguồn:** dùng lineage để xác định báo cáo, bản trích xuất và sản phẩm cần cập nhật.
7. **Ngăn tái diễn:** bổ sung kiểm tra, sửa hợp đồng hoặc quy trình thay đổi.

Quay lại phiên bản trước không xóa được file đã tải xuống hay quyết định đã được đưa ra. Do đó, thông báo và xử lý hạ nguồn là một phần của khôi phục, không phải việc phụ sau khi pipeline chạy xanh.

Báo cáo sau sự cố nên tập trung vào cơ chế thất bại: định nghĩa mơ hồ, quy tắc thiếu, quyền không được thực thi hay bằng chứng không gắn với phiên bản. “Nhân viên quên kiểm tra” không phải giải pháp vận hành bền vững.

## 11. Bài tập thực hành

### 11.1. Đề bài

Bạn phụ trách sản phẩm trong tình huống trên. Với ngày D:

- Sổ nguồn có 1.000 sự kiện thuộc phạm vi, tổng tiền có dấu là 120.000.000 VND.
- Phiên bản ứng viên có 998 sự kiện, tổng tiền có dấu là 119.800.000 VND.
- Không có khóa trùng hoặc trường bắt buộc bị thiếu trong 998 sự kiện đó.
- Thời điểm đánh giá là 06:50 ngày D+1.
- View dự kiến công bố vô tình chứa thêm `customer_email`, chưa được xét trong chính sách truy cập.
- Nhóm BI đề nghị công bố ngay vì “đã đạt 99,8% đầy đủ và vẫn còn đúng giờ”.

Hãy trả lời:

1. Những điều kiện nào đang đạt, không đạt hoặc chưa xác định?
2. Có được công bố theo chính sách của bài không?
3. Hai chỉ số chênh lệch nào có thể tính ngay? Chúng có chứng minh nguyên nhân không?
4. Cần làm gì với cột email?
5. Nếu xử lý xong lúc 07:20, có nên tiếp tục chặn vì đã trễ SLO không?
6. Viết một thông báo ngắn cho nhóm BI, không chứa dữ liệu cá nhân.
7. Đề xuất ba bằng chứng phải gắn với lần phát hành sau khi sửa.

### 11.2. Tự đối chiếu

**Quyết định:** chưa được công bố.

- Q01 và Q02 đạt trong phạm vi 998 sự kiện đã quan sát; điều đó không chứng minh đầy đủ.
- Đối chiếu Q04 không đạt.
- Độ đầy đủ theo số lượng là 998 / 1.000 = 99,8%, thấp hơn yêu cầu khớp hoàn toàn của tình huống.
- Chênh lệch tổng có dấu, tính ứng viên trừ nguồn, là −200.000 VND.
- Tại 06:50 chưa vi phạm thời hạn 07:00, nhưng đúng hạn không thay thế chất lượng.
- Điều kiện chính sách cho `customer_email` chưa được đáp ứng.

Hai chênh lệch là thiếu ròng hai sự kiện và thiếu ròng 200.000 VND. Chúng không đủ để kết luận hai sự kiện cụ thể bị thiếu: vẫn có thể tồn tại sai tập khóa hoặc sai số bù trừ. Phải đối chiếu tập sự kiện và điều tra chi tiết.

Cột email phải được loại khỏi giao diện này theo phạm vi đã thống nhất, đồng thời kiểm tra quyền trực tiếp, bảng trung gian và đường xuất dữ liệu. Không chỉ ẩn cột trong dashboard. Nếu thật sự có nhu cầu email, đó là một yêu cầu truy cập riêng cần đánh giá mục đích và chính sách.

Nếu lúc 07:20 đã qua đầy đủ cổng nội dung và chính sách, có thể công bố muộn, ghi nhận vi phạm thời gian và thông báo tình trạng. Không sửa dấu thời gian để báo cáo thành đúng hạn.

Ví dụ thông báo:

> Dữ liệu ngày D chưa được công bố vì đối chiếu nguồn chưa khớp và giao diện cần sửa phạm vi trường. Vui lòng tiếp tục dùng bản đã công bố gần nhất với mốc dữ liệu được hiển thị, không dùng ứng viên cho báo cáo. Nhóm dữ liệu đang xử lý và sẽ cập nhật trạng thái khi có kết quả xác minh.

Ba bằng chứng tiêu biểu: kết quả đối chiếu đã khớp với nguồn, kết quả kiểm tra chính sách của view đã sửa, và định danh snapshot ứng viên gắn với đúng revision mã và hợp đồng. Thực tế vẫn phải lưu toàn bộ bằng chứng tối thiểu của quy trình.

## 12. Checklist trước khi coi sản phẩm sẵn sàng

### Định nghĩa

- [ ] Tên gọi không nhập nhằng với chỉ tiêu có ý nghĩa khác.
- [ ] Mức hạt, đơn vị, múi giờ và phạm vi được viết rõ.
- [ ] Có ví dụ cho hoàn tiền, ngày biên và dữ liệu đến muộn.
- [ ] Có chủ sở hữu, phiên bản và ngày hiệu lực.

### Chất lượng

- [ ] Mỗi quy tắc có phạm vi, mẫu số, ngưỡng và hành động.
- [ ] Không dùng “pipeline thành công” làm bằng chứng dữ liệu đúng.
- [ ] Có đối chiếu phù hợp với nguồn, không chỉ kiểm tra nội bộ.
- [ ] Quy tắc bắt buộc chặn được bước công bố.
- [ ] Kết quả kiểm tra gắn với đúng phiên bản phát hành.

### Chính sách công bố

- [ ] Đã xác định nhóm dùng, mục đích và giao diện được cấp.
- [ ] Quyền được thực thi ở hệ thống dữ liệu, không chỉ trên báo cáo.
- [ ] Đã xét trường nhạy cảm, khả năng xuất và chia sẻ tiếp.
- [ ] Có chính sách lưu giữ và phương án xử lý bản sao liên quan.
- [ ] Có cách sửa, thu hồi, thông báo và quản lý ngoại lệ hết hạn.

## Kết luận

Thống nhất dữ liệu không dừng ở một công thức dùng chung. Cần nối liền **định nghĩa có chủ sở hữu → hợp đồng rõ ràng → kiểm tra có bằng chứng → chính sách được thực thi → phiên bản được công bố và vận hành**.

dbt, Spark, warehouse, lakehouse và công cụ DataOps giúp tự động hóa chuỗi đó. Chúng không tự quyết định thay tổ chức về ý nghĩa nghiệp vụ, mức rủi ro chấp nhận hay đối tượng được dùng dữ liệu. Sản phẩm đáng tin xuất hiện khi những quyết định này được làm rõ và được thực thi nhất quán.
