# Phân biệt điểm nháp, điểm được duyệt và điểm công bố

> **Trọng tâm bài học:** Phân biệt nội dung đang đề xuất, phiên bản được chấp thuận và phiên bản đã phát hành cho người học. **Nguyên tắc cốt lõi:** Mọi quyết định sử dụng điểm phải truy được đúng lần đăng ký, lần thi, phiên bản điểm và chính sách của cơ sở, không suy hiệu lực từ con số hoặc nhãn “đã duyệt” đơn lẻ.

## Mục tiêu học tập

- Phân biệt điểm nháp, điểm được duyệt và điểm công bố bằng căn cứ nghiệp vụ, không chỉ bằng quyền xem.
- Xác định đúng học phần, lớp học phần, kỳ học, lần đăng ký và lần thi của một kết quả cần điều chỉnh.
- Thiết kế quy tắc duyệt và công bố gắn với phiên bản điểm, thẩm quyền, phạm vi người nhận và chính sách áp dụng cho khóa.
- Kiểm chứng kết quả có hiệu lực khi đồng thời tồn tại bản công bố cũ và bản sửa đã duyệt sau phúc khảo.
- Viết điều kiện nghiệm thu cho công bố lặp, bị rút duyệt, công bố một phần và sử dụng điểm trong xét tiên quyết.

## 1. Ba khái niệm trả lời ba câu hỏi khác nhau

Trong quản lý điểm, một con số đúng chưa đủ để trở thành kết quả học tập có thể sử dụng. Cần biết thêm:

- **Điểm nháp:** người nhập điểm đang đề xuất kết quả nào?
- **Điểm được duyệt:** người có thẩm quyền đã chấp thuận chính xác phiên bản nào?
- **Điểm công bố:** phiên bản nào đã được phát hành cho đúng đối tượng, vào thời điểm nào?

Ví dụ, giảng viên đã nhập điểm tổng kết 5,9 không có nghĩa sinh viên đã thấy điểm. Trưởng bộ môn duyệt 5,9 cũng không mặc nhiên có nghĩa điểm đã lên cổng sinh viên. Ngược lại, việc một con số xuất hiện trên màn hình chưa chứng minh đó là kết quả đã được duyệt: màn hình có thể là bản xem trước hoặc đã công bố nhầm.

Bài học tập trung vào vòng đời nghiệp vụ của điểm trong **BUSINESS_DOMAIN_EDUCATION**, không trình bày lại kỹ thuật BA cơ bản. Mục tiêu là xác định đúng đối tượng mang điểm, quyền sửa, quyền duyệt, thời điểm công bố và phiên bản được phép dùng cho nghiệp vụ học vụ.

> Không có một quy tắc chung cho mọi cơ sở đào tạo rằng “được duyệt” hay “đã công bố” luôn đồng nghĩa với “có hiệu lực học vụ”. Cơ sở đào tạo phải quy định điều này trong một phiên bản chính sách cụ thể. Các quy tắc định lượng và mốc hiệu lực bên dưới là dữ liệu giả định để học, không phải quy chế pháp lý.

## 2. Trước khi nói trạng thái, xác định điểm thuộc về cái gì

Không gắn một điểm duy nhất vào cặp “sinh viên + học phần”. Cặp này không phân biệt được học lại, thi lại, chuyển đổi chương trình và điều chỉnh điểm.

| Đối tượng | Ý nghĩa trong quản lý điểm | Không được đánh đồng với |
|---|---|---|
| Học phần | Đơn vị kiến thức trong chương trình, có mã và số tín chỉ | Lớp học phần được mở trong một kỳ |
| Lớp học phần | Một lần tổ chức giảng dạy học phần, có danh sách đăng ký và phương án đánh giá | Tất cả những lần mở học phần đó |
| Kỳ học | Giai đoạn tổ chức đào tạo của cơ sở | Lần đăng ký riêng của sinh viên |
| Lần đăng ký | Một lần sinh viên được ghi nhận học ở lớp học phần | Một người chờ chỗ hoặc một yêu cầu đăng ký chưa được xác nhận |
| Lần thi | Một lần tham dự hoặc được ghi nhận dự thi theo quy định | Lần đăng ký học phần hay lần sửa dữ liệu điểm |
| Phiên bản điểm | Một bộ dữ liệu điểm tại một thời điểm, kèm căn cứ tính | Lần thi mới |
| Đợt công bố | Việc phát hành một tập phiên bản điểm cho một phạm vi người nhận | Bản thân các phiên bản điểm hoặc quyết định duyệt |

Một lần đăng ký có thể phát sinh nhiều lần thi theo chính sách. Chẳng hạn, điểm thi lần hai cần mang định danh lần thi riêng. Nếu nhân viên sửa lỗi nhập điểm của lần thi thứ nhất, đó là **phiên bản sửa của kết quả lần thi thứ nhất**, không phải tự động tạo “lần thi thứ hai”.

Sinh viên học lại ở kỳ sau có lần đăng ký mới. Kết quả lần đăng ký cũ vẫn tồn tại. Chính sách áp dụng cho khóa và chương trình sẽ quyết định cách chọn kết quả tính tích lũy; quy trình công bố không được tự suy diễn “lấy điểm cao nhất”.

Với tín chỉ được công nhận từ nơi khác, phải phân biệt quyết định công nhận và kết quả học tại cơ sở hiện tại. Chính sách có thể chỉ công nhận tín chỉ mà không quy đổi sang điểm số. Không tạo một lần thi giả hoặc điểm 0 để lấp chỗ trống.

## 3. Định nghĩa nghiệp vụ của từng loại điểm

### 3.1. Điểm nháp

Điểm nháp là dữ liệu đang được nhập, tính, kiểm tra hoặc bổ sung trước khi được chấp thuận theo quy trình.

Điểm nháp có thể đã đủ các thành phần và đã tính ra tổng kết. Từ “nháp” mô tả **mức chấp thuận**, không mô tả số lượng ô còn trống hay độ chính xác chắc chắn của con số.

Ví dụ:

- Giảng viên nhập đủ điểm quá trình và điểm thi nhưng chưa gửi duyệt.
- Kết quả nhập từ bảng chấm thi đang chờ đối soát.
- Người phụ trách tạo bản sửa sau phúc khảo, chưa trình người có thẩm quyền.
- Hệ thống phát hiện thiếu căn cứ về điều kiện dự thi nên chưa cho gửi duyệt.

Trong phạm vi quyền được giao, người lập có thể sửa nháp. Tuy nhiên, sửa vẫn cần lưu dấu vết khi dữ liệu có giá trị kiểm soát, nhất là nhập hàng loạt, thay nguồn chấm hoặc sửa sau khi đã có phiên bản công bố.

**Điểm chưa có không phải điểm 0.** Thiếu điểm, chưa thi, vắng thi có phép, vắng thi không phép, miễn đánh giá và không áp dụng là những tình huống khác nhau. Việc tình huống nào được quy đổi thành số phải có căn cứ chính sách, không dựa vào ô trống.

### 3.2. Điểm được duyệt

Điểm được duyệt là **một phiên bản điểm xác định** đã được người hoặc cơ chế có thẩm quyền chấp thuận.

Một bản ghi duyệt có ý nghĩa khi trả lời được:

- Duyệt kết quả của lần đăng ký và lần thi nào?
- Duyệt những thành phần nào, hay cả điểm tổng kết?
- Duyệt phiên bản dữ liệu nào?
- Ai duyệt, theo vai trò và phạm vi phân quyền nào?
- Duyệt lúc nào, căn cứ chính sách và chứng từ nào?

“Đã duyệt bảng điểm lớp” không đủ rõ nếu sau đó một dòng bị sửa. Cần biết tập dòng và phiên bản nằm trong quyết định duyệt.

Duyệt cũng có thể qua nhiều cấp. Giảng viên xác nhận nguồn điểm, bộ môn duyệt chuyên môn và phòng đào tạo duyệt kết quả cuối cùng có thể là ba bước khác nhau. Nếu cơ sở có quy trình này, nhãn “được duyệt” trong màn hình phải nói rõ **đã hoàn thành cấp duyệt nào**; không gom mọi dấu xác nhận thành duyệt cuối.

### 3.3. Điểm công bố

Điểm công bố là phiên bản đã được phát hành qua kênh được cơ sở quy định, tới phạm vi đối tượng xác định.

Một sự kiện công bố cần có tối thiểu:

- Phiên bản điểm được phát hành và căn cứ duyệt tương ứng.
- Phạm vi: từng sinh viên, lớp học phần hay tập kết quả được chỉ định.
- Đối tượng được xem và kênh xem.
- Thời điểm công bố có hiệu lực.
- Người hoặc tác vụ phát hành.
- Trạng thái thay thế, thu hồi nếu xảy ra về sau.

“Công bố” trong hệ thống học vụ **không đồng nghĩa công khai trên Internet**. Sinh viên có thể chỉ được xem kết quả của mình; giảng viên và cán bộ có quyền xem theo nhiệm vụ.

Gửi email thông báo “đã có điểm” và phát hành điểm là hai việc khác nhau. Nếu cổng sinh viên đã hiển thị đúng phiên bản nhưng email gửi thất bại, đó có thể là lỗi thông báo, không phải công bố thất bại. Ngược lại, email được gửi nhưng cổng vẫn không cấp quyền xem thì chưa thể kết luận người học đã tiếp cận kết quả theo kênh công bố chính thức.

## 4. Bảng so sánh: không nhìn riêng con số

| Tiêu chí | Điểm nháp | Điểm được duyệt, chưa công bố | Điểm đã công bố |
|---|---|---|---|
| Ý nghĩa chính | Đề xuất đang xử lý | Phiên bản được chấp thuận | Phiên bản đã phát hành |
| Quyền sửa trực tiếp | Trong phạm vi người lập được phép | Không sửa tại chỗ phiên bản đã duyệt | Không sửa tại chỗ phiên bản đã phát hành |
| Thay đổi hợp lệ | Tạo hoặc cập nhật bản nháp có lưu vết | Tạo bản sửa, duyệt lại theo quy trình | Tạo bản sửa, duyệt và công bố thay thế hoặc thu hồi theo thẩm quyền |
| Sinh viên nhìn thấy? | Không theo mặc định; bản xem trước nếu có phải ghi rõ | Không tự động | Có, trong phạm vi công bố được cấp |
| Có dùng cho học vụ? | Không dùng như kết quả chính thức | Theo chính sách của cơ sở | Theo chính sách và trạng thái hiệu lực của bản công bố |
| Bằng chứng quan trọng | Nguồn nhập, người sửa, phần còn thiếu | Quyết định duyệt gắn phiên bản | Đợt phát hành, đối tượng nhận, thời điểm, phiên bản |
| Rủi ro điển hình | Nhầm thiếu điểm thành 0 | Sửa sau duyệt nhưng giữ nhãn đã duyệt | Công bố nhầm bản, nhầm người hoặc thay điểm âm thầm |

Một sinh viên nhìn thấy điểm 5,9 không có nghĩa mọi hệ thống phải dùng 5,9 ngay lập tức. Cần kiểm tra đó là bản xem trước, bản công bố có hiệu lực hay bản lịch sử đã được thay thế.

## 5. Mô hình hóa: tách phê duyệt, công bố và hiệu lực

### 5.1. Vì sao một cột trạng thái thường không đủ?

Sơ đồ sau mô tả luồng của **một phiên bản**, kèm kiểm tra lại ngay tại lúc phát hành:

```mermaid
flowchart TD
    A["Nháp có định danh phiên bản"] --> B["Gửi duyệt đúng phạm vi"]
    B --> C{"Đối soát đủ điều kiện duyệt?"}
    C -->|Không| D["Trả lại kèm lý do"]
    D --> A
    C -->|Có| E["Được duyệt đúng nội dung"]
    E --> F{"Còn đủ căn cứ và quyền phát hành?"}
    F -->|Không| G["Chặn công bố và ghi nhận lý do"]
    F -->|Có| H["Công bố cho đúng người nhận"]
    H --> I["Ghi nhận hiệu lực và lịch sử thay thế"]
    I --> J["Tạo bản sửa khi có căn cứ mới"]
    J --> A
```

Mỗi lần đi từ J về A phải dùng định danh bản sửa mới, không mở khóa để ghi đè bản đã công bố. Nhánh G không tự thu hồi một bản cũ đang có hiệu lực. Cần đặt luồng trên cạnh quan hệ giữa các phiên bản để diễn đạt tình huống:

- Phiên bản 1 đang được công bố.
- Phiên bản 2 đã được duyệt sau phúc khảo nhưng chưa đến giờ công bố thay thế.
- Người học vẫn xem phiên bản 1.
- Cán bộ có quyền thấy cả hai và biết bản nào đang chờ phát hành.

Nếu chỉ đặt trạng thái chung của “điểm sinh viên” thành “được duyệt”, hệ thống có thể làm mất thông tin rằng một phiên bản khác vẫn đang công bố.

Nên phân biệt ít nhất ba câu hỏi:

1. **Luồng phê duyệt của từng phiên bản:** nháp, chờ duyệt, trả lại, được duyệt.
2. **Tình trạng phát hành của phiên bản:** chưa phát hành, đang có hiệu lực, đã được thay thế, đã thu hồi.
3. **Căn cứ dùng cho học vụ:** phiên bản nào được chính sách cho phép sử dụng tại thời điểm đang xét?

Đây là mô hình khái niệm. Không bắt buộc phải triển khai đúng ba cột dữ liệu, nhưng không được làm mất ba ý nghĩa này.

### 5.2. Duyệt phải khóa đúng nội dung

Căn cứ duyệt không chỉ là điểm tổng kết. Nó có thể bao gồm:

- Điểm thành phần, nguồn chấm, lần thi được chọn.
- Trọng số và quy tắc làm tròn.
- Trạng thái vắng, miễn hoặc chưa hoàn tất.
- Phiên bản phương án đánh giá và chính sách học vụ.
- Phạm vi sinh viên và lần đăng ký được xét.

Nếu một trong các dữ kiện thuộc phạm vi duyệt thay đổi, không được giữ nguyên quyết định duyệt cho nội dung mới.

Có thể dùng số phiên bản hoặc mã kiểm tra nội dung để ràng buộc quyết định. Điều quan trọng về nghiệp vụ là: **người công bố không được vô tình phát hành bản đã khác với bản người duyệt đã nhìn thấy**.

### 5.3. Công bố phải có phạm vi minh bạch

Một đợt công bố có thể được tổ chức theo cả lớp hoặc theo từng kết quả, tùy chính sách.

- Nếu chỉ cho phép công bố cả lớp: còn một dòng chưa đủ điều kiện thì đợt phải bị chặn hoặc xử lý ngoại lệ được phê duyệt.
- Nếu cho phép công bố một phần: đợt phải liệt kê chính xác dòng được phát hành, dòng chưa phát hành và lý do.
- Không được thông báo “đã công bố toàn lớp” khi chỉ một phần thành công.
- Việc chọn tất cả trên màn hình không thay thế cho việc xác nhận tập dữ liệu thực tế tại lúc phát hành.

## 6. Sản phẩm mẫu: cùng một kết quả, ba mốc sử dụng

### 6.1. Dữ kiện và chính sách giả định

**Cơ sở HT-A** ban hành chính sách học tập giả định **HV-2026.1**, áp dụng cho khóa **K2026**, chương trình **CT-KTPM-2026.1**.

Phạm vi dùng trong ví dụ:

| Dữ kiện | Giá trị |
|---|---|
| Sinh viên | SV026 |
| Học phần | CSDL101, 3 tín chỉ |
| Kỳ học | HK1-2026-2027 |
| Lớp học phần | CSDL101-01-HK1 |
| Lần đăng ký | DK-026-01, đã xác nhận |
| Lần thi được dùng cho kết quả ban đầu | THI-026-01 |
| Phương án đánh giá | DG-CSDL101-2026.1 |

Chính sách và phương án đánh giá giả định quy định:

1. Tổng kết = 30% điểm quá trình + 70% điểm thi.
2. Làm tròn tổng kết một lần đến một chữ số thập phân, theo quy tắc từ 5 làm tròn lên; không làm tròn các tích trung gian.
3. Đạt học phần khi tổng kết từ 5,0 và điểm thi từ 3,0.
4. Người nhập và người duyệt cuối không được là cùng một người.
5. Chỉ phiên bản đã duyệt cuối và công bố có hiệu lực mới được dùng để xác định hoàn thành học phần.
6. Bản sửa chỉ thay kết quả đang có hiệu lực khi được công bố thay thế. Việc khởi tạo phúc khảo không tự làm mất hiệu lực bản cũ.
7. Chương trình CT-KTPM-2026.1 yêu cầu đã hoàn thành CSDL101 trước khi đăng ký CSDL201. Việc xét có sử dụng kết quả chính thức tại thời điểm xét.

Các điều này chỉ áp dụng trong ví dụ HT-A, không phải mặc định của mọi trường. Hạn phúc khảo, thang chữ, cách tính GPA và việc xử lý hồi tố chưa được quy định ở đây nên không tự suy thêm.

### 6.2. Diễn biến

| Mốc | Dữ liệu và hành động | Trạng thái đúng | Hệ quả theo HV-2026.1 |
|---|---|---|---|
| A | Giảng viên nhập quá trình 8,0 và thi 5,0 | Phiên bản v1 là nháp | Tổng kết nháp = 0,3 × 8,0 + 0,7 × 5,0 = 5,9; chưa dùng xác nhận hoàn thành |
| B | Gửi v1 để duyệt | v1 chờ duyệt | Khóa sửa theo quy trình gửi duyệt; chưa hiển thị như điểm chính thức |
| C | Người có thẩm quyền duyệt v1 | v1 được duyệt, chưa công bố | Có bằng chứng chấp thuận 5,9; chưa đủ căn cứ xét tiên quyết theo chính sách ví dụ |
| D | Phòng đào tạo phát hành v1 | v1 đã công bố, có hiệu lực | Sinh viên thấy 5,9; kết quả đạt được phép dùng khi xét CSDL201 |
| E | Phúc khảo xác nhận điểm thi đúng là 6,0; tạo v2 | v2 nháp, v1 vẫn có hiệu lực | Không thay trực tiếp 5,9 trên bản công bố |
| F | v2 được duyệt với tổng kết 6,6 | v2 được duyệt, chưa công bố thay thế | Kết quả chính thức vẫn là v1 = 5,9 |
| G | Phát hành v2 thay v1 | v2 có hiệu lực; v1 là lịch sử đã thay thế | Sinh viên xem 6,6 và được biết kết quả đã điều chỉnh |

Kiểm tra số liệu bản sửa:

```text
0,3 × 8,0 + 0,7 × 6,0 = 2,4 + 4,2 = 6,6
```

Điểm thi 6,0 vẫn thuộc **THI-026-01** vì đây là sửa kết quả của lần thi cũ sau phúc khảo. Nếu sinh viên thực sự tham dự một lần thi khác, phải có định danh lần thi khác và áp dụng quy tắc chọn kết quả của cơ sở.

Ở mốc F, câu “điểm mới nhất là 6,6” có thể đúng theo thứ tự tạo phiên bản nhưng sai nếu dùng để trả lời “điểm đang có hiệu lực của sinh viên là bao nhiêu?”. Hai câu hỏi cần hai cách truy xuất khác nhau.

### 6.3. Liên hệ điều kiện tiên quyết và đăng ký học phần

Tại mốc C, HT-A không được lấy v1 chỉ vì nó đã duyệt để xác nhận tiên quyết. Tại mốc D, v1 đủ điều kiện sử dụng theo HV-2026.1.

Dù đã đạt CSDL101, sinh viên vẫn phải vượt qua các kiểm tra riêng của đăng ký CSDL201: kỳ được phép học, đúng chương trình áp dụng, không trùng lịch, còn chỗ hoặc xử lý danh sách chờ theo quy định. “Đủ tiên quyết” không đồng nghĩa “đã giữ được suất cuối”.

Không tạo bản ghi điểm cho người chỉ đang ở danh sách chờ. Chỉ khi có lần đăng ký hợp lệ mới phát sinh đối tượng kết quả học tập tương ứng theo quy định.

Nếu một điều chỉnh điểm về sau làm thay đổi việc đạt tiên quyết, cần ghi nhận các quyết định đăng ký đã dựa vào phiên bản nào. Việc giữ hay hủy đăng ký, xử lý học phí hoặc xét ngoại lệ là quyết định nghiệp vụ riêng theo chính sách áp dụng, không phải tác dụng ngầm của nút công bố điểm.

### 6.4. Đầu ra hoàn chỉnh và lý do thiết kế

Bảng quyết định sau là sản phẩm quy tắc để nghiệm thu luồng A–G tại HT-A. Các dòng được xét theo thứ tự; “bản hiện hành” luôn giới hạn ở DK-026-01 và thời điểm đang xét, không phải toàn bộ điểm CSDL101 của SV026.

| Ưu tiên | Điều kiện kiểm tra | Kết quả xử lý bắt buộc | Dữ liệu/bằng chứng đầu ra |
|---|---|---|---|
| 1 | Người yêu cầu còn quyền đọc kết quả xử lý; yêu cầu phát hành đã thành công với cùng mã và nội dung | Trả kết quả cũ, không phát hành hoặc cộng tín chỉ lần nữa | Mã đợt công bố đã có và kết quả xử lý tương ứng |
| 2 | Thiếu quyền, thiếu duyệt cuối, căn cứ duyệt hết hiệu lực hoặc nội dung không khớp | Từ chối phát hành; không thay đổi bản hiện hành | Lý do chặn, phiên bản yêu cầu, người gửi, phạm vi và thời điểm |
| 3 | v1 đủ căn cứ, chưa có bản hiện hành, yêu cầu công bố hợp lệ | Phát hành v1; tại mốc D, hiển thị 5,9 và kết quả đạt | CONGBO-v1 gắn KQ-DK-026-01-v1 và căn cứ DUYET-v1 |
| 4 | v1 đang có hiệu lực, v2 mới được duyệt nhưng chưa có yêu cầu công bố thay thế hợp lệ | Giữ v1 = 5,9 trên kết quả chính thức tại mốc F | v2 = 6,6 nằm ở danh sách chờ phát hành; không gửi như điểm chính thức |
| 5 | v2 đủ căn cứ và được phát hành thay v1 trong đúng phạm vi | Chuyển bản hiện hành sang v2 = 6,6 tại mốc G; giữ v1 ở lịch sử | CONGBO-v2, quan hệ thay thế v1, mốc hiệu lực và người thực hiện |

Mọi yêu cầu đều phải xác thực và kiểm quyền theo cơ sở/phạm vi trước khi trả dữ liệu; biết mã yêu cầu không tạo quyền xem điểm. Nếu mã yêu cầu đã có nhưng nội dung gửi lại khác, phải chặn và đối soát thay vì coi là gửi lặp hợp lệ.

Ba điểm phân tích thiết kế:

1. **Ràng buộc duyệt với nội dung:** Duyệt v1 chứa điểm thi 5,0 không cấp quyền phát hành v2 chứa điểm thi 6,0. Ràng buộc này tránh biến quyết định chuyên môn cũ thành chấp thuận cho một kết quả chưa được xem xét.
2. **Tách bản hiện hành và bản đang sửa:** Con trỏ công bố vẫn trỏ v1 tại mốc F, còn v2 giữ trạng thái duyệt riêng. Nhờ đó cổng sinh viên và xét tiên quyết không vô tình lấy bản có số thứ tự lớn nhất.
3. **Lưu bằng chứng tại thời điểm sử dụng:** Kết quả xét CSDL201 phải ghi phiên bản điểm, CT-KTPM-2026.1 và HV-2026.1 đã dùng. Khi phúc khảo hoàn tất, cơ sở đánh giá được quyết định nào cần rà soát mà không tự động hủy đăng ký hoặc tính lại học phí ngoài thẩm quyền.

**Nhánh ngoại lệ đầu-cuối:** Nếu DUYET-v2 bị rút hiệu lực giữa lúc cán bộ tải màn hình và xác nhận phát hành, dòng 2 chặn công bố; v1 vẫn hiện 5,9 theo HV-2026.1. Hồ sơ phúc khảo và v2 vẫn được giữ để xử lý lại theo thẩm quyền. Chỉ khi có căn cứ duyệt hợp lệ cho đúng nội dung và một lần phát hành thành công mới chuyển sang dòng 5. Không mô phỏng thành công bằng cách sửa số điểm đang hiển thị.

## 7. Các quy tắc bất biến cần chốt

### 7.1. Không công bố nội dung chưa được duyệt tương ứng

Tại thời điểm phát hành phải kiểm tra:

- Phiên bản được chọn đã hoàn thành cấp duyệt yêu cầu.
- Quyết định duyệt chưa bị hủy hiệu lực.
- Nội dung và phạm vi vẫn khớp căn cứ duyệt.
- Người thực hiện có quyền công bố cho cơ sở, đơn vị và lớp liên quan.
- Kết quả đáp ứng điều kiện công bố của chính sách áp dụng.

Không kiểm tra chỉ dựa trên giao diện đã mở trước đó. Ví dụ, cán bộ mở màn hình phát hành v1, nhưng trong lúc đó v1 bị rút duyệt. Yêu cầu công bố phải bị từ chối hoặc yêu cầu tải lại, không dùng trạng thái cũ từ trình duyệt.

### 7.2. Không ghi đè phiên bản đã duyệt hoặc đã công bố

Bản sửa cần liên kết với bản trước, lý do sửa và căn cứ sửa. Có thể cho “mở lại để sửa” trong trải nghiệm người dùng, nhưng ý nghĩa dữ liệu phải giữ được nội dung đã duyệt, đã công bố trước đó.

Không để việc mở lại tự động:

- Biến điểm chính thức thành điểm nháp.
- Xóa lịch sử người học đã thấy gì.
- Đổi nguồn điểm của các quyết định đã ban hành.
- Đếm lần sửa như một lần thi mới.

### 7.3. Không đồng nhất thành phần được duyệt với tổng kết được duyệt

Duyệt điểm thi không nhất thiết đồng nghĩa duyệt điểm quá trình, tổng kết hoặc kết quả đạt. Nếu quy trình phê duyệt theo thành phần, phải biết thành phần nào còn chờ và khi nào tổng kết đủ điều kiện duyệt.

Một tổng kết có thể được tính thử trước khi đủ duyệt. Khi trình bày cho cán bộ hoặc người học, nhãn phải phân biệt “tổng kết tạm tính” với “tổng kết chính thức”.

### 7.4. Công bố lại phải không tạo hiệu ứng trùng

Nếu yêu cầu công bố bị gửi hai lần do mất kết nối:

- Không tạo hai bản hiệu lực cho cùng phạm vi và cùng phiên bản.
- Không cộng tín chỉ hoặc cập nhật tích lũy hai lần.
- Không phát sinh hai thông báo điều chỉnh không cần thiết.
- Có thể trả lại kết quả của lần xử lý đã thành công.

Nếu công bố theo lô có lỗi một phần, phải lưu kết quả tới từng đơn vị phát hành phù hợp. Không trả về thành công toàn bộ rồi âm thầm bỏ qua các dòng lỗi.

### 7.5. Hiệu lực và phân quyền không phải một khái niệm

Một cán bộ được xem bản v2 để đối soát không làm v2 trở thành bản công bố. Một sinh viên bị lỗi truy cập cổng cũng không tự làm mất hiệu lực bản v1 đã công bố đúng quy trình.

Cần tách:

- **Bản nào có hiệu lực?**
- **Ai được xem bản đó?**
- **Hệ thống có đang cung cấp quyền xem đúng không?**

Lỗi hiển thị phải được xử lý, nhưng không sửa trạng thái học vụ chỉ để che lỗi truy cập.

## 8. Phân vai và quyền thao tác

Ma trận sau chỉ minh họa quy trình HT-A. Cơ sở khác phải xác nhận vai trò và ủy quyền của mình.

| Hành động | Giảng viên phụ trách | Người duyệt cuối | Cán bộ công bố | Sinh viên |
|---|---|---|---|---|
| Nhập, sửa nháp trong phạm vi phân công | Có | Không mặc nhiên | Không mặc nhiên | Không |
| Gửi duyệt | Có | Không thay người lập | Không mặc nhiên | Không |
| Duyệt hoặc trả lại | Không tự duyệt bản mình lập | Có trong phạm vi được giao | Không mặc nhiên | Không |
| Công bố phiên bản đủ điều kiện | Không mặc nhiên | Không mặc nhiên | Có trong phạm vi được giao | Không |
| Xem bản chưa công bố | Theo nhiệm vụ | Theo nhiệm vụ | Theo nhiệm vụ | Không theo chính sách ví dụ |
| Xem bản đã công bố | Theo nhiệm vụ | Theo nhiệm vụ | Theo nhiệm vụ | Kết quả của chính mình |
| Đề nghị phúc khảo | Theo quy trình liên quan | Theo quy trình liên quan | Không quyết định nội dung chuyên môn | Có theo điều kiện và thời hạn được quy định |

Quyền quản trị kỹ thuật không mặc nhiên là quyền thay điểm hoặc duyệt điểm. Nếu có xử lý khẩn cấp, cơ sở cần xác định thẩm quyền, lý do, người chịu trách nhiệm và bằng chứng, thay vì dùng tài khoản quản trị để bỏ qua nghiệp vụ.

## 9. Dữ liệu tối thiểu để không mất nghĩa

Không nhất thiết dùng cấu trúc dưới đây nguyên trạng. Đây là ví dụ cách ghi nhận đủ sự khác biệt giữa bản sửa đang chờ phát hành và bản đang có hiệu lực:

```yaml
gradeRecord:
  id: KQ-DK-026-01
  institutionId: HT-A
  studentId: SV026
  courseId: CSDL101
  courseOfferingId: CSDL101-01-HK1
  termId: HK1-2026-2027
  enrollmentId: DK-026-01
  cohortId: K2026
  curriculumVersion: CT-KTPM-2026.1
  policyVersion: HV-2026.1

revision:
  id: KQ-DK-026-01-v2
  previousRevisionId: KQ-DK-026-01-v1
  examAttemptId: THI-026-01
  assessmentPlanVersion: DG-CSDL101-2026.1
  courseworkScore: 8.0
  examScore: 6.0
  calculatedTotal: 6.6
  reason: Kết quả phúc khảo lần thi THI-026-01
  approvalState: APPROVED
  approvalReference: DUYET-v2

publication:
  currentRevisionId: KQ-DK-026-01-v1
  currentReleaseId: CONGBO-v1
  pendingReplacementRevisionId: KQ-DK-026-01-v2
```

Dữ liệu ở đây tương ứng **mốc F**, không phải mốc G. Không được trả 6,6 cho màn hình “kết quả chính thức hiện tại” chỉ vì v2 có trạng thái APPROVED.

Ngoài các trường minh họa, cần lưu thời điểm, người thực hiện, phạm vi quyền, bằng chứng duyệt và lịch sử phát hành. Một quyết định học vụ quan trọng cần truy lại được phiên bản điểm đã sử dụng, không chỉ truy vấn “giá trị hiện tại” rồi giả định đó là giá trị tại thời điểm trước đây.

## 10. Tình huống biên dễ làm sai yêu cầu

| Tình huống | Cách hiểu sai | Cách xử lý nghiệp vụ cần xác định |
|---|---|---|
| Nhập xong toàn bộ điểm | Tự chuyển thành chính thức | Chỉ là nháp hoàn chỉnh cho tới khi đủ bước quy định |
| Thiếu điểm thi | Dùng 0 để tính tổng kết | Giữ trạng thái thiếu hoặc chưa hoàn tất; chỉ quy đổi khi có căn cứ chính sách |
| Duyệt điểm thi nhưng điểm quá trình chưa duyệt | Tổng kết cũng đã duyệt | Phân biệt phạm vi duyệt từng thành phần và duyệt tổng kết |
| Người lập sửa sau khi gửi duyệt | Người duyệt vẫn duyệt nội dung mới mà không biết | Rút trình hoặc tạo bản sửa; yêu cầu duyệt đúng phiên bản |
| Lên lịch công bố lúc sau | Đã bấm lịch là đã công bố | Ghi nhận lịch riêng; chỉ đánh dấu có hiệu lực sau khi phát hành thành công |
| Công bố nhầm người | Chỉ sửa số điểm | Chặn quyền xem sai, ghi nhận sự cố, thu hồi đúng phạm vi và phát hành lại theo thẩm quyền |
| Một dòng trong lô chưa được duyệt | Bỏ qua dòng đó nhưng báo cả lớp thành công | Chặn cả lô hoặc phát hành một phần minh bạch theo chính sách |
| Có đơn phúc khảo | Tự ẩn hoặc xóa điểm cũ | Trạng thái hồ sơ phúc khảo độc lập; bản cũ xử lý theo chính sách |
| Sinh viên học lại | Thay điểm ở lần đăng ký trước | Tạo kết quả cho lần đăng ký mới; chọn kết quả tích lũy theo chính sách của khóa |
| Công nhận tín chỉ | Tạo điểm số tùy ý rồi công bố | Ghi nhận quyết định công nhận; chỉ chuyển đổi điểm khi có quy tắc được phép |

### Thu hồi khác công bố thay thế

- **Công bố thay thế:** có phiên bản mới được phát hành để thay phiên bản cũ trong phạm vi xác định.
- **Thu hồi:** chấm dứt hiệu lực phát hành của phiên bản theo quyết định có thẩm quyền; có thể chưa có phiên bản thay thế.

Thu hồi không có nghĩa xóa lịch sử. Cũng không mặc nhiên khôi phục một bản cũ hơn làm bản chính thức. Cần quy định rõ sau thu hồi màn hình hiển thị gì, kết quả nào được phép dùng, và những quyết định học vụ liên quan phải xử lý thế nào.

## 11. Các kịch bản nghiệm thu trọng tâm

### Kịch bản 1: đủ điểm nhưng chưa duyệt

**Cho trước:** DK-026-01 có v1 nháp, tổng kết 5,9.

**Khi:** sinh viên mở mục kết quả chính thức và hệ thống xét tiên quyết CSDL201.

**Thì:** không hiển thị v1 như kết quả chính thức; không dùng v1 để kết luận đã hoàn thành CSDL101 theo HV-2026.1.

### Kịch bản 2: đã duyệt nhưng chưa phát hành

**Cho trước:** v1 đã được duyệt cuối nhưng chưa công bố.

**Khi:** cán bộ xem đối soát và sinh viên xem cổng.

**Thì:** cán bộ có quyền thấy v1 kèm nhãn chưa công bố; sinh viên chưa thấy nó như kết quả chính thức.

### Kịch bản 3: thay đổi nội dung sau duyệt

**Cho trước:** quyết định duyệt gắn với v1 có điểm thi 5,0.

**Khi:** có đề nghị thay điểm thi thành 6,0.

**Thì:** không cập nhật v1 tại chỗ rồi dùng quyết định duyệt cũ; tạo bản sửa và thực hiện quy trình duyệt tương ứng trước khi phát hành.

### Kịch bản 4: đã có bản công bố, đang duyệt bản sửa

**Cho trước:** v1 = 5,9 đang có hiệu lực; v2 = 6,6 đã duyệt nhưng chưa công bố.

**Khi:** xem kết quả chính thức hoặc trích xuất quyết định dựa trên điểm hiện hành.

**Thì:** vẫn lấy v1 trong phạm vi chính sách ví dụ; người có quyền xử lý bản sửa thấy rõ v2 đang chờ phát hành.

### Kịch bản 5: tranh chấp trạng thái khi phát hành

**Cho trước:** màn hình đã tải v2 là được duyệt, nhưng quyết định duyệt v2 đã bị hủy hiệu lực trước lúc xác nhận phát hành.

**Khi:** yêu cầu công bố được xử lý.

**Thì:** hệ thống kiểm tra lại và không phát hành v2 theo căn cứ đã hết hiệu lực; không báo thành công dựa trên trạng thái màn hình cũ.

### Kịch bản 6: gửi lặp cùng yêu cầu

**Cho trước:** đợt phát hành v2 đã thành công nhưng người dùng chưa nhận phản hồi.

**Khi:** gửi lại cùng yêu cầu.

**Thì:** kết quả vẫn chỉ có một lần thay thế có hiệu lực; không cộng lại tín chỉ, không tạo bản chính thức trùng.

### Kịch bản 7: đúng điểm, sai người xem

**Cho trước:** v1 được duyệt và phát hành đúng nhưng tài khoản sinh viên khác gọi xem kết quả SV026.

**Khi:** kiểm tra quyền truy cập.

**Thì:** từ chối truy cập trái phạm vi. Trạng thái đã công bố không phải quyền đọc kết quả của mọi sinh viên.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Nhập đủ các ô là tự chuyển sang điểm chính thức | Lẫn tính đầy đủ với thẩm quyền duyệt; điểm chưa đối soát lọt vào xét tiên quyết | Giữ nhãn nháp dù đã có tổng kết; chỉ dùng kết quả chính thức sau các mốc của HV-2026.1 |
| Lấy bản có số phiên bản lớn nhất cho cổng sinh viên | v2 được duyệt nhưng chưa công bố thay thế sẽ làm 6,6 xuất hiện quá sớm | Truy bản công bố còn hiệu lực tại thời điểm xét; mốc F phải trả v1 = 5,9, không phải v2 |
| Sửa điểm thi của v1 tại chỗ nhưng giữ DUYET-v1 | Quyết định duyệt không còn khớp nội dung; không chứng minh được sinh viên đã thấy gì | Tạo v2 gắn cùng THI-026-01, lý do phúc khảo và liên kết v1; duyệt rồi công bố thay thế |
| Gọi v2 là lần thi thứ hai hoặc gán cho lần học lại | Nhầm phiên bản sửa với lần thi/lần đăng ký; làm sai số lần thi và chọn kết quả tích lũy | Giữ THI-026-01 cho sửa phúc khảo; chỉ tạo lần thi khác khi có sự kiện dự thi khác và tạo kết quả riêng cho DK-026-02 |
| Đổi mọi ô thiếu thành 0, kể cả người trong danh sách chờ | Biến thiếu dữ liệu hay chưa đăng ký thành kết quả không đạt; kéo sai tổng kết | Ghi trạng thái thiếu/chưa hoàn tất; xác nhận lần đăng ký trước khi tạo kết quả, chỉ quy đổi số theo căn cứ chính sách |
| Dùng quyền quản trị hoặc trạng thái đã tải trên màn hình để công bố | Bỏ qua quyền nghiệp vụ hoặc việc căn cứ duyệt vừa bị rút; phát hành không hợp lệ | Kiểm lại thẩm quyền, phiên bản, phạm vi và hiệu lực duyệt tại lúc xử lý; chặn yêu cầu và giữ bản hiện hành nếu không đạt |
| Gửi lại công bố thì tạo đợt mới và cộng tín chỉ lần nữa | Không nhận diện yêu cầu đã thành công; tích lũy và lịch sử có bản trùng | Nhận diện cùng mã yêu cầu/nội dung, trả kết quả đã lưu; cùng mã nhưng khác nội dung phải bị từ chối để rà soát |

## Bài thực hành

Bốn bài độc lập dưới đây dùng cơ sở HT-A và HV-2026.1 ở mục 6, trừ phần giả định bổ sung được nêu rõ trong từng bài. Không cộng dồn thay đổi trạng thái giữa các bài.

### Bài 1. Phân loại dữ liệu được xem

**Đầu vào:** SV031, lần đăng ký DK-031-01 tại CSDL101-01-HK1, lần thi THI-031-01. v1 có tổng kết 5,2, đã duyệt cuối và công bố có hiệu lực. v2 sửa lỗi nhập điểm, tổng kết 5,6, đã duyệt cuối nhưng chưa phát hành. v3 tổng kết tạm tính 5,8, còn nháp. Cán bộ phụ trách có quyền đối soát cả ba; SV031 chỉ được xem kết quả chính thức của mình.

**Đầu ra:** Lập bảng ba dòng với nhãn duyệt/phát hành, người được xem và giá trị kết quả chính thức mà cổng sinh viên được trả về. Giải thích bằng hai câu vì sao “mới nhất” không đủ để chọn.

### Bài 2. Căn cứ duyệt bị rút trước khi công bố

**Đầu vào:** DK-032-01 có v1 = 4,9 đang công bố. Bản sửa v2 = 5,4 đã duyệt; cán bộ có quyền đã mở màn hình phát hành v2. Trước khi yêu cầu được xử lý, quyết định duyệt v2 bị rút hiệu lực. Chưa có quyết định thu hồi v1 và chưa có lần thi mới.

**Đầu ra:** Viết ba điều kiện nghiệm thu Cho trước–Khi–Thì cho kiểm tra lúc phát hành, bản sinh viên nhìn thấy và điều kiện để thử phát hành v2 lần sau. Nêu tối thiểu bốn thông tin lưu trong kết quả từ chối.

### Bài 3. Phát hành một phần và yêu cầu gửi lặp

**Đầu vào:** Chỉ cho bài này, phụ lục giả định PL-CB-2026.1 của HT-A cho phép công bố từng kết quả trong lô và buộc báo rõ từng dòng. Lô LO-01 gồm A: duyệt cuối đầy đủ, chưa công bố; B: chỉ điểm thi được duyệt, điểm quá trình và tổng kết chưa duyệt; C: duyệt đầy đủ, đã phát hành thành công với mã YC-C và nội dung không đổi, nhưng cán bộ gửi lại YC-C. Mọi quyền phát hành còn hợp lệ; không có bản cũ của A/B.

**Đầu ra:** Lập bảng A/B/C về quyết định, trạng thái sau xử lý và bằng chứng trả cho cán bộ; tính số bản công bố **mới** được tạo. Viết thông báo tổng hợp không làm người đọc hiểu nhầm toàn lô đã công bố.

### Bài 4. Thiết kế nguồn điểm cho quyết định học vụ

**Đầu vào:** SV033 thuộc K2026, CT-KTPM-2026.1, HV-2026.1. CSDL101 ở DK-033-01 có v1 = 4,9 đang công bố; phúc khảo cùng THI-033-01 tạo v2 = 5,4 đã duyệt nhưng chưa công bố, điểm thi của v2 là 4,0. Lần học lại DK-033-02 có tổng kết nháp 6,0, chưa duyệt. Quyết định CN-033 công nhận 2 tín chỉ của học phần khác là TC101, không quy đổi điểm và không tương đương CSDL101. SV033 yêu cầu đăng ký CSDL201, đang còn một chỗ và hiện không trùng lịch. Chương trình vẫn yêu cầu hoàn thành CSDL101; chưa có cơ chế cho nợ tiên quyết.

**Đầu ra:** Thiết kế bảng nguồn với lần đăng ký/lần thi hoặc quyết định công nhận, trạng thái, khả năng dùng xét CSDL201 và lý do. Viết hai điều kiện nghiệm thu: lúc chưa công bố v2; sau khi v2 được công bố hợp lệ nhưng chỗ cuối đã bị sinh viên khác giữ. Nêu bằng chứng phải lưu và việc không được tự động làm với tín chỉ/học phí. Không cần thiết kế lại toàn bộ quy trình đăng ký.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Phiên bản | Nhãn duyệt / phát hành | Quyền xem trong dữ kiện bài | Vai trò trong kết quả chính thức |
|---|---|---|---|
| v1 = 5,2 | Duyệt cuối / đang có hiệu lực | Cán bộ phụ trách và SV031 | Cổng trả 5,2 |
| v2 = 5,6 | Duyệt cuối / chưa phát hành | Cán bộ phụ trách | Chưa thay v1 |
| v3 = 5,8 | Nháp / chưa phát hành | Cán bộ phụ trách | Không được dùng như kết quả chính thức |

Số phiên bản thể hiện lịch sử nội dung, không chứng minh hoàn thành thủ tục công bố. Theo HV-2026.1, v1 vẫn là bản hiện hành cho tới khi có thay thế hoặc thu hồi hợp lệ.

**Bài 2.** Ba điều kiện nghiệm thu:

1. Cho trước v2 bị rút duyệt trước lúc xử lý; khi cán bộ xác nhận phát hành; thì kiểm lại và từ chối, không tạo đợt công bố v2 dựa trên trạng thái màn hình cũ.
2. Cho trước v1 vẫn có hiệu lực và không bị thu hồi; khi SV032 xem kết quả chính thức; thì vẫn nhận v1 = 4,9, vì bản sửa chưa phát hành không thay bản cũ.
3. Cho trước đã có quyết định duyệt hợp lệ lại cho đúng nội dung v2; khi gửi yêu cầu phát hành mới; thì vẫn kiểm quyền, phạm vi và hiệu lực căn cứ tại thời điểm xử lý trước khi cho công bố. Không tự phát hành chỉ vì khôi phục nhãn duyệt.

Lưu tối thiểu mã yêu cầu, v2 và DK-032-01, mã quyết định bị rút, lý do từ chối, người gửi, phạm vi và thời điểm xử lý. Đây là bằng chứng giải thích vì sao yêu cầu không làm thay đổi kết quả chính thức, không phải một lần thi mới.

**Bài 3.**

| Dòng | Quyết định và trạng thái sau xử lý | Bằng chứng trả về |
|---|---|---|
| A | Phát hành mới; chuyển sang đã công bố | Mã đợt phát hành, phiên bản, phạm vi người nhận và thời điểm |
| B | Chặn; vẫn chưa công bố tổng kết | Lý do thiếu duyệt điểm quá trình/tổng kết và định danh bản bị chặn |
| C | Trả kết quả phát hành cũ; không tạo bản mới | YC-C và mã đợt đã thành công, kèm nhãn yêu cầu lặp |

Số bản công bố mới là **1**. Thông báo phù hợp: “LO-01: A công bố mới; B chưa công bố do thiếu duyệt; C đã công bố từ yêu cầu YC-C trước đó, không phát hành lại.” Như vậy A/C có bản công bố nhưng không được thông báo tất cả ba dòng đều thành công.

**Bài 4.**

| Nguồn | Trạng thái | Dùng chứng minh hoàn thành CSDL101 lúc đầu? | Lý do |
|---|---|---|---|
| DK-033-01 / THI-033-01 / v1 | 4,9 đang công bố | Không | Có hiệu lực nhưng tổng kết dưới 5,0, chưa đạt điều kiện hoàn thành |
| DK-033-01 / THI-033-01 / v2 | 5,4 đã duyệt, chưa công bố | Không | Đạt ngưỡng điểm dự kiến nhưng chưa thay thế v1 theo HV-2026.1 |
| DK-033-02 / bản nháp | 6,0 chưa duyệt | Không | Là lần đăng ký khác và chưa có kết quả chính thức |
| CN-033 / TC101 | Công nhận tín chỉ không quy đổi điểm | Không | Không phải CSDL101, không có tương đương được xác nhận |

1. Cho trước các nguồn ở trên; khi xét yêu cầu CSDL201 lúc v2 chưa công bố; thì từ chối vì chưa hoàn thành tiên quyết, dù còn chỗ và không trùng lịch. Không dùng nháp 6,0, điểm duyệt 5,4 hoặc tín chỉ TC101 để thay điều kiện.
2. Cho trước v2 đã công bố thay thế hợp lệ với tổng kết 5,4 và điểm thi 4,0; khi xét lại sau khi sinh viên khác giữ chỗ cuối; thì ghi nhận đạt tiên quyết nhưng chưa xác nhận đăng ký. Xử lý danh sách chờ theo chính sách đăng ký của HT-A; nếu chưa có quy tắc chờ được phê duyệt, trả kết quả hết chỗ và yêu cầu làm rõ, không tự tạo lần đăng ký.

Lưu thời điểm xét, bản điểm được dùng, kết quả kiểm tra tiên quyết, CT-KTPM-2026.1, HV-2026.1 và bằng chứng kết quả kiểm tra chỗ. Không cộng tín chỉ hai lần khi thay v1, không chuyển v2 sang lần học lại, không tự quy đổi CN-033 thành điểm số hoặc tự phát sinh/hoàn học phí. Các hành động đó cần quy tắc và thẩm quyền riêng.

</details>

## Câu hỏi tự kiểm tra

Dùng toàn bộ bối cảnh HT-A ở mục 6 và các dữ kiện bổ sung độc lập sau:

- v1 = 5,9 đã công bố cho SV026.
- v2 = 6,6 đã duyệt sau phúc khảo, chưa công bố thay thế.
- DK-026-02 là lần đăng ký học lại ở kỳ sau, chưa có điểm.
- SV099 chỉ đang trong danh sách chờ lớp CSDL101-01-HK1, chưa có lần đăng ký được xác nhận.
- Một nhân viên muốn sửa trực tiếp v1 thành 6,6 để “khỏi cần công bố lại”.

Hãy trả lời:

1. Sinh viên SV026 đang có kết quả chính thức nào? Vì sao không lấy phiên bản có số thứ tự lớn nhất?
2. v2 có phải một lần thi mới không?
3. Có được gán v2 cho DK-026-02 để tránh nhập lại không?
4. Có được tạo điểm 0 cho SV099 vì chưa có điểm thi không?
5. Đề nghị sửa trực tiếp v1 thiếu những bước và bằng chứng gì?
6. Sau khi v2 công bố thành công, cần giữ những thông tin nào của v1?
7. Nếu một hệ thống tính tích lũy đã tải v1 trước khi v2 được công bố, nó cần gì để không tiếp tục hiển thị bản cũ?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Theo HV-2026.1, kết quả hiện hành là v1 = 5,9. “Mới nhất” về thời điểm tạo không đồng nghĩa “đang công bố có hiệu lực”.
2. Không. Phúc khảo sửa kết quả THI-026-01; không có dữ kiện về một lần thi mới.
3. Không. DK-026-02 là lần đăng ký khác. Nếu chính sách cho chuyển hoặc sử dụng lại thành phần điểm thì cần căn cứ riêng; dữ kiện hiện tại chưa cho phép.
4. Không. SV099 chưa có lần đăng ký hợp lệ để gắn kết quả học tập; trạng thái chờ chỗ không phải một kết quả thi 0.
5. Cần bản sửa gắn đúng lần đăng ký, lần thi, lý do và chứng từ phúc khảo; quyết định duyệt v2; hành động công bố thay thế đúng thẩm quyền và phạm vi. Không mượn quyết định duyệt v1 cho nội dung mới.
6. Giữ nội dung v1, căn cứ duyệt, sự kiện công bố, phạm vi người nhận, khoảng thời gian hiệu lực, lý do và liên kết thay thế bởi v2. Các quyết định trước đây đã dùng v1 cũng cần truy vết được.
7. Cần nhận biết sự kiện hoặc phiên bản công bố mới, biết v2 thay v1 trong phạm vi nào, cập nhật đúng một lần và thể hiện thời điểm dữ liệu đã đồng bộ. Không chỉ so sánh giá trị điểm để đoán có thay đổi.

</details>

## Checklist nghiệm thu / rà soát

Trước khi chấp nhận yêu cầu “quản lý ba trạng thái điểm”, kiểm chứng các điều kiện sau trên bộ dữ liệu và kịch bản của cơ sở:

- [ ] Mỗi kết quả truy được học phần, lớp học phần, kỳ học, lần đăng ký và lần thi; bản sửa phúc khảo không làm tăng số lần thi.
- [ ] Mỗi quyết định duyệt xác định cấp duyệt, người có thẩm quyền, phiên bản nội dung và tập dòng được chấp thuận.
- [ ] Kiểm thử quyền nhập, duyệt, công bố và đọc; sinh viên khác không xem được kết quả SV026 dù điểm đã công bố.
- [ ] Phạm vi công bố từng người/từng kết quả/toàn lớp được chốt; lô lỗi một phần trả đúng kết quả từng dòng và không báo thành công toàn bộ.
- [ ] HT-A, K2026, CT-KTPM-2026.1, HV-2026.1 và phương án đánh giá được gắn đúng; tổng kết mẫu lần lượt là 5,9 và 6,6.
- [ ] Tại mốc F, bản sửa đã duyệt không thay bản hiện hành: cổng chính thức và xét học vụ vẫn lấy v1 = 5,9 theo chính sách ví dụ.
- [ ] Thiếu điểm, vắng, miễn và điểm 0 có biểu diễn phân biệt; người chỉ chờ chỗ không được tạo kết quả thi giả.
- [ ] Quyết định tiên quyết, tích lũy, bảng điểm và tốt nghiệp lưu hoặc truy được phiên bản điểm thực sự đã dùng tại thời điểm xét.
- [ ] Tại lúc xử lý công bố, kiểm lại quyền, nội dung và hiệu lực duyệt; kịch bản vừa bị rút duyệt bị chặn mà không làm mất bản hiện hành.
- [ ] Thay thế/thu hồi giữ nội dung cũ, căn cứ, phạm vi, mốc hiệu lực và liên kết lịch sử; thu hồi không tự khôi phục một bản cũ khác.
- [ ] Gửi lặp cùng yêu cầu không tạo bản hiệu lực trùng, cộng tín chỉ hoặc phát thông báo điều chỉnh lần nữa; mã trùng khác nội dung bị chặn.
- [ ] Học lại và công nhận tín chỉ dùng đúng nguồn/chính sách của khóa; công bố điểm không tự xác nhận suất cuối, hủy đăng ký hay điều chỉnh học phí.

## Tổng kết

**Điểm nháp là nội dung đang đề xuất; điểm được duyệt là nội dung đã được chấp thuận theo đúng phiên bản; điểm công bố là nội dung đã phát hành cho đúng người. Hiệu lực học vụ phải được xác định riêng bằng chính sách của cơ sở đào tạo và chương trình áp dụng cho khóa.**

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học**. Tra cứu phần đánh giá kết quả học tập và trách nhiệm ban hành quy định của cơ sở để lập căn cứ chính sách, đối chiếu văn bản sửa đổi/thay thế và phạm vi áp dụng trước khi dùng thực tế. Nguồn chính thức: [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/) hoặc [Bộ Giáo dục và Đào tạo](https://moet.gov.vn/), tìm theo số hiệu; không suy rằng văn bản quy định nguyên trạng luồng HT-A trong bài.
2. **European Commission, ECTS Users’ Guide 2015**. Tra cứu các phần Assessment and grading, Recognition of credits và Transcript of Records để phân biệt kết quả đánh giá, bản ghi kết quả và tín chỉ công nhận khi thiết kế việc sử dụng kết quả chính thức. Nguồn chính thức: [European Education Area](https://education.ec.europa.eu/), tìm theo tên tài liệu; đây không phải quy định duyệt/công bố bắt buộc cho mọi cơ sở Việt Nam.
3. **U.S. Department of Education, Family Educational Rights and Privacy Act (FERPA), hướng dẫn về hồ sơ giáo dục cho sinh viên**. Tra cứu quyền tiếp cận, yêu cầu sửa hồ sơ và điều kiện tiết lộ hồ sơ giáo dục để đối chiếu yêu cầu “công bố đúng người” và bảo vệ kết quả học tập. Nguồn chính thức: [Student Privacy](https://studentprivacy.ed.gov/), tìm theo FERPA và hướng dẫn cho sinh viên; dùng làm tài liệu so sánh, không áp dụng quy định Hoa Kỳ thay cho chính sách và pháp luật điều chỉnh HT-A.

Khi áp dụng, bổ sung quy chế đào tạo và quy trình nhập–duyệt–công bố–điều chỉnh điểm do chính cơ sở ban hành, kèm số quyết định, phiên bản và khóa áp dụng. HT-A/HV-2026.1 là dữ liệu học tập giả định, không phải tài liệu có thể tra cứu hoặc viện dẫn làm quy chế thực tế.
