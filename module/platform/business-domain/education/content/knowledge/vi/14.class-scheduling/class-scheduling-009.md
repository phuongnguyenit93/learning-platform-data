# Thời gian di chuyển giữa các cơ sở học

> **Trọng tâm bài học:** Kiểm tra người học hoặc giảng viên có thể hoàn tất hành trình giữa các buổi bắt buộc tại những cơ sở khác nhau, chứ không chỉ kiểm tra giờ có giao nhau hay không. **Nguyên tắc cốt lõi:** Dùng địa điểm buổi thực tế, tuyến có hướng và chính sách đúng phiên bản; chỉ xác nhận lịch hoặc đăng ký khi cả chiều đến lẫn chiều rời buổi mới đều khả thi trên dữ liệu còn hiệu lực.

## Mục tiêu học tập

- Phân biệt trùng giờ với thiếu thời gian di chuyển bằng khoảng nghỉ và ngưỡng chuyển tiếp.
- Xác định đúng người tham dự, buổi học, nhóm thành phần và lần đăng ký cần kiểm tra, thay vì gắn địa điểm vào học phần.
- Tính thời điểm đến theo tuyến cố định hoặc xe theo chuyến, không cộng thiếu hay cộng trùng thời gian chuẩn bị.
- Thiết kế kết quả kiểm tra có thể truy vết tới chương trình theo khóa, cơ sở đào tạo, lịch, tuyến và chính sách áp dụng.
- Xử lý việc xét danh sách chờ, đổi cơ sở, học lại và lịch thi mà không bỏ qua nghĩa vụ còn hiệu lực.
- Kiểm chứng tính nhất quán của lịch và sức chứa khi hai yêu cầu đăng ký cùng được xác nhận.

## 1. Vấn đề nghiệp vụ: không trùng giờ chưa chắc đi học được

Một sinh viên có lớp tại cơ sở A kết thúc lúc 10:30 và lớp tại cơ sở B bắt đầu lúc 11:00. Hai khoảng học không giao nhau, nhưng nếu cần 40 phút để rời phòng, đi đến B và vào phòng mới thì lịch vẫn không khả thi. Đăng ký thành công trong tình huống này có thể buộc sinh viên bỏ một phần buổi học, đến muộn hoặc xin chuyển lớp sau khi lớp khác đã hết chỗ.

Trong miền quản lý đào tạo `BUSINESS_DOMAIN_EDUCATION`, ràng buộc di chuyển nối dữ liệu mở lớp, đăng ký học phần, xếp lịch, tổ chức thi và thay đổi lịch. Nó phải được kiểm tra trước khi công bố một phương án lịch, khi xác nhận đăng ký và khi sửa địa điểm hoặc giờ học đã công bố. Việc này không thay thế kiểm tra chương trình đào tạo, điều kiện tiên quyết, tải học tập hay sức chứa lớp.

**Phạm vi ví dụ:** tất cả tên trường, mã lớp, tuyến xe, thời lượng và quy định định lượng dưới đây là dữ liệu giả lập của **Cơ sở đào tạo An Phú**, không phải quy chế chung cho các trường tại Việt Nam. Khi áp dụng thực tế, phải thay bằng quy định được phê duyệt của đúng cơ sở đào tạo, đúng nhóm người học và đúng phiên bản có hiệu lực.

## 2. Xác định đúng đối tượng và mức chi tiết

### 2.1. Không gắn cơ sở học cố định vào học phần

| Khái niệm | Ví dụ giả lập | Vai trò trong kiểm tra di chuyển |
|---|---|---|
| Học phần | `HP-CSDL`, Cơ sở dữ liệu | Đơn vị kiến thức trong chương trình; bản thân mã học phần chưa đủ xác định địa điểm |
| Lớp học phần | `CSDL-01` mở trong `HK1-2027` | Một lần tổ chức giảng dạy; có thể có nhiều thành phần lý thuyết, thực hành và nhiều địa điểm |
| Kỳ học | `HK1-2027` | Phạm vi tổ chức đào tạo và lịch; không phải một khoảng giờ học đơn lẻ |
| Buổi học thực tế | Buổi thực hành thứ 4 của `CSDL-01`, ngày D, 09:00–10:30 tại A | Đơn vị chính để kiểm tra giờ và hành trình theo ngày |
| Lần đăng ký | `DK-1042`, sinh viên đăng ký `CSDL-01` | Gắn sinh viên với lớp và nhóm thành phần; có trạng thái chờ, xác nhận, hủy hoặc rút |
| Lần thi | `THI-02` của học phần đối với sinh viên này | Một lần dự thi, có buổi thi và địa điểm riêng; không mặc nhiên dùng địa điểm của lớp học |
| Chương trình áp dụng cho khóa | `CNTT-K2027-v1` | Xác định học phần, yêu cầu và điều kiện tiên quyết áp dụng cho sinh viên; không phải bảng thời gian di chuyển |

Một lớp học phần có thể học lý thuyết ở A, thực hành ở B, học bù tại C và thi tại một địa điểm khác. Vì thế, thuộc tính “cơ sở mặc định của lớp” chỉ giúp nhập liệu. Kết luận khả thi phải dùng địa điểm của **buổi xảy ra thực tế**, sau khi áp dụng ngoại lệ lịch.

Sinh viên học lại được tạo lần đăng ký mới vào lớp học phần của kỳ phù hợp. Không lấy cơ sở của lần học cũ để kiểm tra lần học mới. Tương tự, lần thi lại phải xét buổi thi cụ thể của lần đó, không sao chép kết quả kiểm tra di chuyển của lần thi trước.

### 2.2. Ai cần được kiểm tra?

- **Sinh viên:** các buổi bắt buộc mà sinh viên thực sự được phân vào, gồm nhóm thực hành đã chọn, lịch bù và lịch thi khi thuộc phạm vi kiểm tra.
- **Giảng viên:** các buổi giảng dạy được phân công và nghĩa vụ có thời gian, địa điểm đã xác định trong phạm vi hệ thống quản lý.
- **Nhóm sinh viên:** dùng khi xếp lịch cho một nhóm bắt buộc cùng tham dự. Không suy rằng mọi sinh viên trong cùng khóa đều học cùng một lớp tự chọn.
- **Cán bộ coi thi hoặc nhân sự đào tạo khác:** chỉ kiểm tra nếu hệ thống nhận trách nhiệm quản lý lịch phân công của nhóm này.

Hai lớp dùng cùng một chương trình không nhất thiết có cùng người học. Ngược lại, sinh viên học lại, học vượt hoặc học liên ngành có thể tham gia các lớp thuộc nhiều khóa. Kiểm tra theo người tham dự thực tế giúp tránh cả cảnh báo thừa lẫn bỏ sót.

### 2.3. Phân biệt nghĩa vụ trực tiếp và hoạt động trực tuyến

Buổi học trực tuyến đồng bộ vẫn chiếm thời gian. Nó chỉ không tạo hành trình giữa hai cơ sở nếu người tham dự được phép học từ vị trí hiện tại và có điều kiện tham gia hợp lệ tại đó. Nếu sinh viên phải đến một phòng máy được chỉ định để học trực tuyến, phòng máy vẫn là điểm đến vật lý.

Tài liệu tự học không đồng bộ, không có thời gian bắt buộc, không nên tự động biến thành một buổi chặn lịch. Với buổi kết hợp trực tiếp và trực tuyến, phải biết hình thức tham dự đã được xác nhận cho người đang kiểm tra, thay vì giả định ai cũng có thể chuyển sang trực tuyến để giải quyết xung đột.

## 3. Định nghĩa một chuyển tiếp khả thi

### 3.1. Tách trùng giờ và thiếu thời gian di chuyển

Giả sử buổi X diễn ra trước buổi Y trong cùng một chuỗi nghĩa vụ:

- `E(X)`: giờ kết thúc nghĩa vụ tại X.
- `S(Y)`: giờ bắt đầu nghĩa vụ tại Y.
- `G = S(Y) - E(X)`: khoảng cách giữa hai buổi.

Trước hết kiểm tra các khoảng thời gian bắt buộc có giao nhau hay không. Có thể quy ước khoảng buổi học là `[bắt đầu, kết thúc)`, nghĩa là buổi sau bắt đầu đúng lúc buổi trước kết thúc không bị gọi là “trùng giờ”. Tuy nhiên, khi `G = 0`, lịch vẫn chỉ khả thi nếu mọi yêu cầu di chuyển và chuẩn bị đều bằng 0 theo chính sách áp dụng.

Để tránh dùng sai công thức, chỉ tính chuyển tiếp X → Y sau khi xác định đúng thứ tự và xử lý xung đột thời gian. Một khoảng nghỉ dương không tự chứng minh rằng chuyển tiếp khả thi.

### 3.2. Các thành phần thời gian

Với phương án di chuyển có thời lượng cố định trong khung giờ đang xét:

```text
R(X,Y) = t_rời_điểm_X
       + t_di_chuyển
       + t_vào_điểm_Y
       + t_dự_phòng

Khả thi khi: S(Y) - E(X) >= R(X,Y)
Thiếu thời gian khi: S(Y) - E(X) < R(X,Y)
```

Ý nghĩa của các thành phần phải được quy định rõ:

- `t_rời_điểm_X`: từ khi kết thúc nghĩa vụ đến khi tới điểm có thể khởi hành, chẳng hạn đi từ phòng học ra điểm đón.
- `t_di_chuyển`: thời gian trên tuyến; nếu đã bao gồm thời gian chờ chuyến thì không cộng chờ lần nữa.
- `t_vào_điểm_Y`: từ điểm xuống xe đến vị trí phải có mặt, gồm thủ tục vào phòng nếu có.
- `t_dự_phòng`: khoảng bảo vệ do cơ sở đào tạo phê duyệt, không phải con số người phân tích tự thêm tùy ý.

Nếu chính sách yêu cầu có mặt trước giờ học 5 phút, có thể thể hiện thành hạn đến riêng hoặc đưa vào thời gian vào điểm Y. Không được vừa trừ 5 phút khỏi `S(Y)` vừa cộng thêm 5 phút trong `t_vào_điểm_Y`.

Khi bảng tuyến chỉ lưu thời gian từ cổng A đến cổng B, phải cộng thời gian từ phòng ra cổng và từ cổng vào phòng. Khi bảng đã lưu thời gian từ phòng đến phòng, không cộng lại hai phần này.

### 3.3. Tuyến theo chuyến cần tính giờ đến, không chỉ cộng một hằng số

Với xe đưa đón hoặc tuyến có lịch hoạt động:

```text
t_sẵn_sàng = E(X) + t_rời_điểm_X
t_đến_điểm_Y = GiờĐếnSớmNhấtHợpLệ(t_sẵn_sàng, tuyến, ngày, phương_án)
t_hoàn_tất = t_đến_điểm_Y + t_vào_điểm_Y + t_dự_phòng

Khả thi khi: t_hoàn_tất <= S(Y)
```

Hàm giờ đến phải xét thời điểm lên chuyến hợp lệ, thời gian chờ và điều kiện sử dụng tuyến. Nếu phương tiện có giới hạn chỗ, có chuyến trên biểu đồ chưa có nghĩa là người học chắc chắn được lên; cần quy tắc bảo đảm chỗ hoặc một phương án khác được chấp nhận. Một tuyến chưa được xác nhận khả dụng không được coi là hành trình bảo đảm.

**Không có tuyến hợp lệ** và **chưa có dữ liệu tuyến** là hai trạng thái khác nhau. Trạng thái thứ nhất nói phương án đã xét không đáp ứng được. Trạng thái thứ hai nói hệ thống chưa đủ căn cứ kết luận. Cả hai đều không được ngầm chuyển thành thời gian di chuyển bằng 0.

## 4. Dữ liệu phục vụ phân tích

### 4.1. Điểm học, tuyến và hiệu lực

| Nhóm dữ liệu | Trường quan trọng | Vì sao cần |
|---|---|---|
| Địa điểm | Cơ sở đào tạo, cơ sở học, tòa nhà/phòng hoặc điểm quy chiếu | Phân biệt hai phòng cùng cơ sở với hai cơ sở khác nhau |
| Tuyến có hướng | Điểm xuất phát, điểm đến, phương thức, thời lượng hoặc bảng chuyến | A → B có thể khác B → A |
| Khung áp dụng | Ngày, khung giờ, lịch phục vụ, ngày ngoại lệ | Tuyến buổi sáng có thể khác buổi chiều; ngày nghỉ có thể không phục vụ |
| Phạm vi thời lượng | Cổng–cổng hay phòng–phòng, có bao gồm chờ không | Ngăn cộng thiếu hoặc cộng trùng |
| Điều kiện sử dụng | Đối tượng được đi, xác nhận chỗ nếu cần, lối tiếp cận được phép | Không dùng một tuyến mà người đang kiểm tra không thể sử dụng |
| Nguồn dữ liệu | Đơn vị cung cấp, người xác nhận, ngày cập nhật | Phục vụ kiểm chứng và xử lý dữ liệu quá hạn |
| Phiên bản | Mã tuyến, số phiên bản, từ ngày/đến ngày hiệu lực | Giải thích kết luận tại thời điểm đã xếp lịch hoặc đăng ký |

Không buộc ma trận phải đối xứng. Cũng không suy rằng thời gian giữa hai cơ sở trong cùng thành phố là giống nhau cho mọi người hoặc mọi khung giờ. Khi cơ sở đào tạo dùng một chuẩn chung cho người học, đó phải là lựa chọn được phê duyệt, không phải giả định về việc mọi sinh viên đều có phương tiện cá nhân.

Các điều chỉnh hỗ trợ di chuyển nên được dùng theo phạm vi người được phép xử lý. Kết quả xếp lịch chỉ cần thể hiện yêu cầu thời gian hoặc tuyến phù hợp, không cần công khai lý do cá nhân nhạy cảm cho cả lớp.

### 4.2. Dữ liệu buổi học và sự tham dự

Một buổi cần có mã ổn định, lớp học phần, thành phần học, ngày thực tế, giờ bắt đầu/kết thúc, địa điểm, hình thức học và phiên bản lịch. Dữ liệu tham dự phải xác định ai bắt buộc có mặt, thuộc nhóm nào và có ngoại lệ đã được duyệt hay không.

Không chỉ kiểm tra mẫu “hàng tuần”. Cần triển khai mẫu ra những ngày thực tế trong phạm vi kỳ học, rồi áp dụng các ngoại lệ như tuần học khác cơ sở, học bù, nghỉ lễ hoặc đổi phòng. Nếu chỉ tuần 7 chuyển sang B thì kết quả phải chỉ ra đúng tuần 7 bị ảnh hưởng, không tuyên bố cả kỳ đều không khả thi.

### 4.3. Gắn chính sách với cơ sở đào tạo

Ví dụ chính sách giả lập `AP-LICH-2027.1` của An Phú, áp dụng cho lịch từ 01/08/2027 đến 31/01/2028:

| Quy tắc giả lập | Nội dung |
|---|---|
| `AP-TR-01` | Người học và giảng viên phải hoàn tất chuyển tiếp trước giờ bắt đầu nghĩa vụ tiếp theo |
| `AP-TR-02` | Dùng tuyến đưa đón được trường xác nhận hoặc phương án thay thế đã được duyệt; không mặc định dùng xe riêng |
| `AP-TR-03` | Thiếu thời gian chuyển tiếp là lỗi chặn khi xác nhận đăng ký và công bố lịch |
| `AP-TR-04` | Thiếu dữ liệu bắt buộc chuyển hồ sơ sang chờ xác minh; không tự kết luận đạt |
| `AP-TR-05` | Bằng đúng ngưỡng tối thiểu được coi là đạt; nhỏ hơn ngưỡng khuyến nghị có thể cảnh báo mềm |
| `AP-TR-06` | Đổi địa điểm hoặc giờ phải kiểm tra lại các nghĩa vụ bị ảnh hưởng, kể cả lớp đã có sinh viên đăng ký |

Mã chương trình `CNTT-K2027-v1` và mã chính sách `AP-LICH-2027.1` có mục đích khác nhau. Chương trình trả lời sinh viên khóa này học những gì và theo điều kiện nào. Chính sách xếp lịch trả lời chuyển tiếp nào được chấp nhận. Cần lưu cả hai tham chiếu khi một quyết định đăng ký phụ thuộc vào cả hai.

Khi trường ban hành phiên bản mới, phải xác định áp dụng theo ngày diễn ra buổi học, kỳ học hay nhóm khóa. Không tự thay kết luận lịch sử bằng phiên bản mới nhất. Nếu chính sách thay đổi giữa kỳ, cần có quy tắc chuyển tiếp và danh sách lịch phải đánh giá lại.

## 5. Ví dụ tính toán có thể tự kiểm tra

### 5.1. Ma trận giả lập trong một khung giờ

Trong ngày D thuộc phạm vi chính sách trên, dữ liệu An Phú xác nhận cho khung chuyển tiếp đang xét:

| Hướng | Rời phòng | Di chuyển cổng–cổng | Vào phòng | Dự phòng | Tổng tối thiểu |
|---|---:|---:|---:|---:|---:|
| A → B | 5 phút | 25 phút | 5 phút | 5 phút | 40 phút |
| B → A | 5 phút | 35 phút | 5 phút | 5 phút | 50 phút |
| A → C | 5 phút | 10 phút | 5 phút | 5 phút | 25 phút |
| A → A, hai phòng trong ví dụ | 0 phút | 8 phút nội bộ | 0 phút | 2 phút | 10 phút |

Các dòng này đã xác định rõ phần được cộng và phạm vi phòng tương ứng. Không dùng dòng A → A cho mọi cặp phòng trong cơ sở A nếu có khoảng cách hoặc lối đi khác nhau. Dòng A → B chỉ áp dụng khi phương án cổng–cổng 25 phút thực sự khả dụng trong khung giờ đang xét.

Giả sử `CSDL-01` có buổi bắt buộc tại A từ 09:00 đến 10:30. Sinh viên muốn đăng ký một lớp học phần khác có buổi bắt buộc cùng ngày:

| Lựa chọn | Bắt đầu | Điểm đến | Khoảng trống | Yêu cầu | Kết luận chuyển tiếp |
|---|---:|---|---:|---:|---|
| `WEB-01` | 11:00 | B | 30 phút | 40 phút | Không đạt, thiếu 10 phút |
| `WEB-02` | 11:10 | B | 40 phút | 40 phút | Đạt đúng ngưỡng tối thiểu |
| `WEB-03` | 11:00 | C | 30 phút | 25 phút | Đạt, dư 5 phút |

Kết luận này chỉ nói về chuyển tiếp sau `CSDL-01`. Trước khi xác nhận `WEB-02`, vẫn phải kiểm tra buổi khác của lớp, chiều di chuyển tiếp theo, điều kiện đăng ký và chỗ còn lại. Không được rút gọn “đạt chuyển tiếp” thành “đủ điều kiện đăng ký”.

### 5.2. Trường hợp lỡ chuyến

Ở một ngày ngoại lệ, An Phú chỉ chấp nhận xe đưa đón trên tuyến A → B. Lịch xe có chuyến lúc 10:35 và 11:05, chạy 25 phút. Quy định tuyến yêu cầu có mặt tại điểm đón trước giờ xe chạy 2 phút. Buổi X kết thúc 10:30; ra điểm đón mất 5 phút.

- Sinh viên tới điểm đón lúc 10:35, sau hạn lên chuyến 10:35 là 10:33, nên không được tính là bắt kịp chuyến đó.
- Chuyến hợp lệ tiếp theo khởi hành 11:05, đến B lúc 11:30.
- Cộng 5 phút vào phòng và 5 phút dự phòng, thời điểm hoàn tất là 11:40.
- Nếu buổi Y bắt đầu 11:10 thì thiếu 30 phút, dù phép cộng thời lượng cố định ở ví dụ trước cho kết quả 40 phút.

Đây là một nhánh dữ liệu độc lập với bảng tuyến thông thường. Không cộng thêm thời gian chờ vào bảng thông thường rồi dùng cho mọi ngày. Phải chọn đúng phiên bản tuyến và ngày ngoại lệ trước khi tính.

### 5.3. Kiểm tra cả chuỗi, không chỉ một cặp lớp đẹp nhất

Giả sử sinh viên có nghĩa vụ trước và sau lớp sắp đăng ký. Cần kiểm tra khả năng đến lớp mới lẫn rời lớp mới để tới nghĩa vụ kế tiếp. Không chỉ so lớp mới với lớp ngay trước theo thứ tự hiển thị của giao diện.

Với một chuỗi nghĩa vụ không giao nhau, địa điểm cố định và mỗi chuyển tiếp được tính đúng theo thời điểm thực tế, kiểm tra lần lượt các cặp kế tiếp trong chuỗi là cách chứng minh hành trình liên tục. Nhưng không được dùng cách này như một giả định bao quát khi còn buổi giao nhau, nhóm học chưa được chốt, thời gian bất định hoặc lựa chọn tuyến chưa xác định. Trước hết phải giải quyết việc một người có thực sự tham dự các buổi đó và chuỗi đó có hợp lệ hay không.

### 5.4. Sản phẩm mẫu: từ yêu cầu đăng ký đến quyết định có căn cứ

**Đầu vào giả lập:** ngày D là 20/09/2027, kỳ `HK1-2027`, tại An Phú. `SV-028` theo chương trình `CNTT-K2027-v1`, đủ tiên quyết và tải học tập. Sinh viên chỉ có buổi `CSDL-01` 09:00–10:30 tại A trong ngày D; không có nghĩa vụ tiếp theo sau buổi Web. Chính sách là `AP-LICH-2027.1`, tuyến cố định A → B cần 40 phút theo mục 5.1 và đã được xác nhận khả dụng. Các buổi khác trong kỳ và các điều kiện đăng ký còn lại đã được kiểm tra đạt cho cả hai lựa chọn dưới đây; ngày D là chuyển tiếp quyết định kết quả minh họa.

Sinh viên gửi yêu cầu `YC-028-A` cho `WEB-01`, 11:00–12:00 tại B. Lớp còn một chỗ nhưng khoảng nghỉ chỉ 30 phút. Sau khi nhận thông báo không đạt, sinh viên chủ động gửi yêu cầu mới `YC-028-B` cho `WEB-02`, 11:10–12:00 tại B. Đây là hai yêu cầu khác nhau; không tự thay lớp trong yêu cầu thứ nhất. Ở bước chốt yêu cầu thứ hai, giả định vẫn còn một chỗ và toàn bộ dữ liệu được kiểm tra chưa thay đổi.

**Sản phẩm đầu ra: hồ sơ quyết định đăng ký.** Các mã phiên bản trong bảng là mã minh họa của ca này, không phải dữ liệu tuyến mới thay thế mục 5.1.

| Thành phần hồ sơ | `YC-028-A` | `YC-028-B` |
|---|---|---|
| Phạm vi | `SV-028`, An Phú, `HK1-2027`, `CNTT-K2027-v1` | Cùng người học, cơ sở đào tạo, kỳ và chương trình |
| Lớp được yêu cầu | `WEB-01` | `WEB-02` |
| Chuyển tiếp ngày D | CSDL tại A 10:30 → Web tại B 11:00 | CSDL tại A 10:30 → Web tại B 11:10 |
| Khoảng có sẵn / mức cần / chênh lệch | 30 / 40 / thiếu 10 phút | 40 / 40 / dư 0 phút |
| Kết quả di chuyển | `INSUFFICIENT_TRANSFER_TIME` | `TRANSFER_OK` |
| Căn cứ kiểm tra | `AP-LICH-2027.1`, tuyến `AB-v1`, lịch sinh viên `SV028-v3`, lịch lớp `WEB01-v1` | Cùng chính sách và tuyến, lịch sinh viên `SV028-v3`, lịch lớp `WEB02-v1` |
| Quyết định tổng thể | Từ chối xác nhận yêu cầu; không tạo đăng ký đã xác nhận, không chiếm suất | Xác nhận lần đăng ký mới `DK-028-B` khi chốt lại mọi điều kiện vẫn đạt; cập nhật lịch sinh viên thành `SV028-v4` |
| Tác động lịch / chỗ | Giữ nguyên CSDL và sức chứa Web | Thêm nghĩa vụ Web tại B; số chỗ còn lại của `WEB-02` từ 1 thành 0 |
| Giải thích gửi sinh viên | Thiếu 10 phút di chuyển; có thể gửi yêu cầu khác để kiểm tra | Đã xác nhận lớp `WEB-02`; bằng ngưỡng tối thiểu là đạt theo chính sách giả lập |

Hồ sơ thực tế còn ghi thời điểm kiểm tra và chốt, người hoặc tiến trình quyết định, mã buổi học thực tế, nhóm thành phần, kết quả các ngày khác và tham chiếu kết quả tiên quyết/tải học tập. Người dùng chỉ xem phần lịch và kết quả thuộc phạm vi được phép.

**Điểm phân tích thiết kế:**

1. Tách kết quả chuyển tiếp khỏi quyết định đăng ký: yêu cầu đầu không được nhận chỗ dù còn suất; yêu cầu sau chỉ được chốt khi các ràng buộc còn lại cũng đạt.
2. Tách yêu cầu chọn lớp khỏi lần đăng ký đã xác nhận: từ chối `YC-028-A` không được hủy `CSDL-01`, và không tự đổi lựa chọn của sinh viên sang `WEB-02`.
3. Lưu phiên bản đầu vào và đầu ra: lịch `SV028-v3` giải thích quyết định, còn `SV028-v4` là lịch sau xác nhận. Không ghi đè chứng cứ cũ bằng lịch hiện tại.
4. Chấp nhận bằng ngưỡng 40 phút vì chính sách cho phép, không vì có thể bỏ 5 phút dự phòng. Muốn thêm ngưỡng cảnh báo mềm phải định nghĩa riêng, không tùy tiện đổi lỗi chặn.

**Nhánh biên lúc chốt:** nếu sinh viên vừa nhận thêm `TKHT-01` 12:30–14:00 tại A thì phải kiểm tra lại `YC-028-B`: B → A chỉ có 30 phút nhưng cần 50 phút, thiếu 20 phút. Kết quả xem trước không còn đủ hiệu lực; không xác nhận Web hoặc tự xóa TKHT để hợp thức hóa lịch. Nếu lịch vẫn đạt nhưng suất cuối đã được người khác nhận, trả kết quả không còn chỗ hoặc cho phép vào danh sách chờ theo lựa chọn và chính sách, không thông báo đăng ký thành công.

**Tiêu chí chấp nhận kiểm chứng được:**

| Given — dữ kiện | When — thao tác | Then — kết quả cần quan sát |
|---|---|---|
| Lịch gốc `SV028-v3`, Web bắt đầu 11:00 tại B | Xét `YC-028-A` | Báo thiếu 10 phút, không tăng số đăng ký đã xác nhận |
| Lịch gốc, Web bắt đầu 11:10, còn một chỗ và các điều kiện khác đạt | Chốt `YC-028-B` trên dữ liệu không đổi | Tạo đúng một lần đăng ký, lưu căn cứ và cập nhật lịch/sức chứa nhất quán |
| Có TKHT tại A 12:30 được xác nhận trước khi chốt Web | Kiểm tra lại yêu cầu Web | Báo chiều về thiếu 20 phút; không lấy kết quả đạt chiều đi làm kết luận toàn lịch |

## 6. Đưa ràng buộc vào các quy trình đào tạo

### 6.1. Khi mở lớp và xây dựng lịch

Đơn vị đào tạo xác định các lớp bắt buộc cùng tham dự, giảng viên và cơ sở phục vụ. Phương án lịch phải kiểm tra cả trùng giờ, phòng, sức chứa và di chuyển. Nếu chưa có danh sách đăng ký, kiểm tra theo nhóm chương trình/khóa đã được xác nhận là cần học cùng, đồng thời ghi rõ giới hạn của kết quả đối với lớp tự chọn hoặc người học khác khóa.

Một phương án giảm quãng đường trung bình nhưng làm một nhóm bắt buộc không thể tới lớp vẫn không đạt ràng buộc cứng. Sau khi thỏa điều kiện bắt buộc, trường mới có thể tối ưu các mục tiêu mềm như giảm số lần đổi cơ sở trong ngày, tăng thời gian nghỉ hoặc ưu tiên học cùng cơ sở.

Không chữa xung đột bằng cách tự ý giảm thời lượng buổi học, coi sinh viên được phép đến muộn hoặc cho phép bỏ phần đầu buổi. Các thay đổi đó ảnh hưởng nghĩa vụ học tập và phải được phê duyệt theo chính sách riêng.

### 6.2. Khi sinh viên đăng ký học phần

Luồng kiểm tra nên phân biệt các quyết định:

1. Xác định sinh viên, khóa và phiên bản chương trình áp dụng; xác định kỳ học, lớp học phần và nhóm thành phần đang chọn.
2. Kiểm tra điều kiện tiên quyết, kết quả đã công nhận, giới hạn học tập và các điều kiện học vụ theo đúng chính sách trường.
3. Lấy các buổi bắt buộc của lớp mới cùng lịch đã xác nhận của sinh viên; áp dụng ngoại lệ và phiên bản lịch hiện hành.
4. Kiểm tra trùng giờ và khả thi di chuyển ở tất cả ngày bị ảnh hưởng, gồm cả trước và sau buổi mới.
5. Kiểm tra sức chứa và các quy tắc ưu tiên; chỉ xác nhận khi mọi điều kiện cần đều đạt trên dữ liệu còn hiệu lực.
6. Lưu kết quả, phiên bản dữ liệu và thông báo rõ lý do nếu không thể xác nhận.

Học lại không tự động miễn điều kiện di chuyển. Công nhận tín chỉ có thể làm thay đổi học phần sinh viên cần đăng ký hoặc điều kiện tiên quyết, nhưng không tự xóa một lần đăng ký đang hiệu lực và các nghĩa vụ lịch của lần đó. Cần thực hiện thay đổi trạng thái đăng ký theo quy trình được duyệt rồi mới tính lại lịch.

Sơ đồ dưới đây mô tả quyết định nghiệp vụ, không quy định công nghệ triển khai. Nhánh kiểm tra lại không được tự bỏ qua giới hạn sức chứa hoặc thay lựa chọn lớp của sinh viên.

```mermaid
flowchart TD
    A["Xác định người học, chương trình, kỳ và chính sách"] --> B["Lấy buổi thực tế và nghĩa vụ đang hiệu lực"]
    B --> C{"Các khoảng bắt buộc có giao nhau?"}
    C -->|Có| D["Chặn vì trùng giờ"]
    C -->|Không| E["Chọn tuyến có hướng đúng ngày và điều kiện sử dụng"]
    E --> F{"Đủ dữ liệu tuyến hợp lệ?"}
    F -->|Chưa đủ| G["Chờ xác minh, không kết luận đạt"]
    F -->|Đủ| H["Tính mọi chuyển tiếp đến và rời buổi mới"]
    H --> I{"Tất cả chuyển tiếp đều khả thi?"}
    I -->|Không| J["Chặn và giải thích chuyển tiếp không đạt"]
    I -->|Có| K["Kiểm tra lại điều kiện học vụ, chỗ và phiên bản lúc chốt"]
    K --> L{"Đủ điều kiện và dữ liệu còn hiệu lực?"}
    L -->|Đã thay đổi| B
    L -->|Không đủ điều kiện| M["Không xác nhận, nêu lý do"]
    L -->|Có| N["Xác nhận nhất quán và lưu căn cứ"]
```

Nếu dữ liệu đầy đủ cho thấy không tồn tại tuyến hợp lệ, kết luận `NO_FEASIBLE_ROUTE` là lỗi chặn; không nhầm với nhánh chờ xác minh do thiếu dữ liệu ở sơ đồ.

### 6.3. Tranh suất cuối và tính nhất quán

Hai sinh viên cùng thấy một chỗ trống cuối. Người thứ nhất đạt di chuyển, người thứ hai không đạt. Hệ thống không được giữ suất xác nhận cho người thứ hai chỉ vì họ bấm sớm hơn nếu chính sách yêu cầu mọi điều kiện phải đạt trước khi nhận chỗ.

Ngay cả khi cả hai đều đạt, kết quả xem trước không phải cam kết chỗ. Khi xác nhận, phải kiểm tra lại số chỗ và bảo đảm chỉ một người được nhận suất cuối. Tương tự, nếu sinh viên đồng thời đăng ký hai lớp ở hai thao tác khác nhau, mỗi lớp có thể hợp lệ với lịch cũ nhưng hai lớp mới không hợp lệ với nhau. Việc chốt phải dựa trên lịch đã cập nhật, không để hai lần kiểm tra độc lập cùng vượt qua bằng dữ liệu cũ.

Kết quả kiểm tra cần có dấu phiên bản lịch sinh viên, lịch lớp, tuyến và chính sách. Nếu một đầu vào liên quan thay đổi trước khi xác nhận, tính lại hoặc trả trạng thái cần kiểm tra lại. Tránh báo “đã đăng ký” rồi mới phát hiện lịch không thể thực hiện.

### 6.4. Danh sách chờ

Vào danh sách chờ không có nghĩa là đã được phân chỗ và bắt buộc tham dự. Các lớp đang chờ không nên mặc nhiên chặn lịch như các lớp đã xác nhận, trừ khi trường có quy định giữ chỗ cụ thể và đã thông báo rõ.

Khi một suất được giải phóng, phải đánh giá lại người đứng chờ trên lịch hiện tại. Trong thời gian chờ, người đó có thể đã nhận lớp khác, tuyến xe đã đổi hoặc buổi thực hành đã chuyển cơ sở. Thứ tự chờ không chứng minh rằng điều kiện vẫn còn đạt.

Nếu người đầu danh sách không còn đủ thời gian di chuyển, cách xử lý phải theo chính sách đã công bố: tạm dừng để họ lựa chọn trong thời hạn quy định, chuyển trạng thái không đủ điều kiện hay xét người kế tiếp. Không tự ý xóa đăng ký khác của sinh viên để giải phóng lịch và cũng không tự bỏ qua họ mà không có quy tắc.

### 6.5. Đổi giờ, phòng hoặc cơ sở sau khi đã đăng ký

Một thay đổi chỉ 10 phút hoặc một lần chuyển phòng sang cơ sở khác có thể làm lịch trước đây hợp lệ trở thành không khả thi. Cần:

- Xác định những buổi, sinh viên và giảng viên thực sự bị ảnh hưởng.
- Tính lại các chuyển tiếp trước và sau buổi thay đổi theo ngày thực tế.
- Đánh giá phương án thay thế: đổi giờ, phòng khác, lớp khác còn chỗ hoặc phương án học đã được phê duyệt.
- Trình đúng cấp có thẩm quyền nếu xuất hiện lỗi chặn; không công bố phương án chưa xử lý rồi mặc nhiên yêu cầu người học tự xoay xở.
- Khi quyết định được duyệt, cập nhật lịch, lưu lý do và gửi thông tin tới đúng người bị ảnh hưởng.

Một bản thay đổi đang ở trạng thái nháp không nên âm thầm thay thế lịch chính thức trong màn hình sinh viên. Kết quả phân tích tác động phải nêu rõ đang kiểm tra lịch hiện hành hay phương án dự kiến.

### 6.6. Lịch thi, thi lại và phúc khảo

Lần thi có buổi thi, địa điểm, giờ phải có mặt và quy tắc riêng. Nếu chính sách yêu cầu tới trước giờ làm bài, phải dùng hạn có mặt đó khi kiểm tra chuyển tiếp. Tránh dùng giờ bắt đầu làm bài rồi bỏ sót nghĩa vụ vào phòng trước giờ.

Nếu lịch học và lịch thi cùng có thể xảy ra trong một ngày, cần xác định chính sách xử lý giữa hai loại nghĩa vụ. Không chỉ kiểm tra “thi với thi” rồi bỏ qua lớp học bắt buộc cùng ngày. Thời gian chuẩn bị cho thi khác lớp học là dữ liệu chính sách, không phải một giá trị chung áp cho mọi loại buổi.

Phúc khảo thông thường là một quy trình xem lại kết quả, không mặc nhiên tạo buổi thi mới. Chỉ khi có hoạt động bắt buộc với giờ và địa điểm xác định mới đưa hoạt động đó vào lịch cần kiểm tra. Nếu quyết định sau phúc khảo dẫn đến thay đổi lần thi hoặc nghĩa vụ học lại, cập nhật đúng thực thể liên quan và kiểm tra lại từ thay đổi đã có hiệu lực.

## 7. Kết quả kiểm tra phải giải thích được

Một kết quả hữu ích không chỉ là cờ đúng/sai:

| Trường kết quả | Ví dụ |
|---|---|
| Đối tượng | Sinh viên `SV-027`, theo phạm vi được phép xem |
| Nguồn và đích | Buổi `CSDL-01-B04` tại A → buổi `WEB-01-B04` tại B |
| Ngày thực tế | Ngày D, không chỉ ghi “tuần thứ 4” |
| Kết quả | `INSUFFICIENT_TRANSFER_TIME` |
| Khoảng có sẵn | 30 phút |
| Mức cần thiết | 40 phút |
| Mức thiếu | 10 phút |
| Căn cứ | `AP-LICH-2027.1`, tuyến A → B đúng phiên bản và khung giờ |
| Phạm vi hiệu lực | Hợp lệ với phiên bản lịch đã kiểm tra; thay lịch phải tính lại |
| Hướng xử lý | Chọn lớp ở C hoặc lớp bắt đầu muộn hơn nếu còn chỗ và đủ điều kiện khác |

Các mã nên tách biệt về ý nghĩa:

- `TIME_OVERLAP`: nghĩa vụ bị giao nhau về thời gian.
- `INSUFFICIENT_TRANSFER_TIME`: không giao nhau nhưng thiếu thời gian chuyển tiếp.
- `NO_FEASIBLE_ROUTE`: không tìm được hành trình hợp lệ trong dữ liệu và phạm vi đã kiểm tra.
- `TRANSFER_DATA_MISSING`: thiếu dữ liệu bắt buộc để kết luận.
- `TRANSFER_OK`: đạt ràng buộc chuyển tiếp, không thay cho quyết định đăng ký tổng thể.
- `TRANSFER_OK_WITH_WARNING`: đạt ràng buộc cứng nhưng không đạt một khuyến nghị mềm đã định nghĩa.

Thông báo cho sinh viên có thể viết: “Buổi Cơ sở dữ liệu kết thúc 10:30 tại A. Buổi Web bắt đầu 11:00 tại B. Theo chính sách đang áp dụng, bạn cần ít nhất 40 phút để chuyển tiếp, nhưng hiện chỉ có 30 phút. Bạn có thể chọn một lớp khác để kiểm tra lại.” Chỉ gợi ý “lớp khác còn chỗ” khi đã xác minh sức chứa hiện tại; không hứa giữ chỗ từ một kết quả tư vấn.

## 8. Các tình huống biên và quyết định cần làm rõ

| Tình huống | Câu hỏi hoặc xử lý đúng |
|---|---|
| Hai buổi sát nhau cùng phòng | Thời gian chuyển tiếp có thật sự bằng 0 theo chính sách không? Có yêu cầu chuẩn bị khác không? |
| Hai buổi cùng cơ sở nhưng khác tòa | Dùng thời gian nội bộ, không tự coi là không di chuyển |
| A → B đủ, B → A thiếu | Giữ tính có hướng; không lấy một kết quả đại diện cho cả hai chiều |
| Chỉ một tuần chuyển cơ sở | Kiểm tra và báo đúng ngày ngoại lệ, không chỉ dùng lịch lặp mặc định |
| Buổi học bị hủy chính thức | Loại nghĩa vụ đã hủy khỏi chuỗi đúng ngày; không xóa cả lớp học phần |
| Rút lớp chưa hoàn tất | Xác định trạng thái nào còn tạo nghĩa vụ; không coi yêu cầu rút là đã rút |
| Học lại ở khóa khác | Dùng chương trình áp dụng cho người học và lịch lớp mới thực tế |
| Kết quả công nhận tín chỉ đang chờ | Không tự dùng như quyết định đã có hiệu lực để bỏ nghĩa vụ học |
| Tuyến ngừng phục vụ một ngày | Vô hiệu đúng ngày, đánh giá lại các chuyển tiếp bị ảnh hưởng |
| Thời gian tuyến tăng giữa kỳ | Xác định ngày hiệu lực và quy tắc chuyển tiếp, không sửa đè chứng cứ cũ |
| Tuyến xe có chỗ nhưng chưa bảo đảm | Cần quy tắc xác nhận khả dụng; không dùng tuyến giả định để phê duyệt chắc chắn |
| Có đề nghị ngoại lệ | Ai được duyệt, duyệt nội dung gì và áp dụng đến khi nào? Ngoại lệ không biến hành trình bất khả thi thành khả thi |

Các câu hỏi chính sách phải chốt trước khi đặc tả: loại nghĩa vụ nào được kiểm tra chung, phương án di chuyển nào được chấp nhận, ngưỡng cứng và ngưỡng khuyến nghị, cách xử lý thiếu dữ liệu, thẩm quyền đổi lịch và nghĩa vụ thông báo. Không gom tất cả vào một tùy chọn “cho phép bỏ qua cảnh báo”.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cho đăng ký vì hai buổi không giao nhau | Đồng nhất trùng giờ với khả thi; người học vẫn có thể thiếu thời gian sang cơ sở khác | Sai: 10:30 → 11:00 luôn đạt. Đúng: tính khoảng 30 phút và so với yêu cầu 40 phút, chặn vì thiếu 10 phút |
| Lấy A → B làm đại diện cho B → A | Ép ma trận đối xứng, bỏ qua tuyến và khung giờ khác nhau; chiều về có thể bị bỏ sót | Lưu và chọn hai tuyến có hướng riêng; với ví dụ dùng 40 phút chiều đi, 50 phút chiều về |
| Cộng thời gian từ phòng ra cổng vào tuyến đã là phòng–phòng | Không lưu phạm vi đo, dẫn đến chặn nhầm do cộng trùng hoặc cho qua do cộng thiếu | Ghi rõ phạm vi tuyến; chỉ cộng những thành phần chưa nằm trong số liệu, kiểm bằng một phép tính mẫu có giải thích |
| Dùng 25 phút chạy xe dù sinh viên đã lỡ chuyến | Bỏ hạn có mặt tại điểm đón và thời gian chờ; giờ đến dự đoán sớm hơn thực tế | Tính giờ sẵn sàng, chọn chuyến đáp ứng hạn lên xe, rồi cộng vào phòng và dự phòng như mục 5.2 |
| Dùng cơ sở mặc định của học phần hoặc mẫu tuần cho cả kỳ | Nhầm học phần với buổi của lớp học phần; tuần đổi cơ sở, buổi bù hoặc lần thi bị kiểm sai | Triển khai buổi theo ngày, nhóm được phân và ngoại lệ có hiệu lực; lần học lại/lần thi dùng lịch mới của chính lần đó |
| Coi thiếu dữ liệu C → A là thời gian 0 | Nhầm chưa biết với không cần di chuyển; một lịch không được chứng minh vẫn được xác nhận | Trả `TRANSFER_DATA_MISSING`, chờ xác minh theo chính sách; không đảo A → C và không tự lấy thời gian trung bình |
| Tự động nhận suất cuối cho người chờ dựa trên kết quả cũ | Lịch, tuyến hoặc sức chứa đã đổi; có thể nhận hai lớp không tương thích hoặc cấp dư chỗ | Kiểm tra lại khi chốt trên phiên bản hiện hành, bảo vệ lịch/sức chứa nhất quán; nếu không đạt thì xử lý hàng chờ theo quy tắc đã công bố |

## Bài thực hành

Các bài dưới đây là tình huống giả lập **độc lập**, không cộng dữ liệu của bài trước sang bài sau. Dùng cách chấp nhận bằng ngưỡng và chờ xác minh khi thiếu dữ liệu của `AP-LICH-2027.1`; mỗi bài tự nêu lịch, tuyến và yêu cầu đầu ra.

### Bài 1. Tính khoảng nghỉ và kiểm tra bằng ngưỡng

Trong một ngày thuộc hiệu lực chính sách, sinh viên chỉ có buổi X tại A kết thúc 09:45. Buổi Y tại B bắt đầu 10:20. Tuyến đã được xác nhận khả dụng: rời phòng 5 phút, cổng–cổng 25 phút, vào phòng 5 phút, dự phòng 5 phút. Không có nghĩa vụ sau Y và các điều kiện khác đều đạt.

Yêu cầu: lập một dòng kết quả gồm khoảng có sẵn, tổng cần, mức thiếu/dư và kết luận chuyển tiếp. Tính lại nếu Y bắt đầu 10:25, đồng thời nêu vì sao vẫn không được dùng kết quả chuyển tiếp làm cam kết giữ chỗ.

### Bài 2. Xử lý lỡ chuyến và hạn lên xe

Buổi X tại A kết thúc 13:00; ra điểm đón mất 4 phút. Xe A → B khởi hành 13:05 và 13:30, chạy 20 phút. Phải có mặt tại điểm đón trước giờ xe chạy ít nhất 2 phút. Từ điểm xuống tới phòng Y mất 6 phút, dự phòng 4 phút. Chỉ tuyến xe này được chấp nhận và chỗ trên chuyến hợp lệ đã được bảo đảm. Y bắt đầu 13:55, không có nghĩa vụ khác.

Yêu cầu: xuất bảng gồm giờ sẵn sàng, chuyến đầu có bắt được không, chuyến được chọn, giờ hoàn tất chuyển tiếp và số phút thiếu/dư. Nêu quyết định theo chính sách, không tự cho phép bỏ thời gian dự phòng.

### Bài 3. Ngoại lệ theo ngày và dữ liệu chưa đủ

Sinh viên có X 08:00–09:00 tại A và Z 11:40–12:30 tại A vào cả hai ngày D1, D2 thuộc hiệu lực chính sách. Lớp Y đang chọn có buổi 10:00–11:00 tại B vào D1 nhưng học bù tại C vào D2. Các tuyến cố định đã xác nhận khả dụng gồm A → B 40 phút, B → A 50 phút và A → C 25 phút; chưa có dữ liệu C → A. Các thời lượng là tổng phòng–phòng, không cộng thêm thành phần. Các điều kiện học vụ và sức chứa đều đạt.

Yêu cầu: lập bảng cho từng ngày với hai chuyển tiếp, mức thiếu/dư nếu tính được và trạng thái kiểm tra. Kết luận có được xác nhận toàn lớp Y không; chỉ rõ phần phải xác minh và lý do không lấy thời gian trung bình hai ngày.

### Bài 4. Tổng hợp xét danh sách chờ và bảo vệ quyết định

Tiếp tục dùng An Phú và chính sách giả lập `AP-LICH-2027.1`. Các dữ kiện dưới đây độc lập với ví dụ xe theo chuyến ở mục 5.2; dùng bảng thời gian cố định ở mục 5.1, với tuyến đã được xác nhận khả dụng vào ngày D.

Sinh viên `SV-027` thuộc khóa có chương trình `CNTT-K2027-v1`. Sinh viên đã đủ điều kiện tiên quyết cho các học phần trong bài, không bị chặn bởi tải học tập. Lịch hiện tại trong ngày D gồm:

| Nghĩa vụ | Giờ | Cơ sở | Trạng thái |
|---|---|---|---|
| Buổi của `CSDL-01` | 09:00–10:30 | A | Đăng ký đã xác nhận |
| Buổi của `TKHT-01` | 12:30–14:00 | A | Đăng ký đã xác nhận |

Sinh viên đang chờ `WEB-02`, có buổi 11:10–12:00 tại B trong cùng ngày. Lớp vừa trống một chỗ. Người quản lý đề nghị tự động đưa `SV-027` từ danh sách chờ vào lớp vì buổi trước kết thúc 10:30 và A → B chỉ cần 40 phút.

Sau đó có phương án đổi `WEB-02` sang 11:10–11:40 tại B. Đề bài chỉ dùng phương án rút ngắn này để tính lại chuyển tiếp, không mặc định rằng việc giảm thời lượng giảng dạy đã được phê duyệt. Một phương án khác giữ nguyên giờ 11:10–12:00 nhưng đổi sang C; dữ liệu C → A chưa được cung cấp.

Hãy trả lời:

1. Có được xác nhận ngay suất từ danh sách chờ theo lịch ban đầu không? Nêu từng chiều chuyển tiếp và số phút thiếu hoặc dư.
2. Phương án kết thúc lúc 11:40 có đạt điều kiện chuyển tiếp không? Điều gì vẫn phải kiểm tra trước khi dùng phương án đó?
3. Có thể kết luận phương án tại C là đạt chỉ từ dữ liệu A → C không?
4. Nếu sinh viên đồng thời xác nhận một lớp khác trong lúc được xét lên danh sách chính thức, hệ thống phải bảo vệ điều gì?
5. Cần lưu tham chiếu nào để giải thích quyết định sau này?

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

| Phương án | Khoảng có sẵn | Tổng cần | Thiếu / dư | Kết luận |
|---|---:|---:|---:|---|
| Y bắt đầu 10:20 | 35 phút | 40 phút | Thiếu 5 phút | Không đạt chuyển tiếp |
| Y bắt đầu 10:25 | 40 phút | 40 phút | Dư 0 phút | Đạt đúng ngưỡng |

Tổng cần là 5 + 25 + 5 + 5 = 40 phút. Chính sách cho phép bằng ngưỡng nên phương án 10:25 đạt; tuy nhiên sức chứa và phiên bản lịch vẫn phải được kiểm tra khi xác nhận, vì một kết quả tính toán không giữ suất cho sinh viên.

### Bài 2

| Nội dung | Kết quả |
|---|---|
| Sẵn sàng tại điểm đón | 13:04 |
| Hạn lên chuyến 13:05 | 13:03, nên đến 13:04 là lỡ chuyến |
| Chuyến hợp lệ | 13:30, đến B 13:50 |
| Hoàn tất vào phòng và dự phòng | 13:50 + 6 + 4 = 14:00 |
| So với giờ Y 13:55 | Thiếu 5 phút; không đạt |

Không xác nhận theo lịch này vì phải dùng chuyến thực sự bắt được. Lấy 20 phút chạy xe hoặc bỏ 4 phút dự phòng sẽ thay sai dữ kiện/chính sách chứ không tạo hành trình hợp lệ.

### Bài 3

| Ngày | Chuyển tiếp X → Y | Chuyển tiếp Y → Z | Trạng thái |
|---|---|---|---|
| D1 | A → B có 60 phút, cần 40, dư 20 | B → A có 40 phút, cần 50, thiếu 10 | `INSUFFICIENT_TRANSFER_TIME` |
| D2 | A → C có 60 phút, cần 25, dư 35 | C → A có 40 phút nhưng chưa biết mức cần | `TRANSFER_DATA_MISSING` ở chiều về |

Chưa được xác nhận toàn lớp: D1 đã có lỗi chặn, còn D2 chưa đủ dữ liệu. Cần xử lý lịch D1 và xác minh tuyến C → A đúng ngày D2 rồi tính lại; dữ liệu D2 có đầy đủ cũng không tự sửa lỗi D1. Không lấy trung bình vì người học phải thực hiện từng hành trình vào từng ngày, không thể dùng số phút dư ngày khác bù cho phút thiếu hôm nay.

### Bài 4

1. **Không được xác nhận lịch ban đầu.** A → B có 40 phút từ 10:30 đến 11:10, đúng ngưỡng 40 phút nên đạt. Nhưng B → A chỉ có 30 phút từ 12:00 đến 12:30, cần 50 phút nên thiếu 20 phút. Một chiều đạt không làm cả lịch đạt. Suất trống và điều kiện tiên quyết đều không giải quyết được xung đột này.
2. **Đạt về chuyển tiếp theo dữ kiện đã cho.** Chiều đầu vẫn đủ 40 phút. Chiều về có 50 phút từ 11:40 đến 12:30, đúng ngưỡng 50 phút. Tuy nhiên, phải có phê duyệt thay đổi thời lượng, kiểm tra nghĩa vụ giảng dạy, lịch của toàn bộ người bị ảnh hưởng và các ràng buộc khác. Không được tự cắt 20 phút học để lấy kết quả đẹp.
3. **Chưa đủ căn cứ kết luận toàn lịch.** A → C có 40 phút, cần 25 phút, dư 15 phút. Dữ liệu C → A chưa có, trong khi chiều sau chỉ còn 30 phút. Không dùng A → C làm C → A hoặc tự điền 25 phút. Theo chính sách giả lập, chuyển sang chờ xác minh.
4. **Bảo vệ tính nhất quán của lần xác nhận.** Đánh giá lại lịch sinh viên đã cập nhật, trạng thái lớp chờ, sức chứa và các phiên bản lịch/tuyến có liên quan trước khi chốt. Không xác nhận hai lớp không tương thích vì cả hai cùng đọc lịch cũ; không cấp cùng một suất cuối cho hai người.
5. **Lưu căn cứ có thể truy vết:** chương trình áp dụng, chính sách học vụ/xếp lịch, phiên bản tuyến và lịch từng buổi, nhóm thành phần đã chọn, trạng thái lần đăng ký, thời điểm kiểm tra, kết quả từng chuyển tiếp và quyết định xử lý. Thông tin hiển thị phải theo quyền truy cập, không công khai lịch cá nhân của người khác.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã học phần và cơ sở mặc định chưa đủ để kết luận một sinh viên có thể tới lớp?
2. Hai buổi sát nhau theo khoảng nửa kín có bị coi là trùng giờ không, và vì sao vẫn có thể bị chặn?
3. `NO_FEASIBLE_ROUTE` khác `TRANSFER_DATA_MISSING` ở căn cứ kết luận thế nào?
4. Khi nào một buổi trực tuyến đồng bộ vẫn tạo điểm đến vật lý cần kiểm tra di chuyển?
5. Vì sao công nhận tín chỉ hoặc kết quả phúc khảo không được tự động xóa nghĩa vụ lịch hiện có?
6. Khi chỉ tuyến B → A tăng thời lượng từ một ngày giữa kỳ, cần đánh giá lại phạm vi nào và giữ chứng cứ nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Học phần là đơn vị kiến thức; buổi của lớp học phần mới có giờ, phòng, cơ sở và ngày thực tế. Phải biết cả nhóm thành phần và trạng thái lần đăng ký của sinh viên vì không phải ai cũng dự mọi buổi, và một buổi bù có thể khác cơ sở mặc định.
2. Với quy ước `[bắt đầu, kết thúc)`, buổi sau bắt đầu đúng giờ buổi trước kết thúc không giao nhau. Nhưng khoảng chuyển tiếp bằng 0 chỉ đạt khi mọi yêu cầu rời phòng, di chuyển, vào phòng và chuẩn bị đều bằng 0 theo chính sách, nên không trùng giờ chưa đủ để thông qua.
3. `NO_FEASIBLE_ROUTE` dựa trên dữ liệu đủ trong phạm vi đã xét và không tìm được hành trình hợp lệ; `TRANSFER_DATA_MISSING` là chưa đủ dữ kiện để quyết định. Cần phân biệt để chọn xử lý đổi phương án hay xác minh dữ liệu, dù cả hai đều không được ngầm coi là đạt.
4. Khi người học phải tham dự tại phòng máy hoặc điểm học được chỉ định. Nhãn trực tuyến chỉ mô tả cách truyền tải; nghĩa vụ có mặt tại địa điểm đó vẫn đòi hỏi thời gian di chuyển và chuẩn bị hợp lệ.
5. Công nhận tín chỉ và phúc khảo thay đổi kết quả hoặc điều kiện học vụ theo quyết định có hiệu lực, không trực tiếp thay trạng thái một lần đăng ký hay tự tạo lần thi mới. Chỉ loại nghĩa vụ khi quy trình liên quan đã cập nhật đúng đăng ký/buổi/lần thi; nếu không sẽ bỏ sót lịch vẫn bắt buộc.
6. Xác định các chuyển tiếp thật sự dùng B → A vào ngày và khung hiệu lực mới, gồm lịch đã xác nhận, phương án sắp công bố và người chờ lúc được xét lại. Giữ phiên bản tuyến cũ, ngày hiệu lực, lịch và kết quả kiểm tra cũ để giải thích quyết định trước đây; không đổi đè lịch sử hoặc mặc nhiên áp thời lượng mới cho A → B.

</details>

## Checklist nghiệm thu

- [ ] Mỗi chuyển tiếp truy được tới đúng người tham dự, lần đăng ký hoặc lần thi, nhóm thành phần và buổi thực tế.
- [ ] Phạm vi kiểm tra xác định cơ sở đào tạo, chương trình theo khóa, kỳ và phiên bản chính sách có hiệu lực.
- [ ] Lịch đã triển khai theo ngày và áp dụng buổi bù, hủy, đổi phòng/cơ sở, không chỉ dùng mẫu tuần.
- [ ] Xung đột giao nhau về thời gian được tách khỏi lỗi thiếu thời gian di chuyển; trường hợp bằng ngưỡng có kết quả theo chính sách.
- [ ] Tuyến có hướng đúng ngày/khung giờ, phạm vi phòng–phòng hoặc cổng–cổng được ghi rõ, không cộng trùng thời gian chuẩn bị.
- [ ] Tuyến theo chuyến xét hạn lên xe, chờ chuyến, điều kiện sử dụng và khả dụng/chỗ đã bảo đảm nếu cần.
- [ ] Đã kiểm tra cả chiều đến và chiều rời buổi mới ở mọi ngày bị ảnh hưởng, không lấy trung bình để bù xung đột.
- [ ] Thiếu dữ liệu và không có tuyến hợp lệ có mã/lý do riêng; không trạng thái nào bị tự đổi thành di chuyển bằng 0.
- [ ] Xác nhận hoặc xét lên từ danh sách chờ kiểm tra lại lịch, học vụ, sức chứa và phiên bản, không cấp dư suất hoặc nhận đồng thời hai lớp không tương thích.
- [ ] Đổi lịch đã được phê duyệt đúng thẩm quyền, phân biệt nháp/chính thức và nêu danh sách nghĩa vụ cần đánh giá lại.
- [ ] Hồ sơ kết quả lưu thời điểm, phiên bản và từng chuyển tiếp đủ để tái hiện; thông báo không lộ lịch cá nhân hoặc lý do hỗ trợ nhạy cảm của người khác.

## 10. Tổng kết

Thời gian di chuyển là một ràng buộc khả thi của lịch, không phải chú thích sau khi đăng ký. Phân tích đúng bắt đầu từ người có nghĩa vụ tham dự và buổi học hoặc buổi thi thực tế, sau đó dùng tuyến có hướng, thời điểm khởi hành, thời gian chuẩn bị và phiên bản chính sách của đúng cơ sở đào tạo.

Một kết quả đáng tin phải kiểm tra được cả đường đến lẫn đường rời buổi mới, giữ nhất quán khi tranh chỗ hoặc xét danh sách chờ, và được đánh giá lại khi lịch hay tuyến thay đổi. “Không trùng giờ”, “đạt tiên quyết” và “còn chỗ” đều cần thiết trong những bước tương ứng, nhưng không điều nào tự bảo đảm người học có thể có mặt đúng nơi, đúng lúc.

## Tài liệu tham khảo

1. **UniTime — tài liệu Student Sectioning và Course Timetabling**, [trang chính thức UniTime](https://www.unitime.org/). Tra cứu cách biểu diễn xung đột khoảng cách/di chuyển của sinh viên và ràng buộc xếp lịch; đối chiếu cách chọn người bị ảnh hưởng, không lấy cấu hình mẫu làm quy định của trường.
2. **International Timetabling Competition 2019 — Problem Model / Travel Times**, [trang chính thức ITC 2019](https://www.itc2019.org/). Tra cứu mô hình thời gian di chuyển giữa phòng và việc kết hợp với lịch lớp/ràng buộc người học; đây là mô hình tham chiếu xếp lịch, không phải thời lượng chuẩn cho mọi cơ sở.
3. **IETF — RFC 5545, Internet Calendaring and Scheduling Core Object Specification (iCalendar)**, [văn bản RFC 5545](https://www.rfc-editor.org/rfc/rfc5545). Tra cứu `DTSTART`, `DTEND`, `LOCATION`, `RRULE`, `RECURRENCE-ID` và `EXDATE` để biểu diễn buổi có địa điểm, lịch lặp và ngoại lệ trước khi kiểm tra hành trình thực tế.

Các nguồn trên hỗ trợ mô hình hóa và kiểm tra lịch; không quy định ngưỡng 25/40/50 phút hoặc chính sách `AP-LICH-2027.1`. Các ngưỡng giả lập trong bài phải được thay bằng dữ liệu tuyến và quy định được cơ sở đào tạo phê duyệt khi triển khai.
