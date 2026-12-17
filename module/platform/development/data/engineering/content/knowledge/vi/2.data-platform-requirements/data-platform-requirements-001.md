# Khảo sát người sử dụng, trường hợp phân tích và sản phẩm dữ liệu cần cung cấp

Yêu cầu về một nền tảng dữ liệu thường bắt đầu bằng những câu như “cần dashboard tập trung”, “muốn dữ liệu thời gian thực” hoặc “đưa tất cả dữ liệu vào lakehouse”. Những phát biểu này cho biết một mong muốn ban đầu, nhưng chưa đủ để thiết kế hệ thống. Nhóm kỹ thuật còn cần biết ai sẽ sử dụng, họ phải quyết định điều gì, dữ liệu nào giúp ra quyết định và làm thế nào xác nhận kết quả đã đáp ứng nhu cầu.

Khảo sát yêu cầu là quá trình chuyển mong muốn thành những nhu cầu có thể kiểm chứng. Kết quả tốt giúp nhóm lựa chọn kho dữ liệu, lakehouse, luồng theo lô hoặc liên tục, mô hình dbt, tác vụ Spark và các cơ chế DataOps dựa trên bài toán thực tế.

Sau bài học, bạn có thể:

- Xác định người sử dụng trực tiếp, bên hưởng lợi và những người quyết định yêu cầu.
- Mô tả trường hợp phân tích bằng hành động và kết quả mong đợi.
- Chuyển câu hỏi nghiệp vụ thành yêu cầu về grain, chỉ số, chiều phân tích và thời gian.
- Xác định các sản phẩm dữ liệu cần cung cấp và hợp đồng sử dụng ban đầu.
- Ghi nhận giả định, câu hỏi còn mở và tiêu chí nghiệm thu có thể kiểm tra.
- Ưu tiên phạm vi triển khai theo giá trị, mức sẵn sàng và phụ thuộc.

## 1. Bắt đầu từ quyết định mà dữ liệu phải hỗ trợ

Một dashboard là phương tiện cung cấp thông tin. Nhu cầu thực tế có thể là phát hiện cửa hàng có số đơn bất thường trước cuộc họp sáng hoặc xác định nhóm sản phẩm cần điều tra trong ngày.

Nếu chỉ ghi “xây dashboard bán hàng”, nhóm có thể hoàn thành giao diện nhưng vẫn không giúp người dùng hành động. Báo cáo có thể cập nhật sau cuộc họp, thiếu chiều cửa hàng hoặc dùng một định nghĩa đơn hàng mà người phụ trách kinh doanh không chấp nhận.

Một chuỗi khảo sát hữu ích là:

```mermaid
flowchart LR
    A[Người dùng và bối cảnh] --> B[Quyết định hoặc hành động]
    B --> C[Câu hỏi phân tích]
    C --> D[Dữ liệu và ngữ nghĩa cần có]
    D --> E[Sản phẩm cùng cách cung cấp]
    E --> F[Tiêu chí nghiệm thu]
    F --> G[Thiết kế và triển khai]
```

Ví dụ:

| Mức mô tả | Phát biểu |
| --- | --- |
| Mong muốn ban đầu | Cần một dashboard đơn hàng |
| Quyết định cần hỗ trợ | Chọn cửa hàng cần kiểm tra nguyên nhân giảm số đơn trước cuộc họp sáng |
| Câu hỏi phân tích | Số đơn của hôm qua tại từng cửa hàng thay đổi thế nào so với ngày so sánh? |
| Dữ liệu cần có | Định danh đơn, cửa hàng, ngày nghiệp vụ, trạng thái và dữ liệu lịch sử |
| Sản phẩm phù hợp | Bảng tổng hợp theo ngày-cửa hàng và giao diện xem biến động |
| Điều cần xác nhận | Định nghĩa số đơn, quy tắc ngày so sánh, giờ sẵn sàng và khả năng truy tìm đơn chi tiết |

Không phải mọi yêu cầu đều phải dẫn đến dashboard. Một ứng dụng có thể cần bảng tra cứu, một nhà phân tích cần mô hình SQL dùng lại được, còn một đối tác cần tệp giao định kỳ theo cấu trúc đã thống nhất.

## 2. Xác định đầy đủ người tham gia

Người đưa ra yêu cầu đầu tiên chưa chắc là người dùng cuối hoặc người có quyền quyết định định nghĩa. Cần lập danh sách các nhóm liên quan theo trách nhiệm thực tế.

| Nhóm | Điều cần tìm hiểu | Đóng góp cho khảo sát |
| --- | --- | --- |
| Người dùng trực tiếp | Họ xem, truy vấn hoặc nhận dữ liệu bằng cách nào? | Công việc thực tế, độ chi tiết, giao diện, khó khăn hiện tại |
| Người hưởng lợi từ quyết định | Kết quả phân tích thay đổi hoạt động nào? | Giá trị mong đợi và hậu quả khi dữ liệu sai hoặc chậm |
| Chủ sở hữu nghiệp vụ | Ai chấp nhận định nghĩa và giải quyết xung đột? | Thẩm quyền quyết định chỉ số, phạm vi và ưu tiên |
| Chủ sở hữu nguồn | Dữ liệu được tạo và sửa như thế nào? | Khóa, lịch giao, ngữ nghĩa thay đổi, giới hạn của nguồn |
| Người vận hành | Ai phản ứng khi dữ liệu thiếu hoặc tác vụ lỗi? | Khả năng hỗ trợ, lịch trực, cơ chế phục hồi |
| Người phụ trách quyền và quản trị | Ai được truy cập loại dữ liệu nào? | Phạm vi cung cấp, quy tắc sử dụng, thời hạn lưu |
| Ứng dụng sử dụng dữ liệu | Hệ thống nào đọc kết quả tự động? | Giao diện, hợp đồng cấu trúc, tính tương thích |

Không cần biến mọi nhóm thành một cuộc phỏng vấn dài. Có thể khảo sát sâu người dùng đại diện, rồi xác minh các điểm thuộc thẩm quyền của từng bên.

### 2.1. Khảo sát hành vi thực tế thay vì chỉ hỏi sở thích

Những câu hỏi như “anh/chị có muốn dữ liệu nhanh hơn không?” gần như luôn nhận được câu trả lời có. Câu hỏi hữu ích hơn là: “Nếu số liệu chỉ sẵn sàng sau 10 giờ, quyết định nào bị chậm và hậu quả là gì?”

Quan sát một lần người dùng làm công việc thật thường phát hiện nhiều thông tin hơn việc yêu cầu họ liệt kê tính năng. Hãy chú ý:

- Họ mở những báo cáo hoặc tệp nào?
- Họ phải ghép dữ liệu từ nhiều nguồn ở bước nào?
- Họ tự sửa hoặc loại bản ghi theo quy tắc nào?
- Họ dùng dữ liệu nào để kiểm tra lại khi không tin kết quả?
- Ai nhận kết quả cuối cùng và phản hồi theo cách nào?

Một cột được sửa thủ công trong bảng tính có thể đang chứa quy tắc nghiệp vụ chưa được ghi lại. Một tệp được gửi qua nhiều nhóm có thể cho thấy nhu cầu chia sẻ dữ liệu chưa được đáp ứng trong hệ thống chính.

### 2.2. Không bỏ qua người dùng gián tiếp

Một nhà phân tích có thể là người truy vấn dữ liệu, nhưng quản lý cửa hàng mới là người hành động. Nếu chỉ hỏi nhà phân tích, nhóm có thể biết cấu trúc bảng mong muốn mà chưa biết độ mới hoặc cách trình bày nào giúp ra quyết định.

Tương tự, nếu đích là ứng dụng, cần tìm người chịu trách nhiệm cho hành vi của ứng dụng. Yêu cầu “có API” chưa giải thích được ứng dụng xử lý kết quả thiếu, dữ liệu cũ hoặc thay đổi cấu trúc như thế nào.

## 3. Chuẩn bị khảo sát bằng bằng chứng hiện có

Trước buổi trao đổi, nên đề nghị xem những hiện vật đang được dùng trong công việc, nếu có quyền tiếp cận:

- Báo cáo, truy vấn hoặc tệp xuất đang được sử dụng.
- Quy trình tạo và kiểm tra số liệu.
- Mô tả chỉ số hoặc thuật ngữ nghiệp vụ.
- Lịch ra quyết định và lịch nhận dữ liệu.
- Ví dụ sự cố, kết quả sai hoặc thao tác thủ công tốn thời gian.
- Danh sách nguồn và đầu mối có thể xác minh dữ liệu.

Không mặc định báo cáo hiện tại là đúng. Nó là bằng chứng về cách làm đang tồn tại và là điểm khởi đầu để hỏi tại sao. Khi hai báo cáo cùng tên nhưng khác số, cần tìm sự khác nhau về định nghĩa, phạm vi, thời điểm hoặc chất lượng dữ liệu.

Nên ghi rõ đâu là **bằng chứng đã kiểm tra**, đâu là **phát biểu của người được hỏi**, đâu là **giả định kỹ thuật** và đâu là **quyết định đã được chấp nhận**. Sự phân biệt này tránh việc một nhận xét trong buổi họp vô tình trở thành cam kết của cả nền tảng.

## 4. Bộ câu hỏi phỏng vấn theo mục đích

Có thể điều chỉnh bảng dưới đây cho từng buổi khảo sát. Mỗi câu hỏi cần giúp đưa ra một quyết định thiết kế hoặc làm rõ một điều kiện nghiệm thu.

| Nhóm câu hỏi | Câu hỏi mẫu | Điều cần ghi lại |
| --- | --- | --- |
| Mục đích | Sau khi có số liệu, anh/chị sẽ làm gì khác hiện nay? | Hành động, người quyết định, giá trị mong đợi |
| Thời điểm | Quyết định được đưa ra lúc nào và với tần suất nào? | Lịch sử dụng, hạn sẵn sàng |
| Độ trễ | Nếu dữ liệu chậm một giờ hoặc một ngày thì điều gì xảy ra? | Độ mới cần thiết và mức ảnh hưởng |
| Ngữ nghĩa | Một “đơn hợp lệ” được xác định như thế nào? | Quy tắc bao gồm, loại trừ, chủ sở hữu định nghĩa |
| Mức chi tiết | Có cần xem từng đơn hay chỉ tổng theo cửa hàng? | Grain, khả năng truy tìm chi tiết |
| Lịch sử | Cần so sánh bao nhiêu tháng, có cần xem lại số đã công bố không? | Phạm vi lịch sử, phiên bản và quy tắc điều chỉnh |
| Nguồn | Dữ liệu nào được coi là nguồn tham chiếu cho mỗi thông tin? | Nguồn ưu tiên, khóa kết nối, bên xác minh |
| Chất lượng | Khi thiếu hoặc sai dữ liệu, quyết định nào bị ảnh hưởng? | Quy tắc quan trọng, mức chấp nhận, hành vi khi lỗi |
| Tiêu thụ | Người dùng dùng SQL, BI, API hay tệp? | Giao diện, kỹ năng, công cụ đang dùng |
| Truy cập | Ai cần xem dữ liệu chi tiết và ai chỉ cần tổng hợp? | Nhóm quyền và phạm vi dữ liệu |
| Nghiệm thu | Dùng ví dụ nào để xác nhận kết quả đúng? | Bộ dữ liệu mẫu, kết quả kỳ vọng, người chấp nhận |
| Ưu tiên | Nếu chỉ làm được một phần trong đợt đầu, phần nào tạo giá trị trước? | Phạm vi tối thiểu có ích và phần có thể hoãn |

Tránh hỏi tất cả như một bảng kiểm máy móc. Bắt đầu từ một công việc cụ thể, theo dõi dòng dữ liệu và đào sâu những điểm đang có nhiều giả định.

## 5. Mô tả trường hợp phân tích bằng một mẫu thống nhất

Một trường hợp phân tích mô tả cách người dùng sử dụng dữ liệu để đạt một kết quả. Nó cần cụ thể hơn tên chủ đề như “phân tích bán hàng”.

Mẫu ngắn có thể dùng:

> Khi **[tình huống hoặc thời điểm]**, **[người dùng]** cần **[câu hỏi hoặc khả năng phân tích]** để **[quyết định hoặc hành động]**. Kết quả phải có **[phạm vi, độ chi tiết, độ mới]**, được cung cấp qua **[giao diện]** và được chấp nhận bằng **[tiêu chí kiểm tra]**.

Ví dụ:

> Trước cuộc họp kinh doanh lúc 08:30 mỗi ngày, trưởng vùng cần so sánh số đơn được thanh toán của ngày hôm trước theo cửa hàng để chọn nơi cần điều tra. Dữ liệu phải có thể truy đến đơn hàng theo quyền được cấp, có định nghĩa trạng thái và ngày nghiệp vụ thống nhất, được cung cấp qua dashboard dựa trên bảng tổng hợp đã kiểm tra.

Từ mô tả này còn phải làm rõ giờ công bố, thời điểm chốt dữ liệu, ngày so sánh và cách điều chỉnh khi trạng thái đơn thay đổi. Mẫu giúp phát hiện câu hỏi còn mở, không thay thế các quyết định đó.

### 5.1. Phân biệt câu hỏi phân tích với tính năng giao diện

| Câu hỏi phân tích | Tính năng có thể hỗ trợ | Yêu cầu dữ liệu cần xác minh |
| --- | --- | --- |
| Cửa hàng nào giảm số đơn nhiều nhất? | Bảng xếp hạng, bộ lọc vùng | Chỉ số, kỳ so sánh, ánh xạ cửa hàng-vùng |
| Nhóm sản phẩm nào đóng góp vào biến động? | Đi sâu theo danh mục | Chi tiết dòng hàng, lịch sử danh mục nếu cần |
| Biến động có do thiếu dữ liệu không? | Trạng thái cập nhật và cảnh báo | Độ đầy đủ, thời điểm dữ liệu nguồn được phản ánh |
| Đơn nào tạo ra chênh lệch? | Truy tìm chi tiết | Khóa đơn, quyền xem, lineage hoặc quan hệ truy vết |

Không phải mọi câu hỏi đều cần được giải quyết trong phiên bản đầu. Tuy nhiên, cần biết câu hỏi nào là điều kiện để sản phẩm có ích và câu hỏi nào là khả năng mở rộng sau này.

## 6. Chuyển câu hỏi thành yêu cầu dữ liệu

### 6.1. Xác định grain trước khi chọn bảng

Grain là ý nghĩa của một dòng. Cần xác định cả grain đầu vào lẫn đầu ra:

- Một dòng cho mỗi thay đổi trạng thái đơn hàng.
- Một dòng cho mỗi đơn hàng hiện hành.
- Một dòng cho mỗi dòng sản phẩm trong đơn.
- Một dòng cho mỗi ngày-cửa hàng.

Những bảng này không thay thế lẫn nhau. Nếu cần số đơn, dữ liệu mức dòng hàng phải được tổng hợp theo khóa đơn phù hợp. Nếu chỉ giữ tổng theo ngày, sản phẩm có thể không đáp ứng nhu cầu truy tìm từng đơn.

### 6.2. Làm rõ chỉ số và chiều phân tích

Mỗi chỉ số nên được mô tả bằng:

- Tên và mục đích.
- Công thức hoặc quy tắc tính.
- Đối tượng được đếm hoặc cộng.
- Điều kiện bao gồm và loại trừ.
- Đơn vị, quy ước thời gian và dữ liệu tham chiếu.
- Chủ sở hữu có quyền chấp nhận định nghĩa.

Chiều phân tích cũng cần ngữ nghĩa rõ. “Vùng” có thể là vùng hiện tại của cửa hàng hoặc vùng tại thời điểm đơn được tạo. Nếu cửa hàng chuyển vùng, hai cách này có thể cho kết quả lịch sử khác nhau. Yêu cầu phải xác định cách hiểu cần dùng thay vì để mô hình kỹ thuật chọn ngầm.

### 6.3. Khảo sát thời gian theo nhiều chiều

Các câu hỏi cần tách riêng gồm:

- Sự kiện được tính vào ngày nào theo nghiệp vụ?
- Nguồn tạo hoặc ghi nhận thay đổi lúc nào?
- Nền tảng nhận thay đổi lúc nào?
- Kết quả được công bố lúc nào?
- Người dùng cần xem kết quả lúc nào?

“Dữ liệu ngày hôm qua” chưa đủ rõ khi hệ thống có nhiều múi giờ hoặc cập nhật đến muộn. Nên dùng khoảng thời gian với điểm đầu và điểm cuối xác định, thay vì ngầm hiểu theo thời gian máy chủ.

### 6.4. Ghi nhận yêu cầu xử lý thay đổi

Hãy hỏi trực tiếp về bản ghi được sửa, xóa, gửi lại hoặc đến muộn. Với báo cáo lịch sử, cần xác định kết quả cũ có được tính lại không, trong phạm vi nào và người dùng có cần xem phiên bản đã công bố trước đó không.

Nếu người dùng yêu cầu vừa “số liệu đã chốt không đổi” vừa “luôn phản ánh trạng thái mới nhất”, có thể cần hai cách nhìn hoặc hai sản phẩm với định nghĩa riêng. Đây là vấn đề cần quyết định về sử dụng dữ liệu, không chỉ là lựa chọn chế độ cập nhật bảng.

## 7. Xác định sản phẩm dữ liệu cần cung cấp

Một sản phẩm dữ liệu có thể là tập dữ liệu, mô hình, chỉ số hoặc giao diện được duy trì để phục vụ người dùng xác định. Nó cần có nội dung, cách sử dụng, người chịu trách nhiệm và điều kiện vận hành rõ ràng. Không phải mọi bảng trung gian đều cần được công bố như một sản phẩm độc lập.

| Dạng sản phẩm | Phù hợp với nhu cầu | Những điều cần khảo sát |
| --- | --- | --- |
| Bảng hoặc view SQL | Phân tích linh hoạt, kết hợp dữ liệu | Grain, schema, quyền, khả năng truy vấn |
| Data mart hoặc mô hình nghiệp vụ | Dùng lại các thực thể và quy tắc phân tích | Định nghĩa, quan hệ, lịch sử, phụ thuộc |
| Lớp chỉ số hoặc lớp ngữ nghĩa | Dùng chung cách tính qua nhiều báo cáo | Công thức, chiều phân tích, đơn vị, phiên bản |
| Dashboard | Theo dõi và hỗ trợ quyết định định kỳ | Câu hỏi cần trả lời, bộ lọc, trạng thái cập nhật |
| API hoặc bảng phục vụ ứng dụng | Tiêu thụ tự động với giao diện ổn định | Cấu trúc phản hồi, độ trễ, giới hạn, hành vi khi thiếu dữ liệu |
| Tệp giao định kỳ | Trao đổi theo đợt với bên nhận xác định | Định dạng, lịch giao, mã hóa, cách xác nhận đủ dữ liệu |
| Bộ dữ liệu cho mô hình học máy | Huấn luyện, đánh giá hoặc tạo đặc trưng | Thời điểm có hiệu lực, nhãn, lịch sử, nguy cơ dùng thông tin tương lai |

Một trường hợp phân tích có thể cần nhiều sản phẩm: bảng chi tiết, bảng tổng hợp và dashboard. Ngược lại, một bảng đơn hàng chuẩn hóa có thể phục vụ nhiều trường hợp phân tích. Nên tìm phần có thể dùng lại, đồng thời tránh tạo một sản phẩm quá tổng quát khiến không người dùng nào sử dụng thuận tiện.

### 7.1. Ghi nhận hợp đồng đầu ra ban đầu

Ở giai đoạn khảo sát, hợp đồng đầu ra có thể còn là tài liệu, nhưng nên bao gồm:

1. Mã và tên sản phẩm, mục đích, nhóm sử dụng.
2. Grain, khóa, trường dữ liệu và định nghĩa quan trọng.
3. Giao diện cung cấp và cách tìm tài liệu.
4. Phạm vi lịch sử, quy tắc thời gian và thay đổi.
5. Độ mới hoặc hạn công bố, cùng cách biểu thị khi chưa đủ dữ liệu.
6. Kiểm tra chất lượng và điều kiện chấp nhận.
7. Chủ sở hữu, đầu mối hỗ trợ và quyền truy cập.
8. Những phụ thuộc, giới hạn và giả định chưa được xác nhận.

Các thông tin này tạo đầu vào cho thiết kế kỹ thuật sau đó. Chúng chưa đòi hỏi phải chốt ngay định dạng bảng, bộ máy tính toán hoặc công cụ điều phối.

## 8. Chuyển phát biểu mơ hồ thành yêu cầu kiểm chứng được

| Phát biểu ban đầu | Điều cần hỏi thêm | Dạng yêu cầu sau khi thống nhất |
| --- | --- | --- |
| Dữ liệu phải thời gian thực | Quyết định nào cần nhanh, đo từ đâu đến đâu? | Xác định độ trễ đầu cuối, cửa sổ đo và hành vi khi chậm |
| Báo cáo phải nhanh | Truy vấn nào, phạm vi lọc nào, bao nhiêu người dùng? | Xác định tình huống sử dụng đại diện và ngưỡng thời gian phản hồi |
| Dữ liệu phải chính xác | Chính xác theo định nghĩa và nguồn tham chiếu nào? | Có quy tắc, ví dụ kiểm tra, cách đối soát và người chấp nhận |
| Cần toàn bộ lịch sử | Dùng để so sánh điều gì và trong bao lâu? | Phạm vi lịch sử cho từng sản phẩm cùng yêu cầu phiên bản |
| Ai cũng cần xem | Ai, ở cấp tổng hợp hay chi tiết? | Nhóm quyền và phạm vi dữ liệu cụ thể |
| Không được mất dữ liệu | Loại dữ liệu nào, nguồn có thể đọc lại bao lâu? | Điều kiện đầy đủ, cơ chế phát hiện và giới hạn phục hồi cần thiết |

Các giá trị như “năm phút”, “24 tháng” hoặc “08:00” chỉ nên được chốt khi có lý do nghiệp vụ và kiểm tra tính khả thi. Không biến số minh họa trong tài liệu thành một tiêu chuẩn mặc định cho mọi sản phẩm.

## 9. Ví dụ khảo sát một chuỗi bán lẻ

Tình huống sau là giả định phục vụ học tập. Doanh nghiệp có 25 cửa hàng và muốn thay một số báo cáo được ghép thủ công. Sau khảo sát ban đầu, nhóm ghi nhận ba nhu cầu:

| Mã trường hợp | Người sử dụng | Quyết định cần hỗ trợ | Sản phẩm dự kiến | Mức sẵn sàng ban đầu |
| --- | --- | --- | --- | --- |
| U01 | Trưởng vùng | Chọn cửa hàng cần điều tra biến động số đơn vào cuộc họp sáng | Bảng ngày-cửa hàng, dashboard, truy tìm đơn theo quyền | Có nguồn đơn hàng, cần chốt quy tắc thời gian |
| U02 | Nhóm vận hành cửa hàng | Phát hiện trạng thái tồn kho bất thường để kiểm tra | Bảng trạng thái và cảnh báo | Chưa thống nhất định nghĩa bất thường, cần khảo sát nguồn tồn kho |
| U03 | Nhóm phân tích ngành hàng | So sánh hiệu quả nhóm sản phẩm theo kỳ | Mô hình phân tích dùng lại được | Có dữ liệu bán, thiếu xác nhận dữ liệu giá vốn và lịch sử danh mục |

U02 và U03 không nên được coi là yêu cầu hoàn chỉnh chỉ vì đã có tên sản phẩm. Có thể tiếp tục khảo sát song song, còn U01 là ứng viên cho phạm vi đầu vì có nhu cầu cụ thể và nguồn gần sẵn sàng hơn.

### 9.1. Làm rõ U01

Sau một vòng thống nhất, nhóm chấp nhận các quy ước minh họa sau:

- Mỗi đơn có một `order_id` duy nhất trong phạm vi dữ liệu sản phẩm.
- Ngày nghiệp vụ là ngày tạo đơn theo `Asia/Ho_Chi_Minh`.
- Với mỗi đơn, trạng thái được chọn theo phiên bản nguồn mới nhất có hiệu lực không muộn hơn thời điểm chốt đã định.
- `paid_order_count` là số đơn có trạng thái được chọn là `PAID`.
- Đơn có trạng thái được chọn là `CANCELLED` không được tính.
- Bảng tổng hợp có một dòng cho mỗi ngày nghiệp vụ và cửa hàng.
- Việc ánh xạ cửa hàng-vùng dùng quan hệ có hiệu lực tại ngày tạo đơn.

Việc chấp nhận định nghĩa không tự chứng minh nguồn đáp ứng được. Nhóm nguồn còn phải xác nhận có phiên bản, thời điểm có hiệu lực và lịch sử ánh xạ cần thiết. Nếu thiếu, cần điều chỉnh thiết kế hoặc thương lượng lại yêu cầu.

### 9.2. Ghi yêu cầu có mã để truy vết

| Mã yêu cầu | Nội dung | Người chấp nhận | Cách kiểm tra |
| --- | --- | --- | --- |
| R01 | Bảng có grain ngày nghiệp vụ-cửa hàng và không trùng khóa ở grain này | Chủ sở hữu sản phẩm | Kiểm tra khóa trên đầu ra |
| R02 | `paid_order_count` tuân theo định nghĩa trạng thái và thời điểm chốt | Chủ sở hữu nghiệp vụ | Bộ dữ liệu kiểm tra và đối soát |
| R03 | Kết quả được công bố trước 08:00 hằng ngày cho cuộc họp 08:30 | Chủ sở hữu sản phẩm và vận hành | Theo dõi thời điểm công bố và điều kiện đầu vào |
| R04 | Người dùng được cấp quyền có thể truy từ tổng hợp đến danh sách đơn liên quan | Chủ sở hữu nghiệp vụ | Kịch bản sử dụng và kiểm tra quyền |
| R05 | Đầu ra biểu thị rõ ngày nghiệp vụ, thời điểm chốt và lần cập nhật | Chủ sở hữu sản phẩm | Kiểm tra metadata và giao diện |
| R06 | Thay đổi đến muộn được xử lý theo phạm vi và quy trình đã thống nhất | Chủ sở hữu sản phẩm | Kịch bản dữ liệu đến muộn và chạy lại |

R03 còn cần một thỏa thuận với nguồn. Ví dụ, nguồn phải cung cấp đủ dữ liệu cho thời điểm chốt trước một hạn nhất định để nền tảng có thời gian xử lý. Phải ghi rõ cách xác nhận “đủ” và hành vi nếu nguồn chậm; không chỉ theo dõi trạng thái tác vụ kỹ thuật.

### 9.3. Làm rõ giờ chốt và dữ liệu đến muộn

Giả sử các bên thống nhất thời điểm chốt là 07:00 ngày D, còn báo cáo cần công bố trước 08:00 ngày D. Báo cáo cho ngày D-1 xét các đơn được tạo trong khoảng từ 00:00 ngày D-1, bao gồm điểm đầu, đến 00:00 ngày D, không bao gồm điểm cuối, theo múi giờ nghiệp vụ.

Để dùng quy tắc này, nguồn cần hỗ trợ cách xác định thay đổi có hiệu lực trước hoặc tại thời điểm chốt và xác nhận mức độ đầy đủ tương ứng. Nếu không có khả năng đó, không nên mô tả báo cáo như một ảnh chụp đầy đủ tại 07:00.

Giả sử sản phẩm dự kiến tái tính 30 ngày nghiệp vụ gần nhất trong mỗi đợt công bố. Đây là một lựa chọn giả định cần được chủ sở hữu chấp nhận và kiểm tra với đặc điểm dữ liệu nguồn. Cần quy trình riêng cho thay đổi cũ hơn 30 ngày; không được âm thầm bỏ qua chỉ vì ngoài cửa sổ tự động.

Các câu hỏi cần chốt gồm:

- Thay đổi có hiệu lực sau 07:00 có được phản ánh trong đợt công bố kế tiếp không?
- Nếu thay đổi có hiệu lực trước 07:00 nhưng nền tảng nhận sau đó, báo cáo được sửa như thế nào?
- Người dùng có cần xem lại số đã được công bố tại một lần chốt trước không?
- Khi đầu vào chưa đầy đủ, công bố có bị dừng hay hiển thị một trạng thái chưa hoàn tất?

Đây là các điều kiện sử dụng quan trọng, không nên để đến khi xảy ra sự cố mới quyết định.

## 10. Thiết kế tiêu chí nghiệm thu bằng tình huống cụ thể

Tiêu chí nghiệm thu cần giải thích được đầu vào, điều kiện thực hiện và kết quả mong đợi. Không nên chỉ ghi “người dùng kiểm tra thấy đúng”.

### 10.1. Ví dụ kiểm tra quy tắc trạng thái

Giả sử tất cả các đơn dưới đây thuộc cùng một cửa hàng, có ngày tạo là 10/07/2026. Dữ liệu kiểm tra có đủ lịch sử cần thiết và được cung cấp đầy đủ cho từng thời điểm chốt.

| Đơn | Trạng thái trước đó | Thay đổi có hiệu lực | Thời điểm có hiệu lực |
| --- | --- | --- | --- |
| K01 | PAID | CANCELLED | 11/07/2026 06:30 |
| K02 | PAID | Không có thay đổi | Trạng thái PAID đã có trước thời điểm chốt |
| K03 | CREATED | PAID | 11/07/2026 07:30 |

Với thời điểm chốt 07:00 ngày 11/07:

- K01 bị loại vì đã hủy lúc 06:30.
- K02 được tính.
- K03 chưa được tính vì chỉ chuyển sang `PAID` lúc 07:30.
- `paid_order_count` của cửa hàng cho ngày 10/07 bằng 1.

Nếu lần công bố sau tái tính ngày 10/07 với thời điểm chốt muộn hơn 07:30, không có thay đổi nào khác và vẫn dùng định nghĩa hiện hành, kết quả sẽ bằng 2. Ví dụ này giúp chủ sở hữu nhận ra rằng một ngày nghiệp vụ có thể có nhiều giá trị theo từng thời điểm chốt.

### 10.2. Ví dụ tiêu chí về độ đầy đủ và quyền

- **Khi nguồn chưa xác nhận đủ dữ liệu:** hệ thống không được trình bày kết quả như một báo cáo hoàn tất. Cách dừng công bố hoặc hiển thị trạng thái phải theo phương án đã thống nhất.
- **Khi người dùng chỉ có quyền xem vùng A:** họ không nhận được dữ liệu chi tiết của vùng B qua các giao diện được sản phẩm cung cấp. Cần kiểm tra ở lớp thực thi quyền, không chỉ ẩn bộ lọc trên giao diện.
- **Khi tổng hợp có số đơn:** người dùng được cấp quyền có thể truy ra đúng tập đơn đóng góp vào kết quả theo cùng định nghĩa và thời điểm chốt.
- **Khi chạy lại cùng phạm vi và đầu vào:** kết quả không tăng thêm do nạp hoặc tổng hợp trùng.

Cần nêu rõ môi trường, dữ liệu mẫu, người thực hiện và bằng chứng nghiệm thu. Các kiểm tra dữ liệu, giao diện và vận hành có thể do những người khác nhau thực hiện nhưng cùng liên kết về mã yêu cầu.

## 11. Ghi nhận giả định và câu hỏi còn mở

Một hồ sơ yêu cầu đáng tin không che giấu phần chưa biết. Có thể dùng sổ theo dõi như sau:

| Mã | Loại | Nội dung | Người cần xác minh | Ảnh hưởng nếu sai |
| --- | --- | --- | --- | --- |
| A01 | Giả định | Khóa đơn duy nhất trong toàn bộ nguồn của sản phẩm | Nhóm nguồn | Cần đổi khóa, có thể ảnh hưởng nối và đếm |
| Q01 | Câu hỏi | Có truy được ánh xạ cửa hàng-vùng theo thời gian không? | Chủ sở hữu danh mục | Có thể không đáp ứng đúng phân tích lịch sử |
| Q02 | Câu hỏi | Nguồn xác nhận dữ liệu đầy đủ theo cách nào? | Nhóm nguồn và DE | Chưa thể cam kết báo cáo hoàn tất tại giờ chốt |
| D01 | Quyết định | Dùng ngày tạo đơn theo múi giờ nghiệp vụ | Chủ sở hữu nghiệp vụ | Chi phối mô hình và đối soát |
| Q03 | Câu hỏi | Người dùng có cần xem số của lần công bố cũ không? | Người dùng và chủ sở hữu | Có thể cần lưu phiên bản đầu ra |

Mỗi mục còn mở cần có đầu mối và thời hạn phù hợp với kế hoạch. Nếu một câu hỏi có thể thay đổi grain, định nghĩa hoặc tính khả thi, nó phải được giải quyết trước khi xem yêu cầu tương ứng là sẵn sàng để triển khai.

## 12. Ưu tiên phạm vi theo giá trị và mức sẵn sàng

Không nên ưu tiên chỉ theo mức độ lớn tiếng của bên yêu cầu hoặc công nghệ nhóm muốn thử. Có thể so sánh các trường hợp phân tích bằng những tiêu chí chung:

- Giá trị của quyết định hoặc công việc được hỗ trợ.
- Tần suất sử dụng và số nhóm được hưởng lợi.
- Hậu quả khi không có, sai hoặc chậm dữ liệu.
- Mức rõ ràng của định nghĩa và người chịu trách nhiệm.
- Khả năng tiếp cận nguồn cùng chất lượng cần thiết.
- Phụ thuộc vào hệ thống hoặc sản phẩm khác.
- Nỗ lực xây dựng và vận hành dự kiến.
- Khả năng tạo thành phần dùng lại cho nhu cầu tiếp theo.

Có thể dùng đánh giá thấp-vừa-cao kèm lý do khi chưa đủ dữ liệu định lượng. Nếu dùng điểm có trọng số, cần thống nhất cách chấm và không coi tổng điểm là sự thật khách quan.

Với ví dụ chuỗi bán lẻ, U01 có thể được chọn trước vì quyết định rõ và nguồn đơn hàng đã có đầu mối. U02 cần tiếp tục khảo sát định nghĩa bất thường; U03 cần làm rõ dữ liệu chi phí và danh mục. Việc chưa triển khai ngay không có nghĩa là hai nhu cầu sau ít giá trị hơn; chúng có phụ thuộc chưa được giải quyết.

Một phạm vi đầu tiên có ích cho U01 có thể chỉ gồm số đơn theo ngày-cửa hàng, metadata cập nhật và khả năng truy tìm đơn. Không cần đưa ngay mọi chỉ số tài chính hoặc cảnh báo tồn kho vào cùng sản phẩm.

## 13. Đầu ra khảo sát và bàn giao cho thiết kế

Một bộ đầu ra gọn nhưng đủ dùng nên có:

1. Bản đồ người dùng, chủ sở hữu, nhóm nguồn và đầu mối vận hành.
2. Danh sách trường hợp phân tích có mã, mục đích và mức ưu tiên.
3. Danh mục sản phẩm dữ liệu dự kiến cùng nhóm sử dụng.
4. Định nghĩa grain, chỉ số, chiều phân tích và quy ước thời gian quan trọng.
5. Yêu cầu cung cấp, độ mới, lịch sử, chất lượng, quyền và trạng thái khi lỗi.
6. Giả định, quyết định và câu hỏi còn mở có người phụ trách.
7. Tiêu chí nghiệm thu, ví dụ kiểm tra và người có quyền chấp nhận.
8. Liên kết từ nhu cầu đến sản phẩm và yêu cầu để theo dõi thay đổi.

Một chuỗi truy vết có thể biểu diễn ngắn gọn:

```text
U01: chọn cửa hàng cần điều tra
    -> P01: bảng tổng hợp ngày-cửa hàng
        -> R01: grain và khóa
        -> R02: định nghĩa số đơn
        -> R03: hạn công bố
        -> T01: kiểm tra trạng thái tại thời điểm chốt
    -> P02: dashboard cuộc họp sáng
        -> R04: truy tìm chi tiết theo quyền
        -> R05: hiển thị trạng thái cập nhật
```

Các mã không phải mục đích tự thân. Chúng giúp biết một thay đổi định nghĩa ảnh hưởng đến sản phẩm và kiểm tra nào, tránh tình trạng sửa mô hình nhưng tài liệu hoặc dashboard vẫn dùng quy tắc cũ.

Ở bước thiết kế tiếp theo, DE dùng các yêu cầu này để chọn cách thu thập, lưu trữ và điều phối; AE thiết kế mô hình và lớp chỉ số; các thực hành DataOps đưa kiểm tra và thay đổi vào quy trình vận hành; cơ chế quản trị xác nhận trách nhiệm cùng quyền sử dụng. dbt, Spark, kho dữ liệu hay lakehouse được lựa chọn để hiện thực hóa yêu cầu cụ thể.

## 14. Những lỗi khảo sát cần tránh

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ hỏi người đặt yêu cầu | Bỏ qua người sử dụng hoặc người có thẩm quyền định nghĩa | Xác định vai trò và kiểm tra với người đại diện |
| Ghi nguyên tên giải pháp thành yêu cầu | Chọn kiến trúc trước khi rõ bài toán | Hỏi quyết định, dữ liệu và tiêu chí kết quả |
| Dùng từ “nhanh”, “đúng”, “toàn bộ” không giải thích | Khó thiết kế và nghiệm thu | Bổ sung phạm vi, cách đo, ví dụ và giới hạn |
| Không chốt grain và ngữ nghĩa thời gian | Sai phép nối, đếm trùng, lệch ngày | Viết định nghĩa cùng bộ dữ liệu nhỏ |
| Giả định nguồn có mọi trường cần thiết | Thiết kế không khả thi hoặc phải làm lại | Xác minh với chủ sở hữu nguồn trước cam kết |
| Gộp mọi nhu cầu vào một sản phẩm | Phạm vi quá lớn, khó sử dụng và vận hành | Tách theo trường hợp phân tích, tìm phần dùng chung |
| Chỉ nghiệm thu giao diện | Không phát hiện lỗi dữ liệu và quyền | Kiểm tra cả ngữ nghĩa, đầu ra, truy cập và vận hành |
| Không ghi phần chưa biết | Giả định trở thành cam kết ngầm | Theo dõi câu hỏi, người xác minh và tác động |

## 15. Bài tập vận dụng

Một nhóm yêu cầu: “Xây một dashboard thời gian thực để tất cả quản lý theo dõi doanh số và tồn kho, giữ toàn bộ lịch sử, số liệu phải chính xác.” Hiện họ dùng hai tệp khác nhau, một tệp cập nhật mỗi sáng và một tệp được xuất khi cần.

Hãy thực hiện các bước sau:

1. Xác định ít nhất bốn nhóm liên quan cần khảo sát và vai trò của họ.
2. Viết hai trường hợp phân tích có hành động cụ thể, thay vì chỉ ghi tên dashboard.
3. Chọn năm câu hỏi cần làm rõ trước khi thiết kế.
4. Đề xuất những sản phẩm dữ liệu có thể dùng lại giữa hai trường hợp.
5. Viết một tiêu chí nghiệm thu về ngữ nghĩa và một tiêu chí về thời điểm cung cấp.
6. Ghi một giả định về nguồn cùng ảnh hưởng nếu giả định sai.

**Gợi ý tự đối chiếu:** câu trả lời cần phân biệt mục đích của quản lý kinh doanh và vận hành tồn kho, xác định chủ sở hữu định nghĩa, hỏi rõ “thời gian thực” hỗ trợ hành động nào và xác minh dữ liệu nguồn có đáp ứng được không. Hai tệp hiện tại là bằng chứng cần điều tra, không tự chứng minh cùng một nguồn hoặc cùng cách tính. Tiêu chí nghiệm thu tốt phải có tình huống, phạm vi và kết quả có thể kiểm tra; giả định quan trọng phải có người chịu trách nhiệm xác minh trước khi biến thành cam kết triển khai.
