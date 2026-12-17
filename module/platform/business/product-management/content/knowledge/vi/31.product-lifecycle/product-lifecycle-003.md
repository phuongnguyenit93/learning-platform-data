# Nhận diện sản phẩm hoặc tính năng có giá trị thấp và chi phí duy trì cao

> **Trọng tâm bài học:** Nhận diện hạng mục có giá trị thấp và gánh nặng duy trì cao bằng bằng chứng về kết quả khách hàng, phân khúc và chi phí tương lai. **Nguyên tắc cốt lõi:** Mức sử dụng thấp chỉ mở đầu việc điều tra; chỉ khuyến nghị thay đổi khi đã tách chi phí có thể tránh được, kiểm tra nhóm phụ thuộc và nêu rõ điều kiện khiến quyết định thay đổi.

## Mục tiêu học tập

- Phân biệt giá trị thấp với mức sử dụng thấp, doanh thu thấp hoặc độ nổi bật thấp.
- Nhận diện chi phí duy trì trực tiếp, chi phí ẩn và phần chi phí thực sự có thể tránh được.
- Chọn đơn vị phân tích, phân khúc và khoảng thời gian phù hợp để không kết luận từ số bình quân sai lệch.
- Kết hợp dữ liệu hành vi, kết quả khách hàng, chi phí và bằng chứng định tính thành hồ sơ đánh giá.
- Đề xuất giữ, cải thiện, đơn giản hóa, hợp nhất hoặc nghiên cứu ngừng cung cấp, kèm điều kiện cần xác minh.

Một sản phẩm có thể vẫn hoạt động, vẫn có người dùng và vẫn xuất hiện trong tài liệu bán hàng, nhưng không còn tạo đủ giá trị so với nguồn lực cần để duy trì. Nếu không nhìn thấy điều này, đội sản phẩm sẽ dành phần lớn thời gian để giữ một danh mục cũ vận hành, trong khi những vấn đề quan trọng hơn của khách hàng chưa được giải quyết.

Trong quản lý vòng đời sản phẩm, nhận diện các hạng mục này là công việc định kỳ. Mục tiêu là tìm nơi cần điều tra, đơn giản hóa, cải thiện hoặc thay thế. Một tín hiệu bất lợi chưa phải quyết định ngừng cung cấp. Quyết định cuối cùng còn phụ thuộc vào khách hàng bị ảnh hưởng, nghĩa vụ đã cam kết, phương án thay thế và chi phí chuyển đổi.

Bài học này tập trung vào cách đánh giá giá trị và gánh nặng duy trì của sản phẩm hoặc tính năng, kiểm chứng giả thuyết về giá trị thấp, rồi đưa ra một khuyến nghị có căn cứ để điều chỉnh ưu tiên và lộ trình.

## 1. Hiểu đúng “giá trị thấp” và “chi phí duy trì cao”

### 1.1. Giá trị phải gắn với một vấn đề và một nhóm khách hàng

Một tính năng có giá trị khi giúp người dùng đạt được kết quả có ý nghĩa: hoàn thành công việc nhanh hơn, giảm sai sót, phối hợp tốt hơn, đáp ứng một yêu cầu bắt buộc hoặc giảm rủi ro. Giá trị với doanh nghiệp có thể đến từ doanh thu, khả năng giữ chân khách hàng, hiệu quả vận hành, định vị cạnh tranh hoặc một năng lực chiến lược có mục tiêu rõ ràng.

Ví dụ, nút khôi phục tài khoản có thể rất ít được dùng nhưng cực kỳ quan trọng ở thời điểm người dùng mất quyền truy cập. Một chức năng xuất báo cáo chỉ được dùng vào cuối quý vẫn có thể là lý do khách hàng tiếp tục trả phí. Vì vậy, không thể suy từ “ít lượt bấm” thành “ít giá trị”.

Một giả thuyết về giá trị thấp nên nêu rõ phạm vi:

> Với nhóm doanh nghiệp nhỏ đã hoàn tất thiết lập, báo cáo kiểu cũ ít giúp họ ra quyết định hơn báo cáo mới, trong khi việc duy trì hai hệ thống gây chi phí hỗ trợ và kiểm thử đáng kể.

Giả thuyết này có thể kiểm chứng. Nhận xét “báo cáo cũ không còn cần thiết” thì chưa đủ cụ thể.

### 1.2. Chi phí duy trì là chi phí để tiếp tục cung cấp, không chỉ tiền máy chủ

Chi phí có thể phát sinh ngay cả khi đội không xây thêm tính năng nào:

| Nhóm chi phí | Biểu hiện cần kiểm tra | Dữ liệu nên tìm |
|---|---|---|
| Kỹ thuật | Sửa lỗi, cập nhật thư viện, giữ tương thích, xử lý sự cố | Công việc thực tế, thời gian theo hạng mục, nhật ký sự cố |
| Chất lượng | Thêm nhánh kiểm thử, nhiều cấu hình phải hỗ trợ | Ma trận kiểm thử, lỗi tái diễn, thời gian xác nhận phát hành |
| Vận hành | Hạ tầng, tác vụ định kỳ, giấy phép, tích hợp bên ngoài | Hóa đơn, mức sử dụng tài nguyên, điều khoản hợp đồng |
| Hỗ trợ và thành công khách hàng | Hướng dẫn riêng, xử lý thủ công, đào tạo lại | Phiếu hỗ trợ, thời gian xử lý, nguyên nhân liên hệ |
| Trải nghiệm | Menu rối, hai cách làm gần giống, thiết lập khó hiểu | Nghiên cứu người dùng, lỗi thao tác, tỷ lệ hoàn thành |
| Phụ thuộc | Mỗi thay đổi ở nơi khác đều phải sửa thêm hạng mục này | Sơ đồ phụ thuộc, lịch sử thay đổi, đánh giá của kỹ thuật |
| Rủi ro | Công nghệ hết hỗ trợ, xử lý dữ liệu nhạy cảm, thiếu người vận hành | Đánh giá bảo mật, tuân thủ, quyền sở hữu và quy trình ứng cứu |

Rủi ro an toàn, pháp lý, bảo mật hoặc khả năng tiếp cận cần được xem xét riêng với người có chuyên môn. Không được tự loại bỏ chức năng bảo vệ người dùng chỉ vì nó làm tăng chi phí.

### 1.3. “Cao” và “thấp” luôn cần một mốc so sánh

Không có ngưỡng phổ quát như “dưới 5% người dùng thì bỏ” hoặc “trên 10 triệu đồng mỗi tháng thì đắt”. Hãy so sánh với:

- Mức độ quan trọng của vấn đề mà sản phẩm giải quyết.
- Giá trị cho đúng phân khúc mục tiêu và mức độ phụ thuộc của họ.
- Phương án khác có thể tạo cùng kết quả.
- Xu hướng giá trị và chi phí qua thời gian.
- Nguồn lực của doanh nghiệp và những cơ hội đang bị trì hoãn.

Một sản phẩm mới có thể đang tốn chi phí học hỏi có chủ đích. Một sản phẩm trưởng thành có thể ít tăng trưởng nhưng tạo dòng tiền tốt. Hai trường hợp cần kỳ vọng và cách đánh giá khác nhau.

## 2. Chọn đúng đơn vị phân tích trước khi nhìn số liệu

### 2.1. Không gộp cả sản phẩm khi vấn đề nằm ở một phần nhỏ

Có thể đánh giá ở nhiều cấp:

- Toàn bộ sản phẩm hoặc một dòng sản phẩm.
- Một gói dịch vụ, phân khúc hoặc thị trường.
- Một tính năng hoặc một cách thực hiện cùng một công việc.
- Một phiên bản cũ, tích hợp riêng hoặc cấu hình đặc thù.

Nếu sản phẩm cốt lõi còn giá trị nhưng một tích hợp cũ gây hầu hết chi phí, đánh giá ở cấp sản phẩm sẽ làm mất cơ hội xử lý chính xác. Ngược lại, đánh giá từng nút riêng lẻ có thể bỏ qua giá trị của cả quy trình.

Hãy ghi rõ ranh giới: “bộ xuất báo cáo định dạng cũ”, thay vì “báo cáo”; “ứng dụng cho phân khúc đại lý nhỏ”, thay vì “toàn bộ khách hàng”.

### 2.2. Xác định người nào thực sự có cơ hội sử dụng

Với sản phẩm doanh nghiệp, đơn vị phù hợp có thể là tổ chức hoặc tài khoản trả phí, không phải mọi người dùng trong tổ chức. Với một công việc theo quý, nhóm có nhu cầu trong quý là mẫu số có ý nghĩa hơn tất cả tài khoản đăng ký.

Một tỷ lệ sử dụng cơ bản:

```text
Tỷ lệ sử dụng trong kỳ
= Số đơn vị đủ điều kiện đã thực sự sử dụng trong kỳ
  / Tổng số đơn vị đủ điều kiện trong cùng kỳ
```

“Đủ điều kiện” cần được định nghĩa trước: có quyền truy cập, đã hoàn tất điều kiện đầu vào và thuộc nhóm có công việc liên quan. Nếu quyền truy cập hoặc việc giới thiệu tính năng đang hỏng, mức sử dụng thấp chưa phản ánh nhu cầu thấp.

Đo thêm độ bao phủ: bao nhiêu người dùng mục tiêu đã được tiếp cận tính năng? Không chỉ báo cáo tỷ lệ trong nhóm thuận lợi nhất rồi che mất phần khách hàng không tìm thấy nó.

### 2.3. Dùng khoảng thời gian khớp với nhịp công việc

Một tuần đủ để xem xét tác vụ hằng ngày nhưng thường không đủ cho đối soát cuối tháng, quyết toán theo quý hoặc gia hạn hợp đồng hằng năm. Khoảng quan sát nên bao phủ đủ chu kỳ nhu cầu và ghi nhận các biến động liên quan như thay đổi giá, lỗi kéo dài hoặc chiến dịch thu hút người dùng.

Không lấy chi phí của một tháng có sự cố bất thường so với giá trị trung bình cả năm mà không giải thích. Có thể trình bày cả mức thông thường và tháng có sự cố để thấy hai mặt của gánh nặng vận hành.

## 3. Đọc các tín hiệu giá trị theo nhiều lớp

### 3.1. Hành vi: người dùng có thực sự làm được việc?

Hãy tách các bước thay vì chỉ đếm lượt mở:

```mermaid
flowchart TD
    A["Có nhu cầu phù hợp"] --> B["Được tiếp cận"]
    B --> C["Bắt đầu sử dụng"]
    C -->|Hoàn thành| D["Hoàn thành thành công"]
    C -->|Bỏ dở| G["Kiểm tra lỗi và nhu cầu hỗ trợ"]
    G --> H["Sửa điểm nghẽn rồi đo lại"]
    H --> C
    D --> E["Dùng kết quả vào công việc"]
    E --> F["Quay lại khi nhu cầu tái diễn"]
```

Sơ đồ giúp xác định chỗ cần điều tra, không khẳng định mọi nhu cầu đều tái diễn. Nhánh bỏ dở cần được kiểm tra trước khi gán việc không hoàn thành cho giá trị thấp; với tác vụ chỉ dùng khi có sự cố, đánh giá khả năng đáp ứng khi cần thay vì buộc người dùng quay lại thường xuyên.

Những tín hiệu đáng điều tra gồm:

- Ít đơn vị đủ điều kiện bắt đầu sử dụng, dù đã được tiếp cận đúng cách.
- Nhiều người bắt đầu nhưng không hoàn thành hoặc phải nhờ hỗ trợ.
- Kết quả được tạo ra tự động nhưng không được sử dụng trong công việc.
- Người dùng chuyển sang một cách làm khác và không quay lại.
- Tính năng chủ yếu được dùng trong bản trình diễn hoặc kiểm thử nội bộ.

Mỗi tín hiệu cần một cách giải thích cạnh tranh. Ví dụ, không mở email báo cáo có thể là do báo cáo không hữu ích, email bị chặn hoặc người nhận chỉ đọc bản chuyển tiếp. Thiếu sự kiện không đồng nghĩa với thiếu hành vi.

### 3.2. Kết quả: tính năng tạo thay đổi gì?

Tùy vấn đề, có thể theo dõi:

- Thời gian hoàn thành một công việc cụ thể.
- Tỷ lệ làm đúng ngay lần đầu hoặc số lỗi cần sửa.
- Số bước thủ công được thay thế.
- Khả năng hoàn thành quy trình bắt buộc.
- Tỷ lệ giải quyết được vấn đề mà người dùng mong đợi.

Các lượt tương tác chỉ là dấu vết. Nếu báo cáo được mở nhiều vì khó hiểu và phải kiểm tra lại, số lượt mở tăng có thể đi cùng giá trị giảm.

Một câu hỏi phỏng vấn hữu ích là: “Lần gần nhất anh/chị dùng kết quả này để làm gì, và điều gì xảy ra sau đó?” Câu trả lời gắn với một tình huống đã xảy ra có ích hơn câu hỏi giả định “Nếu bỏ thì anh/chị có buồn không?”.

### 3.3. Tác động kinh doanh: có đóng góp riêng hay chỉ đi cùng khách hàng tốt?

Có thể xem xét quan hệ với tỷ lệ chuyển đổi, gia hạn, mở rộng hợp đồng, mức sẵn sàng trả tiền hoặc chi phí phục vụ. Tuy nhiên, người dùng tính năng thường có thể là nhóm vốn đã gắn bó hơn. Không thể kết luận tính năng gây ra việc giữ chân chỉ vì nhóm sử dụng có tỷ lệ gia hạn cao hơn.

Để tăng độ tin cậy:

1. So sánh các nhóm tương đồng về quy mô, thời gian sử dụng và mức độ hoạt động trước đó.
2. Xem thời điểm sử dụng có đi trước thay đổi kết quả hay không.
3. Kiểm tra những lần có phương án thay thế hoặc thay đổi phạm vi cung cấp, nếu dữ liệu và quyền hạn cho phép.
4. Khi phù hợp và an toàn, thiết kế thử nghiệm có nhóm so sánh, chỉ số bảo vệ và phương án khôi phục.
5. Ghi rõ phần nào là tương quan, phần nào có bằng chứng nhân quả và phần nào chỉ là giả định.

Không tự tắt tính năng của khách hàng đang phụ thuộc để “đo xem họ có phản ứng không”. Nghiên cứu cần tôn trọng cam kết dịch vụ, quyền riêng tư và các bước phê duyệt liên quan.

### 3.4. Giá trị ít xuất hiện nhưng có hậu quả lớn

Trước khi gắn nhãn giá trị thấp, kiểm tra các vai trò sau:

- Khôi phục dữ liệu hoặc quyền truy cập khi có sự cố.
- Khả năng tiếp cận cho nhóm có nhu cầu đặc thù.
- Xuất dữ liệu và chuyển đổi nhà cung cấp theo quyền hoặc cam kết liên quan.
- Kiểm toán, tuân thủ, hợp đồng hoặc yêu cầu của một quy trình bắt buộc.
- Nền tảng cho tính năng khác mà người dùng không nhìn thấy trực tiếp.

Trong các trường hợp này, thước đo có thể là mức sẵn sàng, khả năng hoàn thành khi cần và mức rủi ro được kiểm soát. Tần suất sử dụng không phải tiêu chí chính.

## 4. Tính chi phí mà không tạo ảo giác tiết kiệm

### 4.1. Lập sổ chi phí có phạm vi và căn cứ

Một cách tổng hợp đơn giản:

```text
Chi phí duy trì quy đổi trong kỳ
= Công kỹ thuật + Công hỗ trợ, vận hành
  + Hạ tầng tăng thêm + Phí nhà cung cấp
  + Các khoản duy trì liên quan khác đã xác định
```

Mỗi dòng nên có đơn vị, khoảng thời gian, cách phân bổ, nguồn ước tính và mức chắc chắn. Giờ công nhân đơn giá nội bộ là giá trị quy đổi để so sánh nguồn lực, không tự động là khoản tiền sẽ biến mất khỏi ngân sách.

Nếu một kỹ sư đã tính 10 giờ xử lý sự cố trong bảng giờ, không cộng lại chính 10 giờ đó từ nhật ký sự cố. Nếu một hệ thống phục vụ nhiều tính năng, không gán toàn bộ hóa đơn cho từng tính năng rồi cộng chúng thành tổng danh mục.

### 4.2. Tách bốn loại chi phí khi ra quyết định

| Loại | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Chi phí đã phát sinh | Khoản đã chi trong quá khứ và không thu hồi được | Giúp hiểu lịch sử, không phải lý do tiếp tục đầu tư |
| Chi phí tiền mặt có thể tránh được | Khoản chi tương lai thực sự giảm khi thay đổi phương án | Dùng để tính tác động ngân sách |
| Năng lực có thể giải phóng | Thời gian có thể chuyển sang công việc khác | Gắn với người, số giờ và mục đích sử dụng tiếp theo |
| Chi phí không tránh được trong kỳ | Phí cố định, cam kết chưa hết hạn hoặc nguồn lực dùng chung vẫn cần | Không ghi nhận là tiết kiệm ngay |

Câu hỏi đối chứng là: “Nếu xử lý hạng mục này theo phương án đề xuất, dòng chi phí nào thay đổi, từ lúc nào và ai xác nhận?”

### 4.3. Không quên chi phí cơ hội và chi phí chuyển đổi

Chi phí cơ hội là giá trị của công việc khác bị trì hoãn vì phải duy trì hạng mục hiện tại. Có thể mô tả bằng năng lực: “Hai ngày kỹ thuật mỗi tuần chưa thể dành cho việc giảm lỗi thanh toán”. Không nên tự cộng một con số doanh thu cơ hội vào mọi chi phí nếu chưa có cơ sở.

Chi phí thay đổi có thể gồm di chuyển dữ liệu, xây phương án thay thế, đào tạo, hỗ trợ khách hàng, chấm dứt hợp đồng, duy trì song song và xử lý lỗi phát sinh. Một tính năng đắt để giữ vẫn có thể cần thời gian chuyển tiếp dài để giảm an toàn.

### 4.4. So sánh các phương án tương lai trên cùng kỳ

Nếu lượng hóa được, dùng một khung so sánh nhất quán:

```text
Lợi ích ròng tăng thêm của phương án thay đổi so với giữ nguyên
= Chi phí tương lai tránh được
  + Đóng góp tăng thêm đã có căn cứ
  - Đóng góp bị mất
  - Chi phí chuyển đổi
  - Chi phí phát sinh mới
```

“Đóng góp” ở đây là doanh thu liên quan trừ các chi phí biến đổi tương ứng, không phải toàn bộ doanh thu của mọi khách hàng từng dùng tính năng. Chỉ đưa vào phần thực sự thay đổi giữa hai phương án và tránh tính trùng với dòng chi phí đã liệt kê.

Nếu phân tích tiền mặt, chỉ dùng các khoản thu chi tiền mặt có thể thay đổi. Nếu phân tích nguồn lực quy đổi, trình bày riêng phần năng lực được giải phóng. Nếu chưa thể lượng hóa giá trị quan trọng, giữ nó như một tiêu chí riêng với bằng chứng và điều kiện, thay vì ép thành một số tiền thiếu căn cứ.

## 5. Quy trình nhận diện và kiểm chứng

### Bước 1: Lập danh sách ứng viên từ tín hiệu, không từ định kiến

Nguồn tín hiệu có thể là số giờ sửa lỗi tăng, sự cố lặp lại, phản ánh của hỗ trợ, mức sử dụng giảm qua nhiều chu kỳ hoặc hai tính năng giải quyết cùng một nhu cầu. Chọn một số ứng viên để điều tra sâu, chưa gắn nhãn “sẽ bỏ”.

Tránh bắt đầu bằng “tính năng do đội cũ xây” hoặc “không nằm trong thiết kế mới”. Tuổi đời và nguồn gốc không quyết định giá trị.

### Bước 2: Kiểm tra dữ liệu và phạm vi

Xác nhận sự kiện sử dụng có ghi nhận đúng không, tác vụ nền có được tính không, tài khoản nội bộ có bị lẫn không và đơn vị phân tích có nhất quán không. Phân tách theo phân khúc, gói dịch vụ, thời gian gia nhập và quy trình quan trọng.

Kết quả của bước này là một định nghĩa đo lường dùng chung. Nếu dữ liệu không đủ, ghi là “chưa biết”, không điền bằng 0.

### Bước 3: Kết hợp ba nguồn bằng chứng

- **Dữ liệu hành vi và kết quả:** Ai dùng, dùng khi nào, có hoàn thành và tạo kết quả không?
- **Người dùng và tuyến đầu:** Họ giải quyết việc gì, đang dùng cách thay thế nào, điều gì sẽ bị gián đoạn?
- **Đội vận hành sản phẩm:** Hạng mục nào gây công việc duy trì, có thể tách được không, phần chi phí nào thực sự giảm?

Nên chủ động tìm cả trường hợp ủng hộ lẫn phản bác giả thuyết giá trị thấp. Chỉ hỏi những người đã bỏ dùng sẽ làm bức tranh lệch về một phía.

### Bước 4: Kiểm tra phụ thuộc và các điều kiện không thể bỏ qua

Xem xét khách hàng quan trọng, điều khoản cung cấp, quy trình bắt buộc, tích hợp, dữ liệu lưu trữ, khả năng tiếp cận và phương án thay thế. Xác định ai có thẩm quyền xác nhận từng điều kiện.

Một điều kiện quan trọng chưa được giải quyết có thể chặn quyết định ngừng cung cấp. Nó không chặn việc tìm cách giảm chi phí hoặc nghiên cứu phương án thay thế.

### Bước 5: Đặt ứng viên vào ma trận giá trị và gánh nặng

| | Gánh nặng duy trì thấp | Gánh nặng duy trì cao |
|---|---|---|
| Giá trị cao, bằng chứng đủ | Giữ ổn định; theo dõi sức khỏe | Ưu tiên giảm chi phí, nâng độ tin cậy hoặc thay kiến trúc |
| Giá trị thấp, bằng chứng đủ | Cân nhắc đơn giản hóa nếu gây rối; không cần xử lý gấp chỉ vì ít dùng | Ứng viên ưu tiên để hợp nhất, thu hẹp hoặc nghiên cứu ngừng cung cấp |

Các hạng mục **chưa rõ giá trị** cần được đặt riêng vào nhóm cần học thêm. Không ép chúng vào ô giá trị thấp chỉ để hoàn thành bảng.

Ma trận hỗ trợ thảo luận, không thay thế quyết định. Tính năng có giá trị cao với một nhóm nhỏ vẫn có thể nằm ở hàng giá trị cao trong phạm vi phân khúc đó.

### Bước 6: Viết khuyến nghị có mức chắc chắn và điều kiện đổi ý

Một khuyến nghị tốt có cấu trúc:

> Dữ liệu hiện tại cho thấy hạng mục X là ứng viên cần xử lý vì A và B. Cần xác minh C trước khi quyết định. Phương án ưu tiên để nghiên cứu là Y. Nếu phát hiện D, chuyển sang phương án Z. Đánh giá lại sau khi có E.

Gắn việc xác minh với người phụ trách, đầu ra và mốc đánh giá. “Tiếp tục theo dõi” mà không nói theo dõi điều gì thường khiến danh mục không thay đổi.

## 6. Sản phẩm mẫu: hồ sơ đánh giá bộ báo cáo định dạng cũ

Toàn bộ số liệu dưới đây là giả định phục vụ học tập, không phải dữ liệu của một doanh nghiệp thực tế.

### 6.1. Bối cảnh và dấu hiệu ban đầu

Một sản phẩm quản lý công việc cho doanh nghiệp đang cung cấp cả bộ báo cáo định dạng cũ và bộ báo cáo mới. Đội sản phẩm muốn biết có nên tiếp tục duy trì cả hai hay không.

Phạm vi phân tích là **bộ báo cáo định dạng cũ**, không phải toàn bộ chức năng báo cáo. Trong tháng quan sát mới nhất:

| Dữ kiện | Giá trị và giới hạn |
|---|---|
| Tổ chức trả phí có hoạt động trên sản phẩm | 1.000 tổ chức |
| Tổ chức thuộc phạm vi nghiệp vụ và có quyền sử dụng báo cáo cũ | 800 tổ chức, là tập con của 1.000 |
| Tổ chức sử dụng báo cáo cũ ít nhất một lần | 42 tổ chức, đều thuộc nhóm 800 |
| Tổ chức tạo thành công ít nhất một báo cáo cũ | 34 tổ chức, đều thuộc nhóm 42 |
| Tổ chức có cam kết hợp đồng liên quan định dạng cũ | 4 tổ chức trong nhóm 42 |
| Bằng chứng định tính ban đầu | Phỏng vấn 12 trong 42 tổ chức, gồm cả 4 tổ chức có cam kết; 5 tổ chức mô tả báo cáo cũ là bước bắt buộc trong quy trình hiện tại |

Trong 12 cuộc phỏng vấn, số 5 chỉ mô tả mẫu đã gặp. Mẫu được chọn có chủ đích để hiểu các trường hợp quan trọng, không đại diện ngẫu nhiên cho 42 hoặc 800 tổ chức.

Các phép tính:

```text
Tỷ lệ sử dụng trong nhóm đủ điều kiện = 42 / 800 = 5,25%

Tỷ lệ tổ chức có ít nhất một lần tạo thành công
trong nhóm đã sử dụng = 34 / 42 ≈ 80,95%

Tỷ lệ sử dụng trên toàn bộ tổ chức hoạt động
= 42 / 1.000 = 4,2%
```

Ba chỉ số trả lời ba câu hỏi khác nhau. Chỉ số 80,95% không phải tỷ lệ thành công của từng lần tạo báo cáo; muốn biết chỉ số đó cần đếm số lần thử và số lần thành công. Cũng chưa thể kết luận các tổ chức không dùng báo cáo cũ không có nhu cầu, vì cần kiểm tra chu kỳ công việc và phương án họ đang dùng.

### 6.2. Sổ chi phí ban đầu

Đội kỹ thuật và hỗ trợ tổng hợp mức trung bình tháng từ ba tháng gần nhất. Các giờ công trong bảng đã bao gồm xử lý sự cố, không được cộng lại từ nguồn khác.

| Khoản mục | Cách tính | Chi phí quy đổi mỗi tháng |
|---|---|---:|
| Kỹ thuật duy trì | 80 giờ × 500.000 đồng/giờ | 40 triệu đồng |
| Hỗ trợ | 30 giờ × 200.000 đồng/giờ | 6 triệu đồng |
| Hạ tầng được phân bổ | Theo sử dụng và quy tắc phân bổ nội bộ | 12 triệu đồng |
| Giấy phép nhà cung cấp | Hóa đơn cho thành phần chỉ dùng ở báo cáo cũ | 8 triệu đồng |
| **Tổng** | | **66 triệu đồng** |

Một khoản xử lý tồn đọng 15 triệu đồng đã trả trước giai đoạn ba tháng không nằm trong bảng. Không đưa khoản đã chi này vào dự báo tiết kiệm tương lai. Một sự cố tương tự trong tương lai chỉ được đưa vào kịch bản nếu có giả định riêng, không tự mặc định sẽ lặp lại mỗi tháng.

Con số 66 triệu đồng cho biết gánh nặng quy đổi, chưa cho biết có thể tiết kiệm bao nhiêu.

### 6.3. Phân tích phần thực sự thay đổi

Giả sử nghiên cứu sơ bộ cho thấy, **nếu** chuyển đổi hoàn tất và các điều khoản cho phép:

- Có thể giảm 7 trong 12 triệu đồng hạ tầng mỗi tháng. Phần 5 triệu còn lại là chi phí dùng chung vẫn tồn tại trong kỳ.
- Có thể bỏ giấy phép 8 triệu đồng mỗi tháng sau khi hết thời hạn báo trước.
- Có thể giải phóng 50 trong 80 giờ kỹ thuật và 20 trong 30 giờ hỗ trợ mỗi tháng. Phần giờ còn lại là công việc chung vẫn phải làm; phân bổ cũ cho tính năng không khiến chúng tự biến mất.
- Nghiên cứu phương án thay thế ước tính cần chi một lần 10 triệu đồng cho dịch vụ bên ngoài và 20 giờ kỹ thuật nội bộ. Chưa có chi phí tiền mặt duy trì mới được đưa vào kịch bản này; nếu phát hiện khoản mới phải bổ sung.

Khi đó:

```text
Tiền mặt có thể giảm mỗi tháng, sau thời điểm có hiệu lực
= 7 + 8 = 15 triệu đồng

Năng lực có thể giải phóng, quy đổi mỗi tháng
= 50 × 500.000 + 20 × 200.000
= 29 triệu đồng

Chi phí chuyển đổi một lần theo tiền mặt = 10 triệu đồng

Chi phí chuyển đổi một lần theo nguồn lực quy đổi
= 10 triệu + 20 × 500.000
= 20 triệu đồng
```

Không báo cáo “tiết kiệm tiền mặt 44 triệu đồng mỗi tháng”. Số 44 là tổng của 15 triệu tiền mặt và 29 triệu năng lực quy đổi. Phần năng lực chỉ tạo lợi ích thực tế khi đội sử dụng được vào công việc có ích; tiền lương không tự giảm theo số giờ được giải phóng.

### 6.4. Kiểm tra độ nhạy thay vì kết luận từ một con số

Chưa biết chuyển đổi có làm giảm gia hạn hoặc tăng chi phí phục vụ không. Để thấy độ nhạy, nhóm dùng hai đầu của một khoảng **giả định để tính thử**, không phải dự báo đã kiểm chứng: phần đóng góp mất đi có thể tương đương từ 0 đến 12 triệu đồng tiền mặt mỗi tháng trong kỳ xem xét.

Xét ba tháng đầy đủ **sau khi** chuyển đổi và việc giảm hạ tầng, giấy phép đã có hiệu lực. Tính cả 10 triệu đồng tiền mặt chuyển đổi một lần vào phương án:

```text
Tác động tiền mặt ba tháng
= 3 × 15 - 10 - 3 × phần đóng góp mất mỗi tháng
  (đơn vị: triệu đồng)

Nếu phần đóng góp mất = 0:   45 - 10 - 0  = 35
Nếu phần đóng góp mất = 12:  45 - 10 - 36 = -1
```

Kịch bản này cho khoảng từ âm 1 đến dương 35 triệu đồng. Nó không bao gồm 29 triệu đồng năng lực quy đổi mỗi tháng và không đại diện cho mọi chi phí, rủi ro hoặc thời gian trước khi chuyển đổi hoàn tất. Nếu thời hạn giấy phép chưa kết thúc, không được tính 8 triệu đồng tiết kiệm cho tháng đó.

Ý nghĩa của phép tính là: kết quả nhạy với phần giá trị kinh doanh có thể mất. Cần tìm bằng chứng cho yếu tố này trước khi dùng lợi ích ngân sách để biện minh cho quyết định.

### 6.5. Kết luận phù hợp ở thời điểm này

Báo cáo cũ là **ứng viên ưu tiên để xem xét giảm gánh nặng**, vì có mức sử dụng thấp trong nhóm đủ điều kiện và chi phí duy trì đáng kể. Chưa đủ căn cứ xác nhận giá trị tổng thể thấp hoặc phê duyệt ngừng cung cấp vì:

- Có 4 tổ chức với cam kết hợp đồng liên quan.
- Một số tổ chức mô tả quy trình hiện tại là phụ thuộc vào định dạng cũ.
- Chưa biết báo cáo mới có thay thế được dữ liệu, định dạng, tích hợp và lịch chạy hay không.
- Một tháng quan sát có thể chưa bao phủ đủ chu kỳ nhu cầu.
- Tác động lên gia hạn và chi phí phục vụ chưa được kiểm chứng.

Khuyến nghị ban đầu là đối chiếu nhu cầu của các nhóm phụ thuộc, đánh giá khả năng hợp nhất cách tạo báo cáo và xác minh chi phí tránh được. Giảm phạm vi hoặc hợp nhất có thể tốt hơn lựa chọn chỉ gồm “giữ nguyên” và “tắt toàn bộ”.

### 6.6. Đầu ra hoàn chỉnh cho buổi rà soát danh mục

Hồ sơ dưới đây dùng nguyên dữ kiện ở trên. Các vai trò và mốc xác minh là **đề xuất trong tình huống giả định**, chưa phải công việc đã hoàn tất. Gọi D là ngày mở đợt đánh giá; D+n là sau n ngày làm việc.

| Trường hồ sơ | Nội dung đã điền |
|---|---|
| Hạng mục và ranh giới | Bộ báo cáo định dạng cũ của sản phẩm quản lý công việc; không bao gồm toàn bộ chức năng báo cáo |
| Giả thuyết | Với nhóm không có phụ thuộc đặc thù, báo cáo cũ có thể tạo ít giá trị tăng thêm so với báo cáo mới; duy trì hai hệ thống có thể tạo chi phí tránh được |
| Bằng chứng sàng lọc | Trong một tháng, 42/800 tổ chức đủ điều kiện có dùng, tương đương 5,25%; 34/42 có ít nhất một lần tạo thành công, không phải tỷ lệ thành công theo lượt thử |
| Phản chứng và giới hạn | 4 tổ chức có cam kết liên quan; 5/12 tổ chức được phỏng vấn coi đây là bước bắt buộc. Hai nhóm có thể giao nhau; không cộng thành 9 tổ chức và không suy rộng mẫu phỏng vấn |
| Gánh nặng hiện tại | 66 triệu đồng quy đổi/tháng, từ bình quân ba tháng; khoản đã chi 15 triệu đồng không phải lợi ích tương lai |
| Lợi ích có điều kiện | Tiền mặt giảm 15 triệu đồng/tháng khi hạ tầng và giấy phép thực sự giảm; năng lực giải phóng riêng là 50 giờ kỹ thuật và 20 giờ hỗ trợ, quy đổi 29 triệu đồng/tháng |
| Chuyển đổi và độ nhạy | Chi một lần 10 triệu đồng tiền mặt và 20 giờ kỹ thuật; tổng nguồn lực quy đổi là 20 triệu đồng. Kịch bản ba tháng sau hiệu lực cho tác động tiền mặt từ âm 1 đến dương 35 triệu đồng, chưa bao phủ thời gian trước chuyển đổi và mọi rủi ro |
| Các hướng được xem xét | Giữ nguyên có theo dõi; giảm gánh nặng của hệ thống cũ; nghiên cứu hợp nhất; nghiên cứu thu hẹp hoặc ngừng cung cấp sau khi đủ điều kiện |
| Khuyến nghị hiện tại | Ưu tiên nghiên cứu hợp nhất và xác minh chi phí tránh được; chưa phê duyệt tắt báo cáo cũ. Chưa có phương án sử dụng cụ thể cho năng lực giải phóng nên chưa ghi nhận phần này thành lợi ích đã đạt |
| Mức chắc chắn | Có cơ sở sàng lọc gánh nặng duy trì; chưa đủ bằng chứng kết luận giá trị tổng thể thấp hoặc lợi ích chuyển đổi chắc chắn dương |
| Điều kiện đổi hướng | Nếu phương án mới không đáp ứng quy trình bắt buộc, hoặc tác động ròng không phù hợp kỳ mục tiêu, chuyển sang giảm chi phí của phương án hiện hữu và thiết kế lại phương án chuyển đổi |

**Kế hoạch khép các khoảng trống bằng chứng:**

| Việc xác minh và vai trò đề xuất | Đầu ra kiểm chứng được | Mốc rà soát |
|---|---|---|
| Phân tích dữ liệu cùng PM kiểm tra tập đủ điều kiện, tác vụ nền và chu kỳ nhu cầu | Định nghĩa chỉ số, đối soát sự kiện và kết luận có cần quan sát thêm chu kỳ hay không | D+5 |
| Thành công khách hàng cùng người rà soát hợp đồng kiểm tra 4 cam kết và nhóm phụ thuộc | Danh sách quy trình bắt buộc, phạm vi cam kết và phần giao giữa các nhóm; nội dung khách hàng chưa xác minh ghi riêng | D+10 |
| Sản phẩm, thiết kế và kỹ thuật đối chiếu cách làm cũ với mới | Ma trận dữ liệu, định dạng, tích hợp, lịch chạy và kết quả kiểm tra quy trình; ghi rõ chỗ chưa thay thế được | D+10 |
| Tài chính, vận hành và hỗ trợ xác minh phương án chi phí | Dòng tiền theo thời điểm hiệu lực, chi phí chuyển đổi, kịch bản đóng góp mất đi và công việc sử dụng năng lực giải phóng | D+12 |
| PM tổng hợp để người có thẩm quyền vòng đời rà soát | Hồ sơ cập nhật, quyết định tiếp tục nghiên cứu hoặc chuẩn bị đề xuất thay đổi, cùng điều kiện còn chặn | D+14 |

D+14 là mốc rà soát tiến độ học hỏi, không phải hạn bắt buộc đóng tính năng. Nếu cần bao phủ một chu kỳ dài hơn mà dữ liệu lịch sử không đủ, hồ sơ phải ghi thời điểm quan sát tiếp và người phụ trách; không mặc định 14 ngày đã chứng minh được nhu cầu theo quý.

**Bộ quy tắc nghiệm thu hồ sơ:**

| Given — Dữ kiện | When — Khi rà soát | Then — Kết quả phải ghi nhận |
|---|---|---|
| Dữ liệu mới chỉ có một tháng, có thể bỏ sót nhu cầu theo chu kỳ | PM trình mức sử dụng 5,25% | Chấp nhận làm tín hiệu sàng lọc; chưa chấp nhận kết luận không còn nhu cầu |
| Còn ít nhất một cam kết hoặc quy trình bắt buộc chưa được giải quyết | Nhóm đề nghị tắt toàn bộ báo cáo cũ | Chặn đề nghị tắt; tiếp tục cung cấp theo nghĩa vụ hiện hành và nghiên cứu phương án hợp nhất hoặc giảm gánh nặng |
| Các điều kiện phụ thuộc đã được xác minh, phương án thay thế có kết quả kiểm tra và chi phí có thời điểm hiệu lực | Nhóm trình phương án thay đổi | Cho phép chuyển sang bước phê duyệt kế hoạch chuyển đổi riêng; hồ sơ nhận diện không tự cấp quyền tắt |
| Tác động tiền mặt bất lợi hoặc xuất hiện chi phí mới | Nhóm cập nhật kịch bản | Tính lại trên cùng kỳ, giữ phương án hiện hữu trong tập so sánh và đánh giá lại khuyến nghị |

**Vì sao thiết kế hồ sơ như vậy?**

1. **Giữ phạm vi và mẫu số cạnh bằng chứng:** ngăn việc đổi 5,25% thành 4,2% để làm hạng mục trông kém giá trị hơn, đồng thời giữ giới hạn của phép đo theo tổ chức.
2. **Tách tiền mặt, năng lực và thời điểm:** 66 triệu đồng không biến thành tiết kiệm; 29 triệu đồng quy đổi không che khoản mất đóng góp có thể làm kịch bản tiền mặt âm.
3. **Đặt điều kiện chặn trước quyết định:** nhóm nhỏ có cam kết hoặc phụ thuộc không bị tổng điểm danh mục lấn át; nhánh ngoại lệ vẫn cho phép tìm cách giảm gánh nặng mà không ngừng phục vụ trái điều kiện.
4. **Gắn điều chưa biết với đầu ra và người phụ trách:** mốc rà soát tạo trách nhiệm học hỏi nhưng không buộc kết luận khi chu kỳ quan sát chưa đủ.

## 7. Chọn hướng xử lý tương ứng với điều đã học

| Kết quả điều tra | Hướng nên cân nhắc | Câu hỏi trước khi đưa lên lộ trình |
|---|---|---|
| Có giá trị, nhưng người dùng khó tìm hoặc khó hoàn thành | Cải thiện tiếp cận, thiết lập hoặc độ tin cậy | Sửa điểm nghẽn có tăng kết quả thực sự không? |
| Có giá trị cao, chi phí kỹ thuật cao | Giảm gánh nặng vận hành, thay thành phần hoặc tái cấu trúc có mục tiêu | Phần chi phí nào sẽ giảm và sau bao lâu? |
| Hai tính năng giải quyết cùng nhu cầu, khác biệt nhỏ | Hợp nhất | Có giữ được quy trình quan trọng của từng nhóm không? |
| Chỉ một phân khúc nhỏ còn cần | Thu hẹp phạm vi cung cấp hoặc tìm giải pháp phù hợp hơn | Phân khúc đó có giá trị và nghĩa vụ gì, có thể phục vụ bền vững không? |
| Giá trị thấp đã có bằng chứng, chi phí cao, có phương án thay thế | Chuẩn bị đề xuất ngừng cung cấp có kiểm soát | Ai bị ảnh hưởng, chuyển đổi thế nào, điều kiện phê duyệt là gì? |
| Bằng chứng còn yếu hoặc trái chiều | Nghiên cứu bổ sung có thời hạn | Thông tin nào có thể thay đổi quyết định nhiều nhất? |

Khi có điều kiện thu hẹp hoặc dừng, cần một kế hoạch riêng về phê duyệt, thông báo, hỗ trợ chuyển đổi, bảo toàn dữ liệu, thời gian chuyển tiếp và theo dõi tác động. Việc nhận diện ở bài này chưa thay thế kế hoạch đó.

## 8. Hồ sơ đánh giá ngắn dùng trong buổi rà soát danh mục

Có thể dùng mẫu sau để biến nhận định thành đầu vào ra quyết định:

```text
Hạng mục và ranh giới:
Vấn đề khách hàng được giải quyết:
Phân khúc, đơn vị đo và kỳ quan sát:

Giả thuyết giá trị thấp / gánh nặng cao:
Bằng chứng ủng hộ:
Bằng chứng phản bác và nhóm ngoại lệ:
Chất lượng dữ liệu, điều chưa biết:

Giá trị cho người dùng và doanh nghiệp:
Chi phí duy trì quy đổi:
Tiền mặt có thể tránh được và thời điểm:
Năng lực có thể giải phóng và cách sử dụng tiếp:
Chi phí chuyển đổi, chi phí mới và giá trị có thể mất:

Phụ thuộc, nghĩa vụ và điều kiện không được bỏ qua:
Các phương án đã so sánh:
Khuyến nghị hiện tại và mức chắc chắn:
Điều kiện khiến khuyến nghị thay đổi:
Người phụ trách từng việc xác minh:
Đầu ra cần có và mốc đánh giá lại:
```

Không cần biến mọi dòng thành một điểm số. Nếu dùng thang điểm để sàng lọc nhiều hạng mục, phải công bố tiêu chí, chiều điểm và cách chấm. Tách chất lượng bằng chứng khỏi mức độ giá trị: “chưa biết” không được tự chấm thành “rất thấp”. Một tổng điểm không được che khuất nghĩa vụ hợp đồng hoặc rủi ro chưa xử lý.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Kết luận vô giá trị vì doanh thu thu riêng bằng 0 | Bỏ qua vai trò kích hoạt, gia hạn hoặc hoàn thành quy trình; có thể loại nhầm chức năng thiết yếu | Xác minh kết quả khách hàng đạt được và vai trò trong quyết định mua/gia hạn; ghi bằng chứng hoặc trạng thái chưa biết, không mặc định vai trò đó tồn tại |
| Gán cả doanh thu của khách hàng cho một tính năng | Khách hàng mua vì nhiều lý do; lợi ích bị thổi phồng và danh mục cũ không bao giờ được xem lại | Ước tính phần đóng góp có khả năng thay đổi giữa các phương án, ghi giới hạn của ước tính; không dùng toàn bộ doanh thu làm giá trị riêng |
| Bỏ qua nhóm nhỏ nhưng phụ thuộc sâu | Số bình quân che mất quy trình hoặc nghĩa vụ quan trọng; chuyển đổi có thể làm khách hàng ngừng hoạt động | Tách phân khúc phụ thuộc, ghi cam kết và kiểm tra phương án thay thế trước khi gộp khuyến nghị |
| Chỉ tính sự cố trực tiếp, bỏ công kiểm thử và tác động sang phần khác | Chi phí bị đẩy sang đội hoặc tính năng khác nên hồ sơ đánh giá thấp gánh nặng | Đối chiếu sơ đồ phụ thuộc, lịch sử thay đổi và công kiểm thử; phân bổ có căn cứ, không cộng lại giờ đã có trong sổ |
| Gọi mọi chi phí phân bổ là tiết kiệm tiền mặt | Máy chủ chung, phí cố định và lương có thể vẫn tồn tại; ngân sách thực tế không giảm như hứa hẹn | Với từng dòng, hỏi khoản nào giảm, từ khi nào, ai xác nhận; trình bày riêng tiền mặt và năng lực giải phóng |
| Tiếp tục chỉ vì đã đầu tư nhiều | Chi phí đã phát sinh chi phối quyết định, làm tiếp tục tốn nguồn lực cho phương án không phù hợp | Loại khoản không thu hồi được khỏi so sánh tương lai; so giá trị, chi phí và rủi ro tăng thêm từ ngày quyết định |
| Bỏ một thử nghiệm mới vì mức sử dụng ban đầu thấp | Chưa đủ tiếp cận hoặc chu kỳ học hỏi; mất cơ hội kiểm chứng, nhưng kéo dài vô hạn cũng làm lãng phí | Đối chiếu giả thuyết, nhóm mục tiêu, mức tiếp cận và mốc đánh giá; chỉ gia hạn khi nêu rõ thông tin mới cần thu được |
| Công bố tiết kiệm chắc chắn trước khi có phương án chuyển đổi | Bỏ chi phí song song, hỗ trợ, thời hạn giấy phép và đóng góp bị mất; lợi ích ròng có thể đảo dấu | Lập dòng tiền theo thời điểm hiệu lực, tính chi phí chuyển đổi và chi phí mới; trình bày kịch bản độ nhạy cùng điều kiện cần xác minh |

## Bài thực hành

Các bài dưới đây là các ca giả định **độc lập**, không cộng số liệu giữa các bài. Hoàn thành đầu ra được yêu cầu trước khi mở đáp án.

### Bài 1. Chọn mẫu số và phân biệt đơn vị đo

Trong một tháng, tích hợp X có 1.200 tổ chức hoạt động; 600 tổ chức thuộc nhóm nghiệp vụ và có quyền sử dụng; 30 tổ chức đã dùng, trong đó 24 tổ chức có ít nhất một lần hoàn thành thành công. Chưa có số lần thử.

**Đầu ra:** Tính tỷ lệ dùng trong nhóm đủ điều kiện, tỷ lệ dùng trên toàn bộ tổ chức hoạt động và tỷ lệ tổ chức có ít nhất một lần thành công trong nhóm đã dùng. Đặt tên đúng cho từng tỷ lệ và nêu một kết luận chưa được phép rút ra từ dữ liệu này.

### Bài 2. Lập tác động tiền mặt có thời điểm hiệu lực

Tính năng Y tốn mỗi tháng: 40 giờ kỹ thuật × 400.000 đồng, 20 giờ hỗ trợ × 150.000 đồng, hạ tầng phân bổ 9 triệu đồng và giấy phép 6 triệu đồng. Phương án mới giảm được 4 triệu đồng hạ tầng/tháng từ đầu tháng 1, bỏ được giấy phép từ đầu tháng 2; giải phóng 25 giờ kỹ thuật và 10 giờ hỗ trợ/tháng từ tháng 1 nhưng lương không thay đổi. Chuyển đổi trả một lần 6 triệu đồng tiền mặt và dùng 8 giờ kỹ thuật nội bộ vào đầu tháng 1. Phần đóng góp tiền mặt mất thêm là 2 triệu đồng/tháng trong cả ba tháng, không trùng các dòng đã nêu; giả định không có chi phí mới khác.

**Đầu ra:** Tính tổng duy trì quy đổi mỗi tháng, năng lực giải phóng quy đổi mỗi tháng, chi phí chuyển đổi tiền mặt và quy đổi; sau đó lập tác động tiền mặt ròng của cả ba tháng 1–3 so với giữ nguyên. Giải thích vì sao không tính tiết kiệm giấy phép cho tháng 1 hoặc coi giờ được giải phóng là giảm lương.

### Bài 3. Xử lý ngoại lệ và dữ liệu thiếu

Báo cáo Z phục vụ đối soát theo quý. Nhật ký một tháng ghi 20/400 tổ chức đủ điều kiện sử dụng, có 8 tổ chức trong nhóm 20 đang có cam kết cung cấp. Hệ thống chưa ghi nhận việc gửi báo cáo tự động. Duy trì Z dùng 80 giờ kỹ thuật/tháng. Một bên đề nghị dừng vì tỷ lệ dùng thấp.

**Đầu ra:** Viết ba cách giải thích cạnh tranh cho mức sử dụng thấp, kèm cách kiểm chứng và vai trò phụ trách cho từng cách. Đưa ra khuyến nghị tạm thời cùng điều kiện bảo vệ nhóm có cam kết và điều kiện đánh giá lại; không tự giả định đã có phương án thay thế.

### Bài 4. Tổng hợp hồ sơ ứng viên báo cáo cũ

Dùng bộ dữ kiện độc lập sau: trong một tháng có 1.000 tổ chức trả phí hoạt động, 800 đủ điều kiện, 42 đã dùng báo cáo cũ và 34 có ít nhất một lần tạo thành công. Có 4 tổ chức trong nhóm 42 có cam kết liên quan. Phỏng vấn có chủ đích 12 tổ chức, gồm cả 4 tổ chức này; 5/12 mô tả báo cáo cũ là bước bắt buộc. Bình quân ba tháng, chi phí tháng gồm 80 giờ kỹ thuật × 500.000 đồng, 30 giờ hỗ trợ × 200.000 đồng, hạ tầng 12 triệu đồng và giấy phép 8 triệu đồng. Các giờ đã gồm xử lý sự cố. Khoản xử lý tồn đọng 15 triệu đồng đã trả trước kỳ không thu hồi được.

Nếu chuyển đổi hoàn tất và điều khoản cho phép, có thể giảm 7 triệu đồng hạ tầng/tháng, bỏ 8 triệu đồng giấy phép/tháng sau thời hạn báo trước và giải phóng 50 giờ kỹ thuật cùng 20 giờ hỗ trợ/tháng. Chuyển đổi dự kiến trả một lần 10 triệu đồng dịch vụ ngoài và dùng 20 giờ kỹ thuật nội bộ; chưa ghi nhận chi phí tiền mặt duy trì mới. Chưa xác minh khả năng thay thế, chu kỳ nhu cầu và tác động gia hạn; không giả định các cam kết tự hết hiệu lực.

**Đầu ra là một hồ sơ ngắn gồm năm phần:**

- Giả thuyết về giá trị và gánh nặng trong hai câu, gắn với đúng nhóm.
- Tỷ lệ dùng phù hợp cho nhóm đủ điều kiện và giải thích vì sao không chỉ dùng 4,2%.
- Bảng phân biệt tổng duy trì quy đổi, tiền mặt có thể giảm, năng lực giải phóng và chi phí chuyển đổi.
- Ba thông tin ưu tiên cần xác minh trước khi đề xuất dừng, mỗi thông tin có cách kiểm chứng và vai trò phụ trách.
- Khuyến nghị ban đầu dưới 150 từ, nêu mức chắc chắn và ít nhất một điều kiện đổi hướng.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** Tỷ lệ dùng trong nhóm đủ điều kiện = 30/600 = **5%**; tỷ lệ trên toàn bộ tổ chức hoạt động = 30/1.200 = **2,5%**; tỷ lệ tổ chức có ít nhất một lần thành công trong nhóm đã dùng = 24/30 = **80%**. Chưa tính được tỷ lệ thành công theo lượt vì thiếu số lượt thử. Cũng chưa thể kết luận giá trị thấp nếu chưa kiểm tra chu kỳ nhu cầu, kết quả và nhóm phụ thuộc.

**Bài 2:** Tổng duy trì quy đổi = 16 + 3 + 9 + 6 = **34 triệu đồng/tháng**. Năng lực giải phóng = 25 × 400.000 + 10 × 150.000 = **11,5 triệu đồng/tháng**, tương ứng 25 giờ kỹ thuật và 10 giờ hỗ trợ. Chuyển đổi một lần tốn **6 triệu đồng tiền mặt**; quy đổi tổng nguồn lực = 6 + 8 × 0,4 = **9,2 triệu đồng**.

Tác động tiền mặt ròng ba tháng = 3 × 4 + 2 × 6 − 3 × 2 − 6 = **12 triệu đồng**. Nếu phân theo tháng, tháng 1 là 4 − 2 − 6 = âm 4 triệu đồng; tháng 2 và 3 mỗi tháng là 4 + 6 − 2 = 8 triệu đồng. Giấy phép vẫn phải trả tháng 1 nên chưa tạo tiết kiệm trong tháng đó. Không cộng 11,5 triệu đồng năng lực vào tiền mặt vì tiền lương không đổi; phần nguồn lực chỉ hữu ích nếu có công việc sử dụng lại phù hợp.

**Bài 3:** Ba giả thuyết khác nhau có thể là: (1) tháng quan sát không rơi vào kỳ đối soát, đội phân tích kiểm tra lịch nghiệp vụ và dữ liệu đủ chu kỳ; (2) khách hàng nhận báo cáo tự động nhưng thiếu sự kiện, kỹ thuật đối soát lịch chạy và kết quả gửi với nhật ký; (3) ngoài nhóm có cam kết, nhu cầu đang được đáp ứng bằng cách khác, PM và nghiên cứu người dùng kiểm tra lần đối soát gần nhất cùng cách thay thế thực tế. Không giả thuyết nào tự chứng minh hai giả thuyết còn lại sai.

Khuyến nghị tạm thời: chưa dừng; kiểm tra chất lượng đo lường và nhu cầu đủ chu kỳ, đồng thời tìm cách giảm 80 giờ duy trì mà không gián đoạn quy trình. Người rà soát hợp đồng cùng đội khách hàng làm rõ 8 cam kết; PM ghi người phụ trách và mốc kiểm tra tiến độ sau 10 ngày làm việc. Chỉ đánh giá lại giá trị khi đã có dữ liệu đủ chu kỳ hoặc bằng chứng lịch sử đáng tin cậy; việc dừng vẫn cần phương án thay thế, xử lý nghĩa vụ và phê duyệt riêng. Mốc tiến độ không thay thế thời gian quan sát.

**Bài 4:** Một hồ sơ phù hợp gồm:

- **Giả thuyết:** “Với tổ chức không có phụ thuộc đặc thù, báo cáo cũ có thể tạo ít giá trị tăng thêm so với báo cáo mới. Việc duy trì hai bộ báo cáo có thể gây chi phí tránh được, nhưng cần xác minh mức thay thế và phần giá trị sẽ mất.” Đây là giả thuyết, chưa phải kết luận giá trị tổng thể thấp.
- **Đo lường:** 42/800 = **5,25%** là tỷ lệ dùng trong nhóm đủ điều kiện. Số **4,2%** dùng mẫu số 1.000, có cả tổ chức không thuộc phạm vi hoặc không có quyền. Giữ nguyên kỳ một tháng; 34/42 ≈ 80,95% chỉ nói về tổ chức có ít nhất một lần thành công. Mẫu 5/12 không đại diện và có thể giao với nhóm 4 cam kết.
- **Chi phí:** Tổng duy trì quy đổi = **66 triệu đồng/tháng**; tiền mặt giảm có điều kiện = 7 + 8 = **15 triệu đồng/tháng sau hiệu lực**; năng lực giải phóng = 50 × 500.000 + 20 × 200.000 = **29 triệu đồng/tháng**. Chuyển đổi là **10 triệu đồng tiền mặt**, hoặc **20 triệu đồng tổng nguồn lực quy đổi** khi tính thêm 20 giờ nội bộ. Không cộng hai cách nhìn của cùng khoản chuyển đổi; loại khoản đã chi 15 triệu đồng khỏi dự báo tiết kiệm.
- **Xác minh ưu tiên:** Đội khách hàng và người rà soát hợp đồng đối chiếu nghĩa vụ cùng quy trình phụ thuộc; sản phẩm, thiết kế và kỹ thuật kiểm tra dữ liệu, định dạng, tích hợp, lịch chạy của phương án thay thế; tài chính cùng đội khách hàng xây kịch bản đóng góp mất đi và chi phí phục vụ. Đồng thời phải xác nhận chất lượng đo lường, chu kỳ nhu cầu và chi phí tránh được trước phê duyệt; danh sách ba ưu tiên không miễn các kiểm tra này.
- **Khuyến nghị mẫu dưới 150 từ:** “Ưu tiên nghiên cứu hợp nhất và giảm gánh nặng của báo cáo cũ; chưa phê duyệt dừng. Mức sử dụng 5,25% và gánh nặng 66 triệu đồng/tháng đủ để mở đánh giá, chưa chứng minh giá trị thấp. Cần xác minh cam kết, quy trình thay thế, chu kỳ nhu cầu và tác động gia hạn. Khoản 15 triệu đồng tiền mặt/tháng chỉ có thể giảm sau hiệu lực; năng lực 29 triệu đồng quy đổi trình bày riêng. Nếu báo cáo mới không đáp ứng quy trình bắt buộc hoặc chi phí chuyển đổi vượt lợi ích trong kỳ mục tiêu, chuyển sang giảm chi phí hệ thống hiện hữu và thiết kế lại phương án.”

</details>

## Câu hỏi tự kiểm tra

1. Khác biệt giữa “chưa rõ giá trị” và “giá trị thấp đã có bằng chứng” ảnh hưởng thế nào đến cách dùng ma trận danh mục?
2. Vì sao nhóm dùng tính năng gia hạn cao hơn chưa đủ chứng minh tính năng gây ra gia hạn?
3. Khi một tính năng không thu phí riêng, có thể dùng loại kết quả nào để điều tra giá trị mà không gán toàn bộ doanh thu khách hàng cho nó?
4. Nếu chi phí bình quân tăng vì một tháng có sự cố lớn, cần trình bày dữ liệu thế nào để tránh kết luận sai về gánh nặng thông thường?
5. Vì sao một điểm tổng hợp danh mục cao vẫn không được tự vượt qua điều kiện hợp đồng hoặc khả năng tiếp cận chưa giải quyết?
6. Khuyến nghị “tiếp tục theo dõi” cần bổ sung những gì để có thể đánh giá lại và đổi hướng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Chưa rõ giá trị phải đặt riêng vào nhóm cần học thêm**, có câu hỏi và kế hoạch lấy bằng chứng. Chấm thành giá trị thấp sẽ biến dữ liệu thiếu thành kết luận, khiến ma trận ưu tiên sai.
2. **Có thể có yếu tố gây nhiễu:** nhóm vốn gắn bó hơn hoặc có nhu cầu lớn hơn vừa hay dùng tính năng vừa hay gia hạn. Cần so nhóm tương đồng, kiểm tra thứ tự thời gian và tìm thiết kế kiểm chứng phù hợp, thay vì tự khẳng định quan hệ nhân quả.
3. **Kết quả công việc cụ thể** như thời gian hoàn thành, sai sót giảm, quy trình bắt buộc thực hiện được, khả năng phục hồi hoặc đóng góp vào kích hoạt/gia hạn có thể là đầu mối. Mỗi loại cần bằng chứng riêng; không có giá bán riêng không đồng nghĩa không có giá trị.
4. **Nêu kỳ đo, mức thông thường và tháng sự cố riêng**, cùng cách tính bình quân và nguồn dữ liệu. Sự cố vẫn là phần rủi ro cần quản lý nhưng không được âm thầm coi chi phí bất thường là khoản chắc chắn lặp mỗi tháng.
5. **Điểm tổng hợp có thể che mất điều kiện không bù trừ được** bằng lợi ích khác. Phải xác minh nghĩa vụ và tác động với người có thẩm quyền trước; hồ sơ danh mục không tự cấp quyền bỏ qua các điều kiện đó.
6. **Cần thông tin phải học, người phụ trách, cách kiểm chứng, đầu ra, mốc rà soát và điều kiện đổi khuyến nghị.** Nhờ vậy có thể kiểm tra tiến độ và dừng việc theo dõi vô thời hạn khi không tạo thêm thông tin hữu ích.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Ghi rõ hạng mục được đánh giá và phần sản phẩm không nằm trong phạm vi.
- [ ] Nêu vấn đề khách hàng, phân khúc và kết quả cần đánh giá, không chỉ đếm tương tác.
- [ ] Định nghĩa đơn vị đo, tập đủ điều kiện, mẫu số và kỳ quan sát nhất quán.
- [ ] Kiểm tra tác vụ nền, sự kiện thiếu, tài khoản nội bộ và độ bao phủ chu kỳ nhu cầu.
- [ ] Ghi cả bằng chứng phản bác và giới hạn mẫu phỏng vấn; không biến dữ liệu thiếu thành 0.
- [ ] Liệt kê nhóm phụ thuộc, cam kết, dữ liệu và khả năng tiếp cận cần bảo vệ; nêu điều kiện chặn cùng người xác minh.
- [ ] Đối soát sổ chi phí để không cộng trùng công sự cố, hạ tầng chung hoặc khoản đã phát sinh.
- [ ] Tách tiền mặt tránh được khỏi năng lực quy đổi, ghi thời điểm hiệu lực cho từng khoản và mục đích dùng lại năng lực.
- [ ] So các phương án trên cùng kỳ, có chi phí chuyển đổi, chi phí mới, đóng góp mất đi và kịch bản bất lợi.
- [ ] Ghi khuyến nghị có mức chắc chắn, điều kiện đổi hướng, người phụ trách và mốc đánh giá lại; phân biệt hồ sơ nhận diện với phê duyệt chuyển đổi.

## Kết luận

Nhận diện sản phẩm hoặc tính năng có giá trị thấp và chi phí duy trì cao đòi hỏi nhìn cả kết quả khách hàng lẫn nguồn lực tương lai. Mức sử dụng thấp là tín hiệu để điều tra, không phải bản án. Chi phí duy trì lớn là lý do để tìm phương án tốt hơn, không chứng minh rằng ngừng cung cấp sẽ tiết kiệm tương ứng.

Đầu ra tốt nhất của một lần rà soát là một hồ sơ có ranh giới rõ, dữ kiện đủ kiểm tra, nhóm ngoại lệ được bảo vệ, chi phí tránh được tách khỏi chi phí quy đổi và một khuyến nghị có điều kiện. Hồ sơ đó giúp đội sản phẩm dành nguồn lực cho những vấn đề đáng giải quyết hơn mà không làm đứt các giá trị khách hàng vẫn đang cần.

## Tài liệu tham khảo

1. [GOV.UK Service Manual — Retiring your service](https://www.gov.uk/service-manual/agile-delivery/retiring-your-service): Tra cứu cách xem lại nhu cầu người dùng, bảo đảm nhu cầu tiếp tục được đáp ứng và bảo vệ thông tin khi cân nhắc ngừng dịch vụ. Đây là hướng dẫn cho dịch vụ công Anh; không áp dụng máy móc các yêu cầu quản trị địa phương cho doanh nghiệp khác.
2. [FinOps Foundation — Unit Economics](https://www.finops.org/framework/capabilities/unit-economics/): Tra cứu cách gắn chi phí công nghệ với đơn vị giá trị kinh doanh, định nghĩa chỉ số và hỗ trợ đánh đổi về thiết kế, danh mục và lộ trình.
3. [AWS Well-Architected — Decommission resources](https://docs.aws.amazon.com/wellarchitected/latest/cost-optimization-pillar/decommission-resources.html): Tra cứu các thực hành theo dõi vòng đời tài nguyên, quy trình thu hồi và giữ lại dữ liệu; dùng cho phần chi phí kỹ thuật, không thay cho đánh giá giá trị khách hàng.
