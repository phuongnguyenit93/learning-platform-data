# User guidance

## 1. Tình huống mở đầu: người dùng cần được hướng dẫn trước khi gắn nhãn

Một giảng viên trong nền tảng học tập tải lên ba tệp:

1. `CourseOverview.pdf`: giáo trình được bộ phận nội dung cho phép công bố.
2. `TermScores.xlsx`: bảng điểm có mã học viên, email, kết quả kiểm tra và nhận xét.
3. `CertificateVerification.zip`: bản scan giấy tờ dùng cho một quy trình xác minh chứng chỉ cụ thể.

Giao diện chỉ hiện một trường bắt buộc: **“Classification: Public / Internal / Confidential / Restricted”**. Không có lời giải thích và không có ví dụ. Giảng viên chọn `INTERNAL` cho cả ba tệp vì chúng đều phục vụ công việc nội bộ. Một tuần sau, họ gửi link thư mục cho cộng tác viên kiểm định bên ngoài.

Vấn đề không chỉ là người dùng chọn nhãn sai. **Hệ thống đã chuyển trách nhiệm giải thích chính sách phức tạp thành một menu không có ngữ cảnh**, rồi dùng lựa chọn đó như dấu hiệu rằng người dùng hiểu phạm vi chia sẻ. Việc đào tạo một lần bằng slide cũng chưa chắc giúp giảng viên nhận ra file ZIP chứa giấy tờ phải xử lý khác giáo trình công khai.

**User guidance (hướng dẫn người dùng)** trong phân loại thủ công là tập hợp nội dung, câu hỏi, ví dụ, tín hiệu và quy trình hỗ trợ người tạo hoặc quản lý dữ liệu **hiểu đối tượng đang phân loại, chọn nhãn đúng, biết cần làm gì tiếp theo và biết khi nào phải hỏi người có thẩm quyền**. Hướng dẫn tốt xuất hiện đúng lúc người dùng ra quyết định, không chỉ nằm trong một tài liệu chính sách dài.

Mục tiêu không phải khiến người dùng tự trở thành chuyên gia bảo mật, mà là giúp họ thực hiện đúng những quyết định thuộc trách nhiệm của mình; các quyết định nhạy cảm phải có **điểm kiểm soát và xác minh bổ sung**.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, bài này thuộc chương **Phân loại thủ công**. Hướng dẫn phải liên hệ toàn bộ vòng đời: **kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ, masking, hạn chế thu thập, retention, xóa, bảo vệ log, bản sao và dữ liệu kiểm thử**.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của user guidance trong quy trình phân loại dữ liệu do con người thực hiện.
2. Thiết kế hướng dẫn giúp phân biệt **mức phân loại**, **loại dữ liệu**, **mục đích xử lý**, **quyền chia sẻ** và **thời hạn lưu**.
3. Chuyển taxonomy và chính sách thành câu hỏi, ví dụ, thông điệp ngắn và các bước có thể thực hiện trong UI.
4. Hỗ trợ người dùng chọn nhãn cho tài liệu hỗn hợp, bản sao, bản xuất, log, tệp nén, dữ liệu kiểm thử và dữ liệu dẫn xuất.
5. Thiết kế đường đi khi người dùng không biết nhãn, phát hiện mâu thuẫn, muốn hạ nhãn hoặc cần chia sẻ ngoài tổ chức.
6. Kết hợp gợi ý tự động với xác minh thủ công mà không coi confidence score là quyết định cuối.
7. Xây dựng tài liệu trợ giúp, mẫu thông báo, quy trình đào tạo và phản hồi lỗi phân loại.
8. Đo chất lượng hướng dẫn bằng kết quả phân loại thực tế, không chỉ tỷ lệ hoàn tất biểu mẫu.

## 2. User guidance không phải chỉ là định nghĩa các nhãn

### 2.1. Bốn thành phần cần phối hợp

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Policy** | Quy định yêu cầu và trách nhiệm | “Không phát hành giấy tờ định danh qua liên kết công khai” |
| **Taxonomy** | Cung cấp mức phân loại, tag và tiêu chí | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` |
| **User guidance** | Giúp người dùng nhận diện, ra quyết định và biết hành động tiếp theo | “Tệp có bảng điểm từng học viên? Hãy chọn tối thiểu mức bảo vệ dành cho dữ liệu cá nhân theo chính sách” |
| **Technical enforcement** | Kiểm tra và thực thi quyền, phạm vi, phê duyệt, retention | API chặn link public cho tệp chưa được xác minh là có thể công bố |

Không phần nào thay thế hoàn toàn ba phần còn lại. Một tooltip đẹp nhưng hệ thống vẫn cho tạo public link với file nhạy cảm là **hướng dẫn không đủ**. Ngược lại, chặn mọi thao tác mà không giải thích nguyên nhân có thể khiến người dùng tìm cách chuyển file qua email riêng hoặc lưu ở nơi kém kiểm soát.

### 2.2. Điều hướng hành động thay vì chỉ cảnh báo

Thông báo “Sensitive data detected” có ít giá trị nếu người dùng không hiểu:

- Dữ liệu nào hoặc loại dữ liệu nào khiến file nhạy cảm?
- Lựa chọn nào được cho phép?
- Có thể tạo bản đã lược bỏ thông tin không cần thiết không?
- Ai được nhận, quyền xem hay tải được cấp đến khi nào?
- Nếu bộ phát hiện nhầm hoặc tệp có trường hợp đặc biệt thì phải làm gì?

Hướng dẫn tốt đưa ra **lý do + hành động + hệ quả + lối xử lý khi không chắc chắn** trong ngôn ngữ công việc của người dùng.

### 2.3. Hướng dẫn phải tính đến nhiều vai trò

| Vai trò | Quyết định thường gặp | Thông tin cần được hướng dẫn |
| --- | --- | --- |
| Người tạo/tải lên | Chọn nhãn ban đầu, mục đích, người nhận | Ví dụ dữ liệu, cách nhận diện nội dung nhạy cảm |
| Data owner | Xác minh nhãn, xem xét thay đổi mục đích | Tiêu chí, tác động, dữ liệu dẫn xuất, phạm vi quyền |
| Người muốn chia sẻ | Chọn đối tác, quyền và loại link | Effective access, file tối thiểu, hạn chia sẻ |
| Người phê duyệt | Xét hạ nhãn hoặc ngoại lệ | Bằng chứng, rủi ro, phương án ít dữ liệu hơn |
| Nhân viên hỗ trợ | Giải đáp khi gặp nhãn mơ hồ | Câu hỏi chẩn đoán, kênh escalations, không yêu cầu gửi bí mật vào ticket |
| Vận hành/IT | Thực thi cấu hình, kiểm tra bản sao | ACL, log, cache, preview, retention và khôi phục |
| Người nhận bên ngoài | Sử dụng dữ liệu theo phạm vi | Mục đích được phép, không chia sẻ lại, xử lý khi hết nhiệm vụ |

Không cần đưa toàn bộ chi tiết kỹ thuật về ABAC, phân quyền object storage hoặc pháp luật lên một màn hình upload cho giảng viên. Hướng dẫn nên **phân lớp**: câu ngắn ngay tại thao tác, ví dụ nếu bấm mở rộng, và tài liệu đầy đủ khi cần.

## 3. Một taxonomy đủ rõ để người dùng chọn nhãn

Giả sử tổ chức phê duyệt bốn mức minh họa:

| Nhãn | Câu giải thích gần với ngôn ngữ người dùng | Ví dụ | Điều người dùng cần nhớ |
| --- | --- | --- | --- |
| `PUBLIC` | **Đã được phép công bố** cho mọi người qua kênh chính thức | Giáo trình phát hành, lịch khóa học công khai | “Không chứa nội dung nội bộ, nhận xét ẩn hoặc dữ liệu cá nhân ngoài phạm vi công bố” |
| `INTERNAL` | **Chỉ dành cho hoạt động nội bộ** của người có nhiệm vụ | Bản nháp chương trình, kế hoạch giảng dạy nội bộ | “Nội bộ” không đồng nghĩa mọi nhân viên được đọc |
| `CONFIDENTIAL` | **Cần giới hạn người xem** vì chứa dữ liệu cá nhân hoặc thông tin nghiệp vụ cần bảo vệ | Bảng điểm, email học viên, phiếu hỗ trợ | Chia sẻ theo người/nhóm cụ thể, không phát link công khai |
| `RESTRICTED` | **Có hậu quả nghiêm trọng nếu lộ hoặc bị sửa**; chỉ qua luồng được phê duyệt | Giấy tờ xác minh, bí mật xác thực, dữ liệu điều tra nhạy cảm | Không tự xuất, tải hoặc gửi ra ngoài chỉ vì có quyền truy cập |

Đây là **ví dụ đào tạo**, không phải thang phân loại bắt buộc của mọi tổ chức. Tên nhãn, điều kiện và biện pháp phải khớp taxonomy đã được đơn vị phê duyệt.

### 3.1. Chọn nhãn không chỉ dựa trên tên tài liệu

Hướng dẫn người dùng kiểm tra **nội dung thực tế và bối cảnh**:

- `CourseOverview.pdf` có thể công khai **sau khi được phê duyệt phát hành** và kiểm tra metadata.
- `CourseOverview-Draft.docx` vẫn là bản nháp dù tên gần giống bản công bố.
- `scores.xlsx` có thể chứa nhiều sheet, trong đó một sheet bị ẩn hoặc comment có thông tin cá nhân.
- `error-log.txt` có thể chứa token, email hoặc nội dung bài nộp dù được gọi là “log kỹ thuật”.
- `verification.zip` có thể có các tệp con nhạy cảm dù tên archive không nói rõ.

**Mẹo tại UI:** “Mở tệp và kiểm tra toàn bộ trang, sheet ẩn, comment, đính kèm, metadata và bản xuất cuối trước khi xác nhận nhãn. Nếu không thể kiểm tra hết, chọn ‘Cần rà soát’.”

### 3.2. Phân biệt level với category tag

Nhãn `CONFIDENTIAL` nói **mức bảo vệ chung**. Tag `personal_data`, `assessment_result`, `authentication_data`, `payment_record` nói **loại dữ liệu**.

Một file có thể đồng thời có:

```yaml
classification:
  level: CONFIDENTIAL
  categories:
    - personal_data
    - assessment_result
  integrity_impact: HIGH
```

Người dùng không nên chọn mức `PUBLIC` chỉ vì đã có tag `personal_data` hoặc ngược lại. Các thành phần cung cấp thông tin khác nhau cho chính sách.

### 3.3. Nhãn không thay mục đích và retention

Hai bảng điểm cùng `CONFIDENTIAL` có thể có mục đích, người nhận và thời hạn lưu khác nhau: một bản chính thức phục vụ cấp chứng chỉ, một bản export tạm cho buổi đối soát. Nhãn không tự xác định:

- Vì sao file cần tồn tại.
- Ai phải được nhận bản nào.
- Cần giữ bao lâu và sự kiện nào kết thúc mục đích.
- Liệu có bản sao trong email, log, backup hoặc test.

Hướng dẫn nên hỏi **purpose** và **retention** sau hoặc cùng bước phân loại, nhưng không biến thành một menu chỉ có nhãn.

## 4. Khung câu hỏi để người dùng tự phân loại

Thay vì yêu cầu người dùng nhớ định nghĩa dài, cung cấp một **bộ câu hỏi theo thứ tự**.

### 4.1. Sáu câu hỏi thực hành

**Câu 1 — Tôi đang phân loại đối tượng nào?**

Là file gốc, thư mục, một bản xuất, tài liệu gồm nhiều phần, dữ liệu trong log hay một bộ dữ liệu dẫn xuất? Đã xem đúng nội dung **phiên bản sẽ được chia sẻ** chưa?

**Câu 2 — Nội dung có gì?**

Có danh tính cá nhân, điểm số, hồ sơ tài chính, giấy tờ, token, mật khẩu, dữ liệu từ bên thứ ba, thông tin nội bộ chưa công bố hay điều khoản bảo mật hợp đồng không? Có khả năng liên kết nhiều trường để nhận diện cá nhân không?

**Câu 3 — Nếu dữ liệu bị lộ hoặc sửa sai, điều gì xảy ra?**

Hậu quả chỉ là bất tiện, hay có thể dẫn tới chiếm quyền, cấp chứng chỉ sai, tổn thất tài chính, mất quyền lợi, xâm phạm quyền riêng tư hoặc vi phạm nghĩa vụ?

**Câu 4 — Dữ liệu này dành cho ai và để làm gì?**

Đã được phê duyệt công khai chưa? Chỉ nhóm phụ trách, giảng viên của lớp, người học sở hữu hồ sơ hay đối tác có nhiệm vụ cụ thể? Có thể tách phần cần chia sẻ khỏi file gốc không?

**Câu 5 — Tôi đã kiểm tra hết chưa?**

File có tệp nén, sheet ẩn, comment, ảnh, audio, OCR yếu, metadata, phiên bản cũ hoặc nội dung không đọc được không? Nếu chưa, **không được hiểu “không thấy nhạy cảm” là “không có nhạy cảm”**.

**Câu 6 — Khi nào cần người có thẩm quyền xem lại?**

Khi muốn công khai, hạ nhãn, chia sẻ dữ liệu nhạy cảm cho bên ngoài, bỏ qua yêu cầu retention, hoặc khi nguồn/ứng dụng tự động đưa ra gợi ý mâu thuẫn.

### 4.2. Sơ đồ quyết định cho người dùng

```mermaid
flowchart TD
    A["Tạo / nhận / chuẩn bị chia sẻ dữ liệu"] --> B{"Đã kiểm tra được nội dung và mục đích?"}
    B -->|"Chưa / không đọc được"| U["Chọn CẦN RÀ SOÁT<br/>giữ quyền truy cập hạn chế"]
    B -->|"Có"| C{"Có bí mật truy cập, giấy tờ hoặc dữ liệu đặc biệt nhạy cảm?"}
    C -->|"Có"| R["Đề xuất RESTRICTED<br/>qua quy trình phù hợp"]
    C -->|"Không"| D{"Có dữ liệu cá nhân, bảng điểm hoặc nội dung bảo mật?"}
    D -->|"Có"| F["Đề xuất CONFIDENTIAL<br/>và người nhận cụ thể"]
    D -->|"Không"| E{"Đã được owner phê duyệt công bố đúng phiên bản?"}
    E -->|"Có"| P["Có thể đề xuất PUBLIC<br/>kiểm tra metadata và quyền"]
    E -->|"Chưa"| I["Đề xuất INTERNAL<br/>hoặc mức theo chính sách"]
    R --> H["Kiểm tra quyền, mục đích, retention và bản sao"]
    F --> H
    P --> H
    I --> H
    U --> H
    H --> K["Policy enforcement / owner review khi cần"]
```

Đây là **sơ đồ giúp nhớ cách đánh giá**, không phải bộ luật có thể áp tự động cho mọi tổ chức. Một tài liệu có dữ liệu cá nhân vẫn có thể có trường hợp công bố hợp lệ với phạm vi và điều kiện riêng; một hồ sơ thuộc loại đặc biệt nhạy cảm có thể phải xử lý theo quy định riêng. Người dùng phải dựa vào taxonomy và quy trình có hiệu lực của tổ chức.

### 4.3. Phân loại trong tình huống không chắc chắn

Không buộc người dùng đoán nhãn chỉ để qua bước upload. Nên cho chọn:

- `NEEDS_REVIEW`: không đủ căn cứ, cần owner/steward đánh giá.
- `UNKNOWN_CONTENT`: hệ thống không đọc được toàn bộ file.
- `CONFLICT`: owner và detector hoặc hai chính sách cho kết luận khác nhau.

Đó là **trạng thái quy trình**, không phải mức phân loại để thay `PUBLIC`/`CONFIDENTIAL`. Trong khi chờ review, hệ thống cần áp **quyền tạm phù hợp mức rủi ro**, tránh vô tình công bố.

## 5. Hướng dẫn tại thời điểm hành động quan trọng

### 5.1. Lúc tạo hoặc tải lên

Một giao diện hiệu quả nên cung cấp:

1. Mục đích upload (ví dụ “Nộp bài”, “Phát hành giáo trình”, “Chứng cứ xác minh”).
2. Nhãn được đề xuất dựa trên nguồn và loại dữ liệu, nhưng **không tin giá trị do client tự khai**.
3. Câu giải thích ngắn cho từng nhãn và ví dụ liên quan.
4. Lựa chọn “Tôi chưa chắc / cần hỗ trợ”.
5. Thông báo rõ ảnh hưởng của nhãn tới quyền truy cập và chia sẻ.
6. Bước review tự động hoặc bởi owner nếu rủi ro cao.

Không nên hỏi người dùng upload bài tập rằng “Bạn muốn file này ở mức PUBLIC hay INTERNAL?” nếu chính nghiệp vụ đã xác định bài nộp cần giới hạn theo học viên và giảng viên. **Dùng ngữ cảnh có sẵn để giảm số quyết định không cần thiết**.

### 5.2. Lúc đổi nhãn

Đổi `CONFIDENTIAL → PUBLIC` có hậu quả khác `INTERNAL → CONFIDENTIAL`.

Một hướng dẫn cho thao tác hạ nhãn cần hỏi:

- Nội dung nào đã được xóa, redacted hoặc được phép công bố?
- Đã kiểm tra file cuối, version, metadata, sheet ẩn và object nhúng chưa?
- Nhãn ban đầu do ai xác nhận?
- Có dữ liệu thuộc nghĩa vụ hợp đồng hoặc hạn chia sẻ riêng không?
- Ai có quyền duyệt và hệ thống có thể thu hồi link cũ không?

Với nâng nhãn khi phát hiện dữ liệu nhạy cảm, hệ thống có thể cần **giới hạn quyền ngay** trước khi hoàn tất review tùy chính sách. Không yêu cầu người dùng tự chọn nhãn thấp để “làm cho file mở được”.

### 5.3. Lúc chia sẻ ra ngoài

Người dùng thường nghĩ “đã có quyền đọc thì được gửi tiếp”. Hướng dẫn phải làm rõ **quyền nhận và quyền chia sẻ lại là hai quyết định khác nhau**.

Trước khi tạo link hoặc gửi file:

| Câu hỏi hiển thị | Lý do |
| --- | --- |
| “Người nhận cụ thể là ai?” | Tránh link không ràng buộc danh tính |
| “Họ cần dùng dữ liệu để làm việc gì?” | Xác định purpose và phạm vi |
| “Họ chỉ cần xem, hay cần tải/sửa?” | Giảm hành động được cấp |
| “Có thể gửi bản đã lược bỏ thông tin không cần thiết?” | Thực hiện minimization |
| “Link cần còn hiệu lực đến khi nào?” | Tránh quyền tồn tại sau dự án |
| “Dữ liệu có điều kiện chia sẻ ngoài tổ chức không?” | Kích hoạt phê duyệt phù hợp |
| “Đã biết file có version và metadata nào chưa?” | Ngăn phát hành bản nháp hoặc dữ liệu ẩn |

Hướng dẫn này không có nghĩa mọi link có thời hạn đều an toàn: một link `anyone_with_link` dù hết hạn sau một ngày vẫn có thể được chuyển tiếp và dùng trong ngày đó.

### 5.4. Lúc export hoặc tạo bản dẫn xuất

Giao diện nên gợi ý: **“Chỉ xuất các hàng/cột/trang cần cho mục đích hiện tại.”**

Một báo cáo tỷ lệ hoàn thành khóa học có thể chỉ cần `course_id`, kỳ báo cáo và số lượng. Không cần xuất email, địa chỉ hoặc ảnh xác minh chỉ vì bảng nguồn chứa các trường đó.

Sau khi tạo bản mới, người dùng phải đánh giá **nội dung thực tế của bản dẫn xuất**, không tự mang sang nhãn thấp. Nếu PDF chỉ che chữ bằng hình khối mà văn bản còn copy được, nó chưa được redacted an toàn.

### 5.5. Lúc hết mục đích hoặc cần xóa

Thông điệp nên giúp người dùng hiểu:

- Nhãn và thời hạn lưu là hai thuộc tính khác nhau.
- Dữ liệu cần lưu vì chức năng/nghĩa vụ được đánh giá khác bản export tạm.
- Hết mục đích có thể yêu cầu xử lý file, version, trash, search index, cache và bản sao.
- Một số backup hoặc bản gửi cho đối tác cần quy trình riêng; không hứa xóa ngay khỏi mọi nơi khi chưa xác minh.
- Nếu có hold hoặc nghĩa vụ lưu giữ, cần đánh giá bởi người có thẩm quyền, không chỉ bấm “giữ mãi”.

## 6. Cách viết hướng dẫn ngắn trên giao diện

### 6.1. Công thức microcopy

Một thông điệp hữu ích thường gồm bốn phần:

**Điều đang xảy ra → Vì sao liên quan → Việc có thể làm → Cách nhờ hỗ trợ.**

Ví dụ:

> “Tệp có thể chứa kết quả học tập cá nhân. Để tránh chia sẻ nhầm, chúng tôi chưa cho phép link công khai. Hãy chỉ định giảng viên có nhiệm vụ hoặc tạo bản thống kê đã lược bỏ dữ liệu cá nhân. Nếu đây là tài liệu đã được phê duyệt công bố, gửi yêu cầu rà soát nhãn.”

Không nên dùng thuật ngữ như `ABAC`, `DLP` hoặc `confidence 0.823` nếu người dùng không cần biết để ra quyết định. Cung cấp thông tin kỹ thuật ở phần chi tiết dành cho reviewer hoặc vận hành.

### 6.2. Ví dụ thông điệp nên và không nên

| Trường hợp | Thông báo kém hữu ích | Hướng dẫn có thể hành động |
| --- | --- | --- |
| Chọn nhãn khi upload | “Select label.” | “Tệp có email, điểm số hoặc hồ sơ từng học viên? Chọn mức bảo vệ dành cho dữ liệu cá nhân; xem ví dụ.” |
| Tạo link public | “Policy violation.” | “Tệp này chưa được phê duyệt công bố. Chọn người nhận cụ thể hoặc yêu cầu chủ sở hữu rà soát.” |
| Scanner không đọc ZIP | “Scan failed.” | “Chúng tôi chưa kiểm tra được nội dung tệp nén. Tệp sẽ được giữ trong vùng hạn chế; vui lòng gửi yêu cầu phân loại.” |
| Hạ nhãn | “Are you sure?” | “Hạ nhãn có thể mở rộng người xem. Bạn đã loại nội dung nhạy cảm khỏi file cuối và được chủ sở hữu phê duyệt chưa?” |
| Xuất bảng điểm | “Export complete.” | “Bản xuất có 6 trường; 3 trường chứa dữ liệu cá nhân. Bạn có muốn chỉ xuất mã khóa, trạng thái và số đếm không?” |
| Hết hạn chia sẻ | “Access expired.” | “Thời hạn link đã kết thúc. Nếu cộng tác vẫn cần tiếp tục, hãy yêu cầu cấp lại theo mục đích và người nhận cụ thể.” |
| Yêu cầu xóa | “Deleted.” | “File chính đã được xử lý; lịch sử phiên bản và bản sao lưu được theo dõi theo quy trình lưu giữ áp dụng.” |

Tình trạng xóa phải phản ánh **sự thật của hệ thống**: không nên hiển thị “đã xử lý toàn bộ bản sao” nếu chưa kiểm chứng.

### 6.3. Không dùng thông điệp gây hiểu lầm

Tránh những câu như:

- “100% safe to share” vì model báo score cao.
- “No PII detected” khi scanner không đọc được trang hoặc file nén.
- “Encrypted, therefore unrestricted.”
- “Internal means everyone in the company.”
- “Anonymized” khi mới đổi tên thành mã có thể ánh xạ.
- “Delete complete everywhere” khi mới xóa file khỏi UI.

Thay bằng mô tả có giới hạn: **“Không phát hiện trong phần nội dung đã quét”**, **“Cần xác minh bản cuối”**, **“Đang chờ rà soát”** hoặc **“Đã hạn chế link, bản đã tải xuống cần xử lý riêng”**.

### 6.4. Thứ tự thông tin hợp lý

Trên UI có không gian nhỏ, ưu tiên:

1. Nhãn hiện tại và ý nghĩa ngắn.
2. Hành động tiếp theo được phép hoặc bị chặn.
3. Lý do cụ thể, không tiết lộ dữ liệu nhạy cảm cho người không có quyền.
4. Tùy chọn sửa lựa chọn hoặc yêu cầu review.
5. Link “Vì sao?” tới hướng dẫn đầy đủ nếu cần.

Không nên khiến người dùng phải kéo qua hàng chục điều khoản trước một thao tác thường ngày. Ngược lại, một hành động có hậu quả lớn như chia sẻ giấy tờ ra ngoài có thể cần thêm bước xác nhận hoặc phê duyệt tương ứng.

## 7. Hướng dẫn cho các tình huống dữ liệu khác nhau

### 7.1. Bảng ví dụ công việc thường gặp

| Tài sản/tình huống | Điểm cần xem | Lựa chọn định hướng | Điều cần làm tiếp |
| --- | --- | --- | --- |
| Giáo trình đã xuất bản | Bản được phê duyệt, metadata và lịch sử chỉnh sửa | Có thể đề xuất `PUBLIC` | Kiểm tra file cuối và kênh phát hành |
| Bản nháp đề kiểm tra | Chưa công bố, tác động nếu lộ trước kỳ | `INTERNAL` hoặc mức bảo vệ cao hơn theo chính sách | Chỉ nhóm biên soạn, rà soát khi phát hành |
| Bảng điểm học viên | Điểm, email, mã học viên, nhận xét | `CONFIDENTIAL` với tag liên quan | Quyền theo lớp/người phụ trách, bảo vệ integrity |
| Ảnh giấy tờ xác minh | Dữ liệu định danh nhạy cảm | Xem xét `RESTRICTED` | Chỉ luồng xác minh được phê duyệt và retention riêng |
| Log đăng nhập | Có thể chứa IP, ID, token hoặc lỗi | Chưa thể phân loại chỉ theo tên “log” | Bỏ secret, giảm thông tin và giới hạn người xem |
| ZIP không đọc được | Có thể chứa nhiều file hoặc dữ liệu không biết | `NEEDS_REVIEW` với quyền hạn chế | Không tự công bố hoặc hạ nhãn |
| Báo cáo tỷ lệ hoàn thành | Dữ liệu có thể tổng hợp theo nhóm | Đánh giá lại bản xuất sau tổng hợp | Kiểm tra nhóm nhỏ, suy luận và accuracy |
| Tệp export phục vụ đối soát | Bản sao tạm từ hệ thống nguồn | Nhãn theo nội dung thực tế | Chỉ giữ trường cần, TTL và đường xóa |
| Dữ liệu phát triển/test | Có thể là bản copy production | Không tự hạ nhãn vì ở môi trường test | Ưu tiên synthetic; xử lý bản sao thật theo chính sách |
| File hợp đồng đối tác | Nghĩa vụ bảo mật và điều khoản chia sẻ | Theo taxonomy và hợp đồng áp dụng | Xác định bên nhận, mục đích, thời hạn |
| Screenshot hỗ trợ | Có thể lộ email, token, màn hình cá nhân | Phân loại sau xem ảnh và metadata | Che/redact phần không cần trước chia sẻ |
| Bản sao tài liệu từ folder khác | Giữ nội dung và nghĩa vụ nguồn | Không tự giảm nhãn theo vị trí mới | Kiểm tra ACL/link và nhãn của bản mới |

Các nhãn trong bảng là **hướng dẫn khởi đầu**, không thay thế kiểm tra nội dung, hợp đồng và quy định áp dụng.

### 7.2. Tài liệu hỗn hợp và “nhãn cao nhất”

Nếu một file có cả phần công khai và một trang chứa danh sách số điện thoại học viên, người dùng không nên chọn `PUBLIC` chỉ vì **phần lớn nội dung** không nhạy cảm. Khi không thể áp quyền riêng từng phần, file gốc phải được bảo vệ tương xứng với thành phần cần bảo vệ.

Để chia sẻ phần công khai:

1. Tạo **bản mới** chỉ chứa nội dung cần.
2. Redact hoặc loại thực sự phần nhạy cảm.
3. Kiểm tra comment, sheet ẩn, attachment, metadata, text layer.
4. Gắn nhãn **bản mới** theo nội dung và mục đích.
5. Giữ bản gốc và nhãn gốc trong vùng phù hợp.

Không tự hạ nhãn toàn bộ nguồn sau khi tạo một bản rút gọn.

### 7.3. Dữ liệu đã pseudonymize hoặc masked

Một bảng thay email bằng `learner_id` vẫn có thể liên kết với người học. Masking một số chữ số chỉ giúp giới hạn **thông tin người nhận nhìn thấy**, không nhất thiết khiến dữ liệu hoàn toàn vô danh.

Hướng dẫn nên nêu rõ: “Nếu một người hoặc hệ thống khác vẫn có thể liên kết mã này với người thật, hãy tiếp tục đánh giá như dữ liệu có thể nhận diện và chia sẻ theo mục đích.” Không coi các từ “hashed”, “masked”, “tokenized” là bảo đảm có thể công khai.

### 7.4. Tài liệu chứa bí mật xác thực

Token, mật khẩu, recovery code, khóa bí mật hoặc bearer credential trong file/log đòi hỏi kiểm soát đặc biệt. **Không yêu cầu người dùng dán giá trị bí mật vào form phân loại hoặc ticket hỗ trợ**.

Nếu phát hiện bí mật đã bị lưu hoặc chia sẻ sai nơi:

- Giới hạn thêm việc phát tán.
- Báo đội có trách nhiệm theo quy trình ứng phó.
- Đánh giá thu hồi/rotation credential nếu có nguy cơ lộ.
- Xử lý log, bản sao, history và nơi nhận liên quan.

Gắn nhãn `RESTRICTED` không tự khắc phục credential đã bị lộ.

## 8. Tương tác giữa gợi ý tự động và phân loại thủ công

### 8.1. Model gợi ý, người dùng xác nhận và policy thực thi

Một hệ thống có thể gợi ý:

```json
{
  "objectId": "OBJ-741",
  "suggestedLabel": "CONFIDENTIAL",
  "reasonCategories": ["personal_data", "assessment_result"],
  "modelVersion": "classification-model-v3",
  "scoreType": "raw_model_score",
  "score": 0.87,
  "scanStatus": "PARTIAL",
  "reviewState": "NEEDS_REVIEW"
}
```

Vì `scanStatus=PARTIAL`, giao diện cần báo rằng hệ thống chưa đọc hết. **`score=0.87` không được mô tả là “87% chắc chắn file an toàn”**, nhất là khi `scoreType` là điểm mô hình chưa được hiệu chuẩn.

### 8.2. Không hiển thị độ tự tin giả

Các câu cần tránh:

- “AI chắc chắn đây là PUBLIC.”
- “No personal data found” trong khi OCR lỗi.
- “Nhấn xác nhận để bỏ qua bảo vệ” khi người dùng không có quyền hạ nhãn.

Cách giải thích phù hợp:

> “Hệ thống tìm thấy dấu hiệu dữ liệu cá nhân ở phần nội dung đã kiểm tra. Một số trang chưa đọc được. Chúng tôi đề xuất giữ quyền hạn chế và yêu cầu chủ sở hữu xác nhận nhãn.”

Thông tin hiển thị cho người **không có quyền xem nội dung** nên ở mức khái quát, tránh dùng chính cảnh báo để tiết lộ chuỗi mật khẩu, số giấy tờ hoặc tên người khác.

### 8.3. Xử lý bất đồng giữa người dùng và detector

Không bắt người dùng chấp nhận mọi dự đoán của model. Cho phép phản hồi có cấu trúc:

| Tình huống | Hành động |
| --- | --- |
| Detector gắn nhãn cao cho dữ liệu tổng hợp đã phê duyệt | Người dùng gửi yêu cầu review, nêu phép biến đổi và tài liệu chứng minh |
| Người dùng chọn PUBLIC nhưng detector tìm tín hiệu PII | Hạn chế tạm theo policy, chuyển owner/steward xác minh |
| Người dùng chọn CONFIDENTIAL vì tệp quá nhạy cảm nhưng detector không phát hiện | Không tự hạ nhãn; ghi nhận bằng chứng và cải thiện detection |
| Detector không đọc được ZIP | Giữ trạng thái chưa xác minh, dùng luồng đánh giá an toàn |
| Owner và chính sách khác nhau | Giải quyết qua người có thẩm quyền, không để client quyết định thắng |

Feedback phục vụ cải thiện mô hình chỉ nên lưu dữ liệu tối thiểu, có mục đích và retention riêng. Không dùng phản hồi của một người như bằng chứng model chắc chắn sai/đúng trong mọi trường hợp.

## 9. Thiết kế UX giúp người dùng giảm lỗi

### 9.1. Progressive disclosure

Đối với thao tác thường ngày, trình bày trước **câu ngắn và ví dụ sát nghiệp vụ**. Chỉ mở thêm định nghĩa chi tiết, ví dụ ngoại lệ và chính sách pháp lý khi người dùng yêu cầu hoặc hệ thống xác định tình huống rủi ro cao.

Ví dụ quy trình upload tài liệu môn học có thể mặc định xử lý như dữ liệu học tập nội bộ/được phân quyền; chỉ yêu cầu giảng viên quyết định phát hành công khai khi họ thật sự chọn “Xuất bản tài liệu”.

### 9.2. Default không được đánh lừa

Một giá trị mặc định có thể giảm tải thao tác nhưng phải dựa vào **ngữ cảnh có căn cứ**:

- Bài nộp của học viên: không mặc định `PUBLIC`.
- Bản nháp giáo trình: không mặc định đã công bố.
- File trong vùng xác minh: mặc định quyền hạn chế cho đến khi có đánh giá.
- Tài liệu mới từ nguồn không biết: trạng thái chưa xác minh và chính sách phù hợp.

Đừng để người dùng bấm “Tiếp tục” bỏ qua một nhãn mặc định quá thấp mà không biết hệ quả. Với hành động rủi ro lớn, nên có kiểm tra thực thi độc lập.

### 9.3. Ngôn ngữ dễ hiểu và có ví dụ phản chứng

Định nghĩa “dữ liệu mật” nên kèm **ví dụ có** và **ví dụ không** theo công việc:

| Câu hỏi | Có thể liên quan | Không tự đủ làm căn cứ |
| --- | --- | --- |
| “Có dữ liệu cá nhân không?” | Email người học, điểm theo cá nhân, ảnh giấy tờ | Chỉ vì có ký tự `@` trong chuỗi giả |
| “Tài liệu đã được phép công bố chưa?” | Có phiên bản cuối và quyết định duyệt | Chỉ vì file nằm trong folder `Public` |
| “Tệp là dữ liệu kiểm thử chứ?” | Dữ liệu tổng hợp do đội test tạo và xác minh | Chỉ vì folder tên `test` |
| “Dữ liệu đã vô danh chưa?” | Có đánh giá khả năng nhận diện và ghép nối phù hợp | Chỉ vì đã thay email bằng một mã |

Những ví dụ phản chứng giúp giảm việc người dùng suy luận theo tên file, vị trí hoặc biểu tượng khóa.

### 9.4. Khả năng tiếp cận và bản địa hóa

Hướng dẫn cần:

- Không chỉ dùng màu sắc: `RESTRICTED` không thể chỉ thể hiện bằng nền đỏ.
- Có văn bản mô tả cho screen reader, focus order hợp lý và thông điệp lỗi rõ.
- Dùng thuật ngữ nhất quán tiếng Việt và, nếu cần, giải thích tên nhãn tiếng Anh.
- Tránh nội dung chỉ xuất hiện khi hover trên thiết bị cảm ứng.
- Không thiết kế nút mặc định gây chấp thuận nhầm khi dùng bàn phím.
- Có phiên bản ngắn cho mobile và đường dẫn tới hướng dẫn đầy đủ.
- Kiểm tra bản dịch với người làm nghiệp vụ, không máy dịch nhãn gây hiểu sai.

Tính dễ dùng quan trọng với integrity của nhãn: một menu khó đọc hoặc thông báo chỉ bằng màu có thể khiến người dùng phân loại sai.

### 9.5. Tránh “cảnh báo mệt mỏi”

Nếu mọi lần người dùng mở tài liệu đều phải nhấn “I understand”, họ có thể bỏ qua cảnh báo ngay cả khi có trường hợp nguy hiểm.

Ưu tiên **cảnh báo theo sự kiện có rủi ro** như lần đầu chia sẻ dữ liệu cá nhân ra ngoài, hạ nhãn hoặc mở liên kết công khai. Giới hạn việc lặp thông báo không làm thay đổi quyết định, nhưng giữ quyền kiểm soát ở nơi cần thiết.

## 10. Quy trình review và trách nhiệm khi cần hỗ trợ

### 10.1. Luồng xử lý tình huống mơ hồ

```mermaid
flowchart TD
    A["Người dùng không chắc nhãn / detector mâu thuẫn"] --> B["Lưu tài sản với quyền tạm phù hợp"]
    B --> C["Gửi yêu cầu với object ID, purpose, người nhận"]
    C --> D["Owner/steward kiểm tra nội dung và nguồn"]
    D --> E{"Có đủ căn cứ xác nhận?"}
    E -->|"Không"| F["Yêu cầu bổ sung / đánh giá chuyên trách"]
    F --> D
    E -->|"Có"| G{"Có yêu cầu chia sẻ, hạ nhãn hoặc ngoại lệ?"}
    G -->|"Có"| H["Phê duyệt theo thẩm quyền và quy tắc"]
    G -->|"Không"| I["Xác nhận nhãn và cập nhật catalog"]
    H --> I
    I --> J["Kiểm tra effective permissions và retention"]
    J --> K["Thông báo kết quả, lưu bằng chứng, đóng review"]
```

Luồng review không chỉ dừng ở việc owner chọn một nhãn. **Quyền thực tế, link, người nhận và trạng thái bản sao** phải khớp quyết định.

### 10.2. Vai trò và quyền hạn

| Vai trò | Có thể làm | Không được mặc định làm |
| --- | --- | --- |
| Người tạo tệp | Đề xuất nhãn, khai báo mục đích và loại dữ liệu | Tự cấp phép công bố dữ liệu cá nhân hoặc hạ nhãn bất kể chính sách |
| Owner dữ liệu | Xác minh nội dung, nhu cầu và nhóm người nhận | Bỏ qua mọi nghĩa vụ hợp đồng/pháp luật |
| Data steward | Hỗ trợ taxonomy, giải quyết mâu thuẫn và chất lượng nhãn | Tự cấp quyền truy cập ngoài trách nhiệm |
| Security/privacy/legal theo phạm vi | Đánh giá tình huống rủi ro cao hoặc căn cứ liên quan | Thay thế toàn bộ quyết định nghiệp vụ của owner |
| Platform administrator | Cấu hình kỹ thuật theo quyết định được phép | Gắn nhãn thấp chỉ để giải quyết lỗi permission |
| Reviewer độc lập | Đối chiếu quyết định với chính sách/bằng chứng | Dùng bản sao dữ liệu cho mục đích khác |

Một tổ chức nhỏ có thể gộp một số vai trò theo quy chế, nhưng phải duy trì phê duyệt và kiểm tra độc lập **tương xứng với mức rủi ro**.

### 10.3. Ngoại lệ phải được giải trình

Đôi khi người dùng muốn chia sẻ file `CONFIDENTIAL` với một đối tác xác minh. Điều này không tự sai nếu có mục đích và điều kiện phù hợp, nhưng phải được **đánh giá phạm vi và người nhận cụ thể**. Hướng dẫn yêu cầu:

1. Nêu dữ liệu nào và công việc gì cần làm.
2. Chỉ rõ người nhận, hành động cần (xem/tải/sửa) và hạn.
3. Giải thích vì sao không thể dùng bản đã tổng hợp hoặc redacted.
4. Xác định owner và người đánh giá rủi ro khi phù hợp.
5. Lưu quyết định, cơ chế thực thi và mốc thu hồi.
6. Kiểm tra bản xuất, link, quyền và trạng thái đóng sau khi kết thúc.

Phiếu “exception approved” **không tự thay thế căn cứ xử lý và nghĩa vụ áp dụng**. Không hạ nhãn nguồn chỉ để cấp phép cho một trường hợp đặc biệt; có thể tạo bản được giới hạn và cấp quyền riêng theo quy trình.

### 10.4. Thời hạn cho review

Nên công bố mức ưu tiên theo **tác động và tính khẩn cấp**, ví dụ: có nguy cơ public nhầm dữ liệu định danh được xử lý sớm hơn tranh luận cách đặt nhãn cho một tài liệu nháp ít rủi ro. Không cần đặt SLA số giờ tùy tiện trong nội dung hướng dẫn nếu tổ chức chưa thống nhất quy trình.

Thông báo trạng thái nên cho biết ai đang chịu trách nhiệm và người dùng có thể làm gì **an toàn trong lúc chờ**, tránh thúc đẩy họ chuyển file ra kênh khác để hoàn thành công việc.

## 11. Hướng dẫn không được tạo thêm dữ liệu nhạy cảm

### 11.1. Form giải trình không được yêu cầu dán nguyên dữ liệu

Một biểu mẫu review nên cần:

- Object ID, phiên bản, kho lưu.
- Mục đích xử lý, loại dữ liệu, đề xuất nhãn.
- Nhóm/bên nhận và thao tác cần.
- Lý do chưa chắc chắn hoặc yêu cầu hạ nhãn.
- Tham chiếu tới bằng chứng trong vùng có quyền.

Không cần yêu cầu dán **mật khẩu, token, toàn bộ số giấy tờ, email của tất cả học viên hoặc nội dung hồ sơ nguyên bản** vào phần mô tả ticket. Các tệp đính kèm của ticket cũng phải được phân loại, bảo vệ và có retention.

### 11.2. Log và telemetry của hướng dẫn

Để cải thiện UX, hệ thống có thể đo số lần người dùng chọn nhãn, nhận cảnh báo, mở hướng dẫn hoặc gửi review. Nhưng không mặc định ghi lại mọi thao tác, nội dung file và toàn bộ giá trị người dùng nhập.

Ví dụ metadata tối thiểu:

```json
{
  "event": "classification_guidance_used",
  "guidanceVersion": "manual-label-guide-v2",
  "workflow": "external_share",
  "objectRef": "OBJ-741",
  "oldLabel": "INTERNAL",
  "requestedLabel": "PUBLIC",
  "outcome": "REVIEW_REQUIRED",
  "reviewRef": "REV-2026-18"
}
```

Mặc dù không chứa payload, `objectRef`, review ID hoặc hành vi chia sẻ vẫn có thể liên kết tới cá nhân. Phải phân quyền log, giới hạn retention và bảo vệ integrity của quyết định.

### 11.3. Tài liệu đào tạo và ảnh chụp màn hình

Ví dụ hướng dẫn nên dùng tên, địa chỉ, bảng điểm **giả lập**, không phải ảnh chụp từ production có thông tin người thật. Khi cập nhật bài viết trợ giúp, kiểm tra screenshot không chứa token phiên, tên học viên hoặc URL truy cập nhạy cảm.

Việc giảng dạy phân loại phải tự tuân thủ **data minimization**; không sao chép hồ sơ người dùng thật sang kho wiki để làm ví dụ.

## 12. Hướng dẫn về bản sao, phiên bản và dữ liệu dẫn xuất

### 12.1. “Đã gắn nhãn nguồn” không có nghĩa bản sao an toàn

Khi một file được:

- Copy sang folder khác.
- Tải xuống rồi gửi qua email.
- Xuất thành CSV, PDF hoặc ảnh.
- Tạo preview, search index, OCR text hoặc embedding.
- Đồng bộ sang thiết bị cá nhân.
- Đưa vào backup hoặc test.

Người dùng cần biết **bản sao hoặc object mới có thể cần được phân loại và kiểm soát riêng**. Một bản export có thể chứa ít dữ liệu hơn, nhiều dữ liệu hơn (do ghép nguồn), hoặc bị mất tag so với bản gốc.

### 12.2. Hướng dẫn trước khi tạo bản sao

Gợi ý ngắn trong UI:

> “Bạn sắp tạo một bản sao. Hãy xác nhận mục đích, người nhận và các trường cần thiết. Nhãn của bản nguồn không thay thế việc kiểm tra nội dung và quyền ở vị trí mới.”

Với file `RESTRICTED`, có thể yêu cầu quy trình được phê duyệt hoặc chặn loại bản sao/người nhận không phù hợp. Người dùng không thể tự xác minh hết các bản cache/index; hệ thống và nhóm vận hành cần kiểm soát bổ sung.

### 12.3. Kiểm soát version

Một bản giáo trình `PUBLIC` đã được duyệt có thể có bản chỉnh sửa mới chèn kết quả học viên vào phụ lục. Không được dùng **phê duyệt của version trước** để tự công bố version mới mà không đánh giá nội dung.

Hướng dẫn cần chỉ rõ: “Mỗi khi thay đổi nội dung hoặc mục đích làm ảnh hưởng nhãn, hãy yêu cầu phân loại lại.” Trong hệ thống có versioning, quyết định nên liên kết với object/version, không chỉ tên file.

### 12.4. Nhắc người dùng về dữ liệu không nhìn thấy

Tại thời điểm export:

| Định dạng | Nơi cần kiểm tra |
| --- | --- |
| Word | Comment, track changes, author, nội dung ẩn |
| Excel | Sheet ẩn, công thức, pivot cache, named range, external link |
| PDF | Text layer, attachment, form data, metadata |
| Slide | Speaker notes, object nhúng, phần nằm ngoài vùng trình chiếu |
| Ảnh/video | EXIF, tọa độ, thumbnail, phụ đề, âm thanh nền |
| ZIP | File con, đường dẫn, nhiều phiên bản và dữ liệu không thể đọc |
| Log/export | Token, URL ký sẵn, ID cá nhân, payload lỗi |

Không thể rà soát thủ công mọi tệp lớn trong thực tế; đó là lý do cần phối hợp **hướng dẫn người dùng, công cụ quét và điểm thực thi**.

## 13. Hướng dẫn về retention và xóa theo mục đích

### 13.1. Phân biệt “file nhạy cảm” với “file phải giữ lâu”

Mức `RESTRICTED` không đồng nghĩa phải giữ vô hạn, cũng không đồng nghĩa phải xóa ngay. Thời hạn phụ thuộc:

- Mục đích nghiệp vụ hiện tại.
- Sự kiện bắt đầu tính hạn: đóng yêu cầu, hoàn thành kỳ học, kết thúc giao dịch...
- Nghĩa vụ hoặc hợp đồng liên quan.
- Ngoại lệ được phê duyệt có phạm vi.
- Quy trình xử lý backup, bản sao và dữ liệu dẫn xuất.

**Hướng dẫn người dùng:** “Nếu không biết thời hạn lưu, chọn chính sách đã được phê duyệt cho loại dữ liệu hoặc yêu cầu owner xác nhận. Không tự đặt ‘giữ mãi để phòng khi cần’.”

### 13.2. Kịch bản xóa bản export tạm

Một nhóm học vụ tạo `scores-for-review.csv` để đối soát trong một đợt học:

1. Chọn nhãn theo nội dung và giới hạn người nhận.
2. Khai báo mục đích `assessment_reconciliation` và sự kiện kết thúc đợt đối soát.
3. Chỉ xuất các cột cần thiết.
4. Khi hoàn tất, thu hồi link và xử lý file theo retention policy.
5. Kiểm tra nơi bản sao có thể còn: email, folder đồng bộ, bản tải, trash, version, search index và backup.
6. Lưu trạng thái thực tế; nếu có hạn xử lý riêng cho backup, mô tả đúng điều đó.

Việc dán nhãn `CONFIDENTIAL` không tự xóa file khi hết mục đích nếu lifecycle policy và quy trình không được thực thi.

### 13.3. Khi có yêu cầu xóa hoặc giữ hợp lệ

Người dùng không nên tự giải thích nghĩa vụ pháp lý bằng lựa chọn “Delete all now” hoặc “Legal hold forever”. Cần có quy trình xác định dữ liệu cụ thể, căn cứ, người duyệt, thời hạn/mốc review và việc xử lý bản sao.

Trong giao diện, thông báo có thể là:

> “Yêu cầu xóa đang được kiểm tra theo loại dữ liệu và chính sách lưu giữ. Các tệp đủ điều kiện sẽ được xử lý; dữ liệu còn phải giữ theo nghĩa vụ được quản lý riêng và có mốc rà soát.”

Không tuyên bố quyền đã được đáp ứng hoàn toàn khi tệp hoặc phiên bản còn nằm trong vùng khác ngoài phạm vi đã kiểm tra.

## 14. Bộ tài liệu hướng dẫn nhiều tầng

### 14.1. Tầng 1 — In-product tips

Đặt bên cạnh lựa chọn nhãn hoặc hành động chia sẻ. Nội dung:

- Một câu định nghĩa.
- Một ví dụ sát nhiệm vụ.
- Hành động được phép hoặc cần phê duyệt.
- Link “Tôi chưa chắc”.

Tầng này phục vụ **quyết định tức thời**.

### 14.2. Tầng 2 — Quick reference

Một trang hướng dẫn ngắn, có bảng nhận diện và sơ đồ câu hỏi. Phù hợp cho giảng viên, nhân viên hỗ trợ, nhóm vận hành nội dung hoặc người thường xuyên export dữ liệu.

Nên trình bày:

| Tôi đang xử lý… | Kiểm tra nhanh | Tiếp theo |
| --- | --- | --- |
| Tài liệu đã công bố | Đúng version, không còn dữ liệu ẩn? | Theo quy trình phát hành `PUBLIC` |
| Hồ sơ học viên | Có thông tin theo từng người? | Giữ quyền hạn chế, chia sẻ theo nhiệm vụ |
| Bằng chứng xác minh | Có giấy tờ hoặc dữ liệu đặc biệt nhạy cảm? | Chuyển luồng bảo vệ cao và owner review |
| Báo cáo thống kê | Có nhóm quá nhỏ hoặc khóa liên kết? | Đánh giá suy luận và độ chính xác |
| Log/test/export | Có PII hoặc secret chưa loại? | Giảm nội dung, kiểm tra người nhận và retention |
| Không đọc/kiểm tra được | Nội dung bị mã hóa, lỗi quét? | `NEEDS_REVIEW`; không phát hành rộng |

### 14.3. Tầng 3 — Playbook cho data owner/reviewer

Tài liệu sâu hơn gồm:

1. Taxonomy, định nghĩa chính thức và ví dụ ngoại lệ.
2. Ma trận nhãn–quyền–ngữ cảnh–bên nhận.
3. Hướng dẫn phân loại tài liệu hỗn hợp, tính riêng tư và tác động integrity.
4. Quy trình phê duyệt phát hành/hạ nhãn.
5. Retention, xóa, hold và cách xem lineage.
6. Audit, nguồn bằng chứng, xử lý mâu thuẫn và sự cố.
7. Lịch review và cách cập nhật tài liệu hướng dẫn.

### 14.4. Tầng 4 — Hỗ trợ và đào tạo

Người hỗ trợ cần câu hỏi ngắn để chẩn đoán, ví dụ:

- “Bạn đang tạo bản mới hay gửi lại bản đã được phê duyệt?”
- “Tệp có dữ liệu của một cá nhân hay chỉ số liệu tổng hợp?”
- “Người nhận cần xem, sửa hay tải?”
- “Có phiên bản, comment hoặc sheet ẩn chưa kiểm tra?”
- “Bạn có thể gửi tham chiếu file thay vì gửi file gốc qua ticket không?”

Khi chưa chắc chắn, support phải **điều phối tới người có thẩm quyền** và không đưa ra lời khuyên “chọn nhãn thấp hơn để tiếp tục”.

## 15. Mẫu hướng dẫn có cấu trúc cho sản phẩm

### 15.1. File cấu hình hướng dẫn

```yaml
manual_classification_guidance:
  version: manual-label-guide-v2
  language: vi
  taxonomy_ref: data-classification-policy-v3
  owner: data-governance
  labels:
    PUBLIC:
      short_description: Duoc phe duyet cong bo
      example_key: published_course_material
      requires_publication_approval: true
    INTERNAL:
      short_description: Chi su dung trong pham vi noi bo duoc giao nhiem vu
      example_key: curriculum_draft
      external_share: review_required
    CONFIDENTIAL:
      short_description: Du lieu ca nhan hoac nghiep vu can gioi han
      example_key: learner_assessment_records
      public_link: denied
    RESTRICTED:
      short_description: Du lieu co tac dong nghiem trong neu bi lo hoac sua
      example_key: identity_verification_document
      public_link: denied
      external_share: special_review
  unknown_content:
    action: needs_review_with_restricted_access
  triggers:
    - upload_new_object
    - content_version_changed
    - classification_downgrade_requested
    - external_share_requested
    - purpose_changed
    - retention_due
  review_route: approved_data_steward_workflow
```

Đây là cấu hình **minh họa về nội dung và hành vi mong muốn**, không phải schema hệ thống có thể tự thực thi. Các chuỗi như `public_link: denied` phải được ánh xạ đến policy thật trên API, storage và link sharing. Không đặt bí mật, email cá nhân hoặc nội dung tệp vào file cấu hình.

### 15.2. Hợp đồng dữ liệu giữa UI và backend

Một request đề xuất nhãn:

```json
{
  "objectId": "OBJ-741",
  "objectVersion": "v3",
  "proposedLabel": "CONFIDENTIAL",
  "categoryTags": ["personal_data", "assessment_result"],
  "purposeId": "course_assessment",
  "reviewRequested": false
}
```

Backend **không được tin toàn bộ request như một quyết định được phê duyệt**. Danh tính người gọi, quyền sửa nhãn, nguồn taxonomy, trạng thái nội dung, thay đổi version và policy phải được kiểm tra ở phía đáng tin.

Response có thể dùng dạng:

```json
{
  "objectId": "OBJ-741",
  "state": "REVIEW_REQUIRED",
  "effectiveProtection": "RESTRICTED_PENDING_REVIEW",
  "reasonCode": "LABEL_CONFLICT_WITH_CONTENT",
  "guidanceKey": "request-owner-review",
  "reviewReference": "REV-2026-18",
  "permittedActions": ["VIEW_WITH_AUTHORIZATION"]
}
```

Các định danh chỉ minh họa. UI cần dùng `guidanceKey` để hiển thị nội dung theo ngôn ngữ phù hợp. `permittedActions` phản ánh quyết định policy đã kiểm tra, **không để client tự thêm quyền**.

### 15.3. Pseudocode cho luồng hướng dẫn

```text
function guideClassification(actor, object, request):
    assertAuthenticated(actor)
    if not canProposeLabel(actor, object):
        return DENY

    if object.version != request.objectVersion:
        return RECLASSIFICATION_REQUIRED

    evidence = loadAuthorizedEvidenceSummary(object)
    policy = loadCurrentClassificationPolicy()

    if evidence.scanCoverageIncomplete:
        return GUIDANCE(
            state="NEEDS_REVIEW",
            protection="RESTRICT",
            messageKey="unverified-content"
        )

    if conflictsWithVerifiedSensitiveData(request.proposedLabel, evidence):
        return GUIDANCE(
            state="NEEDS_REVIEW",
            protection="RESTRICT",
            messageKey="label-conflict"
        )

    if isDowngrade(request.proposedLabel, object.verifiedLabel):
        return REQUIRE_APPROVAL(
            messageKey="downgrade-requires-evidence"
        )

    decision = policy.evaluate(
        actor=actor,
        object=object,
        proposedLabel=request.proposedLabel,
        purpose=request.purposeId
    )
    return decision.withGuidanceKeys()
```

Pseudocode minh họa **kiểm tra nhãn và hành động ở backend**. Triển khai thật cần xử lý thay đổi đồng thời, nhóm người nhận, phiên bản policy, các trạng thái lỗi, quyền chia sẻ riêng và audit. Không nên có nhánh “nếu không thể đọc policy thì cho phép public”.

## 16. Đo hiệu quả hướng dẫn

### 16.1. Đừng chỉ đếm người hoàn thành biểu mẫu

Hệ thống có thể có tỷ lệ hoàn thành chọn nhãn 100% vì chỉ bắt buộc chọn một giá trị, nhưng nhiều người chọn mặc định sai. Cần đo **chất lượng kết quả**:

| Chỉ số | Cách sử dụng | Rủi ro diễn giải sai |
| --- | --- | --- |
| Tỷ lệ nhãn được reviewer xác nhận | Đo mức tương đồng với đánh giá có thẩm quyền | Reviewer cũng có thể sai |
| Tỷ lệ hạ nhãn bị bác bỏ | Phát hiện hiểu sai điều kiện hạ bảo vệ | Nhiều review nghiêm ngặt có thể làm tỷ lệ tăng |
| Số object nhạy cảm có link public | Đo lỗi có hậu quả cao | Không có log không chứng minh không có link |
| Số trường hợp `NEEDS_REVIEW` | Đo tính không chắc chắn và khả năng người dùng biết hỏi | Tăng có thể là dấu hiệu tốt khi trước đó người dùng đoán |
| Thời gian hoàn tất phân loại hợp lệ | Đo khả năng sử dụng | Nhanh hơn không luôn tốt nếu sai |
| Số bản export được giảm trường trước chia sẻ | Đo thực hành minimization | Chỉ giảm số cột chưa chắc đúng ngữ cảnh |
| Tỷ lệ người dùng hiểu đúng ví dụ khó | Kiểm tra chất lượng hướng dẫn | Cần bài test theo vai trò |
| Tỷ lệ quyền/link được sửa sau review | Đo tác động tới enforcement | Đóng ticket không đủ chứng minh quyền đã đổi |
| Số phản hồi “không rõ vì sao bị chặn” | Cải thiện thông điệp và lối hỗ trợ | Có thể bị ảnh hưởng bởi mức phản hồi |
| Tỷ lệ cập nhật hướng dẫn khi taxonomy đổi | Kiểm soát nội dung lỗi thời | Cập nhật version không bảo đảm đúng nội dung |

### 16.2. Chọn mẫu kiểm tra cả nhãn thấp

Nếu chỉ xem các file được gắn `RESTRICTED`, ta sẽ không phát hiện nhiều **false negative**: file nhạy cảm đã bị gắn `PUBLIC` hoặc `INTERNAL`.

Nên lấy mẫu theo:

- Nhãn được chọn, đặc biệt nhãn thấp.
- Nguồn upload, người dùng, vai trò, đơn vị.
- Định dạng: PDF text, scan, Excel có sheet ẩn, ZIP.
- Mục đích: phát hành, báo cáo, hỗ trợ, đối tác.
- Các thao tác thay đổi quyền hoặc chia sẻ ngoài.
- Trường hợp detector và người dùng bất đồng.

Lấy mẫu phải được thực hiện trong phạm vi quyền, không tạo kho bản sao chứa toàn bộ hồ sơ nhạy cảm chỉ để kiểm tra.

### 16.3. Nghiên cứu khả năng sử dụng

Cho người thuộc đúng vai trò làm các nhiệm vụ mô phỏng:

1. Phân loại bảng điểm.
2. Phát hành giáo trình có comment ẩn.
3. Chia sẻ tài liệu cho nhà kiểm định bên ngoài.
4. Xử lý một file ZIP không đọc được.
5. Tạo báo cáo tổng hợp từ dữ liệu theo từng người.
6. Hạ nhãn sau redaction.

Quan sát **người dùng giải thích quyết định thế nào**, họ có biết chọn “Cần rà soát” không, và có thể hoàn thành nhiệm vụ đúng quy trình không. Tránh chỉ hỏi “Bạn có thích màn hình này không?”.

### 16.4. Vòng phản hồi sửa hướng dẫn

```mermaid
flowchart LR
    A["Tình huống thực tế / bài test"] --> B["Lựa chọn của người dùng"]
    B --> C["Kết quả quyền và review"]
    C --> D["Phân tích nhầm lẫn, lỗi nghiêm trọng"]
    D --> E["Sửa ví dụ, microcopy, decision tree"]
    E --> F["Kiểm chứng với người dùng và policy owner"]
    F --> G["Phát hành hướng dẫn có version"]
    G --> A
```

Khi một lỗi lặp lại, đừng chỉ kết luận “người dùng phải được đào tạo thêm”. Có thể cần **đổi thiết kế workflow**, như tự phân loại bài nộp theo ngữ cảnh và ngăn API tạo link public mà không có phê duyệt.

## 17. Case study: hướng dẫn giảng viên, hỗ trợ và nhà kiểm định

### 17.1. Bối cảnh

Một học viện vận hành:

- Kho bài giảng và đề thi.
- Kho bài nộp, bảng điểm và kết quả chứng chỉ.
- Kho hỗ trợ lỗi upload.
- Công cụ export báo cáo.
- Tài khoản cộng tác viên bên ngoài được cấp quyền theo dự án.

Các nhóm hay gặp vấn đề:

| Nhóm người dùng | Thói quen gây rủi ro |
| --- | --- |
| Giảng viên | Chọn `INTERNAL` cho bảng điểm vì nghĩ “chỉ dùng ở trường” |
| Hỗ trợ | Gửi nguyên file log qua ticket để chẩn đoán lỗi |
| Nhóm nội dung | Đổi một bản nháp thành `PUBLIC` mà chưa loại comment |
| Nhân viên phân tích | Export toàn bộ dữ liệu học viên để làm biểu đồ tỷ lệ hoàn thành |
| Quản lý đối tác | Gửi link cả folder cho nhà kiểm định thay vì gói tối thiểu |

Không nên giải quyết chỉ bằng một poster “Đừng chia sẻ dữ liệu nhạy cảm”. Cần thay hướng dẫn ngay **điểm quyết định**.

### 17.2. Thiết kế trải nghiệm tải bảng điểm

Khi giảng viên tải `Scores_2026.xlsx`:

1. Form hỏi loại tài liệu: `Bảng điểm`, `Giáo trình`, `Khác`.
2. Nếu chọn bảng điểm, hệ thống đề xuất tag `assessment_result`, mức bảo vệ phù hợp và phạm vi lớp.
3. Hiển thị: “Bảng điểm từng người thường là dữ liệu cá nhân. Chỉ giảng viên phụ trách và người được ủy quyền có thể xem.”
4. Nếu scanner tìm email hoặc sheet ẩn, cho biết loại phát hiện và yêu cầu kiểm tra mà **không hiển thị dữ liệu người khác cho người thiếu quyền**.
5. Backend kiểm tra course assignment và policy; không tin `classification` do client gửi như một lệnh cấp quyền.
6. Khi muốn chia sẻ ngoài, hệ thống đề xuất tạo **bản số liệu tổng hợp** thay vì cấp quyền vào toàn bảng.

Đây là kết hợp **hướng dẫn + mặc định đúng ngữ cảnh + giới hạn kỹ thuật**.

### 17.3. Thiết kế trải nghiệm hỗ trợ lỗi

Nhân viên hỗ trợ tải log thất bại từ hệ thống để xem nguyên nhân. UI cảnh báo:

> “Log có thể chứa đường dẫn, định danh người dùng hoặc credential. Không dán token, password hoặc nội dung hồ sơ vào ticket. Hãy dùng bản log đã lọc và chỉ gửi request ID, mã lỗi, thời gian, service.”

Nếu cần dữ liệu gốc để điều tra, chuyển tới môi trường điều tra có quyền, người chịu trách nhiệm và retention theo chính sách. Dùng nhãn cao không tự giải quyết vấn đề **thu thập quá mức vào log**.

### 17.4. Thiết kế trải nghiệm xuất bản giáo trình

Nhóm nội dung muốn phát hành `IntroductionToSpringAI.pdf`:

- Trạng thái ban đầu `INTERNAL/DRAFT`.
- UI hỏi đã được owner duyệt công bố chưa, file có phiên bản cuối không.
- Hệ thống kiểm tra comment, metadata, tài liệu đính kèm và các lớp nội dung được hỗ trợ.
- Nếu phát hiện vùng không đọc được, chuyển review thay vì tự công bố.
- Khi duyệt, tạo bản `PUBLIC` từ **version đã xác minh**, giữ quyền sửa chỉ cho nhóm phát hành.
- Nếu bản PDF được chỉnh sửa sau đó, cần xác minh lại theo quy trình.

Việc công bố tài liệu có thể cần quyền truy cập rộng nhưng **quyền chỉnh sửa vẫn phải hạn chế** để bảo vệ tính toàn vẹn nội dung.

### 17.5. Thiết kế trải nghiệm nhà kiểm định ngoài tổ chức

Nhà kiểm định cần báo cáo tỷ lệ hoàn thành khóa học trong quý, không cần dữ liệu của từng cá nhân.

Người quản lý bắt đầu từ nút “Chia sẻ dữ liệu kiểm định”:

1. Chọn mục đích `external_course_completion_review`.
2. Hệ thống đề xuất dữ liệu tối thiểu gồm `course_id`, kỳ, số hoàn thành.
3. Phát hiện nhóm quá nhỏ có thể gây suy luận; yêu cầu đánh giá cách tổng hợp.
4. Chọn người nhận cụ thể, quyền xem/tải đúng nhu cầu và hạn cộng tác.
5. Ghi quyết định, link được tạo, owner và trigger thu hồi.
6. Khi hết dự án, rà soát link, khách ngoài, bản xuất, email, log và bản sao có thể truy vết.

Không cấp `anyone_with_link` cho folder chứa toàn bộ bảng điểm chỉ vì người dùng chọn nhãn `INTERNAL`.

### 17.6. Sau khi phát hiện chia sẻ sai

Giả sử đã tạo link rộng cho bảng điểm. Guidance phải hướng dẫn người dùng **báo sự cố**, không tự xóa chứng cứ hay âm thầm đổi nhãn:

1. Ngừng chia sẻ thêm và thu hồi/hạn chế link theo quy trình.
2. Báo người phụ trách với object ID, thời gian và phạm vi; không gửi nguyên bảng điểm vào kênh không phù hợp.
3. Kiểm tra những ai có khả năng truy cập và những sự kiện đã quan sát được.
4. Xử lý bản đã tải, export, email, preview, cache và bên nhận khi có thể.
5. Đánh giá nhu cầu thông báo, giải quyết hậu quả và lưu bằng chứng.
6. Cải thiện UI hoặc policy ngăn lỗi tái diễn.

**Có đường truy cập không chứng minh chắc chắn dữ liệu đã bị tải; không có bản ghi truy cập cũng không chứng minh chắc chắn không ai đã xem.** Cần báo cáo mức độ xác minh trung thực.

## 18. Câu hỏi thường gặp dành cho người dùng

**Q1. Tôi đã gắn nhãn `CONFIDENTIAL`, sao vẫn phải chọn người nhận?**

Vì nhãn mô tả yêu cầu bảo vệ, còn **quyền xem/chia sẻ** cần kiểm tra theo nhiệm vụ, tài nguyên và mục đích. Hai người cùng thuộc nhóm giảng viên có thể được phân công các lớp khác nhau.

**Q2. File không có tên người, có thể coi là `PUBLIC`?**

Không nhất thiết. Mã học viên, thông tin kết hợp, dữ liệu kinh doanh hoặc bí mật kỹ thuật vẫn có thể nhạy cảm. Cần xét khả năng liên kết, bối cảnh và quyền công bố.

**Q3. Nếu hệ thống tự gợi ý nhãn, tôi có cần kiểm tra không?**

Tùy rủi ro, trạng thái scan và quy tắc. Gợi ý tự động có thể sai hoặc chưa đọc hết; nhãn ảnh hưởng phát hành/hạ bảo vệ thường cần điều kiện hoặc phê duyệt riêng.

**Q4. Có được chọn nhãn thấp hơn để gửi tệp cho đối tác không?**

Không hạ nhãn chỉ để vượt kiểm soát. Hãy đánh giá mục đích, người nhận, bản đã rút gọn/masking hoặc xin phê duyệt chia sẻ phù hợp.

**Q5. Tệp ở thư mục `test` thì có thể đặt `INTERNAL` không?**

Tên môi trường không tự quyết định độ nhạy cảm. Nếu file chứa dữ liệu production thật, nghĩa vụ bảo vệ vẫn tồn tại. Ưu tiên dữ liệu tổng hợp giả lập.

**Q6. Tôi đã che thông tin bằng hình chữ nhật, có thể phát hành PDF không?**

Không đủ. Cần redaction thực sự và kiểm tra text layer, comment, file nhúng và metadata của **bản cuối**.

**Q7. Tài liệu có ít nhất một phần nhạy cảm nhưng phần còn lại công khai thì sao?**

Nếu không thể kiểm soát riêng từng phần, bảo vệ file gốc theo mức phù hợp với phần nhạy cảm. Tạo bản xuất riêng đã bỏ phần đó và đánh giá lại bản xuất.

**Q8. Tôi đã xóa file khỏi folder, thế là xong chưa?**

Chưa chắc. Version history, trash, link, index, cache, bản tải xuống và backup có thể còn. Cần thực hiện quy trình lifecycle và ghi trạng thái có kiểm chứng.

**Q9. Tôi không biết nhãn nào đúng thì chọn mức cao nhất luôn được không?**

Với tình huống chưa rõ, áp bảo vệ tạm thận trọng có thể phù hợp, nhưng **nhãn cao vĩnh viễn không thay thế review**. Hãy chọn trạng thái cần rà soát, mô tả mục đích và để người có thẩm quyền xác minh.

**Q10. Tôi có được đưa file vào AI assistant để hỏi nên gắn nhãn gì không?**

Chỉ khi công cụ và luồng xử lý đó được tổ chức cho phép đối với loại dữ liệu tương ứng. Không tự gửi tài liệu nhạy cảm, credential hoặc giấy tờ cá nhân vào dịch vụ ngoài phạm vi; việc phân loại cũng là một hoạt động xử lý dữ liệu phải được quản trị.

## 19. Bài tập thực hành và tiêu chí đánh giá

Một nhóm đào tạo có các tệp sau:

1. PDF giáo trình đã công bố nhưng còn comment ẩn.
2. Spreadsheet điểm có email từng học viên.
3. File thống kê số người hoàn thành theo lớp, có lớp chỉ một học viên.
4. ZIP chứa file xác minh chứng chỉ nhưng scanner không mở được.
5. Bản log lỗi upload có request ID và một bearer token còn hiệu lực.
6. Bản xuất danh sách học viên trong môi trường test, sao chép từ production.
7. Hợp đồng chưa công bố với đơn vị đào tạo bên ngoài.
8. Ảnh screenshot một lỗi UI lộ một phần email của học viên.

**Yêu cầu:**

1. Với mỗi tệp, xác định loại dữ liệu, mục đích, người nhận hợp lý và nhãn **đề xuất** theo taxonomy minh họa.
2. Chỉ ra khi nào phải chọn `NEEDS_REVIEW` hoặc không được tự phát hành.
3. Viết một thông báo UI ngắn cho trường hợp spreadsheet điểm chuẩn bị được chia sẻ qua link public.
4. Viết một thông báo UI khác cho trường hợp scanner không mở được ZIP.
5. Giải thích vì sao PDF có comment ẩn chưa thể tự công bố dù phần hiển thị đã duyệt.
6. Đề xuất một bản export tối thiểu cho báo cáo tỷ lệ hoàn thành, có kiểm tra nhóm nhỏ.
7. Chỉ ra các hành động an ninh cần đánh giá khi phát hiện bearer token trong log.
8. Nêu tại sao dữ liệu test là bản copy production không tự được hạ nhãn.
9. Tạo một kịch bản review/hạ nhãn có owner, bằng chứng và kiểm tra version.
10. Liệt kê những bản sao cần xem khi một tài liệu từng được chia sẻ quá rộng.
11. Thiết kế một bài kiểm tra khả năng sử dụng cho người mới, gồm tiêu chí xác nhận họ hiểu khi nào phải hỏi.
12. Chọn ba chỉ số đo hiệu quả hướng dẫn ngoài tỷ lệ bấm “Hoàn tất”.

### Hướng đối chiếu

| Trường hợp | Điểm cần nêu trong đáp án |
| --- | --- |
| PDF có comment ẩn | Chưa thể coi bản hiện tại đã được làm sạch; kiểm tra/redact và phát hành bản mới |
| Bảng điểm | Có dữ liệu cá nhân và tác động integrity; quyền theo nhiệm vụ, không link public |
| Báo cáo lớp một người | Tổng hợp vẫn có rủi ro suy luận; cân nhắc ngưỡng công bố và cách giảm độ hạt |
| ZIP chưa đọc | Không có bằng chứng an toàn; review có quyền và giữ hạn chế |
| Log chứa token | Thu hồi/rotation khi cần, xử lý các bản log đã phát và sửa đường ghi log |
| Bản copy production ở test | Vẫn chịu phân loại và nghĩa vụ nguồn; dùng synthetic khi khả thi |
| Hợp đồng | Xem điều khoản và người nhận; không tự public vì là “tài liệu cộng tác” |
| Screenshot | Có PII dù không phải bảng dữ liệu; redaction trước chia sẻ |

Không có một đáp án nhãn duy nhất cho mọi môi trường; điều quan trọng là **lý do, phạm vi và hành động kiểm soát** phù hợp với taxonomy và chính sách đang áp dụng.

### Checklist dành cho người gắn nhãn

- [ ] Tôi biết **đối tượng/phiên bản** nào đang được phân loại.
- [ ] Tôi đã kiểm tra nội dung, metadata và các phần ẩn quan trọng.
- [ ] Tôi biết dữ liệu này phục vụ **mục đích cụ thể** nào.
- [ ] Tôi nhận diện được dữ liệu cá nhân, bí mật xác thực và thông tin nghiệp vụ đặc biệt.
- [ ] Tôi đã cân nhắc hậu quả nếu nội dung bị lộ hoặc bị sửa sai.
- [ ] Tôi hiểu khác nhau giữa **level**, **category tag**, **quyền truy cập** và **retention**.
- [ ] Tôi không dựa chỉ vào tên file/folder hoặc điểm confidence của AI.
- [ ] Tôi không tự mặc định file không đọc được là file an toàn.
- [ ] Tôi biết chọn **Cần rà soát** khi chưa đủ thông tin.
- [ ] Tôi đã xác định người nhận, hành động và thời hạn nếu chia sẻ.
- [ ] Tôi đã cân nhắc rút gọn, masking, redaction hoặc tổng hợp trước khi xuất.
- [ ] Tôi không hạ nhãn chỉ để vượt lỗi permission.
- [ ] Tôi biết thay nội dung/version có thể yêu cầu phân loại lại.
- [ ] Tôi biết các bản copy, link, cache, version và backup có thể tiếp tục tồn tại.
- [ ] Tôi biết đường báo sự cố khi đã chia sẻ sai.

### Checklist dành cho nhóm thiết kế hướng dẫn

- [ ] Taxonomy và ngôn ngữ nhãn phù hợp chính sách được phê duyệt.
- [ ] Có ví dụ theo vai trò, định dạng file và tình huống nghiệp vụ.
- [ ] Hướng dẫn xuất hiện **đúng lúc** upload, đổi nhãn, share, export và xóa.
- [ ] Giao diện không ép người dùng đoán nhãn khi nội dung chưa được kiểm tra.
- [ ] Có trạng thái review, owner, người phê duyệt và đường escalations.
- [ ] Không mặc định cấp public access khi thiếu nhãn hoặc scan lỗi.
- [ ] Hạ nhãn/phát hành có kiểm tra độc lập khi cần.
- [ ] Hướng dẫn không tiết lộ PII/secret trong tooltip, ticket, log hoặc screenshot.
- [ ] Decision gate thực thi ở backend/storage/API, không chỉ ở giao diện.
- [ ] Hướng dẫn hỗ trợ accessibility, bản địa hóa và người dùng ít kinh nghiệm.
- [ ] Có đánh giá usability bằng nhiệm vụ thực tế, không chỉ số lượt đọc.
- [ ] Có kiểm toán mẫu **cả nhãn thấp**, rà soát false negative và lỗi nghiêm trọng.
- [ ] Có version, owner và trigger cập nhật khi taxonomy/policy thay đổi.
- [ ] Có quy trình liên hệ data owner, security/privacy khi xuất hiện ngoại lệ.
- [ ] Đã xét dữ liệu dẫn xuất, retention, xóa, backup, log và test.

## 20. Ghi nhớ

**User guidance là cầu nối giữa chính sách phân loại và quyết định hằng ngày của người dùng.** Hướng dẫn tốt không chỉ mô tả nhãn, mà còn giúp người dùng biết **đối tượng đang xử lý, dữ liệu nào cần bảo vệ, mục đích và người nhận nào phù hợp, khi nào có thể giảm dữ liệu và lúc nào phải nhờ xác minh**.

Trong `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, hãy phối hợp **hướng dẫn ngắn tại thao tác + ví dụ theo ngữ cảnh + lựa chọn review khi chưa chắc chắn + phân quyền thực thi độc lập + quy trình kiểm kê/lineage + masking, retention, xóa và quản lý bản sao**. Đo hiệu quả bằng khả năng ra quyết định đúng và giảm lỗi có hậu quả, không chỉ bằng số người đã chọn một nhãn trong biểu mẫu.

**Tài liệu tham khảo định hướng:** NIST Privacy Framework về quản trị rủi ro dữ liệu cá nhân; NIST SP 800-53 về kiểm soát truy cập, bảo vệ thông tin và audit; các nguyên tắc usable security, human-centered design và progressive disclosure khi thiết kế hướng dẫn; tài liệu chính thức của nền tảng lưu trữ/chia sẻ để kiểm tra quyền thực tế; OWASP Logging Cheat Sheet về hạn chế dữ liệu nhạy cảm trong log. Những ví dụ, nhãn và mẫu cấu hình ở đây phục vụ học tập, cần được điều chỉnh theo chính sách và nghĩa vụ áp dụng của tổ chức.
