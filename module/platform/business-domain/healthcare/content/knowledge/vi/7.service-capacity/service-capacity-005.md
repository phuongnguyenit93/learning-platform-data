# Hạn mức đặt qua quầy, điện thoại, website và đối tác

> **Trọng tâm bài học:** Thiết kế hạn mức đặt lịch đa kênh dựa trên cùng một sổ phân bổ suất, đồng thời kiểm soát tài nguyên, kênh và đối tác. **Nguyên tắc cốt lõi:** Chỉ xác nhận khi mọi lớp giới hạn đều thỏa tại lúc ghi nhận; hạn mức còn lại không tạo thêm năng lực và một lần phục vụ không được đếm hai lần khi chuyển từ lịch hẹn sang lượt khám.

## Mục tiêu học tập

- Phân biệt năng lực khung giờ, dự phòng, hạn mức kênh và hạn mức con của đối tác bằng đơn vị đếm và trạng thái được tính.
- Tính số suất khả dụng theo khung, kênh và đối tác từ bộ dữ liệu giả lập, không cộng trùng hạn mức con.
- Đặc tả đặt, giữ tạm, xác nhận, đổi và hủy lịch với thời điểm biên, gửi lại yêu cầu và tranh suất cuối.
- Thiết kế dấu vết và quyền truy cập để xử lý gộp hồ sơ trùng, hủy dịch vụ đã thu tiền và điều chỉnh kết quả mà không làm sai sổ suất.
- Kiểm chứng tiêu chí chấp nhận và đối soát riêng năng lực, nguồn quota và phần viện phí từng bên chịu.

Một cơ sở y tế có thể còn lịch trên website nhưng quầy không đặt được, hoặc đối tác báo còn suất trong khi phòng và nhân sự đã kín. Đây không nhất thiết là lỗi hiển thị: năng lực thực hiện dịch vụ và quyền phân phối suất cho từng kênh là hai lớp khác nhau. Lỗi nghiệp vụ xuất hiện khi các lớp này không được định nghĩa thống nhất, cập nhật chậm hoặc bị vượt qua bằng thao tác thủ công.

Bài học tập trung vào phân tích hạn mức đặt lịch của cơ sở y tế: xác định suất nào được bán qua kênh nào, kiểm soát sử dụng đồng thời, thu hồi suất và giải quyết ngoại lệ có kiểm soát. Kiến thức BA nền tảng không được nhắc lại. Toàn bộ tên, mã, số tiền, thời lượng và quy tắc định lượng dưới đây là dữ liệu giả lập để kiểm chứng nghiệp vụ, không phải định mức y tế, quy định bảo hiểm hoặc hướng dẫn chẩn đoán, điều trị.

## 1. Xác định đúng đối tượng đang bị giới hạn

Không thể xây quy tắc “mỗi người một lịch” nếu hệ thống chưa thống nhất lịch là đối tượng nào.

| Đối tượng | Ý nghĩa trong quy trình | Quan hệ với hạn mức |
|---|---|---|
| Hồ sơ người bệnh | Bản ghi nhận diện, thông tin liên hệ và các liên kết được phép tới quá trình sử dụng dịch vụ | Là căn cứ kiểm tra đặt trùng sau khi xác định đúng người; không tự tiêu thụ suất |
| Lịch hẹn | Cam kết dự kiến về người, dịch vụ, địa điểm và khung giờ | Có thể giữ hoặc chiếm suất khi đạt trạng thái quy định |
| Lượt khám | Đợt tiếp nhận, phục vụ thực tế tại cơ sở | Được nối với lịch hẹn nếu có; người đến trực tiếp cũng có thể phát sinh lượt khám theo quy trình được duyệt |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ trong phạm vi thẩm quyền của người tạo chỉ định | Có thể cần một lịch tài nguyên riêng; không đồng nghĩa đã có suất thực hiện |
| Kết quả dịch vụ | Nội dung đầu ra gắn với lần thực hiện, người ký và phiên bản | Không phải lịch hẹn; sửa kết quả không tạo thêm hoặc trả lại suất đặt lịch |
| Khoản thu và quyền lợi chi trả | Nghĩa vụ thanh toán, tiền đã thu và phần dự kiến hoặc đã xác nhận do bên khác chịu | Đi cùng giao dịch dịch vụ nhưng không thay thế trạng thái giữ chỗ |

Một người có thể có một lịch hẹn, một lượt khám và nhiều chỉ định. Không được dùng số chỉ định để suy ra số người đang chờ, hoặc dùng số hồ sơ để tính số suất đã đặt. Một dịch vụ bị hủy cũng không có nghĩa toàn bộ lượt khám phải bị hủy.

Đối tượng thực sự chiếm năng lực nên được biểu diễn bằng **phân bổ suất**. Phân bổ này gắn với lịch hẹn, tài nguyên và khung giờ; khi tiếp nhận, nó có thể chuyển sang phục vụ lượt khám mà không bị đếm lần thứ hai. Đặt lịch, tiếp nhận và điều phối cần cùng hiểu một phân bổ đang ở trạng thái giữ tạm, đã cam kết, đang sử dụng hay đã giải phóng.

## 2. Tách năng lực phục vụ và hạn mức phân phối

### 2.1. Những lớp giới hạn thường cần đặc tả

| Lớp giới hạn | Câu hỏi nghiệp vụ phải trả lời | Ví dụ giả lập |
|---|---|---|
| Năng lực tài nguyên | Cơ sở thực sự thực hiện được bao nhiêu đơn vị dịch vụ trong một khoảng? | Khung 08:40 có tối đa 4 suất đã được cơ sở phê duyệt |
| Suất dự phòng vận hành | Bao nhiêu suất chưa được phân phối cho các kênh đặt trước? Ai được mở? | Giữ riêng 4 suất của cả phiên, không tự mở khi website hết suất |
| Tổng suất đặt trước | Bao nhiêu suất công bố cho tất cả kênh cộng lại? | 20 suất trong một phiên |
| Hạn mức theo kênh | Mỗi kênh được chiếm tối đa bao nhiêu suất của tổng trên? | Quầy 6, điện thoại 4, website 6, đối tác 4 |
| Hạn mức con theo đối tác | Trong hạn mức đối tác, từng tổ chức được dùng bao nhiêu? | Đối tác A tối đa 3, đối tác B tối đa 1 |
| Điều kiện người bệnh | Có được đặt đồng thời các lịch trùng người, trùng thời gian hoặc trùng mục đích không? | Chặn hai lịch đang hiệu lực cho cùng người, cùng dịch vụ và cùng khung giờ |
| Giới hạn tốc độ/yêu cầu | Một tác nhân được gửi bao nhiêu yêu cầu hoặc giữ bao nhiêu chỗ cùng lúc? | Một phiên web chỉ được giữ một suất cho một yêu cầu đặt lịch |
| Hạn mức doanh số/giao dịch | Giới hạn được tính theo số phát sinh hay theo số đang chiếm suất? | Báo cáo 30 lần đặt thành công không có nghĩa 30 suất đang được sử dụng |

Giới hạn tốc độ truy cập giúp hạn chế chiếm giữ hàng loạt nhưng không thay thế kiểm soát năng lực. Tương tự, hạn mức thương mại dành cho đối tác không tạo ra thêm phòng, nhân sự hoặc thiết bị.

### 2.2. Xác định đơn vị trước khi xác định con số

Với mỗi hạn mức, cần chốt:

- Phạm vi: cơ sở, chuyên khoa/đơn vị phục vụ, dịch vụ, phiên, khung giờ và bộ tài nguyên liên quan.
- Đơn vị đếm: lịch hẹn, người, lượt phục vụ hay đơn vị tài nguyên. Một yêu cầu đặt cho nhóm phải tách rõ số người và số suất.
- Thời gian áp dụng: ngày phục vụ hay ngày tạo lịch; múi giờ của cơ sở; thời điểm bắt đầu và kết thúc hiệu lực của chính sách.
- Trạng thái được tính: giữ tạm còn hiệu lực, lịch đã xác nhận, phân bổ đang sử dụng; trạng thái nào không còn chiếm suất.
- Kiểu hạn mức: cố định riêng cho kênh, dùng chung, được mượn có điều kiện hay chỉ là mục tiêu phân phối mềm.
- Chủ sở hữu và quyền thay đổi: ai duyệt số lượng, ai được điều chuyển và ai chỉ được xem.

Một mô tả như “đối tác được 4 lịch mỗi ngày” vẫn chưa đủ. Cần biết đó là 4 lịch có ngày phục vụ hôm đó, 4 giao dịch mới tạo trong ngày, hay 4 phân bổ đang hiệu lực. Ba cách đếm cho kết quả khác nhau khi có hủy và đặt lại.

## 3. Mô hình kiểm soát nhiều lớp

### 3.1. Ràng buộc năng lực dùng chung

Gọi:

- `C(t)` là năng lực được phê duyệt của khung giờ `t`.
- `R(t)` là số suất của khung đó đang được giữ riêng cho dự phòng, chưa phân phối ra các kênh.
- `A(t)` là số phân bổ đang hiệu lực của tất cả kênh tại khung đó, gồm giữ tạm còn hạn và suất đã cam kết/đang sử dụng, mỗi phân bổ chỉ tính một lần.

Điều kiện cho một suất đặt trước mới là:

```text
A(t) + 1 <= C(t) - R(t)
```

Nếu một dịch vụ cần nhiều tài nguyên, việc đặt phải đồng thời thỏa giới hạn của từng tài nguyên và khoảng thời gian sử dụng. Không chỉ kiểm tra tổng suất của cơ sở. Hai dịch vụ khác nhau cùng cần một tài nguyên độc quyền vẫn có thể xung đột.

Với dịch vụ kéo dài qua nhiều khung, phải chiếm đủ các khung liên quan theo mô hình thời lượng đã được đơn vị vận hành phê duyệt. Không áp dụng phép tính “một lịch bằng một suất” cho mọi loại dịch vụ.

### 3.2. Ràng buộc kênh và đối tác

Gọi `U(k,s)` là lượng đang chiếm hạn mức của kênh `k` trong phiên `s`, và `Q(k,s)` là hạn mức được cấp. Trong mô hình hạn mức cứng riêng kênh:

```text
U(k,s) + 1 <= Q(k,s)
```

Đối tác còn phải thỏa cả hạn mức của chính đối tác và hạn mức tổng kênh đối tác. Một yêu cầu chỉ được chấp nhận khi thỏa **đồng thời** năng lực khung giờ, hạn mức kênh, hạn mức đối tác nếu có, điều kiện trùng lịch và các điều kiện tiếp nhận khác.

Một khung giờ còn chỗ không có nghĩa mọi kênh được quyền đặt. Ngược lại, một kênh còn hạn mức của phiên cũng không được đặt vào khung đã kín.

### 3.3. Hạn mức riêng và kho dùng chung là hai thiết kế khác nhau

Có thể lựa chọn một trong các mô hình sau, hoặc phối hợp có ghi rõ thứ tự áp dụng:

- **Chia riêng cứng:** mỗi kênh dùng phần được cấp; hết phần của mình thì chờ hoặc đề nghị điều chuyển.
- **Dùng chung hoàn toàn:** mọi kênh tranh suất từ một kho chung; các con số theo kênh chỉ là mục tiêu theo dõi, không được trình bày như trần cứng.
- **Chia riêng rồi mở chung:** trước mốc quy định, kênh có suất riêng; sau mốc đó, phần chưa dùng được điều chuyển vào kho chung bằng giao dịch có lưu vết.

Không vừa ghi “website tối đa 6 suất” vừa cho website tự dùng phần dư của điện thoại mà không có quy tắc mượn, mốc hiệu lực và điều chỉnh sổ hạn mức. Quy tắc mượn không rõ ràng thường dẫn đến hai kênh cùng tin rằng mình có quyền dùng một suất.

## 4. Bộ dữ liệu giả lập dùng xuyên suốt

Cơ sở giả lập A mở dịch vụ `DV-LH01`, tên hiển thị “Khám theo lịch”. Thời lượng 20 phút chỉ là giả định vận hành của bài tập. Năng lực đã được bộ phận có thẩm quyền phê duyệt, không phải con số do người phân tích tự suy từ số nhân viên.

- Ngày phục vụ: `18/05/2030`, theo giờ địa phương của cơ sở.
- Phiên: `PH-SANG-01`, từ 08:00 đến 10:00, gồm 6 khung không chồng lấn.
- Mỗi khung có năng lực 4 suất, toàn phiên 24 suất.
- Dự phòng chưa phân phối: 4 suất, không được kênh tự ý sử dụng.
- Tổng suất đặt trước qua các kênh: 20 suất.
- Giữ tạm có thời hạn 5 phút, dựa trên đồng hồ hệ thống quản lý suất. Đây là quy tắc giả lập, không phải khuyến nghị chung.

| Khung phục vụ | Năng lực phê duyệt | Dự phòng chưa phân phối | Trần suất đặt trước |
|---|---:|---:|---:|
| 08:00–08:20 | 4 | 1 | 3 |
| 08:20–08:40 | 4 | 1 | 3 |
| 08:40–09:00 | 4 | 0 | 4 |
| 09:00–09:20 | 4 | 1 | 3 |
| 09:20–09:40 | 4 | 1 | 3 |
| 09:40–10:00 | 4 | 0 | 4 |
| **Tổng** | **24** | **4** | **20** |

| Kênh | Hạn mức cứng của phiên | Ghi chú |
|---|---:|---|
| Quầy | 6 | Dùng cho lịch đặt qua nhân viên quầy, không mặc nhiên gồm mọi người đến trực tiếp |
| Điện thoại | 4 | Nhân viên tổng đài thực hiện trên cùng hệ thống quản lý suất |
| Website | 6 | Giữ tạm trước xác nhận; giữ tạm còn hạn cũng chiếm quota |
| Đối tác | 4 | A tối đa 3, B tối đa 1; hai hạn mức con nằm trong trần 4 |
| **Tổng** | **20** | Không cộng thêm hạn mức con đối tác lần nữa |

Giả sử trước phiên có ảnh chụp trạng thái sau, không có phân bổ đang phục vụ:

| Kênh | Đã xác nhận | Giữ tạm còn hạn | Tổng đang chiếm | Hạn mức còn lại |
|---|---:|---:|---:|---:|
| Quầy | 5 | 0 | 5 | 1 |
| Điện thoại | 3 | 0 | 3 | 1 |
| Website | 5 | 1 | 6 | 0 |
| Đối tác | 3 | 0 | 3 | 1 |
| **Tổng** | **16** | **1** | **17** | **3** |

Đối tác A đang chiếm 2 suất, B đang chiếm 1. Như vậy A còn tối đa 1 suất, B không còn suất. Nếu khung 08:40 đã có 4 phân bổ hiệu lực thì mọi kênh đều không được thêm lịch vào khung đó, mặc dù toàn phiên còn 3 suất đặt trước. Phần còn lại phải được tìm ở những khung có chỗ thực sự.

Bảng theo kênh và bảng theo khung là hai chiều của cùng sổ phân bổ. Không duy trì hai nguồn số liệu có thể chênh nhau mà không có cách đối soát.

## 5. Quy tắc riêng của từng kênh

### 5.1. Quầy

Nhân viên quầy cần xác minh đúng hồ sơ, dịch vụ và người có quyền đặt thay. Người đang đứng tại quầy không tự động có quyền vượt hạn mức hoặc dùng suất dự phòng.

Phải tách hai hành vi:

1. Đặt lịch tương lai qua quầy, sử dụng hạn mức kênh quầy.
2. Tiếp nhận người đến không hẹn, đi qua quy trình nhận lượt và phân bổ tài nguyên được cơ sở phê duyệt.

Nếu người đến trực tiếp được sử dụng suất dự phòng thì phải có sự kiện chuyển suất theo thẩm quyền. Không tạo một lịch hẹn giả với thời điểm trước đó để che việc vượt năng lực.

### 5.2. Điện thoại

Tổng đài có thể giữ tạm khi cần xác nhận thông tin, nhưng phải có thời hạn và trạng thái rõ ràng. Không để “đang gọi lại” chiếm chỗ vô thời hạn.

Nhân viên nói rõ với người gọi đó là chỗ đang giữ hay lịch đã xác nhận. Ghi số điện thoại không đồng nghĩa đã tạo hồ sơ hoàn chỉnh, và cũng không đủ để khẳng định hai lịch thuộc cùng một người, vì một gia đình có thể dùng chung số liên hệ.

### 5.3. Website

Website phải phân biệt thông tin khả dụng vừa hiển thị với kết quả giữ chỗ chính thức. Trang còn hiện một suất không phải là bằng chứng người dùng đã được xác nhận.

Một lượt gửi lại do mất mạng không được tạo thêm lịch hoặc trừ suất lần nữa. Cần có mã yêu cầu duy nhất cho cùng một ý định đặt lịch. Khi giữ tạm hết hạn, website phải yêu cầu kiểm tra lại chỗ, không khôi phục suất chỉ vì trang cũ còn mở.

Nếu có bước thu tiền, thông báo thu tiền thành công đến muộn sau khi suất đã hết hạn phải đi vào xử lý ngoại lệ. Không tự tạo lịch vượt trần để “khớp với tiền”. Cần kiểm tra lại chỗ và giải quyết khoản tiền theo quy trình tài chính đã công bố, thông báo đúng trạng thái cho người bệnh.

### 5.4. Đối tác

Mỗi đối tác có mã được xác thực, phạm vi dịch vụ, cơ sở, kỳ hạn và hạn mức được phép dùng. Mã kênh do hệ thống xác định theo tác nhân đã xác thực, không lấy nguyên giá trị do bên gọi tự khai để được hưởng quota khác.

Mỗi yêu cầu đối tác cần mã tham chiếu riêng. Đối tác gửi lại cùng yêu cầu phải nhận lại kết quả cũ hoặc trạng thái hiện tại, không được tạo giao dịch thứ hai. Danh sách giữ chỗ trên hệ thống đối tác không phải nguồn quyết định cuối cùng về năng lực cơ sở.

Nếu hệ thống trung tâm không liên lạc được, chỉ được nhận yêu cầu chờ xử lý, trừ khi đã có cơ chế cấp suất ngoại tuyến riêng được phê duyệt. “Đã ghi nhận yêu cầu” và “đã xác nhận lịch” là hai thông báo khác nhau.

## 6. Luồng đặt, đổi, hủy và thu hồi suất

### 6.1. Một lần đặt mới

```mermaid
flowchart TD
    A["Tiếp nhận và xác thực tác nhân, kênh"] --> B["Chuẩn hóa người bệnh, dịch vụ, cơ sở và thời gian"]
    B --> C{"Mã yêu cầu đã được xử lý?"}
    C -->|Có| D["Trả trạng thái của cùng giao dịch, không cấp thêm suất"]
    C -->|Chưa| E["Kiểm tra trùng lịch, năng lực khung, quota kênh và đối tác"]
    E --> F{"Tất cả điều kiện đều đạt?"}
    F -->|Không| G["Từ chối hoặc chờ xử lý, không trừ suất"]
    F -->|Có| H["Kiểm tra lại và giữ suất có hạn trong cùng giao dịch"]
    H --> I{"Giữ suất thành công?"}
    I -->|Không| G
    I -->|Có| J{"Đủ điều kiện xác nhận trước hạn giữ?"}
    J -->|Có| K["Xác nhận cùng phân bổ, không trừ thêm suất"]
    J -->|Không| L["Giải phóng khi hết hạn hoặc hủy giữ hợp lệ"]
    D --> M["Ghi dấu vết và gửi đúng trạng thái cho người được phép"]
    G --> M
    K --> M
    L --> M
```

Nút kiểm tra lại và giữ suất là một giao dịch thống nhất: kết quả kiểm tra sơ bộ không bảo đảm giao dịch giữ sẽ thành công. Nếu điều kiện xác nhận chưa đủ nhưng giữ vẫn còn hạn, yêu cầu tiếp tục ở trạng thái giữ tạm; nhánh giải phóng chỉ thực hiện khi hết hạn hoặc có lệnh hủy hợp lệ.

Kiểm tra rồi cập nhật phải là một hành động không thể bị yêu cầu khác chen vào và cùng lấy suất cuối. Yêu cầu nào không giành được suất phải nhận thông báo hết chỗ hoặc phương án khác, không được để hai lịch cùng thành công rồi chờ nhân viên xử lý sau.

Trước thời điểm hết hạn, giữ tạm có thể được xác nhận đúng một lần. Tại hoặc sau thời điểm hết hạn, không được xác nhận từ token cũ; phải giải phóng hoặc bỏ qua phần giữ đã hết hạn và đánh giá một yêu cầu mới. Quy tắc biên này cần dùng chung cho website, tổng đài và đối tác.

### 6.2. Đổi lịch

Đổi lịch phải kiểm tra lại đích mới. Không mặc nhiên mang quyền dùng suất cũ sang ngày, dịch vụ hoặc đối tác khác.

Trong mô hình giữ chỗ đích trước, hệ thống tạo phân bổ đích được liên kết với yêu cầu đổi; trong thời gian giữ, cả đích và nguồn đều được tính ở tài nguyên tương ứng. Khi hoàn tất, việc xác nhận đích và giải phóng nguồn phải thống nhất. Nếu không giữ được đích, lịch nguồn vẫn có hiệu lực. Không giải phóng lịch cũ trước rồi mới phát hiện lịch mới đã hết suất.

Nếu hai phân bổ nguồn và đích cùng chịu một quota mà quota không cho giữ kép, phải có quy tắc chuyển đổi nguyên tử hoặc quyền giữ chuyển tiếp được phê duyệt. Không lặng lẽ bỏ qua quota trong khoảng chuyển tiếp.

### 6.3. Hủy, hết hạn giữ và không đến

| Sự kiện | Xử lý phân bổ suất | Xử lý riêng cần nhớ |
|---|---|---|
| Giữ tạm hết hạn | Không còn tính vào khả dụng, việc dọn trạng thái phải thực hiện đúng một lần | Số còn chỗ không được phụ thuộc hoàn toàn vào tác vụ dọn chạy chậm |
| Hủy lịch tương lai hợp lệ | Trả suất vào đúng nguồn đã cấp theo chính sách hiện hành | Giữ lịch sử kênh gốc; không xóa giao dịch |
| Hủy một dịch vụ trong lượt khám | Chỉ trả phân bổ của dịch vụ đó nếu chưa sử dụng và được phép trả | Các dịch vụ khác và lượt khám có thể vẫn tiếp tục |
| Không đến | Chỉ đánh dấu và trả suất theo thời điểm, thẩm quyền đã chốt | Không tự đặt người mới vào một khoảng đã trôi qua |
| Kết thúc phục vụ sớm | Không tự tạo thêm suất lịch cho cùng khung đã công bố | Muốn mở thêm năng lực phải theo chính sách điều phối được duyệt |
| Cơ sở đóng khung giờ | Ngừng bán mới và lập danh sách lịch bị ảnh hưởng | Không xóa các lịch đã cam kết để làm số liệu đẹp |

Khoản hoàn tiền có thể còn chờ sau khi hủy hợp lệ và suất tương lai đã được trả. Trạng thái tài chính và trạng thái năng lực phải nối được với nhau nhưng không được gộp thành một trạng thái duy nhất.

### 6.4. Điều chuyển hạn mức

Giả sử cơ sở chấp thuận chuyển 1 suất chưa dùng của điện thoại sang website trong phiên giả lập. Trước chuyển: điện thoại `Q=4, U=3`, website `Q=6, U=6`. Sau chuyển: điện thoại `Q=3, U=3`, website `Q=7, U=6`. Tổng hạn mức vẫn 20; website có thêm quyền đặt 1 suất nhưng vẫn phải tìm khung còn chỗ.

Giao dịch phải ghi phiên bản chính sách, người duyệt, lý do, hạn mức trước/sau và thời điểm hiệu lực. Không chuyển phần đã có lịch hoặc giữ tạm sang kênh khác như thể đó là phần dư. Trong mô hình hạn mức cứng thông thường, không giảm `Q` thấp hơn `U` đang hiệu lực.

Nếu mất năng lực thực tế khiến số đã cam kết vượt năng lực mới, phải hiển thị trạng thái vượt cam kết, chặn bán thêm và điều phối các lịch bị ảnh hưởng. Không sửa giảm số đang chiếm hoặc xóa lịch để ép bất đẳng thức trở lại đúng.

## 7. Dữ liệu, quyền truy cập và dấu vết

### 7.1. Các thông tin cần nối được

Không nhất thiết đặt mọi thông tin trong một bảng, nhưng phải truy được:

- Mã lịch, mã yêu cầu, mã người bệnh hiện hành và lịch sử liên kết khi gộp hồ sơ.
- Kênh tạo ban đầu, tác nhân thao tác, đối tác và mã tham chiếu của đối tác nếu có.
- Cơ sở, dịch vụ, phiên, khung, tài nguyên, số đơn vị chiếm và nguồn suất.
- Trạng thái giữ/chốt/sử dụng/giải phóng, hạn giữ, phiên bản giao dịch để tránh cập nhật đè.
- Chính sách hạn mức áp dụng, các lần điều chuyển hoặc mở dự phòng và người phê duyệt.
- Liên kết tới lượt khám, chỉ định, giao dịch thu/hoàn và hồ sơ quyền lợi cần cho đối soát.
- Sự kiện trước/sau, thời điểm hệ thống, người thực hiện và lý do khi có ngoại lệ.

Nên giữ riêng kênh tạo lịch và nguồn quota hiện chịu trách nhiệm. Ví dụ, nhân viên tổng đài sửa số liên hệ của lịch web không làm lịch đó đổi thành lịch điện thoại. Đổi nguồn suất phải là giao dịch riêng, không phải tác dụng phụ của việc sửa lịch.

### 7.2. Phân quyền tối thiểu

| Vai trò | Phạm vi phù hợp với bài toán hạn mức | Không được mặc nhiên làm |
|---|---|---|
| Nhân viên quầy/tổng đài | Tìm hồ sơ theo nhiệm vụ, đặt và sửa lịch trong phạm vi được giao | Tăng năng lực, mở dự phòng, tự xác nhận quyền lợi bảo hiểm |
| Người bệnh/người đặt thay hợp lệ | Xem và quản lý các lịch được phép; nhận trạng thái của yêu cầu mình | Tra cứu lịch của người khác chỉ bằng số điện thoại |
| Đối tác | Xem tình trạng yêu cầu do mình tạo và phần thông tin đã được phép chia sẻ | Xem toàn bộ danh sách người bệnh hoặc lịch của đối tác khác |
| Điều phối được phân quyền | Điều chuyển quota, mở dự phòng theo quyết định được duyệt | Sửa kết quả chuyên môn hoặc tự xóa khoản phải hoàn |
| Bộ phận tài chính/quyền lợi | Đối soát tiền, xác nhận phần chi trả theo nhiệm vụ | Dùng kết quả thanh toán để tự tăng suất phục vụ |
| Nhân sự chuyên môn có thẩm quyền | Tạo chỉ định, ký hoặc điều chỉnh kết quả theo quyền | Mặc nhiên thay đổi quota thương mại của đối tác |
| Kiểm soát/kiểm toán được cấp quyền | Đọc lịch sử cần cho kiểm tra | Tải toàn bộ dữ liệu nhận diện ngoài phạm vi công việc |

Màn hình đối tác chỉ nên nhận trạng thái và dữ liệu tối thiểu cần thiết. Khi từ chối do có lịch xung đột, không trả nội dung lượt khám hoặc kết quả chuyên môn. Nhật ký cũng phải được bảo vệ và có chính sách lưu giữ phù hợp, không biến nhật ký kỹ thuật thành nơi phát tán thông tin người bệnh.

## 8. Bốn tình huống kiểm chứng liên thông

### 8.1. Hai kênh cùng lấy suất cuối

Khung 09:00 có trần đặt trước 3 suất, hiện chiếm 2. Quầy và đối tác A đều còn quota. Hai yêu cầu khác nhau đến đồng thời cho hai người khác nhau.

Kết quả đúng: chỉ một yêu cầu tạo được phân bổ thứ ba. Yêu cầu còn lại không bị trừ quota, không có lịch đã xác nhận và nhận thông báo khung đã hết chỗ. Nếu có thử lại, hệ thống phải kiểm tra lại khung và quota, không dùng kết quả đọc trước đó.

Điểm kiểm chứng không chỉ là số lịch cuối bằng 3. Cần kiểm tra không có khoản giữ quota mồ côi, không có thông báo xác nhận cho yêu cầu thất bại và không có giao dịch đối tác được ghi nhận hai lần.

### 8.2. Gộp hồ sơ trùng làm lộ hai lịch của cùng người

Hai hồ sơ giả lập `HS-A017` và `HS-B029` được xác minh bởi người có thẩm quyền là cùng một người `NB-TEST-017`. Trước gộp, mỗi hồ sơ có một lịch hiệu lực cho cùng `DV-LH01` và khung 08:40, một qua web và một qua quầy.

Không dùng số điện thoại giống nhau làm bằng chứng đủ để tự gộp. Khi gộp được duyệt:

1. Giữ mã cũ và dấu vết liên kết tới hồ sơ hiện hành; không làm mất lịch sử.
2. Đánh giá lại trùng lịch theo định danh đã hợp nhất và đưa cặp lịch vào danh sách cần xử lý.
3. Không tự xóa một lịch chỉ vì thời gian tạo muộn hơn, nhất là khi có tiền hoặc chỉ định liên quan.
4. Người được phân quyền xác nhận lịch giữ lại và hủy lịch thừa theo quy trình; chỉ khi hủy có hiệu lực mới trả đúng một suất, đúng nguồn quota.
5. Nếu lịch thừa có thu tiền, tạo nghĩa vụ điều chỉnh/hoàn riêng; không coi việc gộp là lệnh hoàn tiền.

Sau gộp nhưng trước xử lý trùng, hai phân bổ vẫn phải xuất hiện trong đối soát năng lực. Tự giảm số đếm xuống một chỉ vì hồ sơ đã gộp có thể mở bán một suất chưa được giải phóng thực sự.

### 8.3. Hủy dịch vụ đã thu tiền

Trong tình huống độc lập, một dịch vụ tương lai chưa thực hiện có giá giả lập 300.000 đồng. Theo hợp đồng giả lập đã được kiểm tra cho ca này, người bệnh chịu 120.000 đồng, bên bảo hiểm chịu 180.000 đồng. Cơ sở đã thu của người bệnh 120.000 đồng; 180.000 đồng mới là khoản phải thu bảo hiểm, **chưa được bảo hiểm thanh toán**.

Người có thẩm quyền chấp thuận hủy toàn bộ dịch vụ, và giả định chính sách ca này cho phép hoàn toàn bộ phần đã thu, không có phí hủy:

| Thành phần | Trước hủy | Sau hủy được ghi nhận |
|---|---:|---:|
| Phần người bệnh phải chịu cho dịch vụ | 120.000 | 0 |
| Phần bảo hiểm phải chịu cho dịch vụ | 180.000 | 0 |
| Khoản đã thu của người bệnh | 120.000 | Giữ lịch sử đã thu 120.000 |
| Nghĩa vụ hoàn cho người bệnh | 0 | 120.000, chờ hoặc đã hoàn theo giao dịch riêng |
| Khoản phải thu bảo hiểm | 180.000 | Điều chỉnh giảm 180.000 |

Không hoàn 300.000 đồng cho người bệnh vì cơ sở chưa thu số tiền đó từ họ. Không ghi đã hoàn 120.000 đồng khi mới tạo yêu cầu hoàn. Nếu đã gửi yêu cầu thanh toán bảo hiểm thì phải có luồng điều chỉnh/hủy yêu cầu tương ứng, không chỉ sửa số dư trên màn hình lịch.

Phân bổ của dịch vụ được trả theo chính sách hủy và thời gian còn phục vụ được; phần tài chính có thể vẫn chờ hoàn. Các chỉ định khác của lượt khám không bị hủy theo. Đây là giả định kiểm thử hợp đồng, không phải mô tả quyền lợi bảo hiểm thực tế.

### 8.4. Điều chỉnh kết quả có lưu vết

Ở một dịch vụ trả kết quả độc lập `DV-KQ02`, kết quả `KQ-TEST-11` đã được phát hành dưới phiên bản 1. Người có thẩm quyền điều chỉnh phát hành phiên bản 2, có lý do, thời điểm, người duyệt/ký và quan hệ thay thế phiên bản cũ.

Nhân viên đặt lịch không có quyền sửa nội dung kết quả. Người có quyền đọc lịch không vì thế có quyền đọc mọi phiên bản kết quả. Theo phạm vi được cấp, hệ thống phải cho biết đâu là phiên bản hiện hành và giữ vết phiên bản trước để kiểm tra, thay vì ghi đè không thể truy hồi.

Việc phát hành phiên bản 2 không trả một suất đã phục vụ, không tạo lượt khám mới, không tự sinh lịch hẹn và không tự thay phần chi trả. Nếu cần một lần phục vụ mới thì phải có yêu cầu/chỉ định hợp lệ và phân bổ năng lực mới theo quy trình riêng, không suy ra từ thao tác sửa kết quả. Bài toán ở đây là liên kết và thẩm quyền, không phải cách diễn giải kết quả chuyên môn.

## 9. Tiêu chí chấp nhận và đối soát

Các tiêu chí dưới đây dùng bộ dữ liệu giả lập, nên tách việc chuẩn bị dữ liệu khỏi thao tác kiểm thử để không cộng dồn những ca độc lập.

| Mã | Điều kiện và hành động | Kết quả cần quan sát |
|---|---|---|
| HM-01 | Website đang chiếm 6/6, một khung còn chỗ; gửi yêu cầu mới | Từ chối vì quota website, không lấy suất khung |
| HM-02 | Quầy còn 1 quota, khung 08:40 đã chiếm 4/4 | Từ chối vì năng lực khung, không trừ quota quầy |
| HM-03 | Đối tác B đang chiếm 1/1, tổng đối tác đang chiếm 3/4 | B không được đặt thêm; A có thể thử khung còn chỗ |
| HM-04 | Hai yêu cầu tranh một suất cuối, cả hai đủ điều kiện khác | Chỉ một thành công; mọi sổ phân bổ và thông báo nhất quán |
| HM-05 | Cùng mã yêu cầu được gửi lại ba lần | Chỉ một lịch và một phân bổ; trả lại trạng thái nhất quán |
| HM-06 | Một giữ tạm web hết hạn, không được xác nhận | Giảm lượng chiếm web và khung đúng một lần; xác nhận bằng token cũ bị từ chối |
| HM-07 | Giữ tạm chuyển sang xác nhận đúng hạn | Không trừ suất hoặc quota thêm lần nữa |
| HM-08 | Một lịch đã xác nhận chuyển thành lượt khám | Vẫn một phân bổ; lịch và lượt khám nối được với nhau |
| HM-09 | Chuyển 1 quota điện thoại chưa dùng sang web như ví dụ | Tổng quota vẫn 20; không ảnh hưởng lịch hiện có; còn kiểm tra trần khung |
| HM-10 | Đổi lịch nhưng đích hết chỗ | Không có lịch đích thành công; lịch nguồn còn hiệu lực |
| HM-11 | Gộp hai hồ sơ có lịch trùng | Sinh ngoại lệ trùng, giữ lịch sử; chỉ trả suất sau giao dịch hủy hợp lệ |
| HM-12 | Hủy dịch vụ đã thu 120.000 theo ca giả lập | Trả suất hợp lệ, ghi nghĩa vụ hoàn 120.000 và giảm phải thu bảo hiểm 180.000 riêng biệt |
| HM-13 | Điều chỉnh kết quả từ phiên bản 1 sang 2 | Có vết thay thế và thẩm quyền; số suất lịch không đổi |
| HM-14 | Đối tác tự khai mã kênh quầy trong yêu cầu | Không nhận quota quầy; dùng danh tính đã xác thực hoặc từ chối yêu cầu |
| HM-15 | Năng lực giảm thấp hơn số lịch đã cam kết | Chặn bán thêm, hiển thị ngoại lệ và danh sách cần điều phối; không tự xóa lịch |

Đối soát theo ít nhất ba trục:

1. **Suất và tài nguyên:** các phân bổ giữ tạm còn hạn, đã cam kết và đang sử dụng có khớp số đang chiếm từng khung không; có phân bổ không nối được lịch/lượt không.
2. **Quota và nguồn phân phối:** tổng theo kênh, đối tác, lần điều chuyển và dự phòng có khớp phiên bản chính sách tại thời điểm sự kiện không.
3. **Dịch vụ và tài chính:** lịch hủy, chỉ định hủy, khoản đã thu, nghĩa vụ hoàn và yêu cầu bảo hiểm có nối được và còn việc chờ xử lý nào không.

Chênh lệch cần được phân loại: dữ liệu đến trễ, giao dịch thất bại, cập nhật trùng, sai nhận diện hay vượt quyền. Không giải quyết mọi chênh lệch bằng cách tăng hạn mức hoặc sửa số tổng thủ công.

## 10. Sản phẩm mẫu: một yêu cầu đối tác từ tiếp nhận đến xác nhận

### Bối cảnh và đầu vào

Ca giả lập này bắt đầu lại từ ảnh chụp 17 phân bổ ở mục 4. Bổ sung dữ kiện của riêng ca: khung 09:40–10:00 ngày 18/05/2030 đang chiếm 2/4 suất đặt trước. Giữ tạm web có sẵn trong ảnh chụp còn hạn đến 15:02 và được xác nhận lúc 15:01, giữ nguyên một phân bổ; không có thay đổi nào khác ở các phân bổ nền trong cả nhánh thành công và nhánh hết hạn. Đối tác A đã được xác thực, có quyền đặt thay cho người bệnh giả lập `NB-TEST-021` và được phép đặt `DV-LH01` tại cơ sở A. Người bệnh chưa có lịch hiệu lực trùng dịch vụ và khung giờ.

Yêu cầu `REQ-A-021` có mã tham chiếu phía đối tác `A-REF-021`, được nhận lúc 15:00 ngày 17/05/2030 theo giờ địa phương cơ sở. Chính sách giả lập yêu cầu xác nhận của người đặt, không yêu cầu thu tiền trước; quyền lợi chi trả nếu có phải được kiểm tra riêng. Giữ tạm 5 phút có hạn cuối 15:05, chỉ được xác nhận khi thời điểm hệ thống **nhỏ hơn** hạn cuối.

### Sản phẩm đầu ra: hồ sơ giao dịch và sổ phân bổ

| Bước / sự kiện | Đối tượng được tạo hoặc cập nhật | Số liệu và trạng thái phải quan sát |
|---|---|---|
| 15:00, nhận yêu cầu | Gắn `REQ-A-021` với tác nhân A và `A-REF-021`; kiểm tra trùng | Kênh được xác định là đối tác; A đang chiếm 2/3, tổng đối tác 3/4; khung 09:40 chiếm 2/4 |
| 15:00, giữ thành công | Tạo lịch `LH-TEST-021` ở trạng thái giữ và phân bổ `PB-TEST-021`, hạn 15:05 | A thành 3/3; tổng đối tác 4/4; khung thành 3/4; toàn phiên thành 18 phân bổ hiệu lực |
| 15:03, người đặt xác nhận hợp lệ | Chuyển chính `PB-TEST-021` sang đã cam kết; lịch sang đã xác nhận | Vẫn A 3/3, đối tác 4/4, khung 3/4 và toàn phiên 18; không trừ thêm suất |
| 15:04, A gửi lại cùng yêu cầu và nội dung | Tra cùng giao dịch, trả `LH-TEST-021` đã xác nhận | Không tạo lịch hoặc phân bổ thứ hai, không phát sinh khoản thu từ thao tác gửi lại; mã yêu cầu giống nhau nhưng nội dung khác phải bị báo xung đột |
| Người bệnh đến và được tiếp nhận cho lịch này | Nối `LH-TEST-021` với lượt khám `LK-TEST-021`; `PB-TEST-021` chuyển sang đang sử dụng | Một lịch và một lượt khám dùng chung một phân bổ; riêng chuyển trạng thái này không tăng số đang chiếm |

Sổ liên kết cuối ca phải truy được chuỗi `REQ-A-021 → LH-TEST-021 → PB-TEST-021 → LK-TEST-021`, kênh gốc là đối tác, nguồn quota là A trong kênh đối tác, cùng phiên bản chính sách, tác nhân và dấu thời gian mỗi sự kiện. Chưa có chỉ định hoặc kết quả thì không tạo các đối tượng đó chỉ để hoàn thiện màn hình. Chưa kiểm tra quyền lợi thì ghi “chưa xác minh”, không suy từ việc được đặt lịch ra bên bảo hiểm đã chấp thuận chi trả. Các số 18 và 3/4 mô tả ảnh chụp sau giữ/xác nhận; đến ngày phục vụ phải tính lại mọi thay đổi thực tế, không dùng ảnh chụp cũ như thông tin còn chỗ hiện hành.

### Bộ tiêu chí chấp nhận cho ca mẫu

| Mã | Given — dữ kiện | When — hành động | Then — kết quả |
|---|---|---|---|
| MAU-01 | A đã xác thực và mọi giới hạn đầu vào đều đạt | Giữ `REQ-A-021` lúc 15:00 | Có đúng một lịch và một phân bổ; ba lớp khung/kênh/đối tác cùng được cập nhật hoặc cùng không cập nhật |
| MAU-02 | Phân bổ còn hạn tới 15:05 và điều kiện xác nhận đã đủ | Xác nhận lúc 15:03 | Chuyển trạng thái trên cùng phân bổ, số đang chiếm không tăng |
| MAU-03 | Yêu cầu đã xác nhận | Gửi lại cùng mã và cùng nội dung | Trả cùng lịch và trạng thái, không sinh giao dịch mới |
| MAU-04 | Nhánh độc lập: chỉ giữ lúc 15:00, chưa xác nhận | Gửi xác nhận đúng 15:05 | Từ chối token hết hạn; giải phóng đúng một lần, A về 2/3, đối tác về 3/4, khung về 2/4 và toàn phiên về 17 nếu không có sự kiện khác |
| MAU-05 | Lịch đã xác nhận hợp lệ | Tiếp nhận thành lượt khám | Giữ liên kết và một phân bổ, không coi lịch và lượt là hai chỗ |
| MAU-06 | A có quyền đọc trạng thái yêu cầu của mình | Trả trạng thái giao dịch | Chỉ trả dữ liệu được phép; không đưa danh sách lịch của B hoặc kết quả chuyên môn vào phản hồi |

Ở nhánh MAU-04, nếu tác vụ dọn hết hạn chưa chạy, phép tính khả dụng vẫn phải bỏ phần giữ hết hạn; tác vụ dọn chạy lại không được trả thêm một suất. Muốn đặt tiếp phải tạo một ý định đặt mới có mã mới và kiểm tra lại năng lực, không hồi sinh token cũ.

### Vì sao chọn thiết kế này?

1. **Một phân bổ xuyên suốt vòng đời:** trạng thái thay đổi, danh tính phân bổ không thay đổi; nhờ đó xác nhận và tiếp nhận không nhân đôi lượng chiếm. Quan hệ lịch hẹn–lượt khám không bị nhầm với chỉ định–kết quả.
2. **Kiểm tra đồng thời các lớp:** A còn quyền đặt không đủ nếu khung hết chỗ; ở ca này sau giữ vẫn còn một chỗ khung nhưng kênh đối tác đã hết quota. Kiểm tra và ghi thống nhất ngăn hai kênh cùng giành suất cuối.
3. **Mã yêu cầu có phạm vi tác nhân:** liên kết A và mã tham chiếu giúp gửi lại an toàn mà không trả nhầm lịch của đối tác khác. Cùng mã khác nội dung là xung đột cần xử lý, không phải yêu cầu được phép ghi đè.
4. **Tách cam kết năng lực khỏi tiền và quyền lợi:** lịch xác nhận theo chính sách ca mẫu không phải bằng chứng đã thu tiền hoặc bảo hiểm đã thanh toán. Phân quyền và dấu vết cần thiết ngay ở bước đặt, không đợi đến lúc đối soát.

Các tiêu chí trên là sản phẩm phân tích của tình huống giả lập, không phải quy tắc quota do HL7 quy định. Để đối chiếu mô hình trao đổi dữ liệu: [HL7 FHIR R5 Appointment](https://hl7.org/fhir/R5/appointment.html) tách lịch dự kiến với lượt phục vụ và lưu ý thông tin còn chỗ chưa bảo đảm đặt thành công; [Schedule](https://hl7.org/fhir/R5/schedule.html) và [Slot](https://hl7.org/fhir/R5/slot.html) cung cấp khái niệm lịch tài nguyên/khung khả dụng. Không đồng nhất một khung nhiều chỗ trong mô hình nội bộ với một đơn vị phân bổ nếu chưa chốt cách ánh xạ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Trang hiện còn chỗ nên thông báo đã xác nhận ngay | Dùng ảnh khả dụng cũ như cam kết; hai người có thể cùng nhận xác nhận cho suất cuối | Sai: “hiển thị 1 → xác nhận”. Đúng: kiểm tra lại và ghi giữ thống nhất, chỉ báo xác nhận sau khi chuyển trạng thái thành công |
| Website hết 6/6 nhưng tự dùng quota điện thoại còn dư | Nhầm chia riêng cứng với kho dùng chung, khiến tổng quyền dùng suất mất kiểm soát | Sai: đổi mã kênh để lách trần. Đúng: giao dịch điều chuyển có người duyệt, phiên bản và giá trị trước/sau, rồi kiểm tra khung |
| Cộng quota đối tác 4 với A 3 và B 1 thành 8 | Hạn mức con bị coi là nguồn độc lập; phân phối vượt ngân sách suất của phiên | Đúng: A và B cùng nằm trong 4; kiểm tra cả trần đối tác cụ thể và trần tổng kênh |
| Xác nhận hoặc tác vụ dọn hết hạn làm tăng/giảm số suất nhiều lần | Thiếu danh tính phân bổ và xử lý gửi lại, tạo chiếm kép hoặc số âm | Đúng: xác nhận chỉ chuyển trạng thái; giải phóng gắn cùng phân bổ và thực hiện đúng một lần, token hết hạn không được phục hồi |
| Gộp hồ sơ xong tự giảm hai lịch thành một | Nhầm thống nhất định danh với hủy cam kết, che một lịch vẫn hiệu lực | Đúng: giữ hai phân bổ, tạo ngoại lệ trùng; chỉ trả một suất sau khi người có quyền hủy lịch thừa theo quy trình |
| Hủy dịch vụ 300.000 đồng nên hoàn 300.000 cho người bệnh | Trộn giá dịch vụ, phần từng bên chịu và tiền thực thu; hoàn vượt 120.000 đã thu trong ca mẫu | Đúng: hoàn người bệnh 120.000 theo giao dịch riêng, giảm phải thu bảo hiểm 180.000; chưa chi tiền thì vẫn là chờ hoàn |
| Đối tác tự khai kênh quầy hoặc được xem kết quả vì có quyền đặt | Tin dữ liệu tự khai và gộp quyền không cùng mục đích; vừa vượt quota vừa lộ dữ liệu | Đúng: suy kênh từ tác nhân xác thực, giới hạn phạm vi yêu cầu của đối tác, không trả kết quả chuyên môn khi báo xung đột |
| Điều chỉnh kết quả phiên bản 2 làm trả lại suất của lần đã phục vụ | Nhầm vòng đời kết quả với vòng đời năng lực, mở bán một khoảng không còn phục vụ được | Đúng: lưu quan hệ phiên bản và người sửa có quyền; không đổi quota, không sinh lịch mới chỉ vì sửa kết quả |

## Bài thực hành

Sáu bài là **những nhánh độc lập**, không cộng dồn kết quả. Bài 1–2 tính các lớp giới hạn; bài 3–4 xử lý thời điểm biên và điều chuyển; bài 5–6 tổng hợp trạng thái, quyền và đối soát. Dùng các số liệu giả lập được nhắc lại trong từng đề.

1. **Khung còn chỗ nhưng web hết quota.** Toàn phiên đang chiếm 17/20 suất đặt trước; web chiếm 6/6, gồm 5 xác nhận và 1 giữ còn hạn. Khung 09:40 chiếm 2/4; các điều kiện nhận diện và trùng lịch đều đạt. Yêu cầu web mới có thể được xác nhận ngay không? Đầu ra: quyết định, lớp giới hạn gây từ chối và số đang chiếm web/khung/toàn phiên sau yêu cầu thất bại.
2. **Hạn mức con đối tác.** Tổng đối tác chiếm 3/4, A chiếm 2/3, B chiếm 1/1. B yêu cầu thêm một lịch tại khung còn chỗ, A chưa gửi yêu cầu mới. Đầu ra: quyết định với B, quyền đặt còn lại của A và hành động hợp lệ nếu muốn thay phân bổ A/B; giải thích vì sao không được tự lấy phần A chưa dùng.
3. **Biên hết hạn.** Toàn phiên chiếm 17, web chiếm 6/6; giữ web duy nhất được tạo lúc 15:00, hạn 15:05, nằm ở khung đang chiếm 3/4. Không có sự kiện khác. Lúc 15:05 yêu cầu xác nhận đến trước khi tác vụ dọn chạy; tác vụ sau đó chạy hai lần. Đầu ra: trạng thái xác nhận, số đang chiếm toàn phiên/web/khung và số quota web còn lại sau xử lý, kèm quy tắc chống giải phóng lặp.
4. **Điều chuyển không tạo thêm tài nguyên.** Điện thoại có `Q=4, U=3`, web `Q=6, U=6`; tổng Q các kênh là 20. Điều phối có thẩm quyền đã duyệt chuyển 1 quota chưa dùng của điện thoại sang web. Khung 08:40 kín 4/4. Đầu ra: bảng Q/U trước–sau, tổng Q, quyết định đặt web vào 08:40 và các trường cần ghi trong dấu vết điều chuyển.
5. **Hủy dịch vụ và khoản chờ hoàn.** Dịch vụ tương lai chưa thực hiện, giá 300.000 đồng; hợp đồng giả lập xác nhận người bệnh chịu 120.000, bảo hiểm chịu 180.000. Đã thu người bệnh 120.000, bảo hiểm chưa trả. Có lệnh hủy hợp lệ, cho hoàn toàn bộ không phí và trả một phân bổ còn có thể phục vụ; yêu cầu thanh toán bảo hiểm chưa gửi. Tài chính mới chấp thuận hoàn, chưa chuyển tiền. Đầu ra: bảng trạng thái dịch vụ/suất, phần từng bên chịu, lịch sử thu, nghĩa vụ hoàn và phải thu bảo hiểm; ghi rõ dòng nào không được hiển thị “đã hoàn”.
6. **Gộp hồ sơ và bảo toàn ranh giới kết quả.** `HS-A017` và `HS-B029` đã được xác minh, duyệt gộp về `NB-TEST-017`; mỗi hồ sơ có một lịch cùng `DV-LH01`, khung 08:40, một web và một quầy. Không có khoản thu ở hai lịch này. Khung đang chiếm 4/4 gồm hai lịch đó; một người có thẩm quyền sau đó quyết định giữ lịch quầy và hủy lịch web còn chưa thực hiện, cho phép trả suất. Ngoài ra, dịch vụ độc lập `DV-KQ02` đã phục vụ có `KQ-TEST-11` phiên bản 1; người có thẩm quyền phát hành bản 2. Đầu ra: bốn tiêu chí Given–When–Then cho lúc gộp, lúc hủy, lúc sửa kết quả hợp lệ và lúc nhân viên đặt lịch cố sửa kết quả; nêu số suất khung và quota nào được trả, cùng dấu vết cần giữ. Không cộng dịch vụ độc lập vào sổ suất `DV-LH01`.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. **Từ chối do web hết quota.** Web vẫn 6/6, khung vẫn 2/4, toàn phiên vẫn 17. Khung còn chỗ không vượt được trần riêng của web. Chỉ sau điều chuyển hợp lệ hoặc một phân bổ web được trả mới có thể kiểm tra lại mọi điều kiện; không tự xác nhận yêu cầu đang thất bại.
2. **B không được đặt thêm**, vì B đã chiếm 1/1 dù tổng đối tác còn 1. A có thể thử đặt thêm tối đa 1 nếu khung và điều kiện khác đạt. Muốn đổi phân bổ A/B phải có quyết định và giao dịch điều chỉnh hạn mức con, không giảm hạn mức của A dưới lượng đã chiếm và không tăng tổng kênh ngoài thẩm quyền. Phần A chưa dùng không tự biến thành quyền của B trong mô hình cứng.
3. **Không xác nhận token cũ tại 15:05.** Toàn phiên còn 16 phân bổ hiệu lực; web 5/6, còn 1 quota; khung còn 2/4. Giữ hết hạn không được tính là đang chiếm chỉ vì tác vụ dọn chưa chạy. Hai lần dọn phải cùng tham chiếu một phân bổ đã giải phóng, không giảm lần thứ hai; bốn suất dự phòng của phiên không bị mở ra. Kết quả này đúng vì không có sự kiện khác trong đề.
4. **Điện thoại:** từ `Q=4, U=3` sang `Q=3, U=3`; **web:** từ `Q=6, U=6` sang `Q=7, U=6`; tổng Q vẫn 20. Website có thêm 1 quyền đặt nhưng không được vào 08:40 vì khung đã kín 4/4. Nhật ký ghi phiên/dịch vụ/cơ sở, phiên bản chính sách, hai kênh, Q/U trước–sau, số chuyển 1, người duyệt, người thực hiện, lý do, thời điểm hiệu lực và mã giao dịch; nhờ đó chứng minh không chuyển phần đang bị chiếm.
5. **Bảng đầu ra:**

   | Thành phần | Trạng thái / giá trị sau ghi nhận hủy |
   |---|---|
   | Dịch vụ / phân bổ | Dịch vụ đã hủy; trả đúng một phân bổ hợp lệ, không chờ tiền hoàn mới trả |
   | Phần người bệnh / bảo hiểm chịu cho dịch vụ | Đều về 0 theo ca hủy toàn bộ không phí |
   | Lịch sử thu của người bệnh | Giữ giao dịch đã thu 120.000, không xóa hoặc đổi thành chưa thu |
   | Nghĩa vụ hoàn người bệnh | 120.000 đã chấp thuận, đang chờ thực hiện; số thực hoàn hiện là 0 |
   | Phải thu bảo hiểm | Điều chỉnh giảm 180.000 về 0, không ghi là tiền hoàn cho người bệnh |

   Không dòng nghĩa vụ hoàn nào được ghi “đã hoàn” khi chưa có giao dịch chuyển tiền thành công. Không hoàn 300.000 vì chỉ thu 120.000 từ người bệnh; phần bảo hiểm chưa nhận là điều chỉnh phải thu, không phải dòng tiền thực hoàn. Nếu yêu cầu bảo hiểm đã gửi thì cần luồng điều chỉnh tương ứng, nhưng nhánh đó không xảy ra ở đề này.
6. **Bốn tiêu chí:**

   | Given | When | Then |
   |---|---|---|
   | Gộp hồ sơ đã được duyệt, hai lịch vẫn hiệu lực | Ghi nhận gộp về `NB-TEST-017` | Giữ hai phân bổ, khung vẫn 4/4; liên kết mã cũ và tạo ngoại lệ lịch trùng, không tự hủy |
   | Có quyết định giữ lịch quầy và hủy lịch web hợp lệ | Giao dịch hủy lịch web thành công | Khung còn 3/4; trả đúng 1 quota web, không trả quota quầy; giữ lịch sử hủy |
   | Người sửa kết quả có quyền, dịch vụ `DV-KQ02` đã phục vụ | Phát hành phiên bản 2 của `KQ-TEST-11` | Bản 2 là hiện hành, bản 1 còn truy vết theo quyền; số suất `DV-LH01` vẫn 3/4, quota không đổi |
   | Nhân viên chỉ có quyền đặt lịch | Gửi yêu cầu sửa kết quả | Từ chối sửa; không tạo phiên bản mới và không đổi phân bổ, ghi sự kiện từ chối theo chính sách |

   Dấu vết cần có người duyệt/thực hiện, thời điểm, lý do, liên kết trước–sau của gộp/hủy và quan hệ bản 2 thay bản 1 với người ký có quyền. Gộp định danh không phải hủy cam kết; sửa kết quả không phải một lần phục vụ mới, nên hai việc không tự trả suất.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số hồ sơ người bệnh, số lịch hẹn và số chỉ định không thể dùng thay nhau khi tính lượng đang chiếm năng lực?
2. Hai dịch vụ khác nhau có cần kiểm tra xung đột tài nguyên chung không? Điều gì xảy ra nếu chỉ kiểm tra trần riêng từng dịch vụ?
3. Khác biệt giữa hạn mức cứng theo kênh và mục tiêu phân phối mềm là gì? Vì sao phải ghi rõ mô hình trước khi cho mượn suất?
4. Vì sao cần giữ riêng kênh tạo ban đầu và nguồn quota hiện chịu trách nhiệm khi nhân viên tổng đài sửa một lịch web?
5. Đổi lịch mà khung đích không giữ được thì lịch nguồn phải ở trạng thái nào? Nếu quota không cho giữ kép thì cần đặc tả thêm điều gì?
6. Khi năng lực giảm xuống dưới số lịch đã cam kết, vì sao không thể tự xóa lịch để số liệu cân lại? Cần những hành động nào trước khi tiếp tục nhận đặt?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Hồ sơ là định danh, lịch là cam kết và chỉ định là yêu cầu dịch vụ; quan hệ giữa chúng không phải một–một. Lượng chiếm phải theo phân bổ hiệu lực trên tài nguyên/khung, nếu không sẽ vừa đếm trùng vừa bỏ sót người có nhiều dịch vụ.
2. Có. Hai dịch vụ có thể cùng cần một phòng hoặc thiết bị độc quyền; còn quota mỗi dịch vụ không chứng minh tài nguyên chung còn rảnh. Phải thỏa các tài nguyên và khoảng thời gian liên quan đồng thời để không bán hai cam kết không thể thực hiện.
3. Hạn mức cứng là trần có hiệu lực, mục tiêu mềm chỉ dùng theo dõi phân phối trong kho chung. Nếu không phân biệt, người dùng có thể vừa tin phần riêng của mình được bảo lưu vừa cho kênh khác mượn cùng phần đó; điều chuyển phải theo mô hình đã được phê duyệt.
4. Kênh tạo dùng truy nguồn và báo cáo, nguồn quota dùng tính trách nhiệm phân bổ. Sửa thông tin liên hệ không phải điều chuyển suất; tự đổi sang kênh điện thoại sẽ trả sai quota web và có thể làm vượt kênh khác.
5. Lịch nguồn vẫn hiệu lực nếu không giữ được đích. Cần quy tắc chuyển đổi nguyên tử hoặc quyền giữ chuyển tiếp được duyệt khi quota không cho giữ kép; không tự bỏ qua quota và không hủy nguồn trước khi có đích hợp lệ.
6. Lịch là cam kết với người bệnh, không phải con số được phép xóa để làm đẹp báo cáo. Cần chặn bán mới phần bị ảnh hưởng, ghi trạng thái vượt cam kết, lập danh sách lịch cần điều phối và giao người có thẩm quyền quyết định phương án; chỉ mở lại sau quyết định và cập nhật năng lực hợp lệ.

</details>

## Checklist nghiệm thu

- [ ] Ghi đủ cơ sở, dịch vụ, ngày phục vụ, phiên, khung, múi giờ và đơn vị đếm cho từng hạn mức.
- [ ] Tổng hạn mức kênh không vượt phần được phân phối; hạn mức con đối tác không bị cộng thành nguồn suất mới.
- [ ] Mỗi yêu cầu đặt kiểm tra đồng thời tài nguyên/khung, kênh, đối tác nếu có và điều kiện trùng lịch theo định danh được xác minh.
- [ ] Tranh suất cuối chỉ một yêu cầu thành công, yêu cầu thất bại không để lại phân bổ/quota mồ côi hoặc thông báo xác nhận sai.
- [ ] Gửi lại cùng mã, cùng nội dung chỉ trả một giao dịch; cùng mã khác nội dung không ghi đè lịch cũ.
- [ ] Giữ hết hạn tại mốc biên bị từ chối; dọn lặp không trả thêm suất; xác nhận và tiếp nhận không trừ suất lần thứ hai.
- [ ] Đổi lịch thất bại giữ nguyên nguồn; điều chuyển quota có phê duyệt, giá trị trước/sau và không chuyển phần đang chiếm trái quy tắc.
- [ ] Gộp hồ sơ giữ liên kết mã cũ, sinh ngoại lệ lịch trùng và chỉ trả suất sau lệnh hủy có hiệu lực.
- [ ] Hủy dịch vụ tách phần người bệnh/bảo hiểm chịu, tiền đã thu, nghĩa vụ hoàn và tiền thực hoàn; chỉ hủy dịch vụ được chỉ rõ.
- [ ] Quyền đặt lịch không cho sửa/đọc kết quả ngoài phạm vi; điều chỉnh kết quả giữ phiên bản và không tự tạo/trả suất.
- [ ] Đối tác chỉ xem yêu cầu và dữ liệu được phép của mình; kênh được suy từ tác nhân xác thực và nhật ký được bảo vệ theo quyền.
- [ ] Đối soát khung–kênh–đối tác–tài chính khớp sổ phân bổ; giảm năng lực dưới cam kết tạo ngoại lệ điều phối chứ không xóa lịch.

## Tổng kết

Hạn mức đặt lịch hiệu quả không chỉ trả lời “còn bao nhiêu chỗ”. Nó phải trả lời được **chỗ của tài nguyên nào, dành cho ai, qua kênh nào, đang bị chiếm bởi giao dịch nào, khi nào được trả và ai chịu trách nhiệm khi có ngoại lệ**. Khi những câu hỏi đó có đáp án thống nhất, quầy, điện thoại, website và đối tác mới thực sự cùng vận hành trên một năng lực phục vụ.

## Tài liệu tham khảo

Các trang dưới đây thuộc bản công bố cố định HL7 FHIR R5 (v5.0.0), dùng tham khảo mô hình dữ liệu và trao đổi thông tin, không áp đặt quota kênh, thời hạn giữ, định mức phục vụ hay quyền lợi bảo hiểm. Mọi con số và quy tắc định lượng của bài vẫn là giả lập cần cơ sở phê duyệt trước khi áp dụng.

1. [HL7 FHIR R5 — Appointment](https://hl7.org/fhir/R5/appointment.html). Tra lịch hẹn, trạng thái và quan hệ với lượt phục vụ; lưu ý còn chỗ hiển thị không bảo đảm đặt thành công.
2. [HL7 FHIR R5 — Schedule](https://hl7.org/fhir/R5/schedule.html). Tra lịch tài nguyên, kiểm tra nhiều tài nguyên liên quan và việc tách thông tin khả dụng khỏi thông tin lịch hẹn riêng tư.
3. [HL7 FHIR R5 — Slot](https://hl7.org/fhir/R5/slot.html). Tra khung khả dụng/bận và phân bổ nhiều chỗ; giúp chốt ánh xạ giữa khung thời gian với đơn vị suất của mô hình nội bộ.
4. [HL7 FHIR R5 — AuditEvent](https://hl7.org/fhir/R5/auditevent.html). Tra dấu vết sự kiện, tác nhân, đối tượng và thời điểm phục vụ kiểm soát vận hành/quyền truy cập; không dùng quyền xem lịch thay cho quyền đọc nhật ký kiểm toán.
