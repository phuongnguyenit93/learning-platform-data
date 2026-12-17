# Xác minh dịch vụ chưa làm, làm một phần hoặc đã hoàn tất trước khi hủy

> **Trọng tâm bài học:** Đặc tả cách hồ sơ hành chính tiếp nhận bằng chứng có nguồn, đúng đối tượng và đúng phiên bản trước khi bàn giao cho người xem xét. **Nguyên tắc cốt lõi:** Giữ riêng phát biểu của nguồn, kết quả kiểm tra dữ liệu, phản hồi hành chính và hồ sơ tài chính; bằng chứng thay đổi phải làm lộ rõ tiền đề cần xác minh lại thay vì sửa lịch sử.

> **Phạm vi:** Bài học phân tích bằng chứng trạng thái, quyền truy cập và bàn giao hồ sơ hành chính trong cơ sở y tế. Hệ thống tiếp nhận xác nhận từ nguồn có thẩm quyền, không tự đánh giá mức độ hoàn thành chuyên môn và không quyết định việc tiếp tục hay dừng chăm sóc. Tình huống thực hành chỉ là yêu cầu sao thêm bản tài liệu hành chính giả lập, tùy chọn, không phục vụ quyết định chuyên môn. Không dùng bài này để xác định quyền lợi, số tiền hoàn hay thao tác thanh toán thực tế.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Tách yêu cầu hủy, bằng chứng được cung cấp, quyết định hành chính và tình trạng tài chính thành các đối tượng riêng.
- Chỉ ra dữ kiện còn thiếu khi một xác nhận không có nguồn, phạm vi hoặc phiên bản rõ ràng.
- Thiết kế các nhánh tiếp nhận bằng chứng “chưa làm”, “một phần”, “hoàn tất” mà không biến chúng thành quy tắc tự động hủy hay hoàn tiền.
- Kiểm chứng tình huống cập nhật đến muộn, yêu cầu trùng và bản xác nhận bị thay thế bằng dữ liệu giả lập.
- Xác định thông tin tối thiểu mỗi vai trò được xem và lưu được dấu vết của từng quyết định.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một yêu cầu hủy có thể đến khi dữ liệu giữa các bộ phận chưa đồng bộ. Màn hình tiếp nhận ghi “đang chờ”, trong khi hệ thống nguồn vừa phát hành một xác nhận mới. Nếu ứng dụng coi nhãn trên màn hình là sự thật cuối cùng, hồ sơ hủy có thể dựa trên phiên bản đã hết hiệu lực.

BA cần đặc tả câu hỏi: **“Hồ sơ hành chính đang viện dẫn bằng chứng nào, của đúng đối tượng nào, do ai xác nhận, ở phiên bản nào?”** Câu hỏi này khác với đánh giá dịch vụ y tế đã thực hiện đến đâu. Những kết luận chuyên môn, nếu có, thuộc nguồn và người có thẩm quyền ngoài phạm vi bài học.

## 2. Tách đúng các đối tượng trước khi đọc trạng thái

Trong mô hình vận hành, mã người bệnh chỉ xác định chủ thể. Không thể dùng một trạng thái ở cấp chủ thể để kết luận cho mọi dòng dịch vụ của họ.

| Đối tượng | Ý nghĩa trong phân tích | Không được đồng nhất với |
| --- | --- | --- |
| Hồ sơ người bệnh | Định danh chủ thể và liên kết hồ sơ | Một lần đến cơ sở hoặc một dịch vụ |
| Lịch hẹn | Đặt chỗ trong thời gian, địa điểm, nguồn lực | Lượt khám đã phát sinh hoặc dịch vụ đã thực hiện |
| Lượt khám | Ngữ cảnh vận hành của lần tiếp nhận | Tất cả chỉ định đã kết thúc |
| Chỉ định/yêu cầu dịch vụ | Một yêu cầu có mã, phạm vi và phiên bản riêng | Bằng chứng thực hiện hoặc kết quả |
| Bản ghi kết quả | Đầu ra được quản lý theo phiên bản và quyền truy cập | Bằng chứng duy nhất để người làm hành chính đánh giá hoàn thành chuyên môn |
| Yêu cầu sao thêm bản hành chính | Công việc tùy chọn của tình huống thực hành | Chỉ định y tế hoặc việc cấp bản tài liệu thiết yếu cho chăm sóc |
| Hồ sơ tiếp nhận hủy | Tập hợp yêu cầu, bằng chứng và phản hồi của người được phân quyền | Lệnh dừng chăm sóc, xóa lịch sử hoặc chuyển tiền |
| Hồ sơ tài chính | Phân bổ trách nhiệm, chứng từ và phiên bản đối chiếu | Quyền sửa trạng thái nguồn hoặc kết luận về hoàn thành |

Một lịch hẹn trùng có thể là lý do người dùng mở hồ sơ hành chính, nhưng không chứng minh hai dòng dịch vụ là một. Tương tự, sau một quyết định gộp hồ sơ trùng đã được người có quyền phê duyệt, các mã lịch sử vẫn phải truy ngược được. Không dùng việc gộp hồ sơ để gộp luôn bằng chứng, chứng từ hoặc yêu cầu hủy khác nhau.

Nếu một bản kết quả được điều chỉnh, liên kết cũ phải còn chỉ được phiên bản đã được sử dụng lúc tiếp nhận hồ sơ. Phiên bản mới có quan hệ thay thế rõ ràng; việc đó không tự suy ra một yêu cầu hủy hay quyết định tài chính mới.

## 3. Ba loại thông tin thường bị nhập thành một

### 3.1. Trạng thái do nguồn xác nhận

Đây là phát biểu đã được một chủ thể có thẩm quyền cung cấp cho một phạm vi xác định. Ứng dụng hành chính ghi lại nguyên nghĩa và nguồn phát biểu, không tự tạo kết luận bằng cách đọc nội dung chuyên môn.

Trong bài thực hành, hệ thống nguồn giả lập phát các gói bằng chứng cho công việc sao thêm bản hành chính. Mỗi gói có một giá trị `completedFraction` nằm trong tập dữ liệu đề bài. Giá trị này là **dữ kiện đầu vào được cấp sẵn**, không phải công thức để suy ra mức hoàn thành dịch vụ y tế. Người học không được tính nó từ số tài liệu, số kết quả, thời gian chờ hoặc số tiền đã thu.

### 3.2. Trạng thái xác minh hồ sơ

Đây là kết quả kiểm tra về danh tính đối tượng, xuất xứ, phiên bản và quyền truy cập của bằng chứng. Ví dụ: `NEEDS_EVIDENCE`, `CONFLICT` hoặc `EVIDENCE_ACCEPTED`. Chấp nhận bằng chứng nghĩa là hồ sơ có nguồn tham chiếu hợp lệ cho bước xem xét hành chính; không có nghĩa là nội dung chuyên môn đã được hệ thống tự thẩm định.

### 3.3. Trạng thái quyết định hành chính và tài chính

Hồ sơ có thể đang chờ người có quyền xem xét, đã nhận phản hồi hoặc đã bàn giao. Các trạng thái ấy không thay thế trạng thái công việc nguồn. Trạng thái hoàn/điều chỉnh tài chính, nếu có trong hệ thống khác, cũng có vòng đời và thẩm quyền riêng.

HL7 FHIR R4 mô tả `Task` như một đối tượng theo dõi công việc và phân biệt nó với đối tượng được công việc đó tham chiếu. Bài học vận dụng ý tưởng tách công việc khỏi đối tượng nghiệp vụ; các mã dưới đây là thiết kế giáo dục riêng, không phải bảng mã FHIR. [Tham khảo Task, phần Scope and Usage và Boundaries and Relationships](https://hl7.org/fhir/R4/task.html).

## 4. Hợp đồng bằng chứng hành chính

Một nhãn “hoàn tất” không đủ nếu không biết nó áp dụng cho yêu cầu nào. Hợp đồng trao đổi cần nêu rõ các dữ kiện sau:

| Nhóm | Trường minh họa | Câu hỏi kiểm tra |
| --- | --- | --- |
| Đích | `subjectRef`, `encounterRef`, `requestRef` | Có đúng hồ sơ, đúng lượt và đúng yêu cầu không? |
| Phạm vi | `scopeCode`, `scopeVersion` | Xác nhận áp dụng cho toàn yêu cầu hay một phần được định danh riêng? |
| Nguồn | `evidenceId`, `issuerRef`, `issuerRole` | Đơn vị nào được phép cung cấp loại xác nhận này? |
| Phiên bản | `evidenceVersion`, `supersedes` | Có bản nào đã thay thế bản đang xem không? |
| Thời gian | `assertedAt`, `receivedAt` | Nguồn phát biểu lúc nào, hệ thống nhận lúc nào? |
| Phát biểu | `declaredState`, `completedFraction` | Giá trị nào thực sự được nguồn gửi, có phù hợp hợp đồng dữ liệu không? |
| Tiền đề | `requestVersion` | Bằng chứng đang nói về phiên bản yêu cầu nào? |
| Kiểm tra | `verifiedBy`, `verifiedAt`, `checkOutcome` | Ai đã kiểm tra xuất xứ, liên kết và quyền sử dụng? |
| Truy vết | `correlationId`, `evidenceRef` | Có lần theo được chuỗi sự kiện và bản bằng chứng chính xác không? |

Có giá trị khác `null` không đồng nghĩa dữ liệu đúng. Một `issuerRef` tồn tại nhưng không có quyền cho phạm vi đang xét vẫn là lỗi xác minh. Một gói dữ liệu có chữ “completed” nhưng thiếu `requestRef` không được ghép với yêu cầu “gần giống nhất”.

Nếu phạm vi thay đổi từ một bản sao sang một gói khác, bằng chứng cho phiên bản trước không mặc nhiên dùng lại được. Hồ sơ tiếp nhận phải giữ cả đích và phiên bản đã được dùng làm tiền đề.

**Hai chiều thời gian cần tách:** sự kiện được nhận muộn có thể nói về trạng thái trước đó. Thứ tự nhận không chứng minh thứ tự hiệu lực. Khi có nhiều nguồn không cùng thẩm quyền hoặc chuỗi phiên bản bị đứt, trạng thái xác minh là xung đột, không phải “chọn bản có giờ nhận lớn nhất”.

## 5. Ma trận tiếp nhận ba mức và các trạng thái chưa đủ dữ kiện

Bảng sau chỉ mô tả cách tiếp nhận **bằng chứng do đề bài cấp cho yêu cầu sao thêm bản hành chính**. Không dùng bảng để phân loại mức hoàn thành chăm sóc hay để quyết định dừng một dịch vụ y tế.

| Dữ kiện được nguồn giả lập cấp | Kết quả kiểm tra dữ liệu | Hồ sơ hành chính ghi nhận | Không tự động phát sinh |
| --- | --- | --- | --- |
| `NOT_STARTED`, phân số `0/1`, đúng đích và phiên bản | Hợp lệ theo hợp đồng đề bài | “Nguồn xác nhận chưa thực hiện công việc sao thêm bản” kèm tham chiếu | Chấp thuận hủy hoặc hoàn toàn bộ tiền |
| `PARTIAL`, phân số `1/2`, đúng đích và phiên bản | Hợp lệ theo hợp đồng đề bài | “Nguồn xác nhận thực hiện một phần công việc sao thêm bản” | Hủy một nửa, thu một nửa hay hoàn một nửa |
| `COMPLETED`, phân số `1/1`, đúng đích và phiên bản | Hợp lệ theo hợp đồng đề bài | “Nguồn xác nhận công việc sao thêm bản đã hoàn tất” | Tự bác yêu cầu hoặc tự sửa thành “chưa làm” |
| Không có gói xác nhận | Thiếu bằng chứng | `NEEDS_EVIDENCE`, ghi rõ dữ kiện thiếu | Suy ra `NOT_STARTED` từ màn hình trống |
| Gói bị bản mới thay thế | Không còn là tiền đề hiện hành | Giữ bản cũ trong lịch sử; đưa hồ sơ về chờ đối chiếu bản mới | Ghi đè hoặc xóa xác nhận cũ |
| Hai phát biểu khác nhau, chưa rõ quan hệ phiên bản | Xung đột | `CONFLICT`, chuyển người phụ trách dữ liệu | Lấy đa số, lấy nguồn dễ đọc nhất hoặc chọn trạng thái thuận tiện |
| Đúng chủ thể nhưng sai `requestRef` | Sai đích | `TARGET_MISMATCH` | Chuyển bằng chứng sang dòng khác theo suy đoán |

Một phân số hợp lệ về cú pháp vẫn có thể không phù hợp hợp đồng. Trong bộ giả lập này chỉ có ba cặp trạng thái/phân số được liệt kê. `COMPLETED` đi với `1/2` là lỗi dữ liệu của nguồn cần được làm rõ, không phải một bài toán để nhân viên hành chính tự giải thích.

Trong quy trình thực tế, nhận định về công việc chuyên môn phải đến từ người hoặc hệ thống có thẩm quyền. Hệ thống tiếp nhận không được thay thế nhận định ấy bằng một bộ quy tắc đọc hồ sơ bệnh án.

## 6. Luồng xác minh và điểm bàn giao

```mermaid
flowchart TD
    A[Tiếp nhận yêu cầu hành chính] --> B[Kiểm tra quyền và định danh đích]
    B -->|Sai quyền hoặc sai đích| C[Ghi nhận từ chối truy cập hoặc sai liên kết]
    B -->|Đúng| D[Nhận gói bằng chứng từ nguồn có thẩm quyền]
    D --> E{Đủ xuất xứ và chuỗi phiên bản?}
    E -->|Thiếu| F[Chờ bổ sung bằng chứng]
    E -->|Xung đột| G[Chờ chủ thể phụ trách dữ liệu làm rõ]
    E -->|Đủ| H[Lưu bản chụp bằng chứng được chấp nhận]
    H --> I[Bàn giao hồ sơ cho người xem xét hành chính]
    I --> J{Tiền đề đã thay đổi?}
    J -->|Có| K[Đánh dấu cần xác minh lại]
    K --> D
    J -->|Chưa| L[Ghi phản hồi đúng phạm vi và lưu vết]
    L --> M[Tài chính giữ quy trình và thẩm quyền riêng]
```

### 6.1. Tiếp nhận không có nghĩa là thực hiện hủy

Ứng dụng cấp mã hồ sơ, ghi người yêu cầu, đối tượng và lý do hành chính. Trong ví dụ, người dùng chỉ yêu cầu xem xét việc rút yêu cầu sao thêm bản. Không có thay đổi nào lên lịch hẹn, lượt khám, chỉ định hay kết quả y tế.

Một yêu cầu trùng có cùng mã nghiệp vụ và cùng nội dung phải trả về hồ sơ đã tồn tại. Không tạo thêm hồ sơ chỉ vì người dùng bấm lại. Nếu cùng mã yêu cầu nhưng phạm vi khác, hệ thống báo xung đột để làm rõ, không âm thầm coi là một bản gửi lại.

### 6.2. Xác minh xuất xứ và liên kết

Nhân sự được phân quyền kiểm tra các mã tham chiếu và quyền của nguồn phát biểu. Họ chỉ cần phần thông tin tối thiểu cho công việc. Việc mở hồ sơ xác minh không cấp thêm quyền đọc toàn bộ nội dung tài liệu được sao.

Nếu chủ thể liên quan đến một quyết định gộp hồ sơ trùng, hệ thống dùng liên kết định danh đã được phê duyệt và còn hiệu lực. Chưa có quyết định ấy thì ghi nhận sai khác định danh và chờ xử lý, không tự gộp để làm cho hồ sơ hủy “khớp”.

### 6.3. Chốt bản chụp làm tiền đề

Bản chụp lưu chính xác `requestVersion` và `evidenceVersion` đã kiểm tra. Người xem xét biết mình đang dùng bằng chứng nào, thay vì một đường dẫn luôn trỏ đến “bản mới nhất” mà không lưu phiên bản.

FHIR R4 `Provenance` mô tả nguồn gốc và hoạt động tạo hoặc sửa một phiên bản tài nguyên, bao gồm các chủ thể tham gia. Đó là tài liệu tham khảo cho yêu cầu truy nguyên trong bài; không phải quy tắc chấp thuận hủy. [Tham khảo Provenance, phần Scope and Usage](https://hl7.org/fhir/R4/provenance.html).

### 6.4. Tiền đề thay đổi trước khi ghi phản hồi

Nếu nguồn phát bằng chứng mới trong khi hồ sơ đang chờ xem xét, bản chụp cũ vẫn tồn tại nhưng không được trình bày như đã đối chiếu với thay đổi mới. Hồ sơ mang cờ `REVERIFY_REQUIRED` và có sự kiện chỉ rõ tiền đề đã thay đổi.

Đây là việc kiểm soát hồ sơ hành chính, không phải lệnh ngừng công việc chuyên môn. Các quyết định liên quan đến chăm sóc không nằm trong luồng tự động này.

## 7. Sản phẩm mẫu: yêu cầu sao thêm bản tùy chọn

### 7.1. Dữ liệu được cấp sẵn

Tất cả mã dưới đây là giả lập. Dùng ngày `D`, các mốc `T1` đến `T5` chỉ để mô tả thứ tự trong bài, không phải lịch phục vụ thực tế.

| Thành phần | Giá trị |
| --- | --- |
| Chủ thể giả lập | `PAT-SIM-29A` |
| Lịch hẹn tham chiếu | `APT-SIM-29A` |
| Lượt tiếp nhận tham chiếu | `ENC-SIM-29A` |
| Yêu cầu hành chính độc lập | `COPY-SIM-002`, phiên bản `r3` |
| Phạm vi | Sao thêm bản bộ tài liệu hành chính mô phỏng; không có nội dung chuyên môn |
| Tính chất | Tùy chọn, độc lập với chăm sóc và việc cấp tài liệu thiết yếu |
| Hồ sơ tiếp nhận | `CANCEL-INTAKE-SIM-002` |
| Người yêu cầu | `ACT-REQUESTER-02`, có quyền gửi yêu cầu hành chính cho đúng đối tượng |
| Nguồn bằng chứng | `ADMIN-SOURCE-SIM`, được bộ giả lập quy định là nguồn xác nhận công việc sao thêm bản |
| Người kiểm tra dữ liệu | `ACT-VERIFY-02` |
| Người xem xét hành chính | `ACT-REVIEW-02`, không đồng thời sửa gói bằng chứng nguồn |

Các mã lịch hẹn và lượt tiếp nhận chỉ giúp kiểm tra ngữ cảnh. Không có thao tác hủy hoặc sửa các đối tượng ấy. Bộ dữ liệu không cung cấp thông tin chẩn đoán, điều trị, điều kiện hưởng bảo hiểm hay quy tắc hoàn tiền.

### 7.2. Dòng sự kiện giả lập

| Mốc | Sự kiện | Cách ghi nhận trong hồ sơ |
| --- | --- | --- |
| `T1` | Nguồn gửi `EV-SIM-002/v1`, đích `COPY-SIM-002/r3`, trạng thái `NOT_STARTED`, phân số `0/1` | Lưu gói nguyên trạng và thời điểm nhận |
| `T2` | Tiếp nhận đề nghị xem xét rút yêu cầu sao thêm bản | Tạo một hồ sơ hành chính, chưa chấp thuận hủy |
| `T3` | Người kiểm tra xác nhận xuất xứ, quyền, đích và phiên bản của `v1` | `EVIDENCE_ACCEPTED`, bản chụp tiền đề là `r3 + v1` |
| `T4` | Nguồn gửi `EV-SIM-002/v2`, thay thế `v1`, trạng thái `PARTIAL`, phân số `1/2` | Giữ `v1`, lưu `v2`; hồ sơ cần xác minh lại |
| `T5` | Người kiểm tra đối chiếu `v2`, xác nhận liên kết hợp lệ theo dữ kiện đề bài | Tạo bản chụp tiền đề mới `r3 + v2`, bàn giao để người có quyền xem xét |

Kết thúc tình huống ở **bàn giao hồ sơ đã xác minh nguồn và phiên bản**. Chưa có kết luận chấp thuận hủy, không phát lệnh dừng công việc y tế, không xác định số tiền hoàn. `1/2` không tạo ra khoản hoàn 50%.

Nhánh thay thế độc lập: nếu đề bài cấp `EV-SIM-002/v3` với trạng thái `COMPLETED`, phân số `1/1`, thay thế `v2` trước khi có phản hồi hành chính, hồ sơ lại cần đối chiếu với `v3`. Không được ghi lùi thành `NOT_STARTED` để phù hợp yêu cầu ban đầu. Nhánh thay thế không cộng dồn vào một phép tính sản lượng hoặc tài chính.

### 7.3. Tài chính là một tập bằng chứng riêng

Để làm rõ trách nhiệm từng bên, màn hình có thể hiển thị liên kết đến bản phân bổ viện phí đã được nguồn tài chính cung cấp cho lượt tiếp nhận. Phần này **không phải chi phí của yêu cầu sao thêm bản** và không bị thay đổi bởi các sự kiện trong tình huống:

| Thành phần trách nhiệm | Cách thể hiện trong mô hình |
| --- | --- |
| Phần người bệnh chịu | Mã dòng phân bổ và phiên bản xác nhận của nguồn tài chính |
| Phần bên bảo hiểm chịu | Mã dòng riêng; phân biệt “được nguồn xác nhận”, “đã nhận tiền” và “đang đối chiếu” |
| Phần cơ sở hoặc bên khác chịu, nếu có | Dòng riêng, không gán mặc định sang người bệnh khi dữ liệu thiếu |
| Khoản đã thu, khoản còn phải thu | Tham chiếu chứng từ nguồn, không suy ra từ trạng thái công việc |
| Hồ sơ điều chỉnh hoặc hoàn, nếu được nguồn có quyền cung cấp | Đối tượng riêng với người phê duyệt, phiên bản và phạm vi riêng |

Đề bài không cấp số tiền hay điều kiện hưởng nên người học chỉ đặc tả liên kết và quyền xem. Không tự điền bằng không cho khoản thiếu, không tự phân bổ lại viện phí, không lấy phân số công việc sao thêm bản để tính hoàn hoặc giảm nghĩa vụ của bất kỳ bên nào.

### 7.4. Điểm thiết kế và tiêu chí chấp nhận

1. Với `EV-SIM-002/v1`, hồ sơ phải hiển thị đầy đủ nguồn và đích `COPY-SIM-002/r3`; không chỉ hiển thị nhãn “chưa làm”.
2. Khi nhận `v2`, bản chụp `v1` không bị sửa. Hồ sơ phải chỉ được sự kiện làm tiền đề cũ cần xác minh lại.
3. Sau `T5`, bàn giao chỉ mang nghĩa đã kiểm tra nguồn và phiên bản theo dữ kiện giả lập. Chưa có trạng thái “đã hoàn tiền”.
4. Cùng một sự kiện `EV-SIM-002/v2` đến hai lần chỉ tạo một thay đổi nghiệp vụ có hiệu lực; vẫn có thể lưu nhật ký nhận trùng nếu cần.
5. Một bằng chứng cho `COPY-SIM-OTHER/r3` không được ghép vào hồ sơ này dù cùng `PAT-SIM-29A`.
6. Không đổi `APT-SIM-29A`, `ENC-SIM-29A`, chỉ định, kết quả hoặc phân bổ viện phí qua luồng sao thêm bản.
7. Người kiểm tra không có quyền sửa phát biểu của `ADMIN-SOURCE-SIM`; nếu thấy mâu thuẫn, họ tạo yêu cầu làm rõ dữ liệu trong mô hình.
8. Nếu không nhận được gói bằng chứng, hồ sơ thể hiện “thiếu bằng chứng”, không mặc định công việc chưa làm.

### 7.5. Sản phẩm bàn giao hoàn chỉnh tại T5

Bảng sau là bản ghi mẫu đủ để người xem xét lần theo dữ liệu và biết giới hạn của lần bàn giao. Các mốc thời gian dùng đúng ký hiệu tình huống, không phải dấu thời gian triển khai. Mã trạng thái là quy ước của bài học, không phải mã FHIR; trường rỗng ở phần quyết định không được hiển thị thành “đã chấp thuận”.

| Trường bàn giao | Giá trị sau T5 | Ý nghĩa kiểm chứng |
| --- | --- | --- |
| `intakeRef` | `CANCEL-INTAKE-SIM-002` | Một hồ sơ tiếp nhận duy nhất |
| `subjectRef` | `PAT-SIM-29A` | Đích định danh của tình huống |
| `contextRefs` | `APT-SIM-29A`, `ENC-SIM-29A` | Chỉ tham chiếu ngữ cảnh, không sửa hai đối tượng |
| `requestRef / requestVersion` | `COPY-SIM-002 / r3` | Chốt đúng phiên bản yêu cầu sao thêm bản tùy chọn |
| `evidenceRef` | `EV-SIM-002/v2` | Bằng chứng nguồn đã đối chiếu ở T5 |
| `issuerRef` | `ADMIN-SOURCE-SIM` | Nguồn có quyền theo bộ giả lập |
| `declaredState / completedFraction` | `PARTIAL / 1/2` | Sao nguyên phát biểu nguồn, không diễn giải thành mức hoàn thành chăm sóc |
| `checkOutcome` | `EVIDENCE_ACCEPTED` | Chỉ chấp nhận xuất xứ, liên kết và phiên bản theo dữ kiện |
| `verifiedBy / verifiedAt` | `ACT-VERIFY-02 / T5` | Ai chịu trách nhiệm lần kiểm tra này |
| `supersededEvidenceRef` | `EV-SIM-002/v1` | Giữ được bản trước và quan hệ thay thế |
| `historyRefs` | Sự kiện T1–T5, bản chụp `r3 + v1`, bản chụp `r3 + v2` | Tái dựng được vì sao phải xác minh lại ở T4 |
| `reviewRecipient / reviewState` | `ACT-REVIEW-02 / AWAITING_REVIEW` | Đã chuyển đầu mối, chưa có phản hồi chấp thuận |
| `administrativeDecisionRef` | Chưa được cấp | Không tạo quyết định thay cho người xem xét |
| `financialDecisionRef` | Chưa được cấp trong bộ dữ liệu | Không tạo khoản hoàn hoặc thay đổi phân bổ trách nhiệm |
| `permittedScope` | Kiểm tra siêu dữ liệu, lưu bản chụp và bàn giao | Không mở rộng sang nội dung tài liệu, chỉ định hay kết quả |

**Bộ tiêu chí nghiệm thu đầu-cuối:** Với mỗi dòng, “Khi” là một thao tác mô phỏng trên dữ liệu hành chính; không thao tác hệ thống chăm sóc hoặc thanh toán thực tế.

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
| --- | --- | --- | --- |
| AC1 | Đích `COPY-SIM-002/r3`, quyền gửi hợp lệ, chưa có hồ sơ | Tiếp nhận ở T2 | Có đúng một `CANCEL-INTAKE-SIM-002`, ghi rõ chưa chấp thuận hủy |
| AC2 | Có `v1` đúng nguồn, đích và quyền | Kiểm tra ở T3 | Lưu bản chụp `r3 + v1` và người kiểm tra; không đổi yêu cầu nguồn |
| AC3 | Bản chụp `v1` đã được chấp nhận | Nhận `v2` khai báo thay `v1` ở T4 | Giữ nguyên `v1`, lưu `v2`, bật `REVERIFY_REQUIRED`; chưa bàn giao `v2` như đã kiểm tra |
| AC4 | Người kiểm tra còn quyền và đã đối chiếu `v2` ở T5 | Bàn giao | Có đủ các trường trong bảng sản phẩm, hiển thị `AWAITING_REVIEW`, không có kết luận hoàn tiền |
| AC5 | `EV-SIM-002/v2` đã được xử lý với cùng nội dung | Nhận lại chính sự kiện ấy | Không tạo thêm bản chụp có hiệu lực hoặc hồ sơ tiếp nhận thứ hai; nhật ký nhận trùng vẫn liên kết được |
| AC6 | Gói cùng chủ thể nhưng đích `COPY-SIM-OTHER/r3` | Đề nghị ghép vào hồ sơ | Ghi `TARGET_MISMATCH`, không thay tiền đề đúng đích trước đó, không sửa đối tượng khác |
| AC7 | Đang chờ phản hồi, nguồn cấp `v3` hợp lệ thay `v2` | Nhận nhánh thay thế độc lập | Yêu cầu xác minh lại theo phiên bản mới; không suy ra chấp thuận, bác bỏ hay số tiền từ `COMPLETED` |

### 7.6. Vì sao chọn các điểm thiết kế này?

| Điểm thiết kế | Lý do và hệ quả cho nghiệm thu |
| --- | --- |
| Chốt cả mã đích lẫn phiên bản yêu cầu | Cùng một người có nhiều yêu cầu và một yêu cầu có thể đổi phạm vi. Khóa chỉ bằng mã người bệnh dễ gắn nhầm bằng chứng; kiểm thử phải có đúng chủ thể nhưng sai yêu cầu như AC6. |
| Giữ bản chụp không bị ghi đè và lưu quan hệ thay thế | Người xem xét cần biết đã sử dụng tiền đề nào tại từng mốc. Chỉ hiển thị đường dẫn “mới nhất” sẽ che mất thay đổi giữa T3 và T5; AC3 phải kiểm tra bản cũ vẫn truy nguyên được. |
| Tách kết quả xác minh khỏi phản hồi và tài chính | Tính hợp lệ của liên kết không chứng minh quyền hủy hay số tiền. AC4 kiểm tra cả trạng thái chờ phản hồi và việc không sinh quyết định tài chính. |
| Chống lặp theo định danh sự kiện kèm kiểm tra nội dung | Nhận lại cùng gói không được tạo thêm hiệu lực. Nếu cùng định danh nhưng nội dung khác, đó là xung đột dữ liệu cần làm rõ, không được coi như gửi lại an toàn hoặc tự chọn bản đến sau. |

## 8. Quyền truy cập và lưu vết

Quyền mở hồ sơ hủy không phải quyền đọc tất cả hồ sơ người bệnh. Cần tách quyền theo hành động, đối tượng và mục đích:

| Vai trò giả lập | Thông tin được xem cho nhiệm vụ | Hành động được mô hình hóa | Không được tự làm |
| --- | --- | --- | --- |
| Người tiếp nhận | Định danh tối thiểu, mã yêu cầu, tình trạng hồ sơ | Ghi nhận đề nghị và chuyển đúng đầu mối | Đổi phát biểu nguồn, duyệt tài chính |
| Người kiểm tra dữ liệu | Bằng chứng tối thiểu và siêu dữ liệu nguồn/phiên bản | Ghi kết quả kiểm tra liên kết | Đánh giá hoàn thành chuyên môn hoặc sửa bằng chứng nguồn |
| Người xem xét hành chính | Bản chụp đã đối chiếu, phạm vi và lý do đề nghị | Ghi phản hồi trong phạm vi được phân quyền | Xóa lịch sử, quyết định ngoài thẩm quyền |
| Người đối chiếu tài chính | Tham chiếu hồ sơ hành chính và dòng tài chính thuộc quyền | Đọc dữ liệu cần thiết cho công việc riêng | Suy ra quyền hoàn từ phân số, sửa trạng thái nguồn |
| Người kiểm toán được phân quyền | Nhật ký, quyết định và phiên bản liên quan | Truy nguyên diễn biến | Thay đổi sự kiện gốc để làm khớp báo cáo |

Nhật ký cần ghi: ai, hành động nào, đối tượng và phiên bản nào, thời điểm, mục đích, kết quả kiểm tra quyền, mã liên kết hồ sơ và lý do khi bị từ chối. Không chép nội dung tài liệu nhạy cảm vào phần lý do tự do nếu mã tham chiếu đã đủ cho công việc.

FHIR R4 `AuditEvent` cung cấp mô hình ghi sự kiện phục vụ kiểm toán bảo mật, bao gồm thông tin tác nhân, thời điểm và kết quả. Bài học tham khảo mô hình này cho truy vết truy cập; nhật ký không tự chứng minh hoàn thành công việc và không thay thế quyết định có thẩm quyền. [Tham khảo AuditEvent, phần Scope and Usage và Resource Content](https://hl7.org/fhir/R4/auditevent.html).

Nếu quyền truy cập bị thu hồi trước khi một người xem xét hồ sơ, hệ thống kiểm tra lại quyền ở lần hành động tiếp theo. Việc trước đây từng xem được không tạo quyền vĩnh viễn. Bản chụp lưu cho truy vết cũng phải nằm trong vùng truy cập được kiểm soát.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân / hệ quả trong mô hình | Cách sửa cụ thể |
| --- | --- | --- |
| Chưa có kết quả nên chưa làm | Dùng khoảng trống dữ liệu thay cho phát biểu nguồn, ghi nhận kết luận không có căn cứ | Sai: màn hình trống → `NOT_STARTED`. Đúng: ghi `NEEDS_EVIDENCE` và chỉ rõ gói xác nhận còn thiếu. |
| Đã thu tiền nên đã hoàn tất | Trộn bằng chứng tài chính với công việc, khiến hồ sơ hành chính sử dụng sai loại tiền đề | Giữ chứng từ thu ở liên kết tài chính riêng; trường `evidenceRef` phải trỏ gói nguồn của đúng yêu cầu, không thay bằng mã thu tiền. |
| Một phần nghĩa là được hoàn theo cùng tỷ lệ | Trộn phát biểu về công việc với quyền lợi tài chính, tạo quyết định không có căn cứ | Sai: dùng `1/2` để ghi “hoàn 50%”. Đúng: giữ nguyên dữ kiện nguồn và để tham chiếu quyết định tài chính là chưa được cấp. |
| Lượt khám đóng thì mọi dòng dịch vụ đều hoàn tất | Suy rộng trạng thái cha sang dòng con, bỏ mất bằng chứng theo từng đích | Đối chiếu `requestRef + requestVersion + scopeVersion`; thiếu bằng chứng của đích thì ghi `NEEDS_EVIDENCE`, không sao trạng thái lượt khám. |
| Hai hồ sơ đã gộp nên hai yêu cầu hủy là một | Dùng liên kết định danh thay cho định danh giao dịch, dẫn tới mất lịch sử và nhầm chứng từ | Giữ riêng từng `intakeRef`, `requestRef` và bằng chứng; chỉ thêm tham chiếu quan hệ gộp đã được phê duyệt, không nhập hai hồ sơ tiếp nhận. |
| Bản nhận sau luôn là bản hiện hành | Nhầm thời điểm nhận với quan hệ hiệu lực, dùng sai dữ kiện đến muộn | Đối chiếu `issuerRef`, phiên bản và `supersedes`; nếu chưa chứng minh được quan hệ thay thế thì ghi `CONFLICT`, không chọn theo `receivedAt`. |
| Sửa bản cũ thành trạng thái mới là đủ | Ghi đè làm mất tiền đề từng được sử dụng, không tái dựng được lần bàn giao trước | Giữ `v1` và bản chụp `r3 + v1`; thêm `v2`, quan hệ thay thế và sự kiện `REVERIFY_REQUIRED` như T4. |
| Gửi đề nghị hủy là đã hủy | Đồng nhất thao tác gửi với quyết định, báo sai kết quả cho người yêu cầu | Hiển thị `AWAITING_REVIEW` khi mới bàn giao và để trống tham chiếu quyết định chưa được cấp; không dùng nhãn “đã hủy”. |

## Bài thực hành

### Bài A: Bằng chứng sai đích

Một hồ sơ tiếp nhận cho `COPY-SIM-A/r2` nhận gói có `subjectRef` đúng nhưng `requestRef = COPY-SIM-B/r2`. Nguồn gửi hợp lệ và phát biểu là `NOT_STARTED`, phân số `0/1`.

Hãy nêu trạng thái xác minh, thông tin cần ghi và những đối tượng tuyệt đối chưa được thay đổi. Đầu ra: một dòng kết quả gồm trạng thái, đích mong đợi, đích nhận được, phiên bản, người kiểm tra và một danh sách đối tượng không đổi. Không đánh giá công việc chuyên môn hay quyết định tài chính.

### Bài B: Thiếu dữ kiện tài chính

Bằng chứng cho yêu cầu sao thêm bản có xuất xứ hợp lệ. Màn hình tài chính chỉ có mã dòng phần người bệnh, chưa có bản xác nhận hiện hành của phần bên bảo hiểm. Nhân viên đề nghị điền phần còn thiếu là bằng không để đóng hồ sơ.

Hãy mô tả lỗi dữ liệu và cách thể hiện phần chưa đủ dữ kiện mà không tự phân bổ lại nghĩa vụ của các bên. Đầu ra: hai dòng đặc tả hiển thị cho phần người bệnh và phần bảo hiểm, kèm một tiêu chí Given–When–Then kiểm chứng không thay dữ liệu thiếu bằng số không.

### Bài C: Bản cập nhật thay thế

Hồ sơ dùng tiền đề `r4 + E1`. Nguồn được phép gửi `E2`, khai báo thay thế `E1`, đúng `r4`, trạng thái `PARTIAL` và phân số cấp sẵn `1/2`. `E2` đến sau khi đã bàn giao nhưng trước phản hồi hành chính.

Hãy liệt kê các bản cần giữ, trạng thái của tiền đề cũ và nội dung tối thiểu cần có trong lần bàn giao mới. Đầu ra: bảng ba bước nhận cập nhật → xác minh lại → bàn giao, mỗi bước có phiên bản và điều kiện chuyển. Không suy ra tỷ lệ hoàn tiền.

### Bài D: Tổng hợp gửi lại, quyền bị thu hồi và mâu thuẫn dữ liệu

Một bài độc lập dùng yêu cầu sao thêm bản tùy chọn `COPY-SIM-D/r1`. Hồ sơ đã chấp nhận `ED/v1` từ `ADMIN-SOURCE-SIM-D`, trạng thái nguồn `NOT_STARTED`, phân số cấp sẵn `0/1`. Cả đích và quyền nguồn đều hợp lệ theo đề bài. Sau đó xảy ra ba sự kiện theo thứ tự: (1) nhận lại đúng `ED/v1` với cùng nội dung; (2) quyền xem xét của `ACT-REVIEW-D` bị thu hồi; (3) nhận `ED/v2` khai báo thay `v1` nhưng cặp dữ kiện nguồn là `COMPLETED + 1/2`, không phù hợp hợp đồng.

Đầu ra: lập ba dòng kết quả xử lý tương ứng ba sự kiện, nêu tác động lên bản chụp cũ và lần bàn giao tiếp theo; viết thêm hai tiêu chí Given–When–Then cho chặn truy cập và phát hiện mâu thuẫn. Không đọc nội dung tài liệu, không tự sửa cặp dữ kiện nguồn và không quyết định hủy hoặc hoàn.

### Đáp án gợi ý bài thực hành

<details>
<summary>Xem hướng đối chiếu sau khi tự làm</summary>

- **Bài A:** `TARGET_MISMATCH`. Ghi cả đích được yêu cầu và đích nguồn gửi, phiên bản, người kiểm tra và lý do không ghép. Không sửa yêu cầu khác, lịch hẹn, lượt khám, chỉ định, kết quả hay chứng từ. Nguồn đúng quyền không khắc phục được sai đích.
- **Bài B:** Phần chưa có xác nhận là chưa đủ dữ kiện, không phải bằng không. Giữ dòng người bệnh đã có với nguồn và phiên bản, không khẳng định đó là dữ liệu hiện hành nếu chưa kiểm tra; phần bảo hiểm hiển thị tình trạng chờ nguồn xác nhận. Tiêu chí mẫu: **Cho trước** chưa có bản xác nhận bảo hiểm hiện hành, **khi** hiển thị dữ liệu đối chiếu, **thì** trạng thái là chưa đủ dữ kiện và không ghi số không hay chuyển trách nhiệm sang người bệnh. Hồ sơ sao thêm bản không cấp quyền thay đổi phân bổ viện phí hoặc quyết định hoàn.
- **Bài C:** Giữ `E1`, `E2`, bản chụp tiền đề cũ và sự kiện nhận cập nhật. Không tự thay phát biểu nguồn bằng một quyết định hủy. Bảng đầu ra mẫu:

| Bước | Phiên bản và trạng thái | Điều kiện / đầu ra |
| --- | --- | --- |
| Nhận cập nhật | Giữ `r4 + E1`, lưu `E2` và `supersedes = E1`; bật `REVERIFY_REQUIRED` | Chưa trình bày `E2` như đã xác minh; không sửa bản cũ |
| Xác minh lại | Đối chiếu `r4 + E2`, quyền nguồn, đích và quan hệ thay thế | Chỉ chấp nhận bản chụp mới nếu đủ dữ kiện; còn mâu thuẫn thì ghi xung đột |
| Bàn giao | Tiền đề mới `r4 + E2`, tham chiếu lịch sử `E1` | Ghi người kiểm tra, thời điểm kiểm tra thực tế của lần mô phỏng và đầu mối còn quyền; vẫn chờ phản hồi hành chính |

- **Bài D:** (1) Nhận trùng cùng nội dung không tạo thêm hiệu lực; giữ bản chụp `ED/v1` và có thể ghi nhật ký lần nhận. (2) Lần hành động tiếp theo của `ACT-REVIEW-D` bị từ chối vì quyền hiện hành đã bị thu hồi; không vì đã từng có quyền mà cho xem bản chụp. (3) Lưu nguyên `ED/v2` cùng lỗi dữ liệu, ghi `CONFLICT` và tiền đề cần đối chiếu lại; giữ `v1` như lịch sử, không trình bày nó như đã xác minh với thay đổi mới. Chưa có bản chụp mới được chấp nhận và chưa bàn giao như hồ sơ sạch. Tiêu chí quyền: **Cho trước** quyền đã thu hồi, **khi** người ấy mở hồ sơ, **thì** từ chối và lưu sự kiện tối thiểu, không lộ nội dung. Tiêu chí bằng chứng: **Cho trước** `v2` có cặp ngoài hợp đồng, **khi** kiểm tra, **thì** giữ nguyên dữ liệu nguồn, ghi xung đột để người phụ trách dữ liệu làm rõ, không tự đổi `1/2` thành `1/1`. Cách này bảo toàn truy nguyên mà không hợp thức hóa dữ liệu mâu thuẫn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một gói có đúng `subjectRef` và đúng nguồn vẫn có thể bị từ chối ghép vào hồ sơ?
2. `EVIDENCE_ACCEPTED` chứng minh điều gì, và không chứng minh điều gì về phản hồi hành chính?
3. Khi chỉ có `receivedAt` lớn hơn mà không rõ `supersedes`, vì sao chưa thể kết luận đó là bản thay thế?
4. Bản ghi truy nguyên nguồn và nhật ký truy cập trả lời hai câu hỏi khác nhau nào?
5. Khi bằng chứng nguồn ghi `COMPLETED` nhưng người yêu cầu vẫn đề nghị xem xét rút yêu cầu sao thêm bản, ứng dụng có tự bác đề nghị không? Vì sao?
6. Sau khi gộp hồ sơ trùng được phê duyệt hoặc điều chỉnh phiên bản kết quả, điều gì phải được giữ để truy ngược tiền đề của hồ sơ hành chính?

<details>
<summary>Xem đáp án gợi ý 6 câu hỏi tự kiểm tra</summary>

1. **Còn phải đúng đích, phạm vi và phiên bản yêu cầu, cùng quyền dùng bằng chứng.** Một chủ thể có nhiều yêu cầu độc lập; đúng chủ thể không làm cho bằng chứng của yêu cầu khác trở nên hợp lệ.
2. **Chứng minh kết quả kiểm tra xuất xứ, liên kết, phiên bản và quyền theo dữ kiện được cấp.** Nó không phải quyết định chấp thuận hủy, xác nhận hoàn thành chuyên môn hoặc quyền hoàn tiền, vì các loại kết luận này có thẩm quyền riêng.
3. **Thời điểm nhận chỉ mô tả lúc hệ thống nhận được gói.** Một gói đến muộn có thể thuộc lịch sử; cần nguồn có quyền, chuỗi phiên bản và quan hệ thay thế để xác định tiền đề được dùng.
4. **Truy nguyên nguồn hỏi dữ liệu được tạo hoặc sửa từ đâu, bởi ai, cho phiên bản nào; nhật ký truy cập hỏi ai đã làm hành động gì, vào lúc nào và kết quả kiểm tra quyền ra sao.** Một lần mở hồ sơ không tự xác nhận nguồn gốc phát biểu hoặc mức hoàn thành công việc.
5. **Không tự bác.** Ứng dụng lưu nguyên phát biểu và bàn giao hồ sơ có tiền đề rõ ràng cho người có quyền xem xét. Trạng thái công việc nguồn không phải bảng quy tắc quyết định chấp thuận, bác bỏ hoặc số tiền.
6. **Giữ mã gốc, liên kết gộp đã phê duyệt, phiên bản bằng chứng/kết quả đã viện dẫn và bản chụp từng lần bàn giao.** Liên kết mới không được xóa đích lịch sử, nếu không sẽ không biết người xem xét đã dùng dữ kiện nào.

</details>

## Checklist nghiệm thu

- [ ] Kiểm tra mô hình tách hồ sơ người bệnh, lịch hẹn, lượt khám, yêu cầu, kết quả và hồ sơ tiếp nhận; không dùng chung một trạng thái.
- [ ] Mọi bằng chứng bàn giao có nguồn được phép, đúng đích, phạm vi, phiên bản yêu cầu và phiên bản bằng chứng.
- [ ] Thử không có gói xác nhận: nhận `NEEDS_EVIDENCE`, không tự ghi `NOT_STARTED`.
- [ ] Thử đúng chủ thể nhưng sai yêu cầu: nhận `TARGET_MISMATCH`, không ghép theo suy đoán.
- [ ] Thử gói thay thế hợp lệ: giữ bản cũ, lưu quan hệ thay thế, yêu cầu xác minh lại trước lần bàn giao mới.
- [ ] Thử cặp `COMPLETED + 1/2` hoặc chuỗi thay thế chưa rõ: ghi xung đột, không tự sửa phát biểu nguồn.
- [ ] Thử gửi lại cùng định danh và nội dung: không tạo hiệu lực trùng; cùng định danh nhưng khác nội dung phải được nhận diện là xung đột.
- [ ] Thử quyền đã thu hồi: lần đọc hoặc phản hồi tiếp theo bị kiểm tra lại quyền và không lộ bản chụp ngoài phạm vi.
- [ ] Nhật ký cho biết tác nhân, hành động, đích/phiên bản, mốc thời gian, kết quả và liên kết hồ sơ; không chứa bản sao nội dung nhạy cảm không cần thiết.
- [ ] Bản bàn giao ghi rõ chưa có phản hồi/quyết định nếu nguồn chưa cấp; không hiển thị tiếp nhận thành “đã hủy”.
- [ ] Dòng trách nhiệm người bệnh, bảo hiểm và bên khác được tham chiếu riêng; dữ liệu thiếu không thành số không, phân số công việc không sinh khoản hoàn.
- [ ] Chạy tình huống T1–T5 và nhánh thay thế độc lập: lịch hẹn, lượt khám, chỉ định, kết quả và dữ liệu tài chính không bị luồng này sửa.

## Kết luận

Điểm đầu ra của xác minh là một hồ sơ có **đúng đích, đúng phạm vi, nguồn được phép, phiên bản truy nguyên được và giới hạn quyết định rõ ràng**. Ba nhãn chưa làm, làm một phần và hoàn tất chỉ có ý nghĩa trong phạm vi nguồn đã xác nhận. Bằng chứng thiếu hoặc xung đột phải được thể hiện trung thực. Không biến khoảng trống dữ liệu thành kết luận hoàn thành, chấp thuận hủy, quyền hoàn tiền hoặc chỉ dẫn chăm sóc.

## Tài liệu tham khảo

1. [HL7 FHIR R4 v4.0.1 — Task](https://hl7.org/fhir/R4/task.html). Tra phần *Scope and Usage* và *Boundaries and Relationships* để phân biệt công việc theo dõi với đối tượng được tham chiếu; không dùng trạng thái Task làm quy tắc hoàn tiền.
2. [HL7 FHIR R4 v4.0.1 — Provenance](https://hl7.org/fhir/R4/provenance.html). Tra hoạt động tạo/sửa một phiên bản tài nguyên, tác nhân và đích tham chiếu để thiết kế khả năng truy nguyên bằng chứng.
3. [HL7 FHIR R4 v4.0.1 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Tra mô hình sự kiện kiểm toán bảo mật, chủ thể tham gia và kết quả để đặc tả lưu vết truy cập, tách khỏi phát biểu nguồn.

Các nguồn được mở kiểm tra khi biên soạn. Bài chủ đích tham chiếu bản R4 cố định; bộ mã, gói bằng chứng và tiêu chí nghiệm thu trong bài là mô hình giáo dục riêng, không khẳng định tuân thủ một hồ sơ triển khai FHIR hoặc quy định hoàn tiền thực tế.
