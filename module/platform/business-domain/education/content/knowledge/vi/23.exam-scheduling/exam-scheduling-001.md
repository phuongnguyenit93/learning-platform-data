# Đợt thi, môn thi và ca thi của từng kỳ

> **Trọng tâm bài học:** Phân biệt phạm vi kỳ học, đợt thi, môn thi và ca thi để truy từ lịch thi về đúng quyền dự thi và lần đăng ký của từng người. **Nguyên tắc cốt lõi:** Chỉ xác nhận phân công sau khi kiểm chứng chương trình theo khóa, chính sách đúng phiên bản, điều kiện dự thi, xung đột và sức chứa; sửa lịch không tự tạo thêm lần thi.

## Mục tiêu học tập

- Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký, đợt thi, môn thi, ca thi và lần thi bằng một chuỗi truy vết cụ thể.
- Thiết kế phạm vi gộp lớp, tách thành phần đánh giá và ca thay thế dựa trên chương trình áp dụng cho từng khóa.
- Kiểm chứng điều kiện dự thi, khoảng thời gian chồng nhau và sức chứa tại thời điểm xác nhận chỗ.
- Xác định kết quả của hai yêu cầu tranh suất cuối, yêu cầu gửi lại và việc đôn danh sách chờ.
- Đặc tả thay đổi sau công bố, học lại, phúc khảo và công nhận tín chỉ mà không làm mất nguồn đăng ký hoặc lịch sử kết quả.

## 1. Bài toán nghiệp vụ cần giải quyết

Một kỳ học có nhiều lớp học phần, nhưng không phải mỗi lớp tự chọn một ngày thi độc lập. Cơ sở đào tạo có thể tổ chức thi tập trung theo đợt, dùng chung đề cho nhiều lớp, chia một môn thi thành nhiều ca hoặc bố trí thi bổ sung cho một nhóm người học. Nếu hệ thống chỉ lưu `mã học phần + ngày thi`, các câu hỏi quan trọng sẽ không có câu trả lời rõ ràng:

- Đây là lịch dự kiến, lịch đã công bố hay lịch thay thế?
- Môn thi phục vụ lớp học phần nào, thuộc kỳ học nào và đánh giá thành phần nào?
- Người học được dự thi từ lần đăng ký học phần nào? Đã được xác nhận đủ điều kiện chưa?
- Hai ca là hai lựa chọn cho cùng một người học, hai nhóm thi khác nhau hay hai lần thi khác nhau?
- Khi đổi lịch, danh sách dự thi, phòng, cán bộ và kết quả đã phát sinh được xử lý thế nào?

Phân tích kế hoạch thi phải tạo được chuỗi truy vết từ **kỳ học → đợt thi → môn thi → ca thi → người được xếp dự thi**, đồng thời nối về **lớp học phần → lần đăng ký học phần → lần thi**. Hai chuỗi này có liên hệ, nhưng không thể dùng thay nhau.

Mục tiêu của bài là xác định đúng các đối tượng trên, quy tắc liên kết và những quyết định cần chốt trước khi xây dựng chức năng lập lịch. Phần này tập trung vào nghiệp vụ giáo dục và đào tạo, không nhắc lại kỹ thuật BA cơ bản.

## 2. Thống nhất thuật ngữ trước khi mô hình hóa

Tên gọi tại mỗi trường có thể khác nhau. Bảng dưới là bộ thuật ngữ dùng trong bài; khi áp dụng thực tế phải đối chiếu với cơ sở đào tạo đang phân tích.

| Khái niệm | Ý nghĩa nghiệp vụ | Không được hiểu nhầm thành |
|---|---|---|
| Kỳ học | Khoảng tổ chức đào tạo được định danh trong lịch học vụ của một cơ sở; có thể là kỳ chính, kỳ hè hoặc kỳ khác theo chính sách | Chỉ chuỗi nhãn như “học kỳ 1” không kèm năm học và cơ sở |
| Học phần | Đơn vị trong danh mục và chương trình đào tạo, có mã, nội dung và các quy định học tập liên quan | Lớp cụ thể được mở trong một kỳ |
| Lớp học phần | Một lần mở học phần để tổ chức giảng dạy cho một nhóm người học trong kỳ | Một đợt thi hoặc một phòng thi |
| Lần đăng ký học phần | Bản ghi người học đăng ký một lớp học phần; có trạng thái như xác nhận, rút, hủy hoặc hoàn thành | Chỉ cặp người học và mã học phần, vì một người có thể học lại |
| Đợt thi | Phạm vi tổ chức thi có mục đích, đối tượng, thời gian và cơ chế quản lý xác định, gắn với kỳ học theo mô hình của cơ sở | Toàn bộ kỳ học hoặc một ca thi riêng lẻ |
| Môn thi | Đầu mục đánh giá trong kế hoạch của một đợt thi, tham chiếu học phần và thành phần đánh giá cụ thể | Một học phần mới trong chương trình hoặc toàn bộ kết quả học phần |
| Ca thi | Một phiên tổ chức môn thi tại khoảng thời gian xác định, có hình thức thi và nguồn lực tương ứng | Lần thi cá nhân của tất cả người có tên trong ca |
| Phân công dự thi | Việc xếp một đối tượng đủ điều kiện vào ca, phòng hoặc nhóm thi cụ thể | Bằng chứng người đó đã thực sự làm bài thi |
| Lần thi | Hồ sơ tham gia một lần đánh giá của một người học, gắn với nguồn đủ điều kiện và kết quả hoặc trạng thái tham gia | Mỗi bản sửa lịch hoặc mỗi lần đổi phòng |

**Ví dụ phân biệt:** học phần `CSDL201` được mở thành hai lớp `CSDL201-A` và `CSDL201-B` trong kỳ `2027-HK1`. Sinh viên An có lần đăng ký `DK-101` tại lớp A. An được xếp vào ca `CA-01`. Đổi An sang `CA-02` trước khi thi chỉ thay đổi phân công theo quy trình được duyệt, không tự động tạo “lần thi thứ hai”. Ngược lại, một lần thi lại được cho phép sau kết quả không đạt là một sự kiện nghiệp vụ khác, không phải đổi ca của lịch cũ.

## 3. Định danh kỳ học và các phạm vi thời gian

Không nên dùng năm học làm khóa thay cho kỳ học. Một kỳ cần đủ thông tin để phân biệt ít nhất cơ sở đào tạo, năm học, loại kỳ và mã kỳ. Nếu có nhiều phân hiệu, hệ đào tạo hoặc lịch học vụ khác nhau, cần chốt chúng là thuộc tính của kỳ hay một phạm vi quản lý riêng.

Trong nghiệp vụ thi thường tồn tại nhiều mốc thời gian:

1. **Kỳ tổ chức thi:** nơi kế hoạch thi đang được quản lý.
2. **Kỳ của lần đăng ký gốc:** kỳ mà người học đăng ký lớp học phần tạo ra quyền dự thi.
3. **Khoảng tổ chức đợt thi:** phạm vi thời gian cho phép xếp các ca của đợt.
4. **Thời điểm chốt điều kiện, chốt danh sách và công bố:** các mốc điều hành, không nhất thiết trùng ngày bắt đầu thi.
5. **Thời điểm ghi nhận kết quả:** có thể sau khi kỳ tổ chức đã kết thúc về mặt lịch.

Ví dụ, một đợt thi bổ sung trong kỳ hè có thể phục vụ hồ sơ được hoãn thi hợp lệ từ kỳ trước. Khi chính sách cho phép, hệ thống phải giữ cả kỳ tổ chức hiện tại và nguồn đăng ký cũ, không đổi kỳ của bản đăng ký để làm dữ liệu có vẻ đồng nhất.

Cũng cần xác định quy ước múi giờ và thời gian kết thúc. Với các ca trực tuyến hoặc nhiều địa điểm, nhãn “8 giờ sáng” là chưa đủ để phát hiện xung đột. Thời điểm bắt đầu, thời điểm kết thúc và múi giờ dùng khi công bố phải có cách hiểu thống nhất.

## 4. Mô hình hóa đợt thi

### 4.1. Đợt thi trả lời những câu hỏi nào?

Một đợt thi phải làm rõ:

- Do đơn vị nào quản lý và ai có thẩm quyền duyệt?
- Thuộc kỳ tổ chức nào? Nhận đối tượng từ kỳ hoặc chương trình nào?
- Mục đích là thi kết thúc học phần, thi bổ sung, thi lại hay một loại đánh giá khác?
- Cửa sổ thời gian tổ chức, hạn chốt danh sách và thời điểm công bố là gì?
- Điều kiện dự thi, quy tắc tạo lần thi và quy tắc dùng kết quả căn cứ vào phiên bản chính sách nào?
- Quyền điều chỉnh sau công bố được giới hạn ra sao?

Không nên gắn cứng “đợt số 1 là thi chính, đợt số 2 là thi lại”. Số thứ tự thường chỉ là cách đặt tên; mục đích nghiệp vụ phải được lưu rõ. Một cơ sở có thể có nhiều đợt cùng loại trong một kỳ.

### 4.2. Thuộc tính cần phân tích

| Nhóm | Thông tin cần xác định |
|---|---|
| Nhận diện | Mã đợt, tên hiển thị, cơ sở đào tạo, đơn vị phụ trách, kỳ tổ chức |
| Phạm vi | Loại đợt, hệ đào tạo, chương trình hoặc nhóm khóa được phục vụ, nguồn đăng ký hợp lệ |
| Mốc thời gian | Cửa sổ thi, hạn bổ sung hồ sơ, thời điểm chốt danh sách, mốc công bố |
| Căn cứ | Chính sách học vụ, chính sách thi, văn bản phê duyệt ngoại lệ nếu có |
| Điều hành | Người lập, người duyệt, trạng thái, phiên bản kế hoạch, lý do sửa đổi |

Tách thông tin chính sách khỏi tên đợt giúp tránh suy diễn. Tên “Thi bổ sung kỳ 1” không tự xác định ai được thi, có tính thêm lượt thi hay không, hoặc điểm sẽ thay thế kết quả nào.

### 4.3. Vòng đời tham khảo

`Nháp → Đang kiểm tra → Đã duyệt → Đã công bố → Đang tổ chức → Đã kết thúc → Đã đóng`

Đây là mô hình minh họa, không phải quy định bắt buộc cho mọi cơ sở. Khi phân tích, cần xác định ý nghĩa từng trạng thái:

- **Đã duyệt** cho biết kế hoạch được người có thẩm quyền chấp thuận; chưa chắc người học đã được thông báo.
- **Đã công bố** tạo ra một phiên bản lịch mà người học và đơn vị tổ chức có thể căn cứ để thực hiện.
- **Đã kết thúc** nghĩa là không còn ca diễn ra trong phạm vi đợt; chấm bài hoặc phúc khảo có thể vẫn đang xử lý.
- **Đã đóng** giới hạn việc chỉnh sửa theo chính sách; không đồng nghĩa mất quyền truy vết hoặc tự động bác bỏ mọi yêu cầu phúc khảo.

Cần có nhánh hủy hoặc tạm dừng kèm lý do, người quyết định và cách xử lý các đối tượng đã bị ảnh hưởng.

## 5. Môn thi không chỉ là mã học phần

### 5.1. Khóa nghiệp vụ phải đủ nghĩa

Một môn thi trong kế hoạch nên tham chiếu rõ:

- Đợt thi đang tổ chức.
- Học phần và phiên bản học phần hoặc quy tắc đánh giá áp dụng.
- Thành phần đánh giá, chẳng hạn thi cuối kỳ lý thuyết hoặc thi thực hành.
- Các lớp học phần và nguồn đăng ký được đưa vào phạm vi.
- Thời lượng, hình thức thi và những yêu cầu tổ chức có liên quan.
- Cách tách hoặc gộp nhóm đối tượng theo chính sách.

Một học phần có cả lý thuyết và thực hành có thể cần hai đầu mục thi. Ngược lại, nhiều lớp học phần của cùng học phần có thể tham gia chung một môn thi nếu điều kiện học thuật và tổ chức cho phép. Vì vậy, không đặt ràng buộc máy móc “một học phần chỉ có một môn thi trong kỳ”.

### 5.2. Khi nào có thể gộp nhiều lớp?

Việc gộp cần được xác nhận về mặt nghiệp vụ, không chỉ dựa vào việc hai lớp dùng cùng mã học phần. Cần kiểm tra:

- Nội dung, chuẩn đầu ra và thành phần đánh giá có tương thích không?
- Thời lượng, hình thức, ngôn ngữ thi và thang điểm có phù hợp không?
- Các khóa có áp dụng cùng quy tắc đánh giá hoặc có quyết định cho phép dùng chung không?
- Đề thi, bảo mật đề và yêu cầu về thời gian có cho phép chia nhiều ca không?
- Kết quả có thể trả đúng về từng lần đăng ký mà không làm mất nguồn gốc không?

Không tự gộp các học phần tương đương chỉ vì chúng được dùng để thay thế nhau trong một chương trình. **Công nhận tương đương để tích lũy tín chỉ** và **được phép thi chung một đầu mục đánh giá** là hai quyết định khác nhau.

### 5.3. Một môn thi có nhiều ca

Một môn thi có thể có nhiều ca vì giới hạn phòng máy, quy mô người dự thi hoặc hình thức vấn đáp. Khi đó phải chốt:

- Người học được phân ca hay được chọn ca?
- Có được chuyển ca, và đến thời điểm nào?
- Một người cần thi đúng một ca hay phải hoàn thành nhiều phần ở nhiều ca?
- Nếu cùng bộ đề được sử dụng, các ca có buộc diễn ra đồng thời không?
- Hủy một ca ảnh hưởng toàn bộ môn thi hay chỉ nhóm phân công của ca đó?

Nếu đánh giá gồm hai phần bắt buộc, nên thể hiện rõ hai thành phần hoặc hai phiên bắt buộc. Không giả định rằng cứ có nhiều ca dưới một môn thi thì người học phải dự tất cả.

## 6. Ca thi, phòng thi và nhóm thi

Ca thi mô tả **khoảng thời gian thực hiện đánh giá**. Phòng thi mô tả **nơi hoặc tài nguyên tổ chức**. Một ca có thể sử dụng nhiều phòng; một phòng có thể được sử dụng cho nhiều ca không xung đột.

Đối với bài thi vấn đáp hoặc thực hành theo lượt, cơ sở có thể cần nhóm thi hoặc lượt hẹn chi tiết bên trong ca. Cần phân biệt thời gian người học phải có mặt với thời gian thực hiện bài thi. Nếu chỉ lưu một khung lớn cho cả buổi, có thể gây báo trùng không đúng hoặc bỏ sót xung đột ở mức lượt hẹn.

| Thông tin ca | Ý nghĩa cần làm rõ |
|---|---|
| Bắt đầu và kết thúc | Khoảng diễn ra đánh giá; có thể suy ra từ thời lượng nhưng phải quản lý nhất quán |
| Giờ có mặt | Mốc người học cần hiện diện theo thông báo; không thay cho thời gian bắt đầu thi |
| Địa điểm, hình thức | Trực tiếp, trực tuyến hoặc kết hợp; ghi đủ địa điểm hoặc tài nguyên phục vụ |
| Sức chứa được duyệt | Khả năng tiếp nhận sau khi áp dụng cách bố trí thi, không mặc định bằng sức chứa lớp học |
| Phân bổ phòng, nhóm | Cách chia đối tượng trong cùng ca; phải kiểm soát trùng và thiếu người |
| Cán bộ, thiết bị | Nguồn lực bắt buộc để ca có thể tổ chức |
| Trạng thái, phiên bản | Cho biết đây là dự kiến hay lịch hiệu lực đã công bố |

Hai môn thi có thể có ca cùng giờ nhưng không phải cùng một bản ghi ca. Nếu trường dùng khái niệm “khung ca chung” như ca sáng hoặc ca chiều, cần tách **khung thời gian dùng chung** khỏi **phiên thi của một môn**. Dùng chung khung giờ không có nghĩa là gộp danh sách, đề thi và kết quả.

Việc cùng dùng một phòng tại cùng thời điểm, nếu được cơ sở cho phép cho nhiều nhóm, phải có phân bổ chỗ và nguồn lực đủ chi tiết. Không dùng một cờ bỏ qua xung đột để thay thế quyết định tổ chức.

## 7. Mối quan hệ và những ràng buộc không được mất

Mô hình quan hệ khái quát:

```mermaid
flowchart TD
    KY["Kỳ tổ chức"] --> DOT["Đợt thi"]
    DOT --> MON["Môn thi"]
    MON --> HP["Học phần và thành phần đánh giá"]
    MON --> LHP["Nguồn lớp học phần được phép"]
    MON --> CA["Ca thi"]
    CA --> PHONG["Phân bổ phòng và tài nguyên"]
    CA --> PC["Phân công dự thi"]
    PC --> QUYEN["Quyền dự thi của người học"]
    QUYEN --> DK["Lần đăng ký học phần gốc"]
    QUYEN --> CANCU["Điều kiện và quyết định ngoại lệ"]
    QUYEN --> LAN["Lần thi theo quy tắc của cơ sở"]
    DK --> CT["Chương trình áp dụng cho khóa"]
    CANCU --> CS["Cơ sở và phiên bản chính sách"]
```

Sơ đồ chỉ mô tả quan hệ nghiệp vụ, không bắt buộc mọi nhánh là một bảng dữ liệu. Với thi bổ sung hoặc thi lại, nguồn quyền dự thi có thể cần thêm quyết định được duyệt. Không được tạo một “đăng ký giả” chỉ để lấp chỗ trống trong mô hình.

Các bất biến cần giữ:

1. Mỗi ca phải xác định được môn thi và đợt thi đang quản lý nó.
2. Mỗi phân công phải truy được người học, nguồn đủ điều kiện, thành phần đánh giá và phiên bản lịch áp dụng.
3. Một người không bị xếp trùng hai ca thay thế nhau cho cùng một quyền dự thi; nếu có nhiều phần bắt buộc, mô hình phải nêu rõ.
4. Số chỗ được xác nhận không vượt sức chứa được duyệt của ca hoặc từng phòng, trừ trường hợp chính sách cho phép một cơ chế khác được mô hình hóa riêng.
5. Đổi ca, đổi phòng hoặc sửa phiên bản lịch không tự làm tăng số lần thi.
6. Kết quả đã ghi nhận không bị chuyển sang lần đăng ký khác chỉ vì người học có nhiều lần học cùng học phần.
7. Các quyết định công nhận tín chỉ, học lại, hoãn thi hoặc cho thi lại phải giữ nguồn gốc và thời điểm hiệu lực.

## 8. Chương trình theo khóa và phiên bản chính sách

### 8.1. Vì sao phải truy về chương trình áp dụng?

Cùng một học phần có thể xuất hiện trong nhiều chương trình hoặc khóa với yêu cầu khác nhau. Hệ thống cần biết người học đang chịu chương trình nào và phiên bản nào, thay vì lấy mặc định từ danh mục học phần mới nhất.

Ở bước lập kế hoạch thi, chương trình theo khóa giúp kiểm tra đúng nguồn đăng ký và nghĩa vụ đánh giá. Điều kiện tiên quyết thường được xét tại đăng ký học phần, nhưng phát hiện sai nguồn hoặc dữ liệu chương trình thay đổi trước kỳ thi vẫn cần một quy trình xử lý rõ. Không tự ý thu hồi quyền dự thi chỉ vì quy tắc hiện hành khác với quy tắc đã áp dụng khi người học đăng ký.

Với tín chỉ được công nhận, cần biết quyết định công nhận đáp ứng học phần hoặc phần yêu cầu nào. Không đưa người học vào danh sách dự thi chỉ vì học phần còn xuất hiện trên kế hoạch học tập; cũng không loại họ khi quyết định chỉ công nhận một phần chưa đáp ứng nghĩa vụ đánh giá đang xét.

### 8.2. Gắn quy tắc với đúng căn cứ

Mỗi quy tắc nên truy được bộ thông tin: **cơ sở đào tạo + mã chính sách + phiên bản + phạm vi áp dụng + thời điểm hiệu lực + quyết định ngoại lệ nếu có**.

Không chỉ chọn chính sách bằng ngày diễn ra ca thi. Chính sách có thể quy định phạm vi theo khóa tuyển sinh, chương trình, kỳ đăng ký gốc hoặc điều khoản chuyển tiếp. Khi một người thuộc nhiều phạm vi, cơ sở phải xác định thứ tự ưu tiên hoặc thẩm quyền xử lý.

Ví dụ các quy tắc phải được xác minh tại cơ sở:

- Trạng thái đăng ký nào được xét dự thi?
- Chuyên cần, đánh giá quá trình, học phí hoặc hồ sơ học vụ có ảnh hưởng điều kiện dự thi không?
- Thi bổ sung do hoãn có tính là lần thi mới không?
- Điểm thi lại có giới hạn, thay thế hay được giữ cùng các kết quả trước đó?
- Học lại tạo lần đăng ký mới và xử lý kết quả cũ theo cách nào?
- Ai có quyền cho ngoại lệ và thời điểm nào không được sửa lịch thông thường nữa?

Bài này không áp đặt tỷ lệ chuyên cần, ngưỡng điểm, hạn nộp học phí hay số lần thi chung cho mọi trường. Đó là dữ liệu chính sách phải có nguồn xác nhận cụ thể.

## 9. Luồng lập kế hoạch từ nguồn đào tạo đến công bố

### Bước 1. Xác định phạm vi đợt thi

Chọn kỳ tổ chức, loại đợt, các đơn vị và đối tượng được phục vụ. Liệt kê rõ nguồn đăng ký cũ nếu có thi bổ sung từ kỳ trước. Chốt chính sách và thẩm quyền quyết định.

### Bước 2. Tạo các môn thi

Từ lớp học phần và kế hoạch đánh giá, lập các đầu mục môn thi. Kiểm tra việc gộp lớp, tách thành phần và thời lượng. Không dùng số lớp học phần để suy ra chắc chắn số môn thi.

### Bước 3. Xác định tập người có thể dự thi

Tổng hợp từ các lần đăng ký hợp lệ và quyết định bổ sung. Phân loại ít nhất: đủ điều kiện, chưa đủ dữ kiện để kết luận, không đủ điều kiện và ngoại lệ được duyệt. Chưa đủ dữ kiện không đồng nghĩa với đủ điều kiện.

### Bước 4. Lập ca và phân bổ nguồn lực

Chọn thời gian, địa điểm, hình thức, sức chứa, phòng và cán bộ. Tách ràng buộc bắt buộc khỏi ưu tiên tối ưu hóa. Chỉ tối ưu khoảng cách giữa các môn sau khi các điều kiện bắt buộc đã được đáp ứng.

### Bước 5. Xếp người vào ca

Dùng tập đủ điều kiện và cơ chế phân ca được phép. Nếu người học chọn ca, phải có quy tắc xác nhận chỗ, chuyển ca và danh sách chờ. Nếu trường phân ca, không mặc định tồn tại cơ chế tự đăng ký.

### Bước 6. Kiểm tra và duyệt

Kiểm tra trùng lịch người học, cán bộ, phòng, thiết bị, sức chứa và các ràng buộc đề thi. Ghi rõ lỗi chặn công bố và cảnh báo cần người có thẩm quyền chấp nhận.

### Bước 7. Công bố một phiên bản lịch

Công bố lịch có mã phiên bản, thời điểm hiệu lực và tập đối tượng nhận thông báo. Lưu bằng chứng công bố. Thông báo đã gửi không thay thế kiểm tra lịch đang có hiệu lực, và gửi thất bại không nên bị ghi như đã thông báo thành công.

### Bước 8. Quản lý thay đổi và bàn giao tổ chức thi

Mỗi thay đổi cần đánh giá lại đối tượng bị ảnh hưởng, tạo phiên bản hoặc lịch sử điều chỉnh phù hợp, thông báo lại và đồng bộ danh sách phục vụ điểm danh. Sau khi có biên bản hoặc kết quả, không xử lý đổi lịch như một thao tác sửa nháp.

## 10. Ràng buộc lịch, sức chứa và tranh suất cuối

### 10.1. Trùng lịch không chỉ là cùng giờ bắt đầu

Hai khoảng thời gian chồng nhau khi:

```text
bat_dau_A < ket_thuc_B  và  bat_dau_B < ket_thuc_A
```

Đây là phép kiểm tra khoảng nửa kín thông thường. Nếu hai ca nối tiếp sát nhau, công thức không báo trùng nhưng chính sách có thể yêu cầu thêm thời gian di chuyển, chuẩn bị phòng, có mặt hoặc nghỉ giữa hai bài. Các khoảng đệm phải được nêu rõ, không giấu trong một hằng số không có căn cứ.

Cần kiểm tra theo đúng tập người dự thi, không chỉ theo tên lớp. Một người có thể học ghép, học lại hoặc có đăng ký ở nhiều lớp. Cũng cần kiểm tra các lịch học hoặc hoạt động bắt buộc khác nếu cơ sở yêu cầu tránh xung đột với chúng.

### 10.2. Sức chứa là số chỗ đã được phép dùng

Với phòng máy, số máy hoạt động và phần mềm phù hợp có thể nhỏ hơn số ghế. Với người học được phê duyệt hỗ trợ đặc thù, cách bố trí hoặc thời lượng có thể khác. Phải đánh giá tài nguyên thực tế của ca, không chỉ cộng sức chứa danh nghĩa của các phòng.

Chỉ người cần biết mới được xem căn cứ nhạy cảm của việc hỗ trợ. Lịch công bố chỉ cần thể hiện bố trí phù hợp, không công khai chi tiết hồ sơ cá nhân.

### 10.3. Tranh chỗ khi tự chọn ca

Nếu chính sách cho phép tự chọn ca và chỉ còn một chỗ, hai yêu cầu đến gần đồng thời không được cùng nhận trạng thái xác nhận. Nghiệp vụ cần quy định:

- Thời điểm nào chỗ được coi là đã giữ hoặc đã xác nhận?
- Nếu có giữ chỗ tạm thời, giữ bao lâu và khi hết hạn xử lý thế nào?
- Yêu cầu gửi lại do mất kết nối có được nhận diện là cùng một thao tác không?
- Danh sách chờ có tồn tại không, xếp theo tiêu chí nào và ai được đôn lên?
- Người đang chờ có bị hiểu nhầm là đã có chỗ để đi thi không?

Quy tắc “một chỗ chỉ xác nhận cho một quyền dự thi” phải được bảo đảm tại thời điểm ghi nhận quyết định, không chỉ kiểm tra khi mở màn hình. Người trong danh sách chờ chỉ được tính vào số chỗ xác nhận sau khi được đôn và hoàn tất điều kiện nhận chỗ theo chính sách.

## 11. Sản phẩm mẫu: đặc tả kế hoạch thi đầu-cuối

### 11.1. Dữ kiện giả định

Tất cả mã, mốc thời gian và quy tắc dưới đây phục vụ học tập, không đại diện quy định của một trường thật.

Cơ sở giả định `CS-A` tổ chức kỳ `2027-HK1` và đợt `DOT-CK-01` dành cho thi cuối kỳ. Khóa `K27` áp dụng chương trình `CT-CNTT-K27/v1`; khóa `K26` áp dụng `CT-CNTT-K26/v2`. Quyết định của cơ sở cho phép hai khóa cùng thi đầu mục lý thuyết `MT-CSDL-LT` của học phần `CSDL201` vì yêu cầu đánh giá phù hợp.

Căn cứ tổ chức là chính sách `THI-CS-A/v3`, áp dụng cho đợt này theo quyết định phê duyệt. Trong tình huống:

- Chỉ lần đăng ký đã xác nhận và được kết luận đủ điều kiện mới được xếp chỗ chính thức.
- Người học chọn một trong hai ca thay thế nhau của `MT-CSDL-LT`.
- Danh sách chờ xếp theo thứ tự yêu cầu hợp lệ được hệ thống ghi nhận; một yêu cầu chưa xác nhận chỗ không phải giấy dự thi.
- Chính sách không cho phép đổi ca sau khi ca nguồn đã bắt đầu; trường hợp bất khả kháng phải qua quyết định riêng.
- Quyết định công nhận toàn bộ học phần có hiệu lực trước khi chốt danh sách sẽ loại nghĩa vụ thi của học phần đó.

| Nguồn | Dữ kiện |
|---|---|
| `LHP-A` | 18 lần đăng ký đang được xét của khóa K27 |
| `LHP-B` | 13 lần đăng ký đang được xét của khóa K26, trong đó có một lần đăng ký học lại |
| Điều kiện | Trong 31 lần đăng ký, 2 đã rút hợp lệ, 1 không đủ điều kiện, 1 có quyết định công nhận toàn bộ học phần; bốn trường hợp là bốn người khác nhau |
| `CA-01` | Ngày 10/01/2027, 08:00–09:30, 15 chỗ được duyệt |
| `CA-02` | Ngày 10/01/2027, 13:30–15:00, 15 chỗ được duyệt |
| Xung đột cá nhân | Người học `SV-09` đủ điều kiện nhưng có ca môn khác 08:30–10:00 cùng ngày |
| Quy tắc đề thi | Cơ sở phê duyệt hai bộ đề riêng phù hợp với việc tổ chức hai ca; không mặc định dùng lại cùng một đề |

Trong tình huống này, 27 trường hợp còn lại đều có đăng ký đã xác nhận và được kết luận đủ điều kiện. Số người có thể xếp chỗ chính thức là `31 − 2 − 1 − 1 = 27`. Tổng sức chứa là `15 + 15 = 30`, dư 3 chỗ. Tuy nhiên, dư chỗ toàn môn không có nghĩa mỗi yêu cầu chọn ca đều được đáp ứng.

### 11.2. Sản phẩm bàn giao: bộ quy tắc và đầu ra kế hoạch

Bộ đặc tả dưới đây là sản phẩm hoàn chỉnh cho phạm vi tình huống: sàng lọc nguồn, công bố hai ca, xác nhận lựa chọn, xử lý thay đổi và bàn giao tổ chức. Đây là quy tắc giả định của `CS-A/THI-CS-A/v3`, không phải mặc định của các cơ sở khác. Mỗi quyết định phải lưu lần đăng ký nguồn, chương trình theo khóa và căn cứ được dùng.

| Mã | Điều kiện xét | Quyết định và đầu ra bắt buộc |
|---|---|---|
| QT-01 | Lần đăng ký đã rút hợp lệ | Không tạo phân công hiệu lực; giữ lý do loại và nguồn đăng ký |
| QT-02 | Không đủ điều kiện dự thi | Không xác nhận chỗ; lưu kết luận và căn cứ, không biến thành danh sách chờ vì thiếu chỗ |
| QT-03 | Được công nhận toàn bộ học phần, hiệu lực trước chốt | Loại nghĩa vụ thi theo quyết định; lưu liên kết quyết định thay vì xóa đăng ký |
| QT-04 | Chưa đủ dữ kiện hoặc chưa có căn cứ gộp khóa | Chuyển xử lý hồ sơ/phê duyệt, chưa cho công bố phần bị ảnh hưởng; không suy đoán đủ điều kiện |
| QT-05 | Đủ điều kiện, ca phù hợp, không trùng lịch và còn chỗ | Xác nhận đúng một phân công hiệu lực cho quyền dự thi của `MT-CSDL-LT`; ghi ca và phiên bản lịch |
| QT-06 | Hai yêu cầu hợp lệ tranh chỗ cuối | Chỉ một yêu cầu được xác nhận theo thứ tự được ghi nhận; yêu cầu sau vào chờ. Gửi lại cùng thao tác trả lại quyết định cũ, không chiếm chỗ thứ hai |
| QT-07 | Có chỗ trống và người đứng đầu danh sách chờ | Kiểm tra lại quyền dự thi, xung đột và phân công hiện tại trước khi đôn; chỉ sau xác nhận mới tính vào sức chứa |
| QT-08 | Đề nghị chuyển ca trước khi ca nguồn bắt đầu | Xác nhận ca đích chỉ khi đủ điều kiện và còn chỗ, đồng thời kết thúc hiệu lực phân công nguồn; nếu thất bại thì giữ nguyên chỗ nguồn |
| QT-09 | Ca nguồn đã bắt đầu | Không chuyển bằng luồng thông thường; ghi yêu cầu và chuyển người có thẩm quyền xem xét bất khả kháng, không tự tạo lần thi mới |
| QT-10 | Có điểm danh, bài làm hoặc yêu cầu phúc khảo | Bàn giao theo đúng lần thi và lần đăng ký; lưu trạng thái tham gia, phiên bản kết quả và các điều chỉnh, không sửa ca cũ để che mất sự kiện |

Đối với ca thay thế nhau, QT-01 đến QT-04 là các cổng kiểm tra trước QT-05 đến QT-08. Kết luận “không còn nghĩa vụ thi” phải dựa vào phạm vi công nhận ở QT-03, không áp dụng cho mọi quyết định công nhận một phần.

| Bước đầu-cuối | Đầu ra kiểm chứng được của tình huống |
|---|---|
| Chốt nguồn và căn cứ | `CS-A`, kỳ `2027-HK1`, đợt `DOT-CK-01`, hai chương trình theo khóa và `THI-CS-A/v3`; có quyết định thi chung hai khóa |
| Sàng lọc | 31 nguồn đăng ký được đối chiếu; 4 trường hợp loại có lý do riêng; tập có thể xếp chính thức còn 27 người |
| Lập kế hoạch | Một môn `MT-CSDL-LT`; `CA-01` và `CA-02` ngày 10/01/2027 với thời gian, sức chứa như bảng đầu vào; hai bộ đề được duyệt |
| Kiểm tra lựa chọn | `SV-09` bị chặn ở `CA-01` vì chồng thời gian; yêu cầu vào `CA-02` chỉ được xác nhận nếu các kiểm tra còn lại đạt |
| Duyệt và công bố | Bản công bố minh họa `LICH-CSA-V1` chứa hai ca, phạm vi đủ điều kiện, mã căn cứ, thời điểm hiệu lực và danh sách nơi nhận; ghi riêng kết quả thông báo |
| Chọn ca và chốt danh sách | Mỗi xác nhận chứa người học, lần đăng ký, quyền dự thi, ca và `LICH-CSA-V1`; số xác nhận từng ca không vượt 15, tổng không vượt 27 người có quyền hiện tại |
| Bàn giao và xử lý sau thi | Danh sách hiệu lực được bàn giao cho điểm danh; kết quả hoặc vắng/hoãn giữ đúng nguồn, phúc khảo đi theo hồ sơ kết quả, không theo thao tác đổi ca |

Không đủ dữ kiện về lựa chọn của 27 người để lập danh sách cá nhân cuối cùng. Sản phẩm ở đây là bộ quy tắc và hợp đồng đầu ra; 30 chỗ thiết kế không phải 30 quyền dự thi, và công bố hai ca chưa đồng nghĩa cả 27 người đã chọn được ca.

### 11.3. Tiêu chí chấp nhận và nhánh biên

- **AC-01:** Cho trước 31 nguồn với bốn trường hợp loại độc lập như dữ kiện; khi chốt tập đủ điều kiện; thì thu được 27 người, mỗi trường hợp loại có lý do và nguồn kiểm chứng.
- **AC-02:** Cho trước `SV-09` có ca khác 08:30–10:00; khi chọn `CA-01` 08:00–09:30; thì từ chối xác nhận vì chồng khoảng thời gian, dù giờ bắt đầu khác nhau.
- **AC-03:** Cho trước `CA-02` đã có 14 xác nhận và hai yêu cầu hợp lệ đến gần đồng thời; khi ghi nhận quyết định; thì chỉ có 15 xác nhận, một yêu cầu ở trạng thái chờ, không cấp hai phiếu dự thi cho cùng chỗ cuối.
- **AC-04:** Cho trước người có chỗ nguồn yêu cầu chuyển ca và ca đích đã hết chỗ; khi xử lý; thì trả kết quả không chuyển được, giữ chỗ nguồn, không tự hủy phân công và không tăng số lần thi.
- **AC-05:** Cho trước lịch đã công bố cần sửa giờ; khi thay thế bằng `LICH-CSA-V2`; thì kiểm tra lại xung đột, giữ V1 để truy vết và cập nhật danh sách, thông báo cho đúng nhóm ảnh hưởng trước khi dùng V2.
- **AC-06:** Cho trước một bài thi được phúc khảo sau khi đợt kết thúc; khi có quyết định sửa điểm; thì thêm phiên bản kết quả của đúng lần thi, giữ kết quả cũ và căn cứ, không sinh ca hoặc lần thi mới.

Ba lựa chọn thiết kế quan trọng:

1. **Tách tập đủ điều kiện khỏi tập đã có chỗ:** 27 người có thể xếp không bảo đảm 27 người đã được xác nhận; nhờ vậy danh sách chờ và lỗi chọn ca không bị che bởi sức chứa toàn môn.
2. **Giữ chương trình và lần đăng ký nguồn khi gộp khóa:** Thi chung tiết kiệm nguồn lực nhưng không hợp nhất lịch sử học lại hoặc thay quy tắc đánh giá của một khóa bằng quy tắc của khóa khác.
3. **Tách phiên bản lịch khỏi lần thi và kết quả:** Chuyển ca hợp lệ chỉ đổi phân công; phúc khảo chỉ điều chỉnh kết quả theo quyết định. Cách tách này tránh đếm sai lượt thi và ghi điểm vào lần đăng ký cũ.

Ngoại lệ cần đặc tả rõ là quyền dự thi thay đổi trong lúc chờ: nếu đến lượt đôn nhưng người học vừa rút đăng ký hoặc đã được công nhận toàn bộ học phần có hiệu lực, QT-07 không xác nhận chỗ. Lưu lý do kết thúc yêu cầu chờ, xét người tiếp theo theo thứ tự và chỉ cập nhật sức chứa khi có xác nhận thực sự.

## 12. Các nhánh ngoại lệ cần thiết kế riêng

| Tình huống | Cần quyết định | Không nên làm |
|---|---|---|
| Đăng ký học phần bị rút sau khi đã chốt danh sách | Có rút khỏi ca không, ai duyệt, danh sách điểm danh nhận thay đổi thế nào? | Xóa lịch sử phân công và giả vờ người đó chưa từng có tên |
| Được hoãn thi hợp lệ | Giữ nguồn đăng ký và quyết định hoãn; xác định đợt tiếp nhận, hiệu lực điều kiện và cách tính lần thi | Tự tạo điểm 0 hoặc lần thi mới chỉ vì đã đến ngày cũ |
| Vắng thi | Ghi nhận trạng thái tham gia, căn cứ và quy trình giải quyết theo chính sách | Xem mọi trường hợp vắng là cùng một lý do hoặc cùng một hậu quả điểm |
| Học lại | Liên kết lần đăng ký mới với lịch sử cũ, áp dụng đúng chương trình và chính sách | Ghi đè lần đăng ký trước để tái sử dụng mã |
| Thi lại không học lại | Xác nhận quyền thi lại và nguồn đăng ký/kết quả trước theo mô hình của cơ sở | Bắt buộc tạo lớp học phần mới nếu nghiệp vụ không có việc học lại |
| Hủy ca chưa diễn ra | Thu hồi hoặc thay thế phân công, xử lý chỗ và công bố lại | Tự tăng số lần thi cho những người bị ảnh hưởng |
| Ca bị gián đoạn sau khi bắt đầu | Lập biên bản, bảo toàn điểm danh, bài làm và quyết định tổ chức lại | Đổi ngày trên ca cũ rồi làm mất sự kiện đã diễn ra |
| Phúc khảo sau công bố điểm | Gắn yêu cầu với đúng bài thi/lần thi và phiên bản kết quả; xử lý thay đổi điểm bằng lịch sử | Tạo một ca mới hoặc một lần thi mới chỉ để sửa điểm |
| Công nhận tín chỉ được duyệt muộn | Xác định hiệu lực, nghĩa vụ thi và cách xử lý kết quả đã có theo quyết định | Tự xóa bài thi hoặc điểm đã phát sinh |

Một yêu cầu phúc khảo có thể đến khi đợt thi đã kết thúc hoặc đã đóng theo cách quản lý lịch. Bởi vậy, vòng đời lịch thi và vòng đời giải quyết kết quả phải liên kết nhưng không được đồng nhất.

## 13. Quản lý thay đổi sau công bố

Sau công bố, sửa một ca có thể ảnh hưởng nhiều hệ thống và người tham gia. Một yêu cầu đổi lịch tối thiểu cần chỉ ra:

- Phiên bản đang hiệu lực và nội dung muốn đổi.
- Lý do, người đề nghị, người có thẩm quyền duyệt.
- Người học, phòng, cán bộ, thiết bị và các ca khác bị ảnh hưởng.
- Kết quả kiểm tra lại điều kiện, trùng lịch và sức chứa.
- Cách thông báo, thời điểm có hiệu lực và cách xử lý thông báo thất bại.
- Danh sách, phiếu dự thi hoặc dữ liệu đã xuất nào cần thay thế.

Nên phân biệt **lịch sử bản ghi** và **phiên bản công bố**. Một ca có thể được sửa nhiều lần khi còn nháp nhưng chỉ có một phiên bản đã công bố. Ngược lại, một thay đổi nhỏ sau công bố vẫn có thể cần phát hành thông báo mới vì người học đã căn cứ vào lịch cũ.

Nếu dữ liệu chốt danh sách đã được dùng cho điểm danh, mọi bổ sung hoặc loại bỏ phải có vết điều chỉnh. Nếu chọn cơ chế cập nhật danh sách động, phải quy định rõ thời điểm khóa và cách bảo đảm mọi bên cùng nhìn thấy một trạng thái. Không để màn hình người học, danh sách tại phòng thi và màn hình nhập điểm dùng ba phiên bản khác nhau mà không cảnh báo.

## 14. Bộ dữ liệu tối thiểu để bàn giao đặc tả

Đặc tả không cần bắt đầu bằng bảng cơ sở dữ liệu, nhưng phải có khả năng trả lời các nhóm thông tin sau:

| Đối tượng | Thông tin cần truy vết |
|---|---|
| Đợt thi | Cơ sở, kỳ tổ chức, loại đợt, phạm vi, mốc chốt, căn cứ chính sách, trạng thái, phiên bản |
| Môn thi | Học phần, thành phần đánh giá, nhóm chương trình/khóa, nguồn lớp, hình thức, thời lượng, căn cứ gộp/tách |
| Ca thi | Môn thi, bắt đầu/kết thúc, giờ có mặt, địa điểm, nguồn lực, sức chứa, phiên bản công bố |
| Quyền dự thi | Người học, lần đăng ký nguồn, căn cứ đủ điều kiện hoặc ngoại lệ, trạng thái xét, thời điểm xét |
| Phân công | Quyền dự thi, ca/phòng/nhóm, trạng thái xác nhận/chờ/hủy/chuyển, lịch sử thao tác |
| Lần thi | Nguồn quyền dự thi, thành phần đánh giá, trạng thái tham gia, căn cứ tính lượt, liên kết bài thi và kết quả |
| Thay đổi | Ai đổi, lúc nào, trước/sau ra sao, lý do, phê duyệt, ảnh hưởng và tình trạng thông báo |

Cần chốt thời điểm tạo hồ sơ lần thi: khi phân công, khi chốt danh sách hay khi xác nhận tham gia. Cơ sở có thể lựa chọn khác nhau. Nếu tạo sớm để chuẩn bị dữ liệu, phải tách trạng thái dự kiến, vắng, hoãn, đã thi và cách tính lượt; tồn tại một bản ghi không tự chứng minh người học đã dùng một lượt thi.

Không cần đưa điểm, thông tin học phí hay chi tiết hồ sơ hỗ trợ vào lịch công bố rộng rãi. Lịch cá nhân, danh sách coi thi và dữ liệu chấm thi có đối tượng xem khác nhau. Quyền truy cập phải phù hợp mục đích sử dụng.

## 15. Tiêu chí nghiệm thu nghiệp vụ tiêu biểu

Các tiêu chí dưới đây dùng để kiểm tra tính nhất quán của đặc tả, cần thay các mã và quy tắc giả định bằng căn cứ của cơ sở thực tế.

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| KT-01 | Hai lớp cùng học phần, được duyệt thi chung | Tạo một môn thi chứa đủ nguồn lớp; kết quả vẫn trả đúng từng lần đăng ký |
| KT-02 | Hai thành phần lý thuyết và thực hành của cùng học phần | Phân biệt nghĩa vụ và kết quả từng thành phần; không coi một ca hoàn thành cả hai khi chưa có căn cứ |
| KT-03 | Một người có lần đăng ký cũ không đạt và lần học lại mới | Lịch thi mới liên kết đúng nguồn; không ghi đè kết quả nguồn cũ |
| KT-04 | Đợt thi hiện tại nhận hồ sơ hoãn từ kỳ trước | Giữ đồng thời kỳ tổ chức và kỳ đăng ký gốc, có quyết định cho phép |
| KT-05 | Ca A 08:00–09:30, ca B 08:30–10:00 cùng người học | Phát hiện chồng thời gian dù giờ bắt đầu khác nhau |
| KT-06 | Hai yêu cầu hợp lệ tranh một chỗ cuối | Chỉ một xác nhận; yêu cầu còn lại có kết quả rõ ràng; gửi lại không tạo hai chỗ |
| KT-07 | Người đang chờ xem lịch cá nhân | Hiển thị chưa xác nhận, không trình bày như đã có quyền vào ca |
| KT-08 | Đổi ca hợp lệ trước thi | Giữ dấu vết chuyển, không nhân đôi phân công hiệu lực hoặc tự tăng lượt thi |
| KT-09 | Sửa thời gian ca đã công bố | Kiểm tra lại xung đột, có phiên bản thay thế và thông báo đúng nhóm bị ảnh hưởng |
| KT-10 | Phúc khảo làm đổi điểm | Cập nhật theo quy trình kết quả và lưu lịch sử, không sinh ca thi hay lần thi mới |
| KT-11 | Quyết định công nhận tín chỉ chỉ áp dụng một phần | Không tự loại toàn bộ nghĩa vụ thi khi chưa đánh giá phạm vi công nhận |
| KT-12 | Dữ liệu điều kiện chưa đủ tại thời điểm chốt | Không tự chuyển thành đủ điều kiện; đưa vào luồng xử lý thiếu dữ kiện |

## 16. Câu hỏi cần chốt với cơ sở đào tạo

Trước khi kết luận mô hình đủ dùng, cần có câu trả lời rõ ràng cho những câu hỏi sau:

1. “Môn thi” tại cơ sở là đầu mục học phần, thành phần đánh giá hay tên của một phiên thi? Có cần chuẩn hóa cách dùng giữa các đơn vị không?
2. Một đợt thi chỉ thuộc một kỳ tổ chức hay có mô hình khác? Những nguồn từ kỳ cũ được tiếp nhận bằng căn cứ nào?
3. Khi nào nhiều lớp, nhiều khóa hoặc nhiều chương trình được thi chung? Ai chịu trách nhiệm xác nhận tương thích học thuật?
4. Ai được phân ca, tự chọn ca, chuyển ca và vào danh sách chờ? Việc này là cơ chế thực tế hay chỉ là mong muốn của một nhóm người dùng?
5. Điều kiện dự thi được chốt lúc nào, có được xét lại không, và ngoại lệ được duyệt ở đâu?
6. Lần thi được tạo và tính như thế nào đối với vắng, hoãn, thi bổ sung, thi lại và ca bị hủy?
7. Ràng buộc nào cấm công bố; ràng buộc nào là cảnh báo; ai được duyệt bỏ qua cảnh báo?
8. Khi đổi lịch, cơ chế nào bảo đảm người học và đơn vị tổ chức nhận cùng phiên bản có hiệu lực?
9. Phúc khảo và công nhận tín chỉ muộn còn được xử lý ra sao sau khi đợt đã đóng?
10. Với mỗi quy tắc trên, tài liệu và phiên bản chính sách áp dụng cho từng cơ sở, chương trình, khóa nằm ở đâu?

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng `học phần + ngày thi` làm định danh duy nhất | Không phân biệt thành phần đánh giá, nguồn lớp và các ca; có thể gắn kết quả sai đối tượng | Sai: `CSDL201/10-01` đại diện mọi bài thi. Đúng: định danh môn thi trong đợt, thành phần, các ca và nguồn quyền dự thi riêng |
| Gộp hai khóa vì trùng mã học phần | Lấy danh mục hiện tại thay chương trình theo khóa; khác chuẩn đầu ra hoặc cách đánh giá có thể bị bỏ qua | Đối chiếu `CT-K27/v1` với `CT-K26/v2`, lưu quyết định thi chung hoặc tách môn thi nếu chưa được phê duyệt |
| Chỉ so giờ bắt đầu để bắt trùng lịch | Hai bài bắt đầu khác nhau vẫn có thể chồng; người học hoặc phòng bị xếp đồng thời | Dùng kiểm tra chồng khoảng bắt đầu/kết thúc và phần đệm được chính sách quy định; ví dụ 08:00–09:30 chồng 08:30–10:00 |
| Kiểm tra chỗ khi mở màn hình rồi xác nhận mọi yêu cầu | Sức chứa thay đổi trước khi ghi quyết định; tranh chỗ cuối làm vượt giới hạn, gửi lại có thể chiếm thêm chỗ | Quy định một chỗ chỉ có một xác nhận tại thời điểm quyết định; nhận diện thao tác gửi lại, yêu cầu sau có kết quả chờ/hết chỗ rõ ràng |
| Xem chờ là đủ điều kiện vào phòng hoặc đôn mà không xét lại | Trộn trạng thái quyền dự thi với trạng thái chỗ; người đã rút đăng ký vẫn được nhận chỗ | Hiển thị “chưa xác nhận”, không phát phiếu dự thi hiệu lực; khi đôn kiểm tra lại đăng ký, nghĩa vụ, lịch và chỗ |
| Tạo lần thi mới khi đổi ca, hoặc ghi điểm học lại vào đăng ký cũ | Đồng nhất lịch với sự kiện đánh giá và bỏ khóa nguồn; số lượt và lịch sử điểm bị sai | Chuyển phân công có vết trước/sau; học lại giữ lần đăng ký mới, kết quả trỏ đúng lần thi, phúc khảo tạo phiên bản kết quả thay vì lần thi mới |

## Bài thực hành

Bốn bài dưới đây độc lập với nhau và với `CS-A`. Mọi cơ sở, mã và chính sách đều là dữ kiện giả định; không cộng dồn sĩ số hoặc áp dụng chính sách của bài này cho bài khác.

### Bài 1. Xác định đầu mục và số người có nghĩa vụ thi

**Đầu vào:** `CS-B`, kỳ `2027-HK1`, khóa `K28`, chương trình `CT-CSB-K28/v1`, chính sách `THI-CSB/v1`. Một lớp học phần có 16 lần đăng ký; 2 đã rút, 1 không đủ điều kiện và 1 chỉ được công nhận phần thực hành, bốn người khác nhau. Người được công nhận một phần và 12 người còn lại đều có đăng ký đã xác nhận, đủ điều kiện thi các phần chưa được miễn. Chương trình có hai thành phần thi bắt buộc: lý thuyết và thực hành. Quyết định công nhận một phần chỉ miễn nghĩa vụ thực hành cho người đó. Lý thuyết có hai ca thay thế; thực hành có một ca đủ chỗ; không có xung đột.

**Đầu ra:** Tính số người còn nghĩa vụ lý thuyết và thực hành; lập danh mục số môn thi, số ca và số ca mỗi người phải dự. Chỉ ra vì sao không thể suy số lượt thi từ số ca toàn kế hoạch.

### Bài 2. Kiểm tra khoảng đệm giữa hai ca

**Đầu vào:** `CS-C`, khóa `K27`, chương trình `CT-CSC-K27/v2`, chính sách `THI-CSC/v2` yêu cầu ít nhất 15 phút nghỉ giữa hai bài của một người. Một người đủ điều kiện được đề xuất vào ca X ngày 15/01/2027 lúc 10:00–11:00; người đó đã có ca Y cố định 11:10–12:00 cùng địa điểm. Cửa sổ cho X là 09:00–13:00, thời lượng 60 phút; phòng và cán bộ rảnh trong cửa sổ, không có lịch khác.

**Đầu ra:** Kết luận trùng khoảng thực tế và vi phạm khoảng đệm riêng biệt; đề xuất một lịch X hợp lệ, ghi rõ phép tính khoảng nghỉ. Không được bỏ ràng buộc 15 phút chỉ vì hai ca không chồng nhau.

### Bài 3. Tranh chỗ cuối, gửi lại và đôn chờ

**Đầu vào:** `CS-D`, khóa `K26`, chương trình `CT-CSD-K26/v1`, chính sách `THI-CSD/v3`. Ca D có 20 chỗ, 19 xác nhận. X và Y có hai quyền dự thi hợp lệ, chưa có ca khác; thứ tự yêu cầu được ghi nhận là `R-X` trước `R-Y`. Chính sách cấp chỗ theo thứ tự này, nhận diện yêu cầu gửi lại bằng mã thao tác và cho đôn chờ ngay khi có chỗ sau khi xét lại điều kiện. X gửi lại đúng `R-X` do mất phản hồi. Sau đó X rút chỗ trước hạn; Y vẫn đủ điều kiện, chưa có phân công và không trùng lịch ở thời điểm đôn.

**Đầu ra:** Lập bảng trạng thái của X, Y và số chỗ xác nhận sau từng sự kiện: nhận hai yêu cầu, gửi lại `R-X`, X rút, Y được xét đôn. Nêu dữ liệu cần giữ để giải thích vì sao gửi lại không phải một yêu cầu mới.

### Bài 4. Truy vết học lại, công nhận một phần và phúc khảo

**Đầu vào:** `CS-E` có kỳ `2027-HK1`, khóa K25 dùng `CT-CSE-K25/v1`, K26 dùng `CT-CSE-K26/v2`. Chính sách `THI-CSE/v4` và quyết định của cơ sở cho phép thi chung đầu mục lý thuyết `MT-E-LT` của hai khóa. Người học E thuộc K25 có đăng ký cũ `DK-E1` ở kỳ `2026-HK2` đã không đạt và đăng ký học lại mới `DK-E2` trong kỳ hiện tại, được xác nhận đủ điều kiện. Quyết định `CN-E` công nhận phần thực hành trước chốt, không miễn lý thuyết. E đã dự ca `CA-E` và có lần thi `LT-E2` của `DK-E2`, điểm lý thuyết phiên bản 1 là 6. Sau khi đợt kết thúc, quyết định phúc khảo hợp lệ sửa điểm thành 7. Chính sách cho lưu phiên bản kết quả và không coi phúc khảo là lần thi mới.

Trong kiểm chứng nguồn đăng ký, `CT-CSE-K25/v1` yêu cầu đạt học phần tiên quyết `HP-NEN1`, còn `CT-CSE-K26/v2` yêu cầu `HP-NEN2`. E đã đạt `HP-NEN1`, chưa đạt `HP-NEN2`; không có quyết định chuyển E sang chương trình K26.

**Đầu ra:** Vẽ chuỗi truy vết từ chương trình của E qua đăng ký đến kết quả; kiểm chứng điều kiện tiên quyết và lập bảng quyết định cho công nhận một phần, thi chung, học lại và sửa điểm. Xác định bản ghi nào được giữ, bản ghi nào thêm phiên bản, đối tượng nào không được tạo mới. Không tính điểm học phần tổng vì đề chưa có trọng số và kết quả các thành phần khác.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Lý thuyết: `16 − 2 − 1 = 13` người. Thực hành: `13 − 1 = 12` người vì quyết định chỉ miễn phần thực hành. Có 2 môn thi theo hai thành phần và 3 ca toàn kế hoạch. Mỗi người không được miễn dự một ca lý thuyết và một ca thực hành; người được công nhận phần thực hành chỉ dự một ca lý thuyết. Hai ca lý thuyết là lựa chọn thay thế, không phải hai lượt thi bắt buộc. Hồ sơ/lượt thi cá nhân vẫn theo chính sách, không lấy con số 3 ca để gán ba lần thi cho mỗi người.

**Bài 2.** X và Y không chồng khoảng thực tế vì X kết thúc 11:00 trước Y bắt đầu 11:10. Khoảng nghỉ `11:10 − 11:00 = 10 phút`, thiếu 5 phút so với `THI-CSC/v2`, nên đề xuất chưa hợp lệ. Có thể chuyển X thành 09:55–10:55; vẫn đủ 60 phút, nằm trong cửa sổ, tạo đúng 15 phút trước Y. Cần lưu riêng lý do “thiếu khoảng đệm” để không diễn giải sai rằng hai khoảng làm bài đã chồng nhau.

**Bài 3.**

| Sau sự kiện | X | Y | Số xác nhận |
|---|---|---|---|
| X rồi Y được xử lý | Đã xác nhận chỗ thứ 20 | Chờ | 20 |
| Gửi lại `R-X` | Cùng xác nhận đã cấp | Chờ | 20 |
| X rút trước hạn, trước bước đôn | Đã rút chỗ | Chờ | 19 |
| Xét lại và đôn Y thành công | Đã rút chỗ | Đã xác nhận | 20 |

Lưu mã thao tác `R-X`, chủ yêu cầu, quyền dự thi, ca, thứ tự ghi nhận, quyết định và mã xác nhận đã cấp. Nhờ đó gửi lại trả kết quả cũ thay vì tạo quyền chiếm chỗ mới. Giữ cả lịch sử rút của X và căn cứ xét lại Y; Y không được tính vào sức chứa khi vẫn đang chờ.

**Bài 4.** Chuỗi của E: `K25 → CT-CSE-K25/v1 → DK-E2 / kỳ 2027-HK1 → quyền dự thi MT-E-LT → phân công CA-E → LT-E2 → kết quả v1: 6 → kết quả v2: 7 theo quyết định phúc khảo`. Đợt tổ chức và môn thi giữ quyết định thi chung, nhưng không đổi chương trình của E thành chương trình K26.

| Sự kiện | Quyết định và dữ liệu phải bảo toàn |
|---|---|
| Kiểm chứng tiên quyết | E đáp ứng `HP-NEN1` của chương trình K25 đang áp dụng; không lấy `HP-NEN2` của K26 để kết luận đăng ký của E sai điều kiện |
| Công nhận `CN-E` phần thực hành | Giữ quyết định và phạm vi; E vẫn có nghĩa vụ lý thuyết vì không được miễn thành phần này |
| Thi chung K25 và K26 | Cho phép theo phê duyệt đã nêu, giữ nguồn chương trình riêng của mỗi người thay vì gộp hồ sơ |
| Học lại | Giữ `DK-E1` và kết quả không đạt trong lịch sử; `LT-E2` thuộc `DK-E2`, không sửa ngược nguồn thành `DK-E1` |
| Phúc khảo | Giữ điểm 6 và thêm phiên bản điểm 7 cùng quyết định; không sinh `DK-E3`, ca thi mới hoặc lần thi mới chỉ để sửa điểm |

Không có đủ dữ kiện để tính điểm học phần, kết luận tích lũy tín chỉ hay tự thay thế kết quả cũ; các quyết định đó còn phụ thuộc quy tắc tổng hợp kết quả áp dụng cho E.

</details>

## Câu hỏi tự kiểm tra

Các câu hỏi nhanh dưới đây dùng tình huống `CS-A` ở Sản phẩm mẫu, không dùng dữ kiện của bốn bài thực hành độc lập.

1. Xác định một kỳ học, một đợt thi, một môn thi, hai ca và nguồn lần đăng ký trong tình huống. Việc có hai khóa có buộc phải có hai môn thi không?
2. Vì sao người học lại trong `LHP-B` không được gắn kết quả vào lần đăng ký cũ chỉ bằng mã người học và mã học phần?
3. `SV-09` có thể chọn `CA-01` không? Nếu hệ thống chỉ kiểm tra giờ bắt đầu bằng nhau thì kết luận có sai không?
4. Giả sử đã có 14 chỗ xác nhận ở `CA-02`, hai người đủ điều kiện khác cùng yêu cầu chỗ cuối. Hệ thống được phép trả xác nhận cho cả hai không? Người còn lại sẽ ở trạng thái nào?
5. Nếu một người chuyển từ `CA-01` sang `CA-02` trước thi và được duyệt, có tạo thêm lần thi không?
6. Nếu cơ sở chưa có quyết định cho phép hai khóa thi chung, có được dùng ngay cấu hình hiện tại để công bố không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Kỳ `2027-HK1`, đợt `DOT-CK-01`, môn `MT-CSDL-LT`, hai ca `CA-01` và `CA-02`, nguồn là các lần đăng ký của `LHP-A` và `LHP-B` sau sàng lọc. Hai khóa không tự buộc tách môn thi; quyết định dùng chung đánh giá trong dữ kiện là căn cứ gộp. Danh sách vẫn giữ chương trình theo khóa và lần đăng ký nguồn của từng người.
2. Học lại có lần đăng ký mới, có thể mang chính sách và quá trình học khác. Gắn bằng cặp người học/học phần sẽ làm lẫn hai lịch sử và có thể thay đổi kết quả không đúng.
3. `CA-01` chồng với khoảng 08:30–10:00 nên không hợp lệ với `SV-09` theo ràng buộc tránh trùng của tình huống. Chỉ so giờ bắt đầu sẽ bỏ sót lỗi. `CA-02` chưa có xung đột nào được nêu, nhưng vẫn phải qua các kiểm tra khác trước xác nhận.
4. Chỉ một người được xác nhận chỗ thứ 15. Người còn lại vào danh sách chờ theo quy tắc đã nêu hoặc chọn ca khác còn chỗ. Thứ tự phải dựa vào yêu cầu hợp lệ được ghi nhận, không suy từ đồng hồ trên thiết bị người học.
5. Không tự tạo thêm lần thi chỉ vì chuyển phân công. Phải giữ lịch sử ca cũ, ca mới và phiên bản được duyệt, tránh hai phân công cùng hiệu lực.
6. Không. Phải có căn cứ tương thích và phê duyệt phạm vi gộp trước công bố; trùng mã học phần không đủ thay cho quyết định đó.

</details>

## Checklist nghiệm thu

- [ ] Định danh kỳ tổ chức và kỳ đăng ký gốc riêng; hồ sơ từ kỳ cũ có quyết định tiếp nhận.
- [ ] Mỗi môn thi xác định học phần, thành phần đánh giá, lớp nguồn và căn cứ gộp/tách theo chương trình từng khóa.
- [ ] Mỗi quy tắc dự thi truy được cơ sở, mã chính sách, phiên bản, phạm vi và thời điểm hiệu lực.
- [ ] Mỗi phân công truy được người học và lần đăng ký nguồn; học lại không ghi đè kết quả của đăng ký cũ.
- [ ] Phân biệt ca thay thế với phần thi bắt buộc; không tự tăng lần thi khi đổi ca, đổi phòng hoặc sửa lịch.
- [ ] Kiểm thử chồng khoảng thời gian và phần đệm theo chính sách cho người học, phòng, cán bộ và tài nguyên bắt buộc.
- [ ] Kiểm thử hai yêu cầu tranh chỗ cuối và yêu cầu gửi lại; số xác nhận không vượt sức chứa được duyệt.
- [ ] Danh sách chờ hiển thị chưa có chỗ; đôn chờ xét lại điều kiện, lịch và phân công tại thời điểm quyết định.
- [ ] Chuyển ca thất bại giữ chỗ nguồn; chuyển thành công không để hai phân công thay thế cùng hiệu lực, có lịch sử thay đổi.
- [ ] Công bố và thay thế lịch có phiên bản, phê duyệt, bằng chứng thông báo; danh sách điểm danh dùng đúng bản hiệu lực.
- [ ] Hoãn, vắng, phúc khảo và công nhận tín chỉ một phần/toàn bộ có nhánh quyết định riêng; không tự xóa bài thi hoặc kết quả đã phát sinh.
- [ ] Lịch công khai không lộ điểm, học phí hoặc căn cứ hỗ trợ nhạy cảm; quyền xem danh sách nội bộ phù hợp nhiệm vụ.

## 17. Tóm tắt

**Đợt thi** xác định phạm vi tổ chức; **môn thi** xác định đầu mục đánh giá và nguồn đối tượng; **ca thi** xác định phiên thực hiện theo thời gian và nguồn lực. Người học đi vào kế hoạch thông qua quyền dự thi gắn với **lần đăng ký học phần**, không chỉ bằng mã học phần. Phân công vào ca không đồng nghĩa đã thi, và thay đổi lịch không tự tạo một **lần thi** mới.

Một kế hoạch thi đáng tin cậy cần đồng thời đúng về nguồn chương trình theo khóa, phiên bản chính sách, điều kiện dự thi, lịch cá nhân, sức chứa và lịch sử thay đổi. Kiểm tra tổng số chỗ hoặc chỉ nhìn tên học phần là chưa đủ để bảo đảm điều đó.

## Tài liệu tham khảo

Các đường dẫn dưới đây là cổng chính thức để tìm đúng tên tài liệu; khi áp dụng tại cơ sở cần đối chiếu bản hiện hành, văn bản sửa đổi và quy chế nội bộ, không dùng tình huống giả định thay cho văn bản được phê duyệt.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học** — [Cổng Bộ GDĐT](https://moet.gov.vn/).
   Tra cứu phần đánh giá, tính điểm học phần và trách nhiệm ban hành quy định cụ thể của cơ sở để xác định căn cứ cho nghĩa vụ thi, học lại và xử lý kết quả.
2. **UniTime, tài liệu Examination Timetabling** — [Trang chính thức UniTime](https://www.unitime.org/).
   Tra cứu mô hình kỳ thi, phiên/thời điểm thi, phòng, xung đột người học và ràng buộc xếp lịch; đây là tài liệu hệ thống lập lịch, không thay thế chính sách học vụ của cơ sở.
3. **European Commission, ECTS Users’ Guide 2015** — [European Education Area](https://education.ec.europa.eu/).
   Tra cứu phần đánh giá, cấp tín chỉ và công nhận kết quả học tập để phân biệt quyết định công nhận tín chỉ với việc xếp người học vào một ca thi.
4. **1EdTech, OneRoster 1.2 Specification, các đối tượng AcademicSession, Course, Class và Enrollment** — [1EdTech](https://www.1edtech.org/).
   Đối chiếu nguồn kỳ học, học phần/lớp và đăng ký khi trao đổi dữ liệu cho kế hoạch thi; cần đặc tả riêng quyền dự thi và lần thi, không mặc định chuẩn này bao phủ chúng.

