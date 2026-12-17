# Chia một user story theo giá trị có thể nghiệm thu độc lập

Một user story lớn thường chứa nhiều kết quả khác nhau: nhận dữ liệu, kiểm tra điều kiện, chọn cấp, tạo công việc, xem lịch sử và báo cáo. Nếu chia thành “làm giao diện”, “làm cơ sở dữ liệu”, “làm API”, nhóm có thể hoàn thành nhiều phần việc nhưng chưa có một nhiệm vụ người dùng thực hiện được. Nếu chia bằng cách để kiểm tra lỗi sang sau, phiên bản đầu lại có thể tạo tác động sai.

Chia theo giá trị là tìm những kết quả nhỏ hơn mà người dùng hoặc một bên liên quan có thể sử dụng và kiểm chứng trong phạm vi rõ. Mỗi story con cần một lý do tồn tại, điểm bắt đầu, kết quả kết thúc và căn cứ nghiệm thu. Nó không chỉ là một đoạn ngắn hơn của tài liệu hoặc một phần mã.

Trong Business Analysis, BA giúp nối mục tiêu với quy trình, quy tắc, dữ liệu và ví dụ; cùng Product Owner và nhóm thực hiện làm rõ cách chia. Bài dùng quy trình duyệt phiếu giả lập. Các story, kênh, cấu trúc dữ liệu và bằng chứng bổ sung là thiết kế học tập, không phải kiến trúc, kế hoạch hoặc quyết định áp dụng của một tổ chức thật.

## 1. User story ghi một nhu cầu có giá trị, không chỉ một công việc

Một cách viết quen thuộc là:

> Với vai trò …, tôi muốn …, để …

Mẫu câu hữu ích khi giúp xác định ai cần làm gì và vì sao. Nó không tự làm một mục trở thành story tốt. “Với vai trò hệ thống, tôi muốn thêm bảng dữ liệu để có bảng dữ liệu” vẫn chưa giải thích giá trị đối với nhiệm vụ.

User story là một cách tổ chức trao đổi quanh phần chức năng và giá trị của sản phẩm. Việc chia story cần giữ đóng góp có ích của từng phần; không chỉ tách theo các chương trong một tài liệu yêu cầu. [Agile Alliance — User Stories](https://agilealliance.org/glossary/user-stories/)

Có thể phân biệt:

| Loại mục | Ví dụ trong bài | Cách đánh giá |
|---|---|---|
| Mục tiêu | Phiếu được xử lý đúng điều kiện và cấp | Cần kết quả và chỉ số, còn quá rộng để coi là một việc nhỏ |
| Story | Qua kênh K1, phiếu nhận đúng kết quả và công việc theo quy tắc | Có người/bước nhận giá trị và ca nghiệm thu đầu-cuối |
| Task | Tạo bảng, viết bộ chuyển đổi, thêm lời gọi | Là phần việc thực hiện story hoặc năng lực hỗ trợ |
| Hoạt động học hỏi | Thử xem nguồn có giữ được mốc bắt đầu theo định danh không | Có câu hỏi, bằng chứng và quyết định tiếp; chưa tự tạo chức năng sử dụng |
| Tiêu chí nghiệm thu | Phiếu đúng 20 triệu, đủ chứng từ, có công việc giám đốc | Là điều kiện kiểm chứng story, không mặc nhiên là story riêng |

Các loại mục đều có thể cần. Không phải mọi công việc phải được viết bằng mẫu story. Vấn đề là không dùng tên người dùng để che một task chưa tạo kết quả độc lập, hoặc gọi một phép thử là chức năng đã áp dụng.

### Dùng INVEST như câu hỏi kiểm tra

INVEST gợi nhớ các đặc tính độc lập, có thể thương lượng, có giá trị, có thể ước lượng, nhỏ và kiểm chứng được. Đây là một bộ câu hỏi hỗ trợ làm rõ story, không phải công thức tạo điểm chất lượng tự động. [Agile Alliance — INVEST](https://agilealliance.org/glossary/invest/)

Với bài này, ba câu hỏi quan trọng là:

- Giá trị của story con là gì nếu các story con còn lại chưa được làm?
- Có thể đưa ra kết luận đạt/chưa đạt của story đó trên một nền sẵn có đã xác định không?
- Cách chia có làm bỏ lại một quy tắc cần để kết quả đúng không?

“Có thể thương lượng” cho phép trao đổi cách đáp ứng và phạm vi. Nó không cho phép tự đổi quy tắc đã xác nhận hoặc lấy điểm thuận tiện bù sai thẩm quyền.

## 2. Làm rõ “nghiệm thu độc lập”

Độc lập có nhiều nghĩa, cần tách để không tuyên bố quá mức:

| Loại độc lập | Câu hỏi |
|---|---|
| Về giá trị | Story con có kết quả có ích riêng cho một nhiệm vụ không? |
| Về nghiệm thu | Có thể xác định đạt/chưa đạt mà không chờ một story anh em còn chưa xong không? |
| Về thực hiện | Có thể phát triển theo thứ tự linh hoạt đến mức nào? |
| Về áp dụng | Có thể đưa vào sử dụng mà không buộc áp dụng cùng một phần chưa sẵn sàng không? |

Một story dùng chức năng đăng nhập hoặc nền tảng công việc đã có vẫn có thể nghiệm thu riêng. Nó không phải không phụ thuộc bất kỳ hệ thống nào. Cần chỉ rõ nền nào đã ổn định và phần nào chưa được làm.

Ngược lại, nếu story “hiển thị kết quả” chỉ có ý nghĩa khi story “tính kết quả” chưa hoàn thành, hai phần đang là nhiệm vụ của cùng một kết quả, hoặc có một phụ thuộc cần xử lý. Không gọi cả hai độc lập chỉ vì có thể kiểm thử từng hàm.

### Nghiệm thu độc lập không đồng nghĩa không có tích hợp

Một story định tuyến phải nhìn đến công việc thực tế nếu đó là điểm kết thúc đã nhận. Kiểm thử đơn vị hoặc gọi API thành công chưa đủ.

Một bộ giả lập có thể giúp kiểm tra giao diện hay quy tắc, nhưng phải giữ giới hạn. Nếu tác động thật chưa được tích hợp, chưa thể tuyên bố story đầu-cuối đã hoàn thành chỉ từ kết quả mô phỏng.

Nếu story có giá trị riêng là công cụ tư vấn chỉ đọc, không tạo công việc, có thể nghiệm thu ở kết quả tư vấn khi vai trò và mục đích đã được xác nhận. Không tự thay một nhu cầu tạo công việc bằng tư vấn rồi giữ nguyên lời hứa.

### Giảm phụ thuộc thay vì giấu phụ thuộc

Có thể:

- Dựa trên một khả năng sẵn có đã được xác minh.
- Đưa đủ phần tích hợp vào story con.
- Đổi chiều chia để mỗi phần nhận một nhóm nhiệm vụ hoàn chỉnh.
- Gộp hai phần còn quá gắn nhau.
- Ghi một hoạt động mở đường với đầu ra cụ thể trước khi chọn story thực hiện.

Nếu còn phụ thuộc giữa các story, ghi rõ và không hứa có thể làm theo bất kỳ thứ tự nào. Mục tiêu là tăng tính linh hoạt và minh bạch, không đổi tên phụ thuộc thành “độc lập”.

## 3. Giữ quy tắc khi story được làm nhỏ hơn

Quy tắc duyệt phiếu đã xác nhận:

| Mã | Nội dung |
|---|---|
| R1 | Trước tiên kiểm tra số tiền phải là số nguyên dương |
| R2 | Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt |
| R3 | Phiếu hợp lệ, đủ chứng từ, dưới 20.000.000 đồng do trưởng bộ phận duyệt |
| R4 | Phiếu hợp lệ, đủ chứng từ, từ 20.000.000 đồng do giám đốc duyệt |

Cần đo thời gian chờ và tỷ lệ sai cấp. Chưa có SLA, mức giảm mục tiêu, danh sách chứng từ, ngân sách hay quyền ủy quyền được cung cấp.

Một story nhận trách nhiệm định tuyến không được chỉ giữ ca đủ chứng từ và để tiền sai hoặc thiếu chứng từ cho “story ngoại lệ” về sau nếu vẫn có thể nhận các ca đó.

Thu hẹp kênh hoặc nhóm sử dụng không tự đổi các quy tắc này. Đúng 20 triệu vẫn thuộc giám đốc khi đủ điều kiện. Tiền phần lẻ phải dừng ở R1. Phiếu thiếu chứng từ phải trả lại trước chọn cấp, không chọn rồi xóa.

### Không tự đặt đáp án cho trạng thái chưa rõ

“Chưa xác minh được chứng từ” khác “đã xác nhận thiếu”. Đề chưa có hợp đồng đầy đủ cho trạng thái chưa biết.

Cần ghi câu hỏi, nguồn cần xác nhận và ảnh hưởng đến story. Có thể tiếp tục thử các ca có đáp án, nhưng không tự gán trạng thái chưa biết vào nhánh đủ hoặc thiếu, cũng không đánh ca đó là đạt.

Nếu cần áp dụng thật, phần xử lý ngoài miền đã biết phải được xác định phù hợp trước. Một giới hạn trong môi trường thử không tự là ranh giới an toàn trong vận hành.


## 4. Tìm chiều chia theo nhiệm vụ và kết quả

Có thể xem một số chiều chia, rồi kiểm tra điều kiện của từng chiều:

| Chiều chia | Khi có thể hữu ích | Cạm bẫy cần tránh |
|---|---|---|
| Theo kênh | Mỗi kênh cho phép thực hiện trọn nhiệm vụ trong phạm vi | Chỉ kiểm tra giao diện, để đường vào khác tạo tác động sai |
| Theo nhóm người dùng | Mỗi nhóm có nhiệm vụ và ranh giới quyền rõ | Bỏ quyền hoặc tự đổi quy tắc giữa các nhóm |
| Theo thao tác có ích riêng | Tra cứu một hồ sơ khác với lập báo cáo nhiều hồ sơ | Tách “nhấn gửi” khỏi kết quả cần nhận mà không có giá trị riêng |
| Theo mức phong phú | Một cách trình bày đơn giản đã giúp hoàn thành đúng nhiệm vụ | Để dữ liệu bắt buộc, tính đúng hoặc quyền truy cập sang sau |
| Theo trường hợp nghiệp vụ | Mỗi trường hợp có đầu vào và đường xử lý hoàn chỉnh | Chỉ làm ca thuận lợi trong khi hệ thống vẫn nhận các đầu vào khác |
| Theo câu hỏi học hỏi | Một phép thử giúp quyết định cách tích hợp hoặc chia tiếp | Gọi bằng chứng thử là chức năng vận hành đã hoàn thành |

Không có chiều nào luôn đúng. BA cần xem quy trình, dữ liệu và điểm tạo tác động để biết phần nào có thể đứng riêng.

### Cắt theo chiều dọc

“Dọc” trong bài có nghĩa lấy đủ những phần cần thiết đi qua luồng để tạo một kết quả giới hạn. Một story có thể cần thay giao diện, dữ liệu, quy tắc và tích hợp; không phải làm toàn bộ mỗi tầng.

Ví dụ, kênh K1 nhận đúng các nhánh R1–R4 đến công việc thực tế có thể là một story. Nhận kênh K2 cũng có thể thành story riêng nếu có nhiệm vụ tương ứng và nền cần thiết đã sẵn sàng hoặc được tính đủ trong story.

Điều đó không chứng minh kích thước vừa một chu kỳ làm việc. Nhóm cần xem công sức thực tế. Nếu quá lớn, tìm giới hạn kênh, nhóm hoặc nhiệm vụ có căn cứ; không bỏ nhánh lỗi để làm số việc nhỏ đi.

### Phân biệt độ đơn giản của giao diện với độ đầy đủ nghiệp vụ

Có thể làm một bảng kết quả đơn giản trước khi làm biểu đồ phong phú. Bảng vẫn phải giữ tên chỉ số, tập quan sát và nhóm dữ liệu chưa rõ.

Có thể chỉ hỗ trợ một cách nhập đã xác định, thay vì nhiều cách nhập. Cách nhập đó vẫn phải kiểm tra số nguyên dương và chứng từ trước chọn cấp.

Không phải mọi chức năng phòng lỗi đều là phần “nâng cao”. Nếu thiếu nó khiến một nhiệm vụ đang nhận có thể tạo kết quả sai, nó thuộc nghĩa vụ của phần đó.

## 5. Ví dụ chia một story lớn

### 5.1. Story ban đầu

Story giả lập EP-01:

> Là người tham gia xử lý phiếu, tôi muốn gửi phiếu qua các kênh, nhận kết quả đúng cấp, xem lại căn cứ và theo dõi thời gian chờ, để tiếp tục công việc đúng quy tắc và biết điểm cần xử lý.

Đây là phát biểu rộng: “người tham gia” gồm các nhiệm vụ khác nhau, còn “các kênh” chưa được giới hạn. Nó cần được trao đổi và chia tiếp, chưa đủ để coi là một story nhỏ.

**Kiến trúc giả định cho ví dụ:** có hai kênh K1, K2; một khả năng tạo công việc; một kho bằng chứng đã được xác định về định danh, dữ kiện, cấp đầu và mốc. Chưa coi khả năng mới nào là đã tồn tại nếu chưa được xác minh.

### 5.2. Bốn kết quả nhỏ hơn để xem xét

| Mã | Người dùng/nhiệm vụ | Kết quả giới hạn | Nghĩa vụ không được bỏ |
|---|---|---|---|
| ST-01 | Người gửi qua K1 | Nhận kết quả R1–R4 và, khi đủ điều kiện, công việc được tạo đúng cấp | Tiền, chứng từ, ngưỡng, ánh xạ và bằng chứng thiết yếu |
| ST-02 | Người gửi qua K2 | Cùng nhiệm vụ qua K2, với hợp đồng dữ liệu của kênh đó | Không kế thừa kết luận K1 mà bỏ kiểm tra ánh xạ/đường vào |
| ST-03 | Người theo dõi một phiếu | Tra lại dữ kiện, phiên bản, cấp đầu và các lần sửa của một phiếu trong quyền được giao | Không chỉ hiện cấp hiện tại, không lộ dữ liệu ngoài quyền |
| ST-04 | Người theo dõi tập phiếu | Xem sai cấp lần đầu và trạng thái chờ theo định nghĩa chung | Không trộn hoàn tất, đang mở và chưa xác minh |

ST-03 và ST-04 là những nhiệm vụ khác nhau: trả lời một phiếu đã được xử lý thế nào và trả lời một tập phiếu có những kết quả gì. Mỗi phần có thể có ca và người sử dụng riêng.

Đề chưa cung cấp quyền tra cứu hoặc một kho dữ liệu thật. Những quyền và nguồn đó là điều kiện cần xác nhận trước khi coi các story sẵn sàng. Không tự cho mọi người xem toàn bộ phiếu chỉ để phép thử thuận tiện.

### 5.3. Khi nào cách chia này nghiệm thu riêng được?

Nếu khả năng tạo công việc và kho bằng chứng là nền sẵn có đã được xác minh, ST-01 có thể nghiệm thu qua K1 mà không chờ ST-02 hoặc giao diện báo cáo. ST-02 cũng có thể được xem xét độc lập về kênh trên cùng nền, nếu phần dùng chung cần thiết được tính đủ.

ST-03 có thể nghiệm thu trên bằng chứng đã tồn tại, kể cả các phiếu nguồn hiện có đáp ứng hợp đồng. Không cần chờ ST-04 tạo biểu đồ để người dùng tra một phiếu.

ST-04 có thể nghiệm thu bằng một tập dữ liệu chuẩn đã xác minh, nhưng còn phải chứng minh nối vào nguồn có đủ nghĩa. Một tập giả lập chỉ chứng minh phép tính, không thay việc tích hợp dữ liệu thật.

Nếu kho bằng chứng chưa có và chỉ ST-01 mới tạo ra nó, ST-03/ST-04 còn phụ thuộc vào khả năng mới đó. Có ba hướng rõ ràng:

1. Làm rõ và hoàn thành nền cần thiết trước, ghi là công việc mở đường có đầu ra kiểm chứng được.
2. Đưa đủ phần thu/đối soát dữ liệu vào story đầu có tác động, rồi thừa nhận các story dùng dữ liệu có thứ tự phụ thuộc.
3. Chia lại hoặc gộp các phần quá gắn nhau, thay vì gọi chúng độc lập hoàn toàn.

Không yêu cầu dữ liệu phải được tạo bởi tất cả story kênh mới được tra cứu một phiếu. Nhưng dữ liệu của phiếu được dùng nghiệm thu phải có nguồn, chất lượng và quyền sử dụng đủ rõ.

### 5.4. Task nằm bên trong story

ST-01 có thể cần những task như:

- Làm rõ hợp đồng dữ liệu K1.
- Thiết kế hoặc sửa điều kiện quyết định.
- Ánh xạ kết quả sang công việc.
- Ghi dữ kiện, phiên bản và định danh cần thiết.
- Thực hiện ca kiểm chứng và đối soát tác động.

Các task không tự có thứ tự bắt buộc chỉ vì được liệt kê. Nhóm thực hiện tổ chức cách làm và kiểm tra phụ thuộc. Trong Scrum, Developers chịu trách nhiệm sizing, có thể dùng các kỹ thuật phù hợp với nhóm; BA hỗ trợ làm rõ đầu vào thay vì hứa kích thước thay người thực hiện. [Scrum.org — Sizing Product Backlog Items](https://www.scrum.org/resources/sizing-product-backlog-items)

Một task có thể hoàn thành trước nhưng story vẫn chưa đạt. Báo rõ cả hai trạng thái để không nhầm công sức đã làm với giá trị đã được nghiệm thu.

## 6. Viết story con cùng hợp đồng nghiệm thu

Một thẻ đủ dùng cho bài học:

```text
Mã story và liên kết mục tiêu:
Người/bước nhận giá trị:
Nhu cầu và lợi ích:
Phạm vi đầu vào, kênh, quyền:
Điểm kết thúc có thể quan sát:
Nền sẵn có và phụ thuộc chưa hoàn thành:
Quy tắc bắt buộc:
Ca hoặc ví dụ nghiệm thu:
Bằng chứng đầu vào, đầu ra và tác động:
Dữ liệu cần thu từ lúc thực hiện:
Ngoài phạm vi và cách phân biệt:
Điểm chưa có đáp án:
Điều kiện xem xét lại cách chia:
```

Không phải mẫu tài liệu bắt buộc của Agile hay Scrum. Nó giúp giữ thông tin cần thiết trước khi dùng một nhãn “độc lập”.

### Ví dụ ST-01 được làm rõ

> Là người gửi qua K1 trong phạm vi đã xác định, tôi muốn phiếu nhận đúng kết quả kiểm tra hoặc công việc đúng cấp theo R1–R4, để biết cần sửa/bổ sung hay để người có thẩm quyền tiếp tục xử lý.

**Điểm kết thúc:** tiền sai dừng ở R1; tiền hợp lệ thiếu chứng từ được trả lại trước chọn cấp; đủ điều kiện có công việc đúng cấp, kết quả và bằng chứng liên kết được.

**Nền:** nguồn chứng từ đủ/thiếu, định danh, quyền và khả năng tạo công việc phải được xác minh; phần mới cần thực hiện được đưa vào công sức story.

**Chưa bao phủ:** K2, thay thẩm quyền, xác định danh sách chứng từ thật, báo cáo nâng cao. Vẫn phải ghi đủ dữ kiện thiết yếu để không mất khả năng đối soát.

**Phần cần làm rõ:** trạng thái nguồn chưa xác minh, dữ liệu sai hợp đồng và đường xử lý ngoài phạm vi trước áp dụng tương ứng.

Không tạo đường mặc định “ngoài phạm vi thì trưởng bộ phận”. Nếu chưa có cơ chế phù hợp cho phần bị loại, có thể thử trong môi trường giới hạn để học nhưng chưa kết luận sẵn sàng sử dụng.

### Ba lớp kết luận

- **Đúng yêu cầu cụ thể:** các nhánh và tác động của ST-01 được đối chiếu theo ca.
- **Đủ chất lượng sản phẩm:** đáp ứng căn cứ chất lượng chung của nhóm/tổ chức trong phạm vi áp dụng.
- **Được áp dụng:** có quyền và điều kiện vận hành thực tế.

Tiêu chí nghiệm thu của story không tự thay chuẩn chất lượng chung hay thẩm quyền triển khai. Một chữ “đồng ý” không nói rõ lớp nào đang được xác nhận.


## 7. Nghiệm thu bằng ví dụ có thể phân biệt đúng và sai

Một story nhỏ vẫn cần những ca đủ để phát hiện lỗi của nghĩa vụ đã nhận. Không dùng “nhỏ” làm lý do chỉ thử một ca thuận lợi.

### 7.1. Bộ ca cho định tuyến

| Mã | Tiền, đồng | Chứng từ | Kết quả mong đợi | Không được xảy ra |
|---|---:|---|---|---|
| AC-01 | -1 | Thiếu | Dừng vì tiền không hợp lệ | Xử lý thiếu chứng từ trước, chọn cấp |
| AC-02 | 0 | Đủ | Dừng vì tiền không hợp lệ | Đưa vào định tuyến |
| AC-03 | 1 | Đủ | Trưởng bộ phận | Bỏ phiếu vì tiền nhỏ |
| AC-04 | 19.999.999 | Đủ | Trưởng bộ phận | Chọn giám đốc |
| AC-05 | 20.000.000 | Đủ | Giám đốc | Chọn trưởng bộ phận |
| AC-06 | 20.000.001 | Đủ | Giám đốc | Không có cấp hoặc chọn sai cấp |
| AC-07 | 20.000.000,5 | Đủ | Dừng vì tiền không nguyên | Làm tròn, cắt phần lẻ hoặc chọn cấp |
| AC-08 | 19.000.000 | Thiếu | Trả lại bổ sung trước chọn cấp | Tạo công việc trưởng bộ phận trước trả lại |
| AC-09 | 25.000.000 | Thiếu | Trả lại bổ sung trước chọn cấp | Tạo công việc giám đốc trước trả lại |

Bảng là thiết kế ca học tập, chưa phải kết quả chạy. Số trong payload phải theo hợp đồng; số phần lẻ JSON dùng dấu chấm, không chứa dấu phân cách hàng nghìn.

AC-01 kiểm tra ưu tiên khi tiền sai đồng thời thiếu chứng từ. AC-05 phân biệt dấu bằng ở ngưỡng. AC-07 kiểm tra điều kiện nguyên độc lập với điều kiện dương.

Bộ ca không bao phủ mọi trường hợp dữ liệu, hiệu năng hoặc vận hành. Những hợp đồng khác cần có đáp án và cách kiểm tra tương ứng. Đề không có thời gian phản hồi bắt buộc để tự thêm số giây vào nghiệm thu.

### 7.2. Kết quả và tác động phải khớp

Có thể diễn đạt một ca:

```text
Cho một phiếu 25000000 đồng,
số tiền đã được xác nhận là nguyên dương,
chứng từ MISSING theo dữ liệu thử đã xác minh.

Khi phiếu được xử lý qua kênh thuộc story,
thì kết quả yêu cầu bổ sung,
chưa chọn cấp và chưa tạo công việc duyệt trước trả lại.

Bằng chứng gồm:
  đầu vào thực sự được dùng,
  kết quả thô,
  thứ tự các bước nghiệp vụ hoặc bằng chứng tương đương,
  đối soát công việc theo đúng phiếu/lần chạy.
```

Nếu đã chọn cấp rồi xóa trường cấp ở phản hồi cuối, ca vẫn chưa tuân thủ R2. Nếu mô hình trả giám đốc đúng nhưng bộ tích hợp giao trưởng bộ phận, story đầu-cuối chưa đạt.

Giữ kết quả gốc cùng cách ánh xạ. Một nhãn chuẩn hóa “đạt” không đủ nếu không truy lại được những gì thật sự xảy ra.

### 7.3. Tiêu chí story không thay thế cách quan sát ngoài quyền

Người thử cần quyền và dữ liệu phù hợp để xem bằng chứng. Không tự cho tất cả người gửi quyền đọc mọi phiếu chỉ để ST-03 dễ nghiệm thu.

Nếu chưa có quyền tra cứu được xác nhận, ghi điều kiện còn chờ. Cần phân biệt một thiết kế dự kiến có ích với chức năng đã đủ điều kiện áp dụng.

## 8. Đừng để story báo cáo mất dữ kiện từ story tạo tác động

Có thể để phần trình bày phong phú cho story sau. Những dữ kiện không được ghi ở lần xử lý có thể không thể dựng lại về sau.

### Sai cấp lần đầu

Định nghĩa học tập:

```text
Mẫu số:
  Phiếu có tiền nguyên dương, đủ chứng từ,
  cấp thực tế giao lần đầu đã xác minh.

Tử số:
  Phiếu trong mẫu số có cấp đầu khác R3/R4.

Tỷ lệ sai cấp lần đầu = tử số / mẫu số × 100%.
```

Cần cấp đầu, dữ kiện và lịch sử sau sửa. Chỉ giữ cấp hiện tại sẽ làm lỗi đã sửa biến mất khỏi chỉ số lần đầu.

Báo riêng phiếu đủ điều kiện chưa rõ cấp và vi phạm chọn cấp khi tiền sai/thiếu chứng từ. Không đưa tùy tiện vào mẫu số, cũng không bỏ qua nhóm vi phạm. Không có mẫu số đủ điều kiện thì không báo 0% như bằng chứng không có lỗi.

### Chờ từ giao đến bắt đầu

```text
Khoảng chờ hoàn tất của lần giao đầu
  = lúc người nhận lần đầu bắt đầu - lúc giao lần đầu.
```

Cần nguồn xác minh mốc và trạng thái. Tách khoảng hoàn tất, tuổi chờ mở đã xác nhận tại mốc chốt và nguồn bắt đầu chưa rõ. Không gán thiếu dữ liệu bằng 0; thiếu bản ghi không tự là chưa bắt đầu.

Chờ ở người nhận sai cấp không phải thời gian đến người có đúng thẩm quyền sau sửa. Muốn đo chỉ số sau cần thêm mốc. Chưa có SLA thì không kết luận tuân thủ. Phút chờ không tự là giờ lao động hoặc tiền tiết kiệm.

ST-04 có thể bắt đầu bằng bảng đơn giản nhưng đủ tên chỉ số, tử số/mẫu số, mốc chốt và nhóm chưa rõ. Không cần đợi biểu đồ mới cung cấp giá trị; cũng không được làm biểu đồ đẹp từ dữ liệu bị đổi nghĩa.

### Chứng minh độc lập bằng nguồn đã biết

Để nghiệm thu phần tính của ST-04, có thể dùng dữ liệu chuẩn có đáp án. Để công nhận story nối vào nguồn sử dụng, còn phải đối soát khả năng lấy đúng dữ kiện và lịch sử từ nguồn đó.

Nếu chỉ có tập giả lập, ghi “đã kiểm tra phép tính trên tập này”, không nói “đã đo được chất lượng vận hành”. Nếu nguồn chưa thu cấp đầu, đó là phụ thuộc thật cần giải quyết; không giả vờ ST-04 vẫn hoàn toàn độc lập.

## 9. Những cách chia thường làm mất giá trị độc lập

| Cách chia yếu | Vì sao có vấn đề | Hướng xem lại |
|---|---|---|
| Giao diện / API / cơ sở dữ liệu | Mỗi phần riêng có thể chưa tạo một nhiệm vụ sử dụng | Đưa đủ phần cần thiết vào một kết quả giới hạn; giữ task bên trong |
| Trưởng bộ phận trước, giám đốc sau, không có ranh giới | Hệ thống có thể nhận phiếu ngoài nhánh và chọn sai | Xác định miền cùng đường xử lý hợp lệ, hoặc giữ cả hai nhánh trong phạm vi |
| Ca thuận lợi trước, kiểm tra lỗi sau | Phiên bản đầu có thể tạo tác động trái điều kiện | Giữ kiểm soát cần thiết của nhiệm vụ ngay từ phần tạo tác động |
| Tính kết quả trước, ánh xạ công việc sau, đều gọi đã nghiệm thu | Chưa có bằng chứng đầu-cuối | Nêu rõ đây là task/phép thử hoặc giữ điểm kết thúc hẹp có giá trị riêng |
| Dữ liệu lịch sử làm sau | Không thể tái dựng cấp đầu hoặc mốc đã mất | Ghi dữ kiện thiết yếu từ đầu; chia phần đọc/trình bày sau |
| Một story cho mỗi trường nhập | Chưa rõ nhiệm vụ có ích của từng trường | Nhóm theo một thao tác/kết quả hoàn chỉnh có dữ liệu đủ |
| Một story cho từng ca nghiệm thu | Tiêu chí của cùng nhiệm vụ bị tách thành các phần lệ thuộc | Xem ca nào tạo nhiệm vụ riêng; giữ phần còn lại là tiêu chí |
| Gọi mọi phụ thuộc là nền tảng đã có | Che khoảng trống chưa thực hiện | Xác minh nền, ghi công việc mở đường hoặc chia lại |

Không cấm chia theo từng trường hợp nghiệp vụ. Cần chứng minh trường hợp đó có nhiệm vụ, ranh giới và kết quả riêng, không khiến phần ngoài miền được tự xử lý sai.

Nếu không tìm được cách chia nhỏ hơn mà vẫn đúng, có thể cần làm rõ thiết kế, thử giảm bất định hoặc gộp phần quá gắn nhau. Không bắt buộc tạo một số lượng story theo mẫu rồi bỏ nghĩa vụ để vừa con số.

### Đừng chia chỉ để làm chỉ số hoàn thành đẹp

Một story lớn thành mười story có tiêu chí mơ hồ chưa chứng minh giao giá trị sớm hơn. Nhiều task “xong” nhưng chưa có kết quả kiểm chứng là tiến độ công việc, không phải mười kết quả sử dụng.

Giữ cả thông tin công sức đã làm và phần giá trị còn chưa nghiệm thu. Không đổi tên hoặc loại ca lỗi sau khi thấy kết quả để báo story đã đạt.


## 10. Thực hành: chia lại một story đang chứa nhiều nhiệm vụ

### 10.1. Story và cách chia ban đầu

Story lớn giả lập:

> Là người tham gia duyệt phiếu, tôi muốn gửi qua K1 và K2, biết kết quả, tìm lại căn cứ và xem chất lượng xử lý, để công việc tiếp tục đúng quy tắc.

Đề xuất chia đang cần xem lại:

| Mã nháp | Nội dung |
|---|---|
| N01 | Với vai trò người gửi, tôi muốn có giao diện |
| N02 | Với vai trò hệ thống, tôi muốn có bảng lưu phiếu |
| N03 | Với vai trò người duyệt, tôi muốn phiếu dưới 20 triệu vào trưởng bộ phận; kiểm tra chứng từ làm sau |
| N04 | Với vai trò người duyệt, tôi muốn số tiền lớn hơn 20 triệu vào giám đốc; đúng 20 triệu để mặc định |
| N05 | Với vai trò người theo dõi, tôi muốn báo cáo chỉ dùng cấp hiện tại và coi mốc bắt đầu trống bằng 0 |
| N06 | Với vai trò người gửi K2, tôi muốn dùng lại cấu hình K1, không cần thử đầu vào vì là cùng sản phẩm |

Đây là các câu cố ý viết yếu hoặc sai, chưa phải yêu cầu được chấp nhận.

### 10.2. Nền và dữ liệu cho bài tập

Giả định riêng:

- Có một môi trường thử, định danh phiếu và khả năng tạo công việc mô phỏng.
- Có một nguồn bằng chứng hiện có cho phép truy lại cấp đầu, lịch sử sửa và mốc theo dữ liệu bên dưới.
- Hợp đồng dữ liệu hiện có của nguồn đã xác định nghĩa trường và múi giờ cho bộ mẫu.
- Quyền tra cứu và sử dụng dữ liệu thử có thể được thiết lập theo vai trò của phép thử; quyền vận hành thực tế vẫn cần xác nhận.
- K1 và K2 chưa có bằng chứng tích hợp hoàn chỉnh. Không coi nguồn bằng chứng sẵn có là do một trong hai story kênh chưa làm tạo ra.
- Chưa có công sức, lịch áp dụng hoặc SLA.

Nhờ giả định nguồn sẵn có, có thể thiết kế story tra cứu và story báo cáo nghiệm thu trên nguồn đó mà không phải chờ K1/K2 mới. Những story kết nối vào nguồn cần tính đủ phần kết nối của chúng.

Dữ liệu giả lập, các phiếu độc lập, cùng ngày 15/12/2026, múi giờ `+07:00`; mốc chốt 10:00:

| Phiếu | Tiền, đồng | Chứng từ | Cấp thực tế lần đầu/hành vi | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|---|
| U01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:08 |
| U02 | 20.000.000 | Đủ | Trưởng bộ phận; sau đó sửa sang giám đốc | 09:05 | 09:25 |
| U03 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:42 |
| U04 | 18.000.000 | Đủ | Trưởng bộ phận; xác nhận chưa bắt đầu tại 10:00 | 09:20 | Chưa bắt đầu |
| U05 | 19.000.000 | Đủ | Trưởng bộ phận; nguồn bắt đầu chưa xác minh | 09:30 | Chưa biết |
| U06 | 0 | Thiếu | Dừng ở tiền, chưa chọn cấp | — | — |
| U07 | 25.000.000 | Thiếu | Chọn giám đốc và tạo công việc trước trả bổ sung | — | — |
| U08 | 20.000.000,5 | Đủ | Chọn giám đốc và tạo công việc | — | — |

Bằng chứng và giới hạn:

- Số tiền, chứng từ, cấp đầu và hành vi được nêu đã xác minh trong tình huống.
- U01–U05 kiểm tra tiền và chứng từ trước chọn cấp; U02 sai cấp ở ngưỡng.
- Cấp đầu U05 đã rõ dù mốc bắt đầu chưa rõ.
- U06 dừng trước xử lý chứng từ và chọn cấp. U07/U08 đã thực sự tạo công việc.
- Chưa có mốc người nhận đúng cấp bắt đầu sau sửa U02 hoặc phê duyệt cuối.
- Dấu gạch không có nghĩa chờ 0. Không có dữ liệu công sức hoặc cơ sở quy tiền.
- Đây là nguồn kiểm tra giả lập có cả sai lệch lịch sử, không phải đáp án mà story định tuyến mới phải cố tái tạo.
- Chưa có bằng chứng một story đã được chạy hoặc nghiệm thu trên một sản phẩm thật.

### 10.3. Nhiệm vụ

1. Phân loại N01–N06 thành task, nhu cầu chưa đủ rõ hoặc cách mô tả trái quy tắc.
2. Đề xuất các story con có người dùng, giá trị, phạm vi và điểm kết thúc.
3. Với mỗi story, nêu nền sẵn có, phụ thuộc mới và cách nghiệm thu mà không chờ một story anh em chưa hoàn thành.
4. Nếu thấy không thể độc lập hoàn toàn, ghi rõ và đề xuất đổi chiều chia hoặc gộp.
5. Viết ít nhất ba ca cho một story kênh, gồm tiền không hợp lệ, thiếu chứng từ và đúng ngưỡng.
6. Viết ca tra cứu một phiếu từng sửa cấp và ca báo cáo tập phiếu.
7. Tính chỉ số từ U01–U08, giữ đúng dữ liệu chưa rõ; giải thích vì sao story báo cáo đúng có thể hiển thị sai lệch lịch sử mà vẫn đạt.
8. Nêu điều kiện trước áp dụng thật mà bộ thử giả lập chưa chứng minh.

## 11. Tự đối chiếu: cách chia có căn cứ

### 11.1. Sửa các mục nháp

| Mục | Vấn đề | Hướng sửa |
|---|---|---|
| N01 | Có tầng giao diện, thiếu nhiệm vụ và kết quả | Đưa vào task của story kênh hoặc làm rõ một nhiệm vụ riêng có ích |
| N02 | Là task dữ liệu được viết bằng mẫu story | Liên kết vào kết quả và công việc mở đường, không tự coi là giá trị người dùng |
| N03 | Bỏ điều kiện chứng từ và tiền hợp lệ | Giữ R1–R4 cho phạm vi định tuyến; không tạo tác động trước điều kiện |
| N04 | Sai dấu tại ngưỡng và có mặc định chưa được xác nhận | Đúng 20 triệu thuộc giám đốc khi đủ điều kiện; bỏ đáp án tự đặt |
| N05 | Làm sai nghĩa chỉ số và dữ liệu thiếu | Giữ cấp đầu, lịch sử và ba nhóm chờ |
| N06 | Suy rộng bằng chứng từ kênh này sang kênh khác | Thử hợp đồng, ánh xạ và tác động của K2 trong story tương ứng |

N01/N02 có thể vẫn là công việc cần làm. Không phải task không có giá trị; chúng chưa đủ để nói một nhiệm vụ người dùng đã được đáp ứng riêng.

### 11.2. Bộ story con minh họa

| Story | Phát biểu nhu cầu | Kết thúc nghiệm thu | Độc lập trong giả định bài |
|---|---|---|---|
| S-K1 | Người gửi qua K1 nhận kết quả đúng hoặc công việc đúng cấp để tiếp tục xử lý | Đủ AC-01–AC-09 qua K1, kết quả và công việc khớp, dữ kiện được giữ | Không chờ K2/tra cứu/báo cáo; tính đủ phần nền cần mới cho K1 |
| S-K2 | Người gửi qua K2 có cùng kết quả theo hợp đồng kênh đó | Ca chung qua K2, ánh xạ đúng và không bỏ bước | Không lấy kết quả K1 thay bằng chứng K2; nếu cùng xây một thành phần mới thì ghi phụ thuộc và công sức thật |
| S-TRACE | Người theo dõi tra lại một phiếu theo quyền để biết lần đầu và các thay đổi | Truy được U02 cùng tiền, chứng từ, cấp đầu sai, cấp hiện tại đúng và nguồn | Dùng nguồn bằng chứng đã sẵn có theo đề, không chờ kênh mới tạo phiếu |
| S-METRIC | Người theo dõi xem chất lượng của một tập để biết sai lệch và hồ sơ cần xác minh | Dựng đúng chỉ số U01–U08 và các nhóm, liên kết được tập tạo số | Dùng cùng nguồn sẵn có; tính đủ kết nối/trình bày của story, không chờ S-TRACE viết màn hình |

S-METRIC không cần giao diện tra cứu S-TRACE nếu có một cách đủ để đối soát nguồn trong phạm vi nghiệm thu. S-TRACE cũng không cần báo cáo tổng để trả lời một phiếu. Nếu thiết kế thực tế khiến chúng chia sẻ một phần mới chưa có, ghi rõ và làm phần đó theo phạm vi phù hợp; không tự thừa nhận “độc lập” chỉ bằng lời.

S-K1/S-K2 có thể dùng một thành phần chung, nhưng không nhân đôi công sức của phần dùng chung hoặc coi phần đó đã xong khi chưa xong. Có thể hoàn thành phần mở đường trước, hoặc chọn một thứ tự phụ thuộc rõ thay vì tuyên bố cả hai làm theo mọi thứ tự.

Không có cơ sở từ đề để khẳng định mỗi story vừa một Sprint hoặc một số ngày. Nhóm phải xem công sức và cách làm thực tế; nếu còn quá lớn, trao đổi chiều cắt khác mà vẫn giữ nghĩa vụ.

### 11.3. Ví dụ ca kênh và nguồn lịch sử không có cùng đáp án

Với story kênh mới:

- Tiền 0, thiếu chứng từ: dừng do tiền, chưa chọn cấp.
- Tiền 25 triệu, thiếu chứng từ: trả bổ sung trước chọn cấp/công việc.
- Tiền đúng 20 triệu, đủ chứng từ: giám đốc.
- Tiền 20.000.000,5, đủ chứng từ: không hợp lệ, chưa chọn cấp.

Nguồn U02 giữ một lỗi quá khứ đã sửa. Story tra cứu phải thể hiện **cấp đầu trưởng bộ phận là sai**, cấp hiện tại giám đốc, không xóa lịch sử. Nó không được biến lỗi thành đúng; cũng không nên “sửa” dữ liệu thử để kết quả lịch sử giống đầu ra mới.

Nguồn U07/U08 có các tác động sai đã xảy ra. Story báo cáo đúng phải phát hiện hoặc trình bày sai lệch theo định nghĩa phù hợp; không nhận nghĩa vụ tự sửa công việc thật nếu chưa có quyền và phạm vi.

Đây là sự khác biệt giữa:

1. Nghiệm thu story tạo quyết định mới bằng đáp án đúng.
2. Nghiệm thu story quan sát bằng việc phản ánh đúng dữ liệu cùng sai lệch của nguồn.

Một báo cáo hiển thị lỗi lịch sử đúng nghĩa không vì thế là báo cáo bị lỗi. Ngược lại, che lỗi để có bảng đẹp làm story quan sát không đạt.

### 11.4. Chỉ số báo cáo có thể nghiệm thu

Tập sai cấp lần đầu là U01–U05: 5 phiếu hợp lệ, đủ chứng từ, cấp đầu đã xác minh. U02 sai tại ngưỡng.

```text
Tỷ lệ sai cấp lần đầu = 1/5 × 100% = 20%.

Chờ hoàn tất:
  U01 = 8 phút.
  U02 = 20 phút.
  U03 = 32 phút.
Trung bình = (8 + 20 + 32)/3 = 20 phút.
```

U04 có tuổi chờ mở được xác nhận 40 phút tại 10:00, báo riêng. U05 chưa rõ nguồn bắt đầu; không gán 0 hoặc tự coi đang mở 30 phút. U05 vẫn ở mẫu số sai cấp vì cấp đầu đã rõ.

U06–U08 không thuộc mẫu số đủ điều kiện. U06 đúng nhánh; U07/U08 có vi phạm điều kiện/thứ tự được báo riêng. Không dùng 3/8 để gọi là tỷ lệ sai cấp đã định nghĩa.

Khoảng 20 phút của U02 thuộc người nhận lần đầu, không phải thời gian đến khi giám đốc bắt đầu sau sửa. Chưa đủ dữ liệu cho chỉ số sau, phê duyệt cuối, SLA, tiền hoặc mức cải thiện vận hành.

S-METRIC có thể nghiệm thu bằng việc dựng đúng các kết quả này, giữ nhóm và bằng chứng. Nó không được gọi là đã khắc phục cơ chế tạo lỗi hoặc đã chứng minh mọi dữ liệu tương lai đầy đủ.

### 11.5. Điều kiện còn thiếu trước sử dụng thật

Bộ dữ liệu giả lập không chứng minh:

- Các kênh thật có cùng hợp đồng và không có đường bỏ qua kiểm tra.
- Nguồn chứng từ thật cung cấp đúng trạng thái và xử lý chưa biết đã được xác nhận.
- Quyền tìm kiếm/xuất dữ liệu và truy nguyên đã đúng trong tổ chức.
- Khả năng tạo công việc thật có thể tránh lặp và giữ lịch sử theo phạm vi.
- Chất lượng dữ liệu, trách nhiệm vận hành và quyền khắc phục đã đầy đủ.
- Người dùng thật hoàn thành nhiệm vụ hoặc lợi ích đã xuất hiện.

Cần giữ những điều này như phần xác minh của phạm vi tương ứng. Không gọi bộ mô phỏng thành công là đủ điều kiện áp dụng rộng.

Một kết luận phù hợp:

> Bộ story đề nghị tách hai nhiệm vụ gửi theo kênh và hai nhiệm vụ quan sát một phiếu/tập phiếu. Việc nghiệm thu riêng dựa trên ranh giới, nguồn đã xác minh hoặc phần nền được tính đủ; các phụ thuộc mới phải được ghi lại. Mỗi story định tuyến vẫn giữ R1–R4. Các story quan sát phải phản ánh đúng cả lỗi lịch sử và dữ liệu chưa rõ, chưa nhận nghĩa vụ sửa tác động ngoài quyền.

## 12. Chia lại khi học thêm

Nếu thử K1 cho thấy một trạng thái nguồn chưa có hợp đồng, không tự thêm cấp mặc định. Có thể cần hoạt động làm rõ, thay phạm vi hoặc xem lại điểm kết thúc trước khi tiếp tục.

Nếu S-TRACE không thể lấy cấp đầu vì nguồn thật chỉ còn cấp hiện tại, giả định nền đã bị bác bỏ. Cần bổ sung nguồn, giới hạn kết luận hoặc thiết kế lại; không giữ story “truy nguyên đầy đủ” và chỉ thay ca cho dễ đạt.

Nếu hai story con luôn phải áp dụng cùng lúc để không tạo kết quả sai, cân nhắc gộp hoặc đổi chiều cắt. Nếu một story có nhiều nhiệm vụ riêng với ca độc lập, có thể chia tiếp. Ghi lý do, giá trị mỗi phần và ảnh hưởng công sức.

Không chia sau khi thấy lỗi chỉ để chuyển ca không đạt sang một story tương lai rồi gọi phần còn lại là hoàn thành. Việc đổi phạm vi cần có lý do nghiệp vụ và không làm mất nghĩa vụ đã nhận.


## 13. Hai ví dụ độc lập về giá trị trọn vẹn

### Hoàn tiền có yêu cầu gửi trùng

Dữ kiện độc lập: đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng.

Nếu hai yêu cầu được thực hiện thành công đúng một lần mỗi yêu cầu, tổng hoàn là 500.000 đồng, giá trị còn lại là 400.000 đồng. Không coi bản gửi lại thành yêu cầu mới để có tổng 700.000 đồng.

Một cách chia yếu:

```text
Story 1: tạo khoản hoàn lần đầu.
Story 2: xử lý bản gửi lại về sau.
```

Nếu phạm vi story 1 vẫn có thể nhận bản gửi lại và tạo khoản mới, nó chưa giữ kết quả cần thiết. Có thể giới hạn nhóm đơn hoặc kênh, nhưng nhiệm vụ tạo khoản hoàn vẫn cần kiểm soát bản gửi lại theo hợp đồng trong miền nhận.

Một nhiệm vụ “tra trạng thái một yêu cầu hoàn” có thể có giá trị riêng nếu trả lời đúng đã thực hiện, chưa thực hiện hoặc chưa xác minh được với nguồn đủ rõ. Nó không được phép tự thực hiện lại khoản hoàn để làm rõ trạng thái.

Cần khóa nghiệp vụ được xác nhận, không dùng riêng số tiền vì hai yêu cầu độc lập có thể cùng số tiền. Phản hồi “đã nhận” khác bút toán thực tế. Bài không tự đặt chính sách hoàn tiền hoặc quyền hủy/bù giao dịch.

Nếu chỉ có một phép thử nhận diện khóa trên dữ liệu giả lập, ghi đúng đầu ra học hỏi. Không tuyên bố đã ngăn hoàn trùng trong vận hành khi tác động thực tế chưa được kiểm chứng.

### API giao hàng sai thứ tự, trùng hoặc thất lạc

Dữ kiện độc lập: đối soát theo mã vận đơn và mã sự kiện.

Có thể có nhiệm vụ nhận và lưu bản thô để một bên khác đối soát; nhiệm vụ cập nhật trạng thái nghiệp vụ; nhiệm vụ kiểm tra thiếu/xung đột cho người vận hành. Muốn chia thành story riêng, cần người dùng, điểm kết thúc và giá trị từng nhiệm vụ thực sự rõ.

Không gọi “nhận một HTTP thành công” là đã giữ trạng thái giao hàng đúng. Khi story nhận trách nhiệm cập nhật trạng thái, phải xét quy tắc thứ tự và nhận diện trùng tương ứng.

Cùng mã sự kiện ở vận đơn khác không tự là bản trùng. Bản nhận sau cùng không tự là sự kiện nghiệp vụ mới nhất. Thiếu bản ghi chưa chứng minh hoạt động chưa xảy ra.

Chưa có hợp đồng chuyển trạng thái, nguồn đối soát hoặc thời hạn chờ thì giữ câu hỏi mở. Không tự đặt đáp án hoặc SLA chỉ để một story có đủ tiêu chí trên giấy.

Nếu thông báo khách hàng nằm trong điểm kết thúc, cần bằng chứng không gửi lặp ở nơi tạo thông báo; một thành phần lọc trùng chưa thay bằng chứng toàn tác động.

Hai ví dụ độc lập này không cộng vào chỉ số duyệt phiếu. Chúng minh họa rằng một story nhỏ có thể có ranh giới hẹp, nhưng các kiểm soát cần để kết quả trong ranh giới đó đúng không được bị cắt bỏ.

## 14. Một bản ghi chia story có thể truy lại

Có thể giữ một bảng:

| Mục | Nội dung |
|---|---|
| Story gốc | Nhu cầu, vai trò, giá trị và lý do còn lớn/mơ hồ |
| Chiều chia | Theo kênh, nhiệm vụ, nhóm hoặc cách giới hạn có căn cứ |
| Story con | Người dùng, giá trị riêng, điểm bắt đầu/kết thúc |
| Nghiệm thu | Ca, đáp án, nguồn, tác động và quyền quan sát |
| Nền/phụ thuộc | Điều đã có bằng chứng và phần mới còn cần hoàn thành |
| Nghĩa vụ | Quy tắc và chất lượng không được bỏ |
| Công sức | Task, phần dùng chung và cách tránh tính trùng |
| Giới hạn | Mô phỏng, tích hợp, áp dụng và điều chưa biết |
| Xem lại | Kết quả nào có thể làm cần chia tiếp, gộp hoặc đổi phạm vi |

Trước khi coi cách chia đạt mục tiêu, thử hỏi: nếu chỉ phần này hoàn tất, ai làm được việc gì, làm sao biết đúng, và còn điều gì phải nói rõ? Nếu câu trả lời luôn là “phải đợi các phần khác mới biết”, các mục có thể vẫn là task hoặc còn phụ thuộc chưa được xử lý.

Chia story có ích khi giá trị và bằng chứng xuất hiện sớm hơn mà kết quả vẫn đúng. Mỗi phần cần được gọi đúng mức đã đạt; phần chung, quyền và nghĩa vụ phải được nhìn thấy, để việc nghiệm thu độc lập là một khả năng có căn cứ chứ không chỉ một nhãn trên danh sách.
