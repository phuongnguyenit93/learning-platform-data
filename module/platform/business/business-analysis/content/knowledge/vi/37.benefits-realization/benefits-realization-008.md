# Liên kết lợi ích với mức sẵn sàng và khả năng tiếp nhận thay đổi

## 1. Vì sao lợi ích không tự xuất hiện sau khi triển khai?

Một hệ thống đã đưa vào sử dụng có thể chạy ổn định nhưng chưa tạo ra lợi ích mong đợi. Nhân viên có thể vẫn làm trên bảng tính cũ; người duyệt chưa hiểu quy tắc; trưởng bộ phận không có thời gian hỗ trợ; dữ liệu đầu vào chưa đủ để đo kết quả. Khi đó, “đã triển khai” chỉ là một đầu ra của dự án, không phải bằng chứng đã hiện thực hóa lợi ích.

Trong quản lý lợi ích của Business Analysis, BA cần nối ba câu hỏi:

1. **Muốn thay đổi kết quả nào?** Ví dụ giảm thời gian chờ duyệt và giảm tỷ lệ chuyển sai cấp.
2. **Ai phải làm khác đi, trong điều kiện nào?** Ví dụ người lập phiếu cung cấp đúng dữ liệu, hệ thống kiểm tra đúng thứ tự, người duyệt xử lý trên luồng đã thống nhất.
3. **Có bằng chứng nào cho thấy thay đổi đó đã diễn ra và tạo kết quả?**

Bài học dùng tình huống giả lập về quy trình duyệt phiếu đề nghị. Các số liệu và ngưỡng mục tiêu trong bài phục vụ thực hành, không phải chuẩn áp dụng chung cho mọi tổ chức.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt mức sẵn sàng, năng lực tiếp nhận, hành vi áp dụng và lợi ích thực nhận.
- Lập chuỗi phụ thuộc từ giải pháp đến lợi ích và nêu giả định cần kiểm chứng.
- Chọn chỉ số dẫn dắt và chỉ số kết quả có cùng phạm vi đo.
- Nhận diện điều kiện bắt buộc không được che lấp bởi điểm sẵn sàng trung bình.
- Đề xuất tiếp tục, mở rộng, điều chỉnh hoặc tạm dừng triển khai dựa trên bằng chứng.
- Gắn hành động hỗ trợ thay đổi với chủ sở hữu và ngày kiểm tra lại.

## 2. Bốn khái niệm cần tách biệt

| Khái niệm | Câu hỏi chính | Bằng chứng phù hợp | Không nên đồng nhất với |
|---|---|---|---|
| Mức sẵn sàng cho thay đổi | Các điều kiện cần để bắt đầu hoặc mở rộng đã có chưa? | Quy trình được chấp thuận, kiểm thử đạt, có người phụ trách, có hướng dẫn và kênh hỗ trợ | Một tỷ lệ tham gia đào tạo |
| Khả năng tiếp nhận thay đổi | Đội ngũ có đủ kỹ năng, thời gian và nguồn lực để hấp thụ thay đổi mà vẫn duy trì vận hành không? | Kết quả thực hành theo vai trò, lịch làm việc, năng lực hỗ trợ, số thay đổi đang diễn ra đồng thời | Sự đồng ý của quản lý trên giấy |
| Hành vi áp dụng thực tế | Người liên quan có thực hiện công việc theo cách mới không? | Hồ sơ công việc được xử lý đúng trên luồng mới, có dấu vết quyết định và ngoại lệ | Số tài khoản tạo mới hoặc số lần đăng nhập |
| Lợi ích thực nhận | Kết quả vận hành có cải thiện so với mốc so sánh hợp lệ không? | Thời gian chờ, tỷ lệ sai cấp và chỉ số bảo vệ chất lượng | Số chức năng đã bàn giao |

Mức sẵn sàng là một đánh giá **cho một thay đổi, một nhóm người và một thời điểm cụ thể**. Một bộ phận đã sẵn sàng không có nghĩa tất cả bộ phận đều sẵn sàng. Người đã học thao tác cơ bản cũng có thể chưa đủ khả năng xử lý ngoại lệ.

Khả năng tiếp nhận còn thay đổi theo tải công việc. Một nhóm có kỹ năng tốt nhưng đang chạy chốt kỳ và hai dự án khác có thể không đủ thời gian tiếp nhận thêm quy trình mới. Vì vậy, cần đo cả năng lực làm đúng và khoảng trống thời gian để thực hiện.

> Mức sẵn sàng hỗ trợ dự báo khả năng tạo lợi ích. Nó không thay thế phép đo lợi ích sau thay đổi.

## 3. Tình huống xuyên suốt: thay đổi quy trình duyệt phiếu

### 3.1. Quy tắc nghiệp vụ phải giữ nguyên

Quy trình mới phải xử lý theo đúng thứ tự:

1. Kiểm tra số tiền có phải **số nguyên dương**, đơn vị đồng.
2. Nếu số tiền không hợp lệ, yêu cầu sửa dữ liệu; chưa chọn cấp duyệt.
3. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung; chưa chọn cấp duyệt.
4. Chỉ khi số tiền hợp lệ và đủ chứng từ:
   - Dưới **20.000.000 đồng**: trưởng bộ phận duyệt.
   - Từ **20.000.000 đồng**: giám đốc duyệt.

Không được lấy số tiền để phân cấp trước rồi mới kiểm tra chứng từ. Phiếu 20.000.000 đồng thiếu chứng từ vẫn phải trả lại bổ sung, không chuyển ngay đến giám đốc.

| Dữ kiện | Kết quả đúng |
|---|---|
| 0 đồng, đủ chứng từ | Yêu cầu sửa số tiền |
| 1,5 đồng, đủ chứng từ | Yêu cầu sửa số tiền vì không phải số nguyên |
| 19.999.999 đồng, thiếu chứng từ | Trả lại bổ sung, chưa chọn cấp duyệt |
| 20.000.000 đồng, thiếu chứng từ | Trả lại bổ sung, chưa chọn cấp duyệt |
| 19.999.999 đồng, đủ chứng từ | Chuyển trưởng bộ phận |
| 20.000.000 đồng, đủ chứng từ | Chuyển giám đốc |

Đây vừa là yêu cầu nghiệp vụ, vừa là nội dung cần kiểm tra mức sẵn sàng. Nhân viên thao tác được màn hình nhưng chọn sai cấp ở giá trị biên chưa thể coi là đã thành thạo.

### 3.2. Chuỗi từ thay đổi đến lợi ích

```mermaid
flowchart TD
    A["Đầu ra: luồng tiếp nhận, kiểm tra và phân cấp được cấu hình"] --> B["Điều kiện: quy tắc đúng, dữ liệu đo đủ, có người hỗ trợ"]
    B --> C["Năng lực: người lập và người duyệt xử lý đúng ca thường lẫn ngoại lệ"]
    C --> D["Hành vi: phiếu được xử lý theo luồng mới, không né sang kênh ngoài"]
    D --> E["Kết quả: giảm chuyển sai cấp và giảm thời gian chờ"]
    E --> F["Lợi ích: công việc được quyết định nhanh hơn, ít phải điều phối lại"]
```

Mỗi mũi tên là một quan hệ cần kiểm chứng, không phải kết luận hiển nhiên:

- Có chức năng kiểm tra không bảo đảm dữ liệu nhập vào đúng nếu người dùng đi qua một kênh khác.
- Học xong không bảo đảm làm đúng nếu bài học không có ca thiếu chứng từ hoặc ca đúng ngưỡng.
- Áp dụng nhiều không bảo đảm chờ ít nếu giám đốc chỉ xử lý hàng đợi vào một thời điểm cố định.
- Chờ ít không bảo đảm kiểm soát tốt nếu hệ thống bỏ qua chứng từ hoặc chuyển quyền quyết định sai.

BA nên ghi các giả định này trong hồ sơ lợi ích và kiểm tra cùng chủ quy trình.

## 4. Bản đồ phụ thuộc lợi ích

Thay vì chỉ ghi “đào tạo người dùng”, hãy chỉ rõ đào tạo để thay đổi hành vi nào, tác động đến kết quả nào.

| Lợi ích mong muốn | Thay đổi hành vi bắt buộc | Điều kiện sẵn sàng | Bằng chứng cần có | Nếu thiếu thì làm gì? |
|---|---|---|---|---|
| Giảm thời gian chờ duyệt | Phiếu đi vào đúng hàng đợi; người duyệt xử lý tại hàng đợi thống nhất | Phân quyền đúng, có lịch xử lý và người thay thế được phép | Ca kiểm thử theo vai trò, nhật ký hàng đợi, lịch phân công | Sửa cấu hình hoặc bố trí năng lực xử lý trước khi mở rộng |
| Giảm tỷ lệ chuyển sai cấp | Người dùng không tự chọn cấp trái quy tắc; hệ thống áp dụng đúng ngưỡng | Quy tắc được thống nhất, kiểm thử cả hai phía ngưỡng | Kết quả kiểm thử, dữ liệu chuyển lần đầu và cấp kỳ vọng | Chặn mở rộng nếu chưa kiểm chứng được quy tắc |
| Giảm vòng bổ sung hồ sơ | Người lập chuẩn bị đủ chứng từ trước khi gửi | Danh mục chứng từ rõ, có ví dụ hợp lệ và thông báo dễ hiểu | Kiểm tra mẫu hồ sơ và lý do bị trả lại | Sửa hướng dẫn tại điểm nhập liệu, không chỉ gửi thêm email |
| Duy trì kiểm soát | Phiếu sai tiền hoặc thiếu chứng từ chưa được phân cấp | Cổng kiểm tra bắt buộc hoạt động trên các kênh thuộc phạm vi | Ca âm tính và nhật ký kết quả kiểm tra | Khoanh vùng lỗi; không dùng tốc độ xử lý để biện minh cho việc bỏ cổng |

“Chủ sở hữu lợi ích” nên là người chịu trách nhiệm về kết quả vận hành, chẳng hạn chủ quy trình tài chính. BA giúp mô hình hóa, kiểm tra giả định và thiết kế phép đo; BA không mặc nhiên có quyền xác nhận lợi ích tài chính hay chấp nhận rủi ro vận hành thay chủ sở hữu.

## 5. Đánh giá mức sẵn sàng bằng bằng chứng

### 5.1. Sáu góc nhìn thực hành

| Góc nhìn | Cần xác minh | Bằng chứng tốt hơn một lời xác nhận |
|---|---|---|
| Quy trình và quy tắc | Ai kiểm tra, ai trả bổ sung, ai có quyền duyệt? | Quy trình được diễn tập với bộ ca có kết quả kỳ vọng |
| Con người và kỹ năng | Mỗi vai trò có thực hiện đúng tác vụ không? | Bài thực hành không có người hướng dẫn nhắc từng bước |
| Công nghệ và quyền truy cập | Người đúng vai trò có làm được việc, người không có quyền có bị chặn không? | Kiểm thử bằng tài khoản đại diện từng vai trò |
| Dữ liệu và khả năng đo | Có nhận diện phiếu, phiên bản, thời điểm và cấp xử lý không? | Đối chiếu mẫu từ nguồn nghiệp vụ đến báo cáo |
| Năng lực vận hành và hỗ trợ | Có đủ thời gian, người xử lý và kênh trợ giúp không? | Lịch được dành trước, tải hỗ trợ và người dự phòng |
| Quản trị và cam kết | Ai quyết định mở rộng, xử lý ngoại lệ và theo dõi lợi ích? | Chủ sở hữu nhận trách nhiệm cùng tiêu chí quyết định cụ thể |

Có thể chấm mỗi mục theo thang nội bộ:

- **0:** Chưa có bằng chứng.
- **1:** Đã chuẩn bị một phần, chưa kiểm chứng.
- **2:** Đã kiểm chứng trong phạm vi thí điểm.
- **3:** Đã duy trì ổn định ở quy mô được đánh giá.

Thang này giúp thảo luận và theo dõi tiến triển. Không nên biến một điểm tổng thành giấy phép triển khai.

### 5.2. Phân biệt điều kiện bắt buộc với điểm cần cải thiện

Trong tình huống này, có thể quy định các điều kiện bắt buộc trước khi mở rộng:

- Cổng kiểm tra số nguyên dương hoạt động.
- Phiếu thiếu chứng từ chưa được chọn cấp duyệt.
- Ngưỡng dưới 20 triệu và từ 20 triệu được phân cấp đúng trong kiểm thử.
- Người không có quyền không thể đưa ra quyết định duyệt.
- Có dấu vết đủ để xác định trạng thái phiếu và xử lý sai sót.

Nếu một điều kiện bắt buộc không đạt, điểm cao ở giao diện, truyền thông hoặc mức hài lòng không bù được thiếu sót đó. Cần tách rõ **không có bằng chứng** và **đã kiểm thử nhưng không đạt**; cả hai đều chưa đủ cơ sở cho quyết định mở rộng, nhưng cách khắc phục khác nhau.

Một kế hoạch dự phòng chỉ có ý nghĩa khi được diễn tập và vẫn giữ nguyên quy tắc nghiệp vụ. “Quay lại làm thủ công” không có nghĩa được bỏ qua kiểm tra số tiền, chứng từ hoặc thẩm quyền duyệt.

### 5.3. Đo khả năng tiếp nhận theo vai trò

Không chỉ hỏi “đã đào tạo bao nhiêu người”, mà cần hỏi:

- Người lập phiếu có nhận ra số tiền không hợp lệ và hồ sơ thiếu không?
- Trưởng bộ phận có biết xử lý phiếu nằm ngoài thẩm quyền của mình không?
- Giám đốc có truy cập được đúng hàng đợi và xem đủ bằng chứng không?
- Bộ phận hỗ trợ có phân biệt lỗi quyền truy cập, lỗi quy tắc và thiếu kỹ năng không?
- Nhóm còn bao nhiêu thời gian sau khi hoàn thành vận hành thường lệ?

Ví dụ: nhóm hỗ trợ dự kiến cần 120 phút mỗi ngày cho giai đoạn mở rộng, nhưng chỉ bố trí được 90 phút. Mức bao phủ năng lực là 90/120 = 75%, thiếu 30 phút mỗi ngày. Đây là khoảng trống nguồn lực, không thể giải quyết chỉ bằng việc nhắc nhân viên “chủ động hơn”.

## 6. Thiết kế bộ chỉ số nối sẵn sàng với lợi ích

### 6.1. Chỉ số dẫn dắt và chỉ số kết quả

**Chỉ số dẫn dắt** cho biết điều kiện hoặc hành vi có đang đi đúng hướng không. Ví dụ: tỷ lệ người xử lý đúng bộ ca thực hành, tỷ lệ phiếu sử dụng luồng mới, mức bao phủ năng lực hỗ trợ.

**Chỉ số kết quả** cho biết hiệu quả vận hành đã thay đổi thế nào. Ví dụ: thời gian chờ duyệt và tỷ lệ chuyển sai cấp.

Cần đọc cả hai loại. Nếu mức áp dụng còn thấp, kết quả toàn quy trình thấp có thể do độ phủ chứ không chỉ do chất lượng giải pháp. Nếu mức áp dụng cao mà kết quả không đổi, phải xem lại giả thuyết lợi ích, điểm nghẽn và chất lượng thực thi.

### 6.2. Từ điển đo lường cho tình huống

Trong bài, một phiếu **đủ điều kiện duyệt** là phiếu có số tiền nguyên dương và đủ chứng từ. Mỗi phiếu có mã duy nhất; gửi lại hoặc cập nhật cùng phiếu không được tự động tính thành phiếu mới.

| Chỉ số | Định nghĩa và công thức | Lưu ý |
|---|---|---|
| Tỷ lệ thành thạo | Số người hoàn thành đúng toàn bộ bộ ca theo vai trò / số người cần thực hiện vai trò đó | Không lấy số người tự nguyện tham gia làm mẫu số |
| Mức bao phủ năng lực hỗ trợ | Thời gian hỗ trợ thực sự được bố trí / thời gian hỗ trợ cần theo dự kiến tải | Ghi rõ đơn vị thời gian, giả định tải và thời kỳ |
| Tỷ lệ áp dụng luồng mới | Số phiếu đủ điều kiện được xử lý theo luồng mới có dấu vết bắt buộc / tổng phiếu đủ điều kiện trong phạm vi | Mẫu số phải bao gồm cả phiếu làm ngoài hệ thống |
| Thời gian chờ duyệt | Thời điểm có quyết định duyệt hoặc từ chối bởi đúng cấp trừ thời điểm phiếu lần đầu đủ điều kiện và vào hàng đợi | Tính cả thời gian điều phối lại nếu ban đầu chuyển sai cấp |
| Tỷ lệ chuyển sai cấp lần đầu | Số phiếu đủ điều kiện có cấp nhận lần đầu khác cấp kỳ vọng / tổng phiếu đủ điều kiện đã được chuyển cấp lần đầu | Cấp kỳ vọng lấy theo số tiền tại lần chuyển đầu |
| Tỷ lệ quyết định sai thẩm quyền | Số phiếu có quyết định bởi vai trò không được phép / số phiếu có quyết định | Là chỉ số kiểm soát riêng, không đồng nghĩa chuyển nhầm rồi sửa |
| Tỷ lệ trả bổ sung chứng từ | Số phiếu hợp lệ về số tiền bị trả bổ sung / tổng phiếu hợp lệ về số tiền được tiếp nhận trong kỳ | Theo dõi riêng để tránh “giảm chờ” bằng cách đẩy việc ra trước hàng đợi |

Quy ước thời gian trong ví dụ là **giờ làm việc**, theo cùng một lịch làm việc cho các kỳ và nhóm. Khi áp dụng thực tế, cần chốt lịch, múi giờ, ngày nghỉ và quy tắc tạm dừng trước khi tính. Không trộn giờ lịch và giờ làm việc trong cùng một phép so sánh.

Cần thêm các quy tắc bảo vệ chất lượng phép đo:

- Lưu số tiền và phiên bản quy tắc tại thời điểm chuyển cấp, không dùng số tiền đã sửa về sau để kết luận lần chuyển trước đúng hay sai.
- Không khởi động lại đồng hồ chỉ vì chuyển nhầm hàng đợi. Việc đó sẽ làm biến mất thời gian chờ do lỗi điều phối.
- Báo cáo số phiếu chưa được chuyển cấp và chưa có quyết định. Không chỉ nhìn những phiếu đã hoàn tất rồi kết luận toàn bộ quy trình nhanh hơn.
- Nếu dùng trung bình trên phiếu hoàn tất, phải công bố đó là trung bình của nhóm hoàn tất và theo dõi tuổi của phiếu còn mở.
- Báo cáo thêm phân bố hoặc phân vị thời gian chờ khi có dữ liệu; trung bình có thể che giấu một nhóm chờ rất lâu.
- Giữ nguyên định nghĩa, phạm vi bộ phận và cách chọn mẫu giữa mốc nền và kỳ sau thay đổi.

## 7. Bài thực hành: giải pháp tốt trong nhóm áp dụng nhưng lợi ích chưa đủ

### 7.1. Đề bài

Tổ chức thí điểm luồng duyệt mới. Các dữ liệu dưới đây là giả lập.

**Mốc nền:** 200 phiếu đủ điều kiện duyệt, thời gian chờ trung bình 8 giờ làm việc; 20 phiếu chuyển sai cấp lần đầu.

**Kỳ thí điểm:** 200 phiếu đủ điều kiện duyệt, cùng phạm vi bộ phận. Tất cả đã có quyết định khi chốt tập dữ liệu thực hành, không có phiếu tồn trong hai tập. Mỗi dòng dưới đây là một nhóm phiếu độc lập; không có phiếu nằm trong cả hai nhóm.

| Nhóm trong kỳ thí điểm | Số phiếu | Chờ trung bình | Chuyển sai cấp lần đầu |
|---|---:|---:|---:|
| Xử lý theo luồng mới có đủ dấu vết | 120 | 4 giờ | 2 |
| Vẫn xử lý thủ công ngoài luồng mới | 80 | 8 giờ | 6 |

Thông tin bổ sung:

- Các điều kiện bắt buộc ở mục 5.2 đã có bằng chứng đạt trong phạm vi thí điểm.
- Không có quyết định sai thẩm quyền; những phiếu chuyển nhầm đã được sửa trước khi quyết định.
- Trong 20 người cần sử dụng quy trình, 14 người đạt toàn bộ bộ ca thực hành theo vai trò.
- Năng lực hỗ trợ hiện có: 90 phút/ngày; nhu cầu dự kiến khi mở rộng: 120 phút/ngày.
- Các khoảng thời gian xử lý được ghi theo cùng một lịch giờ làm việc.
- Chưa có bằng chứng hai nhóm phiếu tương đương hoàn toàn về độ phức tạp. Không được mặc nhiên coi khác biệt giữa nhóm mới và thủ công là tác động nhân quả của công cụ.

Chủ sở hữu lợi ích đặt mục tiêu cho đợt mở rộng:

- Thời gian chờ trung bình toàn phạm vi không quá 4,5 giờ.
- Tỷ lệ chuyển sai cấp lần đầu không quá 2%.
- Tỷ lệ áp dụng luồng mới ít nhất 90%.
- Tỷ lệ thành thạo ít nhất 95%.
- Đủ năng lực hỗ trợ theo tải dự kiến.
- Tiếp tục đạt mọi điều kiện bắt buộc và không có quyết định sai thẩm quyền.

### 7.2. Nhiệm vụ

1. Tính tỷ lệ áp dụng, tỷ lệ thành thạo và mức bao phủ năng lực hỗ trợ.
2. Tính thời gian chờ trung bình và tỷ lệ chuyển sai cấp của toàn kỳ thí điểm.
3. So sánh kết quả toàn phạm vi với mốc nền và mục tiêu.
4. Nếu 90% phiếu dùng luồng mới, giả sử thời gian trung bình của hai nhóm vẫn lần lượt là 4 và 8 giờ, thời gian chờ toàn phạm vi sẽ là bao nhiêu? Nêu giới hạn của phép ước tính.
5. Đề xuất có mở rộng ngay không. Chỉ rõ hai khoảng trống cần xử lý, người chịu trách nhiệm và bằng chứng kiểm tra lại.
6. Có được quy đổi phần thời gian chờ giảm thành tiền lương tiết kiệm không? Vì sao?

## 8. Tự đối chiếu và diễn giải

### 8.1. Các phép tính

**Mức áp dụng:**

```text
120 / 200 = 60%
```

**Mức thành thạo:**

```text
14 / 20 = 70%
```

**Mức bao phủ năng lực hỗ trợ:**

```text
90 / 120 = 75%
Khoảng thiếu = 120 - 90 = 30 phút/ngày
```

**Thời gian chờ trung bình toàn phạm vi:**

```text
(120 × 4 + 80 × 8) / 200
= 1.120 / 200
= 5,6 giờ làm việc
```

Không được lấy trung bình đơn giản của 4 và 8 thành 6 giờ vì hai nhóm có số phiếu khác nhau.

**Cải thiện so với mốc nền:**

```text
Giảm tuyệt đối = 8 - 5,6 = 2,4 giờ/phiếu
Giảm tương đối = 2,4 / 8 = 30%
```

**Chuyển sai cấp lần đầu:**

```text
Mốc nền = 20 / 200 = 10%
Thí điểm = (2 + 6) / 200 = 4%
Giảm = 6 điểm phần trăm
Mức giảm tương đối = (10% - 4%) / 10% = 60%
```

Toàn quy trình đã cải thiện trong tập dữ liệu, nhưng vẫn chưa đạt mục tiêu chờ không quá 4,5 giờ và sai cấp không quá 2%.

Nhóm dùng luồng mới có tỷ lệ sai cấp 2/120, khoảng 1,67%; nhóm thủ công là 6/80 = 7,5%. Đây là tín hiệu cần điều tra sâu, không phải bằng chứng đủ để khẳng định công cụ là nguyên nhân duy nhất của khác biệt.

**Kịch bản áp dụng 90%:**

```text
Chờ trung bình ước tính = 90% × 4 + 10% × 8 = 4,4 giờ
```

Kịch bản này nằm dưới mục tiêu 4,5 giờ, nhưng chỉ đúng nếu tải, cơ cấu phiếu và thời gian của từng nhóm không đổi. Khi mở rộng, người duyệt có thể quá tải và nhóm mới có thể cần hỗ trợ nhiều hơn. Vì vậy, 4,4 giờ là một kết quả của mô hình giả định, không phải lợi ích đã xác nhận.

Không dùng phép tính này để suy ra tỷ lệ sai cấp chắc chắn sẽ đạt 2%. Hai chỉ số có cơ chế và dữ kiện khác nhau, phải kiểm tra riêng.

### 8.2. Quyết định hợp lý

**Chưa mở rộng toàn diện ngay; tiếp tục thí điểm có kiểm soát và xử lý khoảng trống tiếp nhận.**

Lý do không phải vì giải pháp “không có giá trị”: kết quả quan sát đã tốt hơn mốc nền. Nhưng mức thành thạo 70%, mức áp dụng 60% và năng lực hỗ trợ 75% cho thấy điều kiện mở rộng chưa đạt.

| Khoảng trống | Hành động cụ thể | Chủ trì | Bằng chứng kiểm tra lại |
|---|---|---|---|
| 6 người chưa đạt bộ ca | Phân tích lỗi theo vai trò; thực hành lại ca thiếu chứng từ và ca đúng ngưỡng; kiểm tra độc lập | Phụ trách thay đổi và quản lý bộ phận | Ít nhất 19/20 người đạt; người chưa đạt chưa tự xử lý công việc ngoài năng lực đã kiểm chứng |
| Thiếu 30 phút hỗ trợ/ngày | Bố trí thêm thời gian hoặc giảm quy mô mở rộng cho phù hợp năng lực thực có | Quản lý vận hành | Lịch hỗ trợ được phân công và kiểm tra tải thực tế |
| 80 phiếu còn đi thủ công | Hỏi lý do theo nhóm: thiếu quyền, khó thao tác, không hiểu quy tắc hay phải đi đường vòng | Chủ quy trình, BA và hỗ trợ | Phân loại nguyên nhân; khắc phục tương ứng; đo áp dụng trên toàn số phiếu |
| Còn chuyển sai cấp | Đối chiếu từng ca với số tiền và phiên bản quy tắc tại thời điểm chuyển | Chủ quy trình và phụ trách hệ thống | Nguyên nhân được xác nhận, sửa và kiểm thử hồi quy |

Không kết luận mọi phiếu thủ công là “người dùng chống đối”. Nếu luồng mới không phục vụ một ngoại lệ hợp lệ, vấn đề có thể nằm ở thiết kế hoặc phạm vi giải pháp.

### 8.3. Vì sao thời gian chờ không phải tiền lương tiết kiệm?

Tổng chờ giảm theo phép so sánh trong ví dụ là:

```text
200 × (8 - 5,6) = 480 giờ-phiếu chờ
```

“Giờ-phiếu chờ” là tổng độ trễ trên các phiếu; nhiều phiếu có thể chờ đồng thời. Nó không phải 480 giờ lao động của nhân viên được giải phóng.

Để ghi nhận lợi ích tiền tệ, phải có một cơ chế kinh tế riêng và bằng chứng phù hợp, chẳng hạn giảm chi phí thực trả hoặc giảm khoản phạt thực sự phát sinh. Muốn khẳng định tiết kiệm công sức, cần đo thời gian thao tác, điều phối và làm lại, không lấy toàn bộ thời gian chờ nhân với đơn giá nhân sự.

## 9. Biến kết quả đo thành vòng quản trị lợi ích

### 9.1. Một nhịp quản trị minh họa

1. **Trước thí điểm:** Chốt mốc nền, chủ lợi ích, quy tắc, chỉ số và điều kiện bắt buộc.
2. **Trong thí điểm:** Theo dõi lỗi kiểm soát, trở ngại áp dụng và năng lực hỗ trợ; xử lý sớm thay vì chờ báo cáo cuối.
3. **Sau thí điểm:** Đối chiếu kết quả toàn phạm vi và từng nhóm; kiểm tra tính đầy đủ của dữ liệu.
4. **Trước mở rộng:** Xác nhận lại mức sẵn sàng của nhóm tiếp theo, không dùng nguyên kết quả của nhóm đã được hỗ trợ đặc biệt.
5. **Sau mở rộng:** Kiểm tra lợi ích có duy trì khi hỗ trợ tăng cường giảm xuống không.

Với ca thực hành, có thể hẹn một điểm quyết định sau 10 ngày làm việc. Đây là lịch minh họa cần được chủ sở hữu chấp thuận, không phải quy tắc chung. Báo cáo tại điểm đó nên gồm hai kỳ đo liên tiếp, các ngưỡng đã thống nhất và số phiếu chưa hoàn tất; không đổi ngưỡng sau khi đã thấy số liệu chỉ để báo cáo đạt.

### 9.2. Ma trận diễn giải

| Sẵn sàng và áp dụng | Kết quả lợi ích | Hướng điều tra hoặc hành động |
|---|---|---|
| Điều kiện bắt buộc không đạt | Dù chỉ số tốc độ tốt | Khoanh vùng, khắc phục kiểm soát; chưa dùng tốc độ làm lý do mở rộng |
| Điều kiện đạt nhưng kỹ năng hoặc năng lực tiếp nhận thấp | Lợi ích thấp | Tập trung hỗ trợ theo vai trò và giới hạn quy mô theo nguồn lực |
| Mức áp dụng cao | Lợi ích thấp | Kiểm tra giả thuyết lợi ích, điểm nghẽn, cơ cấu phiếu và cách đo |
| Mức áp dụng thấp | Lợi ích cao | Kiểm tra yếu tố khác, thay đổi tải, sai lệch mẫu hoặc lợi ích chỉ nằm ở một nhóm |
| Áp dụng cao, kiểm soát đạt | Lợi ích đạt và duy trì | Xem xét mở rộng theo từng nhóm, tiếp tục theo dõi suy giảm |

Mỗi quyết định cần ghi: bằng chứng nào được dùng, ai chấp thuận, phạm vi quyết định, điều kiện dừng và thời điểm đánh giá lại. “Tiếp tục theo dõi” mà không có người chịu trách nhiệm và ngày kiểm tra là một việc chưa được quản trị.

## 10. Mẫu hồ sơ liên kết lợi ích với tiếp nhận thay đổi

Có thể dùng cấu trúc ngắn sau cho từng lợi ích:

| Trường | Ví dụ trong bài |
|---|---|
| Mã và tên lợi ích | B-01: Giảm thời gian chờ duyệt |
| Chủ sở hữu | Chủ quy trình duyệt phiếu |
| Phạm vi | Toàn bộ phiếu đủ điều kiện của các bộ phận trong đợt thí điểm, gồm cả thủ công |
| Mốc nền | 8 giờ làm việc/phiếu trên tập 200 phiếu đã xác định |
| Mục tiêu | Không quá 4,5 giờ/phiếu; giữ nguyên điều kiện kiểm soát |
| Thay đổi hành vi | Nộp đúng hồ sơ, xử lý tại hàng đợi thống nhất, không đi vòng ngoài quy trình |
| Điều kiện sẵn sàng | Quy tắc đúng, quyền đúng, dữ liệu đo được, có hỗ trợ |
| Khoảng trống tiếp nhận | Thành thạo 70%; năng lực hỗ trợ 75%; áp dụng 60% |
| Kết quả quan sát | 5,6 giờ/phiếu; cải thiện 30% so với mốc nền trong tập dữ liệu |
| Giả định chưa xác minh | Cơ cấu phiếu so sánh được; năng lực người duyệt đáp ứng khi tăng tải |
| Hành động và chủ trì | Đào tạo theo lỗi, xử lý kênh thủ công, bổ sung thời gian hỗ trợ |
| Điểm quyết định tiếp theo | Sau 10 ngày làm việc theo lịch được thống nhất |
| Điều kiện dừng hoặc thu hẹp | Lỗi điều kiện bắt buộc hoặc thiếu năng lực hỗ trợ gây rủi ro vận hành |

B-01 có thể liên kết với lợi ích giảm sai cấp, nhưng không được cộng các đại lượng khác đơn vị thành một “tổng lợi ích”. Nếu cùng một giờ điều phối được tính trong nhiều lợi ích tài chính, phải xử lý phần trùng trước khi tổng hợp.

## 11. Các lỗi thường gặp

- **Đếm người dự học thay vì người làm được việc:** sửa bằng bài thực hành theo vai trò, có tình huống biên và ngoại lệ.
- **Lấy điểm sẵn sàng trung bình che lỗi kiểm soát:** tách điều kiện bắt buộc khỏi điểm cải thiện.
- **Lấy dữ liệu trong hệ thống làm toàn bộ phạm vi:** bổ sung phiếu thủ công và nguồn đối chiếu độc lập.
- **Chỉ báo cáo nhóm áp dụng tốt:** báo cáo cả kết quả toàn phạm vi, nhóm chưa áp dụng và nguyên nhân khác biệt.
- **Đổi mốc bắt đầu đo khi phiếu bị chuyển nhầm:** giữ đồng hồ để phản ánh đúng chi phí chờ do điều phối.
- **Cho rằng người dùng không muốn đổi:** kiểm tra quyền truy cập, khả năng phục vụ ngoại lệ, kỹ năng và tải công việc trước.
- **Quy đổi độ trễ thành tiết kiệm tiền ngay:** xác minh cơ chế tài chính và tránh tính trùng.
- **Kết thúc quản lý lợi ích khi dự án bàn giao:** giao trách nhiệm vận hành và tiếp tục kiểm tra mức duy trì.

## 12. Tóm tắt

Lợi ích chỉ xuất hiện khi một chuỗi điều kiện vận hành cùng hoạt động: giải pháp đúng, người có khả năng tiếp nhận, hành vi thực sự thay đổi và kết quả được đo trên đúng phạm vi.

Trong ví dụ duyệt phiếu, phải giữ nguyên thứ tự kiểm tra số nguyên dương, kiểm tra chứng từ rồi mới phân cấp theo ngưỡng 20 triệu đồng. Mức sẵn sàng và tỷ lệ áp dụng giúp giải thích vì sao kết quả chưa đạt, nhưng không thay thế phép đo thời gian chờ và tỷ lệ sai cấp.

Câu hỏi quản trị quan trọng nhất không phải “đã triển khai xong chưa?”, mà là: **ai cần làm khác đi, bằng chứng nào cho thấy họ đã làm được, và thay đổi đó đã tạo ra lợi ích nào mà không làm suy giảm kiểm soát?**
