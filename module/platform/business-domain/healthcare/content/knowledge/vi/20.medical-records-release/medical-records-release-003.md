# Danh sách tài liệu của một lượt khám và trạng thái hoàn thiện

> **Trọng tâm:** Một danh sách tài liệu hữu ích phải trả lời được: lượt khám này cần những tài liệu nào, tài liệu nào thực sự tồn tại, phiên bản hiện hành đã hoàn thiện chưa và còn vướng gì. **Nguyên tắc cốt lõi:** Có tệp đính kèm không có nghĩa là đã hoàn thiện; hoàn thiện không đồng nghĩa với được phép cung cấp.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Lập bảng kiểm kê tài liệu cho đúng một lượt khám, không gom nhầm theo người bệnh hoặc lịch hẹn.
2. Phân biệt mục tài liệu dự kiến, tài liệu đã hình thành và từng phiên bản của tài liệu.
3. Tính đúng tỷ lệ hoàn thiện từ các mục bắt buộc đang áp dụng, giải thích vì sao một mục bị loại khỏi mẫu số.
4. Xác định các điểm chặn khi còn thiếu tài liệu, chờ duyệt, không truy xuất được hoặc có phiên bản thay thế chưa hoàn tất.
5. Chứng minh danh sách không bị sai khi lịch hẹn trùng, hồ sơ người bệnh được gộp, dịch vụ bị hủy sau thu tiền hoặc tài liệu kết quả được điều chỉnh.

Bài học đề xuất một mô hình vận hành giả lập cho cơ sở y tế. Mã người bệnh, lịch hẹn, lượt khám, dịch vụ, chứng từ và số tiền bên dưới đều là dữ liệu học tập, không phải dữ liệu thật hay quy định pháp lý. Các tài liệu có nội dung chuyên môn được coi là **khối dữ liệu niêm phong**: chỉ quản lý mã, nguồn, phiên bản và trạng thái, không đọc, diễn giải hay hướng dẫn tạo nội dung chẩn đoán, điều trị.

## 1. Đơn vị kiểm kê là lượt khám

Một người bệnh có thể có nhiều lịch hẹn và nhiều lượt khám. Mỗi lịch hẹn có thể đổi thời gian hoặc bị hủy; một lịch hẹn chưa được tiếp nhận không tự tạo ra bộ tài liệu hoàn thiện. Một lượt khám có thể phát sinh nhiều chỉ định dịch vụ và nhiều tài liệu từ những nguồn khác nhau.

| Đối tượng | Vai trò trong danh sách | Không được suy ra |
|---|---|---|
| Hồ sơ người bệnh `patient_record_id` | Xác định chủ thể của lượt khám; hỗ trợ tra cứu sau khi đối soát định danh | Mọi tài liệu của người bệnh đều thuộc lượt đang xem |
| Lịch hẹn `appointment_id` | Bối cảnh dự kiến đến cơ sở; có thể liên kết với lượt khám | Hai lịch hẹn giống nhau là hai lượt đã thực hiện |
| Lượt khám `encounter_id` | Khóa phạm vi của danh sách tài liệu trong bài | Lượt đã đóng thì tất cả tài liệu đã hoàn thiện |
| Chỉ định dịch vụ `service_order_id` | Nguồn tạo các mục tài liệu tương ứng với từng lần dịch vụ | Một loại dịch vụ chỉ có một tài liệu duy nhất |
| Tài liệu `document_id` | Định danh một tài liệu nghiệp vụ | Tệp tồn tại là đã duyệt hoặc được phép cung cấp |
| Phiên bản `document_version_id` | Bản cụ thể để xem xét, duyệt và ghi nhận nguồn gốc | Phiên bản mới được thừa hưởng phê duyệt của bản cũ |
| Gói cung cấp `release_package_id` | Tập các phiên bản đã được chọn ở bước cung cấp | Bản liệt kê nội bộ chính là gói đã gửi cho người nhận |

Ví dụ: người bệnh giả lập `NB-420` có hai lịch hẹn `LH-201`, `LH-202` được phát hiện trùng. Sau kiểm tra, nhân viên giữ `LH-201` và hủy `LH-202`. Chỉ một lượt đã tiếp nhận `LK-731` được xác nhận. Danh sách ở bài này luôn neo vào `LK-731`, không tự nhân đôi mục tài liệu theo số lịch hẹn.

## 2. Ba lớp dữ liệu không nên gộp thành một

### 2.1. Mục tài liệu dự kiến: cần có gì?

Mục dự kiến biểu diễn một nghĩa vụ tài liệu trong cấu hình nghiệp vụ giả lập. Nó tồn tại ngay cả khi chưa có tệp. Một mục có thể là bắt buộc, tùy chọn hoặc được xác định không áp dụng sau một sự kiện đã kiểm chứng.

Ví dụ: khi dịch vụ `DV-A` được ghi nhận trong `LK-731`, hệ thống tạo mục `M-04` cho tài liệu đầu ra của đúng lần dịch vụ đó. Khi tài liệu chưa đến, mục vẫn hiện là thiếu thay vì biến mất khỏi danh sách.

Không dùng riêng mã loại tài liệu làm khóa duy nhất. Hai lần thực hiện cùng một dịch vụ phải có hai mục riêng nếu mỗi lần đòi hỏi một tài liệu riêng. Trong mô hình này, khóa nghiệp vụ gồm `encounter_id + requirement_rule_id + source_occurrence_id`; mỗi mục còn có mã ổn định `expected_item_id`.

### 2.2. Tài liệu: đã hình thành cái gì?

Tài liệu thực tế liên kết với mục dự kiến thông qua mã mục và nguồn phát sinh. Kiểm tra tối thiểu gồm:

- Đúng lượt khám và đúng đối tượng phát sinh.
- Đúng loại tài liệu theo cấu hình đang áp dụng.
- Có đơn vị chịu trách nhiệm và nguồn tạo được nhận diện.
- Không liên kết cùng một bản như hai tài liệu khác nhau chỉ vì nhận lại thông điệp tích hợp.

Một tệp đến từ nguồn ngoài nhưng chưa xác minh được lượt khám chỉ nằm trong khu vực chờ đối soát. Nó không được tính là đã bù tài liệu thiếu của `LK-731`.

### 2.3. Phiên bản: đang đánh giá bản nào?

Phiên bản là đối tượng được duyệt. Một tài liệu có thể có bản đầu, bản sửa và bản thay thế. Danh sách phải nêu bản nào hiện hành, bản nào bị thay thế, ai thực hiện thay đổi, vào lúc nào và vì lý do gì.

Nếu `TL-03/v1` đã duyệt nhưng `TL-03/v2` đang sửa, việc hiển thị dấu tích xanh chỉ vì tìm thấy một phiên bản từng được duyệt sẽ tạo kết luận sai. Theo quy tắc giả lập của bài, khi `v2` được xác lập là phiên bản hiện hành, mục phải được tính lại theo `v2`; `v1` được giữ để truy vết, không dùng để che việc `v2` chưa hoàn thiện.

## 3. Bộ trường tối thiểu của một dòng kiểm kê

Các tên trường dưới đây là đề xuất thiết kế cho tình huống học tập, không phải tên trường bắt buộc của một chuẩn hay sản phẩm.

| Nhóm | Trường gợi ý | Ý nghĩa |
|---|---|---|
| Phạm vi | `encounter_id`, `expected_item_id` | Neo đúng lượt và đúng mục trong danh sách |
| Nguồn | `requirement_rule_id`, `source_type`, `source_id`, `source_occurrence_id` | Giải thích vì sao mục tồn tại; phân biệt các lần phát sinh |
| Tên hiển thị | `document_type`, `display_label` | Giúp nhận diện mục trong phạm vi quyền xem |
| Yêu cầu | `required`, `applicability`, `applicability_reason` | Bắt buộc hay không, áp dụng hay không và lý do |
| Bản hiện hành | `document_id`, `current_version_id`, `supersedes_version_id` | Chỉ rõ bản dùng để đánh giá và chuỗi thay thế |
| Tình trạng nội dung | `completion_status` | Thiếu, nháp, chờ duyệt, cần sửa hay đã duyệt |
| Khả năng truy xuất | `availability_status`, `last_verified_at` | Tài liệu có thể lấy được tại lần kiểm tra gần nhất không |
| Trách nhiệm | `owner_unit`, `reviewer_role`, `next_action`, `due_at` | Ai cần làm gì tiếp theo theo quy trình giả lập |
| Kiểm soát | `access_class`, `scope_decision`, `evaluated_at` | Ai được thấy metadata, tài liệu có thuộc phạm vi yêu cầu không và thời điểm đánh giá |
| Bằng chứng | `source_event_id`, `changed_at`, `changed_by`, `reason` | Căn cứ cập nhật trạng thái, phục vụ truy vết |

Không đưa nội dung chuyên môn vào nhãn, lý do lỗi hoặc nhật ký. Nhật ký nên dùng mã tài liệu, mã phiên bản và mã lý do hành chính. Không ghi đường dẫn tải có thể dùng trực tiếp nếu người xem chỉ được quyền xem metadata.

## 4. Tách ba chiều trạng thái

Một trường duy nhất như “đã xong” không đủ để vận hành. Bài sử dụng ba chiều độc lập.

### 4.1. Có áp dụng hay không?

- `APPLICABLE`: mục đang áp dụng cho lượt khám này.
- `NOT_APPLICABLE`: đã có căn cứ được ghi nhận để không yêu cầu tài liệu đó.
- `PENDING_DECISION`: chưa xác định được việc áp dụng; cần người có trách nhiệm xử lý.

`NOT_APPLICABLE` không phải là cách giấu một tài liệu bị thiếu. Dòng này vẫn tồn tại với lý do, sự kiện nguồn và người xác nhận. Nếu còn mục bắt buộc ở `PENDING_DECISION`, kết quả tổng hợp là “chưa xác định đủ phạm vi”, không phải “hoàn thiện”.

### 4.2. Phiên bản hiện hành hoàn thiện đến đâu?

| Trạng thái | Diễn giải hành chính | Việc tiếp theo |
|---|---|---|
| `MISSING` | Chưa liên kết được tài liệu đáp ứng mục | Đơn vị phụ trách tìm hoặc tạo tài liệu theo quy trình |
| `DRAFT` | Có bản đang soạn, chưa trình duyệt | Hoàn tất bản nháp |
| `IN_REVIEW` | Đã trình, đang chờ người được giao xem xét | Theo dõi hàng đợi duyệt |
| `NEEDS_REVISION` | Người duyệt trả lại kèm lý do hành chính | Chỉnh sửa và trình lại |
| `APPROVED` | Phiên bản hiện hành được duyệt theo cấu hình giả lập | Kiểm tra truy xuất và điều kiện cung cấp riêng |

Trạng thái `SUPERSEDED` mô tả **phiên bản cũ** trong lịch sử, không phải kết luận hoàn thiện của mục hiện hành. Không sửa đè tệp cũ để làm mất lịch sử.

```mermaid
flowchart LR
    A[Chưa có tài liệu] --> B[Bản nháp]
    B --> C[Chờ duyệt]
    C --> D[Cần sửa]
    D --> B
    C --> E[Phiên bản được duyệt]
    E --> F[Khởi tạo bản điều chỉnh]
    F --> B
```

Sơ đồ mô tả luồng tài liệu, không mô tả cách đánh giá nội dung chuyên môn. Khi bản điều chỉnh được đặt làm hiện hành, hệ thống tính lại mục tài liệu và giữ nguyên lịch sử bản đã duyệt trước đó.

### 4.3. Có truy xuất được không, người xem có quyền không?

`availability_status` trong bài gồm `AVAILABLE`, `UNAVAILABLE`, `NOT_CHECKED`. Một phiên bản `APPROVED` nhưng kho tệp không truy xuất được vẫn là điểm chặn đối với việc chuẩn bị bản cung cấp. Lỗi kết nối phải hiện là không truy xuất được, không tự đổi thành thiếu tài liệu.

Quyền xem là chiều riêng. Người có quyền theo dõi công việc chưa chắc được xem tài liệu hoặc biết nhãn chi tiết. Tùy vai trò giả lập:

- Nhân viên điều phối được thấy những mục và việc cần làm trong phạm vi được giao.
- Đơn vị tạo tài liệu được cập nhật bản của mình, không tự duyệt thay vai trò khác khi quy trình đã tách trách nhiệm.
- Người duyệt được chuyển trạng thái của phiên bản trong phạm vi phân công.
- Người xử lý cung cấp chỉ chọn tài liệu sau khi kiểm tra phạm vi yêu cầu và quyền của người nhận.
- Người nhận không được mặc nhiên xem toàn bộ danh sách kiểm kê nội bộ.

Nếu không có quyền biết một mục tồn tại, giao diện không được làm lộ mục đó qua nhãn, số đếm, thông báo lỗi hay tệp xuất. Các chỉ số toàn lượt bên dưới dành cho vai trò nội bộ đã được phép xem tổng hợp đầy đủ; chỉ số theo phạm vi người xem phải được ghi nhãn khác để tránh hiểu nhầm.

## 5. Quy tắc tổng hợp mức hoàn thiện

### 5.1. Mẫu số phải có căn cứ

Trong mô hình này:

- `R`: số mục **bắt buộc**, có `applicability = APPLICABLE`.
- `C`: số mục trong `R` có **phiên bản hiện hành** `APPROVED`, liên kết đúng nguồn và lượt khám, có `availability_status = AVAILABLE`.
- Mức sẵn sàng tài liệu: `C / R`.

Đây là chỉ số chuẩn bị bộ tài liệu, không thay cho trạng thái duyệt nội dung riêng và không phải quyết định cung cấp. Mục tùy chọn không nằm trong mẫu số, nhưng nếu được chọn vào gói thì cũng phải qua kiểm tra của gói.

Trước khi tuyên bố đầy đủ, cần bảo đảm cấu hình yêu cầu đã được áp dụng xong và không còn mục bắt buộc chưa quyết định có áp dụng hay không. Nếu `R = 0`, hiển thị “không có mục bắt buộc theo cấu hình đã xác nhận”, không hiển thị “100%” hoặc tự động cho phép gửi.

### 5.2. Điều kiện đủ để hiển thị “sẵn sàng tài liệu”

Chỉ hiển thị khi đồng thời thỏa:

1. Phạm vi lượt khám đã được xác nhận và việc sinh mục dự kiến đã hoàn tất tại phiên bản danh sách đang xét.
2. Không còn quyết định áp dụng bị treo đối với mục bắt buộc.
3. Mọi mục bắt buộc đang áp dụng đáp ứng điều kiện tính vào `C`.
4. Không có lỗi liên kết nguồn, xung đột phiên bản hiện hành hoặc thay đổi chưa được tổng hợp.

**Không suy ra quyền cung cấp từ kết quả này.** Kiểm tra người yêu cầu, phạm vi cho phép, người nhận và lựa chọn phiên bản thuộc bước cung cấp tiếp theo. Một lượt có thể sẵn sàng tài liệu nhưng yêu cầu cung cấp chỉ được phép lấy một phần hoặc chưa được phép xử lý.

### 5.3. Không dùng trạng thái lượt khám làm lối tắt

Lượt khám “đã kết thúc” không đủ để đánh dấu toàn bộ tài liệu hoàn thiện. Ngược lại, một số tài liệu hành chính có thể hoàn thiện trước khi lượt kết thúc. Khi cấu hình cho phép chuẩn bị bộ tài liệu trước, trạng thái đó chỉ có giá trị tại thời điểm và phạm vi đã ghi nhận, không phải cam kết rằng sẽ không phát sinh tài liệu mới.

## 6. Ví dụ hoàn chỉnh: danh sách của `LK-731`

### 6.1. Dữ kiện đầu vào

Cơ sở giả lập `CS-M01` đang chuẩn bị danh sách tài liệu cho lượt `LK-731` của hồ sơ `NB-420`. Hai lịch hẹn trùng đã được đối soát như mục 1. Bộ quy tắc hành chính giả lập `QT-TL/v3` tạo tám mục bên dưới. Người thực hiện bài tập có quyền xem metadata đầy đủ; nội dung chuyên môn luôn niêm phong.

Ở ảnh chụp danh sách `DS-731/r12`:

| Mục | Tài liệu dự kiến | Áp dụng / bắt buộc | Bản hiện hành | Trạng thái / truy xuất | Kết luận |
|---|---|---|---|---|---|
| `M-01` | Phiếu tiếp nhận | Có / có | `TL-01/v1` | Đã duyệt / có | Tính vào `C` |
| `M-02` | Xác nhận phạm vi yêu cầu cung cấp | Có / có | `TL-02/v1` | Đã duyệt / có | Tính vào `C`; metadata hạn chế theo vai trò |
| `M-03` | Bảng tổng hợp khoản thu giả lập | Có / có | `TL-03/v2` | Bản nháp / có | Chặn; `v1` đã duyệt không thay thế `v2` |
| `M-04` | Tài liệu đầu ra `DV-A`, khối niêm phong | Có / có | `TL-04/v1` | Chờ duyệt / có | Chặn |
| `M-05` | Tài liệu đầu ra `DV-B`, khối niêm phong | Không / có theo quy tắc gốc | Chưa có | Không áp dụng | Loại khỏi `R` do dịch vụ đã hủy được xác nhận |
| `M-06` | Chứng từ hoàn tất hủy và hoàn khoản `DV-B` | Có / có | Chưa có | Thiếu / chưa kiểm tra | Chặn; yêu cầu hoàn đang xử lý |
| `M-07` | Tài liệu điều chỉnh `DV-C`, khối niêm phong | Có / có | `TL-07/v2` | Đã duyệt / có | Tính vào `C`; giữ liên kết `v1` bị thay thế |
| `M-08` | Phiếu bàn giao hành chính từ kho lưu trữ | Có / có | `TL-08/v1` | Đã duyệt / không truy xuất được | Chặn; không đổi thành “chưa tạo” |

Có **7 mục bắt buộc đang áp dụng**, trong đó **3 mục đáp ứng** (`M-01`, `M-02`, `M-07`): `C/R = 3/7`. Không lấy `3/8` vì `M-05` đã có căn cứ không áp dụng. Cũng không lấy `5/7` bằng cách tính cả bản nháp và bản không truy xuất được là hoàn thiện.

Bằng chứng loại `M-05` là sự kiện `HUY-DVB-01` đã được nhân viên có trách nhiệm xác nhận cho đúng chỉ định `CD-B01`. Danh sách vẫn giữ dòng này để người kiểm tra biết vì sao không yêu cầu tài liệu đầu ra. Việc loại tài liệu đầu ra không xóa `M-06` và không khẳng định đã hoàn tiền.

### 6.2. Đối chiếu tài chính chỉ ở mức vận hành

Các khoản dưới đây chỉ để kiểm tra tính nhất quán của tài liệu, không phải bảng giá hay kết luận về quyền lợi thực tế. Giả định không có khoản phí cung cấp hồ sơ và phần chịu của các bên đã được chấp thuận trong kịch bản.

| Dịch vụ | Giá trị ban đầu | Sau điều chỉnh | Người bệnh chịu cuối cùng | Bên bảo hiểm giả lập chịu |
|---|---:|---:|---:|---:|
| `DV-A` | 400.000 | 400.000 | 100.000 | 300.000 |
| `DV-B` đã hủy | 300.000 | 0 | 0 | 0 |
| `DV-C` | 600.000 | 600.000 | 200.000 | 400.000 |
| **Tổng** | **1.300.000** | **1.000.000** | **300.000** | **700.000** |

Đơn vị tiền giả lập: VND. Người bệnh đã nộp `600.000`, gồm `100.000 + 300.000 + 200.000`. Hoàn lại `300.000` cho `DV-B` thì thu ròng từ người bệnh còn `300.000`. Bên bảo hiểm giả lập còn phải thanh toán `700.000`, chưa được coi là tiền đã thu. Tổng trách nhiệm cuối cùng là `300.000 + 700.000 = 1.000.000`.

Tại `r12`, giao dịch hoàn tiền mới được yêu cầu nên `M-06` chưa có chứng từ hoàn tất. Khi hệ thống tài chính xác nhận hoàn `300.000`, đơn vị phụ trách mới lập và trình duyệt chứng từ phù hợp. Không được đổi trạng thái giao dịch tài chính chỉ bằng cách duyệt một tệp đính kèm. `TL-03/v2` phải phản ánh đúng phần chịu cuối cùng, số đã thu, số đã hoàn và khoản bảo hiểm còn phải thu trước khi được duyệt.

### 6.3. Các bước tháo điểm chặn

1. Nhân viên tài chính nhận xác nhận giao dịch hoàn, gắn bằng chứng vào đúng `CD-B01`, hoàn thiện `M-06` và trình người có quyền duyệt.
2. Đơn vị phụ trách sửa `TL-03/v2`, đối chiếu bảng trên, trình duyệt. `TL-03/v1` vẫn được giữ trong lịch sử.
3. Vai trò được phân công xử lý hàng đợi của `TL-04/v1`; bộ phận tổng hợp chỉ nhận quyết định trạng thái, không diễn giải khối nội dung niêm phong.
4. Đơn vị lưu trữ khôi phục truy xuất `TL-08/v1` và xác minh đúng phiên bản. Không tự sinh tài liệu thay thế chỉ để bỏ cảnh báo.
5. Hệ thống ghi sự kiện thay đổi, tổng hợp lại danh sách thành `DS-731/r13`. Nếu cả bốn điểm chặn được giải quyết và không có mục mới, kết quả là `7/7`.
6. Nhân viên chỉ dùng `r13` làm căn cứ chuẩn bị. Trước bước tạo gói cung cấp vẫn phải kiểm tra quyền, phạm vi người nhận và phiên bản được chọn; `7/7` không tự tạo hoặc gửi gói.

### 6.4. Tiêu chí nghiệm thu ca

- Chỉ có một danh sách cho `LK-731`, không nhân đôi do `LH-202`.
- `r12` hiển thị đúng `3/7` cho vai trò xem tổng hợp đầy đủ; không có dấu “sẵn sàng” toàn lượt.
- `M-05` có lý do không áp dụng và dẫn chiếu sự kiện hủy; `M-06` vẫn chặn đến khi có tài liệu hoàn tất được duyệt và truy xuất được.
- Không tính `TL-03/v1` khi `v2` đang là hiện hành; không lấy `TL-07/v1` thay cho `v2` đã điều chỉnh.
- Số thu ròng người bệnh và công nợ bảo hiểm phân biệt rõ, không cộng khoản phải thu như tiền mặt đã nhận.
- `r13` chỉ đạt `7/7` sau khi đọc lại các trạng thái nguồn thành công và xác nhận không có thay đổi chưa tổng hợp.
- Không ghi nội dung chuyên môn, đường dẫn tải nhạy cảm hoặc nhãn bị hạn chế vào nhật ký hay bản xuất dành cho người không có quyền.

### 6.5. Quyết định thiết kế và đầu ra nghiệm thu

Ba quyết định sau giải thích vì sao bộ kiểm kê không chỉ là một bảng đếm tệp:

1. **Neo nghĩa vụ vào lượt và lần phát sinh:** khóa mục giữ nguồn của từng lần dịch vụ, nên hủy lịch trùng không nhân đôi danh sách; gộp hồ sơ đã được phê duyệt cũng không kéo tài liệu của lượt khác vào đây. Cách này giúp giải thích từng dòng thay vì chỉ có một tổng số không kiểm chứng được.
2. **Tách bản hiện hành, khả năng truy xuất và quyền:** `TL-03/v1` được lưu để truy vết nhưng không bù cho `v2` còn nháp; `TL-08/v1` đã duyệt vẫn bị chặn do kho chưa truy xuất được. Một chỉ số duy nhất không thể biểu diễn cả ba quyết định này, nhất là khi người nhận chỉ được xem một phần.
3. **Chốt theo revision và bằng chứng nguồn:** việc loại `M-05` chỉ thay nghĩa vụ đầu ra, không đóng nghĩa vụ hoàn khoản `M-06`. Mỗi revision giữ căn cứ đánh giá riêng, giúp đối soát số tiền và điều chỉnh phiên bản mà không sửa ngược lịch sử.

Đầu ra hành chính sau khi thực hiện đủ các bước ở mục 6.3, với giả định không có thay đổi nguồn khác: `DS-731/r13` giữ tám dòng kiểm kê, trong đó `M-05` không áp dụng có bằng chứng; bảy dòng còn lại đều đáp ứng trên bản hiện hành đã duyệt và truy xuất được. Vai trò được xem tổng hợp đầy đủ nhận `required_applicable_count = 7`, `ready_count = 7`, trạng thái “sẵn sàng tài liệu”; trạng thái này không tạo quyền xem nội dung và không tự tạo hay gửi gói cung cấp.

| Điều kiện đã cho | Sự kiện khi đánh giá | Kết quả phải nghiệm thu |
|---|---|---|
| Đang ở `r12`, bốn điểm chặn còn nguyên | Tính tổng hợp đầy đủ | Giữ `3/7` và bốn điểm chặn, không thay bằng số tệp đã tải lên |
| Bốn điểm chặn đã được xử lý và đọc lại nguồn thành công | Tạo `r13` không có thay đổi chưa tổng hợp | Đạt `7/7`; giữ bằng chứng hoàn `300.000`, phần chịu cuối cùng `300.000/700.000` và lịch sử phiên bản |
| Sau `r13`, `TL-07/v3` nháp trở thành hiện hành, các mục khác không đổi | Tạo revision kế tiếp | Còn `6/7`, chặn `M-07`, giữ nguyên ảnh chụp `r13` đánh giá trên `v2` |
| Một nhân viên dùng `r13` khi đã có revision kế tiếp | Yêu cầu chốt danh sách | Từ chối chốt trên ảnh cũ, yêu cầu rà lại thay đổi; không âm thầm cập nhật gói đã cung cấp |

## 7. Những nhánh ngoại lệ phải thiết kế rõ

### 7.1. Gộp hồ sơ trùng không được kéo nhầm tài liệu

Giả sử `NB-421` được xác định là hồ sơ trùng của `NB-420`. Quy trình giả lập yêu cầu người có trách nhiệm kiểm tra và phê duyệt trước khi gộp, có nhật ký và quan hệ mã cũ → mã hiện dùng. Đây không phải tác vụ tự động theo tên hoặc số điện thoại.

Sau gộp, kiểm kê lại liên kết của `LK-731` nhưng giữ mã lượt khám, mã tài liệu và phiên bản nguồn. Tài liệu của lượt khác dưới `NB-421` không tự nhập vào `LK-731`. Nếu một tài liệu có liên kết mâu thuẫn, đánh dấu cần đối soát, chặn việc tính hoàn thiện của mục liên quan, không đoán tài liệu đúng chỉ để tăng tỷ lệ.

### 7.2. Tài liệu đến muộn hoặc đến lặp

Tài liệu đến sau khi đã lập `r13` phải qua kiểm tra nguồn và xác định nó đáp ứng mục cũ hay tạo nghĩa vụ tài liệu mới. Không nối tệp bất kỳ vào gói đã chốt. Thông điệp tích hợp lặp cùng `source_event_id` phải cho cùng kết quả liên kết, không tạo hai dòng đáp ứng hoặc làm số hoàn thiện vượt mẫu số.

Nếu chưa nhận hết dữ liệu nguồn, hiển thị “đang đồng bộ, chưa xác nhận đầy đủ” cùng lần cập nhật cuối. Không dùng thời gian truy vấn giao diện thay cho thời gian xác minh trạng thái nguồn.

### 7.3. Có bản điều chỉnh sau khi danh sách đã sẵn sàng

Nếu `TL-07/v3` được xác lập là bản hiện hành ở trạng thái nháp sau `r13`, danh sách hiện tại phải tạo revision mới và tính lại; mục `M-07` không còn được tính vào `C` theo quy tắc bài. Giữ `r13` như ảnh chụp lịch sử đã đánh giá trên `v2`, không sửa ngược thành một ảnh chụp khác.

Nếu gói đã cung cấp trước đó, giữ nguyên danh sách phiên bản của lần cung cấp và mở luồng xử lý điều chỉnh riêng theo quy trình đã cấu hình. Không âm thầm thay tệp đằng sau liên kết cũ. Bài này chỉ yêu cầu nhận diện tác động và lưu vết, không xác định nội dung điều chỉnh chuyên môn.

### 7.4. Dịch vụ hủy nhưng tài liệu đã tồn tại

Hủy dịch vụ không đồng nghĩa xóa mọi tài liệu đã phát sinh. Giữ tài liệu và lịch sử để đối soát; người có trách nhiệm quyết định tính áp dụng theo sự kiện và trạng thái thực tế. Nếu tài liệu đầu ra đã tồn tại trước khi hủy, đưa vào diện kiểm tra thay vì tự gán `NOT_APPLICABLE` theo ví dụ `M-05`. Quy tắc `M-05` chỉ áp dụng cho nhánh giả lập đã xác nhận chưa có tài liệu đầu ra.

### 7.5. Hai người cùng cập nhật danh sách

Mỗi lần đánh giá có `inventory_revision`. Nếu người xử lý mở `r13` nhưng nguồn đã tạo `r14`, thao tác chốt dựa trên `r13` phải bị từ chối với thông báo có thay đổi cần rà soát. Tải lại danh sách và kiểm tra các dòng thay đổi trước khi tiếp tục. Không khóa cứng toàn bộ lượt khám để che thiếu cơ chế kiểm soát phiên bản.

## 8. Dạng ảnh chụp danh sách có thể kiểm chứng

Ví dụ sau chỉ lưu metadata của một mục bị chặn. Không chứa nội dung tài liệu niêm phong hay đường dẫn tải.

```json
{
  "inventory_id": "DS-731",
  "inventory_revision": 12,
  "encounter_id": "LK-731",
  "requirement_rule_version": "QT-TL/v3",
  "summary_scope": "AUTHORIZED_FULL_METADATA",
  "generation_complete": true,
  "required_applicable_count": 7,
  "ready_count": 3,
  "summary_status": "BLOCKED",
  "item": {
    "expected_item_id": "M-03",
    "source_id": "DOISOAT-LK731",
    "required": true,
    "applicability": "APPLICABLE",
    "document_id": "TL-03",
    "current_version_id": "TL-03/v2",
    "supersedes_version_id": "TL-03/v1",
    "completion_status": "DRAFT",
    "availability_status": "AVAILABLE",
    "blocking_reason": "CURRENT_VERSION_NOT_APPROVED",
    "owner_unit": "TAICHINH-GIALAP"
  }
}
```

Khi tạo một gói cung cấp sau này, gói phải tham chiếu revision danh sách đã dùng và danh sách phiên bản cụ thể được chọn. Không chỉ lưu câu “hồ sơ đầy đủ”, vì câu đó không trả lời được lúc ấy đã kiểm tra bản nào.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ liệt kê tài liệu đã có | Không nhìn thấy phần còn thiếu | Sinh mục dự kiến theo cấu hình và giữ cả dòng chưa có tài liệu |
| Đếm số tệp thay số mục được đáp ứng | Tệp trùng hoặc nhiều phiên bản làm tỷ lệ sai | Đếm từng mục bắt buộc đang áp dụng; dùng bản hiện hành hợp lệ |
| Đồng nhất “đã duyệt” với “có thể cung cấp” | Chọn quá phạm vi hoặc sai người nhận | Tách hoàn thiện, khả năng truy xuất và quyết định cung cấp |
| Biến lỗi kho thành `MISSING` | Tạo tài liệu trùng, mất dấu sự cố lưu trữ | Giữ mã tài liệu, ghi `UNAVAILABLE` và giao đơn vị kho xử lý |
| Xóa mục của dịch vụ đã hủy | Không giải thích được thay đổi mẫu số | Giữ mục không áp dụng, lý do và bằng chứng; giữ nghĩa vụ hoàn khoản riêng |
| Dùng bản đã duyệt cũ khi bản hiện hành còn nháp | Che điểm chặn sau điều chỉnh | Áp quy tắc hiện hành rõ ràng và tính lại khi đổi phiên bản |
| Gộp hồ sơ rồi kéo toàn bộ tài liệu cùng người | Lẫn tài liệu giữa các lượt | Đối soát theo lượt khám và nguồn, không theo tên hay mã người bệnh đơn lẻ |
| Ghi “đã hoàn” từ phiếu đề nghị hoàn | Lệch số thu ròng và chứng từ | Đối chiếu trạng thái giao dịch nguồn trước khi hoàn thiện tài liệu |
| Hiển thị tổng số mục hạn chế cho mọi vai trò | Lộ thông tin qua metadata | Tính và hiển thị theo phạm vi được phép, ghi nhãn rõ chỉ số từng phạm vi |

## Bài thực hành

Bốn bài là các tình huống riêng, không cộng số tiền hoặc số mục giữa các bài. Chỉ xử lý metadata hành chính; mọi nội dung chuyên môn đều niêm phong.

### Bài 1: tính tỷ lệ

Một lượt giả lập `LK-880` có sáu mục. Tất cả từng được cấu hình là bắt buộc, không có quyết định áp dụng bị treo; việc sinh danh sách đã hoàn tất.

- `A1`: áp dụng, bản hiện hành đã duyệt, truy xuất được.
- `A2`: áp dụng, bản hiện hành chờ duyệt, truy xuất được.
- `A3`: không áp dụng, có sự kiện nguồn và người xác nhận hợp lệ.
- `A4`: áp dụng, bản hiện hành đã duyệt, chưa kiểm tra truy xuất.
- `A5`: áp dụng, chưa có tài liệu.
- `A6`: áp dụng, bản hiện hành đã duyệt, truy xuất được.

Yêu cầu: tính `C/R`, liệt kê các điểm chặn và nêu dữ liệu cần kiểm tra trước khi tuyên bố sẵn sàng. Không giả định chưa kiểm tra tương đương truy xuất được.

### Bài 2: bản thay thế

Trong tình huống riêng `LK-881`, mục bắt buộc đang áp dụng `B2` liên kết đúng nguồn với tài liệu có bản `B2/v1` từng được duyệt. `B2/v2` vừa được xác lập là hiện hành, truy xuất được và đang chờ duyệt. Người điều phối có quyền xem metadata của mục này đề nghị dùng `v1` để tăng tỷ lệ hoàn thiện.

Yêu cầu: quyết định có chấp nhận đề nghị trong mô hình bài hay không; thiết kế một dòng cảnh báo đủ cho người điều phối hành động nhưng không lộ nội dung tài liệu. Nêu dữ liệu lịch sử phải giữ.

### Bài 3: kiểm tra nhánh tài chính

Một dịch vụ giả lập `DV-T3` trong lượt `LK-882` có giá `240.000`, người bệnh đã nộp toàn bộ, bên bảo hiểm chịu `0`. Dịch vụ bị hủy hoàn toàn và được phê duyệt hoàn `240.000`, nhưng ngân quỹ mới hoàn thành giao dịch `100.000`. Bộ quy tắc của bài yêu cầu chứng từ hoàn tất chỉ được duyệt khi hoàn đủ.

Yêu cầu: xác định số còn phải hoàn, số tiền người bệnh đang bị giữ ròng và trạng thái phù hợp của mục chứng từ hoàn tất. Có thể đánh dấu tài liệu đầu ra không áp dụng sau khi xác nhận nhánh hủy chưa có đầu ra, nhưng quyết định đó có giải quyết nghĩa vụ hoàn tiền không?

### Bài 4: tổng hợp sau các sự kiện độc lập

Danh sách `DS-990/r4` của lượt `LK-990` có ba mục bắt buộc đang áp dụng `Q1`, `Q2`, `Q3`, mỗi mục đúng nguồn, có một bản hiện hành `v1` đã duyệt và truy xuất được, nên đang là `3/3`. Cấu hình đã áp dụng xong, không có quyết định áp dụng bị treo. Sau đó nhận lần lượt:

- `E-91`: bản `Q1/v2` nháp được xác lập là hiện hành, truy xuất được, thay `Q1/v1`.
- `E-92`: nhận lại thông điệp đã xử lý của `Q2/v1` với cùng `source_event_id`, không có thay đổi dữ kiện.
- `E-93`: tài liệu mới `Z9/v1` thuộc lượt khác `LK-991`, không thay thế tài liệu nào trong `LK-990`. Hồ sơ người bệnh của hai lượt vừa được gộp sau phê duyệt và có lưu vết.

Không còn sự kiện khác. Sau khi xử lý cả ba, hệ thống tổng hợp một lần thành `DS-990/r5`. Người tổng hợp được xem metadata toàn lượt; người nhận bên ngoài chỉ được phép biết mục `Q2` tồn tại, không được biết các mục khác hoặc tổng số toàn lượt. Một nhân viên khác vẫn đang mở `r4`.

Yêu cầu: lập bảng nhận/giữ riêng cho từng sự kiện và tác động đến ba mục; xuất các trường `inventory_revision`, `required_applicable_count`, `ready_count`, `summary_status` cùng điểm chặn cho vai trò tổng hợp. Thiết kế một dòng hiển thị dành cho người nhận không làm lộ mục ngoài quyền. Viết hai tiêu chí nghiệm thu cho xử lý lặp và yêu cầu chốt trên `r4`.

### Gợi ý tự đối chiếu

<details>
<summary>Mở sau khi hoàn thành bài thực hành</summary>

- **Bài 1:** `R = 5` vì loại `A3`; `C = 2` gồm `A1`, `A6`; tỷ lệ `2/5`. `A2` chờ duyệt, `A4` chưa kiểm tra truy xuất, `A5` thiếu. Cần kiểm tra bản hiện hành, nguồn liên kết và tính mới của danh sách; xác minh truy xuất cho `A4`, không tự tính nó vào `C`.
- **Bài 2:** Không chấp nhận dùng `v1` để tính hoàn thiện của mục `B2` đang có `v2` hiện hành, vì quyết định duyệt gắn với từng phiên bản. Cảnh báo mẫu: “Mục B2: bản hiện hành v2 chờ duyệt; giao đơn vị phụ trách theo dõi quyết định.” Giữ mã hai phiên bản, quan hệ thay thế, quyết định duyệt riêng, người và thời điểm xác lập hiện hành, lý do thay đổi và các revision danh sách liên quan.
- **Bài 3:** Còn phải hoàn `140.000`; tiền người bệnh còn bị giữ ròng là `240.000 - 100.000 = 140.000`, không phải trách nhiệm thanh toán cuối cùng của họ. Trách nhiệm cuối cùng sau hủy là `0`. Mục chứng từ hoàn tất chưa đạt `APPROVED` theo điều kiện bài; tài liệu đề nghị hoặc bản nháp nếu có phải được ghi đúng loại và trạng thái. Loại nghĩa vụ đầu ra không xóa nghĩa vụ hoàn khoản.

- **Bài 4:** Bảng xử lý giữ nghĩa vụ đúng lượt, không tăng tỷ lệ bằng bản cũ hay tài liệu ngoài phạm vi:

| Sự kiện | Quyết định | Tác động đến danh sách |
|---|---|---|
| `E-91` | Nhận thay đổi hiện hành | `Q1/v2` nháp thay `v1`; `Q1` không còn đáp ứng vì chưa được duyệt |
| `E-92` | Nhận biết là thông điệp lặp đã xử lý | Không tạo mục hoặc phiên bản mới; `Q2/v1` vẫn đáp ứng, chỉ tính một lần |
| `E-93` | Giữ riêng để đối soát theo đúng lượt | `Z9/v1` không vào `LK-990` và không đổi `Q3/v1`; gộp hồ sơ không gộp lượt khám |

Đầu ra nội bộ: `inventory_revision = 5`, `required_applicable_count = 3`, `ready_count = 2`, `summary_status = BLOCKED`, điểm chặn `Q1/v2 – CURRENT_VERSION_NOT_APPROVED`. Giữ `r4` và chuỗi `Q1/v1 → Q1/v2` trong lịch sử để truy vết bản từng được dùng.

Dòng dành cho người nhận: “Trong phạm vi yêu cầu được phép: mục Q2 đã hoàn thiện; việc cung cấp cần kiểm tra riêng.” Không gửi tổng `2/3`, mã mục ẩn hoặc ảnh chụp nội bộ, vì người này không được phép biết chúng tồn tại.

Hai tiêu chí nghiệm thu:

1. **Cho trước** `E-92` đã được xử lý, **khi** nhận lại cùng dữ kiện, **thì** vẫn có ba mục, `Q2` chỉ tính một lần và không tạo revision nghiệp vụ mới chỉ do lặp; nhật ký nhận lặp có thể ghi riêng.
2. **Cho trước** `r5` đã tồn tại, **khi** nhân viên yêu cầu chốt trên `r4`, **thì** từ chối và yêu cầu tải lại; không sửa ngược `r4`, vì đó là ảnh chụp đánh giá trước thay đổi hiện hành.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tài liệu theo người bệnh không đủ để lập danh sách của một lượt khám?
2. Mục tài liệu dự kiến giúp phát hiện điều gì mà danh sách tệp có sẵn không phát hiện được?
3. Một phiên bản đã duyệt nhưng không truy xuất được có được tính vào `C` trong bài không?
4. Tại sao tài liệu của dịch vụ hủy vẫn có thể cần giữ trong lịch sử?
5. Khi `R = 0`, hệ thống nên hiển thị gì và có được tự gửi tài liệu không?
6. Vì sao `7/7` chưa phải là bằng chứng người nhận được quyền xem cả bảy tài liệu?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Một người có nhiều lượt; phải dùng mã lượt và nguồn phát sinh để không trộn tài liệu.
2. Phát hiện tài liệu còn thiếu và giải thích nguồn nghĩa vụ, kể cả khi chưa có tệp.
3. Không. Nó đã duyệt về tình trạng hoàn thiện nhưng chưa sẵn sàng truy xuất để chuẩn bị cung cấp.
4. Hủy không xóa những gì đã phát sinh; cần giữ bằng chứng, quan hệ phiên bản và căn cứ đối soát. Tính áp dụng được đánh giá riêng, không đồng nghĩa xóa tài liệu.
5. Hiển thị không có mục bắt buộc theo cấu hình đã xác nhận, không tự ghi 100% và không tự gửi.
6. `7/7` là đánh giá tài liệu trong phạm vi kiểm kê đã xác nhận. Quyền người nhận và phạm vi cung cấp là quyết định riêng.

</details>

## Checklist nghiệm thu

- [ ] Khóa danh sách là đúng lượt khám; phân biệt người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả.
- [ ] Có mục dự kiến kể cả chưa hình thành tài liệu; phân biệt các lần phát sinh cùng loại.
- [ ] Tách áp dụng, hoàn thiện, truy xuất và quyền cung cấp.
- [ ] Mọi thay đổi không áp dụng có căn cứ; không xóa dòng để làm đẹp tỷ lệ.
- [ ] Mỗi mục chỉ có một phiên bản hiện hành hợp lệ tại một revision; lịch sử được giữ.
- [ ] Công thức `C/R` và xử lý mẫu số bằng không được mô tả rõ.
- [ ] Có người chịu trách nhiệm và việc tiếp theo cho từng điểm chặn.
- [ ] Trạng thái nguồn được kiểm tra lại khi có thay đổi, lỗi đồng bộ hoặc lúc chốt danh sách.
- [ ] Ca trùng lịch, gộp hồ sơ, hủy sau thu tiền và điều chỉnh kết quả đều không làm mất nguồn gốc.
- [ ] Số tiền trách nhiệm cuối cùng, tiền đã thu, đã hoàn và còn phải thu được phân biệt.
- [ ] Metadata, số đếm, nhật ký và bản xuất tuân thủ phạm vi quyền xem giả lập.
- [ ] Nội dung chuyên môn luôn là khối niêm phong; không có hướng dẫn chẩn đoán, điều trị hay khẳng định pháp lý.

**Kết luận:** Kiểm kê tài liệu không phải việc đếm tệp. Một danh sách đáng tin cậy bắt đầu từ nghĩa vụ tài liệu của đúng lượt khám, theo dõi bản hiện hành và điểm chặn, giải thích được mọi thay đổi mẫu số, đồng thời giữ ranh giới giữa “đã hoàn thiện” và “được phép cung cấp”.

## Tài liệu tham khảo

Các nguồn dưới đây phục vụ đối chiếu metadata và lưu vết, không thay thế cấu hình vận hành tại cơ sở. Bài dùng bản FHIR R4 cố định để tra cứu khái niệm; không khẳng định JSON ở mục 8 là tài nguyên FHIR hay các mã trạng thái, điều kiện duyệt, công thức `C/R` là quy định của HL7.

1. [HL7 FHIR R4 – DocumentReference](https://hl7.org/fhir/R4/documentreference.html): tra cứu vai trò metadata tài liệu, ngữ cảnh lượt, sự khác biệt giữa trạng thái tham chiếu và trạng thái tài liệu, cùng quan hệ thay thế. Dùng để đối chiếu ba lớp và lịch sử ở mục 2–4, không dùng để suy ra quyền cung cấp.
2. [HL7 FHIR R4 – Provenance](https://hl7.org/fhir/R4/provenance.html): tra cứu việc ghi nhận hoạt động tạo, sửa, ký tài nguyên và phiên bản đích cùng tác nhân, nguồn liên quan. Dùng để rà thiết kế bằng chứng và chuỗi phiên bản; không đồng nhất nguồn gốc với quyết định phê duyệt nội bộ.
3. [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra cứu nhật ký sự kiện phục vụ kiểm soát an ninh, tác nhân, thời điểm và kết quả thao tác, đồng thời phân biệt với Provenance. Dùng để rà việc kiểm toán truy cập và thay đổi, không coi có nhật ký là được cấp quyền.
