# Dữ liệu phát sinh từ dữ liệu gốc

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **dữ liệu phát sinh từ dữ liệu gốc** (derived data) và phân biệt nó với dữ liệu được thu thập trực tiếp, dữ liệu suy luận, dữ liệu tổng hợp, bút danh hóa và ẩn danh hóa.
2. Nhận diện những dữ liệu mới được tạo ra khi làm sạch, kết hợp, tính toán, phân nhóm, lập hồ sơ hoặc sử dụng mô hình phân tích trên dữ liệu cá nhân.
3. Đánh giá rủi ro quyền riêng tư của dữ liệu phát sinh, kể cả khi bản ghi không còn họ tên hay số điện thoại.
4. Quản lý mục đích xử lý, nguồn gốc dữ liệu, chia sẻ, thời hạn lưu, xóa và thực hiện quyền của chủ thể dữ liệu trong **toàn bộ chuỗi xử lý**.
5. Thiết kế một quy trình tạo và sử dụng dữ liệu phát sinh theo nguyên tắc **Privacy by Design**, có kiểm soát và khả năng giải trình.

> **Ý chính:** Dữ liệu phát sinh không tự động trở thành dữ liệu vô danh hoặc có thể sử dụng cho mọi mục đích. Một điểm số, nhãn phân loại, hồ sơ sở thích hay vector biểu diễn được tạo từ dữ liệu cá nhân vẫn có thể liên quan đến người có thể xác định, thậm chí tiết lộ thông tin mà họ chưa từng cung cấp trực tiếp. Bảo vệ quyền riêng tư phải theo dữ liệu từ nguồn gốc đến các sản phẩm dẫn xuất và nơi chúng được sử dụng.

## 2. Dữ liệu gốc và dữ liệu phát sinh là gì?

### 2.1. Dữ liệu gốc

Trong một quy trình xử lý cụ thể, **dữ liệu gốc (source data)** là thông tin đầu vào được thu thập, nhận từ nguồn khác hoặc lấy từ một hệ thống trước đó để phục vụ phép xử lý tiếp theo. “Gốc” là vai trò **tương đối với quy trình đang xét**: một bảng tổng hợp do hệ thống A tạo có thể lại là dữ liệu đầu vào của hệ thống B.

Ví dụ, một ứng dụng thương mại điện tử có các bản ghi đơn hàng chứa thời điểm đặt, tổng tiền, trạng thái đơn và mã khách hàng. Đối với tác vụ tính số đơn trong 30 ngày, các bản ghi đơn hàng là nguồn dữ liệu đầu vào. Chúng có thể đã trải qua kiểm tra định dạng hoặc làm sạch ở các bước trước.

### 2.2. Dữ liệu phát sinh

**Dữ liệu phát sinh (derived data)** là thông tin được tạo ra bằng phép biến đổi, tính toán, kết hợp, tổng hợp, suy luận hoặc phân tích từ một hay nhiều nguồn dữ liệu. Nó có thể là:

- Một **giá trị tính toán**, như tổng chi tiêu trong tháng hoặc số lần sử dụng một tính năng.
- Một **chỉ số hành vi**, như tần suất mua hàng, thời lượng phiên sử dụng hoặc mức độ hoạt động.
- Một **nhãn phân nhóm**, như “khách hàng quay lại”, “người mới” hoặc “cần hỗ trợ”.
- Một **dự đoán hoặc suy luận**, như khả năng rời bỏ dịch vụ, sở thích hoặc nguy cơ gặp khó khăn trong học tập.
- Một **bản tóm tắt, đặc trưng, biểu diễn số**, như từ khóa trích xuất, vector embedding, điểm tương đồng hoặc kết quả từ mô hình.
- Một **thống kê nhiều người**, như tỷ lệ hoàn thành bài học theo lớp, nếu được tạo từ các sự kiện ở cấp cá nhân.

Không phải mọi sản phẩm phát sinh đều là dữ liệu cá nhân; điều đó phụ thuộc việc dữ liệu còn **gắn với, liên quan đến hoặc có khả năng nhận diện một cá nhân** trong hoàn cảnh thực tế hay không. Tuy nhiên, việc bỏ cột tên, thay bằng mã hoặc cộng nhiều bản ghi chưa đủ để khẳng định dữ liệu đã ẩn danh.

### 2.3. Ví dụ dễ hình dung

Giả sử khách hàng có ba đơn hàng đã hoàn thành trong 30 ngày. Hệ thống có thể tạo các giá trị sau:

| Dữ liệu đầu vào | Phép xử lý | Dữ liệu phát sinh |
| --- | --- | --- |
| Ba đơn hàng đã hoàn thành | Đếm số đơn trong 30 ngày | `completed_orders_30d = 3` |
| Giá trị ba đơn hàng | Cộng tổng giá trị | `spend_30d = 1_200_000` (VND, ví dụ) |
| Thời gian và tần suất đặt hàng | Áp dụng quy tắc phân nhóm | `segment = "frequent_buyer"` |
| Lịch sử tương tác, đơn hàng, mức độ phản hồi | Mô hình dự đoán | `churn_probability = 0.18` |
| Nhiều khách hàng có đơn trong tháng | Đếm và tổng hợp | “Có 4.820 đơn đã hoàn tất” |

Ba chỉ số đầu được tính hoặc phân loại bằng quy tắc; điểm dự đoán là đầu ra suy luận có thể sai; chỉ số cuối có thể là dữ liệu thống kê ít rủi ro nhận diện hơn nếu mức tổng hợp và cách công bố thực sự phù hợp. Mức độ liên hệ với cá nhân khác nhau giữa các đầu ra.

## 3. Những loại dữ liệu phát sinh thường gặp

| Loại | Cách hình thành | Ví dụ | Lưu ý quyền riêng tư |
| --- | --- | --- | --- |
| **Biến đổi định dạng** | Chuẩn hóa, tách, ghép, làm sạch | Chuẩn hóa số điện thoại, tách tên, đổi múi giờ | Thường vẫn là cùng dữ liệu cá nhân ở dạng khác; bản sao mới cần được quản lý |
| **Tính toán trực tiếp** | Công thức trên bản ghi | Tuổi suy từ ngày sinh; số lần đăng nhập | Vẫn liên quan cá nhân nếu gắn mã người dùng |
| **Tổng hợp theo người** | Gom nhiều sự kiện của một người | Tổng chi tiêu 90 ngày, số buổi vắng | Có thể phơi bày hành vi mà từng sự kiện đơn lẻ không cho thấy |
| **Kết hợp nhiều nguồn** | Nối hồ sơ qua khóa chung | Đơn hàng + hành vi ứng dụng + lịch sử hỗ trợ | Tăng khả năng nhận diện và lập hồ sơ |
| **Suy luận và dự đoán** | Quy tắc hoặc mô hình tạo nhãn/điểm | “Có khả năng đang gặp khó khăn”, điểm rủi ro | Có thể sai, thiên lệch hoặc bộc lộ thông tin nhạy cảm |
| **Đề xuất/cá nhân hóa** | Tạo sở thích, xếp hạng, danh sách gợi ý | Nhóm sản phẩm ưa thích, nội dung được đề xuất | Cần giới hạn mục đích và khả năng theo dõi |
| **Biểu diễn đặc trưng** | Trích đặc trưng, embedding, mẫu sinh trắc | Vector văn bản, đặc trưng khuôn mặt | Có thể cho phép liên kết, đối chiếu hoặc tái nhận diện |
| **Tổng hợp nhiều người** | Thống kê, phân nhóm, báo cáo | Số học viên hoàn thành bài theo ngày | Ô quá nhỏ hoặc chiều phân nhóm quá chi tiết vẫn có thể tiết lộ thông tin |
| **Nội dung được tạo tự động** | Tóm tắt, phân loại, sinh văn bản từ hồ sơ | Tóm tắt cuộc gọi hỗ trợ; đánh giá hồ sơ | Có thể chứa thông tin cá nhân, suy diễn sai hoặc thông tin về người thứ ba |

**Dữ liệu suy luận là một trường hợp của dữ liệu phát sinh**, nhưng không phải mọi dữ liệu phát sinh đều là suy luận. Tính “tổng chi tiêu” là phép tính có quy tắc rõ; kết luận “người này có khả năng gặp khó khăn tài chính” là suy luận, cần đánh giá độ tin cậy, mục đích và tác động.

## 4. Dữ liệu phát sinh khác dữ liệu ẩn danh thế nào?

### 4.1. Bỏ định danh không đồng nghĩa với ẩn danh

Một bảng chỉ còn các cột `user_id`, `sleep_duration` và `stress_score` có thể không chứa tên, nhưng vẫn liên quan đến người nếu có bảng ánh xạ `user_id → tài khoản` hoặc nếu chuỗi hành vi đủ để nhận diện họ.

Phân biệt bốn trường hợp:

| Trạng thái | Mô tả | Cách đánh giá |
| --- | --- | --- |
| **Còn định danh trực tiếp** | Hồ sơ phát sinh gắn tên, email, số khách hàng có thể tra cứu | Rõ ràng cần quản lý như dữ liệu cá nhân |
| **Bút danh hóa** | Định danh được thay bằng mã, khóa liên kết lưu riêng | Vẫn có thể xác định lại người; thường tiếp tục là dữ liệu cá nhân |
| **Dữ liệu phát sinh không có định danh hiển thị** | Không thấy tên/mã rõ ràng nhưng có thể nối qua hành vi, thời gian, vị trí hoặc dữ liệu phụ trợ | Phải đánh giá khả năng liên kết và tái nhận diện theo ngữ cảnh |
| **Dữ liệu đã ẩn danh thích hợp** | Không còn khả năng xác định cá nhân bằng những phương tiện hợp lý có thể sử dụng trong bối cảnh liên quan | Cần đánh giá phương pháp và rủi ro tái nhận diện thực tế; không tự suy từ tên trường |

### 4.2. Dữ liệu tổng hợp cũng có thể tiết lộ thông tin

Giả sử báo cáo cho biết trong một nhóm chỉ có **một người** đã sử dụng dịch vụ hỗ trợ đặc biệt. Người biết danh sách thành viên nhóm có thể suy ra danh tính hoặc thuộc tính của người đó. Chia theo ngày, lớp, giới tính, khu vực và độ tuổi quá chi tiết có thể tạo ra các ô thống kê rất nhỏ.

Các biện pháp tùy nhu cầu gồm giảm số chiều phân nhóm, gộp khoảng thời gian/khu vực, đặt ngưỡng công bố tối thiểu, kiểm soát truy vấn lặp, hoặc áp dụng kỹ thuật bảo vệ thống kê thích hợp. **Không có một ngưỡng số lượng chung bảo đảm ẩn danh trong mọi trường hợp.**

### 4.3. Embedding, hash và mô hình không mặc nhiên an toàn

- **Embedding** có thể biểu diễn nội dung, giọng nói, ảnh hoặc hành vi thành vector. Vector vẫn có thể cho phép đối chiếu cá nhân, suy ra thuộc tính hoặc liên kết hồ sơ tùy thiết kế.
- **Băm (hash)** email hoặc số điện thoại bằng cách xác định có thể bị đối chiếu với các giá trị dự đoán được. Băm không tự động tạo dữ liệu ẩn danh.
- **Mô hình đã huấn luyện** không đơn giản tương đương toàn bộ bản ghi đầu vào, nhưng vẫn cần đánh giá khả năng ghi nhớ, trích xuất, suy ra thành viên tập huấn luyện và dữ liệu của các tạo tác liên quan.
- **Mã hóa** giúp bảo vệ dữ liệu khỏi truy cập không được phép nhưng không làm mất mối liên hệ với cá nhân nếu người có quyền vẫn giải mã hoặc tra cứu được.

## 5. Dữ liệu phát sinh hình thành ở những điểm nào trong vòng đời?

```mermaid
flowchart TD
    A["Nguồn dữ liệu: biểu mẫu, giao dịch, hành vi, đối tác"] --> B["Chuẩn hóa và kiểm tra chất lượng"]
    B --> C["Kết hợp và tính toán"]
    C --> D["Chỉ số, nhãn, hồ sơ, dự đoán"]
    D --> E["Sử dụng trong sản phẩm / quyết định"]
    D --> F["Báo cáo hoặc chia sẻ có giới hạn"]
    D --> G["Lưu trữ, hết hạn, cập nhật hoặc xóa"]
    A -. "Nguồn thay đổi / yêu cầu quyền" .-> H["Rà soát dữ liệu phát sinh phụ thuộc"]
    H --> C
    H --> G
```

Một sản phẩm phát sinh có thể là nguồn cho phép xử lý tiếp theo. Ví dụ: sự kiện học tập → chỉ số mức độ hoàn thành → dự đoán khả năng cần hỗ trợ → phân nhóm người học → chiến dịch liên hệ. **Mỗi bước làm thay đổi loại thông tin, người được tiếp cận và tác động tới cá nhân**, vì vậy không thể chỉ đánh giá quyền riêng tư tại biểu mẫu ban đầu.

### 5.1. Bản đồ nguồn gốc và phụ thuộc dữ liệu (data lineage)

**Data lineage** mô tả dữ liệu đi từ đâu, biến đổi như thế nào, sinh ra những sản phẩm gì, được chuyển cho hệ thống nào. Đây là cơ sở để đánh giá mục đích, sửa sai, xóa dữ liệu và phát hiện các nguồn sử dụng ngoài dự kiến.

Ví dụ:

| Đầu ra | Nguồn phụ thuộc | Quy trình | Nơi sử dụng |
| --- | --- | --- | --- |
| `orders_30d` | Bảng đơn hàng, trạng thái, thời điểm | Đếm đơn hoàn thành trong 30 ngày | Trang tài khoản; báo cáo nội bộ |
| `buyer_segment` | `orders_30d` và quy tắc phân nhóm | Gán nhãn theo ngưỡng | Cá nhân hóa trải nghiệm |
| `churn_score` | Lịch sử sử dụng, mua hàng, tương tác hỗ trợ | Chạy mô hình dự đoán | Ưu tiên chăm sóc, nếu có mục đích phù hợp |
| `daily_completed_orders` | Sự kiện giao dịch nhiều người | Tổng hợp số đơn mỗi ngày | Báo cáo vận hành |

Nếu lịch sử đơn hàng của một khách được chỉnh sửa, ít nhất các đầu ra phụ thuộc như `orders_30d` và `buyer_segment` cần được xem xét tính đúng đắn; tùy trường hợp, điểm dự đoán cũng cần tính lại hoặc vô hiệu hóa.

### 5.2. Đừng bỏ qua dữ liệu phụ trợ

Dữ liệu phát sinh có thể tồn tại trong **bảng tính năng mô hình (feature store), bộ nhớ đệm, chỉ mục tìm kiếm, hệ thống gợi ý, kho dữ liệu phân tích, log, file xuất, bản sao lưu, dashboard, công cụ hỗ trợ khách hàng và bên thứ ba**. Không thể quản lý toàn bộ vòng đời chỉ bằng một thao tác xóa cột trong cơ sở dữ liệu chính.

## 6. Những rủi ro quyền riêng tư đặc trưng

### 6.1. Mở rộng mục đích sử dụng ngoài dự kiến

Người dùng cung cấp lịch sử đặt hàng để giao dịch thành công. Nếu tổ chức từ đó suy luận hoàn cảnh tài chính hoặc đặc điểm cá nhân để tiếp thị, hoạt động xử lý đã có **mục đích và tác động khác**. Việc dữ liệu ban đầu có thể thu thập hợp lệ không tự động làm mọi mục đích dẫn xuất sau đó phù hợp.

Cần đánh giá mục đích mới, căn cứ xử lý, tính cần thiết, tương xứng, thông báo và quyền/lựa chọn của chủ thể dữ liệu theo quy định áp dụng.

### 6.2. Suy luận thông tin người dùng chưa trực tiếp cung cấp

Những dấu hiệu như thời điểm trực tuyến, nơi đến thường xuyên, sản phẩm mua và từ khóa tìm kiếm có thể được kết hợp để dự đoán sức khỏe, tình trạng gia đình, mức thu nhập hoặc trạng thái cảm xúc. Kết luận đó có thể mang tính riêng tư cao ngay cả khi từng tín hiệu đầu vào có vẻ thông thường.

**Khả năng suy luận không có nghĩa suy luận đúng.** Cần phân biệt dữ kiện, ước tính và dự đoán; ghi độ tin cậy, hạn chế gán nhãn chắc chắn cho cá nhân.

### 6.3. Phân loại sai, thiên lệch và tác động đến cơ hội

Một mô hình có thể gắn nhãn “ít gắn kết” cho người dùng chỉ vì họ sử dụng thiết bị dùng chung, gặp rào cản mạng hoặc chọn không bật theo dõi. Nếu nhãn được dùng để quyết định ưu đãi, hỗ trợ hoặc quyền tiếp cận, sai lệch có thể gây thiệt hại thực tế.

Cần kiểm tra chất lượng đầu vào, sai số, tác động với các nhóm người dùng, khả năng phản hồi và cơ chế con người xem xét trước quyết định ảnh hưởng đáng kể.

### 6.4. Tăng khả năng liên kết và tái nhận diện

Kết hợp dữ liệu từ đơn hàng, định vị, ứng dụng và đối tác có thể tạo một hồ sơ thống nhất hơn mức từng hệ thống riêng lẻ cho phép. Mã dùng chung ở nhiều nguồn làm giảm chi phí liên kết, nhưng cũng làm tăng tác động nếu bị lộ hoặc dùng quá phạm vi.

### 6.5. Tồn tại lâu hơn dữ liệu nguồn

Nếu bản ghi gốc đã bị xóa nhưng nhãn, điểm số hoặc bộ đặc trưng vẫn tồn tại trong hệ thống phân tích, tổ chức có thể tiếp tục giữ thông tin về một người mà không còn lý do rõ ràng. Việc xóa dữ liệu nguồn **không tự động** xóa mọi sản phẩm dẫn xuất.

## 7. Privacy by Design khi tạo dữ liệu phát sinh

### 7.1. Bắt đầu từ mục đích và đầu ra thật sự cần

Thay vì hỏi “có thể dự đoán thêm thuộc tính nào?”, hãy hỏi:

1. Quyết định sản phẩm hoặc nghiệp vụ cần đầu ra nào?
2. Để tạo đầu ra đó, thật sự cần trường dữ liệu, độ chi tiết, tần suất và khoảng thời gian nào?
3. Có cách tính tổng hợp, xử lý tại nguồn hoặc không tạo hồ sơ theo cá nhân mà vẫn đạt mục tiêu không?
4. Đầu ra sẽ ảnh hưởng tới cá nhân thế nào nếu sai hoặc bị sử dụng ngoài mục đích?
5. Khi hết mục đích, có thể ngừng tính, ngừng chia sẻ và xóa dữ liệu phát sinh thế nào?

| Nhu cầu | Cách làm tăng rủi ro | Phương án cần xem xét |
| --- | --- | --- |
| Đếm lượt hoàn tất bài học | Lưu mọi hành vi chi tiết và hồ sơ từng học viên trong kho phân tích | Chỉ tổng hợp số lượt theo bài/ngày nếu đủ đáp ứng |
| Nhắc lại giỏ hàng | Dùng toàn bộ lịch sử mua hàng để đoán tình trạng đời sống | Giới hạn vào trạng thái giỏ hiện tại và thời hạn ngắn |
| Phát hiện giao dịch bất thường | Sao chép mọi dữ liệu tài khoản sang nhiều bộ phận | Chỉ tạo đặc trưng cần thiết, kiểm soát quyền và thời gian lưu |
| Gợi ý nội dung | Giữ mã thiết bị ổn định và theo dõi xuyên dịch vụ | Ưu tiên sở thích người dùng chủ động chọn, theo ngữ cảnh hoặc tại thiết bị khi phù hợp |
| Báo cáo hoạt động tháng | Xuất danh sách cá nhân kèm email | Tổng hợp theo kỳ với mức chi tiết đủ và kiểm tra nhóm nhỏ |

### 7.2. Giảm thông tin từ sớm

- **Giảm dữ liệu nguồn:** Không đưa mọi trường đầu vào vào pipeline chỉ vì chúng sẵn có.
- **Giảm độ phân giải:** Dùng nhóm tuổi thay vì ngày sinh đầy đủ, khu vực thay vì GPS chi tiết, ngày thay vì dấu thời gian từng giây khi đủ cho mục đích.
- **Giảm thời gian:** Chỉ xử lý cửa sổ dữ liệu cần thiết, hạn chế lưu bản trung gian lâu hơn nhu cầu.
- **Giảm khả năng liên kết:** Dùng mã theo phạm vi nghiệp vụ; tách bảng ánh xạ, hạn chế dùng một ID chung xuyên sản phẩm.
- **Giảm khả năng tái sử dụng ngoài mục đích:** Hạn chế xuất, chia sẻ, quyền truy vấn và hợp đồng sử dụng dữ liệu.

### 7.3. Giữ ranh giới giữa tính toán và quyết định

Một chỉ số dự đoán chỉ là **đầu vào hỗ trợ**, không tự chứng minh sự thật về cá nhân. Ví dụ `support_need_score = 0.82` không có nghĩa “người dùng chắc chắn cần hỗ trợ”, càng không cho phép tự động đối xử bất lợi khi chưa đánh giá mục đích, chất lượng và hậu quả.

Với quyết định có thể ảnh hưởng lớn đến quyền lợi hoặc cơ hội, cần cân nhắc độ tin cậy, giải thích phù hợp, đánh giá sai số, kiểm soát người có quyền sử dụng và kênh yêu cầu xem xét theo pháp luật áp dụng.

## 8. Ghi nhận nguồn gốc, quy tắc tính và trách nhiệm

Để xử lý dữ liệu phát sinh một cách có thể kiểm chứng, nên lập **danh mục dữ liệu phát sinh** và bản đồ phụ thuộc. Mỗi đầu ra cần có chủ sở hữu và quy tắc vận hành rõ ràng.

| Thành phần cần ghi | Ví dụ cho `engagement_30d` |
| --- | --- |
| Tên và ý nghĩa | Số ngày có hoạt động học tập trong 30 ngày gần nhất |
| Mục đích | Hiển thị tiến độ cho người học và người có quyền phù hợp |
| Dữ liệu nguồn | Sự kiện hoàn tất bài học, thời gian, mã tài khoản |
| Phép xử lý | Đếm ngày hoạt động khác nhau trong cửa sổ 30 ngày |
| Liên kết với người | Có; gắn với tài khoản, vẫn là dữ liệu cá nhân |
| Chủ sở hữu | Nhóm phụ trách tính năng tiến độ |
| Hệ thống tạo/lưu | Dịch vụ tính toán và kho tiến độ |
| Nơi nhận | Trang tiến độ, hệ thống hỗ trợ nếu có nhu cầu |
| Thời điểm/cách cập nhật | Tính lại theo lịch hoặc khi sự kiện nguồn thay đổi |
| Thời hạn lưu | Phù hợp với mục đích hiển thị tiến độ và nghĩa vụ áp dụng |
| Xóa/sửa nguồn | Tính lại hoặc vô hiệu hóa chỉ số phụ thuộc sau khi xử lý nguồn |
| Biện pháp bảo vệ | Giới hạn truy cập theo vai trò; kiểm soát xuất và nhật ký |

**Không nhất thiết lưu tất cả dữ liệu nguồn trong cùng bảng với đầu ra** để giữ khả năng kiểm chứng. Có thể lưu tham chiếu tới phiên bản logic tính, nguồn dữ liệu và thời điểm tính; chi tiết thiết kế cần cân bằng khả năng truy vết với mục tiêu giảm dữ liệu.

### 8.1. Minh họa biểu diễn một sản phẩm phát sinh

Ví dụ JSON dưới đây mô tả dữ liệu kỹ thuật minh họa; mã tài khoản là giả lập:

```json
{
  "account_id": "ACC-1042",
  "metric": "engagement_30d",
  "value": 8,
  "computed_at": "2026-11-30T02:00:00Z",
  "window_days": 30,
  "calculation_version": "v2"
}
```

Bản ghi trên vẫn gắn với `account_id`, nên thường vẫn có khả năng xác định người trong hệ thống. Việc gắn phiên bản công thức và thời điểm tính giúp phát hiện dữ liệu lỗi thời, nhưng không thay cho kiểm soát mục đích, thời hạn và quyền truy cập.

### 8.2. Minh họa phép tính có thể tái tạo

```sql
-- Minh họa: số đơn đã hoàn thành của mỗi tài khoản trong 30 ngày.
SELECT
    customer_id,
    COUNT(*) AS completed_orders_30d
FROM orders
WHERE status = 'completed'
  AND completed_at >= :window_start
  AND completed_at < :window_end
GROUP BY customer_id;
```

Đầu ra có `customer_id` là dữ liệu ở cấp cá nhân, dù không có họ tên. Nếu báo cáo chỉ cần tổng số đơn hoàn thành trong kỳ, nên xem xét **tính kết quả tổng hợp tại nguồn** rồi chỉ chuyển số đếm cần thiết cho bên nhận. Quy tắc tính phải thống nhất múi giờ, cửa sổ thời gian, sự kiện hủy/hoàn và quyền sử dụng dữ liệu nguồn để tránh tạo số liệu sai.

## 9. Chất lượng dữ liệu phát sinh và tính giải thích

Dữ liệu phát sinh có thể sai do **dữ liệu nguồn sai, công thức sai, giả định không còn phù hợp hoặc mô hình bị thay đổi chất lượng theo thời gian**. Khả năng bảo vệ quyền riêng tư còn liên quan đến việc không sử dụng các kết luận sai gây tác động tới cá nhân.

Một quy trình vận hành nên phân biệt:

- **Dữ kiện:** “Có ba giao dịch đã hoàn thành trong 30 ngày theo nguồn hiện có.”
- **Chỉ số dẫn xuất:** “Tần suất mua hàng trung bình trong kỳ là X.”
- **Nhãn do quy tắc:** “Thuộc nhóm ‘mua thường xuyên’ theo ngưỡng Y.”
- **Dự đoán:** “Mô hình ước tính xác suất ngừng dùng dịch vụ là 18%.”

Tổ chức cần biết ai đặt ngưỡng, mô hình dùng dữ liệu nào, khi nào đầu ra được tính và khi nào cần làm mới. Không nên hiển thị một dự đoán thành khẳng định chắc chắn, hoặc dùng điểm số cho mục đích khác mà không đánh giá lại.

### 9.1. Khi nguồn được chỉnh sửa

Ví dụ khách hàng được hoàn tiền cho một đơn trước đó được tính là “thành công”. Nếu `completed_orders_30d` được dùng để phân nhóm, hệ thống cần làm rõ liệu thay đổi trạng thái đơn có **kích hoạt tính lại chỉ số, cập nhật nhãn và đồng bộ những bên đã nhận đầu ra** hay không.

Không phải mọi sai số đều có thể cập nhật tức thời; quy trình cần xác định độ trễ chấp nhận được, chủ sở hữu và cách tránh sử dụng đầu ra lỗi thời trong quyết định quan trọng.

## 10. Minh bạch và quyền của chủ thể dữ liệu

### 10.1. Minh bạch không chỉ về dữ liệu đã nhập

Thông báo quyền riêng tư cần phản ánh **các hoạt động xử lý thực tế**: tổ chức có tạo hồ sơ sở thích, điểm dự đoán, nhóm hành vi hoặc kết hợp dữ liệu nhiều nguồn hay không; mục đích và bên nhận là ai; các quyền và lựa chọn áp dụng được thực hiện thế nào.

Một người dùng có thể biết họ đã cung cấp đơn hàng và địa chỉ nhưng không biết hệ thống suy ra sở thích hoặc nhãn về hành vi từ những thông tin đó. Với những suy luận có tác động đáng kể, cần đánh giá cách giải thích đủ rõ để cá nhân hiểu tính chất hoạt động xử lý theo quy định phù hợp, đồng thời tránh khẳng định quá mức độ chính xác.

### 10.2. Yêu cầu truy cập, chỉnh sửa hoặc phản đối liên quan đến đầu ra

Tùy quy định áp dụng, các quyền của chủ thể dữ liệu có thể liên quan tới dữ liệu được tổ chức tạo ra, không chỉ những trường họ nhập trực tiếp. Vì vậy quy trình phải có khả năng **xác định dữ liệu phát sinh nào liên quan đến một người**, đánh giá quyền và điều kiện cụ thể, rồi đưa ra cách xử lý hợp lệ.

| Yêu cầu hoặc tình huống | Việc cần xem xét |
| --- | --- |
| Người dùng phát hiện ngày sinh nguồn bị sai | Các trường tuổi, nhóm tuổi và quy tắc đủ điều kiện có cần tính lại không? |
| Người dùng sửa lịch sử giao dịch | Tổng chi tiêu, phân nhóm và điểm dự đoán có phụ thuộc dữ liệu đã sửa không? |
| Người dùng yêu cầu truy cập thông tin về mình | Hồ sơ phát sinh, nhãn, điểm số có thuộc phạm vi quyền áp dụng không? Phản hồi theo cách nào? |
| Người dùng phản đối một mục đích xử lý | Có cần ngừng tính, sử dụng hoặc chia sẻ các sản phẩm dẫn xuất cho mục đích đó không? |
| Người dùng yêu cầu xóa | Phải kiểm tra những bản dẫn xuất, bản sao và bên nhận nào, cùng căn cứ lưu giữ hoặc ngoại lệ áp dụng? |
| Người dùng cho rằng nhãn dự đoán sai và gây thiệt hại | Có cơ chế ghi nhận khiếu nại, xem xét nguồn, quy tắc, tác động và điều chỉnh phù hợp không? |

**Không mặc định** rằng mọi nhãn, điểm số hoặc trọng số mô hình đều phải được cung cấp, chỉnh sửa hay xóa theo cùng một cách trong mọi trường hợp. Phạm vi quyền và ngoại lệ phụ thuộc pháp luật áp dụng, bản chất dữ liệu, mục đích xử lý và quyền lợi của các bên liên quan. Thiết kế hệ thống nên giúp tổ chức **tìm và đánh giá** những dữ liệu liên quan thay vì không biết chúng nằm ở đâu.

## 11. Quản lý thời hạn lưu, cập nhật và xóa dữ liệu phát sinh

### 11.1. Mỗi sản phẩm phát sinh cần thời hạn lưu phù hợp

Không nên mặc định rằng vì dữ liệu nguồn có thời hạn lưu dài, mọi điểm số hoặc nhãn dẫn xuất cũng phải được giữ bằng thời hạn đó; cũng không nên tự động xóa dữ liệu có nghĩa vụ lưu hợp lệ chỉ vì không còn dùng cho một mục đích phụ trợ.

Ví dụ:

| Sản phẩm dữ liệu | Lý do có thể cần lưu | Quy tắc quản trị cần xác định |
| --- | --- | --- |
| Chỉ số hoạt động 7 ngày | Hiển thị tiến độ hiện tại | Tính lại theo cửa sổ; xử lý bản cũ khi hết hạn |
| Nhãn sở thích đề xuất nội dung | Gợi ý trong một phiên/chu kỳ | Hết hạn hoặc cập nhật khi tín hiệu thay đổi; không giữ mãi |
| Điểm dự đoán nguy cơ gian lận | Hỗ trợ kiểm soát rủi ro hợp lệ | Mục đích, mức tác động, truy cập, thời hạn và cơ chế rà soát riêng |
| Bảng thống kê đã được tổng hợp thích hợp | Báo cáo xu hướng dài hạn | Kiểm tra nguy cơ tái nhận diện và mục đích công bố |
| Tệp trung gian/feature cache | Tăng hiệu năng phép tính | Thiết lập vòng đời ngắn, hạn chế chia sẻ và tự động dọn dẹp |

### 11.2. “Xóa nguồn” không tự động “xóa dẫn xuất”

Khi một bản ghi nguồn được sửa hoặc xóa, cần xác định đường phụ thuộc:

```mermaid
flowchart TD
    A["Nguồn bị sửa, xóa hoặc hết căn cứ xử lý"] --> B["Tìm các dữ liệu phát sinh phụ thuộc"]
    B --> C{"Đầu ra còn cần và có căn cứ xử lý phù hợp?"}
    C -- "Không" --> D["Ngừng dùng và xóa / hết hạn theo chính sách"]
    C -- "Có, nhưng đã lỗi thời" --> E["Tính lại, sửa hoặc vô hiệu hóa"]
    C -- "Có và còn phù hợp" --> F["Giữ theo phạm vi, thời hạn và quyền truy cập đã xác định"]
    D --> G["Rà soát cache, báo cáo, bên nhận, log, bản sao"]
    E --> G
    F --> G
    G --> H["Ghi nhận xử lý và kiểm tra kết quả"]
```

Trong thực tế, **không phải mọi yêu cầu xóa đều đòi xóa tức thời tất cả dữ liệu trong mọi trường hợp**: có thể có căn cứ lưu giữ hoặc ngoại lệ theo quy định áp dụng. Điều cần thiết là xác định rõ phạm vi, kết quả xử lý và các giới hạn kỹ thuật, tránh lời hứa không thể kiểm chứng.

### 11.3. Các loại đầu ra cần cách xử lý khác nhau

1. **Bản ghi phát sinh gắn người:** Có thể cần xóa, sửa, vô hiệu hóa, tái tính toán hoặc dừng sử dụng tùy quyền và nghĩa vụ áp dụng.
2. **Bản sao, cache và chỉ mục:** Cần quy trình hết hạn hoặc đồng bộ thay đổi để tránh xuất hiện lại dữ liệu cũ.
3. **Báo cáo xuất cho đối tác:** Cần quản lý trách nhiệm bên nhận, thời hạn và khả năng hỗ trợ yêu cầu hợp lệ.
4. **Thống kê nhiều người:** Phải đánh giá còn khả năng liên quan đến cá nhân hay không, tính chất tổng hợp và nhu cầu giữ.
5. **Tập huấn luyện, đặc trưng và tạo tác mô hình:** Phải xem xét phạm vi sử dụng, tính liên kết, khả năng ghi nhớ/tái tạo, cơ chế giảm rủi ro và quy định áp dụng. Không nên khẳng định rằng xóa một bản ghi nguồn sẽ tự động xóa mọi ảnh hưởng của nó trong mô hình đã huấn luyện.

### 11.4. Tạo khả năng xử lý quyền ngay trong kiến trúc

Nếu một hệ thống chỉ lưu `score` mà không biết nguồn hoặc người liên quan, việc sửa/xóa có thể rất khó. Nếu lưu mọi dữ liệu gốc cùng score vô thời hạn để “dễ truy vết”, rủi ro thu thập quá mức lại tăng.

Giải pháp cần cân bằng: **metadata nguồn gốc tối thiểu, ID có kiểm soát, phiên bản phép tính, chính sách hết hạn và khả năng tìm các phụ thuộc**. Những thành phần này giúp xác định đầu ra cần xử lý mà không bắt buộc sao chép toàn bộ dữ liệu cá nhân vào mọi pipeline.

## 12. Chia sẻ dữ liệu phát sinh với bộ phận và đối tác

Một bảng “điểm khả năng mua”, “nhóm thu nhập dự đoán” hoặc embedding vẫn có thể liên quan đến cá nhân, dù không chứa tên. Chia sẻ chỉ nên được thực hiện khi có mục đích và căn cứ thích hợp, với phạm vi tối thiểu và các kiểm soát tương ứng.

Trước khi chia sẻ, cần trả lời:

- Bên nhận cần **dữ liệu ở cấp người** hay chỉ cần thống kê tổng hợp?
- Có thể bỏ các nhãn không phục vụ mục đích đã xác định không?
- Bên nhận có thể tra về danh tính hoặc nối với nguồn dữ liệu khác không?
- Họ được sử dụng đầu ra cho những mục đích nào, có được tái sử dụng hoặc chuyển tiếp không?
- Thời hạn lưu, kiểm soát truy cập, bảo mật, thông báo sự cố và xử lý yêu cầu của chủ thể dữ liệu được quy định thế nào?
- Nếu dữ liệu nguồn được sửa/xóa, làm cách nào để bên nhận ngừng sử dụng hoặc cập nhật sản phẩm dẫn xuất khi cần?

Ví dụ, đối tác chạy dashboard quản trị chỉ cần **tổng số học viên hoàn tất theo bài** sẽ không mặc nhiên cần nhận `student_id`, điểm dự đoán năng lực và toàn bộ lịch sử học tập. Mã hóa kết nối với đối tác bảo vệ đường truyền; nó không trả lời câu hỏi dữ liệu nào thực sự phải được gửi.

## 13. Kiểm soát bảo mật hỗ trợ quyền riêng tư

Dữ liệu phát sinh thường tập trung nhiều tín hiệu về một người, nên có thể cần biện pháp bảo vệ tương xứng ngay cả khi không chứa định danh hiển thị.

- **Phân quyền theo mục đích và vai trò:** Ai được xem điểm cá nhân, ai chỉ được xem số liệu tổng hợp; hạn chế truy vấn hàng loạt.
- **Tách môi trường và kho dữ liệu:** Tránh chuyển bộ đặc trưng thật sang môi trường thử nghiệm không có bảo vệ phù hợp.
- **Bảo vệ khóa ánh xạ:** Hạn chế đường từ mã giả hoặc token về danh tính.
- **Mã hóa và kiểm soát truy cập:** Bảo vệ dữ liệu khi truyền và lưu; quản lý tài khoản, khóa, bí mật và quyền API.
- **Kiểm soát truy vấn thống kê:** Tránh để người dùng lặp truy vấn, thay bộ lọc và suy ra giá trị của một cá nhân từ chênh lệch các báo cáo.
- **Giám sát phù hợp:** Theo dõi xuất dữ liệu bất thường và hành vi truy cập không cần thiết, đồng thời không ghi thêm thông tin cá nhân vào log quá mức.
- **Kiểm tra rò rỉ qua mô hình/đầu ra:** Đánh giá trường hợp mô hình hoặc API có thể trả lại nguyên văn dữ liệu nguồn, tiết lộ thành viên tập dữ liệu hoặc cho phép suy luận thuộc tính.

Các biện pháp kỹ thuật là phần hỗ trợ của privacy. Nếu hoạt động suy luận không cần thiết hoặc không phù hợp mục đích, **mã hóa, phân quyền hay che tên** không tự giải quyết vấn đề đó.

## 14. Khi nào cần đánh giá tác động quyền riêng tư?

Tạo chỉ số đơn giản cho một tính năng có thể có tác động khác với việc kết hợp lịch sử vị trí, sức khỏe và giao dịch để dự đoán hành vi cá nhân trên quy mô lớn. Khi đầu ra làm tăng khả năng nhận diện, suy luận nhạy cảm, giám sát, phân loại hoặc ảnh hưởng đáng kể đến người dùng, cần cân nhắc **đánh giá tác động quyền riêng tư (PIA)** hoặc hình thức tương ứng theo quy định và chính sách áp dụng.

Các câu hỏi quan trọng:

1. **Mục đích:** Vì sao cần tạo đầu ra dẫn xuất này? Nó có phục vụ mục đích đã xác định hay là mục đích mới?
2. **Nguồn:** Dữ liệu nguồn đến từ đâu, điều kiện sử dụng và mức độ tin cậy ra sao?
3. **Phép xử lý:** Kết hợp, suy luận, lập hồ sơ hoặc huấn luyện mô hình tạo ra điều gì mà dữ liệu ban đầu chưa cho thấy?
4. **Cá nhân bị ảnh hưởng:** Ai có thể nhận diện trong đầu ra? Có trẻ em, người dễ bị tổn thương hoặc nhóm chịu tác động bất cân xứng không?
5. **Hậu quả:** Nếu nhãn sai, bị lộ hoặc được dùng để quyết định sai, cá nhân bị ảnh hưởng ra sao?
6. **Giảm dữ liệu:** Có thể không tạo đầu ra, giảm độ chính xác, bỏ định danh, tổng hợp hoặc xử lý cục bộ không?
7. **Quyền:** Có cách phát hiện, giải thích phù hợp, sửa và xử lý yêu cầu liên quan tới các sản phẩm dẫn xuất không?
8. **Vòng đời:** Đầu ra hết hạn thế nào? Có các bảng phụ thuộc, bản sao, đối tác hoặc mô hình cần xem xét không?
9. **Giám sát:** Ai chịu trách nhiệm theo dõi sai số, thay đổi mục đích, sự cố và tái đánh giá khi mô hình thay đổi?

Một số khuôn khổ pháp lý quy định các trường hợp bắt buộc thực hiện **DPIA hoặc đánh giá tương đương**. Nghĩa vụ, cách lập hồ sơ và thời điểm đánh giá phụ thuộc khu vực pháp lý và bối cảnh; bài học này trình bày cách tư duy và không thay thế việc xác định nghĩa vụ cụ thể.

## 15. Tình huống thực hành: Nền tảng học tập phân tích tiến độ

Một nền tảng học trực tuyến thu thời điểm vào bài, số lần làm bài, kết quả và tin nhắn yêu cầu hỗ trợ. Nhóm sản phẩm muốn dự đoán “nguy cơ bỏ học”, lưu điểm số của từng học viên trong ba năm và chia sẻ bảng điểm dự đoán cho đối tác quảng cáo nhằm “tăng tương tác”. Dữ liệu được thay tên bằng `student_id` trước khi chuyển.

### 15.1. Đâu là dữ liệu nguồn, đâu là dữ liệu phát sinh?

| Thành phần | Phân loại trong quy trình | Điều cần chú ý |
| --- | --- | --- |
| Sự kiện mở bài, nộp bài, điểm bài làm | Dữ liệu đầu vào | Có thể liên hệ học viên theo thời điểm và mã tài khoản |
| Số ngày hoạt động trong 30 ngày | Chỉ số phát sinh | Được tính theo lịch sử; cần cập nhật khi nguồn thay đổi |
| Điểm “nguy cơ bỏ học” | Dữ liệu suy luận/dự đoán | Không phải sự thật chắc chắn; có nguy cơ gắn nhãn sai |
| Nhóm “cần hỗ trợ” | Nhãn phân loại phát sinh | Việc dùng nhãn có thể ảnh hưởng cách đối xử với học viên |
| Báo cáo số người hoàn thành theo bài | Dữ liệu tổng hợp | Cần kiểm tra độ chi tiết và các ô nhóm nhỏ |
| `student_id` có bảng ánh xạ nội bộ | Định danh có khả năng liên kết | Thay tên bằng mã không bảo đảm ẩn danh |

### 15.2. Phân tích rủi ro

**Mục đích:** Dự đoán ai cần hỗ trợ học tập là một hoạt động khác với thống kê số bài hoàn tất; chia sẻ dự đoán đó cho quảng cáo lại là mục đích khác nữa. Cần đánh giá từng mục đích, căn cứ và mức dữ liệu thực sự cần.

**Chất lượng:** Người dùng có thể ít hoạt động vì internet yếu, đi làm theo ca hoặc học ngoại tuyến, không nhất thiết có “nguy cơ bỏ học”. Điểm mô hình phải được kiểm định, giới hạn diễn giải và có cơ chế xem xét phù hợp.

**Quyền riêng tư và sự công bằng:** Một nhãn về học tập có thể gây tổn hại nếu bị dùng để hạn chế cơ hội, phân biệt đối xử hoặc lan sang đối tác không có nhu cầu. Đặc biệt cần xem xét nếu người học là trẻ em hoặc thuộc nhóm dễ bị tổn thương.

**Lưu giữ:** Không nên mặc định ba năm là cần thiết chỉ vì tiện cho mô hình. Mỗi loại sự kiện, chỉ số, điểm dự đoán và báo cáo cần mục đích, thời hạn và kế hoạch xử lý riêng.

**Định danh:** Mã `student_id` vẫn có thể tra danh tính trong hệ thống, và đối tác có thể liên kết với dữ liệu khác. Không thể coi dữ liệu là ẩn danh chỉ dựa vào thao tác thay tên.

### 15.3. Đề xuất thiết kế điều chỉnh

1. **Phân chia nhu cầu:** Thống kê cải thiện bài học dùng báo cáo tổng hợp; hỗ trợ cá nhân chỉ tạo chỉ số cần thiết cho nhân sự có vai trò hỗ trợ.
2. **Giảm dữ liệu:** Không đưa tin nhắn riêng, thông tin liên hệ, vị trí hoặc toàn bộ hành vi chi tiết vào mô hình nếu không chứng minh được tính cần thiết.
3. **Minh bạch:** Giải thích rõ hoạt động phân tích, loại đầu ra, mục đích, bên nhận và quyền/lựa chọn áp dụng bằng ngôn ngữ phù hợp người học.
4. **Giới hạn quyết định:** Không coi “nguy cơ bỏ học” là sự thật; kiểm tra chất lượng, sai số và cách nhân sự diễn giải kết quả trước tác động đáng kể.
5. **Giới hạn chia sẻ:** Không gửi điểm cá nhân cho bên quảng cáo chỉ dựa trên lý do tăng tương tác; đánh giá mục đích độc lập và phương án ít dữ liệu hơn.
6. **Quản lý lineage:** Ghi rõ sự kiện nào tạo chỉ số, phiên bản công thức, cách tính lại, xóa và đồng bộ khi nguồn được chỉnh sửa.
7. **Thời hạn lưu:** Tách thời hạn dữ liệu nguồn, feature, điểm mô hình, log và báo cáo; chỉ giữ theo nhu cầu và nghĩa vụ phù hợp.
8. **Đánh giá tác động:** Rà soát nguy cơ gắn nhãn, bất bình đẳng, khả năng liên kết và tác động tới học viên trước khi áp dụng.

### 15.4. Ví dụ payload giảm định danh

Nếu mục đích chỉ là thống kê **số lượt hoàn tất theo bài và theo ngày**:

```json
{
  "lesson_code": "LESSON-028",
  "date": "2026-11-30",
  "completed_count": 142
}
```

Đầu ra này có thể được tạo từ dữ liệu gốc rồi chuyển thành báo cáo tổng hợp, thay vì chuyển toàn bộ sự kiện kèm mã học viên cho bên nhận. Vẫn phải kiểm tra khả năng suy luận từ nhóm rất nhỏ, metadata khi truyền, log và các điều kiện sử dụng khác.

## 16. Checklist thiết kế và vận hành

- [ ] Mỗi dữ liệu phát sinh có mô tả rõ **đầu vào, phép xử lý, mục đích, người bị ảnh hưởng và chủ sở hữu**.
- [ ] Đã đánh giá liệu đầu ra còn liên quan hoặc có thể xác định một cá nhân, kể cả qua khóa ánh xạ, dữ liệu phụ trợ hoặc khả năng liên kết.
- [ ] Có căn cứ xử lý thích hợp và thông báo minh bạch cho việc tính toán, suy luận, kết hợp hoặc sử dụng vì mục đích mới theo yêu cầu áp dụng.
- [ ] Đã cân nhắc **không tạo**, tổng hợp, giảm độ chi tiết hoặc xử lý tại nguồn trước khi lưu hồ sơ theo cá nhân.
- [ ] Có phân biệt dữ kiện, giá trị tính, nhãn và dự đoán; tránh trình bày kết quả suy luận thành sự thật chắc chắn.
- [ ] Có kiểm tra độ chính xác, thiên lệch, điều kiện cập nhật và tác động của đầu ra lên quyết định liên quan tới con người.
- [ ] Đã kiểm kê nơi lưu: feature store, cache, bảng phân tích, báo cáo, log, bản xuất, sao lưu và hệ thống bên nhận.
- [ ] Có giới hạn truy cập, truy vấn hàng loạt, tải xuất và bảo vệ khóa liên kết danh tính.
- [ ] Đã đánh giá chia sẻ theo **mục đích, lượng dữ liệu tối thiểu, quyền của bên nhận và thời hạn lưu**.
- [ ] Có thời hạn riêng cho dữ liệu nguồn, dữ liệu trung gian và sản phẩm dẫn xuất khi phù hợp.
- [ ] Biết cách tìm đầu ra phụ thuộc khi dữ liệu nguồn được sửa, xóa hoặc hết căn cứ xử lý; có phương án tính lại, vô hiệu hóa hoặc xóa.
- [ ] Quy trình quyền chủ thể dữ liệu có bước rà soát các sản phẩm phát sinh liên quan, trong phạm vi quyền và nghĩa vụ áp dụng.
- [ ] Đã đánh giá khả năng tạo thông tin nhạy cảm, suy luận sai, tái nhận diện và tác động bất cân xứng đến người dùng.
- [ ] Đã xem xét PIA/DPIA hoặc thủ tục tương đương khi mục đích, quy mô, khả năng liên kết hoặc mức độ tác động thay đổi.
- [ ] Có người chịu trách nhiệm rà soát định kỳ khi thay quy tắc tính, phiên bản mô hình, nguồn dữ liệu hoặc đối tác.

## 17. Những hiểu lầm thường gặp

**“Chỉ dữ liệu người dùng nhập mới là dữ liệu cá nhân.”** Không đúng. Thông tin được tính, suy ra hoặc kết hợp vẫn có thể liên quan tới một người xác định hay có thể xác định.

**“Bỏ tên và giữ user ID thì dữ liệu đã ẩn danh.”** Không đúng nếu còn bảng ánh xạ, chuỗi hành vi hoặc phương tiện liên kết hợp lý.

**“Điểm dự đoán là kết quả khách quan nên không cần kiểm tra.”** Không đúng. Điểm dự đoán phụ thuộc dữ liệu, giả định và mô hình; có thể sai và gây tác động khi bị dùng thiếu kiểm soát.

**“Dữ liệu gốc đã được thu thập hợp lệ nên mọi dữ liệu dẫn xuất đều có thể dùng cho mọi mục đích.”** Không đúng. Mục đích suy luận, chia sẻ hoặc quyết định mới phải được đánh giá riêng theo điều kiện xử lý áp dụng.

**“Dữ liệu tổng hợp thì chắc chắn không thể tiết lộ cá nhân.”** Không đúng. Các nhóm nhỏ, bộ lọc quá chi tiết hoặc truy vấn so sánh có thể làm lộ thông tin.

**“Xóa dữ liệu gốc đồng nghĩa mọi dữ liệu phát sinh đã biến mất.”** Không đúng. Chỉ số, nhãn, cache, báo cáo, bản sao, hệ thống đối tác và tạo tác mô hình cần được rà soát theo cách phù hợp.

**“Chỉ cần mã hóa là giải quyết được rủi ro quyền riêng tư.”** Không đúng. Mã hóa bảo vệ trước một số hình thức truy cập không phép; nó không giải quyết việc thu thập vượt mức, suy luận không phù hợp, sử dụng ngoài mục đích hoặc giữ quá lâu.

**“Đầu ra mô hình không có tên thì không còn liên quan tới một người.”** Không thể kết luận như vậy. Cần xét khả năng nhận diện, suy luận, liên kết và loại tạo tác cụ thể.

## 18. Câu hỏi tự kiểm tra

1. Một bảng `user_id, total_spend_90d, churn_score` không chứa tên. Tại sao nó vẫn có thể là dữ liệu cá nhân?
2. Tại sao nhãn “người học có nguy cơ bỏ học” cần được quản lý khác với số bài đã hoàn thành?
3. Nêu bốn loại nơi lưu dữ liệu phát sinh ngoài cơ sở dữ liệu giao dịch chính.
4. Một người yêu cầu chỉnh sửa ngày sinh. Những dữ liệu phát sinh nào có thể cần cập nhật? Làm sao biết được chúng nằm ở đâu?
5. Vì sao khi xuất thống kê về một nhóm chỉ có một thành viên, việc bỏ tên vẫn có thể không đủ?
6. Một hệ thống xóa toàn bộ lịch sử truy cập nhưng vẫn giữ điểm dự đoán hành vi cũ. Cần đặt những câu hỏi gì về mục đích, thời hạn, nguồn gốc và quyền cá nhân?
7. Trong trường hợp nào báo cáo tổng hợp có thể thay thế bảng dữ liệu mức cá nhân gửi sang đối tác?
8. Vì sao việc xóa một bản ghi khỏi tập huấn luyện không nhất thiết đồng nghĩa tác động của bản ghi đó đã biến mất khỏi mọi tạo tác mô hình?

**Gợi ý trả lời:** (1) `user_id` có thể liên kết với danh tính; các chỉ số mô tả người cụ thể. (2) Một bên là phép đếm, bên kia là suy luận có thể sai và tác động đến cách đối xử. (3) Feature store, cache, kho phân tích, log, báo cáo, sao lưu hoặc hệ thống đối tác. (4) Nhóm tuổi, trạng thái đủ điều kiện, chỉ số và nhãn phụ thuộc tuổi; dùng data lineage để tìm. (5) Người biết danh sách nhóm có thể suy ra dữ liệu của thành viên duy nhất. (6) Xem còn cần giữ không, căn cứ xử lý, độ chính xác, các bản dẫn xuất và khả năng giải quyết yêu cầu hợp lệ. (7) Khi mục đích chỉ cần số liệu xu hướng hoặc số đếm, không cần gắn người. (8) Tạo tác huấn luyện đã được tạo từ quá trình tối ưu; cần đánh giá khả năng ghi nhớ và biện pháp xử lý tương ứng.

## 19. Ghi nhớ

- **Dữ liệu phát sinh** bao gồm giá trị tính toán, nhãn, hồ sơ, dự đoán, biểu diễn đặc trưng và thống kê được tạo từ dữ liệu nguồn. Không phải mọi đầu ra phát sinh đều tự động ẩn danh.
- **Nguồn gốc và phụ thuộc dữ liệu (data lineage)** giúp biết đầu ra được tạo từ đâu, sử dụng ở đâu và cần xử lý thế nào khi nguồn bị sửa, hết hạn hoặc phải xóa.
- **Privacy by Design** yêu cầu xem xét mục đích và tính cần thiết **trước khi** tạo chỉ số, suy luận hoặc hồ sơ theo cá nhân; ưu tiên đầu ra tổng hợp/ít định danh khi đủ cho nhu cầu.
- **Minh bạch, quyền chủ thể dữ liệu, giới hạn chia sẻ, thời hạn lưu và xóa** phải bao phủ cả dữ liệu đầu vào lẫn sản phẩm dẫn xuất trong phạm vi thích hợp.
- **Tính đúng đắn của suy luận và tác động tới con người** cũng là một phần của quản trị quyền riêng tư. Hãy đánh giá dữ liệu phát sinh theo nội dung, ngữ cảnh, khả năng nhận diện và cách nó được dùng để ra quyết định.
