# Đổi lịch sau đăng ký và xử lý sinh viên bị ảnh hưởng

> **Trọng tâm bài học:** Phân tích đổi lịch sau đăng ký bằng các buổi học thực tế và tác động lên từng lần đăng ký, thay vì chỉ sửa mẫu thời khóa biểu. **Nguyên tắc cốt lõi:** Chỉ kích hoạt phương án khi đáp ứng điều kiện phê duyệt theo đúng cơ sở, chương trình theo khóa và phiên bản chính sách; không đánh đổi quyền học đã xác nhận để làm đẹp số liệu xử lý.

## Mục tiêu học tập

- Phân biệt đổi lịch cùng lớp, chuyển lớp học phần, rút đăng ký và thay đổi lần thi.
- Xác định sinh viên bị ảnh hưởng duy nhất, tách khỏi số vấn đề và người trong danh sách chờ.
- Kiểm chứng trùng buổi, khoảng di chuyển và khả năng tiếp nhận của lớp đích trên phiên bản lịch hiện hành.
- Lập bộ điều kiện kích hoạt, giữ suất, chuyển lớp và xử lý ngoại lệ có căn cứ chính sách.
- Đối chiếu kết quả học vụ, thông báo và dữ liệu học tập để quyết định hồ sơ đã ổn định hay còn phải xử lý.

## 1. Vì sao đây không còn là thao tác sửa thời khóa biểu?

Trước khi mở đăng ký, lịch chủ yếu là phương án phân bổ giảng viên, phòng học và thời gian. Sau khi có sinh viên đăng ký, lịch còn là căn cứ để họ chọn học phần, sắp xếp việc đi lại, thực tập, công việc và nghĩa vụ cá nhân. Một thay đổi hợp lệ về phòng và giảng viên vẫn có thể khiến sinh viên không thể tiếp tục học.

Vì vậy, kết quả nghiệp vụ cần đạt không chỉ là “đã lưu giờ mới”, mà là:

- Xác định đúng những buổi học, lần đăng ký và sinh viên chịu tác động.
- Chứng minh lịch mới đáp ứng các ràng buộc áp dụng.
- Có phương án tiếp tục học hoặc phương án khác được cơ sở đào tạo cho phép cho từng trường hợp.
- Bảo toàn quyền đăng ký, suất học, điểm đã có và nghĩa vụ học phí theo chính sách tương ứng.
- Công bố đúng phiên bản và theo dõi đến khi các trường hợp bị ảnh hưởng được giải quyết.

Bài này tập trung vào nghiệp vụ đổi lịch của **lớp học phần đã có đăng ký**, không hướng dẫn phương pháp BA cơ bản hay thuật toán tối ưu thời khóa biểu.

> Các mã cơ sở đào tạo, chương trình và chính sách trong ví dụ đều giả định. Không có thời hạn đổi lịch, quyền chuyển lớp, điều kiện hoàn phí hay thẩm quyền phê duyệt nào được mặc định áp dụng cho mọi trường.

## 2. Xác định đúng đối tượng bị thay đổi

| Đối tượng | Ý nghĩa trong bài | Không được đánh đồng với |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục, có mã, số tín chỉ và yêu cầu học tập | Một lớp có lịch cụ thể |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ học, có sức chứa, giảng viên, lịch | Lớp hành chính của sinh viên |
| Kỳ học | Khoảng tổ chức hoạt động đào tạo với các mốc đăng ký, học, thi | Một tuần hoặc một đợt mở đăng ký |
| Buổi học | Lần diễn ra cụ thể sau khi khai triển lịch lặp và ngoại lệ | Mẫu lịch “thứ Hai hằng tuần” |
| Lần đăng ký | Quan hệ đăng ký của một sinh viên vào lớp học phần, có thời điểm và trạng thái | Học phần trong chương trình hoặc một lần thi |
| Lần thi | Một lần tham gia đánh giá theo quy định, có lịch, kết quả và điều kiện riêng | Lần đăng ký học hoặc buổi học bù |
| Chương trình áp dụng | Chương trình và phiên bản có hiệu lực đối với khóa, ngành hoặc hồ sơ của sinh viên | Phiên bản chương trình mới nhất trong danh mục |

Ví dụ, sinh viên đã học CS201 ở kỳ trước và đăng ký học lại ở kỳ này có **hai lần đăng ký khác nhau**. Đổi lịch lớp kỳ này không được sửa lịch sử của lần đăng ký kỳ trước. Chuyển từ lớp CS201-A sang CS201-B cũng không được tự tăng số lần thi hoặc tạo một kết quả học tập mới.

### 2.1. Thay đổi cùng lớp và chuyển sang lớp khác

Hai nghiệp vụ này có thể xuất hiện trong cùng một đợt xử lý nhưng không có cùng ý nghĩa:

- **Đổi lịch cùng lớp:** mã lớp học phần vẫn giữ nguyên; những buổi chịu tác động có phiên bản lịch mới.
- **Chuyển lớp học phần:** sinh viên rời lớp nguồn và được xác nhận vào lớp đích. Hệ thống phải liên kết việc chuyển với lần đăng ký nguồn để không làm mất dấu vết, thu phí trùng hoặc ghi nhận hai đăng ký đang có hiệu lực ngoài ý muốn.
- **Rút/hủy đăng ký:** chấm dứt hoặc hủy quan hệ đăng ký theo một căn cứ riêng. Không dùng nghiệp vụ này để “dọn” những sinh viên không thể học lịch mới.
- **Học lại:** lần đăng ký mới theo điều kiện học lại. Không được tự coi việc chuyển lớp do trường đổi lịch là học lại.

## 3. Phạm vi thay đổi phải mô tả được bằng buổi học

Một yêu cầu đổi lịch cần chỉ rõ nó thay đổi điều gì và từ buổi nào:

| Loại thay đổi | Ví dụ | Tác động cần kiểm tra |
|---|---|---|
| Đổi một buổi | Dời buổi ngày 08/03 sang ngày 10/03 | Xung đột riêng ngày đó; tổng số buổi; hạn thông báo |
| Đổi lịch lặp từ một mốc | Chuyển các buổi thứ Hai còn lại sang thứ Tư | Tất cả ngày thực tế còn lại, gồm tuần ngoại lệ |
| Đổi phòng | Giữ giờ nhưng chuyển tòa nhà | Sức chứa, thiết bị, tiếp cận, thời gian di chuyển |
| Đổi cơ sở học | Chuyển từ cơ sở Bắc sang cơ sở Nam | Khoảng đi lại, lịch liền kề, dịch vụ hỗ trợ |
| Đổi hình thức | Trực tiếp sang trực tuyến đồng bộ | Khả năng tham gia, thiết bị, yêu cầu học phần |
| Đổi giảng viên kèm lịch | Giảng viên thay thế chỉ dạy được khung khác | Phân công giảng dạy và toàn bộ tác động của giờ mới |

Không ghi đè các buổi đã diễn ra. Nếu buổi đã học có dữ liệu sai, xử lý như một đính chính có lịch sử riêng, không ngụy trang thành thay đổi lịch tương lai.

Đổi sang trực tuyến không có nghĩa là hết trùng lịch. Hai buổi trực tuyến đồng bộ vẫn có thể chồng nhau. Cũng không được mặc định video ghi hình thay thế cho buổi bắt buộc thực hành, thí nghiệm hoặc đánh giá trực tiếp.

## 4. Gắn mỗi quyết định với cơ sở đào tạo và phiên bản chính sách

Trước khi lập phương án, phải biết quy tắc nào có thẩm quyền áp dụng. Một hồ sơ đổi lịch nên lưu tối thiểu:

| Nhóm căn cứ | Dữ liệu cần xác định |
|---|---|
| Đơn vị áp dụng | Cơ sở đào tạo, cơ sở học, bậc và hình thức đào tạo |
| Phạm vi học vụ | Kỳ học, lớp học phần, khóa, ngành và chương trình áp dụng |
| Văn bản | Mã chính sách, phiên bản, ngày có hiệu lực, phạm vi điều khoản |
| Mốc xét áp dụng | Ngày đề xuất, ngày phê duyệt, ngày thông báo hay ngày buổi học diễn ra theo điều khoản cụ thể |
| Thẩm quyền | Ai đề nghị, ai xác nhận chuyên môn, ai duyệt ngoại lệ |
| Bảo vệ sinh viên | Quyền phản hồi, lựa chọn xử lý, thời hạn và cách khiếu nại |
| Tác động tài chính | Chính sách học phí, hoàn/điều chỉnh phí, học bổng có liên quan |

Không dùng chung một trường “policyVersion” để thay cho mọi căn cứ. Chính sách đăng ký, quy định tổ chức giảng dạy, quy chế thi và biểu phí có thể là các văn bản riêng, có hiệu lực ở những mốc khác nhau.

**Ví dụ căn cứ giả định:**

- Cơ sở đào tạo: Đại học Minh Họa.
- Chính sách đổi lịch: ĐL-2027.1, hiệu lực từ 04/01/2027, phạm vi các lớp đại học chính quy được nêu trong quyết định.
- Chương trình áp dụng cho khóa K2025 ngành CNTT: CT-CNTT-2025 phiên bản 1.2.
- Việc ưu tiên chuyển lớp do đổi lịch, thời gian giữ suất và cách xử lý phí phải có điều khoản tương ứng của trường; không suy ra chỉ từ tên chính sách.

Nếu một sinh viên khóa K2024 học ghép cùng lớp, phải kiểm tra chương trình đang áp dụng cho K2024. Điều kiện tiên quyết của khóa K2025 không tự trở thành điều kiện của sinh viên K2024.

## 5. Phát hiện đầy đủ sinh viên bị ảnh hưởng

### 5.1. Không chỉ đếm người đang có tên trong danh sách lớp

Nhóm cần xem xét gồm:

1. Sinh viên có lần đăng ký đang có hiệu lực vào lớp bị đổi.
2. Sinh viên có suất đang được giữ hoặc đề nghị chuyển lớp đang chờ xử lý.
3. Người trong danh sách chờ và người vừa nhận lời mời nhận suất.
4. Sinh viên liên quan đến nhóm học phần đồng hành, như lớp lý thuyết và nhóm thực hành phải đi cùng nhau.
5. Người có quyết định học vụ hoặc hỗ trợ cá nhân làm thay đổi cách họ có thể tham gia.

Các nhóm này cần được báo cáo riêng. **Có tên trong danh sách chờ không đồng nghĩa đã có một lần đăng ký được xác nhận.** Không gộp họ vào số sinh viên chắc chắn bị mất buổi học.

### 5.2. Các chiều tác động

- **Trùng thời gian:** giao với buổi học khác, thi, thực tập hoặc hoạt động bắt buộc đã được công nhận trong kế hoạch học tập.
- **Không đủ thời gian di chuyển:** không chồng giờ nhưng khác cơ sở, thời gian nối tiếp không đáp ứng khoảng di chuyển quy định.
- **Không phù hợp phòng hoặc hình thức:** phòng không có thiết bị thực hành, không đáp ứng hỗ trợ tiếp cận đã được xác lập, hoặc đổi hình thức trái yêu cầu học phần.
- **Liên kết nhóm:** đổi buổi lý thuyết làm hỏng tổ hợp lý thuyết, thực hành hoặc phòng thí nghiệm đã đăng ký.
- **Tiến độ và đánh giá:** buổi thay thế nằm sau bài kiểm tra sử dụng nội dung buổi đó, hoặc làm thay đổi điều kiện dự thi.
- **Tín chỉ, phí và quyền lợi:** chuyển lớp làm phát sinh cách tính phí khác, ảnh hưởng mốc xét học bổng, tiến độ tốt nghiệp hoặc kế hoạch học lại.
- **Khả năng tiếp nhận thông tin:** sinh viên chưa được thông báo, kênh liên hệ lỗi, hoặc lời mời nhận suất vẫn đang trình bày lịch cũ.

Tác động từ lịch chính thức có thể kiểm tra tự động. Những hạn chế cá nhân chưa có trong hồ sơ cần một kênh để sinh viên phản hồi. “Không phát hiện xung đột trong dữ liệu” không có nghĩa là “đã chứng minh không ai bị ảnh hưởng”.

### 5.3. So sánh trên lịch trước và lịch sau

Để xác định phần tác động **do lần đổi này gây ra**, so sánh:

- Lịch đã công bố có hiệu lực trước thay đổi.
- Phương án lịch sau thay đổi.
- Các cam kết học tập hiện tại của sinh viên tại thời điểm kiểm tra.

Nếu xung đột đã có từ trước, vẫn cần ghi nhận và xử lý theo quy định, nhưng không tự quy toàn bộ cho yêu cầu đổi lịch mới. Một sinh viên có nhiều xung đột vẫn chỉ được đếm một lần trong chỉ tiêu “số sinh viên bị ảnh hưởng”; số xung đột là chỉ tiêu khác.

## 6. Kiểm tra xung đột trên các buổi thực tế

Kiểm tra tên thứ và ca học là chưa đủ. Cần khai triển lịch theo:

- Khoảng ngày học, tuần học, ngày nghỉ và buổi học bù.
- Giờ bắt đầu, kết thúc, múi giờ và cơ sở học.
- Các ngoại lệ cho từng buổi.
- Lịch thi và hoạt động bắt buộc liên quan trong cùng khoảng thời gian.

Với khoảng thời gian nửa mở `[bắt đầu, kết thúc)`, hai buổi cùng ngày chồng nhau khi:

```text
bắt_đầu_A < kết_thúc_B
và
bắt_đầu_B < kết_thúc_A
```

Hai buổi 13:00–15:00 và 15:00–17:00 không chồng giờ theo cách biểu diễn này, nhưng vẫn có thể không hợp lệ nếu cần di chuyển. Nếu phải mất ít nhất 45 phút để đổi cơ sở, kết thúc lúc 15:00 không đáp ứng buổi tiếp theo bắt đầu 15:15.

Khoảng di chuyển phải có căn cứ áp dụng, không lấy một con số tùy ý cho mọi cặp cơ sở. Khi thiếu dữ liệu cần thiết, ghi nhận **chưa đủ dữ liệu để kết luận**, không chuyển kết quả thành “không trùng”.

### Ràng buộc cứng và ưu tiên mềm

Phải phân biệt theo chính sách của trường:

- Ràng buộc không được vi phạm: ví dụ phòng không đủ sức chứa hoặc hai lớp dùng cùng tài nguyên tại cùng thời điểm.
- Ràng buộc có thể được xem xét ngoại lệ theo đúng thẩm quyền: cần ghi rõ điều khoản và điều kiện bù đắp.
- Ưu tiên mềm: ví dụ mong muốn gom buổi học thành ít ngày hơn.

Không giải quyết một điều kiện cứng bằng cách âm thầm hạ mức kiểm tra hoặc gọi nó là “sinh viên đã đồng ý”. Sự đồng ý không tự làm tăng sức chứa phòng hay thay thế yêu cầu chuyên môn.

## 7. Luồng xử lý từ đề xuất đến ổn định

### Bước 1. Tiếp nhận và khoanh vùng

Ghi lý do, người đề xuất, lịch cũ, lịch mới, các buổi bị tác động, ngày dự kiến có hiệu lực và căn cứ. Nếu phòng bị đóng đột xuất, cần xử lý việc ngừng sử dụng phòng ngay theo thẩm quyền an toàn; việc này không đồng nghĩa phương án học thay thế đã được phê duyệt.

### Bước 2. Chụp phiên bản đầu vào và phân tích tác động

Ghi phiên bản lịch, trạng thái đăng ký, sức chứa và dữ liệu lịch liên quan tại thời điểm phân tích. Lập danh sách ảnh hưởng theo từng sinh viên, nhưng chỉ cho người có nhiệm vụ thấy thông tin cần thiết.

### Bước 3. Xây dựng phương án

Ưu tiên tìm cách ít làm xáo trộn quyền học đã xác nhận, chẳng hạn tìm phòng khác ở giờ cũ trước khi chuyển cả lớp sang khung mới. Mỗi phương án cần nêu số người còn vướng, tài nguyên cần bổ sung và thời hạn giải quyết.

### Bước 4. Phê duyệt đúng thẩm quyền

Có thể cần xác nhận của bộ môn, đơn vị quản lý phòng, phòng đào tạo và đơn vị phụ trách phí. Người dạy xác nhận dạy được giờ mới không tự thay thế quyết định học vụ.

Phê duyệt có thể kèm điều kiện: chỉ kích hoạt khi xử lý xong nhóm bị trùng lịch, có phòng tiếp cận phù hợp và giữ được suất lớp thay thế.

### Bước 5. Thông báo và thu nhận lựa chọn

Gửi lịch trước/sau, ngày hiệu lực, việc sinh viên cần làm, các lựa chọn hợp lệ và hạn phản hồi. Phân biệt:

- Thông báo đã gửi.
- Thông báo đã phát đến kênh nhận.
- Sinh viên đã xem.
- Sinh viên đã lựa chọn hoặc xác nhận.

Một thông báo gửi thành công không chứng minh sinh viên đã đồng ý chuyển lớp.

### Bước 6. Giữ suất và kiểm tra lại

Nếu phương án phụ thuộc vào lớp thay thế, chỉ hứa khi có cơ chế giữ suất hợp lệ. Gắn thời hạn và đối tượng với suất giữ, tránh đếm suất này như chỗ trống để người khác cùng nhận.

Ngay trước khi xác nhận, kiểm tra lại lịch, điều kiện học tập, trạng thái đăng ký và phiên bản chính sách cần thiết. Sinh viên có thể vừa đăng ký thêm lớp; kết quả kiểm tra từ hôm trước không còn đủ.

### Bước 7. Kích hoạt và đồng bộ

Kích hoạt đúng mốc, chỉ thay các buổi trong phạm vi được duyệt. Lịch công bố cho sinh viên, giảng viên, phòng học và danh sách điểm danh phải cùng phản ánh một phiên bản chính thức.

Nếu sinh viên chuyển lớp, việc nhả suất nguồn và xác nhận suất đích phải đi cùng một kết quả nghiệp vụ. Không để sinh viên mất lớp nguồn trước rồi mới phát hiện lớp đích đã đầy.

### Bước 8. Theo dõi và đóng hồ sơ

Chỉ đóng khi đã kiểm chứng lịch chính thức và kết quả xử lý từng nhóm. Các vấn đề phí, điểm hoặc hỗ trợ tiếp cận chưa giải quyết phải tiếp tục có người phụ trách, không biến mất vì thao tác đổi lịch đã xong.

### Trạng thái không nên gộp

```mermaid
flowchart TD
    A["Nháp"] --> B["Đang phân tích tác động"]
    B --> C["Chờ duyệt"]
    B --> X["Hủy phương án"]
    C --> R["Bị từ chối"]
    C --> D["Đã duyệt có điều kiện"]
    D --> E{"Đủ điều kiện và kiểm tra lại đạt?"}
    E -->|Chưa đạt| I["Cần phân tích lại"]
    I --> B
    E -->|Đạt| F["Sẵn sàng kích hoạt"]
    F --> G["Đã kích hoạt và đồng bộ"]
    G --> H{"Lịch nhất quán và ảnh hưởng đã giải quyết?"}
    H -->|Chưa| J["Tiếp tục hỗ trợ và xử lý sai lệch"]
    J --> H
    H -->|Đạt| K["Đã ổn định và đóng hồ sơ"]
```

Hồ sơ ảnh hưởng của một sinh viên đi từ **Cần xác minh → Chờ lựa chọn → Đang giữ suất/Đang xử lý → Đã giải quyết**. Các nhánh **Cần hỗ trợ** và **Quá hạn cần can thiệp** vẫn là việc mở, không phải kết quả đã giải quyết.

Trạng thái hồ sơ đổi lịch, trạng thái xử lý ảnh hưởng và trạng thái lần đăng ký là ba thứ khác nhau. Đánh dấu “đã thông báo” không được tự đổi lần đăng ký thành “đã rút”.

## 8. Chọn biện pháp xử lý phù hợp từng trường hợp

| Tình huống | Phương án có thể xem xét | Điều phải xác minh |
|---|---|---|
| Trùng buổi với lớp khác | Giữ giờ cũ ở phòng khác, chuyển lớp tương đương, bố trí phương án học được duyệt | Lịch thực tế, suất lớp, nhóm thực hành liên kết |
| Không kịp di chuyển | Đổi phòng/cơ sở, tạo khoảng chuyển tiếp hoặc phương án khác được duyệt | Thời gian nối tiếp và yêu cầu có mặt |
| Không tiếp cận được phòng mới | Chọn phòng phù hợp hoặc hỗ trợ đáp ứng yêu cầu học tập | Không coi việc vắng mặt là lỗi sinh viên khi chưa có phương án phù hợp |
| Không còn lớp thay thế có chỗ | Bổ sung năng lực hợp lệ, điều chỉnh phương án đổi lịch hoặc trình ngoại lệ | Không vượt sức chứa hay hứa suất chưa tồn tại |
| Sinh viên chọn rút học phần | Xử lý yêu cầu rút theo chính sách dành cho thay đổi do trường | Phí, tiến độ, học bổng, điều kiện học vụ và sự lựa chọn rõ ràng |
| Chuyển sang học phần khác | Xét tương đương/thay thế theo chương trình áp dụng | Quyết định công nhận, số tín chỉ và điều kiện chuyên môn |

Thứ tự ưu tiên của các biện pháp và quyền được hoàn/miễn phí phải lấy từ chính sách cụ thể. Không mặc định mọi thay đổi đều được miễn phí, cũng không mặc định sinh viên phải tự chịu phí phát sinh.

### 8.1. Tiên quyết và chương trình theo khóa

Chuyển sang lớp khác của cùng học phần không phải lúc nào cũng yêu cầu xét tuyển lại toàn bộ. Tuy nhiên, cần kiểm chứng lớp đích có phù hợp chương trình của sinh viên và không phá vỡ ràng buộc đang áp dụng.

Nếu lớp đích thuộc học phần thay thế, phải kiểm tra quyết định tương đương hoặc công nhận tín chỉ cho đúng chương trình và khóa. Cùng tên môn không đủ chứng minh tương đương; khác mã môn không tự có nghĩa là không thể thay thế.

Nếu kết quả phúc khảo hoặc quyết định công nhận tín chỉ vừa thay đổi điều kiện tiên quyết, phải dùng kết quả đã có hiệu lực theo quy định. Hồ sơ còn chờ quyết định không được tự coi là đã đạt điều kiện.

### 8.2. Học lại, lần thi và điểm đã có

- Sinh viên học lại giữ đúng tính chất của lần đăng ký học lại khi chuyển lớp; không tự biến thành lần học đầu.
- Điểm thành phần, điểm danh và bài đã nộp chỉ được chuyển theo quy tắc có thẩm quyền, có đối chiếu thang điểm và cấu trúc đánh giá.
- Đổi lịch học không tự sửa lịch thi. Nếu lịch thi bị ảnh hưởng, cần xử lý đúng nghiệp vụ lịch thi và đúng lần thi.
- Hồ sơ phúc khảo không được đóng, mở lại hoặc thay đổi người có quyền sửa điểm chỉ vì sinh viên đã chuyển lớp.
- Quyết định công nhận tín chỉ đã có hiệu lực phải được bảo toàn; không ép đăng ký lại học phần đã được công nhận chỉ để giải quyết việc xếp lịch.

## 9. Danh sách chờ, tranh suất cuối và tính nhất quán

### 9.1. Lịch mới làm thay đổi ý nghĩa của lời mời nhận suất

Lời mời nhận suất nên chỉ rõ phiên bản lịch dùng để đưa ra lời mời. Nếu lịch đổi khi lời mời chưa hết hạn:

1. Xác định lời mời nào dựa trên lịch cũ.
2. Thông báo lại hoặc thay thế lời mời theo chính sách.
3. Kiểm tra khả năng tham gia lịch mới trước khi xác nhận.
4. Không coi việc không nhận suất lịch mới là lỗi vi phạm đối với cam kết chỉ áp dụng cho lịch cũ.

Nếu được giữ vị trí danh sách chờ, phải có căn cứ và lưu lịch sử. Không tự đẩy xuống cuối hàng chỉ vì trường thay lịch.

### 9.2. Suất ưu tiên xử lý ảnh hưởng không phải quy tắc mặc định

Trường có thể quy định giữ một quỹ suất để hỗ trợ sinh viên bị ảnh hưởng, hoặc dùng một cơ chế ưu tiên khác. Cần biết chính sách, người duyệt, số suất, thời hạn và cách công bố cho bên liên quan.

Không âm thầm lấy suất đã cam kết cho sinh viên khác. Nếu ưu tiên xử lý đổi lịch xung đột với quy tắc danh sách chờ, phải có quyết định rõ ràng chứ không để thứ tự bấm nút quyết định chính sách.

### 9.3. Hai sinh viên cùng chọn chỗ cuối

Giả sử lớp đích chỉ còn một suất thực sự có thể cấp và hai sinh viên cùng yêu cầu chuyển:

- Hai yêu cầu không thể cùng được xác nhận.
- Quyền nhận suất theo cơ chế phân bổ đã công bố, không chỉ theo dữ liệu “còn 1 chỗ” từng người đã xem.
- Xác nhận thành công phải tiêu thụ suất đúng một lần.
- Yêu cầu không nhận được suất phải có kết quả rõ ràng; lần đăng ký nguồn vẫn được bảo vệ.
- Gửi lại cùng một yêu cầu do lỗi mạng không tạo thêm đăng ký hoặc tiêu thụ thêm suất.
- Giữ suất hết hạn phải được giải phóng đúng quy tắc và không được giải phóng nhầm suất đã xác nhận.

Các quy tắc này cần được kiểm thử bằng yêu cầu đồng thời. Một màn hình đúng trong thao tác tuần tự không chứng minh xử lý được tranh suất cuối.

## 10. Thông báo đủ để sinh viên hành động

Một thông báo cá nhân nên có:

- Lớp học phần, học phần, kỳ học và phiên bản lịch mới.
- Buổi nào thay đổi, lịch cũ và lịch mới, phòng/cơ sở/hình thức học.
- Ngày có hiệu lực và trạng thái: đề xuất, đã duyệt hay đã kích hoạt.
- Tác động đã phát hiện riêng cho người nhận, nếu có.
- Lựa chọn hợp lệ, hạn phản hồi và điều gì xảy ra khi quá hạn theo chính sách.
- Kênh yêu cầu hỗ trợ hoặc khiếu nại và đơn vị phụ trách.
- Hướng dẫn học trong thời gian chờ, tránh sinh viên không biết phải đến buổi nào.

Không gửi danh sách xung đột, tình trạng học lại hoặc thông tin hỗ trợ cá nhân của cả lớp vào nhóm chung. Thông báo chung chỉ cần lịch và hướng dẫn chung; trường hợp cá nhân gửi theo phạm vi cần biết.

Nếu sinh viên không phản hồi, chuyển sang quy trình nhắc hoặc hỗ trợ theo chính sách. Không tự diễn giải im lặng là đồng ý rút học phần.

## 11. Sản phẩm mẫu: đổi lịch khi đã đủ sĩ số

### 11.1. Dữ kiện giả định

Đại học Minh Họa đang vận hành học kỳ 2 năm học 2026–2027 theo chính sách ĐL-2027.1. Lớp **CS201-A**:

- Tổ chức học phần CS201, sức chứa 38, có 38 lần đăng ký đang có hiệu lực.
- Có thêm 4 người trong danh sách chờ; chưa ai trong nhóm này có đăng ký được xác nhận vào A.
- Lịch cũ: thứ Hai 08:00–10:00 tại cơ sở Bắc.
- Đề xuất: từ tuần bắt đầu ngày 08/03/2027, chuyển các buổi còn lại sang thứ Tư 13:00–15:00 tại cơ sở Nam. Buổi thay thế đầu tiên dự kiến là 10/03/2027.
- Nguyên nhân: phòng cũ không thể tiếp tục sử dụng trong giai đoạn này.
- Chương trình CT-CNTT-2025 phiên bản 1.2 áp dụng cho nhóm khóa K2025 trong ví dụ. Nếu có sinh viên khóa khác thì phải xét theo chương trình tương ứng.

Kết quả phân tích các buổi thực tế:

| Nhóm trong 38 sinh viên đã đăng ký | Số người | Vướng mắc |
|---|---:|---|
| Trùng buổi học khác | 5 | Ít nhất một buổi trong lịch mới chồng lịch đã xác nhận |
| Không đủ thời gian đổi cơ sở | 2 | Kết thúc lớp khác ở cơ sở Bắc lúc 12:45; cần 45 phút để đến cơ sở Nam |
| Không tiếp cận phù hợp phòng mới | 1 | Phòng mới chưa đáp ứng hỗ trợ đã được xác lập |
| Chưa phát hiện trở ngại trong dữ liệu | 30 | Cần tiếp tục có kênh phản hồi |
| Tổng | 38 | Ba nhóm ảnh hưởng đầu là các nhóm không giao nhau trong ví dụ |

Có **8 sinh viên đã đăng ký bị ảnh hưởng được xác định**, không phải 12. Bốn người trong danh sách chờ là nhóm cần xử lý thông tin và khả năng nhận suất riêng.

### 11.2. Phương án chuyển lớp và phần còn thiếu

Hai lớp cùng học phần có khả năng tiếp nhận:

| Lớp đích | Sức chứa | Đã xác nhận | Suất có thể giữ cho phương án |
|---|---:|---:|---:|
| CS201-B | 32 | 29 | 3 |
| CS201-C | 24 | 22 | 2 |
| Tổng | 56 | 51 | 5 |

Giả định đã kiểm chứng rằng 5 sinh viên cụ thể có thể học tại B/C, lớp đích đáp ứng chương trình áp dụng và trường cho phép giữ 5 suất này trong thời hạn xử lý. Không có suất giữ khác và không có cam kết ưu tiên khác tại hai lớp đích trong dữ kiện ví dụ.

Phương án hiện tại chỉ giải quyết được tối đa **5 trong 8 trường hợp**. Còn **3 trường hợp chưa có phương án**, nên không thể báo cáo “đã xử lý xong”.

Tại thời điểm mới giữ suất:

- A vẫn có 38 đăng ký đang có hiệu lực.
- B/C có thêm tổng cộng 5 suất giữ, chưa phải 5 đăng ký đã xác nhận.
- Không được đồng thời công bố 5 suất giữ đó là chỗ trống cho người khác.
- Không được hủy đăng ký của 3 người chưa có phương án.
- Điều kiện kích hoạt vẫn chưa đạt nếu quyết định yêu cầu mọi sinh viên đã đăng ký có cách tiếp tục học hợp lệ.

Cần tìm thêm phương án cho 3 người còn lại, chẳng hạn đổi sang một phòng phù hợp ở giờ cũ hoặc bổ sung cách tổ chức được phê duyệt. Nếu không có phương án đáp ứng điều kiện, phải sửa hoặc hủy đề xuất; không hợp thức hóa bằng cách bỏ qua 3 người này.

### 11.3. Khi phương án đã đủ điều kiện

Giả sử sau đó trường giải quyết hợp lệ được 3 trường hợp còn lại, 5 sinh viên chọn chuyển lớp và mọi kiểm tra cuối đều đạt:

- A còn 33 đăng ký có hiệu lực.
- B tăng từ 29 lên 32, C tăng từ 22 lên 24.
- Tổng số đăng ký được bảo toàn trong nhóm 38 sinh viên ban đầu: 33 + 3 + 2 = 38.
- Năm suất giữ được chuyển thành 5 đăng ký xác nhận, không cộng suất giữ thêm lần nữa.
- A phát sinh 5 suất theo số học, nhưng việc có được mở lại nhận đăng ký hay không còn phụ thuộc trạng thái mở lớp, quỹ suất, thời hạn và chính sách.
- Bốn người trong danh sách chờ của A phải được xét với **lịch mới**, không tự được đăng ký theo lịch cũ.

Con số 38 cuối cùng chỉ kiểm tra bảo toàn số người trong nhóm ban đầu. Nó không thay thế kiểm tra từng sinh viên đã ở đúng lớp, không trùng lịch và có dữ liệu học tập chính xác.

### 11.4. Bộ kết quả nghiệp vụ đầu-cuối

Để cụ thể hóa giả định tại mục 11.3, trong nhánh hoàn tất của ví dụ, trường đã duyệt phương án tổ chức riêng đủ các buổi còn lại cho 3 người chưa chuyển được, vẫn thuộc A: thứ Hai 08:00–10:00 từ 08/03/2027 tại phòng B-102 giả định ở cơ sở Bắc, thay cho phòng cũ bị đóng. Giảng viên, khả năng tiếp cận phòng, lịch không xung đột và yêu cầu học tập/đánh giá tương đương đều đã được xác nhận; 3 người này không đồng thời phải dự buổi chính thứ Tư của A. Đây là giả định riêng của sản phẩm mẫu, không phải quyền mặc định được học theo lịch cá nhân. Nếu thiếu nguồn lực hoặc thẩm quyền cho phương án này, phải quay về nhánh chưa đủ điều kiện ở mục 11.2.

| Trường trong hồ sơ kết quả | Giá trị và bằng chứng nghiệm thu của nhánh hoàn tất |
|---|---|
| Hồ sơ | ĐL-CS201-2027-01, học kỳ 2 năm học 2026–2027, lớp CS201-A tại Đại học Minh Họa |
| Phạm vi lịch | V1: thứ Hai 08:00–10:00, cơ sở Bắc; V2: các buổi còn lại chuyển sang thứ Tư 13:00–15:00, cơ sở Nam, từ buổi 10/03/2027; không ghi đè buổi đã học |
| Căn cứ | ĐL-2027.1 và CT-CNTT-2025 phiên bản 1.2 cho K2025; mọi hồ sơ khác khóa được đối chiếu riêng trước khi xác nhận |
| Kết quả phân tích | 38 lần đăng ký được kiểm tra; 8 sinh viên bị ảnh hưởng duy nhất; 4 người chờ được quản lý riêng |
| Xử lý 8 trường hợp | 3 người chuyển B, 2 người chuyển C sau lựa chọn và kiểm tra lại; 3 người ở A có phương án tổ chức riêng đã duyệt, đủ buổi và điều kiện đánh giá |
| Kết quả suất | A có 33 đăng ký hiệu lực; B có 32; C có 24; 5 suất giữ đã chuyển thành xác nhận, không còn được tính là suất giữ |
| Dữ liệu học tập | Mỗi chuyển lớp liên kết nguồn/đích; điểm, điểm danh và bài nộp có kết quả đối chiếu; không tạo thêm lần thi hoặc đổi tính chất học lại |
| Danh sách chờ | 4 hồ sơ chờ được cung cấp V2 và xét lại khả năng tham gia; 5 suất phát sinh ở A chỉ mở khi đủ điều kiện chính sách, chưa được coi là 5 người đăng ký mới |
| Điều kiện đóng | Lịch công bố, phòng, giảng viên và điểm danh phản ánh đúng phương án; 8 hồ sơ ảnh hưởng có kết quả; thông báo cá nhân đã được xử lý và không còn vấn đề phí/hỗ trợ đang mở |

Các quy tắc nghiệm thu đi kèm sản phẩm:

| Quy tắc | Điều kiện kiểm chứng | Kết quả cần đạt |
|---|---|---|
| NT1: Chưa đủ phương án | Mới giữ được 5 suất B/C, còn 3 người chưa có cách học hợp lệ | Chưa kích hoạt; A vẫn 38; bổ sung hoặc sửa phương án |
| NT2: Xác nhận chuyển lớp | Sinh viên đã chọn, suất giữ còn hiệu lực, lịch và điều kiện học vụ kiểm tra lại đạt | Xác nhận đúng một suất đích và kết thúc hiệu lực nguồn trong cùng kết quả chuyển; giữ liên kết lịch sử |
| NT3: Suất giữ không còn hợp lệ | Đến lúc xác nhận, suất đã hết hạn hoặc lớp đích không còn đáp ứng điều kiện | Không chuyển; bảo vệ đăng ký nguồn và mở lại hồ sơ hỗ trợ |
| NT4: Đã kích hoạt nhưng đồng bộ chưa đủ | Ví dụ lịch sinh viên là V2 nhưng điểm danh còn V1 | Ghi nhận chưa ổn định, có người xử lý sai lệch; không đóng hồ sơ |

Ba lựa chọn thiết kế cần giải thích được:

1. **Theo từng lần đăng ký và phiên bản lịch:** cùng học phần nhưng khác kỳ, học lại hoặc khác khóa có căn cứ khác nhau. Cách này giữ được lịch sử và tránh áp quy tắc của K2025 cho mọi người.
2. **Tách giữ suất khỏi xác nhận:** 5 suất ở B/C là cam kết tạm thời có thời hạn, chưa phải tăng sĩ số. Chỉ khi xác nhận thành công mới đổi cân đối nguồn/đích, nên không cấp trùng suất hoặc mất lớp nguồn.
3. **Tách kích hoạt khỏi đóng hồ sơ:** quyết định có điều kiện không đủ để kết luận hoàn tất. Cổng kích hoạt bảo vệ 3 người chưa có phương án; cổng đóng tiếp tục kiểm tra thông báo, phí và dữ liệu sau thay đổi.

## 12. Hồ sơ cần giữ và cách biết việc đã xong

### Dữ liệu nghiệp vụ tối thiểu

- Mã hồ sơ đổi lịch, lý do, người đề xuất và người phê duyệt.
- Phiên bản lịch trước/sau, phạm vi buổi và mốc hiệu lực.
- Căn cứ chính sách, chương trình áp dụng và quyết định ngoại lệ.
- Danh sách tác động theo lần đăng ký; loại tác động và bằng chứng kiểm tra.
- Lựa chọn của sinh viên, suất giữ, kết quả chuyển lớp hoặc phương án tiếp tục học.
- Liên kết đăng ký nguồn/đích, dữ liệu điểm/điểm danh được chuyển nếu có.
- Nhật ký thông báo, phản hồi, điều chỉnh phí và vấn đề chưa đóng.
- Lịch sử sửa đổi; không xóa dấu vết chỉ vì phương án bị thay thế.

Khi lịch hoặc đăng ký thay đổi trong lúc chờ duyệt, kết quả phân tích cũ phải được đánh dấu cần kiểm tra lại. Không dùng bản chụp cũ như thể nó vẫn là tình trạng hiện tại.

### Chỉ tiêu theo dõi

- Số người có đăng ký đang hiệu lực được kiểm tra.
- Số người bị ảnh hưởng duy nhất và số vấn đề theo từng loại.
- Số trường hợp có phương án, đã chọn, đã thực hiện, còn chờ.
- Số người trong danh sách chờ có lời mời cần điều chỉnh.
- Số thông báo chưa phát được, số phản hồi quá hạn cần hỗ trợ.
- Số sai lệch giữa lịch chính thức, phòng, giảng viên, điểm danh và dữ liệu đăng ký.

Mẫu số và thời điểm chốt phải rõ. “Đã thông báo 100%” không thể thay cho “đã giải quyết 100%”.

## 13. Tình huống kiểm chứng nghiệp vụ

| Tình huống | Kết quả cần quan sát |
|---|---|
| Chỉ đổi một buổi | Các buổi còn lại và dữ liệu đã diễn ra không bị sửa |
| Đổi lịch lặp nhưng có tuần nghỉ | Không tạo buổi học vào ngày nghỉ nếu chưa có ngoại lệ hợp lệ |
| Sinh viên vừa đăng ký thêm lớp sau khi phân tích | Kiểm tra lại phát hiện xung đột mới trước xác nhận |
| Hai yêu cầu tranh suất cuối | Chỉ một yêu cầu được cấp suất; người còn lại giữ quyền ở lớp nguồn |
| Gửi lại cùng yêu cầu chuyển lớp | Không nhân đôi đăng ký, thu phí hoặc thông báo xác nhận |
| Lời mời danh sách chờ dựa trên lịch cũ | Không tự xác nhận người nhận vào lịch mới chưa được xử lý |
| Sinh viên không phản hồi | Không tự rút đăng ký nếu chính sách không cho phép |
| Phúc khảo làm thay đổi kết quả tiên quyết | Quyết định đã có hiệu lực được xét theo chương trình áp dụng; hồ sơ điểm vẫn có lịch sử riêng |
| Công nhận tín chỉ chưa được duyệt | Không coi như đã đủ điều kiện chỉ vì sinh viên đã nộp hồ sơ |
| Lớp thay thế khác cấu trúc đánh giá | Không tự sao chép điểm thiếu căn cứ |
| Đồng bộ lịch sang một bên thất bại | Hiển thị trạng thái chưa ổn định và xử lý sai lệch; không báo đã hoàn tất toàn bộ |
| Phương án mới tiếp tục bị đổi | Phát sinh phiên bản tiếp theo, đánh giá lại tác động; không sửa âm thầm bản đã công bố |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Sửa lịch theo mã học phần cho tất cả kỳ | Nhầm học phần với lớp học phần, làm đổi cả lịch sử học lại hoặc lớp khác | Khoanh đúng lớp, kỳ, phiên bản và tập buổi tương lai; đối chiếu lần đăng ký bị tác động trước khi duyệt |
| Kết luận không ảnh hưởng vì hai buổi không chồng giờ | Bỏ qua cơ sở và thời gian di chuyển; sinh viên vẫn không thể có mặt | Kiểm tra cả giao thời gian và khoảng chuyển tiếp có căn cứ; thiếu dữ liệu thì ghi chưa kết luận, không ghi đạt |
| Cộng số người trùng lịch, đi lại và danh sách chờ thành một tổng | Một người có nhiều vấn đề, trong khi người chờ chưa có đăng ký xác nhận; báo cáo sai quy mô | Khử trùng theo sinh viên trong tập đăng ký hiệu lực; giữ số vấn đề và số người chờ thành chỉ tiêu riêng |
| Hủy đăng ký nguồn trước rồi mới xin suất đích | Lớp đích có thể vừa đầy, sinh viên mất cả hai lớp | Chỉ kết thúc hiệu lực nguồn khi suất đích được xác nhận trong cùng kết quả chuyển; thất bại thì nguồn còn nguyên |
| Hết hạn giữ suất hoặc sinh viên im lặng thì tự rút học phần | Đánh đồng thời hạn của suất đích với quyền học ở nguồn; gây mất quyền học và sai phí | Giải phóng đúng suất giữ chưa xác nhận, giữ nguồn và chuyển hồ sơ sang nhắc/hỗ trợ theo chính sách |
| Dùng chương trình mới nhất hoặc hồ sơ phúc khảo đang chờ làm căn cứ đủ tiên quyết | Bỏ qua chương trình theo khóa và hiệu lực quyết định; chuyển sai học phần hoặc công nhận sai điều kiện | Đối chiếu cơ sở, khóa, chương trình/phiên bản và kết quả đã có hiệu lực; hồ sơ chờ chỉ là việc cần theo dõi |
| Báo hoàn tất khi thông báo đã gửi hoặc chỉ một bên đã nhận lịch mới | Nhầm hoạt động truyền tin với kết quả học vụ; điểm danh và lịch giảng viên có thể vẫn sai | Tách trạng thái gửi/nhận/lựa chọn; đối chiếu phiên bản trên từng đầu mối và chỉ đóng khi mọi vấn đề bắt buộc đã có kết quả |

## Bài thực hành

Mỗi bài dưới đây là một tình huống độc lập; không cộng số liệu giữa các bài hoặc với sản phẩm mẫu CS201.

### Bài 1. Tính phạm vi ảnh hưởng và quyền giữ đăng ký

Một trường giả định có chính sách cho phép giữ suất chuyển lớp trong 24 giờ và không cho tự hủy đăng ký của người không phản hồi. Lớp nguồn có 40 sinh viên đã đăng ký. Phương án đổi lịch gây ảnh hưởng tới:

- 6 người trùng lịch học.
- 3 người không đủ thời gian di chuyển, trong đó 1 người cũng thuộc nhóm trùng lịch.
- Lớp thay thế có 4 suất có thể cấp và chưa có suất giữ.
- 2 trong 4 sinh viên được giữ suất chưa phản hồi khi hết 24 giờ.

Hãy trả lời:

1. Có bao nhiêu sinh viên bị ảnh hưởng duy nhất?
2. Chỉ với 4 suất lớp thay thế có thể tuyên bố giải quyết toàn bộ không?
3. Hết thời hạn giữ suất có đồng nghĩa được hủy đăng ký nguồn của 2 người chưa phản hồi không?
4. Nếu chương trình mới nhất cho phép môn thay thế nhưng chương trình áp dụng cho khóa sinh viên không nêu, có thể tự chuyển không?
5. Trước khi xác nhận người khác nhận suất vừa hết hạn, cần kiểm tra gì?

Đầu ra: năm kết luận có giải thích, gồm phép tính số người duy nhất và phân biệt hết hạn giữ suất với mất hiệu lực đăng ký nguồn.

### Bài 2. Kiểm tra theo buổi và cơ sở

Đề xuất V2 của lớp A có hai buổi tại cơ sở Nam: ngày 10/03/2027 và 17/03/2027, đều 13:00–15:00. Sinh viên S có lớp B đã xác nhận ngày 10/03 từ 14:30–16:00 tại Nam; ngày 17/03 không có B. Ngày 17/03, S có lớp C ở Bắc kết thúc 12:30; quy tắc áp dụng yêu cầu 45 phút di chuyển Bắc → Nam. Không có buổi bắt buộc khác trong hai ngày. Các buổi này đều chưa diễn ra.

Đầu ra: bảng hai ngày với loại vướng mắc, phép kiểm tra và quyết định có được kết luận V2 phù hợp với S không; đề xuất một hướng điều chỉnh cần kiểm chứng thay vì bỏ qua vướng mắc.

### Bài 3. Tranh suất cuối và gửi lại yêu cầu

Lớp nguồn CS220-A có 35 đăng ký hiệu lực, gồm S01 và S02. Lớp đích CS220-B có sức chứa 30, đã xác nhận 28 và đang giữ hợp lệ 1 suất cho S03. S01, S02 cùng xin chuyển vào B; cả hai đủ điều kiện học vụ và không trùng V2. Chính sách giả định đã duyệt cho đợt này quy định ưu tiên S01 trước S02; suất của S03 không được lấy lại. S01 được xác nhận rồi gửi lại đúng yêu cầu đó vì chưa thấy phản hồi. Không có thay đổi khác.

Đầu ra: số suất thực sự còn cấp trước xử lý; kết quả của từng yêu cầu, kể cả yêu cầu gửi lại; cân đối sĩ số/giữ suất cuối cùng của A và B, cùng cách bảo vệ S02.

### Bài 4. Chuyển học phần khác và bảo toàn hồ sơ học vụ

Hai sinh viên bị ảnh hưởng bởi đổi lịch HP200 tại cùng một cơ sở. Chính sách tại cơ sở cho phép xét phương án thay thế nhưng bắt buộc căn cứ chương trình theo khóa:

- R thuộc K2024, CT24 v2, đang học lại HP200. HP210 chỉ được thay HP200 khi có quyết định công nhận tương ứng cho R; hồ sơ công nhận của R còn chờ. R cũng đang phúc khảo học phần tiên quyết, kết quả có hiệu lực hiện tại chưa đạt. Điểm đã có của lần đăng ký HP200 phải được giữ lịch sử.
- T thuộc K2025, CT25 v1. HP211 được phép thay HP200 theo quyết định đã có hiệu lực cho T; tiên quyết đã đạt. Lớp HP211 còn suất cấp được và lịch phù hợp, T đã lựa chọn chuyển; cấu trúc điểm thành phần khác HP200 và chưa có quyết định chuyển điểm.

Đầu ra: bảng quyết định cho R và T, phân biệt điều kiện chuyển đăng ký với việc chuyển điểm; nêu dữ liệu phải bảo toàn, hồ sơ chờ cần theo dõi và lý do không tạo thêm lần thi chỉ vì chuyển lớp.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án 4 bài thực hành</summary>

**Bài 1**

1. Có 6 + 3 − 1 = **8 người**, không phải 9.
2. Không. Ngay cả khi cả 4 suất đều dùng được và được xác nhận, vẫn còn ít nhất 4 người cần phương án khác.
3. Không. Hết hạn suất giữ ở lớp đích không tự chấm dứt đăng ký nguồn. Cần xử lý phản hồi quá hạn theo chính sách đã cho.
4. Không thể chỉ dựa vào chương trình mới nhất. Cần căn cứ tương đương/thay thế có hiệu lực đối với đúng khóa, chương trình và hồ sơ.
5. Kiểm tra suất giữ thực sự đã hết hạn và được giải phóng, chưa chuyển thành đăng ký xác nhận, người nhận tiếp theo có quyền nhận suất, lịch hiện tại không xung đột và yêu cầu không bị xử lý lặp.

**Bài 2**

| Ngày | Phép kiểm tra | Kết luận |
|---|---|---|
| 10/03/2027 | A 13:00–15:00 giao B 14:30–16:00 trong khoảng 14:30–15:00 | Trùng buổi; không thể kết luận V2 phù hợp |
| 17/03/2027 | Từ 12:30 đến 13:00 có 30 phút, nhỏ hơn 45 phút cần thiết | Không chồng giờ nhưng không đủ thời gian đổi cơ sở |

Có thể tìm phòng phù hợp ở giờ cũ hoặc lớp đích có lịch khác, sau đó kiểm tra lại cả hai ngày và các ràng buộc liên quan. Chỉ dời buổi ngày 10/03 chưa giải quyết được trở ngại ngày 17/03.

**Bài 3**

Suất cấp được ban đầu là **30 − 28 − 1 = 1**. S01 nhận suất theo cơ chế ưu tiên đã cho; S02 không được xác nhận và vẫn ở A, đồng thời có kết quả chờ/hỗ trợ rõ ràng theo chính sách. Yêu cầu gửi lại của S01 trả cùng kết quả đã xác nhận, không tiêu thụ thêm suất.

Cuối cùng A có **34** đăng ký hiệu lực; B có **29** đăng ký hiệu lực và **1** suất giữ của S03, tổng cam kết bằng 30. Không được báo B còn 1 suất có thể cấp: chênh lệch giữa sức chứa và sĩ số đã được suất giữ hợp lệ chiếm dụng. Không hủy nguồn của S02 hoặc lấy suất S03 để làm cả hai yêu cầu thành công.

**Bài 4**

| Sinh viên | Quyết định gợi ý | Lý do và dữ liệu giữ lại |
|---|---|---|
| R | Chưa xác nhận chuyển sang HP210; giữ lần đăng ký nguồn và tìm phương án hợp lệ khác trong thời gian chờ | Thiếu quyết định công nhận có hiệu lực, không được dùng hồ sơ phúc khảo chờ như kết quả đã đạt. Giữ tính chất học lại, điểm đã có và liên kết hai hồ sơ chờ; xét lại theo CT24 v2 khi quyết định có hiệu lực |
| T | Đủ các điều kiện chuyên môn đã nêu để trình/thực hiện chuyển đăng ký theo đúng thẩm quyền, sau kiểm tra lại và bảo đảm suất đích | Quyết định thay thế thuộc CT25 v1 đã có hiệu lực, tiên quyết và lịch đạt. Chưa được tự sao chép điểm thành phần; phải có đối chiếu và quyết định chuyển điểm riêng |

Việc hoàn tất đăng ký của T không có nghĩa hồ sơ xử lý ảnh hưởng đã đóng nếu phần điểm còn mở. Lưu liên kết đăng ký nguồn/đích, kết quả đánh giá nguồn, căn cứ chương trình và người chịu trách nhiệm xử lý điểm. R và T không phát sinh lần thi chỉ vì di chuyển nơi tổ chức học; lần thi chỉ thay đổi khi có nghiệp vụ đánh giá riêng có căn cứ.

</details>

## Câu hỏi tự kiểm tra

1. Đổi giờ cùng lớp, chuyển sang lớp học phần khác và đổi lần thi khác nhau ở đối tượng nào?
2. Tại sao kiểm tra mẫu “thứ Tư hằng tuần” không đủ để kết luận không trùng lịch?
3. “Thông báo đã phát đến kênh nhận” có chứng minh sinh viên đã chọn chuyển lớp không? Cần thêm bằng chứng gì?
4. Sự đồng ý của toàn bộ sinh viên có thể làm hợp lệ một phòng không đủ sức chứa không? Vì sao?
5. Trong ví dụ CS201, tại sao 4 người chờ không được cộng thành 42 đăng ký đã xác nhận, nhưng vẫn phải được xử lý thông tin?
6. Nếu lịch của sinh viên đã là V2 nhưng lịch điểm danh vẫn là V1, hồ sơ đang ở trạng thái nào và có được đóng không?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. Đổi giờ cùng lớp thay tập buổi/phiên bản lịch; chuyển lớp thay nơi gắn hiệu lực đăng ký và cần liên kết nguồn/đích; đổi lần thi thuộc hồ sơ đánh giá. Tách các đối tượng để không tạo lịch sử học hoặc thi giả khi chỉ đổi cách tổ chức học.
2. Mẫu lặp chưa phản ánh ngày nghỉ, học bù, ngoại lệ và hoạt động bắt buộc theo ngày. Phải khai triển tập buổi thực tế rồi so với các cam kết hiện tại để không bỏ sót một xung đột chỉ xảy ra một lần.
3. Không. Cần lựa chọn/xác nhận cụ thể của sinh viên gắn với phương án và lịch hiện hành theo chính sách; trạng thái phát tin chỉ chứng minh một bước truyền đạt, không thay thế ý chí lựa chọn.
4. Không. Đồng ý không làm tăng sức chứa và không thay thẩm quyền an toàn/chuyên môn. Cần phòng hoặc phương án tổ chức đáp ứng điều kiện được duyệt, không hạ ràng buộc cứng xuống thành ưu tiên mềm.
5. Người chờ chưa có đăng ký xác nhận vào A, nên mẫu số đăng ký ban đầu vẫn 38. Tuy vậy lời mời và lựa chọn nhận suất của họ phụ thuộc lịch, nên phải được cập nhật V2 và xét lại khả năng tham gia.
6. Hồ sơ đã kích hoạt nhưng chưa ổn định; không được đóng. Phải ghi nhận sai lệch, giao người sửa và đối chiếu lại đầu mối điểm danh, nếu không sinh viên có thể bị ghi vắng theo lịch cũ dù học đúng lịch mới.

</details>

## Checklist nghiệm thu

- [ ] Xác định đúng học phần, lớp học phần, kỳ học và tập buổi thay đổi; không ghi đè buổi đã diễn ra.
- [ ] Ghi được cơ sở, chương trình theo từng khóa và phiên bản/hiệu lực của từng chính sách dùng để quyết định.
- [ ] Đếm sinh viên bị ảnh hưởng duy nhất, tách số vấn đề, lần đăng ký hiệu lực và hồ sơ danh sách chờ.
- [ ] Kiểm tra toàn bộ buổi thực tế, ngoại lệ, tài nguyên và khoảng di chuyển có căn cứ; dữ liệu thiếu không được đánh dấu đạt.
- [ ] Mỗi trường hợp bị ảnh hưởng có phương án hợp lệ hoặc người chịu trách nhiệm xử lý tiếp; chưa đủ điều kiện thì chưa kích hoạt.
- [ ] Suất giữ có chủ thể và thời hạn; kiểm thử hai yêu cầu tranh suất cuối và yêu cầu gửi lại không làm vượt cam kết sức chứa.
- [ ] Chuyển lớp bảo toàn nguồn khi thất bại, chỉ tiêu thụ một suất đích và giữ liên kết lịch sử đăng ký khi thành công.
- [ ] Kiểm tra học lại, tiên quyết, phúc khảo, công nhận tín chỉ và chuyển điểm theo quyết định có hiệu lực, không tự thay đổi lần thi.
- [ ] Thông báo nêu lịch trước/sau, hiệu lực, lựa chọn, hạn và hỗ trợ; thông tin ảnh hưởng cá nhân chỉ được gửi cho đúng phạm vi người nhận.
- [ ] Đối chiếu lịch chính thức, phòng, giảng viên, điểm danh và các việc phí/hỗ trợ; chỉ đóng khi đạt điều kiện nghiệm thu đã duyệt.

## Kết luận

Đổi lịch sau đăng ký là thay đổi cam kết tổ chức học, không chỉ thay một ô thời khóa biểu. Phương án tốt phải kiểm chứng lịch theo từng buổi, điều kiện theo từng sinh viên và chương trình theo từng khóa; đồng thời bảo vệ suất học, danh sách chờ, dữ liệu điểm và quyền lợi theo đúng chính sách của cơ sở đào tạo.

Hồ sơ chỉ nên được coi là ổn định khi lịch mới đã nhất quán và từng trường hợp bị ảnh hưởng có kết quả xử lý rõ ràng, không phải khi nút “Lưu lịch” báo thành công.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**. Tra cứu nội dung về kế hoạch giảng dạy, học tập, đăng ký học tập và trách nhiệm quy định cụ thể của cơ sở đào tạo; đối chiếu bản và văn bản sửa đổi có hiệu lực với trường hợp thực tế. Nguồn chính thức: [Cổng Bộ GDĐT](https://moet.gov.vn/).
2. **European Commission, ECTS Users’ Guide (2015)**. Tra cứu cấu phần học tập, kết quả học tập, tín chỉ và công nhận để kiểm chứng phương án thay thế/chuyển lớp không bị hiểu thành tự động công nhận tín chỉ. Nguồn chính thức: [European Education Area](https://education.ec.europa.eu/).
3. **1EdTech, Learning Information Services (LIS) 2.0, Course Management Services và Membership Management Services**. Tra cứu cách phân biệt đơn vị tổ chức học và quan hệ người học tham gia, hỗ trợ đối chiếu lớp/đăng ký khi lịch và các đầu mối dữ liệu được đồng bộ. Nguồn chính thức: [1EdTech](https://www.1edtech.org/).

Các nguồn trên cung cấp khung quy định và khái niệm; không tự đặt ra thời hạn giữ suất, thứ tự ưu tiên hay quyền hoàn phí của ví dụ. Khi áp dụng phải kèm quy chế, quyết định và lịch học vụ đúng phiên bản của cơ sở đào tạo.
