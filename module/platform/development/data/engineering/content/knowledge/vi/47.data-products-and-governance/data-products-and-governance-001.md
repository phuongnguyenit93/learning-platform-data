# Xác định miền nghiệp vụ, chủ sở hữu và trách nhiệm dữ liệu

## Mục tiêu bài học

Một bảng đã có trên lakehouse chưa chắc đã có người chịu trách nhiệm giải thích ý nghĩa, xử lý sai lệch hay thông báo thay đổi. Trong Data Engineering, xác định miền nghiệp vụ và trách nhiệm dữ liệu giúp biến tập hợp bảng, sự kiện và pipeline thành những sản phẩm dữ liệu có thể tin cậy và vận hành lâu dài.

Sau bài học này, bạn có thể:

- Phân ranh giới miền dựa trên ngôn ngữ, quy tắc và vòng đời nghiệp vụ.
- Chỉ định chủ sở hữu có quyền quyết định, không nhầm với người viết pipeline.
- Phân công trách nhiệm từ hệ thống nguồn, thu thập, biến đổi đến tiêu thụ dữ liệu.
- Gắn trách nhiệm với hợp đồng dữ liệu, kiểm tra chất lượng, lineage và quy trình sự cố.
- Nhận diện những phần cần thống nhất giữa nhiều miền thay vì giao chung chung cho “đội dữ liệu”.

## 1. Vì sao cần bắt đầu từ nghiệp vụ?

Giả sử dashboard báo doanh thu giảm trong khi số đơn hàng không đổi. Đội Spark thấy job vẫn thành công, đội nền tảng thấy kho dữ liệu còn hoạt động, đội BI thấy truy vấn không lỗi. Tuy nhiên, không ai biết “doanh thu” được tính theo đơn đặt, giao hàng hay khoản thanh toán đã thu.

Đây không chỉ là lỗi kỹ thuật. Có ít nhất ba quyết định đang bị bỏ trống:

1. Sự kiện nghiệp vụ nào xác nhận giá trị được ghi nhận?
2. Ai có quyền giải thích và thay đổi định nghĩa?
3. Khi số liệu sai, ai phải điều phối xử lý và thông báo cho người dùng?

Thiết kế quyền sở hữu trả lời các câu hỏi đó trước khi pipeline trở thành tài sản khó thay đổi. Quyền sở hữu cũng cần đủ nguồn lực: một người chỉ được ghi tên trên catalog nhưng không được ưu tiên công việc hay yêu cầu sửa nguồn chưa phải là cơ chế chịu trách nhiệm hiệu quả.

> Miền nghiệp vụ trả lời “dữ liệu thuộc ngữ cảnh quyết định nào?”. Chủ sở hữu trả lời “ai có quyền và trách nhiệm đối với ngữ cảnh đó?”. Đường dẫn lưu trữ không trả lời thay hai câu hỏi này.

## 2. Miền nghiệp vụ là gì?

Miền nghiệp vụ là một phạm vi hoạt động có mục tiêu, thuật ngữ, quy tắc và vòng đời dữ liệu tương đối nhất quán. Trong phạm vi đó, một nhóm có thể giải thích dữ liệu và đưa ra các quyết định thay đổi.

Ví dụ trong thương mại điện tử:

| Miền | Câu hỏi trọng tâm | Khái niệm và sự kiện tiêu biểu |
|---|---|---|
| Đơn hàng | Khách đã đặt mua gì và đơn đang ở trạng thái nào? | Đơn hàng, dòng hàng, đặt đơn, hủy đơn |
| Thanh toán | Tiền đã được yêu cầu, thu hay hoàn như thế nào? | Giao dịch thu tiền, khoản hoàn, trạng thái đối soát |
| Giao vận | Hàng đã được bàn giao và giao đến đâu? | Kiện hàng, chặng giao, xác nhận giao thành công |
| Khách hàng | Hồ sơ và định danh khách được quản lý ra sao? | Tài khoản, liên kết định danh, trạng thái hồ sơ |

Đây là các ranh giới minh họa, không phải cách chia bắt buộc cho mọi tổ chức. Một doanh nghiệp nhỏ có thể gom nhiều phạm vi vào cùng một đội; một doanh nghiệp lớn có thể tách một miền thành nhiều miền con.

### 2.1 Cùng một từ không có nghĩa là cùng một mô hình

“Tình trạng đơn” trong miền Đơn hàng không tương đương “tình trạng thu tiền” trong miền Thanh toán:

- Đơn đã được chấp nhận nhưng giao dịch chưa hoàn tất.
- Một đơn có nhiều lần thử thanh toán.
- Một giao dịch có thể được hoàn một phần.
- Một đơn có thể được giao qua nhiều kiện.

Nếu ép tất cả thành một cột `status`, người tiêu thụ sẽ dễ suy diễn sai. Sản phẩm kết hợp có thể giữ các trường `order_status`, `payment_status`, `fulfillment_status` và mô tả quan hệ giữa chúng.

Tương tự, “khách hàng” có thể là tài khoản đăng nhập, bên mua trên hóa đơn hoặc người nhận hàng. Trước khi đặt tên một bảng dùng chung, cần xác định nó đại diện cho đối tượng nào và áp dụng trong ngữ cảnh nào.

### 2.2 Miền không đồng nghĩa với tầng lưu trữ

Các lớp bronze, silver, gold mô tả mức độ xử lý hoặc tổ chức dữ liệu trong một kiến trúc lakehouse. Chúng không tự xác định miền nghiệp vụ.

Một miền có thể có:

- Dữ liệu thô được thu thập theo lô hoặc bằng CDC.
- Bảng đã chuẩn hóa và kiểm tra chất lượng.
- Mô hình dbt phục vụ phân tích.
- Sự kiện đã được chuẩn hóa để các miền khác sử dụng.

Ngược lại, một dashboard tổng hợp có thể phụ thuộc vào nhiều miền. Việc đặt dashboard trong thư mục “gold” không chuyển trách nhiệm của mọi dữ liệu nguồn sang đội BI.

### 2.3 Miền không đơn giản là sơ đồ tổ chức

Sơ đồ tổ chức là một đầu vào hữu ích để tìm người ra quyết định, nhưng không nên là tiêu chí duy nhất. Các đội có thể đổi tên hoặc sáp nhập trong khi quy tắc thanh toán và vòng đời giao vận vẫn khác nhau.

Không nên mặc định:

- Một phòng ban luôn tương ứng với một miền.
- Một cơ sở dữ liệu luôn là một miền.
- Một hệ thống nguồn có quyền định nghĩa mọi chỉ số dẫn xuất từ nó.
- Một người tạo bảng có nghĩa là người đó sở hữu ý nghĩa nghiệp vụ của bảng.

## 3. Cách tìm ranh giới miền từ một luồng dữ liệu

Thay vì bắt đầu bằng danh sách bảng, hãy bắt đầu bằng một hành trình nghiệp vụ có người sử dụng kết quả.

### Bước 1: Chọn quyết định hoặc sản phẩm đầu ra

Ví dụ: sản phẩm “Tình hình thu tiền theo ngày” phục vụ đội tài chính theo dõi khoản đã thu, khoản đã hoàn và chênh lệch đối soát.

Ghi rõ:

- Người dùng là ai?
- Họ cần quyết định gì?
- Một kết quả sai hoặc chậm gây tác động gì?
- Phạm vi nào chưa được sản phẩm này cam kết?

Một đầu ra như “tổng hợp mọi dữ liệu bán hàng” thường quá rộng để phân công và kiểm thử.

### Bước 2: Liệt kê sự kiện, trạng thái và quy tắc

Ví dụ cho luồng đặt mua đến nhận hàng:

1. Đơn được chấp nhận.
2. Yêu cầu thu tiền được tạo.
3. Kết quả thu tiền được xác nhận.
4. Kiện hàng được bàn giao.
5. Giao thành công hoặc thất bại.
6. Khoản hoàn tiền được xác nhận nếu có.

Với mỗi sự kiện, hỏi ai được phép xác nhận rằng sự kiện đó thực sự đã xảy ra. Đó thường là dấu hiệu tốt để tìm miền có thẩm quyền.

Đừng chỉ hỏi “bảng này nằm ở đâu?”. Hãy hỏi “ai có thể giải thích vì sao bản ghi này đúng, và ai có thể sửa quy trình làm nó sai?”.

### Bước 3: Kiểm tra sự nhất quán trong từng ranh giới

Các câu hỏi hữu ích:

- Thuật ngữ trong nhóm này có cùng nghĩa không?
- Quy tắc thay đổi có thường đi cùng nhau không?
- Vòng đời dữ liệu có do cùng một năng lực nghiệp vụ điều khiển không?
- Nhóm phụ trách có thể ra quyết định mà không phải xin ý kiến nhiều nơi cho mọi thay đổi nhỏ không?
- Phạm vi có đủ nhỏ để có chủ sở hữu rõ ràng và đủ lớn để tạo giá trị không?

Hai tập dữ liệu cùng dùng `order_id` chưa đủ để kết luận chúng cùng miền. Ngược lại, việc cùng một miền dùng cả Kafka và cơ sở dữ liệu quan hệ không phải lý do để tách thành hai miền.

### Bước 4: Vẽ quan hệ giữa các miền

```mermaid
flowchart LR
    O["Miền Đơn hàng\nĐơn và dòng hàng"]
    P["Miền Thanh toán\nThu tiền và hoàn tiền"]
    F["Miền Giao vận\nKiện và kết quả giao"]
    A["Sản phẩm phân tích bán hàng\nChủ sở hữu đầu ra riêng"]
    O -->|"Hợp đồng đơn hàng"| A
    P -->|"Hợp đồng thanh toán"| A
    F -->|"Hợp đồng giao vận"| A
```

Mũi tên biểu thị phụ thuộc dữ liệu, không phải chuyển toàn bộ quyền sở hữu. Miền Thanh toán vẫn chịu trách nhiệm về ý nghĩa sự kiện thu tiền. Chủ sở hữu sản phẩm phân tích chịu trách nhiệm về phép nối, tổng hợp và cách đầu ra được giải thích.

### Bước 5: Ghi lại điểm còn tranh luận

Ví dụ:

- Đơn hủy sau khi thu tiền có làm giảm chỉ số ngày đặt đơn không?
- Khoản hoàn được ghi nhận theo ngày hoàn hay điều chỉnh ngược ngày thu?
- Một đơn có nhiều giao dịch thì sản phẩm công bố ở cấp hạt nào?
- Số liệu đối soát khác số liệu vận hành thì đầu ra nào dùng cho quyết định nào?

Điểm tranh luận phải có người quyết định và nơi lưu quyết định. Không biến một lựa chọn ngầm trong SQL thành định nghĩa chính thức.

## 4. Phân biệt các vai trò

Một đội hoặc một người có thể kiêm nhiều vai trò. Tuy vậy, trách nhiệm của từng vai trò vẫn cần được tách rõ.

| Vai trò | Trách nhiệm chính | Không nên mặc định |
|---|---|---|
| Chủ sở hữu miền | Quyết định định nghĩa và ưu tiên trong miền; bảo đảm có nguồn lực và người xử lý vấn đề dữ liệu | Phải trực tiếp sửa mọi job |
| Chủ sở hữu sản phẩm dữ liệu | Chịu trách nhiệm về giá trị, phạm vi, hợp đồng và trải nghiệm sử dụng của một đầu ra công bố | Sở hữu toàn bộ miền nguồn được sử dụng |
| Data steward | Duy trì thuật ngữ, metadata, quy tắc chất lượng, phân loại và quy trình xử lý vấn đề | Có toàn quyền quyết định mọi chính sách |
| Kỹ sư/đội vận hành dữ liệu | Xây dựng và vận hành ingestion, biến đổi, điều phối, quan sát, phục hồi | Tự quyết định ý nghĩa chỉ số khi nghiệp vụ chưa thống nhất |
| Đội nền tảng | Cung cấp khả năng lưu trữ, tính toán, điều phối, kiểm soát truy cập, logging và công cụ tự phục vụ | Chịu trách nhiệm về mọi sai lệch trong bảng chạy trên nền tảng |
| Người tiêu thụ | Sử dụng đúng hợp đồng; kiểm thử giả định sử dụng; phản hồi và khai báo phụ thuộc quan trọng | Có thể dùng một trường cho mọi mục đích ngoài phạm vi đã công bố |
| Bộ phận quản trị, bảo mật hoặc quyền riêng tư | Đặt yêu cầu chung, xử lý ngoại lệ trong thẩm quyền, kiểm tra tuân thủ | Thay thế mọi quyết định nghiệp vụ của miền |

“Owner” nên gắn với một vị trí hoặc đội ổn định, kèm người chịu trách nhiệm hiện tại và người thay thế. Chỉ ghi tên một cá nhân mà không có kênh liên hệ và cơ chế bàn giao sẽ tạo điểm phụ thuộc đơn lẻ.

### 4.1 Sở hữu không phải là có quyền truy cập không giới hạn

Chủ sở hữu dữ liệu không tự động được phép bỏ qua yêu cầu bảo mật, mục đích sử dụng, lưu giữ hay giới hạn chia sẻ. Việc phê duyệt truy cập phải tuân theo cơ chế được tổ chức ủy quyền.

Cần phân biệt:

- Người xác nhận dữ liệu phù hợp với mục đích nghiệp vụ.
- Người phê duyệt trong quy trình truy cập.
- Người hoặc dịch vụ thực thi quyền trên hệ thống.
- Người kiểm tra và lưu bằng chứng.

Một cá nhân có thể đảm nhiệm vài bước trong môi trường nhỏ, nhưng quyết định và việc thực thi vẫn phải có dấu vết.

## 5. Chuyển quyền sở hữu thành trách nhiệm cụ thể

Câu “đội dữ liệu chịu trách nhiệm chất lượng” không đủ để hành động. Cần làm rõ trách nhiệm theo từng đoạn của chuỗi cung cấp.

| Đoạn trong chuỗi | Trách nhiệm cần được phân công |
|---|---|
| Hệ thống nguồn | Ý nghĩa trường, tính hợp lệ của nghiệp vụ, thông báo thay đổi, sửa lỗi phát sinh tại nguồn |
| Thu thập | Đầy đủ theo phạm vi đã thỏa thuận, checkpoint, trùng lặp, kiểm soát lỗi đọc và khả năng phát lại |
| Biến đổi | Cấp hạt, phép nối, quy tắc tính, cách xử lý cập nhật/xóa và tính tái lập |
| Công bố | Hợp đồng, tài liệu, phiên bản, quyền truy cập, thời gian sẵn sàng và kênh hỗ trợ |
| Tiêu thụ | Đúng mục đích và ngữ nghĩa, theo dõi tương thích, phản hồi sai lệch, quản lý bản sao |
| Ngừng sử dụng | Thông báo, chuyển người dùng, xử lý phụ thuộc và dữ liệu còn lưu theo chính sách |

Phân công nên trả lời được cả “ai làm?” và “ai quyết định khi có bất đồng?”.

### 5.1 Dùng RACI để làm rõ quyết định

RACI là cách mô tả vai trò trong một hoạt động có phạm vi xác định:

- **R – Responsible:** thực hiện công việc.
- **A – Accountable:** chịu trách nhiệm cuối cùng cho hoạt động hoặc quyết định đó.
- **C – Consulted:** được tham vấn trước hoặc trong quá trình làm.
- **I – Informed:** được thông báo.

Mỗi hàng trong bảng dưới đây được thiết kế có đúng một A để tránh trách nhiệm cuối cùng bị chia mờ. Một vai trò có thể vừa A vừa R. Tổ chức cần điều chỉnh theo thẩm quyền thực tế, không chép nguyên bảng để thay thế việc thống nhất.

Ví dụ cho sản phẩm “Thu tiền và hoàn tiền hằng ngày” thuộc miền Thanh toán:

| Hoạt động trong phạm vi sản phẩm | Owner sản phẩm Thanh toán | Steward Thanh toán | Kỹ sư dữ liệu | Đội nền tảng | Người dùng tài chính |
|---|---|---|---|---|---|
| Chốt phạm vi và ý nghĩa “tiền đã thu” | A | R | C | I | C |
| Ghi hợp đồng và quy tắc chất lượng đã duyệt | A | R | R | C | C |
| Triển khai logic biến đổi đúng hợp đồng | C | C | A/R | C | I |
| Vận hành tài nguyên nền tảng được cung cấp | I | I | C | A/R | I |
| Chấp thuận thay đổi ý nghĩa đầu ra | A | R | C | I | C |
| Điều phối thông báo tác động cho người dùng | A | R | R | I | I |

Bảng này không nói kỹ sư được thay đổi nghĩa của “tiền đã thu”. Kỹ sư chịu trách nhiệm triển khai đúng định nghĩa đã duyệt; việc thay đổi định nghĩa thuộc hàng quyết định khác.

Không nên gom “xử lý mọi sự cố từ nguồn đến dashboard” vào một hàng RACI duy nhất. Hãy tách điều phối sự cố sản phẩm, sửa nguồn, khôi phục hạ tầng và sửa mô hình. Một đầu mối điều phối vẫn cần theo dõi đến khi người dùng nhận được kết quả sử dụng được.

### 5.2 Xác định quyền quyết định, không chỉ người được gắn thẻ

Với mỗi trách nhiệm, ghi thêm:

- Những quyết định nào người đó được tự đưa ra?
- Trường hợp nào cần tham vấn hoặc phê duyệt?
- Kênh nhận yêu cầu và thời gian phản hồi đã thỏa thuận?
- Ai thay thế khi người chính vắng mặt?
- Bất đồng được chuyển đến đâu?

Nếu owner được yêu cầu bảo đảm độ tươi nhưng không thể ưu tiên tài nguyên hay thương lượng với đội nguồn, cần sửa cơ chế phân quyền hoặc điều chỉnh cam kết.

## 6. Gắn trách nhiệm vào sản phẩm dữ liệu

Một sản phẩm dữ liệu là đầu ra có người dùng xác định và có cam kết đủ rõ để họ sử dụng. Đầu ra có thể là bảng, tập view, luồng sự kiện, API hoặc gói dữ liệu. Không phải mọi bảng trung gian đều cần trở thành sản phẩm công bố riêng.

Phiếu sản phẩm tối thiểu có thể gồm:

| Nội dung | Ví dụ minh họa |
|---|---|
| Tên và mục đích | Thu tiền và hoàn tiền hằng ngày cho theo dõi tài chính vận hành |
| Miền chịu trách nhiệm | Thanh toán |
| Chủ sở hữu | Vai trò Payment Data Product Owner, có người phụ trách hiện tại |
| Đầu mối kỹ thuật | Nhóm vận hành pipeline Thanh toán |
| Cấp hạt | Một dòng cho một ngày nghiệp vụ và một loại tiền |
| Định nghĩa | Thu đã xác nhận và hoàn đã xác nhận được tổng hợp riêng |
| Đầu vào | Sự kiện thu/hoàn từ hợp đồng của miền Thanh toán |
| Phạm vi không cam kết | Không tự tuyên bố là doanh thu kế toán đã chốt |
| Chất lượng và độ tươi | Có chỉ số, ngưỡng, cửa sổ đo và hành vi khi không đạt |
| Chính sách | Phân loại dữ liệu, mục đích dùng, lưu giữ và truy cập đã thống nhất |
| Thay đổi và hỗ trợ | Phiên bản, lịch thông báo, kênh sự cố và hướng chuyển cấp |

### 6.1 Hợp đồng phải bao quát ngữ nghĩa

Schema chỉ cho biết trường có thể chứa gì về mặt cấu trúc. Hợp đồng còn cần giải thích khi nào một giá trị được tạo ra và người dùng được phép suy ra điều gì.

Ví dụ mô tả rút gọn cho một sự kiện thu tiền:

```yaml
product: payments.captured-events
version: 1
domain: payments
business_owner_role: payment_data_product_owner
technical_team: payment_data_engineering
grain: one_event_per_confirmed_capture
key: capture_id
event_time: captured_at
published_time: published_at
money:
  amount_unit: minor_currency_unit
  currency_field: currency_code
meaning: confirmed_capture_not_order_value
support_channel: payment-data-support
```

Đây là ví dụ tài liệu hợp đồng, không phải cấu hình sẵn để triển khai. Trước khi đưa vào hệ thống cần bổ sung schema, cơ chế xác thực hợp đồng, xử lý sự kiện lặp, định nghĩa xác nhận từ nguồn và chính sách liên quan.

Một số câu hỏi bắt buộc phải giải quyết:

- `capture_id` có ổn định qua lần phát lại không?
- Một đơn có nhiều capture được biểu diễn thế nào?
- Sự kiện đến trễ thuộc ngày nghiệp vụ nào?
- Khoản hoàn có sự kiện và khóa riêng hay được cập nhật vào bản ghi thu?
- Việc sửa sai được biểu diễn bằng cập nhật, phiên bản mới hay sự kiện bù?
- Khi nguồn xóa dữ liệu, các bản sao và đầu ra dẫn xuất cần xử lý ra sao?

Không nên gắn yêu cầu “khóa duy nhất” trực tiếp vào tầng raw nếu tầng đó cố ý giữ mọi lần nhận sự kiện. Khi đó cần kiểm tra tính duy nhất ở lớp đã chuẩn hóa theo hợp đồng và theo dõi trùng lặp tại ingestion.

### 6.2 Cam kết chất lượng cần có người phản ứng

Ví dụ thỏa thuận minh họa: dữ liệu tổng hợp của ngày D phải sẵn sàng trước 08:00 ngày D+1 theo múi giờ đã ghi trong hợp đồng. Để kiểm tra được, còn cần nêu:

- D được xác định theo thời gian sự kiện hay thời gian nhận?
- “Sẵn sàng” là job kết thúc, bảng được công bố hay đã qua kiểm tra?
- Dữ liệu đến trễ có được cập nhật lại không? Trong bao lâu?
- Có ngày ngoại lệ nào không, và ai chấp thuận?
- Nếu không đạt thì ai nhận cảnh báo, ai điều phối và người dùng nhìn thấy trạng thái gì?

Độ tươi của một job không đồng nghĩa với độ tươi của dữ liệu nghiệp vụ. Một job có thể chạy đúng lịch trên nguồn đã ngừng cập nhật. Vì vậy cần đo cả thời điểm dữ liệu nguồn, thời điểm nhận và thời điểm công bố khi phù hợp.

Ngưỡng chất lượng phải đi kèm hành động. Chẳng hạn: chặn công bố khi mất khóa bắt buộc; cho phép công bố có cảnh báo với một tỷ lệ dữ liệu đến trễ đã được chấp thuận. Không áp dụng ngưỡng minh họa cho mọi sản phẩm mà bỏ qua tác động nghiệp vụ.

## 7. Trách nhiệm trong pipeline dbt, Spark và điều phối

Công cụ giúp thực thi và quan sát trách nhiệm, nhưng không tự tạo ra quyền sở hữu.

### Với dbt

- Ghi owner, miền và liên kết hợp đồng trong metadata theo quy ước của dự án.
- Dùng kiểm thử cho giả định như khóa, giá trị bắt buộc và quan hệ giữa mô hình.
- Liên kết mô hình công bố với tài liệu định nghĩa và nhóm tiêu thụ.
- Phân biệt lỗi kiểm thử do quy tắc đã lỗi thời với lỗi dữ liệu thật; không xóa kiểm thử chỉ để pipeline xanh.

Một kiểm thử `not_null` đạt không chứng minh “tiền đã thu” được hiểu đúng. Kiểm tra kỹ thuật phải bổ sung cho việc thống nhất ngữ nghĩa.

### Với Spark và xử lý luồng

- Chỉ định nhóm phụ trách checkpoint, phục hồi, phát lại và dữ liệu đến trễ.
- Nêu ai quyết định quy tắc khử trùng lặp và giới hạn dữ liệu trễ được chấp nhận.
- Kiểm tra ảnh hưởng của phát lại đối với bảng đích và các đầu ra phụ.
- Tách lỗi tài nguyên thực thi khỏi lỗi logic biến đổi và lỗi nguồn.

Không hứa “không bao giờ trùng” chỉ vì đã có checkpoint. Đảm bảo cuối cùng còn phụ thuộc vào khóa sự kiện, cách ghi đích và thiết kế xử lý lại.

### Với công cụ điều phối và DataOps

Mỗi workflow công bố cần có:

- Nhóm nhận cảnh báo, người trực và người thay thế.
- Runbook khôi phục và điều kiện được chạy lại.
- Quyền phê duyệt backfill có thể thay đổi kết quả đã công bố.
- Điểm kiểm soát chất lượng trước khi công bố.
- Lịch sử thay đổi, kết quả kiểm tra và liên kết tới phiên bản triển khai.

Quyền chạy lại job không đồng nghĩa quyền tự sửa số liệu lịch sử. Một backfill có thể cần phối hợp với người dùng vì dashboard, báo cáo hoặc bản xuất dữ liệu cũ sẽ thay đổi.

## 8. Phụ thuộc liên miền và “nguồn chuẩn”

Một tổ chức không nhất thiết có một nguồn chuẩn duy nhất cho mọi câu hỏi. Cần chỉ rõ nguồn có thẩm quyền cho thuộc tính và ngữ cảnh nào.

Ví dụ:

- Miền Đơn hàng có thẩm quyền với trạng thái chấp nhận đơn.
- Miền Thanh toán có thẩm quyền với giao dịch thu tiền đã xác nhận.
- Miền Giao vận có thẩm quyền với sự kiện xác nhận giao.
- Một sản phẩm báo cáo tài chính có thể áp dụng quy tắc ghi nhận riêng được bộ phận có thẩm quyền phê duyệt.

Khi các con số khác nhau, cần kiểm tra cấp hạt, phạm vi, thời gian và định nghĩa trước khi kết luận một nguồn sai.

### 8.1 Ai chịu trách nhiệm cho phép nối?

Nếu sản phẩm phân tích nối đơn và giao dịch:

- Miền nguồn chịu trách nhiệm cho khóa và quan hệ được công bố trong hợp đồng của mình.
- Đội tạo sản phẩm kết hợp chịu trách nhiệm chọn đúng cấp hạt và tránh nhân bản giá trị.
- Người duyệt ngữ nghĩa xác nhận cách diễn giải khi thiếu hoặc có nhiều bản ghi liên quan.
- Người tiêu thụ phải được biết giới hạn phủ dữ liệu và dữ liệu chưa đối soát.

Một đơn có hai dòng hàng và ba sự kiện thanh toán không thể nối thẳng ở cấp `order_id` rồi cộng tiền mà không xem xét nhân bản. Có owner cho cả hai nguồn vẫn chưa đủ; phép biến đổi kết hợp cũng phải có owner.

### 8.2 Lineage hỗ trợ điều phối, không thay thế phân công

Lineage cho biết đầu ra phụ thuộc vào đâu. Danh mục sở hữu cho biết ai chịu trách nhiệm. Cần kết hợp hai thông tin để:

- Tìm người cần tham vấn trước thay đổi schema hoặc ý nghĩa.
- Xác định sản phẩm bị ảnh hưởng khi một nguồn sai.
- Biết cần thông báo nhóm tiêu thụ nào.
- Kiểm tra dữ liệu nhạy cảm đi đến những bản sao nào.

Lineage tự động có thể không nhìn thấy bản xuất thủ công, spreadsheet hoặc phép biến đổi ngoài công cụ được theo dõi. Những phụ thuộc quan trọng còn thiếu phải được khai báo bổ sung.

## 9. Thay đổi và sự cố: nơi kiểm chứng quyền sở hữu

### 9.1 Thay đổi định nghĩa hoặc schema

Quy trình tối thiểu:

1. Miền đề xuất mô tả thay đổi, lý do và dữ liệu bị tác động.
2. Đánh giá cả tương thích cấu trúc lẫn tương thích ngữ nghĩa.
3. Tìm người tiêu thụ qua catalog, lineage và các khai báo phụ thuộc.
4. Thống nhất phiên bản, giai đoạn chuyển tiếp và cách kiểm chứng.
5. Triển khai có khả năng quay lui hoặc phục hồi phù hợp.
6. Xác nhận người tiêu thụ quan trọng đã chuyển trước khi ngừng phiên bản cũ.

Thêm một cột tùy chọn có thể không phá parser nhưng thay đổi cách định nghĩa “đã thanh toán” có thể làm sai báo cáo mà không đổi schema. Không đánh giá tác động chỉ bằng diff tên cột.

### 9.2 Xử lý sự cố liên miền

Ví dụ sự kiện hoàn tiền đến muộn làm số thu ròng hiển thị quá cao:

- Đội sản phẩm phát hiện và điều phối tác động tới đầu ra.
- Đội nguồn Thanh toán xác định vì sao sự kiện bị chậm.
- Đội pipeline kiểm tra ingestion, biến đổi và khả năng phát lại.
- Owner cùng người có thẩm quyền quyết định chặn công bố, công bố kèm cảnh báo hay giữ phiên bản gần nhất còn hợp lệ.
- Nhóm hỗ trợ thông báo sản phẩm bị ảnh hưởng và thời điểm cập nhật tiếp theo.

Sau khi sửa kỹ thuật, còn phải kiểm tra lại dữ liệu và người dùng đã nhận được trạng thái đúng chưa. “Job đã xanh” chưa đủ để đóng sự cố.

Báo cáo sau sự cố nên chỉ ra phần trách nhiệm hoặc hợp đồng cần sửa, không chỉ ghi tên người gây lỗi. Nếu không ai có quyền quyết định dùng số liệu nào khi đối soát lệch, đó là một lỗ hổng quản trị cần khắc phục.

## 10. Quản trị chung và tự chủ theo miền

Trao quyền cho miền không có nghĩa để mỗi đội tự đặt mọi quy tắc.

Một mô hình có thể kết hợp:

**Yêu cầu chung ở cấp tổ chức**

- Phân loại và bảo vệ dữ liệu.
- Nguyên tắc truy cập, lưu giữ và xử lý yêu cầu liên quan đến dữ liệu.
- Mẫu hợp đồng, metadata bắt buộc và khả năng kiểm toán.
- Cách khai báo owner, người thay thế và kênh chuyển cấp.
- Yêu cầu thông báo thay đổi và quản lý phiên bản.

**Quyết định trong miền**

- Ý nghĩa nghiệp vụ và thuật ngữ trong phạm vi được giao.
- Ưu tiên sản phẩm và cải tiến chất lượng.
- Mô hình công bố phù hợp với người dùng.
- Quy tắc chất lượng cụ thể và cách khắc phục.
- Mức dịch vụ khả thi trong nguồn lực và thỏa thuận hiện có.

Đội nền tảng nên cung cấp cách thực hiện các yêu cầu chung một cách nhất quán. Miền không cần tự viết lại cơ chế logging, cấp quyền hay thu thập metadata cho từng pipeline, nhưng vẫn chịu trách nhiệm khai báo đúng nội dung và sử dụng đúng khả năng được cung cấp.

## 11. Bài tập tình huống

### Đề bài

Một doanh nghiệp có ba nhóm:

- Nhóm Đơn hàng quản lý đơn và dòng hàng. Một đơn có thể có nhiều dòng.
- Nhóm Thanh toán quản lý giao dịch thu và hoàn. Một đơn có thể có nhiều giao dịch thu; mỗi khoản hoàn có mã riêng.
- Nhóm Phân tích xây dựng bảng “Thu ròng theo ngày đặt đơn”, dùng dữ liệu từ hai nhóm trên.

Người dùng tài chính phát hiện tổng thu ròng trong bảng khác tổng thu trừ hoàn của hệ thống Thanh toán trong cùng một ngày. Pipeline đều chạy thành công. Chưa có tài liệu chỉ rõ ngày được dùng là ngày đặt đơn hay ngày giao dịch.

Hãy thực hiện:

1. Xác định miền có thẩm quyền cho đơn, thu và hoàn.
2. Chỉ định owner cho bảng kết hợp, tách khỏi owner của dữ liệu nguồn.
3. Nêu ít nhất bốn thông tin cần làm rõ trước khi kết luận nguồn sai.
4. Phân công việc điều phối sự cố, xác nhận định nghĩa, sửa logic và sửa nguồn.
5. Đề xuất hai kiểm tra kỹ thuật và một quyết định quản trị giúp tránh tái diễn.

### Gợi ý tự đối chiếu

1. Miền Đơn hàng có thẩm quyền về đơn; miền Thanh toán có thẩm quyền về thu và hoàn đã công bố. Điều này không tự quyết định ngữ nghĩa của một chỉ số tổng hợp mới.
2. Bảng kết hợp cần owner sản phẩm được chỉ định rõ. Nhóm Phân tích có thể phụ trách xây dựng và vận hành; người chịu trách nhiệm duyệt ý nghĩa phục vụ tài chính phải có thẩm quyền và được ghi nhận, không mặc định là kỹ sư viết SQL.
3. Cần làm rõ ngày nghiệp vụ, múi giờ, cấp hạt, trạng thái giao dịch được tính, cách ghi nhận hoàn, dữ liệu đến trễ và phạm vi loại tiền. Không cộng trực tiếp các loại tiền khác nhau nếu chưa có quy tắc quy đổi.
4. Đầu mối sản phẩm điều phối; steward và người có thẩm quyền nghiệp vụ thống nhất định nghĩa; kỹ sư sửa mô hình; đội Thanh toán sửa nguồn nếu điều tra chứng minh có lỗi nguồn.
5. Kiểm tra kỹ thuật có thể gồm phát hiện nhân bản do nối dòng hàng với giao dịch và đối soát theo cùng cấp hạt, thời gian, loại tiền. Quyết định quản trị là duyệt hợp đồng chỉ số, chỉ định owner và công bố khác biệt giữa báo cáo theo ngày đặt đơn với báo cáo theo ngày giao dịch.

Chỉ riêng việc hai tổng không bằng nhau chưa chứng minh có lỗi. Nếu chúng dùng hai trục thời gian khác nhau, có thể cả hai đều đúng cho hai câu hỏi khác nhau. Khi đó cần đổi tên, ghi rõ mục đích và tránh để người dùng so sánh như cùng một đại lượng.

## 12. Checklist trước khi công bố

- [ ] Miền được xác định bằng ngữ nghĩa và quy tắc nghiệp vụ, không chỉ bằng vị trí bảng.
- [ ] Mỗi sản phẩm có owner có thẩm quyền, đầu mối kỹ thuật, người thay thế và kênh liên hệ.
- [ ] Trách nhiệm của nguồn, ingestion, biến đổi, công bố và tiêu thụ được phân biệt.
- [ ] Cấp hạt, khóa, thời gian, đơn vị và phạm vi sử dụng được ghi trong hợp đồng.
- [ ] Mọi chỉ số chất lượng quan trọng có cách đo, người nhận cảnh báo và hành động khi không đạt.
- [ ] Phụ thuộc liên miền có hợp đồng và thông tin lineage phù hợp.
- [ ] Thay đổi ý nghĩa, backfill và ngừng phiên bản có người quyết định và cách thông báo.
- [ ] Truy cập và lưu giữ tuân theo chính sách chung, không phụ thuộc vào quyết định tùy ý của owner.
- [ ] Người dùng biết đâu là dữ liệu đã công bố, đâu là dữ liệu trung gian chưa có cam kết.

## Kết luận

Xác định miền nghiệp vụ là xác định nơi dữ liệu có ý nghĩa và nơi quyết định có thẩm quyền được đưa ra. Chỉ định chủ sở hữu là biến ranh giới đó thành trách nhiệm thực tế: có quyền quyết định, nguồn lực, hợp đồng, kênh hỗ trợ và cơ chế bàn giao.

Trong một hệ thống kho dữ liệu hoặc lakehouse, pipeline có thể đi qua nhiều miền và nhiều công cụ. Điều cần giữ rõ xuyên suốt là ai bảo đảm ý nghĩa dữ liệu, ai vận hành từng đoạn và ai chịu trách nhiệm với đầu ra mà người dùng đang dựa vào.
