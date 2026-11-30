# K-anonymity và giới hạn áp dụng

## 1. Mục tiêu và bối cảnh

Trong bảo vệ dữ liệu cá nhân, một tập dữ liệu không trở nên vô danh chỉ vì đã xóa họ tên, số điện thoại hoặc mã khách hàng. Các thuộc tính tưởng như bình thường — tuổi, khu vực sinh sống, giới tính, nghề nghiệp, thời điểm giao dịch — có thể kết hợp với dữ liệu bên ngoài để nhận diện một người. **K-anonymity** là một mô hình giúp giảm khả năng phân biệt từng bản ghi dựa trên những thuộc tính như vậy, nhưng nó chỉ giải quyết **một phần** rủi ro quyền riêng tư.

Trong phạm vi mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, cần xem k-anonymity như một biện pháp của **Privacy by Design**, được cân nhắc cùng mục đích sử dụng, giảm thiểu dữ liệu thu thập, thông báo minh bạch, quyền của chủ thể dữ liệu, chia sẻ với bên thứ ba, thời hạn lưu giữ và xóa dữ liệu. Việc đạt một giá trị `k` không tự động chứng minh dữ liệu đã được ẩn danh một cách an toàn hoặc đáp ứng mọi yêu cầu pháp lý.

Sau bài học, người học có thể:

- Phân biệt định danh trực tiếp, **quasi-identifier** (thuộc tính có khả năng định danh khi kết hợp) và thuộc tính nhạy cảm.
- Diễn giải điều kiện k-anonymity qua **nhóm tương đương** và tự kiểm tra một tập dữ liệu mẫu.
- Nhận diện các giới hạn: suy luận thuộc tính, thông tin nền, liên kết nhiều lần công bố và lộ việc một cá nhân có mặt trong tập dữ liệu.
- Chọn cách giảm mức chi tiết, đánh giá mất mát tiện ích và kết hợp kiểm soát khác phù hợp với mục tiêu công bố dữ liệu.

## 2. Hiểu đúng k-anonymity

### 2.1. Ba loại thuộc tính cần phân biệt

| Loại | Ví dụ | Vai trò khi đánh giá rủi ro |
| --- | --- | --- |
| **Định danh trực tiếp** | Họ tên, số định danh, email cá nhân, số điện thoại | Có thể chỉ ra một người; thường phải loại bỏ hoặc bảo vệ bằng cơ chế thích hợp trước khi chia sẻ. |
| **Quasi-identifier (QID)** | Nhóm tuổi, khu vực, nghề nghiệp, giới tính, ngày khám, thời gian giao dịch | Có thể phân biệt hoặc liên kết một người khi kết hợp nhau hay đối chiếu nguồn khác. |
| **Thuộc tính nhạy cảm/thuộc tính cần bảo vệ** | Tình trạng sức khỏe, thu nhập, kết quả đánh giá, một loại giao dịch riêng tư | Có thể bị suy ra dù không biết chính xác bản ghi nào thuộc về người đang xét. |

Một cột có phải QID hay không **phụ thuộc ngữ cảnh**. Ví dụ, mã bưu chính rộng có thể ít phân biệt trong bộ dữ liệu lớn, nhưng mã bưu chính kết hợp tuổi, chức danh hiếm và thời gian chính xác có thể tạo ra một tổ hợp duy nhất. Văn bản tự do, tọa độ và dấu thời gian chi tiết cũng có thể chứa thông tin định danh mà danh sách QID ban đầu bỏ sót.

### 2.2. Nhóm tương đương và điều kiện `k`

Giả sử người quản lý chọn tập QID là `Q = {nhóm tuổi, khu vực}`. Hai bản ghi thuộc cùng **nhóm tương đương** (*equivalence class*) khi mọi giá trị thuộc `Q` của chúng giống nhau sau biến đổi.

Với tập bản ghi được phát hành `D` và tập QID đã xác định `Q`, dữ liệu thỏa **k-anonymity** nếu mọi nhóm tương đương đều có ít nhất `k` bản ghi:

\[
\forall E \in D/Q,\quad |E| \geq k.
\]

Trong đó `D/Q` là tập các nhóm tương đương, còn `|E|` là số bản ghi trong nhóm `E`. Nói đơn giản, xét **chỉ các QID đã chọn**, không có hàng nào sở hữu một tổ hợp giá trị xuất hiện ít hơn `k` lần trong bản phát hành.

**Diễn giải giới hạn:** Khi `k = 3`, một tổ hợp QID khớp ít nhất ba hàng. Điều đó **không** chứng minh xác suất tái định danh luôn ≤ `1/3`: các bản ghi có thể có xác suất không đều, kẻ tấn công có thể biết thông tin bổ sung, và vẫn có thể suy ra thuộc tính nhạy cảm. Mô hình cũng không xác nhận tập QID đã đầy đủ.

## 3. Ví dụ thực hành với dữ liệu giả lập

Một đơn vị muốn chia sẻ dữ liệu khảo sát sức khỏe cho nhóm phân tích. Bảng dưới đây dùng **dữ liệu hoàn toàn giả lập**, không đại diện cho cá nhân thật. Bản gốc nội bộ có 12 hàng, trong đó hai cột `Tuổi` và `Khu vực` được coi là QID, còn `Tình trạng` là thuộc tính cần bảo vệ.

| Dòng nội bộ | Tuổi | Khu vực | Tình trạng |
| --- | ---: | --- | --- |
| 01 | 27 | KV1-A | Mất ngủ |
| 02 | 28 | KV1-B | Viêm mũi |
| 03 | 29 | KV1-C | Đau dạ dày |
| 04 | 33 | KV2-A | Đái tháo đường |
| 05 | 34 | KV2-B | Đái tháo đường |
| 06 | 36 | KV2-C | Đái tháo đường |
| 07 | 42 | KV3-A | Mất ngủ |
| 08 | 45 | KV3-B | Viêm mũi |
| 09 | 47 | KV3-C | Đau dạ dày |
| 10 | 52 | KV4-A | Viêm mũi |
| 11 | 55 | KV4-B | Mất ngủ |
| 12 | 58 | KV4-C | Viêm mũi |

Các phép biến đổi ví dụ:

1. **Tổng quát hóa tuổi**: thay tuổi chính xác bằng nhóm `20–29`, `30–39`, `40–49`, `50–59`.
2. **Tổng quát hóa khu vực**: thay `KV1-A`, `KV1-B`, `KV1-C` bằng `KV1-*`; thực hiện tương tự cho `KV2`, `KV3`, `KV4`.
3. **Bỏ cột định danh nội bộ** khỏi dữ liệu phát hành. Số thứ tự trong bảng nguồn chỉ dùng để giải thích, không phải mã liên kết được giữ lại trong bản phát hành.

Sau biến đổi, bản **dữ liệu vi mô** vẫn giữ 12 hàng; bảng dưới chỉ **tóm tắt** các nhóm tương đương thu được:

| QID: Nhóm tuổi | QID: Khu vực | Số hàng | Các giá trị tình trạng trong nhóm |
| --- | --- | ---: | --- |
| 20–29 | KV1-* | 3 | Mất ngủ; viêm mũi; đau dạ dày |
| 30–39 | KV2-* | 3 | Đái tháo đường; đái tháo đường; đái tháo đường |
| 40–49 | KV3-* | 3 | Mất ngủ; viêm mũi; đau dạ dày |
| 50–59 | KV4-* | 3 | Viêm mũi; mất ngủ; viêm mũi |

Mỗi cặp `(nhóm tuổi, khu vực)` xuất hiện ba lần, vì vậy tập dữ liệu vi mô đã biến đổi **đạt 3-anonymity đối với hai QID được khai báo**. Tập này không đạt `4-anonymity`, vì không nhóm nào có ít nhất bốn hàng. Trong bản dữ liệu vi mô, ba người ở nhóm `30–39, KV2-*` vẫn hiện diện qua ba hàng có cùng tình trạng `Đái tháo đường`.

Giả sử bên nhận biết một cá nhân nằm trong nhóm tuổi `30–39`, cư trú ở `KV2-*`, **và** có bản ghi trong tập khảo sát. Dù không biết hàng cụ thể, họ vẫn suy ra tình trạng đã ghi nhận của cá nhân ấy. Đây là **tấn công đồng nhất thuộc tính** (*homogeneity attack*), cho thấy k-anonymity giảm tính đơn nhất của QID nhưng không mặc nhiên che giấu thuộc tính nhạy cảm.

> Phân biệt hai đầu ra: nếu chỉ công bố số đếm theo nhóm, đó là **dữ liệu tổng hợp** với mô hình rủi ro riêng; nếu công bố từng hàng đã tổng quát hóa, đó vẫn là **dữ liệu vi mô** có thể bị liên kết. Không dùng bảng thống kê nhóm để kết luận một bản dữ liệu vi mô khác đã an toàn.

## 4. Các kỹ thuật thường dùng để đạt k-anonymity

| Kỹ thuật | Cách làm | Chi phí và rủi ro cần xem xét |
| --- | --- | --- |
| **Tổng quát hóa** (*generalization*) | `27` → `20–29`; ngày chính xác → tháng; địa chỉ chi tiết → khu vực lớn | Mất độ phân giải; nhóm hiếm vẫn có thể nhỏ hoặc bị nhận biết từ thông tin khác. |
| **Ẩn/loại bỏ giá trị hoặc hàng** (*suppression*) | Thay một trường bằng ký hiệu thiếu hoặc loại hàng có tổ hợp hiếm | Giảm độ bao phủ, có thể gây sai lệch mẫu; việc công bố hàng nào bị loại cũng có thể làm lộ thông tin. |
| **Phân nhóm và mã hóa lại** (*recoding*) | Gộp danh mục nghề hiếm vào nhóm rộng; đặt các khoảng tuổi nhất quán | Cần thống nhất quy tắc khi phát hành, tránh những khoảng giao nhau tạo suy luận từ nhiều phiên bản. |
| **Giảm tập thuộc tính** | Chỉ giữ biến thật sự cần cho mục đích phân tích | Cải thiện giảm thiểu dữ liệu nhưng có thể làm mất các biến quan trọng cho câu hỏi nghiên cứu. |

`k` càng lớn thường đòi hỏi tổng quát hóa hoặc loại bỏ nhiều dữ liệu hơn; độ chính xác phân tích có thể giảm. Tuy nhiên, **không có ngưỡng `k` phổ quát** bảo đảm đủ riêng tư cho mọi tập dữ liệu. `k = 3`, `5` hoặc `10` chỉ có ý nghĩa khi đi kèm phân tích tập QID, khả năng liên kết, người nhận, quy mô quần thể và mức độ nhạy cảm.

Ví dụ, một nhóm chỉ có ba bản ghi về một nghề rất hiếm có thể đạt `3-anonymity` trên QID được chọn nhưng vẫn dễ bị suy đoán danh tính nếu tên nghề cụ thể xuất hiện ở cột khác. Trong trường hợp này, tăng `k` trên hai cột cũ không xử lý tận gốc vấn đề; cần đánh giá lại **toàn bộ thuộc tính có thể định danh**.

## 5. Giới hạn và các hình thức tấn công

### 5.1. Suy luận thuộc tính nhạy cảm

- **Đồng nhất thuộc tính:** Mọi hàng trong một nhóm có cùng giá trị nhạy cảm, như nhóm `30–39, KV2-*` ở ví dụ; biết một người thuộc nhóm và có mặt trong tập có thể đủ để suy ra giá trị.
- **Thông tin nền (*background knowledge*):** Kẻ quan sát biết thêm công việc, thời điểm khám hoặc một chi tiết đời sống; dù nhóm QID có nhiều hàng, các ứng viên còn lại có thể bị loại trừ.
- **Phân bố lệch:** Một nhóm chứa nhiều giá trị giống nhau và chỉ một giá trị khác. Rủi ro suy đoán vẫn cao ngay cả khi nhóm không hoàn toàn đồng nhất.

### 5.2. Liên kết, giao tập và công bố lặp lại

- **Liên kết với nguồn ngoài:** Dữ liệu công khai, hồ sơ mạng xã hội hoặc lịch sử giao dịch có thể cung cấp QID chi tiết hơn dự kiến. Việc xóa tên đơn thuần không ngăn liên kết.
- **Giao nhiều lần phát hành (*intersection/composition*):** Hai phiên bản mỗi phiên bản đều đạt `k` riêng có thể dùng các khoảng tuổi hoặc khu vực khác nhau. Giao các nhóm chứa cùng một người có thể thu hẹp tập ứng viên xuống dưới `k`, thậm chí còn một người.
- **Theo dõi thời gian:** Dữ liệu cập nhật hằng tuần, thay đổi thành viên hoặc sự xuất hiện của một biến cố hiếm có thể làm lộ thông tin mới khi so sánh các bản công bố.
- **Mã ổn định giữa các tập:** Mã giả danh, định danh băm hoặc token được giữ nguyên qua nhiều tập dữ liệu tạo điểm nối, kể cả khi mỗi tập đã được tổng quát hóa riêng.

### 5.3. Những điều kiện mô hình không bảo vệ

**K-anonymity không tự giải quyết việc tiết lộ sự hiện diện của một cá nhân trong tập (*membership disclosure*)**. Nếu tập dữ liệu chỉ gồm người điều trị một bệnh đặc thù, xác nhận một người nằm trong tập có thể là thông tin nhạy cảm dù chưa biết họ nằm ở hàng nào.

Mô hình còn yếu khi tập dữ liệu có quá nhiều chiều, giá trị hiếm, văn bản tự do hoặc tọa độ/thời gian chi tiết. Việc liệt kê thiếu QID làm kết quả kiểm tra trở nên lạc quan. Một nhóm chứa `k` **hàng** cũng không nhất thiết đại diện cho `k` **người khác nhau** nếu một người có nhiều sự kiện hoặc bản ghi.

Cuối cùng, k-anonymity không kiểm soát quyền truy cập, sao chép, rò rỉ dữ liệu nguồn, tấn công vào khóa ánh xạ, hoặc sử dụng dữ liệu sai mục đích. Những rủi ro đó đòi hỏi biện pháp bảo mật và quản trị bổ sung.

## 6. K-anonymity, giả danh hóa và ẩn danh hóa

| Khái niệm | Mục tiêu chính | Điều cần tránh hiểu nhầm |
| --- | --- | --- |
| **Pseudonymization (giả danh hóa)** | Thay định danh trực tiếp bằng mã hoặc bí danh, giữ thông tin bổ sung để có thể liên kết lại khi được phép | Dữ liệu thường vẫn là dữ liệu cá nhân nếu còn khả năng nhận diện hoặc liên kết; mã băm không tự bảo đảm vô danh. |
| **K-anonymity** | Bảo đảm mỗi tổ hợp QID được chọn tương ứng ít nhất `k` hàng trong một bản dữ liệu | Đây là một **thuộc tính cấu trúc** của tập dữ liệu đối với QID đã chọn, không phải chứng nhận đã ẩn danh hoàn toàn. |
| **Anonymization (ẩn danh hóa)** | Giảm khả năng xác định cá nhân đến mức phù hợp khi xét phương tiện tái định danh có thể được sử dụng một cách hợp lý và bối cảnh cụ thể | Chỉ xóa tên hoặc đạt một `k` không đủ để tự kết luận dữ liệu không còn khả năng tái định danh. |

Một hệ thống có thể **giả danh hóa trước** để giới hạn truy cập định danh trực tiếp, sau đó áp dụng **tổng quát hóa/k-anonymity** cho một bản chia sẻ phục vụ phân tích. Nếu bảng ánh xạ bí danh còn tồn tại, phải bảo vệ riêng bằng quyền truy cập tối thiểu, phân tách trách nhiệm và kiểm soát lưu giữ. Khi đánh giá ẩn danh hóa, cần xem cả dữ liệu đã phát hành, dữ liệu phụ trợ, khả năng liên kết và bối cảnh sử dụng; không suy ra kết luận pháp lý chỉ từ con số `k`.

## 7. Mô hình bổ sung và cách chọn biện pháp

| Mô hình/biện pháp | Bổ sung điều gì? | Giới hạn nổi bật |
| --- | --- | --- |
| **L-diversity** | Yêu cầu mức đa dạng của thuộc tính nhạy cảm trong từng nhóm tương đương, nhằm giảm trường hợp cả nhóm cùng một giá trị | Có thể thất bại với phân bố quá lệch, giá trị khác nhau nhưng gần nghĩa nhau, hoặc khi người tấn công có thông tin nền. Có nhiều cách định nghĩa `l-diversity`; phải nêu rõ cách dùng. |
| **T-closeness** | Hạn chế mức chênh giữa phân bố thuộc tính nhạy cảm trong mỗi nhóm và phân bố của toàn tập, theo một thước đo khoảng cách đã chọn | Cần chọn ngưỡng và thước đo; có thể giảm tính hữu ích, không tự loại bỏ mọi liên kết/định danh. |
| **Dữ liệu tổng hợp và giới hạn kích thước ô** | Công bố số đếm, tỷ lệ hoặc thống kê thay cho từng hàng và tránh công bố các ô quá nhỏ | Tổng hợp nhiều bảng, truy vấn chồng lấn và hiệu giữa các số đếm vẫn có thể làm lộ thông tin. |
| **Differential privacy (quyền riêng tư vi sai)** | Cung cấp bảo đảm toán học đối với ảnh hưởng của một cá nhân lên kết quả theo cơ chế, đơn vị bảo vệ và tham số được thiết kế đúng | Cần quản lý ngân sách riêng tư, độ chính xác và các lần truy vấn; không thể gắn nhãn “differential privacy” cho việc làm tròn hoặc thêm nhiễu tùy ý. |
| **Kiểm soát chia sẻ và truy cập** | Giới hạn ai được xem, cho mục đích gì, trong thời gian nào; ghi nhận và giám sát sử dụng | Không thay thế cho giảm thiểu dữ liệu và đánh giá rủi ro suy luận khi người nhận đã được phép truy cập. |

Không có mô hình nào trong bảng là lựa chọn mặc định cho mọi tình huống. Với báo cáo thống kê công khai, dữ liệu tổng hợp hoặc cơ chế quyền riêng tư vi sai được thiết kế đúng có thể phù hợp hơn việc phát hành vi mô đạt k-anonymity. Với phân tích nội bộ có quyền truy cập hạn chế, có thể dùng k-anonymity như **một lớp kiểm soát**, kết hợp giả danh hóa, giới hạn trường dữ liệu, kiểm toán và thời hạn lưu giữ.

## 8. Quy trình áp dụng trong vòng đời dữ liệu

```mermaid
flowchart TD
    A[Định rõ mục đích phân tích và dữ liệu tối thiểu] --> B[Kiểm kê QID, dữ liệu nhạy cảm và nguồn liên kết]
    B --> C[Đánh giá người nhận, kịch bản tấn công, rủi ro]
    C --> D[Chọn k và phép biến đổi phù hợp]
    D --> E[Kiểm tra nhóm tương đương, rò rỉ thuộc tính, tiện ích]
    E --> F{Rủi ro và chất lượng chấp nhận được?}
    F -- Chưa --> D
    F -- Có --> G[Phê duyệt kênh chia sẻ và điều kiện sử dụng]
    G --> H[Theo dõi bản công bố, thời hạn lưu giữ và thay đổi]
```

**Bước 1 — Xác định mục đích.** Ghi rõ câu hỏi phân tích nào cần được trả lời, ai sẽ dùng dữ liệu và có thể thay bản ghi vi mô bằng thống kê hay không. Thu thập và giữ ít trường nhất đủ cho mục đích đã xác định.

**Bước 2 — Lập mô hình rủi ro.** Phân loại định danh trực tiếp, QID và thuộc tính nhạy cảm; xét các nguồn công khai, dữ liệu mà bên nhận đã có, các phiên bản công bố cũ và dữ liệu có thể xuất hiện trong tương lai. Định nghĩa đơn vị bảo vệ là **cá nhân** hay **bản ghi**, đặc biệt với nhật ký sự kiện nhiều hàng cho cùng một người.

**Bước 3 — Chọn biến đổi và `k`.** Tổng quát hóa theo miền có ý nghĩa, loại bỏ trường không cần thiết và cân nhắc xử lý các trường hợp hiếm. Đặt `k` dựa trên mức độ nhạy cảm, kịch bản chia sẻ, quy mô tập dữ liệu và yêu cầu phân tích; ghi nhận lý do lựa chọn.

**Bước 4 — Thẩm định cả riêng tư lẫn tiện ích.** Kiểm tra kích thước mọi nhóm, các nhóm đồng nhất thuộc tính nhạy cảm, mức rò rỉ do nguồn phụ trợ, hiệu ứng giao giữa các bản phát hành. Đồng thời đo tỷ lệ hàng bị loại, độ chi tiết bị mất, độ sai khác của chỉ số và tác động không đồng đều lên các nhóm dân cư.

**Bước 5 — Quản trị phát hành.** Phê duyệt người nhận và mục đích, giới hạn quyền truy cập, lập điều kiện không tái định danh khi phù hợp, ghi log, thiết lập thời gian lưu giữ/xóa và quy trình xử lý sự cố. Đánh giá tác động quyền riêng tư khi tính chất xử lý và mức rủi ro đòi hỏi; thông báo và xử lý quyền của chủ thể dữ liệu theo quy định áp dụng.

**Bước 6 — Đánh giá lại khi thay đổi.** Khi bổ sung cột, thay đổi công thức tổng quát hóa, mở rộng đối tượng nhận hoặc công bố phiên bản tiếp theo, cần đánh giá tổng thể các bản đã chia sẻ. Không mặc định một lần đạt `k` có giá trị vĩnh viễn.

### Các số đo nên theo dõi

- **Kích thước nhóm nhỏ nhất:** `min(|E|)` trên mọi nhóm tương đương; chỉ số này trả lời điều kiện `k` với đúng tập QID đã chọn.
- **Tỷ lệ loại bỏ:** số hàng bị loại chia tổng số hàng ban đầu; cần xem tác động đến độ bao phủ mẫu.
- **Độ mất thông tin:** mức rộng của khoảng tuổi/khu vực và mức thay đổi kết quả phân tích so với dữ liệu gốc, ví dụ sai lệch của tỷ lệ theo nhóm.
- **Đồng nhất/độ tập trung của thuộc tính nhạy cảm:** số nhóm chỉ chứa một giá trị hoặc có một giá trị áp đảo.
- **Rủi ro liên kết nhiều bản:** mức thu hẹp nhóm ứng viên khi so sánh các lần công bố và nguồn phụ trợ mà người nhận có thể truy cập.

## 9. Kiểm tra điều kiện `k` bằng Python

Đoạn mã sau chỉ là **phép kiểm tra cấu trúc** trên dữ liệu đã tổng quát hóa. Nó không tiến hành tổng quát hóa, không tự dò QID và không xác nhận ẩn danh hóa an toàn.

```python
from collections import Counter, defaultdict

# 12 hàng vi mô giả lập sau tổng quát hóa, không chứa mã định danh.
rows = [
    {"age_band": "20-29", "area": "KV1-*", "condition": v}
    for v in ["Mất ngủ", "Viêm mũi", "Đau dạ dày"]
] + [
    {"age_band": "30-39", "area": "KV2-*", "condition": v}
    for v in ["Đái tháo đường"] * 3
] + [
    {"age_band": "40-49", "area": "KV3-*", "condition": v}
    for v in ["Mất ngủ", "Viêm mũi", "Đau dạ dày"]
] + [
    {"age_band": "50-59", "area": "KV4-*", "condition": v}
    for v in ["Viêm mũi", "Mất ngủ", "Viêm mũi"]
]

qid = ("age_band", "area")
target_k = 3
groups = defaultdict(list)
for row in rows:
    key = tuple(row[column] for column in qid)
    groups[key].append(row["condition"])

if not groups:
    raise ValueError("Không có hàng nào để đánh giá")

group_sizes = Counter({key: len(values) for key, values in groups.items()})
minimum_group_size = min(group_sizes.values())
small_groups = {key: n for key, n in group_sizes.items() if n < target_k}
homogeneous_groups = {
    key: values[0]
    for key, values in groups.items()
    if len(set(values)) == 1
}

print("k quan sát được:", minimum_group_size)  # 3
print("Nhóm dưới k yêu cầu:", small_groups)     # {}
print("Nhóm đồng nhất:", homogeneous_groups)
# {('30-39', 'KV2-*'): 'Đái tháo đường'}
```

Kết quả `minimum_group_size = 3` chỉ chứng minh các hàng trong biến `rows` đạt điều kiện đã nêu với `qid = ("age_band", "area")`. Nếu dữ liệu phát hành còn cột nghề nghiệp hiếm, thời gian chính xác hay một mã liên kết, việc không đưa những cột đó vào phép kiểm tra có thể làm sai kết luận an toàn. Kết quả cũng không xét các bản phát hành cũ, thông tin nền hoặc nguy cơ suy luận từ thuộc tính `condition`.

## 10. Tình huống quyết định

**Tình huống A — Báo cáo công khai số ca theo địa bàn.** Mục tiêu là so sánh số lượng theo tháng, không cần từng hàng bệnh nhân. Nên ưu tiên kết quả tổng hợp với biện pháp chống lộ ô nhỏ và kiểm soát truy vấn/chồng lấn phù hợp. Việc chuyển cả danh sách vi mô sang `5-anonymity` có thể tạo rủi ro không cần thiết vì người đọc công khai không cần độ chi tiết đó.

**Tình huống B — Chia sẻ dữ liệu vi mô cho đối tác nghiên cứu.** Nghiên cứu cần nhóm tuổi, khu vực và đặc điểm sức khỏe. Có thể đánh giá k-anonymity, l-diversity/t-closeness nếu phù hợp, giảm số trường, hạn chế quyền tải xuống, bảo vệ hồ sơ nguồn và thống nhất thời gian xóa. Cần thử liên kết với thông tin mà đối tác có thể biết, đánh giá lại khi công bố bài nghiên cứu hoặc cập nhật dữ liệu.

**Tình huống C — Nhật ký hoạt động người dùng.** Mỗi người tạo hàng nghìn sự kiện kèm thời gian và đường dẫn truy cập. Giả danh hóa ID rồi đạt `k` trên `độ tuổi × khu vực` không đủ: chuỗi sự kiện có thể độc nhất. Cần giảm độ chính xác thời gian, loại bỏ đường dẫn chứa dữ liệu cá nhân, cân nhắc thống kê tổng hợp và kiểm soát phân tích theo **người dùng**, thay vì chỉ đếm hàng.

### Câu hỏi tự kiểm tra

1. Một tập dữ liệu có kích thước nhóm QID lần lượt là `8, 5, 3, 6`. Với tập QID đó, `k` lớn nhất đang thỏa là bao nhiêu?
2. Một nhóm gồm năm hàng đều có cùng một tình trạng bệnh. Nhóm đó có thể góp phần làm tập dữ liệu đạt `5-anonymity` không? Vì sao vẫn rủi ro?
3. Nếu hai lần công bố riêng biệt đều đạt `k = 5`, có thể kết luận kết hợp chúng cũng giữ được năm ứng viên cho mỗi người không?

**Gợi ý đáp án:** (1) `k = 3`, vì nhóm nhỏ nhất có ba hàng. (2) Có, xét riêng số hàng của nhóm QID; tuy nhiên có thể suy ra thuộc tính nhạy cảm khi biết một người thuộc nhóm và có mặt trong tập. (3) Không; giao các nhóm tương đương của các lần công bố có thể thu hẹp tập ứng viên và làm lộ thêm thông tin.

## 11. Ghi nhớ khi triển khai

K-anonymity là cách kiểm tra **mức độ không đơn nhất của các quasi-identifier đã chọn** trong **một bản dữ liệu**, hữu ích khi cần giảm tính phân biệt của dữ liệu vi mô. Mức `k` không đại diện trực tiếp cho xác suất tái định danh, không ngăn mọi suy luận thuộc tính và không bảo đảm an toàn qua nhiều lần chia sẻ.

Quyết định có được công bố dữ liệu hay không phải dựa trên **mục đích sử dụng, mức dữ liệu tối thiểu, mô hình đe dọa, rủi ro liên kết, khả năng suy luận, giá trị phân tích và các kiểm soát trong suốt vòng đời dữ liệu**. Nếu mục tiêu chỉ cần kết quả thống kê, việc không phát hành hàng vi mô thường giúp tránh nhiều rủi ro từ đầu.
