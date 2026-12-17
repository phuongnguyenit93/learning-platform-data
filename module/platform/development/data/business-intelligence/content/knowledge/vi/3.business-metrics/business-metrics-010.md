# Xây dựng từ điển chỉ số và xử lý định nghĩa khác nhau giữa phòng ban

## 1. Vì sao cùng một chỉ số lại cho ra nhiều con số?

Trong hệ thống **Business Intelligence (BI)**, một cuộc họp có thể xuất hiện ba con số được cùng gọi là “doanh thu”: Marketing báo 3,5 triệu đồng, Kinh doanh báo 2,8 triệu đồng, còn bộ phận theo dõi giao hàng báo 1,8 triệu đồng. Việc các con số khác nhau **chưa đủ để kết luận dữ liệu sai**. Có thể mỗi nhóm đang đo một sự kiện khác nhau: đơn được tạo, đơn đã thanh toán, hay giá trị hàng đã giao sau hoàn tiền.

Vấn đề trở nên nghiêm trọng khi cả ba báo cáo cùng ghi nhãn “doanh thu”, không nói rõ thời điểm ghi nhận, tập đơn được tính và quy tắc loại trừ. Người ra quyết định không thể so sánh đúng; nhóm phân tích mất nhiều thời gian giải thích, đối soát thủ công; những thay đổi công thức không có người chịu trách nhiệm.

**Từ điển chỉ số** (*metric dictionary*) giải quyết phần định nghĩa và quản trị: mỗi chỉ số có một mã định danh, mô tả nghiệp vụ, quy tắc tính, nguồn dữ liệu, phạm vi sử dụng, người phê duyệt và lịch sử thay đổi rõ ràng. Đây là nền tảng để xây cùng một logic báo cáo trong **Excel, Power BI, Tableau hoặc Looker** của module `BUSINESS_INTELLIGENCE`.

### Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của từ điển chỉ số đối với việc chuẩn hóa báo cáo và quyết định kinh doanh.
2. Soạn một bản định nghĩa chỉ số đủ rõ về công thức, tập đối tượng, độ hạt, thời gian, đơn vị, ngoại lệ và người sở hữu.
3. Phân loại bất đồng giữa phòng ban thành **khác nghĩa nghiệp vụ**, **khác phạm vi/thời gian**, **lỗi dữ liệu** hoặc **lỗi triển khai**.
4. Lập bảng đối soát từ một con số sang con số khác mà không “ép” các metric có mục đích khác nhau thành một.
5. Thiết kế quy trình thảo luận, phê duyệt, quản lý phiên bản và kiểm tra tính nhất quán của chỉ số trên các công cụ.

## 2. Từ điển chỉ số là gì và không phải là gì?

**Từ điển chỉ số** là danh mục định nghĩa được quản lý có chủ sở hữu, nơi người dùng tra cứu cách hiểu và cách tính từng đại lượng kinh doanh. Nó thường là một phần của hệ thống quản trị dữ liệu và có liên kết với mô hình dữ liệu, dashboard, tài liệu nghiệp vụ và quy trình thay đổi.

| Thành phần | Mục đích | Ví dụ |
|---|---|---|
| **Thuật ngữ nghiệp vụ** (*business glossary*) | Thống nhất ý nghĩa của khái niệm dùng trong tổ chức. | “Đơn hàng hợp lệ”, “cửa hàng hoạt động”, “khách hàng mới”. |
| **Từ điển chỉ số** (*metric dictionary*) | Định nghĩa phép đo cụ thể có công thức, thời gian, đơn vị, tập dữ liệu và trách nhiệm. | `PAID_ORDER_NET`: tổng giá trị sau giảm giá của đơn đã thanh toán. |
| **Danh mục KPI** | Nêu metric nào là chỉ số trọng yếu của mục tiêu kinh doanh, ai chịu trách nhiệm và đánh giá khi nào. | Trưởng kinh doanh theo dõi tỷ lệ hoàn thành kế hoạch doanh số tuần. |
| **Bảng mục tiêu/ngưỡng** | Lưu giá trị cần đạt và ranh giới kích hoạt kiểm tra; có thể thay đổi theo kỳ hoặc đơn vị. | Target cửa hàng A: 200 triệu/tuần; cảnh báo nếu dưới 95% target. |
| **Lớp ngữ nghĩa** (*semantic layer*) | Hiện thực hóa những định nghĩa đã thống nhất trong mô hình tính toán để nhiều báo cáo tái sử dụng. | Measure doanh số thuần tính theo quy tắc hợp lệ. |
| **Tài liệu dòng dữ liệu** (*lineage*) | Chỉ ra dữ liệu bắt đầu từ nguồn nào và đi qua các phép biến đổi nào. | Đơn hàng → giao dịch thanh toán → bảng chuẩn hóa → báo cáo. |

Từ điển trả lời **“chúng ta nhất trí đo cái gì và như thế nào?”**; lớp ngữ nghĩa và mã xử lý trả lời **“hệ thống thực hiện phép đo đó ra sao?”**. Một bảng Excel ghi tên chỉ số mà thiếu định nghĩa, chủ sở hữu, ngày hiệu lực thì mới là danh sách tên gọi, chưa phải từ điển đáng tin cậy.

Một **metric** có thể được chọn làm **KPI** khi gắn với mục tiêu và trách nhiệm đánh giá. **Target** và **ngưỡng cảnh báo** là thông tin liên quan nhưng cần quản lý riêng theo kỳ, phạm vi và quyền phê duyệt; không nên sửa công thức metric chỉ vì mục tiêu kinh doanh đổi.

## 3. Những thông tin bắt buộc của một bản ghi chỉ số

### 3.1. Mẫu cấu trúc từ điển

Một bản ghi cần đủ thông tin để người khác có thể **tính lại, giải thích, so sánh và kiểm chứng** kết quả:

| Nhóm | Trường cần quản lý | Câu hỏi kiểm tra |
|---|---|---|
| Nhận diện | `metric_id`, tên chính thức, tên viết tắt, bí danh | Có phân biệt rõ với các chỉ số gần nghĩa? Mã có ổn định qua các báo cáo? |
| Mục đích | Câu hỏi kinh doanh, quyết định được hỗ trợ, nhóm sử dụng | Chỉ số phục vụ ai, vì sao cần theo dõi? |
| Định nghĩa | Mô tả một câu, công thức nghiệp vụ, cấu phần tử số/mẫu số nếu là tỷ lệ | Người dùng có thể tính lại mà không phải đoán nghĩa? |
| Đối tượng | Tập bản ghi đủ điều kiện, trường hợp loại trừ, quy tắc khử trùng | “Một đơn” hoặc “một khách” được xác định ra sao? |
| Mức chi tiết | Độ hạt dữ liệu nguồn và độ hạt công bố, chiều phân tích cho phép | Được tính theo đơn, ngày, cửa hàng, khu vực hay khách hàng? |
| Thời gian | Sự kiện ghi nhận, kỳ báo cáo, lịch tuần/tháng, múi giờ, thời điểm chốt (*as-of*) | Dữ liệu thuộc kỳ nào, khi nào được coi là hoàn tất? |
| Giá trị | Đơn vị, tiền tệ, quy tắc quy đổi, làm tròn, dấu âm | Có đang so VND với nghìn VND hoặc ngày với tháng? |
| Tổng hợp | Cộng được hay không; quy tắc tổng hợp tỷ lệ, ảnh chụp tồn và distinct count | Có thể cộng theo sản phẩm, cửa hàng, thời gian không? |
| Nguồn | Hệ thống/bảng/cột nguồn, khóa liên kết, phiên bản biến đổi, liên kết dòng dữ liệu | Lấy từ đâu và đường đi đến báo cáo là gì? |
| Chất lượng | Tình huống dữ liệu thiếu, trễ, 0, lỗi, trùng, ngoại lệ | Khi nào báo “chưa đủ dữ liệu” thay vì trả 0? |
| Vận hành | Tần suất cập nhật, hạn hoàn thành, độ trễ chấp nhận, người trực xử lý lỗi | Có dữ liệu trước thời điểm phải quyết định không? |
| Quản trị | Người sở hữu nghiệp vụ, người quản trị dữ liệu, nhóm triển khai, trạng thái duyệt | Ai có quyền thay đổi ý nghĩa và phê duyệt? |
| Liên hệ kế hoạch | Mã target, quy tắc cảnh báo, chiều tốt/xấu, kỳ áp dụng | Mục tiêu/ngưỡng có cùng phạm vi với metric không? |
| Kiểm chứng | Bộ ví dụ có kết quả kỳ vọng, phép đối soát, mức chênh lệch cho phép | Hai công cụ chạy cùng dữ liệu có cho cùng kết quả không? |
| Vòng đời | Phiên bản, ngày hiệu lực, ngày xem xét, lịch sử thay đổi, metric thay thế | Công thức đổi từ khi nào và có ảnh hưởng lịch sử không? |

Không phải mọi tổ chức đều cần một ứng dụng quản trị dữ liệu riêng để bắt đầu. Với nhóm nhỏ, một bảng tính có các cột trên, mã định danh, quyền chỉnh sửa và quy trình duyệt rõ ràng đã hữu ích. Khi hệ thống lớn hơn, có thể đồng bộ định nghĩa vào kho metadata và lớp ngữ nghĩa.

### 3.2. Nguyên tắc đặt tên và mã định danh

- **Tên hiển thị** phải nói rõ điều kiện quan trọng, ví dụ “Giá trị đơn đã thanh toán sau giảm giá”; tránh “Doanh thu 1”, “Sales Amount” không rõ nghĩa.
- **Mã ổn định** nên nhất quán, ví dụ `PAID_ORDER_NET`; không đổi mã vì đổi nhãn giao diện. Khi thay đổi ý nghĩa bất tương thích, tạo phiên bản mới như `PAID_ORDER_NET_V2` hoặc lưu `metric_id` cùng `definition_version` có ngày hiệu lực.
- **Tên đồng nghĩa/bí danh** giúp tìm kiếm, nhưng không được dẫn người dùng đến một metric sai nghĩa. Bí danh “doanh thu” quá rộng nên cần trang chọn nghĩa hoặc phân biệt theo ngữ cảnh.
- **Một metric, một định nghĩa được duyệt tại từng thời điểm hiệu lực**; các trường hợp dùng công thức khác hợp lệ cần mã riêng hoặc biến thể được mô tả minh bạch.
- **Giữ định nghĩa độc lập với cách hiển thị:** giá trị 1.800 nghìn VND có thể hiển thị 1,8 triệu VND nhưng không biến thành metric mới.

### 3.3. Quy tắc tổng hợp và quyền so sánh

Từ điển phải ghi rõ tính chất của phép đo:

| Kiểu dữ liệu | Ví dụ | Cách tổng hợp phù hợp |
|---|---|---|
| Số tiền giao dịch không trùng, cùng đơn vị | Doanh số sau giảm giá | Cộng theo kỳ, cửa hàng nếu nguồn đã khử trùng và không nhân dòng do join. |
| Ảnh chụp trạng thái | Tồn kho cuối ngày | Cộng qua cửa hàng tại cùng thời điểm; không cộng trực tiếp tồn cuối từng ngày để có “tồn tháng”. |
| Tỷ lệ | Tỷ lệ hoàn thành giao hàng | Tổng tử số / tổng mẫu số cùng tập, tránh lấy trung bình tỷ lệ của các nhóm khác mẫu số. |
| Đối tượng duy nhất | Khách hàng mua hàng | Khử trùng theo định danh và phạm vi toàn kỳ; không cộng các số distinct ở hai kênh nếu khách có thể xuất hiện hai nơi. |
| Giá trị bình quân | Giá trị đơn hàng trung bình | Tổng giá trị hợp lệ / tổng số đơn hợp lệ, với cùng quy tắc loại trừ. |

Ví dụ, cửa hàng A có 80 đơn đúng hẹn trên 100 đơn đến hạn (80%), cửa hàng B có 45 trên 50 (90%). Tỷ lệ chung là **(80 + 45) / (100 + 50) = 83,33%**, không phải trung bình không trọng số **85%**. Nếu dashboard hiển thị 85% mà gọi là tỷ lệ toàn vùng, định nghĩa tổng hợp đã sai.

## 4. Tình huống xuyên suốt: ba phòng ban và “doanh thu”

Xét doanh nghiệp thương mại điện tử giả định có năm đơn hàng tạo ngày **03/11/2026**, ghi nhận theo múi giờ **Asia/Ho_Chi_Minh**. Tất cả trạng thái bên dưới là **ảnh chụp lúc 23:59:59 cùng ngày**. Giá trị dùng đơn vị **nghìn VND**; giả sử không có thuế, phí giao hàng, giao dịch đa tiền tệ hoặc điều chỉnh ở kỳ khác. Các khoản hoàn tiền được xác nhận trong cùng ngày.

| Đơn | Trạng thái cuối ngày | Giá gốc đơn | Giảm giá | Đã hoàn tiền |
|---|---|---:|---:|---:|
| DH01 | Đã thanh toán, giao xong | 1.200 | 100 | 0 |
| DH02 | Đã thanh toán, chưa giao | 800 | 0 | 0 |
| DH03 | Hủy trước thanh toán | 500 | 50 dự kiến, chưa áp dụng | 0 |
| DH04 | Đã thanh toán, giao xong | 600 | 100 | 200 |
| DH05 | Đã thanh toán, giao xong | 400 | 0 | 0 |

Ba phòng ban đưa ra ba định nghĩa **có thể hữu ích với ba quyết định khác nhau**:

| Phòng ban | Metric cần xem | Quy tắc trong ví dụ | Kết quả |
|---|---|---|---:|
| Marketing | **Giá trị gốc đơn tạo mới** (`ORDER_CREATED_GROSS`) | Tổng giá gốc mọi đơn vừa tạo, kể cả đơn sau đó hủy. | **3.500** |
| Kinh doanh | **Giá trị đơn đã thanh toán sau giảm giá** (`PAID_ORDER_NET`) | Chỉ đơn đã thanh toán, sau giảm giá thực áp dụng; chưa trừ hoàn tiền. | **2.800** |
| Vận hành giao hàng | **Giá trị đơn đã giao sau giảm giá và hoàn tiền** (`DELIVERED_NET_AFTER_REFUND`) | Chỉ đơn đã thanh toán và giao xong, trừ giảm giá thực tế và hoàn tiền đã xác nhận. | **1.800** |

**Đơn vị tất cả kết quả trong bảng là nghìn VND.** Đây là định nghĩa minh họa để phân tích khác biệt, **không mặc định metric thứ ba là doanh thu kế toán được ghi nhận**. Việc ghi nhận doanh thu tài chính trong thực tế còn phụ thuộc chính sách kế toán, điều kiện chuyển giao, thuế, nghĩa vụ hoàn trả và các điều chỉnh liên quan; bộ phận kế toán cần duyệt định nghĩa riêng nếu báo cáo mang nhãn doanh thu tài chính.

### 4.1. Tính từng chỉ số một cách truy vết được

**Giá trị gốc đơn tạo mới**:

```text
ORDER_CREATED_GROSS
= 1.200 + 800 + 500 + 600 + 400
= 3.500 nghìn VND
```

Chỉ số này có thể giúp Marketing đánh giá quy mô đơn được tạo từ chiến dịch, nhưng nếu dùng để kết luận **tiền đã thu** sẽ thổi phồng kết quả vì gồm cả đơn hủy và chưa giao.

**Giá trị đơn đã thanh toán sau giảm giá**:

```text
PAID_ORDER_NET
= (1.200 - 100) + 800 + (600 - 100) + 400
= 1.100 + 800 + 500 + 400
= 2.800 nghìn VND
```

DH03 không được tính vì chưa thanh toán. Khoản “50 giảm giá dự kiến” của DH03 **không phải giảm giá đã thực hiện**, nên không lấy nó trừ khỏi số tiền của các đơn đã thanh toán.

**Giá trị đơn đã giao sau giảm giá và hoàn**:

```text
DELIVERED_NET_AFTER_REFUND
= (1.200 - 100) + (600 - 100 - 200) + 400
= 1.100 + 300 + 400
= 1.800 nghìn VND
```

DH02 chưa giao nên được loại khỏi metric này dù đã thanh toán. Khoản hoàn 200 của DH04 được tính một lần theo quy tắc đã nêu.

### 4.2. Cầu nối đối soát giữa ba con số

Thay vì chọn ngay “bộ phận nào đúng”, nhóm BI lập **bảng cầu nối** (*reconciliation bridge*) với nguyên nhân chênh lệch:

| Bước | Điều chỉnh | Giá trị sau bước (nghìn VND) |
|---|---:|---:|
| Giá gốc tất cả đơn tạo mới | — | **3.500** |
| Loại giá gốc đơn hủy trước thanh toán DH03 | −500 | 3.000 |
| Trừ giảm giá thực áp dụng trên đơn đã thanh toán | −200 | **2.800** |
| Loại giá trị sau giảm giá của DH02 chưa giao | −800 | 2.000 |
| Trừ hoàn tiền xác nhận của DH04 đã giao | −200 | **1.800** |

Như vậy:

- Marketing so với Kinh doanh lệch **700 nghìn VND**: 500 nghìn giá gốc đơn hủy và 200 nghìn giảm giá thực áp dụng.
- Kinh doanh so với Vận hành giao hàng lệch **1.000 nghìn VND**: 800 nghìn đơn chưa giao và 200 nghìn hoàn tiền.
- Marketing so với Vận hành giao hàng lệch **1.700 nghìn VND**, giải thích bằng toàn bộ các bước trong cầu nối.

**Kết luận nghiệp vụ:** ba metric không thay thế lẫn nhau. Có thể giữ cả ba với **tên, mã, mục đích và thời điểm ghi nhận riêng**. Nếu một báo cáo cho cuộc họp dùng chữ “doanh thu” chung, người sở hữu nghiệp vụ phải chọn rõ metric nào phục vụ quyết định đang xét.

### 4.3. Phạm vi giả định và tình huống thực tế phức tạp hơn

Ví dụ cố tình đơn giản hóa: mọi đơn được tạo trong cùng ngày; thanh toán, giao hàng và hoàn tiền cũng xảy ra trước mốc chốt. Trong thực tế, **đơn tạo ngày 03/11 có thể giao ngày 05/11 hoặc hoàn ngày 20/11**. Khi đó phải xác định chỉ số dùng:

1. **Phương pháp theo nhóm đơn tạo trong kỳ** (*cohort by order creation*): theo dõi tiến trình của các đơn tạo vào ngày/kỳ cụ thể, chấp nhận rằng số lịch sử có thể thay đổi khi đơn hoàn tất sau đó.
2. **Phương pháp theo sự kiện phát sinh trong kỳ** (*event-based*): tổng các sự kiện thanh toán, giao, hoàn phát sinh trong kỳ, dù đơn được tạo ở kỳ khác.
3. **Ảnh chụp tại thời điểm chốt** (*as-of snapshot*): tính trạng thái đã biết tại mốc chốt và quy định có cho điều chỉnh lại lịch sử hay không.

Ba phương pháp trả lời các câu hỏi khác nhau. Đối soát chỉ có ý nghĩa khi **cùng thời điểm chốt, cùng tập đối tượng, cùng quy tắc xử lý thay đổi trạng thái và cùng đơn vị**. Nếu kết hợp hai phương pháp mà không nói rõ, bảng cầu nối đơn giản sẽ không đủ; cần đối soát theo thời gian và dòng sự kiện.

## 5. Nhận diện đúng bản chất bất đồng

Khi hai báo cáo cùng tên nhưng khác số, hãy phân loại trước khi sửa công thức:

| Loại bất đồng | Dấu hiệu | Cách xác minh và xử lý |
|---|---|---|
| **Khác khái niệm nghiệp vụ** | Kinh doanh đo đơn thanh toán; Marketing đo đơn tạo. | Làm rõ quyết định cần hỗ trợ, đặt tên và mã metric riêng; viết cầu nối số liệu. |
| **Khác thời điểm ghi nhận** | Một nhóm theo ngày đặt đơn, nhóm khác theo ngày hoàn tất; lệch múi giờ. | So sự kiện gốc, lịch ngày/kỳ, `as-of` và quy tắc điều chỉnh lịch sử. |
| **Khác tập dữ liệu/phạm vi** | Một nhóm có đơn hủy, một nhóm loại; khác cửa hàng, sản phẩm hoặc kênh. | Chốt bộ lọc, phân quyền, điều kiện hợp lệ và danh sách khóa đối tượng. |
| **Khác độ hạt/tổng hợp** | Join nhiều dòng làm nhân đôi tiền; trung bình đơn giản các tỷ lệ. | Truy vết khóa, kiểm tra quan hệ một-nhiều, tính lại từ tử số/mẫu số và độ hạt đúng. |
| **Khác chất lượng/độ mới** | Bảng nhập liệu thiếu, giao dịch trùng, nguồn cập nhật trễ. | Đối chiếu thời gian làm mới, dữ liệu gốc, số dòng hợp lệ và trạng thái chất lượng. |
| **Khác cách hiển thị** | Một báo cáo làm tròn theo triệu, một báo cáo theo nghìn; dấu % khác. | So giá trị chưa làm tròn, tiền tệ, đơn vị và cách định dạng. |
| **Khác phiên bản định nghĩa** | Một dashboard đã áp dụng quy tắc mới, file Excel còn dùng quy tắc cũ. | Kiểm tra phiên bản, ngày hiệu lực, danh sách báo cáo phụ thuộc và kế hoạch chuyển đổi. |

**Không phải mọi khác biệt đều là lỗi.** Lỗi xảy ra khi báo cáo tuyên bố dùng cùng một metric cùng phiên bản, kỳ, nguồn và bộ lọc nhưng cho kết quả không phù hợp; còn sự khác nhau có chủ đích về nghiệp vụ cần được ghi thành **hai định nghĩa được phân biệt minh bạch**.

### 5.1. Những câu hỏi cần đặt ngay khi họp đối soát

1. Hai nhóm đang nói về **cùng quyết định** hay hai quyết định khác nhau?
2. “Một bản ghi” là **một đơn, dòng đơn, thanh toán, lượt giao** hay ảnh chụp trạng thái?
3. Hai bên có cùng **mốc thời gian, múi giờ, kỳ chốt, phạm vi cửa hàng và nguồn** không?
4. Trạng thái **hủy, hoàn, trễ, chưa xử lý, dữ liệu thiếu** được tính vào đâu?
5. Bộ lọc, phân quyền hoặc công thức tính tổng có làm khác kết quả không?
6. Chênh lệch bắt đầu từ **những khóa bản ghi cụ thể** nào?
7. Ai có thẩm quyền quyết định **định nghĩa chính thức và trường hợp sử dụng** sau đối soát?

Câu hỏi “Số nào là số đúng?” chỉ hữu ích sau khi hai bên đã đồng ý “đang đo cái gì”.

## 6. Quy trình xử lý tranh chấp định nghĩa giữa phòng ban

### Bước 1 — Thu thập bằng chứng của cả hai phía

Ghi lại tên báo cáo, ảnh/chụp số liệu, đường dẫn công thức, bộ lọc, thời điểm tải, đơn vị và tài khoản sử dụng (nếu khác phân quyền). Yêu cầu mỗi nhóm mô tả bằng **một câu quyết định** mà số liệu hỗ trợ. Tránh ghi nhận quan điểm miệng “bên tôi dùng lâu rồi nên đúng” như một bằng chứng định nghĩa.

### Bước 2 — Lập bảng so sánh định nghĩa theo cùng khung

| Yếu tố | Định nghĩa của nhóm A | Định nghĩa của nhóm B | Kết luận tạm |
|---|---|---|---|
| Mục đích | Giá trị đơn tạo từ chiến dịch | Giá trị đơn thanh toán | Khác câu hỏi nghiệp vụ |
| Sự kiện ghi nhận | `order_created_at` | `paid_at` | Khác mốc thời gian |
| Tập đối tượng | Mọi đơn tạo | Chỉ đơn đã thanh toán | Khác điều kiện lọc |
| Điều chỉnh | Chưa trừ giảm giá | Trừ giảm giá đã áp dụng | Khác quy tắc tính |
| Kỳ và mốc chốt | Ngày tạo, cuối ngày | Ngày thanh toán, cuối ngày | Cần xác minh quy tắc ngày |
| Người dùng | Marketing | Kinh doanh | Có thể cần hai metric riêng |

Đừng cố thống nhất tên trước khi thống nhất ý nghĩa. Mỗi khác biệt cần được đánh dấu **đã xác nhận**, **giả định** hoặc **chưa giải quyết**.

### Bước 3 — Đưa về một tập kiểm chứng có thể tái tạo

Chọn một kỳ nhỏ, lưu **danh sách khóa bản ghi gốc**, lấy dữ liệu đến cùng mốc chốt, chỉ rõ join và bộ lọc; tính lại từng công thức. Đối với tỷ lệ, giữ **tử số và mẫu số**; đối với số tiền, giữ **thành phần tăng/giảm**; đối với distinct count, cần danh sách định danh đã khử trùng.

Ví dụ năm đơn ở mục 4 cho phép truy vết từ 3.500 → 2.800 → 1.800, thay vì chỉ khớp số bằng một phép trừ không có lời giải thích. Khi mẫu dữ liệu lớn, có thể đối soát theo cửa hàng, kênh, ngày, trạng thái và nhóm dòng sai lệch để khoanh vùng nguồn gây lỗi.

### Bước 4 — Chốt cách xử lý từng dạng khác biệt

| Tình huống sau khi có bằng chứng | Quyết định xử lý |
|---|---|
| Hai công thức thực chất đo **hai hoạt động khác nhau**, đều hữu ích | Giữ hai metric, đặt tên/mã riêng, mô tả quan hệ và cách dùng; không ép hợp nhất. |
| Cùng mục đích và cùng tập đối tượng nhưng một công thức **triển khai sai** | Sửa phép tính, kiểm tra các báo cáo phụ thuộc, thông báo phạm vi số liệu bị ảnh hưởng. |
| Công thức hợp lệ nhưng **quy tắc nghiệp vụ chưa được thống nhất** | Đánh dấu `PENDING_DECISION`, giao chủ quyết định và hạn xác nhận, tránh công bố là định nghĩa chính thức. |
| Dữ liệu **trễ, thiếu, trùng hoặc chưa đối soát** | Ưu tiên sửa nguồn/luồng dữ liệu và công bố trạng thái chất lượng trước khi chốt kết luận nghiệp vụ. |
| Định nghĩa cũ cần được thay bằng định nghĩa mới | Xác định ngày hiệu lực, phiên bản, việc tính lại lịch sử và kế hoạch di chuyển dashboard. |

### Bước 5 — Chỉ định người có quyền quyết định

**Chủ sở hữu chỉ số nghiệp vụ** (*metric/business owner*) là người có thẩm quyền xác nhận chỉ số trả lời câu hỏi kinh doanh nào, cách xử lý ngoại lệ và phạm vi áp dụng. **Data steward/chủ dữ liệu** xác nhận nguồn, cấu trúc, chất lượng và khả năng truy vết. **Nhóm BI** hiện thực hóa, kiểm thử và nêu các giới hạn kỹ thuật. Người dùng báo cáo có quyền góp ý và kiểm tra tình huống sử dụng.

Nếu Marketing, Kinh doanh và Tài chính đều có quyền sử dụng khác nhau, không tự giao quyền định nghĩa chung cho người nói to nhất hoặc cho nhóm BI. Cần xác định **cấp ra quyết định liên phòng ban** theo cơ chế quản trị của tổ chức. Những điểm chưa thống nhất phải có người chịu trách nhiệm, hạn chót và trạng thái rõ ràng.

### Bước 6 — Duyệt, công bố và xác nhận bằng tình huống cụ thể

Biên bản chốt nên ghi: **metric_id**, tên chính thức, điều kiện áp dụng, công thức, kỳ, ví dụ số, người duyệt, ngày hiệu lực, vấn đề còn mở và các báo cáo phải cập nhật. Yêu cầu từng nhóm **tính lại ít nhất một tình huống mẫu** bằng định nghĩa đã duyệt. Một tệp có chữ ký mà người dùng vẫn không biết nên chọn metric nào chưa giải quyết được mâu thuẫn.

## 7. Thiết kế một bản ghi từ điển có thể dùng ngay

Ví dụ bản ghi được duyệt **giả định** cho metric của bộ phận Kinh doanh trong tình huống mục 4:

| Thuộc tính | Giá trị minh họa |
|---|---|
| **Mã chỉ số** | `PAID_ORDER_NET` |
| **Tên chính thức** | Giá trị đơn đã thanh toán sau giảm giá |
| **Phiên bản định nghĩa** | `1.0` |
| **Mục đích** | Đánh giá quy mô các đơn xác nhận thanh toán; hỗ trợ theo dõi năng lực chốt đơn. |
| **Định nghĩa** | Tổng giá gốc đơn trừ giảm giá **đã áp dụng** của đơn có thanh toán hợp lệ; chưa trừ hoàn tiền hoặc loại đơn chưa giao. |
| **Độ hạt nguồn** | Một đơn hàng hợp lệ; nếu thanh toán nhiều lần, cần hợp nhất và loại trùng theo mã giao dịch/đơn. |
| **Sự kiện thời gian** | Ngày xác nhận thanh toán theo `paid_at`, múi giờ Asia/Ho_Chi_Minh. |
| **Kỳ báo cáo** | Ngày, tuần hoặc tháng theo lịch kinh doanh được công bố; không tự đổi kỳ giữa dashboard. |
| **Công thức** | Tổng `gross_order_amount - applied_discount_amount` trên tập đơn thanh toán hợp lệ trong kỳ. |
| **Đơn vị** | VND ở kho dữ liệu; giao diện có thể hiển thị nghìn/triệu VND. |
| **Loại trừ** | Đơn chưa thanh toán, hủy trước thanh toán, dữ liệu thử nghiệm; xử lý khoản thanh toán một phần theo chính sách được phê duyệt. |
| **Trạng thái hoàn tiền** | Không trừ hoàn trong metric phiên bản 1.0; cần đọc cùng metric hoàn tiền để diễn giải. |
| **Chiều được phép** | Cửa hàng, kênh, nhóm sản phẩm khi phân bổ giá trị đơn theo dòng có quy tắc hợp lệ. |
| **Nguồn dữ liệu** | Bảng đơn và thanh toán đã chuẩn hóa, có mã đơn/khóa giao dịch và thời gian xác nhận. |
| **Độ mới** | Cập nhật theo lịch đã được thỏa thuận; hiển thị thời điểm tải/chốt cuối. |
| **Dữ liệu lỗi** | Bản ghi thiếu khóa hoặc trạng thái thanh toán không xác minh được phải được đối soát, không mặc định giá trị 0. |
| **Chủ sở hữu nghiệp vụ** | Trưởng bộ phận Kinh doanh hoặc vai trò được ủy quyền. |
| **Chủ dữ liệu** | Bộ phận quản trị đơn và thanh toán. |
| **Đơn vị triển khai** | Nhóm BI; liên kết đến nguồn, phép tính và dashboard phụ thuộc. |
| **Kiểm chứng mẫu** | Với năm đơn ở mục 4 và cùng mốc chốt: 2.800 nghìn VND. |
| **Trạng thái** | `APPROVED` trong tình huống minh họa; thực tế chỉ đánh dấu sau khi đã duyệt. |

Từ điển thực tế cần ghi **tên người/nhóm phụ trách cụ thể**, ngày phê duyệt, đường dẫn tài liệu nguồn, phiên bản và phạm vi phân quyền. Bảng trên dùng vai trò giả định để tập trung vào cấu trúc học tập. Nếu nghiệp vụ cho rằng đơn thanh toán một phần phải tính theo **số tiền thực thu**, phải thiết kế công thức phù hợp và xem đó là quyết định định nghĩa cần xác nhận; không thể dùng công thức giá trị toàn đơn mà không lưu điều kiện.

### 7.1. Tách phần định nghĩa nghiệp vụ khỏi mã công cụ

Đoạn SQL dưới đây **chỉ minh họa** cho bảng ảnh chụp đã chuẩn hóa `orders_snapshot` có **một dòng cho mỗi đơn tạo trong ngày**. Các trạng thái phản ánh mốc chốt cuối ngày; đơn đã thanh toán đều thanh toán đủ, giá trị giảm giá là số thực áp dụng. Tên cột là giả định.

```sql
SELECT
    SUM(gross_order_amount) AS order_created_gross,
    SUM(
        CASE WHEN payment_state = 'PAID'
             THEN gross_order_amount - applied_discount_amount
             ELSE 0 END
    ) AS paid_order_net,
    SUM(
        CASE WHEN payment_state = 'PAID'
               AND fulfillment_state = 'DELIVERED'
             THEN gross_order_amount
                  - applied_discount_amount
                  - confirmed_refund_amount
             ELSE 0 END
    ) AS delivered_net_after_refund
FROM orders_snapshot
WHERE created_local_date = DATE '2026-11-03'
  AND as_of_timestamp = TIMESTAMP '2026-11-03 23:59:59';
```

Mô hình sản xuất có thể lưu dữ liệu sự kiện thay vì ảnh chụp, chứa nhiều giao dịch thanh toán/hoàn cho một đơn và thời điểm ở dạng UTC. Khi đó phải **chuẩn hóa về một giá trị tính hợp lệ theo đơn và theo mốc chốt trước khi tổng hợp**, xử lý múi giờ một cách rõ ràng và ngăn nhân bản dòng khi join. SQL minh họa ở trên **không thay thế** hợp đồng dữ liệu hay quy tắc ghi nhận được duyệt.

Không nên định nghĩa ba phiên bản bằng cách sao chép ba công thức độc lập vào ba dashboard rồi bỏ mặc. Nên duy trì **định nghĩa chuẩn và tập phép kiểm thử dùng chung**, đồng thời cho phép các nhóm chọn đúng metric phục vụ quyết định của mình.

## 8. Tổ chức quản trị để từ điển không lỗi thời

### 8.1. Vai trò và trách nhiệm

| Vai trò | Quyền và trách nhiệm chủ yếu |
|---|---|
| Chủ sở hữu nghiệp vụ (*business owner*) | Phê duyệt ý nghĩa, quyết định được hỗ trợ, quy tắc loại trừ, ưu tiên và ngày hiệu lực. |
| Data steward/chủ dữ liệu | Xác minh khóa, chất lượng, nguồn gốc, độ hạt, dòng dữ liệu và quy định truy cập. |
| Nhóm BI/phân tích | Đề xuất logic tính, giữ bản ghi từ điển, kiểm thử đối soát, triển khai cho các báo cáo. |
| Chủ dashboard/báo cáo | Chọn đúng metric theo tình huống, hiển thị định nghĩa và phiên bản, phản hồi lỗi sử dụng. |
| Người ra quyết định liên phòng ban | Giải quyết khi các chủ sở hữu không thống nhất về metric dùng cho báo cáo chung. |

Mỗi metric nên có **một đầu mối phê duyệt có thể xác định**, ngay cả khi có nhiều người tham gia thảo luận. Có thể dùng ma trận RACI nếu tổ chức cần tách người **chịu trách nhiệm cuối cùng**, **thực hiện**, **được tham vấn** và **được thông báo**.

### 8.2. Trạng thái vòng đời

```mermaid
flowchart LR
    A["DRAFT: Đề xuất"] --> B["IN_REVIEW: Thẩm định"]
    B --> C["APPROVED: Được duyệt"]
    B --> D["NEEDS_REVISION: Cần sửa"]
    D --> B
    C --> E["DEPRECATED: Ngừng khuyến nghị dùng"]
    E --> F["RETIRED: Ngừng cung cấp"]
```

- **DRAFT:** có đề xuất từ một nhóm; chưa được coi là quy tắc chung.
- **IN_REVIEW:** các nhóm nghiệp vụ, dữ liệu và BI đang đối soát ý nghĩa và công thức.
- **APPROVED:** được phép dùng trong các báo cáo chỉ định, có người chịu trách nhiệm và ngày hiệu lực.
- **DEPRECATED:** có chỉ số thay thế hoặc đang chuyển đổi, các báo cáo cũ còn tồn tại trong một thời gian được kiểm soát.
- **RETIRED:** không dùng cho báo cáo mới; dữ liệu lịch sử và tài liệu vẫn nên truy vết được theo quy định lưu trữ.

Với định nghĩa chưa thống nhất nhưng đang được dùng để nghiên cứu, cần gắn nhãn **chưa duyệt** rõ ràng. Nếu thay đổi chỉ có tính trình bày (tên nhãn, mô tả dễ hiểu hơn) thì có thể cập nhật phiên bản tài liệu; nếu thay đổi tập bản ghi, công thức, kỳ ghi nhận hoặc ngữ nghĩa, cần đánh giá **tính tương thích và tác động số liệu** trước khi áp dụng.

### 8.3. Quy trình đề xuất thay đổi

Một yêu cầu thay đổi nên có: **lý do**, **mã metric bị ảnh hưởng**, **định nghĩa trước/sau**, **kỳ áp dụng**, **ví dụ chứng minh**, **các báo cáo và người dùng bị ảnh hưởng**, **kế hoạch đối chiếu lịch sử**, **người duyệt** và **kênh thông báo**. Tránh âm thầm sửa công thức trong file Excel rồi để Power BI tiếp tục hiển thị số khác.

Nếu định nghĩa mới làm số lịch sử đổi, phải xác định:

1. Có **tính lại dữ liệu quá khứ** hay chỉ áp dụng từ ngày hiệu lực?
2. Báo cáo theo xu hướng sẽ **đánh dấu điểm đứt gãy định nghĩa** như thế nào?
3. Những target, ngưỡng cảnh báo hoặc KPI nào cần được **đánh giá lại**?
4. Báo cáo cũ được hỗ trợ tới khi nào, và ai xác nhận chuyển đổi?

Việc quản lý phiên bản không chỉ là thêm `v2` vào tên trường. Người đọc cần biết *vì sao số liệu lịch sử thay đổi*.

## 9. Từ định nghĩa chung đến báo cáo đa công cụ

Chức năng tính toán trong mỗi công cụ khác nhau nhưng **hợp đồng nghiệp vụ phải giống nhau**:

| Môi trường | Cách triển khai có thể dùng | Điều cần kiểm soát |
|---|---|---|
| **Excel** | Bảng dữ liệu có cấu trúc, Power Query, PivotTable và công thức dựa trên bảng chuẩn. | Người dùng dễ sao chép công thức cũ; phải thể hiện phiên bản và nguồn dữ liệu, khóa ô/cột quan trọng khi phù hợp. |
| **Power BI** | Mô hình dữ liệu, quan hệ và measures DAX. | Ngữ cảnh lọc, quan hệ một-nhiều, time intelligence và phân quyền theo hàng có thể làm số liệu khác dự kiến. |
| **Tableau** | Data source được quản trị, calculated fields và mức tính toán phù hợp. | Level of detail, join/relationships, filters và bảng tính tổng hợp khác nhau có thể làm thay đổi tử số/mẫu số. |
| **Looker** | Mô hình semantic bằng LookML, measures và dimensions được quản trị. | Fanout khi join, điều kiện lọc và cách tạo phép đếm duy nhất phải thống nhất với định nghĩa. |

Nên ưu tiên tính những cấu phần dùng chung ở **tầng dữ liệu chuẩn hóa hoặc semantic layer**, có kiểm thử và người sở hữu; dashboard tập trung trình bày theo quyết định. Tuy nhiên, việc chia sẻ logic không có nghĩa mọi nhóm phải dùng một giao diện hoặc một nhãn viết tắt. Chỉ số hợp lệ cho bối cảnh riêng vẫn phải được định nghĩa minh bạch.

### 9.1. Hiển thị ngữ nghĩa tại điểm sử dụng

Trong báo cáo, người dùng nên tìm được ngay:

- **Tên đầy đủ** của metric và đơn vị; không chỉ ký hiệu kỹ thuật.
- **Kỳ tính, mốc cập nhật/chốt**, phạm vi bộ lọc hiện tại và tình trạng dữ liệu.
- **Công thức tóm tắt** hoặc đường dẫn mở bản ghi chi tiết từ điển.
- **Chủ sở hữu và phiên bản** khi cần giải thích hoặc báo lỗi.
- **Target và ngưỡng** với nguồn và kỳ áp dụng nếu báo cáo đánh giá hiệu quả, tách khỏi công thức tính metric.

Một chỉ số dùng để ra quyết định không nên phụ thuộc vào việc chỉ một nhân viên lâu năm nhớ “con số này đã trừ hoàn hàng hay chưa”.

### 9.2. Đối soát trước và sau khi phát hành

| Kiểm thử | Bộ dữ liệu hoặc tình huống | Kết quả cần thấy |
|---|---|---|
| **Đúng công thức** | Năm đơn tại mục 4 | Ba metric ra lần lượt 3.500, 2.800, 1.800 nghìn VND. |
| **Đúng điều kiện** | Một đơn hủy trước thanh toán | Có mặt ở metric đơn tạo, không có ở metric đơn đã thanh toán. |
| **Đúng hoàn tiền** | Một đơn có hoàn tiền từng phần | Chỉ giảm ở metric được định nghĩa trừ hoàn; không trừ hai lần. |
| **Đúng độ hạt** | Một đơn có nhiều dòng sản phẩm, nhiều giao dịch thanh toán | Không nhân bản giá trị đơn do join; không cộng trùng giao dịch. |
| **Đúng thời gian** | Thanh toán/giao/hoàn rơi vào hai kỳ khác nhau | Dùng đúng ngày sự kiện và cách chốt đã duyệt; kiểm tra múi giờ. |
| **Đúng chất lượng** | Thiếu trạng thái thanh toán hoặc đến muộn | Phân loại “chưa đủ dữ liệu”, không suy diễn thành 0 theo mặc định. |
| **Đúng phân quyền** | Người dùng chỉ thấy một vùng | Con số và target cùng phạm vi truy cập, không rò dữ liệu vùng khác. |
| **Nhất quán công cụ** | Cùng tập khóa, phiên bản, bộ lọc, mốc chốt | Excel và dashboard BI cho kết quả thống nhất đến mức làm tròn quy định. |

Nếu số liệu chênh, cần hiển thị **dòng/khóa hoặc cấu phần gây khác biệt**, không chỉ thông báo “lệch 2%”. Ngưỡng sai lệch cho phép phải dựa trên đơn vị, cách làm tròn và mục đích đối soát; không dùng dung sai để che lỗi logic.

## 10. Mẫu biên bản đối soát khi hai nhóm không thống nhất

Mẫu sau có thể sử dụng trong buổi làm việc giữa nghiệp vụ, chủ dữ liệu và BI:

```text
Mã vấn đề đối soát:
Ngày phát hiện / người báo:
Nhóm A / báo cáo / metric_id / phiên bản:
Nhóm B / báo cáo / metric_id / phiên bản:
Mục đích ra quyết định của mỗi nhóm:
Giá trị A và B, đơn vị, mốc chốt, bộ lọc:
Nguồn dữ liệu, khóa đối tượng và độ hạt:
Định nghĩa A: sự kiện, kỳ, công thức, bao gồm/loại trừ:
Định nghĩa B: sự kiện, kỳ, công thức, bao gồm/loại trừ:
Phân loại chênh lệch (ngữ nghĩa/thời gian/phạm vi/lỗi):
Bảng cầu nối theo tập khóa và cấu phần:
Điểm đã thống nhất:
Điểm còn tranh luận / dữ liệu cần bổ sung:
Phương án: hợp nhất định nghĩa, giữ hai metric, sửa lỗi hoặc chờ duyệt:
Chủ quyết định và hạn chốt:
Người phê duyệt / ngày hiệu lực:
Ảnh hưởng đến báo cáo, KPI, target, ngưỡng và dữ liệu lịch sử:
Bộ kiểm thử và kết quả kỳ vọng:
Kế hoạch cập nhật, thông báo, xác minh sau phát hành:
```

Đối với nhiều phòng ban, một bảng theo dõi vấn đề với mã, trạng thái, người chịu trách nhiệm và bằng chứng đính kèm giúp tránh vòng tranh luận lặp lại. Mọi quyết định cuối cùng cần quay lại bản ghi từ điển để người dùng sau này có thể tra cứu mà không phải tìm biên bản họp cũ.

## 11. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| “Chuẩn hóa” bằng cách chọn số của một bộ phận cho tất cả | Một số quyết định mất thông tin cần thiết. | Chuẩn hóa **cách định nghĩa và đặt tên**, giữ metric khác nhau khi thật sự khác nghĩa. |
| Từ điển chỉ có tên và công thức | Người dùng vẫn không rõ tập đơn, thời điểm và ngoại lệ. | Bổ sung độ hạt, sự kiện thời gian, bộ lọc, nguồn và ví dụ kiểm chứng. |
| Coi mọi khác biệt là lỗi pipeline | Sửa nhầm công thức đúng của một nhóm. | Phân loại khác ngữ nghĩa trước khi tìm lỗi kỹ thuật. |
| Coi hai con số bằng nhau là đồng nghĩa | Hai công thức trùng hợp một kỳ nhưng lệch ở kỳ sau. | So ý nghĩa, điều kiện loại trừ và kiểm thử các trường hợp ngoại lệ. |
| Cập nhật một dashboard mà không cập nhật từ điển | Số giữa các công cụ phân kỳ, người dùng không biết thay đổi. | Thay đổi được duyệt ở cấp định nghĩa, kiểm kê báo cáo phụ thuộc. |
| Bỏ qua ngày hiệu lực và số liệu lịch sử | Biểu đồ xu hướng xuất hiện đứt gãy khó giải thích. | Phiên bản, chú thích, quy tắc tính lại hoặc phân kỳ định nghĩa. |
| Join bảng target hoặc thanh toán làm nhân số tiền | Số tổng tăng bất thường. | Đối soát khóa, độ hạt và quan hệ; tổng hợp đúng trước khi join. |
| Không có người sở hữu | Tranh chấp kéo dài hoặc mỗi nhóm tự đổi quy tắc. | Xác định chủ quyết định và cơ chế duyệt liên phòng ban. |
| Dùng sai tên “doanh thu kế toán” cho số vận hành | Người đọc nhầm báo cáo theo dõi hoạt động với số ghi nhận tài chính. | Đặt tên đúng phạm vi, cần bộ phận Tài chính/Kế toán phê duyệt định nghĩa kế toán. |
| Đo tính thành công bằng số metric đã khai báo | Từ điển lớn nhưng người dùng vẫn chọn sai metric. | Đo tỷ lệ báo cáo dùng đúng định nghĩa, số mâu thuẫn được giải quyết và thời gian đối soát. |

## 12. Bài tập thực hành: hai định nghĩa “giao đúng hẹn”

**Dữ kiện độc lập:** Cuối ngày **30/11/2026**, một đơn vị giao hàng có **100 đơn đủ điều kiện với hạn giao đã đến**. Cùng mốc chốt đó:

- **80 đơn** đã giao đúng hoặc trước thời hạn cam kết.
- **10 đơn** đã giao nhưng trễ.
- **10 đơn** đã đến hạn nhưng chưa giao.

Giả sử không có đơn trùng, dữ liệu cập nhật đầy đủ, tất cả nằm trong cùng múi giờ và cùng tập đơn đến hạn. Nhóm Vận hành định nghĩa “tỷ lệ giao đúng hẹn của đơn đến hạn” là **số đơn giao đúng hẹn / tất cả đơn đến hạn**. Nhóm Chăm sóc khách hàng (CS) đang dùng tên “tỷ lệ giao đúng hẹn” cho **số đơn giao đúng hẹn / số đơn đã giao**; trong tập này, mẫu số của CS là 90 đơn.

**Yêu cầu:**

1. Tính hai tỷ lệ và mức chênh lệch theo **điểm phần trăm**.
2. Nêu lý do hai kết quả khác nhau dù cùng số đơn giao đúng hẹn; đây có nhất thiết là lỗi dữ liệu không?
3. Đề xuất tên và `metric_id` riêng cho hai định nghĩa. Nếu cuộc họp cần đánh giá **trách nhiệm xử lý toàn bộ đơn đến hạn**, nên dùng metric nào và vì sao?
4. Viết ít nhất sáu trường cần điền vào từ điển; nêu hai kịch bản kiểm thử và vai trò phải phê duyệt.
5. Giả sử dashboard CS đổi mẫu số sang toàn bộ đơn đến hạn từ tháng sau, cần quản lý thay đổi và chú giải lịch sử thế nào?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. **Vận hành:** 80 / 100 × 100% = **80%**. **CS:** 80 / 90 × 100% ≈ **88,89%**. Chênh lệch ≈ **8,89 điểm phần trăm**; không viết “8,89%” nếu đang diễn giải chênh lệch tuyệt đối giữa hai tỷ lệ.
2. **Nguyên nhân:** CS không đưa 10 đơn đến hạn nhưng chưa giao vào mẫu số. Cả hai phép tính có thể nhất quán với định nghĩa riêng; sự khác biệt ở **tập đối tượng/mẫu số**, không nhất thiết là lỗi nguồn.
3. Gợi ý: `ON_TIME_ALL_DUE_RATE` — “Tỷ lệ đúng hẹn trên tất cả đơn đến hạn” và `ON_TIME_DELIVERED_RATE` — “Tỷ lệ đúng hẹn trên đơn đã giao”. Để đánh giá trách nhiệm trên **toàn bộ đơn đã đến hạn**, nên dùng metric thứ nhất vì không bỏ sót đơn chưa giao. Metric thứ hai có thể giúp phân tích chất lượng trên tập đã giao nhưng phải được đặt tên rõ.
4. Các trường tối thiểu: tên/mã, mục đích, tập đơn đủ điều kiện, tử số, mẫu số, mốc chốt và múi giờ, cách xử lý đơn chưa giao, chủ sở hữu, nguồn và kịch bản kiểm thử. Kiểm thử một tập chỉ có đơn giao đúng và một tập có đơn đến hạn chưa giao. Chủ KPI nghiệp vụ cùng chủ dữ liệu duyệt; BI xác nhận phép tính và kiểm thử.
5. Ghi phiên bản và ngày hiệu lực mới, đánh dấu điểm thay đổi trên báo cáo, quyết định có tính lại lịch sử hay duy trì hai chuỗi riêng. Thông báo các báo cáo phụ thuộc; không thay đổi âm thầm tên cũ khiến người xem so sánh sai giữa các tháng.

</details>

## 13. Checklist kết thúc trước khi công bố một metric dùng chung

Chỉ coi một metric đủ sẵn sàng khi có thể trả lời **có** cho các câu hỏi:

- [ ] Tên và mã có phân biệt được với những metric gần nghĩa không?
- [ ] Có người sở hữu nghiệp vụ và chủ dữ liệu chịu trách nhiệm rõ ràng không?
- [ ] Công thức, tử số/mẫu số, đối tượng hợp lệ và trường hợp loại trừ đã được duyệt chưa?
- [ ] Độ hạt, phép tổng hợp, thời điểm ghi nhận, múi giờ và mốc chốt đã thống nhất chưa?
- [ ] Đơn vị, tiền tệ, cách làm tròn và quy tắc xử lý thiếu/0/trùng đã rõ chưa?
- [ ] Có nguồn dữ liệu, cách truy vết và ví dụ có kết quả kỳ vọng độc lập chưa?
- [ ] Có danh sách báo cáo dùng metric và kết quả kiểm tra nhất quán giữa các công cụ chưa?
- [ ] Các mục tiêu/ngưỡng liên quan được quản lý riêng và cùng phạm vi/kỳ chưa?
- [ ] Có phiên bản, ngày hiệu lực, người phê duyệt, lịch sử thay đổi và cơ chế sửa sai chưa?
- [ ] Người sử dụng biết **khi nào dùng metric này và khi nào phải dùng biến thể khác** chưa?

**Ghi nhớ:** Từ điển chỉ số tốt không bắt mọi phòng ban nhìn vào một con số bất kể công việc của họ. Nó giúp mỗi người **chọn đúng con số, hiểu đúng điều con số đo lường, truy vết được cách tính và giải thích được mọi chênh lệch quan trọng**. Nhờ đó các báo cáo BI mới hỗ trợ quyết định nhất quán và có trách nhiệm.
