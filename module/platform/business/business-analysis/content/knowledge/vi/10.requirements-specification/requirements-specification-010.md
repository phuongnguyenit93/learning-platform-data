# Chuyển yêu cầu nghiệp vụ sang SRS và xác định nội dung cần dẫn chiếu

“Giảm thời gian chờ phiếu chi” giải thích kết quả tổ chức muốn đạt, nhưng chưa cho nhóm phát triển biết phần mềm phải kiểm tra gì, khi nào trả lại hoặc dữ liệu nào cần ghi. Ngược lại, chép mọi quy trình, chính sách và quyết định vào một tài liệu lớn có thể tạo nhiều bản của cùng quy tắc và làm chúng lệch nhau khi thay đổi. BA cần chuyển nhu cầu thành yêu cầu phần mềm có thể kiểm chứng, đồng thời dẫn chiếu những nguồn được quản lý rõ.

Bài học thuộc chương **Viết và đặc tả yêu cầu** của module **BUSINESS_ANALYSIS**. SRS ở đây là **Software Requirements Specification**, bản đặc tả yêu cầu phần mềm. Tài liệu có thể kết hợp văn bản, bảng, BPMN, DMN, mô hình dữ liệu và liên kết; cấu trúc phải phục vụ việc hiểu, xây dựng và kiểm chứng trong phạm vi đã thống nhất.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt mục tiêu nghiệp vụ với hành vi, dữ liệu, giao diện và chất lượng cần có ở phần mềm.
- Phân bổ nhu cầu cho phần mềm, con người, quy trình và hoạt động chuyển đổi.
- Viết một phần SRS từ quy tắc có nguồn mà không tự thêm chính sách.
- Chọn nội dung viết trực tiếp và nội dung dẫn chiếu, với phiên bản và phạm vi rõ.
- Giữ liên kết giữa nguồn nghiệp vụ, yêu cầu phần mềm và bằng chứng chấp nhận.

## 2. SRS giữ vai trò gì trong bộ thông tin BA?

SRS mô tả những yêu cầu phần mềm phải đáp ứng trong phạm vi cụ thể, gồm hành vi cùng các điều kiện về dữ liệu, tương tác, chất lượng hoặc giới hạn liên quan. Nó tạo căn cứ cho thiết kế, xây dựng, kiểm chứng và quản lý thay đổi.

NASA Software Engineering Handbook mô tả SRS gắn với yêu cầu chức năng, dữ liệu, giao diện, trạng thái, hiệu năng/chất lượng và truy vết; thông tin có thể được tổ chức cùng những tài liệu hỗ trợ được dẫn chiếu. Bài học dùng nguyên tắc này để xây một cấu trúc thực hành cho hệ thống nghiệp vụ, không áp dụng nguyên bộ yêu cầu ngành của NASA cho bài. [Nguồn: NASA – Software Requirements Specification](https://swehb.nasa.gov/spaces/SWEHBVD/pages/140640605/SRS%2B-%2BSoftware%2BRequirements%2BSpecification).

### 2.1. Không phải mọi nội dung nghiệp vụ trở thành chức năng

| Nội dung đầu vào | Cách sử dụng khi lập SRS | Phần khác cần giữ |
|---|---|---|
| Muốn giảm chờ và sai cấp. | Nêu mục đích; dẫn đến hành vi, dữ liệu và cách quan sát cần có. | Mục tiêu, đường cơ sở và đánh giá giá trị vẫn cần người sở hữu kết quả. |
| Quy tắc chọn cấp. | Đặc tả phần mềm áp dụng quy tắc ở điểm nào, đầu vào và kết quả gì. | Nguồn quy tắc, hiệu lực và thẩm quyền thay đổi. |
| Nhân viên kiểm tra chứng từ. | Làm rõ cách phần mềm hỗ trợ nhận, lưu và dùng kết quả kiểm tra. | Trách nhiệm và tiêu chí kiểm tra do nghiệp vụ xác nhận. |
| Hướng dẫn nhóm hiện tại dùng cách mới. | Có thể phát sinh yêu cầu về khả năng hỗ trợ hoặc nội dung phần mềm liên quan. | Điều kiện sẵn sàng chuyển đổi và hoạt động đào tạo không tự thành chức năng. |
| Chọn phương án CRM. | Là bối cảnh/phạm vi nếu đã quyết định; cần yêu cầu đáp ứng công việc. | Fit–Gap và quyết định lựa chọn có căn cứ riêng. |
| Đối soát sự kiện với đối tác. | Đặc tả dữ liệu, hành vi và tương tác thuộc phần mềm. | Trách nhiệm vận hành và quyền quyết định khôi phục hai bên. |

“Phần mềm phải giảm chờ 50%” chưa đủ là yêu cầu chức năng và còn cần bằng chứng về khả năng đạt. Phần mềm có thể hỗ trợ xử lý đúng và ghi sự kiện; kết quả chờ còn chịu ảnh hưởng con người, lượng công việc và cách vận hành.

### 2.2. Đặc tả khác thiết kế triển khai

Yêu cầu xác định kết quả cần có, điều kiện và bằng chứng. Thiết kế chọn cách thực hiện: cấu trúc thành phần, thuật toán cụ thể, bảng vật lý, công nghệ hoặc cơ chế tích hợp. Nếu đã có giới hạn thiết kế được quyết định, SRS cần ghi nguồn và phạm vi; không biến sở thích của người soạn thành ràng buộc kỹ thuật.

Ví dụ, cần truy lại lần chọn cấp đầu không bắt buộc phải có một bảng tên cố định do BA tự đặt. Phải làm rõ thông tin và tính chất cần giữ, rồi phối hợp kỹ thuật chọn phương án đáp ứng.

## 3. Chuyển từ nghiệp vụ sang phần mềm theo từng bước

### Bước 1: Làm rõ mục tiêu, phạm vi và bên liên quan

Ghi đoạn quy trình đang thay đổi, các vai trò, hệ thống và phần chưa đưa vào. Xác định người sở hữu nội dung, người giải thích, người quyết định và người nghiệm thu. Tên chức danh tự nó chưa chứng minh mọi quyền.

### Bước 2: Xác định phần được giao cho phần mềm

Với từng hoạt động nghiệp vụ, hỏi phần mềm tự kiểm tra, hỗ trợ người kiểm tra, nhận kết quả từ hệ thống khác hay chỉ ghi nhận? Cần đầu vào nào đủ tin cậy, ai xác nhận và khi nào?

Không tự chuyển một quyết định nghiệp vụ thành tự động chỉ vì có thể viết điều kiện. Ví dụ, cờ chứng từ đủ có thể là đầu vào của định tuyến, nhưng tiêu chí và quyền tạo cờ đó phải được làm rõ.

### Bước 3: Viết hành vi theo điều kiện và ngoại lệ

Nêu kích hoạt, đầu vào, kiểm tra, kết quả và điều chưa được phát sinh. Tách các hành vi có điều kiện hoặc bằng chứng khác nhau, giữ liên kết với thứ tự quy trình và bảng quyết định.

### Bước 4: Bổ sung thông tin cần thực thi và đối chiếu

Làm rõ mã, trạng thái, sự kiện, nguồn và thời điểm. Yêu cầu giao diện nói dữ liệu nào được trao đổi, ai chịu trách nhiệm và kết quả khi bất thường. Chưa có hợp đồng thì ghi phần cần xác nhận; không tự sáng tác endpoint hoặc mã lỗi như thể đối tác đã cam kết.

### Bước 5: Làm rõ chất lượng và ràng buộc có căn cứ

“Nhanh”, “an toàn”, “dễ dùng” cần được diễn đạt theo bối cảnh và phép đánh giá. Không đặt số chỉ để có vẻ đo được. Nếu chưa đủ thông tin, ghi câu hỏi, tác động và mốc trước cam kết chất lượng.

### Bước 6: Gắn nguồn và cách kiểm chứng

Mỗi yêu cầu cần mã, lý do, nguồn, chủ sở hữu, trạng thái và tiêu chí hoặc phương pháp kiểm chứng phù hợp. Có thể dùng bảng truy vết, tránh sao chép toàn bộ nguồn vào mỗi dòng.

### Bước 7: Kiểm tra cả tập

Các yêu cầu cùng mô hình có nhất quán không, có mục tiêu chưa được hỗ trợ không, có dữ liệu chưa có nguồn không? Phần còn mở cần được hiển thị đúng nơi người thực hiện sử dụng, không chỉ nằm ở một phụ lục ít ai đọc.

## 4. Một cấu trúc SRS thực hành

Cấu trúc sau là gợi ý cho bài, không phải mẫu bắt buộc của mọi tổ chức:

| Phần | Nội dung chính | Câu hỏi kiểm tra |
|---|---|---|
| Bối cảnh và phạm vi | Mục đích, người dùng, ranh giới phần mềm, hệ thống liên quan. | Người đọc biết đang đặc tả đoạn nào chưa? |
| Thuật ngữ và nguồn | Khái niệm, mã, danh mục nguồn và dẫn chiếu. | Các từ như hợp lệ, đủ điều kiện, đã duyệt có nghĩa rõ không? |
| Yêu cầu hành vi | Kích hoạt, điều kiện, kết quả, trạng thái và ngoại lệ. | Có thể kiểm chứng từng hành vi và thứ tự không? |
| Quy tắc | Nội dung cần thực thi, bản quy tắc hoặc DMN được kiểm soát. | Đầu vào/kết quả và phiên bản có nhất quán không? |
| Dữ liệu | Nghĩa, định danh, quan hệ, nguồn, lịch sử và sự kiện. | Có đủ để thực hiện và đối soát yêu cầu không? |
| Giao diện và tương tác | Người dùng, nguồn/đích trao đổi, hành vi và bất thường. | Ai cung cấp gì, khi nào, theo hợp đồng nào? |
| Chất lượng/ràng buộc | Các mục đã có căn cứ về điều kiện hoạt động và mức đánh giá. | Có ngưỡng, điều kiện đo và nguồn quyết định phù hợp chưa? |
| Kiểm chứng và truy vết | Nguồn nghiệp vụ → yêu cầu → bằng chứng. | Có thể đi cả hai chiều và nhìn phần chưa bao phủ không? |
| Giả định và việc mở | Chủ xử lý, tác động, bằng chứng cần có, mốc. | Phần nào chưa đủ để xây/nghiệm thu? |

Không điền mục không liên quan bằng một câu chung “theo tiêu chuẩn hiện hành”. Nếu có tiêu chuẩn áp dụng, phải biết tên, phiên bản, phần áp dụng và căn cứ yêu cầu. Nếu chưa rõ, ghi cần xác minh.

## 5. Viết trực tiếp hay dẫn chiếu?

Dẫn chiếu giúp giữ những nội dung chuyên biệt ở nơi được quản lý phù hợp. Tuy nhiên, người đọc SRS vẫn phải hiểu nghĩa vụ của phần mềm và tìm đúng nội dung chi tiết.

### 5.1. Hai loại dẫn chiếu cần phân biệt

| Loại trong bài | Vai trò | Ví dụ |
|---|---|---|
| Dẫn chiếu dùng để xác định yêu cầu bắt buộc | Nội dung được nêu rõ là một phần căn cứ áp dụng/kiểm chứng. | Bảng quyết định BR-APP v1.0, các dòng điều kiện được chỉ rõ. |
| Dẫn chiếu cung cấp bối cảnh hoặc bằng chứng | Giúp hiểu lý do, quan sát hoặc phương án; không tự là yêu cầu phải xây. | Biên bản phỏng vấn, báo cáo hiện trạng, prototype đang nghiên cứu. |

Hai loại này là quy ước làm việc cần thống nhất. Không để tài liệu được liệt kê trong danh mục tham khảo tự động biến mọi câu, hình hoặc ý kiến trong đó thành phạm vi phần mềm.

### 5.2. Nội dung thường nên nêu rõ trong SRS

- Ranh giới phần mềm và phần hành vi được giao.
- Điều kiện bắt buộc để thực hiện hành vi, kết quả cùng ngoại lệ quan trọng.
- Những dữ liệu/tương tác thiết yếu và trách nhiệm của bên liên quan.
- Loại nội dung được dẫn chiếu cùng phần áp dụng.
- Trạng thái quyết định, phần có điều kiện và những câu hỏi đang chặn.

Có thể dẫn chiếu chi tiết quy tắc nhưng không nên chỉ viết “định tuyến theo tài liệu nghiệp vụ” rồi bỏ cả điều kiện đủ, thời điểm và kết quả. Người triển khai có thể biết một ngưỡng mà không biết phải kiểm tra chứng từ trước chọn cấp.

### 5.3. Nội dung phù hợp để quản lý ở nguồn chuyên biệt

| Nguồn | Có thể dẫn chiếu chi tiết | SRS vẫn cần chỉ rõ |
|---|---|---|
| BPMN | Bàn giao, tác vụ người dùng, sự kiện và luồng ngoại lệ. | Bước nào phần mềm hỗ trợ/thực hiện, mã nào và hành vi gì. |
| DMN/bảng quy tắc | Điều kiện, kết quả, kiểu dữ liệu và phạm vi quyết định. | Khi nào gọi/áp dụng, đầu vào từ đâu, dùng kết quả thế nào. |
| Từ điển dữ liệu | Nghĩa, đơn vị, định danh và giá trị của trường. | Trường nào cần cho yêu cầu nào, nguồn và điều kiện sử dụng. |
| Hợp đồng giao diện | Cấu trúc thông tin, trạng thái, mã và trao đổi đã thống nhất. | Bên nào chịu hành vi nào và điều gì xảy ra khi thiếu/sai/trùng. |
| Prototype | Mẫu tương tác, nhãn hoặc bố cục trong phạm vi đã xác nhận. | Hành vi được chấp thuận; phần minh họa và giới hạn chưa được xây. |
| Kế hoạch chuyển đổi | Tập dữ liệu chuyển, hoạt động chuẩn bị và điểm bàn giao. | Yêu cầu phần mềm phục vụ chuyển tiếp và phần cần duy trì lâu dài. |

Không tự coi mọi điểm bấm của prototype là yêu cầu hoặc mọi chi tiết bảng vật lý hiện tại là ràng buộc thiết kế mới. Phải chỉ ra nội dung được quyết định và mục đích dùng nguồn.

## 6. Ghi một dẫn chiếu để người khác dùng đúng bản

Có thể dùng danh mục với các trường:

```text
Mã nguồn và tên:
Chủ quản lý, nơi truy cập:
Phiên bản/bản chốt, thời điểm hiệu lực:
Mục hoặc mã phần được dẫn:
Vai trò: xác định yêu cầu / cung cấp bối cảnh
Yêu cầu SRS liên quan:
Phần áp dụng, ngoại lệ và điều kiện:
Trạng thái xác nhận, người có quyền:
Cách xử lý khi nguồn đổi, không truy cập được hoặc mâu thuẫn:
```

“Bản mới nhất” là một mục tiêu di động nếu không có cơ chế kiểm soát. Nên gắn bản chốt hoặc phiên bản có thể truy lại. Nguồn được cập nhật không tự thay nội dung đã chấp thuận trong SRS mà không đánh giá tác động.

Nếu có mâu thuẫn giữa bản quy tắc, SRS và ca kiểm thử, không tự chọn tài liệu thuận tiện nhất. Ghi điểm khác nhau, nguồn/hiệu lực, người sở hữu và quyết định cần có. Cách ưu tiên nguồn khi xung đột phải được xác nhận trong cơ chế của tổ chức, không do BA tự áp đặt theo tên tài liệu.

### 6.1. Mẫu dẫn chiếu cụ thể

> SRS-FR-03 áp dụng các điều kiện chọn cấp trong BR-APP v1.0, mục BR03, cho phiếu đã có số tiền nguyên dương và chứng từ đủ. Quy tắc chỉ được áp dụng sau SRS-FR-01 và SRS-FR-02. Bảng đầu vào và kết quả của BR03 là căn cứ kiểm chứng; sơ đồ giao diện minh họa đi kèm không tự xác định quyền thao tác hoặc toàn bộ bố cục triển khai.

BR-APP v1.0 là mã nguồn giả lập của bài, không phải file yêu cầu người học phải tự tìm. Câu dẫn chiếu nêu phiên bản, mục, điều kiện, quan hệ và giới hạn, thay vì chỉ một đường dẫn.

## 7. Tình huống: chuyển quy tắc phiếu chi vào SRS

### 7.1. Đầu vào nghiệp vụ bắt buộc

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Hợp lệ nhưng thiếu chứng từ: **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Trong ví dụ, phần mềm được giao hỗ trợ tiếp nhận, dùng kết quả kiểm tra chứng từ đã được xác nhận và chọn cấp. Tiêu chí chứng từ chi tiết, quyền xác nhận đủ và giao diện cung cấp kết quả đó chưa được xác định; không tự thêm khả năng tự đọc/đánh giá hồ sơ. Đoạn xử lý quyết định đồng ý chi hoặc thanh toán chưa có đủ dữ kiện để đặc tả.

### 7.2. Đoạn SRS dự thảo có thể hình thành

| Mã | Yêu cầu phần mềm | Nguồn và điều cần dẫn chiếu |
|---|---|---|
| SRS-FR-01 | Khi tiếp nhận phiếu, kiểm tra số tiền là số nguyên dương theo đơn vị đồng trước bước chứng từ và chọn cấp. Không đáp ứng thì phản hồi không hợp lệ và chưa chọn cấp. | BR-APP v1.0, BR01; định nghĩa đầu vào/đơn vị trong từ điển dữ liệu cần được xác nhận. |
| SRS-FR-02 | Với số tiền hợp lệ, sử dụng tình trạng chứng từ từ nguồn được giao quyền. Nếu thiếu, trả lại bổ sung, chưa chọn cấp và chưa tạo lượt chờ duyệt. | BR02 và bước kiểm tra trong luồng; tiêu chí, quyền và nguồn trạng thái còn mở. |
| SRS-FR-03 | Chỉ với số tiền hợp lệ và chứng từ đủ, chọn trưởng bộ phận dưới 20 triệu, giám đốc từ 20 triệu. | BR03 cùng bảng quyết định, liên kết FR-01–FR-02. |
| SRS-DATA-01 | Lưu thông tin cần đối chiếu phiếu, trạng thái tại thời điểm chọn và cấp thực tế theo phạm vi đã xác nhận. | Từ điển, quy tắc phiếu–lượt–lần đầu; chưa có chi tiết đủ để chốt toàn bộ thiết kế. |
| SRS-DATA-02 | Ghi/tiếp nhận các sự kiện cần cho phép đo chờ theo nghĩa được chủ chỉ số xác nhận. | Định nghĩa đo, nguồn sự kiện và giao diện liên quan còn cần khảo sát. |
| SRS-UI-01 | Khi phiếu bị trả lại, cung cấp thông tin trạng thái và hành động tiếp theo phù hợp phần đã được xác nhận. | Nhu cầu người gửi; nội dung cụ thể, kênh và quyền còn phải làm rõ. |

Không phải mọi dòng ở cùng mức sẵn sàng. FR-01/FR-03 có quy tắc rõ trong bài; chi tiết FR-02 về xác nhận và các dòng dữ liệu/giao diện còn phụ thuộc nội dung chưa được cung cấp. Cần ghi trạng thái và điều kiện bàn giao thay vì gọi cả bảng “đã duyệt”.

### 7.3. Bảng kết quả dễ đọc trong SRS

| Điều kiện | Kết quả |
|---|---|
| Số tiền không phải số nguyên dương. | Không hợp lệ; chưa chọn cấp. |
| Số tiền hợp lệ nhưng thiếu chứng từ. | Trả lại bổ sung; chưa chọn cấp. |
| Số tiền hợp lệ, đủ chứng từ, dưới 20.000.000 đồng. | Trưởng bộ phận. |
| Số tiền hợp lệ, đủ chứng từ, từ 20.000.000 đồng. | Giám đốc. |

Bảng nêu nghĩa cốt lõi để người đọc không phải đoán khi theo liên kết. Nếu chi tiết được quản lý trong DMN, bảng cần cùng mã/phiên bản và được kiểm tra khi nguồn đổi. Việc chọn cấp chưa có nghĩa phiếu đã được chấp thuận chi.

### 7.4. Những điều chưa được phép tự đặc tả

Không tự quy “có tệp là đủ”, người gửi được quyền đánh dấu đủ, một email luôn được gửi, ngưỡng tối đa, người thay giám đốc hoặc công nghệ kiểm tra. Mỗi điều có thể là nhu cầu cần khảo sát, phương án hoặc chính sách, nhưng chưa có căn cứ trong dữ kiện bài.

Cũng không tự chọn định dạng API, mã lỗi hoặc bảng cơ sở dữ liệu chỉ để minh họa SRS trông hoàn chỉnh. Có thể ghi ví dụ giả lập rõ nhãn hoặc mô hình khái niệm, giữ nó khác cam kết giao diện đã được các bên xác nhận.

## 8. Truy vết từ nghiệp vụ đến SRS và bằng chứng

| Nguồn nghiệp vụ | Yêu cầu phần mềm | Bằng chứng kiểm chứng | Đánh giá kết quả sử dụng |
|---|---|---|---|
| Số tiền nguyên dương trước các bước sau. | FR-01. | 0, số âm, số có phần lẻ; kiểm tra chưa chọn cấp. | Vi phạm đầu vào đi tiếp được theo dõi theo phạm vi. |
| Thiếu chứng từ trả lại trước chọn cấp. | FR-02. | 25 triệu thiếu chứng từ; chưa có cấp hoặc lượt duyệt. | Theo dõi vi phạm tiếp nhận và luồng bổ sung. |
| Dưới/từ 20 triệu đúng cấp. | FR-03, DATA-01. | 19.999.999 và 20.000.000 đồng đủ chứng từ. | Tỷ lệ sai cấp theo dữ liệu đã đối soát. |
| Cần đo chờ để cải thiện. | DATA-02 và yêu cầu báo cáo sau làm rõ. | Đối chiếu một lượt từ sự kiện đến công thức. | So sánh chờ theo cùng định nghĩa, phạm vi và giới hạn. |

Đạt ca chức năng chưa chứng minh thời gian chờ đã giảm. Các chỉ số có thể đề xuất để chủ kết quả xác nhận:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Cần thống nhất giờ làm việc hay giờ liên tục, gửi lại, phiếu còn chờ và dữ liệu thiếu. Phiếu chưa đủ điều kiện vẫn bị định tuyến là vi phạm tiếp nhận cần theo dõi riêng. Mẫu số bằng 0 thì không có tập đánh giá, không tự là sai cấp 0%.

Thiếu sự kiện bắt đầu xử lý thì chưa tính chờ theo công thức này. Cấp hiện tại chưa thay được cấp đầu; thời điểm quyết định cuối chưa thay được bắt đầu xử lý. Yêu cầu “báo cáo theo dữ liệu có sẵn” không đủ nếu dữ liệu chưa phản ánh điều muốn đo.

## 9. Bài thực hành: chỉnh một gói SRS và danh mục dẫn chiếu

### 9.1. Dữ liệu nguồn giả lập

Tất cả tên và phiên bản dưới đây là nội dung học tập, không yêu cầu mở thêm file:

| Mã | Nội dung được cung cấp |
|---|---|
| BUS-NEED v1.0 | Muốn giảm chờ, giảm sai cấp; chưa có đường cơ sở hoặc mức giảm đã chấp thuận. |
| BR-APP v1.0 | Toàn bộ quy tắc phiếu chi mục 7.1. |
| PROC-APP v0.2 | Luồng nháp có bước người kiểm tra chứng từ; quyền và tiêu chí còn mở. |
| UI-APP v0.3 | Prototype nghiên cứu, có nút tải tệp và trạng thái minh họa; chưa được phê duyệt toàn bộ hành vi. |
| DATA-OBS v0.1 | Mẫu đã xem có mã phiếu, cấp hiện tại, lúc tạo và quyết định cuối; chưa kiểm tra nguồn lịch sử khác. |
| GOV-APP v1.0 | Chủ quy trình xác nhận yêu cầu hiện hành trong phạm vi tiếp nhận–định tuyến; nhóm kỹ thuật chọn thiết kế trong quyền được giao. Quyền thay chính sách phải xác minh riêng. |

Bản SRS nháp có các dòng:

| Mã | Nội dung nháp |
|---|---|
| X1 | Phần mềm phải giảm chờ 50% và đáp ứng mọi nghiệp vụ. |
| X2 | Định tuyến theo bản quy tắc mới nhất ở thư mục nghiệp vụ. |
| X3 | Làm đúng toàn bộ prototype UI-APP vì đã có mẫu để bấm. |
| X4 | Khi tải tệp, tự đánh dấu đủ chứng từ và gửi giám đốc với phiếu từ 20 triệu. |
| X5 | Báo cáo chờ lấy quyết định cuối trừ tạo, dùng cấp hiện tại tính sai cấp lần đầu. |
| X6 | Nhân viên kiểm tra chứng từ theo phân công; tổ chức hướng dẫn người dùng trước triển khai. |
| X7 | Người lập trình chọn công nghệ phù hợp, nên ghi luôn một cơ sở dữ liệu cụ thể như yêu cầu bắt buộc. Chưa có quyết định công nghệ được cung cấp. |
| X8 | Dẫn BUS-NEED, BR-APP, PROC-APP, UI-APP và DATA-OBS cùng loại “tài liệu tham khảo”, không ghi mục áp dụng. |

Các ca:

| Phiếu | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| S01 | 0 | Đủ |
| S02 | 1.000.000,5 | Đủ |
| S03 | 25.000.000 | Thiếu |
| S04 | 19.999.999 | Đủ |
| S05 | 20.000.000 | Đủ |

Dấu chấm phân tách hàng nghìn, dấu phẩy biểu thị thập phân; S02 không nguyên. Chưa có cấp thực tế hoặc dấu thời gian cho các ca.

### 9.2. Yêu cầu

1. Phân loại lỗi X1–X8, chỉ rõ phần nào thuộc SRS, quy trình con người, chuyển đổi, thiết kế hoặc câu hỏi mở.
2. Viết tối thiểu ba yêu cầu hành vi SRS giữ đầy đủ thứ tự và ngưỡng.
3. Tạo danh mục dẫn chiếu cho sáu nguồn, phân biệt phần xác định yêu cầu với phần bối cảnh/dự thảo/bằng chứng.
4. Chỉ ra các khoảng trống cần chốt trước phần tự kiểm tra chứng từ và báo cáo.
5. Xác định kết quả đúng S01–S05 và bằng chứng cần thu; không suy chỉ số vận hành từ bảng đầu vào.
6. Nêu cách xử lý nếu BR-APP có v1.1 ở nơi lưu sau khi SRS đã xác nhận theo v1.0, nhưng chưa có quyết định cập nhật SRS.

## 10. Tự đối chiếu

### 10.1. Nhận diện và phân bổ

| Dòng | Vấn đề và hướng xử lý |
|---|---|
| X1 | Mức 50% không có nguồn; “mọi nghiệp vụ” vượt phạm vi. Giữ mục tiêu làm bối cảnh, xác định yêu cầu phần mềm và kế hoạch đường cơ sở; không hứa số chưa chấp thuận. |
| X2 | Dẫn chiếu di động, không có mã/mục/phiên bản và điều kiện. Gắn BR-APP v1.0 cùng phạm vi, thứ tự và bảng kết quả. |
| X3 | Prototype nghiên cứu bị biến thành cam kết toàn bộ. Chỉ phần được xác nhận mới có thể xác định yêu cầu; hành vi phải được viết/đối chiếu rõ. |
| X4 | Tự suy tải tệp là đủ và định tuyến trước kết quả kiểm tra có căn cứ. Giữ bước tiền–chứng từ–cấp; hỏi tiêu chí và quyền. |
| X5 | Đổi nghĩa thời gian, dùng cấp hiện tại thay lịch sử. Làm rõ chỉ số và kiểm tra nguồn; chưa chốt công thức báo cáo này. |
| X6 | Chứa trách nhiệm con người và chuẩn bị chuyển đổi. Phân bổ ra quy trình/điều kiện sẵn sàng; SRS ghi phần hỗ trợ người kiểm tra và chức năng liên quan nếu được xác nhận. |
| X7 | Lựa chọn thiết kế bị đẩy thành ràng buộc chưa có nguồn. Nhóm kỹ thuật đánh giá/chọn theo quyền; chỉ ghi bắt buộc khi có quyết định phù hợp. |
| X8 | Không phân biệt vai trò dẫn chiếu, dễ coi mọi nội dung là yêu cầu. Ghi mục, bản chốt, phần áp dụng và tình trạng từng nguồn. |

Ba yêu cầu hành vi có thể dùng FR-01–FR-03 ở mục 7.2, với ca không hợp lệ, thiếu chứng từ và hai phía ngưỡng. Có thể tách chi tiết hơn nếu giúp kiểm chứng, nhưng không tách mất điều kiện tiền nguyên dương/đủ chứng từ hoặc thứ tự.

### 10.2. Danh mục dẫn chiếu mẫu

| Nguồn | Vai trò và phần áp dụng | Giới hạn cần giữ |
|---|---|---|
| BUS-NEED v1.0 | Bối cảnh và truy vết mục tiêu, toàn bộ phần đã nêu. | Chưa có mức giảm chấp thuận, không tự áp 50%. |
| BR-APP v1.0 | Căn cứ bắt buộc cho FR-01–FR-03, từng điều kiện tiền/chứng từ/ngưỡng. | Không tự kéo bản mới hoặc thêm chính sách chưa có. |
| PROC-APP v0.2 | Mô hình nháp để làm rõ phân bổ và bàn giao. | Chưa coi vai trò/quyền/tiêu chí còn mở là đã chốt. |
| UI-APP v0.3 | Bối cảnh nghiên cứu và minh họa tương tác. | Không dùng cả prototype làm phạm vi đã phê duyệt. |
| DATA-OBS v0.1 | Bằng chứng về mẫu nguồn đã xem, hỗ trợ câu hỏi dữ liệu. | Chưa chứng minh không có nguồn khác; chưa đủ cho cấp đầu hoặc chờ theo nghĩa đề xuất. |
| GOV-APP v1.0 | Căn cứ phân công trong phạm vi nêu rõ. | Có quyền xác nhận không đồng nghĩa đã phê duyệt từng dòng; quyền thay chính sách chưa được giao trong dữ kiện. |

Khi nguồn nháp được xác nhận một phần, ghi rõ phần đó cùng quyết định và phiên bản. Không cần giữ nó mãi là “chỉ bối cảnh” nếu có căn cứ thay đổi, nhưng trạng thái phải có bằng chứng cập nhật.

### 10.3. Khoảng trống cần giải quyết

Trước tự kiểm tra chứng từ: tiêu chí, phân loại hồ sơ, dữ liệu cần đọc, quyền xác nhận, trạng thái chưa rõ và xử lý gửi lại. Tải tệp chưa chứng minh đủ; không mặc định người gửi tự xác nhận.

Trước báo cáo: định nghĩa chỉ số, phạm vi, quan hệ phiếu–lượt, dữ liệu cấp đầu, tình trạng tại thời điểm và các sự kiện thời gian. Cần người sở hữu nghĩa đo cùng kỹ thuật/dữ liệu kiểm tra nguồn. Nếu thiếu, đưa ra lựa chọn bổ sung hoặc chỉ số thay thế được gọi đúng nghĩa, với quyết định và giới hạn.

### 10.4. Kết quả ca

| Phiếu | Kết quả đúng | Bằng chứng quan trọng |
|---|---|---|
| S01 | Không hợp lệ; chưa chọn cấp. | Kiểm tra tiền, phản hồi và chưa có sự kiện định tuyến. |
| S02 | Không hợp lệ do không nguyên; chưa chọn cấp. | Không tự làm tròn hoặc bỏ phần lẻ. |
| S03 | Trả lại bổ sung; chưa chọn cấp. | Chưa ghi giám đốc hoặc tạo lượt duyệt dù tiền từ 20 triệu. |
| S04 | Trưởng bộ phận. | Đủ hai điều kiện, phía sát dưới ngưỡng. |
| S05 | Giám đốc. | Bao gồm đúng 20 triệu và chưa có nghĩa đồng ý chi. |

Các ca giúp kiểm chứng quy tắc, không cung cấp tỷ lệ sai cấp thực tế hoặc thời gian chờ vì chưa có hành vi và thời điểm thực tế. Bằng chứng kiểm tra cần khớp hệ thống thật, không chỉ nội dung nhãn trên màn hình.

Với BR-APP v1.1, ghi nhận bản mới và đánh giá điều gì thay đổi, hiệu lực, thẩm quyền cùng SRS/mô hình/ca nào bị ảnh hưởng. Không tự bỏ v1.0 khỏi nguồn của bản SRS đã xác nhận. Cũng không phớt lờ một thay đổi có hiệu lực; cần đúng người quyết định cách cập nhật và áp dụng, giữ rõ phần đang chờ.

## 11. Dẫn chiếu trong các tình huống khác của module

**Hoàn tiền:** đơn 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. SRS cần hành vi với cùng yêu cầu được nhận lại, nguồn trạng thái và kết quả giao dịch; có thể dẫn chiếu định danh, hợp đồng thông tin và quy tắc hoàn đã chốt. Nếu hai lần hợp lệ hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn 500.000 đồng, còn 400.000 đồng. “Nhận ba thông điệp” chưa tự là ba giao dịch hoàn, phần còn lại chưa tự là lợi nhuận.

**Fit–Gap:** hai CRM được so theo nhu cầu và bằng chứng đáp ứng/thiếu. Báo cáo lựa chọn là nguồn lý do và quyết định, chưa thay những yêu cầu phần mềm cụ thể về công việc, dữ liệu, tích hợp và chất lượng. SRS cần chỉ ra phần nào của kết quả Fit–Gap được chọn và còn phụ thuộc gì.

**Nhà cung cấp:** ba hồ sơ độc lập với Fit–Gap phải xét đủ điều kiện trước chấm điểm. Bên chưa chứng minh đủ điều kiện bị loại ở bước đó. Hồ sơ năng lực, kết quả xét chọn và cam kết được chấp thuận có vai trò khác nhau; SRS không tự đưa mọi lời quảng bá thành nghĩa vụ phần mềm hoặc dùng điểm cao bù điều kiện bắt buộc còn thiếu.

**API giao hàng:** sự kiện có thể sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện. SRS có thể dẫn hợp đồng giao diện theo phiên bản cho cấu trúc, mã và nghĩa sự kiện, nhưng vẫn cần nêu phần mềm chịu hành vi nhận, cập nhật, xử lý bản gửi lại hoặc cung cấp đối soát nào. Nguồn kỳ vọng, điều kiện chờ và trách nhiệm khôi phục phải được xác nhận; “theo API đối tác” chưa đủ. Không lấy thông điệp nhận cuối làm trạng thái đúng nếu chưa có quy tắc.

## 12. Bàn giao một SRS có thể sử dụng

Một SRS đủ dùng cho bước tiếp theo phải cho người nhận biết phạm vi, nghĩa vụ của phần mềm, nguồn và bản áp dụng, điều kiện/ngoại lệ, dữ liệu cần có và cách kiểm chứng. Phần chưa rõ phải có trạng thái, tác động, đầu mối và mốc; phê duyệt một phần cần ghi đúng giới hạn.

Trong hồ sơ năng lực BA, có thể lưu đoạn nhu cầu nghiệp vụ, bảng phân bổ, phần SRS, danh mục dẫn chiếu và ca kiểm chứng bằng dữ liệu giả lập. Sản phẩm cần cho thấy bạn chuyển được nhu cầu thành hành vi có căn cứ và giữ các nguồn phối hợp nhất quán, thay vì chỉ đổi tên một tài liệu nghiệp vụ thành SRS.