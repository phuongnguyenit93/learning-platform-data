# Liên kết dữ liệu, chú thích và quy tắc với hoạt động

Một sơ đồ BPMN có thể thể hiện đúng thứ tự công việc nhưng vẫn chưa đủ để nhóm triển khai hiểu phải xử lý dữ liệu nào. Task **Kiểm tra phiếu** kiểm tra trường gì? Kết quả được chuyển đến đâu? Điều kiện “đủ hồ sơ” dựa trên quy tắc nào? Con số trên báo cáo thời gian chờ được lấy tại những điểm nào?

Business Analyst (BA) cần bổ sung các liên kết dữ liệu, chú thích và tham chiếu quy tắc để trả lời các câu hỏi đó. Mục tiêu là giúp người đọc truy từ hoạt động đến đầu vào, đầu ra và căn cứ nghiệp vụ; không biến mọi chi tiết dữ liệu thành một bước trong luồng điều khiển.

Bài học sử dụng quy trình duyệt phiếu đề nghị chi làm tình huống xuyên suốt. Các trường dữ liệu, mã quy tắc và cấu trúc nhật ký được đề xuất trong bài là quy ước thực hành, không phải kiến trúc hoặc chính sách đã được xác nhận của một doanh nghiệp.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt data object, data store, data association và text annotation trong mô hình BPMN.
- Chỉ rõ đầu vào và đầu ra của một hoạt động mà không nhầm với thứ tự thực hiện.
- Dùng chú thích để giải thích, ghi giả định và nêu câu hỏi còn mở.
- Liên kết hoạt động và điều kiện gateway với quy tắc có mã định danh.
- Phân biệt bước đánh giá quy tắc với bước định tuyến và bước ra quyết định nghiệp vụ.
- Xác định dữ liệu cần ghi nhận để đối chiếu cấp duyệt và đo thời gian chờ.
- Giữ nhất quán giữa sơ đồ, từ điển dữ liệu, bảng quy tắc và ví dụ nghiệm thu.

## 2. Bốn loại liên kết trả lời bốn câu hỏi khác nhau

| Thành phần | Câu hỏi chính | Ví dụ | Không nên hiểu thành |
|---|---|---|---|
| Sequence flow | Công việc nào được thực hiện tiếp theo trong process? | Kiểm tra số tiền → kiểm tra chứng từ khi hợp lệ | Đường truyền nội dung phiếu giữa các cơ sở dữ liệu |
| Data association | Hoạt động sử dụng hoặc tạo dữ liệu nào? | Phiếu đề nghị chi → task Kiểm tra số tiền | Một lệnh bắt đầu task hoặc một lời gọi API |
| Message flow | Participant nào trao đổi thông điệp với participant nào? | Doanh nghiệp gửi yêu cầu đến một đối tác ở pool khác | Đường nối dữ liệu giữa hai lane nội bộ |
| Association tới chú thích | Giải thích này áp dụng cho phần tử nào? | Chú thích ngưỡng tiền gắn với gateway chọn cấp | Một cơ chế cưỡng chế điều kiện hoặc thực thi quy tắc |

Sequence flow điều khiển sự tiến triển của quy trình. Data association diễn đạt quan hệ dữ liệu. Chú thích cung cấp thông tin để người đọc hiểu. Cả ba có thể cùng xuất hiện quanh một hoạt động nhưng không thay thế chức năng của nhau.

Ví dụ, việc nối data object **Phiếu [đủ điều kiện]** đến task **Phân công cấp duyệt** chưa bảo đảm phiếu không hợp lệ sẽ bị chặn. Cần có logic kiểm tra và định tuyến phù hợp trong process. Trạng thái viết trong nhãn dữ liệu giúp diễn đạt ý nghĩa, không tự tạo một cơ chế kiểm soát thực thi.

## 3. Data object: dữ liệu liên quan đến một lần xử lý

### 3.1. Diễn đạt thứ mà hoạt động sử dụng hoặc tạo ra

Data object thể hiện thông tin được sử dụng hoặc tạo ra trong quy trình, thường có ký hiệu tờ giấy với góc gấp. Nó không nhất thiết là một tệp giấy được quét hoặc một tài liệu văn bản. Nó có thể đại diện cho dữ liệu của phiếu, kết quả kiểm tra hoặc một tập thông tin cần cho hoạt động.

Trong quy trình duyệt chi, có thể dùng:

| Data object | Hoạt động sử dụng hoặc tạo | Ý nghĩa |
|---|---|---|
| Phiếu đề nghị chi | Người đề nghị tạo; bước kiểm tra sử dụng | Dữ liệu số tiền và các thông tin gắn với phiếu |
| Bộ chứng từ | Người đề nghị cung cấp; bước kiểm tra chứng từ sử dụng | Tập chứng từ của lần gửi hiện tại |
| Kết quả kiểm tra đầu vào | Các bước kiểm tra tạo | Kết luận số tiền không hợp lệ, thiếu chứng từ hoặc đủ điều kiện |
| Kết quả xác định cấp duyệt | Bước áp dụng quy tắc tạo | Vai trò có trách nhiệm xem xét khi phiếu đã đủ điều kiện |
| Quyết định về phiếu | Cấp duyệt tạo | Kết quả xem xét; không đồng nhất với việc phiếu được phân công |

Một data object không tự nói dữ liệu có được lưu bền vững hay không, nằm ở bảng nào hoặc được trao đổi qua giao thức nào. Những câu hỏi đó cần mức đặc tả phù hợp khác.

### 3.2. Dùng trạng thái để làm rõ ý nghĩa tại từng điểm

Cùng một loại dữ liệu có thể được thể hiện ở những trạng thái khác nhau:

- **Phiếu đề nghị chi [mới gửi]**.
- **Phiếu đề nghị chi [cần sửa số tiền]**.
- **Phiếu đề nghị chi [thiếu chứng từ]**.
- **Phiếu đề nghị chi [đủ điều kiện phân công]**.

Trạng thái nên có nghĩa nghiệp vụ rõ ràng. “Đã kiểm tra” chưa cho biết kết quả kiểm tra là gì. Nếu chỉ có nhãn này, người đọc vẫn không biết có được chuyển sang chọn cấp duyệt hay không.

Cần phân biệt “chưa kiểm tra chứng từ” với “đã kiểm tra và thiếu chứng từ”. Phiếu sai số tiền phải dừng ở kiểm tra số tiền trước; không nên ghi rằng chứng từ đã được đánh giá nếu bước đó chưa thực hiện.

Việc gắn trạng thái vào data object cũng không thay thế mô hình trạng thái hoặc quy tắc chuyển trạng thái đầy đủ. Nếu sản phẩm cần quản lý vòng đời chi tiết, BA phải đặc tả riêng các chuyển đổi được phép và tác nhân tương ứng.

### 3.3. Nhãn giống nhau chưa đủ để xác định cùng dữ liệu

Hai ký hiệu đều ghi **Phiếu đề nghị chi** chưa giải thích chúng có cùng mã phiếu, cùng lần gửi và cùng phiên bản dữ liệu hay không. Khi phiên bản mới làm thay đổi số tiền hoặc chứng từ, việc dùng nhầm bản có thể gây phân công sai.

Trong tài liệu, BA nên làm rõ:

- Khóa xác định phiếu.
- Cách nhận biết lần gửi hoặc phiên bản đang được xử lý.
- Bộ chứng từ thuộc phiên bản nào.
- Kết quả kiểm tra gắn với phiên bản dữ liệu nào.
- Dữ liệu tại thời điểm phân công có được giữ để đối chiếu sau này không.

Đây là yêu cầu về tính nhất quán dữ liệu và khả năng truy vết. Nó chưa quyết định phải xây dựng bao nhiêu bảng hoặc dùng một công nghệ lưu trữ cụ thể.

## 4. Data store: dữ liệu được giữ vượt ra ngoài một phiên quy trình

Data store thể hiện nơi thông tin được lưu giữ để có thể được truy cập hoặc cập nhật ngoài phạm vi tồn tại của một phiên quy trình. Ký hiệu thường là hình trụ. Nó có thể là một kho dữ liệu ở mức logic, không đồng nghĩa với một cơ sở dữ liệu vật lý được chỉ định.

Ví dụ thực hành có thể mô tả:

| Data store giả định | Nội dung logic | Các hoạt động liên quan |
|---|---|---|
| Kho phiếu và chứng từ | Phiếu, phiên bản dữ liệu, tham chiếu chứng từ | Gửi phiếu, đọc kiểm tra, ghi kết quả |
| Nhật ký phân công và xem xét | Cấp được phân công, mốc thời gian, mã phiếu và phiên bản liên quan | Phân công phiếu, bắt đầu xem xét, hoàn tất quyết định |
| Danh mục quy tắc đang áp dụng | Nội dung hoặc tham chiếu phiên bản quy tắc đã được quản lý | Xác định cấp duyệt, tra cứu phục vụ đối chiếu |

Các kho này là cách nhìn logic để thảo luận. Bài học không quy định chúng phải được tách thành ba hệ thống độc lập.

Cần tránh ba suy diễn:

1. Có hình data store không có nghĩa dữ liệu tự được lưu đúng, đầy đủ và theo đúng thứ tự.
2. Có mũi tên ghi dữ liệu không chứng minh giao dịch cơ sở dữ liệu đã có tính nguyên tử hoặc cơ chế chống ghi trùng.
3. Hai hoạt động cùng đọc một kho không làm rõ hoạt động nào chịu trách nhiệm tạo hoặc cập nhật từng trường.

Nếu các thuộc tính đó ảnh hưởng đến yêu cầu, BA cần diễn đạt bằng đặc tả dữ liệu, hành vi ghi nhận và tiêu chí nghiệm thu tương ứng.

## 5. Data association: hướng dữ liệu khác với hướng điều khiển

### 5.1. Liên kết đầu vào và đầu ra

Data association thường được thể hiện bằng đường nét đứt có mũi tên, phân biệt với sequence flow nét liền. Khi mô tả ở mức nghiệp vụ:

- Dữ liệu đi đến hoạt động: hoạt động sử dụng đầu vào đó.
- Liên kết từ hoạt động đến dữ liệu: hoạt động tạo hoặc cập nhật đầu ra đó.
- Liên kết từ data store đến hoạt động: hoạt động đọc thông tin.
- Liên kết từ hoạt động đến data store: hoạt động ghi hoặc cập nhật thông tin.

Khi dùng công cụ hỗ trợ data input, data output và ánh xạ dữ liệu chi tiết, BA cần tuân theo cách biểu diễn tương ứng của công cụ và mức mô hình. Hướng liên kết phải nhất quán với ý nghĩa đọc, tạo hoặc cập nhật.

### 5.2. Ví dụ quanh task kiểm tra số tiền

Task **Kiểm tra số tiền** có thể có:

| Loại liên kết | Nội dung |
|---|---|
| Đầu vào | Phiếu của lần gửi hiện tại, gồm số tiền đầu vào |
| Quy tắc tham chiếu | Số tiền phải là số nguyên dương |
| Đầu ra | Kết quả hợp lệ/không hợp lệ; số tiền đã xác thực nếu hợp lệ |
| Luồng điều khiển sau task | Gateway kiểm tra kết quả để đi tiếp hoặc trả sửa |

Data association nói task dùng dữ liệu số tiền. Sequence flow đưa token đến gateway. Điều kiện gateway sử dụng kết quả đã được tạo. Không kéo một đường data association đến gateway rồi xem như đã thay cho toàn bộ bước kiểm tra và luồng điều khiển.

### 5.3. Dữ liệu không tự kích hoạt hoạt động

Sơ đồ chữ sau minh họa hai lớp quan hệ, **không phải bản vẽ đầy đủ ký pháp BPMN**:

```text
Luồng điều khiển:
Kiểm tra số tiền --> Gateway số tiền hợp lệ?
                         | Có --> Kiểm tra chứng từ
                         | Không --> Trả sửa số tiền

Liên kết dữ liệu quanh bước kiểm tra:
Phiếu của lần gửi hiện tại ..> Kiểm tra số tiền
Kiểm tra số tiền ..> Kết quả kiểm tra số tiền

Chú giải:
-->  dùng để minh họa thứ tự điều khiển trong sơ đồ chữ.
..>  dùng để minh họa quan hệ dữ liệu, không phải tín hiệu khởi chạy.
```

Nếu có hoạt động **Đọc phiếu từ kho**, đó là một công việc có thể cần mô tả khi nó có ý nghĩa với mục tiêu phân tích. Không bắt buộc tạo thêm task “Đọc” cho mọi data association chỉ để làm sơ đồ dài hơn.

### 5.4. Không dùng data association thay giao tiếp giữa participant

Nếu hai bên ở hai pool khác nhau trao đổi thông tin, cần mô tả thông điệp và message flow phù hợp. Việc thông điệp có chứa dữ liệu phiếu không làm data association trở thành đường điều khiển hoặc giao tiếp thay thế giữa hai participant.

Trong cùng pool, data association có thể làm rõ dữ liệu các vai trò sử dụng, còn sequence flow tiếp tục mô tả thứ tự và bàn giao công việc. Khác lane không tự tạo nhu cầu dùng message flow.

## 6. Text annotation: giải thích đúng chỗ, không tạo quy tắc ngầm

Text annotation là phần chú thích văn bản gắn với mô hình, thường thể hiện bằng khung chú thích hở và association đến phần tử liên quan. Association đó không phải sequence flow, không tạo thêm bước thực hiện.

Chú thích hữu ích khi người đọc cần ngữ cảnh ngắn để hiểu một hoạt động, dữ liệu hoặc điều kiện. Có thể dùng các nhãn sau như quy ước tài liệu của nhóm:

| Loại chú thích | Ví dụ | Tác dụng |
|---|---|---|
| Giải thích | “Số tiền tính bằng đồng Việt Nam; điều kiện hợp lệ là số nguyên dương” | Giải nghĩa dữ liệu hoặc thuật ngữ |
| Tham chiếu quy tắc | “Áp dụng BR-03 và BR-04 cho phiếu đã đủ điều kiện” | Chỉ đến đặc tả quy tắc được quản lý |
| Giả định | “Trong mô hình thực hành, kế toán là người kiểm tra và phân công” | Ngăn lựa chọn mô hình bị hiểu là chính sách đã xác nhận |
| Câu hỏi cần làm rõ | “Danh mục chứng từ bắt buộc chưa được cung cấp” | Ghi rõ phần chưa có đủ dữ kiện |
| Giải thích phép đo | “Chờ duyệt tính từ phân công đến thực tế bắt đầu xem xét” | Giữ nhất quán khi đọc báo cáo |

Không ghi một câu hỏi còn mở theo cách khiến nó giống yêu cầu đã chốt. Chẳng hạn, “Có cho phép ủy quyền không?” khác với “Giám đốc được ủy quyền cho người khác”. Tình huống bài học không cung cấp chính sách ủy quyền, nên không được tự chọn một câu trả lời rồi đưa vào luồng.

Chú thích cũng không thay thế điều kiện điều khiển. Nếu chú thích ghi “Thiếu chứng từ phải trả lại” nhưng sequence flow vẫn dẫn thẳng tới phân công, mô hình đang mâu thuẫn. Cần sửa hành vi của luồng, không chỉ thêm một ghi chú để người đọc tự hiểu.

Nếu nội dung quá dài, hãy dùng chú thích ngắn kèm mã hoặc liên kết đến bảng quy tắc, từ điển dữ liệu hay đặc tả hoạt động. Không dán toàn bộ tài liệu yêu cầu vào một annotation.

## 7. Liên kết quy tắc với hoạt động và gateway

### 7.1. Quy tắc, hoạt động và định tuyến là ba phần khác nhau

| Phần | Ví dụ trong duyệt chi |
|---|---|
| Quy tắc | Phiếu đủ điều kiện có số tiền từ 20 triệu đồng thuộc giám đốc |
| Hoạt động đánh giá | Xác định cấp duyệt từ dữ liệu hợp lệ và bảng quy tắc |
| Định tuyến | Gateway chuyển phiếu tới nhánh trưởng bộ phận hoặc giám đốc |
| Hoạt động thực hiện quyết định | Cấp được phân công xem xét và quyết định về phiếu |

Phân công một phiếu cho giám đốc không đồng nghĩa giám đốc đã duyệt đồng ý. Đầu ra **Cấp duyệt theo quy tắc** khác đầu ra **Quyết định về phiếu**.

Tương tự, việc đủ chứng từ chỉ làm phiếu đủ điều kiện được chọn cấp duyệt; nó không tự chứng minh khoản chi được chấp thuận.

### 7.2. Bảng quy tắc cần có phạm vi và kết quả

Dữ kiện bắt buộc của bài thực hành là:

- Kiểm tra số tiền nguyên dương trước.
- Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả lại bổ sung trước khi chọn cấp duyệt.
- Phiếu đủ điều kiện dưới 20.000.000 đồng: trưởng bộ phận duyệt.
- Phiếu đủ điều kiện từ 20.000.000 đồng: giám đốc duyệt.
- Cần đo thời gian chờ và tỷ lệ sai cấp.

Có thể gán các mã sau để truy vết trong tài liệu thực hành:

| Mã | Phạm vi áp dụng | Điều kiện | Kết quả cần thể hiện |
|---|---|---|---|
| BR-01 | Phiếu tại lần gửi hiện tại | Số tiền không phải số nguyên dương | Không được tiếp tục chọn cấp; ghi kết quả số tiền không hợp lệ |
| BR-02 | Phiếu có số tiền hợp lệ | Chứng từ thiếu | Trả bổ sung trước khi chọn hoặc tạo phân công cấp duyệt |
| BR-03 | Phiếu có số tiền hợp lệ và đủ chứng từ | Số tiền < 20.000.000 đồng | Cấp duyệt theo quy tắc là trưởng bộ phận |
| BR-04 | Phiếu có số tiền hợp lệ và đủ chứng từ | Số tiền >= 20.000.000 đồng | Cấp duyệt theo quy tắc là giám đốc |

Mã BR-01 đến BR-04 là quy ước của bài. Khi quản lý thực tế, mỗi quy tắc nên có nguồn, người xác nhận, tình trạng và phiên bản phù hợp. Không tự tạo ngày hiệu lực hoặc tên người phê duyệt khi chưa có dữ liệu.

Danh mục chứng từ bắt buộc không được cung cấp. Vì vậy, bài thực hành sử dụng kết quả “đủ/thiếu” làm dữ liệu đã cho. Không tự đặt thêm yêu cầu hóa đơn, hợp đồng hoặc loại chứng từ cụ thể rồi xem đó là căn cứ bắt buộc.

### 7.3. Hai cách tổ chức việc áp dụng quy tắc

**Cách A — điều kiện được diễn đạt trực tiếp trong luồng.** Sau các bước kiểm tra đầu vào, gateway độc quyền dùng hai điều kiện số tiền < 20.000.000 và số tiền >= 20.000.000. Gắn mã BR-03, BR-04 vào các nhánh hoặc đặc tả liên quan.

Cách này phù hợp khi quy tắc đơn giản, cần đọc ngay trên sơ đồ. Vẫn cần quản lý nội dung quy tắc để tránh ngưỡng trong tài liệu và ngưỡng trong triển khai khác nhau.

**Cách B — đánh giá quy tắc thành kết quả rồi định tuyến.** Một hoạt động **Xác định cấp duyệt** nhận dữ liệu đã đủ điều kiện và trả về vai trò. Gateway đọc kết quả đó để chọn nhánh.

Nếu giải pháp sử dụng cơ chế thực thi quy tắc, hoạt động có thể được mô hình hóa bằng business rule task và liên kết tới quyết định hoặc dịch vụ quy tắc, chẳng hạn một quyết định được đặc tả bằng DMN. Cần đặc tả đầu vào, đầu ra và phiên bản được gọi. Chỉ vẽ business rule task hoặc thêm một đường chú thích chưa tự tạo ra tích hợp thực thi.

Hai cách là những lựa chọn tổ chức mô hình. Không cần áp dụng cả hai như hai lần quyết định độc lập nếu chúng chỉ tính cùng một kết quả. Nếu sơ đồ hiển thị cả bảng quy tắc và điều kiện gateway để giải thích, phải giữ nhất quán và xác định đâu là nguồn quy tắc được quản lý.

Bảng sau minh họa phần xác định cấp, chưa phải một mô hình DMN đầy đủ:

| Điều kiện trước khi đánh giá | Số tiền đã xác thực | Đầu ra cấp duyệt |
|---|---:|---|
| Đủ điều kiện | < 20.000.000 đồng | Trưởng bộ phận |
| Đủ điều kiện | >= 20.000.000 đồng | Giám đốc |

Không gọi phần xác định cấp cho phiếu sai số tiền hoặc thiếu chứng từ rồi dùng một giá trị mặc định để chuyển tiếp. Phiếu đúng 20 triệu nhưng thiếu chứng từ chưa có cấp duyệt được tạo trong lần gửi đó.

## 8. Xây dựng bộ dữ liệu tối thiểu cho quy trình

### 8.1. Phân biệt dữ liệu đầu vào với dữ liệu đã xác thực

Nếu một trường vừa chứa số tiền thô vừa được tuyên bố “luôn là số nguyên dương”, dữ liệu thử có số 0 hoặc số thập phân sẽ khó biểu diễn. BA cần phân biệt giá trị được gửi đến với kết quả sau kiểm tra.

Từ điển sau là một đề xuất logic để thực hành, không phải thiết kế cơ sở dữ liệu bắt buộc:

| Trường/nhóm thông tin | Ý nghĩa | Ràng buộc trong ví dụ |
|---|---|---|
| Mã phiếu | Nhận biết phiếu | Dùng nhất quán khi nối các kết quả và sự kiện |
| Phiên bản hoặc lần gửi | Nhận biết dữ liệu tại lần kiểm tra | Kết quả kiểm tra phải gắn đúng phiên bản |
| Số tiền đầu vào | Giá trị người đề nghị đã gửi | Có thể chứa giá trị không hợp lệ để kiểm tra và phản hồi |
| Số tiền đã xác thực, VND | Số tiền dùng cho ngưỡng duyệt | Chỉ có khi đã xác nhận là số nguyên dương |
| Kết quả kiểm tra số tiền | Hợp lệ hoặc không hợp lệ | Không làm tròn hay thay thế giá trị để đánh dấu hợp lệ |
| Kết quả kiểm tra chứng từ | Chưa kiểm tra, thiếu hoặc đủ | “Chưa kiểm tra” khác “thiếu” |
| Kết quả đầu vào | Số tiền không hợp lệ, thiếu chứng từ hoặc đủ điều kiện | Tạo theo đúng thứ tự kiểm tra |
| Cấp duyệt theo quy tắc | Trưởng bộ phận hoặc giám đốc | Chưa tạo khi đầu vào chưa đủ điều kiện |
| Cấp phân công lần đầu | Vai trò thực tế nhận lần phân công đầu | Giữ để đối chiếu, kể cả sau này sửa phân công |
| Các dấu thời gian | Phân công, bắt đầu xem xét, hoàn tất quyết định | Không dùng mốc hoàn tất thay cho mốc bắt đầu |
| Tham chiếu quy tắc đã áp dụng | Nhận biết phiên bản quy tắc dùng khi xử lý | Phục vụ giải thích kết quả tại thời điểm đó |

Cách lưu kiểu dữ liệu cụ thể, định dạng thời gian và hợp đồng nhận đầu vào cần được quyết định trong đặc tả triển khai. Không giả định rằng mọi chuỗi ký tự có thể được tự động diễn giải thành số tiền theo một cách duy nhất.

### 8.2. Bảng liên kết hoạt động — dữ liệu — quy tắc

Theo giả định thực hành, người đề nghị gửi phiếu và kế toán tiếp nhận kiểm tra, phân công. Phiếu sai số tiền được trả sửa rồi kiểm tra lại; phiếu thiếu chứng từ được bổ sung rồi kiểm tra lại từ đầu. Các giả định này chỉ làm rõ luồng ví dụ, không bổ sung chính sách tổ chức.

| Mã hoạt động | Hoạt động | Đầu vào chính | Đầu ra chính | Quy tắc hoặc ghi chú |
|---|---|---|---|---|
| A01 | Lập và gửi phiếu | Dữ liệu người đề nghị, chứng từ hiện có | Phiếu của lần gửi hiện tại | Chưa kết luận đủ điều kiện |
| A02 | Kiểm tra số tiền | Số tiền đầu vào | Kết quả số tiền; giá trị đã xác thực nếu hợp lệ | BR-01 |
| A03 | Kiểm tra chứng từ | Phiếu có số tiền hợp lệ, bộ chứng từ tương ứng | Kết quả đủ/thiếu | BR-02; chỉ sau khi số tiền hợp lệ |
| A04 | Trả phiếu để bổ sung | Phiếu thiếu chứng từ, kết quả kiểm tra | Yêu cầu bổ sung gắn với phiếu | Không tạo cấp duyệt |
| A05 | Xác định cấp duyệt | Phiếu đủ điều kiện, số tiền đã xác thực | Cấp duyệt theo quy tắc | BR-03, BR-04 |
| A06 | Phân công phiếu | Mã phiếu, phiên bản, cấp duyệt đã xác định | Cấp thực tế và sự kiện phân công | Ghi thời điểm, giữ lần phân công đầu |
| A07 | Xem xét và quyết định phiếu | Phiếu và chứng từ đã được phân công | Quyết định, mốc bắt đầu và hoàn tất | Phân công không phải chấp thuận |

Bảng này bổ sung cho BPMN. Nó giúp tránh một data object quá chung chung tên **Hồ sơ** được nối với mọi task nhưng không rõ mỗi task thật sự cần phần nào.

### 8.3. Ví dụ hồ sơ thiếu chứng từ tại đúng ngưỡng

Xét phiếu thực hành **PC-020**, lần gửi 1:

```json
{
  "ma_phieu": "PC-020",
  "lan_gui": 1,
  "so_tien_dau_vao": 20000000,
  "ket_qua_so_tien": "HOP_LE",
  "so_tien_da_xac_thuc_vnd": 20000000,
  "ket_qua_chung_tu": "THIEU",
  "ket_qua_dau_vao": "THIEU_CHUNG_TU",
  "cap_duyet_theo_quy_tac": null,
  "cap_duyet_phan_cong": null
}
```

Tên trường và giá trị mã hóa là quy ước ví dụ. Giá trị null của hai trường cấp duyệt diễn đạt “chưa chọn/chưa phân công”, không phải một cấp duyệt đặc biệt.

Hoạt động tiếp theo là trả bổ sung. Không điền sẵn “GIAM_DOC” chỉ vì số tiền bằng 20 triệu. Sau khi bổ sung và gửi lại, phải gắn kết quả mới với lần gửi mới; chỉ khi số tiền hợp lệ và chứng từ đủ mới xác định cấp giám đốc.

Nếu một phiếu có số tiền đầu vào 19.500.000,5 đồng, đầu ra kiểm tra phải là số tiền không hợp lệ. Không tạo trường số tiền đã xác thực bằng cách làm tròn và không tiếp tục chọn cấp.

## 9. Giữ đúng dữ liệu tại thời điểm ra kết quả

Một lỗi khó thấy là dùng dữ liệu mới nhất để giải thích một quyết định cũ mà không kiểm tra phiên bản.

Ví dụ phân tích độc lập: nhật ký cho biết lần phân công đầu dựa trên phiên bản có số tiền 19.000.000 đồng, đủ chứng từ, được phân cho trưởng bộ phận. Một phiên bản dữ liệu về sau có số tiền 21.000.000 đồng. Không thể chỉ nhìn giá trị mới nhất rồi kết luận lần phân công đầu là sai cấp.

Để đánh giá lần phân công đầu, cần dữ liệu và quy tắc áp dụng tại lần đó. Ví dụ này không quy định người dùng có quyền sửa số tiền sau khi phân công hay cách doanh nghiệp xử lý thay đổi; những chính sách đó phải được khảo sát riêng.

Có thể tổ chức một bản ghi sự kiện logic gồm:

- Mã phiếu và phiên bản/lần gửi liên quan.
- Loại sự kiện, chẳng hạn phân công hoặc bắt đầu xem xét.
- Thời điểm sự kiện.
- Vai trò thực tế và vai trò theo quy tắc nếu cần đối chiếu.
- Tham chiếu kết quả kiểm tra đầu vào.
- Tham chiếu quy tắc đã sử dụng.

Chưa cần thể hiện mọi trường này trên sơ đồ tổng quan. Có thể gắn một data object **Sự kiện phân công** với task và tham chiếu đến đặc tả cấu trúc dữ liệu. Cách này giữ sơ đồ dễ đọc nhưng vẫn cung cấp thông tin cho triển khai và nghiệm thu.

## 10. Dữ liệu phục vụ đo thời gian chờ và tỷ lệ sai cấp

Bài thực hành dùng các quy ước:

```text
Thời gian chờ tại hàng đợi duyệt
  = Thời điểm thực tế bắt đầu xem xét
    − Thời điểm phân công/đưa phiếu vào hàng đợi duyệt

Tỷ lệ sai cấp
  = Số phiếu đủ điều kiện bị phân công sai ở lần phân công đầu
    / Số phiếu đủ điều kiện đã có lần phân công đầu
    × 100%
```

“Đủ điều kiện” nghĩa là số tiền nguyên dương và đủ chứng từ. Cấp đúng phải được xác định từ số tiền, tình trạng chứng từ và quy tắc tại thời điểm phân công liên quan.

| Tình huống dữ liệu | Cách diễn đạt đúng |
|---|---|
| Đã phân công, chưa bắt đầu tại thời điểm chốt | Báo đang chờ và tuổi hàng đợi; chưa có khoảng chờ kết thúc |
| Đã bắt đầu, thiếu mốc bắt đầu | Báo thiếu dữ liệu, không coi là chưa bắt đầu |
| Có mốc hoàn tất nhưng không có mốc bắt đầu | Không thay mốc bắt đầu bằng mốc hoàn tất để tính thời gian chờ |
| Thiếu chứng từ nhưng đã phân công | Lỗi kiểm soát đầu vào riêng; không vào mẫu số tỷ lệ sai cấp đã định nghĩa |
| Đã sửa cấp sau khi lần đầu sai | Vẫn giữ lỗi sai cấp lần đầu để báo cáo |
| Mẫu số tỷ lệ bằng 0 | Tỷ lệ chưa xác định, không ghi 0% |

Thời gian chuẩn bị hoặc bổ sung chứng từ không thuộc thời gian chờ hàng đợi duyệt ở trên. Nếu cần đánh giá, ghi một phép đo riêng. Chú thích về phép đo nên gắn với các điểm ghi nhận liên quan, đồng thời có đặc tả công thức và phạm vi báo cáo.

Khi thiết kế dữ liệu thời gian thực tế, BA còn cần xác nhận múi giờ, giờ lịch hay giờ làm việc và cách đồng bộ nguồn thời gian nếu có nhiều hệ thống. Bài thực hành bên dưới dùng các thời điểm trong cùng ngày và giờ lịch để không tạo thêm giả định.

## 11. Giữ sơ đồ dễ đọc và tài liệu nhất quán

Không cần đưa toàn bộ từ điển dữ liệu lên một trang BPMN. Có thể tổ chức theo ba mức:

| Mức tài liệu | Nội dung chính |
|---|---|
| Sơ đồ tổng quan | Hoạt động, gateway quan trọng, các data object chính và chú thích ngắn |
| Đặc tả hoạt động | Vai trò, đầu vào, đầu ra, điều kiện trước/sau, tham chiếu quy tắc |
| Tài liệu dữ liệu và quy tắc | Trường, kiểu và đơn vị, trạng thái, bảng quy tắc, phiên bản, ví dụ kiểm tra |

Một thay đổi ngưỡng tiền, nếu được nghiệp vụ xác nhận trong tương lai, có thể ảnh hưởng bảng quy tắc, điều kiện gateway, ví dụ nghiệm thu và báo cáo đối chiếu. Liên kết bằng mã giúp nhận diện những chỗ cần cập nhật. Bài hiện tại vẫn giữ đúng ngưỡng 20.000.000 đồng đã cho.

Các lỗi thường gặp:

| Lỗi | Hệ quả | Cách điều chỉnh |
|---|---|---|
| Dùng data association thay sequence flow | Không rõ task nào thực hiện trước | Tách quan hệ dữ liệu khỏi điều khiển |
| Ghi trạng thái [đủ điều kiện] nhưng bỏ kiểm tra | Nhãn dữ liệu bị hiểu như cơ chế kiểm soát | Mô tả task kiểm tra và nhánh ngăn đầu vào không hợp lệ |
| Ghi quy tắc chỉ trong annotation | Người đọc khó biết quy tắc được áp dụng ở đâu | Gắn mã với hoạt động và điều kiện cụ thể |
| Tên dữ liệu đều là “Hồ sơ” | Không rõ từng task sử dụng hoặc tạo thông tin nào | Đặt tên theo đối tượng, kết quả và trạng thái |
| Kết quả kiểm tra không gắn lần gửi | Có thể dùng kết quả cũ cho dữ liệu mới | Xác định phiên bản và phạm vi kết quả |
| Dùng dữ liệu hiện tại để kết luận lỗi quá khứ | Đánh giá sai lần phân công đầu | Giữ dữ liệu hoặc tham chiếu đủ để tái hiện thời điểm liên quan |
| Có data store nhưng không rõ ai ghi | Khó xác định trách nhiệm ghi nhận | Mô tả hoạt động tạo/cập nhật và kết quả |
| Gộp cấp duyệt với quyết định chấp thuận | Tưởng phiếu được đồng ý ngay khi phân công | Dùng hai khái niệm và hai kết quả riêng |
| Chú thích giả định không được đánh dấu | Lựa chọn thực hành trở thành chính sách ngầm | Ghi rõ giả định và phần cần xác nhận |

## 12. Thực hành

Phần này chỉ chứa đề bài. Hãy tự hoàn thành trước khi đọc phần tự đối chiếu.

### Bài 1. Bổ sung dữ liệu cho luồng duyệt chi

Dùng các quy tắc bắt buộc trong mục 7.2 và các giả định trách nhiệm ở mục 8.2.

Yêu cầu:

1. Liệt kê đầu vào và đầu ra của Kiểm tra số tiền, Kiểm tra chứng từ, Xác định cấp duyệt và Phân công phiếu.
2. Chọn ít nhất ba data object và một data store logic để bổ sung vào mô hình.
3. Mô tả hướng đọc/ghi của từng liên kết dữ liệu.
4. Gắn BR-01 đến BR-04 với hoạt động hoặc điều kiện phù hợp.
5. Viết một annotation giải thích quy tắc, một annotation giả định và một câu hỏi còn mở.
6. Giải thích vì sao annotation “thiếu chứng từ phải bổ sung” chưa đủ để ngăn phân công sớm.

Không cần chọn sản phẩm cơ sở dữ liệu, phần mềm BPMN hoặc công cụ thực thi quy tắc.

### Bài 2. Kiểm tra tính nhất quán của các bản ghi

Mỗi hàng là một trường hợp độc lập tại lần gửi hiện tại. Giá trị “Đủ/Thiếu” là dữ kiện hồ sơ đã cho; không cần tự định nghĩa danh mục chứng từ.

| Mã | Số tiền đầu vào, đồng | Kết quả số tiền đang được ghi | Chứng từ | Cấp duyệt đang được ghi |
|---|---:|---|---|---|
| D01 | 0 | Hợp lệ | Đủ | Trưởng bộ phận |
| D02 | 19.500.000,5 | Hợp lệ sau làm tròn | Đủ | Trưởng bộ phận |
| D03 | 19.999.999 | Hợp lệ | Đủ | Trưởng bộ phận |
| D04 | 20.000.000 | Hợp lệ | Đủ | Trưởng bộ phận |
| D05 | 20.000.000 | Hợp lệ | Thiếu | Giám đốc |

Với mỗi hàng, nêu trường hoặc kết quả sai, dữ liệu cần biểu diễn đúng và hoạt động tiếp theo. Phân biệt lỗi đầu vào, lỗi thứ tự kiểm soát và lỗi chọn cấp.

### Bài 3. Dữ liệu để tính báo cáo

Các phiếu đều có mã và phiên bản được xác định. Số tiền trong bảng là số tiền tại lần phân công đầu. Các thời điểm cùng một ngày, theo giờ lịch; chốt báo cáo lúc **10:00**.

| Mã | Số tiền, đồng | Chứng từ tại lúc phân công | Cấp phân công lần đầu | Lúc phân công | Tình trạng bắt đầu xem xét |
|---|---:|---|---|---|---|
| H01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | Bắt đầu 09:10 |
| H02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | Bắt đầu 09:25 |
| H03 | 25.000.000 | Đủ | Giám đốc | 09:10 | Chưa bắt đầu tại 10:00 |
| H04 | 20.000.000 | Thiếu | Giám đốc | 09:15 | Chưa bắt đầu tại 10:00 |
| H05 | 21.000.000 | Đủ | Giám đốc | 09:20 | Đã bắt đầu nhưng thiếu thời điểm |

Yêu cầu:

1. Xác định nhóm đủ điều kiện đã phân công, phiếu sai cấp và tỷ lệ sai cấp.
2. Tính thời gian chờ quan sát đủ hai mốc và trung bình trên đúng tập có dữ liệu.
3. Báo riêng đang chờ, lỗi kiểm soát đầu vào và thiếu thời điểm.
4. Chỉ ra dữ liệu cần bổ sung để có thể đánh giá H05 về thời gian chờ.
5. Giải thích vì sao phải giữ số tiền và kết quả chứng từ tại lần phân công đầu, thay vì chỉ đọc trạng thái mới nhất của phiếu.

## 13. Tự đối chiếu

### Đối chiếu Bài 1

Một phương án phù hợp sử dụng các data object **Phiếu của lần gửi hiện tại**, **Bộ chứng từ**, **Kết quả kiểm tra đầu vào** và **Kết quả xác định cấp duyệt**. Một data store logic có thể là **Kho phiếu và chứng từ**; có thể bổ sung **Nhật ký phân công và xem xét** nếu mô hình cần làm rõ nơi giữ sự kiện báo cáo.

| Hoạt động | Đầu vào | Đầu ra |
|---|---|---|
| Kiểm tra số tiền | Số tiền đầu vào của đúng phiên bản phiếu | Kết quả hợp lệ/không hợp lệ; số tiền đã xác thực nếu hợp lệ |
| Kiểm tra chứng từ | Phiếu đã qua kiểm tra số tiền, bộ chứng từ tương ứng | Kết quả đủ/thiếu |
| Xác định cấp duyệt | Phiếu đủ điều kiện và số tiền đã xác thực | Trưởng bộ phận hoặc giám đốc theo quy tắc |
| Phân công phiếu | Mã và phiên bản phiếu, cấp đã xác định | Vai trò thực nhận và sự kiện phân công có thời điểm |

Liên kết đọc đi từ dữ liệu hoặc kho đến hoạt động; liên kết đầu ra đi từ hoạt động đến dữ liệu hoặc kho phù hợp. Các đường đó không thay thế sequence flow giữa hoạt động và gateway.

BR-01 gắn với Kiểm tra số tiền và nhánh xử lý không hợp lệ. BR-02 gắn với Kiểm tra chứng từ và nhánh trả bổ sung. BR-03, BR-04 gắn với Xác định cấp duyệt hoặc các điều kiện phân nhánh tương ứng trong cách tổ chức được chọn.

Ví dụ annotation:

- Giải thích: “BR-04 bao gồm số tiền bằng đúng 20.000.000 đồng; chỉ áp dụng khi đầu vào đủ điều kiện.”
- Giả định: “Trong bài thực hành, kế toán tiếp nhận là người kiểm tra và phân công.”
- Câu hỏi: “Danh mục chứng từ bắt buộc cần được nghiệp vụ xác nhận gồm những gì?”

Annotation không thực thi việc chặn. Muốn ngăn phân công sớm, luồng phải đưa phiếu thiếu chứng từ sang bổ sung và chỉ cho kết quả đủ điều kiện đi đến chọn cấp.

### Đối chiếu Bài 2

| Mã | Kết luận | Biểu diễn và xử lý đúng |
|---|---|---|
| D01 | Số 0 không phải số nguyên dương; kết quả hợp lệ và cấp duyệt đều sai | Ghi số tiền không hợp lệ, không tạo cấp; trả sửa theo giả định thực hành |
| D02 | Không được làm tròn để vượt kiểm tra | Giữ giá trị đầu vào, ghi không hợp lệ, không tạo số tiền đã xác thực bằng cách làm tròn; chưa chọn cấp |
| D03 | Nhất quán với dữ kiện | Phiếu đủ điều kiện, trưởng bộ phận là cấp đúng |
| D04 | Sai cấp | Phiếu đủ điều kiện đúng 20 triệu phải thuộc giám đốc |
| D05 | Sai thứ tự kiểm soát | Số tiền hợp lệ nhưng thiếu chứng từ; chưa tạo cấp hoặc phân công giám đốc, phải trả bổ sung |

D01 và D02 phản ánh việc xử lý sai dữ liệu số tiền; nếu đã tạo phân công thì còn có lỗi vượt kiểm soát đầu vào. D04 là lỗi chọn cấp trên phiếu đủ điều kiện. D05 không được coi là một phân công hợp lệ chỉ vì tên cấp phù hợp ngưỡng tiền sau khi hồ sơ đủ.

### Đối chiếu Bài 3

H01, H02, H03 và H05 là bốn phiếu đủ điều kiện đã có lần phân công đầu. H02 bị sai cấp vì đúng 20.000.000 đồng phải thuộc giám đốc:

```text
Tỷ lệ sai cấp = 1 / 4 × 100% = 25%
```

H04 thiếu chứng từ tại lúc phân công nên là một lỗi kiểm soát đầu vào riêng. Không đưa H04 vào tử số hoặc mẫu số tỷ lệ sai cấp theo quy ước bài học.

Hai khoảng chờ có đủ mốc của nhóm đủ điều kiện:

| Phiếu | Phép tính | Thời gian chờ |
|---|---|---:|
| H01 | 09:10 − 09:00 | 10 phút |
| H02 | 09:25 − 09:05 | 20 phút |

Trung bình trên đúng hai phiếu này là **15 phút**. Cần báo số lượng quan sát là 2; không diễn đạt đây là trung bình đầy đủ của cả bốn phiếu đủ điều kiện.

H03 đang chờ tại 10:00, tuổi hàng đợi **50 phút**. Chưa có khoảng chờ kết thúc để đưa vào trung bình. H05 đã bắt đầu nhưng thiếu mốc bắt đầu, nên báo một trường hợp thiếu dữ liệu; cần bổ sung thời điểm thực tế bắt đầu xem xét, không dùng thời điểm hoàn tất thay thế. H04 tiếp tục được báo riêng ở lỗi đầu vào.

Giữ dữ liệu tại lần phân công đầu giúp xác định đúng tính đủ điều kiện và cấp tương ứng khi quyết định được tạo. Trạng thái mới nhất có thể đã được bổ sung, sửa hoặc thay đổi; dùng nó thay dữ liệu lịch sử có thể che lỗi ban đầu hoặc tạo ra kết luận sai.

## 14. Hoàn thiện hồ sơ phân tích

Một mô hình có liên kết dữ liệu tốt giúp người đọc lần theo được chuỗi: hoạt động nào nhận dữ liệu, áp dụng căn cứ nào, tạo kết quả gì và kết quả đó dẫn đến đường xử lý nào. Chú thích giải thích đúng chỗ; bảng quy tắc làm rõ điều kiện; từ điển dữ liệu giữ thống nhất ý nghĩa trường và đơn vị.

Khi chuyển sang đặc tả và nghiệm thu, BA có thể lấy trực tiếp các tình huống biên từ chuỗi này: số tiền bằng 0, số có phần thập phân, đúng 20 triệu, thiếu chứng từ và thay đổi dữ liệu giữa các lần gửi. Nhóm triển khai có căn cứ xử lý, còn nhóm kiểm tra có thể đối chiếu hành vi với dữ liệu và quy tắc cụ thể.
