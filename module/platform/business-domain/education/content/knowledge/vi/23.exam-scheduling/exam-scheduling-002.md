# Xác lập danh sách đủ điều kiện dự thi

> **Trọng tâm bài học:** Xác lập quyền dự thi từ đúng lần đăng ký hoặc quyết định tham gia, đối chiếu chương trình theo khóa và bộ điều kiện của cơ sở đào tạo. **Nguyên tắc cốt lõi:** Mỗi kết luận phải tái hiện được từ dữ liệu ở mốc chốt và phiên bản chính sách; thiếu dữ liệu phải được tra soát, còn trùng lịch hoặc thiếu phòng phải xử lý ở khâu tổ chức thi.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký, quyền dự thi và lần thi được tính.
- Xác định phạm vi chương trình theo khóa, phiên bản chính sách và nguồn dữ liệu cần dùng cho một đợt xét.
- Tính toán chuyên cần và phân loại hồ sơ thành ngoài phạm vi, ĐỦ, KHÔNG_ĐỦ hoặc CHỜ_XÁC_MINH theo bộ quy tắc đã cho.
- Thiết kế bộ danh sách có căn cứ, phiên bản, người duyệt và dữ liệu bàn giao phù hợp từng người nhận.
- Xử lý đăng ký chờ, thi bù, trùng lịch, công nhận tín chỉ và thay đổi sau công bố mà không làm sai lịch sử quyền dự thi.

## 1. Mục tiêu và phạm vi nghiệp vụ

Trong kế hoạch thi, danh sách sinh viên đang học chưa phải là danh sách được phép dự thi. Một sinh viên có thể đang thuộc lớp học phần nhưng đã rút học phần, chưa hoàn tất điều kiện quá trình, đang chờ xác minh minh chứng hoặc thuộc diện hoãn thi. Ngược lại, một sinh viên không học lớp hiện tại vẫn có thể được bố trí vào đợt thi này theo quyết định thi bù hợp lệ.

**Xác lập danh sách đủ điều kiện dự thi** là quá trình xác định từng quyền tham gia một kỳ đánh giá cụ thể dựa trên lần đăng ký học phần, chương trình áp dụng cho khóa và quy định của cơ sở đào tạo. Kết quả cần trả lời:

- Ai được thi, ai chưa được thi và ai đang chờ xử lý?
- Quyền dự thi phát sinh từ lần đăng ký hoặc quyết định nào?
- Quy tắc, dữ liệu và thời điểm nào làm căn cứ?
- Khi thông tin thay đổi, danh sách nào cần điều chỉnh và ai được phê duyệt?
- Đơn vị tổ chức thi sử dụng phiên bản danh sách nào?

Đầu ra phục vụ xếp phòng, lập danh sách ký tên, kiểm tra tư cách tại phòng thi và đối soát kết quả. **Đủ điều kiện không đồng nghĩa đã được xếp phòng, đã có chỗ trong ca thi hay đã phát sinh một lần thi được tính vào kết quả học tập.**

Bài học thuộc nghiệp vụ giáo dục và đào tạo, không hướng dẫn lại các kỹ thuật BA nền tảng. Các ngưỡng và mã chính sách dưới đây đều là **giả định học tập**, không đại diện cho quy chế đang áp dụng tại bất kỳ trường nào.

## 2. Phân biệt các đối tượng trước khi xét điều kiện

| Đối tượng | Ý nghĩa trong bài toán | Sai lầm cần tránh |
|---|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, ví dụ CS201 | Dùng mã học phần làm khóa duy nhất của quyền dự thi |
| Lớp học phần | Một lần mở giảng dạy học phần cho nhóm sinh viên cụ thể | Cho rằng mọi người trong lớp đều được thi |
| Kỳ học | Khoảng thời gian tổ chức đào tạo; có thể chứa nhiều đợt thi | Gộp mọi lần học và thi trong cùng năm học |
| Lần đăng ký học phần | Quan hệ cụ thể giữa sinh viên và lớp học phần, có trạng thái và lịch sử | Lấy lần đăng ký đã hủy hoặc danh sách chờ làm đăng ký có hiệu lực |
| Đợt thi | Đợt tổ chức, chẳng hạn thi chính hoặc thi bù | Dùng đợt thi để thay cho học kỳ gốc của lần đăng ký |
| Bài thi/kỳ đánh giá | Đánh giá cụ thể của học phần, ví dụ thi kết thúc học phần | Áp điều kiện thi cuối kỳ cho mọi loại đánh giá |
| Ca thi | Khung thời gian tổ chức một hoặc nhiều bài thi | Tự động loại người đủ điều kiện vì ca đang hết chỗ |
| Lần thi | Một lần tham gia đánh giá gắn với lần học và loại thi theo quy định | Tăng số lần thi ngay khi đưa tên vào danh sách |
| Kết quả xét điều kiện | Kết luận tại một thời điểm dựa trên dữ liệu và chính sách xác định | Ghi đè kết luận cũ khi có dữ liệu mới |

Một sinh viên học lại CS201 ở kỳ sau có **lần đăng ký mới**. Kết quả điểm danh, điều kiện quá trình và kết luận dự thi của lần trước không tự động chuyển sang lần mới. Ngược lại, thi bù được chấp thuận có thể vẫn gắn với lần đăng ký cũ mà không tạo một lần học mới.

Nếu một bài thi dùng chung cho nhiều lớp học phần, danh sách phải giữ được nguồn lần đăng ký của từng sinh viên. Việc gộp danh sách tổ chức thi không được làm mất quan hệ đó.

## 3. Chốt phạm vi chính sách trước khi chốt danh sách

### 3.1. Không có một bộ điều kiện dùng chung cho mọi trường

Một cơ sở đào tạo có thể xét chuyên cần, điểm quá trình, tình trạng đăng ký, quyết định cấm thi hoặc điều kiện tài chính. Cơ sở khác có thể không dùng một số điều kiện này. Ngay trong một trường, chương trình, hình thức đào tạo và loại đánh giá khác nhau có thể dùng quy định khác nhau.

Mỗi bộ quy tắc cần xác định tối thiểu:

| Chiều áp dụng | Câu hỏi cần trả lời |
|---|---|
| Cơ sở đào tạo, cơ sở/campus | Đơn vị nào có thẩm quyền ban hành và áp dụng? |
| Chương trình, phiên bản chương trình | Sinh viên đang theo chương trình nào? Có chuyển đổi được phê duyệt không? |
| Khóa tuyển sinh, hệ đào tạo | Quy định này áp dụng cho nhóm người học nào? |
| Học phần, lớp học phần, kỳ học | Phạm vi giảng dạy và lần đăng ký nào được xét? |
| Loại đánh giá, loại tham gia | Thi chính, thi lại, thi bù hoặc đánh giá tương đương? |
| Phiên bản chính sách | Quyết định nào, hiệu lực từ khi nào, có điều khoản chuyển tiếp không? |
| Thời điểm xét và hạn tiếp nhận dữ liệu | Chốt dữ liệu lúc nào? Xử lý minh chứng đến muộn ra sao? |

Ngày thi mới không mặc nhiên kéo sinh viên sang chính sách mới. Cần đọc điều khoản hiệu lực và chuyển tiếp để xác định chính sách căn cứ theo khóa, kỳ học, ngày đăng ký, ngày thi hay một mốc khác.

Nếu hai bộ quy tắc cùng có vẻ áp dụng mà không có thứ tự ưu tiên đã được phê duyệt, kết quả là **chờ xác minh chính sách**, không tự chọn bản mới nhất hoặc bản nghiêm hơn.

### 3.2. Kiểm chứng bằng chương trình áp dụng cho từng khóa

Ví dụ giả định tại Trường M:

- Khóa K2025 theo CT-CS-2025.2 yêu cầu học phần CS101 trước CS201.
- Khóa K2026 theo CT-CS-2026.1 thay điều kiện đó bằng CS110.
- Trường chấp nhận công nhận tín chỉ tương đương nếu có quyết định hợp lệ cho đúng người học và phạm vi.

Khi xét sinh viên K2025, không được lấy điều kiện CS110 của K2026 để bác quyền dự thi. Cần truy vết việc kiểm tra tiên quyết tại lần đăng ký CS201 và chương trình có hiệu lực cho sinh viên đó.

Điều kiện tiên quyết thường đã được xử lý ở bước đăng ký. Nếu phát hiện đăng ký có dấu hiệu sai, bộ phận học vụ phải xác minh tính hợp lệ và quyết định xử lý theo chính sách; không nên tự ý hồi tố hủy đăng ký hoặc cấm thi chỉ vì một truy vấn kiểm tra mới trả về không đạt. Người được miễn hoặc công nhận tương đương có thể không có điểm học phần tiên quyết theo mã gốc.

## 4. Thu thập dữ liệu có nguồn gốc và mốc chốt

### 4.1. Nhóm dữ liệu đầu vào

| Nhóm | Dữ liệu cần có | Đơn vị xác nhận điển hình |
|---|---|---|
| Đào tạo | Chương trình theo khóa, lớp, kỳ học, lần đăng ký và hiệu lực trạng thái | Phòng đào tạo/học vụ |
| Hoạt động học tập | Buổi học tính chuyên cần, điểm danh, miễn trừ, điểm quá trình đã duyệt | Giảng viên, đơn vị phụ trách học phần |
| Quyết định học vụ | Rút học phần, đình chỉ, cấm thi, hoãn thi, cho thi bù | Đơn vị có thẩm quyền theo quy chế |
| Tài chính | Khoản phải thu, hạn thanh toán, miễn/giãn/hoãn và quyết định hạn chế dự thi nếu có | Bộ phận tài chính và người có thẩm quyền |
| Công nhận kết quả | Công nhận tín chỉ, tương đương học phần, bảo lưu thành phần đánh giá | Hội đồng/đơn vị được phân quyền |
| Khảo thí | Đợt thi, bài thi, ca thi, danh sách đã công bố, lịch sử tham gia | Đơn vị tổ chức thi |
| Tra soát | Yêu cầu điều chỉnh, minh chứng, kết luận và người duyệt | Đơn vị xử lý theo loại sai lệch |

Tài khoản đăng nhập hoạt động không đủ để chứng minh tư cách dự thi. Tương tự, “còn nợ học phí” là dữ liệu tài chính, chưa phải một lệnh cấm thi. Chỉ áp dụng ràng buộc tài chính nếu chính sách của trường cho phép và có căn cứ đúng phạm vi, đúng hiệu lực.

### 4.2. Phân biệt thời điểm sự kiện với thời điểm ghi nhận

Giả sử giảng viên duyệt sửa điểm danh trước hạn chốt nhưng hệ thống tiếp nhận bản sửa sau hạn. Có ít nhất hai thời điểm:

1. Thời điểm thay đổi có hiệu lực về nghiệp vụ.
2. Thời điểm dữ liệu được ghi nhận và có mặt trong lần xét.

Không sửa lại kết quả lịch sử như thể dữ liệu mới đã có từ đầu. Lưu kết luận ban đầu cùng dữ liệu đã biết lúc đó; sau khi xác minh, tạo kết luận mới liên kết đến bản sửa.

Một lần xét nên có mã lần chạy, mốc chốt, thời điểm thực hiện, phạm vi, phiên bản chính sách và phiên bản đầu vào. Nếu chưa có cơ chế chụp dữ liệu, tối thiểu phải giữ được các giá trị hoặc tham chiếu phiên bản đã dùng để có thể giải thích lại quyết định.

### 4.3. Thiếu dữ liệu là một kết quả riêng

Không đồng nhất:

- Điểm quá trình bằng 0 với điểm chưa được gửi.
- Không có quyết định cấm thi với dịch vụ tra cứu quyết định đang lỗi.
- Không phát sinh học phí với chưa đồng bộ công nợ.
- Chưa được công nhận tín chỉ với hồ sơ đang chờ phê duyệt.

Khi thiếu dữ liệu bắt buộc, đánh dấu **CHỜ_XÁC_MINH** và chỉ rõ người xử lý, thông tin còn thiếu, hạn xử lý. Không tự chuyển sang đủ điều kiện để kịp xuất danh sách, cũng không tự gán không đủ điều kiện vì thiếu dữ liệu.

## 5. Thiết kế kết luận và lý do nghiệp vụ

### 5.1. Phân biệt quyền dự thi và vòng đời danh sách

Một mô hình dễ đối soát sử dụng các chiều trạng thái riêng:

| Chiều | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Thuộc phạm vi xét | Có / Không | Có căn cứ đưa người học vào lần xét này không? |
| Kết luận đủ điều kiện | ĐỦ / KHÔNG_ĐỦ / CHỜ_XÁC_MINH | Đáp ứng bộ quy tắc tương ứng hay chưa? |
| Quyền tham gia đợt này | Có hiệu lực / Đã chuyển đợt / Đã thu hồi | Có còn được tham gia đúng đợt đang tổ chức? |
| Phiên bản danh sách | Nháp / Chờ duyệt / Đã công bố / Bị thay thế | Đơn vị tổ chức được phép dùng bản nào? |
| Bố trí tổ chức thi | Chưa xếp / Đã xếp / Trùng lịch / Chờ bổ sung chỗ | Khâu hậu cần sau khi xác lập quyền |

Người rút học phần trước hạn không còn là ứng viên hợp lệ của lần đăng ký đó. Có thể lưu kết quả “ngoài phạm vi: đăng ký đã rút” để đối soát, thay vì trộn với người đang học nhưng bị cấm thi.

Người đã đủ điều kiện học thuật nhưng có quyết định hoãn thi có thể giữ kết luận học thuật và chuyển quyền tham gia sang đợt khác. Điều này tránh diễn giải sai rằng hoãn thi là không đạt chuyên cần.

### 5.2. Mỗi kết luận phải giải thích được

Thông tin tối thiểu cho một kết quả xét:

- Cơ sở đào tạo; chương trình và khóa áp dụng.
- Sinh viên; học phần; lớp học phần; kỳ học; mã lần đăng ký.
- Bài thi, đợt thi, loại tham gia; quyết định liên quan nếu thi bù hoặc thi lại.
- Mã và phiên bản chính sách; mã quy tắc đã đánh giá.
- Giá trị đầu vào, nguồn và thời điểm chốt.
- Kết quả từng điều kiện; kết luận tổng hợp; tất cả lý do liên quan.
- Người lập, người xác minh, người duyệt và thời điểm thực hiện.
- Liên kết bản trước, bản thay thế và lý do thay đổi.

Một thông báo hữu ích là: “Chuyên cần 15/20 buổi hợp lệ, đạt 75%; chính sách EXAM-M-2026.1 yêu cầu từ 80%”. Thông báo “Không hợp lệ” không đủ để sinh viên biết cần tra soát điều gì.

Khi có nhiều lỗi đã xác nhận, giữ đầy đủ các lý do. Nếu đồng thời có dữ liệu chưa rõ, kết luận tổng hợp tuân theo quy tắc ưu tiên của trường, nhưng vẫn phải giữ vấn đề còn chờ. Một lỗi không đạt độc lập có thể đủ để kết luận KHÔNG_ĐỦ; việc đó không cho phép ghi các điều kiện chưa biết thành đã đạt.

## 6. Luồng xác lập danh sách từ nguồn đăng ký đến công bố

```mermaid
flowchart TD
    A["Chọn cơ sở, chương trình theo khóa và chính sách"] --> B["Chốt nguồn đăng ký và quyết định tham gia"]
    B --> C{"Có căn cứ thuộc phạm vi?"}
    C -->|Không| D["Ghi ngoài phạm vi và lý do đối soát"]
    C -->|Có| E["Kiểm chứng từng điều kiện và nguồn dữ liệu"]
    E --> F{"Có điều kiện không đạt đã xác nhận?"}
    F -->|Có| G["KHÔNG_ĐỦ: giữ mọi lý do và mục còn chờ"]
    F -->|Không| H{"Còn dữ liệu bắt buộc chưa rõ?"}
    H -->|Có| I["CHỜ_XÁC_MINH: giao người xử lý"]
    H -->|Không| J["ĐỦ: xác lập quyền tham gia đợt"]
    D --> K["Đối soát và duyệt phiên bản danh sách"]
    G --> K
    I --> K
    J --> K
    K --> L["Bàn giao phần đã duyệt cho tổ chức thi"]
    L --> M{"Có dữ liệu hoặc quyết định thay đổi?"}
    M -->|Có| B
    M -->|Không| N["Theo dõi phiên bản đang có hiệu lực"]
```

Sơ đồ minh họa thứ tự kết luận tổng hợp của EXAM-M-2026.1 ở mục 7: có lỗi không đạt độc lập thì vẫn giữ dữ liệu chưa rõ, không ghi giả thành đã đạt. Hồ sơ ngoài phạm vi hoặc CHỜ_XÁC_MINH được đối soát riêng; chỉ phần quyền dự thi đã xác nhận và được duyệt mới chuyển sang xếp lịch/phòng.

### Bước 1: Xác định đối tượng và chính sách

Chọn cơ sở, chương trình/khóa, kỳ học, học phần và bài thi. Xác định các nhóm thi chính, thi lại, thi bù được nhận. Chọn chính sách theo đúng điều khoản áp dụng, không theo ngày chạy hệ thống đơn thuần.

### Bước 2: Lập tập ứng viên có căn cứ

Lấy các lần đăng ký có hiệu lực cho lớp thuộc phạm vi. Bổ sung người được thi bù hoặc thi lại bằng quyết định riêng nếu chính sách cho phép.

Loại đăng ký đã hủy, đã rút, chưa xác nhận hoặc chỉ đang ở danh sách chờ khỏi nguồn thi chính. Giữ dấu vết đối soát để giải thích vì sao tên từng xuất hiện rồi không còn trong danh sách.

### Bước 3: Kiểm tra chất lượng và tính nhất quán

Kiểm tra mã sinh viên, mã lần đăng ký, ánh xạ học phần, kỳ học gốc và bài thi. Phát hiện bản ghi trùng, đăng ký có tranh chấp, dữ liệu điểm danh chưa khóa hoặc quyết định chưa xác định được hiệu lực.

Không gộp hai lần đăng ký chỉ vì cùng sinh viên và cùng mã học phần. Nếu hai bản ghi thực chất là bản sao do đồng bộ, cần nhận diện bằng khóa nghiệp vụ và nguồn, không coi là hai quyền thi.

### Bước 4: Đánh giá từng điều kiện

Tính điều kiện trên dữ liệu đã chốt và phiên bản quy tắc đã chọn. Áp đúng nhánh cho thi chính, thi lại hoặc thi bù; nhánh thi bù không mặc nhiên được miễn mọi điều kiện.

Công thức chuyên cần phải mô tả tử số, mẫu số, cách xử lý buổi hủy, học bù, miễn tham gia, đi muộn và làm tròn nếu có. Không lấy tổng số dòng điểm danh làm tổng số buổi.

### Bước 5: Phân luồng ngoại lệ và tra soát

Tách lỗi dữ liệu, trường hợp không đạt đã xác nhận, tranh chấp đăng ký và yêu cầu xem xét ngoại lệ. Chuyển đúng đơn vị có thẩm quyền; đặt hạn trước thời điểm phải chốt phòng và công bố.

Một quyền sửa dữ liệu không tự bao gồm quyền miễn điều kiện. Giảng viên được sửa điểm danh theo quy trình không có nghĩa được tự xóa quyết định cấm thi.

### Bước 6: Duyệt và khóa phiên bản

Đối soát tổng số ứng viên, kết luận và ngoại lệ. Chỉ người có thẩm quyền mới duyệt danh sách. Ghi thời điểm có hiệu lực, phạm vi và phiên bản thay thế.

Danh sách còn người CHỜ_XÁC_MINH không được mô tả là toàn bộ đã đủ điều kiện. Có thể công bố phần đã xác nhận và danh sách cần bổ sung riêng nếu quy trình của trường cho phép.

### Bước 7: Bàn giao tổ chức thi và thông báo

Bàn giao danh sách quyền dự thi đã duyệt cho bộ phận xếp lịch/phòng. Nếu có trùng lịch hoặc thiếu chỗ, xử lý bằng phương án tổ chức và thông báo lại; không làm sai kết luận học vụ.

Thông báo cho sinh viên kết quả cá nhân, căn cứ và kênh tra soát. Người coi thi chỉ cần dữ liệu phục vụ kiểm tra tư cách, không cần toàn bộ lịch sử tài chính hoặc hồ sơ riêng tư.

### Bước 8: Quản lý thay đổi sau công bố

Không sửa âm thầm bản đã công bố. Tạo phiên bản mới hoặc phụ lục có mã, người duyệt, danh sách thêm/bớt và hiệu lực. Thu hồi bản cũ khỏi luồng sử dụng và xác nhận đơn vị tổ chức đã nhận bản mới.

Khi có lỗi đồng bộ trong ngày thi, cần thủ tục xác minh tư cách và cấp chấp thuận theo thẩm quyền đã định. Nhân sự tại phòng thi không tự quyết bằng một bảng tính cá nhân không rõ nguồn.

## 7. Bộ quy tắc giả định để minh họa

### 7.1. Bối cảnh tại Trường M

Xét bài thi kết thúc học phần CS201, lớp CS201-01, kỳ HK1-2026, cho khóa K2025 thuộc CT-CS-2025.2 tại cơ sở A. Đợt thi có mã DT-CS201-01.

Áp dụng chính sách giả định **EXAM-M-2026.1**, trong phạm vi ví dụ này:

| Mã | Quy tắc |
|---|---|
| R1 | Thi chính: phải có lần đăng ký CS201-01 đã xác nhận, còn hiệu lực tại mốc chốt |
| R2 | Chuyên cần từ 80% số buổi hợp lệ trở lên; xét tỷ lệ chính xác, không làm tròn để vượt ngưỡng |
| R3 | Điểm quá trình đã duyệt từ 4,0/10 trở lên |
| R4 | Không có quyết định cấm thi đang có hiệu lực, áp dụng đúng học phần và đợt thi |
| R5 | Chỉ hạn chế dự thi vì tài chính khi có quyết định hạn chế hợp lệ theo chính sách; miễn/giãn được duyệt phải được xét trước |
| R6 | Đăng ký ở danh sách chờ chưa tạo quyền thi chính |
| R7 | Thi bù: có quyết định cho thi bù còn hiệu lực, liên kết lần đăng ký gốc và kết luận học thuật được bảo lưu theo quyết định; vẫn kiểm tra R4, R5 cho đợt hiện tại |
| R8 | Công nhận toàn bộ CS201 đã có hiệu lực và làm chấm dứt nghĩa vụ học lần này: không tạo quyền thi mới chỉ từ bản ghi công nhận |

Trong ví dụ, lớp có 20 buổi hợp lệ. Không có buổi được miễn hoặc buổi cần quy đổi. Tỷ lệ chuyên cần là số buổi được ghi nhận tham gia chia cho 20. Hồ sơ R7 phải có quyết định nêu rõ quyền sử dụng điều kiện đã bảo lưu; không suy ra việc bảo lưu từ nhãn “thi bù”.

Chính sách cũng quy định điều kiện tiên quyết của CS201 được xác minh khi duyệt đăng ký theo CT-CS-2025.2. Hồ sơ đăng ký có bất thường phải chuyển tra soát, không tự áp điều kiện của K2026.

### 7.2. Bảng quyết định rút gọn

| Nhánh | Căn cứ đăng ký/quyết định | Điều kiện học thuật | Hạn chế hợp lệ | Kết quả |
|---|---|---|---|---|
| Thi chính | Đã hủy, đã rút hoặc chỉ chờ | Không xét như đăng ký có hiệu lực | Bất kỳ | Ngoài phạm vi thi chính |
| Thi chính | Hợp lệ | Đạt R2 và R3 | Không | ĐỦ |
| Thi chính | Hợp lệ | Không đạt ít nhất một điều kiện đã xác nhận | Bất kỳ | KHÔNG_ĐỦ, giữ mọi lý do và mục đang chờ nếu có |
| Thi chính | Hợp lệ | Chưa đủ dữ liệu, chưa có lỗi không đạt độc lập | Không | CHỜ_XÁC_MINH |
| Cả hai nhánh | Căn cứ tham gia hợp lệ | Đạt hoặc đang chờ | Có hạn chế hiệu lực | KHÔNG_ĐỦ, nêu căn cứ hạn chế |
| Thi bù | Thiếu quyết định bắt buộc hoặc không đúng đợt | Bất kỳ | Bất kỳ | Chưa có căn cứ tham gia đợt này; tra soát nếu hồ sơ đang được bổ sung |
| Thi bù | Quyết định hợp lệ, điều kiện được bảo lưu rõ | Đã kiểm chứng theo R7 | Không | ĐỦ theo nhánh thi bù |

Bảng này chỉ dùng với chính sách giả định đã nêu. Một trường khác có thể yêu cầu học lại quá trình trước khi thi lại, không bảo lưu chuyên cần hoặc có thứ tự xử lý khác.

## 8. Sản phẩm mẫu: Ví dụ hoàn chỉnh xác lập một danh sách

Tại mốc chốt của DT-CS201-01, bộ phận học vụ có 10 hồ sơ sau. Điểm trong bảng là điểm quá trình đã duyệt trừ chỗ ghi rõ chưa có.

| SV | Nguồn tham gia | Chuyên cần | Điểm | Dữ kiện khác |
|---|---|---:|---:|---|
| S01 | REG-01, thi chính, đăng ký hiệu lực | 16/20 | 4,0 | Không hạn chế |
| S02 | REG-02, thi chính, đăng ký hiệu lực | 15/20 | 7,0 | Không hạn chế |
| S03 | REG-03, thi chính, đăng ký hiệu lực | 18/20 | 3,9 | Không hạn chế |
| S04 | REG-04 đã rút trước mốc chốt | 19/20 | 8,0 | Bản xuất cũ vẫn còn tên |
| S05 | WAIT-05, chỉ có tên trong danh sách chờ | Chưa có | Chưa có | Chưa xác nhận đăng ký |
| S06 | REG-06, thi chính, đăng ký hiệu lực | 18/20 | Chưa gửi | Giảng viên chưa hoàn tất dữ liệu |
| S07 | REG-07 đã chấm dứt do công nhận toàn bộ CS201 | Không áp dụng | Không áp dụng | Quyết định công nhận đã hiệu lực |
| S08 | REG-OLD-08, lần học kỳ trước | Bảo lưu | Bảo lưu | Quyết định thi bù hợp lệ, ghi rõ điều kiện học thuật đã đạt và được bảo lưu; không hạn chế hiện tại |
| S09 | REG-09, thi chính, đăng ký hiệu lực | 20/20 | 7,0 | Còn khoản phải thu nhưng có quyết định giãn hợp lệ; không có hạn chế dự thi |
| S10 | REG-10, thi chính, đăng ký hiệu lực | 20/20 | 8,0 | Quyết định cấm thi CS201 tại đúng đợt đang hiệu lực |

**Kết quả tự đối chiếu:**

| SV | Kết quả | Giải thích |
|---|---|---|
| S01 | ĐỦ | 16/20 = 80%, điểm 4,0; cả hai đúng ngưỡng |
| S02 | KHÔNG_ĐỦ | 15/20 = 75%, chưa đạt R2 |
| S03 | KHÔNG_ĐỦ | Điểm 3,9 thấp hơn 4,0 theo R3 |
| S04 | Ngoài phạm vi | REG-04 không còn hiệu lực; dữ liệu điểm tốt không khôi phục đăng ký |
| S05 | Ngoài phạm vi | Danh sách chờ chưa phải đăng ký xác nhận |
| S06 | CHỜ_XÁC_MINH | 18/20 = 90% đạt chuyên cần, nhưng chưa biết R3 |
| S07 | Ngoài phạm vi | Nghĩa vụ học và dự thi lần này đã được xử lý bằng công nhận tín chỉ |
| S08 | ĐỦ theo nhánh thi bù | Căn cứ REG-OLD-08 và quyết định, không tạo REG mới giả |
| S09 | ĐỦ | Không có hạn chế hợp lệ; số dư phải thu không đủ để kết luận cấm thi |
| S10 | KHÔNG_ĐỦ | R4 không đạt dù chuyên cần và điểm quá trình đạt |

Tổng đối soát: **10 hồ sơ = 3 ngoài phạm vi + 7 hồ sơ trong phạm vi**. Trong 7 hồ sơ: **3 ĐỦ + 3 KHÔNG_ĐỦ + 1 CHỜ_XÁC_MINH**. Danh sách đủ điều kiện gồm S01, S08 và S09.

Không đưa S06 vào danh sách được phép thi với ghi chú mơ hồ “bổ sung sau”. Nếu trường có cơ chế chấp thuận tạm thời, phải biểu diễn đó là quyết định riêng có phạm vi, hạn hiệu lực và người duyệt, không đổi dữ liệu còn thiếu thành đã đạt.

### 8.1. Bộ đầu ra từ xét điều kiện đến bàn giao

Trong kịch bản giả định này, đặt tên bộ dữ liệu đã chốt là **CHOT-01**, lần xét là **XET-01** và bản danh sách được phê duyệt là **DS-DT-CS201-01-v1**. Đây là nhãn minh họa, không phải mã hồ sơ thật. Hồ sơ XET-01 lưu CHOT-01, Trường M/cơ sở A, K2025, CT-CS-2025.2, HK1-2026, CS201-01, DT-CS201-01 và EXAM-M-2026.1; thời điểm chốt, thời điểm duyệt thực tế là thông tin bắt buộc khi triển khai.

Sau khi đối soát và duyệt, sản phẩm bàn giao gồm:

| Thành phần | Nội dung hoàn chỉnh trong ví dụ | Nơi nhận/phạm vi sử dụng |
|---|---|---|
| Sổ kết quả xét nội bộ | Đủ 10 dòng S01–S10 như bảng kết quả, mỗi dòng nối đến nguồn đăng ký/quyết định, quy tắc và dữ liệu CHOT-01 | Học vụ, người duyệt và người xử lý có thẩm quyền |
| Danh sách quyền dự thi v1 | Ba dòng S01, S08, S09 dưới đây; cùng mã phiên bản và phạm vi đợt thi | Khảo thí tiếp nhận để xếp lịch/phòng, chưa phải bảng phân phòng |
| Danh sách cần tra soát | S06/REG-06 thiếu điểm quá trình đã duyệt; giao giảng viên phụ trách bổ sung, học vụ xác minh trước lần duyệt điều chỉnh | Người phụ trách hồ sơ; chưa cấp quyền thi cho S06 |
| Biên bản đối soát | 10 = 3 ngoài phạm vi + 7 trong phạm vi; 7 = 3 ĐỦ + 3 KHÔNG_ĐỦ + 1 CHỜ_XÁC_MINH; có người lập, người duyệt và thời điểm hiệu lực | Học vụ và khảo thí xác nhận cùng phiên bản |
| Thông báo cá nhân | Kết luận, lý do tương ứng ở bảng kết quả, mã phiên bản và kênh tra soát; không lộ hồ sơ của người khác | Từng sinh viên qua kênh được xác thực |

| SV | Căn cứ quyền tham gia DT-CS201-01 | Loại tham gia | Kết luận | Tình trạng tổ chức ban đầu |
|---|---|---|---|---|
| S01 | REG-01/CS201-01, HK1-2026 | Thi chính | ĐỦ theo R1–R5 | Chưa xếp ca/phòng |
| S08 | REG-OLD-08 và quyết định thi bù được kiểm chứng theo R7 | Thi bù | ĐỦ theo R7, R4, R5 | Chưa xếp ca/phòng |
| S09 | REG-09/CS201-01, HK1-2026; quyết định giãn hợp lệ | Thi chính | ĐỦ theo R1–R5 | Chưa xếp ca/phòng |

Với S08, mã kỳ học gốc, lớp gốc và mã quyết định cụ thể phải lấy từ hồ sơ REG-OLD-08; không gán HK1-2026 hoặc CS201-01 làm nguồn học chỉ vì đang thi chung đợt. Khảo thí xác nhận đã nhận v1 trước khi dùng ba quyền này để bố trí thi. Bản chuyển cho coi thi sau đó bổ sung ca/phòng và thông tin nhận diện cần thiết, không sao chép toàn bộ sổ xét nội bộ.

**Ba lựa chọn thiết kế và lý do:**

1. **Giữ nguồn quyền theo từng dòng:** S08 dựa trên lần học cũ và quyết định thi bù, trong khi S01/S09 dựa trên lần đăng ký hiện tại. Nhờ vậy, gộp tổ chức thi không làm mất lịch sử và không tạo lần đăng ký giả.
2. **Tách kết luận học vụ khỏi tổ chức thi:** Cả ba người có quyền dự thi dù chưa xếp phòng. Nếu hết ghế hoặc trùng ca, khảo thí điều chỉnh phương án, không sửa ĐỦ thành KHÔNG_ĐỦ để khớp sức chứa.
3. **Tách bản đã duyệt khỏi hồ sơ chờ:** S06 vẫn có người chịu trách nhiệm và căn cứ cần bổ sung, nhưng không bị trộn vào danh sách ba quyền đã duyệt. Dữ liệu mới phát sinh lần xét và bản điều chỉnh mới thay vì làm mất khả năng giải thích v1.

**Ngoại lệ đầu-cuối:** Nếu truy xuất quyết định thi bù của S08 thất bại trước khi duyệt, không coi việc từng có tên trên danh sách là bằng chứng đủ. Giữ hồ sơ chờ xác minh căn cứ, bàn giao phần đã xác nhận của S01/S09 theo quy trình cho phép công bố từng phần. Khi quyết định được xác minh, lập lần xét mới, duyệt bản điều chỉnh và yêu cầu khảo thí xác nhận đã nhận; không tự nhập S08 vào mọi đợt thi hoặc tăng số lần thi khi thêm tên.

## 9. Những tình huống dễ làm sai quyền dự thi

### 9.1. Tranh suất cuối và danh sách chờ

Hai sinh viên cùng yêu cầu suất cuối của lớp học phần. Việc giữ hoặc xác nhận chỗ phải được giải quyết ở nghiệp vụ đăng ký bằng quy tắc phân bổ của cơ sở đào tạo. Bộ phận xét dự thi chỉ được dùng kết quả xác nhận có hiệu lực.

Nếu nguồn đăng ký còn báo hai người cùng giữ một suất trong khi việc phân bổ chưa được giải quyết, không tự chọn người có điểm cao hơn để dự thi. Chuyển tranh chấp cho đơn vị đăng ký và ghi rõ hồ sơ chờ xác minh. Một yêu cầu đang chờ không trở thành quyền thi chỉ vì hệ thống khảo thí đã import tên.

Tương tự, thiếu một ghế trong phòng thi là thiếu năng lực tổ chức, không phải lý do học vụ để thu hồi quyền của một sinh viên đã đủ điều kiện.

### 9.2. Trùng lịch thi

S01 có quyền dự thi hai học phần nhưng hai ca trùng nhau. Cần giữ cả hai kết luận đủ điều kiện và tạo xung đột tổ chức thi, tìm ca/phòng hoặc phương án được duyệt.

Không tự hủy một quyền thi để làm cho lịch “không còn xung đột”. Nếu điều chuyển ca, lưu quyền dự thi gốc và lịch sử phân bổ. Điều kiện về khoảng cách giữa các ca, thời gian di chuyển hoặc hỗ trợ đặc thù phải lấy từ quy định tổ chức thi tương ứng, không tự đặt ngưỡng chung.

### 9.3. Học lại, thi lại và cải thiện điểm

Ba nghiệp vụ này có thể khác nhau theo trường:

- **Học lại:** thường phát sinh lần đăng ký mới, cần xét điều kiện của lần học mới.
- **Thi lại:** có thể dựa trên lần đăng ký trước, với giới hạn số lần, hạn thời gian hoặc điều kiện bổ sung cụ thể.
- **Cải thiện điểm:** chỉ được tham gia khi chính sách cho phép, với cách ghi nhận kết quả riêng.

Không lấy nhãn “lần 2” để suy ra đó là học lại hay thi lại. Cần biết nguồn quyền tham gia, loại thi, số lần đã được tính và phiên bản chính sách.

Lập danh sách dự thi hoặc gán chỗ ngồi không tự tiêu thụ một lần thi. Sự kiện nào làm phát sinh lần thi được tính, kể cả vắng thi hay hủy thi, phải theo quy định của trường. Có thể dùng bản ghi dự kiến tham gia để tổ chức trước, tách với lần thi đã được ghi nhận.

### 9.4. Hoãn thi và thi bù

Một quyết định hoãn thi có thể chuyển quyền tham gia sang đợt khác, không xóa kết quả học tập. Hồ sơ thi bù cần chỉ rõ lần đăng ký gốc, bài thi được thay thế, hạn được thi bù và điều kiện được bảo lưu.

Nếu quyết định chỉ cho hoãn đợt hiện tại mà chưa chỉ định đợt thay thế, không tự thêm người học vào mọi đợt thi tiếp theo. Khi bổ sung vào đợt thay thế, kiểm tra lại các điều kiện mà chính sách yêu cầu tại thời điểm đó.

### 9.5. Phúc khảo và sửa kết quả

Phúc khảo điểm thi sau một lần thi không làm thay đổi lịch sử rằng người học đã tham gia lần đó. Nếu kết quả phúc khảo ảnh hưởng quyền thi lại, cần xét lại quyền thi lại theo kết quả đã được duyệt.

Ví dụ S11 đang có tên thi lại vì kết quả cũ chưa đạt. Sau khi phúc khảo được duyệt, kết quả chuyển sang đạt. Cần kiểm tra chính sách có còn cho thi lại/cải thiện không, rồi tạo phiên bản danh sách điều chỉnh. Không tự xóa lần thi cũ và không mặc định mọi điểm đạt đều cấm cải thiện.

Yêu cầu xem xét lại kết luận không đủ điều kiện dự thi là **tra soát điều kiện**, không nên trộn vào hồ sơ phúc khảo điểm bài thi. Hai quy trình có căn cứ, người duyệt và mốc thời gian khác nhau.

### 9.6. Công nhận tín chỉ và bảo lưu

Quyết định công nhận phải xác định đúng học phần hoặc nhóm tương đương trong chương trình áp dụng cho khóa. Công nhận học phần tiên quyết có thể giúp chứng minh đăng ký hợp lệ; công nhận toàn bộ học phần đang xét có thể làm người học không còn phải thi học phần đó.

Công nhận một phần hoặc bảo lưu một thành phần đánh giá chưa chắc miễn thi kết thúc học phần. Phải đọc phạm vi quyết định, không dùng một cờ “đã công nhận” cho mọi trường hợp.

## 10. Kiểm soát danh sách đã công bố

### 10.1. Quản lý phiên bản và đối soát số lượng

Mỗi lần công bố cần mã phiên bản, thời điểm hiệu lực, người duyệt và phạm vi. Bản điều chỉnh phải nêu chênh lệch với bản trước:

- Thêm sinh viên nào, do căn cứ nào?
- Bỏ hoặc chuyển đợt ai, vì sao?
- Đổi căn cứ hoặc loại tham gia nhưng không đổi số người?
- Quyền dự thi nào đã được xếp phòng, cần thu hồi hoặc phân bổ lại?

Không chỉ kiểm tra tổng số. Một người bị xóa nhầm và một người được thêm nhầm có thể khiến tổng số không đổi.

Lưu ý hai cấp đối soát: số quyền dự thi theo bài thi và số người/chỗ theo ca. Một người có nhiều quyền hợp lệ không được sinh trùng chỗ cho cùng một bài thi do import từ nhiều lớp. Ngược lại, không gộp mất hai bài thi khác nhau chỉ vì cùng sinh viên.

### 10.2. Hiệu lực thay đổi và dữ liệu đến đồng thời

Sau khi duyệt danh sách phiên bản 1, nếu điểm quá trình đổi thì phiên bản 1 vẫn phải giải thích được bằng dữ liệu cũ. Tạo lần xét và bản duyệt mới trước khi thay thế.

Nếu trạng thái đăng ký đổi giữa lúc xét và lúc duyệt, phải phát hiện chênh lệch: khóa mốc dữ liệu theo quy trình hoặc buộc xác minh lại các hồ sơ bị ảnh hưởng. Không duyệt kết luận dựa trên trạng thái cũ mà hiển thị dữ liệu mới như thể cùng một thời điểm.

Chạy lại với cùng dữ liệu và chính sách phải cho cùng kết luận, đồng thời không tạo thêm quyền dự thi hoặc dòng danh sách trùng. Việc đổi người vận hành không được làm đổi kết quả quy tắc.

### 10.3. Phân quyền và bảo vệ thông tin

Sinh viên xem kết quả, lý do và hướng tra soát của mình. Giảng viên xác nhận dữ liệu thuộc lớp được phân công. Tài chính xác nhận căn cứ tài chính; người duyệt học vụ và khảo thí sử dụng thông tin trong phạm vi nhiệm vụ.

Danh sách công khai không nên kèm chi tiết công nợ, lý do kỷ luật hay hồ sơ hỗ trợ đặc thù. Bản giao cho phòng thi cần đủ nhận diện, tư cách, ca/phòng và chỉ dẫn được phép chia sẻ. Hồ sơ chi tiết chỉ nằm trong kênh có phân quyền.

## 11. Tiêu chí kiểm chứng nghiệp vụ

Các kiểm chứng sau dành cho bộ quy tắc giả định của Trường M; khi dùng tại cơ sở khác phải thay đầu vào và kỳ vọng theo phiên bản chính sách tương ứng.

| Tình huống | Kỳ vọng cần chứng minh |
|---|---|
| Chuyên cần đúng 16/20 và điểm đúng 4,0 | Đạt hai ngưỡng, không lỗi so sánh lớn hơn thay vì lớn hơn hoặc bằng |
| Chuyên cần 15/20, điểm đạt | KHÔNG_ĐỦ vì R2, không để điểm quá trình bù chuyên cần |
| Chuyên cần đạt, điểm chưa gửi | CHỜ_XÁC_MINH, không biến giá trị thiếu thành 0 |
| Rút đăng ký trước mốc chốt, dữ liệu học tập vẫn còn | Ngoài phạm vi thi chính; không được phục hồi bằng import danh sách lớp |
| Sinh viên K2025 đã được công nhận CS101 tương đương | Dùng CT-CS-2025.2 và quyết định công nhận, không áp CS110 của K2026 |
| Danh sách chờ được chuyển thành đăng ký hiệu lực sau lần xét | Không sửa bản cũ; xét lại theo quy định nhận thay đổi và có bản duyệt mới |
| Công nợ có giãn hợp lệ, không có hạn chế dự thi | Không tự cấm thi từ số dư |
| Thi bù có quyết định nhưng thiếu liên kết lần đăng ký gốc | Chưa đủ căn cứ xác nhận; chuyển tra soát hồ sơ |
| Bản ghi một quyền thi được gửi hai lần | Một quyền, một dòng tổ chức tương ứng; vẫn giữ dấu vết nhập liệu |
| Hai học phần trùng ca | Giữ kết luận học vụ, phát sinh xử lý lịch |
| Phúc khảo làm thay đổi căn cứ thi lại | Xét lại quyền thi lại, giữ nguyên lịch sử lần thi trước |
| Sửa điểm được duyệt sau công bố | Tạo lần xét và phiên bản điều chỉnh, thông báo đơn vị tổ chức |
| Cùng dữ liệu, cùng chính sách, chạy lại | Không đổi kết luận và không tăng số quyền dự thi |

Ngoài kết quả từng hồ sơ, cần kiểm tra khả năng giải thích: người kiểm tra có truy được nguồn đăng ký, chương trình theo khóa, dữ liệu ở mốc chốt và điều khoản dẫn đến kết luận hay không?

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Import mọi tên trong danh sách lớp, kể cả REG-04 đã rút và WAIT-05 đang chờ | Nhầm danh sách quản lý lớp với lần đăng ký hiệu lực; tạo quyền thi không có căn cứ | Sai: có tên thì cho thi. Đúng: chốt trạng thái từng lần đăng ký; lưu S04/S05 ngoài phạm vi thi chính và lý do |
| Đổi điểm chưa gửi của S06 thành 0 | Dùng giá trị mặc định thay cho dữ liệu chưa biết; kết luận không đạt sai và gây tra soát nhầm | Tách giá trị thiếu với 0 đã xác nhận; ghi CHỜ_XÁC_MINH cho S06, giao người bổ sung và xét lại sau duyệt |
| Áp tiên quyết CS110 cho người học K2025 | Lấy chương trình mới nhất thay chương trình áp dụng cho khóa; bác nhầm trường hợp đã đạt hoặc được công nhận CS101 | Nối người học với CT-CS-2025.2 và quyết định tương đương; bất thường đăng ký phải được học vụ xác minh, không tự hồi tố cấm thi |
| Tự cấm S09 vì còn khoản phải thu | Coi số dư là quyết định hạn chế; bỏ qua căn cứ giãn đã duyệt | Kiểm chứng chính sách tài chính, phạm vi và hiệu lực quyết định; trong dữ kiện mẫu S09 ĐỦ vì không có hạn chế hợp lệ |
| Xóa quyền của S01 để hết trùng lịch hoặc vừa số ghế | Trộn điều kiện học vụ với năng lực tổ chức; làm mất quyền đã được xác nhận | Giữ ĐỦ, tạo hồ sơ xung đột lịch/chờ chỗ và phương án ca/phòng được duyệt; lưu lịch sử điều chuyển |
| Ghi đè v1 sau khi sửa điểm hoặc chuyển kết quả phúc khảo | Không lưu dữ liệu đã biết và căn cứ lúc duyệt; phòng thi dùng bản cũ mà không biết thay đổi | Lập lần xét mới, bản điều chỉnh có chênh lệch, người duyệt và hiệu lực; thu hồi bản bị thay thế, xác nhận bàn giao |
| Tạo đăng ký mới và tăng số lần thi ngay khi thêm S08 | Nhầm tổ chức thi bù với học lại và sự kiện tính lần thi; sai lịch sử học tập | Giữ REG-OLD-08 cùng quyết định bảo lưu; tách quyền tham gia dự kiến với lần thi được tính theo sự kiện quy định |

## Bài thực hành

Dùng chính sách giả định EXAM-M-2026.1, chương trình CT-CS-2025.2 và bộ dữ liệu S01–S10 ở mục 8. Mỗi bài là **một nhánh độc lập xuất phát từ bản gốc v1**, không dùng kết quả của bài trước và không cộng dồn thay đổi. Bản gốc có 3 ngoài phạm vi, 3 ĐỦ, 3 KHÔNG_ĐỦ và 1 CHỜ_XÁC_MINH.

1. **Tính lại kết luận:** S06 có chuyên cần 18/20, đăng ký hiệu lực, không hạn chế; điểm quá trình vừa được duyệt là 4,2/10. Không có thay đổi khác. Hãy ghi kết luận mới, danh sách ĐỦ và bảng tổng số bốn nhóm sau khi xét lại.
2. **Kiểm chứng hạn chế:** S10 có chuyên cần 20/20, điểm 8,0; quyết định cấm thi đúng CS201 và DT-CS201-01 chỉ hết hiệu lực sau ngày thi. Người lập đề nghị bỏ qua vì điểm cao. Hãy viết kết luận kèm mã quy tắc, lý do bác/chấp nhận đề nghị và căn cứ cần có nếu muốn thay đổi hợp lệ.
3. **Tranh suất cuối và danh sách chờ:** S05 nhận thông báo còn một chỗ, nhưng nguồn đăng ký vẫn là WAIT-05 và chưa xác nhận; người khác cũng yêu cầu chỗ đó. Người học gửi ảnh thông báo để được thêm vào danh sách thi. Hãy lập bảng gồm căn cứ hiện có, căn cứ còn thiếu, đơn vị xử lý và hành động được phép của khảo thí; không tự chọn người được suất.
4. **Xử lý biên tổ chức:** S01 đã ĐỦ theo v1 nhưng trùng ca một học phần khác cũng đủ điều kiện và phòng hiện tại hết ghế. Hãy đề xuất luồng xử lý có đầu ra gồm hai quyền học vụ, hồ sơ xung đột, phương án cần phê duyệt và dữ liệu phải bàn giao sau điều chỉnh. Trả lời có được chuyển S01 thành KHÔNG_ĐỦ chỉ vì hết ghế hay không.
5. **Thiết kế thay đổi sau công bố:** S02 được sửa chuyên cần từ 15/20 thành 16/20 bằng minh chứng được duyệt; điểm 7,0 và không hạn chế. Khảo thí vẫn dùng v1 có ba người ĐỦ. Hãy lập đề xuất v2: kết luận của S02, tổng số từng nhóm, danh sách thêm/bớt, bước duyệt, bàn giao và cách giữ lịch sử. Đánh giá việc chỉ nhắn riêng cho S02 đến phòng thi.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. S06 chuyển từ CHỜ_XÁC_MINH sang ĐỦ: 18/20 = 90% đạt R2, điểm 4,2 đạt R3 và các điều kiện khác đã đạt. Danh sách ĐỦ mới là S01, S06, S08, S09. Tổng 10 hồ sơ vẫn là **3 ngoài phạm vi + 4 ĐỦ + 3 KHÔNG_ĐỦ + 0 CHỜ_XÁC_MINH**. Cần lưu lần xét mới và duyệt bản điều chỉnh vì dữ liệu dùng để kết luận đã thay đổi.
2. S10 vẫn KHÔNG_ĐỦ do R4; quyết định đang áp dụng tại đợt thi, không được bỏ qua chỉ vì điểm cao. Muốn đổi phải có quyết định thay thế/thu hồi hoặc căn cứ ngoại lệ hợp lệ từ người có thẩm quyền, đúng phạm vi và hiệu lực, rồi xét lại. Người lập không có quyền tự miễn điều kiện.
3. Căn cứ hiện có chỉ là WAIT-05 và thông báo còn chỗ; còn thiếu kết quả phân bổ và đăng ký được xác nhận có hiệu lực từ đơn vị đăng ký. Khảo thí giữ S05 ngoài phạm vi thi chính theo R1/R6, chuyển tranh chấp suất cuối đến đơn vị đăng ký, không giải quyết bằng điểm hoặc thứ tự import. Nếu đăng ký được xác nhận, phải kiểm tra hạn và điều kiện tiếp nhận muộn của trường rồi xét đủ bộ quy tắc; không tự hứa S05 được thi từ ảnh thông báo.
4. Giữ cả hai quyền dự thi, không chuyển S01 sang KHÔNG_ĐỦ. Lập hồ sơ gắn sinh viên, hai bài thi, ca trùng và thiếu chỗ; khảo thí đề xuất đổi ca hoặc bổ sung năng lực theo quy định, trình người có thẩm quyền. Sau duyệt, lưu phân bổ cũ/mới, thông báo cá nhân và bàn giao lịch/phòng cập nhật cho đơn vị coi thi. Cách này sửa vấn đề tổ chức mà không làm sai kết luận học vụ.
5. S02 đạt đúng 16/20 = 80%, điểm 7,0 và không hạn chế nên ĐỦ ở lần xét mới. Đề xuất v2 thêm S02, không bớt người; danh sách ĐỦ là S01, S02, S08, S09. Tổng là **3 ngoài phạm vi + 4 ĐỦ + 2 KHÔNG_ĐỦ + 1 CHỜ_XÁC_MINH = 10**. Giữ v1 và minh chứng sửa điểm danh, lập lần xét mới, duyệt v2 với thời điểm hiệu lực và chênh lệch. Khảo thí cập nhật danh sách phòng, xác nhận nhận v2 và ngừng dùng v1; thông báo cho S02 theo phương án đã được duyệt. Chỉ nhắn riêng không đủ vì phòng thi vẫn có thể từ chối người không nằm trên bản đang sử dụng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cặp sinh viên–mã học phần chưa đủ để định danh một quyền dự thi?
2. Một hồ sơ vừa có điều kiện không đạt đã xác nhận, vừa có dữ liệu chưa gửi thì nên lưu những gì?
3. Ngày thi nằm sau ngày ban hành chính sách mới có buộc mọi khóa dùng chính sách mới không? Vì sao?
4. Thêm tên vào danh sách đã duyệt có tự tạo một lần thi được tính không?
5. Tra soát kết luận không đủ điều kiện khác phúc khảo điểm bài thi ở điểm nào?
6. Công nhận học phần tiên quyết và công nhận toàn bộ học phần đang xét dẫn đến hai cách xử lý nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Một sinh viên có thể học lại cùng học phần, hoặc thi bù từ lần đăng ký cũ. Phải nối đúng lần đăng ký/quyết định tham gia, bài thi và đợt thi; chỉ dùng mã học phần dễ gộp mất quyền hoặc tạo bản sao.
2. Lưu mọi điều kiện không đạt, dữ liệu còn thiếu, nguồn và người xử lý. Theo quy tắc ưu tiên giả định ở bài này, lỗi không đạt độc lập cho kết luận KHÔNG_ĐỦ, nhưng không biến các điều kiện chưa biết thành đã đạt; nhờ vậy vẫn tra soát đầy đủ được.
3. Không tự suy như vậy. Cần kiểm tra điều khoản hiệu lực, chuyển tiếp và phạm vi áp dụng cho cơ sở, chương trình/khóa, loại thi; mốc quyết định có thể không phải ngày thi. Nếu chưa phân giải được, phải xác minh chính sách.
4. Không. Danh sách ghi nhận quyền tham gia và phục vụ tổ chức; sự kiện làm phát sinh lần thi được tính, kể cả xử lý vắng thi, do quy định của trường xác định. Tách hai khái niệm để không tiêu thụ sai số lần được thi.
5. Tra soát điều kiện xem lại căn cứ quyền tham gia như đăng ký, chuyên cần hoặc quyết định hạn chế. Phúc khảo xem lại kết quả bài thi đã thực hiện; nếu kết quả đổi ảnh hưởng quyền thi lại thì xét lại quyền đó, không xóa lịch sử đã thi.
6. Công nhận tiên quyết có thể là căn cứ chứng minh đăng ký hợp lệ theo chương trình áp dụng. Công nhận toàn bộ học phần đang xét có thể kết thúc nghĩa vụ học/thi nếu quyết định quy định như vậy. Phải đọc phạm vi và hiệu lực từng quyết định; công nhận một phần không tự miễn thi cuối kỳ.

</details>

## Checklist nghiệm thu

- [ ] Xác định đúng cơ sở, chương trình theo khóa, loại thi và phiên bản chính sách; có căn cứ hiệu lực/chuyển tiếp.
- [ ] Mỗi hồ sơ liên kết đúng sinh viên, lần đăng ký gốc hoặc quyết định tham gia, bài thi và đợt thi; không chỉ dùng mã học phần.
- [ ] Chốt nguồn dữ liệu và lưu phiên bản/giá trị đã dùng; phân biệt thời điểm hiệu lực với thời điểm ghi nhận.
- [ ] Loại riêng đăng ký đã rút/hủy và danh sách chờ; hồ sơ tranh suất cuối được đơn vị đăng ký xử lý, không tự chọn ở khảo thí.
- [ ] Kiểm thử đúng ngưỡng chuyên cần/điểm, mẫu số, miễn trừ và cách làm tròn; dữ liệu thiếu không bị đổi thành 0.
- [ ] Kiểm chứng quyết định cấm thi, hạn chế tài chính và miễn/giãn đúng phạm vi, đúng hiệu lực; lưu cả lý do không đạt và mục còn chờ.
- [ ] Với học lại, thi lại, thi bù hoặc công nhận tín chỉ, kiểm chứng nguồn quyền và điều kiện bảo lưu riêng; không tạo lần học/lần thi giả.
- [ ] Đối soát đủ số lượng từng nhóm và danh tính từng quyền; chạy lại cùng đầu vào không tạo thêm dòng trùng.
- [ ] Trùng lịch/thiếu ghế có hồ sơ và phương án tổ chức riêng; không làm thay đổi sai kết luận đủ điều kiện.
- [ ] Bản công bố có người duyệt, thời điểm hiệu lực, chênh lệch và xác nhận bàn giao; thay đổi sau phúc khảo/sửa điểm không ghi đè bản cũ.
- [ ] Người học chỉ xem kết quả của mình; bản coi thi không lộ công nợ, kỷ luật hoặc hồ sơ riêng tư ngoài nhu cầu nhiệm vụ.

## 13. Những điểm phải nhớ

- Quyền dự thi phải truy được về **lần đăng ký hoặc quyết định tham gia cụ thể**, không chỉ về sinh viên và mã học phần.
- Điều kiện học vụ đi cùng **cơ sở đào tạo, chương trình theo khóa và phiên bản chính sách**.
- Thiếu dữ liệu, không đạt và không thuộc phạm vi là ba tình huống khác nhau.
- Danh sách chờ chưa phải đăng ký, công nợ chưa tự tạo cấm thi, công nhận tín chỉ chưa tự tạo quyền thi.
- Học lại, thi lại, thi bù và phúc khảo cần được nối đúng lần học, lần thi và quyết định.
- Trùng lịch hoặc thiếu phòng cần sửa phương án tổ chức, không làm sai quyền học vụ.
- Danh sách đã công bố phải có phiên bản, dấu vết thay đổi và xác nhận bàn giao, để người học và đơn vị tổ chức cùng dựa trên một kết quả được duyệt.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để định hướng tra cứu, không xác nhận các ngưỡng giả định EXAM-M-2026.1 là quy định pháp luật. Khi áp dụng, phải kiểm tra bản văn còn hiệu lực, văn bản sửa đổi và quy chế/quyết định cụ thể của cơ sở đào tạo; không suy điều kiện cấm thi từ một tên văn bản.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**. Tra cứu phần đánh giá kết quả học tập, công nhận/chuyển đổi tín chỉ và trách nhiệm quy định cụ thể của cơ sở đào tạo để xác lập căn cứ xét quyền dự thi. Cổng chính thức: [moet.gov.vn](https://moet.gov.vn/).
2. **Bộ Giáo dục và Đào tạo, Thông tư 10/2016/TT-BGDĐT ban hành Quy chế công tác sinh viên đối với chương trình đào tạo đại học hệ chính quy**. Tra cứu quyền, nghĩa vụ, quy trình kỷ luật và thẩm quyền liên quan để phân biệt quyết định hợp lệ với nhãn tự gán trên danh sách; đối chiếu đúng phạm vi đào tạo của văn bản. Cổng chính thức: [moet.gov.vn](https://moet.gov.vn/).
3. **European Commission, ECTS Users’ Guide 2015**. Tra cứu đánh giá gắn với kết quả học tập, ghi nhận kết quả và công nhận tín chỉ; dùng để tham chiếu thiết kế hồ sơ căn cứ, không thay quy chế dự thi của trường tại Việt Nam. Cổng giáo dục chính thức: [education.ec.europa.eu](https://education.ec.europa.eu/).
