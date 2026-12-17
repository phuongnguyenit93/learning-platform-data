# Xử lý SV0241 và SV0242 cùng đăng ký suất thứ 40

> **Trọng tâm bài học:** Phân bổ suất cuối bằng căn cứ học vụ đúng chương trình, thứ tự tiếp nhận hợp lệ và số chỗ đang thực sự bị chiếm dụng. **Nguyên tắc cốt lõi:** Hàng chờ và lời mời không phải đăng ký đã xác nhận; nhận chỗ phải kiểm tra lại điều kiện, thời hạn và quyền giữ chỗ mà không làm mất lịch sử của yêu cầu trước.

## Mục tiêu học tập

- Phân biệt kết quả kiểm tra tiên quyết, vị trí hàng chờ, chỗ giữ và đăng ký đã xác nhận trong từng ca độc lập.
- Tính C, H và F sau phân bổ, rút, mời, nhận hoặc hết hạn để kiểm chứng giới hạn 40 chỗ.
- Đối chiếu hiệu lực công nhận theo CT2024 hoặc CT2025 tại đúng lần nộp, không khôi phục thứ tự của yêu cầu chưa hợp lệ.
- Thiết kế tiêu chí nghiệm thu cho nhận lời mời sát hạn, thao tác gửi lặp và kiểm tra lại trùng lịch thực hành.
- Lập đầu ra phân bổ và dấu vết giải trình, phân biệt phương án chuyển lớp với đăng ký mới đã được sinh viên chấp thuận.

## 1. Phạm vi tình huống

Bài thực hành thuộc mạch **Thực hành xuyên suốt** của phân tích nghiệp vụ giáo dục và đào tạo. Đầu ra cần đạt là một phương án phân bổ suất học có thể kiểm chứng: đúng chương trình của từng sinh viên, không vượt sĩ số, có thứ tự công bằng, có bằng chứng cho quyết định và xử lý được thay đổi sau khi đăng ký.

Không ôn lại kỹ thuật BA cơ bản. Người học tập trung vào những khác biệt của nghiệp vụ đào tạo: học phần và lớp học phần, điều kiện theo khóa, thời điểm công nhận tín chỉ, danh sách chờ, lời mời có hạn và kiểm tra lại lịch học.

Toàn bộ quy định dưới đây là dữ liệu giả lập của **Trường Minh Sơn**, theo **chính sách HV-2026.1**, áp dụng cho **kỳ 2026-1**. Mọi giờ đều theo **UTC+7**. Không suy rộng thành quy định chung của các trường khác.

Mã bộ tình huống: **hoc-phan-csdl**. Bài chỉ sử dụng các nhánh liên quan đến đăng ký suất cuối; không gộp những ca học vụ độc lập vào số lượng chỗ của lớp.

## 2. Đề bài: dữ kiện được phép dùng

### 2.1. Dữ kiện chung

| Đối tượng | Dữ kiện |
|---|---|
| Học phần | Cơ sở dữ liệu, viết tắt CSDL |
| Lớp học phần | CSDL-261-01, thuộc kỳ 2026-1 |
| Sức chứa | 40 chỗ; tại đầu mỗi ca có 39 sinh viên đã xác nhận |
| SV0241 | Theo chương trình CT2024; phải đạt HP101 |
| SV0242 | Theo chương trình CT2025; chấp nhận HP101 tương đương đã được duyệt |
| Nghĩa vụ tài chính | Cả hai không nợ |
| Phạm vi chính sách | Trường Minh Sơn, HV-2026.1 |

**Các ca A, B và C độc lập. Mỗi ca bắt đầu lại từ 39 xác nhận.** Không lấy kết quả tăng, giảm sĩ số của ca A làm đầu vào ca B hoặc C.

Để lập bảng sức chứa, giả định đầu mỗi ca không có lời mời giữ chỗ khác. Những mốc giờ minh họa thêm trong phần tự đối chiếu chỉ nhằm diễn giải, không phải dữ kiện mới của đề.

### 2.2. Ca A: tranh suất cuối và nhận chỗ từ danh sách chờ

- Cả SV0241 và SV0242 đều đủ điều kiện tại lúc xét, không trùng lịch.
- Thứ tự yêu cầu hợp lệ là **501 của SV0241**, sau đó **502 của SV0242**.
- Yêu cầu 501 nhận chỗ thứ 40. Yêu cầu 502 vào danh sách chờ.
- SV0241 rút lúc **10:00**.
- Trường mời người đầu danh sách chờ và giữ chỗ **30 phút**.
- SV0242 có thể nhận trước **10:30** nếu vẫn đủ điều kiện.

### 2.3. Ca B: công nhận tương đương chưa có hiệu lực

- SV0242 nộp yêu cầu lúc **08:55**.
- Công nhận HP101 tương đương có hiệu lực từ **09:00**.
- Yêu cầu lúc 08:55 không được giữ chỗ, không tự vào danh sách chờ.
- SV0242 được nộp lại lúc **09:01**; xét yêu cầu mới theo thời điểm nộp.

### 2.4. Ca C: phát hiện trùng lịch khi mời

- Tại lúc mời SV0242, phần thực hành của lớp diễn ra **thứ Ba, 08:00–10:00**.
- Sinh viên có một môn khác **thứ Ba, 09:00–11:00**, trong cùng thời gian học có giao nhau.
- Không xác nhận SV0242 vào lớp đang trùng lịch.
- **Lớp 02** học **thứ Tư**, còn **2 chỗ**.
- Muốn chuyển sang lớp 02 phải kiểm tra lại điều kiện và có sự đồng ý của SV0242.

Dữ kiện ca C không cung cấp thứ tự toàn bộ danh sách chờ hay quy tắc giữ lại thứ hạng khi sinh viên bị trùng lịch. Không tự tạo kết quả cho những phần này.

## 3. Nhiệm vụ cho người học

Trước khi đọc phần tự đối chiếu, hãy lập một phương án nghiệp vụ có đủ:

1. Phân biệt học phần, lớp học phần, kỳ học, lần đăng ký và lần thi trong tình huống.
2. Xác định căn cứ xét HP101 cho từng sinh viên; nêu vì sao không dùng một điều kiện chung cho cả CT2024 và CT2025.
3. Lập bảng quyết định và bảng biến động chỗ cho ca A, kể cả lời mời từ 10:00 đến trước 10:30.
4. Giải thích cách ngăn hai yêu cầu cùng nhận chỗ thứ 40 dù cả hai cùng nhìn thấy còn chỗ.
5. Chốt kết quả của yêu cầu 08:55 và yêu cầu nộp lại 09:01 trong ca B.
6. Chỉ ra khoảng trùng lịch ở ca C và điều kiện để đề xuất lớp 02 thành một đăng ký đã xác nhận.
7. Viết các tiêu chí chấp nhận, thông báo cho sinh viên và bằng chứng cần lưu.

Đầu ra không được chỉ ghi “ai nhanh hơn thì được”. Phải xác định nhanh hơn theo sự kiện nào, điều kiện nào đã được xét và chỗ đang ở trạng thái nào.

---

## 4. Tự đối chiếu: xác định đúng đối tượng và căn cứ học vụ

### 4.1. Những đối tượng không được đánh đồng

| Đối tượng | Ý nghĩa trong bài | Sai sót nếu đánh đồng |
|---|---|---|
| Học phần CSDL | Nội dung học thuộc chương trình đào tạo | Cho rằng đủ điều kiện học CSDL thì tự động có chỗ trong mọi lớp CSDL |
| Lớp học phần CSDL-261-01 | Một lần mở học phần trong kỳ, có lịch và sức chứa riêng | Dùng tổng chỗ của các lớp để xác nhận vào lớp 01 đã đầy |
| Kỳ học 2026-1 | Bối cảnh mở lớp, đăng ký và áp dụng chính sách | Lấy kết quả phân bổ của kỳ khác để xác định chỗ kỳ này |
| Lần đăng ký | Một yêu cầu của một sinh viên vào một lớp học phần, có thời điểm và kết quả | Ghi đè yêu cầu cũ, mất bằng chứng vì sao lần 08:55 không đạt |
| Lần thi | Một lần dự thi hoặc kết quả thi được quản lý theo quy định riêng | Coi việc bấm đăng ký học phần là đã phát sinh một lần thi |
| Công nhận tương đương | Quyết định học vụ được dùng làm bằng chứng đáp ứng điều kiện khi có hiệu lực | Coi yêu cầu đang chờ duyệt hoặc quyết định chưa hiệu lực là đã đủ điều kiện |

501 và 502 là các yêu cầu của ca A theo thứ tự đã cho. Chúng không phải số thứ tự sinh viên, số chỗ ngồi, mã lần thi hay điểm số ưu tiên có thể mang sang mọi ca.

### 4.2. Kiểm chứng theo chương trình áp dụng cho khóa

Đối với **SV0241**, dùng CT2024 để kiểm tra việc đạt HP101. Đối với **SV0242**, dùng CT2025 để xác định công nhận tương đương nào được chấp nhận. Không tự thay CT2024 bằng CT2025 chỉ vì hai sinh viên cùng xin học CSDL.

Một kết luận “đủ điều kiện” phải truy được ít nhất:

- Sinh viên đang theo chương trình nào và chương trình đó có áp dụng cho khóa của sinh viên không.
- Điều kiện tiên quyết CSDL trong đúng chương trình đó.
- Bằng chứng đạt HP101 hoặc quyết định công nhận tương đương tương ứng.
- Trạng thái phê duyệt và thời điểm hiệu lực của bằng chứng.
- Thời điểm đang xét, kỳ học, cơ sở đào tạo và phiên bản chính sách.
- Tình trạng nợ và lịch học đang có hiệu lực tại thời điểm xét.

Ca A đã cho cả hai đủ điều kiện, nên không được đổi kết quả thành từ chối SV0242 chỉ vì không có một bản ghi điểm HP101 giống SV0241. CT2025 cho phép một con đường đáp ứng điều kiện khác, miễn công nhận tương đương hợp lệ và đã có hiệu lực.

Không tự đặt thêm hạn mức tín chỉ, diện ưu tiên hay quyền bỏ qua trùng lịch trong bài. Nếu triển khai thật, các điều kiện bổ sung phải được Trường Minh Sơn xác nhận và đưa vào đúng phiên bản chính sách.

## 5. Quy tắc phân bổ và trạng thái cần giữ nhất quán

### 5.1. Các quy tắc được rút ra từ tình huống

| Mã | Quy tắc của Trường Minh Sơn trong bài |
|---|---|
| R1 | Xét điều kiện theo chương trình của sinh viên và bằng chứng có hiệu lực tại thời điểm xét |
| R2 | Ở ca A, thứ tự hợp lệ là 501 rồi 502; khi chỉ còn một chỗ, 501 được xác nhận trước |
| R3 | Yêu cầu đủ điều kiện nhưng hết chỗ có thể vào danh sách chờ theo dữ kiện ca A; chờ không đồng nghĩa đã có quyền học |
| R4 | Khi 501 rút lúc 10:00, mời người đầu danh sách chờ; lời mời giữ một chỗ trong 30 phút |
| R5 | Người được mời chỉ được xác nhận trước 10:30 nếu vẫn đáp ứng điều kiện; hết hạn không được dùng lời mời cũ để nhận chỗ |
| R6 | Không đạt điều kiện lúc 08:55 ở ca B thì không giữ chỗ, không tự vào danh sách chờ và không tự chuyển sang đủ điều kiện lúc 09:00 |
| R7 | Phát hiện trùng lịch ở ca C thì không xác nhận; lớp khác cần được kiểm tra lại và sinh viên đồng ý |

“Đã duyệt” và “đã có hiệu lực” phải được kiểm tra riêng. Một quyết định có thể đã được phê duyệt nhưng chưa được dùng để đáp ứng điều kiện ở thời điểm trước ngày, giờ hiệu lực.

### 5.2. Trạng thái của yêu cầu đăng ký

Một mô hình nghiệp vụ đủ cho bài:

```mermaid
flowchart TD
    A["Tiếp nhận một yêu cầu đăng ký"] --> B["Chọn chương trình và kiểm tra bằng chứng tại mốc xét"]
    B --> C{"Đủ điều kiện học vụ, tài chính và lịch?"}
    C -->|Không| D["Không chấp nhận, không giữ chỗ và không tự vào hàng chờ"]
    C -->|Có| E["Xét thứ tự hợp lệ, chỗ giữ và quyền của hàng chờ"]
    E -->|Được phân bổ| F["Xác nhận một đăng ký còn hiệu lực"]
    E -->|Hết chỗ và ca cho phép chờ| G["Ghi vị trí hàng chờ, chưa cấp quyền học"]
    G -->|Đến lượt và có chỗ| H["Giữ chỗ và tạo lời mời có hạn"]
    H --> I{"Nhận trước khi lời mời hết hạn?"}
    I -->|Không| J["Hết hạn, xử lý chỗ giữ đúng chính sách"]
    I -->|Có| K["Kiểm tra lại điều kiện và hiệu lực chỗ giữ"]
    K --> L{"Kiểm tra lại đạt?"}
    L -->|Có| F
    L -->|Không| M["Không xác nhận, xử lý lời mời theo quy định đã chốt"]
    F -->|Rút hợp lệ| N["Trả chỗ và phục vụ người đầu hàng theo quy tắc"]
    N --> G
```

Đây là mô hình diễn giải, không phải danh mục trạng thái bắt buộc cho mọi trường. “Hết hạn lời mời” không tự trả lời việc sinh viên có được xếp lại cuối hàng hay mất quyền chờ. Những chuyển tiếp đó phải có quy định riêng, không suy từ một cái tên trạng thái.

Với ca A, có thể theo dõi yêu cầu 502 từ “đang chờ” sang “được mời”, rồi “đã xác nhận”. Không cần tạo một đăng ký đã xác nhận thứ hai chỉ vì có thao tác nhận lời mời.

### 5.3. Phương trình sức chứa

Gọi:

- **C**: số đăng ký đã xác nhận còn hiệu lực.
- **H**: số chỗ đang được giữ bởi các lời mời còn hiệu lực, chưa chuyển thành xác nhận.
- **F**: số chỗ có thể phân bổ thêm.

```text
C + H ≤ 40
F = 40 − C − H
```

Danh sách chờ không làm tăng C. Lời mời giữ chỗ làm tăng H, không làm tăng C. Khi người được mời nhận hợp lệ, H giảm 1 và C tăng 1; tổng chỗ bị chiếm dụng không tăng thêm.

Nếu chỉ tính C mà bỏ H, hệ thống có thể hiển thị còn một chỗ cho người mới trong khi suất đó đang được giữ cho SV0242. Đó là lỗi phân bổ, dù số “đã xác nhận” chưa vượt 40 ở thời điểm hiển thị.

## 6. Sản phẩm mẫu: hồ sơ phân bổ suất thứ 40 của ca A

### 6.1. Hai yêu cầu không được cùng dùng một ảnh chụp sĩ số

Hai sinh viên có thể cùng thấy màn hình “còn 1 chỗ”. Màn hình chỉ là thông tin tại một thời điểm, không phải cam kết cấp chỗ.

Kết quả phải được quyết định ở bước **ghi nhận phân bổ chỗ có kiểm tra sức chứa nhất quán**:

1. Xét điều kiện SV0241 và SV0242 bằng đúng căn cứ học vụ.
2. Xử lý theo thứ tự hợp lệ đã cho: 501 trước, 502 sau.
3. 501 được xác nhận khi C = 39 và chưa có chỗ giữ khác.
4. Sau xác nhận 501, C = 40. 502 không thể được xác nhận thêm; 502 vào danh sách chờ.
5. Phản hồi cho mỗi sinh viên phải khớp với kết quả đã ghi nhận.

Việc kiểm tra còn chỗ và ghi nhận chiếm chỗ phải tạo thành một quyết định không thể bị hai yêu cầu cùng vượt qua. Chọn cơ chế kỹ thuật cụ thể thuộc thiết kế hệ thống; yêu cầu nghiệp vụ là **không vượt 40 và không đảo thứ tự đã được công nhận**.

Không dùng giờ bấm nút trên máy sinh viên hoặc thời gian email đến làm căn cứ thay thế thứ tự 501, 502. Với hệ thống thật, Trường cần chốt quy tắc tạo thứ tự tiếp nhận và cách phá hòa; trong ca A, đề đã cung cấp thứ tự nên không cần tự đặt thêm ưu tiên.

### 6.2. Bảng biến động chỗ

| Sự kiện | C | H | F | SV0241 / yêu cầu 501 | SV0242 / yêu cầu 502 |
|---|---:|---:|---:|---|---|
| Bắt đầu ca A | 39 | 0 | 1 | Chưa được cấp suất cuối | Chưa được cấp suất cuối |
| Xử lý 501 hợp lệ | 40 | 0 | 0 | Đã xác nhận | Chưa xét hoặc đang xử lý |
| Xử lý 502 hợp lệ sau 501 | 40 | 0 | 0 | Đã xác nhận | Đang chờ |
| 501 rút lúc 10:00 và giữ chỗ cho lời mời đầu hàng | 39 | 1 | 0 | Đã rút | Được mời, hạn 10:30 |
| 502 nhận hợp lệ trước 10:30 | 40 | 0 | 0 | Đã rút | Đã xác nhận |

Dòng cuối là một nhánh có điều kiện, không phải kết quả chắc chắn chỉ vì lời mời đã gửi. Ví dụ, nếu SV0242 nhận lúc 10:20 và vẫn đủ điều kiện thì kết quả là C = 40, H = 0.

Khi 501 rút, quyền giữ chỗ cho người đầu hàng phải được bảo vệ trước yêu cầu đến sau. Nếu việc tạo lời mời chạy sau sự kiện rút, khoảng xử lý đó vẫn không được cho phép người mới chen vào suất dành cho hàng chờ. Rút và chọn người nhận chỗ cần có thứ tự nghiệp vụ nhất quán; không bắt buộc đồng nghĩa với gửi thông báo tức thời trong cùng một thao tác kỹ thuật.

### 6.3. Hạn nhận lời mời và kiểm tra lại

Trong bài, “trước 10:30” được diễn giải là khoảng **từ 10:00 đến trước 10:30**, không bao gồm đúng 10:30. Thời điểm dùng để xét là lúc hệ thống tiếp nhận và chấp nhận thao tác nhận chỗ, không phải lúc sinh viên mở thông báo.

Tại lần nhận lời mời, phải xác minh:

- Lời mời còn hiệu lực, đúng SV0242 và đúng CSDL-261-01.
- Chỗ giữ chưa bị sử dụng, hủy hoặc hết hạn.
- Sinh viên vẫn đủ điều kiện theo CT2025 và HV-2026.1.
- Không phát sinh nợ hoặc trùng lịch làm mất điều kiện.
- Yêu cầu chưa được xác nhận trước đó.

Nếu SV0242 không nhận đúng hạn, lời mời cũ hết hiệu lực và H giảm 1. Khi không có người chờ đủ điều kiện khác và không có biến động khác, C = 39, H = 0, F = 1. Nếu có người tiếp theo, xét và giữ chỗ theo danh sách chờ; đề không cung cấp người đó nên không được tự ghi một sinh viên khác đã xác nhận.

Thông báo gửi chậm hoặc chưa đọc không tự kéo dài thời hạn. Nếu Trường muốn hạn tính từ thời điểm gửi thành công, đó là quy định cần chốt riêng; không âm thầm đổi mốc 10:00–10:30 của ca A.

### 6.4. Yêu cầu gửi lại không được tạo thêm chỗ

Sinh viên có thể nhấn nhận hai lần hoặc ứng dụng gửi lại khi mạng chậm. Với cùng thao tác và cùng lời mời đã được xử lý, kết quả phải là một lần xác nhận duy nhất, một lần chuyển H sang C.

Tương tự, xử lý lặp sự kiện rút 501 không được trả hai chỗ hoặc tạo hai lời mời cùng chiếm suất thứ 40. Đây là điều kiện bảo vệ tính đúng của sĩ số, không phải một hình thức ưu tiên mới.

### 6.5. Phiếu đầu ra và ba lựa chọn thiết kế

Phiếu học tập **PX-CSDL-A-01** dưới đây tổng hợp một nhánh đầu-cuối của chính ca A. Mã phiếu chỉ phục vụ đối chiếu trong bài. Nhánh nhận lúc 10:20 dùng mốc minh họa đã nêu ở mục 6.2, với điều kiện SV0242 vẫn đạt mọi kiểm tra; không lấy kết quả này làm đầu vào ca B hoặc C.

| Thành phần phiếu | Kết quả và căn cứ cần kiểm chứng |
|---|---|
| Phạm vi | Trường Minh Sơn; HV-2026.1; kỳ 2026-1; CSDL-261-01; giờ UTC+7 |
| Điều kiện học vụ | SV0241 theo CT2024 đạt HP101; SV0242 theo CT2025 có công nhận tương đương hợp lệ; ở ca A cả hai không nợ và không trùng lịch |
| Phân bổ ban đầu | 39 xác nhận, không có chỗ giữ khác; 501 được xử lý trước 502; chỉ SV0241 nhận suất thứ 40 |
| Quyền của yêu cầu 502 | Đang chờ sau khi lớp đầy; không có quyền học hay chỗ giữ chỉ từ việc đang chờ |
| Chuyển tiếp lúc 10:00 | Ghi 501 rút đúng một lần; C = 39, H = 1, F = 0 sau khi giữ suất cho lời mời SV0242 đầu hàng |
| Chuyển tiếp lúc nhận 10:20 | Kiểm tra lời mời còn hiệu lực, đúng người/lớp, điều kiện và chỗ giữ; chuyển H thành C đúng một lần |
| Kết quả cuối của nhánh | SV0241 đã rút, SV0242 đã xác nhận; C = 40, H = 0, F = 0; không phát sinh đăng ký hoặc quyền học thứ hai do tin lặp |
| Đầu ra cá nhân | Thông báo 501 đã rút và 502 đã xác nhận theo kết quả thực tế; không đưa lịch hay căn cứ HP101 của người khác vào thông báo |
| Bằng chứng liên kết | Yêu cầu 501/502, thứ tự hợp lệ, chương trình, căn cứ tiên quyết, lần rút, lời mời, hạn nhận, lần kiểm tra lại và C/H/F trước–sau |

Ba lựa chọn thiết kế cần bảo vệ khi nghiệm thu:

1. **Tính chỗ giữ riêng với xác nhận.** Lúc 10:00 có 39 xác nhận nhưng không còn suất tự do; lưu H = 1 ngăn người đến sau dùng suất dành cho người đầu hàng. Giữ bất biến C + H ≤ 40 tốt hơn chỉ kiểm tra C ≤ 40.
2. **Liên kết nhận lời mời với chính yêu cầu 502 và quyền giữ chỗ.** Việc gửi lại cùng thao tác trả lại kết quả đã xử lý thay vì tăng C hoặc tạo quyền học lần nữa; nộp mới sau thay đổi điều kiện là trường hợp khác.
3. **Giữ căn cứ theo thời điểm, chương trình và phiên bản chính sách.** Phiếu giải thích được vì sao ca A dùng hai cách đạt tiên quyết khác nhau, còn yêu cầu 08:55 ở ca B không hợp lệ. Không dùng trạng thái hiện tại để sửa lại thứ tự lịch sử.

**Nhánh ngoại lệ.** Trong nhánh độc lập của ca A, nếu không nhận trước 10:30 thì lời mời cũ hết hiệu lực; khi không có người chờ đủ điều kiện khác và không có biến động khác, kết quả là C = 39, H = 0, F = 1. Không tự tạo một người kế tiếp hoặc kéo dài hạn vì thông báo đến muộn. Nếu kiểm tra lại phát hiện trùng lịch như ca C, không chuyển H thành C; lưu lý do và chuyển phần xử lý lời mời/chỗ giữ theo chính sách đã được Trường chốt, không bịa quy tắc mất lượt.

## 7. Giải ca B: thời điểm hiệu lực không được sửa lại thứ tự lịch sử

| Mốc | Căn cứ tại mốc đó | Kết luận |
|---|---|---|
| 08:55 | Công nhận tương đương chưa có hiệu lực | Không đạt điều kiện; không giữ chỗ, không tự vào hàng chờ |
| 09:00 | Công nhận bắt đầu có hiệu lực | Bằng chứng học vụ thay đổi hiệu lực, nhưng không tự phục hồi yêu cầu 08:55 |
| 09:01 | Sinh viên nộp một yêu cầu mới | Kiểm tra lại đầy đủ và xét theo thời điểm nộp mới |

Không được sửa yêu cầu 08:55 thành đã hợp lệ từ 08:55. Làm vậy sẽ cấp một vị trí sớm hơn thời điểm sinh viên đáp ứng điều kiện, ảnh hưởng người khác đã đăng ký hợp lệ trong khoảng đó.

Cũng không được kết luận chắc chắn SV0242 nhận chỗ thứ 40 lúc 09:01 chỉ từ dữ kiện “bắt đầu ca có 39 xác nhận”. Đề không cho biết mọi biến động từ đầu ca đến 09:01:

- Nếu tại lúc phân bổ yêu cầu mới vẫn còn một chỗ khả dụng và không có quyền ưu tiên hàng chờ phải phục vụ trước, có thể xác nhận.
- Nếu chỗ đã hết, xử lý theo quy tắc danh sách chờ được áp dụng tại thời điểm đó.
- Nếu có điều kiện khác thay đổi, phản hồi đúng nguyên nhân không đạt.

Bằng chứng phải liên kết yêu cầu mới với quyết định công nhận đã có hiệu lực, đồng thời giữ nguyên kết quả không được chấp nhận của lần 08:55. Nộp lại sau khi điều kiện thay đổi là một lần đăng ký mới, khác với gửi lại cùng một thao tác do lỗi mạng.

## 8. Giải ca C: chỗ trống không làm mất điều kiện trùng lịch

### 8.1. Xác định khoảng giao nhau

```text
Thực hành CSDL: thứ Ba 08:00 ─────── 10:00
Môn đang có:           thứ Ba 09:00 ─────── 11:00
Khoảng trùng:                09:00 ─ 10:00
```

Hai hoạt động giao nhau trong một giờ. Chỉ kiểm tra buổi lý thuyết mà bỏ thực hành sẽ cho kết quả sai.

Phải đối chiếu đủ thứ, khung giờ và phạm vi ngày hoặc tuần học có hiệu lực. Trong ca C, đề đã xác định hai lịch cùng thời gian học có giao nhau, nên kết luận là **không xác nhận SV0242 vào lớp đang trùng lịch**.

Ngay cả khi lời mời từng được tạo lúc sinh viên đủ điều kiện, kết quả kiểm tra mới vẫn phải ngăn xác nhận. Không coi “đã được mời” là quyền miễn kiểm tra lịch.

### 8.2. Lớp 02 là một phương án, chưa phải một đăng ký mới

Lớp 02 học thứ Tư và còn hai chỗ tại thời điểm quan sát. Hai dữ kiện đó chưa đủ để tự chuyển sinh viên.

Trình tự xử lý đề xuất:

1. Thông báo rõ SV0242 không được xác nhận vào lớp 01 vì trùng phần thực hành thứ Ba.
2. Đưa lớp 02 thành lựa chọn, hiển thị lịch và thông tin lớp cần thiết để sinh viên quyết định.
3. Kiểm tra lại toàn bộ lịch lớp 02 với lịch hiện có; thứ Tư chỉ loại được xung đột đang biết vào thứ Ba, không bảo đảm không có xung đột khác.
4. Kiểm tra điều kiện học vụ, tình trạng tài chính và chỗ khả dụng tại lúc phân bổ.
5. Chỉ thực hiện chuyển hoặc đăng ký lớp 02 sau khi SV0242 đồng ý.
6. Ghi nhận đúng một kết quả hợp lệ; không để sinh viên đồng thời chiếm chỗ ở cả hai lớp do xử lý dở dang.

Đề không cho một thời hạn giữ hai chỗ của lớp 02. Vì vậy, không hứa “hai chỗ đã dành riêng cho bạn” và không bảo đảm lớp còn chỗ khi sinh viên phản hồi muộn.

Với lời mời lớp 01 không thể xác nhận, cần lưu kết quả kiểm tra lại và xử lý chỗ giữ theo chính sách đã được Trường phê duyệt. Ca này chưa quy định sinh viên mất lượt, được giữ thứ hạng hay chuyển sang danh sách chờ khác. Đó là điểm cần chốt trước triển khai, không phải quyền tự quyết của hệ thống.

## 9. Bảng quyết định tổng hợp

| Tình trạng tại lần xét | Chỗ / lời mời | Quyết định |
|---|---|---|
| Ca A: 501 đủ điều kiện, đứng trước 502 | Còn suất cuối | Xác nhận SV0241, C thành 40 |
| Ca A: 502 đủ điều kiện, sau 501 | Đã hết chỗ | Đưa SV0242 vào hàng chờ, không cấp quyền học |
| Ca A: 501 rút 10:00, 502 đầu hàng | Một chỗ được trả | Mời SV0242, giữ chỗ đến trước 10:30 |
| 502 nhận trước 10:30, kiểm tra lại đạt | Lời mời còn hiệu lực | Chuyển chỗ giữ thành xác nhận |
| 502 nhận đúng hoặc sau 10:30 | Lời mời cũ hết hạn | Không xác nhận bằng lời mời cũ |
| Ca B: nộp 08:55, công nhận hiệu lực 09:00 | Dù đang còn chỗ | Không giữ chỗ, không tự vào hàng chờ |
| Ca B: nộp mới 09:01 | Xét lại tình trạng tại lần nộp mới | Không bảo lưu thứ tự 08:55 |
| Ca C: kiểm tra lại thấy trùng thứ Ba 09:00–10:00 | Dù có lời mời | Không xác nhận lớp 01 |
| Ca C: lớp 02 còn chỗ, sinh viên chưa đồng ý | Chưa đủ căn cứ chuyển | Chỉ đề xuất; không tự chuyển |
| Ca C: sinh viên đồng ý lớp 02 | Phải kiểm tra lại trước khi phân bổ | Chỉ xác nhận khi điều kiện và chỗ đều còn hợp lệ |

## 10. Tiêu chí chấp nhận để kiểm chứng phương án

### AC1. Tranh suất cuối không vượt sĩ số

**Cho trước** ca A có 39 xác nhận, không có chỗ giữ khác; cả hai đủ điều kiện; thứ tự 501 trước 502.  
**Khi** hai yêu cầu được xử lý đồng thời hoặc rất gần nhau.  
**Thì** chỉ 501 được xác nhận, 502 chờ; C = 40, H = 0. Không có thời điểm ghi nhận hợp lệ nào C + H > 40.

### AC2. Rút và mời đúng người

**Cho trước** 501 đã xác nhận và 502 là người đầu hàng.  
**Khi** 501 rút lúc 10:00.  
**Thì** C giảm còn 39, một chỗ được giữ cho lời mời 502 đến trước 10:30; yêu cầu mới không chen vào suất đã dành cho người đầu hàng.

### AC3. Nhận lời mời đúng hạn và xử lý lặp

**Cho trước** 502 có lời mời còn hiệu lực và vẫn đủ điều kiện.  
**Khi** hệ thống nhận thao tác nhận chỗ lúc 10:20, rồi nhận lại cùng thao tác.  
**Thì** 502 được xác nhận đúng một lần; kết quả cuối C = 40, H = 0, không tăng thêm do gửi lặp.

Mốc 10:20 là ví dụ kiểm thử nằm trong hạn, không thay mốc của đề.

### AC4. Không nhận bằng lời mời đã hết hạn

**Cho trước** lời mời 502 hết hạn lúc 10:30 và chưa được nhận.  
**Khi** hệ thống xét thao tác nhận tại đúng 10:30 hoặc sau đó.  
**Thì** không chuyển lời mời cũ thành xác nhận; xử lý giải phóng chỗ giữ không tạo chỗ trùng hoặc số âm khi sự kiện hết hạn chạy lặp.

### AC5. Không dùng trước quyết định công nhận

**Cho trước** công nhận HP101 tương đương của SV0242 có hiệu lực 09:00.  
**Khi** xét yêu cầu 08:55.  
**Thì** không giữ chỗ và không tự vào hàng chờ. Đến 09:00 không tự xác nhận. Yêu cầu mới 09:01 phải có kết quả xét mới, không lấy thứ tự 08:55.

### AC6. Kiểm tra lại phát hiện phần thực hành

**Cho trước** ca C có thực hành thứ Ba 08:00–10:00 trùng môn thứ Ba 09:00–11:00.  
**Khi** xét lời mời cho SV0242.  
**Thì** không xác nhận lớp 01; lý do chỉ rõ khoảng 09:00–10:00 và hoạt động bị trùng.

### AC7. Chuyển lớp cần đồng ý và chỗ thực tế

**Cho trước** lớp 02 học thứ Tư, đang còn hai chỗ.  
**Khi** SV0242 chưa đồng ý.  
**Thì** không tự tạo xác nhận lớp 02. Nếu sinh viên đồng ý sau đó, phải kiểm tra lại điều kiện, lịch và chỗ trước khi ghi nhận; không bảo đảm từ số chỗ quan sát trước đó.

### AC8. Dùng đúng chương trình của sinh viên

**Cho trước** SV0241 theo CT2024 và SV0242 theo CT2025.  
**Khi** kiểm chứng tiên quyết CSDL.  
**Thì** có thể truy được căn cứ CT2024 cho kết quả HP101 của SV0241 và căn cứ CT2025 cho công nhận tương đương của SV0242; không thay cả hai bằng một quy tắc chung không có nguồn.

## 11. Thông báo và dấu vết học vụ

### 11.1. Nội dung sinh viên cần nhận

Thông báo phải dùng đúng trạng thái đã ghi nhận, không chỉ dùng thông điệp “xử lý thành công”.

- **SV0241 sau 501:** “Bạn đã được xác nhận vào CSDL-261-01, kỳ 2026-1.”
- **SV0242 sau 502:** “Lớp CSDL-261-01 đã đủ 40 chỗ. Bạn đang trong danh sách chờ, chưa được xác nhận vào lớp.”
- **Lời mời ca A:** “Có chỗ cho bạn tại CSDL-261-01. Chỗ được giữ từ 10:00 đến trước 10:30, UTC+7. Bạn cần nhận trong hạn và vẫn đáp ứng điều kiện đăng ký.”
- **Ca B lúc 08:55:** “Yêu cầu chưa được chấp nhận vì công nhận HP101 tương đương có hiệu lực từ 09:00. Yêu cầu này không giữ chỗ và không đưa bạn vào danh sách chờ. Bạn có thể nộp lại khi công nhận đã có hiệu lực.”
- **Ca C:** “Chưa thể xác nhận lớp 01 vì thực hành thứ Ba 08:00–10:00 trùng môn đang học 09:00–11:00. Lớp 02 học thứ Tư đang còn hai chỗ tại thời điểm kiểm tra; việc chuyển cần bạn đồng ý và được kiểm tra lại.”

Không đưa mã sinh viên, lịch học hay kết quả tiên quyết của người khác vào thông báo cá nhân. Sinh viên cần biết kết quả của mình; cán bộ được phân quyền mới cần xem hồ sơ đối chiếu giữa hai yêu cầu.

### 11.2. Bằng chứng cần lưu

| Nhóm bằng chứng | Dữ liệu cần truy lại |
|---|---|
| Bối cảnh | Trường Minh Sơn, kỳ 2026-1, HV-2026.1, múi giờ |
| Hồ sơ áp dụng | Mã sinh viên, khóa và chương trình đang dùng |
| Điều kiện tiên quyết | Kết quả HP101 hoặc tham chiếu quyết định tương đương; trạng thái duyệt và thời điểm hiệu lực |
| Yêu cầu | Mã lần đăng ký, thời điểm tiếp nhận, thứ tự hợp lệ, lớp đích |
| Kết quả kiểm tra | Đạt hoặc không đạt, lý do, thời điểm, lịch học và tình trạng nợ được đối chiếu |
| Chỗ | C và H trước/sau quyết định, liên kết lời mời với chỗ giữ |
| Danh sách chờ | Thứ tự và căn cứ chọn người được mời; lịch sử chuyển trạng thái |
| Lời mời | Người nhận, lớp, thời điểm bắt đầu, hạn nhận, kết quả nhận hoặc hết hạn |
| Rút và chuyển lớp | Yêu cầu rút, thời điểm hiệu lực, sự đồng ý chuyển lớp và kết quả phân bổ mới |
| Thông báo | Nội dung, thời điểm gửi và kết quả gửi; tách biệt với thời điểm lời mời có hiệu lực |

Không sửa mất dấu vết cũ khi yêu cầu mới được chấp nhận. Dữ liệu lịch sử phải giải thích được: vì sao 501 nhận chỗ trước 502, vì sao 08:55 chưa hợp lệ, và vì sao một lời mời có thể không trở thành xác nhận.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Cả hai yêu cầu đều dùng ảnh màn hình “còn 1 chỗ” để xác nhận | Sĩ số có thể thành 41 hoặc người sau được cấp trước dù thứ tự hợp lệ đã chốt | Tại quyết định phân bổ phải đối chiếu lại chỗ thực tế và thứ tự 501 trước 502; chỉ một xác nhận chiếm suất cuối |
| Lấy 40 − C làm số chỗ trống mà không trừ H | Lúc C = 39, H = 1 vẫn cho người mới dùng suất đang giữ cho người đầu hàng | Tính F = 40 − C − H; kiểm chứng bằng ca rút lúc 10:00 và lời mời chưa được nhận |
| Dùng cùng điều kiện “phải có điểm HP101” cho cả hai sinh viên | Từ chối sai SV0242 dù CT2025 chấp nhận công nhận tương đương hợp lệ | Truy căn cứ của đúng chương trình và thời điểm hiệu lực; không tự đổi điều kiện cho CT2024 hoặc CT2025 |
| Khôi phục yêu cầu 08:55 thành hợp lệ khi đồng hồ sang 09:00 | Cấp một thứ tự sớm hơn lúc đáp ứng điều kiện, làm sai công bằng của hàng đăng ký | Giữ kết quả từ chối cũ; tiếp nhận lần nộp mới lúc 09:01 và kiểm tra đầy đủ tại lần đó |
| Xem 10:30 là còn trong hạn hoặc tự gia hạn vì thông báo chậm | Nhận lời mời ngoài khoảng đã quy định, xâm phạm quyền phân bổ tiếp theo | Dùng khoảng từ 10:00 đến trước 10:30; tại đúng hạn không xác nhận bằng lời mời cũ, xử lý hết hạn không lặp tác động |
| Bỏ phần thực hành khỏi đối chiếu lịch hoặc tự chuyển lớp 02 | Xác nhận lớp trùng thứ Ba hoặc phân bổ lớp khác khi sinh viên chưa đồng ý | Kiểm tra đầy đủ thời gian học có giao nhau; chỉ đề xuất lớp 02 và kiểm tra lại toàn bộ điều kiện/chỗ sau đồng ý |
| Gửi lại thao tác rút hoặc nhận làm thay đổi C/H lần nữa | Một yêu cầu nghiệp vụ sinh nhiều lần trả chỗ, nhiều lời mời hoặc nhiều quyền học | Liên kết đúng yêu cầu, lời mời và kết quả đã xử lý; tin lặp không làm tăng/giảm chỗ lần hai, nhưng yêu cầu mới vẫn phải được xét |

## Bài thực hành

Bốn bài sau là các bộ kiểm thử **độc lập** của hoc-phan-csdl tại Trường Minh Sơn, HV-2026.1, kỳ 2026-1, giờ UTC+7. Không cộng kết quả giữa các bài; các dữ kiện bổ sung được ghi rõ chỉ nhằm chốt đầu ra kiểm thử, không sửa quy chế của bộ gốc.

### Bài 1. Lập sổ biến động của nhánh nhận đúng hạn

Dùng ca A: CSDL-261-01 có 40 chỗ, đầu ca C = 39, H = 0; cả hai đủ điều kiện và không trùng lịch; thứ tự hợp lệ 501/SV0241 rồi 502/SV0242. Xử lý hai yêu cầu, SV0241 rút lúc 10:00 và lời mời dành cho SV0242 đầu hàng có hạn 30 phút. Nhánh kiểm thử bổ sung: hệ thống nhận thao tác nhận chỗ của SV0242 lúc 10:20, kiểm tra lại vẫn đạt; sau đó nhận lại chính thao tác đó.

Yêu cầu: lập bảng C/H/F và trạng thái của hai yêu cầu ở từng sự kiện; ghi hai bất biến phát hiện cấp trùng; viết thông báo cuối cho SV0242 và danh sách căn cứ cần truy lại.

### Bài 2. Đúng ranh giới hết hạn và sự kiện lặp

Bộ kiểm thử độc lập lại dùng ca A, từ C = 39, H = 0 và thứ tự 501 rồi 502. Sau xác nhận 501, chờ 502 và rút 501 lúc 10:00, SV0242 được mời đến trước 10:30. SV0242 chưa nhận trước hạn; thao tác nhận đầu tiên đến **đúng 10:30**, rồi tác vụ hết hạn được xử lý hai lần. Giả định riêng cho bài: không có người chờ đủ điều kiện khác, không có biến động đăng ký khác trong đoạn kiểm thử.

Yêu cầu: nêu lời mời có cho phép xác nhận không; lập kết quả C/H/F sau xử lý hạn; giải thích kết quả sau tác vụ hết hạn thứ hai; nêu hai bằng chứng cần giữ khi người học phản ánh thông báo đến muộn.

### Bài 3. Một lần không hợp lệ và một lần nộp mới

Dùng riêng ca B: SV0242 theo CT2025, công nhận HP101 tương đương có hiệu lực từ 09:00, nộp 08:55 rồi nộp lại 09:01. Đầu ca có 39 xác nhận nhưng không có ảnh chụp đầy đủ về chỗ giữ, hàng chờ và các thay đổi đến 09:01. Các điều kiện tài chính và lịch ở lúc nộp lại cũng phải được kiểm tra, không có chứng cứ mới để kết luận thay.

Yêu cầu: lập hai dòng lịch sử yêu cầu với kết quả có thể chốt; ghi rõ những điều chưa thể kết luận ở 09:01, dữ kiện cần đọc và ba nhánh xử lý hợp lệ. Giải thích vì sao gửi lại một thao tác và nộp mới sau đổi điều kiện không dùng cùng quy tắc chống tác động lặp.

### Bài 4. Thiết kế nghiệm thu lời mời có trùng lịch và phương án lớp khác

Dùng riêng ca C: khi mời SV0242, thực hành lớp 01 vào thứ Ba 08:00–10:00 trùng môn đã có thứ Ba 09:00–11:00 trong cùng thời gian học. Lớp 02 vào thứ Tư đang còn hai chỗ tại thời điểm quan sát; chưa có bằng chứng đồng ý chuyển, chưa biết mọi lịch hiện có hoặc khả dụng tại thời điểm phân bổ sau đó. Không có quy tắc đã được chốt về giữ lại thứ hạng khi lời mời lớp 01 không thể xác nhận.

Yêu cầu: lập ít nhất bốn tiêu chí Given–When–Then cho trùng lịch, chưa đồng ý, đồng ý nhưng dữ liệu/chỗ đã đổi và trường hợp đủ căn cứ để chuyển. Với mỗi tiêu chí, nêu đầu ra và điều không được tự suy. Bổ sung các bước kiểm soát để một lần chuyển không khiến người học chiếm hai chỗ hoặc mất lịch sử lời mời cũ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1.** Đầu ca: 39/0/1. Sau 501: 40/0/0, SV0241 xác nhận. Sau 502: 40/0/0, SV0242 chờ. Khi rút và giữ suất lúc 10:00: 39/1/0, 501 đã rút, 502 được mời. Sau nhận hợp lệ 10:20: 40/0/0, 502 xác nhận; sau nhận lặp vẫn 40/0/0. Hai bất biến là C + H ≤ 40 và mỗi quyền nhận của lời mời chỉ chuyển H sang C một lần. Thông báo cuối chỉ nêu SV0242 đã xác nhận vào CSDL-261-01 kỳ 2026-1. Giữ thứ tự 501/502, CT2024/CT2025 và căn cứ HP101, kiểm tra lại, lần rút, lời mời/hạn và các giá trị trước–sau để giải thích vì sao không tạo thêm chỗ.
2. **Bài 2.** Đúng 10:30 không còn trong khoảng nhận, nên không xác nhận bằng lời mời cũ. Sau hết hạn, C = 39, H = 0, F = 1 theo giả định không có người kế tiếp và không có biến động khác. Xử lý hết hạn lần hai không giảm H tiếp thành âm hoặc tạo thêm suất; cùng lời mời đã đóng chỉ có một tác động giải phóng. Giữ khoảng hiệu lực của lời mời và thời điểm hệ thống tiếp nhận thao tác; đồng thời giữ bằng chứng gửi/nhận thông báo để xử lý phản ánh. Thông báo chậm tự nó không sửa hạn.
3. **Bài 3.** Dòng 08:55: không đạt tại thời điểm xét, không giữ chỗ và không vào hàng chờ. Dòng 09:01: yêu cầu mới, được kiểm tra lại theo hiệu lực lúc này, không mang thứ tự 08:55. Đọc chương trình/căn cứ công nhận, lịch và nợ đang có hiệu lực, C/H và quyền hàng chờ tại lúc phân bổ. Nếu điều kiện đạt, có chỗ khả dụng và không có quyền hàng chờ phải phục vụ trước thì có thể xác nhận; nếu điều kiện đạt nhưng hết chỗ thì áp quy tắc chờ đang có hiệu lực; nếu điều kiện không đạt thì không chấp nhận và nêu đúng lý do. Không thể chốt chắc được chỗ chỉ từ ảnh đầu ca. Tin gửi lại cùng yêu cầu chỉ được một tác động; lần nộp mới sau đổi hiệu lực cần một kết quả kiểm tra và lịch sử riêng.
4. **Bài 4.** Bốn tiêu chí mẫu:
   - **Given** hai lịch thứ Ba giao nhau, **When** nhận lời mời lớp 01, **Then** không xác nhận; lý do nêu phần thực hành và khoảng 09:00–10:00, không viện dẫn lớp khác còn chỗ để bỏ trùng lịch.
   - **Given** lớp 02 được quan sát còn hai chỗ nhưng chưa có đồng ý, **When** chuyên viên đề xuất phương án, **Then** chỉ thông báo lựa chọn, không tạo đăng ký lớp 02 hoặc hứa giữ riêng hai suất.
   - **Given** sinh viên đã đồng ý nhưng tại lúc phân bổ chỗ hoặc lịch thay đổi, **When** kiểm tra lại, **Then** phản hồi theo dữ liệu mới; nếu đầy hoặc trùng thì không xác nhận, không dùng ảnh cũ để cam kết. Thứ Tư không tự chứng minh không còn xung đột khác.
   - **Given** đã có đồng ý và toàn bộ kiểm tra học vụ/tài chính/lịch/chỗ cùng đạt tại lúc phân bổ, **When** ghi nhận chuyển theo quy trình đã duyệt, **Then** có đúng một kết quả lớp đích; giữ lời mời và lý do lớp 01 không được xác nhận, xử lý chỗ giữ cũ đúng chính sách, không để chiếm hai suất. Nếu chưa chốt quy tắc xử lý lượt chờ, ghi điểm cần quyết định cho Trường thay vì tự kết luận mất lượt hay giữ thứ hạng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao C = 39 chưa đủ chứng minh có một chỗ tự do?
2. Đã đủ tiên quyết theo chương trình có đồng nghĩa được xác nhận lớp học phần không?
3. Vì sao phải giữ riêng “đã duyệt” và “đã có hiệu lực” của công nhận tương đương?
4. Danh sách chờ, lời mời giữ chỗ và quyền học khác nhau ở đâu?
5. Vì sao thời điểm sinh viên bấm nút hoặc đọc email không thay được thứ tự tiếp nhận hợp lệ?
6. Khi một thông báo gửi thất bại hoặc bị lặp, trạng thái phân bổ nên dựa vào căn cứ nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Một phần sức chứa có thể đã được giữ bởi lời mời. Phải biết H và quyền phục vụ hàng chờ; với C = 39, H = 1 thì F = 0, không phải 1.
2. Không. Tiên quyết là điều kiện học vụ; còn phải xét lịch, tài chính, thứ tự và sức chứa của đúng lớp tại lúc phân bổ. Học phần và lớp học phần là hai đối tượng khác nhau.
3. Phê duyệt xác nhận quyết định đã được chấp thuận, còn hiệu lực xác định lúc được dùng trong kiểm tra. Trước 09:00 ở ca B, bằng chứng chưa đáp ứng tại mốc xét, kể cả khi quyết định đã được duyệt trước đó.
4. Chờ ghi nhận vị trí xét khi có cơ hội; lời mời giữ một suất có điều kiện trong H; xác nhận hợp lệ mới tăng C và cấp quyền học tương ứng. Không biến một trong ba trạng thái thành trạng thái khác chỉ bằng gửi thông báo.
5. Thiết bị và mạng có thể khác thời gian, còn email chỉ phản ánh chuyển giao. Ca A đã cho thứ tự hợp lệ 501 rồi 502; dùng dấu khác sẽ đảo quyền phân bổ mà không có căn cứ.
6. Dựa vào kết quả nghiệp vụ đã ghi nhận, định danh yêu cầu/lời mời và các căn cứ kiểm tra, không dựa số lần gửi thành công. Gửi lại thông báo không tạo xác nhận mới; chưa gửi thành công cũng không tự xóa xác nhận có hiệu lực.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Mọi lần xét ghi đúng Trường Minh Sơn, HV-2026.1, kỳ 2026-1, UTC+7 và chương trình của từng sinh viên.
- [ ] Ca A, B và C được khởi tạo độc lập, không chuyển số chỗ hay kết quả từ ca khác.
- [ ] Bằng chứng HP101 hoặc công nhận tương đương truy được phê duyệt và hiệu lực tại mốc xét.
- [ ] Thứ tự ca A giữ 501 trước 502; ảnh màn hình hoặc giờ đọc email không được dùng thay thứ tự này.
- [ ] Bảng chỗ tính đủ C/H/F, giữ C + H ≤ 40 và không bỏ qua quyền hàng chờ.
- [ ] Chỉ yêu cầu 501 nhận suất cuối ban đầu ở ca A; 502 chờ, chưa có quyền học.
- [ ] Rút 501 lúc 10:00 chỉ trả chỗ một lần và suất cho lời mời đầu hàng không bị người mới chen vào.
- [ ] Khoảng nhận kết thúc trước 10:30; đúng hạn hoặc quá hạn không dùng lời mời cũ để xác nhận.
- [ ] Nhận lời mời kiểm tra lại chương trình, hiệu lực, lịch, nợ và chỗ giữ; tin lặp không tạo thêm tác động.
- [ ] Ca B giữ kết quả 08:55, yêu cầu 09:01 có lần kiểm tra mới và không tự mang thứ tự cũ.
- [ ] Ca C phát hiện phần thực hành thứ Ba; chuyển lớp 02 có đồng ý và kiểm tra toàn bộ dữ liệu/chỗ tại lúc phân bổ.
- [ ] Hồ sơ giải thích được quyết định trước–sau, phần chính sách còn thiếu và thông báo cá nhân không lộ dữ liệu người khác.

## 12. Kết luận tự kiểm tra

Phương án đạt yêu cầu khi trả lời nhất quán được bốn câu:

1. **Ai đủ điều kiện theo căn cứ nào?** CT2024 và CT2025 được xét riêng, có bằng chứng đúng hiệu lực.
2. **Ai có quyền với suất thứ 40 tại từng thời điểm?** 501 được xác nhận trước; sau khi rút, 502 được mời và giữ chỗ có hạn, chưa mặc nhiên được xác nhận.
3. **Điều gì phải xét lại?** Hiệu lực công nhận, lịch học, nghĩa vụ tài chính, lời mời và chỗ khả dụng.
4. **Điều gì chưa được phép tự quyết?** Bảo lưu thứ tự 08:55, tự gia hạn lời mời, tự bỏ qua trùng lịch hoặc tự chuyển sang lớp 02.

Bài học cốt lõi là giữ đồng bộ **căn cứ học vụ, thời điểm quyết định và quyền chiếm chỗ**. Một hệ thống không vượt 40 nhưng cấp chỗ bằng sai chương trình, sai hiệu lực hoặc sai thứ tự vẫn là một phương án nghiệp vụ sai.


## Tài liệu tham khảo

Các nguồn giúp tra cứu khung đào tạo, công nhận kết quả và dấu vết quyết định. HV-2026.1, 40 chỗ và hạn nhận 30 phút là giả lập riêng của bài, không được suy thành quy định chung. Khi triển khai phải đối chiếu văn bản sửa đổi, phạm vi và điều khoản chuyển tiếp cùng quy chế của đúng cơ sở, khóa và chương trình.

1. **Bộ Giáo dục và Đào tạo, Thông tư 56/2026/TT-BGDĐT, Ban hành Quy chế đào tạo trình độ đại học.** Tra khung tổ chức đào tạo và trách nhiệm cụ thể hóa quy định tại cơ sở trước khi chốt điều kiện đăng ký, rút và công nhận kết quả cho từng chương trình; không lấy văn bản này làm nguồn của thứ tự 501/502 hay cơ chế giữ suất giả lập. [Hồ sơ văn bản trên Cổng Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=219044&orggroupid=4&pageid=27160).
2. **European Commission, ECTS Users’ Guide 2015.** Tra nguyên tắc minh bạch chương trình, kết quả học tập, tích lũy và công nhận để phân biệt bằng chứng đáp ứng tiên quyết với việc được phân bổ chỗ. Đây là nguồn tham khảo mô hình học vụ, không thay quy chế Việt Nam hoặc quy tắc danh sách chờ của Minh Sơn. [Hướng dẫn chính thức trên European Education Area](https://education.ec.europa.eu/document/ects-users-guide-2015).
3. **W3C, PROV-Overview, tổng quan họ tài liệu PROV.** Tra cách liên kết dữ liệu, hoạt động và chủ thể để phân tích dấu vết yêu cầu, lời mời, kiểm tra lại và bản kết quả. Tài liệu giúp xây khả năng giải trình, không tự quy định thứ tự ưu tiên hay quyền học. [Tổng quan chính thức của W3C](https://www.w3.org/TR/prov-overview/).

