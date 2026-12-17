# Liên kết yêu cầu, quyết định và ca kiểm thử trên công cụ quản lý backlog

## Mục tiêu bài học

Trong Business Analysis, công cụ quản lý backlog không chỉ là nơi giao việc cho lập trình viên. Nó cần giúp cả nhóm trả lời được: **Vì sao phải làm? Ai đã chốt quy tắc? Phần mềm nào thực hiện quy tắc đó? Bằng chứng nào cho thấy kết quả đúng?**

Sau bài học, bạn có thể:

- Thiết kế chuỗi truy vết hai chiều từ nhu cầu đến yêu cầu, quyết định, công việc triển khai và kết quả kiểm thử.
- Gắn ca kiểm thử vào đúng tiêu chí chấp nhận, không chỉ gắn chung vào một story.
- Quản lý phiên bản, thay đổi và bằng chứng nghiệm thu mà không làm mất lịch sử.
- Phát hiện yêu cầu chưa được kiểm thử, quyết định chưa được hiện thực hóa và kết quả kiểm thử đã lỗi thời.

Bài dùng cách tổ chức trung lập với sản phẩm. Tên loại bản ghi, tên trường và quan hệ dưới đây là mẫu thiết kế; nhóm có thể ánh xạ sang công cụ đang dùng. Không cần có tiện ích quản lý kiểm thử mới làm được việc này: một backlog kết hợp kho tài liệu và bảng ca kiểm thử có ID ổn định cũng có thể tạo chuỗi truy vết.

## 1. Truy vết khác với đính kèm đường dẫn

Một story có liên kết đến tài liệu đặc tả chưa chắc đã truy vết được. Nếu tài liệu dài, không có phiên bản và không chỉ ra đoạn nào áp dụng, người đọc vẫn không biết điều kiện nào phải được kiểm chứng.

Một liên kết có ích phải thể hiện đủ ba điều:

1. **Đối tượng:** liên kết đến yêu cầu, quyết định hoặc ca kiểm thử nào?
2. **Ý nghĩa:** đối tượng này triển khai, kiểm chứng, thay thế hay bị chặn bởi đối tượng kia?
3. **Phạm vi hiệu lực:** liên kết áp dụng cho phiên bản, tiêu chí và bản phát hành nào?

Ví dụ, “ST-12 liên quan đến TC-08” còn mơ hồ. “TC-08 phiên bản 2 kiểm chứng AC-03 của ST-12 phiên bản 3, chạy trên build B-17” có thể dùng để ra quyết định nghiệm thu.

Truy vết hai chiều nghĩa là đi được cả hai hướng:

- Từ yêu cầu: tìm được quyết định làm cơ sở, công việc triển khai và bằng chứng kiểm thử.
- Từ lỗi hoặc ca kiểm thử: tìm được tiêu chí đang bị vi phạm, quy tắc liên quan và người có quyền giải thích hoặc chốt thay đổi.

Không phải mọi bản ghi đều cần nối trực tiếp với mọi bản ghi khác. Một đồ thị quá dày gây khó bảo trì. Chọn một đường liên kết chuẩn đủ để đi từ đầu đến cuối, rồi bổ sung liên kết trực tiếp khi nó phục vụ một câu hỏi cụ thể.

## 2. Mô hình bản ghi tối thiểu

| Loại bản ghi | Trả lời câu hỏi | Nội dung tối thiểu |
|---|---|---|
| Nhu cầu hoặc mục tiêu | Vì sao thay đổi? | Vấn đề, kết quả mong muốn, chủ sở hữu, cách đo |
| Yêu cầu hoặc story | Hệ thống phải làm gì? | ID, phạm vi, tiêu chí chấp nhận, ưu tiên, phiên bản |
| Quy tắc nghiệp vụ | Điều kiện và kết quả nào phải được giữ? | Đầu vào, điều kiện, đầu ra, thứ tự áp dụng, nguồn |
| Nhật ký quyết định | Ai đã chọn cách xử lý và vì sao? | Vấn đề, lựa chọn, lý do, người chốt, ngày hiệu lực, trạng thái |
| Công việc triển khai | Ai thực hiện phần nào? | Liên kết yêu cầu, người phụ trách, trạng thái, phiên bản phần mềm |
| Ca kiểm thử | Làm cách nào kiểm chứng? | Tiền điều kiện, dữ liệu, bước, kết quả mong đợi, tiêu chí được kiểm chứng |
| Lần chạy kiểm thử | Thực tế đã xảy ra gì? | Ca và phiên bản, build, môi trường, kết quả, bằng chứng, người chạy |
| Lỗi | Điều gì không khớp? | Mong đợi, thực tế, cách tái hiện, mức ảnh hưởng, lần chạy phát hiện |
| Bản phát hành hoặc mốc nghiệm thu | Chấp nhận tập thay đổi nào? | Phạm vi chốt, phiên bản yêu cầu, kết quả kiểm thử, lỗi còn mở, người duyệt |

**Ca kiểm thử và lần chạy là hai thứ khác nhau.** Một ca có thể được chạy nhiều lần. Không đổi một ô “Fail” thành “Pass” rồi xóa mất lần thất bại cũ. Ca mô tả phép kiểm; lần chạy ghi lại bằng chứng cho một hoàn cảnh cụ thể.

**Quyết định nghiệp vụ và nhật ký quyết định cũng khác nhau.** Một bảng DMN mô tả logic ra kết quả cho từng bộ đầu vào. Nhật ký quyết định ghi lý do chọn ngưỡng, thứ tự hoặc cách diễn giải đó. Có thể liên kết chúng, nhưng không dùng cuộc thảo luận trong bình luận thay cho bảng quy tắc đã được chốt.

### Bộ quan hệ nên thống nhất

| Quan hệ đọc theo một hướng | Ý nghĩa |
|---|---|
| Yêu cầu “đáp ứng” mục tiêu | Yêu cầu đóng góp vào mục tiêu nào |
| Yêu cầu “áp dụng” quy tắc | Logic nghiệp vụ nào chi phối yêu cầu |
| Quyết định “chốt” quy tắc hoặc yêu cầu | Cơ sở đã được người có thẩm quyền xác nhận |
| Công việc “triển khai” yêu cầu | Đầu việc nào hiện thực hóa yêu cầu |
| Ca kiểm thử “kiểm chứng” tiêu chí | Điều kiện cụ thể nào được kiểm tra |
| Lần chạy “thực thi” ca kiểm thử | Kết quả thuộc ca, phiên bản và build nào |
| Lỗi “được phát hiện bởi” lần chạy | Bằng chứng nào cho thấy sai lệch |
| Quyết định mới “thay thế” quyết định cũ | Quy tắc nào còn hiệu lực |

Nếu công cụ chỉ hỗ trợ quan hệ chung như “liên quan”, hãy bổ sung loại quan hệ trong bảng truy vết hoặc trường tùy chỉnh. Không dựa vào việc hai bản ghi có cùng nhãn để suy ra quan hệ kiểm chứng.

## 3. Tình huống xuyên suốt: định tuyến phiếu đề nghị chi

Dùng dữ liệu giả lập sau cho toàn bộ ví dụ và bài thực hành trong bài:

1. Trước tiên, kiểm tra số tiền phải là **số nguyên dương**, đơn vị đồng.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng: giám đốc duyệt.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Trong phạm vi bài, số tiền đã được tiếp nhận dưới dạng giá trị số. Thiếu giá trị, không phải kiểu số, bằng không, âm hoặc có phần lẻ đều không hợp lệ. Quy tắc chuyển đổi chuỗi nhập liệu, định dạng dấu phân cách và quy đổi ngoại tệ nằm ngoài phạm vi. Trạng thái chứng từ được đầu vào giả lập cung cấp là “đủ” hoặc “thiếu”; việc xác minh tính xác thực của chứng từ chưa được mô hình hóa.

### 3.1. Tạo cấu trúc yêu cầu nhỏ nhưng không làm mất quy tắc

| ID | Nội dung | Tiêu chí chấp nhận chính |
|---|---|---|
| OBJ-01 | Giảm việc phiếu đi sai cấp, theo dõi được thời gian chờ | Có dữ liệu đo nhất quán, truy được phiếu sai |
| REQ-01 | Kiểm tra số tiền trước các bước nghiệp vụ tiếp theo | AC-01: giá trị không hợp lệ bị báo lỗi, chưa định tuyến |
| REQ-02 | Trả phiếu hợp lệ còn thiếu chứng từ | AC-02: trả bổ sung, không gán cấp duyệt |
| REQ-03 | Chọn đúng cấp cho phiếu hợp lệ, đủ chứng từ | AC-03a: dưới ngưỡng về trưởng bộ phận; AC-03b: từ ngưỡng về giám đốc |
| REQ-04 | Ghi sự kiện và tính chỉ số định tuyến | AC-04a: đo được chờ; AC-04b: xác định đúng tỷ lệ sai cấp |

Bốn yêu cầu đều đáp ứng OBJ-01. Không tách REQ-01 khỏi REQ-02 rồi cho phép hai nhóm tùy chọn thứ tự. Yêu cầu và ca tích hợp phải ghi rõ ràng rằng **kiểm tra tiền đi trước kiểm tra chứng từ, kiểm tra chứng từ đi trước định tuyến**.

Một biểu diễn quy tắc đủ dùng cho ví dụ:

| Quy tắc | Điều kiện | Kết quả | Có chọn cấp duyệt? |
|---|---|---|---|
| BR-01 | Số tiền không hợp lệ | Báo lỗi số tiền | Không |
| BR-02 | Số tiền hợp lệ và thiếu chứng từ | Trả bổ sung chứng từ | Không |
| BR-03 | Số tiền hợp lệ, đủ chứng từ, nhỏ hơn 20.000.000 | Gán trưởng bộ phận | Có |
| BR-04 | Số tiền hợp lệ, đủ chứng từ, lớn hơn hoặc bằng 20.000.000 | Gán giám đốc | Có |

Các điều kiện được viết để không chồng lấn. Ký hiệu “từ 20 triệu” bao gồm đúng 20.000.000; không được thay bằng “trên 20 triệu”.

Nếu dùng BPMN, liên kết tới phiên bản và hoạt động kiểm tra hoặc định tuyến tương ứng. Nếu dùng DMN, liên kết tới phiên bản quyết định và mã quy tắc tương ứng. ID yêu cầu vẫn là điểm nối ổn định, không thay toàn bộ chuỗi truy vết bằng một ảnh sơ đồ.

### 3.2. Nhật ký quyết định có cấu trúc

Một bản ghi quyết định cần ngắn nhưng đủ bối cảnh. Ví dụ sau là giả lập đã được chốt cho bài thực hành:

| Trường | Giá trị mẫu |
|---|---|
| ID | DEC-01, phiên bản 1 |
| Vấn đề | Phiếu có nhiều vấn đề phải được xử lý theo thứ tự nào? Điểm biên thuộc cấp nào? |
| Nội dung đã chốt | Kiểm tra tiền; sau đó chứng từ; cuối cùng định tuyến. Đúng 20.000.000 thuộc giám đốc |
| Cơ sở | Bộ quy tắc nghiệp vụ của tình huống |
| Người chốt | Chủ quy trình phê duyệt trong tình huống giả lập |
| Trạng thái | Đã chấp thuận |
| Hiệu lực | Baseline BL-01 của bản phát hành REL-01 |
| Liên kết | Chốt BR-01 đến BR-04; là cơ sở cho REQ-01 đến REQ-03 |

Một quyết định khác, DEC-02, chốt **định nghĩa đo lường giả lập** ở mục tiếp theo. Tách nó ra vì thay định nghĩa chỉ số không nhất thiết làm thay đổi ngưỡng cấp duyệt.

Trong dự án thật, BA tổ chức thông tin và làm rõ tác động; BA không tự biến một giả định thành quyết định đã được người có thẩm quyền phê duyệt. Quyết định còn chờ duyệt phải được hiển thị đúng trạng thái và chặn các bước phụ thuộc nếu chưa đủ cơ sở.

### 3.3. Gắn định nghĩa chỉ số vào yêu cầu

Để REQ-04 kiểm thử được, DEC-02 chốt cách đo cho bài này:

- Một lượt định tuyến có ID duy nhất. Chỉ tạo lượt khi phiếu hợp lệ và đủ chứng từ.
- Thời gian chờ của một lượt bằng thời điểm bắt đầu xem xét trừ thời điểm vào hàng đợi cấp duyệt, tính bằng phút theo cùng múi giờ. Đây là thời gian trôi qua, không phải giờ làm việc.
- Lượt chưa bắt đầu xem xét có thời gian chờ hoàn tất là rỗng, không ghi bằng 0. Theo dõi riêng số lượt còn chờ.
- Tỷ lệ sai cấp = số lượt có cấp được gán khác cấp kỳ vọng theo quy tắc hiệu lực tại thời điểm định tuyến / tổng lượt định tuyến trong phạm vi báo cáo.
- Phiếu lỗi tiền và phiếu trả bổ sung chưa định tuyến không nằm trong mẫu số. Bản ghi trùng cùng ID lượt không được đếm hai lần.

Trong ví dụ này, mỗi phiếu đủ điều kiện chỉ có một lượt định tuyến; chuyển cấp lại và nhiều vòng phê duyệt nằm ngoài phạm vi. Nếu dự án có các trường hợp đó, phải chốt cách tính bổ sung thay vì âm thầm áp dụng công thức này.

Dữ liệu tối thiểu cần lưu gồm mã phiếu, mã lượt, thời điểm định tuyến, phiên bản quy tắc, số tiền, trạng thái chứng từ, cấp kỳ vọng, cấp thực tế và thời điểm bắt đầu xem xét. Lưu phiên bản quy tắc để không đánh giá một lượt cũ bằng chính sách mới.

## 4. Biến liên kết thành bằng chứng kiểm chứng

### 4.1. Ma trận truy vết mẫu

| Yêu cầu và tiêu chí | Quy tắc, quyết định | Công việc triển khai | Ca kiểm thử |
|---|---|---|---|
| REQ-01 / AC-01 | BR-01, DEC-01 | TASK-01: kiểm tra đầu vào | TC-01, TC-02 |
| REQ-02 / AC-02 | BR-02, DEC-01 | TASK-02: trả bổ sung | TC-03 |
| REQ-03 / AC-03a | BR-03, DEC-01 | TASK-03: định tuyến | TC-04 |
| REQ-03 / AC-03b | BR-04, DEC-01 | TASK-03: định tuyến | TC-05, TC-06 |
| REQ-04 / AC-04a | DEC-02 | TASK-04: ghi sự kiện, tính chỉ số | TC-07 |
| REQ-04 / AC-04b | BR-03, BR-04, DEC-02 | TASK-04: ghi sự kiện, tính chỉ số | TC-08 |

Ma trận là một góc nhìn của các liên kết, không nhất thiết là một tài liệu phải nhập lại bằng tay. Nếu duy trì cả bảng và công cụ, cần xác định nguồn chính và người cập nhật để tránh hai nguồn nói khác nhau.

### 4.2. Bộ ca kiểm thử mẫu

Tất cả các ca dưới đây dùng BL-01. TC-02 là một ca tham số hóa: mỗi giá trị đầu vào phải có kết quả chạy riêng.

| ID | Dữ liệu hoặc điều kiện | Kết quả mong đợi |
|---|---|---|
| TC-01 | Số tiền 0, thiếu chứng từ | Báo lỗi tiền; chưa chuyển sang trả bổ sung; không có cấp duyệt |
| TC-02 | Lần lượt: thiếu số tiền, giá trị không phải số, -1, 1,5 đồng; chứng từ đủ | Mỗi lần đều báo lỗi tiền; không định tuyến |
| TC-03 | 20.000.000 đồng, thiếu chứng từ | Trả bổ sung; không gán giám đốc hoặc trưởng bộ phận |
| TC-04 | 19.999.999 đồng, đủ chứng từ | Gán trưởng bộ phận |
| TC-05 | 20.000.000 đồng, đủ chứng từ | Gán giám đốc |
| TC-06 | 20.000.001 đồng, đủ chứng từ | Gán giám đốc |
| TC-07 | Tập sự kiện đo thời gian bên dưới | Chờ hoàn tất lần lượt 30, 60, 15 phút; bình quân 35 phút |
| TC-08 | Cùng tập dữ liệu, có một lượt sai cấp | Tỷ lệ sai cấp 1/3, xấp xỉ 33,33%; không đếm trùng lượt |

TC-01 kiểm tra thứ tự ưu tiên khi tiền và chứng từ cùng có vấn đề. TC-03 kiểm tra rằng ngưỡng tiền không được dùng để chọn cấp trước khi hồ sơ đầy đủ. Chỉ có TC-04 đến TC-06 thì chưa chứng minh được hai điều này.

Bổ sung dữ liệu giả lập cho TC-07 và TC-08, tất cả trong cùng một ngày và múi giờ:

| Mã lượt | Số tiền | Chứng từ | Vào hàng đợi | Bắt đầu xem xét | Cấp thực tế |
|---|---:|---|---|---|---|
| RT-01 | 19.999.999 | Đủ | 08:00 | 08:30 | Giám đốc |
| RT-02 | 20.000.000 | Đủ | 08:00 | 09:00 | Giám đốc |
| RT-03 | 12.000.000 | Đủ | 08:15 | 08:30 | Trưởng bộ phận |

Cấp kỳ vọng của RT-01 là trưởng bộ phận, nên RT-01 sai cấp. Hai lượt còn lại đúng. Giả sử dữ liệu đầu vào báo cáo còn chứa một bản sao của RT-02 với cùng ID và hai phiếu chưa định tuyến: một phiếu tiền 0 và một phiếu 20.000.000 thiếu chứng từ. Kết quả vẫn là ba lượt định tuyến, không phải sáu.

Dữ liệu đo lường trên cố ý chứa một lượt sai để kiểm chứng báo cáo, không phải đầu ra đúng của chức năng định tuyến. Báo cáo trả đúng 33,33% có thể làm TC-08 đạt, nhưng không có nghĩa định tuyến sai ở RT-01 đã được chấp nhận.

### 4.3. Ghi lần chạy và lỗi mà không đánh tráo trạng thái

Ví dụ lịch sử cho TC-05:

| Lần chạy | Phiên bản ca | Build | Thực tế | Kết quả |
|---|---|---|---|---|
| RUN-01 | TC-05 v1 | B-01 | Gán trưởng bộ phận ở mức 20.000.000 | Fail, mở BUG-01 |
| RUN-02 | TC-05 v1 | B-02 | Gán giám đốc | Pass, liên kết lần kiểm lại BUG-01 |

BUG-01 liên kết đến RUN-01 và REQ-03 / AC-03b. Ghi rõ mong đợi là giám đốc theo BR-04 và DEC-01. Không thay đổi quy tắc để hợp thức hóa lỗi cài đặt.

Sau khi sửa lỗi, chạy lại TC-05 và các ca hồi quy có khả năng bị ảnh hưởng, đặc biệt TC-03, TC-04 và TC-06. TC-05 đạt một mình không chứng minh nhánh dưới ngưỡng hoặc nhánh thiếu chứng từ vẫn đúng. RUN-01 phải còn trong lịch sử; dashboard có thể hiển thị kết quả hiện hành theo quy ước đã chốt.

## 5. Quy trình thao tác trên công cụ backlog

### Bước 1: Chốt quy ước trước khi nhập hàng loạt

Thống nhất ID, loại bản ghi, tên quan hệ, trường phiên bản, người sở hữu và trạng thái. Với nhóm nhỏ, không cần tạo một loại bản ghi riêng cho mọi khái niệm; có thể đặt tiêu chí trong yêu cầu và nhật ký quyết định trong kho tài liệu. Điều kiện là vẫn có ID và liên kết chính xác.

Ví dụ trường bắt buộc của story:

- Mục tiêu hoặc nhu cầu nguồn.
- Tiêu chí chấp nhận có mã.
- Quy tắc và quyết định hiệu lực.
- Người chịu trách nhiệm làm rõ.
- Phiên bản hoặc baseline.
- Ca kiểm thử liên quan và bản phát hành dự kiến.

Phân biệt người sửa bản ghi với người có quyền chốt nghiệp vụ. Lịch sử công cụ cho biết ai sửa, nhưng tự nó không chứng minh người đó có thẩm quyền phê duyệt.

### Bước 2: Nhập yêu cầu và quyết định, rồi kiểm tra quan hệ

Tạo OBJ-01, REQ-01 đến REQ-04, DEC-01 và DEC-02. Đưa BR-01 đến BR-04 vào nguồn quy tắc có ID. Mở từng yêu cầu và đi ngược về mục tiêu, đi sang quyết định, rồi quay lại được từ quyết định.

Không để “xem cuộc họp tuần trước” là nguồn duy nhất. Ghi kết luận đã chốt, tham chiếu nguồn xác nhận nếu có, và chỉ chia sẻ trong phạm vi người được quyền xem.

### Bước 3: Tách đầu việc kỹ thuật khỏi cam kết nghiệp vụ

TASK-01 đến TASK-04 là cách triển khai. “Hoàn thành TASK-03” không đồng nghĩa REQ-03 đạt. Yêu cầu chỉ được xem là có bằng chứng đáp ứng khi các tiêu chí liên quan đã được kiểm tra trên phiên bản thích hợp.

Một đầu việc có thể triển khai nhiều yêu cầu; một yêu cầu có thể cần nhiều đầu việc. Không ép quan hệ một-một nếu thực tế không như vậy.

### Bước 4: Gắn ca vào tiêu chí trước khi chạy

QA và BA rà soát dữ liệu, kết quả mong đợi, điểm biên và trường hợp âm. Người phát triển phản biện khả năng quan sát kết quả: có thể xác nhận “chưa gán cấp duyệt” bằng giao diện, dữ liệu hay sự kiện nào?

Nếu kết quả mong đợi còn tranh cãi, mở vấn đề làm rõ hoặc quyết định chờ duyệt. Không ghi ca kiểm thử theo cách phần mềm hiện đang hoạt động chỉ để tất cả ca đều xanh.

### Bước 5: Lưu bằng chứng theo lần chạy

Một lần chạy tối thiểu cần ca và phiên bản, build, môi trường, thời điểm, dữ liệu thử, thực tế và kết luận. Khi đính kèm ảnh, log hoặc kết quả truy vấn, ghi rõ chúng minh chứng điều gì. Không đưa dữ liệu thật nhạy cảm vào backlog nếu chưa có quyền và biện pháp bảo vệ phù hợp.

Nếu dùng bảng bên ngoài, mỗi lần chạy có ID riêng; trong backlog dẫn thẳng đến bản ghi hoặc vùng có ID đó. Không chỉ dẫn đến thư mục chung tên “kết quả test”.

### Bước 6: Chốt nghiệm thu bằng một ảnh chụp phạm vi

Baseline là tập phiên bản đã thống nhất tại một mốc. Ghi baseline yêu cầu, bộ ca, build, kết quả và lỗi còn mở vào REL-01. Người nghiệm thu nhìn vào tập bằng chứng này, không chỉ cột “Done”.

Một điều kiện hoàn tất mẫu cho bài thực hành:

- Mọi tiêu chí trong phạm vi có ca kiểm thử phù hợp và đã được rà soát.
- Tất cả ca bắt buộc có kết quả đạt còn hiệu lực trên build nghiệm thu.
- Không còn lỗi chặn nghiệm thu; các ngoại lệ khác có người có thẩm quyền chấp thuận và lý do.
- Các quyết định chi phối phạm vi đã được chốt; liên kết và bằng chứng truy cập được.
- Định nghĩa chỉ số và sự kiện nguồn đã được kiểm chứng.

Đây là quy ước của nhóm cho tình huống, không phải trạng thái mặc định mà mọi công cụ tự bảo đảm.

## 6. Khi yêu cầu thay đổi: truy vết để tìm tác động

Giả sử có đề xuất nâng ngưỡng duyệt từ 20.000.000 lên 30.000.000 đồng. Đây chỉ là **đề xuất thay đổi**, không thay thế dữ kiện gốc của bài.

Không sửa ngay DEC-01 và kỳ vọng của TC-05. Thực hiện theo chuỗi:

1. Tạo CR-01, ghi lý do, phạm vi, người đề xuất và trạng thái chờ duyệt.
2. Đi từ BR-03, BR-04 tới REQ-03, TASK-03, các ca biên và báo cáo REQ-04.
3. Đánh giá cả hành vi và dữ liệu: khi nào chính sách mới có hiệu lực, phiếu đang chờ áp dụng phiên bản nào, báo cáo lịch sử dùng quy tắc nào?
4. Nếu được duyệt, tạo quyết định mới DEC-03 thay thế phần ngưỡng của DEC-01. Giữ nguyên lịch sử và chỉ rõ phần thứ tự kiểm tra vẫn hiệu lực.
5. Tăng phiên bản các yêu cầu, quy tắc và ca thực sự thay đổi; bổ sung ca sát ngưỡng mới.
6. Đánh dấu kết quả cũ có khả năng không còn hiệu lực đối với baseline mới và lập kế hoạch kiểm thử lại.

Theo đề xuất này, ca 20.000.000 sẽ cần kỳ vọng mới là trưởng bộ phận sau thời điểm chính sách mới có hiệu lực. Kết quả “giám đốc” trên baseline cũ vẫn có thể đúng với chính sách cũ. Không tô đỏ toàn bộ dữ liệu lịch sử bằng chính sách mới.

Nếu công cụ có chức năng đánh dấu liên kết đáng nghi khi nguồn thay đổi, hãy dùng nó như tín hiệu rà soát, không coi đó là phân tích tác động tự động đầy đủ. Người phụ trách vẫn phải xác nhận phần nào cần sửa và kiểm thử lại.

## 7. Những báo cáo BA nên dùng để phát hiện lỗ hổng

### 7.1. Không đồng nhất độ phủ với chất lượng

Độ phủ tiêu chí = số tiêu chí có ít nhất một ca phù hợp / tổng tiêu chí trong phạm vi.

Trong bộ yêu cầu mẫu có sáu tiêu chí: AC-01, AC-02, AC-03a, AC-03b, AC-04a và AC-04b. Nếu mỗi tiêu chí đều có ca, độ phủ liên kết là 6/6. Nhưng nếu chưa chạy ca hoặc có lỗi ở điểm biên, chưa thể kết luận nghiệm thu đạt.

Tách riêng ít nhất ba góc nhìn:

- **Độ phủ liên kết:** tiêu chí đã có ca kiểm chứng chưa?
- **Tình trạng thực thi:** ca bắt buộc đã được chạy, bị chặn hay chưa chạy?
- **Bằng chứng hiện hành:** kết quả đạt có còn đúng với baseline và build cần nghiệm thu không?

Một ca liên kết đến nhiều tiêu chí chỉ được tính cho những tiêu chí nó thật sự kiểm chứng. Có liên kết nhưng thiếu dữ liệu hoặc kết quả mong đợi tương ứng vẫn là lỗ hổng.

### 7.2. Danh sách ngoại lệ hữu ích hơn một con số xanh

Thiết kế các góc nhìn hoặc truy vấn tương đương:

~~~text
Yêu cầu trong REL-01 chưa có quyết định bắt buộc đã chốt
Tiêu chí trong BL-01 chưa có ca kiểm thử phù hợp
Ca bắt buộc chưa có lần chạy trên build nghiệm thu
Ca có nguồn yêu cầu đổi phiên bản sau lần rà soát gần nhất
Kết quả Fail hoặc Blocked chưa được xử lý
Lỗi chặn nghiệm thu còn mở
Quyết định đã bị thay thế nhưng vẫn được yêu cầu hiện hành sử dụng
Bằng chứng có liên kết hỏng hoặc người nghiệm thu không có quyền xem
~~~

Đây là mô tả logic truy vấn, không phải cú pháp của một sản phẩm cụ thể. Khi triển khai, kiểm tra ngữ nghĩa các trạng thái và phép lọc của công cụ đang dùng.

Quy ước “kết quả hiện hành” cần tính cả phiên bản ca, phiên bản yêu cầu, môi trường và build. Không chọn đơn giản “lần Pass gần nhất” vì nó có thể thuộc build cũ; cũng không chọn lần chạy mới nhất ở một môi trường không thuộc phạm vi nghiệm thu.

## 8. Bài thực hành: dựng một chuỗi truy vết có lỗi điểm biên

### Đề bài

Bạn là BA phụ trách REL-01 của quy trình đề nghị chi. Chỉ dùng quy tắc và dữ liệu giả lập ở mục 3 và mục 4; không giả định có thêm cấp duyệt.

Hãy tạo trong công cụ backlog hoặc bảng có liên kết:

1. OBJ-01, bốn yêu cầu với sáu tiêu chí, hai quyết định và bốn đầu việc triển khai.
2. Các ca TC-01 đến TC-08, liên kết đúng tiêu chí và nguồn quy tắc.
3. RUN-01 cho TC-05 trên B-01 với thực tế “gán trưởng bộ phận”.
4. BUG-01 và các liên kết để đi từ lỗi về quy tắc, người chốt, yêu cầu và đầu việc.
5. RUN-02 trên B-02 với thực tế “gán giám đốc”, giữ nguyên RUN-01. Lập danh sách ca hồi quy cần chạy; chưa có kết quả thì ghi “chưa chạy”, không tự điền Pass.
6. Một góc nhìn cho biết REL-01 có thể nghiệm thu ngay chưa, còn thiếu bằng chứng nào.
7. Một ghi chú tác động của CR-01 đề xuất ngưỡng 30.000.000, nhưng không áp dụng đề xuất vào BL-01.

Sản phẩm nộp gồm bảng hoặc các bản ghi có ID, sơ đồ quan hệ hoặc ma trận, hai lần chạy, một lỗi và kết luận nghiệm thu ngắn. Nếu chỉ dùng bảng, vẫn phải phân biệt ca kiểm thử với lần chạy và giữ được lịch sử.

### Tự đối chiếu

- Từ BUG-01 phải tìm được RUN-01 → TC-05 → REQ-03 / AC-03b → BR-04 và DEC-01; đồng thời tìm được TASK-03.
- TC-01 phải báo lỗi tiền trước; TC-03 phải trả bổ sung và không gán cấp. Không chấp nhận “thiếu chứng từ nhưng vẫn gán sẵn giám đốc”.
- TC-04 thuộc trưởng bộ phận; TC-05 và TC-06 thuộc giám đốc.
- TC-07 có bình quân chờ (30 + 60 + 15) / 3 = 35 phút. TC-08 có một lượt sai trên ba lượt duy nhất, xấp xỉ 33,33%.
- RUN-01 vẫn là Fail trên B-01; RUN-02 là Pass trên B-02. Việc có RUN-02 không tự làm các ca khác đạt.
- Không thể nghiệm thu ngay chỉ với dữ kiện hai lần chạy. Các ca bắt buộc còn lại chưa có bằng chứng đạt trên build nghiệm thu, đặc biệt bộ hồi quy sau sửa lỗi.
- CR-01 còn là đề xuất. BL-01 vẫn dùng ngưỡng 20.000.000; chỉ khi có phê duyệt mới tạo baseline mới và kỳ vọng mới.
- Độ phủ liên kết đầy đủ không thay thế việc rà soát chất lượng ca, thực thi và xử lý lỗi.

## 9. Lỗi thường gặp và cách phòng tránh

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ liên kết ca với epic lớn | Không biết tiêu chí nào đã được kiểm chứng | Gắn đến yêu cầu và mã tiêu chí |
| Quyết định nằm trong bình luận dài | Người sau không tìm thấy bản chốt | Tạo bản ghi kết luận, hiệu lực và người chốt |
| Ghi đè yêu cầu hoặc ca cũ | Không giải thích được kết quả lịch sử | Dùng phiên bản, baseline và quan hệ thay thế |
| Đổi kết quả mong đợi theo phần mềm lỗi | Làm sai lệch chuẩn nghiệm thu | Dẫn về quy tắc được chốt, mở lỗi hoặc yêu cầu thay đổi |
| Xem “task xong” là “yêu cầu đạt” | Bỏ sót bằng chứng nghiệp vụ | Tách trạng thái triển khai, kiểm thử và nghiệm thu |
| Chỉ kiểm tra hai phía mà bỏ đúng ngưỡng | Sai cấp ở 20.000.000 | Có ca tại điểm biên và sát hai phía |
| Đếm mọi phiếu vào tỷ lệ sai cấp | Chỉ số bị pha loãng bởi phiếu chưa đủ điều kiện | Dùng mẫu số lượt định tuyến đã định nghĩa |
| Chỉ đính kèm ảnh, không ghi build | Không biết bằng chứng còn dùng được không | Ghi đầy đủ bối cảnh lần chạy |
| Dán URL nhưng người duyệt không mở được | Đến lúc nghiệm thu mới phát hiện thiếu bằng chứng | Kiểm tra quyền và liên kết trước mốc chốt |

## Kết luận

Một backlog có thể giao việc tốt nhưng vẫn không đủ để chứng minh thay đổi đáp ứng nhu cầu. Chuỗi truy vết hữu ích phải nối được **mục tiêu → yêu cầu và quy tắc đã chốt → triển khai → ca kiểm thử → lần chạy và lỗi → quyết định nghiệm thu**.

Giữ ID ổn định, quan hệ có nghĩa, phiên bản rõ ràng và bằng chứng còn hiệu lực. Khi một quy tắc đổi hoặc một ca thất bại, chính chuỗi này giúp BA biết phải hỏi ai, sửa đâu, kiểm thử lại điều gì và chưa nên nghiệm thu vì lý do nào.
