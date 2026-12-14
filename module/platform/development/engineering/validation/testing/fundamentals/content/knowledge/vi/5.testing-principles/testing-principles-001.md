# Kiểm thử cho thấy sự hiện diện của khiếm khuyết và giới hạn của kết luận không có lỗi

## 1. Mục tiêu: hiểu một kết quả Pass thực sự chứng minh được điều gì

Một nhóm phát triển ứng dụng bán hàng chạy 300 test case. Tất cả đều **Pass**. Nhóm công bố: “Đã kiểm thử xong, hệ thống không có lỗi”. Ngày phát hành, một khách hàng có giỏ hàng trị giá 490.000 đồng và phí vận chuyển 20.000 đồng lại được hưởng mã giảm giá chỉ dành cho đơn hàng từ 500.000 đồng. Điều gì đã xảy ra?

Câu trả lời liên quan đến nguyên tắc căn bản:

> **Kiểm thử có thể chỉ ra sự hiện diện của khiếm khuyết, nhưng việc không phát hiện được lỗi qua một tập kiểm thử không tự chứng minh phần mềm hoàn toàn không có khiếm khuyết.**

Trong chương **Nguyên tắc kiểm thử** thuộc module **VALIDATION_TESTING_FUNDAMENTALS**, bài này giúp người học suy luận từ bằng chứng kiểm thử theo đúng giới hạn: phân biệt error, defect, failure; hiểu verification và validation; thiết kế test case có sức phát hiện sai sót; chuẩn bị dữ liệu, trạng thái và môi trường; kết hợp kiểm thử thủ công/tự động; ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

Sau bài học, bạn có thể:

1. Giải thích vì sao **một phản ví dụ đáng tin cậy** có thể bác bỏ tuyên bố “phần mềm luôn đúng”, trong khi nhiều ca Pass chỉ cho kết luận có phạm vi.
2. Phân biệt **hành vi sai đã quan sát** với **nguyên nhân khiếm khuyết đang được nghi ngờ**.
3. Nhận diện những lý do khiến test Pass dù defect vẫn tồn tại: điều kiện chưa kích hoạt, oracle yếu, thiếu điểm quan sát, môi trường chưa đại diện.
4. Chọn phân vùng dữ liệu, giá trị biên, trạng thái, tổ hợp điều kiện và môi trường để tăng khả năng phát hiện sai lệch.
5. Giải thích vì sao 100% statement coverage hoặc tỷ lệ Pass cao vẫn không bảo đảm không còn defect.
6. Viết test summary nêu rõ phạm vi, bằng chứng, khoảng trống và rủi ro còn lại, phục vụ quyết định phát hành.

**Bối cảnh xuyên suốt (giả định học tập):** Một ứng dụng thương mại điện tử có mã SAVE10 giảm 10% tiền hàng, tối đa 100.000 VND, nếu tiền hàng từ 500.000 VND trở lên. Phí vận chuyển không được tính vào ngưỡng. Quy tắc được đặt ra để minh họa kỹ thuật kiểm thử, không đại diện cho chính sách thực tế của bất kỳ doanh nghiệp nào.

## 2. Cốt lõi logic của nguyên tắc

### 2.1. Phát hiện một trường hợp sai và chứng minh tất cả trường hợp đúng khác nhau

Gọi:

- \(D\) là tập những điều kiện mà phần mềm được yêu cầu xử lý.
- \(f(x)\) là kết quả thực tế khi chạy với điều kiện \(x\).
- \(s(x)\) là kết quả kỳ vọng dựa trên đặc tả hoặc quy tắc được xác nhận.

Nếu một phép kiểm thử xác định được điều kiện \(x_0\) mà:

\[
f(x_0) \ne s(x_0)
\]

thì đây là **một phản ví dụ** cho tuyên bố rằng phần mềm luôn đúng trên toàn bộ miền yêu cầu \(D\), với điều kiện kết quả kỳ vọng và cách quan sát đáng tin cậy.

Ngược lại, khi kiểm tra một tập hữu hạn \(T\) rồi thấy:

\[
\forall x \in T,\quad f(x)=s(x)
\]

ta mới xác nhận được tính đúng **trong những trường hợp thuộc \(T\) theo phép đo hiện có**. Nếu \(T\) chỉ là một phần của \(D\), kết luận đó không tự suy ra:

\[
\forall x \in D,\quad f(x)=s(x)
\]

Sự khác biệt giữa **“có tồn tại một trường hợp sai”** và **“mọi trường hợp đều đúng”** là nền tảng để hiểu nguyên tắc này.

### 2.2. Test Pass có giá trị, nhưng giá trị ấy có giới hạn

Một test Pass không vô ích. Nó cho thấy trong lần chạy được ghi nhận, các assertion của test được đáp ứng. Nếu dữ liệu, oracle, môi trường và điểm quan sát đều phù hợp, nó là **bằng chứng tích cực** cho chất lượng trong phạm vi đã thử.

| Phát biểu | Mức độ có căn cứ |
| --- | --- |
| “Test ngưỡng 500.000 VND trên build A đã Pass trong staging B.” | Có thể xác minh nếu có bản ghi kết quả và thông tin chạy |
| “Các ca kiểm thử biên đã chọn chưa ghi nhận failure.” | Hợp lý trong phạm vi ca đã chọn |
| “Không có defect trong chức năng giảm giá.” | Vượt quá dữ liệu nếu chưa chứng minh tất cả điều kiện liên quan |
| “Sản phẩm không còn bất kỳ lỗi nào.” | Khẳng định tuyệt đối, không suy ra từ test hữu hạn |
| “Chưa phát hiện lỗi nghiêm trọng trong phạm vi đã kiểm tra; còn rủi ro về retry và đồng thời.” | Thích hợp cho báo cáo theo rủi ro |

**Nguyên tắc không nói rằng kiểm thử không thể giảm rủi ro.** Nó giúp ta dùng kết quả đúng cách: càng có nhiều bằng chứng chất lượng, mức tin cậy thường càng tốt, nhưng không biến sự không chắc chắn thành số 0 một cách tùy tiện.

### 2.3. Kết luận còn phụ thuộc vào điều được xác minh

Ngay khi mọi test đều Pass, có thể xảy ra tình huống **đặc tả viết chưa đúng nhu cầu thực tế**. Ví dụ, hệ thống áp mã đúng theo đặc tả nhưng người dùng hiểu nhầm khi mã có hiệu lực hoặc không thấy vì sao bị từ chối.

- **Verification** giúp xác minh xây sản phẩm phù hợp yêu cầu/thiết kế được xác định.
- **Validation** giúp xác nhận giải pháp có đáp ứng mục đích và hoàn cảnh sử dụng thực tế.

Pass các bài kiểm thử verification không tự chứng minh validation đã đạt. Khi đánh giá chất lượng, cần xác định trước **claim** cần chứng minh và loại bằng chứng tương ứng.

## 3. Error, defect và failure trong quá trình phát hiện lỗi

### 3.1. Mỗi thuật ngữ chỉ một khía cạnh khác nhau

| Thuật ngữ | Diễn giải | Ví dụ SAVE10 |
| --- | --- | --- |
| **Error** — sai sót của con người | Quyết định, nhận định hoặc hành động sai khi phân tích, thiết kế, lập trình hay vận hành | Lập trình viên hiểu nhầm “tiền hàng” thành “tiền hàng cộng vận chuyển” |
| **Defect / bug** — khiếm khuyết | Điểm sai đã nằm trong yêu cầu, thiết kế, mã, cấu hình hoặc hiện vật khác | Điều kiện ngưỡng tính nhầm cả phí vận chuyển |
| **Failure** — hành vi sai khi thực thi | Sản phẩm biểu hiện khác kết quả được yêu cầu | Giỏ có 490.000 tiền hàng + 20.000 phí ship vẫn được giảm 49.000 |

Một defect tồn tại trong mã không nhất thiết gây failure **ở mọi lần chạy**. Nếu giỏ có tiền hàng 600.000 VND, cả thuật toán đúng lẫn thuật toán cộng ship sai đều cho kết quả đủ điều kiện. Chỉ với dữ liệu thích hợp mới thấy sự khác biệt.

~~~mermaid
flowchart TD
    A["Sai sót của con người"] --> B["Defect xuất hiện trong hiện vật"]
    B --> C{"Điều kiện chạy có kích hoạt defect?"}
    C -- "Chưa" --> D["Có thể Pass dù defect còn tồn tại"]
    C -- "Có" --> E["Sai lệch xuất hiện trong xử lý"]
    E --> F{"Test có điểm quan sát và oracle phù hợp?"}
    F -- "Không" --> G["Sai lệch có thể bị bỏ sót"]
    F -- "Có" --> H["Failure được phát hiện và lưu bằng chứng"]
~~~

Sơ đồ là mô hình giải thích. Trên hệ thống thật, một failure có thể liên quan nhiều nguyên nhân ở mã, dữ liệu, cấu hình và hạ tầng; không nên tự xác định nguyên nhân gốc chỉ bằng việc thấy một hiện tượng.

### 3.2. Test Fail chưa tự động chứng minh defect sản phẩm

Nếu một test hiện “Expected 50.000, Actual 0”, cần hỏi:

1. **Expected có đúng không?** Căn cứ đã được nghiệp vụ chốt chưa? Có các điều kiện khác như mã hết hạn, loại sản phẩm không được giảm hay không?
2. **Precondition có đúng không?** Giỏ có đúng tiền hàng, tài khoản có quyền, mã chưa áp trước đó?
3. **Test harness có hoạt động đúng không?** Test script có đọc nhầm trường hoặc kiểm tra trước khi xử lý kết thúc?
4. **Môi trường có phù hợp không?** Đúng build, cấu hình, migration, feature flag và dữ liệu seed?
5. **Actual có thể tái hiện không?** Có request ID, timestamp, response, trạng thái cuối để so sánh?

Khi test thực thi hợp lệ và kết quả lệch oracle đáng tin cậy, ta có cơ sở báo defect. Nhưng việc chẩn đoán chính xác **defect ở đâu** vẫn cần điều tra.

Nếu không thể chạy test vì dịch vụ hoặc môi trường chưa sẵn sàng, ghi **Blocked**. Đừng biến lỗi môi trường ngăn cản thực thi thành kết quả Fail của một chức năng chưa được kiểm tra.

### 3.3. Oracle là điều kiện để nhận biết sai

**Test oracle** là căn cứ dùng để xác định kết quả kỳ vọng. Có thể lấy từ:

- Yêu cầu chức năng và tiêu chí chấp nhận đã được phê duyệt.
- Hợp đồng API, quy tắc dữ liệu, thiết kế trạng thái.
- Mô hình tính toán tham chiếu đã được kiểm chứng.
- Quy tắc nghiệp vụ hoặc quy định áp dụng được người có thẩm quyền xác nhận.
- Các đặc tính bất biến, ví dụ tổng giảm không âm và không vượt trần.

Nếu oracle sai, test có thể **Fail giả** hoặc **Pass giả**. Vì vậy tăng assertion mà không xác nhận nguồn expected chưa chắc giúp phát hiện defect tốt hơn.

## 4. Ví dụ thực hành: 100 test Pass vẫn không tìm thấy defect tính ngưỡng

### 4.1. Đặc tả minh họa

Giả định các quy tắc sau đã được xác nhận:

| Mã | Yêu cầu |
| --- | --- |
| R1 | SAVE10 chỉ áp dụng khi tiền hàng đủ điều kiện từ **500.000 VND** |
| R2 | Phí giao hàng **không tính** vào điều kiện ngưỡng |
| R3 | Mức giảm bằng **10% tiền hàng**, tối đa **100.000 VND**, làm tròn xuống VND |
| R4 | Mã phải còn hiệu lực |
| R5 | Không cộng dồn cùng mã hai lần trên một đơn |

Cần phân biệt mức giảm với tổng thanh toán. Ví dụ hàng 500.000 + ship 20.000 sẽ giảm 50.000, tổng thanh toán là **470.000 VND** nếu không có khoản khác.

### 4.2. Một hàm có defect cố ý

~~~python
def calculate_save10_discount_vnd(
    subtotal_vnd: int,
    shipping_vnd: int,
    is_active: bool,
) -> int:
    # SAI CỐ Ý: phí vận chuyển không được tính vào ngưỡng.
    is_eligible = subtotal_vnd + shipping_vnd >= 500_000

    if not is_active or not is_eligible:
        return 0

    return min(subtotal_vnd // 10, 100_000)
~~~

Hàm được rút gọn chỉ để minh họa **một defect** trong việc xét điều kiện ngưỡng; nó chưa xử lý trạng thái đã áp mã và nhiều quy tắc khác của hệ thống thật.

### 4.3. Tại sao các ca thông thường đều Pass?

| Case | Tiền hàng | Shipping | Active? | Expected giảm | Actual hàm lỗi | Kết quả |
| --- | ---: | ---: | --- | ---: | ---: | --- |
| TC-01 | 600.000 | 0 | Có | 60.000 | 60.000 | Pass |
| TC-02 | 750.000 | 30.000 | Có | 75.000 | 75.000 | Pass |
| TC-03 | 1.200.000 | 0 | Có | 100.000 | 100.000 | Pass |
| TC-04 | 400.000 | 20.000 | Có | 0 | 0 | Pass |
| **TC-05** | **490.000** | **20.000** | **Có** | **0** | **49.000** | **Fail** |
| TC-06 | 490.000 | 20.000 | Không | 0 | 0 | Pass |

Các ca TC-01 đến TC-04 đã kiểm tra được những hành vi thật, nhưng **không phân biệt** được thuật toán đúng với thuật toán xét ngưỡng sai. Dữ liệu của **TC-05** mới gây ra sự khác biệt.

TC-06 còn cho thấy: đầu vào tiền gần giống TC-05 nhưng mã inactive nên phép tính trả 0; điều kiện kích hoạt defect không biểu hiện ở đầu ra. Cần xem **tổ hợp dữ liệu và trạng thái**, không chỉ một giá trị tiền.

### 4.4. Viết test case phát hiện sai sót

~~~python
import pytest


@pytest.mark.parametrize(
    "subtotal_vnd,shipping_vnd,is_active,expected",
    [
        (400_000, 20_000, True, 0),
        (499_999, 0, True, 0),
        (500_000, 0, True, 50_000),
        (500_001, 0, True, 50_000),
        (490_000, 20_000, True, 0),  # Ca phát hiện lỗi.
        (1_200_000, 0, True, 100_000),
        (490_000, 20_000, False, 0),
    ],
)
def test_save10_discount(
    subtotal_vnd, shipping_vnd, is_active, expected
):
    actual = calculate_save10_discount_vnd(
        subtotal_vnd=subtotal_vnd,
        shipping_vnd=shipping_vnd,
        is_active=is_active,
    )
    assert actual == expected
~~~

Trong minh họa này, ca **490.000 + 20.000 + active** sẽ Fail vì hàm tính giảm 49.000 thay vì 0. Đoạn kiểm thử cần được nối với triển khai thật và dữ liệu thật của dự án trước khi có thể xem là một phép kiểm thử sản phẩm.

**Bài học:** Một test case có sức phát hiện lỗi là test được chọn để buộc sản phẩm phân biệt giữa **hành vi đúng** và **một kiểu sai sót có thể xảy ra**, chứ không chỉ lặp lại các giá trị bình thường.

## 5. Bốn lý do phổ biến khiến defect còn tồn tại nhưng kết quả test vẫn Pass

### 5.1. Điều kiện chưa kích hoạt defect

Một defect có thể chỉ lộ khi:

- Giá trị sát biên: 499.999 so với 500.000.
- Một trạng thái hiếm: mã đã áp, đơn đang thanh toán, token vừa hết hạn.
- Chuỗi thao tác khác thường: áp mã → reload → sửa giỏ → áp lại.
- Nhiều request đồng thời, không chỉ thao tác tuần tự.
- Mạng chậm, timeout, thời điểm sát mốc hết hiệu lực.

Nếu test không chạm các điều kiện đó, defect có thể không tạo failure được quan sát.

### 5.2. Test không kiểm tra đúng hậu quả

Ví dụ UI hiện thông báo “Mã hợp lệ”, nhưng số tiền trong database bị lưu sai. Nếu test chỉ kiểm tra popup, test có thể Pass. Đối với kết luận về tính đúng tiền thanh toán, phải xem **mức giảm, tổng thanh toán và trạng thái dữ liệu cuối ở nguồn có thẩm quyền**.

### 5.3. Bộ test có oracle hoặc assertion yếu

Các assertion như “HTTP status = 200”, “không ném exception”, “nút có thể bấm được” là hữu ích cho một số claim nhưng không đủ để chứng minh nhiều quy tắc nghiệp vụ. Trong kiểm thử tính tiền, assertion nên kiểm tra **số tiền mong đợi và các điều kiện hợp lệ**.

### 5.4. Môi trường chưa đại diện hoặc test có lỗi

Một kết quả trên local có thể khác staging vì build, feature flag, DB, timezone, dữ liệu, dịch vụ phụ thuộc hoặc tải. Ngoài ra, test script có thể bỏ qua assertion, đọc dữ liệu cũ, phụ thuộc thứ tự thực thi hoặc dùng mock luôn trả thành công.

Những vấn đề này không làm mọi kết quả Pass vô giá trị; chúng giúp xác định **độ tin cậy và phạm vi của bằng chứng**.

## 6. Không gian kiểm thử mở rộng rất nhanh

Ngay chức năng SAVE10 cũng phụ thuộc nhiều yếu tố:

- **Dữ liệu:** tiền hàng, shipping, số lượng, loại sản phẩm, tiền tệ.
- **Điều kiện nghiệp vụ:** mã đúng/sai/hết hạn, khách đủ điều kiện, mức trần.
- **Trạng thái:** đơn mới, đã áp mã, đã thanh toán, bị hủy, đang chờ xử lý.
- **Chuỗi hành động:** áp một lần, retry, reload, thay đổi giỏ, đổi tài khoản.
- **Môi trường:** build, trình duyệt, backend, DB, timezone, feature flag.
- **Thời điểm và tải:** request đồng thời, timeout, job nền, mất kết nối.

Chỉ giả sử 10 giá trị tiền hàng × 3 loại ship × 3 trạng thái mã × 4 chuỗi hành động × 3 điều kiện mạng × 2 phiên bản ứng dụng, ta đã có:

\[
10 \times 3 \times 3 \times 4 \times 3 \times 2 = 2160
\]

tổ hợp. Sản phẩm thực tế có số lượng giá trị, trạng thái và thứ tự lớn hơn rất nhiều. **Kiểm thử toàn bộ tất cả điều kiện** thường không khả thi.

Vì vậy phải chọn các phép kiểm tra có căn cứ: nhắm đến nơi xác suất defect hoặc hậu quả của failure cao, đồng thời ghi rõ những gì **chưa kiểm thử**.

## 7. Tăng khả năng phát hiện khiếm khuyết bằng thiết kế test

### 7.1. Phân vùng tương đương (equivalence partitioning)

Ta chia đầu vào thành các nhóm dự kiến xử lý theo cùng quy tắc:

- Tiền hàng **dưới 500.000** và **từ 500.000 trở lên**.
- Mã **active** và **inactive**.
- Mã **hợp lệ** và **không hợp lệ**.
- Đơn **chưa áp** và **đã áp** mã.

Sau đó chọn đại diện từ từng vùng có ý nghĩa. Đừng dùng 20 test đều có subtotal 800.000 VND chỉ để tăng số lượng.

**Giới hạn:** các phần tử cùng một vùng không chắc giống nhau về mọi khía cạnh ẩn. Khi có rủi ro cao hoặc bằng chứng mới, cần tinh chỉnh phân vùng và thử bổ sung.

### 7.2. Phân tích giá trị biên (boundary value analysis)

| Tiền hàng VND | Trạng thái mã | Expected giảm VND | Điều kiểm tra |
| --- | --- | ---: | --- |
| 499.999 | Active | 0 | Ngay dưới ngưỡng |
| 500.000 | Active | 50.000 | Đúng ngưỡng |
| 500.001 | Active | 50.000 | Ngay trên ngưỡng và làm tròn |
| 999.990 | Active | 99.999 | Ngay dưới trần giảm |
| 1.000.000 | Active | 100.000 | Đúng tại trần giảm |
| 1.000.010 | Active | 100.000 | Sau trần giảm |

Ngoài các biên đơn biến, phải quan sát những **tương tác giữa trường dữ liệu** như tiền hàng 490.000 và ship 20.000. Đây là ca làm lộ defect cộng nhầm phí ship.

### 7.3. Bảng quyết định (decision table)

| Mã đúng? | Còn hiệu lực? | Đủ ngưỡng? | Đã áp? | Expected |
| --- | --- | --- | --- | --- |
| Có | Có | Có | Không | Áp giảm một lần |
| Có | Có | Không | Không | Không giảm |
| Có | Không | Có | Không | Không giảm |
| Không | Có | Có | Không | Không giảm |
| Có | Có | Có | Có | Không cộng dồn tiền giảm |

Bảng trên là các **quy tắc đại diện**, chưa phải bảng đầy đủ mọi tổ hợp. Những tương tác có rủi ro cao cần thêm ca hoặc bảng quyết định đầy đủ, không được tự coi điều kiện chưa kiểm tra là không quan trọng.

### 7.4. Chuyển trạng thái và kiểm thử chuỗi thao tác

Nhiều defect chỉ xuất hiện sau **một lịch sử thao tác**:

1. Đơn mới → áp mã một lần.
2. Đơn đã áp → áp lại.
3. Đã áp → reload → áp lại.
4. Đã áp → thay đổi số lượng hàng → tính lại.
5. Đã thanh toán → cố áp lại mã.
6. Hai yêu cầu áp mã đến **gần đồng thời**.

Một ca retry tuần tự Pass **không tự chứng minh** xử lý đồng thời an toàn. Với lỗi race condition, cần kiểm tra trạng thái cuối trong DB/API, không chỉ hai response tức thời.

### 7.5. Kết hợp dữ liệu, trạng thái và môi trường

Một defect có thể chỉ biểu hiện khi **mã active × đơn đã áp × mạng chậm × hai request gần đồng thời**. Khi nhiều biến tương tác, có thể dùng kiểm thử kết hợp theo ràng buộc, pairwise hoặc exploratory testing theo giả thuyết.

Pairwise được thiết kế tốt bao phủ mỗi cặp giá trị của các yếu tố, nhưng **không bảo đảm** phát hiện các lỗi chỉ xảy ra với tương tác ba hay nhiều yếu tố. Với luồng thanh toán, quyền truy cập và dữ liệu quan trọng, cần thêm ca do rủi ro chi phối.

## 8. Test coverage nói được gì và không nói được gì?

### 8.1. Các loại coverage có ý nghĩa khác nhau

| Loại độ bao phủ | Cho biết điều gì | Không tự chứng minh |
| --- | --- | --- |
| **Requirement coverage** | Các yêu cầu nào đã liên kết với test hoặc bằng chứng | Mỗi yêu cầu đã được kiểm tra đầy đủ và mô tả đúng nhu cầu |
| **Statement coverage** | Câu lệnh mã nào đã chạy trong test | Mọi đầu vào, điều kiện và kết quả đều đúng |
| **Branch/decision coverage** | Nhánh quyết định nào đã được thực thi | Mọi tổ hợp và tương tác được kiểm chứng |
| **Condition coverage** | Các điều kiện thành phần đã được thử đúng/sai ở mức nào | Mọi nguyên nhân gây failure đã được loại trừ |
| **Environment coverage** | Các build, thiết bị, trình duyệt, cấu hình đã được kiểm tra | Mọi môi trường và sự kết hợp đều hoạt động |
| **Risk coverage** | Những rủi ro quan trọng có ca kiểm tra và bằng chứng nào | Rủi ro đã giảm xuống 0 |

### 8.2. Statement/branch coverage 100% vẫn có thể lọt defect

Xét hàm cố ý sai:

~~~python
def eligible_for_save10(subtotal_vnd, shipping_vnd):
    if subtotal_vnd + shipping_vnd >= 500_000:
        return True
    return False
~~~

Một test chạy subtotal 600.000, ship 0 để nhận True; một test chạy subtotal 400.000, ship 0 để nhận False. Cả hai nhánh đều chạy, nên **branch coverage của hàm có thể đạt 100%** tùy phép đo. Nhưng defect vẫn còn vì chưa thử subtotal 490.000, ship 20.000.

Coverage chủ yếu trả lời **“đã đi qua phần nào?”**. Để đánh giá tính đúng, còn phải hỏi **“đã đi qua với dữ liệu nào, oracle nào và assertion nào?”**

### 8.3. Mutation testing: thử làm hỏng mã để đánh giá sức mạnh bộ test

**Mutation testing** tạo những biến đổi nhỏ trong mã, như thay dấu so sánh hoặc thêm sai một trường trong phép tính, rồi kiểm tra bộ test có phát hiện khác biệt không.

Nếu biến đổi sai vẫn khiến mọi test Pass, đó là dấu hiệu có thể thiếu ca phân biệt hoặc assertion. Tuy nhiên:

- Một số biến đổi là **tương đương về hành vi**, không thể bị phát hiện bằng test phù hợp trong miền xét.
- Không phải mọi mutant còn sống đều là defect thực.
- Mutation score cao không chứng minh toàn bộ sản phẩm không có lỗi.

Đây là một cách đánh giá **sức nhạy của test suite**, không phải chứng chỉ “không còn khiếm khuyết”.

## 9. Chọn cấp độ và phương pháp kiểm thử tương ứng với rủi ro

| Hoạt động | Mục đích trong ví dụ | Giới hạn |
| --- | --- | --- |
| **Review yêu cầu** | Chốt rằng tiền hàng loại trừ phí ship | Yêu cầu rõ chưa chứng minh code đúng |
| **Review code / phân tích tĩnh** | Phát hiện biểu thức xét ngưỡng dùng nhầm biến | Có thể bỏ sót tình huống lúc chạy |
| **Unit/component test** | Xác minh hàm tính giảm tại biên và trần | Chưa kiểm tra dữ liệu từ API/DB và trạng thái đơn |
| **Integration/API test** | Kiểm tra dữ liệu ship và subtotal được truyền đúng; retry không cộng dồn | Chưa xác minh UI hiển thị/giải thích đúng |
| **System/end-to-end test** | Người dùng áp mã và tổng thanh toán hiển thị đúng | Một hành trình không đại diện toàn bộ tải và môi trường |
| **Acceptance/validation** | Nghiệp vụ và người dùng đánh giá mục đích sử dụng | Đồng ý của người dùng không thay thế kiểm chứng đồng thời/bảo mật |
| **Giám sát vận hành** | Phát hiện sai lệch thực tế, tín hiệu rủi ro sau phát hành | Có thể chỉ phát hiện sau khi ảnh hưởng đã xảy ra |

**Thủ công hay tự động** là cách thực hiện, không phải mức độ bảo đảm. Tự động hóa tốt cho phép chạy lại các ca có oracle rõ; kiểm thử thủ công khám phá hữu ích cho hành vi chưa được dự đoán và phản hồi người dùng. Cần kết hợp theo rủi ro.

## 10. Từ số lượng test đến ưu tiên theo rủi ro

### 10.1. Điều gì đáng kiểm tra trước?

Khi nguồn lực hữu hạn, ưu tiên những khả năng sai có:

- **Tác động lớn**: sai tiền, mất dữ liệu, giao dịch trùng, rò rỉ thông tin, gián đoạn dịch vụ trọng yếu.
- **Khả năng xảy ra hoặc mức phơi nhiễm lớn**: nhiều người dùng và giao dịch, tính năng dùng thường xuyên.
- **Mức thay đổi/phức tạp cao**: code mới, tích hợp nhiều thành phần, lịch sử lỗi.
- **Khó phát hiện hoặc khôi phục**: sai trạng thái âm thầm, đối soát muộn.
- **Khoảng trống bằng chứng lớn**: yêu cầu quan trọng chưa có test hoặc ca bị Blocked.

Đánh giá xác suất × tác động có thể hỗ trợ sắp xếp ưu tiên, nhưng các thang điểm chủ quan không phải xác suất thống kê chính xác. Những rủi ro có tác động đặc biệt nghiêm trọng vẫn cần chú ý dù khả năng được ước lượng thấp.

### 10.2. Ma trận rủi ro của SAVE10

| Rủi ro | Hậu quả nếu xảy ra | Ca kiểm thử ưu tiên | Khoảng trống cần xem |
| --- | --- | --- | --- |
| Áp sai ngưỡng | Giảm tiền trái chính sách | TC-05, giá trị sát 500.000 | Tương tác với phí, thuế, chiết khấu khác |
| Giảm vượt trần | Sai doanh thu | 999.990, 1.000.000, 1.200.000 | Kết quả tính cuối trên API và đơn |
| Áp mã hai lần | Sai tiền, sai đối soát | Retry tuần tự và đồng thời | Race condition, timeout |
| Mã hết hạn vẫn dùng | Sai chính sách khuyến mại | Trước/tại/sau thời điểm hết hạn | Múi giờ, đồng hồ và trạng thái cache |
| UI thông báo sai | Người dùng hiểu nhầm khoản giảm | UI/API/state kiểm tra cùng nhau | Trải nghiệm thực tế và ngữ cảnh sử dụng |

**“Đủ kiểm thử”** không có nghĩa “đã thử mọi khả năng”, mà là có **đủ bằng chứng cho quyết định trong giới hạn rủi ro được chấp nhận**.

## 11. Đọc Pass/Fail/Blocked đúng phạm vi

### 11.1. Bảng ý nghĩa

| Trạng thái | Có thể nói | Không thể nói |
| --- | --- | --- |
| **Pass** | Các kiểm tra đã định đạt trong lần thực thi đó | Toàn bộ tính năng không có defect |
| **Fail** | Có sai lệch giữa actual và expected/assertion | Đã xác định đúng nguyên nhân gốc trước khi điều tra |
| **Blocked** | Chưa thể thực hiện/đánh giá do điều kiện cần thiếu | Test đạt hoặc trượt |
| **Not Run** | Chưa thực hiện phép kiểm tra | Kịch bản an toàn |
| **Skipped** | Ca bị bỏ qua có lý do theo quy tắc chạy | Yêu cầu tương ứng chắc chắn được kiểm chứng |

Không nên tính **Blocked** thành Pass hoặc lặng lẽ loại khỏi phạm vi báo cáo.

### 11.2. Hai cách tính tỷ lệ Pass dẫn tới hai góc nhìn

Ví dụ có 120 test case được thiết kế: 90 Pass, 5 Fail, 15 Blocked và 10 Not Run.

- **Pass rate trên các ca đã có kết quả Pass/Fail:** \(90/95\approx94{,}7\%\).
- **Tỷ lệ Pass trên toàn bộ ca trong phạm vi:** \(90/120=75\%\).

Hai tỷ lệ dùng mẫu số khác nhau. Cần công khai mẫu số, phạm vi và chất lượng bộ test trước khi dùng tỷ lệ để ra quyết định. **94,7% Pass không có nghĩa sản phẩm “94,7% không lỗi”**.

## 12. Báo một failure bằng bằng chứng có thể tái hiện

### 12.1. Mẫu báo cáo defect minh họa

Giả sử TC-05 thực sự được chạy và thấy kết quả khác expected. Báo cáo sau là **tình huống giả lập**, chưa phải bằng chứng chạy sản phẩm thật:

| Trường | Nội dung |
| --- | --- |
| **Bug ID** | BUG-PROMO-001 |
| **Tiêu đề** | SAVE10 được áp khi tiền hàng 490.000 VND và ship 20.000 VND |
| **Requirement/Test** | R1, R2 / TC-05 |
| **Môi trường** | staging-test; build, config và dữ liệu được ghi theo lần chạy |
| **Precondition** | Giỏ mới; mã SAVE10 còn hiệu lực; chưa áp mã trước đó |
| **Input** | subtotal = 490000 VND; shipping = 20000 VND |
| **Steps** | Mở giỏ → xác nhận subtotal/ship → nhập SAVE10 → Áp dụng |
| **Expected** | Không giảm; tổng thanh toán = 510.000 VND nếu không có khoản khác |
| **Actual (giả lập)** | Giảm 49.000; tổng thanh toán = 461.000 VND |
| **Evidence cần lưu** | Thời điểm, request ID, log, API response, tiền cuối ở nguồn có thẩm quyền |
| **Giả thuyết** | Hàm xét ngưỡng có thể cộng cả phí vận chuyển; cần điều tra |
| **Severity đề xuất** | Cao nếu ảnh hưởng tiền; xác định theo tiêu chí của dự án |

Báo cáo cần **tách quan sát và giả thuyết nguyên nhân**. Test có thể chỉ ra failure mà chưa xác định chính xác dòng mã lỗi.

### 12.2. Đối chứng giúp thu hẹp điều kiện

Thay đổi từng yếu tố để xem failure còn xuất hiện không:

1. Giữ subtotal 490.000, đổi ship **20.000 → 0**.
2. Giữ ship 20.000, đổi subtotal **490.000 → 500.000**.
3. Giữ dữ liệu, đổi trạng thái mã **active → inactive**.
4. Giữ dữ liệu, reset trạng thái đơn và chạy lại.
5. Giữ dữ liệu và trạng thái, chạy trên một build hoặc cấu hình khác.

Đối chứng giúp tìm điều kiện kích hoạt. Nó chưa phải bằng chứng tuyệt đối về nguyên nhân gốc nếu các biến khác vẫn chưa được kiểm soát.

### 12.3. Retest và regression testing sau sửa

Khi defect được sửa:

- **Retest:** chạy lại TC-05 trên build chứa bản sửa để xác nhận failure gốc không còn.
- **Regression test:** chạy lại các ca sát ngưỡng, trần, mã active/inactive và luồng liên quan để xem bản sửa có tạo sai lệch khác không.
- **Đánh giá môi trường:** xác nhận đúng bản sửa đã được triển khai tới môi trường kiểm tra.
- **Cập nhật rủi ro:** còn ca đồng thời, timeout, dữ liệu lịch sử, cách tính tiền khác chưa được thử không?

Việc một test sau sửa Pass **chỉ chứng minh tình huống đó đạt trong điều kiện được ghi**, không chứng minh tất cả defect biến mất.

## 13. Cách viết test summary và quyết định dừng kiểm thử

### 13.1. Báo cáo tốt phải trả lời sáu câu hỏi

1. **Kiểm thử cái gì?** Tính năng, yêu cầu, rủi ro và phạm vi loại trừ.
2. **Trên phiên bản nào?** Build, cấu hình, môi trường, dữ liệu.
3. **Kết quả thế nào?** Pass/Fail/Blocked/Not Run, có ghi mẫu số.
4. **Lỗi nào đáng chú ý?** Defect chưa xử lý, mức ảnh hưởng, trạng thái retest.
5. **Điều gì chưa được xác minh?** Tổ hợp, môi trường, tải, rủi ro chưa có bằng chứng.
6. **Ai quyết định bước tiếp theo?** Hành động, owner, thời điểm và bên có quyền chấp nhận rủi ro.

### 13.2. Mẫu kết luận theo bằng chứng

> Trên build checkout-demo-A tại staging-test, nhóm đã thực thi 73/80 test case thuộc chức năng SAVE10, gồm 70 Pass và 3 Fail. Còn 5 ca Blocked do môi trường tích hợp và 2 ca Not Run. Đã quan sát một failure ở điều kiện tiền hàng 490.000 VND cộng ship 20.000 VND; chưa đủ bằng chứng về retry đồng thời và timeout. Cần xử lý defect, xác minh bản sửa và đánh giá lại rủi ro sai tiền trước quyết định phát hành.

Đây là **một báo cáo giả định để hướng dẫn cách viết**. Tỷ lệ Pass là \(70/73\approx95{,}9\%\) trên các ca đã có Pass/Fail; nó không phải “95,9% an toàn”.

### 13.3. Khi nào có thể ngừng kiểm thử?

Dừng kiểm thử là quyết định về **rủi ro, nguồn lực và tiêu chí hoàn thành**, không phải lời khẳng định phần mềm không còn defect. Những điều kiện có thể xem xét:

- Các yêu cầu và rủi ro ưu tiên cao có kết quả trên build mục tiêu.
- Lỗi nghiêm trọng đã xử lý và retest, hoặc có quyết định chấp nhận rủi ro minh bạch.
- Test chưa chạy hoặc bị Blocked được liệt kê cùng tác động.
- Oracle, dữ liệu và môi trường có mức tin cậy phù hợp.
- Có phương án giám sát, khôi phục và ứng phó khi còn rủi ro chưa loại bỏ được.
- Người có thẩm quyền xem xét quyết định phát hành, hoãn hoặc phát hành giới hạn.

Một tỷ lệ Pass cố định không thể thay thế việc thảo luận **tác động khi sai**.

## 14. Những ngoại lệ và hiểu lầm về “không thể chứng minh không lỗi”

### 14.1. Kiểm thử toàn bộ trong một miền rất nhỏ

Giả sử một hàm thuần chỉ nhận **ba giá trị hợp lệ**, không có trạng thái ẩn, không phụ thuộc thời gian/môi trường, và oracle đã được xác nhận. Nếu kiểm tra đủ cả ba giá trị, ta có bằng chứng đầy đủ cho **miền đã định nghĩa**.

Nhưng kết luận vẫn dựa vào những giả định: miền thật sự chỉ có ba giá trị, test harness đúng, sản phẩm chạy đúng bản đã kiểm tra và không có đầu vào hay ảnh hưởng phụ ngoài phạm vi. Đây là khác biệt giữa **bảo đảm có điều kiện trong miền hữu hạn** và **tuyên bố phần mềm không có mọi lỗi**.

### 14.2. Formal verification có thể chứng minh thuộc tính dưới giả định xác định

**Formal verification** dùng lập luận toán học và mô hình để chứng minh một số thuộc tính trong phạm vi và giả định rõ ràng. Ví dụ, có thể chứng minh một mô hình thuật toán duy trì bất biến rằng mức giảm không vượt trần cho mọi giá trị được mô hình hóa.

Cần tiếp tục hỏi:

- Mô hình có thể hiện đầy đủ dữ liệu, trạng thái và tương tác thật không?
- Mã triển khai và thư viện có khớp mô hình không?
- Đặc tả đã đáp ứng đúng nhu cầu sử dụng chưa?
- Các thuộc tính khác như độ tin cậy, quyền riêng tư, trải nghiệm có nằm trong chứng minh không?

Vì thế, tồn tại phương pháp chứng minh **một số thuộc tính cụ thể** không làm cho kết luận “hệ thống không có bất kỳ lỗi nào” trở nên hợp lệ.

### 14.3. Chạy nhiều lần không thấy lỗi không cho phép suy ra xác suất lỗi bằng 0

Giả sử chạy 1.000 request và không thấy giao dịch trùng. Điều có thể báo là **không quan sát failure trong 1.000 lần chạy với điều kiện đã mô tả**.

Muốn đưa ra khoảng tin cậy thống kê về tỷ lệ failure còn phải xét cách lấy mẫu, tính độc lập của các lần chạy, phân phối, điều kiện vận hành và định nghĩa failure. Chạy 1.000 lần cùng một giá trị đơn giản chưa chắc kiểm tra được tình huống khó như cạnh tranh đồng thời hay mất mạng.

## 15. Những ngộ nhận thường gặp

| Ngộ nhận | Vấn đề | Cách làm đúng hơn |
| --- | --- | --- |
| “Chạy thật nhiều test thì chắc chắn không còn lỗi.” | Nhiều ca có thể lặp cùng đường đi | Chọn dữ liệu có sức phân biệt và phủ rủi ro |
| “Không thấy failure nghĩa là không có defect.” | Defect có thể chưa được kích hoạt hoặc quan sát | Thử biên, trạng thái, môi trường, đồng thời |
| “Test Fail chắc chắn là lỗi developer.” | Oracle, dữ liệu, fixture hoặc môi trường có thể sai | Điều tra và lưu bằng chứng trước khi kết luận |
| “Pass 100% nghĩa là chất lượng 100%.” | Pass chỉ dựa trên tập test và cách đo được chọn | Nêu phạm vi, mẫu số, test chưa chạy và rủi ro |
| “Coverage 100% chứng minh mã đúng.” | Coverage không đánh giá assertion và mọi tổ hợp | Kết hợp coverage với test design và review |
| “Đã sửa bug thì không cần test tiếp.” | Sửa có thể chưa đủ hoặc tạo regression | Retest lỗi gốc và ca vùng ảnh hưởng |
| “Không tái hiện được thì xóa bug.” | Có thể thiếu dữ liệu, state, timing và log | Tái tạo điều kiện, ghi giới hạn điều tra |
| “Tự động hóa tất cả là đủ.” | Script chưa chắc có oracle, dữ liệu và môi trường đại diện | Kết hợp automation, manual, review, validation |
| “Test Pass không có ích vì không tìm thấy bug.” | Pass vẫn tạo bằng chứng trong phạm vi test | Đánh giá dựa trên rủi ro và claim được kiểm tra |

## 16. Bài thực hành: từ 40 test Pass đến một phản ví dụ

### 16.1. Đề bài

Một hệ thống đặt phòng họp có các yêu cầu giả định:

- **B1:** Không cho phép tồn tại hai lịch **Confirmed** trùng phòng và khoảng thời gian khi phòng chỉ có sức chứa một cuộc họp.
- **B2:** Gửi lại cùng yêu cầu với cùng khóa idempotency không tạo thêm lịch.
- **B3:** Chỉ nhận khung giờ **08:00–18:00** theo múi giờ địa phương đã chốt.
- **B4:** Khi yêu cầu không thành công, UI không được hiển thị “Đặt thành công”.

Nhóm đã chạy **40 test case**, tất cả đều chọn phòng trống, gửi một yêu cầu và kiểm tra popup thành công. Cả 40 đều Pass. Một đồng nghiệp phát biểu: “Chức năng đặt phòng không có lỗi”.

**Nhiệm vụ của bạn:**

1. Viết **hai câu** giải thích vì sao câu trên chưa có đủ căn cứ.
2. Chỉ ra **ba nhóm điều kiện còn thiếu** trong bộ test.
3. Thiết kế **hai test case mới** cho rủi ro đặt trùng hoặc giới hạn thời gian. Mỗi test cần ID, precondition, dữ liệu, steps, expected, actual (để trống) và evidence.
4. Nêu **hai điểm quan sát** ngoài popup để kiểm chứng thực sự không có lịch trùng.
5. Giả sử hai request đồng thời đều nhận thành công nhưng DB chỉ có một lịch Confirmed: bạn cần xem lại claim và oracle nào?
6. Viết một **test summary một đoạn** nêu kết quả hiện có, giới hạn và đề xuất kiểm tra tiếp theo.
7. Nêu ít nhất **hai rủi ro chưa được kiểm tra**, kể cả sau khi hai test mới Pass.

### 16.2. Test case mẫu để đối chiếu

**TC-ROOM-CONCURRENT-01 — Hai tài khoản đồng thời đặt một phòng ở cùng thời điểm**

| Trường | Nội dung |
| --- | --- |
| **Requirement** | B1 |
| **Precondition** | Phòng P trống trong khung 09:00–10:00; đúng một chỗ; build và trạng thái DB xác định |
| **Dữ liệu** | Hai tài khoản thử nghiệm, cùng phòng và giờ, hai yêu cầu độc lập |
| **Steps** | Kiểm tra phòng trống → gửi gần đồng thời hai yêu cầu → đợi xử lý hoàn tất → kiểm tra response và trạng thái DB |
| **Expected** | Tối đa một lịch Confirmed cho phòng/giờ; phản hồi mỗi yêu cầu đúng hợp đồng |
| **Actual** | Để trống cho đến khi thực thi |
| **Evidence** | Request IDs, timestamp có múi giờ, hai response, trạng thái DB cuối và log phù hợp |
| **Status ban đầu** | Not Run |

Việc gửi hai yêu cầu **gần đồng thời** khác gửi hai lần **tuần tự**. Nếu test này Pass, vẫn cần đánh giá trường hợp retry sau timeout, hàng đợi chậm hoặc chuyển phiên bản để hiểu rủi ro còn lại.

### 16.3. Gợi ý lời giải và tự đánh giá

| Câu hỏi | Gợi ý |
| --- | --- |
| **40 test Pass nói gì?** | Các luồng đặt một lần trên phòng trống đạt trong cấu hình đã chạy; chưa đủ để kết luận mọi trường hợp |
| **Điều kiện còn thiếu** | Đồng thời, retry, biên 08:00/18:00, múi giờ, mạng lỗi, trạng thái DB |
| **Oracle đặt trùng** | Số lịch Confirmed hợp lệ cho cùng phòng/giờ không vượt một; response theo hợp đồng |
| **Quan sát ngoài popup** | Danh sách lịch từ API có thẩm quyền, số bản ghi ở DB, log giao dịch |
| **Hai response thành công nhưng DB chỉ có một lịch** | Cần phân biệt contract idempotency với hai yêu cầu độc lập; có thể tồn tại lỗi phản hồi dù dữ liệu cuối đúng |
| **Kết luận phù hợp** | “40/40 ca đặt một lần trên phòng trống Pass; chưa kiểm tra tình huống đồng thời, retry và ranh giới thời gian, do đó còn rủi ro chưa được đánh giá.” |

**Tự kiểm tra:** Một test có ích khi người khác có thể tạo đúng điều kiện, xác định kết quả kỳ vọng từ nguồn hợp lệ, quan sát đúng trạng thái cuối và giải thích **vì sao điều kiện test được chọn có thể phát hiện một kiểu sai cụ thể**.

## 17. Tổng kết: giảm sự không chắc chắn bằng bằng chứng có giới hạn rõ ràng

Kiểm thử giúp phát hiện **những điều phần mềm làm sai** khi có dữ liệu, trạng thái, môi trường và điểm quan sát phù hợp. Một failure với oracle đáng tin cậy là phản ví dụ cụ thể cho việc tuân thủ một yêu cầu. Nhiều test Pass là bằng chứng tích cực trong phạm vi đã thử, nhưng chưa chứng minh rằng mọi defect đều biến mất.

Người kiểm thử có trách nhiệm cần chuyển câu hỏi từ **“Đã chạy bao nhiêu test?”** thành:

**“Những rủi ro nào đã được kiểm chứng, trên phiên bản và điều kiện nào, bằng bằng chứng gì; còn điều gì chưa biết và cần hành động gì tiếp theo?”**

Đó là cách áp dụng nguyên tắc **kiểm thử cho thấy sự hiện diện của khiếm khuyết** vào thiết kế test case, đánh giá coverage, giao tiếp với nhóm phát triển và ra quyết định chất lượng dựa trên rủi ro.
