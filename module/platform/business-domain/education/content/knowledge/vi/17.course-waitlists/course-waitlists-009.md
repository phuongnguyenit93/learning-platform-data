# Tăng sĩ số và phân bổ phần chỗ mới

> **Trọng tâm bài học:** Chuyển phần sức chứa tăng thêm đã có hiệu lực thành chỗ học được phân bổ đúng quỹ, đúng thứ tự và đúng điều kiện học vụ.
> **Nguyên tắc cốt lõi:** Chỉ cấp chỗ khi còn hạn mức thực sự sau khi trừ đăng ký và lời mời đang giữ; mọi quyết định phải truy nguyên được về hồ sơ tăng sĩ số, chương trình theo khóa và phiên bản chính sách của cơ sở đào tạo.

## Mục tiêu học tập

- Phân biệt tăng sức chứa lớp học phần với chuyển quỹ, giải phóng chỗ và mở thêm lớp.
- Tính số chỗ có thể cấp từ C, E, H và kiểm chứng hạn mức của từng quỹ.
- Xây dựng thứ tự phân bổ phần tăng có kiểm tra lại tiên quyết, trùng lịch và quyền học lại theo chương trình áp dụng.
- Xử lý sự kiện lặp, tranh suất cuối, lời mời hết hạn và xung đột phiên bản sức chứa mà không cấp trùng chỗ.
- Lập dấu vết quyết định và tiêu chí nghiệm thu để giải thích kết quả cấp chỗ cho từng người học.

## 1. Vấn đề nghiệp vụ

Một lớp học phần đã đủ người, danh sách chờ còn dài, khoa đề nghị nâng sĩ số từ 40 lên 46. Sáu chỗ mới không đương nhiên thuộc về sáu người đang đứng đầu danh sách, cũng không nên trở thành sáu chỗ đăng ký tự do ngay sau khi sửa con số trên màn hình.

Cần trả lời đồng thời:

- Việc tăng sĩ số đã được đúng người phê duyệt và đã có hiệu lực chưa?
- Phòng học, nhóm thực hành, giảng viên và lịch học có đáp ứng được mức mới không?
- Sáu chỗ thuộc quỹ chung hay có phần dành riêng cho một nhóm người học?
- Ai còn đủ điều kiện tại thời điểm được cấp chỗ?
- Chỗ đang được mời có được bảo vệ trong thời hạn phản hồi không?
- Làm sao không cấp trùng khi tăng sĩ số, hủy đăng ký và nhận lời mời xảy ra đồng thời?

Mục tiêu là chuyển **phần sức chứa tăng thêm đã có hiệu lực** thành các cơ hội đăng ký có thứ tự, kiểm chứng được và không vượt sức chứa.

> Tất cả mã trường, chương trình, kỳ học và chính sách trong bài là dữ liệu giả định để học phân tích nghiệp vụ. Không xem các ngưỡng, thời hạn hay thứ tự dưới đây là quy định chung cho mọi cơ sở đào tạo.

## 2. Xác định đúng đối tượng được tăng sĩ số

| Đối tượng | Ý nghĩa trong bài | Điều không được đánh đồng |
|---|---|---|
| Học phần | Đơn vị trong chương trình, ví dụ CSDL201, 3 tín chỉ | Không có một sĩ số dùng chung cho mọi lớp mở học phần đó |
| Lớp học phần | Một lần tổ chức giảng dạy cụ thể trong kỳ, ví dụ CSDL201-01 | Tăng lớp 01 không tự tăng lớp 02 |
| Kỳ học | Khoảng đào tạo có cửa sổ đăng ký, lịch học và lịch thi | Chỗ của kỳ này không tự chuyển thành quyền đăng ký kỳ sau |
| Chương trình áp dụng cho khóa | Phiên bản yêu cầu học tập dùng cho người học thuộc khóa tương ứng | Không lấy chương trình mới nhất thay cho chương trình thực sự áp dụng |
| Mục danh sách chờ | Yêu cầu được xem xét cho một lớp hoặc phạm vi đã quy định | Chưa phải đăng ký thành công và chưa mặc nhiên chiếm chỗ |
| Lần đăng ký | Một bản ghi đăng ký học phần của người học, có trạng thái và lịch sử riêng | Không đồng nhất với vị trí chờ hoặc lời mời nhận chỗ |
| Lần thi | Một lần dự thi/đánh giá theo quy định của học phần và lần đăng ký liên quan | Tăng chỗ học không tự tạo thêm một lần thi hay quyền thi lại |

Quyết định cần chỉ rõ: **cơ sở đào tạo nào, kỳ nào, lớp nào, loại sức chứa nào, tăng từ bao nhiêu lên bao nhiêu và theo chính sách nào**.

Nếu một lớp lý thuyết liên kết với nhiều nhóm thực hành, cần biết việc đăng ký chỉ hợp lệ khi có cả chỗ lý thuyết lẫn chỗ ở một nhóm thực hành phù hợp hay không. Tăng sĩ số lý thuyết nhưng không còn chỗ thực hành có thể chưa tạo ra bất kỳ chỗ đăng ký hoàn chỉnh nào.

## 3. “Tăng sĩ số” gồm những thay đổi khác nhau

Không nên gom các tình huống sau vào cùng một nghiệp vụ:

| Thay đổi | Tác động |
|---|---|
| Tăng sức chứa tổng đã phê duyệt | Có thể làm tăng tổng số người được nhận vào lớp |
| Chuyển chỗ giữa hai quỹ trong cùng sức chứa | Đổi nhóm được quyền nhận, không làm tăng tổng số chỗ |
| Một người hủy đăng ký | Giải phóng một chỗ đang sử dụng, không phải tăng sức chứa |
| Lời mời hết hạn | Giải phóng một chỗ đang giữ, không thay đổi sĩ số tối đa |
| Mở thêm lớp học phần | Tạo một lớp khác với lịch, sức chứa và danh sách chờ riêng hoặc cơ chế chuyển có quy định |
| Cho phép đăng ký vượt sĩ số | Ngoại lệ riêng, không được ngầm suy ra từ quyền sửa thông tin lớp |

Đặc biệt, “phòng có 60 ghế” không có nghĩa lớp được nhận 60 người. Sức chứa được áp dụng còn phụ thuộc điều kiện tổ chức, quy định cơ sở đào tạo và quyết định phê duyệt.

### 3.1. Sức chứa và lượng chỗ đang bị chiếm

Tại một thời điểm, đặt:

- **C**: sức chứa đã có hiệu lực của lớp.
- **E**: số lần đăng ký đang có hiệu lực và chiếm chỗ.
- **H**: số chỗ đang được giữ bởi lời mời còn hiệu lực.
- **A**: số chỗ chưa bị chiếm và có thể xem xét cấp tiếp.

Trong mô hình mỗi lời mời giữ một chỗ của bài này:

    A = C - E - H
    E + H ≤ C

Phải định nghĩa rõ trạng thái nào được tính vào E. Chẳng hạn, cơ sở đào tạo có thể coi đăng ký tạm thời là chiếm chỗ; một nơi khác chỉ tính sau xác nhận. Không được chọn tùy tiện cách tính thuận lợi hơn khi phân bổ.

Nếu sức chứa tăng từ C_cũ lên C_mới:

    Phần tăng danh nghĩa = C_mới - C_cũ

Đây không phải lúc nào cũng bằng lượng chỗ hệ thống được cấp ngay. Cần tính lại A từ dữ liệu hiện hành, các quỹ chỗ, các chỗ đang giữ và các ràng buộc liên kết.

### 3.2. Không cộng lại phần tăng sau mỗi lần xử lý

Sự kiện “tăng từ 40 lên 46” bị nhận lại hai lần vẫn chỉ cho phép sức chứa là 46, không phải 52. Bản ghi phê duyệt phải có mã duy nhất và phiên bản sức chứa; hệ thống dựa vào sức chứa hiệu lực cùng số chỗ thực tế, không coi mỗi thông báo là một khoản cộng mới.

## 4. Hồ sơ và điều kiện phê duyệt tăng sĩ số

Một hồ sơ đề nghị tối thiểu cần có:

| Nhóm dữ liệu | Nội dung cần xác định |
|---|---|
| Đích thay đổi | Cơ sở đào tạo, kỳ học, mã lớp học phần |
| Mức thay đổi | Sức chứa hiện hành, mức đề nghị, phần tăng và loại chỗ |
| Căn cứ | Nhu cầu chờ, nhu cầu tốt nghiệp, khả năng tổ chức, lý do khác |
| Điều kiện tổ chức | Phòng, lịch, giảng viên, thiết bị và nhóm học liên kết |
| Quyền quyết định | Người đề nghị, đơn vị thẩm định, người có thẩm quyền phê duyệt |
| Hiệu lực | Thời điểm bắt đầu, cửa sổ đăng ký liên quan, điều kiện phải hoàn tất trước |
| Phân bổ | Quỹ chỗ, đối tượng hưởng, thứ tự xử lý, thời hạn mời và quy tắc hoàn trả |
| Dấu vết | Phiên bản chính sách, phiên bản hồ sơ, ý kiến và quyết định |

Không nhất thiết mọi trường đều có cùng tuyến phê duyệt. Điều quan trọng là mỗi trường có một tuyến được xác định và không thể dùng quyền sửa dữ liệu để bỏ qua tuyến đó.

### 4.1. Các chốt trước khi kích hoạt

1. **Lớp còn được phép nhận thêm đăng ký.** Tăng sĩ số sau khi đóng đăng ký không tự mở lại cửa sổ; nếu cần mở lại phải có căn cứ và thẩm quyền tương ứng.
2. **Điều kiện tổ chức đã đáp ứng mức mới.** Không chỉ kiểm tra ghế ngồi mà cả giới hạn thực hành, giám sát, thiết bị hoặc điều kiện khác được áp dụng.
3. **Lịch hiện hành đã được xác định.** Nếu cần đổi phòng hoặc đổi giờ để nhận thêm người, phải nhận diện ảnh hưởng đến người đã đăng ký, người đang chờ và lịch thi.
4. **Phê duyệt chưa bị thay thế hoặc thu hồi.** Không kích hoạt một hồ sơ cũ sau khi hồ sơ mới đã đổi sức chứa.
5. **Quy tắc phân bổ phần chỗ mới đã rõ.** Không để việc chia suất được quyết định thủ công khi danh sách người hưởng đã hiện ra.

Nếu chưa đủ điều kiện, trạng thái phù hợp là “đã phê duyệt, chờ hiệu lực/chờ điều kiện”, không phải “đã tăng và đã có chỗ”.

## 5. Gắn quyết định với chính sách và chương trình áp dụng

Ví dụ sử dụng trong các phần sau:

| Thuộc tính | Giá trị giả định |
|---|---|
| Cơ sở đào tạo | Trường Minh Hòa, cơ sở A |
| Kỳ học | HK1-2027 |
| Học phần / lớp | CSDL201 / CSDL201-01 |
| Chương trình của nhóm người học trong ví dụ | CNTT-K2025-v2 |
| Chính sách đăng ký và danh sách chờ | HV-MH-2027.1 |
| Hồ sơ tăng sĩ số | TS-017, từ 40 lên 46 |
| Thời hạn nhận lời mời | 24 giờ kể từ lúc tạo lời mời |
| Phân bổ phần tăng | 2 chỗ dành cho nhóm A, 4 chỗ quỹ chung |
| Quy tắc quỹ dành riêng | Phân bổ quỹ A trước; người nhóm A chưa nhận chỗ vẫn được xét ở quỹ chung |
| Khi quỹ A không còn người đủ điều kiện | Chỉ chuyển sang quỹ chung khi đến mốc và đúng thẩm quyền đã ghi trong HV-MH-2027.1 |
| Cơ chế nhận chỗ | Mời có giữ chỗ, sau đó người học xác nhận và được kiểm tra lại |

Nhóm A là nhóm ưu tiên được trường định nghĩa trong chính sách giả định. Không tự suy ra nhóm A là mọi người năm cuối hoặc mọi người cần tốt nghiệp.

Ở tình huống có nhiều khóa, mỗi người được kiểm tra theo chương trình thực sự áp dụng cho họ. Cùng học phần CSDL201 nhưng người khóa trước có thể có điều kiện tiên quyết hoặc bảng tương đương khác. Chính sách danh sách chờ của kỳ và phiên bản chương trình của khóa là **hai nguồn quy tắc khác nhau**, cần lưu cả hai.

Các quyết định như kết quả phúc khảo, công nhận tín chỉ hoặc cho phép học lại chỉ có tác dụng khi đã được ban hành và có hiệu lực theo đúng quy định của cơ sở đào tạo. Một yêu cầu đang chờ xét không được tự coi là kết quả đã duyệt.

## 6. Chia phần chỗ mới thành các quỹ không chồng lấn

Với TS-017, sáu chỗ mới được biểu diễn thành hai quỹ:

| Quỹ | Số chỗ mới | Ai được xét |
|---|---:|---|
| A | 2 | Người thuộc nhóm A và còn đủ điều kiện |
| Chung | 4 | Mọi người đủ điều kiện chưa được cấp chỗ, kể cả nhóm A |
| Tổng | 6 | Không phải 2 + 4 + số người nhóm A |

Một người có thể thuộc nhiều nhóm xét tuyển nhưng chỉ nhận **một chỗ** cho cùng mục tiêu đăng ký. Quỹ là nguồn cấp chỗ, không phải danh sách bản sao của người học.

Cần quy định trước:

- Xét quỹ nào trước khi một người đủ điều kiện cho nhiều quỹ?
- Người thuộc nhóm A đã nhận chỗ chung có được chuyển nhãn quỹ không?
- Chỗ A được trả lại do từ chối có tiếp tục dành cho A không?
- Khi nào chuyển chỗ dành riêng chưa dùng sang quỹ chung?
- Nhóm ưu tiên được xác định tại lúc vào hàng chờ hay tại lúc xét cấp chỗ?
- Những lần đăng ký đã tồn tại trước khi tăng sĩ số được tính vào quỹ nào?

Trong ví dụ này, 40 chỗ cũ được giữ nguyên nguồn phân bổ; chỉ sáu chỗ tăng thêm được chia 2/4. Không áp lại tỷ lệ 2/4 lên toàn bộ 46 người và không thu hồi chỗ cũ để đạt tỷ lệ.

**Bất biến theo quỹ:** số chỗ đã dùng cộng số chỗ đang giữ trong mỗi quỹ không vượt hạn mức quỹ đó. Chuyển quỹ phải giảm nguồn và tăng đích bằng cùng một lượng, đồng thời không làm tăng C.

## 7. Luồng nghiệp vụ từ phê duyệt đến ghi nhận đăng ký

### Bước 1: Tiếp nhận đề nghị

Ghi nhận nhu cầu, đối tượng lớp, mức tăng và căn cứ. Hiển thị số người chờ là dữ liệu hỗ trợ, không coi số người chờ là toàn bộ nhu cầu đủ điều kiện.

### Bước 2: Thẩm định khả năng tổ chức

Đối chiếu phòng, lịch, giảng viên và các lớp/nhóm liên kết. Nếu một thay đổi lịch là điều kiện để tăng sĩ số, cần hoàn tất việc xử lý ảnh hưởng trước hoặc theo đúng trình tự được phê duyệt.

### Bước 3: Phê duyệt và chốt phiên bản

Ghi mức cũ, mức mới, quỹ chỗ, chính sách, thời điểm hiệu lực. Nếu sức chứa đã thay đổi trong khi hồ sơ được xét, phải đối chiếu lại nền so sánh; không tự áp một phần tăng được tính từ phiên bản cũ.

### Bước 4: Kích hoạt sức chứa

Xác nhận điều kiện và quyền hạn rồi chuyển sức chứa sang 46. Ghi sự kiện có mã duy nhất, nguồn TS-017 và phiên bản mới.

### Bước 5: Xác định chỗ có thể cấp

Tính lại đăng ký đang chiếm chỗ, lời mời còn hiệu lực và phần chỗ của từng quỹ. Xử lý cùng các thay đổi đang diễn ra thay vì dùng số liệu màn hình từ lúc đề nghị.

### Bước 6: Chọn người theo thứ tự chính sách

Lấy danh sách chờ thuộc đúng lớp/phạm vi, sắp xếp ổn định và kiểm tra từng người. Không bỏ qua người ở trên chỉ vì người ở dưới gửi yêu cầu đúng lúc hệ thống vừa tăng sức chứa.

### Bước 7: Giữ chỗ và tạo lời mời

Gắn một chỗ của một quỹ với một người, một mục chờ và một thời hạn. Việc giữ chỗ phải được ghi nhận trước khi thông báo được phát đi.

Nếu kênh thông báo lỗi, chỗ không tự biến thành chỗ trống. Cơ chế gửi lại, gia hạn hoặc thu hồi phải theo quy tắc đã xác định; không tạo lời mời mới trùng với lời mời cũ chỉ để gửi lại tin.

### Bước 8: Nhận phản hồi và kiểm tra lại

Khi người học chấp nhận, kiểm tra lời mời còn hiệu lực và điều kiện đăng ký hiện hành. Nếu hợp lệ, chuyển từ chỗ giữ sang lần đăng ký có hiệu lực một cách nhất quán.

### Bước 9: Giải phóng và cấp tiếp

Từ chối, hết hạn hoặc không còn đủ điều kiện có thể trả chỗ về quỹ nguồn. Quyền chờ tiếp, thứ tự mới hoặc việc kết thúc mục chờ phải theo chính sách, không do từng nhân viên tự quyết.

### Sơ đồ phân bổ phần tăng có giữ chỗ

```mermaid
flowchart TD
    P["Hồ sơ tăng sĩ số"] --> Q{"Đủ thẩm quyền và điều kiện hiệu lực?"}
    Q -- "Chưa" --> R["Chờ bổ sung hoặc quyết định từ chối"]
    Q -- "Có" --> S["Kích hoạt sức chứa theo phiên bản"]
    S --> T["Tính E, H và hạn mức từng quỹ"]
    T --> U{"Còn chỗ được phép cấp?"}
    U -- "Không" --> V["Dừng lượt xét và lưu kết quả"]
    U -- "Có" --> W["Xét người theo quỹ, thứ tự và điều kiện"]
    W --> X{"Có ứng viên hợp lệ?"}
    X -- "Không" --> V
    X -- "Có" --> Y["Giữ chỗ rồi gửi lời mời"]
    Y --> Z{"Phản hồi và kiểm tra lại có kết quả gì?"}
    Z -- "Chấp nhận hợp lệ trong hạn" --> K["Tăng E, giảm H và tạo lần đăng ký"]
    Z -- "Hết hạn hoặc giải phóng có căn cứ" --> L["Giảm H và trả về quỹ nguồn"]
    K --> T
    L --> T
```

Sơ đồ thể hiện các lần đánh giá lại sau sự kiện, không phải vòng lặp mời liên tục trong thời gian người học chưa phản hồi. Khi chưa có phản hồi và chưa hết hạn, H vẫn giữ nguyên; nếu quỹ còn chỗ nhưng hết ứng viên hợp lệ thì dừng, không tự đổi đối tượng nhận quỹ.

## 8. Kiểm tra điều kiện tại lúc cấp chỗ

Tăng sĩ số chỉ giải quyết thiếu sức chứa. Nó không miễn các điều kiện đăng ký khác.

| Kiểm tra | Dữ liệu cần đối chiếu | Xử lý trong ví dụ |
|---|---|---|
| Đúng phạm vi | Lớp, kỳ, mục chờ còn hiệu lực | Không cấp chỗ của lớp khác |
| Thuộc quỹ | Nhóm người học, thời điểm xác định nhóm, phiên bản chính sách | Chỉ người nhóm A được nhận chỗ quỹ A |
| Tiên quyết | Chương trình khóa và kết quả đã có hiệu lực | Không dùng chương trình mới nhất thay thế |
| Trùng lịch | Lịch các lần đăng ký đang có hiệu lực và lịch lớp hiện hành | Bỏ qua ở lượt này nếu chính sách chưa cho phép ngoại lệ |
| Đăng ký trùng | Các lớp cùng học phần hoặc tương đương trong cùng kỳ | Không tạo thêm một lần đăng ký không được phép |
| Giới hạn học tập | Khối lượng tín chỉ và điều kiện học vụ được áp dụng | Chỉ xét ngoại lệ đã phê duyệt |
| Học lại | Kết quả trước đây và quyền học lại theo chính sách | Không mặc định “đã học rồi” luôn bị từ chối hoặc luôn được nhận |
| Công nhận tín chỉ | Quyết định có hiệu lực, phạm vi tương đương | Nếu đã được đáp ứng và không có quyền học lại phù hợp thì không cấp |
| Điều kiện tài chính | Trạng thái được phép đăng ký theo chính sách cơ sở đào tạo | Không coi chờ thanh toán và bị khóa đăng ký là cùng trạng thái |
| Tính khả dụng của lời mời | Hạn phản hồi, trạng thái giữ chỗ, yêu cầu đang xử lý | Không nhận hai chỗ từ hai lời mời trùng mục tiêu |

Phúc khảo có thể làm thay đổi kết quả dùng để xét tiên quyết hoặc học lại. Cần xác định rõ kết quả nào có hiệu lực tại thời điểm kiểm tra, không suy từ việc “đã nộp đơn phúc khảo”.

### Thứ tự ổn định nhưng điều kiện có thể thay đổi

Một thứ tự giả định có thể là: nhóm ưu tiên, thời điểm vào danh sách chờ, rồi mã mục chờ để xử lý hòa. Đây là quy tắc của ví dụ, không phải quy tắc phổ quát.

Khi bắt đầu lượt xét, lưu phiên bản quy tắc và căn cứ xếp hạng. Trước khi giữ chỗ hoặc ghi nhận đăng ký, vẫn phải đọc lại những điều kiện có thể thay đổi như lịch, số tín chỉ, kết quả học tập và đăng ký ở lớp khác.

“Bỏ qua do chưa đủ điều kiện” không đồng nghĩa “xóa khỏi hàng chờ”. Cần ghi lý do, thời điểm và việc người đó có được xét ở lượt sau hay không. Nếu chính sách giữ nguyên thứ tự, không tự đưa họ xuống cuối hàng.

## 9. Ví dụ hoàn chỉnh: tăng 6 chỗ, không phải mời 6 người đầu danh sách

Trước khi TS-017 có hiệu lực:

- C = 40, E = 40, H = 0.
- Sau khi kích hoạt: C = 46, E = 40, H = 0.
- Có 6 chỗ mới, gồm 2 chỗ A và 4 chỗ chung.
- Mọi người dưới đây cùng thuộc chương trình CNTT-K2025-v2; dữ liệu đã đủ để đánh giá các điều kiện khác, trừ lý do nêu riêng trong bảng.
- Thứ tự W01 đến W11 là thứ tự ổn định trong hàng chờ của ví dụ.

| Thứ tự | Người học | Nhóm | Kết quả kiểm tra ở lượt xét |
|---|---|---|---|
| W01 | An | A | Đủ điều kiện |
| W02 | Bình | Chung | Trùng lịch với một lớp đã đăng ký |
| W03 | Chi | A | Đã đăng ký CSDL201 ở lớp khác trong cùng kỳ; không được đăng ký trùng |
| W04 | Dũng | Chung | Đủ điều kiện |
| W05 | Giang | A | Đã có quyết định công nhận tín chỉ đáp ứng CSDL201, không có quyền học lại phù hợp |
| W06 | Hà | A | Đủ điều kiện |
| W07 | Khánh | Chung | Đủ điều kiện |
| W08 | Lan | Chung | Vượt giới hạn tín chỉ, chưa có ngoại lệ được duyệt |
| W09 | Minh | A | Đủ điều kiện |
| W10 | Nam | Chung | Đủ điều kiện |
| W11 | Oanh | Chung | Đủ điều kiện |

### 9.1. Phân bổ lượt đầu

**Quỹ A, 2 chỗ:** xét theo thứ tự, chọn An và Hà. Chi và Giang không đủ điều kiện ở thời điểm này.

**Quỹ chung, 4 chỗ:** xét những người chưa được cấp chỗ. Bình bị bỏ qua vì trùng lịch; chọn Dũng, Khánh, Minh và Nam. Lan bị bỏ qua vì vượt tín chỉ.

Minh thuộc nhóm A nhưng được nhận từ quỹ chung theo quy tắc đã công bố. Minh không đồng thời nhận thêm một chỗ A.

Sau lượt đầu:

| Chỉ số | Giá trị |
|---|---:|
| Sức chứa C | 46 |
| Đăng ký chiếm chỗ E | 40 |
| Chỗ giữ H | 6 |
| Chỗ còn có thể cấp A | 0 |

Oanh vẫn đang chờ. Số “đã đăng ký” mới là 40, nhưng hệ thống không được mở thêm 6 chỗ tự do vì cả sáu chỗ đang được giữ.

### 9.2. Xác nhận, hết hạn và cấp thay thế

Giả sử năm người An, Hà, Khánh, Minh, Nam xác nhận hợp lệ; Dũng để hết hạn. Các điều kiện của Oanh vẫn hợp lệ, còn Bình, Chi, Giang và Lan vẫn chưa đủ điều kiện.

| Mốc | Sự việc | E | H | Chỗ trống |
|---|---|---:|---:|---:|
| 1 | Đã gửi sáu lời mời còn hiệu lực | 40 | 6 | 0 |
| 2 | Năm người xác nhận | 45 | 1 | 0 |
| 3 | Lời mời của Dũng hết hạn và được giải phóng | 45 | 0 | 1 |
| 4 | Giữ chỗ quỹ chung cho Oanh | 45 | 1 | 0 |
| 5 | Oanh xác nhận hợp lệ | 46 | 0 | 0 |

Chỗ của Dũng vốn thuộc quỹ chung nên được xét lại ở quỹ chung. Không tự chuyển nó thành chỗ dành cho nhóm A.

Trong mọi bước, E + H không vượt 46. Tại bước 2, việc chuyển năm lời mời thành năm lần đăng ký làm E tăng 5 và H giảm 5; không làm phát sinh thêm năm chỗ.

Nếu Dũng xác nhận muộn sau khi chỗ đã cấp cho Oanh, yêu cầu phải bị từ chối với lý do lời mời hết hiệu lực. Không thu hồi chỗ Oanh để chiều theo một phản hồi muộn.

### 9.3. Sản phẩm phân bổ và căn cứ thiết kế

Bộ kết quả nghiệp vụ hoàn chỉnh cho lượt này gồm hồ sơ TS-017 có hiệu lực, các bản ghi xét W01–W11, bảy lời mời có kết quả cuối và sáu lần đăng ký mới gắn đúng lời mời nguồn:

| Thành phần đầu ra | Kết quả cần lưu |
|---|---|
| Phần tăng đã sử dụng | Quỹ A: An, Hà; quỹ chung: Khánh, Minh, Nam, Oanh |
| Lời mời không tạo đăng ký | Dũng: hết hạn, chỗ chung đã được giải phóng trước khi mời Oanh |
| Người bị bỏ qua ở lượt xét | Bình: trùng lịch; Chi: đăng ký trùng; Giang: đã được công nhận tín chỉ và không có quyền học lại phù hợp; Lan: vượt tín chỉ |
| Đối soát cuối | C = 46, E = 46, H = 0; phần tăng dùng 2 chỗ A và 4 chỗ chung; không thay đổi nguồn của 40 chỗ cũ |
| Dấu vết áp dụng | Cơ sở A, HK1-2027, CSDL201-01, CNTT-K2025-v2, HV-MH-2027.1, TS-017 và liên kết lời mời/lần đăng ký |

Bốn điểm thiết kế quyết định kết quả:

1. **Tách phần tăng khỏi chỗ cũ:** chỉ sáu chỗ mới chịu phân bổ 2/4, nên không phải thu hồi chỗ của người đã đăng ký để cân lại tỷ lệ.
2. **Quỹ nguồn không đồng nhất với nhóm người học:** Minh là người nhóm A nhưng nhận chỗ chung; cách ghi này ngăn đếm Minh hai lần và giúp trả đúng quỹ nếu Minh rút.
3. **Kiểm tra ở thời điểm cấp và xác nhận:** vị trí hàng chờ không vượt qua trùng lịch, công nhận tín chỉ hoặc giới hạn học tập; căn cứ theo khóa và cơ sở phải đi cùng kết quả xét.
4. **Giữ chỗ và thay thế có dấu vết:** lời mời Dũng hết hạn không bị xóa; chỗ chỉ chuyển sang Oanh sau khi đã giải phóng. Vì vậy phản hồi muộn của Dũng không thể tạo đăng ký thứ bảy.

## 10. Tranh suất cuối và các sự kiện đồng thời

### 10.1. Hai tiến trình cùng chọn một người

Một lượt chạy do tăng sĩ số và một lượt chạy do người khác hủy đăng ký có thể cùng thấy Minh đang chờ. Kết quả nghiệp vụ chỉ được có một lời mời giữ chỗ còn hiệu lực cho cùng mục tiêu đăng ký của Minh.

Cần có cách nhận diện yêu cầu lặp và một điểm chốt nhất quán cho việc chọn người, kiểm tra điều kiện, trừ quỹ và tạo lời mời. Chỉ kiểm tra danh sách ở đầu màn hình rồi ghi độc lập về sau là chưa đủ.

### 10.2. Hai người cùng xác nhận khi chỉ còn một chỗ

Trong cơ chế mời có giữ chỗ, hai người không nên cùng có lời mời hợp lệ cho cùng một chỗ. Chỗ cuối đã được gắn với đúng một người ngay khi phát hành lời mời.

Nếu trường chọn cơ chế thông báo không giữ chỗ, phải gọi đó là cơ chế khác và quy định rõ cách tranh suất. Không được thông báo như một lời mời bảo đảm rồi âm thầm áp dụng “ai bấm nhanh hơn thắng”.

### 10.3. Xác nhận đúng lúc hết hạn

Chính sách cần xác định:

- Đồng hồ nào làm chuẩn?
- Mốc hết hạn là bao gồm hay không bao gồm?
- Thời điểm được tính là lúc hệ thống tiếp nhận hay lúc xử lý xong?
- Hai hành động xác nhận và thu hồi được phân xử tại điểm chốt nào?

Kết quả chỉ có một trong hai: lời mời được sử dụng để tạo đăng ký, hoặc chỗ được giải phóng. Không được vừa tạo đăng ký vừa cấp chỗ đó cho người tiếp theo.

### 10.4. Người chờ gặp người đăng ký trực tiếp

Sau khi tăng sĩ số, một người ngoài hàng chờ truy cập màn hình đúng lúc có chỗ. Trong ví dụ, phần chỗ mới phải được phân bổ cho danh sách chờ trước. Luồng đăng ký trực tiếp không được dùng phần chỗ này khi còn đang xử lý hoặc đang giữ.

Chỉ khi chính sách cho phép và phần chỗ còn lại đã được mở công khai, luồng trực tiếp mới có quyền sử dụng. Quy tắc phải được áp dụng ở nơi ghi nhận đăng ký, không chỉ bằng cách ẩn nút trên giao diện.

## 11. Lưu gì để giải thích được quyết định?

Không cần biến bài toán thành một thiết kế kỹ thuật chi tiết, nhưng các bản ghi nghiệp vụ phải đủ để trả lời khiếu nại.

| Bản ghi | Dữ liệu cần giữ |
|---|---|
| Quyết định tăng sĩ số | Mã hồ sơ, mức cũ/mới, người phê duyệt, thời điểm hiệu lực, phiên bản sức chứa |
| Cấu hình quỹ | Mã quỹ, hạn mức, đối tượng, hiệu lực, quy tắc hoàn trả/chuyển quỹ |
| Lượt xét | Mã lượt, sự kiện nguồn, chính sách sử dụng, căn cứ thứ tự và thời điểm kiểm tra |
| Kết quả xét từng người | Được chọn/bỏ qua, lý do, phiên bản chương trình áp dụng, tham chiếu dữ liệu quyết định |
| Lời mời | Người nhận, mục chờ, lớp, quỹ nguồn, thời điểm tạo/hết hạn, trạng thái giữ chỗ |
| Lần đăng ký phát sinh | Liên kết lời mời, người học, học phần, lớp, kỳ, trạng thái chiếm chỗ |
| Giải phóng chỗ | Lý do, thời điểm, lời mời/đăng ký nguồn và quỹ nhận lại |
| Ngoại lệ | Người phê duyệt, phạm vi, căn cứ và hạn hiệu lực |

Trạng thái minh họa:

    Hồ sơ tăng: Đề nghị → Thẩm định → Phê duyệt → Có hiệu lực
                              ↘ Từ chối
    Lời mời: Đang giữ chỗ → Đã sử dụng
                        → Đã từ chối
                        → Hết hạn
                        → Thu hồi có căn cứ

Một hồ sơ được duyệt chưa chắc đã có hiệu lực; một lời mời đã gửi chưa chắc đã tạo ra lần đăng ký. Không dùng một trạng thái “thành công” chung cho tất cả.

Dữ liệu phục vụ giải trình cần được bảo vệ theo quyền truy cập. Người học có thể nhận lý do của chính mình và chính sách liên quan, không cần thấy bảng điểm, nghĩa vụ tài chính hay hồ sơ ngoại lệ của người khác.

## 12. Tình huống ngoại lệ cần chốt trước

### 12.1. Tăng sức chứa sau khi đã khóa đăng ký

Có thể cho phép một đợt xử lý bổ sung, nhưng phải ghi rõ ai được tham gia, thời hạn và việc nhận chỗ có cần phê duyệt riêng không. Việc tăng C không tự thay đổi cửa sổ đăng ký.

### 12.2. Điều kiện tiên quyết thay đổi sau lời mời

Một quyết định phúc khảo có hiệu lực có thể làm người học đủ hoặc không đủ điều kiện. Tại lúc xác nhận, kiểm tra lại theo quy tắc đã công bố; lưu căn cứ nếu lời mời không thể chuyển thành đăng ký.

Không xóa lịch sử lời mời để che đi sự thay đổi. Nếu sự thay đổi xảy ra sau khi đăng ký đã có hiệu lực, đó là quy trình xử lý đăng ký theo chính sách, không phải tự động thu hồi một chỗ chờ.

### 12.3. Không đủ người hợp lệ cho quỹ dành riêng

Chỗ A có thể còn trống dù quỹ chung còn người chờ. Chỉ được chuyển khi chính sách cho phép. Trạng thái này cần hiển thị là “còn chỗ dành riêng chưa được giải phóng”, không phải “hệ thống bị kẹt”.

### 12.4. Tăng đồng thời hai hồ sơ

Nếu một hồ sơ duyệt 40 lên 46 và hồ sơ khác duyệt 40 lên 44, không áp lần lượt để thành 50. Phải đối chiếu phiên bản hiện hành, xác định hồ sơ thay thế hay bổ sung và yêu cầu xử lý xung đột đúng thẩm quyền.

### 12.5. Phê duyệt bị thu hồi sau khi đã có lời mời hoặc đăng ký

Không đơn giản đặt lại C = 40 nếu đã có E + H > 40. Cần dừng cấp mới, kiểm kê chỗ đang giữ/đã đăng ký và xử lý theo quyết định có thẩm quyền. Việc thu hồi lời mời, đổi lớp hay thay đổi đăng ký đều cần căn cứ và thông báo phù hợp.

### 12.6. Đổi phòng để tăng sĩ số dẫn đến đổi lịch

Kiểm tra lại trùng lịch cho cả người đang chờ và người đã đăng ký theo phạm vi tác động. Một học phần còn chỗ không có nghĩa lịch mới phù hợp với mọi người.

Nếu việc đổi lịch chưa được chốt, không dùng lịch tạm làm căn cứ cam kết chỗ học.

## 13. Tiêu chí chấp nhận nghiệp vụ

Các tiêu chí dưới đây áp dụng cho đúng bối cảnh HV-MH-2027.1 đã mô tả.

| Ca | Điều kiện và hành động | Kết quả cần quan sát |
|---|---|---|
| AC01 | TS-017 mới được duyệt nhưng chưa đến hiệu lực | C vẫn là 40, chưa cấp sáu chỗ mới |
| AC02 | TS-017 đủ điều kiện và có hiệu lực | C = 46; tạo đúng 2 chỗ A và 4 chỗ chung cho phần tăng |
| AC03 | Nhận lại cùng sự kiện TS-017 | Không tăng C lần nữa, không tạo lại sáu lời mời |
| AC04 | Áp dụng danh sách W01–W11 | Mời An, Hà từ A; Dũng, Khánh, Minh, Nam từ chung |
| AC05 | E = 40 và có sáu lời mời còn hiệu lực | Hiển thị không còn chỗ có thể cấp; chặn đăng ký trực tiếp vào phần chỗ đang giữ |
| AC06 | An xác nhận hợp lệ | E tăng 1, H giảm 1; liên kết đúng một lần đăng ký với lời mời |
| AC07 | An bấm xác nhận lại | Trả về kết quả đã ghi nhận, không tạo đăng ký thứ hai |
| AC08 | Dũng hết hạn rồi phản hồi muộn | Không tạo đăng ký từ lời mời hết hạn |
| AC09 | Dũng hết hạn, các điều kiện khác không đổi | Oanh được xét nhận chỗ chung tiếp theo |
| AC10 | Quỹ A còn chỗ nhưng chưa đến mốc chuyển | Không tự cấp chỗ A cho người chỉ thuộc quỹ chung |
| AC11 | Một người đã đăng ký học phần ở lớp khác trước lúc giữ chỗ | Không tạo lời mời trùng mục tiêu bị cấm; lưu lý do kiểm tra |
| AC12 | Xác nhận và hết hạn xảy ra cạnh nhau | Chỉ một kết quả cuối; không đồng thời giữ đăng ký và giải phóng cùng chỗ |
| AC13 | Sức chứa hiện hành khác phiên bản nền của hồ sơ | Không áp âm thầm; ghi nhận xung đột và xử lý theo thẩm quyền |
| AC14 | Tăng lý thuyết nhưng không có chỗ thực hành bắt buộc | Không cấp một đăng ký hoàn chỉnh không đáp ứng tổ hợp bắt buộc |

Ngoài kết quả cuối, cần quan sát các trạng thái trung gian: phần chỗ của từng quỹ, lời mời đang giữ, nguyên nhân bỏ qua và dấu vết chính sách. Chỉ nhìn tổng số 46 đăng ký cuối cùng không chứng minh việc phân bổ đã công bằng.

## 14. Theo dõi kết quả sau tăng sĩ số

Một số chỉ số có ích:

- Số chỗ tăng đã có hiệu lực, tách theo lớp và hồ sơ.
- Số chỗ đang giữ, đã chuyển thành đăng ký và còn trống, tách theo quỹ.
- Thời gian từ lúc có hiệu lực đến lúc tạo lời mời hợp lệ.
- Tỷ lệ lời mời được xác nhận trước hạn.
- Số trường hợp bỏ qua theo từng lý do.
- Số yêu cầu lặp được nhận diện, số lần phát hiện xung đột sức chứa.
- Số khiếu nại phân bổ và khả năng truy nguyên căn cứ.

Cần xác định mẫu số và khoảng đo. Sáu lời mời ban đầu tạo năm đăng ký, sau đó một lời mời thay thế tạo thêm một đăng ký: lớp đã lấp đủ sáu chỗ tăng, nhưng không thể báo tỷ lệ xác nhận lời mời là 6/6 nếu thực tế đã phát hành bảy lời mời.

Chỉ số không nên khuyến khích mời vượt chỗ để làm đẹp tốc độ lấp đầy. Năng lực giải thích tại sao một người nhận hoặc chưa nhận được chỗ quan trọng không kém số chỗ đã lấp.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Hiển thị còn 6 chỗ vì lấy 46 - 40, dù đã có 6 lời mời đang giữ | Bỏ H khỏi phép tính; người đăng ký trực tiếp có thể chiếm chỗ đã hứa cho người chờ | Sai: A = C - E. Đúng trong mô hình bài này: A = C - E - H = 0; chặn cả ở bước ghi nhận đăng ký |
| Nhận lại TS-017 rồi cộng thêm 6 vào C | Coi thông báo là phê duyệt mới; C bị nâng thành 52 mà không có thẩm quyền | Nhận diện TS-017 và phiên bản đã áp dụng; trả kết quả cũ, không tăng C hay tạo lại quỹ/lời mời |
| Chia lại toàn bộ 46 chỗ theo tỷ lệ của phần tăng, hoặc đếm Minh ở cả hai quỹ | Nhầm phạm vi phân bổ và nhóm người với quỹ nguồn; dễ thu hồi sai chỗ cũ hoặc vượt hạn mức | Giữ nguyên 40 chỗ cũ; ghi đúng 2 chỗ A, 4 chỗ chung cho phần tăng và đúng một quỹ nguồn cho mỗi chỗ |
| Mời sáu người đầu danh sách mà không đọc lại điều kiện | Xem thứ tự chờ là quyền đăng ký vô điều kiện; có thể nhận người trùng lịch, thiếu tiên quyết hoặc không có quyền học lại | Duyệt theo thứ tự nhưng kiểm tra chương trình khóa, chính sách cơ sở và quyết định học vụ có hiệu lực tại lúc cấp/xác nhận; lưu lý do bỏ qua |
| Tự cấp chỗ A còn dư cho người quỹ chung hoặc cho người ngoài hàng chờ | Nhầm chỗ chưa dùng với chỗ được phép dùng; phá quy tắc dành riêng và thứ tự đã công bố | Chỉ chuyển quỹ/mở công khai khi đủ mốc và thẩm quyền; trước đó hiển thị riêng chỗ dành riêng chưa giải phóng |
| Cho Dũng xác nhận sau hạn vì màn hình cũ vẫn còn nút, hoặc tạo thêm đăng ký khi An bấm lại | Dựa vào giao diện thay vì trạng thái hiệu lực tại điểm chốt; cùng chỗ có thể bị dùng hai lần | Kiểm tra hạn và trạng thái lời mời khi ghi nhận; phản hồi muộn bị từ chối có lý do, phản hồi lặp trả lại kết quả đã lưu |

## Bài thực hành

Các bài dưới đây là bốn tình huống giả định độc lập tại cơ sở A; dữ liệu của bài này không cộng vào bài khác hoặc vào TS-017. Quy tắc được cho trong từng đề chỉ dùng cho tình huống đó.

### Bài 1. Tính đúng phần chỗ thực sự được cấp

Lớp TOAN101-02, HK2-2027 có C = 28, E = 27, H = 1; lời mời cũ còn hiệu lực. Hồ sơ T-01 tăng từ 28 lên 32 đã được duyệt nhưng chưa có hiệu lực. Khi được kích hoạt hợp lệ, bốn chỗ tăng thêm đều thuộc quỹ chung, không có ràng buộc nhóm liên kết; bốn người chờ đều đủ điều kiện và chưa xác nhận.

**Đầu ra:** Lập bảng C, E, H, A ở ba mốc: mới duyệt, đã có hiệu lực nhưng chưa mời, đã giữ đủ bốn chỗ mới. Giải thích vì sao không được cấp bốn chỗ ngay khi hồ sơ mới được duyệt.

### Bài 2. Phân bổ quỹ với kết quả phúc khảo chưa có hiệu lực

Lớp LY101-01, HK2-2027 tăng hợp lệ từ 30 lên 33, E = 30, H = 0. Ba chỗ mới gồm 2 chỗ A và 1 chỗ chung; xét A trước, người A chưa nhận chỗ được xét chung; chưa đến mốc chuyển quỹ. Tất cả người học thuộc CT-K2026-v1, chính sách CS-A-2027.2 yêu cầu tiên quyết đã đạt; các điều kiện khác đều hợp lệ.

| Thứ tự | Người chờ | Nhóm | Dữ kiện riêng |
|---|---|---|---|
| 1 | P01 | A | Kết quả tiên quyết hiện hành chưa đạt; đơn phúc khảo đang chờ, chưa có quyết định |
| 2 | P02 | A | Đủ điều kiện |
| 3 | P03 | Chung | Đủ điều kiện |
| 4 | P04 | A | Đủ điều kiện |
| 5 | P05 | Chung | Đủ điều kiện |

**Đầu ra:** Chỉ rõ ba người được giữ chỗ, quỹ nguồn của từng người, lý do chưa cấp cho người còn lại và C, E, H, A sau lượt xét. Không giả định kết quả phúc khảo tương lai.

### Bài 3. Phân xử suất cuối ở mốc hết hạn

Lớp HOA101-01 có C = 21, E = 20, H = 1. Lời mời M thuộc quỹ chung hết hạn lúc 15:00 theo đồng hồ của hệ thống. Chính sách quy định xác nhận chỉ hợp lệ nếu được tiếp nhận và ghi nhận tại điểm chốt trước 15:00; từ đúng 15:00 trở đi là hết hạn. Người tiếp theo N đủ điều kiện; sự kiện hết hạn có thể được nhận lặp.

Xét riêng hai nhánh: (a) M đã được ghi nhận xác nhận hợp lệ lúc 14:59:59; (b) phản hồi M đến đúng 15:00, sau đó chỗ được giải phóng và mời N. N chưa xác nhận.

**Đầu ra:** Lập bảng kết quả từng nhánh gồm trạng thái lời mời M, quyền mời N, C/E/H/A sau xử lý và cách xử lý sự kiện hết hạn nhận lặp. Nêu căn cứ ngăn cùng một chỗ vừa thành đăng ký của M vừa giữ cho N.

### Bài 4. Thiết kế xử lý xung đột và thu hồi phê duyệt

Lớp SINH101-01 ban đầu có C = 40, E = 40, H = 0, phiên bản sức chứa v9. Hồ sơ T-A duyệt 40 lên 44 trên nền v9 đã được kích hoạt thành v10; bốn lời mời mới đều đang giữ chỗ, chưa ai xác nhận. Hồ sơ T-B cũng dựa trên v9, duyệt 40 lên 46, nay mới đến bước kích hoạt. Chưa có quyết định xác định T-B thay thế hay bổ sung T-A. Đồng thời, bộ phận có thẩm quyền đang xem xét thu hồi T-A, chưa quyết định cách xử lý bốn lời mời.

**Đầu ra:** Viết bảng quyết định ít nhất bốn dòng cho sự kiện T-A nhận lặp, yêu cầu kích hoạt T-B, yêu cầu hạ C ngay về 40, và đề nghị đổi phòng nhưng chưa chốt lịch/nhóm thực hành bắt buộc. Mỗi dòng nêu được phép làm gì, việc cần tạm dừng và căn cứ cần bổ sung. Liệt kê ít nhất sáu trường dữ liệu phục vụ giải trình.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Mốc | C | E | H | A |
|---|---:|---:|---:|---:|
| Mới duyệt | 28 | 27 | 1 | 0 |
| Có hiệu lực, chưa mời | 32 | 27 | 1 | 4 |
| Giữ thêm bốn chỗ | 32 | 27 | 5 | 0 |

Một chỗ giữ cũ vẫn chiếm sức chứa; bốn lời mời mới làm H tăng thêm 4 chứ không làm E tăng. Duyệt hồ sơ chưa thay đổi C hiệu lực, nên cấp sớm sẽ vượt mức 28 đang áp dụng.

**Bài 2.** Quỹ A cấp P02, P04; quỹ chung cấp P03. P01 bị bỏ qua vì kết quả tiên quyết hiện hành chưa đạt, không được lấy đơn phúc khảo thay quyết định có hiệu lực. P05 chưa nhận vì hết chỗ chung, không phải vì thiếu điều kiện. Sau lượt: C = 33, E = 30, H = 3, A = 0. Lưu thứ tự và lý do để có thể xét P01 ở lượt sau nếu chính sách cho phép và kết quả thay đổi.

**Bài 3.**

| Nhánh | Lời mời M | Có mời N không? | C / E / H / A | Sự kiện hết hạn nhận lặp |
|---|---|---|---|---|
| a | Đã sử dụng để tạo đăng ký trước hạn | Không, chỗ đã thành đăng ký của M | 21 / 21 / 0 / 0 | Không giải phóng lời mời đã sử dụng, trả trạng thái đã ghi nhận |
| b | Hết hạn, không tạo đăng ký cho M | Có, sau khi trả chỗ về quỹ chung | 21 / 20 / 1 / 0 | Không giảm H lần hai hoặc mời thêm người; H hiện tại thuộc lời mời N |

Điểm chốt phải bảo đảm một chuyển trạng thái hợp lệ cho lời mời M. Mỗi lần giải phóng gắn với đúng lời mời nguồn, nên sự kiện cũ không thể lấy mất chỗ đang giữ của N. Mốc đúng 15:00 thuộc nhánh b theo quy tắc đề bài, không theo giờ hiển thị trên máy người học.

**Bài 4.**

| Sự việc | Được phép làm | Tạm dừng hoặc không được làm | Căn cứ cần bổ sung |
|---|---|---|---|
| T-A nhận lặp | Trả kết quả v10 đã áp dụng, C = 44, E = 40, H = 4 | Không cộng lại 4, không tạo thêm lời mời | Mã T-A, phiên bản nền v9 và kết quả kích hoạt v10 |
| Kích hoạt T-B nền v9 | Ghi xung đột, chuyển người có thẩm quyền đối chiếu | Không tự đặt 46 và không cộng 6 vào 44 | Quyết định T-B thay thế hay bổ sung, nền sức chứa mới và quỹ được duyệt |
| Yêu cầu hạ ngay về 40 | Dừng cấp mới, kiểm kê bốn lời mời và xin phương án có thẩm quyền | Không hạ C khi E + H = 44 và chưa xử lý quyền đang có | Quyết định thu hồi, cách xử lý từng lời mời và thông báo phù hợp |
| Đổi phòng chưa chốt lịch/nhóm thực hành | Thẩm định sức chứa tổ hợp và tác động lịch | Không cam kết thêm chỗ học hoàn chỉnh dựa vào số ghế phòng | Lịch chính thức, chỗ thực hành tương thích và phê duyệt điều kiện tổ chức |

Ít nhất sáu trường dữ liệu: cơ sở/kỳ/lớp, mã hồ sơ, mức cũ/mới, phiên bản nền/hiện hành, người phê duyệt, thời điểm hiệu lực. Nên bổ sung phiên bản chính sách, quỹ nguồn, mã lời mời và thời điểm hết hạn, ảnh chụp E/H theo mốc, lý do xung đột và quyết định xử lý. Cần các căn cứ này vì con số C cuối cùng không giải thích được vì sao bốn lời mời được giữ hoặc thu hồi.

</details>

## Câu hỏi tự kiểm tra

Dùng đúng dữ liệu TS-017 và chính sách HV-MH-2027.1:

1. Sau lượt đầu, mới An và Hà xác nhận. Bốn lời mời còn lại đều chưa hết hạn. E, H và số chỗ có thể cấp là bao nhiêu?
2. Có một sự kiện TS-017 bị gửi lại. Có được phát hành thêm sáu lời mời không? Vì sao?
3. Nếu chỉ còn một người nhóm A đủ điều kiện, có được tự chuyển ngay chỗ A còn lại sang quỹ chung không?
4. Nếu CSDL201-01 đổi lịch trước khi Minh xác nhận và lịch mới trùng với lớp Minh đã đăng ký, cần kiểm tra và lưu căn cứ nào?
5. Sau khi lấp đủ sáu chỗ bằng bảy lời mời trong ví dụ, tỷ lệ xác nhận tính trên lời mời có kết quả là bao nhiêu?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. E = 42, H = 4, chỗ có thể cấp = 46 - 42 - 4 = 0. Hai xác nhận chỉ chuyển chỗ giữ thành đăng ký; bốn chỗ còn lại vẫn đang bị giữ nên không được cấp thêm.
2. Không. Sự kiện lặp không phải phê duyệt tăng mới; sức chứa vẫn là 46 và các chỗ đã được ghi nhận.
3. Không. Cần đến mốc và đúng thẩm quyền chuyển quỹ đã quy định; nhu cầu quỹ chung không tự thay thế điều kiện này.
4. Kiểm tra lại lịch hiện hành, đăng ký đang có hiệu lực, chính sách xử lý trùng lịch và ngoại lệ nếu có. Lưu kết quả, thời điểm, phiên bản lịch và căn cứ quyết định; không coi lời mời cũ là miễn kiểm tra.
5. Có sáu lời mời được sử dụng trên tổng bảy lời mời đã kết thúc: 6/7, khoảng 85,7%. Tỷ lệ lấp phần tăng là 6/6 = 100%; hai chỉ số đo hai việc khác nhau.

</details>

## Checklist nghiệm thu

- [ ] Xác định rõ cơ sở, kỳ, học phần, lớp và tổ hợp giảng dạy được tăng; không nhầm với quyền thi lại.
- [ ] Phân biệt phê duyệt với có hiệu lực; kiểm chứng cửa sổ đăng ký, phòng, lịch và chỗ thực hành trước khi cấp.
- [ ] Mã hồ sơ và phiên bản nền/hiện hành ngăn cộng lại phần tăng khi nhận sự kiện lặp hoặc hồ sơ xung đột.
- [ ] Tính đúng C, E, H, A tại mỗi chuyển trạng thái; luôn kiểm chứng E + H ≤ C.
- [ ] Tổng các quỹ mới đúng phần tăng, chỗ cũ không bị chia lại, mỗi chỗ có đúng một quỹ nguồn.
- [ ] Thứ tự xét và quy tắc chuyển quỹ được xác định trước; có kết quả thử cho quỹ còn chỗ nhưng hết ứng viên hợp lệ.
- [ ] Kiểm tra lại tiên quyết, trùng lịch, tín chỉ, học lại và công nhận tín chỉ theo chương trình khóa, cơ sở và quyết định đã có hiệu lực.
- [ ] Kiểm thử xác nhận lặp, phản hồi muộn, xác nhận cạnh mốc hết hạn và đăng ký trực tiếp tranh phần chỗ đang giữ; không có cấp trùng.
- [ ] Giải phóng chỗ về đúng quỹ nguồn; thu hồi phê duyệt không âm thầm đặt C thấp hơn E + H.
- [ ] Lưu được lý do chọn/bỏ qua và liên kết hồ sơ–lời mời–lần đăng ký; báo cáo phân biệt mẫu số lời mời với số chỗ, đồng thời giới hạn quyền xem dữ liệu người khác.

## 16. Kết luận

Tăng sĩ số là một quyết định thay đổi sức chứa có điều kiện, không chỉ là sửa một con số. Phần chỗ mới cần được phân bổ theo đúng quỹ, đúng thứ tự, đúng chương trình của người học và chính sách có phiên bản của cơ sở đào tạo.

Ba câu hỏi phải luôn trả lời được là: **chỗ này xuất phát từ quyết định nào, tại sao người này được nhận, và tại sao chỗ đó không thể bị cấp thêm lần nữa?**

## Tài liệu tham khảo

Các nguồn chính thức sau dùng để đối chiếu cách mô tả danh sách chờ, sức chứa và điều kiện chuyển thành đăng ký. Chúng không ban hành quy tắc cho Trường Minh Hòa; thời hạn 24 giờ, quỹ 2/4 và thứ tự trong bài vẫn là chính sách giả định HV-MH-2027.1.

1. [Oracle PeopleSoft Campus Solutions 9.2 — Managing Wait Lists](https://docs.oracle.com/en/applications/peoplesoft/campus-solutions/9.2.039/student-records/managing-wait-lists.html). Tra cứu vị trí chờ, chuyển từ chờ sang đăng ký, sức chứa các thành phần liên kết và kiểm tra điều kiện khi xét nhận chỗ.
2. [UBC Okanagan — Joining, viewing, and registering from course waitlists](https://students.ok.ubc.ca/ws-tutorial/joining-viewing-and-registering-from-course-waitlists/). Tra cứu luồng nhận hoặc từ chối lời mời và các bước hoàn tất đăng ký, giúp phân biệt lời mời với đăng ký có hiệu lực.
3. [Fordham University — Course Registration Waitlist Instructions](https://www.fordham.edu/about/leadership-and-administration/administrative-offices/academic-records/waitlist-instructions/). Đối chiếu tình huống chỗ hiển thị mở nhưng được dành cho người chờ, hạn phản hồi và yêu cầu xử lý trùng lịch/khối lượng tín chỉ trước khi đăng ký.

