# Phát hành nhiều giấy chứng nhận dưới một hợp đồng gốc

> Nhiều giấy chứng nhận có thể xác nhận nhiều phần tham gia dưới cùng một hợp đồng, nhưng số lượng tệp hoặc số chứng nhận không tự làm tăng quyền lợi bảo hiểm. Phân tích đúng phải nối từng chứng nhận với đúng người hoặc đối tượng, lần tham gia, phiên bản điều kiện, thời gian bảo vệ và hạn mức thực sự được dùng chung.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt hợp đồng gốc, phần tham gia bảo hiểm, giấy chứng nhận và phiên bản tài liệu.
- Lập bảng dữ liệu đầu vào cho một đợt cấp nhiều chứng nhận mà không gộp nhầm bên mua, người được bảo hiểm và người thụ hưởng.
- Đặc tả quy tắc kế thừa điều kiện chung, điều kiện riêng và mốc hiệu lực có thể truy nguyên.
- Xử lý một phần danh sách đủ điều kiện, dòng trùng, bổ sung và kết quả phát hành chưa rõ.
- Phân biệt cấp mới, cấp lại tài liệu, thay đổi nội dung bảo vệ và chấm dứt phần tham gia.
- Thiết kế bàn giao, đối soát và phân quyền gửi chứng nhận đúng phạm vi.
- Viết tiêu chí nghiệm thu về phiên bản tại ngày sự kiện và hạn mức dùng chung giữa nhiều hồ sơ.

## 1. Phạm vi: một hợp đồng, nhiều phần tham gia và nhiều bằng chứng

Bài học tập trung vào nghiệp vụ phát hành chứng nhận dưới một hợp đồng gốc, dùng bảo hiểm nhóm người làm tình huống chính. Cùng kiểu quan hệ có thể xuất hiện khi bảo hiểm nhiều xe, địa điểm hoặc chuyến hàng, nhưng không được đem nguyên quy tắc của bảo hiểm nhóm người sang các sản phẩm đó.

Trong bài, **hợp đồng gốc** là cách gọi nghiệp vụ của hợp đồng mà các chứng nhận được liên kết vào; không phải một loại hợp đồng pháp lý mới. **Phần tham gia** là đơn vị quản lý nội bộ để xác định một người hoặc đối tượng tham gia chương trình nào, trong khoảng nào. Tên gọi này không làm phát sinh một hợp đồng độc lập.

Một hệ thống có thể in một chứng nhận cho từng người; hệ thống khác cấp một chứng nhận cùng danh sách, hoặc cấp chứng nhận theo quyền lợi. BA phải xác nhận đúng cách tổ chức tài liệu và quyền lợi của sản phẩm, không mặc định quan hệ một người–một tệp–một hạn mức.

### 1.1 Căn cứ và giới hạn sử dụng nguồn

Điều 17–18 của Luật Kinh doanh bảo hiểm quy định nội dung chủ yếu, hình thức và bằng chứng giao kết; Điều 42 có quy định riêng về bảo hiểm nhóm, trong đó người được bảo hiểm có quyền chỉ định người thụ hưởng cho trường hợp chết. Không suy từ một mẫu chứng nhận rằng doanh nghiệp mua bảo hiểm đương nhiên nhận mọi khoản chi trả. Xem [Văn bản hợp nhất 31/VBHN-VPQH, Điều 17–18 và 42](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).

Một ví dụ sản phẩm là quy tắc tai nạn học sinh–sinh viên Bảo Minh công bố ngày 11/10/2018: Điều 7 mô tả hợp đồng nhóm kèm danh sách và việc cấp chứng nhận cá nhân khi có yêu cầu. Đây là ví dụ lịch sử của sản phẩm cụ thể, không phải yêu cầu mọi bảo hiểm nhóm phải cấp theo cách đó. [Quy tắc Bảo Minh, Điều 7](https://tructuyen.baominh.vn/quy-tac-bao-hiem-tai-nan-hoc-sinh-sinh-vien.html).

Bộ điều khoản bảo hiểm nhóm tử vong, thương tật toàn bộ và vĩnh viễn của Prudential tách bộ hợp đồng, danh sách và ngày hiệu lực của từng người tại phần định nghĩa. Điều này gợi ý những điểm phải hỏi khi phân tích, không cung cấp quy tắc cho sản phẩm giả lập trong bài. [Điều khoản Prudential, mục 15.2 và 15.9–15.13](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/bao-hiem-nhom-doanh-nghiep/pru-gan-ket-bao-hiem-tu-vong-thuong-tat-toan-bo-va-vinh-vien-tnc.pdf).

Toàn bộ mã hồ sơ, người, thời gian, phí, giới hạn, ma trận quyền và cơ chế xử lý bên dưới **là giả lập để học phân tích nghiệp vụ**. Không dùng chúng để kết luận hiệu lực hoặc số tiền phải trả của một hợp đồng thực tế.

## 2. Tách các đối tượng trước khi đếm chứng nhận

| Đối tượng | Câu hỏi nghiệp vụ nó trả lời | Sai lầm cần tránh |
|---|---|---|
| Hợp đồng gốc | Các bên thỏa thuận chương trình bảo vệ nào? | Xem một dòng nhập là một hợp đồng mới |
| Phiên bản và sửa đổi hợp đồng | Điều kiện nào áp dụng cho khoảng thời gian nào? | Luôn đọc bản mới nhất cho mọi sự kiện |
| Danh sách đề nghị | Bên mua muốn đưa những ai hoặc đối tượng nào vào? | Xem mọi dòng đã được chấp thuận |
| Phần tham gia đã được chấp thuận | Ai có những quyền lợi nào, từ khi nào? | Đồng nhất với trạng thái tải tệp thành công |
| Giấy chứng nhận | Tài liệu nào xác nhận phần tham gia/phạm vi nào? | Mỗi số mới tạo một hạn mức mới |
| Bản tài liệu | Nội dung đã phát hành, định dạng, chữ ký và bản thay thế nào? | Cấp lại tệp đồng nghĩa mua thêm |
| Đợt xử lý | Tập dòng nào được kiểm tra, chốt, phát hành và đối soát? | Lỗi một dòng tự hủy tất cả phần đã có |
| Hồ sơ quyền lợi | Sự kiện nào yêu cầu sử dụng quyền lợi và hạn mức nào? | Dùng số chứng nhận làm khóa duy nhất chống trùng |

Một người có thể có hai phần tham gia hợp lệ do hai chương trình khác nhau. Ngược lại, một phần tham gia có ba bản chứng nhận do sửa thông tin hành chính vẫn có thể chỉ có một tập quyền lợi. Phải phân biệt bằng ý định nghiệp vụ và quan hệ nguồn, không chỉ bằng tên hoặc số tệp.

### 2.1 Các phép đếm cần có định nghĩa

Báo cáo nên tách ít nhất:

1. Số dòng bên mua gửi.
2. Số người hoặc đối tượng duy nhất đã đối chiếu.
3. Số phần tham gia đề nghị.
4. Số phần tham gia đã chấp thuận.
5. Số chứng nhận nghiệp vụ đã cấp.
6. Số bản tài liệu đã tạo, trong đó bao nhiêu bản thay thế.
7. Số tài liệu đã gửi và số có bằng chứng tiếp nhận.

Không cộng số PDF để báo cáo số người đang được bảo hiểm. Cũng không dùng số người duy nhất để che mất việc một người có nhiều chương trình hợp lệ.

## 3. Đúng vai trò và đúng phạm vi quyền

Ví dụ chương trình phúc lợi của công ty:

- **Bên mua bảo hiểm:** công ty ký kết và thực hiện trách nhiệm theo hợp đồng.
- **Người được bảo hiểm:** từng nhân viên hoặc người phụ thuộc được chấp thuận, tùy sản phẩm.
- **Người thụ hưởng:** chủ thể được xác định cho quyền lợi có cơ chế thụ hưởng; không lấy mặc định từ người tải danh sách.
- **Người nộp danh sách:** cán bộ nhân sự hoặc đại diện hợp lệ, không vì có tài khoản mà có mọi quyền sửa hợp đồng.
- **Người nhận chứng nhận:** có thể là người được bảo hiểm, đầu mối được ủy quyền hoặc cả hai, tùy phạm vi được phép.
- **Người nhận tiền:** phải xác định theo quyền lợi và căn cứ áp dụng, không tự lấy từ địa chỉ nhận tệp.

### 3.1 Ma trận quyền giả lập

| Hành động | Chủ thể được giao quyền trong ví dụ | Căn cứ cần kiểm tra |
|---|---|---|
| Gửi danh sách đề nghị | HR-AP được công ty ủy quyền | Phạm vi đại diện và hợp đồng liên quan |
| Duyệt người tham gia | UW-G theo sản phẩm/nhóm trách nhiệm | Quyền còn hiệu lực, quyết định và bộ dữ liệu đã xét |
| Chốt đợt phát hành | OPS-G | Danh sách đã duyệt, điều kiện và quyền chuyển |
| Cấp số, tạo chứng nhận chính thức | ISS-G | Lệnh có phạm vi, đúng phiên bản, chưa phát hành trùng |
| Nhận chứng nhận của bản thân | Tài khoản đã gắn đúng người | Danh tính, quan hệ phần tham gia, phạm vi tài liệu |
| Nhận bộ dữ liệu quản trị nhóm | HR-AP | Chỉ các trường cần thiết, không mặc định kèm chứng cứ nhạy cảm |
| Thay người thụ hưởng | Theo quy trình và quyền áp dụng | Không cho HR tự sửa chỉ vì HR quản lý danh sách |

BA phải hỏi riêng quyền **xem**, **đề nghị sửa**, **phê duyệt**, **phát hành**, **gửi** và **tiếp nhận**. Một người được phép tải chứng nhận không nhất thiết được đọc tài liệu thẩm định cá nhân hoặc quyết định chi trả của người khác.

## 4. Xác định phần chung, phần riêng và thứ tự áp dụng

Một chứng nhận hữu ích không chỉ có tên và số hợp đồng. Nó phải cho phép tìm được căn cứ của các thông tin về bảo vệ mà nó thể hiện.

### 4.1 Ma trận nguồn thông tin

| Thông tin | Nguồn cần khóa theo phiên bản | Kiểm soát khi tạo chứng nhận |
|---|---|---|
| Bên mua, chương trình, kỳ hợp đồng | Hợp đồng gốc và sửa đổi áp dụng | Không lấy từ danh bạ liên hệ vừa được sửa |
| Danh tính người tham gia | Kết quả đối chiếu đã được chấp thuận | Không tin riêng dòng OCR hoặc tên gần giống |
| Nhóm quyền lợi | Phương án nhóm và quyết định riêng | Không tự nâng nhóm theo chức danh nhập tự do |
| Số tiền, giới hạn phụ, khấu trừ | Điều kiện chung và riêng áp dụng | Kiểm tra đơn vị: người, sự kiện, năm hoặc toàn nhóm |
| Thời gian của người tham gia | Quyết định tham gia và điều kiện hiệu lực | Không tự sao ngày hợp đồng cho người tham gia muộn |
| Người thụ hưởng nếu liên quan | Bản chỉ định đã kiểm tra theo quy trình | Không mặc định người nộp là người thụ hưởng |
| Phí và trạng thái phân bổ | Quy tắc phí, khoản thu, sổ phân bổ | Tổng tiền đã nhận không chứng minh đủ từng phần |
| Nội dung biểu mẫu | Phiên bản mẫu và ngôn ngữ được duyệt | Không tự làm thay đổi ý nghĩa để vừa trang |

### 4.2 Không tự đặt quy tắc “giấy nào thắng”

Khi chứng nhận, danh sách và hợp đồng ghi khác nhau, hệ thống cần phát hiện mâu thuẫn, giữ nguồn và chuyển người có thẩm quyền giải quyết. Không mặc định chứng nhận luôn thắng hợp đồng, hoặc hợp đồng luôn làm mọi sai lệch trên chứng nhận vô nghĩa.

Đặc tả cần làm rõ:

- Những trường nào là bản trình bày lại nội dung đã có.
- Những trường nào xác nhận lựa chọn riêng đã được duyệt.
- Tài liệu nào thuộc bộ thỏa thuận; khi nào thay đổi được coi là đã được chấp nhận.
- Quy trình xử lý tài liệu phát hành sai và đánh giá ảnh hưởng đối với người đã nhận.
- Cách thông báo trong lúc chưa có kết luận, không tự kết luận khách hàng không được bảo hiểm.

Đây là một điểm quyết định nghiệp vụ/pháp lý phải được chủ sản phẩm và bộ phận có thẩm quyền xác nhận, không phải mẹo chọn bản ghi mới nhất.

## 5. Quản lý thời gian ở hai cấp

Tối thiểu cần tách:

1. Khoảng thời hạn của hợp đồng gốc.
2. Khoảng tham gia của từng người hoặc đối tượng.
3. Khoảng áp dụng của nhóm quyền lợi hoặc điều kiện riêng.
4. Ngày phát hành và ngày gửi chứng nhận.
5. Thời điểm hệ thống biết hoặc sửa dữ liệu.
6. Ngày xảy ra sự kiện bảo hiểm.

Một bản sửa được nhập ngày 12/06 có thể có mốc áp dụng đã được xác nhận khác với ngày nhập. Không tự cho phép hồi tố; phải có căn cứ, thẩm quyền và cách xử lý các sự kiện đã phát sinh. Ngược lại, dữ liệu được nhập muộn không tự xóa một nghĩa vụ đã tồn tại theo thỏa thuận hợp lệ.

### 5.1 Ví dụ lựa chọn phiên bản

Quy tắc giả lập của GP-T:

- Hợp đồng có thời hạn từ 01/01/2027 đến trước 01/01/2028.
- Lan tham gia từ 01/06/2027 đến trước 01/01/2028.
- Quyền lợi nội trú của Lan có giới hạn năm 120 triệu trong khoảng từ 01/06 đến trước 10/06.
- Sửa đổi được phê duyệt xác định giới hạn 160 triệu từ 10/06; kỳ năm và số đã dùng không được đặt lại.

Sự kiện ngày 08/06 dùng giới hạn và điều kiện trước 10/06. Sự kiện ngày 11/06 dùng cấu hình từ 10/06 nhưng vẫn xét sổ đã sử dụng của cùng kỳ. Một tệp chứng nhận tải ngày 15/06 có thể là tệp mới nhất, nhưng không thay điều kiện của sự kiện 08/06.

Các khoảng nửa mở trên là quy ước thời gian riêng của ví dụ. Hệ thống thật phải thể hiện đúng mốc giờ, múi giờ và biên bắt đầu/kết thúc mà hợp đồng áp dụng.

## 6. Kiểm tra danh sách trước khi phát hành hàng loạt

Nên phân loại kết quả từng dòng để người xử lý biết phải làm gì, thay vì trả “danh sách lỗi”.

| Kết quả dòng | Ý nghĩa | Hành động phù hợp |
|---|---|---|
| Đủ điều kiện chốt | Đã đủ căn cứ cho phần tham gia xác định | Đưa vào tập phát hành theo chế độ đã duyệt |
| Cần bổ sung định danh | Chưa xác định đúng người/đối tượng | Giữ chặn dòng, yêu cầu thông tin cụ thể |
| Chờ thẩm định | Danh tính đã rõ nhưng quyết định bảo hiểm chưa có | Không gán kết quả chấp nhận từ hợp đồng chung |
| Nghi trùng | Cần phân biệt gửi lại, thay thế hoặc mua thêm | Đối chiếu khóa ý định và phiên bản |
| Gửi lại đã nhận | Cùng yêu cầu, cùng nội dung đã được ghi | Trả kết quả cũ, không tạo chứng nhận mới |
| Bị thay thế trước chốt | Dòng đã có bản mới hợp lệ | Giữ lịch sử, không phát hành từ bản cũ |
| Không được tiếp tục ở đợt này | Có kết luận và lý do theo thẩm quyền | Ghi phạm vi, không lan sang mọi quan hệ bảo hiểm |

### 6.1 Chế độ cả đợt hoặc từng phần

Hai mô hình đều có thể cần thiết:

- **Cả tập phải đạt:** chỉ được phát hành khi mọi điều kiện của tập ràng buộc đạt, chẳng hạn điều kiện tham gia tối thiểu hoặc quyết định phê duyệt áp dụng cho cả gói.
- **Cho phép từng phần:** được chốt một tập con đã duyệt; các dòng còn lại vẫn có chủ xử lý, lý do và bước tiếp theo.

Không chọn chế độ chỉ để xử lý kỹ thuật dễ hơn. Nếu được phép từng phần, phải chỉ rõ “4 phần đã phát hành, trong đó 1 phần có mốc bảo vệ tương lai; 1 phần khác đang chờ thẩm định”, thay vì “toàn bộ danh sách đã được bảo hiểm”. Nếu bắt buộc cả tập, không âm thầm bỏ dòng lỗi rồi phát hành phần còn lại.

### 6.2 Một danh sách sửa không tự trở thành danh sách thay thế

Tệp gửi bổ sung có thể là:

- Thêm người mới.
- Sửa một trường của người cũ.
- Thay thế toàn bộ danh sách đề nghị trước chốt.
- Đề nghị chấm dứt những phần được chỉ định rõ.
- Gửi lại vì bên gửi chưa thấy kết quả.

Phải có loại yêu cầu, phạm vi thay thế và quan hệ với bản trước. Người không xuất hiện trong một tệp bổ sung không tự bị loại khỏi hợp đồng. Chấm dứt hoặc điều chỉnh cần đi theo quy trình và căn cứ riêng.

## 7. Luồng phát hành và bàn giao

```mermaid
flowchart TD
    A["Nhận danh sách và loại yêu cầu"] --> B["Khóa hợp đồng và quy tắc áp dụng"]
    B --> C["Đối chiếu người hoặc đối tượng"]
    C --> D["Phân giải trùng và bản thay thế"]
    D --> E["Kiểm tra quyền lợi và điều kiện từng phần"]
    E --> F{"Đủ điều kiện cho tập chốt?"}
    F -- "Chưa" --> G["Giữ phần chặn và giao người bổ sung"]
    G --> C
    F -- "Đủ" --> H["Khóa ảnh chụp nguồn và phạm vi phát hành"]
    H --> I["Kiểm tra lại phiên bản và thẩm quyền"]
    I --> J["Cấp chứng nhận đúng phần tham gia"]
    J --> K["Đối soát kết quả và thử lại an toàn"]
    K --> L["Gửi đúng người nhận và lưu bằng chứng"]
    L --> M["Bàn giao quản lý phần tham gia và quyền lợi"]
```

Luồng này có 13 nút. Nhánh chặn không kết luận từ chối bảo hiểm; lý do có thể chỉ là chưa đối chiếu được danh tính hoặc chưa có căn cứ dùng dữ liệu.

### 7.1 Cổng chốt không chỉ kiểm tra số dòng

Ngay trước hành động phát hành có hiệu lực nghiệp vụ, cần kiểm tra lại:

- Hợp đồng, sửa đổi, kỳ và quy tắc sản phẩm/kênh còn đúng phạm vi.
- Danh sách, quyết định riêng và tập điều kiện chưa bị thay thế.
- Các điều kiện về phí, đồng ý, bằng chứng và thời gian vẫn đạt.
- Quyền của người chốt và đơn vị phát hành còn hợp lệ cho hành động.
- Cùng ý định phát hành chưa có kết quả chính thức khác.
- Thay đổi đến trong lúc chạy đã được phân loại, không chỉ chờ lần kiểm tra ngày mai.

Ảnh chụp kiểm tra phải liên kết những nguồn cụ thể. Một nhãn `ĐÃ_KIỂM_TRA` không có phiên bản hay phạm vi không đủ để chứng minh đã chốt đúng nội dung.

### 7.2 Ghi thành công, gửi thành công và nhận thành công

Một đợt có thể đồng thời có:

- Chứng nhận đã ghi nhận chính thức nhưng tệp chưa tạo xong.
- Tệp đã tạo nhưng lỗi ký hoặc lỗi gửi.
- Đã gửi nhưng chưa có bằng chứng giao nhận.
- Có biên nhận từ hệ thống nhận nhưng người được bảo hiểm chưa mở tài liệu.

Nếu mất phản hồi sau lệnh phát hành, phải đối soát trước khi cấp lại số. Nếu ghi chính thức đã thành công và chỉ gửi lỗi, thử gửi lại đúng tài liệu; không tạo phần tham gia, thu phí hoặc cấp hạn mức lần hai.

## 8. Ví dụ hoàn chỉnh: sáu dòng đề nghị không phải sáu người đã được bảo hiểm

### 8.1 Bối cảnh và quy tắc giả lập

Công ty An Phúc là bên mua của hợp đồng nhóm `GP-1106`, đang có các thành viên từ đầu năm. Đợt đang xét chỉ là đợt bổ sung tháng 6, không phải toàn bộ hợp đồng.

Bộ quy tắc giả lập `GROUP-G/v3` quy định:

- Kỳ hợp đồng là từ 01/01/2027 đến trước 01/01/2028, múi giờ Việt Nam.
- Đợt bổ sung được phát hành từng phần nếu danh sách chốt và quyết định từng phần được duyệt rõ.
- Mỗi phần tham gia được cấp một số chứng nhận trong chương trình này. Bản cấp lại chỉ tăng phiên bản tài liệu.
- Người tham gia chỉ được áp dụng khoảng bảo vệ đã được phê duyệt, không tự dùng ngày đầu hợp đồng.
- Gói `G1` có giới hạn nội trú 120 triệu đồng/người/kỳ năm, khấu trừ 10 triệu đồng/sự kiện theo mô hình minh họa.
- Một quỹ chi trả nội trú chung của toàn hợp đồng có giới hạn 300 triệu đồng/kỳ năm. Đây là điều khoản giả lập riêng, không phải đặc điểm mọi bảo hiểm nhóm.
- Phí trong bảng là số phải phân bổ cho phần tham gia của đợt này; đã có tính phí được duyệt, không yêu cầu tự suy biểu phí.
- Không được cấp cho dòng chờ thẩm định hoặc nghi trùng chưa giải quyết.

Bộ nguồn: hợp đồng `GP-1106/v2`, sửa đổi `END-06/1`, quy tắc `GROUP-G/v3`, danh sách đề nghị `LIST-06/v1`, quyền xử lý `AUTH-G/r4`.

### 8.2 Danh sách nhận ngày 28/05/2027

Tên chỉ dùng minh họa; các mã người đã được định danh trong dữ kiện.

| Dòng | Người và phần đề nghị | Nhóm | Khoảng bắt đầu đề nghị | Phí đã duyệt của phần | Kết quả kiểm tra |
|---|---|---|---|---:|---|
| R01 | Lan, P-L01, EN-L01 | G1 | 01/06 | 1.200.000 | UW-L/1 chấp thuận; đủ xác nhận |
| R02 | Minh, P-M02, EN-M02 | G1 | 01/06 | 1.000.000 | UW-M/1 chấp thuận; đủ xác nhận |
| R03 | Hoa, P-H03, EN-H03 | G1 | 01/06 | 1.100.000 | UW-H/1 chấp thuận; đủ xác nhận |
| R04 | Minh, P-M02, cùng ý định EN-M02 | G1 | 01/06 | Lặp lại 1.000.000 | Cùng khóa gửi và nội dung R02; xác minh là dòng gửi lại |
| R05 | Dũng, P-D04, EN-D04 | G1 đề nghị | 01/06 | Chưa chốt | UW-D/1 yêu cầu bổ sung; chưa chấp thuận |
| R06 | Hà, P-A05, EN-A05 | G1 | 15/06 | 600.000 | UW-A/1 chấp thuận bắt đầu 15/06; đủ xác nhận |

Khoản thu `PAY-06/1` là 4.500.000 đồng và đã được đối soát. Sổ phân bổ `ALLOC-06/r2` ghi 1.200.000 cho Lan, 1.000.000 cho Minh, 1.100.000 cho Hoa, 600.000 cho Hà. Tổng phân bổ hợp lệ là 3.900.000; 600.000 còn lại chưa phân bổ, chờ chỉ dẫn xử lý. Không tự dùng phần này để coi Dũng đã được chấp thuận hoặc tự hoàn tiền khi chưa có căn cứ.

Kết quả đếm đầu vào:

- 6 dòng nhận, 5 người duy nhất, 5 phần tham gia đề nghị.
- 4 phần đã được chấp thuận; 1 phần chờ bổ sung/thẩm định.
- R04 không tạo phần thứ sáu và không làm phí của Minh thành 2.000.000.

### 8.3 Diễn biến có bằng chứng

| Mốc | Hành động và bằng chứng giả lập | Kết quả có thể khẳng định |
|---|---|---|
| 29/05, 09:00 | OPS-G xác nhận R04 lặp R02 bằng DUP-06/1 | Không tạo yêu cầu thẩm định hoặc nghĩa vụ phí lần hai |
| 29/05, 10:00 | HR-AP nhận yêu cầu SUP-D/1 về R05 | Có người chịu trách nhiệm bổ sung; chưa chấp thuận Dũng |
| 30/05, 08:30 | UW-G ký tập duyệt SET-06/1 gồm R01/R02/R03/R06 | Được phép chốt đúng bốn phần và khoảng bắt đầu đã ghi |
| 30/05, 09:00 | OPS-G kiểm tra READY-1106/r7; bộ nguồn và quyền vẫn đúng tại lúc ghi | Đủ căn cứ cho lệnh ISSUE-06/1, không bao gồm R05 |
| 30/05, 09:01 | ISS-G ghi kết quả RESULT-06/1 với bốn số chứng nhận | Bốn chứng nhận nghiệp vụ đã được cấp đúng phần tham gia |
| 30/05, 09:02 | Tạo bản CERTSET-06/1; ký và kiểm tra MAP-06/1 | Có bốn tài liệu đã khớp nguồn, không chỉ bốn tệp bất kỳ |
| 30/05, 09:10 | Tài liệu Minh gửi lỗi; Lan/Hoa/Hà có biên nhận kênh nhận | Không cấp số mới cho Minh chỉ vì lỗi gửi |
| 30/05, 10:00 | Gửi lại đúng tài liệu Minh, RCPT-M/1 xác nhận kênh đã nhận | Bốn tài liệu có bằng chứng giao qua kênh; không suy tất cả đã đọc |
| 30/05, 10:10 | POL-OPS nhận HANDOFF-1106/01 bằng RCPT-PO/1 | Quản lý hợp đồng nhận trách nhiệm đúng bốn phần và phần còn mở |

`READY-1106/r7` liên kết đúng `GP-1106/v2`, `END-06/1`, `GROUP-G/v3`, `LIST-06/v1`, `SET-06/1`, bốn quyết định `UW-L/1`, `UW-M/1`, `UW-H/1`, `UW-A/1`, bốn xác nhận tham gia, `DUP-06/1`, khoản thu đã đối soát `PAY-06/1`, `ALLOC-06/r2`, mẫu `CERT-G/v5` và `AUTH-G/r4`. Tại 09:00, kiểm tra lại không có bản thay thế, điều kiện thời gian chưa qua hạn và quyền chốt/chuyển của OPS-G cùng quyền phát hành ISS-G đều phù hợp. Ngay trước ghi kết quả lúc 09:01, ISS-G đối chiếu lại cùng bộ nguồn, tập bốn phần, quyền và kết quả đã có theo ý định; nền vẫn khớp, chưa có kết quả cấp trùng. `RESULT-06/1` xác nhận thành công từng phần EN-L01/EN-M02/EN-H03/EN-A05, không chỉ một nhãn thành công cả lô. Các mốc trong bảng là dữ kiện đã cho, không suy từ nút “chạy xong”; kiểm tra lúc gửi lệnh không thay kiểm tra ở lúc ghi nghiệp vụ.

### 8.4 Kết quả từng chứng nhận

| Chứng nhận và bản | Phần tham gia | Người được bảo hiểm | Khoảng bảo vệ đã phê duyệt | Tình trạng ngày 01/06 |
|---|---|---|---|---|
| C-1106-01/1 | EN-L01 | Lan | 01/06 đến trước 01/01/2028 | Đã đến mốc bắt đầu theo dữ kiện case |
| C-1106-02/1 | EN-M02 | Minh | 01/06 đến trước 01/01/2028 | Đã đến mốc bắt đầu theo dữ kiện case |
| C-1106-03/1 | EN-H03 | Hoa | 01/06 đến trước 01/01/2028 | Đã đến mốc bắt đầu theo dữ kiện case |
| C-1106-04/1 | EN-A05 | Hà | 15/06 đến trước 01/01/2028 | Đã cấp nhưng chưa tới mốc bắt đầu |
| Chưa có | EN-D04 | Dũng | Chưa được chấp thuận | Không đánh dấu được bảo hiểm từ đề nghị 01/06 |

Case giả định các điều kiện hiệu lực khác của bốn phần đã được xác nhận theo bộ nguồn. Việc Hà có tệp từ 30/05 không đổi ngày bắt đầu 15/06. Khi gặp hợp đồng thực tế, phải đọc điều kiện hiệu lực liên quan, không sử dụng kết luận case thay chứng cứ.

### 8.5 Bản bàn giao đã điền

| Thành phần HANDOFF-1106/01 | Giá trị hoặc kết quả đã xác định |
|---|---|
| Người lập và bên nhận | OPS-G chuyển POL-OPS; quyền theo AUTH-G/r4 được kiểm tra tại hành động |
| Phạm vi | Đợt bổ sung tháng 6 dưới GP-1106, không phải xác nhận toàn bộ người trong công ty |
| Bộ nguồn | READY-1106/r7 và các phiên bản được liệt kê ở trên |
| Kết quả phát hành | RESULT-06/1: 4 số, 4 phần, 4 người; không tạo chứng nhận cho R04/R05 |
| Hiệu lực thành viên | 3 phần bắt đầu 01/06; EN-A05 bắt đầu 15/06, cùng kết thúc trước 01/01/2028 |
| Tiền | 4.500.000 đã đối soát; 3.900.000 đã phân bổ; 600.000 chưa phân bổ, chưa có quyết định hoàn/điều chuyển |
| Nội dung còn mở | SUP-D/1 của EN-D04; HR-AP cung cấp thông tin, UW-G xét tiếp sau khi đủ căn cứ |
| Giao nhận | Bốn biên nhận kênh, có RCPT-M/1 sau gửi lại; không đồng nhất với đã đọc |
| Kết quả tiếp nhận quản lý | RCPT-PO/1 ngày 30/05, 10:10 xác nhận đúng tập |
| Quan hệ hạn mức | Gắn phần tham gia vào quỹ chung GP-1106/2027/INP; không tạo quỹ theo số chứng nhận |
| Điều kiện đóng đợt | Đợt phát hành bốn phần đã đối soát; theo dõi bổ sung Dũng và xử lý tiền dư vẫn có nhiệm vụ riêng |

### 8.6 Ba quyết định thiết kế và lý do

**Một là, tách dòng nguồn khỏi phần tham gia.** Giữ cả R02 và R04 để truy nguyên việc bên mua gửi lại, nhưng chỉ có EN-M02 là phần tham gia. Xóa R04 khỏi lịch sử làm mất bằng chứng; tạo phần mới từ R04 lại làm tăng sai trách nhiệm.

**Hai là, tách phát hành khỏi mốc bảo vệ.** Hà có chứng nhận được phát hành trước ngày tham gia. Hiển thị riêng hai mốc ngăn người nhận hiểu rằng đã được bảo vệ ngay sau tải tệp.

**Ba là, bàn giao kèm danh mục phần còn mở.** POL-OPS biết chính xác bốn phần đã cấp; HR-AP/UW-G tiếp tục xử lý Dũng. Như vậy việc đóng tác vụ tạo chứng nhận không biến thành kết luận “mọi người trong danh sách đều hoàn tất”.

### 8.7 Các nhánh ngoại lệ độc lập

Các nhánh sau thay thế một dữ kiện tại mốc xét, không cộng dồn vào kết quả chính:

1. Nếu `LIST-06/v2` thay quyền lợi Hoa trước 09:00, READY/r7 không còn đủ cho Hoa; xét ảnh hưởng tới tập và chốt lại theo chế độ từng phần, không phát hành im lặng từ v1.
2. Nếu quyền OPS-G bị thu hồi trước ghi lệnh, dừng hành động của OPS-G; không suy tự động hủy các quyết định UW vẫn còn giá trị.
3. Nếu mất phản hồi sau 09:01, trạng thái là chưa rõ kết quả tại bên gọi; tra RESULT-06/1 trước thử lại, không sinh bốn số khác.
4. Nếu chỉ tệp Minh lỗi ký, giữ riêng kết quả cấp số và điều kiện tài liệu chính thức; sửa bước lỗi theo quy trình, không công bố một tệp chưa ký như bản đã hoàn tất.
5. Nếu bổ sung Dũng chỉ mới được nhận, không đưa Dũng vào kết quả đã phát hành. Cần kết luận xét bổ sung và căn cứ chốt riêng.
6. Nếu phát hiện chứng nhận Hoa gửi nhầm người, dừng phát tán tiếp, xử lý sai giao nhận và ảnh hưởng theo quy trình; không coi thu hồi đường dẫn là chứng minh người nhận nhầm chưa xem.
7. Nếu nguồn xác minh chỉ EN-L01 đã ghi còn ba phần kia chưa ghi do lỗi trước ghi, giữ nguyên kết quả Lan và trạng thái từng phần. Đối soát cùng ý định, kiểm tra lại căn cứ cho phần chưa ghi rồi chỉ tiếp tục phạm vi được phép; không cấp lại Lan hoặc công bố bốn phần đã thành công. Chế độ từng phần đã được duyệt không miễn kiểm soát phiên bản/thẩm quyền.

## 9. Cấp lại và thay đổi: bảo toàn liên kết thay vì nhân bản quyền lợi

### 9.1 Bốn hành động khác nhau

| Hành động | Đơn vị thay đổi | Ví dụ | Không được tự suy |
|---|---|---|---|
| Gửi lại | Lần giao tài liệu | Email lỗi, gửi lại C-02/1 | Tạo số hoặc thu phí mới |
| Cấp lại tài liệu | Bản trình bày hoặc bản thay thế | Sửa lỗi địa chỉ trên C-02/2 theo quy trình | Tạo phần tham gia khác |
| Điều chỉnh bảo vệ | Điều kiện đã được chấp thuận | Tăng giới hạn từ ngày xác định | Áp dụng cho sự kiện trước mốc đó |
| Chấm dứt phần tham gia | Khoảng bảo vệ/quyền lợi | Rời nhóm theo căn cứ áp dụng | Xóa lịch sử và mọi hồ sơ quyền lợi trước đó |

Ngày 03/06 trong case, Minh được sửa lỗi địa chỉ liên hệ; `C-1106-02/2` thay bản `/1`, cùng EN-M02 và cùng điều kiện bảo vệ. Phải giữ quan hệ thay thế, lý do, người duyệt và nội dung khác biệt. Tải cả hai bản không làm Minh có 240 triệu giới hạn năm.

Nếu lỗi là gắn nhầm **người được bảo hiểm**, không được xử lý như sửa địa chỉ đơn giản. Cần đánh giá lại danh tính, căn cứ chấp thuận, hiệu lực, tài liệu đã giao và ảnh hưởng tới nghĩa vụ. Không chuyển quyền lợi của người A sang người B chỉ bằng thay tên trên PDF.

### 9.2 Xử lý bổ sung hoặc yêu cầu trùng

Một lần gửi lại nên có khóa yêu cầu và dấu vết nội dung. Tuy vậy, cùng người/cùng ngày không đủ chứng minh trùng: có thể là mua thêm chương trình khác, thêm quyền lợi hoặc sửa đề nghị.

Đối chiếu ít nhất hợp đồng, người/đối tượng, chương trình, khoảng tham gia, loại hành động, yêu cầu gốc và phiên bản. Khi chưa rõ, gắn trạng thái cần phân giải; không tự xóa một trong hai hoặc cấp cả hai cho nhanh.

## 10. Bàn giao sang quyền lợi: chọn đúng phiên bản và đúng sổ hạn mức

Từ chứng nhận phải truy được phần tham gia và căn cứ tại ngày sự kiện. Mã tài liệu đang hiện hành để tải không phải khóa quyết định phạm vi cho mọi quá khứ.

Trình tự nghiệp vụ cần bảo toàn:

1. Xác định người/đối tượng và sự kiện; kiểm tra quan hệ với phần tham gia.
2. Chọn khoảng bảo vệ và bộ điều kiện có hiệu lực tại ngày sự kiện.
3. Xác định phạm vi, loại trừ và căn cứ chi phí theo sản phẩm.
4. Xác định khấu trừ, giới hạn phụ, giới hạn cá nhân và quỹ dùng chung nếu có.
5. Kiểm tra hồ sơ gốc, lần bổ sung, bản sửa và hồ sơ có thể trùng.
6. Đọc phần đã trả/đang giữ từ đúng sổ, xử lý cạnh tranh trước ghi cam kết mới.

### 10.1 Minh họa giới hạn chung, không phải quyền lợi của sản phẩm thực

Tình huống quyền lợi độc lập dưới mô hình giả lập GP-1106:

- Sự kiện của Minh là 08/06, thuộc khoảng bảo vệ và phạm vi đã được xác nhận.
- Chi phí hợp lệ trước khấu trừ 85 triệu; khấu trừ một lần cho sự kiện là 10 triệu.
- Giới hạn năm của Minh 120 triệu; đã trả 20 triệu, không có giữ chỗ khác của Minh.
- Quỹ chung toàn hợp đồng 300 triệu; đã trả 220 triệu, đang giữ 30 triệu cho hồ sơ khác của Hoa.
- Chưa có giữ chỗ nào cho chính hồ sơ mới của Minh. Quy tắc mẫu quy định áp khấu trừ, rồi giới hạn cá nhân, rồi quỹ chung.

Tính theo đúng dữ kiện:

- Sau khấu trừ: 85 − 10 = 75 triệu.
- Còn lại cá nhân: 120 − 20 = 100 triệu.
- Còn lại quỹ chung: 300 − 220 − 30 = 50 triệu.
- Khoản tối đa có thể ghi giữ trong ảnh chụp này: min(75, 100, 50) = **50 triệu**.

Khi giữ 50, sổ chung thành 220 đã trả, 80 đang giữ, 0 còn trống. Khi thanh toán đúng khoản giữ đó, chuyển thành 270 đã trả, 30 đang giữ, 0 còn trống; không trừ thêm 50 lần thứ hai. Sổ của Minh sau trả là 70 đã trả, còn 50 theo giới hạn cá nhân, nhưng quỹ chung hiện chưa còn khả dụng.

Nếu cùng hồ sơ gửi lại qua số chứng nhận `/1` và `/2`, phải nối về cùng sự kiện/phần tham gia và khoản phân bổ, không tạo thêm 50. Nếu bổ sung hóa đơn cho cùng sự kiện, xét phần chênh lệch và quy tắc sản phẩm; không tự khấu trừ lại chỉ vì có lần nộp mới. Nếu hai hồ sơ tranh cùng 50 triệu, kiểm tra và ghi phải có kiểm soát đồng thời ở quỹ chung. Bài không ấn định thứ tự ưu tiên khi nguồn không đủ; chính sách đó phải được phê duyệt và giải thích riêng.

## 11. Tiêu chí nghiệm thu mẫu

Các tiêu chí dưới đây áp dụng riêng cho case đợt tháng 6; dữ kiện bổ sung trong cột Given là biến thể độc lập, không sửa kết quả chính của case.

| Mã | Given — dữ kiện | When — hành động | Then — kết quả cần thấy |
|---|---|---|---|
| AC01 | R04 đã xác minh là gửi lại R02 | Chốt danh sách | Chỉ EN-M02 nhận một chứng nhận, giữ dấu vết R04 |
| AC02 | R05 chờ UW và sản phẩm cho phép từng phần | Phát hành tập SET-06/1 | Cấp đúng bốn phần được duyệt; nêu R05 còn mở |
| AC03 | Hà được duyệt bắt đầu 15/06 | Xem tài liệu ngày 01/06 | Hiển thị đã cấp, mốc tham gia tương lai; không ghi đang bảo vệ từ 30/05 |
| AC04 | Khoản thu 4,5 triệu, phân bổ 3,9 triệu | Đối soát đợt | Hiện 0,6 triệu chưa phân bổ; không dùng để chấp thuận Dũng |
| AC05 | Kết quả cấp số đã ghi, gửi Minh lỗi | Thử lại bước gửi | Gửi đúng tài liệu hiện hành, không tạo phần hay số chứng nhận khác |
| AC06 | Phản hồi lệnh phát hành bị mất | Người dùng bấm lại | Đối soát cùng yêu cầu và trả kết quả đã có nếu ghi thành công, không phát hành trùng |
| AC07 | Danh sách hoặc quyền thay trước chốt | Ghi ISSUE-06/1 | Không dùng READY/r7 lỗi thời; lưu lý do và yêu cầu kiểm tra lại |
| AC08 | C-02/2 sửa địa chỉ, cùng EN-M02 | Tra quyền lợi sự kiện 08/06 | Cùng phần tham gia, điều kiện hiệu lực và sổ hạn mức, không cộng hai bản |
| AC09 | Giới hạn Hoa tăng từ 10/06 theo sửa đổi hợp lệ | Xét sự kiện 08/06 của Hoa | Dùng cấu hình trước 10/06; không lấy bản chứng nhận mới nhất để nâng hồi tố |
| AC10 | Hai hồ sơ cùng tranh quỹ chung 50 triệu | Cam kết đồng thời | Tổng giữ hợp lệ không vượt 50; kết quả còn lại theo chính sách đã duyệt |
| AC11 | HR-AP chỉ có quyền nhận tập quản trị | Tạo bộ gửi HR | Không kèm hồ sơ cá nhân ngoài phạm vi; giữ danh mục tài liệu đã giao |
| AC12 | Có RCPT-PO/1 nhận đúng bốn phần | Đóng bước bàn giao | Chuyển trách nhiệm quản lý bốn phần; SUP-D/1 và tiền dư vẫn có chủ xử lý |
| AC13 | Biến thể độc lập: nguồn xác minh chỉ EN-L01 đã ghi, ba phần còn lại lỗi trước ghi; chế độ từng phần vẫn được phép | Phục hồi đợt | Giữ chứng nhận Lan; đối soát và kiểm tra lại ba phần chưa ghi trước tiếp tục, không cấp trùng Lan hay báo thành công cả bốn |

## 12. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả nghiệp vụ | Cách sửa đặc tả |
|---|---|---|
| Mỗi dòng nhập tạo một chứng nhận | Dòng gửi lại làm tăng số lượng và trách nhiệm | Phân giải ý định, người và phiên bản trước cấp |
| Mỗi PDF có một hạn mức | Cấp lại làm tăng khả năng chi sai | Gắn hạn mức với đơn vị quyền lợi thực |
| Sao ngày hợp đồng cho mọi thành viên | Người mới bị thể hiện bảo vệ sai khoảng | Lưu thời gian từng phần đã duyệt |
| Chọn điều kiện hợp đồng mới nhất cho mọi hồ sơ | Sự kiện cũ được xét theo điều kiện chưa áp dụng | Chọn phiên bản tại ngày sự kiện |
| Dùng trạng thái cả đợt thay trạng thái dòng | Che khuất người chờ thẩm định hoặc hiệu lực tương lai | Báo cáo kết quả từng phần và tổng hợp có giải thích |
| Tự loại dòng lỗi dù yêu cầu cả tập | Làm trái điều kiện phê duyệt của gói | Cấu hình chế độ theo sản phẩm và thẩm quyền |
| Xem tệp bổ sung là thay toàn bộ | Người không xuất hiện bị chấm dứt nhầm | Bắt buộc loại yêu cầu và phạm vi thay thế |
| Đủ tổng tiền nghĩa là đủ mọi phần | Tiền gắn sai người hoặc còn treo vẫn được dùng | Đối soát và phân bổ đúng phạm vi |
| Cấp lại sau mất phản hồi | Nhân đôi số/chứng nhận/nhiệm vụ | Đối soát kết quả gốc trước thử lại |
| Gửi tài liệu mới kèm mọi bản cũ mà không nhãn | Người nhận dùng sai điều kiện | Thể hiện bản thay thế và cách tra lịch sử |
| Cho HR sửa người thụ hưởng như số điện thoại | Sai quyền chỉ định và tiếp cận thông tin | Tách loại thay đổi, vai trò và căn cứ |
| Hủy tài liệu nghĩa là xóa nghĩa vụ | Mất lịch sử hoặc kết luận pháp lý sai | Phân biệt trạng thái tài liệu với bảo vệ và hợp đồng |
| Hai hồ sơ đọc cùng số dư rồi cùng cam kết | Vượt quỹ dùng chung | Kiểm tra–ghi đồng thời và chính sách ưu tiên rõ |
| Có biên nhận kênh nghĩa là người nhận đã đọc | Thông báo và thời hạn được hiểu sai | Tách tạo, gửi, giao, mở, phản hồi |

## 13. Bài thực hành

Mỗi bài dưới đây **độc lập**, có dữ kiện riêng. Không cộng số dư, phí hoặc số người của bài này sang bài khác. Các con số và quy tắc đều giả lập.

### Bài 1 — Đếm đúng đối tượng và tài liệu

**Đầu vào:** Đợt B1 có năm dòng: R1 đề nghị An vào chương trình X; R2 đề nghị Bình vào X; R3 là bản gửi lại đã xác minh của R2; R4 đề nghị Chi vào X; R5 đề nghị An vào chương trình Y độc lập được phép cùng tham gia. Tất cả bốn phần duy nhất được duyệt. Sản phẩm cấp một số chứng nhận/phần. Sau cấp lần đầu, chứng nhận Bình được cấp lại bản tài liệu `/2` do sửa địa chỉ, không đổi bảo vệ.

**Đầu ra:** Tính số dòng nhận, số người duy nhất, số phần tham gia, số chứng nhận nghiệp vụ và số bản tài liệu đã tạo. Giải thích vì sao hai chương trình của An không tự là trùng.

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

- Nhận 5 dòng, có 3 người duy nhất: An, Bình, Chi.
- Có 4 phần: An-X, Bình-X, Chi-X, An-Y. R3 không tạo phần thứ năm.
- Cấp 4 số chứng nhận nghiệp vụ; bản cấp lại Bình giữ cùng phần và quan hệ chứng nhận.
- Có 5 bản tài liệu đã tạo: bốn bản đầu cộng bản `/2` của Bình. Nếu hỏi bản hiện hành để giao thì có 4, vì bản Bình `/1` đã được thay thế.
- An-X và An-Y được nêu rõ là hai ý định/chương trình hợp lệ; cùng người không đủ để xóa một phần. Vẫn phải hiển thị quan hệ và kiểm tra quy tắc tổng hợp của từng sản phẩm khi có yêu cầu.

</details>

### Bài 2 — Chọn đúng mốc tham gia

**Đầu vào:** Hợp đồng M2 có thời hạn từ 01/01/2027 đến trước 01/01/2028. Tùng được duyệt tham gia từ 10/07/2027, cùng mốc kết thúc với hợp đồng. Chứng nhận phát hành 07/07, gửi 08/07. Điều kiện hiệu lực khác đã được xác nhận. Có ba sự kiện riêng vào 09/07, 10/07 và 01/01/2028; giả định mọi yếu tố khác đều đạt và khoảng nửa mở được thỏa thuận đúng như trên.

**Đầu ra:** Lập bảng ba sự kiện về điều kiện thời gian, nêu thông tin cần hiện trên chứng nhận và viết một GWT ngăn sao ngày đầu hợp đồng xuống Tùng. Không kết luận về phạm vi y khoa hoặc số chi trả.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

| Ngày sự kiện | Kết quả riêng về thời gian |
|---|---|
| 09/07/2027 | Trước mốc bắt đầu của Tùng; không đạt điều kiện thời gian đã cho |
| 10/07/2027 | Trong khoảng tham gia; đạt riêng điều kiện thời gian |
| 01/01/2028 | Bằng mốc kết thúc bị loại khỏi khoảng; không đạt điều kiện thời gian đã cho |

Chứng nhận cần phân biệt số/kỳ hợp đồng, người/phần tham gia, mốc bắt đầu 10/07, kết thúc trước 01/01/2028 và ngày phát hành 07/07. Không lấy ngày gửi 08/07 làm ngày bảo vệ.

GWT: Given M2 bắt đầu 01/01 nhưng quyết định của Tùng bắt đầu 10/07; When tạo chứng nhận từ tập đã duyệt; Then bản chính thức và dữ liệu bàn giao giữ mốc 10/07, không mặc định 01/01 hay 07/07.

</details>

### Bài 3 — Chọn chế độ đợt và xử lý tiền

**Đầu vào:** Sản phẩm Z3 cho phép phát hành từng phần. Danh sách chốt có Lan và Nam đã được duyệt, mỗi phần cần 2 triệu phí; Phúc đang chờ kết luận bổ sung, phí chưa chốt. Nhận và đối soát 5 triệu; đã có phân bổ đúng 2 triệu cho Lan, 2 triệu cho Nam, 1 triệu chưa phân bổ. Tệp bổ sung của Phúc đã đến, nhưng chuyên viên chưa đánh giá. Chưa có lệnh phát hành hay chứng nhận nào.

**Đầu ra:** Đề xuất tập có thể chuyển chốt, nội dung phải bàn giao và hai câu không được dùng trong thông báo. Nêu cách xử lý nếu đổi dữ kiện duy nhất: sản phẩm bắt buộc cả ba phần cùng đạt trước phát hành.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

Với Z3 ban đầu, có thể chuyển Lan/Nam vào bước kiểm tra chốt đúng hai phần nếu các điều kiện còn lại đạt; chưa được báo đã phát hành vì chưa có kết quả lệnh. Phúc vẫn chờ đánh giá; nhận tệp không thay quyết định chuyên môn.

Bàn giao phải nêu nguồn duyệt Lan/Nam, phạm vi từng phần, 4 triệu đã phân bổ, 1 triệu chưa phân bổ, yêu cầu bổ sung Phúc, người xét và trạng thái còn mở. Không tự quyết hoàn hoặc điều chuyển 1 triệu.

Hai câu sai là “cả ba người đã được bảo hiểm vì đã nhận đủ tiền” và “Phúc đã được chấp thuận vì tài liệu đã tải lên”. Câu phù hợp hơn: “Hai phần đã đủ căn cứ để kiểm tra chốt; phần Phúc chờ đánh giá bổ sung.”

Nếu sản phẩm bắt buộc cả tập cùng đạt, không được tự bỏ Phúc để chạy hai phần. Giữ chặn tập phát hành, thông báo đúng lý do và xử lý tiếp theo quy tắc/thẩm quyền. Việc giữ chặn quy trình không tự là từ chối bảo hiểm hay quyết định hoàn tiền.

</details>

### Bài 4 — Không nhân hạn mức khi cấp lại

**Đầu vào:** Hợp đồng M4 có một phần EN-K của Khoa, hai bản tài liệu C4/1 và C4/2; `/2` chỉ sửa địa chỉ. Tại sự kiện đang xét, phạm vi đã được xác nhận, giới hạn cá nhân là 100 triệu, đã trả 20, không giữ khác cho Khoa. Quỹ chung là 200 triệu, đã trả 130, đang giữ 40 cho người khác. Chi phí hợp lệ của sự kiện mới là 50, khấu trừ một lần 5. Không có khoản giữ cho chính hồ sơ mới. Quy tắc áp sau khấu trừ, giới hạn cá nhân rồi quỹ chung.

**Đầu ra:** Tính số có thể ghi giữ hiện tại; lập sổ chung trước giữ, sau giữ và sau trả hết khoản giữ đó. Giải thích xử lý khi cùng hồ sơ được nộp thêm dưới số C4/1.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

Sau khấu trừ là 45; cá nhân còn 80; quỹ chung còn 200 − 130 − 40 = 30. Số có thể giữ trong ảnh chụp này là min(45, 80, 30) = **30 triệu**.

| Mốc | Đã trả quỹ chung | Đang giữ quỹ chung | Còn khả dụng |
|---|---:|---:|---:|
| Trước giữ | 130 | 40 | 30 |
| Sau giữ 30 cho hồ sơ mới | 130 | 70 | 0 |
| Sau trả khoản giữ 30 đó | 160 | 40 | 0 |

Sau trả, cá nhân Khoa có 50 đã trả và còn 50 theo trần cá nhân. Không vì vậy mà quỹ chung tự có thêm 50.

Lần nộp dưới C4/1 cần được đối chiếu về cùng người, EN-K, sự kiện, chứng từ và hồ sơ. Nếu xác nhận là gửi lại, trả trạng thái đã có; không giữ thêm, không đặt lại khấu trừ và không tạo hai khoản trả vì có hai bản tài liệu. Nếu là bổ sung chứng từ thật, xử lý quan hệ bổ sung và phần chênh lệch theo quy tắc, không gọi mọi lần nộp là yêu cầu mới.

</details>

### Bài 5 — Thiết kế chốt, đối soát và bàn giao

**Đầu vào chung của bài:** Hợp đồng M5/v3, quy tắc G5/v2, danh sách L5/v4 được duyệt phát hành từng phần. A và B đủ mọi điều kiện; C chờ UW. Quyền OPS5 được ghi nhận theo AUTH5/r2; ISS5 có quyền phát hành. READY5/r8 chứa đúng các nguồn đó, mẫu T5/v3 và sổ phí P5/r6. Hai phần A/B đã có phân bổ phí đầy đủ. Chưa có chứng nhận nào trước lệnh K5; không có quyền chốt C. Hệ thống quản lý nhận tên POL5; chưa có bằng chứng nó nhận bàn giao.

Xét **năm nhánh độc lập**, mỗi nhánh bắt đầu lại từ đầu vào chung:

- N1: K5 ghi thành công hai chứng nhận A/B, có RESULT5/1; phản hồi cho OPS5 bị mất.
- N2: Trước khi K5 ghi, L5/v5 hợp lệ thay quyền lợi B và thay thế v4; chưa có kiểm tra chốt theo v5.
- N3: K5 chưa ghi thì quyền chuyển của OPS5 bị thu hồi; quyết định A/B chưa bị hủy.
- N4: K5 đã ghi đúng hai chứng nhận, tài liệu A đã được kênh nhận xác nhận, tài liệu B lỗi gửi; POL5 chưa xác nhận nhận tập bàn giao.
- N5: Kết quả tại nguồn theo K5 xác nhận A đã ghi; B lỗi trước ghi và chưa có chứng nhận. Quy tắc G5/v2 cho phép tiếp tục riêng phần chưa ghi sau kiểm tra lại; chưa có kết quả kiểm tra mới cho B. Đây là kết quả từng phần đã xác minh, không phải chỉ mất phản hồi của cả lệnh.

**Đầu ra:** Lập bảng năm nhánh gồm phần đã biết, phần không được suy và hành động tiếp theo. Thiết kế một bản bàn giao điền được từ N4, nêu phần thiếu bằng chứng; viết tối thiểu năm GWT bao phủ các nhánh, không tự đặt mã biên nhận chưa tồn tại. Với N5, chỉ rõ phạm vi có thể thử lại và điều kiện trước khi tiếp tục, không biến kết quả một phần thành thành công cả đợt.

<details>
<summary>Gợi ý tự đối chiếu bài 5</summary>

| Nhánh | Đã biết | Không được suy | Hành động tiếp theo |
|---|---|---|---|
| N1 | RESULT5/1 đã ghi hai chứng nhận | Mất phản hồi nghĩa là chưa cấp | Tra cùng K5, trả kết quả đã có; không cấp hai số khác |
| N2 | v5 thay v4 trước ghi | READY/r8 vẫn đủ vì mã hợp đồng không đổi | Kiểm tra lại tác động B và tập chốt; không chạy từ nội dung v4 |
| N3 | OPS5 mất quyền chuyển, A/B chưa bị hủy | Tự hủy A/B hoặc nhờ tài khoản không rõ quyền | Dừng hành động OPS5; chuyển đúng người còn quyền và kiểm tra lại trước ghi |
| N4 | A/B đã cấp, A giao được, B gửi lỗi | POL5 đã nhận hoặc B cần số mới | Gửi lại đúng bản B; đối soát giao nhận và bàn giao, giữ trách nhiệm theo dõi rõ |
| N5 | Nguồn xác nhận A đã ghi, B chưa ghi do lỗi trước ghi | Cả lệnh thất bại, hoặc B đã được cấp vì A thành công | Giữ kết quả A; đối soát phạm vi K5, kiểm tra lại nguồn/quyền/thời gian của B rồi chỉ thử lại B nếu đạt, không đưa C vào |

Bản bàn giao cho N4 có thể ghi:

- Hợp đồng M5/v3, quy tắc G5/v2, tập được chốt A/B theo L5/v4, không gồm C.
- Căn cứ READY5/r8, AUTH5/r2, mẫu T5/v3, sổ phí P5/r6; hành động K5 đã ghi đúng A/B theo dữ kiện nhánh.
- Tình trạng A đã có xác nhận kênh; B lỗi gửi, chưa có bằng chứng giao thành công.
- C vẫn chờ UW, không có quyền chốt C; không cấp chứng nhận cho C.
- Bên nhận dự kiến POL5, **chưa có bằng chứng nhận bàn giao**; không tạo một mã ACK để điền cho đủ.
- OPS5 hoặc đầu mối được phân công vẫn phải theo dõi B và xác nhận tiếp nhận của POL5 theo quy trình; các quyết định nghiệp vụ tiếp theo phải dựa trên kết quả thực.

GWT mẫu:

1. Given K5 đã có RESULT5/1 nhưng bên gọi không nhận phản hồi; When yêu cầu thử lại cùng ý định; Then trả hai chứng nhận đã ghi, không tạo phần/số mới.
2. Given L5/v5 thay v4 trước ghi và chưa kiểm tra v5; When chốt bằng READY/r8; Then chặn dùng tập lỗi thời, nêu đúng nguồn phải kiểm tra lại.
3. Given quyền chuyển OPS5 bị thu hồi trước K5; When OPS5 thực hiện chuyển; Then không thực hiện bằng quyền cũ, không tự biến A/B thành quyết định bị hủy.
4. Given A/B đã cấp, B gửi lỗi; When chạy lại bước gửi B; Then dùng đúng bản đã chốt và lưu kết quả giao mới, không cấp lại nghĩa vụ bảo hiểm.
5. Given POL5 chưa xác nhận nhận đúng tập; When báo cáo bàn giao; Then giữ trạng thái chưa có bằng chứng tiếp nhận, không công bố hoàn tất chỉ từ việc đã tạo tệp.
6. Given nguồn theo K5 xác nhận A đã ghi, B lỗi trước ghi và chưa kiểm tra lại; When phục hồi đợt; Then không cấp lại A, giữ B chờ kiểm tra căn cứ hiện tại và chỉ tiếp tục B khi đạt, không báo đã phát hành đủ A/B.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao một người có hai số hoặc hai bản chứng nhận chưa đủ để kết luận có hai phần quyền lợi?
2. Những gì phải được khóa trong ảnh chụp trước phát hành nhiều chứng nhận?
3. Khi nào lỗi một dòng làm chặn cả đợt, khi nào có thể xử lý từng phần?
4. Vì sao bên mua là công ty không tự đồng nghĩa công ty là người thụ hưởng mọi quyền lợi?
5. Tệp danh sách bổ sung không có tên một người có tự là yêu cầu chấm dứt người đó không?
6. Mất phản hồi sau lệnh cấp số khác gì ghi thất bại đã được xác minh?
7. Khi xét sự kiện cũ, cần dùng bản chứng nhận mới nhất hay bộ điều kiện nào?
8. Vì sao phải dùng cùng sổ hạn mức cho hồ sơ qua chứng nhận gốc và bản cấp lại?

<details>
<summary>Gợi ý tự đối chiếu câu hỏi</summary>

1. Phải xem phần tham gia, chương trình, thời gian, loại hành động và quan hệ thay thế. Số tài liệu không tự định nghĩa nghĩa vụ mới.
2. Hợp đồng/sửa đổi, quy tắc, danh sách và tập duyệt, quyết định riêng, người/đối tượng, khoảng áp dụng, xác nhận, tiền/phân bổ, mẫu, quyền và phạm vi lệnh; kiểm tra lại tại lúc hành động.
3. Theo ràng buộc sản phẩm và phê duyệt của tập. Không tự chọn theo khả năng chạy lô của hệ thống; xử lý từng phần phải minh bạch phần đã cấp và phần còn chờ.
4. Vai trò ký kết, được bảo hiểm, thụ hưởng và nhận tiền khác nhau. Phải theo loại quyền lợi, quyền chỉ định và căn cứ áp dụng, không lấy người thanh toán hay người nhận tệp làm mặc định.
5. Không. Cần biết tệp là bổ sung, sửa một phần hay thay thế; chấm dứt cần phạm vi và căn cứ tương ứng, không suy từ việc vắng tên.
6. Mất phản hồi là chưa rõ tại bên gọi; có thể bên phát hành đã ghi. Thất bại đã xác minh trước ghi là biết chưa có kết quả chính thức trong phạm vi đó. Cả hai đều cần thử lại có kiểm soát, nhưng không được diễn giải giống nhau.
7. Bộ điều kiện và phần tham gia có hiệu lực tại ngày sự kiện, cùng sửa đổi liên quan. Bản mới nhất chỉ hữu ích nếu đúng khoảng và quan hệ; không tự sửa quá khứ.
8. Hai bản có thể cùng một nghĩa vụ. Tách sổ theo tệp làm nhân hạn mức và tạo chi/giữ trùng; phải nối về đúng đơn vị quyền lợi, sự kiện và giao dịch phân bổ.

</details>

## 15. Checklist nghiệm thu đặc tả

- [ ] Định nghĩa rõ hợp đồng gốc, phần tham gia, chứng nhận và bản tài liệu.
- [ ] Mỗi phần truy được đúng người/đối tượng và ý định tham gia.
- [ ] Vai trò bên mua, người được bảo hiểm, người thụ hưởng và người nhận tài liệu được tách riêng.
- [ ] Quan hệ một người–nhiều chương trình được kiểm tra, không loại trùng bằng tên.
- [ ] Có định nghĩa số dòng, người, phần tham gia, chứng nhận và bản tệp.
- [ ] Phần chung/riêng và xử lý mâu thuẫn tài liệu có chủ quyết định.
- [ ] Khoảng hiệu lực hợp đồng và từng phần được lưu riêng.
- [ ] Biên thời gian, múi giờ và sửa đổi đến muộn được đặc tả.
- [ ] Chế độ cả tập/từng phần được chủ sản phẩm phê duyệt.
- [ ] Tệp bổ sung/thay thế/chấm dứt không bị gộp làm một thao tác nhập.
- [ ] Điều kiện phí được kiểm tra theo phân bổ, không chỉ tổng thu.
- [ ] Cổng chốt kiểm tra lại nguồn, quyền và điều kiện thời gian.
- [ ] Kết quả cấp số, tài liệu chính thức, giao nhận và tiếp nhận quản lý tách riêng.
- [ ] Thử lại sau mất phản hồi không tạo thêm phần, số hoặc khoản phí.
- [ ] Cấp lại tài liệu giữ quan hệ bản cũ–mới và không đặt lại hạn mức.
- [ ] Bàn giao ghi rõ phần đã hoàn tất, phần chờ và người theo dõi.
- [ ] Bộ gửi cho từng người nhận không lộ tài liệu ngoài phạm vi được phép.
- [ ] Hồ sơ quyền lợi chọn bộ điều kiện tại ngày sự kiện.
- [ ] Bổ sung/chứng từ trùng được nối đúng hồ sơ trước khi ghi giữ/chi.
- [ ] Nhiều hồ sơ dùng chung hạn mức có kiểm soát ghi đồng thời và chuyển giữ thành trả không trừ đôi.

Một đợt phát hành tốt không chỉ tạo đủ tệp. Nó để lại được lời giải thích nhất quán: đã cấp cho ai, theo căn cứ nào, từ khi nào, phần nào chưa hoàn tất, và vì sao các bản tài liệu không làm tăng trách nhiệm ngoài thỏa thuận.

## 16. Tài liệu tham khảo và giới hạn sử dụng

1. [Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf): Điều 17–18, 42; đối chiếu pháp luật và hợp đồng áp dụng khi triển khai.
2. [Bảo Minh: Quy tắc bảo hiểm tai nạn học sinh, sinh viên](https://tructuyen.baominh.vn/quy-tac-bao-hiem-tai-nan-hoc-sinh-sinh-vien.html): Điều 7, ví dụ sản phẩm công bố năm 2018, không khái quát quy tắc của nó.
3. [Prudential: Điều khoản sản phẩm bảo hiểm nhóm tử vong, thương tật toàn bộ và vĩnh viễn](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/bao-hiem-nhom-doanh-nghiep/pru-gan-ket-bao-hiem-tu-vong-thuong-tat-toan-bo-va-vinh-vien-tnc.pdf): mục 15.2, 15.9–15.13; đọc đúng phiên bản được dẫn, không coi là sản phẩm của case.
