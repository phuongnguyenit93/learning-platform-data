# Xác minh khoản bị từ chối trước khi chuyển thành nghĩa vụ người bệnh

> **Trọng tâm:** Tên bài nêu một tình huống cần chặn suy diễn, không phải một hướng dẫn chuyển trách nhiệm. Nhãn “bị từ chối” **không tạo ra nghĩa vụ của người bệnh**. Bài học chỉ thiết kế bước rà soát dữ liệu mô phỏng, giữ chênh lệch để kiểm tra, lưu vết và kiểm soát truy cập. Không có trạng thái, thao tác hay đầu ra nào xác lập bên phải chịu viện phí.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Chỉ ra ít nhất bốn kết luận không được suy ra từ một nhãn phản hồi âm tính.
2. Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và gói rà soát, không thay thế khóa của đối tượng này bằng khóa của đối tượng khác.
3. Xếp một gói cờ đã ký mô phỏng vào hàng chờ rà soát hoặc giữ chênh lệch, kèm đúng phiên bản và lý do dữ liệu.
4. Mô tả được dấu vết cần giữ khi bản đầu vào thay đổi hoặc khi quyền truy cập bị từ chối.
5. Chứng minh rằng điểm kiểm tra không làm phát sinh quyền truy cập, không bỏ qua điểm giữ và không đại diện cho trách nhiệm tài chính.

## 1. Bối cảnh và phạm vi

Trong chương Đối soát bảo hiểm, một nhãn phản hồi có thể bị hiểu nhầm thành kết luận về trách nhiệm của một bên. Vấn đề cần phân tích ở đây là: hệ thống đã nhận đúng gói dữ liệu chưa, đang xem phiên bản nào, có mâu thuẫn nào cần giữ lại và ai được xem hoặc ghi nhận kết quả rà soát?

Bài sử dụng duy nhất **các cờ đầu vào hư cấu có xác nhận ký mô phỏng**, cùng điểm kiểm tra không quy đổi. Không dùng hồ sơ thật, biểu mẫu thật, hồ sơ yêu cầu thanh toán thật, số tiền, tỷ lệ chi trả hay quy tắc bảo hiểm thực tế. Mã, vai trò và quy trình dưới đây đều do bài học tự định nghĩa trong một môi trường huấn luyện biệt lập.

Không ôn lại kỹ thuật BA tổng quát. Bài tập trung vào cách đặt ranh giới cho một khâu dữ liệu trong vận hành cơ sở y tế. Không đánh giá điều kiện hưởng bảo hiểm, quyền lợi, nghĩa vụ pháp lý, trách nhiệm chi trả, thu tiền, thanh toán hoặc nội dung chuyên môn y tế. Việc không thiết kế phần xác định bên chịu viện phí là một **giới hạn có chủ đích**, không phải một kết luận rằng một bên nào đó chịu hoặc không chịu khoản nào.

## 2. Tách nhãn đầu vào khỏi kết luận

### 2.1. “Bị từ chối” ở đây chỉ là nhãn của gói huấn luyện

Gói mô phỏng có thể mang cờ `negative_label_present=true`. Cờ này chỉ cho biết bộ dữ liệu bài tập chứa một nhãn phản hồi âm tính. Người học không đọc lý do thực tế, không giải thích quy định và không suy đoán vì sao nhãn xuất hiện.

Các suy diễn sau đều nằm ngoài mô hình:

| Suy diễn không được phép | Cách ghi nhận đúng trong bài |
|---|---|
| Có nhãn từ chối nên người bệnh phải chịu khoản đó | Chỉ ghi nhận đã thấy nhãn mô phỏng; không có đầu ra về bên chịu |
| Không tìm thấy một bản ghi nên một bên không còn trách nhiệm | Đánh dấu thiếu dữ liệu theo cờ đã ký, giữ để rà soát |
| Đủ cờ kiểm tra nên nhãn đầu vào chắc chắn đúng về nội dung | Chỉ ghi nhận gói đủ điều kiện cho bước rà soát dữ liệu |
| Người rà soát xác nhận xong nên được mở thao tác chuyển trách nhiệm | Kết thúc tại ghi nhận rà soát; mô hình không có thao tác chuyển |
| Có chữ ký nên mọi nội dung và mọi quyền truy cập đều hợp lệ | Tách trạng thái xác thực gói, tính nhất quán dữ liệu và quyền truy cập |
| Điểm kiểm tra thấp hoặc bằng không chứng tỏ người bệnh phải chịu | Điểm chỉ phục vụ bài tập, không mang ý nghĩa tài chính |

Hai câu “đã kiểm tra nguồn” và “đã xác định bên chịu” không đồng nghĩa. Bài này chỉ cho phép câu thứ nhất khi có đủ dấu vết tương ứng. Ngay cả khi toàn bộ cờ đều thuận lợi, cũng không xuất hiện câu thứ hai.

### 2.2. Đầu ra được phép và không được phép

Đầu ra được phép gồm trạng thái rà soát, mã lý do chênh lệch, tham chiếu phiên bản, vai trò xử lý, ghi nhận truy cập và điểm kiểm tra mô phỏng. Nhận xét tự do chỉ được mô tả vấn đề dữ liệu, chẳng hạn “gói v1 có cờ liên kết chưa nhất quán”.

Đầu ra không được phép gồm bên chịu viện phí, số tiền phải trả, kết luận đủ điều kiện hưởng, đánh giá hợp đồng hoặc pháp luật, hướng dẫn thu tiền, chứng từ, lệnh điều chuyển hay nội dung chẩn đoán, điều trị. Mô hình cũng không gửi thông báo trách nhiệm cho người bệnh hay tổ chức nào.

## 3. Các đối tượng cần phân biệt

Một lượt rà soát không được lấy tên người bệnh làm khóa ghép. Trong bộ giả lập, mỗi đối tượng có mã riêng; các quan hệ giữa chúng chỉ được tiếp nhận qua gói cờ có xác nhận ký mô phỏng.

| Đối tượng | Mã giả lập trong ca chính | Vai trò đối với rà soát |
|---|---|---|
| Hồ sơ người bệnh | `DEMO-P-04` | Đầu mối định danh giả lập, không chứa thông tin cá nhân |
| Lịch hẹn | `DEMO-A-04` | Đối tượng lịch, không chứng minh đã hình thành lượt khám |
| Lượt khám | `DEMO-E-04` | Đối tượng vận hành riêng, không đồng nhất với lịch hẹn |
| Chỉ định dịch vụ | `DEMO-O-04` | Tham chiếu công việc dịch vụ, không dùng để suy ra nội dung chuyên môn |
| Kết quả | `DEMO-R-04/v1`, `DEMO-R-04/v2` | Chỉ có chỉ dấu phiên bản, không chứa giá trị kết quả |
| Gói rà soát | `DEMO-Q-04/v1`, `DEMO-Q-04/v2` | Tập cờ đầu vào được ký mô phỏng, không phải hồ sơ thanh toán |
| Lần rà soát | `DEMO-V-04/1`, `DEMO-V-04/2` | Ghi nhận đã rà gói nào, theo quy tắc nào |

Ví dụ, một người có hai lịch hẹn giả lập không tự động tạo ra hai lượt khám hay hai đối tượng cần rà soát. Khi cờ `appointment_link_consistent` không xác nhận được liên kết, bài chỉ giữ chênh lệch. Không tự xóa lịch, gộp lượt, gộp hồ sơ hoặc giải thích hệ quả tài chính.

Khi có dấu hiệu hồ sơ trùng, bài cũng không hướng dẫn gộp. Hệ thống bài tập chỉ lưu `duplicate_link_clear=false`, tham chiếu gói hiện hành và chuyển sang trạng thái giữ. Một phiên bản gói mới do vai trò nguồn mô phỏng phát hành có thể mô tả quan hệ đã được làm rõ; lần rà soát cũ vẫn được bảo toàn.

## 4. Hợp đồng dữ liệu mô phỏng

### 4.1. Thế nào là cờ đã ký trong bài này?

Mỗi gói có vỏ bao gồm mã gói, phiên bản, nhãn người ký hư cấu, mã xác nhận ký mô phỏng và các cờ. Nhãn `DEMO-SIGN-*` không phải chữ ký điện tử, chứng thư hay bằng chứng được dùng ngoài bài tập. Tính xác thực được cung cấp dưới dạng kết quả kiểm tra ký giả lập trong bộ đề; người học không triển khai hoặc tự nhận đã xác minh mật mã.

Một gói mang nhãn đã ký vẫn có thể khai báo `signature_check=FAIL`. Khi đó không dùng các cờ nội dung của gói để cho phép tiếp tục. Chỉ dùng thông tin nhận tối thiểu và kết quả kiểm tra ký do bộ đề cung cấp để ghi nhận điểm giữ. Không tự sửa cờ thành giá trị thuận lợi.

Gói thiếu nhãn ký, thiếu kết quả kiểm tra ký hoặc kết quả kiểm tra chưa rõ đều được giữ. Không bổ sung giả định “chắc là đã ký”. Tất cả dữ kiện trong ví dụ dưới đây thuộc bộ giả lập khép kín này, không được thay bằng dữ liệu thật.

### 4.2. Từ điển cờ đầu vào

`TRUE` và `FALSE` là giá trị được bộ đề khai báo. `UNKNOWN` là giá trị thiếu/chưa xác nhận trong bài, **không được ép thành FALSE hoặc TRUE**.

| Cờ đã ký mô phỏng | TRUE có nghĩa trong bài | FALSE hoặc UNKNOWN dẫn tới |
|---|---|---|
| `negative_label_present` | Gói chứa nhãn âm tính mô phỏng thuộc phạm vi bài | Giữ do nhãn không khớp hoặc chưa rõ |
| `snapshot_complete` | Tập tham chiếu tối thiểu của gói đã có đủ | Giữ do thiếu/chưa rõ tập tham chiếu |
| `identity_link_consistent` | Liên kết định danh giả lập được bộ đề xác nhận nhất quán | Giữ chênh lệch liên kết |
| `appointment_link_consistent` | Liên kết lịch hẹn với đối tượng liên quan đã nhất quán | Giữ chênh lệch lịch |
| `duplicate_link_clear` | Bộ đề không còn gắn vấn đề liên kết trùng chưa làm rõ | Giữ chênh lệch trùng liên kết |
| `cancellation_marker_clear` | Các chỉ dấu vòng đời hủy trong gói không mâu thuẫn | Giữ chênh lệch chỉ dấu vòng đời |
| `result_version_consistent` | Tham chiếu phiên bản kết quả nhất quán với gói | Giữ chênh lệch phiên bản |
| `source_ack_present` | Có ghi nhận xác nhận nguồn giả lập cho phiên bản đó | Giữ do thiếu/chưa rõ xác nhận nguồn |

Các cờ không xác nhận dịch vụ phù hợp, không xác nhận một bên phải chịu phí, không mang nghĩa đủ điều kiện hưởng. `cancellation_marker_clear` chỉ nói về chỉ dấu dữ liệu, không hướng dẫn hủy dịch vụ, hoàn tiền hay xử lý giao dịch. Tương tự, `result_version_consistent` không đánh giá một kết quả y tế đúng hay sai.

Ngoài gói nội dung, bộ đề cung cấp **thẻ truy cập đã ký mô phỏng** theo từng hành động: vai trò, phạm vi gói/phiên bản, hành động được phép, mục đích huấn luyện và `access_check=ALLOW|DENY|UNKNOWN`. Thẻ này độc lập với nhãn âm tính và điểm kiểm tra. Thẻ ALLOW cho hành động đọc không cho phép ghi nhận rà soát hoặc đọc nhật ký thô.

## 5. Trạng thái và điểm giữ chênh lệch

### 5.1. Mô hình trạng thái chỉ dành cho rà soát

| Trạng thái | Ý nghĩa giới hạn | Không có nghĩa là |
|---|---|---|
| `RECEIVED` | Đã ghi nhận vỏ gói giả lập | Đã tin các cờ bên trong |
| `DISCREPANCY_HOLD` | Có điều kiện dữ liệu cần giữ để làm rõ | Một bên phải chịu trách nhiệm hoặc nội dung đã sai chắc chắn |
| `REVIEW_READY` | Gói hiện hành đủ điều kiện để vai trò phù hợp rà dữ liệu | Đã xác định nghĩa vụ hoặc được phép thu tiền |
| `IN_REVIEW` | Một lần rà đang bám vào đúng phiên bản gói | Có thể sửa nguồn gốc của gói |
| `REVIEW_RECORDED` | Đã ghi nhận rà soát dữ liệu cho phiên bản được chỉ rõ | Đã ra quyết định tài chính, bảo hiểm hoặc chuyên môn |
| `SUPERSEDED` | Có phiên bản mới thay thế cho lần xem hiện hành | Lịch sử cũ được phép bị xóa |

`ACCESS_DENIED` là kết quả của một yêu cầu truy cập, không phải nhãn nghiệp vụ của gói. Một người bị từ chối đọc không làm gói chuyển thành sai hoặc đúng. Trạng thái gói chỉ do tiến trình rà soát giả lập có quyền ghi trạng thái xử lý; người không có quyền chỉ nhận phản hồi tối thiểu của chính yêu cầu đó.

```mermaid
flowchart TD
    A[Nhận vỏ gói mô phỏng] --> B{Kết quả kiểm tra ký PASS?}
    B -- Không hoặc chưa rõ --> H[Giữ chênh lệch và lưu lý do]
    B -- Có --> C{Tất cả cờ bắt buộc TRUE?}
    C -- Không hoặc UNKNOWN --> H
    C -- Có --> D[REVIEW_READY cho phiên bản hiện hành]
    D --> E{"Thẻ đọc và ghi nhận đều ALLOW?"}
    E -- Không hoặc chưa rõ --> X[Từ chối yêu cầu và lưu vết tối thiểu]
    E -- Có --> F[IN_REVIEW bám đúng phiên bản]
    F --> G{Phiên bản vẫn hiện hành?}
    G -- Không --> J[Giữ lịch sử và rà lại phiên bản mới]
    G -- Có --> K[REVIEW_RECORDED chỉ về dữ liệu]
    H --> L[Chờ gói bổ sung có ký mô phỏng]
    L --> A
```

Sơ đồ dừng tại rà soát. Không có mũi tên ngầm từ `REVIEW_RECORDED` tới xác lập người chịu phí. Không xây một thao tác ẩn để thực hiện điều đó.

### 5.2. Nguyên tắc giữ và mở lại

1. Mỗi điểm giữ có mã lý do, gói/phiên bản, cờ liên quan, vai trò nguồn cần làm rõ và sự kiện tạo điểm giữ.
2. Có nhiều chênh lệch thì ghi đủ nhiều lý do, không thay bằng một dòng “bị từ chối”.
3. Không mở lại chỉ vì đã chờ lâu, điểm thấp hoặc người thao tác có vai trò cao hơn.
4. Chỉ đánh giá lại trên gói mới hoặc xác nhận bổ sung có ký mô phỏng, được tham chiếu rõ ràng. Không gõ đè lên bản gói đã nhận.
5. Một lý do được làm rõ không xóa các lý do khác. Gói mới vẫn phải qua đầy đủ kiểm tra ký và cờ bắt buộc.
6. Ghi nhận gói mới không xóa lần rà soát cũ. Khi phiên bản thay đổi trong lúc rà, không ghi kết quả cũ thành kết quả cho bản mới.

“Giữ” chỉ giữ tiến trình bài tập ở điểm kiểm tra dữ liệu. Nó không phải quyết định ngăn người bệnh sử dụng dịch vụ, không phải lệnh với bộ phận thu tiền và không làm thay đổi bất kỳ hồ sơ hay giao dịch thật nào.

## 6. Điểm kiểm tra không quy đổi

Bài dùng **điểm R**, một đơn vị hư cấu không quy đổi sang tiền, tỷ lệ bảo hiểm, mức tổn thất, mức ưu tiên y tế hoặc nghĩa vụ của bất kỳ ai. Điểm chỉ minh họa việc gắn dấu mức độ cần chú ý của chênh lệch dữ liệu trong một tập bài tập.

| Cờ trong gói có kiểm tra ký PASS | Giá trị khác TRUE | Điểm R |
|---|---|---:|
| `identity_link_consistent` | FALSE hoặc UNKNOWN | 3 |
| `appointment_link_consistent` | FALSE hoặc UNKNOWN | 2 |
| `duplicate_link_clear` | FALSE hoặc UNKNOWN | 4 |
| `cancellation_marker_clear` | FALSE hoặc UNKNOWN | 2 |
| `result_version_consistent` | FALSE hoặc UNKNOWN | 5 |

Chỉ năm cờ trong bảng được cộng điểm, mỗi cờ tối đa một lần cho một phiên bản gói. Các cờ bắt buộc khác vẫn có thể giữ gói dù không có điểm. Gói không có kiểm tra ký PASS mang điểm `NOT_SCORED`, không mang điểm 0.

Ví dụ, cờ trùng liên kết FALSE và cờ phiên bản kết quả FALSE tạo `4 + 5 = 9 R`. Nếu ở bản mới hai cờ đều TRUE thì bản mới có 0 R, còn bản cũ vẫn ghi 9 R. Không lấy 9 trừ 0, không cộng hai phiên bản và không gọi đây là giảm trừ, dư nợ hoặc điều chỉnh tiền.

Ba quy tắc độc lập phải luôn đúng:

- **Điểm không quyết định giữ hay mở.** Chỉ một cờ bắt buộc chưa rõ cũng đủ giữ, kể cả 0 R.
- **Điểm không cấp quyền.** Người có thẻ truy cập DENY không được xem thêm vì gói có điểm cao.
- **Điểm không mô tả con người.** Không dùng R để xếp hạng người bệnh, đánh giá khả năng chi trả hoặc suy ra nội dung y tế.

Nếu giao diện hiển thị R, phải hiện đủ nhãn “điểm bài tập, không quy đổi” và phiên bản gói. Không dùng ký hiệu tiền tệ hoặc cột mang tên “phần người bệnh” bên cạnh điểm.

## 7. Phân vai và lưu vết

### 7.1. Các vai trò hư cấu

| Vai trò | Được phép khi thẻ truy cập tương ứng ALLOW | Không được phép |
|---|---|---|
| `DEMO-RECEIVER` | Ghi nhận vỏ gói, kết quả kiểm tra ký và dấu vết nhận | Tự diễn giải nội dung bị chặn |
| `DEMO-SOURCE` | Phát hành phiên bản gói mới trong bộ mô phỏng, ký xác nhận cờ | Sửa ngược bản đã phát hành hoặc tự xóa lịch sử |
| `DEMO-REVIEWER` | Đọc tập cờ tối thiểu, ghi nhận rà soát bản hiện hành | Sửa cờ nguồn, tự cấp quyền, xác định bên chịu phí |
| `DEMO-AUDITOR` | Xem dấu vết được phép để tái dựng chuỗi phiên bản | Dùng quyền xem nhật ký để sửa gói hoặc chốt rà soát |
| `DEMO-OBSERVER` | Xem trạng thái đã lược bỏ tham chiếu nhạy cảm theo thẻ | Đọc gói chi tiết hoặc nhật ký thô |

Không coi tên vai trò là bằng chứng có quyền. Điều kiện thực thi vẫn là thẻ ký mô phỏng của đúng hành động, đúng gói/phiên bản và kết quả ALLOW hiện hành. Không sao chép toàn bộ nội dung một gói vào bình luận để lách giới hạn xem.

### 7.2. Hai loại dấu vết khác nhau

Dấu vết nguồn gốc trả lời: gói nào tạo ra phiên bản hiện hành, ai ký mô phỏng, phiên bản nào được tham chiếu và bản nào thay bản nào. Nhật ký truy cập trả lời: ai yêu cầu hành động gì, trên đối tượng nào, khi nào theo mốc giả lập và kết quả được cho phép hay từ chối.

HL7 FHIR R4 phân biệt thông tin nguồn gốc tạo/sửa phiên bản trong Provenance với thông tin sự kiện được ghi để kiểm tra trong AuditEvent. Bài mượn cách phân biệt khái niệm, không yêu cầu tạo tài nguyên FHIR hay gọi hệ thống thật. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html).

Nhật ký trong bài chỉ ghi mã giả lập, không ghi nội dung kết quả y tế hoặc thông tin cá nhân. Các trường học tập tối thiểu gồm:

- Mã sự kiện và mốc thứ tự giả lập `T0`, `T1`, `T2`.
- Vai trò thao tác, hành động và mục đích huấn luyện.
- Mã gói cùng phiên bản; mã lần rà nếu có.
- Kết quả truy cập độc lập với kết quả rà soát.
- Trạng thái trước/sau, tập mã lý do và tham chiếu thẻ truy cập.
- Tham chiếu sự kiện bị thay thế hoặc được bổ sung, không xóa dòng cũ.

Việc giới hạn người xem nhật ký và bảo vệ bản ghi là một lựa chọn thiết kế của mô hình. Nguồn tham khảo AuditEvent nêu mục đích nhật ký bảo mật và việc cập nhật/xóa thông thường sẽ ảnh hưởng tính toàn vẹn của bản ghi. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Quyền đọc dữ liệu, quyền ghi nhận rà soát và quyền xem nhật ký là ba phạm vi riêng. Không được coi việc dùng FHIR là đã tự có bảo mật; tài liệu Security and Privacy mô tả các thành phần và sự tách biệt với cơ chế cho phép truy cập. [HL7 FHIR R4: Security and Privacy](https://hl7.org/fhir/R4/secpriv-module.html).

## 8. Sản phẩm mẫu: nhãn âm tính và hai chênh lệch dữ liệu

### 8.1. Đầu vào được ký mô phỏng

Bộ đề `DEMO-TRAIN-04` chứa các đối tượng ở mục 3. Mọi mã đều hư cấu. Một chỉ dấu kết quả thay từ v1 sang v2 chỉ được nhìn như thay đổi tham chiếu; không có nội dung kết quả để diễn giải.

Hai gói độc lập theo phiên bản cùng có nhãn âm tính. Các giá trị trong bảng là đầu vào do người soạn bộ đề ký mô phỏng, không phải giá trị do người rà suy ra.

| Thuộc tính hoặc cờ | `DEMO-Q-04/v1` | `DEMO-Q-04/v2` |
|---|---|---|
| Nhãn nguồn ký mô phỏng | `DEMO-SOURCE-S1` | `DEMO-SOURCE-S1` |
| Mã xác nhận ký mô phỏng | `DEMO-SIGN-Q04-1` | `DEMO-SIGN-Q04-2` |
| `signature_check` của bộ đề | PASS | PASS |
| Quan hệ phiên bản đã ký | Bản đầu | Thay v1; giữ tham chiếu v1 |
| `negative_label_present` | TRUE | TRUE |
| `snapshot_complete` | TRUE | TRUE |
| `identity_link_consistent` | TRUE | TRUE |
| `appointment_link_consistent` | TRUE | TRUE |
| `duplicate_link_clear` | FALSE | TRUE |
| `cancellation_marker_clear` | TRUE | TRUE |
| `result_version_consistent` | FALSE | TRUE |
| `source_ack_present` | TRUE | TRUE |
| Tham chiếu kết quả trong gói | `DEMO-R-04/v1` | `DEMO-R-04/v2` |

Giá trị TRUE ở v2 chỉ xác nhận vấn đề dữ liệu trong bộ đề đã được làm rõ bằng gói mới. Bài không mô tả hay cho phép thao tác gộp hồ sơ, sửa kết quả, hủy dịch vụ hoặc chuyển bất kỳ trách nhiệm tài chính nào.

Bộ đề còn có các thẻ ký mô phỏng:

| Thẻ | Vai trò và hành động | Kết quả đã ký |
|---|---|---|
| `DEMO-ACCESS-1` | `DEMO-REVIEWER-R1`, đọc cờ của gói Q04 hiện hành | ALLOW |
| `DEMO-ACCESS-2` | `DEMO-REVIEWER-R1`, ghi nhận rà soát Q04 đúng bản hiện hành | ALLOW |
| `DEMO-ACCESS-3` | `DEMO-OBSERVER-O1`, đọc chi tiết gói Q04 | DENY |
| `DEMO-ACCESS-4` | `DEMO-AUDITOR-A1`, xem dấu vết Q04 đã lược bỏ nội dung | ALLOW |

Mỗi thẻ mang nhãn ký tương ứng `DEMO-SIGN-ACCESS-1` đến `DEMO-SIGN-ACCESS-4`, kiểm tra ký PASS và mục đích `TRAINING_REVIEW`. Phạm vi chỉ là Q04 trong bài. Không có thẻ nào cấp quyền với dữ liệu hoặc dịch vụ thật.

### 8.2. Diễn tiến có lưu vết

**T0, nhận v1.** Tiến trình nhận ghi vỏ gói và kiểm tra ký PASS. Tập cờ có hai giá trị FALSE: liên kết trùng chưa rõ và phiên bản kết quả chưa nhất quán. Tạo hai mã lý do `DEMO-H-DUP` và `DEMO-H-VER`, tham chiếu v1, chuyển `DISCREPANCY_HOLD`. Điểm của v1 là 9 R.

Không kết luận rằng có hai người bệnh, hai dịch vụ hay một bên phải chịu phần nào. Đây chỉ là hai chênh lệch dữ liệu được bộ đề khai báo. Nhãn âm tính không phải lý do để bỏ qua chúng.

**T1, yêu cầu đọc bị từ chối.** Vai trò O1 dùng thẻ ACCESS-3. Trả kết quả truy cập DENY tối thiểu và ghi dấu vết yêu cầu. Không tiết lộ các cờ, không trả tên đối tượng liên quan, không thay đổi trạng thái gói và không tạo kết luận về trách nhiệm.

**T2, nhận v2.** Nguồn mô phỏng phát hành v2 với chữ ký mô phỏng mới và quan hệ thay v1. Không sửa v1. Kiểm tra ký PASS; mọi cờ bắt buộc TRUE. Tạo lần đánh giá dữ liệu mới. V2 có 0 R và được ghi `REVIEW_READY`; v1 cùng hai mã lý do của nó vẫn có thể tái dựng trong lịch sử.

**T3, rà bản hiện hành.** R1 có thẻ ALLOW cho đọc và ghi nhận. Lần rà `DEMO-V-04/2` bám v2. Trước khi ghi nhận, kiểm tra lại v2 vẫn là bản hiện hành. Sau đó ghi `REVIEW_RECORDED`, phiên bản quy tắc huấn luyện `DEMO-RULE-04/1`, thẻ truy cập và danh sách cờ đã xem.

Câu kết quả được phép là: “Đã ghi nhận rà soát dữ liệu gói DEMO-Q-04/v2; không còn điểm giữ dữ liệu theo bộ cờ bài tập; không có kết luận về bên chịu viện phí.” Không đổi thành “đã xác minh người bệnh phải trả” hoặc một câu hàm ý tương tự.

**T4, xem dấu vết.** A1 có thể tái dựng v1 giữ vì hai cờ FALSE, v2 được rà theo thẻ nào và yêu cầu của O1 bị từ chối. A1 không cần đọc nội dung y tế, biểu mẫu bảo hiểm hay thông tin cá nhân vì bài không có các loại dữ liệu đó.

### 8.3. Các điểm chấp nhận thiết kế của ca

- Có đúng hai chênh lệch ở v1; điểm 9 R không bị trình bày như một khoản tiền.
- V2 không làm v1 biến mất và không tự thừa hưởng một ghi nhận rà soát của v1.
- Nhãn âm tính vẫn có ở v2 nhưng không tạo kết luận tài chính trước hoặc sau khi rà.
- Yêu cầu đọc bị DENY không tiết lộ cờ và không đổi trạng thái nghiệp vụ của gói.
- Từ phiên bản gói, có thể tìm lần rà tương ứng; từ lần rà, có thể tìm tập cờ, quy tắc và thẻ truy cập đã dùng.
- Không có tích hợp, biểu mẫu hoặc thao tác để đưa đầu ra sang một hệ thống thật.

### 8.4. Vì sao chọn thiết kế này?

1. **Bám phiên bản thay vì ghi đè:** v1 giữ 9 R và hai lý do gốc; v2 có đánh giá riêng 0 R. Nhờ vậy người kiểm tra giải thích được cả tình trạng hiện hành lẫn điều đã từng xảy ra, không biến lịch sử thành một bản đã được làm sạch.
2. **Tách thẻ đọc khỏi thẻ ghi nhận:** ACCESS-1 và ACCESS-2 phục vụ hai hành động khác nhau. Việc kiểm tra riêng ngăn quyền xem dữ liệu bị dùng như quyền hoàn tất lần rà; ACCESS-3 không được nhận chi tiết chỉ vì nhãn vai trò có vẻ phù hợp.
3. **Tách nhãn nguồn, điểm và trạng thái:** nhãn âm tính vẫn tồn tại khi v2 đã rà; 0 R không tạo quyền và không tự tạo REVIEW_RECORDED. Thiết kế này ngăn màn hình hoặc báo cáo tự suy diễn nghĩa vụ người bệnh.
4. **Kiểm tra bản hiện hành ngay trước ghi nhận:** thao tác đọc và thao tác ghi nhận có thể cách nhau một sự kiện nhận gói mới. Kiểm tra lại giúp tránh gắn kết quả đã rà cho một phiên bản chưa được xem.

### 8.5. Bộ tiêu chí chấp nhận đầu-cuối

Đây là sản phẩm đặc tả của ca mô phỏng, chỉ dùng các đầu vào đã ký ở mục 8.1; không phải biểu mẫu hoặc hồ sơ yêu cầu thanh toán. Mỗi dòng có điều kiện đầu vào (Given), sự kiện (When) và kết quả quan sát được (Then).

| Mã | Given | When | Then trong bộ bài tập |
|---|---|---|---|
| AC-01 | Q04/v1 có kiểm tra ký PASS; hai cờ FALSE đúng bảng 8.1 | Tiến trình giả lập đánh giá v1 | DISCREPANCY_HOLD; lý do DEMO-H-DUP và DEMO-H-VER; 9 R, nhãn điểm không quy đổi và tham chiếu v1 |
| AC-02 | O1 có thẻ ACCESS-3 đã ký, kết quả DENY | O1 yêu cầu đọc chi tiết | Chỉ trả kết quả truy cập tối thiểu; không trả cờ; lưu dấu vết bị chặn; v1 giữ nguyên trạng thái |
| AC-03 | Q04/v2 có kiểm tra ký PASS, đủ tám cờ TRUE, quan hệ thay v1 đã ký | Tiến trình giả lập đánh giá v2 | REVIEW_READY và 0 R cho v2; còn truy được v1 cùng hai lý do cũ; chưa ghi nhận hoàn tất rà |
| AC-04 | R1 có cả ACCESS-1 và ACCESS-2 đã ký hợp lệ, ALLOW đúng hành động; v2 đang IN_REVIEW và vẫn hiện hành | R1 ghi nhận lần rà DEMO-V-04/2 | REVIEW_RECORDED bám v2, quy tắc DEMO-RULE-04/1, các thẻ và tập cờ đã xem; câu kết quả đúng mục 8.2, không kết luận bên chịu |
| AC-05 | Một gói mới có quan hệ thay v2 đã ký đến lúc R1 đang rà v2 | Kiểm tra phiên bản trước ghi nhận thấy v2 không còn hiện hành | Không ghi kết quả v2 sang gói mới; giữ dấu vết lần rà cũ và đánh giá phiên bản mới theo đủ cờ, không kế thừa điểm hay thẻ ngoài phạm vi |

AC-05 là biến thể ngoại lệ độc lập, không tự thêm một phiên bản vào diễn tiến T0–T4 và không cộng điểm vào ca chính. Không có tiêu chí nào cho phép chuyển từ hoàn tất rà dữ liệu sang kết luận tài chính hoặc chuyên môn.

## 9. Nhánh ngoại lệ cần nêu rõ trong yêu cầu

| Biến thể giả lập có đầu vào ký mô phỏng | Xử lý giới hạn trong bài | Điều không được làm |
|---|---|---|
| Có nhãn đã ký nhưng `signature_check=UNKNOWN` | Giữ lý do kiểm tra ký chưa rõ, điểm NOT_SCORED | Tin các cờ nội dung để mở rà soát |
| Cả năm cờ tính điểm TRUE nhưng `source_ack_present=UNKNOWN` | Giữ do thiếu xác nhận nguồn, điểm 0 R | Dùng điểm 0 để bỏ qua điểm giữ |
| Gói mới đến khi R1 đang rà bản cũ | Giữ lần rà cũ theo bản cũ, đánh giá lại gói hiện hành | Gắn kết quả đã rà sang bản mới |
| Thẻ cho đọc ALLOW nhưng thẻ ghi nhận DENY | Cho phép đúng hành động đọc, chặn yêu cầu ghi nhận và lưu vết | Coi quyền đọc là quyền xác nhận |
| Hai gói cùng tự nhận là bản kế tiếp và chưa có quan hệ đã ký rõ ràng | Giữ mâu thuẫn chuỗi phiên bản, không chọn theo thứ tự đến | Tự lấy gói đến sau làm nguồn đúng |
| `cancellation_marker_clear=FALSE` | Giữ chênh lệch chỉ dấu vòng đời | Hướng dẫn hủy, hoàn tiền hoặc sửa giao dịch |
| Bộ đề có cờ liên kết trùng FALSE | Giữ và tham chiếu phiên bản cần làm rõ | Tự gộp hồ sơ hoặc đổi khóa nguồn |

Những biến thể này là ca độc lập, không cộng điểm hay gộp kết quả với ca chính. Kết quả ký mô phỏng của thẻ truy cập cũng phải được xác nhận; thẻ thiếu hoặc chưa rõ không được xem là ALLOW.

## Lỗi thường gặp và cách sửa

**Lỗi 1: Tên màn hình đã hàm ý kết luận.** Một màn hình mang tên “Chuyển khoản từ chối cho người bệnh” có thể tạo sẵn cách hiểu sai dù người dùng chưa thao tác. Trong bài tập, dùng “Rà soát gói dữ liệu có nhãn âm tính”; duy trì cảnh báo không xác lập bên chịu ngay cạnh trạng thái.

**Lỗi 2: Để một trường trạng thái gánh nhiều ý nghĩa.** Gộp nhãn nguồn, tình trạng rà soát và kết quả truy cập thành một cột làm mất khả năng giải thích. Tách ba khái niệm; một yêu cầu truy cập bị DENY không biến gói thành “bị từ chối” theo nghĩa nguồn.

**Lỗi 3: Coi ký xác nhận là đảm bảo tuyệt đối.** Một gói có kiểm tra ký PASS vẫn có thể chứa FALSE, UNKNOWN hoặc các cờ mâu thuẫn. Chữ ký mô phỏng chỉ là một điều kiện đầu vào riêng, không xóa các điểm giữ khác. Nếu dùng ký PASS để bỏ qua cờ UNKNOWN, gói thiếu dữ kiện sẽ bị đưa nhầm vào hàng sẵn sàng rà. Cách sửa là kiểm riêng kết quả ký và đủ tám cờ bắt buộc ở mục 4.

**Lỗi 4: Ghi đè dữ liệu để màn hình hết cảnh báo.** Sửa FALSE thành TRUE trên v1 làm mất điều cần giải thích. Dùng gói mới có ký mô phỏng và quan hệ phiên bản, giữ v1 để tái dựng.

**Lỗi 5: Dùng điểm làm lối tắt.** Điểm 0 R không chứng minh đủ cờ; có thể thiếu `source_ack_present`. Hiển thị riêng tập lý do giữ, không tạo nút “đủ điểm để thông qua”. Nếu chỉ dùng điểm làm điều kiện, gói 0 R nhưng thiếu xác nhận nguồn sẽ bị mở nhầm.

**Lỗi 6: Lưu quá nhiều nội dung vào nhật ký.** Nhật ký chỉ cần mã gói, phiên bản, hành động, vai trò và kết quả truy cập. Không sao chép dữ liệu thật vào môi trường huấn luyện; không biến ghi chú tự do thành nơi chứa nhận xét về quyền lợi hoặc trách nhiệm. Ghi dư nội dung sẽ làm người xem nhật ký thấy dữ liệu ngoài phạm vi và làm mờ mục đích kiểm tra truy cập.

**Lỗi 7: Hết chênh lệch đồng nghĩa đã giải quyết mọi vấn đề.** `REVIEW_RECORDED` chỉ kết thúc lần rà dữ liệu. Không thêm bước kết luận bên chịu, không xuất dữ liệu thành bảng hướng dẫn chi trả. Nếu bỏ giới hạn này, một trạng thái dữ liệu sẽ bị hiểu sai thành quyết định mà bài học không có đầu vào hay quyền xác lập.

## Bài thực hành

Bốn bài đầu độc lập với nhau và độc lập với Q04, tăng dần từ phân loại cờ tới thiết kế chuỗi lưu vết. Mọi giá trị nêu dưới đây đều là đầu vào hư cấu đã ký mô phỏng của bộ đề, không phải kết quả người học tự suy ra về người bệnh hoặc bảo hiểm. Mỗi gói có đủ tám cờ ở mục 4; cờ không nêu khác là TRUE. Mỗi nhãn ký DEMO-SIGN-Y tương ứng có kết quả kiểm tra ký PASS, trừ chỗ đề ghi rõ khác. Không có dữ liệu thật, biểu mẫu, số tiền hoặc phép quy đổi.

### Bài 1. Phân loại một chênh lệch liên kết

**Đầu vào:** DEMO-Y1/v1 có nhãn ký DEMO-SIGN-Y1-1, kiểm tra ký PASS; appointment_link_consistent=FALSE, bảy cờ còn lại TRUE. Tiến trình giả lập nhận gói ở trạng thái RECEIVED và chỉ đánh giá dữ liệu, chưa có yêu cầu truy cập của người rà.

**Đầu ra cần nộp:** một dòng gồm mã gói/phiên bản, trạng thái sau đánh giá, lý do dữ liệu và điểm R có nhãn không quy đổi; thêm một câu nêu điều không được kết luận từ dòng này.

### Bài 2. Điểm bằng không nhưng còn điều kiện giữ

**Đầu vào:** DEMO-Y2/v1 có nhãn ký DEMO-SIGN-Y2-1, kiểm tra ký PASS; năm cờ tính điểm TRUE, negative_label_present=TRUE, snapshot_complete=TRUE, source_ack_present=UNKNOWN. Gói đang RECEIVED; không có gói bổ sung.

**Đầu ra cần nộp:** bảng hai cột tách “kết quả tính điểm” và “kết quả điều kiện rà”; giải thích vì sao giữ gói và nêu loại đầu vào tối thiểu có thể dùng cho lần đánh giá lại. Không tự đổi UNKNOWN thành TRUE.

### Bài 3. Quyền đọc không bao hàm quyền ghi nhận

**Đầu vào:** DEMO-Y3/v1 có nhãn ký DEMO-SIGN-Y3-1, kiểm tra ký PASS; mọi cờ TRUE, trạng thái REVIEW_READY. Vai trò DEMO-REVIEWER-R3 có hai thẻ đúng gói/v1 và mục đích TRAINING_REVIEW: DEMO-ACCESS-Y3-R (ký DEMO-SIGN-Y3-R, PASS, đọc ALLOW) và DEMO-ACCESS-Y3-W (ký DEMO-SIGN-Y3-W, PASS, ghi nhận DENY). R3 đã đọc trong phạm vi được phép rồi yêu cầu ghi nhận rà soát tại T-Y3-1.

**Đầu ra cần nộp:** kết quả của yêu cầu ghi nhận, trạng thái gói sau yêu cầu và một dòng nhật ký tối thiểu gồm mốc giả lập, vai trò, hành động, mã gói/phiên bản, thẻ dùng, kết quả truy cập. Không đưa nội dung cờ vào phản hồi từ chối.

### Bài 4. Thiết kế chuỗi phiên bản có lưu vết

**Đầu vào:** DEMO-Y4/v1 (ký DEMO-SIGN-Y4-1, PASS) có result_version_consistent=FALSE, còn lại TRUE. DEMO-Y4/v2 (ký DEMO-SIGN-Y4-2, PASS) có mọi cờ TRUE và quan hệ thay v1 đã ký. T-Y4-0 nhận v1; T-Y4-1 nhận v2; T-Y4-2 R4 rà và ghi nhận v2 vẫn hiện hành. Hai thẻ DEMO-ACCESS-Y4-R và DEMO-ACCESS-Y4-W đều có nhãn ký tương ứng DEMO-SIGN-Y4-R/W, PASS, ALLOW lần lượt cho đọc và ghi nhận đúng v2, mục đích TRAINING_REVIEW. Quy tắc huấn luyện là DEMO-RULE-Y4/1, lần rà DEMO-V-Y4/2.

**Đầu ra cần nộp:** bảng ba mốc gồm trạng thái, điểm và tham chiếu cần giữ; ba tiêu chí Given–When–Then kiểm chứng việc giữ lịch sử, ghi nhận đúng bản và chặn kế thừa kết quả khi bản hiện hành thay đổi. Không cộng điểm hai phiên bản, không diễn giải nội dung kết quả.

### Bài 5. Tổng hợp các gói độc lập và đối chiếu ranh giới

Dùng bộ `DEMO-EX-04`, độc lập với Q04. Tất cả gói và thẻ dưới đây đều là dữ kiện ký mô phỏng, với mã ký `DEMO-SIGN-EX-<mã>` và kết quả kiểm tra ký PASS trừ trường được nêu khác. Mỗi gói có đủ tập cờ ở mục 4; cờ nào không được nêu khác đều TRUE. Không có số tiền hoặc dữ liệu thật.

- Gói **X1**: `result_version_consistent=FALSE`; các cờ khác TRUE.
- Gói **X2**: năm cờ tính điểm đều TRUE; `source_ack_present=UNKNOWN`.
- Gói **X3**: mọi cờ TRUE; kết quả kiểm tra ký của gói là UNKNOWN, không phải PASS.
- Gói **X4**: mọi cờ TRUE, đang `REVIEW_READY`. Thẻ cho R2 đọc gói là ALLOW; thẻ cho R2 ghi nhận rà soát là DENY. Cả hai thẻ có kiểm tra ký PASS.

Yêu cầu:

1. Xác định điểm R hoặc NOT_SCORED và điểm giữ nếu có của X1, X2, X3.
2. Nêu R2 được và không được thực hiện gì với X4; một yêu cầu ghi nhận bị DENY có thay đổi trạng thái gói không?
3. Viết một câu đầu ra cho X1 không suy diễn nghĩa vụ của người bệnh.
4. Liệt kê bốn tham chiếu cần giữ để tái dựng một lần rà dữ liệu.
5. Giải thích vì sao không có gói nào trong đề cho phép kết luận bên chịu viện phí.

### Đáp án gợi ý cho bài 1–4

<details>
<summary>Mở đáp án bài 1–4 sau khi tự làm</summary>

**Bài 1.** DEMO-Y1/v1 → DISCREPANCY_HOLD, lý do liên kết lịch chưa nhất quán, **2 R (điểm bài tập, không quy đổi)**. Chỉ cờ lịch trong nhóm tính điểm khác TRUE nên cộng đúng một lần. Dòng này không chứng minh đã có lượt khám, không xác lập bên chịu viện phí và không hướng dẫn sửa lịch.

**Bài 2.** Kết quả tính điểm: **0 R**, do cả năm cờ tính điểm TRUE. Kết quả điều kiện rà: **DISCREPANCY_HOLD**, do source_ack_present=UNKNOWN là cờ bắt buộc dù không có trọng số. Chỉ đánh giá lại khi nhận gói mới hoặc xác nhận bổ sung có ký mô phỏng gắn đúng phiên bản; sau đó vẫn kiểm đầy đủ điều kiện, không mở chỉ vì đã có một tệp mới.

**Bài 3.** Yêu cầu ghi nhận bị DENY; gói giữ REVIEW_READY, không chuyển IN_REVIEW hoặc REVIEW_RECORDED qua yêu cầu bị chặn. Dòng nhật ký có thể là: T-Y3-1; DEMO-REVIEWER-R3; ghi nhận rà soát; DEMO-Y3/v1; DEMO-ACCESS-Y3-W; DENY. Đây là dấu vết truy cập, không phải một lần rà hoàn tất; quyền đọc trước đó không thay thẻ ghi nhận.

**Bài 4.** Bảng kết quả mẫu:

| Mốc | Gói và trạng thái | Điểm bài tập không quy đổi | Tham chiếu cần giữ |
|---|---|---:|---|
| T-Y4-0 | Y4/v1: DISCREPANCY_HOLD | 5 R | DEMO-SIGN-Y4-1, cờ phiên bản FALSE và lý do giữ của v1 |
| T-Y4-1 | Y4/v2: REVIEW_READY | 0 R | DEMO-SIGN-Y4-2, quan hệ thay v1 đã ký; vẫn tìm được v1 và lý do cũ |
| T-Y4-2 | Y4/v2: IN_REVIEW rồi REVIEW_RECORDED | 0 R | DEMO-V-Y4/2, DEMO-RULE-Y4/1, tập cờ v2, hai thẻ Y4-R/W và sự kiện kiểm bản hiện hành |

Ba tiêu chí mẫu: (1) Given v1 đã giữ, When nhận v2 hợp lệ, Then xem lại được nguyên bản v1 cùng lý do và 5 R, không ghi đè bằng 0 R; (2) Given v2 hiện hành và hai thẻ đúng hành động đều ALLOW có ký PASS, When R4 ghi nhận, Then lần rà chỉ bám v2 cùng quy tắc và thẻ tương ứng; (3) Given bản mới có quan hệ thay v2 đã ký đến lúc đang rà, When kiểm tra trước ghi nhận, Then không gắn kết quả v2 sang bản mới mà giữ lịch sử và đánh giá lại bản hiện hành. Tiêu chí (3) là nhánh kiểm thử riêng, không cộng thêm một mốc vào ca ba mốc. Không tiêu chí nào có đầu ra về bên chịu.

</details>

### Đáp án gợi ý cho bài 5

<details>
<summary>Mở sau khi đã tự làm</summary>

1. X1: 5 R, giữ do phiên bản kết quả chưa nhất quán. X2: 0 R nhưng vẫn giữ vì xác nhận nguồn UNKNOWN. X3: NOT_SCORED và giữ do kiểm tra ký chưa rõ; không dùng tập cờ nội dung để mở rà soát.
2. R2 được đọc đúng phạm vi thẻ. Yêu cầu ghi nhận bị DENY, chỉ tạo dấu vết truy cập bị chặn; không đưa X4 thành REVIEW_RECORDED và không thay đổi trạng thái gói qua yêu cầu không có quyền.
3. Ví dụ: “Gói X1 đang giữ để rà soát chỉ dấu phiên bản, 5 điểm bài tập không quy đổi; chưa có và không tạo kết luận về bên chịu viện phí.”
4. Có thể chọn: mã gói/phiên bản, mã lần rà, phiên bản quy tắc huấn luyện, thẻ truy cập, tập lý do và sự kiện liên quan. Ít nhất bốn tham chiếu phải gắn được với nhau, không chỉ bốn dòng nhận xét tự do.
5. Đầu vào chỉ có các cờ dữ liệu và thẻ truy cập hư cấu. Quy tắc chỉ tạo đầu ra rà soát; không chứa điều kiện hay quyền thực hiện xác định bên chịu. Một nhãn nguồn, một chữ ký mô phỏng, trạng thái đã rà hoặc điểm R đều không thay thế được ranh giới đó.

</details>

## Câu hỏi tự kiểm tra

1. Nhãn phản hồi âm tính của gói khác ACCESS_DENIED ở điểm nào?
2. Vì sao không được dùng mã lịch hẹn thay mã lượt khám khi liên kết dữ liệu rà soát?
3. Gói có kiểm tra ký PASS đã đủ để người có vai trò REVIEWER xem hoặc ghi nhận chưa? Vì sao?
4. FALSE và UNKNOWN cùng có thể giữ gói; vì sao vẫn phải bảo toàn hai giá trị khác nhau trong dấu vết?
5. Tại sao không cộng điểm R của các phiên bản thành một tổng cho người bệnh?
6. REVIEW_RECORDED kết thúc điều gì và không mở ra loại quyết định nào?

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Nhãn phản hồi âm tính là cờ nội dung của gói mô phỏng; ACCESS_DENIED là kết quả của một yêu cầu truy cập cụ thể. Từ chối truy cập không sửa nhãn hoặc trạng thái dữ liệu của gói, nhờ vậy không trộn hai nguyên nhân khác nhau.
2. Lịch hẹn và lượt khám là hai đối tượng riêng, không có quan hệ thay thế khóa. Dùng nhầm mã sẽ tạo liên kết chưa được bộ cờ đã ký xác nhận; trong bài chỉ giữ chênh lệch, không tự gộp hay sửa đối tượng.
3. Chưa đủ. Ký PASS của gói không cấp quyền cho người đọc; từng hành động cần thẻ ký mô phỏng PASS, đúng gói/phiên bản, mục đích và kết quả ALLOW. Tên vai trò không thay thế thẻ đó.
4. FALSE là giá trị không thuận lợi đã được bộ đề khai báo, còn UNKNOWN là chưa xác nhận. Dù đều giữ, phân biệt chúng giúp tái dựng chính xác đầu vào đã xem, tránh biến thiếu dữ kiện thành khẳng định.
5. Mỗi điểm gắn với đúng một ảnh chụp gói/phiên bản; hai ảnh có thể mô tả lại cùng một chênh lệch. Cộng chúng sẽ đếm trùng và biến chỉ báo bài tập thành thuộc tính của con người, ngoài phạm vi thiết kế.
6. Trạng thái này chỉ kết thúc ghi nhận một lần rà dữ liệu theo phiên bản đã chỉ rõ. Nó không mở bước xác lập nghĩa vụ người bệnh, điều kiện hưởng, quyết định pháp lý, giao dịch hoặc kết luận y tế, vì bài không có mô hình hay thẩm quyền cho những việc đó.

</details>

## Checklist nghiệm thu

- [ ] H1 và callout đầu bài còn nêu rõ nhãn từ chối không tạo nghĩa vụ của người bệnh.
- [ ] Mọi đầu vào ví dụ và bài tập đều là cờ/thẻ hư cấu có nhãn ký mô phỏng và kết quả kiểm tra ký được chỉ rõ, không thay bằng hồ sơ thật.
- [ ] Tám cờ bắt buộc được kiểm riêng; UNKNOWN không bị ép thành TRUE hoặc FALSE.
- [ ] Gói ký FAIL hoặc UNKNOWN được giữ và mang NOT_SCORED, không coi là 0 R.
- [ ] Điểm R chỉ cộng năm trọng số của đúng một phiên bản, có nhãn không quy đổi, không nằm cạnh cột tiền hoặc bên chịu.
- [ ] Ca 0 R nhưng thiếu xác nhận nguồn vẫn có DISCREPANCY_HOLD và lý do cụ thể.
- [ ] Quyền đọc, ghi nhận và xem nhật ký được kiểm bằng thẻ riêng đúng hành động; DENY không làm đổi trạng thái gói hoặc lộ cờ.
- [ ] Có ca kiểm tra gói đổi phiên bản trong lúc rà; không kế thừa kết quả cũ sang bản mới.
- [ ] Từ lần rà truy được gói/phiên bản, tập cờ, quy tắc và thẻ; lịch sử cũ cùng lý do giữ vẫn còn.
- [ ] Bốn bài độc lập, bài tổng hợp và sáu câu tự kiểm tra đều có đáp án khớp trong thẻ details đóng mở đầy đủ.
- [ ] Sản phẩm và tiêu chí chấp nhận dừng ở rà soát, giữ chênh lệch, lưu vết và truy cập; không có đầu ra xác định bên chịu, giao dịch, quyền lợi thực tế hoặc chuyên môn y tế.
- [ ] Ba nguồn HL7 chính thức được ghi rõ chỉ hỗ trợ khái niệm nguồn gốc, nhật ký và bảo mật, không được dùng để suy ra quy tắc bảo hiểm.

## Kết luận

Giá trị của bước xác minh trong bài là **ngăn một nhãn dữ liệu bị biến thành kết luận không có trong phạm vi**. Rà đúng gói, đúng phiên bản, đúng quyền và giữ được chênh lệch là kết quả cần đạt. Hết điểm giữ không tạo nghĩa vụ cho người bệnh; bài không cung cấp đường đi tiếp tới một quyết định tài chính, pháp lý, bảo hiểm hoặc chuyên môn.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây chỉ hỗ trợ khái niệm nguồn gốc, nhật ký và kiểm soát truy cập. Chúng không được dùng làm căn cứ về bảo hiểm, quyền lợi hay bên chịu viện phí. Bộ cờ, trạng thái, mã và điểm R là thiết kế huấn luyện riêng của bài, không phải quy tắc hay mô hình chuẩn do HL7 quy định.

- [HL7 FHIR R4, Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo việc gắn nguồn gốc với đối tượng và phiên bản.
- [HL7 FHIR R4, AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo ghi nhận sự kiện và bảo vệ dấu vết.
- [HL7 FHIR R4, Security and Privacy](https://hl7.org/fhir/R4/secpriv-module.html): tham khảo phân tách truy cập, cho phép hành động và ghi nhận sự kiện. Đây là liên kết tới bản R4 có phiên bản cố định, không phải tuyên bố rằng R4 là phiên bản mới nhất.
