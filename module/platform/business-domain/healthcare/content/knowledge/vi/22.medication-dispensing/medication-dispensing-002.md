# Phân biệt giữ tồn, chuẩn bị thuốc, xác nhận xuất và bàn giao

> **Trọng tâm nghiệp vụ:** Bốn mốc có thể cùng gắn với một yêu cầu cấp phát nhưng không có cùng ý nghĩa: giữ tồn là một cam kết phân bổ; chuẩn bị là một thông tin tiến độ; xác nhận xuất là một sự kiện ghi sổ; bàn giao là một bằng chứng hoàn tất trách nhiệm. Một nhãn “đã xong” không thay thế được bốn loại bằng chứng này.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. **Phân biệt** bốn loại bằng chứng giữ tồn, tiến độ nguồn, xuất ghi sổ và bàn giao; chỉ rõ mốc nào thay đổi H, R và A.
2. **Tính toán** sổ trừu tượng sau các sự kiện từng phần và kiểm chứng bất biến lượng giữ không bị mất hoặc đếm lặp.
3. **Đặc tả** liên kết dòng yêu cầu, phiên bản nguồn, chứng từ sổ và bằng chứng trách nhiệm trong một hồ sơ đối chiếu.
4. **Xử lý** trên mô hình dữ liệu các thông điệp gửi lặp, đến muộn, hủy phần còn mở và xung đột phiên bản mà không ghi đè lịch sử.
5. **Đối chiếu** nghĩa vụ từng bên, khoản đã thu, khoản cần hoàn và quyền truy cập độc lập với trạng thái tồn.

## 1. Phạm vi và câu hỏi cần trả lời

Bài học thuộc mảng **Cấp phát thuốc** của BUSINESS_DOMAIN_HEALTHCARE, tập trung vào phân tích dữ liệu, trạng thái, đối chiếu và trách nhiệm vận hành trong cơ sở y tế. Không trình bày lại kỹ thuật BA cơ bản đã có ở BUSINESS_ANALYSIS.

Cụm từ “chuẩn bị thuốc” trong tên bài **chỉ được sử dụng như một nhãn tiến độ do hệ thống nguồn báo về**. Các hoạt động vật lý phía sau nhãn đó được coi là hộp đen, nằm ngoài bài học. Tương tự, bài chỉ tiếp nhận báo cáo sự kiện xuất hoặc bàn giao đã xảy ra từ nguồn có thẩm quyền, không hướng dẫn thực hiện chúng.

Toàn bộ mã và số liệu dưới đây là giả lập:

- `ITEM-X` là mã đối tượng sổ kho trừu tượng, không phải tên thuốc.
- `đv-sổ` là đơn vị đếm trong bài toán kế toán tồn kho, không có nghĩa là viên, lọ, liều hay đơn vị sử dụng.
- Các khoản tiền là phân bổ tài chính học tập, không phải giá thuốc, quyền lợi bảo hiểm hoặc hướng dẫn pháp lý.
- Không có hướng dẫn lựa chọn, pha chế, đóng gói, cấp dùng, sử dụng hay tìm mua thuốc; không có chỉ dẫn chẩn đoán hoặc điều trị.

Câu hỏi xuyên suốt là: hệ thống đang ghi nhận một cam kết, một báo cáo tiến độ, một biến động sổ hay một bằng chứng trách nhiệm? Mỗi câu trả lời cần chứng từ riêng, không suy diễn từ nhãn của mốc khác.

## 2. Đặt đúng đối tượng trước khi đặt trạng thái

Trong bài, chuỗi liên kết dữ liệu được quy ước như sau:

| Đối tượng | Vai trò trong mô hình | Không được đánh đồng với |
|---|---|---|
| Hồ sơ người bệnh | Định danh và ánh xạ định danh của người được phục vụ | Lịch hẹn hay từng yêu cầu cấp phát |
| Lịch hẹn | Cam kết khung thời gian tiếp nhận | Bằng chứng có lượt khám hoặc có phát sinh xuất |
| Lượt khám | Ngữ cảnh vận hành của một lần phục vụ | Một dòng chỉ định hoặc một kết quả |
| Chỉ định/yêu cầu nguồn | Nguồn liên kết của yêu cầu nghiệp vụ, có phiên bản | Quyền tự động thay đổi tồn hay số tiền đã thu |
| Kết quả | Một tài liệu/thông tin riêng có phiên bản và lịch sử hiệu chỉnh | Chứng từ xuất hoặc bằng chứng bàn giao |
| Yêu cầu cấp phát | Hồ sơ điều phối nghiệp vụ của bài học | Đơn vị tồn kho hay chứng từ thu tiền |
| Dòng yêu cầu | Phạm vi theo dõi một mã sổ và một lượng trừu tượng | Toàn bộ yêu cầu có thể gồm nhiều dòng |
| Chứng từ/báo cáo sự kiện | Bằng chứng của một sự kiện cụ thể | Trạng thái tổng hợp có thể tính lại |

Một yêu cầu phải có mã riêng. Không dùng khóa `patientId + ngày` làm định danh duy nhất cho yêu cầu, vì cùng người có thể có nhiều ngữ cảnh nghiệp vụ độc lập.

Ví dụ liên kết giả lập:

```text
patientRef:       PAT-017
identityVersion:  3
appointmentRef:   APT-041
encounterRef:     ENC-028
sourceOrderRef:   ORD-009
sourceVersion:    2
dispenseRef:      DSP-006
lineRef:          LINE-01
itemRef:          ITEM-X
stockScope:       SCOPE-A
```

Các mã giúp truy vết quan hệ, không cho phép một nhóm người dùng đọc mọi nội dung hồ sơ liên quan. Một màn hình đối chiếu tồn có thể chỉ cần mã tham chiếu đã che và trạng thái hợp lệ, không cần nội dung kết quả.

## 3. Bốn mốc khác nhau ở đâu?

| Mốc nghiệp vụ | Khẳng định được điều gì trong mô hình? | Bằng chứng cần lưu | Ảnh hưởng tồn được quy ước | Không khẳng định |
|---|---|---|---|---|
| **Giữ tồn** | Một lượng khả dụng đã được phân bổ cho một dòng yêu cầu | Mã giữ, dòng yêu cầu, phạm vi tồn, lượng giữ, thời hạn, phiên bản tồn | Tăng lượng đang giữ; giảm khả dụng; chưa giảm tồn ghi sổ | Hoạt động vật lý đã xảy ra, đã xuất hoặc đã bàn giao |
| **Chuẩn bị được báo cáo** | Nguồn được phép đã báo một mốc tiến độ đối với đúng dòng và đúng phiên bản | Mã báo cáo, nguồn, phiên bản tham chiếu, thời điểm nguồn ghi nhận và thời điểm hệ thống nhận | Không tự đổi tồn, lượng giữ hay tiền | Có thể tự ghi xuất, đã bàn giao hoặc được phép bỏ qua ngoại lệ |
| **Xác nhận xuất ghi sổ** | Một sự kiện xuất hợp lệ đã được chấp nhận vào sổ trong phạm vi đối chiếu | Mã sự kiện, tham chiếu nguồn, dòng yêu cầu, lượng ghi sổ, lượng giữ được tiêu thụ, phiên bản sổ | Giảm tồn ghi sổ và giảm lượng giữ tương ứng trong cùng giao dịch | Bên nhận đã xác nhận trách nhiệm hoặc mọi khoản tiền đã tất toán |
| **Bàn giao được báo cáo** | Có bằng chứng từ nguồn được phép về việc chuyển trách nhiệm đối với phần được nêu | Mã báo cáo, liên kết sự kiện xuất, phạm vi lượng, các vai trò xác nhận, thời điểm, trạng thái tranh chấp | Không giảm tồn thêm lần nữa | Chứng từ tài chính đã đóng hoặc báo cáo không thể bị đính chính |

Đây là các quy tắc của **mô hình giả lập**, không phải tuyên bố rằng mọi cơ sở sử dụng cùng thuật ngữ hay cùng thời điểm ghi nhận.

Điểm dễ nhầm nhất: “chuẩn bị đã hoàn tất” là **dữ kiện tiến độ**, còn “đã xuất ghi sổ” là **sự kiện kế toán tồn**. Nếu một báo cáo tiến độ vừa giảm khả dụng, vừa giảm tồn trong khi trước đó đã giữ tồn, hệ thống có thể trừ hai lần cho cùng một cam kết.

Tương tự, báo cáo bàn giao không tạo một lần xuất thứ hai. Nó bổ sung bằng chứng về trách nhiệm cho sự kiện đã có.

## 4. Không ép bốn chiều thành một trường status

### 4.1. Các chiều trạng thái độc lập

Một dòng yêu cầu có thể mang đồng thời các chiều dưới đây:

| Chiều | Giá trị minh họa | Cách đọc |
|---|---|---|
| Giữ tồn | `NONE / ACTIVE / PARTLY_CONSUMED / RELEASED / CONSUMED / EXPIRED` | Tình trạng của cam kết phân bổ; lịch sử có thể gồm nhiều bản ghi giữ |
| Tiến độ từ nguồn | `NOT_REPORTED / REPORTED / INVALIDATED` | Báo cáo tiến độ còn phù hợp với phiên bản đang xét hay không |
| Xuất ghi sổ | `NOT_POSTED / PARTLY_POSTED / POSTED / UNDER_RECONCILIATION` | Phần lượng đã được ghi nhận và phần đang có chênh lệch |
| Bàn giao | `NOT_REPORTED / PARTLY_RECONCILED / RECONCILED / DISPUTED` | Phạm vi báo cáo đã đối chiếu được với sự kiện xuất |
| Tài chính | `UNALLOCATED / ALLOCATED / PARTLY_SETTLED / SETTLED / ADJUSTMENT_PENDING` | Phân bổ nghĩa vụ và thanh toán, không suy từ trạng thái tồn |

Các nhãn là kết quả tổng hợp. **Số lượng và chứng từ gốc mới là căn cứ đối chiếu.** Ví dụ, `PARTLY_POSTED` chỉ hữu ích khi biết đã ghi sổ bao nhiêu, còn giữ bao nhiêu và phần nào đã giải phóng.

Không dùng `RELEASED` để che mất lịch sử một lần giữ đã bị tiêu thụ một phần. Có thể biểu diễn: bản ghi giữ kết thúc, lượng ban đầu 12, đã tiêu thụ 5, đã giải phóng 7, còn mở 0.

### 4.2. Luồng bằng chứng, không phải hướng dẫn thao tác vật lý

```mermaid
flowchart LR
    A["Yêu cầu và phiên bản nguồn"] --> B["Bản ghi giữ tồn"]
    B --> C["Báo cáo tiến độ từ hộp đen"]
    C --> D["Sự kiện xuất được ghi sổ"]
    D --> E["Báo cáo bàn giao"]
    E --> F["Đối chiếu và đóng hồ sơ nghiệp vụ"]
    B --> G["Giải phóng phần còn giữ"]
    C --> G
    C --> X["Ngoại lệ hoặc phiên bản không còn phù hợp"]
    D --> X
    E --> X
    X --> Y["Giữ nguyên bằng chứng và chờ xử lý được phân quyền"]
```

Sơ đồ chỉ thể hiện trật tự bằng chứng mong đợi trong quy ước bài học. Báo cáo thực tế có thể đến không đúng thứ tự do tích hợp chậm. Khi nhận báo cáo bàn giao trước sự kiện xuất:

- Lưu báo cáo thô và mã nguồn để không mất dấu.
- Chưa công nhận là `RECONCILED`.
- Không tự tạo sự kiện xuất để lấp chỗ trống.
- Đưa vào hàng đợi đối chiếu; sau khi có sự kiện hợp lệ mới liên kết bằng giao dịch có lưu vết.

“Đã nhận thông điệp” khác với “đã chấp nhận nội dung làm thay đổi trạng thái nghiệp vụ”.

## 5. Sổ tồn trừu tượng và các bất biến

### 5.1. Ký hiệu

Trong một phạm vi tồn xác định:

- **H**: lượng tồn ghi sổ hiện tại.
- **R**: tổng lượng giữ còn hiệu lực, chưa bị tiêu thụ hoặc giải phóng.
- **B**: lượng không được phân bổ theo quy ước của phạm vi, tách biệt với R.
- **A**: lượng khả dụng cho cam kết mới.

```text
A = H - R - B
H >= 0; R >= 0; B >= 0; R + B <= H
```

H không được hiểu là số lượng vật lý đã được kiểm chứng tại mọi thời điểm. Nếu báo cáo nguồn và sổ lệch nhau, đó là một ngoại lệ cần đối chiếu, không phải lý do sửa số liệu mà không có chứng từ.

Bài giả định các tập lượng R và B không chồng lấn. Nếu cơ sở có cách phân loại khác, phải định nghĩa lại công thức trước khi sử dụng; không cộng/trừ các số cùng chứa một lượng đối tượng.

### 5.2. Tác động của các sự kiện

Với lượng trừu tượng `q > 0` và đủ điều kiện nghiệp vụ:

| Sự kiện được chấp nhận | H sau sự kiện | R sau sự kiện | A thay đổi |
|---|---:|---:|---:|
| Tạo giữ mới q | H | R + q | Giảm q |
| Nhận báo cáo tiến độ | H | R | Không đổi |
| Xuất ghi sổ q từ lượng đang giữ | H - q | R - q | Không đổi |
| Giải phóng q còn giữ | H | R - q | Tăng q |
| Nhận báo cáo bàn giao | H | R | Không đổi |
| Thu tiền hoặc ghi nhận hoàn tiền | H | R | Không đổi |

Bảng giả định B không đổi. “Xuất ghi sổ không làm đổi A” không có nghĩa không phát sinh sự kiện: H và R cùng giảm nên chênh lệch giữ nguyên.

Trong mô hình này:

1. Không ghi sổ xuất vượt lượng giữ còn hiệu lực của chính dòng.
2. Không giữ vượt A trong phiên bản sổ được chấp nhận.
3. Giải phóng chỉ tác động phần giữ còn mở, không tác động phần đã ghi sổ xuất.
4. Sửa, hủy hoặc hết hiệu lực một báo cáo tiến độ không tự tăng H.
5. Hoàn tiền không phải chứng từ nhập lại tồn.
6. Mọi đính chính sổ phải có sự kiện điều chỉnh riêng, lý do và liên kết tới sai lệch đã được xác minh. Bài không mô tả hoạt động vật lý liên quan.

Không đặt lại H bằng cách tính “lượng yêu cầu trừ lượng đã bàn giao”. Yêu cầu, sổ tồn và bằng chứng trách nhiệm trả lời ba câu hỏi khác nhau.

### 5.3. Bất biến tại một bản ghi giữ

```text
lượng_giữ_ban_đầu
    = lượng_đã_tiêu_thụ_bởi_xuất
    + lượng_đã_giải_phóng
    + lượng_giữ_còn_mở
```

Mỗi lượng phải lấy từ tập sự kiện không trùng lặp, cùng bản ghi giữ, cùng mã sổ và cùng đơn vị đếm. Không cộng các phiên bản thay thế như các phát sinh độc lập.

## 6. Dữ liệu bằng chứng cần đặc tả

| Nhóm dữ liệu | Trường minh họa | Mục đích |
|---|---|---|
| Định danh sự kiện | `eventId, sourceSystem, sourceEventId` | Nhận diện duy nhất và chống ghi nhận lặp |
| Liên kết nghiệp vụ | `dispenseRef, lineRef, reservationRef, issueEventRef` | Biết sự kiện thuộc dòng nào và nối với bằng chứng nào |
| Phiên bản | `sourceVersion, identityVersion, stockVersion` | Phát hiện báo cáo lỗi thời hoặc cập nhật đồng thời |
| Phạm vi tồn | `stockScope, itemRef, ledgerUnit` | Không đối trừ khác phạm vi hoặc khác đơn vị |
| Lượng | `reserved, consumed, released, remaining` | Giải thích trạng thái từng phần |
| Thời gian | `occurredAt, receivedAt, postedAt` | Phân biệt thời điểm nguồn báo với thời điểm hệ thống ghi nhận |
| Trách nhiệm | `actorRef, actorRole, organizationalScope` | Giới hạn quyền, ghi nhận ai đã xác nhận điều gì |
| Đính chính | `correctsEventRef, reasonCode, approvalRef` | Thêm lịch sử sửa sai, không xóa dấu vết gốc |
| Tài chính | `allocationRef, chargeRef, paymentRef, refundRef` | Đối chiếu khoản phân bổ, thu và hoàn độc lập với tồn |

Không ghi dữ liệu nhạy cảm vào khóa chống lặp hoặc thông báo lỗi. Mã tham chiếu nội bộ đủ để điều tra phải được ưu tiên hơn sao chép toàn bộ hồ sơ vào mọi thông điệp.

### 6.1. Chống trùng và cập nhật đồng thời

Quy ước tiếp nhận sự kiện:

- Cùng `sourceSystem + sourceEventId`, cùng nội dung nghiệp vụ: trả lại kết quả đã ghi nhận, không tạo biến động mới.
- Cùng khóa nhưng khác nội dung: ghi nhận xung đột, không coi là một lần cập nhật im lặng.
- Hai yêu cầu cùng giữ lượng cuối: kiểm tra khả dụng và ghi giữ trong một giao dịch với điều kiện phiên bản tồn. Chỉ giao dịch đáp ứng điều kiện mới được chấp nhận.
- Nếu phiên bản đã đổi, đọc lại trạng thái và đánh giá lại yêu cầu. Không phát lại mù quáng thao tác ghi giảm.
- Nếu sổ đã ghi nhận nhưng phản hồi bị mất, lần gửi lại phải tìm được sự kiện cũ bằng khóa chống lặp.

Việc ghi sự kiện xuất, tiêu thụ lượng giữ và cập nhật H phải bảo đảm nhất quán trong mô hình lưu trữ đã chọn. Nếu dùng xử lý bất đồng bộ, cần hiển thị rõ trạng thái đang chờ đối chiếu; không cho người dùng hiểu nhầm rằng mọi sổ đã đồng bộ.

### 6.2. Quy tắc với phiên bản lỗi thời

Một báo cáo tiến độ cho `sourceVersion=2` không tự có giá trị cho `sourceVersion=3`. Vẫn giữ báo cáo cũ để truy vết nhưng đánh dấu phạm vi áp dụng đã hết phù hợp, nếu thay đổi nguồn ảnh hưởng phần đang đối chiếu.

Không sửa nội dung báo cáo nguồn để “khớp phiên bản mới”. Việc chấp nhận lại, vô hiệu hóa hay ghi nhận ngoại lệ phải có sự kiện và người chịu trách nhiệm theo phân quyền giả lập.

## 7. Sản phẩm mẫu: từng phần, hủy phần còn lại và hoàn tiền

### 7.1. Dữ kiện

Tại `SCOPE-A`, mã trừu tượng `ITEM-X` có:

```text
H ban đầu = 120 đv-sổ
R ban đầu =   0 đv-sổ
B          =  10 đv-sổ
A ban đầu = 110 đv-sổ
```

Dòng `DSP-006/LINE-01` yêu cầu phân bổ 12 đv-sổ. Bài giả định việc phân bổ phải đủ lượng; không tự tạo giữ một phần khi khả dụng không đủ.

Các sự kiện nguồn giả lập lần lượt được hệ thống chấp nhận:

1. Giữ đủ 12 đv-sổ.
2. Nhận báo cáo tiến độ cho dòng và phiên bản tương ứng.
3. Nhận sự kiện đủ bằng chứng để ghi sổ xuất 5 đv-sổ từ lượng đã giữ.
4. Nhận báo cáo bàn giao tương ứng đúng 5 đv-sổ đã ghi sổ.
5. Nhận yêu cầu hủy 7 đv-sổ còn mở, được vai trò có thẩm quyền phê duyệt trong mô hình.
6. Hệ thống giải phóng đúng phần còn giữ, ghi điều chỉnh tài chính riêng.

Bài chỉ xử lý các báo cáo đã có, không mô tả cách tạo ra sự kiện vật lý ở các bước 2–4.

### 7.2. Diễn biến sổ

| Mốc dữ liệu | H | R của dòng | B | A | Giải thích |
|---|---:|---:|---:|---:|---|
| Ban đầu | 120 | 0 | 10 | 110 | Chưa có cam kết của dòng |
| Giữ 12 | 120 | 12 | 10 | 98 | Chưa có xuất ghi sổ |
| Báo cáo tiến độ | 120 | 12 | 10 | 98 | Không tác động số tồn |
| Xuất ghi sổ 5 | 115 | 7 | 10 | 98 | H và R cùng giảm 5 |
| Báo cáo bàn giao 5 | 115 | 7 | 10 | 98 | Chỉ bổ sung bằng chứng trách nhiệm |
| Hủy và giải phóng 7 | 115 | 0 | 10 | 105 | Không hoàn ngược phần đã xuất |

Đối chiếu bản ghi giữ:

```text
12 = 5 đã tiêu thụ + 7 đã giải phóng + 0 còn mở
A cuối = 115 - 0 - 10 = 105
```

Không gán dòng thành “hủy toàn bộ”. Kết quả đúng phải biểu diễn được: 5 đã ghi sổ xuất và đã đối chiếu bàn giao, 7 bị hủy trước xuất, không còn giữ mở.

### 7.3. Phần viện phí từng bên chịu

Giả định phân bổ ban đầu 240.000 đồng:

| Nội dung | Người bệnh giả lập | Bên tài trợ mô phỏng | Tổng |
|---|---:|---:|---:|
| Nghĩa vụ tạm phân bổ ban đầu | 90.000 | 150.000 | 240.000 |
| Điều chỉnh giảm do phần hủy | 50.000 | 90.000 | 140.000 |
| Nghĩa vụ ròng sau điều chỉnh | 40.000 | 60.000 | 100.000 |

Các mức phân bổ do đề bài cho sẵn, không suy từ tỷ lệ bảo hiểm ngoài thực tế. Trước điều chỉnh, người bệnh đã nộp 90.000 đồng; bên tài trợ chưa thanh toán.

Sau khi khoản điều chỉnh được chấp nhận:

- Người bệnh có khoản cần hoàn 50.000 đồng.
- Khoản phải thu bên tài trợ giảm từ 150.000 xuống 60.000 đồng.
- Không phát sinh hoàn 90.000 đồng cho bên tài trợ vì chưa nhận khoản đó.
- Chỉ khi có xác nhận hoàn tiền thành công mới ghi nhận tiền ròng người bệnh là 40.000 đồng.

Khi đã hoàn thành hoàn tiền, đối chiếu:

```text
Nghĩa vụ ròng       = 100.000
                    = 40.000 người bệnh + 60.000 bên tài trợ

Tiền ròng đã nhận   = 90.000 - 50.000 = 40.000
Còn phải thu        = 60.000
100.000             = 40.000 + 60.000
```

Nếu hoàn tiền mới được đề nghị nhưng chưa thành công, nghĩa vụ ròng vẫn là 100.000 đồng nhưng còn một khoản phải trả người bệnh 50.000 đồng. Khi đó đối chiếu là 100.000 = 90.000 đã nhận + 60.000 phải thu - 50.000 phải trả. Không đổi nhãn thành “đã hoàn” chỉ vì đã duyệt yêu cầu.

Sự kiện hoàn tiền không làm H từ 115 trở về 120. Mọi chênh lệch tồn phải theo luồng chứng từ tồn độc lập.

### 7.4. Điều kiện kết thúc hồ sơ điều phối

Có thể kết thúc phần điều phối của dòng khi:

- Không còn lượng giữ mở.
- Tổng lượng của dòng được giải thích đầy đủ bằng phần đã ghi sổ và phần hủy.
- Phần đã ghi sổ có bằng chứng bàn giao được đối chiếu hoặc có ngoại lệ còn mở được chuyển giao rõ người phụ trách.
- Các khoản cần điều chỉnh được liên kết với hồ sơ tài chính tương ứng.

Phải phân biệt “đã hoàn tất điều phối”, “đã đối chiếu bàn giao” và “đã tất toán tài chính”. Trong ví dụ, khoản phải thu bên tài trợ 60.000 đồng vẫn có thể mở dù phần điều phối đã kết thúc. Nếu còn tranh chấp bàn giao, không hiển thị như đã đối chiếu hoàn tất.

### 7.5. Bộ đầu ra bàn giao cho nhóm thiết kế và kiểm thử

Bộ đầu ra sau tổng hợp **các sự kiện giả lập đã được chấp nhận** ở mục 7.1; các mã bổ sung chỉ là mã chứng từ của cùng tình huống, không tạo thêm phát sinh. Tất cả cùng liên kết với `DSP-006/LINE-01`, `ORD-009` phiên bản 2, `SCOPE-A/ITEM-X` và đơn vị đv-sổ.

| Thành phần đầu ra | Kết quả phải lưu/hiển thị |
|---|---|
| Bản ghi giữ `RES-D006` | Ban đầu 12; tiêu thụ bởi xuất 5; giải phóng 7; còn mở 0; trạng thái kết thúc không xóa lịch sử từng phần |
| Sự kiện sổ `ISSUE-D006-A` | Liên kết bản ghi giữ, lượng 5, nguồn sự kiện và phiên bản đã chấp nhận; H cuối 115 |
| Bằng chứng `HAND-D006-A` | Liên kết đúng `ISSUE-D006-A`, lượng đã đối chiếu 5; không có biến động H/R mới |
| Hồ sơ hủy `CNL-D006-B` | Phạm vi 7 chưa xuất, lý do và tham chiếu phê duyệt; giải phóng từ `RES-D006`, không đảo sự kiện xuất 5 |
| Sổ tổng hợp phạm vi | H=115, R=0, B=10, A=105; trong ví dụ không có dòng giữ khác |
| Điều chỉnh `ADJ-D006` | Giảm nghĩa vụ người bệnh 50.000 và bên tài trợ 90.000; nghĩa vụ ròng lần lượt 40.000 và 60.000 |
| Hồ sơ hoàn `RF-D006` | Liên kết khoản thu 90.000 và điều chỉnh 50.000; chỉ ghi thành công khi có bằng chứng thanh toán hoàn; tiền ròng khi thành công là 40.000 |
| Kết quả điều phối | Phần 5 đã ghi sổ và đối chiếu bàn giao, phần 7 đã hủy, không còn giữ; khoản phải thu tài trợ 60.000 vẫn mở |

**Các quyết định thiết kế:**

1. **Lưu lượng cùng chứng từ thay vì chỉ một nhãn:** phân rã 12=5+7+0 giải thích được lịch sử một dòng kết thúc mà không ngụ ý hủy toàn bộ.
2. **Bằng chứng bàn giao tham chiếu sự kiện sổ:** người kiểm tra biết phần 5 đang đối chiếu thuộc lần ghi nhận nào; một báo cáo gửi lại không tạo lần xuất mới.
3. **Tách sổ tồn, nghĩa vụ và tiền thực nhận:** giải phóng 7 tăng A nhưng không chứng minh đã hoàn tiền; hoàn 50.000 không làm H tăng lại.
4. **Giữ phiên bản và phạm vi quyền trên từng chứng từ:** truy ngược được nguồn nào đã được chấp nhận; gộp định danh hoặc sửa kết quả không biến lịch sử thành phát sinh mới.

Bảng nghiệm thu dưới đây là đặc tả dữ liệu, không phải quy trình tác nghiệp vật lý:

| Mã | Given — dữ kiện đã có | When — dữ kiện được tiếp nhận | Then — đầu ra cần kiểm chứng |
|---|---|---|---|
| AC-01 | H=120, R=0, B=10 tại phiên bản sổ phù hợp | Cam kết 12 của đúng dòng được chấp nhận | H=120, R=12, A=98; có `RES-D006` và nguồn của cam kết |
| AC-02 | Đang giữ 12 | Báo cáo tiến độ hợp lệ đã đến | Lưu bằng chứng và phiên bản nguồn; H/R/A không đổi |
| AC-03 | Còn giữ 12 và đủ bằng chứng nguồn | Sự kiện `ISSUE-D006-A` được ghi nhận | H=115, R=7, A=98; chứng từ xuất và lượng giữ tiêu thụ khớp nhau |
| AC-04 | Đã có sự kiện xuất 5 | Báo cáo `HAND-D006-A` khớp đúng sự kiện | Đối chiếu bàn giao 5, H=115 và R=7 không đổi; không tạo xuất thứ hai |
| AC-05 | Còn giữ 7, phần xuất 5 đã đối chiếu | Hồ sơ hủy hợp lệ cho phần 7 được chấp nhận | Giải phóng đúng 7, R=0, A=105; giữ nguyên xuất 5 và bằng chứng của nó |
| AC-06 | Nghĩa vụ ròng 100.000, đã nhận 90.000, hoàn còn chờ | Nhận xác nhận hoàn thành `RF-D006` đúng 50.000 | Tiền ròng 40.000, tài trợ phải thu 60.000, H/R/A không đổi; gửi lại xác nhận không hoàn thêm |
| AC-07 | Sự kiện xuất 5 đã ghi nhận | Cùng nguồn và mã sự kiện được gửi lại với lượng 6 | Ghi xung đột nội dung, không ghi đè lượng 5, không thêm biến động tồn hay tiền |

**Nhánh biên của cùng bộ đầu ra:** nếu báo cáo bàn giao đến trước sự kiện sổ, chỉ lưu trạng thái chờ đối chiếu và người phụ trách; chưa tạo `ISSUE-D006-A` thay nguồn. Khi sự kiện sổ hợp lệ đến, liên kết báo cáo bằng lịch sử đối chiếu. Nếu lúc đó phần liên quan đã hủy hoặc phiên bản không còn phù hợp, giữ ngoại lệ mở, không tự tạo xuất bù. Nếu xác nhận hoàn chưa đến, `RF-D006` vẫn chờ và phải trả người bệnh vẫn là 50.000, dù điều phối có thể đã kết thúc.

## 8. Ngoại lệ quan trọng và phạm vi ảnh hưởng

### 8.1. Hủy sau báo cáo tiến độ nhưng trước xuất ghi sổ

Báo cáo tiến độ đã tồn tại không làm phát sinh xuất. Trong mô hình, sau khi hủy được phê duyệt, giải phóng phần giữ còn mở; giữ báo cáo tiến độ như bằng chứng lịch sử và đánh dấu không còn áp dụng cho phần đã hủy.

Nếu sau đó nhận sự kiện xuất báo muộn, không tự mở lại phần đã hủy hoặc tạo tồn âm. Lưu sự kiện ở hàng đợi ngoại lệ để đối chiếu thời điểm, phiên bản và người phụ trách; chưa chấp nhận biến động mới khi chưa giải quyết xung đột.

### 8.2. Hủy sau xuất nhưng chưa có báo cáo bàn giao

Không giải phóng phần đã bị tiêu thụ bởi xuất vì nó không còn nằm trong R. Không tự cộng H, không tự xác nhận bàn giao và không xóa sự kiện xuất để làm dòng “trông sạch”.

Hệ thống cần giữ đồng thời:

- Phần đã ghi sổ xuất.
- Phần bàn giao chưa đối chiếu.
- Yêu cầu hủy và lý do.
- Các hồ sơ điều chỉnh tồn hoặc tài chính nếu được chấp thuận riêng.

Bài dừng ở mô hình trạng thái và chứng từ; các hoạt động vật lý liên quan không được mô tả.

### 8.3. Đặt trùng lịch

Hai lịch hẹn cho cùng định danh không mặc nhiên là hai nhu cầu cấp phát và cũng không mặc nhiên là một nhu cầu duy nhất. Phát hiện nghi trùng chỉ tạo ngoại lệ điều phối.

Chỉ khi có quyết định liên kết/hủy yêu cầu nguồn hợp lệ mới điều chỉnh cam kết tương ứng. Không tạo giữ tồn chỉ vì lịch hẹn được lưu; không hủy giữ của yêu cầu khác chỉ vì lịch hẹn có vẻ trùng.

### 8.4. Gộp hồ sơ trùng

Nếu `PAT-017` và `PAT-029` được xác định là hồ sơ trùng qua quy trình có phê duyệt:

- Lưu quyết định gộp, các định danh cũ và phiên bản ánh xạ.
- Giữ nguyên mã yêu cầu, mã sự kiện và liên kết lịch sử đã ghi nhận.
- Không cộng lại lượng của hai báo cáo chỉ vì chúng nay cùng trỏ về một định danh.
- Không coi gộp hồ sơ là quyền tự động gộp yêu cầu, tạo xuất mới hay thay đổi bên chịu tiền.
- Kiểm tra lại phạm vi truy cập sau ánh xạ; việc liên kết định danh không tự mở toàn bộ dữ liệu cho mọi vai trò.

Đối chiếu trùng phải dựa trên nguồn sự kiện và quan hệ nghiệp vụ, không chỉ dựa trên tên hoặc định danh hiện tại.

### 8.5. Kết quả được điều chỉnh có lưu vết

Một kết quả nguồn từ phiên bản 1 sang phiên bản 2 phải giữ quan hệ thay thế/đính chính. Phiên bản mới không tự viết lại báo cáo tiến độ, sự kiện xuất hay bàn giao cũ.

Nếu thay đổi này làm một điều kiện nghiệp vụ cần xem xét lại, tạo ngoại lệ gắn với phiên bản mới và giao đúng vai trò. Bài không suy luận nội dung kết quả, không quyết định cần dùng hay ngừng dùng bất kỳ sản phẩm nào.

### 8.6. Báo cáo bàn giao bị tranh chấp hoặc đính chính

Giữ báo cáo gốc; thêm sự kiện tranh chấp/đính chính có người chịu trách nhiệm và lý do. Trạng thái tổng hợp có thể từ `RECONCILED` thành `DISPUTED`, nhưng lịch sử xác nhận trước đó vẫn truy vết được.

Nếu chỉ sửa người nhận hoặc tham chiếu, không tự sửa H. Nếu có nghi vấn biến động tồn sai, mở hồ sơ đối chiếu tồn riêng thay vì “sửa ké” trong biểu mẫu bàn giao.

## 9. Quyền truy cập và phân tách trách nhiệm

Đây là ma trận minh họa cho bài học, cần thay bằng chính sách thực tế đã được đơn vị phê duyệt khi triển khai.

| Vai trò giả lập | Được xem/ghi trong phạm vi cần thiết | Không tự được làm |
|---|---|---|
| Điều phối tiếp nhận | Xem mã yêu cầu được che thông tin, trạng thái giữ/tiến độ/ngoại lệ liên quan lượt phục vụ | Sửa tồn, ghi hoàn tiền, đọc toàn bộ kết quả |
| Tài khoản tích hợp nguồn | Gửi báo cáo trong nguồn và phạm vi được cấp; xem kết quả tiếp nhận của mình | Ghi báo cáo thay nguồn khác hoặc nâng quyền người dùng |
| Vai trò ghi sổ tồn | Chấp nhận sự kiện tồn đủ bằng chứng; đối chiếu giữ và sổ trong đơn vị được cấp | Tự xác nhận báo cáo bàn giao của bên khác hoặc phê duyệt hoàn tiền |
| Vai trò xác nhận trách nhiệm | Ghi/đính chính xác nhận bàn giao theo phạm vi được giao | Tạo thêm lần xuất chỉ từ một xác nhận bàn giao |
| Thu ngân/đối chiếu tài chính | Xem nghĩa vụ từng bên, chứng từ thu/hoàn và trạng thái nghiệp vụ tối thiểu | Dùng khoản hoàn làm lệnh tăng tồn hoặc sửa kết quả |
| Vai trò duyệt ngoại lệ | Xem hồ sơ ngoại lệ được giao, ghi quyết định kèm lý do | Xóa chứng từ gốc hoặc tự mở dữ liệu ngoài phạm vi |
| Kiểm tra nội bộ | Đọc lịch sử được cấp, liên kết chứng từ và phiên bản | Sửa sự kiện dưới quyền đọc kiểm tra |

Mọi giao diện phải kiểm tra quyền ở dịch vụ xử lý, không chỉ ẩn nút trên màn hình. Nhật ký cần nêu ai, vai trò nào, tác động đối tượng nào và kết quả gì; tránh sao chép nội dung hồ sơ không cần thiết vào nhật ký.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả quan sát được | Cách sửa đặc tả |
|---|---|---|
| Dùng một trạng thái “đã cấp” | Không biết đã giữ, đã xuất hay đã có bằng chứng bàn giao | Tách các chiều và hiển thị lượng từng phần |
| “Chuẩn bị xong” đồng nghĩa giảm H | Ghi giảm trước sự kiện sổ hoặc trừ hai lần | Báo cáo tiến độ có biến động tồn bằng 0 |
| Bàn giao lại trừ tồn | Cùng một lượng bị ghi xuất hai lần | Liên kết báo cáo với sự kiện xuất đã có |
| Hủy là đặt mọi lượng về 0 | Mất phần đã xuất và không giải thích được sổ | Chỉ giải phóng phần còn giữ; giữ lịch sử |
| Hoàn tiền là nhập lại tồn | Sổ tăng dù chưa có chứng từ tồn tương ứng | Tách biến động tiền khỏi biến động tồn |
| Không có khóa chống lặp | Tích hợp gửi lại tạo ghi nhận lặp | Khóa nguồn, trả kết quả cũ, phát hiện payload xung đột |
| Gộp hồ sơ đồng nghĩa gộp phát sinh | Lượng và tiền bị cộng hai lần | Bảo toàn mã sự kiện và ánh xạ định danh có phiên bản |
| Sửa kết quả ghi đè lịch sử | Không biết sự kiện cũ dựa trên phiên bản nào | Liên kết phiên bản và tạo ngoại lệ riêng |
| Hết thời hạn giữ nhưng không lưu sự kiện | Khả dụng tăng mà không biết lý do | Ghi sự kiện giải phóng/hết hạn có căn cứ |
| Đánh dấu hoàn tất khi còn tranh chấp | Bộ phận sau nhận một hồ sơ tưởng đã sạch | Hiển thị ngoại lệ, chủ trách nhiệm và trạng thái đối chiếu riêng |

## 10. Bộ tình huống kiểm chứng nghiệp vụ

Các kết quả sau là tiêu chí cho mô hình dữ liệu và sổ trừu tượng, không phải hướng dẫn thực hiện cấp phát.

| Tình huống đầu vào | Kết quả cần quan sát |
|---|---|
| Giữ 12 từ A=110 | H không đổi, R tăng 12, A còn 98 |
| Nhận hai lần cùng báo cáo tiến độ | Một bằng chứng được nhận diện duy nhất; H/R/A không đổi |
| Ghi sổ xuất 5 từ lượng giữ 12 | H giảm 5, R còn 7, A không đổi |
| Gửi lại đúng sự kiện xuất 5 | Không có lần giảm thứ hai; trả liên kết sự kiện cũ |
| Cùng mã nguồn nhưng thay lượng 5 thành 6 | Báo xung đột, không ghi đè phát sinh |
| Bàn giao báo về trước sự kiện xuất | Lưu báo cáo chờ đối chiếu; không tạo xuất giả |
| Giải phóng 7 còn giữ sau xuất 5 | R về 0, H giữ nguyên sau xuất, A tăng 7 |
| Hủy toàn dòng sau khi đã có xuất 5 | Không xóa phần đã xuất; yêu cầu được phân nhánh và đối chiếu |
| Hoàn 50.000 đồng thành công | Tiền ròng thay đổi; H/R/A không đổi |
| Hai yêu cầu tranh lượng khả dụng cuối | Không giao dịch nào được chấp nhận nếu làm R+B>H; xung đột phiên bản bị từ chối hoặc đánh giá lại |
| Báo cáo dùng phiên bản nguồn đã hết phù hợp | Lưu lịch sử, không tự hợp thức hóa cho phiên bản mới |
| Định danh người bệnh được gộp | Mã sự kiện và tổng lượng/tiền không nhân đôi |

## Bài thực hành

Năm bài dưới đây là **năm ca độc lập**, không cộng lượng hoặc tiền giữa các ca. Mọi lượng đều là đv-sổ, không gắn với sản phẩm hoặc hoạt động sử dụng thực tế.

1. **Đối chiếu các mốc.** Một phạm vi có H=80, B=8, R=0. Dòng mới đã được giữ 15; hệ thống nhận báo cáo tiến độ, tiếp đó ghi nhận sự kiện xuất 6, đối chiếu báo cáo bàn giao 6 rồi chấp nhận giải phóng 9 còn lại. Lập bảng H/R/A tại từng mốc, chỉ rõ hai mốc không đổi tồn và chứng minh bất biến lượng giữ.
2. **Gửi lặp và xung đột.** Sự kiện xuất nguồn `SRC-E09` thuộc `SYS-A`, dòng `LINE-B`, phiên bản 2 đã được ghi với lượng 4. Hệ thống nhận lại cùng mã và cùng nội dung, rồi nhận cùng mã với lượng 5. Viết hai kết quả tiếp nhận và những dữ liệu cần giữ để điều tra mà không ghi giảm lần nữa.
3. **Hoàn còn chờ.** Một ca có H=115, R=0, B=10; nghĩa vụ sau điều chỉnh của người bệnh là 40.000 đồng và bên tài trợ là 60.000 đồng. Người bệnh đã nộp 90.000 đồng, tài trợ chưa thanh toán; hoàn 50.000 mới được duyệt, chưa có bằng chứng thành công. Xuất bảng gồm nghĩa vụ từng bên, tiền thực nhận, phải thu, phải trả, trạng thái hoàn và A. Nêu điều gì thay đổi khi nhận xác nhận hoàn thành, điều gì không thay đổi.
4. **Cạnh tranh khả dụng.** Phạm vi `SCOPE-C` có H=30, R=8, B=4 tại `stockVersion=11`. Hai cam kết mới của hai dòng khác nhau, lần lượt 12 và 9, đều gửi dựa trên phiên bản 11. Quy ước mỗi cam kết phải đủ lượng, không giữ một phần. Giả sử giao dịch 12 được chấp nhận trước và phiên bản tăng lên 12. Tính khả dụng trước/sau, chỉ rõ kết quả của yêu cầu 9 ở lần đầu và sau khi đọc lại; viết một điều kiện nghiệm thu chống vượt khả dụng.
5. **Tổng hợp bằng chứng và quyền.** Dòng `LINE-D` có lượng giữ ban đầu 6, đã tiêu thụ bởi sự kiện sổ `ISS-D` là 2 và còn giữ 4. Hệ thống nhận báo cáo `HAND-D` cho đúng 2 nhưng báo cáo chưa được liên kết. Một quyết định gộp `PAT-D1` vào `PAT-D2` đã được phê duyệt. Kết quả nguồn có bản 2 đính chính bản 1, chưa có quyết định thay đổi dòng; thu ngân chỉ có quyền đối chiếu tiền và mã tham chiếu tối thiểu. Lập bảng xử lý bốn dữ kiện: báo cáo bàn giao, gộp định danh, kết quả đính chính và yêu cầu thu ngân xem toàn bộ kết quả. Với mỗi dữ kiện, nêu bằng chứng cần giữ, tác động H/R, trạng thái hoặc ngoại lệ và điều bị cấm tự suy diễn.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Ban đầu H=80, R=0, A=72; sau giữ: H=80, R=15, A=57; báo cáo tiến độ giữ nguyên các số đó; sau xuất: H=74, R=9, A=57; báo cáo bàn giao giữ nguyên; sau giải phóng: H=74, R=0, A=66. Hai mốc chỉ bổ sung bằng chứng là tiến độ và bàn giao. Bất biến 15=6+9+0 cho thấy không làm mất phần đã ghi sổ hoặc phần giải phóng.
2. Lần cùng nội dung trả liên kết và kết quả cũ của `SYS-A/SRC-E09`, không ghi biến động mới. Lần lượng 5 là xung đột với bản lượng 4, cần giữ nội dung gốc, bản nhận xung đột, nguồn, thời điểm nhận, dòng và phiên bản tham chiếu trong hồ sơ đối chiếu được giới hạn quyền; không ghi đè thành 5. Nhận diện thông điệp không đồng nghĩa chấp nhận nội dung mới.
3. Nghĩa vụ người bệnh 40.000, tài trợ 60.000; tiền đã nhận 90.000; phải thu tài trợ 60.000; phải trả người bệnh 50.000; hoàn đang chờ; A=115-0-10=105. Kiểm chứng 100.000=90.000+60.000-50.000. Khi có xác nhận thành công: tiền ròng còn 40.000, phải trả về 0, phải thu vẫn 60.000, trạng thái hoàn thành công; H/R/B/A giữ nguyên. Chỉ phê duyệt không chứng minh tiền đã chuyển.
4. A ban đầu=30-8-4=18. Cam kết 12 làm R=20, H=30, B=4, A=6 ở phiên bản 12. Yêu cầu 9 dùng phiên bản 11 bị từ chối do phiên bản đã đổi, chưa tạo giữ; sau đọc lại vẫn không đạt vì 9>6. Given hai cam kết dựa cùng phiên bản, When một cam kết đã ghi thành công, Then cam kết còn lại không được ghi dựa trên bản cũ và mọi kết quả phải thỏa R+B<=H. Không tự chia thành giữ 6 vì ca yêu cầu đủ lượng.
5. Một bảng đạt yêu cầu phải tách rõ bốn việc:

   | Dữ kiện | Bằng chứng và kết quả mong đợi | Không tự suy diễn |
   |---|---|---|
   | `HAND-D` | Giữ nguồn báo cáo, tham chiếu `ISS-D`, phiên bản và lượng 2; sau kiểm chứng đúng dòng/phạm vi thì liên kết đối chiếu 2, giữ H/R không đổi | Không ghi xuất 2 lần nữa, không coi nhận thông điệp là đã đối chiếu |
   | Gộp định danh | Giữ phê duyệt, ánh xạ D1→D2 có phiên bản và các mã lịch sử; R còn 4, H không đổi do gộp | Không gộp dòng, cộng lại sự kiện hay mở quyền xem kết quả |
   | Kết quả bản 2 | Giữ bản 1 và quan hệ đính chính, ghi ngoại lệ cần xem xét theo phiên bản nếu ảnh hưởng nghiệp vụ; chưa có quyết định thì không đổi H/R | Không sửa ngược `ISS-D`, không quyết định sử dụng sản phẩm từ nội dung kết quả |
   | Thu ngân xin toàn bộ kết quả | Từ chối phần vượt quyền ở dịch vụ, ghi nhật ký quyết định; chỉ trả mã/thông tin tối thiểu được cấp, H/R không đổi | Không cho phép chỉ vì cùng người bệnh hoặc vì định danh đã được gộp |

   Lượng giữ vẫn giải thích được 6=2+0+4; các dữ kiện mới không phải biến động tồn. Không cần biết giá trị H tuyệt đối để kết luận tác động bằng 0.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giữ tồn làm giảm khả dụng nhưng chưa làm giảm H?
2. Khi xuất từ lượng đang giữ làm H và R cùng giảm, A không đổi có nghĩa là không xảy ra biến động sổ không?
3. Một nhãn `completed` nhận từ hệ thống ngoài có đủ để tự đặt cả bốn chiều trạng thái nội bộ thành hoàn tất không? Vì sao?
4. Báo cáo nguồn đến muộn khác với báo cáo có thời điểm xảy ra muộn như thế nào trong đối chiếu?
5. Vì sao dòng đã hết lượng giữ vẫn có thể chưa tất toán tài chính hoặc chưa đối chiếu bàn giao?
6. Nhiều bản ghi nhật ký từ các hệ thống cùng quan sát một sự kiện có nhất thiết là nhiều phát sinh sổ không? Cần phân biệt gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Giữ là cam kết phân bổ nên tăng R; H chưa có sự kiện xuất ghi sổ để giảm. Với B không đổi, A=H-R-B giảm tương ứng lượng cam kết.
2. Không. H và R cùng giảm q là hai thay đổi thực, nhưng chênh lệch H-R giữ nguyên nên A không đổi. Bỏ sự kiện vì A không đổi sẽ làm mất lịch sử sổ.
3. Không. Phải xác định phạm vi, ý nghĩa của nhãn nguồn và các bằng chứng riêng trước khi ánh xạ. Một nhãn nguồn không tự chứng minh tồn, trách nhiệm bàn giao và nghĩa vụ tiền cùng đã hoàn tất.
4. `occurredAt` là lúc nguồn ghi nhận sự kiện xảy ra; `receivedAt` là lúc hệ thống nhận, còn `postedAt` là lúc chấp nhận vào sổ. Thông điệp đến sau không chứng minh sự kiện xảy ra sau; cần xét cả phiên bản, hồ sơ hủy và thứ tự bằng chứng thay vì sửa lịch sử theo thứ tự nhận.
5. R=0 chỉ nói không còn cam kết giữ mở. Phần đã xuất có thể đang tranh chấp bàn giao; tài trợ có thể chưa trả hoặc khoản hoàn đang chờ. Ba trạng thái phải được trình bày độc lập để không giấu khoản mở.
6. Không. Nhật ký phản ánh các lần quan sát/truy cập/xử lý, còn phát sinh sổ cần định danh nghiệp vụ duy nhất. Nhiều nhật ký có thể cùng tham chiếu một sự kiện; không cộng lượng từ các nhật ký như các lần xuất độc lập.

</details>

## Checklist nghiệm thu

- [ ] Bốn loại bằng chứng được tách rõ; nhãn tiến độ và bàn giao không tự phát sinh biến động sổ.
- [ ] Phạm vi tồn, mã sổ và đv-sổ được lưu nhất quán; không sử dụng tên thuốc hoặc lượng sử dụng thực tế.
- [ ] Hồ sơ người bệnh, lịch hẹn, lượt khám, nguồn yêu cầu và kết quả là các đối tượng riêng có liên kết truy vết.
- [ ] Dữ liệu từng phần thỏa lượng giữ ban đầu = tiêu thụ + giải phóng + còn mở; không cộng trùng phiên bản thay thế.
- [ ] Mỗi trạng thái sổ được nghiệm thu với A=H-R-B và R+B<=H trong quy ước mô hình.
- [ ] Gửi lặp cùng nội dung không ghi thêm tồn hoặc tiền; cùng khóa khác nội dung tạo xung đột có dấu vết.
- [ ] Tranh khả dụng được kiểm tra và ghi nguyên tử theo phiên bản; không chấp nhận cam kết vượt A hoặc giữ một phần trái quy ước.
- [ ] Báo cáo đến sai thứ tự giữ trạng thái chờ đối chiếu; hủy chỉ giải phóng phần còn giữ, không tự tạo hoặc xóa sự kiện xuất.
- [ ] Gộp hồ sơ và kết quả đính chính giữ phiên bản, phê duyệt/nguồn chứng minh phù hợp và không tự gộp phát sinh.
- [ ] Nghĩa vụ người bệnh/tài trợ, khoản đã thu, phải thu, phải trả và hoàn thành công đối chiếu được độc lập với tồn.
- [ ] Quyền được chặn tại dịch vụ theo vai trò và phạm vi; nhật ký đủ chủ thể/đối tượng/kết quả nhưng không chép thừa dữ liệu nhạy cảm.
- [ ] Báo cáo phân biệt hoàn tất điều phối, đối chiếu bàn giao và tất toán tiền; mọi ngoại lệ mở có người phụ trách và tham chiếu chứng từ.

## 11. Kết luận để dùng khi đặc tả

Giữ tồn trả lời **“đã cam kết bao nhiêu?”**; báo cáo chuẩn bị trả lời **“nguồn đã báo tiến độ nào?”**; xác nhận xuất ghi sổ trả lời **“biến động nào đã được ghi nhận?”**; báo cáo bàn giao trả lời **“trách nhiệm đã được đối chiếu tới đâu?”**.

Bản đặc tả đủ rõ phải giữ được bốn câu trả lời đó ngay cả khi có ghi nhận từng phần, thông điệp lặp, hủy sau thu tiền, gộp định danh và điều chỉnh tài liệu nguồn. Đừng để một nhãn trạng thái xóa mất bằng chứng, số lượng hoặc nghĩa vụ tài chính của từng bên.

## Tài liệu tham khảo

Các nguồn dưới đây được đối chiếu ở phiên bản **FHIR R4 4.0.1**. Chỉ dùng phần cấu trúc dữ liệu, bằng chứng và truy vết; không dùng ví dụ thực hiện hoạt động thuốc. Công thức H/R/B/A, tên chiều trạng thái, chứng từ và phân bổ tiền trong bài là **quy ước mô hình giả lập**, không phải yêu cầu do FHIR quy định.

1. [HL7 FHIR R4 — MedicationDispense](https://hl7.org/fhir/R4/medicationdispense.html): tra cứu định danh, trạng thái và các trường thời điểm báo cáo để phân biệt dữ kiện tiến độ với sự kiện đã ghi nhận; tài nguyên này không thay thế sổ giữ tồn của bài.
2. [HL7 FHIR R4 — Workflow Description](https://hl7.org/fhir/R4/workflow.html): tra cứu sự phân biệt yêu cầu và sự kiện, cùng liên kết giữa các bước; FHIR không áp đặt một kiến trúc thực thi duy nhất cho mọi cơ sở.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tra cứu nguồn gốc, chủ thể và phiên bản của bản ghi được tạo/hiệu chỉnh, phục vụ bảo toàn bằng chứng nguồn và đính chính trong hồ sơ đối chiếu.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra cứu nhật ký an ninh và quyết định truy cập; phân biệt nhiều bản ghi quan sát của các hệ thống với một phát sinh nghiệp vụ duy nhất.
