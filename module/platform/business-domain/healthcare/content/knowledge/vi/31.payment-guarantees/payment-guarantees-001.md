# Phân biệt bảo hiểm, bảo lãnh viện phí và hợp đồng công nợ doanh nghiệp

> **Trọng tâm:** Khi một lượt khám có nhiều bên tham gia thanh toán, BA phải tách ba câu hỏi: dựa vào cơ sở nào để xem xét quyền lợi, cơ sở y tế chấp nhận phạm vi bảo lãnh nào cho lượt này, và khoản phải thu được theo dõi với đối tác nào. **Nguyên tắc cốt lõi:** Có thẻ bảo hiểm, có thư ghi “đồng ý” hoặc có tên trong danh sách nhân viên đều chưa chứng minh tiền đã về.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân loại một thẻ/quyền lợi, một hồ sơ bảo lãnh theo lượt và một thỏa thuận công nợ doanh nghiệp mà không gộp thành trường `coBaoHiem`.
- Chỉ ra riêng bên cung cấp quyền lợi, bên xử lý phản hồi, bên chịu khoản phí đã phân bổ và bên chuyển tiền thực tế.
- Đối chiếu một bảng phân bổ đến từng dòng dịch vụ, phân biệt hạn mức bảo lãnh, phần dự kiến được chi trả, khoản phải thu và tiền đã đối soát.
- Mô tả tác động của đặt trùng lịch, gộp hồ sơ trùng, hủy dịch vụ đã thu tiền và điều chỉnh kết quả lên hồ sơ bảo lãnh mà không làm mất lịch sử.

Bài học thuộc **BUSINESS_DOMAIN_HEALTHCARE**, chỉ phân tích vận hành tiếp nhận, dịch vụ, viện phí, bảo lãnh và công nợ. Các thuật ngữ dưới đây là định nghĩa làm việc cho mô hình học tập, không phải kết luận pháp lý về một sản phẩm bảo hiểm hay hợp đồng cụ thể. Toàn bộ mã, vai trò, chứng từ, số tiền và quy tắc phân bổ trong ví dụ đều giả lập. Không sử dụng hợp đồng, hồ sơ yêu cầu chi trả, giao dịch hoặc dữ liệu cá nhân thật; không hướng dẫn chẩn đoán, điều trị hay đưa ra tư vấn bảo hiểm, tài chính hoặc pháp lý.

## 1. Ba khái niệm nằm trên các trục khác nhau

### 1.1. Bảo hiểm: cơ sở để xem xét quyền lợi

Trong mô hình bài học, hồ sơ bảo hiểm mô tả người thụ hưởng, bên bảo hiểm, mã tham chiếu, khoảng hiệu lực và phiên bản thông tin quyền lợi. Nhân viên kiểm tra hồ sơ này để biết cần gửi yêu cầu xác minh đến đâu và cần đối chiếu điều kiện nào.

Thông tin nhận diện trên thẻ không trả lời đầy đủ một dịch vụ cụ thể có được chấp nhận chi trả hay không. Cần phân biệt dữ liệu hợp đồng/quyền lợi đã ghi nhận, phản hồi kiểm tra hiệu lực, yêu cầu chấp thuận trước và kết quả xử lý khoản phí. Trong FHIR R4, `Coverage` mô tả thông tin cấp cao của nguồn chi trả; phạm vi của tài nguyên này còn có tự chi trả, nên không thể suy “có Coverage” thành “có bảo hiểm”. [HL7 FHIR R4: Coverage](https://hl7.org/fhir/R4/coverage.html).

Các câu hỏi nghiệp vụ:

- Đang kiểm tra quyền lợi của đúng người, đúng nguồn chi trả và đúng ngày phát sinh dịch vụ chưa?
- Dịch vụ được định danh theo mã nào, phiên bản danh mục nào?
- Phản hồi mới là thông tin hiệu lực, dự tính quyền lợi hay phản hồi về yêu cầu chấp thuận/chi trả?
- Còn dữ kiện nào chưa được xác minh, ai chịu trách nhiệm xử lý?

### 1.2. Bảo lãnh viện phí: hồ sơ chấp nhận phạm vi thanh toán theo vụ việc

Trong bài này, **hồ sơ bảo lãnh** là đối tượng vận hành để cơ sở y tế theo dõi đề nghị và phản hồi về việc một bên sẽ thanh toán trực tiếp cho một phần phí của một lượt hoặc một nhóm dịch vụ. Hồ sơ có mã, phạm vi, thời hạn, trần tiền, điều kiện kèm theo, phiên bản và trạng thái kiểm tra. Mô hình này không tự kết luận một văn bản có hiệu lực bảo lãnh theo pháp luật.

Phải đọc rõ bên nào phát hành phản hồi, bên nào được ghi nhận chịu tiền, phản hồi áp dụng cho dịch vụ nào và ai tại cơ sở y tế có quyền tiếp nhận nó vào quy trình. Đơn vị hỗ trợ xử lý hồ sơ có thể khác bên chịu tiền. Hệ thống không biến bên trung gian thành con nợ chỉ vì họ gửi thư phản hồi.

Một hồ sơ bảo lãnh có thể liên quan đến bảo hiểm, nhưng bản ghi bảo lãnh không phải một nguồn tiền mới để cộng thêm vào phần bảo hiểm. Nếu hồ sơ `BL-G31-01` hỗ trợ theo dõi phần của bên bảo hiểm `BH-G31`, bảng phân bổ vẫn chỉ tính khoản thuộc `BH-G31` một lần.

Không đồng nhất chấp thuận trước với thu tiền. FHIR R4 phân biệt phản hồi cho yêu cầu dự tính, chấp thuận trước và yêu cầu chi trả; phản hồi chấp thuận trước không tạo ra khoản thanh toán thực tế tại thời điểm đó. [HL7 FHIR R4: ClaimResponse](https://hl7.org/fhir/R4/claimresponse.html).

### 1.3. Hợp đồng công nợ doanh nghiệp: cơ sở quản lý quan hệ thanh toán trả sau

Trong mô hình học tập, **thỏa thuận công nợ doanh nghiệp** mô tả quan hệ giữa cơ sở y tế và một doanh nghiệp về các khoản phí được chấp nhận đưa vào đối chiếu, lập bảng kê và thu sau. Các trường minh họa gồm mã đối tác, phiên bản thỏa thuận, thời gian áp dụng, nhóm đối tượng, nhóm dịch vụ, giới hạn, kỳ đối chiếu và đầu mối xử lý chênh lệch.

Đây là mô hình dữ liệu nghiệp vụ, không phải mẫu hợp đồng để ký hoặc căn cứ xác định nghĩa vụ pháp lý thật. Khi xây hệ thống thực tế, các nội dung phải do bộ phận được giao thẩm quyền cung cấp và xác nhận.

Danh sách nhân viên chỉ là một đầu vào nhận diện; trong bài học, danh sách đó không tự chứng minh doanh nghiệp nhận mọi khoản phí. Doanh nghiệp có thể là bên mua chương trình bảo hiểm, bên hỗ trợ một phần phí ngoài bảo hiểm, bên trả sau cho một đợt dịch vụ hoặc không chịu tiền trong lượt đang xét. Phải xác định vai trò trong từng quan hệ thay vì suy từ tên tổ chức.

### 1.4. Bảng so sánh dùng khi phân tích yêu cầu

| Tiêu chí | Bảo hiểm | Hồ sơ bảo lãnh viện phí | Thỏa thuận công nợ doanh nghiệp |
|---|---|---|---|
| Câu hỏi chính | Có cơ sở quyền lợi nào cần xác minh? | Phản hồi nào được tiếp nhận cho phạm vi của lượt này? | Đối tác nào được theo dõi trả sau theo cấu hình đã xác nhận? |
| Đơn vị liên kết thường cần | Người thụ hưởng, nguồn chi trả, thời gian | Lượt, dòng dịch vụ, phiên bản đề nghị và phản hồi | Doanh nghiệp, đối tượng, nhóm dịch vụ, kỳ đối chiếu |
| Dữ liệu quan trọng | Mã nhận diện, hiệu lực, quyền lợi, nguồn xác minh | Mã hồ sơ, bên phản hồi, bên chịu tiền, trần, điều kiện, thời hạn | Phiên bản, phạm vi, giới hạn, quy tắc lập bảng kê, hạn xử lý |
| Chưa thể suy ra | Tất cả chi phí sẽ được trả trực tiếp | Đã nhận đủ tiền hoặc đã có quyền chia sẻ hồ sơ | Mọi nhân viên, mọi dịch vụ đều được doanh nghiệp trả |
| Bản ghi tiền riêng | Phân bổ và phải thu sau xử lý | Không tạo thêm phần tiền thứ hai cho cùng khoản | Phải thu theo đối tác và các khoản thu đã đối soát |

Ba khái niệm có thể cùng xuất hiện trong một lượt. Chúng không phải ba lựa chọn loại trừ nhau trên một ô chọn “hình thức thanh toán”.

## 2. Tách đối tượng để tránh sai trách nhiệm

### 2.1. Hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả

| Đối tượng | Dùng để làm gì trong bài | Điều không được suy ra |
|---|---|---|
| Hồ sơ người bệnh `NB-G31-01` | Nhận diện một người giả lập, liên kết các lượt | Mọi lượt có cùng quyền lợi hoặc cùng người trả |
| Lịch hẹn `LH-G31-01` | Giữ kế hoạch thời gian và nguồn lực | Đã phát sinh dịch vụ, phí hoặc chấp thuận bảo lãnh |
| Lượt khám `LK-G31-01` | Ghi nhận một lần tiếp nhận và các hoạt động liên quan | Tự động đủ điều kiện bảo lãnh toàn bộ |
| Chỉ định `CD-G31-01` | Định danh yêu cầu dịch vụ và trạng thái thực hiện | Đã thực hiện, đã có kết quả hoặc đã thu tiền |
| Kết quả `KQ-G31-01/v1` | Ghi nhận đầu ra nghiệp vụ được phép phát hành | Có quyền gửi cho mọi bên tham gia trả phí |
| Dòng phí `DP-G31-01` | Gắn giá, điều chỉnh và phần mỗi bên chịu | Trùng hoàn toàn với lịch hẹn hoặc kết quả |
| Hồ sơ bảo lãnh `BL-G31-01` | Theo dõi phạm vi phản hồi cho các dòng liên quan | Là người trả tiền độc lập với bên được nêu trong hồ sơ |
| Khoản phải thu `PT-G31-*` | Theo dõi số được phân bổ cho một bên | Đã thu, đã đối soát hoặc không thể điều chỉnh |

Mỗi đối tượng cần mã riêng và quan hệ có thể truy vết. Không lấy mã người bệnh làm mã duy nhất của hồ sơ bảo lãnh; một người có thể có nhiều lượt với nhiều nguồn chi trả.

### 2.2. Tách vai trò tổ chức và cá nhân

Bộ dữ liệu giả lập dùng các chủ thể sau:

- `CS-G31`: cơ sở y tế tạo phí và quản lý các khoản phải thu trong bài tập.
- `BH-G31`: bên bảo hiểm được phân bổ một phần chi phí theo kết quả mô phỏng.
- `XL-G31`: đơn vị trung gian xử lý phản hồi; không phải bên chịu tiền trong dữ liệu này.
- `DN-G31`: doanh nghiệp hỗ trợ phần phí riêng theo thỏa thuận công nợ giả lập `CN-G31/v2`.
- `NB-G31-01`: người bệnh giả lập, chịu phần còn lại đã được giải thích và ghi nhận theo quy trình bài tập.
- Tiếp nhận `TN-G31`, chuyên viên bảo lãnh `BLV-G31`, người duyệt `D-G31`, thu ngân `TNG-G31` và kế toán công nợ `KT-G31`: năm vai trò nội bộ khác nhau, không phải các bên trả phí.

Nếu một tổ chức có nhiều vai trò, lưu vai trò theo quan hệ và thời kỳ. Không dùng chung một trường “công ty bảo lãnh” cho doanh nghiệp sử dụng lao động, trung gian xử lý và bên được phân bổ khoản phải thu.

## 3. Bằng chứng, quyết định nội bộ và tiền là ba lớp dữ liệu

### 3.1. Tài liệu gửi đến mới là dữ liệu cần kiểm tra

Một thư, ảnh chụp thẻ hoặc tệp đính kèm do bên ngoài cung cấp được ghi nhận với nguồn, thời điểm nhận, mã tham chiếu, phiên bản và dấu vết kiểm tra. Nội dung có chữ “approved” không được thực thi như lệnh tự động thay đổi người chịu tiền hoặc mở quyền truy cập.

Ví dụ, `EV-G31-01` là tệp mô phỏng có nội dung bên gửi cho biết đã chấp thuận. Khi mới nhận, trạng thái là `RECEIVED_UNVERIFIED`. Nhân viên có thẩm quyền vẫn cần kiểm tra người được nêu, lượt, dòng dịch vụ, mã yêu cầu, bên phát hành, bên chịu tiền, thời hạn và điều kiện. Không tìm nguồn xác nhận bằng một đường dẫn hoặc số liên hệ chưa được tin cậy chỉ vì nó nằm trong tệp.

Ngay cả khi bài tập ghi trạng thái `ACCEPTED_FOR_SCENARIO`, đó chỉ là kết quả mô phỏng để học quy trình. Nó không phải sự đồng ý thật, quyền lợi thật, bảo lãnh thật, xác nhận chi trả thật hoặc tiền thật. Bài học không gửi yêu cầu hay xác minh với bất kỳ tổ chức nào.

### 3.2. Các trạng thái cần độc lập

| Lớp dữ liệu | Trạng thái minh họa | Câu hỏi mà trạng thái trả lời |
|---|---|---|
| Bằng chứng đầu vào | Đã nhận, chưa xác minh, thiếu thông tin, đã kiểm tra | Đã xử lý nguồn thông tin đến đâu? |
| Kiểm tra quyền lợi | Chờ phản hồi, có phản hồi hiệu lực, cần chấp thuận trước | Biết gì về quyền lợi ở thời điểm xét? |
| Hồ sơ bảo lãnh | Dự thảo, chờ, cần bổ sung, tiếp nhận có điều kiện, hết hiệu lực, bị thay thế | Phạm vi phản hồi đang được dùng trong quy trình là gì? |
| Phân bổ phí | Ước tính, chờ duyệt, đã duyệt theo phiên bản, đang tranh chấp | Từng phần phí đang được theo dõi với bên nào? |
| Phải thu và thu tiền | Chưa thu, thu một phần, đã thu đủ, có chênh lệch | Đã nhận và đối soát được bao nhiêu? |
| Căn cứ truy cập/chia sẻ | Chưa xác định, được phép trong phạm vi, từ chối, hết thời hạn | Có được dùng dữ liệu cho mục đích và người nhận này không? |

Các nhãn trong bảng là quy ước bài tập, không phải bộ mã chuẩn FHIR. FHIR R4 `CoverageEligibilityResponse` phục vụ phản hồi hiệu lực/quyền lợi và yêu cầu chấp thuận trước; không nên dùng nó làm bản ghi thu tiền. [HL7 FHIR R4: CoverageEligibilityResponse](https://hl7.org/fhir/R4/coverageeligibilityresponse.html).

## 4. Luồng vận hành có điểm kiểm soát

```mermaid
flowchart TD
    A[Tiếp nhận và định danh đúng người giả lập] --> B[Liên kết lịch hẹn và lượt]
    B --> C[Ghi nhận nguồn quyền lợi và quan hệ công nợ]
    C --> D[Nhận bằng chứng với trạng thái chưa xác minh]
    D --> E{Đủ và khớp phạm vi?}
    E -->|Chưa| F[Treo phần chưa rõ và giao người xử lý]
    F --> D
    E -->|Đủ theo quy trình mô phỏng| G[Người có thẩm quyền tiếp nhận phản hồi]
    G --> H[Phân bổ từng dòng phí theo phiên bản]
    H --> I[Theo dõi phần người bệnh và từng đối tác]
    I --> J[Đối chiếu khoản thu hoặc điều chỉnh]
    J --> K{Còn chênh lệch?}
    K -->|Có| L[Mở việc xử lý chênh lệch có chủ sở hữu]
    K -->|Không| M[Đóng đối chiếu và lưu dấu vết]
```

Các điểm kiểm soát quan trọng:

1. **Trước liên kết:** xử lý nghi ngờ trùng người hoặc trùng lịch, chưa dùng các liên kết chưa rõ để nhân đôi phí.
2. **Trước phân bổ:** kiểm tra phản hồi đúng phiên bản đề nghị, đúng bên chịu tiền và đúng các dòng trong phạm vi.
3. **Trước ghi nhận thu:** dùng bản ghi thu và kết quả đối soát độc lập; trạng thái bảo lãnh không thay cho việc này.
4. **Trước đóng đối chiếu:** bảo đảm tổng phân bổ khớp phí thuần và số thu khớp chứng từ mô phỏng, các chênh lệch có kết luận hoặc trạng thái xử lý rõ ràng.

Nhánh chờ bảo lãnh là trạng thái hành chính. Nó không tự quyết định việc cung cấp dịch vụ lâm sàng; những quyết định đó nằm ngoài bài học và ngoài quyền của mô hình phân bổ phí này.

## 5. Sản phẩm mẫu: cùng có bảo hiểm, bảo lãnh và công nợ doanh nghiệp

### 5.1. Dữ kiện cố định

Tất cả số tiền là **VND giả lập**, biểu diễn theo đơn vị đồng, không có thuế hoặc khoản phí khác trong bài tập. Không suy các tỷ lệ này thành chính sách bảo hiểm thực tế.

Lượt `LK-G31-01` của `NB-G31-01` có ba dòng phí. `BH-G31` là bên chịu phần bảo hiểm trong bảng; hồ sơ `BL-G31-01/v1` do `XL-G31` chuyển phản hồi có trần giả lập **1.800.000**, chỉ đề cập dòng A và B. Trần là giới hạn phạm vi, không phải số đã thu hoặc khoản cộng thêm vào chi phí.

`DN-G31` có thỏa thuận mô phỏng `CN-G31/v2`, được người duyệt `D-G31` xác nhận cho đúng lượt và các dòng trong bảng, giới hạn phần doanh nghiệp **1.000.000**. Phiên bản phân bổ `PB-G31/v1` đã qua bước kiểm tra nội bộ mô phỏng; không tự tính trách nhiệm từ một tỷ lệ chung.

| Dòng phí và chỉ định | Trạng thái ban đầu | Giá trị | Phần BH-G31 | Phần DN-G31 | Phần NB-G31-01 |
|---|---|---:|---:|---:|---:|
| `DP-G31-A` / `CD-G31-A`, dịch vụ A | Đã ghi nhận thực hiện | 1.200.000 | 800.000 | 300.000 | 100.000 |
| `DP-G31-B` / `CD-G31-B`, dịch vụ B | Đã ghi nhận thực hiện | 1.200.000 | 700.000 | 400.000 | 100.000 |
| `DP-G31-C` / `CD-G31-C`, dịch vụ C | Chưa thực hiện, đã thu phần người bệnh | 600.000 | 0 | 200.000 | 400.000 |
| **Tổng v1** | | **3.000.000** | **1.500.000** | **900.000** | **600.000** |

Mỗi dòng cộng đúng giá trị của nó. Tổng phần bảo hiểm 1.500.000 thấp hơn trần 1.800.000 nhưng chênh 300.000 không tự trở thành quyền lợi bổ sung. Phần doanh nghiệp 900.000 cũng không tạo thêm 100.000 chi phí chỉ vì giới hạn là 1.000.000.

### 5.2. Diễn biến hủy dịch vụ đã thu tiền

Người bệnh giả lập đã nộp đủ phần 600.000 theo v1. Sau đó dịch vụ C được hủy trước thực hiện. **Giả định riêng của bài tập:** quy trình mô phỏng đã cho phép hủy toàn bộ 600.000 của dòng C, không có phí hủy; yêu cầu hoàn 400.000 đã được duyệt và được ghi nhận hoàn xong trong sổ mô phỏng. Đây không phải quy tắc hoàn phí áp dụng cho cơ sở thật.

Hệ thống cần:

1. Lưu sự kiện hủy `HUY-G31-C`, liên kết chỉ định và dòng phí C, lý do, người đề nghị và người duyệt.
2. Tạo điều chỉnh âm 600.000 gắn về dòng gốc; không xóa dòng ban đầu.
3. Tạo `PB-G31/v2`: phần doanh nghiệp giảm 200.000, phần người bệnh giảm 400.000, phần bảo hiểm không đổi.
4. Liên kết bản ghi hoàn `HT-G31-01` với khoản thu gốc và đúng phần người bệnh đã trả, không hoàn cho bên trung gian `XL-G31`.
5. Thay thế bảng kê nháp liên quan theo quy trình mô phỏng, giữ v1 để đối chiếu; nếu bảng kê đã được xử lý thì mở nhánh điều chỉnh riêng, không sửa lặng dữ liệu đã chốt.

| Chỉ tiêu sau hủy, tại phiên bản v2 | BH-G31 | DN-G31 | NB-G31-01 | Tổng |
|---|---:|---:|---:|---:|
| Phần phí thuần được phân bổ | 1.500.000 | 700.000 | 200.000 | **2.400.000** |
| Đã ghi nhận thu trước khi trừ hoàn | 1.000.000 | 400.000 | 600.000 | 2.000.000 |
| Đã ghi nhận hoàn | 0 | 0 | 400.000 | 400.000 |
| Thu thuần đã đối soát mô phỏng | 1.000.000 | 400.000 | 200.000 | **1.600.000** |
| Phần còn phải thu | **500.000** | **300.000** | **0** | **800.000** |

Kiểm tra ba phép đối chiếu, không trộn với hạn mức:

```text
Phí thuần = 3.000.000 - 600.000 = 2.400.000
Tổng phân bổ = 1.500.000 + 700.000 + 200.000 = 2.400.000
Thu thuần + còn phải thu = 1.600.000 + 800.000 = 2.400.000
```

Hồ sơ bảo lãnh có thể đã được tiếp nhận cho phạm vi A và B, nhưng bên bảo hiểm vẫn còn phải thu 500.000 trong bộ số liệu. Doanh nghiệp còn phải thu 300.000 theo quan hệ công nợ riêng. Không gộp 800.000 vào “bảo hiểm chưa thanh toán”, cũng không đánh dấu toàn lượt “đã thu đủ” vì người bệnh đã hoàn tất phần 200.000 của họ.

FHIR R4 `Account` giúp tổ chức các khoản phí gắn với tài khoản và bên liên quan; việc tính số dư, phân bổ và hạch toán nội bộ vẫn thuộc hệ thống viện phí. Vì vậy bảng trên là sổ nghiệp vụ giả lập, không phải các thuộc tính số dư có sẵn trong `Account`. [HL7 FHIR R4: Account](https://hl7.org/fhir/R4/account.html).

### 5.3. Điều kiện chấp nhận cho tình huống

- Tìm theo `LK-G31-01` thấy đúng người, các chỉ định, dòng phí và phiên bản phân bổ hiện hành; vẫn đọc được v1 với quyền kiểm toán phù hợp.
- Bảng hiện hành có phí thuần 2.400.000, thu thuần 1.600.000 và phải thu còn lại 800.000, tách theo đúng bên.
- Không tạo khoản phải thu với `XL-G31`; không cộng trần bảo lãnh 1.800.000 vào tổng phí.
- Bấm gửi lại cùng sự kiện hủy hoặc ghi nhận hoàn không tạo điều chỉnh/hoàn trùng; mã sự kiện, tham chiếu gốc và kiểm tra trùng phải được thiết kế rõ.
- Khi mới nhận một tệp bên ngoài ghi “đồng ý”, chưa qua kiểm tra, hệ thống không tự đổi phân bổ hoặc trạng thái thu tiền.
- Quyền xem thông tin không được mở chỉ vì một tổ chức nằm trong bảng phân bổ.


### 5.4. Lý do thiết kế và bộ kiểm thử nghiệm thu

Bộ sản phẩm đầu ra của ca gồm bảng phân bổ v1/v2, bảng đối chiếu theo từng bên, quan hệ điều chỉnh–dòng gốc, bản ghi thu/hoàn mô phỏng và các điều kiện chấp nhận ở mục 5.3. Ba lựa chọn thiết kế cần giải thích được khi bàn giao:

1. **Phân bổ theo dòng, giữ trần ở hồ sơ:** dòng C nằm ngoài phạm vi bảo lãnh A/B nên việc hủy C không giảm phần bảo hiểm. Nếu chỉ lưu tổng tiền ở cấp lượt, không thể giải thích bên nào giảm bao nhiêu; nếu cộng trần vào phí sẽ đếm trùng.
2. **Tách sự kiện hành chính khỏi sự kiện tiền:** phê duyệt hủy, duyệt hoàn và hoàn xong là các mốc khác nhau. Nhờ vậy, khi hoàn chưa hoàn tất vẫn hiển thị số tiền đang giữ và số chờ hoàn, không báo như tiền đã ra.
3. **Giữ phiên bản và vai trò độc lập:** v1 giải thích lịch sử thu, v2 giải thích phí thuần hiện hành; người kiểm tra phản hồi, người duyệt và người ghi nhận thu/hoàn có nhiệm vụ riêng. Nhờ đó có thể truy nguồn thay đổi mà không coi trung gian là bên nợ hoặc coi việc trả tiền là quyền xem kết quả.

Bảng sau là đầu ra yêu cầu vận hành có thể dùng để kiểm thử bằng dữ liệu giả lập, không phải lệnh thực hiện giao dịch:

| Mã | Given — Dữ kiện đã có | When — Sự kiện kiểm thử | Then — Kết quả mong đợi |
|---|---|---|---|
| AC-G31-01 | Phân bổ v1 được duyệt, dòng C chưa thực hiện; có sự kiện hủy được duyệt | Ghi nhận hủy C đúng tham chiếu | Một điều chỉnh âm 600.000 liên kết dòng C và một v2; giảm DN 200.000, NB 400.000, không giảm BH; giữ nguyên v1 |
| AC-G31-02 | Đã có yêu cầu hoàn 400.000 được duyệt nhưng chưa có hoàn xong | Lập báo cáo tại mốc chờ hoàn | Hiển thị đã thu 2.000.000 và chờ hoàn 400.000 riêng; không gắn nhãn 1.600.000 là thu thuần đã hoàn tất |
| AC-G31-03 | Hoàn 400.000 đã ghi nhận xong và toàn bộ khoản thu đã đối soát trong sổ giả lập | Mở báo cáo v2 | Phí thuần 2.400.000; thu thuần 1.600.000; phải thu BH 500.000, DN 300.000, NB 0 |
| AC-G31-04 | Sự kiện hủy có mã và nội dung đã xử lý thành công | Nhận lại cùng mã, cùng nội dung | Trả lại kết quả đã có; không tạo điều chỉnh, v2 hoặc yêu cầu hoàn thứ hai; ghi dấu vết nhận lại |
| AC-G31-05 | Cùng mã sự kiện nhưng số tiền khác nội dung đã xử lý | Tiếp nhận bản không khớp | Báo xung đột, giữ dữ liệu đã duyệt và giao người xử lý; không âm thầm ghi đè |
| AC-G31-06 | Tệp mới ghi “đồng ý” nhưng thiếu mã lượt và chưa kiểm tra | Nhập tệp vào hồ sơ | Chỉ ghi nhận bằng chứng chưa xác minh, giao việc bổ sung; không đổi người chịu tiền, thu tiền hoặc quyền truy cập |

Ngoại lệ AC-G31-02 không dùng phương trình “thu thuần đã hoàn tất + phải thu = phí thuần” của trạng thái đã hoàn xong. Tại mốc chờ hoàn, số giữ trong sổ 2.000.000 cộng phải thu 800.000 rồi trừ chờ hoàn 400.000 mới khớp phí thuần 2.400.000; các cột trạng thái phải hiển thị riêng.

## 6. Ba ngoại lệ liên quan cùng bộ hồ sơ

### 6.1. Đặt trùng lịch

Phát hiện `LH-G31-02` có cùng người, cùng khoảng thời gian và cùng nguồn lực với `LH-G31-01` chỉ tạo cảnh báo trùng kế hoạch. Nhân viên kiểm tra để giữ, chuyển hoặc hủy lịch theo thẩm quyền. Không tự tạo lượt thứ hai, nhân đôi chỉ định, dòng phí hoặc hồ sơ bảo lãnh.

Nếu hai lượt đã được tạo, đặt trạng thái cần rà soát liên kết và phí; không xóa lượt chỉ vì lịch giống nhau. Các đối tượng đã phát sinh phải được kiểm tra riêng, nhất là dòng có thu tiền hoặc đã nằm trong bảng kê.

### 6.2. Nghi ngờ trùng hồ sơ người bệnh

`NB-G31-02` bị nghi trùng với `NB-G31-01`. Đây là tình huống giả lập về nhận diện, không phải xác nhận hai người là một. Chỉ người có quyền mới được quyết định gộp sau bước kiểm tra và phê duyệt. Lưu mã cũ, mã đích, bằng chứng kiểm tra, quyết định, người thực hiện, thời điểm và các liên kết bị ảnh hưởng.

Ngay cả khi gộp được chấp nhận trong bài tập, không hợp nhất hạn mức hay chuyển hồ sơ bảo lãnh sang mọi lượt theo mã người mới. Kiểm tra lại người thụ hưởng, ngày dịch vụ và phạm vi từng phản hồi. Hồ sơ phản hồi sai người phải được đánh dấu cần xử lý; không sửa nội dung chứng từ gốc cho khớp.

### 6.3. Kết quả được điều chỉnh sau phát hành

Kết quả giả lập của dịch vụ B có `KQ-G31-B/v1`, sau đó có `v2` thay thế theo quy trình được giao thẩm quyền. Bài học chỉ xét mã phiên bản, lý do thay thế, người duyệt và quan hệ với chỉ định, không chứa nội dung hay cách diễn giải lâm sàng.

Giả định của nhánh này: sửa kết quả không làm đổi mã dịch vụ, số lượng hoặc giá. Vì vậy bảng phân bổ v2 vẫn giữ nguyên. Tuy nhiên, nếu bộ tài liệu hỗ trợ bảo lãnh đã tham chiếu kết quả v1, cần đánh dấu bộ tài liệu đó cần rà soát và lập phiên bản bổ sung phù hợp. Không ghi đè v1, không đổi lịch sử gửi và không tự phát tán kết quả mới.

Nếu phát sinh thay đổi dòng phí, tách thành yêu cầu điều chỉnh tài chính mới có người duyệt, phiên bản phân bổ mới và đối chiếu tác động đến từng bên. Việc có kết quả v2 không tự hủy mọi khoản phải thu.

## 7. Quyền truy cập gắn với mục đích, không gắn mặc định với người trả tiền

| Vai trò giả lập | Dữ liệu cần cho công việc | Giới hạn trong bài học |
|---|---|---|
| Tiếp nhận `TN-G31` | Định danh tối thiểu, lịch, lượt, trạng thái cần bổ sung | Không tự duyệt bảo lãnh hoặc hoàn phí |
| Chuyên viên `BLV-G31` | Phạm vi hồ sơ bảo lãnh và tài liệu được phép dùng | Không tự coi thư ngoài là quyết định nội bộ; không tự mở quyền xem toàn bộ kết quả |
| Người duyệt `D-G31` | Dữ kiện kiểm tra và phiên bản cần quyết định | Không tự biến quyết định duyệt thành bản ghi đã nhận tiền |
| Thu ngân `TNG-G31` | Phần người bệnh, khoản thu/hoàn và quyết định được duyệt | Không tự thay quy tắc doanh nghiệp chịu phí |
| Kế toán `KT-G31` | Bảng kê, phân bổ, phải thu, khoản thu và chênh lệch | Không cần toàn bộ nội dung kết quả để theo dõi số tiền |
| Đầu mối doanh nghiệp | Bảng đối chiếu tối thiểu đã được phép chia sẻ | Việc doanh nghiệp trả tiền không tự cấp quyền đọc kết quả người bệnh |
| Bên bảo hiểm/trung gian | Phần thông tin tối thiểu được phép cho đúng mục đích | Không mặc định có cùng quyền; kiểm tra riêng người nhận và phạm vi |

Bản ghi căn cứ chia sẻ `CS-G31-01` là đối tượng độc lập với phản hồi bảo lãnh. Nó lưu phạm vi, mục đích, người nhận, thời hạn và kết quả kiểm tra theo quy trình giả lập. Một tệp ngoài nói “người bệnh đã đồng ý” không tự tạo sự đồng ý thật hoặc quyền truy cập thật.

FHIR R4 `Consent` biểu diễn lựa chọn cho phép/từ chối trong ngữ cảnh chính sách, mục đích và thời hạn; việc lưu tài nguyên hay tệp tham chiếu không thay bước đánh giá căn cứ cho phép sử dụng dữ liệu. Bài này chỉ dùng ý tưởng phân tách đó để thiết kế quy trình mô phỏng. [HL7 FHIR R4: Consent](https://hl7.org/fhir/R4/consent.html).

## 8. Mô hình dữ liệu nghiệp vụ tối thiểu

Các trường dưới đây là thiết kế khái niệm riêng của bài, không phải JSON FHIR hoặc cấu trúc bắt buộc của hệ thống thật.

```text
NguonQuyenLoi
  id, nguoiThuHuongId, benQuyenLoiId, maThamChieu
  khoangHieuLuc, phienBan, trangThaiXacMinh, bangChungIds

HoSoBaoLanh
  id, luotId, nguonQuyenLoiId?, benPhanHoiId, benChiuTienId
  dongDichVuIds, tranTien, khoangApDung, dieuKien
  deNghiVersion, phanHoiVersion, trangThaiNoiBo, bangChungIds

QuanHeCongNo
  id, doanhNghiepId, thoaThuanVersion, phamViDoiTuong
  phamViDichVu, gioiHan, khoangApDung, kyDoiChieu

PhanBoDongPhi
  id, dongPhiId, benChiuTienId, soTien, donViTien
  phienBan, coSoPhanBoRefs, trangThaiDuyet, nguoiDuyetId

ThuHoanVaDoiSoat
  id, loaiSuKien, soTien, benThucChuyenNhanId
  khoanThuGocId?, khoanPhaiThuRefs, trangThaiDoiSoat, maChongTrung
```

Tách trường **bên thực chuyển/nhận tiền** khỏi **bên chịu phí** để xử lý tình huống một đơn vị chuyển hộ. Khoản thu chưa đối soát hoặc chưa được phân bổ phải có trạng thái riêng, không tự giảm phải thu tùy ý. Trong tình huống ở mục 5, mọi khoản thu đều đã được phân bổ và đối soát trong sổ mô phỏng nên không có số tiền chờ phân bổ.

Các bất biến cần ghi vào yêu cầu:

- Một phần tiền của cùng dòng phí tại cùng phiên bản chỉ được tính một lần trong tổng phân bổ; nhiều bằng chứng hỗ trợ không tạo nhiều khoản phải thu.
- Với phạm vi và trạng thái phân bổ đã xác định trong bài: tổng phần các bên bằng phí thuần; phần chưa xác định phải được hiển thị riêng, không giấu vào phần người bệnh.
- Mọi thay đổi sau duyệt có phiên bản, lý do, người thực hiện và liên kết với dữ liệu trước đó.
- Không sửa ngược bằng chứng ngoài để khớp với quyết định nội bộ; lưu bản gốc và quan hệ thay thế.
- Dữ liệu nhận diện, quyền lợi, bảo lãnh, phân bổ, thu tiền và quyền truy cập có vòng đời riêng.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách sửa yêu cầu |
|---|---|---|
| Một cờ “có bảo hiểm” quyết định mọi khoản phí | Áp sai phạm vi và bỏ qua phần người bệnh | Tách nhận diện nguồn quyền lợi, phản hồi và phân bổ theo dòng |
| Cộng “bảo hiểm 1.500.000” và “bảo lãnh 1.800.000” | Đếm trùng tiền, vượt tổng phí | Liên kết hồ sơ bảo lãnh với khoản của bên bảo hiểm, giữ trần riêng |
| Gán trung gian gửi thư làm bên nợ | Báo cáo công nợ sai đối tác | Lưu bên phản hồi, bên chịu tiền và bên chuyển tiền riêng |
| Có tên trong danh sách nhân viên là doanh nghiệp trả hết | Tạo khoản phải thu chưa có cơ sở | Kiểm tra phạm vi và phiên bản quan hệ công nợ trong quy trình |
| Chấp thuận bảo lãnh đồng nghĩa đã thu đủ | Đóng đối chiếu khi còn thiếu tiền | Đối soát bản ghi thu độc lập và tính phần còn phải thu |
| Hủy dòng đã thu bằng cách xóa dòng | Không truy được số hoàn và bảng kê cũ | Giữ dòng gốc, thêm điều chỉnh, phân bổ mới và liên kết thu/hoàn |
| Gộp người bệnh rồi cộng hạn mức hai hồ sơ | Dùng sai quyền lợi theo người/lượt | Phê duyệt gộp, lưu mã cũ và kiểm tra lại từng phạm vi |
| Doanh nghiệp trả tiền nên được xem kết quả | Lộ dữ liệu ngoài mục đích | Kiểm tra căn cứ, người nhận, mục đích và dữ liệu tối thiểu riêng |

## Bài thực hành

### Bài 1. Phân loại và xác định điều còn thiếu

Có ba dữ liệu giả lập: một ảnh thẻ có ngày hiệu lực, một thư từ trung gian ghi “đồng ý tối đa 1.800.000” nhưng không có mã lượt, và một danh sách nhân viên của `DN-G31` có tên `NB-G31-01`. Với mỗi dữ liệu, hãy ghi đối tượng cần lưu, câu hỏi nó có thể hỗ trợ và một kết luận chưa được phép đưa ra. Chưa có khoản thu nào trong bài này. Đầu ra: bảng ba hàng gồm đối tượng, thông tin còn thiếu, câu hỏi được hỗ trợ và kết luận chưa được phép suy ra.

### Bài 2. Đối chiếu sau hủy

Dữ kiện độc lập, đều là VND giả lập: lượt EX31-02 có phí ban đầu 3.000.000; hủy toàn bộ một dòng 600.000. Phân bổ hiện hành sau hủy là BH 1.500.000, DN 700.000, NB 200.000. Khoản thu trước hoàn đã đối soát: BH 1.000.000, DN 400.000, NB 600.000. Một bản ghi hoàn cho NB 400.000 đã hoàn tất; không có khoản khác. Đầu ra: bảng ba bên gồm phân bổ, thu thuần và còn phải thu; ba phép đối chiếu tổng. Giải thích vì sao người bệnh chỉ chịu 200.000 nhưng tổng còn phải thu vẫn là 800.000. Với biến thể độc lập là khoản hoàn mới được duyệt, chưa hoàn xong, có được báo “thu thuần đã đối soát 1.600.000” như trạng thái hoàn xong không? Nêu các cột trạng thái phải tách.

### Bài 3. Xử lý sự kiện nhận lại và nội dung xung đột

Dữ kiện độc lập, VND giả lập: lượt EX31-03 chỉ có một dòng phí 1.200.000, phân bổ v1 đã duyệt gồm BH 700.000, DN 300.000, NB 200.000. Trong sổ chỉ có khoản thu từ NB 200.000 đã đối soát, BH/DN chưa thu. Dòng chưa thực hiện và quy trình mô phỏng đã duyệt hủy toàn bộ, không có phí hủy. Sự kiện `HUY-EX31-03` với số tiền 1.200.000 được gửi hai lần cùng nội dung, rồi lần ba vẫn cùng mã nhưng đổi số tiền thành 1.100.000. Khoản hoàn NB mới được duyệt, chưa hoàn xong.

Đầu ra: bảng ba lần nhận nêu quyết định và số điều chỉnh/phiên bản/yêu cầu hoàn được tạo; bảng trạng thái cuối của phí thuần, phân bổ, phải thu, số tiền còn giữ và chờ hoàn. Nêu dấu vết nào phải giữ để nhận lại không tạo hoàn trùng và xung đột không ghi đè dữ liệu đã duyệt.

### Bài 4. Từ chối thay đổi sai lớp dữ liệu

Một người đề xuất ba thay đổi: đặt trạng thái thu tiền thành “đã đủ” khi bảo lãnh được tiếp nhận; tự mở quyền xem kết quả cho đầu mối doanh nghiệp; và thay thế v1 kết quả bằng v2 không lưu bản cũ. Dữ kiện của bài độc lập: chưa có bản ghi thu, căn cứ truy cập cho doanh nghiệp chưa được kiểm tra; v1 kết quả đã phát hành, v2 đang đề nghị thay thế và chưa có thay đổi giá dịch vụ. Hãy viết lại mỗi thay đổi thành yêu cầu vận hành an toàn, nêu đối tượng nào được đổi và bằng chứng/kiểm tra cần có. Đầu ra: ba yêu cầu Given–When–Then, mỗi yêu cầu chỉ rõ vai trò xử lý, trạng thái được phép đổi và trạng thái không được đổi theo sự kiện đó.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1:** Ảnh thẻ là bằng chứng để kiểm tra nguồn quyền lợi, chưa chứng minh một dịch vụ được chi trả. Thư trung gian là bằng chứng đầu vào hồ sơ bảo lãnh, còn thiếu liên kết lượt và kiểm tra bên chịu tiền, phạm vi, điều kiện, thời hạn; chưa được tự đổi phân bổ. Danh sách nhân viên hỗ trợ nhận diện đối tượng trong quan hệ công nợ, chưa chứng minh mọi phí thuộc doanh nghiệp. Cả ba đều không phải tiền đã nhận hoặc căn cứ tự động cho phép chia sẻ kết quả.

| Dữ liệu đầu vào | Câu hỏi hỗ trợ và đối tượng lưu | Cần làm rõ trước bước xử lý tiếp |
|---|---|---|
| Ảnh thẻ có ngày hiệu lực | Nhận diện nguồn quyền lợi để kiểm tra; lưu bằng chứng gắn nguồn quyền lợi | Đúng người thụ hưởng, bên phát hành và phạm vi dịch vụ đang xét; ngày trên ảnh không thay xác minh |
| Thư trung gian có trần, thiếu mã lượt | Phạm vi phản hồi đề xuất; lưu bằng chứng gắn hồ sơ bảo lãnh chưa xác minh | Liên kết đúng lượt, dòng phí, phiên bản đề nghị, bên chịu tiền, điều kiện và thời hạn |
| Danh sách nhân viên | Đối tượng có thể thuộc phạm vi thỏa thuận; lưu bằng chứng gắn quan hệ công nợ | Đúng người, kỳ áp dụng và phiên bản/phạm vi thỏa thuận đã được người có thẩm quyền xác nhận trong mô phỏng |

**Bài 2:** Sau hủy, người bệnh được phân bổ 200.000 và có thu thuần 200.000 nên không còn phải thu từ họ. Bên bảo hiểm còn 1.500.000 - 1.000.000 = 500.000; doanh nghiệp còn 700.000 - 400.000 = 300.000. Tổng còn phải thu là 800.000. Nếu mới duyệt hoàn, không được dùng số liệu như đã hoàn xong: tiền thu ghi nhận trước hoàn vẫn là 2.000.000 và có khoản phải hoàn/chờ hoàn 400.000 theo sổ giả lập; báo cáo phải tách trạng thái này, không giả định tiền đã ra.

| Bên | Phân bổ sau hủy | Thu thuần khi đã hoàn xong | Còn phải thu |
|---|---:|---:|---:|
| BH | 1.500.000 | 1.000.000 | 500.000 |
| DN | 700.000 | 400.000 | 300.000 |
| NB | 200.000 | 200.000 | 0 |
| Tổng | 2.400.000 | 1.600.000 | 800.000 |

Ba phép đối chiếu: phí thuần = 3.000.000 - 600.000 = 2.400.000; tổng phân bổ = 1.500.000 + 700.000 + 200.000 = 2.400.000; thu thuần sau hoàn + còn phải thu = 1.600.000 + 800.000 = 2.400.000. Với biến thể chờ hoàn, giữ riêng đã thu 2.000.000, hoàn hoàn tất 0 và chờ hoàn 400.000; không cộng khoản chờ hoàn vào “còn phải thu từ người bệnh”.

**Bài 3:** Lần đầu tạo đúng một điều chỉnh âm 1.200.000, một phân bổ v2 và một yêu cầu hoàn 200.000. Lần hai trả kết quả cũ, không tạo thêm; lần ba báo xung đột nội dung, giữ bản đã xử lý và giao người có thẩm quyền rà soát, không tự giảm số hủy còn 1.100.000. Trạng thái cuối: phí thuần và phân bổ v2 đều 0; phải thu BH/DN/NB đều 0; số tiền NB còn giữ trong sổ 200.000 và chờ hoàn 200.000, chưa được gắn nhãn hoàn xong. Phí thuần = 200.000 đang giữ + 0 phải thu - 200.000 chờ hoàn = 0. Cần lưu mã sự kiện, tham chiếu dòng gốc, phiên bản, nội dung được so sánh, kết quả lần đầu, dấu vết nhận lại và người xử lý xung đột. Kiểm tra trùng và ghi nhận kết quả phải là một xử lý nhất quán để hai lần nhận đồng thời cũng không sinh hai yêu cầu hoàn.

**Bài 4:** Tiếp nhận bảo lãnh chỉ cập nhật trạng thái và phạm vi hồ sơ sau kiểm tra; thu tiền đổi khi có bản ghi thu được đối soát. Chia sẻ dữ liệu cần kiểm tra căn cứ, mục đích, phạm vi, người nhận và quyền riêng, không dựa chỉ vào người trả phí. Điều chỉnh kết quả tạo v2 liên kết thay thế v1, có người duyệt và dấu vết; chỉ rà soát tác động tài chính hoặc tài liệu hỗ trợ nếu liên quan, không tự sửa giá hay tự gửi lại dữ liệu.

Ba điều kiện chấp nhận mẫu cho Bài 4:
- **Given** phản hồi bảo lãnh đã qua kiểm tra nhưng chưa có khoản thu, **When** người duyệt tiếp nhận phạm vi, **Then** chỉ trạng thái hồ sơ bảo lãnh đổi; kế toán/thu ngân vẫn theo dõi thu riêng và không đánh dấu đã thu đủ.
- **Given** chưa xác định căn cứ truy cập cho đầu mối doanh nghiệp, **When** có yêu cầu xem kết quả, **Then** vai trò quản lý truy cập rà soát mục đích, người nhận và dữ liệu tối thiểu; không mở quyền chỉ vì doanh nghiệp trả phí.
- **Given** v1 đã phát hành và v2 chưa được duyệt, **When** người có thẩm quyền duyệt thay thế trong mô phỏng, **Then** lưu v2 liên kết v1 cùng lý do/dấu vết, đánh dấu tài liệu hỗ trợ cần rà soát nếu có; không xóa v1, tự sửa giá hoặc tự gửi ra ngoài.

</details>


## Câu hỏi tự kiểm tra

1. Bảo hiểm, bảo lãnh viện phí và quan hệ công nợ doanh nghiệp có phải ba lựa chọn loại trừ nhau của một lượt không? Vì sao?
2. Phản hồi hiệu lực/quyền lợi và phản hồi chấp thuận trước khác nhau ở câu hỏi nghiệp vụ nào? Bản nào tự chứng minh đã nhận tiền?
3. Nếu trần bảo lãnh là 1.800.000 nhưng phần được phân bổ chỉ 1.500.000, chênh 300.000 có tự tạo một khoản phải thu mới không?
4. Tại sao bên chuyển tiền hộ không nhất thiết là bên chịu phí? Cần giữ hai quan hệ nào khi đối chiếu?
5. Hai hồ sơ có cùng tên và hai lịch có cùng thời gian có đủ để tự gộp người hoặc xóa lượt không?
6. Khi kết quả v2 không đổi dịch vụ, số lượng hay giá, tại sao vẫn phải rà soát bộ tài liệu bảo lãnh mà không tự đổi công nợ?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Không.** Một lượt có thể cùng dùng nguồn quyền lợi bảo hiểm, hồ sơ phản hồi bảo lãnh cho một số dòng và doanh nghiệp trả sau phần khác. Mỗi quan hệ có phạm vi riêng nên một ô chọn duy nhất làm mất thông tin.
2. **Phản hồi hiệu lực/quyền lợi** trả lời nguồn có hiệu lực và thông tin quyền lợi/yêu cầu chấp thuận trước; **phản hồi chấp thuận trước** trả lời việc xét bộ dịch vụ trong yêu cầu. Không bản nào tự chứng minh tiền đã vào sổ được đối soát; phải đọc đúng loại yêu cầu và dùng bản ghi thu riêng.
3. **Không.** Trần là giới hạn phạm vi trong dữ kiện, không phải số phải thu hoặc tiền thực nhận. Chỉ khoản phân bổ có căn cứ được duyệt trong mô phỏng mới đi vào đối chiếu, không “dùng hết hạn mức” bằng cách sinh thêm phí.
4. **Vì vai trò chuyển hộ khác vai trò được phân bổ trách nhiệm phí.** Giữ liên kết khoản thu với bên thực chuyển và liên kết phân bổ/phải thu với bên chịu phí; khoản chưa rõ phải để chờ đối soát, không tự chuyển con nợ sang người gửi.
5. **Không.** Đó là tín hiệu cần rà soát, không phải bằng chứng đủ về cùng người hoặc cùng lượt. Gộp người cần kiểm tra/phê duyệt, còn lịch, lượt, phí và bảo lãnh phải rà soát liên kết riêng để không mất lịch sử hoặc nhân đôi phí.
6. **Vì tài liệu đã gửi có thể tham chiếu v1.** Cần lưu v2, quan hệ thay thế và đánh dấu bộ tài liệu cần rà soát theo quyền; khi không có thay đổi dòng phí thì phân bổ/phải thu không tự đổi, cũng không tự gửi phiên bản mới ra ngoài.

</details>

## Checklist trước khi xuất bản

Trước khi chốt yêu cầu cho bảo lãnh viện phí, kiểm tra:

- [ ] Phân biệt nguồn quyền lợi, hồ sơ bảo lãnh và quan hệ công nợ doanh nghiệp.
- [ ] Đúng người, lịch, lượt, chỉ định, dòng phí và phiên bản kết quả; không dùng một mã thay cho mọi đối tượng.
- [ ] Tách bên phản hồi, bên chịu tiền, bên thực chuyển tiền và người duyệt nội bộ.
- [ ] Bằng chứng ngoài được kiểm tra, không tự biến thành đồng ý, quyền lợi, quyết định chi trả hoặc tiền đã thu.
- [ ] Bảng phân bổ không đếm trùng trần bảo lãnh và khớp phí thuần sau điều chỉnh.
- [ ] Thu, hoàn, phải thu và chênh lệch có trạng thái, liên kết gốc và dấu vết riêng.
- [ ] Gộp hồ sơ, hủy dịch vụ và sửa kết quả không xóa lịch sử hoặc mở rộng quyền truy cập tự động.
- [ ] Chỉ chia sẻ dữ liệu đúng mục đích, đúng người nhận và phạm vi đã được kiểm tra.
- [ ] Kiểm thử ca mẫu cho đúng phí thuần 2.400.000, thu thuần sau hoàn 1.600.000, phải thu BH 500.000/DN 300.000/NB 0; mốc chờ hoàn có cột riêng.
- [ ] Thử nhận lại cùng mã/cùng nội dung không tạo thêm điều chỉnh hoặc yêu cầu hoàn; cùng mã/khác nội dung được báo xung đột và giữ bản gốc.

Các tài liệu HL7 được dẫn trong bài là nguồn tham khảo để phân tách khái niệm dữ liệu. Chúng không xác định quyền lợi bảo hiểm, hiệu lực bảo lãnh, thời hạn công nợ, quy tắc hoàn phí hoặc nghĩa vụ của một bên tại Việt Nam. Các quyết định đó không được suy ra từ ví dụ giả lập này.

## Tài liệu tham khảo

Các nguồn chính thức dưới đây được dùng để phân tách khái niệm dữ liệu của **FHIR R4 v4.0.1**, không phải để suy quyền lợi, hiệu lực hợp đồng hoặc nghĩa vụ thanh toán thật. Mô hình trạng thái, mã giả lập và bảng phân bổ trong bài là thiết kế học tập riêng, không phải một triển khai FHIR hay quy tắc áp dụng tại Việt Nam.

1. [HL7 FHIR R4 — Coverage: Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/coverage.html). Tra cứu thông tin cấp cao của nguồn chi trả, người thụ hưởng và trường hợp self-pay; tránh đồng nhất mọi Coverage với bảo hiểm.
2. [HL7 FHIR R4 — CoverageEligibilityResponse: Scope and Usage](https://hl7.org/fhir/R4/coverageeligibilityresponse.html). Tra cứu phạm vi phản hồi hiệu lực, chi tiết quyền lợi và yêu cầu chấp thuận trước; phân biệt với bản ghi thu tiền.
3. [HL7 FHIR R4 — ClaimResponse: Scope and Usage](https://hl7.org/fhir/R4/claimresponse.html). Tra cứu sự khác nhau giữa phản hồi dự tính, chấp thuận trước và xử lý yêu cầu chi trả; không coi chấp thuận trước là thanh toán đã hoàn tất.
4. [HL7 FHIR R4 — Account: Scope and Usage; Background and Context](https://hl7.org/fhir/R4/account.html). Tra cứu vai trò tài khoản gắn khoản phí và bên liên quan; phép tính số dư và phân bổ thuộc hệ thống viện phí, không phải thuộc tính số dư sẵn có của Account R4.
5. [HL7 FHIR R4 — Consent: Scope and Usage](https://hl7.org/fhir/R4/consent.html). Tra cứu việc biểu diễn lựa chọn theo người nhận, hành động, chính sách, mục đích và thời hạn; bản ghi mô phỏng không tự xác lập sự đồng ý hoặc quyền chia sẻ thật.
