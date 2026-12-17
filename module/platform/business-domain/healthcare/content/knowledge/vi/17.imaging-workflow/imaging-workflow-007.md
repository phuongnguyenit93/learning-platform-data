# Tiếp nhận ảnh từ đối tác và phân biệt nguồn phát sinh dữ liệu

> **Trọng tâm bài học:** Giữ riêng nguồn tạo, phát hành, chuyển tiếp, tiếp nhận và tạo chỉ mục khi nhận tham chiếu ảnh từ đối tác. **Nguyên tắc cốt lõi:** Một lần nhận hoặc một bản metadata mới không tự xác minh xuất xứ, cấp quyền sử dụng, hoàn tất báo cáo hay tạo thêm nghĩa vụ tiền.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt nơi tạo dữ liệu, nguồn phát hành, nguồn chuyển, nguồn nhận và nguồn tạo chỉ mục.
- Nối hồ sơ, lượt, chỉ định, bộ tham chiếu ảnh và báo cáo bằng mã có loại, nguồn cấp và phiên bản.
- Tách tiếp nhận kỹ thuật, đối chiếu liên kết, quyền truy cập, trạng thái tài liệu và nghiệm thu.
- Xử lý gửi lặp, tham chiếu sai, bản đính chính và quyền hết hiệu lực bằng ngoại lệ có chủ.
- Đối soát số bản tin, số phiên bản và phần viện phí các bên mà không tính một lần nhận thêm thành dịch vụ mới.


## 1. Phạm vi: nhận một tham chiếu không có nghĩa trở thành nơi tạo ảnh

Một cơ sở có thể nhận gói dữ liệu qua cổng trung gian, lập chỉ mục trong hệ thống nội bộ rồi cho người có quyền tra cứu. Nếu màn hình chỉ ghi “nguồn: đối tác”, người dùng không biết ai tạo dữ liệu, ai chịu trách nhiệm phát hành, ai chỉ chuyển tiếp và ai tạo bản ghi chỉ mục đang nhìn thấy. Nếu mọi bản nhập đều mang tên cơ sở nhận, báo cáo xuất xứ sẽ sai dù tham chiếu vẫn tồn tại.

Bài thuộc chương **Luồng hình ảnh** của `BUSINESS_DOMAIN_HEALTHCARE`, nối vận hành từ hồ sơ, lịch, lượt, chỉ định và kết quả tới viện phí/bảo hiểm. Kiến thức BA nền tảng đã có trong `BUSINESS_ANALYSIS`; ở đây tập trung vào hợp đồng dữ liệu qua ranh giới tổ chức, phiên bản, quyền và trách nhiệm đối soát.

> **Giới hạn bắt buộc:** Mọi tổ chức, người, mã, thời điểm, giá và chính sách trong bài đều giả lập. “Ảnh” chỉ được biểu diễn bằng tham chiếu trừu tượng; không mở, tải, gửi, tạo hoặc diễn giải ảnh thật. Bài không kết nối hay vận hành thiết bị, không hướng dẫn thông số hoặc thủ thuật, không lựa chọn chỉ định, chẩn đoán hay điều trị và không mô tả kỹ thuật xâm nhập hệ thống. Các xác nhận thuộc chuyên môn là đầu vào do vai trò có thẩm quyền cung cấp, không do phần mềm tiếp nhận suy luận.

Các nhãn viết hoa và thời hạn dưới đây là thiết kế của ca học tập, không mặc nhiên là mã FHIR hay quy định chung của mọi cơ sở.

## 2. Năm lớp nguồn cần trả lời riêng

### 2.1. Người gửi cuối không mặc nhiên là tác giả

| Lớp nguồn | Câu hỏi cần trả lời | Minh họa | Không được suy ra |
|---|---|---|---|
| Nguồn tạo đối tượng | Tổ chức/hệ thống nào được khai báo đã tạo dữ liệu nguồn? | `ORG-B/B-IMG` | Không suy từ cổng gửi cuối |
| Nguồn phát hành | Ai chịu trách nhiệm phát hành đúng phiên bản? | `ORG-B/PUB-B-01` | Không coi người nhập chỉ mục A là người phát hành B |
| Nguồn chuyển tiếp | Bên nào gửi gói A vừa nhận? | `ORG-G/G-HUB` | Không coi trung gian là nơi tạo ảnh hoặc bên cấp phép sử dụng |
| Nguồn tiếp nhận | Nơi nào ghi đã nhận và kết quả đối chiếu? | `ORG-A/A-IN` | Không coi đã nhận là đúng liên kết hoặc đủ quyền xem |
| Nguồn tạo chỉ mục | Ai tạo/đính chính bản ghi tham chiếu nội bộ? | `A-REG` | Không biến nguồn chỉ mục thành nguồn tạo đối tượng gốc |

Một tổ chức có thể giữ nhiều vai trò nhưng vẫn cần ghi vai trò ở từng hoạt động. B vừa tạo vừa phát hành trong ca không làm hai khái niệm đồng nghĩa. Người ký phát hành cũng không mặc nhiên là tác giả của mọi dữ kiện được tập hợp.

Nếu gói chỉ có `sender=ORG-G`, kết luận đúng là **G là nguồn chuyển gói đang quan sát**. Khi chưa đủ căn cứ, nguồn tạo/phát hành phải được thể hiện là chưa xác minh và có việc làm rõ. Không điền tên G vào mọi trường để vượt kiểm tra bắt buộc.

### 2.2. Xuất xứ tài liệu khác xuất xứ chỉ mục

Bản ghi A có thể được tạo hôm nay trong khi đối tượng B đã phát hành từ hôm trước. Cần giữ hai chuỗi:

- **Chuỗi nguồn:** mã đối tượng tại B, phiên bản nguồn và sự kiện phát hành/đính chính của B.
- **Chuỗi chỉ mục:** bản ghi tại A, phiên bản liên kết hoặc metadata nội bộ, người nhập/đối chiếu/duyệt ở A.

Nếu ánh xạ của A sai, sửa ánh xạ ở A theo quyền và giữ căn cứ, không yêu cầu B sửa đúng dữ liệu thành sai cho hai bên khớp. Nếu metadata nguồn B sai, A không tự sửa bản B; A ghi bất đồng và theo dõi đính chính từ đúng nguồn.

FHIR R4 `DocumentReference` phân biệt nguồn gốc của tài liệu với nguồn gốc của chính bản tham chiếu. Bài dùng ranh giới đó để thiết kế hai chuỗi trên, không coi một tài nguyên chuẩn là bằng chứng đã có quyền sử dụng. [HL7 FHIR R4: DocumentReference](https://hl7.org/fhir/R4/documentreference.html).

## 3. Giữ đúng ranh giới đối tượng và không gian định danh

Một “gói ảnh” có thể chứa nhiều loại tham chiếu. Không lấy mã gói làm mã cho mọi thứ.

| Đối tượng | Câu hỏi | Mã giả lập | Ranh giới |
|---|---|---|---|
| Hồ sơ tại A | Bản ghi nội bộ nào đại diện chủ thể? | `A:P-71` | Không đồng nhất mã tại B |
| Ánh xạ định danh | Hai mã có quan hệ đã được xác nhận nào? | `MAP-P71/v1` | Có phạm vi/hiệu lực/người duyệt |
| Lịch hẹn | Khi nào dự kiến phục vụ? | `A:AP-71` | Không chứng minh đã diễn ra hoạt động |
| Lượt | Ngữ cảnh tiếp nhận nào? | `A:E-71` | Một người có nhiều lượt |
| Chỉ định/yêu cầu | Phạm vi nào đã được xác nhận? | `A:O-71` | Không tạo lại chỉ để nhập gói |
| Ca nguồn | B khai báo dữ liệu thuộc ca nào? | `B:CASE-71` | Không thay bằng mã lượt A |
| Bộ tham chiếu ảnh | Đối tượng nguồn nào? | `B:IMG-71` | Có metadata/phiên bản/trạng thái riêng |
| Báo cáo | Bản phát hành nào? | `B:REP-71/v1` | Nhận ảnh không chứng minh đã có báo cáo |
| Thông điệp | Nội dung trao đổi logic nào? | `G:MSG-71` | Gửi lại không tự tạo đối tượng |
| Lần nhận | A quan sát lần truyền nào? | `A:RX-01` | Một thông điệp có nhiều lần nhận |
| Chỉ mục A | A quản lý tham chiếu nào? | `A:REF-71/v1` | Không thay đối tượng nguồn |
| Dòng phí/chứng từ | Nghĩa vụ và tiền nào? | `FEE-71/PAY-71` | Không tính theo số thông điệp |

Mã phải đi với **loại mã và nguồn cấp**. `IMG-71` tại B không mặc nhiên là `IMG-71` tại C. Việc hai mã quy chiếu cùng đối tượng là kết luận có căn cứ, không chỉ là so sánh chuỗi.

Một bộ đối chiếu phải xét cả quan hệ: yêu cầu có thuộc đúng chủ thể/lượt không, tham chiếu có đúng yêu cầu không, ánh xạ có hiệu lực ở mốc nào. Ba mã tồn tại riêng lẻ chưa chứng minh bộ ba liên kết đúng.

Trong FHIR R4, `ImagingStudy` mô tả thông tin study và tham chiếu liên quan, không lưu chính các instance ảnh trong tài nguyên đó. Vì vậy nhận metadata không đồng nghĩa đã có đủ nội dung để sử dụng. [HL7 FHIR R4: ImagingStudy](https://hl7.org/fhir/R4/imagingstudy.html).

## 4. Hợp đồng tiếp nhận tối thiểu ở mức nghiệp vụ

### 4.1. Ba nhóm dữ liệu

| Nhóm | Trường cần chốt trong ca | Mục đích |
|---|---|---|
| Vỏ trao đổi | Nguồn gửi, mã thông điệp, mã tương quan, thời điểm gửi, phiên bản hợp đồng, danh mục tham chiếu | Phân biệt bản gửi mới/gửi lặp, tìm đúng đầu mối |
| Metadata nguồn | Nguồn tạo/phát hành, mã/phiên bản đối tượng, loại đối tượng, ca, chủ thể, yêu cầu, trạng thái nguồn | Giữ xuất xứ và quan hệ nguồn đang khẳng định |
| Kết luận A | Lần nhận, giờ nhận, ánh xạ/phiên bản đã dùng, kiểm quyền, người đối chiếu, ngoại lệ, kết luận công bố | Chứng minh A đã kiểm điều gì và còn thiếu gì |

Không ghi nội dung ảnh hoặc toàn bộ hồ sơ vào nhật ký chung chỉ vì dễ tìm. Thông tin chứng từ và tài khoản thanh toán cũng không thuộc gói tham chiếu ảnh mặc định. Chỉ lấy trường cần cho công việc được giao; dữ liệu nhạy cảm có phạm vi quyền riêng.

### 4.2. Bốn mốc thời gian

1. **Nguồn phát hành:** lúc B xác nhận một bản được phát hành.
2. **Chuyển gói:** lúc G gửi thông điệp tương ứng.
3. **A nhận:** lúc hàng đợi A ghi lần nhận.
4. **A chấp nhận liên kết:** lúc đủ căn cứ và người có quyền xác nhận.

B phát hành08:40, G gửi08:45, A nhận09:00, A chấp nhận09:08 không cho phép ghi A đã tạo ảnh09:00 hoặc người dùng A có quyền xem từ08:40. Mọi mốc của ca dùng ngày D giả lập, múi giờ `UTC+07:00`; đây không phải hạn chuyên môn.

Bản đến muộn có thể mang sự kiện sớm hơn. Giữ cả giờ nguồn và giờ nhận, không sửa lịch sử theo thứ tự đường truyền. Nếu thiếu múi giờ hoặc mốc chưa đáng tin, ghi điều cần xác minh, không chọn giờ thuận tiện để báo đạt SLA.

### 4.3. Khai báo nguồn chưa phải xác minh đầy đủ

`origin=ORG-B` là điều metadata đang khai báo. Nhãn “đã xác minh nguồn” cần căn cứ theo hợp đồng: nguồn gửi được nhận diện trong phạm vi cho phép, đúng loại trao đổi, quyền hiệu lực và không còn bất đồng liên quan. Bài không quy định cấu hình kỹ thuật.

Kiểm tra cấu trúc chỉ chứng minh dữ liệu phù hợp dạng được yêu cầu. Nó không chứng minh hoạt động chuyên môn đã đúng, nội dung ảnh đáng tin hoặc mọi người tại A được phép xem.

## 5. Trạng thái tiếp nhận không thay trạng thái báo cáo hay tiền

| Trục | Nhãn minh họa | Nơi giữ trách nhiệm kết luận | Không kéo theo |
|---|---|---|---|
| Truyền nhận | `RECEIVED/DUPLICATE_RECEIPT/CONFLICT` | Đầu mối tích hợp dữ liệu | Chưa đúng liên kết/quyền |
| Đối chiếu liên kết | `PENDING/DISPUTED/VERIFIED` | Quản trị hồ sơ/liên kết | Chưa đủ báo cáo |
| Khả năng tra cứu tham chiếu | `REFERENCE_ONLY/UNAVAILABLE/AVAILABLE_AS_DECLARED` | Đầu mối quản trị dữ liệu | Không kết luận nội dung ảnh |
| Phát hành tài liệu | `DRAFT_DECLARED/RELEASED_DECLARED/REPLACED_DECLARED` | Nguồn phát hành | Không cấp quyền người dùng A |
| Nghiệm thu/tài chính | `PENDING_ACCEPTANCE/ACCEPTED_SCOPE/FINANCE_OPEN` | Người nghiệm thu và viện phí theo quyền riêng | Chưa có tiền đã trả/thu đủ |

Quyền truy cập phải kiểm ở thời điểm sử dụng. Một chỉ mục vẫn được giữ để đối soát nhưng người dùng hiện tại không còn quyền tra cứu chi tiết.

Câu đúng: “Đã nhận gói; liên kết còn tranh chấp; quản trị hồ sơ chỉ thấy metadata tối thiểu; báo cáo chưa có bằng chứng phát hành.” Câu sai: “Đã có ảnh nên dịch vụ hoàn tất và đã thanh toán.” Câu sai suy diễn qua nhiều ranh giới không có bằng chứng.

`DiagnosticReport` có thông tin và định danh báo cáo riêng, có thể tham chiếu yêu cầu và dữ liệu hình ảnh. Bài chỉ dùng ranh giới bản báo cáo với tham chiếu ảnh, không diễn giải kết luận trong báo cáo. [HL7 FHIR R4: DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html).

## 6. Phân quyền và trách nhiệm qua từng điểm giao

| Vai trò giả lập | Được làm trong phạm vi giao | Không được làm thay |
|---|---|---|
| Đầu mối B | Xác nhận mã nguồn/bản phát hành/đính chính thuộc B | Không sửa ánh xạ hoặc cấp quyền người dùng A |
| Đầu mối G | Cung cấp bằng chứng chuyển gói/mã tương quan | Không xác nhận tác giả, đúng người hoặc nghiệm thu dịch vụ |
| Tiếp nhận dữ liệu A | Lưu lần nhận, lập ngoại lệ | Không sửa nguồn hoặc gộp hồ sơ theo tên |
| Quản trị hồ sơ A | Duyệt ánh xạ/liên kết theo quyền | Không phát hành báo cáo thay B hoặc tự duyệt chi |
| Quản lý quyền A | Xác nhận hành động/phạm vi/mục đích/hiệu lực | Không biến quyền xem thành quyết định chuyên môn |
| Người dùng được giao tại A | Tra cứu phần cần cho công việc | Không tự chuyển sang C hoặc sửa nguồn |
| Người nghiệm thu A | Chấp nhận đúng đầu ra theo hợp đồng giả lập | Không dùng ACK làm nghiệm thu mọi nghĩa vụ |
| Viện phí A | Lập/duyệt/ghi chứng từ theo quyền riêng | Không sửa xuất xứ để hợp thức khoản thu |

Quyền xem mã nhận gói khác quyền xem chỉ mục chi tiết; quyền xem báo cáo khác quyền sửa liên kết; quyền xuất hoặc chuyển tiếp là hành động riêng. Một nhân viên viện phí có thể thấy mã dịch vụ/trạng thái chứng từ mà không cần nội dung chuyên môn. Siêu dữ liệu như tên đối tác và lịch sử truy cập cũng không mặc nhiên công khai.

Khi quyền bị thu hồi, chặn truy cập mới trong phạm vi hệ thống kiểm soát. Không tuyên bố đã xóa mọi bản tải hoặc mọi bản sao tại đối tác nếu chưa có bằng chứng. Xử lý bản sao, hồ sơ gốc và lịch sử cần quy trình được đơn vị có thẩm quyền xác nhận, không phải lệnh xóa tùy ý.

## 7. Luồng nhận gói, đối chiếu và công bố đúng phạm vi

```mermaid
flowchart TD
    A["Nhận gói tham chiếu giả lập"] --> B["Ghi lần nhận và nguồn chuyển"]
    B --> C{"Cùng khóa thông điệp đã có?"}
    C -- Có, nội dung khớp --> D["Gắn lần nhận vào thông điệp cũ"]
    C -- Có, nội dung khác --> E["Mở ngoại lệ có chủ"]
    C -- Chưa có --> F["Giữ metadata nguồn và danh mục tham chiếu"]
    F --> G{"Nguồn, quyền, hợp đồng đủ căn cứ?"}
    G -- Chưa đủ --> E
    G -- Đủ --> H["Đối chiếu chủ thể, lượt, yêu cầu và phiên bản"]
    H --> I{"Có bất đồng liên kết?"}
    I -- Có --> E
    I -- Không --> J["Người có quyền xác nhận liên kết"]
    J --> K["Đăng ký chỉ mục với xuất xứ riêng"]
    K --> L["Theo dõi quyền, báo cáo và nghiệm thu riêng"]
    E --> M["Nhận căn cứ hoặc đính chính từ đúng nguồn"]
    M --> G
```

Sơ đồ chỉ xử lý bản ghi học tập, không mở ảnh thực hay điều khiển thiết bị. Nhánh gửi lặp không tạo thêm đối tượng/phí nhưng vẫn giữ dấu vết truyền. Nó không miễn kiểm quyền của một lần truy cập về sau.

### 7.1. Ghi nhận điều quan sát được

Tại cổng đầu, lưu mã nhận, mã thông điệp, nguồn chuyển và thời điểm nhận; giữ metadata nguồn trong phạm vi được phép. Thiếu căn cứ thì có hàng đợi, chủ và mốc rà soát, không làm mất gói chỉ vì chưa được chấp nhận nghiệp vụ.

Dữ liệu tranh chấp không được hiển thị như bản hiện hành đã xác minh. Khu quản trị ngoại lệ khác khu tra cứu thông thường. Cảnh báo chỉ kiểm soát công bố liên kết, không phải quyết định dừng hay trì hoãn chăm sóc thực tế.

### 7.2. Đối chiếu cả mã lẫn quan hệ

Kiểm người–lượt–yêu cầu, nguồn cấp mã, phạm vi tổ chức và ánh xạ hiện hành. Tên/ngày hẹn giống nhau chỉ hỗ trợ xác minh. Không đổi mã thông điệp cho khớp hoặc tự gộp hồ sơ. Nghi hồ sơ trùng đi quy trình quản trị riêng có quyết định, hiệu lực và lịch sử mã cũ.

Một phần kiểm tra đạt không làm cả gói đạt. Nếu chủ thể đúng nhưng yêu cầu sai, lưu điều đã biết và điều tranh chấp, giao đúng chủ nguồn thay vì công bố cả bộ là đúng.

### 7.3. Công bố và theo dõi phần còn thiếu

Chỉ mục được công bố theo vai trò với xuất xứ rõ, phân biệt điều đã kiểm với điều nguồn khai báo. Tham chiếu không khả dụng không cho phép A tự tạo nội dung thay. Báo cáo thiếu vẫn có chủ theo dõi.

Nghiệm thu căn cứ đầu ra và điều kiện hợp đồng giả lập, không dựa riêng số file hoặc ACK. Luồng tài chính có thể tiếp tục mở sau khi tiếp nhận dữ liệu đã đóng đúng phạm vi.

## 8. Sản phẩm mẫu: B tạo, G chuyển, A lập chỉ mục

### 8.1. Dữ kiện đóng

- `ORG-A` điều phối lượt `A:E-71`, hồ sơ `A:P-71`.
- `ORG-B/B-IMG` là nguồn tạo và phát hành đối tượng nguồn.
- `ORG-G/G-HUB` chỉ chuyển gói, không phải tác giả hay nguồn phát hành của B.
- `A-IN` lưu lần nhận, `A-REG` tạo chỉ mục nội bộ theo xác nhận có quyền.
- `MAP-P71/v1` đã duyệt nối `B:P-19` với `A:P-71`; ba ánh xạ yêu cầu `MAP-O71/v1`, `MAP-O72/v1`, `MAP-O73/v1` nối các mã B với `A:O-71/O-72/O-73`. Các ánh xạ không đổi trong ca.
- `O-71/O-72` có xác nhận cung cấp dịch vụ từ nguồn được phép; bài coi đó là đầu vào không diễn giải. `O-73` đã hủy hợp lệ trước cung cấp; chính sách giả lập không phí hủy.
- A được quản lý metadata và cho vai trò được giao tra cứu đúng phạm vi; không có quyền chuyển sang C.

| Đối tượng | Nguồn | Quan hệ khai báo | Phiên bản của ca |
|---|---|---|---|
| `B:IMG-71` | B tạo/phát hành | `B:P-19`, yêu cầu tương ứng `O-71` | Metadata v1 |
| `B:IMG-72` | B tạo/phát hành | v1 khai báo nhầm yêu cầu tương ứng `O-73`; v2 đính chính sang `O-72` | Hai metadata, không bộ ảnh mới |
| `B:REP-71` | Vai trò phát hành B | Báo cáo cho `O-71`, tham chiếu `IMG-71` | v1, nội dung trừu tượng |
| Báo cáo `O-72` | B chịu trách nhiệm theo hợp đồng | Chưa có bản phát hành ở cuối ca | Việc theo dõi còn mở |

Lỗi ở `IMG-72/v1` là tham chiếu yêu cầu trong metadata nguồn B, không phải ánh xạ A sai. A giữ bất đồng, không tự sửa bản B. Từ “đề nghị B xử lý” trong bài chỉ là một dòng trách nhiệm mô phỏng, không liên hệ thật.

### 8.2. Năm lần nhận

Mọi mốc ở ngày D, múi giờ UTC+07:00.

| Lần nhận | A nhận | Thông điệp G | Tham chiếu nguồn | Kết quả xử lý |
|---|---|---|---|---|
| RX-01 | 09:00 | MSG-71 | IMG-71/v1, B phát hành08:40, G gửi08:45 | Ghi B/G riêng; liên kết được chấp nhận09:08 |
| RX-02 | 09:02 | MSG-72 | IMG-72/v1, B phát hành08:42 | Trỏ vào O-73 đã hủy; mở EX-72, chưa công bố hợp lệ |
| RX-03 | 09:04 | MSG-72 | Cùng mã và cùng nội dung logic | Gắn lần nhận lặp; EX-72 vẫn có chủ |
| RX-04 | 09:20 | MSG-73 | IMG-72/v2 do B đính chính09:15 | Kiểm căn cứ thay v1/quyền/ánh xạ; chấp nhận09:25 |
| RX-05 | 09:22 | MSG-74 | REP-71/v1 do B phát hành09:18 | Đăng ký báo cáo riêng, không thêm IMG-71 |

A lập `REF-A71/v1` cho IMG-71. Với IMG-72, `REF-A72/v1` giữ tranh chấp, `REF-A72/v2` giữ liên kết hiện hành sau đính chính. Không xóa v1; giao diện thông thường không coi v1 là liên kết hợp lệ. `REF-REP71/v1` là chỉ mục báo cáo, không cộng vào chỉ mục ảnh.

### 8.3. Trách nhiệm ở mốc09:30

| Việc | Ai giữ việc | Bằng chứng cần | Kết luận |
|---|---|---|---|
| Đối chiếu IMG-71 | Tiếp nhận/quản trị liên kết A theo phân quyền | Ánh xạ, nguồn, phạm vi quyền | Đã xác minh liên kết, xuất xứ B/chỉ mục A riêng |
| EX-72 | Quản trị hồ sơ A; B sở hữu đính chính nguồn | IMG-72/v2, quan hệ thay thế, đúng yêu cầu | Liên kết hiện hành đúng; v1 còn truy vết |
| Báo cáo O-72 | Điều phối A, đầu mối phát hành B | Bản hợp lệ và xác nhận đúng phạm vi | Còn mở, rà soát10:00 theo mục tiêu hành chính giả lập |
| Nghiệm thu | Vai trò nghiệm thu A | Danh mục và điều kiện hợp đồng | O-71 đủ; O-72 còn thiếu báo cáo theo mục9 |
| Hoàn O-73 | Viện phí A theo quyền riêng | Phê duyệt, thu gốc, xác nhận chi | Không suy từ nhận ảnh hoặc đóng EX-72 |

Một việc không đủ căn cứ phải giữ chủ và hạn rà soát; hết hạn không tự chuyển thành chấp nhận. Chủ theo dõi nội bộ không có nghĩa được sửa nội dung mà B sở hữu.

### 8.4. Số kiểm soát

- **5 lần nhận**, **4 thông điệp logic** MSG-71/72/73/74.
- **2 danh tính bộ tham chiếu ảnh nguồn** IMG-71/72.
- **3 metadata ảnh nguồn lịch sử**, **2 hiện hành**.
- **2 chỉ mục ảnh A**, **3 phiên bản chỉ mục lịch sử**; REF-A72/v1 không phải bộ ảnh thứ ba.
- **1 báo cáo đã nhận**, báo cáo O-72 còn mở; không báo đủ2/2.
- **3 chỉ định lịch sử**, 2 dịch vụ có nghĩa vụ hiện hành và1 đã hủy.

MSG-72 và MSG-73 cùng liên quan IMG-72 nhưng khác phiên bản/nội dung, không phải một thông điệp truyền lại. RX-02/RX-03 mới là hai lần nhận của cùng MSG-72. Sổ đếm phải trả lời đúng câu hỏi đó.

### 8.5. Biên bản bàn giao có phạm vi đóng rõ ràng

Sản phẩm BA của ca là **BB-I07/v1**, chốt dữ liệu hành chính lúc **09:30 ngày D, UTC+07:00**. Người lập tổng hợp các sổ theo quyền; người duyệt liên kết không duyệt thay tài chính hay nghiệm thu đối tác. Các con số lịch sử, phiên bản và phần còn mở phải cùng xuất hiện để người nhận không hiểu “đã nhập” là xong mọi việc.

| Phần bàn giao | Kết luận tại mốc 09:30 | Bằng chứng hoặc việc còn mở |
|---|---|---|
| Năm lớp nguồn | B tạo/phát hành; G chuyển; A-IN nhận; A-REG lập chỉ mục | Giữ vai trò của từng hoạt động, không đổi tất cả thành A hoặc G; chỉ gọi đã xác minh trong phạm vi đã đối chiếu |
| IMG-71 | REF-A71/v1 có liên kết đã chấp nhận 09:08 | MAP-P71/v1, MAP-O71/v1, nguồn và quyền hợp lệ; REP-71/v1 được quản lý riêng |
| IMG-72 | REF-A72/v2 hiện hành, trỏ O-72; v1 còn như lịch sử tranh chấp | IMG-72/v2 do B đính chính 09:15, nhận 09:20, chấp nhận 09:25; không sửa nguồn B tại A |
| Sổ đếm | 5 lần nhận, 4 thông điệp; 2 danh tính tham chiếu ảnh, 3 metadata lịch sử/2 hiện hành; 2 chỉ mục ảnh với 3 phiên bản | REF-REP71/v1 là chỉ mục báo cáo, không nhập vào tổng chỉ mục ảnh |
| Báo cáo và nghiệm thu | O-71 có báo cáo, đủ điều kiện hợp đồng; O-72 chưa đủ báo cáo để nghiệm thu toàn bộ theo hợp đồng đối tác | Điều phối A giữ việc báo cáo O-72, đầu mối phát hành B cung cấp nguồn; mốc rà soát hành chính 10:00, không tự đóng khi tới hạn |
| Quyền | Chỉ công bố theo vai trò, mục đích, hành động và hiệu lực; chưa có quyền chuyển C | Quản lý quyền giữ ngoại lệ ngoài phạm vi; giữ audit cho truy cập được phép và bị từ chối |
| Tài chính khách hàng | Nghĩa vụ ròng 1.000.000; NB chịu 400.000, BH chịu 600.000; BH đã nộp 200.000 | Dùng đúng mốc chứng từ ở mục 9.2. Ca chưa cho giờ chi hoàn: biên bản 09:30 không tự ghi đã hoàn 200.000; viện phí bổ sung xác nhận chi vào ảnh chụp đúng thời điểm |
| Đối tác | O-71 đủ căn cứ 350.000 nhưng đã trả 0; O-72 mới dự kiến 250.000, còn điều kiện báo cáo | Người nghiệm thu/viện phí theo dõi riêng, không cộng khoản phải trả này vào 1.000.000 phí NB/BH |

**Phạm vi được đóng:** đối chiếu xuất xứ và liên kết hiện hành của hai tham chiếu ảnh khi đủ căn cứ, có đọc lại và lưu lịch sử. **Phạm vi chưa được tuyên bố đóng:** báo cáo O-72, nghiệm thu đối tác phần O-72, công nợ BH và khoản hoàn chưa có bằng chứng chi ở mốc đang xét. Biên bản phối hợp chỉ chứa trường tối thiểu theo vai trò, không mở ảnh hoặc gửi hồ sơ thật.

### 8.6. Vì sao chọn thiết kế này?

1. **Tách hoạt động nguồn khỏi người gửi cuối:** B/G/A-IN/A-REG cùng tham gia nhưng trách nhiệm khác nhau. Ghi vai trò theo hoạt động giúp truy đúng nguồn cần đính chính, thay vì yêu cầu G sửa metadata mà G không sở hữu.
2. **Giữ hai chuỗi phiên bản:** IMG-72/v2 sửa nguồn B; REF-A72/v2 ghi kết luận A sau đối chiếu. Nhờ giữ cả v1 và căn cứ v2, có thể giải thích báo cáo 09:10 từng thấy tranh chấp mà không viết lại lịch sử thành “đã nhận v2”.
3. **Đếm độc lập trước khi nối:** năm lần nhận không phải năm dịch vụ. Sổ lần nhận, thông điệp, danh tính, phiên bản và nghĩa vụ tiền có hạt riêng, ngăn một phép nối nhiều phiên bản làm phí 1.000.000 bị nhân lên.
4. **Đóng theo bằng chứng và phạm vi:** liên kết đã khớp không xóa việc thiếu báo cáo, quyền hết hạn hoặc tiền còn phải thu. Tách sổ khách hàng và sổ đối tác giữ được khác biệt giữa đủ căn cứ phải trả, đã trả, dự kiến và khoản chưa nghiệm thu.

**Nhánh biên độc lập:** nếu ngay trước xác nhận 09:25, quyền của người duyệt liên kết bị thu hồi hoặc ánh xạ liên quan có bản mới ảnh hưởng phạm vi, chưa ghi REF-A72/v2 là đã xác minh. Giữ IMG-72/v2 đã nhận, v1 lịch sử và EX-72 có chủ; giao đầu mối còn quyền đối chiếu lại. Không coi việc chặn công bố dữ liệu là quyết định dừng chăm sóc; không đổi số phí chỉ để làm hàng đợi khớp. Nhánh này không cộng thêm lần nhận hay kết luận vào ca thành công.

### 8.7. Tiêu chí Given–When–Then cho sản phẩm mẫu

| Mã | Given — đầu vào đã có | When — hành động cần kiểm | Then — đầu ra phải quan sát được |
|---|---|---|---|
| SP-01 | RX-02 lưu MSG-72/IMG-72/v1 đang tranh chấp | Nhận lại đúng mã/nội dung ở RX-03 | Thêm lần nhận thứ ba, không thêm thông điệp logic, danh tính ảnh hoặc phí; EX-72 còn chủ |
| SP-02 | B cung cấp IMG-72/v2 và các ánh xạ/quyền còn hợp lệ | Người có quyền chấp nhận 09:25 | REF-A72/v2 trỏ O-72; giữ v1 và căn cứ thay thế; báo cáo 09:10 không bị sửa thành đã thấy v2 |
| SP-03 | Hai tham chiếu ảnh đã có, chỉ REP-71/v1 đã nhận | Lập BB-I07/v1 | Ghi một báo cáo đã có, O-72 còn việc có chủ và mốc 10:00; không nghiệm thu toàn bộ O-72 chỉ từ ACK |
| SP-04 | Đã giảm O-73, mới có phê duyệt hoàn NB 200.000 | Chốt sổ tiền khi chưa có xác nhận chi | 1.000.000 = 800.000 + 400.000 − 200.000; chưa ghi đã hoàn. Sau chứng từ thành công mới dùng 600.000 + 400.000, không chi lần hai khi phản hồi lặp |
| SP-05 | A được nhận/tra cứu trong phạm vi nhưng chưa được chuyển C; O-71 đã nghiệm thu đối tác | Có yêu cầu chuyển C và đối soát chi đối tác | Không chuyển, có chủ rà quyền; O-71 phải trả 350.000 nhưng đã trả 0, O-72 dự kiến 250.000 chưa đủ nghiệm thu; không cộng vào phí NB/BH |

## 9. Viện phí, tiền nhận và nghĩa vụ đối tác là các sổ riêng

### 9.1. Phí đã được chấp thuận trong ca

Toàn bộ giá/phân bổ giả lập, không phải biểu phí hay quyền lợi bảo hiểm thực tế. Căn cứ ghi nghĩa vụ do vai trò nghiệp vụ có quyền xác nhận, không phải metadata hoặc ACK.

| Chỉ định | Phí gốc | NB chịu | BH chịu | NB đã nộp | BH đã trả |
|---|---:|---:|---:|---:|---:|
| O-71 | 600.000 | 240.000 | 360.000 | 240.000 | 200.000 |
| O-72 | 400.000 | 160.000 | 240.000 | 160.000 | 0 |
| O-73 | 500.000 | 200.000 | 300.000 | 200.000 | 0 |
| **Tổng trước hủy** | **1.500.000** | **600.000** | **900.000** | **600.000** | **200.000** |

Khoản thu đã xác nhận thành công và phân bổ như bảng. Hủy O-73 giảm phí500.000 gồm NB200.000/BH300.000. Giữ dòng gốc và điều chỉnh tham chiếu, không xóa. BH chưa trả cho O-73 nên300.000 chỉ là giảm nghĩa vụ chưa thu, **không hoàn BH**.

Giả định hợp đồng khách hàng của ca chấp nhận phí O-71/O-72 trên sự kiện nguồn cung cấp dịch vụ đã được xác nhận sẵn. Báo cáo O-72 còn chờ không tự xóa phí đó. Nếu chính sách thực tế khác cần đặc tả khác; không áp ví dụ thành quy tắc phổ quát.

### 9.2. Trước và sau xác nhận hoàn

Nghĩa vụ còn **1.000.000=NB400.000+BH600.000**. BH đã trả200.000 nên phải thu400.000. NB đã nộp600.000 nên theo phê duyệt ca cần hoàn200.000 cho đúng người có quyền nhận gắn chứng từ gốc.

| Mốc | Phí ròng | Tiền nhận trừ hoàn xác nhận | Phải thu BH | Phải hoàn NB |
|---|---:|---:|---:|---:|
| Đã giảm phí, mới duyệt hoàn | 1.000.000 | 800.000 | 400.000 | 200.000 |
| Sau xác nhận hoàn thành công | 1.000.000 | 600.000 | 400.000 | 0 |

```text
Trước chi: 1.000.000 = 800.000 + 400.000 - 200.000
Sau chi:  1.000.000 = 600.000 + 400.000
Tiền thuần sau hoàn = NB 400.000 + BH 200.000 = 600.000
BH còn phải thu = 160.000 của O-71 + 240.000 của O-72 = 400.000
```

Công thức chỉ áp đúng phạm vi ca, không có ứng trước ngoài phạm vi hoặc khoản tiền khác. Không bù dư NB cho nợ BH để báo khớp.

Khi lệnh hoàn mất phản hồi, số đã hoàn theo sổ chưa tăng nếu chưa có bằng chứng đáng tin. Giữ hồ sơ chờ xác minh, tra giao dịch gốc theo quy trình được duyệt, không phát lệnh mới để “chắc chắn”. Đây là trạng thái đang ghi nhận, không khẳng định nguồn chi chắc chắn chưa trả.

### 9.3. Phải trả đối tác không cộng vào phí NB/BH

Hợp đồng đối tác giả lập dùng điều kiện nghiệm thu riêng:

| Phạm vi | Giá đối tác | Bằng chứng09:30 | Đối soát |
|---|---:|---|---|
| O-71 | 350.000 | Đầu ra hợp đồng đủ, vai trò có quyền đã nghiệm thu | Đủ căn cứ phải trả350.000; chưa có chứng từ chi nên đã trả0 |
| O-72 | 250.000 | Đã chấp nhận metadata ảnh nhưng thiếu báo cáo theo điều kiện hợp đồng | Giá dự kiến250.000, chưa đủ nghiệm thu để ghi nghĩa vụ hoàn tất |
| O-73 | 0 sau hủy | Hủy trước cung cấp, không phí hủy trong ca | Metadata trỏ nhầm không tạo khoản phải trả |

Không cộng350.000 hay250.000 vào1.000.000 phí NB/BH, cũng không tự trừ nợ B vào nợ BH với A. Giữ bên phải thu, bên phải trả, căn cứ và trạng thái tiền riêng. Thiếu dữ liệu các chi phí khác thì không kết luận lợi nhuận.

Số metadata tăng hoặc một gói gửi lại không thay số tiền. Sửa nhãn xuất xứ “nội bộ” thành “B tạo” cũng không tự chứng minh phải thu thêm hay hoàn tiền; cần căn cứ riêng.

## 10. Sửa sai đúng nơi và giữ cả hai chuỗi phiên bản

| Loại thay đổi | Minh họa | Ai có quyền | Cần giữ |
|---|---|---|---|
| Đính chính metadata nguồn | B sửa yêu cầu trong IMG-72/v2 | Nguồn phát hành B | v1/v2, lý do, quan hệ thay thế, người xác nhận |
| Đính chính ánh xạ A | Mã B đúng, A gắn nhầm lượt | Quản trị hồ sơ/liên kết A | Ánh xạ trước/sau, quyết định, hiệu lực, đối tượng ảnh hưởng |
| Thay bản báo cáo nguồn | B cung cấp REP-71/v2 được xác nhận phát hành | Nguồn báo cáo B | Bản cũ/mới và người nhận thông báo đúng quyền |

Đính chính metadata không tự chứng minh bộ ảnh đã đổi. Khi nguồn khai báo một danh tính khác, phải xử lý định danh/quan hệ theo căn cứ mới, không tự coi là sửa tên. Bài không mở ảnh để phân loại; chủ thể có thẩm quyền cung cấp dữ kiện cần thiết.

Kết luận “A nhận v1 lúc09:02” vẫn đúng như lịch sử sau khi v1 được thay. Không sửa thành A nhận v2 lúc09:02. Thời điểm nguồn, nhận và chấp nhận phải giữ riêng.

Nếu báo cáo thay thế, người từng nhận v1 không mặc nhiên được nhận v2. Cần kiểm mục đích, vai trò và hiệu lực quyền hiện tại. Quyền đã hết không cho phép gửi bản mới để “cập nhật”; việc thông báo có chủ xử lý và không xóa dấu vết đã xem trước đó.

Cùng khóa thông điệp nhưng khác nội dung là **xung đột**, không phải gửi lặp bình thường. Giữ bằng chứng và lập ngoại lệ để chủ nguồn xác minh gửi nhầm/đính chính/vi phạm hợp đồng. Bản cũ đến muộn không được kéo hiện hành lùi lại. Chưa biết thứ tự có thẩm quyền thì giữ chưa kết luận thay vì lấy giờ nhận gần nhất làm đúng.

## 11. Ngoại lệ phải có chủ và điều kiện đóng

| Ngoại lệ | Điều thiếu/mâu thuẫn | Chủ theo dõi | Kết luận dữ liệu an toàn |
|---|---|---|---|
| Chỉ biết G gửi | Chưa xác minh nguồn tạo/phát hành | Tiếp nhận A cùng đầu mối nguồn | Giữ G là nguồn chuyển, không tự điền tác giả |
| Tên giống, mã chưa khớp | Chưa có ánh xạ được duyệt | Quản trị hồ sơ A | Không tự gộp |
| Đúng người, sai lượt/yêu cầu | Quan hệ chưa nhất quán | Quản trị liên kết và nguồn liên quan | Không công bố liên kết sai; sửa đúng nơi sở hữu |
| Tham chiếu báo không khả dụng | Chưa có căn cứ tra cứu theo quyền | Đầu mối dữ liệu A | Không tự tạo bản thay hoặc báo đủ đầu ra |
| Có tham chiếu ảnh, thiếu báo cáo | Hai vòng đời khác nhau | Điều phối A/nguồn phát hành B | Giữ nghĩa vụ báo cáo mở |
| Cùng khóa khác nội dung | Mâu thuẫn hợp đồng gửi lặp | Đầu mối tích hợp/quản trị nguồn | Giữ dấu vết, chưa ghi đè |
| Quyền hết sau tiếp nhận | Người nhận không còn phạm vi | Quản lý quyền A | Chặn truy cập mới; rà soát bản nhận riêng |
| Đề nghị chuyển sang C | Chưa có phạm vi cho phép | Chủ hồ sơ/quản lý quyền | Không chuyển tiếp |
| Đề xuất phí mới do đính chính | Chưa có căn cứ tài chính mới | Viện phí A | Giữ đề xuất để xác minh, không đảo khoản chưa ghi |
| Hoàn chưa rõ kết quả | Chưa đối chiếu giao dịch gốc | Viện phí A | Giữ chờ xác minh, không chi lặp/báo đã hoàn |

Đóng không phải làm hết cảnh báo. Cần kết luận đúng thẩm quyền, bản hiện hành phản ánh kết luận, bản cũ còn truy vết, kiểm tra lại và bằng chứng thông báo trong phạm vi được phép. Phần chưa đủ tiếp tục mở với chủ và mốc rà soát.

Ngoại lệ liên kết có thể đóng trong khi báo cáo hoặc công nợ mở hợp lệ. Báo cáo tổng hợp phải nói “đã khớp liên kết” thay vì “mọi nghĩa vụ hoàn tất”.

## 12. Ba lớp bằng chứng không thay cho nhau

### 12.1. Nhật ký nghiệp vụ

Nhật ký phải trả lời ai đề xuất/chấp nhận/đính chính, đối tượng nào đổi, vì sao và hiệu lực khi nào. Ghi “admin sửa ảnh” không đủ: cần phân biệt B phát hành IMG-72/v2 với A duyệt REF-A72/v2. Hai hoạt động có hai trách nhiệm, hai chuỗi phiên bản.

Trường truy vết gồm mã sự kiện, vai trò/người, tổ chức, đối tượng/phiên bản nguồn, chỉ mục/phiên bản, quyết định, ngoại lệ, kết quả và mốc thời gian. Không đưa toàn bộ nội dung chuyên môn vào nhật ký.

### 12.2. Nguồn gốc phiên bản

Nguồn gốc giải thích hoạt động nào tạo/sửa phiên bản nào từ căn cứ gì, người/tổ chức giữ vai trò nào. Nhãn chung “EXTERNAL” không thay chuỗi mã có loại/phạm vi.

FHIR R4 `Provenance` mô hình hóa hoạt động tạo/sửa phiên bản cùng thực thể và vai trò liên quan; tham chiếu cần đủ rõ để phân biệt đích. Bài chỉ mượn ý nghĩa nguồn gốc dữ liệu, không coi metadata là kết luận pháp lý về trách nhiệm. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html).

### 12.3. Truy cập và công bố

Nhật ký truy cập cho biết ai yêu cầu xem/xuất/sửa, đối tượng/phạm vi, được phép hay từ chối và thời điểm. Bản tổng hợp vận hành chỉ chứa trường cần cho vai trò được giao; không cho mọi nhân viên xem toàn bộ audit.

FHIR R4 `AuditEvent` phục vụ sự kiện kiểm toán an toàn thông tin; `Provenance` giải thích cách bản ghi hình thành. Hai loại giao nhau nhưng không thay nhau, cũng không thay chứng từ tiền. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Người kiểm tra cần tái dựng được A nhận gì từ G, B khai báo gì, ai A chấp nhận liên kết, bản nào từng công bố, ai được xem, bản nào thay bản nào và tiền có thay bằng chứng từ riêng không.

## 13. Màn hình và báo cáo không gây hiểu nhầm nguồn

Mẫu thông tin quản trị, không phải địa chỉ tải hoặc chuỗi kết nối:

```text
Chỉ mục: A:REF-A72/v2
Tham chiếu nguồn: B:IMG-72/v2
Nguồn tạo/phát hành: ORG-B — đã đối chiếu trong phạm vi ca
Nguồn chuyển: ORG-G/G-HUB
Nhận v2: 09:20; chấp nhận liên kết: 09:25
Liên kết hiện hành: A:P-71 / A:E-71 / A:O-72
Lịch sử chỉ mục: có, tra theo quyền
Báo cáo O-72: chưa có bản phát hành; điều phối A theo dõi
Quyền sử dụng: kiểm theo vai trò/mục đích tại lần truy cập
Tài chính: không kết luận từ dòng này
```

Nếu vai trò không cần một trường, không trả trường chỉ vì nó có trong gói gốc. Dữ kiện chưa xác minh được đánh nhãn riêng, không để cùng hình thức với kết luận đã duyệt.

| Báo cáo | Một dòng là | Tổng kiểm soát ca | Bẫy |
|---|---|---|---|
| Tiếp nhận | Một lần nhận | 5 | Coi5 là số dịch vụ |
| Thông điệp | Một danh tính tại nguồn gửi | 4 | Gộp MSG-72/73 vì cùng IMG-72 |
| Đối tượng ảnh | Một danh tính nguồn | 2 | Đếm v1/v2 thành hai bộ |
| Metadata nguồn lịch sử | Một bản nguồn | 3 | Nối phí qua mọi phiên bản rồi cộng |
| Chỉ mục ảnh A | Một chỉ mục hiện hành | 2 | Trộn chỉ mục báo cáo thành ảnh thứ ba |
| Báo cáo cần theo dõi | Một nghĩa vụ trên yêu cầu | 1 đã có/1 mở | Cho đủ vì có2 tham chiếu ảnh |
| Viện phí | Một nghĩa vụ/chứng từ đúng phạm vi | Phí ròng1.000.000 | Coi tiền đang giữ là phí |

Trước khi ghép báo cáo, tổng hợp đúng hạt dữ liệu rồi nối theo quan hệ đã công bố. Không loại dòng cùng số tiền để chữa nhân bản vì hai dịch vụ hợp lệ có thể cùng giá. Mốc chốt, phiên bản ánh xạ, nguồn và phần thiếu căn cứ phải hiện trên báo cáo dùng để nghiệm thu.

## 14. Quy tắc và tiêu chí kiểm chứng

| Mã | Dữ kiện/biến cố | Kết quả quan sát được |
|---|---|---|
| AC-01 | G chuyển IMG-71 do B tạo/phát hành | A ghi B/G theo vai trò riêng; không đổi nguồn tạo thành A/G |
| AC-02 | Chỉ biết nguồn chuyển G | Có ngoại lệ xác minh/chủ, không tự điền nguồn tạo |
| AC-03 | RX-03 lặp đúng MSG-72 | Thêm lần nhận, không thêm thông điệp/đối tượng/phí; EX-72 còn chủ |
| AC-04 | IMG-72/v1 trỏ O-73 đã hủy | Chưa công bố hợp lệ; không tạo yêu cầu mới cho khớp |
| AC-05 | B cung cấp v2 đúng căn cứ | Giữ v1, chấp nhận mới theo quyền/ánh xạ, đúng O-72 |
| AC-06 | v1 đến lại sau v2 | Lưu nhận cũ, không hạ bản hiện hành |
| AC-07 | Nhận REP-71/v1 | Thêm báo cáo riêng; không tăng ảnh hoặc đóng báo cáo O-72 |
| AC-08 | Hai người sửa trên bản cũ | Chỉ thay đổi đủ điều kiện phiên bản có hiệu lực; còn lại vào xác minh |
| AC-09 | Vai trò viện phí không có quyền ảnh | Chỉ thấy trường phối hợp cần thiết; phần vượt quyền bị từ chối/audit |
| AC-10 | Thiếu báo cáo, yêu cầu nghiệm thu tất cả | Không kết luận O-72 đủ nếu điều kiện hợp đồng chưa đủ |
| AC-11 | Hủy O-73, mới duyệt hoàn | Phí1.000.000, tiền800.000, phải thuBH400.000, phải hoànNB200.000 |
| AC-12 | Xác nhận chi200.000 thành công | Tiền thuần600.000, phải thu400.000; chỉ một giao dịch hoàn |
| AC-13 | Đối soát đối tác09:30 | O-71 đủ căn cứ350.000 chưa trả; O-72 dự kiến250.000 còn chờ |
| AC-14 | Đề nghị gửi sang C ngoài quyền | Không chuyển tiếp, có chủ rà quyền |
| AC-15 | Báo cáo chốt09:10, v2 nhận09:20 | Bản09:10 giữ tranh chấp theo dữ kiện từng thấy, không viết lại |

Mỗi kiểm thử cần trạng thái bắt đầu, dữ liệu nguồn, vai trò và mốc. Các nhánh hủy/đổi ở ca độc lập không được cộng dồn vào nhau trừ khi đề định nghĩa chúng là chuỗi chung.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Một cột nguồn chứa người gửi cuối | G bị coi là tác giả | Tách nguồn theo hoạt động/đối tượng |
| Mọi bản nhập mang tên A | Nội địa hóa sai xuất xứ | Giữ B tạo/phát hành, A lập chỉ mục |
| Nối tên/ngày hẹn gần nhất | Sai người/lượt | Ánh xạ có loại mã/nguồn/phạm vi và kiểm quan hệ |
| Một lần nhận là một bộ ảnh | Đếm trùng do retry/bản sửa/báo cáo | Tách sổ lần nhận/thông điệp/danh tính/phiên bản |
| Sửa thẳng metadata B ở A | Mất chứng cứ và sai trách nhiệm | Đính chính đúng nguồn/đúng quyền |
| Có ảnh là đủ báo cáo | Mất việc phát hành còn chờ | Hai trục và điều kiện nghiệm thu riêng |
| Quyền nhận là quyền chuyển tiếp | Sai mục đích/đối tượng nhận | Kiểm hành động/phạm vi/mục đích/hiệu lực |
| Bản cũ đến muộn ghi đè | Mất đính chính đã nhận | Theo nguồn/phiên bản, giữ xung đột |
| Sửa chỉ mục sinh phí | Thu trùng thiếu căn cứ | Phí theo dịch vụ/chứng từ duyệt riêng |
| Giảm BH là hoàn BH | Chi cho bên chưa trả | Tách nghĩa vụ, phải hoàn và thực chi theo bên |
| Nghiệm thu là đã trả đối tác | Sai dòng tiền | Phải trả khác đã trả, cần chứng từ |
| Đóng ngoại lệ là xóa lịch sử | Không biết ai thấy bản nào | Giữ phiên bản/kết luận/audit theo quyền |

## Bài thực hành

Bốn ca riêng, không cộng vào ca A/B/G hay vào nhau. Không mở hoặc gửi dữ liệu thật; đầu ra chỉ là bảng phân tích.

### Bài A — Người chuyển không phải người tạo

A nhận PK-EX-A từ G. Metadata khai báo B tạo, D phát hành, A-REG tạo chỉ mục. B/D là hai tổ chức khác nhau. Đã có bằng chứng nhận diện G trong phạm vi tiếp nhận nhưng chưa xác minh quan hệ B–D hoặc quyền D phát hành IMG-X/v1. Người nhập muốn điền mọi trường là G.

Yêu cầu: lập bảng năm lớp nguồn, phân biệt quan sát/khai báo/đã xác minh; xác định điều thiếu và chủ việc; nêu điều được ghi ngay, điều chưa công bố và vì sao không đổi B/D thành G.

### Bài B — Ba lần nhận không phải ba dịch vụ

O-EX-B thuộc E-EX-B/P-EX-B; ánh xạ và quyền tiếp nhận đã hợp lệ. Một danh tính B:IMG-X có v1 qua M-X nhận10:00, cùng mã/nội dung M-X nhận lại10:02. M-Y nhận10:05 chứa v2 do đúng nguồn đính chính một trường hành chính của v1, không đối tượng hoặc hoạt động mới. A chấp nhận v1 rồi v2 và giữ cả hai chỉ mục lịch sử. Chưa có báo cáo.

Yêu cầu:

1. Đếm lần nhận, thông điệp, danh tính ảnh, metadata lịch sử/hiện hành và chỉ mục lịch sử/hiện hành.
2. Nêu dữ kiện thiếu để báo đủ báo cáo.
3. Viết ba tiêu chí về gửi lặp, v1 đến sau v2, đề xuất phí mới do v2.

### Bài C — Hủy một yêu cầu, không hoàn bên chưa trả

Phí gốc900.000: NB360.000/BH540.000. NB đã nộp360.000; BH trả100.000 thuộc dịch vụ còn hiệu lực. Một yêu cầu giá300.000 hủy hợp lệ trước cung cấp, không phí hủy; NB120.000/BH180.000. NB120.000 đã nằm trong360.000 thu; chưa nhận BH cho phần hủy. Đã duyệt hoànNB120.000, chưa xác nhận chi. Không ứng trước ngoài phạm vi hay tiền khác.

Yêu cầu: lập bảng nghĩa vụ hiện hành/tiền/phải thu/phải hoàn từng bên trước và sau chi thành công; giải thích BH180.000 không phải tiền hoàn; nêu vì sao thêm metadata không thay tiền.

### Bài D — Bản sửa và quyền hết hiệu lực

A chấp nhận B:IMG-Z/v1, tạo A:REF-Z/v1 lúc11:00. B phát hành metadata v2 lúc11:10 sửa yêu cầu tham chiếu; A nhận11:15. Không có bộ đối tượng mới. Quyền tra cứu U hết11:12; quản trị liên kết V vẫn có quyền nhưng chưa chấp nhận v2. Báo cáo A chốt11:05 chỉ thấy v1. Không căn cứ tài chính mới.

Yêu cầu: lập chuỗi mốc/nguồn/nhận/chấp nhận; điều không được ghi ngược vào báo cáo11:05; ai sửa B/ai xác nhận A; U có được nhận tham chiếu v2 theo dữ kiện không; bằng chứng đóng việc và ranh giới chặn mới/xóa bản sao; tác động phí.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành A–D</summary>


- **A:** G là nguồn chuyển đã nhận diện; B/D là nguồn tạo/phát hành được khai báo nhưng quan hệ còn cần xác minh; A-REG là nguồn chỉ mục. Lưu lần nhận/ngoại lệ, không công bố B/D đã xác minh hoặc đổi thành G. Chủ tiếp nhận A điều phối xác minh với quản trị nguồn/quyền theo ca.
- **B:** 3 lần nhận,2 thông điệp,1 danh tính ảnh,2 metadata lịch sử/1 hiện hành;1 chỉ mục có2 phiên bản lịch sử/1 hiện hành. Báo cáo chưa nhận. Gửi lặp không thêm đối tượng; bản cũ không đè v2; phí mới phải có căn cứ, không đảo khoản chưa ghi.
- **C:** Phí ròng600.000=NB240.000+BH360.000. Trước chi, tiền460.000=NB360.000+BH100.000; phải thuBH260.000, phải hoànNB120.000. Đối chiếu `600.000=460.000+260.000−120.000`. Sau chi, tiền340.000=NB240.000+BH100.000, phải thu260.000, phải hoàn0: `600.000=340.000+260.000`. BH180.000 chưa thu chỉ giảm nghĩa vụ, không tiền chi; metadata là hạt khác chứng từ.
- **D:** Giữ v1 từng chấp nhận, v2 nguồn11:10/nhận11:15 và việc V còn đối chiếu. Không ghi báo cáo11:05 đã thấy v2. B sở hữu nguồn; V xác nhận liên kết A theo quyền. U hết quyền nên không tự nhận tham chiếu v2 vì từng xem v1. Đóng cần kết luận, chỉ mục đúng, lịch sử, kiểm tra lại và thông báo đúng phạm vi; chặn mới không chứng minh mọi bản sao đã xóa. Không căn cứ tiền mới thì không tự đổi phí/thu/hoàn.


**Bổ sung đầu ra A — năm lớp nguồn và mức xác minh:**

| Lớp nguồn | Ghi nhận đúng trong ca A | Mức bằng chứng và việc cần giữ |
|---|---|---|
| Tạo đối tượng | B | Metadata khai báo; chưa tự gắn nhãn đã xác minh nguồn tạo chỉ vì đã nhận diện G |
| Phát hành | D | Metadata khai báo; chưa đủ căn cứ D được phát hành IMG-X/v1 hoặc quan hệ B–D |
| Chuyển tiếp | G | Đã nhận diện trong đúng phạm vi tiếp nhận; không mở rộng kết luận sang quyền phát hành hoặc chuyển tiếp ngoài phạm vi |
| Tiếp nhận | A | A quan sát việc nhận PK-EX-A và ghi sự kiện tiếp nhận của mình; sự kiện này không xác minh xuất xứ B/D |
| Tạo chỉ mục | A-REG | Giữ vai trò tạo chỉ mục nội bộ và người thực hiện theo quyền; không trở thành tác giả IMG-X |

A được ghi ngay sự kiện nhận, điều metadata khai báo và ngoại lệ chưa đủ bằng chứng. Chủ tiếp nhận A phối hợp quản trị nguồn/quyền làm rõ quan hệ B–D và căn cứ phát hành; cho tới đó không công bố liên kết/nguồn như đã xác minh. Điều chưa biết được giữ thành điều chưa biết, không đổi thành G để lấp trường bắt buộc.

**Bổ sung đầu ra B — ba tiêu chí kiểm chứng:**

| Given | When | Then |
|---|---|---|
| M-X/v1 đã được nhận và liên kết đúng | Cùng M-X/cùng nội dung đến lại | Tăng số lần nhận từ 1 lên 2, số thông điệp vẫn 1; không thêm danh tính hoặc phí |
| v2 đã được A chấp nhận hợp lệ | v1 được gửi đến muộn | Giữ dấu vết nhận cũ, hiện hành vẫn v2; không suy đúng phiên bản từ giờ nhận gần nhất |
| v2 chỉ đính chính hành chính, không hoạt động mới | Có đề xuất thu thêm theo v2 | Giữ đề xuất để xác minh, không ghi phí nếu thiếu căn cứ; đề xuất chưa ghi sổ không cần bút toán đảo |

**Bổ sung đầu ra C — bảng theo bên:**

| Mốc | Bên | Nghĩa vụ hiện hành | Tiền thuần đã xác nhận | Phải thu | Phải hoàn còn lại |
|---|---|---:|---:|---:|---:|
| Đã giảm phí, chưa chi hoàn | NB | 240.000 | 360.000 | 0 | 120.000 |
| Đã giảm phí, chưa chi hoàn | BH | 360.000 | 100.000 | 260.000 | 0 |
| Sau chi hoàn thành công | NB | 240.000 | 240.000 | 0 | 0 |
| Sau chi hoàn thành công | BH | 360.000 | 100.000 | 260.000 | 0 |

Bảng giữ BH đã trả 100.000 ở phần dịch vụ còn hiệu lực, không đem giảm lần nữa. Không bù 120.000 dư NB vào 260.000 BH còn nợ; người có quyền nhận hoàn và khoản thu gốc phải truy được. Phí ròng không giảm lần hai khi chi hoàn, vì bút toán giảm phí đã ghi trước đó.

**Bổ sung đầu ra D — dòng thời gian và điều kiện đóng:** A đã chấp nhận v1 lúc 11:00; ảnh chụp 11:05 chỉ có v1; B phát hành v2 lúc 11:10; quyền U hết 11:12; A nhận v2 lúc 11:15, chưa có mốc V chấp nhận. Không điền mốc cuối bằng giờ nhận. V chỉ chấp nhận sau đối chiếu phiên bản, ánh xạ và quyền; nếu được chấp nhận thì lưu chỉ mục mới, quan hệ thay thế và kết quả đọc lại, đồng thời xử lý thông báo đúng quyền. Lịch sử U từng có quyền không cấp quyền hiện tại. Chặn truy cập mới chỉ là phạm vi kiểm soát hiện có; muốn kết luận xử lý bản sao cần bằng chứng riêng từ đúng đầu mối.

</details>

## 15. Những câu hỏi cần chốt với các bên

1. Mỗi loại đối tượng xác định nguồn tạo/phát hành/chuyển/chỉ mục bằng loại mã nào?
2. Bằng chứng cho nhãn “đã xác minh nguồn” là gì; thiếu thì ai theo dõi?
3. Ánh xạ ngoài–trong có phạm vi, hiệu lực, người duyệt và đính chính ra sao?
4. Cổng tiếp nhận được lưu gì khi chưa đủ quyền công bố; vai trò nào thấy từng trường?
5. Cùng thông điệp/cùng danh tính/cùng phiên bản được nhận diện thế nào; cùng khóa khác nội dung đi đâu?
6. Ai giữ báo cáo thiếu khi tham chiếu ảnh đã nhận; hợp đồng nghiệm thu từng phần yêu cầu gì?
7. Sửa nguồn hay sửa ánh xạ; cần kiểm lại chỉ mục, quyền, báo cáo và số liệu nào?
8. Xem, xuất, chuyển tiếp và đọc audit có quyền riêng ra sao; ai xử lý quyền đã đổi?
9. Báo cáo có mốc chốt, phiên bản ánh xạ, dữ kiện từng thấy và việc còn mở không?
10. Căn cứ phí khách hàng, nghĩa vụ BH, nghiệm thu và trả đối tác khác nhau ở đâu?
11. Hoàn chưa rõ kết quả do ai giữ, tra giao dịch nào, khi nào mới ghi tiền ra?
12. Chỉ số nào giúp phát hiện sai xuất xứ/mất chủ việc mà không khuyến khích đóng hàng đợi cho đủ tỷ lệ?

Đầu ra BA nên là hợp đồng dữ liệu có ranh giới nguồn, từ điển định danh, trạng thái từng trục, ma trận quyền, sổ ngoại lệ và bộ ca kiểm chứng. Một gói đến nơi không thay các sản phẩm đó.

## Câu hỏi tự kiểm tra

1. Vì sao cổng G được nhận diện hợp lệ vẫn chưa chứng minh G là tác giả hoặc nguồn có quyền phát hành đối tượng?
2. Khi B vừa đính chính metadata nguồn còn A chưa chấp nhận liên kết mới, có thể gọi mọi dữ liệu ở A là đã cập nhật đúng chưa? Vì sao?
3. Khác biệt nào giữa khả năng tra cứu tham chiếu, đủ bản báo cáo và quyền người dùng hiện tại?
4. Vì sao thông điệp MSG-72 và MSG-73 không được gộp như một lần gửi lại dù cùng nhắc IMG-72?
5. Một khoản giảm nghĩa vụ BH chưa thu có thể dùng làm bằng chứng cơ sở đã chi hoàn BH không? Cần tách những sổ nào?
6. Sau khi khóa truy cập mới, vì sao chưa được ghi đã xóa mọi bản sao hoặc đã hoàn tất mọi nghĩa vụ?

<details>
<summary>Đáp án gợi ý cho sáu câu tự kiểm tra</summary>

1. Nhận diện G xác minh một vai trò trong hoạt động chuyển đang quan sát, không xác minh việc tạo/phát hành của B hay D. Phải giữ riêng khai báo nguồn, căn cứ xác minh và trách nhiệm từng hoạt động; điền G vào mọi trường làm mất xuất xứ.
2. Chưa. B có thể đã phát hành v2 nhưng A mới chỉ nhận nó hoặc còn đối chiếu; chuỗi nguồn và chuỗi chỉ mục có mốc/quyền riêng. Giữ v1 lịch sử và việc xem lại, không giả rằng A đã xác nhận v2 tại giờ nhận.
3. Khả năng tra cứu mô tả tình trạng của tham chiếu; đủ báo cáo phụ thuộc bản phát hành và điều kiện nghiệm thu; quyền sử dụng phụ thuộc vai trò, mục đích, hành động và hiệu lực tại lần truy cập. Đạt một điều không kéo theo hai điều còn lại.
4. Hai mã đó mang hai nội dung và hai phiên bản nguồn khác nhau, v1 và v2. Chỉ RX-02/RX-03 mới lặp đúng MSG-72. Trộn hai loại sẽ làm mất đính chính hoặc đếm sai số thông điệp; giữ sổ lần nhận và sổ thông điệp riêng.
5. Không. Giảm BH chưa thu làm giảm nghĩa vụ/phải thu, không có tiền đã nhận để chi lại trong phạm vi đó. Tách phí, phân bổ NB/BH, tiền thu/hoàn đã xác nhận và phải thu/phải trả; phải trả đối tác cũng là sổ khác.
6. Khóa chỉ chặn các truy cập mới trong phạm vi hệ thống kiểm soát, không chứng minh bên nhận chưa từng tải hay đã xử lý bản sao. Cần đầu mối có quyền, phạm vi xử lý và xác nhận riêng; báo cáo, nghiệm thu và công nợ cũng cần bằng chứng của từng luồng.

</details>

## Checklist trước khi xuất bản

- [ ] Tách đủ năm lớp nguồn và phân biệt thông tin được khai báo với phần đã có bằng chứng xác minh.
- [ ] Mã đi cùng loại, nguồn cấp, phạm vi và phiên bản; không nối chỉ bằng tên hoặc ngày hẹn.
- [ ] Giữ riêng metadata nguồn B và chỉ mục A, bao gồm bản cũ, căn cứ đính chính và mốc chấp nhận.
- [ ] Sổ ca kiểm đúng 5 lần nhận/4 thông điệp/2 danh tính ảnh/3 metadata lịch sử/2 hiện hành.
- [ ] Chỉ mục báo cáo không cộng vào số chỉ mục ảnh; O-72 thiếu báo cáo vẫn có chủ và mốc rà soát.
- [ ] Mermaid, các bảng và nhánh gửi lặp/cùng khóa khác nội dung dẫn tới kết luận có thể kiểm chứng, không tự ghi đè.
- [ ] Quyền xem, xuất, chuyển tiếp, sửa liên kết và đọc audit được kiểm riêng tại thời điểm thao tác.
- [ ] Quyền hết hoặc đề nghị chuyển C ngoài phạm vi không bị bỏ qua vì gói đã từng được nhận.
- [ ] Ảnh chụp 09:10 không chứa v2 nhận 09:20; biên bản 09:30 không tự gán giờ chi hoàn chưa được cung cấp.
- [ ] Tách trước hoàn 1.000.000 = 800.000 + 400.000 − 200.000 và sau xác nhận 1.000.000 = 600.000 + 400.000, không hoàn BH chưa trả.
- [ ] Giữ O-71 phải trả đối tác 350.000 nhưng đã trả 0 và O-72 dự kiến 250.000 chưa đủ nghiệm thu; không cộng vào phí NB/BH.
- [ ] Có đủ bài tập và tự kiểm với đáp án khớp/ẩn, nguồn chính thức về mô hình dữ liệu; không ảnh thật, thao tác thiết bị hoặc nội dung lâm sàng.

## Ghi nhớ

Điểm cốt lõi là **nguồn chuyển không trở thành nguồn tạo, chỉ mục không thay tài liệu nguồn, nhận metadata không thay nghiệm thu và bản mới không tự tạo phí**. Năm lần nhận trong ca chỉ dẫn tới hai danh tính tham chiếu ảnh, một báo cáo đã có và một báo cáo còn theo dõi. Giữ các ranh giới ấy giúp mô tả luồng có trách nhiệm, quyền và bằng chứng thay vì chỉ trạng thái “đã nhập”.

## Tài liệu tham khảo

Các nguồn dùng cho **mô hình dữ liệu**, không xác lập chính sách ca, quyền tại cơ sở thật hoặc thanh toán. Triển khai cần chốt phiên bản chuẩn và khả năng hỗ trợ của từng hệ thống.

1. [HL7 FHIR R4 — ImagingStudy](https://hl7.org/fhir/R4/imagingstudy.html): thông tin study/tham chiếu, không đồng nhất metadata với nội dung ảnh đã đủ.
2. [HL7 FHIR R4 — DocumentReference](https://hl7.org/fhir/R4/documentreference.html): chỉ mục và nguồn gốc tài liệu so với bản tham chiếu.
3. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): ranh giới báo cáo và liên kết với yêu cầu/dữ liệu liên quan, không diễn giải kết luận.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): hoạt động, thực thể, vai trò và phiên bản đích trong nguồn gốc.
5. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): sự kiện truy cập/công bố và kiểm toán quyền, không thay chứng từ.
