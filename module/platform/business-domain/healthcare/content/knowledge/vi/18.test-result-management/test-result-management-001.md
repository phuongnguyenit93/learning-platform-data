# Phân biệt chỉ số kết quả, báo cáo tổng hợp và tệp đính kèm

> **Trọng tâm bài học:** Phân biệt mục kết quả có cấu trúc, báo cáo chốt một tập phiên bản và tệp thể hiện để biết chính xác dữ liệu nào đã được nhận, công bố và cung cấp. **Nguyên tắc cốt lõi:** Mỗi đối tượng có định danh, nguồn, phiên bản và quyền riêng; phải đối chiếu các liên kết đó trước khi phát hành hoặc tải, không suy trạng thái hay phí từ sự tồn tại của một tệp.

## Mục tiêu học tập

Người học cần làm được các việc sau với một bộ dữ liệu giả lập:

- Phân loại một bản ghi là mục kết quả, báo cáo hay tệp đính kèm và nêu được căn cứ.
- Vẽ quan hệ giữa yêu cầu dịch vụ, các mục kết quả, báo cáo và tệp mà không làm mất phiên bản.
- Xác định nguồn có thẩm quyền cho từng loại thông tin, thay vì lấy một nguồn làm đúng cho mọi trường.
- Thiết kế quy tắc công bố, sửa đổi và thu hồi ở mức hành chính có kiểm quyền và lưu vết.
- Đối chiếu phiên bản hiển thị, phiên bản tải xuống và khoản phí dịch vụ mà không đếm trùng.

> **Phạm vi bài học:** Quản lý dữ liệu hành chính trong BUSINESS_DOMAIN_HEALTHCARE, từ hồ sơ, lịch, lượt, yêu cầu dịch vụ đến kết quả và viện phí/bảo hiểm. Tất cả mã, giá trị và khoản tiền dưới đây đều giả lập. Bài chỉ bàn về cấu trúc dữ liệu, quan hệ, quyền, phát hành, đối chiếu và phiên bản; không mô tả đối tượng hay kỹ thuật xét nghiệm, không đưa giá trị lâm sàng, khoảng tham chiếu hoặc hướng dẫn diễn giải, chẩn đoán, điều trị.

## 1. Vấn đề nghiệp vụ: cùng một màn hình nhưng không phải cùng một đối tượng

Một màn hình quản lý kết quả có thể hiển thị ba thứ cạnh nhau:

- Một dòng có mã trường `TRUONG-A` và giá trị trừu tượng `TOKEN-A`.
- Một báo cáo có mã `BC-A01`, tập hợp các dòng đã được phép công bố cho yêu cầu `YC-A01`.
- Một tệp `ban-the-hien-a01.pdf` mà người được cấp quyền có thể tải xuống.

Nếu gộp cả ba thành một bản ghi có trường `result_file`, hệ thống khó trả lời: dòng nào đã sửa, báo cáo nào đã phát hành, tệp nào thể hiện bản cũ, ai được xem, phí gắn với dịch vụ nào, và hai lần nhận dữ liệu có phải là hai kết quả khác nhau hay chỉ là gửi lại cùng thông điệp.

Trong bài này, ba khái niệm được dùng theo mô hình nghiệp vụ sau:

1. **Chỉ số kết quả:** một mục dữ liệu kết quả có cấu trúc, có mã định danh, mã trường, giá trị trừu tượng, ngữ cảnh và phiên bản. Để tránh nhầm với chỉ tiêu quản trị như tỷ lệ hoàn thành, phần sau gọi ngắn là **mục kết quả**.
2. **Báo cáo tổng hợp:** một đối tượng nghiệp vụ tập hợp các mục kết quả, gắn với phạm vi công bố và một lần phát hành. “Tổng hợp” ở đây là tập hợp có tổ chức, không mặc nhiên là phép cộng, số trung bình hay báo cáo thống kê toàn cơ sở.
3. **Tệp đính kèm:** một đối tượng tài liệu số có nội dung byte, định dạng, vị trí lưu trữ và chính sách truy cập. Tệp có thể thể hiện một phiên bản báo cáo, hoặc làm tài liệu hỗ trợ theo một quan hệ được khai báo rõ.

Điểm cốt lõi: **mục kết quả mang dữ liệu có cấu trúc; báo cáo mang tập hợp và trách nhiệm phát hành; tệp mang một tài liệu số cụ thể**. Ba thứ có quan hệ nhưng không thay thế định danh của nhau.

Các kỹ thuật BA tổng quát như khai thác yêu cầu, mô hình hóa bên liên quan và viết tiêu chí chấp nhận đã nằm trong BUSINESS_ANALYSIS. Bài này tập trung vào quyết định nghiệp vụ riêng của việc quản lý ba đối tượng trên.

## 2. So sánh ba đối tượng

| Tiêu chí | Mục kết quả có cấu trúc | Báo cáo tổng hợp | Tệp đính kèm |
|---|---|---|---|
| Câu hỏi chính | Trường dữ liệu nào mang giá trị nào, từ đâu, ở phiên bản nào? | Những mục nào được tập hợp và đã được công bố trong lần nào? | Tài liệu số nào đang được lưu, liên kết và cung cấp? |
| Định danh ví dụ | `KQ-A01` và phiên bản `KQ-A01:1` | `BC-A01` và phiên bản `BC-A01:1` | `TEP-A01` |
| Nội dung chính | Mã trường, giá trị trừu tượng, nguồn, ngữ cảnh | Danh sách tham chiếu phiên bản mục kết quả, trạng thái và dấu vết phát hành | Định dạng khai báo, kích thước, dấu kiểm tra toàn vẹn, khóa lưu trữ |
| Đơn vị quản lý | Một mục dữ liệu | Một lần tập hợp/công bố trong phạm vi xác định | Một nội dung tệp bất biến theo chính sách của bài |
| Quan hệ với quyền | Xem/sửa theo phạm vi dữ liệu và trạng thái | Soạn, kiểm tra hành chính, phát hành, thay thế, thu hồi | Tải/xem theo quyền của tài liệu và đối tượng liên quan |
| Thay đổi được theo dõi bằng | Phiên bản mục mới, lý do và nguồn sửa | Phiên bản báo cáo mới hoặc sự kiện trạng thái | Tệp mới nếu nội dung byte thay đổi |
| Không thể suy ra chỉ từ nó | Toàn bộ tập hợp đã công bố | Người xem đã tải được đúng tệp hay chưa | Dữ liệu có cấu trúc đã được công nhận hoặc phí đã thanh toán |

Các định danh trong bảng là quy ước riêng của tình huống. Đây không phải tên trường bắt buộc của một chuẩn trao đổi dữ liệu.

### 2.1. Vì sao một mục kết quả không phải một báo cáo?

Giả sử báo cáo `BC-A01:1` gồm hai mục:

| Phiên bản mục | Mã trường | Giá trị giả trừu tượng |
|---|---|---|
| `KQ-A01:1` | `TRUONG-A` | `TOKEN-A` |
| `KQ-A02:1` | `TRUONG-B` | `TOKEN-C` |

Từng dòng có thể được nhận, kiểm tra cấu trúc và theo dõi nguồn độc lập. Báo cáo quyết định **hai phiên bản dòng nào** cùng xuất hiện trong một lần công bố. Khi `KQ-A01` có phiên bản 2, không được tự đổi nội dung lịch sử của `BC-A01:1` bằng cách truy vấn “bản mới nhất” của mọi dòng.

### 2.2. Vì sao một báo cáo không phải một tệp PDF?

Một báo cáo có thể có dữ liệu có cấu trúc và chưa có bản thể hiện để tải. Tùy chính sách đã chọn, việc chưa có tệp có thể chặn hoặc không chặn phát hành. Không được coi một lựa chọn triển khai là quy luật áp dụng cho mọi cơ sở.

Một phiên bản báo cáo cũng có thể có nhiều bản thể hiện được quản lý riêng, chẳng hạn bản ngôn ngữ A và bản ngôn ngữ B. Mỗi tệp cần liên kết tới đúng phiên bản báo cáo và có dấu vết tạo tệp. Việc tạo lại tệp không tự động làm phát sinh một dịch vụ mới.

### 2.3. Vì sao tải tệp lên không đồng nghĩa đã có kết quả hợp lệ?

Một tệp vừa tải lên có thể chưa được xác nhận liên kết với đúng hồ sơ, đúng yêu cầu, đúng quyền và đúng phiên bản. Tệp cũng có thể chỉ là tài liệu hỗ trợ, không phải bản thể hiện chính thức.

Nếu có chức năng trích xuất nội dung từ tệp, dữ liệu trích xuất chỉ là **dữ liệu ứng viên**. Nó cần đi qua quy trình xác nhận nguồn, ánh xạ và thẩm quyền trước khi thành mục kết quả có cấu trúc. Không được tự lấy tên tệp hoặc chuỗi đọc được trong tệp để gắn hồ sơ rồi phát hành.

## 3. Mô hình dữ liệu đề xuất cho tình huống giả lập

### 3.1. Các thực thể và trường tối thiểu

Mô hình sau là một phương án thiết kế để thảo luận nghiệp vụ, không phải đặc tả tích hợp bắt buộc.

| Thực thể | Trường minh họa | Ý nghĩa nghiệp vụ |
|---|---|---|
| Yêu cầu dịch vụ | `request_id`, `record_id`, `encounter_id`, `service_line_id` | Xác định yêu cầu thuộc hồ sơ, lượt và dòng dịch vụ nào |
| Mục kết quả logic | `item_id`, `request_id`, `field_code` | Định danh ổn định của một mục qua nhiều lần sửa |
| Phiên bản mục kết quả | `item_version_id`, `item_id`, `abstract_value`, `source_system`, `source_event_id`, `source_version`, `received_at` | Giữ giá trị trừu tượng và xuất xứ của đúng một phiên bản |
| Báo cáo logic | `report_id`, `request_id`, `report_scope` | Định danh ổn định của báo cáo trong phạm vi đã thống nhất |
| Phiên bản báo cáo | `report_version_id`, `report_id`, `item_version_refs`, `release_state`, `released_by`, `released_at`, `supersedes` | Đóng gói chính xác các phiên bản mục và lần công bố |
| Tệp đính kèm | `attachment_id`, `storage_key`, `declared_media_type`, `byte_size`, `content_digest`, `file_state`, `created_at` | Quản lý nội dung tệp và tình trạng đủ điều kiện cung cấp |
| Liên kết tệp | `attachment_id`, `target_type`, `target_version_id`, `relation_role` | Nói rõ tệp thể hiện/hỗ trợ đối tượng nào, ở phiên bản nào |
| Sự kiện kiểm soát | `event_id`, `actor_id`, `action`, `target_id`, `reason`, `occurred_at`, `correlation_id` | Truy vết nhận dữ liệu, sửa, phát hành, tải và thu hồi |
| Liên kết tài chính | `service_line_id`, `charge_id`, `payer_allocation_id` | Tách dữ liệu kết quả khỏi khoản thu và trách nhiệm chi trả |

`abstract_value` chỉ dùng các token như `TOKEN-A`, `TOKEN-B`. Không gắn đơn vị chuyên môn, khoảng giá trị hay ý nghĩa sức khỏe cho token.

Phân biệt hai loại thời điểm: `received_at` là lúc hệ thống nhận dữ liệu, còn `released_at` là lúc một phiên bản báo cáo được công bố. Nhận sớm không có nghĩa đã phát hành; nhận muộn không tự làm dữ liệu đó trở thành bản có thẩm quyền mới nhất. Thứ tự cập nhật phải theo quy tắc nguồn và phiên bản đã thống nhất, không chỉ theo đồng hồ nhận.

### 3.2. Quan hệ và lực lượng quan hệ

```mermaid
erDiagram
    SERVICE_REQUEST ||--o{ RESULT_ITEM : has
    RESULT_ITEM ||--|{ ITEM_VERSION : has_versions
    SERVICE_REQUEST ||--o{ RESULT_REPORT : groups
    RESULT_REPORT ||--|{ REPORT_VERSION : has_versions
    REPORT_VERSION ||--|{ REPORT_MEMBER : includes
    ITEM_VERSION ||--o{ REPORT_MEMBER : referenced_by
    REPORT_VERSION ||--o{ ATTACHMENT_LINK : linked_to
    ATTACHMENT ||--o{ ATTACHMENT_LINK : linked_from
```

Trong chính sách minh họa:

- Mỗi mục kết quả thuộc đúng một yêu cầu dịch vụ. Không suy quan hệ này chỉ từ việc hai dòng cùng tên.
- Một yêu cầu có thể chưa có mục nào hoặc có nhiều mục. Chưa có mục không chứng minh yêu cầu đã bị hủy.
- Một phiên bản báo cáo **đã phát hành** phải tham chiếu ít nhất một phiên bản mục. Bản nháp có thể chưa có thành viên; sơ đồ biểu diễn quan hệ của báo cáo đủ nội dung, không thay thế điều kiện theo trạng thái.
- Một phiên bản mục có thể được tham chiếu bởi nhiều phiên bản báo cáo. Chẳng hạn mục không đổi vẫn được dùng lại khi một mục khác được sửa.
- Tệp không bắt buộc phải tồn tại trong mọi thời điểm của vòng đời. Nếu quy trình yêu cầu tệp trước phát hành, đó là điều kiện được cấu hình và kiểm tra riêng.
- Tệp hỗ trợ chưa được gắn đích nằm trong vùng tiếp nhận, chưa được công bố theo một báo cáo. Khi có liên kết, `relation_role` phải phân biệt `official_rendering` với `supporting_document`.

Không dùng quan hệ “nhiều-nhiều” để bỏ qua kiểm tra ngữ cảnh. Trong tình huống này, một tệp thể hiện chính thức chỉ được liên kết tới đúng một phiên bản báo cáo. Nếu cần dùng lại một tài liệu hỗ trợ ở nhiều nơi, từng liên kết phải được kiểm tra quyền, phạm vi và lý do; không mặc nhiên kế thừa quyền rộng nhất.

### 3.3. Định danh ổn định khác định danh phiên bản

`KQ-A01` trả lời “đây có phải cùng một mục logic không?”. `KQ-A01:2` trả lời “đang nói tới bản cụ thể nào?”. Hai câu hỏi đều cần thiết.

Tương tự, `BC-A01` là chuỗi báo cáo, còn `BC-A01:1` và `BC-A01:2` là hai lần công bố khác nhau. Màn hình “hiện hành” có thể chọn phiên bản đang có hiệu lực theo chính sách; màn hình lịch sử phải giữ khả năng mở đúng bản cũ với nhãn rõ ràng và quyền phù hợp.

Nếu chỉ lưu `item_id` trong thành viên báo cáo rồi luôn lấy phiên bản mới nhất, bản cũ có thể bị thay đổi ngầm. Nếu chỉ lưu tên tệp, bản tải xuống cũng có thể bị ghi đè trong khi màn hình vẫn hiển thị số phiên bản cũ.

## 4. Vòng đời: trạng thái của báo cáo không phải trạng thái của tệp

### 4.1. Vòng đời hành chính của báo cáo

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Ready: Kiểm tra cấu trúc và liên kết đạt
    Ready --> Published: Có thẩm quyền phát hành
    Ready --> Draft: Cần sửa trước phát hành
    Published --> Superseded: Bản thay thế đã được phát hành
    Published --> Withdrawn: Thu hồi có quyền và lý do
```

Các nhãn trên thuộc mô hình của bài:

- `Draft`: đang soạn, không được hiển thị như báo cáo đã công bố.
- `Ready`: đạt các điều kiện hành chính đã định nghĩa, vẫn chưa có quyết định phát hành.
- `Published`: đã công bố đúng thẩm quyền.
- `Superseded`: đã có phiên bản thay thế được công bố. Bản cũ vẫn là một phần lịch sử.
- `Withdrawn`: bị thu hồi theo quy trình; không tự động tương đương đã có bản thay thế.

Nội dung và danh sách thành viên của phiên bản đã công bố được giữ bất biến trong mô hình này. Thay đổi trạng thái như bị thay thế hoặc thu hồi được lưu bằng sự kiện; không xóa dấu vết lần phát hành trước đó.

### 4.2. Trạng thái tệp là một trục độc lập

Một tệp có thể ở vùng tiếp nhận, chờ kiểm tra an toàn, đủ điều kiện cung cấp, hoặc bị chặn. Các trạng thái này nói về **khả năng cung cấp tài liệu**, không nói rằng mục kết quả đã được xác nhận hay báo cáo đã được phát hành.

Ví dụ, báo cáo đã phát hành nhưng tệp thể hiện bị chặn vì chưa đạt kiểm tra tệp. Hệ thống phải phản ánh đúng hai thông tin: báo cáo đang ở trạng thái nào và kênh tải tài liệu có đang khả dụng không. Tùy chính sách công bố đã duyệt, hệ thống có thể cho xem dữ liệu có cấu trúc hoặc tạm dừng cả kênh; không âm thầm thay bằng tệp của phiên bản khác.

Ngược lại, “tệp đã lưu thành công” không được đẩy báo cáo sang `Published`. Quyền tải tệp lên và quyền phát hành là hai quyền khác nhau.

### 4.3. Điều kiện công bố cần được diễn đạt thành quy tắc kiểm tra

Ví dụ cho đơn vị giả lập:

1. Yêu cầu, hồ sơ, lượt và dòng dịch vụ tồn tại, cùng phạm vi được phép liên kết.
2. Tất cả thành viên báo cáo tham chiếu phiên bản mục tồn tại, đã đạt kiểm tra hành chính và không còn xung đột nguồn chưa xử lý.
3. Người phát hành có quyền trên cơ sở, hồ sơ và loại báo cáo tương ứng tại thời điểm hành động.
4. Nếu bắt buộc có bản thể hiện, tệp phải gắn đúng phiên bản, đúng vai trò và đủ điều kiện cung cấp.
5. Các trường bắt buộc của báo cáo và dấu vết phát hành được ghi nhận đầy đủ.
6. Thông báo ra ngoài chỉ tạo sau khi lần phát hành được xác nhận thành công; xử lý gửi lại không được tạo thêm lần phát hành.

Không thêm điều kiện “đã thu đủ tiền” chỉ vì dữ liệu nằm gần màn hình viện phí. Nếu cơ sở có chính sách liên quan đến cung cấp tài liệu và công nợ, yêu cầu đó phải được xác nhận riêng, kiểm quyền riêng và không làm sai trạng thái nghiệp vụ của báo cáo.

## 5. Nguồn dữ liệu, đối chiếu và xử lý nhận trùng

### 5.1. Không có một nguồn đúng cho mọi trường

| Thông tin cần xác minh | Nguồn có thẩm quyền trong tình huống | Không dùng thay thế |
|---|---|---|
| Hồ sơ và lượt được phép gắn | Phân hệ hồ sơ/lượt cùng lịch sử ánh xạ đã được duyệt | Tên tệp hoặc tên hiển thị giống nhau |
| Mục kết quả nhận vào | Bản ghi nguồn được cấu hình, gồm mã sự kiện và phiên bản | Bản trích xuất chưa xác nhận từ tài liệu |
| Những mục đã công bố cùng nhau | Phiên bản báo cáo và danh sách thành viên đã lưu | Truy vấn mọi mục mới nhất của yêu cầu |
| Nội dung tài liệu đang tải | Bản tệp bất biến và liên kết tới phiên bản đích | Tệp trùng tên trong thư mục tạm |
| Quyền xem và tải hiện tại | Dịch vụ/phân hệ kiểm quyền theo chính sách đang hiệu lực | Một đường dẫn từng được gửi thành công |
| Giá, phân bổ bên trả và khoản đã thu | Dòng phí, sổ thu/hoàn và đối chiếu tài chính được duyệt | Số trang tệp hoặc số lần công bố báo cáo |

Mỗi mâu thuẫn cần được phân loại theo trường và nguồn. Không áp dụng quy tắc “bản đến sau luôn thắng” cho toàn bộ hồ sơ.

### 5.2. Phân biệt gửi lại và sửa đổi

Một hợp đồng tích hợp giả lập có thể chọn khóa chống trùng:

```text
(source_system, source_event_id)
```

Điều kiện của lựa chọn này là nguồn cam kết mỗi mã sự kiện chỉ đại diện cho một nội dung bất biến:

- Cùng khóa, cùng nội dung đã chuẩn hóa theo hợp đồng: ghi nhận gửi lại, không tạo mục mới.
- Cùng khóa nhưng nội dung khác: đưa vào hàng chờ xung đột; không ghi đè và không coi là phiên bản mới hợp lệ.
- Mã sự kiện mới, chỉ rõ sửa mục cũ và phiên bản nguồn tiếp theo: tạo phiên bản mục mới sau các kiểm tra cần thiết.
- Mã sự kiện khác nhưng cùng ngữ cảnh và cùng mã trường: chưa đủ kết luận là trùng hay là sửa. Cần quy tắc nhận diện mục và quan hệ thay thế của nguồn.

Nếu nguồn không bảo đảm mã sự kiện bất biến, phải thống nhất hợp đồng khác trước. Một dấu kiểm tra nội dung có thể hỗ trợ phát hiện khác biệt byte nhưng không tự chứng minh hai bản ghi là cùng một mục nghiệp vụ.

### 5.3. Ba lớp đối chiếu trước khi cung cấp

**Lớp ngữ cảnh:** `record_id`, `encounter_id`, `request_id` và phạm vi cơ sở có khớp nguồn đã được duyệt không? Nếu có nghi vấn trùng hồ sơ, chặn tự gắn và chuyển người có quyền rà soát. Việc hợp nhất hồ sơ, nếu được duyệt, phải giữ định danh nguồn, lịch sử ánh xạ và dấu vết, không viết lại quá khứ như chưa từng có hai hồ sơ.

**Lớp phiên bản:** báo cáo tham chiếu những phiên bản mục nào, tệp thể hiện phiên bản báo cáo nào, có sự kiện thay thế/thu hồi nào đã có hiệu lực? Bản lịch sử được mở cố ý không phải lỗi; bản cũ bị trình bày như hiện hành mới là lỗi cần chặn.

**Lớp khả dụng và quyền:** người này được phép nhận đúng tài liệu này qua kênh này không, tệp có sẵn và đủ điều kiện cung cấp không? Danh sách trên màn hình và điểm tải tệp phải cùng thực thi kiểm quyền; ẩn nút tải không thay cho kiểm tra tại điểm tải.

## 6. Quyền, lưu vết và trách nhiệm

### 6.1. Ma trận quyền minh họa

| Vai trò giả lập | Được làm trong phạm vi được cấp | Không tự suy ra quyền |
|---|---|---|
| Nhân sự tiếp nhận dữ liệu | Nhận dữ liệu, kiểm tra mã liên kết, đưa xung đột vào hàng chờ | Phát hành hoặc sửa nội dung bản đã phát hành |
| Nhân sự rà soát hành chính | Đối chiếu nguồn, ngữ cảnh và phiên bản, ghi kết luận xử lý | Có quyền với mọi hồ sơ ở mọi cơ sở |
| Người có thẩm quyền phát hành | Công bố, phê duyệt thay thế/thu hồi theo phạm vi | Tự sửa sổ thu hoặc phân bổ chi trả |
| Nhân sự viện phí | Xem thông tin hành chính cần cho phí, đối chiếu dòng dịch vụ và khoản thu | Xem toàn bộ nội dung mục kết quả hoặc tệp |
| Người được cấp quyền nhận | Xem/tải các phiên bản được phép cung cấp | Xem bản nháp, bản thu hồi hoặc dữ liệu ngoài phạm vi |
| Quản trị lưu trữ kỹ thuật | Quản lý lưu trữ theo quyền vận hành | Mặc nhiên có quyền đọc tài liệu nghiệp vụ |

Đây là các nhóm quyền để xây dựng yêu cầu, không phải mô tả chức danh bắt buộc. Tại đơn vị nhỏ, một người có thể mang nhiều vai trò nếu chính sách cho phép, nhưng hệ thống vẫn phải kiểm từng quyền và ghi từng hành động.

### 6.2. Dấu vết tối thiểu

Một sự kiện thay thế báo cáo cần cho phép trả lời:

- Ai yêu cầu thay thế, ai rà soát và ai phát hành?
- Bản nào bị thay thế, bản nào thay thế, lý do hành chính là gì?
- Những phiên bản mục và tệp nào thuộc từng bản?
- Nguồn nào cung cấp dữ liệu mới, sự kiện nguồn nào dẫn đến thay đổi?
- Những kênh hoặc nhóm người nhận nào đã được cung cấp bản trước để xử lý thông báo theo quy trình đã cho phép?

Không cần sao chép toàn bộ nội dung tệp hoặc giá trị vào mọi dòng nhật ký. Nhật ký nên dùng mã tham chiếu, thông tin cần thiết và quyền truy cập phù hợp để tránh tạo thêm một nơi lộ dữ liệu.

### 6.3. Thu hồi quyền không đồng nghĩa xóa được bản đã tải

Khi quyền nhận bị thu hồi, hệ thống phải kiểm lại tại các lần xem/tải tiếp theo theo khả năng của kênh và chính sách, đồng thời xử lý đường dẫn/cached copy do hệ thống quản lý theo thiết kế. Không hứa có thể thu lại tệp người nhận đã tải ra ngoài.

Thu hồi quyền của một người và thu hồi một phiên bản báo cáo là hai sự kiện khác nhau. Báo cáo có thể vẫn có hiệu lực với người có quyền khác; ngược lại, người vẫn có quyền chung không được xem bản đã bị thu hồi qua kênh không cho phép.

## 7. Sản phẩm mẫu: một yêu cầu, hai mục, hai lần công bố

### 7.1. Dữ kiện ban đầu

Đơn vị giả lập `CS-A` có bộ dữ liệu:

| Loại | Dữ kiện |
|---|---|
| Hồ sơ hành chính giả | `HS-A01` |
| Lượt | `LUOT-A01` |
| Yêu cầu | `YC-A01` |
| Dòng dịch vụ | `DV-A01` |
| Nguồn dữ liệu được cấu hình | `NGUON-A` |
| Mục thứ nhất | `KQ-A01:1`, trường `TRUONG-A`, giá trị `TOKEN-A` |
| Mục thứ hai | `KQ-A02:1`, trường `TRUONG-B`, giá trị `TOKEN-C` |
| Báo cáo lần đầu | `BC-A01:1`, tham chiếu đúng hai phiên bản mục trên |
| Tệp thể hiện lần đầu | `TEP-A01`, liên kết `official_rendering` tới `BC-A01:1` |
| Quy tắc tệp | Cần bản thể hiện đủ điều kiện cung cấp trước phát hành |
| Quy tắc sửa | Lỗi ánh xạ hành chính được sửa bằng phiên bản mới, có người rà soát và người phát hành đủ quyền |

Mã `TEP-A01` là định danh tệp, không phải mã dịch vụ. Dấu kiểm tra toàn vẹn minh họa `DIGEST-A01` chỉ là mã quy ước để thảo luận yêu cầu đối chiếu, không phải giá trị băm thật hay bằng chứng đã kiểm tra một tệp thực.

### 7.2. Luồng chính

1. **Nhận và đối chiếu:** Hệ thống nhận hai sự kiện nguồn, đối chiếu `HS-A01` → `LUOT-A01` → `YC-A01` → `DV-A01`. Không còn xung đột ngữ cảnh.
2. **Tạo các mục có cấu trúc:** Lưu hai phiên bản mục cùng nguồn, mã sự kiện và thời điểm nhận. Chưa công bố chỉ vì đã nhận thành công.
3. **Lập báo cáo nháp:** Tạo `BC-A01:1` với hai tham chiếu `KQ-A01:1` và `KQ-A02:1`. Không lưu truy vấn động “lấy tất cả bản mới nhất”.
4. **Tạo tệp:** Sinh `TEP-A01`, ghi liên kết tới `BC-A01:1`, hoàn thành kiểm tra tệp và quyền cung cấp theo chính sách tình huống.
5. **Phát hành:** Người có quyền xác nhận công bố. Hệ thống lưu sự kiện phát hành và cho các kênh được phép truy cập đúng bản.
6. **Nhận lại dữ liệu cũ:** Nguồn gửi lại cùng mã sự kiện và nội dung. Hệ thống chỉ ghi nhận gửi lại; không tăng số mục, số báo cáo hoặc phí.
7. **Xử lý lỗi ánh xạ hành chính:** Nguồn gửi sự kiện mới chỉ rõ mục cần sửa. Sau rà soát, tạo `KQ-A01:2` có token `TOKEN-B`; `KQ-A02:1` không đổi.
8. **Chuẩn bị bản thay thế:** Tạo `BC-A01:2` tham chiếu `KQ-A01:2` và `KQ-A02:1`, khai báo thay thế `BC-A01:1`. Tạo `TEP-A02` thể hiện đúng bản 2. Trong lúc bản 2 chưa được phát hành, không gắn nhãn nó là bản hiện hành.
9. **Công bố thay thế:** Khi điều kiện công bố đạt, phát hành bản 2 và ghi nhận bản 1 đã bị thay thế trong cùng thay đổi nghiệp vụ có kiểm soát. Màn hình hiện hành dùng bản 2; lịch sử bảo toàn bản 1 theo quyền.
10. **Đối chiếu tài chính:** Cả hai bản báo cáo đều thuộc `DV-A01`. Không tạo khoản phí mới chỉ vì có sửa đổi hoặc tệp thứ hai.

### 7.3. Bảng dòng thời gian phiên bản sau khi hoàn tất

| Phiên bản báo cáo | Thành viên đã chốt | Tệp thể hiện | Trạng thái hiện tại |
|---|---|---|---|
| `BC-A01:1` | `KQ-A01:1` = `TOKEN-A`; `KQ-A02:1` = `TOKEN-C` | `TEP-A01` | Đã bị thay thế, chỉ mở theo quyền lịch sử |
| `BC-A01:2` | `KQ-A01:2` = `TOKEN-B`; `KQ-A02:1` = `TOKEN-C` | `TEP-A02` | Đã phát hành, hiện hành trong tình huống |

Không đổi liên kết của `TEP-A01` sang bản 2. Không đổi thành viên của bản 1 sang `KQ-A01:2`. Cũng không tạo thêm một mục logic mới chỉ để tránh mô hình phiên bản.

### 7.4. Điểm thiết kế và tiêu chí chấp nhận

Bốn lựa chọn cần ghi trong quyết định thiết kế, không chỉ ghi tên bảng:

1. **Chốt tham chiếu phiên bản thay vì truy vấn bản mới nhất:** Nhờ đó lần mở lịch sử vẫn tái hiện đúng tập dữ liệu đã phát hành; việc sửa một mục không làm biến đổi bản báo cáo cũ.
2. **Tách tệp bất biến khỏi báo cáo:** Báo cáo giữ trách nhiệm công bố, còn tệp giữ dấu vết tài liệu đã cung cấp. Một sự cố lưu trữ không được biến thành quyết định phát hành hoặc thay nội dung lịch sử.
3. **Tách quyền nhận dữ liệu, rà soát và phát hành:** Một thông điệp đúng cấu trúc vẫn có thể sai ngữ cảnh hoặc đang xung đột nguồn. Chỉ người được cấp đúng phạm vi mới được xử lý và công bố, kể cả khi cùng một người mang nhiều vai trò.
4. **Đối chiếu phí theo dòng dịch vụ:** Sửa ánh xạ hoặc sinh tệp mới không phải bằng chứng một dịch vụ mới đã được duyệt. Vì vậy dòng phí được giữ riêng và chỉ đổi qua quy trình tài chính có căn cứ.

| Điểm thiết kế | Tiêu chí chấp nhận kiểm thử được |
|---|---|
| Bảo toàn ngữ cảnh | Mục, báo cáo và tệp trong luồng đều truy được về `YC-A01`; một yêu cầu khác không thể nhận tệp chỉ do trùng tên |
| Chống nhận trùng | Gửi lại sự kiện giống hệt không làm tăng số mục logic, số phiên bản hợp lệ hoặc số dòng phí |
| Chốt phiên bản | Mở `BC-A01:1` sau thay thế vẫn trả đúng các tham chiếu phiên bản đã phát hành lần đầu |
| Tệp đúng bản | Tải từ màn hình bản 2 chỉ trả `TEP-A02`; nếu tệp này chưa sẵn sàng, hệ thống báo chưa khả dụng thay vì trả `TEP-A01` |
| Phát hành đúng quyền | Người chỉ có quyền tải lên không thể đưa báo cáo sang trạng thái đã phát hành |
| Thay thế có kiểm soát | Không tồn tại trạng thái công bố cuối cùng mà cả hai bản đều bị chọn là hiện hành cho cùng phạm vi của tình huống |
| Lưu vết | Truy được lý do sửa ánh xạ, sự kiện nguồn, người rà soát, người phát hành và quan hệ thay thế |
| Tách tài chính | Sau thay thế vẫn chỉ có dòng phí được duyệt cho `DV-A01`, trừ khi có điều chỉnh phí riêng được phê duyệt |

### 7.5. Hồ sơ đầu ra bàn giao để nghiệm thu

Sau bước 10, bộ quy tắc và bảng kiểm soát sau là sản phẩm hoàn chỉnh của ca, không phải kết quả trên một hệ thống thật. Người rà soát và người phát hành trong hồ sơ phải được lưu bằng định danh thực tế của người được cấp quyền tại đơn vị giả lập, không chỉ bằng tên vai trò.

| Thành phần kiểm soát | Giá trị/điều kiện phải bàn giao |
|---|---|
| Ngữ cảnh cố định | Cơ sở `CS-A`, hồ sơ `HS-A01`, lượt `LUOT-A01`, yêu cầu `YC-A01`, dòng dịch vụ `DV-A01` |
| Số lượng dữ liệu | 2 mục logic; 3 phiên bản mục: `KQ-A01:1`, `KQ-A01:2`, `KQ-A02:1`; 1 báo cáo logic với 2 phiên bản; 2 tệp |
| Bản hiện hành | `BC-A01:2`, thành viên chính xác `KQ-A01:2` và `KQ-A02:1`, tệp `TEP-A02` đủ điều kiện cung cấp |
| Lịch sử bảo toàn | `BC-A01:1` đã bị thay thế, giữ `KQ-A01:1`, `KQ-A02:1` và `TEP-A01`; chỉ mở lịch sử theo quyền |
| Nguồn và căn cứ sửa | Nguồn `NGUON-A`; tham chiếu sự kiện ban đầu và sự kiện sửa, lý do ánh xạ hành chính, kết luận rà soát, người/thời điểm phát hành, quan hệ thay thế |
| Quyền tại điểm cung cấp | Mỗi lần xem/tải phải kiểm tra người nhận, phạm vi cơ sở/hồ sơ, phiên bản và kênh được phép; nhật ký lưu bản và tệp thực tế đã cung cấp |
| Đối chiếu tài chính riêng | 1 dòng phí 360.000; đã thu 210.000; còn 150.000 theo phân bổ tại mục viện phí. Trạng thái đã phát hành không đồng nghĩa đã thu đủ |
| Đường xử lý không đạt | Xung đột nguồn chuyển người rà soát có quyền; thiếu tệp chuyển vận hành tài liệu; nghi vấn liên kết hồ sơ dừng tự gắn. Ghi người nhận xử lý và kết luận, không âm thầm bỏ cảnh báo |

Dùng thêm các tiêu chí Given–When–Then sau để nghiệm thu cả đường thành công lẫn đường bị chặn:

| Mã | Given: dữ kiện đã có | When: hành động | Then: kết quả quan sát được |
|---|---|---|---|
| AC-A1 | Bản 1 đã công bố, nguồn gửi lại cùng sự kiện bất biến/cùng nội dung | Tiếp nhận lần nữa | Có dấu vết nhận lại; số mục logic vẫn là 2, không tạo phiên bản hợp lệ mới hoặc dòng phí mới |
| AC-A2 | Bản 2 còn nháp, bản 1 chưa bị thu hồi | Người nhận mở chế độ hiện hành | Chỉ cung cấp bản 1 nếu người đó còn đủ quyền; không lộ nháp bản 2 |
| AC-A3 | Bản 2 và tệp 2 đã qua kiểm tra, người phát hành đủ quyền | Công bố thay thế thành công | Bản 2 hiện hành, bản 1 bị thay thế; màn hình và tải tệp cùng bản 2; lịch sử bản 1 không đổi |
| AC-A4 | Bản 2 hiện hành nhưng `TEP-A02` không khả dụng | Người đủ quyền yêu cầu tải bản 2 | Báo tệp bản 2 chưa khả dụng và ghi sự cố; không trả `TEP-A01` dưới nhãn bản 2 |
| AC-A5 | Quyền của một người nhận đã bị thu hồi có hiệu lực | Người đó dùng lại đường dẫn do hệ thống quản lý | Điểm cung cấp từ chối theo chính sách hiện hành và lưu quyết định; không hứa xóa được bản đã tải ra ngoài |

### 7.6. Các nhánh ngoại lệ

**Tệp đã đến nhưng không xác định được yêu cầu:** Giữ trong vùng tiếp nhận hạn chế quyền, đánh dấu chờ đối chiếu. Không đưa vào danh sách tải của hồ sơ chỉ vì tên hiển thị giống nhau. Người có quyền xử lý liên kết phải ghi căn cứ và dấu vết.

**Bản 2 đang nháp thì bản 1 bị thu hồi:** Chặn coi bản 1 là hiện hành; bản 2 vẫn chưa được công bố. Màn hình có thể không có báo cáo hiện hành trong thời gian xử lý và phải nói rõ điều đó, không tự đẩy bản nháp thành bản chính thức.

**Nguồn gửi cùng mã sự kiện nhưng đổi token:** Đưa vào hàng chờ xung đột hợp đồng nguồn. Không áp dụng “đến sau thắng”, không tự sửa dữ liệu đã công bố và không tạo phí mới.

**Tệp bản 2 mất khả dụng sau công bố:** Giữ đúng trạng thái báo cáo, đánh dấu kênh tài liệu gặp sự cố và xử lý theo chính sách khả dụng. Không trả tệp bản 1 dưới tên bản 2. Nếu sinh lại tài liệu, tạo định danh tệp mới khi nội dung byte khác và lưu quan hệ thay thế tài liệu.

**Nghi vấn hồ sơ trùng:** Dừng liên kết tự động, chuyển rà soát có quyền. Không tự hợp nhất hồ sơ để làm cho dữ liệu “khớp”; quyết định hợp nhất là một luồng được duyệt riêng với lịch sử ánh xạ.

## 8. Viện phí và trách nhiệm các bên: cùng quan hệ, khác sổ quản lý

Giả sử `DV-A01` có phí được duyệt **360.000 đơn vị tiền giả lập**, phân bổ:

| Bên chịu trách nhiệm | Phân bổ phải trả | Đã ghi nhận thu | Còn phải thu |
|---|---:|---:|---:|
| Bên nhận dịch vụ giả lập | 120.000 | 120.000 | 0 |
| Bên bảo hiểm giả lập | 240.000 | 90.000 | 150.000 |
| **Tổng** | **360.000** | **210.000** | **150.000** |

Đối chiếu: `120.000 + 240.000 = 360.000`; `120.000 + 90.000 = 210.000`; `360.000 - 210.000 = 150.000`.

Có hai mục kết quả, hai phiên bản báo cáo và hai tệp thể hiện nhưng tình huống chỉ có **một dòng dịch vụ có phí được duyệt**. Không lấy số mục, số phiên bản hoặc số lần tải nhân với giá dịch vụ.

Phiên bản báo cáo mới không tự làm bên bảo hiểm chấp nhận thanh toán. Trạng thái hồ sơ chi trả, số đã thu và số còn nợ phải dựa vào chứng từ/sổ quản lý tài chính tương ứng. Người làm viện phí chỉ cần các tham chiếu hành chính phục vụ công việc được cấp quyền, không mặc nhiên được xem toàn bộ nội dung tài liệu.

Nếu có yêu cầu hủy dịch vụ sau khi đã thu, phải mở quy trình hủy/điều chỉnh riêng. Quyết định hoàn bao nhiêu và hoàn cho bên nào dựa trên khoản đã thu, điều kiện được duyệt và chứng từ hoàn; không xóa báo cáo hay tệp để tạo cảm giác khoản thu chưa từng phát sinh. Sự kiện thu hồi báo cáo cũng không tự động tạo bút toán hoàn tiền.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả hành chính | Hướng khắc phục |
|---|---|---|
| Chỉ lưu một cột đường dẫn tệp cho toàn bộ kết quả | Không truy được mục, nguồn hoặc bản đã công bố | Tách mục, báo cáo, tệp; liên kết bằng định danh và phiên bản |
| Gắn báo cáo bằng danh sách mục “mới nhất” | Bản lịch sử thay đổi sau khi sửa một mục | Chốt tham chiếu phiên bản tại thời điểm phát hành |
| Dùng tên tệp làm khóa nghiệp vụ | Gắn sai yêu cầu khi trùng tên hoặc đổi tên | Dùng mã tệp và liên kết có kiểm tra ngữ cảnh |
| Tải tệp thành công được coi là phát hành | Bỏ qua thẩm quyền và điều kiện công bố | Tách sự kiện lưu tệp khỏi quyết định phát hành |
| Nhận lại sự kiện tạo thêm kết quả | Tăng đếm trùng và sai đối chiếu | Thống nhất khóa chống trùng, phân biệt gửi lại với sửa đổi |
| Cùng mã sự kiện nhưng nội dung khác vẫn ghi đè | Mất dấu vết xung đột nguồn | Giữ bằng chứng, đưa hàng chờ xử lý có quyền |
| Thay tệp cũ dưới cùng đường dẫn mà không quản lý bản | Không chứng minh được người nhận đã thấy bản nào | Quản lý tệp bất biến và liên kết tới bản cụ thể |
| Ẩn nút tải nhưng đường dẫn cũ vẫn không kiểm quyền | Người hết quyền vẫn có thể truy cập kênh bỏ lọt | Kiểm quyền tại điểm cung cấp, xử lý liên kết và bộ nhớ đệm theo thiết kế |
| Tạo phí theo số tệp hoặc số lần công bố | Thu trùng cho cùng dịch vụ | Tính phí theo dòng dịch vụ và điều chỉnh được duyệt |
| Thu hồi báo cáo bằng xóa bản ghi | Mất lịch sử và căn cứ giải trình | Ghi sự kiện thu hồi, giữ lịch sử theo quyền và chính sách lưu trữ |

Không biến mọi cảnh báo thành một thao tác tự sửa. Sai liên kết hồ sơ, xung đột nguồn và thay đổi nội dung đã phát hành đều cần đường xử lý có thẩm quyền thay vì chỉ có nút “bỏ qua”.

## Bài thực hành

### Bài 1 — Phân loại đối tượng

Hệ thống có năm bản ghi giả lập:

1. `TRUONG-X`, giá trị `TOKEN-X`, nguồn `NGUON-B`, phiên bản 1.
2. Danh sách gồm `KQ-X01:1` và `KQ-X02:1`, người phát hành `NV-PH-A`.
3. Một tệp có mã `TEP-X01`, định dạng khai báo PDF và khóa lưu trữ riêng.
4. Sự kiện tải xuống `TEP-X01` của người dùng có mã `ND-X`.
5. Dòng phí `DV-X01`, số tiền 200.000 đơn vị tiền giả lập.

Hãy phân loại từng bản ghi. Bản ghi nào không thuộc ba đối tượng chính, nhưng cần liên kết để giải trình? Nêu vì sao không được dùng sự tồn tại của bản ghi 3 để kết luận bản ghi 2 đã được phát hành.

### Bài 2 — Tìm liên kết sai phiên bản

Cho dữ kiện:

- `BC-X01:1` đã phát hành, tham chiếu `KQ-X01:1` và `KQ-X02:1`.
- `BC-X01:2` đã phát hành thay thế, tham chiếu `KQ-X01:2` và `KQ-X02:1`.
- `TEP-X01` thể hiện bản 1; `TEP-X02` thể hiện bản 2.
- Màn hình hiện hành hiển thị `BC-X01:2` nhưng nút tải trỏ tới `TEP-X01`.

Hãy chỉ ra bất nhất, hành vi an toàn khi `TEP-X02` chưa khả dụng, và những dấu vết cần lưu khi sửa liên kết. Không được sửa nội dung lịch sử của bản 1.

### Bài 3 — Đối chiếu mà không thu trùng

Một dòng dịch vụ độc lập có phí giả lập 500.000, phân bổ 200.000 cho bên nhận dịch vụ và 300.000 cho bên chi trả. Đã thu lần lượt 200.000 và 100.000. Hệ thống có ba phiên bản báo cáo và bốn tệp.

Tính tổng đã thu, số còn phải thu của từng bên và tổng còn phải thu. Giải thích số phiên bản/tệp có làm thay đổi phí không. Nếu nguồn gửi lại một thông điệp giống hệt, nêu điều kiện để không tạo thêm mục hoặc phí.

### Bài 4 — Thiết kế xử lý xung đột nguồn và thu hồi quyền

Bài này độc lập với các ca khác. Tại cơ sở giả `CS-Y`, yêu cầu `YC-Y` thuộc hồ sơ `HS-Y` có mục `KQ-Y01:1`, trường `TRUONG-Y`, token `TOKEN-Y1`, nguồn `NGUON-Y`, sự kiện `EV-Y01`. Hợp đồng nguồn quy định một mã sự kiện có nội dung bất biến. Báo cáo `BC-Y01:1` đã phát hành, chốt mục đó; `TEP-Y01` là bản thể hiện chính thức. Một dòng dịch vụ `DV-Y` đã có phí được duyệt 275.000, không có yêu cầu điều chỉnh phí.

Có ba sự việc liên tiếp: (a) cùng `EV-Y01` đến lại nhưng token là `TOKEN-Y2`; (b) người nhận `ND-Y` bị thu hồi quyền có hiệu lực, rồi dùng lại đường dẫn tải do hệ thống quản lý; (c) nhân sự chỉ có quyền nhận dữ liệu đề nghị ghi đè mục cũ và phát hành ngay để hết cảnh báo.

Đầu ra cần nộp: bảng quyết định 3 hàng, mỗi hàng ghi xử lý được phép/bị chặn, đối tượng và trạng thái giữ nguyên, người/nhóm có quyền nhận xử lý tiếp, dấu vết cần lưu; thêm 2 tiêu chí Given–When–Then cho sự việc (a), (b). Nêu số dòng phí sau xử lý và phân biệt thu hồi quyền `ND-Y` với thu hồi báo cáo. Không tự giả định đã có sự kiện sửa hợp lệ hoặc đã thu hồi bản báo cáo.

## Đáp án gợi ý bài thực hành

<details>
<summary>Bài 1 — Phân loại và điều kiện phát hành</summary>

Bản ghi 1 là dữ liệu của một phiên bản mục kết quả có cấu trúc; cần có định danh và ngữ cảnh để quản lý đầy đủ. Bản ghi 2 thuộc phiên bản báo cáo tổng hợp. Bản ghi 3 là tệp đính kèm. Bản ghi 4 là sự kiện truy cập, bản ghi 5 là dòng phí; hai bản ghi sau không phải mục kết quả, báo cáo hay tệp.

Lưu tệp và phát hành báo cáo là hai hành động khác nhau. Cần kiểm tra phiên bản báo cáo, thành viên, ngữ cảnh, điều kiện tệp nếu có và quyết định của người có quyền. Một tệp chưa gắn đúng đích hoặc đang chờ kiểm tra không chứng minh báo cáo đã được công bố.

</details>

<details>
<summary>Bài 2 — Tệp của bản cũ không được giả làm tệp của bản hiện hành</summary>

Nút tải đang cung cấp tài liệu sai phiên bản so với màn hình hiện hành. Hệ thống phải chỉ rõ tệp bản 2 chưa khả dụng, hoặc cung cấp kênh khác chỉ khi chính sách cho phép và nêu đúng trạng thái; không trả bản 1 dưới nhãn bản 2. Bản 1 chỉ được mở cố ý qua lịch sử theo quyền.

Sửa liên kết cần người/quy trình có quyền, căn cứ xác minh tệp đích, liên kết trước/sau, người thực hiện, lý do và thời điểm. Nếu nội dung tệp đúng nhưng liên kết sai, sửa quan hệ có lưu vết; nếu nội dung tệp sai, tạo tệp đúng mới theo chính sách bất biến. Không đổi thành viên hay tệp lịch sử của bản 1 để che lỗi.

</details>

<details>
<summary>Bài 3 — Tài chính theo dòng dịch vụ</summary>

Tổng đã thu là `200.000 + 100.000 = 300.000`. Bên nhận dịch vụ còn 0; bên chi trả còn `300.000 - 100.000 = 200.000`. Tổng còn phải thu là 200.000, bằng `500.000 - 300.000`.

Ba phiên bản báo cáo và bốn tệp không tự đổi phí 500.000. Một điều chỉnh tài chính chỉ có hiệu lực theo quy trình điều chỉnh được duyệt. Việc gửi lại không tạo thêm mục khi nhận diện được cùng sự kiện bất biến và cùng nội dung theo hợp đồng nguồn; quy tắc ghi phí cũng phải chống trùng theo dòng dịch vụ/nghiệp vụ được duyệt, không dựa vào số thông điệp nhận.

</details>

<details>
<summary>Bài 4 — Chặn xung đột, kiểm quyền và giữ độc lập các trạng thái</summary>

| Sự việc | Quyết định và dữ liệu giữ nguyên | Người nhận xử lý tiếp | Dấu vết tối thiểu |
|---|---|---|---|
| (a) Cùng `EV-Y01` nhưng token khác | Đưa hàng chờ xung đột, không ghi đè `KQ-Y01:1`, không tạo phiên bản hợp lệ mới hoặc sửa thành viên `BC-Y01:1` | Nhóm rà soát nguồn có quyền, đối chiếu với đầu mối nguồn theo quy trình đã duyệt | Nguồn, mã sự kiện, bằng chứng khác nội dung được bảo vệ theo quyền, tham chiếu mục/báo cáo, thời điểm nhận, kết luận xử lý |
| (b) `ND-Y` tải sau thu hồi quyền | Từ chối tại điểm cung cấp do hệ thống quản lý theo chính sách; giữ báo cáo và tệp ở trạng thái hiện có, không coi là thu hồi toàn báo cáo | Nhóm quản lý quyền/vận hành kênh nếu cần kiểm tra việc áp dụng quyết định | Người yêu cầu, phiên bản/tệp đích, căn cứ quyền hiện hành, quyết định từ chối, kênh và thời điểm |
| (c) Nhân sự tiếp nhận muốn ghi đè/phát hành | Chặn cả hai thao tác ngoài quyền; dữ liệu bản đã phát hành không bị đổi. Chưa có điều kiện để tự tạo bản thay thế | Người rà soát có quyền trước, người phát hành đủ phạm vi sau khi các điều kiện đã đạt | Người yêu cầu, thao tác bị chặn, đích, lý do từ chối và tham chiếu vụ việc nguồn |

**GWT-4a:** Given hợp đồng bất biến và `EV-Y01` đã nhận với `TOKEN-Y1`, When cùng mã đến với `TOKEN-Y2`, Then có vụ việc xung đột và bản đã phát hành vẫn chốt `KQ-Y01:1`; không tự chọn dữ liệu đến sau.

**GWT-4b:** Given quyết định thu hồi quyền `ND-Y` đã có hiệu lực, When người đó dùng lại đường dẫn do hệ thống quản lý, Then kiểm quyền hiện tại và từ chối cung cấp, lưu quyết định; không cam kết thu lại tệp đã tải bên ngoài.

Vẫn có **1 dòng phí 275.000**, vì không có điều chỉnh phí được phê duyệt. Thu hồi quyền của `ND-Y` không làm mất hiệu lực báo cáo đối với người khác còn quyền; thu hồi báo cáo cần quyết định riêng có thẩm quyền, không được suy từ lỗi thông điệp hay việc một người hết quyền.

</details>

## Câu hỏi tự kiểm tra

1. “Chỉ số kết quả” trong bài có phải chỉ tiêu quản trị hoặc số liệu thống kê toàn cơ sở không? Nêu một thuộc tính giúp nhận diện đúng đối tượng.
2. Một mục logic có ba phiên bản có nhất thiết phải thành ba mục kết quả độc lập không? Vì sao cần giữ cả định danh logic và phiên bản?
3. Hai tệp cùng thể hiện một phiên bản báo cáo có tự chứng minh rằng có hai lần phát hành hoặc hai dịch vụ không?
4. Vì sao thời điểm nhận dữ liệu muộn hơn không đủ để xác định nguồn đó đúng hơn hoặc tự động hiện hành?
5. Khi thiếu tệp theo chính sách bắt buộc có tệp trước phát hành, trạng thái đã nhận dữ liệu có đủ để công bố không? Phân biệt điều kiện này với điều kiện thanh toán.
6. Hồ sơ xuất xứ của dữ liệu và nhật ký tải xuống trả lời hai câu hỏi khác nhau nào? Vì sao không sao chép toàn bộ nội dung vào mọi dòng nhật ký?

<details>
<summary>Đáp án câu hỏi tự kiểm tra 1–6</summary>

1. **Không.** Đây là mục dữ liệu có cấu trúc, có mã trường, giá trị trừu tượng, nguồn, ngữ cảnh và định danh/phiên bản. Chỉ tiêu quản trị và báo cáo thống kê có mục đích và đơn vị tổng hợp khác.
2. **Không.** Định danh logic nối lịch sử của một mục; định danh phiên bản giữ chính xác nội dung từng lần. Ba phiên bản không tự tạo thêm ba dịch vụ hay cho phép báo cáo cũ đọc bản mới nhất.
3. **Không.** Có thể là hai bản ngôn ngữ hoặc hai tài liệu được quản lý riêng cùng gắn một bản báo cáo. Lần phát hành theo sự kiện được duyệt; phí theo dòng dịch vụ, không theo số tệp.
4. Thời điểm nhận phản ánh lúc hệ thống tiếp nhận, không chứng minh thẩm quyền, thứ tự sửa của nguồn hoặc hiệu lực phát hành. Phải kiểm hợp đồng nguồn, mã sự kiện, phiên bản và quan hệ sửa/thay thế; dữ liệu khác cùng mã bất biến là xung đột.
5. **Chưa đủ.** Theo chính sách của ca, phải có đúng tệp đủ điều kiện và các kiểm tra ngữ cảnh/phiên bản/quyền trước khi công bố. Đây là điều kiện tài liệu; bài không tự đặt thêm quy tắc phải thu đủ tiền mới phát hành.
6. Xuất xứ giúp truy nguồn và hoạt động tạo/sửa đúng phiên bản; nhật ký tải giúp biết ai yêu cầu hoặc nhận tài liệu nào, qua kênh nào, với quyết định quyền nào. Lưu tham chiếu và dữ kiện cần thiết theo quyền giúp giải trình mà không tạo thêm bản sao nội dung nhạy cảm ở khắp nhật ký.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt mục kết quả có cấu trúc với chỉ tiêu quản trị và báo cáo thống kê.
- [ ] Tách định danh logic và định danh phiên bản cho mục và báo cáo.
- [ ] Báo cáo đã phát hành tham chiếu đúng phiên bản mục, không tự lấy bản mới nhất.
- [ ] Tệp có định danh, tình trạng cung cấp và liên kết tới đúng đối tượng/phiên bản.
- [ ] Phân biệt bản thể hiện chính thức với tài liệu hỗ trợ và dữ liệu trích xuất ứng viên.
- [ ] Quy tắc phát hành nói rõ điều kiện tệp, thẩm quyền và trạng thái.
- [ ] Có xử lý nhận lại, xung đột nguồn, sửa đổi, thay thế và thu hồi có lưu vết.
- [ ] Bản lịch sử không bị sửa ngầm, bản nháp không bị hiển thị như bản đã công bố.
- [ ] Quyền xem và tải được kiểm theo phạm vi, tại kênh cung cấp thực tế.
- [ ] Liên kết hồ sơ/lượt/yêu cầu không dựa vào tên tệp hoặc tên hiển thị giống nhau.
- [ ] Phí và phân bổ các bên theo dòng dịch vụ, không theo số mục, báo cáo hay tệp.
- [ ] Toàn bộ ví dụ giữ dữ liệu trừu tượng, không gán nghĩa lâm sàng cho token.

## Kết luận

Tách ba đối tượng không chỉ giúp đặt đúng tên bảng dữ liệu. Nó bảo đảm có thể biết **dữ liệu nào đã được nhận**, **tập hợp phiên bản nào đã được công bố**, và **tài liệu cụ thể nào đã được cung cấp cho người có quyền**. Khi các liên kết và phiên bản được chốt rõ, việc sửa ánh xạ, thay thế báo cáo, xử lý tệp lỗi và đối chiếu viện phí có thể diễn ra mà không làm mất lịch sử hoặc tạo giao dịch trùng.

## Tài liệu tham khảo

Các nguồn dưới đây thuộc **HL7 FHIR R4, v4.0.1**, được dùng để đối chiếu ranh giới đối tượng và xuất xứ, không phải để đưa ví dụ chuyên môn vào bài. Những mã, trạng thái nghiệp vụ, chính sách chốt phiên bản, kiểm quyền và thu phí trong tình huống là quyết định thiết kế giả lập; không phải toàn bộ yêu cầu chuẩn FHIR hay quy định pháp lý. Không coi token hành chính của bài là một gói dữ liệu FHIR hợp lệ.

1. [HL7 FHIR R4 — Observation](https://hl7.org/fhir/R4/observation.html): Tra cấu trúc mục dữ liệu và định danh nghiệp vụ, cùng ranh giới giữa mục riêng và báo cáo tham chiếu mục; bài chỉ mượn cách phân biệt đối tượng, không triển khai nội dung chuyên môn của resource.
2. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): Tra quan hệ `result` tham chiếu Observation và `presentedForm` cho bản thể hiện báo cáo; giúp giải thích vì sao một tập mục không đồng nhất với một tệp.
3. [HL7 FHIR R4 — DocumentReference](https://hl7.org/fhir/R4/documentreference.html): Tra metadata mô tả/tham chiếu tài liệu và `content.attachment`; phân biệt thông tin quản lý tài liệu với nội dung byte ở vị trí lưu trữ.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra hoạt động tạo/sửa và nguồn gốc của đúng resource/phiên bản, cùng ranh giới với AuditEvent; dùng để rà yêu cầu lưu nguồn và dấu vết, không thay thế cơ chế cấp quyền.
