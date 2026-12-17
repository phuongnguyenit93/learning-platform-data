# Quyền lợi thay đổi trong khi lượt khám hoặc đợt nội trú còn mở

> **Trọng tâm:** Khi bằng chứng quyền lợi mới đến giữa một lượt khám hoặc đợt nội trú chưa đóng về mặt hành chính, không thay một tỷ lệ trên toàn bộ hồ sơ. Cần xác định phiên bản, thời gian áp dụng, từng dòng dịch vụ bị ảnh hưởng và căn cứ xét lại; sau đó tạo một chuỗi điều chỉnh có thể truy nguyên. Ngày nhận thông tin không mặc nhiên là ngày quyền lợi bắt đầu có hiệu lực.

## Mục tiêu học tập

- Phân biệt ngày dịch vụ, thời gian quyền lợi có hiệu lực, ngày phát hành bằng chứng, ngày cơ sở nhận được, ngày quyết định xét lại và ngày ghi nhận điều chỉnh.
- Lập được danh sách dòng viện phí giữ nguyên, cần xét lại và chưa đủ dữ kiện khi có phiên bản quyền lợi mới.
- Tách một phản hồi kiểm tra quyền lợi khỏi kết quả xét duyệt chi trả và khỏi tiền thực nhận.
- Giải thích được vì sao việc xét lại hồi tố không được xóa lịch sử đã ghi nhận, sửa ngày dịch vụ hoặc sửa kết quả chuyên môn.
- Đối chiếu được tổng phí, phần từng bên được ghi nhận theo quyết định giả lập, khoản đã thu và số dư chờ xử lý mà không tính hai lần.
- Xác định ai được xem bằng chứng, đề xuất thay đổi, duyệt điều chỉnh và xem thông tin nào ở từng màn hình.

Bài thuộc phạm vi **BUSINESS_DOMAIN_HEALTHCARE**, tập trung vào vận hành quyền lợi, phân bổ viện phí và đối soát dữ liệu. Kiến thức BA nền tảng đã có trong BUSINESS_ANALYSIS nên không lặp lại cách viết yêu cầu hay kỹ thuật phỏng vấn chung.

**Ranh giới học tập:** Mọi mã, ngày, chứng từ, tỷ lệ, số tiền và quyết định dưới đây đều giả lập. Đây không phải hướng dẫn xác định quyền lợi bảo hiểm thật, lập giao dịch thật hay tư vấn lâm sàng, pháp lý hoặc tài chính. Không dùng trạng thái bảo hiểm để trì hoãn chăm sóc, ngăn trả kết quả hoặc đặt điều kiện ra viện. “Còn mở” trong bài nói về hồ sơ vận hành và đối soát hành chính, không phải yêu cầu người bệnh phải tiếp tục lưu lại cơ sở.

## 1. Vấn đề không nằm ở việc lượt khám đã kết thúc hay chưa

Một đợt đang mở có thể có dịch vụ đã thực hiện, chỉ định chưa thực hiện, dòng phí đã gửi đối soát, tiền đã thu và kết quả đã phát hành. Phiên bản quyền lợi mới có thể đến sau một hoặc nhiều sự kiện đó.

Một số tình huống vận hành:

| Tín hiệu đến giữa đợt | Câu hỏi cần làm rõ trước khi thay phân bổ |
|---|---|
| Bằng chứng mới ghi nhận thay đổi nhóm quyền lợi từ một ngày trước đó | Có căn cứ áp dụng hồi tố không, cho dòng nào, ai xác nhận? |
| Quyền lợi thay đổi từ ngày tương lai trong khi đợt chưa kết thúc | Dòng trước mốc giữ nguyên; dòng sau mốc có đủ dữ liệu để đánh giá chưa? |
| Một nguồn báo hết hiệu lực nhưng nguồn khác vẫn báo còn hiệu lực | Hai nguồn nói về cùng người, cùng hợp đồng, cùng khoảng thời gian và cùng phạm vi dịch vụ không? |
| Kết quả tra cứu mới khác kết quả tra cứu khi tiếp nhận | Đây là cập nhật quyền lợi, sửa sai dữ liệu hay chỉ là thông tin cho một ngày tra cứu khác? |
| Chứng từ mới chỉ bổ sung một nhóm dịch vụ | Không suy rộng cho mọi dịch vụ trong đợt. |

**Trạng thái mở chỉ giúp xác định nơi đang quản lý hồ sơ, không phải căn cứ bao phủ.** Một dòng đã phát sinh trước mốc hiệu lực không trở thành dòng sau mốc chỉ vì được nhập hoặc thanh toán muộn hơn. Ngược lại, bằng chứng nhận hôm nay có thể đề cập một khoảng trước hôm nay; điều đó tạo yêu cầu xem xét, chưa tự tạo quyền thu hoặc hoàn tiền.

## 2. Đối tượng phải tách riêng trong mô hình nghiệp vụ

| Đối tượng | Vai trò trong bài | Không được nhầm với |
|---|---|---|
| Hồ sơ người bệnh | Định danh chủ thể và liên kết chứng từ đúng người | Hợp đồng bảo hiểm hay một lượt khám |
| Lịch hẹn | Kế hoạch đến cơ sở | Dịch vụ đã thực hiện hoặc bằng chứng phát sinh phí |
| Lượt khám/tiếp xúc | Ghi nhận một tương tác thực tế theo mô hình cơ sở | Toàn bộ lịch sử người bệnh |
| Đợt nội trú/nhóm lượt | Phạm vi vận hành có thể liên kết nhiều lượt | Một phiên bản quyền lợi duy nhất cho mọi thời điểm |
| Chỉ định dịch vụ | Yêu cầu thực hiện, có vòng đời riêng | Dòng phí đã xác nhận hoặc kết quả |
| Kết quả | Sản phẩm có phiên bản và người phát hành riêng | Bản phân bổ viện phí |
| Bằng chứng quyền lợi | Nguồn thông tin, phạm vi và thời gian có hiệu lực được khai báo | Quyết định chi trả cuối cùng |
| Quyết định xét duyệt giả lập | Kết luận của bên có thẩm quyền trong tình huống mô phỏng, gắn từng dòng | Tiền đã chuyển vào tài khoản |
| Tài khoản đợt và sổ theo dõi | Gắn phí, phân bổ, điều chỉnh, thu và số dư | Trạng thái chăm sóc hoặc điều kiện ra viện |

Trong FHIR R4, **Coverage** biểu diễn thông tin cấp cao của bảo hiểm/thỏa thuận thanh toán và có khoảng `period`; sự tồn tại của Coverage không thay cho kết luận xét duyệt mọi dòng dịch vụ. Tham khảo [HL7 FHIR R4 Coverage](https://hl7.org/fhir/R4/coverage.html).

Trong mô hình bài học, bảng phiên bản quyền lợi, sổ điều chỉnh và các trạng thái tiếng Anh bên dưới là **thiết kế minh họa**, không phải schema FHIR bắt buộc và không phải quy định vận hành chung của các bên bảo hiểm.

## 3. Sáu mốc thời gian và hai cách hỏi về lịch sử

### 3.1. Không dùng một cột “ngày cập nhật” thay cho tất cả

| Mốc | Ý nghĩa | Ví dụ giả lập |
|---|---|---|
| `serviceAt` hoặc `servicePeriod` | Thời điểm/khoảng phát sinh dịch vụ theo căn cứ của dòng đó | Dòng B phát sinh 11/03/2026 lúc 15:00 |
| `benefitEffectiveFrom/To` | Khoảng quyền lợi được nguồn chứng minh là áp dụng; cần kiểm tra phạm vi | V2 khai báo bắt đầu 11/03/2026 lúc 00:00 |
| `sourceIssuedAt` | Thời điểm nguồn phát hành bằng chứng | 12/03/2026 lúc 09:40 |
| `receivedAt` | Khi hệ thống cơ sở tiếp nhận bằng chứng | 12/03/2026 lúc 10:00 |
| `decidedAt` | Khi có quyết định xét lại với phạm vi cụ thể | 12/03/2026 lúc 13:30 |
| `recordedAt` | Khi một sự kiện/điều chỉnh được ghi vào sổ hệ thống | 12/03/2026 lúc 14:00 |

Mọi giờ trong ví dụ dùng UTC+07:00. Nếu nguồn chỉ có ngày, phải giữ nguyên độ chính xác “ngày”, không bịa giờ. Quy tắc xử lý đúng đầu/cuối ngày, múi giờ và dịch vụ kéo dài qua mốc phải được thống nhất trong đặc tả tích hợp; không ngầm đổi một ngày thành thời điểm khác.

Có thể có thêm ngày nhận tiền, ngày lập bảng kê, kỳ báo cáo hoặc ngày hết hạn gửi bổ sung. Chúng phục vụ việc riêng và không được dùng thay ngày dịch vụ. Bài không đặt thời hạn pháp lý hoặc thời hạn yêu cầu thanh toán thật.

### 3.2. Hai câu hỏi khác nhau phải trả lời được

1. **Tại 09:30 ngày 12/03, hệ thống đã biết gì và đã ghi nhận gì?** Chỉ được dùng thông tin đã tiếp nhận/ghi nhận đến mốc ấy.
2. **Sau khi có quyết định xét lại lúc 13:30, cách phân bổ hiện hành cho dịch vụ ngày 11/03 là gì?** Dùng kết luận mới đã được chấp thuận cho đúng dòng và đúng khoảng.

Hai câu trả lời có thể khác nhau mà không có nghĩa báo cáo cũ bị mất hoặc gian dối. Lịch sử phải giải thích được dữ kiện mới đến lúc nào, vì sao kết luận thay đổi và điều chỉnh nào tạo nên số hiện tại. Không sửa `receivedAt` thành ngày hiệu lực để làm như hệ thống đã biết từ trước.

## 4. Phiên bản mới là một hồ sơ bằng chứng, không phải lệnh cập nhật hàng loạt

### 4.1. Thông tin tối thiểu cần lưu cho một phiên bản

| Nhóm | Nội dung minh họa | Lý do cần |
|---|---|---|
| Định danh | Mã phiên bản, mã nguồn, mã thông điệp, mã hợp đồng đã che trên màn hình không cần đầy đủ | Chống nhập trùng và gắn đúng chủ thể |
| Phạm vi | Người thụ hưởng, bên chi trả, nhóm dịch vụ, đơn vị/cơ sở nếu nguồn có giới hạn | Tránh áp quyền lợi của người hoặc phạm vi khác |
| Hiệu lực | Bắt đầu, kết thúc nếu có, độ chính xác ngày/giờ | Chọn các dòng cần xem xét |
| Lịch sử đến | Ngày phát hành, ngày nhận, người/kênh tiếp nhận | Trả lời câu hỏi “khi đó đã biết gì?” |
| Quan hệ phiên bản | Bổ sung, thay thế một khoảng, sửa lỗi hay thu hồi; tham chiếu phiên bản trước | Không coi phiên bản nhận sau luôn thắng |
| Kiểm chứng | Kết quả kiểm chứng nguồn và định danh, người kiểm chứng, điểm chưa rõ | Phân biệt “đã nhận” với “đã xác nhận” |
| Quyết định áp dụng | Mã hồ sơ xét lại, danh sách dòng, quyết định và lý do | Không lấy tỷ lệ nguồn làm nghĩa vụ chi trả đã chốt |

Một cập nhật có thể thay thế **một đoạn thời gian** của phiên bản cũ. Giữ nguyên bản ghi cũ, lưu quan hệ thay thế và cách giải quyết phần giao nhau. Nếu hai bằng chứng chồng lấn mà chưa rõ quan hệ, đưa phần chồng lấn vào hàng chờ xác minh; không chọn ngẫu nhiên bản có thời gian nhận lớn nhất.

### 4.2. Phân loại tác động theo từng dòng

| Nhóm dòng | Xử lý mô phỏng |
|---|---|
| Phát sinh trước khoảng thay đổi | Giữ căn cứ cũ nếu không có bằng chứng/điều chỉnh khác ảnh hưởng |
| Phát sinh trong khoảng thay đổi, đủ phạm vi | Lập ứng viên xét lại; chưa tự ghi đè phân bổ |
| Chỉ định chưa thực hiện | Cập nhật cảnh báo/ước tính hành chính nếu có đủ dữ kiện; chưa tạo phí dịch vụ đã hoàn thành |
| Dịch vụ kéo dài qua ranh giới | Xác minh đơn vị tính và quy tắc áp dụng; chỉ chia dòng khi có căn cứ, không tự chia đều |
| Đã gửi hồ sơ đối soát/xét duyệt | Đánh dấu liên quan, xác định bản bổ sung/thay thế và phản hồi cần theo dõi theo giao thức đã thỏa thuận |
| Đã thu tiền | Tách thay đổi phân bổ khỏi thu/hoàn; kiểm tra số dư sau khi có quyết định |
| Đã hủy hoặc đã điều chỉnh phí | Dùng phiên bản phí hợp lệ hiện hành; không đưa lại phí đã đảo vào tính toán |

**Kiểm tra quyền lợi không phải xét duyệt chi trả.** FHIR R4 phân biệt CoverageEligibilityResponse trả lời về hiệu lực/quyền lợi với ClaimResponse trả lời về xét duyệt hoặc chấp thuận yêu cầu cụ thể. Một thông điệp đã nhận đủ kỹ thuật cũng không đồng nghĩa nghiệp vụ đã chấp thuận. Tham khảo [CoverageEligibilityResponse](https://hl7.org/fhir/R4/coverageeligibilityresponse.html) và [ClaimResponse](https://hl7.org/fhir/R4/claimresponse.html).

## 5. Luồng xử lý vận hành từ tiếp nhận đến đối chiếu

```mermaid
flowchart TD
    A["Nhận bằng chứng quyền lợi mới"] --> B["Kiểm chứng nguồn và đúng chủ thể"]
    B --> C{"Đủ căn cứ xác định phạm vi?"}
    C -->|Chưa| D["Chờ xác minh phần chưa rõ"]
    C -->|Có| E["Chốt phiên bản đầu vào và phân loại dòng"]
    E --> F["Tính bản so sánh chưa ghi sổ"]
    F --> G["Xét lại theo thẩm quyền và phạm vi dòng"]
    G --> H{"Kết quả xét lại"}
    H -->|Chờ hoặc chưa rõ| D
    H -->|Không chấp thuận| I["Lưu kết quả và giữ bản đã ghi nhận"]
    H -->|Chấp thuận| J["Kiểm tra xung đột và duyệt ghi nhận"]
    J --> K["Ghi sự kiện điều chỉnh có liên kết lịch sử"]
    K --> L["Đối chiếu phần từng bên và khoản đã thu"]
    L --> M["Cập nhật bản giải thích theo quyền xem"]
```

Sơ đồ chỉ mô tả nhánh hành chính. Không có cạnh “chưa rõ bảo hiểm → dừng chăm sóc/giữ người bệnh/khóa trả kết quả”.

### Bước 1: Tiếp nhận không làm mất nguồn gốc

Ghi bằng chứng kèm nguồn và thời gian nhận. Nếu nhân viên nhập từ tài liệu, lưu người nhập và tham chiếu tài liệu trong kho được phân quyền; không dán toàn bộ hồ sơ người bệnh vào ghi chú tác nghiệp. Một ảnh thẻ hoặc thông tin người cung cấp chỉ là đầu vào cần kiểm chứng phù hợp, không tự thành quyết định xét duyệt.

### Bước 2: Xác minh định danh và quan hệ phiên bản

Đối chiếu chủ thể, hợp đồng, bên chi trả và phạm vi. Nếu nghi hồ sơ người bệnh trùng, mở quy trình rà soát định danh, không gộp tự động chỉ vì cùng tên hoặc cùng số hợp đồng được nhập. Một quyết định gộp hợp lệ cần người có thẩm quyền, bảng liên kết mã cũ–mới và dấu vết; không kéo quyền lợi của hai người sang chung một tài khoản bằng thao tác tiện tay.

### Bước 3: Chụp căn cứ trước khi so sánh

Lưu danh sách mã dòng và phiên bản phí, quyền lợi cũ/mới, bản phân bổ đang có hiệu lực, trạng thái hồ sơ gửi, khoản đã thu và trạng thái xử lý hành chính. Đây là đầu vào của bản so sánh, không phải khóa hồ sơ vô thời hạn. Các dịch vụ phát sinh sau thời điểm chụp sẽ tạo tác động mới hoặc làm bản so sánh cần tính lại.

### Bước 4: So sánh không ghi sổ

Với mỗi dòng ứng viên, hiển thị căn cứ cũ, căn cứ mới, phần từng bên trước/sau, chênh lệch và dữ liệu còn thiếu. Nhãn phải là “đề xuất/chờ xét lại” cho đến khi có kết luận phù hợp. Nếu quyền lợi giảm, vẫn không tự đẩy phần chưa rõ sang người bệnh hoặc tự thu thêm.

### Bước 5: Theo dõi kết luận theo dòng

Có thể chỉ một phần yêu cầu được chấp thuận. Lưu mã quyết định, dòng được chấp thuận/từ chối/chờ bổ sung, số tiền hoặc cơ sở phân bổ được xác nhận và quan hệ với kết luận trước. Dòng chưa rõ vẫn ở trạng thái cần xử lý; không gán “0 được chi trả” chỉ để hoàn tất màn hình.

### Bước 6: Duyệt và ghi nhận có kiểm soát

Người duyệt kiểm tra đầu vào chưa đổi kể từ lúc so sánh. Nếu đã xuất hiện dòng phí hủy, quyền lợi V3 hoặc quyết định mới, không ghi bản so sánh cũ; tái đánh giá phần bị ảnh hưởng. Mỗi sự kiện điều chỉnh cần tham chiếu bản trước và quyết định, có người thực hiện, thời gian, lý do và mã chống ghi lặp.

### Bước 7: Đối chiếu và giải thích

Sau khi ghi nhận, đối chiếu tổng phí, phần mỗi bên và dòng tiền riêng biệt. Một khoản có thể đã được chấp thuận nhưng chưa được bên chi trả chuyển tiền. Một khoản thu vượt phần người bệnh sau điều chỉnh chỉ tạo **số dư cần xử lý**, không chứng minh đã hoàn tiền. Theo dõi yêu cầu hoàn/đối trừ ở vòng đời được duyệt riêng, không thực hiện trong bài học.

## 6. Sản phẩm mẫu: bằng chứng đến muộn, đợt vẫn mở về hành chính

### 6.1. Dữ kiện và giả định cố định

Cơ sở giả lập SIM-C có hồ sơ `PT-SIM-010`, đợt `EP-SIM-010`, lượt liên quan `ENC-SIM-010` và tài khoản `ACC-SIM-010`. Trong ca này chỉ xét ba dòng thuộc lượt đó; không cộng sang đợt khác. Đợt bắt đầu 10/03/2026 và tại 14:00 ngày 12/03 vẫn mở để hoàn thiện hồ sơ hành chính. Không giả định thời điểm ra viện và không đặt điều kiện bảo hiểm cho việc ra viện.

Hai phiên bản quyền lợi mô phỏng:

| Nội dung | V1: bằng chứng đang dùng | V2: bằng chứng mới |
|---|---|---|
| Bên chi trả | `PAY-SIM-A` | Cùng `PAY-SIM-A` |
| Phạm vi | Ba mã dịch vụ giả lập A, B, C | Cùng phạm vi; thay đổi từ mốc hiệu lực mới |
| Tỷ lệ bên chi trả trong mô hình giản lược | 60% | 80% |
| Khoảng được nguồn khai báo | Từ 10/03/2026 lúc 00:00, chưa biết ngày kết thúc | Từ 11/03/2026 lúc 00:00, chưa biết ngày kết thúc |
| Đã nhận | 10/03/2026 lúc 08:00 | 12/03/2026 lúc 10:00 |
| Quan hệ | Bản đã dùng trước khi biết V2 | Khai báo thay thế V1 từ 11/03; cần xét lại đúng phần này |

Quy tắc tính của **ca giả lập**, không phải tỷ lệ bảo hiểm thật: toàn bộ giá trị ba dòng được đưa vào cơ sở tính; không có trần, khoản khấu trừ, bên thứ ba khác, thuế hoặc quy tắc làm tròn phát sinh. Phần người bệnh bằng giá trị dòng trừ phần bên chi trả. Chỉ dùng các số nguyên dưới đây.

Để thấy rõ lịch sử, giả định quy trình mô phỏng cho phép xét duyệt ba dòng đã hoàn thành ngay khi đợt còn mở. Kết luận ban đầu `ADJ-SIM-01` lúc 09:00 ngày 12/03 đã chấp thuận phân bổ theo V1; bản phân bổ `R0` được ghi nhận lúc 09:10. Đây là dữ kiện đã cho của ca, không phải giả định mọi bên bảo hiểm thật đều có quy trình này.

### 6.2. Dòng phí ban đầu và mốc thời gian

Đơn vị mọi số tiền trong ca là **đồng giả lập**.

| Dòng | Thời điểm dịch vụ | Giá trị phí | Phần người bệnh R0 | Phần PAY-SIM-A R0 |
|---|---|---:|---:|---:|
| A | 10/03/2026 09:00 | 1.000.000 | 400.000 | 600.000 |
| B | 11/03/2026 15:00 | 2.000.000 | 800.000 | 1.200.000 |
| C | 12/03/2026 08:00 | 1.500.000 | 600.000 | 900.000 |
| **Tổng R0** | | **4.500.000** | **1.800.000** | **2.700.000** |

Có chứng từ thu giả lập `RC-SIM-01` lúc 09:20 ngày 12/03: người bệnh đã nộp **1.500.000**; bên chi trả chưa chuyển tiền. Không thực hiện giao dịch nào trong bài, chỉ dùng chứng từ giả định để học đối chiếu.

Chuỗi sự kiện tiếp theo:

| Giờ ngày 12/03/2026 | Sự kiện | Ý nghĩa |
|---|---|---|
| 09:40 | Nguồn phát hành bằng chứng V2 | Khác với ngày V2 được khai báo có hiệu lực |
| 10:00 | Cơ sở nhận V2 | Bắt đầu có thể biết thông tin mới |
| 10:20 | Nhân viên có quyền xác minh định danh, nguồn và quan hệ thay thế | V2 đủ để lập yêu cầu xét lại, chưa đủ để thay số đã ghi nhận |
| 11:00 | Bản so sánh D1 xác định B, C là ứng viên | Chưa tạo thay đổi ở sổ phân bổ |
| 13:30 | Quyết định giả lập `ADJ-SIM-02` chấp thuận xét lại B, C theo 80%; A giữ nguyên | Kết luận có phạm vi cụ thể và liên kết ADJ-SIM-01 |
| 13:45 | Người duyệt nội bộ kiểm tra căn cứ không đổi | Không thay thẩm quyền quyết định của bên chi trả |
| 14:00 | Ghi `R1` và sự kiện điều chỉnh `EV-SIM-02` | Số hiện hành thay đổi; R0 và chứng từ thu vẫn được giữ |

### 6.3. Vì sao không sửa A và vì sao C vẫn được xét lại?

- **A:** phát sinh trước 11/03 lúc 00:00. Không thuộc khoảng V2 thay thế trong dữ kiện nên giữ 60%. Nhận V2 khi đợt đang mở không làm A được áp 80%.
- **B:** phát sinh sau mốc hiệu lực V2 nhưng trước ngày nhận bằng chứng. Đây là phần cần xem xét hồi tố; chỉ đổi phân bổ khi có quyết định ADJ-SIM-02.
- **C:** phát sinh 08:00 trước khi cơ sở nhận V2 lúc 10:00, nhưng vẫn nằm sau mốc hiệu lực 11/03. Không được loại C chỉ vì “dịch vụ xảy ra trước lúc nhân viên cập nhật”.
- Ngày mở đợt 10/03 cũng không buộc mọi dòng trong đợt giữ V1. Phải xét thời gian và phạm vi của từng dòng.

### 6.4. Bản so sánh D1 và phân bổ R1 sau chấp thuận

| Dòng | Căn cứ R1 | Người bệnh R1 | PAY-SIM-A R1 | Chênh người bệnh so với R0 | Chênh PAY-SIM-A so với R0 |
|---|---|---:|---:|---:|---:|
| A | V1, giữ ADJ-SIM-01 | 400.000 | 600.000 | 0 | 0 |
| B | V2, ADJ-SIM-02 | 400.000 | 1.600.000 | -400.000 | +400.000 |
| C | V2, ADJ-SIM-02 | 300.000 | 1.200.000 | -300.000 | +300.000 |
| **Tổng R1** | | **1.100.000** | **3.400.000** | **-700.000** | **+700.000** |

Tại 11:00 bảng trên mới là đề xuất D1. Đến 14:00 các giá trị đã được chấp thuận theo dữ kiện và được ghi thành bản hiện hành R1. Phần tăng của bên chi trả **không phải tiền đã nhận**, cũng không phải phí dịch vụ mới.

### 6.5. Sổ phân bổ giữ lịch sử, sổ thu giữ chứng từ

Dưới đây là cách minh họa bằng sự kiện thay đổi số dư, **không phải chỉ dẫn hạch toán kế toán**:

| Sự kiện lưu vết | Phần người bệnh | Phần PAY-SIM-A | Tổng phân bổ | Căn cứ |
|---|---:|---:|---:|---|
| `EV-SIM-01`: ghi nhận R0 | +1.800.000 | +2.700.000 | +4.500.000 | ADJ-SIM-01, V1, ba dòng phí |
| `EV-SIM-02`: chênh lệch R0 → R1 | -700.000 | +700.000 | 0 | ADJ-SIM-02, V2, chỉ B và C |
| **Số hiện hành sau hai sự kiện** | **1.100.000** | **3.400.000** | **4.500.000** | Không xóa R0 |

Chọn một cách ghi nhận điều chỉnh được thiết kế nhất quán: ở đây là sự kiện **chênh lệch**. Không vừa thêm chênh lệch -700.000/+700.000 vừa cộng nguyên R1 như một khoản phí mới. R1 là kết quả tổng hợp hiện hành, không phải một lần phát sinh thêm 4.500.000.

Chứng từ `RC-SIM-01` vẫn là khoản thu 1.500.000 theo thời điểm cũ. Không đổi nội dung chứng từ đó thành 1.100.000 và không đổi ngày thu thành ngày có hiệu lực của V2.

### 6.6. Đối chiếu số dư trước và sau, không nhầm với hoàn tiền

Quy ước: `số dư bên = phần phân bổ hiện hành - khoản đã nhận thuần từ bên đó`. Số dương là còn phải đối chiếu/thu theo dữ kiện; số âm là đã nhận vượt phần phân bổ, cần xử lý theo quy trình riêng.

| Chỉ tiêu | Trước điều chỉnh R0 | Sau điều chỉnh R1 |
|---|---:|---:|
| Phần người bệnh | 1.800.000 | 1.100.000 |
| Đã nhận từ người bệnh | 1.500.000 | 1.500.000 |
| Số dư người bệnh | +300.000 | **-400.000** |
| Phần PAY-SIM-A | 2.700.000 | 3.400.000 |
| Đã nhận từ PAY-SIM-A | 0 | 0 |
| Số dư PAY-SIM-A | +2.700.000 | **+3.400.000** |

Các kiểm tra bảo toàn:

```text
Tổng phí không đổi = 1.000.000 + 2.000.000 + 1.500.000 = 4.500.000
Phân bổ R1 = 1.100.000 + 3.400.000 = 4.500.000
Chênh lệch phân bổ = -700.000 + 700.000 = 0
Tổng số dư sau R1 = -400.000 + 3.400.000 = 3.000.000
Tổng phí = đã nhận thuần + tổng số dư = 1.500.000 + 3.000.000
```

**400.000** là số dư thu vượt cần xem xét, không phải 700.000 và không phải chứng cứ đã hoàn. Chênh lệch quyền lợi 700.000 trước hết làm hết số dư người bệnh 300.000 rồi mới xuất hiện thu vượt 400.000. Ở cuối ca, trạng thái yêu cầu xử lý số dư là `PENDING_REVIEW`, số tiền đã hoàn là **0**. Không tự đối trừ sang đợt khác hoặc người khác.

Nếu sau này có chứng từ hoàn giả lập hợp lệ, phải ghi một sự kiện thu/hoàn riêng rồi tính lại tiền thuần; đó là nhánh ngoài dữ kiện ca hiện tại. Không thêm giao dịch giả định vào đáp án hiện tại.

### 6.7. Tiêu chí chấp nhận của ca

1. Tra cứu tại mốc 09:30 trả được R0, V1, ADJ-SIM-01 và chứng từ thu đã có; không hiển thị V2 như đã biết lúc đó.
2. Trước quyết định xét lại, số mới chỉ mang nhãn đề xuất; sổ hiện hành chưa đổi.
3. Sau 14:00, A giữ nguyên, B và C liên kết ADJ-SIM-02 và V2; không thay ngày dịch vụ.
4. Tổng phí vẫn 4.500.000; phần người bệnh 1.100.000; PAY-SIM-A 3.400.000; đã nhận thuần 1.500.000; thu vượt cần xử lý 400.000.
5. Gửi lại cùng mã EV-SIM-02 không tạo thêm một điều chỉnh hoặc yêu cầu hoàn trùng.
6. R0, bằng chứng nguồn, hai quyết định và chứng từ thu còn truy nguyên được bởi người có quyền.
7. Không có hành động tự đóng/mở lượt chuyên môn, hủy chỉ định hoặc sửa kết quả do cập nhật quyền lợi.

### 6.8. Các quyết định thiết kế và lý do

| Điểm thiết kế | Áp dụng trong sản phẩm mẫu | Vì sao chọn cách này |
|---|---|---|
| Theo dòng và theo khoảng, không theo trạng thái mở của đợt | A giữ V1; B, C là phạm vi V2 và ADJ-SIM-02 | Tránh áp 80% cho A hoặc bỏ C chỉ vì bằng chứng đến sau thời điểm dịch vụ |
| Tách thời gian hiệu lực khỏi thời gian biết và ghi nhận | V2 có hiệu lực khai báo từ 11/03 nhưng chỉ được biết từ 10:00 ngày 12/03; R1 ghi lúc 14:00 | Có thể tái dựng cả báo cáo tại 09:30 lẫn số hiện hành, không viết lại lịch sử |
| Ghi chênh lệch có tham chiếu, không ghi lại toàn bộ phí | EV-SIM-02 chỉ ghi -700.000/+700.000; giữ R0, quyết định và phiên bản dòng | Bảo toàn tổng phí và phát hiện ghi lặp; R1 là kết quả tổng hợp chứ không phải sự kiện phí mới |
| Tách phân bổ, tiền và quyền xem | Phần người bệnh 1.100.000 khác tiền đã thu 1.500.000; yêu cầu xử lý 400.000 chưa hoàn; bản giải thích không chứa tài liệu nội bộ ngoài quyền | Không tạo giao dịch chỉ từ thay đổi quyền lợi và không lộ bằng chứng nhạy cảm khi giải thích số dư |

### 6.9. Kiểm thử đầu ra và nhánh biên của sản phẩm

Các tiêu chí dưới đây dùng được như bộ kiểm thử trên dữ liệu mô phỏng, bổ sung cho bảy tiêu chí ở mục 6.7.

| Given — dữ kiện đã có | When — hành động kiểm thử | Then — đầu ra đạt |
|---|---|---|
| R0 đã ghi, V2 được nhận và xác minh nhưng mới có D1 lúc 11:00 | Xem số hiện hành và bản đề xuất riêng | Hiện hành vẫn 1.800.000/2.700.000; D1 ghi rõ đề xuất 1.100.000/3.400.000; chưa có EV-SIM-02 |
| ADJ-SIM-02 và duyệt ghi nhận đủ căn cứ, phiên bản dòng không đổi | Ghi nhận lúc 14:00 rồi phát lại cùng yêu cầu | Chỉ có một EV-SIM-02; R1 là 1.100.000/3.400.000; chứng từ thu 1.500.000 không bị sửa và không có sự kiện hoàn tiền |
| Nhánh độc lập: V2 mâu thuẫn nguồn, chưa được xác minh | Thử ghi D1 như phân bổ đã duyệt | Không ghi điều chỉnh quyền lợi; giữ R0, lưu phần chờ làm rõ và người xử lý; không khóa chăm sóc, ra viện hoặc trả kết quả |
| Nhánh độc lập: B-v1 trong D1 đã được thay bằng B-v2 hợp lệ trước lúc duyệt | Thử ghi nhận D1 cũ | D1 chuyển REQUIRES_REBASE; tái kiểm tra phần bị ảnh hưởng và căn cứ quyết định, không ghi số cũ rồi tự bù sau |

Hai nhánh biên không cộng vào sổ ca chính và không làm phát sinh giao dịch tiền. Người học chỉ kiểm chứng hồ sơ hành chính giả lập.

## 7. Trạng thái cần tách để tránh “đã xong” giả

Không dùng một trạng thái chung `DONE` cho cả chuỗi. Mô hình minh họa có các trục độc lập:

| Trục | Một số trạng thái minh họa | Điều không được suy ra |
|---|---|---|
| Bằng chứng | RECEIVED, VERIFIED, CONFLICTED, SUPERSEDED_IN_SCOPE | VERIFIED không có nghĩa mọi dòng đã được chi trả |
| Yêu cầu xét lại | DRAFT, WAITING_RESPONSE, PARTIAL_DECISION, DECIDED | DECIDED không có nghĩa tất cả dòng được chấp thuận |
| Ghi nhận phân bổ | PROPOSED, APPROVED_FOR_RECORDING, RECORDED, REQUIRES_REBASE | APPROVED_FOR_RECORDING chưa có nghĩa đã ghi thành công |
| Xử lý số dư | PENDING_REVIEW, APPROVED, COMPLETED, REJECTED | APPROVED không chứng minh tiền đã hoàn |
| Hồ sơ hành chính | OPEN, READY_FOR_ADMIN_CLOSURE, CLOSED | Không ánh xạ thành điều kiện chăm sóc hoặc ra viện |

Có thể hoàn tất một công việc hành chính và để lại một hồ sơ đối soát được giao người chịu trách nhiệm, tùy quy trình đã được cơ sở phê duyệt. Bài không quy định giữ người bệnh cho đến khi có phản hồi. Khi đợt đã đóng trước khi phản hồi đến, chuyển việc xét lại sang hồ sơ điều chỉnh có liên kết; không sửa lùi ngày đóng hoặc tự mở lại dữ liệu chuyên môn để ép đồng bộ trạng thái.

## 8. Phân quyền và thông tin giải thích cho từng bên

| Vai trò mô phỏng | Được làm trong phạm vi nhiệm vụ | Không được tự làm |
|---|---|---|
| Tiếp nhận | Nhận bằng chứng, kiểm tra liên kết cơ bản, xem cảnh báo cần bổ sung | Đổi quyền lợi đã xác nhận, sửa quyết định chi trả hoặc xóa lịch sử |
| Chuyên viên quyền lợi | Xác minh nguồn/phạm vi, lập yêu cầu xét lại, xem các dòng tài chính cần thiết | Sửa ngày thực hiện dịch vụ hoặc kết quả để phù hợp quyền lợi |
| Người duyệt hành chính/tài chính | Kiểm tra bản so sánh, căn cứ và duyệt ghi nhận theo thẩm quyền nội bộ | Tự thay quyết định của bên chi trả hoặc tự xác nhận tiền đã nhận |
| Thu ngân/đối soát | Xem phân bổ đã được ghi nhận, chứng từ thu, số dư và công việc xử lý được giao | Suy từ bằng chứng mới ra một lệnh thu thêm/hoàn tiền ngay |
| Nhân viên thực hiện dịch vụ | Xem thông tin tối thiểu cần cho phối hợp hành chính nếu nhiệm vụ yêu cầu | Xem toàn bộ chứng từ và chi tiết tài chính ngoài nhiệm vụ |
| Kiểm soát nội bộ | Xem lịch sử phiên bản, căn cứ, quyền truy cập và sự kiện điều chỉnh theo quyền | Ghi đè các sự kiện đã hoàn tất |
| Người bệnh/người đại diện đã được xác minh | Xem bản giải thích được phép chia sẻ về dòng phí, phần phân bổ và khoản đang chờ | Mặc nhiên xem toàn bộ tài liệu trao đổi nội bộ hoặc dữ liệu người khác |

Một bản giải thích phù hợp với ca sau R1 có thể ghi:

> “Thông tin quyền lợi mới đã được tiếp nhận ngày 12/03. Theo quyết định giả lập ADJ-SIM-02, hai dòng B và C được điều chỉnh. Tổng phí giữ nguyên 4.500.000; phần phân bổ người bệnh còn 1.100.000. Hệ thống ghi nhận đã thu 1.500.000 và có 400.000 chờ rà soát xử lý số dư; chưa ghi nhận hoàn tiền.”

Đây là nội dung minh họa trong hệ thống học tập, không phải thông báo để gửi người bệnh thật. Nếu chưa có quyết định, phải thay bằng nhãn “đang xem xét” và không hứa số chi trả/hoàn đã chắc chắn.

Lưu nhật ký truy cập bằng chứng nhạy cảm và mọi thay đổi quan trọng. Che số hợp đồng trên danh sách chung, giới hạn xuất dữ liệu và không đưa giấy tờ định danh vào log lỗi. Việc người dùng có quyền xem lượt không mặc nhiên cho phép xem toàn bộ hợp đồng hoặc lịch sử đợt khác.

## 9. Các nhánh ngoại lệ phải kiểm chứng riêng

Các nhánh dưới đây **độc lập với tổng tiền ca ở mục 6**, không cộng dồn vào ca chính.

| Ngoại lệ | Hành vi cần đặc tả | Dữ liệu không được sửa để “cho qua” |
|---|---|---|
| V2 chỉ có hiệu lực từ 13/03 | Các dòng A, B, C vẫn theo căn cứ hiện hành; đánh giá dịch vụ tương lai khi thực sự có dòng | Ngày dịch vụ hoặc ngày mở đợt |
| Nguồn không nói có được áp dụng hồi tố không | Đưa các dòng quá khứ liên quan vào hàng chờ làm rõ, chưa thay phân bổ đã ghi nhận | Tự gắn cờ “hồi tố được phép” |
| V2 chưa được kiểm chứng hoặc thông tin mâu thuẫn | Lưu bằng chứng nhưng tách khỏi căn cứ áp dụng; giao người phụ trách | Xóa nguồn cũ để chỉ còn một câu trả lời thuận tiện |
| Quyết định chỉ chấp thuận B, C còn chờ | Chỉ đề xuất/ghi nhận phần đã đủ căn cứ cho B; C giữ nhãn đang xử lý | Chép kết luận B sang C |
| Quyền lợi giảm hoặc bị thu hồi từ một ngày quá khứ | Lập ca xét lại và so sánh phần có thể bị ảnh hưởng, có quyết định và phê duyệt riêng | Tự biến toàn bộ số bị từ chối thành khoản người bệnh phải trả |
| Hủy một dịch vụ đã thu tiền trong lúc chờ V2 | Xử lý hủy/đảo phí bằng căn cứ riêng, làm hết hạn bản so sánh dựa trên phí cũ, tính lại tránh điều chỉnh kép | Gán chênh lệch hủy dịch vụ thành thay đổi quyền lợi |
| Điều chỉnh kết quả có phiên bản mới | Giữ dòng phiên bản kết quả và người phê duyệt chuyên môn; chỉ xét lại hồ sơ tài chính nếu có căn cứ liên quan | Sửa nội dung hoặc dấu thời gian kết quả để tối ưu chi trả |
| Phát hiện hai lịch hẹn trùng | Rà soát lịch hẹn theo quy trình riêng; không nhân đôi lượt/phí chỉ vì hai lịch cùng tồn tại | Tạo thêm một dòng dịch vụ hoàn thành giả |
| Gộp hồ sơ trùng được duyệt khi yêu cầu xét lại đang mở | Giữ đường dẫn mã cũ–mới, kiểm tra cùng chủ thể và không đếm lại cùng dòng phí | Xóa danh tính nguồn của bằng chứng đã dùng |
| Thông điệp quyết định bị gửi lặp | Nhận diện cùng mã nguồn/phiên bản/phạm vi, ghi lịch sử tiếp nhận nếu cần nhưng không ghi điều chỉnh hai lần | Tạo mã quyết định mới để bỏ qua kiểm tra trùng |
| Dịch vụ kéo dài qua 00:00 của ngày hiệu lực | Đưa vào rà soát quy tắc thời gian/đơn vị tính đã thỏa thuận | Tự tính hai nửa bằng nhau hoặc dùng giờ nhập liệu |
| Đã gửi bảng kê trước V2 | Liên kết bản gốc với bản sửa/bổ sung được phép theo giao thức, theo dõi tiếp nhận và kết quả riêng | Gửi thêm một bản độc lập làm tăng công nợ trùng |

### Một tình huống xung đột ngắn

D1 được lập lúc 11:00 trên phiên bản phí B-v1. Lúc 11:30 có điều chỉnh hợp lệ làm B thành B-v2. Người duyệt lúc 13:45 không được tiếp tục ghi D1 chỉ vì chênh lệch quyền lợi “trông vẫn hợp lý”. Hệ thống đánh dấu `REQUIRES_REBASE`, chỉ rõ B đã đổi, lập lại phần bị ảnh hưởng và kiểm tra quyết định xét lại đang trỏ tới bản phí nào. Không cần chặn mọi tác nghiệp khác trong đợt để giải quyết xung đột này.

## 10. Các câu hỏi cần khóa với đơn vị vận hành

- Nguồn nào chứng minh hiệu lực, nguồn nào trả lời quyền lợi và ai có thẩm quyền kết luận xét lại từng dòng?
- Phạm vi một lần thay đổi là người bệnh, hợp đồng, nhóm dịch vụ, cơ sở, lượt hay đoạn thời gian nào?
- Với ngày không có giờ và dịch vụ qua ranh giới, quy tắc thời gian nào được thỏa thuận? Những trường hợp nào bắt buộc rà soát thủ công?
- Một quyết định mới thay thế một phần hay toàn bộ kết luận cũ? Hệ thống nào giữ mã liên kết?
- Khi phí, kết quả nguồn hoặc định danh đã được sửa hợp lệ trong lúc chờ, làm thế nào phát hiện bản so sánh lỗi thời?
- Ai theo dõi hồ sơ chưa có phản hồi và giải thích trạng thái cho người bệnh, ngay cả khi đợt đã đóng hành chính?
- Người duyệt điều chỉnh và người xử lý thu/hoàn có được tách nhiệm vụ? Dấu vết nào chứng minh việc thực hiện đã hoàn tất?
- Màn hình/báo cáo có phân biệt “theo thông tin biết tại thời điểm đó” với “kết luận hiện hành sau xét lại” không?

Đầu ra tốt không chỉ là một trường tỷ lệ mới. Đó là khả năng chỉ vào **đúng dòng phí, đúng phiên bản, đúng khoảng, đúng kết luận và đúng sự kiện điều chỉnh**, đồng thời giải thích phần mỗi bên và tiền thực nhận mà không viết lại quá khứ.

## Lỗi thường gặp và cách sửa

| Sai sót | Hậu quả | Cách sửa |
|---|---|---|
| Áp tỷ lệ mới cho toàn đợt vì đợt còn mở | Sai cả dòng phát sinh trước mốc thay đổi | Chọn từng dòng theo khoảng thời gian và phạm vi, lưu lý do giữ nguyên |
| Dùng ngày nhận V2 làm ngày hiệu lực | Bỏ sót B, C trong ca hoặc xét sai mốc | Lưu riêng hiệu lực và thời gian tiếp nhận |
| Chỉ giữ “quyền lợi hiện tại” trên hồ sơ người bệnh | Không giải thích được bảng kê cũ | Tham chiếu phiên bản trên từng bản phân bổ và giữ lịch sử |
| Có thông tin “được hưởng” là ghi ngay số chắc chắn | Nhầm kiểm tra quyền lợi với xét duyệt và tiền đã về | Nhãn riêng cho bằng chứng, đề xuất, chấp thuận, đã nhận tiền |
| Chênh lệch phân bổ 700.000 nên lập ngay hoàn 700.000 | Bỏ qua khoản chưa thu 300.000 ở R0 | Đối chiếu số dư trên phần người bệnh mới với chứng từ thu thực có |
| Sửa chứng từ thu cũ theo phân bổ mới | Mất lịch sử tiền và sai thời điểm | Giữ chứng từ gốc, ghi sự kiện xử lý số dư riêng khi được duyệt |
| Bảo hiểm chưa xác nhận nên chuyển mặc định sang tự chi trả | Khẳng định trách nhiệm khi chưa đủ căn cứ | Trạng thái chưa rõ, căn cứ thiếu và người chịu trách nhiệm theo dõi |
| Sửa ngày, tên dịch vụ hoặc kết quả cho khớp quyền lợi | Làm sai sự kiện nguồn và phá truy nguyên | Sửa sai thật theo quy trình của đối tượng đó, không sửa để đạt kết quả chi trả |
| Điều chỉnh toàn bộ R1 như một khoản phí mới | Cộng đôi doanh số/phí/phần bên chi trả | Phân biệt bản tổng hợp với sự kiện chênh lệch hoặc đảo–ghi lại; chọn một cơ chế |
| Màn hình hiện “đã hoàn” chỉ vì yêu cầu được duyệt | Báo hoàn tất khi chưa có chứng từ kết quả | Tách phê duyệt khỏi thực hiện và đối chiếu |

## Bài thực hành

Không cần dữ liệu người bệnh thật. Dùng bảng tính hoặc sơ đồ trên giấy trong môi trường học tập, không kết nối cổng bảo hiểm hay hệ thống thanh toán thật.

### Bài 1: Nhận muộn nhưng không áp dụng hồi tố cho mọi dòng

Đợt giả lập Q còn mở hành chính. Có hai dòng đã hoàn thành: Q1 lúc 09:00 ngày 20/04/2026, phí 800.000; Q2 lúc 10:00 ngày 21/04/2026, phí 1.200.000. Căn cứ ban đầu phân bổ bên chi trả 50%, người bệnh 50%; đã nhận từ người bệnh 700.000, bên chi trả chưa chuyển tiền.

Ngày 22/04 lúc 08:00 nhận bằng chứng mới, khai báo hiệu lực từ 21/04 lúc 00:00, tỷ lệ bên chi trả 75%. Trong ca giản lược này không có giới hạn khác. Lúc 12:00 cùng ngày mới có quyết định giả lập chấp thuận áp dụng mới cho Q2, Q1 giữ nguyên; lúc 13:00 ghi nhận điều chỉnh. Không phát sinh phí hủy, thu hoặc hoàn thêm.

Yêu cầu:

1. Liệt kê mốc nhận, mốc hiệu lực, mốc dịch vụ, mốc quyết định và mốc ghi nhận.
2. Lập bảng phân bổ trước/sau theo dòng và số dư người bệnh sau điều chỉnh.
3. Cho biết lúc 10:00 ngày 22/04 có được trình bày phần mới là đã ghi nhận chưa.
4. Viết hai dòng sự kiện phân bổ sao cho có thể truy lại bản cũ và không cộng đôi phí.

### Bài 2: Chưa đủ căn cứ thời gian

Một dòng phí 900.000 ghi khoảng dịch vụ từ 23:00 ngày 01/05 đến 01:00 ngày 02/05/2026, không có bảng chia theo đơn vị thời gian. Bằng chứng mới chỉ ghi “hiệu lực từ ngày 02/05”, chưa rõ quy tắc tính cho dịch vụ kéo dài qua mốc; đợt đang mở hành chính.

Yêu cầu: xác định ít nhất ba dữ kiện cần làm rõ, trạng thái tác nghiệp phù hợp và ba hành động không được tự làm. Không tự chia 450.000 cho mỗi ngày và không đề xuất thay đổi chăm sóc.

### Bài 3: Kết luận đến lại sau khi đã ghi nhận

Yêu cầu xét lại `REVIEW-Q7` có quyết định `DEC-Q7-v1` đã ghi điều chỉnh. Kênh tích hợp gửi lại đúng mã và nội dung hai lần; sau đó gửi `DEC-Q7-v2` khác nội dung nhưng không nói thay thế hay bổ sung v1. Không có giao dịch tiền mới.

Yêu cầu: phân biệt thông điệp lặp với xung đột phiên bản; nêu dữ liệu chống ghi lặp và những gì phải hỏi lại về quan hệ v1–v2 trước khi đổi phân bổ. Không tạo lệnh thu/hoàn dựa vào v2 chưa rõ.

### Bài 4: Thiết kế lại khi dòng phí bị hủy trong lúc chờ xét lại

Đợt giả lập T còn mở hành chính, chỉ có hai dòng U ngày 10/06/2026 phí 600.000 và W ngày 11/06/2026 phí 400.000. Bản phân bổ T0 đã được duyệt/ghi nhận: người bệnh 50%, bên chi trả 50% cho mỗi dòng. Chứng từ giả lập cho biết đã nhận từ người bệnh 500.000; bên chi trả chưa chuyển tiền.

Ngày 12/06, bằng chứng V2 của ca T được xác minh lúc 09:00, khai báo áp dụng 75% cho bên chi trả chỉ với W. Bản đề xuất D-T lập lúc 09:30 trên W-v1; chưa có quyết định. Lúc 09:45 có quyết định hủy phí W hợp lệ trong mô hình, tạo W-v2 với phí bằng 0 và sự kiện đảo phân bổ W là -200.000/-200.000. Không suy ra điều gì về thực hiện dịch vụ hoặc chăm sóc từ sự kiện hủy phí này. Lúc 10:00 có thông điệp xét lại còn tham chiếu W-v1. Sau khi làm rõ, kết luận giả lập lúc 11:00 xác nhận W đã bị hủy nên không có phân bổ quyền lợi mới để ghi; U giữ nguyên. Không phát sinh phí khác, tiền thu hoặc hoàn tiền.

Yêu cầu đầu ra:

1. Vẽ bảng xử lý D-T và thông điệp 10:00, nêu vì sao không áp 75% trên W-v1 sau khi hủy.
2. Lập sổ sự kiện từ T0 đến cuối ca và số hiện hành từng bên; đối chiếu khoản đã nhận, số dư và tiền đã hoàn.
3. Đề xuất ít nhất bốn trường truy nguyên phiên bản/dòng/quyết định và hai vai trò có quyền khác nhau.
4. Viết hai tiêu chí Given–When–Then: một cho bản đề xuất lỗi thời, một cho việc không tự sinh hoàn tiền hoặc khóa trả kết quả.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

**Bài 1:** Mốc dịch vụ Q1 là 20/04 09:00, Q2 là 21/04 10:00; mốc hiệu lực khai báo là 21/04 00:00; nhận ngày 22/04 08:00, quyết định 12:00 và ghi nhận 13:00 cùng ngày (năm 2026, UTC+07:00). Q1 giữ phần người bệnh 400.000 và bên chi trả 400.000. Q2 đổi từ 600.000/600.000 thành người bệnh 300.000 và bên chi trả 900.000. Tổng phí vẫn 2.000.000; phần người bệnh 700.000, bên chi trả 1.300.000. Đã nhận người bệnh 700.000 nên số dư người bệnh bằng 0, không có thu vượt để lập yêu cầu hoàn. Sự kiện ban đầu là +1.000.000/+1.000.000; sự kiện điều chỉnh là -300.000/+300.000. Lúc 10:00 ngày 22/04 đã có bằng chứng; nếu lập bản so sánh thì nó vẫn chỉ là đề xuất, chưa có quyết định 12:00 hoặc ghi nhận 13:00. Quyền lợi mới khai báo từ 21/04 không áp cho Q1 ngày 20/04.

**Bài 2:** Cần biết căn cứ chọn thời điểm áp dụng cho loại dòng đó, độ chính xác và quy ước hiệu lực ngày, đơn vị tính thực sự và có bằng chứng cho phép tách dòng hay không. Giữ một hồ sơ rà soát thời gian/phạm vi với người phụ trách; nếu có bản phân bổ đã ghi nhận thì giữ lịch sử và nhãn chưa rõ thay đổi. Không đổi giờ dịch vụ, không tự chia đôi phí, không gán tỷ lệ mới cho toàn dòng chỉ vì giờ kết thúc nằm sau mốc, không chặn chăm sóc/ra viện/trả kết quả vì thiếu thông tin bảo hiểm.

**Bài 3:** Hai bản đúng DEC-Q7-v1 là thông điệp lặp; khóa nghiệp vụ phải nhận diện quyết định, phiên bản và phạm vi dòng đã ghi nhận, không chỉ mã lần truyền. DEC-Q7-v2 cần xác minh nguồn, thời gian hiệu lực, dòng bị ảnh hưởng, quan hệ thay thế/bổ sung/thu hồi và thẩm quyền trước khi so sánh lại. Chỉ nhận thêm bằng chứng không làm thay đổi phân bổ, chứng từ hoặc tiền đã ghi nhận. Lưu việc tiếp nhận và lý do chờ, không xóa v1.


**Bài 4:** D-T chuyển REQUIRES_REBASE từ khi W-v2 được ghi nhận. Thông điệp 10:00 được lưu để làm rõ vì vẫn trỏ W-v1, không dùng để ghi thêm một chênh lệch 25% trên phí đã hủy. Lúc 11:00 liên kết kết luận với W-v2, đóng việc xét lại theo kết luận không phát sinh phân bổ mới, giữ cả D-T cũ và thông điệp nguồn.

| Mốc ca T ngày 12/06 | Bản đề xuất/thông điệp | Xử lý đạt |
|---|---|---|
| 09:45 | D-T còn dựa trên W-v1 | Đánh dấu REQUIRES_REBASE vì W-v2 đã có phí 0 |
| 10:00 | Thông điệp xét lại trỏ W-v1 | Lưu nguồn và đưa vào chờ làm rõ phạm vi/phiên bản; chưa ghi điều chỉnh quyền lợi |
| 11:00 | Kết luận đã làm rõ trên W-v2 | Lưu kết luận không có phân bổ mới cho W; U không đổi, giữ liên kết D-T cũ |

| Sự kiện giả lập | Người bệnh | Bên chi trả | Tổng |
|---|---:|---:|---:|
| Ghi T0 cho U và W | +500.000 | +500.000 | +1.000.000 |
| Đảo phân bổ W theo quyết định hủy phí | -200.000 | -200.000 | -400.000 |
| Kết luận 11:00 về quyền lợi | Không ghi thêm tiền phân bổ | Không ghi thêm tiền phân bổ | 0 |
| **Hiện hành: chỉ còn phí U** | **300.000** | **300.000** | **600.000** |

Người bệnh đã nộp 500.000 nên số dư là 300.000 - 500.000 = **-200.000**, cần rà soát thu vượt; bên chi trả còn 300.000, chưa nhận. Tổng số dư 100.000 cộng tiền nhận thuần 500.000 bằng phí hiện hành 600.000. Tiền đã hoàn vẫn **0**, không tự lập chứng từ. Chênh lệch hủy phí và chênh lệch quyền lợi không được ghi kép trên W.

Trường truy nguyên gồm mã dòng, phiên bản phí W-v1/W-v2, bản phân bổ nền T0, mã quyết định hủy, mã đề xuất D-T, tham chiếu thông điệp xét lại và mã sự kiện chống ghi lặp; thêm người thực hiện/thời gian/lý do. Chuyên viên quyền lợi được lập lại bản so sánh; người duyệt kiểm tra căn cứ và phạm vi trước ghi nhận; thu ngân chỉ xem số dư/chứng từ được cấp quyền, không tự suy ra lệnh hoàn.

Hai tiêu chí mẫu: **Given** D-T dựa trên W-v1 và đã có W-v2 bằng 0, **When** thử ghi theo thông điệp 10:00, **Then** không ghi điều chỉnh quyền lợi, trả lý do cần tái lập căn cứ. **Given** số dư người bệnh -200.000 và chưa có sự kiện hoàn, **When** xem trạng thái, **Then** hiện chờ xử lý, đã hoàn 0, không tự sinh hoàn hoặc khóa trả kết quả. Cách này giữ đúng lịch sử và tách xử lý số dư khỏi chăm sóc.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đợt còn mở không đủ để áp phiên bản quyền lợi mới cho mọi dòng đã phát sinh?
2. Báo cáo “biết tại 09:30” khác báo cáo “hiện hành sau 14:00” ở những dữ kiện nào trong ca chính?
3. Một CoverageEligibilityResponse xác nhận hiệu lực có thay cho quyết định xét duyệt từng dòng và chứng từ nhận tiền không? Vì sao?
4. Tại sao thu vượt cần xử lý chỉ 400.000 dù phần người bệnh giảm 700.000?
5. Nếu quyết định chỉ chấp thuận B và yêu cầu bổ sung C, có thể đánh dấu toàn đợt đã xét lại xong không?
6. Nhân viên có quyền xem lượt khám có tự động được xem đầy đủ hợp đồng và sửa bản kết quả để khớp quyền lợi không?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Phải đối chiếu thời điểm dịch vụ, phạm vi và quyết định theo dòng. Trạng thái mở chỉ cho biết nơi quản lý hành chính; A vẫn nằm trước khoảng V2 nên không đổi theo B, C.
2. Tại 09:30 ngày 12/03 chỉ có V1, ADJ-SIM-01, R0 và RC-SIM-01. Sau 14:00 có thêm V2 nhận lúc 10:00, ADJ-SIM-02 và EV-SIM-02 tạo R1. Báo cáo cũ không được giả vờ đã biết V2 trước lúc nhận.
3. Không. Phản hồi kiểm tra hiệu lực/quyền lợi khác kết quả xét duyệt yêu cầu cụ thể và khác bằng chứng tiền đã nhận. Trong [FHIR R4 CoverageEligibilityResponse](https://hl7.org/fhir/R4/coverageeligibilityresponse.html) và [ClaimResponse](https://hl7.org/fhir/R4/claimresponse.html), hai tài nguyên có vai trò riêng; các trạng thái tác nghiệp trong bài là mô hình giả lập, không phải bảo đảm chi trả thật.
4. R0 còn thiếu người bệnh 300.000. Giảm phần phân bổ 700.000 xóa khoản thiếu đó rồi còn 400.000 thu vượt: 1.500.000 đã thu trừ 1.100.000 phân bổ mới. Số giảm phân bổ không đồng nghĩa số tiền được hoàn, và chưa có chứng từ hoàn.
5. Không. Phải giữ kết luận và trạng thái từng dòng; phần B đủ căn cứ có thể theo nhánh được duyệt, còn C chờ với người phụ trách và lý do. Một mã hoàn tất chung sẽ che mất công việc đang mở, nhưng việc chờ không là lý do giữ chăm sóc/ra viện/trả kết quả.
6. Không. Quyền xem lượt không kéo theo quyền xem mọi bằng chứng nhạy cảm; phải xét vai trò, nhiệm vụ và phạm vi. Phiên bản kết quả do quy trình chuyên môn quản lý, không sửa để đáp ứng quyền lợi; khi có bản kết quả mới hợp lệ chỉ liên kết và đánh giá tác động hành chính nếu có căn cứ.

</details>

## Checklist trước khi xuất bản

- [ ] Kiểm tra mọi mã, ngày và số tiền là giả lập; không đưa dữ liệu thật hoặc kết nối thanh toán/tra cứu quyền lợi thật vào bài thực hành.
- [ ] Tách được người bệnh, lịch hẹn, lượt/đợt, chỉ định, kết quả, dòng phí và bằng chứng quyền lợi bằng tham chiếu riêng.
- [ ] Lưu đủ sáu mốc thời gian; giữ đúng độ chính xác và UTC+07:00 trong ca, không lấy ngày nhận thay ngày hiệu lực.
- [ ] Chỉ ra được vì sao A giữ V1 và B, C thuộc phạm vi xét lại; không áp 80% hàng loạt cho cả đợt.
- [ ] Tái dựng được R0 tại 09:30 và R1 sau 14:00, gồm nguồn, phiên bản, người thực hiện và quyết định liên quan.
- [ ] Kiểm tra D1 chỉ là đề xuất trước quyết định/ghi nhận; thử thay phiên bản phí để xác nhận REQUIRES_REBASE.
- [ ] Phát lại cùng quyết định/sự kiện không tăng phí, phân bổ hoặc yêu cầu xử lý số dư lần hai.
- [ ] Đối chiếu ca chính: tổng phí 4.500.000 = người bệnh 1.100.000 + PAY-SIM-A 3.400.000; tổng chênh lệch phân bổ bằng 0.
- [ ] Giữ RC-SIM-01 bằng 1.500.000; số dư người bệnh -400.000, bên chi trả 3.400.000; đã hoàn 0, yêu cầu xử lý số dư còn PENDING_REVIEW.
- [ ] Thử nhánh thiếu căn cứ, hủy phí, quyết định một phần và gửi lặp độc lập; không cộng chúng vào ca chính hay sửa sự kiện nguồn để cho qua.
- [ ] Kiểm thử quyền xem bằng chứng/đề xuất/duyệt/đối soát và bản giải thích; không xuất giấy tờ định danh hoặc chứng từ ngoài quyền.
- [ ] Xác nhận không trạng thái tài chính/bảo hiểm nào tự ngăn chăm sóc, ra viện, trả kết quả hoặc tự sửa chỉ định/kết quả; nguồn tham khảo chỉ dùng đúng phạm vi FHIR R4.

## Tài liệu tham khảo

Các trang dưới đây là nguồn chính thức, phiên bản **HL7 FHIR R4 v4.0.1**, dùng để tham khảo ranh giới khái niệm và dữ liệu; không xác định quyền lợi bảo hiểm tại Việt Nam hay một hợp đồng thật.

- [Coverage](https://hl7.org/fhir/R4/coverage.html): tham khảo định danh bảo hiểm và thời gian bao phủ; không biến một bản ghi bảo hiểm thành chấp thuận cho mọi dòng.
- [CoverageEligibilityResponse](https://hl7.org/fhir/R4/coverageeligibilityresponse.html): tham khảo phản hồi kiểm tra hiệu lực/quyền lợi cho yêu cầu và thời điểm liên quan, tách với xét duyệt yêu cầu chi trả.
- [ClaimResponse](https://hl7.org/fhir/R4/claimresponse.html): tham khảo kết quả xét duyệt theo loại yêu cầu, bao gồm bối cảnh xét lại; không dùng trạng thái phản hồi như bằng chứng tiền đã chuyển.
- [Account](https://hl7.org/fhir/R4/account.html): tham khảo vai trò tài khoản liên kết phí và các bên thanh toán. Việc tính số dư, phân bổ và sổ lịch sử trong bài là thiết kế của hệ thống nghiệp vụ giả lập, không phải trường số dư hay quy tắc kế toán do FHIR R4 quy định.

