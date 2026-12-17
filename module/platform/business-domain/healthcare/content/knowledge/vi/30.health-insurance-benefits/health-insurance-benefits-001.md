# Phân biệt hồ sơ bảo hiểm, thời hạn hiệu lực và quyền lợi của dịch vụ

> **Trọng tâm bài học:** Phân biệt hồ sơ bảo hiểm, thông tin hiệu lực tại mốc xét và quyết định trách nhiệm tiền theo từng dòng dịch vụ, thay vì gom chúng thành nhãn “có bảo hiểm”. **Nguyên tắc cốt lõi:** Chỉ ghi nhận phân bổ theo đầu vào giả lập đúng chủ thể, dòng, mục đích và phiên bản; khoản chưa xác định phải được giữ riêng, không biến thành từ chối hoặc nghĩa vụ mặc định của người bệnh.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân loại ba lớp dữ liệu bảo hiểm và chỉ ra câu hỏi vận hành mà mỗi lớp trả lời.
- Đối chiếu mốc xét, thời điểm phát hành, thời điểm ghi nhận và quy ước biên thời gian đã được cung cấp, không tự kết luận quyền lợi.
- Thiết kế liên kết từ người bệnh, lượt khám và dòng dịch vụ đến từng bản quyết định, phân bổ và thu/hoàn giả lập.
- Kiểm chứng riêng tổng nghĩa vụ đã xác định, phần chưa xác định, tiền đã thu và tiền hoàn bằng dữ kiện của từng ca.
- Xử lý bản thay thế, sự kiện nhận lặp và thay đổi liên kết hành chính có phê duyệt mà vẫn giữ lịch sử và giới hạn quyền truy cập.

## 1. Ba lớp dữ liệu trả lời ba câu hỏi khác nhau

Trong vận hành cơ sở y tế, ba câu nói sau không đồng nghĩa:

- “Hệ thống đã lưu một hồ sơ bảo hiểm của người bệnh.”
- “Nguồn có thẩm quyền đã cung cấp thông tin hiệu lực cho mốc thời gian đang xét.”
- “Nguồn có thẩm quyền đã cung cấp quyết định phân bổ cho dòng dịch vụ cụ thể này.”

Nếu gộp cả ba thành ô **Có bảo hiểm**, màn hình có thể hiển thị một khoản bên bảo hiểm chịu dù chưa có căn cứ, hoặc biến phản hồi chưa nhận được thành kết luận từ chối. Bài học xây dựng cách phân biệt ba lớp dữ liệu hành chính đó, liên kết chúng với lượt khám và viện phí, đồng thời giữ được nguồn, phiên bản và lịch sử xử lý.

> **Phạm vi:** Toàn bộ cơ sở, người bệnh, mã hồ sơ, ngày, dịch vụ, quyết định và số tiền dưới đây đều giả lập. “Bên bảo hiểm” chỉ là nhãn bên chi trả trong mô hình học tập. Bài không xác định quyền lợi hay điều kiện được hưởng ngoài đời; không nêu luật, mức hưởng, thủ tục gửi hồ sơ, tư vấn tài chính hoặc pháp lý; không hướng dẫn chẩn đoán hay điều trị. Không sử dụng dữ liệu thật và không thực hiện thu, chi hoặc giao dịch thật.

| Lớp dữ liệu | Câu hỏi vận hành | Đầu vào được cung cấp | Không được suy diễn |
|---|---|---|---|
| Hồ sơ bảo hiểm | Đang ghi nhận quan hệ bảo hiểm nào, của ai, với nguồn nào? | Mã hồ sơ, người thụ hưởng, bên chi trả, mã tham chiếu, phiên bản | Có hồ sơ không đồng nghĩa đang có hiệu lực hoặc dịch vụ được chi trả |
| Thông tin hiệu lực | Nguồn xác nhận gì về hồ sơ tại mốc thời gian cụ thể? | Khoảng thời gian, trạng thái xác nhận, thời điểm được xét, nguồn và phiên bản | Nằm trong khoảng ngày không tự tạo quyền lợi dịch vụ; thiếu thông tin không phải hết hiệu lực |
| Quyết định theo dịch vụ | Nguồn xác nhận gì cho dòng dịch vụ và ngữ cảnh cụ thể? | Tham chiếu dòng dịch vụ, mục đích phản hồi, kết luận hành chính, khoản từng bên chịu nếu đã có | Một dòng được phân bổ không kéo theo các dòng khác; chưa biết không phải từ chối |

Ở đây, cả ba lớp đều là **đầu vào hành chính từ nguồn được phân quyền**. Hệ thống học tập lưu và đối chiếu chúng; không tự suy ra quyền lợi từ tuổi, tên gói, mã dịch vụ, kết quả chuyên môn hoặc một tỷ lệ tự đặt.

Một hồ sơ có thể có nhiều phiên bản thông tin hiệu lực. Một phiên bản hồ sơ có thể được nhiều quyết định theo dịch vụ tham chiếu. Vì vậy, việc giữ ba lớp riêng không có nghĩa chúng không liên quan, mà là không dùng một lớp thay cho kết luận của lớp khác.

### 1.1. Mốc tham chiếu về khái niệm dữ liệu

Trong HL7 FHIR R4, `Coverage` mô tả các định danh và thông tin cấp cao của quan hệ bảo hiểm; tài nguyên có các trường trạng thái, người thụ hưởng và khoảng thời gian. Đây là cơ sở tham khảo để phân biệt một hồ sơ nhận diện với kết quả xử lý quyền lợi. [HL7 FHIR R4: Coverage](https://hl7.org/fhir/R4/coverage.html)

FHIR cũng tách phản hồi về hiệu lực và thông tin quyền lợi trong `CoverageEligibilityResponse` khỏi phản hồi xử lý theo dịch vụ trong `ClaimResponse`. Không được hiểu tên tài nguyên hoặc việc đã có phản hồi là bằng chứng đã thanh toán. [HL7 FHIR R4: CoverageEligibilityResponse](https://hl7.org/fhir/R4/coverageeligibilityresponse.html), [HL7 FHIR R4: ClaimResponse](https://hl7.org/fhir/R4/claimresponse.html)

Các bảng và trạng thái trong bài là **mô hình nghiệp vụ giả lập**, không phải bộ trường bắt buộc, mã chuẩn FHIR hay cấu hình tích hợp cho một hệ thống thực tế.

## 2. Đặt thông tin bảo hiểm vào đúng chuỗi đối tượng y tế

Trước khi phân tích quyền lợi, phải biết khoản đang xem thuộc người bệnh, lượt khám và dòng dịch vụ nào.

| Đối tượng | Vai trò | Ví dụ giả lập | Ranh giới cần giữ |
|---|---|---|---|
| Hồ sơ người bệnh | Định danh hành chính và liên kết lịch sử | `NB-DEMO-01` | Không phải hồ sơ bảo hiểm; một người có thể có nhiều quan hệ bảo hiểm |
| Lịch hẹn | Dự kiến đến cơ sở tại một thời điểm | `HEN-DEMO-01` | Chưa khẳng định đã có lượt khám, dịch vụ hay khoản phải thu |
| Lượt khám | Một lần tiếp nhận và điều phối công việc | `LK-DEMO-01` | Không dùng mã lịch hẹn thay mã lượt khám |
| Chỉ định dịch vụ | Ghi nhận dịch vụ được người có thẩm quyền yêu cầu | `CD-DEMO-01` | Không phải kết quả và không tự chứng minh dịch vụ đã hoàn tất |
| Dòng dịch vụ | Đơn vị vận hành được theo dõi riêng và liên kết khoản phí | `DV-DEMO-A` | Cần mã lần phát sinh, không chỉ mã loại dịch vụ trong danh mục |
| Kết quả | Đầu ra có trạng thái và phiên bản | `KQ-DEMO-A/v1` | Không phải quyết định bên nào chịu tiền |
| Hồ sơ bảo hiểm | Quan hệ hành chính với bên chi trả | `HSBH-DEMO-01/v1` | Không thay hồ sơ người bệnh hay lượt khám |
| Quyết định theo dịch vụ | Thông tin bên chi trả cung cấp cho ngữ cảnh đã định | `QD-DEMO-A/v1` | Không được sao chép sang dòng dịch vụ khác |
| Phân bổ và thu/hoàn | Theo dõi phần từng bên chịu và biến động tiền giả lập | `PB-DEMO-A/v1`, `THU-DEMO-01` | Nghĩa vụ, khoản đã thu và khoản còn lại là ba số khác nhau |

Một lịch hẹn bị đặt trùng không tạo ra hai lần quyền lợi. Một lượt khám có hai chỉ định không mặc nhiên có hai kết quả. Một hồ sơ người bệnh được hợp nhất không làm các quan hệ bảo hiểm tự hợp nhất.

```mermaid
flowchart LR
    NB[Hồ sơ người bệnh] --> HEN[Lịch hẹn]
    HEN --> LK[Lượt khám khi đã tiếp nhận]
    LK --> CD[Chỉ định dịch vụ]
    CD --> DV[Dòng dịch vụ]
    DV --> KQ[Kết quả có phiên bản]
    NB --> BH[Hồ sơ bảo hiểm có phiên bản]
    BH --> HL[Thông tin hiệu lực theo mốc xét]
    BH --> QD[Quyết định theo dịch vụ từ nguồn có thẩm quyền]
    DV --> QD
    HL -. đối chiếu ngữ cảnh .-> QD
    QD --> PB[Phân bổ giả lập có căn cứ]
    DV --> PB
    PB --> SO[Theo dõi nghĩa vụ và thu hoàn riêng]
```

Mũi tên đối chiếu không có nghĩa “hiệu lực sinh ra quyết định chi trả”. Hệ thống chỉ so ngữ cảnh để phát hiện bản ghi thiếu, khác phiên bản hoặc không cùng mốc xét. Quyết định vẫn phải là đầu vào riêng.

## 3. Hồ sơ bảo hiểm: nhận diện đúng trước khi sử dụng

Trong mô hình này, hồ sơ bảo hiểm là tập thông tin hành chính ghi nhận một quan hệ giữa người thụ hưởng và bên chi trả. Hồ sơ có thể đã được lưu nhưng chưa đủ thông tin để dùng trong một lượt khám.

Ví dụ:

| Thuộc tính | Giá trị giả lập | Ý nghĩa |
|---|---|---|
| Mã nội bộ | `HSBH-DEMO-01` | Nhận diện bản ghi trong cơ sở giả lập |
| Phiên bản | `v1` | Phân biệt các lần thay đổi nội dung |
| Hồ sơ người bệnh liên kết | `NB-DEMO-01` | Chủ thể đang được gắn với quan hệ này |
| Bên chi trả | `BCT-DEMO-X` | Đơn vị giả lập chịu trách nhiệm cung cấp quyết định |
| Tham chiếu nguồn | `NGUON-DEMO-X/HS-01` | Truy ngược về bản ghi nguồn đã được phân quyền |
| Trạng thái bản ghi | `DANG_LUU` | Trạng thái quản lý nội bộ, không phải kết luận quyền lợi |
| Mức xác nhận liên kết chủ thể | `DA_XAC_NHAN` | Đã có xác nhận hành chính cho việc liên kết trong tình huống |
| Người và thời điểm ghi nhận | `VT-TIEPNHAN-01`, `T0` | Phục vụ truy vết thao tác |

**Không lấy trùng tên hoặc trùng mã nhập tay làm chứng cứ duy nhất về cùng chủ thể.** Nếu liên kết chủ thể còn bất nhất, ghi trạng thái cần đối chiếu và giữ bản gốc; không chuyển quyết định của người này sang người khác để làm màn hình đủ dữ liệu.

Khi nguồn đính chính mã hồ sơ, tạo phiên bản mới kèm lý do và tham chiếu phiên bản trước. Các phân bổ đã ghi vẫn cần biết chúng dựa trên `v1` hay `v2`. Chỉ đổi nhãn hiển thị sang “mới nhất” mà xóa căn cứ cũ sẽ khiến không thể giải thích số đã ghi trước đó.

## 4. Thời hạn hiệu lực: luôn phải đi kèm mốc xét

### 4.1. Ba thời điểm không nên dùng thay nhau

- **Thời điểm nghiệp vụ được xét:** ngày/giờ mà thông tin hiệu lực hoặc quyết định đang nói đến.
- **Thời điểm nguồn phát hành:** khi nguồn tạo thông tin đó.
- **Thời điểm hệ thống ghi nhận:** khi cơ sở nhận và lưu bản ghi.

Trong một ví dụ giả lập, nguồn xác nhận hiệu lực cho ngày `10/06/2031`, phát hành thông tin vào `11/06/2031`, cơ sở ghi nhận vào `12/06/2031`. Ba mốc này không mâu thuẫn chỉ vì khác nhau. Nhưng không được lấy ngày ghi nhận `12/06` làm ngày dịch vụ hoặc âm thầm viết lại hiệu lực tại `10/06`.

### 4.2. Khoảng ngày là dữ kiện, không phải kết luận hưởng

Giả sử bản ghi nguồn `HL-DEMO-01/v1` cung cấp:

```text
coverageRef       = HSBH-DEMO-01/v1
periodStart       = 01/06/2031 00:00 +07:00
periodEnd         = 01/07/2031 00:00 +07:00
boundaryConvention= [start, end) chỉ dùng trong bài tập
referenceTime     = 10/06/2031 09:00 +07:00
sourceConclusion  = XAC_NHAN_HIEU_LUC_TAI_MOC_XET
sourceRef         = NGUON-DEMO-X/HL-01/v1
```

Quy ước nửa kín `[start, end)` nghĩa là nhận mốc đầu, không nhận mốc cuối. Quy ước này được cung cấp riêng cho dữ liệu giả lập, không phải cách diễn giải thời hạn của mọi sản phẩm bảo hiểm.

Bộ đối chiếu có thể nhận ra `referenceTime` nằm trong khoảng nguồn cung cấp. Kết quả đó chỉ là **đối chiếu thời gian**. Nó không cho biết `DV-DEMO-A` có được phân bổ khoản nào hay không.

Nếu lịch hẹn dời sang `02/07/2031` nhưng thông tin nguồn chỉ xét cho `10/06/2031`, đánh dấu đầu vào cũ không cùng ngữ cảnh để chờ đối chiếu có thẩm quyền. Không tự ghi “từ chối toàn bộ”, không tự chuyển phần chưa xác định sang người bệnh và không dùng bài học này để quyết định có thực hiện dịch vụ chuyên môn hay không.

### 4.3. Những trạng thái cần giữ khác nhau

| Trạng thái mô hình | Ý nghĩa hành chính | Cách hiển thị và lưu |
|---|---|---|
| `CHUA_CO_THONG_TIN` | Chưa nhận thông tin hiệu lực cho mốc xét | Để kết luận trống, ghi rõ đang thiếu đầu vào |
| `CHO_DOI_CHIEU` | Có thông tin nhưng khác chủ thể, mốc xét hoặc phiên bản | Giữ dữ kiện nhận được, nêu điểm bất nhất |
| `DA_CO_XAC_NHAN` | Có kết luận nguồn khớp ngữ cảnh | Hiển thị nội dung nguồn cùng phạm vi và phiên bản |
| `NGUON_XAC_NHAN_KHONG_HIEU_LUC` | Nguồn đã cung cấp kết luận cụ thể cho mốc xét | Ghi đúng nội dung và căn cứ; không suy ra từ chối từng dịch vụ |
| `BI_THAY_THE` | Có bản xác nhận mới thay bản này | Giữ bản cũ để đọc lại lịch sử |

Không dùng một trường Boolean mặc định `false` để chứa cả “không hiệu lực”, “chưa hỏi được”, “không cùng ngày” và “lỗi nhận dữ liệu”. Những tình trạng đó cần được phân biệt ngay cả khi màn hình tóm tắt chỉ hiện một nhãn ngắn.

## 5. Quyền lợi theo dịch vụ: cần đúng dòng, đúng phạm vi, đúng nguồn

Trong bài, “quyền lợi của dịch vụ” được biểu diễn bằng **bản ghi quyết định hành chính theo dòng dịch vụ đã được nguồn có thẩm quyền cung cấp**. Nó không phải phép tính do người học tự thiết kế để xác định quyền lợi thực tế.

Một quyết định cần đủ ngữ cảnh để không bị dùng nhầm:

| Nhóm | Dữ liệu cần mô hình hóa trong bài tập | Lý do |
|---|---|---|
| Nhận diện | Mã quyết định, phiên bản, mã nguồn và thời điểm nhận | Phân biệt phản hồi mới, phản hồi lặp và bản thay thế |
| Chủ thể | Mã hồ sơ người bệnh, hồ sơ bảo hiểm và phiên bản được tham chiếu | Không gắn quyết định cho sai người hoặc quan hệ bảo hiểm |
| Dịch vụ | Mã lần phát sinh dịch vụ, mã dòng phí, số lượng và phiên bản đầu vào | Hai lần cùng mã danh mục vẫn có thể là hai dòng khác nhau |
| Thời gian | Mốc được xét, phạm vi thời gian của phản hồi nếu nguồn có nêu | Không tái dùng theo ngày ghi nhận tùy ý |
| Mục đích | Ví dụ `THONG_TIN_THAM_KHAO` hoặc `CAN_CU_PHAN_BO_MO_PHONG` do nguồn chỉ rõ | Không biến thông tin tham khảo thành căn cứ ghi số |
| Kết luận | Nội dung quyết định, trạng thái xử lý, lý do nguồn cung cấp | Tách thông điệp lỗi khỏi kết luận từ chối |
| Số tiền | Khoản bên chi trả, khoản người bệnh, phần chưa xác định; đơn vị tiền | Không gộp tiền nghĩa vụ với tiền đã thu |
| Dấu vết | Người ghi nhận, người chấp thuận áp dụng nội bộ, lý do thay thế | Giải thích vì sao một bản quyết định được dùng |

Hai điểm đặc biệt quan trọng:

1. **Trạng thái xử lý xong không nói thay nội dung quyết định.** Một thông điệp được nhận và lưu thành công vẫn có thể chỉ chứa kết quả một phần hoặc thông báo thiếu thông tin.
2. **Có số tiền không có nghĩa đã thu.** `600.000` là khoản bên bảo hiểm chịu trong phân bổ giả lập không chứng minh đã nhận `600.000` tiền mặt/chuyển khoản. Trạng thái thu nhận được theo dõi riêng bằng dữ liệu giả lập khác.

### 5.1. Không ép trạng thái chưa biết thành bằng không

Ví dụ với dòng giá giả lập `400.000`:

| Đầu vào đang có | Bên bảo hiểm | Người bệnh | Phần chưa xác định | Diễn giải đúng |
|---|---:|---:|---:|---|
| Chưa có quyết định theo dòng | Chưa xác định | Chưa xác định | 400.000 | Chưa đủ căn cứ phân bổ |
| Nguồn cung cấp phân bổ 200.000/200.000 | 200.000 | 200.000 | 0 | Đã có phân bổ cho đúng ngữ cảnh |
| Thông điệp lỗi nhận dữ liệu | Chưa xác định | Chưa xác định | 400.000 | Lỗi kỹ thuật không phải từ chối |
| Nguồn có kết luận không phân bổ cho bên bảo hiểm nhưng chưa nêu phần bên khác | 0 theo kết luận nguồn | Chưa xác định | 400.000 | Không tự suy phần người bệnh là 400.000 |

Ở hàng cuối, số `0` có căn cứ cho **một bên** không làm xuất hiện căn cứ cho bên còn lại. Nếu mô hình cần biết trách nhiệm của từng bên, phải có đầu vào phù hợp cho trách nhiệm đó. “Phần chưa xác định” là trạng thái nghiệp vụ cần giải quyết, không phải khoản nợ mặc định của người bệnh.

### 5.2. Phạm vi của một quyết định không lan sang cả lượt khám

Một quyết định cho `DV-DEMO-A/v1` không tự áp dụng cho:

- `DV-DEMO-B/v1` cùng lượt khám;
- một lần phát sinh mới của cùng loại dịch vụ;
- `DV-DEMO-A/v2` khi số lượng hoặc ngữ cảnh đã thay đổi;
- hồ sơ bảo hiểm khác sau khi đổi thông tin;
- kết quả đã điều chỉnh nếu chưa biết quyết định cũ còn phù hợp ngữ cảnh nào.

Thay đổi có thể không làm thay đổi số tiền. Tuy nhiên, “không đổi tiền” vẫn phải được giải thích bằng dữ liệu và xác nhận phù hợp, không phải do hệ thống bỏ qua sự kiện thay đổi.

## 6. Luồng xử lý đầu vào hành chính trong mô hình

Luồng dưới đây bắt đầu khi cơ sở **đã có các đầu vào giả lập được cung cấp**. Nó không mô tả thủ tục nộp hồ sơ, xin quyền lợi hay liên hệ với tổ chức bảo hiểm thực tế.

```mermaid
flowchart TD
    A[Nhận đầu vào giả lập từ nguồn được phân quyền] --> B{Khớp chủ thể và tham chiếu?}
    B -->|Không hoặc chưa rõ| C[Giữ trạng thái chờ đối chiếu và lưu lý do]
    B -->|Có| D[Đối chiếu mốc xét và phiên bản hiệu lực]
    D --> E{Có quyết định đúng dòng và phạm vi?}
    E -->|Chưa có hoặc bất nhất| C
    E -->|Có| F{Mục đích cho phép dùng làm căn cứ phân bổ mô phỏng?}
    F -->|Không| G[Lưu thông tin tham khảo, chưa ghi phân bổ xác nhận]
    F -->|Có| H[Ghi phân bổ theo nội dung được cung cấp]
    H --> I[Theo dõi nghĩa vụ, thu và hoàn bằng các bản ghi riêng]
    I --> J{Có thay đổi hoặc bản thay thế?}
    J -->|Có| K[Tạo phiên bản và tác vụ đối chiếu, giữ lịch sử cũ]
    K --> B
    J -->|Không| L[Duy trì trạng thái và dấu vết]
```

Các trạng thái “chờ” ở đây chỉ áp dụng cho công việc dữ liệu hoặc phân bổ trong hệ thống giả lập. Chúng không phải chỉ thị trì hoãn tiếp nhận hoặc quyết định chuyên môn. Luồng xử lý chuyên môn nằm ngoài phạm vi bài.

### 6.1. Chốt bản nào đã được sử dụng

Khi ghi một phân bổ, lưu cụ thể:

```text
allocationRef    = PB-DEMO-A/v1
patientRef       = NB-DEMO-01
encounterRef     = LK-DEMO-01
serviceLineRef   = DV-DEMO-A/v1
coverageRef      = HSBH-DEMO-01/v1
validityRef      = HL-DEMO-01/v1
decisionRef      = QD-DEMO-A/v1
appliedBy        = VT-PHANBO-01
appliedAt        = T1
purpose          = DOI_CHIEU_NOI_BO_GIA_LAP
```

Không chỉ lưu `decisionRef = latest`. Nếu `QD-DEMO-A/v2` đến sau, bản `PB-DEMO-A/v1` vẫn phải chỉ ra nó từng dựa vào `v1`.

Cặp `(nguồn, mã thông điệp, phiên bản)` dùng làm khóa chống tiếp nhận lặp trong mô hình. Nhận lại cùng bản không tạo thêm khoản phân bổ. Nếu cùng khóa nhưng nội dung khác, giữ lại dấu vết bất nhất để người được phân quyền đối chiếu, không âm thầm ghi đè.

## 7. Sản phẩm mẫu: có hồ sơ không có nghĩa mọi dòng đã rõ quyền lợi

### 7.1. Dữ kiện cố định của tình huống

Cơ sở giả lập `CS-DEMO-01` tiếp nhận `NB-DEMO-01` theo `HEN-DEMO-01`, tạo lượt khám `LK-DEMO-01`. Các dòng dịch vụ chỉ mang mã A, B, không có nội dung chuyên môn.

- `HSBH-DEMO-01/v1` liên kết đúng người bệnh và bên chi trả `BCT-DEMO-X`, đã có xác nhận hành chính cho liên kết chủ thể.
- `HL-DEMO-01/v1` được nguồn cung cấp với mốc xét `10/06/2031 09:00 +07:00`, khớp dữ kiện hiệu lực ở mục 4.
- Giá và số lượng dưới đây do bộ dữ liệu giả lập cung cấp; mỗi dòng có số lượng 1, không có thuế, giảm giá, bên trả khác hoặc phí bổ sung trong bài tập.
- Các quyết định ghi rõ mục đích `CAN_CU_PHAN_BO_MO_PHONG`; không phải thông tin tham khảo hoặc hứa hẹn thanh toán thật.
- Không có công nợ hay số dư từ lượt khác. Những số tiền trong ca chỉ phục vụ đối chiếu ca này.

| Dòng dịch vụ | Giá trị giả lập | Trạng thái tại T1 |
|---|---:|---|
| `DV-DEMO-A/v1` | 600.000 đồng | Đã có `QD-DEMO-A/v1` |
| `DV-DEMO-B/v1` | 400.000 đồng | Chưa có quyết định theo dòng |
| **Tổng** | **1.000.000 đồng** | Không được đánh dấu toàn bộ là đã rõ phân bổ |

Tại `T1`, nguồn đã cung cấp `QD-DEMO-A/v1`: bên bảo hiểm chịu `400.000`, người bệnh chịu `200.000` cho riêng dòng A. Dòng B chưa được xác định.

| Chỉ tiêu tại T1 | Giá trị |
|---|---:|
| Bên bảo hiểm đã được xác nhận trong mô hình | 400.000 |
| Người bệnh đã được xác nhận trong mô hình | 200.000 |
| Chưa xác định | 400.000 |
| Tổng kiểm tra | 1.000.000 |

Không hiển thị “người bệnh chịu 600.000” bằng cách cộng phần chưa rõ của B vào `200.000` của A. Cũng không hiển thị B là bị từ chối. Màn hình phải giúp người đọc phân biệt khoản đã có căn cứ và khoản chưa xác định.

### 7.2. Từ đầu vào đến phân bổ đủ hai dòng

Tại `T2`, nguồn cung cấp `QD-DEMO-B/v1` khớp chủ thể, dòng B, phiên bản và mốc xét: bên bảo hiểm chịu `200.000`, người bệnh chịu `200.000`. Vai trò phân bổ kiểm tra tham chiếu và ghi bản `PB-DEMO-B/v1`.

| Dòng | Giá trị | Bên bảo hiểm theo quyết định | Người bệnh theo quyết định | Chưa xác định |
|---|---:|---:|---:|---:|
| A | 600.000 | 400.000 | 200.000 | 0 |
| B | 400.000 | 200.000 | 200.000 | 0 |
| **Tổng T2** | **1.000.000** | **600.000** | **400.000** | **0** |

Đây là số được **cung cấp trực tiếp** trong tình huống, không phải kết quả áp dụng một tỷ lệ bảo hiểm chung. Tỷ lệ của A và B khác nhau cũng không cho phép suy ra quy tắc cho dòng C.

Tại `T3`, sổ thu giả lập ghi đã thu người bệnh `400.000`, phân định A `200.000`, B `200.000`; chưa thu bên bảo hiểm. Khi đó:

```text
Nghĩa vụ theo phân bổ: 1.000.000 = 600.000 bên bảo hiểm + 400.000 người bệnh
Đã thu giả lập:         400.000 = 0 bên bảo hiểm + 400.000 người bệnh
Còn theo dõi:           600.000 = 600.000 bên bảo hiểm + 0 người bệnh
```

“Bên bảo hiểm chịu 600.000” và “đã nhận 600.000 từ bên bảo hiểm” vẫn là hai phát biểu khác nhau.

### 7.3. Nhánh hủy dịch vụ B sau khi đã thu phần người bệnh

Tại `T4`, bộ dữ liệu cung cấp đầy đủ các sự kiện giả lập sau, không yêu cầu người học tự quyết định điều kiện hủy hoặc hoàn:

1. Vai trò có thẩm quyền đã chấp thuận hủy dòng B trước khi thực hiện; chưa có kết quả B.
2. Nguồn có thẩm quyền cung cấp bản điều chỉnh `QD-DEMO-B/v2`, thay `v1`, đưa phần nghĩa vụ của cả hai bên cho B về `0` do dòng bị hủy trong ca này.
3. Bản điều chỉnh giá trị dòng B là `-400.000`; không xóa dòng gốc.
4. Sổ hoàn giả lập đã được phê duyệt và ghi nhận hoàn `200.000` cho người bệnh, tham chiếu đúng phần thu của B tại `T3`.

Kết quả đối chiếu **sau khi cả bốn sự kiện đã có**:

| Chỉ tiêu | Trước hủy | Điều chỉnh trong ca | Sau hủy và hoàn đã ghi nhận |
|---|---:|---:|---:|
| Giá trị dịch vụ ròng | 1.000.000 | -400.000 | 600.000 |
| Nghĩa vụ bên bảo hiểm | 600.000 | -200.000 | 400.000 |
| Nghĩa vụ người bệnh | 400.000 | -200.000 | 200.000 |
| Tiền đã thu người bệnh trừ hoàn | 400.000 | -200.000 | 200.000 |
| Tiền đã thu bên bảo hiểm | 0 | 0 | 0 |
| Khoản bên bảo hiểm còn theo dõi | 600.000 | -200.000 | 400.000 |

Có ba biến động khác nhau: giảm giá trị dịch vụ, giảm phần từng bên chịu và ghi hoàn tiền người bệnh giả lập. Không hoàn `200.000` cho bên bảo hiểm vì trong ca chưa nhận khoản tiền nào từ bên đó. Không hoàn cả giá trị B `400.000` cho người bệnh vì phần đã thu của người bệnh cho B chỉ là `200.000`.

Nếu mới có chấp thuận hủy mà thiếu bản điều chỉnh nguồn, phần phân bổ liên quan mang trạng thái chờ đối chiếu, không giả lập rằng nguồn đã phản hồi. Nếu đã phê duyệt hoàn nhưng chưa có bản ghi hoàn hoàn tất, màn hình phải hiện “hoàn đang chờ”, không báo tiền thu ròng đã giảm. Những số cuối bảng chỉ đúng cho trạng thái hoàn tất đã nêu.

### 7.4. Điểm thiết kế và điều kiện chấp nhận của ca

| Lựa chọn thiết kế | Vì sao chọn | Cách thể hiện trong sản phẩm |
|---|---|---|
| Tách ba lớp và lưu tham chiếu có phiên bản | Có hồ sơ hoặc xác nhận hiệu lực chưa trả lời ai chịu tiền cho B | Mỗi phân bổ nối đến đúng `coverageRef`, `validityRef`, `decisionRef` và dòng phát sinh |
| Hiển thị riêng phần chưa xác định | Tránh để một ô tiền mặc định bằng 0 tạo kết luận sai | T1 có `400.000` chưa xác định; số đã xác định cho người bệnh vẫn chỉ là `200.000` |
| Tách nghĩa vụ khỏi sổ thu/hoàn | Quyết định nguồn không phải chứng cứ chuyển tiền | T2 đã rõ nghĩa vụ nhưng T3 bên bảo hiểm vẫn chưa nộp tiền trong mô hình |
| Giữ gốc và ghi điều chỉnh có chống lặp | Có thể giải thích trạng thái trước/sau hủy và tránh giảm tiền hai lần | T4 nối quyết định B `v2`, điều chỉnh phí, phê duyệt và bản hoàn về đúng B `v1` |

Bộ điều kiện chấp nhận cho đầu ra của ca:

- Tại T1, tổng ba nhóm đã xác định cho bảo hiểm, đã xác định cho người bệnh và chưa xác định bằng `1.000.000`; không có trạng thái từ chối của B do thiếu phản hồi.
- Tại T2, mỗi phân bổ tham chiếu đúng quyết định theo dòng; không có một tỷ lệ chung áp cho cả lượt khám.
- Tại T3, tiền đã thu và nghĩa vụ được hiển thị riêng; bên bảo hiểm vẫn có số đã thu bằng `0`.
- Tại T4, bản gốc B vẫn đọc được cùng các bản điều chỉnh và hoàn tham chiếu; không thay lịch sử T2 bằng trạng thái cuối.
- Gửi lặp lại `QD-DEMO-B/v2` không giảm nghĩa vụ thêm lần nữa; ghi nhận lại cùng bản hoàn không tạo khoản hoàn thứ hai.
- Người không có quyền phân bổ không thể sửa các con số nguồn cung cấp dù có quyền xem lịch hẹn.

### 7.5. Kiểm thử đầu ra theo từng trạng thái

Các bảng T1–T4 và bộ kiểm thử dưới đây là sản phẩm phân tích hoàn chỉnh cho **ca giả lập này**, không phải công thức xác định quyền lợi bên ngoài bài.

| Mã | Cho trước (Given) | Khi (When) | Kết quả phải quan sát được (Then) |
|---|---|---|---|
| AC-01 | T1 có quyết định A, chưa có quyết định B | Mở tổng hợp lượt khám | Hiện `400.000` bảo hiểm đã xác định, `200.000` người bệnh đã xác định, `400.000` chưa xác định; B không mang nhãn từ chối |
| AC-02 | Đã có đầu vào B khớp ở T2 nhưng chưa ghi khoản thu nào | Ghi phân bổ B rồi đọc tổng hợp | Nghĩa vụ `600.000/400.000`, chưa xác định `0`; tiền đã thu vẫn `0/0` |
| AC-03 | T3 đã thu người bệnh `400.000`, sau đó đủ các bản điều chỉnh T4 nhưng bản hoàn mới được phê duyệt | Đọc màn hình trước khi có sự kiện hoàn hoàn tất | Hiện nghĩa vụ mới `400.000/200.000`, tiền thu người bệnh vẫn `400.000`, khoản hoàn `200.000` đang chờ; không gọi `200.000` là tiền thu ròng đã hoàn tất |
| AC-04 | Đủ cả bốn sự kiện T4, khoản hoàn đã hoàn tất | Đối chiếu số cuối và mở lịch sử | Giá trị ròng `600.000`, nghĩa vụ `400.000/200.000`, thu ròng người bệnh `200.000`; đọc lại được các bản trước hủy |
| AC-05 | AC-04 đã đạt, cùng khóa nguồn/thông điệp/phiên bản và cùng nội dung được gửi lại | Nhận lặp quyết định B `v2` hoặc bản ghi hoàn | Số cuối không đổi; chỉ có một tác động phân bổ/hoàn cho mỗi sự kiện được chấp nhận |
| AC-06 | Vai trò điều phối chỉ có quyền lịch, không có quyền phân bổ | Thử xem hoặc sửa nội dung phân bổ ngoài phạm vi được giao | Chặn truy cập hoặc sửa tương ứng, có nhật ký kết quả; không tự cấp quyền do cùng lượt khám |

## 8. Những biến động dễ làm liên kết bảo hiểm sai

### 8.1. Đặt trùng lịch hẹn

`HEN-DEMO-01` và `HEN-DEMO-02` cùng người bệnh, cùng khung thời gian là tín hiệu cần đối chiếu theo quy tắc đặt lịch giả lập. Nó không tự chứng minh đã có hai lượt khám hoặc hai lần phát sinh dịch vụ.

Sau khi vai trò điều phối chấp thuận giữ một lịch và hủy một lịch, hệ thống giữ liên kết lịch sử. Không sao chép quyết định theo dòng từ lịch được giữ sang một dòng dịch vụ mới. Việc phát hiện trùng lịch là bài toán điều phối, không phải quyết định được hưởng hay không được hưởng.

### 8.2. Hợp nhất hồ sơ người bệnh trùng

Hai hồ sơ `NB-DEMO-01` và `NB-DEMO-02` có vẻ cùng người không đủ để tự hợp nhất. Trong bài tập, chỉ xử lý hợp nhất sau khi có phê duyệt hành chính do người được phân quyền cung cấp.

Dữ liệu cần giữ gồm hồ sơ được giữ, hồ sơ cũ, quyết định phê duyệt, lý do, người thực hiện và bảng liên kết trước/sau. Các hồ sơ bảo hiểm vẫn được nhận diện riêng. Không cộng hạn mức, không ghép quyền lợi và không chuyển căn cứ phân bổ chỉ vì hai hồ sơ người bệnh đã về một mã quản lý.

Một quyết định cũ vẫn tham chiếu chủ thể và phiên bản tại thời điểm nó được sử dụng. Bảng ánh xạ giúp truy vết về chủ thể được giữ; việc xác nhận dùng lại quyết định trong ngữ cảnh mới là đầu vào hành chính khác, không phải hệ quả tự động của thao tác hợp nhất.

### 8.3. Điều chỉnh kết quả có lưu vết

Giả sử dòng A đã có `KQ-DEMO-A/v1`, sau đó người có thẩm quyền cung cấp bản điều chỉnh `KQ-DEMO-A/v2`. Hệ thống giữ `v1`, liên kết `v2` thay thế bản trước, ghi lý do và dấu vết phát hành. Bài không xem hoặc diễn giải nội dung chuyên môn của kết quả.

Không tự đổi khoản bên bảo hiểm chịu dựa trên nội dung kết quả. Nếu sự kiện điều chỉnh làm phát sinh nhu cầu đối chiếu dữ liệu hành chính, tạo tác vụ tương ứng, giữ các căn cứ cũ, chờ đầu vào được phép. Nếu không có thay đổi phân bổ được cung cấp, không tự tạo bản điều chỉnh tiền.

FHIR `Provenance` là tài liệu tham khảo cho việc ghi nhận hoạt động tạo hoặc sửa một phiên bản và các chủ thể tham gia. Nhật ký truy cập là nhu cầu khác với lịch sử nguồn gốc phiên bản; bài cần cả dấu vết nội dung lẫn dấu vết sử dụng. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html)

## 9. Quyền truy cập và trách nhiệm giữa các vai trò

Quyền được đọc hồ sơ không đồng nghĩa quyền đưa ra kết luận quyền lợi. Ma trận sau là phân quyền **đề xuất cho cơ sở giả lập**, không mô tả chức danh hoặc quy định ngoài đời.

| Vai trò giả lập | Được làm trong phạm vi nhiệm vụ | Không được làm |
|---|---|---|
| Tiếp nhận | Xem nhận diện tối thiểu, ghi nhận hồ sơ nguồn và trạng thái chờ đối chiếu | Tự sửa kết luận nguồn hoặc tạo khoản bên bảo hiểm chịu |
| Điều phối lịch | Xem lịch và thông tin liên hệ tối thiểu phục vụ điều phối | Xem toàn bộ quyết định tiền hoặc kết quả chỉ vì có quyền đặt lịch |
| Đối chiếu bảo hiểm | Xem các tham chiếu cần thiết, ghi nhận đầu vào và điểm bất nhất | Tự ban hành quyết định thay nguồn hoặc sửa bản gốc không lưu phiên bản |
| Phân bổ viện phí | Dùng quyết định đúng phạm vi để ghi phân bổ giả lập, tách phần chưa rõ | Chuyển khoản chưa rõ sang người bệnh theo mặc định |
| Thu/hoàn giả lập | Xem phần tiền cần xử lý và tham chiếu phê duyệt | Đổi quyền lợi, tự phê duyệt và thực hiện cùng một khoản hoàn |
| Người phê duyệt hành chính | Chấp thuận các thay đổi nội bộ thuộc phạm vi được giao | Dùng phê duyệt nội bộ thay quyết định của bên chi trả |
| Kiểm tra được phân quyền | Đọc chuỗi phiên bản và nhật ký cần thiết | Sửa lịch sử, xuất dữ liệu rộng hơn mục đích kiểm tra |

Nhật ký cần ghi ai, thao tác gì, vào lúc nào, trên đối tượng/phiên bản nào, vì mục đích gì và kết quả thao tác. Việc xem, xuất hoặc thay đổi liên kết nhạy cảm cũng cần dấu vết. Không chép toàn bộ dữ liệu bảo hiểm hay kết quả vào nhật ký kỹ thuật nếu không cần cho mục đích truy vết.

Trong ca T4, người phê duyệt hoàn và người ghi nhận hoàn là hai vai trò khác nhau. Cơ chế này giúp kiểm soát thao tác nội bộ nhưng không biến phê duyệt hoàn thành kết luận quyền lợi từ bên bảo hiểm.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả vận hành | Cách sửa |
|---|---|---|
| Có mã bảo hiểm thì đánh dấu “được chi trả” | Tạo kỳ vọng không có căn cứ theo dịch vụ | Tách hồ sơ, hiệu lực và quyết định theo dòng |
| Ngày hiện tại trong hạn nên dùng cho mọi lần khám | Dùng sai mốc xét | Lưu mốc xét, ngày nguồn phát hành và ngày ghi nhận riêng |
| Lỗi nhận dữ liệu được lưu thành “không được hưởng” | Biến lỗi kỹ thuật thành kết luận quyền lợi | Giữ trạng thái lỗi/thiếu đầu vào, không tạo kết luận từ chối |
| Không có quyết định thì người bệnh chịu toàn bộ | Gán trách nhiệm không có đầu vào xác nhận | Hiển thị phần chưa xác định và lý do |
| Một dòng đã có quyết định thì cả lượt đều rõ | Phân bổ nhầm giữa các dịch vụ | Khóa theo mã lần phát sinh và phiên bản dòng |
| Bản mới đến thì ghi đè toàn bộ bản cũ | Không giải thích được số đã dùng trước đó | Lưu phiên bản và quan hệ thay thế |
| Hồ sơ người bệnh trùng thì cộng quyền lợi | Ghép sai quan hệ bảo hiểm | Giữ từng quan hệ, yêu cầu xác nhận hành chính riêng |
| Hủy dòng là xóa luôn phân bổ và thu | Mất căn cứ đối chiếu và hoàn | Giữ gốc, ghi điều chỉnh nghĩa vụ và thu/hoàn riêng |
| Kết quả điều chỉnh thì tự đổi tiền | Suy diễn từ thông tin chuyên môn | Chỉ thay phân bổ theo đầu vào hành chính có thẩm quyền |
| Quyết định có khoản tiền thì báo đã thanh toán | Nhầm nghĩa vụ với dòng tiền | Theo dõi đã thu và phần còn lại độc lập |

## Bài thực hành

Mỗi bài dưới đây là một ca độc lập; không cộng số tiền hoặc chuyển quyết định giữa các bài hay từ sản phẩm mẫu sang bài tập.

### Bài 1: phân loại bản ghi

Cùng một lượt khám giả lập có các dữ kiện:

1. `HSBH-DEMO-09/v1` có mã nguồn và người thụ hưởng đã xác nhận.
2. `HL-DEMO-09/v1` xác nhận hiệu lực cho ngày `15/08/2031`.
3. Dịch vụ thực tế trong bộ đề được chuyển từ `15/08` sang `16/08`; chưa có đầu vào mới cho mốc này.
4. `QD-DEMO-09/v1` ghi rõ “thông tin tham khảo” cho một dòng dự kiến tại `15/08`.
5. Giá trị dòng `300.000` được cung cấp nhưng chưa có phân bổ xác nhận cho ngữ cảnh mới.

Hãy lập bảng gồm đối tượng, mốc xét, phiên bản, mức sử dụng được trong ngữ cảnh mới và điểm cần đối chiếu. Giải thích vì sao không thể ghi người bệnh chịu `300.000`, cũng không thể coi phản hồi tham khảo là chứng cứ đã thu tiền.

### Bài 2: kiểm chứng biên thời gian, không tự kết luận quyền lợi

Bộ dữ liệu giả lập độc lập có hồ sơ `HSBH-DEMO-T/v1` đúng chủ thể. Bản hiệu lực `HL-DEMO-T/v1` cung cấp khoảng `[01/09/2031 00:00 +07:00, 01/10/2031 00:00 +07:00)` theo đúng quy ước nửa kín trong bài, chỉ xác nhận nguồn cho mốc `30/09/2031 23:59 +07:00`. Chưa có quyết định theo dòng nào. Ba dòng dịch vụ dự kiến có mốc xét:

| Dòng | Mốc xét | Giá trị giả lập |
|---|---|---:|
| `DV-DEMO-T1/v1` | `01/09/2031 00:00 +07:00` | 100.000 đồng |
| `DV-DEMO-T2/v1` | `30/09/2031 23:59 +07:00` | 150.000 đồng |
| `DV-DEMO-T3/v1` | `01/10/2031 00:00 +07:00` | 200.000 đồng |

Lập ba dòng kết quả gồm: nằm trong khoảng ngày hay không, có đúng mốc đã được nguồn xác nhận hay không, trạng thái căn cứ phân bổ và khoản chưa xác định. Không tạo kết luận “hết hiệu lực” hoặc “từ chối” từ phép so thời gian; yêu cầu đang kiểm chứng dữ liệu, không xác định quyền lợi.

### Bài 3: đối chiếu tiền không tự xác định quyền lợi

Một ca **độc lập với ca xuyên suốt**, không cộng số giữa hai ca, có phân bổ giả lập được nguồn cung cấp:

| Dòng | Giá trị | Bên bảo hiểm | Người bệnh |
|---|---:|---:|---:|
| X | 500.000 | 300.000 | 200.000 |
| Y | 300.000 | 100.000 | 200.000 |

Đã thu giả lập từ người bệnh `400.000`; chưa thu bên bảo hiểm. Sau đó bộ đề cung cấp chấp thuận hủy Y, bản quyết định điều chỉnh nghĩa vụ Y về `0` cho cả hai bên, điều chỉnh dòng phí `-300.000` và bản ghi hoàn người bệnh `200.000` đã hoàn tất.

Hãy xác định tổng giá trị ròng, phần mỗi bên chịu sau điều chỉnh, tiền người bệnh thu ròng và khoản bên bảo hiểm còn theo dõi. Liệt kê các tham chiếu cần có để chứng minh khoản hoàn không bị lặp. Không tự thêm quy tắc hưởng hoặc tỷ lệ ngoài dữ kiện. Kiểm chứng thêm nhánh chỉ có phê duyệt hoàn nhưng chưa có bản ghi hoàn hoàn tất: số tiền thu người bệnh có được giảm ngay không?

### Bài 4: thiết kế dấu vết khi đổi liên kết và điều chỉnh kết quả

Ca độc lập có `NB-DEMO-M1` và `NB-DEMO-M2`. `HSBH-DEMO-M/v1`, `LK-DEMO-M`, `DV-DEMO-M/v1`, `QD-DEMO-M/v1` và `PB-DEMO-M/v1` hiện tham chiếu `NB-DEMO-M2`. Quyết định đúng mục đích giả lập đã được áp dụng trước đó, ghi bên bảo hiểm `120.000`, người bệnh `80.000`; chưa có khoản thu. Phân bổ lưu đúng các tham chiếu phiên bản. Các sự kiện được cung cấp theo thứ tự:

1. Xuất hiện nghi vấn hai hồ sơ người bệnh trùng; chưa có phê duyệt.
2. Nhận phê duyệt hành chính `PD-DEMO-M/v1` của vai trò được phân quyền, xác nhận giữ M1 và liên kết M2 về M1; chưa có đầu vào xác nhận tái dùng quyết định ở ngữ cảnh mới.
3. Nhận `KQ-DEMO-M/v2` thay `KQ-DEMO-M/v1`, có lý do hành chính và người phát hành được phân quyền; không cung cấp nội dung chuyên môn, không cung cấp quyết định tiền mới.
4. Nhận lặp cùng nội dung `KQ-DEMO-M/v2` từ cùng khóa `(NGUON-DEMO-M, MSG-KQ-M, v2)`.

Tạo bảng xử lý bốn sự kiện với cột hành động cho phép, bản gốc cần giữ, tác vụ chờ và tiền được phép thay đổi. Viết ba tiêu chí nghiệm thu cho: không hợp nhất trước phê duyệt; giữ lịch sử phân bổ và chờ xác nhận ngữ cảnh mới; nhận lặp không tạo phiên bản nội dung hay tác động tiền thứ hai. Chỉ rõ vai trò điều phối lịch được biết trạng thái tác vụ nào, và vì sao không được xem toàn bộ kết quả/quyết định tiền để giải quyết nghi vấn.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1.** Bảng đối chiếu tối thiểu:

| Đối tượng | Mốc xét và phiên bản | Sử dụng trong ngữ cảnh mới | Cần đối chiếu |
|---|---|---|---|
| Hồ sơ nhận diện | `HSBH-DEMO-09/v1`; không tự mang kết luận theo ngày dịch vụ | Giữ dữ liệu chủ thể đã có nguồn; không coi là căn cứ chi trả | Liên kết với ngữ cảnh dịch vụ ngày 16/08 và các đầu vào liên quan |
| Thông tin hiệu lực | `HL-DEMO-09/v1`, ngày 15/08/2031 | Không coi là xác nhận cho mốc 16/08 | Thiếu xác nhận phù hợp mốc mới |
| Quyết định theo dòng | `QD-DEMO-09/v1`, dòng dự kiến ngày 15/08, mục đích tham khảo | Lưu để truy vết; không dùng làm phân bổ xác nhận cho dòng ở ngày mới | Khác mốc/ngữ cảnh và không đúng mục đích ghi số |
| Giá trị dòng | `300.000`, đề không cho mã phiên bản dòng mới | Ghi giá trị đã được đề cung cấp, giữ `300.000` chưa xác định | Cần định danh lần phát sinh/phiên bản và căn cứ trách nhiệm theo đúng dòng |

Không tự đặt thêm phiên bản mà đề chưa cho. Không được ghi người bệnh chịu `300.000` vì chưa có đầu vào xác nhận trách nhiệm đó; cũng không có chứng cứ thu. Phản hồi tham khảo không tạo phân bổ và càng không thay thế sổ thu.

**Bài 2.** Phép so khoảng và kết luận nguồn phải là hai cột riêng:

| Dòng | Trong khoảng `[start, end)`? | Đúng mốc nguồn đã xác nhận? | Căn cứ phân bổ | Chưa xác định |
|---|---|---|---|---:|
| T1 | Có, nhận mốc đầu | Không | Chưa có quyết định theo dòng | 100.000 |
| T2 | Có | Có | Vẫn chưa có quyết định theo dòng | 150.000 |
| T3 | Không, loại mốc cuối | Không | Chưa có quyết định theo dòng; cần đối chiếu mốc mới | 200.000 |

Tổng chưa xác định là `450.000` cho riêng bài này. T2 khớp xác nhận thời gian nhưng không vì thế đã rõ bên nào chịu tiền. T3 ngoài khoảng là kết quả so dữ liệu được cung cấp, không phải kết luận từ chối hay xác nhận hết hiệu lực của nguồn cho mốc mới.

**Bài 3.** Trước hủy, giá trị `800.000 = 400.000` bên bảo hiểm `+ 400.000` người bệnh. Sau khi đủ các điều chỉnh và hoàn hoàn tất: giá trị ròng `500.000`; bên bảo hiểm `300.000`; người bệnh `200.000`; tiền người bệnh thu ròng `400.000 - 200.000 = 200.000`; bên bảo hiểm chưa thu nên còn theo dõi `300.000`. Đây là đối chiếu các số đã được đề cho, không suy ra tỷ lệ hưởng mới.

Phải nối được dòng Y, khoản thu phần người bệnh của Y, chấp thuận hủy, điều chỉnh phí, quyết định/phân bổ gốc và điều chỉnh, phê duyệt hoàn, bản ghi hoàn hoàn tất và khóa nguồn/mã sự kiện/phiên bản chống lặp. Nhận lại cùng sự kiện không tạo thêm khoản hoàn. Nếu mới có phê duyệt mà chưa có bản hoàn hoàn tất, tiền thu người bệnh vẫn `400.000`, nghĩa vụ mới `200.000`, khoản hoàn `200.000` ở trạng thái chờ; không báo thu ròng đã xuống `200.000`.

**Bài 4.** Bảng xử lý phù hợp:

| Sự kiện | Hành động cho phép | Bản gốc cần giữ | Tác vụ chờ | Tiền được phép thay đổi |
|---|---|---|---|---|
| 1: nghi vấn trùng | Ghi nhận nghi vấn và giao người có quyền đối chiếu, chưa hợp nhất | M1, M2 và toàn bộ liên kết hiện có | Phê duyệt hợp nhất | Không có |
| 2: nhận `PD-DEMO-M/v1` | Áp dụng ánh xạ M2 về M1 theo đúng phê duyệt, ghi người/thời điểm/lý do | Mã M2 lịch sử, hồ sơ bảo hiểm riêng, quyết định và phân bổ đã dùng | Xác nhận việc sử dụng căn cứ trong ngữ cảnh sau hợp nhất | Không tự đổi `120.000/80.000`; giữ là lịch sử đã ghi, không tuyên bố đã xác nhận cho ngữ cảnh mới |
| 3: nhận kết quả `v2` | Lưu bản thay thế và dấu vết phát hành; giao đối chiếu hành chính nếu cần | Kết quả `v1`, quyết định/phân bổ `v1` | Tác vụ đối chiếu liên quan; chưa có quyết định tiền mới | Không có, vì không được suy từ kết quả chuyên môn |
| 4: nhận lặp cùng khóa và nội dung | Nhận biết đã xử lý, chỉ ghi dấu tiếp nhận lặp khi cần | Chuỗi kết quả chỉ có `v1 → v2` | Không tạo tác vụ tương đương lần hai | Không có |

Ba tiêu chí nghiệm thu: (i) cho trước chỉ có nghi vấn, khi xử lý sự kiện 1 thì M1/M2 chưa bị gộp; (ii) cho trước phê duyệt hợp nhất, khi áp dụng ánh xạ thì vẫn đọc được `PB-DEMO-M/v1 → QD-DEMO-M/v1` cùng chủ thể cũ và tác vụ xác nhận ngữ cảnh mới; (iii) cho trước đã nhận kết quả `v2`, khi nhận lặp cùng khóa/nội dung thì không sinh `v3`, không ghi thêm điều chỉnh tiền và không nhân đôi tác vụ. Nếu cùng khóa nhưng nội dung khác, đó là bất nhất cần đối chiếu, không phải sự kiện lặp được bỏ qua.

Điều phối lịch chỉ thấy thông tin nhận diện và trạng thái tác vụ tối thiểu cần cho việc điều phối trong phạm vi đã cấp, chẳng hạn “đang chờ đối chiếu hành chính”; không cần nội dung kết quả hoặc số tiền để thực hiện nhiệm vụ đó. Không tự cấp quyền rộng hơn vì hai hồ sơ có vẻ cùng người. Nhật ký ghi vai trò, thao tác, đối tượng/phiên bản, thời điểm, mục đích và kết quả, không chép nội dung nhạy cảm thừa.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một cờ `coBaoHiem = true` không đủ thay cho ba lớp dữ liệu của bài?
2. Phản hồi nhận thành công nhưng chỉ chứa lỗi xử lý nói gì về trách nhiệm tiền của từng bên?
3. Nếu nguồn ghi rõ phần bảo hiểm bằng 0 nhưng chưa xác định bên còn lại, có thể tự ghi toàn bộ cho người bệnh không? Vì sao?
4. Vì sao một quyết định cần lưu mục đích phản hồi dù đã có chủ thể và số tiền?
5. Dùng `decisionRef = latest` thay tham chiếu có phiên bản gây khó khăn gì khi đọc lại một phân bổ cũ?
6. Lịch sử nguồn gốc phiên bản và nhật ký truy cập trả lời hai câu hỏi khác nhau nào?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Cờ đó không thể hiện hồ sơ nào, hiệu lực ở mốc nào hoặc quyết định cho dòng dịch vụ nào. Nó dễ biến thông tin nhận diện thành kết luận tiền, trong khi từng lớp có nguồn và phạm vi riêng.
2. Chỉ xác nhận hệ thống đã nhận phản hồi và có lỗi cần xử lý; không có kết luận quyền lợi hợp lệ từ chính lỗi đó. Trách nhiệm tiền còn chưa xác định theo đầu vào hiện có, không chuyển sang từ chối.
3. Không. Số 0 chỉ có căn cứ cho phần bảo hiểm; nếu chưa có đầu vào cho người bệnh thì phần đó vẫn chưa xác định. Không được dùng phép lấy tổng trừ 0 để tự ban hành trách nhiệm cho bên khác.
4. Cùng số tiền có thể chỉ là thông tin tham khảo hoặc có mục đích khác với căn cứ phân bổ giả lập. Lưu mục đích giúp tránh áp dụng phản hồi ngoài phạm vi nguồn cho phép, dù mã người và dòng có khớp.
5. Khi bản mới đến, `latest` không còn chỉ ra bản từng được dùng. Không thể giải thích hoặc tái dựng phân bổ tại thời điểm cũ nếu thiếu mã phiên bản và quan hệ thay thế.
6. Nguồn gốc phiên bản trả lời ai/tác vụ nào tạo hoặc sửa bản dữ liệu này, từ những bản nào; nhật ký truy cập trả lời ai đã xem, xuất hoặc thao tác gì, vào lúc nào và có được phép/thành công hay không. Cần cả hai vì lịch sử sửa không ghi đầy đủ mọi lần sử dụng dữ liệu.

</details>

## Checklist trước khi xuất bản

- [ ] Tách được hồ sơ bảo hiểm, thông tin hiệu lực và quyết định theo dòng, không dùng cờ chung để kết luận quyền lợi.
- [ ] Mỗi phân bổ truy được đúng chủ thể, lượt khám, lần phát sinh dòng dịch vụ và các phiên bản đầu vào đã dùng.
- [ ] Mốc xét, thời điểm phát hành, thời điểm ghi nhận và quy ước biên được ghi riêng, không tự mở rộng phạm vi nguồn xác nhận.
- [ ] Phản hồi tham khảo, thiếu đầu vào và lỗi nhận/xử lý không bị hiển thị thành từ chối hoặc khoản người bệnh mặc định chịu.
- [ ] Kiểm được tổng đã xác định cho từng bên cộng phần chưa xác định bằng giá trị dòng/lượt của cùng trạng thái giả lập.
- [ ] Nghĩa vụ, tiền đã thu, hoàn đang chờ và hoàn đã hoàn tất có trường/trạng thái riêng; không giảm thu ròng chỉ vì mới có phê duyệt hoàn.
- [ ] Ca hủy giữ dòng gốc, điều chỉnh giá trị, quyết định/phân bổ liên quan và bản hoàn tham chiếu đúng khoản thu.
- [ ] Kiểm thử nhận lặp giữ nguyên số cuối; cùng khóa khác nội dung được giữ dấu vết bất nhất để đối chiếu.
- [ ] Nghi vấn trùng lịch không tạo thêm lượt khám/quyền lợi; hợp nhất người bệnh chỉ xảy ra sau phê duyệt và giữ ánh xạ lịch sử, không tự ghép quan hệ bảo hiểm.
- [ ] Kết quả điều chỉnh giữ phiên bản cũ và nguồn gốc; không tự đổi số tiền từ nội dung chuyên môn.
- [ ] Ma trận quyền và nhật ký chặn việc xem/sửa ngoài nhiệm vụ; vai trò lịch không mặc nhiên đọc quyết định tiền hoặc kết quả.
- [ ] Toàn bộ dữ liệu, quy ước và số tiền được đánh dấu giả lập; không chứa dữ liệu thật, quy tắc hưởng thật, hướng dẫn nộp hồ sơ hay tư vấn pháp lý, tài chính hoặc lâm sàng.

## Kết luận

Ba lớp cần giữ riêng là **hồ sơ bảo hiểm**, **thông tin hiệu lực cho một mốc xét** và **quyết định theo từng dòng dịch vụ**. Chúng chỉ dùng được khi đúng chủ thể, nguồn, mục đích, thời gian và phiên bản.

Điểm cốt lõi không phải tự tính ra ai được hưởng bao nhiêu. Đó là giúp cơ sở giả lập đọc đúng đầu vào đã được người có thẩm quyền cung cấp, không suy diễn khi thiếu dữ liệu, tách nghĩa vụ khỏi tiền đã thu, và giải thích được mọi thay đổi qua chuỗi phiên bản. **Chưa biết không phải từ chối; có hồ sơ không phải có quyết định; có quyết định không phải đã thanh toán.**

## Tài liệu tham khảo

Các nguồn HL7 chính thức dưới đây đã được đối chiếu ở bản FHIR R4 (v4.0.1). Chỉ dùng để tham khảo ranh giới khái niệm và dấu vết dữ liệu; mô hình giả lập của bài không ánh xạ một-một sang tài nguyên FHIR, không triển khai trao đổi hồ sơ và không tạo quy tắc hưởng ngoài đời.

1. [HL7 FHIR R4: Coverage](https://hl7.org/fhir/R4/coverage.html)  
   Tra cứu nhận diện quan hệ bảo hiểm, người thụ hưởng, trạng thái và khoảng thời gian; phân biệt dữ liệu hồ sơ với quyết định theo dịch vụ.
2. [HL7 FHIR R4: CoverageEligibilityResponse](https://hl7.org/fhir/R4/coverageeligibilityresponse.html)  
   Tra cứu phạm vi thông tin hiệu lực tại ngày được xét và chi tiết quyền lợi; không xem việc có phản hồi là chứng cứ đã chuyển tiền.
3. [HL7 FHIR R4: ClaimResponse](https://hl7.org/fhir/R4/claimresponse.html)  
   Tra cứu ranh giới phản hồi xử lý theo dịch vụ và mục đích phản hồi; bài không hướng dẫn tạo hoặc gửi yêu cầu thanh toán.
4. [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html)  
   Tra cứu hoạt động tạo/sửa phiên bản, tác nhân và bản dữ liệu liên quan để thiết kế chuỗi nguồn gốc không ghi đè lịch sử.
5. [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html)  
   Tra cứu dấu vết sự kiện sử dụng dữ liệu và truy cập, bổ sung cho lịch sử nguồn gốc phiên bản; không dùng nhật ký để chứa nội dung nhạy cảm thừa.
