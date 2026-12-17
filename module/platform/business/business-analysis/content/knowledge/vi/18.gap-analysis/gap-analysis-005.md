# Đánh giá nguyên nhân và phụ thuộc của từng khoảng trống

Một nhóm phát hiện phiếu đúng 20 triệu đồng bị chuyển tới trưởng bộ phận, phiếu thiếu chứng từ vẫn được chọn cấp và hàng chờ không có số liệu đáng tin. Báo cáo đề xuất “đào tạo lại nhân viên rồi mua bảng theo dõi”. Hai hành động đó có thể hữu ích trong một số bối cảnh, nhưng chưa trả lời vì sao từng khoảng trống xuất hiện hoặc việc gì phải có trước để khắc phục được.

Sau khi nhận diện chênh lệch giữa As-Is và To-Be, BA cần thực hiện hai công việc liên quan nhưng khác nhau: **đánh giá nguyên nhân để chọn đúng hướng tác động** và **đánh giá phụ thuộc để biết điều kiện nào cần có cho hướng tác động đó**. Nhầm hai việc này dễ dẫn tới xử lý triệu chứng, sửa sai thứ tự hoặc chờ một dự án lớn trong khi vẫn có thể kiểm soát một vấn đề bắt buộc trước.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Viết lại khoảng trống đủ rõ trước khi đặt câu hỏi nguyên nhân.
- Phân biệt sự kiện, giả thuyết, cơ chế gây ra, yếu tố góp phần và điều kiện làm lỗi không bị phát hiện.
- Dùng câu hỏi “tại sao”, nhóm nguyên nhân và bảng giả thuyết để lập kế hoạch xác minh.
- Nhận diện phụ thuộc nghiệp vụ, dữ liệu, công nghệ, con người, nguồn lực và bên ngoài.
- Lập đồ thị phụ thuộc có hướng, tách điều kiện bắt buộc khỏi trình tự do lựa chọn thiết kế.
- Đề xuất cách xử lý có bằng chứng và điều kiện hoàn tất, đồng thời giữ rõ phần chưa biết.

Tình huống chính sử dụng phiếu cần duyệt với quy tắc tiền, chứng từ và cấp được cho trước. Các mô tả hiện trạng, hồ sơ, biểu thức cấu hình, quan sát và hoạt động thử nêu trong bài là **dữ liệu giả lập để học**, không phải kết quả khảo sát hay kiểm thử đã thực hiện ở một tổ chức thật. Những cơ chế can thiệp, trách nhiệm và phép đo bổ sung được ghi là đề xuất cần xác nhận.

## 2. Tách hai câu hỏi trước khi phân tích

### 2.1. Nguyên nhân trả lời “vì sao khoảng trống xuất hiện hoặc tồn tại?”

Khoảng trống là phần hiện chưa đáp ứng điều kiện mục tiêu. Nguyên nhân giải thích cơ chế tạo hoặc duy trì khác biệt đó.

Ví dụ giả lập:

> Khoảng trống: một phiếu hợp lệ, đủ chứng từ, đúng 20.000.000 đồng được chọn trưởng bộ phận thay vì giám đốc.
>
> Giả thuyết nguyên nhân: biểu thức thực thi đang dùng “tiền ≤ 20.000.000” cho cấp trưởng bộ phận, trong khi quy tắc yêu cầu “tiền < 20.000.000”.

Cần xác minh đường xử lý và phiên bản thực tế trước khi xác nhận giả thuyết. Một ảnh cấu hình ở môi trường khác chưa chứng minh nó gây ra kết quả của phiếu đang xét.

### 2.2. Phụ thuộc trả lời “để làm việc này hoặc đạt kết quả này, cần điều gì?”

Ví dụ:

> Để sửa đúng biểu thức và kiểm chứng, cần có quy tắc được diễn đạt rõ, quyền sửa phù hợp, cấu hình/phiên bản cần thay và các ca ranh giới có kết quả mong đợi.
>
> Để đo sai cấp lần đầu thường xuyên, cần biết cấp đã chọn lần đầu và đầu vào có hiệu lực tại lần đó.

Những điều kiện này không nhất thiết là nguyên nhân ban đầu của lỗi. Việc cần một người có quyền xác nhận thay đổi không chứng minh thiếu người đó đã gây ra cấu hình sai trước đây.

### 2.3. Đừng dùng cùng một mũi tên cho mọi quan hệ

| Quan hệ | Cách đọc | Ví dụ |
|---|---|---|
| Giả thuyết gây ra | X có thể tạo/góp phần tạo Y theo một cơ chế cần kiểm tra | Biểu thức ≤ có thể làm phiếu đúng 20 triệu vào cấp thấp |
| Gây ra đã có căn cứ trong phạm vi | Dữ kiện và kiểm tra hỗ trợ cơ chế X → Y ở phạm vi đã nêu | Mô phỏng cùng đầu vào, cùng đường xử lý, chỉ đổi dấu so sánh thì kết quả ở ngưỡng đổi đúng |
| Điều kiện tiên quyết | Muốn hoàn tất B cần đầu ra/điều kiện A | Báo cáo lần đầu cần dữ liệu lịch sử lần đầu |
| Dùng chung nguồn lực | A và B cần cùng một nguồn lực có giới hạn | Hai việc cấu hình cần cùng chuyên gia trong cùng khoảng thời gian |
| Cùng xuất hiện | X và Y có liên hệ quan sát nhưng chưa biết cơ chế | Ca cuối ngày vừa nhiều vừa chờ lâu |

Một biểu đồ có chú giải rõ giúp tránh diễn giải “cùng cần chuyên gia” thành “việc A gây ra lỗi B”, hoặc “đang làm A trước” thành “B luôn bắt buộc phải chờ A”.

## 3. Chuẩn hóa đầu vào: khoảng trống nào đang được giải thích?

Trước khi hỏi nguyên nhân, mỗi khoảng trống nên có:

```text
Mã và phạm vi:
Điều kiện mục tiêu/cơ sở bắt buộc:
Hiện trạng không đáp ứng:
Nguồn, thời điểm, phiên bản và đơn vị quan sát:
Tần suất/quy mô đã biết và giới hạn:
Tác động đã quan sát:
Điểm chưa biết:
```

Ví dụ tốt:

> Trong bản cấu hình V1 của tình huống giả lập, phiếu P-02 có tiền nguyên dương 20.000.000 đồng, chứng từ được xác nhận đủ, lần chọn cấp đầu là trưởng bộ phận. Kết quả này không đáp ứng quy tắc từ 20 triệu chọn giám đốc. Chưa biết các phiên bản khác hoặc toàn bộ kỳ có bao nhiêu phiếu bị ảnh hưởng.

Ví dụ chưa đủ:

> “Nhân viên yếu, quy trình chậm, hệ thống cũ.”

Câu thứ hai chứa đánh giá con người và nhãn giải pháp mà chưa có hiện tượng cụ thể. Muốn phân tích cần hỏi “yếu ở nhiệm vụ nào”, “khoảng chờ giữa hai mốc nào”, “tính năng nào chưa đáp ứng điều kiện nào”.

Nếu chưa biết hiện trạng hoặc mục tiêu, ghi vấn đề cần xác minh trước. Không xây chuỗi nguyên nhân dài cho một khoảng trống chưa được chứng minh. Đồng thời, một ca vi phạm điều kiện bắt buộc đã xác minh không cần chờ đủ thống kê mới được ghi nhận; tần suất và nguyên nhân là hai câu hỏi tiếp theo.

## 4. Tư duy về nguyên nhân: đi từ khả năng đến bằng chứng

### 4.1. Phân biệt các lớp giải thích

| Lớp | Vai trò | Ví dụ giả lập |
|---|---|---|
| Sự kiện/hiện tượng | Điều đã xảy ra trong dữ kiện | Phiếu thiếu chứng từ vẫn có cấp được chọn |
| Cơ chế trực tiếp | Cách hệ thống/công việc tạo ra kết quả đó | Lệnh chọn cấp được thực hiện trước bước kiểm tra chứng từ |
| Yếu tố góp phần | Điều làm cơ chế dễ xảy ra hoặc tác động nặng hơn | Danh mục chứng từ chưa rõ; người vận hành khó nhận biết trạng thái |
| Điều kiện để lỗi lọt qua | Kiểm soát chưa phát hiện/ngăn lỗi | Bộ ca thử không có phiếu thiếu chứng từ và ca đúng ngưỡng |
| Yếu tố hệ thống sâu hơn | Cách tổ chức duy trì vấn đề | Chưa rõ trách nhiệm cập nhật quy tắc và bộ ca kiểm chứng |

Những ví dụ trên là các khả năng khác nhau, không phải kết luận tất cả đều hiện diện. Cần ghi nguồn cho từng lớp. “Lỗi con người” hoặc “thiếu đào tạo” chưa mô tả cơ chế đủ để biết phải thay gì.

Một khoảng trống có thể có nhiều nguyên nhân cùng góp phần. Một nguyên nhân cũng có thể tạo nhiều khoảng trống. Không ép mọi trường hợp về một nguyên nhân duy nhất chỉ để bảng gọn.

### 4.2. Dùng “tại sao” để mở câu hỏi, không để hợp thức hóa suy đoán

ASQ mô tả Five Whys như cách đặt câu hỏi để đi sâu qua các lớp triệu chứng, đồng thời lưu ý số lần hỏi có thể ít hoặc nhiều hơn năm. Bài học sử dụng nó để mở rộng điều tra; mỗi câu trả lời vẫn phải có căn cứ. [ASQ — Five Whys and Five Hows](https://asq.org/quality-resources/five-whys).

Ví dụ một nhánh điều tra đề xuất:

```text
Vì sao phiếu thiếu chứng từ vẫn được chọn cấp?
→ Có phải chọn cấp chạy trước điều kiện chứng từ?
   Cần: dấu vết cùng phiếu/phiên bản và thứ tự thực thi.

Nếu đúng, vì sao đường xử lý được tổ chức như vậy?
→ Có phải có một đường gửi khác không dùng điều kiện chặn chung?
   Cần: danh sách đường tiếp nhận, thiết kế và thử các đường liên quan.

Vì sao sai khác này không được phát hiện trước?
→ Có phải phạm vi kiểm chứng thiếu ca chưa đủ chứng từ?
   Cần: bộ ca, kết quả và phạm vi phiên bản tương ứng.
```

Nếu chưa có bằng chứng cho câu trả lời thứ hai, dừng nhánh ở “chưa xác nhận” và lập việc xác minh. Không tiếp tục kể một câu chuyện về ngân sách hay quản lý chỉ vì muốn đủ năm tầng.

Một kết luận có thể dừng ở mức đủ để đề xuất kiểm soát và hành động trong phạm vi. Nếu cần nghiên cứu sâu hơn, ghi câu hỏi còn mở. Không yêu cầu chứng minh nguyên nhân xa nhất của mọi vấn đề trước khi xử lý một cơ chế sai đã rõ.

### 4.3. Nhóm giả thuyết để tránh chỉ nhìn một phía

Sơ đồ xương cá giúp nhóm các nguyên nhân có thể theo những nhóm phù hợp, hỗ trợ trao đổi có cấu trúc. ASQ nhấn mạnh vai trò nhận diện các nguyên nhân có thể và phân loại ý tưởng; sơ đồ không thay thế việc xác minh. [ASQ — Fishbone Diagram](https://asq.org/quality-resources/fishbone).

Với quy trình phiếu, có thể dùng các nhóm đề xuất:

- **Quy tắc:** mơ hồ, phiên bản khác nhau, diễn đạt sai ngưỡng.
- **Quy trình/kiểm soát:** sai thứ tự, có đường bỏ qua điều kiện, không quản lý ngoại lệ.
- **Dữ liệu:** giá trị sai kiểu, trạng thái cũ, chứng từ chưa xác nhận, thiếu mốc.
- **Con người/trách nhiệm:** chưa giao chủ, thiếu quyền, nhiệm vụ chưa rõ, công suất không đủ.
- **Công nghệ/tích hợp:** cấu hình, thứ tự gọi, kết quả chưa rõ, thiếu dấu vết.
- **Đo lường/bối cảnh:** định nghĩa chỉ số sai, bỏ phiếu còn mở, giờ cao điểm, thay đổi cơ cấu phiếu.

Trong mỗi nhóm, viết giả thuyết có thể kiểm tra thay cho từ chung chung. “Công nghệ kém” không bằng “đường gửi qua tích hợp không kiểm tra kết quả chứng từ trước khi chọn cấp”. “Người dùng bất cẩn” không bằng “thông báo không cho biết tài liệu nào thiếu và thao tác nộp lại không thể hiện phiên bản”. Cả hai câu cụ thể vẫn cần bằng chứng.

### 4.4. Lập bảng giả thuyết và tìm cả dữ kiện phản bác

| Trường | Nội dung cần ghi |
|---|---|
| Giả thuyết | Yếu tố nào tác động tới khoảng trống qua cơ chế nào? |
| Dự đoán quan sát | Nếu đúng, nên nhìn thấy dấu hiệu gì? |
| Bằng chứng ủng hộ | Nguồn nào cho thấy cơ chế có thể có? |
| Dữ kiện phản bác/giải thích khác | Điều gì khiến giả thuyết yếu đi hoặc không đủ? |
| Cách kiểm tra | Tra hồ sơ, quan sát, đối chiếu phiên bản, mô phỏng có kiểm soát… |
| Phạm vi | Tập phiếu, đường tiếp nhận, khoảng thời gian, phiên bản |
| Kết luận hiện tại | Chưa kiểm tra, được hỗ trợ một phần, xác nhận trong phạm vi, không được hỗ trợ |
| Người xác nhận | Vai trò hiểu nghiệp vụ, dữ liệu hoặc kỹ thuật liên quan |

Không gán độ tin cậy 90% chỉ từ cảm nhận của nhóm nếu chưa có cơ sở cho con số. Có thể dùng trạng thái mô tả cùng nguồn và giới hạn. Việc nhiều người đồng ý một giả thuyết giúp nhận biết cách hiểu chung, chưa tự chứng minh nó đúng.

### 4.5. Kiểm tra cơ chế và yếu tố đồng thời

Câu hỏi hữu ích gồm: nguyên nhân có xuất hiện trước kết quả không; đầu vào/phiên bản có khớp không; đường xử lý có thật sự dùng thành phần được nghi ngờ không; có trường hợp cùng điều kiện nhưng không lỗi không; thay đổi riêng yếu tố này trong mô phỏng có làm kết quả đổi như dự đoán không?

Ví dụ, sau khi sửa cấu hình, tỷ lệ sai cấp giảm. Nếu đồng thời đổi người tiếp nhận và chỉ chọn phiếu đơn giản, chưa thể gán toàn bộ giảm lỗi cho cấu hình. Kiểm tra cơ chế trực tiếp trên ca ranh giới hỗ trợ kết luận trong phạm vi ca đó; đánh giá tỷ lệ vận hành còn cần dữ liệu tương thích.

Không cố tạo lỗi trên công việc thật để xác minh. Dùng hồ sơ được phép truy cập, bản sao dữ liệu phù hợp hoặc môi trường thử theo quy trình của tổ chức. Bài này đang mô tả phương pháp và dữ liệu giả lập, chưa thực hiện bất kỳ thay đổi hệ thống nào.

## 5. Tình huống: đánh giá từng khoảng trống của quy trình phiếu

### 5.1. Cơ sở bắt buộc và phạm vi

Quy tắc giả lập được cho trước:

1. **Trước tiên kiểm tra tiền là số nguyên dương.**
2. Tiền hợp lệ nhưng **thiếu chứng từ thì trả bổ sung trước khi chọn cấp**.
3. Phiếu hợp lệ và đủ chứng từ: **dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc**.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Đúng 20 triệu đồng thuộc cấp giám đốc. Tiền có phần lẻ không được tự làm tròn để trở thành hợp lệ. Có tệp đính kèm không tự chứng minh đủ chứng từ; kết quả chưa rõ không mặc định là đủ. Chọn cấp khác xác định cá nhân nhận và khác quyết định chấp thuận phiếu.

Phạm vi bài từ tiếp nhận thông tin tới chọn cấp, vào hàng chờ và bắt đầu xử lý. Dữ kiện chưa quy định chính sách chấp thuận/từ chối, thanh toán, hủy hoặc ủy quyền cụ thể; không tự tạo các chính sách đó trong lúc phân tích nguyên nhân.

### 5.2. Bốn khoảng trống giả lập

Giả sử một bộ phận có các dữ kiện tại phiên bản V1 như sau. Đây là **bộ hồ sơ mô phỏng đã cho trong bài**, không phải hoạt động kiểm tra vừa thực hiện ngoài thực tế.

| Mã | Khoảng trống và bằng chứng mẫu | Điều chưa biết |
|---|---|---|
| G-01 | Ca tiền 1.000,5 đồng được qua kiểm tra. Hồ sơ cấu hình V1 cho thấy điều kiện mới kiểm tra “> 0”, chưa kiểm tra phần nguyên | Còn đường tiếp nhận nào dùng điều kiện khác; quy mô phiếu không hợp lệ đã đi qua |
| G-02 | Phiếu 12 triệu đồng thiếu chứng từ được chọn cấp rồi mới trả bổ sung. Dấu vết cùng phiếu/phiên bản thể hiện lệnh chọn cấp chạy trước kiểm tra chứng từ | Vì sao thiết kế chọn thứ tự đó; các đường tiếp nhận khác có giống không |
| G-03 | Phiếu đúng 20 triệu đồng, chứng từ đủ, lần đầu chọn trưởng bộ phận. Cấu hình của đúng đường xử lý dùng “≤ 20 triệu” cho cấp này | Vì sao cấu hình sai được tạo/giữ; phiên bản khác và số hồ sơ bị ảnh hưởng |
| G-04 | Nguồn báo cáo chỉ giữ cấp hiện tại, giờ tạo và giờ quyết định cuối; chưa có sự kiện vào hàng chờ/bắt đầu xử lý theo định nghĩa chung | Nguồn khác có dữ liệu bổ sung không; lịch sử cũ khôi phục được đến đâu |

Bổ sung thông tin vận hành giả lập: chủ quy trình xác nhận **chưa giao vai trò tiếp nhận khi không tìm được cá nhân nhận đúng cấp**. Có một phiếu bị giữ ở trạng thái chưa phân công. Điều này chứng minh chênh lệch trách nhiệm trong phạm vi, chưa chứng minh mọi thời gian chờ đều do nguyên nhân đó.

Các ca tiền hợp lệ, chứng từ đủ dưới hoặc trên ngưỡng có thể đã xử lý đúng. Vì vậy không kết luận tổ chức hoàn toàn chưa có năng lực định tuyến.

### 5.3. G-01: tiền có phần lẻ vẫn được tiếp nhận

**Cơ chế được hỗ trợ:** điều kiện “> 0” kiểm tra tính dương nhưng không kiểm tra tính nguyên. Đầu vào 1.000,5 lớn hơn 0 nên qua điều kiện đó, trong khi không đáp ứng quy tắc nguyên dương.

**Cách xác minh đề xuất:** đối chiếu đầu vào theo đơn vị đồng và đường xử lý; thử các ca 0, số âm, phần lẻ, 1 đồng và số nguyên dương trong môi trường phù hợp. Kiểm tra có bước chuẩn hóa nào đã đổi giá trị trước khi điều kiện chạy không. Nếu công cụ ghi 1.000,5 nhưng thực tế kiểm tra một giá trị khác, phải giải thích được sự khác biệt.

**Không nên kết luận:** “người gửi bất cẩn là nguyên nhân gốc” hoặc “bắt buộc thay ứng dụng”. Việc người gửi nhập giá trị có phần lẻ là đầu vào cần xử lý; chênh lệch nằm ở việc điều kiện chặn chưa bảo đảm quy tắc. Chưa biết công cụ có thể cấu hình thêm kiểm tra hay cần thay thành phần nào.

**Phụ thuộc cần có để khắc phục:** cách diễn giải giá trị tiền, đơn vị, quyền sửa điều kiện, đường xử lý cần sửa và ca kiểm chứng. Quy tắc nguyên dương đã rõ trong dữ kiện; không cần chờ xây xong danh mục chứng từ mới kiểm tra hoặc sửa phần tiền.

**Tiêu chí khắc phục đề xuất:** không có giá trị 0, âm hoặc phần lẻ đi tiếp sang xét chứng từ/chọn cấp; số nguyên dương được qua đúng điều kiện tiền. Cần thử nhiều đường tiếp nhận thuộc phạm vi chứ không chỉ giao diện chính.

### 5.4. G-02: thiếu chứng từ vẫn được chọn cấp

Có thể đặt nhiều giả thuyết trước khi có dấu vết:

| Giả thuyết | Dự đoán nếu đúng | Dữ kiện cần để phân biệt |
|---|---|---|
| H-21: thứ tự thực thi sai | Lệnh chọn cấp xuất hiện trước kết quả kiểm tra chứng từ trên cùng lượt | Dấu vết theo mã lượt, phiên bản và thời điểm/quan hệ thực thi |
| H-22: trạng thái chứng từ cũ bị tái sử dụng | Luồng đọc kết quả “đủ” thuộc phiên bản trước | Phiên bản dữ liệu đọc/ghi và lịch sử thay đổi |
| H-23: có đường cho người dùng bỏ qua | Kết quả xảy ra sau một thao tác vượt điều kiện theo quyền cụ thể | Dấu vết thao tác, quyền và quy tắc áp dụng |
| H-24: dấu vết không phản ánh thứ tự thật | Thời điểm ghi nhật ký khác thời điểm hành động hoặc sự kiện tới trễ | Ý nghĩa thời điểm, nguồn ghi và kiểm tra đường thực thi |

Trong bộ dữ kiện bài này, dấu vết và mô tả thực thi cùng phiên bản hỗ trợ H-21 trên đường đang xét. Chưa có bằng chứng xác nhận H-22 hay H-23. Không cần gộp tất cả giả thuyết vào kết luận.

**Câu hỏi sâu hơn:** vì sao luồng được xây như vậy và vì sao không được phát hiện? Có thể kiểm tra nguồn yêu cầu, thiết kế, thay đổi và ca kiểm chứng của đúng phiên bản. Nếu chưa có các nguồn này, ghi chưa xác định nguyên nhân quản lý thay đổi; không tự quy trách nhiệm cho một người.

**Phụ thuộc:** để bảo đảm đầy đủ trong toàn phạm vi, cần tiêu chuẩn chứng từ, kết quả đủ/thiếu/chưa rõ, phiên bản dữ liệu, điều kiện chặn trước chọn cấp và nơi nhận xác minh. Tuy nhiên, quy tắc **phiếu đã biết thiếu phải trả bổ sung trước chọn cấp** đã rõ. Có thể xử lý điều kiện sai này mà không chờ giải quyết mọi kiểu chứng từ khó.

**Tiêu chí khắc phục đề xuất:** ca tiền hợp lệ nhưng thiếu trả bổ sung mà chưa có lần chọn cấp; ca chưa rõ không bị mặc định đủ; ca đã xác nhận đủ mới vào logic ngưỡng. Nếu người gửi đổi số tiền hoặc chứng từ, cần chốt điều kiện tái kiểm tra trên phiên bản mới; không âm thầm dùng xác nhận cũ.

### 5.5. G-03: sai cấp ở đúng 20 triệu đồng

Bộ hồ sơ mô phỏng bổ sung kết quả sau: trên một đường xử lý thử với cùng đầu vào hợp lệ và chứng từ đủ, cấu hình “≤ 20 triệu” đưa 20 triệu tới trưởng bộ phận; khi chỉ đổi thành “< 20 triệu”, ca 20 triệu tới giám đốc. Ca 19.999.999 vẫn tới trưởng bộ phận và ca trên 20 triệu vẫn tới giám đốc.

Kết quả này hỗ trợ cơ chế trực tiếp: **dấu so sánh sai tại ranh giới** gây kết quả sai trên cấu hình/đường đã thử. Nó chưa chứng minh nguyên nhân sâu hơn là thiếu đào tạo hoặc mọi đường xử lý đều dùng cùng cấu hình.

Một chuỗi lập luận phù hợp:

```text
Quy tắc đúng: tiền < 20 triệu → trưởng bộ phận
Cấu hình V1 thực tế: tiền ≤ 20 triệu → trưởng bộ phận
Đầu vào đúng 20 triệu và đủ điều kiện
          ↓
V1 chọn cấp trưởng bộ phận
          ↓
Không đáp ứng quy tắc bắt buộc
```

Câu hỏi về **lỗi lọt qua kiểm soát** là nhánh riêng: bộ ca có thử đúng 20 triệu không; kết quả mong đợi có sai không; cấu hình được kiểm chứng có đúng phiên bản áp dụng không? Chưa xem bộ ca không đồng nghĩa bộ ca chắc chắn thiếu.

**Phụ thuộc khắc phục:** quy tắc đã cho là cơ sở; cần quyền/cơ chế sửa, xác định phạm vi cấu hình, ca ranh giới và dấu vết. Muốn tính tỷ lệ sai cấp lần đầu sau thay đổi còn phụ thuộc dữ liệu G-04. Sửa dấu so sánh không cần chờ hoàn tất một báo cáo dài hạn; nhưng chưa có dữ liệu lần đầu thì chưa thể chứng minh chỉ số vận hành một cách đầy đủ.

Cần xem phạm vi hồ sơ cũ có thể bị ảnh hưởng và ai có quyền quyết định cách xử lý. Không xóa cấp lần đầu để làm sai cấp biến mất, không tự áp dụng lại hoặc sửa hàng loạt các quyết định nghiệp vụ ngoài quyền được giao.

### 5.6. G-04: thiếu dấu vết và mốc đo

Cần tách hai điều kiện còn thiếu:

- Đo sai cấp lần đầu cần cấp thực tế lần đầu, số tiền/điều kiện dùng lúc đó và quy tắc hiệu lực. Cấp hiện tại đã sửa không thay được lần đầu.
- Đo chờ theo lượt cần mốc vào hàng chờ và bắt đầu xử lý với định nghĩa chung. Giờ tạo phiếu và giờ quyết định cuối chưa tự tương đương hai mốc này.

**Cơ chế được hỗ trợ trong phạm vi nguồn báo cáo:** nguồn chỉ giữ trạng thái hiện tại và một số mốc khác nên không đủ để dựng lại các đại lượng đã nêu. **Nguyên nhân sâu hơn** như chưa có chủ chỉ số hay thiết kế thiếu quan sát cần được xác minh bằng yêu cầu dữ liệu và trách nhiệm thực tế, không suy ra chỉ từ việc thiếu cột.

Nếu một nguồn khác lưu sự kiện đầy đủ, hướng xử lý có thể là liên kết và chuẩn hóa nguồn, thay vì xây lại toàn bộ nhật ký. Nếu lịch sử cũ không tồn tại hoặc không đáng tin, ghi hạn chế; không tạo sự kiện quá khứ giả để làm báo cáo đầy đủ.

**Phụ thuộc:** thống nhất thuật ngữ và mã lượt/phiên bản; xác định nguồn sự kiện; quyền truy cập và cách giữ dữ liệu; thu/đối chiếu dữ liệu; sau đó xác nhận báo cáo. Có thể thiết kế bố cục báo cáo trong lúc làm rõ dữ liệu, nhưng chưa công nhận phép đo đạt chỉ vì đã có màn hình.

### 5.7. Chênh lệch trách nhiệm không giải thích mọi thời gian chờ

Chưa giao chủ nhận khi không tìm được cá nhân đúng cấp có thể làm ca đó tồn tại lâu vì không có người chịu trách nhiệm giải quyết. Nhưng các phiếu đã phân công còn có thể chờ vì phân bố lượt đến, người có thẩm quyền chưa bắt đầu, dữ liệu chưa đủ hoặc cách ghi thời điểm sai.

Cần phân loại hàng chờ và đối chiếu từng nhóm. Không dùng một nguyên nhân đúng cho nhóm ngoại lệ để giải thích toàn bộ thời gian chờ của quy trình. Hướng xử lý đề xuất là giao chủ nhận, quyền, thông tin, thời hạn và tuyến chưa giải quyết; không tự hạ cấp hoặc tự duyệt khi quá hạn.

## 6. Nhận diện phụ thuộc của từng hướng xử lý

### 6.1. Phân loại để đặt đúng câu hỏi

| Loại phụ thuộc | Câu hỏi | Ví dụ đề xuất |
|---|---|---|
| Quy tắc/quyền quyết định | Ai phải làm rõ hoặc xác nhận nội dung nào? | Tiêu chuẩn đủ chứng từ và quyền xác nhận |
| Dữ liệu | Đầu ra nào cần có để hành động/đo đúng? | Phiên bản đầu vào, cấp lần đầu, mã lượt và mốc chờ |
| Quy trình/vận hành | Điểm bàn giao hoặc chủ nhận nào phải sẵn sàng? | Người nhận ngoại lệ phân công và điều kiện quay lại luồng |
| Công nghệ | Thành phần/giao tiếp nào cần hỗ trợ? | Ghi lịch sử thay vì chỉ ghi đè cấp hiện tại |
| Nguồn lực | Việc nào dùng chung người, môi trường hoặc thời gian? | Cùng chuyên gia cấu hình cần cho hai thay đổi |
| Bên ngoài | Đầu ra nào do đơn vị khác cung cấp? | Dữ liệu người có thẩm quyền do đơn vị quản lý danh mục bàn giao |
| Chuyển đổi | Phiếu đang dở và cách làm cũ cần được xử lý thế nào? | Giữ chủ nhận và mốc chờ gốc khi chuyển công cụ |

Mỗi phụ thuộc cần một điều kiện cụ thể. “Phụ thuộc IT” không cho biết phải nhận gì, ai cung cấp, lúc nào cần và dùng bằng chứng nào để chấp nhận.

### 6.2. Phân biệt bắt buộc, lựa chọn và giới hạn nguồn lực

**Phụ thuộc bắt buộc về logic/nghiệp vụ:** muốn chọn cấp trong luồng phải có tiền hợp lệ và chứng từ đủ; muốn tính đúng phép đo phải có dữ liệu đúng nghĩa. Không bỏ các điều kiện này chỉ để rút ngắn trình tự.

**Phụ thuộc do lựa chọn thiết kế:** nhóm quyết định dùng chung một dịch vụ kiểm tra, nên những luồng dùng dịch vụ đó cần giao tiếp phù hợp. Một phương án khác có thể thay đổi phụ thuộc này, miễn vẫn đáp ứng quy tắc và tính nhất quán. Cần ghi đó là phụ thuộc của phương án, không phải chân lý cho mọi giải pháp.

**Giới hạn nguồn lực:** hai việc có thể độc lập về logic nhưng không làm đồng thời được vì cùng một người chưa đủ thời gian. Có thể đổi phân công, phạm vi hoặc lịch; không ghi sai rằng kết quả A là đầu vào bắt buộc của B nếu thực tế chỉ tranh chấp nguồn lực.

GAO mô tả phụ thuộc lịch biểu bằng quan hệ giữa hoạt động trước/sau và nhấn mạnh làm rõ các điểm bàn giao giữa nhóm. Bài học vận dụng ý này để ghi điều kiện và đầu ra cụ thể; chưa xây lịch biểu hay tuyên bố đường găng chỉ từ danh sách khoảng trống. [GAO — Schedule Assessment Guide, Best Practice 2](https://www.gao.gov/assets/gao-16-89g.pdf).

### 6.3. Ghi rõ phụ thuộc cho bắt đầu hay hoàn tất

“Báo cáo phụ thuộc dữ liệu” có thể nghĩa là chưa thể xác nhận báo cáo đúng trước khi dữ liệu được đối chiếu, không có nghĩa không được phác bố cục trước. “Cần tiêu chuẩn chứng từ” có thể chặn hoàn tất logic đủ/thiếu nhưng không chặn sửa dấu so sánh 20 triệu vốn đã rõ.

Một bản ghi phụ thuộc nên có:

```text
Mã phụ thuộc:
Bên cần / bên cung cấp:
Kết quả hoặc điều kiện cần nhận:
Lý do và loại phụ thuộc:
Cần trước khi bắt đầu phần nào hay hoàn tất phần nào:
Tiêu chí bàn giao và bằng chứng:
Trạng thái, mốc cần, người theo dõi:
Ảnh hưởng nếu chậm/không đạt:
Phương án xử lý hợp lệ và giới hạn:
```

Không ghi mốc ngày chắc chắn khi chưa được người cung cấp xác nhận. Một lời hứa “sắp có dữ liệu” chưa đủ để coi phụ thuộc đã đáp ứng.

## 7. Lập bản đồ phụ thuộc và tìm việc có thể song song

Các đầu việc dưới đây là **đề xuất phân tích/khắc phục**, chưa phải kế hoạch được cho phép triển khai:

| Mã | Đầu ra cần có |
|---|---|
| A | Sửa và kiểm chứng điều kiện tiền nguyên dương, ngưỡng cấp theo quy tắc đã rõ |
| B | Tiêu chuẩn chứng từ, kết quả đủ/thiếu/chưa rõ và phiên bản được xác nhận |
| C | Điều kiện chặn trước chọn cấp được thực thi và kiểm chứng đủ phạm vi |
| D | Định nghĩa lần đầu, mã lượt, mốc hàng chờ và nguồn dữ liệu được thống nhất |
| E | Dấu vết/sự kiện được thu và đối chiếu theo D |
| F | Báo cáo sai cấp, chờ và tuổi chờ được đối chiếu trên dữ liệu E |
| G | Chủ nhận ngoại lệ, quyền, hướng dẫn và công suất được xác nhận |
| H | Diễn tập toàn luồng trong phạm vi chọn, gồm ngoại lệ và đo lường |

Sơ đồ dưới dùng **mũi tên A → B nghĩa là đầu ra A cần có trước khi xác nhận B hoàn tất theo phạm vi**, không cấm làm trước phần chuẩn bị độc lập:

```mermaid
flowchart LR
    A[A: Tiền và ngưỡng đúng] --> H[H: Diễn tập toàn luồng]
    B[B: Tiêu chuẩn chứng từ] --> C[C: Chặn trước chọn cấp]
    C --> H
    D[D: Định nghĩa đo và nguồn] --> E[E: Thu và đối chiếu sự kiện]
    E --> F[F: Đối chiếu báo cáo]
    F --> H
    G[G: Chủ nhận ngoại lệ] --> H
```

Không có cạnh B → A: quy tắc tiền/ngưỡng đã rõ, nên chưa có lý do bắt việc A chờ toàn bộ tiêu chuẩn chứng từ. Không có cạnh F → A: hoàn tất báo cáo không phải điều kiện để sửa một cấu hình sai đã xác minh. Tuy nhiên, H cần các đầu ra phù hợp để kiểm tra toàn luồng theo phạm vi đã đề xuất.

Khi chọn phương án thực thi cụ thể, có thể phát sinh thêm cạnh công nghệ hoặc nguồn lực. Cần bổ sung bằng lý do và điều kiện, không nối mọi ô với nhau để trông có vẻ đầy đủ.

### 7.1. Nhận diện phụ thuộc giả hoặc quá rộng

Các phát biểu cần hỏi lại:

- “Mọi thứ phải chờ dự án nền tảng”: cụ thể chức năng, dữ liệu hoặc quyền nào cần nền tảng? Có phần kiểm soát nào làm được sớm trong phạm vi hiện có?
- “Phải đào tạo trước khi sửa cấu hình”: người thực hiện cần năng lực nào, còn đào tạo người sử dụng có thể diễn ra sau khi hành vi mới đủ ổn định không?
- “Báo cáo xong mới định nghĩa chỉ số”: nếu chưa biết đại lượng đo thì làm sao xác nhận dữ liệu và báo cáo đúng?

Không cắt cạnh chỉ để tạo lịch đẹp. Điều cần làm là xác minh nó có phải điều kiện thật, điều kiện của một phần việc hay chỉ là thói quen tổ chức.

### 7.2. Xử lý vòng phụ thuộc bằng cách phân rã đầu ra

Ví dụ nhóm nói “phải có giao diện mới chốt được tiêu chuẩn chứng từ” và “phải chốt tiêu chuẩn mới làm giao diện”. Hai bên có thể đang nói tới mức hoàn thiện khác nhau.

Có thể đề xuất phân rã: bản tiêu chuẩn dự thảo → mẫu giao diện → thử với người dùng/chuyên gia → xác nhận tiêu chuẩn và hành vi → hoàn thiện triển khai. Các vòng phản hồi được giữ như hoạt động học và chỉnh, thay vì gán hai điều kiện hoàn tất chặn nhau vô hạn.

Nếu là mâu thuẫn quyền quyết định thật, cần đưa cho người có thẩm quyền làm rõ. Không dùng nguyên mẫu để tự bỏ quy tắc bắt buộc. Phải ghi giả định nào cho phép làm phần chuẩn bị và điều kiện nào vẫn cần trước khi công nhận hoàn tất.

### 7.3. Đánh giá tác động dây chuyền và điểm dùng chung

Nếu D chưa rõ, E có thể thu sai ý nghĩa và F có báo cáo sai dù tính toán đúng. Nếu G thiếu, dữ liệu có thể chỉ cho thấy công việc kẹt mà không ai giải quyết. Một đầu ra dùng chung có thể giúp nhiều khoảng trống, nhưng cũng tạo điểm cần theo dõi sát.

Không cộng toàn bộ lợi ích của E, F và H như ba lợi ích độc lập nếu cùng hỗ trợ một kết quả đo lường. Cũng chưa gọi chuỗi D–E–F–H là đường găng khi chưa có thời lượng, quan hệ đầy đủ, lịch và nguồn lực của phạm vi kế hoạch.

## 8. Dùng phép đo để kiểm tra nhận định nguyên nhân

### 8.1. Giữ định nghĩa trước khi so sánh

Hai phép đo sau là **đề xuất**, cần xác nhận lịch tính, múi giờ, tập phiếu, kỳ và nguồn sự kiện:

```text
Thời gian chờ của một lượt đã bắt đầu xử lý
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tuổi chờ của lượt còn mở
= Mốc báo cáo − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Nếu bốn phiếu đủ điều kiện có một phiếu đúng 20 triệu chọn sai, tỷ lệ trên tập đó là 25%. Một phiếu thiếu chứng từ vẫn bị chọn cấp là vi phạm điều kiện đầu vào, báo riêng; không đưa vào mẫu số phiếu đủ điều kiện để pha loãng tỷ lệ. Cấp được sửa sau không thay thế lần đầu. Mẫu số bằng 0 là chưa đánh giá được, không tự coi 0%.

Ví dụ một lượt vào hàng chờ lúc 09:00 và bắt đầu lúc 09:30 có chờ 30 phút. Lượt khác vào 09:10, vẫn chưa bắt đầu ở mốc 12:00 có tuổi chờ 170 phút; không có chờ đã kết thúc và không gán bằng 0. Giờ quyết định cuối không thay mốc bắt đầu xử lý.

Những định nghĩa này giúp phân biệt khoảng trống đo lường với khoảng trống hiệu năng. Thiếu mốc chờ khiến ta chưa đo được đúng; nó không tự chứng minh đó là nguyên nhân khiến người duyệt bắt đầu chậm. Thêm mốc có thể làm lộ công việc chờ trước đây không nhìn thấy, chứ không có nghĩa công việc chờ mới do việc đo tạo ra.

### 8.2. Phân đoạn theo giả thuyết và tìm ngoại lệ

Nếu nghi lỗi ngưỡng, xem nhóm dưới/ngay/trên ngưỡng, phiên bản quy tắc và đường tiếp nhận. Nếu nghi thiếu chủ nhận, phân biệt chưa phân công với đã phân công nhưng chưa bắt đầu. Nếu nghi gửi trùng tạo tải, cần mã yêu cầu và tác động phát sinh; đếm thông điệp nhận không đủ chứng minh có công việc trùng.

Tìm cả trường hợp không phù hợp với dự đoán. Ví dụ cùng cấu hình nhưng phiếu đúng 20 triệu vẫn tới giám đốc có thể cho thấy đường xử lý khác, can thiệp thủ công, trạng thái sau sửa hoặc đầu vào thực tế không giống nhau. Không bỏ các trường hợp đó chỉ vì làm giả thuyết bớt đẹp.

Phân đoạn không tự chứng minh quan hệ nhân quả. Nó giúp chọn kiểm tra và thu hẹp phạm vi. Cần cơ chế hợp lý và nguồn đủ đáng tin để kết luận.

### 8.3. So sánh trước/sau trong giới hạn bằng chứng

Sau thay đổi, nên kiểm tra:

- Điều kiện bắt buộc có đúng trên các ca đại diện và ranh giới không?
- Cơ chế nghi gây lỗi có thực sự được thay đúng đường/phiên bản không?
- Chỉ số dùng cùng định nghĩa, tập phiếu và cách xử lý công việc còn mở không?
- Khối lượng, cơ cấu phiếu, nguồn lực và những thay đổi khác có tương đương hoặc đã được ghi nhận không?
- Có tác động chuyển sang bước khác, như giảm chờ chọn cấp nhưng tăng hàng chờ xác minh không?

Nếu chỉ thấy mẫu thử đúng, kết luận “đã hỗ trợ cơ chế sửa trên mẫu/phạm vi thử” thay vì “đã xóa mọi nguyên nhân của sai cấp”. Nếu chỉ số giảm sau nhiều thay đổi đồng thời, có thể báo kết quả chung và giới hạn quy kết; không tự gán một tỷ lệ giảm riêng cho từng hành động.

## 9. Tổng hợp đánh giá để lựa chọn hướng xử lý

### 9.1. Ma trận nguyên nhân và phụ thuộc

Một bảng tổng hợp có thể nối các thông tin mà không trộn chúng:

| Khoảng trống | Kết luận nguyên nhân hiện có | Phụ thuộc khắc phục chủ yếu | Việc tiếp theo đề xuất | Bằng chứng cần để xác nhận |
|---|---|---|---|---|
| G-01 tiền lẻ qua kiểm tra | Điều kiện “> 0” chưa kiểm tra tính nguyên trên V1; phạm vi đường khác còn mở | Diễn giải tiền, quyền sửa, đường xử lý, ca thử | Sửa/kiểm chứng điều kiện trong phạm vi; rà các đường liên quan | Ca không hợp lệ bị chặn trước bước tiếp; ca hợp lệ không bị sai |
| G-02 thiếu chứng từ vẫn chọn cấp | Có căn cứ thứ tự sai trên đường đã xét; nguồn gốc thiết kế chưa rõ | Tiêu chuẩn/kết quả chứng từ, phiên bản, điều kiện chặn, chủ xác minh | Chặn trường hợp đã biết thiếu/chưa đủ điều kiện; xác minh phạm vi toàn luồng | Trả bổ sung trước chọn cấp; đủ mới chọn cấp; chưa rõ không tự coi đủ |
| G-03 đúng ngưỡng sai cấp | Dấu ≤ gây sai trên cấu hình/ca mô phỏng đã nêu; lý do lỗi lọt qua còn mở | Quy tắc rõ, quyền sửa, bộ ca ranh giới, dấu vết | Sửa cơ chế sai; xác định hồ sơ bị ảnh hưởng; xem nhánh kiểm soát thay đổi | Ca dưới/ngay/trên ngưỡng và đúng phiên bản cho kết quả mong đợi |
| G-04 thiếu dữ liệu đo | Nguồn đã xem chưa lưu đủ lịch sử/sự kiện; nguồn khác chưa rõ | Định nghĩa đo, mã lượt, nguồn, quyền, thu/đối chiếu | Xác minh nguồn bổ sung; thiết kế thu đúng và công bố hạn chế lịch sử | Tính lại được từ dữ liệu gốc; có tuổi chờ và không xóa lần đầu |
| Ngoại lệ chưa phân công không có chủ | Chủ quy trình xác nhận chưa giao vai trò; ảnh hưởng tổng thời gian chưa xác định | Quyền, người nhận, thông tin, công suất, tuyến quá hạn | Phân định trách nhiệm và thử bàn giao | Ca có chủ nhận và xử lý theo quyền, vẫn giữ đúng cấp |

Những dòng này không phải năm dự án độc lập. Một đầu ra về phiên bản dữ liệu có thể hỗ trợ nhiều dòng; một thay đổi công nghệ có thể cần đồng thời thay quy trình và trách nhiệm.

### 9.2. Phân biệt khắc phục ca hiện tại, sửa cơ chế và ngăn tái diễn

Ví dụ G-03:

- **Khắc phục trường hợp bị ảnh hưởng:** xác định phiếu nào cần xem lại và giao người có thẩm quyền quyết định cách xử lý; giữ lịch sử.
- **Sửa cơ chế:** thay thực thi ngưỡng sai và kiểm chứng đúng phạm vi.
- **Giảm khả năng tái diễn:** xem trách nhiệm cập nhật quy tắc, ca ranh giới, quản lý phiên bản và kiểm tra khi thay đổi.

Sửa cấp của một phiếu không tự sửa cấu hình. Sửa cấu hình không tự giải quyết mọi hồ sơ cũ. Thêm một ca thử cũng chưa tự chứng minh quá trình thay đổi từ nay luôn đúng. Mỗi lớp cần mục đích và bằng chứng phù hợp.

Nếu cần biện pháp tạm, phải giữ điều kiện bắt buộc và có chủ trách nhiệm, phạm vi, thời hạn xem xét lại. Ví dụ đề xuất đối chiếu thêm các phiếu đúng ngưỡng trong lúc sửa cấu hình không cho phép tiếp tục coi sai cấp là đạt. Lựa chọn kiểm soát cụ thể cần được người có thẩm quyền xác nhận theo bối cảnh; BA không tự trao quyền duyệt hoặc sửa hàng loạt.

### 9.3. Chọn việc cần nghiên cứu tiếp

Không phải mọi giả thuyết đều được điều tra sâu như nhau. Có thể ưu tiên dựa trên mức ảnh hưởng, điều kiện bắt buộc, phạm vi, bằng chứng hiện có, công sức kiểm tra và khả năng kết quả làm thay đổi quyết định.

Một giả thuyết thiếu bằng chứng nhưng có thể làm phương án không khả thi nên được xác minh sớm. Một cơ chế sai đã rõ có thể được sửa trong phạm vi phù hợp trong khi tiếp tục nghiên cứu nguyên nhân kiểm soát sâu hơn. Không cần chờ một cuộc điều tra vô hạn mới xử lý vấn đề đã chứng minh.

Cũng cần có điều kiện kết thúc điều tra theo phạm vi: đã mô tả được cơ chế đủ để chọn hướng tác động, đã xem các giải thích cạnh tranh quan trọng, đã biết giới hạn và có cách kiểm chứng kết quả. Nếu chưa đạt, ghi việc còn mở thay vì gắn nhãn “nguyên nhân gốc” cho có vẻ hoàn tất.

### 9.4. Xác định người xác nhận theo nội dung

| Nội dung | Vai trò tham gia/xác nhận đề xuất |
|---|---|
| Quy tắc và kết quả nghiệp vụ | Chủ quy trình/người có thẩm quyền chính sách |
| Cách làm, bàn giao và khả năng nhận ngoại lệ | Người vận hành, quản lý trách nhiệm liên quan |
| Cấu hình, phiên bản, đường xử lý, nguồn sự kiện | Nhóm kỹ thuật/triển khai và chủ hệ thống phù hợp |
| Ý nghĩa dữ liệu, quyền và chất lượng nguồn | Chủ dữ liệu và vai trò kiểm soát liên quan |
| Công thức, phạm vi và diễn giải chỉ số | Chủ chỉ số, chủ quy trình, người phân tích dữ liệu |
| Ưu tiên đầu tư hoặc thay đổi phạm vi | Người có thẩm quyền quyết định thay đổi |

BA giữ liên kết giữa khoảng trống, bằng chứng, giả thuyết, phụ thuộc và đề xuất. Người cung cấp bằng chứng không mặc nhiên có quyền quyết định mọi hướng xử lý. Không dùng cuộc họp đông người để thay thế một quyết định thuộc quyền cụ thể.

## 10. Mẫu hồ sơ cho từng khoảng trống

```text
1. Mã và phát biểu khoảng trống
   Phạm vi, điều kiện mục tiêu, hiện trạng, tác động đã quan sát.
2. Bằng chứng
   Nguồn, phiên bản, mã trường hợp, thời điểm và giới hạn.
3. Giả thuyết nguyên nhân
   Cơ chế, dự đoán, ủng hộ, phản bác, cách kiểm tra, trạng thái.
4. Kết luận hiện tại
   Điều đã xác nhận trong phạm vi; phần sâu hơn/chưa biết.
5. Phụ thuộc
   Đầu vào/đầu ra cần có, loại, hướng, điều kiện bàn giao, chủ theo dõi.
6. Hướng xử lý
   Ca bị ảnh hưởng, sửa cơ chế, kiểm soát tái diễn; phương án còn mở.
7. Bằng chứng khắc phục
   Ca, dữ liệu, mức đạt, phạm vi và người xác nhận đề xuất.
8. Quyết định tiếp theo
   Việc cần làm rõ, ai quyết định, ảnh hưởng nếu chưa có kết quả.
```

Khi nhiều khoảng trống dùng chung một nguyên nhân, liên kết tới cùng bản ghi nguyên nhân thay vì sao chép rồi sửa không nhất quán. Khi một phụ thuộc thay đổi, rà những dòng sử dụng nó. Giữ phiên bản để biết quyết định nào dựa trên bằng chứng và giả định tại thời điểm nào.

Trạng thái “đã sửa”, “đã thử”, “đã đáp ứng tiêu chí trong phạm vi” và “đã đạt mục tiêu vận hành” cần được phân biệt. Bài học chỉ tạo cách phân tích và ví dụ; chưa khẳng định các hành động triển khai hay nghiệm thu đã diễn ra.

## 11. Bài tập thực hành

Làm bài trước khi đọc phần tự đối chiếu. Dữ kiện sau là giả lập và độc lập với một tổ chức thật.

### Bài 1 — Phân loại và viết giả thuyết có thể kiểm tra

Một báo cáo có bốn câu:

1. “Phiếu đúng 20 triệu đồng, chứng từ đủ, lần đầu chọn trưởng bộ phận.”
2. “Do nhân viên thiếu ý thức nên chắc chắn là nguyên nhân gốc.”
3. “Cần người có quyền sửa cấu hình trước khi hoàn tất thay đổi cấu hình.”
4. “Hai việc cần cùng một chuyên gia trong tuần này nên một việc gây ra lỗi của việc kia.”

Yêu cầu:

- Phân loại sự kiện, kết luận chưa có căn cứ, phụ thuộc và nhầm lẫn quan hệ.
- Viết hai giả thuyết cạnh tranh cho câu 1; mỗi giả thuyết có một dự đoán và một nguồn kiểm tra.
- Nêu một dữ kiện có thể làm bạn phải thay đổi kết luận “dấu so sánh là nguyên nhân”.

### Bài 2 — Đánh giá nguyên nhân từng khoảng trống

Bộ dữ kiện:

- Ca tiền 2.000,5 đồng qua điều kiện; cấu hình đường đang xét chỉ kiểm tra “> 0”.
- Phiếu 15 triệu đồng thiếu chứng từ được chọn cấp trước; dấu vết cùng phiên bản xác nhận kiểm tra chứng từ chạy sau.
- Phiếu đủ điều kiện đúng 20 triệu đồng chọn trưởng bộ phận; đúng đường/phiên bản dùng điều kiện “≤ 20 triệu”. Mô phỏng chỉ đổi thành “< 20 triệu” cho kết quả đúng tại ngưỡng.
- Nhật ký chỉ giữ cấp hiện tại, chưa có mốc vào hàng chờ/bắt đầu xử lý; chưa xác minh nguồn khác.
- Chưa có bằng chứng về bộ ca kiểm chứng phiên bản đó hoặc năng lực của người cấu hình.

Quy tắc bắt buộc là tiền nguyên dương trước; thiếu chứng từ trả bổ sung trước chọn cấp; đủ điều kiện thì dưới 20 triệu trưởng bộ phận, từ 20 triệu giám đốc.

Hãy lập bảng bốn dòng với cơ chế được hỗ trợ, điều chưa được kết luận, một việc xác minh tiếp và một phụ thuộc khắc phục. Sau đó nhận xét đề xuất “chỉ đào tạo mọi người là giải quyết xong”.

### Bài 3 — Lập phụ thuộc mà không nối mọi việc

Có các đầu ra đề xuất:

- A: sửa điều kiện tiền và dấu so sánh ngưỡng đã rõ.
- B: xác nhận tiêu chuẩn chứng từ và kết quả đủ/thiếu/chưa rõ.
- C: hoàn tất kiểm chứng điều kiện chứng từ trước chọn cấp trên toàn phạm vi đã chọn.
- D: thống nhất mã lượt, định nghĩa sự kiện và chỉ số.
- E: thu và đối chiếu dữ liệu theo D.
- F: xác nhận báo cáo trên dữ liệu E.
- G: xác nhận chủ nhận ngoại lệ và cách bàn giao.
- H: diễn tập toàn luồng với định tuyến, ngoại lệ và phép đo.

Yêu cầu:

1. Vẽ các quan hệ tiên quyết cần thiết, giải thích hướng mũi tên.
2. Nêu ít nhất hai việc có thể chuẩn bị song song, và hai cạnh không nên tự thêm.
3. Nếu A và E cần cùng một chuyên gia không đủ thời gian, đây là loại quan hệ gì?
4. Có đủ dữ liệu để gọi một chuỗi là đường găng và chốt ngày hoàn thành chưa?

### Bài 4 — Kiểm tra lập luận từ số liệu

Trong một tập bốn phiếu hợp lệ, đủ chứng từ định tuyến lần đầu, có một phiếu đúng 20 triệu chọn sai rồi được sửa. Có thêm một phiếu thiếu chứng từ vẫn bị chọn cấp. Một lượt A vào hàng chờ 08:00, bắt đầu 08:30; lượt B vào 08:10, chưa bắt đầu ở mốc 11:00, cùng ngày/múi giờ và dùng thời gian lịch.

Sau thay đổi, mẫu mới không thấy sai cấp, nhưng nhóm đồng thời đổi người nhận và chỉ lấy phiếu từ một kênh. Nhóm viết: “Cấu hình mới đã xóa mọi nguyên nhân, giảm sai cấp 100% và chờ chỉ 30 phút.”

Yêu cầu:

- Tính tỷ lệ sai cấp lần đầu của tập cũ theo định nghĩa trong bài và báo vi phạm khác.
- Tính chờ A và tuổi chờ B.
- Chỉ ra giới hạn của câu kết luận sau thay đổi.
- Nêu cách diễn đạt kết quả trung thực hơn và dữ kiện cần thêm.

## 12. Gợi ý tự đối chiếu

### Bài 1

Câu 1 là sự kiện giả lập chứng minh một kết quả không đáp ứng ngưỡng. Câu 2 là quy kết con người chưa có bằng chứng và chưa mô tả cơ chế. Câu 3 là phụ thuộc về quyền/điều kiện hoàn tất thay đổi; nó không tự giải thích vì sao cấu hình ban đầu sai. Câu 4 nhầm tranh chấp nguồn lực với quan hệ gây ra.

Hai giả thuyết có thể là:

- Cấu hình đúng đường dùng ≤: dự đoán ca đúng ngưỡng vào trưởng bộ phận khi thực thi quy tắc đó; kiểm tra phiên bản và mô phỏng cùng đầu vào.
- Kết quả hiển thị là cấp hiện tại đã bị sửa hoặc thuộc đường xử lý khác: dự đoán dấu vết lần đầu/đường khác với điều đang xem; đối chiếu mã lượt, phiên bản và lịch sử.

Nếu cấu hình được xem không phải cấu hình đã xử lý phiếu, hoặc dấu vết cho thấy đầu vào thực tế khác giá trị đang hiển thị, cần xem lại kết luận về dấu so sánh. Không bỏ dữ kiện đó để giữ giả thuyết ban đầu.

### Bài 2

| Khoảng trống | Cơ chế được hỗ trợ | Chưa được kết luận | Xác minh tiếp/phụ thuộc mẫu |
|---|---|---|---|
| Tiền lẻ qua | “> 0” không kiểm tra tính nguyên trên đường đã xét | Mọi đường đều lỗi; người dùng là nguyên nhân gốc | Kiểm tra chuẩn hóa/đường khác; cần quy ước giá trị, quyền sửa và ca thử |
| Thiếu chứng từ vẫn chọn cấp | Thứ tự thực thi sai cùng phiên bản | Vì sao thiết kế như vậy; có thao tác bỏ qua ở đường khác không | Rà phạm vi đường xử lý; cần tiêu chuẩn chứng từ và điều kiện chặn |
| Sai ở 20 triệu | Dấu ≤ gây sai trên cấu hình/ca mô phỏng đã nêu | Bộ ca chắc chắn thiếu hoặc người cấu hình thiếu kỹ năng | Xem nguồn thay đổi và ca kiểm chứng; cần quyền sửa, ca ranh giới, dấu vết |
| Thiếu dữ liệu đo | Nguồn hiện có không đủ lịch sử/mốc theo định nghĩa | Không có nguồn nào khác; thiếu nhật ký gây toàn bộ chờ | Xác minh nguồn khác; cần định nghĩa chỉ số, mã lượt, sự kiện và đối chiếu |

Chỉ đào tạo không sửa được cơ chế thực thi sai hoặc tạo lại dữ liệu lịch sử chưa tồn tại. Đào tạo có thể cần khi xác định nhiệm vụ mới hoặc chênh lệch kiến thức, nhưng không được chọn làm đáp án duy nhất khi chưa có căn cứ. Cũng chưa có cơ sở thay toàn bộ công cụ.

### Bài 3

Một tập cạnh theo điều kiện hoàn tất có thể là B → C, D → E, E → F, A → H, C → H, F → H, G → H. Mũi tên nghĩa là đầu ra trước cần có để xác nhận đầu ra sau hoàn tất theo phạm vi. Có thể bổ sung cạnh nếu phương án cụ thể tạo điều kiện thật, nhưng phải giải thích.

A, B, D và G có thể được nghiên cứu/chuẩn bị song song nếu nguồn lực cho phép. Bố cục báo cáo có thể phác trước khi dữ liệu xong, nhưng F chưa thể được xác nhận. Không tự thêm B → A vì tiền/ngưỡng đã rõ; không tự thêm F → A vì báo cáo không phải điều kiện để sửa cơ chế sai đã biết.

A và E cùng cần chuyên gia là giới hạn nguồn lực, không mặc nhiên là đầu ra A cần cho E hoặc A gây lỗi E. Cần điều chỉnh phân công/lịch/phạm vi theo quyền. Chưa có thời lượng, lịch, nguồn lực và toàn bộ quan hệ nên chưa đủ xác định đường găng hoặc ngày hoàn thành.

### Bài 4

Tỷ lệ sai cấp lần đầu của tập cũ là `1/4 × 100% = 25%`. Phiếu thiếu chứng từ bị chọn cấp là một vi phạm đầu vào báo riêng, không nằm trong mẫu số đủ điều kiện. Sửa sau không xóa lần sai đầu.

A chờ 30 phút. B còn mở, tuổi chờ tại 11:00 là 170 phút; không có chờ đã kết thúc và không được gán 0. Một lượt A không đại diện toàn bộ hàng chờ.

Mẫu sau khác kênh và người nhận, chưa biết độ tương thích, kích thước và công việc còn mở. Không thấy lỗi trong mẫu hữu hạn chưa chứng minh mọi nguyên nhân đã bị xóa. Cũng không thể quy toàn bộ thay đổi cho cấu hình chỉ từ so sánh đó.

Có thể viết: “Trên mẫu sau thay đổi đã quan sát, chưa ghi nhận sai cấp theo tiêu chí và phạm vi nêu rõ. Kết quả thử cơ chế tại ranh giới hỗ trợ việc sửa biểu thức trên đường đã xét. Chưa đủ cơ sở quy toàn bộ cải thiện vận hành cho cấu hình hoặc suy rộng mọi kênh; cần dữ liệu cùng định nghĩa, phạm vi và thông tin công việc còn mở.” Cần bổ sung quy mô mẫu, phiên bản, kênh, cơ cấu phiếu, nguồn lực và các thay đổi đồng thời.

## 13. Những lỗi cần phát hiện trước khi chuyển sang lựa chọn giải pháp

| Lỗi | Dấu hiệu | Cách sửa |
|---|---|---|
| Lấy giải pháp làm nguyên nhân | “Do chưa mua hệ thống X” | Nêu cơ chế hiện chưa đáp ứng và xem các cách tác động |
| Hỏi đủ năm lần nhưng không có nguồn | Chuỗi dài kết thúc bằng quy kết quản lý | Ghi giả thuyết và dừng ở điểm chưa có bằng chứng |
| Chỉ tìm dữ kiện ủng hộ | Bỏ qua ca cùng cấu hình mà không lỗi | Kiểm tra đường, phiên bản và giải thích cạnh tranh |
| Trộn nguyên nhân với phụ thuộc | “Cần quyền sửa” được ghi là nguyên nhân đã gây lỗi | Tách cơ chế tạo lỗi và điều kiện khắc phục |
| Gắn mọi việc tuần tự | Phần tiền phải chờ danh mục chứng từ và báo cáo | Phân rã đầu ra, chỉ giữ quan hệ có lý do |
| Bỏ qua nguồn lực | Nhiều việc song song cùng cần một người | Ghi giới hạn nguồn lực riêng và kiểm tra khả thi |
| Quên điều kiện bắt buộc | Bỏ chứng từ để giảm chờ | Giữ ràng buộc tiền → chứng từ → cấp trong mọi hướng xử lý |
| Đóng khoảng trống bằng hoạt động | Sửa một ca hoặc đào tạo là coi hoàn tất | Đối chiếu cơ chế, phạm vi và bằng chứng kết quả |

Kết quả cần có cho mỗi khoảng trống là một lập luận có thể xem xét: điều gì đã được chứng minh, cơ chế nào đang được hỗ trợ, điều gì còn phải xác minh và những đầu ra nào cần có để khắc phục. Khi giữ rõ các lớp đó, nhóm có cơ sở chọn đúng việc và phối hợp đúng thứ tự mà không biến giả định thành sự thật.