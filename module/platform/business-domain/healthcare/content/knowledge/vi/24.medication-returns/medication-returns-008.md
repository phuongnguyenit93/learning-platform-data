# Xử lý trả một phần sau khi khoản bảo hiểm đã được gửi đề nghị thanh toán

> **Trọng tâm bài học:** Phân tích một khoản giảm một phần sau khi đề nghị thanh toán đã gửi bằng cách liên kết dòng gốc, điều chỉnh, phản hồi và phân bổ tiền. **Nguyên tắc cốt lõi:** Giữ bất biến ảnh chụp đã gửi, tạo thay đổi có tham chiếu và đối chiếu riêng nghĩa vụ của từng bên; một phản hồi chấp nhận không chứng minh tiền đã được nhận.

## Mục tiêu học tập

- Phân biệt dòng viện phí, phiên bản đề nghị, phản hồi xử lý và bản ghi phân bổ tiền trong cùng một ca giả lập.
- Tính giá trị sau giảm, chênh lệch đề nghị, phần người bệnh được hoàn và khoản còn phải thu theo bộ giả định được cấp.
- Thiết kế chuỗi tham chiếu bảo toàn bản đã gửi và tách trạng thái phê duyệt nội bộ, xác nhận phân bổ, ghi nhận tiền, đóng ca.
- Kiểm chứng phản hồi cũ, tiền đến theo bản cũ và yêu cầu lặp mà không ghi đè phiên bản hiện hành hoặc áp dụng giảm hai lần.
- Xây dựng tiêu chí nghiệm thu cho yêu cầu chồng phạm vi và chênh lệch chưa xác định bên chịu, kèm vai trò duyệt và dấu vết cần giữ.

## 1. Phạm vi của bài học

Trong chương **Hoàn trả thuốc**, bài này phân tích một vấn đề hành chính: một dòng viện phí cần giảm một phần, nhưng phiên bản đề nghị thanh toán bảo hiểm chứa dòng đó đã được gửi đi. Nếu chỉ sửa số tiền trên màn hình viện phí, cơ sở có thể giữ hai con số khác nhau mà không nhận ra: số đang yêu cầu đơn vị chi trả xử lý và số hiện tại trên sổ theo dõi nội bộ.

Trọng tâm là giữ liên kết giữa **dòng gốc, phần điều chỉnh, phiên bản đề nghị, phản hồi và phân bổ tiền**. Người phân tích cần chỉ ra được phần người bệnh chịu, phần đề nghị đơn vị chi trả chịu, phần đã được xác nhận, phần đã thu và các khoản còn chờ đối chiếu.

> **Giới hạn học tập:** Toàn bộ mã, tổ chức chi trả, tỷ lệ, trạng thái, khoản thu và khoản hoàn trong bài đều giả lập. “Trả một phần” chỉ là giảm một phần giá trị của dòng hạch toán đã được phê duyệt trong tình huống học tập. Bài không hướng dẫn tiếp nhận hay xử lý thuốc vật lý, không đánh giá thuốc, không hướng dẫn chẩn đoán hoặc điều trị, không xác định quyền lợi bảo hiểm thực tế và không thực hiện giao dịch tiền hay liên hệ đơn vị nào.

Kiến thức BA cơ bản được giả định đã có trong BUSINESS_ANALYSIS. Các vấn đề xuyên suốt bài gồm:

- Vì sao phiên bản đã gửi phải được giữ nguyên và điều chỉnh phải có tham chiếu.
- Cách tách phê duyệt nội bộ, trạng thái đề nghị, phản hồi xử lý và tiền đã phân bổ.
- Cách tính phần giảm mà không hoàn nhầm cả phần đang đề nghị bảo hiểm chi trả cho người bệnh.
- Cách xử lý phản hồi cũ, tiền đến muộn, yêu cầu lặp và nhiều yêu cầu cùng nhắm vào một dòng.

Các quy tắc trạng thái và phân bổ dưới đây là **thiết kế giả lập cho bài học**, không phải quy trình áp dụng chung cho mọi cơ sở hoặc mọi hợp đồng.

## 2. Nhận diện đúng đối tượng cần điều chỉnh

Một nghiệp vụ trả một phần có thể hiển thị trong màn hình hồ sơ người bệnh, nhưng đối tượng bị giảm không phải toàn bộ hồ sơ hay toàn bộ lượt khám.

| Đối tượng | Vai trò trong tình huống | Không được suy diễn tự động |
|---|---|---|
| Hồ sơ người bệnh `NB-GD-008` | Định danh người có các chứng từ liên quan | Giảm viện phí không xóa hoặc gộp hồ sơ người bệnh |
| Lịch hẹn `LH-GD-008` | Bối cảnh đặt lịch ban đầu | Điều chỉnh tài chính không đồng nghĩa hủy lịch hẹn |
| Lượt khám `LK-GD-008` | Liên kết các phát sinh trong một lượt | Trả một phần không tự đóng lại hay hủy lượt khám |
| Chỉ định `CD-GD-008` | Tham chiếu nguồn nghiệp vụ của dòng hạch toán | Không sửa nội dung chuyên môn để làm khớp số tiền |
| Kết quả `KQ-GD-008`, nếu có | Một đối tượng riêng với lịch sử phiên bản riêng | Điều chỉnh viện phí không thu hồi hoặc sửa kết quả |
| Dòng viện phí `VP-GD-008/L01` | Đơn vị xác định giá trị trước và sau giảm | Không được thay thế bằng tổng tiền toàn lượt |
| Hồ sơ điều chỉnh `DC-GD-008` | Ghi nhận phần giảm và quyết định phê duyệt | Không phải bằng chứng đơn vị chi trả đã chấp nhận |
| Đề nghị thanh toán `DN-GD-008/v1` | Ảnh chụp dữ liệu đã gửi | Không được sửa ngầm thành số hiện tại |
| Phản hồi `PH-GD-008/…` | Kết quả xử lý của đúng thông điệp/phiên bản | Không phải bằng chứng tiền đã vào |
| Bản ghi phân bổ tiền `PB-GD-008/…` | Phần tiền giả lập được gắn với nghĩa vụ cụ thể | Không phải một đề nghị mới hoặc một kết quả chuyên môn |

Việc điều chỉnh phải tìm được đúng **mã dòng gốc**, không chỉ đúng người bệnh. Hai lượt khác nhau của cùng một người có thể có các dòng cùng mã danh mục và cùng số tiền. Dùng tên người hoặc mã danh mục làm khóa điều chỉnh dễ dẫn đến giảm nhầm lượt.

Nếu hồ sơ người bệnh đã được gộp trước đó trong một tình huống khác, cần tra cứu qua ánh xạ định danh được phê duyệt và giữ nguyên định danh lịch sử trên ảnh chụp đã gửi. Không tự thực hiện thêm việc gộp hồ sơ trong luồng điều chỉnh viện phí này.

## 3. Bốn câu hỏi phải được trả lời riêng

### 3.1. Phần giảm đã được chấp thuận nội bộ chưa?

Yêu cầu do nhân viên lập chưa tạo thành quyền giảm số tiền đã ghi nhận. Hồ sơ cần có lý do hành chính, dòng nguồn, lượng hạch toán đề nghị giảm, giá trị dự kiến, người lập và người duyệt. Việc đủ điều kiện giảm trong tình huống này được coi là một đầu vào hành chính đã có thẩm quyền xác nhận, không phải đánh giá về thuốc.

### 3.2. Bản đề nghị nào đã được phía nhận biết đến?

Cần phân biệt tối thiểu:

- **Đã tạo:** có dữ liệu nội bộ, chưa có bằng chứng gửi.
- **Đã gửi:** đã có lần truyền mang mã thông điệp và ảnh chụp cụ thể.
- **Đã nhận về mặt truyền tin:** có xác nhận nhận thông điệp, chưa kết luận số tiền được chấp nhận.
- **Đã có phản hồi nghiệp vụ:** biết kết quả xử lý gắn với một yêu cầu cụ thể.
- **Chưa rõ kết quả:** mất phản hồi hoặc thông tin mâu thuẫn, cần theo dõi riêng.

Không có phản hồi không có nghĩa là đề nghị chưa được nhận. Gửi lại tùy ý trong trạng thái chưa rõ có thể làm phát sinh hai yêu cầu độc lập nếu không có cơ chế nhận diện lặp đã thống nhất trong mô hình.

### 3.3. Ai chịu bao nhiêu theo dữ kiện hiện tại?

Trước khi có phản hồi cho điều chỉnh, cơ sở có thể có một **phân bổ dự kiến nội bộ**. Cần gắn nhãn này rõ ràng, không trình bày như nghĩa vụ cuối cùng của đơn vị chi trả. Phản hồi cho bản cũ cũng không xác nhận phân bổ của bản mới.

Phần đơn vị chi trả giảm không tự chuyển thành khoản người bệnh phải trả. Một khoảng chênh chưa xác định cần được theo dõi và phê duyệt cách xử lý riêng.

### 3.4. Đã thu hoặc hoàn bao nhiêu?

Số tiền đề nghị, số được phản hồi chấp nhận và số tiền đã được phân bổ là ba loại dữ liệu khác nhau. Cách phân biệt này cũng hiện diện ở mức khái niệm trong tài liệu HL7 FHIR: [Claim mô tả yêu cầu tài chính](https://hl7.org/fhir/R4/claim.html), còn [ClaimResponse mô tả phản hồi xử lý](https://hl7.org/fhir/R4/claimresponse.html). Đây chỉ là tham khảo mô hình dữ liệu; không suy ra rằng luồng giả lập của bài đã đáp ứng một cấu hình tích hợp FHIR cụ thể.

## 4. Quy tắc nền: giữ bản đã gửi và bổ sung chuỗi điều chỉnh

Giả sử `DN-GD-008/v1` đã gửi yêu cầu đơn vị chi trả giả lập `DVCT-GD-A` thanh toán 700.000 đồng. Sau đó cơ sở xác định giá trị đề nghị phù hợp sau giảm chỉ còn 490.000 đồng.

Hệ thống cần đồng thời trả lời được:

1. Đã gửi gì ở `v1`: 700.000 đồng.
2. Vì sao phát sinh thay đổi: hồ sơ `DC-GD-008` được duyệt giảm một phần dòng `L01`.
3. Số hiện tại được nội bộ đề xuất: 490.000 đồng.
4. Chênh lệch đề nghị: `490.000 − 700.000 = −210.000 đồng`.
5. Thông điệp điều chỉnh nào đã gửi và phản hồi nào xác nhận nó.
6. Có khoản tiền nào đến theo bản cũ và đã phân bổ ra sao.

Không ghi đè nội dung `v1` thành 490.000 đồng rồi tiếp tục dùng bằng chứng gửi của `v1`. Khi đó lịch sử sẽ mô tả sai nội dung mà phía nhận từng biết.

Có thể biểu diễn chuỗi giả lập như sau:

```mermaid
flowchart LR
    A["VP-GD-008/L01: dòng gốc"] --> B["DN-GD-008/v1: đã gửi 700.000"]
    A --> C["DC-GD-008: duyệt giảm một phần"]
    B --> D["Thông điệp điều chỉnh: chênh -210.000"]
    C --> D
    D --> E["Ảnh chụp nội bộ v2: đề nghị còn 490.000"]
    D --> F["Phản hồi cho đúng thông điệp điều chỉnh"]
    F --> G["Phân bổ nghĩa vụ đã xác nhận"]
    G --> H["Đối chiếu các bản ghi tiền giả lập"]
```

`v2` trong sơ đồ là ảnh chụp nội bộ của giá trị sau điều chỉnh. Trong nhánh chính, thông điệp gửi đi là **chênh lệch −210.000 đồng**, không phải thêm một yêu cầu độc lập 490.000 đồng. Hai con số phục vụ hai cách nhìn, không được cộng thành hai nghĩa vụ.

### Hai mô hình trao đổi cần phân biệt

| Mô hình giả lập | Ý nghĩa của thông điệp sau | Kiểm soát quan trọng |
|---|---|---|
| Điều chỉnh chênh lệch | Yêu cầu giảm 210.000 đồng so với đề nghị gốc | Có tham chiếu bản gốc, dòng gốc và phạm vi chênh lệch; không gửi thêm 490.000 đồng như một yêu cầu mới độc lập |
| Hủy rồi thay thế | Yêu cầu xử lý hủy bản cũ và sau đó dùng bản thay thế 490.000 đồng theo điều kiện đã thống nhất | Giữ kết quả hủy và liên kết thay thế; không coi thao tác bấm hủy nội bộ là xác nhận bản cũ đã hết hiệu lực |

Bài dùng mô hình điều chỉnh chênh lệch. Mô hình còn lại chỉ để nhận diện một khả năng thiết kế, không phải hướng dẫn thao tác lên cổng bảo hiểm nào. Nếu chưa xác định được mô hình trao đổi được hỗ trợ, trạng thái phù hợp là **chờ xác định cách điều chỉnh**, không tự chọn một cách rồi gửi thử.

## 5. Dữ kiện của tình huống xuyên suốt

Tất cả số tiền là đồng giả lập, không gồm thuế, phí bổ sung, trần quyền lợi hay chiết khấu. Đây là giả định riêng để nhìn rõ quan hệ giữa giảm dòng viện phí và phiên bản đề nghị.

| Dữ kiện | Giá trị giả lập |
|---|---:|
| Dòng viện phí | `VP-GD-008/L01`, mã danh mục hành chính `DM-GD-A` |
| Lượng hạch toán gốc | 10 đơn vị hạch toán |
| Giá trị mỗi đơn vị hạch toán | 100.000 |
| Tổng giá trị gốc | 1.000.000 |
| Phần người bệnh theo phân bổ ban đầu | 300.000 |
| Phần đề nghị `DVCT-GD-A` chịu | 700.000 |
| Khoản người bệnh đã được ghi nhận thu trong sổ mô phỏng | 300.000 |
| Khoản từ `DVCT-GD-A` đã phân bổ lúc mở yêu cầu | 0 |
| Phiên bản đề nghị đã gửi | `DN-GD-008/v1`, dòng đề nghị `CL01`, 700.000 |
| Phần được đề nghị giảm | 3 đơn vị hạch toán, tương đương 300.000 |
| Phần còn lại sau giảm | 7 đơn vị hạch toán, tương đương 700.000 |
| Quy tắc giả lập của ca | Giữ phân bổ 30% người bệnh, 70% đơn vị chi trả trên phần còn lại, khi được xác nhận |

“Đơn vị hạch toán” chỉ là đơn vị tính của dữ liệu tài chính giả lập. Nó không biểu thị viên thuốc, liều dùng, quy cách tiếp nhận hay hướng dẫn xử lý hàng thực tế.

Tại thời điểm mở `DC-GD-008`, bản `v1` đang chờ phản hồi nghiệp vụ. Vì vậy 700.000 đồng là **giá trị đã đề nghị**, chưa phải tiền đã nhận hoặc số được xác nhận cuối cùng. Ca sẽ được bổ sung phản hồi giả lập chấp nhận điều chỉnh ở bước sau.

## 6. Phân tích số tiền trước khi thiết kế trạng thái

### 6.1. Xác định giá trị mới và chênh lệch

```text
Giá trị giảm                 = 3 × 100.000                 = 300.000
Giá trị dòng còn lại         = 1.000.000 − 300.000          = 700.000
Người bệnh chịu dự kiến      = 700.000 × 30%               = 210.000
Đơn vị chi trả chịu dự kiến  = 700.000 × 70%               = 490.000
Giảm phần người bệnh         = 300.000 − 210.000            =  90.000
Giảm phần đề nghị chi trả    = 700.000 − 490.000            = 210.000
Kiểm tra phần giảm          = 90.000 + 210.000             = 300.000
```

Đơn vị chi trả chưa chuyển tiền trong sổ mô phỏng ban đầu, nên 210.000 đồng là phần giảm của đề nghị đang mở, **không phải khoản phải trả lại đơn vị chi trả tại thời điểm này**. Chỉ khi xuất hiện tiền đã nhận vượt nghĩa vụ được xác nhận mới phát sinh một khoản cần theo dõi hoàn hoặc bù trừ theo phê duyệt của tình huống.

Tương tự, người bệnh không được hoàn 300.000 đồng chỉ vì tổng dòng giảm 300.000 đồng. Với các giả định của ca, họ chỉ đã chịu 30% giá trị dòng, nên khoản giảm phần người bệnh là 90.000 đồng.

### 6.2. Nhãn dự kiến và nhãn đã xác nhận

Trước phản hồi điều chỉnh, màn hình nên hiển thị:

- Tổng dòng nội bộ sau giảm: 700.000 đồng, kèm phiên bản và quyết định duyệt.
- Phân bổ dự kiến: người bệnh 210.000 đồng, đơn vị chi trả 490.000 đồng.
- Đã gửi theo `v1`: 700.000 đồng; điều chỉnh đang chờ: −210.000 đồng.
- Khoản hoàn người bệnh dự kiến: 90.000 đồng, **chưa đủ điều kiện ghi nhận hoàn trong luồng giả lập này**.

Sau khi có phản hồi giả lập xác nhận điều chỉnh đúng `−210.000 đồng` và phê duyệt phân bổ, các giá trị 210.000/490.000 mới được dùng làm nền đối chiếu đã xác nhận của ca. Không để giao diện chỉ có một cột “bảo hiểm trả” bao trùm cả dự kiến, phản hồi và tiền.

### 6.3. Khi có quy tắc phân bổ khác

Không tổng quát hóa tỷ lệ 30/70 của ca sang mọi dòng. Nếu dữ liệu gốc có nhiều bên chi trả, giới hạn, phần không được hỗ trợ hoặc cách làm tròn theo từng dòng, cần lưu phân bổ đã dùng ở thời điểm gốc và tính lại theo đúng bộ quy tắc được phê duyệt cho tình huống đó.

Công thức so sánh vẫn cần hai mốc:

```text
Chênh lệch của từng bên = Phần mới của bên đó − Phần cũ của bên đó
Tổng phần giảm của các bên = Giá trị dòng trước − Giá trị dòng sau
```

Quy tắc làm tròn, nếu có, phải xác định ở cấp dòng hay cấp chứng từ và chỉ rõ bên nhận phần dư. Không làm tròn độc lập mọi cột rồi bỏ qua chênh lệch cuối. Ca xuyên suốt dùng số nguyên chia hết nên không phát sinh phần dư.

## 7. Luồng nghiệp vụ từ mở yêu cầu đến đối chiếu

### Bước 1. Khóa đúng phạm vi dòng cần giảm

Nhân viên chọn `VP-GD-008/L01`, liên kết `CL01` trong `DN-GD-008/v1`, nhập 3 đơn vị hạch toán và lý do hành chính đã có bằng chứng giả lập. Hệ thống đọc lượng còn được phép giảm và các yêu cầu khác đang giữ chỗ trên cùng dòng.

Thông tin tối thiểu gồm mã dòng, phiên bản dòng tài chính, mã đề nghị đã gửi, lượng đề nghị giảm, giá trị tính toán và mã bằng chứng. Không cho người lập thay tỷ lệ hoặc nhận diện người bệnh chỉ để tạo ra số tiền mong muốn.

### Bước 2. Kiểm tra và phê duyệt nội bộ

Người duyệt khác người lập kiểm tra phạm vi và số liệu. Nếu hợp lệ, phê duyệt `DC-GD-008` và tạo ảnh chụp tài chính nội bộ sau giảm. Chưa có phản hồi bên chi trả thì hệ thống vẫn ghi rõ phân bổ dự kiến và tình trạng chờ đối chiếu.

Nếu bị từ chối, giữ lịch sử lý do; không tạo chênh lệch tài chính có hiệu lực, không tạo khoản hoàn và giải phóng lượng giữ chỗ của yêu cầu đó.

### Bước 3. Chuẩn bị thông điệp điều chỉnh giả lập

Tạo `MSG-DC-GD-008-01`, tham chiếu `DN-GD-008/v1`, `CL01` và `DC-GD-008`. Dữ liệu nêu rõ giá trị đề nghị cũ 700.000 đồng, chênh lệch `−210.000 đồng`, giá trị sau dự kiến 490.000 đồng.

Trước thời điểm coi là đã gửi, kiểm tra phiên bản cơ sở chưa thay đổi. Nếu một phản hồi mới làm thay đổi tiền đề tính toán, đưa hồ sơ về chờ rà soát thay vì gửi một chênh lệch dựa trên dữ liệu cũ.

Trong bài, việc “gửi” chỉ là một sự kiện mô phỏng được cấp dữ liệu. Không thực hiện kết nối hay gửi thông điệp cho tổ chức thật.

### Bước 4. Theo dõi phản hồi của điều chỉnh

Một xác nhận nhận thông điệp chỉ cập nhật trạng thái truyền tin. Khi nhận phản hồi nghiệp vụ giả lập `PH-DC-GD-008-01` chấp nhận mức giảm `−210.000 đồng`, bộ phận phụ trách đối chiếu kiểm tra:

1. Mã phản hồi và nguồn dữ liệu mô phỏng có hợp lệ không.
2. Phản hồi nhắm đúng `MSG-DC-GD-008-01` và bản gốc liên quan không.
3. Kết quả có áp dụng cho đúng dòng `CL01` không.
4. Phản hồi đã từng được xử lý chưa.
5. Có thay đổi hoặc tranh chấp nào mới hơn đang chờ không.

Đúng các điều kiện này mới xác lập giá trị được xác nhận 490.000 đồng trong ca. Không dùng thời điểm nhận mới nhất làm tiêu chí duy nhất để ghi đè giá trị hiện hành.

### Bước 5. Xác nhận phân bổ và khoản hoàn người bệnh

Sau xác nhận ở bước 4, người có thẩm quyền duyệt phân bổ người bệnh 210.000 đồng, đơn vị chi trả 490.000 đồng và khoản phải hoàn người bệnh 90.000 đồng.

Tại đây cần ba số riêng cho khoản hoàn:

- Giá trị được duyệt hoàn: 90.000 đồng.
- Giá trị đã ghi nhận hoàn trong sổ tiền mô phỏng: ban đầu 0.
- Giá trị còn phải hoàn: ban đầu 90.000 đồng.

Nếu có lỗi khi ghi nhận hoàn trong mô phỏng, khoản phải hoàn vẫn mở. Không chuyển trạng thái thành đã hoàn chỉ vì người duyệt đã đồng ý. Việc mô tả ba số này không phải chỉ dẫn thực hiện thanh toán thực tế.

### Bước 6. Phân bổ khoản tiền giả lập từ đơn vị chi trả

Giả sử dữ liệu mô phỏng tiếp theo cung cấp khoản nhận 400.000 đồng cho phần đã xác nhận 490.000 đồng. Bộ phận đối chiếu gắn khoản 400.000 đồng vào đúng chuỗi đề nghị, không ghi nhận như một nghĩa vụ mới.

Số còn phải thu trong ca là `490.000 − 400.000 = 90.000 đồng`. Hồ sơ có thể hoàn thành phần điều chỉnh đề nghị nhưng **chưa hoàn thành đối chiếu tiền**. Tham khảo [HL7 FHIR PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html) để thấy vai trò liên kết khoản tiền với các mục được thanh toán; phản hồi xử lý yêu cầu tự nó không chứng minh đã có khoản tiền tương ứng.

### Bước 7. Đóng đúng lớp công việc

Chỉ đóng toàn bộ ca khi không còn khoản chờ cần xử lý trong phạm vi của ca: điều chỉnh đã có kết quả, phân bổ được duyệt, khoản hoàn người bệnh được ghi nhận đầy đủ trong sổ mô phỏng, phần tiền đơn vị chi trả còn thiếu đã được giải quyết hoặc có quyết định xử lý riêng, và không có chênh lệch chưa rõ chủ sở hữu.

Không xóa các bản cũ khi đóng. Hồ sơ đã đóng vẫn phải truy ra được đường đi từ dòng gốc tới quyết định điều chỉnh, thông điệp, phản hồi và phân bổ tiền.

## 8. Không dùng một trạng thái cho mọi lớp công việc

Một hồ sơ có thể đồng thời ở các trạng thái sau:

| Trục trạng thái | Giá trị ví dụ tại thời điểm đã được chấp nhận nhưng còn thiếu tiền |
|---|---|
| Yêu cầu giảm nội bộ | `APPROVED` |
| Điều chỉnh đề nghị | `ACCEPTED` |
| Phân bổ nghĩa vụ | `CONFIRMED` |
| Hoàn người bệnh | `RECORDED_IN_SIMULATION` |
| Đối chiếu tiền đơn vị chi trả | `PARTIALLY_ALLOCATED` |
| Đóng toàn bộ ca | `OPEN_WITH_90_000_RECEIVABLE` |

Các tên mã trên do bài học định nghĩa, không phải bộ mã của một tiêu chuẩn tích hợp. Nếu chỉ hiển thị “Hoàn tất” ngay khi `ACCEPTED`, người xử lý có thể bỏ sót 90.000 đồng chưa nhận.

```mermaid
flowchart TD
    A["Yêu cầu giảm được lập"] --> B{"Kiểm tra dòng gốc và lượng khả dụng"}
    B -->|"Không hợp lệ"| C["Từ chối có lý do; không giảm sổ"]
    B -->|"Hợp lệ"| D["Phê duyệt nội bộ; tạo phiên bản tài chính mới"]
    D --> E["Điều chỉnh đề nghị đang chờ phản hồi"]
    E --> F{"Kết quả phản hồi đúng tham chiếu"}
    F -->|"Chưa rõ hoặc bị từ chối"| G["Giữ hồ sơ ngoại lệ; phân bổ chưa chốt"]
    F -->|"Chấp nhận"| H["Xác nhận phân bổ từng bên"]
    H --> I["Theo dõi khoản hoàn và tiền được phân bổ riêng"]
    I --> J{"Còn số dư hoặc chênh lệch chưa xử lý?"}
    J -->|"Có"| K["Mở công việc đối chiếu có người phụ trách"]
    J -->|"Không"| L["Đóng ca; giữ lịch sử"]
```

Phản hồi từ chối điều chỉnh không tự đảo quyết định giảm nội bộ. Khi đó tồn tại một bất đồng cần giải quyết giữa giá trị nội bộ và giá trị phía nhận đang xử lý. Người phụ trách phải ghi nhận phương án được phê duyệt, thay vì khôi phục âm thầm số cũ hoặc chuyển phần chênh sang người bệnh.

## 9. Đối chiếu sổ theo dõi bằng các mốc cụ thể

### 9.1. Bảng diễn biến của nhánh chính

| Mốc | Giá trị dòng nội bộ | Phần người bệnh | Phần đơn vị chi trả | Tiền ròng người bệnh trong sổ mô phỏng | Tiền đơn vị chi trả đã phân bổ | Việc còn mở |
|---|---:|---:|---:|---:|---:|---|
| M0: đã gửi `v1` | 1.000.000 | 300.000 theo phân bổ ban đầu | 700.000 đã đề nghị, chưa xác nhận | 300.000 | 0 | Chờ phản hồi `v1` |
| M1: duyệt giảm nội bộ | 700.000 | 210.000 dự kiến | 490.000 dự kiến; chênh đề nghị −210.000 | 300.000 | 0 | Chờ điều chỉnh; hoàn dự kiến 90.000 chưa được giải ngân mô phỏng |
| M2: điều chỉnh được xác nhận | 700.000 | 210.000 đã xác nhận | 490.000 đã xác nhận | 300.000 | 0 | Phải hoàn người bệnh 90.000; phải thu đơn vị chi trả 490.000 |
| M3: đã ghi nhận hoàn 90.000 và nhận 400.000 | 700.000 | 210.000 | 490.000 | 210.000 | 400.000 | Phải thu đơn vị chi trả 90.000 |
| M4: có thêm khoản phân bổ 90.000 | 700.000 | 210.000 | 490.000 | 210.000 | 490.000 | Không còn số dư của ca nếu các kiểm tra khác đều đạt |

“Đã xác nhận” ở M2 là kết quả được cấp trong tình huống giả lập, không là lời khẳng định về quyền lợi của một người thực tế.

### 9.2. Công thức kiểm tra ở M3

```text
Tổng phần chịu đã xác nhận = 210.000 + 490.000 = 700.000
Tiền ròng đã phân bổ      = (300.000 − 90.000) + 400.000 = 610.000
Phải thu còn lại          = 490.000 − 400.000 = 90.000
Giá trị còn lại           = 610.000 + 90.000 = 700.000
```

Không cộng 700.000 đồng của `v1` với 490.000 đồng của ảnh chụp sau điều chỉnh. Báo cáo hiện hành dùng giá trị sau điều chỉnh đã xác nhận. Báo cáo lịch sử có thể hiển thị cả hai nhưng phải nêu quan hệ thay đổi và không tổng hợp chúng như hai khoản độc lập.

### 9.3. Nếu khoản hoàn người bệnh còn treo

Một mốc khác có thể có: đã nhận 400.000 đồng từ đơn vị chi trả nhưng chưa ghi nhận hoàn 90.000 đồng cho người bệnh. Khi đó:

```text
Tiền đã ghi nhận             = 300.000 + 400.000 = 700.000
Phải thu đơn vị chi trả       = 90.000
Phải hoàn người bệnh          = 90.000
Kiểm tra số dư của ca         = 700.000 + 90.000 − 90.000 = 700.000
```

Số tiền đang giữ bằng đúng 700.000 đồng không chứng minh mọi nghĩa vụ đã xong. Vẫn còn hai số dư ngược chiều với hai đối tượng khác nhau. Không tự bù khoản phải thu từ đơn vị chi trả vào khoản phải hoàn người bệnh.

Các bảng này là sổ đối chiếu nghiệp vụ giả lập, không phải mẫu bút toán kế toán hay chỉ dẫn hạch toán theo quy định cụ thể.

## 10. Các nhánh ngoại lệ phải mô tả được

### 10.1. Phản hồi cho bản cũ đến sau phản hồi điều chỉnh

Ví dụ, sau khi M2 xác nhận phần đơn vị chi trả còn 490.000 đồng, một phản hồi đến muộn nhắc lại 700.000 đồng của `v1`.

Cách xử lý trong thiết kế giả lập:

- Lưu phản hồi như bằng chứng gắn với `v1`.
- Nhận diện nó không trả lời `MSG-DC-GD-008-01`.
- Không ghi đè phân bổ hiện hành 490.000 đồng chỉ vì nhận phản hồi này sau.
- Nếu kết quả cho thấy phía nhận chưa áp dụng điều chỉnh như dự kiến, mở chênh lệch và tạm dừng kết luận đã khớp.
- Hiển thị người phụ trách và dữ kiện cần xác minh trong phạm vi bài tập.

Một phản hồi cũ bị lặp lại khác với một quyết định mới thực sự sửa lại kết quả hiện hành. Cần tham chiếu phiên bản và ý nghĩa nghiệp vụ, không chỉ nhìn ngày nhận hoặc giá trị lớn hơn.

### 10.2. Tiền đến theo giá trị cũ

Đây là **nhánh thay thế độc lập**, không cộng với khoản nhận 400.000 đồng của nhánh chính.

Giả sử phân bổ đã xác nhận là người bệnh 210.000 đồng, đơn vị chi trả 490.000 đồng; người bệnh đã được ghi nhận hoàn 90.000 đồng trong sổ mô phỏng. Sau đó dữ liệu cấp vào ghi nhận khoản từ đơn vị chi trả là 700.000 đồng, liên quan bản cũ.

```text
Tiền đơn vị chi trả đã ghi nhận   = 700.000
Phần được xác nhận phải chịu     = 490.000
Phần tiền vượt cần đối chiếu     = 210.000
Tiền ròng toàn ca đang ghi nhận  = 210.000 + 700.000 = 910.000
Kiểm tra sau nhận vượt           = 910.000 − 210.000 = 700.000
```

Theo dõi 210.000 đồng vượt như một khoản phải xử lý với đúng đơn vị chi trả, không tăng phần người bệnh được hoàn và không ghi thành giá trị dòng mới. Ca chưa đóng khi chưa có phương án hoàn/bù trừ được duyệt và bằng chứng ghi nhận hoàn tất trong dữ liệu mô phỏng. Bài không thực hiện hoặc hướng dẫn thao tác chuyển tiền thực tế.

Nếu một đợt nhận gộp chứa nhiều hồ sơ, chỉ phần đã xác định thuộc ca này mới được đưa vào đối chiếu trên. Phần chưa phân bổ phải nằm ở hàng chờ riêng, không ép khớp vào ca vì trùng số tiền.

### 10.3. Điều chỉnh bị từ chối hoặc chỉ được chấp nhận một phần

Giả sử phản hồi cho kết quả 450.000 đồng thay vì 490.000 đồng dự kiến. Khi đó chênh lệch 40.000 đồng cần được nhận diện rõ:

```text
Giá trị dòng sau giảm                      = 700.000
Người bệnh theo phân bổ đang được duyệt     = 210.000
Đơn vị chi trả xác nhận                    = 450.000
Phần chưa xác định bên chịu                = 40.000
```

Không tự đổi phần người bệnh thành 250.000 đồng. Hồ sơ đi vào trạng thái chờ quyết định phân bổ phần chênh, nêu ai được quyền duyệt và chứng cứ cần có. Nếu trong một bài tập khác cơ sở chấp thuận chịu phần này, phải có quyết định riêng; số tiền ấy không biến thành khoản phải thu người bệnh hoặc đơn vị chi trả chỉ nhờ thao tác sửa bảng.

Nếu điều chỉnh bị từ chối hoàn toàn, không tự gửi lại nhiều lần với mã mới. Ghi nhận kết quả, giữ quan hệ với yêu cầu gốc và xử lý theo phương án được phê duyệt trong tình huống mô phỏng.

### 10.4. Nhiều yêu cầu cùng giảm một dòng

Một dòng ban đầu có 10 đơn vị hạch toán, đã giảm được duyệt 3 đơn vị, có yêu cầu khác giữ chỗ 2 đơn vị. Khi xét yêu cầu mới:

```text
Lượng còn có thể đề nghị = 10 − 3 − 2 = 5 đơn vị hạch toán
```

Yêu cầu mới giảm 6 đơn vị phải bị chặn hoặc chuyển về sửa phạm vi. Chỉ kiểm tra `6 ≤ 10` sẽ bỏ sót các phần đã giảm hoặc đang giữ chỗ.

Việc giữ chỗ cần tránh hai người cùng đọc một lượng khả dụng rồi cùng duyệt. Thiết kế phải kiểm tra lại phiên bản dòng tại thời điểm duyệt, không chỉ tại lúc mở màn hình. Yêu cầu bị từ chối hoặc hủy trước hiệu lực phải giải phóng giữ chỗ theo sự kiện có lưu vết; không xóa các yêu cầu đó khỏi lịch sử.

### 10.5. Lỗi lặp và thiếu kết quả

| Sự cố giả lập | Hành vi cần có |
|---|---|
| Cùng hồ sơ được bấm xác nhận hai lần | Trả lại kết quả của cùng hành động; không tạo hai lần giảm hoặc hai khoản hoàn |
| Cùng phản hồi được cấp dữ liệu hai lần | Lưu hoặc nhận diện lần lặp; không áp dụng lại chênh lệch −210.000 |
| Đã ghi nhận khoản tiền nhưng màn hình báo lỗi | Kiểm tra mã bản ghi và trạng thái trước khi thử ghi nhận lại; không sinh bản ghi mới vô điều kiện |
| Thông điệp đã được coi là gửi nhưng không rõ có được nhận không | Giữ trạng thái chưa rõ và mã lần gửi; không khẳng định bị từ chối hoặc chưa gửi |
| Chỉ cập nhật được dòng tài chính, chưa tạo được việc theo dõi điều chỉnh | Để trạng thái lỗi liên kết có thể phát hiện, chưa cho đóng ca; khôi phục theo cùng hồ sơ, không tạo giảm mới |
| Phản hồi không có đủ tham chiếu | Giữ ở hàng chờ đối chiếu, không đoán bằng tên hoặc số tiền |

Mục tiêu kiểm soát là một tác động nghiệp vụ không bị áp dụng hai lần. Cách triển khai kỹ thuật có thể khác nhau; yêu cầu BA cần nêu rõ khóa nghiệp vụ và kết quả mong đợi khi lặp.

## 11. Dữ liệu tối thiểu để kiểm tra chuỗi phiên bản

| Nhóm | Trường cần có trong mô hình giả lập | Mục đích |
|---|---|---|
| Nhận diện phạm vi | Mã hồ sơ người bệnh, lượt khám, dòng viện phí, chỉ định nguồn nếu có | Không giảm nhầm đối tượng |
| Phần giảm | Mã yêu cầu, dòng nguồn, lượng giảm, giá trị giảm, lý do, người lập, người duyệt | Chứng minh phạm vi và thẩm quyền |
| Mốc tài chính | Phiên bản trước/sau, phân bổ từng bên trước/sau, bộ quy tắc và cách làm tròn | Tái dựng phép tính |
| Đề nghị đã gửi | Mã đề nghị, phiên bản, dòng đề nghị, mã thông điệp, nội dung ảnh chụp, dấu vân tay nội dung | Biết đã gửi gì và nhận diện thay đổi ngoài ý muốn |
| Điều chỉnh | Tham chiếu bản gốc, hồ sơ điều chỉnh, loại điều chỉnh, chênh lệch, giá trị sau, trạng thái | Tránh tạo thêm một nghĩa vụ độc lập |
| Phản hồi | Mã phản hồi, nguồn mô phỏng, yêu cầu/phiên bản được trả lời, kết quả, thời điểm phát sinh và thời điểm nhận | Xử lý phản hồi cũ, lặp hoặc không khớp |
| Tiền | Mã bản ghi tiền giả lập, tổng tiền, phần phân bổ vào ca, đối tượng liên quan, mã phân bổ, trạng thái | Tách tiền nhận gộp khỏi số được áp vào ca |
| Khoản hoàn | Mã nghĩa vụ hoàn, giá trị được duyệt, đã ghi nhận, còn mở, liên kết bản ghi mô phỏng | Không hoàn quá hoặc lặp |
| Kiểm toán | Người thực hiện, vai trò, thời điểm, dữ liệu trước/sau, lý do và tham chiếu quyết định | Giải thích một thay đổi đã xảy ra |

Dấu vân tay nội dung giúp phát hiện ảnh chụp bị thay đổi, nhưng tự nó không chứng minh người duyệt có thẩm quyền hay kết quả đúng nghiệp vụ. Nó cần đi cùng phân quyền, lịch sử sự kiện và bằng chứng tham chiếu.

Cần tách thời điểm sự kiện phát sinh khỏi thời điểm hệ thống nhận được sự kiện. Một phản hồi có thể nhận muộn, thuộc kỳ theo dõi trước, nhưng vẫn cần lưu cả hai mốc để giải thích vì sao báo cáo lịch sử và số hiện hành khác nhau. Không sửa lùi dấu thời gian cũ để làm mất dấu điều chỉnh.

## 12. Phân quyền và trách nhiệm xử lý

| Vai trò giả lập | Được thực hiện | Không được tự thực hiện |
|---|---|---|
| Nhân viên lập yêu cầu | Chọn dòng trong phạm vi được giao, nhập lý do hành chính và phần giảm đề xuất | Duyệt yêu cầu của chính mình, sửa ảnh chụp đã gửi, đánh dấu đã nhận tiền |
| Người duyệt điều chỉnh | Kiểm tra bằng chứng, duyệt/từ chối phạm vi và phép tính | Biến quyết định nội bộ thành phản hồi của đơn vị chi trả |
| Nhân viên phụ trách đề nghị | Theo dõi chuỗi phiên bản và phản hồi được cấp trong mô phỏng | Sửa tổng tiền gốc để che chênh lệch, tự thay đổi phần người bệnh chịu |
| Người phụ trách đối chiếu | Gắn phản hồi đúng yêu cầu, phân bổ khoản tiền giả lập có tham chiếu | Ép khoản không rõ nguồn vào ca, ghi nhận lại tiền để làm đẹp số dư |
| Người duyệt khoản hoàn | Duyệt nghĩa vụ hoàn theo phân bổ được xác nhận | Đồng nhất phê duyệt hoàn với đã hoàn, tăng hoàn bằng phần bảo hiểm giảm |
| Người xem kiểm toán | Xem dấu vết và dữ liệu tài chính cần cho việc kiểm tra | Thay đổi quyết định, xóa sự kiện hoặc xem dữ liệu không phục vụ nhiệm vụ |

Chỉ hiển thị dữ liệu định danh và tài chính tối thiểu cho nhiệm vụ. Người xử lý điều chỉnh một dòng không mặc nhiên có quyền xem toàn bộ hồ sơ chuyên môn hoặc các lượt khác. Danh sách ngoại lệ nên dùng mã hồ sơ và mã dòng; các trường chi tiết chỉ mở cho vai trò được giao xử lý.

Mỗi ngoại lệ cần có người phụ trách và việc kế tiếp cụ thể, chẳng hạn “chờ xác định phản hồi thuộc thông điệp nào” hoặc “chờ duyệt phân bổ 40.000 đồng”. Trạng thái chung “đang xử lý” mà không có phần việc và chủ sở hữu sẽ khiến ca treo dù số tổng nhìn có vẻ đã khớp.

## 13. Sản phẩm mẫu: hồ sơ điều chỉnh và bộ nghiệm thu đầu-cuối

### 13.1. Bối cảnh, đường đi và đầu ra của ca chính

Đầu vào là dòng `VP-GD-008/L01` trị giá 1.000.000 đồng, đã ghi nhận thu người bệnh 300.000 đồng; đề nghị `DN-GD-008/v1`, dòng `CL01`, đã gửi 700.000 đồng và chưa nhận tiền từ `DVCT-GD-A`. Hồ sơ `DC-GD-008` được duyệt giảm 3/10 đơn vị hạch toán, tương đương 300.000 đồng. Chỉ dùng bộ giả định và các mốc M0–M4 ở mục 5–9, không cộng với nhánh nhận vượt ở mục 10.2.

Đường đi hoàn chỉnh: giữ ảnh chụp `v1` → duyệt giảm nội bộ và lưu phiên bản tài chính sau giảm → tạo `MSG-DC-GD-008-01` với chênh lệch −210.000 đồng → nhận `PH-DC-GD-008-01` đúng tham chiếu → duyệt phân bổ 210.000/490.000 → ghi nhận hoàn mô phỏng 90.000 đồng và phân bổ khoản nhận 400.000 đồng → tại M4 phân bổ thêm 90.000 đồng → kiểm tra đủ điều kiện đóng. Nếu dừng ở M3, hồ sơ vẫn mở vì phải thu 90.000 đồng.

**Sản phẩm đầu ra tại M4** là hồ sơ đối chiếu sau, dùng cùng bảng diễn biến và bộ tiêu chí bên dưới để kiểm tra chứ không phải lệnh gửi hay thanh toán:

| Thành phần của hồ sơ mẫu | Giá trị hoặc điều kiện đầu ra |
|---|---|
| Phạm vi định danh | `NB-GD-008` → `LK-GD-008` → `VP-GD-008/L01`; không đổi `LH-GD-008`, `CD-GD-008` hoặc `KQ-GD-008` để khớp số |
| Ảnh chụp đã gửi | `DN-GD-008/v1`, `CL01`, 700.000; nội dung và bằng chứng gửi giữ nguyên |
| Quyết định giảm | `DC-GD-008`, giảm 3 đơn vị = 300.000; có người lập, người duyệt khác nhau và lý do hành chính |
| Liên kết phiên bản | Phiên bản tài chính sau giảm tham chiếu dòng gốc; ảnh chụp nội bộ đề nghị `v2` ghi 490.000, không phải nghĩa vụ độc lập |
| Điều chỉnh đã mô phỏng gửi | `MSG-DC-GD-008-01`, tham chiếu `v1/CL01` và `DC-GD-008`, chênh −210.000 |
| Phản hồi đã áp dụng | `PH-DC-GD-008-01` trả lời đúng thông điệp điều chỉnh, chấp nhận chênh −210.000; nhận diện lặp theo mã phản hồi |
| Phân bổ đã xác nhận | Người bệnh 210.000 + đơn vị chi trả 490.000 = giá trị dòng sau giảm 700.000 |
| Hoàn người bệnh trong sổ mô phỏng | Duyệt 90.000; đã ghi nhận 90.000; còn phải hoàn 0; truy được mã nghĩa vụ và bản ghi mô phỏng |
| Tiền đơn vị chi trả đã phân bổ | 400.000 tại M3 + 90.000 tại M4 = 490.000; mỗi khoản có mã bản ghi và mã phân bổ riêng |
| Kiểm tra số dư | Tiền ròng `(300.000 − 90.000) + 400.000 + 90.000 = 700.000`; phải thu 0; phải hoàn 0; không có chênh chưa rõ |
| Kết quả đóng | Đóng ca khi các tham chiếu, quyền duyệt, bản ghi và ngoại lệ đều được kiểm tra; vẫn giữ lịch sử M0–M4 |

Không tự tạo giá trị mã bản ghi tiền, mã người duyệt hoặc dấu vân tay khi dữ liệu đầu vào chưa cấp. Trong bài tập nghiệm thu, đó là các trường bắt buộc phải có bằng chứng giả lập trước khi kết luận hồ sơ thực sự đủ điều kiện đóng.

### 13.2. Những lựa chọn thiết kế cần giải thích

1. **Tách ảnh chụp hiện tại khỏi thông điệp chênh lệch:** `v2` cho biết giá trị đề nghị sau giảm 490.000; thông điệp −210.000 giải thích thay đổi từ 700.000. Vì hai đối tượng cùng mô tả một chuỗi nghĩa vụ, báo cáo không cộng chúng như hai khoản phải thu.
2. **Tách nghĩa vụ khỏi tiền:** phân bổ 210.000/490.000 có thể đã xác nhận khi khoản hoàn 90.000 hoặc khoản phải thu vẫn mở. Nhờ vậy M2, M3 và M4 có tiêu chí hoàn tất riêng thay vì cùng mang nhãn “đã xong”.
3. **Gắn phản hồi với đúng yêu cầu và phiên bản:** thời điểm nhận muộn không làm phản hồi `v1` trở thành quyết định mới nhất về điều chỉnh. Khóa tham chiếu giữ nguyên nguồn gốc và ngăn áp dụng lặp.
4. **Giữ riêng phần chênh chưa xác định:** nếu phản hồi chỉ xác nhận 450.000 trong khi dự kiến 490.000, mở việc phân bổ 40.000 có người phụ trách, không tăng phần người bệnh từ 210.000 lên 250.000. Đây là nhánh ngoại lệ, không phải kết quả M4 của nhánh chính.

### 13.3. Bộ tiêu chí nghiệm thu đi kèm

Các tình huống dưới đây dùng cùng dữ liệu giả lập, không yêu cầu truy cập hệ thống thật.

### Trường hợp A: giảm đúng một phần sau khi đã gửi

**Cho trước:** `v1` đã gửi 700.000 đồng, chưa có tiền đơn vị chi trả; dòng gốc 1.000.000 đồng, yêu cầu giảm 300.000 đồng được duyệt.

**Khi:** tạo điều chỉnh theo mô hình chênh lệch.

**Cần quan sát:** `v1` vẫn giữ 700.000 đồng; điều chỉnh có giá trị `−210.000 đồng`; ảnh chụp sau giảm có phần đề nghị 490.000 đồng; phần người bệnh 210.000 đồng còn được gắn nhãn dự kiến cho đến mốc xác nhận; không xuất hiện khoản phải hoàn đơn vị chi trả vì chưa có tiền đã nhận.

### Trường hợp B: chấp nhận điều chỉnh nhưng chưa có tiền

**Cho trước:** phản hồi đúng thông điệp chấp nhận mức giảm, phân bổ 210.000/490.000 được duyệt.

**Khi:** nhân viên xem số dư.

**Cần quan sát:** phải thu đơn vị chi trả 490.000 đồng, khoản hoàn người bệnh 90.000 đồng đang mở; trạng thái tiền không được ghi “đã thu 490.000” từ riêng phản hồi này.

### Trường hợp C: hoàn và nhận một phần trong sổ mô phỏng

**Cho trước:** khoản hoàn 90.000 đồng và khoản nhận đơn vị chi trả 400.000 đồng đã có bản ghi hợp lệ.

**Khi:** chạy bảng đối chiếu.

**Cần quan sát:** tiền ròng 610.000 đồng, phải thu 90.000 đồng, tổng kiểm tra 700.000 đồng; ca không đóng toàn bộ chỉ vì điều chỉnh đã được chấp nhận.

### Trường hợp D: phản hồi hoặc lệnh xác nhận bị lặp

**Cho trước:** điều chỉnh và khoản hoàn đã được ghi nhận một lần.

**Khi:** cùng định danh hành động hoặc phản hồi được cấp lại.

**Cần quan sát:** tổng giảm vẫn là 300.000 đồng, giảm phần đề nghị vẫn 210.000 đồng, khoản hoàn người bệnh vẫn 90.000 đồng; hệ thống trả được kết quả trước hoặc đánh dấu lặp, không sinh tác động thứ hai.

### Trường hợp E: phản hồi cũ và tiền đến theo bản cũ

**Cho trước:** phần đơn vị chi trả đã được xác nhận còn 490.000 đồng.

**Khi:** phản hồi `v1` về 700.000 đồng đến muộn, hoặc xuất hiện khoản tiền giả lập 700.000 đồng thuộc bản cũ.

**Cần quan sát:** phản hồi cũ không ghi đè số hiện hành; khoản tiền là một sự kiện riêng; nếu khoản 700.000 được xác định thuộc ca thì có chênh vượt 210.000 đồng cần đối chiếu, không tăng khoản hoàn người bệnh.

## Lỗi thường gặp và cách sửa

| Sai lệch | Hệ quả | Cách sửa yêu cầu |
|---|---|---|
| Đổi `v1` từ 700.000 xuống 490.000 | Mất bằng chứng đã gửi; không tái dựng được lịch sử | Bất biến ảnh chụp đã gửi, tạo thay đổi có tham chiếu |
| Hoàn toàn bộ 300.000 đồng cho người bệnh | Hoàn cả phần chưa từng do họ chịu trong ca | Tách giảm người bệnh 90.000 và giảm đề nghị 210.000 |
| Coi phê duyệt giảm nội bộ là đồng ý của đơn vị chi trả | Hiển thị phân bổ chắc chắn khi chưa có phản hồi | Tách trục trạng thái và nhãn dự kiến/đã xác nhận |
| Coi phản hồi chấp nhận là tiền đã thu | Che khoản phải thu 490.000 hoặc 90.000 đồng | Dùng bản ghi tiền và phân bổ riêng |
| Cộng bản cũ và bản mới vào tổng phải thu | Tăng nghĩa vụ giả tạo | Báo cáo theo chuỗi điều chỉnh và trạng thái hiệu lực |
| Lấy phần nhận vượt để bù khoản người bệnh còn thiếu ở một ca khác | Trộn đối tượng, không truy vết được trách nhiệm | Giữ số dư theo từng bên, từng ca và quyết định xử lý |
| Chấp nhận yêu cầu mới chỉ dựa lượng gốc | Tổng giảm vượt dòng ban đầu | Trừ lượng đã giảm và lượng giữ chỗ; kiểm tra lại phiên bản |
| Dùng tên người bệnh hoặc trùng số tiền để ghép phản hồi | Ghép nhầm lượt hoặc chứng từ | Yêu cầu mã đề nghị, phiên bản, dòng và mã thông điệp |

## Bài thực hành

Bốn bài sau là các ca độc lập, tăng dần từ tính số dư đến thiết kế xử lý ngoại lệ. Chỉ dùng dữ kiện trong từng bài; mọi sự kiện và bản ghi tiền đều là mô phỏng.

### Bài 1. Hoàn một phần và nhận tiền chưa đủ

Một ca giả lập khác có tổng dòng 2.000.000 đồng, phân bổ ban đầu người bệnh 25%, đơn vị chi trả 75%. Người bệnh đã được ghi nhận nộp 500.000 đồng. Bản đề nghị 1.500.000 đồng đã gửi, chưa có tiền từ đơn vị chi trả. Cơ sở duyệt giảm 400.000 đồng. Giả định phân bổ 25/75 được giữ trên phần còn lại và phản hồi sau đó xác nhận điều chỉnh. Sổ mô phỏng ghi nhận đủ khoản hoàn người bệnh và 900.000 đồng từ đơn vị chi trả.

Hãy lập bảng gồm giá trị còn lại, phần từng bên, chênh đề nghị, khoản hoàn người bệnh, tiền ròng đã phân bổ và số phải thu còn lại. Nêu rõ mốc nào các con số còn là dự kiến và mốc nào đã được xác nhận. Không dùng dữ kiện ca chính để cộng vào ca này.

### Bài 2. Hai yêu cầu chồng phạm vi

Dòng gốc có 12 đơn vị hạch toán, đã giảm được duyệt 4 đơn vị, một yêu cầu khác đang giữ chỗ 3 đơn vị. Một nhân viên mở yêu cầu giảm thêm 6 đơn vị.

Hãy xác định lượng còn có thể đề nghị, kết quả kiểm tra cần trả về, và điều kiện phải kiểm tra lại tại lúc duyệt nếu dữ liệu thay đổi sau khi nhân viên mở màn hình.

### Bài 3. Phản hồi đến sai thứ tự

Sau khi điều chỉnh được xác nhận, hệ thống nhận một phản hồi nhắc lại bản gốc, rồi nhận một khoản tiền gộp chưa xác định thuộc hồ sơ nào.

Hãy liệt kê dữ liệu cần có để ghép đúng phản hồi, lý do không tự ghi đè phân bổ hiện hành và trạng thái phù hợp cho phần tiền chưa được phân bổ. Không giả định tiền gộp thuộc ca chỉ vì số tiền bằng số đã đề nghị.

### Bài 4. Thiết kế hồ sơ chênh lệch và cổng đóng ca

Một ca riêng có dòng gốc 1.200.000 đồng, người bệnh chịu 40% và đã được ghi nhận thu 480.000 đồng. Đề nghị `DN-BT4/v1`, dòng `CL-BT4`, đã gửi 720.000 đồng, chưa có tiền đơn vị chi trả. Hồ sơ `DC-BT4` được duyệt giảm 300.000 đồng. Theo quy tắc giả lập, phần còn lại 900.000 đồng dự kiến phân bổ người bệnh 360.000 đồng và đơn vị chi trả 540.000 đồng. Thông điệp `MSG-BT4-01` mang chênh −180.000 đồng. Phản hồi đúng thông điệp chỉ xác nhận giá trị cuối 500.000 đồng, chưa có quyết định về phần chênh; chưa ghi nhận khoản hoàn nào.

Hãy tạo một bảng đầu ra gồm giá trị mới, từng phần phân bổ, phần chênh chưa xác định, các khoản đã ghi nhận và trạng thái từng lớp công việc. Đề xuất người lập/duyệt/xem theo vai trò, ít nhất ba tiêu chí **Cho trước–Khi–Cần quan sát** cho phản hồi thiếu 40.000, phản hồi lặp và đóng ca. Chỉ rõ bằng chứng nào còn thiếu, không tự quy phần chênh cho người bệnh hoặc giả định đã hoàn tiền.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng đối chiếu sau phản hồi xác nhận và các bản ghi mô phỏng đã cho:

| Đại lượng | Kết quả đồng giả lập | Giải thích |
|---|---:|---|
| Giá trị còn lại | 1.600.000 | 2.000.000 − 400.000 |
| Người bệnh chịu | 400.000 | 1.600.000 × 25% |
| Đơn vị chi trả chịu | 1.200.000 | 1.600.000 × 75% |
| Chênh đề nghị | −300.000 | 1.200.000 − 1.500.000; không gửi thêm một khoản độc lập 1.200.000 |
| Hoàn người bệnh | 100.000 | 500.000 − 400.000, không phải toàn bộ phần giảm 400.000 |
| Tiền ròng đã phân bổ | 1.300.000 | 500.000 − 100.000 + 900.000 |
| Phải thu còn lại | 300.000 | 1.200.000 − 900.000; 1.300.000 + 300.000 = 1.600.000 |

Trước phản hồi và phê duyệt phân bổ, 400.000/1.200.000 cùng khoản hoàn 100.000 là dự kiến. Sau xác nhận, chúng là nền đối chiếu; chỉ bản ghi hoàn và nhận được cấp mới làm thay đổi số đã ghi nhận. Ca còn mở do phải thu 300.000.

**Bài 2.** Lượng khả dụng là `12 − 4 − 3 = 5` đơn vị; đề nghị 6 vượt 1 nên chưa được duyệt. Trả về giới hạn 5 cùng lý do có 4 đã giảm và 3 đang giữ chỗ, không chỉ thông báo chung “không hợp lệ”. Tại lúc duyệt phải kiểm tra lại phiên bản dòng và lượng khả dụng trong cùng một quyết định giữ chỗ/duyệt có kiểm soát; nếu dữ liệu đổi thì yêu cầu rà soát lại. Nhờ đó hai yêu cầu không cùng dùng một phần lượng còn lại; giải phóng giữ chỗ bị từ chối phải có sự kiện lưu vết.

**Bài 3.** Cần mã phản hồi, định danh nguồn mô phỏng, mã yêu cầu/thông điệp được trả lời, phiên bản đề nghị, dòng gốc và dòng đề nghị, nội dung kết quả, quan hệ thay thế nếu có, thời điểm phát sinh/nhận và dấu đã xử lý. Lưu phản hồi cũ với bản gốc; không ghi đè phân bổ đã xác nhận vì nó không trả lời điều chỉnh. Nếu lộ ra bất đồng thật, mở việc đối chiếu có người phụ trách thay vì bỏ qua. Tiền gộp chưa đủ tham chiếu ở trạng thái **chờ xác định/phân bổ**, không tính vào số đã thu của ca. Chỉ sau khi có chứng cứ phân bổ một phần mới được cập nhật phần đó, tránh ghép nhầm bằng số tiền.

**Bài 4.** Đầu ra phù hợp tại thời điểm phản hồi:

| Lớp thông tin | Kết quả của ca Bài 4 |
|---|---|
| Dòng tài chính | 900.000; quyết định giảm nội bộ đã duyệt |
| Bản đã gửi | `DN-BT4/v1`, `CL-BT4`, 720.000 bất biến |
| Điều chỉnh | `MSG-BT4-01`, −180.000 dự kiến; phản hồi xác nhận giá trị cuối 500.000, khác dự kiến 540.000 |
| Phân bổ | Người bệnh theo quy tắc nội bộ 360.000; đơn vị chi trả xác nhận 500.000; chênh 40.000 chờ quyết định bên chịu |
| Tiền và hoàn | Người bệnh đã ghi nhận 480.000; đơn vị chi trả 0; hoàn đã ghi nhận 0; khoản hoàn 120.000 vẫn là dự kiến, chưa coi đã duyệt/đã hoàn |
| Công việc mở | Chờ giải quyết chênh 40.000, phê duyệt phân bổ cuối và nghĩa vụ hoàn; chưa đủ điều kiện đóng |

Kiểm tra giá trị: `360.000 + 500.000 + 40.000 = 900.000`. Khoản 40.000 là phần chưa xác định bên chịu, không tự ghi thành phải thu chắc chắn. Tiền ròng đang ghi nhận vẫn 480.000; không lấy 120.000 dự kiến hoàn để giảm số tiền đã ghi nhận.

Người phụ trách đề nghị lập việc chênh lệch kèm phản hồi đúng tham chiếu; người có thẩm quyền duyệt phân bổ quyết định phần 40.000, không để người lập tự chốt. Người duyệt hoàn chỉ phê duyệt khi đã có căn cứ phân bổ theo mô hình của bài. Người xem kiểm toán chỉ đọc chuỗi chứng từ cần thiết, không được sửa bản đã gửi.

- **Cho trước** phản hồi 500.000 đúng `MSG-BT4-01`, **Khi** xử lý, **Cần quan sát** chênh 40.000 và việc chờ duyệt được tạo; phần người bệnh không tự tăng thành 400.000.
- **Cho trước** phản hồi ấy đã áp dụng một lần, **Khi** cấp lại cùng mã, **Cần quan sát** trả kết quả cũ/đánh dấu lặp, không tạo thêm chênh, giảm hoặc hoàn.
- **Cho trước** chưa có quyết định phần chênh, chưa có phê duyệt hoàn hay tiền đơn vị chi trả, **Khi** đề nghị đóng, **Cần quan sát** bị chặn và liệt kê đúng các việc còn mở. Phê duyệt nội bộ không thay cho những bằng chứng đang thiếu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lưu 490.000 trên ảnh chụp nội bộ `v2` không cho phép sửa `v1` đã gửi từ 700.000 thành 490.000?
2. Xác nhận nhận thông điệp, phản hồi chấp nhận điều chỉnh và bản ghi tiền đã phân bổ khác nhau ở điều gì?
3. Vì sao phần đề nghị giảm 210.000 trong ca chính chưa phải khoản phải hoàn cho đơn vị chi trả lúc mở yêu cầu?
4. Nếu tiền đang giữ bằng đúng giá trị dòng sau giảm, ca có chắc đã hoàn tất không? Nêu một lý do liên quan tới từng bên.
5. Vì sao dấu vân tay nội dung đúng không đủ để kết luận người duyệt đã thực hiện đúng thẩm quyền?
6. Sau điều chỉnh viện phí, có được tự hủy lịch hẹn hoặc sửa kết quả để các trạng thái cùng thành “hoàn tất” không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `v1` là bằng chứng của nội dung đã gửi 700.000; sửa nó sẽ làm sai lịch sử phía nhận đã biết. `v2` biểu diễn số sau giảm, còn điều chỉnh −210.000 liên kết hai mốc, không tạo hai nghĩa vụ độc lập.
2. Xác nhận nhận chỉ chứng minh bước truyền tin theo dữ liệu mô phỏng; phản hồi nghiệp vụ nói kết quả xử lý yêu cầu cụ thể; bản ghi phân bổ tiền cho biết tiền nào thuộc nghĩa vụ nào. Không dùng bằng chứng của lớp trước để khẳng định lớp sau hoàn tất.
3. Ban đầu đơn vị chi trả chưa có khoản tiền đã phân bổ vào ca. Vì vậy 210.000 là giảm giá trị đang đề nghị, không có tiền đã nhận vượt để phát sinh nghĩa vụ hoàn tại mốc đó.
4. Không chắc. Ví dụ đã ghi nhận thu người bệnh 300.000 và đơn vị chi trả 400.000 bằng 700.000, nhưng vẫn phải hoàn người bệnh 90.000 và phải thu đơn vị chi trả 90.000. Hai số dư ngược chiều không tự bù vì thuộc hai bên khác nhau.
5. Dấu vân tay chỉ hỗ trợ phát hiện thay đổi nội dung. Cần kiểm tra danh tính, vai trò, phạm vi quyền, tách người lập/người duyệt và lịch sử quyết định để đánh giá thẩm quyền.
6. Không. Lịch hẹn, lượt khám, chỉ định, kết quả và dòng tài chính là các đối tượng riêng; điều chỉnh dòng tiền không cấp quyền sửa đối tượng chuyên môn hay xóa lịch sử của chúng. Ca chỉ đóng trong đúng phạm vi nghiệp vụ đã được phê duyệt.

</details>

## Checklist trước khi xuất bản

- [ ] Phạm vi chỉ là điều chỉnh dòng tài chính giả lập; không có hướng dẫn xử lý thuốc vật lý, chẩn đoán, điều trị hoặc xác định quyền lợi thật.
- [ ] Tra được dòng viện phí, lượt khám, dòng đề nghị và hồ sơ điều chỉnh bằng mã; không ghép bằng tên người hoặc số tiền.
- [ ] Ảnh chụp đã gửi giữ nguyên 700.000; `v2` 490.000 và chênh −210.000 có liên kết, không cộng thành nghĩa vụ mới.
- [ ] Phép tính ca chính khớp: giảm 300.000 = giảm người bệnh 90.000 + giảm đề nghị 210.000; còn lại 700.000 = 210.000 + 490.000.
- [ ] Nhãn dự kiến/đã xác nhận và trạng thái truyền tin/phản hồi/tiền/đóng ca được hiển thị riêng.
- [ ] Phản hồi được ghép theo thông điệp, phiên bản và dòng; đã thử phản hồi cũ, phản hồi lặp và phản hồi thiếu tham chiếu.
- [ ] M3 chỉ có tiền ròng 610.000 và phải thu 90.000; M4 đủ tiền 700.000 nhưng vẫn phải kiểm tra mọi việc mở trước khi đóng.
- [ ] Nhánh tiền cũ 700.000 được tính độc lập với nhánh nhận 400.000; phần vượt 210.000 giữ đúng đối tượng chi trả, không tăng hoàn người bệnh.
- [ ] Chênh chưa rõ bên chịu được đưa vào việc chờ duyệt có người phụ trách; không tự chuyển sang người bệnh hoặc ép bằng số dư khác.
- [ ] Yêu cầu chồng phạm vi trừ cả lượng đã giảm và lượng giữ chỗ; kiểm tra lại phiên bản tại lúc duyệt, xử lý lặp không tạo tác động thứ hai.
- [ ] Người lập không tự duyệt; khoản hoàn được duyệt, đã ghi nhận và còn phải hoàn có bằng chứng riêng; người xem chỉ thấy dữ liệu cần cho nhiệm vụ.
- [ ] Đủ đáp án khớp 4 bài thực hành và 6 câu tự kiểm tra trong thẻ ẩn; các nguồn HL7 chỉ dùng để tra mô hình dữ liệu, không thay quy định thực tế.

## 14. Kết luận

Giảm một phần sau khi đề nghị thanh toán đã gửi là một chuỗi điều chỉnh có kiểm soát, gồm **giá trị nội bộ, phiên bản đề nghị, phản hồi, phân bổ trách nhiệm và đối chiếu tiền**. Cần biết mỗi con số trả lời câu hỏi nào và dựa trên phiên bản nào.

Với ca chính, tổng dòng giảm 300.000 đồng, phần người bệnh giảm 90.000 đồng và phần đề nghị đơn vị chi trả giảm 210.000 đồng. Sau xác nhận, phần còn lại 700.000 đồng được phân bổ 210.000/490.000. Nếu mới phân bổ 400.000 đồng từ đơn vị chi trả và đã ghi nhận hoàn người bệnh 90.000 đồng, tiền ròng là 610.000 đồng và vẫn còn phải thu 90.000 đồng. Giữ đúng các liên kết và số dư này giúp người phân tích phát hiện việc đã xong và việc còn treo mà không sửa mất lịch sử.

## Tài liệu tham khảo

Các nguồn sau được dùng để tham khảo sự tách biệt giữa yêu cầu, phản hồi và đối chiếu tiền ở mức mô hình dữ liệu. Chúng không xác lập tỷ lệ quyền lợi, quy trình hoàn trả, thời hạn hoặc quy định thực tế cho tình huống giả lập trong bài.

- [HL7 FHIR R4 4.0.1: Claim](https://hl7.org/fhir/R4/claim.html): đối tượng yêu cầu tài chính.
- [HL7 FHIR R4 4.0.1: ClaimResponse](https://hl7.org/fhir/R4/claimresponse.html): phản hồi xử lý gắn với yêu cầu.
- [HL7 FHIR R4 4.0.1: PaymentReconciliation](https://hl7.org/fhir/R4/paymentreconciliation.html): liên kết khoản tiền và các mục được phân bổ khi đối chiếu.
