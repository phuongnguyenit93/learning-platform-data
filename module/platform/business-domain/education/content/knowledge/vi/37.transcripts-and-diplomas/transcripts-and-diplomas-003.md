# Bảng điểm song ngữ và tên học phần theo phiên bản

> **Trọng tâm bài học:** Chọn đồng thời tên Việt, tên Anh và kết quả học tập từ đúng phiên bản áp dụng cho từng dòng bảng điểm. **Nguyên tắc cốt lõi:** Tên dịch, điểm và lần phát hành là các đối tượng có lịch sử riêng; dữ liệu mới không tự cho phép viết lại nội dung đã cấp.

## Mục tiêu học tập

- Phân biệt phiên bản học phần, bộ tên song ngữ, kết quả và chính sách phát hành.
- Đối chiếu cặp tên với chương trình của khóa, lần đăng ký hoặc quyết định công nhận tạo ra dòng kết quả.
- Thiết kế luồng chặn khi thiếu bản dịch, chồng phạm vi hoặc nguồn thay đổi trong lúc duyệt.
- Lập đầu ra song ngữ nhất quán cho học lại, phúc khảo và công nhận khác tín chỉ nguồn.
- Kiểm chứng cấp thêm, cập nhật và đính chính mà giữ nguyên bằng chứng của lần phát hành trước.

## 1. Phạm vi và kết quả học tập

Bảng điểm song ngữ trình bày cùng một kết quả học tập bằng hai ngôn ngữ. Hai cột ngôn ngữ phải chỉ đến cùng học phần, cùng số tín chỉ và cùng kết quả được công nhận; không được biến thành hai cách hiểu khác nhau về quá trình học của người học.

Trong nghiệp vụ quản lý đào tạo, tên hiện tại trong danh mục học phần có thể khác tên tại thời điểm sinh viên theo học. Tên tiếng Anh cũng có thể được phê duyệt muộn, được sửa lỗi dịch hoặc thay đổi cùng nội dung chương trình. Vì vậy, bài toán không dừng ở việc thêm cột tiếng Anh khi xuất PDF. Cơ sở đào tạo phải xác định:

- Học phần và phiên bản nào tạo ra từng dòng bảng điểm.
- Chương trình áp dụng cho khóa nào chi phối tín chỉ, học lại và công nhận kết quả.
- Bộ tên song ngữ nào được phép sử dụng trong từng lần cấp.
- Bản đã cấp có thể tái hiện nguyên trạng hay phải được đính chính, thay thế.

Sau bài học, người học có thể mô tả nguồn tên, thời điểm chọn phiên bản, xử lý thiếu bản dịch, kiểm soát phát hành và giải thích một dòng bảng điểm khi có học lại, phúc khảo hoặc công nhận tín chỉ. Các kỹ thuật BA cơ bản không được trình bày lại; trọng tâm là các quyết định riêng của miền giáo dục.

> Toàn bộ cơ sở, mã chính sách, mã học phần, ngưỡng điểm và quy tắc minh họa trong bài đều là giả định học tập. Khi triển khai, phải xác nhận quy định của đúng cơ sở đào tạo, chương trình, khóa và phiên bản chính sách; không xem ví dụ là quy định chung.

## 2. Một dòng bảng điểm cần nhận diện điều gì?

### 2.1. Phân biệt các đối tượng trước khi chọn tên

| Đối tượng | Ý nghĩa trong nghiệp vụ | Ảnh hưởng đến bảng điểm |
|---|---|---|
| Học phần | Đơn vị kiến thức được quản lý bằng định danh ổn định trong phạm vi cơ sở | Là điểm nối tới danh mục tên và các phiên bản nội dung; không định danh chỉ bằng chuỗi tên |
| Phiên bản học phần | Nội dung, số tín chỉ, mô tả và tên được phê duyệt cho một phạm vi áp dụng | Xác định tên và đặc tính học phần cần truy xuất |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ, có lịch, giảng viên và sức chứa | Là nguồn tổ chức học; mã lớp hoặc tên lớp không tự trở thành tên học phần |
| Kỳ học | Khoảng tổ chức đào tạo có mã và lịch riêng | Nhóm kết quả theo thời gian học, không phải thời gian in bảng điểm |
| Lần đăng ký | Một lần sinh viên đăng ký một lớp học phần, có trạng thái và lịch sử riêng | Phân biệt học lần đầu, hủy đăng ký, học lại; không suy ra chỉ từ mã học phần |
| Lần thi | Một lượt đánh giá gắn với lần đăng ký theo chính sách của cơ sở | Có thể tạo hoặc cập nhật kết quả; không mặc nhiên tạo thêm một dòng học phần |
| Quyết định công nhận tín chỉ | Quyết định nhận kết quả từ nguồn khác theo chương trình áp dụng | Có thể tạo một dòng công nhận mà không có lớp học phần nội bộ |
| Dòng bảng điểm | Cách trình bày kết quả theo quy tắc phát hành | Có thể đại diện một lần học hoặc một kết quả được chọn; phải truy ngược được nguồn |

Ví dụ: học phần `EDU-205` có lớp `EDU205-26A-01` trong kỳ `2026-A`. Sinh viên có một lần đăng ký và hai lần thi theo chính sách giả định cho phép thi lại. Bảng điểm không được tự nhân thành hai dòng chỉ vì có hai lần thi. Nếu sinh viên học lại ở kỳ sau, đó là một lần đăng ký mới; việc hiện cả hai lần học hay chỉ hiện kết quả được chọn phải do chính sách bảng điểm quyết định.

### 2.2. Tên không phải là khóa định danh

Hai học phần khác nhau có thể cùng tên “Chuyên đề”. Một học phần có thể đổi tên mà vẫn giữ định danh. Mã hiển thị cũng có thể được đổi trong một đợt chuẩn hóa danh mục.

Vì vậy, mỗi dòng cần nối được tới định danh nội bộ của học phần, phiên bản học phần và lần đăng ký hoặc quyết định công nhận. Tên và mã in trên giấy là thông tin trình bày có nguồn, không phải căn cứ duy nhất để ghép kết quả.

Không ghép hai kết quả chỉ vì:

- Tên tiếng Việt hoặc tên tiếng Anh giống nhau.
- Mã học phần giống nhau nhưng thuộc hai cơ sở khác nhau.
- Học phần cũ và học phần thay thế có quan hệ tương đương.
- Một học phần đã được tách thành hai học phần mới.

Quan hệ tương đương hoặc thay thế cần quyết định riêng, có phạm vi chương trình và khóa; không được suy ra từ bản dịch.

## 3. Sản phẩm mẫu: đổi tên nhưng vẫn phải đọc đúng lịch sử

### 3.1. Dữ kiện được phê duyệt

Cơ sở giả định **Học viện An Bình**, mã `AB`, có chương trình `CT-CNTT-K24-v1` áp dụng cho khóa K24. Chương trình ghi nhận học phần nội bộ `HP-0205`, mã hiển thị `EDU-205`, phiên bản `HP205-v1`, 3 tín chỉ.

| Bộ tên | Tên tiếng Việt được duyệt | Tên tiếng Anh được duyệt | Phạm vi |
|---|---|---|---|
| `NAME-205-v1` | Cơ sở dữ liệu | Database Fundamentals | Đi kèm `HP205-v1` trong `CT-CNTT-K24-v1` |
| `NAME-205-v2` | Nguyên lý cơ sở dữ liệu | Principles of Database Systems | Đi kèm `HP205-v2` trong `CT-CNTT-K25-v1` |

Phiên bản `HP205-v2` được áp dụng cho K25 từ kỳ `2025-B`. Việc danh mục hiện tại đang ưu tiên tên của v2 không làm thay đổi tên của kết quả K24 đã học theo v1.

Trong tình huống này, chính sách bảng điểm `AB-TRANSCRIPT-v3` quy định:

1. Tên học phần lấy theo phiên bản được gán khi lần đăng ký có hiệu lực, dựa trên chương trình áp dụng cho sinh viên; bản dịch phải nằm trong bộ tên đã phê duyệt tương ứng.
2. Học lại được trình bày theo từng lần đăng ký, có ký hiệu lần học. Quy tắc tính điểm trung bình là một chính sách riêng, không suy từ việc dòng đó được in.
3. Đối với chuyển đổi sang phiên bản khác, chỉ áp dụng khi có quyết định chuyển đổi chương trình hoặc học phần cho sinh viên.
4. Bản đã phát hành lưu bản chụp dữ liệu và tệp đầu ra. Cấp thêm bản sao của cùng lần phát hành không dựng lại từ danh mục hiện tại.
5. Thiếu tên tiếng Anh được duyệt là điều kiện chặn phát hành bảng điểm song ngữ.
6. Phúc khảo chưa có quyết định không tự làm điểm hiện hành thành điểm dự kiến. Loại bảng điểm có kết quả đang phúc khảo được xử lý theo quy tắc tại mục 8.

Các điều này chỉ có giá trị trong ví dụ của Học viện An Bình theo `AB-TRANSCRIPT-v3`.

### 3.2. Diễn tiến cần xử lý

- Sinh viên `SV-K24-018` học `HP205-v1` ở kỳ `2024-B`, lần đăng ký `REG-01`, đạt điểm tổng kết 5,0.
- Ở kỳ `2025-B`, sinh viên học lại trong lớp riêng phục vụ K24; lần đăng ký `REG-02` vẫn được gán `HP205-v1`, điểm công bố 7,0.
- Danh mục phục vụ tuyển sinh K25 lúc này hiển thị tên của `HP205-v2`.
- Một đơn phúc khảo của `REG-02` sau đó được duyệt; kết quả chính thức chuyển từ phiên bản điểm `GR-02-v1` có giá trị 7,0 sang `GR-02-v2` có giá trị 7,5.

Điểm cần phân tích: kỳ học lại diễn ra cùng thời gian với việc mở phiên bản v2 nhưng không đủ để đổi tên dòng của K24. Nguồn quyết định là phiên bản gắn với lần đăng ký và chương trình áp dụng, không phải “phiên bản mới nhất theo ngày in” hoặc “phiên bản mới nhất theo kỳ”.

### 3.3. Phiếu đầu ra hoàn chỉnh cho lần phát hành cập nhật

Để kết thúc tình huống, giả định yêu cầu hiện tại là **bảng điểm quá trình cập nhật** cho SV-K24-018 sau khi GR-02-v2 đã chính thức có hiệu lực. Các tên, điểm và quyền nhận đều đã được xác nhận; không có ngoại lệ khác. Phạm vi ví dụ chỉ gồm hai lần đăng ký nêu ở mục 3.2, không tự thêm thành tích hoặc quy tắc tính GPA.

Bộ phận cấp tập hợp kết quả, chọn tên theo từng lần đăng ký, chốt SNAP-0092, tạo bản xem trước và trình đúng người duyệt. Sau kiểm tra phiên bản nguồn lần cuối và xác nhận lưu thành công, AB-ISSUE-0092 được ghi là đã phát hành; dữ liệu dòng REG-02 đúng mẫu hợp đồng ở mục 6.

| Dòng | Nguồn được chọn | Học phần / bộ tên | Tên Việt / tên Anh | Tín chỉ trên dòng | Điểm / diễn giải |
|---|---|---|---|---:|---|
| 1, kỳ 2024-B | REG-01, kết quả 5,0 đã nêu | HP205-v1 / NAME-205-v1 | Cơ sở dữ liệu / Database Fundamentals | 3 | 5,0; lần học đầu |
| 2, kỳ 2025-B | REG-02 / GR-02-v2 | HP205-v1 / NAME-205-v1 | Cơ sở dữ liệu / Database Fundamentals | 3 | 7,5; Học lại / Repeated course |

Phiếu chốt đi kèm phải đủ các trường sau:

| Thành phần kiểm soát | Giá trị / hành vi được xác nhận |
|---|---|
| Đối tượng và phạm vi | AB; SV-K24-018; CT-CNTT-K24-v1; bảng điểm quá trình song ngữ |
| Bộ quy tắc | AB-TRANSCRIPT-v3; mẫu và bộ thuật ngữ đã được phê duyệt cho yêu cầu |
| Bộ nguồn đã chốt | SNAP-0092 chứa hai dòng, phiên bản kết quả và bộ tên đúng như bảng trên |
| Điều kiện cho phát hành | Đủ tên đã duyệt, đúng quyền nhận, không còn xung đột, nguồn vẫn khớp bản được duyệt |
| Đầu ra phát hành | AB-ISSUE-0092, thời điểm chốt và phát hành thực tế, người duyệt, tệp đầu ra cùng bản chụp được lưu |
| Quy tắc tổng hợp | Hai dòng đều thể hiện 3 tín chỉ của lần học; không suy thành 6 tín chỉ tích lũy hoặc tự tính GPA khi chưa có quy tắc riêng |
| Cấp thêm cùng lần phát hành | Dùng bản chụp và tệp đã lưu, metadata cấp thêm theo quy trình; không truy tên K25 để dựng lại |
| Thay đổi sau đó | Xác định yêu cầu là cập nhật hay đính chính/thay thế, lập lần phát hành mới và liên kết bản trước theo đúng thẩm quyền |

Ba lựa chọn thiết kế cần giải thích:

1. **Chọn cả cặp tên bằng một bộ tên.** Dù cột Anh có bản mới trong danh mục, ghép nó với tên Việt lịch sử có thể mô tả một phiên bản khác. NAME-205-v1 bảo vệ tính đồng nhất của hai ngôn ngữ.
2. **Giữ định danh lần đăng ký và phiên bản điểm riêng.** REG-01/REG-02 giải thích hai lần học; GR-02-v2 giải thích điểm sau phúc khảo. Thay một đối tượng không được làm đối tượng khác tự đổi tên hoặc nhân tín chỉ.
3. **Cố định dữ liệu sau phát hành.** Bản chụp cho phép cấp thêm và giải trình nội dung thực sự đã gửi; truy vấn danh mục hiện tại chỉ phù hợp khi chính sách của một lần phát hành mới cho phép.

**Nhánh biên:** Nếu GR-02-v2 đến khi bản xem trước còn dùng 7,0, không sửa riêng ô điểm rồi tiếp tục bằng dấu duyệt cũ; hủy hiệu lực bản xem trước và lập bản mới để duyệt. Nếu NAME-205-v1 thiếu bản Anh được duyệt, chặn sản phẩm song ngữ và giao ngoại lệ cho đơn vị duyệt tên, không mượn NAME-205-v2. Nếu bản 7,0 đã phát hành trước phúc khảo, giữ nó như lịch sử và xử lý yêu cầu cập nhật/đính chính theo quy trình, không tự biến bản gốc thành 7,5.

## 4. Tách các loại phiên bản để tránh sửa nhầm lịch sử

### 4.1. Phiên bản nội dung học phần

Phiên bản nội dung thể hiện một cấu hình đào tạo được phê duyệt: tên, nội dung, tín chỉ, điều kiện tiên quyết và phạm vi áp dụng. Tăng phiên bản khi nào là quyết định của cơ sở; không có quy tắc chung rằng mọi sửa chính tả đều tạo phiên bản nội dung mới.

Khi số tín chỉ hoặc chuẩn đầu ra thay đổi, người phân tích phải kiểm tra quy trình phê duyệt và ánh xạ sang chương trình. Không được coi đó chỉ là đổi nhãn vì bản dịch vẫn gần giống.

### 4.2. Phiên bản bộ tên song ngữ

Một phiên bản nội dung có thể có nhiều lần phê duyệt bộ tên, chẳng hạn sửa lỗi dịch tiếng Anh mà không đổi nội dung học. Mỗi bộ tên cần có:

- Tên đầy đủ theo từng ngôn ngữ và mã ngôn ngữ.
- Phạm vi học phần, phiên bản nội dung, cơ sở và chương trình nếu cần.
- Trạng thái soạn thảo, đang duyệt, được duyệt, hết áp dụng hoặc bị thay thế.
- Ngày bắt đầu, kết thúc áp dụng theo quy ước rõ ràng.
- Thời điểm ghi nhận, người hoặc đơn vị phê duyệt và quyết định làm căn cứ.
- Loại thay đổi: sửa lỗi, chuẩn hóa cách viết, đổi tên học thuật hay thay đổi khác.

Một bộ tên vừa nhập chưa được duyệt không được trở thành tên chính thức chỉ vì nó có ngày cập nhật mới nhất.

### 4.3. Phiên bản chính sách và mẫu bảng điểm

Chính sách quyết định cách chọn kết quả, thứ tự dòng, cách thể hiện học lại, quy đổi điểm và xử lý thiếu dữ liệu. Mẫu bảng điểm quyết định bố cục, nhãn song ngữ, vị trí chữ ký, chú giải và cách xuống dòng.

Phải ghi riêng phiên bản chính sách và phiên bản mẫu. Đổi logo hoặc cỡ chữ không được âm thầm đổi cách tính kết quả. Ngược lại, giữ nguyên mẫu không chứng minh rằng quy tắc nghiệp vụ chưa thay đổi.

### 4.4. Hai trục thời gian cần phân biệt

**Thời gian áp dụng** trả lời: “Bộ tên này được phép dùng cho trường hợp học tập nào?”

**Thời gian ghi nhận** trả lời: “Cơ sở đã biết và phê duyệt dữ liệu này từ lúc nào?”

Ví dụ giả định: tháng 6, đơn vị đào tạo phê duyệt sửa lỗi dịch và quyết định cho phép áp dụng bản sửa đối với một nhóm kết quả từ tháng 1. Hệ thống phải lưu cả thời điểm phê duyệt trong tháng 6 và phạm vi áp dụng được nêu trong quyết định. Không sửa ngược dấu thời gian để tạo cảm giác bản dịch đã được phê duyệt từ tháng 1.

Từ đó có thể trả lời hai câu hỏi khác nhau:

- Bảng điểm đã phát hành trong tháng 3 thực sự in gì?
- Một bảng điểm phát hành mới sau quyết định tháng 6 được phép in gì?

Nếu quyết định không nói rõ hồi tố hoặc phạm vi đính chính, hồ sơ cần được làm rõ trước khi đổi tên trên chứng từ. Không tự chọn cách có lợi cho bố cục.

## 5. Quy tắc chọn tên: rõ nguồn, rõ phạm vi, không tự dự phòng

### 5.1. Chuỗi xác định tên cho một dòng

Với mỗi kết quả đủ điều kiện trình bày, quy trình chọn tên nên trả lời tuần tự:

1. Kết quả thuộc lần đăng ký nội bộ hay quyết định công nhận tín chỉ?
2. Chương trình nào thực sự áp dụng cho sinh viên tại nghiệp vụ nguồn? Có quyết định chuyển chương trình hoặc chuyển phiên bản không?
3. Học phần và phiên bản nào đã được gán cho nghiệp vụ đó?
4. Theo chính sách phát hành của cơ sở, dùng bộ tên đi cùng phiên bản gốc hay một bộ tên sửa lỗi đã được phép áp dụng?
5. Cặp tên Việt và Anh có cùng bộ tên, đủ trạng thái duyệt và đúng phạm vi không?
6. Tên và dữ liệu đã chọn có được cố định vào bản chụp của lần phát hành không?

Nếu kết quả không xác định duy nhất, phải tạo ngoại lệ để xử lý. Không chọn bản ghi đầu tiên hoặc lấy bản cập nhật cuối cùng mà bỏ qua phạm vi.

### 5.2. Không trộn cặp tên

Trường hợp nguy hiểm là cột tiếng Việt lấy từ kết quả lịch sử, còn cột tiếng Anh được tra theo danh mục hiện tại. Bảng điểm khi đó có thể ghép:

| Cách ghép | Tiếng Việt | Tiếng Anh | Kết luận trong ví dụ |
|---|---|---|---|
| Đúng theo `NAME-205-v1` | Cơ sở dữ liệu | Database Fundamentals | Cùng bộ tên được phê duyệt |
| Sai do trộn hai bộ tên | Cơ sở dữ liệu | Principles of Database Systems | Không được duyệt như một cặp cho `HP205-v1` |
| Đúng theo `NAME-205-v2` | Nguyên lý cơ sở dữ liệu | Principles of Database Systems | Chỉ đúng khi dòng thuộc phạm vi v2 |

Hai tên có thể đều dịch được về ngôn ngữ học thuật, nhưng chỉ một cặp được cơ sở phê duyệt cho dòng đang xét.

### 5.3. Quy tắc khi thiếu hoặc xung đột tên

| Tình huống | Hành vi theo `AB-TRANSCRIPT-v3` | Điều cần lưu |
|---|---|---|
| Có tên Việt, chưa có tên Anh được duyệt | Chặn phát hành song ngữ; chuyển đúng đơn vị phê duyệt | Dòng bị chặn, phiên bản học phần, lý do |
| Có hai bộ tên cùng được duyệt và chồng phạm vi | Chặn chọn tên tự động | Hai bộ tên xung đột và phạm vi giao nhau |
| Có tên Anh do giảng viên nhập ở lớp học phần | Không dùng làm tên chính thức nếu chưa qua luồng duyệt | Nguồn nhập và trạng thái chưa duyệt |
| Học phần ngừng mở nhưng còn kết quả cũ | Tiếp tục dùng bộ tên lịch sử hợp lệ | Liên kết phiên bản lưu trữ, không xóa danh mục |
| Bản dịch mới đã được duyệt nhưng chỉ dành cho K25 | Không áp dụng cho K24 nếu thiếu quyết định mở rộng phạm vi | Phạm vi khóa của bản dịch |
| Chỉ có tên viết tắt phục vụ màn hình | Không tự dùng làm tên đầy đủ trên bảng điểm | Bộ tên đầy đủ và quy tắc trình bày |

Không dịch tự động ở thời điểm in rồi ghi nhận như tên được duyệt. Công cụ dịch có thể hỗ trợ soạn bản nháp cho người có thẩm quyền, nhưng không thay thế quyết định học thuật.

Nếu một cơ sở cho phép phát hành bản chỉ có tiếng Việt trong lúc chờ bản dịch, đó phải là sản phẩm và quy tắc riêng; không dán nhãn “song ngữ” cho bản còn thiếu tên Anh.

## 6. Dữ liệu tối thiểu để giải trình một dòng bảng điểm

Mô hình dưới đây là danh sách nhu cầu nghiệp vụ, không bắt buộc cách thiết kế cơ sở dữ liệu.

| Nhóm thông tin | Dữ liệu cần truy xuất |
|---|---|
| Bối cảnh người học | Mã sinh viên nội bộ, cơ sở cấp, chương trình áp dụng, khóa, quyết định chuyển đổi nếu có |
| Nguồn kết quả | Lần đăng ký hoặc quyết định công nhận; lớp học phần và kỳ học đối với học nội bộ |
| Danh tính học phần | Định danh ổn định, mã hiển thị theo phiên bản, phiên bản nội dung |
| Tên song ngữ | Định danh bộ tên, tên Việt và Anh đã chọn, quyết định duyệt, phạm vi áp dụng |
| Thành tích | Số tín chỉ dùng trên dòng, phiên bản kết quả, điểm hoặc ký hiệu, tình trạng học lại/công nhận |
| Quy tắc xuất | Phiên bản chính sách bảng điểm, quy tắc tính tổng hợp liên quan, phiên bản mẫu |
| Phát hành | Mã lần phát hành, thời điểm chốt dữ liệu, người phê duyệt, loại bản cấp và quan hệ với bản trước |
| Bản chụp | Các giá trị thực tế đã in, tệp phát hành, dấu kiểm tra toàn vẹn theo cơ chế của cơ sở |

Điểm số và tín chỉ không được lấy từ danh mục hiện tại nếu chúng đã thay đổi sau khi sinh viên học. Cách định dạng điểm “7,5” và “7.5” có thể khác theo ngôn ngữ, nhưng phải cùng biểu diễn một giá trị; không tồn tại hai điểm độc lập cho hai cột.

Một dòng minh họa ở mức hợp đồng dữ liệu:

```json
{
  "transcriptIssueId": "AB-ISSUE-0092",
  "institutionId": "AB",
  "curriculumVersionId": "CT-CNTT-K24-v1",
  "sourceType": "INTERNAL_REGISTRATION",
  "registrationId": "REG-02",
  "courseOfferingId": "EDU205-25B-K24",
  "termId": "2025-B",
  "courseId": "HP-0205",
  "courseVersionId": "HP205-v1",
  "displayCourseCode": "EDU-205",
  "nameSetVersionId": "NAME-205-v1",
  "nameVi": "Cơ sở dữ liệu",
  "nameEn": "Database Fundamentals",
  "credits": 3,
  "gradeVersionId": "GR-02-v2",
  "gradeValue": 7.5,
  "studyAttemptLabelVi": "Học lại",
  "studyAttemptLabelEn": "Repeated course",
  "transcriptPolicyVersionId": "AB-TRANSCRIPT-v3"
}
```

Mẫu trên không yêu cầu công khai mọi định danh trong PDF. Các khóa nguồn phục vụ truy vết nội bộ; bản gửi cho nơi tiếp nhận chỉ cần thông tin được phép và cần thiết. Một nhãn tiếng Anh về học lại cũng phải được duyệt trong bộ thuật ngữ của cơ sở, không tự dịch khác nhau ở từng dòng.

## 7. Luồng phát hành bảng điểm song ngữ

### 7.1. Các bước nghiệp vụ

1. **Tiếp nhận yêu cầu:** xác định người học, loại bảng điểm, ngôn ngữ, chương trình cần thể hiện, mục đích nếu quy trình yêu cầu và quyền nhận bản.
2. **Xác định chính sách áp dụng:** chọn cơ sở cấp, phiên bản chính sách và mẫu được phép sử dụng; không mặc định lấy chính sách mới nhất cho mọi hồ sơ.
3. **Tập hợp kết quả hợp lệ:** lấy kết quả đã được công bố hoặc quyết định công nhận đủ hiệu lực theo phạm vi của sản phẩm.
4. **Giải quyết tên theo nguồn:** gắn từng dòng với phiên bản học phần và bộ tên song ngữ được duyệt.
5. **Kiểm tra ngoại lệ:** thiếu tên, xung đột phạm vi, kết quả đang thay đổi, thiếu quyết định chuyển đổi hoặc thiếu ánh xạ công nhận.
6. **Tạo bản chụp nhất quán và bản xem trước:** tên, điểm, tín chỉ, tổng hợp và chú giải đều lấy từ cùng tập dữ liệu đã chốt.
7. **Duyệt và phát hành:** ghi nhận người duyệt, mã lần phát hành, tệp và dữ liệu đã in; chỉ thông báo thành công khi lưu trữ phát hành hoàn tất.
8. **Cấp thêm, đính chính hoặc thay thế:** chọn đúng loại nghiệp vụ, liên kết bản trước và bảo toàn lịch sử.

Một luồng trạng thái minh họa:

```mermaid
flowchart TD
    A["Tiếp nhận loại bảng điểm và quyền nhận"] --> B["Chọn chương trình, chính sách và mẫu"]
    B --> C["Tập hợp kết quả có hiệu lực theo phạm vi"]
    C --> D["Nối từng dòng với học phần và bộ tên"]
    D --> E{"Cặp tên và căn cứ có đầy đủ, duy nhất?"}
    E -->|Không| F["Chờ đơn vị có thẩm quyền xử lý ngoại lệ"]
    F -->|Đủ căn cứ mới| D
    E -->|Có| G["Chốt bản dữ liệu và tạo bản xem trước"]
    G --> H["Duyệt đúng tập dữ liệu đã chốt"]
    H --> I{"Nguồn liên quan vẫn khớp trước phát hành?"}
    I -->|Đã đổi| C
    I -->|Còn khớp| J["Lưu và xác nhận lần phát hành"]
    J --> K["Cấp bản và giữ bản chụp cùng tệp đã phát hành"]
    K --> L{"Yêu cầu tiếp theo thuộc loại nào?"}
    L -->|Cấp thêm cùng lần phát hành| M["Dùng nội dung lịch sử đã lưu"]
    L -->|Cập nhật hoặc đính chính| N["Theo quy trình có thẩm quyền, liên kết bản trước"]
    N --> B
```

Trạng thái “chờ xử lý ngoại lệ” phải có lý do cụ thể và đơn vị phụ trách. Không gom lỗi bản dịch, thiếu điểm và thiếu quyết định công nhận vào một lỗi chung “không thể in”.

### 7.2. Ngăn thay đổi dữ liệu trong lúc duyệt

Giả sử bản xem trước của `REG-02` đang có điểm 7,0 nhưng phúc khảo được duyệt thành 7,5 trước khi ký. Nếu chữ ký gắn với nội dung 7,0, không được thay riêng ô điểm trong tệp đã duyệt.

Trong thiết kế của ví dụ, khi một nguồn thay đổi trước phát hành:

- Hệ thống phát hiện phiên bản kết quả hoặc bộ tên khác bản chụp đang duyệt.
- Hủy hiệu lực bản xem trước cũ, tạo bản chụp mới và yêu cầu duyệt lại.
- Tính lại mọi dữ liệu tổng hợp chịu ảnh hưởng theo đúng chính sách.
- Không để dòng học phần hiển thị 7,5 nhưng phần tổng hợp vẫn dùng 7,0.

Một cách triển khai khác có thể giữ nguyên bản chụp theo thời điểm chốt nếu chính sách cơ sở cho phép. Dù chọn cách nào, người phê duyệt phải biết mình ký tập dữ liệu nào; không để kết quả phụ thuộc vào thời điểm từng truy vấn chạy.

### 7.3. Cấp lại không đồng nghĩa tái tạo bằng dữ liệu mới

Cần thống nhất thuật ngữ của cơ sở cho ba nghiệp vụ:

| Nghiệp vụ minh họa | Nội dung dữ liệu | Quan hệ với bản trước |
|---|---|---|
| Cấp thêm bản của cùng lần phát hành | Giữ bản chụp và nội dung học tập đã cấp; metadata cấp thêm theo quy trình | Cùng lần phát hành gốc hoặc tham chiếu rõ |
| Phát hành bảng điểm cập nhật | Có thể thêm kết quả mới hoặc dùng kết quả đã điều chỉnh có hiệu lực | Lần phát hành mới; không giả là bản gốc |
| Đính chính/thay thế | Sửa sai theo quyết định có thẩm quyền | Có lý do, phạm vi sửa, trạng thái bản cũ theo quy định |

Nếu một bản cũ có bản dịch sai, không sửa trực tiếp tệp lưu trữ rồi giữ nguyên lịch sử phát hành. Quy trình đính chính cần giữ được bằng chứng bản cũ đã cấp gì và bản mới sửa gì.

## 8. Các tình huống học vụ tác động đến tên và kết quả

### 8.1. Học lại và chuyển phiên bản chương trình

Trong tình huống An Bình, cả `REG-01` và `REG-02` thuộc `HP205-v1`, nên cùng dùng `NAME-205-v1`. Chúng là hai lần đăng ký khác nhau, không phải hai phiên bản tên của cùng một dòng.

Nếu có sinh viên K24 được phê duyệt học thay bằng `HP205-v2`, hồ sơ phải chỉ rõ học phần thực học, học phần nghĩa vụ được đáp ứng và quyết định công nhận/thay thế. Bảng điểm có thể trình bày tên thực học kèm chú thích hoặc một cách thể hiện khác được cơ sở phê duyệt. Không đổi ngược định danh nguồn thành v1 chỉ để trùng tên chương trình cũ.

Việc in hai lần học không có nghĩa tính cả 6 tín chỉ vào khối lượng tốt nghiệp. Quy tắc tín chỉ tích lũy và chọn điểm học lại phải được áp dụng riêng theo chương trình và chính sách của An Bình.

### 8.2. Phúc khảo và nhiều lần thi

Một lần thi bổ sung, thi lại hoặc phúc khảo có thể dẫn đến phiên bản kết quả mới của một lần đăng ký. Cần xác định:

- Quyết định nào làm kết quả có hiệu lực, không chỉ lấy điểm mới nhập.
- Điểm nào đã được công bố và được phép dùng tại thời điểm chốt.
- Các bản phát hành nào đã sử dụng kết quả cũ và có cần xử lý tiếp không.
- Tên học phần có thực sự thay đổi hay chỉ điểm thay đổi.

Trong ví dụ, `AB-TRANSCRIPT-v3` cho phép bảng điểm quá trình dùng điểm chính thức hiện hành khi đơn phúc khảo còn chờ, nhưng phải có chú thích song ngữ đã duyệt về trạng thái đó. Bảng điểm phục vụ hồ sơ tốt nghiệp bị chặn đối với kết quả đang phúc khảo thuộc phạm vi xét cho đến khi có quyết định. Đây là hai loại sản phẩm khác nhau theo chính sách giả định.

Sau quyết định phúc khảo, một bảng điểm cập nhật dùng `GR-02-v2` với điểm 7,5. Tên vẫn là `NAME-205-v1`. Bản phát hành cũ được xử lý theo quy trình liên quan, không âm thầm biến mọi bản đã cấp thành bản 7,5.

### 8.3. Công nhận tín chỉ từ cơ sở khác

Giả sử An Bình nhận kết quả “Introduction to Data Management”, 4 tín chỉ theo hệ thống của cơ sở nguồn. Quyết định `AB-CR-014` công nhận kết quả đó đáp ứng nghĩa vụ `HP205-v1`, 3 tín chỉ trong `CT-CNTT-K24-v1`.

Phân tích phải tách ba nhóm thông tin:

1. Tên gốc, tín chỉ gốc, cơ sở nguồn và bằng chứng kết quả.
2. Học phần đích và số tín chỉ được An Bình công nhận.
3. Tên và chú thích được phép in trên bảng điểm do An Bình cấp.

Theo quy tắc giả định cho trường hợp này, An Bình in tên học phần đích “Cơ sở dữ liệu / Database Fundamentals”, 3 tín chỉ và chú thích công nhận; hồ sơ nội bộ giữ nguyên 4 tín chỉ gốc cùng tên nguồn. Không in 4 tín chỉ cạnh tên học phần đích 3 tín chỉ rồi để người đọc tự đoán.

Nếu chính sách yêu cầu in tên gốc thay vì tên đích, cần bộ tên hoặc bản dịch được duyệt cho nguồn đó và một ánh xạ riêng tới nghĩa vụ tốt nghiệp. Không tự tạo một lần đăng ký hoặc lớp nội bộ để lấp chỗ trống dữ liệu công nhận.

### 8.4. Kiểm chứng với chuỗi đăng ký học tập

Tên bảng điểm phải truy vết được đến kết quả của nghiệp vụ đăng ký, chứ không dựa trên mọi yêu cầu đăng ký từng gửi lên hệ thống.

| Tình huống kiểm chứng theo chương trình áp dụng | Điều bảng điểm cần bảo đảm |
|---|---|
| K24 có điều kiện tiên quyết riêng, khác K25 | Kết quả nối đúng chương trình và phiên bản đã dùng khi kiểm tra; việc đổi tên không được làm mất định danh học phần tiên quyết |
| Hai lớp trùng lịch khiến một yêu cầu bị từ chối | Yêu cầu bị từ chối không tự sinh kết quả học tập để in |
| Hai sinh viên tranh suất cuối | Chỉ lần đăng ký thực sự được xác nhận mới có thể đi tiếp tới quá trình học; không in dòng từ yêu cầu chưa giành được suất |
| Sinh viên ở danh sách chờ | Trạng thái chờ không phải một lần hoàn thành học phần; cần sự kiện được nhận vào lớp và kết quả hợp lệ |
| Sinh viên học lại | Phân biệt lần đăng ký và chính sách chọn kết quả, không ghi đè kết quả cũ bằng cách đổi tên |
| Sinh viên được phúc khảo | Truy ra đúng phiên bản điểm có hiệu lực và các lần phát hành chịu tác động |
| Sinh viên được công nhận tín chỉ | Dùng quyết định và ánh xạ theo chương trình của khóa, không suy từ tên gần giống |

Đây là kiểm chứng tính liên tục của hồ sơ. Quy trình phát hành không nên tự chạy lại toàn bộ điều kiện tiên quyết, lịch học và phân bổ chỗ bằng quy tắc hiện tại, rồi phủ nhận kết quả đã được phê duyệt trong quá khứ. Nếu phát hiện hồ sơ nguồn bất thường, chuyển cho quy trình xử lý có thẩm quyền và lưu lý do chặn hoặc cho phép phát hành.

## 9. Yêu cầu riêng của bố cục song ngữ

Chính xác nghiệp vụ phải đi cùng khả năng đọc và đối chiếu:

- **Cùng một dòng nghiệp vụ:** tiếng Việt và tiếng Anh đặt gần nhau, không để phần tiếng Anh xuống trang khác làm người đọc nhầm sang học phần kế tiếp.
- **Không cắt mất nghĩa:** tên dài được xuống dòng; không rút ngắn ngẫu nhiên do giới hạn ô.
- **Bảo toàn Unicode:** dấu tiếng Việt, chữ trong tên gốc và ký hiệu điểm phải hiển thị khi tải, in và mở bằng trình xem khác.
- **Thống nhất thuật ngữ:** tín chỉ, kỳ học, học lại, công nhận, điểm trung bình và chú giải điểm dùng một bộ thuật ngữ đã duyệt.
- **Không tự quy đổi học thuật:** không ghi “ECTS”, quy đổi thang điểm hoặc gán ý nghĩa tương đương quốc tế chỉ vì cột tiếng Anh cần một nhãn.
- **Định dạng có kiểm soát:** số thập phân và ngày tháng dễ đọc, không mơ hồ; tổng hợp hai ngôn ngữ phải cùng giá trị.
- **Mã kiểm tra không lộ hồ sơ:** nếu có mã xác minh, nội dung công khai theo đúng phạm vi cho phép; không mở toàn bộ lịch sử đăng ký, khiếu nại hoặc hồ sơ cá nhân.
- **Bản xem trước phân biệt bản chính:** trạng thái nháp phải rõ, tránh gửi bản chưa được duyệt như một bảng điểm đã phát hành.

Duyệt bản dịch và duyệt bố cục là hai việc khác nhau. Một bản PDF không vỡ chữ vẫn có thể dùng sai phiên bản tên; một bộ tên đúng vẫn có thể bị trình bày nhầm dòng.

## 10. Quyền xử lý và bằng chứng cần giữ

Không phải mọi người sửa được danh mục đều được quyền đổi thông tin trên bảng điểm đã cấp.

| Vai trò nghiệp vụ minh họa | Trách nhiệm chính |
|---|---|
| Đơn vị quản lý chương trình | Xác nhận học phần, phiên bản, khóa và quan hệ thay thế |
| Đơn vị được giao duyệt thuật ngữ/bản dịch | Phê duyệt cặp tên, phạm vi và lý do thay đổi |
| Bộ phận quản lý kết quả học tập | Xác nhận phiên bản điểm, học lại, phúc khảo và công nhận |
| Bộ phận cấp bảng điểm | Xử lý yêu cầu, ngoại lệ, bản xem trước và phát hành đúng quyền |
| Người phê duyệt phát hành | Duyệt tập dữ liệu được chốt, không chỉ duyệt hình thức |
| Người tra cứu được phép | Xem bản và lịch sử trong phạm vi công việc |

Nhật ký cần giải thích được ai chọn hoặc phê duyệt bộ tên nào, theo quyết định nào, bản xem trước nào bị thay, và lần phát hành nào đã dùng dữ liệu đó. Nếu nhập tay để xử lý ngoại lệ, phải có nguồn và phê duyệt; không để một ô “tên tiếng Anh tùy chỉnh” trở thành đường bỏ qua quản lý phiên bản.

Bản dịch sai cần được báo cho đơn vị phụ trách, nhưng việc xác định phạm vi các bản cấp bị ảnh hưởng chỉ nên mở những hồ sơ cần thiết và theo quyền. Không xuất hàng loạt dữ liệu sinh viên cho người dịch chỉ để sửa một tên học phần.

## 11. Tiêu chí nghiệm thu theo hành vi nghiệp vụ

| Mã | Dữ kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| TC01 | In kết quả K24 của `REG-01` sau khi danh mục K25 đã chuyển v2 | Cặp tên vẫn là `NAME-205-v1`; tín chỉ là 3 |
| TC02 | In `REG-02` học lại ở kỳ `2025-B` nhưng được gán v1 | Không chọn v2 chỉ vì cùng kỳ áp dụng cho K25; có nhãn học lại theo chính sách |
| TC03 | Bản tiếng Việt có v1, truy vấn tiếng Anh trả về v2 | Phát hiện trộn bộ tên, không phát hành |
| TC04 | Bản dịch Anh mới được nhập nhưng còn chờ duyệt | Không dùng bản nháp; nếu không có bản hợp lệ thì chặn song ngữ |
| TC05 | Hai bộ tên được duyệt có phạm vi chồng nhau cho cùng dòng | Báo xung đột, không tự chọn theo ngày cập nhật |
| TC06 | Phúc khảo đổi `GR-02-v1` sang `GR-02-v2` trước lúc phát hành | Bản xem trước cũ mất hiệu lực; bản mới được duyệt với điểm 7,5 và tổng hợp nhất quán |
| TC07 | Cấp thêm bản của lần phát hành đã dùng điểm 7,0 | Tái hiện nội dung lần phát hành gốc; không tự biến thành bảng điểm cập nhật |
| TC08 | Phát hành bảng điểm cập nhật sau phúc khảo | Dùng 7,5, giữ tên v1, lưu mã lần phát hành mới |
| TC09 | Công nhận 4 tín chỉ nguồn thành 3 tín chỉ theo `AB-CR-014` | Dòng công nhận theo quy tắc ví dụ ghi 3; hồ sơ nguồn vẫn giữ 4 |
| TC10 | Lớp bị từ chối vì trùng lịch hoặc yêu cầu vẫn ở danh sách chờ | Không xuất thành dòng đã học chỉ từ yêu cầu đăng ký |
| TC11 | Có quyết định chuyển sinh viên sang phiên bản học phần khác | Chọn tên theo quyết định và nguồn thực học, giữ dấu vết ánh xạ |
| TC12 | Tên dài, dấu tiếng Việt và chú thích học lại qua trang | Không mất dấu, cắt nghĩa hoặc ghép tên với sai dòng điểm |

Ngoài giá trị hiển thị, cần kiểm tra bằng chứng nguồn. Chỉ nhìn thấy “Database Fundamentals” trong PDF chưa đủ để kết luận đúng nếu không xác định được bộ tên, phạm vi và lần đăng ký tạo ra nó.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Tra tên Anh theo mã danh mục hiện tại nhưng lấy tên Việt từ lịch sử | Hai ngôn ngữ có thể thuộc hai phiên bản nội dung khác nhau | Chọn cặp tên theo cùng bộ tên được duyệt cho nguồn dòng; chặn khi định danh bộ tên không khớp |
| Dùng kỳ học lại để suy phiên bản học phần | K24 học lại cùng kỳ K25 bị đổi tên dù chưa chuyển chương trình | Đối chiếu phiên bản gắn với lần đăng ký và quyết định chuyển đổi, không lấy ngày in hoặc kỳ làm căn cứ duy nhất |
| Dùng bản dịch tự động hoặc bản giảng viên vừa nhập làm tên chính thức | Chưa có phê duyệt về nội dung và phạm vi; chứng từ phát hành không giải trình được | Giữ bản dịch ở trạng thái nháp, chuyển đúng đơn vị duyệt; thiếu tên Anh hợp lệ thì chặn sản phẩm song ngữ |
| Đổi phiên bản tên khi điểm phúc khảo đổi | Nhầm lịch sử điểm với nội dung học phần, làm sai cặp tên của cùng lần học | Chỉ đổi phiên bản điểm chịu quyết định; giữ bộ tên nếu không có căn cứ đổi tên riêng |
| In tên học phần đích nhưng lấy số tín chỉ gốc của cơ sở ngoài | Người nhận không biết 4 tín chỉ là nguồn hay 3 tín chỉ đã công nhận | In theo chính sách và quyết định ánh xạ; giữ tên/tín chỉ nguồn riêng để truy vết |
| Cấp thêm bản cũ bằng cách tạo lại từ dữ liệu mới nhất | Nội dung khác bản đã phát hành mà không có lần thay thế rõ ràng | Dùng bản chụp cũ cho cấp thêm; yêu cầu cập nhật đi luồng phát hành mới có liên kết |
| Duyệt PDF đúng bố cục rồi cho phép nguồn tiếp tục đổi | Điểm, tên hoặc tổng hợp lúc gửi khác nội dung người duyệt đã xem | Chốt đồng bộ dữ liệu, so phiên bản trước phát hành; thay đổi ảnh hưởng theo ví dụ phải tạo và duyệt bản mới |

## Bài thực hành

Bài 1–3 dùng dữ kiện An Bình và `AB-TRANSCRIPT-v3` ở trên theo từng ca độc lập; Bài 4 có hồ sơ riêng được cung cấp. Không cộng dồn dữ kiện giữa bốn bài.

### Bài 1. Đổi tên theo khóa

Sinh viên K24 có một lần đăng ký `HP205-v1`, 3 tín chỉ, kỳ `2024-B`. Chưa có quyết định chuyển phiên bản. Danh mục hiện tại ưu tiên `NAME-205-v2`. Nhân viên chọn tên Việt v1 và tên Anh v2 để “tiếng Anh cập nhật hơn”.

- Chỉ ra thông tin nào phải sửa trước phát hành.
- Nêu cặp tên đúng và dữ liệu chứng minh lựa chọn đó.
- Có cần chuyển sinh viên sang chương trình K25 để in bảng điểm không?

### Bài 2. Điểm thay đổi khi đang duyệt

Bản xem trước dùng `REG-02`, `GR-02-v1`, điểm 7,0 và `NAME-205-v1`. Trước phát hành, quyết định phúc khảo làm `GR-02-v2`, điểm 7,5 có hiệu lực. Nhân viên đề nghị thay riêng ô điểm mà không duyệt lại.

- Xác định bước phải thực hiện theo luồng của ví dụ.
- Liệt kê dữ liệu tổng hợp cần kiểm tra lại nếu phụ thuộc vào điểm đó.
- Bộ tên có phải chuyển thành v2 vì có một phiên bản điểm mới không?

### Bài 3. Công nhận khác tín chỉ nguồn

Hồ sơ nguồn có “Introduction to Data Management”, 4 tín chỉ. Quyết định `AB-CR-014` công nhận thành `HP205-v1`, 3 tín chỉ trong `CT-CNTT-K24-v1`. Màn hình xuất bản đang dùng tên học phần đích và tín chỉ nguồn.

- Chỉ ra sự không nhất quán trên dòng.
- Đề xuất dòng trình bày theo quy tắc giả định đã nêu.
- Cho biết dữ liệu nguồn nào cần giữ để có thể giải trình.

### Bài 4. Thiết kế hai yêu cầu sau phát hành

Hồ sơ độc lập SV-K24-044 theo CT-CNTT-K24-v1 và AB-TRANSCRIPT-v3 đã có AB-ISSUE-D04: REG-D04 thuộc HP205-v1, NAME-205-v1, 3 tín chỉ, điểm chính thức GR-D04-v1 = 7,0, kèm tệp và bản chụp đã lưu. Sau đó phúc khảo làm GR-D04-v2 = 7,5 có hiệu lực; bộ tên không đổi. Danh mục hiện tại ưu tiên NAME-205-v2 nhưng chỉ cho K25. Người học gửi hai yêu cầu riêng: cấp thêm nội dung của AB-ISSUE-D04 và cấp bảng điểm quá trình cập nhật.

Yêu cầu: lập bảng nguồn tên, điểm, loại lần cấp và quan hệ lịch sử cho hai yêu cầu; viết ít nhất bốn tiêu chí Given–When–Then phủ cấp thêm, cập nhật, trộn cặp tên và nguồn đổi sau duyệt. Xét thêm nhánh độc lập: dữ liệu lịch sử thiếu tệp và bản chụp nên không đủ căn cứ tái hiện bản cũ; nêu đầu mối xử lý và điều không được suy đoán.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1:** Cặp bị trộn hai bộ tên. Dùng “Cơ sở dữ liệu / Database Fundamentals” từ `NAME-205-v1`, đối chiếu `HP205-v1`, lần đăng ký và `CT-CNTT-K24-v1`. Không chuyển chương trình chỉ để phục vụ tên mới trên bảng điểm.

**Bài 2:** Bản xem trước cũ phải mất hiệu lực, tạo bản chụp mới và duyệt lại theo quy trình của ví dụ. Kiểm tra các mục phụ thuộc như điểm trung bình kỳ, điểm trung bình tích lũy, trạng thái đạt và tín chỉ tích lũy nếu quy tắc tương ứng bị tác động. Không tự tính lại bằng một quy tắc GPA chưa được cung cấp. Phiên bản điểm mới không làm bộ tên thành `NAME-205-v2`.

**Bài 3:** Dòng đang ghép tên đích với tín chỉ gốc. Theo `AB-CR-014` và quy tắc minh họa, trình bày “Cơ sở dữ liệu / Database Fundamentals”, 3 tín chỉ, có chú thích công nhận được duyệt. Giữ tên nguồn, 4 tín chỉ nguồn, cơ sở cấp kết quả, bằng chứng và quyết định ánh xạ trong hồ sơ được phân quyền.

**Bài 4:** Yêu cầu cấp thêm dùng NAME-205-v1, 3 tín chỉ và 7,0 từ nội dung AB-ISSUE-D04 đã lưu; metadata lần cấp thêm tham chiếu lần phát hành gốc. Yêu cầu cập nhật dùng REG-D04 / GR-D04-v2, NAME-205-v1, 3 tín chỉ và 7,5; tạo lần phát hành mới, giữ liên kết lịch sử với AB-ISSUE-D04 theo quy trình. Không lấy v2 của K25 hoặc ghi đè bản gốc.

Bốn tiêu chí mẫu:
- **Given** AB-ISSUE-D04 có đủ bản lưu, **When** cấp thêm cùng nội dung, **Then** điểm vẫn 7,0 và tên vẫn NAME-205-v1 dù danh mục/điểm hiện tại đã đổi.
- **Given** GR-D04-v2 đã hợp lệ cho bảng điểm quá trình cập nhật, **When** lập bản xem trước mới, **Then** dùng 7,5 cùng cặp tên v1, kiểm tra lại phần tổng hợp theo chính sách; chưa coi đã phát hành khi chưa duyệt và lưu xong.
- **Given** bản xem trước ghép Việt v1 với Anh v2, **When** rà soát trước phát hành, **Then** chặn và chọn lại cặp đúng phạm vi, không tự đổi chương trình K24.
- **Given** người duyệt đã xem một bản chụp nhưng nguồn liên quan đổi trước phát hành, **When** kiểm tra phiên bản, **Then** bản xem trước cũ mất hiệu lực và bản mới phải được duyệt theo AB-TRANSCRIPT-v3; giữ lý do thay đổi.

Ở nhánh thiếu bản lưu, giao bộ phận cấp bảng điểm và đơn vị quản lý hồ sơ xác minh căn cứ có thể phục hồi đúng nội dung. Không giả tệp dựng lại từ danh mục mới là bản sao nguyên trạng; chưa chứng minh được nội dung thì giữ yêu cầu chờ xử lý hoặc chọn sản phẩm khác có thẩm quyền cho phép và ghi rõ loại bản.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng tên học phần chưa đủ để ghép hai dòng thành một kết quả?
2. Một quyết định phúc khảo thay điểm có bắt buộc đổi phiên bản bộ tên không? Vì sao?
3. Duyệt bản dịch và duyệt bản xem trước kiểm soát hai điều gì khác nhau?
4. Vì sao in hai lần học 3 tín chỉ không chứng minh đã tích lũy 6 tín chỉ?
5. Nếu bản dịch được duyệt hôm nay cho phép áp dụng cho kết quả từ tháng trước, phải giữ những mốc nào?
6. Một bản tiếng Anh có thể tự ghi ECTS hoặc quy đổi điểm để người nước ngoài dễ đọc không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Tên là thông tin trình bày, có thể trùng giữa các học phần hoặc đổi theo phiên bản. Cần định danh nguồn, chương trình và lần đăng ký/quyết định công nhận để biết có phải cùng kết quả hay không.
2. Không tự động. Phiên bản điểm mô tả kết quả của lần đăng ký, còn bộ tên mô tả học phần trong phạm vi được duyệt. Chỉ đổi tên khi có căn cứ riêng áp dụng cho dòng đó.
3. Duyệt bản dịch xác nhận cặp thuật ngữ và phạm vi dùng. Duyệt bản xem trước xác nhận cả tập dữ liệu thực tế, bố cục và nguồn tại lần phát hành; một việc không thay việc kia.
4. Chính sách có thể yêu cầu trình bày cả lịch sử đăng ký nhưng chọn một kết quả để tích lũy. Quy tắc in dòng và tính khối lượng tốt nghiệp khác nhau; không cộng mọi số tín chỉ nhìn thấy.
5. Giữ ngày ghi nhận/phê duyệt thực tế và phạm vi thời gian áp dụng trong quyết định. Nhờ đó tái hiện được bản đã phát hành trước quyết định mà không lùi ngày tạo chứng cứ.
6. Không. Ngôn ngữ không tạo quyền quy đổi học thuật; đơn vị tín chỉ, thang điểm và chú giải chỉ thay đổi theo quy tắc đã được cơ sở xác nhận. Tài liệu tham khảo quốc tế không tự biến tín chỉ trong ví dụ thành ECTS.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Xác nhận cơ sở, chương trình theo khóa, loại bảng điểm, ngôn ngữ và quyền nhận.
- [ ] Từng dòng truy được lần đăng ký hoặc quyết định công nhận, không sinh từ danh sách chờ/yêu cầu bị từ chối.
- [ ] Phiên bản học phần và bộ tên phù hợp với nguồn và quyết định chuyển đổi nếu có.
- [ ] Tên Việt và Anh thuộc cùng bộ tên được duyệt, không trộn phạm vi K24/K25.
- [ ] Bản dịch thiếu, chưa duyệt hoặc chồng phạm vi được chặn với lý do và đơn vị xử lý.
- [ ] Tách phiên bản điểm khỏi phiên bản tên; phúc khảo không tự đổi tên hoặc cộng tín chỉ.
- [ ] Công nhận thể hiện đúng tên, tín chỉ và chú giải theo quyết định; giữ nguồn gốc riêng.
- [ ] Bản chụp đồng bộ tên, điểm, tín chỉ, chú giải, chính sách và mẫu trước duyệt.
- [ ] Nguồn đổi trước phát hành được phát hiện và xử lý theo đúng luồng, không dùng dấu duyệt cũ cho nội dung mới.
- [ ] Cấp thêm, cập nhật và đính chính có loại nghiệp vụ, nguồn dữ liệu và liên kết lịch sử rõ.
- [ ] PDF giữ Unicode, tên dài và hai ngôn ngữ đúng dòng; không tự đổi đơn vị tín chỉ hoặc thang điểm.
- [ ] Bản đã cấp được lưu và truy vết theo quyền; người tra cứu không nhận toàn bộ hồ sơ ngoài phạm vi.

## 13. Những câu hỏi phải chốt với cơ sở đào tạo

Trước khi hoàn thiện yêu cầu, cần có câu trả lời kèm nguồn phê duyệt cho các điểm sau:

1. Tên theo thời điểm học, phiên bản chương trình hay quy tắc hồi tố nào? Có ngoại lệ theo loại bảng điểm không?
2. Ai được duyệt tên song ngữ, và một lần sửa bản dịch có ảnh hưởng đến các bản đã cấp hay chỉ các lần cấp mới?
3. Học lại và nhiều lần thi được trình bày ra sao? Quy tắc in dòng có khác quy tắc tính tín chỉ, chọn điểm không?
4. Kết quả đang phúc khảo có chặn phát hành không, với loại sản phẩm nào?
5. Công nhận tín chỉ in tên nguồn, tên đích hay cả hai; tín chỉ và chú giải lấy từ quyết định nào?
6. Khi chuyển chương trình hoặc thay thế học phần, cách nối giữa nghĩa vụ cũ và học phần thực học là gì?
7. Thiếu bản dịch được xử lý bởi ai; có sản phẩm đơn ngữ thay thế hay không?
8. Tái cấp, cấp thêm, cập nhật và đính chính được phân biệt thế nào; giữ bản cũ và thông báo thay thế theo quy trình nào?
9. Tập dữ liệu nào được chốt khi phê duyệt, và phát hiện thay đổi nguồn trước phát hành bằng cách nào?
10. Người nhận được tra cứu những gì để xác minh mà không lộ dữ liệu học tập ngoài phạm vi?

Một đáp án như “hệ thống luôn lấy mới nhất” không đủ. Phải biết mới nhất của đối tượng nào, được phê duyệt khi nào, áp dụng cho khóa nào và có được phép thay đổi chứng từ lịch sử hay không.

## 14. Tóm tắt

Bảng điểm song ngữ đáng tin cậy phải giữ đúng mối nối từ chương trình của khóa, học phần và phiên bản, lần đăng ký hoặc quyết định công nhận, phiên bản kết quả, đến bộ tên được duyệt và lần phát hành. Tên tiếng Việt và tiếng Anh được quản lý như một cặp có nguồn, không tra cứu độc lập theo danh mục hiện tại.

Hãy cố định những gì đã phát hành, làm rõ mọi lần thay đổi và chỉ chọn tên theo phạm vi chính sách được phê duyệt. Nhờ đó, cơ sở có thể giải thích cả nội dung hiện tại lẫn một bảng điểm đã cấp trong quá khứ mà không viết lại lịch sử học tập.

## Tài liệu tham khảo

Các nguồn giúp tra cứu khung đào tạo và cách trình bày thành tích minh bạch; không xác lập AB-TRANSCRIPT-v3 thành quy định chung. Với hồ sơ thật, kiểm tra phạm vi, hiệu lực, chuyển tiếp và quy chế của đúng cơ sở/khóa. Không đồng nhất bảng điểm An Bình với Diploma Supplement hoặc tự quy đổi tín chỉ của ví dụ sang ECTS.

1. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra khung đào tạo, đánh giá và công nhận kết quả để xác định nguồn thành tích cần đối chiếu; quy tắc tên song ngữ và phát hành phải được cụ thể hóa bằng căn cứ của cơ sở. [Hồ sơ văn bản Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
2. **European Commission, ECTS Users’ Guide 2015.** Tra các mục về hồ sơ kết quả học tập, tín chỉ và công nhận để tổ chức thông tin nguồn, kết quả và chương trình rõ ràng; đây là tham khảo mô hình, không phải quy tắc quy đổi điểm/tín chỉ mặc định. [Trang hướng dẫn chính thức](https://education.ec.europa.eu/document/ects-users-guide-2015).
3. **Europass, The Diploma Supplement.** Tra vai trò thông tin về cơ sở cấp, nội dung học, tín chỉ và kết quả khi giải thích một văn bằng cho nơi tiếp nhận; dùng để phân biệt nhu cầu mô tả thành tích với việc thay đổi nội dung hoặc giá trị học thuật. [Tài liệu Europass chính thức](https://europass.europa.eu/en/learn-europe/diploma-supplement).
