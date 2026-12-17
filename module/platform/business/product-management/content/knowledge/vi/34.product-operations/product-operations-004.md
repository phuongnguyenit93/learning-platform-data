# Quản lý kho nghiên cứu, tài liệu và khả năng tìm lại insight

> **Trọng tâm bài học:** thiết kế và vận hành kho để người khác tìm được bằng chứng phù hợp, hiểu giới hạn và nối được insight với quyết định sản phẩm. **Nguyên tắc cốt lõi:** giữ đường truy nguyên, ngữ cảnh và quyền truy cập xuyên suốt vòng đời; nhiều tài liệu hoặc nhiều bản tóm tắt không đồng nghĩa có nhiều nguồn độc lập.

## Mục tiêu học tập

Trong vận hành sản phẩm, một kết quả nghiên cứu chỉ tạo ra giá trị lâu dài khi người khác có thể tìm thấy, hiểu đúng và sử dụng nó cho quyết định tiếp theo. Việc lưu bản ghi phỏng vấn vào một thư mục chưa bảo đảm điều đó. Nhóm cần biết nghiên cứu trả lời câu hỏi nào, bằng chứng còn phù hợp với ai, giới hạn ở đâu và quyết định nào đã dựa trên kết quả ấy.

Sau bài học này, bạn có thể:

- Thiết kế kho nghiên cứu và tài liệu theo các câu hỏi ra quyết định, thay vì chỉ theo tên dự án hoặc người tạo.
- Phân biệt dữ liệu gốc, quan sát, insight, giả thuyết và quyết định sản phẩm.
- Xây dựng metadata, hệ thống nhãn và quan hệ giữa các tài liệu để người khác tìm lại được bằng chứng.
- Vận hành quá trình tiếp nhận, tổng hợp, xuất bản, tái sử dụng, cập nhật và lưu trữ tài liệu.
- Kiểm tra chất lượng truy xuất, tính phù hợp của insight và quyền truy cập trước khi dùng cho ưu tiên tính năng, lộ trình hoặc ra mắt.

Các ví dụ trong bài dùng **LịchNhóm**, một sản phẩm quản lý lịch làm việc giả định. Mọi người tham gia, dữ kiện và chỉ tiêu minh họa đều được tạo cho mục đích học tập, không phải kết quả nghiên cứu thị trường.

## 1. Kho nghiên cứu phải giúp một quyết định diễn ra tốt hơn

### 1.1. Vấn đề thường gặp

Một nhóm chuẩn bị cải tiến chức năng đổi ca. PM nhớ rằng quý trước đã có nghiên cứu về chủ đề này nhưng không biết bản nào là bản cuối. Nhà thiết kế tìm được một ảnh chụp bảng ghi chú, không có liên kết tới nguồn. Người phụ trách bán hàng đưa ra ba yêu cầu từ khách hàng lớn. Nhóm cuối cùng phỏng vấn lại gần như cùng một câu hỏi, rồi đưa vào lộ trình một giải pháp đã từng bị loại vì không phù hợp với nhân viên làm ca.

Trong tình huống này, nhóm không thiếu tài liệu. Nhóm thiếu khả năng kết nối tài liệu với ngữ cảnh và quyết định.

Một kho có ích phải giúp người sử dụng trả lời được năm câu hỏi:

1. **Đã biết gì?** Có nghiên cứu, dữ liệu hành vi hoặc phản hồi nào liên quan?
2. **Biết từ đâu?** Ai được quan sát, bằng phương pháp nào, trong hoàn cảnh nào?
3. **Có thể tin đến đâu?** Bằng chứng trực tiếp hay suy diễn; giới hạn và phản chứng là gì?
4. **Còn áp dụng được không?** Sản phẩm, phân khúc hoặc quy trình đã thay đổi chưa?
5. **Đã làm gì với hiểu biết ấy?** Quyết định nào được đưa ra và sau đó học thêm điều gì?

### 1.2. Phân biệt các loại không gian tài liệu

| Thành phần | Vai trò chính | Ví dụ | Không nên bị hiểu nhầm thành |
|---|---|---|---|
| Kho nghiên cứu | Lưu và kết nối câu hỏi, bằng chứng, kết quả tổng hợp | Nghiên cứu quy trình đổi ca, insight về trạng thái chờ duyệt | Danh sách yêu cầu tính năng đã được chấp thuận |
| Kho tri thức sản phẩm | Giúp đội ngũ hiểu và vận hành sản phẩm hiện tại | Thuật ngữ nghiệp vụ, quy trình hỗ trợ, nguyên tắc trải nghiệm | Bằng chứng chứng minh người dùng có nhu cầu |
| Nhật ký quyết định | Ghi lựa chọn, lý do, phương án khác và điều kiện xem lại | Vì sao thử thông báo trạng thái trước khi làm tự động duyệt | Bản mô tả chân lý vĩnh viễn |
| Backlog | Theo dõi các cơ hội và công việc cần cân nhắc hoặc thực hiện | Thử nghiệm nhắc quản lý duyệt yêu cầu | Nơi thay thế toàn bộ dữ liệu nghiên cứu |
| Lộ trình | Thể hiện định hướng, kết quả mong muốn và mức cam kết | Giảm bất định trong phối hợp đổi ca | Danh mục tất cả insight đã tìm ra |

Các không gian này có thể nằm trong một công cụ hoặc nhiều công cụ. Điều quan trọng là quan hệ giữa chúng rõ ràng. Một thẻ backlog nên dẫn tới bằng chứng liên quan; bản nghiên cứu không cần chép lại toàn bộ backlog.

### 1.3. Bắt đầu từ người cần tìm, không bắt đầu từ cây thư mục

Liệt kê các câu hỏi truy xuất thường xuyên trước khi chọn cách tổ chức:

- PM: “Có bằng chứng gì để ưu tiên vấn đề đổi ca hơn việc thêm bộ lọc lịch?”
- Nhà thiết kế: “Nhân viên hiểu trạng thái ‘đã gửi’ như thế nào?”
- Người phụ trách phân tích: “Nghiên cứu nào có thể giải thích việc gửi lại yêu cầu?”
- Hỗ trợ khách hàng: “Kết luận về khách mới có áp dụng cho khách đã dùng lâu không?”
- Thành viên mới: “Tại sao nhóm đã loại phương án tự động duyệt?”

Nếu cấu trúc kho chỉ trả lời được “file của ai?” và “làm trong quý nào?”, nó chưa phục vụ đủ nhu cầu trên.

## 2. Thiết kế chuỗi từ bằng chứng đến quyết định

### 2.1. Không gộp mọi thứ thành một loại “insight”

| Lớp thông tin | Nội dung | Ví dụ giả định | Điều phải tránh |
|---|---|---|---|
| Dữ liệu gốc | Bản ghi, bản chép lời, ghi chú, sự kiện hành vi phù hợp mục đích thu thập | Đoạn ghi hình một người mở lại yêu cầu đổi ca | Chia sẻ rộng dữ liệu nhận diện chỉ vì nó là “nguồn” |
| Quan sát | Điều nhìn thấy hoặc nghe được trong một ngữ cảnh cụ thể | Người P03 mở lịch cũ để kiểm tra yêu cầu có được duyệt chưa | Gán động cơ chưa được xác minh |
| Phát hiện | Mẫu hình được tổng hợp từ các quan sát có liên quan | Một số người không phân biệt được đã gửi và đã duyệt | Xem nhiều câu nói của một người như nhiều bằng chứng độc lập |
| Insight | Diễn giải có căn cứ về nhu cầu, trở ngại hoặc cơ chế của hành vi | Với nhân viên ít gặp quản lý trực tiếp, thiếu trạng thái đáng tin làm họ phải xác nhận ngoài ứng dụng trước khi sắp xếp lại lịch | Viết lại tên giải pháp thành “người dùng cần nút X” |
| Cơ hội | Vấn đề hoặc kết quả có thể cải thiện | Giúp nhân viên biết mình có thể dựa vào lịch mới hay chưa | Mặc định mọi cơ hội đều nên làm ngay |
| Giả thuyết giải pháp | Dự đoán có thể kiểm chứng về một can thiệp | Hiển thị trạng thái và người đang xử lý có thể giảm thao tác gửi lại | Trình bày như kết luận đã được chứng minh |
| Quyết định | Lựa chọn dựa trên bằng chứng, ràng buộc và chiến lược | Thử trạng thái chờ duyệt với một nhóm trước khi mở rộng | Nói rằng nghiên cứu tự quyết định thay cho đội sản phẩm |

Insight cần giúp giải thích vấn đề nhưng không được vượt xa nguồn. Nếu người tham gia chỉ nói “tôi chưa chắc”, kho không nên biến thành kết luận “người dùng không tin quản lý”. Cần lưu cách diễn giải thận trọng và ghi rõ điều còn phải kiểm chứng.

### 2.2. Liên kết hai chiều và định danh ổn định

Một mô hình đơn giản:

```mermaid
flowchart TD
    Q["Q-014: Câu hỏi nghiên cứu"] --> ST["ST-021: Nghiên cứu đúng phạm vi"]
    ST --> EV1["EV-101: Quan sát tác vụ"]
    ST --> EV2["EV-102: Hành vi tự thuật"]
    ST --> EV3["EV-103: Trường hợp không gặp khó khăn"]
    EV1 -->|Ủng hộ có giới hạn| IN["IN-034: Insight có phạm vi"]
    EV2 -->|Bổ sung, không cộng mẫu| IN
    EV3 -->|Giới hạn kết luận| IN
    IN --> OP["OP-012: Cơ hội giảm bất định"]
    OP --> DEC["DEC-019: Quyết định và đánh đổi"]
    IN -->|Căn cứ và điều chưa biết| DEC
    DEC --> EXP["EXP-008: Thử nghiệm dự kiến"]
    EXP --> RESULT["Kết quả học tiếp khi có dữ liệu"]
    RESULT -->|Củng cố hoặc yêu cầu xác minh lại| IN
```

Các mã trên chỉ là quy ước minh họa. Nhóm có thể dùng mã do công cụ sinh, miễn là định danh không đổi khi đổi tên tài liệu. Đừng dùng duy nhất tiêu đề như “Đổi ca bản mới nhất” để nối các tài liệu.

Liên kết hai chiều có nghĩa là:

- Từ insight, tìm được nghiên cứu và bằng chứng nguồn được phép xem.
- Từ nghiên cứu, thấy các insight đã được rút ra.
- Từ quyết định, thấy bằng chứng cùng những đánh đổi đã cân nhắc.
- Từ insight, biết quyết định nào có thể cần xem lại khi insight thay đổi.

Không bắt buộc sao chép nguồn vào mọi nơi. Một bản nguồn có địa chỉ chuẩn thường tốt hơn nhiều bản chép lại không đồng bộ. Khi không thể cấp quyền xem dữ liệu gốc, cung cấp bản tóm tắt đã lược thông tin nhạy cảm cùng đầu mối liên hệ, không lách quyền bằng cách sao chép nội dung.

## 3. Cấu trúc kho theo ba lớp sử dụng

### 3.1. Lớp khám phá, lớp tổng hợp và lớp bằng chứng

Một cấu trúc dễ bắt đầu gồm:

**Lớp khám phá:** trang đầu, bộ lọc, các câu hỏi thường gặp và những bộ sưu tập theo vấn đề. Đây là nơi người mới bắt đầu tìm.

**Lớp tổng hợp:** trang nghiên cứu, thẻ insight, bản đồ cơ hội và bản tóm tắt cho quyết định. Người đọc có thể hiểu kết luận cùng giới hạn mà chưa cần xem từng phút ghi hình.

**Lớp bằng chứng:** dữ liệu nguồn, ghi chú phiên nghiên cứu và liên kết tới tập dữ liệu hoặc truy vấn có mô tả. Lớp này thường cần quyền hạn chế hơn.

Ví dụ cấu trúc logic, không phụ thuộc công cụ:

```text
Trang bắt đầu
├── Tìm theo vấn đề hoặc công việc người dùng
├── Tìm theo phân khúc, vai trò và giai đoạn hành trình
├── Nghiên cứu đang diễn ra và câu hỏi chưa có câu trả lời
├── Insight đã xuất bản
├── Quyết định và những điều cần kiểm chứng tiếp
└── Hướng dẫn đóng góp, quyền truy cập, thuật ngữ

Không gian bằng chứng hạn chế quyền
├── Nguồn nghiên cứu ST-021
├── Danh sách liên hệ người tham gia, lưu tách biệt nếu cần
└── Dữ liệu hành vi đã được chuẩn bị đúng phạm vi sử dụng
```

Cây thư mục chỉ là một góc nhìn. Một nghiên cứu về đổi ca có thể liên quan đồng thời tới “phối hợp công việc”, “thông báo” và “độ rõ ràng của trạng thái”. Thay vì tạo ba bản sao, gắn các thuộc tính và cho phép truy cập từ nhiều bộ sưu tập.

### 3.2. Định nghĩa “nguồn chuẩn” theo từng loại thông tin

Nên có nguồn chuẩn cho **mỗi loại thông tin**, không nhất thiết ép mọi nội dung vào một ứng dụng:

- Bản ghi phiên nghiên cứu có thể ở kho lưu trữ hạn chế quyền.
- Insight và metadata ở kho có khả năng tìm kiếm.
- Quyết định sản phẩm ở nhật ký quyết định.
- Trạng thái công việc triển khai ở hệ thống quản lý công việc.

Trang insight có thể hiển thị trạng thái quyết định thông qua liên kết hoặc trường tham chiếu. Nếu phải chép tay, cần ghi thời điểm cập nhật và người chịu trách nhiệm. Nếu không, “đang thử nghiệm” rất dễ còn nằm trong kho nhiều tháng sau khi thử nghiệm đã bị dừng.

## 4. Metadata: ngữ cảnh tối thiểu để dùng đúng tài liệu

Metadata là những thuộc tính mô tả tài liệu. Trường tốt phải hỗ trợ ít nhất một việc: tìm kiếm, đánh giá độ phù hợp, quản lý trách nhiệm hoặc bảo vệ dữ liệu. Không thêm trường chỉ vì có thể thêm.

### 4.1. Metadata cho một nghiên cứu

| Trường | Tại sao cần | Ví dụ giả định |
|---|---|---|
| ID và tiêu đề có nghĩa | Tìm ổn định, tránh nhầm bản | ST-021 · Nhân viên xác nhận kết quả đổi ca như thế nào |
| Câu hỏi và quyết định liên quan | Giải thích mục đích thu thập | Cần cải thiện trạng thái hay thay đổi luồng phê duyệt? |
| Chủ sở hữu và đầu mối thay thế | Biết ai giải thích hoặc tiếp quản | Nhóm trải nghiệm nhân viên |
| Phương pháp | Hiểu dữ liệu được tạo ra thế nào | Kiểm thử tác vụ trên nguyên mẫu, kèm phỏng vấn |
| Thời gian thu thập | Phân biệt với ngày xuất bản hoặc ngày sửa file | Tuần 1–2 của chu kỳ nghiên cứu minh họa |
| Phân khúc, vai trò, điều kiện chọn mẫu | Xác định phạm vi áp dụng | 8 nhân viên làm ca tại 3 cửa hàng của cùng một tổ chức |
| Bối cảnh sản phẩm | Biết kết quả gắn với thiết kế nào | Luồng đổi ca hiện hành; nguyên mẫu trạng thái phiên bản A |
| Giới hạn | Ngăn tổng quát hóa quá mức | Chưa nghiên cứu quản lý hoặc người mới dùng |
| Liên kết nguồn và kết quả | Cho phép truy nguyên | Bản tóm tắt, thẻ insight, ghi chú được phép xem |
| Trạng thái, quyền truy cập, mốc rà soát | Hỗ trợ vận hành | Đã xuất bản; nội bộ; rà soát khi đổi luồng phê duyệt |

Nếu có trường đo cỡ mẫu, cần nêu **đơn vị mẫu**. “8 người”, “8 cửa hàng” và “8 phiên thử” không có ý nghĩa giống nhau. Một người tham gia hai phiên vẫn là một người khi nói về số người tham gia.

### 4.2. Metadata cho một insight

Ngoài định danh và chủ sở hữu, một thẻ insight cần có:

- Phát biểu chính có phạm vi: ai, trong tình huống nào, gặp trở ngại gì.
- Bằng chứng ủng hộ và bằng chứng giới hạn hoặc trái chiều.
- Các nguồn liên quan và mức độ độc lập giữa chúng.
- Điều đã quan sát trực tiếp, điều đang diễn giải và điều chưa biết.
- Thời gian, phân khúc và bối cảnh sản phẩm mà insight áp dụng.
- Trạng thái xem xét và điều kiện cần xác minh lại.
- Cơ hội, quyết định hoặc thử nghiệm có liên quan.

Không nên tạo một “điểm tin cậy 87/100” nếu nhóm không có cách tính và hiệu chuẩn có ý nghĩa. Có thể dùng nhãn định tính nhưng phải định nghĩa bằng tiêu chí nhìn thấy được. Chẳng hạn:

| Nhãn minh họa | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Tín hiệu ban đầu | Có quan sát đáng chú ý nhưng nguồn ít hoặc ngữ cảnh hẹp | Dùng để đặt câu hỏi tiếp theo, không làm căn cứ duy nhất cho cam kết lớn |
| Được củng cố trong phạm vi | Có nhiều bằng chứng phù hợp trong một phạm vi đã ghi rõ | Có thể dùng trong quyết định cùng phân khúc, vẫn cần xét chi phí và rủi ro |
| Cần xác minh lại | Có thay đổi bối cảnh hoặc bằng chứng mới gây nghi ngờ | Đọc cảnh báo và đánh giá lại trước khi tái sử dụng |

Các nhãn này thể hiện tình trạng bằng chứng, không phải xác suất đúng. “Được củng cố trong phạm vi” cũng không có nghĩa là đúng cho toàn bộ thị trường.

## 5. Hệ thống nhãn phải giúp tìm, không trở thành gánh nặng nhập liệu

### 5.1. Chọn ít trục phân loại có ích

Bắt đầu bằng vài trục tương đối độc lập:

| Trục | Câu hỏi nó trả lời | Giá trị ví dụ |
|---|---|---|
| Công việc của người dùng | Người dùng đang cố đạt điều gì? | Sắp xếp lịch, đổi ca, xác nhận thay đổi |
| Vai trò hoặc phân khúc | Ai đang trải qua vấn đề? | Nhân viên, quản lý, quản trị tổ chức |
| Giai đoạn hành trình | Vấn đề xuất hiện lúc nào? | Tạo yêu cầu, chờ xử lý, theo dõi kết quả |
| Loại bằng chứng | Ta đang đọc dữ liệu gì? | Quan sát tác vụ, phỏng vấn, phân tích hành vi, phản hồi hỗ trợ |
| Khu vực sản phẩm | Liên quan tới phần nào của sản phẩm? | Lịch, thông báo, phê duyệt |

Không dùng tên tính năng làm trục duy nhất. Tên tính năng có thể đổi, trong khi công việc “biết lịch nào đã có hiệu lực” vẫn tồn tại.

### 5.2. Từ điển nhãn và từ đồng nghĩa

Mỗi nhãn được kiểm soát nên có:

1. Tên chuẩn.
2. Định nghĩa ngắn.
3. Khi nào dùng và khi nào không dùng.
4. Từ đồng nghĩa hoặc cách người dùng thường gọi.
5. Người chịu trách nhiệm duy trì nếu có thay đổi.

Ví dụ:

```text
Nhãn chuẩn: chờ phê duyệt
Dùng cho: giai đoạn yêu cầu đã gửi nhưng chưa có quyết định cuối.
Không dùng cho: yêu cầu chưa gửi hoặc ca mới đã được xác nhận.
Từ đồng nghĩa để hỗ trợ tìm kiếm: chờ duyệt, đợi quản lý, pending.
```

Tách nhãn chuẩn khỏi từ đồng nghĩa giúp tránh ba nhãn cùng nghĩa chia nhỏ kết quả tìm kiếm. Có thể cho người đóng góp nhập nhãn tự do trong vùng tiếp nhận, nhưng cần gộp hoặc ánh xạ trước khi xuất bản nếu nhãn đó trở thành lối tìm phổ biến.

### 5.3. Tránh phân loại quá mức

Nếu mỗi thẻ phải điền hàng chục nhãn, người viết thường bỏ dở hoặc gắn cho xong. Dùng một số trường bắt buộc, còn trường chi tiết chỉ áp dụng khi thực sự có ích.

Khi có nhu cầu thêm nhãn, hỏi:

- Có câu hỏi truy xuất cụ thể nào chưa trả lời được không?
- Nhãn mới có khác nghĩa với nhãn cũ không?
- Người khác có áp dụng nhất quán không?
- Có đủ nội dung để nhãn này giúp điều hướng không?
- Việc thêm nhãn có làm lộ đặc điểm nhạy cảm của người tham gia không?

## 6. Sản phẩm mẫu: từ thẻ insight đến hồ sơ quyết định

Kịch bản đầu-cuối dưới đây tiếp nối câu hỏi Q-014: “Nhân viên dựa vào đâu để biết yêu cầu đổi ca đã có hiệu lực?”. Đầu vào là nghiên cứu ST-021 ở luồng hiện hành, gồm 8 nhân viên tại 3 cửa hàng trong một tổ chức; thu thập ở tuần 1–2 của chu kỳ minh họa, trước khi đổi thiết kế trạng thái. Nhóm trải nghiệm nhân viên sở hữu nghiên cứu; PM luồng đổi ca sở hữu quyết định; người duy trì kho kiểm tra khả năng tìm lại. Đầu ra là bộ hồ sơ có thẻ IN-034, quan hệ nguồn, quyết định DEC-019 và quy tắc tái sử dụng, không phải một cam kết triển khai tính năng.

### 6.1. Mẫu thẻ insight

Mẫu sau là điểm khởi đầu, có thể rút gọn theo quy mô nhóm:

```text
ID:
Tiêu đề:
Phát biểu insight:
Ai / hoàn cảnh / thời điểm áp dụng:

Bằng chứng trực tiếp:
- Quan sát, đơn vị và liên kết nguồn phù hợp quyền truy cập.

Diễn giải:
- Vì sao nhóm cho rằng các quan sát này liên quan tới nhau.

Bằng chứng trái chiều và giới hạn:
- Trường hợp không khớp, nhóm chưa được nghiên cứu, sai lệch mẫu.

Hàm ý cho sản phẩm:
- Vấn đề hoặc cơ hội cần cân nhắc, chưa mặc định giải pháp.

Điều chưa biết / giả thuyết cần kiểm chứng:
Quyết định và thử nghiệm liên quan:
Tình trạng bằng chứng / chủ sở hữu / mốc hoặc điều kiện rà soát:
```

Tiêu đề tốt giúp tìm lại vấn đề: “Nhân viên không biết yêu cầu đổi ca đã có hiệu lực hay chưa”. Tiêu đề “Insight số 7” hoặc “Cần thêm thông báo” không cho biết đầy đủ điều đã học và còn dễ trói vấn đề vào một giải pháp.

### 6.2. Ví dụ thẻ đã điền

**IN-034 · Nhân viên thiếu căn cứ để biết lịch đổi ca đã được xác nhận**

**Phạm vi:** nhân viên làm ca đã dùng sản phẩm ít nhất một tháng tại các cửa hàng trong nghiên cứu ST-021. Dữ liệu thu thập trước khi thay đổi luồng trạng thái. Chưa có bằng chứng để mở rộng kết luận sang quản lý, người mới dùng hoặc tổ chức khác.

**Bằng chứng trực tiếp:**

- Trong 8 người cùng thực hiện tác vụ kiểm tra kết quả đổi ca trên luồng hiện hành, 5 người chưa phân biệt đúng trạng thái “đã gửi” với “đã duyệt” ở lần đọc đầu. Mỗi người được tính một lần cho kết quả này.
- Trong phần phỏng vấn, 4 trong số 8 người mô tả việc thường xác nhận lại qua kênh trao đổi với quản lý. Đây là hành vi tự thuật, chưa được kiểm chứng bằng dữ liệu sử dụng thực tế.
- 2 trong số 8 người nói rằng quy ước xác nhận trực tiếp của cửa hàng giúp họ không gặp khó khăn tương tự. Đây là một giới hạn quan trọng của phát hiện, không phải dữ liệu cần loại bỏ.

**Diễn giải:** khi quy trình tại nơi làm việc không có bước xác nhận ngoài ứng dụng rõ ràng, nhãn trạng thái hiện hành có thể chưa giúp nhân viên phân biệt việc gửi yêu cầu với việc lịch mới đã có hiệu lực. Khác biệt giữa các cửa hàng gợi ý rằng quy trình vận hành cũng cần được xem xét, không chỉ giao diện.

**Hàm ý:** làm rõ tín hiệu xác nhận có thể là một cơ hội giảm bất định. Chưa đủ căn cứ kết luận thông báo đẩy, email hay tự động duyệt là giải pháp phù hợp nhất.

**Điều cần kiểm chứng:** trạng thái rõ hơn có cải thiện mức hiểu trong tác vụ kiểm thử không? Nếu có, khi triển khai thực tế nó có giảm gửi lại yêu cầu mà không làm tăng yêu cầu hỗ trợ hoặc bỏ lỡ thay đổi không?

**Liên quan:** ST-021, OP-012, DEC-019. **Tình trạng:** tín hiệu cần được củng cố bằng dữ liệu sử dụng thực tế. **Điều kiện rà soát:** thay đổi luồng phê duyệt hoặc mở sang phân khúc quản lý.

Ở ví dụ này, không cộng 5 người và 4 người thành “9 trường hợp gặp vấn đề”. Hai nhóm có thể trùng nhau. Cũng không chuyển 5/8 thành ước lượng tỷ lệ người dùng toàn sản phẩm, vì đây là mẫu nhỏ có chủ đích trong một bối cảnh hẹp.

### 6.3. Giữ bằng chứng trái chiều ở nơi dễ thấy

Một kho chỉ lưu bằng chứng ủng hộ quyết định hiện tại sẽ khuếch đại thiên kiến xác nhận. Mỗi insight quan trọng nên có nơi ghi:

- Trường hợp người dùng đạt mục tiêu mà không gặp trở ngại.
- Phân khúc có nhu cầu hoặc cách xử lý khác.
- Giải thích thay thế cho cùng hành vi.
- Nguồn có kết quả không phù hợp với kết luận.

Mâu thuẫn không nhất thiết có nghĩa một nguồn sai. Hai nghiên cứu có thể nói về hai vai trò, hai phiên bản sản phẩm hoặc hai điều kiện làm việc khác nhau. Trước khi gộp, hãy đối chiếu ngữ cảnh; nếu chưa giải thích được, để trạng thái “chưa phân giải” thay vì cưỡng ép thành một kết luận chung.

### 6.4. Bộ hồ sơ đầu ra đã điền

Ba mã EV dưới đây là ba nhóm nội dung trong **cùng ST-021**, không phải ba nghiên cứu độc lập. Mỗi bản ghi có định danh ổn định; vị trí nguồn được quản lý trong kho giả định bằng mã nghiên cứu và tên phần, không phải đường dẫn công khai.

| Bản ghi | Nội dung đã lưu | Quan hệ và trạng thái |
|---|---|---|
| Q-014 | Câu hỏi về căn cứ xác nhận đổi ca; người dùng đích là nhân viên đã dùng ít nhất một tháng | Dẫn tới ST-021 và DEC-019; chưa trả lời câu hỏi về nguyên nhân gửi lại thực tế |
| ST-021 | Kiểm thử tác vụ và phỏng vấn; 8 nhân viên, 3 cửa hàng, 1 tổ chức; tuần 1–2; luồng trạng thái hiện hành | Bản tóm tắt nội bộ đã rà soát; dữ liệu gốc hạn chế cho nhóm nghiên cứu; nguồn chuẩn của EV-101 đến EV-103 |
| EV-101 | 5/8 người đọc nhầm ở lần đầu, trong phần “Kết quả tác vụ” của ST-021 | Quan sát trực tiếp; không suy thành tỷ lệ toàn sản phẩm |
| EV-102 | 4/8 người tự thuật thường xác nhận với quản lý, trong phần “Phỏng vấn” của ST-021 | Có thể trùng người với EV-101; chưa kiểm chứng hành vi ngoài thực tế |
| EV-103 | 2/8 người nói quy ước xác nhận của cửa hàng giúp họ không gặp khó khăn tương tự | Bằng chứng giới hạn trong phần “Phỏng vấn”; được giữ cùng IN-034 |
| IN-034 | Toàn văn thẻ ở mục 6.2; nhãn “theo dõi kết quả”, “nhân viên”, “chờ phê duyệt” | Dẫn tới cả ba EV, ST-021, OP-012 và DEC-019; đã xuất bản bản tóm tắt nhưng cần củng cố bằng hành vi thực tế |
| OP-012 | Giúp nhân viên phân biệt yêu cầu đã gửi với lịch mới có hiệu lực | Cơ hội liên kết IN-034; chưa đồng nhất với thông báo đẩy |
| DEC-019 | Chọn thử làm rõ trạng thái trước khi thêm kênh thông báo; chưa cam kết triển khai rộng | Căn cứ IN-034; xem lại sau EXP-008 hoặc khi đổi đối tượng phục vụ; PM luồng đổi ca chịu trách nhiệm |
| EXP-008 | Dự kiến kiểm thử cách diễn đạt trạng thái mới với nhân viên trong phạm vi phù hợp | Chưa có kết quả; đo hiểu đúng trong tác vụ trước, rồi thiết kế kiểm chứng hành vi khi triển khai thực tế |

**Lý do quyết định DEC-019:** có bằng chứng trực tiếp về việc đọc nhầm trạng thái, trong khi chưa có so sánh hiệu quả các kênh thông báo. Phương án thông báo đẩy được giữ như giả thuyết, không bị xóa khỏi lịch sử cân nhắc. Chi phí của lựa chọn hiện tại là phải tiếp tục học về hành vi thực tế; nhóm không được quảng bá rằng đã chứng minh giảm gửi lại. Điều kiện đánh giá và mức cam kết cho EXP-008 phải được chốt trước khi chạy thử, không đặt sau khi thấy kết quả.

**Đường truy xuất đã thiết kế:** tìm “đợi quản lý” → từ đồng nghĩa dẫn về nhãn “chờ phê duyệt” → lọc “nhân viên” → mở IN-034 → đọc ST-021 và giới hạn → mở DEC-019 → thấy EXP-008 chưa có kết quả. Người đọc dừng ở kết luận “có căn cứ thử cải thiện trạng thái, chưa đủ căn cứ chốt thông báo đẩy”.

### 6.5. Quy tắc nghiệm thu và nhánh ngoại lệ

| Given — Điều kiện có sẵn | When — Tình huống | Then — Kết quả phải đạt |
|---|---|---|
| PM có quyền đọc bản tóm tắt nội bộ, không có quyền xem bản ghi gốc | Tìm “đợi quản lý” cho vai trò nhân viên | Tìm được IN-034 cùng giới hạn và DEC-019; không lộ bản ghi, thông tin liên hệ hoặc đoạn xem trước hạn chế |
| IN-034 được dùng để cân nhắc thông báo đẩy | Người đọc kiểm tra căn cứ | Thấy EV-101 là tác vụ, EV-102 là tự thuật và EV-103 là giới hạn; không có dòng kết luận đã chứng minh tác động giảm gửi lại |
| Nhóm muốn áp dụng IN-034 cho quản lý | Lập luận được đưa vào hồ sơ quyết định mới | Ghi “ngoài phạm vi”, giao người xác minh thêm; không coi nguồn đã xuất bản là bằng chứng đủ cho vai trò mới |
| Luồng trạng thái đã đổi sau ST-021 | Một quyết định mới định tái sử dụng IN-034 | Đánh dấu “cần xác minh lại”, nối đến phiên bản thiết kế liên quan và giữ DEC-019 để giải thích quyết định lịch sử |
| Một liên kết nguồn không còn mở được | Rà soát trước khi tăng mức cam kết | Giao chủ sở hữu sửa nguồn hoặc cung cấp bản tổng hợp được phép; ghi giới hạn truy nguyên và không dùng riêng thẻ đó để chốt cam kết lớn |

Phép nghiệm thu truy xuất là nhờ người không tạo hồ sơ đi hết đường tìm và nêu đúng điều đã biết, chưa biết, quyết định hiện tại. Đây là tiêu chí chấm của sản phẩm mẫu, **không phải một kết quả kiểm thử thực tế đã được quan sát**.

### 6.6. Vì sao chọn thiết kế này?

1. **Tách lớp để tránh nhảy từ phản hồi sang tính năng:** EV, IN, OP và DEC có vai trò khác nhau; người ra quyết định thấy rõ bước diễn giải và khoảng trống trước khi cam kết lộ trình.
2. **Giữ mã ổn định và nguồn chuẩn để bảo trì được:** đổi tiêu đề IN-034 không làm mất quan hệ; cập nhật ST-021 không đòi sửa nhiều bản sao nguồn. Liên kết ngược từ IN-034 cho biết quyết định nào cần rà soát khi có thay đổi.
3. **Tách trạng thái xuất bản khỏi tính phù hợp:** thẻ có thể đủ chuẩn chia sẻ nội bộ nhưng chưa phù hợp cho quản lý hay thiết kế mới. Quy tắc ngoại lệ ngăn “đã xuất bản” bị hiểu thành “luôn đúng”.
4. **Tách bản tổng hợp khỏi dữ liệu gốc để giảm rủi ro chia sẻ:** PM vẫn đánh giá được lập luận trong phạm vi quyền. Khi cần kiểm tra sâu hơn, dùng quy trình cấp quyền hợp lệ hoặc nhờ chủ sở hữu, không sao chép nguồn hạn chế sang nơi rộng quyền.

## 7. Quy trình vận hành từ thu thập đến tái sử dụng

### 7.1. Một vòng đời đủ nhẹ để duy trì

| Giai đoạn | Việc cần làm | Đầu ra và điều kiện đi tiếp |
|---|---|---|
| Đăng ký câu hỏi | Nêu quyết định, rà kho cũ, xác định điều chưa biết | Phạm vi nghiên cứu, chủ sở hữu và lý do cần thu thập thêm |
| Tiếp nhận | Đưa dữ liệu vào đúng nơi, phân quyền, ghi nguồn và ngữ cảnh | Bản ghi có thể truy nguyên, không phát tán ngoài phạm vi cho phép |
| Tổng hợp | Tách quan sát và diễn giải, nhóm mẫu hình, tìm phản chứng | Dự thảo insight cùng bằng chứng và giới hạn |
| Rà soát trước xuất bản | Kiểm tra nguồn, phạm vi, metadata, liên kết, nội dung nhạy cảm | Tài liệu đủ hiểu và đủ an toàn cho đối tượng đọc |
| Xuất bản | Đưa vào chỉ mục và bộ sưu tập, thông báo đúng người cần biết | Người khác có thể tìm và sử dụng bản chuẩn |
| Áp dụng | Nối với cơ hội, quyết định, thử nghiệm hoặc tài liệu ra mắt | Ghi rõ điều gì được dùng và dùng trong phạm vi nào |
| Rà soát và kết thúc vòng đời | Cập nhật, thay thế, giới hạn sử dụng, lưu trữ hoặc xóa phù hợp | Không để nội dung cũ bị hiểu là bằng chứng hiện hành |

“Rà soát trước xuất bản” ở đây là một bước của quy trình vận hành kho đang được giảng dạy. Độ sâu của bước này phụ thuộc mức ảnh hưởng và độ nhạy cảm của tài liệu. Một ghi chú nội bộ chưa kiểm chứng có thể được lưu ở vùng nháp, nhưng không nên xuất hiện như kết luận đã xuất bản.

### 7.2. Phân công trách nhiệm

- **Chủ sở hữu nghiên cứu:** chịu trách nhiệm về nguồn, phương pháp, phạm vi và kết quả tổng hợp.
- **Người duy trì kho, có thể thuộc Product Ops:** chăm sóc cấu trúc, từ điển nhãn, mẫu tài liệu, liên kết và chỉ số truy xuất.
- **Người đóng góp:** lưu đúng nguồn, điền ngữ cảnh tối thiểu, không tự nâng phản hồi đơn lẻ thành kết luận chung.
- **Người ra quyết định:** ghi cách dùng bằng chứng, những đánh đổi và điều kiện xem lại lựa chọn.
- **Đầu mối quản trị dữ liệu hoặc bảo mật:** hỗ trợ quy tắc truy cập, lưu giữ và xử lý yêu cầu liên quan dữ liệu nhạy cảm.

Ở nhóm nhỏ, một người có thể kiêm nhiều vai trò. Điều cần tránh là “ai cũng có trách nhiệm” nhưng không ai có quyền chốt tên nhãn, gộp bản trùng hoặc tiếp nhận tài liệu khi tác giả rời nhóm.

### 7.3. Mức dịch vụ nội bộ nên vừa sức

Nhóm có thể thỏa thuận, chẳng hạn, tài liệu nghiên cứu đã kết thúc phải có bản tóm tắt trong vòng một tuần làm việc, hoặc yêu cầu sửa liên kết hỏng phải có người tiếp nhận trong hai ngày làm việc. Đây là **ví dụ thỏa thuận**, không phải chuẩn bắt buộc cho mọi tổ chức.

Chỉ hứa mức dịch vụ mà có người duy trì. Nếu năng lực hạn chế, ưu tiên nghiên cứu đang được dùng cho quyết định lớn thay vì cố làm sạch toàn bộ lịch sử ngay lập tức.

## 8. Tìm lại insight là một năng lực cần thiết kế và kiểm tra

### 8.1. Kết hợp tìm kiếm và điều hướng

Người tìm có thể biết tên nghiên cứu, chỉ nhớ một từ người dùng đã nói, hoặc chỉ có câu hỏi mơ hồ. Kho nên hỗ trợ nhiều đường đi:

- Tìm theo từ khóa trong tiêu đề, phần tóm tắt và thuật ngữ liên quan.
- Lọc theo vai trò, phân khúc, phương pháp, thời gian thu thập và bối cảnh sản phẩm.
- Điều hướng từ vấn đề, công việc của người dùng hoặc giai đoạn hành trình.
- Theo liên kết từ quyết định, thử nghiệm hay cơ hội tới bằng chứng.
- Xem người sở hữu hoặc câu hỏi chưa được giải đáp nếu không tìm được kết luận.

Ngày sửa file không thay thế ngày thu thập dữ liệu. Một báo cáo được sửa lỗi chính tả hôm qua có thể vẫn dựa trên phiên bản sản phẩm đã ngừng sử dụng từ lâu.

### 8.2. Thiết kế một phiên tìm kiếm có chủ đích

Giả sử PM hỏi: “Vì sao nhân viên gửi lại yêu cầu đổi ca?”

1. **Chuyển thành nhu cầu thông tin:** cần bằng chứng về nguyên nhân gửi lại, không chỉ tài liệu có chữ “đổi ca”.
2. **Tìm bằng nhiều cách gọi:** “gửi lại”, “trùng yêu cầu”, “chưa thấy phản hồi”, kết hợp nhãn công việc “theo dõi kết quả”.
3. **Thu hẹp phạm vi:** nhân viên, luồng hiện hành, giai đoạn chờ xử lý.
4. **Đọc bản tóm tắt và giới hạn:** kết quả có thực sự quan sát hành vi gửi lại hay chỉ suy luận từ sự nhầm lẫn trạng thái?
5. **Kiểm tra nguồn cần thiết:** nếu quyết định có ảnh hưởng lớn, xem lại bằng chứng hoặc nhờ chủ sở hữu giải thích, trong quyền được cấp.
6. **Nối sang quyết định:** đã thử cải tiến nào, kết quả ra sao, còn khoảng trống gì?
7. **Lưu dấu nhu cầu truy xuất:** nếu khó tìm, bổ sung từ đồng nghĩa hoặc lối điều hướng thay vì tạo một bản sao mới.

Một insight về nhãn trạng thái có thể giúp hình thành giả thuyết về gửi lại, nhưng chưa đủ để khẳng định nguyên nhân. Cần phân biệt rõ “tài liệu có liên quan” với “tài liệu đủ trả lời câu hỏi”.

### 8.3. Không tìm thấy không có nghĩa là không có bằng chứng

Kết quả rỗng có thể do:

- Nhóm chưa nghiên cứu câu hỏi đó.
- Có nghiên cứu nhưng chưa được nhập hoặc chưa được lập chỉ mục.
- Từ khóa khác nhau hoặc nhãn không nhất quán.
- Người tìm không có quyền xem.
- Liên kết đã hỏng hoặc tài liệu bị lưu sai nơi.

Trước khi quyết định nghiên cứu lại, kiểm tra các khả năng liên quan và hỏi đầu mối sở hữu nếu cần. Với nội dung bị hạn chế quyền, chỉ hiển thị dấu hiệu tồn tại hoặc đầu mối liên hệ khi chính việc tiết lộ đó cũng được cho phép. Không dùng thông báo “không có quyền xem nghiên cứu về khách hàng X” nếu tên khách hàng đã là thông tin cần bảo vệ.

### 8.4. Kiểm thử bằng tác vụ truy xuất thật

Nhờ một thành viên không viết nghiên cứu thực hiện một số tác vụ, chẳng hạn:

- Tìm bằng chứng về trạng thái chờ duyệt dành cho nhân viên hiện tại.
- Xác định kết luận nào chưa áp dụng được cho quản lý.
- Tìm lý do đã loại tự động duyệt và điều kiện để cân nhắc lại.
- Xác định đâu là bản hiện hành khi có hai báo cáo cùng chủ đề.

Ghi lại đường đi, thời gian, tài liệu được chọn và cách người tìm diễn giải. Một lượt tìm được tính là thành công khi người đó tìm đúng bằng chứng **và hiểu đúng giới hạn cần thiết**, không phải chỉ khi mở được một trang có liên quan.

## 9. Giữ tài liệu sống mà không xóa lịch sử học tập

### 9.1. Tách trạng thái xuất bản khỏi tình trạng còn áp dụng

Một tài liệu có thể đã xuất bản nhưng cần xác minh lại. Một tài liệu được lưu trữ vẫn có thể giải thích vì sao nhóm từng quyết định như vậy.

Có thể quản lý bằng hai nhóm thuộc tính:

| Nhóm | Ví dụ giá trị | Mục đích |
|---|---|---|
| Vòng đời tài liệu | Nháp, đang rà soát, đã xuất bản, đã thay thế, lưu trữ | Biết bản nào được phép dùng như bản hoàn chỉnh |
| Tình trạng bằng chứng | Chưa đánh giá, còn phù hợp trong phạm vi, cần xác minh lại | Biết kết luận có phù hợp với quyết định hiện tại không |

Không tự động kết luận “sai” chỉ vì tài liệu cũ. Nhu cầu nền tảng có thể vẫn tồn tại, còn phát hiện về một nhãn giao diện cụ thể có thể mất hiệu lực ngay khi giao diện đổi. Tần suất rà soát nên dựa trên mức thay đổi và hệ quả nếu dùng sai.

### 9.2. Chọn các sự kiện kích hoạt rà soát

Ví dụ:

- Thay đổi lớn về luồng, định vị, mô hình giá hoặc cách cung cấp dịch vụ.
- Bắt đầu phục vụ vai trò, khu vực hay phân khúc chưa có trong mẫu cũ.
- Có dữ liệu mới trái với kết luận đang được dùng.
- Một quyết định quan trọng sắp dựa vào insight này.
- Chủ sở hữu chuyển nhóm hoặc liên kết nguồn không còn truy cập được.

Khi cập nhật, ghi ngày, người sửa, phần thay đổi và lý do. Nếu insight mới thay thế insight cũ, giữ liên kết “thay thế bởi” và cảnh báo rõ trên bản cũ. Không sửa âm thầm phát biểu cũ đến mức mất khả năng tái dựng quyết định trong quá khứ.

### 9.3. Xử lý trùng lặp

Trước khi gộp hai tài liệu, kiểm tra chúng có cùng đối tượng, thời điểm, phương pháp và câu hỏi hay không. Hai báo cáo cùng tên không chắc trùng; hai thẻ khác tên cũng có thể đang chép cùng một nguồn.

Quy trình đơn giản:

1. Chọn bản chuẩn và người chịu trách nhiệm.
2. Giữ các bằng chứng, giới hạn và liên kết độc nhất từ từng bản.
3. Cập nhật các tài liệu đang trỏ tới bản cũ.
4. Đánh dấu bản cũ là đã gộp hoặc đã thay thế, có đường dẫn sang bản chuẩn.
5. Kiểm tra quyền truy cập sau gộp, tránh làm rộng phạm vi chia sẻ của nguồn hạn chế.

Đặc biệt, một yêu cầu khách hàng được chép sang CRM, phiếu hỗ trợ và slide bán hàng vẫn là **một nguồn phản hồi**, không phải ba nguồn độc lập.

## 10. Quyền riêng tư và chia sẻ là một phần của thiết kế kho

### 10.1. Phân quyền theo nhu cầu sử dụng

Không phải ai cần đọc insight cũng cần xem bản ghi phỏng vấn đầy đủ. Có thể tách:

- **Bản tóm tắt nội bộ:** kết quả đã lược thông tin nhận diện, giới hạn và hàm ý cho sản phẩm.
- **Bằng chứng chi tiết:** ghi chú hoặc đoạn trích đã chuẩn bị cho những người cần kiểm tra nguồn.
- **Dữ liệu gốc và thông tin liên hệ:** hạn chế cho vai trò thực sự cần, theo phạm vi sử dụng đã được phép.

Bỏ tên chưa chắc đã khử được khả năng nhận diện. Chức danh hiếm, tên cửa hàng, lịch làm việc hoặc một câu chuyện đặc biệt có thể cho người đọc đoán ra người tham gia. Cần xem xét cả tổ hợp thông tin, không chỉ một trường “họ tên”.

### 10.2. Lưu vừa đủ và biết khi nào phải kết thúc

Trước khi đưa dữ liệu vào kho, xác định:

- Mục đích sử dụng và phạm vi chia sẻ được phép.
- Nội dung nào cần giữ để hỗ trợ quyết định, nội dung nào không cần thu thập hoặc không cần đưa vào kho.
- Ai có thể truy cập, tải xuống hoặc xuất bản ra ngoài.
- Thời hạn lưu giữ hoặc sự kiện kích hoạt rà soát theo chính sách phù hợp của tổ chức.
- Cách tiếp nhận và xử lý yêu cầu sửa, hạn chế sử dụng hoặc xóa dữ liệu khi có căn cứ áp dụng.

Không tự đặt một thời hạn lưu giữ chung cho mọi loại dữ liệu hoặc mọi tổ chức. Khi cần, phối hợp với người phụ trách bảo mật, quyền riêng tư hoặc pháp lý. Lưu trữ tài liệu và xóa dữ liệu là hai việc khác nhau: chuyển bản ghi vào thư mục “Archive” không làm dữ liệu biến mất.

Nếu có bản chép lời, bản xuất, đoạn trích, chỉ mục tìm kiếm hoặc hệ thống AI, quy trình quản lý phải xem xét các bản dẫn xuất này. Xử lý bản sao lưu cần theo cơ chế và chính sách đã xác định; không hứa rằng mọi bản sao đã bị xóa ngay lập tức nếu chưa kiểm chứng được.

### 10.3. Kiểm tra trước khi chia sẻ rộng hơn

Một slide lấy từ nghiên cứu nội bộ không mặc nhiên được phép gửi cho khách hàng hoặc dùng trong tài liệu ra mắt. Trước khi chia sẻ, kiểm tra cả nội dung, phần ghi chú, liên kết nguồn, quyền của tài liệu đích và khả năng người nhận mở sang dữ liệu hạn chế.

Nếu cần chứng minh một lập luận với đối tượng không được xem nguồn, dùng bản tổng hợp được phép chia sẻ. Không thay thế kiểm soát quyền bằng lời nhắc “xin đừng chuyển tiếp”.

## 11. Dùng tự động hóa và AI như trợ lý truy xuất, không như nguồn chứng cứ mới

Tự động hóa có thể giúp kiểm tra trường trống, phát hiện liên kết hỏng, gợi ý bản trùng, tạo bản chép lời hoặc nhắc chủ sở hữu rà soát. AI có thể hỗ trợ gợi ý nhãn và tóm tắt nhiều tài liệu, nhưng bản tóm tắt không tự trở thành bằng chứng độc lập.

Các nguyên tắc cần giữ:

1. **Kiểm tra phạm vi dữ liệu trước khi gửi cho công cụ.** Dữ liệu nghiên cứu có thể chứa thông tin mà dịch vụ ngoài hoặc mô hình chưa được phép xử lý.
2. **Giữ trích dẫn có thể kiểm chứng.** Kết quả cần dẫn về nguồn được phép xem, vị trí liên quan và thời điểm của nguồn.
3. **Tôn trọng quyền ở cấp truy xuất.** Người hỏi không được nhận nội dung hạn chế thông qua bản tóm tắt hoặc đoạn xem trước.
4. **Phân biệt tóm tắt với diễn giải.** Đánh dấu nội dung do máy gợi ý và để người có trách nhiệm kiểm tra trước khi xuất bản thành insight.
5. **Kiểm tra phản chứng và ngữ cảnh.** Công cụ có thể bỏ qua điều kiện quan trọng, gộp khác biệt giữa phân khúc hoặc đếm lặp một nguồn.
6. **Đánh giá độ mới của chỉ mục.** Khi tài liệu đổi quyền, được thay thế hoặc bị xóa, phần chỉ mục và bản lưu liên quan phải được xử lý tương ứng theo thiết kế hệ thống.

Ví dụ yêu cầu hữu ích:

```text
Tìm các nguồn được phép truy cập liên quan đến việc nhân viên hiểu trạng thái đổi ca.
Với mỗi nguồn, nêu: câu hỏi nghiên cứu, thời gian thu thập, đối tượng, phát hiện,
giới hạn và vị trí bằng chứng. Tách phần trực tiếp từ nguồn khỏi phần suy luận.
Nếu chưa có bằng chứng về hành vi gửi lại trong thực tế, ghi rõ khoảng trống đó.
```

Yêu cầu yếu là “hãy chứng minh cần làm thông báo đẩy”. Nó đưa sẵn kết luận và khuyến khích chỉ tìm bằng chứng thuận chiều. Dù kết quả trả lời nghe thuyết phục, người sử dụng vẫn phải xác minh các nguồn quyết định trước khi đưa ra cam kết sản phẩm.

## 12. Đo xem kho có giúp đội ngũ ra quyết định hay không

Số tài liệu và số lượt mở trang chỉ phản ánh một phần hoạt động. Một kho có thể tăng nhanh về dung lượng nhưng ngày càng khó tìm.

### 12.1. Một bộ chỉ số cân bằng

| Chỉ số | Cách xác định minh họa | Đọc kết quả như thế nào |
|---|---|---|
| Tỷ lệ hoàn thành tác vụ truy xuất | Số tác vụ tìm đúng bằng chứng và giải thích đúng phạm vi / tổng tác vụ được kiểm tra | Cần tiêu chí chấm rõ; tách theo vai trò hoặc loại câu hỏi |
| Thời gian tìm được bằng chứng dùng được | Thời gian từ nhận câu hỏi tới khi chọn và giải thích được nguồn phù hợp | Dùng cùng bộ tác vụ tương đương; không bỏ qua các lượt thất bại |
| Tỷ lệ insight có thể truy nguyên | Số thẻ được kiểm tra có nguồn hợp lệ và ngữ cảnh tối thiểu / tổng thẻ trong mẫu kiểm tra | Liên kết mở được chưa đủ nếu không hỗ trợ phát biểu insight |
| Độ đầy đủ của hồ sơ quyết định | Số quyết định trong phạm vi có bằng chứng, giới hạn hoặc ghi rõ khoảng trống / tổng quyết định được xét | Khuyến khích minh bạch điều chưa biết, không ép gắn một nghiên cứu cho đủ trường |
| Gánh nặng bảo trì | Thời gian dành cho nhập liệu, sửa quyền, sửa liên kết và nhãn | Cho biết cấu trúc có quá phức tạp hay không |
| Tín hiệu tái sử dụng | Trường hợp nghiên cứu cũ thực sự giúp định hình câu hỏi hoặc quyết định mới | Đọc cùng ví dụ cụ thể; lượt trích dẫn không tự chứng minh giá trị |

Với các chỉ số lấy mẫu, luôn ghi cách chọn mẫu, thời gian và số lượng được kiểm tra. Nếu chỉ chọn những nghiên cứu nổi bật, kết quả không đại diện cho tình trạng chung của kho.

### 12.2. Ví dụ tính và diễn giải

Trong một phiên kiểm thử giả định có 12 tác vụ truy xuất đã quy định trước, 9 tác vụ được hoàn thành đúng cả nguồn lẫn giới hạn. Tỷ lệ hoàn thành là:

```text
9 / 12 = 75%
```

Ba tác vụ thất bại đều liên quan đến việc phân biệt nhân viên với quản lý. Hướng cải thiện đầu tiên là làm rõ nhãn vai trò và phần phạm vi áp dụng, không phải vội thay công cụ tìm kiếm.

Khi so thời gian tìm kiếm trước và sau cải tiến, nếu chỉ tính những lượt thành công thì phải ghi rõ số lượt thất bại riêng. Một thay đổi làm nhiều người bỏ cuộc sớm có thể khiến thời gian trung bình của nhóm còn lại trông tốt hơn dù trải nghiệm chung kém đi.

### 12.3. Tránh biến chỉ số thành mục tiêu hình thức

- Đặt mục tiêu “mỗi người tạo năm insight mỗi tuần” dễ tạo nhiều thẻ vụn và trùng.
- Đếm số lần gắn liên kết nghiên cứu có thể khuyến khích gắn cho đủ, dù nguồn không phù hợp.
- Khẳng định “tiết kiệm mười cuộc phỏng vấn” cần có cơ sở về công việc thực sự tránh được, không suy ra chỉ từ lượt đọc.
- Không thể quy toàn bộ tác động kinh doanh cho kho nghiên cứu khi còn nhiều yếu tố như chất lượng giải pháp, cách triển khai và thị trường.

Ưu tiên kết hợp chỉ số với các trường hợp cụ thể: ai tìm được gì, đã tránh được hiểu nhầm nào và quyết định nào được điều chỉnh.

## 13. Đưa kho vào nhịp làm việc của đội sản phẩm

Kho dễ bị bỏ quên nếu chỉ xuất hiện sau khi nghiên cứu kết thúc. Đưa việc tra cứu và liên kết bằng chứng vào các điểm công việc đã có:

- **Trước nghiên cứu:** rà điều đã biết và câu hỏi chưa được trả lời để tránh lặp không cần thiết. Nghiên cứu lặp vẫn hợp lý khi bối cảnh thay đổi hoặc cần kiểm chứng lại.
- **Khi ưu tiên:** xem phạm vi bằng chứng, mức bất định, giá trị kỳ vọng và chi phí. Nhu cầu rõ không đồng nghĩa giải pháp bất kỳ cũng hiệu quả.
- **Khi lập lộ trình:** gắn các cơ hội với hiểu biết hiện có và việc học tiếp cần thực hiện trước khi tăng mức cam kết.
- **Trước ra mắt:** đối chiếu lời hứa sản phẩm với điều thực sự được kiểm chứng. Kết quả hiểu nguyên mẫu không chứng minh người dùng sẽ duy trì hành vi sau ra mắt.
- **Sau ra mắt:** bổ sung kết quả sử dụng thực tế, điều chỉnh hoặc giữ mở các giả thuyết cũ.
- **Khi bàn giao hoặc có thành viên mới:** dùng một đường đọc ngắn gồm vấn đề, insight, quyết định và kết quả thay vì gửi hàng chục đường dẫn không giải thích.

Một buổi chia sẻ nghiên cứu có thể tạo nhận biết ban đầu. Khả năng tìm lại nhiều tuần sau mới là phép thử xem hiểu biết ấy đã trở thành tài sản của nhóm hay chưa.

### Cách triển khai theo từng bước

1. Chọn một loại quyết định lặp lại, ví dụ cải thiện trải nghiệm đổi ca.
2. Thống nhất vài câu hỏi truy xuất và mẫu thẻ tối thiểu.
3. Chuyển một tập nhỏ nghiên cứu đang được dùng, chưa cần nhập toàn bộ lịch sử.
4. Kiểm tra tác vụ tìm kiếm với người không tham gia tạo nội dung.
5. Sửa cấu trúc, quyền và từ đồng nghĩa từ vấn đề quan sát được.
6. Giao chủ sở hữu và đưa công việc bảo trì vào nhịp vận hành.
7. Mở rộng sang chủ đề khác khi cách tổ chức đã thực sự dùng được.

Không chọn cách di chuyển hàng loạt trước rồi mới hỏi ai sẽ đọc. Kho gọn, có nguồn và được sử dụng thường hữu ích hơn kho lớn nhưng thiếu người chịu trách nhiệm.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể, Sai → Đúng |
|---|---|---|
| Đặt tiêu đề “Báo cáo cuối v7” và chỉ chia theo tên tác giả | Người mới không biết hỏi ai, không tìm theo vấn đề được; dễ dùng sai bản | Đổi thành tiêu đề có vai trò và vấn đề, cấp ID ổn định, thêm nhãn công việc. “Báo cáo cuối v7” → “ST-021 · Nhân viên xác nhận kết quả đổi ca” |
| Đếm phiếu hỗ trợ, bản chép CRM và slide dẫn lại như ba nguồn | Nhầm số tài liệu với tính độc lập, khiến một ý kiến trông như nhu cầu phổ biến | Lưu quan hệ “dẫn lại từ”, kiểm tra đơn vị và đối tượng. “3 nguồn xác nhận” → “1 phản hồi gốc được chép ở 3 nơi; chưa biết mức phổ biến” |
| Ghi insight “cần thêm thông báo đẩy” ngay từ câu “chưa biết đã xong chưa” | Trộn nhu cầu với giải pháp, bỏ qua nguyên nhân khác và phương án ít tốn kém hơn | Viết trở ngại có phạm vi, chuyển thông báo đẩy sang giả thuyết giải pháp và nêu cách kiểm chứng so sánh |
| Dùng ngày sửa chính tả như dấu hiệu bằng chứng mới | Không phân biệt cập nhật tài liệu với thời điểm thu thập; áp dụng kết quả của thiết kế cũ | Hiển thị riêng ngày thu thập, bối cảnh sản phẩm và ngày sửa; gắn “cần xác minh lại” khi luồng hoặc phân khúc thay đổi |
| Xóa tên rồi mở quyền toàn bộ bản ghi và ảnh lịch làm việc | Tổ hợp chi tiết vẫn có thể nhận diện người tham gia; đường dẫn và bản xem trước có thể làm lộ nguồn | Chuẩn bị bản tóm tắt tối thiểu được phép, rà ảnh, trích dẫn và liên kết; kiểm thử bằng vai trò người nhận trước khi mở quyền |
| Tìm đúng tài liệu nhưng bỏ qua giới hạn, vẫn đánh dấu tác vụ thành công | Thước đo chỉ chấm mở trang nên che việc hiểu sai bằng chứng | Đặt tiêu chí gồm đúng nguồn **và** đúng phạm vi; ví dụ mở ST-021 nhưng nói “mọi quản lý đều gặp vấn đề” phải tính là thất bại |
| Để thẻ “đang thử nghiệm” vô thời hạn hoặc xóa bản cũ khi cập nhật | Thiếu chủ sở hữu và điều kiện rà soát; không biết kết quả hoặc không tái dựng được quyết định cũ | Gắn người phụ trách và sự kiện rà soát; nối bản thay thế, lưu lý do đổi. “Đang thử” không rõ hạn → “EXP-008 chưa có kết quả; PM rà soát khi kết thúc thử nghiệm” |

## Bài thực hành

Bốn bài độc lập dưới đây dùng dữ liệu giả định riêng. Không cộng mẫu hay nguồn giữa các bài. Bài 1 kiểm tra tổ chức dữ liệu; Bài 2 xử lý nguồn trùng; Bài 3 xử lý biên quyền truy cập; Bài 4 tổng hợp thành quy trình vận hành.

### Bài 1. Chuẩn hóa một tài liệu để tìm lại

**Đầu vào:** sản phẩm KhoGọn có tài liệu R-011, tiêu đề hiện tại “Test cuối”. Nhóm Trải nghiệm nhập kho kiểm thử tác vụ tìm phiếu với 6 nhân viên kho tại 2 điểm kho trong cùng một công ty, ngày 3–4/6 của năm minh họa N. Bốn người chọn nhầm bộ lọc lần đầu. Tài liệu được sửa lỗi chính tả ngày 12/6/N, sử dụng giao diện bộ lọc phiên bản A. Bản ghi gốc chỉ nhóm nghiên cứu được xem; bản tổng hợp đã lược thông tin nhận diện được phép chia sẻ nội bộ. Chưa nghiên cứu trưởng ca, chưa đo hành vi ở nơi làm việc sau kiểm thử.

**Đầu ra:** điền bảng tối thiểu 10 trường metadata, viết tiêu đề mới, đề xuất 3 nhãn trên 3 trục khác nhau và một điều kiện rà soát. Bảng phải tách ngày thu thập với ngày sửa tài liệu và ghi rõ đơn vị mẫu.

### Bài 2. Không đếm nguồn dẫn lại thành bằng chứng độc lập

**Đầu vào:** với một vấn đề xuất báo cáo, kho có S1 là ghi chú cuộc gọi với người U1 ở tổ chức O1; S2 là phiếu hỗ trợ chép nguyên cuộc gọi S1; S3 là slide trích S2; S4 là phỏng vấn riêng U2 ở O1; S5 là phỏng vấn riêng U3 ở O2. Ba người đều tự thuật đã phải nhờ đồng nghiệp khi xuất báo cáo, chưa quan sát tác vụ hay đo tần suất sử dụng. S1–S5 thuộc cùng thời kỳ và cùng phiên bản sản phẩm.

**Đầu ra:** vẽ hoặc liệt kê quan hệ dẫn lại; đếm số bản tài liệu, số người và số tổ chức được xác định; viết một kết luận được phép và một kết luận không được phép. Giải thích vì sao các cuộc trao đổi riêng không tương đương với các tổ chức độc lập.

### Bài 3. Chia sẻ tổng hợp mà không làm rộng quyền nguồn

**Đầu vào:** Insight I-07 đã được phép chia sẻ dưới dạng tổng hợp nội bộ cho PM. Tệp nguồn RAW-07 chỉ dành cho nhóm nghiên cứu, chứa họ tên, số điện thoại và ảnh lịch ca có mã cửa hàng. PM cần biết căn cứ và giới hạn để chuẩn bị cuộc họp. Công cụ tìm kiếm đang trả về đoạn xem trước từ RAW-07 cho mọi người, dù khi mở tệp vẫn bị chặn. Nhóm còn có một bản chép lời đã lập chỉ mục từ cùng RAW-07. Việc chia sẻ ngoài tổ chức chưa được cho phép.

**Đầu ra:** lập bảng cho 3 lớp nội dung gồm đối tượng được xem và cách cung cấp cho PM; nêu ít nhất 4 bước xử lý lỗi xem trước, bao phủ bản chép lời; viết một ca kiểm thử chấp nhận bằng vai trò PM. Không giải bài bằng cách mở quyền RAW-07.

### Bài 4. Tổng hợp kho cho quyết định ưu tiên

Nhóm LịchNhóm đang cân nhắc ưu tiên thông báo đẩy để giảm số yêu cầu đổi ca bị gửi lại. Nhóm có các tài liệu giả định sau:

- **Tài liệu A:** báo cáo kiểm thử luồng hiện hành với 8 nhân viên tại 3 cửa hàng của cùng một tổ chức. Có 5 người đọc nhầm trạng thái ở lần đầu. Báo cáo chưa quan sát việc gửi lại ngoài thực tế. Được thu thập trước khi có thiết kế trạng thái mới.
- **Tài liệu B:** 6 phiếu hỗ trợ, trong đó 4 phiếu thuộc cùng một khách hàng tổ chức. Nội dung chủ yếu nói “chưa biết yêu cầu đã xong chưa”. Có tên, số điện thoại và ảnh chụp lịch làm việc của người liên hệ.
- **Tài liệu C:** slide bán hàng ghi “mọi khách hàng đều cần thông báo ngay”. Không có liên kết nguồn. Người làm slide cho biết phát biểu dựa trên một cuộc trao đổi của khách hàng trong tài liệu B.
- **Tài liệu D:** bản ghi quyết định cũ chọn thử làm rõ trạng thái trước khi thêm kênh thông báo. Có lý do và liên kết tới A, nhưng trạng thái thử nghiệm chưa được cập nhật.
- **Tài liệu E:** bản thử nghiệm cách diễn đạt trạng thái mới với 5 quản lý, 4 người hiểu đúng nhiệm vụ được giao. Không có nhân viên tham gia và không đo hành vi thực tế sau triển khai.

Bạn là người phụ trách vận hành kho. Hãy:

1. Đề xuất metadata tối thiểu để tra cứu và so sánh năm tài liệu.
2. Viết một phát biểu insight thận trọng từ những gì hiện có, kèm điều chưa biết.
3. Xác định tài liệu nào có quan hệ cùng nguồn; nêu các phép cộng hoặc suy rộng không hợp lệ.
4. Thiết kế đường tìm cho câu hỏi “có đủ bằng chứng ưu tiên thông báo đẩy chưa?”.
5. Nêu cách xử lý B trước khi chia sẻ nội bộ rộng hơn.
6. Đề xuất ba việc bảo trì ưu tiên và một phép kiểm thử truy xuất sau khi sửa kho.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

#### Bài 1

| Trường | Giá trị gợi ý |
|---|---|
| ID và loại | R-011; nghiên cứu kiểm thử tác vụ |
| Tiêu đề | Nhân viên kho chọn bộ lọc khi tìm phiếu trên giao diện A |
| Câu hỏi | Nhân viên kho có chọn đúng bộ lọc để tìm phiếu không? |
| Chủ sở hữu | Nhóm Trải nghiệm nhập kho |
| Phương pháp | Kiểm thử tác vụ; chưa phải đo hành vi sau triển khai |
| Thời gian thu thập | 3–4/6/N |
| Ngày sửa tài liệu | 12/6/N; chỉ sửa chính tả |
| Đối tượng và đơn vị mẫu | 6 người là nhân viên kho; tại 2 điểm kho thuộc 1 công ty |
| Bối cảnh | Bộ lọc phiên bản A |
| Phát hiện và giới hạn | 4/6 chọn nhầm lần đầu; chưa khảo sát trưởng ca, chưa đo nơi làm việc thực tế |
| Quyền và nguồn | Bản tổng hợp nội bộ dẫn về R-011; bản ghi gốc chỉ nhóm nghiên cứu |
| Điều kiện rà soát | Khi đổi bộ lọc hoặc định áp dụng cho trưởng ca; nhóm sở hữu xác minh lại |

Ba nhãn có thể là **công việc: tìm phiếu**, **vai trò: nhân viên kho**, **khu vực sản phẩm: bộ lọc**. Cách này giúp tìm theo nhu cầu thay vì theo tác giả. Không dùng 12/6/N như ngày của bằng chứng mới; đó chỉ là ngày sửa file. Nếu chưa biết trạng thái xuất bản hoặc vị trí cụ thể của bản ghi, ghi “chưa xác nhận, chủ sở hữu bổ sung” thay vì tự tạo dữ kiện.

#### Bài 2

- Quan hệ: **S1 → S2 → S3** là chuỗi dẫn lại. S4 và S5 là hai cuộc phỏng vấn riêng; liên kết cả năm tài liệu theo cùng chủ đề nhưng không gộp thành một nghiên cứu có cùng phương pháp.
- Có **5 bản tài liệu**, **3 người xác định**, **2 tổ chức xác định**. Có ba cuộc trao đổi gốc được mô tả, không phải năm nguồn độc lập. U1 và U2 cùng O1 nên có thể chịu chung quy trình; không gọi đó là ba tổ chức xác nhận.
- Kết luận được phép: “Ba người được trao đổi tại hai tổ chức tự thuật cần nhờ đồng nghiệp khi xuất báo cáo trong bối cảnh đã nêu; cần kiểm chứng cơ chế và phạm vi.”
- Không được phép: “Phần lớn khách hàng không thể tự xuất báo cáo.” Không có mẫu đại diện hoặc quan sát trực tiếp để kết luận mức phổ biến hay năng lực thực tế.

Đếm bản sao riêng làm tăng độ chắc chắn giả tạo, còn không ghi đơn vị tổ chức sẽ che sự phụ thuộc bối cảnh.

#### Bài 3

| Lớp | Đối tượng được xem theo đề | Cung cấp cho PM |
|---|---|---|
| I-07 tổng hợp | PM nội bộ | Bản đã được phép, chứa kết luận có phạm vi, giới hạn, mô tả phương pháp và đầu mối sở hữu |
| Bằng chứng trích dẫn đã chuẩn bị | Chỉ cấp theo phạm vi được duyệt | Nhóm nghiên cứu chuẩn bị đoạn tối thiểu phù hợp quyền; chưa có thì không tự chép từ RAW-07 |
| RAW-07 và bản chép lời nguồn | Nhóm nghiên cứu | Không mở quyền cho PM; khi cần, dùng quy trình yêu cầu hợp lệ |

Các bước sửa: (1) ngừng trả đoạn xem trước hạn chế cho người không được xem; (2) rà quyền và nội dung của bản chép lời vì nó dẫn xuất từ RAW-07; (3) cập nhật hoặc loại bỏ phần lập chỉ mục, đoạn lưu và bản xem trước liên quan theo thiết kế hệ thống; (4) rà I-07 để không còn ảnh lịch, thông tin liên hệ hoặc liên kết làm lộ nội dung ngoài phạm vi; (5) kiểm thử lại bằng vai trò PM rồi ghi chủ sở hữu và phạm vi đã kiểm tra. Chỉ chặn mở RAW-07 là chưa đủ vì phần tìm kiếm đã tiết lộ nội dung.

Ca chấp nhận: **Given** tài khoản PM không có quyền RAW-07 và bản chép lời; **When** tìm theo từ có trong bản ghi nguồn hoặc mở I-07; **Then** chỉ đọc được bản tổng hợp được phép, không thấy dữ liệu nhận diện trong kết quả, đoạn xem trước hay nội dung do công cụ tóm tắt. Không tự thử với dữ liệu thật nhạy cảm khi có thể dùng dữ liệu kiểm thử phù hợp. Việc cho phép tổng hợp nội bộ không đồng nghĩa được gửi ra ngoài.

#### Bài 4

**1. Metadata:** ít nhất cần ID, loại tài liệu, câu hỏi, chủ sở hữu, thời gian thu thập, ngày xuất bản hoặc cập nhật, vai trò và đơn vị mẫu, phương pháp, bối cảnh thiết kế, nguồn gốc, phạm vi chia sẻ, tình trạng bằng chứng, tài liệu liên quan và điều kiện rà soát. Với C, ghi rõ chưa truy nguyên đầy đủ và không coi phát biểu trên slide là kết luận đã xác minh.

**2. Phát biểu có thể chấp nhận:** “Trong các nguồn hiện có về một số nhân viên ở tổ chức được nghiên cứu, việc biết yêu cầu đổi ca đã hoàn tất hay chưa là một khó khăn cần làm rõ; quan sát tác vụ cho thấy sự nhầm lẫn với nhãn trạng thái cũ. Chưa đủ bằng chứng xác định mức phổ biến toàn sản phẩm, nguyên nhân gửi lại trong thực tế hoặc hiệu quả của thông báo đẩy.”

Không nên viết “mọi người cần thông báo đẩy”. Các nguồn chưa so sánh giải pháp này với những cách khác. Kết quả với quản lý ở E không tự xác nhận kết quả với nhân viên ở A.

**3. Nguồn trùng:** C dẫn lại một cuộc trao đổi đã có trong B nên không phải bằng chứng độc lập. B gồm 6 phiếu nhưng chỉ biết 4 phiếu thuộc một khách hàng tổ chức; chưa thể kết luận có 6 tổ chức hay 6 người khác nhau. Không cộng 5 người đọc nhầm ở A với 6 phiếu ở B thành 11 người. Cũng không cộng số hiểu đúng ở E vào mẫu A để tính hiệu quả trước–sau vì khác vai trò, nhiệm vụ và điều kiện.

**4. Đường tìm:** từ công việc “theo dõi kết quả đổi ca”, lọc vai trò, đọc thẻ tổng hợp có liên kết A và B đã chuẩn bị phù hợp quyền, xem C như nguồn dẫn lại, rồi mở D để biết lựa chọn cũ. Từ D, kiểm tra trạng thái thử nghiệm và E cùng giới hạn. Kết quả truy xuất đúng có thể là “chưa đủ bằng chứng để chốt giải pháp”, chứ không nhất thiết là một khuyến nghị triển khai.

**5. Xử lý B:** kiểm tra phạm vi sử dụng được phép, giữ dữ liệu gốc ở nơi hạn chế, chuẩn bị bản tóm tắt lược thông tin nhận diện và chi tiết không cần thiết. Kiểm tra ảnh chụp lịch, tên tổ chức, đặc điểm có thể nhận diện và quyền của các liên kết trước khi chia sẻ. Không đơn giản chuyển tiếp toàn bộ phiếu hỗ trợ.

**6. Ưu tiên bảo trì:** nối D với kết quả hoặc người sở hữu thử nghiệm; đánh dấu C là phát biểu chưa được xác minh và nối lại nguồn; bổ sung phạm vi vai trò, thiết kế và cảnh báo áp dụng cho A, E. Đồng thời việc kiểm soát dữ liệu nhạy cảm ở B cần được xử lý trước khi mở rộng truy cập. Phép kiểm thử: nhờ một PM không biết ca này tìm căn cứ cho lựa chọn giải pháp và giải thích vì sao E chưa đủ để khẳng định kết quả cho nhân viên. Chỉ đạt nếu người đó tìm được chuỗi nguồn và hiểu giới hạn, không chỉ tìm thấy slide C.

</details>

## Câu hỏi tự kiểm tra

1. Một thẻ insight đã xuất bản khác gì với một kết luận còn phù hợp cho quyết định hiện tại?
2. Tại sao định danh ổn định và liên kết hai chiều hữu ích hơn việc chép cùng một nguồn vào nhiều thư mục?
3. Kết quả tìm kiếm rỗng có đủ để kết luận nhóm chưa nghiên cứu vấn đề đó không? Nêu các khả năng cần kiểm tra.
4. Nếu người tìm mở đúng báo cáo nhưng suy kết quả của nhân viên thành kết quả của quản lý, tác vụ truy xuất có thành công không? Vì sao?
5. Tóm tắt do AI tạo từ nhiều trang có trở thành một nguồn xác nhận độc lập mới không? Người duyệt phải kiểm tra điều gì?
6. Trong một phiên kiểm tra giả định có 10 tác vụ, 8 tác vụ tìm đúng nguồn nhưng chỉ 6 trong số 8 giải thích đúng giới hạn. Tỷ lệ hoàn thành theo tiêu chí của bài là bao nhiêu, và vì sao không chỉ báo thời gian của các lượt thành công?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. **Xuất bản** nói về vòng đời và mức hoàn chỉnh của tài liệu; **còn phù hợp** nói về quan hệ giữa bằng chứng và câu hỏi hiện tại. Đổi luồng hay vai trò đích có thể khiến một thẻ đã xuất bản cần xác minh lại mà không xóa giá trị lịch sử của nó.
2. ID giữ được quan hệ khi đổi tiêu đề; liên kết hai chiều giúp truy về nguồn và tìm các quyết định bị ảnh hưởng khi nguồn đổi. Chép nguồn tạo nhiều bản không đồng bộ và có thể làm rộng quyền, nên không thay thế được mô hình quan hệ.
3. **Không.** Có thể thiếu chỉ mục, khác từ khóa, nhãn chưa thống nhất, hỏng liên kết hoặc không có quyền. Kiểm tra trong phạm vi được phép và hỏi đầu mối sở hữu trước khi đề xuất nghiên cứu lại; không tiết lộ sự tồn tại của tài liệu hạn chế nếu việc đó chưa được cho phép.
4. **Không thành công** theo tiêu chí đầy đủ. Tìm được trang chỉ hoàn thành bước định vị; suy rộng sai phạm vi có thể làm quyết định kém hơn, nên phải kiểm tra cách người tìm giải thích bằng chứng.
5. **Không.** Đó là bản dẫn xuất, có thể đếm trùng nguồn và bỏ sót ngữ cảnh. Kiểm tra nguồn gốc, quyền của người đọc, trích dẫn, giới hạn, phản chứng và việc tách quan sát khỏi suy luận trước khi dùng kết quả.
6. **6/10 = 60%**, vì chỉ sáu tác vụ đạt cả đúng nguồn và đúng giới hạn. Thời gian chỉ trên lượt thành công bỏ khỏi phép đo những người thất bại hoặc bỏ cuộc; cần báo số thất bại riêng và dùng cùng tiêu chí, bộ tác vụ tương đương khi so sánh.

</details>

## Checklist nghiệm thu

### Trước khi xuất bản một nghiên cứu hoặc insight

- [ ] Có câu hỏi, đối tượng, thời gian thu thập và bối cảnh sản phẩm rõ ràng.
- [ ] Tách quan sát trực tiếp, diễn giải và giả thuyết giải pháp.
- [ ] Nguồn có thể truy nguyên trong đúng phạm vi quyền truy cập.
- [ ] Có giới hạn, phản chứng hoặc ghi rõ chưa tìm thấy phản chứng trong phạm vi đã xét.
- [ ] Đếm đúng đơn vị, không gộp nguồn dẫn lại thành nguồn độc lập.
- [ ] Tiêu đề và nhãn hỗ trợ cách người khác thực sự tìm kiếm.
- [ ] Có chủ sở hữu và điều kiện rà soát phù hợp.
- [ ] Không chứa dữ liệu nhạy cảm vượt quá nhu cầu và phạm vi được phép.

### Trước khi tái sử dụng cho một quyết định

- [ ] Đối chiếu phân khúc, vai trò và hoàn cảnh mới với nguồn; ghi rõ phần khớp và phần ngoài phạm vi.
- [ ] Kiểm tra thay đổi sản phẩm hoặc quy trình từ lúc thu thập; gắn cảnh báo nếu cần xác minh lại.
- [ ] Tìm bản thay thế, nghiên cứu mới và kết quả thử nghiệm liên quan; ghi lại kết quả kiểm tra hoặc khoảng trống.
- [ ] Giải thích được nguồn hỗ trợ câu hỏi hiện tại ở điểm nào, không chọn chỉ vì trùng từ khóa.
- [ ] Ghi rõ bằng chứng đủ cho mức cam kết nào và việc học còn thiếu trước khi tăng cam kết.
- [ ] Hồ sơ quyết định có điều đã biết, điều chưa biết, người chịu trách nhiệm và điều kiện xem lại.

## Kết luận

Kho nghiên cứu tốt giữ được cả hiểu biết và đường đi tới hiểu biết ấy. Cấu trúc, metadata, nhãn và công cụ tìm kiếm chỉ là phương tiện để người làm sản phẩm tiếp cận đúng bằng chứng, hiểu đúng phạm vi và nối nó với quyết định. Khi có người chịu trách nhiệm, quy trình bảo trì vừa sức và kiểm tra truy xuất bằng tác vụ thật, nghiên cứu cũ mới tiếp tục giúp đội ngũ xác định vấn đề, kiểm chứng giả thuyết, ưu tiên, lập lộ trình và học từ kết quả ra mắt mà không lặp lại những sai lầm đã biết.

## Tài liệu tham khảo

- [GOV.UK Service Manual — Analyse a research session](https://www.gov.uk/service-manual/user-research/analyse-a-research-session): tra cách tách quan sát, nhóm mẫu hình, rút phát hiện và xác định hành động; hỗ trợ kiểm tra chuỗi từ dữ liệu đến insight.
- [GOV.UK Service Manual — Sharing user research findings](https://www.gov.uk/service-manual/user-research/sharing-user-research-findings): tra cách viết và chia sẻ phát hiện có đủ ngữ cảnh để đội ngũ dùng cho quyết định và lộ trình.
- [GOV.UK Service Manual — Managing user research data and participant privacy](https://www.gov.uk/service-manual/user-research/managing-user-research-data-participant-privacy): tra tổ chức dữ liệu, phạm vi sử dụng, quyền truy cập và quản lý lưu giữ; đây là hướng dẫn trong bối cảnh GOV.UK, không thay chính sách hay tư vấn pháp lý áp dụng cho tổ chức của bạn.
- [Dublin Core Metadata Initiative — DCMI Metadata Terms](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/): tra nghĩa các thuộc tính như định danh, nguồn, quan hệ, quyền truy cập, ngày tạo và ngày sửa để thiết kế metadata nhất quán. Các trường trong bài là mẫu vận hành minh họa, không phải một hồ sơ tuân thủ DCMI bắt buộc.
