# Đánh giá giải pháp theo giá trị, mức độ sử dụng được và chi phí

> **Trọng tâm bài học:** Đánh giá các phương án trên cùng vấn đề, cùng nhóm người dùng và cùng khoảng thời gian, đồng thời tách lợi ích kỳ vọng khỏi bằng chứng đã quan sát. **Nguyên tắc cốt lõi:** Lọc điều kiện bắt buộc trước khi đánh đổi giá trị, mức độ sử dụng được và chi phí; khi giả định còn có thể đảo ngược lựa chọn, hãy chọn phép thử tiếp theo thay vì vội phê duyệt triển khai.

## Mục tiêu học tập

- Phân biệt giá trị người dùng, giá trị kinh doanh và chỉ số sử dụng để tránh tính trùng lợi ích.
- Tính lợi ích kỳ vọng và chi phí vòng đời với mẫu số, đơn vị và khoảng thời gian nhất quán.
- Thiết kế tác vụ kiểm thử trung lập để quan sát khả năng hoàn thành, lỗi và phục hồi.
- Áp dụng điều kiện bắt buộc và phân tích độ nhạy để chọn phương án đáng kiểm chứng.
- Lập hồ sơ quyết định có bằng chứng, tiêu chí tiếp tục hoặc dừng và cách xử lý ngoại lệ.

Một giải pháp có thể giải quyết đúng vấn đề nhưng vẫn không đáng triển khai: người dùng không hiểu cách dùng, lợi ích chỉ xuất hiện ở một nhóm rất nhỏ, hoặc chi phí vận hành vượt xa chi phí xây dựng. Ngược lại, giải pháp đơn giản chưa chắc là lựa chọn tốt nếu nó chuyển phần việc khó sang người dùng hay đội hỗ trợ.

Trong quản lý sản phẩm, đánh giá giải pháp là quá trình chọn cách tạo ra kết quả có ý nghĩa với nguồn lực hữu hạn. Đây không phải cuộc thi chọn ý tưởng nhiều tính năng nhất. Người quản lý sản phẩm cần nối vấn đề đã xác nhận với giả thuyết giải pháp, kiểm tra khả năng người dùng nhận được giá trị, rồi cân nhắc toàn bộ chi phí để quyết định thử, xây, thu hẹp hay dừng.

Bài học thuộc phần **Thiết kế giải pháp**, tập trung vào ba câu hỏi:

1. **Giá trị:** Nếu giải pháp hoạt động như kỳ vọng, điều gì tốt hơn, cho ai, và tốt hơn bao nhiêu?
2. **Mức độ sử dụng được:** Người dùng mục tiêu có thể hoàn thành công việc quan trọng trong bối cảnh thực tế không?
3. **Chi phí:** Để tạo ra, duy trì và thay thế giải pháp, tổ chức phải bỏ ra những gì và từ bỏ cơ hội nào?

Kết thúc bài, bạn có thể lập một hồ sơ đánh giá có căn cứ, so sánh các phương án trên cùng điều kiện và chọn phép thử tiếp theo trước khi cam kết nguồn lực lớn.

## 1. Bắt đầu từ quyết định, không bắt đầu từ bảng điểm

Bảng điểm chỉ hữu ích khi đội biết đang quyết định điều gì. “Chọn hướng để thử trong hai tuần” khác với “duyệt đầu tư triển khai cho toàn bộ khách hàng”. Cùng một bằng chứng có thể đủ cho quyết định đầu tiên nhưng chưa đủ cho quyết định thứ hai.

Trước khi so sánh, thống nhất một khung ngắn:

- **Nhóm người dùng:** Ai gặp vấn đề? Nhóm nào chưa nằm trong phạm vi?
- **Công việc và tình huống:** Họ đang cố làm gì, ở đâu, với công cụ và hạn chế nào?
- **Kết quả mong muốn:** Thay đổi nào cho thấy vấn đề được giải quyết?
- **Hiện trạng:** Người dùng đang làm thế nào, mất bao lâu, lỗi gì, với tần suất nào?
- **Giới hạn quyết định:** Có bao nhiêu thời gian, ngân sách, năng lực triển khai và điều kiện bắt buộc?
- **Mức cam kết:** Chọn ý tưởng để kiểm tra, làm thử trong phạm vi hẹp hay triển khai rộng?

Ví dụ, “thêm bộ lọc nâng cao” mô tả một đầu ra. “Giúp nhân viên hỗ trợ tìm đúng phiếu cần xử lý mà không bỏ sót yêu cầu khẩn cấp” mới mô tả kết quả. Có thể đạt kết quả này bằng bộ lọc, hàng đợi mặc định, nhãn gợi ý hoặc thay đổi quy trình; không nên khóa giải pháp trước khi đánh giá.

Luôn có phương án **giữ nguyên hiện trạng** hoặc **cải tiến không cần xây tính năng mới**. Nếu mọi lựa chọn trong bảng đều là các biến thể của ý tưởng đội yêu thích, bảng so sánh chưa giúp kiểm tra quyết định thực sự.

## 2. Đánh giá giá trị: ai được lợi và lợi ích đến từ đâu?

### 2.1. Tách giá trị người dùng và giá trị kinh doanh

Giá trị người dùng có thể là giảm thời gian, giảm lỗi, giảm lo lắng, tăng quyền chủ động hoặc hoàn thành được việc trước đây không thể làm. Giá trị kinh doanh có thể là giữ chân khách hàng, tăng chuyển đổi, giảm chi phí phục vụ hoặc mở được một phân khúc phù hợp với định vị sản phẩm.

Hai loại giá trị cần có quan hệ nhân quả hợp lý, không chỉ xuất hiện cạnh nhau trên một slide.

```text
Thay đổi trong giải pháp
        ↓
Người dùng thực hiện được hành vi tốt hơn
        ↓
Kết quả công việc của người dùng cải thiện
        ↓
Kết quả sản phẩm hoặc kinh doanh được kỳ vọng cải thiện
```

Ví dụ: lưu sẵn chế độ xem hàng đợi có thể giúp nhân viên tìm phiếu nhanh hơn; từ đó có thêm năng lực xử lý yêu cầu. Nhưng điều này không tự động chứng minh doanh thu tăng hay chi phí nhân sự giảm. Muốn khẳng định các kết quả sau cùng, cần kiểm tra tiếp những mắt xích còn lại như nhu cầu chưa được phục vụ, mức sử dụng năng lực và tác động đến khách hàng.

### 2.2. Đừng dùng quy mô thị trường thay cho phạm vi nhận giá trị

Số người có tài khoản không bằng số người gặp vấn đề, và số người nhìn thấy tính năng không bằng số người nhận được lợi ích. Hãy phân biệt:

| Thành phần | Câu hỏi cần trả lời | Bằng chứng có thể dùng |
|---|---|---|
| Tần suất cơ hội | Công việc cần cải thiện xuất hiện bao nhiêu lần? | Nhật ký tác vụ, quan sát, dữ liệu hành vi |
| Phạm vi áp dụng | Bao nhiêu cơ hội phù hợp với giải pháp? | Phân loại trường hợp, điều kiện dữ liệu |
| Tiếp cận và sử dụng | Người dùng đủ điều kiện có chọn dùng không? | Thử nghiệm phạm vi hẹp, phễu sử dụng |
| Thành công | Khi dùng, họ có hoàn thành đúng công việc không? | Kiểm thử tác vụ, đo lỗi và kết quả |
| Mức cải thiện | Mỗi lần thành công tốt hơn hiện trạng bao nhiêu? | So sánh thời gian, chất lượng, công sức |

Một công thức ước lượng sơ bộ là:

```text
Lợi ích kỳ vọng trong một kỳ
= Số cơ hội liên quan
× Tỷ lệ áp dụng được
× Tỷ lệ sử dụng trong số cơ hội áp dụng được
× Tỷ lệ thành công khi sử dụng
× Lợi ích trung bình mỗi lần thành công
```

Đây là mô hình suy nghĩ, không phải công thức bảo đảm dự báo chính xác. Từng tỷ lệ phải có mẫu số rõ ràng để tránh nhân hai lần cùng một phần suy giảm. Nếu tỷ lệ tiếp cận và tỷ lệ chọn dùng được đo riêng, có thể tách chúng ra; không tách chỉ để bảng trông chi tiết hơn.

Nếu lần sử dụng thất bại làm mất thêm thời gian, phải trừ chi phí thất bại. Nếu lợi ích đã được đo bình quân trên **mọi** tác vụ, bao gồm cả tác vụ thất bại và không sử dụng, không tiếp tục nhân thêm các tỷ lệ tương ứng.

### 2.3. Giữ cả lợi ích khó quy đổi thành tiền

Độ tin cậy, khả năng tiếp cận và sự an tâm có thể quan trọng dù chưa thể định giá chính xác. Có thể dùng chỉ số thay thế phù hợp, chẳng hạn số bước cần trợ giúp hoặc tỷ lệ người dùng hiểu đúng trạng thái xử lý. Ghi rõ đây là chỉ số thay thế, không khẳng định nó tương đương trực tiếp với một khoản doanh thu.

Đừng loại bỏ lợi ích của nhóm nhỏ chỉ vì tổng lượng sử dụng thấp. Với một quy trình thiết yếu, khả năng hoàn thành của nhóm có nhu cầu hỗ trợ có thể là điều kiện bắt buộc, không phải một khoản điểm cộng tùy chọn.

## 3. Đánh giá mức độ sử dụng được trong công việc thực tế

Mức độ sử dụng được không đồng nghĩa với “giao diện đẹp” hay “người tham gia thích ý tưởng”. Nó thể hiện ở việc một nhóm người dùng xác định có thể hoàn thành mục tiêu đúng, hiệu quả và với trải nghiệm chấp nhận được trong một bối cảnh xác định.

### 3.1. Quan sát toàn bộ đường đi tới kết quả

Một giải pháp có thể dễ dùng sau khi mở nhưng rất khó được tìm thấy. Có thể thao tác nhanh ở tình huống chuẩn nhưng gây lỗi khi dữ liệu thiếu. Hãy kiểm tra ít nhất các đoạn sau:

1. **Nhận biết:** Người dùng có nhận ra giải pháp tồn tại và phù hợp với lúc nào không?
2. **Hiểu:** Nhãn, điều kiện và hậu quả thao tác có rõ không?
3. **Bắt đầu:** Có cần quyền truy cập, cấu hình, dữ liệu hay đào tạo trước không?
4. **Hoàn thành:** Người dùng có làm đúng công việc mà không cần người hướng dẫn cứu giúp không?
5. **Phục hồi:** Khi chọn sai, mất kết nối hoặc dữ liệu bất thường, họ có nhận ra và sửa được không?
6. **Lặp lại:** Khi quay lại sau một thời gian, họ có tiếp tục dùng được không?

Khả năng tiếp cận cần được kiểm tra trong các bước này: điều hướng bằng bàn phím, khả năng đọc nội dung, trạng thái không chỉ phân biệt bằng màu và cách công nghệ hỗ trợ truyền đạt thông tin. Không nên để đến cuối mới hỏi một câu chung chung về “trải nghiệm cho tất cả mọi người”.

### 3.2. Dùng tác vụ trung lập thay cho câu hỏi dẫn dắt

Yêu cầu “hãy dùng bộ lọc mới để tìm phiếu” đã tiết lộ cách giải. Một tác vụ tốt hơn là:

> Bạn bắt đầu ca trực và cần xác định yêu cầu của khách hàng doanh nghiệp đang quá hạn. Hãy tìm phiếu cần xử lý trước và giải thích vì sao bạn chọn phiếu đó.

Từ một tác vụ như vậy, ghi nhận:

- Tỷ lệ hoàn thành đúng mà không có trợ giúp.
- Thời gian hoàn thành và điểm bắt đầu, kết thúc được dùng để đo.
- Lỗi nghiêm trọng, đặc biệt là hiểu nhầm khiến bỏ sót công việc quan trọng.
- Số lần cần trợ giúp hoặc phải làm lại.
- Nhận xét sau tác vụ, tách khỏi hành vi quan sát được.

Phản hồi “tôi sẽ dùng” là tín hiệu về ý định. Nó chưa chứng minh sử dụng lặp lại. Kiểm thử nguyên mẫu giúp phát hiện vấn đề hiểu và thao tác, nhưng không thay thế được đo lường trong công việc thật, nơi có áp lực thời gian, tác vụ xen ngang và thói quen cũ.

### 3.3. Đánh giá đúng nhóm và đúng mức độ nghiêm trọng

Người mới và người có kinh nghiệm có thể gặp khó khăn khác nhau. Nếu chỉ kiểm tra với người đã tham gia thiết kế, kết quả thường không phản ánh quá trình tự khám phá của người dùng mới.

Một vài người tham gia đủ để phát hiện các lỗi cụ thể có thể rất có ích, nhưng không đủ để khẳng định chính xác tỷ lệ thành công của toàn bộ khách hàng. Khi cần ước lượng tỷ lệ hoặc so sánh chênh lệch nhỏ, phải thiết kế việc lấy mẫu và phân tích phù hợp với mức rủi ro của quyết định.

Cũng không nên lấy trung bình để che lỗi nghiêm trọng. Chín tác vụ hoàn thành nhanh không bù được một lỗi làm lộ thông tin hay khiến người dùng tưởng đã hoàn tất thao tác quan trọng trong khi thực tế chưa xong.

## 4. Đánh giá chi phí theo vòng đời, không chỉ số ngày lập trình

Một ước lượng “mất hai tuần” thường chỉ nói đến phần nhìn thấy đầu tiên. Tổng chi phí có thể bao gồm:

| Nhóm chi phí | Ví dụ cần xem xét |
|---|---|
| Khám phá và thiết kế | Nghiên cứu, nguyên mẫu, kiểm tra giả thuyết |
| Xây dựng và tích hợp | Phát triển, kiểm thử, tích hợp hệ thống, chuẩn bị dữ liệu |
| Triển khai | Chuyển dữ liệu, cấu hình, đào tạo, truyền thông, hỗ trợ ban đầu |
| Vận hành | Hạ tầng, dịch vụ ngoài, hỗ trợ, xử lý trường hợp ngoại lệ |
| Bảo trì | Sửa lỗi, nâng cấp phụ thuộc, thay đổi quy tắc nghiệp vụ |
| Rủi ro và kiểm soát | Phân quyền, rà soát dữ liệu, phương án khôi phục |
| Thay thế hoặc kết thúc | Xuất dữ liệu, bỏ tính năng, chuyển nhà cung cấp, gỡ phụ thuộc |

Chi phí còn xuất hiện ở phía người dùng: thời gian học, chuyển đổi thói quen, nhập lại dữ liệu hoặc kiểm tra kết quả. Nếu chỉ giảm việc cho đội phát triển nhưng tăng việc cho hàng nghìn người dùng, giải pháp có thể không rẻ xét trên toàn hệ thống.

### 4.1. Ghi rõ đơn vị và khoảng thời gian

Không cộng trực tiếp ngày công, tiền thuê dịch vụ và mức rủi ro thành một con số tùy ý. Có thể trình bày cạnh nhau hoặc quy đổi bằng giả định đã thống nhất. “20 ngày công” là tổng công sức của con người, không tự động bằng 20 ngày theo lịch; thời gian chờ phê duyệt hay phụ thuộc hệ thống khác có thể làm lịch dài hơn.

Mọi phương án phải dùng cùng khoảng thời gian để so sánh, ví dụ chi phí đầu tư ban đầu cộng sáu tháng vận hành. Ghi rõ có tính thời gian triển khai, giai đoạn tăng dần người dùng và chi phí ngừng phương án cũ hay không.

### 4.2. Đừng bỏ qua chi phí cơ hội

Nếu một nhóm dành sáu tuần cho phương án A, công việc B có thể phải lùi lại. Chi phí cơ hội là giá trị của lựa chọn tốt nhất bị từ bỏ, không phải toàn bộ tổng giá trị của mọi ý tưởng chưa làm.

Trong thực hành, cần trả lời: “Với cùng nguồn lực khan hiếm này, việc nào khác có thể tạo kết quả tốt hơn?” Một giải pháp có lợi ích dương vẫn có thể không nên được ưu tiên ngay.

### 4.3. Dùng khoảng ước lượng khi chưa biết rõ

Ghi “khoảng 15–25 ngày công, phụ thuộc chất lượng dữ liệu nhập” trung thực và hữu ích hơn một con số chính xác giả tạo. Sau đó tìm yếu tố làm khoảng dao động rộng nhất: phụ thuộc bên ngoài, dữ liệu chưa sẵn sàng hay khối lượng xử lý ngoại lệ.

Với một số chi phí rủi ro có dữ liệu tương đối đáng tin, có thể tính xác suất nhân mức thiệt hại để hỗ trợ so sánh. Nhưng giá trị kỳ vọng không thay thế việc xem xét hậu quả nghiêm trọng. Một tổn hại không chấp nhận được không trở nên chấp nhận được chỉ vì xác suất được ước lượng thấp.

## 5. Lọc điều kiện bắt buộc trước khi chấm điểm

Có hai loại tiêu chí cần phân biệt:

- **Điều kiện bắt buộc:** Vi phạm thì chưa được triển khai, dù tổng lợi ích cao.
- **Tiêu chí có thể đánh đổi:** Tốt hơn ở mặt này có thể bù phần nào cho việc kém hơn ở mặt khác.

Ví dụ điều kiện bắt buộc: không cho người dùng xem phiếu ngoài quyền truy cập; có cách khôi phục khi thay đổi cấu hình; không làm mất khả năng hoàn thành công việc thiết yếu của nhóm người dùng mục tiêu. Đội cần xác định mức bắt buộc dựa trên bối cảnh và người chịu trách nhiệm phù hợp, không tự biến mọi mong muốn thành điều kiện loại.

Trình tự hợp lý là:

```mermaid
flowchart TD
    A["Xác nhận vấn đề, phạm vi và hiện trạng"] --> B["Kiểm tra điều kiện bắt buộc"]
    B --> C{"Đủ bằng chứng đáp ứng?"}
    C -->|Không đạt| D["Loại khỏi triển khai hoặc sửa thiết kế"]
    C -->|Chưa xác minh| E["Chọn phép thử an toàn cho điều kiện còn thiếu"]
    C -->|Đạt| F["So sánh giá trị, sử dụng được và chi phí"]
    F --> G["Phân tích độ nhạy và độ chắc chắn"]
    G --> H{"Bằng chứng đủ cho mức cam kết?"}
    H -->|Chưa đủ| I["Kiểm chứng giả định có thể đảo quyết định"]
    H -->|Đủ| J["Ghi quyết định, giới hạn và lịch xem lại"]
    E --> B
    I --> F
```

Nhánh “chưa xác minh” khác nhánh “không đạt”: có thể cần nghiên cứu thêm nhưng chưa được mặc định đủ điều kiện triển khai. Sau mỗi phép thử, đội cập nhật bằng chứng rồi quay lại đúng điểm ra quyết định, không giữ nguyên điểm số cũ khi giả định đã thay đổi.

Nếu chưa có bằng chứng phương án đáp ứng điều kiện bắt buộc, trạng thái là **chưa xác minh**, không tự động ghi “đạt”. Có thể cho phép nghiên cứu tiếp trong môi trường phù hợp, nhưng chưa coi đó là phương án đủ điều kiện triển khai.

## 6. Lập bảng đánh giá mà không tạo cảm giác chắc chắn giả

Bảng tốt cần giữ được ba lớp thông tin:

1. **Ước lượng:** Kết quả và chi phí được dự đoán là gì?
2. **Bằng chứng:** Dự đoán dựa trên quan sát, phép đo hay ý kiến nào?
3. **Độ chưa chắc chắn:** Điều gì chưa biết có thể đảo ngược quyết định?

Nên ghi các giá trị thô trước khi chuyển thành điểm. Nếu dùng thang 1–5, định nghĩa từng mức trước khi chấm. “Dễ dùng: 4” không có nghĩa rõ ràng nếu một người hiểu là giao diện quen thuộc và người khác hiểu là phần lớn người dùng hoàn thành tác vụ không trợ giúp.

Một thang điểm nội bộ có thể dùng các mốc như: chưa hoàn thành được tác vụ chính; hoàn thành nhưng cần trợ giúp; hoàn thành độc lập trong phần lớn tình huống đã kiểm tra; hoàn thành ổn định cả các tình huống ngoại lệ quan trọng. Mốc nào cũng phải đi kèm phạm vi kiểm tra, không được dùng cảm nhận thay dữ liệu.

Có thể dùng điểm tổng có trọng số để cấu trúc thảo luận:

```text
Điểm tổng = Tổng của (trọng số tiêu chí × điểm tiêu chí)
```

Khi dùng, cần lưu ý:

- Quy ước cùng chiều: điểm cao luôn tốt hơn; với chi phí, cần đổi thành mức phù hợp nguồn lực thay vì cộng thẳng số ngày công.
- Trọng số phản ánh ưu tiên chiến lược của quyết định, không điều chỉnh sau để ý tưởng yêu thích thắng.
- Không tính trùng, chẳng hạn vừa chấm số giờ tiết kiệm vừa chấm năng suất nếu cả hai cùng đại diện một lợi ích.
- Một điểm chênh nhỏ trên thang thứ bậc không chứng minh lợi ích thực tế chênh tương ứng.
- Thay đổi hợp lý trọng số hoặc giả định mà thứ hạng đảo liên tục là dấu hiệu cần thêm bằng chứng, không phải lý do thêm chữ số thập phân.

Giữ độ tin cậy cạnh từng ước lượng thay vì che nó trong một hệ số duy nhất. Nếu có nhân hệ số tin cậy để tạo kịch bản thận trọng, phải giải thích cách xác định và tránh coi kết quả là lợi ích đã được đo.

## 7. Sản phẩm mẫu: chọn cách tìm phiếu hỗ trợ cần xử lý

### 7.1. Đề bài và các giả định

Đây là **tình huống giả lập để học cách đánh giá**, không phải số liệu thực tế hay chuẩn tham chiếu ngành.

Một sản phẩm hỗ trợ khách hàng phục vụ các nhóm vận hành. Mỗi tháng có 12.000 lượt tìm và chọn phiếu; trong đó 3.000 lượt thuộc công việc mục tiêu: tìm phiếu cần xử lý trước khi bắt đầu một đợt làm việc. Các lượt còn lại không nằm trong mô hình lợi ích dưới đây.

Đội cân nhắc:

- **A: Hướng dẫn và bộ lọc hiện có.** Chuẩn hóa cách đặt tên và đào tạo ngắn, chưa thêm màn hình mới.
- **B: Chế độ xem hàng đợi lưu sẵn.** Cung cấp các hàng đợi phù hợp vai trò, người dùng vẫn quyết định phiếu nào cần xử lý.
- **C: Gợi ý phiếu ưu tiên theo quy tắc.** Hệ thống đề xuất phiếu, kèm lý do và cho phép người dùng đổi lựa chọn.
- **Hiện trạng:** Không thay đổi, dùng để làm mốc so sánh.

Mục tiêu giả định của quyết định là tìm hướng có thể tiết kiệm ít nhất **50 giờ thao tác mỗi tháng khi vận hành ổn định**, không làm tăng lỗi chọn sai mức ưu tiên; giới hạn nguồn lực là **30 ngày công**, gồm đầu tư ban đầu và dự phòng bảo trì cho sáu tháng vận hành. Các khoản tiền trực tiếp được theo dõi riêng và trong ví dụ này chưa phải yếu tố phân biệt đã biết.

Mọi phương án vẫn phải giữ đúng quyền truy cập. Các ước lượng sau chưa phải kết quả kiểm thử và chỉ dùng để chọn hướng xác minh tiếp.

### 7.2. Ước lượng lợi ích có điều kiện

Các tỷ lệ trong bảng có mẫu số nối tiếp nhau: áp dụng được trên 3.000 lượt mục tiêu; sử dụng trên số lượt áp dụng được; thành công trên số lượt thực sự sử dụng.

| Giả định ở trạng thái ổn định | A | B | C |
|---|---:|---:|---:|
| Tỷ lệ lượt áp dụng được | 80% | 90% | 95% |
| Tỷ lệ sử dụng trong số lượt áp dụng được | 50% | 80% | 80% |
| Tỷ lệ thành công khi sử dụng | 80% | 90% | 90% |
| Phút tiết kiệm mỗi lần thành công | 2 | 2 | 2,5 |
| Phút tiết kiệm kỳ vọng mỗi tháng | 1.920 | 3.888 | 5.130 |
| Giờ tiết kiệm kỳ vọng mỗi tháng | 32 | 64,8 | 85,5 |

Ví dụ, với B:

```text
3.000 × 0,90 × 0,80 × 0,90 × 2
= 3.888 phút/tháng
= 64,8 giờ/tháng
```

Để phép tính đơn giản, ví dụ đang giả định lượt không thành công không tạo khoản thời gian tăng thêm và các lần tiết kiệm không bị tính trùng. Đây là giả định phải kiểm tra: nếu người dùng mất thêm thời gian quay về cách cũ sau khi thất bại, lợi ích ròng sẽ thấp hơn bảng.

Giờ tiết kiệm là **năng lực thao tác được giải phóng**, không phải tiền đã thu về. Đội cần quan sát năng lực đó được dùng vào việc gì và kết quả phục vụ có thay đổi không. Cũng không được nhân ngay 64,8 giờ với toàn bộ thời gian dự án: giai đoạn xây dựng chưa tạo lợi ích, còn giai đoạn triển khai có thể chưa đạt mức sử dụng ổn định.

### 7.3. Đặt lợi ích cạnh chi phí và điều kiện sử dụng

| Ước lượng phục vụ sàng lọc | A | B | C |
|---|---:|---:|---:|
| Đầu tư ban đầu, ngày công | 8 | 20 | 45 |
| Bảo trì dự phòng, ngày công/tháng vận hành | 0,5 | 1 | 3 |
| Tổng đầu tư và sáu tháng bảo trì, ngày công | 11 | 26 | 63 |
| Rủi ro sử dụng cần kiểm tra | Không nhớ quy trình | Chọn nhầm hàng đợi | Quá tin vào gợi ý |

Cách tính tổng của B là `20 + 6 × 1 = 26 ngày công`. Đây là tổng công sức, chưa phải lịch hoàn thành. Nếu ba phương án có lịch ra mắt khác nhau, cần thêm một mô hình theo tháng để so sánh thời điểm lợi ích thực sự xuất hiện.

Theo các giả định hiện có:

- A nằm trong giới hạn nguồn lực nhưng chưa đạt mục tiêu 50 giờ/tháng.
- B có khả năng đạt mục tiêu và nằm trong giới hạn nguồn lực.
- C có lợi ích dự kiến lớn nhất nhưng vượt giới hạn ngày công, nên không phù hợp cho phạm vi quyết định hiện tại. Không vì vậy mà kết luận C luôn là ý tưởng kém.

**Quyết định hợp lý lúc này là chọn B để kiểm chứng, chưa phê duyệt triển khai rộng.** B chỉ thắng trên các giả định; đội chưa có bằng chứng rằng người dùng sẽ chọn đúng hàng đợi, dùng thường xuyên và không bỏ sót phiếu quan trọng.

A vẫn có thể là lựa chọn tốt nếu ưu tiên thực tế chuyển sang tạo một cải thiện nhỏ, nhanh và ít cam kết hơn. Khi điều kiện quyết định thay đổi, phải đánh giá lại công khai thay vì giữ nguyên kết luận cũ.

### 7.4. Hồ sơ quyết định và quy tắc nghiệm thu hoàn chỉnh

Đầu ra của bước đánh giá là hồ sơ dưới đây. Đây là **quyết định chọn hướng để kiểm chứng**, không phải biên bản nghiệm thu một tính năng đã xây. Những dữ kiện chưa đo được được giữ ở trạng thái chưa xác minh và chặn mức cam kết lớn hơn.

| Trường trong hồ sơ | Nội dung quyết định của tình huống giả lập |
|---|---|
| Phạm vi | Nhân viên hỗ trợ chọn phiếu đầu đợt làm việc; 3.000 lượt mục tiêu mỗi tháng, không dùng toàn bộ 12.000 lượt để tính lợi ích |
| Mốc đối chiếu | Quy trình hiện tại; đo cùng loại công việc và quyền truy cập với phương án thử |
| Phương án được chọn | B, hàng đợi lưu sẵn theo vai trò, để kiểm chứng khả năng chọn đúng và sử dụng lặp lại |
| Căn cứ chọn | Dự báo 64,8 giờ/tháng ở trạng thái ổn định; 26 ngày công gồm đầu tư và sáu tháng bảo trì, dưới giới hạn 30 ngày công |
| Phương án chưa chọn | A dự báo 32 giờ/tháng, dưới mục tiêu; C cần 63 ngày công, vượt giới hạn; giữ nguyên hiện trạng là mốc và cách quay về |
| Điều kiện không được đánh đổi | Không mở rộng quyền xem phiếu; không coi thao tác thất bại là thành công; không che mất công việc thiết yếu |
| Điều chưa xác minh | Quyền trong mọi đường truy cập; khả năng tự chọn đúng hàng đợi; tỷ lệ sử dụng lặp lại; thời gian mất thêm khi thất bại; tải bảo trì thực tế |
| Bước kế tiếp | PM cùng người nghiên cứu tổ chức tác vụ nguyên mẫu trung lập; thiết kế sửa lỗi hiểu nhầm; kỹ thuật rà soát quyền và đường quay về hiện trạng |
| Điều kiện chuyển sang thử trong công việc thật | Xác minh các điều kiện bắt buộc; xử lý lỗi nghiêm trọng quan sát được; ghi mốc đo hiện trạng, mẫu số và ngưỡng lỗi được người phụ trách vận hành chấp thuận trước khi thử |
| Điều kiện xem xét mở rộng | Kết quả đo đủ tin cậy cho quyết định, lợi ích ròng đạt mục tiêu 50 giờ/tháng khi ổn định, không tăng lỗi ưu tiên ngoài ngưỡng đã thống nhất và tổng công sức vẫn trong 30 ngày công |
| Điều kiện dừng hoặc chưa quyết | Dừng mở rộng nếu sai quyền; điều chỉnh hoặc dừng nếu không đạt lợi ích hoặc vượt nguồn lực; dữ liệu chưa đủ thì giữ trạng thái chưa đủ bằng chứng |
| Trách nhiệm và thời điểm xem lại | PM tổng hợp cùng thiết kế, kỹ thuật và vận hành sau mỗi vòng kiểm chứng, trước mọi quyết định tăng phạm vi; chưa đủ hồ sơ đo thì chưa qua cổng triển khai |

Các tiêu chí hành vi sau là phần bàn giao để thiết kế và kiểm thử B. Chúng kiểm tra cách giải pháp vận hành, không thay cho bằng chứng về lợi ích kinh doanh.

| Mã | Given — Điều kiện | When — Hành động hoặc biến cố | Then — Kết quả chấp nhận |
|---|---|---|---|
| AC1 | Nhân viên có quyền với một nhóm phiếu và có hàng đợi phù hợp vai trò | Mở hàng đợi đó | Chỉ thấy phiếu trong quyền; thấy tên, điều kiện lọc và trạng thái áp dụng để biết đang xem nhóm nào |
| AC2 | Có phiếu đủ điều kiện trong hàng đợi | Chọn một phiếu để xử lý | Xem được thông tin ưu tiên trong quyền và tự quyết định; hệ thống không tự đổi mức ưu tiên chỉ vì phiếu thuộc hàng đợi |
| AC3 | Không có phiếu khớp bộ lọc hiện tại | Mở hàng đợi | Thấy trạng thái rỗng và điều kiện lọc; có thể chủ động quay về cách tìm hiện tại nhưng không tự xóa bộ lọc hoặc mở rộng quyền |
| AC4 | Quyền của nhân viên đã bị thu hồi sau lần xem trước | Tải lại danh sách hoặc mở phiếu từ kết quả cũ | Hệ thống kiểm tra lại quyền, không hiển thị dữ liệu đã bị thu hồi và giải thích trạng thái bị chặn mà không lộ nội dung phiếu |
| AC5 | Không tải được hàng đợi | Thử mở hoặc làm mới | Hiển thị lỗi, không báo rỗng hay thành công giả; cho thử lại hoặc quay về cách tìm hiện tại với cùng kiểm soát quyền |

**Ba điểm phân tích thiết kế:**

1. **Giữ quyền quyết định của nhân viên:** B giúp thu hẹp tập phiếu nhưng không tự chọn thay. Cách này tập trung kiểm chứng rủi ro tìm và hiểu hàng đợi, chưa đưa thêm rủi ro quá tin vào gợi ý của C.
2. **Hiển thị điều kiện lọc và phân biệt rỗng với lỗi:** Người dùng biết “không có phiếu phù hợp” khác “chưa tải được dữ liệu”. Nếu gộp hai trạng thái, họ có thể bỏ sót công việc dù thời gian thao tác có vẻ giảm.
3. **Gắn tiêu chí hành vi với cổng quyết định:** Hoàn thành AC1–AC5 mới chứng minh một phần thiết kế hoạt động đúng; đội vẫn cần đo sử dụng lặp lại, lợi ích ròng và công sức thực tế trước khi mở rộng.

**Nhánh ngoại lệ đầu-cuối:** Khi hàng đợi rỗng, nhân viên xem lại điều kiện đang áp dụng rồi chủ động quay về cách tìm cũ. Nếu nguyên nhân là đổi quyền hoặc lỗi tải, hệ thống đi theo AC4 hoặc AC5 thay vì âm thầm nới điều kiện. Người nghiên cứu ghi nhận tác vụ chưa hoàn thành và thời gian phục hồi; PM đưa phần thời gian tăng thêm vào lợi ích ròng. Nếu quyền không được bảo đảm, đội dừng mở rộng dù các lượt thành công khác tiết kiệm nhiều thời gian.

## 8. Phân tích độ nhạy: giả định nào có thể làm quyết định đổi hướng?

Không phải giả định nào cũng đáng kiểm tra với cùng mức công sức. Nên tập trung vào yếu tố vừa chưa chắc vừa có thể làm thay đổi lựa chọn.

Với phương án B, giữ nguyên các giả định khác và chỉ thay tỷ lệ sử dụng:

| Tỷ lệ sử dụng trên lượt áp dụng được | Giờ tiết kiệm/tháng |
|---|---:|
| 50% | 40,5 |
| 65% | 52,65 |
| 80% | 64,8 |

Để đạt 50 giờ/tháng trong mô hình này:

```text
Tỷ lệ sử dụng tối thiểu
= (50 × 60) / (3.000 × 0,90 × 0,90 × 2)
≈ 61,7%
```

Ngưỡng 61,7% chỉ đúng nếu phạm vi áp dụng, tỷ lệ thành công và thời gian tiết kiệm giữ như giả định. Không được dùng nó như ngưỡng chung cho mọi hoàn cảnh.

Nếu tỷ lệ sử dụng chỉ đạt 50% và tỷ lệ thành công đồng thời giảm còn 75%, lợi ích sẽ là:

```text
3.000 × 0,90 × 0,50 × 0,75 × 2 / 60
= 33,75 giờ/tháng
```

Khi đó B không đạt mục tiêu. Kết quả cho thấy cần kiểm tra cả khả năng sử dụng lặp lại lẫn hoàn thành đúng tác vụ, không chỉ đo người dùng có mở màn hình mới hay không.

Có thể lập ba kịch bản thận trọng, cơ sở và thuận lợi, nhưng các giả định trong từng kịch bản phải nhất quán. Không ghép chi phí tốt nhất của phương án này với lợi ích lạc quan nhất của phương án khác rồi gọi đó là so sánh công bằng.

## 9. Chọn phép thử nhỏ nhất để giải quyết rủi ro lớn nhất

Mục tiêu của thử nghiệm không phải thu thập thật nhiều dữ liệu, mà là giảm điều chưa biết có thể làm quyết định sai. Chọn cách kiểm tra phù hợp với câu hỏi:

| Điều chưa biết | Cách kiểm tra phù hợp | Giới hạn cần nhớ |
|---|---|---|
| Người dùng có hiểu cách chọn hàng đợi? | Nguyên mẫu và tác vụ không hướng dẫn | Chưa chứng minh mức sử dụng dài hạn |
| Quyền truy cập có bị mở rộng sai? | Rà soát thiết kế quyền và kiểm tra các trường hợp truy cập | Không dùng điểm hài lòng để thay kiểm tra này |
| Có tiết kiệm thời gian trong ca làm việc thật? | Thử trong phạm vi hẹp, so với mốc đo hiện trạng | Phải xét khác biệt loại phiếu và mức quen việc |
| Người dùng có tiếp tục dùng sau lần đầu? | Quan sát các nhóm người dùng theo thời gian | Lượt mở ban đầu có thể do tò mò hoặc đào tạo |
| Chi phí tích hợp có vượt giới hạn? | Khảo sát kỹ thuật có giới hạn công sức | Chưa phải cam kết xây toàn bộ giải pháp |

Với B, có thể đi theo hai bước:

1. Kiểm tra nguyên mẫu với người dùng mục tiêu để phát hiện hiểu nhầm, lỗi chọn hàng đợi và khả năng quay lại trạng thái đúng.
2. Sau khi xử lý lỗi nghiêm trọng và xác minh điều kiện bắt buộc, thử với một phạm vi kiểm soát được trong công việc thật để đo lợi ích, việc sử dụng lặp lại và tải hỗ trợ.

Trước bước hai, ghi trước tiêu chí tiếp tục, điều chỉnh và dừng. Ví dụ: hướng tới mức tiết kiệm 50 giờ/tháng sau khi ổn định; không tăng lỗi chọn sai ưu tiên vượt mức đội đã thống nhất; dừng mở rộng nếu phát hiện sai quyền truy cập. Ngưỡng lỗi cụ thể cần được xác định theo hiện trạng và mức tổn hại thực tế, không tự lấy một tỷ lệ tùy ý.

Nếu dữ liệu quá ít hoặc biến động quá lớn để kết luận, kết quả là **chưa đủ bằng chứng**, không tự ép thành “đạt” hoặc “không đạt”. Cần quyết định có đáng thu thập tiếp hay không dựa trên chi phí chờ và rủi ro cam kết sai.

## 10. Đo sau triển khai để kiểm tra quyết định, không chỉ báo cáo đầu ra

Đánh giá giải pháp không kết thúc ở buổi duyệt thiết kế. Các giả định cần trở thành kế hoạch đo lường để đội điều chỉnh lộ trình sau khi ra mắt.

Một bộ đo cân bằng thường gồm:

- **Chỉ số kết quả:** Thời gian hoàn thành đúng công việc, chất lượng hoặc lỗi thực tế.
- **Chỉ số dẫn đường:** Tỷ lệ tìm thấy, thử dùng và sử dụng lặp lại trong nhóm đủ điều kiện.
- **Chỉ số bảo vệ:** Sai quyền truy cập, bỏ sót công việc quan trọng, tăng thao tác sửa lỗi hoặc tăng yêu cầu hỗ trợ.
- **Chi phí thực tế:** Công sức bảo trì, vận hành, hỗ trợ và xử lý ngoại lệ so với dự kiến.

Mỗi chỉ số cần có định nghĩa và mẫu số. Ví dụ, “tỷ lệ sử dụng 80%” phải nói rõ là 80% người dùng đủ điều kiện, 80% lượt tìm phiếu phù hợp hay 80% người đã được hướng dẫn. Các cách đo này trả lời những câu hỏi khác nhau.

Để đánh giá hiệu quả, cần so sánh với hiện trạng hoặc một nhóm đối chiếu phù hợp. Một so sánh trước–sau đơn giản có thể bị ảnh hưởng bởi thay đổi lượng phiếu, độ khó, nhân sự hoặc mùa cao điểm. Khi cần kết luận nhân quả chắc hơn, đội phải chọn thiết kế thử nghiệm phù hợp thay vì gán mọi cải thiện sau ra mắt cho tính năng mới.

Không thu thập nội dung nhạy cảm chỉ vì muốn bảng phân tích chi tiết hơn. Ưu tiên dữ liệu tối thiểu cần thiết, quyền truy cập phù hợp và thời gian lưu có lý do.

## 11. Ghi lại quyết định để đội có thể xem xét lại

Một bản ghi ngắn có thể dùng cấu trúc sau:

```text
Quyết định cần đưa ra:
Nhóm người dùng và công việc mục tiêu:
Hiện trạng và kết quả mong muốn:
Các phương án, gồm giữ nguyên hiện trạng:
Điều kiện bắt buộc và trạng thái xác minh:
Giá trị dự kiến, mẫu số và khoảng thời gian:
Bằng chứng về mức độ sử dụng được:
Chi phí đầu tư, vận hành và cơ hội bị từ bỏ:
Giả định có thể đảo ngược lựa chọn:
Phương án chọn và lý do không chọn các phương án còn lại:
Phép thử tiếp theo, phạm vi và giới hạn nguồn lực:
Tiêu chí tiếp tục, điều chỉnh hoặc dừng:
Người chịu trách nhiệm và thời điểm xem lại:
```

Bản ghi phải tách rõ “đã quan sát” với “đang giả định”. Khi kết quả khác dự đoán, đội có thể biết mình sai ở phạm vi tiếp cận, mức sử dụng, khả năng hoàn thành hay chi phí, thay vì tranh luận lại từ đầu về việc ý tưởng có hay hay không.

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao dễ đưa tới quyết định sai? | Cách sửa |
|---|---|---|
| Chấm điểm ý tưởng trước khi thống nhất vấn đề | Mỗi người tối ưu một kết quả khác nhau | Viết nhóm người dùng, công việc và mục tiêu trước |
| Lấy lượt mở tính năng làm giá trị | Mở không có nghĩa là hoàn thành tốt hơn | Đo tác vụ đúng và kết quả công việc |
| Dùng lời khen thay bằng chứng sử dụng được | Ý kiến tích cực có thể không chuyển thành hành vi | Quan sát tác vụ trung lập và sử dụng lặp lại |
| Chỉ ước lượng chi phí xây dựng | Bỏ qua hỗ trợ, bảo trì và chuyển đổi | Dùng cùng khoảng thời gian và chi phí vòng đời |
| Cộng tiền, ngày công, rủi ro tùy ý | Con số tổng không còn nghĩa rõ ràng | Tách đơn vị hoặc công bố cách quy đổi |
| Cho phép tổng điểm bù lỗi nghiêm trọng | Có thể chọn phương án không đủ điều kiện triển khai | Lọc điều kiện bắt buộc trước |
| Coi điểm cao hơn một chút là bằng chứng thắng chắc | Thang điểm và ước lượng đều có sai số | Xem dữ liệu thô, khoảng ước lượng và độ nhạy |
| Bỏ qua hiện trạng | Không biết việc đầu tư có tốt hơn chưa làm không | Giữ mốc hiện trạng và phương án ít thay đổi |
| Không xem lại sau ra mắt | Giả định sai tiếp tục dẫn dắt lộ trình | Đặt người phụ trách, chỉ số và mốc xem lại |

## Bài thực hành

Các bài độc lập, tăng dần từ tính toán đến xử lý ngoại lệ và lập quyết định. Mọi dữ kiện dưới đây là giả lập; không cần lấy kết quả bài trước làm đầu vào cho bài sau.

1. **Tính lợi ích có điều kiện.** Một phương án phục vụ 3.000 lượt mục tiêu/tháng, áp dụng được 90%, được sử dụng trên 60% lượt áp dụng được, thành công trên 90% lượt sử dụng và tiết kiệm 2 phút/lần thành công. Lượt thất bại chưa tính mất thêm thời gian. Tính số giờ tiết kiệm/tháng, khoảng cách so với mục tiêu 50 giờ và nêu một giả định cần kiểm tra.
2. **Kiểm tra biên nguồn lực.** Phương án B cần đầu tư 20 ngày công; bảo trì được ước lượng lại từ 1 lên 2 ngày công/tháng trong sáu tháng vận hành. Giới hạn tổng công sức là 30 ngày công. Tính tổng mới, phần vượt hoặc còn dư, rồi đề xuất hai cách xử lý mà không tự nâng giới hạn.
3. **Thiết kế tác vụ trung lập và tình huống rỗng.** Nhân viên bắt đầu ca và cần tìm yêu cầu doanh nghiệp quá hạn để xử lý trước. Sản phẩm có nhiều hàng đợi; một hàng đợi không có phiếu phù hợp, đồng thời vẫn có cách tìm cũ. Viết lời giao tác vụ không gợi ý điều khiển cần dùng; liệt kê ba quan sát và kết quả chấp nhận khi gặp hàng đợi rỗng. Không coi mở được màn hình là hoàn thành tác vụ.
4. **Chọn kiểm chứng rủi ro.** B dự báo 64,8 giờ/tháng với tỷ lệ sử dụng 80% và thành công 90%, nhưng cả hai tỷ lệ đều chưa đo trong công việc thật. Điều kiện bắt buộc là giữ nguyên quyền truy cập. Lập bảng hai giả định giá trị hoặc sử dụng cần thử, gồm bằng chứng, mẫu số và kết quả khiến đổi quyết định. Thêm một dòng quy tắc xử lý nếu kiểm tra quyền không đạt, bất kể lợi ích dự báo.
5. **Tổng hợp hồ sơ quyết định.** A dự báo 32 giờ/tháng và cần 11 ngày công; B là 64,8 giờ và 26 ngày công; C là 85,5 giờ và 63 ngày công. Mục tiêu là ít nhất 50 giờ/tháng khi ổn định, giới hạn 30 ngày công cho đầu tư và sáu tháng bảo trì; đây mới là ước lượng, quyền và mức sử dụng còn chưa xác minh. Viết quyết định tối đa sáu câu: chọn hướng nào để làm gì, vì sao chưa chọn hai hướng khác, cần bằng chứng nào và khi nào được xem xét mở rộng hoặc dừng.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. `3.000 × 0,90 × 0,60 × 0,90 × 2 / 60 = 48,6 giờ/tháng`, thấp hơn mục tiêu 1,4 giờ/tháng. Đây là dự báo có điều kiện, chưa đạt 50 giờ. Cần kiểm tra thời gian phục hồi khi thất bại: nếu có chi phí này thì lợi ích ròng còn thấp hơn, không thể lấy số 48,6 làm kết quả đã đo.
2. `20 + 6 × 2 = 32 ngày công`, vượt giới hạn 2 ngày công. Có thể giảm phạm vi để hạ đầu tư hoặc thay thiết kế để giảm công sức bảo trì rồi ước lượng lại có căn cứ; nếu không thể, hoãn hoặc dừng B trong phạm vi quyết định hiện tại. Không tự đổi sáu tháng thành ít tháng hơn chỉ để làm bảng đạt giới hạn, vì như vậy các phương án không còn cùng điều kiện.
3. Lời giao có thể là: “Bạn vừa bắt đầu ca trực và cần tìm yêu cầu của khách hàng doanh nghiệp đang quá hạn để xử lý trước. Hãy xác định phiếu phù hợp và giải thích lựa chọn.” Quan sát việc tự tìm đường đi, tính đúng của phiếu được chọn và thời gian hoặc trợ giúp để phục hồi. Với hàng đợi rỗng, kết quả chấp nhận là người dùng nhận ra không có phiếu khớp điều kiện, xem được bộ lọc và chủ động quay về cách tìm cũ trong cùng quyền; nếu vẫn chưa tìm được phiếu đúng thì ghi tác vụ chưa hoàn thành. Cách này đánh giá mục tiêu thật, không thưởng cho việc tìm đúng nút do người nghiên cứu chỉ sẵn.
4. Một bảng hợp lý là:

   | Giả định | Bằng chứng và mẫu số | Kết quả khiến đổi quyết định |
   |---|---|---|
   | B được dùng lặp lại đủ nhiều | Đo lượt thực sự dùng B trên lượt công việc áp dụng được trong giai đoạn làm việc thật, tách lượt thử ban đầu | Nếu chỉ đạt 50% với các giả định khác giữ nguyên, lợi ích còn 40,5 giờ/tháng; cần sửa cách tiếp cận hoặc xem lại B |
   | Người dùng hoàn thành đúng | Quan sát phiếu được chọn đúng trên mọi lượt thực sự dùng B; ghi riêng thất bại, trợ giúp và thời gian quay lại | Nếu chỉ thành công 60% với tỷ lệ sử dụng 80%, lợi ích cũng còn 43,2 giờ/tháng; cần sửa hiểu nhầm và đo lại |

   Nếu sai quyền, dừng mở rộng và sửa hoặc loại thiết kế trước khi tiếp tục thử trong môi trường có dữ liệu thật. Không lấy lợi ích trung bình để bù điều kiện bắt buộc; tỷ lệ từ mẫu ít vẫn cần được xem cùng độ chưa chắc chắn, không mặc định là kết luận toàn bộ khách hàng.
5. “Chọn B để kiểm chứng, chưa phê duyệt triển khai rộng. B dự báo vượt mục tiêu 50 giờ/tháng và cần 26 ngày công, trong giới hạn 30 ngày công. A chưa đạt mục tiêu lợi ích còn C vượt nguồn lực. Đội phải xác minh quyền, kiểm tra tác vụ không hướng dẫn và đo việc sử dụng lặp lại cùng thời gian phục hồi. Chỉ xem xét mở rộng khi có bằng chứng đủ tin cậy về lợi ích ròng, chất lượng tác vụ và tổng công sức trong giới hạn. Nếu sai quyền thì dừng mở rộng; nếu dữ liệu ít hoặc biến động lớn thì giữ trạng thái chưa đủ bằng chứng.” Đoạn này tách rõ quyết định học thêm khỏi quyết định đầu tư và nêu cả kết quả chưa thể kết luận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao người dùng nói “tôi sẽ dùng” chưa chứng minh giải pháp có giá trị trong vận hành?
2. Khi nào không nên nhân thêm tỷ lệ thành công vào số phút tiết kiệm bình quân?
3. Điều kiện bắt buộc khác tiêu chí có trọng số như thế nào? Điều gì xảy ra nếu điều kiện bắt buộc chưa được xác minh?
4. Vì sao 20 ngày công không nhất thiết bằng 20 ngày theo lịch?
5. Thứ hạng hai phương án đảo khi đổi nhẹ trọng số nói lên điều gì, và đội nên làm gì tiếp?
6. Tại sao phải phân biệt hàng đợi rỗng với lỗi tải và ghi cả thời gian phục hồi?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đó là ý định được phát biểu, chưa phải hành vi hoàn thành công việc và dùng lặp lại. Cần quan sát người dùng tự làm tác vụ, đo kết quả và theo dõi trong bối cảnh thật vì áp lực, quyền và thói quen có thể khác buổi phỏng vấn.
2. Khi số phút đã được đo bình quân trên tất cả lượt công việc, gồm cả thất bại và không sử dụng. Nhân lại các tỷ lệ tương ứng sẽ trừ tác động hai lần; phải đọc định nghĩa mẫu số trước khi tính.
3. Điều kiện bắt buộc là cổng đạt hoặc chưa đạt cho mức cam kết; điểm lợi ích không bù được vi phạm. Chưa xác minh nghĩa là chưa đủ điều kiện triển khai, dù vẫn có thể nghiên cứu thêm trong phạm vi an toàn phù hợp.
4. Ngày công là tổng công sức; lịch còn phụ thuộc số người, công việc có thể làm song song, thời gian chờ và phụ thuộc. Muốn dự báo ngày ra mắt cần mô hình tiến độ chứ không chỉ chia cơ học công sức cho số người.
5. Quyết định nhạy với quy ước ưu tiên hoặc giả định chưa chắc, nên chênh lệch điểm chưa đủ chắc chắn. Đội cần xem dữ liệu thô, xác nhận lại ưu tiên và kiểm chứng yếu tố có thể đảo lựa chọn thay vì thêm chữ số cho điểm tổng.
6. Rỗng nghĩa là không có kết quả khớp điều kiện; lỗi tải nghĩa là chưa biết có kết quả hay không. Gộp chúng có thể khiến người dùng tưởng không còn việc; bỏ thời gian phục hồi làm lợi ích dự báo cao hơn lợi ích ròng thực tế.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ quyết định đang chọn hướng thử, thử phạm vi hẹp hay triển khai rộng.
- [ ] Mọi phương án dùng cùng nhóm người dùng, công việc, hiện trạng và thời hạn so sánh; có lựa chọn không xây mới.
- [ ] Mỗi tỷ lệ trong mô hình lợi ích có mẫu số và nguồn bằng chứng hoặc nhãn giả định, không tính trùng suy giảm.
- [ ] Tách năng lực thao tác được giải phóng khỏi tiền tiết kiệm hay doanh thu chưa được chứng minh.
- [ ] Tính cả thời gian thất bại, trợ giúp và phục hồi vào lợi ích ròng hoặc ghi rõ giới hạn chưa đo.
- [ ] Tác vụ kiểm thử không gợi ý điều khiển; ghi hoàn thành đúng, lỗi và trợ giúp, không chỉ lượt mở.
- [ ] Kiểm tra riêng trạng thái rỗng, lỗi tải và thay đổi quyền; không dùng tổng điểm để bù vi phạm quyền.
- [ ] Chi phí bao phủ đầu tư, vận hành, hỗ trợ, bảo trì và kết thúc; các đơn vị không bị cộng tùy ý.
- [ ] Phân biệt ngày công với lịch và ghi lựa chọn khác phải trì hoãn do dùng cùng nguồn lực.
- [ ] Phân tích ít nhất một giả định có thể đảo quyết định; nêu phép thử và giới hạn suy luận từ mẫu.
- [ ] Hồ sơ ghi tiêu chí tiếp tục, điều chỉnh, dừng hoặc chưa đủ bằng chứng cùng người chịu trách nhiệm xem lại.
- [ ] Kế hoạch đo có mốc đối chiếu, chỉ số kết quả, chỉ số bảo vệ và chỉ thu thập dữ liệu cần thiết.

## Kết luận

Giải pháp đáng theo đuổi không chỉ có lợi ích lớn trên giấy. Nó phải tạo ra kết quả có ý nghĩa cho đúng người, cho phép họ nhận được kết quả đó trong công việc thực tế, và nằm trong mức chi phí cùng rủi ro tổ chức có thể chấp nhận.

Hãy dùng bảng đánh giá để làm rõ giả định và bất đồng, không dùng nó để hợp thức hóa một lựa chọn đã có sẵn. Khi bằng chứng chưa đủ, kết quả tốt nhất của việc đánh giá thường là một phép thử nhỏ, có tiêu chí rõ ràng, giúp đội biết nên đầu tư tiếp vào đâu.

## Tài liệu tham khảo

1. [ISO — ISO 9241-11:2018, Usability: Definitions and concepts](https://www.iso.org/)
   Tra cứu tiêu chuẩn theo mã tại cổng ISO để đối chiếu khái niệm mức độ sử dụng được theo hiệu quả hoàn thành, hiệu suất và sự hài lòng trong bối cảnh sử dụng xác định; không thay bằng cảm nhận giao diện đẹp.
2. [W3C — Web Content Accessibility Guidelines 2.2](https://www.w3.org/TR/WCAG22/)
   Tra cứu các tiêu chí về bàn phím, thông tin trạng thái, nhãn và lỗi để xây tiêu chí kiểm tra khả năng tiếp cận; đây là một phần chất lượng sử dụng, không thay toàn bộ đánh giá tác vụ.
3. [HM Treasury — The Green Book](https://www.gov.uk/government/organisations/hm-treasury)
   Tìm tài liệu The Green Book tại cổng chính thức để tra cứu cách thẩm định phương án, chi phí và lợi ích theo thời gian, rủi ro và độ nhạy; áp dụng tư duy đánh giá phù hợp với quyết định sản phẩm, không xem các con số giả lập của bài là định mức từ tài liệu.
