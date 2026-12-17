# Đối chiếu định danh, quyền lợi và ngày sử dụng dịch vụ trước khi gửi

> **Trọng tâm bài học:** Đối chiếu liên kết người bệnh, phạm vi ảnh chụp quyền lợi và ngày dịch vụ trên cùng bộ phiên bản trước khi đặt bản mô phỏng vào hàng đợi nội bộ. **Nguyên tắc cốt lõi:** Mỗi kết luận phải truy ngược được về chứng cứ đã cấp; thiếu dữ kiện hoặc đổi phiên bản thì dừng để rà soát, không sửa nguồn hay suy diễn quyền được chi trả.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, sự kiện thực hiện và phiên bản kết quả trong một bộ đối chiếu.
- Lập bảng so sánh ba trục tham chiếu người bệnh, phạm vi ảnh chụp quyền lợi và ngày dịch vụ, kèm nguồn và phiên bản cho mỗi kết luận.
- Tính riêng tổng phân bổ giả lập từng bên và ròng sổ thu/hoàn từ các sự kiện đã cho, không đồng nhất phần dự kiến với tiền đã nhận.
- Viết tiêu chí nghiệm thu chặn dữ kiện thiếu, phiên bản kết quả bị thay thế và dấu duyệt không cùng bộ phiên bản.
- Kiểm chứng thao tác lặp chỉ tạo một biên nhận hàng đợi giả lập và không mở rộng quyền xem dữ liệu.

## 1. Phạm vi của điểm kiểm soát trước khi gửi

Trong chương **Đề nghị thanh toán**, bài này xét tính nhất quán của một bộ dữ liệu đã được chuẩn bị: bộ đề nghị có đang trỏ đến đúng tham chiếu người bệnh, đúng phiên bản ảnh chụp quyền lợi và đúng ngày sử dụng dịch vụ trong bộ dữ liệu hay không. Một trường riêng lẻ có vẻ hợp lệ chưa đủ nếu ba nhóm thông tin không cùng nói về một người, một dịch vụ và một thời điểm.

> **Ranh giới thực hành:** Tất cả mã, ngày, phiên bản, số tiền và vai trò trong bài đều giả lập. “Định danh” chỉ là tham chiếu mờ đã được bộ đề xác nhận trước; người học không xác minh danh tính thật. “Quyền lợi” chỉ là ảnh chụp giả lập được cung cấp sẵn; người học không tra cứu, xác định hay xác nhận quyền lợi bảo hiểm. “Gửi” chỉ là đặt một bản ghi vào **hàng đợi giả lập nội bộ**, không nộp hồ sơ, liên hệ bên chi trả, gọi dịch vụ bên ngoài hoặc tạo giao dịch. Bài không đưa ra tư vấn pháp lý, tài chính, chẩn đoán hay điều trị.

Đầu ra của điểm kiểm soát gồm:

- Một kết quả so sánh có gắn phiên bản đầu vào.
- Những sai lệch cần đưa vào hàng đợi rà soát, kèm người phụ trách giả lập.
- Một ảnh chụp bộ đề nghị đủ nhất quán để đi tiếp trong mô hình nội bộ, hoặc một trạng thái đang chờ làm rõ.

Cụm từ **đủ nhất quán** không có nghĩa là được bảo hiểm chấp nhận, được thanh toán, đã nhận tiền hay đã hoàn tất nghĩa vụ của bất kỳ bên nào. Bài không xây dựng quyết định chi trả.

## 2. Phân biệt các đối tượng trước khi đối chiếu

Không dùng một mã chung để thay thế mọi đối tượng của hành trình người bệnh.

| Đối tượng | Vai trò trong mô hình vận hành | Điều không được suy ra từ đối tượng đó |
|---|---|---|
| Hồ sơ người bệnh | Neo các liên kết bằng tham chiếu mờ đã được bộ đề chuẩn hóa | Không dùng họ tên gần giống để kết luận hai người là một |
| Lịch hẹn | Ghi nhận kế hoạch về thời gian, nơi tiếp nhận, trạng thái lịch | Có lịch hẹn không chứng minh đã sử dụng dịch vụ |
| Lượt khám | Ghi nhận lần tiếp nhận hoặc đợt tương tác theo phạm vi bộ đề | Một lượt khám không đồng nghĩa mọi chỉ định trong lượt đều đã thực hiện |
| Chỉ định dịch vụ | Ghi nhận yêu cầu nghiệp vụ đối với một dịch vụ | Ngày tạo chỉ định không tự động là ngày sử dụng dịch vụ |
| Sự kiện thực hiện dịch vụ | Cung cấp ngày sử dụng dịch vụ và trạng thái thực hiện trong dữ liệu giả lập | Không thay bằng ngày hẹn hoặc ngày lập bộ đề nghị |
| Kết quả | Đối tượng có phiên bản, liên kết với dịch vụ và chỉ định tương ứng | Phiên bản cũ không tự trở thành hiện hành vì đã từng được xuất |
| Ảnh chụp quyền lợi | Bằng chứng giả lập đã chuẩn bị cho một phạm vi tham chiếu, dịch vụ và ngày cụ thể | Không tự tạo cam kết thanh toán cho một dòng đề nghị |
| Dòng đề nghị | Đơn vị đối chiếu gắn dịch vụ, ngày, tham chiếu và phần phân bổ giả lập | Tổng tiền khớp không chứng minh các liên kết bên trong đều đúng |

Ví dụ, hai lịch hẹn trùng thời gian có thể cùng trỏ tới một hồ sơ giả lập nhưng không tạo ra hai lần sử dụng dịch vụ. Ngược lại, một lượt khám có thể chứa nhiều dòng dịch vụ với ngày khác nhau. Vì vậy, đối chiếu ngày phải xuống đến dòng dịch vụ, không chỉ nhìn ngày ở đầu bộ đề nghị.

## 3. Bộ đầu vào có phiên bản

Bộ đề cung cấp các ảnh chụp bất biến. Người học chỉ đọc các trường cần thiết cho phép so sánh, không bổ sung dữ liệu thật hoặc tự tra cứu để lấp chỗ trống.

| Nhóm đầu vào | Nội dung tối thiểu cần có trong bộ đề | Ví dụ trường mô phỏng |
|---|---|---|
| Liên kết hồ sơ | Tham chiếu chuẩn; phiên bản bảng ánh xạ đã được xác nhận trước | `personRef`, `personVersion`, `mappingVersion` |
| Bối cảnh dịch vụ | Tham chiếu lịch hẹn, lượt khám, chỉ định và sự kiện thực hiện | `appointmentRef`, `encounterRef`, `orderRef`, `serviceEventRef` |
| Ngày sử dụng | Giá trị ngày do ảnh chụp nguồn cung cấp; nguồn ngày; múi giờ nếu có thời điểm | `serviceDate`, `dateSourceRef`, `timeZone` |
| Ảnh chụp quyền lợi | Tham chiếu người thụ hưởng giả lập, bên chi trả giả lập, phạm vi dịch vụ và ngày, phiên bản | `beneficiaryRef`, `payerRef`, `serviceGroupRef`, `scopeDate`, `benefitSnapshotVersion` |
| Trạng thái dòng | Phiên bản trạng thái thực hiện, hủy hoặc thay thế đã có trong bộ đề | `lineState`, `lineStateVersion` |
| Phân bổ viện phí | Ảnh chụp phân bổ giả lập theo từng bên, tách khỏi nhật ký thu/hoàn tiền giả lập | `allocationSnapshotRef`, `patientPart`, `payerPart` |
| Kết quả và lưu vết | Tham chiếu phiên bản hiện hành, liên kết thay thế và dấu vết thay đổi được cung cấp | `resultVersionRef`, `supersedesRef`, `auditRef` |

Các tên trường trên là **từ vựng riêng của mô hình học tập**, không phải cấu trúc thông điệp chuẩn và không phải hướng dẫn triển khai kết nối thanh toán.

Mỗi kết quả đối chiếu cần ghi lại đúng bộ phiên bản đã dùng. Nếu chỉ lưu `personRef` và ngày chạy mà không lưu phiên bản ảnh chụp quyền lợi, người rà soát sau này khó giải thích vì sao hai lần kiểm tra cho kết quả khác nhau.

### Ba câu hỏi về thời gian của một ảnh chụp

1. **Ảnh chụp được ghi nhận lúc nào?** Đây là thời điểm tạo hoặc tiếp nhận dữ liệu trong bộ đề.
2. **Ảnh chụp nói về ngày hoặc khoảng ngày nào?** Đây là phạm vi dữ liệu đang mô tả.
3. **Bộ đề nghị đang dùng phiên bản nào?** Đây là liên kết phiên bản đã được đóng băng cho lần đối chiếu.

Một ảnh chụp mới tạo hôm nay có thể nói về một ngày dịch vụ trước đó. Một ảnh chụp cũ cũng không tự động sai chỉ vì ngày tạo cũ. Trong bài, chỉ kết luận **khớp hoặc lệch phạm vi/phiên bản theo dữ kiện đã cho**; không tự đặt thời hạn hiệu lực cho ảnh chụp.

## 4. Trục đối chiếu thứ nhất: tham chiếu định danh

### 4.1. So sánh liên kết đã được xác nhận trước

Điểm kiểm soát dùng tham chiếu mờ, không dùng dữ liệu nhận diện cá nhân. Ví dụ, bộ đề đã cung cấp bảng ánh xạ được phê duyệt giả lập:

| Tham chiếu cũ | Tham chiếu chuẩn | Phiên bản bằng chứng ánh xạ |
|---|---|---|
| `PER-SIM-009@v1` | `PER-SIM-041@v3` | `MAP-SIM-12@v2` |

Việc so sánh chỉ kiểm tra rằng bộ đề nghị, lượt khám, dịch vụ và ảnh chụp quyền lợi cùng liên kết với `PER-SIM-041@v3`, trực tiếp hoặc qua bằng chứng ánh xạ đã cho. Nó không xác minh người thật đứng sau mã này và không tự thực hiện gộp hồ sơ.

Nếu không có bằng chứng ánh xạ, hai tham chiếu khác nhau được ghi là **chưa giải thích được sự khác biệt**. Không đoán rằng chúng cùng một người chỉ vì dùng cùng số điện thoại, tên hoặc ngày sinh. Các dữ liệu nhận diện đó cũng không cần xuất hiện trong bài thực hành.

### 4.2. Tách tham chiếu người bệnh và tham chiếu bên chi trả

Trong bộ đề, người được gắn với dịch vụ có thể khác đối tượng đứng tên một thỏa thuận giả lập. Vì vậy, trường cần đối chiếu ở đây là tham chiếu **người thụ hưởng của ảnh chụp đã cho**, không phải tùy ý chọn một trường chứa mã người.

Cùng tên bên chi trả cũng chưa đủ. `PAY-SIM-2` đi với `COV-SIM-7@v4` không thay thế được một bộ tham chiếu khác chỉ vì giao diện hiển thị cùng nhãn. So sánh cả tham chiếu và phiên bản theo cấu trúc dữ kiện, không dùng nhãn hiển thị làm khóa.

### 4.3. Gộp hồ sơ trùng trong mô hình giả lập

Nếu bộ đề có một sự kiện gộp đã được phê duyệt giả lập, dấu vết cần giữ gồm tham chiếu cũ, tham chiếu chuẩn, phiên bản ánh xạ, lý do và mã người duyệt giả lập. Bộ đề nghị mới có thể dùng tham chiếu chuẩn nhưng không xóa lịch sử của bản trước.

Khi bộ đề chỉ ghi “nghi trùng”, chưa có ánh xạ đã được xác nhận, điểm kiểm soát phải đưa chênh lệch vào hàng đợi rà soát. Không tự gộp, không kéo theo việc tự chuyển quyền truy cập, và không cộng dồn các khoản phân bổ chỉ vì hai hồ sơ có vẻ liên quan.

## 5. Trục đối chiếu thứ hai: phạm vi ảnh chụp quyền lợi

Trong bài này, ảnh chụp quyền lợi là đầu vào giả lập do bộ đề chuẩn bị trước. Người học kiểm tra **bộ đề nghị có viện dẫn đúng ảnh chụp cho phạm vi đang xét hay không**, không quyết định một người hay dịch vụ có được bảo hiểm hay không.

Các chiều so sánh gồm:

- **Người thụ hưởng:** tham chiếu trong ảnh chụp có cùng liên kết chuẩn với dòng dịch vụ không?
- **Bên chi trả và bộ tham chiếu:** có đúng cặp được bộ đề gán cho dòng không?
- **Phạm vi dịch vụ:** mã nhóm hoặc mã dịch vụ đã chuẩn bị có đúng với dòng đang xét không?
- **Phạm vi ngày:** ngày sử dụng dịch vụ của dòng có trùng với ngày hoặc nằm trong khoảng ngày mà bộ đề nêu không?
- **Phiên bản:** bản được viện dẫn có đúng bản mà bộ dữ liệu đánh dấu là dùng cho lần so sánh này không?
- **Tính đầy đủ:** có đủ các trường cần so sánh không, hay ảnh chụp chỉ có một phần thông tin?

Thiếu dữ liệu là một kết quả riêng. Chẳng hạn, ảnh chụp có đúng `personRef` nhưng thiếu phạm vi dịch vụ không cho phép kết luận “khớp toàn bộ”. Cũng không được biến sự thiếu hụt đó thành kết luận “không được hưởng”. Kết quả phù hợp là `SCOPE_INCOMPLETE`, gắn với nhóm phụ trách dữ liệu giả lập.

Tương tự, một trường trạng thái kỹ thuật mang nghĩa “đã xử lý xong” chỉ nói về tiến trình tạo bản ghi. Nó không thay thế các phép so sánh nội dung và không có nghĩa là một khoản tiền đã được chấp nhận.

### Tách phân bổ dự kiến và dòng tiền

Bộ đề có thể cung cấp phần dự kiến của người bệnh và bên chi trả để kiểm tra tính nhất quán. Cần ghi rõ đó là **phân bổ mô phỏng**, không phải quyết định chi trả hoặc số tiền cần thu thật.

| Đại lượng | Câu hỏi được trả lời trong bài |
|---|---|
| Phí ròng mô phỏng của dòng | Giá trị còn lại sau điều chỉnh đã có sẵn trong ảnh chụp là bao nhiêu? |
| Phần người bệnh giả lập | Ảnh chụp phân bổ đang gán bao nhiêu cho phía người bệnh? |
| Phần bên chi trả giả lập | Ảnh chụp phân bổ đang gán bao nhiêu cho phía bên chi trả? |
| Thu/hoàn tiền giả lập | Bộ đề ghi nhận sự kiện dòng tiền nào, với phiên bản nào? |
| Kết quả đối chiếu | Những ảnh chụp trên có cùng phiên bản phạm vi và có khớp số học không? |

Phần bên chi trả giả lập không đồng nghĩa đã thu được từ bên đó. Khoản người bệnh đã nộp giả lập cũng không tự chứng minh toàn bộ dòng dịch vụ phải nằm trong bộ đề nghị. Khi có chênh lệch, chỉ ghi nhận chênh lệch và tham chiếu chứng cứ; không tự tạo thu tiền, hoàn tiền hoặc chuyển trách nhiệm giữa các bên.

## 6. Trục đối chiếu thứ ba: ngày sử dụng dịch vụ

### 6.1. Không lấy ngày thuận tiện nhất

Một hành trình có thể có nhiều ngày khác nhau:

| Loại ngày | Ý nghĩa trong dữ liệu giả lập |
|---|---|
| Ngày hẹn | Ngày dự kiến đến cơ sở |
| Ngày tiếp nhận | Ngày mở lượt khám |
| Ngày chỉ định | Ngày ghi yêu cầu dịch vụ |
| Ngày sử dụng dịch vụ | Ngày của sự kiện thực hiện do bộ đề cung cấp |
| Ngày có kết quả | Ngày ghi nhận phiên bản kết quả |
| Ngày thu tiền | Ngày xuất hiện sự kiện thu trong sổ mô phỏng |
| Ngày lập bộ đề nghị | Ngày tạo bản nháp đối chiếu |

Quy ước riêng của bài: trường `serviceDate` phải đối chiếu với ngày trên ảnh chụp sự kiện thực hiện dịch vụ đã được cung cấp. Không lấy ngày hẹn, ngày có kết quả hoặc ngày thu tiền để thay thế khi chúng khác nhau. Quy ước này là dữ kiện bài học, không phải quy tắc nộp hồ sơ của một hệ thống bảo hiểm cụ thể.

### 6.2. Ngày, thời điểm và múi giờ

Một giá trị chỉ có ngày như `2030-04-15` không chứa múi giờ để người học tự chuyển đổi. Nếu bộ đề cung cấp thời điểm đầy đủ, cần giữ nguyên thời điểm cùng quy ước múi giờ đã cho.

Ví dụ riêng về cùng một thời điểm: `2030-04-14T17:30:00Z` tương ứng `2030-04-15T00:30:00+07:00`. Nếu nguồn của bộ đề quy định ngày dịch vụ theo múi giờ `+07:00`, ngày dùng để so sánh là `2030-04-15`. Không cắt chuỗi UTC lấy `2030-04-14`, cũng không sửa thời điểm gốc. Nếu bộ đề không chỉ ra múi giờ hoặc nguồn ngày có mâu thuẫn, ghi `DATE_CONTEXT_INCOMPLETE` vào hàng đợi rà soát.

### 6.3. Dịch vụ kéo dài hoặc đổi ngày

Với một dòng có khoảng thời gian qua nhiều ngày, bài học yêu cầu bộ đề nêu rõ ảnh chụp phạm vi ngày dùng để đối chiếu. Không tự chọn ngày đầu, ngày cuối hoặc tách dòng để làm cho dữ liệu “vừa” với ảnh chụp quyền lợi.

Khi lịch hẹn được dời, cần phân biệt bản lịch hẹn đã hủy và bản lịch hẹn hiện hành. Lịch hẹn cũ vẫn có thể được giữ trong lịch sử nhưng không tạo thêm sự kiện sử dụng dịch vụ. Nếu có hai lịch hẹn cùng trỏ tới một sự kiện thực hiện, đó là vấn đề liên kết cần rà soát, không phải căn cứ để nhân đôi dòng đề nghị.

## 7. Luồng đối chiếu trong hàng đợi giả lập nội bộ

```mermaid
flowchart TD
    A[Nhận bộ ảnh chụp giả lập đã cấp] --> B[Đóng băng bộ tham chiếu và phiên bản]
    B --> C[So sánh liên kết người bệnh]
    C --> D[So sánh phạm vi ảnh chụp quyền lợi]
    D --> E[So sánh ngày và phiên bản dịch vụ]
    E --> F[Đối chiếu trạng thái dòng và phân bổ đã cho]
    F --> G{Có lệch hoặc thiếu dữ kiện?}
    G -->|Có| H[Đưa sai lệch vào hàng đợi rà soát nội bộ]
    H --> I[Nhận ảnh chụp thay thế được bộ đề cấp]
    I --> B
    G -->|Không| J[Chờ người duyệt giả lập]
    J --> K{Bộ phiên bản còn nguyên?}
    K -->|Không| B
    K -->|Có| L[Đặt đúng bản vào hàng đợi gửi giả lập nội bộ]
```

Không có nhánh nào của sơ đồ kết nối ra ngoài hoặc gửi tới đơn vị bảo hiểm. “Người duyệt giả lập” là vai trò trong tình huống, không phải người học được trao quyền quyết định thanh toán.

### Các điểm kiểm soát của luồng

1. **Chốt phạm vi kiểm tra:** ghi mã bản nháp, các dòng thuộc phạm vi và bộ phiên bản. Không trộn dữ liệu của hai lần chạy thành một kết quả.
2. **So sánh độc lập từng trục:** có thể ghi nhiều sai lệch trên cùng một dòng. Một mã lỗi định danh không làm biến mất chênh lệch ngày đã quan sát được.
3. **Không sửa tại chỗ dữ liệu nguồn:** kết quả đối chiếu chỉ đọc ảnh chụp. Nếu bộ đề cấp bản thay thế, tạo lần đối chiếu mới và liên kết lần cũ.
4. **Khóa bản được duyệt:** dấu duyệt phải gắn đúng phiên bản và danh sách dòng. Một thay đổi ở ảnh chụp liên quan làm dấu duyệt cũ không còn áp dụng cho bản mới trong mô hình bài học.
5. **Không tạo bản ghi hàng đợi trùng:** lặp thao tác với cùng mã bộ đề nghị và cùng dấu vân tay phiên bản phải trả lại cùng biên nhận hàng đợi giả lập, không thêm một bản khác.
6. **Phân biệt biên nhận và kết quả nghiệp vụ:** `MOCK_QUEUED` chỉ có nghĩa hàng đợi nội bộ đã ghi nhận bản mô phỏng. Nó không có nghĩa bên ngoài đã nhận, duyệt hoặc chi tiền.

Các trạng thái minh họa: `DRAFT`, `REVIEW_REQUIRED`, `CONSISTENCY_PASS`, `REVIEWED_SIM`, `MOCK_QUEUED`. Đây là trạng thái riêng của bài, không phải bộ mã FHIR.

## 8. Sản phẩm mẫu: lịch hẹn đổi ngày và bản nháp dùng dữ liệu cũ

### 8.1. Dữ kiện được cung cấp sẵn

Tình huống độc lập này chỉ dùng mã giả và các ảnh chụp đã xác nhận trước. Không chứa người bệnh thật, hồ sơ thật hoặc quyền lợi thật.

| Đối tượng | Dữ kiện của bộ đề |
|---|---|
| Hồ sơ chuẩn | `PER-SIM-041@v3` |
| Ánh xạ đã phê duyệt giả lập | `PER-SIM-009@v1` → `PER-SIM-041@v3`, bằng chứng `MAP-SIM-12@v2` |
| Lịch hẹn | `APP-SIM-60@v1` ngày 14/04/2030 đã hủy; `APP-SIM-60@v2` ngày 15/04/2030 là bản hiện hành |
| Lượt khám | `ENC-SIM-80@v1`, tham chiếu chuẩn `PER-SIM-041@v3`, ngày tiếp nhận 15/04/2030 |
| Chỉ định | `ORD-SIM-90@v1`, liên kết lượt `ENC-SIM-80@v1` |
| Dòng A | `LINE-SIM-A`, sự kiện `EVT-SIM-A@v1`, ngày sử dụng 15/04/2030, nhóm `GRP-SIM-1`, trạng thái hoàn tất giả lập |
| Dòng B | `LINE-SIM-B`, trạng thái hủy đã xác nhận trong `VOID-SIM-B@v2`; bản phí ròng hiện hành bằng 0 |
| Bộ tham chiếu chi trả | `COV-SIM-7@v4`, người thụ hưởng `PER-SIM-041@v3`, bên chi trả `PAY-SIM-2` |
| Ảnh chụp cũ | `BEN-SIM-50@v1`, cùng người và nhóm dịch vụ nhưng chỉ nói về ngày 14/04/2030 |
| Ảnh chụp dùng cho lần so sánh mới | `BEN-SIM-51@v2`, cùng người, `COV-SIM-7@v4`, `PAY-SIM-2`, `GRP-SIM-1`, phạm vi ngày 15/04/2030; bộ đề đánh dấu đủ trường |
| Kết quả liên quan dòng A | `RES-SIM-21@v1` đã được thay thế bởi `RES-SIM-21@v2`; chỉ được đọc liên kết phiên bản, không đọc nội dung kết quả |

Bộ đề cho sẵn phân bổ `ALLOC-SIM-11@v2`, đơn vị là **đơn vị tiền giả lập**, không có giá trị giao dịch:

| Dòng | Phí ròng mô phỏng | Phần người bệnh giả lập | Phần bên chi trả giả lập |
|---|---:|---:|---:|
| A | 600.000 | 180.000 | 420.000 |
| B sau hủy | 0 | 0 | 0 |
| Tổng | 600.000 | 180.000 | 420.000 |

Sổ mô phỏng cho sẵn ba sự kiện: thu phần A từ người bệnh `+180.000`, thu phần B trước hủy `+200.000`, và sự kiện hoàn giả lập `REFUND-SIM-08@v1` cho B `-200.000`. Ròng sổ của người bệnh là `180.000 + 200.000 - 200.000 = 180.000`. Bên chi trả chưa có sự kiện thu giả lập; `420.000` chỉ là phần được gán trong ảnh chụp phân bổ. Người học không tạo hoặc thực hiện sự kiện thu/hoàn nào.

### 8.2. Bản nháp cũ và những sai lệch quan sát được

Bản nháp `PACK-SIM-71@v1` dùng tham chiếu cũ mà chưa viện dẫn ánh xạ, chọn ngày hẹn cũ làm ngày dịch vụ, dùng ảnh chụp quyền lợi ngày 14/04, giữ liên kết kết quả v1 và vẫn ghi dòng B với phí cũ `200.000`.

| Quan sát ở bản nháp v1 | Đối chiếu với dữ kiện | Kết quả ghi vào hàng đợi rà soát |
|---|---|---|
| Dùng `PER-SIM-009@v1`, không có `MAP-SIM-12@v2` | Bộ liên kết đã cấp chỉ rõ tham chiếu chuẩn và bằng chứng ánh xạ | `REFERENCE_LINEAGE_MISSING` |
| Dòng A ghi ngày 14/04/2030 từ lịch cũ | `EVT-SIM-A@v1` cho ngày 15/04/2030 | `SERVICE_DATE_SOURCE_MISMATCH` |
| Dùng `BEN-SIM-50@v1` | Ảnh chụp này chỉ mô tả ngày 14/04, không khớp ngày của sự kiện A | `SNAPSHOT_SCOPE_MISMATCH` |
| Viện dẫn `RES-SIM-21@v1` như bản hiện hành | Bộ đề đã cung cấp liên kết thay thế sang v2 | `RESULT_VERSION_SUPERSEDED` |
| Dòng B còn phí `200.000` | `VOID-SIM-B@v2` và phân bổ v2 cho phí ròng 0 | `VOIDED_LINE_SNAPSHOT_MISMATCH` |

Không lỗi nào trong bảng là kết luận về danh tính thật hoặc quyền được chi trả thật. Chúng chỉ chỉ ra quan hệ không nhất quán giữa các bản ghi giả lập. Bản nháp v1 ở `REVIEW_REQUIRED`, chưa được đặt vào hàng đợi gửi giả lập.

### 8.3. Bản thay thế do bộ đề cung cấp

Sau lượt rà soát mô phỏng, bộ đề cấp `PACK-SIM-71@v2` với các thay đổi đã được ghi nhận:

- Viện dẫn tham chiếu chuẩn và giữ `MAP-SIM-12@v2` trong dấu vết, không xóa mã cũ khỏi lịch sử.
- Dòng A dùng ngày 15/04/2030 từ `EVT-SIM-A@v1`, không sửa ngày của lịch hẹn cũ.
- Liên kết `BEN-SIM-51@v2` với đúng người, bộ tham chiếu chi trả, nhóm dịch vụ và ngày của dòng A.
- Dùng `RES-SIM-21@v2` là tham chiếu hiện hành; lưu quan hệ thay thế v1 → v2, không ghi đè hoặc hợp thức hóa nội dung kết quả.
- Không đưa B vào tổng của các dòng đang đề nghị; giữ vết loại B, `VOID-SIM-B@v2`, phân bổ ròng 0 và tham chiếu hoàn giả lập đã có.

Lần đối chiếu mới lưu riêng bộ phiên bản của v2 và trả `CONSISTENCY_PASS` khi các phép so sánh đều khớp. Sau dấu duyệt giả lập gắn đúng v2, hệ thống học tập có thể ghi một biên nhận `MOCK_QUEUED` cho v2. Bản v1 vẫn giữ nguyên lịch sử sai lệch và không được đổi thành một bản đã đạt từ trước.

Điểm quan trọng của tình huống là sửa **mối liên kết và phiên bản được viện dẫn** bằng dữ kiện bộ đề cấp. Không sửa ngày dịch vụ để khớp quyền lợi, không chọn ảnh chụp thuận lợi hơn khi chưa có dữ kiện, không tự mở lại dòng hủy và không suy diễn quyền truy cập từ việc gộp hồ sơ.

### 8.4. Sản phẩm đầu ra và tiêu chí nghiệm thu

Sau khi bộ đề cấp bản thay thế, sản phẩm đối chiếu dự kiến của `PACK-SIM-71@v2` gồm bảng dưới đây. Đây là mẫu đầu ra của mô hình học tập, không phải thông điệp nộp cho bên chi trả.

| Thành phần đầu ra | Nội dung phải ghi nhận |
|---|---|
| Phạm vi bản so sánh | `PACK-SIM-71@v2`; bản trước là `PACK-SIM-71@v1`, giữ lịch sử năm sai lệch tại mục 8.2 |
| Bộ liên kết đóng băng | `PER-SIM-041@v3`, ánh xạ `MAP-SIM-12@v2`, lịch hiện hành `APP-SIM-60@v2`, lượt `ENC-SIM-80@v1`, chỉ định `ORD-SIM-90@v1` |
| Kết quả trục tham chiếu | Khớp người của dòng A, lượt và người thụ hưởng; mã cũ vẫn truy vết được qua ánh xạ đã cấp |
| Kết quả trục phạm vi | Khớp `COV-SIM-7@v4`, `PAY-SIM-2`, `GRP-SIM-1` và ngày 15/04/2030 của `BEN-SIM-51@v2`; đủ trường theo bộ đề |
| Kết quả trục ngày | Dòng A dùng 15/04/2030 từ `EVT-SIM-A@v1`; lịch v1 ngày 14/04 chỉ còn trong lịch sử |
| Phiên bản kết quả | Viện dẫn `RES-SIM-21@v2`, giữ quan hệ v1 → v2; không đưa nội dung kết quả vào bản đối chiếu |
| Dòng đang đề nghị | Chỉ `LINE-SIM-A`; theo `ALLOC-SIM-11@v2`, phí ròng 600.000 = phần người bệnh 180.000 + phần bên chi trả 420.000 |
| Vết loại dòng B | `LINE-SIM-B` không thuộc tổng đang đề nghị; `VOID-SIM-B@v2`, phí ròng và hai phần phân bổ đều 0; tham chiếu sự kiện hoàn đã có `REFUND-SIM-08@v1` |
| Đối chiếu sổ mô phỏng | Ròng người bệnh 180.000; thu từ bên chi trả 0 theo các sự kiện đã cấp, không ghi 420.000 là đã thu |
| Kết quả và bước tiếp | `CONSISTENCY_PASS`; chờ dấu duyệt giả lập gắn đúng bản v2 và toàn bộ bộ phiên bản trên |
| Đầu ra hàng đợi có điều kiện | Chỉ sau dấu duyệt phù hợp và kiểm tra bộ phiên bản chưa đổi: một biên nhận `MOCK_QUEUED`, liên kết v2 và bộ phiên bản, `externalSend: NOT_SUPPORTED` |

Khóa chống trùng trong mô hình là cặp **mã bộ đề nghị + bộ phiên bản đóng băng**, gồm cả danh sách dòng và các tham chiếu chứng cứ trong bảng. “Dấu vân tay” ở đây biểu thị bộ liên kết đó, không phải một giá trị băm tự đặt để che mất danh sách chứng cứ. Biên nhận phải dẫn lại đúng khóa; lần lặp cùng khóa trả lại biên nhận cũ.

| Mã kiểm thử | Given — dữ kiện có sẵn | When — thao tác mô phỏng | Then — đầu ra nghiệm thu |
|---|---|---|---|
| AC1 | Bản v1 có năm sai lệch ở mục 8.2 | Hoàn thành lượt so sánh v1 | Lưu đủ năm sai lệch, `REVIEW_REQUIRED`, không có biên nhận gửi giả lập |
| AC2 | Bản v2 và mọi chứng cứ đúng bảng, chưa có dấu duyệt v2 | Hoàn thành lượt so sánh mới | `CONSISTENCY_PASS`, chưa `MOCK_QUEUED`; không sửa lịch sử v1 |
| AC3 | Có dấu duyệt giả lập v2 và bộ phiên bản chưa đổi | Đặt bản v2 vào hàng đợi nội bộ | Đúng một biên nhận gắn v2; tổng 600.000, phân bổ 180.000 và 420.000; không gửi ra ngoài |
| AC4 | Biên nhận AC3 đã tồn tại | Lặp thao tác với cùng khóa | Trả biên nhận cũ, không thêm dòng A hay cộng lại tổng tiền |
| AC5 | Thiếu phạm vi ngày trong ảnh chụp hoặc bộ phiên bản khác bản được duyệt | Kiểm tra trước hàng đợi | Thiếu phạm vi thì `SCOPE_INCOMPLETE`; đổi bộ phiên bản thì quay lại lượt so sánh và chờ duyệt mới; cả hai nhánh đều chưa được xếp hàng |

### 8.5. Vì sao chọn các điểm kiểm soát này?

1. **So sánh từng trục thay vì một nhãn chung:** bản v1 đồng thời lệch ngày, phạm vi và liên kết. Ghi riêng từng kết quả giúp giao đúng nhóm xử lý và kiểm chứng từng chứng cứ khi bộ đề cấp bản thay thế.
2. **Khóa dấu duyệt theo bộ phiên bản:** một bản đã đạt có thể không còn cùng dữ kiện khi đưa vào hàng đợi. Gắn duyệt với cả danh sách dòng và chứng cứ ngăn việc mang dấu duyệt cũ sang bản mới.
3. **Tách tổng đề nghị khỏi sổ thu/hoàn:** loại B khỏi tổng đang đề nghị vẫn phải giữ vết thu cũ và hoàn giả lập. Tách hai loại số liệu giải thích được 600.000 phân bổ trong khi ròng thu người bệnh chỉ là 180.000.
4. **Chỉ lưu tham chiếu tối thiểu:** người đối chiếu cần biết kết quả v1 đã được v2 thay thế, không cần đọc nội dung kết quả. Cách này giữ được chuỗi phiên bản mà không tự mở rộng quyền truy cập sau ánh xạ hồ sơ.

Ngoại lệ cần kiểm chứng thêm: hai bản lịch cùng trỏ tới `EVT-SIM-A@v1` không tạo hai dòng dịch vụ. Phải ghi sai lệch liên kết để rà soát và giữ một sự kiện trong phạm vi so sánh, không tự cộng đôi phần 600.000 hoặc tự chọn lịch thuận lợi hơn. Tương tự, nếu bằng chứng ánh xạ chưa được bộ đề cấp, giữ trạng thái cần rà soát thay vì tự coi hai tham chiếu là một.

## 9. Hàng đợi sai lệch, quyền truy cập và trách nhiệm

### 9.1. Một bản ghi sai lệch cần đủ dấu vết

Bản ghi minh họa dưới đây chỉ là cấu trúc dữ liệu nội bộ để đọc hiểu:

```text
reviewItem: REVIEW-SIM-17
packVersion: PACK-SIM-71@v1
lineRef: LINE-SIM-A
code: SERVICE_DATE_SOURCE_MISMATCH
observed: 2030-04-14
expectedFromFixture: 2030-04-15
evidenceRef: EVT-SIM-A@v1
ownerRole: ROLE-SIM-SERVICE-DATA
state: OPEN
externalSend: NOT_SUPPORTED
```

Các trường `observed` và `expectedFromFixture` phải tách bạch. Ghi “ngày sai” mà không chỉ ra nguồn/phiên bản làm người xử lý khó hiểu sự khác biệt. Với lỗi tham chiếu, chỉ ghi mã giả và phiên bản cần thiết; không đính kèm bản sao toàn bộ hồ sơ.

Một sai lệch chỉ đóng khi bộ đề cung cấp bằng chứng giải quyết và lần so sánh mới ghi nhận được mối liên kết nhất quán. Không đóng chỉ vì có người nhấn nút, cũng không dùng bình luận tự do để thay thế phiên bản chứng cứ.

### 9.2. Phân vai trong mô hình học tập

| Vai trò giả lập | Được xem hoặc ghi trong phạm vi bài | Không được làm |
|---|---|---|
| Người chuẩn bị bản đối chiếu | Xem các tham chiếu mờ và ảnh chụp được giao; ghi sai lệch | Xác minh người thật, tự gộp hồ sơ, quyết định quyền lợi |
| Nhóm quản lý liên kết dữ liệu | Xem mã ánh xạ và lịch sử phiên bản giả lập liên quan | Suy đoán ánh xạ từ dữ liệu cá nhân; sửa lịch sử để che chênh lệch |
| Nhóm dữ liệu dịch vụ | Xem nguồn ngày, trạng thái thực hiện/hủy giả lập | Đổi ngày để làm khớp ảnh chụp quyền lợi |
| Nhóm đối chiếu phân bổ | Xem ảnh chụp phân bổ và sự kiện sổ giả lập cần thiết | Tạo thu/hoàn tiền hoặc chuyển khoản chịu phí thật |
| Người duyệt giả lập | Xem kết quả đối chiếu và đúng bộ phiên bản thuộc phạm vi | Duyệt bản mới bằng dấu duyệt của bản cũ |
| Bộ xử lý hàng đợi giả lập | Ghi biên nhận cho bản đã đạt điều kiện nội bộ | Có thông tin đăng nhập, đầu nhận hoặc khả năng gửi ra bên ngoài |

Quyền xem liên kết kết quả không đồng nghĩa quyền xem nội dung kết quả. Quyền rà soát phân bổ cũng không đòi hỏi quyền xem toàn bộ hồ sơ. Nhật ký cần ghi mã vai trò/người dùng giả lập, hành động, bản trước/bản sau, lý do và chứng cứ; không ghi dữ liệu nhận diện thật.

## 10. Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hệ quả trong mô hình | Cách biểu diễn đúng |
|---|---|---|
| Cùng nhãn hiển thị là cùng tham chiếu | Liên kết nhầm hồ sơ hoặc bộ chi trả | Dùng tham chiếu mờ và ánh xạ đã được bộ đề xác nhận |
| Ảnh chụp quyền lợi có bản ghi là đủ | Bỏ sót khác ngày, nhóm dịch vụ hoặc phiên bản | Ghi kết quả riêng cho từng chiều so sánh |
| Ngày lập đề nghị là ngày sử dụng | Che lấp thay đổi lịch và sự kiện thực hiện | Giữ nguồn ngày của từng trường, đối chiếu ngày ở cấp dòng |
| Thiếu dữ kiện được xem là không được hưởng | Biến vấn đề chất lượng dữ liệu thành quyết định chi trả | Dùng trạng thái chờ rà soát phạm vi, không kết luận quyền lợi |
| Đã thu tiền thì giữ dòng hủy trong đề nghị | Số thu và trạng thái dịch vụ bị trộn lẫn | Đọc riêng ảnh chụp phí ròng, dòng hủy và sự kiện hoàn giả lập |
| Kết quả sửa phiên bản làm dịch vụ tự đổi ngày | Trộn thời điểm chỉnh kết quả với thời điểm sử dụng | Giữ ngày dịch vụ từ nguồn đã cho và lưu riêng chuỗi phiên bản kết quả |
| Gộp hồ sơ kéo theo tự mở rộng quyền xem | Vượt phạm vi dữ liệu cần cho phép so sánh | Giữ kiểm soát truy cập tách khỏi ánh xạ tham chiếu |
| Biên nhận hàng đợi nghĩa là được thanh toán | Báo sai tiến trình và trách nhiệm của các bên | Chỉ diễn giải `MOCK_QUEUED` là đã ghi bản mô phỏng nội bộ |

Một bộ đối chiếu có chất lượng phải giải thích được **đã so sánh gì, trên phiên bản nào, lệch ở đâu và ai đang giữ bước tiếp theo**. Một nhãn “hợp lệ” chung chung không thay được các thông tin đó.

## 11. Bài thực hành

Bốn bài dưới đây là **bốn bộ dữ kiện độc lập**, đều chỉ dùng mã mờ và ảnh chụp giả lập đã được cấp trong đề. Mỗi bài nêu lại đủ dữ kiện cần thiết; không mang trạng thái hay cộng tiền giữa các bài. Chỉ lập bảng, tính số học hoặc viết tiêu chí nghiệm thu, không gọi hệ thống ngoài.

### Bài 1. Chọn đúng tham chiếu để so sánh

Đầu vào: dòng A thuộc `PER-SIM-041@v3`; bộ `COV-SIM-7@v4` có người thụ hưởng `PER-SIM-041@v3`, người đăng ký là `PER-SIM-009@v1`, bên chi trả `PAY-SIM-2`. Ảnh chụp `BEN-SIM-51@v2` ghi người thụ hưởng chuẩn, đúng bộ chi trả và đúng bên chi trả. Bản đối chiếu lại dùng trường người đăng ký để so với người của dòng A. Bộ đề có sẵn `MAP-SIM-12@v2` ánh xạ mã cũ sang mã chuẩn.

Yêu cầu đầu ra: bảng ba dòng chỉ rõ (1) trường người cần so sánh, (2) kết luận về cặp bộ chi trả/bên chi trả, (3) vai trò của ánh xạ khi viện dẫn mã cũ. Giải thích vì sao chưa thể kết luận toàn bộ bản đề nghị đạt chỉ từ những dữ kiện này.

### Bài 2. Ngày có và không có bối cảnh múi giờ

Đầu vào độc lập gồm ba trường hợp:

| Trường hợp | Dữ kiện nguồn đã cấp | Ngày bản nháp đang ghi |
|---|---|---|
| A | Sự kiện `2030-04-14T17:30:00Z`; bộ đề quy định ngày theo `+07:00` | `2030-04-14` |
| B | Sự kiện chỉ có ngày `2030-04-15`, không có thời điểm | `2030-04-15` |
| C | Sự kiện `2030-04-14T17:30:00Z`; bộ đề không cho quy ước múi giờ để rút ra ngày dịch vụ | `2030-04-14` |

Yêu cầu đầu ra: bảng ba dòng nêu ngày so sánh nếu xác định được, kết quả kiểm tra ngày và chứng cứ/bối cảnh phải giữ. Không sửa dữ liệu nguồn; với trường hợp thiếu dữ kiện, chọn trạng thái rà soát thích hợp thay vì đoán ngày.

### Bài 3. Phân bổ không phải tiền đã nhận

Đầu vào: `ALLOC-SIM-11@v2` gán dòng A phí ròng 600.000, người bệnh 180.000, bên chi trả 420.000. Dòng B có `VOID-SIM-B@v2`, phí ròng và hai phần phân bổ đều 0. Sổ giả lập ghi người bệnh nộp A `+180.000`, nộp B trước hủy `+200.000`, sự kiện hoàn B `REFUND-SIM-08@v1` là `-200.000`; không có sự kiện thu từ bên chi trả. Đơn vị tiền giả lập, không có giá trị giao dịch.

Yêu cầu đầu ra: một bảng gồm tổng phí ròng của dòng đang đề nghị, phần mỗi bên, ròng sổ người bệnh, thu bên chi trả đã ghi nhận và vết cần giữ cho B. Viết một câu sửa phát biểu sai: “Bên chi trả đã trả 420.000 nên tổng đã thu là 600.000”. Không đề xuất thu/hoàn tiền mới.

### Bài 4. Duyệt đúng phiên bản và thao tác lặp

Đầu vào: `PACK-SIM-71@v2` chỉ gồm dòng A, đã có kết quả so sánh khớp với `BEN-SIM-51@v2`, `RES-SIM-21@v2` và bộ phiên bản đóng băng. Chỉ có dấu duyệt cũ gắn `PACK-SIM-71@v1`. Hai yêu cầu đặt v2 vào hàng đợi giả lập nội bộ đến cùng khóa. Ở nhánh riêng tiếp theo, bộ đề cấp dấu duyệt đúng v2 và bộ phiên bản vẫn nguyên; hai yêu cầu cùng khóa lại đến. Không có đầu nhận ngoài.

Yêu cầu đầu ra: viết bốn tiêu chí Given–When–Then kiểm tra dấu duyệt cũ, lần xếp hàng đầu sau duyệt v2, lần lặp cùng khóa và trường hợp chứng cứ khác bộ đã duyệt. Nêu số biên nhận mới cho mỗi nhánh, không dùng dấu duyệt để quyết định chi trả.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng đối chiếu phù hợp:

| Điểm cần kiểm | Kết quả và lý do |
|---|---|
| Trường người cần so sánh | Dùng người thụ hưởng `PER-SIM-041@v3`, khớp người của dòng A; không thay trường này bằng người đăng ký dù có ánh xạ |
| Bộ chi trả và bên chi trả | Đúng cặp `COV-SIM-7@v4` và `PAY-SIM-2` theo ảnh chụp đã cho; nhãn hiển thị không thay thế hai tham chiếu này |
| Viện dẫn mã cũ | Chỉ giải thích liên kết qua `MAP-SIM-12@v2`, giữ cả mã cũ và mã chuẩn trong vết; không tự gộp hồ sơ hay đổi vai trò của trường |

Chưa đủ kết luận toàn bộ bản đạt vì đề chưa cho ngày dịch vụ, phạm vi ngày/nhóm dịch vụ và trạng thái dòng để kiểm tra các trục còn lại. Khớp tham chiếu không thay cho các phép so sánh đó.

**Bài 2.** Kết quả theo đúng bối cảnh bộ đề:

| Trường hợp | Ngày/kết quả | Chứng cứ và giải thích |
|---|---|---|
| A | Ngày so sánh `2030-04-15`; bản nháp lệch, `SERVICE_DATE_SOURCE_MISMATCH` | Giữ thời điểm gốc và quy ước `+07:00`: đó là `2030-04-15T00:30:00+07:00`, không lấy phần ngày UTC |
| B | Ngày so sánh `2030-04-15`; khớp ở trục ngày | Giữ giá trị chỉ-ngày, không tự thêm giờ hoặc chuyển múi giờ vì nguồn không có thời điểm |
| C | Chưa xác định ngày theo quy ước dịch vụ; `DATE_CONTEXT_INCOMPLETE` | Giữ thời điểm UTC nhưng yêu cầu bộ đề cung cấp bối cảnh ngày; không mặc định múi giờ của thiết bị hoặc chọn ngày đã ghi ở bản nháp |

Các kết quả trên chỉ xét trục ngày. Không trường hợp nào tự chứng minh tham chiếu hay ảnh chụp quyền lợi đã khớp.

**Bài 3.** Bảng số học từ ảnh chụp và sổ đã cấp:

| Đại lượng | Giá trị/kết luận |
|---|---|
| Tổng phí ròng đang đề nghị | 600.000 của A, không cộng B đã hủy |
| Phân bổ người bệnh | 180.000 |
| Phân bổ bên chi trả | 420.000; tổng hai phần là 600.000 |
| Ròng sổ người bệnh | 180.000 + 200.000 − 200.000 = 180.000 |
| Thu từ bên chi trả | 0 trong bộ sự kiện đã cấp, không phải 420.000 |
| Vết B | Giữ `VOID-SIM-B@v2`, phân bổ ròng 0, sự kiện thu trước hủy và `REFUND-SIM-08@v1`; B không thuộc tổng đang đề nghị |

Câu sửa: “420.000 là phần bên chi trả được gán trong ảnh chụp mô phỏng; bộ sổ chỉ ghi nhận ròng 180.000 từ người bệnh và chưa có thu từ bên chi trả.” Chênh lệch loại số liệu không cho phép tạo giao dịch hoặc tự chuyển phần chịu phí.

**Bài 4.** Bốn tiêu chí có thể viết:

| Given | When | Then |
|---|---|---|
| V2 đã so sánh khớp nhưng chỉ có dấu duyệt v1 | Hai yêu cầu cùng khóa đến | V2 chờ duyệt đúng bản, 0 biên nhận mới; dấu duyệt v1 không áp dụng cho v2 |
| Có dấu duyệt đúng v2, bộ phiên bản chưa đổi, chưa có biên nhận cùng khóa | Yêu cầu đầu đến hàng đợi nội bộ | Ghi 1 biên nhận gắn đúng v2 và bộ phiên bản, không có gửi ngoài |
| Đã có biên nhận của dòng trên | Yêu cầu lặp cùng khóa đến | Trả lại biên nhận đã có, 0 biên nhận mới; cả nhánh sau duyệt vẫn chỉ có 1 biên nhận |
| Có dấu duyệt nhưng chứng cứ không còn cùng bộ đã duyệt | Kiểm tra trước xếp hàng | Quay lại so sánh và chờ duyệt bộ mới, 0 biên nhận mới cho yêu cầu này |

Lưu dấu vết cả lần bị chặn lẫn lần được ghi nhận để giải thích tiến trình. Chặn trùng không thay thế kiểm tra duyệt, và biên nhận không phải quyết định thanh toán.

</details>

## 12. Câu hỏi tự kiểm tra

1. Vì sao một lịch hẹn đang hiện hành vẫn không chứng minh người bệnh đã sử dụng dịch vụ?
2. Ảnh chụp được tạo sau ngày dịch vụ có nhất thiết sai không? Cần phân biệt những thời gian nào?
3. Trạng thái kỹ thuật “đã xử lý xong” của ảnh chụp có cho phép bỏ qua kiểm tra phạm vi nhóm dịch vụ không? Vì sao?
4. Khi kết quả v1 được v2 thay thế, những liên kết nào cần giữ và ngày dịch vụ có tự đổi không?
5. Vì sao quyền xem tham chiếu phiên bản kết quả không đồng nghĩa quyền xem nội dung kết quả?
6. `SCOPE_INCOMPLETE` khác kết luận “không được hưởng” ở điểm nào, và ai giữ bước tiếp theo trong mô hình?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lịch hẹn là kế hoạch, có thể dời, hủy hoặc chưa phát sinh thực hiện. Ngày dịch vụ trong bài lấy từ sự kiện thực hiện đã cấp và phải gắn đúng dòng, không suy từ trạng thái lịch.
2. Không nhất thiết sai: thời điểm tạo ảnh chụp khác phạm vi ngày mà ảnh chụp mô tả và khác ngày dịch vụ cần so sánh. Cần đọc cả ba cùng phiên bản đã được bộ đề chỉ định; không tự đặt thời hạn hiệu lực từ ngày tạo.
3. Không. Trạng thái xử lý chỉ nói về tiến trình tạo dữ liệu; ảnh chụp vẫn có thể thiếu nhóm dịch vụ, lệch người hoặc khác ngày. Phải so sánh từng chiều và ghi rõ thiếu/khớp/lệch.
4. Giữ liên kết v1 → v2, tham chiếu hiện hành, bản đề nghị dùng phiên bản nào và vết thay đổi. Ngày dịch vụ không tự đổi vì ngày chỉnh kết quả là một loại thời gian khác; bản đối chiếu chịu ảnh hưởng phải được kiểm tra lại theo bộ phiên bản mới.
5. Kiểm tra chuỗi phiên bản chỉ cần mã và quan hệ thay thế. Nội dung kết quả có phạm vi truy cập riêng, không cần cho phép so sánh liên kết; mở rộng quyền sẽ vượt dữ liệu tối thiểu cần thiết.
6. `SCOPE_INCOMPLETE` chỉ nói bộ đề thiếu trường để so sánh, không kết luận quyền lợi hay trách nhiệm chi trả. Nhóm phụ trách dữ liệu giả lập được gán bản ghi rà soát phải cung cấp ảnh chụp/bối cảnh còn thiếu; bản đối chiếu chờ dữ kiện và lần so sánh mới.

</details>

## 13. Checklist nghiệm thu

- [ ] Tách được tham chiếu hồ sơ, lịch hẹn, lượt khám, chỉ định, sự kiện thực hiện và kết quả; không dùng một mã thay mọi đối tượng.
- [ ] Mọi tham chiếu cũ viện dẫn ánh xạ đã được bộ đề xác nhận, còn giữ mã cũ, mã chuẩn và phiên bản chứng cứ.
- [ ] So sánh người thụ hưởng, bộ chi trả và bên chi trả theo đúng vai trò; không dựa vào nhãn hiển thị hoặc dữ liệu nhận diện thật.
- [ ] Ghi kết quả từng chiều phạm vi ảnh chụp; thiếu trường tạo bản rà soát, không bị diễn giải thành từ chối quyền lợi.
- [ ] Ngày dịch vụ có nguồn sự kiện cấp dòng; thời điểm có quy ước múi giờ, giá trị chỉ-ngày không bị tự chuyển đổi.
- [ ] Tổng đang đề nghị loại dòng hủy theo chứng cứ hiện hành; vết thu/hoàn đã cấp vẫn còn, không tạo giao dịch mới.
- [ ] Tổng hai phần phân bổ khớp phí ròng mô phỏng; số đã thu được báo riêng và không suy ra từ phần bên chi trả.
- [ ] Kết quả bị thay thế còn chuỗi phiên bản; bản hiện hành được viện dẫn mà không sao chép nội dung ngoài quyền xem.
- [ ] Dấu duyệt gắn đúng bản đề nghị, danh sách dòng và toàn bộ bộ phiên bản; thay đổi liên quan làm quay lại so sánh và chờ duyệt mới.
- [ ] Thử lặp cùng khóa trả cùng biên nhận; hai lịch cùng sự kiện không nhân đôi dòng hoặc tổng tiền.
- [ ] Sai lệch có giá trị quan sát, chứng cứ có phiên bản, vai trò phụ trách và trạng thái; bản cũ vẫn truy vết được sau lần so sánh mới.
- [ ] Mô hình chỉ dùng dữ liệu giả lập, không có đầu nhận hay thông tin đăng nhập ngoài; `MOCK_QUEUED` không bị báo là đã được duyệt chi trả hoặc đã thu tiền.

## 14. Tài liệu tham khảo và giới hạn áp dụng

Các tài liệu dưới đây được dùng để phân biệt khái niệm dữ liệu. Bài cố định tham chiếu ở **HL7 FHIR R4, phiên bản 4.0.1**, không coi đây là hướng dẫn nộp hồ sơ tại Việt Nam hoặc tiêu chuẩn bắt buộc cho mọi cơ sở.

- [HL7 FHIR R4: Claim](https://hl7.org/fhir/R4/claim.html) mô tả nguồn dữ liệu đề nghị liên quan dịch vụ/sản phẩm, đồng thời phân biệt Claim với các nguồn hỏi và trả lời thông tin quyền lợi. Điều này giúp tránh coi một đề nghị là một kết quả duyệt chi trả.
- [HL7 FHIR R4: Coverage](https://hl7.org/fhir/R4/coverage.html) tách các vai trò như người thụ hưởng, người đăng ký, bên chi trả và có trường khoảng thời gian. Đây là ví dụ cho việc cần hiểu đúng vai trò của từng tham chiếu thay vì gom tất cả vào một “mã bảo hiểm”.
- [HL7 FHIR R4: CoverageEligibilityResponse](https://hl7.org/fhir/R4/coverageeligibilityresponse.html) phân biệt thông tin phản hồi quyền lợi với phản hồi xét duyệt một bộ Claim; cấu trúc có thông tin ngày/phạm vi dịch vụ và thời điểm tạo. Nguồn này hỗ trợ phân biệt các chiều dữ liệu, không phải căn cứ suy ra cam kết thanh toán.

Tên trạng thái, mã sai lệch, quy ước ngày, phạm vi ảnh chụp, phân bổ và hàng đợi trong bài đều do tình huống giả lập định nghĩa. Không sử dụng các ví dụ này để xác minh danh tính, tra cứu quyền lợi, xử lý hồ sơ thật, ra quyết định chi trả hoặc thực hiện giao dịch.
