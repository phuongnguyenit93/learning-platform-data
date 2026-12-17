# Đợt đăng ký chính, đăng ký bổ sung và thời gian điều chỉnh

> **Trọng tâm bài học:** Phân tích quyền thêm, hủy, đổi lớp và nhận suất chờ trong từng cửa sổ đăng ký của một kỳ học. **Nguyên tắc cốt lõi:** Một thao tác chỉ được xác nhận khi đồng thời đúng cơ sở, chương trình theo khóa, phiên bản chính sách, thời hạn và điều kiện học thuật cùng khả năng tiếp nhận của lớp.

## Mục tiêu học tập

- Phân biệt đợt chính, đợt bổ sung và thời gian điều chỉnh bằng đối tượng, danh mục lớp và quyền thao tác.
- Thiết lập biên thời gian, múi giờ và thời điểm xét hạn để quyết định yêu cầu sát giờ đóng đợt.
- Kiểm chứng tiên quyết, tải học, lịch thực tế và sức chứa theo chương trình áp dụng cho từng khóa.
- Lập đầu ra quyết định cho tranh suất cuối, nhận suất chờ, phúc khảo và đổi lớp không thành công.
- Đặc tả bằng chứng truy vết và tác động riêng của thay đổi đăng ký lên danh sách lớp và khoản thu.

## 1. Ba khoảng thời gian phục vụ ba nhu cầu khác nhau

Lịch học vụ không chỉ cho biết ngày bắt đầu và kết thúc học kỳ. Đối với đăng ký học phần, lịch còn quyết định **ai được thực hiện thao tác nào, trên lớp học phần nào, vào thời điểm nào và theo phiên bản quy định nào**.

Một sinh viên có thể đăng nhập thành công, tìm thấy lớp còn chỗ và đáp ứng điều kiện học thuật nhưng vẫn không được đăng ký vì đợt dành cho khóa của mình chưa mở. Ngược lại, đợt đang mở không có nghĩa là mọi sinh viên đều được thêm, hủy hoặc đổi lớp.

Ba khái niệm cần phân biệt:

| Khoảng thời gian | Mục đích nghiệp vụ chủ yếu | Điều không được tự suy ra |
|---|---|---|
| Đợt đăng ký chính | Hình thành kế hoạch học tập và nhu cầu lớp của phần lớn người học trong kỳ | Không mặc nhiên bảo đảm sinh viên có chỗ ở mọi học phần bắt buộc |
| Đợt đăng ký bổ sung | Xử lý nhu cầu còn thiếu, lớp mới mở, chỗ được trả lại hoặc nhóm người học chưa hoàn tất đăng ký | Không phải lúc nào cũng mở cho toàn trường hoặc có cùng quyền với đợt chính |
| Thời gian điều chỉnh | Cho phép sửa kế hoạch đã đăng ký trong giới hạn được công bố | Không đồng nghĩa với quyền hủy không tính phí, rút không ghi nhận hoặc đổi bất kỳ lớp nào |

Một cơ sở có thể tổ chức các khoảng này nối tiếp, chồng lấn hoặc gộp một số quyền vào cùng đợt. Tên gọi trên thông báo không đủ để xác định quy tắc xử lý. Phải đọc quyền thao tác và phạm vi áp dụng đi kèm.

> Bài này thuộc nghiệp vụ giáo dục và đào tạo của BUSINESS_DOMAIN_EDUCATION. Các mốc thời gian, mã chính sách, mức tải học và ví dụ về học phí dưới đây là dữ liệu giả lập để phân tích, không phải quy định chung cho mọi cơ sở đào tạo.

## 2. Đối tượng chịu tác động của lịch đăng ký

### 2.1. Không gộp học phần, lớp học phần và lần đăng ký

| Khái niệm | Ý nghĩa trong bài |
|---|---|
| Học phần | Đơn vị trong chương trình đào tạo, có mã, số tín chỉ và các yêu cầu học thuật theo phiên bản |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong một kỳ, với sức chứa, lịch học, giảng viên và nhóm người học cụ thể |
| Kỳ học | Khoảng tổ chức hoạt động đào tạo, có lịch học, đăng ký, thi và các mốc học vụ liên quan |
| Lần đăng ký | Một hồ sơ ghi nhận việc một sinh viên đăng ký một lớp học phần; có trạng thái và lịch sử xử lý riêng |
| Lần thi | Một lần dự đánh giá hoặc dự thi theo quy định của học phần và đợt thi; không phải một lần đăng ký học phần mới |
| Chương trình áp dụng | Phiên bản chương trình được cơ sở xác lập cho sinh viên hoặc khóa, có thể có quyết định chuyển đổi riêng |

Ví dụ, học phần EDU201 có thể được mở thành EDU201-01 và EDU201-02 trong cùng kỳ. Đổi từ lớp 01 sang lớp 02 là thay đổi lớp tổ chức học, không phải thay đổi học phần trong chương trình. Việc cần tạo một hồ sơ đăng ký thay thế hay cập nhật liên kết có lịch sử phụ thuộc mô hình của cơ sở, nhưng phải lưu được nguồn gốc đổi lớp.

Sinh viên học lại EDU201 ở kỳ sau có một lần đăng ký khác. Hai lần thi thuộc một lần học trước đó không được đếm thành hai lần học lại. Khi đăng ký EDU202 yêu cầu EDU201, hệ thống phải dùng kết quả được công nhận theo chính sách đang áp dụng, không đơn giản đếm số lần thi.

### 2.2. Hai lớp điều kiện độc lập

Một thao tác đăng ký chỉ hợp lệ khi đồng thời thỏa mãn:

1. **Điều kiện theo lịch:** đúng đợt, đúng nhóm đối tượng, đúng quyền thao tác, đúng thời hạn.
2. **Điều kiện theo hồ sơ và lớp:** chương trình áp dụng, tiên quyết, công nhận tín chỉ, tải học, lịch học, sức chứa và các hạn chế liên quan.

Do đó:

- “Đợt đã mở” không thay thế việc kiểm tra tiên quyết.
- “Học phần bắt buộc của khóa” không thay thế việc giữ chỗ.
- “Đã đứng trong danh sách chờ” không có nghĩa là đã có lần đăng ký có hiệu lực.
- “Đã nộp đơn công nhận tín chỉ” không đồng nghĩa với “đã có kết quả công nhận có hiệu lực”.
- “Đang phúc khảo” không làm thay đổi kết quả chính thức nếu chưa có quyết định cập nhật được phép sử dụng.

## 3. Thiết lập phạm vi và phiên bản chính sách trước khi đặt mốc

Một lịch đăng ký cần được nhận diện ít nhất bằng cơ sở đào tạo, kỳ học và phiên bản. Khi có nhiều cơ sở, phân hiệu hoặc hình thức đào tạo, chỉ khóa học và năm học là chưa đủ.

### 3.1. Phạm vi cần làm rõ

| Chiều phạm vi | Câu hỏi cần trả lời |
|---|---|
| Cơ sở đào tạo | Đơn vị nào có thẩm quyền ban hành và xử lý ngoại lệ? |
| Phân hiệu, địa điểm | Có dùng chung lịch, múi giờ và nguồn phòng học không? |
| Hình thức, trình độ đào tạo | Chính quy, vừa làm vừa học hoặc chương trình khác có cùng cửa sổ đăng ký không? |
| Kỳ học | Kỳ chính, kỳ hè hoặc học kỳ ngắn nào đang được đăng ký? |
| Khóa, ngành, chương trình | Nhóm nào được mở trước; chương trình nào được dùng để kiểm tra yêu cầu? |
| Đối tượng đặc thù | Sinh viên học lại, sắp tốt nghiệp, chuyển chương trình hoặc nhập học muộn được xử lý thế nào? |
| Danh mục lớp | Mọi lớp trong kỳ hay chỉ lớp thuộc ngành, cơ sở hoặc nhóm cho phép? |
| Quyền thao tác | Thêm, hủy, đổi lớp, vào danh sách chờ, nhận suất chờ hay gửi yêu cầu ngoại lệ? |

“Ưu tiên sinh viên năm cuối” phải được chuyển thành điều kiện có thể xác định được: theo khóa tuyển sinh, trạng thái xét tốt nghiệp hay số tín chỉ còn thiếu? Không thay thế tiêu chí này bằng suy đoán từ năm học.

### 3.2. Quan hệ giữa chương trình và quy định đăng ký

Chương trình đào tạo và quy định đăng ký là hai đối tượng khác nhau:

- **Chương trình áp dụng** xác định học phần cần hoàn thành, học phần tương đương và quan hệ tiên quyết.
- **Chính sách đăng ký** xác định đợt nào cho phép thao tác, giới hạn tải học, cách xét hồ sơ, cơ chế chờ và thẩm quyền ngoại lệ.
- **Lịch công bố** đưa các quy tắc đó vào những khoảng thời gian cụ thể của kỳ.

Không dùng chương trình mới nhất cho toàn bộ sinh viên chỉ vì cơ sở vừa cập nhật danh mục học phần. Sinh viên khóa cũ có thể vẫn theo chương trình cũ, trừ khi có quyết định chuyển đổi áp dụng cho họ.

Một kết quả kiểm tra cần truy vết được cả chương trình lẫn chính sách:

| Thuộc tính | Ví dụ giả lập |
|---|---|
| Cơ sở | Học viện Minh Hòa |
| Kỳ học | HK1-2027-2028 |
| Sinh viên, khóa | SV24017, K24 |
| Chương trình áp dụng | CT-CNTT-K24-v1 |
| Chính sách đăng ký | MH-DK-2027-v1 |
| Lịch đăng ký | MH-HK1-2027-LICH-v1 |
| Thời điểm kiểm tra | Thời gian từ hệ thống có thẩm quyền, kèm múi giờ |
| Bằng chứng quyết định | Kết quả tiên quyết, lịch học, tổng tín chỉ, kết quả kiểm tra chỗ và lý do chấp nhận hoặc từ chối |

Nếu lịch được gia hạn, phải lưu phiên bản hoặc quyết định điều chỉnh, thời điểm công bố và hiệu lực. Không sửa âm thầm ngày kết thúc rồi để các hồ sơ cũ trông như đã được xử lý theo lịch mới.

## 4. Phân tích từng giai đoạn

### 4.1. Đợt đăng ký chính: tạo kế hoạch có hiệu lực, không chỉ thu thập nguyện vọng

Trước hết cần xác định đây là đợt ghi nhận **nguyện vọng** hay đợt tạo **đăng ký có hiệu lực**. Nếu cơ sở thu thập nhu cầu trước khi phân lớp, “đã gửi nguyện vọng” không được hiển thị như “đã đăng ký thành công”.

Với một đợt đăng ký có hiệu lực, cần xác định:

- Những nhóm sinh viên nào được mở quyền theo từng mốc.
- Lớp nào được công bố và có thể đăng ký.
- Chỗ nào là chỗ chung, chỗ nào dành riêng cho một nhóm.
- Điều kiện tiên quyết được kiểm tra bằng kết quả nào.
- Tải học tối đa, tối thiểu được áp dụng lúc nào.
- Yêu cầu về học phí hoặc công nợ nào thực sự là điều kiện chặn.
- Khi một lớp bị hủy vì thiếu người học, đăng ký và nghĩa vụ tài chính được xử lý ra sao.
- Người học có thể hủy hoặc đổi lớp ngay trong đợt chính hay phải chờ thời gian điều chỉnh.

Kết thúc đợt chính tạo ra một ảnh chụp quan trọng về nhu cầu và danh sách lớp. Tuy nhiên, đó chưa chắc là danh sách chốt cuối kỳ nếu còn đợt bổ sung hoặc điều chỉnh.

### 4.2. Đợt đăng ký bổ sung: giải quyết phần còn thiếu có kiểm soát

Các nguyên nhân thường gặp để mở bổ sung gồm:

- Mở thêm lớp từ nhu cầu chưa đáp ứng của đợt chính.
- Trả lại chỗ sau khi sinh viên hủy hoặc lớp được chuyển.
- Tiếp nhận sinh viên nhập học muộn theo danh sách được duyệt.
- Kết quả học phần tiên quyết hoặc công nhận tín chỉ được xác lập sau đợt chính.
- Cho phép nhóm học lại hoặc nhóm còn thiếu học phần hoàn tất kế hoạch.

Không phải cơ sở nào cũng sử dụng mọi nguyên nhân trên. Mỗi đợt bổ sung phải có quyết định và phạm vi rõ.

Điểm dễ sai là hiểu “bổ sung” như một lần mở lại toàn bộ hệ thống. Một đợt có thể chỉ cho K24 thêm hai lớp mới, không cho K25 sửa các đăng ký trước đó. Lớp còn chỗ nhưng nằm ngoài danh mục của đợt vẫn không được thêm.

Nếu chỗ dành riêng được giải phóng ở đầu đợt bổ sung, cần có quy tắc riêng: thời điểm giải phóng, nhóm được dùng và cách xử lý người đang chờ. Không để người dùng biết đường dẫn thao tác trước thì lấy được chỗ trước khi mốc công bố có hiệu lực.

### 4.3. Thời gian điều chỉnh: phân biệt thêm, hủy, đổi và rút

Bốn thao tác này có tác động khác nhau:

| Thao tác | Câu hỏi nghiệp vụ trọng tâm |
|---|---|
| Thêm lớp | Có còn được tiếp nhận người học mới khi lớp đã bắt đầu? Có giới hạn số buổi đã học không? |
| Hủy đăng ký | Hồ sơ chuyển sang trạng thái nào; suất học có được trả; khoản thu nào được điều chỉnh? |
| Đổi lớp | Có cùng học phần và kỳ không; có bảo toàn chỗ ở lớp cũ nếu lớp đích không thể nhận không? |
| Rút học phần sau hạn hủy | Có cần phê duyệt; có ghi nhận trên kết quả học tập; có hoàn hoặc giảm khoản thu không? |

Việc nhận thêm người học sau buổi đầu tiên có thể ảnh hưởng chuyên cần, bài đánh giá đã diễn ra và khả năng theo kịp lớp. Đây là điều cần hỏi cơ sở, không phải lý do để tự đặt một số buổi cấm chung.

**Hạn hủy không nhất thiết trùng hạn hoàn hoặc điều chỉnh học phí.** Một cơ sở có thể cho phép hủy đăng ký trong một khoảng nhưng chỉ hoàn một phần khoản thu. Một cơ sở khác có thể yêu cầu rút có phê duyệt sau một mốc. Hệ thống phải xác định hai kết quả riêng: hiệu lực học vụ và nghĩa vụ tài chính.

Không dùng nút “Xóa” cho mọi trường hợp. Sau khi hồ sơ đã tạo ảnh hưởng đến danh sách lớp, học phí hoặc kết quả học tập, cần giữ lịch sử và ghi nhận trạng thái kết thúc phù hợp.

## 5. Mô hình thời gian và trạng thái

### 5.1. Cửa sổ thao tác là một đối tượng nghiệp vụ

Một kỳ có thể có nhiều cửa sổ. Mỗi cửa sổ nên lưu:

- Mã, tên và loại: chính, bổ sung hoặc điều chỉnh.
- Phạm vi đối tượng và danh mục lớp.
- Tập thao tác được phép.
- Thời điểm bắt đầu, kết thúc và múi giờ.
- Chính sách áp dụng và phiên bản lịch.
- Trạng thái phê duyệt, công bố, tạm dừng hoặc kết thúc.
- Mối liên hệ với hạn nhận suất chờ, hạn hủy và các mốc tài chính.

Một vòng đời tham khảo:

```mermaid
flowchart TD
    D["Dự thảo"] -->|"Phê duyệt"| A["Được duyệt"]
    A -->|"Phát hành lịch"| P["Đã công bố"]
    P -->|"Đến giờ mở và được phép hoạt động"| O["Đang mở"]
    P -->|"Quyết định tạm dừng trước giờ mở"| S["Tạm dừng"]
    O -->|"Quyết định tạm dừng"| S
    S -->|"Cho phép tiếp tục và đang trong khoảng mở"| O
    O -->|"Đến biên kết thúc"| C["Đã đóng"]
    S -->|"Hết hạn và không được gia hạn"| C
    D -->|"Quyết định hủy"| X["Đã hủy đợt"]
    A -->|"Quyết định hủy"| X
    P -->|"Quyết định hủy"| X
```

“Đang mở” có thể được xác định từ thời gian hiệu lực và trạng thái cho phép, thay vì một người phải bấm mở bằng tay. Tuy nhiên, cần quy định rõ ưu tiên khi có lệnh tạm dừng. Đồng hồ đã qua giờ mở không được tự vượt qua một quyết định tạm dừng hợp lệ.

### 5.2. Biên thời gian phải thống nhất

Ví dụ sử dụng khoảng **[bắt đầu, kết thúc)**:

- Đúng thời điểm bắt đầu: được kiểm tra để xử lý.
- Đúng thời điểm kết thúc: cửa sổ đã đóng.
- Thời gian lấy từ hệ thống có thẩm quyền, không lấy từ đồng hồ máy sinh viên.

Phải ghi đủ ngày và múi giờ. “Đến hết ngày 8/8” không nên được lưu mơ hồ thành 00:00 ngày 8/8. Nếu thông báo cho phép hết ngày 8/8 theo giờ Việt Nam, một cách biểu diễn là kết thúc độc quyền tại 00:00 ngày 9/8 theo Asia/Ho_Chi_Minh.

Có hai lựa chọn chính cho yêu cầu đến sát hạn:

1. Xét hạn tại thời điểm yêu cầu được tiếp nhận hợp lệ.
2. Xét hạn tại thời điểm hệ thống xác nhận thay đổi.

Cơ sở phải chọn và công bố cách xử lý. Nếu giữ quyền xử lý cho yêu cầu đã tiếp nhận trước hạn, cần ghi nhận bằng chứng tiếp nhận và giới hạn xử lý tồn đọng. Không để yêu cầu chưa từng vào hệ thống được chấp nhận chỉ vì trình duyệt đã mở màn hình trước hạn.

Trong ví dụ xuyên suốt của bài, cơ sở chọn **xét thời hạn tại lúc xác nhận thay đổi**, dùng khoảng [bắt đầu, kết thúc). Đây là giả định của ví dụ, không phải lựa chọn bắt buộc cho mọi hệ thống.

### 5.3. Khi các cửa sổ chồng lấn

Không suy ra quyền bằng cách chọn đợt có thời điểm mở gần nhất. Cần xác định:

- Người học có thuộc nhiều đợt đồng thời không.
- Quyền được hợp nhất hay áp dụng đợt ưu tiên.
- Một giới hạn trong chính sách có được ghi đè không, và ai cho phép.
- Lý do quyết định sẽ ghi nhận đợt nào.

Ví dụ, đợt bổ sung cho K24 cho phép thêm lớp, trong khi thời gian điều chỉnh của toàn kỳ chỉ cho hủy. Nếu không có quy tắc phối hợp, cùng một sinh viên có thể được giao diện cho thêm nhưng dịch vụ xử lý lại từ chối. Cần chốt bảng quyền thống nhất trước khi vận hành.

## 6. Sản phẩm mẫu: tình huống xuyên suốt tại Học viện Minh Hòa

### 6.1. Dữ kiện giả lập

Toàn bộ dữ kiện trong mục này chỉ có hiệu lực trong bài tập.

**Cơ sở:** Học viện Minh Hòa.  
**Kỳ học:** HK1-2027-2028, bắt đầu giảng dạy ngày 16/08/2027.  
**Chính sách:** MH-DK-2027-v1.  
**Chương trình của SV24017:** CT-CNTT-K24-v1.  
**Múi giờ:** Asia/Ho_Chi_Minh.  
**Biên thời gian:** [bắt đầu, kết thúc), xét tại lúc xác nhận thay đổi.

| Cửa sổ | Khoảng hiệu lực | Đối tượng và quyền |
|---|---|---|
| MAIN-K24 | 02/08/2027 08:00 đến 06/08/2027 17:00 | K24 được thêm, hủy, đổi lớp trong danh mục của đợt và tham gia chờ |
| SUP-K24 | 09/08/2027 08:00 đến 11/08/2027 17:00 | K24 được thêm lớp trong danh mục bổ sung, nhận suất chờ và hủy đăng ký |
| ADJ-K24 | 16/08/2027 08:00 đến 18/08/2027 17:00 | K24 được hủy hoặc đổi giữa các lớp của cùng học phần; không thêm học phần mới |

Các khoảng giữa các cửa sổ trên không có quyền tự phục vụ tương ứng. Ngoại lệ phải đi qua hồ sơ được người có thẩm quyền duyệt, không được giả lập bằng cách sửa đồng hồ hoặc mở rộng lịch cho toàn bộ K24.

Quy tắc học thuật và đăng ký của ví dụ:

- EDU202 có 3 tín chỉ, yêu cầu đạt EDU201 theo CT-CNTT-K24-v1.
- Kết quả công nhận tín chỉ chỉ được dùng khi quyết định đã có hiệu lực và ánh xạ rõ đến EDU201.
- Đơn công nhận đang chờ và đơn phúc khảo chưa có kết quả không thỏa điều kiện tiên quyết.
- Không có đăng ký có điều kiện trong chính sách MH-DK-2027-v1.
- Tối đa 18 tín chỉ đăng ký có hiệu lực trong kỳ.
- Không được đồng thời có hai đăng ký có hiệu lực cho hai lớp của EDU202 trong cùng kỳ.
- Trùng bất kỳ khoảng học thực tế nào là không hợp lệ; hai khoảng tiếp giáp tại điểm kết thúc không tính là trùng. Ví dụ không đặt thêm thời gian di chuyển.
- Danh sách chờ không giữ chỗ chính thức, không cộng vào tải học và chưa làm phát sinh khoản thu.
- Mời nhận suất chờ chỉ có hiệu lực trong SUP-K24; hạn nhận là thời điểm sớm hơn giữa 4 giờ sau lời mời và lúc đóng SUP-K24.
- Mọi lần nhận suất chờ đều phải kiểm tra lại điều kiện. Hết hạn mà chưa nhận thì trả suất theo thứ tự chờ hợp lệ đã công bố.
- Đổi lớp là thao tác bảo toàn đăng ký cũ nếu không thể hoàn tất chuyển sang lớp đích.
- Trong ví dụ, các hủy đăng ký hợp lệ ở ba cửa sổ đều làm giảm khoản thu gắn với đăng ký đó; sau 18/08/2027 17:00, yêu cầu được chuyển sang quy trình rút có phê duyệt, không tự động giảm khoản thu.

Lớp và hồ sơ phục vụ kiểm tra:

| Đối tượng | Dữ kiện |
|---|---|
| EDU202-01 | Còn 1 suất; học thứ Hai, 08:00–10:00, từ 16/08 đến 25/10/2027 |
| EDU202-02 | Còn 2 suất; học thứ Ba, 08:00–10:00, từ 17/08 đến 26/10/2027 |
| SV24017 | K24, đã đạt EDU201; đang có 15 tín chỉ; đã đăng ký lớp EDU205-01 học thứ Hai 09:00–11:00 trong các tuần tương ứng |
| SV24018 | K24, đã đạt EDU201; có 12 tín chỉ; không trùng lịch với EDU202-01 |
| SV24019 | K24, đã đạt EDU201; có 15 tín chỉ; không trùng lịch với EDU202-01 |
| SV24020 | K24, EDU201 chưa đạt; đang phúc khảo; có 12 tín chỉ và không trùng lịch với hai lớp EDU202 |

Hai lớp EDU202 có lịch thi chưa chốt trong tình huống. Vì vậy, chỉ có thể kết luận về lịch học đã biết; không được thông báo đã kiểm tra và bảo đảm không trùng lịch thi.

### 6.2. Áp dụng dữ kiện qua các giai đoạn

**Trong đợt chính:** SV24017 không được thêm EDU202-01 dù còn suất, vì khoảng học thứ Hai giao nhau với EDU205-01. SV24017 có thể thêm EDU202-02 nếu lớp này thuộc danh mục đợt chính; tải học sau thêm là 15 + 3 = 18 tín chỉ.

**Tranh suất cuối:** SV24018 và SV24019 đều đủ điều kiện nhưng chỉ còn một suất ở EDU202-01. Chỉ một yêu cầu được xác nhận. Yêu cầu còn lại nhận kết quả hết chỗ hoặc đề nghị vào danh sách chờ; không được cùng báo thành công rồi xử lý vượt sĩ số sau.

**Trong đợt bổ sung:** nếu lớp 01 trả ra một suất, lời mời nhận suất chờ không tự biến thành đăng ký. Người được mời phải nhận trước hạn, còn đủ điều kiện và không bị thay đổi tải học hoặc lịch gây xung đột.

**Trong thời gian điều chỉnh:** SV24017 đã có EDU202-02 và muốn đổi sang EDU202-01. Việc đổi vẫn thất bại nếu EDU205-01 còn làm trùng lịch. EDU202-02 phải được giữ nguyên. Nếu hệ thống hủy lớp 02 trước rồi mới phát hiện lớp 01 không hợp lệ, người học có thể mất chỗ cũ mà chưa có chỗ mới.

**Phúc khảo:** SV24020 không được đăng ký EDU202 chỉ vì đã nộp đơn phúc khảo. Nếu kết quả chính thức được cập nhật thành đạt vào 10/08 và có hiệu lực sử dụng theo chính sách, sinh viên có thể được kiểm tra lại trong SUP-K24. Nếu kết quả cập nhật vào 17/08, ADJ-K24 không cho thêm học phần mới; phải theo quy trình ngoại lệ nếu cơ sở cho phép, không tự mở lại đợt bổ sung.

### 6.3. Đầu ra hoàn chỉnh của một chuỗi đăng ký và điều chỉnh

Để hoàn tất một kịch bản đầu-cuối, bổ sung **riêng cho chuỗi mẫu này**: EDU202-02 thuộc MAIN-K24, các đăng ký khác của SV24017 không trùng lịch thứ Ba và không có hạn chế đăng ký khác. Lớp còn hai suất tại thời điểm xác nhận; lịch học và chương trình không thay đổi trong chuỗi. Các ca tranh suất cuối hoặc phúc khảo ở mục 6.2 vẫn độc lập, không làm thay đổi dữ kiện chuỗi này.

**Luồng đầu-cuối:** SV24017 gửi yêu cầu thêm EDU202-02 lúc 03/08/2027 09:00; hệ thống xác nhận ngay thời điểm này. MAIN-K24 cho phép thêm; EDU201 đã đạt; tổng tải học là 18 tín chỉ; không trùng lịch đã biết và còn suất. Hệ thống tạo lần đăng ký có hiệu lực, cập nhật danh sách lớp và ghi yêu cầu tạo khoản thu theo lần đăng ký. Người học gửi lại cùng yêu cầu do mất kết nối thì nhận lại kết quả cũ, không tạo lần đăng ký thứ hai. Đến 17/08/2027 09:00, người học yêu cầu đổi sang EDU202-01; EDU205-01 vẫn có hiệu lực nên đổi thất bại, giữ nguyên lớp 02.

Bộ hồ sơ đầu ra có thể bàn giao cho đào tạo và tài chính:

| Thuộc tính | Giá trị sau khi thêm và gửi lại yêu cầu | Giá trị sau khi đổi thất bại |
|---|---|---|
| Phạm vi | Minh Hòa; HK1-2027-2028; SV24017; K24 | Không đổi |
| Căn cứ | CT-CNTT-K24-v1; MH-DK-2027-v1; MH-HK1-2027-LICH-v1 | Giữ các phiên bản này vì giả định chưa thay đổi |
| Yêu cầu và cửa sổ | RQ-24017-ADD-01; MAIN-K24 | RQ-24017-SWAP-01; ADJ-K24 |
| Thời điểm quyết định | 03/08/2027 09:00 Asia/Ho_Chi_Minh | 17/08/2027 09:00 Asia/Ho_Chi_Minh |
| Kết quả | Xác nhận thêm EDU202-02; gửi lại cùng mã trả kết quả này | Từ chối đổi; lý do trùng EDU205-01 vào thứ Hai 09:00–10:00 |
| Lần đăng ký chính thức | DK-24017-EDU202-02, có hiệu lực; tải học 18 tín chỉ | DK-24017-EDU202-02 tiếp tục có hiệu lực; tải học vẫn 18 tín chỉ |
| Suất lớp | EDU202-02 giảm từ 2 xuống 1; gửi lại không giảm tiếp | Không trả suất lớp 02; không chiếm suất lớp 01 |
| Danh sách lớp | SV24017 có trong danh sách chính thức EDU202-02 | Không chuyển sang danh sách EDU202-01 |
| Tài chính | Một yêu cầu tạo khoản thu tham chiếu DK-24017-EDU202-02; chờ hệ thống tài chính xác nhận | Không hủy hoặc tạo thêm khoản thu vì đổi thất bại |
| Thông báo và bằng chứng | Thành công; lưu kết quả tiên quyết, tải học, lịch học và kiểm tra suất tại lúc xác nhận | Đổi không thành công; nêu xung đột và xác nhận lớp cũ còn nguyên |

Chưa có dữ liệu mức học phí hay kết quả đồng bộ thu nên hồ sơ không ghi số tiền và không báo “đã thanh toán”. Chưa chốt lịch thi nên kết luận chỉ bao phủ lịch học đã biết.

Ba điểm phân tích thiết kế:

1. **Giữ căn cứ theo thời điểm quyết định:** cùng mã học phần nhưng quyền thêm ngày 03/08 khác quyền đổi ngày 17/08. Lưu cửa sổ và phiên bản giúp giải thích hai quyết định mà không gán quy định mới cho hồ sơ cũ.
2. **Gắn kết quả với lần đăng ký và mã yêu cầu:** tải học, suất, danh sách lớp và khoản thu tham chiếu cùng một lần đăng ký. Nhận diện yêu cầu gửi lại ngăn việc mất kết nối biến thành hai chỗ hoặc hai khoản thu.
3. **Bảo toàn khi đổi thất bại:** kiểm chứng lớp đích trước khi hoàn tất việc rời lớp nguồn; không coi hủy rồi thêm là hai thao tác độc lập. Nhánh trùng lịch giữ cả đăng ký, suất lớp nguồn và căn cứ khoản thu cũ.

Tiêu chí nghiệm thu cho chuỗi mẫu:

| Given – Điều kiện đầu | When – Thao tác | Then – Kết quả phải quan sát được |
|---|---|---|
| Đúng dữ kiện thêm ở trên và còn hai suất | Xác nhận RQ-24017-ADD-01 lúc 03/08 09:00 | Có đúng một lần đăng ký EDU202-02, tải học 18, lớp còn một suất |
| Yêu cầu thêm đã thành công nhưng phản hồi bị mất | Gửi lại cùng RQ-24017-ADD-01 | Trả kết quả đã ghi nhận; không giảm suất và không tạo khoản thu mới |
| Đã có lớp 02; EDU205-01 còn hiệu lực | Đổi sang lớp 01 lúc 17/08 09:00 | Từ chối vì trùng lịch; bảo toàn lớp 02 và nghĩa vụ tài chính hiện có |
| Giả sử một yêu cầu thêm mới chỉ được xác nhận đúng 06/08 17:00 | Xử lý theo MAIN-K24 | Không tạo đăng ký hoặc chiếm suất vì đã chạm biên kết thúc, dù người học bấm trước đó |

## 7. Những xung đột quan trọng cần đặc tả

### 7.1. Chỗ cuối, yêu cầu lặp và chỗ dành riêng

Số chỗ còn lại hiển thị trên màn hình là thông tin tại một thời điểm, không phải cam kết giữ suất. Khi xác nhận phải bảo đảm việc kiểm tra và chiếm suất là một quyết định nhất quán.

Các bất biến cần duy trì:

- Không có hai đăng ký hợp lệ cùng chiếm một suất cuối.
- Gửi lại cùng một yêu cầu sau khi mất kết nối không tạo đăng ký và khoản thu trùng.
- Hủy hoặc đổi thành công chỉ trả suất đúng một lần.
- Chỗ dành riêng chỉ được giải phóng theo mốc và quy tắc đã công bố.
- Kết quả báo cho người học phải tương ứng với hồ sơ đã được xác nhận, không chỉ với việc đã bấm nút.

Nếu có cơ chế giữ chỗ tạm thời, phải đặc tả thời hạn giữ, điều kiện hết hạn và việc giữ qua giờ đóng đợt. Không mặc nhiên coi một giao diện đang mở là quyền giữ suất.

### 7.2. Danh sách chờ gặp giờ đóng đợt

Một hàng chờ cần quy định rõ thứ tự, ưu tiên, phạm vi và cách xử lý người không còn đủ điều kiện. “Đăng ký trước” có thể là thời điểm vào hàng chờ chứ không phải thời điểm mở màn hình.

Trường hợp dễ bỏ sót:

- Lời mời được gửi khi chỉ còn vài phút trước hạn.
- Có suất trống sau khi đợt đã đóng.
- Người đứng đầu đã đăng ký một lớp khác và vượt tải học nếu nhận thêm.
- Người được mời không đọc thông báo hoặc không nhận đúng hạn.
- Cơ sở đóng lớp, đổi lịch hoặc giảm sức chứa trong lúc có hàng chờ.

Theo chính sách giả lập, lời mời gửi lúc 11/08/2027 16:30 chỉ có hiệu lực đến 17:00 cùng ngày, không phải 20:30. Sau 17:00 không tự mời tiếp theo SUP-K24. Nếu cơ sở muốn tiếp tục xử lý, phải có cửa sổ hoặc ngoại lệ có thẩm quyền tương ứng.

Danh sách chờ cần được hiển thị khác với danh sách lớp chính thức để không làm sai danh sách điểm danh và học phí.

### 7.3. Kiểm tra lại khi dữ liệu thay đổi

Không chỉ kiểm tra lúc mở biểu mẫu. Trước khi xác nhận, dữ liệu có thể đã thay đổi:

- Một đăng ký khác làm tăng tổng tín chỉ.
- Lớp đổi lịch dẫn đến xung đột.
- Suất còn lại đã được người khác nhận.
- Quyết định công nhận tín chỉ được phê duyệt hoặc bị thu hồi.
- Hồ sơ sinh viên chuyển sang chương trình khác theo quyết định có hiệu lực.
- Quyền đăng ký bị tạm dừng theo một hạn chế có căn cứ.

Thay đổi sau khi đăng ký đã có hiệu lực cũng cần quy trình riêng. Ví dụ, cơ sở đổi lịch gây trùng không nên tự quy lỗi cho sinh viên hoặc xóa một đăng ký. Cần nhận diện các hồ sơ bị ảnh hưởng, thông báo và hỗ trợ chuyển lớp hoặc điều chỉnh có phê duyệt.

### 7.4. Học lại và công nhận tín chỉ

Học lại là đăng ký cho một quá trình học mới; không nối nhầm vào lần đăng ký cũ chỉ vì cùng mã học phần. Cần kiểm tra phiên bản chương trình, học phần tương đương và chính sách lấy kết quả khi có nhiều lần học.

Công nhận tín chỉ có thể làm thỏa một yêu cầu học thuật nhưng không tự tạo suất lớp. Cần phân biệt:

- Quyết định đã duyệt nhưng chưa đến ngày hiệu lực.
- Tín chỉ được công nhận cho yêu cầu chương trình nhưng không được dùng làm tiên quyết theo quy định cụ thể.
- Quyết định công nhận được ánh xạ đúng học phần tiên quyết.
- Hồ sơ còn đang xem xét hoặc thiếu minh chứng.

Nếu cơ sở cho phép đăng ký có điều kiện, phải mô tả riêng điều kiện cần hoàn thành, hạn kiểm tra lại, trạng thái tạm thời, tác động đến suất và học phí, người duyệt cùng cách xử lý khi không đạt. Không thêm khả năng này vào hệ thống chỉ để “linh hoạt” khi chính sách không cho phép.

## 8. Bảng quyết định theo cửa sổ

Bảng dưới áp dụng riêng cho Học viện Minh Hòa trong tình huống giả lập:

| Tình huống | Kết quả | Căn cứ |
|---|---|---|
| K24 thêm lớp thuộc danh mục MAIN-K24 lúc 02/08 08:00, đủ điều kiện | Có thể xác nhận nếu còn suất | Đúng giờ mở và có quyền thêm |
| K24 xác nhận thêm lớp đúng 06/08 17:00 theo MAIN-K24 | Từ chối theo đợt này | Đúng biên kết thúc độc quyền |
| K25 dùng đường dẫn đăng ký MAIN-K24 | Từ chối | Không thuộc đối tượng |
| K24 thêm lớp ngoài danh mục SUP-K24 trong giờ mở | Từ chối theo đợt này | Không đúng phạm vi lớp |
| SV24017 thêm EDU202-01 khi EDU205-01 còn hiệu lực | Từ chối | Trùng lịch học thực tế |
| Hai sinh viên đủ điều kiện cùng tranh một suất | Chỉ một yêu cầu được xác nhận | Không vượt sức chứa |
| Được mời nhận suất chờ nhưng đã đủ 18 tín chỉ | Không xác nhận thêm 3 tín chỉ | Phải kiểm tra lại tải học |
| Nhận suất lúc 11/08 17:00 | Từ chối theo SUP-K24 | Lời mời không vượt hạn đợt |
| Thêm EDU202 lần đầu vào 17/08 trong ADJ-K24 | Từ chối tự phục vụ | Cửa sổ chỉ cho hủy hoặc đổi |
| Đổi EDU202-02 sang EDU202-01 nhưng lớp đích đã hết chỗ | Giữ EDU202-02, báo đổi thất bại | Bảo toàn đăng ký cũ |
| Nộp đơn hủy sau 18/08 17:00 | Chuyển quy trình rút, không tự động giảm khoản thu | Đã hết quyền hủy tự phục vụ |

“Có thể xác nhận” không có nghĩa là bỏ qua các kiểm tra khác. Các dòng thuận lợi trong bảng vẫn chịu kiểm tra chương trình, tải học, lịch và chỗ tại lúc xác nhận.

## 9. Dữ liệu và sự kiện cần giữ để vận hành được

### 9.1. Dữ liệu tối thiểu

| Nhóm dữ liệu | Nội dung cần giữ |
|---|---|
| Cửa sổ đăng ký | Phạm vi, quyền, mốc thời gian, múi giờ, trạng thái và phiên bản |
| Hồ sơ áp dụng | Khóa, chương trình được gán, quyết định chuyển đổi nếu có |
| Kết quả học thuật | Kết quả chính thức, lần học, lần thi và công nhận tín chỉ có liên quan |
| Lớp học phần | Sức chứa, phân bổ chỗ, lịch thực tế và trạng thái tổ chức |
| Lần đăng ký | Sinh viên, lớp, trạng thái, thời điểm hiệu lực và nguồn thao tác |
| Danh sách chờ | Thứ tự, tiêu chí ưu tiên, lời mời, hạn nhận và kết quả |
| Quyết định xử lý | Đợt được dùng, phiên bản chính sách, lý do và người hoặc hệ thống xác nhận |
| Điều chỉnh tài chính | Khoản thu nguồn, điều chỉnh hoặc hoàn theo quy trình và trạng thái xử lý |
| Ngoại lệ | Đề nghị, phạm vi được duyệt, thời hạn, người duyệt và lý do |

Không cần sao chép toàn bộ hồ sơ học tập vào mỗi yêu cầu. Cần giữ đủ tham chiếu và bằng chứng để giải thích vì sao quyết định tại thời điểm đó là hợp lệ.

### 9.2. Sự kiện có ý nghĩa với các bộ phận khác

Các sự kiện như mở đợt, đóng đợt, xác nhận đăng ký, hủy đăng ký, đổi lớp hoặc hết hạn suất chờ có thể ảnh hưởng:

- Danh sách lớp và điểm danh.
- Khối lượng giảng dạy và bố trí phòng.
- Học phí và các khoản điều chỉnh.
- Quyền truy cập lớp học trực tuyến.
- Lập lịch thi và danh sách đủ điều kiện dự thi.

Một đăng ký thành công không đồng nghĩa mọi hệ thống liên quan đã đồng bộ tức thời. Nếu khoản thu đang chờ tạo, cần hiển thị trạng thái đúng thay vì báo đã thu tiền. Khi đồng bộ lại sau lỗi, không được tạo khoản thu hoặc quyền lớp trùng.

Kết thúc đăng ký cũng không tự động chốt danh sách dự thi: điều kiện dự thi và lịch thi thuộc quy trình khác, sử dụng kết quả đăng ký cùng những điều kiện học vụ liên quan.

## 10. Điều chỉnh lịch và xử lý ngoại lệ

### 10.1. Gia hạn cho toàn đợt khác với cho phép một hồ sơ

Nếu sự cố hệ thống ảnh hưởng cả nhóm K24, cơ sở có thể ban hành gia hạn đợt. Nếu chỉ một sinh viên có quyết định nhập học muộn, cơ sở có thể duyệt ngoại lệ cho hồ sơ đó.

Hai cách này không thay thế nhau:

- Gia hạn mở quyền cho toàn bộ đối tượng thuộc phạm vi được công bố.
- Ngoại lệ chỉ mở quyền đã duyệt, cho đúng người, lớp, thao tác và thời hạn.
- Ngoại lệ về thời gian không tự miễn tiên quyết, trùng lịch hoặc sức chứa. Nếu một điều kiện khác cũng được phép miễn, quyết định phải nêu rõ điều kiện đó và thẩm quyền tương ứng.

Không dùng tài khoản cán bộ để vượt mọi kiểm tra rồi chỉ ghi chú “đã hỗ trợ”. Hồ sơ cần cho biết điều gì đã được miễn và điều gì vẫn được kiểm tra.

### 10.2. Nội dung thông báo cần có

Một thông báo có thể thực thi được cần nêu:

1. Cơ sở, kỳ học và đối tượng áp dụng.
2. Ngày giờ bắt đầu, kết thúc, múi giờ.
3. Các thao tác được phép và lớp nằm trong phạm vi.
4. Cách xử lý yêu cầu sát hạn và danh sách chờ.
5. Mốc hủy, rút cùng tác động tài chính tương ứng.
6. Kênh tiếp nhận ngoại lệ và đơn vị xử lý.
7. Phiên bản hoặc quyết định thay thế thông báo cũ.

Nếu lịch thay đổi, cần thông báo đúng nhóm chịu ảnh hưởng. Chỉ sửa một trang tin mà không cập nhật các kênh người học đang dùng có thể làm họ bỏ lỡ cơ hội đăng ký hoặc hiểu sai hạn hủy.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Thấy SUP-K24 mở thì cho K25 thêm mọi lớp | Chỉ kiểm tra giờ mở, bỏ qua đối tượng và danh mục; phát sinh đăng ký ngoài phạm vi | Sai: “đang bổ sung nên ai cũng được thêm” → Đúng: kiểm tra K24, quyền thêm và lớp thuộc danh mục SUP-K24 trước điều kiện học thuật |
| Cho yêu cầu xác nhận đúng 17:00 qua vì người học bấm lúc 16:59 | Nhầm thời điểm gửi với thời điểm xét hạn đã công bố; tạo ngoại lệ không có căn cứ | Với MH-DK-2027-v1, dùng thời điểm xác nhận từ hệ thống và khoảng kết thúc độc quyền; đúng 17:00 là đóng, chỉ nhận ngoại lệ được duyệt riêng |
| Áp tiên quyết từ chương trình mới nhất hoặc dùng ngay đơn phúc khảo | Không gắn hồ sơ với CT-CNTT-K24-v1 và kết quả chính thức; nhận người chưa đủ điều kiện | Tra chương trình áp dụng, kết quả đã có hiệu lực và ánh xạ công nhận; hồ sơ đang chờ chưa thay EDU201 đạt |
| Chuyển tên từ danh sách chờ vào danh sách lớp khi có suất trống | Nhầm lời mời với lần đăng ký; có thể vượt tải học hoặc nhận suất sau hạn | Chỉ xác nhận sau khi nhận đúng hạn, kiểm tra lại tiên quyết, tải học, lịch và suất; chờ không cộng tín chỉ hoặc tạo khoản thu |
| Hủy EDU202-02 rồi mới thử thêm EDU202-01 | Tách rời hai vế đổi lớp; mất lớp cũ khi lớp đích trùng EDU205-01 hoặc hết chỗ | Đặc tả đổi toàn vẹn: chỉ hoàn tất chuyển khi lớp đích hợp lệ; nếu thất bại, giữ nguyên đăng ký và suất lớp 02 |
| Ngày 19/08 dùng “xóa đăng ký” để giảm học phí như trong ADJ-K24 | Đánh đồng hủy đúng hạn với rút sau hạn và xóa lịch sử tài chính | Chuyển hồ sơ sang quy trình rút có phê duyệt; ghi riêng kết quả học vụ và quyết định tài chính, không tự động giảm khoản thu |

## Bài thực hành

### Đề bài

Sử dụng toàn bộ dữ kiện và chính sách giả lập ở mục 6; các ca sau độc lập, không cộng dồn trạng thái giữa các ca.

1. **Kiểm tra cơ bản:** lúc 03/08/2027 09:00, SV24017 chọn EDU202-01 còn một suất. Lập kết luận và lý do; tính tải học nếu chuyển sang chọn EDU202-02, đồng thời liệt kê điều kiện cần kiểm tra trước khi xác nhận lớp 02.
2. **Tranh suất cuối:** ngày 04/08/2027 trong giờ MAIN-K24, SV24018 và SV24019 đồng thời xác nhận EDU202-01. Cả hai đủ điều kiện nhưng chỉ còn một suất. Viết hai kết quả cho hai người, nêu số lần đăng ký mới tối đa và điều không được xảy ra.
3. **Kết quả phúc khảo về muộn:** SV24020 nhận kết quả chính thức “đạt EDU201”, có hiệu lực ngày 10/08/2027 và muốn thêm EDU202-02 lúc 10:00 ngày đó. Lớp thuộc danh mục bổ sung và còn chỗ; các điều kiện khác giữ như mục 6. Lập bảng so sánh với ca độc lập mà kết quả chỉ có hiệu lực và yêu cầu thêm được xác nhận lúc 10:00 ngày 17/08/2027.
4. **Biên lời mời:** lời mời được gửi 11/08/2027 lúc 16:30; hệ thống xác nhận nhận suất lúc 17:00. Tính hạn nhận theo chính sách, kết luận chấp nhận hay từ chối và giải thích vì sao không dùng trọn bốn giờ.
5. **Đổi không thành công:** ngày 17/08/2027 trong ADJ-K24, SV24017 đã có EDU202-02 và muốn đổi sang EDU202-01; EDU205-01 vẫn có hiệu lực. Viết kết quả đổi và trạng thái phải giữ đối với đăng ký nguồn, suất và khoản thu.
6. **Yêu cầu sau hạn:** ngày 19/08/2027, sinh viên đề nghị “hủy như trong đợt điều chỉnh để tự giảm học phí”. Viết tuyến xử lý học vụ và tuyến xử lý tài chính; chỉ rõ điều hệ thống không được tự quyết.
7. **Thiết kế mở lớp sau đợt:** cơ sở mở EDU202-03 sau khi SUP-K24 đóng. Lập một phương án cửa sổ bổ sung mới và một phương án ngoại lệ cá nhân mà cơ sở có thể xem xét; mỗi phương án phải chỉ ra phạm vi, quyền, hạn và kiểm tra lại. Kết luận có được tự chuyển người đầu hàng chờ sang lớp ngay không.
8. **Bảng quyết định công nhận tín chỉ:** tại 10/08/2027 10:00, K24 muốn thêm EDU202 trong SUP-K24, còn suất và không trùng lịch. Bốn ca độc lập: hồ sơ công nhận EDU201 đang chờ; đã duyệt nhưng hiệu lực 12/08; đã hiệu lực nhưng ánh xạ sang học phần khác; đã hiệu lực, đúng EDU201 và được dùng làm tiên quyết. Viết bảng kết luận về điều kiện tiên quyết cho từng ca và nêu vì sao đủ ba tín chỉ chung chưa đủ cho EDU202.

<details>
<summary>Đáp án gợi ý cho 8 bài thực hành</summary>

1. Không chấp nhận lớp 01 vì trùng lịch với EDU205-01. Lớp 02 cần thuộc danh mục, còn suất, không trùng các lớp khác và đáp ứng đầy đủ điều kiện; theo dữ kiện đã cho, tải học sau thêm là 18 tín chỉ.
2. Tối đa một người được xác nhận. Người còn lại không có đăng ký có hiệu lực ở lớp đó; có thể tham gia chờ nếu đợt và chính sách cho phép.
3. Kết quả so sánh:

   | Thời điểm | Tiên quyết | Quyền thêm và kết luận |
   |---|---|---|
   | 10/08 lúc 10:00 | Thỏa khi kết quả đạt EDU201 đã chính thức có hiệu lực | SUP-K24 cho thêm; tải học 12 + 3 = 15, không trùng lịch theo dữ kiện, có thể xác nhận nếu các kiểm tra còn lại đạt |
   | 17/08 lúc 10:00 | Cũng thỏa khi kết quả đạt đã có hiệu lực | ADJ-K24 không cho thêm học phần mới; từ chối tự phục vụ vì đủ tiên quyết không thay quyền theo thời gian |

4. Không. Hạn nhận là min(11/08 20:30, 11/08 17:00) = 11/08 17:00. Đúng thời điểm đó cửa sổ đã đóng theo biên kết thúc độc quyền của ví dụ, nên không được sử dụng trọn bốn giờ để vượt hạn đợt.
5. Đổi thất bại vì trùng lịch; phải giữ đăng ký EDU202-02. Không hủy lớp cũ trước khi biết có thể chuyển thành công; không trả suất lớp 02, không chiếm suất lớp 01 và không điều chỉnh khoản thu vì thao tác đổi chưa thành công.
6. Không xử lý theo ADJ-K24 vì quyền hủy đã hết. Tuyến học vụ tiếp nhận đề nghị rút có phê duyệt; tuyến tài chính chỉ điều chỉnh khi có căn cứ và quyết định phù hợp. Không tự suy ra quyền giảm khoản thu từ việc nộp đơn rút.
7. Không tự động chuyển. Phương án cửa sổ mới phải có quyết định, mã/phiên bản lịch, nhóm K24 hoặc nhóm được duyệt, danh mục EDU202-03, quyền thêm/nhận suất, giờ mở–đóng cùng múi giờ và quy tắc sử dụng hàng chờ cũ. Phương án ngoại lệ phải giới hạn đúng sinh viên, EDU202-03, thao tác được phép và hạn thực hiện, có người duyệt. Cả hai vẫn kiểm tra chương trình, tiên quyết, tải học, lịch, sức chứa và thứ tự chờ còn hợp lệ; chưa có quyết định thì chưa có quyền đăng ký. Không tự đặt ngày giờ thay cơ sở.
8. Bảng kết luận tại 10/08/2027 10:00:

   | Ca công nhận tín chỉ | Kết luận về tiên quyết EDU201 | Giải thích |
   |---|---|---|
   | Đang chờ phê duyệt | Chưa thỏa | Chưa có quyết định chính thức được dùng |
   | Đã duyệt, hiệu lực 12/08 | Chưa thỏa tại 10/08 | Chưa đến ngày áp dụng quyết định |
   | Đã hiệu lực, ánh xạ sang học phần khác | Chưa thỏa EDU201 | Không đúng yêu cầu của CT-CNTT-K24-v1 |
   | Đã hiệu lực, đúng EDU201, được dùng làm tiên quyết | Thỏa tiên quyết | Đáp ứng đủ căn cứ học thuật; vẫn phải kiểm tra tải học và hạn chế khác trước xác nhận |

   Tổng ba tín chỉ không thay thế nội dung học thuật và ánh xạ đến EDU201. Vì vậy chỉ ca cuối vượt qua kiểm tra tiên quyết, chưa đồng nghĩa tự động có đăng ký.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tên gọi “thời gian điều chỉnh” không đủ để suy ra quyền thêm lớp?
2. Học lại một học phần ở kỳ sau khác với có thêm một lần thi ở điểm nào đối với dữ liệu đăng ký?
3. Khi cửa sổ bổ sung và điều chỉnh chồng lấn, vì sao không chọn tự động cửa sổ có giờ mở gần nhất?
4. Nếu cơ sở đổi lịch lớp gây trùng sau khi đăng ký đã thành công, có được tự xóa đăng ký và quy lỗi cho sinh viên không?
5. Vì sao ảnh chụp “còn một suất” và phản hồi tạo khoản thu thành công chưa đủ chứng minh người học đã thanh toán?
6. Ngoại lệ cho đăng ký muộn khác gia hạn toàn đợt ở phạm vi nào, và có tự miễn điều kiện tiên quyết không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tên chỉ mô tả mục đích chung, còn quyền phải theo thông báo và chính sách cụ thể. ADJ-K24 chỉ cho hủy/đổi cùng học phần, không cho thêm học phần mới.
2. Học lại tạo một quá trình học và lần đăng ký mới theo kỳ/lớp tương ứng. Thêm lần thi có thể vẫn thuộc lần học cũ; nếu gộp hai loại này sẽ tính sai lịch sử học lại và kết quả dùng để xét tiên quyết.
3. Hai cửa sổ có thể khác nhóm, danh mục và quyền; thời điểm mở không thể hiện thẩm quyền ghi đè. Phải có quy tắc phối hợp được duyệt và lưu cửa sổ thực sự làm căn cứ cho quyết định.
4. Không. Đây là thay đổi từ cơ sở sau xác nhận, cần xác định hồ sơ bị ảnh hưởng và hỗ trợ chuyển lớp/điều chỉnh theo quy trình, giữ lịch sử quyết định; không hồi tố coi sinh viên đã đăng ký sai.
5. Suất hiển thị chưa phải quyền giữ chỗ và tạo khoản thu chỉ là ghi nhận nghĩa vụ phải trả. Cần quyết định đăng ký có hiệu lực riêng và bằng chứng thanh toán/đối soát riêng; không thể suy ra một kết quả từ kết quả còn lại.
6. Ngoại lệ chỉ cho đúng hồ sơ, thao tác, lớp và hạn được duyệt; gia hạn mở rộng thời gian cho toàn nhóm thuộc phạm vi quyết định. Cả hai không tự miễn tiên quyết hay sức chứa; miễn điều kiện khác phải có căn cứ và thẩm quyền riêng.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt đợt chính, bổ sung và điều chỉnh bằng mục đích, đối tượng và quyền thao tác.
- [ ] Không đánh đồng nguyện vọng, danh sách chờ và đăng ký có hiệu lực.
- [ ] Tách học phần, lớp học phần, kỳ học, lần đăng ký và lần thi.
- [ ] Gắn chương trình theo khóa hoặc quyết định áp dụng cho sinh viên.
- [ ] Gắn quy định với đúng cơ sở, phiên bản và thời điểm hiệu lực.
- [ ] Chốt múi giờ, biên thời gian và cách xử lý yêu cầu sát hạn.
- [ ] Có quy tắc phối hợp nếu các cửa sổ chồng lấn.
- [ ] Kiểm tra tiên quyết, công nhận tín chỉ, phúc khảo, học lại và tải học đúng thời điểm.
- [ ] Kiểm tra lịch thực tế; không tuyên bố đã kiểm tra lịch thi khi chưa có dữ liệu.
- [ ] Bảo đảm không vượt sức chứa khi tranh suất cuối hoặc xử lý lại yêu cầu.
- [ ] Không để đổi lớp thất bại làm mất đăng ký cũ.
- [ ] Ràng buộc lời mời chờ với hạn nhận và hạn của cửa sổ.
- [ ] Tách hiệu lực học vụ khỏi hoàn, giảm hoặc điều chỉnh học phí.
- [ ] Có phiên bản lịch, hồ sơ ngoại lệ và bằng chứng cho quyết định.
- [ ] Giữ lịch sử để các bộ phận đào tạo, giảng dạy và tài chính cùng đối chiếu được.

**Điểm cốt lõi:** lịch đăng ký không phải một cặp ngày mở và đóng. Đó là cơ chế phân quyền theo thời gian cho từng nhóm người học, kết hợp với chương trình áp dụng, điều kiện học thuật và khả năng phục vụ của từng lớp. Phân tích đúng phải giải thích được cả một đăng ký thành công lẫn những trường hợp bị từ chối, phải chờ hoặc phải xin ngoại lệ.

## Tài liệu tham khảo

Các nguồn dưới dùng để tra khung quy định hoặc đối chiếu cách một cơ sở công bố lịch, không phải căn cứ xác nhận các con số giả lập của Minh Hòa. Khi triển khai, cần tìm đúng văn bản còn áp dụng, văn bản sửa đổi/thay thế và quy chế của chính cơ sở, hình thức đào tạo, khóa và kỳ liên quan.

1. **Bộ Giáo dục và Đào tạo – Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**, tra theo số văn bản tại [Cổng Bộ GDĐT](https://moet.gov.vn/). Dùng để đối chiếu nội dung về đăng ký học tập và trách nhiệm cụ thể hóa quy chế đào tạo tại cơ sở; không lấy giới hạn 18 tín chỉ hay ba cửa sổ giả lập làm quy định chung.
2. **MIT Registrar – Academic Calendar**, tra mục lịch học vụ tại [MIT Registrar](https://registrar.mit.edu/). Dùng để đối chiếu cách công bố các mốc registration, add/drop và các hạn khác nhau trong một kỳ; phải chọn đúng kỳ/năm, không chuyển ngày hạn của MIT sang cơ sở khác.
3. **University of British Columbia – Vancouver Academic Calendar**, tra các mục liên quan đăng ký và thay đổi đăng ký tại [UBC Vancouver Academic Calendar](https://vancouver.calendar.ubc.ca/). Dùng để đối chiếu cách phân biệt thời hạn thay đổi môn học và rút học phần; kiểm tra đúng chương trình, cơ sở và niên khóa khi sử dụng.

