# Theo dõi tạm ứng nhiều lần trong cùng đợt nội trú

> **Trọng tâm bài học:** Thiết kế sổ tạm ứng theo từng đợt nội trú để truy nguyên nhiều lần nhận, phân bổ, giữ chỗ và hoàn tới đúng nguồn. **Nguyên tắc cốt lõi:** Số dư phải tính được từ các biến động có hiệu lực, không từ một ô tổng sửa tay; người nộp tiền, bên chịu viện phí và người được nhận hoàn phải được phân biệt. Đối chiếu tạm ứng là luồng hành chính độc lập với chăm sóc và quyết định ra viện.

> **Phạm vi bài học:** Mô hình hóa nghiệp vụ theo dõi nhiều lần tạm ứng gắn với một đợt nội trú: ghi nhận, xác nhận, sử dụng để đối trừ, hoàn lại và đối chiếu có lưu vết. Toàn bộ người bệnh, chứng từ, số tiền và sự kiện trong bài đều giả lập. Đây không phải hướng dẫn hạch toán bắt buộc, tư vấn tài chính, pháp lý hay hướng dẫn thực hiện giao dịch thật. **Trạng thái tạm ứng không quyết định việc chăm sóc, chẩn đoán, điều trị hoặc ra viện của người bệnh.**

## Mục tiêu học tập

1. Phân biệt yêu cầu tạm ứng, khoản đã xác nhận, phân bổ đối trừ và khoản hoàn.
2. Thiết kế quan hệ một đợt nội trú với nhiều khoản tạm ứng và nhiều người nộp.
3. Tính số dư từ các biến động có hiệu lực, không cộng lẫn sự kiện đang chờ hoặc thông báo lặp.
4. Đối chiếu riêng phần viện phí từng bên chịu và nguồn tiền thực tế đã nhận trong mô hình giả lập.
5. Thiết kế cách xử lý sai đợt, sai số tiền, hủy dịch vụ, thay đổi trách nhiệm chi trả và hoàn tiền bằng các sự kiện liên kết có lưu vết.

## 1. Điều cần quản lý không phải chỉ là một ô “đã tạm ứng”

Trong một đợt nội trú, một người có thể nộp tạm ứng ở nhiều thời điểm, nhờ nhiều người đại diện nộp, hoặc có một lần ghi nhận đang chờ xác minh. Nếu hệ thống chỉ giữ trường `tongTamUng`, người sử dụng khó trả lời:

- Khoản nào đã xác nhận, khoản nào mới là yêu cầu hoặc thông báo chưa kiểm chứng?
- Số tiền đã dùng để đối trừ là bao nhiêu? Còn bao nhiêu có thể phân bổ hoặc hoàn?
- Một thông báo được gửi lại hai lần có làm tăng tổng hai lần không?
- Khoản tạm ứng thuộc đợt nội trú nào khi cùng hồ sơ người bệnh có nhiều đợt?
- Số tiền do người nhà nộp có nhất thiết là nghĩa vụ viện phí của người nhà không?
- Sau khi hủy một dịch vụ đã thu tiền, phần đối trừ và phần phải hoàn thay đổi thế nào?

Mục tiêu của sổ theo dõi là tái dựng được từng biến động và giải thích được số dư tại một thời điểm, thay vì chỉ hiển thị một tổng cuối cùng.

## 2. Xác định đúng đối tượng và phạm vi liên kết

### 2.1. Không dùng hồ sơ người bệnh thay cho đợt nội trú

| Đối tượng | Ý nghĩa trong bài | Quan hệ với tạm ứng |
|---|---|---|
| Hồ sơ người bệnh | Định danh hành chính của một người | Dùng kiểm tra người và liên kết lịch sử; không phải khóa duy nhất để cộng tiền cho một đợt |
| Lịch hẹn | Kế hoạch đến cơ sở vào một thời điểm | Không tự chứng minh đã có đợt nội trú hoặc đã nhận tiền |
| Đợt nội trú | Phạm vi vận hành từ tiếp nhận nội trú đến kết thúc đợt theo quy trình của cơ sở | Là phạm vi chính của sổ tạm ứng trong bài |
| Lượt khám/tiếp xúc hoặc hoạt động trong đợt | Các lần làm việc, tiếp nhận hoặc bàn giao có thể thuộc cùng đợt | Không tự tạo thêm khoản tạm ứng khi có hoạt động mới |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ | Không đồng nghĩa với khoản đã thu hoặc phí đã chốt |
| Kết quả | Đầu ra nghiệp vụ có phiên bản, gắn với chỉ định tương ứng | Không phải chứng từ tạm ứng; điều chỉnh kết quả không tự động làm đổi số tiền |
| Dòng viện phí | Khoản tính phí và các điều chỉnh được chấp thuận theo quy trình giả lập | Là đầu vào xác định số phải chịu, không được lấy tổng tạm ứng làm tổng viện phí |
| Khoản tạm ứng | Một lần ghi nhận tiền ứng trước với trạng thái, nguồn và chứng từ riêng | Có thể được đối trừ một phần, nhiều lần, hoặc hoàn theo quy trình |

Ví dụ: hồ sơ `NB-MP-008` có đợt `NT-MP-A` và `NT-MP-B`. Một khoản nộp cho `NT-MP-A` không trở thành tiền của `NT-MP-B` chỉ vì cùng `patientId`. Nếu cơ sở có nghiệp vụ chuyển số dư, phải thiết kế riêng việc đề nghị, xác nhận, chứng từ nguồn và đích; không tự bù chéo giữa hai đợt.

Một sổ có thể được tham chiếu khi người bệnh chuyển khoa trong cùng đợt. Chuyển khoa không có nghĩa là thu lại hoặc sao chép toàn bộ tạm ứng. Phạm vi đợt phải được cơ sở định nghĩa rõ trước khi triển khai; bài này sử dụng một `episodeId` ổn định cho toàn bộ tình huống.

### 2.2. Phân biệt người nộp, người được hoàn và bên chịu viện phí

Ba vai trò có thể khác nhau:

- **Người nộp:** người thực hiện lần nộp giả lập, chẳng hạn một người đại diện đã được ghi nhận theo quy trình của cơ sở.
- **Bên chịu viện phí:** người bệnh, bên bảo hiểm hoặc bên tổ chức theo phân bổ trách nhiệm được xác nhận trong tình huống.
- **Người được nhận hoàn:** người được kiểm tra quyền nhận theo hồ sơ và quy trình áp dụng. Không suy ra chỉ từ việc từng nộp tiền hoặc có quan hệ gia đình.

Một lần nộp do người đại diện thực hiện không chuyển toàn bộ nghĩa vụ viện phí sang người đó. Ngược lại, ghi nhận một bên bảo hiểm chịu phí cũng không có nghĩa là đã nhận được tiền từ bên ấy.

Các quyền, chứng từ và điều kiện hoàn thực tế phải được đơn vị có thẩm quyền xác định. Ví dụ trong bài chỉ mô phỏng dữ liệu và luồng phê duyệt, không xác lập quyền nhận tiền trong đời thực.

## 3. Tách bốn lớp số liệu

### 3.1. Yêu cầu tạm ứng

Đây là bản ghi hành chính mô tả một đề nghị, số tiền tham chiếu, phiên bản, người lập và thời điểm lập. Nó chưa phải tiền đã nhận, cũng không phải bằng chứng xác nhận tiền. Yêu cầu bị hủy không được tạo bút toán thu âm vì trước đó chưa có khoản thu có hiệu lực.

Nếu hệ thống có cảnh báo “cần đối chiếu tạm ứng”, cảnh báo phục vụ người phụ trách xử lý hành chính. Không biến cảnh báo thành điều kiện khóa chỉ định, chăm sóc, trả kết quả hoặc quyết định ra viện. Không dùng ví dụ trong bài để suy ra một mức tạm ứng bắt buộc.

### 3.2. Khoản nhận đã xác nhận

Mỗi lần nhận giả lập là một bản ghi độc lập. Chỉ khoản đã được xác nhận theo quy trình giả lập mới làm tăng số dư. Một ảnh chứng từ do người dùng cung cấp hoặc một thông báo chưa kiểm tra không tự động chứng minh đã nhận tiền.

### 3.3. Phân bổ để đối trừ

Phân bổ là liên kết giữa số dư tạm ứng và phần viện phí đã xác định là người bệnh chịu trong tình huống. Đây là biến động sử dụng số dư trong sổ, **không phải một lần thu tiền mới**.

Mô hình có thể phân bổ từng phần hoặc chờ bảng viện phí cuối đợt. Phải nêu rõ cách chọn của cơ sở; không đồng thời thực hiện hai cách rồi trừ hai lần cùng một khoản.

### 3.4. Hoàn và đảo tác động

Hoàn là một nghiệp vụ riêng, có yêu cầu, kiểm tra, phê duyệt và xác nhận hoàn tất giả lập. Chấp thuận yêu cầu hoàn chưa làm giảm số dư đã xác nhận. Khi hoàn thực sự được ghi nhận là hoàn tất trong mô hình, số dư mới giảm.

Đảo tác động dùng để sửa một bản ghi đã có hiệu lực, bằng bản ghi liên kết tới bản gốc. Không xóa hoặc sửa đè lịch sử. Nếu tiền thực tế đã được nhận nhưng ghi sai đợt, không thể chỉ đánh dấu “chưa nhận” để che mất trách nhiệm xử lý.

## 4. Mô hình dữ liệu tối thiểu

Các tên và mã sau chỉ là mô hình học tập, không phải cấu trúc hệ thống thanh toán thật.

| Nhóm bản ghi | Trường tiêu biểu | Câu hỏi cần trả lời |
|---|---|---|
| Phạm vi sổ | `episodeId`, `patientId`, `currency`, `ledgerVersion` | Đang theo dõi cho đợt nào, dùng đơn vị nào và phiên bản nào? |
| Yêu cầu | `requestId`, `episodeId`, `requestedAmount`, `state`, `createdBy` | Đây mới là đề nghị hay đã có lần nhận gắn tới? |
| Khoản nhận | `receiptId`, `episodeId`, `amount`, `status`, `payerRef`, `sourceRef` | Nhận bao nhiêu, của ai, có căn cứ gì và đã xác nhận chưa? |
| Biến động sổ | `eventId`, `eventType`, `episodeId`, `amount`, `effectiveAt`, `recordedAt`, `actor`, `reversesEventId` | Tác động nào làm đổi số dư và có đảo bản ghi cũ không? |
| Phân bổ đối trừ | `allocationId`, `receiptId`, `chargeVersionRef`, `patientShareRef`, `amount`, `status` | Phần nào của khoản nhận được dùng cho phần viện phí nào? |
| Yêu cầu hoàn | `refundId`, `episodeId`, `sourceReceiptRefs`, `amount`, `recipientVerificationRef`, `status` | Hoàn từ nguồn nào, cho ai, đã hoàn tất hay chưa? |
| Dấu vết kiểm tra | `action`, `reasonCode`, `previousRef`, `newRef`, `reviewer`, `time` | Ai thay đổi gì, vì sao và ai xác nhận? |

Quy tắc thiết kế dữ liệu:

- Dùng số nguyên đồng trong tình huống VND này. Không dùng số thực nhị phân để cộng tiền. Đơn vị tiền của các bản ghi trong cùng phép tính phải giống nhau.
- `receiptId` là mã khoản nhận nội bộ; `sourceRef` là tham chiếu nguồn giả lập. Không dùng riêng họ tên, số tiền và ngày để kết luận hai khoản là một.
- `effectiveAt` phản ánh thời điểm tác động có hiệu lực theo quy trình; `recordedAt` phản ánh lúc hệ thống ghi nhận. Giữ cả hai để giải thích bản ghi đến muộn.
- Mỗi biến động có mã duy nhất và khóa chống xử lý lặp theo phạm vi nguồn đã thống nhất. Hai lần nộp thật bằng cùng số tiền vẫn là hai khoản nếu có hai định danh nguồn khác nhau.
- Chứng từ được lưu dưới dạng tham chiếu có kiểm soát truy cập. Không đưa thông tin nhận tiền thật, số tài khoản hoặc dữ liệu cá nhân thật vào bài tập.
- Khi hợp nhất hồ sơ người bệnh trùng sau phê duyệt thủ công, giữ mã đợt, mã khoản nhận, nguồn gốc hồ sơ cũ và lịch sử ánh xạ. Không nhân đôi các khoản theo hai `patientId` trước hợp nhất.

### Quan hệ cần nhìn thấy

```mermaid
flowchart LR
    P[Hồ sơ người bệnh giả lập] --> E[Đợt nội trú]
    E --> Q[Nhiều yêu cầu tạm ứng]
    E --> D[Nhiều khoản nhận riêng biệt]
    D --> L[Biến động sổ đã có hiệu lực]
    D --> A[Phân bổ đối trừ]
    C[Phiên bản bảng viện phí] --> S[Phần người bệnh chịu]
    S --> A
    D --> R[Yêu cầu hoàn và xác nhận hoàn]
    A --> L
    R --> L
    C --> O[Phần bên khác chịu theo giả định]
```

Sơ đồ mô tả quan hệ dữ liệu hành chính. Nó không mô tả một điều kiện thanh toán để được cung cấp dịch vụ y tế.

## 5. Trạng thái và tác động lên sổ

### 5.1. Khoản nhận và yêu cầu hoàn có vòng đời khác nhau

| Đối tượng, trạng thái | Được hiểu thế nào? | Tác động số dư đã xác nhận |
|---|---|---:|
| Khoản nhận: `DRAFT` | Mới nhập, chưa xác nhận | 0 |
| Khoản nhận: `PENDING_VERIFICATION` | Chờ kiểm chứng nguồn hoặc thông tin | 0 |
| Khoản nhận: `CONFIRMED` | Đã đủ điều kiện xác nhận trong mô hình | Tăng một lần |
| Khoản nhận: `REJECTED`/`CANCELLED` trước xác nhận | Không được xác nhận | 0 |
| Khoản nhận: được đảo hợp lệ | Giữ bản gốc, thêm biến động đảo liên kết | Đảo đúng tác động được phép, không xóa lịch sử |
| Yêu cầu hoàn: `REQUESTED`/`APPROVED` | Đang chờ các bước tiếp theo | Chưa giảm số dư xác nhận |
| Yêu cầu hoàn: `COMPLETED` | Có xác nhận hoàn tất giả lập | Giảm một lần |
| Yêu cầu hoàn: `FAILED` trước hoàn tất | Chưa hoàn thành, cần xử lý ngoại lệ | Không giảm số dư xác nhận |

Không dùng một trạng thái “đã xử lý” cho cả ba ý nghĩa “đã xem”, “đã duyệt” và “đã hoàn tất”. Nếu một khoản đã thực sự có tác động rồi mới phát hiện sai, không đổi trạng thái về `DRAFT` để làm biến mất tác động.

### 5.2. Phần đã giữ chỗ không đồng nghĩa với phần đã chi

Một yêu cầu hoàn đã được phê duyệt nhưng chưa hoàn tất có thể cần giữ chỗ số dư trong mô hình để tránh hai nhân viên cùng sử dụng. Khi đó tách riêng:

- `B`: số dư đã xác nhận theo các biến động có hiệu lực.
- `K`: tổng số tiền đang giữ chỗ hợp lệ cho yêu cầu hoàn hoặc phân bổ chưa hoàn tất, không giữ trùng cùng một yêu cầu.
- `A = B - K`: phần còn có thể đề xuất sử dụng tiếp trong sổ giả lập.

Khi yêu cầu hoàn hoàn tất, phải đồng thời ghi biến động giảm `B` và giải phóng phần giữ chỗ tương ứng trong cùng lần cập nhật nhất quán. Nếu vừa trừ `B` vừa giữ nguyên `K`, màn hình sẽ làm người sử dụng tưởng số dư đã bị trừ hai lần. Nếu yêu cầu thất bại, chỉ giải phóng giữ chỗ sau khi xác minh kết quả, không vừa báo lỗi vừa tự tạo thêm một lần hoàn.

Kiểm tra `A` áp dụng khi tạo hoặc tăng giữ chỗ. Khi hoàn tất một yêu cầu đã giữ chỗ, hệ thống kiểm tra và tiêu thụ đúng phần giữ chỗ của yêu cầu ấy, không so lại toàn bộ số tiền hoàn với `A` vốn đã loại phần đó ra. Khoản giữ chỗ của yêu cầu khác vẫn được bảo vệ.

## 6. Công thức đối chiếu và các bất biến

Trong bài này, quy ước các tổng **ròng sau các biến động đảo hợp lệ**:

- `T`: tổng khoản nhận đã xác nhận.
- `H`: tổng khoản hoàn đã hoàn tất.
- `P`: tổng đã phân bổ đối trừ sau khi trừ các lần giải phóng phân bổ.
- `B`: số dư tạm ứng chưa sử dụng.

```text
B = T - H - P
T = H + P + B
```

Đây là công thức của sổ vận hành giả lập, không phải một sơ đồ tài khoản kế toán. Những thông báo lặp, khoản đang chờ xác minh, yêu cầu hoàn mới duyệt và yêu cầu tạm ứng chưa thực hiện không được cộng vào `T` hoặc `H`.

Bảng viện phí có phép đối chiếu riêng:

```text
Viện phí ròng = Phần người bệnh chịu + Phần bảo hiểm chịu + Phần bên tổ chức chịu
Phần người bệnh còn chưa được đối trừ = Phần người bệnh chịu - P
```

Phép tính thứ hai chỉ áp dụng khi `P` được xác định đúng là phân bổ cho người bệnh trong cùng phiên bản đối chiếu. Một khoản thu trực tiếp ngoài sổ tạm ứng, nếu có trong hệ thống thực tế, phải được mô hình hóa và đối chiếu riêng; tình huống bài này không có khoản đó.

Các bất biến kiểm soát:

1. Không tạo hoặc tăng giữ chỗ vượt phần có thể sử dụng `A`; nghiệp vụ không giữ chỗ cũng phải kiểm tra `A` ngay khi ghi nhận tác động. Nghiệp vụ đã giữ chỗ chỉ được sử dụng đúng phần giữ chỗ của mình. Với dữ liệu đến muộn gây số dư bất thường, đưa vào hàng chờ kiểm tra và giữ dấu vết; không tạo khoản thu bù giả.
2. Tổng phân bổ và hoàn ròng truy về mỗi khoản nhận không vượt phần có hiệu lực của khoản ấy. Nếu cho phép dùng chung nguồn, vẫn phải có liên kết truy vết phân rã tới từng khoản.
3. Một sự kiện nguồn được xác nhận chỉ tạo một tác động. Xử lý lặp phải trả về kết quả cũ, không tạo khoản nhận mới.
4. Mỗi lần giải phóng phân bổ phải tham chiếu phân bổ gốc và không vượt phần còn đang phân bổ.
5. Không tự lấy tạm ứng của người bệnh để giảm phần bảo hiểm hoặc tổ chức chịu. Thay đổi bên chịu phải có căn cứ nghiệp vụ và phiên bản phân bổ mới trong mô hình.
6. Số dư bằng 0 không có nghĩa là viện phí đã chốt, mọi bên đã thanh toán, hay đợt nội trú đã kết thúc.
7. Nếu số tạm ứng lớn hơn phần người bệnh chịu, không hiển thị một “khoản nợ âm” mà không giải thích; cần chỉ rõ số tiền đang chờ phân bổ hoặc xử lý hoàn.
8. Trạng thái sổ hành chính không thay thế trạng thái chuyên môn. Công việc đối chiếu còn mở có thể được giao người phụ trách tiếp tục xử lý, không được mặc định biến thành khóa chăm sóc hoặc ra viện.

## 7. Sản phẩm mẫu: ba lần tạm ứng trong một đợt

### 7.1. Dữ kiện giả lập

- Hồ sơ `NB-MP-008`, đợt nội trú `NT-MP-008`, tiền tệ VND, số dư mở sổ bằng 0.
- Ba khoản nhận có mã nguồn độc lập và đều được xác nhận: `TU-MP-01` là 2.000.000, `TU-MP-02` là 1.500.000, `TU-MP-03` là 500.000.
- Hai khoản đầu do đại diện A nộp; khoản thứ ba do đại diện B nộp. Vai trò này chỉ mô tả nguồn, không xác lập ai chịu viện phí hoặc ai có quyền nhận hoàn.
- Phân bổ tạm lần đầu cho phần người bệnh chịu: 1.800.000, truy về `TU-MP-01`.
- Bảng viện phí cuối phiên bản `VP-MP-V2` có tổng trước điều chỉnh 4.400.000; một dịch vụ giả lập có trong bảng kê được hủy hợp lệ, giảm phí 400.000. Viện phí ròng là 4.000.000.
- Trong phiên bản V2, phần người bệnh chịu là 2.500.000; bên bảo hiểm giả lập chịu 1.000.000; tổ chức giả lập chịu 500.000. Đây là giả định đầu vào đã xác nhận cho bài toán, không phải quy tắc quyền lợi thực tế.
- Phần 400.000 được giảm nằm trong các dòng chưa được đưa vào phân bổ tạm 1.800.000. Vì vậy tình huống chính chưa cần giải phóng phân bổ cũ. Trường hợp đã phân bổ dòng bị hủy được tách ở mục 8.
- Bài toán không giả định đã nhận tiền của bên bảo hiểm hoặc tổ chức. Hai phần đó vẫn là các khoản phải theo dõi đối chiếu riêng.

### 7.2. Sổ biến động

Mỗi hàng dưới đây là một sự kiện có hiệu lực. Cột số dư được tính sau từng hàng, không phải số nhập tay.

| Thứ tự | Sự kiện giả lập | Tác động lên `B` | `B` sau sự kiện |
|---:|---|---:|---:|
| 1 | Xác nhận `TU-MP-01` | +2.000.000 | 2.000.000 |
| 2 | Xác nhận `TU-MP-02` | +1.500.000 | 3.500.000 |
| 3 | Phân bổ `PB-MP-01` từ `TU-MP-01` | -1.800.000 | 1.700.000 |
| 4 | Xác nhận `TU-MP-03` | +500.000 | 2.200.000 |
| 5 | Phân bổ bổ sung `PB-MP-02` theo V2 | -700.000 | 1.500.000 |
| 6 | Xác nhận hoàn tất `HT-MP-01` | -1.500.000 | 0 |

Giữa bước 2 và 3, cùng thông báo xác nhận của `TU-MP-02` được gửi lại. Hệ thống nhận ra khóa nguồn đã xử lý, trả về `TU-MP-02`; không thêm hàng biến động. Sau thông báo lặp, tổng nhận vẫn là 3.500.000.

Để truy nguyên tới từng nguồn, quy ước phân bổ bổ sung 700.000 gồm 200.000 còn lại của `TU-MP-01` và 500.000 từ `TU-MP-02`. Hoàn 1.500.000 gồm 1.000.000 còn lại của `TU-MP-02` và 500.000 từ `TU-MP-03`. Đây là quy ước phân bổ phục vụ bài tập, không phải thứ tự bắt buộc khi triển khai.

| Nguồn nhận | Đã xác nhận | Đã phân bổ | Đã hoàn | Còn lại |
|---|---:|---:|---:|---:|
| `TU-MP-01` | 2.000.000 | 2.000.000 | 0 | 0 |
| `TU-MP-02` | 1.500.000 | 500.000 | 1.000.000 | 0 |
| `TU-MP-03` | 500.000 | 0 | 500.000 | 0 |
| **Tổng** | **4.000.000** | **2.500.000** | **1.500.000** | **0** |

### 7.3. Các điểm phải đối chiếu riêng

```text
Sổ tạm ứng:
4.000.000 nhận = 2.500.000 đối trừ + 1.500.000 hoàn + 0 còn lại

Viện phí:
4.400.000 - 400.000 hủy hợp lệ = 4.000.000 ròng
4.000.000 ròng = 2.500.000 người bệnh + 1.000.000 bảo hiểm + 500.000 tổ chức

Phần người bệnh chưa đối trừ:
2.500.000 - 2.500.000 = 0
```

Kết luận được phép: sổ tạm ứng của tình huống cân bằng; phần người bệnh trong phiên bản V2 đã được đối trừ đủ; 1.500.000 đã được xác nhận hoàn trong mô hình. Không được kết luận rằng bên bảo hiểm và tổ chức đã thanh toán hoặc toàn bộ nghĩa vụ của mọi bên đã kết thúc.

### 7.4. Giải thích lựa chọn thiết kế

1. **Giữ nguồn theo đợt, không gom theo người nộp:** Hai đại diện cùng nộp cho `NT-MP-008` nhưng ba mã nhận phải tồn tại riêng. Cách này cho phép đối chiếu 4.000.000 về từng nguồn, không suy ra quyền nhận hoàn từ người đã nộp.
2. **Tách trách nhiệm chi trả khỏi tiền nhận:** Bảng V2 xác định người bệnh chịu 2.500.000, bảo hiểm 1.000.000 và tổ chức 500.000. Sổ tạm ứng chỉ chứng minh tiền nhận và cách sử dụng của nó; nhờ vậy không báo nhầm hai bên còn lại đã thanh toán khi chưa có dữ liệu nhận tiền.
3. **Tách giữ chỗ khỏi hoàn tất:** Trước bước 6, giữ chỗ bảo vệ 1.500.000 khỏi yêu cầu cạnh tranh mà chưa làm giảm `B`. Khi hoàn tất, giảm `B` và giải phóng đúng giữ chỗ cùng một lần cập nhật để tránh trừ hai lần hoặc dùng quá số dư.
4. **Giữ phiên bản và khóa nguồn:** Thông báo `TU-MP-02` lặp phải quay về bản ghi cũ, còn hủy phí phải chỉ ra phiên bản V2. Nhờ đó có thể phát lại dữ liệu và giải thích chênh lệch mà không tạo khoản nhận giả hoặc viết đè lịch sử.

### 7.5. Điều kiện nghiệm thu tình huống

- Tra cứu `NT-MP-008` thấy đủ ba khoản nhận, hai phân bổ và một hồ sơ hoàn, kèm các dòng nguồn của phân bổ và hoàn.
- Phát lại thông báo `TU-MP-02` không làm thay đổi số dư hay tạo chứng từ xác nhận thứ hai.
- Trước khi hoàn tất `HT-MP-01`, nếu đang giữ chỗ 1.500.000 thì `B = 1.500.000`, `K = 1.500.000`, `A = 0`.
- Sau khi hoàn tất, `B = 0`, `K = 0`, `A = 0`; không trừ thêm lần nữa khi thông báo hoàn đến lặp.
- Người dùng có quyền xem chi tiết có thể giải thích từng số từ bản ghi gốc và phiên bản bảng viện phí, không cần sửa trực tiếp trường tổng.
- Mọi thay đổi hành chính không tự làm thay đổi trạng thái chăm sóc, chỉ định hoặc kết quả.

Bảng kiểm thử chấp nhận bổ sung cho chính sản phẩm mẫu:

| Mã | Given — Có sẵn | When — Khi | Then — Kết quả cần quan sát |
|---|---|---|---|
| AC-01 | `TU-MP-02` đã xác nhận và khóa nguồn đã xử lý | Nhận lại đúng thông báo nguồn giữa bước 2 và 3 | Trả mã khoản cũ; `T = B = 3.500.000`, không thêm biến động nhận |
| AC-02 | Sau bước 5: `B = K = 1.500.000`, `A = 0` | Nhận xác nhận hoàn tất hợp lệ cho `HT-MP-01` | Tiêu thụ giữ chỗ của chính yêu cầu, ghi hoàn một lần; `B = K = A = 0`; không từ chối chỉ vì `A` trước hoàn bằng 0 |
| AC-03 | `HT-MP-01` đã hoàn tất ở bước 6 | Nhận lại xác nhận hoàn có cùng định danh | Không thêm biến động; `H = 1.500.000`, `B = 0`; trả hồ sơ hoàn cũ |
| AC-04 | Dòng hủy 400.000 không nằm trong phân bổ tạm 1.800.000 | Ghi nhận phiên bản viện phí V2 | Không tự giải phóng 400.000 từ `PB-MP-01`; chỉ bổ sung phân bổ 700.000 để đạt `P = 2.500.000` |
| AC-05 | Sổ tạm ứng đã cân nhưng chưa có dữ liệu nhận tiền bảo hiểm/tổ chức | Xem báo cáo kết thúc đối chiếu | Hiển thị hai phần chịu phí 1.000.000 và 500.000 riêng; không kết luận đã nhận hoặc thay đổi trạng thái chăm sóc/ra viện |

Nếu dòng bị hủy đã nằm trong phân bổ, không áp dụng AC-04: chuyển sang nhánh 8.3 để giải phóng đúng phân bổ gốc trước khi xét hoàn. Đây là nhánh ngoại lệ có liên kết nguồn, không phải một khoản nhận mới.

## 8. Các nhánh ngoại lệ phải thiết kế từ đầu

### 8.1. Ghi sai số tiền sau xác nhận

Ví dụ độc lập với tình huống chính: nguồn giả lập chứng minh đã nhận 600.000 nhưng người dùng xác nhận nhầm 800.000. Không sửa số trên chứng từ gốc thành 600.000 rồi bỏ lịch sử.

Quy trình sửa cần thể hiện rõ: phát hiện sai → tạm dừng việc sử dụng phần bị tranh chấp trong sổ → kiểm tra nguồn → phê duyệt điều chỉnh theo quyền → tạo biến động đảo khoản 800.000 và bản ghi thay thế 600.000 có liên kết → tính lại số dư và xuất lịch sử đối chiếu.

Nếu khoản sai đã được phân bổ hoặc hoàn, phải xử lý các phụ thuộc trước hoặc trong một gói điều chỉnh nhất quán. Không đảo khoản nguồn theo cách làm các phân bổ còn hiệu lực trở thành không có nguồn. Nếu số tiền thực nhận chưa xác định được, giữ trạng thái ngoại lệ, không tự chọn một con số để làm sổ cân.

### 8.2. Ghi sai đợt nội trú

Khi cùng một người có hai đợt, nhân viên có thể chọn nhầm đợt đang hiển thị. Cần hiển thị mã đợt, mốc tiếp nhận và trạng thái hành chính đủ để phân biệt, thay vì chỉ hiện tên người bệnh.

Với khoản đã xác nhận, điều chỉnh phải liên kết nguồn, đích, người yêu cầu, người kiểm tra và lý do. Bảo đảm không có thời điểm một khoản cùng có hiệu lực ở cả hai sổ. Không dùng thao tác đổi `episodeId` trực tiếp mà không có lịch sử. Nếu phạm vi được giao chưa có nghiệp vụ chuyển, chuyển hàng chờ xử lý ngoại lệ thay vì tự thiết kế một giao dịch thật.

### 8.3. Hủy dịch vụ đã được thu tiền hoặc đã đối trừ

Hủy chỉ định, hủy dòng phí và hoàn tiền là các việc khác nhau. Phải xác định phần nào được hủy hợp lệ và phiên bản viện phí mới trước khi kết luận số tiền phải hoàn.

Ví dụ độc lập: một dòng phí người bệnh chịu 300.000 đã được phân bổ từ tạm ứng. Sau phê duyệt hủy phí:

1. Giữ tham chiếu chỉ định và dòng phí gốc; tạo điều chỉnh giảm 300.000 trong phiên bản bảng viện phí mới.
2. Giải phóng 300.000 của phân bổ liên quan: `P` giảm 300.000, `B` tăng 300.000. `T` không thay đổi vì không có lần nhận mới.
3. Xác định số dư cần tiếp tục phân bổ hay xử lý hoàn theo quy trình. Không tự hoàn chỉ vì đã hủy chỉ định.
4. Nếu hoàn tất hoàn 300.000, `H` tăng 300.000 và `B` giảm 300.000. Bản ghi hoàn phải truy được tới khoản nhận và sự kiện hủy phí.

Không vừa giảm một khoản nhận vừa tạo hoàn cùng số tiền cho một nghiệp vụ hoàn thông thường; làm vậy sẽ giảm nguồn hai lần.

### 8.4. Thay đổi kết quả hoặc phần từng bên chịu

Kết quả có thể có bản đính chính và liên kết phiên bản. Việc đính chính không mặc nhiên tạo phí mới, hủy phí hay chuyển phần bảo hiểm sang người bệnh. Nếu có ảnh hưởng hành chính đã được xác nhận, phải có yêu cầu điều chỉnh viện phí riêng, lý do, thẩm quyền và phiên bản đối chiếu mới.

Khi phần người bệnh chịu giảm mà `P` đang lớn hơn phần mới, hệ thống phải phát hiện số phân bổ thừa, giải phóng hoặc phân bổ lại theo quy trình trước khi xử lý hoàn. Giữ được bảng so sánh các phần chịu phí trước và sau; không ghi đè phiên bản cũ.

### 8.5. Hai nhân viên cùng sử dụng một số dư

Hai nhân viên cùng đọc `A = 500.000` rồi mỗi người đề nghị hoàn 400.000 sẽ gây vượt số dư nếu chỉ kiểm tra trên màn hình.

Hệ thống phải kiểm tra lại phiên bản sổ và số có thể dùng tại thời điểm xác nhận giữ chỗ/cập nhật. Một yêu cầu thành công làm yêu cầu còn lại phải đọc số mới. Ghi rõ “số dư đã thay đổi, cần kiểm tra lại”, không âm thầm chia nhỏ tiền hoặc tự chọn một nguồn khác.

### 8.6. Thông báo đến muộn, lặp hoặc chưa rõ kết quả

Không coi lỗi phản hồi là bằng chứng nghiệp vụ thất bại. Ví dụ màn hình hết thời gian chờ sau khi bấm xác nhận: tra lại theo mã yêu cầu hoặc khóa nguồn trước khi tạo bản ghi khác. Nếu kết quả chưa rõ, hiển thị trạng thái chờ kiểm tra; không cho người dùng bấm lặp để tạo thêm tác động.

Báo cáo tại thời điểm chốt cần ghi mốc dữ liệu và bản ghi bổ sung đến muộn. Bản báo cáo cũ vẫn có giá trị giải thích tại thời điểm đã chốt; bản mới phải chỉ ra phần thay đổi thay vì sửa âm thầm.

## 9. Phân quyền và màn hình vận hành

### 9.1. Quyền tối thiểu theo nhiệm vụ

| Vai trò giả lập | Có thể làm trong phạm vi được giao | Không mặc định được làm |
|---|---|---|
| Nhân viên tiếp nhận | Xác định đúng hồ sơ, đợt; xem trạng thái hành chính cần thiết | Xem toàn bộ nguồn tiền hoặc tự xác nhận hoàn |
| Nhân viên ghi nhận tạm ứng | Tạo khoản chờ, kiểm tra nguồn, xác nhận theo quyền | Xóa lịch sử hoặc tự duyệt mọi điều chỉnh của mình |
| Người kiểm soát/đối chiếu | Kiểm tra chênh lệch, duyệt điều chỉnh theo phân quyền | Thay đổi chỉ định hoặc nội dung kết quả |
| Người xử lý hoàn | Thực hiện phần việc được phân công sau khi kiểm tra quyền và phê duyệt | Suy ra người nhận hoàn từ họ tên người nộp |
| Nhân sự chăm sóc | Xem thông tin hành chính thật sự cần cho phối hợp theo quyền | Xem chi tiết nguồn tiền không liên quan nhiệm vụ hoặc dùng trạng thái tạm ứng để quyết định chăm sóc |
| Người bệnh/đại diện được xác thực | Xem chứng từ, lịch sử thuộc phạm vi được cho phép | Xem dữ liệu của đợt khác, người khác hoặc của đại diện khác ngoài quyền đã xác định |

Mọi lần mở chứng từ nhạy cảm, sửa liên kết, đảo tác động và duyệt hoàn cần có dấu vết phù hợp với quy trình của cơ sở. Không đưa dữ liệu tài chính chi tiết vào màn hình công khai, bảng gọi tên hoặc thông báo nhóm không được phép.

### 9.2. Màn hình tổng quan cần hiển thị tách bạch

Một màn hình theo đợt nên có:

- Mã hồ sơ và mã đợt đang xem; không cho tổng của các đợt khác trộn vào.
- Tổng nhận đã xác nhận `T`; tổng đang chờ xác minh đặt riêng và ghi rõ chưa tính vào số dư.
- Tổng đã phân bổ `P`; tổng hoàn đã hoàn tất `H`; số dư `B`; giữ chỗ `K`; phần còn có thể dùng `A`.
- Phiên bản bảng viện phí và phần từng bên chịu; trạng thái đối chiếu với từng bên.
- Danh sách từng lần nhận, các nguồn phân bổ/hoàn, bản ghi bị đảo và bản thay thế.
- Mốc cập nhật, dấu hiệu còn ngoại lệ, người phụ trách xử lý tiếp.

Không có nút “sửa tổng tạm ứng” không cần lý do. Các tổng phải dẫn được đến danh sách bản ghi tạo nên chúng. Trạng thái kết thúc chăm sóc và trạng thái hoàn tất đối chiếu hành chính phải được hiển thị như hai trục riêng.

## 10. Báo cáo và đối chiếu theo ca làm việc

Báo cáo vận hành giả lập có thể tổng hợp theo đợt hoặc theo khoảng thời gian, nhưng phải công bố rõ phạm vi:

- Báo cáo **biến động trong kỳ** chứa những sự kiện có hiệu lực trong kỳ; không được hiểu là số dư cuối của mọi đợt.
- Báo cáo **số dư tại mốc chốt** có số dư đầu, biến động tăng, biến động giảm và số dư cuối, kèm danh sách khoản chờ riêng.
- Báo cáo **ngoại lệ** chứa khoản chưa xác minh, nguồn nghi trùng, yêu cầu hoàn chưa rõ kết quả, điều chỉnh chờ duyệt và liên kết đợt cần kiểm tra.

Với cùng phạm vi đợt và cùng mốc dữ liệu:

```text
Số dư cuối = Số dư đầu + Nhận ròng trong kỳ
             - Hoàn ròng trong kỳ - Phân bổ ròng tăng thêm trong kỳ
```

Trong công thức này, giải phóng phân bổ làm “phân bổ ròng tăng thêm” giảm; không đếm nó đồng thời là khoản nhận mới. Không cộng toàn bộ các tổng lũy kế ngày hôm nay với lũy kế ngày hôm qua để ra tổng mới.

Bàn giao ca nên chỉ rõ số liệu đã chốt, các bản ghi chưa kết luận và ai tiếp tục xử lý. Nếu có chênh lệch, ghi nhận chênh lệch thật và tạo việc đối chiếu; không sửa số cho khớp bằng một khoản tạm ứng giả.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa trong mô hình |
|---|---|---|
| Chỉ lưu một tổng theo người bệnh | Trộn nhiều đợt, không truy nguyên được | Lưu từng khoản theo đợt và tính tổng từ biến động |
| Cộng khoản đang chờ vào tiền đã nhận | Hiển thị số dư chưa có căn cứ | Tách số chờ và số đã xác nhận |
| Cộng lại khi nhận thông báo lặp | Tăng tạm ứng giả | Khóa nguồn chống lặp và trả kết quả cũ |
| Coi phân bổ là một lần thu | Đếm tiền hai lần | Tách dòng tiền nhận với việc sử dụng số dư |
| Coi toàn bộ viện phí là người bệnh chịu | Làm sai đối chiếu giữa các bên | Dùng phần trách nhiệm theo phiên bản được xác nhận |
| Trừ số dư ngay khi duyệt hoàn | Không phân biệt phê duyệt với hoàn tất | Giữ chỗ riêng; chỉ giảm số dư ở sự kiện hoàn tất |
| Sửa đè chứng từ hoặc xóa dòng sai | Không tái dựng được lịch sử | Liên kết đảo tác động, thay thế và lý do |
| Tự hoàn khi có hủy chỉ định | Hoàn sai phí hoặc sai người nhận | Kiểm tra điều chỉnh phí, nguồn và thẩm quyền |
| Đồng nhất đóng sổ với ra viện | Lẫn việc hành chính với chăm sóc | Quản lý hai trạng thái và hai trách nhiệm độc lập |

## Bài thực hành

Các bài dưới đây độc lập, không cộng gộp với tình huống `NT-MP-008`.

### Bài 1: Tách khoản chờ và thông báo lặp

Đợt `NT-BT-01` có số dư đầu 0. Khoản A đã xác nhận 1.200.000; khoản B 800.000 đang chờ xác minh; thông báo nguồn của A được gửi lại một lần; khoản C đã xác nhận 300.000. Chưa có phân bổ hay hoàn.

Hãy tính `T`, `B`, tổng chờ xác minh và số khoản nhận đã xác nhận độc lập. Nêu thông tin cần giữ để không nhầm thông báo lặp với một lần nộp mới.

### Bài 2: Giải phóng phân bổ sau giảm phí

Đợt `NT-BT-02` đã nhận 2.000.000 và phân bổ 1.600.000 cho người bệnh. Một điều chỉnh phí hợp lệ làm phần người bệnh phải chịu còn 1.300.000. Không có khoản của bên khác hay khoản thu trực tiếp ngoài sổ. Cơ sở giả lập giải phóng phần phân bổ thừa, rồi hoàn tất hoàn toàn bộ số dư chưa dùng.

Hãy tính `P`, `B` sau giải phóng; số hoàn; `B` sau hoàn; nêu các liên kết cần có để truy nguyên sự thay đổi.

### Bài 3: Hai yêu cầu đồng thời

Đợt `NT-BT-03` có `B = 700.000`, `K = 0`. Hai nhân viên cùng đề nghị giữ chỗ hoàn 500.000 và 400.000. Giả sử yêu cầu 500.000 được xác nhận giữ chỗ trước.

Sau yêu cầu đầu, `A` bằng bao nhiêu? Yêu cầu sau có thể được giữ chỗ nguyên số tiền không? Nếu khoản 500.000 hoàn tất, `B`, `K`, `A` sẽ là bao nhiêu, khi yêu cầu sau chưa được chấp nhận?

### Bài 4: Thiết kế đầu ra đối chiếu và kiểm thử quyền

Một đợt có viện phí ròng 3.000.000; người bệnh chịu 1.000.000, bảo hiểm giả lập chịu 2.000.000. Tạm ứng đã nhận 1.500.000, đã phân bổ 1.000.000 và hoàn tất hoàn 500.000. Không có dữ liệu nhận tiền bảo hiểm.

Có thể kết luận “mọi bên đã thanh toán đủ” không? Có thể dùng sổ tạm ứng này để tự xác nhận tình trạng ra viện không? Giải thích ngắn gọn.

Thiết kế thêm một thẻ tổng quan gồm số dư sổ, phần từng bên chịu, dữ liệu nhận tiền còn thiếu và trạng thái chăm sóc tách riêng. Viết hai tiêu chí Given–When–Then: một tiêu chí ngăn kết luận sai về thanh toán bảo hiểm, một tiêu chí kiểm tra nhân viên tiếp nhận không được xem chứng từ nguồn hoặc tự xác nhận hoàn khi không có quyền. Không tự tạo dữ kiện nhận tiền hoặc trạng thái ra viện để lấp chỗ trống.

### Đáp án tự đối chiếu

<details>
<summary>Mở sau khi tự làm bài</summary>

**Bài 1:** `T = B = 1.500.000`, tổng chờ 800.000; có hai khoản nhận đã xác nhận độc lập là A và C. Thông báo lặp của A không tạo khoản nhận thứ ba. Cần khóa nguồn theo phạm vi xác định, mã khoản nhận đã xử lý, trạng thái và lịch sử tiếp nhận thông báo. Không chống trùng chỉ bằng số tiền.

**Bài 2:** Giải phóng 300.000, nên `P = 1.300.000` và `B = 700.000`. Hoàn tất hoàn 700.000 đưa `B` về 0. Kiểm tra `2.000.000 = 1.300.000 + 700.000 + 0`. Cần liên kết phiên bản phí cũ/mới, dòng giảm phí, phân bổ gốc, sự kiện giải phóng, khoản nhận nguồn và hồ sơ hoàn. Không đổi `T` khi chỉ giải phóng phân bổ.

**Bài 3:** Sau giữ chỗ đầu, `B = 700.000`, `K = 500.000`, `A = 200.000`. Yêu cầu 400.000 không đủ số có thể dùng để giữ chỗ nguyên khoản; cần thông báo số dư đã thay đổi và xử lý theo quy trình, không tự sửa số tiền. Sau hoàn tất 500.000 và giải phóng đúng giữ chỗ đó: `B = 200.000`, `K = 0`, `A = 200.000`.

**Bài 4:** Không. Sổ tạm ứng cân bằng vì `1.500.000 = 1.000.000 + 500.000 + 0`, phần người bệnh đã được đối trừ đủ. Chưa có căn cứ về việc nhận 2.000.000 từ bảo hiểm. Trạng thái ra viện/chăm sóc được quản lý theo luồng riêng, không được suy ra hoặc quyết định từ số dư tạm ứng.

Thẻ tổng quan gợi ý: `T = 1.500.000`, `P = 1.000.000`, `H = 500.000`, `B = 0`; người bệnh chịu 1.000.000 đã đối trừ đủ; bảo hiểm chịu 2.000.000 nhưng chưa có dữ liệu xác nhận đã nhận; trạng thái chăm sóc lấy từ luồng được phân quyền, không suy ra từ sổ. Đề không cho dữ liệu giữ chỗ nên không tự hiển thị `K` hoặc `A` như đã xác minh. AC thứ nhất: **Given** chỉ có dữ kiện trên, **When** người đối chiếu mở thẻ, **Then** không xuất hiện nhãn “mọi bên đã thanh toán đủ” và chỉ rõ dữ liệu nhận tiền bảo hiểm còn thiếu. AC thứ hai: **Given** tài khoản tiếp nhận chỉ có quyền xem trạng thái hành chính, **When** tài khoản yêu cầu mở chứng từ nguồn hoặc xác nhận hoàn, **Then** hệ thống từ chối đúng phạm vi quyền và ghi dấu vết, không làm đổi `T`, `H`, `P`, `B`. Hai kiểm thử bảo vệ tính trung thực của số liệu và giới hạn quyền riêng biệt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `patientId` không đủ để làm khóa phạm vi sổ khi người bệnh có nhiều đợt nội trú?
2. Người đại diện từng nộp một khoản có mặc nhiên là bên chịu phí và người được nhận hoàn không? Cần phân biệt những gì?
3. Một khoản hoàn đã được duyệt và giữ chỗ nhưng chưa hoàn tất ảnh hưởng thế nào đến `B`, `K`, `A`?
4. Vì sao giải phóng phân bổ làm tăng số dư nhưng không làm tăng tổng nhận `T`?
5. Hai khoản nộp cùng số tiền trong một ngày có chắc là trùng không? Ngược lại, hai bản ghi tiếp nhận thông báo có chắc là hai khoản nhận không?
6. Khi đính chính một kết quả dịch vụ có phiên bản, sổ tạm ứng có được tự phát sinh phí hoặc hoàn không? Vì sao?
7. Nếu bản ghi đến muộn làm đối chiếu tại mốc chốt phát sinh chênh lệch, cần giữ những gì thay vì sửa âm thầm báo cáo cũ?

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. **Không đủ vì một hồ sơ có thể gắn nhiều đợt.** Phạm vi chính phải có `episodeId` cùng đơn vị tiền và mốc đối chiếu; nếu chỉ nhóm theo `patientId`, khoản nhận của đợt A có thể bị dùng sai cho đợt B. Sau gộp hồ sơ trùng vẫn giữ định danh đợt và nguồn khoản nhận, không nhân đôi tiền.
2. **Không mặc nhiên.** Người nộp mô tả nguồn nhận; bên chịu phí là trách nhiệm theo phiên bản phân bổ; người nhận hoàn phải được kiểm tra theo hồ sơ và thẩm quyền riêng. Gộp ba vai trò sẽ khiến đối chiếu trách nhiệm hoặc phạm vi hoàn sai.
3. **`B` chưa giảm; `K` tăng theo giữ chỗ và `A = B - K` giảm.** Khi hoàn tất, giảm `B` và giải phóng đúng `K` của yêu cầu trong cùng lần cập nhật. Vì đã giữ chỗ, bước hoàn tất tiêu thụ phần của mình chứ không yêu cầu `A` phải đủ lần nữa.
4. **Đó là đảo việc sử dụng nguồn đã nhận, không phải nhận nguồn mới.** Sự kiện liên kết làm `P` giảm và `B` tăng cùng số tiền; `T` giữ nguyên để bất biến `T = H + P + B` vẫn giải thích được.
5. **Không cho cả hai suy luận.** Hai lần nộp thật có thể cùng số tiền nhưng khác mã nguồn; một sự kiện nguồn có thể được gửi lại nhiều lần. Cần khóa nguồn theo phạm vi đã thống nhất và tham chiếu khoản nhận đã xử lý, không chống trùng chỉ bằng ngày/số tiền hoặc đếm số lần nhận thông báo.
6. **Không tự phát sinh.** Bản đính chính phải giữ phiên bản và lý do riêng; chỉ điều chỉnh tài chính khi có căn cứ hành chính, phê duyệt và phiên bản viện phí liên quan. Một thay đổi nội dung kết quả không tự chứng minh cần thu, giảm phí hay hoàn.
7. **Giữ báo cáo cũ, mốc dữ liệu và lịch sử bản ghi bổ sung.** Phân biệt `effectiveAt` với `recordedAt`, lập bản đối chiếu mới nêu chênh lệch, lý do và người tiếp tục xử lý. Không tạo khoản nhận bù giả hoặc sửa lùi để làm mất dấu dữ liệu đến muộn.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi khoản nhận gắn đúng `episodeId`, `patientId`, đơn vị tiền và tham chiếu nguồn; không tự bù chéo giữa các đợt.
- [ ] Tính lại được `T = H + P + B` từ các biến động có hiệu lực, không từ trường tổng sửa tay.
- [ ] Khoản chờ xác minh và yêu cầu tạm ứng chưa thực hiện không được cộng vào `T`; duyệt hoàn chưa cộng vào `H`.
- [ ] Phát lại cùng thông báo nhận hoặc hoàn chỉ trả bản ghi cũ, không tạo thêm tác động số dư.
- [ ] Đối chiếu được tổng phân bổ, hoàn và số dư còn lại tới từng khoản nhận, không nguồn nào bị sử dụng vượt mức.
- [ ] Kiểm thử hai yêu cầu cạnh tranh trên cùng phiên bản sổ; yêu cầu vượt `A` bị yêu cầu đọc lại, không tự giảm số tiền.
- [ ] Hoàn tất yêu cầu đã giữ chỗ đồng thời giảm `B` và giải phóng `K` tương ứng, không từ chối sai vì `A` đã trừ giữ chỗ.
- [ ] Hủy phí đã đối trừ có phiên bản phí mới, liên kết phân bổ gốc và sự kiện giải phóng; không tự hoàn khi chỉ hủy chỉ định.
- [ ] Điều chỉnh sai số tiền/sai đợt và đính chính kết quả giữ bản gốc, lý do, người kiểm tra và quan hệ phiên bản; không sửa đè lịch sử.
- [ ] Phần người bệnh, bảo hiểm và tổ chức chịu cộng đúng viện phí ròng; trách nhiệm chịu phí không được hiển thị thành xác nhận đã nhận tiền.
- [ ] Quyền xem chứng từ, xác nhận, duyệt điều chỉnh và hoàn được kiểm thử cả nhánh từ chối; không dùng thông tin cá nhân hoặc giao dịch thật.
- [ ] Báo cáo có phạm vi, mốc dữ liệu, khoản ngoại lệ và người tiếp tục xử lý; trạng thái chăm sóc/ra viện không bị suy ra hay khóa bởi sổ tạm ứng.

## Tóm tắt sử dụng khi phân tích yêu cầu

Theo dõi nhiều lần tạm ứng cần giữ được **một đợt nội trú, nhiều khoản nguồn, nhiều biến động và một lịch sử giải thích được**. Tách yêu cầu khỏi khoản nhận đã xác nhận; tách phân bổ khỏi thu tiền; tách người nộp khỏi bên chịu viện phí; tách phê duyệt hoàn khỏi hoàn tất hoàn.

Khi bàn giao yêu cầu cho đội triển khai, cần chốt tối thiểu:

- Định nghĩa đợt và cách liên kết đúng hồ sơ, không bù chéo tự động.
- Thời điểm có hiệu lực của khoản nhận, phân bổ, giải phóng và hoàn.
- Khóa chống lặp, kiểm soát đồng thời và cách xử lý kết quả chưa rõ.
- Công thức số dư, cách giữ chỗ và đối chiếu theo nguồn.
- Phiên bản viện phí, phần từng bên chịu và đường đi của điều chỉnh.
- Quyền xem, xác nhận, kiểm tra, điều chỉnh và hoàn; dấu vết trách nhiệm.
- Cách bàn giao ngoại lệ mà không tạo số liệu giả và không dùng tạm ứng làm điều kiện quyết định chăm sóc.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng làm điểm đối chiếu mô hình dữ liệu, không xác lập quy trình thu/hoàn, quyền lợi bảo hiểm hoặc yêu cầu pháp lý tại một cơ sở cụ thể. Bài dùng bản FHIR R4 cố định; các mã và công thức sổ giả lập ở trên là thiết kế học tập, không phải bộ trường bắt buộc hay triển khai FHIR đã được chứng nhận.

1. [HL7 FHIR R4 — Account: Scope, Boundaries and Background](https://hl7.org/fhir/R4/account.html). Tra cứu phạm vi tài khoản, các bên chịu trách nhiệm và liên kết khoản tính phí; trang nêu phép tính số dư và phân bổ trách nhiệm được xử lý trong hệ thống lập viện phí, không phải sổ tạm ứng hoàn chỉnh có sẵn trong `Account`.
2. [HL7 FHIR R4 — PaymentReconciliation: Scope and Boundaries](https://hl7.org/fhir/R4/paymentreconciliation.html). Tra cứu đối chiếu khoản thanh toán với các mục liên quan và phân biệt phản hồi xét duyệt của bên chi trả với bằng chứng đã thanh toán; không ánh xạ máy móc tài nguyên thanh toán gộp này thành từng lần tạm ứng người bệnh.
3. [HL7 FHIR R4 — AuditEvent: Background and Context](https://hl7.org/fhir/R4/auditevent.html). Tra cứu ghi nhận sự kiện truy cập và thao tác để rà soát sử dụng dữ liệu; nhật ký có thể chứa nhiều bản ghi từ các tác nhân khác nhau, không được đếm chúng như nhiều khoản nhận tiền.
4. [HL7 FHIR R4 — Provenance: Scope and Boundaries](https://hl7.org/fhir/R4/provenance.html). Tra cứu nguồn gốc, tác nhân và tham chiếu phiên bản của dữ liệu được tạo hoặc sửa; hỗ trợ mô hình truy vết bản điều chỉnh thay vì ghi đè chứng từ cũ.
