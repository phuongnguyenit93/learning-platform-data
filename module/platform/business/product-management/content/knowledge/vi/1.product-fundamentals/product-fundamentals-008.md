# Hệ thống tài liệu, quyết định và bằng chứng trong quản trị sản phẩm

> **Trọng tâm bài học:** Thiết kế chuỗi tài liệu giúp truy từ công việc đang làm về quyết định, giả thuyết và bằng chứng, rồi đưa kết quả trở lại vòng ưu tiên. **Nguyên tắc cốt lõi:** Tách điều đã quan sát khỏi điều suy luận và điều được phê duyệt; mỗi thông tin quan trọng phải có nguồn chính, phạm vi áp dụng và người chịu trách nhiệm cập nhật.

## Mục tiêu học tập

- Phân biệt bằng chứng, diễn giải, giả thuyết, quyết định và yêu cầu triển khai.
- Thiết kế một bộ tài liệu tối thiểu với nơi lưu, người phụ trách và trạng thái rõ ràng.
- Ghi lại quyết định cùng phương án đã cân nhắc, căn cứ và điều kiện xem xét lại.
- Truy ngược từ một hạng mục đang làm đến vấn đề và bằng chứng ban đầu.
- Đọc kết quả sau ra mắt mà không biến tương quan, lời hứa hoặc ý kiến thành kết luận chắc chắn.

Một nhóm sản phẩm có thể có nhiều tài liệu nhưng vẫn không trả lời được ba câu hỏi: **Vì sao đang làm việc này? Dựa vào đâu để tin rằng nó đáng làm? Khi nào cần đổi quyết định?** Khi câu trả lời nằm rải rác trong cuộc họp, tin nhắn và trí nhớ cá nhân, nhóm dễ xây đúng yêu cầu nhưng giải sai vấn đề.

Trong quản trị sản phẩm, hệ thống tài liệu cần nối được vấn đề của người dùng với giả thuyết, định vị, ưu tiên, lộ trình, triển khai và kết quả đo lường. Mục đích không phải tạo thêm giấy tờ. Mục đích là giúp nhóm ra quyết định có thể giải thích, phối hợp mà không lệ thuộc vào một người và điều chỉnh hướng đi khi xuất hiện bằng chứng mới. Bài học này thuộc phần tổng quan sản phẩm của module PRODUCT_MANAGEMENT.

Các sản phẩm, mã hồ sơ và số liệu trong bài đều là **tình huống giả lập phục vụ học tập**, không phải kết quả nghiên cứu hay kinh doanh thực tế.

## 1. Bắt đầu từ câu hỏi cần trả lời, không bắt đầu từ công cụ

Giả sử nhóm đang xây **Đơn Gọn**, một sản phẩm quản lý đơn cho cửa hàng nhỏ. Trong một cuộc họp, có người nói: “Khách cần bảng điều khiển đẹp hơn”. Một người khác nhớ rằng khách cần nhắc việc. Trong backlog lại xuất hiện hạng mục “Thêm biểu đồ doanh thu”. Ba phát biểu này có thể đang nói về ba vấn đề khác nhau.

Nếu chỉ lưu danh sách tính năng, nhóm chưa biết:

- Khách nào đang gặp khó khăn, trong tình huống nào?
- Hành vi hay sự cố nào đã được quan sát?
- Mức độ ảnh hưởng đã được đo hay mới được suy đoán?
- Vì sao chọn biểu đồ thay vì nhắc việc, sửa luồng thao tác hoặc không làm gì?
- Ai đã quyết định, phạm vi quyết định đến đâu?
- Kết quả nào sẽ khiến nhóm tiếp tục, dừng hoặc thay đổi?

Một hệ thống tài liệu hữu ích phải trả lời được các câu hỏi đó với chi phí duy trì hợp lý. Một nhóm nhỏ có thể dùng một trang tổng hợp và vài bảng liên kết. Một tổ chức lớn có thể cần kho nghiên cứu, hệ thống quản lý công việc và kho phân tích riêng. Hai cách đều có thể tốt nếu thông tin có chủ sở hữu, tìm được và không mâu thuẫn âm thầm.

**Phép thử đơn giản:** một đồng nghiệp mới có tìm được lý do của một tính năng, căn cứ hiện có và quyết định đang có hiệu lực mà không phải hỏi người viết tài liệu không?

## 2. Chuỗi truy vết từ vấn đề đến kết quả

Hệ thống nên thể hiện được chuỗi lập luận sau:

```mermaid
flowchart TD
    A["Mục tiêu sản phẩm và nhóm người dùng"] --> B["Vấn đề cần giải quyết"]
    C["Bằng chứng và phản chứng"] --> B
    B --> D["Giả thuyết về giá trị hoặc giải pháp"]
    D --> E["Các phương án và phép kiểm chứng"]
    E --> F["Quyết định, phạm vi, điều kiện xem xét lại"]
    F --> G["Yêu cầu triển khai và kế hoạch ra mắt"]
    G --> H["Kết quả đo lường và điều đã học"]
    H --> I["Cập nhật vấn đề, giả thuyết, ưu tiên hoặc định vị"]
    I --> A
    H --> C
```

Đây là quan hệ logic, không phải quy trình cứng chỉ được đi từ trên xuống. Khi kỹ sư phát hiện một ràng buộc mới, nhóm có thể quay lại đánh giá phương án. Khi kết quả ra mắt trái kỳ vọng, nhóm có thể phải sửa giả định về vấn đề thay vì tiếp tục bổ sung tính năng.

### Năm loại nội dung không nên nhập làm một

| Loại nội dung | Câu hỏi nó trả lời | Ví dụ trong Đơn Gọn |
|---|---|---|
| Bằng chứng | Đã quan sát hoặc đo được gì? | Trong phiên quan sát SH-03, nhân viên mở ba màn hình để tìm các đơn chưa xác nhận. |
| Diễn giải | Quan sát đó có thể có nghĩa gì? | Việc chuyển qua lại giữa các màn hình có thể làm tăng khả năng bỏ sót. |
| Giả thuyết | Điều gì có thể đúng và cần kiểm chứng? | Một danh sách tập trung có thể giúp cửa hàng xử lý đơn chưa xác nhận kịp hơn. |
| Quyết định | Nhóm chọn làm gì trong điều kiện nào? | Thử danh sách tập trung với 12 cửa hàng đủ điều kiện, chưa triển khai đại trà. |
| Yêu cầu | Hệ thống phải hoạt động như thế nào? | Danh sách hiển thị đơn đủ điều kiện, sắp theo thời gian tạo; thao tác xác nhận phải cập nhật trạng thái nhất quán. |

Diễn giải hợp lý vẫn có thể sai. Một yêu cầu chi tiết vẫn có thể phục vụ một giả thuyết yếu. Một quyết định được phê duyệt chỉ xác nhận rằng nhóm đã chọn hướng hành động, không làm cho giả thuyết tự động trở thành sự thật.

Khi viết, có thể dùng các nhãn ngắn như `Quan sát`, `Diễn giải`, `Giả thuyết`, `Chưa biết`, `Đã quyết định`. Nhãn giúp người đọc hiểu mức độ chắc chắn mà không phải đoán từ giọng văn.

## 3. Thiết kế bộ tài liệu tối thiểu

Không nhất thiết tạo một tệp cho mỗi loại dưới đây. Một tài liệu ngắn có thể chứa nhiều phần. Điều quan trọng là mỗi câu hỏi có một nơi trả lời rõ ràng, không có hai bản cùng tự nhận là bản hiện hành cho cùng một thông tin.

| Thành phần | Nội dung cốt lõi | Ai thường phụ trách nội dung? | Khi nào cần cập nhật? |
|---|---|---|---|
| Trang chỉ mục sản phẩm | Các đường dẫn chính, chủ sở hữu, trạng thái và cách tìm thông tin | PM hoặc người điều phối được giao | Khi đổi người phụ trách, vị trí tài liệu hoặc trạng thái lớn |
| Định hướng và định vị | Người dùng ưu tiên, vấn đề, giá trị khác biệt, mục tiêu và điều không tập trung | PM cùng người chịu trách nhiệm chiến lược | Khi giả định chiến lược thay đổi |
| Hồ sơ vấn đề hoặc cơ hội | Đối tượng, hoàn cảnh, tác động, bằng chứng và điều chưa biết | PM phối hợp nghiên cứu, thiết kế, dữ liệu | Khi có bằng chứng làm thay đổi cách hiểu vấn đề |
| Kho bằng chứng | Ghi nhận quan sát, dữ liệu, nguồn gốc, phạm vi và hạn chế | Người thực hiện nghiên cứu hoặc phân tích | Khi thu thập mới, sửa sai hoặc phát hiện dữ liệu không hợp lệ |
| Sổ giả thuyết | Phát biểu có thể kiểm chứng, rủi ro, mức tin cậy và bước học tiếp theo | Nhóm sản phẩm | Khi có kết quả kiểm chứng |
| Kế hoạch kiểm chứng | Câu hỏi, phương pháp, mẫu, cách đo, tiêu chí và giới hạn | Người phụ trách phép thử | Trước khi chạy và khi có thay đổi cần ghi nhận |
| Nhật ký quyết định | Lựa chọn, phương án khác, lý do, người quyết định, điều kiện xem lại | Người được giao ghi nhận; người quyết định xác nhận | Khi quyết định được chốt, thay thế hoặc xem xét lại |
| Bản mô tả giải pháp hoặc PRD | Phạm vi, luồng, quy tắc, yêu cầu, tiêu chí chấp nhận, ngoài phạm vi | PM, thiết kế và kỹ thuật cùng đóng góp | Khi thay đổi có ảnh hưởng đến việc triển khai |
| Backlog và lộ trình | Công việc thực hiện, thứ tự ưu tiên, kết quả kỳ vọng, phụ thuộc và mức cam kết | Nhóm giao hàng và người phụ trách ưu tiên | Theo nhịp lập kế hoạch và khi có thay đổi đáng kể |
| Hồ sơ ra mắt | Đối tượng mở tính năng, cách theo dõi, hỗ trợ, điều kiện dừng hoặc thu hồi | Người điều phối ra mắt cùng các bộ phận liên quan | Trước ra mắt và khi có sự cố hoặc thay đổi phạm vi |
| Từ điển chỉ số và báo cáo kết quả | Định nghĩa phép đo, nguồn dữ liệu, kết quả, giới hạn và hành động tiếp theo | Dữ liệu cùng người phụ trách kết quả | Khi đổi định nghĩa, nguồn hoặc có kết quả mới |

PRD là viết tắt của *Product Requirements Document*, thường được hiểu là tài liệu mô tả yêu cầu sản phẩm. Nó không cần dài theo một khuôn cố định. Một thay đổi nhỏ có thể chỉ cần một trang; thay đổi ảnh hưởng nhiều luồng, dữ liệu hoặc bộ phận cần mô tả đủ để tránh hiểu khác nhau.

### Bản hiện hành có thẩm quyền cho từng loại thông tin

“Một nguồn thông tin chuẩn” không nhất thiết là “một phần mềm chứa tất cả”. Có thể quy định:

- Nhật ký quyết định là nơi xác nhận quyết định nào đang có hiệu lực.
- PRD hiện hành là nơi mô tả phạm vi và hành vi đã thống nhất.
- Hệ thống công việc là nơi xem ai đang làm gì và trạng thái triển khai.
- Từ điển chỉ số là nơi xác định cách tính; báo cáo phân tích là nơi lưu một lần tính cụ thể.
- Kho nghiên cứu là nơi lưu bằng chứng và giới hạn của bằng chứng.

Một trang giới thiệu có thể tóm tắt những nội dung này nhưng phải dẫn về nguồn tương ứng. Không duy trì ba bản sao của cùng một yêu cầu rồi hy vọng chúng luôn giống nhau.

### Phiên bản tối giản cho một nhóm nhỏ

Có thể bắt đầu bằng bốn nơi:

1. Trang định hướng và chỉ mục.
2. Hồ sơ từng cơ hội, chứa vấn đề, bằng chứng tóm tắt, giả thuyết và quyết định liên quan.
3. Bảng công việc, liên kết về hồ sơ cơ hội và mô tả yêu cầu.
4. Hồ sơ phép thử và kết quả, dùng chung từ điển chỉ số.

Chỉ tách thêm tài liệu khi quy mô, quyền truy cập hoặc nhu cầu sử dụng thực sự khác nhau. Không bắt nhóm điền một biểu mẫu dài cho mọi chỉnh sửa nhỏ.

## 4. Ghi bằng chứng sao cho có thể kiểm tra lại

Một con số không kèm định nghĩa hoặc một câu trích dẫn không kèm bối cảnh rất dễ bị sử dụng sai. Hồ sơ bằng chứng cần lưu đủ để người khác hiểu **nó được tạo ra thế nào và được dùng để trả lời câu hỏi nào**.

### Mẫu thẻ bằng chứng

```text
Mã: EV-017
Câu hỏi nghiên cứu: Cửa hàng phát hiện đơn cần xử lý bằng cách nào?
Loại: Quan sát quy trình làm việc
Nguồn gốc: Phiên SH-03, biên bản đã ẩn danh, đoạn ghi nhận 12–16
Thời điểm và phạm vi: Tuần 1; ca chiều; một cửa hàng thuộc nhóm thử nghiệm
Cách chọn người tham gia: Tuyển từ nhóm cửa hàng đồng ý tham gia nghiên cứu
Quan sát: Nhân viên mở ba màn hình để tìm các đơn chưa xác nhận
Diễn giải sơ bộ: Quy trình bị phân mảnh; chưa xác định nguyên nhân chính
Giới hạn: Một phiên; chưa biết tần suất ở cửa hàng khác
Liên quan: OPP-004, HYP-006
Người phụ trách: Người nghiên cứu được phân công
Quyền truy cập: Bản tóm tắt cho nhóm; dữ liệu gốc giới hạn theo vai trò
Trạng thái: Hợp lệ trong phạm vi ghi nhận
```

Mã hồ sơ dùng để liên kết ổn định, không có ý nghĩa chứng nhận chất lượng. Số thứ tự lớn không làm bằng chứng đáng tin hơn.

### Chọn bằng chứng theo câu hỏi

Không có một thang xếp hạng đơn giản mà mọi dữ liệu định lượng đều mạnh hơn mọi quan sát định tính.

| Câu hỏi | Nguồn có thể phù hợp | Giới hạn cần nhớ |
|---|---|---|
| Người dùng đang làm việc theo cách nào, vì sao họ gặp khó? | Quan sát thao tác, phỏng vấn theo tình huống cụ thể | Khó suy ra mức độ phổ biến từ một nhóm nhỏ |
| Hiện tượng xảy ra bao nhiêu lần trong tập dữ liệu nào? | Nhật ký sự kiện đã kiểm tra, dữ liệu vận hành | Sự kiện có thể thiếu hoặc định nghĩa không khớp với hành vi thật |
| Người dùng có hiểu giải pháp đề xuất không? | Thử nghiệm khả dụng với nhiệm vụ cụ thể | Hoàn thành tác vụ trong thử nghiệm chưa chứng minh nhu cầu hay khả năng trả tiền |
| Thay đổi có tạo ra tác động không? | Thử nghiệm có nhóm so sánh thích hợp hoặc thiết kế đánh giá phù hợp | So sánh trước–sau đơn thuần có thể bị nhiễu bởi mùa vụ, thành phần mẫu và thay đổi khác |
| Người dùng có sẵn lòng đổi hành vi hoặc chi trả không? | Hành vi sử dụng, cam kết có chi phí, thử nghiệm thương mại phù hợp | Lời nói “tôi sẽ dùng” có thể khác hành vi thực tế |

### Sáu câu hỏi kiểm tra chất lượng

1. **Nguồn có trực tiếp không?** Đây là lời người dùng, ghi nhận của người quan sát hay bản tóm tắt qua nhiều người?
2. **Mẫu có phù hợp không?** Người tham gia có thuộc phân khúc đang quyết định không? Có bỏ sót người đã rời sản phẩm không?
3. **Phép đo có hợp lệ không?** Chỉ số đo điều nhóm quan tâm hay chỉ đo một dấu hiệu thay thế?
4. **Phạm vi có rõ không?** Kết quả thuộc thời gian, phiên bản, thị trường và tập người dùng nào?
5. **Có lời giải thích khác không?** Nhóm có tìm dữ kiện trái với giả thuyết không?
6. **Có thể kiểm tra lại không?** Người được phép có tìm thấy nguồn, cách tính và các bước xử lý không?

Các bằng chứng được lặp lại từ cùng một nguồn không trở thành các nguồn độc lập. Năm bản trình bày cùng trích một cuộc phỏng vấn vẫn chỉ dẫn về một cuộc phỏng vấn.

### Không xóa mâu thuẫn bằng cách tóm tắt quá mức

Giả sử bốn cửa hàng được quan sát gặp khó khi chuyển màn hình, nhưng hai cửa hàng không gặp vì đã có một người chuyên xử lý đơn. Không nên viết “Cửa hàng nhỏ đều cần danh sách tập trung”. Nên ghi:

> Trong sáu cửa hàng được quan sát, bốn nơi có dấu hiệu gián đoạn khi tìm đơn cần xử lý. Hai nơi còn lại phân công một người chuyên trách. Chưa biết khác biệt đến từ quy mô, phân công công việc hay công cụ đang dùng.

Cách ghi này giữ lại một giả thuyết phân khúc: nhu cầu có thể mạnh hơn ở cửa hàng có nhiều người luân phiên xử lý đơn. Mâu thuẫn trở thành đầu vào cho nghiên cứu tiếp theo, thay vì bị coi là chi tiết gây phiền.

## 5. Từ bằng chứng đến giả thuyết có thể kiểm chứng

Tài liệu vấn đề nên tách **điều người dùng muốn đạt được** khỏi **giải pháp nhóm đang thích**.

Phát biểu yếu:

> Người dùng cần tính năng danh sách tập trung.

Phát biểu tốt hơn:

> Khi nhiều nhân viên cùng xử lý đơn, người phụ trách khó biết đơn nào vẫn chưa được xác nhận, dẫn đến một số đơn vượt thời gian xử lý mục tiêu. Nhóm chưa biết vấn đề chủ yếu do cách hiển thị, phân công hay thông báo.

Phát biểu thứ hai cho phép cân nhắc nhiều phương án. Nó cũng chỉ rõ phần chưa biết, giúp tránh biến một đề xuất thành “nhu cầu đã được chứng minh”.

Một giả thuyết giá trị có thể viết theo mẫu:

```text
Với [nhóm người dùng và hoàn cảnh],
nếu [thay đổi hoặc cơ chế được đề xuất],
thì [hành vi hoặc kết quả kỳ vọng] sẽ thay đổi,
vì [lý do dựa trên hiểu biết hiện tại].

Kiểm chứng bằng: [cách quan sát hoặc đo]
Điều khiến nhóm giảm tin cậy: [kết quả hoặc phản chứng cụ thể]
Giới hạn: [những gì phép thử không thể kết luận]
```

Ví dụ HYP-006:

> Với cửa hàng có nhiều người luân phiên xử lý đơn, danh sách tập trung các đơn chưa xác nhận có thể giúp giảm tỷ lệ đơn vượt thời gian xác nhận mục tiêu, vì nhân viên không phải tổng hợp trạng thái từ nhiều màn hình. Nhóm sẽ thử trong phạm vi nhỏ, kiểm tra cả hành vi thực tế lẫn độ tin cậy dữ liệu. Nếu có sử dụng nhưng kết quả không đổi, cần xem lại cơ chế tác động; nếu không sử dụng, cần tìm hiểu khả năng tìm thấy và sự phù hợp với quy trình.

Tách các rủi ro có thể kiểm chứng riêng: người dùng có cần giá trị này không, có sử dụng được không, hệ thống có thực hiện ổn định không và giải pháp có phù hợp về chi phí vận hành không. Một buổi thử khả dụng không giải quyết được tất cả các rủi ro đó.

Mức tin cậy có thể ghi bằng mô tả như “thấp, do chỉ có phỏng vấn”, “trung bình trong phân khúc đã quan sát”, hoặc “chưa biết”. Nếu dùng điểm số, cần nêu ý nghĩa của từng mức. Không gán xác suất chính xác chỉ vì biểu mẫu có ô phần trăm.

## 6. Viết nhật ký quyết định để giữ lại lý do

Quyết định sản phẩm thường diễn ra trong điều kiện thông tin chưa đủ. Chờ bằng chứng hoàn hảo có thể quá tốn kém; bỏ qua sự bất định lại khiến nhóm tự tin quá mức. Nhật ký quyết định giúp ghi rõ nhóm biết gì, chưa biết gì và chấp nhận rủi ro nào.

### Mẫu hồ sơ quyết định

```text
Mã và tên: DEC-009 | Thử danh sách đơn chưa xác nhận
Trạng thái: Được chấp thuận, có giới hạn
Người quyết định: Vai trò có quyền quyết định trong phạm vi này
Người tham vấn: Thiết kế, kỹ thuật, dữ liệu, hỗ trợ khách hàng
Ngày quyết định và phiên bản: Ghi tại thời điểm chốt

Câu hỏi cần quyết định:
Phương án nào giúp nhóm kiểm chứng rủi ro giá trị tiếp theo với chi phí phù hợp?

Bối cảnh và mục tiêu:
Liên kết OPP-004; chưa xác định chắc nguyên nhân của chậm xác nhận.

Phương án:
A. Danh sách tập trung trong phạm vi thử nghiệm
B. Thêm thông báo nhắc việc
C. Hướng dẫn quy trình hiện tại, chưa phát triển tính năng mới
D. Chưa can thiệp, thu thập thêm dữ liệu

Căn cứ:
EV-017 và các ghi nhận liên quan; chỉ số nền; hạn chế tuyển mẫu.

Lựa chọn và lý do:
Chọn A trong phạm vi nhỏ để kiểm tra cơ chế tìm đơn cần xử lý.
Chưa chọn B vì chưa biết người dùng thiếu nhắc việc hay thiếu tổng quan.

Đánh đổi và rủi ro:
Có thể chỉ chuyển điểm nghẽn sang bước tiếp theo; cần kiểm tra tác dụng phụ.

Phạm vi được phép:
12 cửa hàng đủ điều kiện; chưa cam kết mở cho toàn bộ khách hàng.

Điều kiện xem xét lại:
Dữ liệu không tin cậy; chỉ số an toàn xấu đi; hết cửa sổ thử nghiệm;
hoặc bằng chứng mới làm thay đổi hiểu biết về vấn đề.

Người theo dõi và bước tiếp theo:
Phân công người kiểm tra dữ liệu, người tổng hợp kết quả và mốc đánh giá.

Liên kết:
HYP-006, EXP-003, PRD-011, MET-002.
```

### Phân biệt người viết, người góp ý và người quyết định

Người ghi biên bản chưa chắc là người có thẩm quyền phê duyệt. PM không mặc nhiên được quyết mọi vấn đề về kỹ thuật, ngân sách, dữ liệu hay vận hành. Nhóm cần thống nhất quyền quyết định theo phạm vi:

- Ai chịu trách nhiệm chốt lựa chọn?
- Ai phải được tham vấn vì quyết định ảnh hưởng trực tiếp đến công việc hoặc rủi ro của họ?
- Ai cần được thông báo sau khi chốt?
- Nếu chưa thống nhất được, vấn đề được đưa đến ai và vào thời điểm nào?

Có thể ghi ý kiến chưa đồng thuận cùng lý do mà không trì hoãn vô thời hạn. Một quyết định được chốt không cần giả vờ rằng mọi người đều đồng ý.

### Không viết lại quá khứ cho đẹp

Sau thử nghiệm, nhóm có thể phát hiện lựa chọn ban đầu chưa tốt. Hãy thêm kết quả và tạo bản ghi thay thế khi đổi hướng. Đừng sửa lý do cũ thành “chúng tôi vốn đã biết” sau khi có kết quả.

Ví dụ quan hệ trạng thái trong hồ sơ Đơn Gọn:

```text
DEC-009: Được chấp thuận → Đã thực hiện; liên kết quyết định tiếp nối DEC-014
DEC-014: Chưa mở rộng; hoàn tất kiểm tra dữ liệu và chỉ số bảo vệ rồi xem lại
```

Chỉ đánh dấu một quyết định là “được thay thế” khi bản mới thực sự thay đổi lựa chọn có hiệu lực; ghi thêm kết quả hoặc việc cần kiểm tra không tự động thay thế quyết định cũ.

Giữ lịch sử cần thiết giúp học từ quyết định trong bối cảnh lúc đó. Nếu dữ liệu gốc chứa thông tin không nên lưu, xử lý theo chính sách dữ liệu thay vì giữ lại vô thời hạn chỉ để bảo toàn lịch sử.

### Mức độ ghi chép theo rủi ro

Với thay đổi nhỏ, dễ đảo ngược, một bản ghi vài dòng có thể đủ. Với thay đổi khó thu hồi, ảnh hưởng nhiều người dùng hoặc có chi phí vận hành lớn, cần phân tích phương án và điều kiện dừng rõ hơn. Giá trị của tài liệu nằm ở việc giảm hiểu nhầm và rủi ro, không nằm ở số trang.

## 7. Nối quyết định với ưu tiên, lộ trình và triển khai

Tài liệu có thể đầy đủ ở từng nơi nhưng đứt liên kết giữa các nơi. Chẳng hạn, PRD mô tả tính năng chi tiết nhưng không dẫn đến mục tiêu; roadmap có ngày giao nhưng không ghi giả định; backlog chứa nhiều công việc mà không còn lý do ưu tiên.

Một bảng truy vết gọn có thể như sau:

| Đối tượng | Mã minh họa | Liên kết cần có |
|---|---|---|
| Kết quả mong muốn | OUT-002 | Vấn đề và định nghĩa phép đo |
| Cơ hội | OPP-004 | Phân khúc, hoàn cảnh, bằng chứng và phản chứng |
| Giả thuyết | HYP-006 | Cơ chế kỳ vọng, điều kiện bác bỏ hoặc giảm tin cậy |
| Phép thử | EXP-003 | Quyết định cho phép chạy, thiết kế đo và phạm vi |
| Quyết định | DEC-009 | Phương án, căn cứ và điều kiện xem lại |
| Yêu cầu | PRD-011 | Quyết định đang có hiệu lực, tiêu chí chấp nhận |
| Công việc | TASK-041 | Phần yêu cầu được thực hiện, phụ thuộc và trạng thái |
| Kết quả | RES-003 | Phiên bản phép thử, dữ liệu, kết luận có giới hạn |

Không cần dán mọi mã vào mọi chỗ. Một liên kết đến hồ sơ gốc có tổ chức tốt thường đủ để truy tiếp. Quan hệ phải có ý nghĩa: “tham khảo thêm” mơ hồ kém hữu ích hơn “thực hiện quyết định DEC-009” hoặc “kết quả của EXP-003”.

### Khi ưu tiên tính năng

Hồ sơ ưu tiên nên cho thấy kết quả dự kiến, độ bao phủ, chi phí, phụ thuộc và mức bất định. Nếu dùng một công thức chấm điểm, lưu cả đầu vào và lý do ước lượng. Điểm cao không thay thế cho quyết định; một điểm số được xây từ nhiều giả định yếu vẫn là một ước lượng yếu.

Trong Đơn Gọn, “danh sách tập trung” được chọn để kiểm chứng một cơ chế cụ thể, không phải vì nó đã được chứng minh là giải pháp tốt nhất. Lộ trình nên ghi “kiểm chứng khả năng giảm đơn chậm xác nhận” thay vì biến kết quả chưa chắc chắn thành lời hứa “giảm chậm xác nhận 50%”.

### Khi mô tả yêu cầu

Tài liệu yêu cầu cần phân biệt:

- **Kết quả mong muốn:** người xử lý dễ nhận biết đơn cần hành động.
- **Phạm vi giải pháp:** danh sách tập trung cho nhóm thử nghiệm, chưa gồm tự động phân công.
- **Quy tắc và hành vi:** điều kiện xuất hiện trong danh sách, thứ tự, cập nhật trạng thái, xử lý lỗi và quyền thao tác.
- **Tiêu chí chấp nhận:** các điều kiện để xác nhận phần mềm đáp ứng phạm vi đã thống nhất.
- **Tiêu chí thành công sản phẩm:** các tín hiệu để đánh giá giải pháp có tạo giá trị sau khi được sử dụng.

“Danh sách tải được và lọc đúng” là tiêu chí chấp nhận. “Tỷ lệ đơn quá hạn giảm trong phạm vi đánh giá” là tiêu chí kết quả. Hoàn thành loại thứ nhất chưa chứng minh loại thứ hai.

### Khi thay đổi phạm vi

Không cần đưa mọi chỉnh sửa câu chữ vào quy trình phê duyệt. Nhưng khi thay đổi ảnh hưởng hành vi, phép đo, chi phí, đối tượng hoặc lời cam kết, cần ghi:

1. Điều gì đổi và vì sao.
2. Quyết định hoặc yêu cầu nào bị ảnh hưởng.
3. Người có trách nhiệm xác nhận thay đổi.
4. Nơi nào cần cập nhật và ai cần biết.

Ví dụ đổi ngưỡng “chậm xác nhận” từ 30 phút sang 60 phút sẽ làm thay đổi ý nghĩa chỉ số. Không thể chỉ sửa bộ lọc báo cáo rồi so sánh với kết quả cũ như thể định nghĩa chưa đổi.

## 8. Sản phẩm mẫu: hồ sơ thử nghiệm của Đơn Gọn

### 8.1. Bối cảnh và giới hạn

Nhóm đã quan sát quy trình tại sáu cửa hàng tự nguyện. Bốn nơi có nhiều nhân viên luân phiên và gặp khó khi tìm đơn chưa xử lý; hai nơi có người chuyên trách và không ghi nhận khó khăn tương tự trong phiên quan sát. Đây là tín hiệu để nghiên cứu phân khúc, chưa phải tỷ lệ đại diện cho mọi cửa hàng.

Nhóm chọn thử danh sách tập trung tại 12 cửa hàng đáp ứng tiêu chí đã ghi trước: có nhiều người luân phiên xử lý, có dữ liệu thời điểm tạo và xác nhận đủ dùng, đồng ý tham gia. Hai giai đoạn đo liên tiếp có độ dài bằng nhau. Thiết kế chỉ so sánh trước–sau, **không có phân nhóm ngẫu nhiên và không có nhóm đối chứng**.

### 8.2. Định nghĩa phép đo trước khi xem kết quả

Hồ sơ MET-002 ghi:

```text
Tên: Tỷ lệ đơn chậm xác nhận trong tập đủ điều kiện
Đơn vị: Phần trăm số đơn
Đơn vị quan sát: Một đơn, định danh bằng mã đơn duy nhất

Đơn đủ điều kiện:
- Được tạo trong khung giờ cửa hàng có nhân sự xử lý theo lịch đã ghi nhận
- Có dữ liệu hợp lệ và đã quan sát đủ 30 phút kể từ thời điểm tạo
- Không phải đơn kiểm thử hoặc bản ghi trùng

Đơn chậm xác nhận:
- Đơn đủ điều kiện chưa được xác nhận trong vòng 30 phút kể từ lúc tạo
- Đơn được xác nhận sau 30 phút vẫn thuộc nhóm chậm
- Đơn bị hủy trước khi xác nhận không tự động bị loại khỏi mẫu;
  áp dụng cùng quy tắc và báo cáo riêng số hủy để tránh che giấu thay đổi

Tử số: Số đơn chậm xác nhận trong tập đủ điều kiện
Mẫu số: Tổng số đơn đủ điều kiện
Công thức: Tử số / Mẫu số × 100%
Quy ước mốc 30 phút: Xác nhận đúng mốc được tính là kịp
Quy tắc chốt dữ liệu: Chờ đủ cửa sổ quan sát của mọi đơn trước khi tính
Phân tích bổ sung: Theo cửa hàng và ca làm việc
```

Ngưỡng 30 phút là quy ước của tình huống học tập, không phải chuẩn chung cho mọi sản phẩm. Khi dùng thực tế, nhóm cần chọn ngưỡng phù hợp với giá trị người dùng và hoạt động vận hành.

Các chỉ số bảo vệ cần có định nghĩa riêng, chẳng hạn tỷ lệ hủy đơn và số thao tác xác nhận nhầm. Hồ sơ phép thử phải nêu mức biến động nào sẽ khiến nhóm dừng hoặc kiểm tra ngay. Không mặc định rằng chỉ số chính cải thiện thì mọi tác động khác đều chấp nhận được.

### 8.3. Kết quả giả lập và cách diễn giải

Sau khi kiểm tra dữ liệu, báo cáo RES-003 có số liệu:

| Giai đoạn | Đơn đủ điều kiện | Đơn chậm xác nhận | Tỷ lệ |
|---|---:|---:|---:|
| Trước thử nghiệm | 300 | 75 | 25% |
| Trong thử nghiệm | 300 | 42 | 14% |

Chênh lệch là `14% − 25% = −11 điểm phần trăm`. Mức giảm tương đối là `(25% − 14%) / 25% = 44%`. Không gọi chênh lệch 11 điểm phần trăm là “giảm 11%” vì hai cách diễn đạt có ý nghĩa khác nhau.

Kết luận phù hợp:

> Trong dữ liệu của nhóm thử nghiệm, tỷ lệ đơn chậm xác nhận giảm từ 25% xuống 14% giữa hai giai đoạn. Kết quả tạo tín hiệu tích cực cho giả thuyết, nhưng thiết kế trước–sau chưa loại trừ thay đổi về lượng việc, cơ cấu đơn, nhân sự hoặc hiệu ứng được hỗ trợ trong thử nghiệm.

Kết luận vượt bằng chứng:

> Danh sách tập trung chắc chắn làm giảm 44% đơn chậm ở mọi cửa hàng.

Chưa được kết luận triển khai đại trà chỉ từ bảng trên. Cần kiểm tra thêm:

- Kết quả có tập trung ở một vài cửa hàng hay nhất quán tương đối giữa các nơi?
- Hai giai đoạn có khác nhau về nhân sự, ca làm hoặc kiểu đơn không?
- Nhóm có đang đo tổng số đơn nhưng nhầm chúng là các quan sát độc lập hoàn toàn không? Nhiều đơn trong cùng cửa hàng có thể chịu cùng điều kiện vận hành.
- Sự kiện xác nhận có được ghi giống nhau trước và sau không?
- Chỉ số bảo vệ và phản hồi về xác nhận nhầm ra sao?
- Nhân viên có thực sự dùng danh sách hay được hỗ trợ bằng cách khác?

Hai mẫu số đều bằng 300 không tự bảo đảm tính tương đương. Tỷ lệ gộp theo đơn cũng không đồng nghĩa với tỷ lệ trung bình theo cửa hàng; cửa hàng có nhiều đơn sẽ có trọng số lớn hơn trong tỷ lệ gộp.

### 8.4. Quyết định tiếp theo phải tách khỏi kết quả

Giả sử chỉ số bảo vệ chưa được kiểm tra đầy đủ. Nhóm có thể ghi nhận số liệu hiện có nhưng chưa có căn cứ kết luận thử nghiệm đạt toàn bộ tiêu chí. Một quyết định hợp lý là hoàn tất kiểm tra chất lượng dữ liệu và tác dụng phụ trước khi cân nhắc mở rộng.

Nếu sau đó có đủ điều kiện để tiếp tục, quyết định mới có thể là thiết kế phép thử có nhóm so sánh phù hợp hoặc mở rộng có kiểm soát. Hồ sơ cần ghi rõ đó là **lựa chọn quản trị dưới bất định**, không phải phép suy ra tự động từ một con số đẹp.

Kết quả này cũng có thể điều chỉnh định vị: nhóm chỉ có tín hiệu ban đầu ở cửa hàng nhiều người luân phiên, chưa có căn cứ mở rộng thông điệp thành “giải pháp cho mọi cửa hàng”. Bằng chứng về một phân khúc không tự chuyển sang phân khúc khác.

### 8.5. Bộ hồ sơ đầu ra và quy tắc nghiệm thu

Sau vòng đánh giá trên, nhóm đóng gói một bản chỉ mục bàn giao. Các mã dưới đây là mã hồ sơ nội bộ của tình huống giả lập, không phải liên kết đến tệp có thật:

| Hồ sơ | Nội dung được chốt tại lần bàn giao | Người phụ trách theo vai trò | Trạng thái và liên kết |
|---|---|---|---|
| OPP-004 | Khó phát hiện đơn chưa xử lý tại cửa hàng nhiều nhân viên luân phiên | PM | Còn cần kiểm chứng mức phổ biến; dẫn EV-017 và ghi nhận của cả sáu cửa hàng |
| HYP-006 | Danh sách tập trung có thể giảm đơn chậm; chưa tách được tác động của hỗ trợ và nhân sự | PM cùng nghiên cứu | Chưa xác nhận quan hệ nhân quả; dẫn EXP-003 |
| DEC-009 | Cho phép thử giới hạn tại 12 cửa hàng, không cho phép mở đại trà | Trưởng nhóm sản phẩm | Phạm vi thử đã thực hiện; giữ nguyên lý do và căn cứ lúc chốt |
| PRD-011 | Danh sách đơn chưa xác nhận, chưa có tự động phân công | PM cùng kỹ thuật | Phạm vi của EXP-003; việc giao phần mềm không đồng nghĩa đạt kết quả sản phẩm |
| MET-002 | Đơn vị là đơn duy nhất đủ điều kiện; cửa sổ 30 phút; đúng mốc là kịp | Phân tích dữ liệu | Định nghĩa dùng cho cả hai giai đoạn; thay đổi phải có phiên bản khác |
| RES-003 | 75/300 = 25% trước thử; 42/300 = 14% khi thử; giảm 11 điểm phần trăm | Phân tích dữ liệu | Ghi nhận kết quả mô tả; chưa đủ chỉ số bảo vệ để kết luận thành công |
| DEC-014 | Chưa mở rộng; hoàn tất kiểm tra chỉ số bảo vệ, tính tương đương dữ liệu và kết quả theo cửa hàng trước khi xét phép thử tiếp | Trưởng nhóm sản phẩm | Có hiệu lực cho quyết định chưa mở rộng; dẫn DEC-009, RES-003 và MET-002 |

**Bản ghi quyết định DEC-014 hoàn chỉnh cho lần đánh giá:**

```text
Câu hỏi: Có mở rộng danh sách tập trung sau EXP-003 không?
Thời điểm chốt: Phiên đánh giá sau hai giai đoạn đo của EXP-003.
Người chốt: Trưởng nhóm sản phẩm; PM chịu trách nhiệm cập nhật chỉ mục.
Tham vấn: Nghiên cứu, kỹ thuật, phân tích dữ liệu và hỗ trợ khách hàng.
Phương án A: Mở đại trà ngay; không chọn vì chưa đủ dữ liệu bảo vệ.
Phương án B: Chưa mở rộng, hoàn tất kiểm tra; được chọn.
Phương án C: Dừng hướng giải pháp; chưa chọn vì còn tín hiệu tích cực cần làm rõ.
Căn cứ: RES-003, MET-002; tỷ lệ gộp giảm nhưng thiết kế chỉ là trước–sau.
Đánh đổi: Chậm mở rộng để tránh khuếch đại tác dụng phụ chưa được kiểm tra.
Phạm vi: Không thêm cửa hàng; không cam kết hiệu quả cho phân khúc khác.
Việc tiếp: Phân tích dữ liệu kiểm tra hủy, xác nhận nhầm và kết quả từng cửa hàng;
nghiên cứu kiểm tra thay đổi quy trình; kỹ thuật đối chiếu sự kiện hai giai đoạn.
Mốc xem lại: Khi ba kiểm tra trên hoàn tất, hoặc sớm hơn nếu phát hiện rủi ro
cho người dùng; PM tập hợp kết quả để trưởng nhóm sản phẩm ra quyết định mới.
Thông báo nội bộ: PM cập nhật chỉ mục, PRD và lộ trình về trạng thái chưa mở rộng.
Lịch sử: Bổ sung quyết định tiếp nối DEC-009, không sửa ngược căn cứ của DEC-009.
```

Quy tắc xử lý kết quả và trường hợp biên của hồ sơ:

| Điều kiện quan sát | Hành động với dữ liệu và tài liệu | Giới hạn quyết định |
|---|---|---|
| Số liệu chính hợp lệ nhưng chỉ số bảo vệ chưa kiểm tra đủ, như RES-003 hiện tại | Lưu kết quả mô tả và danh sách việc còn thiếu trong DEC-014 | Chưa mở rộng; không gắn nhãn “thử nghiệm thành công” |
| Đơn chưa đủ 30 phút tại thời điểm trích xuất | Đánh dấu chờ đủ cửa sổ, lùi thời điểm chốt báo cáo; không tự gán “kịp” | Không dùng báo cáo chưa chốt để ra quyết định mở rộng |
| Sự kiện xác nhận được ghi khác nhau giữa hai giai đoạn | Ghi sự cố chất lượng dữ liệu, rà lại cách tính và tạo bản báo cáo hiệu chỉnh có liên kết bản cũ | Chưa so sánh hiệu quả cho đến khi phép đo tương thích |
| Dữ liệu và chỉ số bảo vệ đã được kiểm tra đầy đủ | Bổ sung báo cáo rồi trình phương án phép thử có nhóm so sánh phù hợp | Vẫn cần quyết định mới; bảng không tự cấp quyền mở rộng |

**Tiêu chí chấp nhận bộ hồ sơ khi bàn giao:**

- **Given** người đọc mở TASK-041, **When** truy căn cứ triển khai, **Then** tìm được PRD-011 → DEC-009 → OPP-004 và bằng chứng, không chỉ một đường dẫn tới backlog.
- **Given** người đọc xem RES-003, **When** kiểm tra chênh lệch, **Then** tìm được MET-002, hai tử số/mẫu số, kết luận mô tả và giới hạn trước–sau.
- **Given** có yêu cầu đổi ngưỡng từ 30 lên 60 phút, **When** cập nhật phép đo, **Then** tạo phiên bản định nghĩa mới và ghi ảnh hưởng đến so sánh, không ghi đè âm thầm MET-002.
- **Given** người chỉ có quyền xem bản tổng hợp, **When** mở chỉ mục, **Then** không xem được dữ liệu gốc giới hạn quyền qua liên kết, tệp đính kèm hoặc lịch sử phiên bản.

Ba lựa chọn thiết kế cần giữ khi áp dụng bộ hồ sơ:

1. **Tách kết quả khỏi quyết định:** RES-003 ghi điều đo được, DEC-014 ghi hành động được phép; nhờ đó con số tích cực không tự biến thành quyền ra mắt.
2. **Liên kết theo câu hỏi thay vì sao chép:** định nghĩa nằm tại MET-002, báo cáo chỉ dẫn tới đúng phiên bản, giúp tránh hai mẫu số khác nhau cùng mang một tên chỉ số.
3. **Giữ lịch sử và điều kiện xem lại:** DEC-009 giữ bối cảnh ban đầu; DEC-014 có người chốt, người theo dõi và sự kiện đánh giá tiếp, nên bàn giao không mất lý do hoặc bỏ quên việc còn thiếu.

## 9. Tổ chức vòng đời, quyền truy cập và trách nhiệm cập nhật

### Mỗi tài liệu cần một “nhãn nhận diện” ngắn

Thông thường chỉ cần:

```text
Tên / mã:
Chủ sở hữu nội dung:
Trạng thái:
Cập nhật gần nhất:
Phạm vi áp dụng:
Liên kết đến bản thay thế, nếu có:
Mốc hoặc điều kiện rà soát tiếp theo:
```

“Cập nhật gần nhất” không đồng nghĩa với “vẫn đúng”. Một nghiên cứu cũ có thể còn hữu ích cho câu hỏi ổn định; một báo cáo mới có thể không áp dụng cho phân khúc hiện tại. Cần đọc cả phạm vi và giả định.

### Trạng thái tài liệu khác với trạng thái sự thật

Có thể dùng vòng đời:

```text
Nháp → Đang tham vấn → Có hiệu lực → Được thay thế / Lưu trữ
```

Đây là trạng thái sử dụng tài liệu. Một PRD “có hiệu lực” vẫn có thể chứa giả thuyết chưa kiểm chứng. Một báo cáo “hoàn tất” vẫn có thể kết luận “chưa đủ dữ liệu”. Trạng thái phê duyệt và mức tin cậy của nội dung phải được thể hiện riêng.

Khi tài liệu được thay thế, đặt thông báo rõ và liên kết đến bản mới. Không xóa âm thầm khiến các đường dẫn cũ đưa người đọc đến ngõ cụt hoặc một bản không còn biết có hiệu lực hay không.

### Bảo vệ thông tin mà vẫn giữ khả năng học hỏi

Kho nghiên cứu có thể chứa thông tin khách hàng, bản ghi cuộc gọi hoặc số liệu kinh doanh nhạy cảm. Cần:

- Chỉ thu thập và lưu những dữ liệu cần thiết cho mục đích nghiên cứu đã xác định.
- Tách bản tổng hợp đã giảm thông tin nhận diện khỏi dữ liệu gốc có quyền truy cập hạn chế.
- Dùng mã người tham gia; kiểm tra cả ảnh chụp, tên tệp và nội dung trích dẫn để tránh lộ danh tính ngoài ý muốn.
- Chia sẻ theo vai trò và nhu cầu công việc; không mặc định mọi người cần xem dữ liệu thô.
- Quy định thời hạn lưu và xử lý dữ liệu không còn cần thiết theo chính sách áp dụng.
- Khi chia sẻ ra ngoài nhóm, kiểm tra cả tệp đính kèm, bình luận, lịch sử phiên bản và các liên kết có thể mở rộng quyền xem.

Một bản tóm tắt không có tên vẫn có thể nhận diện người tham gia qua hoàn cảnh đặc thù. Ẩn tên không tự bảo đảm đã ẩn danh đầy đủ.

### Không để quyết định chỉ nằm trong tin nhắn

Trao đổi trực tiếp và tin nhắn rất hữu ích để xử lý nhanh. Sau khi chốt điều ảnh hưởng đến phạm vi hoặc ưu tiên, người phụ trách nên cập nhật bản ghi chính và gửi lại đường dẫn tóm tắt. Thông báo cần nói **điều gì đã đổi, ai bị ảnh hưởng và cần làm gì**, không chỉ gửi “đã cập nhật tài liệu”.

Nếu dùng công cụ AI để tóm tắt nghiên cứu hoặc soạn bản nháp, phải kiểm tra nguồn, con số, trích dẫn và giới hạn. Không đưa dữ liệu nhạy cảm vào công cụ chưa được cho phép. Một đoạn tổng hợp trôi chảy không thay thế cho bằng chứng và không được tạo ra lời khách hàng chưa từng nói.

## 10. Đưa hệ thống vào nhịp làm việc hằng ngày

Hệ thống chỉ sống được khi việc cập nhật gắn với những lúc nhóm thực sự cần quyết định.

| Thời điểm | Thao tác ngắn nên thực hiện | Kết quả cần có |
|---|---|---|
| Trước buổi quyết định | Gửi câu hỏi, phương án và căn cứ hiện có | Người tham gia biết cần quyết điều gì |
| Trong buổi quyết định | Tách điều đã biết, điều chưa biết và đánh đổi | Tránh thảo luận vòng quanh một giả định ngầm |
| Sau khi chốt | Ghi lựa chọn, người chịu trách nhiệm và điều kiện xem lại | Không phải đoán ý từ biên bản dài |
| Khi chuyển sang triển khai | Kiểm tra liên kết từ yêu cầu đến quyết định và mục tiêu | Nhóm hiểu điều bắt buộc và điều có thể điều chỉnh |
| Trước ra mắt | Xác nhận phép đo, hỗ trợ, đối tượng mở và điều kiện dừng | Có khả năng phát hiện vấn đề và phản ứng |
| Sau cửa sổ đánh giá | Ghi kết quả, giới hạn, quyết định tiếp theo | Việc học quay lại ưu tiên và lộ trình |
| Khi đổi hướng hoặc bàn giao | Cập nhật chỉ mục, bản thay thế và việc đang chờ | Người mới biết thông tin nào còn hiệu lực |

Không cần tổ chức thêm cuộc họp chỉ để giữ tài liệu đẹp. Có thể cập nhật ngay trong nhịp lập kế hoạch, nghiên cứu và đánh giá vốn đã có.

### Dấu hiệu hệ thống đang tạo giá trị

- Nhóm tìm được căn cứ và quyết định mà không cần nhờ đúng một người.
- Mâu thuẫn giữa các bản được phát hiện sớm và giải quyết ở nguồn chính.
- Người mới hiểu được bối cảnh của công việc đang làm.
- Kết quả thử nghiệm làm thay đổi ít nhất một giả định, quyết định hoặc bước học tiếp theo khi cần.
- Công sức cập nhật tương xứng với rủi ro và mức sử dụng của tài liệu.

Nếu cần đánh giá hiệu quả hệ thống, có thể quan sát thời gian tìm thông tin, số lần triển khai nhầm do yêu cầu mâu thuẫn hoặc chất lượng bàn giao. Không lấy số trang hay số tài liệu tạo mới làm chỉ số thành công mặc định.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa thực tế |
|---|---|---|
| Ghi ý kiến người có chức vụ cao thành “nhu cầu thị trường” | Nhóm không còn biết đâu là giả định | Ghi rõ người nêu, bối cảnh và bước kiểm chứng cần có |
| Gom mọi phản hồi thành yêu cầu tính năng | Mất vấn đề nền và khả năng chọn giải pháp khác | Lưu tình huống, mục tiêu của người dùng và tác động trước đề xuất |
| Chỉ lưu bằng chứng ủng hộ | Tự củng cố niềm tin ban đầu | Thêm mục phản chứng và điều chưa giải thích được |
| Dùng bản trình bày bán hàng làm nguồn yêu cầu | Thông điệp thuyết phục bị nhầm thành cam kết triển khai | Dẫn về quyết định và PRD có hiệu lực; tách lời hứa khỏi đề xuất |
| Backlog được xem như chiến lược | Hạng mục tích lũy nhưng không rõ giá trị | Liên kết hạng mục với kết quả và dọn những việc không còn căn cứ |
| Tạo nhiều bản sao để “tiện xem” | Bản sao trở nên mâu thuẫn | Giữ một nguồn chính; các nơi khác tóm tắt và liên kết |
| Chỉ số thiếu mẫu số hoặc cửa sổ đo | Không thể so sánh hay kiểm tra | Ghi định nghĩa, loại trừ, mốc thời gian và nguồn tính |
| Đổi tiêu chí sau khi thấy kết quả | Làm kết quả trông thành công hơn thực tế | Giữ tiêu chí ban đầu, ghi thay đổi và lý do như một phiên bản mới |
| Quyết định không có người theo dõi | Điều kiện xem lại bị bỏ quên | Giao người và mốc hoặc sự kiện đánh giá cụ thể |
| Buộc mọi thay đổi đi qua cùng một quy trình nặng | Nhóm né ghi chép hoặc chậm phản ứng | Điều chỉnh độ sâu theo hậu quả và khả năng đảo ngược |
| Đóng dự án ngay sau khi giao tính năng | Không biết đã tạo giá trị hay chưa | Tách hoàn tất triển khai khỏi hoàn tất đánh giá kết quả |

## Bài thực hành

Bốn bài dưới đây độc lập; chỉ dùng dữ kiện của từng bài, không cộng các mẫu nghiên cứu hoặc đơn hàng giữa các bài.

### Bài 1. Tách loại thông tin trước khi ghi vào kho bằng chứng

Ứng dụng Lịch Hẹn có bốn phát biểu trong bản nháp:

1. “Trong phiên QS-01, người tham gia mở lại lịch ba lần để kiểm tra giờ hẹn.”
2. “Người tham gia có thể không nhận ra giờ hẹn đã được lưu.”
3. “Nếu hiển thị xác nhận sau khi lưu thì người dùng sẽ ít mở lại lịch để kiểm tra hơn.”
4. “Trưởng nhóm đã chấp thuận thử thông báo xác nhận với nhóm nội bộ; chưa mở cho khách hàng.”

**Đầu ra:** Lập bảng phân loại từng phát biểu thành bằng chứng, diễn giải, giả thuyết hoặc quyết định. Viết thêm một câu giới hạn của QS-01 và một yêu cầu triển khai có thể kiểm tra được, không khẳng định giải pháp đã hiệu quả.

### Bài 2. Xử lý biên trước khi chốt báo cáo chỉ số

Một phép thử độc lập định nghĩa đơn chậm là đơn chưa xác nhận trong 30 phút; đúng mốc 30 phút là kịp. Chỉ tính đơn hợp lệ không trùng đã quan sát đủ cửa sổ. Tất cả đơn bên dưới được tạo trong ca có nhân sự, không phải đơn kiểm thử. Báo cáo trích xuất lúc 11:00 cùng ngày:

| Mã đơn | Tạo lúc | Xác nhận lúc | Ghi chú |
|---|---|---|---|
| A | 10:00 | 10:30 | Bản ghi duy nhất |
| B | 10:05 | 10:36 | Bản ghi gốc |
| B | 10:05 | 10:36 | Bản sao trùng mã B |
| C | 10:10 | Chưa xác nhận | Bản ghi duy nhất |
| D | 10:40 | Chưa xác nhận | Bản ghi duy nhất |

Quy tắc chốt báo cáo là chờ đủ cửa sổ của toàn bộ đơn trong tập này. **Đầu ra:** Phân loại từng dòng; tính tỷ lệ tạm thời từ các đơn đã đủ cửa sổ; nêu thời điểm sớm nhất có thể chốt và vì sao chưa được công bố tỷ lệ tạm thời là kết quả cuối cùng.

### Bài 3. Khôi phục bản hiện hành và kiểm tra quyền chia sẻ

Nhóm Bàn Nhỏ có PRD-A bản 1 “có hiệu lực”, phạm vi thử 10 khách hàng theo DEC-A. Một bản sao PRD-A bản 2 còn “nháp” viết mở cho toàn bộ khách hàng và được ghim nhầm lên chỉ mục. Gói bàn giao cho nhóm đối tác chưa được gửi; gói này có ảnh chụp lộ email người tham gia và bình luận cũ chứa liên kết tới dữ liệu nghiên cứu thô. Trưởng nhóm sản phẩm là người chốt thay đổi phạm vi, PM quản lý chỉ mục, người nghiên cứu quản lý dữ liệu gốc.

**Đầu ra:** Viết thông báo trạng thái 2–3 câu để đặt trên chỉ mục; lập danh sách ít nhất bốn bước sửa có người phụ trách và điều kiện hoàn tất trước khi chia sẻ gói bàn giao. Không tự phê duyệt mở rộng hay coi xóa email nhìn thấy là đã xử lý xong mọi rủi ro.

### Bài 4. Tổng hợp hồ sơ quyết định thiếu căn cứ

Một nhóm sản phẩm giả lập viết trong tài liệu:

> Khách đều muốn tìm kiếm nâng cao. Bốn người đã đề nghị. Nhóm sẽ giao vào đợt tới vì đây là ưu tiên cao nhất. Chỉ cần số lượt tìm kiếm tăng 20% là thành công.

Thông tin hiện có:

- Bốn phản hồi đến từ cùng một doanh nghiệp đang dùng sản phẩm, trong đó hai phản hồi là do cùng một người gửi ở hai kênh.
- Một phiên quan sát cho thấy nhân viên không tìm thấy đơn vì nhập mã có khoảng trắng ở đầu; chưa quan sát nhu cầu kết hợp nhiều điều kiện lọc.
- Nhóm chưa có định nghĩa sự kiện tìm kiếm, chưa phân biệt lượt tìm kiếm lặp lại do không thấy kết quả với lượt tìm kiếm thành công.
- Chưa có ước lượng kỹ thuật, chưa kiểm tra ảnh hưởng đến lộ trình và chưa có người chốt ưu tiên.

Hãy hoàn thành bốn việc:

1. Tách nội dung thành bằng chứng, diễn giải, giả thuyết và quyết định chưa được chốt.
2. Viết một thẻ bằng chứng không làm tăng giả tạo số nguồn độc lập.
3. Soạn bản ghi quyết định nháp, nêu ít nhất ba phương án và thông tin cần có trước khi cam kết.
4. Đề xuất cách đo phù hợp hơn với mục tiêu tìm được đơn, kèm một giới hạn của phép đo.

### Đáp án gợi ý

<details>
<summary>Mở đáp án và giải thích cho Bài 1–4</summary>

#### Bài 1

| Phát biểu | Phân loại | Lý do |
|---|---|---|
| 1 | Bằng chứng | Ghi hành vi cụ thể trong phiên có mã, chưa nói nguyên nhân |
| 2 | Diễn giải | Đề xuất một cách giải thích, không phải điều đã trực tiếp quan sát |
| 3 | Giả thuyết | Nêu thay đổi và kết quả kỳ vọng, còn cần kiểm chứng |
| 4 | Quyết định | Có người chốt, hành động được phép và giới hạn phạm vi |

Giới hạn: QS-01 chỉ ghi nhận một người trong một phiên, chưa xác định mức phổ biến hoặc nguyên nhân việc mở lại lịch. Yêu cầu kiểm tra được: “Sau khi lưu thành công một lịch hẹn, hiển thị xác nhận có ngày và giờ vừa lưu; nếu lưu thất bại, không hiển thị xác nhận thành công.” Yêu cầu này mô tả hành vi của giải pháp, không chứng minh người dùng sẽ bớt kiểm tra lại.

#### Bài 2

A đủ cửa sổ và kịp vì xác nhận đúng 30 phút. B gốc đủ cửa sổ và chậm vì xác nhận sau 31 phút; dòng B sao bị loại do trùng mã. C đủ cửa sổ và chậm vì đến 11:00 vẫn chưa xác nhận. D mới được quan sát 20 phút nên còn chờ, không được gán kịp hay chậm trong phép tính lúc 11:00.

Tỷ lệ **tạm thời** là `2/3 × 100% ≈ 66,7%`, chỉ mô tả ba đơn đủ cửa sổ. Sớm nhất 11:10 mới đủ cửa sổ cho D, còn cần dữ liệu xác nhận cập nhật và kiểm tra hợp lệ trước khi chốt. Không thể suy trước tỷ lệ cuối vì D có thể kịp hoặc chậm; quy tắc đã chọn yêu cầu chờ toàn bộ tập, không đổi mẫu số để có con số thuận lợi.

#### Bài 3

Thông báo mẫu: “PRD-A bản 1 là bản có hiệu lực cho thử nghiệm 10 khách hàng theo DEC-A. Bản 2 là nháp chưa được chấp thuận, không phải căn cứ mở rộng. Gói bàn giao chưa sẵn sàng chia sẻ vì còn cần rà soát dữ liệu nhận diện và quyền truy cập.”

| Bước sửa | Phụ trách | Điều kiện hoàn tất |
|---|---|---|
| Sửa chỉ mục dẫn bản 1, đánh dấu bản 2 là nháp | PM | Người đọc không nhầm hai bản là cùng có hiệu lực |
| Kiểm tra thay đổi mở rộng và ghi trạng thái chưa phê duyệt | Trưởng nhóm sản phẩm cùng PM | Không có công việc hoặc lời cam kết mở rộng dựa vào bản nháp |
| Tạo bản tổng hợp đã giảm nhận diện, xử lý ảnh chụp và nội dung kèm theo | Người nghiên cứu | Không còn email hay chi tiết cho phép nhận diện ngoài phạm vi được chia sẻ |
| Rà bình luận, lịch sử phiên bản, tệp đính kèm và quyền của liên kết | Người nghiên cứu cùng chủ sở hữu tài liệu | Đối tác không xem được dữ liệu thô hoặc phiên bản nhạy cảm ngoài quyền đã cho phép |
| Kiểm tra gói bàn giao theo đúng quyền người nhận trước khi gửi | PM | Nội dung và quyền của toàn bộ gói phù hợp đối tượng nhận |

Cần sửa cả nguồn điều hướng lẫn quyền truy cập vì bản hiện hành sai gây triển khai sai, còn xóa tên ở bề mặt không loại bỏ thông tin trong lịch sử hoặc liên kết.

#### Bài 4

**Tách mức độ chắc chắn:** bốn phản hồi không phải bốn người độc lập; với hai phản hồi từ cùng một người, có tối đa ba người gửi, nhưng chưa biết chính xác số người khác nhau. Tất cả đều thuộc một doanh nghiệp. Chưa có căn cứ nói “khách đều muốn”. Quan sát về khoảng trắng gợi ý một vấn đề chuẩn hóa đầu vào, chưa chứng minh cần tìm kiếm nâng cao. “Giao đợt tới” và “ưu tiên cao nhất” đang là đề xuất chưa được xác nhận về phạm vi, nguồn lực và thẩm quyền.

**Thẻ bằng chứng mẫu:** mã EV-S01; nguồn là phản hồi từ một doanh nghiệp; giữ quan hệ giữa các phản hồi trùng người; ghi riêng quan sát thất bại do khoảng trắng. Phần giới hạn nêu mẫu tập trung ở một khách hàng và chưa biết mức phổ biến. Không cộng bốn phản hồi thành bốn nguồn xác nhận độc lập.

**Các phương án có thể cân nhắc:** sửa cách xử lý khoảng trắng; cải thiện thông báo và hướng dẫn nhập mã; kiểm chứng nhu cầu bộ lọc nâng cao; hoặc tạm chưa phát triển và nghiên cứu thêm. Bản ghi nháp cần câu hỏi quyết định, người có quyền chốt, chi phí ước lượng, ảnh hưởng lộ trình và cách học tiếp theo. Chưa cam kết ngày giao khi các điều kiện này chưa rõ.

**Phép đo gần mục tiêu hơn:** tỷ lệ nhiệm vụ tìm đúng đơn được hoàn thành trong một cửa sổ thời gian đã thống nhất, với mẫu số là các nhiệm vụ đủ điều kiện. Trong thử nghiệm khả dụng, có thể xác minh “đúng đơn” bằng nhiệm vụ và quan sát. Nếu đo qua sự kiện sản phẩm, mở trang một đơn chỉ là dấu hiệu thay thế, chưa chắc người dùng tìm đúng đơn họ cần. Cần kiểm tra độ phù hợp của dấu hiệu đó. Số lượt tìm kiếm tăng có thể phản ánh nhu cầu cao hơn hoặc việc người dùng phải thử đi thử lại; tự nó chưa chứng minh cải thiện.

Nhiều đáp án có thể hợp lý nếu giữ rõ dữ kiện, mức bất định, người quyết định và cách kiểm chứng. Mục tiêu của bài tập là tạo một hồ sơ giúp nhóm ra quyết định tốt hơn, không phải tìm cách hợp thức hóa sẵn tính năng được đề xuất.

</details>

## Câu hỏi tự kiểm tra

1. Một PRD đã phê duyệt có biến giả thuyết giá trị trong PRD thành sự thật không? Vì sao?
2. “Một nguồn thông tin chuẩn” có bắt buộc toàn bộ nhóm dùng chung một phần mềm không?
3. Vì sao không sửa ngược lý do của quyết định cũ khi kết quả thử nghiệm đã khác kỳ vọng?
4. Phân biệt tiêu chí chấp nhận phần mềm và tiêu chí thành công sản phẩm bằng một ví dụ ngắn.
5. Trong RES-003, vì sao mức giảm tương đối 44% chưa chứng minh danh sách tập trung gây ra thay đổi đó?
6. Điều gì có thể xảy ra nếu chia sẻ bản tổng hợp đã xóa tên nhưng vẫn giữ liên kết dữ liệu thô và lịch sử phiên bản?

<details>
<summary>Mở đáp án và giải thích cho câu hỏi 1–6</summary>

1. **Không.** Phê duyệt xác nhận phạm vi hành động được phép, còn giả thuyết phải dựa trên bằng chứng kiểm chứng; có thể triển khai đúng PRD mà không tạo giá trị.
2. **Không.** Cần một bản có thẩm quyền cho từng loại thông tin và liên kết rõ giữa chúng. Dùng công cụ khác nhau vẫn phù hợp nếu không duy trì nhiều bản cùng tự nhận hiện hành cho cùng nội dung.
3. **Vì sẽ mất bối cảnh ra quyết định và làm sai lịch sử học hỏi.** Giữ lý do ban đầu, bổ sung kết quả và tạo bản ghi tiếp nối hoặc thay thế có liên kết giúp phân biệt điều biết trước với điều biết sau.
4. **Chấp nhận**: danh sách chỉ hiển thị đúng đơn đủ điều kiện và cập nhật trạng thái nhất quán. **Thành công**: người dùng xử lý đơn kịp hơn mà chỉ số bảo vệ không xấu đi ngoài mức chấp nhận. Loại thứ nhất xác nhận hành vi phần mềm, loại thứ hai đánh giá giá trị khi sử dụng.
5. **Vì thiết kế chỉ là trước–sau, không có nhóm đối chứng hoặc phân nhóm ngẫu nhiên.** Nhân sự, cơ cấu đơn và hỗ trợ có thể cùng thay đổi; con số mô tả một chênh lệch chứ chưa loại trừ các cách giải thích khác.
6. **Người nhận có thể xem hoặc suy ra danh tính và dữ liệu ngoài phạm vi cho phép.** Phải kiểm tra quyền của liên kết, tệp kèm, bình luận và phiên bản cũ; xóa tên ở bản đang hiển thị không bảo đảm đã giảm đủ rủi ro nhận diện.

</details>

## Checklist nghiệm thu

- [ ] Truy được từ hạng mục triển khai về yêu cầu, quyết định có hiệu lực, vấn đề và bằng chứng.
- [ ] Mỗi thẻ bằng chứng có nguồn, cách thu thập, phạm vi, giới hạn và quan hệ nguồn trùng lặp.
- [ ] Quan sát, diễn giải, giả thuyết và quyết định được ghi tách biệt, không dùng trạng thái phê duyệt làm mức tin cậy.
- [ ] Nhật ký quyết định ghi ít nhất các phương án đã cân nhắc, lý do chọn, đánh đổi và phạm vi được phép.
- [ ] Có người chịu trách nhiệm cập nhật và mốc hoặc sự kiện xem lại từng quyết định còn hiệu lực.
- [ ] Định nghĩa chỉ số có tử số, mẫu số, đơn vị quan sát, phiên bản, cửa sổ đo và quy tắc loại trừ.
- [ ] Quy tắc mốc thời gian, đơn chưa đủ cửa sổ, bản ghi trùng và dữ liệu không tương thích đã được kiểm tra trước khi chốt báo cáo.
- [ ] Kết luận kết quả nêu giới hạn suy luận, tách điểm phần trăm khỏi phần trăm thay đổi và kiểm tra chỉ số bảo vệ trước quyết định mở rộng.
- [ ] Chỉ mục dẫn đúng bản hiện hành; bản cũ hoặc bản nháp được đánh dấu, có liên kết tiếp nối và không bị ghi đè lý do ban đầu.
- [ ] Gói chia sẻ được rà soát theo quyền người nhận, gồm nội dung nhận diện, bình luận, lịch sử phiên bản, tệp đính kèm và liên kết tới dữ liệu gốc.

## Tóm tắt để áp dụng

Một hệ thống tài liệu sản phẩm hữu ích cần giữ được ba lớp: **điều đã quan sát, lý do chọn hướng đi và kết quả sau hành động**. Liên kết giữa các lớp quan trọng hơn việc dùng một công cụ cụ thể.

Trước khi bắt đầu một hạng mục đáng kể, hãy kiểm tra:

- Vấn đề, phân khúc và kết quả mong muốn đã được mô tả đủ rõ chưa?
- Bằng chứng có nguồn, phạm vi, cách thu thập và giới hạn không?
- Giả thuyết có thể kiểm chứng, có phản chứng và điều chưa biết không?
- Quyết định có phương án, đánh đổi, người chốt và điều kiện xem lại không?
- Yêu cầu, công việc và lộ trình có dẫn về quyết định hiện hành không?
- Phép đo đã định nghĩa trước khi diễn giải kết quả chưa?
- Ai sẽ ghi nhận điều đã học và cập nhật ưu tiên sau ra mắt?

Không cần đợi đủ mọi câu trả lời mới được hành động. Nhưng cần biết rõ phần nào đã có căn cứ, phần nào đang là giả định và nhóm sẽ học tiếp bằng cách nào. Đó là nền tảng để xác định đúng vấn đề, kiểm chứng giả thuyết, ưu tiên theo giá trị và điều chỉnh sản phẩm có trách nhiệm.

## Tài liệu tham khảo

- [GOV.UK Service Manual — Taking notes and recording user research sessions](https://www.gov.uk/service-manual/user-research/taking-notes-and-recording-user-research-sessions): Tra cách ghi chép và lưu lại phiên nghiên cứu để có dữ liệu phục vụ phân tích, thay vì chỉ giữ kết luận truyền miệng.
- [GOV.UK Service Manual — Analyse a research session](https://www.gov.uk/service-manual/user-research/analyse-a-research-session): Tra cách chuyển ghi nhận nghiên cứu thành phát hiện và nội dung chia sẻ với nhóm; phù hợp phần tách quan sát, diễn giải và hành động tiếp theo.
- [GOV.UK Service Manual — How to set performance metrics for your service](https://www.gov.uk/service-manual/measuring-success/how-to-set-performance-metrics-for-your-service): Tra cách nối mục tiêu dịch vụ với chỉ số đánh giá và xem lại phép đo khi dịch vụ thay đổi.
- [AWS Prescriptive Guidance — Architectural decision record process](https://docs.aws.amazon.com/prescriptive-guidance/latest/architectural-decision-records/adr-process.html): Tra cấu trúc và vòng đời bản ghi quyết định; đây là hướng dẫn cho quyết định kiến trúc, được tham khảo về cách lưu lý do và trạng thái, không phải quy trình quản trị sản phẩm bắt buộc.
