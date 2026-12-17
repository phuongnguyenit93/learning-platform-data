# Ranh giới trách nhiệm giữa HIS, LIS, RIS/PACS và hệ thống nhà thuốc

> **Trọng tâm bài học:** Xác định hệ thống nào được quyết định định danh, lịch tài nguyên, thực hiện dịch vụ, kết quả, cấp phát và viện phí tại từng điểm giao HIS–LIS–RIS/PACS–nhà thuốc. **Nguyên tắc cốt lõi:** Một nguồn chủ xác lập dữ kiện có hiệu lực; các bên chỉ cập nhật bản sao khi có bằng chứng, giữ riêng trạng thái nghiệp vụ, phiên bản kết quả và giao dịch tiền.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả bằng định danh và quan hệ liên kết.
- Lập ma trận nguồn chủ và thẩm quyền cho HIS, LIS, RIS/PACS, nhà thuốc và viện phí theo kiến trúc cơ sở.
- Thiết kế bằng chứng xác nhận, chống trùng và xử lý sự kiện đến muộn tại điểm giao giữa các hệ thống.
- Kiểm chứng đặt trùng lịch, gộp hồ sơ trùng, hủy dịch vụ đã thu tiền và điều chỉnh kết quả có lưu vết bằng dữ liệu giả lập.
- Tính khoản phải thu, phần từng bên chịu và khoản chờ hoàn mà không đánh đồng số dự kiến với giao dịch đã xác nhận.
- Xác định quyền xem, sửa, duyệt, xuất dữ liệu và tiêu chí đóng các ngoại lệ liên thông.

## 1. Vì sao phải xác định ranh giới trước khi nối hệ thống?

Một lượt khám có thể đi qua nhiều hệ thống nhưng không vì vậy mà mỗi hệ thống được quyền sửa mọi thông tin. Nếu HIS ghi “đã hủy”, LIS vẫn nhận mẫu, PACS vẫn còn ảnh và nhà thuốc vẫn xuất thuốc, người dùng sẽ thấy bốn phiên bản khác nhau của cùng một hành trình. Vấn đề không chỉ là truyền thiếu dữ liệu; đó còn là thiếu thỏa thuận về **ai có quyền quyết định trạng thái nào**.

Trong phạm vi phân tích vận hành cơ sở y tế, mục tiêu của việc chia ranh giới là:

- Mỗi đối tượng có nguồn quản lý chính và người chịu trách nhiệm rõ ràng.
- Hệ thống nhận không tự diễn giải một thông báo thành quyền thực hiện bước nghiệp vụ khác.
- Các bước đặt lịch, tiếp nhận, thực hiện dịch vụ, trả kết quả, cấp phát thuốc và viện phí liên kết được nhưng không bị nhập làm một.
- Có cách xử lý khi việc đã xảy ra ở hệ thống này chưa được phản ánh ở hệ thống kia.
- Có bằng chứng truy vết khi gộp hồ sơ, hủy dịch vụ, điều chỉnh kết quả hoặc hoàn tiền.

Bài học dùng một kiến trúc tham chiếu: HIS điều phối hành trình khám và tài chính; LIS quản lý quy trình xét nghiệm; RIS quản lý quy trình chẩn đoán hình ảnh; PACS lưu trữ và cung cấp ảnh; hệ thống nhà thuốc quản lý cấp phát và tồn kho. Đây là **phân công để phân tích**, không phải khẳng định rằng mọi sản phẩm đều có đúng các chức năng này. Một cơ sở có thể tách quản lý lịch, hồ sơ bệnh án, thanh toán hoặc bảo hiểm thành hệ thống riêng. Khi đó phải chuyển trách nhiệm tương ứng sang đúng hệ thống thực tế, không suy ra nguồn chủ chỉ từ tên viết tắt.

Nội dung giới hạn ở quy trình nghiệp vụ và kiểm soát dữ liệu. Các ví dụ không hướng dẫn chẩn đoán, lựa chọn dịch vụ hay điều trị. Toàn bộ mã, tên và số tiền trong bài là giả lập.

## 2. Năm đối tượng không được dùng thay cho nhau

| Đối tượng | Câu hỏi mà đối tượng trả lời | Định danh minh họa | Không được đồng nhất với |
|---|---|---|---|
| Hồ sơ người bệnh | Đây là người nào trong phạm vi quản lý của cơ sở? | `PAT-1001` | Một lịch hẹn, một lượt khám hoặc một bộ kết quả |
| Lịch hẹn | Người bệnh được dự kiến sử dụng dịch vụ/tài nguyên vào thời gian nào? | `APT-2001` | Bằng chứng đã đến hoặc dịch vụ đã được thực hiện |
| Lượt khám | Đợt tiếp nhận/chăm sóc cụ thể nào đang được xử lý? | `ENC-3001` | Toàn bộ lịch sử người bệnh hoặc một chỉ định đơn lẻ |
| Chỉ định | Yêu cầu thực hiện nghiệp vụ chuyên môn nào, do ai có thẩm quyền tạo? | `ORD-4001`, dòng `OL-01` | Phiếu thu, mẫu bệnh phẩm, ảnh hoặc kết quả |
| Kết quả | Đầu ra nào đã được tạo, kiểm tra và phát hành cho chỉ định? | `RES-5001`, phiên bản `v1` | Chỉ định ban đầu hoặc trạng thái thanh toán |

Trong mô hình bài học, một người có nhiều lịch hẹn và nhiều lượt khám. Một lịch có thể bị hủy hoặc người bệnh không đến mà không phát sinh lượt khám. Khi có tiếp nhận không đặt trước, lượt khám vẫn có thể tồn tại mà không có lịch hẹn. Một lượt khám có nhiều chỉ định; một phiếu chỉ định có thể có nhiều dòng dịch vụ. Một dòng xét nghiệm có thể liên quan nhiều mẫu hoặc nhiều thành phần kết quả. Một yêu cầu hình ảnh có thể liên quan một hay nhiều bộ ảnh theo quy ước triển khai.

Vì vậy, quan hệ phải được mô tả bằng khóa liên kết và quy tắc cụ thể, không dùng giả định “cùng tên người bệnh và cùng ngày thì là cùng một việc”.

Ngoài năm đối tượng trên, cần tách các đối tượng vận hành sau:

- **Mẫu bệnh phẩm và lần tiếp nhận mẫu:** thuộc quy trình LIS; không phải là người bệnh hay chỉ định mới.
- **Lịch thực hiện dịch vụ, lần thực hiện và bộ ảnh:** thuộc quy trình RIS/PACS; không phải lịch hẹn khám tổng quát.
- **Yêu cầu cấp phát, lần cấp phát và giao dịch kho:** thuộc quy trình nhà thuốc; không phải ba tên của cùng một bản ghi.
- **Khoản phải thu, chứng từ thu, phân bổ bên chi trả và chứng từ hoàn/điều chỉnh:** thuộc quy trình tài chính; không phải trạng thái thực hiện dịch vụ.

Một phiếu thu có thể chứa nhiều dịch vụ. Một chỉ định có thể được cấp phát nhiều lần. Một kết quả có thể có nhiều phiên bản. Nếu lấy mã phiếu thu làm khóa của mọi hoạt động, hệ thống sẽ không xử lý đúng các quan hệ này.

## 3. Ma trận trách nhiệm và nguồn dữ liệu chủ

**Nguồn dữ liệu chủ** là hệ thống được giao quyền xác lập giá trị có hiệu lực cho một loại thông tin. Hệ thống khác có thể giữ bản sao để sử dụng nhưng không được tự nhận bản sao là nguồn sửa cuối cùng. Nguồn chủ của dữ liệu và đơn vị chịu trách nhiệm nghiệp vụ là hai điều cần ghi riêng: HIS có thể lưu chỉ định, nhưng người có thẩm quyền chuyên môn mới là người được tạo hoặc thay đổi chỉ định.

| Nhóm thông tin/quyết định | Nguồn chủ trong mô hình bài học | Hệ thống khác được làm gì? | Điều phải chốt khi phân tích |
|---|---|---|---|
| Định danh người bệnh, mã hồ sơ chuẩn và quan hệ gộp hồ sơ | HIS hoặc dịch vụ định danh người bệnh dùng chung | LIS/RIS/nhà thuốc giữ mã cục bộ, nhận ánh xạ và cập nhật liên kết | Ai duyệt gộp; xử lý khi sai người; mã cũ còn dùng để tra cứu thế nào |
| Lịch hẹn khám và tiếp nhận lượt khám | HIS | Các hệ thống dịch vụ nhận ngữ cảnh lượt khám | Lịch dịch vụ chuyên biệt có khác lịch khám không; tiếp nhận lại xử lý thế nào |
| Lịch máy/phòng và nguồn lực hình ảnh | RIS trong cấu hình này | HIS yêu cầu giữ chỗ, đổi hoặc hủy; hiển thị lịch được xác nhận | Chỉ một nơi được quyết định cuối cùng về chỗ trống của cùng tài nguyên |
| Chỉ định dịch vụ và nội dung yêu cầu ban đầu | HIS theo phân quyền chuyên môn | LIS/RIS tiếp nhận, chấp thuận/từ chối và phản hồi tiến độ | Mức khóa là toàn phiếu hay từng dòng; khi nào không được sửa trực tiếp |
| Mẫu, mã mẫu, tiếp nhận mẫu và tiến độ xét nghiệm | LIS | HIS nhận trạng thái phục vụ điều phối | Mẫu không đạt, lấy lại mẫu, thực hiện một phần và chờ bổ sung được biểu diễn ra sao |
| Dữ liệu kết quả xét nghiệm và phiên bản đã phát hành | LIS theo quyền kiểm tra/phát hành | HIS hiển thị bản đã nhận, không tự sửa giá trị chuyên môn | Kết quả sơ bộ có được hiển thị không; ai nhận thông báo đính chính |
| Điều phối thực hiện hình ảnh, trạng thái đọc và báo cáo | RIS hoặc hệ thống báo cáo được chỉ định | HIS nhận tiến độ và báo cáo đã phát hành | Xác định rõ nơi sở hữu báo cáo nếu RIS và hệ thống đọc phim tách nhau |
| Đối tượng ảnh, định danh bộ ảnh và khả năng truy xuất | PACS | RIS/HIS dùng liên kết hoặc trình xem theo quyền | Lưu ảnh thành công không tự đồng nghĩa đã có báo cáo được duyệt |
| Đơn/yêu cầu thuốc có thẩm quyền | HIS hoặc hệ thống kê đơn được chọn | Nhà thuốc kiểm tra, tiếp nhận và phản hồi khả năng cấp | Thay đổi yêu cầu phải quay lại luồng có thẩm quyền, không sửa ngầm khi cấp |
| Lần cấp phát, số lượng đã giao, nhận trả và tồn kho | Hệ thống nhà thuốc/kho | HIS nhận sự kiện để cập nhật hồ sơ và công nợ | Cấp một phần, đổi lô, hủy xuất, nhận trả và đơn vị quy đổi |
| Giá áp dụng, khoản phải thu, thu/hoàn và phân bổ người trả | HIS hoặc hệ thống viện phí được chọn | LIS/RIS/nhà thuốc gửi dữ kiện thực hiện, không tự khẳng định đã thu/hoàn | Nguồn giá, hiệu lực giá, quy tắc bảo hiểm và thời điểm chốt |
| Kết quả đối chiếu/yêu cầu chi trả bảo hiểm | Bộ phận và hệ thống đối chiếu được giao | Các hệ thống dịch vụ cung cấp bằng chứng được phép chia sẻ | Phần dự kiến khác phần đã được bên chi trả xác nhận như thế nào |

Tài liệu [IHE ITI – Patient Identifier Cross-referencing (PIX)](https://profiles.ihe.net/ITI/TF/Volume1/ch-5.html) mô tả vai trò nguồn định danh và đối chiếu mã giữa các miền; profile không tự quy định thuật toán hay chính sách định danh của cơ sở. Ma trận ở trên là quyết định thiết kế cần chốt với cơ sở, không phải phân công bắt buộc do PIX áp đặt.

Không nên viết yêu cầu “đồng bộ hai chiều tất cả dữ liệu”. Với từng trường cần trả lời: ai tạo, ai sửa, ai duyệt, hệ thống nào phát sự kiện, bản sao nào được đọc, và khi xung đột thì giá trị nào có hiệu lực.

Ví dụ, HIS phát lệnh hủy chỉ định không có nghĩa HIS được tự đặt trạng thái mẫu của LIS thành “đã loại bỏ”. Ngược lại, LIS báo một dịch vụ hoàn thành không có nghĩa LIS được tự thay đổi phần tiền bảo hiểm chấp nhận chi trả.

## 4. Ranh giới vận hành của từng hệ thống

### 4.1. HIS: đầu mối hành trình, không phải nơi tự nhận mọi kết quả là hợp lệ

Trong mô hình này, HIS gắn hồ sơ chuẩn với lịch hẹn, lượt khám, chỉ định, kết quả được trả về và các khoản viện phí. Các câu hỏi chính là: người bệnh đã tiếp nhận chưa, chỉ định thuộc lượt nào, ai yêu cầu, đơn vị nào tiếp nhận, còn chờ bước nào và ai phải trả khoản nào.

HIS có thể có màn hình tổng hợp trạng thái nhưng phải thể hiện nguồn và thời điểm cập nhật. “Đang chờ phản hồi LIS” không nên hiển thị thành “chưa thực hiện” nếu không có bằng chứng. “Đã gửi yêu cầu hủy” không nên hiển thị thành “đã hủy thành công”.

Những việc HIS không tự quyết thay hệ thống chuyên biệt:

- Xác nhận mẫu đã đủ điều kiện xử lý hoặc tự sinh kết quả xét nghiệm cuối cùng.
- Coi một liên kết ảnh là bằng chứng báo cáo hình ảnh đã được phát hành.
- Coi yêu cầu cấp thuốc là bằng chứng đã giao thuốc hoặc đã trừ tồn kho.
- Coi ước tính quyền lợi bảo hiểm là số tiền bên bảo hiểm đã xác nhận thanh toán.

### 4.2. LIS: quản lý đường đi của mẫu và kết quả xét nghiệm

LIS tiếp nhận chỉ định đã được gửi đúng người bệnh, đúng dòng dịch vụ và đúng ngữ cảnh. LIS quản lý các bước theo quy trình của cơ sở, chẳng hạn chờ lấy mẫu, đã nhận mẫu, đang xử lý, chờ kiểm tra và đã phát hành kết quả.

BA cần làm rõ:

- Một chỉ định có thể sinh bao nhiêu mẫu; mẫu bổ sung có dùng lại mã chỉ định không?
- Từ chối mẫu có đóng chỉ định không, hay chỉ tạo yêu cầu thực hiện lại?
- Kết quả từng phần được gửi về theo từng thành phần hay chờ đủ cả nhóm?
- Ai được xem kết quả chưa phát hành và nơi nào được phép in/trả bản cuối?
- Khi đính chính, liên kết giữa bản cũ và bản mới được giữ thế nào?

Thông tin danh tính hiển thị trên nhãn mẫu phải theo nguồn định danh đã được thống nhất. Nếu phát hiện mâu thuẫn danh tính, đó là một ngoại lệ cần xác minh; không cho phép nhân viên tự sửa người bệnh trên kết quả chỉ để thông điệp đi qua.

### 4.3. RIS và PACS: điều phối, báo cáo và ảnh là ba lớp khác nhau

RIS thường tổ chức hàng đợi, đặt lịch tài nguyên, tiếp nhận thực hiện và quy trình lập/duyệt báo cáo hình ảnh. PACS quản lý lưu trữ, tìm kiếm và truy xuất ảnh cùng các đối tượng hình ảnh liên quan. Tùy sản phẩm, một số chức năng có thể nằm chung; khi phân tích vẫn phải chỉ ra nguồn chủ của từng loại dữ liệu.

Cần phân biệt:

1. **Yêu cầu đã được tiếp nhận:** đơn vị thực hiện đã nhận chỉ định.
2. **Đã thực hiện:** có sự kiện thực hiện theo quy trình RIS.
3. **Ảnh đã lưu và truy xuất được:** PACS xác nhận dữ liệu ảnh liên quan.
4. **Báo cáo đã phát hành:** người có quyền đã duyệt báo cáo trong nguồn chủ.

Chuẩn [DICOM PS3.4 – Storage Service Class, B.1](https://dicom.nema.org/medical/dicom/current/output/chtml/part04/chapter_B.html) mô tả việc lưu đối tượng; hỗ trợ Storage không mặc định đồng nghĩa hỗ trợ dịch vụ Query/Retrieve. Vì vậy cần kiểm chứng riêng việc ảnh được lưu và cách truy xuất theo khả năng triển khai.

Bốn điều này không luôn xảy ra đồng thời. Một báo cáo có thể chậm hơn ảnh; một bộ ảnh có thể phải bổ sung hoặc có lỗi liên kết. Không tự chuyển trạng thái “đã trả kết quả” chỉ vì PACS có một bộ ảnh cùng ngày.

RIS/PACS có thể dùng mã yêu cầu, mã lần thực hiện, accession number và Study Instance UID theo thiết kế tích hợp. Các mã này phục vụ những phạm vi khác nhau, không mặc định thay thế cho mã người bệnh hay mã lượt khám. Nếu liên kết sai người hoặc sai chỉ định, cần quy trình đối soát và sửa liên kết có phê duyệt; không âm thầm xóa bộ ảnh hoặc đổi lịch sử.

### 4.4. Hệ thống nhà thuốc: cấp phát và tồn kho không thay thế quyền kê đơn

Hệ thống nhà thuốc nhận đơn/yêu cầu hợp lệ, kiểm tra điều kiện nghiệp vụ và tạo các lần cấp phát. Hệ thống này biết đã giao mặt hàng nào, bao nhiêu, tại kho/quầy nào, lô nào nếu cần quản lý và tồn kho đã thay đổi ra sao.

Các ranh giới quan trọng:

- **Đơn thuốc** nêu yêu cầu có thẩm quyền; **phiếu cấp phát** ghi thực tế đã giao. Hai đối tượng có thể không cùng số lượng tại một thời điểm vì cấp một phần.
- **Đã giữ hàng** không có nghĩa **đã xuất kho**; **đã xuất kho** không tự chứng minh **đã giao cho người nhận** nếu quy trình có bước giao riêng.
- **Đã thu tiền** không có nghĩa **đã cấp**; **nhận trả vào kho** không có nghĩa **đã hoàn tiền**.
- Khi sản phẩm hoặc số lượng thực cấp cần thay đổi so với yêu cầu, phải đi theo luồng được cơ sở cho phép và có bằng chứng phê duyệt. Tích hợp không được tự lựa chọn thay thế.

Danh mục cần thống nhất mã yêu cầu, mã hàng thực cấp, đơn vị tính, hệ số quy đổi, quy cách và hiệu lực ánh xạ. Ví dụ giả lập: yêu cầu 20 đơn vị cơ sở, mặt hàng có 10 đơn vị/hộp, giao 2 hộp tương đương 20 đơn vị. Không được gửi số “2” về HIS mà thiếu đơn vị rồi ghi nhận là đã giao 2 đơn vị cơ sở. Quy tắc này là quản lý số lượng, không phải hướng dẫn sử dụng thuốc.

## 5. Một hành trình liên thông và các điểm xác nhận

Ví dụ người bệnh giả lập `PAT-1001` có lịch `APT-2001`, sau tiếp nhận phát sinh lượt `ENC-3001`. Trong lượt có dòng xét nghiệm `OL-L01`, dòng hình ảnh `OL-R01` và yêu cầu cấp phát `RX-7001`. Mỗi dòng có thể có nhịp xử lý khác nhau.

```mermaid
sequenceDiagram
    participant H as HIS
    participant L as LIS
    participant R as RIS
    participant P as PACS
    participant N as Nhà thuốc
    H->>L: Gửi dòng chỉ định OL-L01
    L-->>H: Đã tiếp nhận hoặc từ chối có lý do
    H->>R: Gửi dòng chỉ định OL-R01
    R-->>H: Đã tiếp nhận và xác nhận lịch tài nguyên
    R->>P: Liên kết lần thực hiện với dữ liệu ảnh
    P-->>R: Ảnh đã lưu và có thể truy xuất
    L-->>H: Kết quả đã phát hành, có phiên bản
    R-->>H: Báo cáo đã phát hành, có liên kết ảnh
    H->>N: Gửi yêu cầu cấp phát RX-7001
    N-->>H: Đã cấp một phần hoặc đủ, kèm số lượng thực cấp
```

Sơ đồ chỉ minh họa đường đi của thông tin. Nó không quy định thứ tự chuyên môn của một ca khám và không có nghĩa mọi dịch vụ đều phải trả tiền trước hay sau theo cùng cách.

Tại mỗi mũi tên cần tách ba mức:

- **Đã gửi:** hệ thống nguồn đã ghi nhận yêu cầu gửi.
- **Đã nhận về kỹ thuật:** bên đích nhận được thông điệp, chưa chắc đã chấp thuận nghiệp vụ.
- **Đã chấp thuận/thực hiện nghiệp vụ:** bên đích đã tạo hoặc chuyển trạng thái đối tượng tương ứng.

Chẳng hạn, một phản hồi “nhận thông điệp thành công” không đủ để cho thu ngân khẳng định dịch vụ đã được LIS chấp nhận. Phải biết phản hồi đó xác nhận mức nào.

### Điều kiện để kết thúc hành trình

Không nên định nghĩa “lượt khám hoàn tất” bằng một điều kiện duy nhất như đã thanh toán. Cơ sở cần có quy tắc riêng cho kết thúc chuyên môn, đóng tác nghiệp và chốt tài chính. Có thể đã hoàn thành dịch vụ nhưng còn chờ kết quả bảo hiểm; cũng có thể đã thu tiền nhưng còn chờ thực hiện. Khi cho phép đóng một phần, phải biết phần nào vẫn còn mở và ai chịu trách nhiệm theo dõi.

### Sản phẩm mẫu: bộ quy tắc nghiệm thu cho một hành trình đầu-cuối

**Bối cảnh và đầu vào.** Tiếp tục đúng các mã trong sơ đồ: ngày giả lập 10/03/2026, múi giờ `Asia/Ho_Chi_Minh`, HIS xác nhận lịch khám `APT-2001` của `PAT-1001` lúc 08:00; khi người bệnh đến mới tạo `ENC-3001`. Người có thẩm quyền tạo `ORD-4001` gồm `OL-L01` và `OL-R01`, cùng yêu cầu cấp phát `RX-7001`. Lịch phòng hình ảnh do RIS xác nhận riêng. Không mô tả nội dung chuyên môn; mọi dịch vụ và mặt hàng đều là giả lập.

Giả định riêng cho mẫu này: phân bổ dưới đây đã được duyệt, không có giảm trừ hay phí khác; đủ điều kiện tài chính khi người bệnh đã nộp phần mình và hai bên còn lại có căn cứ chấp thuận theo quy trình ca. Đây không phải quy tắc quyền lợi bảo hiểm thực tế.

| Đối tượng tính phí | Khoản phí | Người bệnh chịu | Bảo hiểm chịu | Bảo lãnh chịu |
|---|---:|---:|---:|---:|
| `OL-L01` | 200.000 | 100.000 | 100.000 | 0 |
| `OL-R01` | 600.000 | 150.000 | 350.000 | 100.000 |
| `RX-7001`: 10 đơn vị cơ sở của `ITEM-M`, 10.000 đồng/đơn vị | 100.000 | 100.000 | 0 | 0 |
| **Tổng, đồng** | **900.000** | **350.000** | **450.000** | **100.000** |

**Sản phẩm đầu ra: bảng quy tắc và bằng chứng chấp nhận.** Mỗi hàng là một điều kiện Given–When–Then đủ dùng để giao cho nhóm tích hợp và nghiệm thu nghiệp vụ, không phải định dạng thông điệp chuẩn.

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) và bằng chứng bắt buộc |
|---|---|---|---|
| AC-01 | Lịch khám đã xác nhận, chưa tiếp nhận | Nhân sự tiếp nhận xác thực đúng người và ghi nhận đến | HIS tạo một lượt `ENC-3001` liên kết `PAT-1001`, `APT-2001`; lịch không bị biến thành mã lượt |
| AC-02 | Chỉ định/yêu cầu hợp lệ, đúng quyền và có ánh xạ danh mục | HIS gửi tới LIS, RIS và nhà thuốc | Từng bên trả chấp thuận hoặc từ chối có lý do theo mã dòng/yêu cầu; nhận kỹ thuật chưa đủ để ghi đã chấp thuận |
| AC-03 | Phân bổ được duyệt như bảng, có căn cứ chấp thuận hai bên | Thu ngân nhận thành công 350.000 đồng, chứng từ `PAY-3001` | Viện phí ghi thực thu người bệnh 350.000; còn phải thu bảo hiểm 450.000, bảo lãnh 100.000; chỉ gửi trạng thái đủ điều kiện thực hiện, không gửi quyền sửa kết quả |
| AC-04 | LIS quản lý mẫu `SP-5001` của `OL-L01` | Người có quyền duyệt và phát hành `RES-5001-v1` lúc 10:20 | HIS gắn bản hiện hành vào đúng dòng và lượt, giữ nguồn LIS, phiên bản, thời điểm, mã sự kiện và xác nhận nhận; không chứa giá trị chuyên môn trong ca học tập |
| AC-05 | RIS đã tiếp nhận `OL-R01` và PACS xác nhận ảnh `STUDY-6001` truy xuất được theo quyền | RIS phát hành `REP-6001-v1` | HIS mới đánh dấu báo cáo đã phát hành; lưu tham chiếu báo cáo và bộ ảnh riêng, không lấy sự tồn tại của ảnh thay cho phê duyệt báo cáo |
| AC-06 | `RX-7001` yêu cầu 10 đơn vị cơ sở | Nhà thuốc xác nhận lần giao `DSP-7001` đủ 10 đơn vị, kèm giao dịch kho | HIS ghi tổng thực cấp 10; phát lại cùng lần cấp không tăng thành 20, kể cả khi mã thông điệp lần sau khác |
| AC-07 | Các dòng đã kết thúc tác nghiệp, kết quả được trả cho người có quyền; đối chiếu chấp nhận đúng phân bổ | Kênh thu xác nhận thêm 450.000 từ bảo hiểm và 100.000 từ bảo lãnh | Viện phí có các chứng từ tương ứng, tổng thực thu 900.000, không còn phải thu/chờ hoàn; người phụ trách kiểm tra lệch và đóng tài chính theo quy trình ca |

**Trạng thái đích để đối soát.** Hồ sơ `PAT-1001` vẫn là một hồ sơ; `ENC-3001` là một lượt riêng. HIS giữ hai dòng chỉ định, hai tham chiếu kết quả/báo cáo và một yêu cầu cấp phát; LIS giữ mẫu và bản phát hành; RIS giữ tiến độ/báo cáo; PACS giữ bộ ảnh; nhà thuốc giữ lần giao và giao dịch kho. Khoản phí 900.000 cân bằng với nghĩa vụ 350.000 + 450.000 + 100.000; chỉ ở cuối nhánh chính mới có đủ chứng từ thực thu 900.000. Nhật ký các quyết định và đối chiếu không bị xóa khi đóng lượt.

**Vì sao chọn thiết kế này?**

1. Tách chủ sở hữu báo cáo và ảnh để sự kiện PACS lưu ảnh không tự cấp quyền phát hành kết quả cho HIS; mỗi bằng chứng có đúng nguồn xác nhận.
2. Giữ cả mã sự kiện lẫn mã đối tượng nghiệp vụ để phân biệt phát lại với lần cấp mới; tránh trừ kho hay cộng số lượng hai lần khi mất phản hồi.
3. Tách nghĩa vụ từng bên với tiền thực thu để 450.000 đồng được bảo hiểm chấp nhận không bị báo là đã nhận tiền trước AC-07.
4. Phân quyền theo thao tác và phạm vi: thu ngân xem đủ trạng thái phục vụ viện phí, người được giao duyệt kết quả mới phát hành; tài khoản tích hợp không thừa hưởng quyền quản trị.

**Nhánh ngoại lệ kiểm chứng.** Tại AC-05, nếu PACS có ảnh nhưng RIS chưa duyệt báo cáo thì HIS ghi “ảnh sẵn sàng, báo cáo chưa phát hành”, không ghi “đã trả kết quả cuối cùng”. Tạo vụ việc `EX-M01` gắn `OL-R01`, nguồn RIS, thời điểm, người phụ trách và hạn xử lý theo thỏa thuận; chỉ đóng khi nhận bản phát hành hoặc quyết định ngoại lệ hợp lệ. Không tự hủy dịch vụ, hoàn tiền hay thu thêm vì báo cáo đang chờ. Nếu báo cáo đã phát hành ở RIS nhưng HIS mất phản hồi, tra cứu cùng mã/phiên bản trước khi gửi lại; không tạo chỉ định thứ hai.

## 6. Hợp đồng dữ liệu tại điểm giao

### 6.1. Bộ thông tin tối thiểu cần thống nhất

| Nhóm dữ liệu | Nội dung cần có hoặc có quy tắc tra cứu | Nguy cơ nếu thiếu |
|---|---|---|
| Định danh và phạm vi | Mã người bệnh chuẩn, cơ sở quản lý, mã cục bộ và ánh xạ nếu có | Gán nhầm người khi hai cơ sở dùng cùng một mã ngắn |
| Ngữ cảnh | Mã lượt khám, mã chỉ định, mã dòng chỉ định, nguồn gửi | Không phân biệt hai yêu cầu giống nhau trong cùng ngày |
| Nội dung dịch vụ | Mã dịch vụ đã ánh xạ, phiên bản danh mục/hiệu lực, đơn vị thực hiện | Đúng mã nhưng sai ý nghĩa sau đổi danh mục |
| Điều khiển trạng thái | Loại yêu cầu/sự kiện, trạng thái trước-sau, phiên bản đối tượng | Sự kiện đến muộn ghi đè trạng thái mới |
| Dấu thời gian | Thời điểm phát sinh nghiệp vụ, thời điểm gửi/nhận, múi giờ | Xếp sai thứ tự thực hiện hoặc đối soát nhầm ngày |
| Truy vết | Mã sự kiện duy nhất, mã liên kết chuỗi xử lý, người/hệ thống thực hiện | Không biết lần gửi lại có phải nghiệp vụ mới hay không |
| Đầu ra chuyên biệt | Mã mẫu, mã lần thực hiện/bộ ảnh, mã kết quả và phiên bản, mã lần cấp phát | Không nối được bằng chứng thực hiện với chỉ định |
| Tài chính khi cần | Mã khoản phải thu, trạng thái được phép thực hiện hoặc tham chiếu kiểm tra | Nhầm điều kiện thanh toán với kết quả thanh toán thực tế |

Chỉ truyền những trường bên nhận cần cho mục đích được giao. LIS cần đủ thông tin phục vụ xét nghiệm và kiểm tra danh tính theo quy trình, không mặc định cần toàn bộ lịch sử viện phí. Thu ngân cần mã dịch vụ và tình trạng tài chính, không mặc định cần xem mọi giá trị kết quả.

Ví dụ sau là **thông điệp nghiệp vụ minh họa**, không phải cấu trúc HL7, FHIR hay DICOM có thể đưa thẳng vào hệ thống:

```json
{
  "eventId": "EVT-LIS-00981",
  "eventType": "ResultReleased",
  "sourceSystem": "LIS-DEMO",
  "patientId": "PAT-1001",
  "encounterId": "ENC-3001",
  "orderId": "ORD-4001",
  "orderLineId": "OL-L01",
  "resultId": "RES-5001",
  "resultVersion": 1,
  "status": "released",
  "occurredAt": "2026-03-10T10:20:00+07:00",
  "correlationId": "FLOW-3001-L01"
}
```

Đối chiếu [FHIR R4 – ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html) và [FHIR R4 – DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html) để thấy yêu cầu và báo cáo là các tài nguyên riêng có liên kết. [FHIR R4 – MedicationDispense](https://hl7.org/fhir/R4/medicationdispense.html) giúp tra cứu lần cấp phát và liên kết yêu cầu cho phép cấp, không dùng một tài nguyên duy nhất cho yêu cầu và thực cấp.

Nếu chọn HL7, FHIR, DICOM hoặc một giao diện riêng, đặc tả phải ghi rõ phiên bản, hồ sơ triển khai và ý nghĩa từng trạng thái thực sự dùng. Tên tiêu chuẩn không tự giải quyết được việc ai duyệt kết quả, ai có quyền hủy hay ai chịu phần tiền chưa được bảo hiểm chấp nhận.

### 6.2. Ba nguyên tắc chống sai lệch

**Một sự kiện nghiệp vụ không được nhân đôi vì gửi lại.** Cùng `eventId` được gửi lại sau mất kết nối chỉ được ghi nhận một lần về hiệu lực nghiệp vụ. Với cấp phát, ngoài mã sự kiện còn cần mã lần cấp phát để nhận ra hai thông điệp khác nhau cùng nói về một lần giao. Hai chỉ định thật sự khác nhau không được gộp chỉ vì cùng người và cùng loại dịch vụ.

**Thông điệp đến muộn không được tự kéo trạng thái lùi.** Nếu HIS đã nhận kết quả `v2`, một bản `v1` đến muộn phải được nhận diện là cũ. Có thể lưu dấu nhận và phục vụ truy vết nhưng không đưa `v1` trở lại thành bản hiện hành. Nếu thiếu một bước trung gian, quy trình cần chờ, tra cứu hoặc đưa vào hàng ngoại lệ thay vì đoán.

**Mất phản hồi không có nghĩa thất bại nghiệp vụ.** Khi HIS chưa nhận xác nhận cấp phát, nhà thuốc có thể đã hoàn tất giao. Phải tra cứu theo mã yêu cầu/lần cấp phát trước khi cho làm lại. Quy tắc tương tự áp dụng với chỉ định, thanh toán và hoàn tiền.

Không cần mọi hệ thống cập nhật trong cùng một thời điểm tuyệt đối. Cần xác định độ trễ chấp nhận được, màn hình cảnh báo dữ liệu chưa cập nhật và người xử lý khi quá hạn.

## 7. Bốn chiều trạng thái phải quản lý độc lập

Một dòng dịch vụ có thể đồng thời có các trạng thái sau:

| Chiều | Chuỗi trạng thái minh họa | Nguồn quyết định |
|---|---|---|
| Yêu cầu | Nháp → đã gửi → đã chấp thuận; hoặc từ chối/yêu cầu hủy/đã hủy | HIS giữ yêu cầu; bên thực hiện xác nhận phần thuộc quyền của mình |
| Thực hiện | Chờ thực hiện → đang thực hiện → hoàn tất; có thể có giữ/chờ bổ sung | LIS, RIS hoặc nhà thuốc theo loại dịch vụ |
| Kết quả | Chưa có → sơ bộ → đã phát hành → được thay thế bởi bản đính chính | Hệ thống tạo và phát hành kết quả theo phân quyền |
| Tài chính | Chưa lập khoản phải thu → phải thu → đã thu; có thể điều chỉnh/chờ hoàn/đã hoàn | Hệ thống viện phí và người có quyền tài chính |

Tên trạng thái là ví dụ, phải điều chỉnh theo quy trình cơ sở. Điều quan trọng là không gom tất cả vào một trường `status` không rõ nghĩa.

Một số tổ hợp hợp lệ:

- Chưa thực hiện nhưng đã thu tiền, nếu cơ sở áp dụng thu trước.
- Đã thực hiện nhưng chưa phát hành kết quả.
- Đã phát hành kết quả nhưng phần bảo hiểm vẫn đang đối chiếu.
- Đã chấp thuận hủy nghiệp vụ nhưng tiền hoàn vẫn đang chờ xử lý.

Một số tổ hợp cần cảnh báo:

- “Đã hủy hoàn tất” nhưng bên thực hiện vẫn đang chạy dịch vụ.
- “Đã cấp đủ” nhưng tổng số lượng các lần cấp hợp lệ nhỏ hơn số lượng được phép cấp.
- “Đã trả kết quả hiện hành” nhưng HIS đang hiển thị bản cũ đã bị thay thế.
- “Đã hoàn tiền” nhưng không có chứng từ hoàn thành công hoặc bằng chứng chi tiền được cơ sở chấp nhận.

Phân tích phải quy định cả **chuyển trạng thái được phép** và **bằng chứng cho phép chuyển**. Không thể chỉ vẽ sơ đồ rồi để mỗi hệ thống tự suy luận.

## 8. Xử lý các điểm gãy giữa hệ thống

| Tình huống | Cách xử lý nghiệp vụ đúng ranh giới | Không nên làm |
|---|---|---|
| HIS có chỉ định, LIS không thấy | Kiểm tra mã chỉ định/dòng, trạng thái gửi, ánh xạ; tra cứu bên đích trước khi gửi lại | Tạo một chỉ định mới chỉ để vượt lỗi kết nối |
| LIS đã nhận nhưng HIS báo đang chờ | Đối soát phản hồi theo định danh, cập nhật bản sao và ghi nhận độ trễ | Cho người dùng bấm “đã nhận” mà không có xác nhận từ LIS |
| RIS đã thực hiện, PACS chưa truy xuất được ảnh | Tạo ngoại lệ liên kết/lưu trữ, nêu rõ đã thực hiện nhưng ảnh chưa sẵn sàng | Hủy chỉ định hoặc thu lại tiền chỉ vì chưa thấy ảnh |
| Có ảnh nhưng chưa có báo cáo được duyệt | Hiển thị hai trạng thái riêng, chỉ trả nội dung theo chính sách quyền và phát hành | Tự gắn “kết quả cuối cùng” cho toàn bộ dịch vụ |
| Nhà thuốc cấp một phần | Ghi từng lần cấp, phần còn lại và lý do; điều chỉnh công nợ theo quy tắc đã chọn | Đóng đơn “đã cấp đủ” vì đã có một phiếu xuất |
| Nhận trả hàng nhưng hoàn tiền lỗi | Giữ giao dịch nhận trả hợp lệ, mở khoản chờ hoàn có chủ xử lý | Nhập hàng lại lần nữa để thử hoàn tiền lần nữa |
| Hủy và bắt đầu thực hiện xảy ra gần nhau | Bên sở hữu thực hiện xác nhận có thể hủy hay không theo phiên bản/trạng thái hiện hành | Lấy thời điểm bấm nút ở HIS làm bằng chứng chắc chắn đã hủy |
| Mã người bệnh chưa ánh xạ | Đưa vào hàng cần xác minh; bảo toàn thông điệp và hạn chế hiển thị sai người | Tự ghép theo tên hoặc số điện thoại trùng |
| Sự kiện kết quả đính chính đến nhưng bản đầu chưa đến | Tra cứu đủ chuỗi phiên bản hoặc xử lý ngoại lệ có kiểm soát, không tự làm mất bản hiện hành | Bỏ bản đính chính vì không tìm thấy bản đầu trong HIS |

Một hàng ngoại lệ nên có mã vụ việc, đối tượng liên quan, trạng thái ở từng hệ thống, thời điểm, mức ảnh hưởng, người phụ trách và hạn xử lý theo thỏa thuận vận hành. “Tích hợp lỗi” là mô tả kỹ thuật quá rộng để giao trách nhiệm.

Đối soát định kỳ có thể so sánh:

- Chỉ định HIS đã gửi với chỉ định được LIS/RIS/nhà thuốc chấp thuận.
- Dịch vụ đã hoàn tất với kết quả/báo cáo và khoản phí tương ứng.
- Các lần cấp phát, nhận trả với biến động kho và khoản phải thu/hoàn.
- Kết quả hiện hành ở nguồn chủ với phiên bản đang hiển thị trên HIS.
- Tổng khoản phải thu với tổng phân bổ cho từng bên, số đã thu và số còn phải xử lý.

Đối soát không chỉ so tổng số lượng. Hai hệ thống có cùng tổng 100 dịch vụ vẫn có thể gán sai hai người bệnh. Phải so theo định danh và trạng thái của từng đối tượng, sau đó mới tổng hợp.

## 9. Phân quyền: xem, sửa, duyệt và chuyển tiếp là các quyền khác nhau

Bảng dưới là thiết kế quyền minh họa, không phải quy định pháp lý mặc định. Phạm vi thực tế phải được cơ sở phê duyệt theo vai trò, đơn vị, quan hệ phục vụ và mục đích truy cập.

| Vai trò | Được làm trong phạm vi được giao | Không mặc định được làm |
|---|---|---|
| Tiếp nhận | Tra cứu định danh, tạo lịch/lượt khám, đề xuất xử lý hồ sơ trùng | Duyệt gộp mọi hồ sơ, sửa kết quả, xem toàn bộ thông tin nhạy cảm |
| Nhân sự chuyên môn có thẩm quyền | Tạo/điều chỉnh chỉ định và xem thông tin cần cho lượt đang phụ trách | Sửa tồn kho hay tự xác nhận hoàn tiền |
| Nhân sự LIS/RIS được phân công | Cập nhật quy trình, nhập/kiểm tra/phát hành kết quả theo cấp quyền | Sửa người trả tiền hoặc xóa lịch sử chỉ định ở HIS |
| Nhân sự nhà thuốc | Tiếp nhận yêu cầu, ghi nhận cấp/nhận trả và giao dịch kho theo quyền | Tự đổi nội dung yêu cầu chuyên môn hoặc duyệt quyền lợi bảo hiểm |
| Thu ngân/kế toán viện phí | Quản lý khoản phải thu, thu/hoàn/điều chỉnh theo hạn mức và phê duyệt | Sửa báo cáo kết quả hay tự đánh dấu đã thực hiện dịch vụ |
| Nhân sự bảo hiểm | Xem dữ kiện cần đối chiếu, ghi nhận phần dự kiến/được chấp nhận/từ chối | Phát hành kết quả xét nghiệm hoặc truy cập mọi dữ liệu không liên quan |
| Người quản lý định danh | Xác minh, phê duyệt gộp/điều chỉnh liên kết theo phân quyền | Xóa bằng chứng cũ hoặc tự sửa nội dung kết quả đã ký |
| Tài khoản tích hợp | Đọc/ghi đúng loại thông điệp và phạm vi nguồn được cấp | Dùng chung tài khoản quản trị, truy cập tương tác như người dùng toàn quyền |
| Người bệnh/người được ủy quyền | Xem thông tin được phép công bố sau xác thực và kiểm tra ủy quyền | Xem kết quả chưa phát hành hoặc hồ sơ người khác qua mã trên đường dẫn |

Liên kết từ HIS sang trình xem PACS không được coi là cách bỏ qua phân quyền. Bên mở ảnh vẫn cần kiểm tra người truy cập, hồ sơ được phép xem và thời hạn truy cập theo thiết kế. Tương tự, tải bản PDF kết quả là một hành vi truy cập cần kiểm soát, không chỉ là đọc màn hình.

Nhật ký tối thiểu cho thay đổi quan trọng gồm: ai hoặc hệ thống nào làm, làm trên đối tượng nào, trước-sau ra sao, lý do, thời điểm phát sinh, thời điểm ghi nhận, người phê duyệt nếu cần và mã liên kết giữa các hệ thống. Việc xem, xuất hoặc chia sẻ dữ liệu nhạy cảm cũng cần được ghi nhận theo chính sách cơ sở. Quyền sửa dữ liệu không bao gồm quyền xóa dấu vết của lần sửa.

Tham khảo [FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html) cho nhật ký an ninh, các bên tham gia và đối tượng chịu tác động. Nhật ký có thể xuất hiện ở nhiều hệ thống cho cùng sự kiện; đó không tự chứng minh thực hiện nghiệp vụ trùng. Hồ sơ phê duyệt và lịch sử nội dung vẫn cần được đặc tả riêng, không bị thay thế bằng một bản ghi AuditEvent.

Nếu có truy cập khẩn cấp, phải thiết kế riêng điều kiện kích hoạt, phạm vi, lý do bắt buộc và hậu kiểm; không biến quyền “khẩn cấp” thành quyền xem tất cả thường trực.

## 10. Viện phí và phần từng bên chịu

### 10.1. Phân biệt bốn con số

Đối với từng dòng dịch vụ cần phân biệt:

1. **Giá/khoản phí có hiệu lực:** số tiền được xác định theo chính sách giá và thời điểm áp dụng.
2. **Phần dự kiến của từng bên:** ước tính trước khi hoàn tất đối chiếu.
3. **Phần nghĩa vụ đã được xác nhận:** căn cứ để xác lập phải thu theo thỏa thuận/quy trình được duyệt.
4. **Số thực thu hoặc thực hoàn:** giao dịch tiền đã được xác nhận, không phải chỉ là dự kiến.

Phần bảo hiểm, người bệnh và đơn vị bảo lãnh không được tính trùng. Không phải mọi cơ sở đều có cả ba bên. Nếu có giảm trừ, miễn giảm hay khoản cơ sở tự chịu, cũng phải ghi thành phần riêng thay vì đẩy ngầm sang người bệnh.

Trong một ví dụ đơn giản, sau các điều chỉnh được duyệt:

```text
Khoản phải thu có hiệu lực
= Phần người bệnh chịu
+ Phần bảo hiểm chịu
+ Phần đơn vị bảo lãnh chịu
+ Phần bên chi trả khác chịu (nếu có)
```

Các khoản giảm trừ đã được xử lý trước khi xác định khoản phải thu trong ví dụ này. Nếu mô hình kế toán tách khoản cơ sở chịu như một cấu phần riêng, đặc tả phải thể hiện riêng và kiểm tra cân bằng theo mô hình đó.

### 10.2. Ví dụ phân bổ giả lập, không phải quy tắc bảo hiểm thực tế

Dịch vụ `SVC-X` có khoản phí 600.000 đồng. Theo giả định được duyệt riêng cho ca học tập:

| Bên chịu | Số tiền |
|---|---:|
| Bảo hiểm | 350.000 đồng |
| Đơn vị bảo lãnh | 100.000 đồng |
| Người bệnh | 150.000 đồng |
| Tổng | 600.000 đồng |

HIS/viện phí quản lý phân bổ này. LIS hoặc RIS chỉ cung cấp bằng chứng về dịch vụ được chấp thuận, đã thực hiện hay được hủy; không tự chia lại 600.000 đồng.

Nếu sau đối chiếu, bảo hiểm chỉ chấp nhận 300.000 đồng, có một khoản chênh 50.000 đồng cần xử lý. **Không tự kết luận người bệnh phải trả thêm 50.000 đồng.** Phải áp dụng hợp đồng, lý do từ chối, quy tắc cơ sở và phê duyệt để xác định ai chịu. Nếu quyết định được duyệt là cơ sở chịu, phân bổ cuối sẽ là bảo hiểm 300.000, bảo lãnh 100.000, người bệnh 150.000 và cơ sở chịu 50.000. Khi đó cần ghi nhận đúng khoản giảm trừ/chi phí do cơ sở chịu theo mô hình tài chính đã chọn, chứ không giữ nguyên phải thu 600.000 đồng rồi coi đã thu đủ từ ba bên.

BA phải hỏi rõ thời điểm cập nhật số dự kiến sang số xác nhận, bằng chứng xác nhận, người phê duyệt chênh lệch và cách thông báo cho người liên quan. Không nên dùng một trường “có bảo hiểm” để suy ra toàn bộ nghĩa vụ thanh toán.

### 10.3. Khi nào được phép thực hiện và khi nào được phép hoàn?

Điều kiện tài chính cho phép thực hiện có thể là đã thu đủ, đã có bảo lãnh hoặc một ngoại lệ được phê duyệt. Không mặc định mọi dịch vụ đều bị chặn nếu chưa thu tiền. Hệ thống thực hiện chỉ cần nhận điều kiện có hiệu lực và phạm vi của nó, không tự phán quyết quyền lợi.

Hoàn tiền phải dựa trên khoản thực thu, khoản điều chỉnh được duyệt và bên đã trả. Nếu người bệnh chỉ trả 150.000 đồng trong ví dụ trên thì không thể hoàn cho người bệnh 600.000 đồng. Phần chưa thu từ bảo hiểm/đơn vị bảo lãnh có thể cần giảm khoản phải thu, hủy yêu cầu chi trả hoặc điều chỉnh hồ sơ đối chiếu; đó không phải chi tiền mặt cho người bệnh.

## 11. Những quyết định cần chốt trong đặc tả ranh giới

Một đặc tả có thể dùng để nghiệm thu không chỉ liệt kê tên hệ thống. Nó cần chốt được các quyết định sau cho từng điểm giao:

| Quyết định | Đầu ra cần có |
|---|---|
| Ai sở hữu dữ liệu nào? | Ma trận nguồn chủ theo trường/đối tượng và người phê duyệt nghiệp vụ |
| Khóa nào nối được cả hành trình? | Bảng mã chuẩn, mã cục bộ, phạm vi duy nhất và quy tắc ánh xạ |
| Hệ thống nhận được quyền làm gì? | Phân biệt nhận kỹ thuật, chấp thuận nghiệp vụ và bằng chứng thực hiện |
| Khi nào một yêu cầu không còn được sửa/hủy trực tiếp? | Điều kiện theo trạng thái, phiên bản và thẩm quyền; nhánh ngoại lệ |
| Kết quả nào được hiển thị/trả? | Chính sách sơ bộ/cuối cùng/đính chính, phiên bản hiện hành và lịch sử |
| Ai chịu tiền và số nào là dự kiến? | Phân bổ từng bên, căn cứ, trạng thái xác nhận và xử lý chênh lệch |
| Ai được xem, sửa, duyệt, xuất dữ liệu? | Quyền theo vai trò/phạm vi và yêu cầu nhật ký |
| Khi kết nối lỗi hoặc gửi lặp thì sao? | Quy tắc tra cứu, gửi lại, chống trùng, giới hạn thời gian và chủ xử lý |
| Ai vận hành đối soát? | Báo cáo lệch theo từng đối tượng, tần suất, trách nhiệm và tiêu chí đóng |

Có thể nghiệm thu bằng các mệnh đề cụ thể:

- Khi hai yêu cầu trùng một tài nguyên không cho chồng lấn, chỉ nguồn chủ lịch được xác nhận lịch thành công và không sinh hai chỗ trùng.
- Khi gộp hồ sơ đã được duyệt, mã cũ vẫn truy vết được; không làm mất lượt khám, chỉ định, mẫu, kết quả hoặc ảnh.
- Khi yêu cầu hủy chưa được bên thực hiện chấp nhận, HIS không hiển thị “đã hủy” và không tự hoàn theo điều kiện chỉ dành cho hủy thành công.
- Khi hoàn tiền chưa có xác nhận, khoản chờ hoàn vẫn hiển thị cùng người phụ trách, không bị xóa vì dịch vụ đã kết thúc.
- Khi một kết quả đính chính được phát hành, bản cũ không còn là bản hiện hành, bản mới đến được nơi được phép nhận và dấu vết các phiên bản còn nguyên.
- Khi gửi lặp sự kiện cấp phát hoặc thu/hoàn, số lượng và tiền không tăng thêm do trùng thông điệp.
- Khi dùng liên kết PACS hoặc tải kết quả, người truy cập vẫn bị kiểm tra quyền trên đúng hồ sơ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể: Sai → Đúng |
|---|---|---|
| Đặc tả “đồng bộ hai chiều mọi trường” vì HIS là màn hình trung tâm | Nhầm nơi tổng hợp với nguồn quyết định; hai bên có thể ghi đè danh tính, kết quả hoặc phần phải thu của nhau | Sai: HIS sửa bản kết quả sao chép → Đúng: LIS phát hành bản điều chỉnh, HIS nhận bản có phiên bản; lập nguồn chủ đến từng nhóm trường |
| Thấy phản hồi nhận thông điệp rồi hiển thị dịch vụ đã chấp thuận | Gộp xác nhận kỹ thuật với chấp thuận nghiệp vụ; dịch vụ bị từ chối nhưng người bệnh vẫn được đưa vào hàng thực hiện | Sai: nhận kỹ thuật = nhận chỉ định → Đúng: giữ “đã chuyển, chờ chấp thuận” đến khi có mã dòng, trạng thái và lý do phản hồi từ bên thực hiện |
| Gộp hồ sơ người bệnh kéo theo gộp lượt, mẫu hoặc xóa mã cũ | Hiểu sai phạm vi gộp định danh; mất dấu lịch sử và có thể gán sai kết quả | Sai: xóa `ENC-909` khi gộp `PAT-909` → Đúng: giữ lượt và bằng chứng gốc, ánh xạ về mã chuẩn, theo dõi xác nhận từng bên và quyền tra cứu |
| Gắn “đã trả kết quả” ngay khi PACS có ảnh | Nhầm bằng chứng lưu ảnh với phê duyệt báo cáo; HIS công bố một kết quả chưa phát hành | Sai: có Study = báo cáo cuối → Đúng: tách trạng thái thực hiện, truy xuất ảnh và phát hành báo cáo, chỉ trả nội dung được phép |
| Hoàn toàn bộ giá niêm yết cho người bệnh sau khi bấm hủy | Bỏ qua phần bên khác chịu và thực thu; có thể hoàn vượt 150.000 đã thu, hoặc hoàn khi RIS chưa chấp nhận hủy | Sai: hủy `OL-C01` thì hoàn 600.000 → Đúng: chờ RIS xác nhận, duyệt điều chỉnh, hoàn 150.000 liên kết `PAY-C01`; giảm phần chưa thu 350.000/100.000, giữ nguyên phiếu cũ |
| Bản kết quả nhận sau cùng luôn đè bản trước, hoặc xóa v1 khi có v2 | Dùng thứ tự nhận thay cho thứ tự phiên bản; v1 đến muộn trở thành hiện hành, không chứng minh được lần đính chính | Sai: “nhận sau là mới hơn” → Đúng: kiểm tra nguồn, định danh kết quả và quan hệ phiên bản; giữ v2 hiện hành, v1 bị thay thế cùng nhật ký và theo dõi thông báo |
| Cấp tài khoản tích hợp quyền quản trị, hoặc cho thu ngân toàn quyền đọc kết quả | Gộp quyền trao đổi máy với quyền nghiệp vụ; lộ dữ liệu hoặc sửa vượt trách nhiệm | Sai: có đường dẫn PACS là xem được mọi hồ sơ → Đúng: giới hạn loại thông điệp và phạm vi hồ sơ, kiểm tra quyền khi mở/tải, từ chối sửa kết quả đối với thu ngân và lưu dấu truy cập theo chính sách |

## Bài thực hành

Năm bài sau **độc lập**, không cộng dồn lịch, số tiền hay biến động kho giữa các bài. Thứ tự đi từ xác định nguồn chủ lịch, xử lý liên kết định danh, ngoại lệ hủy/hoàn, phiên bản kết quả đến thiết kế đối soát cấp phát–viện phí. Mỗi bài có dữ kiện riêng, đầu ra cụ thể và đáp án ẩn.

### Bài 1. Đặt trùng lịch giữa HIS và RIS

**Dữ kiện**

- Tài nguyên `ROOM-R1` chỉ nhận một lịch 20 phút tại một thời điểm, không cho phép lịch chồng lấn.
- RIS là nguồn chủ lịch của tài nguyên này.
- Ngày giả lập 15/04/2026, múi giờ `Asia/Ho_Chi_Minh`, có lịch `APT-R01` của `PAT-A`, từ 09:00 đến 09:20, đã được xác nhận.
- HIS gửi yêu cầu `REQ-R02` của `PAT-B`, cùng tài nguyên, từ 09:10 đến 09:30. Màn hình HIS đang hiển thị dữ liệu chỗ trống cũ.
- Khoảng đặt được hiểu là có đầu, không gồm cuối: `[bắt đầu, kết thúc)`. Không có thời gian đệm trong ca này.

**Yêu cầu**

Lập bảng ba cột: nguồn quyết định, kết quả xác nhận và thông báo trên HIS cho yêu cầu trên. Nêu cách xử lý thông điệp xác nhận gửi lại và kiểm tra biên lịch bắt đầu 09:20.

<details>
<summary>Đáp án gợi ý Bài 1</summary>

| Nguồn quyết định | Kết quả xác nhận | Thông báo/hiệu lực trên HIS |
|---|---|---|
| RIS với lịch đã có `APT-R01` | 09:00–09:20 vẫn là lịch hợp lệ | Không thay đổi lịch cũ vì yêu cầu mới |
| RIS với `REQ-R02` | Từ chối chồng lấn 09:10–09:20 | Chưa có lịch được xác nhận cho yêu cầu mới; chọn khung khác |
| RIS nếu thử lịch mới bắt đầu 09:20 | Có thể nhận nếu khung mới còn trống và không có xung đột khác | Chỉ báo thành công sau xác nhận mới; không tự đổi yêu cầu đang bị từ chối |
| RIS với phản hồi bị gửi lại | Vẫn là kết quả của cùng yêu cầu, không phải đặt mới | Lưu dấu nhận lại, không tạo lịch thứ hai |


RIS phải từ chối xác nhận `REQ-R02` vì chồng lấn 09:10–09:20. HIS giữ trạng thái yêu cầu không được xác nhận, hiển thị lý do và cho chọn khung khác; không tự ghi lịch thành công theo dữ liệu chỗ trống cũ. Nếu hai yêu cầu cùng tranh một chỗ còn trống, nguồn chủ phải kiểm tra và giữ/ghi nhận chỗ theo một bước có kiểm soát, không chỉ kiểm tra trên hai màn hình riêng.

Một lịch bắt đầu 09:20 có thể hợp lệ theo giả định không có đệm. Đây không phải quy tắc dùng cho mọi cơ sở. Nếu RIS đã nhận yêu cầu rồi phản hồi bị mất, HIS tra cứu bằng mã yêu cầu trước khi tạo lại; phản hồi trùng không tạo hai lịch. Lịch hẹn khám tổng quát và lịch tài nguyên RIS vẫn là hai đối tượng liên kết, không biến thành một mã duy nhất.

</details>

### Bài 2. Gộp hồ sơ trùng nhưng không gộp các lượt khám

**Dữ kiện**

- `PAT-101` có lượt `ENC-101`, chỉ định `OL-101`, mẫu `SP-101` và kết quả `RES-101-v1` trong LIS.
- `PAT-909` có lượt `ENC-909`, chỉ định `OL-909` và bộ ảnh `STUDY-909` trong RIS/PACS.
- Bộ phận định danh đã xác minh theo quy trình cơ sở rằng hai hồ sơ là của cùng một người; người có quyền phê duyệt chọn `PAT-101` làm mã chuẩn.
- LIS/RIS/PACS có thể vẫn phải giữ định danh gốc trên các đối tượng lịch sử vì yêu cầu truy vết hoặc giới hạn sản phẩm.

**Yêu cầu**

Lập bảng ánh xạ mã trước–sau, liệt kê đối tượng giữ nguyên và bảng theo dõi xác nhận từng hệ thống. Nêu cách HIS biết gộp đã có hiệu lực, cùng nhánh khi chưa xác minh hoặc phát hiện gộp sai.

<details>
<summary>Đáp án gợi ý Bài 2</summary>

| Mã/đối tượng trước gộp | Liên kết sau gộp | Bằng chứng phải giữ |
|---|---|---|
| `PAT-101` | Mã chuẩn vẫn là `PAT-101` | Quyết định chọn mã chuẩn |
| `PAT-909` | Mã cũ ánh xạ tới `PAT-101`, không dùng để tạo một người độc lập mới | Mã gốc, giao dịch gộp, người duyệt, lý do/thời điểm |
| `ENC-101`, `ENC-909`; `OL-101`, `OL-909` | Giữ riêng từng mã; tra cứu người bệnh qua ánh xạ đã duyệt | Liên kết chỉ định với đúng lượt gốc |
| `SP-101`, `RES-101-v1`, `STUDY-909` | Giữ đối tượng, định danh gốc và quan hệ nguồn; tra cứu qua mã chuẩn theo cơ chế bên nhận | Chuỗi mẫu–chỉ định–kết quả hoặc bộ ảnh, nhật ký liên kết |

Bảng theo dõi phải có một dòng cho mỗi bên `LIS`, `RIS`, `PACS`: mã giao dịch gộp, trạng thái chờ/đã xác nhận/lỗi, thời điểm phản hồi và vụ việc xử lý lỗi. Đề chưa cung cấp phản hồi thực tế nên chưa đánh dấu bên nào đã xong; không được suy ra cả ba đã cập nhật chỉ từ quyết định gộp ở HIS.


HIS/dịch vụ định danh phát sự kiện gộp có mã giao dịch, mã bị gộp, mã chuẩn, người duyệt, lý do và thời điểm. Các bên cập nhật quan hệ tra cứu/ánh xạ theo cơ chế được hỗ trợ; HIS theo dõi xác nhận từng bên. Nếu chưa đồng bộ xong, hiển thị trạng thái đang xử lý và đưa bên lỗi vào đối soát, không tuyên bố đã hoàn tất toàn hệ thống.

`ENC-101` và `ENC-909` vẫn là hai lượt; `OL-101` và `OL-909` vẫn là hai chỉ định; mẫu, kết quả và bộ ảnh không bị xóa hay hợp nhất chỉ vì người bệnh có một mã chuẩn. Người được phép xem có thể tìm thấy lịch sử qua mã chuẩn và mã cũ theo quy tắc truy cập.

Không sửa nội dung chuyên môn trong kết quả đã phát hành để “làm đẹp dữ liệu”. Cần giữ được mã gốc, quan hệ thay thế/ánh xạ và nhật ký. Nếu phát hiện gộp sai, mở quy trình tách/điều chỉnh liên kết có thẩm quyền, xác định tác động tới mọi đối tượng liên quan; không đảo mã hàng loạt thiếu kiểm chứng. Nếu chưa xác minh được hai hồ sơ cùng người, chỉ được đề xuất nghi trùng, chưa được gộp.

</details>

### Bài 3. Hủy dịch vụ đã thu tiền

**Dữ kiện**

- Dòng hình ảnh `OL-C01` thuộc lượt `ENC-C01`, phí 600.000 đồng.
- Phân bổ dự kiến trong ca: người bệnh 150.000 đồng, bảo hiểm 350.000 đồng, bảo lãnh 100.000 đồng.
- Thu ngân đã thu đúng 150.000 đồng của người bệnh, chứng từ `PAY-C01`. Hai phần còn lại chưa thu và chưa gửi yêu cầu chi trả.
- RIS đang ở trạng thái “đã tiếp nhận, chưa thực hiện”; không có ảnh và chưa có báo cáo.
- Cơ sở quy định chỉ được hoàn đủ khoản người bệnh đã thu khi RIS xác nhận hủy trước thực hiện; ca này không có phí hủy. Người yêu cầu có quyền gửi yêu cầu hủy, người duyệt hoàn có quyền tương ứng.

**Yêu cầu**

Lập chuỗi trạng thái hủy/hoàn và bảng số tiền cuối của từng bên; liệt kê chứng từ cần giữ. Xử lý riêng hoàn tiền thất bại và biến thể RIS đã bắt đầu thực hiện trước khi chấp nhận hủy.

<details>
<summary>Đáp án gợi ý Bài 3</summary>

Chuỗi chính:

```text
HIS ghi yêu cầu hủy OL-C01
→ RIS kiểm tra trạng thái hiện hành và xác nhận đã hủy
→ HIS ghi hủy nghiệp vụ có bằng chứng từ RIS
→ Viện phí duyệt điều chỉnh khoản phải thu về 0 theo giả định ca
→ Giảm phần phải thu bảo hiểm 350.000 và bảo lãnh 100.000
→ Tạo hoàn cho người bệnh 150.000, liên kết PAY-C01
→ Chỉ ghi “đã hoàn” khi có xác nhận giao dịch hoàn thành công
```


Bảng tài chính sau khi nhánh chính hoàn tất, đơn vị đồng:

| Bên chi trả | Thực thu trước hủy | Điều chỉnh phần chưa thu | Thực hoàn | Thu ròng | Nghĩa vụ còn hiệu lực |
|---|---:|---:|---:|---:|---:|
| Người bệnh | 150.000 | 0 | 150.000 | 0 | 0 |
| Bảo hiểm | 0 | Giảm 350.000 | 0 | 0 | 0 |
| Bảo lãnh | 0 | Giảm 100.000 | 0 | 0 | 0 |

Giảm phần chưa thu là điều chỉnh khoản phải thu, không phải giao dịch trả tiền cho bên chưa nộp.

Sau khi hoàn tất, phí có hiệu lực là 0; mỗi bên chịu 0. Người bệnh đã nộp 150.000 và được hoàn 150.000 nên số thu ròng từ người bệnh là 0. Không có tiền hoàn cho bảo hiểm hoặc bên bảo lãnh vì chưa thu từ họ trong ca này. Hồ sơ phải giữ nguyên bằng chứng lần thu, quyết định điều chỉnh và lần hoàn, không xóa phiếu thu cũ.

Nếu giao dịch hoàn thất bại, trạng thái đúng là **dịch vụ đã hủy, hoàn tiền đang chờ**, không phải hủy thất bại và cũng không phải đã hoàn. Gửi lại yêu cầu hoàn phải gắn cùng nghiệp vụ hoàn hoặc kiểm tra kết quả cũ trước để không trả tiền hai lần.

Nếu RIS đã bắt đầu thực hiện và quy tắc không cho hủy thông thường, RIS từ chối hủy hoặc đưa vào ngoại lệ có thẩm quyền; HIS không được tự hoàn theo nhánh chính. Phần tiền cần điều chỉnh sau đó phải được xác định theo quy trình khác và phê duyệt phù hợp. “Không tiếp tục dịch vụ” không tự đồng nghĩa “chưa từng thực hiện”.

</details>

### Bài 4. Điều chỉnh kết quả sau khi đã trả về HIS

**Dữ kiện**

- LIS phát hành `RES-D01-v1` cho `OL-D01` lúc 10:00 ngày giả lập 15/04/2026.
- HIS nhận và hiển thị bản này; đã ghi nhận một lần tải bản kết quả bởi người có quyền.
- Lúc 11:00, người có thẩm quyền trong LIS phát hiện thông tin cần đính chính, lập lý do và phát hành `RES-D01-v2`, nêu rõ thay thế `v1`.
- Sau khi HIS nhận `v2`, đường truyền gửi lại `v1` do cơ chế thử lại cũ. Nội dung chuyên môn không thuộc bài tập.

**Yêu cầu**

Lập bảng xử lý ba lần nhận v1, v2 rồi v1 đến muộn, chỉ rõ bản hiện hành và bằng chứng lưu. Đề xuất trách nhiệm gửi/theo dõi thông báo cho người đã tải bản cũ và quyền xem/sửa của thu ngân.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

| Lần nhận tại HIS | Bản hiện hành sau xử lý | Cách giữ bằng chứng |
|---|---|---|
| Nhận `RES-D01-v1` đã phát hành | `v1` | Nguồn LIS, phiên bản, dấu nhận và lần tải đã có |
| Nhận `RES-D01-v2` thay thế `v1` | `v2` | Giữ `v1` bị thay thế, liên kết `v1`–`v2`, lý do/duyệt và theo dõi thông báo |
| Nhận lại `v1` sau `v2` | Vẫn `v2` | Ghi nhận thông điệp cũ/phát lại, không phục hồi `v1` thành hiện hành |


LIS là nguồn phát hành; `v2` là bản hiện hành sau khi được duyệt. HIS cập nhật hiển thị `v2`, đánh dấu `v1` đã bị thay thế và giữ liên kết phiên bản. Bản `v1` đến muộn không được đè lên `v2`; hệ thống ghi nhận lần nhận và nhận diện dữ liệu cũ.

Nhật ký cần có người lập/duyệt, lý do, thời điểm, thay đổi, liên kết `v1`–`v2`, mã sự kiện và phản hồi nhận của HIS. Việc xóa `v1` rồi tạo kết quả mới không bảo đảm truy vết.

Thông báo phải tới đúng các vai trò/kênh được cơ sở quy định cho kết quả đính chính. Cần theo dõi tình trạng gửi/nhận và việc xử lý thông báo khi chính sách yêu cầu, không coi một lần đẩy thông điệp là người nhận đã đọc. Bản tải trước đó không thể bị “thu hồi” chỉ bằng đổi màn hình HIS; cần quy trình thông báo bản thay thế cho người được phép nhận. Hạn chế đưa nội dung nhạy cảm vào thông báo không an toàn.

Thu ngân có thể xem trạng thái hành chính cần cho công việc nếu được cấp quyền; không có quyền sửa kết quả hoặc mặc định đọc toàn bộ nội dung. Việc đính chính kết quả không tự sinh lại chỉ định, thu thêm tiền hay hoàn tiền. Nếu có tác động viện phí, đó là một nghiệp vụ điều chỉnh riêng có căn cứ và người duyệt.

</details>

### Bài 5. Tổng hợp lần cấp phát, hoàn tiền và đối soát

**Đề bài**

Ca này độc lập với bốn ca trên. Chỉ xét quản lý số lượng và tài chính, không xét lựa chọn thuốc hoặc cách sử dụng.

- HIS gửi yêu cầu `RX-P01` cho 20 đơn vị cơ sở của mặt hàng giả lập `ITEM-P`, đơn giá được duyệt 12.000 đồng/đơn vị.
- Người bệnh tự chi trả toàn bộ, đã nộp 240.000 đồng. Không có bảo hiểm, bảo lãnh, miễn giảm hoặc phí khác.
- Nhà thuốc ghi lần cấp `DSP-P01`: 10 đơn vị. Lần cấp `DSP-P02`: 6 đơn vị. Thông điệp của `DSP-P02` bị gửi hai lần, cùng mã sự kiện.
- Người có thẩm quyền duyệt hủy phần chưa cấp là 4 đơn vị. Theo quy tắc ca, chỉ thu tiền số lượng thực cấp và hoàn đúng phần chưa cấp.
- Nhà thuốc xác nhận hủy phần còn lại; hệ thống viện phí tạo yêu cầu hoàn nhưng chưa có phản hồi thành công từ kênh hoàn tiền.

Lập bảng trạng thái và công nợ trả lời các câu sau; bổ sung ba tiêu chí nghiệm thu dạng Cho trước–Khi–Thì cho gửi lặp, hoàn tiền đang chờ và đóng đối soát:

1. Đã cấp bao nhiêu đơn vị; yêu cầu hiện ở trạng thái gì?
2. Khoản phải thu cuối, khoản cần hoàn, số tiền còn giữ trước khi hoàn thành và số thu ròng sau khi hoàn thành là bao nhiêu?
3. Hệ thống nào quyết định số lượng thực cấp, hệ thống nào xác nhận tiền hoàn và vì sao không được lấy thông điệp trùng để tạo phiếu cấp mới?
4. Ba bằng chứng nào cần đối soát trước khi đóng toàn bộ vụ việc?

<details>
<summary>Đáp án gợi ý Bài 5</summary>

1. Đã cấp `10 + 6 = 16` đơn vị; 4 đơn vị còn lại đã được xác nhận hủy. Thông điệp lặp của `DSP-P02` không tăng số lượng. Không nên gọi trạng thái là “đã cấp đủ 20”. Có thể dùng “đã kết thúc: cấp 16, hủy 4”, kèm hai chiều hoàn tất riêng cho cấp phát và tài chính.
2. Khoản phải thu cuối là `16 × 12.000 = 192.000 đồng`. Cần hoàn `4 × 12.000 = 48.000 đồng`. Trước khi hoàn thành, thực tế cơ sở còn giữ 240.000 đồng và có 48.000 đồng chờ hoàn; không báo số thực thu ròng đã là 192.000. Khi hoàn thành thành công, số thu ròng là `240.000 − 48.000 = 192.000 đồng`.
3. Nhà thuốc quản lý bằng chứng thực cấp và giao dịch kho. Hệ thống viện phí/kênh tiền theo thiết kế xác nhận kết quả hoàn. Một thông điệp lặp chỉ xác nhận lại cùng lần cấp, không phải bằng chứng có lần giao mới. Cần kiểm tra mã lần cấp lẫn mã sự kiện để phát hiện cả trường hợp phát lại với định danh thông điệp khác.
4. Tối thiểu đối soát: các lần cấp hợp lệ cùng biến động kho; quyết định hủy 4 đơn vị và khoản điều chỉnh 48.000; chứng từ thu 240.000 cùng giao dịch hoàn thành công 48.000. Khi chưa có bằng chứng hoàn, có thể đóng tác nghiệp cấp phát theo quy định nhưng vụ việc tài chính vẫn còn mở và phải có người theo dõi.

**Ba tiêu chí nghiệm thu bổ sung:**

- Cho trước `DSP-P02` đã ghi hợp lệ, khi nhận lại cùng sự kiện hoặc cùng lần cấp dưới mã thông điệp khác, thì tổng thực cấp vẫn là 16 đơn vị, không xuất kho lần nữa, và lưu dấu phát lại. Kiểm tra cả hai khóa vì đổi mã sự kiện không biến một lần giao thành hai lần.
- Cho trước đã duyệt hoàn 48.000 đồng nhưng chưa có xác nhận thành công, khi HIS tổng hợp viện phí, thì hiển thị giữ thực tế 240.000 đồng và chờ hoàn 48.000 đồng, không ghi đã hoàn. Quyết định hoàn chỉ tạo nghĩa vụ hoàn, chưa chứng minh tiền đã đi.
- Cho trước cấp phát đã kết thúc 16 cấp/4 hủy, khi giao dịch hoàn 48.000 thành công và ba nhóm bằng chứng khớp, thì đóng đối soát tài chính với thu ròng 192.000 đồng; nếu thiếu chứng từ hoàn thì giữ vụ việc mở có người phụ trách.

</details>

## Câu hỏi tự kiểm tra

1. Nguồn chủ dữ liệu khác người có thẩm quyền quyết định nghiệp vụ như thế nào?
2. Tại sao có lịch hẹn mà chưa có lượt khám, và có lượt khám mà không có lịch hẹn, đều có thể hợp lệ?
3. Nếu hai thông điệp có mã sự kiện khác nhau nhưng cùng mã lần cấp phát, có được cộng thành hai lần giao không? Vì sao?
4. Bảo hiểm đã chấp nhận một khoản có đồng nghĩa cơ sở đã nhận được tiền không? Cần thêm bằng chứng gì?
5. Đính chính kết quả có bắt buộc sinh chỉ định mới hoặc khoản thu mới không? Vì sao?
6. Người dùng đã đăng nhập HIS thì tại sao mở đường dẫn PACS vẫn phải kiểm tra quyền trên hồ sơ?
7. Một nghiệp vụ phát sinh nhật ký tại HIS và LIS có tự chứng minh rằng nghiệp vụ đó đã bị thực hiện hai lần không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–7</summary>

1. Nguồn chủ là nơi lưu/xác lập dữ kiện có hiệu lực, còn người có thẩm quyền được phép tạo, sửa hoặc duyệt quyết định. Ví dụ HIS giữ chỉ định nhưng tài khoản tích hợp không vì thế có quyền tự tạo thay người được giao thẩm quyền chuyên môn.
2. Lịch là kế hoạch, lượt là ngữ cảnh tiếp nhận thực tế. Người hủy hoặc không đến có thể chỉ có lịch; người đến không đặt trước có thể có lượt không liên kết lịch. Chúng cần định danh và vòng đời riêng để không tạo lượt giả hoặc bỏ sót tiếp nhận.
3. Không tự cộng; cùng mã lần cấp trong cùng phạm vi nguồn là dấu hiệu hai thông điệp nói về một lần giao. Đối chiếu nội dung và nguồn, ghi nhận phát lại; nếu nội dung xung đột thì đưa vào ngoại lệ, không coi là giao mới chỉ vì đổi mã sự kiện.
4. Không. Chấp nhận đối chiếu xác nhận nghĩa vụ/phần phải thu theo quy trình; tiền thực thu cần xác nhận giao dịch và chứng từ được chấp nhận. Tách hai bằng chứng giúp không báo đã thu đủ khi vẫn còn công nợ bên chi trả.
5. Không tự động. Kết quả và chỉ định là đối tượng khác nhau; một bản đính chính có thể thay thế bản trước mà vẫn thuộc cùng chỉ định. Nếu có tác động viện phí phải có nghiệp vụ điều chỉnh, căn cứ và phê duyệt riêng, không suy ra từ việc đổi phiên bản.
6. Đăng nhập chứng minh danh tính, chưa chứng minh quyền xem mọi người bệnh. PACS hoặc lớp kiểm soát được thiết kế phải xác nhận hồ sơ, mục đích/phạm vi được giao và hiệu lực truy cập; sao chép đường dẫn không được mở rộng quyền.
7. Không. Một sự kiện có thể được nhiều hệ thống ghi nhận để truy vết. Phải phân biệt bản ghi nhật ký với hiệu lực nghiệp vụ bằng mã sự kiện, đối tượng, nguồn và chuỗi liên kết; chống trùng không có nghĩa xóa nhật ký hợp lệ của các bên.

</details>

## Checklist nghiệm thu

- [ ] Định danh riêng được hồ sơ, lịch, lượt, chỉ định và kết quả; thử cả hủy lịch không tạo lượt và tiếp nhận không hẹn.
- [ ] Ma trận nguồn chủ chỉ ra ai quyết định lịch tài nguyên, mẫu, báo cáo, ảnh, lần cấp, công nợ và ai được phê duyệt tương ứng.
- [ ] Thử hai yêu cầu chồng lấn cùng tài nguyên tại nguồn chủ; không có hai xác nhận hợp lệ trái quy tắc sức chứa của ca.
- [ ] Ca gộp hồ sơ giữ mã cũ, từng lượt, mẫu, chỉ định, bộ ảnh và lịch sử; từng bên có xác nhận hoặc vụ việc ngoại lệ còn mở.
- [ ] Mỗi điểm giao phân biệt đã gửi, nhận kỹ thuật và chấp thuận nghiệp vụ; mất phản hồi dẫn tới tra cứu cùng mã trước khi gửi lại.
- [ ] Phát lại lần cấp với cùng mã sự kiện và với mã sự kiện khác đều không làm tăng thực cấp hoặc trừ kho thêm cho cùng lần giao.
- [ ] Hủy dịch vụ đã thu tiền chỉ đi tiếp theo xác nhận của bên thực hiện; hoàn cho đúng bên đã trả, không vượt phần thực thu đủ điều kiện và không xóa phiếu cũ.
- [ ] Hoàn tiền chưa có bằng chứng thành công còn hiển thị chờ hoàn, số tiền, chủ xử lý; không bị đóng theo trạng thái dịch vụ đã hủy.
- [ ] Bản kết quả cũ đến muộn không ghi đè bản đính chính; giữ quan hệ phiên bản, lý do, người duyệt và trạng thái thông báo theo quy trình.
- [ ] PACS, tải kết quả và tài khoản tích hợp kiểm tra đúng quyền/phạm vi; thu ngân không sửa hoặc mặc định đọc nội dung kết quả.
- [ ] Khoản phí sau điều chỉnh cân bằng với phân bổ từng bên theo mô hình tài chính; số dự kiến, đã xác nhận, thực thu và thực hoàn được đối chiếu riêng.
- [ ] Chỉ đóng vụ việc khi bằng chứng tại các hệ thống khớp theo định danh, không chỉ khớp tổng; phần còn mở có người phụ trách và hạn theo thỏa thuận cơ sở.

## 12. Kết luận

HIS nối hành trình khám và tài chính; LIS chịu trách nhiệm đường đi của mẫu và kết quả xét nghiệm; RIS điều phối hình ảnh và quy trình báo cáo; PACS chịu trách nhiệm dữ liệu ảnh; nhà thuốc chịu trách nhiệm cấp phát và tồn kho. Phân công thực tế phải được xác nhận theo kiến trúc của cơ sở, không theo tên sản phẩm.

Ranh giới tốt giữ được ba điều cùng lúc: **một nguồn quyết định cho mỗi dữ kiện quan trọng, liên kết được các đối tượng nhưng không đánh đồng chúng, và có dấu vết xuyên suốt khi trạng thái hoặc tiền thay đổi**. Khi đó đặt trùng lịch, gộp hồ sơ, hủy dịch vụ đã thu và đính chính kết quả đều có thể được kiểm chứng bằng dữ liệu và bằng chứng nghiệp vụ, thay vì dựa vào việc một màn hình đã đổi màu.

## Tài liệu tham khảo

Các nguồn dưới đây được kiểm tra truy cập ngày 17/12/2026. FHIR R4 được dẫn theo phiên bản cố định 4.0.1 để đối chiếu mô hình, không khẳng định đây là phiên bản mới nhất hoặc bắt buộc áp dụng. Tài liệu chuẩn hỗ trợ xác định đối tượng và ranh giới trao đổi; ma trận trách nhiệm, quyền truy cập và chính sách viện phí trong bài vẫn cần cơ sở phê duyệt.

1. [IHE IT Infrastructure Technical Framework – Volume 1, Chapter 5: Patient Identifier Cross-referencing (PIX)](https://profiles.ihe.net/ITI/TF/Volume1/ch-5.html). Tra cứu miền định danh, vai trò nguồn, bộ quản lý đối chiếu và bên tiêu thụ mã; dùng cho ma trận ánh xạ và theo dõi đồng bộ định danh.
2. [HL7 FHIR R4 – ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html). Tra cứu phạm vi yêu cầu dịch vụ, trạng thái và quan hệ với lượt khám/đầu ra; dùng để không đồng nhất chỉ định với kết quả.
3. [HL7 FHIR R4 – DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html). Tra cứu báo cáo, trạng thái, ngữ cảnh, yêu cầu gốc và tham chiếu kết quả/ảnh; dùng để thiết kế ranh giới LIS/RIS với HIS.
4. [DICOM PS3.4 – Annex B: Storage Service Class, B.1 Overview](https://dicom.nema.org/medical/dicom/current/output/chtml/part04/chapter_B.html). Tra cứu ý nghĩa lưu đối tượng và giới hạn của xác nhận Storage; không lấy xác nhận lưu ảnh thay cho phát hành báo cáo hay bảo đảm mọi cách truy xuất.
5. [HL7 FHIR R4 – MedicationDispense](https://hl7.org/fhir/R4/medicationdispense.html). Tra cứu đối tượng cấp phát, số lượng và liên kết yêu cầu có thẩm quyền; dùng cho phân biệt yêu cầu, lần giao và bằng chứng thực cấp.
6. [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Tra cứu nhật ký sự kiện an ninh, vai trò tác nhân và đối tượng; dùng để đặc tả truy vết truy cập và trao đổi liên hệ thống.
