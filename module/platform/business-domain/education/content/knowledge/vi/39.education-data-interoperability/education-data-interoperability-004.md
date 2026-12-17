# Phạm vi tham khảo Edu-API cho dữ liệu quản trị đại học

> **Trọng tâm bài học:** Xác định phạm vi liên thông đại học bằng quyết định có hiệu lực, đúng cấp học phần, lớp, kỳ và chương trình áp dụng cho từng người học. **Nguyên tắc cốt lõi:** Dữ liệu trao đổi thành công không chuyển thẩm quyền học vụ sang bên nhận; chỉ dùng dữ liệu đủ căn cứ và đúng phiên bản để tạo quyền theo phạm vi đã thỏa thuận.

## Mục tiêu học tập

- Phân biệt phạm vi dữ liệu, thỏa thuận triển khai và quyền ra quyết định học vụ khi tham khảo Edu-API.
- Lập phạm vi luồng lớp–người tham gia với định danh, mốc hiệu lực và trách nhiệm nguồn rõ ràng.
- Đối chiếu đúng học phần, lớp học phần, lần đăng ký và lần thi mà không gộp mất lịch sử.
- Kiểm chứng tranh suất cuối, nhận từ hàng chờ và rút học theo chương trình của đúng khóa.
- Thiết kế tiêu chí nghiệm thu cho dữ liệu một phần, thay đổi đến muộn và phạm vi mở rộng chưa được chứng minh.

## 1. Câu hỏi nghiệp vụ mà bài học giải quyết

Một cơ sở đào tạo có thể đã quản lý người học, học phần, lớp học phần và kết quả học tập trong hệ thống quản lý đào tạo, nhưng hệ thống học trực tuyến vẫn mở nhầm lớp hoặc giữ quyền học sau khi sinh viên rút đăng ký. Khó khăn nằm ở cách các hệ thống hiểu và sử dụng cùng một dữ kiện.

Trong phạm vi **BUSINESS_DOMAIN_EDUCATION**, Edu-API được xem xét như một điểm tham chiếu cho hợp đồng trao đổi dữ liệu quản trị đại học. Mục tiêu của bài là xác định:

- Dữ liệu nào cần chia sẻ để một hệ thống khác thực hiện đúng công việc của nó.
- Khái niệm nào có thể ánh xạ, khái niệm nào cần giữ chi tiết nghiệp vụ riêng.
- Quyết định nào vẫn thuộc thẩm quyền của cơ sở đào tạo, dù dữ liệu đã trao đổi thành công.

Bài không nhắc lại kỹ thuật BA cơ bản của module BUSINESS_ANALYSIS. Trọng tâm là tránh sai nghĩa học vụ khi liên thông, từ tuyển sinh và nhập học đến chương trình, đăng ký học, thi, điểm, học phí và xét tốt nghiệp.

## 2. Điểm tham chiếu và giới hạn diễn giải

Bài tham chiếu **Edu-API v1.0 Final** của 1EdTech. Các tên đối tượng cần nhận diện:

| Tên | Nghĩa tham chiếu ngắn |
|---|---|
| Person | Cá nhân |
| Organization | Đơn vị |
| AcademicSession | Khoảng thời gian học vụ |
| CourseTemplate / CourseOffering | Mô tả học phần / lần tổ chức |
| CollectionTemplate / CollectionOffering | Cấu trúc tập hợp / lần triển khai |
| ComponentTemplate / ComponentOffering | Thành phần / lần tổ chức thành phần |
| Affiliation | Quan hệ người–đơn vị |
| Enrollment | Quan hệ người–đợt tổ chức, có vai trò |

Đây là tóm lược để đọc bài, không phải schema hay bảng ánh xạ bắt buộc. Nguồn: [1EdTech, Edu-API Specification v1.0](https://standards.1edtech.org/edu-api/specifications/standards/v1p0).

Các bảng phạm vi, tình huống và yêu cầu bên dưới là **đề xuất phân tích của bài học** cho một cơ sở giả định. Chúng không phải quy định do 1EdTech ban hành, không khẳng định mọi nhà cung cấp đều hỗ trợ và không thay thế việc kiểm tra đặc tả của đúng phiên bản.

Một ví dụ triển khai thực tế là PeopleSoft Campus Solutions: tài liệu Oracle mô tả việc cấp dữ liệu người, lớp, chương trình, kỳ học, đơn vị và đăng ký lớp cho các ứng dụng nhận dữ liệu. Điều này minh họa một phạm vi có thể triển khai, không chứng minh mọi sản phẩm mang tên Edu-API có cùng chức năng. Nguồn: [Oracle, Understanding Edu-API](https://docs.oracle.com/cd/G11181_01/cs92pbr35/eng/cs/lscc/UnderstandingEduApi.html).

**Kết luận phân tích:** trước khi ghi “tích hợp Edu-API” vào phạm vi dự án, phải gọi tên được bên nhận, mục đích sử dụng, dữ liệu cần thiết và hành vi mong đợi. Một tên tiêu chuẩn không đủ xác định phạm vi nghiệm thu.

## 3. Ba lớp phạm vi cần tách riêng

### 3.1. Lớp dữ liệu chia sẻ

Ví dụ: hệ thống học trực tuyến cần biết lớp nào đang mở, ai là giảng viên, ai đã được xác nhận tham gia và từ khi nào được truy cập.

Có thể khởi đầu bằng một luồng hẹp: **hệ thống quản lý đào tạo cung cấp danh sách lớp và người tham gia đã có hiệu lực cho hệ thống học trực tuyến**. Không cần đưa toàn bộ hồ sơ sinh viên vào luồng này.

### 3.2. Lớp ánh xạ và thỏa thuận triển khai

Cùng một tên “lớp” có thể chỉ lớp sinh hoạt, lớp học phần, nhóm thực hành hoặc không gian học trực tuyến. Hai bên phải thống nhất nghĩa trước khi thống nhất tên trường dữ liệu.

Thỏa thuận cần ghi rõ:

- Một lớp ở hệ thống nguồn tương ứng với bao nhiêu không gian ở hệ thống nhận.
- Cách phân biệt sinh viên tham gia học với giảng viên được phân công.
- Bản ghi đang chờ có tạo quyền truy cập hay không.
- Cách xử lý lớp gộp, lớp tách, đổi giảng viên và chuyển lớp.
- Khi thiếu dữ liệu, bên nhận chờ bổ sung hay chuyển sang xử lý thủ công.

### 3.3. Lớp quyết định học vụ

Hệ thống có thẩm quyền vẫn phải quyết định sinh viên có đủ tiên quyết, được nhận suất cuối, được học lại hay được công nhận tín chỉ không.

Ví dụ, đồng bộ được một quan hệ người–lớp không chứng minh quyết định nhận sinh viên vào lớp đã đúng. Nếu quyết định nguồn sai, liên thông có thể phát tán sai sót nhanh hơn.

Vì vậy, cần tách hai câu hỏi:

1. Quyết định học vụ được ai ban hành, theo chính sách nào?
2. Sau quyết định đó, các hệ thống phải cập nhật dữ liệu và quyền sử dụng thế nào?

## 4. Bản đồ phạm vi theo vòng đời đào tạo

Bảng sau là phạm vi đề xuất cho dự án giả định, không phải danh sách cam kết của tiêu chuẩn:

| Mảng nghiệp vụ | Nhu cầu chia sẻ có thể đưa vào dự án | Điều không được suy ra chỉ từ dữ liệu đã nhận |
|---|---|---|
| Tuyển sinh | Sau khi được phép, tạo liên kết giữa hồ sơ trúng tuyển và hồ sơ người học | Có hồ sơ cá nhân không có nghĩa đã trúng tuyển hoặc hoàn tất nhập học |
| Nhập học | Cấp dữ liệu người học và đơn vị quản lý cho các dịch vụ được phép | Có tài khoản không đồng nghĩa đủ hồ sơ, đã đóng phí hay đang theo học |
| Chương trình đào tạo | Công bố danh mục, cấu trúc và tham chiếu phiên bản áp dụng | Danh mục mới nhất không tự thay chương trình của khóa cũ |
| Mở lớp | Cấp danh sách lớp, học phần liên quan, kỳ học và phân công | Có lớp trong dữ liệu không có nghĩa lớp còn nhận đăng ký |
| Đăng ký học phần | Cấp danh sách tham gia sau quyết định có hiệu lực | Một lần bấm đăng ký không đồng nghĩa đã được cấp suất |
| Xếp lịch | Chia sẻ lịch đã được phê duyệt theo hợp đồng riêng của hai bên | Ngày bắt đầu và kết thúc kỳ không đủ kiểm tra trùng từng buổi học |
| Tổ chức thi | Chia sẻ đối tượng dự thi và đơn vị tổ chức khi đã thống nhất mô hình | Có tên trong lớp không tự chứng minh đủ điều kiện dự thi |
| Quản lý điểm | Chốt rõ dữ liệu điểm, trạng thái duyệt và dịch vụ dùng để trao đổi | Có kết nối dữ liệu lớp không đồng nghĩa đã có luồng điểm chính thức |
| Học phí | Liên kết đăng ký có hiệu lực với căn cứ tính phí do trường xác định | Rút học không tự đồng nghĩa được hoàn toàn bộ phí |
| Xét tốt nghiệp | Cung cấp bằng chứng cho hệ thống xét điều kiện | Đã hoàn thành lớp không đồng nghĩa đã được công nhận tốt nghiệp |

Riêng phần điểm, không gộp mặc định vào gói liên thông danh sách lớp. 1EdTech liệt kê **Edu-API Gradebook Service** thành tài liệu dịch vụ riêng; dự án phải chốt phiên bản và khả năng hỗ trợ riêng. Nguồn: [bộ tài liệu Edu-API](https://standards.1edtech.org/edu-api/specifications/standards/v1p0).

Để khảo sát một nhà cung cấp, nên yêu cầu bảng đối chiếu nghiệp vụ–chức năng thực tế thay vì chỉ câu trả lời “có hỗ trợ Edu-API”. Tài liệu Oracle, chẳng hạn, tách các nhóm endpoint cấp thông tin lớp, chương trình, kỳ học và đăng ký; đó là bằng chứng phạm vi của triển khai được mô tả, không phải bằng chứng về các luồng đặc thù của trường mình. Nguồn: [Oracle, Edu-API Certified Endpoints](https://docs.oracle.com/cd/G11181_01/cs92pbr35/eng/cs/lscc/EduApiCertifiedEndpoints.html).

## 5. Giữ đúng cấp độ của dữ liệu giáo dục

### 5.1. Học phần, lớp học phần và kỳ học

Trong mô hình nội bộ của dự án giả định:

- **Học phần:** CS201, “Cơ sở dữ liệu”, là đơn vị kiến thức trong danh mục.
- **Lớp học phần:** CS201-2026-HK1-01 là lần mở cụ thể để tổ chức dạy học.
- **Kỳ học:** 2026-HK1 là khoảng học vụ chứa lớp đó.
- **Lớp sinh hoạt:** CNTT-K24-A là nhóm quản lý sinh viên theo khóa, không thay cho lớp học phần.

Nếu chỉ dùng CS201 làm khóa nhận diện lớp, hai lớp mở song song có thể bị nhập làm một. Nếu dùng mã lớp sinh hoạt làm lớp học trực tuyến, sinh viên học khác tiến độ có thể bị cấp quyền sai.

Khi khảo sát ánh xạ, cần hỏi: “Đối tượng ở nguồn có giữ nguyên danh tính khi sang kỳ khác không?” Nếu câu trả lời là không, đừng dùng mã học phần để đại diện cho đối tượng đó.

### 5.2. Lần đăng ký và lần thi

Một sinh viên có thể đăng ký CS201 trong hai kỳ khác nhau. Mỗi lần có kết quả và lịch sử xử lý riêng.

Một lần đăng ký lại có thể có nhiều lần thi, nếu chính sách của trường cho phép. Không dùng quan hệ người–lớp để thay cho toàn bộ hồ sơ thi. Cần giữ được liên kết:

```mermaid
flowchart LR
    A["Người học"] --> B["Lần đăng ký học phần cụ thể"]
    B --> C["Lớp học phần"]
    C --> D["Học phần trong danh mục"]
    C --> E["Kỳ học có hiệu lực"]
    B --> F["Quyết định học vụ"]
    F --> G["Chương trình theo khóa và chính sách áp dụng"]
    B --> H["Lần thi thuộc đúng lần đăng ký"]
    H --> I["Kết quả và trạng thái duyệt"]
    I --> J["Quyết định phúc khảo hoặc điều chỉnh liên quan"]
    J --> I
```

Sơ đồ trên là mô hình nghiệp vụ nội bộ minh họa, không phải sơ đồ lớp của Edu-API.

Với học lại, tạo lần đăng ký mới theo quy tắc nhận diện của trường. Với thi lại trong cùng lần đăng ký, tạo lần thi mới. Với phúc khảo, ghi quyết định điều chỉnh kết quả liên quan, không tự tạo thêm một lần học.

### 5.3. Cá nhân và vai trò

Một người vừa học chương trình sau đại học vừa làm trợ giảng cần được nhận diện nhất quán. Tuy nhiên, quyền trợ giảng của lớp A không thể dùng để mở bảng điểm của lớp B.

Đối với dự án, nên quản lý quyền theo quan hệ và phạm vi thực tế: người nào, thuộc đơn vị nào, tham gia lớp nào, trong thời gian nào. Đừng suy tất cả quyền từ nhãn “giảng viên” hoặc “sinh viên” gắn chung cho tài khoản.

## 6. Sản phẩm mẫu: Trường Minh Họa liên thông với LMS

### 6.1. Dữ kiện và chính sách giả định

Tất cả tên, mã và quy định trong tình huống này đều là **dữ liệu học tập**, không đại diện cho quy định chung của đại học Việt Nam.

Cơ sở đào tạo: **Trường Minh Họa**, mã nội bộ MH.

| Thành phần | Dữ kiện |
|---|---|
| Chương trình khóa 2024 | CNTT-K24-v1: đăng ký CS201 cần đạt CS101 |
| Chương trình khóa 2025 | CNTT-K25-v1: đăng ký CS201 cần đạt cả CS101 và MA101 |
| Chính sách đăng ký | MH-DK-2026.1, áp dụng kỳ 2026-HK1 |
| Chính sách kết quả học tập | MH-KQ-2026.1 |
| Ngưỡng đạt dùng trong ví dụ | 5,0/10, theo MH-KQ-2026.1 |
| Lớp cần đăng ký | CS201-2026-HK1-01, sức chứa 30, đã xác nhận 29 |
| Lịch lớp | Thứ Hai 07:00–09:00, tuần 1–10 của kỳ |
| Quy tắc trùng lịch | Chặn khi giao khoảng thời gian của ít nhất một buổi trong cùng tuần |
| Quy tắc tranh suất | Quyết định có hiệu lực theo thứ tự xác nhận tại hệ thống quản lý đào tạo |
| Quy tắc danh sách chờ | Chỉ nhận người đã qua tiên quyết và kiểm tra lịch; khi có suất phải kiểm tra lại |
| Quyền trên LMS | Chỉ mở sau xác nhận tham gia có hiệu lực; rút học thì đóng quyền tham gia, không tự xóa bài đã nộp |

Đây là phiên bản chính sách được chọn cho tình huống, không áp dụng tự động cho khóa, kỳ hoặc cơ sở khác.

### 6.2. Bốn yêu cầu cần xử lý

Giả định không có chặn học vụ nào khác:

| Sinh viên | Chương trình áp dụng | Bằng chứng | Yêu cầu |
|---|---|---|---|
| Hà | CNTT-K24-v1 | Đã đạt CS101; không trùng lịch | Đăng ký CS201 |
| Bình | CNTT-K24-v1 | Đã đạt CS101; không trùng lịch | Đăng ký CS201 gần đồng thời với Hà |
| Nam | CNTT-K25-v1 | Đã đạt CS101, chưa đạt MA101; không trùng lịch | Đăng ký CS201 |
| An | CNTT-K24-v1 | Đã đạt CS101; đã học lớp khác thứ Hai 08:00–10:00 tuần 1–10 | Đăng ký CS201 |

Hệ thống có thẩm quyền xác nhận Hà trước Bình. Kết quả theo MH-DK-2026.1:

- **Hà:** được xác nhận, số người được nhận thành 30.
- **Bình:** vào danh sách chờ vị trí 1, chưa được nhận vào lớp.
- **Nam:** không đủ tiên quyết của CNTT-K25-v1.
- **An:** bị chặn do trùng lịch; không đưa vào hàng chờ vì chưa qua điều kiện lịch.

Danh sách lớp gửi sang LMS phải thể hiện kết quả đã có hiệu lực. Không thể lấy bốn yêu cầu đăng ký làm bốn người đang học.

Nếu chỉ dùng chương trình mới nhất, Hà và Bình có thể bị từ chối sai vì thiếu MA101. Nếu chỉ dùng quy tắc khóa 2024, Nam có thể được nhận sai. Do đó, khi xử lý đăng ký phải truy được **chương trình áp dụng cho người học**, không chỉ chương trình gắn với danh mục hiện tại.

### 6.3. Khi Hà rút và Bình được mời vào lớp

Giả định Hà rút trong thời hạn cho phép. MH-DK-2026.1 yêu cầu kiểm tra lại Bình trước khi nhận.

Luồng nghiệp vụ mong đợi:

1. Hệ thống quản lý đào tạo ghi nhận Hà rút và giải phóng suất theo cùng một quyết định nhất quán.
2. Kiểm tra lại điều kiện của Bình tại thời điểm xét nhận.
3. Nếu vẫn hợp lệ, xác nhận Bình và kết thúc trạng thái chờ tương ứng.
4. LMS đóng quyền tham gia của Hà và mở quyền cho Bình sau khi nhận cập nhật có hiệu lực.
5. Nếu cập nhật đến LMS chậm, hiển thị trạng thái đang đồng bộ để bộ phận hỗ trợ biết nguyên nhân.

Không để LMS tự nhận Bình chỉ vì thấy sĩ số còn 29. Số liệu đó có thể là bản chụp cũ; quyền phân suất vẫn thuộc hệ thống đã được trường chỉ định.

Cũng không được xóa toàn bộ nội dung Hà đã nộp chỉ vì Hà rút học. Xử lý quyền tham gia và xử lý hồ sơ học tập là hai yêu cầu riêng.

### 6.4. Hồ sơ phạm vi và bộ đầu ra được nghiệm thu

Nhóm dự án lập **MH-LMS-P1-v1** cho đúng tình huống ở mục 6.1–6.3. Đây là hồ sơ phân tích nội bộ minh họa, không phải payload chuẩn Edu-API; R1 và R2 dưới đây là tên hai mốc đối soát của bài. Định danh kỹ thuật và cách biểu diễn trạng thái phải được ánh xạ, kiểm chứng riêng theo đặc tả và khả năng của bên cung cấp.

| Thành phần của MH-LMS-P1-v1 | Nội dung đã xác định |
|---|---|
| Mục đích và phạm vi | Cấp lớp CS201-2026-HK1-01, phân công và người tham gia có hiệu lực từ hệ thống quản lý đào tạo sang LMS trong kỳ 2026-HK1 |
| Căn cứ tại nguồn | MH-DK-2026.1; chương trình của từng người; bằng chứng tiên quyết, lịch và quyết định nhận/rút được lưu tại nguồn có thẩm quyền |
| Phạm vi dữ liệu nhận | Định danh chia sẻ ổn định, lớp và kỳ, vai trò, quan hệ tham gia có hiệu lực, căn cứ phiên bản/mốc đối soát cần dùng; không gửi mặc định toàn bộ hồ sơ cá nhân hay công nợ |
| Ngoài phạm vi ban đầu | LMS tự xét tiên quyết, phân suất, duyệt điểm, thu phí, công nhận tín chỉ hoặc tốt nghiệp; dịch vụ và căn cứ cho các luồng này phải khảo sát riêng |
| Quy tắc quyết định tại nguồn | Yêu cầu, danh sách chờ và đã xác nhận là ba tình trạng khác nhau; người từ hàng chờ phải qua kiểm tra lại |
| Quy tắc tại LMS | Chỉ mở quyền học sau quyết định tham gia có hiệu lực; rút một lớp không đóng tài khoản toàn trường và không tự xóa bài đã nộp |
| Bằng chứng đối soát | Danh tính người/lớp/kỳ ở hai phía, phiên bản nguồn được chấp nhận, bản đối soát đủ phạm vi, kết quả áp dụng và phần đang chờ đồng bộ |
| Điểm kết thúc nghiệm thu | Bên nguồn xác nhận đúng quyết định, bên nhận áp dụng đúng quyền, người phụ trách đối soát kết luận phần chênh lệch; biên nhận truyền dữ liệu không thay ba việc này |

**Kết quả đầu-cuối của nhánh bình thường:** ở R1, Hà đã được xác nhận; Bình chờ vị trí 1; Nam và An không được nhận theo các lý do đã cho. Ở R2, giả định không phát sinh chặn mới với Bình và nguồn đã duyệt rút Hà, kiểm tra lại rồi xác nhận Bình.

| Người trong ca | Nguồn tại R1 / quyền LMS sau đồng bộ R1 | Nguồn tại R2 / quyền LMS sau đồng bộ R2 |
|---|---|---|
| Hà | Đã nhận / mở quyền học lớp | Đã rút / đóng quyền tham gia lớp, giữ hồ sơ và bài đã nộp theo quy trình |
| Bình | Chờ vị trí 1 / chưa mở quyền học lớp | Được nhận sau kiểm tra lại / mở quyền học lớp, kết thúc trạng thái chờ |
| Nam | Không đủ tiên quyết K25 / không mở quyền | Không có quyết định nhận mới / không mở quyền |
| An | Bị chặn trùng lịch / không mở quyền | Không có quyết định nhận mới / không mở quyền |
| Sĩ số được nhận của lớp | 29 người ban đầu + Hà = 30 | Sau rút còn 29, sau nhận Bình thành 30; không bao giờ có hai quyết định nhận cùng suất cuối |

Bộ phận triển khai đi từ hợp đồng phạm vi đến bảng ánh xạ, truyền dữ liệu được nguồn xác nhận, quan sát quyền tại LMS rồi đối soát theo cùng mốc. Chỉ kết luận nhánh R2 hoàn tất sau khi LMS thực sự phản ánh R2; trong thời gian trễ, hồ sơ ghi “nguồn đã quyết định, LMS đang chờ đồng bộ”, không báo đã áp dụng quyền chỉ vì gửi thành công.

**Ba lựa chọn thiết kế có chủ đích:**

1. **Khóa theo lớp mở và lần đăng ký thay vì chỉ CS201.** Cách này phân biệt lớp song song và học lại, đồng thời tránh cấp quyền cho người chỉ có kết quả ở kỳ cũ.
2. **Giữ căn cứ quyết định tại nguồn, chia sẻ phần cần dùng.** Nguồn chịu trách nhiệm chương trình K24/K25 và tranh suất; LMS không phải tái dựng quyết định từ mọi thông tin nhạy cảm, nhưng vẫn phải truy được quyết định nào dẫn tới quyền hiện tại.
3. **Tách nguồn xác nhận, truyền dữ liệu và áp dụng quyền.** Ba bằng chứng riêng giúp biết lỗi nằm ở quyết định học vụ, ánh xạ hay tiếp nhận; giữ R1/R2 giải thích được chênh lệch mà không xóa lịch sử.

**Nhánh ngoại lệ:** nếu Bình có lịch trùng mới khi xét nhận, nguồn không được xác nhận theo MH-DK-2026.1 dù vừa có suất; LMS tiếp tục không mở quyền, còn cách xử lý người kế tiếp phải theo chính sách được trường xác nhận, không tự suy thêm. Nếu R1 đến sau khi LMS đã áp dụng R2, không mở lại quyền Hà hoặc đổi Bình về chờ chỉ vì tin đến sau; xác định độ mới và đối soát tại nguồn theo thỏa thuận. Nếu bản chụp chưa đủ trang, giữ trạng thái nhận chưa hoàn tất, không biến người vắng thành quyết định rút học.

## 7. Các biến thể độc lập để kiểm chứng ranh giới

Các ca dưới đây **độc lập với ca tranh suất ở mục 6**, không cộng dồn thay đổi vào sĩ số của ca đó.

### 7.1. Học lại và thi lại

Theo chính sách giả định MH-KQ-2026.1:

- Lần đăng ký CS201 của Hà ở 2025-HK2 có kết quả chính thức 4,0.
- Hà đăng ký học lại trong 2026-HK1, sinh ra lần đăng ký mới.
- Một đợt thi bổ sung thuộc lần đăng ký cũ, nếu được phê duyệt, phải mang mã lần thi riêng.

Hợp đồng trao đổi phải cho phép đối chiếu đúng lần đăng ký. Chỉ ghép “mã sinh viên + CS201” sẽ làm mất lịch sử hoặc ghi điểm của lần cũ vào lần mới.

Việc kết quả lần học nào được dùng tính trung bình là một quyết định theo chính sách của trường. Bên nhận không tự chọn điểm cao nhất vì thấy nhiều kết quả.

### 7.2. Phúc khảo

Giả định lần thi EX-01 có điểm đã công bố 4,8. Quyết định phúc khảo PK-17 sau đó duyệt điểm 5,2, theo MH-KQ-2026.1.

Dữ liệu cần phân biệt điểm trước điều chỉnh, điểm đang chờ duyệt và kết quả có hiệu lực. Bên nhận được phép dùng kết quả chính thức phải biết bản nào thay thế bản nào.

Không suy rằng cập nhật điểm thành công là đã tự động xét lại mọi quyết định cũ. Trường cần quy định rõ có xét lại điều kiện đăng ký, học bổng hay tốt nghiệp đã chốt không, ai thực hiện và cách thông báo. Lịch sử 4,8 vẫn cần để giải thích quyết định phúc khảo.

### 7.3. Công nhận tín chỉ

Giả định Lan thuộc CNTT-K24-v1, có quyết định MH-CN-08 công nhận học phần đã học ở một cơ sở khác thay cho CS101. Quyết định có hiệu lực trước thời điểm xét đăng ký CS201, được phép dùng làm bằng chứng đạt tiên quyết theo MH-DK-2026.1.

Theo dữ kiện này, Lan đáp ứng tiên quyết của CS201 dù không có một lần học CS101 tại MH.

Không tạo lớp CS101 giả hoặc một lần đăng ký giả để “làm đủ dữ liệu”. Cần giữ căn cứ công nhận, học phần đích, chương trình áp dụng và phạm vi được công nhận. Nếu bằng chứng này nằm ngoài luồng dữ liệu lớp đã chốt, bổ sung một hợp đồng dữ liệu riêng hoặc cơ chế tham chiếu được kiểm soát.

### 7.4. Lịch học và lịch thi

Giả định lịch lớp chỉ ghi khoảng tuần 1–10, trong khi một buổi học được chuyển sang thứ Bảy tuần 5.

Bên kiểm tra trùng lịch cần thông tin buổi có hiệu lực, không chỉ nhãn kỳ hoặc ngày bắt đầu lớp. Tương tự, đủ điều kiện học một lớp không thay cho đủ điều kiện dự thi trong một đợt thi cụ thể.

Đối với luồng liên thông, cần xác định nơi cung cấp lịch chuẩn, thời điểm thay lịch có hiệu lực và bên chịu trách nhiệm thông báo. Nếu chưa có hợp đồng lịch chi tiết, không ghi tiêu chí “kiểm tra trùng lịch hoàn toàn” chỉ dựa trên luồng danh sách lớp.

## 8. Quyền sở hữu dữ liệu và chiều trao đổi

Bảng sau là phân công đề xuất cho Trường Minh Họa:

| Dữ liệu/quyết định | Nơi có thẩm quyền | Bên nhận và giới hạn |
|---|---|---|
| Hồ sơ người học sau nhập học | Bộ phận quản lý hồ sơ | LMS nhận phần cần dùng, không sửa thông tin gốc tùy ý |
| Chương trình theo khóa | Đơn vị quản lý chương trình | Hệ thống đăng ký dùng đúng phiên bản áp dụng |
| Mở lớp và phân công | Hệ thống quản lý đào tạo | LMS tạo không gian học và quyền dạy tương ứng |
| Đăng ký, rút, chuyển lớp, nhận từ hàng chờ | Hệ thống quản lý đào tạo | LMS phản ánh quyết định đã có hiệu lực |
| Lần thi và kết quả chính thức | Hệ thống khảo thí theo phân quyền của trường | Cổng sinh viên hiển thị bản được phép công bố |
| Bài tập và điểm quá trình chưa duyệt | LMS theo phân công | Không tự biến thành kết quả chính thức của học phần |
| Nghĩa vụ tài chính | Hệ thống tài chính | Hệ thống đăng ký chỉ dùng trạng thái chặn đã được phép chia sẻ |
| Công nhận tín chỉ | Đơn vị có quyền phê duyệt | Các hệ thống tra cứu phạm vi hiệu lực |
| Quyết định tốt nghiệp | Đơn vị có thẩm quyền xét và duyệt | Cổng thông tin công bố sau phê duyệt |

Đây là quyền sở hữu về **nghĩa nghiệp vụ**, không nhất thiết là một phần mềm cho mỗi hàng.

Cần phân biệt luồng đọc dữ liệu với lệnh nghiệp vụ. Một giao diện đọc danh sách người tham gia không tự tạo ra giao diện “đăng ký vào lớp”, “rút học” hay “duyệt điểm”. Khi người dùng thao tác ở cổng khác, lệnh vẫn phải đến đúng nơi có thẩm quyền và nhận kết quả xác nhận.

Khi kết quả xử lý lệnh chưa rõ do mất kết nối, không đánh dấu thành công chỉ vì đã gửi đi. Phải tra cứu hoặc đối soát trạng thái của chính yêu cầu đó trước khi cho phép một thao tác có thể lặp lại quyết định.

## 9. Hồ sơ ánh xạ tối thiểu cho một luồng liên thông

Mỗi dòng ánh xạ nên trả lời được các câu hỏi sau, trước khi bàn đến chi tiết kỹ thuật:

| Nội dung | Câu hỏi phải chốt tại trường |
|---|---|
| Định danh | Đây là mã học phần, mã lớp, mã lần đăng ký hay mã lần thi? Phạm vi duy nhất ở đâu? |
| Quan hệ | Bản ghi này nối người với đơn vị, chương trình hay lớp cụ thể? |
| Phiên bản chương trình | Căn cứ nào xác định chương trình đang áp dụng cho sinh viên? |
| Chính sách | Quyết định được xét theo MH-DK-2026.1 hay một phiên bản khác? |
| Trạng thái | Đang yêu cầu, đang chờ, đã xác nhận hay đã rút? Bên nhận được làm gì? |
| Thời gian | Khi nào quyết định có hiệu lực, khi nào bản ghi được cập nhật, khi nào bên nhận biết? |
| Hiệu chỉnh | Bản mới sửa bản nào? Có được thay đổi kết quả đã chốt không? |
| Thiếu dữ liệu | Thiếu căn cứ tiên quyết thì từ chối, chờ xác minh hay chuyển cán bộ xử lý? |
| Phạm vi chia sẻ | Bên nhận thực sự cần trường nào để hoàn thành nhiệm vụ? |
| Lưu vết | Khiếu nại về đăng ký hoặc quyền truy cập sẽ truy được những căn cứ nào? |

Không ép một chi tiết địa phương vào trường có nghĩa khác chỉ để tránh bổ sung hợp đồng. Ví dụ, không đưa mã chương trình theo khóa vào mã kỳ học; không dùng trạng thái chờ làm trạng thái đã tham gia; không dùng số thứ tự thi làm mã lớp.

Nếu cần phần mở rộng, ghi rõ đây là dữ liệu riêng của trường, mục đích, bên hiểu được nó và hành vi khi không nhận được. Cách biểu diễn phải được kiểm tra với đặc tả đã chọn. Bài học không cung cấp một payload tự chế rồi gọi đó là dữ liệu chuẩn.

Đối với định danh chia sẻ, cần thỏa thuận tính ổn định, phạm vi duy nhất và bảng đối chiếu với mã nội bộ. Không dùng email làm khóa ghép duy nhất: đổi email không được tạo một sinh viên mới.

## 10. Đồng bộ đúng không chỉ là nhận đủ bản ghi

### 10.1. Bản chụp và thay đổi

Nếu LMS nhận một danh sách thiếu Bình do trang cuối của dữ liệu chưa tải xong, không được kết luận Bình đã rút học.

Hai bên cần chốt cách nhận biết:

- Một bản chụp đã hoàn tất hay chỉ mới nhận được một phần.
- Một người vắng khỏi danh sách do không còn thuộc phạm vi hay do lỗi lọc.
- Một thay đổi là rút học, chuyển lớp, sửa nhầm hay xử lý dữ liệu lỗi.
- Bản cập nhật nào mới hơn khi thông tin đến không đúng thứ tự.

Đây là yêu cầu vận hành của dự án. Không giả định chỉ cần chọn tiêu chuẩn là các vấn đề đó tự biến mất.

### 10.2. Giữ trạng thái khi thông tin đến muộn

Giả định LMS đã nhận quyết định Hà rút học, rồi sau đó nhận lại một bản chụp cũ có tên Hà. Kết quả mong đợi là không mở lại quyền từ dữ liệu cũ.

Bài toán cần được mô tả bằng trạng thái có hiệu lực và khả năng đối soát. Cách triển khai có thể khác nhau, nhưng bộ phận đào tạo phải kiểm chứng được rằng kết quả cuối vẫn đúng.

### 10.3. Tối thiểu hóa dữ liệu

Để mở quyền học CS201, LMS thường chỉ cần bộ dữ liệu đã được trường phê duyệt phục vụ định danh, lớp và quyền tham gia. Không mặc định gửi toàn bộ hồ sơ tuyển sinh, giấy tờ cá nhân hoặc chi tiết công nợ.

Nếu đăng ký bị chặn do tài chính, bên nhận có thể chỉ cần biết trạng thái chặn và nơi hướng dẫn xử lý, không cần biết từng khoản thu. Phạm vi thực tế phải được người phụ trách dữ liệu và nghiệp vụ xác nhận.

## 11. Tiêu chí nghiệm thu theo kết quả học vụ

Có thể dùng các tiêu chí sau cho phạm vi giả định của Trường Minh Họa:

| Ca kiểm chứng | Kết quả phải quan sát được |
|---|---|
| Hai lớp cùng CS201, cùng kỳ | Không gộp người tham gia của hai lớp ngoài thỏa thuận gộp lớp được duyệt |
| Cùng học phần, khác khóa | Xét theo CNTT-K24-v1 và CNTT-K25-v1 tương ứng |
| Hai người tranh suất cuối | Chỉ một quyết định nhận có hiệu lực; người còn lại theo đúng quy tắc hàng chờ |
| Sinh viên đang chờ | Không có quyền học như người đã được nhận |
| Lịch giao nhau một phần | An bị chặn theo MH-DK-2026.1, không chỉ kiểm tra thời điểm bắt đầu bằng nhau |
| Nhận người từ hàng chờ | Kiểm tra lại điều kiện, lưu căn cứ quyết định, cập nhật LMS sau xác nhận |
| Học lại | Phân biệt lần đăng ký cũ và mới, không ghi đè lịch sử |
| Phúc khảo | Kết quả có hiệu lực đổi đúng, lịch sử và quyết định điều chỉnh còn truy được |
| Công nhận tín chỉ | Lan không cần lần đăng ký giả để chứng minh tiên quyết |
| Dữ liệu đến muộn hoặc lặp | Không mở lại quyền đã rút, không tạo trùng lần tham gia |
| Dữ liệu đồng bộ một phần | Không xóa hoặc đóng quyền hàng loạt chỉ vì chưa nhận đủ danh sách |
| Đối soát | Giải thích được chênh lệch người đang học giữa nguồn và LMS theo cùng mốc hiệu lực |

Ngoài kiểm tra cú pháp dữ liệu, cần kiểm chứng bằng một tình huống có người học, chương trình áp dụng, chính sách, quyết định và hậu quả cụ thể. Một bản ghi hợp lệ về cấu trúc vẫn có thể phản ánh sai nghiệp vụ.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghi “tích hợp Edu-API” như toàn bộ phạm vi đã chốt | Cùng tên chuẩn nhưng các bên có thể chưa thống nhất dữ liệu, dịch vụ và hành vi; nghiệm thu không có đích rõ | Lập bảng bên nguồn/bên nhận, mục đích, phiên bản, đối tượng, trạng thái và kết quả cần quan sát cho từng luồng |
| Dùng mã học phần làm mã mọi lớp hoặc ghép điểm bằng người + học phần | Gộp lớp song song, kỳ khác và lần học lại; điểm có thể ghi vào sai lần đăng ký | Tách học phần, lớp, kỳ, lần đăng ký, lần thi; kiểm tra phạm vi duy nhất và bảng đối chiếu định danh |
| Gửi mọi yêu cầu đăng ký như người đang học | Danh sách chờ hoặc người bị chặn được cấp quyền dù chưa có quyết định nhận | Chỉ cấp quyền từ quyết định có hiệu lực; tách dữ liệu theo dõi yêu cầu khỏi tập tham gia được LMS dùng |
| Cho LMS tự phân suất vì bản sao đang hiển thị còn chỗ | Bản sao trễ có thể tạo nhận vượt sức chứa hoặc bỏ qua tiên quyết/lịch mới | Gửi lệnh đến đúng nguồn có thẩm quyền, chờ xác nhận và kiểm tra lại điều kiện trước nhận từ hàng chờ |
| Lấy chương trình mới nhất cho mọi sinh viên | K24 bị từ chối sai hoặc K25 được nhận sai khi điều kiện tiên quyết khác nhau | Gắn quyết định nguồn với chương trình áp dụng và chính sách đúng khóa; thiếu căn cứ thì xử lý xác minh trước kết luận |
| Đóng quyền hàng loạt từ bản chụp một phần hoặc áp lại bản cũ | Mất quyền hợp lệ, hoặc mở lại quyền đã rút; thứ tự nhận không chứng minh thứ tự hiệu lực | Kiểm tra bản chụp đủ phạm vi và quy tắc phiên bản; đối soát khi không xác định được độ mới, không suy rút từ thiếu trang |
| Tự mở rộng sang điểm, công nợ, tốt nghiệp hoặc gửi toàn bộ hồ sơ | Luồng lớp bị dùng như căn cứ quyết định khác; dữ liệu nhạy cảm lan quá mục đích | Khảo sát hợp đồng và thẩm quyền riêng từng luồng, chỉ chia sẻ trường cần thiết; ngoài phạm vi phải được phê duyệt trước bổ sung |

## Bài thực hành

Mỗi bài là một ca độc lập. Dữ liệu và chính sách bổ sung của bài này không làm đổi sĩ số hoặc quyết định ở bài khác.

### Bài 1. Khoanh đúng phạm vi đề xuất của nhà cung cấp

Dùng chính sách và dữ kiện ở mục 6. Một nhà cung cấp đề xuất:

1. Dùng mã CS201 làm mã duy nhất của tất cả lớp CS201.
2. Đưa mọi người có yêu cầu đăng ký vào LMS ngay để “không chậm học”.
3. Chỉ gửi chương trình mới nhất, không giữ liên kết chương trình của từng khóa.
4. Bổ sung đồng thời “học phí, điểm chính thức và tốt nghiệp” vào phạm vi vì các dữ liệu đều thuộc sinh viên.
5. Khi không thấy một người trong một lần lấy danh sách, lập tức đóng tài khoản toàn trường.

Hãy xác định:

- Mỗi đề xuất có thể gây sai quyết định hoặc sai quyền nào?
- Phạm vi nhỏ nhất có thể triển khai để LMS nhận đúng lớp và người tham gia là gì?
- Dữ kiện nào còn thiếu để cam kết hỗ trợ học phí, điểm và tốt nghiệp?
- Vì sao chưa được kết luận hệ thống đã đăng ký thành công chỉ từ việc truyền dữ liệu thành công?

### Bài 2. Một học phần, hai lớp và ba tình trạng

Ca độc lập tại cơ sở GD-A, kỳ HK1-A, chính sách DK-A-v2 chỉ mở quyền sau xác nhận của nguồn. Học phần CS330 có lớp CS330-A-01 sức chứa 40 và lớp CS330-A-02 sức chứa 25. Nguồn đã xác nhận 39 người ở lớp 01 và 20 người ở lớp 02. Linh được nguồn xác nhận vào suất cuối lớp 01; Phúc đủ điều kiện nhưng đang chờ lớp 01; Huy mới gửi yêu cầu lớp 02, chưa có kết luận. Các trường hợp không nói đến giữ nguyên.

Yêu cầu: lập sĩ số đã nhận từng lớp, quyết định cấp quyền cho ba người, tối thiểu các quan hệ định danh cần phân biệt; chỉ ra vì sao không được cấp quyền Huy từ phép tính 20 nhỏ hơn 25. Không tự chọn người tiếp theo nếu Linh rút.

### Bài 3. Kết quả phúc khảo nằm ngoài luồng lớp ban đầu

Ca độc lập tại GD-B: hợp đồng ban đầu B-ROSTER-v1 chỉ cung cấp lớp và người tham gia có hiệu lực cho LMS. CS201 có lần đăng ký DK-B1 và lần thi EX-B1; điểm chính thức đang là 4,8. PK-B1 mới là yêu cầu phúc khảo, chưa có kết quả duyệt. Sau đó, ở nhánh thứ hai, chủ thể có thẩm quyền ban hành kết quả 5,2 thay 4,8 cho đúng EX-B1, theo KQ-B-v3; ngưỡng đạt là 5,0. Chưa có hợp đồng trao đổi điểm chính thức và chưa có quy định tự xét lại quyết định học vụ cũ.

Yêu cầu: tách kết luận ở hai nhánh, lập danh sách tối thiểu sáu nội dung phải chốt nếu muốn mở rộng phạm vi sang điểm. Giải thích vì sao nhận được người học trong LMS không đủ chứng minh hỗ trợ phúc khảo hoặc tự xét lại tốt nghiệp.

### Bài 4. Thiết kế nghiệm thu bản chụp một phần và thông tin cũ

Ca độc lập GD-C dùng DK-C-v1: S8 là bản chụp hoàn tất 60 người đang học một lớp, có Minh. S9 sau đó là quyết định nguồn cho Minh rút; LMS đã áp dụng và còn 59 người tham gia, hồ sơ đã nộp của Minh được giữ theo chính sách. Một bản S8 cũ đến lại, rồi bắt đầu nhận S10 gồm ba trang nhưng mới nhận trang đầu có 20 người. Chưa có bằng chứng hoàn tất S10, không có quyết định rút mới của 59 người còn lại. Minh còn đổi email nhưng định danh chia sẻ ổn định không đổi.

Yêu cầu: nêu trạng thái được phép áp dụng sau từng tin, lập ít nhất bốn tiêu chí Given–When–Then về bản cũ, thiếu trang, nhận lặp và đổi email; chỉ rõ bằng chứng cần giữ và điều kiện đối soát trước kết luận đồng bộ hoàn tất. Không suy đủ nội dung hai trang chưa nhận.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1.** Đối chiếu năm đề xuất:

1. **Sai cấp độ định danh:** CS201 là học phần, không đủ phân biệt các lớp mở.
2. **Sai thời điểm cấp quyền:** yêu cầu đang chờ, bị từ chối và đã xác nhận có hậu quả khác nhau. Bình, Nam và An chưa được nhận theo dữ kiện ban đầu.
3. **Sai căn cứ học vụ:** khóa 2024 và 2025 có tiên quyết khác nhau.
4. **Vượt phạm vi:** phải chốt từng chủ thể có thẩm quyền, dữ liệu, dịch vụ, phiên bản, trạng thái duyệt và hành vi sử dụng. Không suy phạm vi từ việc cùng nói về một sinh viên.
5. **Sai phạm vi xử lý:** thiếu một bản ghi trong một lần tải chưa chứng minh đã rút một lớp, càng không đủ căn cứ đóng tài khoản toàn trường.

Phạm vi khởi đầu có thể là: **cấp dữ liệu lớp học phần của một kỳ được chọn, thông tin định danh tối thiểu, phân công giảng dạy và người tham gia đã có hiệu lực từ hệ thống quản lý đào tạo sang LMS; có xử lý rút/chuyển và đối soát**. Ngoài phạm vi ban đầu là ra quyết định đăng ký, thu phí, duyệt điểm và duyệt tốt nghiệp.

Truyền thành công mới chứng minh một bước giao nhận. Cần quyết định nguồn đúng thẩm quyền/căn cứ và bằng chứng quyền đã áp dụng đúng ở LMS mới kết luận theo phạm vi học vụ; các nội dung điểm, phí, tốt nghiệp còn thiếu hợp đồng, phiên bản và tiêu chí như Bài 3.

**Bài 2.** Lớp 01 có 39 + Linh = 40 người đã nhận; lớp 02 vẫn 20. Linh được mở quyền lớp 01 sau áp dụng xác nhận, Phúc chưa được mở vì đang chờ, Huy chưa được mở vì mới gửi yêu cầu. Giữ học phần CS330 riêng với hai mã lớp, kỳ HK1-A, người có định danh ổn định và quan hệ/lần đăng ký được nguồn xác nhận. Còn chỗ không thay cho kết luận đủ điều kiện hoặc phân quyền quyết định: LMS không được tự nhận Huy. Nếu Linh rút, xử lý quyết định rút và kiểm tra lại người chờ theo DK-A-v2; không dùng bài này để tự bổ sung thứ tự hàng chờ.

**Bài 3.** Nhánh yêu cầu phúc khảo chưa làm điểm chính thức 4,8 thay đổi; không công bố 5,2 trước khi duyệt. Ở nhánh quyết định đã có hiệu lực, kết quả nguồn của đúng EX-B1 là 5,2 và đạt ngưỡng 5,0, nhưng B-ROSTER-v1 vẫn không tự biến thành luồng điểm hoặc quyền sửa quyết định tốt nghiệp.

Tối thiểu cần chốt: (1) chủ thể có thẩm quyền và bên nhận/mục đích; (2) dịch vụ, phiên bản đặc tả và hỗ trợ thực tế; (3) định danh người, học phần, lớp, DK-B1 và EX-B1; (4) trạng thái duyệt và quy tắc bản mới thay bản cũ; (5) mốc hiệu lực, mốc ghi nhận và các lần công bố; (6) thang điểm, ngưỡng và phiên bản KQ-B-v3; (7) phạm vi quyền đọc/sử dụng, dữ liệu tối thiểu và lịch sử cần giữ; (8) tiêu chí đồng bộ, đối soát và quy trình xử lý sai lệch. Nếu cần xét lại quyết định cũ, bổ sung thẩm quyền, phạm vi và quy tắc xét lại riêng; không suy từ một bản ghi điểm mới.

**Bài 4.** Sau S8 cũ, vẫn giữ kết quả S9: 59 người tham gia, Minh đã rút, không mở quyền lại. Sau trang đầu S10, ghi nhận đang nhận một phần và giữ trạng thái đã được xác nhận; chưa kết luận tập 20 là toàn bộ lớp hoặc 39 người còn lại đã rút. Đổi email chỉ cập nhật thuộc tính theo luồng được phép, không tạo Minh thứ hai.

Bốn tiêu chí nghiệm thu mẫu:

1. **Given** LMS đã áp dụng S9, **When** S8 đến lại, **Then** không đổi Minh về đang học; lưu bằng chứng bản cũ và nguồn trạng thái hiện tại.
2. **Given** S10 cần ba trang nhưng mới có một, **When** đối soát danh sách, **Then** chưa công bố hoàn tất và không suy quyết định rút cho những người chưa xuất hiện.
3. **Given** S9 đã áp dụng, **When** nhận lại cùng quyết định đó, **Then** không tạo thêm quan hệ tham gia hoặc thao tác xóa hồ sơ đã nộp; dấu vết giao nhận lặp vẫn được phân biệt với quyết định mới.
4. **Given** cùng định danh Minh chỉ đổi email, **When** nhận cập nhật hợp lệ, **Then** vẫn là cùng người và cùng quan hệ đã rút; không cấp quyền hoặc tạo tài khoản mới chỉ từ email.

Để kết luận đồng bộ hoàn tất, phải có bằng chứng S10 đủ trang/phạm vi theo thỏa thuận, xác định quan hệ với S9 và mốc hiệu lực, đối chiếu đúng lớp cùng tập người và kiểm tra kết quả áp dụng. Khi dữ liệu mâu thuẫn hoặc không xác định được độ mới, mở hồ sơ xác minh với nguồn, không đoán trạng thái của hai trang còn thiếu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một trường hợp hỗ trợ Edu-API của nhà cung cấp không chứng minh toàn bộ phạm vi học vụ của trường đã được hỗ trợ?
2. Quan hệ người–lớp và hồ sơ các lần thi trả lời hai câu hỏi khác nhau nào?
3. Tại sao chương trình theo khóa phải xuất hiện trong căn cứ quyết định dù LMS chỉ nhận ít trường dữ liệu?
4. Biên nhận giao dữ liệu khác gì với bằng chứng quyền học đã có hiệu lực tại bên nhận?
5. Khi thiếu nguồn lịch chi tiết, vì sao không được cam kết đã kiểm tra trùng lịch hoàn toàn?
6. Vì sao rút một lớp, đóng tài khoản toàn trường và xử lý bài đã nộp phải được phân biệt?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Tiêu chuẩn, phiên bản và phạm vi triển khai không đồng nhất với yêu cầu riêng của cơ sở. Cần xác nhận đúng đối tượng, dịch vụ, chiều trao đổi và hành vi thực tế; một luồng lớp không tự cung cấp thu phí hoặc duyệt điểm.
2. Quan hệ người–lớp cho biết tham gia/vai trò của lần tổ chức cụ thể; các lần thi mô tả lịch sử đánh giá thuộc lần đăng ký. Gộp chúng sẽ không xác định được kết quả nào của kỳ/lần học nào đã được duyệt hoặc thay thế.
3. Tiên quyết và các điều kiện có thể khác giữa K24 và K25. Nguồn phải chứng minh quyết định đúng người/chương trình, nhưng bên nhận chỉ cần phần phù hợp nhiệm vụ và cách truy vết; không cần phát tán toàn bộ hồ sơ nguồn.
4. Biên nhận chỉ ghi một bước truyền/tiếp nhận. Quyền có thể còn chờ xử lý hoặc ánh xạ sai; cần đối soát và quan sát trạng thái áp dụng theo đúng quyết định có hiệu lực trước báo hoàn tất.
5. Khoảng kỳ hoặc lịch khái quát không chứng minh các buổi đổi lịch không giao nhau. Cần nguồn buổi học được duyệt, phạm vi tuần và mốc hiệu lực, hoặc ghi rõ giới hạn chưa hỗ trợ trong hợp đồng.
6. Ba hành động có phạm vi, căn cứ và hậu quả khác nhau. Rút lớp chỉ chấm dứt quan hệ tham gia đó theo chính sách; không chứng minh người học mất mọi dịch vụ hoặc cho phép xóa dữ liệu học tập đã tạo.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Chốt bên nguồn, bên nhận, mục đích, phiên bản đặc tả và hỗ trợ thực tế cho từng luồng.
- [ ] Phạm vi ban đầu và các dịch vụ ngoài phạm vi được ghi tách, không suy từ tên tiêu chuẩn.
- [ ] Ánh xạ phân biệt học phần, lớp học phần, kỳ, lần đăng ký và lần thi.
- [ ] Định danh ổn định, phạm vi duy nhất và bảng đối chiếu với mã nội bộ được kiểm chứng.
- [ ] Quyết định nguồn truy được chương trình theo khóa, chính sách và bằng chứng có hiệu lực.
- [ ] Yêu cầu, danh sách chờ và đã nhận không bị gộp thành một quyền tham gia.
- [ ] Nhận từ hàng chờ chỉ mở quyền sau xác nhận và kiểm tra lại theo chính sách.
- [ ] Rút/chuyển lớp có xử lý đúng phạm vi, không tự đóng tài khoản toàn trường hoặc xóa bài đã nộp.
- [ ] Bản chụp một phần, bản cũ và thông tin lặp có kết quả nghiệm thu rõ, không gây mất hoặc mở lại quyền sai.
- [ ] Trạng thái nguồn đã quyết định tách khỏi giao dữ liệu và áp dụng tại LMS; phần trễ có chủ xử lý.
- [ ] Chỉ chia sẻ dữ liệu cần dùng, giữ thẩm quyền truy cập và khả năng truy vết căn cứ khi đối soát.
- [ ] Tiêu chí nghiệm thu kiểm cả quyết định học vụ lẫn quyền thực tế theo cùng mốc, không chỉ kiểm schema hợp lệ.

## Tổng kết

**Điểm cần nhớ:** tham khảo Edu-API giúp đặt câu hỏi và xây hợp đồng trao đổi rõ hơn. Tính đúng của liên thông giáo dục phải được chứng minh bằng đúng học phần, lớp, kỳ, lần đăng ký, lần thi, chương trình theo khóa và chính sách của cơ sở đào tạo.

## Tài liệu tham khảo

1. **1EdTech, Edu-API Specification v1.0 Final.** Tra mô hình người, tổ chức, kỳ học, các đối tượng giáo dục và Enrollment; kiểm tra phần mở rộng, dịch vụ và phiên bản trước ánh xạ. Danh sách tài liệu phân biệt Gradebook Service với đặc tả chính. [Đặc tả và bộ tài liệu chính thức](https://standards.1edtech.org/edu-api/specifications/standards/v1p0).
2. **Oracle PeopleSoft Campus Solutions, Understanding Edu-API.** Tra phạm vi cấp dữ liệu của triển khai được tài liệu hóa và phân biệt vai trò bên cung cấp với các quyết định nghiệp vụ địa phương; không coi danh sách khả năng của sản phẩm này là cam kết của mọi nhà cung cấp. [Tài liệu Oracle](https://docs.oracle.com/cd/G11181_01/cs92pbr35/eng/cs/lscc/UnderstandingEduApi.html).
3. **Oracle PeopleSoft Campus Solutions, Edu-API Certified Endpoints.** Tra các nhóm endpoint cho lớp, chương trình, kỳ, người và đăng ký để kiểm chứng bằng chứng hỗ trợ thực tế khi khảo sát; tên endpoint chưa chứng minh hoàn tất một quy trình học vụ của trường. [Danh mục endpoint chính thức](https://docs.oracle.com/cd/G11181_01/cs92pbr35/eng/cs/lscc/EduApiCertifiedEndpoints.html).

Các nguồn dùng để xác định mô hình và phạm vi tham khảo. Các mã MH, GD-A/B/C, ngưỡng, thứ tự nhận và quy tắc quyền trong bài là giả định học tập, không phải trường dữ liệu hay quy định nghiệp vụ do tiêu chuẩn bắt buộc.

