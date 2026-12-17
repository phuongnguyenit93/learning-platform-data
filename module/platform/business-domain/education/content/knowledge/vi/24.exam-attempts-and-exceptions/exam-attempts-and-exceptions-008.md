# Xử lý thi trực tuyến bị mất kết nối

> **Trọng tâm bài học:** Phân tích sự cố thi trực tuyến theo quyền làm bài, bằng chứng tiếp nhận và kết quả học vụ, không chỉ theo trạng thái mạng. **Nguyên tắc cốt lõi:** Giữ đúng lần thi gắn với lần đăng ký; mọi thay đổi hạn hoặc quyền thi phải có căn cứ, thẩm quyền và phiên bản chính sách của cơ sở áp dụng cho khóa.

## Mục tiêu học tập

- Phân biệt lần thi, phiên truy cập và hồ sơ sự cố khi người học kết nối lại.
- Xác định dữ liệu đã được tiếp nhận hợp lệ từ mã xác nhận, biên nhận và hạn cá nhân.
- Tính hạn sau bù từ khoảng mất quyền làm bài được xác minh và kiểm tra giới hạn tổ chức.
- Thiết kế quyết định tiếp tục, chờ xử lý hoặc thi thay thế gắn đúng cơ sở, khóa và phiên bản chính sách.
- Kiểm chứng tính nhất quán giữa quyết định, việc thực thi và kết quả được dùng cho chấm điểm, công nhận tín chỉ.

## 1. Bài toán nghiệp vụ: mất kết nối không đồng nghĩa với bỏ thi

Trong quản lý đào tạo, sự cố kết nối khi thi trực tuyến có thể ảnh hưởng đồng thời đến quyền dự thi, thời lượng làm bài, bằng chứng nộp bài, kết quả học phần và quyền khiếu nại. Câu hỏi cần giải quyết không chỉ là “cho đăng nhập lại được không?” mà là:

- Người học đang tiếp tục **lần thi hiện tại** hay được phép có **lần thi thay thế**?
- Những câu trả lời nào đã được hệ thống tiếp nhận hợp lệ?
- Khoảng gián đoạn nào thực sự làm mất quyền làm bài, và ai được quyết định bù thời gian?
- Khi chưa kết luận được sự cố, kết quả có được công bố, chuyển sang sổ điểm hoặc dùng để xét tốt nghiệp không?
- Hai người học gặp cùng một sự cố có được xử lý nhất quán không?

Bài này tập trung vào phân tích nghiệp vụ giáo dục và đào tạo, không hướng dẫn cấu hình mạng hoặc xây dựng phần mềm giám sát thi. Các con số trong ví dụ là **chính sách giả định phục vụ học tập**, không phải quy định học vụ chung hay quy định pháp luật.

## 2. Đặt sự cố vào đúng đối tượng đào tạo

Một lần kết nối lại không được làm mất quan hệ giữa người học, đăng ký học phần và lần thi.

| Đối tượng | Ý nghĩa trong bài toán | Điều không được đánh đồng |
|---|---|---|
| Học phần | Đơn vị kiến thức có mã, số tín chỉ và yêu cầu đánh giá | Không phải một phòng thi hoặc một ca thi |
| Lớp học phần | Lần tổ chức giảng dạy học phần cho một nhóm người học | Không phải một lần đăng ký cá nhân |
| Kỳ học | Khoảng tổ chức đào tạo chứa lớp học phần và kế hoạch thi | Không phải lần thi thứ nhất hoặc thứ hai |
| Lần đăng ký | Quan hệ một người học đăng ký một lớp học phần, có trạng thái và lịch sử riêng | Học lại ở kỳ sau là lần đăng ký khác |
| Đợt/ca thi | Lịch tổ chức thi với thời điểm, hình thức, phạm vi thí sinh và đề thi áp dụng | Một ca thi có thể phục vụ nhiều lớp học phần |
| Lần thi | Hồ sơ dự thi của một người học, gắn lần đăng ký và nghĩa vụ đánh giá cụ thể | Không phải một lần đăng nhập hoặc một lần nhấn nộp bài |
| Phiên truy cập | Một phiên làm việc của trình duyệt hoặc thiết bị | Đổi thiết bị không tự sinh quyền thi mới |
| Hồ sơ sự cố | Tập bằng chứng, yêu cầu và quyết định xử lý gián đoạn | Không phải kết luận vi phạm hoặc kết quả thi |

Ví dụ: người học SV026 đăng ký lớp học phần LHP-CSDL-01 trong kỳ HK1-2026, tạo lần đăng ký DK026. Lần thi LT026-01 gắn với DK026 và ca thi CSDL-CK-01. Mất kết nối rồi đăng nhập lại vẫn phải trở về LT026-01. Nếu có quyết định cho thi thay thế, hệ thống mới tạo một lần thi khác và liên kết với LT026-01.

### 2.1. Vai trò của chương trình áp dụng cho từng khóa

Hồ sơ người học cần xác định cơ sở đào tạo, khóa tuyển sinh và phiên bản chương trình áp dụng. Điều này giúp kiểm chứng rằng:

- Học phần trong lần đăng ký đáp ứng đúng học phần của chương trình, kể cả khi mã học phần đã đổi hoặc có công nhận tương đương.
- Điều kiện dự thi được xác định từ lần đăng ký hợp lệ và chính sách học vụ tương ứng, không tự suy ra từ việc truy cập được trang thi.
- Một quyết định thi thay thế không bị ghi nhầm thành học lại, đăng ký lại hoặc học thêm tín chỉ.
- Kết quả cuối cùng chỉ được công nhận vào chương trình đúng một lần theo quy tắc tích lũy tín chỉ.

Điều kiện tiên quyết và tình trạng danh sách chờ là điều kiện của quá trình đăng ký. Khôi phục phiên thi không phải dịp để cấp thêm suất lớp, chuyển người còn chờ thành đã đăng ký, hoặc đánh giá lại điều kiện tiên quyết bằng chương trình mới nhất rồi tước quyền thi đã được chốt. Nếu phát hiện sai danh sách dự thi, phải mở luồng xử lý học vụ riêng, có thẩm quyền và dấu vết quyết định.

## 3. Chốt chính sách trước khi thiết kế cách xử lý

Không tồn tại một ngưỡng mất mạng hoặc một cách tính lần thi phù hợp cho mọi cơ sở. Một bộ quy tắc khả thi phải chỉ rõ chủ thể ban hành, phiên bản, thời gian hiệu lực và phạm vi áp dụng.

### 3.1. Bộ dữ kiện giả định dùng xuyên suốt

Bài học sử dụng các dữ kiện sau:

| Thuộc tính | Giá trị giả định |
|---|---|
| Cơ sở đào tạo | Cơ sở đào tạo Minh An, viết tắt MA |
| Khóa và chương trình | K2026, chương trình CT-CNTT-K2026-v1 |
| Kỳ học và lớp học phần | HK1-2026, LHP-CSDL-01 của học phần CSDL |
| Chính sách thi | QC-KT-MA-2026.1, hiệu lực từ 01/08/2026 đến 31/07/2027, áp dụng cho ca thi trong ví dụ |
| Lịch thi cuối kỳ | Ngày 15/12/2026, từ 09:00 đến 10:00, múi giờ UTC+07:00 |
| Thời lượng gốc | 60 phút; mất kết nối không tự dừng đồng hồ |
| Kết nối lại | Trong thời gian còn quyền làm bài, tiếp tục đúng lần thi và dữ liệu đã xác nhận |
| Dấu hiệu cần rà soát | Gián đoạn được phát hiện dài hơn 3 phút; ngưỡng này mở hồ sơ, không tự kết luận lỗi hoặc tự cấp bù giờ |
| Bù thời gian | Theo khoảng mất quyền làm bài được xác minh, do trưởng ca đề nghị và người được hội đồng thi ủy quyền duyệt |
| Giới hạn tổ chức | Thời điểm kết thúc sau bù không muộn hơn 10:10; nếu không thể bảo đảm điều kiện thi, xem xét thi thay thế thay vì cố mở lại |
| Mốc tiếp nhận trả lời | Dữ liệu phải được máy chủ ghi nhận hợp lệ, có mã xác nhận, không muộn hơn hạn cá nhân đã duyệt |
| Báo sự cố | Có kênh ngoài trang thi; hạn thông thường là 10:15, hồ sơ muộn vì chính sự cố ngăn báo phải được xem xét lý do |
| Thi thay thế do sự cố | Cần quyết định; lần mới liên kết lần bị ảnh hưởng, chỉ một kết quả được dùng cho nghĩa vụ đánh giá; quyền thi được tính theo quyết định và chính sách này |

Phiên bản chính sách phải được gắn vào ca thi và hồ sơ áp dụng. Nếu chính sách thay đổi sau ngày thi, không tự động áp dụng bản mới cho hồ sơ cũ. Quyết định ngoại lệ cần nêu căn cứ và phạm vi cụ thể, không thay âm thầm phiên bản chính sách của toàn bộ thí sinh.

Giới hạn 10:10 là giới hạn tổ chức của tình huống giả định, không phải lý do để tùy tiện cắt bớt quyền được khắc phục. Nếu mất quyền làm bài vượt khả năng bù trong cửa sổ này, hội đồng phải xét phương án khác theo chính sách.

### 3.2. Các câu hỏi phải làm rõ với cơ sở đào tạo

1. Phân biệt sự cố nền tảng, mạng tại điểm thi, thiết bị cá nhân và trường hợp chưa xác định như thế nào?
2. Tiếp tục thi có cần giám thị xác nhận lại danh tính hoặc điều kiện giám sát không?
3. Bù thời gian cho từng cá nhân hay cả nhóm, căn cứ vào mất kết nối hay mất khả năng làm bài?
4. Ai có quyền mở lại bài đã kết thúc, ai có quyền thay đổi hạn nộp và ai có quyền cho thi thay thế?
5. Lần bị ảnh hưởng có tiêu hao số lần thi cho phép không? Lần thay thế được ghi nhận vào quyền thi nào?
6. Sự cố xảy ra sau khi đã nộp bài có khác sự cố trước khi nộp không?
7. Kết quả đang chờ giải quyết sự cố có được sử dụng để xét học phần tiên quyết, tiến độ hoặc tốt nghiệp không?
8. Cách tiếp nhận phúc khảo điểm và khiếu nại xử lý sự cố có tách biệt không?

Nếu cơ sở chưa có câu trả lời, đặc tả phải ghi rõ điểm đang chờ quyết định. Không biến một lựa chọn thiết kế của phần mềm thành quy chế học vụ.

## 4. Tách ba vòng đời: lần thi, kết nối và hồ sơ sự cố

### 4.1. Vòng đời lần thi

Một mô hình nghiệp vụ có thể dùng các trạng thái:

```mermaid
flowchart TD
    A["Đủ điều kiện dự thi"] --> B["Đang làm bài"]
    B --> C["Đã kết thúc làm bài"]
    C --> D{"Có sự cố chưa giải quyết?"}
    D -->|Không| E["Chờ chấm và đối soát kết quả"]
    D -->|Có| F["Chặn xác nhận kết quả, giữ trạng thái bài"]
    F --> G{"Quyết định đã thực thi và đối soát?"}
    G -->|Chưa| F
    G -->|Đã xử lý, dùng lần hiện tại| E
    G -->|Thi thay thế| H["Lưu lần cũ, liên kết lần thay thế"]
    E --> I["Kết quả được xác nhận"]
```

“Đã kết thúc làm bài” cần có lý do: người học chủ động nộp, tự kết thúc khi hết giờ hoặc kết thúc theo quyết định. Nếu lần thi không được dùng do quyết định thi thay thế, cần lưu kết luận đó và liên kết đến lần thay thế, không xóa lần cũ.

“Chờ xử lý sự cố” có thể là cờ chặn xác nhận kết quả thay vì thay thế toàn bộ trạng thái lần thi. Chẳng hạn bài đã nộp vẫn là đã nộp, nhưng kết quả chưa được chuyển chính thức sang sổ điểm.

### 4.2. Tình trạng kết nối

Trạng thái như đang liên lạc được, nghi gián đoạn hoặc đã kết nối lại chỉ mô tả khả năng trao đổi với phiên truy cập. Không có tín hiệu từ thiết bị có thể do mạng, trình duyệt đóng, thiết bị tắt hoặc dịch vụ không đáp ứng. Vì vậy:

- Không có tín hiệu không đủ để kết luận người học bỏ thi.
- Có kết nối không đủ để kết luận người học làm bài được bình thường.
- Một phiên truy cập mới không tự sinh thêm lần thi.
- Kết nối lại không tự đặt lại đồng hồ hoặc khôi phục quyền sửa bài đã nộp.

### 4.3. Vòng đời hồ sơ sự cố

```mermaid
flowchart LR
    A["Được báo hoặc phát hiện"] --> B["Đã tiếp nhận"]
    B --> C["Đang đối chiếu bằng chứng"]
    C --> D["Đã có quyết định"]
    D --> E["Thực thi quyết định"]
    E --> F{"Đối soát thành công?"}
    F -->|Chưa| G["Giữ hồ sơ mở, giao xử lý lỗi"]
    G --> E
    F -->|Có| H["Đã thực thi và thông báo"]
    H --> I["Đóng hồ sơ"]
```

Khi có khiếu nại, mở bước xem xét lại hoặc một hồ sơ liên quan, nhưng giữ nguyên lịch sử quyết định trước đó. “Đã duyệt bù 7 phút” và “hạn nộp thực tế đã được đổi” là hai sự kiện khác nhau; phải kiểm tra cả việc thực thi.

## 5. Luồng xử lý từ lúc gián đoạn đến lúc chốt kết quả

### Bước 1: Bảo toàn trạng thái đang có

Khi phát hiện không còn liên lạc được, hệ thống lưu dấu hiệu sự cố và thời điểm quan sát. Các câu trả lời đã có mã xác nhận phải được bảo toàn.

Màn hình người học nên phân biệt rõ:

- “Đã lưu trên hệ thống lúc 09:23:45 UTC+07:00” nếu có xác nhận tương ứng.
- “Chưa nhận được xác nhận lưu”.
- “Đang thử kết nối lại”.
- “Hạn làm bài hiện tại là 10:00 UTC+07:00” nếu chưa có điều chỉnh được áp dụng.

Không hiển thị “đã nộp” chỉ vì người học đã bấm nút. Không hứa dữ liệu chưa xác nhận chắc chắn sẽ được tính điểm. Nếu có lưu tạm ở thiết bị, đó là dữ liệu chờ đối chiếu, không phải bằng chứng đã nộp hợp lệ.

### Bước 2: Nhận diện đúng lần thi khi quay lại

Sau khi xác minh lại quyền truy cập, hệ thống tìm lần thi đang có của đúng người học, lần đăng ký và thành phần đánh giá. Kết quả xử lý phụ thuộc trạng thái thực tế:

- Còn thời gian, chưa nộp: khôi phục câu trả lời đã xác nhận và tiếp tục.
- Đã nộp trước khi mất kết nối: hiển thị biên nhận, không mở lại để sửa.
- Đã hết hạn: không cho tiếp tục chỉ nhờ đăng nhập lại; dẫn đến hồ sơ sự cố nếu có.
- Có quyết định bù giờ hợp lệ: áp dụng hạn mới đã được phê duyệt.
- Phát hiện nhiều thiết bị: áp dụng quy tắc sử dụng phiên truy cập, không cho nhiều phiên sửa độc lập một lần thi.

Đổi thiết bị có thể cần giám thị cho phép theo quy chế, nhưng không nên buộc tạo lần thi mới chỉ để giải quyết đăng nhập.

### Bước 3: Tiếp nhận báo cáo mà không bắt người học chờ kết luận

Nếu còn quyền làm bài, việc đang rà soát sự cố không tự chặn người học tiếp tục. Kênh báo sự cố cần dùng được khi trang thi không truy cập được, chẳng hạn kênh hỗ trợ được công bố trước ca thi.

Thông tin tối thiểu gồm mã người học, ca thi, lần thi nếu biết, thời điểm nhận thấy gián đoạn, biểu hiện lỗi, kênh báo và mong muốn khắc phục. Người học không cần cung cấp câu trả lời của bài thi qua kênh hỗ trợ.

Báo cáo nhiều lần về cùng một sự cố nên được liên kết để tránh tạo nhiều yêu cầu bù giờ. Một sự cố chung của nền tảng có thể liên kết nhiều hồ sơ cá nhân, nhưng mức ảnh hưởng của từng người vẫn cần kiểm chứng.

### Bước 4: Xác minh tác động học vụ

Người có trách nhiệm đối chiếu:

- Khoảng thời gian nền tảng hoặc người học thực sự không thể làm bài.
- Các câu trả lời được xác nhận trước, trong và sau khoảng báo sự cố.
- Thời gian còn lại, trạng thái nộp bài và tính liên tục của giám sát.
- Phạm vi ảnh hưởng: một cá nhân, một điểm thi hay toàn bộ ca.
- Bằng chứng nào đủ để quyết định ngay và điểm nào còn chưa xác định.

Phải tách **khoảng nghi mất kết nối** khỏi **khoảng mất quyền làm bài được xác minh**. Không mặc định toàn bộ khoảng giữa hai tín hiệu là thời gian cần bù, cũng không mặc định người học vẫn làm bài được chỉ vì trang còn hiển thị.

### Bước 5: Chọn và phê duyệt phương án

Các phương án thường cần mô hình hóa riêng:

1. Tiếp tục lần thi với hạn cũ.
2. Tiếp tục cùng lần thi với hạn cá nhân đã điều chỉnh.
3. Kết thúc lần thi, giữ nguyên dữ liệu hợp lệ và chờ xử lý.
4. Cho thi thay thế ở ca khác theo quyết định.
5. Không chấp nhận yêu cầu cụ thể, nêu rõ căn cứ và quyền khiếu nại.

Bù thời gian không đồng nghĩa với tăng điểm. Cho thi thay thế không đồng nghĩa với kết luận lần cũ bị điểm 0. Quyết định vi phạm, nếu có, thuộc luồng xử lý vi phạm riêng và cần căn cứ riêng.

### Bước 6: Thực thi, thông báo và đối soát

Thông báo cho người học phải nêu mã hồ sơ, quyết định, hạn làm bài hoặc lịch thi được áp dụng, phần còn chờ xử lý và cách khiếu nại. Giám thị cần biết trạng thái được phép thực thi, không chỉ đọc một ghi chú tự do.

Trước khi công nhận điểm, đối soát quyết định với trạng thái thực tế của lần thi. Không đóng hồ sơ “đã giải quyết” nếu quyết định bù giờ đã duyệt nhưng chưa được áp dụng hoặc áp dụng sau khi người học không còn cơ hội sử dụng.

## 6. Bảng quyết định theo chính sách giả định

| Tình huống | Hành động tức thời | Quyết định học vụ cần có |
|---|---|---|
| Kết nối lại khi còn giờ, bài chưa nộp | Trở về đúng lần thi, giữ hạn hiện hành | Không tự cấp thêm thời gian |
| Gián đoạn dài hơn 3 phút, nguyên nhân chưa rõ | Mở hồ sơ rà soát; cho tiếp tục nếu còn quyền | Xác minh tác động trước khi bù giờ hoặc từ chối yêu cầu |
| Sự cố nền tảng được xác minh, điều kiện thi còn bảo đảm | Khôi phục truy cập; giữ dữ liệu đã xác nhận | Duyệt khoảng bù phù hợp, trong giới hạn tổ chức |
| Sự cố vượt khả năng bù hoặc không còn điều kiện tổ chức thi công bằng | Bảo toàn bài và hồ sơ, không tự mở tiếp | Hội đồng xét thi thay thế và cách tính quyền thi |
| Mất kết nối sau khi bài đã nộp hợp lệ | Hiển thị biên nhận khi quay lại | Không mở sửa bài chỉ vì mất kết nối |
| Không nhận được phản hồi sau khi nhấn nộp | Tra cứu kết quả nộp trước khi cho thử lại | Lặp yêu cầu không được tạo hai bài nộp hoặc hai kết quả |
| Dữ liệu từ thiết bị gửi tới sau hạn, chưa có xác nhận hợp lệ trước hạn | Giữ bằng chứng để xử lý, không tự đưa vào bài chấm | Xét khiếu nại theo căn cứ; không dùng giờ thiết bị làm bằng chứng duy nhất |
| Chưa đủ bằng chứng để chốt trước thời điểm công bố điểm | Ghi rõ đang chờ xử lý, chặn xác nhận kết quả bị ảnh hưởng | Ấn định người xử lý và mốc xem xét, không mặc định điểm 0 |
| Phát sinh nghi vấn sử dụng phiên truy cập trái quy định | Bảo toàn bằng chứng; xử lý quyền truy cập theo quy chế | Mở luồng vi phạm riêng, không suy từ mất mạng ra gian lận |

Bảng này chỉ áp dụng cho bộ chính sách MA trong bài. Cơ sở khác có thể quy định bù giờ, mốc nhận bài và quyền thi khác.

## 7. Bằng chứng nào dùng cho quyết định nào?

| Bằng chứng | Có thể hỗ trợ kết luận | Giới hạn cần ghi nhận |
|---|---|---|
| Mã xác nhận lưu câu trả lời | Hệ thống đã tiếp nhận một phiên bản câu trả lời | Không chứng minh toàn bộ các thao tác khác trên thiết bị đã được lưu |
| Biên nhận nộp bài | Lần thi đã nộp và phiên bản bài nộp được ghi nhận | Màn hình “đang nộp” hoặc ảnh nút bấm không thay thế biên nhận |
| Nhật ký lỗi dịch vụ | Có lỗi nền tảng ở thời điểm và phạm vi được ghi nhận | Cần đối chiếu tác động đến chức năng làm bài, không phải mọi lỗi đều làm mất quyền làm bài |
| Khoảng mất tín hiệu từ phiên truy cập | Có giai đoạn hệ thống không liên lạc được với phiên | Không tự xác định nguyên nhân, hành vi hay toàn bộ thời gian thi bị mất |
| Ghi nhận giám thị | Diễn biến giám sát và điều kiện thi quan sát được | Phải phân biệt quan sát trực tiếp với suy đoán |
| Ảnh lỗi và mô tả của người học | Hỗ trợ dựng lại diễn biến | Giờ thiết bị có thể không khớp giờ chuẩn; không phải bằng chứng độc lập về tiếp nhận bài |
| Nhật ký quyết định và thực thi | Ai duyệt gì, lúc nào và hệ thống đã áp dụng ra sao | Quyết định không tự chứng minh hành động đã thực thi thành công |

Cần giữ riêng thời điểm sự kiện được quan sát, thời điểm người học khai báo và thời điểm cơ sở tiếp nhận báo cáo. Mọi thời điểm sử dụng để tính hạn phải có múi giờ và nguồn thời gian rõ ràng.

Chỉ thu thập dữ liệu cần thiết để xử lý sự cố. Minh chứng có thông tin sức khỏe hoặc hoàn cảnh riêng phải được hạn chế người xem. Nhân viên hỗ trợ không mặc nhiên được xem nội dung đáp án hoặc toàn bộ dữ liệu giám sát chỉ vì được phân công nhận báo cáo.

## 8. Dữ liệu nghiệp vụ tối thiểu và các bất biến

### 8.1. Hồ sơ cần lưu

| Nhóm | Dữ liệu chủ yếu |
|---|---|
| Ngữ cảnh đào tạo | Cơ sở, khóa, phiên bản chương trình, học phần, lớp học phần, kỳ học, lần đăng ký |
| Ngữ cảnh thi | Ca thi, thành phần đánh giá, lần thi, phiên bản chính sách, lịch gốc và hạn cá nhân hiện hành |
| Sự cố | Mã hồ sơ, phạm vi ảnh hưởng, khoảng thời gian khai báo, khoảng đã xác minh, nguồn và độ chắc chắn của bằng chứng |
| Bài làm | Phiên bản câu trả lời đã xác nhận, mã xác nhận, biên nhận nộp, lý do kết thúc |
| Quyết định | Phương án, căn cứ, người đề nghị, người duyệt, thời điểm, hạn mới hoặc ca thay thế, cách tính quyền thi |
| Thực thi | Hành động đã áp dụng, kết quả, thời điểm, thông báo đã gửi và lỗi còn tồn đọng |
| Liên kết kết quả | Lần thi được dùng tính điểm, lần bị thay thế nếu có, trạng thái xác nhận và hồ sơ khiếu nại liên quan |

### 8.2. Các bất biến cần kiểm tra

- Một người học không được tạo thêm lần thi chỉ bằng tải lại trang hoặc đổi thiết bị.
- Mỗi nghĩa vụ đánh giá của một lần đăng ký chỉ có một kết quả được chọn để công nhận tại một thời điểm theo chính sách.
- Câu trả lời đã được xác nhận không bị mất do phiên truy cập mới.
- Cùng một quyết định bù giờ được thực thi lại không được cộng thêm lần nữa.
- Hạn mới không ghi đè mất lịch gốc; phải truy được căn cứ điều chỉnh.
- Dữ liệu chưa được nhận hợp lệ trước hạn không tự biến thành dữ liệu đã nhận chỉ nhờ giờ tạo trên thiết bị.
- Thi thay thế giữ liên kết lịch sử; không xóa lần cũ để che việc có sự cố.
- Cờ “đã thay thế” không được làm mất dữ liệu phục vụ khiếu nại, trong thời hạn lưu trữ của cơ sở.
- Một quyết định thay thế hoặc sửa kết quả đã công bố phải xác định những nghiệp vụ phụ thuộc cần cập nhật.

Các bất biến này giúp phát hiện cả sai sót vận hành và sai lệch giữa quyết định học vụ với dữ liệu phần mềm.

## Sản phẩm mẫu: gián đoạn bảy phút

### 9.1. Bối cảnh và dữ kiện đầu vào

Theo chính sách giả định ở mục 3, SV026 đang làm LT026-01 của lần đăng ký DK026:

1. 09:00: bắt đầu làm bài, hạn ban đầu 10:00.
2. 09:23:45: hệ thống xác nhận lưu câu 12.
3. 09:24:00–09:31:00: nhật ký dịch vụ và xác nhận vận hành chứng minh chức năng làm bài của nhóm này không sử dụng được.
4. 09:24:10: thiết bị ghi tạm một thay đổi ở câu 13 nhưng không có mã xác nhận.
5. 09:31:00: truy cập được trở lại; điều kiện giám sát được giám thị xác nhận còn đáp ứng.
6. 09:40:00: quyết định bù 7 phút được duyệt và thực thi, hạn cá nhân đổi thành 10:07.
7. Người học nhận biên nhận nộp bài hợp lệ lúc 10:06:58.
8. 10:08:00: người học tải lại trang và nhấn nộp lần nữa.

Các quyết định cần chốt:

- Có bao nhiêu lần thi? Có cần tạo lần đăng ký mới không?
- Khi vừa kết nối lại, người học có ngay 36 phút còn lại không?
- Thay đổi câu 13 lúc 09:24:10 có được tính là đã lưu không?
- Hạn mới được tính từ đâu và còn trong giới hạn tổ chức không?
- Lần nhấn nộp lúc 10:08 phải xử lý thế nào?

### 9.2. Kết quả xử lý đầu-cuối

**Định danh:** vẫn chỉ có LT026-01 gắn DK026. Không có lần đăng ký mới, không có học lại và không sinh tín chỉ mới.

**Thời gian:** lúc 09:31, trước khi có quyết định, hạn vẫn là 10:00 nên còn 29 phút theo hạn hiện hành. Hệ thống không được tự thông báo đã được bù 7 phút. Khi quyết định được áp dụng lúc 09:40, hạn đổi thành 10:07, còn 27 phút kể từ thời điểm đó.

**Cách tính bù:** khoảng mất quyền làm bài được xác minh là 7 phút. Hạn mới là 10:00 + 7 phút = 10:07, không vượt 10:10. Tổng cửa sổ có thể làm bài là 24 phút trước sự cố và 36 phút sau khi khôi phục, bằng 60 phút, giả sử không phát sinh gián đoạn khác. Đây là kiểm tra cửa sổ được phép làm bài, không khẳng định người học đã thực sự thao tác đủ từng phút.

**Dữ liệu:** câu 12 đã có xác nhận nên phải khôi phục được. Thay đổi câu 13 chưa được xác nhận không được mô tả là đã lưu trên hệ thống. Người học có thể gửi lại thay đổi trong thời gian còn quyền làm bài; khi đó mốc xác nhận mới là căn cứ tiếp nhận. Không lùi ngày giờ nhận để giả vờ dữ liệu đã tới lúc 09:24:10.

**Nộp bài:** biên nhận 10:06:58 nằm trong hạn 10:07. Nhấn lại lúc 10:08 phải trả về trạng thái và biên nhận của bài đã nộp, không tạo lần thi thứ hai, không sửa bài và không biến bài đã nộp đúng hạn thành nộp muộn.

### 9.3. Biến thể cần phân biệt

- Nếu chỉ có khoảng mất tín hiệu 09:24–09:31 nhưng không đủ bằng chứng mất khả năng làm bài, không được tự lấy 7 phút làm mức bù đã duyệt. Cần giữ hồ sơ mở và thông báo điều gì đang chờ xác minh.
- Nếu sự cố kéo dài đến 09:50, thời lượng mất là 26 phút. Hạn cần để bù đủ sẽ là 10:26, vượt cửa sổ tổ chức 10:10. Không tự cấp 10 phút rồi coi như giải quyết xong; phải xét phương án thi thay thế hoặc phương án khác đúng thẩm quyền.
- Nếu bài đã nộp hợp lệ lúc 09:23, mất kết nối sau đó không tạo quyền tiếp tục sửa đáp án.
- Nếu phải thi thay thế, ca mới phải được kiểm tra trùng lịch thi và điều kiện tổ chức. Đây là bố trí lại quyền thi, không phải tranh suất lớp học phần hoặc đưa người học vào danh sách chờ của lớp mới.

### 9.4. Hồ sơ đầu ra và tiêu chí bàn giao

Sản phẩm nghiệp vụ sau xử lý có thể bàn giao dưới dạng bản ghi quyết định sau. Mã hồ sơ, mã quyết định và mã biên nhận dưới đây là định danh giả định bổ sung cho chính ví dụ này; chúng không tạo thêm lần đăng ký hoặc lần thi.

| Trường | Giá trị cần ghi nhận |
|---|---|
| Hồ sơ và đối tượng | SC-MA-026; SV026; DK026; LT026-01; ca CSDL-CK-01 |
| Căn cứ áp dụng | MA; K2026; CT-CNTT-K2026-v1; QC-KT-MA-2026.1 |
| Khoảng xác minh | 15/12/2026, 09:24:00–09:31:00 UTC+07:00, mất khả năng làm bài; bằng chứng dịch vụ và xác nhận vận hành |
| Quyết định | QD-MA-026: bù 7 phút, giữ LT026-01; trưởng ca đề nghị, người được hội đồng thi ủy quyền duyệt lúc 09:40 |
| Thực thi | Thành công lúc 09:40; lưu hạn gốc 10:00 và hạn cá nhân 10:07; không cộng lại khi nhận lặp QD-MA-026 |
| Dữ liệu bài làm | Câu 12 có xác nhận; thay đổi câu 13 lúc 09:24:10 chưa được xác nhận, không giả định đã nhận |
| Kết thúc | Biên nhận BN-MA-026 lúc 10:06:58; lần nhấn nộp 10:08 trả cùng biên nhận, không mở sửa |
| Chuyển xử lý tiếp | Chuyển đúng phiên bản bài nộp sang chấm; chưa đặt điểm hay công nhận tín chỉ chỉ từ quyết định bù giờ |
| Điều kiện đóng sự cố | Đối soát hạn, dữ liệu đã xác nhận, biên nhận và thông báo thành công; nếu còn tranh chấp dữ liệu thì giữ hồ sơ mở hoặc liên kết hồ sơ xem xét riêng |

Bộ tiêu chí chấp nhận đi kèm hồ sơ:

| Mã | Cho trước / Khi / Thì |
|---|---|
| AC-01 | **Cho trước** LT026-01 chưa nộp, dữ liệu câu 12 có xác nhận; **khi** SV026 quay lại lúc 09:31; **thì** khôi phục cùng LT026-01, hiển thị hạn 10:00 và 29 phút còn lại, không hứa bù trước duyệt. |
| AC-02 | **Cho trước** QD-MA-026 đã duyệt; **khi** thực thi thành công lúc 09:40 hoặc nhận lại cùng quyết định; **thì** hạn là 10:07, truy được hạn gốc và không thành 10:14. |
| AC-03 | **Cho trước** BN-MA-026 đã ghi nhận đúng hạn; **khi** nhấn nộp lại lúc 10:08; **thì** trả biên nhận cũ, bài không sửa và vẫn là nộp đúng hạn. |
| AC-04 | **Cho trước** biến thể sự cố kết thúc 09:50, cần bù đến 10:26; **khi** xét phương án; **thì** không tự giới hạn bù thành 10 phút rồi đóng hồ sơ, mà chuyển hội đồng xét phương án bảo đảm quyền thi. |

Ba điểm phân tích thiết kế:

1. **Giữ định danh thay vì tạo lại:** LT026-01 gắn DK026 bảo toàn dữ liệu và nghĩa vụ đánh giá; đổi phiên truy cập không làm tăng số lần thi hoặc tín chỉ.
2. **Tách duyệt khỏi thực thi:** chỉ bản ghi duyệt chưa bảo đảm người học sử dụng được thời gian bù. Đối soát thực thi và thông báo là điều kiện đóng sự cố, tránh giải quyết trên giấy.
3. **Tách bằng chứng tiếp nhận khỏi giờ thiết bị:** câu 13 có thể được gửi lại trong hạn, nhưng không được gán mốc nhận giả. Thiết kế này vừa bảo vệ câu đã xác nhận vừa không mở lối hợp thức hóa bài gửi muộn.

## 10. Thi thay thế, học lại và phúc khảo không phải một luồng

### 10.1. Thi thay thế do sự cố

Quyết định phải chỉ rõ lần thi nào bị ảnh hưởng, vì sao không tiếp tục được, lần thay thế nào được tạo và lần nào được dùng cho kết quả cuối cùng. Phải nêu cách tính quyền thi theo chính sách áp dụng: có tiêu hao quyền thi hay không, thuộc quyền thi nào, có giới hạn hoặc điều kiện bổ sung nào.

Trong ví dụ MA, khi cho thi thay thế do sự cố, lần mới không được tạo thêm một kết quả công nhận độc lập cho cùng nghĩa vụ đánh giá. Lần cũ vẫn được lưu nhưng không đồng thời đóng góp điểm. Không suy ra rằng mọi cơ sở đều áp dụng cách tính này.

### 10.2. Học lại

Học lại là tham gia một lần đăng ký khác theo chính sách đào tạo, có thể phát sinh nghĩa vụ học tập, đánh giá và học phí mới. Không chuyển người học sang “học lại” chỉ để hệ thống có một chỗ tạo bài thi khác. Nếu yêu cầu học lại, phải có căn cứ học vụ độc lập với thao tác khôi phục thi.

### 10.3. Khiếu nại sự cố và phúc khảo điểm

Khiếu nại sự cố xem xét quyền làm bài, dữ liệu được tiếp nhận và quyết định khắc phục. Phúc khảo xem xét việc chấm hoặc tổng hợp điểm theo phạm vi được quy định. Hai hồ sơ có thể liên quan nhưng không thay thế nhau.

Ví dụ, câu trả lời đã được xác nhận trước hạn nhưng không xuất hiện trong bản bài đưa đi chấm là vấn đề cần đối soát dữ liệu và quy trình chấm. Việc người học cho rằng đáp án của mình xứng đáng nhiều điểm hơn lại thuộc phạm vi xem xét chấm điểm. Mỗi kết luận cần chỉ ra tác động tới kết quả chính thức và những nơi đã dùng kết quả đó.

## 11. Tác động sau thi và kiểm soát công nhận kết quả

Một sự cố chưa được giải quyết có thể ảnh hưởng tới điểm học phần, học phần tiếp theo, học bổng hoặc xét tốt nghiệp. Phân tích cần chỉ rõ trạng thái nào được sử dụng ở từng bước, không gom mọi tình trạng vào một giá trị điểm.

- **Sổ điểm:** phân biệt điểm tạm tính, chưa có kết quả, đang xử lý sự cố và điểm đã xác nhận. Không dùng 0 để đại diện cho mọi trường hợp chưa kết luận.
- **Công nhận tín chỉ:** chỉ công nhận theo lần đăng ký, học phần và chương trình áp dụng. Thi thay thế không làm tăng số tín chỉ tích lũy.
- **Học phí và lệ phí:** nếu thi thay thế có hoặc không có phí theo chính sách, ghi rõ căn cứ; không tự sinh phí thi lại chỉ vì có thêm mã lần thi.
- **Xét tốt nghiệp:** kết quả đang bị chặn xác nhận phải được hiển thị đúng là hồ sơ còn chờ, thay vì âm thầm coi người học không đạt. Cách xử lý đợt xét do cơ sở quy định.
- **Sửa kết quả đã công bố:** giữ lịch sử trước và sau sửa, thông báo đúng đối tượng và cập nhật các quyết định phụ thuộc theo quy trình của cơ sở.

## 12. Bộ tiêu chí nghiệm thu nghiệp vụ

| Ca kiểm tra | Kết quả mong đợi theo chính sách giả định |
|---|---|
| Tải lại trang sau gián đoạn | Vẫn cùng lần thi, không mất câu trả lời đã xác nhận |
| Hai phiên truy cập cùng yêu cầu khôi phục | Không tạo hai lần thi hoặc hai bài nộp độc lập |
| Mất mạng khi còn 20 phút, chưa có quyết định | Hạn vẫn như cũ; thời gian không tự dừng |
| Quyết định bù 7 phút bị gửi thực thi lại | Hạn vẫn 10:07, không thành 10:14 |
| Quyết định có thời gian hiệu lực nhưng thực thi thất bại | Hồ sơ chưa được coi đã khắc phục; có người nhận xử lý lỗi |
| Câu trả lời được ghi nhận đúng 10:07:00 | Được tiếp nhận nếu thỏa các điều kiện khác, vì chính sách dùng “không muộn hơn” hạn |
| Câu trả lời lần đầu được ghi nhận lúc 10:07:01 | Không tự đưa vào bài hợp lệ; bảo toàn bằng chứng nếu có tranh chấp |
| Nhấn nộp không nhận phản hồi, nhưng hệ thống đã có biên nhận | Lần thử lại trả đúng biên nhận cũ |
| Có sự cố nền tảng chung | Xác định nhóm bị ảnh hưởng, không tùy tiện cộng giờ cho mọi người hoặc chỉ người gửi yêu cầu trước |
| Không đủ bằng chứng vào ngày công bố | Ghi trạng thái đang chờ và trách nhiệm xử lý, không tự chốt điểm 0 |
| Cho thi thay thế | Lần cũ được giữ, có liên kết quyết định, chỉ một kết quả được dùng cho nghĩa vụ đánh giá |
| Lịch thay thế trùng một ca thi khác | Phát hiện xung đột và chuyển xử lý lịch, không buộc người học chọn bằng thao tác đăng nhập |
| Chính sách mới ban hành sau ca thi | Hồ sơ vẫn truy được chính sách đã áp dụng, không tự tính lại bằng bản mới |
| Khiếu nại được chấp nhận sau khi đã có điểm | Có lịch sử điều chỉnh và đối soát các nghiệp vụ đã sử dụng điểm |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Coi ngắt kết nối là thi thất bại, tự ghi điểm 0 | Nhầm tín hiệu kỹ thuật với kết luận học vụ, có thể tước quyền thi | Ghi dấu hiệu sự cố, xác minh tác động; giữ trạng thái chờ nếu chưa có kết luận thay vì điểm 0. |
| Tạo lần thi mới mỗi khi đăng nhập lại | Nhầm phiên truy cập với lần thi, gây sai số lần thi và nguy cơ nhiều kết quả | Tra SV + DK + nghĩa vụ đánh giá để trở về LT hiện tại; chỉ tạo lần thay thế từ quyết định được phép. |
| Cộng giờ theo số lần báo lỗi | Báo cáo trùng bị coi là sự cố độc lập, một người được bù lặp | Liên kết báo cáo cùng sự cố; xác minh khoảng ảnh hưởng và chỉ áp dụng một lần cho mỗi quyết định, ví dụ 10:07 không thành 10:14. |
| Tin hoàn toàn đồng hồ thiết bị | Thời điểm gõ đáp án bị nhầm là thời điểm hệ thống tiếp nhận | Dùng xác nhận nhận hợp lệ và giờ chuẩn có múi giờ; giữ ảnh thiết bị làm minh chứng phụ, không lùi mốc nhận. |
| Cho giám thị tùy ý sửa hạn để xử lý nhanh | Vượt thẩm quyền, thiếu căn cứ và khó bảo đảm công bằng giữa thí sinh | Lưu đề nghị của trưởng ca, duyệt của người được ủy quyền và kết quả thực thi; không dùng ghi chú tự do thay quyết định. |
| Mở lại bài đã nộp hợp lệ sau mất kết nối | Biến hỗ trợ truy cập thành quyền sửa đáp án ngoài hạn | Chỉ hiển thị biên nhận; nếu có căn cứ xem xét lại thì mở hồ sơ có thẩm quyền, không tự mở sửa. |
| Áp dụng quy chế mới nhất cho mọi khóa | Mất dấu phạm vi và thời gian hiệu lực, có thể thay quyền thi đã chốt | Gắn MA + K2026 + CT-CNTT-K2026-v1 + QC-KT-MA-2026.1 vào hồ sơ, lưu riêng căn cứ của ngoại lệ. |
| Chốt điểm trước rồi xử lý sự cố sau mà không đánh dấu | Kết quả chưa chắc chắn đã bị dùng cho tiến độ, tín chỉ hoặc tốt nghiệp | Chặn xác nhận phần bị ảnh hưởng; giao người xử lý và mốc xem xét, đối soát nghiệp vụ phụ thuộc khi sửa. |
| Gom khiếu nại sự cố vào phúc khảo điểm | Bỏ sót quyền làm bài và dữ liệu chưa từng được đưa đi chấm | Tách hồ sơ sự cố với hồ sơ phúc khảo, liên kết khi liên quan; nêu rõ kết luận nào sửa dữ liệu, quyền thi hoặc điểm. |
| Xóa lần cũ khi có lần thay thế | Mất lịch sử, không giải trình được quyền thi và kết quả được chọn | Giữ LT cũ, quyết định và liên kết LT mới; chỉ định một kết quả dùng cho cùng nghĩa vụ đánh giá theo chính sách. |

## Bài thực hành

Các bài độc lập, dùng bộ chính sách MA tại mục 3 nếu không nêu bổ sung. Thời điểm trong đề theo UTC+07:00, ngày thi gốc là 15/12/2026; không cộng sự cố hoặc quyết định giữa các bài.

### Bài 1. Khôi phục đúng đối tượng

SV027 có DK027 hợp lệ của LHP-CSDL-01, lần thi LT027-01 bắt đầu 09:00, hạn 10:00, chưa nộp. Câu 8 đã được xác nhận lúc 09:39:50. Mất kết nối từ 09:40 đến 09:42; quay lại bằng phiên truy cập khác lúc 09:42, giám thị xác nhận điều kiện tiếp tục. Chưa có quyết định bù giờ.

**Đầu ra:** lập bảng 5 dòng xác định lần đăng ký, lần thi, dữ liệu khôi phục, hạn hiện hành và thời gian còn lại; ghi thêm một hành động không được phép làm khi khôi phục.

### Bài 2. Ranh giới tiếp nhận và nộp lặp

LT028-01 của DK028 đã được bù giờ hợp lệ, hạn cá nhân 10:07:00. Xét hai nhánh độc lập:

- **Nhánh A:** bài được tiếp nhận hợp lệ và có biên nhận đúng 10:07:00; SV028 nhấn nộp lại 10:08:00.
- **Nhánh B:** chưa có biên nhận; thiết bị ghi đáp án lúc 10:06:59, máy chủ lần đầu nhận dữ liệu lúc 10:07:01.

**Đầu ra:** bảng so sánh A/B về tính đúng hạn, hành động khi quay lại và bằng chứng cần giữ. Giải thích vì sao không dùng giờ thiết bị để chuyển B thành A.

### Bài 3. Quyết định đúng nhưng thực thi thất bại

SV029 có LT029-01, hạn gốc 10:00. Khoảng mất quyền làm bài 09:24–09:31 đã được xác minh, giám sát còn bảo đảm. Người có thẩm quyền duyệt QD-MA-029 bù 7 phút lúc 09:40 nhưng cập nhật hạn thất bại. Đến 09:59, hạn đang thực thi vẫn là 10:00. Nhân viên ghi “đã xử lý” và định đóng hồ sơ; chưa có biên nhận nộp bài.

**Đầu ra:** bảng phân biệt quyết định, trạng thái thực thi, hạn đang có và điều kiện đóng hồ sơ; đề xuất cách xử lý ngay và cách xử lý nếu việc áp dụng muộn khiến người học không còn sử dụng được quyền bù. Nêu kiểm soát tránh cộng bù lặp khi thử thực thi lại.

### Bài 4. Thi thay thế và kiểm soát kết quả

SV030 thuộc K2026, CT-CNTT-K2026-v1, có DK030 hợp lệ và LT030-01 của LHP-CSDL-01. Mất quyền làm bài được xác minh từ 09:15 đến 09:45; hạn gốc 10:00, giới hạn tổ chức vẫn 10:10. Có hai ca thay thế đủ điều kiện tổ chức: A ngày 16/12 từ 08:00–09:00 trùng ca khác của SV030 từ 08:30–09:30; B ngày 17/12 từ 09:00–10:00 không trùng. Hội đồng chấp thuận phương án thi thay thế không tiêu hao thêm quyền thi do sự cố này, nhưng chưa chốt ca và chưa nêu phí. SV030 đang nằm trong danh sách chờ một lớp CSDL ở kỳ sau, chưa tạo lần đăng ký cho lớp đó.

**Đầu ra:** dự thảo quyết định 6 dòng: lý do không bù tiếp trong ca gốc, ca đề xuất, định danh LT030-02 và liên kết DK030/LT030-01, cách tính quyền thi, kết quả được dùng và điểm cần làm rõ về phí. Thêm hai tiêu chí nghiệm thu bảo đảm danh sách chờ kỳ sau và công nhận tín chỉ không bị sửa nhầm.

## Câu hỏi tự kiểm tra

1. Vì sao cần tách vòng đời lần thi khỏi vòng đời hồ sơ sự cố, thay vì đổi mọi trạng thái thành “mất mạng”?
2. Một khoảng không có tín hiệu từ thiết bị chứng minh được điều gì và chưa chứng minh được điều gì?
3. Vì sao chính sách phải gắn với cơ sở và phiên bản áp dụng tại ca thi, không chỉ lưu một liên kết tới quy chế mới nhất?
4. Khi nào cần xem xét thi thay thế thay vì tiếp tục cùng lần thi, và vì sao không tự chuyển sang học lại?
5. Khiếu nại câu đã có xác nhận nhưng thiếu trong bản đưa đi chấm khác phúc khảo chấm điểm ở điểm nào?
6. Vì sao nhân viên nhận báo cáo sự cố không mặc nhiên được xem toàn bộ đáp án và dữ liệu giám sát?

## Đáp án gợi ý

<details>
<summary>Đáp án bài thực hành 1–4</summary>

**Bài 1.** Bảng kết quả: lần đăng ký **DK027**; lần thi **LT027-01**; khôi phục **câu 8 đã xác nhận**; hạn **10:00**; thời gian còn lại lúc 09:42 là **18 phút**. Không tự tạo LT mới hoặc đặt lại 60 phút, vì phiên truy cập mới không phải quyền thi mới. Khoảng mất kết nối 2 phút không tự tạo quyết định bù; nếu có yêu cầu vẫn ghi nhận và xử lý theo căn cứ, không suy ra rằng dưới ngưỡng rà soát thì mọi khiếu nại đều vô hiệu.

**Bài 2.** Nhánh A đúng hạn vì chính sách chấp nhận tiếp nhận hợp lệ **không muộn hơn** hạn; lần nhấn lại trả cùng biên nhận, không tạo bài mới hoặc mở sửa. Giữ biên nhận, mốc nhận và dấu vết yêu cầu lặp. Nhánh B lần đầu được nhận sau hạn 1 giây nên không tự nhập vào bài hợp lệ; giữ dữ liệu, mốc máy chủ, khai báo và giờ thiết bị để xem xét nếu có khiếu nại. Giờ thiết bị chỉ phản ánh một sự kiện tại thiết bị, không chứng minh việc tiếp nhận trước hạn, nên không lùi giờ nhận để hợp thức hóa B.

**Bài 3.** Quyết định là **đã duyệt bù 7 phút**; thực thi là **thất bại**; hạn đang có là **10:00**, không được thông báo đã sử dụng được hạn 10:07; điều kiện đóng **chưa đạt**. Giao người xử lý lỗi ngay, giữ bằng chứng và thông báo rõ trạng thái. Thử áp dụng lại đúng QD-MA-029 theo hạn đích **10:07**, không cộng 7 phút vào bất kỳ hạn hiện tại nào mỗi lần nhận lệnh. Chỉ đóng sau đối soát thực thi và khả năng sử dụng quyền bù. Nếu áp dụng muộn làm mất cơ hội sử dụng, chuyển người có thẩm quyền xét phương án bảo đảm quyền thi thực tế; không coi việc cập nhật hạn trong quá khứ là đã khắc phục, không tự ghi điểm 0 hoặc tự cấp ca thay thế.

**Bài 4.** Dự thảo 6 dòng có thể là:

1. Mất quyền làm bài 30 phút, hạn cần bù đủ là **10:30**, vượt **10:10**; không tự cắt bù thành 10 phút rồi đóng hồ sơ.
2. Đề xuất **ca B, 17/12/2026, 09:00–10:00 UTC+07:00**, vì ca A trùng lịch của SV030; cần người có thẩm quyền chốt ca và thông báo.
3. Sau khi chốt, tạo **LT030-02** của **DK030**, liên kết **LT030-01** cùng quyết định; giữ lịch sử và bài làm lần cũ.
4. Ghi rõ theo quyết định của hội đồng: thi thay thế sự cố này **không tiêu hao thêm quyền thi**; không biến thành quy tắc cho mọi cơ sở hoặc mọi ca.
5. LT030-01 được đánh dấu bị thay thế; chỉ kết quả đủ điều kiện của LT030-02 được chọn cho nghĩa vụ đánh giá này sau chấm và xác nhận, không đồng thời cộng cả hai.
6. Yêu cầu làm rõ căn cứ **phí/lệ phí** của MA và phạm vi quyết định, không tự phát sinh phí chỉ vì có thêm mã LT.

Hai tiêu chí nghiệm thu: (a) thao tác thi thay thế không chuyển người trong danh sách chờ kỳ sau thành đã đăng ký, không chiếm suất cuối và không tạo DK mới; (b) đối soát theo **CT-CNTT-K2026-v1** chỉ công nhận kết quả của cùng nghĩa vụ đánh giá một lần, không tăng tín chỉ từ số lượng mã LT. Không đánh giá lại điều kiện tiên quyết của DK030 bằng một phiên bản chương trình mới không áp dụng.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Lần thi lưu quyền làm bài và trạng thái bài; hồ sơ sự cố lưu bằng chứng, quyết định và thực thi. Tách chúng giữ được sự thật “bài đã nộp nhưng kết quả đang bị chặn xác nhận”, tránh mở sửa bài hoặc mất biên nhận chỉ vì còn khiếu nại.
2. Khoảng đó cho thấy hệ thống không liên lạc được với phiên truy cập, chưa chứng minh nguyên nhân, toàn bộ thời gian không thể làm bài hoặc hành vi gian lận. Phải đối chiếu dịch vụ, dữ liệu bài và quan sát giám thị trước khi quyết định.
3. Quyền thi và cách khắc phục phải truy được theo phạm vi, hiệu lực và căn cứ đã áp dụng. Một liên kết luôn trỏ bản mới nhất có thể thay nội dung về sau, làm mất khả năng giải trình quyết định cũ.
4. Cần xem xét khi không thể bù đủ trong cửa sổ tổ chức hoặc không còn bảo đảm điều kiện thi công bằng. Học lại là lần đăng ký khác, có nghĩa vụ và có thể có phí mới; không được dùng như cách tạo chỗ chứa một lần thi thay thế.
5. Trường hợp câu đã xác nhận bị thiếu cần đối soát dữ liệu tiếp nhận và phiên bản đưa đi chấm; phúc khảo xem xét việc chấm hoặc tổng hợp điểm. Có thể liên kết hai hồ sơ nhưng không bỏ qua nguyên nhân dữ liệu bằng cách chỉ yêu cầu chấm lại bản đang thiếu.
6. Quyền nhận báo cáo chỉ đòi hỏi dữ liệu cần cho công việc tiếp nhận; xem đáp án hoặc toàn bộ giám sát có thể lộ nội dung thi và thông tin riêng không cần thiết. Cần giới hạn quyền theo nhiệm vụ, giữ dấu vết truy cập và chuyển phần chuyên môn cho người được phép.

</details>

## Checklist nghiệm thu

- [ ] Truy được cơ sở, khóa, chương trình áp dụng và phiên bản chính sách cho từng hồ sơ; không thay bằng bản mới nhất một cách âm thầm.
- [ ] Kết nối lại hoặc đổi thiết bị trở về đúng lần thi và lần đăng ký, không tự tạo quyền thi mới.
- [ ] Khôi phục đủ câu trả lời đã có xác nhận; phân biệt rõ dữ liệu chỉ lưu tạm tại thiết bị.
- [ ] Hạn gốc, hạn cá nhân, múi giờ, quyết định và kết quả thực thi được lưu riêng, tính lại được mức bù.
- [ ] Mức bù dựa trên khoảng mất quyền làm bài được xác minh, không dựa vào số báo cáo hoặc riêng khoảng mất tín hiệu.
- [ ] Thử nhận lặp cùng quyết định không cộng bù lần hai; thử nộp lặp không sinh bài nộp hoặc kết quả độc lập.
- [ ] Kiểm tra mốc đúng hạn và sau hạn một giây; không dùng giờ thiết bị để lùi giờ nhận.
- [ ] Phương án vượt cửa sổ tổ chức hoặc thực thi quá muộn được chuyển đúng thẩm quyền; hồ sơ không đóng khi quyền khắc phục chưa sử dụng được.
- [ ] Ca thi thay thế được kiểm tra trùng lịch và điều kiện tổ chức; giữ LT cũ, liên kết LT mới và cách tính quyền thi.
- [ ] Thi thay thế không làm thay đổi danh sách chờ, tranh suất lớp kỳ sau, tạo học lại hoặc công nhận tín chỉ trùng.
- [ ] Kết quả đang chờ sự cố không bị thay bằng điểm 0; phân biệt khiếu nại sự cố với phúc khảo và đối soát nơi đã dùng điểm khi sửa.
- [ ] Kênh báo ngoài trang thi đã được công bố; thông báo có hạn hiện hành, phần còn chờ và quyền khiếu nại, quyền xem minh chứng được giới hạn theo nhiệm vụ.

## 14. Kết luận

Xử lý mất kết nối trong thi trực tuyến là bảo vệ một quyền đánh giá học tập có điều kiện, không chỉ khôi phục truy cập. Một mô hình tốt giữ nguyên định danh lần thi, phân biệt dữ liệu đã xác nhận với dữ liệu đang chờ, tách bằng chứng khỏi kết luận và chỉ thay đổi thời lượng hoặc quyền thi bằng quyết định có thẩm quyền.

Mọi phương án phải truy được về cơ sở đào tạo và phiên bản chính sách cụ thể; mọi kết quả cuối cùng phải gắn đúng lần đăng ký và chương trình áp dụng cho khóa. Làm được như vậy mới tránh biến một sự cố kết nối thành mất quyền thi, phát sinh học phí sai hoặc công nhận tín chỉ trùng.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo — Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra cứu khung về đánh giá kết quả học tập và trách nhiệm quy định cụ thể của cơ sở; khi áp dụng phải đối chiếu văn bản, hiệu lực và quy chế của đúng cơ sở. Cổng chính thức: [moet.gov.vn](https://moet.gov.vn/). Văn bản này không thay thế bộ chính sách MA giả định trong bài.
2. **Moodle Documentation — Quiz settings và Quiz FAQ.** Tra cứu cách một nền tảng khảo thí mô tả thời lượng, thời điểm đóng, trạng thái lần làm bài và xử lý nộp bài để đặt câu hỏi đối soát; chọn đúng tài liệu phiên bản Moodle của cơ sở, không biến mặc định sản phẩm thành quy định học vụ. Tài liệu chính thức: [docs.moodle.org](https://docs.moodle.org/).
3. **1EdTech — Question & Test Interoperability (QTI), phiên bản 3.** Tra cứu mô hình trao đổi câu hỏi, bài kiểm tra và dữ liệu trả lời khi đặc tả dữ liệu bài thi; chuẩn trao đổi không tự quyết định ai được bù giờ, được thi thay thế hay được công nhận tín chỉ. Trang tổ chức và danh mục chuẩn chính thức: [1edtech.org](https://www.1edtech.org/).
