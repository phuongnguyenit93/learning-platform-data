# Phát hiện nhiều hồ sơ tham gia cho cùng người hoặc đối tượng

> Phát hiện giống nhau chỉ là điểm bắt đầu: hai hồ sơ có thể là một lần gửi lại, hai nhu cầu bảo vệ hợp lệ hoặc một sai lệch định danh cần làm rõ. BA bảo hiểm phải thiết kế cách phân loại có bằng chứng, không biến cảnh báo trùng thành kết luận gian lận, từ chối bảo hiểm hay tự động xóa quyền lợi của khách hàng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt trùng chủ thể, trùng đối tượng, trùng lần gửi, trùng nhu cầu tham gia và chồng lấn phạm vi bảo hiểm.
- Chọn dữ liệu đối sánh đúng cho người được bảo hiểm, bên mua và tài sản, không lấy số điện thoại dùng chung làm khóa duy nhất.
- Đặc tả luồng phát hiện, xác minh, liên kết và xử lý nhiều hồ sơ mà vẫn giữ nguồn khai báo, phiên bản và quyền quyết định.
- Xác định đúng tập hồ sơ cần đưa vào tổng mức đề nghị bảo hiểm phục vụ thẩm định, tránh cộng lặp bản gửi lại hoặc phiên bản đã thay thế.
- Nối quyết định ở giai đoạn tham gia với phiên bản hợp đồng, hồ sơ bổ sung và kiểm soát hạn mức khi giải quyết quyền lợi sau này.
- Viết quy tắc, đầu ra xử lý và tiêu chí chấp nhận cho tình huống nhầm người, xử lý đồng thời, dữ liệu thiếu và phát hiện trùng muộn.

## 1. Phạm vi: đang phát hiện điều gì?

Bài học tập trung vào hồ sơ yêu cầu tham gia bảo hiểm trước khi phát hành và điểm nối sang quản lý hợp đồng. Đây không phải bài xây dựng hệ thống nhận diện khách hàng tổng quát, thiết kế mô hình học máy hay hướng dẫn điều tra gian lận.

Một hồ sơ cần được nhìn trên ít nhất ba trục:

1. **Chủ thể hoặc đối tượng là ai/cái gì?** Cùng một người được bảo hiểm có thể xuất hiện dưới nhiều mã khách hàng; một địa điểm có thể chứa nhiều tài sản khác nhau.
2. **Ý định nghiệp vụ là gì?** Gửi lại cùng hồ sơ, sửa đề nghị cũ, xin thêm bảo vệ, thay thế một đề nghị hay tham gia kỳ mới là những ý định khác nhau.
3. **Các phạm vi và thời gian có giao nhau không?** Hai hồ sơ cùng đối tượng nhưng khác quyền lợi hoặc kỳ bảo hiểm không thể bị đánh đồng chỉ bằng tên sản phẩm.

Các mã, số tiền, ngưỡng, thời gian và quy tắc vận hành trong ví dụ dưới đây đều là dữ liệu giả lập. Chúng không phải điều kiện của một sản phẩm có thật hoặc ngưỡng do pháp luật quy định.

### 1.1 Năm khái niệm không được gộp thành một cờ “trùng”

| Khái niệm | Câu hỏi cần trả lời | Ví dụ | Kết quả có thể cần |
| --- | --- | --- | --- |
| Trùng bản ghi chủ thể | Hai mã nội bộ có chỉ cùng một người/tổ chức không? | Một người có mã cũ và mã mới sau chuyển hệ thống | Xác minh, liên kết định danh; chưa kết luận hồ sơ trùng |
| Trùng lần gửi | Cùng một thao tác nộp có được nhận nhiều lần không? | Ứng dụng gửi lại sau khi mất phản hồi | Trả lại kết quả đã nhận, không tạo nghĩa vụ mới |
| Trùng ý định tham gia | Hai lần nộp khác khóa kỹ thuật có thực chất cùng một đề nghị không? | Tư vấn viên nhập lại hồ sơ đã nộp ở kênh khác | Xác minh ý định, xác định hồ sơ tiếp tục xử lý |
| Nhiều đề nghị độc lập | Khách hàng có chủ ý yêu cầu nhiều bảo vệ không? | Mua thêm một hợp đồng nhân thọ | Xử lý riêng nhưng có thể thẩm định trên tổng mức liên quan |
| Chồng lấn bảo hiểm | Các bảo vệ hiện hữu/đề nghị có giao nhau trên đối tượng, rủi ro và thời gian không? | Hai đề nghị bảo hiểm cùng máy móc trong một kỳ | Phân tích phạm vi và chuyển người có thẩm quyền, không xóa hồ sơ |

Kết luận “cùng người” không suy ra “cùng đề nghị”. Kết luận “cùng tài sản” cũng không đủ để suy ra mọi điều kiện của bảo hiểm trùng theo pháp luật đã thỏa mãn.

### 1.2 Nhiều hợp đồng không đồng nghĩa với hồ sơ lỗi

Hướng dẫn của Prudential về việc tham gia nhiều bảo hiểm nhân thọ cho thấy một người có thể có nhiều hợp đồng. Vì vậy, thiết kế đầu vào phải cho phép ghi nhận nhu cầu độc lập thay vì cấm tất cả hồ sơ thứ hai; việc chấp thuận và quyền lợi thực tế vẫn phải đối chiếu từng hợp đồng. Đây không phải lời khuyên mua thêm bảo hiểm. [Nguồn: Prudential Việt Nam](https://www.prudential.com.vn/vi/blog-nhip-song-khoe/mot-nguoi-mua-nhieu-bao-hiem-nhan-tho-duoc-khong-va-can-luu-y-gi/).

Với bảo hiểm tài sản, Điều 49 của Luật Kinh doanh bảo hiểm trong văn bản hợp nhất 31/VBHN-VPQH yêu cầu đối chiếu cả phạm vi, đối tượng, thời hạn, sự kiện và việc tổng số tiền bảo hiểm vượt giá thị trường của tài sản tại thời điểm giao kết để xác định hợp đồng bảo hiểm trùng. Hai giấy yêu cầu chưa phải hai hợp đồng; BA không được chỉ thấy hai dòng dữ liệu rồi áp ngay kết luận pháp lý đó. [Nguồn: Văn phòng Quốc hội, Điều 49](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).

## 2. Bắt đầu từ đúng vai trò và đúng đối tượng

### 2.1 Với hồ sơ bảo hiểm con người

| Vai trò | Dữ liệu cần đối chiếu | Sai lầm nếu dùng nhầm |
| --- | --- | --- |
| Bên mua bảo hiểm | Mã chủ thể, giấy tờ đã xác minh, tư cách giao kết, quan hệ với người được bảo hiểm | Một cha/mẹ mua cho nhiều con bị coi là nhiều hồ sơ cho cùng người |
| Người được bảo hiểm | Mã người, giấy tờ hoặc bộ bằng chứng phù hợp, ngày sinh, lịch sử định danh | Tổng mức bảo vệ bị tính cho bên mua thay vì người được bảo hiểm |
| Người thụ hưởng | Mã chỉ định, chủ thể nhận quyền lợi, hiệu lực chỉ định theo hợp đồng | Nhiều người có cùng người thụ hưởng bị gộp thành một người được bảo hiểm |
| Người nộp/đại diện | Mã thao tác, căn cứ đại diện, phạm vi được nộp hoặc xác nhận | Tư vấn viên/đại diện bị xem là chủ sở hữu mọi hồ sơ họ gửi |
| Người liên hệ | Thông tin liên hệ và mục đích sử dụng | Số điện thoại dùng chung trở thành “bằng chứng” cùng người |

Một người có thể giữ nhiều vai trò trên một hồ sơ. Tuy nhiên, mỗi liên kết phải nêu rõ vai trò đang được so sánh. Cặp `H001: người được bảo hiểm` với `H002: người thụ hưởng` không được đưa vào quy tắc “trùng người được bảo hiểm” chỉ vì trùng mã chủ thể.

NIST SP 800-63A-4 phân biệt việc phân giải danh tính, kiểm tra bằng chứng và xác minh người xuất trình. Trong bài này, cách phân biệt đó chỉ được dùng làm điểm tham khảo để không coi một thuộc tính giống nhau là toàn bộ quá trình xác minh; NIST không quyết định quyền được tham gia bảo hiểm. [Nguồn: NIST, Identity Proofing Overview](https://pages.nist.gov/800-63-4/sp800-63a/proofing/).

### 2.2 Với hồ sơ bảo hiểm tài sản và đối tượng khác

Không tồn tại một khóa chung cho mọi loại đối tượng. BA cần cùng nghiệp vụ xác định đơn vị nhận diện và phạm vi của nó.

| Loại đối tượng giả lập | Dấu hiệu nhận diện có ích | Phải kiểm tra thêm |
| --- | --- | --- |
| Xe | Số khung đã xác minh, loại xe, giấy tờ liên quan | Biển số có thể thay đổi; khác lỗi nhập với khác xe |
| Máy móc | Nhà sản xuất, dòng máy, số sê-ri, hồ sơ tài sản | Sê-ri có thể chỉ duy nhất trong một phạm vi nhà sản xuất |
| Nhà/kho | Vị trí, mã công trình, phạm vi phần nhà được kê khai | Một địa chỉ có nhiều tòa, nhiều tầng hoặc nhiều đơn vị sử dụng |
| Hàng hóa | Chủ thể có quyền lợi, loại hàng, lô, kho, kỳ kê khai | Cùng kho không có nghĩa cùng lô; giá trị thay đổi theo kỳ |
| Trách nhiệm | Chủ thể, hoạt động, phạm vi trách nhiệm, kỳ và điều kiện kích hoạt | Cùng doanh nghiệp không có nghĩa cùng rủi ro được bảo hiểm |

Ví dụ: hồ sơ A đề nghị bảo hiểm phần nhà của chủ kho; hồ sơ B đề nghị bảo hiểm hàng tồn của bên thuê ở cùng địa chỉ. Địa chỉ giống nhau tạo một ứng viên đối chiếu, không đủ để gộp hai đối tượng hoặc tự cộng hai số tiền như cùng tài sản.

## 3. Dữ liệu tối thiểu cho một lần kiểm tra

Kết quả phát hiện phải có thể giải thích: đã so với ai, trên phiên bản nào, vì sao có cảnh báo và cảnh báo tác động đến bước nào.

| Nhóm | Trường nghiệp vụ minh họa | Mục đích |
| --- | --- | --- |
| Hồ sơ | `applicationId`, `applicationVersion`, trạng thái, kênh, thời điểm nhận | Nhận diện đúng lần tiếp nhận và ảnh chụp hồ sơ |
| Ý định | `intentId`, loại yêu cầu, hồ sơ gốc, quan hệ bổ sung/thay thế/mua thêm | Tách đề nghị mới khỏi sửa hoặc gửi lại |
| Chủ thể | `partyId`, vai trò, nguồn và trạng thái xác minh thuộc tính | Tránh ghép nhầm người hoặc vai trò |
| Đối tượng | `insuredObjectId`, loại đối tượng, khóa nhận diện theo loại | Đối chiếu đúng tài sản hoặc phạm vi trách nhiệm |
| Bảo vệ | Sản phẩm/phiên bản quy tắc, quyền lợi, số tiền đề nghị, đơn vị tiền | Đánh giá tổng mức hoặc chồng lấn có ý nghĩa |
| Thời gian | Kỳ bảo vệ đề nghị, mốc bắt đầu/kết thúc, múi giờ nếu cần | Không nhầm kỳ cũ với kỳ mới |
| Gửi nhận | Mã yêu cầu của kênh, khóa chống xử lý lặp, kết quả tiếp nhận | Phân biệt gửi lại kỹ thuật với ý định khác |
| Đối sánh | Mã lần quét, phiên bản quy tắc, tập nguồn, thời điểm chốt dữ liệu | Biết giới hạn của kết quả “không tìm thấy” |
| Quyết định | Loại quan hệ, người quyết định, lý do, bằng chứng, phạm vi hiệu lực | Tạo kết quả có thể kiểm tra lại |

Không nên lưu toàn bộ hồ sơ y tế hoặc toàn bộ giấy tờ vào bản cảnh báo chỉ để “có đủ chứng cứ”. Bản cảnh báo có thể giữ mã tham chiếu và tóm tắt cần thiết; người có quyền mới mở tài liệu gốc qua cơ chế kiểm soát tương ứng.

Một giá trị trống không phải bằng chứng không trùng. Hai hồ sơ đều thiếu ngày sinh không được tính là “khớp ngày sinh”. Tương tự, dữ liệu nhập từ OCR chưa kiểm chứng phải có chất lượng và nguồn riêng, không tự nâng thành thuộc tính đã xác minh.

## 4. Thiết kế phép đối sánh theo hai tầng

### 4.1 Tầng tạo ứng viên: tìm đủ rộng nhưng chưa quyết định

Tạo ứng viên nghĩa là chọn các hồ sơ đáng đưa ra so sánh. Có thể dùng nhiều lối tìm, chẳng hạn:

- Cùng mã người được bảo hiểm đã xác minh hoặc cùng liên kết giữa giấy tờ cũ/mới đã được chấp nhận.
- Cùng tên chuẩn hóa và ngày sinh để phát hiện trường hợp chưa có mã thống nhất.
- Cùng số khung hoặc cùng khóa tài sản theo loại.
- Cùng mã đề nghị từ kênh hoặc cùng tham chiếu hồ sơ gốc.
- Giao nhau về kỳ bảo vệ, loại quyền lợi và đối tượng để tìm nguy cơ chồng lấn.

Các dấu hiệu yếu như số điện thoại, địa chỉ hoặc tên không dấu giúp mở rộng danh sách chứ không tự xác nhận danh tính. Việc bỏ dấu hoặc chuẩn hóa tên phục vụ tìm kiếm phải giữ nguyên dữ liệu gốc và phiên bản phép chuẩn hóa.

BA không cần chọn thuật toán tìm kiếm trong bài đặc tả nghiệp vụ này, nhưng phải mô tả ý nghĩa của dữ liệu thiếu, sai và mâu thuẫn. Nếu có điểm số, cần ghi rõ điểm dùng để xếp hàng kiểm tra hay cho phép hành động nào, không đặt một tỷ lệ “độ giống” rồi mặc nhiên cho phép hủy hồ sơ.

### 4.2 Tầng phân loại: xác định quan hệ và hành động

| Bằng chứng đã có | Phân loại dự kiến | Hành động phù hợp trong quy trình giả lập |
| --- | --- | --- |
| Cùng khóa gửi nhận, cùng nội dung nghiệp vụ đã nhận | Gửi lại cùng thao tác | Trả kết quả cũ, ghi lần thử lại, không mở tác vụ thẩm định thứ hai |
| Cùng khóa gửi nhận nhưng nội dung nghiệp vụ đổi | Xung đột khóa yêu cầu | Không ghi đè; trả lỗi có cách tiếp tục bằng luồng sửa hoặc yêu cầu mới |
| Khác khóa gửi, cùng người và có xác nhận cùng ý định | Hai bản của cùng đề nghị | Liên kết, chọn hồ sơ tiếp tục theo thẩm quyền; giữ dấu vết hai lần nhận |
| Cùng người, có bằng chứng hai nhu cầu độc lập | Nhiều đề nghị riêng | Tiếp tục riêng, kiểm tra tổng mức theo quy tắc sản phẩm |
| Cùng tài sản nhưng chưa rõ quyền lợi, phạm vi và kỳ | Chờ phân giải chồng lấn | Yêu cầu đúng dữ liệu còn thiếu, không kết luận đã bảo hiểm trùng |
| Trùng tên/số điện thoại nhưng giấy tờ hợp lệ chỉ hai người khác nhau | Không cùng chủ thể trong phạm vi kiểm tra | Kết thúc cảnh báo với lý do; không gộp danh tính |
| Bằng chứng mâu thuẫn hoặc nguồn chưa sẵn sàng | Chưa đủ kết luận | Giữ trạng thái chờ, chỉ rõ bước bị giữ và người xử lý |

Việc đóng một bản gửi trùng có thể ảnh hưởng phí đã nộp, thông báo, chữ ký và tác vụ thẩm định. “Không tạo thêm đề nghị” không đồng nghĩa “tự hoàn phí” hoặc “tự hủy hợp đồng”. Những việc đó có quy trình, thẩm quyền và bằng chứng riêng.

### 4.3 Ba loại trùng phải có ba cách xử lý khác nhau

- **Trùng thao tác:** ngăn tác dụng lặp của cùng một lệnh đã nhận.
- **Trùng nghiệp vụ:** cần bằng chứng về ý định; việc khách hàng gửi qua hai kênh không đủ để tự chọn bên nào có quyền sở hữu nhu cầu.
- **Nhiều bảo vệ liên quan:** giữ từng đề nghị và từng hợp đồng; thẩm định hoặc giải quyết quyền lợi theo quy tắc tương ứng.

Một công cụ có thể hỗ trợ cả ba, nhưng không nên dùng cùng một mã trạng thái cho chúng. Nếu chỉ có `DUPLICATE=true`, người vận hành sẽ không biết phải trả lại biên nhận, gọi xác minh, chuyển thẩm định hay gỡ liên kết sai.

## 5. Kiểm tra ở thời điểm nào và so với tập nào?

### 5.1 Các điểm kiểm tra có giá trị khác nhau

| Điểm | Mục tiêu | Không được suy ra |
| --- | --- | --- |
| Lưu nháp | Gợi ý người dùng nối với bản đang làm, giảm nhập lại | Đã kiểm tra toàn bộ hệ thống hoặc đã chấp thuận tham gia |
| Nộp hồ sơ | Chống xử lý lại cùng lần gửi, mở cảnh báo có bằng chứng | Không có cảnh báo nghĩa chắc chắn không có hồ sơ khác |
| Thêm bằng chứng định danh | Chạy lại khi mã người hoặc khóa tài sản thay đổi | Kết quả cũ vẫn còn đúng dù đầu vào đổi |
| Trước thẩm định quyết định | Cung cấp tổng mức và các nhu cầu liên quan | Một tổng mức tự động thay quyết định thẩm định |
| Trước phát hành | Chốt lại các thay đổi quan trọng sau lần kiểm tra gần nhất | Quyết định trên ảnh chụp cũ đủ cho mọi phiên bản mới |
| Phát hiện muộn sau phát hành | Chuyển xử lý hợp đồng hiện hữu có kiểm soát | Được xóa hợp đồng vì hệ thống tìm thấy dấu hiệu trùng |

Không nhất thiết mọi sự kiện đều chạy cùng một phép quét toàn kho. Điều cần đặc tả là sự kiện nào làm kết quả hết giá trị, tập dữ liệu nào cần được kiểm tra lại và bước nào không được đi tiếp khi chưa có quyết định còn hiệu lực.

### 5.2 Tập tìm kiếm phải bao gồm đúng trạng thái

Nếu chỉ tìm hồ sơ đang mở, hệ thống có thể bỏ qua hợp đồng đã phát hành. Nếu chỉ tìm hợp đồng hiện hữu, hai đề nghị đang cùng chờ sẽ không thấy nhau. Một đặc tả cần liệt kê tối thiểu:

- Hồ sơ nháp có được dùng làm gợi ý không, và có được đưa vào tổng mức thẩm định không.
- Hồ sơ đã nộp, đang bổ sung, đang thẩm định và đã chấp thuận nhưng chưa phát hành.
- Hợp đồng có hiệu lực hoặc các trạng thái được sản phẩm yêu cầu xem xét.
- Hồ sơ rút, bị từ chối, đóng do gửi trùng hoặc phiên bản đã thay thế: còn được dùng để truy vết nhưng có cộng tổng không.
- Dữ liệu từ hệ thống khác được phép tra cứu, độ trễ và khả năng gián đoạn.

Kết quả nên viết “không có ứng viên trong nguồn X, trạng thái Y, ảnh chụp Z” thay vì “khách hàng không có bảo hiểm khác”. Không được ngầm giả định doanh nghiệp nhìn thấy mọi hồ sơ ở các doanh nghiệp bảo hiểm khác.

### 5.3 Nguồn chậm hoặc lỗi không phải kết quả sạch

Phân biệt ít nhất ba kết quả của lần kiểm tra:

1. Đã kiểm tra đủ phạm vi cấu hình, có hoặc không có ứng viên.
2. Chỉ kiểm tra được một phần; cần ghi rõ nguồn thiếu và tác động.
3. Không thực hiện được; cần cơ chế thử lại hoặc xử lý ngoại lệ được phê duyệt.

Người dùng phải thấy trạng thái phù hợp với quyền của họ. Trạng thái “đang xác minh thông tin liên quan” có thể đủ ở kênh nộp; màn hình nghiệp vụ có thể hiển thị nguồn lỗi. Không vì cần giải thích mà tiết lộ hồ sơ của người khác cho kênh bán.

## 6. Luồng nghiệp vụ và thẩm quyền xử lý

```mermaid
flowchart TD
    A["Nhận hồ sơ hoặc thay đổi quan trọng"] --> B["Kiểm tra khóa gửi và phiên bản"]
    B --> C{"Đúng lần gửi đã nhận?"}
    C -->|Có| D["Trả kết quả cũ hoặc báo xung đột"]
    C -->|Không| E["Tạo ứng viên theo vai trò và đối tượng"]
    E --> F["Đối chiếu nguồn, kỳ và nội dung đề nghị"]
    F --> G{"Đủ bằng chứng phân loại?"}
    G -->|Chưa| H["Bổ sung hoặc chuyển người phân giải"]
    H --> F
    G -->|Đủ| I["Ghi quan hệ và quyết định có thẩm quyền"]
    I --> J["Cập nhật tập đề nghị và tổng mức liên quan"]
    J --> K["Chạy lại kiểm tra khi đầu vào thay đổi"]
    K --> L["Thẩm định và phát hành theo quyết định còn hiệu lực"]
    L --> M["Giữ truy vết sang quản lý hợp đồng"]
```

Một cảnh báo có thể đi qua `Mới → Đang phân giải → Chờ bổ sung → Đã kết luận`, nhưng kết luận phải có kiểu rõ ràng: cùng ý định, độc lập, không cùng đối tượng hoặc chưa đủ dữ liệu theo cơ chế ngoại lệ. Không dùng trạng thái “đã xử lý” mà không lưu kết quả.

Cần tách người có quyền sửa dữ liệu định danh, người có quyền phân giải quan hệ và người có quyền phê duyệt phát hành. Việc phân giải “cùng người” không tự trao quyền xem toàn bộ hồ sơ sức khỏe hay thay đổi người thụ hưởng.

### 6.1 Bản ghi quyết định cần có gì?

Một bản ghi minh họa `REL-DECISION` gồm:

- Hai hoặc nhiều hồ sơ/phiên bản được so sánh, cùng vai trò hoặc đối tượng được kiểm tra.
- Tập bằng chứng đủ dùng, nguồn, thời điểm và trạng thái kiểm chứng.
- Kết luận về danh tính và kết luận về ý định được ghi riêng.
- Loại quan hệ: gửi lại, thay thế, bổ sung, độc lập, không cùng đối tượng hoặc cần điều tra thêm.
- Hồ sơ tiếp tục xử lý nếu có; nghĩa vụ đối soát phí và thông báo được chuyển đi đâu.
- Người ra quyết định, phạm vi thẩm quyền, thời điểm và lý do.
- Tác động đến tác vụ đang mở, tổng mức thẩm định và điều kiện phải kiểm tra lại.
- Mã quyết định bị thay thế khi cần sửa kết luận; không âm thầm sửa lịch sử.

### 6.2 Trường hợp phát hiện đã gộp nhầm

Giả sử hồ sơ hai chị em sinh đôi từng bị liên kết cùng người do tên tương tự, ngày sinh và số liên hệ giống nhau. Khi có bằng chứng khác người:

1. Chặn việc dùng liên kết sai cho quyết định mới theo quy trình sự cố dữ liệu.
2. Ghi quyết định đảo liên kết với bằng chứng và người duyệt.
3. Phân tách lại các quan hệ hồ sơ, không sao chép tùy tiện dữ liệu nhạy cảm giữa hai người.
4. Tính lại những tổng mức và cảnh báo đã dùng liên kết sai.
5. Chuyển các quyết định thẩm định/phát hành có thể bị ảnh hưởng cho đúng đơn vị rà soát.
6. Lưu lịch sử đã sửa để biết báo cáo quá khứ được lập từ dữ liệu nào.

Đảo liên kết không phải xóa dấu vết lỗi; mục tiêu là khôi phục đúng chủ thể và xử lý các hệ quả đã phát sinh.

## 7. Cộng tổng mức đề nghị: chỉ khi đã xác định đúng đơn vị

Trong bảo hiểm con người, sản phẩm có thể yêu cầu thẩm định trên tổng mức bảo vệ của một người. Đó là phép tổng hợp phục vụ một mục đích cụ thể, không phải phép cộng mọi con số thấy trên màn hình.

### 7.1 Công thức làm việc trong mô hình giả lập

Giả sử quy tắc nội bộ `AGG-LIFE/01` dùng cho quyền lợi tử vong cơ bản và một kỳ tham chiếu đã xác định:

```text
Tổng mức để chuyển thẩm định tăng cường
= mức của các hợp đồng thuộc tập hiện hữu được quy tắc chọn
+ mức của các ý định tham gia đang mở được quy tắc chọn

Mỗi ý định tham gia chỉ lấy một phiên bản nghiệp vụ hiện hành.
Bản gửi lại cùng ý định không tạo thêm một khoản cộng.
```

Cần chốt đơn vị tiền, thời điểm quy đổi nếu khác tiền tệ, trạng thái được tính, loại quyền lợi và xử lý thay thế. Không cộng quyền lợi tử vong với hạn mức chi phí y tế theo năm để ra một “tổng bảo hiểm” không có ý nghĩa.

Một đề nghị chỉ nói dự kiến thay hợp đồng cũ chưa đủ để bỏ hợp đồng cũ khỏi tổng mức. Phải có quy tắc về điều kiện thay thế và bằng chứng trạng thái; nếu không, tổng mức có thể bị giảm giả tạo trong lúc cả hai vẫn có khả năng cùng tồn tại.

### 7.2 Tách tổng mức thẩm định khỏi hạn mức chi trả

| Đại lượng | Dùng để làm gì? | Không phải là |
| --- | --- | --- |
| Tổng mức đề nghị | Hỗ trợ quyết định chấp thuận rủi ro/tổng mức trước phát hành | Số tiền chắc chắn được chi trả |
| Số tiền bảo hiểm của hợp đồng | Một phần điều kiện đã giao kết cho quyền lợi cụ thể | Hạn mức còn lại của tất cả quyền lợi |
| Hạn mức dùng chung | Kiểm soát nhiều quyền lợi/hồ sơ cùng sử dụng một quỹ theo sản phẩm | Mặc nhiên tổng số tiền của mọi hợp đồng cùng người |
| Số tiền đã giữ/đã trả | Theo dõi nghĩa vụ hoặc sử dụng hạn mức ở khâu giải quyết quyền lợi | Một đề nghị tham gia mới hoặc một khoản phí |

Không chuyển kết quả “đã đóng hồ sơ trùng” thành “không được chi trả” nếu đã có hợp đồng phát hành. Mỗi quyết định ở khâu sau cần căn cứ hợp đồng và tình trạng pháp lý thực tế, không dựa duy nhất vào một cờ phát hiện ở khâu đầu.

## 8. Ví dụ hoàn chỉnh: một người, hai ý định và bốn lần tiếp nhận

### 8.1 Bối cảnh và quy tắc giả lập

Doanh nghiệp giả lập Bình Minh tiếp nhận hồ sơ qua ứng dụng và kênh tư vấn. Ngày làm việc minh họa là 15/01/2027. Tất cả số tiền trong ví dụ tính bằng **tỷ đồng**, đều thuộc quyền lợi tử vong cơ bản được `AGG-LIFE/01` chọn, cùng một kỳ cần thẩm định.

Quy tắc học tập:

- Chỉ cộng một phiên bản hiện hành của mỗi ý định đang mở.
- Hợp đồng hiện hữu được đưa vào tổng theo ảnh chụp đã chốt cho lần kiểm tra.
- Tổng lớn hơn 2,0 tỷ phải chuyển thẩm định tăng cường; đúng 2,0 tỷ không kích hoạt quy tắc này.
- Quy tắc không tự chấp thuận, không từ chối và không đặt trần chi trả hợp đồng.
- Một sửa đổi chỉ thay phiên bản dùng để tính sau khi đã đủ xác nhận cần thiết trong quy trình.

Người được bảo hiểm là An, mã đã xác minh `P-AN`. Bên mua của ý định `I-101` là An; bên mua của `I-103` là người vợ, đã có xác nhận cần thiết cho bộ hồ sơ giả lập. Người thụ hưởng được quản lý riêng theo từng đề nghị. Tên và mã này không đại diện người thật.

### 8.2 Dữ kiện đã nhận

| Mã tiếp nhận/hợp đồng | Vai trò và đối tượng | Ý định/quan hệ | Mức | Trạng thái và bằng chứng |
| --- | --- | --- | --- | --- |
| `POL-900` | Người được bảo hiểm `P-AN` | Hợp đồng hiện hữu riêng | 0,5 | Có hiệu lực trong ảnh chụp đã chọn |
| `APP-101/v1` | Người được bảo hiểm `P-AN` | `I-101` | 1,2 | Đã nộp qua ứng dụng, khóa `REQ-101` |
| `RCPT-102` | Nội dung nghiệp vụ giống `APP-101/v1` | Gửi lại `REQ-101` | 1,2 | Ứng dụng thử lại do không nhận được phản hồi; không phải đề nghị mới |
| `APP-103/v1` | Người được bảo hiểm `P-AN` | `I-103`, đề nghị mua thêm | 0,8 | Khóa khác; bản xác nhận nhu cầu riêng và chứng từ tương ứng đã kiểm tra |
| `APP-101/v2`, nhận qua `RCPT-104` | Người được bảo hiểm `P-AN` | Sửa `I-101`, thay v1 | 1,0 | Đã xác nhận sửa mức; v1 được giữ để truy vết nhưng không còn là phiên bản tính hiện hành |
| `APP-205/v1` | Người được bảo hiểm `P-BINH`, con của An | `I-205` riêng | 0,3 | Cùng điện thoại gia đình; bằng chứng xác nhận là người khác |

`RCPT-102` và `RCPT-104` là mã lần nhận, không phải mặc nhiên mã một ý định mới. Phải giữ loại mã rõ ràng trên giao diện và báo cáo.

### 8.3 Phân loại từng quan hệ

1. `RCPT-102` là thử lại của cùng thao tác `REQ-101`: trả biên nhận liên kết `APP-101/v1`, không mở tác vụ thẩm định mới và không thu phí lần hai chỉ vì nhận lại lệnh.
2. `APP-103/v1` có cùng người được bảo hiểm nhưng nhu cầu độc lập đã được xác nhận: giữ hồ sơ riêng và đưa vào tổng mức theo quy tắc giả lập.
3. `APP-101/v2` là sửa cùng `I-101`: chuyển phiên bản tính từ v1 sang v2 sau khi đủ điều kiện; không đồng thời cộng 1,2 và 1,0.
4. `APP-205/v1` là hồ sơ của người con: đóng ứng viên trùng người do điện thoại chung bằng lý do không cùng người được bảo hiểm, không đưa vào tổng của `P-AN`.

Nếu ở bước 2 chưa có bằng chứng nhu cầu riêng, kết quả phải là chờ làm rõ ý định. Không được tự chọn hồ sơ có phí cao hơn để tiếp tục hoặc tự đóng hồ sơ đến sau.

### 8.4 Đối chiếu số liệu

Trước khi v2 có đủ xác nhận, tập tính của `P-AN` là:

```text
POL-900            0,5
I-101, APP-101/v1   1,2
I-103, APP-103/v1   0,8
Tổng               2,5 tỷ đồng
```

Sau khi v2 chính thức thay v1 trong tập đề nghị:

```text
POL-900            0,5
I-101, APP-101/v2   1,0
I-103, APP-103/v1   0,8
Tổng               2,3 tỷ đồng
```

Cả hai tổng đều lớn hơn 2,0 tỷ nên vẫn chuyển thẩm định tăng cường. Kết quả thay đổi từ 2,5 xuống 2,3 phải đi kèm nguyên nhân thay phiên bản, không thể ghi “giảm vì xóa hồ sơ trùng”.

Phép cộng sai tất cả dòng trong bảng sẽ cho `0,5 + 1,2 + 1,2 + 0,8 + 1,0 + 0,3 = 5,0` tỷ. Sai vì cộng thử lại, cộng hai phiên bản cùng ý định và cộng cả người con.

### 8.5 Ba quyết định thiết kế và đánh đổi

**Quyết định 1: giữ bản nhận, không giữ thêm một ý định cho mỗi bản nhận.** Điều này cho phép kiểm tra sự cố kênh gửi mà không làm phình tổng mức. Đổi lại, giao diện phải giải thích được quan hệ giữa mã tiếp nhận và hồ sơ; không thể chỉ hiển thị một danh sách các số tiền không có loại dòng.

**Quyết định 2: xác nhận riêng “cùng người” và “cùng ý định”.** Cách này tránh đóng nhầm nhu cầu mua thêm của `APP-103`. Đổi lại, có thể cần một bước bổ sung ngắn khi hai kênh cung cấp thông tin mâu thuẫn; phải chỉ rõ ai được xác minh và thời hạn xử lý nội bộ, không để cảnh báo chờ vô thời hạn.

**Quyết định 3: khóa tập phiên bản dùng cho quyết định thẩm định.** Quyết định dựa trên 2,3 tỷ phải liên kết `APP-101/v2`, `APP-103/v1`, ảnh chụp `POL-900` và `AGG-LIFE/01`. Nếu v3 xuất hiện trước phát hành, hệ thống phải đánh giá tác động và kiểm tra lại theo quy tắc, không dùng quyết định cũ một cách mù quáng.

### 8.6 Bản bàn giao đã hoàn chỉnh

Để minh họa đầu ra có thể nghiệm thu, đặt mã quyết định `DEC-DUP-009/01`, ảnh chụp `SNAP-DUP-009/01` và vai trò người chốt `NV-PG-01` trong ngày 15/01/2027. Đây là nhãn giả lập của kịch bản, không phải mã chứng cứ hoặc xác nhận có thật ngoài ví dụ. Quyết định chỉ chốt quan hệ và kết quả tổng hợp; không ghi nhận đã có quyết định nhận bảo hiểm.

| Thành phần `HANDOFF-DUP-009/01` | Giá trị đã xác định trong ví dụ |
| --- | --- |
| Quyết định và người chốt | `DEC-DUP-009/01`; `NV-PG-01` thuộc nhóm phân giải được phân quyền; ngày 15/01/2027 |
| Chủ thể và vai trò tổng hợp | `P-AN`, người được bảo hiểm |
| Kết luận `RCPT-102` | Gửi lại `REQ-101`; liên kết biên nhận, không tạo ý định mới |
| Kết luận `APP-103/v1` | Cùng người, khác ý định `I-103`; hồ sơ tiếp tục riêng |
| Kết luận `RCPT-104` | Tiếp nhận phiên bản `APP-101/v2` của `I-101`; v1 chỉ còn truy vết |
| Kết luận `APP-205/v1` | Khác người được bảo hiểm; điện thoại gia đình không đủ căn cứ gộp |
| Tập tính cuối | `POL-900`, `APP-101/v2`, `APP-103/v1` |
| Tổng và quy tắc | 2,3 tỷ; `AGG-LIFE/01`; lớn hơn 2,0 tỷ |
| Ảnh chụp và phạm vi nguồn | `SNAP-DUP-009/01`: tập hồ sơ nội bộ đã nhận trong bảng 8.2 và `POL-900` theo trạng thái nêu ở đó; không tuyên bố đã kiểm tra dữ liệu doanh nghiệp khác |
| Kết quả bàn giao | Chuyển thẩm định tăng cường; chưa phải chấp thuận hay từ chối |
| Người nhận | Nhóm thẩm định được phân quyền xem hồ sơ liên quan |
| Chứng cứ và nguồn | Mã xác minh `P-AN`, xác nhận ý định `I-103`, xác nhận v2, ảnh chụp hợp đồng; tham chiếu tài liệu gốc theo quyền |
| Tác vụ cần đối soát | Kiểm tra không có tác vụ/thu phí lặp do `RCPT-102`; chênh lệch nếu có chuyển quy trình riêng |
| Điều kiện kiểm tra lại | Đổi người, đổi mức/quyền lợi/kỳ, đổi trạng thái hợp đồng trong tập hoặc thêm đề nghị liên quan |

Phần đã kết luận là quan hệ các lần nhận và tổng mức 2,3 tỷ trên ảnh chụp này. Phần còn chờ là quyết định thẩm định tăng cường và kết quả đối soát tác vụ/phí; bản bàn giao không được trình bày các việc còn chờ như đã hoàn tất. Nếu nhóm nhận phát hiện thiếu xác nhận nhu cầu hoặc xác nhận v2, họ trả lại đúng điểm thiếu, mở lại bước phụ thuộc và giữ nguyên lịch sử `DEC-DUP-009/01` thay vì sửa kín kết luận cũ.

Nhánh ngoại lệ thứ nhất: nếu chứng cứ `APP-103` chỉ là bản sao bị nhập lại, phải sửa quan hệ theo quyết định mới, tính lại tập và rà soát phí; không giả sử đó là dữ kiện của ví dụ chính.

Nhánh ngoại lệ thứ hai: nếu `POL-900` không truy cập được tại lúc chốt, không được dùng tổng 1,8 tỷ như đã kiểm tra đủ. Bản bàn giao phải nêu nguồn thiếu và bước chờ hoặc ngoại lệ theo thẩm quyền.

### 8.7 Tiêu chí chấp nhận mẫu

| Mã | Given — dữ kiện | When — thao tác | Then — kết quả cần quan sát |
| --- | --- | --- | --- |
| AC01 | `REQ-101` đã được nhận với nội dung v1 | Cùng khóa, cùng nội dung được gửi lại | Trả kết quả tiếp nhận trước; không thêm ý định, tác vụ hay khoản thu mới do lần lặp |
| AC02 | `REQ-101` đã gắn nội dung v1 | Cùng khóa được gửi với mức 1,0 thay 1,2 | Báo xung đột; không ghi đè v1; hướng sang luồng sửa có phiên bản |
| AC03 | `I-101` và `I-103` cùng `P-AN`, nhu cầu độc lập đã xác nhận | Chốt phân loại | Giữ hai ý định và tính đúng mỗi ý định một lần |
| AC04 | v2 đã đủ xác nhận để thay v1 | Tính lại tổng | Lấy 1,0 của v2, giữ v1 trong lịch sử, tổng của `P-AN` là 2,3 tỷ |
| AC05 | `APP-205` chỉ chung điện thoại, khác người đã xác minh | Phân giải ứng viên | Không gộp với `P-AN`; tổng của `P-AN` không cộng 0,3 |
| AC06 | Quyết định đang tham chiếu v2 | Hồ sơ thay đổi mức trước phát hành | Đánh dấu cần đánh giá lại theo quy tắc; không tự tiếp tục bằng quyết định cũ |
| AC07 | Nguồn hợp đồng hiện hữu không sẵn sàng | Chạy kiểm tra | Kết quả chỉ rõ chưa đủ phạm vi; không trả “không có hợp đồng khác” |
| AC08 | Người nộp chỉ có quyền xem hồ sơ của mình | Cảnh báo có ứng viên ở kênh khác | Không lộ hồ sơ, mức bảo hiểm hoặc dữ liệu sức khỏe của hồ sơ khác; chuyển đúng người phân giải |

## 9. Đối tượng tài sản: kiểm tra chồng lấn mà không gộp sai

Ví dụ độc lập: doanh nghiệp giả lập Đại Phúc nộp hai hồ sơ bảo hiểm máy ép. `T-A` ghi máy `PRESS-77` của hãng M tại nhà xưởng X; `T-B` ghi `PRESS-77` nhưng thiếu hãng và địa điểm. Số sê-ri giống nhau chỉ tạo ứng viên. Cần xác minh `T-B` là cùng máy, một máy khác có mã tương tự hay lỗi nhập.

Sau xác minh cùng máy, vẫn còn những câu hỏi trước khi đánh giá chồng lấn:

- Hai bên mua có quyền lợi nào đối với máy: chủ sở hữu, bên thuê hay một quan hệ khác đã được thẩm định chấp nhận?
- Một hồ sơ có phải bổ sung thông tin cho hồ sơ kia, hay cả hai là đề nghị độc lập?
- Quyền lợi và rủi ro yêu cầu có giống nhau không?
- Kỳ đề nghị có giao nhau không; ngày kết thúc của một kỳ và ngày bắt đầu kỳ mới được biểu diễn thế nào?
- Có hợp đồng đã phát hành liên quan không, và số tiền/giá trị được dùng theo mục đích nào?

Trong hồ sơ học tập, có thể đặt quy ước kỹ thuật khoảng thời gian `[bắt đầu, kết thúc)` để tính giao nhau, nhưng chỉ khi nó đã được thống nhất là cách biểu diễn đúng điều kiện sản phẩm. Không tự sửa cách hiểu thời hạn đã giao kết chỉ để thuận tiện lập trình.

Nếu `T-B` thực chất là sửa sai giá trị của `T-A`, cần liên kết thay thế đúng phiên bản. Nếu là đề nghị độc lập, giữ hai yêu cầu để thẩm định phân tích. Khi có hai hợp đồng, bộ phận có thẩm quyền mới đối chiếu đầy đủ quy định và điều khoản để xác định trách nhiệm; bài học không đặt một công thức chi trả chung cho mọi trường hợp chồng lấn.

## 10. Xử lý đồng thời, bổ sung hồ sơ và phát hiện muộn

### 10.1 Hai hồ sơ cùng lúc không được “đều sạch” vì cùng quét quá sớm

Một lỗi phổ biến: A và B cùng kiểm tra trước khi bên kia xuất hiện trong tập tìm; cả hai nhận kết quả không có ứng viên. Yêu cầu nghiệp vụ nên là:

- Khi nhận chính thức, lần nộp phải có định danh bền vững và xuất hiện trong tập đối chiếu phù hợp.
- Quyết định tổng hợp hoặc phát hành phải kiểm tra trên tập đủ mới theo tiêu chí đã thống nhất.
- Nếu tập thay đổi sau lần quét, kết quả bị đánh dấu hết giá trị hoặc cần đánh giá tác động.
- Cơ chế kỹ thuật cụ thể do đội giải pháp thiết kế; tiêu chí nghiệm thu phải chứng minh không bỏ lọt quan hệ chỉ vì hai tác vụ chạy đồng thời.

Chống gửi lặp theo một khóa không giải quyết trọn vẹn hai nhu cầu được gửi từ hai kênh bằng hai khóa khác nhau. Ngược lại, khóa đối chiếu “một người + một sản phẩm” quá chặt có thể cấm nhầm nhu cầu mua thêm.

### 10.2 Bổ sung tài liệu không tự sinh nhu cầu mới

Một yêu cầu bổ sung nên gắn với `applicationId`, phiên bản/nhóm dữ kiện và mã yêu cầu bổ sung. Khi cùng tài liệu được tải lại:

- Giữ dấu vết lần nhận và đối chiếu bản tài liệu.
- Không tạo thêm một ý định chỉ vì tài liệu đến qua kênh khác.
- Nếu nội dung sửa một câu trả lời quan trọng, đi theo luồng thay đổi đã xác nhận; không coi đó là bản sao vô hại.
- Nếu tài liệu cho thấy người/đối tượng khác, phải mở lại kiểm tra liên quan.
- Băm nội dung có thể hỗ trợ nhận diện cùng tệp, nhưng hai tệp khác nhau có thể cùng một chứng từ; cùng tệp cũng không tự chứng minh đúng người nộp.

Phải lưu được quan hệ tài liệu “bổ sung cho điều gì”. Một tài liệu dùng cho nhiều hồ sơ có thể là hợp lệ; quyền tái sử dụng và phạm vi chấp thuận cần được kiểm tra riêng.

### 10.3 Phát hiện sau khi hợp đồng đã phát hành

Lúc này không còn là thao tác đóng một bản nháp. Bản ghi sự cố cần nêu các hợp đồng, phiên bản, tình trạng phí, quyết định đã dùng và quyền lợi có thể bị ảnh hưởng, rồi chuyển quy trình quản lý hợp đồng/pháp chế/thẩm định phù hợp.

Không xóa hợp đồng, chuyển phí hoặc đổi ngày hiệu lực như một tác dụng phụ của chức năng phát hiện trùng. Nếu có điều chỉnh được phê duyệt, giữ lịch sử và ngày hiệu lực của điều chỉnh để khâu giải quyết quyền lợi hiểu đúng bảo vệ tại từng thời điểm.

## 11. Nối sang giải quyết quyền lợi mà không dùng nhầm phiên bản

Ở khâu quyền lợi, cùng người hoặc cùng tài sản vẫn không có nghĩa mọi yêu cầu là một hồ sơ trùng. Một sự kiện có thể phát sinh nhiều quyền lợi riêng, hoặc nhiều bản bổ sung cho cùng yêu cầu.

Bộ phận giải quyết cần truy được:

1. Hợp đồng và phiên bản điều khoản có hiệu lực tại ngày xảy ra sự kiện, gồm điều chỉnh thực sự có hiệu lực vào mốc đó.
2. Quyền lợi, phạm vi, mức khấu trừ, giới hạn theo sự kiện/năm hoặc cơ chế dùng chung của chính sản phẩm.
3. Yêu cầu nào là gửi lại, bổ sung, điều chỉnh hoặc một yêu cầu khác; quan hệ này khác quan hệ ý định tham gia.
4. Các khoản đã trả, đang giữ và được hoàn hạn mức sau quyết định đảo, không cộng giữ và chi trả như hai lần sử dụng.
5. Bằng chứng về các bảo vệ liên quan trong phạm vi doanh nghiệp được phép biết và sử dụng.

Ví dụ độc lập, chỉ minh họa sổ hạn mức: quyền lợi R theo phiên bản có hiệu lực tại ngày sự kiện dùng chung hạn mức năm 100 triệu. Đã trả cho các yêu cầu khác 30 triệu; yêu cầu C đang giữ 20 triệu. Trong quy tắc giả lập trừ cả đã trả và đang giữ, khả dụng cho yêu cầu mới là `100 − 30 − 20 = 50` triệu.

Nếu C được gửi bổ sung thành C2 cho cùng yêu cầu, C2 không được giữ thêm 20 triệu. Khi 20 triệu của C được duyệt trả, phải chuyển từ giữ sang đã trả trong cùng nghiệp vụ; tổng sử dụng vẫn là 50 triệu, khả dụng vẫn 50 triệu nếu không có thay đổi khác. Nếu C bị hủy giữ, việc giải phóng phải có quyết định và chỉ thực hiện một lần.

Các con số trên không quyết định số tiền phải chi trả: vẫn còn điều kiện phạm vi, tổn thất đủ điều kiện, mức khấu trừ và giới hạn liên quan. Đặc biệt, không lấy phiên bản hợp đồng hiện tại thay cho phiên bản tại ngày sự kiện, cũng không đem ngưỡng thẩm định 2,0 tỷ ở ví dụ trước làm hạn mức năm của R.

## 12. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả nghiệp vụ | Cách sửa trong đặc tả |
| --- | --- | --- |
| Chỉ có một cờ `duplicate` | Không biết trùng người, lần gửi hay ý định | Tách loại quan hệ và hành động được phép |
| Dùng số điện thoại làm khóa người duy nhất | Gộp cả gia đình, lộ dữ liệu hoặc từ chối nhầm | Dùng bằng chứng định danh đúng vai trò; điện thoại chỉ là dấu hiệu phụ |
| Trùng người là đóng hồ sơ đến sau | Mất nhu cầu mua thêm hợp lệ | Xác minh ý định và chuyển thẩm định tổng mức nếu cần |
| Cộng mọi phiên bản và biên nhận | Tổng mức tăng giả, xử lý phí lặp | Cộng theo đơn vị ý định/phiên bản được quy tắc chọn |
| Tự bỏ hợp đồng cũ khi có ý định thay thế | Tổng rủi ro bị thấp giả tạo | Chỉ loại theo điều kiện thay thế và trạng thái đã được xác nhận |
| Nguồn lỗi vẫn ghi không tìm thấy | Phát hành trên phạm vi kiểm tra thiếu mà không ai biết | Phân biệt kiểm tra đủ, một phần và thất bại |
| Tìm đúng nhưng lộ hồ sơ kênh khác | Người nộp biết mức bảo vệ hoặc dữ liệu riêng của người khác | Tách thông báo bên ngoài và màn hình phân giải có quyền |
| Gộp chủ thể bằng cách xóa bản ghi cũ | Mất nguồn khai báo và không đảo được khi ghép sai | Liên kết có lịch sử, quyết định đảo và rà soát tác động |
| Quét một lần rồi dùng mãi | Sửa mức/kỳ/người nhưng giữ kết luận cũ | Khai báo sự kiện làm hết giá trị kiểm tra, chốt ảnh chụp quyết định |
| Trừ hạn mức cho mỗi bản bổ sung | Giảm khả dụng sai, từ chối quyền lợi không đúng | Một yêu cầu nghiệp vụ quản lý một nghĩa vụ giữ phù hợp; bổ sung không giữ lặp |
| Nhận diện gửi lại nhưng vẫn tạo thu phí | Chống trùng hồ sơ mà chưa chống tác dụng phụ | Nghiệm thu cả biên nhận, tác vụ, thu phí và thông báo |
| Coi cảnh báo là bằng chứng gian lận | Quyết định bất lợi thiếu căn cứ | Giữ ngôn ngữ trung tính và quy trình xác minh có thẩm quyền |

## 13. Bài thực hành

Các bài dưới đây độc lập; không cộng số liệu giữa các bài hoặc với ví dụ xuyên suốt.

### Bài 1 — Cùng người hay cùng số liên hệ?

Hai hồ sơ cùng số điện thoại của người mẹ. Hồ sơ A: người được bảo hiểm là bé Mai, mã đã xác minh `P-MAI`; hồ sơ B: người được bảo hiểm là bé Lan, mã đã xác minh `P-LAN`. Cùng bên mua là mẹ, hai bộ bằng chứng xác nhận hai người khác nhau. Hệ thống hiện đề xuất gộp B vào A.

**Yêu cầu:** kết luận về trùng người được bảo hiểm; nêu dữ liệu còn giữ riêng và cách đóng cảnh báo để lần sau vẫn truy được lý do.

### Bài 2 — Tính đúng tổng mức và chỉ ra lỗi cộng

Một quy tắc học tập cộng quyền lợi cơ bản của cùng người trong cùng kỳ, lấy một phiên bản hiện hành cho mỗi ý định. Có hợp đồng hiện hữu 400 triệu; ý định X bản v1 là 700 triệu, v2 đã xác nhận thay v1 là 900 triệu; có một biên nhận gửi lại nguyên v2; ý định Y độc lập là 500 triệu. Tất cả đều thuộc tập được quy tắc chọn. Ngưỡng chuyển thẩm định tăng cường là lớn hơn 1.500 triệu.

**Yêu cầu:** lập tập tính, tính tổng, quyết định có kích hoạt chuyển thẩm định không và giải thích vì sao không thể trả lời rằng khách hàng chắc chắn sẽ nhận đúng tổng đó khi có sự kiện.

### Bài 3 — Cùng tài sản nhưng chưa rõ ý định

Hồ sơ M và N cùng số khung xe đã xác minh, cùng kỳ đề nghị và cùng loại quyền lợi. M đang thẩm định; N đến từ kênh khác, khác khóa gửi, chưa có xác nhận là mua thêm hay nhập lại. Khách hàng đã nộp một khoản tiền ở mỗi kênh, nhưng chưa có hợp đồng phát hành.

**Yêu cầu:** chọn trạng thái phân giải, liệt kê ba việc phải làm rõ trước khi quyết định hồ sơ tiếp tục; nêu hai thao tác không được tự thực hiện chỉ vì trùng số khung.

### Bài 4 — Bổ sung một yêu cầu đang dùng hạn mức chung

Sản phẩm giả lập R có hạn mức năm chung 80 triệu. Tại ngày sự kiện, phiên bản hợp đồng V1 áp dụng; V2 tăng lên 120 triệu chỉ có hiệu lực sau ngày đó. Đã trả các yêu cầu khác 25 triệu; yêu cầu C đang giữ 15 triệu theo V1. Bản bổ sung C2 được xác nhận là cùng C, không phải yêu cầu mới. Quy tắc của bài trừ cả đã trả và đang giữ khi xác định khả dụng cho yêu cầu khác.

**Yêu cầu:** xác định hạn mức và khả dụng ban đầu; nêu tác động của C2; nếu C chuyển đúng 15 triệu từ giữ sang chi trả thì khả dụng là bao nhiêu? Tách kết quả sổ hạn mức khỏi kết luận số tiền của một yêu cầu mới được trả.

### Bài 5 — Thiết kế xử lý hai kênh gửi đồng thời

Hai hồ sơ `A/v1` và `B/v1` có cùng người được bảo hiểm đã xác minh, cùng sản phẩm/quyền lợi/kỳ và khác khóa gửi `KA`, `KB`. Chưa có chứng cứ xác nhận một hay hai ý định. Hai tác vụ quét ban đầu `SA` và `SB` chạy đồng thời, đều chưa thấy hồ sơ kia. Sau khi nhận chính thức, cả hai xuất hiện trong tập nguồn nội bộ `S1`; hai phiên bản hồ sơ vẫn giữ nguyên. Không có quyền tự liên hệ bên ngoài hoặc tự hủy hồ sơ; nhóm phân giải nội bộ được phép xem cả hai theo nhiệm vụ. Kênh A chỉ được xem hồ sơ A, kênh B chỉ được xem hồ sơ B.

**Yêu cầu:** thiết kế một bảng quyết định tối thiểu bốn dòng bao phủ: chưa đủ chứng cứ; xác nhận cùng ý định; xác nhận độc lập; nguồn cần thiết không sẵn sàng. Dòng đầu là tình trạng hiện tại; ba dòng sau là biến thể chỉ được áp dụng khi có thêm dữ kiện tương ứng, không phải kết luận đã có. Bổ sung ba tiêu chí Given–When–Then chứng minh không phát hành dựa vào kết quả quét cũ, không tiết lộ dữ liệu sang kênh không có quyền và không tạo thu phí lặp cho cùng thao tác thử lại. Viết bản bàn giao hiện tại với giá trị cụ thể đã biết, đánh dấu rõ điểm chưa biết và điều kiện kiểm tra lại; không tự chọn hồ sơ tiếp tục.

## 14. Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Bài 1 — Phân biệt vai trò trước khi gộp</summary>

Không cùng người được bảo hiểm theo bằng chứng đã cho. Cùng bên mua và số điện thoại không đảo được kết luận hai mã người đã xác minh khác nhau. Giữ hai hồ sơ, hai quan hệ người được bảo hiểm, khai báo và quyết định thẩm định riêng; có thể cùng liên kết bên mua theo đúng vai trò.

Đóng cảnh báo bằng kết luận không cùng người được bảo hiểm, tham chiếu bằng chứng, người xử lý và phiên bản hồ sơ. Không xóa dấu vết cảnh báo và không thêm một lệnh bỏ qua vô thời hạn cho mọi hồ sơ chung điện thoại: dữ kiện mới có thể khác.

</details>

<details>
<summary>Bài 2 — Một phiên bản cho mỗi ý định</summary>

Tập tính là hợp đồng hiện hữu 400, X/v2 là 900, Y là 500 triệu. X/v1 và biên nhận gửi lại không được cộng thêm. Tổng `400 + 900 + 500 = 1.800` triệu, lớn hơn 1.500 triệu nên kích hoạt chuyển thẩm định tăng cường theo quy tắc bài.

Đây là tổng mức được chọn cho mục đích thẩm định, chưa phải chấp thuận. Chi trả phụ thuộc các hợp đồng thực sự giao kết, quyền lợi, ngày hiệu lực, sự kiện và điều kiện tương ứng; không thể dùng phép cộng này để hứa một số tiền chi trả.

</details>

<details>
<summary>Bài 3 — Giữ cảnh báo ở đúng bước</summary>

Trạng thái phù hợp là chờ xác minh ý định/chồng lấn, không phải gửi lại kỹ thuật vì khóa khác và chưa có bằng chứng cùng thao tác. Cần làm rõ: (1) N là nhập lại, sửa hay đề nghị độc lập; (2) dữ liệu, khai báo và xác nhận ở hai hồ sơ có khác nhau không, hồ sơ nào được khách hàng xác nhận tiếp tục theo quy trình; (3) hai khoản tiền đang được ghi nhận vào nghĩa vụ nào và ai có quyền đối soát xử lý.

Không tự xóa N hoặc tự chọn hồ sơ có phí cao hơn. Không tự hoàn, chuyển hay giữ tiền như một quyết định cuối cùng chỉ từ cảnh báo. Việc đối soát có thể được mở và bàn giao nội bộ theo phạm vi được phê duyệt; phát hành phải đáp ứng điều kiện phân giải tương ứng.

</details>

<details>
<summary>Bài 4 — Đúng phiên bản và không giữ lặp</summary>

Dùng V1: hạn mức 80 triệu. Ban đầu khả dụng cho yêu cầu khác là `80 − 25 − 15 = 40` triệu. V2 chưa có hiệu lực tại ngày sự kiện nên không dùng 120 triệu trong phép tính này.

C2 bổ sung cho C không làm phát sinh giữ 15 triệu thứ hai. Khi C chuyển đúng 15 triệu từ giữ sang trả, tổng đã trả trở thành 40, đang giữ của C còn 0; khả dụng vẫn `80 − 40 − 0 = 40` triệu. Cập nhật phải không có khoảng hở tạo khả dụng ảo hoặc khoảng cộng kép tồn tại như trạng thái cuối.

40 triệu là khả dụng theo sổ của bài, không phải số tiền được duyệt cho yêu cầu mới. Cần xét phạm vi, chi phí/tổn thất đủ điều kiện, mức khấu trừ và các giới hạn khác của V1 trước khi quyết định.

</details>

<details>
<summary>Bài 5 — Bảng quyết định và nghiệm thu</summary>

| Dữ kiện sau kiểm tra lại | Kết quả quan hệ | Đầu ra và tác động |
| --- | --- | --- |
| Chưa biết một hay hai ý định | Chờ phân giải | Giữ bước phát hành phụ thuộc kết luận; người phân giải xem bằng chứng theo quyền |
| Có bằng chứng cùng ý định | Hai bản của cùng đề nghị | Ghi hồ sơ tiếp tục và liên kết bản còn lại; đối soát tác vụ/phí theo quy trình, không mất lịch sử |
| Có bằng chứng hai nhu cầu độc lập | Cùng người, hai ý định | Giữ hai hồ sơ, tính tổng mức theo quy tắc và chuyển thẩm định phù hợp |
| Nguồn cần thiết không sẵn sàng | Kiểm tra chưa đầy đủ | Ghi nguồn thiếu, thử lại hoặc chuyển ngoại lệ đúng thẩm quyền; không ghi “không trùng” |

Ba tiêu chí có thể viết:

1. **Given** A và B đã được nhận nhưng hai kết quả quét đều có trước lúc tập nguồn chứa cả hai; **When** yêu cầu tiếp tục phát hành; **Then** hệ thống buộc kiểm tra/đánh giá lại tập liên quan và xử lý kết quả, không dùng hai dấu “sạch” cũ để bỏ qua quan hệ.
2. **Given** kênh A không được xem hồ sơ B; **When** ứng viên B xuất hiện; **Then** thông báo cho kênh A chỉ nêu đang xác minh theo nội dung được phép, không trả tài liệu, số tiền hoặc dữ liệu riêng của B; nhóm được phân quyền nhận nhiệm vụ phân giải.
3. **Given** một lệnh nộp đã được nhận và đã có kết quả/ghi nhận nghĩa vụ tương ứng; **When** cùng khóa cùng nội dung được gửi lại; **Then** trả lại kết quả liên kết, không tạo thêm ý định, tác vụ thu hoặc khoản thu do lần thử lại.

Bản bàn giao phải có hai hồ sơ/phiên bản, đúng vai trò người được bảo hiểm, tập nguồn và mốc quét, loại quan hệ, bằng chứng, người quyết định, hồ sơ tiếp tục nếu có, tác động tổng mức/phí và bước còn chờ. Chạy lại khi người, ý định, mức/quyền lợi/kỳ, trạng thái nguồn hoặc dữ kiện được quyết định tham chiếu thay đổi theo quy tắc. Không được giả định đã có chấp thuận liên hệ khách hàng chỉ vì cần làm rõ.

Một bản bàn giao hiện tại đủ trung thực có thể ghi:

| Trường | Giá trị theo đề |
| --- | --- |
| Phạm vi | `A/v1`, `B/v1`; đối chiếu ở vai trò người được bảo hiểm đã xác minh |
| Nguồn và kiểm tra cũ | `S1` đã có cả A và B; `SA`, `SB` chạy trước khi mỗi bên nhìn thấy bên kia nên chưa đủ làm căn cứ phát hành |
| Quan hệ hiện tại | Cùng người; chưa xác định một hay hai ý định; không gắn kết luận gửi lại chỉ vì trùng người |
| Hồ sơ tiếp tục | Chưa chọn; cần kết luận có thẩm quyền dựa trên bằng chứng ý định |
| Người nhận | Nhóm phân giải nội bộ có quyền xem cả hai; cá nhân chốt chưa được đề cung cấp |
| Tác vụ tiếp theo | Kiểm tra lại trên `S1`, thu thập/đối chiếu bằng chứng theo quy trình nội bộ đã cho phép, rồi chuyển quyết định phù hợp |
| Tác động tổng mức và phí | Chưa đủ để tính hoặc kết luận xử lý phí vì đề không cho số tiền và chưa rõ ý định; thử lại cùng khóa/cùng nội dung không tạo tác dụng phụ lặp |
| Cổng còn giữ | Không phát hành dựa vào `SA`/`SB`; chờ kết quả kiểm tra lại và kết luận quan hệ hợp lệ |

Bảng này không tự tạo một lần quét mới hoặc bằng chứng mới: nó tách điều đã biết khỏi việc còn phải làm. Sau khi có kết quả trên `S1`, nếu tập hồ sơ hoặc dữ kiện liên quan tiếp tục thay đổi, phải kiểm tra/đánh giá tác động lại trước bước sử dụng kết quả.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao cùng người được bảo hiểm không đủ để kết luận hai hồ sơ là trùng ý định?
2. Một cha mua bảo hiểm cho hai con bằng cùng số điện thoại phải được đối sánh theo vai trò nào?
3. Khác biệt giữa cùng khóa cùng nội dung và cùng khóa khác nội dung là gì?
4. Vì sao kết quả kiểm tra phải lưu tập nguồn và phiên bản quy tắc?
5. Khi v2 thay v1, cần giữ điều gì dù chỉ cộng v2?
6. Vì sao không tự bỏ hợp đồng cũ khỏi tổng khi khách hàng mới nói muốn thay thế?
7. Kết luận “không có ứng viên” trong nguồn nội bộ có chứng minh khách hàng không có bảo hiểm nơi khác không?
8. Tại sao cảnh báo trùng hồ sơ tham gia không tự quyết định hạn mức còn lại khi có yêu cầu quyền lợi?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Danh tính và ý định là hai trục; cùng người vẫn có thể có nhu cầu mua thêm độc lập, cần bằng chứng về yêu cầu cụ thể.
2. Kiểm tra người được bảo hiểm là từng con, đồng thời giữ liên kết người cha ở vai trò bên mua; không lấy điện thoại hay bên mua làm định danh người được bảo hiểm.
3. Cùng nội dung có thể là thử lại của lệnh đã nhận; khác nội dung là xung đột cần luồng sửa/yêu cầu mới có kiểm soát, không được ghi đè lệnh cũ.
4. Để biết đã kiểm tra phạm vi nào, bằng quy tắc nào, có thiếu nguồn hay hết giá trị sau thay đổi không; kết quả không phải chân lý vĩnh viễn.
5. Giữ v1, nguồn khai báo, xác nhận sửa, quan hệ thay thế, thời điểm và quyết định nào từng dùng v1; không cộng cả hai như hai ý định.
6. Mong muốn thay thế chưa chứng minh hợp đồng cũ đã chấm dứt hoặc được phép loại theo quy tắc tổng hợp; có thể còn đồng thời phơi nhiễm.
7. Không. Chỉ kết luận trong phạm vi nguồn, trạng thái và mốc dữ liệu đã kiểm tra; dữ liệu bên ngoài có thể không được biết hoặc không được phép tra cứu.
8. Cần hợp đồng/phiên bản tại ngày sự kiện, quyền lợi, khấu trừ, giới hạn và sổ sử dụng chung; quan hệ tham gia chỉ là một phần truy vết, không thay các căn cứ đó.

</details>

## 16. Checklist trước khi bàn giao đặc tả

- [ ] Phân biệt chủ thể, vai trò, đối tượng, ý định và lần tiếp nhận.
- [ ] Không dùng điện thoại/tên/địa chỉ đơn lẻ làm kết luận cùng người.
- [ ] Khóa tài sản có phạm vi rõ theo loại và giữ dữ liệu gốc.
- [ ] Định nghĩa riêng gửi lại, bổ sung, sửa, thay thế, mua thêm và kỳ mới.
- [ ] Ghi rõ tập trạng thái/nguồn được tìm và giới hạn khả năng nhìn thấy dữ liệu.
- [ ] Phân biệt kiểm tra đủ, một phần và không thực hiện được.
- [ ] Cùng khóa khác nội dung không âm thầm ghi đè.
- [ ] Cảnh báo có loại quan hệ, bằng chứng, người quyết định và bước bị tác động.
- [ ] Có cách xử lý dữ liệu thiếu, mâu thuẫn và ghép nhầm, kể cả đảo liên kết.
- [ ] Tổng mức có mục đích, đơn vị, tập quyền lợi và quy tắc phiên bản rõ ràng.
- [ ] Không cộng gửi lại hoặc hai phiên bản cùng ý định như hai đề nghị độc lập.
- [ ] Không loại hợp đồng cũ chỉ từ dự kiến thay thế chưa hoàn tất.
- [ ] Quyết định liên kết ảnh chụp và có điều kiện chạy lại trước phát hành.
- [ ] Ca nghiệm thu bao phủ hai kênh nhận đồng thời và nguồn cập nhật chậm.
- [ ] Tác dụng phụ về tác vụ, phí và thông báo được chống xử lý lặp.
- [ ] Người nộp không thấy dữ liệu hồ sơ khác ngoài quyền của mình.
- [ ] Phát hiện sau phát hành được chuyển đúng quy trình, không xóa hợp đồng tự động.
- [ ] Khâu quyền lợi dùng đúng phiên bản tại ngày sự kiện và không giữ hạn mức lặp cho hồ sơ bổ sung.

## 17. Tài liệu tham khảo

1. [Văn phòng Quốc hội, Luật Kinh doanh bảo hiểm trong văn bản hợp nhất 31/VBHN-VPQH, ngày 13/03/2026](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf), đặc biệt Điều 49. Dùng để phân biệt khái niệm bảo hiểm trùng với việc hệ thống tiếp nhận nhiều hồ sơ; không thay việc đối chiếu pháp luật và hợp đồng cho vụ việc cụ thể.
2. [NIST SP 800-63A-4, Identity Proofing Overview](https://pages.nist.gov/800-63-4/sp800-63a/proofing/). Tham khảo ranh giới giữa phân giải danh tính, kiểm tra bằng chứng và xác minh người xuất trình; đây không phải quy định bắt buộc về thẩm định bảo hiểm tại Việt Nam.
3. [Prudential Việt Nam, Một người mua nhiều bảo hiểm nhân thọ được không và cần lưu ý gì?](https://www.prudential.com.vn/vi/blog-nhip-song-khoe/mot-nguoi-mua-nhieu-bao-hiem-nhan-tho-duoc-khong-va-can-luu-y-gi/), ngày 07/09/2024. Dùng làm ví dụ thực tiễn về nhiều hợp đồng nhân thọ; không khái quát điều kiện hoặc cơ chế chi trả của mọi sản phẩm.
