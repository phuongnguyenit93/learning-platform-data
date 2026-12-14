# Phân biệt kiểm thử, chẩn đoán nguyên nhân và sửa lỗi

## 1. Một lỗi được phát hiện chưa đồng nghĩa nguyên nhân đã được xác định

Một cửa hàng trực tuyến quy định: **đơn hàng có tổng tiền hàng từ 500.000 VND trở lên được miễn phí vận chuyển**. Người kiểm thử tạo đơn có tổng tiền hàng đúng 500.000 VND, nhưng hệ thống vẫn tính phí giao hàng 30.000 VND.

Từ cùng sự việc, ba công việc khác nhau sẽ diễn ra:

1. **Kiểm thử (testing):** thiết lập tình huống, quan sát phí vận chuyển, so sánh với quy tắc và xác nhận có sai lệch so với kết quả mong đợi.
2. **Chẩn đoán nguyên nhân (diagnosis/debugging):** điều tra vì sao hệ thống cho ra 30.000 VND: sai điều kiện so sánh, làm tròn tiền, dữ liệu đầu vào, cấu hình ngưỡng, quy tắc chồng lấn hay lỗi ở môi trường?
3. **Sửa lỗi (fixing/remediation):** thay đổi phần có vấn đề, chẳng hạn sửa quy tắc so sánh trong mã, sau đó kiểm chứng hành vi đúng và kiểm tra xem có làm hỏng luồng khác không.

Đây là ba hoạt động liên kết chặt chẽ nhưng có **mục tiêu, đầu ra và tiêu chí hoàn thành khác nhau**. Một test fail chỉ là tín hiệu cần điều tra; một nguyên nhân tìm được chưa chứng minh bản sửa đúng; một bản sửa qua lại test từng fail chưa bảo đảm không tạo lỗi hồi quy.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, người học tìm hiểu error, defect, failure, verification, validation, thiết kế test case, dữ liệu/môi trường, kiểm thử thủ công/tự động và độ bao phủ theo rủi ro. Bài thuộc chương **Sai sót và khiếm khuyết** này kết nối các khái niệm ấy thành quy trình xử lý một sự cố từ lúc phát hiện đến lúc có bằng chứng về bản sửa.

Sau bài học, bạn có thể:

- Giải thích khác nhau giữa **phát hiện failure**, **tìm nguyên nhân của failure** và **khắc phục defect**.
- Phân biệt **error, defect, failure** với lỗi ở test script, test oracle, dữ liệu hoặc môi trường.
- Viết báo cáo lỗi chứa bằng chứng có thể tái hiện mà không suy đoán nguyên nhân thành kết luận.
- Thực hiện chẩn đoán dựa trên giả thuyết, kiểm tra các giả thuyết bằng quan sát, log và thử nghiệm có kiểm soát.
- Phân biệt **retest/confirmation test**, **regression test**, **verification** và **validation** sau một thay đổi.
- Nhận diện lỗi khó tái hiện, lỗi tương tranh, test không ổn định, biện pháp giảm thiểu tạm thời và rủi ro còn lại.

## 2. Các khái niệm nền tảng không thể thay thế nhau

### 2.1. Error, defect và failure nằm ở những chỗ khác nhau

| Khái niệm | Bản chất | Ví dụ cho quy tắc miễn phí vận chuyển |
| --- | --- | --- |
| **Error (sai sót của con người)** | Nhận định hoặc hành động sai trong quá trình hiểu yêu cầu, thiết kế, lập trình, cấu hình hay kiểm tra. | Người thực hiện hiểu “từ 500.000 VND” thành “trên 500.000 VND”. |
| **Defect / bug (khiếm khuyết)** | Vấn đề tồn tại trong yêu cầu, thiết kế, mã nguồn, cấu hình hoặc dữ liệu có khả năng dẫn đến hành vi không đúng. | Điều kiện chương trình dùng \`subtotal > 500_000\` thay vì \`subtotal >= 500_000\`. |
| **Failure (sự cố/hành vi sai quan sát được)** | Khi phần mềm được chạy trong một tình huống cụ thể, hành vi thực tế không đáp ứng yêu cầu đã xác định. | Đơn 500.000 VND vẫn bị cộng phí giao hàng. |

Mối liên hệ thường gặp là **error → defect → failure**. Nhưng không phải mọi error đều tạo defect, cũng không phải defect nào cũng dẫn tới failure trong mỗi lần chạy. Defect có thể “nằm yên” hàng tháng nếu chưa gặp điều kiện kích hoạt. Một failure có thể do nhiều defect cùng tác động hoặc do một yếu tố hạ tầng bên ngoài; muốn kết luận nguyên nhân, phải có bằng chứng.

Ngoài ra, **test failure** có thể xuất hiện khi chính bài test hoặc môi trường có vấn đề. Ví dụ, test kỳ vọng phí vận chuyển bằng 0 khi tổng tiền **sau** giảm giá đạt ngưỡng, trong khi yêu cầu thật xác định ngưỡng theo tổng tiền **trước** giảm giá. Nếu hệ thống làm đúng yêu cầu nhưng oracle của test sai, đó là cảnh báo sai từ test, chưa phải defect của sản phẩm.

### 2.2. So sánh ba hoạt động chính

| Tiêu chí | Kiểm thử | Chẩn đoán nguyên nhân / debugging | Sửa lỗi |
| --- | --- | --- | --- |
| **Câu hỏi** | “Hệ thống có hành xử đúng trong điều kiện đã chọn không?” | “Điều gì khiến hành vi sai xuất hiện, và bằng chứng nào chứng minh?” | “Cần thay đổi gì để loại bỏ nguyên nhân và hạn chế tái phát?” |
| **Điểm bắt đầu** | Yêu cầu, rủi ro, test case, test oracle và môi trường | Failure hoặc dấu hiệu bất thường đã được ghi nhận | Nguyên nhân đã được xác nhận hoặc giả thuyết đủ mạnh để xử lý |
| **Hoạt động tiêu biểu** | Chuẩn bị dữ liệu, chạy test, quan sát, so sánh expected/actual | Tái hiện, thu thập log, truy vết luồng xử lý, khoanh vùng, kiểm chứng giả thuyết | Sửa mã/cấu hình/dữ liệu, review, chạy kiểm thử, triển khai kiểm soát |
| **Đầu ra** | PASS/FAIL/BLOCKED/INCONCLUSIVE, bằng chứng, defect report | Mô tả cơ chế gây failure, phạm vi ảnh hưởng, nguyên nhân trực tiếp và giả định còn mở | Bản thay đổi, bằng chứng xác nhận sửa đúng, kết quả hồi quy và rủi ro còn lại |
| **Tiêu chí hoàn thành** | Đủ bằng chứng để đưa ra kết luận cho ca đã thử | Nguyên nhân được giải thích và kiểm chứng ở mức cần thiết | Thay đổi đã được kiểm chứng theo tiêu chí chấp nhận, đủ điều kiện chuyển trạng thái |

Một người có thể làm cả ba việc, nhất là trong đội nhỏ. Bảng phân biệt **mục đích công việc**, không cố định chức danh: tester vẫn có thể tham gia debug, lập trình viên vẫn có thể viết và chạy test.

### 2.3. Kiểm thử không đồng nghĩa chỉ “chạy code tìm bug”

Kiểm thử còn gồm phân tích yêu cầu, thiết kế điều kiện và ca thử, chuẩn bị môi trường, review, thực thi, báo cáo, đánh giá phạm vi bao phủ. Có thể tìm defect bằng **kiểm thử tĩnh** như review yêu cầu, thiết kế, code mà không cần thực thi chương trình; trong khi failure thường là **hành vi sai quan sát được lúc vận hành**.

**Verification** hỏi liệu sản phẩm có đáp ứng đặc tả và các ràng buộc đã định hay không; **validation** hỏi liệu sản phẩm có đáp ứng nhu cầu thực của người dùng/bên liên quan hay không. Một bản sửa có thể được verification là khớp một yêu cầu sai, nhưng vẫn không qua validation vì kết quả không hữu ích cho người dùng. Vì vậy phải xác nhận oracle nghiệp vụ trước khi đánh giá bản sửa.

## 3. Từ phát hiện đến khắc phục: quy trình tổng thể

~~~mermaid
flowchart TD
    A["Yêu cầu và rủi ro đã xác định"] --> B["Thiết kế và chạy kiểm thử"]
    B --> C{"Kết quả có sai lệch?"}
    C -->|Không| D["Ghi PASS trong phạm vi đã kiểm tra"]
    C -->|Có / chưa chắc| E["Thu thập actual, expected, môi trường và bằng chứng"]
    E --> F["Triage: xác định có thể là vấn đề sản phẩm, test hay môi trường"]
    F --> G{"Đã xác định nguyên nhân?"}
    G -->|Chưa| H["Tái hiện, cô lập điều kiện, phân tích giả thuyết"]
    H --> G
    G -->|Rồi| I["Sửa nguyên nhân hoặc áp dụng giảm thiểu có kiểm soát"]
    I --> J["Review và xác nhận thay đổi"]
    J --> K["Retest đúng trường hợp từng lỗi"]
    K --> L{"Đã đạt?"}
    L -->|Chưa| H
    L -->|Đạt| M["Regression test những vùng liên quan"]
    M --> N["Báo cáo kết quả và rủi ro còn lại"]
    N --> O["Đóng hoặc tiếp tục theo dõi theo quy trình"]
~~~

Sơ đồ là quy trình khái quát. Trong thực tế, bước triage có thể phát hiện test oracle sai; nhóm sẽ sửa **test**, không nhất thiết sửa mã sản phẩm. Với sự cố vận hành nghiêm trọng, nhóm có thể **giảm thiểu tác động trước** (tắt tính năng, rollback, chuyển lưu lượng) rồi chẩn đoán và sửa triệt để sau. Mọi thay đổi điều kiện kiểm thử hoặc giả định đều cần được ghi lại.

Ba loại kết quả phải giữ tách biệt:

1. **Bằng chứng về failure:** điều gì đã xảy ra, ở đâu, khi nào, kỳ vọng là gì.
2. **Bằng chứng về nguyên nhân:** cơ chế nào dẫn đến failure; thử nghiệm nào ủng hộ hoặc bác bỏ giả thuyết.
3. **Bằng chứng về bản sửa:** failure cũ không còn trong điều kiện tái hiện, những điều kiện lân cận và chức năng liên quan vẫn đáp ứng yêu cầu.

## 4. Ví dụ xuyên suốt: đơn hàng đúng 500.000 VND vẫn bị tính phí

Giả sử hệ thống có **đặc tả minh họa**:

> Tổng tiền hàng trước phí vận chuyển và sau khi xác định đơn giá, nhưng **trước giảm giá**, từ **500.000 VND trở lên** được miễn phí vận chuyển. Trường hợp còn lại tính 30.000 VND. Giá trị tiền là số nguyên VND không âm.

Quy tắc “trước giảm giá” và mốc đúng 500.000 VND phải được xác nhận với người phụ trách nghiệp vụ; ở đây chúng là giả định của bài tập, không phải quy tắc chung cho mọi cửa hàng.

### 4.1. Bước kiểm thử: tìm sai lệch bằng giá trị biên

Một tester dùng phân tích giá trị biên để chọn ca:

| Test ID | Tổng tiền hàng hợp lệ (VND) | Phí mong đợi (VND) | Phí thực tế trên bản lỗi (VND) | Kết quả |
| --- | ---: | ---: | ---: | --- |
| SHIP-01 | 499.999 | 30.000 | 30.000 | PASS |
| SHIP-02 | 500.000 | 0 | 30.000 | **FAIL** |
| SHIP-03 | 500.001 | 0 | 0 | PASS |
| SHIP-04 | 0 | 30.000 | 30.000 | PASS |

**Kết luận hợp lệ từ kiểm thử:** chức năng vi phạm quy tắc ở đúng ngưỡng 500.000 VND trong môi trường, dữ liệu và phiên bản đã thử. Chưa thể kết luận cụ thể “lập trình viên dùng toán tử \`>\`” nếu chưa kiểm tra mã hoặc đường đi xử lý. Failure này cũng chưa nói chắc rằng mọi khu vực tính phí đều sai.

### 4.2. Bước chẩn đoán: khoanh vùng trước khi sửa

Các giả thuyết ban đầu có thể là:

| Giả thuyết | Dữ liệu cần kiểm tra | Bằng chứng để chấp nhận/bác bỏ |
| --- | --- | --- |
| H1: Điều kiện so sánh dùng \`>\` thay vì \`>=\` | Mã đang chạy và giá trị đầu vào thực tế tại hàm tính phí | Điều kiện thực thi và phép so sánh ở biên trùng với failure; thay đổi cô lập làm ca biên đạt |
| H2: Client gửi sai subtotal | Request và giá trị server nhận | Request nhận 499.999 dù UI hiển thị 500.000 thì nguyên nhân nằm trước điểm so sánh |
| H3: Một khoản giảm giá làm thay đổi cơ sở tính ngưỡng | Quy tắc nghiệp vụ, subtotal trước/sau ưu đãi | Hai bên hiểu khác nhau về cơ sở tính phí; cần thống nhất oracle |
| H4: Cấu hình ngưỡng trên môi trường là 500.001 | Cấu hình đang nạp, cách ghi đè giữa các môi trường | Giá trị cấu hình tại runtime không trùng đặc tả |
| H5: Test kỳ vọng sai | Đặc tả đã phê duyệt và lịch sử thay đổi yêu cầu | Nếu yêu cầu chính thức là “trên 500.000”, test phải được chỉnh |

Để thử H1, nhóm có thể kiểm tra hàm xử lý thực sự được gọi trong build đang thử:

~~~python
# Ví dụ cố tình chứa defect:
MOC_MIEN_PHI = 500_000
PHI_CO_DINH = 30_000

def tinh_phi_van_chuyen(tong_tien_hang_vnd: int) -> int:
    if tong_tien_hang_vnd > MOC_MIEN_PHI:  # Sai tại đúng ngưỡng 500.000
        return 0
    return PHI_CO_DINH
~~~

Điều kiện \`>\` giải thích đúng ba quan sát ở các giá trị 499.999, 500.000, 500.001. Tuy nhiên, trong hệ thống thật cần xác nhận hàm này là **đường chạy được sử dụng**, giá trị đầu vào tại runtime là đúng, và không có quy tắc khác làm thay đổi kết quả. Đọc một dòng code “có vẻ sai” chưa đủ để kết luận root cause nếu failure đến từ nhánh xử lý khác.

### 4.3. Bước sửa lỗi: thay đổi nguyên nhân đã xác nhận

Nếu đã xác minh H1 và đặc tả không có ngoại lệ, bản sửa có thể là:

~~~python
MOC_MIEN_PHI = 500_000
PHI_CO_DINH = 30_000

def tinh_phi_van_chuyen(tong_tien_hang_vnd: int) -> int:
    if not isinstance(tong_tien_hang_vnd, int) or isinstance(tong_tien_hang_vnd, bool):
        raise TypeError("Tổng tiền hàng phải là số nguyên VND")
    if tong_tien_hang_vnd < 0:
        raise ValueError("Tổng tiền hàng không được âm")
    return 0 if tong_tien_hang_vnd >= MOC_MIEN_PHI else PHI_CO_DINH
~~~

Ví dụ kiểm tra biên và dữ liệu không hợp lệ bằng \`pytest\`:

~~~python
import pytest

@pytest.mark.parametrize("subtotal, expected_fee", [
    (0, 30_000),
    (499_999, 30_000),
    (500_000, 0),
    (500_001, 0),
])
def test_phi_van_chuyen_tai_bien(subtotal, expected_fee):
    assert tinh_phi_van_chuyen(subtotal) == expected_fee

def test_tong_tien_am_bi_tu_choi():
    with pytest.raises(ValueError):
        tinh_phi_van_chuyen(-1)
~~~

Đoạn mã là **mô hình thu nhỏ để học khái niệm**, không bao gồm đầy đủ chính sách tiền tệ, thuế, đơn vị tiền khác, cấu hình vùng vận chuyển hoặc khuyến mãi thực tế. Việc thêm validation đầu vào cũng phải phù hợp hợp đồng của hàm đang dùng; nếu hệ thống cũ có quy tắc riêng, cần cân nhắc thay đổi tương thích thay vì mở rộng phạm vi sửa một cách tùy tiện.

### 4.4. Bước xác nhận: retest và regression không giống nhau

Sau sửa, nhóm phải:

- **Retest (confirmation testing):** chạy lại SHIP-02 trên build đã sửa, đúng dữ liệu và điều kiện ban đầu, kiểm tra phí bằng 0; xác minh defect được báo cáo đã được khắc phục.
- **Regression testing:** chạy SHIP-01, SHIP-03, SHIP-04, trường hợp có/không có giảm giá, các luồng tạo đơn liên quan và những tình huống chịu tác động của hàm tính phí; kiểm tra bản sửa không gây hành vi sai mới.
- **Integration/system testing khi cần:** xác nhận giá trị trả về của hàm đi qua API, giỏ hàng, tổng thanh toán và hóa đơn đúng, không chỉ unit test đạt.
- **Validation với nghiệp vụ khi có nghi vấn:** xác nhận chính sách “từ 500.000 VND” và cách tính trước/sau giảm giá đúng mong muốn kinh doanh.

**Chỉ sửa một dòng mã và nhìn test cũ xanh lại chưa đủ** nếu rủi ro lan sang các luồng khác. Mức regression cần dựa trên phạm vi ảnh hưởng của thay đổi và độ nghiêm trọng của các failure có thể xảy ra.

## 5. Tổ chức một ca kiểm thử để phát hiện failure đáng tin cậy

Một ca kiểm thử có giá trị cần giúp người khác tái hiện điều kiện và tự kiểm chứng expected result. Các trường tối thiểu nên gồm:

| Thành phần | Câu hỏi | Ví dụ SHIP-02 |
| --- | --- | --- |
| **Test ID / mục tiêu** | Kiểm tra hành vi hay rủi ro nào? | SHIP-02 — chính sách miễn phí tại mốc |
| **Tiền điều kiện** | Hệ thống ở trạng thái nào? | Build X, vùng giao hàng hỗ trợ, không có miễn phí riêng theo tài khoản |
| **Dữ liệu** | Giá trị cụ thể và nguồn dữ liệu? | Tổng tiền hàng trước giảm giá là 500.000 VND |
| **Các bước** | Làm gì, theo thứ tự nào? | Tạo giỏ hàng → truy cập checkout → nhận báo giá vận chuyển |
| **Oracle / expected** | Quy tắc nào xác định kết quả đúng? | Theo chính sách đã phê duyệt, phí vận chuyển bằng 0 |
| **Quan sát / actual** | Đọc ở đâu, thu thập bằng chứng gì? | Phí hiện trên UI/API và dữ liệu đơn hàng; thấy 30.000 VND |
| **Môi trường** | Phiên bản, cấu hình và phụ thuộc nào? | Staging, mã build, vùng, thời gian và cài đặt cần thiết |
| **Kết quả** | Đạt, không đạt hay chưa thể kết luận? | FAIL; ghi defect liên kết |

Nếu oracle chưa được xác định, ví dụ “không biết tính phí dựa trên subtotal trước hay sau khuyến mãi”, nên đánh dấu **INCONCLUSIVE / cần làm rõ yêu cầu** thay vì tự đoán kết quả mong đợi. Nếu không có môi trường hoặc tài khoản hợp lệ, kết quả là **BLOCKED/NOT RUN**, không phải PASS.

### 5.1. Kiểm thử thủ công và tự động cùng có vai trò

- **Thủ công có định hướng:** hữu ích để khám phá hành vi chưa được đặc tả, xem trải nghiệm người dùng, thao tác phức tạp và thu thập bối cảnh bất thường.
- **Tự động hóa:** hữu ích cho các quy tắc rõ, kiểm tra nhiều giá trị biên, hồi quy lặp lại, API contract và một số kịch bản tích hợp ổn định.
- **Kết hợp:** dùng manual/exploratory để tìm điều kiện mới, sau đó tạo automated regression cho defect đã sửa nếu ca có oracle ổn định và chi phí duy trì hợp lý.

Một test tự động **chỉ phát hiện được điều nó quan sát**. Nếu chỉ assert HTTP 200, nó có thể pass trong khi DB ghi sai hoặc phí vẫn không đúng. Oracle, dữ liệu và điểm quan sát quan trọng hơn việc script chạy bao nhiêu lần.

## 6. Báo cáo lỗi: ghi lại hiện tượng, tách khỏi suy đoán

Khi phát hiện failure, báo cáo lỗi phải đủ cụ thể để người khác hiểu tác động, tái hiện và xác minh sau sửa.

### 6.1. Mẫu defect report cho ví dụ miễn phí vận chuyển

~~~text
Bug ID: SHIP-BUG-017
Tiêu đề: Đơn có tổng tiền hàng đúng 500.000 VND vẫn bị tính 30.000 VND phí ship
Môi trường: Staging, build X, cấu hình vùng giao hàng V1
Yêu cầu tham chiếu: Quy tắc miễn phí từ 500.000 VND (tính trước giảm giá)
Tiền điều kiện: Không có ưu đãi vận chuyển riêng, giỏ hàng hợp lệ
Dữ liệu: Tổng tiền hàng trước giảm giá = 500.000 VND

Bước tái hiện:
  1. Tạo giỏ hàng có tổng tiền hàng đúng 500.000 VND
  2. Vào trang checkout và yêu cầu tính phí vận chuyển
  3. Đọc phí hiển thị và phản hồi API tính phí

Expected: Phí vận chuyển = 0 VND
Actual: Phí vận chuyển = 30.000 VND
Tần suất tái hiện: 3/3 lần trên build X với cùng dữ liệu
Ảnh hưởng: Tính thừa phí ở ngưỡng quy định; có thể ảnh hưởng khách hàng
Bằng chứng: Request/response đã che dữ liệu nhạy cảm, ảnh màn hình, trace ID
Liên kết: Test SHIP-02; requirement R-SHIP-01
Nguyên nhân gốc: Chưa kết luận ở thời điểm tạo bug
~~~

Tiêu đề nên nói được **điều kiện + hành vi sai**. Không nên ghi ngay “Sửa toán tử > thành >=” trong tiêu đề vì đó là giả thuyết hoặc hướng sửa, chưa phải quan sát. Nếu đã xác nhận bằng chứng chẩn đoán, nguyên nhân có thể được bổ sung vào phần phân tích sau.

### 6.2. Severity khác priority

| Thuộc tính | Hỏi điều gì? | Ví dụ |
| --- | --- | --- |
| **Severity (mức nghiêm trọng)** | Failure có hậu quả nặng đến đâu nếu xảy ra? | Sai tiền thu của khách hoặc lộ thông tin cá nhân là tác động đáng kể. |
| **Priority (mức ưu tiên xử lý)** | Cần giải quyết sớm đến mức nào so với các công việc khác? | Lỗi ảnh hưởng toàn bộ thanh toán trước ngày phát hành có ưu tiên rất cao. |

Lỗi hiển thị trên trang marketing có thể severity thấp nhưng priority cao nếu ngày mai diễn ra chiến dịch lớn. Ngược lại, một lỗ hổng chỉ kích hoạt qua điều kiện hiếm nhưng hậu quả rất nghiêm trọng vẫn có thể cần ưu tiên đặc biệt. Nhóm nên thống nhất thang đánh giá và người có quyền quyết định, không dùng hai nhãn như thể chúng là một.

### 6.3. Một báo cáo tốt không “chẩn đoán hộ” quá sớm

So sánh:

| Kém hữu ích | Hữu ích hơn |
| --- | --- |
| “Checkout lỗi, sửa ngay.” | “Tại subtotal 500.000 VND, checkout hiển thị phí 30.000 VND thay vì 0 VND trên build X.” |
| “Chắc DB bị lỗi.” | “Sau hai request trùng ID, DB chứa hai bản ghi; chưa xác định nguyên nhân.” |
| “API sai vì test đỏ.” | “Test API FAIL; cần đối chiếu oracle, request, response và môi trường để phân loại.” |
| “Không tái hiện được, có lẽ không có bug.” | “Quan sát một lần trong production; thiếu điều kiện kích hoạt, đang thu log/trace và dữ liệu tần suất.” |

Mỗi báo cáo là một điểm bắt đầu của điều tra. Ghi đủ build, request ID, timestamp kèm múi giờ, cấu hình liên quan, dữ liệu đã khử định danh và bằng chứng giúp chẩn đoán hiệu quả hơn.

## 7. Chẩn đoán nguyên nhân: quy trình có kiểm chứng

Debugging là quá trình **giảm dần số giả thuyết** bằng bằng chứng. Hãy tránh cách đoán và sửa liên tục nhiều chỗ cùng lúc, vì khi kết quả thay đổi sẽ khó biết tác nhân nào thực sự có hiệu lực.

### Bước 1 — Xác nhận bản chất failure và độ tin cậy của oracle

Đối chiếu expected result với tài liệu yêu cầu, hợp đồng API hoặc người chịu trách nhiệm nghiệp vụ. Xác định test có chạy trên đúng build/môi trường, trạng thái dữ liệu phù hợp và assertion quan sát đúng trường không. Nếu test sai, sửa test theo yêu cầu; nếu đặc tả còn mơ hồ, làm rõ trước khi kết luận mã sản phẩm sai.

### Bước 2 — Tái hiện có kiểm soát

Ghi rõ phiên bản, dữ liệu, trạng thái trước khi chạy, thứ tự thao tác và số lần xuất hiện. Thử trên môi trường gần giống nơi quan sát lỗi, nhưng không gây tác động lên dữ liệu sản xuất khi không cần thiết. Với failure liên quan thời gian hoặc đồng thời, cần kiểm soát đồng hồ, hàng đợi, network delay và số yêu cầu song song.

**Tái hiện được không có nghĩa đã biết nguyên nhân.** Nhưng một ca tối giản, ổn định là điểm tựa để kiểm tra giả thuyết và retest sau sửa.

### Bước 3 — Thu hẹp phạm vi

Xem dữ liệu đầu vào tại các ranh giới: client → API → service → DB → response. Nếu sai lệch đã xuất hiện trong request, không nên lập tức sửa thuật toán tính phí ở server. Nếu request đúng nhưng giá trị ở DB sai, kiểm tra mapping, transaction, quy tắc nghiệp vụ và tương tác giữa dịch vụ.

Một số công cụ/chứng cứ hữu ích:

| Công cụ / phương pháp | Dùng để làm gì | Lưu ý |
| --- | --- | --- |
| Log có cấu trúc, correlation/request ID | Theo dõi một yêu cầu qua nhiều thành phần | Không log OTP, token, thông tin thẻ hoặc dữ liệu cá nhân không cần thiết |
| Distributed trace | Xác định đường đi request và thời điểm chậm/sai | Trace có thể thiếu mẫu; sampling không bảo đảm lưu mọi lần lỗi |
| Debugger/breakpoint | Quan sát biến, nhánh xử lý và call stack | Có thể thay đổi timing, đặc biệt với race condition |
| Metrics | Nhìn xu hướng tỷ lệ lỗi, độ trễ, queue length, mức tài nguyên | Chỉ số tổng hợp khó chỉ ra nguyên nhân cụ thể |
| Diff phiên bản, git bisect | Khoanh vùng thay đổi có thể gây regression | Cần ca lỗi đủ ổn định và các bản có thể chạy |
| SQL/query trạng thái có kiểm soát | Đối chiếu dữ liệu lưu trữ và bất biến nghiệp vụ | Tránh thay đổi dữ liệu thật trong lúc điều tra |
| Minimal reproducer | Loại bỏ yếu tố không liên quan để dễ tìm lỗi | Mô hình thu nhỏ có thể vô tình bỏ mất điều kiện kích hoạt |

### Bước 4 — Đưa ra giả thuyết có thể bác bỏ

Một giả thuyết tốt dự đoán được **điều gì sẽ thay đổi nếu giả thuyết đúng**.

Ví dụ:

> “Nếu failure do dấu \`>\` thay vì \`>=\`, tất cả tổng tiền nhỏ hơn ngưỡng vẫn bị tính phí, tổng tiền lớn hơn ngưỡng được miễn, và chỉ trường hợp đúng ngưỡng sẽ khác đặc tả.”

Chạy ba ca sát biên, xác nhận giá trị đầu vào thực tế và kiểm tra đường mã. Nếu kết quả trái dự đoán, phải cập nhật hoặc bác bỏ giả thuyết. Cách này mạnh hơn việc chỉ tìm dòng chứa chữ “shipping” rồi đổi thử.

### Bước 5 — Xác định nguyên nhân trực tiếp và nguyên nhân mang tính hệ thống

**Nguyên nhân trực tiếp** có thể là dùng \`>\` thay vì \`>=\`. **Nguyên nhân hệ thống** có thể là yêu cầu chưa chỉ rõ ranh giới, thiếu test giá trị biên, review không có checklist chính sách giá, hoặc dữ liệu test chỉ dùng đơn hàng 600.000 VND. Hai tầng nguyên nhân dẫn đến hai loại hành động: sửa mã để giải quyết failure, và cải thiện quy trình/kiểm soát để giảm nguy cơ tái phát.

Kỹ thuật “5 Whys” có thể giúp khơi gợi câu hỏi, nhưng không nên dùng như quy trình tự động buộc mọi sự cố có một nguyên nhân duy nhất. Hệ thống thực tế có nhiều yếu tố tương tác; phân tích cần theo bằng chứng, không đổ lỗi cá nhân.

### Bước 6 — Tài liệu hóa phát hiện và khoảng trống

Ghi giả thuyết đã thử, kết quả, log/trace, đường xử lý xác nhận, phạm vi ảnh hưởng và điều vẫn chưa rõ. Từ đó đề xuất cách sửa phù hợp. Nếu chưa xác định đủ nguyên nhân nhưng sự cố nghiêm trọng, có thể áp dụng biện pháp giảm thiểu an toàn trước với rủi ro được công khai.

## 8. Khi test fail nhưng nguyên nhân có thể không nằm trong sản phẩm

### 8.1. Bảng phân loại dấu hiệu ban đầu

| Dấu hiệu | Giả thuyết cần kiểm tra | Hành động chẩn đoán |
| --- | --- | --- |
| Test mới fail sau khi yêu cầu thay đổi | Oracle/test case đang dựa trên quy tắc cũ | Đối chiếu đặc tả và lịch sử thay đổi yêu cầu |
| Test chỉ fail khi chạy cả suite, không fail riêng lẻ | Dữ liệu dùng chung, phụ thuộc thứ tự, tranh chấp tài nguyên | Chạy đảo thứ tự, cô lập dữ liệu, kiểm tra cleanup |
| Test UI fail khi nút tải chậm | Chờ sai điều kiện hoặc sản phẩm chậm thật | Đo timing, trạng thái UI và yêu cầu hiệu năng |
| API test fail do HTTP 503 trên staging | Dịch vụ phụ thuộc không sẵn sàng, lỗi cấu hình hoặc defect | Kiểm tra health, log, cấu hình, trace |
| Kết quả thay đổi giữa các lần chạy giống nhau | Race, thời gian, dữ liệu dư, phụ thuộc không ổn định hoặc flaky test | Ghi seed, đồng hồ, concurrency, correlation ID và tần suất |
| Test pass ở unit nhưng fail ở integration | Hợp đồng giữa thành phần, cấu hình, dữ liệu hoặc transaction | Đối chiếu dữ liệu qua từng ranh giới |

**Flaky test** là test cho kết quả không nhất quán khi điều kiện được cho là không đổi. Tên gọi “flaky” chỉ mô tả hiện tượng; nguyên nhân có thể nằm ở test, hạ tầng **hoặc defect thật của sản phẩm**. Không được tự động bỏ qua test flaky để làm pipeline xanh mà không theo dõi rủi ro.

### 8.2. Ví dụ: lỗi đồng thời không dễ tái hiện

Một trang checkout nhận callback thành công từ cổng thanh toán. Mười nghìn giao dịch đầu tiên trông đúng; một giao dịch ghi nhận thanh toán hai lần. Nhóm nghi cơ chế idempotency.

**Bước kiểm thử:** ghi lại hai bản ghi cùng giao dịch, ID sự kiện, thời điểm đến và trạng thái các consumer. **Bước chẩn đoán:** tạo hai callback có cùng ID, buộc chúng đến gần như đồng thời, kiểm tra khóa/ràng buộc DB và thứ tự transaction. Nếu chạy tuần tự vẫn đúng, đó là bằng chứng lỗi liên quan concurrency, nhưng chưa khẳng định một dòng mã cụ thể.

**Bước sửa:** khi đã xác nhận race condition, có thể cần cơ chế idempotency có tính nguyên tử, ràng buộc duy nhất hoặc xử lý transaction phù hợp. **Bước xác nhận:** chạy lại trường hợp cạnh tranh, retry khi mất phản hồi, kiểm tra số bản ghi, số lần phát sinh tác dụng phụ và regression trên các trạng thái thanh toán khác.

Không nên coi “chạy lại 100 lần không thấy lỗi” là chứng minh đã sửa xong. Việc lặp nhiều lần chỉ tăng bằng chứng trong những lịch thực thi và cấu hình đã thử.

### 8.3. Lỗi chỉ xuất hiện trong production

Nếu staging không tái hiện được, cần so sánh cấu hình, phiên bản, dữ liệu, tải, vùng mạng, thời gian, cache, feature flag, tích hợp và quyền. Sử dụng log/tracing an toàn, tránh lấy dữ liệu nhạy cảm không cần thiết. Có thể dùng môi trường giả lập gần production, chạy canary có giám sát hoặc phân tích bản ghi lỗi đã khử định danh theo quy định dự án.

**“Không tái hiện được” không có nghĩa “không tồn tại”.** Ghi trạng thái chưa kết luận, mức ảnh hưởng và kế hoạch tiếp tục quan sát. Với sự cố đang gây hại lớn, quyết định rollback/tắt tính năng/giới hạn lưu lượng có thể cần ưu tiên trước việc tìm nguyên nhân hoàn chỉnh.

## 9. Sửa lỗi đúng chỗ: khắc phục, giảm thiểu và phòng ngừa

| Hoạt động | Mục đích | Ví dụ |
| --- | --- | --- |
| **Fix nguyên nhân trực tiếp** | Loại bỏ defect đã được xác nhận | Đổi toán tử điều kiện từ \`>\` sang \`>=\` ở luồng tính phí đúng |
| **Mitigation / workaround** | Giảm thiệt hại trong khi chưa có bản sửa triệt để | Tắt tạm chính sách tính phí tự động tại một vùng và tính thủ công có kiểm soát |
| **Rollback** | Quay về phiên bản/cấu hình ổn định đã biết | Tắt bản phát hành gây failure sau deploy |
| **Data repair** | Khắc phục hậu quả đã xảy ra trong dữ liệu | Hoàn trả phí thu thừa và đối soát đơn bị ảnh hưởng |
| **Preventive action** | Giảm khả năng tạo lại defect cùng kiểu | Bổ sung test biên, review yêu cầu, quy tắc phân tích dữ liệu tiền |

Một mitigation không tự động xóa defect; một bản sửa code không tự động khôi phục dữ liệu đã bị hỏng. Khi lỗi gây sai lệch tiền hoặc dữ liệu, nhóm phải xem xét cả **sửa phần mềm trong tương lai** và **sửa hậu quả lịch sử** theo quy trình có kiểm soát.

### 9.1. Tránh bản sửa có tác dụng phụ không được đánh giá

Trước khi sửa, hãy hỏi:

- Điều kiện này có được dùng ở nhiều tính năng không? Một thay đổi trong hàm chung có thể ảnh hưởng những nơi khác.
- Yêu cầu hiện tại có ngoại lệ theo vùng, loại người dùng, tiền tệ hoặc chương trình khuyến mãi không?
- Có đổi hợp đồng API, schema DB, luồng sự kiện hoặc cách xử lý lỗi không?
- Nếu thay đổi dữ liệu hiện hữu, cần migration/rollback không?
- Có cần sửa test, tài liệu, cấu hình, dashboard/monitoring cùng lúc không?

Ưu tiên bản sửa có phạm vi nhỏ, dễ review và có bằng chứng rõ; tuy nhiên, **sửa ít dòng** không phải luôn tốt nếu thiếu phòng vệ ở ranh giới quan trọng. Một bug do tranh chấp transaction có thể yêu cầu thay đổi thiết kế đồng bộ hóa thay vì thêm một câu \`if\`.

### 9.2. Khi nào ghi “fixed”?

Tùy workflow nhóm, trạng thái **FIXED** có thể chỉ rằng lập trình viên đã nộp thay đổi; **VERIFIED/CLOSED** thường yêu cầu test xác nhận đạt trong build có chứa bản sửa. Cần thống nhất ý nghĩa nhãn giữa developer, tester và người phụ trách phát hành.

Việc merge code, deploy hay đóng issue không thể tự đại diện cho bằng chứng chạy test. Luôn ghi bản build chứa fix, kết quả retest, các ca regression liên quan và hạn chế còn tồn tại.

## 10. Confirmation testing, regression testing, verification và validation

Đây là bốn khái niệm gần nhau, nên cần dùng nhất quán:

| Khái niệm | Mục tiêu | Trong ví dụ phí vận chuyển |
| --- | --- | --- |
| **Confirmation testing / retesting** | Kiểm tra chính defect đã báo có còn tái hiện sau khi sửa không | Chạy lại SHIP-02 trên build mới, phí phải bằng 0 |
| **Regression testing** | Phát hiện defect mới phát sinh ở phần khác do thay đổi | Chạy các trường hợp 499.999/500.001, nhiều phương thức vận chuyển, ưu đãi, đơn hoàn/hủy liên quan |
| **Verification** | Kiểm tra bản thay đổi đáp ứng đúng đặc tả, thiết kế hoặc các điều kiện đã xác định | Chính sách từ 500.000 VND và các ràng buộc đầu vào được thực thi đúng |
| **Validation** | Kiểm tra giải pháp đáp ứng nhu cầu thật và cách dùng mong muốn | Người phụ trách xác nhận chính sách miễn phí vận chuyển giúp khách hàng thấy tổng tiền chính xác |

Retest và regression thường đều là **hoạt động kiểm thử động**; verification/validation là **mục tiêu đánh giá** rộng hơn và có thể sử dụng review, demo, thử nghiệm chấp nhận cùng các hoạt động khác. Không nên dùng bốn thuật ngữ như nhãn thay thế nhau.

### 10.1. Quy trình kiểm chứng bản sửa theo mức rủi ro

1. **Đảm bảo đúng build:** kiểm tra commit/build tag chứa thay đổi, cấu hình và môi trường.
2. **Retest nguyên mẫu:** tái hiện tình huống từng fail với dữ liệu kiểm soát được.
3. **Chạy các ca lân cận:** vùng biên, phân vùng đầu vào liên quan, trạng thái trước/sau.
4. **Regression theo tác động:** xem đường gọi hàm, dịch vụ tích hợp, schema, quy tắc nghiệp vụ, luồng người dùng.
5. **Chạy cấp độ phù hợp:** unit → integration → system/acceptance tùy nơi defect có thể phát sinh; không bắt buộc mọi bản sửa đều chạy toàn bộ hệ thống nếu không có lý do.
6. **Ghi rủi ro còn lại:** test chưa chạy, môi trường khác production, tính bất định về concurrency hoặc phụ thuộc ngoài.

Đối với defect bảo mật, thanh toán, an toàn hoặc mất dữ liệu, cần đánh giá mức bao phủ và người phê duyệt kỹ hơn. Không có một số lượng ca cố định bảo đảm “đủ” cho mọi bản sửa.

### 10.2. Bảng truy vết từ bug đến bằng chứng sửa

| Mục | Ví dụ | Mục đích |
| --- | --- | --- |
| Requirement | R-SHIP-01: miễn phí từ 500.000 VND | Oracle nghiệp vụ |
| Defect ID | SHIP-BUG-017 | Mô tả failure đã quan sát |
| Reproducer | SHIP-02: 500.000 VND | Điều kiện để xác nhận lại |
| Root-cause evidence | Đường mã dùng \`>\`; input đúng 500.000 VND | Chứng minh cơ chế gây sai |
| Change | Bản sửa tại hàm tính phí và review liên quan | Liên kết sửa với nguyên nhân |
| Retest result | SHIP-02 PASS trên build đã sửa | Xác nhận failure cũ không còn ở ca này |
| Regression result | SHIP-01/03/04 và luồng giảm giá PASS | Phát hiện tác dụng phụ trong phạm vi được chọn |
| Residual risk | Chưa thử cấu hình vùng mới hoặc tích hợp khác | Giới hạn của kết luận |

## 11. Trạng thái xử lý defect và phối hợp trong nhóm

Một workflow minh họa:

~~~mermaid
flowchart LR
    A["New / Reported"] --> B["Triage"]
    B -->|Thông tin thiếu| C["Need info"]
    C --> B
    B -->|Defect được chấp nhận| D["In progress"]
    B -->|Không phải defect sản phẩm| E["Rejected / Test issue / As designed"]
    D --> F["Fixed / Ready for test"]
    F --> G["Retest + regression phù hợp"]
    G -->|Đạt| H["Verified / Closed"]
    G -->|Chưa đạt| I["Reopened"]
    I --> D
~~~

Các nhãn cụ thể do từng đội quy định. “Rejected” không nên dùng để che giấu failure có thật; phải ghi lý do và bằng chứng. “Cannot reproduce” cần kèm hoàn cảnh đã thử, log và khả năng theo dõi tiếp nếu hậu quả lớn.

| Vai trò | Trách nhiệm phổ biến |
| --- | --- |
| **Tester/QA** | Thiết kế và chạy test, ghi actual/expected, tái hiện, báo cáo, retest và đánh giá regression |
| **Developer** | Phân tích luồng mã, giả thuyết nguyên nhân, sửa defect, bổ sung kiểm thử cần thiết và review |
| **Product owner / người phụ trách nghiệp vụ** | Làm rõ oracle, mức ảnh hưởng đối với người dùng và điều kiện chấp nhận |
| **SRE/operations hoặc nhóm nền tảng** | Hỗ trợ log, metrics, cấu hình, môi trường, sự cố production và giám sát |
| **Người quyết định phát hành** | Cân nhắc defect còn mở, bằng chứng đã có và rủi ro chấp nhận theo thẩm quyền |

Vai trò có thể chồng lấn, nhưng thông tin bàn giao cần rõ: **ai ghi nhận failure, ai đang chẩn đoán, ai sửa, ai kiểm chứng và ai quyết định**. Không mặc định mọi bug đều do cùng một người tìm ra, sửa và đóng.

## 12. Những lỗi tư duy thường gặp khi xử lý defect

| Nhận định dễ sai | Vì sao sai | Cách làm tốt hơn |
| --- | --- | --- |
| “Test fail tức là code có bug.” | Test/oracle/dữ liệu/môi trường cũng có thể sai. | Phân loại kết quả và kiểm tra tiền điều kiện trước khi kết luận. |
| “Có stack trace nên đã biết root cause.” | Stack trace thường chỉ ra chỗ failure biểu lộ. | Tìm điều kiện gây lỗi và chuỗi nguyên nhân. |
| “Chỉ cần chạy lại test cũ pass là xong.” | Test cũ không đo được mọi tác dụng phụ. | Retest rồi regression theo phạm vi ảnh hưởng. |
| “Đổi vài dòng cho xanh CI là fix.” | Có thể che failure, không xử lý nguyên nhân. | Kiểm chứng giả thuyết và kiểm tra kết quả nghiệp vụ. |
| “Không tái hiện thì không có bug.” | Điều kiện tải, dữ liệu và timing có thể hiếm. | Giữ bằng chứng, so sánh môi trường, tiếp tục giám sát. |
| “Flaky test cứ bỏ qua.” | Có thể che race condition hoặc defect thật. | Điều tra nguồn bất định và ghi rủi ro. |
| “Sửa code là khôi phục được mọi hậu quả.” | Dữ liệu sai và khách bị ảnh hưởng vẫn tồn tại. | Kế hoạch đối soát, data repair, bồi hoàn nếu cần. |
| “Lỗi do tester không thử đúng ca.” | Chỉ tìm người chịu lỗi không giúp sửa cơ chế hệ thống. | Phân tích nguyên nhân trực tiếp và thiếu sót quy trình, cải thiện phòng ngừa. |
| “100% test pass là không còn defect.” | Bộ test hữu hạn chỉ bao phủ những điều kiện và oracle đã chọn. | Báo cáo coverage, giới hạn và rủi ro còn lại. |

## 13. Thực hành phân biệt phát hiện, chẩn đoán và sửa lỗi

### Bài 1 — Phân loại phát biểu

Hãy gắn nhãn **TEST**, **DIAGNOSE**, **FIX** hoặc **VERIFY FIX** cho các hành động:

1. Chạy test với đơn hàng 500.000 VND, quan sát phí 30.000 VND và ghi FAIL.
2. So sánh giá trị \`subtotal\` ở client và server, kiểm tra xem điều kiện \`>\` có được chạy không.
3. Đổi điều kiện so sánh theo quy tắc đã phê duyệt và tạo pull request.
4. Chạy lại ca 500.000 VND trên build mới và xác nhận phí bằng 0.
5. Chạy lại luồng áp khuyến mãi, trả hàng và tính phí trên nhiều giá trị lân cận.

**Gợi ý:** (1) TEST; (2) DIAGNOSE; (3) FIX; (4) VERIFY FIX bằng retest; (5) VERIFY FIX bằng regression testing. Các hoạt động có thể do cùng một người thực hiện.

### Bài 2 — Lập giả thuyết có thể kiểm tra

API đăng nhập trả 401 cho một tài khoản hợp lệ, nhưng chỉ ở môi trường staging. Viết ít nhất **ba giả thuyết** và một cách kiểm tra cho mỗi giả thuyết.

**Gợi ý:**

| Giả thuyết | Kiểm tra |
| --- | --- |
| Dữ liệu tài khoản/test bị thiếu hoặc mật khẩu sai | So sánh trạng thái người dùng, dữ liệu seed, xác thực bằng tài khoản chuẩn đã kiểm soát |
| Cấu hình khóa/kho danh tính khác môi trường khác | So sánh cấu hình được phép kiểm tra và log xác thực, không công khai secret |
| Quy tắc khóa tài khoản/tần suất thất bại kích hoạt | Kiểm tra trạng thái khóa, thời gian và sự kiện xác thực theo trace ID |
| Test kỳ vọng 200 nhưng tài khoản chưa được kích hoạt | Đối chiếu hợp đồng đăng nhập và yêu cầu xác thực tài khoản |

Không có đủ chứng cứ thì chưa kết luận “API login bị lỗi”. Nếu staging phụ thuộc dịch vụ ngoài, cần kiểm tra tình trạng tích hợp.

### Bài 3 — Thiết kế retest và regression

Một defect làm đơn hàng đã hủy vẫn được đánh dấu “đã thanh toán” khi webhook đến muộn. Lập kế hoạch tối thiểu:

- Ca **retest**: tạo đơn, hủy đơn, gửi webhook thành công đến muộn, kiểm tra trạng thái cuối và quy tắc xử lý hoàn tiền/đối soát theo yêu cầu đã xác nhận.
- Các ca **regression**: webhook đến đúng thứ tự, webhook lặp, hủy khi đang chờ thanh toán, retry sau timeout, giao dịch thất bại và đơn hoàn thành bình thường.
- **Điểm quan sát:** trạng thái đơn, bản ghi thanh toán, sự kiện phát đi, log/trace và dữ liệu được hoàn nguyên.
- **Khoảng trống:** hành vi thật của đối tác trong production, sự kiện song song dưới tải cao và các trạng thái ngoài mô hình đã thử.

**Gợi ý:** Không tự đặt kết quả “luôn bỏ qua webhook đến muộn” nếu nghiệp vụ có yêu cầu ghi nhận tiền đến muộn rồi hoàn tiền. Trước hết phải xác nhận oracle; sau đó viết expected result cụ thể.

### Bài 4 — Đọc một báo cáo lỗi mơ hồ

Bạn nhận bug: “Trang giỏ hàng đôi khi không tính đúng. Severity: Critical. Nhờ dev sửa gấp.”

Hãy đề xuất thông tin cần bổ sung để triage trước khi sửa. Đáp án gợi ý: đường dẫn/chức năng, cách tái hiện, giá trị giỏ hàng, quy tắc giá, expected/actual, tần suất, phiên bản, môi trường, ảnh hưởng thực tế, log và dữ liệu đã che thông tin nhạy cảm. Severity cần được đánh giá theo hậu quả, không suy ra chỉ từ từ “đôi khi”.

### Bài 5 — Phân tích một vòng xử lý

Một UI test tự động lúc PASS lúc FAIL do đôi khi không tìm thấy nút “Đặt hàng”. Lập bảng cho ba khả năng: **nút tải chậm**, **nút không được render do defect**, **test dùng locator không ổn định**. Với mỗi khả năng, nêu quan sát phân biệt và hành động.

**Gợi ý:** Đo thời điểm nút xuất hiện và trạng thái API; xem DOM/screenshot/console khi fail; đối chiếu locator với thuộc tính ổn định; so sánh trong điều kiện tải khác nhau. Nếu chức năng mất nút do lỗi sản phẩm thì sửa sản phẩm; nếu locator sai thì sửa test; nếu render chậm vượt tiêu chí trải nghiệm thì xem đó là rủi ro sản phẩm chứ không chỉ tăng timeout cho script.

## 14. Checklist áp dụng trong một lần xử lý lỗi

### Khi phát hiện

- [ ] Có **expected result** từ yêu cầu/hợp đồng phù hợp và đã xác nhận cách hiểu.
- [ ] Có **actual result**, dữ liệu, tiền điều kiện, môi trường, phiên bản và các bước tái hiện.
- [ ] Có bằng chứng (log/trace/screenshot/DB nếu phù hợp), không lộ dữ liệu nhạy cảm.
- [ ] Phân biệt được FAIL với BLOCKED, NOT RUN và INCONCLUSIVE.
- [ ] Mô tả tác động và mức ưu tiên dựa trên rủi ro, không đoán root cause.

### Khi chẩn đoán

- [ ] Xem xét lỗi ở sản phẩm, test, oracle, dữ liệu hoặc môi trường.
- [ ] Có giả thuyết cụ thể và thử nghiệm có thể bác bỏ giả thuyết.
- [ ] Đã kiểm tra đường chạy và dữ liệu runtime thực tế; không chỉ đọc một đoạn code gần lỗi.
- [ ] Có giải thích được chuỗi điều kiện kích hoạt, failure và nguyên nhân có bằng chứng.
- [ ] Ghi nhận những điều chưa tái hiện, chưa kết luận hoặc cần giám sát thêm.

### Khi sửa và xác nhận

- [ ] Bản sửa giải quyết nguyên nhân đã biết hoặc mitigation được ghi rõ là tạm thời.
- [ ] Có review cần thiết, kiểm tra tác dụng phụ và kế hoạch xử lý dữ liệu bị ảnh hưởng nếu có.
- [ ] Retest đúng failure cũ trên build chứa bản sửa, với cùng tiền điều kiện phù hợp.
- [ ] Regression cover các biên, nhánh, trạng thái và tích hợp chịu ảnh hưởng theo rủi ro.
- [ ] Kết quả thực thi, test chưa chạy, môi trường và rủi ro còn lại được ghi minh bạch.
- [ ] Defect chỉ đóng theo tiêu chí đã thống nhất và có liên kết giữa issue, bản sửa và bằng chứng.

## 15. Ghi nhớ

**Kiểm thử trả lời “có sai lệch nào đã được quan sát?”; chẩn đoán trả lời “vì sao sai lệch ấy xuất hiện?”; sửa lỗi trả lời “thay đổi gì để loại bỏ nguyên nhân và xử lý hậu quả?”.** Các câu trả lời nối tiếp nhau nhưng không thể dùng kết quả của bước này thay cho bằng chứng của bước khác.

Một nhóm làm việc hiệu quả sẽ ghi nhận failure khách quan, chẩn đoán bằng giả thuyết có thể kiểm chứng, sửa đúng nguyên nhân, **retest** trường hợp đã fail và **regression test** những vùng bị ảnh hưởng. Điều quan trọng nhất là trình bày rõ những gì đã kiểm tra, bằng chứng nào hỗ trợ kết luận và những rủi ro nào vẫn còn sau bản sửa.
