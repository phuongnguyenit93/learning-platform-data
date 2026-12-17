# Đối chiếu điều kiện tiên quyết của học phần Cơ sở dữ liệu (CSDL) giữa CT2024 và CT2025

> **Trọng tâm bài học:** Đối chiếu tiên quyết của đúng sinh viên theo chương trình áp dụng và hiệu lực bằng chứng ở từng lần đăng ký CSDL. **Nguyên tắc cốt lõi:** Kết luận đủ tiên quyết không cấp chỗ, không hợp thức hóa lần nộp trước hiệu lực và không thay thế việc kiểm tra lại lịch, sức chứa hoặc sự đồng ý khi chuyển lớp.

## Mục tiêu học tập

Một học phần có cùng mã và cùng tên không có nghĩa mọi sinh viên đều chịu cùng điều kiện đăng ký. Khi phân tích nghiệp vụ quản lý đào tạo, cần xác định đúng chương trình đang áp dụng cho sinh viên, phiên bản chính sách học vụ và hiệu lực của bằng chứng học tập tại thời điểm xét.

Bài thuộc chương **Thực hành xuyên suốt** của module **BUSINESS_DOMAIN_EDUCATION**, tập trung vào việc đối chiếu điều kiện tiên quyết trước khi đăng ký CSDL. Đây là một mắt xích trong vòng đời đào tạo: chương trình áp dụng cho khóa cung cấp quy tắc; hồ sơ học tập cung cấp bằng chứng; đăng ký học phần sử dụng kết quả kiểm tra. Không ôn lại kỹ thuật BA cơ bản và không mở rộng sang toàn bộ quy trình tuyển sinh, thi, học phí hay xét tốt nghiệp.

Sau bài học, người học cần làm được:

- Xác định bộ quy tắc áp dụng cho SV0241 và SV0242 mà không lấy chương trình mới nhất áp chung cho cả hai.
- Phân biệt đạt học phần gốc với được công nhận một kết quả tương đương.
- Tách trạng thái đã phê duyệt khỏi trạng thái đã có hiệu lực.
- Giải thích vì sao đủ tiên quyết chưa đồng nghĩa có chỗ hoặc được xác nhận vào lớp.
- Lưu được lý do và căn cứ cho từng quyết định, kể cả yêu cầu bị từ chối rồi nộp lại.

## 2. Hồ sơ tình huống: hoc-phan-csdl

### 2.1. Phạm vi áp dụng

Toàn bộ dữ kiện dưới đây là **giả lập tại Trường Minh Sơn**, theo phiên bản chính sách **HV-2026.1**, kỳ học **2026-1**, múi giờ **UTC+7**. Chúng dùng để giải bài, không phải quy định chung cho mọi cơ sở đào tạo.

CT2024 và CT2025 là hai chương trình áp dụng cho hai khóa trong tình huống. Không được suy ra rằng cứ sang năm mới, mọi sinh viên CT2024 tự động chuyển sang CT2025. Nếu ngoài thực tế có chuyển chương trình, phải có căn cứ áp dụng hợp lệ và thời điểm hiệu lực; đề bài này không cung cấp một sự chuyển đổi như vậy.

### 2.2. Dữ liệu cốt lõi

| Đối tượng | Dữ kiện của tình huống | Ý nghĩa khi xét tiên quyết |
|---|---|---|
| SV0241 | Theo CT2024 | Phải đạt HP101 |
| SV0242 | Theo CT2025 | Chấp nhận kết quả tương đương HP101 đã được công nhận, với hiệu lực phù hợp thời điểm xét |
| CSDL | Học phần cần đăng ký | Là đối tượng có điều kiện tiên quyết |
| CSDL-261-01 | Lớp học phần mở trong kỳ 2026-1 | Có 40 chỗ, ban đầu 39 chỗ đã xác nhận |
| Hai sinh viên | Không nợ học phí trong các ca đăng ký | Không bị chặn bởi dữ kiện công nợ đã cho |
| Ca A | Cả hai đủ điều kiện, không trùng lịch | SV0241 có bằng chứng đáp ứng HP101; SV0242 có công nhận tương đương phù hợp để xét trong ca này |
| Ca B | SV0242 nộp lúc 08:55; công nhận tương đương có hiệu lực lúc 09:00 | Chưa đủ căn cứ tại 08:55; được nộp lại lúc 09:01 và xét theo thời điểm nộp lại |

Đề không cho mã học phần nguồn của kết quả tương đương, số quyết định, điểm HP101 cụ thể hay toàn văn bảng quy đổi. Khi thiết kế màn hình hoặc dữ liệu minh họa, phải ghi những trường này là **chưa cung cấp**, không tự bịa thành dữ kiện của Trường Minh Sơn.

### 2.3. Các khái niệm không được gộp

| Khái niệm | Trong bài này | Tránh nhầm lẫn |
|---|---|---|
| Học phần | CSDL hoặc HP101 | Không phải một lần mở lớp cụ thể |
| Lớp học phần | CSDL-261-01 | Có lịch học và sức chứa riêng |
| Kỳ học | 2026-1 | Không phải phiên bản chương trình CT2024/CT2025 |
| Lần đăng ký | Một yêu cầu của sinh viên gửi tại một thời điểm | Lần nộp lại 09:01 không phải tiếp tục giữ ưu tiên 08:55 |
| Lần thi | Một lần dự thi được quản lý trong hồ sơ học tập | Không phải lần đăng ký học phần; không thể dùng số lần thi để suy ra đã đạt HP101 |

Một lần đăng ký bị từ chối không tự tạo kết quả học tập. Ngược lại, hồ sơ có một lần thi HP101 cũng chưa chứng minh đã đạt HP101. Bộ kiểm tra phải đọc trạng thái kết quả hợp lệ hoặc quyết định công nhận thích hợp, không chỉ tìm thấy mã học phần trong lịch sử.

## 3. Phân tích điểm khác nhau giữa CT2024 và CT2025

### 3.1. Đối chiếu theo căn cứ áp dụng, không chỉ theo tên học phần

| Nội dung cần đối chiếu | SV0241 theo CT2024 | SV0242 theo CT2025 |
|---|---|---|
| Chương trình dùng để xét | CT2024 đang áp dụng cho SV0241 | CT2025 đang áp dụng cho SV0242 |
| Đường đáp ứng tiên quyết trong đề | Đạt HP101 | Kết quả tương đương HP101 được chương trình chấp nhận và đã được công nhận hợp lệ |
| Bằng chứng cần đọc | Kết quả HP101 hợp lệ thể hiện đã đạt | Hồ sơ công nhận tương đương: trạng thái phê duyệt, phạm vi áp dụng, thời điểm hiệu lực |
| Câu hỏi về thời gian | Kết quả dùng để xét đã có hiệu lực tại thời điểm xét chưa? | Công nhận tương đương đã có hiệu lực tại thời điểm xét chưa? |
| Điều không được tự suy | Không lấy quy tắc CT2025 để bỏ qua HP101 | Không coi mọi học phần có tên gần giống HP101 là tương đương |
| Kết quả trong ca A | Đủ tiên quyết theo dữ kiện đã cho | Đủ tiên quyết theo dữ kiện đã cho |

Bảng chỉ mô tả hai đường đáp ứng đã được cung cấp. Nó **không khẳng định CT2024 cấm mọi hình thức công nhận tương đương** trong toàn bộ chính sách của trường, cũng không khẳng định CT2025 chỉ có duy nhất đường đáp ứng bằng tương đương. Muốn kết luận về các đường khác phải có quy tắc chính thức tương ứng; không được tự mở rộng từ ví dụ.

### 3.2. Công nhận tương đương không phải phép so sánh tên

Đối với SV0242, không thể kết luận “đã học môn gần giống nên đủ điều kiện”. Cần chứng minh ba lớp căn cứ:

1. **Chương trình cho phép:** quy tắc CT2025 đang áp dụng chấp nhận kết quả tương đương HP101.
2. **Hồ sơ cá nhân đáp ứng:** kết quả tương đương của đúng SV0242 đã được công nhận theo thẩm quyền của trường.
3. **Hiệu lực phù hợp:** quyết định công nhận đã có hiệu lực tại thời điểm xét lần đăng ký.

“Đã phê duyệt” và “đã có hiệu lực” là hai thông tin khác nhau. Trong ca B, mốc 09:00 là mốc hiệu lực được cho. Không dùng trạng thái phê duyệt để bỏ qua mốc này.

Đề cũng không yêu cầu đổi tên kết quả gốc thành HP101 hay tạo một điểm HP101 giả. Thiết kế nên giữ mối liên hệ từ bằng chứng nguồn đến đích được công nhận để có thể giải trình. Cách hiển thị điểm và tín chỉ được công nhận thuộc quy định cụ thể của trường, không tự quyết định trong bài này.

### 3.3. Không đồng nhất kiểm tra tiên quyết với quyết định cuối cùng

Có ít nhất bốn câu hỏi nghiệp vụ khác nhau:

- Chương trình và chính sách nào đang áp dụng cho sinh viên?
- Sinh viên có đủ tiên quyết tại thời điểm xét không?
- Lịch lớp có phù hợp và các chặn đăng ký khác có được giải tỏa không?
- Sinh viên được xác nhận chỗ, vào danh sách chờ hay bị từ chối theo trạng thái thực tế?

Một kết quả đúng có thể là: **“Đủ tiên quyết, nhưng vào danh sách chờ vì hết chỗ.”**

Một kết quả khác cũng đúng là: **“Chưa đủ tiên quyết tại 08:55, không giữ chỗ và không tự vào danh sách chờ.”**

Hai kết quả không được gom thành thông báo chung “Đăng ký thất bại”, vì cách xử lý tiếp theo khác nhau.

## 4. Bộ quy tắc cần sử dụng trong bài

Các mã dưới đây chỉ là nhãn tham chiếu trong tài liệu, không phải mã điều khoản chính thức của Trường Minh Sơn.

| Nhãn | Quy tắc của bài |
|---|---|
| PQ-01 | Chọn chương trình đang áp dụng cho đúng sinh viên và kỳ 2026-1; gắn quyết định với Trường Minh Sơn và HV-2026.1 |
| PQ-02 | Với SV0241 theo CT2024, phải có bằng chứng đạt HP101 phù hợp để đáp ứng đường tiên quyết đã cho |
| PQ-03 | Với SV0242 theo CT2025, chấp nhận công nhận tương đương HP101 đã được duyệt và có hiệu lực tại thời điểm xét |
| PQ-04 | Với ca B, dùng mốc nộp của từng lần đăng ký để đối chiếu hiệu lực; không lấy ngày xử lý muộn hơn để hợp thức hóa lần 08:55 |
| PQ-05 | Lần nộp 08:55 trong ca B không được giữ chỗ và không tự vào danh sách chờ |
| PQ-06 | Lần nộp lại 09:01 được xét như một lần đăng ký mới tại 09:01, không kế thừa ưu tiên 08:55 |
| PQ-07 | Đủ tiên quyết không tự bảo đảm chỗ học; còn phải kiểm tra lịch, chặn đăng ký và sức chứa theo tình huống |
| PQ-08 | Khi mời từ danh sách chờ hoặc chuyển lớp, kiểm tra lại điều kiện liên quan trước khi xác nhận; chuyển lớp cần sự đồng ý của sinh viên |

Với mốc hiệu lực 09:00 trong bài, thời điểm trước 09:00 chưa đủ căn cứ; từ 09:00 trở đi mới có thể sử dụng công nhận đó nếu các căn cứ khác vẫn hợp lệ. Dữ kiện 09:01 giúp tránh phải tự quyết định thứ tự xử lý hai sự kiện xảy ra đúng cùng một thời điểm.

Trong hệ thống thật, cơ sở đào tạo còn cần xác định rõ cách xử lý độ chính xác thời gian và thứ tự sự kiện tại ranh giới. Đây là điểm cần làm rõ khi triển khai, không phải lý do sửa mốc hiệu lực đã cho trong bài.

## 5. Luồng kiểm tra nghiệp vụ đề xuất

```mermaid
flowchart TD
    A["Nhận đúng lần đăng ký và thời điểm nộp"] --> B["Xác nhận sinh viên, chương trình và HV-2026.1"]
    B --> C["Chọn đường đáp ứng HP101 được chương trình chấp nhận"]
    C --> D["Đọc bằng chứng của đúng sinh viên và hiệu lực"]
    D --> E{"Đủ tiên quyết tại mốc xét của lần này?"}
    E -->|Chưa đủ| F["Từ chối, không giữ chỗ hoặc tự thêm hàng chờ"]
    F --> G["Lưu lý do, cho phép nộp lại theo dữ kiện"]
    G -->|Lần nộp mới| A
    E -->|Đủ| H["Kiểm tra lịch và các chặn đăng ký còn lại"]
    H --> I{"Lịch và điều kiện khác phù hợp?"}
    I -->|Không| J["Ghi đúng lý do, đề xuất lớp khác để xác minh và xin đồng ý"]
    I -->|Có| K["Xét sức chứa và thứ tự yêu cầu hợp lệ"]
    K --> L{"Được cấp chỗ theo quy tắc?"}
    L -->|Có| M["Xác nhận lớp và lưu căn cứ"]
    L -->|Chưa| N["Xếp chờ theo ca, kiểm tra lại khi mời"]
    N -->|Lời mời còn hiệu lực| H
```

Sơ đồ mô tả các quyết định có căn cứ, không ấn định thứ tự xử lý kỹ thuật hoặc bổ sung quyền ưu tiên mới. Nhánh lớp khác ở J chưa phải chuyển lớp: vẫn cần xác minh lại điều kiện của lớp đích, chỗ còn thực tế và sự đồng ý của sinh viên.

### 5.1. Đầu vào tối thiểu

Một lần kiểm tra cần liên kết được:

- Sinh viên và lần đăng ký cụ thể.
- Học phần CSDL, lớp đích, kỳ học 2026-1.
- Thời điểm nộp và múi giờ.
- Chương trình áp dụng cho sinh viên tại lần xét.
- Cơ sở đào tạo và phiên bản chính sách HV-2026.1.
- Bằng chứng đạt HP101 hoặc quyết định công nhận tương đương thích hợp.
- Hiệu lực và trạng thái hợp lệ của bằng chứng.
- Các kết quả kiểm tra độc lập về công nợ, lịch học và chỗ học khi ra quyết định đăng ký.

Không nên chỉ lưu một cờ “đủ điều kiện = có” trên hồ sơ sinh viên rồi dùng mãi. Kết quả cần gắn với ngữ cảnh lần xét để giải thích được vì sao cùng SV0242 có thể chưa đủ điều kiện lúc 08:55 nhưng đủ căn cứ tiên quyết lúc 09:01.

### 5.2. Trình tự suy luận

1. Xác định đúng sinh viên, học phần, lớp học phần và lần đăng ký.
2. Tìm chương trình áp dụng, không chọn CT2025 chỉ vì nó mới hơn CT2024.
3. Chọn quy tắc tiên quyết tương ứng.
4. Đọc bằng chứng học tập hoặc công nhận tương đương của đúng sinh viên.
5. Kiểm tra trạng thái và hiệu lực bằng chứng tại thời điểm xét của lần đó.
6. Kết luận riêng về tiên quyết, nêu căn cứ hoặc lý do chưa đáp ứng.
7. Nếu đủ tiên quyết, tiếp tục các kiểm tra đăng ký còn lại; quyết định chỗ học phải tôn trọng sức chứa và thứ tự hợp lệ.
8. Lưu kết quả theo lần đăng ký. Không ghi đè kết quả 08:55 thành “đã đủ” chỉ vì sau đó có mốc hiệu lực 09:00.

Việc xếp trình tự kiểm tra ở đây diễn tả cách giải thích nghiệp vụ. Khi triển khai, kiểm tra hợp lệ và cấp chỗ vẫn phải được phối hợp để không xác nhận vượt 40 chỗ khi có yêu cầu cạnh tranh.

## Sản phẩm mẫu: phiếu đối chiếu hai lần nộp của SV0242 trong ca B

| Trường thông tin | Lần nộp 08:55 của SV0242 | Lần nộp lại 09:01 của SV0242 |
|---|---|---|
| Cơ sở / chính sách | Trường Minh Sơn / HV-2026.1 | Trường Minh Sơn / HV-2026.1 |
| Chương trình | CT2025 | CT2025 |
| Kỳ học / học phần | 2026-1 / CSDL | 2026-1 / CSDL |
| Căn cứ tiên quyết | Công nhận tương đương HP101 | Cùng loại căn cứ, kiểm tra lại trạng thái hợp lệ |
| Hiệu lực công nhận | 09:00 UTC+7 | 09:00 UTC+7 |
| Thời điểm dùng để xét | 08:55 UTC+7 | 09:01 UTC+7 |
| Kết quả tiên quyết | Chưa đáp ứng tại thời điểm nộp | Đáp ứng về hiệu lực theo dữ kiện |
| Hệ quả về chỗ | Không giữ chỗ, không tự vào danh sách chờ | Xét chỗ và điều kiện còn lại theo trạng thái tại 09:01 |
| Quan hệ với lần trước | Lần đăng ký bị từ chối được giữ để tra cứu | Là lần mới; không khôi phục ưu tiên 08:55 |

Đề không cho mã định danh quyết định công nhận. Khi triển khai thật, dấu vết phải tham chiếu được bản ghi nguồn; bảng trên không thay thế hồ sơ phê duyệt.

### Phiếu đầu ra dùng để nghiệm thu

**Đầu vào của ca B:** SV0242 theo CT2025; Trường Minh Sơn, HV-2026.1, kỳ 2026-1, giờ UTC+7; đích đăng ký là CSDL tại CSDL-261-01. Công nhận tương đương HP101 có hiệu lực từ 09:00; lần đầu nộp 08:55 và được nộp lại 09:01. Mỗi ca bắt đầu ở 39 chỗ đã xác nhận nhưng ca B không cho diễn biến cạnh tranh, lịch hoặc số chỗ thực tế tại 09:01, nên không được suy từ dữ kiện ban đầu thành bảo đảm nhận chỗ.

Chuyên viên tiếp nhận đúng lần nộp, chọn CT2025, kiểm chứng công nhận và đối chiếu mốc hiệu lực; sau đó phát phiếu kiểm tra tiên quyết cho bước đăng ký tiếp theo. Tên **PQ-SV0242-B** dưới đây chỉ là nhãn sản phẩm học tập, không phải số quyết định công nhận được đề cung cấp.

| Thành phần PQ-SV0242-B | Kết quả đầu ra và giới hạn sử dụng |
|---|---|
| Phạm vi dùng | Chỉ ca B, SV0242, CT2025, HV-2026.1, kỳ 2026-1, CSDL/CSDL-261-01, UTC+7 |
| Nguồn được dùng | Công nhận tương đương HP101 của SV0242 có hiệu lực 09:00; mã quyết định và mã học phần nguồn chưa cung cấp, không tự điền mã giả vào nguồn |
| Kết quả lần 08:55 | Chưa đủ tiên quyết vì 08:55 trước 09:00; từ chối, không giữ chỗ, không tự vào danh sách chờ |
| Cách xử lý tại 09:00 | Hiệu lực công nhận bắt đầu; không sửa lần từ chối cũ thành hợp lệ và không phục hồi ưu tiên cũ |
| Kết quả lần 09:01 | Xét lần mới; công nhận đã qua mốc hiệu lực và đáp ứng phần tiên quyết nếu vẫn hợp lệ; không kế thừa thứ tự 08:55 |
| Bàn giao tại 09:01 | Chuyển sang kiểm tra lịch, các chặn khác, sức chứa và thứ tự hiện tại; kết quả xác nhận chỗ chưa thể kết luận chỉ từ dữ liệu tiên quyết |
| Dấu vết cần giữ | Hai lần nộp riêng, chương trình và chính sách đã dùng, nguồn công nhận và mốc hiệu lực, kết quả/lý do từng lần; thời điểm xử lý thực tế nếu có phải giữ riêng, không tự đặt giờ chưa được cho |
| Thông báo đầu ra | Dùng thông báo mẫu của Bài 3: nêu hiệu lực 09:00, lần 08:55 không giữ chỗ và hướng nộp lại 09:01; không hứa có chỗ hoặc báo chưa từng học HP101 |

Ba quyết định thiết kế có chủ đích:

1. **Chọn chương trình theo sinh viên trước khi đọc bằng chứng.** CT2025 là căn cứ của SV0242, không phải lựa chọn vì tên phiên bản mới hơn. Kết quả công nhận có ý nghĩa trong đúng đường đáp ứng được chương trình đó chấp nhận.
2. **Lưu lần nộp và mốc xét tách khỏi thời điểm xử lý.** Việc chạy kiểm tra sau 09:00 không làm quyền của yêu cầu 08:55 thay đổi. Giữ hai lần đăng ký giúp tái dựng lý do từ chối cũ và tránh giành lại thứ tự cho yêu cầu chưa hợp lệ.
3. **Tách phiếu tiên quyết khỏi kết luận cấp chỗ.** Đầu ra 09:01 chỉ hoàn tất phần đối chiếu này; hệ thống vẫn phải kiểm tra lịch và cạnh tranh chỗ. Không xuất một cờ “đủ mọi điều kiện” từ bảng chỉ có dữ liệu về HP101.

**Nhánh ngoại lệ cần nghiệm thu:** Nếu một bộ kiểm thử không xác định được hiệu lực công nhận như K10, giữ vấn đề thiếu căn cứ và yêu cầu đối soát; không tự dùng giờ phê duyệt làm giờ hiệu lực hoặc cấp chỗ khi chưa có kết luận hợp lệ. Đây là ca thiếu dữ liệu độc lập, không sửa ca B vốn đã cho 09:00. Trong ca C độc lập, tiên quyết vẫn hợp lệ nhưng lịch thứ Ba giao nhau 09:00–10:00, nên kết quả không xác nhận lớp 01 phải mang lý do lịch, không xóa công nhận HP101 để biểu diễn lỗi khác. Với ca A, lời mời trước 10:30 cũng cần tái kiểm tra, không được dùng lại phiếu cũ như cam kết vô thời hạn.

## Bài thực hành

**Hãy tự trả lời trước khi đọc phần tự đối chiếu.** Mỗi ca dưới đây độc lập và bắt đầu lại với CSDL-261-01 có **39/40 chỗ đã xác nhận**. Không cộng dồn lượt xác nhận, rút học hoặc kết quả từ ca này sang ca khác.

### Bài 1. Lập bảng căn cứ tiên quyết

Dùng dữ liệu mục 2 để lập bảng cho SV0241 và SV0242, gồm:

- Chương trình áp dụng.
- Đường đáp ứng tiên quyết được đề cung cấp.
- Bằng chứng cần kiểm tra.
- Kiểm tra hiệu lực.
- Kết luận trong ca A.
- Những thông tin chưa đủ để kết luận ở các tình huống khác.

Giải thích vì sao không được dùng một điều kiện chung “đã có HP101” để thay cho cả hai đường đáp ứng mà không lưu nguồn bằng chứng.

### Bài 2. Ca A: đủ tiên quyết nhưng tranh chỗ cuối

Hai sinh viên đều đủ điều kiện, không trùng lịch và không nợ học phí. Thứ tự yêu cầu hợp lệ là **501 của SV0241**, sau đó **502 của SV0242**.

- 501 nhận chỗ thứ 40.
- 502 vào danh sách chờ.
- SV0241 rút lúc **10:00**.
- Người đứng đầu danh sách chờ được mời; lời mời giữ chỗ **30 phút**.
- SV0242 có thể nhận lời mời **trước 10:30** nếu vẫn đủ điều kiện.

Yêu cầu:

1. Kết luận riêng về tiên quyết và về chỗ học của mỗi người sau 501, 502.
2. Nêu những gì phải kiểm tra lại khi SV0242 được mời.
3. Giải thích vì sao quyền xét công nhận tương đương theo CT2025 không làm SV0242 mất quyền xếp chờ chỉ vì không dùng kết quả HP101 trực tiếp.
4. Giải thích vì sao được mời chưa đồng nghĩa đã xác nhận và chưa thể tính SV0242 thành người học của lớp.

### Bài 3. Ca B: bằng chứng chưa có hiệu lực khi nộp

SV0242 nộp lúc **08:55**. Công nhận tương đương HP101 có hiệu lực lúc **09:00**. Lần 08:55 không giữ chỗ và không tự vào danh sách chờ. SV0242 được nộp lại lúc **09:01**.

Yêu cầu:

1. Kết luận cho lần 08:55 và chỉ ra mốc so sánh.
2. Nêu hành động tại 09:00: có tự chuyển lần cũ thành hợp lệ, tự giữ chỗ hoặc tự thêm danh sách chờ không?
3. Kết luận về tiên quyết ở lần 09:01 và nêu điều chưa thể bảo đảm chỉ bằng kết luận đó.
4. Nếu yêu cầu 08:55 chỉ được hệ thống xử lý sau 09:00, có được bỏ qua thời điểm nộp không?
5. Viết thông báo ngắn giúp sinh viên biết vì sao bị từ chối và cách tiếp tục.

### Bài 4. Ca C: tiên quyết hợp lệ nhưng lịch mới bị trùng

Ở một ca độc lập, khi mời SV0242, lịch thực hành của CSDL-261-01 là **thứ Ba 08:00–10:00**, trùng một môn khác đã có lịch **09:00–11:00**. Không xác nhận vào lớp 01.

Lớp 02 học **thứ Tư**, còn **2 chỗ**. Chỉ chuyển sau khi kiểm tra lại và có sự đồng ý của sinh viên.

Yêu cầu:

1. Phân loại lý do không được xác nhận: do tiên quyết hay do lịch?
2. Nêu các điều kiện cần kiểm tra đối với lớp 02.
3. Giải thích vì sao không được tự chuyển sang lớp 02 dù còn chỗ.
4. Chỉ ra phần kết quả kiểm tra có thể dùng làm bằng chứng tham chiếu và phần phải kiểm tra lại theo lớp đích.
5. Thiết kế phiếu quyết định chuyển sang lớp 02: tách kết quả tiên quyết, lịch, chỗ và sự đồng ý; viết ít nhất hai tiêu chí Given–When–Then cho nhánh chưa đồng ý và nhánh đã xác minh đầy đủ. Không tự đặt giờ học chi tiết của lớp 02 hoặc hạn lời mời chưa có trong ca C.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

### 7.1. Bài 1: hai đường đáp ứng, cùng yêu cầu có căn cứ

- **SV0241:** dùng CT2024, cần bằng chứng đạt HP101. Trong ca A, đề xác nhận người này đủ điều kiện; không cần tự đặt điểm HP101 để minh họa.
- **SV0242:** dùng CT2025, kết quả tương đương HP101 được chấp nhận khi có công nhận hợp lệ và có hiệu lực. Trong ca A, đề xác nhận đủ điều kiện; ở ca B phải tách hai thời điểm.
- Không dùng chương trình của người này cho người kia và không nâng CT2024 thành CT2025 chỉ để cho đăng ký.
- Không kết luận về các đường thay thế khác hoặc tình trạng chưa đạt của một sinh viên ngoài dữ kiện được cung cấp.
- Có thể chuẩn hóa kết quả thành “đủ tiên quyết”, nhưng phải giữ loại bằng chứng, chương trình áp dụng và thời điểm xét. Chuẩn hóa kết quả không có nghĩa xóa khác biệt giữa hai nguồn căn cứ.

### 7.2. Bài 2: không biến khác biệt chương trình thành ưu tiên chỗ học

| Mốc | SV0241 | SV0242 | Chỗ học |
|---|---|---|---|
| Ban đầu | Đủ tiên quyết | Đủ tiên quyết | 39 xác nhận, 1 chỗ còn lại |
| Sau yêu cầu 501 | Được xác nhận | Chưa đến lượt yêu cầu 502 | 40 xác nhận |
| Sau yêu cầu 502 | Vẫn được xác nhận | Vào danh sách chờ, không phải vì thiếu HP101 | Vẫn 40 xác nhận |
| 10:00, 501 rút | Không còn giữ chỗ xác nhận đó | Nếu đứng đầu thì được mời | 39 xác nhận; 1 chỗ đang dành cho lời mời còn hiệu lực |
| SV0242 nhận trước 10:30 và kiểm tra lại đạt | Đã rút | Được xác nhận | Trở lại 40 xác nhận |

Trong dữ liệu ca A chỉ có SV0242 được đưa vào danh sách chờ sau 502, nên người này là người đầu hàng chờ được nêu. Không tự chèn thêm một sinh viên ưu tiên ngoài đề.

Trước khi xác nhận người được mời, cần kiểm tra lại công nhận tương đương theo CT2025 còn hợp lệ, lịch học còn phù hợp, không xuất hiện chặn đăng ký mới, lời mời chưa hết hạn và chỗ dành cho lời mời vẫn hợp lệ. Không cấp đồng thời chỗ đang giữ cho một yêu cầu khác.

Lời mời chưa được chấp nhận không phải một chỗ đã xác nhận. Mốc cho phép nhận trong đề là **trước 10:30**; không nới thành 10:31 hoặc tự suy rằng đúng 10:30 vẫn hợp lệ. Đề không yêu cầu giải tiếp việc mời người kế tiếp sau khi hết hạn.

SV0242 và SV0241 đáp ứng bằng hai loại căn cứ khác nhau, nhưng dữ kiện không đặt ưu tiên chỗ học theo loại căn cứ. Thứ tự hợp lệ 501 rồi 502 mới quyết định người nhận chỗ cuối trong ca này.

### 7.3. Bài 3: hiệu lực về sau không sửa quá khứ

| Thời điểm | Kết luận cần có |
|---|---|
| 08:55 | Chưa đủ căn cứ tiên quyết vì 08:55 trước hiệu lực 09:00; từ chối, không giữ chỗ, không tự thêm danh sách chờ |
| 09:00 | Công nhận bắt đầu có hiệu lực; không tự hồi sinh lần đăng ký đã bị từ chối |
| 09:01 | Được nộp một lần mới; công nhận đã có hiệu lực nên đáp ứng phần kiểm tra này, nếu hồ sơ vẫn hợp lệ |
| Khi xét lần 09:01 | Kiểm tra tiếp lịch, công nợ, chỗ học và thứ tự tại lần nộp mới; không dùng ưu tiên 08:55 |

Nếu xử lý kỹ thuật diễn ra sau 09:00, lần nộp 08:55 vẫn được đối chiếu với 08:55 theo quy tắc của ca B. Không lấy thời gian xử lý để thay đổi quyền của yêu cầu cũ. Cần giữ cả thời điểm nộp và thời điểm xử lý để giải thích được sự chậm trễ mà không làm sai quyết định.

Không thể chỉ từ hiệu lực 09:00 mà hứa “09:01 chắc chắn vào lớp”. Ca B không cung cấp diễn biến cạnh tranh hoặc trạng thái lịch tại 09:01; sức chứa và các điều kiện còn lại phải được kiểm tra tại lần mới.

Ví dụ thông báo cho lần 08:55:

> Yêu cầu đăng ký CSDL lúc 08:55 chưa đáp ứng điều kiện tiên quyết theo CT2025 vì công nhận tương đương HP101 có hiệu lực từ 09:00 (UTC+7). Yêu cầu này không giữ chỗ và không tự vào danh sách chờ. Bạn có thể nộp lại lúc 09:01; lần mới sẽ được xét theo thời điểm nộp và tình trạng lớp khi đó.

Thông báo nêu đúng chương trình và căn cứ thời gian, không báo sai thành “chưa từng học HP101” hoặc “bạn đã có một chỗ được giữ đến 09:01”.

### 7.4. Bài 4: lỗi lịch không làm mất công nhận tiên quyết

Khoảng thứ Ba 08:00–10:00 và 09:00–11:00 giao nhau từ **09:00 đến 10:00**. Lớp 01 không được xác nhận vì trùng lịch, dù SV0242 vẫn có căn cứ tiên quyết hợp lệ trong ca này.

Lớp 02 học thứ Tư, còn 2 chỗ, là phương án có thể xem xét chứ chưa phải kết quả chuyển lớp. Cần:

- Xác định đúng lớp 02 của học phần và kỳ đang xét.
- Kiểm tra chương trình, công nhận tương đương và các chặn đăng ký còn hợp lệ.
- Đối chiếu toàn bộ lịch lớp 02 với lịch hiện tại của sinh viên; “khác ngày lớp 01” chưa chứng minh không trùng môn khác.
- Xác nhận sức chứa thực tế và khả năng cấp chỗ tại thời điểm chuyển.
- Có sự đồng ý của SV0242 trước khi hoàn tất chuyển.

Căn cứ công nhận tương đương có thể được tham chiếu lại nhưng vẫn phải xác minh tính hợp lệ lúc quyết định. Kết quả “không trùng lịch” của một lớp khác hoặc một thời điểm cũ không thay thế kiểm tra lịch lớp đích.

Không tự đặt hạn lời mời cho ca C hoặc mang diễn biến rút lúc 10:00 của ca A sang ca này. Đây là các ca độc lập.

Với phần thiết kế của Bài 4, phiếu phải giữ nguyên tiên quyết theo CT2025 là kết quả có căn cứ; lớp 01 không được xác nhận vì lịch trùng. Phần lớp 02 ghi học thứ Tư, hai chỗ theo dữ kiện, nhưng lịch đầy đủ, chỗ tại lúc quyết định và đồng ý của SV0242 còn là điều phải xác minh chứ không phải đã đạt. Tiêu chí thứ nhất: **Given** có phương án lớp 02 và tiên quyết hợp lệ nhưng chưa có đồng ý, **When** xử lý chuyển, **Then** chưa xác nhận và không đổi lớp tự động. Tiêu chí thứ hai: **Given** đã xác minh toàn bộ điều kiện đăng ký, lịch lớp 02, chỗ được cấp hợp lệ và có đồng ý, **When** hoàn tất quyết định chuyển, **Then** ghi nhận đúng lớp đích, lần đăng ký và căn cứ; không chuyển quyết định thành một lần thi hay tạo điểm HP101.

</details>

## 8. Các ca kiểm chứng quan trọng

| Mã kiểm chứng | Đầu vào hoặc điều kiện | Kết quả mong đợi |
|---|---|---|
| K01 | SV0241, CT2024, bằng chứng đạt HP101 hợp lệ như ca A | Đủ tiên quyết; chuyển sang kiểm tra đăng ký còn lại |
| K02 | SV0242, CT2025, công nhận tương đương hợp lệ và đã hiệu lực như ca A | Đủ tiên quyết, không bắt học lại HP101 chỉ vì dùng kết quả tương đương |
| K03 | SV0242 nộp 08:55, hiệu lực 09:00 | Chưa đủ tiên quyết; không giữ chỗ, không tự vào hàng chờ |
| K04 | Lần 08:55 được xử lý sau 09:00 | Không đổi mốc xét thành thời gian xử lý |
| K05 | SV0242 nộp lại 09:01 | Xét lần mới tại 09:01; không kế thừa thứ tự 08:55 |
| K06 | Cả hai đủ tiên quyết, thứ tự 501 rồi 502, chỉ 1 chỗ | 501 được xác nhận, 502 chờ; không vượt 40 chỗ |
| K07 | SV0242 được mời nhưng lịch thứ Ba bị trùng như ca C | Không xác nhận lớp 01; không ghi sai lý do là thiếu tiên quyết |
| K08 | Lớp 02 còn 2 chỗ nhưng chưa có đồng ý chuyển | Chưa hoàn tất chuyển lớp |
| K09 | Bộ kiểm tra chọn CT2025 cho SV0241 chỉ vì mới hơn | Phát hiện chọn sai chương trình; không tiếp tục bằng căn cứ sai |
| K10 | Chỉ biết đã duyệt công nhận, không xác định được hiệu lực | Chưa đủ căn cứ để khẳng định đáp ứng tại một mốc cụ thể; cần làm rõ hồ sơ, không tự cấp chỗ |

K09 và K10 là phép kiểm tra thiếu hoặc sai căn cứ để thiết kế quy trình, không phải dữ kiện bổ sung rằng ca A hoặc ca B đang thiếu hồ sơ.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Áp cùng một tiên quyết hoặc tự chọn CT2025 cho mọi sinh viên | Dùng chương trình mới nhất thay chương trình của đúng khóa; SV0241 có thể được xét bằng căn cứ không áp dụng | Xác nhận chương trình của từng người; dùng CT2024 cho SV0241 và CT2025 cho SV0242 trong bài, giữ HV-2026.1 và kỳ 2026-1 |
| Thấy mã HP101 trong lịch sử là kết luận đã đạt | Nhầm đăng ký hoặc lần thi với kết quả học tập hợp lệ; thiếu bằng chứng nhưng vẫn cho qua | Đọc trạng thái kết quả đạt hoặc hồ sơ công nhận đúng người; giữ nguồn căn cứ, không tạo điểm giả |
| Coi đã duyệt công nhận là có hiệu lực ngay | Bỏ qua mốc 09:00 làm yêu cầu 08:55 đủ điều kiện sai | So thời điểm nộp với hiệu lực được cho; giữ trạng thái phê duyệt và mốc hiệu lực thành hai dữ kiện riêng |
| Cho yêu cầu 08:55 chờ đến 09:00 rồi tự phục hồi | Yêu cầu bị từ chối được giữ chỗ hoặc ưu tiên trái ca B, ảnh hưởng người nộp hợp lệ sau đó | Giữ kết quả từ chối và thông báo nộp lại 09:01; lần mới phải xét thứ tự, điều kiện và chỗ tại lúc mới |
| Gộp đủ tiên quyết với đã đăng ký thành công | Bỏ kiểm tra lịch và sức chứa, có thể xác nhận vượt 40 hoặc vào lớp bị trùng | Lưu kết luận tiên quyết riêng; chỉ xác nhận sau kiểm tra độc lập và cấp chỗ đúng quy tắc, ca A vẫn có người phải chờ |
| Tự chuyển sang lớp 02 vì thấy còn hai chỗ | Chỗ trống không đại diện cho lịch phù hợp hoặc sự đồng ý; học viên bị đổi lựa chọn ngoài ý muốn | Xác minh lại lớp đích, lịch, điều kiện và khả năng cấp chỗ hiện tại; cần đồng ý trước hoàn tất chuyển |
| Ghép ca A, B, C thành một diễn biến | Lấy chỗ trả 10:00 của ca A hoặc giờ hiệu lực ca B áp sang ca khác, làm sai dữ kiện | Khởi tạo từng ca độc lập từ 39/40 chỗ; giữ đầu vào và kết quả mỗi nhánh riêng, không cộng dồn |

## Câu hỏi tự kiểm tra

1. Vì sao hai sinh viên đăng ký cùng CSDL không nhất thiết có cùng đường đáp ứng tiên quyết?
2. “Đã có một lần thi HP101” thiếu điều gì so với bằng chứng đạt tiên quyết?
3. Việc ca B được xử lý muộn sau 09:00 có thay đổi mốc dùng để đánh giá lần 08:55 không?
4. Công nhận tương đương đã được dùng hợp lệ có khiến sinh viên được ưu tiên chỗ hơn hoặc kém người đạt HP101 trực tiếp không?
5. Vì sao một cờ “đủ tiên quyết” lưu trên hồ sơ sinh viên không đủ thay phiếu gắn với lần đăng ký?
6. Khi một ca không xác định được giờ hiệu lực công nhận, tại sao không thể điền giờ phê duyệt hoặc giờ đọc dữ liệu để tiếp tục?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chương trình áp dụng và chính sách mới quyết định đường đáp ứng. Bài cho SV0241 theo CT2024 đạt HP101, SV0242 theo CT2025 có đường công nhận tương đương; cùng mã CSDL không xóa phạm vi của từng chương trình và cũng không chứng minh mọi đường khác đều bị cấm.
2. Lần thi chỉ là một sự kiện trong hồ sơ; cần kết quả hợp lệ thể hiện đã đạt và có hiệu lực trong phạm vi dùng để xét. Chỉ thấy mã hoặc số lần thi không xác nhận được trạng thái đạt.
3. Không. Ca B dùng thời điểm nộp của từng lần; thời gian xử lý là dữ kiện cần lưu để giải thích chậm trễ, không thay 08:55 bằng một mốc thuận lợi hơn.
4. Không theo dữ kiện của bài. Hai căn cứ có thể cùng dẫn tới đủ tiên quyết, còn ca A cấp chỗ theo thứ tự hợp lệ 501 rồi 502, không theo loại chứng cứ.
5. Cờ đó không giải thích chương trình, chính sách, nguồn và thời điểm đã được dùng; nó có thể bị áp lại cho một lớp, thời điểm hoặc quyết định khác. Phiếu theo lần giúp giữ đúng kết quả lịch sử và yêu cầu kiểm tra lại khi cần.
6. Các mốc trả lời những câu hỏi khác nhau; tự thay sẽ tạo quyền đăng ký chưa có căn cứ. Phải đối soát nguồn hoặc xử lý thiếu dữ liệu theo quy trình, không tự xác nhận tiên quyết hay chiếm chỗ trước khi làm rõ.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Phiếu chỉ rõ Trường Minh Sơn, HV-2026.1, kỳ 2026-1 và múi giờ UTC+7.
- [ ] Chương trình được chọn theo đúng sinh viên, không tự đổi CT2024 sang CT2025.
- [ ] Nêu rõ đường đáp ứng đạt HP101 hoặc công nhận tương đương đã được chương trình chấp nhận.
- [ ] Bằng chứng thuộc đúng người, có trạng thái hợp lệ và hiệu lực đối chiếu được tại mốc xét.
- [ ] Trạng thái phê duyệt, mốc hiệu lực, thời điểm nộp và thời điểm xử lý không bị gộp hoặc thay nhau.
- [ ] Ca B từ chối 08:55, không giữ chỗ, không tự thêm chờ và không phục hồi ưu tiên lúc 09:00.
- [ ] Lần 09:01 có kết quả riêng, không bị hứa chắc có chỗ chỉ vì đã đủ tiên quyết.
- [ ] Ca A giữ thứ tự hợp lệ 501 rồi 502, không cấp vượt 40 chỗ.
- [ ] Lời mời của ca A chỉ được nhận trước 10:30 khi vẫn đủ điều kiện; lời mời không bị tính thành chỗ đã xác nhận.
- [ ] Ca C giữ lý do trùng lịch riêng với tiên quyết; lớp 02 chỉ được xác nhận sau tái kiểm tra và đồng ý.
- [ ] Các ca A, B, C không dùng chéo diễn biến hoặc cộng dồn số chỗ; không tự thêm điểm, mã nguồn hay quyết định chưa được cung cấp.
- [ ] Đáp án và sản phẩm đầu ra lưu đủ giới hạn kết luận, căn cứ và bước cần xử lý tiếp theo, không che thiếu dữ liệu bằng cờ đạt chung.

## 10. Kết luận

Điều kiện tiên quyết phải được đánh giá như một quyết định có căn cứ: **đúng sinh viên, đúng chương trình áp dụng, đúng chính sách của cơ sở, đúng bằng chứng và đúng thời điểm**.

Trong tình huống Trường Minh Sơn, SV0241 theo CT2024 đáp ứng bằng kết quả đạt HP101; SV0242 theo CT2025 có thể đáp ứng bằng công nhận tương đương hợp lệ. Sự khác nhau này cần được giữ trong dấu vết giải trình, nhưng không tự tạo ưu tiên chỗ học. Lần nộp 08:55 và lần nộp lại 09:01 phải giữ quyết định riêng; sau khi đủ tiên quyết, lịch học và sức chứa vẫn là những kiểm tra độc lập trước khi xác nhận vào lớp.

## Tài liệu tham khảo

Các dữ kiện CT2024, CT2025, HV-2026.1 và các mốc của Trường Minh Sơn là giả lập theo bộ hoc-phan-csdl. Khi áp dụng thực tế, phải kiểm tra phạm vi, hiệu lực, văn bản sửa đổi hoặc chuyển tiếp và quy chế của cơ sở cho đúng khóa; không lấy các nguồn tham khảo để tự bổ sung điều kiện mà đề chưa cho.

1. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Ban hành Quy chế đào tạo trình độ đại học.** Tra khung quy chế đào tạo và đối chiếu quy định cụ thể của cơ sở về đăng ký, kết quả học tập và công nhận; không mặc định văn bản đặt mốc 09:00 hoặc thứ tự 501/502 của bài. [Hồ sơ văn bản trên Cổng Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
2. **European Commission, ECTS Users’ Guide 2015.** Tra hướng dẫn minh bạch chương trình, kết quả học tập và công nhận để phân biệt nguồn kết quả với yêu cầu của chương trình tiếp nhận; dùng làm tham khảo nguyên tắc, không quy đổi tín chỉ Việt Nam sang ECTS hoặc thay chính sách Minh Sơn. [European Education Area](https://education.ec.europa.eu/document/ects-users-guide-2015).
3. **W3C, PROV-DM: The PROV Data Model.** Tra cách liên kết dữ liệu nguồn, hoạt động tạo kết quả và bên chịu trách nhiệm để phân tích dấu vết của hai lần nộp và căn cứ công nhận; đây là mô hình nguồn gốc dữ liệu, không phải quy định học vụ hay quyền cấp chỗ. [Khuyến nghị W3C](https://www.w3.org/TR/prov-dm/).
