# Thu sau thực hiện và quản lý khoản còn phải thu

> **Trọng tâm bài học:** Tách khoản trách nhiệm đã xác nhận còn mở của từng bên khỏi phần chưa xác định bên chịu và tiền đã nhận nhưng chưa phân bổ. **Nguyên tắc cốt lõi:** Chỉ thay đổi số mô phỏng khi có đầu vào được xác nhận và liên kết đúng dòng, đúng tài khoản, đúng phiên bản; tổng tiền trông có vẻ đủ không thay thế các căn cứ đó.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt hồ sơ, lịch hẹn, lượt khám, yêu cầu dịch vụ, xác nhận hành chính và kết quả khi truy nguồn một khoản còn mở.
- Tính riêng trách nhiệm đã xác nhận, tiền phân bổ, khoản còn mở, phần chờ xác định và tiền chưa phân bổ từ bộ số giả lập.
- Thiết kế điều kiện nghiệm thu cho tiếp nhận sự kiện, chống lặp và phân bổ đúng phạm vi theo từng bên.
- Kiểm chứng nhánh điều chỉnh đã có phân bổ mà vẫn giữ lịch sử nguồn và các đẳng thức đối chiếu.
- Xác định quyền đọc, quyền thao tác và dữ liệu tối thiểu trên màn hình kiểm tra nội bộ, không suy ra quyền xem kết quả.

## 1. Phạm vi của bài học

Trong quy trình thu sau thực hiện, bộ phận viện phí xử lý các khoản tiền gắn với dịch vụ đã có **sự kiện xác nhận hoàn tất hành chính từ nguồn có thẩm quyền**. Bài học bắt đầu sau sự kiện đó, không xác định dịch vụ có cần thực hiện hay đã hoàn tất về chuyên môn hay chưa.

Mục đích là phân tích cách hệ thống phân biệt:

- Giá trị dịch vụ đủ căn cứ để tính phí theo bộ quy tắc giả lập.
- Phần trách nhiệm chi trả đã xác nhận của từng bên.
- Phần đã xác nhận trách nhiệm nhưng chưa được phân bổ đủ tiền.
- Phần giá trị dịch vụ còn chờ xác định bên chịu phí.
- Tiền đã được xác nhận nhận nhưng chưa đủ căn cứ phân bổ.

Tất cả mã định danh, dịch vụ, sự kiện, khoản tiền và quy tắc dưới đây là **dữ liệu mô phỏng**. Bài không hướng dẫn giao dịch thật, đòi nợ, chẩn đoán, điều trị hoặc diễn giải quyền lợi pháp lý, bảo hiểm hay nghĩa vụ tài chính trong thực tế. Các quyết định về giá, quyền lợi, điều chỉnh, miễn giảm, thời hạn hoặc hoàn tiền phải là đầu vào được người có thẩm quyền xác nhận theo quy trình riêng; hệ thống trong bài không tự quyết định những nội dung này.

Không dùng tình trạng thanh toán để suy ra hoặc tự thay đổi lịch hẹn, lượt khám, việc cung cấp dịch vụ, quyền truy cập kết quả hay bất kỳ quyết định chuyên môn nào.

### 1.1. Vì sao “đã thực hiện” chưa đủ để kết luận “còn phải thu”?

Một dòng dịch vụ có thể đã có xác nhận hành chính nhưng chưa chốt mức giá áp dụng. Một bảng phân chia trách nhiệm có thể đã được duyệt nhưng chưa có chứng từ tiền nhận. Ngược lại, tiền có thể đã được ghi nhận vào hệ thống đối chiếu nhưng chưa xác định được nó thuộc khoản phải thu nào.

Do đó, không đặt một cờ duy nhất như `da_thu = true/false` cho cả lượt khám. Cần ít nhất ba góc nhìn độc lập:

| Góc nhìn | Câu hỏi cần trả lời | Không được suy diễn |
|---|---|---|
| Căn cứ tính phí | Dòng nào đủ bằng chứng và quy tắc để ghi nhận giá trị mô phỏng? | Lịch hẹn đã qua giờ không có nghĩa dịch vụ đã hoàn tất |
| Trách nhiệm chi trả | Bao nhiêu đã xác nhận thuộc người bệnh, bên bảo hiểm hoặc bên tài trợ? | Chưa xác định bên chịu phí không có nghĩa người bệnh mặc nhiên chịu |
| Tiền và phân bổ | Bao nhiêu tiền đã được nguồn đối chiếu xác nhận; phần nào đã gắn với đúng khoản? | Có thông báo thanh toán không có nghĩa đã xác nhận tiền nhận |

HL7 FHIR R4 cũng phân biệt dữ liệu phục vụ tính phí với giao dịch tiền: `ChargeItem` là dữ liệu hành chính làm đầu vào cho quá trình tính phí, không phải bản thân giao dịch chuyển tiền. Mô hình giảng dạy trong bài dựa trên sự tách biệt này, không phải triển khai FHIR đầy đủ. [HL7 FHIR R4: ChargeItem](https://hl7.org/fhir/R4/chargeitem.html)

## 2. Các đối tượng không được gộp làm một

| Đối tượng mô phỏng | Ví dụ | Vai trò trong bài |
|---|---|---|
| Hồ sơ người bệnh | `NB-MO-028` | Định danh chủ thể; không phải nơi ghi một số dư chung thiếu nguồn gốc |
| Lịch hẹn | `LH-MO-028` | Thông tin dự kiến; không tự tạo giá trị phải thu |
| Lượt khám | `LK-MO-028` | Ngữ cảnh hoạt động của cơ sở; có thể liên kết nhiều dòng dịch vụ |
| Chỉ định/yêu cầu dịch vụ | `YC-MO-01` | Mô tả yêu cầu đã tồn tại từ luồng khác; không chứng minh thực hiện |
| Sự kiện hoàn tất hành chính | `HC-MO-01-v1` | Bằng chứng đầu vào đã được đơn vị nguồn xác nhận |
| Kết quả | `KQ-MO-01-v2` | Đối tượng độc lập có phiên bản; không được bộ phận thu tiền sửa |
| Dòng giá trị dịch vụ | `PHI-MO-01-v1` | Giá trị mô phỏng sau kiểm tra căn cứ, gắn với phiên bản quy tắc giá |
| Phân chia trách nhiệm | `TN-MO-01-v1` | Phân bổ giá trị dịch vụ cho các bên hoặc phần chờ xác định |
| Khoản còn phải thu đã xác nhận | `PT-MO-NB-01` | Phần trách nhiệm đã xác nhận trừ phần tiền đã được phân bổ hợp lệ |
| Bản ghi tiền nhận mô phỏng | `NHAN-MO-01` | Đầu vào có xác nhận từ nguồn đối chiếu mô phỏng, không phải lệnh thu tiền |
| Bản ghi phân bổ | `PB-MO-01` | Liên kết số tiền cụ thể với một phần trách nhiệm cụ thể |

Liên kết cần truy được từ khoản còn phải thu về dòng dịch vụ, sự kiện nguồn, lượt khám, hồ sơ và phiên bản phân chia trách nhiệm. Không chỉ lưu tên người bệnh rồi cộng dồn tất cả số dư theo tên.

Nếu triển khai trao đổi dữ liệu theo FHIR, `Account` là một điểm liên kết cho các khoản phí, khoản tiền và điều chỉnh, đồng thời chứa thông tin về các bên liên quan đến trách nhiệm thanh toán. R4 không cung cấp một thuộc tính số dư đơn giản thay thế toàn bộ cơ chế tính toán nội bộ. Vì vậy, không được xem việc có một `Account` là đã có thuật toán quản lý khoản còn phải thu. [HL7 FHIR R4: Account](https://hl7.org/fhir/R4/account.html)

### 2.1. Dữ liệu tối thiểu của một khoản đã xác nhận

Một dòng “người bệnh còn phải thu 150.000 đồng” chỉ có ý nghĩa khi người dùng được phép xem có thể trả lời:

1. Khoản này thuộc tài khoản vận hành và lượt nào?
2. Bên chịu phí được xác nhận bằng tài liệu/sự kiện nào, phiên bản nào?
3. Dòng dịch vụ nguồn có giá trị bao nhiêu, dùng bộ quy tắc giá nào?
4. Những phân bổ tiền nào đang có hiệu lực?
5. Có điều chỉnh, tra soát hoặc tạm giữ xử lý hành chính nào chưa hoàn tất không?
6. Số liệu được tính tại thời điểm nào, theo phiên bản dữ liệu nào?

Các trường minh họa:

```text
receivable_id: PT-MO-NB-01
account_id: TK-MO-028
encounter_id: LK-MO-028
party_type: PATIENT
party_id: NB-MO-028
responsibility_version: TN-MO-028-v1
confirmed_responsibility_amount: 400000
net_applied_amount: 250000
confirmed_unpaid_amount: 150000
currency: VND
review_state: CLEAR
source_event_refs: [HC-MO-01-v1, HC-MO-02-v1, HC-MO-04-v1]
calculation_snapshot: SNAP-MO-01
```

Đây là cấu trúc nghiệp vụ nội bộ cho bài học, không phải JSON của một resource FHIR hay dữ liệu để gửi tới cổng thanh toán.

## 3. Ranh giới đầu vào và điều kiện ghi nhận

### 3.1. Sự kiện hoàn tất phải đến từ đâu?

Đơn vị nguồn trong tình huống gửi `ADMIN_COMPLETION_CONFIRMED`. Bộ phận viện phí **chỉ tiếp nhận** kết quả xác nhận hành chính đó. Nó không tự đổi yêu cầu dịch vụ thành hoàn tất, không đọc kết quả để kết luận dịch vụ đã xong, và không xác nhận thay đơn vị thực hiện.

Một sự kiện mô phỏng gồm:

| Trường | Mục đích |
|---|---|
| `event_id`, `event_type`, `source_system` | Xác định sự kiện và nguồn gửi đã được cấu hình tin cậy |
| `service_line_id`, `order_id` | Chỉ đúng dòng dịch vụ và yêu cầu liên quan |
| `patient_ref`, `encounter_ref`, `account_ref` | Chống gắn nhầm chủ thể, lượt và phạm vi tính phí |
| `administrative_completion_status` | Xác nhận hành chính từ nguồn; không phải quyết định chuyên môn do mô-đun thu tiền đưa ra |
| `source_version`, `occurred_at`, `received_at` | Truy vết phiên bản và sự khác nhau giữa thời điểm phát sinh với thời điểm nhận |
| `confirmed_by_ref`, `evidence_ref` | Tham chiếu người/đơn vị xác nhận và bằng chứng theo quyền truy cập |
| `correction_of` nếu có | Nêu sự kiện cũ bị thay thế hoặc sửa; không xóa vết cũ |

Không đưa nội dung kết quả chuyên môn hoặc dữ liệu nhạy cảm không cần thiết vào sự kiện gửi cho viện phí. Tham chiếu bằng chứng không đồng nghĩa mọi vai trò đều được mở bằng chứng.

### 3.2. Các cổng kiểm soát hành chính

Trước khi đưa một dòng vào tập giá trị đủ căn cứ, quy trình mô phỏng kiểm tra:

- Nguồn sự kiện được phép gửi loại xác nhận này và các liên kết định danh khớp nhau.
- Phiên bản không cũ hơn trạng thái đã xử lý; không trùng khóa sự kiện đã tiếp nhận.
- Dòng dịch vụ không đang bị rút xác nhận, ghi nhầm hoặc chờ làm rõ hành chính.
- Bộ quy tắc giá mô phỏng, đơn vị tính, số lượng và tiền tệ đã được xác nhận từ luồng quản lý danh mục.
- Không có hai dòng cùng căn cứ nhưng bị tạo lặp do nhận lại sự kiện.

Nếu thiếu bằng chứng, dòng vào hàng chờ làm rõ. Không tạo “khoản nợ tạm của người bệnh” chỉ để bảng tổng hợp khớp số.

### 3.3. Xác nhận trách nhiệm và xác nhận tiền là hai đầu vào khác

Việc một bên đã được xác nhận chịu 700.000 đồng không chứng minh bên đó đã chuyển tiền. Tương tự, một khoản tiền do người nộp gửi tới không nhất thiết thuộc trách nhiệm của chính người nộp. Nếu chưa có quan hệ đại diện hoặc tài trợ hợp lệ trong dữ liệu mô phỏng, không tự gán khoản tiền sang nghĩa vụ của người khác.

FHIR R4 phân biệt thông tin xét duyệt trong `ClaimResponse` với thông tin đối chiếu tiền trong `PaymentReconciliation`; phản hồi xét duyệt không xác nhận rằng tiền đã thực sự được nhận. Trong bài, các mã chứng từ quyền lợi và chứng từ tiền nhận luôn là hai nhóm tham chiếu riêng. [HL7 FHIR R4: PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html)

## 4. Luồng thu sau thực hiện ở mức nghiệp vụ

Luồng này chỉ ghi nhận và đối chiếu **bản ghi mô phỏng đã được xác nhận từ các quy trình bên ngoài**. Không bao gồm thao tác thu, chuyển, chi tiền thật hoặc liên hệ bên còn phải trả.

```mermaid
flowchart TD
    A[Nhận xác nhận hoàn tất hành chính từ nguồn] --> B{Đủ căn cứ và đúng phiên bản?}
    B -- Không --> C[Chờ làm rõ hành chính, chưa ghi giá trị đủ căn cứ]
    B -- Có --> D[Ghi dòng giá trị dịch vụ theo quy tắc mô phỏng]
    D --> E[Đọc phân chia trách nhiệm đã xác nhận]
    E --> F[Phần đã xác nhận theo từng bên]
    E --> G[Phần chờ xác định bên chịu phí]
    F --> H[Đọc bản ghi tiền nhận được nguồn đối chiếu xác nhận]
    H --> I{Đủ căn cứ phân bổ đúng khoản?}
    I -- Không --> J[Tiền chưa phân bổ, không tự bù số dư]
    I -- Có --> K[Ghi liên kết phân bổ có kiểm soát]
    K --> L[Tính lại còn phải thu đã xác nhận]
    J --> M[Hàng chờ xác minh riêng]
    G --> N[Hàng chờ trách nhiệm riêng]
    L --> O[Đối chiếu số liệu và lưu ảnh chụp báo cáo]
```

Mỗi bước có đầu ra quan sát được:

| Bước | Đầu ra | Điều kiện không được bỏ qua |
|---|---|---|
| Tiếp nhận sự kiện | Bản ghi đã nhận hoặc lý do từ chối | Nhận lại cùng sự kiện không sinh thêm dòng phí |
| Chốt căn cứ tính phí | Phiên bản dòng giá trị dịch vụ | Từ chối suy luận giá hoặc số lượng còn thiếu |
| Đọc trách nhiệm | Các phần đã xác nhận và phần chưa xác định | Không tự chuyển phần bảo hiểm chưa rõ sang người bệnh |
| Ghi nhận đầu vào tiền | Chứng từ tiền nhận mô phỏng đã xác nhận | Ảnh chụp màn hình/thông báo dự kiến không thay xác nhận của nguồn đối chiếu |
| Phân bổ | Quan hệ giữa khoản tiền và khoản trách nhiệm | Không vượt số tiền khả dụng hoặc phần trách nhiệm còn mở |
| Tính số dư | Số còn phải thu theo từng bên tại một phiên bản | Không trừ khoản chưa phân bổ khỏi bất kỳ bên nào |
| Kiểm soát cuối phạm vi | Các bảng đối chiếu và hàng chờ ngoại lệ | Lượt khám kết thúc không đồng nghĩa tài khoản đã hết khoản mở |

### 4.1. Không dùng một trạng thái để đại diện mọi chiều

| Chiều trạng thái nội bộ | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Căn cứ dịch vụ | `WAITING_SOURCE`, `ADMIN_CONFIRMED`, `REVIEW_REQUIRED` | Mức sẵn sàng hành chính của căn cứ |
| Trách nhiệm | `UNDETERMINED`, `PARTIALLY_CONFIRMED`, `CONFIRMED` | Đã phân định được bên chịu phí tới mức nào |
| Phân bổ tiền | `NONE_APPLIED`, `PARTIALLY_APPLIED`, `FULLY_APPLIED` | Tiền đã gắn với phần trách nhiệm đã xác nhận tới mức nào |
| Tra soát | `CLEAR`, `OPEN_REVIEW`, `RESOLVED` | Có vấn đề hành chính đang cần người có quyền xử lý không |

Các mã này là thiết kế mô phỏng, không phải bộ mã chuẩn của FHIR. `FULLY_APPLIED` cho một phần trách nhiệm không làm biến mất phần chưa xác định của dòng dịch vụ khác. `OPEN_REVIEW` không được đổi ý nghĩa lâm sàng của lượt khám.

## 5. Cách tính tách biệt ba loại khoản mở

Chỉ tính trên **cùng tài khoản, tiền tệ, mốc chốt và bộ phiên bản**. Ví dụ dùng số nguyên VND; không có quy đổi tiền tệ, thuế, lãi hoặc quy tắc pháp lý.

Đặt:

- `V`: tổng giá trị dịch vụ đủ căn cứ, sau các điều chỉnh đã được duyệt và ghi nhận trong phạm vi.
- `C_b`: giá trị trách nhiệm đã xác nhận thuộc bên `b`, chưa trừ tiền phân bổ.
- `U`: giá trị dịch vụ đang chờ xác định bên chịu phí.
- `A_b`: số tiền phân bổ ròng đang có hiệu lực cho bên `b`, bằng các phân bổ hợp lệ trừ các đảo phân bổ đã được duyệt.
- `O_b`: số còn phải thu đã xác nhận của bên `b`.
- `F`: tổng tiền nhận mô phỏng đã xác nhận, trừ tiền hoàn mô phỏng đã được nguồn xác nhận trong phạm vi.
- `H`: số tiền chưa phân bổ đang được theo dõi trong phạm vi đó, kể cả phần đã được đảo phân bổ nhưng chưa có sự kiện hoàn hoặc chuyển hợp lệ.

Các quan hệ kiểm soát của mô hình:

```text
V = tổng C_b + U
O_b = C_b - A_b
0 <= A_b <= C_b
F = tổng A_b + H
V - tổng A_b = tổng O_b + U
```

Điều kiện của công thức là đã xử lý đầy đủ các điều chỉnh, không có khoản tiền chuyển vào/ra ngoài phạm vi chưa được ghi nhận và không có chênh lệch đối chiếu chưa giải quyết. Nếu điều kiện bị vi phạm, hiển thị ngoại lệ để xem xét; không dùng `max(0, C_b - A_b)` để che mất việc phân bổ quá mức.

### 5.1. Ba số không được nhập làm một

| Nhóm | Cách đọc đúng | Cách đọc sai |
|---|---|---|
| `O_b` | Bên cụ thể có trách nhiệm đã xác nhận và chưa được phân bổ đủ tiền | Mọi giá trị dịch vụ chưa có tiền đều là người bệnh còn thiếu |
| `U` | Chưa đủ căn cứ kết luận bên nào chịu phần giá trị này | Cứ tạm tính người bệnh rồi sửa sau |
| `H` | Đã có tiền nhận được xác nhận nhưng chưa gắn hợp lệ với khoản trách nhiệm | Đã có tiền thì tự trừ khỏi tổng còn phải thu của bất kỳ bên nào |

Không lấy `tổng O_b + U - H` rồi đặt tên là “người bệnh còn nợ”. Biểu thức đó trộn giá trị chưa xác định trách nhiệm và tiền chưa phân bổ, làm mất cả ý nghĩa lẫn nguồn gốc của từng con số.

Nếu có một khoản tiền nhận nhưng chưa biết tài khoản liên quan, nó nằm ở hàng chờ tiền chưa phân bổ cấp đơn vị, không được đưa vào `H` của một tài khoản tùy ý. Khi so sánh toàn đơn vị với một tài khoản, phải nói rõ sự khác nhau về phạm vi.

### 5.2. Điều kiện phân bổ trong tình huống mô phỏng

Một phân bổ chỉ có hiệu lực nếu:

1. Bản ghi tiền nhận đã được nguồn đối chiếu xác nhận và chưa bị rút xác nhận.
2. Đúng tiền tệ, đúng tài khoản hoặc có liên kết chuyển hợp lệ đã được phê duyệt.
3. Phần trách nhiệm đích đã được xác nhận; không phân bổ vào phần `U` để tạo cảm giác đã chốt trách nhiệm.
4. Số tiền phân bổ không vượt phần tiền khả dụng và phần trách nhiệm còn mở.
5. Người thao tác có quyền theo cơ sở, tài khoản và loại bên chi trả.
6. Hệ thống ghi nhận nguyên tử thay đổi phân bổ và số tiền khả dụng; không để hai người cùng dùng một khoản khả dụng.

Người nộp tiền, bên chịu phí và đối tượng hưởng dịch vụ là ba vai trò có thể khác nhau. Bằng chứng liên kết phải đủ trước khi chọn đích phân bổ.

## 6. Sản phẩm mẫu: bốn dòng dịch vụ sau xác nhận hành chính

### 6.1. Dữ kiện và các giả định đã khóa

Tài khoản `TK-MO-028` thuộc hồ sơ giả lập `NB-MO-028`, lượt `LK-MO-028`. Bốn dòng dịch vụ có sự kiện hoàn tất hành chính riêng `HC-MO-01-v1` đến `HC-MO-04-v1` từ nguồn được cấu hình cho bài. Quy tắc giá `GIA-MO-v1` và phân chia trách nhiệm `TN-MO-028-v1` đã được duyệt, trừ phần được ghi rõ “chờ xác định”.

Các dòng được đặt tên trung tính `DV-MO-A` đến `DV-MO-D`; bài không mô tả chỉ định, nội dung kết quả hay cách thực hiện chuyên môn. Không có khoản tiền đầu kỳ, hoàn tiền, giảm giá hoặc chuyển tiền ngoài tài khoản trong ảnh chụp ban đầu `SNAP-MO-01`.

Đơn vị tiền: đồng Việt Nam, số liệu hoàn toàn giả lập.

| Dòng | Giá trị đủ căn cứ | Người bệnh đã xác nhận | Bảo hiểm đã xác nhận | Tài trợ đã xác nhận | Chờ xác định bên chịu |
|---|---:|---:|---:|---:|---:|
| `PHI-MO-01`, dịch vụ A | 300.000 | 100.000 | 200.000 | 0 | 0 |
| `PHI-MO-02`, dịch vụ B | 700.000 | 200.000 | 500.000 | 0 | 0 |
| `PHI-MO-03`, dịch vụ C | 300.000 | 0 | 0 | 0 | 300.000 |
| `PHI-MO-04`, dịch vụ D | 200.000 | 100.000 | 0 | 100.000 | 0 |
| **Tổng** | **1.500.000** | **400.000** | **700.000** | **100.000** | **300.000** |

Phần bảo hiểm 700.000 đồng là đầu vào đã được xác nhận trong tình huống, không phải mức chi trả có thể áp dụng cho người bệnh thật. Phần 300.000 đồng của dịch vụ C chưa có xác nhận bên chịu phí; không chuyển nó sang người bệnh.

Nguồn đối chiếu mô phỏng đã cung cấp ba bản ghi tiền nhận:

| Bản ghi | Tiền nhận đã xác nhận | Căn cứ phân bổ hiện có | Phân bổ có hiệu lực | Tiền chưa phân bổ |
|---|---:|---|---:|---:|
| `NHAN-MO-01` | 250.000 | Người bệnh, đúng tài khoản | 250.000 | 0 |
| `NHAN-MO-02` | 600.000 | Bảo hiểm, đúng tài khoản và bảng đối chiếu | 600.000 | 0 |
| `NHAN-MO-03` | 150.000 | Xác định được tài khoản nhưng chưa xác định khoản trách nhiệm được thanh toán | 0 | 150.000 |
| **Tổng** | **1.000.000** | | **850.000** | **150.000** |

Không có hành động chuyển tiền thật trong ví dụ. Người phân tích chỉ làm việc với các chứng từ mô phỏng đã được nguồn xác nhận.

### 6.2. Kết quả phân bổ chi tiết

Để truy vết được về dòng dịch vụ, sử dụng các liên kết mô phỏng đã được duyệt sau:

| Nguồn tiền | Đích trách nhiệm | Số phân bổ |
|---|---|---:|
| `NHAN-MO-01` | Người bệnh trên `PHI-MO-01` | 100.000 |
| `NHAN-MO-01` | Người bệnh trên `PHI-MO-02` | 150.000 |
| `NHAN-MO-02` | Bảo hiểm trên `PHI-MO-01` | 200.000 |
| `NHAN-MO-02` | Bảo hiểm trên `PHI-MO-02` | 400.000 |

Không có quy tắc tự động dùng tiền `NHAN-MO-03` cho phần người bệnh còn mở. Bản ghi này cần được làm rõ căn cứ đích trước; biết tài khoản không đủ để xác định bên hoặc dòng trách nhiệm.

| Bên chịu phí | Trách nhiệm đã xác nhận `C_b` | Phân bổ `A_b` | Còn phải thu đã xác nhận `O_b` |
|---|---:|---:|---:|
| Người bệnh | 400.000 | 250.000 | 150.000 |
| Bảo hiểm | 700.000 | 600.000 | 100.000 |
| Bên tài trợ | 100.000 | 0 | 100.000 |
| **Tổng** | **1.200.000** | **850.000** | **350.000** |

Đối chiếu:

```text
Giá trị đủ căn cứ:
1.500.000 = 400.000 + 700.000 + 100.000 + 300.000

Tiền nhận đã xác nhận:
1.000.000 = 850.000 đã phân bổ + 150.000 chưa phân bổ

Giá trị chưa được phủ bằng phân bổ:
650.000 = 1.500.000 - 850.000
        = 350.000 còn phải thu đã xác nhận + 300.000 chờ xác định bên chịu
```

Kết luận đúng tại `SNAP-MO-01`: người bệnh còn phần trách nhiệm đã xác nhận chưa được phân bổ là **150.000 đồng**; không phải 650.000 đồng và cũng không tự trở thành 0 đồng chỉ vì tài khoản có 150.000 đồng tiền chưa phân bổ.

### 6.3. Thiết kế màn hình kiểm tra

Một màn hình nghiệp vụ nên đặt ba vùng cạnh nhau nhưng không cộng gộp sai nghĩa:

- **Trách nhiệm đã xác nhận:** từng bên, số đã xác nhận, đã phân bổ, còn mở và liên kết nguồn được phép xem.
- **Chờ xác định bên chịu:** dòng dịch vụ, giá trị, lý do thiếu căn cứ, đơn vị xử lý, thời điểm cập nhật.
- **Tiền chưa phân bổ:** mã tiền nhận được che phù hợp, số khả dụng, phạm vi tài khoản, lý do chưa ghép và hồ sơ xử lý nội bộ.

Màn hình chỉ hiển thị thao tác phù hợp với vai trò. Nhân viên chỉ có quyền xem không thể sửa trách nhiệm hoặc phân bổ. Báo cáo tổng hợp dùng mã giả lập/mã đã che thay vì tải toàn bộ hồ sơ người bệnh.

### 6.4. Bộ đầu ra hoàn chỉnh để nghiệm thu

Kịch bản đầu-cuối của mẫu là: tiếp nhận bốn xác nhận nguồn → nhận phiên bản giá và trách nhiệm → lập bốn dòng phí duy nhất → đọc ba chứng từ tiền nhận → ghi bốn liên kết phân bổ ở mục 6.2 → lưu ảnh chụp và ba vùng màn hình ở mục 6.3. Không suy luận cách nguồn xác nhận hoàn tất hoặc cấp thẩm quyền; bài chỉ kiểm tra đầu vào đã được xác nhận từ luồng riêng.

Bộ bàn giao gồm bảng dòng phí ở mục 6.1, bảng phân bổ chi tiết và bảng theo bên ở mục 6.2, ảnh chụp `SNAP-MO-01`, cùng danh sách ngoại lệ: `PHI-MO-03` còn `U = 300.000` và `NHAN-MO-03` còn `H = 150.000`. Tài khoản **chưa đạt quy ước xử lý hết khoản mở**; không thay đổi trạng thái lượt khám vì kết luận đó.

| Mã | Given: dữ kiện | When: thao tác mô phỏng | Then: đầu ra kiểm được |
|---|---|---|---|
| AC-01 | Bốn xác nhận nguồn và `GIA-MO-v1` hợp lệ như mục 6.1 | Lập các dòng đủ căn cứ | Đúng 4 dòng, `V = 1.500.000`; mỗi dòng giữ khóa nguồn và phiên bản |
| AC-02 | `TN-MO-028-v1` chỉ xác nhận trách nhiệm 1.200.000 | Tính phân chia giá trị | Người bệnh 400.000, bảo hiểm 700.000, tài trợ 100.000, `U = 300.000`; không gán `U` cho người bệnh |
| AC-03 | Ba tiền nhận đã xác nhận và bốn liên kết được duyệt | Tính phân bổ tại `SNAP-MO-01` | `F = 1.000.000`, tổng `A_b = 850.000`, `H = 150.000`; truy được từng liên kết về dòng đích |
| AC-04 | Ảnh chụp vừa tính ở AC-03 | Xem khoản còn mở theo bên | Người bệnh 150.000, bảo hiểm 100.000, tài trợ 100.000; tổng 350.000 tách khỏi `U` và `H` |
| AC-05 | `HC-MO-02-v1` đã xử lý, dữ liệu nguồn giữ nguyên | Nhận lại cùng sự kiện | Vẫn 4 dòng, mọi tổng không đổi; trả kết quả xử lý cũ, ghi nhận lần tiếp nhận lại |
| AC-06 | Người xem chỉ có quyền đọc phần trách nhiệm được giao | Yêu cầu thay đổi phân bổ hoặc mở nội dung kết quả ngoài quyền | Từ chối thao tác, không đổi số; ghi nhật ký quyết định truy cập, không chép nội dung kết quả vào log |
| AC-07 | `U`, các `O_b` và `H` vẫn như ảnh chụp | Kiểm tra điều kiện hoàn tất phạm vi | Báo chưa xử lý hết khoản mở, nêu từng nhóm còn tồn tại; không sinh lệnh thu hoặc liên hệ bên chi trả |

**Ngoại lệ trong mẫu:** AC-05 là nhận lại cùng sự kiện, không phải dịch vụ mới. Nếu cùng khóa và phiên bản nhưng nội dung khác, ghi ngoại lệ xung đột và giữ ảnh chụp đã có, không chọn một nội dung để ghi đè. Các biến thể độc lập khác được kiểm chứng ở mục 7, không nối tiếp vào ảnh chụp này.

### 6.5. Vì sao chọn các điểm thiết kế này?

1. **Phân bổ đến dòng trách nhiệm:** Tổng theo bên đủ để xem báo cáo nhưng không đủ để xử lý giảm một dòng. Liên kết dòng giúp biết phải đảo đúng 150.000 trên `PHI-MO-02` ở mục 7.4, thay vì chỉ sửa chênh lệch tổng 50.000.
2. **Ba hàng chờ khác nghĩa:** `O_b` cần căn cứ trách nhiệm và phân bổ; `U` cần xác nhận bên chịu; `H` cần làm rõ đích tiền. Tách ba vùng giúp nhân viên không dùng một thao tác để che thiếu căn cứ của vùng khác.
3. **Ảnh chụp có bộ phiên bản:** Báo cáo tại `SNAP-MO-01` phải giải thích lại được sau xác nhận trách nhiệm hoặc điều chỉnh mới. Truy vết nguồn và thời điểm hiệu lực tránh trình bày số mới như thể nó đã đúng trong quá khứ.
4. **Quyền xem tách quyền đổi dữ liệu:** Người đối chiếu có thể cần số tiền và tham chiếu nhưng không cần nội dung kết quả. Kiểm tra quyền ở cả hiển thị lẫn thao tác ngăn việc một liên kết bằng chứng vô tình mở toàn bộ hồ sơ.

## 7. Các nhánh ngoại lệ phải giữ đúng nguồn gốc

Những nhánh dưới đây độc lập, mỗi nhánh bắt đầu lại từ `SNAP-MO-01`. Không cộng dồn các thay đổi giữa các nhánh.

### 7.1. Nhận lại sự kiện hoàn tất

Nguồn gửi lại `HC-MO-02-v1` vì chưa nhận được phản hồi tiếp nhận. Cặp khóa nguồn và mã sự kiện đã tồn tại.

Kết quả mong muốn là ghi nhận lần nhận lại phục vụ vận hành tích hợp, trả về cùng kết quả xử lý đã có và **không tạo dòng phí thứ hai**. Giá trị vẫn là 1.500.000 đồng. Nếu nội dung khác nhưng mã và phiên bản giống nhau, chuyển ngoại lệ xung đột dữ liệu; không lặng lẽ ghi đè.

Khóa chống lặp cho sự kiện nguồn không thay thế kiểm soát trùng dòng dịch vụ. Hai sự kiện khác mã nhưng cùng một căn cứ thực hiện vẫn cần được kiểm tra theo khóa nghiệp vụ nguồn.

### 7.2. Bên chịu phí của dịch vụ C được xác nhận sau

Một bản xác nhận mới hợp lệ `TN-MO-028-v2` xác định 300.000 đồng trước đó đang chờ thành người bệnh 100.000 đồng và bảo hiểm 200.000 đồng. Không có tiền nhận hoặc phân bổ mới.

Khi đó:

- `U` giảm từ 300.000 xuống 0.
- Trách nhiệm người bệnh tăng từ 400.000 lên 500.000; phần còn mở là 250.000.
- Trách nhiệm bảo hiểm tăng từ 700.000 lên 900.000; phần còn mở là 300.000.
- Tài trợ vẫn còn mở 100.000.
- Tổng còn phải thu đã xác nhận là 650.000; tiền chưa phân bổ vẫn 150.000.

Giá trị dịch vụ vẫn 1.500.000 đồng; thay đổi là chuyển từ chưa xác định sang các bên đã được xác nhận. Không tạo lại dòng phí hoặc biến bản xác nhận này thành bản ghi tiền nhận.

### 7.3. Làm rõ một phần tiền chưa phân bổ

Đơn vị có thẩm quyền cung cấp căn cứ rằng 100.000 đồng của `NHAN-MO-03` được phân bổ cho phần người bệnh trên `PHI-MO-04`. Sau kiểm tra quyền và số khả dụng, hệ thống ghi phân bổ 100.000 đồng; 50.000 đồng còn lại tiếp tục chưa phân bổ.

Tại nhánh này, trách nhiệm không đổi. Người bệnh còn mở 50.000 đồng, bảo hiểm 100.000 đồng và tài trợ 100.000 đồng. Tổng còn phải thu đã xác nhận là 250.000 đồng; phần chờ xác định bên chịu vẫn 300.000 đồng.

```text
1.000.000 tiền nhận = 950.000 đã phân bổ + 50.000 chưa phân bổ
1.500.000 - 950.000 = 250.000 còn phải thu đã xác nhận + 300.000 chờ xác định
```

Chỉ sau khi có căn cứ và bản ghi phân bổ, phần người bệnh mới giảm. Đầu vào chỉ nói “có 100.000 đồng tiền nhận” mà không xác định khoản đích là chưa đủ.

### 7.4. Điều chỉnh dòng đã có phân bổ

Giả sử một quyết định điều chỉnh hành chính mô phỏng được duyệt làm giảm **200.000 đồng phần người bệnh trên `PHI-MO-02`** về 0. Quyết định này được cung cấp từ luồng bên ngoài; bài không hướng dẫn có được phép điều chỉnh dịch vụ đã hoàn tất hay không.

Ở ảnh chụp ban đầu, dòng này đang có 150.000 đồng tiền người bệnh đã được phân bổ. Nếu chỉ giảm trách nhiệm tổng xuống còn 200.000 đồng rồi giữ nguyên 250.000 đồng phân bổ, hệ thống sẽ có phân bổ vượt trách nhiệm. Cũng không được chỉ đảo 50.000 đồng theo số tổng, vì toàn bộ 150.000 đồng trên dòng đã bị giảm về 0 không còn đích hợp lệ.

Cách mô hình hóa đầy đủ ở nhánh này:

1. Lưu quyết định điều chỉnh, nguồn duyệt và phiên bản mới; giữ dòng cũ để truy vết.
2. Đảo liên kết phân bổ 150.000 đồng trên `PHI-MO-02` bằng bản ghi có tham chiếu phân bổ cũ.
3. Nếu đồng thời có căn cứ phân bổ lại được duyệt, phân bổ 100.000 đồng sang phần người bệnh còn mở trên `PHI-MO-04`. Không được tự thực hiện bước này chỉ để làm đẹp số tổng.
4. Sau bước 3, người bệnh có trách nhiệm 200.000 đồng và phân bổ 200.000 đồng; không còn mở. Tổng tiền chưa phân bổ là 200.000 đồng, gồm 150.000 đồng ban đầu và 50.000 đồng phát sinh từ điều chỉnh.
5. Nếu chưa có căn cứ cho bước 3, người bệnh chỉ có 100.000 đồng phân bổ, còn mở 100.000 đồng và tổng tiền chưa phân bổ là 300.000 đồng. Cả hai vẫn phải được trình bày riêng.

Ở phương án đã có căn cứ phân bổ lại:

```text
V mới = 1.300.000
Tổng trách nhiệm đã xác nhận = 200.000 + 700.000 + 100.000 = 1.000.000
U = 300.000
Tổng phân bổ = 200.000 + 600.000 = 800.000
Tổng còn phải thu đã xác nhận = 0 + 100.000 + 100.000 = 200.000
Tiền nhận = 1.000.000 = 800.000 đã phân bổ + 200.000 chưa phân bổ
```

Nếu luồng riêng xác nhận phải hoàn 50.000 đồng, bản ghi yêu cầu hoàn không được coi ngay là đã hoàn tiền. Chỉ một sự kiện hoàn mô phỏng đã được nguồn xác nhận mới làm giảm đồng thời tiền ròng và phần tiền chưa phân bổ tương ứng. Bài không tạo lệnh chi hay hướng dẫn hoàn tiền thật.

### 7.5. Gộp hồ sơ trùng không được gộp tiền hai lần

Nếu nguồn quản lý định danh đã có phê duyệt gộp hồ sơ giả lập, hệ thống viện phí nhận ánh xạ hồ sơ cũ sang hồ sơ chính nhưng giữ nguyên mã dòng phí, tiền nhận, phân bổ và tài khoản nguồn. Việc thay định danh hiển thị không sinh lại phí hoặc cộng lại số tiền nhận.

Các khoản ở hồ sơ cũ chỉ được liên kết hoặc chuyển phạm vi theo sự kiện có thẩm quyền. Không tự lấy tiền đang thuộc tài khoản khác để xóa số còn mở của hồ sơ chính. Truy vấn lịch sử vẫn phải xác định được một khoản đã thuộc định danh nào, tại thời điểm nào và ai được phép xem quan hệ ánh xạ.

### 7.6. Kết quả có phiên bản mới

Một kết quả `KQ-MO-01-v2` được đơn vị nguồn phát hành thay `v1` có thể chỉ là thay đổi dữ liệu kết quả. Bản thân sự kiện đó không mặc nhiên giảm giá, tạo lại phí, chuyển bên chịu phí hoặc chứng minh tiền nhận mới.

Nếu có ảnh hưởng viện phí, phải có sự kiện điều chỉnh hành chính riêng được xác nhận, liên kết tới căn cứ được phép truy cập. Bộ phận viện phí chỉ đọc cờ và tham chiếu cần thiết; không sửa hay suy luận nội dung chuyên môn để tự điều chỉnh tiền.

### 7.7. Hai người cùng phân bổ một khoản khả dụng

Tại ảnh chụp ban đầu, `NHAN-MO-03` còn khả dụng 150.000 đồng. Hai nhân viên được giao hai hồ sơ phân bổ, mỗi hồ sơ 100.000 đồng, cùng dựa trên ảnh chụp cũ.

Không được chấp nhận cả hai rồi sửa sau. Quy tắc nghiệp vụ là chỉ ghi hiệu lực khi phiên bản khả dụng còn phù hợp; tác vụ thứ hai phải đọc lại và được báo rằng số khả dụng đã thay đổi. Thao tác thất bại không làm phát sinh phân bổ dở dang hoặc thay đổi số dư đã xác nhận.

## 8. Phân quyền, nguồn gốc dữ liệu và lịch sử

### 8.1. Quyền theo công việc, không chỉ theo chức danh

| Vai trò mô phỏng | Được làm trong phạm vi được giao | Không được làm |
|---|---|---|
| Nhân viên viện phí | Xem phần trách nhiệm đã xác nhận cần thiết cho công việc; tiếp nhận hồ sơ xử lý hành chính | Tự xác nhận thực hiện chuyên môn, tự sửa quyền lợi bảo hiểm hoặc xem toàn bộ kết quả |
| Nhân viên đối chiếu | Xem chứng từ mô phỏng đã che phù hợp; đề xuất ghép tiền với căn cứ | Tự tạo bằng chứng tiền nhận hoặc đổi chủ thể chịu phí |
| Người duyệt điều chỉnh | Duyệt loại điều chỉnh trong hạn mức/phạm vi được cấu hình cho bài | Duyệt ngoài phạm vi hoặc xóa lịch sử liên quan |
| Đầu mối bảo hiểm/tài trợ | Xem và xử lý phần thuộc bên mình theo phân công | Xem toàn bộ khoản người bệnh hoặc bên thứ ba khi không cần |
| Người kiểm tra | Xem ảnh chụp, lịch sử và bằng chứng theo quyền | Sửa trực tiếp các bản ghi đã có hiệu lực |
| Người bệnh/đại diện đã xác thực | Chỉ xem bản trình bày phù hợp với quyền đã xác minh | Mặc nhiên xem dữ liệu thô của bên chi trả hoặc người khác |

Quyền cần ràng buộc thêm cơ sở, tài khoản, đối tượng, mục đích sử dụng và thời gian hiệu lực. Phân quyền đọc bằng chứng tách khỏi quyền xem số tổng. Việc được xem khoản còn phải thu không tự cấp quyền xuất toàn bộ danh sách người bệnh.

### 8.2. Hai lớp truy vết khác nhau

**Nguồn gốc nghiệp vụ** trả lời vì sao một con số có mặt: sự kiện nguồn, phiên bản giá, xác nhận trách nhiệm, chứng từ tiền nhận, liên kết phân bổ, quyết định điều chỉnh và ảnh chụp tính toán.

**Nhật ký truy cập/thao tác** trả lời ai đã xem hoặc tác động: chủ thể truy cập, vai trò hiệu lực, thời điểm, đối tượng, loại hành động, mục đích, kết quả cho phép/từ chối và mã liên kết yêu cầu. Không đưa nguyên nội dung kết quả hoặc chi tiết tài khoản thanh toán nhạy cảm vào log chỉ để tiện tìm kiếm.

FHIR R4 mô tả `AuditEvent` cho nhật ký sự kiện bảo mật, đồng thời phân biệt với `Provenance`, vốn ghi nhận bối cảnh hình thành dữ liệu. Hai khía cạnh bổ sung cho nhau, không thay thế lịch sử trách nhiệm và phân bổ của mô hình nội bộ. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html)

Người dùng thông thường không sửa hoặc xóa trực tiếp nhật ký gốc. Việc đảo phân bổ tạo bản ghi mới tham chiếu bản cũ, không sửa số tiền cũ để làm mất đường đi của tiền. Quyền truy cập nhật ký cũng phải bị giới hạn; log không phải một bản sao công khai của hồ sơ người bệnh.

## 9. Đối chiếu và điều kiện hoàn tất xử lý hành chính

### 9.1. Báo cáo phục vụ kiểm soát, không phải danh sách đòi nợ

Báo cáo nội bộ ở một mốc chốt cần nêu rõ:

- Phạm vi cơ sở, tài khoản, tiền tệ, thời điểm chốt và phiên bản dữ liệu.
- Giá trị đủ căn cứ; trách nhiệm đã xác nhận theo từng bên; giá trị chờ xác định bên chịu.
- Tiền nhận ròng được xác nhận, tiền đã phân bổ, tiền chưa phân bổ.
- Số còn phải thu đã xác nhận theo từng bên, không chứa phần chưa xác định trách nhiệm.
- Các ngoại lệ về trùng sự kiện, xung đột định danh, quá phân bổ, thay đổi căn cứ và thiếu quyền xem bằng chứng.
- Người/đơn vị phụ trách xử lý nội bộ và trạng thái tra soát, không tự gửi ra bên ngoài.

Có thể hiển thị thời gian chờ xử lý nội bộ tính từ mốc được định nghĩa rõ. Không tự đặt ngày đến hạn, suy ra quá hạn hoặc gắn chế tài từ ngày hoàn tất dịch vụ. Nếu một quy trình khác cung cấp thời hạn đã được xác nhận, phải lưu nguồn và phiên bản thời hạn đó; nó không làm thay đổi công thức phân bổ.

### 9.2. Không đóng nhầm vì tổng tiền nhìn có vẻ đủ

Với quy ước hoàn tất của tài khoản mô phỏng trong bài, điều kiện là:

1. Không còn căn cứ hành chính mâu thuẫn chưa xử lý.
2. `U = 0`, mọi phần giá trị đã có xác nhận bên chịu hoặc điều chỉnh có hiệu lực.
3. Từng `O_b = 0`, không chỉ tổng cộng bằng 0 do bù trừ sai bên.
4. `H = 0` trong tài khoản, hoặc khoản đã được xử lý ra khỏi phạm vi bằng sự kiện chuyển/hoàn hợp lệ có liên kết đầy đủ.
5. Không còn phân bổ vượt trách nhiệm, tiền âm bất hợp lệ hoặc chênh lệch đối chiếu.
6. Có ảnh chụp cuối và người xác nhận theo thẩm quyền.

Đây là quy ước học tập cho việc “đã xử lý hết khoản mở”, không phải quy định kế toán hay quy định đóng tài khoản của mọi cơ sở. Lượt khám có thể đã kết thúc trong khi tài khoản vẫn có khoản mở; không sửa trạng thái lượt khám để ép hai trạng thái giống nhau.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Lấy ngày hẹn làm mốc tạo khoản phải thu | Tính phí cho dòng chưa có xác nhận hoàn tất hành chính | Chỉ nhận sự kiện nguồn đủ điều kiện và có phiên bản |
| Gắn toàn bộ chênh lệch vào người bệnh | Trộn phần bảo hiểm/tài trợ/chưa xác định | Tách rõ `C_b`, `O_b`, `U` |
| Dùng tiền chưa phân bổ trừ thẳng số dư | Khó xác định tiền thuộc ai, dòng nào | Chỉ giảm khoản mở sau phân bổ hợp lệ có nguồn |
| Coi quyền lợi đã xác nhận là đã nhận tiền | Số tiền thực nhận và số còn mở sai | Lưu hai đầu vào và hai trạng thái độc lập |
| Giảm phí nhưng không xử lý phân bổ cũ | Phân bổ không còn đích hợp lệ hoặc vượt giá trị | Lưu điều chỉnh và đảo/phân bổ lại theo căn cứ được duyệt |
| Gộp hồ sơ rồi cộng lại chứng từ cũ | Ghi trùng giá trị và tiền nhận | Giữ mã chứng từ bất biến, quản lý ánh xạ và lịch sử |
| Cho viện phí đọc toàn bộ kết quả | Mở rộng dữ liệu vượt nhu cầu | Chỉ cung cấp cờ hành chính và tham chiếu giới hạn quyền |
| Xóa bản ghi sai đã có hiệu lực | Mất khả năng giải thích báo cáo quá khứ | Tạo bản ghi đảo/thay thế có liên kết và lịch sử |

## Bài thực hành

Các bài độc lập và đều bắt đầu từ `SNAP-MO-01`, không làm phát sinh giao dịch thật.

### Bài 1. Tiền đã nhận nhưng căn cứ đích còn thiếu

Nhân viên đề xuất dùng toàn bộ 150.000 đồng của `NHAN-MO-03` để đưa phần người bệnh còn mở về 0 vì “cùng tài khoản”. Chưa có tài liệu nào xác nhận nó thanh toán cho khoản người bệnh.

Yêu cầu:

1. Xác định kiểm soát nào chưa đạt.
2. Nêu các số phải giữ nguyên cho đến khi có căn cứ hợp lệ.
3. Liệt kê dữ liệu cần thêm để xử lý nội bộ mà không xem nội dung kết quả.
4. Mô tả thông báo nghiệp vụ không làm người dùng hiểu nhầm là tiền bị mất.

### Bài 2. Xác nhận trách nhiệm một phần

Có đầu vào hợp lệ chỉ xác nhận 120.000 đồng trong 300.000 đồng đang chờ là phần bên tài trợ chịu. Phần 180.000 đồng còn lại chưa xác định. Không có tiền mới.

Hãy lập lại bảng trách nhiệm đã xác nhận, số còn phải thu theo từng bên, phần chờ xác định và tiền chưa phân bổ. Kiểm tra hai đẳng thức của mô hình, đồng thời giải thích vì sao không được phân bổ tự động `NHAN-MO-03` cho phần tài trợ vừa tăng.

### Bài 3. Sự kiện nguồn bị sửa sau khi đã ghi nhận

Nguồn gửi sự kiện mới tham chiếu `HC-MO-02-v1` và yêu cầu làm rõ căn cứ hành chính của dòng B. Chưa có quyết định giảm giá trị hoặc xác nhận tiền hoàn.

Hãy mô tả trạng thái tra soát, các liên kết cần bảo toàn và những số không được tự ý thay đổi. Chỉ ra vì sao sự kiện yêu cầu làm rõ không tự động đồng nghĩa “hủy dịch vụ”, “đã hoàn tiền” hay “xóa khoản còn phải thu”.

### Bài 4. Thiết kế nghiệm thu khi hai thao tác dùng cùng ảnh chụp

Bắt đầu lại từ `SNAP-MO-01`. Nhánh này có thêm căn cứ phân bổ hợp lệ: tối đa 100.000 đồng của `NHAN-MO-03` cho phần người bệnh trên `PHI-MO-04`. Hai nhân viên có quyền cùng đọc số khả dụng 150.000 và khoản đích còn mở 100.000. Họ gửi hai yêu cầu phân bổ khác mã, mỗi yêu cầu 100.000, cùng tham chiếu phiên bản trước thay đổi. Không có đầu vào mới nào khác.

Yêu cầu đầu ra:

1. Viết ít nhất ba tiêu chí Given–When–Then cho: hai yêu cầu cạnh tranh, gửi lại cùng mã yêu cầu đã thành công và người chỉ có quyền đọc thử ghi phân bổ.
2. Tính tổng phân bổ, `H`, khoản còn mở từng bên và `U` sau đúng một yêu cầu thành công.
3. Liệt kê trường lịch sử tối thiểu để kiểm chứng không có phân bổ dở dang hoặc ghi trùng. Không viết mã kết nối thanh toán hay thực hiện giao dịch.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án Bài 1

Chưa đủ căn cứ liên kết tiền nhận với **bên và dòng trách nhiệm đích**; cùng tài khoản chỉ xác định một phần phạm vi. Phải giữ `V = 1.500.000`, các `C_b` lần lượt 400.000/700.000/100.000, các `A_b` 250.000/600.000/0, các `O_b` 150.000/100.000/100.000, `U = 300.000`, `F = 1.000.000`, `H = 150.000`. Chưa có phân bổ mới nên không được tự đưa phần người bệnh về 0.

Dữ liệu cần bổ sung gồm tham chiếu căn cứ đã xác nhận, tiền nguồn và phiên bản khả dụng, tài khoản/tiền tệ, bên chịu và dòng đích, số tiền được phép phân bổ, phạm vi quyền thao tác. Không cần nội dung kết quả. Thông báo phù hợp: “Đã ghi nhận 150.000 đồng tiền mô phỏng chưa phân bổ trong tài khoản. Khoản này chưa làm giảm phần trách nhiệm cụ thể vì còn thiếu căn cứ đích; hồ sơ đang chờ làm rõ nội bộ.”

### Đáp án Bài 2

| Bên | `C_b` | `A_b` | `O_b` |
|---|---:|---:|---:|
| Người bệnh | 400.000 | 250.000 | 150.000 |
| Bảo hiểm | 700.000 | 600.000 | 100.000 |
| Tài trợ | 220.000 | 0 | 220.000 |
| Tổng | 1.320.000 | 850.000 | 470.000 |

`U = 180.000`, `H = 150.000`, `F = 1.000.000`, `V = 1.500.000`. Hai đẳng thức chính vẫn đúng: `1.500.000 = 1.320.000 + 180.000` và `1.000.000 = 850.000 + 150.000`. Kiểm tra chéo: `1.500.000 - 850.000 = 470.000 + 180.000`.

Xác nhận mới chỉ chuyển 120.000 từ phần chưa xác định sang trách nhiệm tài trợ, không tạo tiền nhận hoặc căn cứ đích cho `NHAN-MO-03`. Vì vậy không tự phân bổ khoản tiền đang chờ cho bên tài trợ.

### Đáp án Bài 3

Mở `OPEN_REVIEW` cho hồ sơ tra soát dòng B, giữ tham chiếu sự kiện mới tới `HC-MO-02-v1`, `PHI-MO-02`, `TN-MO-028-v1`, các phân bổ nguồn và ảnh chụp đã phát hành. Lưu nguyên văn ý nghĩa “yêu cầu làm rõ”, người/nguồn gửi, phiên bản, thời điểm và kết quả tiếp nhận trong phạm vi được phép. Các thay đổi tiếp theo trên dòng cần qua cổng tra soát; không coi nguồn mới là xác nhận giảm phí.

Chưa có quyết định thay thế giá trị hoặc tiền hoàn nên giữ toàn bộ số tại `SNAP-MO-01`: `V = 1.500.000`, tổng `C_b = 1.200.000`, tổng `A_b = 850.000`, tổng `O_b = 350.000`, `U = 300.000`, `F = 1.000.000`, `H = 150.000`. Trên màn hình hiện cờ đang tra soát và tham chiếu tới ảnh chụp, không tự xóa dòng hoặc đảo tiền. Yêu cầu giải thích căn cứ không xác nhận hủy, giảm, hoàn hay miễn phần còn mở; những thay đổi đó cần đầu vào riêng đã được xác nhận.

### Đáp án Bài 4

Các tiêu chí nghiệm thu tối thiểu:

- **Given** hai yêu cầu khác mã cùng dựa trên phiên bản cũ; **When** một yêu cầu đã ghi hiệu lực; **Then** chỉ có một phân bổ 100.000, yêu cầu kia bị báo phiên bản/số khả dụng hoặc khoản đích đã thay đổi và phải đọc lại, không ghi một phần tự động.
- **Given** một mã yêu cầu đã thành công với dữ liệu không đổi; **When** gửi lại đúng mã đó; **Then** trả cùng mã phân bổ đã có, không tạo dòng tiền hay phân bổ thứ hai.
- **Given** người thao tác chỉ có quyền đọc; **When** yêu cầu ghi phân bổ; **Then** từ chối dù còn tiền và còn khoản đích, không đổi số và lưu quyết định từ chối theo chính sách nhật ký.

Sau một yêu cầu thành công, tổng `A_b = 950.000`, `H = 50.000`; các `O_b` người bệnh/bảo hiểm/tài trợ lần lượt 50.000/100.000/100.000; `U = 300.000`. Trách nhiệm và `V` không đổi vì đây là phân bổ, không phải điều chỉnh giá trị. Đối chiếu: `1.000.000 = 950.000 + 50.000` và `1.500.000 - 950.000 = 250.000 + 300.000`.

Lịch sử cần mã yêu cầu, mã phân bổ nếu thành công, mã tiền nguồn, dòng và bên đích, số tiền/tiền tệ, tham chiếu căn cứ, phiên bản trước/sau, người và phạm vi quyền, thời điểm, kết quả cùng lý do từ chối nếu có. Một kết quả ghi hiệu lực phải khớp đồng thời với cập nhật khả dụng và khoản đích; yêu cầu thất bại không có phân bổ hiệu lực. Không đưa nội dung kết quả chuyên môn hoặc thông tin thanh toán thật vào log.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lịch hẹn đã qua giờ không đủ để tạo giá trị đủ căn cứ trong mô hình thu sau thực hiện?
2. Phần `U` và tiền `H` cùng đang chờ xử lý, nhưng khác nhau ở điểm nào về bằng chứng đã có?
3. Người nộp tiền, bên chịu trách nhiệm đã xác nhận và người sử dụng dịch vụ có bắt buộc là một chủ thể không?
4. Nếu chỉ nhìn thấy `O_b = 0` cho tất cả các bên, còn có thể chưa đạt quy ước hoàn tất phạm vi vì những nhóm nào?
5. Vì sao lịch sử nguồn hình thành con số không thay thế nhật ký ai đã xem hoặc thay đổi con số đó?
6. Khi có `KQ-MO-01-v2`, vì sao bộ phận viện phí không tự tạo dòng phí mới hoặc giảm phần còn phải thu?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lịch hẹn là dự kiến; bài chỉ nhận xác nhận hoàn tất hành chính từ nguồn có thẩm quyền cùng căn cứ giá và định danh phù hợp. Không suy ra hoàn tất từ thời gian đã trôi hoặc dùng lịch hẹn để thay xác nhận nguồn.
2. `U` là giá trị dịch vụ chưa có xác nhận bên chịu; `H` đã có tiền nhận được xác nhận nhưng chưa có liên kết phân bổ hợp lệ. Chúng cần hai loại bằng chứng bổ sung khác nhau nên không bù trừ để che thiếu căn cứ.
3. Không. Một chủ thể có thể nộp thay một chủ thể khác, nhưng quan hệ và phạm vi sử dụng tiền phải có căn cứ đã xác nhận; tên người nộp không tự quyết định bên/dòng đích.
4. Vẫn có thể còn `U`, `H`, tra soát chưa giải quyết hoặc chênh lệch/thiếu bằng chứng cuối phạm vi. Quy ước hoàn tất trong bài kiểm tra tất cả nhóm và ảnh chụp cuối, không chỉ tổng khoản trách nhiệm còn mở.
5. Nguồn gốc giải thích vì sao số được hình thành theo phiên bản đó; nhật ký truy cập giải thích ai đã làm gì và được phép hay bị từ chối. Cần cả hai để giải thích số và kiểm soát sử dụng dữ liệu, nhưng không sao chép hồ sơ nhạy cảm vào log.
6. Phiên bản kết quả là đối tượng độc lập. Chỉ khi luồng riêng cung cấp điều chỉnh hành chính đã được xác nhận mới xét ảnh hưởng viện phí; viện phí không suy luận nội dung chuyên môn hoặc coi phiên bản mới là một lần dịch vụ mới.

</details>

## Checklist trước khi xuất bản

- [ ] Kiểm tra định danh hồ sơ, lịch hẹn, lượt, yêu cầu, sự kiện hành chính và kết quả là các đối tượng riêng, có liên kết truy nguồn đúng.
- [ ] Xác minh mỗi dòng đủ căn cứ có khóa nguồn, phiên bản và quy tắc giá mô phỏng; sự kiện nhận lại không tạo dòng thứ hai.
- [ ] Tái tính `V = tổng C_b + U` tại cùng tài khoản, VND, mốc chốt và bộ phiên bản.
- [ ] Tái tính từng `O_b = C_b - A_b` và kiểm tra cả ở dòng đích; không dùng số tổng che phân bổ vượt một dòng.
- [ ] Tái tính `F = tổng A_b + H`; tiền chưa biết tài khoản không bị nhét vào `H` của tài khoản tùy ý.
- [ ] Xác nhận màn hình và báo cáo giữ riêng khoản trách nhiệm còn mở, phần chờ xác định bên chịu và tiền chưa phân bổ.
- [ ] Kiểm chứng đầu vào xác nhận trách nhiệm không bị ghi nhầm thành tiền nhận; thay đổi trách nhiệm không tự sinh phân bổ.
- [ ] Chạy lại nhánh giảm dòng đã có phân bổ: giữ bản cũ, đảo đúng liên kết và chỉ phân bổ lại khi có căn cứ riêng.
- [ ] Kiểm chứng hai yêu cầu cạnh tranh chỉ dùng tiền khả dụng một lần; gửi lại cùng mã không tạo phân bổ trùng.
- [ ] Thử vai trò chỉ đọc và bằng chứng ngoài phạm vi: từ chối thao tác/mở dữ liệu, không thay đổi số hoặc lộ nội dung kết quả trong log.
- [ ] Đối chiếu riêng từng nhánh ngoại lệ từ `SNAP-MO-01`; gộp hồ sơ hoặc kết quả mới không tự cộng lại phí, tiền hay thay đổi trách nhiệm.
- [ ] Ghi rõ điều kiện hoàn tất chỉ là quy ước của mô hình giả lập; không tạo giao dịch, nhắc thu, hạn trả, chế tài hoặc suy diễn quyền lợi và quyết định chuyên môn.

## Ghi nhớ

Điểm cốt lõi: **phần trách nhiệm đã xác nhận chưa được phân bổ tiền, phần chưa xác định bên chịu và tiền chưa phân bổ là ba loại khoản mở khác nhau**. Chỉ khi giữ được sự tách biệt và nguồn gốc của chúng, hệ thống mới giải thích đúng khoản còn phải thu sau xác nhận hoàn tất hành chính.

## Tài liệu tham khảo

Các nguồn dưới đây giải thích các khái niệm trao đổi dữ liệu liên quan. Công thức, trạng thái nội bộ và bộ số giả lập trong bài là thiết kế giảng dạy, không phải quy định thanh toán hoặc yêu cầu pháp lý do các chuẩn này đặt ra.

- [HL7 FHIR R4: ChargeItem](https://hl7.org/fhir/R4/chargeitem.html): tách dữ liệu hành chính phục vụ tính phí khỏi bản thân giao dịch tiền.
- [HL7 FHIR R4: Account](https://hl7.org/fhir/R4/account.html): điểm liên kết cho việc theo dõi phí, tiền và các bên chịu trách nhiệm; không thay thế bộ máy tính số dư nội bộ.
- [HL7 FHIR R4: PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html): đối chiếu khoản tiền và các mục được thanh toán, tách khỏi thông tin xét duyệt quyền lợi.
- [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html): sự kiện nhật ký bảo mật và mối liên hệ với nguồn gốc dữ liệu.
