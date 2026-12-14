# Vì sao bộ kiểm thử cần được cập nhật khi sản phẩm và hiểu biết thay đổi

## 1. Một bộ kiểm thử từng rất tốt có thể không còn đủ tốt

Giả sử nhóm phát triển ứng dụng bán hàng đã viết 300 ca kiểm thử, chạy tự động mỗi ngày và đạt 100% trong suốt ba tháng. Trong thời gian đó, sản phẩm bổ sung nhóm khách hàng thân thiết, đổi cách tính phí giao hàng sau giảm giá và chuyển xử lý đơn hàng sang một dịch vụ bất đồng bộ. Bộ test vẫn xanh. Nhưng khi phát hành, khách thành viên bị tính sai phí và một số đơn được tạo hai lần sau khi mất kết nối.

Điều gì đã xảy ra? Không nhất thiết bộ test cũ viết sai. Nó có thể **đã phù hợp với phiên bản và giả định cũ**, nhưng thiếu các điều kiện mới: hạng thành viên, tiền sau giảm giá, retry và xử lý đồng thời. Việc lặp lại cùng các ca chưa được cập nhật sẽ tiếp tục tạo báo cáo xanh mà không cung cấp bằng chứng cho các rủi ro vừa xuất hiện.

Đây là nội dung thiết thực của nguyên tắc **“kiểm thử bị hao mòn” (tests wear out)**, thường được giải thích qua hình ảnh **nghịch lý thuốc trừ sâu (pesticide paradox)**: nếu chỉ lặp đi lặp lại một tập phép thử, khả năng phát hiện *những loại defect mới* có thể giảm dần. Cần xem xét và điều chỉnh ca kiểm thử, dữ liệu, kỹ thuật, oracle và phạm vi khi hiểu biết hoặc sản phẩm đổi khác.

**Điều đó không có nghĩa nên xóa các ca test cũ đang pass.** Những ca ổn định, có oracle đúng và kiểm tra hành vi còn quan trọng vẫn là hàng rào hồi quy có giá trị. Vấn đề là phải **duy trì phần còn đúng và chủ động mở rộng hoặc sửa phần không còn phù hợp**.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, người học xây dựng nền tảng về error, defect, failure; verification và validation; cấp độ/loại kiểm thử; test case, dữ liệu, môi trường, tự động hóa, báo cáo lỗi và coverage theo rủi ro. Bài thuộc chương **Nguyên tắc kiểm thử** này tập trung vào câu hỏi: *Khi nào cần thay đổi bộ kiểm thử, thay đổi phần nào, và dựa trên bằng chứng gì để biết bộ test còn đáng tin?*

Sau bài học, bạn có thể:

1. Giải thích vì sao chạy lại test cũ chưa đủ bảo đảm chất lượng cho sản phẩm đã thay đổi.
2. Nhận diện những tín hiệu phải cập nhật test từ yêu cầu, mã, kiến trúc, dữ liệu, môi trường, hành vi người dùng và defect mới.
3. Phân biệt **cập nhật expected result hợp lệ**, **bổ sung ca kiểm thử**, **sửa test hỏng vì kỹ thuật**, **giữ nguyên** và **ngừng dùng** một ca test.
4. Thực hiện phân tích tác động thay đổi để ưu tiên test theo rủi ro và tạo bảng truy vết.
5. Quản lý dữ liệu thử, môi trường, tính ổn định và độ bao phủ của một bộ regression.
6. Báo cáo rõ bằng chứng được kiểm tra, khoảng trống và rủi ro còn lại khi phát hành.

## 2. Bộ kiểm thử thực chất chứa những giả định nào?

Một **bộ kiểm thử (test suite)** là tập hợp các ca hoặc thủ tục kiểm thử và các tài nguyên liên quan để đánh giá hành vi sản phẩm. Ngoài những câu lệnh tự động, nó chứa nhiều giả định:

| Thành phần | Nó thể hiện điều gì? | Ví dụ có thể lỗi thời |
| --- | --- | --- |
| **Mục tiêu / rủi ro** | Vì sao ca này cần tồn tại, hậu quả cần phòng ngừa | Trước đây chỉ lo tính sai phí; nay còn nguy cơ tạo đơn trùng khi retry. |
| **Yêu cầu / test oracle** | Hành vi nào được coi là đúng | Ngưỡng miễn phí vận chuyển đổi theo hạng thành viên. |
| **Dữ liệu / phân vùng / biên** | Giá trị nào đại diện cho các nhóm điều kiện | Bộ test chỉ dùng khách thường, không có khách Gold. |
| **Tiền điều kiện / trạng thái** | Hệ thống và dữ liệu ở trạng thái nào trước test | Đơn có trạng thái mới \`PENDING_PAYMENT\` nhưng fixture vẫn giả định chỉ có \`NEW\`. |
| **Thao tác và luồng** | Thứ tự, số lần gửi, vai trò, đường đi xử lý | Người dùng có thể bấm gửi lại sau timeout. |
| **Điểm quan sát** | Kiểm tra UI, API, DB, sự kiện hay log nào | API trả 200 nhưng tác dụng phụ trong DB bị ghi hai lần. |
| **Môi trường** | Build, cấu hình, browser, OS, DB, tích hợp, tải | Mock đồng bộ không mô phỏng hàng đợi và xử lý song song mới. |
| **Công cụ / mã test** | Locator, thư viện, runner, hợp đồng API của test | DOM đổi làm locator giòn hoặc test chờ bằng thời gian cố định. |

Khi một giả định đổi, một số test có thể **fail dù sản phẩm đúng yêu cầu mới**, một số khác có thể **pass dù còn defect**, và một số trở nên **không chạy được**. Vì vậy, “test suite xanh” chỉ có ý nghĩa khi biết nó được thiết kế cho **phiên bản, yêu cầu, dữ liệu và môi trường nào**.

### 2.1. Vì sao “pass” có giới hạn?

Một test case có thể được mô tả bằng:

\[
\text{Kết quả} = \operatorname{SoSanh}(
  \text{Actual}(x, s, e, v),\,
  \text{Expected}(x, s, r)
)
\]

Trong đó:

- \(x\): đầu vào; \(s\): trạng thái trước test.
- \(e\): môi trường và các phụ thuộc.
- \(v\): phiên bản sản phẩm đang chạy.
- \(r\): quy tắc/yêu cầu dùng làm **oracle**, tức căn cứ xác định kết quả đúng.

Khi \(r\), \(v\), \(s\) hoặc \(e\) đổi, phép thử cũ có thể không còn trả lời đúng câu hỏi cần hỏi. Thậm chí \`Expected\` có thể đã sai từ đầu vì nhóm hiểu thiếu yêu cầu. Do đó:

> **Tất cả test được chạy đều PASS** không suy ra **mọi hành vi quan trọng của sản phẩm đều đúng**.

Độ bao phủ và tỷ lệ pass cần được hiểu theo phạm vi đã xác định. Chúng không phải xác suất sản phẩm không có defect.

### 2.2. Các nguyên tắc kiểm thử có liên quan

| Nguyên tắc / nhận thức | Hệ quả khi duy trì bộ test |
| --- | --- |
| **Kiểm thử cho thấy có defect, không chứng minh vắng mặt defect** | Không lấy chuỗi build xanh làm bảo đảm tuyệt đối. |
| **Không thể kiểm thử hết mọi trường hợp** | Phải lựa chọn và cập nhật ca theo rủi ro, không chỉ tăng số lượng. |
| **Kiểm thử sớm** | Rà lại test ngay khi yêu cầu hoặc thiết kế đổi, tránh đợi sau phát hành. |
| **Defect có xu hướng tập trung** | Đầu tư thêm ca cho khu vực đổi nhiều hoặc có lịch sử lỗi, nhưng không bỏ qua rủi ro khác. |
| **Tests wear out / pesticide paradox** | Xem xét bổ sung dữ liệu, đường đi, trạng thái và kỹ thuật để tìm những defect bộ cũ chưa nhắm tới. |
| **Kiểm thử phụ thuộc bối cảnh** | Không dùng nguyên một bộ test web cũ để khẳng định chất lượng mobile, tải cao hay API mới. |
| **Ngụy biện “không có lỗi = hữu ích” (absence-of-errors fallacy)** | Nếu sản phẩm không giải quyết nhu cầu thật, test đúng đặc tả vẫn chưa đủ cho validation. |

Không nên diễn giải “pesticide paradox” thành quy luật rằng test cũ luôn mất tác dụng. Một regression test kiểm tra bất biến **không tạo hai giao dịch thanh toán** có thể tiếp tục rất quan trọng qua nhiều năm. Điều cần tránh là **chỉ dùng một tập điều kiện không thay đổi để đánh giá bối cảnh đã thay đổi**.

## 3. Những thay đổi nào khiến bộ test cần được rà soát?

### 3.1. Yêu cầu nghiệp vụ và tiêu chí chấp nhận thay đổi

Ví dụ: trước kia tất cả khách được miễn phí giao hàng từ 500.000 VND; nay thành viên Gold được miễn từ 400.000 VND, và ngưỡng tính theo tổng sau giảm giá. Các expected result liên quan phải phản ánh quy tắc mới **sau khi được xác nhận**. Đồng thời cần thêm phân vùng Gold/Standard, biên 400.000/500.000 và tình huống có voucher.

Nếu test vẫn kỳ vọng Gold 400.000 VND trả phí 30.000 VND, ca này có thể FAIL khi hệ thống thực hiện đúng yêu cầu mới. Sửa oracle có căn cứ là hợp lệ; tự đổi expected chỉ để pipeline xanh khi chưa rõ yêu cầu là sai.

### 3.2. Thiết kế hoặc kiến trúc thay đổi dù hành vi người dùng không đổi

Ví dụ: một lời gọi đồng bộ chuyển thành gửi sự kiện qua hàng đợi. Tiêu chí “không tạo đơn trùng” giữ nguyên, nhưng test cũ chỉ kiểm tra response đồng bộ không còn đủ. Cần cân nhắc:

- Retry sau khi phản hồi bị mất.
- Sự kiện đến lặp, muộn hoặc sai thứ tự.
- Hai consumer xử lý cùng mã sự kiện gần như đồng thời.
- Tính nhất quán của DB, khả năng phục hồi và thời gian hoàn tất.

Đây là trường hợp **oracle không nhất thiết đổi, nhưng điều kiện thực thi và điểm quan sát phải đổi**.

### 3.3. Defect hoặc sự cố thực tế cung cấp hiểu biết mới

Một defect bị bỏ sót có thể cho thấy phân vùng dữ liệu thiếu, một đường trạng thái chưa được mô hình hóa, test oracle quá yếu hoặc môi trường không đại diện. Cần biến hiểu biết đó thành test hồi quy hoặc hoạt động kiểm thử khác thích hợp.

Ví dụ: sản phẩm chỉ lỗi khi email chứa ký tự Unicode và tài khoản đã tồn tại dưới dạng chuẩn hóa khác. Thêm ca kiểm tra chuẩn hóa, chứ không chỉ sửa bản ghi bị lỗi rồi chờ bug tái phát.

**Phân tích nguyên nhân** nên xem cả defect trong mã và nguyên nhân bộ test không phát hiện sớm: thiếu ca biên, thiếu dữ liệu, thiếu kiểm tra tác dụng phụ, hay thiếu requirement.

### 3.4. Người dùng và bối cảnh sử dụng thay đổi

Sản phẩm mở sang thiết bị màn hình nhỏ, vùng mạng yếu hoặc nhóm người dùng mới. Bộ test trước đây được thiết kế cho máy tính và Wi-Fi văn phòng có thể không phản ánh khả năng sử dụng hay hiệu năng thực tế. Cần xem lại **validation**: người dùng mới có hoàn thành nhiệm vụ trong điều kiện mục tiêu không?

Ngay cả khi API và business rule không đổi, phạm vi thiết bị, cách nhập liệu, khả năng truy cập, ngôn ngữ và thời gian phản hồi cần được đánh giá lại.

### 3.5. Môi trường, phụ thuộc và dữ liệu vận hành thay đổi

Nâng cấp DB, trình duyệt, hệ điều hành, thư viện, chính sách retry của nhà cung cấp, cấu hình feature flag hay dữ liệu có phân bố mới đều có thể làm thay đổi hành vi. Cần cập nhật ma trận tương thích, dữ liệu thử, test tích hợp, hợp đồng API và cách tái hiện.

Một bộ test chạy hoàn toàn bằng mock vẫn có ích cho logic cô lập, nhưng không đủ thay thế kiểm thử hợp đồng và tích hợp với dịch vụ thật/sandbox nếu rủi ro nằm ở giao tiếp giữa thành phần.

### 3.6. Bản thân bộ test phát sinh vấn đề

Các test bị flaky, trùng lặp, chậm bất thường, có locator không ổn định hoặc fixture làm rò dữ liệu khiến báo cáo thiếu tin cậy. Việc bảo trì test là cần thiết ngay cả khi chức năng sản phẩm không đổi. Tuy nhiên, trước khi đánh dấu một test là “flaky do test”, phải loại trừ khả năng đó là **defect không ổn định của chính sản phẩm**.

## 4. Ví dụ xuyên suốt: thay đổi chính sách phí vận chuyển

Giả sử có hệ thống thương mại điện tử. Ở phiên bản **V1**, chính sách đơn giản như sau:

1. Tổng giá trị hàng hóa \`gross\` là số nguyên VND không âm.
2. Mọi khách được miễn phí giao hàng khi \`gross >= 500_000\`.
3. Nếu không đủ điều kiện, phí giao hàng là **30.000 VND**.
4. Ở V1, voucher giảm giá không ảnh hưởng điều kiện xét miễn phí giao hàng.

Sau đó, doanh nghiệp phê duyệt chính sách **V2**:

1. Thành viên **Standard** miễn phí khi tổng sau giảm giá \`net >= 500_000\`.
2. Thành viên **Gold** miễn phí khi \`net >= 400_000\`.
3. \`net = max(0, gross - discount)\`, với \`discount\` là số tiền voucher hợp lệ không âm và không vượt quá \`gross\`.
4. Nếu không đủ ngưỡng, phí vẫn là **30.000 VND**.
5. Các giả định khác như vùng giao hàng được giữ nguyên trong phạm vi ví dụ.

Các số và tên hạng trên **chỉ là giả định học tập**. Trong hệ thống thật, phải kiểm tra điều kiện voucher, nguồn tính tiền, thuế, tiền tệ, vùng giao hàng và hiệu lực chính sách trước khi viết oracle.

### 4.1. Khi V1 pass, điều gì chưa được chứng minh cho V2?

| ID | Dữ liệu đầu vào | Expected ở V1 | Expected ở V2 | Quyết định về test |
| --- | --- | ---: | ---: | --- |
| SH-01 | Standard, gross 499.999, discount 0 | 30.000 | 30.000 | **Giữ** regression: ngưỡng Standard phía dưới |
| SH-02 | Standard, gross 500.000, discount 0 | 0 | 0 | **Giữ** regression: đúng biên Standard |
| SH-03 | Standard, gross 500.001, discount 0 | 0 | 0 | **Giữ** regression: phía trên biên |
| SH-04 | Standard, gross 510.000, discount 20.000 | 0 | 30.000 | **Đổi oracle** theo cơ sở tiền sau giảm giá |
| SH-05 | Gold, gross 400.000, discount 0 | 30.000 | 0 | **Thêm/điều chỉnh** ca cho hạng Gold tại biên |
| SH-06 | Gold, gross 399.999, discount 0 | 30.000 | 30.000 | **Thêm** ca phía dưới biên Gold |
| SH-07 | Gold, gross 410.000, discount 10.001 | 30.000 | 30.000 | **Thêm** ca giảm giá khiến net = 399.999 |
| SH-08 | Gold, gross 410.000, discount 10.000 | 30.000 | 0 | **Thêm** ca giảm giá khiến net = 400.000 |

Chính sách V1 trong bảng áp dụng một ngưỡng chung cho mọi khách; V2 mới đưa vào hạng Gold. Dòng SH-04 đặc biệt hữu ích: **cùng một dữ liệu, expected thay đổi hợp lệ vì yêu cầu thay đổi**. Trong khi đó SH-01 đến SH-03 vẫn có giá trị và nên được giữ lại.

Nếu nhóm chỉ chạy các test cũ với \`discount = 0\`, phần lớn test vẫn pass dù lập trình viên quên chuyển cơ sở tính ngưỡng sang **net**. Đây là ví dụ điển hình của **khoảng trống bao phủ** khi bộ test không tiến hóa cùng yêu cầu.

### 4.2. Xem lại cả phân vùng lẫn ranh giới

Với V2, không gian dữ liệu đã có thêm nhiều chiều:

| Chiều | Những nhóm cần cân nhắc | Vì sao quan trọng? |
| --- | --- | --- |
| Hạng thành viên | Standard, Gold, không nhận diện được hạng | Ngưỡng khác nhau; phải có hành vi rõ khi hạng không hợp lệ |
| Giá trị net | Ngay dưới, đúng tại, ngay trên ngưỡng của từng hạng | Tìm defect dùng \`>\` thay \`>=\`, làm tròn hoặc sai đơn vị |
| Voucher | Không có, đưa net xuống dưới biên, đúng biên, quá giá trị giỏ | Kiểm tra quy tắc sau giảm và validation dữ liệu |
| Trạng thái voucher | Hợp lệ, hết hạn, không đủ điều kiện | Cần xác định discount nào được áp dụng thực sự |
| Vùng giao hàng | Vùng được hỗ trợ và các trường hợp ngoại lệ | Tránh tuyên bố điều kiện miễn phí toàn cục nếu chính sách giới hạn vùng |
| Cấu hình | Policy V1, V2, feature flag và ngày hiệu lực | Tránh test sai phiên bản quy tắc |

Không cần chạy mọi tổ hợp có thể tưởng tượng. Hãy chọn các **biên, phân vùng và tương tác có rủi ro lớn**. Với nhiều chiều độc lập, kiểm thử cặp giá trị (pairwise) có thể hỗ trợ giảm số tổ hợp, nhưng không thay thế test riêng cho lỗi cần đồng thời ba điều kiện trở lên.

### 4.3. Cập nhật acceptance criteria trước, rồi mới sửa test

Ví dụ một quy tắc BDD có thể dùng để thống nhất hành vi:

~~~gherkin
Feature: Miễn phí vận chuyển theo hạng thành viên và tiền sau giảm giá
  Là khách hàng
  Tôi muốn thấy phí giao hàng tính đúng theo chính sách hiện hành
  Để biết số tiền thanh toán trước khi đặt đơn

  Scenario: Gold đạt đúng ngưỡng sau voucher
    Given chính sách V2 đang có hiệu lực
    And khách có hạng Gold hợp lệ
    And tổng tiền hàng trước giảm giá là 410000 VND
    And voucher hợp lệ giảm 10000 VND
    When hệ thống tính phí vận chuyển
    Then tổng sau giảm giá được xét là 400000 VND
    And phí vận chuyển là 0 VND

  Scenario: Standard bị giảm xuống dưới ngưỡng
    Given chính sách V2 đang có hiệu lực
    And khách có hạng Standard
    And tổng tiền hàng trước giảm giá là 510000 VND
    And voucher hợp lệ giảm 20000 VND
    When hệ thống tính phí vận chuyển
    Then tổng sau giảm giá được xét là 490000 VND
    And phí vận chuyển là 30000 VND
~~~

Những kịch bản này vừa là tài liệu hiểu biết chung giữa nghiệp vụ, lập trình viên và tester, vừa có thể là nền tảng cho acceptance test. Chúng giúp phân biệt **thay đổi kỳ vọng có lý do** với việc tự sửa test để bỏ qua một failure.

### 4.4. Mẫu test dữ liệu có thể duy trì

Với Python và pytest, có thể kiểm tra V2 theo bảng dữ liệu; hàm \`calculate_shipping_fee\` được giả định là hàm của sản phẩm:

~~~python
import pytest
from shipping import calculate_shipping_fee

@pytest.mark.parametrize(
    "tier,gross,discount,expected_fee",
    [
        ("Standard", 499_999, 0, 30_000),
        ("Standard", 500_000, 0, 0),
        ("Standard", 500_001, 0, 0),
        ("Standard", 510_000, 20_000, 30_000),
        ("Gold", 399_999, 0, 30_000),
        ("Gold", 400_000, 0, 0),
        ("Gold", 410_000, 10_001, 30_000),
        ("Gold", 410_000, 10_000, 0),
    ],
)
def test_shipping_policy_v2(tier, gross, discount, expected_fee):
    actual = calculate_shipping_fee(
        tier=tier,
        gross_vnd=gross,
        discount_vnd=discount,
        policy_version="V2",
    )
    assert actual == expected_fee
~~~

Đây là **mẫu minh họa**, không phải bộ test chạy độc lập nếu dự án chưa có module \`shipping\` và hợp đồng hàm tương ứng. Expected result được xác định từ chính sách đã phê duyệt, tránh sao chép logic tính phí trong implementation rồi vô tình khiến cả mã và oracle cùng sai.

### 4.5. Sau khi sửa expected, còn phải kiểm tra gì?

Tình huống đặt hàng thực còn cần **integration/system test** để bảo đảm phí được dùng đúng trên UI, API tạo đơn, hóa đơn và cơ sở dữ liệu. Hãy bổ sung những biến thể quan trọng:

1. Voucher được áp dụng hoặc bị từ chối đúng theo quy tắc.
2. Hạng thành viên tại thời điểm tính phí được lấy từ nguồn đáng tin, không chấp nhận hạng do client tự sửa.
3. Giá trị hiển thị trước khi bấm đặt đơn khớp số tiền thực tế được ghi nhận.
4. Sau retry hoặc lỗi mạng, không tạo hai đơn hoặc hai bản ghi thanh toán cho một ý định đặt hàng khi đặc tả yêu cầu tính duy nhất.
5. Những vùng, loại vận chuyển hoặc tính năng chưa áp dụng chính sách V2 vẫn theo quy tắc riêng đã phê duyệt.

Cập nhật unit test là cần thiết, nhưng **không tự chứng minh** toàn bộ hành trình thanh toán vẫn đúng.

## 5. Khi test fail sau thay đổi, đừng vội sửa sản phẩm hoặc sửa test

Một failure mới có thể có nhiều nguyên nhân:

| Hiện tượng | Giả thuyết có thể có | Bằng chứng cần kiểm tra | Hành động đúng |
| --- | --- | --- | --- |
| Test V1 kỳ vọng miễn phí nhưng V2 tính 30.000 | Quy tắc thay đổi hợp lệ | Requirement và phiên bản policy, dữ liệu đầu vào | Cập nhật oracle cho phạm vi V2 sau xác nhận |
| Test V2 Gold 400.000 nhận 30.000 | Defect sản phẩm, sai hạng hoặc cấu hình V1 vẫn bật | Trace giá trị \`tier\`, net, build, config | Ghi defect nếu yêu cầu V2 đã có hiệu lực và test setup đúng |
| Test UI không tìm thấy nút | DOM/locator đổi, render chậm hoặc sản phẩm thực sự thiếu nút | Screenshot, DOM, trạng thái API, tiêu chí trải nghiệm | Phân biệt lỗi test với defect chức năng rồi xử lý đúng phần |
| Test chỉ fail trong CI | Dữ liệu dùng chung, môi trường, race hoặc test flaky | Thứ tự chạy, log, thời gian, seed, tài nguyên | Cô lập thử nghiệm, tìm nguyên nhân; không tự bỏ qua |
| Test cũ PASS nhưng khách bị tính sai | Oracle yếu hoặc thiếu ca cho tình huống mới | Bảng truy vết, yêu cầu mới, incident, dữ liệu thực tế | Thêm ca và điều kiện quan sát để phát hiện loại failure bị bỏ sót |

### Quy trình phân loại kết quả

~~~mermaid
flowchart TD
    A["Test PASS/FAIL sau thay đổi"] --> B["Xác nhận build, policy, dữ liệu và môi trường"]
    B --> C{"Oracle còn phù hợp yêu cầu đã chốt?"}
    C -->|Không| D["Làm rõ yêu cầu; sửa expected/test có review"]
    C -->|Có| E{"Test đang quan sát đúng điều kiện và kết quả?"}
    E -->|Không| F["Sửa setup, fixture, locator hoặc cách quan sát"]
    E -->|Có| G{"Hành vi sản phẩm đáp ứng yêu cầu?"}
    G -->|Không| H["Ghi defect, chẩn đoán và sửa sản phẩm"]
    G -->|Có| I["Giữ bằng chứng; xem xét khoảng trống rủi ro"]
    D --> J["Chạy lại test và regression liên quan"]
    F --> J
    H --> J
    I --> K["Đánh giá coverage và rủi ro còn lại"]
    J --> K
~~~

**Không cập nhật expected result chỉ vì actual khác expected.** Trước hết phải biết thay đổi đến từ yêu cầu đã phê duyệt hay một failure không mong muốn. Ngược lại, đừng ghi defect khi hệ thống làm đúng chính sách mới còn test cũ chưa được cập nhật.

## 6. Cách xác định phần nào của bộ kiểm thử phải thay đổi

Đừng coi mỗi thay đổi code là lý do chạy hoặc viết lại toàn bộ test bằng cùng một công thức. Hãy thực hiện **phân tích tác động (change impact analysis)**:

### Bước 1 — Hiểu thay đổi và ranh giới áp dụng

Đọc yêu cầu/acceptance criteria mới, hợp đồng API, thay đổi thiết kế và các giả định về dữ liệu, feature flag, vai trò, phiên bản. Xác định hành vi nào **cố ý thay đổi** và hành vi nào **phải giữ ổn định**.

Với V2, ngưỡng của Gold và cơ sở tính tiền đã đổi; quy tắc Standard không voucher vẫn giữ nguyên. Đó là hai nhóm test cần xử lý khác nhau.

### Bước 2 — Vẽ đường đi chịu ảnh hưởng

~~~mermaid
flowchart LR
    A["Chính sách phí V2"] --> B["Giỏ hàng / thành viên / voucher"]
    B --> C["API báo giá"]
    C --> D["Dịch vụ tính phí"]
    D --> E["API tạo đơn"]
    E --> F["DB / hóa đơn"]
    E --> G["Thanh toán / thông báo"]
    C --> H["UI checkout"]
~~~

Sơ đồ là ví dụ minh họa luồng dữ liệu. Trong dự án thực, dùng kiến trúc và call graph đã xác nhận. Một thay đổi ở dịch vụ tính phí có thể ảnh hưởng nơi hiển thị, nơi lưu trữ và nơi thu tiền, nên bảng test phải xem cả chuỗi.

### Bước 3 — Lập bảng đối chiếu thay đổi → rủi ro → test

| Change ID | Thay đổi / vùng ảnh hưởng | Rủi ro nếu test không cập nhật | Test hiện có | Test cần cập nhật/bổ sung |
| --- | --- | --- | --- | --- |
| CH-01 | Thêm hạng Gold, ngưỡng 400.000 | Tính sai phí cho khách Gold | SH-01…03 chỉ Standard | SH-05, SH-06, thêm hạng không hợp lệ |
| CH-02 | Xét ngưỡng sau voucher | Miễn phí sai ở đơn giảm giá | SH-01…03 chỉ discount 0 | SH-04, SH-07, SH-08; thêm voucher không hợp lệ |
| CH-03 | API báo giá truyền tier và net | UI hiển thị phí khác API tạo đơn | Test API cũ chưa có tier | Contract/integration và system test |
| CH-04 | Retry đặt đơn sau timeout | Đơn/tiền bị xử lý hai lần | Happy path đơn lẻ | Retry, idempotency và DB consistency |
| CH-05 | Cấu hình phân kỳ V1/V2 | Tính theo nhầm chính sách | Test chỉ dùng một môi trường | Test feature flag và hiệu lực theo nhóm/vùng |

Các ID là ví dụ. Mỗi dự án nên có liên kết tới thay đổi, yêu cầu, test, defect và bản build để người review truy ngược được lý do một ca được thêm/sửa/bỏ.

### Bước 4 — Quyết định hành động cho từng ca

Một test có thể thuộc một trong các nhóm:

| Quyết định | Khi nào hợp lý? | Điều kiện cần giữ |
| --- | --- | --- |
| **Giữ nguyên** | Hành vi cần bảo vệ và oracle chưa đổi | Test vẫn chạy được trên cấu hình mới và có giá trị hồi quy |
| **Sửa expected/oracle** | Yêu cầu được xác nhận đã đổi | Có bằng chứng về chính sách mới, cập nhật rõ phạm vi |
| **Sửa dữ liệu/fixture** | Trạng thái, kiểu dữ liệu, thời điểm hoặc thiết lập mới | Dữ liệu đại diện, độc lập và tái hiện được |
| **Sửa cơ chế test** | API contract, locator, runner hoặc hệ thống phụ thuộc đổi | Không làm yếu assertion và không che failure |
| **Thêm test** | Phân vùng, biên, trạng thái, vai trò hoặc failure mode mới | Mục tiêu và oracle rõ, không trùng lặp vô ích |
| **Tạm hoãn / chặn** | Thiếu môi trường, dữ liệu hoặc phụ thuộc | Ghi rõ BLOCKED/NOT RUN và rủi ro tồn dư |
| **Ngừng dùng/loại bỏ** | Tính năng đã bỏ hẳn hoặc ca dư thừa không còn giá trị | Có review, ghi lý do; bảo đảm coverage rủi ro không biến mất |

Với ca test cũ trên phiên bản V1 vẫn cần hỗ trợ, không nhất thiết xóa nó: có thể giữ trong tập regression V1, gắn nhãn policy và chỉ chạy ở cấu hình V1. Nếu V1 đã ngừng hỗ trợ, vẫn nên lưu dấu vết yêu cầu và quyết định bỏ ca trong lịch sử quản lý test.

### Bước 5 — Tách test cho thay đổi và test bảo vệ phần không đổi

Các ca **xác nhận tính năng mới** chứng minh V2 thực hiện đúng phần chính sách mới. Các ca **hồi quy** bảo vệ những tính năng hoặc quy tắc không nên bị ảnh hưởng, chẳng hạn tổng tiền hóa đơn, phân quyền, quy trình tạo đơn hoặc phí vùng không áp dụng V2.

Một test mới có thể trở thành regression test trong những đợt tiếp theo. Việc phân loại giúp chọn đúng phạm vi chạy theo rủi ro, không bắt buộc một ca vĩnh viễn chỉ thuộc một nhóm.

## 7. Quy trình cập nhật bộ kiểm thử theo một thay đổi

Một chu kỳ thực tế có thể gồm bảy bước:

### 7.1. Nhận tín hiệu thay đổi sớm

Tín hiệu có thể đến từ user story, change request, thiết kế kiến trúc, pull request, hợp đồng của đối tác, incident, phân tích log, dữ liệu sử dụng, phản hồi khách hàng hay chương trình hỗ trợ sản phẩm. Đưa hoạt động rà test vào lúc **refinement/review thay đổi**, thay vì chờ CI báo đỏ.

### 7.2. Làm rõ oracle với người chịu trách nhiệm

Xác nhận requirement và mục đích sử dụng. Nếu nghiệp vụ chưa chốt cách tính trước/sau voucher, để vấn đề ở trạng thái **cần làm rõ**; không lấy một implementation hoặc test cũ làm nguồn chân lý duy nhất.

Ghi phiên bản hoặc điều kiện áp dụng oracle: ngày hiệu lực, feature flag, khu vực, đối tượng. Hai phiên bản chính sách hợp lệ cùng tồn tại không phải defect nếu hệ thống phân tuyến đúng.

### 7.3. Phân tích rủi ro và lập phạm vi

Xét mức ảnh hưởng, khả năng xảy ra, độ phức tạp, phần vừa sửa, lịch sử defect và sự không chắc chắn. Rủi ro sai số tiền hoặc xử lý thanh toán trùng thường đòi hỏi kiểm tra sâu hơn thay đổi nhỏ về trang trí giao diện.

Không chỉ xếp hạng test theo số lượng. Hãy chọn **kiểu bằng chứng** phù hợp: giá trị biên cho điều kiện ngưỡng; bảng quyết định cho nhiều luật; chuyển trạng thái và fault injection cho retry; concurrency test cho xử lý song song; UAT cho khả năng hiểu một luồng mới.

### 7.4. Sửa thiết kế test, dữ liệu và môi trường

Đối với ca chịu ảnh hưởng, cập nhật tiền điều kiện, dữ liệu, hành động, expected result, điểm quan sát, cấp độ kiểm thử, loại kiểm thử và môi trường. Xem test nào có thể tự động hóa hiệu quả và phần nào cần thực thi thủ công hoặc thăm dò.

Đối với test automation, nên review phần test thay đổi như mã sản phẩm: giữ assertion có ý nghĩa, kiểm soát dữ liệu, tránh lạm dụng sleep cố định và giả lập quá nhiều đến mức che lỗi tích hợp.

### 7.5. Chạy ca có mục tiêu, rồi regression phù hợp

Chạy nhanh những ca minh chứng cho thay đổi trước, sau đó kiểm tra ảnh hưởng lan truyền. Với bản sửa defect, **confirmation testing/retest** trả lời “failure đã thấy còn xảy ra không?”; **regression testing** trả lời “thay đổi có làm hỏng hành vi liên quan không?”.

Độ sâu và phạm vi phụ thuộc rủi ro. Bộ kiểm thử toàn hệ thống có thể chạy theo lịch, trước các mốc phát hành hoặc khi có thay đổi nguy cơ cao, trong khi test trọng tâm chạy mỗi lần cập nhật mã.

### 7.6. Phân tích FAIL và flaky test

Không được tự coi mọi test fail là defect sản phẩm. Đối chiếu yêu cầu, trạng thái dữ liệu, build, cấu hình, giả lập, lịch trình xử lý và chất lượng test. Nếu test flaky do race thực sự, đó có thể là dấu hiệu lỗi sản phẩm nghiêm trọng; nếu do test chờ sai hoặc chia sẻ dữ liệu, sửa cơ chế test và ghi lý do.

### 7.7. Cập nhật truy vết, báo cáo và rủi ro còn lại

Ghi thay đổi nào được test, ca nào thêm/sửa/loại bỏ, lý do, kết quả, người review và khoảng trống chưa kiểm tra. Khi phát hành, phải biết **bằng chứng nào là của build và chính sách hiện tại**.

## 8. Quản lý dữ liệu test khi hiểu biết và sản phẩm thay đổi

Bộ test dễ lỗi thời không chỉ vì script cũ mà vì **dữ liệu cố định không còn đại diện**. Với chính sách V2, dữ liệu test cũ toàn voucher 0 sẽ không chạm phần logic vừa sửa.

### 8.1. Một danh mục dữ liệu thử có lý do chọn lựa

| Nhóm dữ liệu | Ví dụ | Rủi ro phát hiện |
| --- | --- | --- |
| Dữ liệu bình thường | Standard 600.000, không voucher | Luồng cơ bản |
| Biên dưới/đúng/trên | Gold net 399.999/400.000/400.001 | Sai toán tử so sánh |
| Dữ liệu tương tác | Gold gross 410.000, discount 10.001 | Dùng gross thay vì net |
| Dữ liệu không hợp lệ | Discount âm hoặc lớn hơn gross | Sai validation hoặc làm âm tiền |
| Trạng thái trước đó | Voucher đã sử dụng/hết hạn | Áp sai chính sách trạng thái |
| Thứ tự và đồng thời | Retry đặt đơn khi phản hồi bị mất | Ghi trùng hoặc trạng thái không nhất quán |
| Phân quyền/đối tượng | Client tự truyền tier Gold khi tài khoản Standard | Tin dữ liệu không đáng tin từ phía client |
| Môi trường đặc thù | Feature flag V1/V2, nhiều vùng giao hàng | Nhầm cấu hình hoặc phạm vi áp dụng |

**Không nên dùng dữ liệu nhạy cảm thật** nếu dữ liệu giả lập hoặc đã khử định danh đủ đáp ứng mục tiêu kiểm thử. Nếu cần dữ liệu đại diện, phải tuân thủ yêu cầu quản lý dữ liệu của dự án.

### 8.2. Quản lý fixture và khả năng tái hiện

Test ổn định cần:

- Tạo/khởi tạo dữ liệu trước test theo trạng thái đã biết; dọn dẹp hoặc hoàn nguyên sau test.
- Tránh phụ thuộc thứ tự chạy, tài khoản dùng chung và bản ghi còn sót.
- Kiểm soát thời gian khi kiểm tra ngày hiệu lực/voucher; ghi múi giờ, nguồn đồng hồ và chính sách làm tròn.
- Ghi seed khi sinh dữ liệu ngẫu nhiên và lưu ca tối giản nếu property-based/fuzz test phát hiện failure.
- Phân biệt mock, sandbox và hệ thống tích hợp thật trong báo cáo.

Ví dụ, test voucher “còn hiệu lực” dùng thời gian hệ thống thực sẽ đến ngày bắt đầu FAIL do voucher hết hạn. Điều đó không tự động là defect sản phẩm; test cần fixture có đồng hồ được kiểm soát hoặc voucher tạo mới phù hợp. Tuy nhiên, tuyệt đối không “chữa” bằng cách bỏ kiểm tra ngày hết hạn nếu ngày hết hạn là rủi ro cần bảo vệ.

## 9. Bộ regression nên được tổ chức và làm mới như thế nào?

Không phải mọi thay đổi đều chạy toàn bộ test ngay lập tức, nhưng phạm vi chọn phải có căn cứ. Có thể xây các tầng:

| Tầng kiểm thử | Mục đích | Thời điểm minh họa |
| --- | --- | --- |
| **Smoke / kiểm tra tối thiểu** | Xác nhận build chạy và luồng trọng yếu không hỏng rõ rệt | Mỗi build triển khai môi trường kiểm thử |
| **Targeted change tests** | Kiểm tra trực tiếp hành vi vừa thay đổi và biên quan trọng | Mỗi thay đổi yêu cầu hoặc mã liên quan |
| **Risk-focused regression** | Bảo vệ những vùng có tác động lan truyền hoặc hậu quả lớn | Pull request hoặc trước phát hành theo đánh giá rủi ro |
| **Broader regression** | Tìm tương tác ngoài phạm vi trực tiếp, rủi ro tích lũy | Theo lịch hoặc các mốc phát hành quan trọng |
| **Exploratory / acceptance / nonfunctional** | Khám phá tình huống chưa định nghĩa, giá trị người dùng, hiệu năng, bảo mật, tương thích | Theo rủi ro và mục tiêu phiên bản |

Các tầng có thể chồng lấn; đây là gợi ý tổ chức, không phải yêu cầu một CI pipeline cụ thể. Nếu thay đổi ở cơ chế thanh toán cốt lõi, nhóm có thể chạy rộng và sâu hơn ngay cả khi số dòng code rất ít.

### 9.1. Không đánh giá chất lượng bằng số lượng test

500 ca test gần giống nhau kiểm tra một đường đi có thể kém giá trị hơn 50 ca được chọn đúng rủi ro, trạng thái, biên và tích hợp. Chỉ số hữu ích nên trả lời:

- Những yêu cầu, rủi ro và hành trình quan trọng đã có test được thiết kế và chạy chưa?
- Bao nhiêu ca **thực thi được** trên phiên bản hiện tại? Bao nhiêu PASS, FAIL, BLOCKED, NOT RUN hoặc INCONCLUSIVE?
- Các nhánh/đường đi mã nào thực sự đã chạy, nhưng còn thiếu oracle hoặc dữ liệu ở đâu?
- Defect được phát hiện sau phát hành có chỉ ra loại failure chưa được mô hình hóa không?
- Những test nào gần như luôn trùng lặp, không ổn định hoặc quá tốn chi phí so với giá trị?

**100% statement/line coverage** chỉ cho thấy các dòng đã được thực thi theo cách đo; không chứng minh điều kiện, phép tính và kết quả đúng. **100% test pass** chỉ là kết quả của các ca đã chạy với oracle và môi trường tương ứng.

### 9.2. Sử dụng mutation testing có mục đích

Mutation testing cố ý thay đổi nhỏ trong mã để kiểm tra bộ test có phát hiện được hay không. Ví dụ biến điều kiện \`net >= 400_000\` thành \`net > 400_000\`. Nếu bộ test không fail, có thể thiếu ca Gold đúng ngưỡng 400.000.

Mutation score có thể cung cấp tín hiệu về độ nhạy của test, nhưng không chứng minh mọi defect được bao phủ; một số mutation tương đương, không khả thi hoặc ngoài phạm vi. Dùng kỹ thuật này có chọn lọc cho logic quan trọng thay vì coi điểm số là mục tiêu duy nhất.

### 9.3. Dành chỗ cho exploratory testing và học từ production

Automated regression kiểm tra rất tốt hành vi đã biết. **Exploratory testing** giúp tìm câu hỏi mới khi tính năng, bối cảnh hoặc rủi ro chưa được hiểu hết. Phản hồi hỗ trợ khách hàng, telemetry an toàn, log, incident và kết quả UAT là nguồn gợi ý thay đổi test quan trọng.

Sau mỗi defect đáng kể, hỏi: “Điều kiện nào đã kích hoạt? Vì sao test cũ không nhìn thấy? Cần sửa oracle, dữ liệu, môi trường, cấp độ hay kỹ thuật nào?” Đưa câu trả lời vào backlog kiểm thử để hiểu biết mới trở thành năng lực phát hiện lâu dài.

## 10. Duy trì tự động hóa mà không tạo thêm báo động giả

Thay đổi UI/API dễ làm test automation “đỏ” dù hành vi nghiệp vụ không sai. Nhưng sửa test chỉ để xanh lại có thể xóa mất giá trị bảo vệ.

### 10.1. Những dấu hiệu cần xem xét

| Dấu hiệu | Rủi ro của bộ test | Cách xử lý |
| --- | --- | --- |
| Test dùng locator dựa vào vị trí nút hoặc CSS dễ thay đổi | Thất bại giả khi bố cục đổi | Dùng locator ổn định mang ý nghĩa như accessible role hoặc test ID nếu hợp lý |
| Dùng \`sleep(5)\` để chờ | Vừa chậm vừa flaky trên môi trường khác | Đợi sự kiện/trạng thái có điều kiện và timeout được định nghĩa |
| Dữ liệu dùng chung giữa nhiều ca | Kết quả phụ thuộc thứ tự hoặc đồng thời | Fixture cô lập, reset, dữ liệu riêng |
| Assertion chỉ kiểm tra HTTP 200 | Pass dù dữ liệu/tiền/trạng thái bị sai | Bổ sung oracle cho response và tác dụng phụ cần bảo vệ |
| Mock trả kết quả quá lý tưởng | Che lỗi hợp đồng, timeout, retry ngoài thực tế | Contract/integration test; fault injection khi phù hợp |
| Một ca E2E quá dài, kiểm nhiều hành vi | Khó tìm nguyên nhân khi fail, chậm và không ổn định | Chia theo mục tiêu; đẩy kiểm tra logic xuống tầng thích hợp |
| Mọi test fail đều tự động rerun cho xanh | Dễ che defect xảy ra không ổn định | Lưu cả lần fail đầu và kết quả rerun, điều tra nguyên nhân |

### 10.2. Test cũng cần review

Khi thay đổi một bộ test tự động:

1. Review lý do thay đổi cùng requirement/change ID.
2. Kiểm tra expected result độc lập với code đang kiểm thử, nhất là quy tắc tiền và quyền.
3. Bảo đảm test cũ quan trọng vẫn có bằng chứng bao phủ hoặc ca thay thế rõ.
4. Thực thi test mới với cả dữ liệu đạt và dữ liệu có thể kích hoạt lỗi.
5. Xem lại tốc độ, tính ổn định và lượng dữ liệu/secret test có thể để lộ.

Không cần cố viết test để kiểm tra chính từng dòng test đơn giản; thay vào đó, review oracle, thử ca biên và dùng kỹ thuật như mutation khi giá trị rủi ro phù hợp.

## 11. Quyết định giữ, thay, hoãn hoặc loại bỏ test cũ

Không nên tích lũy mã test vô hạn chỉ để số lượng tăng. Nhưng **xóa test** có thể tạo lỗ hổng hồi quy, nên cần quyết định dựa trên giá trị:

| Tình huống | Cách quyết định |
| --- | --- |
| Yêu cầu còn hiệu lực, test ổn định, rủi ro quan trọng | **Giữ**, kể cả test đã nhiều năm tuổi |
| Yêu cầu đổi và test có oracle lỗi thời | **Cập nhật** theo tiêu chí đã thống nhất; ghi lịch sử |
| Tính năng còn tồn tại nhưng kiến trúc mới tạo rủi ro khác | **Giữ ca liên quan + thêm** kiểm tra trạng thái, tích hợp hoặc tải |
| Test trùng một cách vô ích, không bổ sung điều kiện hay oracle | **Gộp hoặc loại bỏ có review**, chứng minh coverage quan trọng vẫn được giữ |
| Tính năng đã ngừng hỗ trợ | **Ngừng chạy** theo chính sách, lưu lý do và phiên bản; không tự xóa bằng chứng lịch sử cần thiết |
| Test bị chặn vì môi trường | **Ghi BLOCKED**, ưu tiên gỡ trở ngại, không chuyển thành PASS |
| Test flaky nhưng phản ánh cơ chế nguy hiểm | **Điều tra và khắc phục nguồn bất định**, đừng đơn giản bỏ assertion |

Một ví dụ: trước đây V1 miễn phí vận chuyển theo gross; V2 dùng net. Nếu V1 vẫn có khách đang sử dụng, giữ test V1 ở tập riêng và chạy khi thay đổi ảnh hưởng V1. Nếu V1 đã chính thức kết thúc và không còn được hỗ trợ, test V1 có thể được retire sau review, nhưng ghi nhận rằng việc loại bỏ **không đồng nghĩa** V1 từng không cần kiểm tra.

## 12. Đo hiệu quả của việc cập nhật bộ kiểm thử

Một lần cập nhật test nên cải thiện **khả năng đánh giá rủi ro**, không chỉ tăng tỷ lệ PASS. Có thể đánh giá theo nhiều trục:

| Chỉ số / tín hiệu | Nó giúp nhận biết | Cần tránh hiểu lầm |
| --- | --- | --- |
| **Coverage yêu cầu/rủi ro** | Các requirement hoặc risk ID có liên kết test và kết quả | Một test liên kết không nghĩa mọi nhánh của rủi ro đã được kiểm chứng |
| **Coverage dữ liệu biên và trạng thái** | Các phân vùng, mốc và transition quan trọng đã thử | Mô hình phân vùng có thể thiếu điều kiện mới |
| **Defect detection** | Có tìm được failure quan trọng mà bộ cũ bỏ sót? | Nhiều bug report không tự đồng nghĩa chất lượng test cao |
| **Defect leakage / escaped defects** | Failure nào xuất hiện sau giai đoạn đã kiểm thử? | Cần bối cảnh phát hành và mức độ ảnh hưởng; không chỉ đếm tổng |
| **Flaky rate / tính ổn định** | Test có cho kết luận đáng tin khi chạy lặp trong điều kiện tương đương? | Flaky có thể là defect của sản phẩm, không phải luôn lỗi test |
| **Thời gian phản hồi** | Nhóm nhận kết quả test đủ sớm để sửa hiệu quả không? | Pipeline nhanh không giúp nếu oracle yếu |
| **Tỷ lệ PASS/FAIL có mẫu số** | Trạng thái các ca **đã chạy và có kết luận** | Không trộn BLOCKED/NOT RUN vào PASS |
| **Phản hồi từ UAT/vận hành** | Bộ test đã bảo vệ nhu cầu người dùng và khả năng vận hành chưa? | Kết quả UAT mẫu nhỏ không tự suy rộng ra toàn bộ người dùng |

Ví dụ báo cáo trước thay đổi “300/300 test PASS” có thể ít ý nghĩa hơn báo cáo sau thay đổi “310 test được thiết kế; 302 PASS, 3 FAIL, 3 NOT RUN, 2 BLOCKED; đã bao phủ biên Gold và net sau voucher, nhưng retry thanh toán còn thiếu môi trường”. Báo cáo sau thể hiện rõ những gì đã biết và còn thiếu.

### 12.1. Rủi ro còn lại cần được nói rõ

Nhóm có thể đã kiểm tra chính sách V2 trên staging, nhưng chưa thử tất cả mã giảm giá, vùng giao hàng, đồng hồ ở thời điểm chuyển ngày hoặc mức tải khuyến mãi lớn. Những khoảng trống phải được ghi, ưu tiên và có người chịu trách nhiệm; trạng thái “ngoài phạm vi kiểm thử” không làm rủi ro sản phẩm tự biến mất.

## 13. Ví dụ lập kế hoạch cập nhật bộ test cho một lần phát hành

Giả sử đội có hai ngày trước khi phát hành V2, có ràng buộc về nhân lực và môi trường. Kế hoạch hợp lý theo rủi ro có thể là:

| Ưu tiên minh họa | Phần kiểm thử | Lý do | Đầu ra kỳ vọng |
| --- | --- | --- | --- |
| Cao | Kiểm tra Standard/Gold và biên net sau voucher | Trực tiếp ảnh hưởng số tiền thu của khách | Oracle được xác nhận; bảng SH-01…08 đã chạy |
| Cao | Đối chiếu API báo giá, đơn hàng, DB/hóa đơn | Sai lệch giữa nơi hiển thị và nơi ghi tiền | Test tích hợp về số tiền nhất quán |
| Cao | Retry/tạo đơn trùng nếu kiến trúc đặt hàng thay đổi cùng lần phát hành | Hậu quả tài chính và dữ liệu | Test retry, idempotency hoặc ghi rõ blocker |
| Trung bình | Ma trận vùng giao hàng và cấu hình phân kỳ V1/V2 | Phạm vi áp dụng chính sách có thể bị sai | Test theo vùng, flag, nhóm tài khoản |
| Trung bình | Kiểm tra hiệu lực voucher ở biên thời gian | Điều kiện thời gian dễ sai | Test với đồng hồ và dữ liệu có thể kiểm soát |
| Theo bối cảnh | Kiểm tra hình thức hiển thị phí trên màn hình phụ | Tác động tùy mức độ người dùng và luồng quan trọng | Kết quả và rủi ro chưa thử được ghi |

Đây không phải xếp hạng áp dụng mọi dự án. Nếu lần phát hành chỉ đổi chính sách V2 mà **không** sửa cơ chế retry, vẫn có thể giữ regression trọng tâm của giao dịch và chọn phạm vi rộng hơn theo rủi ro lịch sử; nếu vừa thay hệ thống hàng đợi, cần ưu tiên test tương tranh cao hơn.

### 13.1. Mẫu phiếu review test suite theo thay đổi

~~~text
Change ID: CH-02
Mô tả: Phí vận chuyển V2 tính ngưỡng theo net sau voucher
Nguồn oracle: Chính sách V2 đã được người phụ trách phê duyệt
Build / cấu hình: Build X, feature flag V2 bật

Rủi ro chính:
  - Tính thiếu/thừa phí khi voucher đưa net qua ngưỡng
  - API báo giá và bản ghi đơn hàng dùng hai cơ sở tiền khác nhau

Test giữ nguyên:
  - SH-01, SH-02, SH-03 (Standard, không voucher)
Test sửa oracle:
  - SH-04 (gross 510000, discount 20000 => net 490000)
Test mới:
  - SH-05, SH-06, SH-07, SH-08; test voucher/role không hợp lệ
Regression liên quan:
  - API báo giá, tạo đơn, hóa đơn, thanh toán, trạng thái đơn

Môi trường và dữ liệu:
  - Staging, tài khoản Standard/Gold, voucher test riêng
  - Reset DB; ghi request ID và config

Kết quả:
  - PASS/FAIL/NOT RUN/BLOCKED/INCONCLUSIVE theo từng ca
  - Liên kết defect và thay đổi nếu có

Khoảng trống:
  - Những vùng/chương trình giảm giá chưa thử, tải và sự cố mạng
Quyết định:
  - Người chịu trách nhiệm và bước kiểm tra/giảm thiểu tiếp theo
~~~

## 14. Các sai lầm thường gặp

| Nhận định dễ gây sai lầm | Hệ quả | Cách hiểu đúng |
| --- | --- | --- |
| “CI xanh mấy tháng nên không cần cập nhật test.” | Rủi ro mới không có ca và oracle tương ứng. | Xem lại test theo thay đổi yêu cầu, sử dụng và môi trường. |
| “Pesticide paradox nghĩa là test cũ vô ích.” | Xóa mất hàng rào hồi quy hữu ích. | Giữ bất biến còn quan trọng, bổ sung biến thể và hiểu biết mới. |
| “Cứ thêm thật nhiều test là an toàn hơn.” | Tăng trùng lặp, chậm và chi phí mà chưa tăng phát hiện rủi ro. | Ưu tiên mục tiêu, dữ liệu, oracle và cấp độ đúng. |
| “Test đỏ thì sửa expected theo actual.” | Dễ hợp thức hóa defect. | Xác nhận chính sách trước, phân biệt thay đổi dự kiến với failure. |
| “Test xanh nên không còn defect.” | Suy rộng vượt phạm vi dữ liệu và môi trường đã thử. | Báo cáo coverage cùng giả định và rủi ro còn lại. |
| “Đổi backend, giao diện không đổi thì test không cần đổi.” | Bỏ sót race, retry, nhất quán và lỗi phụ thuộc. | Đánh giá thiết kế/tích hợp và bổ sung điều kiện kích hoạt. |
| “Flaky test cứ rerun đến lúc xanh.” | Che lỗi không ổn định trong sản phẩm hoặc test. | Giữ bằng chứng lần fail, điều tra nguyên nhân, sửa có kiểm chứng. |
| “Mock test PASS chứng minh tích hợp thật đúng.” | Không bao phủ hợp đồng, trạng thái và timing đối tác. | Bổ sung contract/integration test theo rủi ro. |
| “Xóa test không còn chạy được là dọn dẹp.” | Có thể làm mất coverage quan trọng. | Review lý do, test thay thế và phạm vi hỗ trợ. |
| “Đã cập nhật code test nên không cần xác nhận lại nhu cầu.” | Test có thể bảo vệ một hành vi không có giá trị với người dùng. | Kết hợp verification với validation/UAT khi thay đổi ảnh hưởng sử dụng. |

## 15. Bài tập thực hành

### Bài 1 — Giữ, cập nhật hay thêm test?

Một cửa hàng có chính sách V1 miễn phí vận chuyển từ 500.000 VND trước giảm giá. V2 dùng ngưỡng Standard 500.000, Gold 400.000, cả hai theo tổng **sau** voucher.

Với mỗi ca sau, hãy chọn hành động: **giữ**, **sửa oracle**, **thêm**, **ngừng dùng theo điều kiện**, và giải thích:

1. Standard gross 499.999, voucher 0, expected phí 30.000.
2. Standard gross 510.000, voucher 20.000, expected phí 0 theo V1.
3. Gold gross 400.000, voucher 0, trước đây chưa có test.
4. Test chính sách V1 vẫn chạy khi feature flag V1 phục vụ nhóm khách cũ.
5. Test UI cũ dùng locator theo vị trí phần tử và nay fail sau khi thay bố cục, trong khi người dùng vẫn xem được phí đúng.

**Gợi ý đáp án:**

1. Giữ vì oracle và điều kiện vẫn hợp lệ.
2. Sửa expected thành 30.000 **sau khi xác nhận** V2 và dữ liệu đúng.
3. Thêm ca, expected 0, đồng thời thêm 399.999 và 400.001 nếu cần kiểm tra biên.
4. Giữ và gắn phạm vi V1; chỉ retire khi chính sách đó chính thức ngừng được hỗ trợ.
5. Chẩn đoán locator và sửa cơ chế test nếu lỗi do test; bảo đảm assertion về phí vẫn còn, không bỏ test chỉ để pipeline xanh.

### Bài 2 — Đọc ý nghĩa của 100% PASS

Sau bản phát hành mới, báo cáo ghi “250/250 test PASS”. Trong tháng đầu, khách phản ánh phí giao hàng sai khi dùng voucher và hệ thống chỉ có test cho \`discount = 0\`.

**Câu hỏi:** Báo cáo 250/250 có sai không? Vì sao vẫn có failure? Bạn sẽ bổ sung test thế nào?

**Gợi ý:** Con số có thể đúng đối với **những ca đã chạy**; sai lầm là suy ra bộ test bao phủ mọi rủi ro. Cần xác minh quy tắc mới, thêm giá trị biên theo net, tương tác voucher/hạng khách, test API–DB/hóa đơn và ghi thiếu sót coverage trong báo cáo.

### Bài 3 — Thay đổi kiến trúc, không thay đổi yêu cầu

API tạo đơn trước đây ghi DB đồng bộ, nay gửi thông điệp đến hàng đợi. Yêu cầu vẫn là **một ý định đặt hàng hợp lệ không được tạo hai đơn khi client retry cùng idempotency key**.

Hãy nêu ít nhất **bốn** ca hoặc điều kiện cần xem xét ngoài happy path.

**Gợi ý:** Gửi request lặp liên tiếp; hai request song song; response bị mất sau khi DB đã ghi; consumer xử lý lại sau crash; thông điệp đến sai thứ tự; kiểm tra số đơn và tác dụng phụ trong DB. Các điều kiện phải phù hợp cơ chế idempotency và hợp đồng hệ thống đã được xác nhận.

### Bài 4 — Tìm lý do một test bị flaky

Test voucher hết hạn PASS trên máy phát triển nhưng FAIL trong CI vào một số thời điểm trong ngày.

Hãy đưa ra ba giả thuyết và cách kiểm chứng, rồi đề xuất cách sửa test.

**Gợi ý:** Lệch múi giờ giữa máy/CI; thời gian chạy vượt thời hạn voucher; dữ liệu fixture dùng chung. Ghi timestamp và timezone, cố định đồng hồ, tạo voucher theo trạng thái kiểm soát được, cô lập dữ liệu. Nếu sản phẩm tính sai múi giờ thật, mở defect thay vì chỉ tăng thời gian chờ.

### Bài 5 — Bảng truy vết theo rủi ro

Giả sử có ba risk ID:

- **R-01:** tính sai phí vận chuyển tại biên.
- **R-02:** tạo hai đơn sau retry.
- **R-03:** khách không hiểu chính sách phí hiển thị trong checkout.

Hãy viết một bảng có cột **risk ID → mục tiêu → test/hoạt động → oracle → dữ liệu/môi trường → khoảng trống**.

**Gợi ý:** Với R-01 dùng unit/integration + biên 400.000/500.000 và net; R-02 dùng concurrency/integration + đối chiếu DB; R-03 dùng UAT với khách đại diện, quan sát họ giải thích phí và tổng thanh toán. Một bộ test thuần tự động có thể bao phủ tốt R-01/R-02 nhưng chưa đủ cho mục tiêu validation của R-03.

### Bài 6 — Khi nào có thể retire test?

Nhóm muốn xóa 80 test kiểm tra chính sách V1 vì V2 đã triển khai cho gần hết khách. Tuy nhiên, một vùng vẫn dùng V1 qua feature flag.

**Câu hỏi:** Có nên xóa ngay không? Cần bằng chứng gì để quyết định?

**Gợi ý:** Chưa nên xóa toàn bộ khi V1 còn được hỗ trợ. Cần xác nhận vùng/nhóm còn chạy V1, yêu cầu hỗ trợ, mức rủi ro, test thay thế và kế hoạch kết thúc V1. Khi V1 chính thức ngừng, review việc retire, cập nhật truy vết và giữ dấu vết quyết định.

## 16. Checklist cập nhật bộ kiểm thử

Trước khi báo bộ test đã phù hợp với phiên bản mới, hãy kiểm tra:

- [ ] Có danh sách thay đổi về **yêu cầu, kiến trúc, dữ liệu, tích hợp, môi trường hoặc nhu cầu người dùng**.
- [ ] Những **quy tắc cũ vẫn đúng** và những **quy tắc mới** đã được phân biệt rõ.
- [ ] Test oracle được xác nhận theo **phiên bản và phạm vi áp dụng**; không sửa expected chỉ vì actual khác.
- [ ] Có phân tích rủi ro, tác động và bảng truy vết từ **change/risk → requirement → test → kết quả**.
- [ ] Các giá trị biên, phân vùng, trạng thái, quyền và tổ hợp mới đã được xem xét.
- [ ] Đã kiểm tra những **tác dụng phụ** quan trọng, không chỉ status code hay nội dung UI.
- [ ] Fixture, thời gian, môi trường, feature flag và dữ liệu thử đại diện, độc lập và có thể tái hiện.
- [ ] Các test giữ nguyên vẫn có giá trị; test sửa/thêm/ngừng dùng có lý do và review.
- [ ] Có targeted tests, retest, regression và kiểm thử phi chức năng/acceptance nếu rủi ro yêu cầu.
- [ ] Test flaky được phân tích nguyên nhân; kết quả FAIL không bị che bằng rerun hoặc bỏ assertion.
- [ ] Báo cáo tách PASS, FAIL, BLOCKED, NOT RUN, INCONCLUSIVE với mẫu số rõ ràng.
- [ ] Người phụ trách biết các rủi ro **chưa được kiểm chứng** và kế hoạch giảm thiểu/kiểm tra tiếp.

## 17. Ghi nhớ

Bộ kiểm thử là một **mô hình kiểm tra** dựa trên hiểu biết hiện có về sản phẩm, người dùng, dữ liệu, kiến trúc và rủi ro. Khi các yếu tố đó thay đổi, mô hình cũng cần được xem xét lại. Việc chạy mã test không đổi nhiều lần vẫn có ích cho hồi quy, nhưng không tự tạo bằng chứng về những kịch bản mới mà test chưa từng hỏi tới.

Hãy **giữ những test vẫn bảo vệ hành vi quan trọng, cập nhật những oracle và điều kiện đã lỗi thời, bổ sung test cho các rủi ro mới, điều tra test không ổn định, và loại bỏ ca không còn giá trị bằng quyết định có truy vết**. Mục tiêu cuối cùng không phải sở hữu bộ test nhiều ca nhất hay luôn xanh, mà là có **bằng chứng kịp thời, đáng tin và đủ liên quan** để quyết định chất lượng sản phẩm đang phát triển.
