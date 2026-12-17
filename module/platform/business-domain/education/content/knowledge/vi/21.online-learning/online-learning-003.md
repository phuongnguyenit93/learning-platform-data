# Thời gian tham gia khi học phần mở theo nhiều đợt

> **Trọng tâm bài học:** Xác định đúng khoảng quyền tham gia của từng lần đăng ký khi một học phần mở nhiều đợt, thay vì dùng chung một ngày hết hạn cho cả học phần. **Nguyên tắc cốt lõi:** Mọi mốc thời gian và ngoại lệ phải truy vết được đến lớp, đợt, kỳ, chương trình áp dụng cho khóa, cơ sở và phiên bản chính sách; quyền học, quyền nộp bài và quyền thi không tự thay thế nhau.

## Mục tiêu học tập

- Phân biệt thời gian của học phần, lớp học phần, đợt mở và từng lần đăng ký.
- Tính khoảng tham gia và thời lượng còn lại theo lịch cố định, lịch cá nhân và mô hình có giới hạn ngoài cùng.
- Xử lý nhập học muộn, danh sách chờ, chuyển đợt, gia hạn, học lại và đồng bộ dữ liệu muộn mà không làm mất lịch sử.
- Kiểm chứng quyền tham gia bằng các tình huống sát hạn, đúng hạn và sau hạn; chỉ rõ chính sách và nguồn thời gian làm căn cứ.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một học phần trực tuyến có thể được tổ chức nhiều đợt trong cùng kỳ học. Người học vào các đợt khác nhau không nhất thiết có cùng ngày bắt đầu, ngày kết thúc, hạn nộp bài hoặc điều kiện dự thi. Ngay trong một đợt, người nhập học muộn cũng có thể có thời gian tham gia khác người được duyệt từ đầu.

Câu hỏi “sinh viên còn được học đến khi nào?” vì vậy chưa đủ rõ. Cần xác định người hỏi đang nói đến quyền xem nội dung, quyền thực hiện hoạt động học, hạn nộp một bài, thời gian dự thi hay thời gian sửa dữ liệu học vụ.

Bài này tập trung vào cách phân tích các khoảng thời gian đó trong nghiệp vụ giáo dục và đào tạo. Các số liệu, tên cơ sở và quy tắc trong ví dụ đều là **giả định học tập**, không phải quy định chung của các trường. Khi triển khai thực tế, phải thay bằng chính sách đã được cơ sở đào tạo phê duyệt, xác định đúng phiên bản và chương trình áp dụng cho từng khóa.

## 2. Phân biệt đúng các đối tượng

| Đối tượng | Ý nghĩa trong bài | Điều không được suy ra |
|---|---|---|
| Học phần | Đơn vị nội dung và tín chỉ trong chương trình, ví dụ OLT101 | Học phần không tự có một ngày kết thúc duy nhất cho mọi người học |
| Chương trình áp dụng cho khóa | Phiên bản chương trình gắn với ngành, khóa và lộ trình của sinh viên | Hai sinh viên cùng học OLT101 chưa chắc có cùng điều kiện tiên quyết hoặc cách công nhận tín chỉ |
| Kỳ học | Khoảng tổ chức đào tạo, ví dụ 2027-HK1 | Kết thúc kỳ không đương nhiên trùng với mọi hạn xem học liệu hoặc phúc khảo |
| Lớp học phần | Đơn vị tổ chức giảng dạy cụ thể, có giảng viên, chỉ tiêu, lịch và danh sách | Chỉ tiêu không mặc nhiên được dùng chung với tất cả lớp của cùng học phần |
| Đợt mở | Một cửa sổ triển khai được nhận diện riêng trong kế hoạch đào tạo | Đợt mở không phải là lần đăng ký của một sinh viên |
| Lần đăng ký | Một hồ sơ người học đăng ký vào lớp học phần, có kết quả duyệt và lịch sử trạng thái | Chuyển lớp hoặc học lại không được xóa dấu vết lần đăng ký trước |
| Lần thi | Một cơ hội dự thi được nhận diện riêng, gắn với đợt thi và điều kiện dự thi | Mở lại quyền học không tự sinh thêm lần thi hoặc xóa kết quả thi cũ |

**“Đợt” cần được chốt nghĩa với cơ sở đào tạo.** Trong ví dụ của bài, mỗi đợt trực tuyến có một lớp học phần riêng: đợt A tương ứng lớp OLT101-A, đợt B tương ứng OLT101-B. Đây là lựa chọn mô hình cho ví dụ, không phải bắt buộc. Nếu một trường dùng một lớp nhưng mở nhiều cửa sổ tiếp nhận người học, cần lưu riêng mã đợt tiếp nhận trong từng lần đăng ký, thay vì tạo lớp giả.

Quan hệ tối thiểu cần truy vết được:

```mermaid
flowchart TD
    SV["Sinh viên"] --> CT["Chương trình áp dụng cho khóa"]
    CT --> HP["Học phần và điều kiện học vụ"]
    HP --> LHP["Lớp học phần"]
    KH["Kỳ học"] --> LHP
    LHP --> DOT["Đợt mở và lịch hoạt động"]
    SV --> DK["Lần đăng ký"]
    DOT --> DK
    CS["Cơ sở và phiên bản chính sách"] --> DK
    DK --> QUYEN["Khoảng quyền tham gia và ngoại lệ"]
    QUYEN --> HD["Hoạt động học và bằng chứng"]
    DK --> DKTHI["Điều kiện dự thi"]
    DKTHI --> THI["Lần thi được cấp phép riêng"]
```

Sơ đồ thể hiện các liên kết cần truy vết, không buộc mọi trường tổ chức lớp và đợt theo cùng một cấu trúc. Lịch đợt và chính sách tạo căn cứ tính quyền cho lần đăng ký; lần thi vẫn có nhận diện và cửa sổ riêng.

Không dùng riêng mã học phần để xác định hạn tham gia. Một yêu cầu “mở lại OLT101 cho sinh viên S01” phải chỉ rõ lần đăng ký, lớp, đợt, quyền cần mở và căn cứ phê duyệt.

## 3. Có nhiều loại thời gian, không chỉ một ngày hết hạn

| Khoảng hoặc mốc | Câu hỏi nghiệp vụ | Ví dụ hệ quả |
|---|---|---|
| Cửa sổ tiếp nhận đăng ký | Khi nào được gửi hoặc xác nhận đăng ký? | Nộp yêu cầu đúng hạn chưa đồng nghĩa đã được nhận |
| Thời gian giữ chỗ | Suất học được giữ đến khi nào? | Hết hạn giữ chỗ có thể trả suất cho danh sách chờ |
| Thời gian tham gia có hiệu lực | Khi nào người học được thực hiện hoạt động thuộc lần đăng ký? | Có chỗ nhưng chưa đến ngày mở đợt vẫn chưa được học |
| Thời gian xem học liệu | Khi nào được đọc tài liệu hoặc xem lại video? | Có thể còn xem được sau khi hết quyền nộp bài |
| Lịch phiên học đồng bộ | Người học phải có mặt ở phiên nào? | Đợt A và B có thể trùng giờ dù học trực tuyến |
| Cửa sổ bài tập | Khi nào bài mở, khi nào hết hạn nộp? | Gia hạn quyền học chưa chắc gia hạn bài tập |
| Cửa sổ thi | Khi nào lần thi được thực hiện? | Có quyền học không đồng nghĩa đủ điều kiện thi |
| Thời hạn chốt kết quả, phúc khảo | Khi nào được kiểm tra, điều chỉnh kết quả? | Phúc khảo không mặc nhiên mở lại hoạt động học |
| Thời gian lưu trữ bằng chứng | Dữ liệu được giữ để giải quyết tranh chấp bao lâu? | Kết thúc truy cập không có nghĩa xóa nhật ký học tập |

Thiết kế chỉ có một trường “ngày hết hạn” thường dẫn đến việc mở nhầm nhiều quyền cùng lúc. Bảng quyền cần chỉ rõ từng hành động: xem, tham gia phiên học, nộp bài, bắt đầu thi, xem kết quả và đề nghị phúc khảo.

Một hạn bài tập vẫn có thể tiếp tục sau ngày kết thúc tham gia nếu chính sách cho phép nộp bù riêng. Khi đó cần **quyền nộp bù cụ thể**, không nên giả vờ rằng toàn bộ lần đăng ký vẫn đang học bình thường.

## 4. Ba mô hình xác định thời gian tham gia

### 4.1. Lịch cố định theo đợt

Mọi người trong đợt dùng chung ngày đóng. Người được nhận muộn chỉ có phần thời gian còn lại, trừ khi chính sách có ngoại lệ.

```text
Bắt đầu hiệu lực = thời điểm muộn hơn giữa:
    ngày mở đợt
    thời điểm đăng ký được xác nhận có hiệu lực

Kết thúc thông thường = ngày đóng đợt
```

Ví dụ: đợt mở từ 11/01 đến 08/02. Sinh viên được nhận ngày 15/01 không tự được cộng thêm 28 ngày kể từ 15/01.

Cần hỏi cơ sở đào tạo có yêu cầu số ngày học tối thiểu hay không. Nếu còn quá ít thời gian để hoàn thành hoạt động bắt buộc, hệ thống phải từ chối, chuyển sang đợt phù hợp hoặc thực hiện ngoại lệ đã được phê duyệt. Không nên cho đăng ký chỉ vì giao diện còn nút “tham gia”.

### 4.2. Thời lượng riêng tính từ ngày có hiệu lực

Mỗi người có một khoảng học tính từ ngày bắt đầu được xác nhận, ví dụ 28 ngày lịch. Các người học trong cùng kế hoạch tiếp nhận có thể kết thúc ở các ngày khác nhau.

```text
Bắt đầu hiệu lực = thời điểm được xác nhận theo quy tắc của đợt
Kết thúc dự kiến = bắt đầu hiệu lực + thời lượng được cấp
```

Phải định nghĩa “28 ngày” là 28 ngày lịch, 28 lần 24 giờ hay 28 ngày làm việc. Cũng phải xác định ngày bắt đầu từ đăng ký, duyệt, thanh toán, kích hoạt hay đăng nhập lần đầu. Không để người học vô tình kéo dài hạn bằng cách trì hoãn đăng nhập nếu chính sách không cho phép.

Một sự kiện xác nhận được xử lý lại không được làm ngày bắt đầu chạy lại. Lịch hiệu lực đã chốt cần được giữ ổn định, trừ một thay đổi có căn cứ.

### 4.3. Thời lượng cá nhân nhưng có ngày đóng ngoài cùng

Mô hình kết hợp thường có cả thời lượng riêng và một mốc không được vượt quá:

```text
Kết thúc dự kiến = bắt đầu hiệu lực + thời lượng
Kết thúc theo giới hạn = thời điểm sớm hơn giữa:
    kết thúc dự kiến
    ngày đóng ngoài cùng
```

Công thức này **chưa đủ để quyết định nhận người học**. Phải xác định chính sách nào sau đây được áp dụng:

- Cho phép cấp phần thời gian còn lại, kể cả ngắn hơn thời lượng tiêu chuẩn.
- Bắt buộc đủ thời lượng; không nhận nếu kết thúc dự kiến vượt ngày đóng ngoài cùng.
- Cho phép ngoại lệ do đơn vị có thẩm quyền phê duyệt.

Nếu chính sách bắt buộc đủ 28 ngày thì việc lấy ngày nhỏ hơn rồi âm thầm cấp 20 ngày là sai. Hệ thống phải kiểm tra điều kiện đủ thời lượng trước khi xác nhận đăng ký.

## 5. Quy ước mốc thời gian phải được ghi thành quy tắc

Bài dùng múi giờ **Asia/Ho_Chi_Minh** cho mọi mốc hiển thị. Mỗi khoảng được biểu diễn theo dạng **[bắt đầu, kết thúc)**: bao gồm đầu khoảng và không bao gồm cuối khoảng.

Ví dụ:

```text
[01/02/2027 08:00, 01/03/2027 08:00)
```

Hành động tại 01/03/2027 07:59:59 nằm trong khoảng; hành động đúng 08:00:00 không nằm trong khoảng. Đây là quy ước của bài, không phải mặc định của mọi LMS.

Cần làm rõ thêm:

- Hạn chỉ có ngày được hiểu là cuối ngày nào, theo múi giờ nào?
- Thời điểm gửi yêu cầu, thời điểm hệ thống chấp nhận và thời điểm dữ liệu được đồng bộ có khác nhau không?
- Chuyển đợt có hiệu lực tức thời hay từ một mốc trong tương lai?
- Khi chính sách đổi, áp dụng theo ngày đăng ký, ngày mở đợt hay theo nhóm đã được phê duyệt?
- Một tác vụ đóng quyền chạy chậm có làm người học được thêm thời gian không?

Quyền thực tế cần được quyết định bằng khoảng hiệu lực và trạng thái có căn cứ tại thời điểm hành động. Không để tác vụ nền chạy muộn trở thành một hình thức gia hạn ngoài ý muốn.

## 6. Sản phẩm mẫu: ba đợt của OLT101

### 6.1. Bối cảnh và phiên bản chính sách

Cơ sở đào tạo giả định **Minh Họa, cơ sở CS1** tổ chức học phần OLT101 trong kỳ 2027-HK1.

- Sinh viên trong ví dụ thuộc khóa K2026, ngành CNTT, chương trình CT-CNTT-K2026 phiên bản 1.
- Chính sách học trực tuyến áp dụng là **CS1-ONLINE-v1**, được chốt cho ba đợt trong bảng dưới.
- Điều kiện tiên quyết theo chương trình này là hoàn thành học phần NHAPMON001 với kết quả đã được công nhận chính thức.
- Mỗi sinh viên chỉ có một lần đăng ký đang có hiệu lực cho OLT101 trong kỳ, trừ ngoại lệ được phê duyệt.
- Khi đăng ký, phải kiểm tra lịch đồng bộ và lịch thi đã công bố theo chính sách xung đột lịch của CS1; nhãn “trực tuyến” không miễn kiểm tra trùng lịch.
- Khóa K2025 hoặc cơ sở khác phải tra chương trình và chính sách tương ứng, không kế thừa các quy tắc dưới đây chỉ vì có cùng mã học phần.

| Thuộc tính | Đợt A, lớp OLT101-A | Đợt B, lớp OLT101-B | Đợt C, lớp OLT101-C |
|---|---|---|---|
| Mô hình | Cố định theo đợt | Cố định theo đợt | 28 ngày lịch riêng, có ngày đóng ngoài cùng |
| Cửa sổ xác nhận đăng ký | [04/01 08:00, 18/01 08:00) | [18/01 08:00, 08/02 08:00) | [01/03 08:00, 15/03 08:00) |
| Mở hoạt động | 11/01 08:00 | 01/02 08:00 | Tại thời điểm xác nhận có hiệu lực |
| Đóng hoạt động | 08/02 08:00 | 01/03 08:00 | Bắt đầu + 28 ngày lịch, không vượt 12/04 08:00 |
| Chỉ tiêu | 30 | 30 | 40 |
| Yêu cầu thời lượng | Người vào muộn dùng thời gian còn lại | Người vào muộn dùng thời gian còn lại | Phải được cấp đủ 28 ngày, nếu không thì không nhận |

Tất cả các ngày trong bảng thuộc năm **2027** và dùng múi giờ đã nêu. Cửa sổ của C được đặt để việc xác nhận trước 15/03 08:00 vẫn có đủ 28 ngày trước giới hạn ngoài cùng. Nếu muốn tiếp nhận muộn hơn, phải thay kế hoạch hoặc có ngoại lệ hợp lệ, không chỉ kéo dài nút đăng ký.

A và B có thời gian chồng lấn từ 01/02 đến 08/02. Khoảng chồng lấn này không tự cho phép sinh viên học hai lớp hoặc được cộng hai lần tín chỉ.

### 6.2. Các kết quả tính thời gian

**S01 được xác nhận vào A lúc 06/01 09:00:**

- Có hồ sơ và suất học từ khi xác nhận theo quy trình.
- Tham gia hoạt động từ 11/01 08:00.
- Hết quyền tham gia thông thường tại 08/02 08:00.

**S02 được xác nhận vào A lúc 15/01 10:00:**

- Bắt đầu lúc 15/01 10:00.
- Vẫn kết thúc tại 08/02 08:00.
- Có 23 ngày 22 giờ tham gia, không phải 28 ngày.
- Phải được thông báo các hoạt động đã qua và phương án học bù nếu chính sách có quy định.

**S03 được xác nhận vào C lúc 10/03 10:00:**

- Bắt đầu tại 10/03 10:00.
- Kết thúc tại 07/04 10:00, đủ 28 ngày lịch và trước ngày đóng ngoài cùng.
- Lần đăng nhập đầu tiên ngày 12/03 không làm hạn chuyển thành 09/04.

**S04 yêu cầu vào C lúc 20/03 10:00:**

- Không được xác nhận theo CS1-ONLINE-v1 vì đã qua cửa sổ tiếp nhận.
- Ngay cả nếu chỉ xét thời lượng, 28 ngày tính từ thời điểm đó cũng vượt ngày đóng ngoài cùng.
- Có thể được hướng dẫn sang đợt khác; không tự rút ngắn thời lượng hoặc tự tạo ngoại lệ.

### 6.3. Đầu ra hoàn chỉnh cho lần đăng ký DK-S02-A

Kịch bản độc lập này dùng S02 của mục 6.2, **không thực hiện chuyển đợt** ở mục 9.1. Giả định bổ sung cho ca: NHAPMON001 của S02 đã được công nhận chính thức, không có xung đột lịch bắt buộc, A còn suất tại bước xác nhận cuối. Người học gửi yêu cầu và được xác nhận có hiệu lực ngày 15/01/2027 10:00; không có gia hạn hay điều chỉnh hồi tố.

Bộ quy tắc dùng để duyệt ca và giải thích quyền cho người học:

| Mã | Điều kiện kiểm tra theo CS1-ONLINE-v1 | Kết quả nghiệp vụ |
|---|---|---|
| QT01 | Đúng CS1, CT-CNTT-K2026 phiên bản 1 và kỳ 2027-HK1 | Chọn đúng chương trình và chính sách; không dùng quy tắc của khóa khác |
| QT02 | Xác nhận trong [04/01 08:00, 18/01 08:00), tiên quyết chính thức đạt, không trùng lịch bị cấm | Đủ điều kiện xét nhận vào A; yêu cầu gửi trước hạn nhưng xác nhận sau hạn không tự được nhận |
| QT03 | Còn suất và S02 chưa có đăng ký hiệu lực khác cho OLT101 trong kỳ | Xác nhận đúng một lần đăng ký DK-S02-A; chốt suất cùng quyết định nhận |
| QT04 | Đợt A cố định, mở 11/01 08:00, S02 được nhận 15/01 10:00 | Cấp khoảng tham gia [15/01 10:00, 08/02 08:00), tổng 23 ngày 22 giờ |
| QT05 | Không có quyết định ngoại lệ riêng | Không sinh hạn bài tập, hạn học liệu hoặc lần thi mới từ khoảng tham gia chung |
| QT06 | Hành động thuộc khoảng hiệu lực, đủ các điều kiện riêng của hoạt động | Cho phép hành động đó; ngoài khoảng thì từ chối hoạt động thông thường và kiểm tra quyền ngoại lệ nếu có |
| QT07 | Sự kiện xác nhận được gửi lại với cùng mã quyết định | Giữ nguyên hồ sơ, suất và các mốc đã chốt, không tạo thêm lần đăng ký |
| QT08 | Đến 08/02 08:00 | Hết quyền tham gia thông thường; không tự kết luận trượt, xóa bằng chứng hoặc đóng quyền phúc khảo |

Bản ghi đầu ra nghiệp vụ đã điền đủ cho ca:

| Thuộc tính | Giá trị chốt |
|---|---|
| Đối tượng | S02 / OLT101 / lớp OLT101-A / đợt A / lần đăng ký DK-S02-A |
| Ngữ cảnh | Minh Họa, CS1 / K2026 / CT-CNTT-K2026 phiên bản 1 / 2027-HK1 |
| Căn cứ thời gian | CS1-ONLINE-v1; lịch cố định của A; múi giờ Asia/Ho_Chi_Minh; khoảng [bắt đầu, kết thúc) |
| Xác nhận và hiệu lực | 15/01/2027 10:00; bắt đầu tham gia cùng mốc vì A đã mở |
| Kết thúc tham gia | 08/02/2027 08:00, không bao gồm thời điểm này |
| Quyền riêng | Không có ngoại lệ trong ca; nộp bài và thi phải kiểm tra cửa sổ, điều kiện riêng đã công bố |
| Kết quả tại lúc xác nhận | Đăng ký đã xác nhận; chưa chốt kết quả học tập; không suy ra đủ điều kiện thi |
| Khi hết khoảng tham gia | Ngừng quyền hoạt động thông thường; giữ lần đăng ký và bằng chứng để chốt kết quả theo quy trình |

Tiêu chí nghiệm thu đầu-cuối, cùng áp dụng cho bộ quy tắc trên:

1. **Given** S02 thỏa QT01–QT03 lúc 15/01 10:00, **When** quyết định nhận có hiệu lực, **Then** có đúng một DK-S02-A, một suất được xác nhận và khoảng [15/01 10:00, 08/02 08:00).
2. **Given** DK-S02-A đã được tạo, **When** cùng sự kiện xác nhận được nhận lại ngày 16/01, **Then** không đổi mốc đầu, mốc cuối hoặc số suất; vì gửi lại không phải quyết định nhận mới.
3. **Given** hoạt động thuộc quyền tham gia chung, không bị hạn riêng và S02 đáp ứng điều kiện khác, **When** thực hiện lúc 08/02 07:59:59, **Then** còn trong khoảng; đúng 08:00 thì không còn quyền thông thường.
4. **Given** khoảng tham gia đã hết, **When** tổng hợp kết quả, **Then** vẫn dùng bằng chứng hợp lệ đã có và quy tắc hoàn thành; không gán “trượt” chỉ từ việc hết quyền.

**Nhánh ngoại lệ:** Nếu A vừa hết suất trước khi xác nhận cuối, không tạo DK-S02-A đã xác nhận và không khởi động đồng hồ tham gia. Yêu cầu được đưa vào danh sách chờ hoặc từ chối theo quyết định chính sách; nếu sau đó được mời thì phải kiểm tra lại hạn 18/01 08:00 và các điều kiện hiện tại. Không dùng thời điểm gửi yêu cầu cũ để hợp thức hóa xác nhận ngoài hạn. Hồ sơ chờ vẫn phải được giải thích cho người học, nhưng không được hiển thị là đã có quyền học.

### 6.4. Vì sao chọn các quyết định này?

1. **Chốt quyền ở lần đăng ký, không ở mã OLT101:** A, B, C có mô hình thời gian khác nhau; cùng một học phần không đủ để quyết định hạn của S02. Gắn chương trình, khóa, cơ sở và phiên bản chính sách giúp giải thích đúng căn cứ về sau.
2. **Tách khoảng quyền khỏi trạng thái và kết quả:** “Đã xác nhận” có thể xảy ra trước ngày mở; “hết quyền” không đồng nghĩa “trượt”. Tách biệt giúp không mở nhầm thi hoặc phá dữ liệu chốt điểm khi điều chỉnh một hạn nộp bài.
3. **Chốt suất và nhận học như một quyết định nhất quán:** Nếu kiểm tra rời rồi nhận cả hai người vào suất cuối, lịch tính đúng vẫn tạo quyền học không hợp lệ. Ca hết suất phải có kết quả rõ ràng trước khi cấp khoảng tham gia.
4. **Giữ nguyên mốc khi nhận lại sự kiện:** Dữ liệu đồng bộ có thể được gửi lại; chỉ quyết định mới có thẩm quyền mới thay mốc. Điều này tránh cấp thêm ngày vô ý và bảo vệ khả năng đối chiếu lịch sử.

## 7. Trạng thái đăng ký và đồng hồ tham gia

Không nên dùng một trạng thái “active” để đại diện cho cả việc có suất, đang trong thời gian học, đã hoàn thành và được phép thi.

Một mô hình nghiệp vụ có thể tách:

1. **Trạng thái xử lý đăng ký:** chờ duyệt, chờ chỗ, đã xác nhận, bị từ chối, đã hủy hoặc đã chuyển.
2. **Khoảng quyền tham gia:** chưa tới ngày, đang trong khoảng, đã hết khoảng, được gia hạn cụ thể.
3. **Kết quả học tập:** chưa chốt, hoàn thành, không hoàn thành hoặc đang xử lý kết quả theo quy định.
4. **Điều kiện thi:** đủ điều kiện, chưa đủ, bị đình chỉ hoặc có quyết định đặc biệt.

Ví dụ: S01 được xác nhận ngày 06/01 nhưng chưa tới ngày mở A. Hệ thống không nên hiểu rằng người này đã có 5 ngày hoạt động học từ 06/01 đến 11/01.

Cũng không nên kết luận “hết thời gian = trượt”. Hết thời gian tham gia là một sự kiện về quyền; kết quả học tập còn phụ thuộc bài đã nộp, điểm, điều kiện hoàn thành và quy trình chốt kết quả.

### 7.1. Bản ghi cần truy vết

| Nhóm dữ liệu | Nội dung cần có |
|---|---|
| Định danh | Sinh viên, học phần, lớp, đợt, kỳ, mã lần đăng ký |
| Ngữ cảnh áp dụng | Cơ sở, chương trình áp dụng cho khóa, phiên bản chính sách |
| Mốc xử lý | Thời điểm yêu cầu, xác nhận, hiệu lực, hủy hoặc chuyển |
| Khoảng thời gian | Bắt đầu, kết thúc thông thường, kết thúc sau điều chỉnh |
| Căn cứ | Quy tắc đã dùng, quyết định ngoại lệ, người phê duyệt, lý do |
| Liên kết lịch sử | Lần đăng ký trước/sau khi chuyển, lần học lại, kết quả được công nhận |
| Quyền riêng | Hạn học liệu, bài tập được gia hạn, quyền thi hoặc nộp bù nếu có |

Đây là danh sách thông tin nghiệp vụ, không bắt buộc tất cả phải nằm trong một bảng dữ liệu duy nhất. Quan trọng là giải thích được tại sao hệ thống cho phép hoặc từ chối một hành động tại một thời điểm cụ thể.

## 8. Danh sách chờ và tranh suất cuối

Giả sử đợt B còn một suất, S05 và S06 cùng xác nhận.

- Không được xác nhận cả hai rồi mới phát hiện vượt chỉ tiêu.
- Quy tắc giữ chỗ phải có một kết quả nhất quán: một người được nhận, người còn lại vào danh sách chờ hoặc bị từ chối theo chính sách.
- Việc kiểm tra “chưa có đăng ký hiệu lực khác” cũng phải được bảo đảm khi hai yêu cầu của cùng sinh viên vào A và B xảy ra đồng thời.
- Điều kiện tiên quyết, chương trình áp dụng và xung đột lịch cần được kiểm tra lại ở bước xác nhận cuối, không chỉ lúc gửi yêu cầu ban đầu.

Trong CS1-ONLINE-v1 giả định:

- Người trong danh sách chờ **chưa có quyền tham gia**, chưa được tính thời gian học.
- Khi có suất, lời mời có hiệu lực tối đa 24 giờ, nhưng không được vượt hạn xác nhận đăng ký của đợt.
- Hết hạn lời mời không đồng nghĩa hủy một lần học đã được xác nhận; đó là hai sự kiện khác nhau.
- Nếu xác nhận trước ngày mở đợt, thời gian học vẫn bắt đầu ở ngày mở đợt.
- Nếu xác nhận sau ngày mở đợt, áp dụng quy tắc nhập học muộn của đợt đó.

Ví dụ: lời mời vào B phát hành lúc 07/02 18:00 chỉ còn hiệu lực đến **08/02 08:00**, không phải 08/02 18:00. Việc nhấn chấp nhận đúng 08:00 đã ngoài cửa sổ theo quy ước của bài.

Không tạo một ngày bắt đầu giả từ ngày vào danh sách chờ rồi làm người học mất thời gian trong khi chưa được nhận.

## 9. Chuyển đợt, gia hạn và học lại là ba nghiệp vụ khác nhau

### 9.1. Chuyển đợt

S02 đang ở A và được duyệt chuyển sang B, có hiệu lực lúc 03/02 09:00.

Theo phương án chuyển đợt giả định của CS1-ONLINE-v1:

- Lần đăng ký nguồn kết thúc quyền tham gia tại 03/02 09:00 và mang dấu vết “đã chuyển”.
- Tạo lần đăng ký đích được liên kết với nguồn, bắt đầu tại 03/02 09:00.
- Lần đăng ký đích kết thúc theo B tại 01/03 08:00.
- Việc nhận sang B phải có suất, đáp ứng điều kiện và kiểm tra lịch của B.
- Không đồng thời giữ quyền hoạt động ở cả A và B sau mốc chuyển.

Việc được học đến 01/03 là **hệ quả đã được phê duyệt của chuyển đợt**, không phải vì người học tự nhấn chuyển để làm mới đồng hồ.

Bài tập và bằng chứng từ A chỉ được chuyển sang B nếu có quy tắc ánh xạ tương đương. Cần lưu nguồn, thời điểm làm và kết quả được chấp nhận. Không đổi thời điểm nộp cũ thành thời điểm chuyển; không tự coi bài ở A đã đáp ứng một bài khác của B.

Nếu chuyển thất bại vì B hết chỗ, không được đóng quyền ở A trước rồi để sinh viên rơi vào trạng thái không có lớp. Quy trình phải xác định việc chuyển hoàn tất như một quyết định nhất quán hoặc có cơ chế khôi phục được kiểm soát.

### 9.2. Gia hạn có mục tiêu

Một quyết định gia hạn cần ghi rõ:

- Áp dụng cho lần đăng ký nào, tại cơ sở nào, theo phiên bản chính sách nào.
- Quyền được kéo dài: tham gia học, xem học liệu, nộp bài cụ thể hay hoạt động khác.
- Mốc cũ, mốc mới, lý do và người có thẩm quyền.
- Các ràng buộc ngoài cùng như kết thúc kỳ, lịch thi hoặc hạn chốt kết quả.
- Hoạt động nào đã xảy ra và có được công nhận bổ sung không.

Ví dụ: cho S01 nộp bài BT02 đến 10/02 08:00 **không tự kéo dài** lịch học A, không mở lại mọi bài, không đổi lịch thi và không tăng số lần thi được phép.

Nếu quyết định gia hạn được nhập sau khi hạn cũ đã qua, phải nói rõ có hồi tố hay không và hồi tố cho những bằng chứng nào. Không tự sửa lịch sử thành “sinh viên chưa bao giờ hết hạn”.

### 9.3. Học lại và lần thi khác

Đăng ký học lại cần một lần đăng ký mới, có liên kết với lịch sử cần thiết. Lần đăng ký cũ không bị xóa hoặc được đặt lại như chưa từng học.

Các điểm cần xác nhận theo chương trình và chính sách:

- Có được học lại khi đã hoàn thành nhưng muốn cải thiện kết quả không?
- Kết quả nào được dùng khi xét tốt nghiệp hoặc tính điểm tích lũy?
- Hoạt động đã đạt có được bảo lưu, miễn hay phải làm lại?
- Học phí và nghĩa vụ thanh toán phát sinh cho lần đăng ký mới ra sao?
- Thi lại trong lần đăng ký cũ hay phải có đăng ký học lại?

Một lần thi bổ sung theo quyết định học vụ có thể có cửa sổ riêng. Không được tự tạo quyền học thêm 28 ngày chỉ vì đã tạo thêm lần thi.

## 10. Đo thời gian tham gia không đồng nghĩa đo thời gian mở trang

Cần tách ít nhất ba số đo:

1. **Thời gian được cấp:** độ dài khoảng quyền tham gia.
2. **Thời gian tương tác được ghi nhận:** dữ liệu phiên, truy cập, hoạt động.
3. **Mức tham gia được công nhận:** kết quả áp dụng quy tắc học vụ lên bằng chứng.

Đối với học không đồng bộ, mở video trong một tab không tự chứng minh đã học đủ thời gian. Đối với phiên đồng bộ, thời gian hiện diện cũng phải được đối chiếu lịch phiên, tài khoản và quy tắc công nhận của cơ sở.

### 10.1. Ví dụ cộng thời gian phiên học

Một phiên bắt buộc của A có lịch **19/01/2027, 19:00–20:00**. Quy tắc giả định của CS1-ONLINE-v1 công nhận tham gia phiên nếu có ít nhất 45 phút hiện diện hợp lệ trong lịch phiên.

S02 có hai khoảng kết nối:

- Thiết bị 1: 18:55–19:25.
- Thiết bị 2: 19:20–19:50.

Cách tính:

1. Cắt về lịch phiên: còn 19:00–19:25 và 19:20–19:50.
2. Gộp khoảng chồng lấn: được 19:00–19:50.
3. Thời gian hợp lệ là **50 phút**, không phải 60 phút cộng thô.
4. Nếu tài khoản, bằng chứng và các điều kiện khác hợp lệ, S02 đáp ứng ngưỡng 45 phút của ví dụ.

Không cộng đôi thời gian do dùng hai thiết bị, không cộng thời gian vào phòng trước giờ học và không dùng riêng tổng phút này để kết luận đã hoàn thành toàn bộ học phần.

### 10.2. Sự kiện đến muộn

Giả sử một bài hết hạn tại 01/03 08:00:

- Giao dịch nộp được LMS chấp nhận lúc 07:59:58.
- Sự kiện đồng bộ đến hệ thống tổng hợp lúc 08:02.

Nếu chính sách lấy **thời điểm LMS chấp nhận giao dịch** làm căn cứ và nguồn này đáng tin cậy, bài vẫn đúng hạn. Không lấy thời điểm đồng bộ đến muộn để làm sinh viên mất quyền lợi.

Ngược lại, một đồng hồ trên thiết bị người học hiển thị 07:59 không đủ để khẳng định bài được nộp đúng hạn khi LMS chỉ nhận giao dịch lúc 08:01. Bằng chứng ngoại tuyến, sự cố hoặc nộp bù phải đi theo chính sách ngoại lệ được phê duyệt.

Dữ liệu gửi lại cần được nhận diện để không cộng lại phút hiện diện, không ghi thêm một lần nộp giả và không khởi động lại thời gian học.

## 11. Gắn thời gian với điều kiện học vụ

### Điều kiện tiên quyết

Việc được nhận vào một đợt phải xét theo **chương trình áp dụng cho khóa** của người học. Trong ví dụ, kết quả NHAPMON001 đang chờ duyệt công nhận không được dùng như kết quả đã chính thức hoàn thành.

Nếu kết quả được công nhận sau khi cửa sổ B đóng, đó không tự là căn cứ cho đăng ký hồi tố. Cần một quyết định phù hợp với CS1 và phiên bản chính sách áp dụng.

### Trùng lịch

Hai lớp trực tuyến có thể có giờ tương tác hoặc thi bắt buộc trùng nhau. Cần so sánh lịch thực tế, kể cả những phiên sau ngày chuyển đợt. Nội dung bất đồng bộ chỉ được miễn kiểm tra xung đột nào mà chính sách cho phép, không miễn tất cả xung đột.

### Học phí và khóa quyền

Nếu nghĩa vụ học phí có thể làm tạm khóa quyền, phải phân biệt:

- Đồng hồ học vẫn chạy trong thời gian khóa.
- Đồng hồ được dừng và cấp bù sau khi mở lại.
- Chỉ một số quyền bị khóa.

Bài không giả định lựa chọn nào là mặc định. Cơ sở đào tạo phải chốt chính sách và thông báo cho người học. Không tự cộng ngày bù mỗi lần trạng thái thanh toán thay đổi hoặc đồng bộ lại.

### Phúc khảo

Phúc khảo xử lý kết quả của một bài hoặc lần thi đã xác định. Nếu được thay điểm sau phúc khảo, phải cập nhật các kết luận phụ thuộc theo quy trình học vụ. Điều đó không tự mở lại quyền tham gia đợt, đổi thời gian nộp hoặc tạo lần thi mới.

### Công nhận tín chỉ

Được công nhận tín chỉ có thể làm thay đổi nghĩa vụ học một học phần theo chương trình của khóa. Quyết định đó khác với việc “đã tham gia đủ giờ”. Nếu sinh viên đang đăng ký một đợt, cần xử lý lần đăng ký, suất học và học phí theo chính sách, không tự đánh dấu có mặt ở những phiên chưa học.

## 12. Chính sách thay đổi và cách giải thích kết quả

Một khoảng thời gian đã cấp phải truy ra được quy tắc tạo ra nó. Tối thiểu cần phân biệt:

- Thời gian chính sách có hiệu lực.
- Đối tượng được áp dụng: cơ sở, chương trình, khóa, đợt hoặc nhóm ngoại lệ.
- Phiên bản dùng khi xác nhận đăng ký.
- Quyết định thay đổi quyền đã cấp, nếu có.

Ví dụ: CS1 công bố CS1-ONLINE-v2 cho những đợt mới từ tháng 04. Không tự áp v2 lên A, B và C đã chốt theo v1. Nếu CS1 quyết định chuyển một số đăng ký C sang v2 thì cần ghi rõ nhóm áp dụng, ngày hiệu lực và cách xử lý các hoạt động đã hoàn tất.

Màn hình cho người học nên giải thích được:

> Bạn thuộc lớp OLT101-A, đợt A, lần đăng ký DK-S02-A. Thời gian tham gia: 15/01/2027 10:00 đến trước 08/02/2027 08:00, múi giờ Asia/Ho_Chi_Minh. Đây là đợt cố định nên ngày kết thúc không tính từ lần đăng nhập đầu tiên.

Thông báo không nên chỉ nói “gói học hết hạn”. Trong đào tạo có tín chỉ, người học cần biết hạn nào đã hết và còn được làm gì: xem tài liệu, xem điểm, nộp bù được duyệt hay đề nghị phúc khảo.

## 13. Bộ tình huống kiểm chứng

Các kết quả dưới đây áp dụng riêng cho bối cảnh Minh Họa CS1, chương trình CT-CNTT-K2026 phiên bản 1 và CS1-ONLINE-v1 của bài.

| Tình huống | Kết quả mong đợi |
|---|---|
| Đã xác nhận A ngày 06/01, yêu cầu học ngày 10/01 | Chưa tới ngày mở hoạt động; có suất không đồng nghĩa được học sớm |
| Xác nhận A ngày 15/01 10:00 | Khoảng tham gia là [15/01 10:00, 08/02 08:00) |
| Yêu cầu xác nhận A đúng 18/01 08:00 | Ngoài cửa sổ xác nhận |
| Lần đăng nhập đầu của S03 chậm hai ngày | Không đổi ngày kết thúc 07/04 10:00 |
| Nhận C ngày 20/03 | Không xác nhận theo v1; không âm thầm cấp thời gian ngắn hơn |
| Chấp nhận lời mời B đúng 08/02 08:00 | Lời mời đã hết hiệu lực theo hạn của đợt |
| Hai sinh viên cùng tranh suất cuối của B | Chỉ một xác nhận có suất; người còn lại được xử lý theo danh sách chờ hoặc từ chối |
| Một sinh viên đồng thời đăng ký A và B | Không được có hai đăng ký hiệu lực trái quy tắc; xử lý nhất quán cả khi hai yêu cầu đồng thời |
| Chuyển A sang B thành công lúc 03/02 09:00 | Đóng quyền nguồn và mở quyền đích cùng mốc; giữ liên kết lịch sử |
| Chuyển sang B thất bại vì hết chỗ | Không làm mất quyền A chỉ vì đã bắt đầu yêu cầu chuyển |
| Chỉ gia hạn BT02 | Không tự gia hạn mọi hoạt động hoặc đổi cửa sổ thi |
| Hai thiết bị có thời gian chồng lấn trong ví dụ phiên học | Công nhận 50 phút hợp lệ, không cộng thô 60 phút |
| Sự kiện nộp đến muộn nhưng LMS đã chấp nhận trước hạn | Dùng mốc giao dịch đáng tin cậy theo chính sách, không phạt do độ trễ đồng bộ |
| Kết quả tiên quyết đang chờ công nhận | Chưa coi là hoàn thành tiên quyết theo quy tắc ví dụ |
| Có yêu cầu phúc khảo | Không tự mở lại đợt hoặc tạo thêm lần thi |
| Chính sách v2 chỉ áp dụng đợt mới | Không tự tính lại khoảng quyền đã cấp của A, B, C |

Ngoài các trường hợp thành công, cần kiểm chứng mốc sát hạn, đúng hạn, sau hạn; yêu cầu gửi lại; dữ liệu đồng bộ chậm; hủy và chuyển đồng thời; thay đổi chính sách có và không hồi tố.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy ngày hết hạn của OLT101 áp cho mọi lớp và người học | Nhầm học phần với lần đăng ký; A, B, C mất khác biệt lịch và người vào muộn bị tính sai | Sai: “OLT101 hết hạn 08/02”. Đúng: tra DK-S02-A, lịch A và CS1-ONLINE-v1 rồi cấp [15/01 10:00, 08/02 08:00) |
| Đặt ngày hết hạn bằng lần đăng nhập đầu + 28 ngày | Nhầm tín hiệu truy cập với mốc xác nhận; người học trì hoãn đăng nhập được thêm ngày | Với S03, giữ mốc xác nhận 10/03 10:00 và hạn 07/04 10:00; lần đăng nhập 12/03 không đổi hạn |
| Cấp 28 ngày rồi cắt về ngày đóng ngoài cùng dù chính sách bắt buộc đủ thời lượng | Dùng công thức lấy mốc sớm hơn mà bỏ điều kiện nhận; người học được nhận nhưng không đủ quyền đã cam kết | Kiểm tra thời lượng trước xác nhận C; ca 20/03 bị từ chối theo v1, không âm thầm cấp khoảng ngắn hơn |
| Tính ngày vào danh sách chờ là ngày bắt đầu học hoặc nhận cả hai người tranh suất cuối | Nhầm yêu cầu/giữ chỗ với xác nhận; người chưa có suất mất thời gian hoặc lớp vượt chỉ tiêu | Chốt một kết quả nhận có suất nhất quán; người còn chờ chưa được cấp quyền, khi có lời mời phải xét lại điều kiện và hạn |
| Gia hạn một bài làm mở lại mọi hoạt động và thêm lần thi | Gộp mọi quyền vào một hạn chung; cấp vượt thẩm quyền và làm sai số cơ hội đánh giá | Ghi ngoại lệ theo lần đăng ký và đúng BT02, giữ các hạn khác; lần thi bổ sung chỉ tạo khi có căn cứ riêng |
| Cộng tất cả phút kết nối hoặc dùng giờ đồng bộ làm giờ nộp | Bỏ qua chồng lấn, phạm vi lịch và nguồn thời gian; ghi thừa hiện diện hoặc phạt oan bài đúng hạn | Cắt theo lịch, gộp các khoảng hợp lệ: ca S02 được 50 phút; bài nộp dùng thời điểm LMS chấp nhận theo chính sách, giữ cả mốc đồng bộ để đối soát |
| Áp chính sách mới lên mọi đăng ký cũ, hoặc xóa lần học cũ khi học lại | Không lưu ngữ cảnh hiệu lực; không giải thích được quyền đã cấp và kết quả tích lũy | Giữ chương trình theo khóa, CS1-ONLINE-v1 và lịch sử quyết định; học lại tạo lần đăng ký mới, không biến phúc khảo hay công nhận tín chỉ thành gia hạn mặc định |

## Bài thực hành

Năm bài độc lập dưới đây tăng dần từ tính khoảng đến xử lý ngoại lệ và thiết kế phạm vi quyền. Dùng nguyên bối cảnh CS1, CT-CNTT-K2026 phiên bản 1, CS1-ONLINE-v1, năm 2027, múi giờ và quy ước [bắt đầu, kết thúc) của bài; không cộng dồn kết quả các bài. Các điều kiện nhận khác đã đạt trừ khi đề nêu khác.

1. **Lịch cố định:** S07 được xác nhận vào B lúc 05/02/2027 14:00, không có ngoại lệ. Xuất khoảng tham gia, thời lượng còn lại và kết luận cho hành động thuộc quyền tham gia chung đúng 01/03 08:00.
2. **Lịch cá nhân và gửi lại sự kiện:** S08 được xác nhận vào C lúc 14/03/2027 08:00. Cùng một sự kiện xác nhận được nhận lại ngày 15/03. Xuất mốc bắt đầu, kết thúc, kết quả kiểm tra giới hạn ngoài cùng và quy tắc ngăn tạo lại thời gian học.
3. **Danh sách chờ:** S09 chờ B từ 25/01, được mời lúc 04/02 10:00 và xác nhận lúc 05/02 09:00 khi còn suất. Không có ngoại lệ. Tính hạn lời mời, khoảng tham gia và thời lượng được cấp; giải thích vì sao không lấy 25/01 làm mốc đầu.
4. **Ràng buộc mâu thuẫn:** Quản trị viên muốn kéo cửa sổ tiếp nhận C đến trước 20/03 08:00 nhưng giữ đủ 28 ngày và ngày đóng ngoài cùng 12/04 08:00. Dùng ca yêu cầu 19/03 10:00 để kiểm chứng. Xuất kết luận, thời điểm bắt đầu muộn nhất xét riêng điều kiện đủ 28 ngày và hai phương án sửa kế hoạch cần phê duyệt; không tự ghi đè v1.
5. **Thiết kế quyền ngoại lệ:** Trong nhánh chuyển đợt đã duyệt ở mục 9.1, S02 thuộc B; hạn nộp BT01 ban đầu là 01/03 08:00. Quyết định hợp lệ chỉ cho S02 nộp lại BT01 đến trước 05/03 08:00. Lập bảng tối thiểu bốn quyền gồm tham gia chung, nộp lại BT01, nộp bài khác và thêm lần thi: quyền nào thay đổi, quyền nào giữ nguyên? Nêu tối thiểu bốn thông tin phải lưu và kết luận đối với việc nộp lại BT01 đúng 05/03 08:00.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** Khoảng [05/02/2027 14:00, 01/03/2027 08:00), còn **23 ngày 18 giờ**. Đúng 01/03 08:00 đã ở ngoài khoảng nên không còn quyền tham gia chung. B là lịch cố định nên không cộng 28 ngày từ lúc được nhận.
2. **Bài 2:** Bắt đầu 14/03 08:00, kết thúc trước **11/04/2027 08:00**, đủ 28 ngày lịch và không vượt 12/04 08:00. Sự kiện gửi lại không đổi mốc đầu, cuối hoặc tạo hồ sơ/suất thứ hai; đối chiếu cùng mã quyết định xác nhận vì đây không phải lần nhận mới. Nếu thông điệp có nội dung điều chỉnh khác thì phải xác minh căn cứ thay đổi, không tự xem đó là gia hạn.
3. **Bài 3:** Hạn lời mời là 05/02 10:00, sớm hơn hạn xác nhận B 08/02 08:00. Xác nhận 05/02 09:00 còn hạn, tạo khoảng [05/02 09:00, 01/03 08:00), dài **23 ngày 23 giờ**. Chờ từ 25/01 chưa có quyền học; B đã mở nên bắt đầu tại xác nhận, không phải ngày chờ hay ngày mời.
4. **Bài 4:** Bắt đầu 19/03 10:00 sẽ có kết thúc dự kiến **16/04 10:00**, vượt 12/04 08:00; các yêu cầu không tương thích cho toàn bộ cửa sổ đề xuất. Xét riêng giới hạn và đủ 28 ngày, mốc bắt đầu muộn nhất là **15/03 08:00**, nhưng cửa sổ v1 loại trừ chính mốc đó, nên không tự được nhận ở thời điểm này. Phương án một: giữ cửa sổ v1, chuyển người đến muộn sang đợt khác phù hợp. Phương án hai: phê duyệt kế hoạch mới với ngày đóng ngoài cùng đủ muộn, sau khi kiểm tra kỳ học, hoạt động đánh giá và lịch chốt kết quả; ghi rõ phạm vi và hiệu lực chính sách. Không khắc phục bằng cách âm thầm cấp thiếu 28 ngày.
5. **Bài 5:** Bảng phạm vi phải giữ riêng từng quyền:

   | Quyền | Xử lý theo quyết định |
   |---|---|
   | Tham gia chung của B | Giữ kết thúc 01/03 08:00; không mở lại toàn bộ B |
   | Nộp lại BT01 | Cho phép riêng theo quyết định đến trước 05/03 08:00; không sửa giờ nộp cũ |
   | Nộp bài khác | Không đổi cửa sổ đã công bố vì không thuộc quyết định |
   | Thêm lần thi | Không tự tạo; cần căn cứ và điều kiện riêng |

   Phải lưu DK của S02 ở B và liên kết chuyển từ A, định danh BT01, ngữ cảnh CS1/chương trình theo khóa/CS1-ONLINE-v1, mốc cũ và mới có múi giờ, mã quyết định/người phê duyệt/lý do, phạm vi hiệu lực và lịch sử nộp. Nộp lại đúng 05/03 08:00 ngoài khoảng nên không được chấp nhận bằng ngoại lệ này; cần quyết định khác nếu muốn xử lý thêm. Tách quyền ngăn một gia hạn hẹp biến thành thêm cơ hội học hoặc thi ngoài ý định.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã học phần và kỳ học vẫn chưa đủ để trả lời “sinh viên còn được học đến khi nào”? Nêu hai thông tin còn phải tra.
2. Sinh viên đã xác nhận trước ngày mở đợt có đồng nghĩa đang được tham gia hoạt động không? Vì sao lần đăng nhập đầu thường không thay thế mốc hiệu lực đã chốt?
3. Điều gì xảy ra nếu tác vụ đóng quyền chạy chậm mười phút? Có thể coi mười phút đó là gia hạn mặc định không?
4. Phân biệt thời gian được cấp, thời gian tương tác được ghi nhận và mức tham gia được công nhận. Một quyết định công nhận tín chỉ có chứng minh người học đã có mặt ở mọi phiên không?
5. Học lại, thi lại và phúc khảo khác nhau thế nào về lần đăng ký, lần thi và quyền tham gia?
6. Hai sinh viên có cùng mã học phần nhưng khác khóa hoặc cơ sở có thể dùng cùng quy tắc tiên quyết và thời gian không? Một kết quả đang chờ duyệt công nhận có đủ làm căn cứ hoàn thành tiên quyết trong ví dụ không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Câu 1:** Phải biết ít nhất lớp/đợt và lần đăng ký cụ thể; còn cần cơ sở, chương trình theo khóa, phiên bản chính sách và ngoại lệ. Cùng học phần trong kỳ có thể mở nhiều đợt cố định hoặc cá nhân nên không có một hạn chung cho mọi người.
2. **Câu 2:** Không. Xác nhận có thể mới bảo đảm hồ sơ và suất, còn quyền hoạt động bắt đầu khi đợt mở theo quy tắc. Đăng nhập chỉ là bằng chứng truy cập; dùng nó thay mốc đã chốt sẽ cho phép trì hoãn để kéo dài hạn, trừ khi chính sách xác định rõ đăng nhập là mốc kích hoạt.
3. **Câu 3:** Quyền vẫn được xét theo khoảng hiệu lực tại thời điểm hành động, không theo tốc độ cập nhật trạng thái. Tác vụ chậm không tạo căn cứ gia hạn; nếu đã có hành động bị cho phép sai, cần đối soát và xử lý có thẩm quyền, giữ bằng chứng thay vì sửa lịch sử cho khớp lỗi.
4. **Câu 4:** Thời gian được cấp là khoảng có quyền; thời gian tương tác là bằng chứng hoạt động; mức công nhận là kết luận áp dụng chính sách lên bằng chứng. Công nhận tín chỉ giải quyết nghĩa vụ học theo chương trình, không tạo nhật ký hiện diện giả cho các phiên chưa học.
5. **Câu 5:** Học lại tạo lần đăng ký mới với lịch và lịch sử liên kết. Thi lại là lần thi theo điều kiện được cấp, có thể thuộc lần đăng ký cũ nếu chính sách cho phép, không tự thêm thời gian học. Phúc khảo xét kết quả đã xác định; thay điểm có thể làm đổi kết luận học vụ phụ thuộc nhưng không tự sinh lần thi hoặc mở lại đợt.
6. **Câu 6:** Chỉ dùng chung nếu phạm vi áp dụng được xác nhận tương ứng, không suy từ mã học phần. Theo CS1-ONLINE-v1 và chương trình CT-CNTT-K2026 phiên bản 1, kết quả đang chờ công nhận chưa phải tiên quyết chính thức đạt; sau khi được duyệt vẫn phải xét hạn tiếp nhận, không tự đăng ký hồi tố.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Mỗi khoảng quyền xác định được sinh viên, học phần, lớp, đợt, kỳ và mã lần đăng ký; không chỉ tra theo OLT101.
- [ ] Chỉ ra cơ sở, khóa, phiên bản chương trình và chính sách dùng để tính; ca khác phạm vi không tự kế thừa quy tắc.
- [ ] Phân biệt mô hình cố định, cá nhân và có giới hạn ngoài cùng; kiểm tra yêu cầu đủ thời lượng trước khi xác nhận.
- [ ] Ghi rõ múi giờ, đơn vị thời lượng và quy ước đầu/cuối khoảng; có kết quả cho sát hạn, đúng hạn và sau hạn.
- [ ] Tách cửa sổ xác nhận, khoảng tham gia, hạn học liệu/bài tập, lần thi và phúc khảo; gia hạn một quyền không mở các quyền khác.
- [ ] Kiểm chứng danh sách chờ không tạo quyền học; lời mời bị chặn bởi hạn xác nhận và chỉ một người nhận được suất cuối.
- [ ] Kiểm tra lại tiên quyết đã công nhận, lịch bắt buộc và đăng ký hiệu lực trùng trước bước chốt suất.
- [ ] Chuyển đợt thành công đóng/mở quyền cùng mốc, giữ liên kết và ánh xạ bằng chứng; chuyển thất bại không làm mất quyền nguồn.
- [ ] Bằng chứng được cắt theo lịch, gộp chồng lấn và nhận diện gửi lại; phân biệt giờ giao dịch đáng tin cậy với giờ đồng bộ.
- [ ] Học lại giữ lịch sử cũ; thi lại, phúc khảo và công nhận tín chỉ không tự đặt lại đồng hồ hoặc tạo hiện diện giả.
- [ ] Thay đổi chính sách hoặc ngoại lệ lưu người duyệt, lý do, phạm vi, mốc hiệu lực và cách xử lý hồi tố; người học xem được giải thích đúng quyền còn lại.

## 15. Điểm cần nhớ

- Mã học phần không đủ để xác định thời gian tham gia; phải biết lớp, đợt và lần đăng ký.
- Ngày mở đợt, ngày được nhận, hạn học liệu, hạn bài tập và cửa sổ thi là các khái niệm khác nhau.
- Với nhiều đợt, phải chốt lịch cố định hay thời lượng cá nhân, cách xử lý ngày đóng ngoài cùng và người vào muộn.
- Danh sách chờ không khởi động đồng hồ học; chuyển đợt, gia hạn, học lại và thi lại không được đánh đồng.
- Bằng chứng tham gia phải được lọc theo khoảng hợp lệ, gộp phần chồng lấn và đối chiếu nguồn thời gian đáng tin cậy.
- Mọi kết luận học vụ phải truy vết về cơ sở đào tạo, chương trình áp dụng cho khóa, phiên bản chính sách và quyết định ngoại lệ cụ thể.

## Tài liệu tham khảo

Các nguồn dưới đây giúp tra khung học vụ và cách diễn đạt dữ liệu/bằng chứng; **không nguồn nào xác lập các mốc 28 ngày hay chính sách CS1 giả định của bài**. Với quy định áp dụng thực tế, phải kiểm tra văn bản hiện hành và quy chế đã được cơ sở phê duyệt.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học** — Tra các nội dung về tổ chức đào tạo, đăng ký học tập, đánh giá và công nhận kết quả; dùng làm căn cứ đối chiếu khi phân tích chính sách của cơ sở, không suy ra một lịch trực tuyến chung. Tra tên/số văn bản trên [cổng chính thức Bộ GDĐT](https://moet.gov.vn/).
2. **1EdTech, OneRoster** — Tra cách phân biệt học phần/khóa học, lớp, kỳ học và hồ sơ ghi danh khi trao đổi dữ liệu; dùng để kiểm tra việc gắn thời gian vào đúng đối tượng, không thay thế quy chế học vụ. [Trang chuẩn OneRoster](https://www.1edtech.org/standards/oneroster).
3. **1EdTech, Caliper Analytics** — Tra mô hình sự kiện hoạt động học và ngữ cảnh sự kiện để phân biệt bằng chứng tương tác với quyền tham gia đã cấp; không dùng một sự kiện truy cập để tự kết luận đủ điều kiện học vụ. [Trang chuẩn Caliper Analytics](https://www.1edtech.org/standards/caliper).
4. **ADL Initiative, Experience API (xAPI) Specification** — Tra ngữ nghĩa thời điểm trải nghiệm và thời điểm lưu bản ghi, hữu ích khi phân tích sự kiện đến muộn hoặc gửi lại; việc công nhận hoạt động vẫn theo chính sách của cơ sở. [Đặc tả chính thức xAPI](https://github.com/adlnet/xAPI-Spec).
