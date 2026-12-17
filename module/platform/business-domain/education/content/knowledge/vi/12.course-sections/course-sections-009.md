# Tách lớp, ghép lớp và chuyển danh sách đăng ký

> **Trọng tâm bài học:** Phân tích tách, ghép lớp như một phương án bảo toàn quyền học của từng lần đăng ký, không chỉ chuyển tên giữa hai danh sách. **Nguyên tắc cốt lõi:** Chỉ kết thúc bố trí nguồn khi bố trí đích đã hợp lệ theo chương trình của sinh viên và chính sách có phiên bản của cơ sở đào tạo; lịch sử học, thi, điểm và học phí phải còn truy vết được.

## Mục tiêu học tập

- Phân biệt tách lớp, ghép hành chính và học chung để chọn hình thức tổ chức phù hợp.
- Xác định tập đăng ký, mục chờ và dữ liệu học vụ bị tác động trong một phương án cụ thể.
- Kiểm chứng điều kiện tiên quyết, công nhận tín chỉ và xung đột lịch theo chương trình áp dụng cho từng khóa.
- Tính sức chứa còn có thể cam kết, kể cả giữ chỗ, dành suất và yêu cầu tranh suất cuối.
- Lập hồ sơ chuyển và tiêu chí đối soát để bảo toàn lần đăng ký, học lại, lần thi, phúc khảo và nghĩa vụ tài chính khi chuyển toàn bộ hoặc một phần.

## 1. Phạm vi nghiệp vụ

Tách hoặc ghép lớp học phần thường xuất phát từ sĩ số thực tế, năng lực phòng học, phân công giảng viên hoặc nhu cầu mở thêm lựa chọn lịch học. Quyết định này tác động trực tiếp đến quyền được học của sinh viên. Một danh sách được chuyển đúng số dòng vẫn có thể sai nghiệp vụ nếu làm mất suất đã xác nhận, đổi lần học lại, thu học phí hai lần hoặc đưa sinh viên vào lịch không thể tham dự.

Trong phạm vi **BUSINESS_DOMAIN_EDUCATION**, bài học tập trung vào cách phân tích việc tổ chức lại lớp học phần và chuyển các đăng ký liên quan. Nội dung nối hoạt động mở lớp, đăng ký học phần, xếp lịch với tổ chức thi, quản lý điểm và học phí; không trình bày lại kiến thức BA cơ bản.

**Lưu ý về chính sách:** Toàn bộ cơ sở đào tạo, mã chương trình, ngày hiệu lực và ngưỡng số lượng trong các ví dụ dưới đây đều là dữ liệu giả định để học phân tích nghiệp vụ. Không dùng chúng như quy định chung cho mọi trường. Khi làm dự án thực tế, từng quy tắc phải có cơ sở đào tạo, phạm vi áp dụng, mã phiên bản, thời gian hiệu lực và người có thẩm quyền phê duyệt.

## 2. Phân biệt đúng các đối tượng trước khi chuyển

| Đối tượng | Ý nghĩa trong nghiệp vụ | Điều phải giữ rõ khi tổ chức lại lớp |
|---|---|---|
| Học phần | Đơn vị học thuật trong danh mục, có mã, nội dung, số tín chỉ và điều kiện học tập | Hai lớp cùng tên chưa chắc cùng học phần hoặc cùng phiên bản nội dung |
| Chương trình áp dụng | Phiên bản chương trình được gán cho một khóa hoặc từng sinh viên theo quyết định hợp lệ | Dùng để xét học phần thuộc nhóm nào, điều kiện tiên quyết, tương đương và công nhận tín chỉ |
| Kỳ học | Khoảng thời gian học vụ có lịch, đợt đăng ký, thời hạn rút và kế hoạch thi | Chuyển sang kỳ khác không được coi là đổi lớp trong cùng kỳ |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong kỳ, có lịch, giảng viên, sức chứa và trạng thái mở | Là nguồn hoặc đích của việc chuyển đăng ký |
| Lần đăng ký | Hồ sơ một sinh viên đăng ký học phần cho một lần học theo định nghĩa của trường | Đổi lớp do trường tổ chức lại không mặc nhiên tạo một lần học mới |
| Thành viên lớp | Việc một lần đăng ký thuộc lớp học phần nào, có thời điểm bắt đầu và kết thúc hiệu lực | Có thể thay đổi mà vẫn giữ cùng hồ sơ lần đăng ký |
| Lần thi | Một lần dự thi hoặc đánh giá theo điều kiện và cách đánh số của cơ sở đào tạo | Không tăng số lần thi chỉ vì đổi lớp; không xóa lần thi đã phát sinh |
| Mục danh sách chờ | Yêu cầu chờ suất của một sinh viên với điều kiện, thứ tự ưu tiên và trạng thái riêng | Chưa phải một đăng ký đã được xác nhận có chỗ |

Ví dụ: sinh viên SV025 có lần đăng ký DK025 của học phần CSDL201 trong kỳ HK1-2027. DK025 đang thuộc lớp A. Khi lớp A tách ra và SV025 chuyển sang B, hồ sơ có thể ghi nhận một quan hệ thành viên lớp mới. Theo chính sách minh họa trong bài, DK025 vẫn là cùng một lần đăng ký, cùng mục đích học lần đầu hoặc học lại và cùng lịch sử tài chính.

Nếu hệ thống hiện tại buộc phải tạo mã đăng ký mới khi đổi lớp, cần một liên kết nghiệp vụ rõ ràng giữa hồ sơ cũ và mới, cùng dấu hiệu “thay thế hành chính”. Hồ sơ cũ không được biến thành một lần bỏ học có phạt, và hai hồ sơ không được cùng tính tín chỉ hoặc học phí cho một nghĩa vụ. Không được lấy giới hạn kỹ thuật làm định nghĩa cho lần học của sinh viên.

## 3. Ba loại thay đổi có hệ quả khác nhau

### 3.1. Tách lớp

Tách lớp là phân chia toàn bộ hoặc một phần đăng ký của một lớp nguồn sang nhiều lớp có tổ chức giảng dạy riêng.

Có hai phương án phổ biến:

1. **Giữ lớp nguồn và mở thêm lớp:** một số sinh viên ở lại A, số còn lại chuyển sang B. A vẫn có hiệu lực sau tách.
2. **Thay thế lớp nguồn:** A ngừng tiếp nhận, danh sách được phân vào B và C. A chỉ được đóng theo mốc đã duyệt khi các đăng ký còn hiệu lực đã được xử lý đầy đủ.

Không được chỉ chia theo số lượng nếu hai nhóm có lịch, cơ sở học, ngôn ngữ giảng dạy hoặc điều kiện thực hành khác nhau. Cách phân nhóm cần nêu rõ: sinh viên tự chọn, theo nguyện vọng đã thu thập, theo nhóm chương trình hay phân bổ hành chính theo chính sách của trường.

### 3.2. Ghép lớp hành chính

Ghép hành chính là hợp nhất đăng ký từ các lớp nguồn vào một lớp đích có danh sách quản lý chính thức.

Lớp đích có thể:

- Là một lớp nguồn được giữ lại.
- Là lớp đã mở và đang có người học.
- Là lớp mới thay thế các lớp nguồn.

Nếu giữ lại một lớp nguồn làm đích, không chuyển lại những đăng ký vốn đã ở đó và không đếm chúng hai lần. Nếu mở lớp đích mới, chỉ đóng các lớp nguồn sau khi đáp ứng điều kiện kết thúc.

### 3.3. Học chung nhưng không ghép hồ sơ

Hai lớp có thể nghe giảng chung nhưng vẫn khác mã học phần, số tín chỉ, yêu cầu đánh giá hoặc đơn vị quản lý. Khi đó, có thể hình thành một **nhóm giảng dạy chung**, trong khi danh sách đăng ký chính thức của từng lớp vẫn được giữ riêng.

Ví dụ: lớp của chương trình tiêu chuẩn và lớp của chương trình giảng dạy bằng tiếng Anh không thể tự động hợp nhất chỉ vì cùng dùng một phòng. Phải xác nhận ngôn ngữ, nội dung, đánh giá và thỏa thuận với người học trước khi chọn hình thức tổ chức phù hợp.

| Câu hỏi | Tách lớp | Ghép hành chính | Học chung |
|---|---|---|---|
| Danh sách đăng ký chính thức có đổi lớp không? | Có với người được chuyển | Có với người không ở lớp đích | Không nhất thiết |
| Có thể có nhiều lịch hoặc nhóm thực hành? | Có | Có nếu mô hình lớp cho phép | Có, nhưng phải quản lý tài nguyên chung |
| Có hợp nhất điểm và lần thi tự động không? | Không | Không | Không |
| Sức chứa cần kiểm tra | Từng lớp đích và tài nguyên liên quan | Tổng tải đích sau ghép | Tải chung của buổi học, phòng và từng nhóm |
| Lịch sử lớp cũ có được xóa không? | Không | Không | Không |

**Khác học phần, khác kỳ hoặc khác chương trình không phải là điều kiện để “ghép bằng cách đổi mã”.** Các trường hợp đó có thể cần quy trình thay thế học phần, công nhận tương đương hoặc điều chỉnh kế hoạch học tập riêng.

## 4. Bộ chính sách giả định dùng xuyên suốt bài

Cơ sở đào tạo giả định là **Trường Đại học Minh Hòa**, viết tắt MH. Quyết định tổ chức lại lớp trong các ví dụ áp dụng chính sách **MH-QLDT-2027.1**, có hiệu lực từ ngày 01/06/2027 cho kỳ HK1-2027.

| Thành phần | Dữ kiện minh họa |
|---|---|
| Học phần | CSDL201, Cơ sở dữ liệu, 3 tín chỉ |
| Khóa K25 | Chương trình CNTT-K25-v1.2, tiên quyết là đã đạt CTDL101 |
| Khóa K26 | Chương trình CNTT-K26-v2.0, tiên quyết là đã đạt CTDL101 và đã đạt LAB101 |
| Khả năng mở lớp dùng chung | Được phép cho hai khóa nếu đơn vị chuyên môn xác nhận cùng phiên bản đề cương và phương thức đánh giá |
| Chuyển lớp hành chính | Trong cùng kỳ, cùng học phần, cùng nghĩa vụ học tập; không tự tạo lần học hoặc lần thi mới |
| Kiểm tra điều kiện học vụ | Kiểm tra chương trình của từng sinh viên; trường hợp điều kiện cũ bị thay đổi hoặc công nhận tín chỉ bị thu hồi phải chuyển người có thẩm quyền xử lý |
| Bảo đảm quyền học | Người đã có suất được bảo toàn suất nguồn cho tới khi hoàn tất bố trí đích hoặc có phương án thay thế được duyệt |
| Xung đột lịch | Không được chuyển vào lịch học hoặc lịch thi đã công bố bị trùng; kiểm tra cả các buổi và nhóm bắt buộc |
| Danh sách chờ | Khi ghép hàng chờ tương thích: ưu tiên nhóm được chính sách quy định, rồi thời điểm chờ hợp lệ, rồi mã mục chờ để phá hòa |
| Tài chính | Chuyển hành chính không tự sinh lần thu học phí mới; mọi chênh lệch cần được giải trình theo biểu phí áp dụng |
| Phê duyệt | Phòng đào tạo phê duyệt phương án; đơn vị chuyên môn xác nhận khả năng dạy và đánh giá; phòng tài chính xử lý điều chỉnh liên quan |

Các điều khoản trên chỉ có giá trị trong tình huống MH. Một trường khác có thể yêu cầu sinh viên đồng ý trước khi thay đổi lịch, cho phép một số dạng học trùng có kiểm soát hoặc quy định khác về học lại. Khi chuyển sang bối cảnh đó, phải thay chính sách chứ không sửa kết quả kiểm tra cho “vừa” danh sách.

Phiên bản chương trình và phiên bản chính sách học vụ là hai chiều độc lập. Sinh viên K25 không mặc nhiên dùng điều kiện tiên quyết của K26 vì đang học cùng một lớp. Bản chính sách mới cũng không tự ghi đè quyết định chuyển lớp đã có hiệu lực nếu không có điều khoản chuyển tiếp.

## 5. Xác định phạm vi tác động

Trước khi đề xuất, cần lập danh sách ảnh hưởng theo trạng thái, không chỉ lấy bảng sinh viên đang hiện trên màn hình.

| Nhóm hồ sơ | Cách xử lý cần xác định |
|---|---|
| Đăng ký đã xác nhận | Phải có đích hợp lệ hoặc phương án ngoại lệ; không làm mất quyền học |
| Đăng ký đang giữ chỗ có hạn | Kiểm tra hạn giữ, chủ sở hữu chỗ và việc giữ được chuyển sang đâu |
| Hồ sơ chờ duyệt học vụ | Không tự coi là đã đủ điều kiện hoặc đã có suất |
| Danh sách chờ | Chuyển hàng chờ, mời nhận suất hoặc kết thúc chờ theo chính sách, không nhập thành danh sách chính thức |
| Đăng ký đã rút hoặc bị hủy | Giữ lịch sử; không “hồi sinh” vì có trong tệp xuất cũ |
| Đăng ký học lại hoặc cải thiện | Giữ loại lần học và liên kết kết quả trước; không đánh dấu thành lần đầu |
| Hồ sơ có điểm, chuyên cần hoặc lần thi | Kiểm tra khả năng tiếp tục đánh giá và bảo toàn bằng chứng |
| Hồ sơ đang phúc khảo | Bảo toàn liên kết đến lần thi, bài thi, điểm gốc và yêu cầu phúc khảo |

Một sinh viên có thể xuất hiện trong nhiều danh sách do đã gửi nguyện vọng đổi lớp, có tên ở hàng chờ và đang giữ một suất nguồn. Cần nhận diện theo sinh viên, học phần, kỳ và lần đăng ký hợp lệ; không khử trùng chỉ bằng họ tên.

### 5.1. Cấu trúc tối thiểu của phương án

Một phương án tổ chức lại lớp nên nêu được:

- Mã phương án, lý do, người đề xuất và phạm vi kỳ học.
- Lớp nguồn, lớp đích, hình thức tách hoặc ghép và các lịch liên quan.
- Sức chứa đã phê duyệt, số đã có chỗ, số giữ chỗ và giới hạn tài nguyên chung.
- Danh sách đăng ký dự kiến chuyển cùng lớp đích cụ thể.
- Danh sách chờ và cách tính lại thứ tự theo đúng chính sách.
- Phiên bản chương trình của từng nhóm sinh viên và căn cứ tương đương, nếu có.
- Ảnh hưởng đến học lại, công nhận tín chỉ, đánh giá, thi, điểm và học phí.
- Thời điểm dữ liệu được chốt để thẩm định, cùng điều kiện phải kiểm tra lại trước khi có hiệu lực.
- Cách xử lý người không thể chuyển, cơ chế thông báo và mốc xác nhận của người học.
- Cách khôi phục hoặc sửa sai mà không xóa lịch sử.

“Chốt danh sách” không đồng nghĩa dữ liệu liên quan sẽ đứng yên. Trong thời gian chờ duyệt, sinh viên có thể rút học phần khác, nhận điểm mới, có quyết định công nhận tín chỉ hoặc mất hiệu lực một giấy miễn học. Phương án phải chỉ rõ dữ liệu nào được bảo lưu theo chính sách và dữ liệu nào cần kiểm tra lại.

## 6. Các điều kiện phải kiểm chứng

### 6.1. Tính tương thích học thuật

Với từng đăng ký, đối chiếu tối thiểu:

1. Học phần và phiên bản đề cương ở đích có đáp ứng nghĩa vụ trong chương trình được gán cho sinh viên không?
2. Số tín chỉ, thành phần lý thuyết, thực hành và yêu cầu đánh giá có phù hợp không?
3. Điều kiện tiên quyết hoặc song hành được áp dụng theo chương trình nào?
4. Những học phần đã đạt hoặc được công nhận tín chỉ có còn hiệu lực để làm bằng chứng không?
5. Sinh viên học lại, học cải thiện hoặc học theo quyết định đặc biệt có giới hạn nào khác không?
6. Có cần phê duyệt cá nhân và căn cứ miễn điều kiện nào không?

Trong ví dụ MH, sinh viên K26 có CTDL101 nhưng chưa đạt LAB101 không được xem là đủ điều kiện chỉ vì một sinh viên K25 cùng lớp không cần LAB101.

Nếu sinh viên K26 có quyết định công nhận tín chỉ LAB101, phải kiểm tra mã quyết định, phạm vi áp dụng và hiệu lực của quyết định đó. Chỉ nhìn tên môn đã học ở trường khác chưa đủ. Nếu việc công nhận bị thu hồi sau lần đăng ký ban đầu, chuyển hồ sơ cho bộ phận học vụ; không âm thầm xóa suất nguồn, cũng không tự cấp ngoại lệ mới.

Chuyển hành chính cũng không phải một lần đăng ký tự nguyện mới. Trường phải quy định có tái xét toàn bộ điều kiện hay bảo lưu kết quả xét trước đó. Với MH-QLDT-2027.1, điều kiện hiện tại được kiểm tra để phát hiện sai lệch; sai lệch không được xử lý bằng cách tự động loại sinh viên khỏi cả hai lớp.

### 6.2. Khả năng tham gia thực tế

Kiểm tra lịch phải bao gồm:

- Tất cả buổi trong khoảng ngày có hiệu lực, không chỉ một mẫu thời khóa biểu tuần.
- Tuần học xen kẽ, buổi bù và buổi thực hành bắt buộc.
- Nhóm lý thuyết và nhóm thực hành phải đăng ký theo cặp.
- Lịch thi đã công bố và điều kiện dự thi của từng người.
- Cơ sở học, thời gian di chuyển và yêu cầu học trực tiếp hoặc trực tuyến nếu chính sách có quy định.
- Những lịch cá nhân đã xác nhận sau lần thẩm định đầu tiên.

Nếu B học thứ Tư và C học thứ Sáu, việc tổng sĩ số B cộng C vừa bằng A không chứng minh mọi sinh viên đều chuyển được. Khả năng tham gia cần được xét trên từng người và toàn bộ lựa chọn đích.

### 6.3. Sức chứa và suất đã cam kết

Sức chứa lớp được phê duyệt có thể thấp hơn số ghế trong phòng vì số máy, thiết bị, giới hạn an toàn hoặc khả năng hướng dẫn thực hành. Đổi sang phòng lớn hơn không tự làm tăng giới hạn đã phê duyệt.

Tại cùng một thời điểm đối soát, dùng các nhóm không giao nhau:

**Số chỗ đã cam kết = số đăng ký đã xác nhận ở đích + số giữ chỗ còn hiệu lực cho người khác + số chỗ dành riêng cho phương án chưa chuyển thành đăng ký.**

Khi chuyển thành công, phần chỗ dành riêng được giảm tương ứng và số đăng ký xác nhận tăng tương ứng. Không tính một chỗ đồng thời ở hai nhóm.

Điều kiện tối thiểu:

**Số chỗ đã cam kết ≤ sức chứa được phê duyệt của lớp đích.**

Nếu có hạn ngạch theo chương trình hoặc khóa, tổng lớp còn chỗ chưa đủ; phải kiểm tra hạn ngạch mà sinh viên được sử dụng. Với nhóm học chung, còn phải kiểm tra giới hạn phòng hoặc buổi học dùng chung ngoài giới hạn từng lớp.

Không coi suất của người sẽ chuyển đi là đã trống khi họ vẫn chưa có bố trí đích chắc chắn.

## 7. Quy trình nghiệp vụ từ đề xuất đến đóng phương án

### 7.1. Trạng thái của phương án

Một mô hình minh họa:

**Nháp → Đã thẩm định → Đã phê duyệt → Sẵn sàng thực hiện → Đang thực hiện → Đã áp dụng → Đã đối soát.**

Các nhánh bổ sung:

- **Cần sửa:** dữ liệu không còn phù hợp hoặc điều kiện chưa đạt.
- **Chờ xử lý ngoại lệ:** một phần hồ sơ chưa bố trí được.
- **Hủy phương án:** chưa có thay đổi hiệu lực hoặc đã có phương án đảo ngược được phê duyệt.
- **Dừng do lỗi:** cần xác định chính xác những chuyển đổi nào đã có hiệu lực trước khi tiếp tục.

Trạng thái phương án khác trạng thái lớp, trạng thái từng mục chuyển và trạng thái lần đăng ký. “Phương án đã phê duyệt” không đồng nghĩa sinh viên đã thuộc lớp mới.

```mermaid
flowchart TD
    A["Lập phương án và phạm vi"] --> B["Thẩm định từng đăng ký và tài nguyên"]
    B --> C{"Đủ điều kiện để phê duyệt?"}
    C -->|Chưa đủ| D["Sửa phương án hoặc xử lý ngoại lệ"]
    D --> B
    C -->|Đủ| E["Phê duyệt phiên bản phương án"]
    E --> F["Chuẩn bị suất và kiểm tra lại dữ liệu"]
    F --> G{"Dữ liệu còn phù hợp quyết định?"}
    G -->|Không| D
    G -->|Có| H["Chuyển đăng ký có bảo toàn suất nguồn"]
    H --> I["Đồng bộ danh sách và dữ liệu học vụ"]
    I --> J["Đối soát từng mục và toàn phương án"]
    J --> K{"Đủ bằng chứng kết thúc?"}
    K -->|Không| D
    K -->|Có| L["Đóng phương án và lớp nguồn đủ điều kiện"]
```

Nhánh quay lại không xóa các mục đã chuyển thành công. Khi có kết quả hiệu lực một phần, phải giữ sổ kết quả từng mục và chỉ sửa phần còn thiếu hoặc thực hiện quyết định sửa sai được duyệt.

### 7.2. Các bước và bằng chứng đầu ra

| Bước | Công việc chính | Kết quả cần có |
|---|---|---|
| 1. Đề xuất | Nêu lý do, lựa chọn tổ chức và danh sách nguồn, đích | Phương án có phạm vi rõ ràng |
| 2. Thẩm định | Kiểm tra học thuật, lịch, sức chứa, hàng chờ, đánh giá và tài chính | Danh sách đạt, bị chặn và cần xin ngoại lệ kèm lý do |
| 3. Phê duyệt | Xác nhận thẩm quyền, phiên bản chính sách và điều kiện thông báo hoặc đồng ý | Quyết định có hiệu lực, không chỉ một tệp danh sách |
| 4. Chuẩn bị thực hiện | Giữ hoặc dành suất theo chính sách; kiểm soát thay đổi danh sách nguồn và đích | Bố trí không tranh chấp với đăng ký mới |
| 5. Kiểm tra lại | So sánh dữ liệu hiện tại với dữ liệu đã duyệt | Sai lệch được giải quyết hoặc chuyển lại thẩm định |
| 6. Chuyển | Thực hiện từng đơn vị chuyển theo phạm vi đã duyệt | Mỗi đăng ký có kết quả xác định, không mất cả hai suất |
| 7. Đồng bộ | Cập nhật quyền học trực tuyến, danh sách giảng viên, thi và thông tin liên quan | Các hệ thống liên quan phản ánh đúng lớp có hiệu lực |
| 8. Đối soát | Kiểm tra sĩ số, hồ sơ, hàng chờ, học phí, điểm và thông báo | Có bằng chứng đủ để đóng phương án |

Nếu quyết định yêu cầu tất cả cùng chuyển hoặc không ai chuyển, phải thực hiện theo điều kiện toàn đợt đó. Nếu cho phép chuyển một phần, phải nêu rõ ai được chuyển trước, nguồn duy trì đến khi nào và ai chịu trách nhiệm xử lý phần còn lại.

Trường hợp chỉ có một giảng viên và không thể duy trì lớp nguồn, “giữ người bị chặn ở lớp cũ” chưa phải phương án hoàn chỉnh. Cần bố trí lớp thay thế, điều chỉnh lịch được duyệt hoặc một giải pháp học vụ khác trước khi đóng nguồn.

### 7.3. Giới hạn thay đổi sau phê duyệt

Đổi lớp đích, lịch học, biểu phí hoặc tập sinh viên vượt phạm vi đã duyệt phải quay lại bước thẩm định, phê duyệt theo chính sách. Không được thay tệp danh sách nhưng giữ nguyên dấu “đã duyệt” của phiên bản trước.

Có thể dùng số phiên bản phương án và thời điểm cập nhật đăng ký để phát hiện thay đổi. Đây là yêu cầu về tính nhất quán nghiệp vụ; việc dùng khóa, phiên giao dịch hay cơ chế kỹ thuật nào cần được thiết kế sau.

## 8. Ví dụ tách lớp: phân bổ đúng số và đúng người

### 8.1. Dữ kiện cơ sở

Trong HK1-2027 tại MH:

- Lớp A của CSDL201 có 60 đăng ký xác nhận, không có giữ chỗ khác.
- Đề xuất thay A bằng lớp B tối đa 35 người và C tối đa 25 người.
- B và C dùng cùng phiên bản đề cương, số tín chỉ và cách đánh giá được phép cho K25, K26.
- Tất cả 60 đăng ký đã được kiểm chứng theo chương trình tương ứng.
- Phân bổ đã duyệt: 35 đăng ký vào B, 25 vào C.
- Tất cả người được phân bổ đều có lịch phù hợp; đây là trường hợp cơ sở chưa có ngoại lệ.

Kết quả sau chuyển:

| Đối tượng | Trước chuyển | Sau chuyển |
|---|---:|---:|
| A: đăng ký còn hiệu lực | 60 | 0 |
| B: đăng ký còn hiệu lực | 0 | 35 |
| C: đăng ký còn hiệu lực | 0 | 25 |
| Tổng đăng ký học phần còn hiệu lực trong nhóm | 60 | 60 |

A được đóng sau khi xác nhận không còn đăng ký, giữ chỗ hoặc công việc chưa xử lý cần duy trì ở đó. Lịch sử 60 đăng ký từng thuộc A vẫn được giữ.

Sĩ số 35 và 25 không được hiểu thành 60 lần đăng ký mới. Số người học không đổi, nghĩa vụ tín chỉ không đổi và loại lần học của từng sinh viên không đổi.

### 8.2. Biến thể độc lập: hai người bị trùng lịch

Xét lại từ trạng thái ban đầu 60 người ở A, không cộng dồn với kết quả cơ sở.

Trong 35 người dự kiến sang B, có hai người phát sinh trùng lịch sau lần thẩm định. C đã đủ phân bổ 25 người. Nếu quyết định cho phép chuyển một phần và trường vẫn duy trì được A trong thời gian xử lý:

- 33 người sang B.
- 25 người sang C.
- Hai người vẫn giữ đăng ký hiệu lực ở A, được đánh dấu chờ bố trí.
- Tổng là 33 + 25 + 2 = 60.
- B còn hai chỗ, nhưng hai chỗ này không giải quyết được trùng lịch của hai người.
- A chưa được đóng; phương án chưa được đánh dấu hoàn tất toàn bộ.

Nếu không thể duy trì A, hoặc quyết định chỉ cho phép chuyển cả đợt, phải dừng áp dụng theo phạm vi tương ứng và xin phương án thay thế. Không được xem hai sinh viên là đã rút học.

## 9. Sản phẩm mẫu: hồ sơ ghép lớp có đối soát đầu-cuối

### 9.1. Dữ kiện và kiểm chứng sức chứa

Hai lớp nguồn X và Y của cùng học phần, cùng kỳ có lần lượt 18 và 16 đăng ký xác nhận. Lớp M là đích đã có 4 người, sức chứa phê duyệt là 40. Trong ví dụ này không có giữ chỗ khác, không có hạn ngạch cản trở và mọi hồ sơ đều tương thích.

Số đăng ký sau ghép:

**18 + 16 + 4 = 38 người.**

Còn tối đa hai chỗ có thể phân bổ sau khi tính các ràng buộc khác.

Nếu có ba người đăng ký mới vào M trong lúc chuyển, không thể hứa cùng lúc 34 chỗ cho đợt ghép và ba chỗ mới trên nền bốn người đang có, vì tổng sẽ là 41. Phương án cần dành đủ 34 chỗ trước khi tiếp tục nhận đăng ký tự do, hoặc kiểm tra và cam kết chỗ bằng một cơ chế bảo đảm không vượt 40.

Lựa chọn cách phân bổ hai chỗ cuối phải tuân thủ chính sách đăng ký và hàng chờ của MH. Cán bộ không được ưu tiên một yêu cầu đến sau chỉ vì yêu cầu đó được nhập thủ công.

Nếu sau đó các lớp học chung một buổi tại phòng giới hạn 36 người, sức chứa lớp M là 40 vẫn không đủ căn cứ cho 38 người dự cùng buổi. Phải sửa lịch hoặc tài nguyên, không chỉ sửa sĩ số trên phần mềm.

### 9.2. Bộ kết quả hoàn chỉnh của trường hợp cơ sở

Trở lại trường hợp cơ sở 18 + 16 + 4, **không cộng dồn** ba đăng ký mới hoặc phòng 36 chỗ ở các biến thể trên. Hồ sơ minh họa mang mã **PA-GHEP-01-v1**, thuộc MH, HK1-2027, CSDL201, chính sách MH-QLDT-2027.1. Các đăng ký K25, K26 đã được kiểm tra theo chương trình tương ứng ở mục 4; lịch học, lịch thi, đề cương, tài nguyên và điều kiện thông báo đều đạt. Không có chênh lệch nghĩa vụ học phí, không có giữ chỗ khác hay hàng chờ cần chuyển trong trường hợp cơ sở này.

**Nhật ký phương án mẫu:** Lập danh sách 34 đăng ký nguồn và 4 đăng ký sẵn có ở M → thẩm định từng hồ sơ → Phòng đào tạo duyệt v1 sau xác nhận chuyên môn → dành 34 chỗ tại M → kiểm tra lại trước hiệu lực → chuyển 18 từ X và 16 từ Y → xác nhận dữ liệu học vụ, tài chính và quyền truy cập lớp mới → đối soát rồi đóng X, Y khi không còn công việc cần duy trì. Đây là kết quả giả định đã hoàn tất để làm mẫu nghiệm thu, không phải báo cáo thao tác trên hệ thống thật.

| Nhóm đăng ký trong hồ sơ v1 | Kết quả thành viên lớp | Bằng chứng phải nằm trong sổ kết quả |
|---|---|---|
| Toàn bộ 18 đăng ký đang hiệu lực ở X | Kết thúc quan hệ X, mở quan hệ M cùng mốc hiệu lực được duyệt | 18 mục thành công, từng mục có mã lần đăng ký gốc, X → M, thời điểm và người thực hiện |
| Toàn bộ 16 đăng ký đang hiệu lực ở Y | Kết thúc quan hệ Y, mở quan hệ M cùng mốc hiệu lực được duyệt | 16 mục thành công, từng mục có mã lần đăng ký gốc, Y → M, thời điểm và người thực hiện |
| 4 đăng ký vốn có ở M | Giữ nguyên quan hệ M, không tạo mục chuyển giả | 4 hồ sơ đã kiểm chứng vẫn còn hiệu lực, không tính vào 34 mục chuyển |
| Học vụ và tài chính của cả 38 đăng ký | Giữ loại lần học, liên kết điểm, thi, phúc khảo nếu có; không phát sinh khoản thu hành chính mới | Biên bản xác nhận tiếp nhận dữ liệu và đối soát nghĩa vụ trước/sau |

**Biên bản đối soát mẫu:** X = 0, Y = 0, M = 38 đăng ký xác nhận; giữ chỗ khác = 0; suất dành cho phương án còn lại = 0 vì đã chuyển thành xác nhận. Có 34 mục chuyển thành công, 0 mục bị chặn, 0 mục chưa rõ kết quả; tổng 38 trước và sau bằng nhau. Danh sách giảng viên, quyền truy cập lớp mới và các dữ liệu đánh giá liên quan đã được xác nhận; các thông báo bắt buộc đã hoàn tất. Phòng đào tạo xác nhận đóng phương án; X, Y dừng tổ chức nhưng không xóa lịch sử.

| Tiêu chí nghiệm thu mẫu | Given: điều kiện đã có | When: sự kiện | Then: kết quả phải chứng minh |
|---|---|---|---|
| AC-G1: không đếm thiếu người ở đích | M có 4 xác nhận và 34 suất dành riêng hợp lệ | Thực hiện đủ 34 mục chuyển | M có 38 xác nhận, 0 suất dành riêng chưa dùng; không có thời điểm cam kết vượt 40 |
| AC-G2: bảo toàn lần học | Một đăng ký nguồn là học lại, đã có liên kết kết quả trước | Mục chuyển của đăng ký đó thành công | Mã lần đăng ký và loại học lại giữ nguyên, không tăng lần thi hoặc tín chỉ |
| AC-G3: kết thúc có bằng chứng | X, Y đã hết đăng ký hiệu lực nhưng quyền lớp mới chưa được xác nhận | Cán bộ đề nghị đóng phương án | Chưa đánh dấu đã đối soát; giao người xử lý phần đồng bộ còn thiếu trước khi kết thúc |
| AC-G4: biến thể vượt sức chứa | Ba đăng ký mới đã xác nhận ở M trước khi dành được 34 suất | Thẩm định lại v1 | Tải dự kiến 4 + 3 + 34 = 41 nên chặn thực hiện v1; duyệt lại phương án, không tự hủy suất đã xác nhận |

Ba lựa chọn thiết kế cần giải thích được:

1. **Tách xác nhận và suất dành riêng:** M có 4 + 34 = 38 chỗ đã cam kết trước chuyển; sau chuyển là 38 + 0 = 38. Cách đếm này bảo vệ đợt ghép trước đăng ký mới mà không tính một suất hai lần.
2. **Chuyển quan hệ lớp thay vì tạo nghĩa vụ học mới:** Giữ lần đăng ký giúp học lại, điểm, thi và công nợ truy đúng nguồn; bốn người sẵn có không bị chuyển hoặc thu lặp.
3. **Tách đã áp dụng khỏi đã đối soát:** Sĩ số đúng chưa chứng minh sinh viên học được ở lớp mới. Bằng chứng tiếp nhận dữ liệu, truy cập và xử lý công việc tồn đọng quyết định khi nào được kết thúc.

Nhánh AC-G4 khác với tình huống ba yêu cầu mới **chưa được xác nhận** sau khi đã dành đủ suất: lúc đó chỉ còn hai chỗ có thể cấp, yêu cầu thứ ba phải chờ theo chính sách. Phải ghi rõ thứ tự hiệu lực để không thu hồi trái quyền của một nhóm nhằm “sửa” số tổng.

## 10. Chuyển một đăng ký và tình huống tranh suất cuối

### 10.1. Điều kiện trước và sau một lần chuyển

Trước khi chuyển DK025 từ A sang B:

- DK025 đang thuộc A và còn hiệu lực, chưa được chuyển bởi một phương án khác.
- B đang cho phép tiếp nhận theo quyết định và còn suất hợp lệ.
- DK025 đáp ứng điều kiện đích hoặc có ngoại lệ được phê duyệt.
- Lịch, nghĩa vụ học tập và tài chính được xác nhận.
- Mọi điều kiện đồng ý của người học đã được đáp ứng.

Sau khi chuyển thành công:

- DK025 chỉ có một bố trí lớp chính thức có hiệu lực theo mô hình đã duyệt.
- DK025 thuộc B từ mốc hiệu lực đã ghi.
- Quan hệ với A được kết thúc và lưu lịch sử.
- Chỗ ở B được sử dụng; chỗ ở A chỉ được giải phóng một lần.
- Không phát sinh thêm lần học, lần thi, khoản thu hoặc tín chỉ chỉ vì thao tác hành chính.

Nếu không chuyển được, DK025 vẫn giữ quyền học đã có ở A, trừ khi có một quyết định học vụ riêng thay đổi quyền đó.

### 10.2. Hai người cùng tranh một chỗ

B chỉ còn một chỗ có thể cấp. DK025 và DK026 cùng được yêu cầu chuyển vào B.

Kết quả hợp lệ chỉ có thể là:

- Một người được xác nhận ở B theo thứ tự hoặc quyền ưu tiên đã quy định.
- Người còn lại giữ suất nguồn, vào hàng chờ hoặc được bố trí phương án khác.
- Không có hai xác nhận chiếm cùng một suất.
- Không ai mất suất nguồn chỉ vì yêu cầu chuyển không được đáp ứng.

Không dùng trình tự “xóa A, sau đó thử thêm B”. Nếu thêm B thất bại và A đã được người khác lấy chỗ, sinh viên sẽ mất quyền học dù không chủ động rút.

Các yêu cầu đổi chéo A sang B và B sang A cần được nhận diện riêng. Có thể cho phép hoán đổi đồng thời theo một phương án được duyệt, hoặc xử lý bằng suất bảo đảm phù hợp. Không suy luận rằng cả hai đích đều hết chỗ nên hai người bắt buộc phải tự rút trước.

### 10.3. Gửi lại yêu cầu sau khi mất kết nối

Nếu cán bộ không thấy kết quả và gửi lại cùng một mục chuyển, hệ thống phải nhận diện đó là cùng yêu cầu nghiệp vụ. Không được tạo thêm quan hệ lớp, giải phóng thêm một chỗ nguồn hoặc ghi học phí lặp.

Cần phân biệt:

- Chưa thực hiện.
- Đã thực hiện thành công.
- Bị chặn với lý do nghiệp vụ.
- Chưa xác định kết quả, cần đối soát.

Mất thông báo hoặc lỗi cập nhật công cụ học trực tuyến không chứng minh chuyển đăng ký đã thất bại. Phải tra kết quả nguồn có thẩm quyền trước khi thử chuyển lại hoặc hoàn tác.

## 11. Danh sách chờ sau tách và ghép

### 11.1. Khi tách lớp

Không sao chép một mục chờ của A thành hai lời hứa có suất ở B và C. Cần xác định sinh viên:

- Muốn chờ B, C hay chấp nhận một trong hai.
- Có đủ điều kiện và lịch phù hợp với từng đích nào.
- Có đang giữ một suất học phần ở lớp khác không.
- Có phải xác nhận lại khi lịch hoặc cơ sở học thay đổi không.

Nếu cho phép một người chờ nhiều lựa chọn, phải có quy tắc bảo đảm khi nhận một suất thì những yêu cầu chờ không còn cần thiết được xử lý đúng, không tự chiếm thêm suất.

### 11.2. Khi ghép hàng chờ

Không nối đơn giản toàn bộ hàng chờ X trước Y. Theo chính sách MH giả định, cần:

1. Xác nhận các mục chờ có cùng quyền cạnh tranh suất trong lớp đích.
2. Loại mục đã rút, hết hiệu lực hoặc không còn mong muốn học, nhưng giữ lịch sử.
3. Khử trùng theo đúng phạm vi sinh viên, học phần, kỳ và nhu cầu đăng ký.
4. Áp dụng nhóm ưu tiên đã được quy định.
5. Trong cùng nhóm, dùng thời điểm chờ hợp lệ; trường hợp trùng thời điểm dùng mã mục chờ để xác định thứ tự.
6. Lưu thứ tự trước và sau, lý do thay đổi và chính sách dùng để sắp xếp.

Nếu cùng một sinh viên đã chờ cả X lẫn Y, chính sách phải xác định có được giữ mốc chờ sớm nhất hay không. Không tự chọn mốc có lợi nhất mà thiếu căn cứ.

Khi giữ chỗ từ hàng chờ, cần mốc hết hạn và cách trả chỗ. Thông báo mời nhận suất chưa phải xác nhận nhập lớp nếu trường yêu cầu sinh viên chấp nhận. Phải kiểm tra lại điều kiện nhận suất theo chính sách tại thời điểm xác nhận.

Số người trong hàng chờ không cộng vào số đăng ký xác nhận. Chỗ đang được giữ hợp lệ cho một lời mời thì có tính vào chỗ đã cam kết.

## 12. Giữ nguyên ý nghĩa học vụ, điểm và học phí

### 12.1. Học lại, cải thiện và công nhận tín chỉ

Sinh viên học lại CSDL201 phải tiếp tục được nhận diện là học lại sau khi chuyển từ A sang B. Điểm trước, quy tắc thay thế kết quả và số lần học cần liên kết đúng. Tách lớp không phải căn cứ xóa một kết quả không đạt.

Nếu sinh viên đã được công nhận tín chỉ CSDL201 sau khi đăng ký, cần xác định có còn phải học không và quyết định nào xử lý đăng ký, học phí. Không dùng thao tác ghép lớp để tự hủy đăng ký hoặc tự hoàn tiền.

Nếu chỉ tín chỉ của học phần tiên quyết được công nhận, đó là bằng chứng xét điều kiện, không phải bằng chứng đã hoàn thành CSDL201.

### 12.2. Thi, điểm và phúc khảo

Trước kỳ thi, kiểm tra tác động lên danh sách đủ điều kiện dự thi và lịch thi đã công bố. Chuyển sang lớp có lịch thi khác có thể tạo xung đột dù lịch học hàng tuần phù hợp.

Khi đã có điểm thành phần hoặc chuyên cần, cần xác định:

- Đề cương và trọng số đánh giá đích có tương thích không.
- Ai tiếp nhận và xác nhận dữ liệu đánh giá đã tích lũy.
- Điểm nào được giữ nguyên, điểm nào cần quyết định chuyển đổi có thẩm quyền.
- Việc cập nhật danh sách có làm giảng viên cũ mất quyền xử lý phần việc còn trách nhiệm không.

Khi đã có lần thi, bài thi hoặc yêu cầu phúc khảo, giữ nguyên định danh và liên kết đến sự kiện đánh giá gốc. Không sửa lần thi thành một lần thi mới chỉ để nó xuất hiện ở lớp đích. Việc ai chịu trách nhiệm giải quyết phúc khảo có thể thay đổi theo quyết định, nhưng bằng chứng gốc không bị xóa hoặc thay thế.

Nếu khác phiên bản đề cương và không có căn cứ ánh xạ đánh giá, phải chặn chuyển thông thường để đơn vị chuyên môn giải quyết. Không tự tính lại điểm theo trọng số mới.

### 12.3. Học phí và công nợ

Theo MH-QLDT-2027.1, chuyển hành chính cùng nghĩa vụ học tập không tự tạo một khoản thu mới. Cần đối soát:

- Khoản phải thu gốc và số đã thanh toán.
- Học bổng, miễn giảm, hỗ trợ và điều kiện áp dụng.
- Phí thực hành hoặc chênh lệch chương trình, nếu có căn cứ hợp lệ.
- Khoản phạt rút học phần: không được tự áp dụng cho việc trường tổ chức lại lớp.
- Việc điều chỉnh hoặc hoàn tiền theo quyết định riêng.

Nếu hệ thống tài chính đã nhận một yêu cầu điều chỉnh, gửi lại không được tạo khoản thu hoặc khoản hoàn trùng. Hồ sơ chuyển lớp cần tham chiếu giao dịch điều chỉnh, không sao chép và thay thế lịch sử thanh toán.

## 13. Dữ liệu, quyền hạn và khả năng truy vết

### 13.1. Hồ sơ cần lưu

| Nhóm dữ liệu | Nội dung tối thiểu |
|---|---|
| Phương án | Mã, phiên bản, lý do, phạm vi, lớp nguồn và đích, mốc hiệu lực |
| Phê duyệt | Người và đơn vị có thẩm quyền, thời điểm, điều kiện, căn cứ chính sách |
| Mục chuyển | Mã lần đăng ký, lớp trước và sau, trạng thái, lý do chặn, thời điểm thực hiện |
| Kiểm chứng | Chương trình áp dụng, kết quả xét điều kiện, xung đột lịch, sức chứa và nguồn bằng chứng |
| Hàng chờ | Mục gốc, mục đích, thứ tự, mốc thời gian được dùng và lý do khử trùng |
| Học vụ liên quan | Liên kết học lại, công nhận tín chỉ, điểm, lần thi và phúc khảo |
| Tài chính | Nghĩa vụ trước và sau, quyết định điều chỉnh và mã giao dịch liên quan |
| Thông báo | Đối tượng nhận, nội dung theo phiên bản, thời điểm gửi và trạng thái gửi |
| Sửa sai | Quyết định đảo ngược hoặc điều chỉnh, người thực hiện, liên kết thay đổi gốc |

Chỉ lưu dữ liệu cần thiết cho quyết định và đối soát; không đưa toàn bộ hồ sơ cá nhân vào tệp danh sách chuyển.

### 13.2. Phân quyền theo nhiệm vụ

Đơn vị chuyên môn xác nhận khả năng tổ chức dạy và đánh giá. Phòng đào tạo phê duyệt và quản lý hiệu lực đăng ký. Phòng tài chính xử lý khoản thu hoặc hoàn. Cán bộ thao tác không tự cấp ngoại lệ vượt thẩm quyền.

Giảng viên cần thấy danh sách lớp và dữ liệu đánh giá cần tiếp nhận, không mặc nhiên cần xem toàn bộ công nợ hoặc lý do miễn giảm của sinh viên. Thông báo cho một sinh viên chỉ nêu thay đổi của chính họ; không gửi bảng điểm, học phí hoặc lý do học lại của cả lớp.

Thông báo trước thay đổi và xác nhận sau thay đổi là hai việc khác nhau. Cần nêu mã lớp mới, lịch, cơ sở học, mốc hiệu lực, việc cần phản hồi và đầu mối xử lý. Nếu chính sách yêu cầu đồng ý, phải có bằng chứng đồng ý trước mốc chuyển; một thông báo đã gửi không thay cho sự đồng ý đó.

## 14. Đối soát và xử lý sai sót

### 14.1. Những bất biến cần kiểm tra

Trong phạm vi một phương án không có đăng ký mới hoặc rút riêng:

1. Tổng số đăng ký còn hiệu lực trước và sau được bảo toàn.
2. Mỗi mục chuyển thành công chỉ làm thay đổi bố trí lớp đúng một lần.
3. Mỗi sinh viên có đúng bố trí học phần được chính sách cho phép, không bị đăng ký trùng ngoài dự kiến.
4. Không lớp hoặc tài nguyên chung nào vượt giới hạn đã được phê duyệt.
5. Chỗ dành riêng và chỗ xác nhận không bị tính trùng.
6. Không phát sinh thêm lần học, lần thi, tín chỉ hoặc khoản thu trái quyết định.
7. Không còn đăng ký cần học nằm ở lớp đã đóng mà chưa có phương án thay thế.
8. Hàng chờ được xử lý theo chính sách, không biến thành xác nhận ngoài quy trình.
9. Điểm, chuyên cần, bài thi và phúc khảo vẫn truy về đúng người, đúng lần học, đúng lần thi.
10. Tất cả hồ sơ thất bại hoặc chưa xác định đều có người chịu trách nhiệm tiếp tục xử lý.

Nếu trong thời gian thực hiện có đăng ký mới hoặc rút riêng, đối soát phải tách các sự kiện đó. Công thức khi cùng phạm vi đếm là:

**Số cuối = số đầu + đăng ký mới có hiệu lực − đăng ký rút hoặc hủy hợp lệ.**

Chuyển lớp trong nội bộ phạm vi chỉ thay đổi phân bố, không làm tăng hoặc giảm tổng. Trước khi cộng số liệu, phải xác định đang đếm người, lần đăng ký hay quan hệ thành viên lớp.

### 14.2. Khi một phần hệ thống cập nhật chậm

Nếu hồ sơ chính thức đã chuyển thành công nhưng công cụ học trực tuyến chưa cập nhật, giữ kết quả chuyển và xử lý đồng bộ phần còn thiếu. Không tự hủy rồi đăng ký lại, vì có thể gây mất suất hoặc nhân đôi dữ liệu.

Phương án chỉ được đánh dấu đã đối soát khi các phần bắt buộc theo chính sách đã hoàn tất, hoặc có một ngoại lệ được duyệt với trách nhiệm và thời hạn rõ ràng. “Đã gửi yêu cầu đồng bộ” chưa chứng minh sinh viên đã truy cập được lớp học mới.

### 14.3. Sửa sai không phải xóa lịch sử

Quay lại lớp cũ là một thay đổi mới cần kiểm tra lịch, sức chứa và điều kiện hiện tại. Chỗ nguồn có thể đã được người khác nhận; bài học, chuyên cần hoặc thi có thể đã phát sinh ở lớp đích.

Nếu đợt chuyển trước đã có hiệu lực, phải ghi sự kiện đảo ngược hoặc quyết định sửa sai liên kết với nó. Không khôi phục bằng cách xóa các mục chuyển, xóa điểm hoặc đưa toàn bộ cơ sở dữ liệu về thời điểm cũ, làm mất các giao dịch hợp lệ khác.

## 15. Tiêu chí chấp nhận và tình huống cần kiểm tra

| Tình huống | Kết quả nghiệp vụ mong đợi |
|---|---|
| Tách A có 60 người sang B 35 và C 25, mọi điều kiện đạt | 60 đăng ký được bảo toàn; A chỉ đóng khi hết công việc cần duy trì |
| Hai người trong phương án tách phát sinh trùng lịch | Không chuyển họ trái điều kiện; giữ quyền học nguồn hoặc áp dụng phương án thay thế được duyệt |
| Ghép X 18, Y 16 vào M đã có 4, giới hạn 40 | Sau ghép có 38; không bỏ sót bốn người cũ ở M |
| Hai yêu cầu cùng nhận một chỗ cuối | Chỉ một xác nhận; người còn lại không mất suất nguồn |
| Cán bộ gửi lại mục chuyển đã thành công | Trả kết quả cũ hoặc xác nhận đã thực hiện; không chuyển và thu phí lặp |
| Sinh viên rút hợp lệ sau khi chốt danh sách | Phát hiện thay đổi trước chuyển; không khôi phục đăng ký đã rút |
| K25 đạt CTDL101, K26 chỉ đạt CTDL101 | Xét theo chương trình tương ứng; K26 thiếu LAB101 được đưa vào xử lý đúng chính sách |
| K26 có quyết định công nhận LAB101 hợp lệ | Dùng đúng quyết định làm bằng chứng; không yêu cầu học lại tiên quyết một cách máy móc |
| Cùng một sinh viên có tên trong hai hàng chờ nguồn | Khử trùng có truy vết; thứ tự đích theo chính sách đã duyệt |
| Có điểm thành phần nhưng đề cương đích khác | Chặn chuyển thông thường nếu chưa có căn cứ tiếp nhận đánh giá |
| Có phúc khảo đang mở | Hồ sơ vẫn truy về bài thi và điểm gốc; trách nhiệm xử lý được xác định |
| Chuyển lớp đã thành công, gửi thông báo thất bại | Không tự chuyển lại; xử lý riêng việc gửi lại đúng nội dung |
| Lớp đích còn tổng chỗ nhưng hết hạn ngạch của nhóm | Không cấp suất sai hạn ngạch; xin điều chỉnh hoặc phương án phù hợp |
| Cần hoàn tác sau khi suất nguồn đã có người khác | Không đẩy người mới ra tự động; thẩm định phương án sửa sai |

Ngoài ca đúng, cần kiểm tra ở các ranh giới: đúng sức chứa, một chỗ vượt sức chứa, đúng mốc hết hạn giữ chỗ, thay đổi lịch sau phê duyệt và thay đổi chính sách tại mốc hiệu lực. Cách xử lý từng ranh giới phải được cơ sở đào tạo quy định rõ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chỉ tính 18 + 16 = 34 khi ghép X, Y vào M | Bỏ quên 4 đăng ký cũ ở đích, báo dư chỗ và có thể cấp vượt sức chứa | Lập cùng một mốc đếm: 18 + 16 + 4 = 38, rồi cộng giữ chỗ và suất dành riêng không giao nhau |
| Xóa quan hệ nguồn rồi mới thử thêm người vào đích | Coi chuyển lớp như rút rồi đăng ký mới; người học có thể mất cả hai suất khi đích hết chỗ | Chỉ kết thúc bố trí nguồn khi đã bảo đảm bố trí đích hợp lệ; nếu chuyển thất bại thì quyền nguồn còn nguyên |
| Coi lời mời giữ chỗ là chỗ trống vì người nhận chưa xác nhận | Nhầm xác nhận đăng ký với cam kết suất; chỗ cuối bị hứa cho hai người | Đếm giữ chỗ còn hiệu lực vào tải; chỉ trả suất khi hết hạn hoặc được giải phóng hợp lệ theo chính sách |
| Dùng tiên quyết của K25 cho mọi người cùng lớp CSDL201 | Suy điều kiện từ lớp đích thay vì chương trình được gán; K26 thiếu LAB101 vẫn lọt qua | Xét CNTT-K25-v1.2 hoặc CNTT-K26-v2.0 theo hồ sơ từng người; nhận quyết định công nhận LAB101 hợp lệ làm bằng chứng khi có |
| Đổi lớp làm phát sinh lần học, lần thi và khoản thu mới | Dùng mã hồ sơ kỹ thuật thay cho ý nghĩa học vụ; sai số lần học lại, công nợ và liên kết phúc khảo | Giữ lần đăng ký hoặc liên kết thay thế hành chính; bảo toàn lần thi gốc và đối soát khoản thu trước/sau |
| Nối hàng chờ X trước Y, giữ hai mục của cùng sinh viên | Không xét phạm vi nhu cầu và chính sách ưu tiên; người đến sớm mất lượt hoặc một người giữ hai suất | Khử trùng có truy vết, rồi sắp theo nhóm ưu tiên, mốc chờ hợp lệ và mã phá hòa đã được phê duyệt |
| Đóng phương án khi mới gửi yêu cầu cập nhật công cụ học trực tuyến | Nhầm đã gửi với đã hoàn tất; sinh viên có tên ở lớp mới nhưng chưa học được | Đối soát xác nhận từ nguồn có thẩm quyền và quyền truy cập thực tế; giao người xử lý hồ sơ chưa rõ kết quả, không chuyển lại toàn bộ |

## Bài thực hành

Mỗi bài là một tình huống độc lập tại MH, HK1-2027, áp dụng MH-QLDT-2027.1 và các bổ sung riêng được nêu trong đề. Không cộng số lượng hoặc kết quả giữa các bài.

### Bài 1. Tách lớp và bảo toàn đăng ký

Lớp T có 22 đăng ký xác nhận CSDL201. Phương án đã được duyệt thay T bằng U sức chứa 12 và V sức chứa 10; phân bổ 12 người sang U, 10 sang V. Không có giữ chỗ, hạn ngạch hay đăng ký mới. Mọi người đã đủ điều kiện chương trình, lịch phù hợp, cùng đề cương và không đổi nghĩa vụ học phí. Có một người học lại trong nhóm sang U.

**Đầu ra:** Lập bảng sĩ số T, U, V trước/sau và tổng số lần đăng ký; nêu dữ liệu phải giữ cho người học lại và điều kiện để đóng T sau khi chuyển. Phân biệt số quan hệ lớp mới với số lần đăng ký mới phát sinh.

### Bài 2. Hai yêu cầu cùng nhận suất cuối

Lớp N có sức chứa 30, đang có 28 xác nhận và một giữ chỗ hợp lệ cho người khác. DK-A ở nguồn S1 và DK-B ở nguồn S2 đều muốn chuyển vào N, cùng đủ điều kiện và lịch phù hợp. Trong bài này, phương án quy định hai yêu cầu cùng nhóm ưu tiên được xét theo thời điểm nhận hợp lệ: DK-A lúc 08:00, DK-B lúc 08:01; không thu hồi giữ chỗ của người thứ ba. Sau khi gửi DK-A, cán bộ mất kết nối và gửi lại cùng mã mục chuyển.

**Đầu ra:** Tính số suất có thể cấp; xác định kết quả của hai yêu cầu, trạng thái nguồn của người không được chuyển và cách trả kết quả khi gửi lại DK-A. Nêu bằng chứng cần tra trước khi thử thực hiện lại nếu kết quả đầu tiên chưa rõ.

### Bài 3. Ghép hàng chờ và xét công nhận tiên quyết

M có sức chứa 20, đang có 19 đăng ký xác nhận và một suất trống, không có giữ chỗ. Bốn mục chờ dưới đây cùng nhu cầu CSDL201, cùng nhóm ưu tiên, lịch đều phù hợp. Chính sách bổ sung của phương án cho phép giữ mốc chờ hợp lệ sớm nhất khi khử trùng; mục thiếu bằng chứng học vụ được tạm giữ để học vụ xử lý, chưa nhận lời mời. Lời mời có giữ suất nhưng chỉ thành xác nhận sau khi người học chấp nhận và được kiểm tra lại.

| Mục chờ | Sinh viên | Khóa, bằng chứng tiên quyết | Mốc chờ hợp lệ |
|---|---|---|---|
| WX11 | SV11 | K26, đạt CTDL101, có quyết định công nhận LAB101 còn hiệu lực | 08:10 |
| WY21 | SV11 | Cùng hồ sơ và nhu cầu với WX11 | 08:12 |
| WY22 | SV12 | K25, đạt CTDL101 | 08:11 |
| WX13 | SV13 | K26, đạt CTDL101, chưa có bằng chứng LAB101 | 08:09 |

**Đầu ra:** Lập danh sách sau khử trùng có mốc chờ dùng để xét, xác định thứ tự đủ điều kiện và mục tạm giữ. Chọn người nhận lời mời đầu tiên; ghi rõ số chỗ đã cam kết và số đăng ký xác nhận tăng ngay sau lời mời nhưng trước khi người nhận phản hồi. Không tự đặt ngày hết hạn giữ chỗ khi đề chưa cho.

### Bài 4. Thẩm định phương án ghép có nhiều ràng buộc

Dùng chính sách MH-QLDT-2027.1 đã nêu. Xét một tình huống độc lập với các ví dụ trước:

- Lớp P có 12 đăng ký xác nhận của CSDL201, dự kiến ngừng tổ chức.
- Lớp Q cùng kỳ, cùng phiên bản đề cương có 27 đăng ký xác nhận, sức chứa 40.
- Q đang có hai chỗ giữ hợp lệ cho hai người khác từ hàng chờ. Chính sách không cho thu hồi hai chỗ này chỉ để thực hiện phương án ghép.
- Phương án dự kiến chuyển toàn bộ 12 đăng ký của P sang Q.
- Trong 12 người ở P có một người trùng lịch học với Q, một người K26 chưa có bằng chứng đạt hoặc được công nhận LAB101, một người học lại CSDL201 và một người đang phúc khảo một lần thi đã phát sinh trong cùng lần học. Bốn người này là bốn cá nhân khác nhau.
- Phương án hiện chưa cho phép vượt sức chứa, chưa có ngoại lệ học vụ và chưa có lớp thay thế.

Trả lời:

1. Q có đủ chỗ để cam kết cho toàn bộ 12 người hay không?
2. Vì sao chưa thể kết luận cả đợt được chuyển dù bỏ qua câu hỏi sức chứa?
3. Bằng chứng nào cần giữ cho người học lại và người đang phúc khảo?
4. Có thể đóng P ngay khi duyệt phương án không?
5. Nếu hai chỗ giữ hết hạn về sau, những kiểm tra nào vẫn phải thực hiện?

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.** Bảng đối soát:

| Phạm vi | Trước chuyển | Sau chuyển |
|---|---:|---:|
| T | 22 | 0 |
| U | 0 | 12 |
| V | 0 | 10 |
| Tổng lần đăng ký còn hiệu lực | 22 | 22 |

Có 22 quan hệ lớp đích được mở và 22 quan hệ nguồn kết thúc, nhưng không phát sinh lần đăng ký mới theo chính sách MH. Người học lại vẫn giữ mã lần đăng ký, loại học lại, kết quả trước và quy tắc tính kết quả; nếu coi thành lần đầu thì sai lịch sử và quyền học. Chỉ đóng T khi không còn đăng ký, giữ chỗ hoặc công việc cần duy trì, đã bảo đảm bố trí đích và các đối soát bắt buộc; con số 0 riêng lẻ chưa đủ.

**Bài 2.** N đã cam kết 28 + 1 = 29 chỗ, còn một suất. Theo quy tắc riêng đã cho, DK-A được xét trước và có thể nhận suất nếu dữ liệu tại mốc cam kết vẫn đạt; sau đó N có 29 xác nhận + 1 giữ chỗ = 30. DK-B không được chuyển, vẫn giữ suất S2; việc vào hàng chờ cần đúng nguyện vọng và chính sách chứ không tự rút S2. Nếu DK-A đã thành công, lần gửi lại trả cùng kết quả, không chiếm thêm suất hoặc giải phóng S1 thêm lần nữa. Nếu chưa rõ, tra sổ kết quả theo mã mục chuyển, lần đăng ký và quan hệ lớp có hiệu lực tại nguồn chính thức; mất kết nối không đủ căn cứ kết luận thất bại.

**Bài 3.** Kết quả xử lý:

| Nhu cầu sau xử lý | Mốc dùng để xét | Quyết định |
|---|---|---|
| SV11, liên kết WX11 và WY21 | 08:10 | Giữ một nhu cầu chờ; đủ tiên quyết K26 nhờ quyết định công nhận LAB101 hợp lệ |
| SV12, WY22 | 08:11 | Đủ tiên quyết K25; xếp sau SV11 |
| SV13, WX13 | 08:09 được lưu nguyên | Tạm giữ để học vụ giải quyết; chưa tham gia cấp suất vì thiếu bằng chứng LAB101 |

Mời SV11 trước SV12 trong nhóm đủ điều kiện. Sau lời mời còn hiệu lực, số chỗ cam kết là 19 xác nhận + 1 giữ chỗ = **20**, tăng một so với trước lời mời; số đăng ký xác nhận vẫn là **19**, tăng **0**. Hai đại lượng khác nhau vì SV11 chưa chấp nhận. Không xóa mục WY21 khỏi lịch sử, không đẩy SV13 xuống cuối bằng cách đổi mốc, và không tự đoán thời hạn giữ chỗ. Khi điều kiện SV13 được bổ sung, thứ tự phải được xét lại theo chính sách tương ứng chứ không suy ra từ riêng kết quả hiện tại.

**Bài 4.** Đáp án theo đúng năm câu trong đề:

1. Q đã cam kết 27 + 2 = 29 chỗ, còn 40 − 29 = 11 chỗ. Chuyển thêm 12 sẽ thành 41 chỗ đã cam kết, vượt một chỗ. Hai người được giữ chỗ chưa phải đăng ký xác nhận nhưng suất của họ đã được cam kết.
2. Người bị trùng lịch cần bố trí khác; người K26 thiếu bằng chứng LAB101 phải được xử lý học vụ theo đúng chương trình. Không tự coi hai người này là bị loại khỏi P. Các hồ sơ còn lại cũng cần kiểm tra đầy đủ, không mặc định được chuyển chỉ vì không nằm trong hai nhóm vấn đề trên.
3. Giữ loại lần học lại, liên kết kết quả trước và quy tắc tính kết quả. Với phúc khảo, giữ mã lần thi, bài thi, điểm gốc, yêu cầu phúc khảo và đơn vị chịu trách nhiệm. Việc ghép lớp không tự đóng yêu cầu phúc khảo hoặc tăng số lần thi.
4. Chưa thể đóng P: phương án chưa đủ chỗ và chưa bảo đảm bố trí cho mọi đăng ký. Duyệt ý tưởng ghép không thay thế điều kiện để chuyển có hiệu lực.
5. Nếu cả hai chỗ giữ thực sự hết hiệu lực và không bị nghĩa vụ khác chiếm, Q còn 13 chỗ có thể phân bổ. Tuy nhiên, phải kiểm tra lại sức chứa tại thời điểm cam kết, thứ tự ưu tiên cấp suất theo chính sách hàng chờ, lịch, điều kiện học vụ và hiệu lực quyết định. Việc hết giữ chỗ không tự giải quyết trùng lịch hay thiếu điều kiện tiên quyết.

</details>

## Câu hỏi tự kiểm tra

1. Khi nào hai lớp học chung một phòng nhưng không nên ghép danh sách đăng ký chính thức?
2. Vì sao phiên bản chương trình của K25 không đồng nhất với phiên bản chính sách MH-QLDT-2027.1?
3. Công nhận LAB101 có đồng nghĩa sinh viên K26 đã hoàn thành CSDL201 không? Vì sao?
4. Nếu lịch tuần mẫu không trùng, vì sao vẫn cần kiểm tra ngày học thực tế và lịch thi?
5. Thế nào là khác nhau giữa trạng thái phương án, trạng thái mục chuyển và trạng thái lần đăng ký?
6. Vì sao quay lại lớp cũ sau một chuyển đổi có hiệu lực vẫn phải là một quyết định sửa sai có kiểm chứng?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Khi hai lớp khác học phần, số tín chỉ, đề cương, cách đánh giá hoặc trách nhiệm quản lý chưa được phép hợp nhất. Có thể quản lý nhóm giảng dạy chung và tài nguyên dùng chung trong khi giữ danh sách riêng, vì học cùng phòng không tự tạo tương đương học thuật.
2. Chương trình xác định nghĩa vụ học tập và tiên quyết của sinh viên; chính sách học vụ xác định quy trình, thẩm quyền và cách áp dụng thay đổi. Chúng có phạm vi và hiệu lực độc lập nên học chung không làm K25 tự dùng chương trình K26.
3. Không. LAB101 là một bằng chứng đáp ứng tiên quyết theo CNTT-K26-v2.0; muốn công nhận CSDL201 phải có quyết định riêng đáp ứng đúng nghĩa vụ CSDL201. Nhầm hai loại công nhận sẽ làm sai số tín chỉ và kết quả học tập.
4. Lịch tuần mẫu có thể thiếu tuần xen kẽ, buổi bù, thực hành bắt buộc, địa điểm hoặc lịch thi đã công bố. Phải xét toàn khoảng hiệu lực để phát hiện xung đột mà một tuần đại diện không biểu diễn.
5. Phương án phản ánh tiến độ toàn đợt; mục chuyển ghi kết quả riêng từng đăng ký; lần đăng ký phản ánh quyền và nghĩa vụ học tập có hiệu lực. Vì vậy phương án đã duyệt có thể chưa có mục nào chuyển, còn lần đăng ký vẫn ở nguồn.
6. Suất nguồn có thể đã được cấp cho người khác và dữ liệu học, thi, điểm có thể phát sinh sau chuyển. Quyết định sửa sai phải kiểm tra tình trạng hiện tại và liên kết thay đổi gốc, thay vì xóa lịch sử hoặc làm mất quyền của người khác.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ cơ sở đào tạo, phiên bản phương án, chính sách và mốc hiệu lực; mọi thay đổi vượt phạm vi đã được thẩm định lại.
- [ ] Xác định riêng học phần, lớp nguồn/đích, kỳ học, lần đăng ký, quan hệ lớp và lần thi; không dùng họ tên làm khóa khử trùng.
- [ ] Có kết quả tiên quyết theo chương trình của từng sinh viên và bằng chứng công nhận tín chỉ hoặc ngoại lệ đúng thẩm quyền.
- [ ] Kiểm tra đủ lịch học theo ngày, nhóm bắt buộc, địa điểm và lịch thi đã công bố tại mốc áp dụng.
- [ ] Tính người có sẵn ở đích, giữ chỗ, suất dành riêng bằng các tập không giao nhau; tải lớp, hạn ngạch và tài nguyên chung đều không vượt giới hạn.
- [ ] Có ca kiểm tra tranh suất cuối, gửi lại cùng yêu cầu và đăng ký rút sau chốt; không mất suất nguồn hoặc thực hiện chuyển hai lần.
- [ ] Hàng chờ được khử trùng và sắp lại có căn cứ; mục chờ và lời mời chưa bị biến thành xác nhận học phần trái quy trình.
- [ ] Giữ được loại học lại, kết quả trước, điểm, lần thi, bài thi và yêu cầu phúc khảo; đã xác định đơn vị tiếp nhận trách nhiệm.
- [ ] Đối soát khoản phải thu, thanh toán và điều chỉnh; không tạo học phí hoặc phạt rút mới chỉ vì trường tổ chức lại lớp.
- [ ] Đối chiếu tổng đăng ký trước/sau, tách đăng ký mới và rút riêng; mỗi mục bị chặn hoặc chưa rõ kết quả có người xử lý.
- [ ] Có bằng chứng tiếp nhận danh sách, quyền học và thông báo bắt buộc; chỉ đóng lớp nguồn khi mọi đăng ký còn hiệu lực đã có bố trí hợp lệ và công việc cần duy trì được xử lý.
- [ ] Danh sách gửi cho giảng viên và sinh viên chỉ chứa dữ liệu cần thiết; hồ sơ sửa sai liên kết thay đổi gốc, không xóa lịch sử.

## Kết luận

Tách và ghép lớp học phần là thay đổi cấu trúc tổ chức giảng dạy có ảnh hưởng đến từng quyền đăng ký. Phương án tốt phải chứng minh được ba điều: mỗi sinh viên có một bố trí hợp lệ, mọi suất đã cam kết đều được tính đúng, và lịch sử học tập cùng nghĩa vụ tài chính không bị biến dạng.

Khi phân tích, luôn gắn học phần, lớp học phần, kỳ học, lần đăng ký và lần thi với đúng chương trình của sinh viên và phiên bản chính sách của cơ sở đào tạo. Chỉ đóng phương án sau khi đã đối soát kết quả thực tế, không chỉ sau khi hoàn tất thao tác chuyển danh sách.

## Tài liệu tham khảo

1. [Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT: Quy chế đào tạo trình độ đại học](https://vanban.chinhphu.vn/?docid=203159&pageid=27160).
   Tra khung tổ chức và quản lý đào tạo; trang chính thức có văn bản đính kèm và đính chính. Khi áp dụng tách, ghép lớp thực tế, cần đối chiếu văn bản áp dụng cho khóa và quy chế có phiên bản của chính cơ sở đào tạo, không suy các ngưỡng MH từ Thông tư.
2. [1EdTech, EDU-API: Higher Education Student System Interoperability](https://www.imsglobal.org/edu-api).
   Tra phạm vi trao đổi danh mục học phần, đăng ký và kết quả giữa hệ thống quản lý sinh viên và công cụ học tập; dùng để lập phạm vi đối soát sau chuyển lớp, không thay thế quy tắc học vụ của trường.
3. [European Commission, ECTS Users’ Guide 2015](https://education.ec.europa.eu/document/ects-users-guide-2015).
   Tra các mục về công nhận tín chỉ và hồ sơ kết quả khi đối chiếu nghĩa vụ học tập sau thay đổi bố trí; đây là nguồn so sánh quốc tế, không tự quy đổi tín chỉ Việt Nam sang ECTS hoặc áp quy tắc châu Âu cho MH.
