# Đánh giá chất lượng đầu ra BA bằng tiêu chí phù hợp mục đích sử dụng

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định ai sẽ dùng một đầu ra phân tích nghiệp vụ (BA), dùng để làm gì và trong giai đoạn nào.
- Chuyển kỳ vọng “tài liệu tốt” thành tiêu chí quan sát được và bằng chứng kiểm tra cụ thể.
- Phân biệt lỗi chặn sử dụng với điểm có thể cải thiện sau, không để điểm tổng che khuất sai sót nghiệp vụ.
- Thực hiện một phiên rà soát ngắn, ghi kết luận có điều kiện và kiểm chứng lại sau khi sửa.
- Đánh giá một gói yêu cầu phân luồng duyệt chi, gồm quy tắc, bảng quyết định, ca kiểm thử và định nghĩa chỉ số.

## 1. Chất lượng là phù hợp với việc đầu ra phải giúp người khác làm

Đầu ra BA có thể là ghi chép phỏng vấn, mô hình BPMN, bảng quyết định DMN, đặc tả API, truy vấn đối soát SQL, phân tích Fit-Gap hoặc khuyến nghị lựa chọn nhà cung cấp. Chúng không có cùng một mục đích, nên không thể dùng một checklist hình thức để kết luận tất cả đều tốt.

Một sơ đồ quy trình dễ đọc nhưng bỏ sót nhánh trả hồ sơ không đủ an toàn để triển khai. Một bản ghi chép còn nhiều câu hỏi mở vẫn có thể đủ tốt cho buổi khám phá tiếp theo, nếu câu hỏi, giả định và người cần xác nhận được thể hiện rõ.

**Phù hợp mục đích sử dụng** nghĩa là người nhận có thể dùng đầu ra để thực hiện công việc hoặc ra quyết định đã định, với mức rủi ro đã được chấp nhận.

Cần tách ba lớp đánh giá:

| Lớp đánh giá | Câu hỏi | Ví dụ bằng chứng |
|---|---|---|
| Cách làm | BA đã thực hiện các bước cần thiết chưa? | Có phỏng vấn, có rà soát chéo, có người xác nhận |
| Chất lượng đầu ra | Những gì bàn giao có đúng và đủ để sử dụng không? | Quy tắc không mâu thuẫn, trường dữ liệu có nghĩa rõ, ca biên có kết quả mong đợi |
| Giá trị sau thay đổi | Giải pháp có tạo ra kết quả mong muốn không? | Thời gian chờ giảm, tỷ lệ sai cấp duyệt giảm theo cách đo đã thống nhất |

Đã tổ chức workshop không chứng minh đặc tả đúng. Đã được ký xác nhận cũng không chứng minh mọi lỗi đã hết. Ngược lại, tài liệu đúng chưa đủ để khẳng định thay đổi có giá trị: vận hành, tích hợp và mức độ sử dụng còn ảnh hưởng đến kết quả.

## 2. Chốt mục đích trước khi chọn tiêu chí

Trước một phiên đánh giá, viết một “thẻ mục đích sử dụng” ngắn. Không cần thêm biểu mẫu phức tạp; cần làm rõ những điều người rà soát dễ hiểu khác nhau.

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Đầu ra và phiên bản | Đang đánh giá đúng tài liệu, mô hình hoặc gói bàn giao nào? |
| Người sử dụng | Ai trực tiếp dùng? Ai chịu hậu quả nếu nội dung sai? |
| Việc phải làm | Người nhận sẽ quyết định, lập trình, kiểm thử, vận hành hay phê duyệt điều gì? |
| Phạm vi | Bao gồm và không bao gồm trường hợp nào? |
| Mức hoàn thiện cần có | Bản khám phá, bản để ước lượng, bản sẵn sàng triển khai hay bản nghiệm thu? |
| Rủi ro trọng yếu | Sai phần nào có thể làm sai tiền, sai quyền hạn, lộ dữ liệu hoặc tắc vận hành? |
| Bằng chứng và người quyết định | Kiểm tra bằng cách nào? Ai có quyền xác nhận nghiệp vụ và chấp nhận sử dụng? |

### Ví dụ: cùng một BPMN, hai cách đánh giá

**Dùng để thảo luận quy trình hiện tại:** cần thể hiện đúng các bên tham gia, điểm bàn giao, đường đi phổ biến và những ngoại lệ đã biết. Nhánh chưa rõ có thể để mở nếu gắn người cần xác minh. Không nên tự vẽ chi tiết cho đầy sơ đồ.

**Dùng để triển khai luồng tự động:** ngoài nội dung trên, cần đủ điều kiện rẽ nhánh, trạng thái, sự kiện và cách xử lý ngoại lệ thuộc phạm vi triển khai. Nhóm phát triển phải phân biệt được quy tắc đã chốt với điều chưa chốt.

Một mô hình có thể đạt mục đích thứ nhất nhưng chưa đạt mục đích thứ hai. Khi kết luận, phải ghi rõ “đạt để làm gì”, không chỉ ghi “đạt”.

## 3. Chuyển tiêu chí thành điều có thể kiểm tra

Tiêu chí “rõ ràng”, “đầy đủ” hay “chuyên nghiệp” chưa đủ để hai người rà soát cho kết luận tương tự nhau. Mỗi tiêu chí nên có:

> Đối tượng kiểm tra + điều kiện đạt + cách kiểm tra + bằng chứng cần lưu.

Ví dụ, thay “quy tắc phải rõ” bằng:

> Với mỗi trường hợp tại ngưỡng duyệt, bảng quyết định trả về đúng một kết quả đã thống nhất; kiểm tra bằng bộ dữ liệu dưới ngưỡng, bằng ngưỡng và trên ngưỡng, lưu kết quả thực tế cạnh kết quả mong đợi.

### Các chiều chất lượng thường hữu ích

| Chiều đánh giá | Dấu hiệu có thể kiểm tra | Không nên thay bằng |
|---|---|---|
| Đúng nghiệp vụ | Nội dung khớp quy tắc được chủ nghiệp vụ xác nhận; ví dụ tính ra đúng | Người viết nói “em hiểu là như vậy” |
| Đủ cho phạm vi | Các luồng, dữ liệu, ngoại lệ và quyết định cần cho mục đích đã được bao phủ | Tài liệu dài hoặc có nhiều mục |
| Nhất quán | Thuật ngữ, ngưỡng, đơn vị, trạng thái và kết quả không mâu thuẫn giữa các đầu ra | Dùng chung một mẫu trình bày |
| Kiểm chứng được | Có thể lập đầu vào, hành động và kết quả mong đợi để xác định đúng/sai | Một câu chỉ nói “nhanh”, “dễ dùng”, “chính xác” |
| Truy vết được | Biết yêu cầu xuất phát từ đâu và được thể hiện, kiểm tra ở đâu | Có nhiều đường dẫn nhưng không rõ quan hệ |
| Khả thi | Các bên triển khai và vận hành xác nhận được khả năng đáp ứng, hoặc nêu rõ giới hạn | BA tự cam kết thay nhóm kỹ thuật |
| Dễ sử dụng | Người nhận tìm được thông tin và thực hiện được việc đã định mà không phải đoán | Màu sắc đẹp, sơ đồ vừa một trang |
| Còn hiệu lực, an toàn để chia sẻ | Đúng phiên bản, đúng đối tượng truy cập, không chứa dữ liệu riêng tư không cần thiết | Tên file có chữ “final” |

Không phải mọi đầu ra đều cần cùng mức chi tiết ở tất cả các chiều. Ghi chép khám phá có thể chưa có tiêu chí nghiệm thu hoàn chỉnh. Bảng quy tắc dùng để lập trình thì không được để ngưỡng số tiền ở trạng thái “sẽ hỏi sau”.

### Áp dụng khác nhau theo đầu ra

| Đầu ra | Một tiêu chí sát mục đích sử dụng |
|---|---|
| BPMN để thống nhất quy trình | Đại diện từng vai trò đi qua được các nhánh thuộc phạm vi và chỉ ra đúng trách nhiệm của mình |
| DMN hoặc bảng quyết định để cấu hình | Các điều kiện bao phủ miền đầu vào đã chốt; chính sách khớp luật rõ; không tạo kết quả ngoài ý muốn |
| Đặc tả API để tích hợp | Mỗi trường có nghĩa, kiểu, đơn vị và điều kiện bắt buộc; lỗi, trạng thái và trách nhiệm giữa các hệ thống rõ |
| SQL để đối soát | Có nguồn chuẩn, khóa ghép, phạm vi thời gian và cách xử lý bản ghi trùng; kết quả được kiểm bằng dữ liệu có đáp án |
| Fit-Gap để quyết định phạm vi | Mỗi kết luận fit hoặc gap có bằng chứng, tác động và phương án xử lý; giả định chưa xác minh được lộ rõ |
| Khuyến nghị nhà cung cấp | Kiểm tra điều kiện bắt buộc trước khi chấm điểm; bằng chứng và lý do loại tách khỏi điểm ưu tiên |
| Hồ sơ năng lực BA | Người xem thấy vấn đề, đóng góp cá nhân, đầu ra và kết quả; dữ liệu nhạy cảm đã được xử lý phù hợp |

Không dùng điểm ưu tiên để bù cho việc nhà cung cấp chưa chứng minh điều kiện bắt buộc. Đây cũng là tư duy cần áp dụng khi đánh giá chính đầu ra BA: một lỗi chặn không được bù bằng nhiều điểm trình bày đẹp.

## 4. Phân biệt điều kiện chặn với mức độ hoàn thiện

### 4.1. Điều kiện chặn sử dụng

Điều kiện chặn là tiêu chí mà nếu không đạt, đầu ra chưa được dùng cho mục đích đang xét. Ví dụ với đặc tả phân luồng duyệt chi:

- Không được định tuyến phiếu có số tiền không hợp lệ.
- Không được chọn cấp duyệt khi phiếu hợp lệ nhưng thiếu chứng từ.
- Không được diễn đạt sai mốc 20 triệu đồng.
- Quy tắc, mô hình và tiêu chí nghiệm thu không được cho kết quả trái nhau.
- Phần chưa xác nhận có thể làm thay đổi logic không được che dưới dạng sự thật đã chốt.

Các điều kiện chặn phải được thống nhất theo rủi ro và mục đích. Thiếu số phiên bản trên một bản nháp nội bộ và thiếu logic ngưỡng tiền trong bản triển khai không có cùng mức nghiêm trọng.

### 4.2. Mức độ hoàn thiện

Sau khi kiểm tra điều kiện chặn, có thể dùng thang mô tả đơn giản:

| Mức | Cách hiểu |
|---|---|
| Chưa dùng được | Sai hoặc thiếu thông tin khiến người nhận có thể thực hiện sai việc |
| Dùng được có điều kiện | Phần còn thiếu được khoanh rõ, không ảnh hưởng phần sử dụng được cho phép, có người và hạn xử lý |
| Đủ dùng cho mục đích | Người nhận thực hiện được việc đã định, có bằng chứng cho tiêu chí trọng yếu |
| Cải thiện thêm | Có thể tăng khả năng tra cứu, tái sử dụng hoặc bảo trì nhưng không chặn mục đích hiện tại |

“Có điều kiện” không phải cách đổi tên một lỗi nghiêm trọng. Nếu chưa rõ ai duyệt tại đúng 20 triệu đồng, không thể cho phép triển khai toàn bộ luồng chỉ bằng ghi chú “sẽ bổ sung”.

Nếu tổ chức cần điểm số, phải công khai trọng số, cách chấm và bằng chứng. Luôn báo kết quả điều kiện chặn riêng. Điểm trung bình cao không tự động cho phép sử dụng.

## 5. Quy trình đánh giá gọn nhưng có bằng chứng

### Bước 1: Chốt bản và mục đích

Ghi phiên bản, phạm vi, người dùng và quyết định cần hỗ trợ. Chỉ định bản được rà soát để tránh người kiểm tra BPMN mới nhưng đọc yêu cầu cũ.

### Bước 2: Chọn tiêu chí theo rủi ro

Ưu tiên phần nếu sai sẽ làm sai quyết định: tiền, thẩm quyền, dữ liệu, trạng thái, ngoại lệ và điểm bàn giao. Không bắt đầu bằng việc chỉnh phông chữ.

### Bước 3: Chuẩn bị bộ bằng chứng

Tùy đầu ra, bằng chứng có thể là:

- Quy tắc đã xác nhận và lịch sử thay đổi.
- Dữ liệu ví dụ gồm ca thường, ca biên, ca lỗi và ngoại lệ.
- Liên kết từ quy tắc đến mô hình và tiêu chí nghiệm thu.
- Kết quả người nhận thử dùng đầu ra.
- Xác nhận khả thi từ kỹ thuật hoặc vận hành.
- Kết quả chạy thử, đối soát và giải thích chênh lệch.

Một checklist được đánh dấu đầy đủ chỉ là kết quả ghi nhận. Nếu không chỉ ra đã kiểm bằng gì, người khác khó kiểm chứng kết luận đó.

### Bước 4: Kiểm tra nội dung và kiểm tra khả năng sử dụng

Có hai câu hỏi khác nhau:

- **Nội dung có khớp những gì đã thống nhất không?** Đối chiếu quy tắc, kiểm tra mâu thuẫn, tính toán và ca biên.
- **Những gì đã thống nhất có giúp đúng người giải quyết đúng vấn đề không?** Để người dùng đầu ra áp dụng vào một tình huống cụ thể.

Chẳng hạn, bảng quyết định có thể đúng về số học nhưng thiếu dữ liệu đầu vào mà hệ thống thực tế không thu thập. Đầu ra đó chưa sẵn sàng triển khai dù kiểm tra các hàng trong bảng đều đúng.

### Bước 5: Ghi phát hiện bằng tác động

Mỗi phát hiện nên có đủ:

| Trường | Nội dung |
|---|---|
| Mã và vị trí | Tìm được đúng đoạn hoặc phần tử cần sửa |
| Quan sát | Điều đang được viết hoặc điều còn thiếu |
| Bằng chứng | Quy tắc, ví dụ hoặc kết quả thử cho thấy vấn đề |
| Tác động | Người dùng đầu ra có thể làm sai điều gì |
| Mức xử lý | Chặn sử dụng, cần sửa trong phạm vi hoặc cải thiện |
| Người xử lý, người xác nhận | Ai sửa và ai có thẩm quyền kết luận đã đúng |
| Điều kiện đóng | Sửa thế nào và kiểm lại bằng gì |

Thay vì “tài liệu chưa rõ”, viết: “Tại R2, điều kiện trưởng bộ phận là số tiền không quá 20 triệu. Với phiếu 20 triệu đủ chứng từ, điều này chọn sai cấp. Cần sửa thành nhỏ hơn 20 triệu và kiểm lại ca bằng ngưỡng.”

### Bước 6: Kết luận và kiểm chứng lại

Kết luận cần nêu mục đích được phép sử dụng, phiên bản, điểm chưa đạt, trách nhiệm và phần phải kiểm lại. Sau khi sửa, chạy lại cả ca bị lỗi và ca lân cận có thể bị ảnh hưởng.

BA tổ chức bằng chứng và làm rõ nội dung. Chủ nghiệp vụ xác nhận quy tắc; người nhận kiểm tra khả năng sử dụng; người có thẩm quyền quyết định chấp nhận theo cơ chế của dự án. Không mặc định một chữ ký của BA thay cho tất cả các vai trò này.

## 6. Ví dụ xuyên suốt: gói yêu cầu phân luồng duyệt chi

### 6.1. Mục đích và dữ kiện gốc

Gói đầu ra sẽ được nhóm phát triển dùng để lập trình phân luồng và nhóm kiểm thử dùng để thiết kế nghiệm thu. Phạm vi chỉ gồm kiểm tra đầu vào, kiểm tra đủ chứng từ và chọn cấp duyệt; chưa bao gồm kết quả duyệt hoặc chi tiền.

Quy tắc của tình huống giả lập:

1. Trước tiên, số tiền phải là **số nguyên dương**, đơn vị đồng Việt Nam.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, **trả lại để bổ sung trước khi chọn cấp duyệt**.
3. Nếu hợp lệ và đủ chứng từ, **trưởng bộ phận duyệt dưới 20.000.000 đồng**.
4. Nếu hợp lệ và đủ chứng từ, **giám đốc duyệt từ 20.000.000 đồng**.
5. Cần đo thời gian chờ và tỷ lệ sai cấp.

Trong bài này, đầu vào `du_chung_tu` đã có giá trị đúng hoặc sai theo checklist của nghiệp vụ. Bài học không tự đặt thêm danh mục chứng từ. Trong dự án thật, nếu checklist và người xác nhận cờ này chưa rõ thì phải xử lý trước khi giao phần kiểm tra chứng từ cho phát triển.

### 6.2. Bản nháp nhìn gọn nhưng chưa đủ chất lượng

Bản nháp mô tả:

> Số tiền lớn hơn 0 là hợp lệ. Trưởng bộ phận duyệt số tiền không quá 20 triệu; giám đốc duyệt trên 20 triệu. Sau khi chọn người duyệt thì kiểm tra chứng từ. Hệ thống cần giảm thời gian xử lý.

Đánh giá theo mục đích triển khai:

| Phát hiện | Bằng chứng | Vì sao chặn sử dụng? |
|---|---|---|
| Chỉ kiểm tra lớn hơn 0 | Giá trị thập phân `1.5` vẫn đi tiếp | Không thực hiện đúng điều kiện số nguyên dương |
| Sai dấu tại ngưỡng | Phiếu 20 triệu đi đến trưởng bộ phận | Chọn sai thẩm quyền |
| Kiểm tra chứng từ sau định tuyến | Phiếu 10 triệu thiếu chứng từ vẫn được chọn cấp trước | Sai thứ tự nghiệp vụ và có thể tạo hàng chờ không hợp lệ |
| “Giảm thời gian” không có định nghĩa | Chưa biết đo từ lúc nào đến lúc nào | Không thể kiểm chứng kết quả và so sánh trước/sau |

Ba dòng đầu là lỗi chặn triển khai logic. Dòng cuối chặn việc sử dụng phần chỉ số để đánh giá kết quả. Việc chặn áp dụng cho mục đích liên quan, không có nghĩa phải hủy mọi công việc khám phá khác.

### 6.3. Diễn đạt lại thành các quy tắc có thể đối chiếu

| Mã | Điều kiện | Kết quả |
|---|---|---|
| BR-01 | Số tiền không phải số nguyên dương | Báo lỗi dữ liệu; không chọn cấp duyệt và không đưa vào hàng chờ duyệt |
| BR-02 | Số tiền là số nguyên dương và thiếu chứng từ | Trả bổ sung; không chọn cấp duyệt |
| BR-03 | Số tiền là số nguyên dương, đủ chứng từ và nhỏ hơn 20.000.000 đồng | Chọn trưởng bộ phận |
| BR-04 | Số tiền là số nguyên dương, đủ chứng từ và từ 20.000.000 đồng trở lên | Chọn giám đốc |

Giá trị rỗng, không phải số, bằng 0, âm hoặc thập phân đều không phải số nguyên dương, nên thuộc nhánh lỗi dữ liệu BR-01.

Có thể dùng bảng quyết định sau để rà soát với chủ nghiệp vụ trước khi biểu diễn bằng DMN:

| Luật | Số nguyên dương? | Đủ chứng từ? | Khoảng tiền | Kết quả |
|---|---|---|---|---|
| D1 | Không | Bất kỳ | Không xét | Lỗi dữ liệu |
| D2 | Có | Không | Không xét | Trả bổ sung |
| D3 | Có | Có | Nhỏ hơn 20.000.000 | Trưởng bộ phận |
| D4 | Có | Có | Từ 20.000.000 trở lên | Giám đốc |

Các hàng được thiết kế để mỗi đầu vào thuộc miền đã nêu chỉ khớp một hàng. “Không xét” không có nghĩa là bỏ qua kiểm tra ở nơi khác; nó cho biết trường đó không quyết định kết quả của hàng này. Không dùng thứ tự hàng để che việc hai luật chồng lấn.

Thứ tự xử lý vẫn phải rõ trong quy trình và đặc tả: kiểm tra số tiền → kiểm tra chứng từ → chọn cấp. Bảng quyết định cho kết quả đúng nhưng BPMN vẫn định tuyến trước khi kiểm tra chứng từ thì gói đầu ra vẫn mâu thuẫn.

### 6.4. Truy vết vừa đủ để phát hiện lệch giữa các đầu ra

| Quy tắc | Điểm cần xuất hiện trong quy trình | Ca kiểm tra tiêu biểu |
|---|---|---|
| BR-01 | Cổng kiểm tra số tiền trước bước chứng từ | Rỗng, chuỗi, 0, âm, thập phân, số nguyên dương nhỏ nhất |
| BR-02 | Nhánh trả bổ sung trước khi chọn cấp | Phiếu 10 triệu thiếu chứng từ |
| BR-03 | Nhánh chọn trưởng bộ phận | Phiếu 19.999.999 đồng đủ chứng từ |
| BR-04 | Nhánh chọn giám đốc | Phiếu 20.000.000 và 20.000.001 đồng đủ chứng từ |

Đây là liên kết logic, không phải yêu cầu mọi dự án phải dùng đúng các mã trên. Mục tiêu là khi một quy tắc đổi, tìm được phần mô hình và kiểm thử có thể bị ảnh hưởng.

Ví dụ tiêu chí nghiệm thu tại ngưỡng:

> Cho một phiếu có số tiền 20.000.000 đồng là số nguyên dương và đủ chứng từ. Khi xử lý phân luồng, hệ thống chọn giám đốc và không tạo phân công cho trưởng bộ phận.

Một ca kiểm thử không đủ chứng minh toàn bộ bảng đúng. Cần bao phủ từng nhánh và các ranh giới, kể cả việc phiếu không hợp lệ không phát sinh tác động phụ.

## 7. Chất lượng định nghĩa chỉ số cũng là chất lượng đầu ra BA

Một yêu cầu “đo thời gian chờ và tỷ lệ sai cấp” chưa đủ để triển khai báo cáo. Người đánh giá phải hỏi về sự kiện, mẫu số, đơn vị và trường hợp bị loại.

Trong bài tập dưới đây, dùng hợp đồng đo sau:

| Thành phần | Định nghĩa cho bài tập |
|---|---|
| Đơn vị quan sát | Một phiếu có số tiền hợp lệ và đủ chứng từ, được phân công lần đầu |
| Bắt đầu chờ | Thời điểm phiếu vào hàng chờ duyệt lần đầu |
| Kết thúc chờ | Thời điểm người được phân công thực hiện hành động xử lý đầu tiên |
| Thời gian chờ | Kết thúc trừ bắt đầu, tính theo phút |
| Sai cấp | Cấp được phân công lần đầu khác cấp đúng theo BR-03 hoặc BR-04 |
| Tỷ lệ sai cấp | Số phiếu sai cấp / số phiếu đủ điều kiện đã được phân công lần đầu × 100% |
| Trường hợp loại khỏi hai chỉ số này | Phiếu có số tiền không hợp lệ hoặc thiếu chứng từ |
| Phiếu chưa có hành động đầu tiên | Chưa có thời gian chờ hoàn tất; báo riêng số lượng và thời gian đang chờ tại thời điểm chốt |

Với cách đo này, thời gian chờ đến hành động đầu tiên **vẫn được tính cho phiếu bị phân sai cấp**. Nó không phải thời gian chờ đến khi đúng cấp bắt đầu xử lý, cũng không phải tổng thời gian hoàn tất phê duyệt.

Một phiếu thiếu chứng từ mà thực tế vẫn bị đưa vào hàng chờ phải được ghi nhận là vi phạm điều kiện định tuyến riêng, không được giấu bằng việc đưa vào mẫu số sai cấp. Nếu có phân công lại, cần thêm cách đo cho lần chuyển tiếp; không tự trộn với chỉ số phân công lần đầu.

Trong dự án thật, hợp đồng đo còn cần kỳ báo cáo, múi giờ, nguồn sự kiện, cách xử lý bản ghi trùng và dữ liệu thiếu. Nếu không có phiếu đủ điều kiện thì tỷ lệ sai cấp là “không áp dụng”, không tự ghi 0%.

Chỉ số sau triển khai là một cách kiểm tra hiệu quả, không thay thế kiểm tra tài liệu trước triển khai. Nếu kết quả thay đổi, cần kiểm tra cả cách đo và yếu tố vận hành trước khi kết luận chất lượng yêu cầu là nguyên nhân.

## 8. Bài thực hành: quyết định gói đầu ra đã đủ dùng chưa

### 8.1. Đề bài

Bạn nhận gói đầu ra sau để rà soát trước khi phát triển:

- Yêu cầu dạng văn bản đã dùng đúng BR-01 đến BR-04.
- Bảng quyết định vẫn ghi “trưởng bộ phận: nhỏ hơn hoặc bằng 20.000.000”.
- BPMN kiểm tra số tiền, sau đó kiểm tra chứng từ, rồi mới chọn cấp.
- Bộ nghiệm thu hiện có ca số tiền 0, phiếu thiếu chứng từ và phiếu 10 triệu đủ chứng từ. Chưa có ca tại ngưỡng hoặc số tiền thập phân.
- Bản nháp báo cáo ghi: “Tỷ lệ sai cấp tính trên tất cả phiếu gửi lên; thời gian chờ là thời gian xử lý trung bình.”

Dữ liệu chạy thử giả lập dưới đây dùng để kiểm tra nội dung báo cáo. Số tiền tính bằng đồng; `1.5` là số thập phân, không phải cách viết 1.500 đồng. Các thời điểm cùng ngày, cùng múi giờ UTC+7. Dấu “—” là không có sự kiện, không phải số 0.

| Phiếu | Số tiền | Đủ chứng từ | Cấp được phân công lần đầu | Vào hàng chờ | Hành động đầu tiên |
|---|---:|---|---|---|---|
| P01 | 0 | Có | Không phân công | — | — |
| P02 | 1.5 | Có | Không phân công | — | — |
| P03 | 10000000 | Không | Không phân công | — | — |
| P04 | 19999999 | Có | Trưởng bộ phận | 09:00 | 09:05 |
| P05 | 20000000 | Có | Trưởng bộ phận | 09:00 | 09:12 |
| P06 | 25000000 | Có | Giám đốc | 09:10 | 09:18 |
| P07 | 5000000 | Có | Trưởng bộ phận | 09:12 | 09:15 |

Thực hiện:

1. Viết thẻ mục đích sử dụng trong tối đa sáu dòng.
2. Chọn ít nhất năm tiêu chí có thể kiểm tra cho gói bàn giao này.
3. Ghi các lỗi chặn và bằng chứng; phân biệt lỗi nội dung với thiếu độ bao phủ kiểm thử.
4. Bổ sung ít nhất bốn ca nghiệm thu còn thiếu, nêu đầu vào và kết quả mong đợi.
5. Theo hợp đồng đo ở mục 7, tính thời gian chờ trung bình và tỷ lệ sai cấp. Giải thích mẫu số.
6. Kết luận được dùng hay chưa, phần nào phải sửa và điều kiện nào để đóng phát hiện.

Không sửa quy tắc nghiệp vụ để khớp kết quả chạy thử. Kết quả thực tế là bằng chứng cần kiểm tra, không tự trở thành quy tắc đúng.

### 8.2. Tự đối chiếu

**Mục đích:** gói dùng để phát triển và thiết kế nghiệm thu luồng phân công lần đầu. Phạm vi gồm hợp lệ số tiền, đủ chứng từ, chọn cấp và định nghĩa hai chỉ số. Rủi ro trọng yếu là định tuyến sai hoặc báo cáo che sai lệch.

Các tiêu chí phù hợp gồm:

- Bốn nhánh BR-01 đến BR-04 có mặt và không mâu thuẫn giữa văn bản, bảng quyết định và BPMN.
- Mốc 20.000.000 đồng thuộc giám đốc trong mọi đầu ra.
- Không có phân công ở nhánh lỗi dữ liệu hoặc trả bổ sung.
- Bộ nghiệm thu bao phủ dữ liệu không hợp lệ, thiếu chứng từ và ranh giới cấp duyệt.
- Chỉ số có đơn vị quan sát, mốc sự kiện, mẫu số và cách xử lý dữ liệu chưa hoàn tất.
- Mỗi phát hiện có vị trí, người xử lý, người xác nhận và phép kiểm lại.

**Các phát hiện trọng yếu:**

| Mã | Phát hiện | Phân loại và cách đóng |
|---|---|---|
| F01 | Bảng quyết định cho 20 triệu đến trưởng bộ phận, trái BR-04 | Lỗi nội dung chặn triển khai. Sửa điều kiện, kiểm lại cả dưới, bằng và trên ngưỡng |
| F02 | Thiếu ca thập phân và ca biên | Thiếu bằng chứng kiểm chứng, không tự khẳng định hệ thống đã xử lý sai. Bổ sung ca và lưu kết quả kiểm |
| F03 | Mẫu số báo cáo là tất cả phiếu gửi lên | Lỗi định nghĩa chỉ số. Đổi thành phiếu hợp lệ, đủ chứng từ đã phân công lần đầu theo hợp đồng đo |
| F04 | “Thời gian xử lý trung bình” không xác định mốc | Không thể dùng để đánh giá thời gian chờ. Ghi rõ hai sự kiện và quy tắc cho phiếu chưa xử lý |

BPMN đã đúng thứ tự theo mô tả, nhưng cần đối chiếu điều kiện gắn ở cổng chọn cấp; chỉ mô tả thứ tự chưa chứng minh mọi nhánh đúng.

**Các ca bổ sung tiêu biểu:**

| Đầu vào | Kết quả mong đợi |
|---|---|
| Số tiền `1.5`, đủ chứng từ | Lỗi dữ liệu; không phân công |
| Số tiền 19.999.999, đủ chứng từ | Trưởng bộ phận |
| Số tiền 20.000.000, đủ chứng từ | Giám đốc |
| Số tiền 20.000.001, đủ chứng từ | Giám đốc |
| Số tiền 20.000.000, thiếu chứng từ | Trả bổ sung; chưa chọn giám đốc |
| Số tiền rỗng hoặc âm, đủ chứng từ | Lỗi dữ liệu; không phân công |

Có thể bổ sung ca số tiền 1 đồng là giá trị nguyên dương nhỏ nhất, đi trưởng bộ phận khi đủ chứng từ. Ca này giúp kiểm tra rằng điều kiện hợp lệ không vô tình loại giá trị biên thấp.

**Kết quả đo:**

- P01 và P02 không hợp lệ. P03 hợp lệ về số tiền nhưng thiếu chứng từ. Cả ba không thuộc mẫu số phân công lần đầu đủ điều kiện.
- P04, P05, P06 và P07 thuộc mẫu số: 4 phiếu.
- Thời gian chờ lần lượt là 5, 12, 8 và 3 phút.
- Trung bình: `(5 + 12 + 8 + 3) / 4 = 7 phút`.
- P05 phải đến giám đốc nhưng bị phân công trưởng bộ phận. Có 1 phiếu sai trên 4 phiếu đủ điều kiện: `1 / 4 × 100% = 25%`.

Dùng 7 phiếu làm mẫu số sẽ làm loãng tỷ lệ và trái hợp đồng đo. Loại P05 khỏi thời gian chờ chỉ vì sai cấp cũng trái định nghĩa đã thống nhất.

**Kết luận mẫu:**

> Chưa đủ điều kiện dùng gói hiện tại để triển khai toàn bộ luồng và báo cáo. Cần sửa bảng quyết định tại ngưỡng, đồng bộ các đầu ra, bổ sung bộ nghiệm thu và hoàn chỉnh định nghĩa chỉ số. Chỉ đóng các phát hiện sau khi chủ nghiệp vụ xác nhận quy tắc, người nhận kiểm tra lại gói đã sửa và các ca liên quan có kết quả phù hợp. Kết quả chạy thử hiện có ghi nhận một phân công sai cấp; cần truy tìm và kiểm tra bản cấu hình hoặc logic đã tạo ra kết quả đó, không chỉ sửa tài liệu.

Kết luận này tách chất lượng đặc tả khỏi chất lượng bản chạy thử, đồng thời chỉ ra việc cần làm ở cả hai phía. Tập dữ liệu nhỏ giúp kiểm tra phép tính, không đủ để tuyên bố hiệu quả vận hành đã được cải thiện.

## 9. Những bẫy thường gặp

| Bẫy | Cách thay thế |
|---|---|
| Chấm số trang, số sơ đồ hoặc số yêu cầu | Kiểm xem đầu ra giúp ai hoàn thành việc gì và cần bằng chứng nào |
| Bắt mọi bản nháp đạt mức sẵn sàng triển khai | Ghi rõ giai đoạn, giả định và mục đích được phép dùng |
| Chỉ rà soát từng file riêng | Chạy một tình huống xuyên qua yêu cầu, mô hình, dữ liệu và nghiệm thu |
| Cho điểm tổng cao rồi bỏ qua lỗi ngưỡng | Kiểm điều kiện chặn riêng, không bù trừ |
| Dùng chữ ký thay cho kiểm tra nội dung | Lưu bằng chứng, ca kiểm và phạm vi xác nhận của từng vai trò |
| Kết luận thiếu ca kiểm thử nghĩa là hệ thống chắc chắn sai | Tách thiếu bằng chứng khỏi lỗi đã quan sát; bổ sung phép kiểm |
| Đóng lỗi ngay khi tác giả nói đã sửa | Đọc lại phiên bản mới và kiểm lại ca lỗi cùng các ca bị ảnh hưởng |
| Thấy chỉ số đẹp thì kết luận yêu cầu tốt | Kiểm tra mẫu số, cách đo, dữ liệu thiếu và điều kiện vận hành |

## 10. Checklist trước khi bàn giao

- [ ] Đã ghi rõ người nhận, công việc cần làm và mức hoàn thiện cần có.
- [ ] Đã chốt phạm vi, phiên bản và phần chưa được xác nhận.
- [ ] Tiêu chí trọng yếu có điều kiện đạt và bằng chứng kiểm tra.
- [ ] Đã kiểm tra tính đúng, tính đủ và tính nhất quán giữa các đầu ra liên quan.
- [ ] Có ca thường, ca biên, ca lỗi và ngoại lệ quan trọng.
- [ ] Điều kiện chặn được báo riêng, không bị điểm tổng che khuất.
- [ ] Người nhận đã thử dùng đầu ra cho một tình huống thực tế hoặc giả lập phù hợp.
- [ ] Các chỉ số có mốc sự kiện, đơn vị, mẫu số và quy tắc dữ liệu thiếu.
- [ ] Phát hiện có người xử lý, người xác nhận và điều kiện đóng.
- [ ] Kết luận nói rõ được dùng cho mục đích nào, còn giới hạn gì và cần kiểm lại gì.

**Điểm cần nhớ:** đầu ra BA không tốt chỉ vì hoàn chỉnh về hình thức. Nó tốt khi giúp đúng người thực hiện đúng việc, theo quy tắc đúng, với bằng chứng đủ mạnh và giới hạn được nói rõ.

