# Chuyển khoản phí ghi nhầm lượt khám với chứng từ điều chỉnh

> **Trọng tâm bài học:** Sửa khoản phí gắn sai lượt khám bằng một chuỗi có thể truy ngược từ chứng cứ dịch vụ đến chứng từ, bản đảo và bản ghi nhận lại, đồng thời đối chiếu phần từng bên chịu. **Nguyên tắc cốt lõi:** Giữ nguyên bản ghi lịch sử, chỉ cho nhóm đã được duyệt và kiểm tra toàn vẹn tác động số dư; sửa phân bổ khoản thu không làm phát sinh tiền thu hoặc tiền hoàn mới.

> **Phạm vi bài học:** “Chuyển khoản phí” trong bài là sửa việc gắn một khoản phí vào sai **lượt khám** bằng các bản ghi đảo và ghi nhận lại có liên kết. Đây là mô hình sổ theo dõi nghiệp vụ **giả lập**, không phải chuyển khoản ngân hàng, chuyển tiền giữa người bệnh, hoàn tiền hay hướng dẫn điều chỉnh hóa đơn theo pháp luật. Toàn bộ mã, số tiền và quy tắc duyệt dưới đây được đặt ra để học phân tích nghiệp vụ; không dùng hồ sơ, tài khoản hay giao dịch thật.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt hồ sơ, lịch hẹn, lượt khám, chỉ định, sự kiện thực hiện, kết quả, khoản phí và khoản thu khi xác định phạm vi sửa sai.
- Lập chứng từ nội bộ liên kết bản gốc, cặp đảo/ghi nhận lại phí và cặp sửa phân bổ thu, không sửa đè lịch sử.
- Tính và đối chiếu phí thuần, phần người bệnh/bảo hiểm chịu, khoản thu đã phân bổ và công nợ trước/sau điều chỉnh.
- Thiết kế điều kiện duyệt, quyền truy cập hai lượt và kiểm tra phiên bản để ngăn ghi trùng hoặc ghi nhận một phần.
- Kiểm chứng nhánh phí trùng, quyền lợi thay đổi, gửi lại lệnh và kỳ bị khóa; xác định lúc phải dừng luồng sửa liên kết thuần túy.

## 1. Vấn đề cần giải quyết

Một người bệnh có thể có nhiều lượt khám. Nhân viên đang mở lượt A nhưng chọn khoản dịch vụ thuộc lượt B. Kết quả là dịch vụ đã có căn cứ thực hiện ở B, còn khoản phí lại xuất hiện trong bảng kê A. Nếu chỉ đổi `encounter_id` của dòng phí, tổng tiền toàn cơ sở có thể vẫn đúng nhưng lịch sử A bị viết lại, báo cáo đã xuất khó giải thích và người kiểm tra không biết ai đã chuyển, chuyển vì sao, căn cứ nào cho phép.

Bài học tập trung vào yêu cầu nghiệp vụ sau:

- Xác định đúng khoản phí sai, lượt nguồn và lượt đích từ chứng cứ vận hành.
- Phân biệt điều chỉnh khoản phải thu với phân bổ khoản đã thu và với dòng tiền thực tế.
- Tạo chứng từ nội bộ ghi rõ bản ghi gốc, bản ghi đảo và bản ghi ghi nhận lại.
- Giữ lịch sử, phân tách người đề nghị và người duyệt, ngăn điều chỉnh lặp hoặc chỉ thành công một nửa.
- Kiểm chứng số tiền từng bên chịu trước và sau điều chỉnh.

Kiến thức chung về phân tích yêu cầu, quy trình hoặc mô hình dữ liệu đã có trong BUSINESS_ANALYSIS. Ở đây chỉ xét cách áp dụng vào vận hành viện phí và các đối tượng y tế liên quan; không suy luận chẩn đoán, chỉ định chuyên môn hay cách điều trị.

## 2. Xác định đúng đối tượng trước khi sửa phí

| Đối tượng | Vai trò trong tình huống | Điều không được suy ra tự động |
|---|---|---|
| Hồ sơ người bệnh | Định danh người được cung cấp dịch vụ | Cùng người bệnh không có nghĩa mọi phí được tùy ý chuyển giữa các lượt |
| Lịch hẹn | Kế hoạch đến cơ sở theo thời điểm, nguồn đặt và tài nguyên | Một lịch hẹn chưa chứng minh dịch vụ đã thực hiện; lịch trùng chưa chứng minh phí trùng |
| Lượt khám | Ngữ cảnh tiếp nhận, tổ chức dịch vụ và theo dõi công nợ | Lượt đang mở trên màn hình chưa chắc là lượt sở hữu khoản phí |
| Chỉ định/yêu cầu dịch vụ | Căn cứ yêu cầu một dịch vụ, có liên kết lượt phù hợp | Không sửa liên kết chỉ định chỉ để hợp thức hóa một dòng phí sai |
| Sự kiện cung cấp dịch vụ | Căn cứ vận hành rằng đơn vị dịch vụ đã ghi nhận công việc | Không tạo sự kiện thực hiện mới chỉ vì chuyển phí |
| Kết quả | Đầu ra của dịch vụ, có thể có nhiều phiên bản | Sửa phí không làm thay đổi nội dung hoặc phiên bản kết quả |
| Khoản phí | Giá trị được ghi nhận cho một sự kiện tính phí | Khoản phí không đồng nghĩa tiền đã vào quỹ/ngân hàng |
| Khoản thu và phân bổ thu | Khoản thu ghi nhận việc nhận tiền; phân bổ chỉ rõ tiền đó đang bù trừ nghĩa vụ nào | Đổi phân bổ không tạo thêm khoản thu, không chứng minh đã hoàn tiền |
| Chứng từ điều chỉnh nội bộ | Hồ sơ phê duyệt và liên kết các bản ghi sửa sai | Không tự thay thế hóa đơn, chứng từ thu, hồ sơ bảo hiểm hay văn bản pháp lý |

Trong ca chính, chỉ liên kết **phí và phân bổ thu nội bộ** bị sai. Hồ sơ người bệnh, lượt khám, chỉ định, sự kiện thực hiện và kết quả đều đã đúng. Nếu chứng cứ cho thấy chính chỉ định hoặc kết quả cũng bị gắn sai lượt, phải mở quy trình sửa dữ liệu tương ứng; chức năng chuyển phí không được tự sửa tất cả đối tượng liên quan.

HL7 FHIR R4 tách `ChargeItem` khỏi giao dịch tài chính thực tế và cho phép nó tham chiếu ngữ cảnh lượt khám/tài khoản. Đây là cơ sở tham khảo để tránh đồng nhất dữ liệu dịch vụ với dòng tiền. [HL7 FHIR R4 — ChargeItem](https://hl7.org/fhir/R4/chargeitem.html).

## 3. Khi nào được dùng luồng điều chỉnh này?

### 3.1. Điều kiện của ca học tập

Luồng thông thường chỉ được áp dụng khi đồng thời thỏa mãn các giả định sau:

1. Hai lượt đã được xác minh thuộc cùng hồ sơ giả lập, cùng đơn vị quản lý viện phí và cùng đồng tiền.
2. Có căn cứ xác nhận khoản phí thuộc lượt đích, không chỉ dựa vào tên người bệnh hoặc thời điểm gần nhau.
3. Dịch vụ thực sự tồn tại, chưa bị hủy và chưa được ghi phí hiệu lực ở lượt đích cho cùng sự kiện tính phí.
4. Chỉ sai liên kết lượt của khoản phí; mã dịch vụ, số lượng, đơn giá và phần từng bên chịu không thay đổi.
5. Kỳ theo dõi nội bộ còn mở; dữ liệu chưa phát hành hóa đơn pháp lý, chưa gửi hồ sơ yêu cầu chi trả ra ngoài.
6. Khoản thu liên quan, nếu có, được xác minh đúng người nộp và đúng nghĩa vụ dịch vụ; việc sai nằm ở phân bổ nội bộ theo lượt.
7. Có người đề nghị, người duyệt khác nhau và quyền truy cập đủ để xem cả nguồn lẫn đích.

Các điều kiện này là **quy ước thiết kế cho bài học**, không phải quy tắc mặc định của mọi bệnh viện hoặc yêu cầu pháp luật.

### 3.2. Những tình huống phải tách luồng

| Phát hiện | Cách phân loại nghiệp vụ |
|---|---|
| Lượt đích thuộc người bệnh khác | Dừng luồng thông thường, chuyển kiểm tra định danh và người có thẩm quyền; không tự chuyển công nợ/tiền giữa hai người |
| Hồ sơ trùng chưa được xác minh | Chờ quy trình xử lý hồ sơ trùng có duyệt và lưu vết; không dùng chuyển phí để thay thế gộp hồ sơ |
| Dịch vụ không thực hiện hoặc đã hủy | Xét quy trình hủy phí, xử lý phần đã thu nếu có; không ghi nhận lại sang lượt khác |
| Cùng sự kiện tính phí đã có phí hợp lệ ở đích | Chặn nguy cơ tính hai lần; kiểm tra phí trùng thay vì tiếp tục ghi nhận lại |
| Thay đổi lượt làm thay đổi điều kiện quyền lợi hoặc bên chịu phí | Tách thẩm định quyền lợi và tính lại phí; không sao chép nguyên phân bổ cũ |
| Có hóa đơn đã phát hành, kỳ đã khóa hoặc hồ sơ đã gửi bên chi trả | Tạm dừng và chuyển đầu mối phụ trách để xác định quy trình bổ sung; chứng từ nội bộ chưa đủ điều kiện đóng hồ sơ |
| Cần trả tiền cho người nộp hoặc thu thêm tiền | Tạo yêu cầu thu/hoàn riêng theo thẩm quyền; không ghi nhận dòng tiền chỉ từ thao tác sửa liên kết |

## 4. Chứng từ điều chỉnh phải mô tả điều gì?

Không chỉ lưu một dòng “đã chuyển sang lượt B”. Hồ sơ điều chỉnh cần đủ để người kiểm tra tái dựng quá trình mà không phải hỏi lại người thao tác.

### 4.1. Phần đầu chứng từ

- Mã yêu cầu và mã chứng từ nội bộ duy nhất.
- Loại lỗi: `WRONG_ENCOUNTER`, nghĩa là phí gắn sai lượt trong mô hình học tập.
- Mã hồ sơ người bệnh; mã lượt nguồn và lượt đích; đơn vị quản lý.
- Lý do cụ thể, người phát hiện, thời điểm phát hiện và thời điểm ghi nhận điều chỉnh.
- Tham chiếu chứng cứ tối thiểu: chỉ định, sự kiện thực hiện và xác nhận hành chính cần thiết. Không sao chép nội dung kết quả chuyên môn nếu không cần cho việc xác minh liên kết.
- Người lập, người duyệt, quyết định duyệt hoặc từ chối và căn cứ quyết định.
- Phiên bản dữ liệu được dùng khi duyệt; trạng thái kỳ, hóa đơn và yêu cầu chi trả tại thời điểm kiểm tra.

### 4.2. Chi tiết và liên kết

| Trường minh họa | Ý nghĩa |
|---|---|
| `original_charge_id` | Bản ghi phí đã được ghi nhầm, giữ nguyên mã và nội dung lịch sử |
| `reversal_entry_id` | Bản ghi giảm nghĩa vụ ở lượt nguồn, liên kết trực tiếp bản gốc |
| `repost_entry_id` | Bản ghi tăng nghĩa vụ ở lượt đích, liên kết cùng hồ sơ điều chỉnh |
| `service_event_id` | Sự kiện tính phí thực sự, dùng đối chiếu chống ghi trùng |
| `old_payer_split`, `new_payer_split` | Phần người bệnh, bảo hiểm giả lập và bên khác chịu, nếu có |
| `receipt_id` | Khoản thu gốc không đổi, nếu cần sửa phân bổ của khoản đã thu |
| `allocation_reversal_id`, `allocation_repost_id` | Cặp bản ghi giảm phân bổ ở nguồn và tăng phân bổ ở đích |
| `expected_versions` | Phiên bản dự kiến của phí và phân bổ để phát hiện thay đổi cạnh tranh |
| `idempotency_key` | Khóa nhận diện cùng một lệnh ghi nhận để gửi lại không phát sinh thêm cặp điều chỉnh |
| `posted_at`, `effective_at` | Lúc hệ thống ghi nhận và mốc có hiệu lực theo quy ước nội bộ; không sửa mốc lịch sử gốc để che lần điều chỉnh |

Các tên trường và trạng thái trong bài là mô hình nội bộ minh họa, không phải cấu trúc tài nguyên FHIR chuẩn hoặc mẫu chứng từ có giá trị pháp lý. Phân bổ trách nhiệm và tính số dư cần được định nghĩa trong hệ thống viện phí; tài nguyên `Account` trong FHIR R4 không tự cung cấp toàn bộ phép tính đó. [HL7 FHIR R4 — Account](https://hl7.org/fhir/R4/account.html).

## 5. Quy trình từ phát hiện đến đối chiếu

```mermaid
flowchart TD
    A[Phát hiện phí sai lượt] --> B[Lập yêu cầu và gắn chứng cứ]
    B --> C{Đúng phạm vi sửa liên kết?}
    C -->|Không hoặc thiếu chứng cứ| X[Tạm dừng hoặc chuyển quy trình phù hợp]
    C -->|Có| D[Đối chiếu người bệnh, lượt, dịch vụ và bên chịu phí]
    D --> E[Người độc lập xem trước tác động và duyệt]
    E --> F{Phiên bản và điều kiện còn hợp lệ?}
    F -->|Không| G[Đánh giá lại, cần duyệt lại nếu nội dung đổi]
    G --> D
    F -->|Có| H[Ghi nhóm đảo và ghi nhận lại có liên kết]
    H --> I[Đối chiếu phí, phân bổ thu và công nợ]
    I --> J{Các hệ thống liên quan đã xác nhận?}
    J -->|Chưa| K[Chờ đối chiếu, không đóng hồ sơ]
    K --> J
    J -->|Đã khớp| L[Đóng hồ sơ điều chỉnh, giữ lịch sử]
```

### Bước 1: Tiếp nhận và khoanh vùng

Nhân viên viện phí lập yêu cầu từ mã dòng phí, không chỉ từ tổng tiền trên màn hình. Giao diện phải hiện rõ mã người bệnh, mã lượt nguồn, lượt đích và dịch vụ để người kiểm tra không chọn nhầm một lần nữa. Yêu cầu còn thiếu chứng cứ được lưu nháp, chưa tác động số dư.

### Bước 2: Đối chiếu liên kết vận hành

Xác minh chuỗi `người bệnh → lượt đích → chỉ định → sự kiện thực hiện`. Kết quả, nếu có, chỉ được đối chiếu mã liên kết cần thiết. Kiểm tra thêm khoản phí đang bị tranh chấp, bị hủy, đã có điều chỉnh hay đang nằm trong một yêu cầu khác. Thời điểm dịch vụ và thời điểm tiếp nhận giúp tìm bất thường nhưng không tự quyết định lượt đúng.

### Bước 3: Xem trước tác động

Bản xem trước hiển thị tách biệt:

- Nghĩa vụ tại nguồn giảm bao nhiêu, tại đích tăng bao nhiêu.
- Người bệnh và từng bên chi trả bị tác động bao nhiêu.
- Khoản đã thu nào giữ nguyên và phân bổ nào cần thay đổi.
- Tổng tiền toàn ca, tiền đã nhận, tiền còn phải thu trước/sau.
- Tình trạng hóa đơn, yêu cầu chi trả và kỳ liên quan.

Người duyệt không chỉ kiểm tra tổng nguồn giảm bằng tổng đích tăng. Một chứng từ vẫn có thể cân tổng nhưng sai mã người bệnh, sai dịch vụ hoặc sai bên chịu phí.

### Bước 4: Duyệt và tái kiểm tra ngay trước ghi nhận

Người duyệt khác người lập xác nhận nội dung cụ thể, không phê duyệt một yêu cầu còn có thể thay đổi tùy ý. Sau khi duyệt, đổi lượt đích, số tiền, danh sách dòng hoặc phần bên chịu phí phải tạo phiên bản yêu cầu mới và duyệt lại.

Ngay trước ghi nhận, hệ thống kiểm tra lại phiên bản và các điều kiện hiện hành. Nếu một nhân viên khác đã thu tiền, điều chỉnh phí, phát hành chứng từ hoặc khóa kỳ sau lúc xem trước, không dùng bản duyệt cũ để ghi đè dữ liệu mới.

### Bước 5: Ghi nhóm điều chỉnh

Trong sổ nội bộ của ca học tập, nhóm ghi nhận phải có tính toàn vẹn: cặp đảo/ghi nhận lại phí và cặp sửa phân bổ thu liên quan hoặc cùng có hiệu lực, hoặc chưa cặp nào có hiệu lực. Các bản ghi ở trạng thái chuẩn bị không được làm thay đổi số dư sử dụng để thu tiền.

Nếu hệ thống tích hợp nhiều phần mềm và không thể cam kết đồng thời tất cả hệ thống, cần trạng thái chờ xác nhận, hàng đợi có nhận diện chống trùng và cơ chế đối chiếu. Ghi thành công tại phần mềm viện phí không đủ để tuyên bố mọi nơi đã cập nhật. Không mở lại thao tác thu dựa trên một ảnh dữ liệu đang lệch.

### Bước 6: Đối chiếu và đóng

Kiểm tra số dư nguồn, đích, tổng ca, phần từng bên và phân bổ khoản thu. Lưu kết quả đối chiếu cùng chứng từ. Chỉ đóng khi không còn sai lệch và các đầu ra liên quan đã xác nhận phiên bản phù hợp. Bảng kê nội bộ có phiên bản mới; phiên bản đã từng xuất vẫn tra cứu được với dấu chỉ dẫn có điều chỉnh.

## 6. Sản phẩm mẫu: ca giả lập phí 500.000 đồng ở sai lượt

### 6.1. Dữ kiện đầy đủ

Cơ sở mô phỏng `CS-DEMO` quản lý một hồ sơ `NB-DEMO-027` có hai lượt `LK-A` và `LK-B`. Chỉ định `CD-B-01` và sự kiện cung cấp dịch vụ `SK-B-01` đều thuộc `LK-B`. Mã dịch vụ giả lập `DV-HC-01` có số lượng 1, đơn giá 500.000 đồng. Dòng phí `PHI-001` được nhập nhầm vào `LK-A`.

Giả định quyền lợi nội bộ đã được xác minh cho ca học tập: người bệnh chịu 150.000 đồng, quỹ bảo hiểm giả lập `BH-DEMO` chịu 350.000 đồng. Việc sửa lượt không đổi điều kiện phân bổ này. Đây không phải tỷ lệ bảo hiểm áp dụng thực tế.

Khoản thu `THU-001` là 150.000 đồng do chính người bệnh giả lập nộp cho dịch vụ `SK-B-01`, đã được ghi nhận đúng người nộp nhưng phân bổ nhầm vào nghĩa vụ tại `LK-A`. Bảo hiểm chưa trả tiền. Không có phí, thu, giảm trừ hay hoàn tiền nào khác trong ca. Hai lượt cùng đơn vị, cùng VND, kỳ còn mở, chưa phát hành hóa đơn pháp lý và chưa gửi yêu cầu chi trả. Các giả định này cho phép xét một trường hợp sửa liên kết thuần túy.

### 6.2. Ảnh trước điều chỉnh

| Chỉ tiêu, đơn vị: đồng | LK-A | LK-B | Tổng ca |
|---|---:|---:|---:|
| Phí thuần đang ghi nhận | 500.000 | 0 | 500.000 |
| Phần người bệnh chịu | 150.000 | 0 | 150.000 |
| Phần BH-DEMO chịu | 350.000 | 0 | 350.000 |
| Thu người bệnh đã phân bổ | 150.000 | 0 | 150.000 |
| Thu bảo hiểm đã phân bổ | 0 | 0 | 0 |
| Người bệnh còn phải trả | 0 | 0 | 0 |
| Bảo hiểm còn phải trả | 350.000 | 0 | 350.000 |

Tổng toàn ca nhìn có vẻ đúng, nhưng báo cáo theo lượt sai. `LK-A` mang một nghĩa vụ không thuộc nó; `LK-B` không thể hiện dịch vụ đã cung cấp.

### 6.3. Chứng từ ADJ-DEMO-010

Nhân viên `NV-LAP-01` lập, nhân viên độc lập `NV-DUYET-02` duyệt chứng từ nội bộ `ADJ-DEMO-010`. Hệ thống tạo các dòng dưới đây. Dấu dương nghĩa là tăng giá trị của sổ theo dõi tương ứng; dấu âm là giảm. Đây không phải ký hiệu Nợ/Có của một hệ thống kế toán pháp định.

**Sổ phí và nghĩa vụ:**

| Bản ghi | Lượt | Phí | Người bệnh chịu | BH-DEMO chịu | Liên kết |
|---|---|---:|---:|---:|---|
| `PHI-001`, bản gốc giữ nguyên | LK-A | +500.000 | +150.000 | +350.000 | SK-B-01; nhập nhầm lượt |
| `DAO-PHI-001`, thêm mới | LK-A | -500.000 | -150.000 | -350.000 | Đảo PHI-001, ADJ-DEMO-010 |
| `GHI-PHI-002`, thêm mới | LK-B | +500.000 | +150.000 | +350.000 | Ghi nhận lại PHI-001, ADJ-DEMO-010, SK-B-01 |

**Sổ phân bổ khoản đã thu:**

| Bản ghi phân bổ | Lượt | Số tiền | Khoản thu gốc | Liên kết |
|---|---|---:|---|---|
| `PB-001`, bản gốc giữ nguyên | LK-A | +150.000 | THU-001 | Phân bổ cũ |
| `DAO-PB-001`, thêm mới | LK-A | -150.000 | THU-001 | Đảo PB-001 trong ADJ-DEMO-010 |
| `GHI-PB-002`, thêm mới | LK-B | +150.000 | THU-001 | Phân bổ lại trong ADJ-DEMO-010 |

`THU-001` vẫn là một khoản thu 150.000 đồng duy nhất. Không sửa số tiền, người nộp hoặc thời điểm nhận tiền trên bản ghi gốc. Hai dòng sửa phân bổ không phải một khoản chi 150.000 đồng rồi một khoản thu 150.000 đồng khác.

### 6.4. Kết quả cần đạt

| Chỉ tiêu, đơn vị: đồng | LK-A sau sửa | LK-B sau sửa | Tổng ca sau sửa |
|---|---:|---:|---:|
| Phí thuần | 0 | 500.000 | 500.000 |
| Phần người bệnh chịu | 0 | 150.000 | 150.000 |
| Phần BH-DEMO chịu | 0 | 350.000 | 350.000 |
| Thu người bệnh đã phân bổ | 0 | 150.000 | 150.000 |
| Thu bảo hiểm đã phân bổ | 0 | 0 | 0 |
| Người bệnh còn phải trả | 0 | 0 | 0 |
| Bảo hiểm còn phải trả | 0 | 350.000 | 350.000 |

Các phép đối chiếu độc lập:

```text
Phí thuần LK-A = 500.000 - 500.000 = 0
Phí thuần LK-B = 500.000
Tổng phí thuần = 500.000 - 500.000 + 500.000 = 500.000

Trách nhiệm người bệnh = 150.000 - 150.000 + 150.000 = 150.000
Trách nhiệm BH-DEMO = 350.000 - 350.000 + 350.000 = 350.000
150.000 + 350.000 = 500.000

Tổng phân bổ THU-001 = 150.000 - 150.000 + 150.000 = 150.000
Người bệnh còn phải trả tại LK-B = 150.000 - 150.000 = 0
BH-DEMO còn phải trả tại LK-B = 350.000 - 0 = 350.000
Tiền đã nhận trong ca vẫn là 150.000; tiền hoàn phát sinh = 0.
```

Công thức số dư trong ca này đơn giản vì không có tạm ứng chưa phân bổ, giảm trừ, thanh toán một phần hoặc nhiều quỹ cùng chi trả. Không mang nguyên công thức sang ca có các yếu tố đó mà chưa bổ sung mô hình.

### 6.5. Lưu lịch sử mà không đếm hai lần

Hệ thống có thể gắn nhãn bản gốc “đã có điều chỉnh liên kết” để người dùng hiểu lịch sử. Nhãn này không được làm mất bản gốc khỏi phép tính rồi lại cộng thêm dòng âm. Nếu chọn mô hình cộng các dòng có dấu như bài này, số dư tính từ **mọi dòng đã có hiệu lực**: gốc, đảo và ghi nhận lại. Không đồng thời loại bản gốc 500.000 đồng và cộng dòng đảo -500.000 đồng, vì sẽ trừ hai lần.

Màn hình hiện tại có thể chỉ trình bày khoản phí thuần còn hiệu lực ở `LK-B`, nhưng phải có chức năng mở chuỗi `PHI-001 → ADJ-DEMO-010 → DAO-PHI-001/GHI-PHI-002`. Màn hình lịch sử và báo cáo hiện tại cần được ghi nhãn rõ để không khiến người dùng tưởng dịch vụ phát sinh hai lần.

### 6.6. Vì sao chọn các điểm thiết kế này?

1. **Bám sự kiện dịch vụ thay vì chỉ bám người bệnh:** `SK-B-01` và `CD-B-01` xác nhận căn cứ ở `LK-B`; cùng mã hồ sơ hoặc cùng số tiền chưa đủ để chọn đích. Nhờ vậy sửa phí không trở thành cách hợp thức hóa việc đặt trùng lịch hay dịch vụ trùng.
2. **Tách nghĩa vụ, phân bổ thu và tiền nhận:** Ba loại giá trị trả lời ba câu hỏi khác nhau. Chỉ chuyển phí sẽ khiến B bị đòi lại 150.000 đồng, còn tạo khoản thu mới sẽ ghi nhận tiền hai lần; cặp sửa phân bổ giải quyết sai liên kết mà vẫn giữ đúng `THU-001`.
3. **Một nhóm có hiệu lực kèm kiểm tra phiên bản:** Trong ca này phải thêm đủ hai dòng phí và hai dòng phân bổ, không để một nửa nhóm tác động số dư. Người duyệt chấp thuận một ảnh dữ liệu cụ thể; phiên bản đổi thì đánh giá lại thay vì dùng phê duyệt cũ.
4. **Đóng sau đối chiếu, không đóng ngay sau lưu:** Chứng từ, số dư và báo cáo theo lượt có thể không cập nhật cùng lúc. Chỉ xác nhận hoàn tất khi đầu ra liên quan khớp phiên bản, đồng thời vẫn truy được ảnh trước sửa để giải thích chênh lệch báo cáo.

### 6.7. Nhánh ngoại lệ đầu-cuối: kỳ bị khóa sau khi duyệt

Giả sử `ADJ-DEMO-010` đã được duyệt theo ảnh trước điều chỉnh ở mục 6.2 nhưng **chưa ghi nhận**. Ngay trước lệnh ghi nhóm, bộ phận được phân quyền khóa kỳ của `LK-A`. Kiểm tra hiện hành phát hiện điều kiện “kỳ còn mở” không còn đúng, dù nội dung duyệt chưa bị sửa.

Kết quả mong đợi là yêu cầu ở trạng thái nội bộ “tạm dừng do điều kiện thay đổi”, lưu lý do và thời điểm kiểm tra; không thêm dòng điều chỉnh có hiệu lực, không chuyển phân bổ và không đóng hồ sơ. Ảnh số dư vẫn như mục 6.2: A có phí 500.000 đồng, phân bổ thu 150.000 đồng, bảo hiểm còn phải trả 350.000 đồng; B vẫn bằng 0. Hệ thống không tự mở khóa kỳ, không ghi lùi ngày và không coi chứng từ này là căn cứ sửa hóa đơn. Đầu mối kiểm soát xem xét luồng phù hợp ngoài ca thông thường; chỉ lập lại bản xem trước và duyệt theo điều kiện hợp lệ sau đó, không tự dùng lại bản duyệt cũ.

## 7. Quyền thao tác và dữ liệu được xem

| Vai trò minh họa | Được làm | Giới hạn |
|---|---|---|
| Nhân viên viện phí được phân công | Xem thông tin định danh tối thiểu, lập yêu cầu, xem tác động | Không tự duyệt yêu cầu của mình; không sửa bản ghi đã có hiệu lực |
| Đầu mối đơn vị cung cấp dịch vụ | Xác nhận mã chỉ định, lượt và sự kiện thực hiện | Không đổi giá hoặc phần bảo hiểm chịu từ màn hình xác nhận |
| Người kiểm soát viện phí | Đối chiếu và duyệt trong phạm vi đơn vị, hạn mức giả lập | Không duyệt nếu thiếu chứng cứ, ngoài quyền hoặc có xung đột vai trò |
| Dịch vụ hệ thống ghi nhận | Ghi nhóm đã duyệt, kiểm tra phiên bản và chống lặp | Không quyết định thay người duyệt về căn cứ nghiệp vụ |
| Kiểm tra nội bộ được cấp quyền | Tra lịch sử, chứng từ và kết quả đối chiếu | Không được xóa lịch sử hoặc xem nội dung chuyên môn ngoài nhu cầu |

Nếu người lập chỉ có quyền xem `LK-A`, hệ thống không được đưa toàn bộ dữ liệu `LK-B` vào kết quả tìm kiếm để họ tự chọn. Cần chuyển hồ sơ tới vai trò có đủ quyền; việc đã biết mã lượt không thay thế quyền truy cập.

Nhật ký tối thiểu ghi ai đề nghị, ai duyệt, ai thực thi, thời điểm, đối tượng, phiên bản, lý do và kết quả thành công/thất bại. Lịch sử nghiệp vụ của chứng từ và nhật ký truy cập có mục đích khác nhau, cần liên kết nhưng không thay thế nhau. `AuditEvent` của FHIR R4 là tham khảo cho việc ghi sự kiện kiểm toán; mô hình này không làm chứng từ điều chỉnh tự có giá trị pháp lý. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

## 8. Quy tắc toàn vẹn và nhánh ngoại lệ

### 8.1. Các bất biến trong sửa liên kết thuần túy

- Tổng tăng/giảm phí của **riêng chứng từ điều chỉnh** bằng 0: -500.000 + 500.000 = 0. Tổng phí của toàn ca vẫn là 500.000 đồng.
- Tổng tăng/giảm trách nhiệm của từng bên bằng 0 khi điều kiện quyền lợi không đổi.
- Tổng tăng/giảm phân bổ của `THU-001` bằng 0 và tổng phân bổ còn hiệu lực không vượt số tiền khả dụng của khoản thu đó.
- Người bệnh, mã sự kiện dịch vụ, số lượng, đơn giá, đồng tiền và căn cứ tính phí không bị đổi ngầm.
- Lượt nguồn khác lượt đích. Chỉ có một chuỗi sửa có hiệu lực cho một thao tác cụ thể; không được đảo cùng bản gốc hai lần độc lập.
- Không phát sinh khoản thu/chi, hoàn tiền hoặc bản sửa kết quả từ yêu cầu chỉ chuyển liên kết phí.

### 8.2. Xử lý lỗi thường gặp trong quá trình ghi nhận

| Tình huống | Hành vi yêu cầu |
|---|---|
| Người dùng nhấn ghi nhận hai lần | Cùng khóa yêu cầu trả lại cùng mã chứng từ/kết quả; không sinh thêm dòng |
| Dùng khóa cũ nhưng sửa lượt đích | Báo xung đột nội dung, không coi là lệnh gửi lại hợp lệ |
| Hai người đồng thời sửa cùng PHI-001 | Chỉ một yêu cầu hợp lệ được ghi nhận; yêu cầu còn lại đánh giá lại dữ liệu hiện hành |
| Mất kết nối sau khi gửi lệnh | Tra cứu trạng thái bằng mã yêu cầu; chưa rõ kết quả thì không gửi yêu cầu mới với mã khác |
| Thiếu một dòng đảo/ghi nhận lại trước khi hoàn tất | Không cho nhóm dở dang ảnh hưởng số dư; giữ trạng thái chưa có hiệu lực hoặc đánh dấu lỗi chờ xử lý |
| Ghi nội bộ xong nhưng báo cáo tích hợp chưa cập nhật | Giữ trạng thái chờ đối chiếu; gửi lại có chống trùng và xác nhận phiên bản, không tạo lại cặp phí |
| Phát hiện đã chọn sai lượt đích sau khi nhóm có hiệu lực | Không sửa/xóa nhóm cũ; lập hồ sơ sửa tiếp có duyệt, liên kết chuỗi và bù trừ trên các dòng hiện hành phù hợp |

Đảo một bản ghi trong sổ nội bộ không có nghĩa xóa được mọi tác động đã lan sang hệ thống khác. Hồ sơ phải nêu đầu ra nào cần xử lý bổ sung, ai phụ trách và bằng chứng nào xác nhận đã khớp.

## 9. Tiêu chí nghiệm thu cho ca ADJ-DEMO-010

1. Từ `PHI-001`, người có quyền truy được chứng từ, bản đảo, bản ghi nhận lại và căn cứ `SK-B-01`.
2. Bản gốc giữ nguyên `LK-A`, 500.000 đồng và dấu thời gian ban đầu; việc sửa có dấu thời gian riêng.
3. Nguồn còn 0; đích có phí thuần 500.000 đồng, người bệnh chịu 150.000 đồng, BH-DEMO chịu 350.000 đồng.
4. Khoản thu `THU-001` vẫn là 150.000 đồng; phân bổ thu thuần ở A bằng 0, ở B bằng 150.000 đồng.
5. Người bệnh còn phải trả 0; bảo hiểm còn phải trả 350.000 đồng. Không được hiển thị bảo hiểm “đã thanh toán” chỉ vì đã phân bổ trách nhiệm.
6. Gửi lại lệnh không đổi số dòng có hiệu lực hoặc số dư. Xung đột phiên bản không tạo nhóm dở dang.
7. Người lập không duyệt được yêu cầu của mình; người thiếu quyền với lượt đích không thể xem hoặc điều chỉnh vượt phạm vi.
8. Không thay đổi hồ sơ, lịch hẹn, chỉ định, sự kiện thực hiện hoặc kết quả; không phát sinh lệnh chuyển tiền.
9. Mỗi bản báo cáo xác định được dữ liệu trước hay sau điều chỉnh. Hồ sơ chỉ đóng sau đối chiếu và xác nhận đầu ra liên quan.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Đổi mã lượt trực tiếp trên dòng gốc | Mất dấu việc sai từng tồn tại | Giữ gốc, thêm đảo và ghi nhận lại có liên kết |
| Xem “chuyển phí” như hoàn tiền rồi thu lại | Làm sai dòng tiền và đối chiếu quỹ | Tách sổ phí, phân bổ thu và khoản thu thực tế |
| Chỉ chuyển tổng phí, quên từng bên chịu | Sai công nợ theo người bệnh/bảo hiểm | Đối chiếu từng cấu phần và trạng thái quyền lợi |
| Chỉ chuyển phí, bỏ phân bổ thu cũ | Nguồn có khoản thu không còn nghĩa vụ, đích bị đòi tiền lần hai | Ghi nhóm sửa phân bổ liên quan, giữ nguyên khoản thu gốc |
| Tự chuyển vì hai lượt cùng người bệnh | Bỏ qua phạm vi dịch vụ và điều kiện quyền lợi | Kiểm tra chuỗi chứng cứ và điều kiện áp dụng |
| Đánh dấu kết thúc ngay sau khi lưu | Các báo cáo còn dùng dữ liệu cũ | Theo dõi đối chiếu và xác nhận đồng bộ |
| Gắn nhãn “đã đảo” rồi vẫn cộng sai quy tắc | Trừ hai lần hoặc bỏ sót bản ghi | Chọn một mô hình tính số dư nhất quán và kiểm thử ảnh trước/sau |
| Cho rằng chứng từ nội bộ sửa luôn hóa đơn | Vượt phạm vi của chức năng | Chặn luồng hoặc chuyển đầu mối phụ trách trước khi đóng hồ sơ |

## Bài thực hành

Mỗi bài là một tình huống độc lập với dữ liệu giả lập, không cộng số tiền giữa các bài. Các trạng thái, mã và hạn mức chỉ dùng trong mô hình học tập.

### Bài 1: Phân bổ thu chưa đủ

Hồ sơ `NB-TH1` có hai lượt A1/B1 cùng đơn vị và VND; dịch vụ `SK-TH1` thuộc B1 nhưng phí 500.000 đồng ở A1. Người bệnh chịu 150.000 đồng, bảo hiểm giả lập chịu 350.000 đồng, không đổi khi sửa. Khoản thu duy nhất `THU-TH1` là 100.000 đồng, đúng người nộp nhưng toàn bộ đang phân bổ tại A1; bảo hiểm chưa trả. Các điều kiện luồng thông thường đều đạt và đích chưa có phí. Hãy lập cặp đảo/ghi nhận lại phí, cặp sửa phân bổ và bảng công nợ từng bên tại A1/B1 sau sửa; đối chiếu tiền thực nhận không đổi.

### Bài 2: Một lỗi khác loại

Hồ sơ `NB-TH2` có A2/B2, cùng đơn vị và VND. Phí `PHI-A2` 500.000 đồng đang ở A2 cho sự kiện `SK-TH2` thuộc B2. Sau khi gửi yêu cầu sửa, nhân viên phát hiện B2 đã có `PHI-B2` được ghi nhận hợp lệ 500.000 đồng cho chính `SK-TH2`; chưa có khoản thu, giảm trừ hoặc điều chỉnh. Yêu cầu chưa được duyệt. Hãy lập quyết định tiếp tục/dừng, nêu điều kiện bị vi phạm và ba nhóm chứng cứ cần kiểm tra trước khi chọn quy trình sửa sai. Không tự xác nhận hủy một dòng chỉ từ số tiền bằng nhau.

### Bài 3: Quyền lợi không còn giống nhau

Hồ sơ `NB-TH3` có phí 500.000 đồng ở A3 nhưng căn cứ dịch vụ ở B3; chưa có phí tại B3. Phân bổ hiện tại: người bệnh 150.000 đồng, bảo hiểm giả lập 350.000 đồng; chưa bên nào trả tiền. Bản xem trước tại B3 cảnh báo phần người bệnh không còn là 150.000 đồng nhưng chưa có quyết định xác nhận phân bổ mới. Hãy ghi quyết định phạm vi, vai trò cần tham gia và tối thiểu ba thông tin phải có để lập lại bản xem trước. Không tự chọn tỷ lệ, số tiền thu thêm hoặc hoàn.

### Bài 4: Gửi lại lệnh sau khi mất kết nối

Yêu cầu `REQ-TH4` dùng khóa `KEY-TH4`, sửa phí 200.000 đồng từ A4 sang B4, người bệnh chịu toàn bộ, chưa thu tiền; các điều kiện khác đã đạt. Máy chủ đã ghi `ADJ-TH4` thành công với đúng hai dòng phí mới nhưng phản hồi bị mất. Nhân viên gửi lại cùng khóa và cùng nội dung, sau đó thử đổi đích thành C4 bằng khóa đó. Hãy lập bảng kết quả cho hai lần gửi này, số dòng mới được phép phát sinh và cách tra cứu khi chưa biết lần đầu đã thành công hay chưa.

### Bài 5: Thiết kế kiểm thử quyền và thay đổi cạnh tranh

Hồ sơ `NB-TH5` có phí 800.000 đồng ở A5, sự kiện dịch vụ thuộc B5, người bệnh chịu 200.000 đồng và bảo hiểm giả lập chịu 600.000 đồng; chưa thu tiền, B5 chưa có phí. `NV-L5` chỉ xem được A5; `NV-K5` được xem cả hai lượt và được lập yêu cầu; `NV-D5` được xem cả hai lượt và duyệt nhưng không được duyệt yêu cầu do chính mình lập. Kỳ còn mở. Ở nhánh hợp lệ, `NV-K5` lập theo phiên bản phí v3, `NV-D5` duyệt; trước khi ghi, một điều chỉnh khác đã làm phí thành v4. Hãy viết ba tiêu chí Given–When–Then độc lập kiểm tra: thiếu quyền đích, tự duyệt, phiên bản cũ. Với từng tiêu chí, nêu dữ liệu được phép hiển thị, thay đổi số dư được phép và cách tiếp tục an toàn.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** Thêm phí -500.000 tại A1 và +500.000 tại B1, mỗi dòng tách phần người bệnh -150.000/+150.000 và bảo hiểm -350.000/+350.000, liên kết bản gốc và cùng chứng từ. Thêm phân bổ -100.000 ở A1 và +100.000 ở B1, cùng tham chiếu `THU-TH1`. Sau sửa, A1 có phí, phân bổ và công nợ hai bên đều 0; B1 có phí 500.000, thu phân bổ 100.000, người bệnh còn trả 50.000, bảo hiểm còn trả 350.000 đồng. Tổng tiền đã nhận vẫn 100.000 đồng, không có hoàn tiền. Phải chuyển cả phân bổ để người bệnh không bị đòi lại phần đã nộp.
2. **Bài 2:** Dừng luồng ghi nhận lại vì điều kiện đích chưa có phí hiệu lực cho cùng sự kiện bị vi phạm; ghi thêm sẽ tính phí hai lần. Kiểm tra (a) căn cứ `SK-TH2`, chỉ định và lượt sở hữu; (b) nguồn gốc, trạng thái và chuỗi điều chỉnh của cả `PHI-A2`/`PHI-B2`; (c) tình trạng thu/phân bổ, chứng từ/kỳ và xác nhận của đơn vị dịch vụ trước khi chọn luồng phí trùng. Không mặc định một dòng đúng chỉ từ việc hai số tiền bằng nhau; quyết định xử lý cần chứng cứ và người có thẩm quyền, không tự tạo dòng mới ở B2.
3. **Bài 3:** Tạm dừng sửa liên kết thuần túy vì trách nhiệm chi trả có thể thay đổi. Đầu mối thẩm định quyền lợi được phân quyền phối hợp kiểm soát viện phí và người duyệt. Cần có điều kiện quyền lợi tại B3, căn cứ áp dụng cho đúng dịch vụ/thời điểm, phân bổ mới đã xác nhận theo từng bên và quyết định xử lý chênh lệch nếu có. Sau đó lập lại bản xem trước và duyệt theo phạm vi thích hợp. Chưa đủ dữ kiện để kết luận số tiền người bệnh hoặc bảo hiểm phải chịu mới; không sao chép phân bổ cũ để vượt cảnh báo.
4. **Bài 4:** Gửi cùng `KEY-TH4` và cùng nội dung trả lại kết quả `ADJ-TH4`, phát sinh **0 dòng mới**; toàn bộ ca vẫn chỉ có hai dòng điều chỉnh phí ngoài bản gốc. Dùng cùng khóa nhưng đổi đích C4 trả xung đột nội dung, cũng **0 dòng mới**, không chuyển phí sang C4. Khi chưa rõ kết quả, tra cứu `REQ-TH4`/`KEY-TH4` trước, giữ trạng thái chờ xác nhận nếu chưa tra được; không tạo khóa mới để thử lại. Nhờ đó mất phản hồi không bị hiểu nhầm là chưa ghi nhận.
5. **Bài 5:** Ba tiêu chí chấp nhận mẫu:
   - **Given** `NV-L5` chỉ xem A5, **When** tìm/chọn B5 để sửa phí, **Then** chặn xem hoặc thao tác vượt quyền, không trả dữ liệu B5 và không đổi số dư; chỉ hiện thông tin A5 được cấp quyền cùng thông báo phù hợp, chuyển việc cho vai trò đủ quyền, không cấp quyền chỉ vì biết mã B5.
   - **Given** `NV-D5` tự lập một yêu cầu và được xem hai lượt, **When** người này duyệt chính yêu cầu đó, **Then** từ chối duyệt và ghi vết; có thể xem dữ liệu tối thiểu hai lượt trong quyền nhưng không ghi nhóm, không đổi số dư. Cần một người duyệt độc lập được phân quyền, không đổi tên người lập để vượt chặn.
   - **Given** yêu cầu của `NV-K5` đã được `NV-D5` duyệt trên v3, **When** thực thi gặp v4, **Then** báo xung đột và không ghi nhóm từ ảnh cũ; người có quyền xem chênh lệch tối thiểu để đánh giá lại. Số dư không thay đổi **do yêu cầu v3**, còn tác động hợp lệ của điều chỉnh đã tạo v4 phải được giữ nguyên; lập lại xem trước và duyệt cần thiết, không ép về các con số của v3. Không thể suy ra số dư v4 cụ thể vì đề chưa cung cấp nội dung điều chỉnh cạnh tranh.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao báo cáo tổng phí toàn cơ sở đúng vẫn chưa đủ chứng minh đã sửa đúng lượt?
2. Sửa liên kết phí có cho phép sửa lịch hẹn, gộp hồ sơ người bệnh hoặc đổi phiên bản kết quả không? Vì sao?
3. Một dòng giảm phân bổ thu 150.000 đồng có phải bằng chứng đã hoàn 150.000 đồng cho người nộp không?
4. Vì sao kiểm tra tổng bên chi trả bằng tổng phí chưa thay thế được việc kiểm tra công nợ của từng bên?
5. Trong mô hình cộng các dòng có dấu, điều gì xảy ra nếu vừa loại bản gốc khỏi phép tính vừa cộng dòng đảo?
6. Nhật ký truy cập và chứng từ điều chỉnh có thay thế được nhau không? Vì sao hồ sơ còn phải chờ khi báo cáo tích hợp chưa xác nhận?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Câu 1:** Chuyển sai liên kết có thể giữ nguyên tổng nhưng làm sai nghĩa vụ ở A/B, bên chịu phí và báo cáo theo lượt. Phải kiểm chứng chuỗi người bệnh–lượt–dịch vụ và số dư mỗi bên trước/sau, không chỉ kiểm tổng toàn cơ sở.
2. **Câu 2:** Không. Các đối tượng có vòng đời và căn cứ riêng; ca này chỉ sửa liên kết phí/phân bổ đã xác minh sai. Lịch trùng, hồ sơ trùng và kết quả cần sửa phải đi quy trình tương ứng có duyệt, lịch sử và quyền phù hợp, không sửa kèm để khớp tiền.
3. **Câu 3:** Không. Nó chỉ giảm tiền đang phân bổ bù trừ một nghĩa vụ; tiền thực nhận nằm ở khoản thu gốc. Hoàn tiền cần quy trình và bằng chứng dòng tiền riêng, không thể suy ra từ một dòng phân bổ âm.
4. **Câu 4:** Tổng bằng nhau vẫn có thể gán nhầm 150.000/350.000 cho người bệnh và bảo hiểm, hoặc nhầm trách nhiệm với đã thanh toán. Phải đối chiếu phần chịu, khoản thu được phân bổ và phần còn phải trả của từng bên độc lập.
5. **Câu 5:** Bản gốc bị trừ hai lần: một lần do loại khỏi tổng, một lần do dòng đảo âm; số dư nguồn có thể âm sai. Mô hình của bài cộng đủ gốc, đảo và ghi nhận lại đã có hiệu lực; nhãn lịch sử không được đổi quy tắc tính.
6. **Câu 6:** Không. Chứng từ giải thích căn cứ, duyệt và liên kết bản ghi nghiệp vụ; nhật ký giải thích ai truy cập/thao tác gì, lúc nào, kết quả ra sao. Khi báo cáo tích hợp chưa xác nhận, vẫn có nguy cơ đầu ra dùng ảnh cũ; phải giữ chờ đối chiếu thay vì báo hoàn tất cho toàn hệ thống.

</details>

## Checklist nghiệm thu

- [ ] Xác minh mã hồ sơ, hai lượt cùng đơn vị/đồng tiền và chuỗi chỉ định–sự kiện dịch vụ thuộc đích, không chỉ dựa vào tên người bệnh.
- [ ] Kiểm tra đích chưa có phí hiệu lực cho cùng sự kiện; dịch vụ không bị hủy và hồ sơ trùng chưa xác minh không được vượt chặn.
- [ ] Xác nhận chỉ sai liên kết, không đổi ngầm số lượng, đơn giá, bên chịu phí hoặc điều kiện quyền lợi.
- [ ] Kiểm tra kỳ, hóa đơn và hồ sơ yêu cầu chi trả tại lúc xem trước lẫn lúc ghi; điều kiện ngoài phạm vi phải tạm dừng/chuyển luồng.
- [ ] Đối chiếu bản gốc giữ nguyên và đủ liên kết tới chứng từ, bản đảo, bản ghi nhận lại; không sửa đè hoặc xóa lịch sử.
- [ ] Đối chiếu riêng phí thuần, trách nhiệm và công nợ người bệnh/bảo hiểm tại nguồn, đích và tổng ca bằng các con số cụ thể.
- [ ] Giữ khoản thu gốc không đổi; nếu có sửa phân bổ, cặp âm/dương cùng khoản thu và không phát sinh thu/hoàn mới.
- [ ] Thử người thiếu quyền đích và người tự duyệt: không lộ dữ liệu vượt quyền, không ghi nhóm, có vết quyết định.
- [ ] Thử thay đổi phiên bản sau duyệt: từ chối ảnh cũ, không ghi nhóm dở dang và không làm mất điều chỉnh cạnh tranh hợp lệ.
- [ ] Thử gửi lại cùng khóa/nội dung và đổi nội dung với khóa cũ: lần lượt trả kết quả cũ hoặc xung đột, không tăng số dòng có hiệu lực.
- [ ] Thử gián đoạn ghi và tính lại số dư theo đủ các dòng có dấu; nhóm chưa hoàn tất không tác động số dư, không trừ bản gốc hai lần.
- [ ] Chỉ đóng sau xác nhận báo cáo/đầu ra liên quan khớp phiên bản; tra được ai lập, duyệt, thực thi, lý do và ảnh trước/sau bằng dữ liệu giả lập tối thiểu.

## Tóm tắt

Sửa phí ghi nhầm lượt phải làm đúng **ngữ cảnh và lịch sử**, không chỉ đúng tổng tiền. Trong mô hình học tập, chứng từ điều chỉnh giữ bản gốc, liên kết cặp đảo/ghi nhận lại, tách việc sửa phân bổ khoản đã thu khỏi dòng tiền và yêu cầu người độc lập phê duyệt. Một ca chỉ được coi là hoàn tất khi số dư nguồn, đích, từng bên chịu phí và các đầu ra liên quan đều đối chiếu được.

## Tài liệu tham khảo

Các tài liệu dưới đây được dùng để tham khảo ranh giới đối tượng và kiểm toán, không chứng nhận quy trình điều chỉnh nội bộ trong bài là quy trình pháp lý hoặc tiêu chuẩn FHIR bắt buộc:

- [HL7 FHIR R4 — ChargeItem](https://hl7.org/fhir/R4/chargeitem.html): phân biệt dữ liệu phục vụ tính phí với giao dịch tài chính thực tế, liên kết ngữ cảnh dịch vụ.
- [HL7 FHIR R4 — Account](https://hl7.org/fhir/R4/account.html): ngữ cảnh theo dõi phí và trách nhiệm chi trả; phép tính số dư thuộc thiết kế hệ thống viện phí.
- [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo ghi sự kiện phục vụ kiểm toán và kiểm soát truy cập.

Không dùng bài này làm hướng dẫn chẩn đoán, điều trị, thực hiện thanh toán thật hoặc xử lý hóa đơn, kế toán, bảo hiểm theo pháp luật. Các tình huống đó cần quy trình và thẩm quyền phù hợp ngoài phạm vi ca mô phỏng.
