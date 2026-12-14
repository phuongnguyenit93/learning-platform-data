# Phân biệt lỗi sản phẩm với lỗi trong mã hoặc dữ liệu kiểm thử

> **Mục tiêu học tập:** Sau bài này, người học có thể phân biệt **defect của sản phẩm**, **defect của test code**, **dữ liệu kiểm thử sai**, **môi trường kiểm thử không phù hợp** và **test không ổn định**; giải thích vì sao một test thất bại chưa đủ để kết luận sản phẩm có lỗi; kiểm tra lại *test oracle*, tiền điều kiện và bằng chứng; xây dựng quy trình phân loại nguyên nhân một cách tái lập được; lập báo cáo đúng loại vấn đề và ngăn cả *false positive* lẫn *false negative*.

Bài học thuộc chương **Sai sót và khiếm khuyết** trong mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun xây dựng nền tảng kiểm thử phần mềm từ *error – defect – failure*, *verification – validation*, cấp độ và loại kiểm thử, thiết kế test case, dữ liệu/môi trường, kiểm thử thủ công hay tự động, ghi nhận lỗi đến đánh giá mức bao phủ theo rủi ro.

**Câu hỏi trung tâm:** Khi một test báo đỏ, điều gì thực sự sai: sản phẩm được kiểm thử, chính bài test, dữ liệu test hay bối cảnh chạy test? Muốn sửa đúng, trước hết phải tìm đúng nguyên nhân.

## 1. Test thất bại là tín hiệu cần điều tra, chưa phải kết luận

Giả sử một CI pipeline chạy 300 test: 299 pass, một test có tên `shouldApplyDiscountAtMinimum` fail vì hệ thống không áp dụng mã giảm giá cho đơn hàng 500.000 đồng. Có ít nhất bốn khả năng:

1. Sản phẩm dùng điều kiện `subtotal > 500000` dù yêu cầu là **từ 500.000 đồng trở lên**, tức `subtotal >= 500000`.
2. Sản phẩm hoạt động đúng, nhưng test viết **giá trị mong đợi sai**: giảm 20% thay vì 10%.
3. Test tạo **mã khuyến mãi đã hết hạn hoặc hết lượt**, nhưng lại kỳ vọng áp mã thành công.
4. Test chạy ở môi trường có **đồng hồ, cấu hình, tài khoản hoặc dịch vụ phụ thuộc** khác với tiền điều kiện đã quy định.

Cùng một dòng `FAIL` không chỉ rõ nguồn gốc. Người kiểm thử phải thu thập bằng chứng để phân biệt. Ngược lại, một test `PASS` cũng chưa chứng minh sản phẩm đúng: test có thể không chạm vào trường hợp biên, không kiểm assertion thực chất hoặc lấy kết quả mong đợi từ chính logic bị lỗi.

**Nguyên tắc:** Phân loại bằng **hành vi thực tế + nguồn sự thật độc lập + điều kiện chạy + bằng chứng tái hiện**, không phân loại chỉ bằng màu đỏ/xanh của test runner.

## 2. Ôn lại error, defect và failure trước khi tìm nguồn lỗi

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Error (sai sót của con người)** | Nhầm lẫn trong hiểu yêu cầu, thiết kế, lập trình, viết test hoặc tạo dữ liệu. | Người viết test hiểu “giảm 10%” thành “giảm 20%”. |
| **Defect/Fault (khiếm khuyết)** | Sai lệch trong một sản phẩm công việc: code ứng dụng, test code, đặc tả, dữ liệu hoặc cấu hình; có khả năng gây hành vi sai. | Assertion mong đợi 120.000 đồng thay vì 60.000 đồng cho đơn 600.000 đồng. |
| **Failure (biểu hiện sai khi thực thi)** | Hành vi quan sát được không đáp ứng kết quả yêu cầu trong điều kiện xác định. | Test kỳ vọng giảm 120.000 đồng nhưng hàm ứng dụng trả 60.000 đồng. |

Có hai câu hỏi riêng biệt:

- **Failure được quan sát ở đâu?** Ví dụ: tại ứng dụng, ở test runner, trong bước thiết lập dữ liệu, lúc tích hợp với hệ thống ngoài.
- **Defect hoặc nguyên nhân nền nằm ở đâu?** Có thể là mã sản phẩm, mã test, dữ liệu kiểm thử, cấu hình, hạ tầng hay yêu cầu chưa rõ.

Sự khác biệt rất quan trọng: một assertion thất bại **là failure của bài kiểm thử theo nghĩa kỹ thuật**, nhưng không tự động là **failure của sản phẩm so với yêu cầu đúng**. Đồng thời, không phải mọi lần chạy test bị gián đoạn đều là defect trong code: dịch vụ phụ trợ không sẵn sàng hoặc dữ liệu setup thất bại cũng có thể làm test không thể đánh giá sản phẩm.

### 2.1. Sản phẩm cần được kiểm chứng theo hai chiều

- **Verification:** hành vi ứng dụng có tuân theo đặc tả, hợp đồng API và quy tắc đã thống nhất không?
- **Validation:** đặc tả và cách sản phẩm vận hành có đáp ứng đúng nhu cầu thực tế của người dùng/nghiệp vụ không?

Nếu cả test lẫn ứng dụng cùng dựa vào một đặc tả sai, test có thể pass. Khi đó cần xem lại đặc tả với người có thẩm quyền nghiệp vụ, không chỉ sửa assertion để vừa với đầu ra của sản phẩm.

## 3. Bản đồ nguồn nguyên nhân: không gom mọi vấn đề vào “bug sản phẩm”

| Nhóm nguyên nhân | Mô tả | Ví dụ | Hướng xử lý ban đầu |
|---|---|---|---|
| **Defect sản phẩm – logic** | Mã sản phẩm cho kết quả trái yêu cầu được xác nhận. | Điều kiện áp khuyến mãi dùng `>` thay vì `>=`. | Tạo issue sản phẩm; sửa logic, thêm regression test. |
| **Defect sản phẩm – tích hợp/cấu hình** | Hợp đồng giao tiếp hoặc cấu hình thuộc phạm vi sản phẩm bị sai. | API trả sai trạng thái hoặc cấu hình phân quyền production thiếu vai trò hợp lệ. | Khoanh vùng thành phần, đối chiếu hợp đồng, sửa cấu hình/mã được quản lý. |
| **Defect test code** | Assertion, thứ tự thao tác, mock, bộ kiểm tra hoặc điều kiện chờ của test bị sai. | Test chờ sai selector hoặc kỳ vọng giảm 20% thay vì 10%. | Sửa test, xác thực oracle và giữ khả năng bắt lỗi thật. |
| **Defect dữ liệu test/fixture** | Dữ liệu chuẩn bị cho bài test không đáp ứng tiền điều kiện, không nhất quán hoặc đã cũ. | Coupon hết hạn, ID không tồn tại, khách đã dùng hết lượt. | Sửa fixture/seed/setup, kiểm tra tính cô lập và vòng đời dữ liệu. |
| **Vấn đề môi trường/hạ tầng test** | Phiên bản dịch vụ, biến môi trường, đồng hồ, mạng, tài nguyên hoặc quyền trong môi trường kiểm thử không phù hợp. | CI trỏ nhầm API staging hoặc database chưa migrate. | Sửa môi trường và cách xác nhận sẵn sàng trước test. |
| **Không ổn định / flaky test** | Cùng mã và điều kiện dự kiến cho kết quả khác nhau không có chủ đích. | Test pass cục bộ, fail từng lúc do race condition hoặc dữ liệu dùng chung. | Thu thập bằng chứng nhiều lần, kiểm tra đồng bộ, dữ liệu, hạ tầng; chưa vội gán nguyên nhân. |
| **Yêu cầu/test oracle chưa rõ** | Chưa có tiêu chuẩn độc lập để phân biệt đúng/sai. | “Áp giảm giá vào tổng tiền” nhưng chưa rõ trước hay sau phí vận chuyển. | Làm rõ quy tắc với nghiệp vụ, cập nhật tiêu chí rồi mới kết luận. |

**Lưu ý phân loại:** Nếu dữ liệu **sản xuất** sai và người dùng nhận kết quả sai, đó có thể là **vấn đề chất lượng sản phẩm hoặc dữ liệu nghiệp vụ**, không được coi như lỗi fixture chỉ vì có liên quan dữ liệu. Tương tự, lỗi cấu hình ở hệ thống chạy thật có thể thuộc trách nhiệm sản phẩm/vận hành. Tên nhóm phản ánh **nguồn gây ra vấn đề và phạm vi ảnh hưởng**, không phải chỉ phản ánh loại tệp.

## 4. Ví dụ xuyên suốt: mã giảm giá GIAM10

### 4.1. Quy tắc đã được nghiệp vụ xác nhận

Giả sử một cửa hàng có mã **GIAM10**:

- Đơn hàng có **tổng đủ điều kiện từ 500.000 đồng trở lên** được giảm **10%**.
- Mã phải **chưa hết hạn** tại thời điểm kiểm tra.
- Trong ví dụ, chưa xét giới hạn lượt dùng, giới hạn giảm tối đa, phí vận chuyển và thuế.
- Giá trị tiền được tính theo số nguyên VND; ví dụ chọn số chia hết để tránh tranh luận về làm tròn.

Bảng ví dụ làm *test oracle* ban đầu:

| Tổng đủ điều kiện | Trạng thái mã | Giảm giá đúng | Lý do |
|---:|---|---:|---|
| 499.999 đồng | Còn hạn | 0 đồng | Chưa đạt ngưỡng. |
| **500.000 đồng** | **Còn hạn** | **50.000 đồng** | Đúng ngưỡng vẫn được áp dụng. |
| 600.000 đồng | Còn hạn | 60.000 đồng | 10% của 600.000 đồng. |
| 600.000 đồng | Hết hạn | 0 đồng | Không đáp ứng tiền điều kiện. |

Bảng trên là nguồn tham chiếu **độc lập với hàm đang kiểm thử**, được rút từ quy tắc nghiệp vụ. Đây là điểm mấu chốt để phân biệt lỗi thật và lỗi do test.

### 4.2. Trường hợp A: defect nằm trong mã sản phẩm

Ví dụ TypeScript giản lược:

~~~ts
type Coupon = {
  minimumVnd: number;
  rate: number;
  expiresAt: string; // Chuỗi UTC ISO-8601, cùng định dạng
};

export function discountVnd(
  subtotalVnd: number,
  coupon: Coupon,
  nowUtc: string
): number {
  if (nowUtc >= coupon.expiresAt) return 0;

  // DEFECT: điều kiện > đã loại bỏ trường hợp bằng đúng ngưỡng.
  if (subtotalVnd > coupon.minimumVnd) {
    return Math.round(subtotalVnd * coupon.rate);
  }

  return 0;
}
~~~

Test tái hiện với mã còn hạn:

~~~ts
const coupon = {
  minimumVnd: 500_000,
  rate: 0.10,
  expiresAt: "2027-02-28T00:00:00.000Z",
};

const nowUtc = "2027-02-27T00:00:00.000Z";

expect(discountVnd(500_000, coupon, nowUtc)).toBe(50_000);
// Thực tế: 0; theo yêu cầu: 50_000.
~~~

**Bằng chứng để phân loại defect sản phẩm:** (1) Quy tắc nghiệp vụ đã xác nhận bao gồm giá trị bằng ngưỡng; (2) dữ liệu/đồng hồ phù hợp; (3) hàm trả 0 tại đúng 500.000 đồng; (4) cùng dữ liệu, việc sửa `>` thành `>=` trả kết quả đúng mà không làm hỏng trường hợp 499.999 đồng. Có thể tạo bug report sản phẩm và test hồi quy cho cả hai bên ngưỡng.

### 4.3. Trường hợp B: lỗi nằm trong assertion của test

Giữ nguyên quy tắc giảm **10%**. Một test khác viết:

~~~ts
expect(discountVnd(600_000, coupon, nowUtc)).toBe(120_000);
~~~

Hàm trả **60.000 đồng**, đúng với 10%. Assertion mong **120.000 đồng** tương đương 20%, nên test sẽ báo fail dù kết quả sản phẩm cho trường hợp này là đúng. Đây là **defect của test code hoặc test oracle**, cần điều chỉnh expected về **60.000 đồng** sau khi đối chiếu quy tắc, không sửa sản phẩm để làm test xanh.

Tương tự, test có thể dùng locator đã đổi, đọc nhầm trường phản hồi, so sánh timestamp theo múi giờ sai hoặc tính expected bằng đơn vị không nhất quán (VND với nghìn VND).

### 4.4. Trường hợp C: lỗi nằm trong dữ liệu kiểm thử

Test giả định mã còn hạn nhưng fixture đã hết hạn:

~~~ts
const expiredCoupon = {
  minimumVnd: 500_000,
  rate: 0.10,
  expiresAt: "2027-01-01T00:00:00.000Z",
};

expect(discountVnd(600_000, expiredCoupon, nowUtc)).toBe(60_000);
~~~

Với `nowUtc` là ngày 27/02/2027, coupon đã hết hạn. Ứng dụng trả **0 đồng** là đúng. Test fail vì **tiền điều kiện không đúng**. Cần quyết định rõ ý định test:

- Nếu muốn thử mã hợp lệ, đổi fixture thành coupon còn hạn và kiểm tra điều kiện setup.
- Nếu muốn thử mã hết hạn, expected phải là 0 và tên test phải thể hiện trường hợp từ chối.

Vấn đề tương tự xuất hiện khi test dùng tài khoản **không có quyền**, đơn hàng **đã thanh toán**, mã khách hàng **không tồn tại**, dữ liệu **chưa commit**, hoặc dữ liệu dùng chung bị test khác thay đổi.

### 4.5. Trường hợp D: test pass nhưng che giấu bug thật

Test vô nghĩa:

~~~ts
const actual = discountVnd(500_000, coupon, nowUtc);
expect(actual).toBe(actual); // Luôn đúng với giá trị số bình thường.
~~~

Nó “pass” bất kể hàm trả 0 hay 50.000. Một biến thể tinh vi hơn là **dùng chính hàm ứng dụng để tính expected**: khi logic sản phẩm sai, expected cũng sai theo, tạo *false negative*. Test cần expected độc lập từ quy tắc hoặc một cơ chế kiểm tra độc lập đáng tin cậy.

> **Tóm tắt bốn trường hợp:** Sản phẩm trả sai quy tắc → sửa sản phẩm. Test kỳ vọng sai → sửa test code. Dữ liệu không đạt tiền điều kiện → sửa setup/fixture. Test kiểm không có ý nghĩa → cải thiện oracle để không bỏ sót defect.

## 5. Test oracle: lấy gì làm cơ sở khẳng định sản phẩm sai?

**Test oracle** là cơ sở xác định đầu ra/hành vi nào được coi là đúng cho các điều kiện đầu vào đã nêu. Oracle có thể lấy từ:

- Yêu cầu và acceptance criteria đã được thống nhất với nghiệp vụ.
- Hợp đồng API, lược đồ, bất biến dữ liệu hoặc quy tắc miền nghiệp vụ.
- Bảng quyết định, ví dụ biên và kết quả đã được phê duyệt.
- Một hệ thống tham chiếu đã được xác minh, trong phạm vi tính tương đương được hiểu rõ.
- Các tính chất bất biến hoặc quan hệ biến hình (*metamorphic relation*) khi không dễ có giá trị cụ thể.

Ví dụ quan hệ biến hình cho giảm giá 10% trong phạm vi không trần, đủ điều kiện và chưa có làm tròn: nếu tăng tổng tiền từ 600.000 lên 700.000 đồng thì số tiền giảm phải tăng 10.000 đồng. Tuy nhiên, quan hệ này **không thể thay thế** việc kiểm ngưỡng 500.000; một hàm có lỗi ở ngưỡng vẫn có thể thỏa quan hệ khi đầu vào lớn hơn ngưỡng.

### Khi expected sai thì xử lý thế nào?

1. **Không tự sửa expected để khớp actual** nếu chưa hiểu vì sao khác nhau.
2. Truy xuất yêu cầu gốc và xác nhận quy tắc với người có thẩm quyền.
3. Kiểm tra có điều kiện chưa mô tả: thời điểm, phí, thuế, quyền, trạng thái, rounding, phiên bản API.
4. Chốt ví dụ cụ thể và ghi lý do điều chỉnh test hoặc yêu cầu.
5. Chỉ sửa sản phẩm nếu bằng chứng xác nhận hành vi của nó sai.

Một bài test tốt phải giải thích được **vì sao expected này đúng**, chứ không chỉ nói “vì test cũ từng pass”.

## 6. Ma trận tín hiệu test và tình trạng sản phẩm

Giả sử ta có một chuẩn hành vi đúng đã thống nhất và đủ bằng chứng để phân biệt sản phẩm sai/đúng trong **trường hợp đang xét**:

| Tình trạng sản phẩm | Test báo PASS | Test báo FAIL |
|---|---|---|
| Sản phẩm đúng theo yêu cầu | **True negative**: không phát cảnh báo sai. | **False positive**: báo lỗi giả, thường do test/fixture/môi trường/oracle. |
| Sản phẩm sai theo yêu cầu | **False negative**: test bỏ sót lỗi. | **True positive**: test phát hiện lỗi thật. |

Đây là cách dùng thuật ngữ theo ngữ cảnh **test fail là cảnh báo có vấn đề ở sản phẩm**. Trong tài liệu khác, định nghĩa “positive” có thể khác; nên tuyên bố quy ước khi đo.

Không phải mỗi thất bại test đều có thể đưa ngay vào bốn ô:

- **Blocked/Not run:** Test không thể thực thi hoặc không đến được bước quan sát hành vi sản phẩm vì môi trường/setup thất bại.
- **Inconclusive:** Có dữ liệu nhưng oracle chưa rõ, tín hiệu mâu thuẫn hoặc thiếu khả năng tái hiện.
- **Flaky:** Nhiều lần chạy cho tín hiệu khác nhau; cần điều tra xem sản phẩm thật có điều kiện tranh chấp hay chỉ test không ổn định.

**Đừng gán nhãn false positive quá sớm.** Một test fail ngẫu nhiên có thể là tín hiệu đầu tiên của race condition thật ở sản phẩm.

### Tác động của phân loại sai

- Gán **lỗi test** thành **lỗi sản phẩm** → developer điều tra không đúng chỗ, sửa ứng dụng đang đúng, làm thay đổi hành vi đã chấp nhận.
- Gán **lỗi sản phẩm** thành **flaky/test lỗi** → người dùng tiếp tục chịu ảnh hưởng, defect bị che giấu.
- Gán **dữ liệu production sai** thành **test data sai** → bỏ qua vấn đề chất lượng dữ liệu thực tế.
- “Làm CI xanh” bằng cách tắt assertion → mất năng lực phát hiện lỗi hồi quy.

## 7. Quy trình triage: từ test đỏ đến kết luận có chứng cứ

Một quy trình đơn giản nhưng có thể lặp lại:

~~~mermaid
flowchart TD
  A["Test báo FAIL hoặc bị gián đoạn"] --> B["Lưu bằng chứng: phiên bản, log, input, thời điểm"]
  B --> C{"Đã chạy đến bước kiểm hành vi sản phẩm?"}
  C -- "Chưa" --> D["Kiểm tra setup, dữ liệu, môi trường, hạ tầng"]
  C -- "Rồi" --> E["Đối chiếu expected với yêu cầu/oracle"]
  E --> F{"Oracle có căn cứ rõ?"}
  F -- "Chưa" --> G["Làm rõ yêu cầu và expected"]
  F -- "Có" --> H["Xác minh tiền điều kiện và dữ liệu"]
  H --> I{"Dữ liệu/môi trường đúng?"}
  I -- "Không" --> D
  I -- "Đúng" --> J["Tái hiện độc lập, thu hẹp biến số"]
  J --> K{"Hành vi sản phẩm trái yêu cầu?"}
  K -- "Có" --> L["Ghi defect sản phẩm và bằng chứng"]
  K -- "Không" --> M["Điều tra assertion, test code, mock, timing"]
  K -- "Chưa rõ" --> N["Giữ trạng thái đang điều tra; bổ sung bằng chứng"]
  D --> O["Sửa setup/môi trường; chạy lại trong điều kiện kiểm soát"]
  G --> O
  M --> O
  O --> P["Xác minh test vẫn phát hiện lỗi thật"]
~~~

### Bước 1 — Giữ nguyên bằng chứng ban đầu

Ghi nhận trước khi sửa hoặc retry: test name, build/commit, branch, phiên bản runtime, môi trường, timestamp và múi giờ, input, mã phản hồi, actual/expected, log, request/correlation ID, ảnh chụp nếu cần, seed/fixture version. Che dữ liệu nhạy cảm trong báo cáo.

**Vì sao?** Nếu thay fixture và chạy lại ngay, bằng chứng về lỗi ban đầu có thể biến mất, khiến nhóm không biết đã sửa test hay vừa che giấu defect sản phẩm.

### Bước 2 — Xác nhận test thực sự kiểm điều cần kiểm

Đọc tên test, ý định, test condition, assertion, setup và teardown. Tách:

- **Arrange:** tạo dữ liệu và điều kiện nào?
- **Act:** gọi chức năng nào, với input nào?
- **Assert:** so sánh giá trị, trạng thái hay tác động nào với oracle nào?

Kiểm tra test có dừng ở bước setup, login hoặc kết nối trước khi thực thi nghiệp vụ không. Một lỗi `ECONNREFUSED` đến database thử nghiệm không chứng minh logic tính tiền sai.

### Bước 3 — Kiểm tra dữ liệu và trạng thái trước khi gọi sản phẩm

- Fixture có đủ trường bắt buộc, đúng kiểu, đơn vị và quan hệ tham chiếu không?
- Dữ liệu đã tồn tại, commit, đồng bộ và đúng tenant/tài khoản chưa?
- Test này có bị test khác làm thay đổi dữ liệu dùng chung không?
- Ngày giờ có nằm trong thời hạn và timezone đã dự kiến không?
- Có tính đến quyền, hạn mức, trạng thái đơn/khách và dữ liệu ngầm định khác không?

Nếu một test cần “coupon còn hạn” nhưng coupon đã hết hạn, hãy ghi rõ **dữ liệu không thỏa tiền điều kiện**, rồi đánh giá lại sản phẩm sau khi tạo dữ liệu đúng. Không suy luận ứng dụng lỗi chỉ từ một input trái tiền điều kiện.

### Bước 4 — Kiểm tra môi trường và các phần giả lập

- SUT (*system under test*) đang ở đúng build/commit/config/schema?
- Biến môi trường và endpoint chỉ về đúng môi trường thử?
- Stub/mock trả đúng contract và tình huống đã định?
- Sandbox có đang bật giới hạn, rate limit, quota hoặc tính năng khác?
- Dịch vụ phụ thuộc đã sẵn sàng? DB migration và seed đã xong?
- Test phụ thuộc clock, locale, filesystem, timezone hoặc thứ tự chạy?

**Mock sai** là vấn đề ở bản kiểm thử; nhưng **sản phẩm tin một hợp đồng API sai đã xác nhận** cũng có thể là defect sản phẩm. Đối chiếu với hợp đồng và bằng chứng của nhà cung cấp/hệ thống tích hợp để quyết định.

### Bước 5 — Tái hiện tối thiểu và so sánh các điều kiện có kiểm soát

Chạy lại **một test** với dữ liệu cố định và môi trường đã xác thực; có thể lặp vài lần có chủ đích để thu thập dấu hiệu không ổn định. Nếu phù hợp, gọi trực tiếp API/logic với cùng input, quan sát log và trạng thái được lưu.

Thay **một biến mỗi lần**:

| So sánh | Ý nghĩa có thể rút ra | Giới hạn |
|---|---|---|
| Fixture cũ fail, fixture được xác thực pass | Dữ liệu có khả năng gây lỗi setup/test. | Cần xem dữ liệu cũ là input hợp lệ mà sản phẩm vẫn phải xử lý không. |
| Cùng input, bản code cũ pass nhưng bản mới fail | Gợi ý hồi quy ở bản mới. | Cấu hình, migration và dependency cũng có thể khác. |
| Cùng build, chạy đơn lẻ pass nhưng chạy song song fail | Gợi ý dữ liệu chia sẻ, race/timing hoặc giới hạn tài nguyên. | Race condition có thể là lỗi sản phẩm thực sự. |
| Test UI fail, API và trạng thái nghiệp vụ đúng | Có thể do selector/đồng bộ/UI assertion. | UI sai trải nghiệm người dùng vẫn có thể là defect sản phẩm. |
| Manual dùng đúng điều kiện cũng tái hiện đầu ra sai | Củng cố bằng chứng defect sản phẩm. | Cần oracle đúng; thao tác manual vẫn có thể cùng nhầm tiền điều kiện. |

### Bước 6 — Phân loại tạm thời, gán người phụ trách và xác minh lại

Kết quả triage có thể là:

- **PRODUCT_DEFECT:** có bằng chứng sản phẩm không đạt hành vi đã được xác nhận.
- **TEST_CODE_DEFECT:** assertion, setup script, mock, selector hoặc điều khiển test sai.
- **TEST_DATA_ISSUE:** fixture/seed/state không đáp ứng điều kiện mong muốn.
- **TEST_ENV_ISSUE:** hệ thống chạy test không ở điều kiện đã quy định.
- **REQUIREMENT_GAP:** chưa xác định đúng/sai vì đặc tả hoặc oracle mâu thuẫn.
- **INVESTIGATING/FLAKY:** tín hiệu chưa đủ để kết luận; cần giả thuyết và bằng chứng bổ sung.

Tên trạng thái là **gợi ý** cho workflow, không phải chuẩn bắt buộc. Một lần test fail có thể liên quan **nhiều nguồn**. Ví dụ test dùng dữ liệu sai và sản phẩm cũng không xử lý đầu vào sai theo hợp đồng; khi đó có thể cần **hai issue** độc lập. Không ép gán một nhãn nếu thực tế có nhiều nguyên nhân.

## 8. Phân biệt false positive, false negative và flaky test qua tình huống

### 8.1. False positive — báo động giả

Người dùng hợp lệ được phép xem đơn của chính mình. Test tạo tài khoản role `viewer` nhưng không gán quyền trên đơn, rồi kỳ vọng HTTP 200. API trả 403 theo hợp đồng. Test thất bại **không chứng minh API phân quyền sai**; cần sửa tiền điều kiện hoặc xác nhận lại quy tắc truy cập.

Chi phí của false positive: người xử lý mất thời gian, pipeline bị chặn, tăng xu hướng bỏ qua cảnh báo. Nếu false positive kéo dài, đội có thể bỏ sót lỗi thật nằm trong những lần fail khác.

### 8.2. False negative — bỏ sót lỗi thật

Test chỉ kiểm HTTP 200 khi cập nhật giá đơn hàng, không kiểm **tổng tiền trong database**. API trả 200 nhưng lưu số tiền sai. Test pass dù sản phẩm có defect. Cần bổ sung assertion trên **hậu điều kiện nghiệp vụ**, không chỉ status code.

Một ví dụ khác: test đang tạo và kiểm cùng một trạng thái sai, hoặc dùng stub luôn trả dữ liệu “đẹp”, nên không phát hiện lỗi khi dịch vụ thật trả dữ liệu không hợp lệ.

### 8.3. Flaky test — tín hiệu không ổn định

Test đặt hàng phụ thuộc `sleep(1000)`, đôi khi trang tải nhanh hơn, đôi khi chậm hơn. Thay bằng chờ **điều kiện xác định**, ví dụ API trả trạng thái đã hoàn tất hoặc phần tử đúng xuất hiện, có timeout hợp lý.

Nhưng nếu API đôi khi tạo **hai** đơn khi nhận hai request gần nhau, đó có thể là **race condition sản phẩm**. Việc chạy lại cho pass không xóa bằng chứng của lần fail. Cần giữ trace và kiểm tra trạng thái dữ liệu thực.

**Không dùng “retry cho xanh” làm giải pháp mặc định.** Retry có thể dùng có kiểm soát để phân tích tỷ lệ lặp, nhưng pipeline và báo cáo phải cho thấy test không ổn định và có người chịu trách nhiệm xử lý.

## 9. Thiết kế dữ liệu test để không tạo lỗi giả

### 9.1. Mỗi test cần tiền điều kiện tự chứng minh được

Với test “khách còn lượt áp mã”, nên có bước setup tạo một khách mới, mã hợp lệ và trạng thái lượt sử dụng có thể kiểm tra; không trông chờ tài khoản cố định đã được dùng nhiều lần trước đó.

Ví dụ dạng pseudocode:

~~~text
ARRANGE:
  customer = createTestCustomer(uniqueId)
  coupon = createTestCoupon(
    minSubtotal = 500000,
    percent = 10,
    expiresAt = fixedFutureTime,
    remainingUses = 1
  )
  order = createDraftOrder(customer, eligibleSubtotal = 500000)
  assertSetup(customer, coupon, order)

ACT:
  result = applyCoupon(order, coupon.code, fixedClock)

ASSERT:
  result.discountVnd == 50000
  order.discountVnd == 50000

CLEANUP:
  removeTestEntitiesCreatedForThisCase()
~~~

Đây là **mẫu tư duy**, không phải API có sẵn của hệ thống cụ thể. Nếu cleanup fail, cần báo riêng để không làm bẩn test sau.

### 9.2. Những nguyên tắc cần giữ

| Nguyên tắc | Lợi ích | Cách kiểm tra |
|---|---|---|
| **Độc lập** | Test không ảnh hưởng nhau khi chạy lại hoặc song song. | Chạy đơn lẻ, theo thứ tự đảo ngược và song song trong điều kiện phù hợp. |
| **Có thể tái lập** | Tái hiện được defect mà không phụ thuộc may rủi. | Seed/version rõ, thời gian cố định, dữ liệu đầu vào ghi lại được. |
| **Đại diện rủi ro** | Chạm vào biên, null, quyền, trạng thái, số lượng lớn, ký tự đặc biệt. | Truy vết test data về test condition và rủi ro. |
| **Nhất quán và hợp lệ** | Không vô tình thử sai luồng do thiết lập sai. | Kiểm tra khóa ngoại, tenant, role, hiệu lực và trạng thái trước act. |
| **Kiểm soát vòng đời** | Tránh dữ liệu dùng lâu trở nên hết hạn hoặc bị test khác sửa. | Setup/teardown, namespace riêng, transaction hoặc môi trường cô lập. |
| **An toàn và bảo mật** | Tránh lộ dữ liệu cá nhân hoặc tạo giao dịch thật. | Dữ liệu tổng hợp/ẩn danh, sandbox, tài khoản chuyên dụng, quyền tối thiểu. |

Không sử dụng dữ liệu khách hàng thật khi không có cơ sở cho phép. Với các luồng thanh toán, gửi email hoặc tạo đơn có tác động bên ngoài, cần dùng sandbox/double và bảo đảm bước thử không gây giao dịch hoặc thông báo thật.

### 9.3. Những dạng lỗi dữ liệu hay bị nhầm

- **ID cứng:** Test dùng `orderId = 42`, nhưng dữ liệu seed không có đơn này.
- **Thời gian trôi:** Token/coupon được tạo tháng trước đã hết hạn hôm nay.
- **Trạng thái tồn dư:** Test hôm trước đã xác nhận/hủy đơn; hôm nay dùng lại chính đơn đó.
- **Dữ liệu chia sẻ:** Test A xóa khách mà test B đang dùng trong CI chạy song song.
- **Schema lệch:** Fixture thiếu trường mới sau migration; sản phẩm có thể hoàn toàn đúng khi nhận dữ liệu hợp lệ.
- **Khác locale/đơn vị:** Test ghi `1,500` và nghĩ là 1.500 VND, ứng dụng đọc khác định dạng; hoặc nhầm VND với đơn vị nhỏ hơn.
- **Nhân bản mock không giống thực:** Mock luôn trả ngay 200; dịch vụ thực đôi khi trả 202 và kết quả hoàn tất bất đồng bộ.

Dữ liệu **không hợp lệ** có thể là đối tượng test có chủ đích. Khi đó expected phải là **phản hồi từ chối, lỗi định dạng hợp đồng hoặc cách xử lý an toàn**; không sửa dữ liệu để thành hợp lệ nếu đang cố kiểm chính trường hợp đầu vào sai.

## 10. Đọc log và bằng chứng theo đúng ranh giới

Khi debug, cần tách các lớp:

~~~text
Test runner
  -> test setup / fixture / mock
  -> request gửi vào SUT
  -> phản hồi / trạng thái thật của SUT
  -> assertion / reporter
  -> cleanup
~~~

Nếu setup không tạo được coupon, lỗi xảy ra **trước bước kiểm chứng sản phẩm**. Nếu SUT nhận input đúng nhưng trả sai, cần kiểm tra logic sản phẩm. Nếu SUT trả kết quả đúng nhưng assertion sai, cần sửa test. Nếu cleanup làm hỏng dữ liệu cho test kế tiếp, nguồn lỗi có thể nằm ở **bộ test**, dù test bị ảnh hưởng fail ở bước khác.

Một bộ chứng cứ hữu ích:

1. **Danh tính lần chạy:** commit, pipeline/run ID, môi trường, thời gian.
2. **Input có thể tái hiện:** payload đã ẩn dữ liệu nhạy cảm, fixture version/seed, quyền và trạng thái.
3. **Oracle có nguồn:** tiêu chí nghiệm thu, ticket yêu cầu hoặc hợp đồng API, kèm ví dụ cụ thể.
4. **Actual:** mã phản hồi, nội dung phản hồi, trạng thái DB/log, request/correlation ID.
5. **Các lần so sánh:** với dữ liệu hợp lệ, chạy đơn lẻ/song song, build khác, hệ thống khác.
6. **Kết luận và mức chắc chắn:** điều gì đã chứng minh, điều gì còn là giả thuyết.

Không ghi token, mật khẩu, số thẻ hay dữ liệu cá nhân đầy đủ vào bug report hoặc log đính kèm. Việc ẩn thông tin không được làm mất những trường cần thiết để tái hiện; có thể dùng ID thử và log có kiểm soát.

## 11. Phân biệt tình huống ở các cấp kiểm thử

| Cấp/loại test | Lỗi sản phẩm thường thấy | Lỗi test hoặc dữ liệu thường thấy | Bằng chứng ưu tiên |
|---|---|---|---|
| **Unit test** | Sai điều kiện biên, công thức, chuyển trạng thái. | Assertion sai, mock truyền tham số sai, test shared state. | Hàm thuần, input nhỏ nhất, oracle độc lập. |
| **Integration test** | Vi phạm hợp đồng API, mapping dữ liệu, transaction. | Stub cũ, seed DB lệch, thiếu quyền kết nối. | Contract, request/response, schema và transaction log. |
| **System/E2E test** | Hành trình không hoàn tất, trạng thái UI/backend lệch. | Locator cũ, timing, dữ liệu trùng, trình duyệt không đúng. | Video/trace, network, dữ liệu sau thao tác, phiên bản UI. |
| **Acceptance test** | Nghiệp vụ không đạt nhu cầu thật. | Tiêu chí nghiệm thu mơ hồ, dữ liệu demo không đại diện. | Thảo luận với nghiệp vụ, ví dụ được duyệt, kết quả thực tế. |
| **Performance test** | Không đạt thời gian phản hồi/tài nguyên trong tải đã xác định. | Generator không tạo đủ tải, môi trường chia sẻ bị giới hạn, cách đo sai. | Kịch bản tải, metric máy chủ/client, cấu hình và cửa sổ đo. |
| **Security test** | Lộ dữ liệu, vượt quyền, thiếu kiểm soát theo chính sách. | Tài khoản thử thiếu điều kiện, scanner báo nhầm, giả lập thiếu ngữ cảnh. | Quy tắc phân quyền, trace yêu cầu/đáp ứng, xác nhận tác động và phạm vi. |

Dù cấp test khác nhau, cách tiếp cận vẫn là **xác minh oracle, tiền điều kiện, môi trường, hành vi quan sát được rồi mới gán nguyên nhân**.

## 12. Hai mẫu báo cáo: defect sản phẩm và vấn đề của test

### 12.1. Ví dụ bug sản phẩm

~~~text
ID: PAY-DISCOUNT-031
Loại: PRODUCT_DEFECT
Tiêu đề: GIAM10 bị từ chối khi tổng đủ điều kiện đúng 500.000 VND
Phiên bản: build 2.8.1-rc2, Staging
Quy tắc: "Từ 500.000 VND trở lên được giảm 10%", ticket đã duyệt
Tiền điều kiện: Coupon còn hạn; khách chưa dùng; đơn không có phí/thuế
Bước tái hiện:
  1. Tạo đơn thử đủ điều kiện đúng 500.000 VND
  2. Áp dụng GIAM10
  3. Đọc phản hồi API và tổng tiền của đơn
Expected: Giảm 50.000 VND, tổng còn 450.000 VND
Actual: Giảm 0 VND, báo chưa đạt đơn tối thiểu
Đối chứng: 499.999 VND bị từ chối đúng; 500.001 VND được giảm
Bằng chứng: request ID, log đã ẩn dữ liệu nhạy cảm, test run
Tác động: Khách ở đúng ngưỡng không nhận ưu đãi theo chương trình
~~~

### 12.2. Ví dụ issue thuộc dữ liệu kiểm thử

~~~text
ID: TEST-DATA-014
Loại: TEST_DATA_ISSUE
Tiêu đề: Test applyDiscountValidCoupon fail vì fixture coupon hết hạn
Test: shouldApplyDiscountForEligibleOrder
Phiên bản: CI run 845, build 2.8.1-rc2
Tiền điều kiện yêu cầu: Coupon còn hạn tại thời điểm thực thi
Thực tế fixture: expiresAt = 2027-01-01T00:00:00Z
Thời điểm test giả lập: 2027-02-27T00:00:00Z
Quan sát: API từ chối coupon hết hạn theo hợp đồng
Đối chứng: Dùng fixture còn hạn thì API cho kết quả đúng
Hướng sửa: Tạo thời hạn có kiểm soát và kiểm tra precondition
Kiểm chứng sau sửa: Test case mã hợp lệ pass; test mã hết hạn vẫn từ chối
~~~

**Khác biệt:** Báo cáo bug sản phẩm tập trung vào *hành vi không đạt yêu cầu*. Issue test data tập trung vào *cách thiết lập điều kiện không đúng ý định kiểm tra*. Cả hai cần dữ liệu tái hiện và nguồn expected, tránh tranh luận cảm tính.

## 13. Sửa test thế nào để không che lỗi thật?

Khi lỗi được xác định nằm ở test/test data:

- **Sửa nguyên nhân:** expected theo quy tắc, fixture thỏa tiền điều kiện, mock theo hợp đồng, chờ theo điều kiện thay vì `sleep` cố định.
- **Giữ hoặc bổ sung trường hợp đối chứng:** ví dụ test một coupon còn hạn và một coupon hết hạn; test hai bên điều kiện biên; test user có và không có quyền.
- **Đảm bảo assertion có ý nghĩa:** kiểm tra hậu điều kiện quan trọng (số tiền, trạng thái, dữ liệu), không chỉ “không exception” hay HTTP 200.
- **Chạy lại trong điều kiện kiểm soát:** unit test, test liên quan và khi cần cả luồng tích hợp, xác nhận bug thật vẫn được bắt.
- **Không vô hiệu hóa test để đạt số lượng pass:** việc tạm cách ly test flaky phải có lý do, người phụ trách, hạn xử lý và cơ chế theo dõi rủi ro còn lại.

Cần đặc biệt cẩn thận với câu “Trước đây vẫn pass”. Một test có thể pass vì dữ liệu tình cờ đúng, mock quá dễ dãi hoặc defect sản phẩm chưa bị kích hoạt. Lịch sử pass là tín hiệu, **không phải oracle**.

## 14. Chỉ số giúp cải thiện độ tin cậy của kiểm thử

Các chỉ số đáng cân nhắc:

| Chỉ số | Dùng để làm gì | Giới hạn |
|---|---|---|
| **Tỷ lệ test fail do test/setup/env** | Nhận diện nguồn nhiễu của pipeline. | Phụ thuộc quy tắc phân loại, không nói trực tiếp sản phẩm tốt hay xấu. |
| **Flaky rate theo test/cấu hình** | Tìm test cần xử lý đồng bộ/dữ liệu. | Cần chạy đủ số lần và hiểu môi trường; không suy ra nguyên nhân chỉ từ tỷ lệ. |
| **Thời gian triage một failure** | Đo chi phí để có kết luận sử dụng được. | Có thể tăng do các lỗi thực sự phức tạp, không chỉ do test kém. |
| **Bug lọt production theo mức nghiêm trọng** | Kiểm xem các lớp phát hiện trước release còn bỏ sót rủi ro gì. | Số ticket chịu ảnh hưởng bởi quy trình báo lỗi và quy mô sử dụng. |
| **Tỷ lệ issue mở lại** | Phản ánh bản sửa/kiểm chứng chưa đủ. | Cần đọc nguyên nhân reopen, không dùng để đánh giá cá nhân. |
| **Bao phủ yêu cầu, điều kiện biên và rủi ro** | Xác định các failure quan trọng đã có test phù hợp hay chưa. | Không đồng nghĩa với phần trăm code coverage. |

**False negative khó đo trực tiếp** vì ta không biết hết các lỗi test bỏ sót; cần kết hợp bug production, exploratory testing, review độc lập, mutation testing khi phù hợp và phân tích sự cố. **False positive** cũng cần định nghĩa nhất quán: một test fail do fixture sai không có nghĩa mọi thất bại không phải product bug đều giống nhau về nguyên nhân hay tác động.

Không đánh giá tester chỉ bằng số lượng bug tìm được hoặc đánh giá đội phát triển chỉ bằng số test xanh. Mục tiêu là **tín hiệu tin cậy và giảm rủi ro sản phẩm**.

## 15. Bài thực hành: phân loại bốn lần test fail

**Bối cảnh:** API `POST /orders/{id}/apply-coupon` phải áp dụng GIAM10 cho đơn đủ điều kiện từ 500.000 VND, coupon còn hạn và khách còn lượt. Nhóm kiểm thử có bốn sự kiện:

| Sự kiện | Log/tình huống | Thông tin đối chiếu |
|---|---|---|
| **A** | Đơn 500.000 VND, coupon còn hạn, API trả không đủ điều kiện. | Nghiệp vụ xác nhận “từ 500.000” bao gồm 500.000; đơn 500.001 hoạt động. |
| **B** | Đơn 600.000 VND, API giảm 60.000; test mong 120.000 nên fail. | Quy tắc coupon là 10%, không có trần khác trong tình huống. |
| **C** | Test mong giảm 60.000; API trả mã hết hạn. | Fixture coupon hết hạn tháng trước, test không tạo mới. |
| **D** | Test đôi lúc tạo hai đơn dù chỉ muốn tạo một khi retry. | Chạy lại đôi khi pass; chưa rõ test gửi hai request khác mã hay sản phẩm xử lý sai retry. |

### Nhiệm vụ

1. Phân loại **tạm thời** A–D thành lỗi sản phẩm, test code, test data hay cần điều tra; giải thích bằng oracle và tiền điều kiện.
2. Với D, đề xuất ít nhất **ba bằng chứng** cần thu trước khi kết luận.
3. Viết test case hồi quy tối thiểu cho A, gồm dữ liệu 499.999, 500.000 và 500.001 VND.
4. Nêu cách sửa B/C sao cho bài test vẫn có khả năng phát hiện lỗi thật.
5. Nếu thấy test liên tục fail vì dữ liệu hết hạn, đề xuất cách cải thiện setup và tiêu chí đánh giá hiệu quả.

### Gợi ý đáp án và lập luận

**A — Defect sản phẩm (đã có cơ sở mạnh):** đầu vào hợp lệ, oracle rõ, sản phẩm từ chối giá trị biên hợp lệ. Ghi bug, kiểm điều kiện so sánh và test hai bên ngưỡng; đối chiếu cả UI và trạng thái lưu khi cần.

**B — Defect của test code/oracle:** expected 120.000 không khớp 10%; sửa expected thành 60.000 sau khi xem quy tắc, giữ test kiểm số tiền thật.

**C — Vấn đề dữ liệu test:** mã đã hết hạn, API từ chối hợp đồng là phù hợp. Nếu kiểm mã hợp lệ thì tạo coupon còn hạn và kiểm tra precondition; thêm test riêng mong từ chối với mã hết hạn.

**D — Chưa đủ căn cứ:** lưu request ID, khóa idempotency (nếu có), payload và thời gian từng request, trạng thái đơn hàng thực, log backend, cấu hình retry, concurrency và hành vi với dữ liệu thử cố định. Nếu test gửi hai yêu cầu không thuộc cùng ý định do setup sai thì sửa test; nếu sản phẩm nhận hai lần cùng yêu cầu nhưng tạo hai đơn trái hợp đồng thì xử lý defect sản phẩm. Có thể đồng thời tồn tại cả hai nguyên nhân.

**Test hồi quy cho A:**

| Dữ liệu | Điều kiện | Expected |
|---:|---|---|
| 499.999 VND | Coupon còn hạn, khách còn lượt | Từ chối; giảm 0 VND. |
| **500.000 VND** | Coupon còn hạn, khách còn lượt | Chấp nhận; giảm 50.000 VND. |
| 500.001 VND | Coupon còn hạn, khách còn lượt | Chấp nhận; giảm theo quy tắc 10% và quy tắc làm tròn đã chốt. |

Để cải thiện C: tạo fixture bằng thời điểm cố định hoặc clock injection, dùng thời hạn tương đối theo clock thử đã kiểm soát, bảo đảm setup idempotent và dữ liệu cô lập. Đo số lần fail do fixture hết hạn, thời gian triage và khả năng tái lập; đồng thời giữ bài test xác nhận mã hết hạn bị từ chối đúng.

### Câu hỏi tự kiểm tra

1. Vì sao test fail không chứng minh ứng dụng có defect, còn test pass không chứng minh ứng dụng đúng?
2. Khi sản phẩm trả 403 và test mong 200, cần kiểm tra những điều kiện nào?
3. Test oracle khác dữ liệu test ở điểm nào?
4. Khi nào dữ liệu “sai” là vấn đề test data, và khi nào là vấn đề chất lượng sản phẩm?
5. Vì sao retry test flaky có thể che giấu race condition của ứng dụng?
6. Một bug report có thể giúp phân biệt product defect với fixture issue cần những bằng chứng nào?

**Định hướng trả lời:** (1) Test runner chỉ so sánh hành vi với logic/oracle do test cung cấp, mà test có thể sai hoặc thiếu. (2) Hợp đồng phân quyền, role, tenant, quyền trên tài nguyên, token và trạng thái tài khoản. (3) Oracle cho biết *điều gì đúng*; data là *điều kiện đầu vào/trạng thái* để kiểm. (4) Fixture không đáp ứng tiền điều kiện là vấn đề test; dữ liệu vận hành thật sai gây failure có thể là defect hệ thống/quy trình. (5) Retry có thể làm mất lần tái hiện lỗi thực. (6) Yêu cầu, input, precondition, actual/expected, build/env, log/request ID, đối chứng và mức chắc chắn.

## 16. Checklist phân loại trước khi đóng một test failure

- [ ] Đã có **quy tắc/expected độc lập** được xác nhận?
- [ ] Đã xác định **bước nào** fail: setup, act, assert hay cleanup?
- [ ] Đã lưu input, actual, expected, build, môi trường và log cần thiết?
- [ ] Test data có hợp lệ, đúng quyền, thời gian, trạng thái và mối quan hệ dữ liệu?
- [ ] Mock/stub có còn theo đúng contract và scenario?
- [ ] Có sai khác môi trường, timezone, locale, DB schema hoặc service dependency?
- [ ] Đã thử tái hiện độc lập với điều kiện có kiểm soát?
- [ ] Nếu có yếu tố ngẫu nhiên, đã giữ bằng chứng lần fail và điều tra khả năng lỗi sản phẩm?
- [ ] Đã chọn loại issue dựa trên bằng chứng, ghi rõ điểm còn chưa chắc chắn?
- [ ] Nếu sửa test, đã xác minh assertion vẫn phát hiện defect thật?
- [ ] Nếu sửa sản phẩm, đã bổ sung test hồi quy để giảm nguy cơ tái diễn?
- [ ] Có ghi nhận rủi ro còn lại và chủ sở hữu nếu chưa thể kết luận?

---

**Ghi nhớ:** **Test fail là tín hiệu điều tra, không tự động là lỗi sản phẩm.** Phải phân biệt nơi xuất hiện tín hiệu với nguyên nhân gốc, dùng test oracle độc lập, xác minh dữ liệu và môi trường, tái hiện có kiểm soát rồi mới phân loại. Sửa đúng nguồn lỗi giúp giảm thời gian debug, tránh báo động giả và đặc biệt tránh làm test xanh bằng cách vô tình che khuất lỗi thật.
