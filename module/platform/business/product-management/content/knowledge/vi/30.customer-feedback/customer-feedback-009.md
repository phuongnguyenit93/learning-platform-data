# Đo tác động của cải tiến sau khi phản hồi được xử lý

> **Trọng tâm bài học:** Thiết kế phép đo để xác nhận cải tiến xuất phát từ phản hồi có làm giảm vấn đề của đúng nhóm người dùng hay không. **Nguyên tắc cốt lõi:** Chốt giả thuyết, mẫu số, cửa sổ và quy tắc quyết định trước khi đọc kết quả; chỉ mở rộng khi bằng chứng về lợi ích, chất lượng dữ liệu và chỉ số bảo vệ cùng đáp ứng yêu cầu.

## Mục tiêu học tập

- Phân biệt trạng thái đã phát hành, đã được khách hàng xác nhận và đã kiểm chứng tác động.
- Viết hợp đồng đo lường có đối tượng đủ điều kiện, đơn vị phân tích, tử số, mẫu số và cửa sổ kết quả rõ ràng.
- Lựa chọn phép so sánh phù hợp, đồng thời chỉ ra giới hạn của kết luận nhân quả.
- Tính chênh lệch tuyệt đối, tương đối và đối chiếu khoảng bất định với ngưỡng đã chốt.
- Lập hồ sơ quyết định mở rộng, sửa tiếp hoặc dừng cải tiến, có xử lý dữ liệu thiếu và tác dụng phụ.

Một phản hồi được gắn nhãn “đã xử lý” mới cho biết nhóm đã làm xong một việc. Nó chưa cho biết khách hàng có bớt gặp vấn đề, có đạt mục tiêu dễ hơn hoặc có nhận thêm giá trị từ sản phẩm hay không. Trong quản lý sản phẩm, đo tác động là bước nối giữa lắng nghe khách hàng và quyết định tiếp theo: mở rộng cải tiến, điều chỉnh giải pháp, tiếp tục kiểm chứng hay dừng đầu tư.

Bài học này tập trung vào việc biến phản hồi thành giả thuyết có thể đo, thiết kế phép so sánh phù hợp và dùng kết quả để điều chỉnh hướng phát triển sản phẩm. Đối tượng cần đánh giá là thay đổi trong trải nghiệm và hành vi của người dùng, không chỉ là số yêu cầu đã đóng hoặc số tính năng đã phát hành.

## 1. Tách việc hoàn tất xử lý khỏi việc tạo ra tác động

Một vòng phản hồi đầy đủ thường đi qua các mắt xích:

**Phản hồi → xác định vấn đề → giả thuyết cải tiến → triển khai → người dùng tiếp cận → trải nghiệm thay đổi → kết quả thay đổi.**

```mermaid
flowchart TD
    A["Phản hồi và bằng chứng vấn đề"] --> B["Giả thuyết và hợp đồng đo lường"]
    B --> C["Chọn phép so sánh và chốt ngưỡng"]
    C --> D["Triển khai có giám sát"]
    D --> E{"Có sự cố nghiêm trọng?"}
    E -->|Có| F["Dừng hoặc quay lui, xử lý sự cố"]
    E -->|Không| G{"Dữ liệu hợp lệ và đủ cửa sổ?"}
    G -->|Chưa| H["Sửa phép đo hoặc chờ đủ kỳ theo kế hoạch"]
    H --> G
    G -->|Có| I["Ước lượng tác động và độ bất định"]
    I --> J{"Lợi ích và bảo vệ cùng đạt?"}
    J -->|Có| K["Mở rộng từng bước và theo dõi độ bền"]
    J -->|Chưa| L["Ghi rõ chưa đạt hoặc chưa rõ, sửa hay kiểm chứng tiếp"]
    F --> M["Cập nhật vấn đề và ưu tiên sản phẩm"]
    K --> M
    L --> M
    M --> B
```

Nhánh chờ dữ liệu không cho phép kéo dài thử nghiệm đến khi có kết quả đẹp. Nếu kế hoạch phân tích ban đầu đã kết thúc mà bằng chứng chưa đủ, cần ghi nhận kết luận đó và thiết kế lượt kiểm chứng tiếp theo phù hợp.

Mỗi mắt xích cần loại bằng chứng khác nhau:

| Câu hỏi | Bằng chứng phù hợp | Điều chưa thể kết luận |
|---|---|---|
| Nhóm đã xử lý yêu cầu chưa? | Bản sửa được phát hành, hướng dẫn hỗ trợ được cập nhật | Người dùng đã nhận được lợi ích |
| Đúng người đã tiếp cận thay đổi chưa? | Phiên bản, cờ tính năng, sự kiện hiển thị | Họ hiểu hoặc sử dụng được thay đổi |
| Vấn đề có giảm không? | Tỷ lệ lỗi, tỷ lệ hoàn thành tác vụ, phản hồi cùng chủ đề | Thay đổi đó gây ra mọi biến động quan sát được |
| Người dùng có đạt kết quả tốt hơn không? | Kết quả tác vụ, hành vi sử dụng có ý nghĩa, phỏng vấn theo tình huống | Cải tiến có lợi cho mọi phân khúc |
| Có đáng tiếp tục đầu tư không? | Mức tác động, độ tin cậy, tác dụng phụ, chi phí duy trì | Một chỉ số tăng đồng nghĩa toàn sản phẩm tốt hơn |

Chẳng hạn, trả lời khách hàng rằng lỗi đã được sửa là hoàn tất giao tiếp. Khách hàng xác nhận không còn tái hiện lỗi là bằng chứng vấn đề đã giảm đối với người đó. Tỷ lệ lỗi giảm trong nhóm đủ điều kiện và không phát sinh lỗi nghiêm trọng khác mới là bằng chứng rộng hơn về hiệu quả của bản sửa.

Không gộp ba trạng thái “đã phát hành”, “đã được khách hàng xác nhận” và “đã đo được tác động” thành một trạng thái duy nhất. Chúng có thể xảy ra ở những thời điểm khác nhau.

## 2. Đi từ lời phản hồi đến giả thuyết đo lường

### 2.1. Xác định vấn đề thay vì đo đúng giải pháp khách hàng đề xuất

Phản hồi “hãy thêm nút sao chép” là một đề xuất giải pháp. Vấn đề phía sau có thể là người dùng phải nhập lại thông tin giống nhau, mất thời gian hoặc dễ sai. Nếu nhóm thêm nút nhưng tổng thời gian làm việc không giảm, số lượt bấm nút cao chưa chứng minh nhóm giải quyết được vấn đề.

Trước khi chọn chỉ số, làm rõ:

- **Ai gặp vấn đề?** Người mới, quản trị viên, người dùng trên điện thoại hay một nhóm nhu cầu cụ thể?
- **Trong tình huống nào?** Khi thiết lập lần đầu, sử dụng hằng ngày hay xử lý trường hợp hiếm?
- **Họ không làm được điều gì?** Hoàn thành tác vụ, hiểu thông tin, khôi phục lỗi hay tin tưởng kết quả?
- **Thiệt hại là gì?** Mất thời gian, sai dữ liệu, bỏ cuộc, liên hệ hỗ trợ hoặc ngừng sử dụng?
- **Cơ chế cải tiến dự kiến là gì?** Giảm bước, làm rõ lựa chọn, tránh mất dữ liệu hay ngăn lỗi từ đầu?

Không cần chờ một bộ nghiên cứu hoàn hảo, nhưng cần đủ rõ để không dùng chỉ số của giải pháp thay cho kết quả người dùng cần.

### 2.2. Viết giả thuyết có điều kiện kiểm chứng

Mẫu hữu ích:

> Với [nhóm người dùng] trong [tình huống], nếu thay đổi [cơ chế], thì [kết quả người dùng] sẽ cải thiện, thể hiện qua [chỉ số và cửa sổ đo], trong khi [chỉ số bảo vệ] không xấu đi quá [ngưỡng].

**Ví dụ giả định xuyên suốt bài:** một ứng dụng quản lý công việc nhận phản hồi rằng màn hình thiết lập nhắc việc lặp lại khó hiểu. Người dùng không phân biệt được lựa chọn tần suất và thường bỏ dở. Nhóm thiết kế lại phần lựa chọn, thêm mô tả lịch bằng ngôn ngữ dễ hiểu và xem trước lịch trước khi lưu.

Giả thuyết là:

> Với người dùng mở màn hình thiết lập nhắc việc lặp lại, giao diện mới giúp nhiều người tạo thành công trong 24 giờ và vẫn giữ quy tắc nhắc việc đó bật đến ngày thứ 7. Tỷ lệ người gặp lỗi lưu không được tăng quá ngưỡng cho phép.

Đây là một giả thuyết về khả năng hoàn thành và duy trì thiết lập, không phải về “mức yêu thích giao diện mới”. Giữ quy tắc bật là một tín hiệu hành vi, chưa tự nó chứng minh người dùng đã nhận được đầy đủ giá trị. Nếu mục tiêu dài hạn là hoàn thành công việc đúng hạn, nhóm vẫn cần kiểm chứng mắt xích đó bằng dữ liệu sử dụng tiếp theo và nghiên cứu người dùng.

## 3. Thiết kế bộ chỉ số gọn nhưng đủ dùng

### 3.1. Chọn một chỉ số kết quả chính

Chỉ số chính là căn cứ ưu tiên để đánh giá giả thuyết, được chốt trước khi xem kết quả. Nên chọn chỉ số gần vấn đề đang xử lý, có thể đo trong thời gian hợp lý và đủ nhạy với cải tiến.

Các ví dụ:

| Vấn đề từ phản hồi | Chỉ số kết quả có thể chọn | Chỉ số dễ gây hiểu nhầm nếu dùng riêng |
|---|---|---|
| Khó hoàn tất đăng ký | Tỷ lệ người đủ điều kiện hoàn tất đăng ký trong thời hạn xác định | Lượt xem trang đăng ký |
| Không tìm được nội dung cần thiết | Tỷ lệ tìm kiếm dẫn đến tác vụ thành công theo định nghĩa rõ ràng | Tổng số lượt tìm kiếm |
| Nhập thông tin lặp lại quá lâu | Thời gian hoàn tất tác vụ kèm tỷ lệ hoàn thành | Số lần bấm nút sao chép |
| Không hiểu trạng thái yêu cầu | Tỷ lệ người hiểu đúng trạng thái qua kiểm tra hoặc nghiên cứu phù hợp | Lượt mở trang trạng thái |
| Cấu hình nhắc việc khó hiểu | Tỷ lệ tạo thành công và duy trì cấu hình đến ngày kiểm tra | Số lần mở màn hình cấu hình |

Chỉ số cần phản ánh mục đích. Thời gian trong ứng dụng giảm có thể tốt khi người dùng hoàn thành nhanh hơn, nhưng xấu khi họ bỏ cuộc. Vì thế, đo tốc độ thường phải đi kèm hoàn thành và chất lượng kết quả.

### 3.2. Dùng chỉ số chẩn đoán để hiểu cơ chế

Chỉ số chẩn đoán giải thích vì sao chỉ số chính thay đổi hoặc không thay đổi:

- Tỷ lệ đi qua từng bước của luồng.
- Tỷ lệ dùng bản xem trước hoặc trợ giúp.
- Thời gian hoàn tất, số lần quay lại sửa, số lần thử lưu.
- Tỷ lệ gặp từng loại lỗi.
- Tỷ lệ nhận được và thực sự nhìn thấy phiên bản mới.

Nếu tỷ lệ hoàn thành không tăng, dữ liệu từng bước có thể cho thấy nút thắt đã chuyển từ chọn tần suất sang cấp quyền thông báo. Không nên lập tức kết luận thiết kế mới vô ích chỉ vì kết quả cuối chưa đổi.

### 3.3. Đặt chỉ số bảo vệ và điều kiện dừng

Chỉ số bảo vệ giúp tránh cải thiện một phần nhưng làm hại phần khác. Tùy sản phẩm, chúng có thể là:

- Tỷ lệ lỗi, mất dữ liệu hoặc kết quả sai.
- Hiệu năng và độ ổn định.
- Yêu cầu hỗ trợ do thay đổi gây ra.
- Mức hoàn thành của nhóm sử dụng công nghệ hỗ trợ.
- Chi phí phục vụ, tỷ lệ hoàn tiền hoặc mức độ khó chịu do thông báo.

Phân biệt hai loại ngưỡng:

1. **Ngưỡng đánh giá:** mức xấu đi tối đa có thể chấp nhận trong phép so sánh.
2. **Ngưỡng dừng khẩn cấp:** sự cố cụ thể phải dừng triển khai hoặc quay lui ngay, chẳng hạn làm mất dữ liệu người dùng.

Một sự cố nghiêm trọng không cần chờ đủ cỡ mẫu mới hành động. Ngược lại, việc chưa thấy sự cố trong một mẫu nhỏ không đủ để chứng minh sản phẩm an toàn ở quy mô lớn.

### 3.4. Đặt phản hồi trực tiếp vào đúng vai trò

Các tín hiệu như điểm hài lòng sau tác vụ, số yêu cầu hỗ trợ hoặc lời xác nhận của người từng phản ánh đều hữu ích. Tuy nhiên:

- Người trả lời khảo sát có thể khác người không trả lời.
- Điểm hài lòng chung có thể bị tác động bởi nhiều yếu tố ngoài cải tiến.
- Số yêu cầu hỗ trợ có thể giảm vì người dùng bỏ đi hoặc khó liên hệ hơn.
- Một người xác nhận tốt lên không đại diện cho toàn bộ nhóm bị ảnh hưởng.

Kết hợp phản hồi trực tiếp với dữ liệu hành vi, thay vì để một nguồn thay thế hoàn toàn nguồn còn lại. Nếu khảo sát thay đổi câu hỏi, vị trí hiển thị hoặc thời điểm gửi, kết quả trước và sau không còn hoàn toàn cùng điều kiện.

## 4. Định nghĩa chỉ số trước khi thu thập dữ liệu

Tên chỉ số như “tỷ lệ sử dụng thành công” chưa đủ để hai người tính ra cùng một con số. Cần ghi rõ đơn vị, tử số, mẫu số và thời gian.

### 4.1. Hợp đồng đo lường tối thiểu

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Đối tượng đủ điều kiện | Ai có cơ hội gặp vấn đề và nhận cải tiến? Ai bị loại, vì sao? |
| Đơn vị phân tích | Người dùng, tài khoản, tổ chức, thiết bị hay lần thực hiện tác vụ? |
| Mốc bắt đầu | Khi phân nhóm, khi mở luồng lần đầu hay khi bắt đầu tác vụ? |
| Tử số | Hành vi nào được tính là đạt kết quả? Có cần loại trừ lỗi hoặc hủy ngay không? |
| Mẫu số | Toàn bộ người đủ điều kiện, người được phân nhóm hay người đã dùng tính năng? |
| Cửa sổ kết quả | 24 giờ, 7 ngày hay một chu kỳ sử dụng khác? |
| Phiên bản và nguồn dữ liệu | Sự kiện nào, hệ thống nào, biến thể nào? |
| Xử lý dữ liệu | Khử trùng lặp, dữ liệu đến muộn, người dùng nội bộ, dữ liệu thiếu |
| Quy tắc kết luận | Mức thay đổi đáng quan tâm, độ bất định, chỉ số bảo vệ, thời gian đọc kết quả |

Trong ví dụ nhắc việc:

- Đơn vị là **người dùng**, không phải lượt mở màn hình.
- Người dùng được phân nhóm khi lần đầu mở màn hình đủ điều kiện, trước khi giao diện khác nhau xuất hiện.
- Mỗi người chỉ đóng góp một đơn vị phân tích trong thử nghiệm.
- Chỉ số chính có tử số là người tạo thành công trong 24 giờ và giữ quy tắc vừa tạo bật tại mốc ngày 7.
- Mẫu số là toàn bộ người đã được phân vào nhóm tương ứng tại điểm đủ điều kiện.
- Chỉ đọc kết quả của các đợt người dùng đã có đủ 7 ngày theo dõi, kèm thời gian dự phòng cho dữ liệu đến muộn.

Để triển khai nhất quán trong ví dụ này, lấy **quy tắc được lưu thành công đầu tiên trong 24 giờ kể từ lúc phân nhóm**, kiểm tra trạng thái thực tế của chính quy tắc đó tại mốc phân nhóm cộng 7 ngày. Tắt rồi bật lại trước mốc kiểm tra vẫn được tính là đang bật; đây là phép đo trạng thái tại một mốc, không phải bằng chứng bật liên tục suốt 7 ngày. Không có lần lưu thành công trong 24 giờ là không đạt; thiếu bản ghi trạng thái ngày 7 là dữ liệu chưa biết, không tự coi là không đạt hoặc tự loại khỏi mẫu số.

Nếu chỉ lấy người đã tạo thành công làm mẫu số, nhóm sẽ bỏ qua chính những người vẫn gặp khó khăn. Tỷ lệ duy trì trong số người đã tạo vẫn có giá trị chẩn đoán, nhưng không thay thế tỷ lệ đạt kết quả trên toàn bộ nhóm được phân.

### 4.2. Đủ điều kiện, được phân nhóm và thực sự tiếp cận không phải một khái niệm

Cần theo dõi riêng ba tập hợp:

1. Người đủ điều kiện được tham gia đánh giá.
2. Người đã được phân vào một biến thể.
3. Người thực sự nhận và nhìn thấy biến thể đó.

Với thử nghiệm ngẫu nhiên, phân tích theo nhóm được phân ban đầu giúp giữ lợi ích của việc phân nhóm. Chỉ phân tích những người thực sự tương tác với thiết kế mới có thể tạo sai lệch: nhóm tương tác thường có động lực hoặc điều kiện sử dụng khác.

Tỷ lệ tiếp cận thấp vẫn phải được kiểm tra để chẩn đoán lỗi triển khai. Không tự ý loại người không tiếp cận khỏi kết quả chính sau khi đã nhìn thấy số liệu. Nếu muốn đánh giá nhóm tiếp cận, cần kế hoạch phân tích và giả định phù hợp, đồng thời công bố rõ khác biệt với kết quả theo phân nhóm ban đầu.

### 4.3. Thiết kế sự kiện vừa đủ, tránh thu thập thừa

Một bộ sự kiện minh họa có thể gồm:

| Sự kiện | Ý nghĩa | Thuộc tính cần thiết minh họa |
|---|---|---|
| `recurrence_setup_started` | Bắt đầu luồng đủ điều kiện | Mã người dùng giả danh, thời điểm, biến thể, nền tảng |
| `recurrence_preview_viewed` | Đã xem lịch dự kiến | Mã luồng, biến thể |
| `recurrence_save_succeeded` | Hệ thống xác nhận lưu thành công | Mã quy tắc, mã luồng, thời điểm |
| `recurrence_save_failed` | Lưu không thành công | Mã lỗi đã chuẩn hóa, mã luồng |
| `recurrence_disabled` | Tắt quy tắc | Mã quy tắc, thời điểm |

Sự kiện nhấn nút lưu không đồng nghĩa lưu thành công. Trạng thái quy tắc tại ngày 7 cũng không nên suy ra chỉ từ việc thiếu sự kiện tắt, nếu có thể kiểm tra trạng thái thực tế đáng tin cậy hơn.

Chỉ thu thập thuộc tính cần cho câu hỏi đo lường. Không gửi nội dung công việc hoặc phản hồi chứa dữ liệu cá nhân vào sự kiện phân tích khi không cần thiết. Áp dụng quyền truy cập và thời hạn lưu phù hợp với chính sách của sản phẩm.

## 5. Chọn phép so sánh theo mức độ cần chắc chắn

### 5.1. Thử nghiệm có nhóm đối chứng ngẫu nhiên

Khi phù hợp về sản phẩm và đạo đức, phân nhóm ngẫu nhiên giúp tách tác động của cải tiến khỏi nhiều khác biệt có sẵn giữa người dùng. Định trước:

- Đơn vị phân nhóm và thời điểm phân nhóm.
- Chỉ số chính, chỉ số bảo vệ và ngưỡng có ý nghĩa thực tế.
- Cỡ mẫu dự kiến, thời gian tối thiểu và cửa sổ kết quả.
- Phương pháp phân tích, điều kiện dừng và cách xử lý dữ liệu thiếu.

Cỡ mẫu phụ thuộc vào mức nền, độ biến động, mức thay đổi nhỏ nhất muốn phát hiện và độ chắc chắn mong muốn. Không có một cỡ mẫu cố định dùng được cho mọi sản phẩm. Thử nghiệm không đủ lực thống kê có thể không phát hiện được một cải tiến có ích.

Chọn đơn vị phân nhóm để giảm ảnh hưởng chéo. Trong sản phẩm cộng tác, chia ngẫu nhiên từng thành viên nhưng để họ cùng sửa một không gian làm việc có thể làm hai biến thể tác động lẫn nhau. Khi đó có thể cần phân nhóm theo tổ chức hoặc không gian làm việc, và phân tích phải tính đến cấu trúc nhóm thay vì coi mọi thành viên độc lập.

Không cố tình giữ một lỗi gây hại nghiêm trọng cho nhóm đối chứng chỉ để có phép đo đẹp. Sửa lỗi đó cho mọi người; đánh giá bằng phương pháp quan sát phù hợp và nêu giới hạn về quan hệ nhân quả.

### 5.2. So sánh trước và sau

Đây là lựa chọn thực dụng khi không thể có nhóm đối chứng, nhưng thường yếu hơn để kết luận nguyên nhân. Cần kiểm tra:

- Thành phần người dùng và lượng truy cập có thay đổi không?
- Có chiến dịch tiếp thị, thay đổi giá hoặc phát hành khác cùng lúc không?
- Có ngày lễ, ngày trong tuần hay mùa vụ ảnh hưởng không?
- Hệ thống đo có đổi sự kiện hoặc định nghĩa chỉ số không?
- Vấn đề ban đầu có tăng đột biến rồi tự quay về mức thông thường không?

Quan sát đủ nhiều mốc trước và sau, thay vì chọn một ngày xấu nhất trước phát hành để so với một ngày đẹp nhất sau phát hành. Đường cơ sở không chỉ là một số trung bình; xu hướng và biến động của nó cũng quan trọng.

### 5.3. Triển khai theo đợt và so sánh với nhóm tương tự

Có thể so sánh nhóm nhận cải tiến sớm với nhóm chưa nhận, hoặc so sánh mức thay đổi của hai nhóm. Tuy nhiên, nhóm nhận sớm thường được chọn vì sẵn sàng hơn, dùng nhiều hơn hoặc có nhu cầu đặc biệt. Những khác biệt này làm phép so sánh dễ sai lệch.

Với cách so sánh “chênh lệch của chênh lệch”:

**Ước lượng tác động = thay đổi của nhóm nhận cải tiến − thay đổi của nhóm so sánh.**

Ví dụ giả định riêng: tỷ lệ hoàn thành của nhóm nhận cải tiến tăng từ 50% lên 58%, còn nhóm so sánh tăng từ 52% lên 55%. Chênh lệch của chênh lệch là 8 − 3 = **5 điểm phần trăm**, không phải 8 điểm phần trăm.

Diễn giải này cần giả định quan trọng: nếu không có cải tiến, hai nhóm sẽ có xu hướng diễn biến tương tự. Dữ liệu trước triển khai có thể giúp đánh giá tính hợp lý của giả định, nhưng không bảo đảm nó luôn đúng. Đồng thời cần tránh thay đổi khác chỉ tác động lên một nhóm hoặc ảnh hưởng lan từ nhóm nhận sang nhóm so sánh.

### 5.4. Nghiên cứu định tính sau cải tiến

Quan sát người dùng làm lại tác vụ, phỏng vấn theo tình huống hoặc kiểm tra khả năng hiểu giúp trả lời những câu hỏi dữ liệu hành vi không giải thích được:

- Họ có nhận ra thay đổi không?
- Họ hiểu đúng hơn hay chỉ thử nhiều lần hơn?
- Vấn đề cũ đã hết hay chuyển sang bước khác?
- Có nhóm nào vẫn gặp rào cản mà số tổng che khuất không?

Nên mời cả người từng phản hồi, người không phản hồi và người đã bỏ dở nếu có thể tiếp cận phù hợp. Không dùng vài cuộc phỏng vấn để ước tính tỷ lệ tác động cho toàn bộ người dùng. Vai trò mạnh nhất của chúng là hiểu cơ chế và phát hiện điều chưa được đo.

## 6. Vận hành phép đo theo nhịp phát hành

### Trước phát hành

1. Gắn cải tiến với chủ đề phản hồi và bằng chứng vấn đề.
2. Viết giả thuyết, chốt chỉ số và ngưỡng quyết định.
3. Chốt phép so sánh, đối tượng, thời gian và người chịu trách nhiệm.
4. Xác nhận dữ liệu nền đủ dùng; lưu lại định nghĩa và cấu hình đo.
5. Kiểm tra sự kiện trên cả luồng thành công, thất bại, quay lại và thao tác lặp.

### Trong triển khai

- Kiểm tra đúng người nhận đúng phiên bản và phân nhóm không đổi giữa các lần sử dụng.
- Theo dõi lỗi, sự cố nghiêm trọng và chỉ số bảo vệ.
- Kiểm tra dữ liệu thiếu, sự kiện trùng, độ trễ và tỷ lệ phân nhóm thực tế so với kế hoạch.
- Ghi nhận phát hành hoặc chiến dịch đồng thời có thể ảnh hưởng kết quả.
- Không sửa định nghĩa chỉ số âm thầm chỉ vì kết quả chưa đẹp.

Trong thử nghiệm chia 50/50, một sai lệch lớn khỏi tỷ lệ dự kiến có thể báo hiệu lỗi phân nhóm hoặc ghi nhận. Không bỏ qua chỉ vì số người tham gia lớn. Cần tìm nguyên nhân trước khi tin kết quả.

### Sau khi đủ cửa sổ theo dõi

- Khóa kỳ đọc kết quả theo kế hoạch.
- Kiểm tra chất lượng dữ liệu trước khi diễn giải tác động.
- Phân tích chỉ số chính, bảo vệ và các phân khúc đã định trước.
- Dùng phỏng vấn hoặc phân tích luồng để giải thích kết quả.
- Ra quyết định và ghi rõ phần đã biết, phần chưa biết, người phụ trách bước tiếp theo.

Việc mở bảng theo dõi mỗi ngày để phát hiện sự cố khác với việc kết luận thắng thua mỗi ngày. Nếu dừng thử nghiệm ngay khi lần đầu thấy kết quả thuận lợi, nguy cơ kết luận sai tăng lên. Chọn trước thời điểm phân tích hoặc dùng phương pháp theo dõi tuần tự được thiết kế phù hợp.

Khung phân biệt chỉ số chất lượng dữ liệu, kết quả, chẩn đoán và bảo vệ, cùng lưu ý khi đọc kết quả sớm, được trình bày trong [hướng dẫn giai đoạn đang chạy thử nghiệm của Microsoft Research](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/).

## 7. Sản phẩm mẫu: đánh giá giao diện thiết lập nhắc việc

Toàn bộ số liệu dưới đây là **giả định phục vụ học tập**, không phải dữ liệu thị trường hay cam kết hiệu quả của một thiết kế.

### 7.1. Thiết kế đánh giá

Nhóm muốn kiểm chứng giả thuyết ở phần 2 bằng thử nghiệm ngẫu nhiên theo người dùng:

- Nhóm A dùng màn hình hiện tại; nhóm B dùng màn hình mới.
- Phân nhóm tại lần mở luồng đủ điều kiện đầu tiên, trước khi hiện giao diện khác nhau.
- Mỗi nhóm có 4.000 người; người dùng được giữ nguyên biến thể.
- Tất cả người trong kỳ phân tích đã có đủ 7 ngày theo dõi.
- Chỉ số chính là tỷ lệ tạo thành công trong 24 giờ và giữ quy tắc đó bật tại mốc ngày 7.
- Mức cải thiện có ý nghĩa thực tế được đặt trước là **3 điểm phần trăm** trên chỉ số chính.
- Chỉ số bảo vệ là tỷ lệ người gặp ít nhất một lỗi lưu trong 24 giờ; mức tăng tối đa cho phép là **0,8 điểm phần trăm**.
- Kế hoạch còn yêu cầu không có sự cố nghiêm trọng, dữ liệu hợp lệ và không có dấu hiệu bất lợi đáng kể trong những phân khúc quan trọng đã chọn trước.
- Quy tắc ra quyết định được chốt trước: cận dưới khoảng tin cậy hai phía 95% của chênh lệch chỉ số chính phải **lớn hơn +3 điểm phần trăm**, cận trên của chênh lệch lỗi lưu phải **nhỏ hơn +0,8 điểm phần trăm**. Đây là tiêu chuẩn minh họa tương đối chặt, không phải quy tắc mặc định cho mọi sản phẩm.
- Ngày 7 được tính từ phân nhóm, với quy tắc lưu đầu tiên như phần 4.1. Dữ liệu trạng thái bị thiếu phải được phục hồi hoặc xử lý theo kế hoạch dữ liệu thiếu đã định trước; không kết luận mở rộng từ số liệu chưa đáng tin.

Các ngưỡng này chỉ minh họa. Trong thực tế, ngưỡng phải xuất phát từ mức độ ảnh hưởng đến người dùng, chi phí và tiêu chuẩn chất lượng của sản phẩm, không chọn sau khi biết kết quả.

### 7.2. Kết quả quan sát

| Chỉ số | Nhóm A | Nhóm B | Chênh lệch B − A |
|---|---:|---:|---:|
| Người được phân nhóm | 4.000 | 4.000 | — |
| Tạo thành công trong 24 giờ | 2.400 / 4.000 = 60% | 2.720 / 4.000 = 68% | +8 điểm phần trăm |
| Tạo thành công và còn bật tại ngày 7, chỉ số chính | 2.080 / 4.000 = 52% | 2.360 / 4.000 = 59% | +7 điểm phần trăm |
| Gặp ít nhất một lỗi lưu trong 24 giờ | 80 / 4.000 = 2% | 84 / 4.000 = 2,1% | +0,1 điểm phần trăm |
| Gửi phản hồi đúng chủ đề khó thiết lập trong 7 ngày | 120 / 4.000 = 3% | 92 / 4.000 = 2,3% | −0,7 điểm phần trăm |

Mỗi tử số là số người duy nhất trong cùng nhóm, không phải số lượt sự kiện. Một người gửi ba phản hồi cùng chủ đề vẫn chỉ được tính một lần ở dòng cuối. Quy tắc mã hóa chủ đề phản hồi được giữ nhất quán giữa hai nhóm.

### 7.3. Đọc kết quả đúng đơn vị

Với chỉ số chính:

- Mức tăng tuyệt đối: 59% − 52% = **7 điểm phần trăm**.
- Mức tăng tương đối: (59% − 52%) / 52% ≈ **13,5%**.
- Trên 4.000 người mỗi nhóm, nhóm B có thêm 280 người đạt kết quả so với số quan sát ở nhóm A.

Không viết “tăng 7%” khi muốn nói tăng 7 điểm phần trăm. Cũng không lấy 280 người này nhân thẳng ra toàn bộ tệp khách hàng: tác động dự kiến khi mở rộng phụ thuộc số người thực sự đủ điều kiện và mức độ tương đồng với mẫu thử nghiệm.

Nếu giả định hai nhóm độc lập và mỗi người đóng góp một quan sát nhị phân, khoảng tin cậy 95% xấp xỉ cho chênh lệch chỉ số chính là **từ +4,8 đến +9,2 điểm phần trăm**. Đây là xấp xỉ theo tỷ lệ quan sát, chưa xét cấu trúc cụm, kiểm tra nhiều lần hoặc các điều chỉnh đặc biệt. Khoảng này giúp diễn đạt độ bất định thay vì xem +7 là con số chính xác tuyệt đối. Nó không có nghĩa mọi người dùng đều được lợi, cũng không phải xác suất 95% rằng một khoảng đã tính chứa tác động thật.

Để tự tính lại hai khoảng trong ví dụ, đặt `pA`, `pB` là tỷ lệ ở mỗi nhóm, `nA`, `nB` là số người: `SE = sqrt(pA × (1 − pA) / nA + pB × (1 − pB) / nB)`; khoảng xấp xỉ là `(pB − pA) ± 1,96 × SE`. Nhân kết quả với 100 để đổi sang điểm phần trăm. Đây là xấp xỉ chuẩn Wald; [NIST trình bày công thức và giới hạn của phương pháp này](https://itl.nist.gov/div898/software/dataplot/refman1/auxillar/diffprop.htm), đặc biệt không nên mặc định dùng khi mẫu nhỏ hoặc biến cố quá hiếm.

Trong ví dụ, cả ước lượng trung tâm lẫn cận dưới xấp xỉ đều cao hơn ngưỡng thực tế +3 điểm phần trăm đã chốt. Điều đó tạo bằng chứng thuận lợi cho giả thuyết trong tập người đủ điều kiện đã nghiên cứu.

### 7.4. Không bỏ qua chỉ số bảo vệ

Tỷ lệ lỗi lưu tăng 0,1 điểm phần trăm. Chỉ nhìn 0,1 < 0,8 chưa đủ để kết luận chỉ số bảo vệ đã đạt, vì ước lượng vẫn có bất định.

Với cùng cách tính xấp xỉ đơn giản, cận trên của khoảng tin cậy hai phía 95% cho mức tăng lỗi là khoảng **+0,72 điểm phần trăm**, thấp hơn ngưỡng +0,8. Trong phạm vi giả định của ví dụ và quy tắc đánh giá được chốt trước, kết quả này phù hợp với yêu cầu bảo vệ. Trong dự án thật, cần chọn trước kiểm định một phía hay hai phía, mức tin cậy và phương pháp cho chỉ số bảo vệ; không đổi cách tính sau khi xem dữ liệu để đạt ngưỡng.

Dòng phản hồi cùng chủ đề giảm là tín hiệu hỗ trợ, nhưng không tự chứng minh người dùng đã hết khó khăn. Cần kiểm tra khả năng tiếp cận kênh hỗ trợ có giữ nguyên không, và xem họ có chuyển sang một chủ đề khó khăn khác không.

### 7.5. Quyết định có điều kiện

Nếu chất lượng dữ liệu đạt, không có sự cố nghiêm trọng và các phân khúc quan trọng không xuất hiện vấn đề đáng lo, nhóm có thể mở rộng theo kế hoạch triển khai từng bước. Kết luận phù hợp là:

> Trong nhóm người mở luồng đủ điều kiện, giao diện mới cải thiện tỷ lệ tạo và giữ thiết lập đến ngày 7. Cận trên của mức tăng lỗi lưu thấp hơn ngưỡng xấu đi cho phép theo phép đo đã chọn. Tiếp tục mở rộng có giám sát, đồng thời kiểm tra liệu thiết lập được duy trì có giúp người dùng hoàn thành công việc tốt hơn hay không.

Không kết luận “toàn bộ trải nghiệm nhắc việc đã được giải quyết” hoặc “doanh thu sẽ tăng tương ứng 13,5%”. Phép đo chưa trả lời những câu hỏi đó.

### 7.6. Hồ sơ quyết định hoàn chỉnh và nhánh ngoại lệ

Để hoàn tất tình huống giả định, bổ sung đầu vào nghiệm thu: đã đối soát đủ 8.000 người, không trùng mã hoặc đổi biến thể, không thiếu trạng thái ở mốc ngày 7, không có sự cố nghiêm trọng. Các phân khúc nền tảng và người dùng mới/cũ đã đăng ký trước không ghi nhận tín hiệu bất lợi cần chặn; điều này không bảo đảm mọi nhóm nhỏ đều an toàn. Sản phẩm bàn giao của người quản lý sản phẩm là hồ sơ sau, không chỉ là biểu đồ tỷ lệ:

| Trường hồ sơ | Nội dung đã điền cho tình huống giả định |
|---|---|
| Vấn đề và thay đổi | Khó hiểu tần suất nhắc việc; làm rõ lựa chọn và thêm xem trước lịch, không thay đổi kênh hỗ trợ |
| Phạm vi bằng chứng | Người mở luồng đủ điều kiện, phân nhóm ngẫu nhiên trước khi thấy giao diện; 4.000 người mỗi nhóm; đủ cửa sổ 7 ngày |
| Chất lượng dữ liệu | Đối soát phân nhóm, khử trùng lặp, đầy đủ trạng thái và nguồn lưu thành công phía hệ thống; không đưa nội dung công việc vào dữ liệu phân tích |
| Kết quả chính | 52% → 59%; +7 điểm phần trăm, khoảng 95% xấp xỉ [+4,8; +9,2], vượt ngưỡng +3 theo quy tắc đã chốt |
| Bảo vệ | Lỗi lưu 2% → 2,1%; cận trên khoảng 95% xấp xỉ +0,72 điểm phần trăm, dưới ngưỡng +0,8; không có sự cố nghiêm trọng |
| Phản hồi hỗ trợ | Tỷ lệ phản ánh đúng chủ đề 3% → 2,3%, chỉ là tín hiệu bổ trợ; chưa suy ra mức hài lòng hoặc doanh thu |
| Quyết định | Cho phép mở rộng từng bước trong tập người đủ điều kiện; không gắn nhãn đã giải quyết toàn bộ trải nghiệm nhắc việc |
| Trách nhiệm và bước tiếp | PM lưu kết luận, người phân tích đối soát dữ liệu, kỹ thuật trực giám sát. Ở đợt mở rộng tiếp, tăng tỷ lệ nhận bản mới từ 50% lên 75% trong người đủ điều kiện mới; giữ 25% ở bản hiện tại bằng phân nhóm ngẫu nhiên, không chuyển biến thể của người thuộc thử nghiệm cũ |
| Kỳ đọc tiếp và điều kiện đổi quyết định | Đọc sau khi đợt mở rộng đầu có đủ 7 ngày và 48 giờ chờ dữ liệu đến muộn; nếu chưa đạt cỡ mẫu đã định thì chưa nâng phạm vi. Kiểm tra lại lợi ích, bảo vệ và phân khúc theo kế hoạch; sự cố mất dữ liệu làm dừng ngay, không chờ kỳ đọc |
| Giới hạn | Chưa kiểm chứng hoàn thành công việc đúng hạn, tác động dài hạn hoặc toàn bộ người dùng chưa từng mở luồng |

Bốn lựa chọn thiết kế đáng chú ý:

1. **Phân nhóm trước khi thấy giao diện và giữ mẫu số ban đầu:** tránh chỉ chọn người đã thành công ở giao diện mới, vốn có thể làm tỷ lệ đẹp lên do chọn mẫu.
2. **Gắn lần lưu đầu tiên với trạng thái ngày 7:** tạo một định nghĩa tái lập được khi một người tạo nhiều quy tắc; đồng thời thừa nhận trạng thái đang bật chỉ là tín hiệu gần, chưa phải kết quả công việc cuối cùng.
3. **Đọc cả khoảng bất định của lợi ích lẫn bảo vệ:** tránh mở rộng chỉ vì +7 lớn hoặc +0,1 nhỏ; điều kiện được so với ngưỡng đã đăng ký, không đổi sau khi xem số.
4. **Mở rộng theo đợt có người phụ trách:** giữ khả năng phát hiện vấn đề ở người mới tiếp cận và có đường quay lui thay vì đóng hồ sơ ngay sau phát hành.

**Ngoại lệ dữ liệu thiếu:** nếu phát hiện 160 người nhóm B thiếu trạng thái ngày 7 do lỗi đồng bộ, cổng chất lượng không còn đạt, dù bảng tổng đang thuận lợi. Tạm giữ mở rộng, bảo toàn phân nhóm ban đầu, phục hồi trạng thái từ nguồn có thẩm quyền hoặc thực hiện phân tích độ nhạy theo kế hoạch đã chốt; không xóa 160 người khỏi mẫu số hay coi tất cả là thất bại để có một con số tiện dùng. Nếu không khôi phục được độ tin cậy, ghi “chưa xác nhận tác động” và lập lượt kiểm chứng mới.

**Ngoại lệ an toàn:** phát hiện bản mới xóa quy tắc của người dùng thì dừng hoặc quay lui ngay theo quy trình sự cố. Lợi ích trung bình không bù cho vi phạm điều kiện dừng nghiêm trọng.

## 8. Xử lý các kết quả không rõ ràng hoặc trái chiều

### Kết quả chưa đủ chắc chắn

Một ước lượng nhỏ với khoảng bất định rộng không có nghĩa “không có tác động”. Có thể mẫu chưa đủ, người dùng chưa tiếp cận, cửa sổ đo quá ngắn hoặc tác động thật gần bằng không.

Kiểm tra lần lượt chất lượng dữ liệu, mức tiếp cận, thời gian theo dõi và độ nhạy của phép đo. Chỉ kéo dài hoặc thiết kế lại khi có lý do rõ ràng và kế hoạch phân tích phù hợp; không kéo dài vô thời hạn cho đến khi thấy kết quả mong muốn. Cũng cân nhắc liệu giá trị kỳ vọng có đáng với chi phí thu thập thêm bằng chứng hay không.

### Chỉ số chính tăng nhưng bảo vệ xấu đi

Tạm dừng mở rộng, khoanh vùng nguyên nhân và quyết định sửa hoặc quay lui. Ví dụ, rút ngắn luồng giúp nhiều người lưu hơn nhưng làm họ thiết lập sai lịch. Khi đó tỷ lệ hoàn tất tăng không đủ để gọi là cải tiến thành công.

### Người từng phản hồi hài lòng nhưng số tổng không đổi

Có thể cải tiến giải quyết rất tốt một vấn đề hẹp, còn phần lớn người dùng chưa từng gặp vấn đề đó. Đánh giá trên nhóm đủ điều kiện, quy mô người bị ảnh hưởng và mức thiệt hại đã tránh được. Một cải tiến quan trọng về khả năng tiếp cận hoặc độ tin cậy không nhất thiết phải làm chỉ số tổng tăng rõ rệt mới đáng triển khai.

### Số tổng tăng nhưng một nhóm quan trọng bị thiệt

Tách theo nền tảng, nhóm nhu cầu hoặc đặc điểm sử dụng đã được xác định trước. Nếu thử thêm nhiều cách chia sau khi thấy dữ liệu, ghi rõ đó là khám phá để hình thành giả thuyết mới, không xem ngay là kết luận chắc chắn. Mẫu của từng nhóm nhỏ hơn nên bất định thường lớn hơn.

Không lấy lợi ích trung bình để che một rào cản nghiêm trọng. Có thể cần sửa riêng luồng, giới hạn phạm vi phát hành hoặc nghiên cứu bổ sung trước khi mở rộng.

### Phản hồi cùng chủ đề không giảm

Kiểm tra nội dung thay vì chỉ đếm. Người dùng có thể chưa cập nhật ứng dụng, chưa biết lỗi đã sửa hoặc đang dùng một đường đi chưa được cải tiến. Cũng có thể giải pháp chỉ làm thay đổi biểu hiện, không xử lý nguyên nhân gốc.

Số phản hồi tuyệt đối còn phụ thuộc lượng sử dụng. Nếu số người đủ điều kiện tăng gấp đôi, số yêu cầu hỗ trợ tăng nhẹ nhưng tỷ lệ trên nhóm đủ điều kiện giảm có thể là kết quả tích cực. Ngược lại, tỷ lệ giảm nhưng tổng số người bị ảnh hưởng vẫn lớn là lý do tiếp tục ưu tiên vấn đề.

## 9. Báo cáo để đưa ra quyết định, không chỉ trình bày biểu đồ

Một bản tổng kết gọn nên có các phần sau:

| Nội dung | Điều cần ghi |
|---|---|
| Vấn đề và bằng chứng ban đầu | Ai gặp khó khăn, trong tình huống nào, mức độ ảnh hưởng |
| Thay đổi đã làm | Phạm vi phiên bản, nền tảng, đối tượng và thời điểm triển khai |
| Giả thuyết | Cơ chế dự kiến tạo ra kết quả tốt hơn |
| Cách đánh giá | Đơn vị, mẫu số, cửa sổ, nhóm so sánh và giới hạn |
| Kết quả | Mức nền, mức mới, chênh lệch tuyệt đối, tương đối khi hữu ích, độ bất định |
| Chất lượng và bảo vệ | Dữ liệu thiếu, lỗi, tác dụng phụ, nhóm có rủi ro |
| Giải thích từ người dùng | Điều đã bớt khó và điều vẫn còn vướng |
| Quyết định | Mở rộng, sửa tiếp, thu thập thêm bằng chứng hay dừng |
| Theo dõi tiếp | Chỉ số nào, khi nào đọc, ai chịu trách nhiệm và điều gì sẽ khiến đổi quyết định |

Phân biệt trong câu chữ:

- **Quan sát:** tỷ lệ hoàn thành tăng sau phát hành.
- **Diễn giải có điều kiện:** kết quả phù hợp với giả thuyết cải tiến giúp giảm khó khăn.
- **Kết luận nhân quả:** chỉ dùng khi thiết kế và chất lượng bằng chứng hỗ trợ phù hợp.

Giữ liên kết giữa chủ đề phản hồi, cải tiến và kết quả đo. Điều này giúp nhóm biết dạng vấn đề nào thường tạo giá trị khi giải quyết, thay vì chỉ biết đội ngũ đã đóng bao nhiêu yêu cầu.

## 10. Đóng vòng phản hồi và đưa bài học vào lộ trình

Đo lường chỉ hữu ích khi dẫn tới hành động. Sau đánh giá:

1. **Cập nhật trạng thái có bằng chứng.** Tách “đã phát hành” khỏi “đã xác nhận hiệu quả”, ghi phạm vi đã kiểm chứng và giới hạn còn lại.
2. **Thông báo phù hợp cho người đã phản hồi.** Nói rõ điều đã đổi, nơi có thể sử dụng và mời họ phản ánh nếu vẫn gặp vấn đề. Không bắt họ phải đồng ý rằng cải tiến đã thành công.
3. **Cập nhật hiểu biết về vấn đề.** Nếu giả thuyết sai, lưu lý do và bằng chứng, không chỉ đóng mục công việc.
4. **Điều chỉnh ưu tiên.** Giảm ưu tiên nếu vấn đề đã giảm đủ; tiếp tục đầu tư nếu tác động còn lớn; dừng một hướng giải pháp nếu không tạo giá trị tương xứng.
5. **Theo dõi sau mở rộng.** Kiểm tra độ bền của tác động và các nhóm mới tiếp cận. Hiệu ứng mới lạ, mức hỗ trợ đặc biệt trong thử nghiệm hoặc thành phần người dùng khác có thể làm kết quả thay đổi.

Khi không còn nhóm đối chứng sau triển khai toàn bộ, số liệu theo dõi vẫn hữu ích cho vận hành nhưng không nên gán mọi biến động tiếp theo cho cải tiến ban đầu.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đóng toàn bộ yêu cầu rồi báo “cải tiến thành công” | Nhầm đầu ra công việc với kết quả; người dùng có thể vẫn mắc lỗi cũ | Tách trạng thái đã phát hành và đã xác nhận tác động; yêu cầu bằng chứng kết quả trong đúng nhóm gặp vấn đề |
| Chỉ chia số người còn bật ngày 7 cho số người đã lưu | Loại người bỏ dở sau phân nhóm, che mất nút thắt cần cải thiện | Dùng toàn bộ người được phân nhóm đủ cửa sổ làm mẫu số chính; giữ tỷ lệ trong số đã lưu làm chẩn đoán riêng |
| Gộp người mới tham gia 2 ngày với người đủ 7 ngày hoặc tự xóa người thiếu trạng thái | Nhầm chưa đủ thời gian với không đạt và bỏ qua dữ liệu thiếu; hai nhóm có thể bị lệch khác nhau | Chốt mốc cắt theo thời điểm phân nhóm giống nhau cho cả hai; người chưa đủ kỳ chờ đợt đọc sau, dữ liệu thiếu phải được điều tra và xử lý theo kế hoạch |
| Thấy tỷ lệ phân nhóm lệch lớn nhưng vẫn đọc kết quả như bình thường | Có thể lỗi phân nhóm hoặc ghi nhận, làm mất tính so sánh | Đối soát số được phân từ nguồn gốc với dữ liệu phân tích, kiểm tra sai lệch tỷ lệ mẫu; tạm hoãn kết luận đến khi giải thích và khắc phục được |
| Gọi tăng 52% → 59% là “tăng 7%” | Nhầm đơn vị tuyệt đối và tương đối khiến mức tác động bị hiểu sai | Viết “+7 điểm phần trăm, tương đối khoảng +13,5%”; ghi mức nền để người đọc tự kiểm |
| Mỗi ngày kiểm định rồi dừng ngay khi thấy thắng | Chọn thời điểm dựa vào kết quả làm tăng nguy cơ kết luận sai | Theo dõi hằng ngày để phát hiện sự cố, nhưng kết luận theo kỳ và phương pháp đã chốt; nếu theo dõi tuần tự phải dùng thiết kế thống kê phù hợp |
| Chấp nhận chỉ số chính tăng dù lỗi lưu hoặc nhóm dùng công nghệ hỗ trợ xấu đi | Tối ưu số trung bình, bỏ qua tác hại và độ bất định của bảo vệ | Kiểm tra cận bất định của bảo vệ, phân khúc đã định trước và điều kiện dừng; khoanh vùng, sửa hoặc quay lui thay vì dùng lợi ích tổng để bỏ qua vi phạm |

## Bài thực hành

Mọi dữ kiện trong bốn bài dưới đây đều là giả định học tập. Mỗi bài độc lập, không cộng số liệu giữa các bài.

### Bài 1. Tính tác động quan sát và giới hạn kết luận

Một nhóm nhận phản hồi rằng trang tra cứu yêu cầu khó hiểu. Sau khi đổi bố cục, tỷ lệ hoàn thành tác vụ tăng từ 64% lên 70%. Cùng thời gian đó, nhóm hỗ trợ giảm số yêu cầu cùng chủ đề từ 90 xuống 84. Lượng người đủ điều kiện tăng từ 1.000 lên 1.400. Không có nhóm đối chứng; chiến dịch hướng dẫn người mới cũng chạy trong kỳ sau.

**Đầu ra:** một bảng tính ngắn và đoạn kết luận tối đa ba câu, trả lời đủ bốn ý:

1. Mức tăng tuyệt đối và tương đối của tỷ lệ hoàn thành là bao nhiêu?
2. Tỷ lệ người gửi yêu cầu hỗ trợ theo chủ đề thay đổi thế nào, nếu mỗi số đếm là một người duy nhất và cùng cửa sổ quan sát?
3. Có thể kết luận bố cục mới gây ra toàn bộ cải thiện không?
4. Cần kiểm tra thêm điều gì trước khi đóng vấn đề là “đã xác nhận hiệu quả”?

### Bài 2. Chọn đúng người, mốc thời gian và mẫu số

Một thử nghiệm thiết lập lịch có 500 người được phân ngẫu nhiên vào mỗi nhóm. Tại ngày đọc đã chốt, 400 người mỗi nhóm đủ 7 ngày theo dõi; 100 người còn lại mỗi nhóm chỉ có 3 ngày và thuộc các đợt tuyển sau. Kế hoạch chỉ đọc các đợt đã đủ 7 ngày, giữ nguyên phân nhóm của họ. Trong 400 người đủ kỳ: A có 168 người lưu thành công trong 24 giờ và quy tắc lưu đầu tiên đang bật ở ngày 7; B có 196 người đạt cùng định nghĩa. B có tổng cộng 810 sự kiện lưu thành công từ 270 người khác nhau; trong đó chỉ 196 người đạt chỉ số chính. Dữ liệu của các đợt đủ kỳ không thiếu.

**Đầu ra:** ghi tử số, mẫu số, tỷ lệ chính A/B và chênh lệch điểm phần trăm; giải thích vì sao không dùng 810, 270 hoặc 500 làm mẫu số của kết quả chính hiện tại. Nêu cách xử lý 100 người chưa đủ kỳ mà không coi họ là thất bại.

### Bài 3. Quyết định khi khoảng bất định chưa qua ngưỡng

Một thử nghiệm đã kết thúc đúng kế hoạch, dữ liệu hợp lệ, không có sự cố nghiêm trọng. Quy tắc đăng ký trước yêu cầu cận dưới khoảng tin cậy 95% của cải thiện chỉ số chính phải lớn hơn +2 điểm phần trăm và cận trên của mức tăng lỗi không được vượt +0,5 điểm phần trăm. Kết quả chỉ số chính là +4 điểm phần trăm, khoảng [ +1; +7 ]; lỗi tăng +0,2 điểm phần trăm, khoảng [ −0,1; +0,7 ].

**Đầu ra:** bảng hai dòng đánh giá từng điều kiện; một quyết định mở rộng hay giữ phạm vi và hai bước tiếp theo. Phân biệt “chưa đủ bằng chứng đạt” với “đã chứng minh gây hại”; không đề xuất kéo dài đến khi thấy thắng.

### Bài 4. Lập hồ sơ kiểm chứng khi triển khai không ngẫu nhiên

Sáu không gian làm việc được chọn nhận bố cục tìm kiếm mới vì quản trị viên sẵn sàng thử. Sáu không gian khác tiếp tục dùng bản cũ. Tỷ lệ hoàn thành tác vụ theo ba tuần trước và tuần sau như sau; đây là tỷ lệ mô tả gộp theo nhóm, chưa có điều chỉnh thống kê:

| Nhóm | Trước tuần 1 | Trước tuần 2 | Trước tuần 3 | Tuần sau |
|---|---:|---:|---:|---:|
| Nhận bố cục mới | 40% | 42% | 44% | 52% |
| So sánh | 50% | 52% | 54% | 57% |

Trong tuần sau, chỉ nhóm nhận bố cục mới còn được huấn luyện tìm kiếm. Dữ liệu lỗi và khả năng hoàn thành của người dùng trình đọc màn hình chưa thu thập đầy đủ. Không có thông tin để khẳng định các thành viên trong cùng không gian độc lập.

**Đầu ra:** tính chênh lệch của chênh lệch mô tả từ tuần trước cuối đến tuần sau; viết hồ sơ năm trường gồm kết quả, giới hạn nhân quả, trạng thái xử lý phản hồi, phép kiểm chứng tiếp và điều kiện nghiệm thu. Đề xuất cách tách hiệu quả bố cục khỏi huấn luyện, có xét ảnh hưởng chéo trong một không gian; không tự coi bảo vệ chưa đo là đã đạt.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1**

1. Tỷ lệ hoàn thành tăng **6 điểm phần trăm**, tương đương **9,375%** so với mức nền 64%, có thể làm tròn thành 9,4%.
2. Tỷ lệ liên hệ theo chủ đề giảm từ 90 / 1.000 = **9%** xuống 84 / 1.400 = **6%**: giảm **3 điểm phần trăm**, tương đương khoảng **33,3%** so với mức nền. Số đếm giảm 6 người là một góc nhìn khác, không thay thế tỷ lệ.
3. **Chưa thể.** Chiến dịch hướng dẫn, thay đổi thành phần người dùng và các yếu tố thời gian có thể góp phần tạo kết quả. Cách diễn đạt đúng là “cải thiện được quan sát sau triển khai”, kèm giới hạn về nguyên nhân.
4. Kiểm tra định nghĩa hoàn thành, tính nhất quán của dữ liệu và mẫu số, cửa sổ đủ dài, các nhóm người dùng, thay đổi kênh hỗ trợ, lỗi hoặc tác dụng phụ; quan sát người dùng làm lại tác vụ; xem có thể bổ sung phép so sánh đáng tin cậy hơn hay không. Không tự động coi giảm liên hệ hỗ trợ là khách hàng hài lòng hơn.

Đoạn kết luận mẫu: “Sau triển khai, hoàn thành tăng 6 điểm phần trăm và tỷ lệ liên hệ cùng chủ đề giảm 3 điểm phần trăm. Chưa tách được tác động của bố cục khỏi chiến dịch hướng dẫn đồng thời. Giữ trạng thái đã phát hành, chưa xác nhận riêng tác động của bố cục; bổ sung kiểm tra dữ liệu, bảo vệ và phép so sánh.”

**Bài 2**

- A: tử số 168, mẫu số 400, tỷ lệ **42%**. B: tử số 196, mẫu số 400, tỷ lệ **49%**. Chênh lệch **+7 điểm phần trăm**; đây là mô tả, chưa có khoảng bất định để kết luận đạt một ngưỡng hiệu quả.
- 810 là số sự kiện, một người có thể lưu nhiều lần; 270 là người đã lưu ở B, loại mất người chưa lưu nên chỉ dùng cho chẩn đoán. Mẫu số 500 đưa thêm 100 người chưa có cơ hội hoàn tất cửa sổ 7 ngày vào tỷ lệ hiện tại, không đúng kế hoạch đã chốt.
- Giữ 100 người mỗi nhóm trong hồ sơ phân nhóm, đọc kết quả khi đợt của họ đủ kỳ theo cùng quy tắc cho cả hai nhóm. Không xóa họ vĩnh viễn và không tính là không đạt chỉ vì thời gian theo dõi chưa đủ.

**Bài 3**

| Điều kiện | Đánh giá |
|---|---|
| Lợi ích: cận dưới lớn hơn +2 | Chưa đạt: +1 không lớn hơn +2, dù ước lượng trung tâm +4 thuận lợi |
| Bảo vệ: cận trên không vượt +0,5 | Chưa đạt: +0,7 vượt +0,5; chưa loại trừ mức xấu đi không chấp nhận được |

Giữ phạm vi, chưa mở rộng. Không kết luận đã chứng minh bản mới gây hại: khoảng lỗi còn bao gồm mức không tăng, nhưng chưa đủ bằng chứng để xác nhận bảo vệ. Hai bước tiếp theo: (1) kiểm tra cơ chế tạo lợi ích, nguyên nhân lỗi và các phân khúc đã định trước để chọn sửa gì; (2) nếu giá trị kỳ vọng đáng kiểm chứng tiếp, thiết kế thử nghiệm mới hoặc sửa đổi kế hoạch bằng phương pháp hợp lệ với cỡ mẫu, ngưỡng và kỳ đọc chốt trước. Không âm thầm nối dài phép thử đã kết thúc đến lần đầu đạt ngưỡng.

**Bài 4**

| Trường hồ sơ | Gợi ý điền |
|---|---|
| Kết quả | Nhóm nhận tăng 52 − 44 = 8 điểm phần trăm; nhóm so sánh tăng 57 − 54 = 3; chênh lệch của chênh lệch mô tả là **+5 điểm phần trăm** |
| Giới hạn nhân quả | Xu hướng trước cùng tăng 2 điểm mỗi tuần hỗ trợ tính hợp lý ban đầu, không bảo đảm giả định tiếp tục đúng. Huấn luyện chỉ có ở nhóm nhận gây nhiễu; việc chọn nhóm sẵn sàng và phụ thuộc trong không gian cũng ngăn kết luận nhân quả đơn giản |
| Trạng thái phản hồi | Đã phát hành trong nhóm thử, chưa xác nhận riêng hiệu quả bố cục; bảo vệ chưa đủ dữ liệu, không gắn nhãn đã giải quyết |
| Kiểm chứng tiếp | Nếu khả thi, phân nhóm ngẫu nhiên theo không gian làm việc ở lượt mới, cho hai nhóm cùng điều kiện huấn luyện và lịch đo; giữ thành viên một không gian cùng biến thể, phân tích có xét cụm. Cỡ mẫu phải tính theo số cụm và tương quan, không chỉ tổng thành viên |
| Điều kiện nghiệm thu | Trước lượt mới chốt người đủ điều kiện, tác vụ thành công, mẫu số, cửa sổ, ngưỡng lợi ích và bảo vệ; đối soát dữ liệu lỗi và khả năng tiếp cận, kiểm tra khoảng bất định bằng phương pháp phù hợp với cụm rồi mới quyết định mở rộng |

Lý do chọn kiểm chứng này là tách yếu tố huấn luyện và hạn chế ảnh hưởng chéo. Không tự suy ra 12 không gian đã đủ lực thống kê; nếu không thể thử ngẫu nhiên thì dùng thiết kế quan sát có giả định rõ ràng và giữ giới hạn nhân quả trong báo cáo.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khách hàng xác nhận lỗi đã hết vẫn chưa đủ để nói cải tiến có tác động tốt với toàn bộ nhóm bị ảnh hưởng?
2. Chỉ số kết quả chính, chỉ số chẩn đoán và chỉ số bảo vệ khác nhau ở vai trò nào?
3. Vì sao một sự kiện nhấn nút lưu không thể thay thế sự kiện hệ thống xác nhận lưu thành công?
4. Nếu phản hồi cùng chủ đề giảm nhưng người dùng khó tìm kênh hỗ trợ hơn, cần diễn giải kết quả thế nào?
5. Khoảng tin cậy của tác động chứa 0 có chứng minh cải tiến hoàn toàn vô ích không? Vì sao?
6. Khi nào phải dừng triển khai ngay thay vì chờ đủ cỡ mẫu, và việc đó khác kết luận thắng thua sớm như thế nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Xác nhận đó là bằng chứng cho một người trong một tình huống; họ không đại diện tự động cho người chưa trả lời, người bỏ dở hoặc phân khúc khác. Cần đo kết quả trên tập đủ điều kiện với chất lượng và bảo vệ phù hợp để mở rộng phạm vi kết luận.
2. Chỉ số chính trả lời giả thuyết kết quả; chẩn đoán giải thích mắt xích thay đổi; bảo vệ kiểm tra phần không được xấu đi quá mức. Số lượt xem trước lịch tăng có thể giải thích cơ chế nhưng không thay cho kết quả tạo và giữ thiết lập, cũng không thay kiểm tra lỗi lưu.
3. Nhấn nút chỉ là ý định thao tác; yêu cầu có thể lỗi mạng, bị từ chối hoặc không ghi được dữ liệu. Nguồn xác nhận thành công và trạng thái thực tế giúp tránh tính hành động thất bại thành kết quả đạt.
4. Chưa thể coi giảm phản hồi là vấn đề giảm vì xác suất gửi phản hồi đã đổi. Kiểm tra khả năng tiếp cận kênh, tỷ lệ trên nhóm đủ điều kiện và dữ liệu hành vi; nêu rõ kết quả trước/sau không còn cùng điều kiện thu thập.
5. Không. Dữ liệu có thể chưa đủ chính xác để phân biệt không tác động với lợi ích hoặc tác hại nhỏ; cần xem độ rộng khoảng, cỡ mẫu, mức tiếp cận và ngưỡng thực tế đã chốt. Không phát hiện tác động khác với chứng minh tác động bằng không.
6. Dừng ngay khi xảy ra sự cố nghiêm trọng đã xác định, như mất dữ liệu người dùng. Đây là hành động bảo vệ, không phải tuyên bố hiệu quả dựa trên một lần kiểm định thuận lợi; không cần tiếp tục gây hại để đạt cỡ mẫu.

</details>

## Checklist nghiệm thu

- [ ] Chủ đề phản hồi, nhóm gặp vấn đề và cơ chế cải tiến liên kết được trong cùng hồ sơ.
- [ ] Trạng thái đã phát hành, khách hàng xác nhận và tác động được kiểm chứng được ghi riêng.
- [ ] Chỉ số chính có tử số, mẫu số, đơn vị và mốc bắt đầu đủ rõ để hai người tính lại như nhau.
- [ ] Quy tắc nhiều lần lưu, trùng sự kiện, dữ liệu thiếu và đến muộn được chốt trước khi đọc kết quả.
- [ ] Mỗi đợt người dùng trong phân tích có đủ cửa sổ; không loại người bỏ dở khỏi mẫu số sau phân nhóm.
- [ ] Nguồn xác nhận thành công và trạng thái kết quả đã đối soát; sai lệch tỷ lệ phân nhóm được điều tra.
- [ ] Phép so sánh và giới hạn nhân quả nêu rõ thay đổi đồng thời, ảnh hưởng chéo hoặc phụ thuộc cụm nếu có.
- [ ] Báo cáo ghi mức nền, mức mới, điểm phần trăm và độ bất định; ngưỡng không bị đổi theo kết quả.
- [ ] Chỉ số bảo vệ, phân khúc quan trọng, điều kiện dừng và quyền quay lui có bằng chứng kiểm tra; chưa đo không được coi là đạt.
- [ ] Hồ sơ có quyết định, người chịu trách nhiệm, kỳ đọc tiếp, điều kiện đổi quyết định và giới hạn dữ liệu được thu thập.

## Kết luận

Tác động của một cải tiến không nằm ở việc phản hồi đã được trả lời hay tính năng đã được phát hành. Nó nằm ở việc vấn đề của đúng nhóm người dùng có thực sự giảm, kết quả họ cần có tốt hơn và lợi ích đó có đi kèm tác dụng phụ chấp nhận được hay không.

Một vòng đánh giá tốt bắt đầu trước phát hành: xác định vấn đề, viết giả thuyết, chốt mẫu số và cửa sổ, chọn phép so sánh rồi mới đọc dữ liệu. Kết quả cuối cùng phải giúp nhóm quyết định bước tiếp theo và học được điều gì có giá trị cho sản phẩm.

## Tài liệu tham khảo

1. [GOV.UK Service Standard, mục 10: Define what success looks like and publish performance data](https://www.gov.uk/service-manual/service-standard/point-10-define-success-publish-performance-data). Tra cứu cách xác định thành công của dịch vụ, kết hợp số liệu với nghiên cứu người dùng và dùng bằng chứng để điều chỉnh cải tiến.
2. [Microsoft Research: Patterns of Trustworthy Experimentation, During-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-during-experiment-stage/). Tra cứu phân loại chỉ số chất lượng, kết quả, chẩn đoán, bảo vệ; giám sát sai lệch tỷ lệ mẫu và lưu ý về đọc kết quả sớm.
3. [Microsoft Research: Patterns of Trustworthy Experimentation, Post-Experiment Stage](https://www.microsoft.com/en-us/research/articles/patterns-of-trustworthy-experimentation-post-experiment-stage/). Tra cứu đánh giá sau thử nghiệm, quyết định phát hành khi chỉ số trái chiều và lưu giả thuyết cùng kết quả để đóng vòng học hỏi.
4. [NIST Dataplot: Difference of Proportion Confidence Limits](https://itl.nist.gov/div898/software/dataplot/refman1/auxillar/diffprop.htm). Tra cứu khoảng tin cậy chênh lệch hai tỷ lệ, công thức xấp xỉ Wald và các phương pháp thay thế khi độ bao phủ của xấp xỉ không phù hợp.
