# Chuẩn hóa mẫu tài liệu vừa đủ theo mức độ phức tạp của quyết định

> **Trọng tâm bài học:** Chọn độ sâu tài liệu theo bất định, phạm vi ảnh hưởng, phụ thuộc và hậu quả của quyết định, thay vì theo số trang hoặc kích thước tính năng. **Nguyên tắc cốt lõi:** Giữ một lõi thông tin có thể truy xuất cho mọi quyết định, rồi bổ sung các khối phân tích và rà soát khi điều kiện thực tế kích hoạt chúng.

## Mục tiêu học tập

- Phân loại quyết định ở mức A, B hoặc C và giải thích bằng ít nhất ba chiều ảnh hưởng.
- Thiết kế lõi thông tin chung cùng điều kiện kích hoạt các khối bổ sung, không nhân bản mẫu chỉ vì khác công cụ.
- Soạn một bản ghi quyết định có bằng chứng, lựa chọn, người quyết định, điều kiện thực hiện và mốc xem lại.
- Xử lý trường hợp thiếu xác nhận bắt buộc, thay đổi phạm vi hoặc chưa rõ khả năng khôi phục mà không tạo sự chấp thuận giả.
- Đánh giá hiệu quả hệ thống mẫu bằng cả công sức phối hợp, khả năng truy xuất và chất lượng đầu vào quyết định.

Một nhóm sản phẩm có thể mất cả tuần hoàn thiện bản yêu cầu dài cho một thay đổi nhỏ, nhưng lại quyết định mở tính năng cho toàn bộ khách hàng bằng vài dòng trong cuộc họp. Cả hai tình huống đều cho thấy lượng tài liệu chưa khớp với điều cần quyết định.

Trong vận hành sản phẩm, chuẩn hóa tài liệu nhằm giúp người tham gia tìm được câu trả lời, đưa ra quyết định và hiểu lại quyết định đó sau này. Mẫu tài liệu phải hỗ trợ hành trình từ xác định vấn đề của người dùng, kiểm chứng giả thuyết, lựa chọn giá trị và định vị đến ưu tiên tính năng, lập lộ trình, ra mắt và điều chỉnh bằng số liệu. Tuy nhiên, mỗi quyết định trong hành trình ấy cần một mức bằng chứng và phối hợp khác nhau.

Bài học này trình bày một cách thiết kế hệ thống mẫu theo mức độ phức tạp của quyết định. Các mức, ngưỡng và ví dụ dưới đây là khung thực hành minh họa để nhóm hiệu chỉnh, không phải một chuẩn chấm điểm bắt buộc cho mọi tổ chức.

## 1. Xác định đơn vị cần chuẩn hóa: quyết định nào đang chờ?

Trước khi chọn mẫu, hãy viết một câu có thể trả lời bằng một lựa chọn cụ thể:

> Nhóm cần quyết định điều gì, trước thời điểm nào, để thay đổi kết quả nào cho người dùng hoặc cho sản phẩm?

Ví dụ tốt:

- Có nên thử thay thông điệp trên màn hình đăng ký cho nhóm người dùng mới trong một tuần không?
- Có nên ưu tiên bước nhập dữ liệu hàng loạt trong quý tới thay vì tiếp tục cải thiện thao tác nhập từng mục không?
- Đã đủ điều kiện mở tính năng nhập dữ liệu cho tất cả khách hàng chưa?

“Làm tài liệu nhập dữ liệu” chưa phải câu hỏi quyết định. Cách diễn đạt này dễ dẫn tới một bản mô tả đầy đủ tính năng nhưng thiếu lý do lựa chọn, tiêu chí thành công và người chịu trách nhiệm.

### Phân biệt ba việc thường bị gộp chung

| Việc | Đầu ra cần có | Câu hỏi kiểm tra |
|---|---|---|
| Ghi nhận thông tin | Nguồn, quan sát, phát hiện hoặc yêu cầu đã tiếp nhận | Ta biết điều này từ đâu? |
| Ra quyết định | Lựa chọn, lý do, đánh đổi, phạm vi và người quyết định | Vì sao chọn hướng này? |
| Thực thi quyết định | Công việc, người thực hiện, phụ thuộc, điều kiện phát hành | Ai làm gì và khi nào có thể kiểm chứng? |

Một cuộc phỏng vấn không tự động tạo thành quyết định ưu tiên. Một quyết định ưu tiên cũng chưa thay thế thiết kế kỹ thuật hoặc danh sách kiểm tra ra mắt. Mẫu cần liên kết các đầu ra đó thay vì sao chép mọi nội dung vào một tài liệu lớn.

### Chuẩn hóa cả cách dùng, không chỉ hình thức

Một mẫu dùng được phải cho biết:

1. Khi nào nên dùng mẫu và khi nào không cần dùng.
2. Ai chịu trách nhiệm hoàn thiện và ai có quyền quyết định.
3. Trường nào bắt buộc, trường nào chỉ xuất hiện khi có điều kiện.
4. Bằng chứng tối thiểu để quyết định được đưa ra.
5. Khi nào phải xem lại hoặc chuyển sang mức tài liệu cao hơn.

Chỉ thống nhất phông chữ, tên mục và thứ tự đề mục không giải quyết được việc người đọc vẫn không biết cần phản hồi điều gì.

## 2. Phức tạp của quyết định không đồng nghĩa với kích thước tính năng

Một chỉnh sửa giao diện rất nhỏ có thể làm thay đổi sự đồng ý của người dùng đối với việc sử dụng dữ liệu. Ngược lại, một đợt dọn dẹp giao diện trên nhiều màn hình có thể ít bất định nếu dùng thành phần đã kiểm chứng và dễ khôi phục. Không nên chọn mẫu chỉ bằng số màn hình, số vé công việc hoặc số ngày lập trình.

Dùng các chiều dưới đây để thảo luận mức cần thiết:

| Chiều đánh giá | Câu hỏi thực tế | Dấu hiệu cần bổ sung tài liệu |
|---|---|---|
| Bất định về vấn đề và giá trị | Ta đã biết ai gặp vấn đề, mức độ thường xuyên và giá trị cần cải thiện chưa? | Mâu thuẫn giữa phỏng vấn, hành vi và yêu cầu bán hàng; chưa có dữ liệu gốc |
| Phạm vi ảnh hưởng | Ai được lợi, ai chịu rủi ro hoặc phải đổi cách làm? | Nhiều phân khúc, nhiều nhóm vận hành hoặc ảnh hưởng khách hàng đang dùng |
| Khả năng đảo ngược | Nếu sai, có thể trở lại trạng thái trước đó như thế nào? | Dữ liệu đã thay đổi, cam kết đã công bố, hợp đồng hoặc chuyển đổi khó hoàn tác |
| Phụ thuộc và phối hợp | Bao nhiêu nhóm phải thực hiện một chuỗi thay đổi liên quan? | Phát hành lệch nhịp, chủ sở hữu phụ thuộc chưa rõ, cần chuyển giao hỗ trợ |
| Hậu quả khi sai | Sai ở đây có thể gây tổn hại gì? | Nguy cơ mất dữ liệu, gián đoạn hoạt động, ảnh hưởng quyền riêng tư hoặc cam kết quan trọng |
| Độ trễ học hỏi | Bao lâu sau khi làm mới biết lựa chọn có đúng không? | Kết quả đến chậm, khó đo trực tiếp hoặc khó tách khỏi biến động khác |

Không cộng các chiều thành một điểm trung bình rồi bỏ qua một rủi ro nghiêm trọng. Một quyết định dễ xây dựng nhưng khó đảo ngược vẫn cần phần đánh giá tương ứng. Nếu chưa rõ mức ảnh hưởng, ghi “chưa biết” cùng người xác minh và hạn trả lời. Không mặc định “chưa biết” là “thấp”.

### Dùng mức tài liệu như một điểm khởi đầu

Có thể bắt đầu với ba mức:

| Mức | Điều kiện điển hình | Dạng tài liệu | Trọng tâm |
|---|---|---|---|
| A. Ghi quyết định nhanh | Phạm vi hẹp, dễ đảo ngược, bằng chứng quen thuộc, ít phụ thuộc | Một bản ghi ngắn trong công cụ đang dùng | Chọn gì, vì sao, đo thế nào và dừng khi nào |
| B. Bản đề xuất gọn | Cần so sánh lựa chọn, kiểm chứng giả thuyết hoặc phối hợp vài vai trò | Bản đề xuất có phần bằng chứng và kế hoạch kiểm chứng | Giá trị, đánh đổi, ranh giới, phụ thuộc và tiêu chí đánh giá |
| C. Hồ sơ quyết định liên nhóm | Phạm vi rộng, khó đảo ngược, nhiều phụ thuộc hoặc hậu quả khi sai lớn | Một bản điều phối chính liên kết các phụ lục chuyên môn | Trách nhiệm, rủi ro, điều kiện thông qua, ra mắt và quản lý thay đổi |

Một vài đoạn, vài mục hay nhiều phụ lục chỉ là hình thức thường gặp. Không dùng số trang làm điều kiện đạt. Tài liệu mức A vẫn có thể cần một liên kết đến dữ liệu; hồ sơ mức C có thể có bản điều phối rất ngắn nếu các phân tích chuyên môn đã tồn tại ở nơi khác.

### Các điều kiện không được giản lược bằng cách chọn mẫu ngắn

Nếu quyết định liên quan đến quyền truy cập dữ liệu, thay đổi dữ liệu khó hoàn tác, cam kết thương mại hoặc ràng buộc chuyên môn đặc thù, phải có người có thẩm quyền xác định bước rà soát cần thiết. Mẫu sản phẩm không thay thế quy trình an toàn, bảo mật, pháp lý hoặc phê duyệt chuyên môn của tổ chức.

Phần rủi ro phải được kích hoạt theo bản chất thay đổi, không theo việc người soạn muốn giữ tài liệu ở mức A. Có thể ghi một quyết định nhỏ bằng bản ghi ngắn và vẫn gắn kết quả rà soát chuyên môn; cũng có thể cần nâng lên mức C nếu ảnh hưởng và phối hợp vượt khỏi phạm vi ban đầu.

## 3. Xây dựng một lõi thông tin chung cho mọi mẫu

Các mẫu nên dùng chung một lõi để người đọc chuyển giữa chúng mà không phải học lại từ đầu. Lõi này có thể nằm trong các trường của công cụ công việc, trong một trang tài liệu hoặc trong bản ghi quyết định. Không bắt buộc tạo thêm một trang riêng nếu thông tin đã được quản lý rõ ràng.

| Thành phần lõi | Nội dung tối thiểu | Dấu hiệu chưa đủ |
|---|---|---|
| Câu hỏi quyết định | Một lựa chọn cụ thể, phạm vi và thời điểm cần quyết định | Chỉ có tên dự án |
| Vấn đề và kết quả mong muốn | Người dùng nào, trở ngại nào, kết quả nào cần thay đổi | Chỉ nêu giải pháp hoặc yêu cầu của một bên |
| Căn cứ và bất định | Bằng chứng có nguồn; phân biệt điều đã biết với giả định | Một con số không có khoảng thời gian hoặc đối tượng đo |
| Lựa chọn và đánh đổi | Đề xuất, phương án thay thế đáng cân nhắc, lý do chưa chọn | Chỉ có một giải pháp được trình bày như điều hiển nhiên |
| Trách nhiệm | Người soạn, người quyết định, các bên cần rà soát | Một nhóm chung chung được ghi là “phụ trách” |
| Kết quả quyết định | Chọn gì, vì sao, điều kiện hoặc bất đồng còn lại | Có nhiều bình luận nhưng không có kết luận |
| Theo dõi sau quyết định | Ai theo dõi tín hiệu nào, lúc nào xem lại, điều gì kích hoạt đổi hướng | “Theo dõi thêm” mà không có người hoặc mốc |

Trong mẫu ngắn, mỗi thành phần có thể chỉ cần một câu. Không cần buộc người soạn điền lại các dữ kiện đã có ở trường khác. Ví dụ, tên người quyết định là thuộc tính của bản ghi thì phần nội dung chỉ cần dùng thuộc tính đó, không phải ghi lại ở đầu và cuối tài liệu.

### Tách sự thật, giả thuyết và lựa chọn

Ba câu sau có vai trò khác nhau:

- **Quan sát:** Trong dữ liệu minh họa của tuần khảo sát, 18 trong 30 người thử đã bỏ dở bước nhập tệp; mẫu này chỉ gồm những người được mời thử nghiệm.
- **Giả thuyết:** Hiển thị lỗi theo từng dòng có thể giúp người dùng tự sửa tệp dễ hơn.
- **Lựa chọn:** Thử bản xem trước lỗi với nhóm được mời trước khi xây dựng cơ chế tự động sửa dữ liệu.

Ghi rõ loại phát biểu giúp tránh biến một giả thuyết thành “yêu cầu đã được xác nhận”. Nó cũng cho người quyết định biết phần nào còn cần bằng chứng.

### Chuẩn hóa ý nghĩa của một số đo

Khi dùng số liệu để quyết định, ít nhất phải làm rõ:

- Ai hoặc sự kiện nào được tính vào mẫu số.
- Hành vi nào được tính là thành công trong tử số.
- Khoảng thời gian đo, nguồn và giới hạn của dữ liệu.
- Đây là số nền, mục tiêu dự kiến hay kết quả thực tế.
- Chỉ số bảo vệ nào không được xấu đi quá mức đã thống nhất.

Không bắt mọi bản ghi chứa toàn bộ truy vấn phân tích. Có thể liên kết tới định nghĩa chỉ số và một ảnh chụp kết quả tại thời điểm quyết định, kèm quyền truy cập phù hợp. Liên kết tới một bảng tổng hợp thay đổi liên tục mà không giữ mốc thời gian sẽ khiến người đọc khó biết căn cứ lúc quyết định là gì.

## 4. Mở rộng theo điều kiện, không nhân bản các mẫu gần giống nhau

Một hệ thống mẫu dễ vận hành thường có một lõi chung và một số khối bổ sung. Mỗi khối cần gắn với điều kiện kích hoạt rõ ràng.

| Khối bổ sung | Khi nào cần | Đầu ra hữu ích |
|---|---|---|
| Kiểm chứng vấn đề | Chưa rõ người dùng, nhu cầu hoặc mức độ quan trọng | Câu hỏi nghiên cứu, giả thuyết, cách tuyển mẫu, giới hạn kết luận |
| So sánh ưu tiên | Có các cơ hội cạnh tranh cùng nguồn lực | Cơ sở so sánh giá trị, chi phí, mức tin cậy, chi phí cơ hội |
| Thử nghiệm | Cần học qua một thay đổi có kiểm soát | Giả thuyết, đối tượng, cách đo, quy tắc kết luận và điều kiện dừng |
| Phụ thuộc liên nhóm | Nhiều bên cùng tham gia hoặc chuyển giao | Chủ sở hữu, đầu ra cần bàn giao, mốc và cách xử lý khi bị chặn |
| Ra mắt | Thay đổi cần mở cho người dùng hoặc thị trường | Đối tượng mở, điều kiện sẵn sàng, hỗ trợ, thông báo, dừng hoặc thu hẹp |
| Rủi ro và khôi phục | Hậu quả đáng kể hoặc khó đảo ngược | Tình huống lỗi, biện pháp giảm thiểu, người chấp nhận rủi ro còn lại |
| Tác động thương mại | Thay đổi giá trị cung cấp, định vị hoặc cam kết | Phân khúc, thông điệp, giả định giá trị, tác động đến khách hàng hiện hữu |

Không phải bản đề xuất nào cũng cần cả bảy khối. Một thử nghiệm giải quyết vấn đề nhỏ có thể chỉ cần lõi chung và khối thử nghiệm. Một quyết định ra mắt liên nhóm có thể tái sử dụng nghiên cứu đã có, nhưng phải bổ sung trạng thái sẵn sàng và trách nhiệm vận hành.

Đối với mục không áp dụng, dùng một câu ngắn có lý do nếu sự vắng mặt của mục đó có thể gây hiểu nhầm. Ví dụ: “Không cần thay đổi hướng dẫn hỗ trợ vì hành vi khách hàng và thông báo lỗi không đổi; người phụ trách hỗ trợ đã xác nhận.” Không yêu cầu viết “không áp dụng” cho hàng chục mục không liên quan chỉ để làm mẫu trông đầy đủ.

## 5. Ba mẫu minh họa với cùng một ngôn ngữ quyết định

Các mẫu dưới đây là điểm khởi đầu. Có thể đổi tên trường cho phù hợp công cụ, nhưng cần giữ ý nghĩa và tránh tạo nhiều thuật ngữ cho cùng một trách nhiệm.

### 5.1. Mức A: bản ghi quyết định nhanh

```text
Tiêu đề / mã tham chiếu:
Câu hỏi cần quyết định:
Người dùng, vấn đề và kết quả mong muốn:
Căn cứ hiện có / điều chưa biết:
Đề xuất và phương án thay thế:
Phạm vi / cách đảo ngược / dấu hiệu phải dừng:
Người soạn / người quyết định / người cần góp ý:
Kết luận và lý do, ghi ngày:
Người theo dõi / tín hiệu / mốc xem lại:
Liên kết công việc thực thi hoặc tài liệu gốc:
```

Ví dụ giả định đã điền:

> **Câu hỏi:** Có thử đổi nhãn “Tạo không gian” thành “Tạo dự án” cho người đăng ký mới trong nhóm được mời không?
>
> **Vấn đề:** Một số người thử chưa hiểu “không gian” dùng để làm gì. Mục tiêu là giúp họ hoàn thành bước tạo dự án đầu tiên, không chỉ tăng số lần bấm nút.
>
> **Căn cứ:** Năm trong tám người tham gia buổi kiểm tra cách dùng cần giải thích thuật ngữ; đây là tín hiệu định tính từ mẫu nhỏ, chưa phải tỷ lệ của toàn bộ người dùng.
>
> **Lựa chọn:** Thử nhãn mới, giữ nguyên luồng. Phương án khác là thêm đoạn hướng dẫn, nhưng chưa chọn vì muốn kiểm tra riêng độ rõ của thuật ngữ.
>
> **Ranh giới:** Chỉ áp dụng cho nhóm được mời; có thể trả về nhãn cũ. Dừng nếu xuất hiện hiểu nhầm mới về khái niệm dự án hoặc lỗi hiển thị.
>
> **Trách nhiệm:** PM soạn; người phụ trách trải nghiệm quyết định sau góp ý của thiết kế và hỗ trợ. Kết luận giả định: đồng ý thử trong một tuần.
>
> **Theo dõi:** PM xem việc hoàn thành bước tạo dự án và ghi nhận lý do vướng mắc khi kết thúc tuần. Nếu số người tham gia quá ít, báo chưa đủ căn cứ thay vì kết luận hiệu quả chỉ từ tỷ lệ tăng.

Ví dụ này không cần một bản yêu cầu sản phẩm dài vì chưa thay đổi chức năng cốt lõi hoặc cam kết giá trị. Nếu thuật ngữ đó xuất hiện trong hợp đồng, hóa đơn hoặc hệ thống phân quyền, phạm vi đánh giá phải được mở rộng.

### 5.2. Mức B: bản đề xuất gọn

```text
1. Câu hỏi quyết định, người quyết định và hạn phản hồi
2. Người dùng, vấn đề, số nền và nguồn bằng chứng
3. Kết quả mong muốn và giới hạn kết luận
4. Các lựa chọn, bao gồm giữ nguyên hoặc trì hoãn nếu có ý nghĩa
5. Đề xuất, đánh đổi và điều nằm ngoài phạm vi
6. Giả thuyết và kế hoạch kiểm chứng
7. Phụ thuộc, rủi ro và điều kiện dừng
8. Kết luận, công việc tiếp theo và lịch xem lại
```

Độ sâu nằm ở chất lượng so sánh, không ở số mục được điền. Với tính năng nhập tệp, thay vì viết “Cần xây bộ nhập dữ liệu để tăng chuyển đổi”, bản đề xuất cần giải thích:

- Người dùng nào đang nhập thủ công, tần suất và trở ngại thực tế.
- Vì sao nhập tệp là hướng nên thử hơn cải thiện thao tác từng mục hoặc cung cấp dịch vụ hỗ trợ.
- Định dạng nào được hỗ trợ trong thử nghiệm và điều gì chưa được cam kết.
- Thế nào là hoàn thành tác vụ, gồm cả dữ liệu nhập đúng chứ không chỉ tải tệp lên.
- Phải học được điều gì trước khi mở rộng đầu tư.

Một phần so sánh có thể ngắn như sau, với mọi giá trị là giả định học tập:

| Lựa chọn | Giá trị dự kiến | Điểm chưa chắc | Đánh đổi |
|---|---|---|---|
| Giữ cách nhập từng mục và cải thiện hướng dẫn | Ít thay đổi, dễ triển khai | Có giải quyết được nhu cầu nhập hàng trăm mục không? | Có thể chỉ giảm khó hiểu, không giảm khối lượng công việc |
| Thử nhập tệp cho một định dạng | Kiểm chứng khả năng giảm thao tác lặp | Người dùng có chuẩn bị được tệp và sửa được lỗi không? | Phải hỗ trợ thông báo lỗi, chưa đáp ứng mọi nguồn dữ liệu |
| Xây tích hợp tự động với nhiều nguồn | Có thể giảm thao tác nhiều hơn | Nhu cầu theo từng nguồn và chi phí duy trì chưa rõ | Phụ thuộc lớn, học chậm hơn nếu làm toàn bộ ngay |

Bản đề xuất có thể chọn thử nhập một định dạng để học về tác vụ và lỗi dữ liệu. Việc chưa chọn tích hợp tự động không đồng nghĩa phương án đó không có giá trị; nó có thể được xem lại khi có bằng chứng phù hợp.

### 5.3. Mức C: hồ sơ quyết định liên nhóm

Dùng một tài liệu chính để người quyết định nắm được toàn cảnh, sau đó liên kết tới các phần chuyên sâu có chủ sở hữu.

```text
BẢN ĐIỀU PHỐI CHÍNH
- Câu hỏi, phạm vi, người quyết định và mốc cần quyết định
- Vấn đề, phân khúc, giá trị và mức phù hợp với định hướng sản phẩm
- Đề xuất và các lựa chọn đã cân nhắc
- Bằng chứng, bất định và các giả định quan trọng
- Tác động đến người dùng, hoạt động và các nhóm liên quan
- Điều kiện bắt buộc trước khi thực hiện hoặc mở rộng
- Rủi ro còn lại, cách xử lý và người có thẩm quyền chấp nhận
- Kế hoạch triển khai theo giai đoạn, dừng, thu hẹp hoặc khôi phục
- Danh sách người rà soát theo phạm vi trách nhiệm
- Quyết định, điều kiện kèm theo, bất đồng còn lại và lịch xem lại

PHỤ LỤC LIÊN KẾT, CHỈ KHI ÁP DỤNG
- Phân tích người dùng và dữ liệu
- Thiết kế giải pháp, tác động dữ liệu và đánh giá chuyên môn
- Kế hoạch chuyển đổi, ra mắt và hỗ trợ
- Định nghĩa chỉ số, công cụ theo dõi và người phản ứng khi có vấn đề
```

Ví dụ: mở tính năng nhập tệp cho toàn bộ khách hàng đồng thời cho phép cập nhật dữ liệu đã tồn tại. Khi đó phải làm rõ nhiều vấn đề hơn bản thử nghiệm: bản ghi nào có thể bị ghi đè, ai được phép thực hiện, cách phát hiện sai, giới hạn khôi phục, mức sẵn sàng của hỗ trợ và điều kiện mở rộng. Một nút tắt tính năng chỉ ngăn hành động mới; nó không tự phục hồi dữ liệu đã bị thay đổi. Hồ sơ cần nêu khác biệt này để tránh coi khả năng tắt là bằng chứng đầy đủ về khả năng đảo ngược.

Nếu các câu hỏi quan trọng chưa được trả lời, kết quả hợp lệ có thể là chưa mở rộng, tiếp tục thử trong phạm vi hẹp hoặc thu hẹp chức năng. Hoàn tất tài liệu không tạo nghĩa vụ phải phát hành.

## 6. Đưa mẫu vào luồng ra quyết định

### Bước 1: đặt câu hỏi và chọn mức ban đầu

Người đề xuất nêu câu hỏi, kết quả mong muốn và các chiều ảnh hưởng. Người phụ trách quyết định xác nhận mức phù hợp. Nhóm có thể chọn mức cao hơn cho một khía cạnh mà không kéo toàn bộ tài liệu lên cùng độ dài, chẳng hạn bổ sung riêng đánh giá khôi phục dữ liệu.

Ghi lý do chọn mức bằng một câu. Điều này hữu ích khi phạm vi thay đổi sau đó, không cần một bảng chấm điểm phức tạp cho mọi yêu cầu.

### Bước 2: soạn phần lõi trước

Viết câu hỏi, vấn đề, căn cứ và lựa chọn trước khi mô tả chi tiết giải pháp. Nếu chưa xác định được quyết định nào đang chờ, chưa nên yêu cầu các nhóm khác hoàn thiện hàng loạt phụ lục.

Dùng các nhãn rõ ràng như “đã quan sát”, “giả định”, “chưa kiểm chứng” và “ngoài phạm vi”. Tránh dùng ngôn ngữ chắc chắn để che chỗ thiếu bằng chứng.

### Bước 3: rà soát theo trách nhiệm

Phân biệt các vai trò sau:

| Vai trò | Trách nhiệm |
|---|---|
| Người soạn | Tổng hợp nội dung và xử lý các câu hỏi còn mở |
| Người quyết định | Chọn phương án trong thẩm quyền và ghi rõ điều kiện |
| Người rà soát chuyên môn | Xác nhận hoặc nêu chặn trong phạm vi mình phụ trách |
| Người được tham vấn | Cung cấp thông tin hoặc quan điểm, không mặc định là người duyệt |
| Người thực thi và theo dõi | Đưa lựa chọn vào công việc, đo kết quả và báo khi cần xem lại |

Một người có thể giữ nhiều vai trò, nhưng cần biết lúc nào họ đang đưa ý kiến và lúc nào họ đang ra quyết định. Không biến mọi người được gắn tên thành người bắt buộc đồng ý.

Khi mời rà soát, chỉ rõ câu hỏi cần phản hồi và mốc mong muốn. Ví dụ: “Nhờ hỗ trợ xác nhận nhóm có xử lý được các lỗi trong giai đoạn thử không; nếu chưa, nêu loại lỗi và năng lực còn thiếu.” Cách này dễ hành động hơn “Mọi người xem giúp tài liệu”.

Không coi im lặng là chấp thuận đối với phần cần xác nhận rõ. Nếu đến mốc mà thiếu phản hồi bắt buộc, người điều phối dùng đường xử lý đã thống nhất: nhắc đúng người, báo người quyết định hoặc hoãn phạm vi liên quan.

### Bước 4: chốt và ghi dấu vết

Một trạng thái chờ góp ý, một ý kiến thuận và một quyết định chính thức phải được phân biệt. Có thể dùng vòng đời đơn giản:

```mermaid
flowchart TD
    A["Nháp: câu hỏi, mức và lõi thông tin"] --> B["Đang rà soát theo trách nhiệm"]
    B --> C{"Đủ căn cứ và xác nhận bắt buộc?"}
    C -->|Chưa| D["Bổ sung hoặc thu hẹp phạm vi"]
    D --> A
    C -->|Đủ| E["Người có thẩm quyền ghi quyết định"]
    E --> F{"Kết quả quyết định?"}
    F -->|Thực hiện có điều kiện| G["Liên kết công việc và theo dõi"]
    F -->|Hoãn hoặc không thực hiện| H["Ghi lý do và điều kiện mở lại"]
    G --> I["Xem lại kết quả và giới hạn dữ liệu"]
    I --> J{"Cần thay đổi quyết định?"}
    J -->|Có| K["Tạo bản ghi thay thế, giữ dấu vết"]
    K --> A
    J -->|Không| L["Kết thúc vòng theo dõi đã thống nhất"]
```

Tên trạng thái có thể thay đổi theo công cụ. Điều quan trọng là người đọc nhận ra quyết định đã có hay chưa, do ai và khi nào.

Phần kết luận cần lưu lựa chọn cuối cùng, lý do chính, điều kiện đi kèm và bất đồng đáng kể chưa được giải quyết. Không cần sao chép từng bình luận vào nhật ký. Nếu thay đổi lớn sau khi chốt, thêm bản ghi thay thế hoặc phần cập nhật có ngày; không sửa âm thầm để bản cũ trông như chưa từng tồn tại.

### Bước 5: nối quyết định với công việc và học hỏi

Liên kết hai chiều giữa bản ghi quyết định và công việc thực thi. Người thực hiện phải biết tài liệu nào đang có hiệu lực; người đọc tài liệu phải tìm được tiến độ và kết quả.

Đến mốc xem lại, ghi điều đã xảy ra so với giả thuyết, giới hạn của dữ liệu và hành động tiếp theo. Một kết quả kém kỳ vọng không tự chứng minh quy trình tài liệu sai. Cần phân biệt quyết định có căn cứ nhưng giả thuyết không đúng với quyết định được đưa ra khi thiếu thông tin lẽ ra có thể biết.

## 7. Quản trị thư viện mẫu mà không tạo thêm một tầng thủ tục

Product Operations thường giữ vai trò điều phối hệ thống mẫu: làm rõ cấu trúc, hỗ trợ cách dùng, phát hiện trùng lặp và cùng các nhóm cải tiến. Trách nhiệm này không mặc định trao cho Product Operations quyền duyệt mọi quyết định sản phẩm.

### Mỗi mẫu cần có phần hướng dẫn ngắn

Một mục trong thư viện mẫu nên nêu:

- Tên mẫu và loại quyết định phục vụ.
- Điều kiện dùng, điều kiện không dùng và điều kiện nâng mức.
- Lõi bắt buộc, các khối có điều kiện và ví dụ đã điền.
- Chủ sở hữu mẫu, phiên bản và ngày hiệu lực.
- Cách gửi phản hồi hoặc xin ngoại lệ.

Ví dụ đã điền thường giải thích tiêu chuẩn rõ hơn một trang dài chứa lời nhắc trừu tượng. Ví dụ cần được gắn nhãn minh họa, lược bỏ thông tin nhạy cảm và không tạo cảm giác các con số trong đó là mục tiêu bắt buộc cho mọi nhóm.

### Có một nguồn gốc, nhiều cách truy cập

Công cụ theo dõi công việc, tài liệu đề xuất và bản tổng hợp lộ trình có thể phục vụ những người đọc khác nhau. Không nhất thiết gom tất cả vào một công cụ, nhưng phải xác định nơi giữ bản gốc của từng loại thông tin.

Ví dụ:

| Thông tin | Nơi giữ bản gốc minh họa | Nơi khác chỉ nên hiển thị |
|---|---|---|
| Lý do ưu tiên và quyết định phạm vi | Bản ghi quyết định | Liên kết và tóm tắt trong lộ trình |
| Trạng thái thực thi | Công cụ quản lý công việc | Trạng thái hoặc liên kết trong bản ghi |
| Định nghĩa số đo | Danh mục chỉ số | Tên, mốc dữ liệu và liên kết trong bản đề xuất |
| Điều kiện sẵn sàng ra mắt | Danh sách kiểm tra có chủ sở hữu | Tóm tắt các điều kiện chưa đạt |

Nếu phải tóm tắt ở nơi khác, ghi mốc cập nhật hoặc dùng cơ chế đồng bộ đáng tin cậy. “Một nguồn gốc” là quy tắc về quyền sở hữu và tính nhất quán, không chỉ là lời kêu gọi mọi người dùng cùng một trang.

### Quản lý phiên bản và ngoại lệ

Khi sửa mẫu, ghi thay đổi có ảnh hưởng tới người dùng: thêm điều kiện khôi phục, làm rõ định nghĩa chỉ số hay bỏ phần trùng lặp. Tài liệu đã quyết định trước đó không nhất thiết phải chuyển sang mẫu mới chỉ để đồng nhất hình thức. Ưu tiên cập nhật khi quyết định được mở lại hoặc khi thiếu thông tin quan trọng cho công việc đang diễn ra.

Ngoại lệ cần có lý do, người chịu trách nhiệm và thời điểm xem lại. Ví dụ: trong sự cố cần hành động gấp, nhóm ghi tối thiểu lựa chọn, người quyết định, rủi ro và việc cần theo dõi; bổ sung phần căn cứ còn thiếu sau khi tình hình ổn định theo quy trình của tổ chức. Ngoại lệ không phải cách bỏ qua bước xác nhận bắt buộc.

### Quyền truy cập là một phần của thiết kế mẫu

Trường “bằng chứng” không đồng nghĩa được dán toàn bộ bản phỏng vấn, dữ liệu cá nhân hoặc điều khoản khách hàng vào nơi ai cũng đọc được. Dùng tóm tắt đã giảm dữ liệu nhạy cảm và liên kết tới nguồn có kiểm soát truy cập. Trước khi chia sẻ, kiểm tra cả tệp đính kèm, lịch sử chỉnh sửa và nội dung được nhúng.

Mặt khác, nếu người quyết định không truy cập được nguồn cần thiết thì mẫu cũng chưa dùng được. Cần chuẩn bị bản tổng hợp phù hợp quyền của người đọc hoặc cấp quyền qua quy trình được phép. Không chọn giữa việc lộ dữ liệu và việc đưa ra quyết định không có căn cứ.

## 8. Đánh giá hệ thống mẫu bằng chất lượng phối hợp và quyết định

Số tài liệu tạo ra hoặc tỷ lệ điền đủ ô không phản ánh đầy đủ giá trị. Có thể đạt mức tuân thủ rất cao nhưng người đọc vẫn phải họp lại để tìm người quyết định.

Một bộ tín hiệu cân bằng có thể gồm:

| Tín hiệu | Cách hiểu | Cẩn trọng khi diễn giải |
|---|---|---|
| Thời gian từ câu hỏi rõ ràng đến quyết định được ghi nhận | Mức trôi chảy của quy trình | Quyết định nhanh hơn có thể do phạm vi đơn giản hơn hoặc bỏ qua bước cần thiết |
| Công sức soạn và rà soát theo từng mức | Chi phí sử dụng mẫu | Không nên giảm bằng cách xóa bằng chứng quan trọng |
| Số lần phải hỏi lại về mục tiêu, trách nhiệm hoặc phạm vi | Khả năng truyền đạt | Cần phân biệt câu hỏi làm rõ hữu ích với thông tin lẽ ra phải có |
| Tỷ lệ phải làm lại do thiếu thông tin có thể biết trước | Chất lượng đầu vào quyết định | Không gộp với đổi hướng do học được điều mới |
| Khả năng tìm lại lý do quyết định và tài liệu đang có hiệu lực | Tính truy xuất | Có thể kiểm tra bằng vài tình huống tìm kiếm thực tế |
| Việc thực hiện các mốc xem lại | Khả năng khép vòng học hỏi | Đã mở tài liệu không có nghĩa đã đánh giá kết quả |

Phân nhóm theo mức A, B, C hoặc loại quyết định trước khi so sánh. Không lấy thời gian của quyết định liên nhóm để đánh giá trực tiếp với thay đổi nhãn giao diện.

Để thử cải tiến mẫu, chọn một phạm vi nhỏ, quan sát cách dùng và hỏi người soạn lẫn người đọc. Ví dụ, bỏ một mục trùng lặp nhưng giữ nguyên yêu cầu về rủi ro; sau một số quyết định, xem công sức có giảm mà các câu hỏi quan trọng vẫn được trả lời không. Đừng áp mẫu mới toàn tổ chức chỉ vì nó gọn hơn khi nhìn trên màn hình.

## Sản phẩm mẫu: bản quyết định thử nhập tệp từ đề xuất đến xem lại

### Bối cảnh và đầu vào

Tình huống sau hoàn toàn giả định và độc lập với các bài thực hành. Ứng dụng quản lý công việc Nhịp Nhóm đang cân nhắc nhập CSV. Trong mười cuộc phỏng vấn tuyển có chủ đích, sáu người kể rằng họ nhập lại danh sách công việc mỗi tuần; chưa quan sát khả năng tự chuẩn bị tệp của họ. Sáu người này nhận lời thử bằng dữ liệu giả lập trong dự án tách biệt. Nhóm cần chọn giữa cải thiện nhập từng mục, thử CSV hoặc xây ngay nhiều tích hợp.

Chọn mức B vì cần kiểm chứng hành vi và phối hợp PM, thiết kế, kỹ thuật, hỗ trợ. Không chọn mức A chỉ vì bản thử ít màn hình. Chưa cần hồ sơ ra mắt toàn bộ mức C vì quyết định hiện tại không cho ghi vào dữ liệu đang vận hành; thay đổi ranh giới đó sẽ mở một quyết định mới.

### Đầu ra hoàn chỉnh: bản ghi QD-NHAP-01

Các mã dưới đây chỉ là mã minh họa để thể hiện truy xuất giữa hiện vật, không phải liên kết tới hồ sơ có thật. Ngày D0 là ngày chốt; D1–D7 là tuần thử; D8 là ngày xem lại.

| Trường | Nội dung đã điền |
|---|---|
| Câu hỏi | Có thử nhập CSV cho sáu người được mời trong D1–D7 để kiểm chứng họ có tự chuẩn bị, sửa lỗi và nhập đúng danh sách vào dự án thử không? |
| Vấn đề và kết quả | Nhập lại từng công việc gây thao tác lặp. Kết quả cần kiểm chứng là hoàn thành đúng tác vụ nhập hàng loạt, không phải chỉ tải được tệp lên. |
| Căn cứ | Tổng hợp NC-01: sáu trong mười người phỏng vấn kể có nhu cầu lặp lại. Chỉ là tín hiệu từ mẫu tuyển có chủ đích, chưa phải nhu cầu của toàn thị trường. |
| Giả thuyết | Mẫu CSV và lỗi theo dòng giúp người thử chuẩn bị tệp, tự sửa và hoàn thành nhập đúng mà không cần người điều phối chỉ cách sửa. |
| Các lựa chọn | Cải thiện hướng dẫn nhập từng mục: ít thay đổi nhưng chưa giải quyết thao tác hàng loạt. Thử một định dạng CSV: học nhanh về tác vụ nhưng chưa hỗ trợ mọi nguồn. Xây nhiều tích hợp: phạm vi lớn, chưa có căn cứ để chọn nguồn và chịu chi phí duy trì. |
| Đề xuất và ngoài phạm vi | Chọn thử CSV gồm tiêu đề và hạn công việc trong dự án thử tách biệt. Không cập nhật công việc cũ, không mở cho toàn bộ khách hàng, không tự sửa nội dung tệp thay người dùng. |
| Điều kiện trước khi thử | Kỹ thuật xác nhận tách biệt dữ liệu và chặn tệp không hợp lệ theo KT-01; thiết kế xác nhận người dùng thấy dòng lỗi theo TK-01; hỗ trợ có hướng dẫn và kênh tiếp nhận theo HT-01. Chỉ dùng dữ liệu giả lập theo hướng dẫn thử. Thiếu bất kỳ xác nhận bắt buộc nào thì chưa mời dùng bản thử. |
| Trách nhiệm | PM Lan soạn, điều phối và theo dõi. Trưởng sản phẩm Minh quyết định trong thẩm quyền giả định. Kỹ thuật An, thiết kế Hà, hỗ trợ Bình xác nhận đúng phần chuyên môn; không thay nhau xác nhận. |
| Kế hoạch đo | Quan sát sáu phiên trong D1–D7; mẫu số là cả sáu người bắt đầu tác vụ. Tử số là số người nhập đúng toàn bộ danh sách đã giao, tự xử lý lỗi và không được chỉ cách sửa. Người bỏ dở vẫn nằm trong mẫu số. PM ghi riêng loại lỗi và mức trợ giúp. |
| Quy tắc xem lại | Ngưỡng học tập đặt trước: ít nhất 5/6 người hoàn thành như định nghĩa và không có ghi sai đích hoặc lộ dữ liệu. Đạt ngưỡng chỉ cho phép đề xuất vòng thử tiếp theo; không tự cho phép phát hành rộng hay kết luận có ý nghĩa thống kê. Chưa đủ sáu phiên thì báo chưa đủ dữ kiện. |
| Dừng và xử lý | Nếu ghi sai đích hoặc phát hiện dữ liệu thật, kỹ thuật dừng nhập mới, cô lập phần thử và xác minh phạm vi; PM báo người quyết định theo đường nội bộ đã thống nhất. Chỉ bật lại khi có xác nhận điều kiện an toàn liên quan. Dừng chức năng không đồng nghĩa xóa được dữ liệu đã phát sinh. |
| Kết luận D0 | Minh đồng ý thử trong đúng ranh giới trên sau khi KT-01, TK-01 và HT-01 được xác nhận tại D0. Không đồng ý xây nhiều tích hợp hoặc mở cập nhật dữ liệu cũ ở thời điểm này. Lý do: cần kiểm chứng thao tác thực tế trước khi tăng cam kết. |
| Truy xuất và quyền đọc | QD-NHAP-01 giữ lý do; CV-NHAP-01 giữ trạng thái thực thi và dẫn ngược về quyết định; DO-NHAP-01 giữ định nghĩa cùng kết quả đo theo mốc. Bản ghi chia sẻ nội bộ dùng tổng hợp giảm dữ liệu; ghi chú từng phiên chỉ cho người được phép nghiên cứu. |
| Mốc xem lại | Lan tổng hợp tại D8, Minh quyết định bước tiếp. Mọi yêu cầu cập nhật dữ liệu đang vận hành phải quay lại đánh giá ảnh hưởng, khôi phục và mức tài liệu, không thêm âm thầm vào CV-NHAP-01. |

**Bản cập nhật D8, vẫn là dữ liệu giả định:** Có đủ sáu phiên; bốn người hoàn thành độc lập, hai người cần chỉ cách sửa định dạng ngày; không quan sát ghi sai đích hoặc lộ dữ liệu trong sáu phiên. Kết quả 4/6 thấp hơn ngưỡng 5/6 nên không tuyên bố đạt. Minh chọn cải thiện hướng dẫn định dạng ngày và mở đề xuất vòng thử giới hạn mới; chưa mở rộng. Lan gắn bản cập nhật vào QD-NHAP-01 và liên kết công việc sửa hướng dẫn. Việc không quan sát sự cố trong mẫu nhỏ không chứng minh rủi ro bằng không.

### Phân tích thiết kế và nhánh ngoại lệ

1. **Một câu hỏi, một ranh giới quyết định:** Quyết định thử CSV tách khỏi quyết định phát hành rộng. Nhờ vậy, học được ở mẫu nhỏ không bị biến thành quyền mở toàn bộ sản phẩm.
2. **Lõi chung cộng khối có điều kiện:** Lõi giữ căn cứ, lựa chọn, kết luận; khối kiểm chứng định nghĩa hoàn thành, khối phụ thuộc ghi xác nhận, khối rủi ro xử lý tệp và dữ liệu. Không yêu cầu lặp lại toàn bộ thiết kế kỹ thuật trong bản ghi sản phẩm.
3. **Kết luận khớp bằng chứng:** Ngưỡng và mẫu số được chốt trước; 4/6 dẫn đến sửa và thử lại, không đổi tiêu chí sau khi thấy kết quả. Dữ liệu phỏng vấn và quan sát phiên thử trả lời hai câu hỏi khác nhau.
4. **Lý do, tiến độ và kết quả có nơi giữ gốc riêng:** Các mã liên kết ngăn bản tóm tắt lộ trình trở thành một bản sao khó cập nhật; quyền đọc nguồn nghiên cứu được kiểm tra độc lập với quyền đọc quyết định.

**Ngoại lệ trước D1:** Nếu hỗ trợ chưa xác nhận HT-01, trạng thái là chờ đủ điều kiện, dù Minh đã đồng ý về hướng thử. Lan ghi phần thiếu và mốc xử lý, không coi im lặng là chấp thuận. **Biên về phạm vi:** Nếu có yêu cầu cho bản thử ghi đè công việc thật, nhóm dừng mở phạm vi đó, đánh giá lại mức C và khả năng khôi phục; không dùng việc bản thử CSV đã được duyệt để bỏ qua quyết định mới.

## Lỗi thường gặp và cách sửa

### Một mẫu dài dùng cho tất cả

**Biểu hiện:** Quyết định nhỏ bị kéo dài vì phải hoàn thành mọi đề mục.

**Nguyên nhân / hệ quả:** Đồng nhất tính nhất quán với độ dài làm chi phí soạn vượt giá trị quyết định và che khuất rủi ro thật giữa nhiều ô không liên quan.

**Cách sửa:** Giữ lõi thông tin và dùng khối có điều kiện. Công bố rõ khi nào một bản ghi ngắn là đủ. Khi bỏ một mục, vẫn bảo toàn câu hỏi mà mục đó phải trả lời nếu tình huống thực sự cần.

**Sai → Đúng:** “Đổi nhãn cũng phải điền toàn bộ hồ sơ ra mắt” → “Ghi lõi mức A; thêm khối ra mắt chỉ khi có nhu cầu phối hợp hoặc tác động tương ứng”.

### Quá nhiều mẫu theo tên nhóm

**Biểu hiện:** Mỗi nhóm có một mẫu đề xuất gần giống nhau, nhưng “chủ sở hữu”, “người duyệt” và “người phụ trách” mang nghĩa khác nhau.

**Nguyên nhân / hệ quả:** Tách mẫu theo sơ đồ tổ chức trước khi thống nhất nghĩa khiến việc chuyển giao phải giải thích lại trách nhiệm và dễ bỏ sót người quyết định.

**Cách sửa:** Chuẩn hóa ngôn ngữ trách nhiệm và loại quyết định trước. Chỉ tách mẫu khi nhu cầu thông tin thực sự khác, không chỉ vì hai nhóm dùng hai công cụ.

**Sai → Đúng:** “Nhóm nào cũng tự định nghĩa người duyệt” → “Dùng chung nghĩa người quyết định; ánh xạ trường của từng công cụ vào nghĩa đó”.

### Tài liệu chỉ mô tả phương án được thích

**Biểu hiện:** Bản đề xuất rất chi tiết nhưng không cho thấy vì sao nên làm lúc này hoặc phải bỏ cơ hội nào khác.

**Nguyên nhân / hệ quả:** Viết để bảo vệ giải pháp đã thích tạo thiên lệch xác nhận; người quyết định không nhìn thấy chi phí cơ hội hoặc cách học ít tốn kém hơn.

**Cách sửa:** Thêm lựa chọn giữ nguyên, trì hoãn hoặc một cách giải quyết khác khi có ý nghĩa. Ghi đánh đổi và chi phí cơ hội, không dựng phương án yếu chỉ để đề xuất chính có vẻ hợp lý.

**Sai → Đúng:** “Phải xây nhiều tích hợp” → “So sánh thử một định dạng, cải thiện nhập tay và xây tích hợp theo giá trị, bất định, chi phí duy trì”.

### Mẫu đã điền được coi là đã được thông qua

**Biểu hiện:** Công việc bắt đầu dù người có thẩm quyền chưa đưa ra kết luận.

**Nguyên nhân / hệ quả:** Trộn trạng thái soạn thảo với quyền quyết định tạo sự chấp thuận giả và có thể đẩy nhóm vào cam kết chưa được phép.

**Cách sửa:** Tách trạng thái tài liệu khỏi kết quả quyết định. Phần kết luận phải có người, thời điểm và điều kiện rõ ràng. Hoàn thành hình thức không thay thế thẩm quyền.

**Sai → Đúng:** “Đủ ô nên được triển khai” → “Đang rà soát; chỉ triển khai sau kết luận được ghi nhận và các điều kiện bắt buộc đạt”.

### Đánh đồng tắt tính năng với khôi phục đầy đủ

**Biểu hiện:** Tài liệu ghi “có thể quay lại” nhưng không xét dữ liệu đã thay đổi hoặc thông báo đã gửi.

**Nguyên nhân / hệ quả:** Chỉ xét thao tác giao diện mà bỏ hậu quả đã phát sinh làm nhóm đánh giá thấp tính khó đảo ngược và thiếu người chịu trách nhiệm xử lý.

**Cách sửa:** Mô tả cụ thể phần nào có thể ngăn tiếp diễn, phần nào có thể phục hồi và phần nào không thể hoàn tác. Chọn mức và người rà soát dựa trên hậu quả còn lại.

**Sai → Đúng:** “Có nút tắt nên rủi ro thấp” → “Nút tắt chặn lần nhập mới; dữ liệu đã ghi đè cần đánh giá phục hồi riêng trước khi mở rộng”.

### Dùng khuôn mẫu để tạo sự chắc chắn giả

**Biểu hiện:** Điền một ước lượng doanh thu hoặc một điểm ưu tiên mà không có nguồn, chỉ để vượt qua trường bắt buộc.

**Nguyên nhân / hệ quả:** Mẫu không cho phép biểu thị bất định khuyến khích số liệu có vẻ chính xác nhưng thiếu căn cứ, khiến cam kết lớn dựa trên độ tin cậy giả.

**Cách sửa:** Cho phép ghi chưa biết, khoảng ước lượng có căn cứ và kế hoạch giảm bất định. Khi chưa đủ bằng chứng cho một cam kết lớn, có thể quyết định học thêm trong phạm vi nhỏ hơn.

**Sai → Đúng:** “Điền một mức tăng doanh thu bất kỳ cho đủ mẫu” → “Chưa có căn cứ ước lượng; giao người xác minh và quyết định phạm vi kiểm chứng trước”.

### Ghi xong rồi bỏ quên

**Biểu hiện:** Nhóm tìm thấy bản đề xuất nhưng không biết tính năng đã phát hành, bị dừng hay đã đổi hướng.

**Nguyên nhân / hệ quả:** Thiếu chủ sở hữu sau quyết định và liên kết thực thi làm bản cũ tiếp tục được dùng như hướng dẫn còn hiệu lực, đồng thời mất cơ hội học từ kết quả.

**Cách sửa:** Gắn người theo dõi, mốc xem lại và liên kết thực thi ngay khi chốt. Khi có quyết định thay thế, đánh dấu bản cũ và dẫn sang bản mới thay vì xóa dấu vết lý do.

**Sai → Đúng:** “Theo dõi thêm” → “PM tổng hợp tác vụ hoàn thành vào ngày xem lại đã ghi; bản ghi dẫn sang công việc và kết quả đo theo mốc”.

## Bài thực hành

Bạn phụ trách vận hành sản phẩm cho một ứng dụng quản lý công việc dành cho nhóm nhỏ. Bốn bài dưới đây dùng dữ kiện giả định độc lập; không cộng dồn người dùng, mẫu số hoặc kết quả giữa các bài và sản phẩm mẫu.

### Bài 1. Chọn mức cho quyết định hẹp

**Đầu vào A:** Nhóm muốn đổi một câu hướng dẫn trong bước tạo dự án cho 25 người được mời thử. Không thay đổi quyền, dữ liệu, giá hoặc cam kết; có thể trả lại câu cũ. Trong buổi kiểm tra với tám người, năm người hỏi lại ý nghĩa thuật ngữ. PM có thể quan sát tác vụ trong tuần thử.

**Đầu ra:** Chọn mức ban đầu và giải thích bằng ba chiều ảnh hưởng. Viết bản ghi 7–9 dòng gồm câu hỏi, vấn đề, căn cứ và giới hạn, lựa chọn thay thế, phạm vi, vai trò, kết luận dự kiến và cách theo dõi. Vai trò hoặc ngưỡng bạn bổ sung phải ghi là đề xuất, không giả vờ đã được xác nhận.

### Bài 2. Thiết kế bản đề xuất khi còn bất định

**Đầu vào B:** Nhóm cân nhắc đầu tư thử tính năng nhập công việc từ một định dạng tệp. Mười hai khách hàng đã được phỏng vấn, trong đó bảy khách hàng có thao tác nhập lặp lại. Chưa biết họ có chuẩn bị đúng định dạng hay không. PM, thiết kế, kỹ thuật và hỗ trợ cần thống nhất phạm vi thử. Bản thử chỉ tạo dự án dùng thử tách biệt, không ghi vào dữ liệu đang vận hành của khách hàng. Cần đánh giá cách xử lý tệp trước khi cho phép sử dụng.

**Đầu ra:** Chọn mức, viết câu hỏi quyết định và giả thuyết chính; so sánh ít nhất hai lựa chọn thực chất. Chọn các khối bổ sung và nêu đầu ra cần có của mỗi khối. Định nghĩa một tác vụ hoàn thành cùng cách xử lý người cần trợ giúp; không dùng lượt tải tệp làm thành công mặc định.

### Bài 3. Xử lý ngoại lệ chưa đủ điều kiện mở rộng

**Đầu vào C:** Nhóm muốn mở tính năng nhập tệp cho toàn bộ khách hàng và cho phép cập nhật các công việc đã tồn tại. Kết quả thử trước đây chỉ phản ánh một định dạng và nhóm được mời. Chưa xác nhận khả năng khôi phục mọi thay đổi dữ liệu. Hỗ trợ chưa hoàn thành hướng dẫn; kỹ thuật chưa xác nhận đầy đủ điều kiện mở rộng.

**Đầu ra:** Chọn mức và giải thích vì sao không thể suy từ kích thước giao diện. Lập bảng ít nhất bốn điều kiện còn thiếu với vai trò cần xác nhận; viết kết luận quyết định hiện tại và điều kiện mở lại. Nêu cách ghi dấu vết nếu đã có bản đề xuất được đồng ý về hướng nhưng chưa được phép mở rộng.

### Bài 4. Đánh giá và quản trị phiên bản mẫu

**Đầu vào D:** Product Operations thử mẫu v2 cho tám quyết định mức B, so với tám quyết định mức B dùng v1 ở kỳ trước. Phạm vi nhìn chung tương tự nhưng chưa kiểm soát khác biệt giữa nhóm và độ khó. Trung vị tổng công sức soạn, rà soát giảm từ 90 xuống 60 phút mỗi quyết định; số quyết định phải làm lại do thiếu thông tin có thể biết trước tăng từ 1/8 lên 3/8; số quyết định được xem lại đúng mốc giảm từ 6/8 xuống 3/8. Có một tài liệu v1 đã chốt và vẫn đang thực thi; một nhóm xin bỏ khối phụ thuộc vì nói rằng “cần chạy nhanh”.

**Đầu ra:** Chọn hai tín hiệu để đánh giá thay đổi, diễn giải số liệu và đề xuất có áp dụng v2 toàn tổ chức hay không. Nêu ba quy tắc quản trị: khi nào chuyển tài liệu đang thực thi sang mẫu mới, xử lý yêu cầu ngoại lệ ra sao và giữ nơi gốc của quyết định thế nào. Không coi quan sát trước–sau là bằng chứng nhân quả đã được kiểm chứng.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

**Bài 1.** A có thể bắt đầu ở mức A: phạm vi thử hẹp, dễ đảo ngược và quan sát được tác vụ. Không diễn giải năm trên tám thành tỷ lệ đại diện cho toàn bộ khách hàng. Bản ghi có thể gồm:

1. Câu hỏi: Có thử câu hướng dẫn mới cho 25 người được mời trong một tuần không?
2. Vấn đề: Người thử chưa hiểu thuật ngữ nên cần trợ giúp ở bước tạo dự án.
3. Căn cứ: Năm trong tám người kiểm tra đã hỏi lại; mẫu nhỏ, chưa đại diện cho toàn bộ người dùng.
4. Lựa chọn: Thử câu mới; phương án khác là giữ câu cũ và thêm giải thích, nhưng có thể che tác động riêng của thuật ngữ.
5. Phạm vi: Không đổi quyền, dữ liệu, giá hay cam kết; trả lại câu cũ nếu có hiểu nhầm mới.
6. Trách nhiệm đề xuất: PM soạn và theo dõi; người phụ trách trải nghiệm quyết định sau góp ý thiết kế, hỗ trợ; cần xác nhận vai trò trước khi thử.
7. Kết luận dự kiến: Cho thử trong giới hạn trên, chỉ có hiệu lực khi người quyết định ghi nhận rõ; đây chưa phải chấp thuận thực tế.
8. Theo dõi đề xuất: PM ghi tác vụ hoàn thành, nhu cầu trợ giúp và loại hiểu nhầm, xem lại cuối tuần; báo chưa đủ dữ kiện nếu ít người thực sự tham gia.

Giữ lõi này thay vì yêu cầu hồ sơ dài vì hậu quả và phụ thuộc hiện tại còn hẹp. Nếu phạm vi ảnh hưởng đổi, phải đánh giá mức lại.

**Bài 2.** B phù hợp với mức B ban đầu. Có bất định về giá trị sử dụng thực tế và cách chuẩn bị tệp, đồng thời cần nhiều vai trò phối hợp. Việc chưa tác động dữ liệu vận hành giúp giới hạn một phần hậu quả, nhưng không loại bỏ yêu cầu xem xét cách xử lý tệp và thông tin trong tệp.

Câu hỏi có thể là: “Có nên làm bản thử nhập một định dạng vào dự án dùng thử tách biệt để kiểm chứng khả năng hoàn thành tác vụ nhập hàng loạt trước khi quyết định đầu tư mở rộng không?”

Giả thuyết chính: người dùng thuộc nhóm có nhu cầu nhập lặp lại có thể chuẩn bị tệp, hiểu lỗi và hoàn thành tác vụ với ít trợ giúp hơn cách hiện tại. Đây là giả thuyết cần quan sát, chưa được xác nhận bởi bảy cuộc phỏng vấn.

Các lựa chọn gồm cải thiện cách nhập từng mục, thử một định dạng hoặc trì hoãn xây dựng để quan sát cách khách hàng chuẩn bị dữ liệu. Thử một định dạng giúp học về lỗi thực tế nhưng phải đầu tư thông báo lỗi; cải thiện nhập từng mục ít thay đổi hơn nhưng có thể không giải quyết khối lượng lặp; quan sát thêm giảm bất định nhưng trì hoãn việc cung cấp giá trị.

Khối kiểm chứng cần nêu cách tuyển người, điều kiện thử, tiêu chí đánh giá và giới hạn kết luận; khối phụ thuộc cần chỉ rõ đầu ra của kỹ thuật, thiết kế và hỗ trợ; khối rủi ro cần xử lý việc tiếp nhận tệp phù hợp phạm vi. Một định nghĩa hoàn thành đề xuất là nhập đúng toàn bộ bộ dữ liệu thử đã giao vào đúng dự án, tự xử lý lỗi mà không được chỉ cách sửa. Người cần trợ giúp vẫn nằm trong mẫu số người bắt đầu, được ghi riêng là hoàn thành có trợ giúp, không được tính là hoàn thành độc lập. Cần thống nhất ngưỡng trước phiên thử thay vì tự đặt sau khi có kết quả.

**Bài 3.** C cần mức C hoặc ít nhất một hồ sơ phối hợp có độ sâu tương ứng trước khi mở rộng. Phạm vi toàn bộ khách hàng, ghi đè dữ liệu và chưa rõ khôi phục quan trọng hơn số màn hình của tính năng.

| Điều kiện cần có | Vai trò xác nhận đề xuất | Vì sao cần |
|---|---|---|
| Quyền cập nhật, xử lý xung đột và sai định dạng | Kỹ thuật cùng chủ sở hữu dữ liệu | Giảm nguy cơ sửa nhầm dữ liệu đang dùng |
| Khả năng phát hiện, khôi phục và hậu quả không thể hoàn tác | Kỹ thuật, chủ sở hữu dữ liệu và người có thẩm quyền chấp nhận rủi ro còn lại | Nút tắt không phục hồi thay đổi cũ |
| Phạm vi bằng chứng thử và điều kiện mở rộng | PM, phân tích hoặc nghiên cứu và người quyết định sản phẩm | Mẫu mời một định dạng chưa đại diện cho mọi trường hợp |
| Hướng dẫn hỗ trợ, phân công tiếp nhận và phản ứng | Người phụ trách hỗ trợ cùng vận hành liên quan | Tránh mở rộng khi chưa có năng lực xử lý lỗi |
| Giám sát, ngưỡng dừng và người phản ứng | Kỹ thuật, PM và hỗ trợ theo phạm vi | Biết ai hành động khi vượt điều kiện đã thống nhất |

PM tổng hợp đề xuất; người có thẩm quyền về sản phẩm quyết định trong phạm vi được giao. Vai trò bảo mật hoặc chuyên môn khác tham gia theo bản chất dữ liệu và quy trình tổ chức. Thiếu thông tin khôi phục và sẵn sàng vận hành là lý do để chưa mở rộng, không phải chỗ trống có thể điền bằng một lời hứa chung chung.

Kết luận hợp lệ hiện tại: chưa cho cập nhật dữ liệu vận hành hoặc mở toàn bộ; chỉ tiếp tục phạm vi thử tách biệt nếu điều kiện của phạm vi đó còn được đáp ứng. Mở lại khi có xác nhận chuyên môn, kế hoạch xử lý hậu quả và điều kiện ra mắt đầy đủ. Bản ghi phải phân biệt “đồng ý về hướng” với “được phép thực hiện”; thêm kết luận có ngày, người quyết định và các điều kiện chặn còn mở. Nếu thay thế kết luận cũ, dẫn hai chiều giữa bản cũ và bản mới, không sửa âm thầm.

**Bài 4.** Hai tín hiệu chính có thể là công sức soạn, rà soát và số lần làm lại do thiếu thông tin có thể biết trước. Trung vị giảm 30 phút nhưng việc làm lại tăng từ 1/8 lên 3/8, nên chưa thể nói mẫu tốt hơn. Tỷ lệ xem lại giảm từ 6/8 xuống 3/8 là tín hiệu bổ trợ cho khả năng đang tiết kiệm thời gian bằng cách bỏ một phần cần thiết. Chưa áp dụng v2 toàn tổ chức; tìm mục đã bị bỏ, đọc nguyên nhân từng lần làm lại và thử sửa trong phạm vi nhỏ. Mẫu nhỏ, nhóm khác nhau và độ khó chưa được kiểm soát không cho phép quy toàn bộ thay đổi cho v2.

Ba quy tắc quản trị:

1. Tài liệu v1 đã chốt không phải chuyển chỉ để đẹp hình thức; bổ sung nếu thiếu thông tin quan trọng cho thực thi hoặc khi quyết định được mở lại. Giữ phiên bản và ngày hiệu lực để biết căn cứ lúc chốt.
2. Không bỏ khối phụ thuộc chỉ vì muốn nhanh. Kiểm tra có phụ thuộc thật không; nếu không áp dụng thì ghi lý do có thể kiểm chứng. Ngoại lệ thực sự cần người chịu trách nhiệm, phạm vi, rủi ro và mốc xem lại, không được bỏ xác nhận bắt buộc.
3. Quy định bản ghi giữ lý do và kết luận; công cụ công việc giữ tiến độ và liên kết ngược; nơi khác chỉ tóm tắt có mốc cập nhật. Như vậy thay mẫu không tạo ra hai quyết định đang có hiệu lực khác nhau.

Kết hợp kiểm tra dấu vết quyết định và việc thực hiện mốc xem lại để tránh kết luận “càng nhanh càng tốt”. Chỉ so sánh các quyết định có độ phức tạp tương đối gần nhau và đọc nguyên nhân, không chỉ đọc số trung bình.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một thay đổi chỉ có một dòng chữ vẫn có thể cần đánh giá ở mức cao hơn mức A?
2. Lõi thông tin chung khác khối bổ sung theo điều kiện ở điểm nào? Có phải tài liệu mức C phải sao chép tất cả phụ lục không?
3. “Chưa biết mức ảnh hưởng” và “mức ảnh hưởng thấp” có thể được xử lý như nhau không? Vì sao?
4. Điền đủ mẫu, được tham vấn và được người có thẩm quyền quyết định khác nhau thế nào?
5. Khi một quyết định có căn cứ cho kết quả không như dự kiến, có nên kết luận ngay rằng mẫu tài liệu thất bại không?
6. “Một nơi giữ bản gốc” có buộc tất cả thông tin phải nằm trong cùng một công cụ không? Điều gì xảy ra nếu bảng số liệu được liên kết thay đổi mà không lưu mốc lúc quyết định?

### Đáp án gợi ý cho câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6 sau khi tự trả lời</summary>

1. Một dòng có thể thay đổi ý nghĩa đồng ý sử dụng dữ liệu, giá hoặc cam kết. Hậu quả, tính khó đảo ngược và nhu cầu rà soát, chứ không số ký tự, quyết định độ sâu cần có.
2. Lõi bảo đảm mọi quyết định có câu hỏi, căn cứ, lựa chọn, trách nhiệm, kết luận và theo dõi; khối bổ sung giải quyết nhu cầu như kiểm chứng, phụ thuộc hoặc khôi phục khi được kích hoạt. Mức C dùng bản điều phối dẫn tới phụ lục có chủ sở hữu, không cần chép lại vì sao chép làm tăng sai lệch phiên bản.
3. Không. “Chưa biết” là bất định cần người xác minh và mốc trả lời; coi nó là thấp sẽ làm bỏ phần rủi ro trước khi có căn cứ. Có thể tạm giới hạn phạm vi trong khi thu thập thông tin, nhưng không bỏ điều kiện xác nhận bắt buộc.
4. Điền đủ là trạng thái chuẩn bị thông tin; tham vấn là cung cấp ý kiến; quyết định là lựa chọn được người có thẩm quyền ghi nhận kèm điều kiện. Chúng không thay thế nhau, nên bình luận thuận hoặc im lặng không tự tạo quyền thực hiện.
5. Không. Cần phân biệt giả thuyết sai dù quyết định có căn cứ với lỗi do bỏ sót thông tin có thể biết trước. Mẫu tốt giúp truy xuất lập luận và học từ kết quả, không bảo đảm mọi giả thuyết đều đúng.
6. Không. Mỗi loại thông tin có thể có nơi gốc khác nhau nếu quyền sở hữu và liên kết rõ. Nếu chỉ dẫn tới bảng luôn thay đổi, người xem sau không tái dựng được căn cứ tại lúc chốt; cần lưu mốc hoặc bản chụp kết quả phù hợp quyền truy cập.

</details>

## Checklist nghiệm thu

- [ ] Câu hỏi nêu rõ lựa chọn cần chốt, phạm vi và thời điểm, không chỉ là tên dự án.
- [ ] Lý do chọn mức A, B hoặc C dựa trên các chiều ảnh hưởng; điều chưa biết có người xác minh và mốc trả lời.
- [ ] Lõi thông tin trả lời được vấn đề người dùng, căn cứ, lựa chọn, trách nhiệm, kết luận và theo dõi mà không phải hỏi lại người soạn.
- [ ] Mỗi khối bổ sung có điều kiện kích hoạt; mục không áp dụng quan trọng có lý do kiểm chứng được.
- [ ] Quan sát, giả thuyết và lựa chọn được phân biệt; số liệu có đối tượng, nguồn, thời gian và giới hạn suy luận.
- [ ] Người quyết định và người rà soát bắt buộc đã xác định; không coi tài liệu đầy đủ hoặc im lặng là chấp thuận.
- [ ] Kết luận có người, ngày, điều kiện thực hiện và trạng thái chặn còn mở; chưa đủ điều kiện thì không mở rộng phạm vi.
- [ ] Phương án dừng nêu được hậu quả đã phát sinh, giới hạn khôi phục và người phản ứng, không chỉ nêu nút tắt.
- [ ] Bản ghi và công việc thực thi dẫn hai chiều; nơi giữ bản gốc, phiên bản hiệu lực và cách thay thế bản cũ đều rõ.
- [ ] Quyền đọc bản tóm tắt, nguồn bằng chứng, tệp đính kèm và lịch sử chỉnh sửa đã được kiểm tra phù hợp người nhận.
- [ ] Người theo dõi, định nghĩa tín hiệu, mẫu số và mốc xem lại đã có; kết quả nhỏ hoặc thiếu không bị diễn giải thành bảo đảm phát hành.
- [ ] Cải tiến mẫu được đánh giá bằng cả công sức và chất lượng quyết định; ngoại lệ có chủ sở hữu, lý do và mốc xem lại.

## Kết luận thực hành

Chuẩn hóa mẫu tài liệu vừa đủ là thiết kế một cơ chế phối hợp: mọi quyết định có lõi thông tin dễ tìm, còn phần phân tích được mở rộng khi bất định, ảnh hưởng, phụ thuộc hoặc hậu quả đòi hỏi.

Một hệ thống tốt cho phép nhóm giải thích ngắn gọn tại sao một quyết định nhỏ chỉ cần bản ghi nhanh, trong khi một quyết định khó đảo ngược cần bằng chứng, người rà soát và điều kiện triển khai rõ hơn. Khi tài liệu nối được vấn đề người dùng, lựa chọn sản phẩm, việc thực thi và kết quả quan sát, Product Operations mới giảm được công việc lặp mà vẫn giữ chất lượng ra quyết định.

## Tài liệu tham khảo

- [Atlassian Team Playbook: DACI Decision-Making Framework](https://www.atlassian.com/team-playbook/plays/daci)
  - Tra cứu cách phân biệt người điều phối, người quyết định, người đóng góp chuyên môn và người cần được thông tin khi thiết kế phần trách nhiệm trong mẫu.
- [Atlassian Team Playbook: Project Poster](https://www.atlassian.com/team-playbook/plays/project-poster)
  - Tra cứu mẫu làm rõ vấn đề, giả định, kiểm chứng và kế hoạch; dùng để đối chiếu cách tài liệu phát triển theo mức hiểu biết thay vì điền toàn bộ ngay từ đầu.
- [AWS Prescriptive Guidance: Best practices for using architectural decision records](https://docs.aws.amazon.com/prescriptive-guidance/latest/architectural-decision-records/best-practices.html)
  - Tra cứu thực hành ghi nhận và quản lý quyết định. Đây là tài liệu cho quyết định kiến trúc, dùng tham chiếu về bản ghi và quá trình rà soát, không phải chuẩn bắt buộc cho mọi quyết định sản phẩm.

Khung mức A/B/C và các ngưỡng minh họa trong bài là cách tổng hợp thực hành để hiệu chỉnh tại nhóm, không phải phân loại chính thức được các nguồn trên ban hành.
