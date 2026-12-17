# Thực hành chia nhỏ tính năng hoàn tiền và xử lý thay đổi giữa sprint

## 1. Mục tiêu của bài thực hành

Một yêu cầu “thêm hoàn tiền” thường bị chia thành các mảnh kỹ thuật như nút bấm, bảng giao dịch, API và báo cáo. Nếu phát hành từng mảnh mà chưa bảo vệ số dư hoặc gửi lại yêu cầu, khách có thể bị ghi nhận tiền hai lần dù mọi task đều được đánh dấu xong. Bài này luyện cách chia một tính năng theo lát giá trị có thể nghiệm thu, nhận diện điều kiện phải có trước khi phát hành và điều chỉnh backlog khi phát hiện rủi ro giữa sprint.

Sau bài này, bạn có thể:

- mô hình hóa vòng đời đơn hàng, giao dịch hoàn và số dư có thể hoàn;
- viết user story cho hoàn từng phần và gửi lại yêu cầu;
- phân biệt cùng mã/cùng nội dung, cùng mã/khác nội dung và mã mới;
- tính lại số dư sau từng sự kiện mà không ghi nhận hoàn trùng;
- chia công việc thành lát có giá trị, xác định phần có thể để sau;
- xử lý thay đổi giữa sprint dựa trên rủi ro và mục tiêu, không tự mở rộng phạm vi;
- truy vết quy tắc tới ca nghiệm thu, log và bằng chứng thực tế.

Các quy tắc, dữ liệu và kết quả trong **PRACTICE_CONTEXT hoan-tien** là dữ liệu giả lập được giao cho bài. Các cơ chế đặt tên thêm như khóa idempotency, trường log hoặc trạng thái chi tiết là **đề xuất thiết kế học tập**, cần xác nhận khi dùng trong hệ thống thật. Bài không ghi nhận giao dịch hoàn tiền thật hay một sprint đã diễn ra.

## 2. Đề bài và dữ kiện không được tự đổi

### 2.1. Bối cảnh DH-17

Đơn `DH-17` đã thanh toán `900000` đồng và giao thành công. Khách được hoàn tối đa số tiền đã thanh toán. Mỗi lần trả hàng hợp lệ có một mã yêu cầu riêng. Khi gửi lại cùng mã và cùng nội dung, hệ thống trả lại kết quả đã ghi. Nếu cùng mã nhưng nội dung khác, bộ phận vận hành phải kiểm tra trước khi xử lý. Trong bài, các giao dịch hợp lệ được xác nhận ngay.

Dữ liệu nhận theo thứ tự:

| Thứ tự nhận | Mã yêu cầu | Số tiền (đồng) | Tình huống |
|---:|---|---:|---|
| 1 | `HT-01` | 300000 | Trả mặt hàng thứ nhất |
| 2 | `HT-02` | 200000 | Trả mặt hàng thứ hai |
| 3 | `HT-02` | 200000 | Thiết bị gửi lại do mất phản hồi |
| 4 | `HT-02` | 250000 | Cùng mã, khác số tiền |
| 5 | `HT-03` | 400001 | Yêu cầu mới |

Dùng đúng thứ tự nhận để lập bảng trạng thái và số dư. Đề bài không yêu cầu thực hiện giao dịch thật. Hãy hoàn thành nhiệm vụ ở mục 2.3 trước khi đọc phần hướng dẫn và tự đối chiếu.

### 2.2. Điều kiện tiền và hạn mức

Theo SPECIAL_NOTE, số tiền phải được kiểm tra là số nguyên dương trước các bước tiếp theo. Với bài hoàn tiền, số tiền của một yêu cầu phải:

1. là giá trị có nghĩa theo đơn vị đồng;
2. là số nguyên dương, không làm tròn phần lẻ;
3. không vượt số dư có thể hoàn tại thời điểm yêu cầu mới được xét;
4. nếu dùng lại mã đã ghi, phải so nội dung với bản ghi cũ trước khi ghi nhận một khoản hoàn mới.

Bước kiểm tra thứ tư là cơ chế nhận diện yêu cầu gửi lại được **đề xuất** để thực thi quy tắc “cùng mã và cùng nội dung trả lại kết quả đã ghi”. Dữ kiện bài không chỉ định schema hay thuật toán khóa cụ thể.

Hãy phân biệt lỗi đầu vào số nguyên dương với lỗi vượt số dư. Không dùng một nhãn lỗi chung để làm mất lý do hoặc tự điều chỉnh số tiền người gửi đã yêu cầu.

### 2.3. Nhiệm vụ trước khi đọc hướng dẫn

Dừng tại đây và dùng bảng năm dòng ở mục 2.1 để làm bài:

1. Xác định nhu cầu, phạm vi, tác nhân gửi/xử lý/vận hành và người cần quyết định việc mở luồng. Nếu chưa có tên hoặc quyền cụ thể, ghi câu hỏi cần xác nhận.
2. Vẽ vòng đời đơn từ đặt hàng đến hoàn tiền, đánh dấu trạng thái ban đầu đã biết của DH-17. Tách các bước trước đó chỉ được minh họa với các bước hoàn có dữ liệu.
3. Với mỗi dòng nhận, ghi kết quả từng yêu cầu, số tiền thực được ghi thêm, tổng đã hoàn, số dư và trạng thái đơn. Phân biệt mã yêu cầu với lần nhận.
4. Viết hai user story có thể nghiệm thu riêng: hoàn từng phần và gửi lại cùng yêu cầu. Mỗi story cần bối cảnh, ca đúng/sai/biên phù hợp và bằng chứng.
5. Giả sử giữa sprint phát hiện dòng 3 ghi tiền lần hai. Nêu phần bắt buộc phải sửa/kiểm chứng trước mở luồng cho khách và phần có thể để sau.
6. Thử một yêu cầu mới đúng phần tiền còn được hoàn để xác định biên chuyển sang hoàn toàn bộ; nêu tác động khi gửi lại một mã cũ đã hoàn sau khi số dư về 0.
7. Lập liên kết từ quy tắc tới ca nghiệm thu và dữ liệu cần đối soát. Dự kiến cách đo sau thay đổi mà không coi mọi lần gửi lại là lỗi.

**Phần hướng dẫn có lời giải bắt đầu từ mục 3; phần tự đối chiếu bài tập mở rộng ở mục 10.** Chỉ xem sau khi đã lập bản nháp để có thể nhận ra chỗ cần sửa. Các bảng bên dưới là kết quả thiết kế/mong đợi, chưa là bằng chứng kiểm thử thật.

## 3. Mô hình hóa vòng đời

### 3.1. Trạng thái đơn hàng

Một mô hình trạng thái tối thiểu **đề xuất cho bài**:

```text
Đã thanh toán và giao thành công
        │
        ├── chưa hoàn đồng nào ──> Chưa hoàn
        │
        ├── 0 < đã hoàn < 900000 ──> Hoàn một phần
        │
        └── đã hoàn = 900000 ──> Hoàn toàn bộ
```

Đơn `DH-17` bắt đầu ở trạng thái đã thanh toán/giao thành công và chưa có giao dịch hoàn. Sau `HT-01` và `HT-02`, đơn ở `Hoàn một phần`. Dòng gửi lại `HT-02` và dòng xung đột không đổi số tiền đã hoàn. Nếu yêu cầu `400000` mới được chấp nhận sau đó, đơn chuyển `Hoàn toàn bộ`.

Không tự tạo trạng thái “hoàn một phần” chỉ dựa vào có bản ghi yêu cầu; phải dựa vào số tiền được ghi nhận thành công theo quy tắc. Một yêu cầu bị từ chối hoặc xung đột không làm giảm số dư.

### 3.2. Trạng thái giao dịch hoàn

Có thể dùng các trạng thái **đề xuất** sau để thảo luận:

| Trạng thái | Ý nghĩa trong bài |
|---|---|
| `RECEIVED` | đã nhận yêu cầu, chưa kết luận |
| `COMPLETED` | giao dịch hợp lệ đã được ghi nhận tiền hoàn |
| `REPLAYED` | cùng mã/cùng nội dung với giao dịch đã ghi; trả lại kết quả cũ, không ghi thêm |
| `CONFLICT` | cùng mã nhưng nội dung khác; chuyển vận hành kiểm tra, chưa xử lý tiền |
| `REJECTED_LIMIT` | mã mới hoặc yêu cầu mới vượt số dư |
| `REJECTED_INPUT` | số tiền không phải số nguyên dương hoặc không hợp lệ theo hợp đồng |

Tên trạng thái có thể khác ở hệ thống thật. Điều cần giữ là phân biệt kết quả đã ghi, gửi lại cùng nội dung, xung đột và bị từ chối. Không dùng một trạng thái `FAILED` chung rồi để người vận hành đoán có được thử lại hay không.

### 3.3. Sổ giao dịch và số dư

Một bảng khái niệm **đề xuất**:

| Trường | Mục đích |
|---|---|
| `order_id` | gắn giao dịch với đúng đơn, ở đây là `DH-17` |
| `request_id` | nhận diện ý định hoàn, ở đây `HT-01`, `HT-02`, `HT-03` |
| `requested_amount` | số tiền của nội dung yêu cầu |
| `payload_fingerprint` hoặc bản nội dung chuẩn hóa | so cùng mã có cùng nội dung không; tên trường chỉ là đề xuất |
| `status` | `COMPLETED`, `REPLAYED`, `CONFLICT`, bị từ chối… |
| `recorded_amount` | số tiền thực sự được cộng vào tổng hoàn; replay không cộng lần hai |
| `created_at`/`decided_at` | truy vết trình tự và đối soát |
| `rule_version` | biết quy tắc/phiên bản áp dụng nếu hệ thống có thay đổi |

Khóa duy nhất theo `order_id + request_id` là một **ứng viên thiết kế**, chưa tự phù hợp với mọi kiến trúc. Nếu cùng một mã có thể có phạm vi khác, cần hợp đồng định danh khác. Dù dùng cách nào, hệ thống phải phân biệt cùng mã/cùng nội dung với cùng mã/khác nội dung.

Công thức số dư:

```text
đã hoàn = tổng recorded_amount của các giao dịch hoàn thành duy nhất
số dư có thể hoàn = 900000 − đã hoàn
```

Không cộng một bản ghi `REPLAYED` vào `đã hoàn`. Không trừ số dư khi trạng thái `CONFLICT` hoặc `REJECTED_LIMIT` chưa ghi tiền.

## 4. Đi từng dòng dữ liệu và kiểm tra ranh giới

### 4.1. Bảng tính kết quả chuẩn

| Dòng | Mã | Số tiền | Kiểm tra | Trạng thái đề xuất | Đã hoàn sau dòng | Số dư sau dòng |
|---:|---|---:|---|---|---:|---:|
| 1 | `HT-01` | 300000 | mã mới, số nguyên dương, không vượt 900000 | `COMPLETED` | 300000 | 600000 |
| 2 | `HT-02` | 200000 | mã mới, số nguyên dương, không vượt 600000 | `COMPLETED` | 500000 | 400000 |
| 3 | `HT-02` | 200000 | cùng mã và cùng nội dung dòng 2 | `REPLAYED`/trả kết quả cũ | 500000 | 400000 |
| 4 | `HT-02` | 250000 | cùng mã nhưng nội dung khác | `CONFLICT`, vận hành kiểm tra | 500000 | 400000 |
| 5 | `HT-03` | 400001 | mã mới, số nguyên dương nhưng vượt 400000 | `REJECTED_LIMIT` | 500000 | 400000 |

Ở dòng 3, “trả lại kết quả đã ghi” có thể bao gồm mã giao dịch ban đầu hoặc tham chiếu tới bản ghi đã hoàn, tùy thiết kế. Không tạo thêm lần ghi tiền. Ở dòng 4, không tự chọn 250000 là yêu cầu mới; phải dừng và đưa người có trách nhiệm kiểm tra. Ở dòng 5, phản hồi phải cho biết vượt số dư theo hợp đồng; không thay số tiền xuống 400000 âm thầm.

### 4.2. Ca ranh giới sau đề bài

Gửi mã mới, số tiền `400000`, nội dung hợp lệ sau dòng 5:

- tiền là số nguyên dương;
- mã `HT-04` là mã mới;
- số tiền bằng đúng số dư còn lại;
- giao dịch được ghi `COMPLETED`;
- đã hoàn thành `900000`, số dư `0`;
- đơn chuyển `Hoàn toàn bộ`.

Mã `HT-04` là ví dụ bổ sung cho nhiệm vụ ranh giới, không phải dữ liệu ban đầu. Không dùng kết quả ca này để sửa bảng năm dòng; nó được thử sau đó trong một trạng thái đã biết.

Nếu gửi `400000.50`, phải dừng ở kiểm tra số nguyên dương, không tính là bằng số dư sau khi làm tròn. Nếu gửi số âm hoặc `0`, dừng ở kiểm tra đầu vào theo quy tắc tiền. Nếu gửi lại `HT-02` với `200000` nhưng khác thứ tự trường không có ý nghĩa nghiệp vụ, cần định nghĩa cách chuẩn hóa nội dung; đây là câu hỏi thiết kế, không tự coi giống hay khác.

## 5. Chia nhỏ tính năng theo lát giá trị

### 5.1. Vì sao chia theo task giao diện là nguy hiểm

Các task “thêm nút hoàn tiền”, “tạo bảng refund”, “thêm endpoint” có thể hoàn thành nhưng chưa tạo khả năng hoàn tiền đúng. Nếu nút gọi được hai lần khi mất phản hồi, hoặc endpoint cộng tiền mỗi lần nhận, lát đó không đủ an toàn để mở cho khách.

Chia nhỏ nên trả lời: sau lát này, ai làm được hành động nào, với ràng buộc nào, và nhóm có thể chứng minh bằng ca nào? Không cần mọi lát đều mở cho khách hàng; một số lát là học kỹ thuật hoặc chuẩn bị có chủ đích. Nhưng cần ghi rõ lát nào là thử nghiệm, lát nào là khả năng dùng thật.

### 5.2. Các lát đề xuất cho DH-17

| Lát | Kết quả có thể nghiệm thu | Điều kiện trước khi phát hành |
|---|---|---|
| L0 — Mô hình số dư và sổ giao dịch | tính được đã hoàn/số dư trên dữ liệu được xác nhận; có mã đơn và yêu cầu | expected độc lập, ca biên và đối soát không cộng replay |
| L1 — Một yêu cầu hoàn hợp lệ | yêu cầu mới `HT-01` hoặc tương tự được kiểm tra số nguyên dương, hạn mức và ghi một giao dịch | khóa/định danh, quyền và log đủ; chưa tự tuyên bố chống replay nếu chưa có |
| L2 — Gửi lại cùng mã/cùng nội dung | mất phản hồi rồi gửi lại `HT-02` trả kết quả cũ, không ghi tiền lần hai | kiểm tra lặp, phản hồi/thời điểm, tác động lưu tiền và log |
| L3 — Cùng mã khác nội dung | `HT-02` với 250000 chuyển `CONFLICT`, không ghi tiền, có người vận hành nhận | đường xử lý xung đột, quyền, trạng thái và đối soát |
| L4 — Vượt số dư và biên bằng số dư | `HT-03` 400001 bị từ chối; 400000 hợp lệ chuyển đơn hoàn toàn bộ | kiểm tra trước ghi tiền, trạng thái và báo cáo số dư |
| L5 — Tra cứu lịch sử/cảnh báo nâng cao | nhân viên xem dòng giao dịch, xung đột và cảnh báo thuận tiện hơn | dữ liệu gốc và quyền đã ổn; không cần để sau nếu là điều kiện an toàn bắt buộc của luồng hiện tại |

L2–L4 có thể được xây sau L1 trong môi trường phát triển, nhưng nếu L1 được mở cho khách và có khả năng gửi lại/mất phản hồi thì cơ chế bảo vệ tương ứng phải có trước phát hành. L5 có thể để sau theo dữ kiện chấm của đề bài; việc ngăn ghi tiền hai lần không thể để sau khi luồng hoàn đã mở.

Không gọi L0 là “chỉ backend” rồi bỏ qua giá trị: nếu không biết sổ nào đã ghi, không thể nghiệm thu L2–L4. Cũng không buộc phải xây dashboard trước khi có dữ liệu gốc đúng.

### 5.3. User story 1 — Hoàn từng phần

> **Với tư cách** nhân viên xử lý hoàn tiền,
> **tôi muốn** ghi nhận một yêu cầu hoàn hợp lệ cho đúng đơn và số tiền còn có thể hoàn,
> **để** khách nhận phần tiền hợp lệ mà tổng hoàn không vượt số đã thanh toán.

Phạm vi giả lập: một đơn đã thanh toán/giao thành công, một yêu cầu mới, số tiền nguyên dương, giao dịch hợp lệ được xác nhận ngay. Câu chuyện không tự bao gồm tra cứu lịch sử nâng cao hay mọi loại điều chỉnh ngoài hoàn tiền.

Ca nghiệm thu tối thiểu:

| Bối cảnh | Khi | Thì |
|---|---|---|
| `DH-17` còn 600000, `HT-02` mới là 200000 | gửi yêu cầu hợp lệ | ghi một giao dịch hoàn, đã hoàn thành tăng 200000, số dư còn 400000 |
| còn 400000 | gửi mã mới với 400001 | từ chối vượt hạn mức, không thay đổi số dư |
| còn 400000 | gửi mã mới với 400000 | ghi nhận, số dư 0, đơn hoàn toàn bộ |
| số tiền 0/âm/phần lẻ | gửi yêu cầu | từ chối ở kiểm tra tiền, chưa ghi hoàn |
| thiếu/không rõ mã đơn hoặc quyền không phù hợp | gửi yêu cầu | xử lý lỗi theo hợp đồng, không tự ghi vào đơn khác |

Ca cuối về mã/quyền là **đề xuất cần bổ sung** vì context không quy định chi tiết. Không dùng nó để thay đổi expected được giao; dùng như câu hỏi trước khi triển khai thật.

### 5.4. User story 2 — Gửi lại yêu cầu

> **Với tư cách** thiết bị hoặc dịch vụ gửi yêu cầu hoàn,
> **tôi muốn** gửi lại cùng mã và cùng nội dung khi chưa nhận phản hồi,
> **để** nhận lại kết quả đã ghi mà không tạo thêm lần hoàn.

Ca nghiệm thu tối thiểu:

| Bối cảnh | Khi | Thì |
|---|---|---|
| `HT-02` đã ghi 200000 thành công | gửi lại `HT-02` với cùng nội dung | trả kết quả cũ, cùng một giao dịch ghi tiền, số dư vẫn 400000 |
| `HT-02` đã ghi 200000 | gửi `HT-02` với 250000 | chuyển kiểm tra xung đột, chưa xử lý tiền, số dư vẫn 400000 |
| mã mới `HT-03`, số tiền 400001 | gửi yêu cầu | từ chối vượt số dư, không gắn thành replay |
| phản hồi lần đầu mất nhưng trạng thái ghi đã thành công | gửi lại cùng nội dung | tra được kết quả đã ghi thay vì ghi giao dịch mới |

“Cùng nội dung” cần quy ước các trường có ý nghĩa và cách chuẩn hóa trước khi viết test tự động. Nếu chưa có quy ước, đó là câu hỏi mở.

### 5.5. Definition of Done đề xuất cho lát mở khách

Một lát hoàn tiền đủ điều kiện phát hành **đề xuất** có thể cần:

- quy tắc số nguyên dương và hạn mức được xác nhận;
- nhận diện đơn và mã yêu cầu đúng phạm vi;
- xử lý cùng mã/cùng nội dung không ghi tiền lần hai nếu kênh có replay;
- cùng mã/khác nội dung không tự xử lý;
- kiểm tra kết quả và tác động lưu tiền, không chỉ phản hồi giao diện;
- ghi lịch sử đủ để đối soát số dư và trạng thái;
- ca biên `400001`/`400000`, replay và conflict được kiểm tra;
- quyền, hỗ trợ và đường xử lý lỗi rõ;
- bằng chứng expected/actual độc lập, có phiên bản và môi trường;
- kế hoạch xử lý hồ sơ/tác vụ đã mở nếu phát hiện lỗi.

Đây là đề xuất học tập, không thay Definition of Done của tổ chức. Nếu yêu cầu an toàn/tuân thủ khác áp dụng, phải đưa vào nguồn và điều kiện tương ứng.
## 6. Vòng đời đầy đủ và thứ tự xét một lần nhận

### 6.1. Từ đặt hàng tới hoàn tiền

Đề bài yêu cầu vẽ vòng đời đơn từ đặt hàng đến hoàn tiền. Sơ đồ khái niệm dưới đây bổ sung các bước trước trạng thái ban đầu của `DH-17` để nhìn toàn hành trình. Các bước đặt hàng, thanh toán và giao hàng là **minh họa đề xuất**; bài không cung cấp yêu cầu chi tiết để thực hiện các bước đó. `DH-17` trong bộ dữ liệu đã thanh toán và giao thành công, không cần chạy lại thanh toán hay giao hàng để giải năm dòng hoàn.

```mermaid
flowchart TD
    A[Đặt hàng] --> B[Chờ thanh toán]
    B --> C[Đã thanh toán]
    C --> D[Đang giao]
    D --> E[Đã giao thành công - DH-17]
    E --> F[Chưa hoàn: đã hoàn 0, còn 900000]
    F --> G[HT-01 hoàn 300000]
    G --> H[Hoàn một phần: đã hoàn 300000, còn 600000]
    H --> I[HT-02 hoàn 200000]
    I --> J[Hoàn một phần: đã hoàn 500000, còn 400000]
    J --> K[Gửi lại HT-02: trả kết quả cũ]
    K --> J
    J --> L[HT-02 khác nội dung: kiểm tra xung đột]
    L --> J
    J --> M[HT-03 400001: từ chối vượt số dư]
    M --> J
    J --> N[Yêu cầu mới hợp lệ 400000]
    N --> O[Hoàn toàn bộ: đã hoàn 900000, còn 0]
```

Các mũi tên từ xung đột/từ chối quay về J thể hiện số tiền và trạng thái đơn giữ nguyên; không có nghĩa hồ sơ kiểm tra xung đột đã được đóng. Trạng thái xử lý vụ việc và trạng thái số dư là hai điều khác nhau. Nhân viên vận hành vẫn cần biết có việc phải kiểm tra, dù đơn tiếp tục là hoàn một phần.

Sơ đồ không bao trùm hủy đơn, thanh toán lỗi, giao thất bại, thu hồi hoàn hoặc tranh chấp. Không tự đặt quy tắc cho các nhánh chưa được giao; ghi chúng là ngoài phạm vi hoặc câu hỏi khi mở rộng.

### 6.2. Tiền hợp lệ trước, nhận diện ý định trước phép trừ mới

Một trình tự khái niệm **đề xuất** để tránh hiểu sai các điều kiện ở mục 2:

```text
Nhận yêu cầu cho đúng đơn/phạm vi
→ kiểm tra tiền là số nguyên dương theo hợp đồng
→ tra mã yêu cầu trong phạm vi đã xác nhận
    mã đã ghi + cùng nội dung:
        trả lại kết quả đã ghi; không xét như lần hoàn mới; không trừ số dư
    mã đã ghi + khác nội dung:
        chuyển vận hành kiểm tra; chưa xử lý tiền
    mã mới:
        kiểm tra đủ điều kiện và số tiền không vượt số dư
        ghi đúng một kết quả/giao dịch hoàn theo cơ chế phù hợp
        cập nhật/đọc lại tổng hoàn, số dư và trạng thái
```

Đây không phải đặc tả đầy đủ thứ tự mọi kiểm tra quyền/kỹ thuật. Nó chỉ làm rõ số nguyên dương trước các bước hoàn và phân biệt replay với một ý định mới. Sau khi đã hoàn toàn bộ, gửi lại một mã đã hoàn với cùng nội dung vẫn cần trả kết quả cũ; không được từ chối replay chỉ vì số dư hiện tại bằng 0. Hạn mức của **yêu cầu mới** không được dùng để biến một replay hợp lệ thành lần hoàn mới hoặc xóa kết quả cũ.

Với dữ liệu chính, `HT-02` đã hoàn `200000` nên dòng 3 đọc lại giao dịch đó; không chạy phép trừ `400000−200000` lần nữa. Dòng 4 có cùng mã nên vào xung đột, không tự đổi thành yêu cầu mới chỉ vì `250000` vẫn nhỏ hơn `400000`.

Cùng mã nhưng số tiền `0`, âm hoặc lẻ được chặn ở kiểm tra tiền theo quy tắc đầu vào; vẫn cần giữ dấu vết phù hợp để vận hành nhận ra việc sử dụng lại mã nếu cần. Không dùng các ca bổ sung đó để thay kết quả năm dòng của đề bài.

### 6.3. Hai story nghiệm thu riêng, điều kiện phát hành có liên hệ

“Có thể nghiệm thu riêng” nghĩa là mỗi story có hành vi, bối cảnh và kết quả kiểm tra rõ. Story hoàn từng phần có thể được kiểm tra bằng mã mới hợp lệ, vượt hạn mức và đúng biên. Story gửi lại dùng một giao dịch đã ghi làm bối cảnh rồi kiểm tra replay/xung đột. Bối cảnh có thể được chuẩn bị bằng dữ liệu thử có kiểm soát; không cần lặp toàn bộ thao tác giao diện trong mọi ca.

Điều đó không có nghĩa hai story được phát hành cho khách độc lập trong mọi kênh. Nếu kênh hoàn từng phần có thể nhận lại cùng yêu cầu, cơ chế chống ghi lần hai là điều kiện chung trước mở kênh. Có thể gom chúng vào một phạm vi phát hành hoàn chỉnh, hoặc thu hẹp sang một cách sử dụng đã chứng minh kiểm soát được rủi ro. Chỉ ghi “người dùng không nên bấm hai lần” chưa chứng minh rủi ro replay đã được xử lý, vì thiết bị có thể gửi lại khi mất phản hồi.

Ca kiểm tra riêng và quyết định phát hành là hai câu hỏi khác nhau. Không dùng số story hoàn thành hoặc tổng điểm đánh giá để bù một lỗi cho phép ghi tiền hai lần.

## 7. Xử lý phát hiện mới giữa sprint

### 7.1. Tình huống thay đổi giả lập

Giả lập trong sprint, nhóm đặt mục tiêu “tạo khả năng hoàn từng phần cho một kênh được chọn, có thể nghiệm thu theo số dư”. Sau khi đã xây phần nhận mã mới, QA mô phỏng mất phản hồi của `HT-02`. Khi gửi lại, hệ thống tạo thêm một giao dịch `200000` đồng.

Đây là **kết quả giả lập phục vụ bài học**, không phải lỗi đã được phát hiện trên một hệ thống thật. Kết quả sai sẽ làm tổng hoàn thành `700000`, số dư còn `200000` sau dòng 3, trái với chuẩn `500000` và `400000`. Tính năng tra cứu lịch sử được một bên khác đề nghị cùng lúc.

Cần tách hai việc:

- Replay ghi tiền lần hai là vi phạm quy tắc của tình huống và điều kiện mở luồng có gửi lại. Đây không chỉ là mong muốn nâng cấp giao diện.
- Tra cứu lịch sử/cảnh báo nâng cao có thể là giá trị bổ sung. Theo dữ kiện bài, có thể để đợt sau nếu dữ liệu và cách đối soát/hỗ trợ tối thiểu đã đủ cho phạm vi hiện tại.

Không coi mọi thứ xuất hiện giữa sprint đều là lỗi, cũng không gọi lỗi đã rõ thành yêu cầu tùy chọn để giữ kế hoạch cũ.

### 7.2. Quy trình xử lý đề xuất

1. **Giữ bằng chứng:** mã đơn, mã yêu cầu, nội dung, thứ tự nhận, phiên bản, kết quả và số lần ghi tiền. Expected lấy từ đề bài, tách khỏi actual.
2. **Xác định phạm vi ảnh hưởng:** chỉ là bản thử hay đã có công việc thật; kênh/phiên bản nào có thể nhận replay; tác vụ/giao dịch nào đã phát sinh.
3. **Nêu điều kiện bị vi phạm:** cùng mã/cùng nội dung phải trả kết quả cũ, không ghi lần hai; tổng hoàn không vượt khoản đã thanh toán.
4. **Trao đổi với người chịu trách nhiệm sản phẩm và nhóm thực hiện:** so tác động tới mục tiêu, công sức, phụ thuộc, lựa chọn giảm phạm vi và phần tùy chọn có thể hoãn.
5. **Cập nhật kế hoạch trong quyền:** bổ sung/sửa việc bảo vệ replay, điều chỉnh công việc tùy chọn hoặc phạm vi phát hành; ghi lý do và người nhận.
6. **Kiểm tra lại đúng ca đã lọt:** replay `HT-02`, đối chiếu giao dịch và số dư, rồi kiểm tra các ca liên quan như xung đột, vượt hạn mức và biên.
7. **Xem lại điều kiện mở luồng:** không phát hành phần còn cho phép ghi tiền hai lần; giữ rõ bằng chứng và rủi ro còn lại.

Nếu chưa đủ thời gian, không lấy hạn sprint làm căn cứ chấp nhận hoàn trùng. Có thể hoàn tất phần khác đủ điều kiện, tiếp tục làm rõ/sửa ở kế hoạch phù hợp và chưa mở phần hoàn bị ảnh hưởng. Chọn phương án phải dựa vào mục tiêu và phạm vi thực, không tự suy mỗi rủi ro đều yêu cầu dừng mọi công việc không liên quan.

### 7.3. Giữ đúng trách nhiệm trong Scrum

Scrum Guide 2020 cho phép làm rõ và thương lượng phạm vi với Product Owner khi học thêm, trong khi giữ Sprint Goal và không giảm chất lượng. Chỉ Product Owner có quyền hủy sprint nếu Sprint Goal trở nên lỗi thời; phát hiện một lỗi không tự động dẫn đến hủy sprint. Xem [Scrum Guide 2020 — The Sprint](https://scrumguides.org/scrum-guide.html#the-sprint).

BA hỗ trợ làm rõ chuẩn, tác động, lựa chọn và liên kết yêu cầu–ca. Developers quyết định cách thực hiện công việc và điều chỉnh kế hoạch thực hiện; QA đóng góp góc nhìn kiểm chứng. Người sở hữu nghiệp vụ/vận hành xác nhận các quyết định thuộc phạm vi của họ. Không suy BA được đổi mục tiêu/phát hành chỉ vì đã viết story.

Nếu không dùng Scrum, vẫn cần người có trách nhiệm sắp phạm vi, người xây, người kiểm tra và người quyết định mở luồng. Không áp một nghi thức thay cho việc biết ai có quyền và căn cứ gì.

### 7.4. Bản ghi thay đổi giữa sprint

Mẫu ngắn **đề xuất**:

```text
Phát hiện: replay HT-02 ghi thêm tiền trong bản thử nào?
Chuẩn áp dụng: cùng mã/cùng nội dung trả lại kết quả đã ghi.
Bằng chứng và giới hạn: request, giao dịch, số dư, phiên bản/kênh.
Phần ảnh hưởng: story/lát, dữ liệu, hợp đồng, đối soát và phát hành.
Lựa chọn: sửa cơ chế; hoãn phần tùy chọn; thay phạm vi phù hợp.
Quyết định trong quyền và lý do:
Công việc/ca/ước lượng cần cập nhật:
Người nhận và điều kiện xem lại:
Bằng chứng cần trước khi mở luồng:
```

Không tự điền thời hạn hoặc tên người thiếu dữ kiện. Nếu dự báo thay đổi, nêu giả định và tác động cụ thể; không giấu việc chưa hoàn tất bằng cách đánh dấu story Done trong khi ca bắt buộc vẫn thất bại.

### 7.5. Quay lại bản trước không tự sửa giao dịch đã ghi

Nếu vấn đề chỉ ở môi trường thử, xử lý dữ liệu thử theo cơ chế phù hợp. Nếu đã có giao dịch thật, cần người có trách nhiệm xác định tác động và quyết định đối soát/khắc phục trong quyền. Bài không chỉ thị thực hiện giao dịch bù hay xóa sổ.

Khôi phục mã trước có thể ngăn hành vi mới nhưng không tự thu hồi tiền đã chuyển, thông điệp đã gửi hoặc bản ghi đã nhận. Cần biết kết quả tài chính thực và trạng thái ở các bên trước khi sửa/bù. Không xóa lịch sử trùng để báo cáo trông đúng.

## 8. Cơ chế bảo vệ và bằng chứng cần kiểm chứng

### 8.1. Định danh và ghi nhận nhất quán

Một cơ chế **đề xuất** cần bảo vệ mối liên hệ giữa mã yêu cầu, nội dung và kết quả đã ghi. Các lựa chọn như ràng buộc duy nhất, giao dịch nguyên tử, khóa có phạm vi hoặc cơ chế điều phối khác cần nhóm kỹ thuật đánh giá theo kiến trúc. Bài không quy định một cách duy nhất.

Điều phải chứng minh là không có khoảng hở khiến hai lần xử lý cùng ý định đều thấy “chưa có” rồi cùng ghi tiền. Chỉ kiểm tra tồn tại trước khi ghi, nếu không có cơ chế phối hợp phù hợp, chưa tự chứng minh chống trùng khi có xử lý đồng thời.

Tương tự, nếu phạm vi cho phép hai yêu cầu mới khác mã cùng lúc, kiểm tra số dư và ghi hoàn cần bảo vệ tổng hạn mức trong tình huống đó. Các yêu cầu khác mã không phải replay; vẫn có thể cùng vượt số dư nếu kiểm tra trên số liệu cũ. Đây là rủi ro bổ sung cần xem khi triển khai thật, không thay giả định năm dòng được nhận theo thứ tự và giao dịch hợp lệ xác nhận ngay của đề.

### 8.2. Kết quả phản hồi khác tác động tiền

Một ca replay cần kiểm tra:

- phản hồi gắn đúng kết quả cũ và mã giao dịch cũ;
- cùng đơn/cùng mã không sinh một lần ghi tiền mới;
- sổ giao dịch, tổng hoàn và số dư giữ nguyên;
- lịch sử nhận thể hiện được đã có lần gửi lại;
- trạng thái đơn vẫn phù hợp số hoàn thành công;
- các thông báo/tác vụ liên quan không tạo tác động ngoài ý muốn theo hợp đồng.

Không kết luận chỉ từ số HTTP thành công, thông báo giao diện hay một giá trị số dư cache. Cần nguồn đối soát được xác nhận và khóa nối đúng yêu cầu với giao dịch.

Đề bài giả định giao dịch hợp lệ xác nhận ngay, nên bảng chính không cần thêm trạng thái tiền đang chờ. Khi mở rộng sang cổng thanh toán thực có xác nhận chậm hoặc mất phản hồi, cần phân tích riêng trạng thái chưa rõ, số tiền giữ chỗ, tra cứu và đối soát trước thử lại. Không tự dùng mô hình đơn giản của bài để khẳng định xử lý được mọi cổng thực tế.

### 8.3. Truy vết story–quy tắc–ca–bằng chứng

Các mã ca dưới đây là **đề xuất**, chưa phải kết quả thực thi:

| Quy tắc | Story/lát | Ca cần | Bằng chứng cần giữ |
|---|---|---|---|
| Tiền nguyên dương | hoàn từng phần | 0, âm, lẻ, thiếu theo hợp đồng | dữ kiện, phản hồi, chưa ghi tiền |
| Yêu cầu mới không vượt số dư | hoàn từng phần | HT-03 400001; mã mới 400000 | số dư trước/sau, giao dịch, trạng thái đơn |
| Cùng mã/cùng nội dung trả kết quả cũ | gửi lại | dòng 3 HT-02 | kết quả/mã giao dịch ban đầu, một lần ghi tiền cho HT-02 |
| Cùng mã/khác nội dung kiểm tra | gửi lại/xung đột | dòng 4 HT-02 250000 | trạng thái xung đột, chưa ghi thêm, đầu mối vận hành |
| Tổng hoàn thành công quyết định trạng thái | cả hai | chuỗi năm dòng; biên hoàn hết | lịch sử, tổng hoàn, số dư, trạng thái đơn |

Expected cần có căn cứ từ đề hoặc quyết định được xác nhận. Actual phải là quan sát ở phiên bản/môi trường/lần chạy cụ thể. Nếu chưa chạy, ghi chưa chạy; thiếu bằng chứng thì chưa đủ kết luận. Không dùng bảng thiết kế này như báo cáo PASS.

### 8.4. Phép đo sau thay đổi

Đề xuất xem các số đo sau, với nguồn và mẫu số được xác nhận trước dùng:

- số lần nhận và số ý định yêu cầu duy nhất; phân biệt replay, conflict và yêu cầu mới;
- số lần ghi tiền thực cho mỗi yêu cầu đã hoàn;
- chênh lệch giữa tổng giao dịch thành công, số dư và trạng thái đơn;
- số yêu cầu vượt hạn mức/đầu vào sai được chặn và số chưa rõ;
- thời gian từ tiếp nhận tới kết quả, gồm nhóm chưa kết luận nếu có;
- công sức vận hành xử lý xung đột và chất lượng log/khả năng đối soát.

Không lấy số replay bị nhận diện làm số lỗi hoàn trùng đã xảy ra. Được gửi lại và nhận cùng kết quả là hành vi được hỗ trợ. Lỗi cần bảo vệ là ghi tiền thêm ngoài ý định. Không coi log thiếu là không có lỗi.

Muốn nói thay đổi giúp giảm lỗi/thời gian, cần đường cơ sở hoặc đối chứng phù hợp, cùng định nghĩa và xem các yếu tố khác như lưu lượng, người xử lý, kênh. Bài chỉ cung cấp dữ liệu học tập, chưa cung cấp kết quả đánh giá giá trị thật.
## 9. Bài tập mở rộng

Các bài dưới đây dùng lại DH-17 và trạng thái đã xác định, nhưng các biến thể là **giả lập bổ sung**. Mỗi bài nêu rõ điểm bắt đầu; không cộng các nhánh độc lập vào nhau. Làm trước khi đọc mục 10.

### Bài 1 — Nghiệm thu riêng và phát hành chung

Nhóm đã tách story hoàn từng phần và story gửi lại. Story đầu kiểm tra mã mới thành công; story thứ hai chưa hoàn tất. Kênh khách hàng có thể gửi lại khi mất phản hồi như dòng 3.

Hãy:

- viết tiêu chí nghiệm thu riêng cho từng story, có ít nhất một ca biên/phản ví dụ;
- giải thích khác biệt giữa kiểm tra story riêng với mở luồng khách hàng;
- nêu điều kiện chống ghi lần hai phải có ở phạm vi phát hành;
- đề xuất cách giảm phạm vi hoặc hoãn phần tùy chọn mà vẫn giữ quy tắc;
- nêu trường hợp một bước thủ công có thể cần được đánh giá và vì sao chỉ dặn khách không gửi lại là chưa đủ.

Không tự đặt lịch hoặc ngân sách không có nguồn.

### Bài 2 — Bảng sự kiện và số dư có thể kiểm tra lại

Bắt đầu từ DH-17 chưa hoàn đồng nào, dùng đúng năm dòng ở mục 2.1. Lập bảng có:

```text
lần nhận | mã yêu cầu | số tiền yêu cầu | loại kết quả
số tiền ghi thêm | tổng hoàn thành công | số dư | trạng thái đơn
tham chiếu giao dịch/kết quả cũ hoặc việc vận hành cần theo dõi
```

Đặt mã giao dịch giả lập nếu hữu ích và ghi rõ đó là mã bổ sung. Sau bảng, dùng một mã mới cho đúng số dư còn lại để thử biên. Sau khi hoàn hết, gửi lại HT-02 cùng nội dung 200000: cần kết quả nào và vì sao không áp giới hạn số dư như cho một ý định mới?

### Bài 3 — Cùng mã khác nội dung khác yêu cầu mới

Bắt đầu độc lập từ trạng thái sau HT-01 và HT-02 đã hoàn thành, còn 400000 đồng.

- Nhánh A: nhận HT-02 với 250000.
- Nhánh B: nhận mã mới HT-04 với 250000, là một lần trả hàng hợp lệ riêng.

Nêu kết quả và số dư của từng nhánh độc lập. Giải thích vì sao số tiền nhỏ hơn số dư không đủ để xử lý nhánh A. Liệt kê câu hỏi về nghĩa “cùng nội dung”, định danh và người vận hành cần làm rõ. Không tự dùng số tiền làm khóa nhận diện.

### Bài 4 — Thay đổi giữa sprint

Tình huống giả lập: giữa sprint, replay HT-02 đang ghi tiền hai lần trong bản thử. Một bên yêu cầu thêm màn hình lịch sử đẹp hơn và cảnh báo email. Nhóm còn kế hoạch mở luồng cho khách ngay sau sprint.

Viết bản ghi quyết định ngắn gồm:

1. Dữ kiện/expected/actual và bằng chứng cần giữ.
2. Phân loại vi phạm quy tắc, phần chưa rõ và cải tiến tùy chọn.
3. Phần phải xử lý trước mở luồng, các lựa chọn điều chỉnh phạm vi và công việc có thể tiếp tục độc lập.
4. Vai trò phải tham gia, người quyết định theo quyền và thay đổi trong kế hoạch.
5. Bộ ca cần kiểm tra lại, điều kiện phát hành và dữ liệu/đối soát nếu đã có tác động thật.

Không ghi “hủy sprint” hoặc “phát hành để lấy phản hồi” tự động chỉ vì phát hiện lỗi.

### Bài 5 — Phản hồi thành công chưa chứng minh không ghi trùng

Giả lập một lần thử dòng 3 trả cùng thông báo thành công như dòng 2. Màn hình vẫn hiển thị số dư 400000 từ dữ liệu cache. Nhóm chưa xem sổ giao dịch và nguồn ghi tiền.

Hãy tách điều đã quan sát với điều chưa biết, nêu kết luận còn thiếu và bằng chứng cần thu. Viết một ca nghiệm thu thể hiện “chỉ một lần ghi nhận tiền ra cho HT-02”, không chỉ “có thông báo thành công”. Nếu chưa truy được giao dịch thực, trạng thái ca nên được ghi thế nào theo quy ước phù hợp?

### Bài 6 — Bất định khi mở rộng ra ngoài giả định xác nhận ngay

Bài chính giả định các giao dịch hợp lệ được xác nhận ngay. Trong một nhánh mở rộng độc lập giả lập, cổng bên ngoài có thể xử lý thành công nhưng chưa trả phản hồi, hoặc hai yêu cầu mới khác mã có thể đến đồng thời.

Hãy nêu các câu hỏi cần discovery/thiết kế thêm trước mở phạm vi đó: nhận diện, kết quả chưa rõ, tổng hạn mức, ghi nhận nhất quán, nguồn đối soát, người chịu trách nhiệm và ca kiểm tra. Giải thích vì sao bảng năm dòng của bài chính chưa chứng minh giải pháp cho nhánh mở rộng. Không tự đưa giao dịch đang chờ vào tổng hoàn thành công hoặc tự coi thất bại khi chưa có bằng chứng.

## 10. Tự đối chiếu

### Bài 1

Story hoàn từng phần có thể nghiệm thu bằng mã mới trong số dư, số tiền không nguyên dương, vượt số dư và đúng biên. Story gửi lại dùng bối cảnh một giao dịch đã ghi rồi kiểm tra cùng mã/cùng nội dung trả lại cùng kết quả, cùng giao dịch, không ghi tiền thêm; cùng mã/khác nội dung chuyển kiểm tra.

Hai story có thể được kiểm tra riêng bằng dữ liệu/điều kiện đầu có kiểm soát. Nhưng kênh mở cho khách có replay phải được chứng minh ngăn ghi tiền hai lần trước mở. Hoàn thành story mã mới chưa đủ cho quyết định đó.

Có thể hoãn tra cứu lịch sử/cảnh báo nâng cao khi đã có dữ liệu gốc, đối soát và hỗ trợ tối thiểu phù hợp. Có thể thu hẹp một kênh/loại trường hợp nếu thật sự có nhu cầu và kiểm soát đủ; phần vẫn được nhận không được bỏ bảo vệ bắt buộc. Một bước thủ công chỉ là lựa chọn cần xác nhận trách nhiệm, công suất, quyền, ghi vết và khả năng ngăn thao tác lặp. Lời dặn không gửi lại không kiểm soát thiết bị gửi lại khi mất phản hồi.

### Bài 2

Kết quả chuẩn sau năm dòng:

| Dòng | Kết quả | Ghi tiền thêm | Tổng hoàn thành công | Số dư | Trạng thái đơn |
|---:|---|---:|---:|---:|---|
| 1 | HT-01 hoàn thành | 300000 | 300000 | 600000 | hoàn một phần |
| 2 | HT-02 hoàn thành | 200000 | 500000 | 400000 | hoàn một phần |
| 3 | trả lại kết quả HT-02 | 0 | 500000 | 400000 | hoàn một phần |
| 4 | HT-02 xung đột, vận hành kiểm tra | 0 | 500000 | 400000 | hoàn một phần |
| 5 | HT-03 vượt số dư, từ chối | 0 | 500000 | 400000 | hoàn một phần |

Ví dụ đặt giao dịch ban đầu của HT-02 là `TX-02`, thì dòng 3 tham chiếu lại `TX-02`, không tạo thêm giao dịch ghi tiền. Mã TX-02 là bổ sung minh họa. Dòng 4 cần hồ sơ kiểm tra riêng nhưng chưa thay giao dịch 200000 đã hoàn.

Mã mới hợp lệ với 400000 sau dòng 5 đưa tổng hoàn lên 900000, số dư 0, đơn hoàn toàn bộ. Sau đó replay HT-02 cùng nội dung vẫn trả kết quả đã ghi và số dư giữ 0; không hoàn thêm, cũng không từ chối như một yêu cầu mới vượt số dư. Định danh ý định cần được xét trước phép trừ hạn mức của ý định mới, sau kiểm tra tiền đầu vào.

### Bài 3

Nhánh A là cùng mã khác nội dung nên chuyển kiểm tra xung đột; ghi thêm 0, số dư 400000. Không cho phép ghi 250000 chỉ vì nó nhỏ hơn số dư. Ghi đè HT-02 sẽ làm mất liên hệ với giao dịch ban đầu và vi phạm quy tắc đã cho.

Nhánh B là mã mới cho một lần trả hàng hợp lệ riêng; 250000 không vượt 400000 nên được xác nhận theo giả định bài, số dư còn 150000. Đây là nhánh độc lập, không thực hiện sau nhánh A như một quyết định vận hành cho xung đột.

Cần xác nhận phạm vi duy nhất của mã, các trường thuộc nội dung nghiệp vụ, cách chuẩn hóa, hành vi khi thiếu/khác trường và người xử lý xung đột. Cùng số tiền không chứng minh cùng yêu cầu; cùng mã không cho quyền tự sửa nội dung/kết quả cũ.

### Bài 4

Expected của dòng 3 là tổng 500000, số dư 400000, chỉ một lần ghi tiền cho HT-02. Actual giả lập ghi thêm 200000 cho tổng 700000, số dư 200000 là vi phạm. Cần bằng chứng theo mã đơn/mã yêu cầu/nội dung/giao dịch/phiên bản/kênh, không chỉ ảnh màn hình.

Replay protection thuộc điều kiện phát hành của kênh có gửi lại. Màn hình lịch sử đẹp/cảnh báo nâng cao có thể được xét để hoãn nếu không phải điều kiện vận hành tối thiểu. Nhóm cùng người phụ trách sản phẩm xem mục tiêu, công sức, phụ thuộc và điều chỉnh kế hoạch trong quyền; BA làm rõ tác động/ca, người xây chọn cách thực hiện, QA kiểm chứng, nghiệp vụ/vận hành xác nhận phần thuộc trách nhiệm.

Giữ chất lượng và mục tiêu phù hợp; không tự đưa thêm việc vô hạn, không tự hủy sprint, không mở phần còn cho phép hoàn trùng. Có thể tiếp tục phần độc lập. Kiểm tra lại đúng replay đã lọt, cùng mã khác nội dung, vượt số dư, đúng biên, tổng tiền và trạng thái. Nếu đã có tác động thật, đối soát/khắc phục theo người có trách nhiệm, không giả định quay lại mã tự thu hồi tiền hoặc tự xóa lịch sử.

### Bài 5

Đã quan sát phản hồi giống nhau và số dư hiển thị từ cache. Chưa biết có đúng một lần ghi tiền, có tác động tới nguồn bên ngoài hay dữ liệu tổng thực có khớp không. Chưa đủ kết luận PASS cho toàn luồng.

Ca nghiệm thu cần: với HT-02 đã ghi 200000, khi nhận lại cùng mã/cùng nội dung sau mất phản hồi, trả cùng kết quả/mã giao dịch đã ghi, không có giao dịch ghi tiền thứ hai cho HT-02, tổng vẫn 500000 và số dư 400000 tại nguồn đối soát được xác nhận. Có lịch sử nhận replay nhưng không cộng tiền lần nữa.

Nếu chưa truy được giao dịch, ghi chưa đủ kết luận/bị chặn theo quy ước nhóm và nêu bằng chứng còn thiếu. Không tự coi thiếu bằng chứng là đúng, cũng không tự kết luận đã hoàn trùng khi chưa có dữ kiện.

### Bài 6

Cần làm rõ ít nhất:

- cùng yêu cầu được nhận diện và giữ kết quả qua lỗi/gửi lại thế nào;
- trạng thái chưa rõ ai xác minh, nguồn kết quả nào đáng tin và khi nào được thử lại;
- khi có yêu cầu đang chờ, số tiền nào tính vào số dư khả dụng, giữ chỗ hoặc tổng hoàn thành công theo hợp đồng;
- kiểm tra hạn mức và ghi kết quả có bảo vệ cùng ý định/tổng hạn mức khi xử lý đồng thời không;
- cổng/bên nguồn có hỗ trợ định danh, tra cứu, gửi lại và đối soát nào;
- vai trò vận hành xử lý xung đột/chênh lệch và cách khôi phục có quyền;
- ca mất phản hồi, trễ xác nhận, replay cùng lúc, khác mã cùng lúc, xung đột và khôi phục.

Đây là các câu hỏi thiết kế mở rộng, chưa có lời giải duy nhất từ context. Bảng chính chỉ chứng minh phép tính mong đợi theo thứ tự và xác nhận ngay; không chứng minh tính nguyên tử, đồng thời hoặc cổng thực thi chậm. Ghi rõ giới hạn trước quyết định mở phạm vi mới.

## 11. Tự chấm và bảo vệ kết quả

Dùng bốn tiêu chí của ngữ cảnh thực hành. Mỗi tiêu chí 0 điểm nếu thiếu, 1 điểm nếu có nhưng chưa đủ bằng chứng và 2 điểm nếu kiểm tra lại được. Người chấm ghi một điểm cần sửa cho mỗi tiêu chí chưa đạt tối đa. Tổng tối đa 8 điểm không thay cho việc kiểm tra lỗi bắt buộc.

| Tiêu chí | Minh chứng có thể kiểm tra lại trong bài này |
|---|---|
| 1. Xác định đúng nhu cầu, phạm vi, tác nhân và người ra quyết định | phạm vi DH-17, đơn đã trả/giao, giới hạn tiền, vai trò gửi/xử lý/vận hành/sản phẩm, phần quyền chưa rõ |
| 2. Quy tắc và mô hình nhất quán với dữ liệu, kể cả biên | vòng đời, bảng năm dòng, tiền nguyên dương, replay/conflict, 400001/400000, không hoàn vượt hoặc lặp |
| 3. Truy vết yêu cầu tới ca nghiệm thu và bằng chứng thực tế | hai story, liên kết quy tắc–ca–expected–actual, mã giao dịch và nguồn đối soát; chưa chạy phải ghi đúng trạng thái |
| 4. Giải thích lựa chọn, rủi ro còn lại và cách đo sau thay đổi | lát phát hành, phần hoãn, thay đổi sprint, rủi ro đồng thời/chưa rõ, số đo và giới hạn |

**Không chấp nhận lời giải cho phép hoàn tiền trùng dù tổng điểm cao.** Người học phải sửa quy tắc/cơ chế và chạy lại đúng ca đã để lọt sai sót. Theo thang chấm chung của PRACTICE_CONTEXT, các lỗi gộp nhầm khách, thông báo giao hàng hai lần hoặc duyệt sai thẩm quyền cũng không được tổng điểm bù; chúng không phải dữ kiện để ghép thêm vào bài hoàn DH-17.

Một hồ sơ nộp bài gọn có thể gồm vòng đời, bảng kết quả, hai story, ca nghiệm thu, quyết định giữa sprint và danh sách bằng chứng. Không tự ghi đã PASS khi chưa thực thi. Khi dùng ở hệ thống thật, cần quyền, dữ liệu và điều kiện chất lượng phù hợp; bài viết không tự cấp quyền phát hành.

## 12. Những lỗi thường gặp

| Lỗi | Cách sửa |
|---|---|
| Coi mỗi lần nhận là ý định mới | nhận diện mã/nội dung, trả kết quả đã ghi cho replay |
| Cộng lại dòng 3 vào tổng hoàn | giữ một lần ghi tiền cho HT-02, tổng vẫn 500000 |
| Cùng mã khác nội dung bị xem là yêu cầu mới | chuyển kiểm tra xung đột, không ghi thêm trước quyết định |
| Thấy 400001 nguyên dương nên cho hoàn | còn phải kiểm tra hạn mức của yêu cầu mới |
| Từ chối replay sau khi số dư về 0 như yêu cầu mới | trả kết quả cũ, không trừ/ghi thêm |
| Kiểm tra tồn tại trước ghi rồi coi đủ cho mọi đồng thời | đánh giá cơ chế nhất quán theo kiến trúc và kiểm chứng phạm vi đồng thời nếu có |
| Hai story kiểm tra riêng được hiểu là phát hành riêng tùy ý | giữ điều kiện chống ghi lần hai trước mở kênh có replay |
| Đẩy replay protection sang sau để kịp sprint | điều chỉnh phạm vi/kế hoạch và chưa mở phần vi phạm |
| Màn hình/HTTP đúng được coi là tiền đúng | kiểm tra nguồn giao dịch, số dư, trạng thái và tác động |
| Quay lại mã được coi là xóa được tiền đã ghi | đối soát tác động thực và xử lý có trách nhiệm, giữ lịch sử |
| Đưa mô hình xác nhận ngay áp mọi cổng thực | phân tích riêng trạng thái chưa rõ, độ trễ, đồng thời và đối soát |

Chia nhỏ tính năng hoàn tiền có giá trị khi mỗi lát có hành vi và bằng chứng rõ, còn phạm vi phát hành giữ đủ điều kiện bảo vệ tiền. Phát hiện mới giữa sprint cần làm thay đổi quyết định/kế hoạch trên căn cứ cụ thể; số task hoàn thành không bù cho một đường ghi tiền hai lần.
