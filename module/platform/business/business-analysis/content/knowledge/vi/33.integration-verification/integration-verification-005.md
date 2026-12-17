# Dùng khóa đối chiếu để theo dấu giao dịch qua nhiều hệ thống

Khi một người hỏi “giao dịch này đang ở đâu?”, mỗi hệ thống có thể đưa ra một mã khác: mã đơn hàng, mã vận đơn, mã sự kiện, mã lần gọi, mã bản ghi nội bộ hoặc mã giao dịch của đối tác. Tìm được một dòng log có số tiền và thời gian gần giống chưa đủ để khẳng định các dòng thuộc cùng một công việc.

Khóa đối chiếu giúp nối các bằng chứng theo **đúng đối tượng, đúng sự kiện và đúng lần truyền**. BA cần làm rõ phạm vi của từng mã, quan hệ giữa các mã và nguồn xác nhận. Từ đó, nhóm có thể theo dấu một giao dịch qua nhiều hệ thống, phân biệt chưa nhận với đã nhận nhưng xử lý lỗi, và phát hiện bản gửi trùng mà không gộp nhầm hai giao dịch hợp lệ.

Bài học thuộc chương **Kiểm chứng tích hợp** của BUSINESS_ANALYSIS, kết nối đặc tả dữ liệu, phân định trách nhiệm hệ thống, đối soát và nghiệm thu. Tên hệ thống, mã, bảng dữ liệu, câu lệnh và kết quả dưới đây đều là **giả lập phục vụ học tập**. Không có dữ liệu được truy vấn từ một hệ thống thật; các phép tính là kết quả của bộ dữ liệu được cho trong bài.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt khóa đối tượng nghiệp vụ, khóa sự kiện, mã ý định, mã lần gửi và mã theo dõi kỹ thuật.
- Xác định một khóa duy nhất trong phạm vi nào và quan hệ một–nhiều giữa các mã.
- Dựng đường đối chiếu qua nguồn gửi, tiếp nhận, xử lý và tác động nghiệp vụ.
- Đếm bản nhận và sự kiện duy nhất mà không để dữ liệu trùng làm sai số.
- Dùng phép nối dữ liệu đúng cấp hạt và tránh nhân dòng khi một giao dịch có nhiều lần truyền.
- Ghi kết luận theo bằng chứng, thời điểm chốt và trách nhiệm xử lý tiếp.

## 2. Khóa đối chiếu phục vụ câu hỏi nào?

Khóa đối chiếu là một trường hoặc một tổ hợp trường được sử dụng để xác định đối tượng cần nối giữa các nguồn. Nó có thể là cùng một mã được truyền xuyên hệ thống hoặc một quan hệ ánh xạ được quản lý rõ ràng.

Các câu hỏi khác nhau cần các lớp khóa khác nhau:

| Câu hỏi | Lớp nhận dạng cần dùng |
|---|---|
| Đơn hàng nào đang được nói đến? | Mã đơn hàng trong đúng không gian nguồn |
| Kiện/vận đơn nào của đơn hàng? | Mã vận đơn và nguồn cấp mã nếu cần |
| Sự kiện giao hàng nào? | Cặp mã vận đơn, mã sự kiện trong hợp đồng của bài |
| Có bao nhiêu lần gửi/nhận cùng sự kiện? | Mã từng lần truyền/tiếp nhận, liên kết về khóa sự kiện |
| Bản ghi nào trong hệ thống nhận tương ứng? | Mã nội bộ và ánh xạ về khóa nghiệp vụ nguồn |
| Lần xử lý nào lỗi hoặc đã thử lại? | Mã lần xử lý, trạng thái và sự kiện gốc |
| Có bao nhiêu tác động nghiệp vụ cuối? | Khóa sự kiện/ý định cùng phạm vi tác động và mã kết quả |

Không có một mã duy nhất mặc định trả lời tất cả. Mã kỹ thuật tốt cho việc tìm log có thể hết vòng đời hoặc chỉ có ở một lần gọi; mã nghiệp vụ ổn định có thể nối toàn hành trình nhưng không phân biệt từng lần thử.

Khóa cũng không tự chứng minh kết quả. Tìm thấy cùng mã trong bảng tiếp nhận chỉ chứng minh bản nhận tương ứng theo độ tin cậy của dữ liệu đó, chưa chứng minh xử lý hoặc tác động cuối đã hoàn tất.

## 3. Phân biệt những mã thường bị dùng thay nhau

| Loại mã | Nhận dạng điều gì? | Quan hệ thường cần kiểm tra | Sai lầm cần tránh |
|---|---|---|---|
| Mã đối tượng nghiệp vụ | Đơn hàng, vận đơn, phiếu hoặc hồ sơ | Một đơn có thể có nhiều vận đơn | Dùng mã đơn để gộp mọi sự kiện giao hàng thành một dòng |
| Mã sự kiện | Một việc đã xảy ra theo nguồn | Một vận đơn có nhiều sự kiện; một sự kiện có nhiều lần truyền | Đếm mỗi lần nhận là một sự kiện mới |
| Mã ý định/lệnh | Một công việc được yêu cầu, như một lần hoàn tiền | Một ý định có thể gửi lại; nhiều ý định cùng đơn vẫn riêng | Dùng số tiền giống nhau để gộp các ý định |
| Mã lần gửi/nhận | Một lần truyền hoặc tiếp nhận cụ thể | Nhiều mã lần gửi có thể cùng một khóa nghiệp vụ | Tự đổi mã nghiệp vụ mỗi khi gửi lại vì mã lần gọi đã đổi |
| Mã tương quan | Nhóm các bước được liên kết để theo dõi | Một mã có thể gộp nhiều thông điệp; phạm vi tùy thiết kế | Mặc định nó duy nhất cho từng tác động tài chính |
| Mã theo dõi kỹ thuật | Một yêu cầu hoặc chuỗi xử lý kỹ thuật | Có thể đổi qua thử lại, qua hệ thống hoặc qua nhánh xử lý | Coi có cùng mã theo dõi nghĩa là chắc chắn cùng sự kiện nghiệp vụ |
| Mã bản ghi nội bộ | Một bản ghi trong hệ thống cụ thể | Cần ánh xạ về mã nguồn và khóa nghiệp vụ | Dùng riêng số tự tăng nội bộ để tìm ở đối tác |
| Mã kết quả đối tác | Tác động hoặc giao dịch đã ghi ở bên ngoài | Cần nối về ý định/sự kiện ban đầu | Có mã tiếp nhận rồi coi như đã có mã tác động cuối |

Tên gọi trong các sản phẩm có thể khác. Một trường tên requestId có thể là mã ý định ổn định trong hệ thống này nhưng chỉ là mã một lần gọi trong hệ thống khác. Cần đọc nghĩa và vòng đời đã được các bên thống nhất, không phân loại chỉ bằng tên.

### Ví dụ nhận dạng không đủ

Hai lần hoàn cùng 200.000 đồng trên một đơn có thể là bản gửi trùng hoặc hai ý định riêng hợp lệ. Hai sự kiện E1 trên hai vận đơn khác nhau có thể là hai sự kiện hoàn toàn khác nhau. Hai log cách nhau một giây có thể đến từ hai nhánh hoặc hai lần thử.

Số tiền, tên khách hàng và khoảng thời gian có thể giúp tìm ứng viên điều tra khi mất khóa, nhưng chưa đủ làm căn cứ tự động ghép hoặc sửa. Cần dấu vết/nguồn có thẩm quyền để xác nhận quan hệ, cùng trạng thái chưa chắc chắn khi không thể xác nhận.

## 4. Xác định cấp hạt trước khi nối dữ liệu

Cấp hạt là điều mà một dòng dữ liệu đại diện. Đây là câu hỏi cần trả lời trước khi viết phép nối hoặc tính tỷ lệ.

Trong mô hình giao hàng giả lập:

    Một đơn hàng
      → có thể có nhiều vận đơn
      → mỗi vận đơn có nhiều sự kiện nghiệp vụ
      → mỗi sự kiện có thể có nhiều lần gửi/nhận
      → mỗi sự kiện có thể có nhiều lần thử xử lý
      → có các tác động theo từng mục đích/đích nhận đã xác định

Một bản ghi kết quả hành trình của một sự kiện không giống một bản nhận HTTP của sự kiện đó. Nếu nối bảng kết quả trực tiếp với năm bản nhận rồi cộng, cùng kết quả có thể bị đếm năm lần.

BA cần làm rõ các câu:

- Một dòng của mỗi bảng hoặc báo cáo là đối tượng nào?
- Khóa nào được bảo đảm duy nhất ở cấp đó?
- Quan hệ là một–một, một–nhiều hay nhiều–nhiều? Có ràng buộc hoặc ánh xạ nào chứng minh?
- Phép đếm mong muốn là số đối tượng, sự kiện, ý định, lần truyền hay tác động?
- Thời điểm chốt và trạng thái được lấy từ nguồn nào?

Không dùng việc thêm DISTINCT ở cuối một truy vấn như cách sửa mọi nhân dòng. Nó có thể che quan hệ sai hoặc gộp hai đối tượng hợp lệ. Cần chọn đúng cấp hạt, nhóm dữ liệu ở cấp cần đối chiếu và kiểm tra tính duy nhất trước khi nối.

## 5. Một khóa dùng được cần những điều kiện nào?

| Điều kiện | Nội dung cần xác nhận | Ví dụ ảnh hưởng |
|---|---|---|
| Phạm vi duy nhất | Duy nhất trong một vận đơn, một đối tác, một đơn vị hay toàn bộ hệ thống? | E1 ở hai vận đơn không tự trùng |
| Ổn định | Có giữ khi gửi lại, di chuyển dữ liệu hoặc xử lý lại không? | Đổi eventId khi thử lại có thể biến cùng sự kiện thành hai sự kiện |
| Người cấp và người giữ | Ai tạo, ai truyền, ai xác nhận ánh xạ? | Không biết mã nào là nguồn có thẩm quyền |
| Chuẩn hóa | Kiểu chuỗi, số 0 đầu, hoa/thường, khoảng trắng và ký tự được xử lý thế nào? | Tự đổi sang số làm mất số 0 đầu của vận đơn |
| Vòng đời | Có tái sử dụng mã không, lịch sử giữ bao lâu? | Một bản gửi lại muộn gặp mã đã bị tái sử dụng |
| Tính đầy đủ | Mọi đường xử lý cần theo dấu có mang khóa hoặc ánh xạ không? | Nhánh lỗi không ghi khóa nên không tìm được kết quả |
| Kiểm soát xung đột | Cùng khóa khác nội dung có bị phát hiện không? | Ghi đè làm mất sự kiện trước và dấu vết sai lệch |
| Khả năng tra cứu đúng quyền | Ai được tìm và xem dữ liệu theo khóa? | Có khóa không tự cho phép xem mọi hồ sơ |

Trong tình huống của bài, giả định chỉ có một nguồn hãng vận chuyển **Carrier-A**, các mã đã được chuẩn hóa và khóa sự kiện là **trackingNumber + eventId**. Nếu mở rộng nhiều hãng/đơn vị có cùng không gian mã, cần xác nhận bổ sung namespace nguồn. Không tự kết luận hai trường đủ duy nhất cho mọi tích hợp.

Khóa nhận dạng cần tách khỏi nội dung nghiệp vụ. Cùng khóa nhưng eventType hoặc thời điểm nghiệp vụ khác có thể là xung đột hoặc đính chính cần thẩm quyền; không mặc định đó là một sự kiện mới. Ngược lại, cùng nội dung nhưng khác khóa cũng không tự được gộp nếu chưa biết chúng thực sự cùng một việc.

## 6. Bộ dữ liệu xuyên suốt: theo dấu sự kiện giao hàng

### 6.1. Hệ thống và các giả định

Ca giả lập gồm Carrier-A là nguồn sự kiện, **Gateway** tiếp nhận, **Shipment-Service** xử lý hành trình và **Order-App** dùng kết quả. Các tên này chỉ để biểu diễn ranh giới trách nhiệm, không chỉ định một kiến trúc bắt buộc.

Các giả định học tập:

- Carrier-A giữ nguyên eventId và nội dung nghiệp vụ khi gửi lại cùng sự kiện. eventId duy nhất trong một vận đơn; cặp mã vận đơn/mã sự kiện là khóa nghiệp vụ.
- Mỗi lần nhận có receiptId riêng. Mỗi lần gửi trong ca có attemptId riêng. Cách dùng tên này là quy ước của bộ dữ liệu, không phải nghĩa bắt buộc cho mọi API.
- correlationId nhóm trao đổi theo vận đơn trong ca; nó không duy nhất cho từng sự kiện.
- Một internalEventId ở Shipment-Service ánh xạ đến đúng một cặp khóa; nhiều bản nhận trùng có thể liên kết cùng internalEventId.
- Dữ liệu trạng thái và tác động ở các mục sau có nguồn kiểm chứng được giả định đầy đủ trong phạm vi đề. Các mốc đều ngày **20/04/2027, UTC**.
- Không có xung đột nội dung trong dữ liệu gốc. Các trường hợp xung đột ở bài tập là nhánh phân tích riêng.

### 6.2. Quan hệ đơn hàng – vận đơn

| orderId | trackingNumber | correlationId trong ca |
|---|---|---|
| ORD-901 | VN-81 | COR-81 |
| ORD-901 | VN-82 | COR-82 |

Một đơn ORD-901 có hai vận đơn. Không được dùng orderId làm khóa sự kiện hoặc suy “đã có trạng thái giao cho một vận đơn thì cả đơn đã giao xong”. Quy tắc hoàn tất đơn khi có nhiều vận đơn chưa được dữ kiện cung cấp, cần xác nhận riêng nếu sử dụng.

### 6.3. Danh mục kỳ vọng độc lập từ Carrier-A

Giả định nguồn xác nhận trong cửa sổ đối soát có đúng năm cặp sau. Đây là nguồn độc lập để biết sự kiện nào phải có, không được suy từ chính bảng đã nhận.

| trackingNumber | eventId | sequenceNo từ nguồn | eventType | occurredAt |
|---|---|---:|---|---|
| VN-81 | E1 | 1 | RECEIVED | 08:00 |
| VN-81 | E2 | 2 | OUT_FOR_DELIVERY | 08:15 |
| VN-81 | E3 | 3 | DELIVERED | 08:30 |
| VN-82 | E1 | 1 | RECEIVED | 08:03 |
| VN-82 | E2 | 2 | OUT_FOR_DELIVERY | 08:20 |

sequenceNo là thứ tự nghiệp vụ đáng tin cậy do nguồn cung cấp trong ca. Không suy thứ tự từ chữ E1/E2/E3 nếu một hợp đồng khác không có bảo đảm đó. Với ca này, E1 ở VN-81 và E1 ở VN-82 vẫn là hai sự kiện riêng.

### 6.4. Các lần nhận tại Gateway

Thời điểm chốt đầu là **08:35**. R06 nằm sau mốc chốt, được cho để phân tích lượt cập nhật tiếp theo.

| receiptId | attemptId | trackingNumber | eventId | correlationId | receivedAt | internalEventId liên kết |
|---|---|---|---|---|---|---|
| R01 | A01 | VN-81 | E1 | COR-81 | 08:02 | IE-101 |
| R02 | A02 | VN-82 | E1 | COR-82 | 08:05 | IE-201 |
| R03 | A03 | VN-81 | E3 | COR-81 | 08:31 | IE-103 |
| R04 | A04 | VN-81 | E3 | COR-81 | 08:34 | IE-103 |
| R05 | A05 | VN-82 | E2 | COR-82 | 08:33 | IE-202 |
| R06 | A06 | VN-81 | E2 | COR-81 | 08:40 | IE-102 |

R04 là bản gửi lại cùng VN-81/E3, cùng nội dung nghiệp vụ với R03; mã lần gửi/nhận khác nhưng không tạo sự kiện mới. R06 là sự kiện khác đến muộn, không phải bản trùng của E3.

## 7. Nối tiếp nhận với xử lý và tác động cuối

### 7.1. Ảnh chụp trạng thái xử lý ở 08:35

Trong bộ dữ liệu, đây là nguồn trạng thái đã được chốt tại **08:35**, không phải bảng trạng thái hiện tại được đọc ở một ngày khác.

| internalEventId | trackingNumber | eventId | acceptedAt | processingState ở 08:35 | appliedAt |
|---|---|---|---|---|---|---|
| IE-101 | VN-81 | E1 | 08:02 | APPLIED | 08:03 |
| IE-201 | VN-82 | E1 | 08:05 | APPLIED | 08:06 |
| IE-103 | VN-81 | E3 | 08:31 | APPLIED | 08:32 |
| IE-202 | VN-82 | E2 | 08:33 | FAILED | Chưa có |

Theo giả định, APPLIED nghĩa là xử lý cập nhật hành trình thuộc phạm vi này đã hoàn tất; FAILED nghĩa lần xử lý đang xét lỗi, chưa có kết quả áp dụng thành công ở mốc chốt. Từ dữ liệu trạng thái này chưa biết nguyên nhân kỹ thuật của IE-202.

IE-102 chưa được chấp nhận ở 08:35 vì bản nhận R06 chỉ đến lúc 08:40. Không chèn nó vào ảnh chụp cũ để làm đối soát trông đủ.

### 7.2. Kết quả hành trình trong Order-App ở 08:35

Giả định tác động cần theo dõi ở đây là **một bản ghi áp dụng sự kiện vào hành trình cho mỗi sự kiện trong phạm vi này**. Nó không đại diện cho mọi thông báo hoặc mọi hệ thống đăng ký nhận sự kiện.

| projectionEffectId | internalEventId | Khóa nguồn liên kết | appliedAt |
|---|---|---|---|
| PE-101 | IE-101 | VN-81/E1 | 08:03 |
| PE-201 | IE-201 | VN-82/E1 | 08:06 |
| PE-103 | IE-103 | VN-81/E3 | 08:32 |

Không có bản ghi tác động cho IE-202 ở mốc chốt, phù hợp dữ kiện FAILED. R03 và R04 cùng dẫn về IE-103 và PE-103; không tạo thêm PE chỉ vì có thêm bản nhận R04.

Nếu kiến trúc có nhiều loại tác động hợp lệ, cần thêm định danh đích/mục đích vào cấp hạt, không gộp chúng thành một rồi gọi mọi dòng thứ hai là lỗi trùng. Cam kết “không lặp” phải nêu rõ tác động được bảo vệ.

### 7.3. Kết quả đối soát ở 08:35

Đếm đúng theo các lớp:

- Kỳ vọng từ nguồn: **năm cặp sự kiện**.
- Đã nhận: **năm bản nhận kỹ thuật** R01–R05.
- Đã nhận duy nhất theo cặp vận đơn/sự kiện: **bốn sự kiện**.
- Bản nhận lại cùng nội dung: **một**, là R04 của VN-81/E3.
- Chưa tìm thấy ở bên nhận theo nguồn kỳ vọng: **VN-81/E2**.
- Đã áp dụng thành công: **ba sự kiện**; đã nhận nhưng xử lý lỗi: **VN-82/E2**, một sự kiện.

Tỷ lệ đã nhận duy nhất trên danh mục kỳ vọng là **4/5 = 80%**. Nếu cần chỉ số áp dụng thành công trên đúng danh mục này, là **3/5 = 60%**; nếu dùng riêng nhóm đã nhận/chấp nhận, là **3/4 = 75%**. Các mẫu số trả lời câu hỏi khác nhau, phải ghi đúng tên và phạm vi, không dùng thay nhau.

Tổng năm bản nhận bằng năm sự kiện kỳ vọng vẫn chưa đủ dữ liệu: một bản trùng đã che một sự kiện chưa thấy. Đồng thời, nhận đủ một sự kiện chưa chứng minh nó đã có tác động thành công: VN-82/E2 đã nhận nhưng FAILED.

### 7.4. Cập nhật ở 08:45

Giả định bổ sung sau mốc cũ:

- VN-81/E2 nhận lúc 08:40, ánh xạ IE-102, áp dụng thành công lúc 08:41 và có PE-102 tương ứng.
- VN-82/E2 vẫn FAILED, chưa có tác động thành công mới.
- Không có bản nhận, sự kiện hoặc tác động nào khác.

Ở **08:45**, có **sáu bản nhận**, **năm sự kiện duy nhất**, vẫn **một bản nhận lại**, không còn cặp thiếu theo danh mục năm cặp. Có **bốn sự kiện đã áp dụng**, một đã nhận nhưng còn lỗi. Bao phủ nhận là **100%**, áp dụng trên danh mục là **4/5 = 80%**.

Không viết lại kết quả 08:35 thành đã đủ. Lưu VN-81/E2 là nhận muộn ở lượt mới và giữ đường dẫn bằng chứng trước/sau. Không gọi trạng thái nhận 100% là toàn bộ xử lý thành công.

Trong phạm vi ca, giả định trạng thái hành trình theo thứ tự nghiệp vụ đáng tin cậy, nên E2 của VN-81 đến sau E3 bổ sung lịch sử mà không làm lùi trạng thái mới nhất đã áp dụng. Quy tắc này chỉ dành cho chuỗi không có đính chính của bài; quy tắc trạng thái thực tế vẫn cần hợp đồng xác nhận nếu có hủy, sửa hoặc nhiều lần giao.

## 8. Đi theo một khóa thay vì tìm mò từng hệ thống

### 8.1. Theo dấu VN-81/E3

Bắt đầu từ câu hỏi: “Sự kiện giao thành công của VN-81 có bị áp dụng hai lần không?”

1. Xác định khóa nghiệp vụ VN-81/E3, nguồn Carrier-A và nội dung gốc.
2. Tìm các bản nhận theo khóa: R03/A03 và R04/A04. Chúng có cùng nội dung, khác mã lần truyền.
3. Đối chiếu ánh xạ: cả hai liên kết IE-103, không phải hai sự kiện nội bộ mới.
4. Kiểm tra lịch sử xử lý của IE-103: đã APPLIED lúc 08:32 theo nguồn trạng thái.
5. Kiểm tra tác động thuộc phạm vi: có PE-103, một bản áp dụng hành trình.
6. Ghi kết luận: trong dữ liệu và phạm vi này có hai lần nhận cùng sự kiện nhưng một bản ghi sự kiện nội bộ và một tác động hành trình. Không suy rộng sang mọi tác động ngoài bộ dữ liệu.

Nếu chỉ tìm theo COR-81, kết quả gồm nhiều sự kiện của cùng vận đơn. Nếu chỉ tìm ORD-901, còn bao gồm cả VN-82. Các mã đó giúp khoanh vùng nhưng không thay khóa sự kiện khi đếm.

### 8.2. Theo dấu VN-82/E2

Tìm được R05, IE-202 và trạng thái FAILED nhưng chưa có PE tương ứng. Kết luận đúng là đã nhận/chấp nhận vào xử lý, còn lỗi sau nhận ở mốc chốt. Không báo “Carrier-A chưa gửi” vì đã có bằng chứng nhận.

Cần đưa dữ kiện, mã và ảnh chụp thời điểm đến đầu mối xử lý. Chưa có log nguyên nhân thì không tự kết luận do mạng, dữ liệu nguồn hoặc thành phần cụ thể. Mã giúp người có trách nhiệm tiếp tục điều tra đúng giao dịch.

### 8.3. Theo dấu VN-81/E2 tại 08:35

Nguồn kỳ vọng có E2, nhưng không tìm thấy bản nhận ở dữ liệu bên nhận đã chốt. Kết luận là **chưa tìm thấy ở bên nhận tại 08:35 theo phạm vi dữ liệu này**.

Cần kiểm tra nguồn danh mục, phạm vi truy vấn, thời điểm, việc lấy đủ dữ liệu và các điểm truyền/nhận. Chưa đủ để nói mất vĩnh viễn, nguồn không gửi hoặc Gateway làm mất. Trong ca, R06 về sau chứng minh nó đến muộn, nhưng ở mốc 08:35 chưa được dùng bằng chứng tương lai để làm thay kết luận lúc đó.

## 9. Thiết kế ánh xạ để không mất dấu

Ánh xạ tốt nối được mã gốc với mã nội bộ và ngữ cảnh nguồn. Có thể lưu hoặc cung cấp khả năng tra cứu quan hệ này; lựa chọn cấu trúc cụ thể do nhóm thiết kế đánh giá trong các ràng buộc.

| Quan hệ cần giữ | Mục đích | Dấu hiệu phải điều tra |
|---|---|---|
| Đơn hàng ↔ vận đơn | Biết các phần giao thuộc đơn nào | Một vận đơn gắn nhầm/không rõ đơn; quy tắc gộp chưa được xác nhận |
| Cặp vận đơn/sự kiện ↔ internalEventId | Nối nghiệp vụ nguồn với xử lý nội bộ | Một cặp ánh xạ nhiều bản nội bộ không có lý do; một bản nội bộ trộn hai khóa |
| Mỗi receiptId/attemptId ↔ khóa sự kiện | Phân biệt gửi lại và sự kiện mới | Nhánh thử lại thiếu mã gốc hoặc tạo mã nghiệp vụ mới |
| internalEventId ↔ lần xử lý | Tìm lỗi, thử lại, phiên bản và kết quả | Chỉ còn trạng thái hiện tại, mất các lần lỗi |
| internalEventId ↔ tác động theo mục đích | Kiểm tra kết quả đã áp dụng và tác động lặp | Không tìm được tác động hoặc có nhiều tác động vượt cam kết |

### 9.1. Khóa bị mất cần trạng thái chưa xác nhận

Nếu một bản ghi cũ thiếu eventId, có thể tìm ứng viên theo vận đơn, loại, thời gian và nội dung. Nhưng đó là liên hệ suy đoán, không phải ánh xạ đã xác nhận. Cần người có trách nhiệm kiểm tra với nguồn hoặc bằng chứng khác; lưu độ chắc chắn và lý do nếu chưa giải quyết được.

Không tự tạo eventId từ dòng số thứ tự để làm báo cáo đầy đủ, rồi coi nó là mã do nguồn cấp. Nếu cần một mã nội bộ cho bản chưa rõ, ghi đúng đó là mã nội bộ và giữ trạng thái chưa có khóa nguồn.

### 9.2. Kiểm tra tính duy nhất và xung đột

Cùng khóa có nhiều bản nhận là có thể dự kiến; cùng khóa có nhiều nội dung nghiệp vụ khác nhau là tình huống khác. Cần so phần nội dung đã thống nhất, không chỉ so văn bản toàn bộ thông điệp nếu có trường kỹ thuật thay đổi qua lần gửi.

Nếu dùng dấu vân tay nội dung để hỗ trợ so, phải xác định cách chuẩn hóa và trường nào tham gia. Giá trị dấu vân tay là phương tiện kỹ thuật hỗ trợ, không thay quy tắc nghiệp vụ hay thẩm quyền đính chính. Không bỏ bản sau cùng khóa khác nội dung như “trùng” mà mất dấu xung đột.

### 9.3. Giữ mã gốc qua biến đổi

Một hệ thống có thể đổi tên trường, tách bảng hoặc chuẩn hóa trạng thái. Cần giữ quan hệ để tra lại nghĩa gốc và phiên bản chuyển đổi. Nếu mã nguồn được tái sử dụng hoặc chuyển namespace, cần biết thời gian/phạm vi áp dụng để không nối nhầm dữ liệu lịch sử.

Khả năng theo dấu phải được kiểm tra ở cả nhánh thành công và lỗi. Nhánh lỗi thiếu khóa thường là nơi điều tra cần nhất nhưng lại khó nối nhất nếu chỉ thiết kế log cho luồng thành công.

## 10. Dùng SQL để đối chiếu đúng cấp hạt

SQL có thể giúp tìm thiếu, trùng và trạng thái theo khóa, nhưng phép nối đúng cú pháp vẫn có thể trả lời sai câu hỏi nếu cấp hạt hoặc mốc dữ liệu sai. Các câu lệnh dưới đây là **minh họa trên mô hình giả lập**, chưa được chạy trên một cơ sở dữ liệu thật. Cần điều chỉnh tên/kiểu trường và cú pháp tham số theo công cụ sử dụng.

### 10.1. Mô hình bảng để hiểu truy vấn

Giả định các bảng chỉ chứa namespace Carrier-A của ca:

- expected_events: danh mục năm cặp nguồn ở mốc đối soát; mỗi cặp tracking_no/event_id duy nhất.
- api_receipts: mỗi dòng là một bản nhận, chứa receipt_id, tracking_no, event_id, received_at; có cả R06 sau mốc chốt.
- accepted_events_snapshot: ảnh chụp ở 08:35, mỗi cặp nguồn duy nhất, có internal_event_id và processing_state; đúng bốn dòng của mục 7.1.
- projection_effects_snapshot: ảnh chụp tác động hành trình ở 08:35, có projection_effect_id và internal_event_id; đúng ba dòng của mục 7.2.

Tham số :cutoff trong ví dụ là thời điểm **20/04/2027 08:35 UTC**, được truyền bằng kiểu thời điểm phù hợp, không phải một chuỗi có định dạng tùy ý để so sánh. Hai bảng snapshot phải thực sự tương ứng cùng mốc; chỉ lọc bản nhận mà dùng trạng thái hiện tại của một giờ khác sẽ tạo kết luận lịch sử sai.

### 10.2. Nhóm các bản nhận theo khóa sự kiện trước

    SELECT
        tracking_no,
        event_id,
        COUNT(*) AS receipt_count,
        MIN(received_at) AS first_received_at,
        MAX(received_at) AS last_received_at
    FROM api_receipts
    WHERE received_at <= :cutoff
    GROUP BY tracking_no, event_id;

Ở 08:35, có bốn dòng nhóm; VN-81/E3 có receipt_count = 2, ba khóa còn lại mỗi khóa bằng 1. R06 không được đưa vào vì đến sau mốc chốt.

Đây mới là số bản nhận của từng khóa, chưa kiểm tra hai bản cùng khóa có cùng nội dung. Bộ dữ liệu gốc đã cho R03/R04 cùng nội dung; với dữ liệu thật cần kiểm tra xung đột trước khi gọi toàn bộ phần dư là bản trùng hợp lệ.

### 10.3. Kiểm tra tính duy nhất của bảng ánh xạ

    SELECT
        tracking_no,
        event_id,
        COUNT(*) AS internal_row_count
    FROM accepted_events_snapshot
    GROUP BY tracking_no, event_id
    HAVING COUNT(*) > 1;

Nếu có kết quả, phải hiểu vì sao trước khi giả định quan hệ một cặp nguồn – một sự kiện nội bộ. Có thể mô hình dữ liệu có phiên bản/lần xử lý riêng chưa được lọc, hoặc có ánh xạ sai. Không lập tức dùng DISTINCT để giấu các dòng.

Cũng cần kiểm tra chiều ngược: internal_event_id có gắn với nhiều cặp nguồn ngoài quy tắc không. Tính duy nhất một chiều không tự chứng minh toàn bộ ánh xạ đúng nghĩa.

### 10.4. Nối danh mục kỳ vọng với tiếp nhận, xử lý và tác động

    WITH receipt_groups AS (
        SELECT
            tracking_no,
            event_id,
            COUNT(*) AS receipt_count
        FROM api_receipts
        WHERE received_at <= :cutoff
        GROUP BY tracking_no, event_id
    ),
    effect_groups AS (
        SELECT
            internal_event_id,
            COUNT(*) AS effect_count
        FROM projection_effects_snapshot
        GROUP BY internal_event_id
    )
    SELECT
        e.tracking_no,
        e.event_id,
        COALESCE(r.receipt_count, 0) AS receipt_count,
        a.internal_event_id,
        a.processing_state,
        COALESCE(f.effect_count, 0) AS effect_count,
        CASE
            WHEN r.tracking_no IS NULL THEN 'MISSING_AT_RECEIVER'
            WHEN a.internal_event_id IS NULL THEN 'RECEIVED_NOT_MAPPED'
            WHEN a.processing_state = 'FAILED' THEN 'PROCESSING_FAILED'
            WHEN a.processing_state = 'APPLIED'
                 AND COALESCE(f.effect_count, 0) = 1 THEN 'APPLIED_CONFIRMED'
            ELSE 'NEEDS_REVIEW'
        END AS reconciliation_result
    FROM expected_events e
    LEFT JOIN receipt_groups r
      ON r.tracking_no = e.tracking_no
     AND r.event_id = e.event_id
    LEFT JOIN accepted_events_snapshot a
      ON a.tracking_no = e.tracking_no
     AND a.event_id = e.event_id
    LEFT JOIN effect_groups f
      ON f.internal_event_id = a.internal_event_id;

Quy tắc một effect trong câu lệnh chỉ dành cho tác động hành trình được định nghĩa của ca. Nếu phạm vi gồm nhiều loại tác động, phải đổi cấp hạt và kỳ vọng, không lấy điều kiện này áp dụng cho tất cả.

Kết quả dự kiến:

| Khóa | receipt_count | internalEventId | Trạng thái/tác động | Kết quả đối soát mẫu |
|---|---:|---|---|---|
| VN-81/E1 | 1 | IE-101 | APPLIED, một effect | APPLIED_CONFIRMED |
| VN-81/E2 | 0 | Chưa có ở mốc chốt | Chưa có | MISSING_AT_RECEIVER |
| VN-81/E3 | 2 | IE-103 | APPLIED, một effect | APPLIED_CONFIRMED |
| VN-82/E1 | 1 | IE-201 | APPLIED, một effect | APPLIED_CONFIRMED |
| VN-82/E2 | 1 | IE-202 | FAILED, không effect | PROCESSING_FAILED |

Một nhãn từ truy vấn là kết quả theo mô hình/nguồn đã chọn. MISSING_AT_RECEIVER nghĩa chưa tìm thấy trong nguồn nhận thuộc phạm vi, không tự xác định nguyên nhân. RECEIVED_NOT_MAPPED cần điều tra ở tiếp nhận/ánh xạ, không tự đồng nghĩa dữ liệu chưa bao giờ được xử lý ở một nguồn khác.

NEEDS_REVIEW giữ những trường hợp chưa đủ hoặc mâu thuẫn, như APPLIED nhưng không có bằng chứng effect, nhiều effect vượt kỳ vọng, trạng thái chưa xử lý hoặc mã mới chưa được ánh xạ. Không ép mọi trường hợp về thành công để báo cáo gọn.

### 10.5. Vì sao không nối trực tiếp rồi cộng?

Nếu nối các bản nhận R03/R04 với IE-103 và PE-103, kết quả có hai dòng chứa cùng PE-103. COUNT trên kết quả nối có thể báo hai tác động dù dữ liệu tác động chỉ có một. Nếu còn nhiều lần xử lý và nhiều loại tác động, số dòng có thể nhân tiếp.

Nhóm/kiểm tra từng nguồn ở đúng cấp cần đối chiếu rồi mới nối. Nếu cần xem chi tiết từng lần nhận, hiển thị rõ các dòng chi tiết và dùng phép đếm theo đúng định danh, không cộng lẫn với chỉ số ở cấp sự kiện.

### 10.6. Phải tìm cả sự kiện ngoài danh mục

Truy vấn bắt đầu từ expected_events chỉ cho thấy các cặp kỳ vọng. Nó không tự phát hiện mọi bản nhận có khóa không nằm trong danh mục. Cần kiểm tra chiều ngược, chẳng hạn dùng phép nối trái từ nhóm đã nhận đến danh mục và chọn những khóa không khớp.

    WITH receipt_groups AS (
        SELECT tracking_no, event_id, COUNT(*) AS receipt_count
        FROM api_receipts
        WHERE received_at <= :cutoff
        GROUP BY tracking_no, event_id
    )
    SELECT r.tracking_no, r.event_id, r.receipt_count
    FROM receipt_groups r
    LEFT JOIN expected_events e
      ON e.tracking_no = r.tracking_no
     AND e.event_id = r.event_id
    WHERE e.tracking_no IS NULL;

Trong dữ liệu gốc không có cặp ngoài danh mục. Nếu truy vấn thật có kết quả, cần xác định danh mục thiếu, cửa sổ/namespace sai hay sự kiện không hợp lệ; không tự xóa nó chỉ vì không khớp.

## 11. Mốc thời gian và nguồn kỳ vọng quyết định nghĩa của “thiếu”

### 11.1. Thiếu tại một thời điểm khác với mất vĩnh viễn

Đối soát là so hai tập trong phạm vi và mốc đã chốt. Kết quả có thể thay đổi khi dữ liệu đến muộn hoặc có xử lý lại. Cần giữ thời điểm quan sát, thời gian sự kiện và thời gian áp dụng riêng.

Ở 08:35 chưa thấy VN-81/E2; ở 08:45 đã có. Báo cáo mới cập nhật tình trạng hiện tại nhưng không thay bằng chứng cũ. Nếu cần đo độ trễ, phải làm rõ nguồn đồng hồ, mốc và dữ liệu; không tự lấy các giá trị thời gian khác nghĩa để tính.

### 11.2. Không có nguồn kỳ vọng thì chưa biết toàn bộ cái phải có

Một khoảng sequenceNo 1 rồi 3 có thể gợi ý cần tìm số 2, nhưng chỉ có căn cứ khi hợp đồng xác nhận số thứ tự và cách sinh. Nếu số có thể bỏ qua hoặc phát cho loại sự kiện khác, khoảng trống không đủ chứng minh thiếu.

Trong ca, danh mục độc lập xác nhận VN-81/E2 thuộc tập phải nhận. Với tích hợp thật, nguồn có thể là danh mục sự kiện, sổ giao dịch hoặc bản trích xuất đã xác nhận. Cần biết cách lấy đủ trang/bản ghi, điều kiện lọc và thời điểm chốt. Không dùng chính bảng nhận làm cả tử số lẫn tập kỳ vọng, vì sự kiện chưa nhận sẽ biến mất khỏi cả hai.

### 11.3. Nhận, chấp nhận, áp dụng là các tầng riêng

Một bản có trong Gateway có thể chưa được chấp nhận vào xử lý; một sự kiện có mã nội bộ có thể còn PENDING/FAILED; một tác động đã được ghi ở đích có thể chưa được bên gọi biết do mất phản hồi. Mỗi tầng cần khóa hoặc ánh xạ để nối bằng chứng.

Nếu hợp đồng có phản hồi xác nhận tiếp nhận, phải biết nó cam kết đến đâu. Mã phản hồi hoặc tên trạng thái không tự nói rằng mọi tác động đã hoàn tất; đọc đúng hợp đồng và nguồn xác nhận cuối.

## 12. Phân loại sai lệch theo đường bằng chứng

| Dấu hiệu | Kết luận có thể ghi | Việc cần làm tiếp |
|---|---|---|
| Có trong nguồn kỳ vọng, chưa thấy bản nhận | Chưa tìm thấy ở bên nhận tại mốc/phạm vi đã kiểm tra | Kiểm tra nguồn, cửa sổ, truyền/nhận và cách lấy dữ liệu |
| Có bản nhận, chưa có ánh xạ xử lý | Đã nhận, chưa nối được sang sự kiện nội bộ | Điều tra tiếp nhận, kiểm tra/loại dữ liệu và ánh xạ |
| Có sự kiện nội bộ FAILED | Đã vào xử lý nhưng còn lỗi ở mốc chốt | Tìm lịch sử/lỗi bằng mã, giao đầu mối xử lý |
| APPLIED nhưng chưa thấy tác động đích | Nguồn trạng thái và bằng chứng đích chưa khớp | Kiểm tra nghĩa APPLIED, độ trễ dữ liệu, đích và tác động |
| Một khóa, nhiều bản nhận cùng nội dung | Có gửi/nhận lại cùng sự kiện | Kiểm tra không tạo thêm tác động vượt cam kết |
| Một khóa, nhiều nội dung khác nhau | Có xung đột nhận dạng/nội dung | Giữ các bản, xác minh với nguồn và thẩm quyền đính chính |
| Một tác động bị nhân qua phép nối | Báo cáo có nguy cơ đếm lặp, chưa chắc đích bị lặp | Sửa cấp hạt/truy vấn rồi đối chiếu dữ liệu đích |
| Nhiều tác động thực vượt kỳ vọng | Bằng chứng tác động lặp trong phạm vi đã xác nhận | Điều tra, khắc phục theo thẩm quyền và kiểm chứng lại |

Một mã tương ứng ở hai nơi không cho biết bên nào gây ra vấn đề. Trách nhiệm điều tra được giao theo dữ kiện và ranh giới hệ thống; nguyên nhân cần thêm bằng chứng. Tránh dùng ngôn ngữ quy kết khi mới có kết quả không khớp.

Nếu một hành động có thể tạo thêm tác động tài chính hoặc sửa trạng thái nghiệp vụ, không tự thực hiện chỉ vì đã tìm được mã. Cần quy tắc và thẩm quyền cho việc gửi lại, đính chính, xử lý bù hoặc chuyển xử lý thủ công.

## 13. Ca độc lập: theo dấu hai lần hoàn tiền và bản gửi trùng

### 13.1. Dữ kiện và giả định bổ sung

Đơn hàng **900.000 đồng** có hai lần hoàn **300.000 đồng** và **200.000 đồng**; yêu cầu thứ hai gửi trùng. Đây là ca độc lập với vận đơn, sự kiện và các tỷ lệ của bộ giao hàng.

Để đối chiếu được, bổ sung các **giả định học tập**:

- RF-01 là một ý định hoàn hợp lệ 300.000 đồng; RF-02 là một ý định hoàn hợp lệ 200.000 đồng.
- Hai lần nhận của RF-02 là cùng ý định, cùng nội dung, không phải một ý định thứ ba.
- Cả RF-01 và RF-02 thực sự hoàn tất thành công đúng một lần; không có phí, đổi tiền hoặc điều chỉnh khác.
- Mã và quan hệ phía thanh toán trong bảng là giả lập; không khẳng định một nhà cung cấp thực có cùng API hoặc khả năng nhận trùng.

### 13.2. Quan hệ ý định – lần gửi – giao dịch hoàn cuối

| Ý định hoàn | Số tiền, đồng | Mã lần gửi | Mã tiếp nhận nội bộ | Mã giao dịch hoàn cuối của đối tác |
|---|---:|---|---|---|
| RF-01 | 300.000 | FA-01 | IR-01 | PAY-REF-01 |
| RF-02 | 200.000 | FA-02 | IR-02 | PAY-REF-02 |
| RF-02 | 200.000 | FA-03 | IR-02 | PAY-REF-02 |

Ba lần gửi nhưng **hai ý định** và **hai giao dịch hoàn cuối**. PAY-REF-02 xuất hiện hai lần trong bảng nối vì RF-02 được gửi lại, không có nghĩa có hai giao dịch tài chính khác nhau với cùng mã.

Tổng đúng được tính ở cấp giao dịch/ý định hoàn thành đã xác nhận:

    300.000 + 200.000 = 500.000 đồng
    Giá trị còn lại = 900.000 − 500.000 = 400.000 đồng

Nếu cộng cả ba dòng truyền, tổng sai thành **700.000 đồng**, còn lại **200.000 đồng**. Tổng sai vẫn nhỏ hơn 900.000 đồng, nên chỉ kiểm tra không vượt giá trị đơn không đủ phát hiện cùng ý định bị đếm hoặc tác động hai lần.

Cần phân biệt **đếm lặp do bảng nối** với **thực sự có hai giao dịch tài chính**. Trong dữ kiện bảng này chỉ có PAY-REF-01 và PAY-REF-02. Nếu nguồn đối tác cho hai mã hoàn cuối khác nhau cùng RF-02, đó là bằng chứng khác cần điều tra; không tự kết luận từ ba dòng truyền rằng đối tác đã hoàn trùng.

### 13.3. Đường tra cứu khi người dùng báo chưa rõ kết quả

1. Xác định đơn hàng và ý định RF-02 từ nguồn nghiệp vụ, không chỉ tìm các dòng 200.000 đồng.
2. Lấy các lần gửi FA-02/FA-03 và nội dung liên quan.
3. Nối về IR-02, trạng thái và lịch sử xử lý.
4. Nối về PAY-REF-02 và bằng chứng hoàn thành của đối tác theo hợp đồng.
5. Kiểm tra sự nhất quán của tiền, đơn vị, người/đối tượng được hoàn và trạng thái trong phạm vi được phép xem.
6. Ghi kết luận cùng nguồn, thời điểm và phần chưa biết nếu có.

Nếu mất phản hồi, timeout không chứng minh phía thanh toán chưa thực hiện. Tự tạo ý định mới để gửi lại có thể làm mất liên kết và tạo thêm tác động. Cần quy tắc tra cứu/đối soát/gửi lại được các bên thống nhất, dựa trên năng lực thực tế của giao tiếp.

### 13.4. Những thông tin phải xác nhận trong hệ thống thật

Ai tạo mã ý định, mã có ổn định khi gửi lại không, phạm vi duy nhất/vòng đời là gì, cùng mã khác nội dung xử lý ra sao, giao dịch cuối có thể tra cứu theo mã nào và ai xác nhận chênh lệch. Đồng tiền và đơn vị phải được ghi rõ; không dùng tên amount như bằng chứng đủ về đơn vị.

Cùng đơn, cùng tiền và thời gian gần nhau không tự đủ để gộp hai ý định. Có thể có hai khoản hoàn hợp lệ cùng giá trị nếu nghiệp vụ cho phép. Trong ca đã biết hai bản RF-02 là cùng ý định, nên phép tính không cần đoán lại điều đó.

Quy tắc chọn cấp dưới/từ 20.000.000 đồng và kiểm tra chứng từ thuộc ca phiếu duyệt, không tự áp dụng cho hoàn tiền. Fit-Gap hai CRM và lựa chọn ba hồ sơ nhà cung cấp cũng là ca độc lập, không cung cấp khóa hay mẫu số cho hai bộ dữ liệu của bài này.

## 14. Phân công trách nhiệm và lưu gói bằng chứng

BA cần biết ai có thể cung cấp và xác nhận mỗi đoạn trong đường đối chiếu. Người tìm log không tự có quyền sửa nghiệp vụ; người quản lý một hệ thống không tự có quyền kết luận dữ kiện của nguồn khác là sai.

| Đoạn bằng chứng | Vai trò cần tham gia | Đầu ra cần có |
|---|---|---|
| Danh mục nguồn và nghĩa khóa | Chủ dữ liệu/bên gửi | Phạm vi mã, tập kỳ vọng, thời điểm chốt, nội dung có thẩm quyền |
| Bản nhận và phản hồi | Chủ giao tiếp/Gateway | Các lần truyền/nhận, khóa gốc, kết quả tiếp nhận và lỗi |
| Ánh xạ/lịch sử xử lý | Chủ hệ thống nhận | Mã nội bộ, lần xử lý, trạng thái, phiên bản và thời điểm |
| Tác động đích | Chủ dữ liệu hoặc chủ giao dịch ở đích | Mã kết quả, trạng thái, nội dung/tổng tiền thuộc phạm vi |
| Kết luận nghiệp vụ và cách xử lý sai lệch | Chủ quy trình/người có thẩm quyền | Quyết định sửa, gửi lại, đối soát tiếp hoặc xử lý bù theo phạm vi |
| Truy vết và theo dõi | BA/đầu mối điều phối | Liên kết bằng chứng, điểm thiếu, người xử lý và điều kiện đóng |

Trong dự án thật, ghi đầu mối cụ thể, thời hạn có múi giờ và người xác nhận, không chỉ “hỏi IT” hoặc “đối tác xử lý”. Nếu chưa có người nhận, ghi chưa phân công đủ và chuyển đúng người có quyền giao việc.

### Gói bằng chứng ngắn cho một sai lệch

- Mã sai lệch, câu hỏi nghiệp vụ và đối tượng đang được điều tra.
- Namespace và khóa nguồn; các mã lần gửi/nhận, nội bộ, lần xử lý, tác động liên quan.
- Nguồn và thời điểm lấy dữ liệu; cửa sổ/thời điểm chốt, phiên bản yêu cầu/giao tiếp.
- Dữ kiện ở từng hệ thống và ánh xạ, tách phần đã xác nhận với phần suy đoán.
- Kết luận trong phạm vi, ảnh hưởng và điều còn thiếu.
- Người xử lý tiếp, đầu ra/bằng chứng cần có, thời hạn và người xác nhận đóng.

Dùng quyền truy cập và mức dữ liệu phù hợp. Một mã đối chiếu giúp tìm giao dịch nhưng không tự cấp quyền xem toàn bộ thông tin khách hàng. Có thể dùng dữ liệu che bớt và giữ các trường cần để liên kết; tránh sao chép cả hồ sơ nếu không cần cho quyết định.

Các dấu thời gian, trạng thái và liên kết phải giữ phiên bản hoặc bằng chứng tương ứng. Một liên kết trỏ vào bảng trạng thái hiện tại có thể không chứng minh ảnh chụp 08:35 sau khi dữ liệu đã thay đổi.

## 15. Tiêu chí kiểm chứng khả năng theo dấu

Những tiêu chí dưới đây là mẫu học tập; cần hoàn thiện điều kiện và người xác nhận theo phạm vi thực tế.

| Mã | Điều cần kiểm chứng | Dữ liệu/bằng chứng mẫu |
|---|---|---|
| K1 | Mọi bản nhận trong phạm vi có khóa nguồn hoặc trạng thái thiếu khóa nhìn thấy được | receiptId, vận đơn, eventId và kết quả kiểm tra; không lấp mã giả vào ô nguồn |
| K2 | Một sự kiện gửi lại cùng nội dung liên kết đúng sự kiện gốc | R03/R04 → VN-81/E3 → IE-103; các lần nhận vẫn truy được |
| K3 | Khác vận đơn không bị gộp vì eventId giống | VN-81/E1 và VN-82/E1 là hai cặp riêng |
| K4 | Ánh xạ nguồn/nội bộ phù hợp cấp hạt | Kiểm tra tính duy nhất hai chiều theo mô hình đã chốt |
| K5 | Phân biệt thiếu nhận với lỗi sau nhận | VN-81/E2 tại 08:35 khác VN-82/E2 FAILED |
| K6 | Phép nối không nhân tác động hoặc tiền | IE-103 có một PE; RF-02 có một PAY-REF-02 dù nhiều lần gửi |
| K7 | Kết quả gắn đúng mốc quan sát | R06 chỉ được tính sau 08:40; báo cáo cũ không bị viết lại |
| K8 | Xung đột cùng khóa/khác nội dung được phát hiện và giữ dấu | Nhánh thử có nội dung thay đổi, nguồn/đầu mối xử lý rõ |
| K9 | Theo dấu được các nhánh lỗi, không chỉ thành công | IE-202 có trạng thái lỗi, khóa và đầu mối cần hành động |
| K10 | Không có dữ liệu không bị biến thành kết luận quá phạm vi | Thiếu ánh xạ hoặc trạng thái cần rà soát, không tự báo hoàn tất |

Khi kiểm tra dữ liệu thật, còn cần xác nhận bản nhận và bản nội bộ có cùng nội dung/phiên bản có ý nghĩa, không chỉ cùng mã. Truy vấn nhãn trạng thái ở mục 10 chỉ minh họa một góc nhìn của bộ dữ liệu. Ví dụ FAILED nhưng lại có effect, APPLIED nhưng nội dung đích khác, hoặc cùng khóa xung đột cần thêm quy tắc đối soát, không được cho qua vì một cột nhãn đã có giá trị.

K1–K10 là kế hoạch/tiêu chí, chưa phải kết quả chạy. Khi thực hiện phải ghi môi trường, phiên bản, dữ liệu, nguồn quan sát và giới hạn. Người có quyền quyết định chấp nhận theo phạm vi được giao; không suy phê duyệt từ việc bảng truy vết đã có đủ ô.

## 16. Bài tập thực hành

Phần này chỉ nêu đề bài; phần tự đối chiếu ở mục 17. Bộ giao hàng và bộ hoàn tiền độc lập về đối tượng, khóa và phép tính. Không cộng số dòng của hai bộ để tạo một tỷ lệ chung.

### A. Chọn đúng khóa và cấp hạt

Với mô hình giả lập, hãy trả lời:

1. Dùng orderId = ORD-901 để đếm số sự kiện giao hàng có đủ không? Một đơn có bao nhiêu vận đơn trong đề?
2. COR-81 có thể dùng làm khóa duy nhất cho từng sự kiện không? Nó đang nhóm những gì?
3. R03 và R04 có receiptId/attemptId khác nhau. Vì sao không tự là hai sự kiện hoặc hai tác động?
4. VN-81/E1 và VN-82/E1 có bị gộp thành một vì cùng E1 không?
5. Một dòng log chỉ có 200.000 đồng và thời điểm gần RF-02 có đủ để xác nhận cùng ý định không?
6. Một bản thiếu eventId có thể tự điền một mã mới và coi là mã nguồn đã xác nhận không? Cần ghi tình trạng và bước xử lý thế nào?

Lập một bảng gồm đối tượng cần đếm, khóa phù hợp, mã phụ trợ để tìm kiếm và điều không được suy ra.

### B. Đối soát giao hàng tại hai mốc

Dùng dữ kiện ở mục 6–7. Danh mục kỳ vọng có năm cặp. Lúc 08:35 chỉ có R01–R05; R06 đến 08:40 và được áp dụng lúc 08:41. VN-82/E2 vẫn FAILED ở 08:45. Không có thay đổi khác.

1. Đếm ở 08:35: bản nhận, sự kiện duy nhất, bản nhận lại, sự kiện chưa thấy, sự kiện đã áp dụng và sự kiện đã nhận nhưng lỗi.
2. Tính tỷ lệ đã nhận duy nhất trên danh mục; tỷ lệ đã áp dụng trên danh mục và trên nhóm đã nhận. Ghi rõ mẫu số.
3. Trả lời lại các chỉ số ở 08:45. Có được thay kết quả cũ thành đã đủ từ đầu không?
4. Theo dấu VN-81/E3 qua tất cả các mã và nêu kết luận tác động trong phạm vi.
5. Vì sao “Gateway có năm dòng nên đã đủ” và “nguồn chưa gửi VN-82/E2” đều không đúng?
6. Có thể kết luận toàn bộ ORD-901 đã giao xong từ E3 của VN-81 không? Đề còn thiếu quy tắc nào?

### C. Sửa cách đối chiếu và phân loại sai lệch

Một người đưa ra các đề xuất sau:

- C1: nối api_receipts với tác động rồi COUNT(*) để đếm số tác động; không cần nhóm vì tất cả cùng một giao dịch.
- C2: chỉ GROUP BY event_id vì mã E1/E2/E3 ngắn và dễ đọc.
- C3: lấy toàn bộ các lần nhận đến 08:35 nhưng dùng bảng trạng thái hiện tại lúc 08:45 để kết luận lịch sử.
- C4: khi thiếu khóa nguồn thì ghép theo vận đơn, tiền/thời điểm gần nhất; chọn đại dòng đầu để báo cáo không còn trống.
- C5: dùng expected_events làm đầu bảng đã đủ phát hiện mọi dữ liệu ngoài phạm vi, không cần kiểm tra chiều ngược.

Hãy chỉ ra từng vấn đề và cách sửa nguyên tắc. Không cần viết lại toàn bộ SQL.

Xét riêng các nhánh sau, không thêm vào số đếm dữ liệu gốc:

- Một bản nhận lại cùng VN-81/E3 nhưng eventType khác; chưa có quyết định đính chính.
- Có bản nhận cho một cặp nhưng chưa tìm được internalEventId trong nguồn dữ liệu được phép kiểm tra.
- Có trạng thái APPLIED nhưng chưa có bằng chứng tác động ở đích.

Với mỗi nhánh, viết kết luận có phạm vi, thông tin cần bổ sung và vai trò cần tham gia. Tránh gán nguyên nhân cụ thể khi chưa có bằng chứng.

### D. Theo dấu hoàn tiền

Dùng riêng ca ở mục 13: ba dòng gửi, hai ý định, hai mã giao dịch cuối như bảng; hai ý định hoàn tất đúng một lần.

1. Tính tổng hoàn và giá trị còn lại đúng. Nếu cộng ba dòng truyền thì sai thành bao nhiêu?
2. PAY-REF-02 xuất hiện hai lần trong bảng nối có chứng minh đối tác hoàn hai lần không?
3. Viết đường nối từ RF-02 đến các lần gửi, nội bộ và giao dịch cuối.
4. Nếu phát hiện hai mã hoàn cuối khác nhau cùng RF-02, có đủ để tự sửa hoặc gửi bù ngay không? Cần làm rõ điều gì và ai có quyền?
5. Nếu timeout, có được tạo RF-03 mới rồi coi RF-02 chưa xảy ra không? Nêu thông tin cần tra cứu/xác nhận.
6. Viết bốn câu hỏi về phạm vi khóa, đơn vị tiền, vòng đời và trách nhiệm đối soát trước khi vận hành thật.

### E. Ghi một hồ sơ sai lệch

Chọn **VN-82/E2 ở 08:35**. Ghi một hồ sơ ngắn gồm:

- Câu hỏi nghiệp vụ và phạm vi/thời điểm.
- Khóa nguồn, receiptId/attemptId, correlationId, internalEventId và bằng chứng tác động.
- Dữ kiện đã biết; phần nguyên nhân hoặc trạng thái chưa biết.
- Kết luận đúng lớp tiếp nhận/xử lý/tác động.
- Đầu mối cần cung cấp thông tin, đầu ra cần có, điều kiện đóng.
- Cách ghi khi người xử lý hoặc thời hạn chưa được phân công.

Không bịa một quyết định sửa, mã lỗi nguyên nhân hoặc người đã nhận nhiệm vụ nếu đề không cung cấp.

## 17. Gợi ý tự đối chiếu

### A. Giữ đúng đối tượng cần nhận dạng

| Đối tượng/câu hỏi | Khóa chính trong ca | Mã phụ trợ | Điều không được suy ra |
|---|---|---|---|
| Đơn hàng | ORD-901 trong nguồn đã nêu | Hai mã vận đơn | Một vận đơn giao xong nghĩa cả đơn giao xong |
| Vận đơn | trackingNumber trong namespace Carrier-A | orderId, correlationId | Mọi sự kiện cùng vận đơn là một sự kiện |
| Sự kiện | trackingNumber + eventId | internalEventId qua ánh xạ | E1 ở vận đơn khác là cùng sự kiện |
| Lần truyền/nhận | attemptId/receiptId theo quy ước ca | Khóa sự kiện và thời gian | Mỗi lần gửi lại tạo một ý định/sự kiện mới |
| Tác động hành trình | projectionEffectId, nối qua internalEventId | Khóa nguồn và phạm vi tác động | Một effect được nhân qua bảng nối là nhiều effect thực |
| Ý định hoàn | refundIntentId trong phạm vi đơn/nguồn đã thống nhất | Mã lần gửi, mã hoàn cuối | Cùng số tiền và thời điểm gần tự chứng minh trùng |

ORD-901 có **hai vận đơn**, không phải một khóa sự kiện. COR-81 nhóm trao đổi của VN-81 trong ca, gồm nhiều sự kiện; chưa đủ duy nhất cho một sự kiện. R03/R04 cùng VN-81/E3 và nội dung nên là hai lần nhận của một sự kiện; cùng IE-103 và PE-103 xác nhận đường nối trong dữ liệu.

Thiếu eventId cần ghi chưa có khóa nguồn/ánh xạ chưa xác nhận, tìm nguồn có thẩm quyền hoặc dữ kiện hỗ trợ để điều tra. Có thể tạo mã nội bộ để quản lý hồ sơ nhưng không gắn nhãn như mã nguồn đã được xác nhận. Không chọn đại ứng viên để làm hết ô trống.

### B. Các số ở hai mốc

Ở **08:35**:

- Bản nhận: **năm** R01–R05.
- Sự kiện duy nhất: **bốn** cặp VN-81/E1, VN-81/E3, VN-82/E1, VN-82/E2.
- Bản nhận lại cùng nội dung: **một**, R04.
- Chưa thấy theo kỳ vọng: **VN-81/E2**, một cặp.
- Đã áp dụng thành công: **ba** — IE-101, IE-201, IE-103.
- Đã nhận nhưng lỗi: **một** — IE-202 của VN-82/E2.

Tỷ lệ nhận duy nhất trên danh mục = **4/5 = 80%**. Áp dụng trên danh mục = **3/5 = 60%**; áp dụng trên nhóm đã nhận/chấp nhận = **3/4 = 75%**. Chưa có mục tiêu hoặc tiêu chí chất lượng để gắn những tỷ lệ mô tả này với kết luận đạt vận hành.

Ở **08:45**:

- Bản nhận: **sáu**; sự kiện duy nhất: **năm**; bản nhận lại: **một**.
- Không còn cặp thiếu theo danh mục năm cặp.
- Đã áp dụng: **bốn**; vẫn lỗi: **một**, VN-82/E2.
- Bao phủ nhận = **5/5 = 100%**; áp dụng trên danh mục/nhóm nhận lúc này = **4/5 = 80%**.

Ghi nhận VN-81/E2 đến muộn và được áp dụng ở lượt sau; giữ mốc cũ. Không viết lại lịch sử 08:35.

Đường VN-81/E3: nguồn → R03/A03 và R04/A04 → IE-103 → PE-103, với COR-81 hỗ trợ tìm kiếm. Kết luận trong phạm vi là hai bản nhận cùng nội dung, một sự kiện nội bộ và một tác động hành trình đã xác nhận; không tự bảo đảm mọi tác động ngoài bộ dữ liệu đều không lặp.

Năm dòng Gateway không bằng năm sự kiện vì một dòng là bản nhận lại. VN-82/E2 có R05/IE-202 nên không được nói nguồn chưa gửi; vấn đề quan sát là xử lý sau nhận còn FAILED. Không biết nguyên nhân kỹ thuật từ bảng này.

E3 của VN-81 không xác nhận VN-82 giao xong hoặc ORD-901 hoàn tất. Cần quy tắc hoàn tất đơn với nhiều vận đơn, trạng thái từng vận đơn, ngoại lệ và nguồn xác nhận theo nghiệp vụ. Dữ kiện không cho phép tự đặt quy tắc đó.

### C. Sửa phép nối và giữ giới hạn kết luận

**C1:** nối trực tiếp raw receipt với effect có thể lặp PE-103 qua R03/R04. Nhóm dữ liệu ở cấp sự kiện/tác động đúng nghĩa, kiểm tra quan hệ và đếm theo định danh cần thiết. DISTINCT tùy tiện có thể che lỗi chứ không thay phân tích cấp hạt.

**C2:** eventId chỉ duy nhất trong vận đơn của ca. Dùng cặp trackingNumber/eventId trong namespace đã chọn. Nếu mở rộng nhiều nguồn, xác nhận thêm phạm vi nguồn trước khi nối.

**C3:** mốc nhận 08:35 và trạng thái hiện tại 08:45 không cùng ảnh chụp. Cần snapshot/lịch sử đủ tái lập trạng thái ở mốc cần kết luận; nếu không có, ghi không đủ dữ liệu lịch sử, không giả vờ trạng thái mới đã tồn tại trước đó.

**C4:** dữ liệu gần nhau chỉ cho ứng viên, chưa đủ xác nhận cùng giao dịch. Giữ trạng thái chưa xác nhận, tìm nguồn/ánh xạ có thẩm quyền; không chọn đại hoặc tạo mã giả để báo cáo đầy đủ.

**C5:** đầu bảng kỳ vọng chỉ bao phủ các cặp kỳ vọng và tình trạng nhận của chúng. Cần kiểm tra chiều ngược cho bản nhận ngoài danh mục, cùng chất lượng danh mục/cửa sổ; có dữ liệu ngoài danh mục chưa tự chứng minh dữ liệu nhận sai.

Ba nhánh sai lệch:

- **Cùng khóa khác eventType:** phát hiện xung đột nội dung/nhận dạng theo mô hình; giữ cả bằng chứng, không tự gộp như bản trùng hoặc ghi đè. Nguồn/chủ nghiệp vụ và chủ tích hợp cần xác nhận có đính chính hợp lệ hay lỗi nào, rồi xử lý theo thẩm quyền.
- **Có receipt, chưa thấy internalEventId:** đã có bằng chứng nhận nhưng chưa nối được sang xử lý trong phạm vi nguồn đã xem. Cần chủ Gateway/hệ thống nhận kiểm tra kiểm tra dữ liệu, ánh xạ, độ trễ và cách trích xuất. Không tự kết luận chưa bao giờ xử lý ở mọi nơi.
- **APPLIED, chưa có bằng chứng đích:** các lớp bằng chứng chưa khớp hoặc chưa đủ; kiểm tra nghĩa APPLIED, đích được xem, mốc, độ trễ và dữ liệu tác động. Cần chủ hệ thống xử lý/đích cung cấp thêm; chưa được kết luận tác động thực chắc chắn mất hoặc đã hoàn tất đầy đủ.

### D. Hai ý định, nhiều lần truyền

Tổng hoàn đúng **500.000 đồng**, còn lại **400.000 đồng**. Cộng ba dòng truyền cho tổng sai **700.000 đồng**, còn lại **200.000 đồng**. Các giá trị sai có thể chỉ là đếm lặp do biểu diễn, chưa tự chứng minh tiền thực tế đã hoàn lặp.

PAY-REF-02 xuất hiện ở hai dòng vì FA-02/FA-03 cùng RF-02. Trong dữ kiện chỉ có một giao dịch cuối PAY-REF-02, nên không được kết luận đối tác đã hoàn hai lần từ sự lặp của bảng nối.

Đường nối: RF-02 → FA-02 và FA-03 → IR-02 → PAY-REF-02 → bằng chứng hoàn tất theo giả định. Cần giữ cả hai lần truyền và chỉ tính một tác động đã xác nhận ở cấp cần tính.

Nếu thực sự có hai mã hoàn cuối khác nhau cùng RF-02, ghi sai lệch và kiểm tra nội dung, trạng thái, mốc, ý nghĩa mã và nguồn xác nhận. Cần chủ giao dịch/đối tác và người có thẩm quyền quyết định cách xử lý; người truy vấn hoặc BA không tự sửa sổ hay tạo hoàn/bù chỉ vì đã thấy hai mã.

Timeout không chứng minh RF-02 chưa xảy ra. Không tự tạo RF-03 mới để gửi lại; cần tra cứu và đối soát kết quả với mã ý định gốc, năng lực API và quy tắc gửi lại thực sự đã thống nhất.

Bốn nhóm câu hỏi cần có:

1. Ai tạo refundIntentId, duy nhất ở phạm vi nào, có giữ qua gửi lại và cùng mã khác nội dung xử lý ra sao?
2. Giá trị tiền là đồng nào/đơn vị nào, tính phần còn được hoàn từ các trạng thái nào?
3. Khóa/lịch sử được giữ bao lâu so với thời gian có thể gửi lại và đối soát? Mã có tái sử dụng không?
4. Kết quả cuối lấy từ nguồn nào, ai cung cấp ánh xạ, ai điều tra chênh lệch và ai có quyền quyết định sửa hoặc xử lý bù?

Không mang ngưỡng cấp duyệt hoặc mẫu số sự kiện giao hàng vào các câu trả lời này.

### E. Hồ sơ ngắn cho VN-82/E2

Một mẫu phù hợp:

> **Đối tượng/mốc:** VN-82/E2 của Carrier-A, ảnh chụp 08:35 ngày 20/04/2027 UTC. **Câu hỏi:** sự kiện đã đến và tác động hành trình đã hoàn tất chưa? **Bằng chứng:** có R05/A05 lúc 08:33, COR-82, ánh xạ IE-202; trạng thái IE-202 là FAILED ở mốc chốt; chưa có bản ghi tác động hành trình tương ứng trong nguồn đích thuộc phạm vi. **Kết luận:** đã nhận/chấp nhận vào xử lý nhưng chưa có áp dụng thành công theo dữ kiện, không phải trường hợp nguồn chưa gửi. **Chưa biết:** nguyên nhân lỗi và hành động khắc phục phù hợp. **Bước tiếp:** chủ hệ thống xử lý cung cấp lịch sử/lỗi và phương án theo quy tắc, chủ đích hỗ trợ xác nhận kết quả; đầu mối/thời hạn cụ thể còn chờ phân công. **Điều kiện đóng:** có kết quả xử lý hoặc quyết định giải quyết được người có quyền xác nhận, bằng chứng đích khớp, lịch sử cũ và các mã được giữ.

Không cần tự đặt một mã lỗi, người đã nhận nhiệm vụ hay nguyên nhân mạng. Khi xử lý lại, giữ liên kết IE-202 với các lần thử và kết quả mới; không sửa mất dữ kiện FAILED lúc 08:35.

## 18. Mẫu đường đối chiếu có thể tái sử dụng

| Thành phần | Nội dung cần ghi |
|---|---|
| Câu hỏi và phạm vi | Muốn biết trạng thái/tác động gì, đối tượng, nguồn và thời điểm chốt nào? |
| Khóa nghiệp vụ | Trường/tổ hợp, namespace, người cấp, tính ổn định và chuẩn hóa |
| Quan hệ đối tượng | Đơn – vận đơn – sự kiện hoặc đơn – ý định – giao dịch; cấp hạt từng nguồn |
| Lần truyền/nhận | Mã, thời điểm, nội dung và liên kết về khóa gốc |
| Ánh xạ nội bộ | Mã nội bộ, tính duy nhất, nguồn xác nhận và phần chưa rõ |
| Lần xử lý/trạng thái | Thành công, lỗi, đang chờ, phiên bản và mốc lịch sử |
| Tác động cuối | Mã kết quả, mục đích/đích, trạng thái và nội dung/tổng tiền cần đối soát |
| Nguồn kỳ vọng | Danh mục độc lập, cách lấy đủ, cửa sổ và độ tin cậy |
| Phép đếm/nối | Đối tượng đếm, khóa nhóm, mẫu số, xử lý trùng/xung đột và tránh nhân dòng |
| Kết luận | Điều đã được chứng minh, giới hạn, dữ liệu thiếu và điều không được suy ra |
| Trách nhiệm/bằng chứng | Người cung cấp, người xử lý, đầu ra, thời hạn và người xác nhận |
| Lịch sử | Lượt đối soát trước/sau, nhận muộn, thử lại và quyết định thay thế |

Khi một giao dịch có vấn đề, đường đối chiếu cần giúp người khác tìm lại được cùng bằng chứng mà không phải đoán từ số tiền hoặc giờ gần nhau. Giữ đúng khóa, cấp hạt, ánh xạ và mốc thời gian cho phép nhóm biết phần nào đã được xác nhận, phần nào còn thiếu và ai cần tiếp tục điều tra đến khi có kết quả trong đúng phạm vi.
